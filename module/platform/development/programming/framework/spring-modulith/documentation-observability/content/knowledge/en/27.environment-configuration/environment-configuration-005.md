# Managing Endpoints, Credentials, and Environment Tags

## 1. Why Is Environment Configuration Part of Observability?

In a Spring Boot application built with **Spring Modulith**, the module graph reveals architectural boundaries: which module provides an API, which module depends on which, and whether interactions match the design. At runtime, **Actuator, metrics, tracing, and context propagation** add the dynamic perspective: which modules requests and events traverse, where errors or latency occur, and how behavior varies across environments.

A frequent source of drift is inconsistent configuration of **endpoints**, **credentials**, and **environment tags**. For example, the `notifications` module in production still points to a notification sandbox; an expired collector token makes traces vanish; `/actuator/prometheus` is exposed publicly; or `staging` and `prod` metrics lack distinguishing labels so dashboards mix their data.

The lesson **"Managing Endpoints, Credentials, and Environment Tags"** belongs to the **Environment Configuration** chapter of module `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`. Its goal is to turn these three configuration groups into artifacts with clear ownership, lifecycles, testing, and security policies.

After this lesson, you will be able to:

1. Distinguish business endpoints, management endpoints, and telemetry ingest endpoints.
2. Separate `local/dev/staging/prod` values while deploying the exact same Spring Boot artifact.
3. Bind configuration using `@ConfigurationProperties` and fail fast on invalid settings at startup.
4. Supply credentials via a secret store or safe injection mechanism without leaking them in logs, traces, or config dumps.
5. Attach environment tags to metrics with bounded cardinality, distinguishing metric tags from trace attributes.
6. Secure Actuator, verify collector connectivity, and validate configuration at deploy time.

### 1.1. The Big Picture

```mermaid
flowchart LR
    subgraph A["Spring Boot + Spring Modulith"]
        O["Module orders"] --> N["Module notifications"]
        O --> P["Module payments"]
        M["Actuator /prometheus"] --- O
        T["Micrometer Tracing"] --- N
    end
    N -->|"HTTPS + credential"| X["Notification provider"]
    P -->|"HTTPS + credential"| Y["Payment provider"]
    T -->|"OTLP exporter"| C["Trace collector"]
    M -->|"Prometheus scrape"| S["Prometheus"]
    CFG["ConfigMap / env / Secret store"] --> A
    S --> D["Dashboard / Alert"]
    C --> D
```

**Application modules in Spring Modulith do not automatically become network services.** `orders` communicating with `notifications` via Java APIs or internal events typically needs no separate HTTP URL. Endpoints managed here are primarily **application boundaries with external systems**, **management/observability ports**, and **telemetry export collectors**. Do not introduce HTTP calls between modules just to give each module its own endpoint.

## 2. Classifying Endpoints Before Configuring

| Endpoint Type | Example | Connection Direction | Credentials or Access Control | How to Verify |
| --- | --- | --- | --- | --- |
| **Inbound business** | `/api/orders`, webhook | Client → application | JWT/OAuth2, mTLS, required policies | HTTP + security integration tests |
| **Outbound integration** | `https://inventory.example.internal` | Module adapter → partner | Bearer token, OAuth2 client, mTLS | Contract tests + smoke tests |
| **Management** | `/actuator/health`, `/actuator/prometheus` | Probe/Prometheus → application | Private network, RBAC/firewall, security chain | Access/status tests |
| **Trace export** | `https://collector.example.internal/v1/traces` | Application → OTLP collector | Token, mTLS, or workload identity | Verify spans reach backend |
| **Other** | OTLP metrics/log exporter | Application → backend | Per protocol/backend | End-to-end signals |

For any URL, consider **scheme, host, port, path, DNS, TLS trust, timeouts, authentication, retries, and proxies**. Updating the hostname while leaving an environment's old certificate or token in place still causes failures.

**OTLP traces and Prometheus metrics typically have opposite connection directions:** the application *pushes* spans to a collector, whereas Prometheus *scrapes* metrics from `/actuator/prometheus`. Do not collapse them into a single observability URL when backends use two distinct protocols.

### 2.1. Environment Matrix

