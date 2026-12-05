# Configuring Local, Staging, and Production Environments

In a Spring Boot application using **Spring Modulith**, "enabling observability" involves several tasks: exposing *application module* boundary metadata, recording metrics and spans, propagating tracing context, exporting telemetry to monitoring systems, and securing management endpoints. The three environments—**local**, **staging**, and **production**—run the same business logic yet have different observability needs, cost profiles, and access controls.

This lesson belongs to the **Enable Observability** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The goal is to configure the system to use **the module graph, Actuator, event metrics, tracing, and context propagation** to compare modular design against how the application actually behaves at runtime.

After this lesson, you will be able to: organize Spring profiles; declare dependencies and collectors; tune sampling, log levels, and Actuator access per environment; verify event metrics and cross-module traces; detect context propagation bugs; and validate the telemetry pipeline before release.

> **Version scope:** configuration examples use **Spring Boot 3.5.x** and **Spring Modulith 1.4.x** syntax, a combination documented as compatible by Spring Modulith. If your project uses Spring Boot 4.x / Spring Modulith 2.x, check dependencies and properties against *that exact version line's* documentation before applying, as starter names and observability settings may change.

## 1. Components That Must Be Connected

Spring Modulith detects modules from application structure, provides tools to generate module graph documentation, and supports observing interactions at module boundaries. Spring Boot Actuator and Micrometer add the APIs/registries to collect and export that data.

```mermaid
flowchart LR
    APP["Spring Boot with application modules"]
    MOD["Spring Modulith observability"]
    OBS["Micrometer Observation"]
    TRACE["Micrometer Tracing + OTLP exporter"]
    COL["OpenTelemetry Collector"]
    BACK["Trace backend: Tempo / Jaeger / Zipkin"]
    MET["Micrometer Prometheus registry"]
    PROM["Prometheus"]
    ACT["Actuator: health, metrics, modulith"]
    APP --> MOD --> OBS
    OBS --> TRACE --> COL --> BACK
    OBS --> MET --> PROM
    APP --> ACT
```

| Component | Responsibility | Condition to Observe Data |
| --- | --- | --- |
| Spring Modulith | Identifies application modules, provides instrumentation and event metrics | Compatible artifacts present, valid module detection configuration |
| Spring Boot Actuator | Exposes health, metrics, and module info when integrated | Endpoint exists, is enabled, and is exposed over an appropriate protocol |
| Micrometer Observation | Records operations and attributes | Observation handler/registry present and operations instrumented |
| Micrometer Tracing | Converts observations into spans/traces | Tracing bridge, exporter, and suitable sampling configured |
| OTLP exporter + collector | Transports spans to backend | Correct protocol, endpoint, network, and authentication |
| Prometheus registry | Exports metrics for Prometheus scraping | Registry present and `prometheus` endpoint exposed |
| Context propagation | Carries context across threads, HTTP, and messaging | Must use a mechanism compatible with the execution model |

**Note:** a working `/actuator/modulith` endpoint means you can read *module structure*; it does not mean tracing data has reached a backend. A trace traversing `order` and `inventory` reflects *a runtime execution*; it does not by itself validate that the dependency direction is architecturally allowed. Verification requires combining module graph documentation, structural checks, and runtime telemetry.

## 2. Install Dependencies Once, Configure per Environment

Consider a `shop-modulith` application with `order`, `inventory`, `payment`, and `notification` application modules. With Maven importing the Spring Modulith BOM alongside Spring Boot's dependency management, you can add:

```xml
<dependencies>
    <!-- Spring Modulith Actuator and observability. -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>

    <!-- Micrometer Tracing bridge to OpenTelemetry. -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>

    <!-- OTLP exporter, requires a compatible collector. -->
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>

    <!-- Prometheus metrics endpoint. -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

`spring-modulith-starter-insight` includes the Actuator and module instrumentation features provided by Spring Modulith. The tracing bridge, exporter, and Prometheus registry are separate additions: **the Insight starter does not set up a trace backend or Prometheus server on its own**. Do not specify individual versions on each artifact when the corresponding BOM already manages them.

A Gradle project using compatible dependency management can declare:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Both snippets cover **dependencies only**, assuming the project has a compatible Spring Boot plugin/parent, repositories, and version management. Environments do not require compiling three different JARs: build a single artifact and select the profile at deploy time to vary configuration.

## 3. Separating Common Configuration and Profiles

A familiar layout:

```text
src/main/resources/
├── application.yml
├── application-local.yml
├── application-staging.yml
└── application-production.yml
```

When Spring Boot starts with the `local` profile, it reads the common configuration and merges/overrides properties from `application-local.yml` according to precedence rules. The same holds for `staging` and `production`. Beyond files, environment variables, command-line arguments, and externalized config sources can also override values; inspect these during deployment.

Example `application.yml`:

```yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
  tracing:
    sampling:
      probability: 0.10
  observations:
    key-values:
      application: "${spring.application.name}"