| Property | Local | Dev | Staging | Production |
| --- | --- | --- | --- | --- |
| Partner endpoint | Mock `localhost` | Dev sandbox | Sandbox/near-prod | Production endpoint over TLS |
| Actuator endpoint | Loopback, debug as needed | Internal network | Dedicated monitoring network | Dedicated monitoring network, minimal routes |
| Trace collector | Local or disabled | Dev collector | Staging collector | Prod collector |
| Credentials | Mock values | Dev secrets | Staging secrets | Prod secrets, least privilege |
| Metric tag `environment` | `local` | `dev` | `staging` | `prod` |
| Trace sampling | High if debugging needed | Tuned for test load | Mirrors load simulation | Governed by SLOs, traffic, and cost |

This matrix is a **design example**, not a framework default. Each environment needs an owner, access rules, and deployment verification steps. A Spring profile name does not enforce network access or secret lifecycles by itself.

## 3. Organizing Spring Boot Configuration by Environment

### 3.1. Same Binary, Configuration Supplied at Deploy Time

A single Spring Boot build should be able to run in `dev`, `staging`, and `prod`, with connection URLs and secrets injected at deploy time. Spring Boot reads properties from `application.yml`, profile-specific files, environment variables, system properties, command-line arguments, or extended config sources. When a key is declared in multiple places, **higher-precedence property sources override lower ones**; check the exact precedence order of your running Spring Boot version when debugging.

The following `application.yml` example illustrates **Spring Boot 3.x + Actuator/Micrometer Tracing**:

```yaml
spring:
  application:
    name: order-platform

integrations:
  notification:
    base-url: ${NOTIFICATION_BASE_URL}
    connect-timeout: ${NOTIFICATION_CONNECT_TIMEOUT:2s}
    read-timeout: ${NOTIFICATION_READ_TIMEOUT:5s}

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    tags:
      application: ${spring.application.name}
      environment: ${DEPLOYMENT_ENV}
      region: ${DEPLOYMENT_REGION}
  tracing:
    sampling:
      probability: ${TRACING_SAMPLE_PROBABILITY:0.10}
  otlp:
    tracing:
      endpoint: ${OTLP_TRACES_ENDPOINT}
```

Each variable plays a specific role:

- `NOTIFICATION_BASE_URL` is a business endpoint; missing values should be caught before processing the first event.
- `NOTIFICATION_CONNECT_TIMEOUT`/`NOTIFICATION_READ_TIMEOUT` define connection and read budgets and **must actually be passed into the HTTP client**; declaring them in YAML alone does not make an HTTP client enforce timeouts.
- `DEPLOYMENT_ENV` and `DEPLOYMENT_REGION` are stable tags for Micrometer meters.
- `TRACING_SAMPLE_PROBABILITY` (from 0 to 1) controls trace sampling probability and does not guarantee every event gets a trace.
- `OTLP_TRACES_ENDPOINT` is a URL matching the protocol/collector, such as `/v1/traces` for OTLP HTTP/protobuf.

Variables without defaults are required whenever the corresponding feature is active. For local runs or tests without a collector, disable or omit the exporter explicitly via profiles and actual dependencies; **never silently send telemetry to live infrastructure**. Properties under `management.otlp.tracing` can change across major Spring Boot versions, so verify against your version's documentation before applying.

Example `application-local.yml` for development:

```yaml
integrations:
  notification:
    base-url: http://127.0.0.1:9090
management:
  tracing:
    sampling:
      probability: 1.0
```

Provide `DEPLOYMENT_ENV=local`, `DEPLOYMENT_REGION=local`, and `OTLP_TRACES_ENDPOINT=http://localhost:4318/v1/traces` if running a local collector. Without a collector, adjust tracing/exporter settings to suit local testing.

Example `application-prod.yml` containing only **non-secret** policy values:

```yaml
management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  tracing:
    sampling:
      probability: 0.05
```

Port `8081` is illustrative. Moving management to a dedicated port requires updating readiness probes, Service/Ingress definitions, Prometheus scraping, and firewalls to target the new port. A separate management port **does not provide authentication or network isolation by itself**.

Activate profiles from the deployment environment, such as `SPRING_PROFILES_ACTIVE=staging` or `prod`. Never hardcode `spring.profiles.active=prod` in shared configuration where unit tests could accidentally load production settings. On Kubernetes, use ConfigMaps for non-secret URLs/parameters and Secrets or an external secret store for credentials; audit service accounts and access permissions per environment.

### 3.2. Typed Configuration Binding and Fail-Fast Validation

A malformed URL might otherwise remain hidden until a listener handles its first event. Use `@ConfigurationProperties` to group related settings and validate them eagerly.

```java
package com.example.notifications.infrastructure;

import java.net.URI;
import java.time.Duration;

import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "integrations.notification")
public record NotificationClientProperties(
        @NotNull URI baseUrl,
        @NotNull Duration connectTimeout,
        @NotNull Duration readTimeout) {

    public NotificationClientProperties {
        if (baseUrl != null &&
                (baseUrl.getHost() == null ||
                 (!"http".equalsIgnoreCase(baseUrl.getScheme()) &&
                  !"https".equalsIgnoreCase(baseUrl.getScheme())))) {
            throw new IllegalArgumentException(
                    "Notification base-url must be an absolute HTTP(S) URL");
        }
        if (connectTimeout != null &&
                (connectTimeout.isNegative() || connectTimeout.isZero())) {
            throw new IllegalArgumentException(
                    "connect-timeout must be positive");
        }
        if (readTimeout != null &&
                (readTimeout.isNegative() || readTimeout.isZero())) {
            throw new IllegalArgumentException(
                    "read-timeout must be positive");
        }
    }
}
```

`Duration.isNegative()` and `isZero()` work on Java 17. `@NotNull` requires Bean Validation (commonly via `spring-boot-starter-validation`). Register the properties bean with `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(NotificationClientProperties.class)` on an appropriate configuration class:

```java
package com.example;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class OrderPlatformApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderPlatformApplication.class, args);
    }
}
```

Keep the adapter and its properties inside the `notifications` module; the Spring Boot composition root handles scanning and wiring. The `orders` module does not need to know the notification endpoint, avoiding pulling HTTP adapter dependencies into `orders`. This aligns configuration with the **application module boundaries** documented and verified by Spring Modulith.

Enforce the `https` scheme in production via dedicated policy checks; successfully parsing a `URI` **does not** prove the hostname, certificate, DNS, or network route is safe. Local mocks can run on `http://127.0.0.1`, while production must enforce TLS and trusted CAs.

## 4. Managing Credentials as a Security Lifecycle

### 4.1. Credential Types

| Type | Usage | Storage & Protection |
| --- | --- | --- |
| API/Bearer token | Providers, authenticated OTLP collectors | Secret store/secret injection, minimal scope |
| OAuth2 client secret | Client credentials for integrations | Secret store, rotated per policy |
| TLS private key/mTLS cert | Mutual authentication with partners | Secret volume/keystore, restricted read access |
| Trust store/CA | Server and certificate chain verification | Versioned, expiration-tracked, trust policy |
| Database password | JDBC/JPA event publication repository | Secret store and least-privilege account |

**Credentials are sensitive data, whereas endpoint URLs and environment tags are usually non-secret configuration**; however, URLs can contain query tokens, userinfo, or sensitive internal hostnames, so still review them before logging.

Example providing a token to an adapter from the environment without committing real values:

```java
package com.example.notifications.infrastructure;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class NotificationAuth {
    private final String bearerToken;

    public NotificationAuth(
            @Value("${NOTIFICATION_BEARER_TOKEN}") String bearerToken) {
        if (bearerToken == null || bearerToken.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing notification credential");
        }
        this.bearerToken = bearerToken;
    }

    public String authorizationHeader() {
        return "Bearer " + bearerToken;
    }

    // Do not generate a toString() containing bearerToken.
}
```

The HTTP adapter uses `authorizationHeader()` only when constructing requests and never logs the header value. This illustrates basic binding; if tokens rotate frequently, use an OAuth2 client/provider credential or a secret provider with appropriate caching and refresh rather than holding a startup-loaded token forever.

**Never place tokens in URL query strings** like `?apiKey=...` when the partner supports headers; URLs get written into access logs, reverse proxies, traces, and dashboards. If an external protocol mandates query tokens, enforce scrubbing across every telemetry layer.

### 4.2. Credentials for the OTLP Exporter

Traces can be sent to a collector over OTLP. When the collector requires a Bearer token, here is an example Spring Boot 3.x configuration with a header-capable exporter:

```yaml
management:
  otlp:
    tracing:
      endpoint: ${OTLP_TRACES_ENDPOINT}
      headers:
        Authorization: "Bearer ${OTLP_ACCESS_TOKEN}"
```

`OTLP_ACCESS_TOKEN` is supplied from a secret store at deploy time; never store real values in Git. Some collectors use mTLS or workload identity and require no Bearer token: match your infrastructure's exact authentication mechanism instead of adding an unused header. Verify property keys, protocols, and header requirements against your Boot/collector versions.