```

Explanation:

- `spring.application.name` is a stable service name that distinguishes this application's telemetry from others.
- `management.endpoints.web.exposure.include` determines which endpoints are reachable over HTTP; **exposing an endpoint does not mean it is authenticated or authorized**.
- `management.endpoint.health.probes.enabled` enables liveness/readiness health groups for deployment orchestration when appropriate.
- `management.tracing.sampling.probability` is a sampling probability between `0.0` and `1.0`. Do not use this value to directly infer the number of handled requests.
- `management.observations.key-values` sets common tags for observations. Only include stable, low-cardinality values.

In the shared configuration, the `modulith` endpoint is not exposed by default; only profiles that need it open it up.

## 4. Local: Maximum Observability for Development

The local goal is to query module metadata directly, see traces for individual requests, and inspect meters while exercising features. Because traffic is low, `100%` sampling works well for learning and debugging.

`application-local.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus,modulith"
  endpoint:
    health:
      show-details: always
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: "http://localhost:4318/v1/traces"
  observations:
    key-values:
      environment: local

logging:
  level:
    com.example.shop: DEBUG
```

The example assumes an OpenTelemetry Collector/receiver supporting **OTLP over HTTP** at `localhost:4318`. When running Spring Boot inside a container, `localhost` refers to that container itself; use the collector service name on the container network, such as `http://otel-collector:4318/v1/traces`, **if** that hostname exists in your infrastructure.

Run with the Maven Wrapper on Linux/macOS:

```bash
./mvnw spring-boot:run -Dspring-boot.run.profiles=local
```

On Windows use `.\mvnw.cmd` with the corresponding argument. Once the application runs on the default port `8080`, try:

```bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/modulith
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/prometheus
```

| Address | Expected Content | If Data Is Missing |
| --- | --- | --- |
| `/actuator/health` | Application health | Check port, base path, profile, and security |
| `/actuator/modulith` | Application module metadata and structural relationships | Check Insight starter and exposure; do not confuse with a trace UI |
| `/actuator/metrics` | List of meters in the application | Telemetry must be generated first; meters may appear after the first run |
| `/actuator/prometheus` | Metrics in Prometheus format | Requires Prometheus registry and exposure |
| Trace backend | Sampled and exported spans/traces | Requires bridge, exporter, collector, sampling, and instrumentation |

If an endpoint returns `401`/`403`, a security layer may be blocking access; that is not a reason to immediately disable authentication. Check configuration and use granted credentials.

### A Request Crossing Multiple Modules

When sending `POST /orders`, an **illustrative** trace tree might look like:

```text
Trace T1
└── HTTP POST /orders
    └── order.place
        ├── inventory.reserve
        ├── payment.capture
        └── order.publish OrderPlaced
```

A single `traceId` can contain multiple spans across multiple modules. Do not assume every Java call spawns a span: that depends on instrumented boundaries and invocation types. If `notification` listens asynchronously, it may continue the existing trace or start a separate trace depending on context propagation.

### Event Metrics in Local

According to Spring Modulith 1.4 documentation, event publication metrics typically include:

- `module.events.published` — aggregate counter of published events.
- `module.events.published.{moduleIdentifier}.{simpleEventTypeName}` — counter for a specific event type.

Metric names and tags can vary by version. After publishing an event such as `OrderPlaced`, look up the meter name in `/actuator/metrics` before drawing conclusions from it. **Publish count does not equal successful listener completions**; processing status, retries, and failed publications require other data sources/metrics.

## 5. Staging: Testing Production-Like Observability Pipelines

Staging should mirror production collector topology, authentication, networking, and async behavior closely. However, sampling can be higher to make test requests easy to locate, and certain diagnostic endpoints may be opened **within a restricted network**.