An application **failing to export traces can still process business traffic normally**. Monitor the exporter independently: HTTP 401/403 responses, TLS handshakes, exporter queues, SDK/collector logs and metrics, and smoke tests confirming spans actually appear in the backend. Increasing sampling will not fix authentication failures.

### 4.3. Rotation, Provisioning, and Revocation

Every credential should have a defined **owner, permission scope, environment, storage location, expiration, rotation procedure, and revocation procedure**. Rotation workflow:

1. Issue the new credential in the target system with least privilege for that environment.
2. Update the secret store; roll out or safely refresh workloads to pick up the new credential.
3. Verify HTTP integrations and the collector succeed with the new credential; monitor 401/403 counts and error rates.
4. Revoke the old credential once all instances have transitioned.
5. Record the change ID or secret version in audit logs, **never logging the token or private key**.

Environment variables inside a running process do not update automatically when a secret changes. Even mounted secret files will not reload an HTTP client or SSL context unless designed to do so; inspect client lifecycles and rollout plans. Keep `dev`, `staging`, and `prod` secrets strictly separate so a leaked token cannot expand access across environments.

### 4.4. Preventing Leaks Through Observability

Endpoints like `/actuator/env`, `/actuator/configprops`, thread dumps, HTTP debug logging, and tracing can accidentally expose configuration or request data. Spring Boot sanitizes sensitive values on certain endpoints, but **sanitization is not a substitute for access control**.

Practical rules:

- Do not publicly expose `env`, `configprops`, `heapdump`, `threaddump`, or `loggers`.
- Never write `Authorization`, `Cookie`, tokens, private keys, or certificate private material into metrics, traces, or logs.
- Never log `toString()` of a record holding secrets when catching binding exceptions.
- Redact headers and bodies before enabling HTTP client logging; log only sanitized hosts/paths.
- Restrict RBAC and network access to secret stores, exporters, and collectors by service account.
- Never disable SSL hostname validation or trust managers as a quick workaround for certificate errors; fix the trust store, SANs, certificate chain, and expiration.

## 5. Designing Environment Tags for Metrics

### 5.1. Tags Are Analytical Dimensions, Not Arbitrary Property Bags

A counter `integration.requests` only records total requests. Adding tags lets dashboards answer: which environment, module, outcome, and region produced those requests. Micrometer calls these **tags**; Prometheus uses the corresponding term **labels**.

| Tag | Example Values | Cardinality | Recommendation |
| --- | --- | --- | --- |
| `application` | `order-platform` | Low | Use consistent common tag |
| `environment` | `local/dev/staging/prod` | Low | Always present in shared environments |
| `region` | `ap-southeast-1` | Low | Use standard region names |
| `module` | `orders/notifications/payments` | Low, bounded | Useful alongside architecture graph |
| `operation` | `send-notification` | Low if allowlisted | Define stable operation names |
| `outcome` | `success/error/timeout` | Low | Standardize values |
| `exception.type` | Bounded list of normalized errors | Medium | Consider for critical metrics |
| `eventId`, `orderId` | Per-event UUIDs/IDs | **Very high** | **Never use as metric tags** |
| `fullUrl`, `exception.message` | Dynamic URLs/queries, error text | **Very high + potentially sensitive** | Never use as metric tags |

For instance, a service across 3 environments, 4 modules, 6 operations, and 3 outcomes produces **3 × 4 × 6 × 3 = 216** series *per metric*, before counting instances, statuses, or histogram buckets. Adding `orderId` with millions of values can overwhelm Prometheus time-series storage.

**Common tags** under `management.metrics.tags` apply to meters registered through Spring Boot's Micrometer configuration:

```yaml
management:
  metrics:
    tags:
      application: ${spring.application.name}
      environment: ${DEPLOYMENT_ENV}
      region: ${DEPLOYMENT_REGION}
```

Then instrument specific operations with tags **that do not duplicate common tags**:

```java
package com.example.notifications.infrastructure;

import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class NotificationMetrics {
    private final MeterRegistry registry;

    public NotificationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void completed(String outcome) {
        if (!"success".equals(outcome)
                && !"error".equals(outcome)
                && !"timeout".equals(outcome)) {
            throw new IllegalArgumentException("Unsupported outcome");
        }

        registry.counter(
                "app.integration.requests",
                "module", "notifications",
                "operation", "send-notification",
                "outcome", outcome)
                .increment();
    }
}
```