`application-staging.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus,modulith"
  endpoint:
    health:
      show-details: when_authorized
  tracing:
    sampling:
      probability: 0.50
  otlp:
    tracing:
      endpoint: "${OTLP_TRACES_ENDPOINT}"
  observations:
    key-values:
      environment: staging
```

Provide `OTLP_TRACES_ENDPOINT` via real deployment configuration; illustrative example:

```text
SPRING_PROFILES_ACTIVE=staging
OTLP_TRACES_ENDPOINT=http://otel-collector.observability.svc:4318/v1/traces
```

Using a placeholder without a default value ensures configuration requires an explicit variable, yet **YAML configuration alone does not guarantee DNS, TLS, or network connectivity works**.

The sampling value `0.50` is illustrative, not a rigid recommendation. When running low-volume integration tests where every request must be traced, you can temporarily raise it to `1.0` during a controlled test window.

### Verifying Context Propagation

Example where `order` calls `payment` synchronously and then publishes `OrderPlaced` for `notification` via an async listener:

```mermaid
sequenceDiagram
    participant Client
    participant Order as order
    participant Payment as payment
    participant Listener as notification
    participant Backend as Trace backend

    Client->>Order: POST /orders (T1)
    Order->>Payment: capture()
    Payment-->>Order: result
    Order-->>Client: response
    Order->>Listener: OrderPlaced (async)
    Order->>Backend: spans from T1
    Listener->>Backend: span with T1 or a separate trace
```

With Spring Boot 3.5, thread pools may need `ContextPropagatingTaskDecorator` to carry Observation context to another thread:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class ContextPropagationConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
```

When configuring a custom `TaskExecutor`, ensure the decorator is **attached to the actual executor running the listener**. Merely having the bean present does not guarantee every custom executor uses it. If using a broker, check propagation via message headers. Delayed processing or retries may run under a new trace and correlate via event ID/business keys.

In staging, test success, failure, and retry cases; confirm the exporter can deliver data, Prometheus scrapes succeed, and the `environment=staging` tag is not mixed into production dashboards.

## 6. Production: Restricting Access and Controlling Cost

Production needs enough metrics to detect problems and enough traces to investigate incidents. The differences lie in **sampling rate, access scope, export pipeline durability, and exposure of sensitive data**.

`application-production.yml`:

```yaml
management:
  server:
    port: 9090

  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"

  endpoint:
    health:
      show-details: never

  tracing:
    sampling:
      probability: "${TRACING_SAMPLING_PROBABILITY:0.05}"

  otlp:
    tracing:
      endpoint: "${OTLP_TRACES_ENDPOINT}"

  observations:
    key-values:
      environment: production
```

Explaining the choices:

1. Management port `9090` is separated from the application web port, **yet still must be protected** via firewall/NetworkPolicy, appropriate ingress, and authentication when needed. Port separation alone is not a security control.
2. The `modulith` endpoint is not exposed by default in production. Internal architectural metadata can be sensitive; when needed, access it through controlled administrative procedures.
3. The `0.05` fallback sampling rate is just an example. Choose a rate based on traffic volume, budget, backend capacity, and investigation needs. With low traffic and rare errors, carefully evaluate the impact of a low rate.
4. The collector URL is supplied via environment variables or a managed secret/config system; never commit access tokens into the repository.
5. `/actuator/prometheus` is exposed for *internal scrapers* to read; explicitly define which services are allowed to connect.

In Spring Boot, once you define a custom `SecurityFilterChain`, Actuator's auto-configured security may back off in favor of your custom policy. Therefore, never assume endpoints are safe simply because Spring Security is on the classpath. Likewise, never use `management.endpoints.web.exposure.include: "*"` in production without auditing every endpoint.

The telemetry backend can still fail while the application stays healthy: exporters can hit DNS, TLS, token, or timeout failures, or the collector can overload. Monitor **collector/exporter ingestion and errors** to distinguish missing telemetry caused by pipeline issues from genuine drops in business traffic.

## 7. Direct Comparison of the Three Environments

| Decision | Local | Staging | Production |
| --- | --- | --- | --- |
| Goal | Debugging, exploring module graph and event metrics | Integration testing and propagation checks | Stable monitoring, incident investigation |
| Illustrative sampling | `1.0` | `0.50` | `0.05` or per operations policy |
| Collector | Local/dev-network OTLP receiver | Staging collector | Production collector with access control |
| `/actuator/modulith` | Can be exposed on dev machine | Internal authorized access only | Not exposed by default |
| `/actuator/metrics` | Open for meter lookup | Restricted access | Usually not broadly exposed |
| `/actuator/prometheus` | Manual inspection | Staging scraper | Authorized production scraper |
| Health details | Can be full | Authorized users only | Restricted visibility |
| Logging | DEBUG on active packages | INFO, DEBUG when testing | INFO/WARN, controlled DEBUG |
| Data | Test data | Managed staging data | Real data, security policies enforced |
| Verification point | Endpoint/trace of a single request | End-to-end telemetry and security | Dashboards, alerts, pipeline, and smoke tests |

This table only illustrates how to design a policy. There is no single sampling rate suitable for every system, nor is it required to open all Actuator endpoints for Spring Modulith to emit metrics and spans.

## 8. Interpreting Signals: Module Graph, Metrics, Traces, Logs

To verify a modular application, distinguish **structure** from **behavior**:

- **Module graph:** Spring Modulith analyzes packages/APIs and dependencies, generating boundary documentation. This graph describes code structure.
- **Actuator `modulith`:** serves runtime module metadata when the corresponding component is enabled and the endpoint is reachable.
- **Metrics:** show trends across many executions such as request counts, latency, event publication counts, and JVM state.
- **Tracing:** follows a single sampled execution path, including spans and parent–child relationships.
- **Logs:** provide diagnostic context; trace ID/span ID or business keys help correlate records.

When production sampling is `0.05`, a request missing from the trace backend may simply have been **unsampled**. Do not conclude a module stopped being called solely from a missing span.

For event metrics, use low-cardinality values such as `environment`, `module.identifier`, or event type when supported by instrumentation; avoid turning `orderId`, customer email, or event UUIDs into **metric tags**, as they multiply label combinations and storage costs. Use business keys in logs/traces under appropriate security policies to link retries even when trace IDs change.

## 9. Environment Variables, Secrets, and Precedence

In practice, a single profile may be deployed across multiple namespaces and clusters. Rather than committing fixed collector addresses for every environment, supply them via deployment configuration.

Illustrative examples:

```text
# Staging:
SPRING_PROFILES_ACTIVE=staging
OTLP_TRACES_ENDPOINT=http://otel-collector.observability.svc:4318/v1/traces