The name `app.integration.requests` is an illustrative **custom metric**, not a built-in Spring Modulith meter. This example allowlists `outcome` values to prevent dynamic strings from slipping into tags. Never pass raw response messages or URLs into `outcome`. If a unit test uses a `MeterRegistry` outside auto-configuration, common tags from application YAML may be absent; check test configuration or bind tags explicitly.

**Metric naming convention:** Micrometer commonly exports this counter as `app_integration_requests_total` in Prometheus. Always verify actual names via `/actuator/prometheus` because naming conventions vary by registry and version.

### 5.2. Tags for Spring Modulith Architecture

In a system with application modules `orders`, `payments`, and `notifications`, use a stable set of module names. If a module is renamed across deployments, dashboards and alerts must be updated accordingly. Useful dimensions include:

- `module=notifications`: module owning the processing logic.
- `operation=send-notification`: operation prone to failure.
- `outcome=error`: normalized result.
- `environment=prod`: deployment-supplied common tag.

Use the **module graph** or generated Spring Modulith architectural diagrams to identify valid modules and interactions. Runtime observability can instrument those interactions given compatible dependencies and configuration; **never assume Spring Modulith automatically generates custom business metrics or attaches a `module` tag to every application meter**.

If `notifications` is triggered by an asynchronous `OrderPaid` event, you can measure processing counts, retries, and latency under a normalized `event.type` such as `order-paid`, but never use `event.id` as a tag. Event replays after restarts can increment attempt counters; clearly distinguish **business events**, **listener invocations**, and **retry attempts** when naming meters.

### 5.3. Querying Prometheus by Environment

Once the application exports metrics and Prometheus scrapes them, illustrative queries include:

```promql
# Requests/sec of the notifications module by environment
sum by (environment) (
  rate(app_integration_requests_total{
    module="notifications",
    operation="send-notification"
  }[5m])
)

# Error rate of notification requests (5 minutes)
sum by (environment) (
  rate(app_integration_requests_total{
    module="notifications",
    outcome="error"
  }[5m])
)
/
clamp_min(
  sum by (environment) (
    rate(app_integration_requests_total{
      module="notifications"
    }[5m])
  ),
  0.001
)
```

This PromQL illustrates the custom meter above. Verify exact names and labels against `/actuator/prometheus` before adding them to dashboards. Over low-traffic windows, ratios can be noisy; pick windows and alert thresholds aligned with SLOs rather than drawing conclusions from a few requests.

**Never aggregate away `environment`** when comparing staging and prod independently. You can group by `application`/`region` for comparison, while avoiding high cardinality in dashboard queries too.

## 6. How Metric Tags Differ from Trace Attributes

A metric tag is a dimension of an aggregated time series. Trace/span attributes describe individual operations and are typically indexed or queried by a trace backend. Both incur cost and can carry sensitive data, yet serve different roles:

| Data | Metric Tag | Trace/Span Attribute | Structured Log |
| --- | --- | --- | --- |
| `environment`, `region` | Suitable | Suitable when configured as resource/span attributes | Suitable |
| `module`, `operation` | Suitable | Suitable | Suitable |
| Normalized `outcome` | Suitable | Suitable | Suitable |
| `eventId`/`orderId` | No | Only if data policy permits and needed for investigation | Common for correlation, PII-controlled |
| Bearer tokens, passwords | **Strictly prohibited** | **Strictly prohibited** | **Strictly prohibited** |
| Full stack traces | No | Only with suitable sampling/retention | Acceptable in protected logs after redaction |

`management.metrics.tags` attaches common tags to **Micrometer meters**; **it does not automatically populate OpenTelemetry trace resource attributes**. To unify service/environment names on traces, configure OpenTelemetry Resource/Observation/Tracing compatibly with your bridge/exporter and version; verify results in the backend rather than assuming one metrics property handles both.

### 6.1. Tracing Module Interactions

Example: a controller calls the `orders` module; after commit, an `OrderPaid` event triggers `notifications` to call a partner HTTP API. At runtime, tracing reveals how long each step takes, where errors occur, and whether context propagates.

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant O as orders module
    participant E as Event + executor
    participant N as notifications module
    participant X as Partner API
    participant C as Collector
    U->>O: POST /orders/{id}/pay
    O->>E: publish OrderPaid(eventId)
    E-->>N: async listener
    N->>X: HTTPS + auth token
    X-->>N: Response
    N-->>E: complete / exception
    O-->>U: HTTP response
    O--)C: spans (if sampled)
    N--)C: spans (if sampled)