# Production:
SPRING_PROFILES_ACTIVE=production
OTLP_TRACES_ENDPOINT=https://collector.example.internal/v1/traces
TRACING_SAMPLING_PROBABILITY=0.05
```

These addresses **are not ready-made endpoints**; they only work when real infrastructure provides the corresponding domains, collectors, TLS, and network policies. Never put tokens in URL variables or source code.

When the collector requires authentication, properties under `management.otlp.tracing.headers` in Spring Boot 3.5 can configure headers. Sensitive values should come from a secret manager or controlled runtime source. Production also requires retention policies and cost limits at the collector/backend; Spring profiles do not set those automatically.

If YAML changes have no effect, check the active profile and **higher-precedence configuration sources** such as environment variables or command-line arguments. Do not expose `/actuator/env` or `/actuator/configprops` publicly just to troubleshoot, as they can reveal system metadata.

## 10. Verification Workflow by Environment

### Local: Confirm Basic Operation

1. Start the collector, then launch the application with the `local` profile.
2. Confirm `/actuator/health` and `/actuator/modulith` are reachable on the expected port/path.
3. Invoke the business flow `order → inventory → payment`; look up spans in the backend.
4. Publish an event such as `OrderPlaced`; query the corresponding meter via `/actuator/metrics`.
5. Test an async listener; inspect trace context and business keys if it runs in a separate trace.
6. Compare module metadata against the module graph documentation generated during test/build.

### Staging: Confirm the Integration Pipeline

1. Deploy the same artifact with the `staging` profile and pass the staging collector URL.
2. Confirm the collector receives data and dashboards display the staging environment tag.
3. Exercise success/failure requests, event listeners, and retries to verify spans, metrics, and logs.
4. Audit security: who can reach `modulith`, `metrics`, and `prometheus`, and from which networks.
5. Verify observability under moderate load; monitor exporter/collector behavior.

### Production: Post-Release Verification

1. Confirm the `production` profile and the source of `OTLP_TRACES_ENDPOINT` and `TRACING_SAMPLING_PROBABILITY`.
2. Verify management endpoints are not exposed outside plan; confirm authorized scrapers still collect metrics.
3. Run a controlled business smoke test; check health, counters, logs, and sampled traces.
4. Monitor latency, error rates, event publications, and collector ingest/errors.
5. Keep a procedure ready to temporarily raise or lower sampling during incidents and restore normal levels afterward.

| Pass Criterion | Expected Evidence |
| --- | --- |
| Accurate module metadata | `/actuator/modulith` when authorized, or freshly generated module graph docs |
| Tracing works | Traces reach backend; spans match instrumented operations |
| Event metrics work | Meters appear after publishing events and are exported by the registry |
| Proper context propagation | Trace relationships match design, or clear business correlation exists |
| Proper security | Only authorized endpoints and network sources are permitted |
| Stable pipeline | Collector/exporter do not drop data abnormally |

## 11. Troubleshooting Common Issues

| Symptom | Possibilities | How to Check |
| --- | --- | --- |
| `/actuator/modulith` returns 404 | Missing starter, endpoint not exposed, wrong base path/profile | Check classpath, exposure, active profile |
| Endpoint returns 401/403 | Blocked by security policy | Check access permissions and `SecurityFilterChain` |
| `/actuator/prometheus` returns 404 | Missing registry or unexposed | Check `micrometer-registry-prometheus` and configuration |
| JVM metrics exist, event metrics missing | No events yet, missing instrumentation, or different meter name in this version | Publish a test event and inspect actual meter names |
| Backend has no traces | Sampling, missing bridge/exporter, collector not receiving, wrong endpoint | Check dependencies, OTLP HTTP URL `/v1/traces`, network, collector logs |
| HTTP traces exist, no module spans | Boundary not instrumented or not traversed during run | Check Modulith observability and executed call path |
| Listener has a different trace | Context lost across executor/broker or executed via later retry | Check task decorator, headers, and event IDs |
| Too many spans in production | High sampling or excessive span/cardinality volume | Check runtime config, traffic, ingest |
| Separate Actuator port still reachable externally | Ingress/load balancer/firewall routing the port | Check network policies and authentication |
| Staging telemetry mixed with production | Wrong tags, wrong collector URL/tenant | Check profile, environment tag, routing/backend |

Diagnose the pipeline in order: **instrumentation → Observation/Tracing bridge → exporter → collector → backend → dashboard**. Missing data at the final stage is not enough to claim a business module failed.

## 12. End-of-Lesson Lab

Given the `shop-modulith` application with `order`, `inventory`, `payment`, and `notification` modules, create a reviewable observability setup:

1. Create the four YAML files shown in the lesson, replacing illustrative ports/endpoints with parameters from your real learning environment.
2. Explain why `modulith` is exposed in local, whereas production does not expose it by default.
3. Send one successful order request and one failed payment request; use traces to determine which steps ran and where the error occurred.
4. Publish `OrderPlaced` and inspect the event counter. Why does the publish counter not prove the listener succeeded?
5. Move notification handling to an async executor; inspect span relationships and explain the context propagation mechanism.
6. Change sampling from `1.0` to `0.1` in a test environment; compare stored trace counts against aggregate metrics.
7. Write a deployment checklist for staging/production covering environment variables, collector, endpoint protection, metrics, tracing, logs, and config rollback capability.

**Expected outcome:** you produce environment-specific configurations, understand each dependency and endpoint's role, collect end-to-end observability evidence, and know how to combine the application module model with traces, metrics, and logs to inspect a running system.

## References

- [Spring Modulith 1.4 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/1.4/production-ready.html): Insight starter, Modulith Actuator, module traces, and event metrics.
- [Spring Modulith 1.4 — Compatibility Appendix](https://docs.spring.io/spring-modulith/reference/1.4/appendix.html): matching Spring Boot and Modulith lines.
- [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html): exposure, access, and security.
- [Spring Boot 3.5 — Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html): Micrometer registry and Prometheus.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): OpenTelemetry bridge, OTLP exporter, and sampling.
- [Spring Boot 3.5 — Observability](https://docs.spring.io/spring-boot/3.5/reference/actuator/observability.html): Observations and context propagation.

These sampling values, ports, hostnames, and profiles are **learning examples**. For a real application, verify version-specific APIs/config, access permissions, telemetry transport, and runtime test results before using in production.