```

For async listeners, propagating tracing context from the publisher thread to the executor thread requires proper propagation wiring. On Spring Framework versions supporting `ContextPropagatingTaskDecorator`, configure the `@Async` executor:

```java
package com.example.config;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.AsyncConfigurer;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class AsyncTracingConfiguration implements AsyncConfigurer {

    @Override
    public Executor getAsyncExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("modulith-events-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

This setup requires Micrometer Context Propagation/Observation, a compatible tracing bridge, and an exporter when shipping traces externally. Spring Modulith's `@ApplicationModuleListener` commonly combines transactional event handling with `@Async`; check which executor listeners actually use in your application, especially when multiple executors exist.

**In-process** context propagation does not restore a parent trace after an application restart or a delayed publication replay. Carry a durable `eventId`/`correlationId` in the event payload or publication metadata to link executions across logs and traces; never use those IDs as metric tags.

### 6.2. Version-Aligned Observability Dependencies

A common Gradle Kotlin DSL setup with **compatible Spring Boot 3.x / Spring Modulith versions**:

```kotlin
dependencies {
    implementation("org.springframework.modulith:spring-modulith-starter-core")
    implementation("org.springframework.modulith:spring-modulith-observability")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    // Choose a bridge compatible with your tracing backend and project BOM.
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    implementation("io.opentelemetry:opentelemetry-exporter-otlp")

    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Depending on version and setup, Spring Boot may provide different starters, exporters, or properties; **do not add illustrative dependencies merely because they appear in this lesson** if your stack already uses Zipkin, pure OpenTelemetry SDK, or another collector. Keep the Spring Boot BOM, Spring Modulith BOM, Micrometer, and OpenTelemetry aligned instead of mixing incompatible versions manually. The goal here is managing endpoints, credentials, and tags—not dictating one telemetry stack for every system.

## 7. Actuator: Endpoints Must Be Both Observable and Protected

Spring Boot Actuator provides health, metrics, and diagnostic endpoints. Enabling HTTP exposure via `management.endpoints.web.exposure.include` **only decides which endpoints are published over the web**; it does not enforce network access controls or authentication by itself. When Spring Security is present, verify your application's **SecurityFilterChain** and Actuator authorization rules.

A security-minded production configuration:

```yaml
management:
  server:
    port: 8081
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

Restrict ingress to port `8081` exclusively to kubelets/probes and monitoring infrastructure; if `prometheus` requires authentication, configure it to match your scraping mechanism (service account, TLS, network policy, proxy, or bearer token) rather than exposing it directly to the Internet. The `info` endpoint may include build metadata; review what data should be exposed.

**Least-privilege recommendations:**

- Liveness/readiness health checks need only what probes require; restrict health details to administrators.
- `prometheus` should be accessible only to authorized scrapers.
- `metrics` (Actuator JSON metrics) can aid debugging, but enable it only on controlled networks; omit it if the Prometheus endpoint already covers operations.
- `env`, `configprops`, `heapdump`, and other sensitive endpoints should stay unexposed unless guarded by strict security workflows.
- If management shares the business HTTP port, security rules must distinguish `/actuator/**` from business routes; if on a dedicated port, network policies are still mandatory.

Example check via `curl` from an authorized internal network:

```bash
curl -i http://127.0.0.1:8081/actuator/health
curl -i http://127.0.0.1:8081/actuator/prometheus
```

These commands are examples; actual ports may differ, and `prometheus` returns 404 if the Prometheus registry is missing or unexposed. `401/403` can be the **expected result** when an unauthorized client tests the endpoint; verify both authorized and unauthorized requests. Never disable security just to turn a smoke test green.

### 7.1. Distinguishing Operational Health

`/actuator/health` returning `UP` does not prove all external endpoints, tokens, and exporters are valid. An application can be alive and healthy yet fail to export traces because a collector token expired. Verify each capability independently:

- **Liveness:** the process is still running.
- **Readiness:** the application is ready to accept traffic per system criteria.
- **Integration connectivity:** partner DNS/TLS/credentials/timeouts, tested safely without triggering unintended side effects.
- **Telemetry pipeline:** registry holds metrics, scraper can reach it, collector receives spans, and dashboards filter by the right environment.
- **Application module health:** event/query flows across modules are not piling up backlogs or dropping data.

Do not tie non-essential collector failures directly into readiness if doing so triggers restart loops that drop more data; assess business impact against SLOs. Conversely, if a mandatory dependency is unreachable, surface clear signals and enforce an appropriate traffic-acceptance policy.

## 8. Validating Configuration via Tests and Smoke Tests

### 8.1. Testing Property Binding

Example verifying Spring Boot binds the URL and timeouts using the same configuration path used at runtime. Because the example defines required placeholders, the test supplies fake values **for the exact required keys**:

```java
package com.example.notifications.infrastructure;

import java.net.URI;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(properties = {
        "NOTIFICATION_BASE_URL=http://127.0.0.1:9090",
        "NOTIFICATION_CONNECT_TIMEOUT=3s",
        "NOTIFICATION_READ_TIMEOUT=6s",
        "NOTIFICATION_BEARER_TOKEN=fake-test-token",
        "DEPLOYMENT_ENV=test",
        "DEPLOYMENT_REGION=local",
        "OTLP_TRACES_ENDPOINT=http://127.0.0.1:4318/v1/traces"
})
class NotificationConfigurationTest {

    @Autowired
    NotificationClientProperties properties;

    @Test
    void bindsEnvironmentProperties() {
        assertEquals(URI.create("http://127.0.0.1:9090"),
                properties.baseUrl());
        assertEquals(Duration.ofSeconds(3),
                properties.connectTimeout());
        assertEquals(Duration.ofSeconds(6),
                properties.readTimeout());
    }
}
```

This tests **configuration binding**; it opens no network connections to notification providers or collectors. If full `@SpringBootTest` pulls in real databases/queues, use test slices or `ApplicationContextRunner` to isolate binding. Separate production-policy tests should verify HTTP endpoints are rejected or HTTPS is enforced, and missing required variables fail startup as expected.

### 8.2. Layer-by-Layer Endpoint and Credential Verification

| Layer | Goal | How to Execute | Do Not Infer |
| --- | --- | --- | --- |
| Unit test | Tag/outcome validation, URL parsing, timeouts | `SimpleMeterRegistry`, mock client | Does not prove network/TLS |
| Boot config test | Reading env/profile/`@ConfigurationProperties` | `@SpringBootTest` or `ApplicationContextRunner` | Does not prove a real token is valid |
| HTTP mock test | Adapter sends correct auth header, timeout, and path | In-test mock HTTP server | Does not prove production partner availability |
| Actuator integration | Required endpoints exist/absent and access rules apply | Web integration test against security config | Does not prove external scrapers can reach it |
| Staging smoke test | Real DNS, TLS, tokens, and collector work | Bounded request + canary trace | Does not prove every business scenario |
| Production canary | Routes, credentials, and tags match environment | Small rollout, inspect metrics/traces/logs | Does not prove customer data is automatically safe |

A complete smoke test should include the **deployment environment tag**, trigger an action with a synthetic correlation ID, and inspect the same time window in Prometheus and the trace backend. If metrics show `environment=staging` while traces land in the prod collector, telemetry environments are miswired.

### 8.3. Checking Cardinality and Sensitive Data

Do not merely assert that a metric exists. Measure time-series count before and after a batch of events with distinct IDs. For a meter using only fixed `module`, `operation`, and `outcome` tags, generating 10,000 additional `eventId` values **must not** create 10,000 new label combinations.

Send a test request carrying `Authorization: Bearer REDACT_ME_TEST` and inspect logs/traces for that string; if it appears, fix redaction before enabling verbose instrumentation in production. Always use unprivileged dummy tokens—never real credentials—as test fixtures.

## 9. Deployment Workflow and Troubleshooting

### 9.1. Pre-Release Checklist

1. **Endpoints:** verify outbound URLs, TLS, hostnames, timeouts, ports/paths, and reachability from the target environment; zero sandbox URLs in production.
2. **Credentials:** verify secret sources, scopes, expirations, rotation plan, zero real secrets in Git, and clear startup failure when a secret is missing.
3. **Actuator:** expose only necessary routes; test both allowed and denied access; ensure scrapers/probes hit the right port.
4. **Metrics:** `application`, `environment`, and `region` tags are consistent; `module`/`operation`/`outcome` follow fixed sets; no IDs or tokens in tags.
5. **Tracing:** exporter targets the right collector, protocol, and credentials; expected spans appear per sampling; context propagation works across async listeners where supported.
6. **Module graph:** observed dependencies match permitted Spring Modulith boundaries; adapter modules own their own endpoints and credentials.
7. **Rollback:** configuration/secret changes have a safe revert path; understand multi-replica rollout order and when old tokens can be revoked.

### 9.2. Diagnostic Table

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| App fails startup reporting missing placeholder | Env var or secret not injected | Property sources, scope, active profile, env var names |
| App runs but notifications fail with 401 | Wrong/expired/cross-environment token | Secret version, auth header, token scope |
| HTTP client throws PKIX/TLS error | Invalid trust store or certificate chain | CA, hostname/SAN, mTLS config, expiration |
| `/actuator/prometheus` returns 404 | Missing registry, unexposed endpoint, wrong port/base-path | Prometheus dependency, management config |
| `/actuator/prometheus` returns 403 | Security policy blocks scraper | Service identity, network policy, auth rules |
| Staging metrics appear on prod dashboard | Shared scrape config, datasource, or missing env tag | `environment` label, scrape job, tenant |
| Collector receives no spans while metrics look fine | Exporter endpoint/token/protocol/sampling misconfigured | OTLP logs, 401/403 errors, sampling rate, collector pipeline |
| Every event creates a new time series | Dynamic IDs attached to metric tags | Label list, meter instrumentation, cardinality |
| Trace breaks when async listener runs | Context not propagated across threads | Executor, `TaskDecorator`, Micrometer bridge |
| Post-restart trace has a new trace ID | Prior in-memory context lost upon replay | Link executions via durable event/correlation IDs |

**How to frame an investigation:** identify which signal is wrong (business request, metrics, traces, or logs), then inspect the corresponding endpoint and credential. Never conclude an event was lost merely because a trace is missing; cross-check the publication registry, metrics, and business records.

## 10. Comprehensive Scenario Exercise

**Context:** The `order-platform` application has three application modules: `orders`, `payments`, and `notifications`. Production runs in region `ap-southeast-1`. `notifications` calls an external partner and handles asynchronous events; the application uses Prometheus metrics and OTLP tracing.

Failure scenario:

- After a rollout, the Prometheus dashboard mixes `staging` and `prod` data.
- `notifications` still sends HTTP requests successfully, yet module traces vanish.
- A teammate proposes adding `orderId` to every metric label to make debugging easier.
- A collector secret was rotated, but old pods have not restarted yet.

Resolve the issues in order:

1. Verify common tags `application=order-platform`, `environment=prod`, and `region=ap-southeast-1` in deployment config; inspect actual labels in Prometheus.
2. Check that `OTLP_TRACES_ENDPOINT` targets the production collector, authentication is valid, and sampling and the exporter are enabled.
3. Confirm the new credential has reached **every pod**; if the client reads secrets from env vars at startup, perform a zero-downtime rolling restart before revoking the old token.
4. Refuse adding `orderId` to metric labels. Keep `module`/`operation`/`outcome` in metrics; put `eventId` or `orderId` in logs/traces where data policies permit.
5. Run a smoke test via an event/HTTP call with a synthetic ID, verifying metrics under `environment` and traces in the right collector.
6. Cross-check the module graph: the outbound notification adapter remains owned by `notifications`; do not move URLs/credentials into `orders` merely for configuration convenience.
7. Add alerts for collector authentication failures and dashboards missing the `environment` label to catch regressions early.

**Expected outcome:** production never calls the wrong endpoint, each environment's credentials stay isolated, Actuator serves only authorized clients, metrics carry stable distinguishing labels, traces reach the right backend, and sufficient correlation exists to follow interactions across application modules.

### Self-Assessment Questions

1. Why do internal Java modules in Spring Modulith typically not need separate HTTP endpoints?
2. Is `management.endpoints.web.exposure.include=prometheus` sufficient to secure monitoring data?
3. When `/actuator/health` stays `UP` yet traces disappear, which endpoints and credentials should you check first?
4. If `management.metrics.tags.environment` is configured, can you assume every span in the trace backend automatically carries `environment`? Why or why not?
5. When a secret changes in a secret manager, does every running Java process pick it up immediately?
6. Why is `eventId` helpful in logs yet dangerous for Prometheus cardinality?
7. When using `@ApplicationModuleListener`, what must you verify so trace context crosses the executor?
8. What tests catch a production application accidentally calling a notification sandbox?
9. Why does a collector authentication failure not necessarily imply a business logic failure?
10. Comparing the module graph against metrics and traces helps detect what kinds of architectural or configuration drift?

**Operational principle:** endpoints must target the right systems, credentials must be provisioned and rotated safely, and environment tags must distinguish signals without causing time-series explosions. Organized around application module boundaries and verified in both configuration and runtime telemetry, these three pillars ensure Spring Modulith architectural docs, Actuator metrics, and distributed tracing faithfully reflect the running system.
