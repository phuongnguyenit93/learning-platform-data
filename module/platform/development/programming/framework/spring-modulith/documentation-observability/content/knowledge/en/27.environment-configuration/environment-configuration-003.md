# Staging Profile for Testing Real Backends

## 1. Role of the Staging Profile

In a Spring Boot application organized into **application modules** with Spring Modulith, local testing only proves part of the behavior. An application can start up and pass all unit tests, yet configuration, transaction, or context propagation errors only surface when running against real PostgreSQL, HTTP services, an OpenTelemetry Collector, and a trace backend.

This lesson belongs to the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module and the **Environment Configuration** chapter. Its goal is to use a **Spring `staging` profile** to test the application on dedicated staging infrastructure while correlating the **module graph, Spring Boot Actuator, event metrics, tracing, and context propagation** against actual module runtime behavior.

The phrase **real backends** covers two groups of resources:

- **Business backends:** databases, APIs, message brokers, or integration services genuinely deployed in the staging environment. They execute real protocols and persist state, unlike mocks/stubs returning fixed responses.
- **Observability backends:** the OTLP collector, trace store (such as Jaeger or Tempo), Prometheus, and centralized logging; they must genuinely receive telemetry to prove the pipeline works.

These backends use only test data and staging credentials, isolated from production.

After this lesson, learners will know how to:

1. Split shared configuration and `staging`-profile configuration.
2. Inject URLs, credentials, sampling rates, and Actuator settings without putting secrets in source code.
3. Deploy the exact same artifact against real staging backends and verify effective configuration values.
4. Verify the flow: request → event publication → async listener → side effect.
5. Track requests, events, and module interactions using traces, logs, metrics, and the registry.
6. Design smoke tests, failure/retry tests, and pre-release acceptance criteria.

> Examples use Java 17+, Spring Boot 3.x, Spring Modulith with a compatible BOM, and Micrometer Tracing. Dependency names, properties, and automatic spans can vary across versions; verify against the version you use. All hostnames in this guide are illustrative.

## 2. Where Must Staging Resemble Production?

A Spring profile selects configuration and beans; **a profile does not provision infrastructure**. Meaningful staging requires real databases, networking, secrets, migrations, executors, and telemetry pipelines.

| Aspect | Local / Development | Staging | Production |
| --- | --- | --- | --- |
| Purpose | Fast development | Integration and operational verification | Serving end users |
| Database | May use Testcontainers | Staging PostgreSQL + real migrations | Production database |
| External API | May mock | Staging API over network/TLS | Production API |
| Event publication | May test in-memory | Persistent registry when required | Persistent registry, monitoring |
| Traces | May use local collector | Staging collector and trace backend | Production trace pipeline |
| Metrics | Local inspection | Actuator + staging Prometheus/Grafana | SLO-driven monitoring |
| Data | Local fixtures | Synthetic data with cleanup | Real user data |
| Sampling | Can be high | High for labs, tuned to load | Cost-conscious policy |

Useful staging matches production in decisive properties: datastore type, transaction boundaries, security setup, async execution mechanics, downstream protocols, and exporters. Machine sizing does not have to match production if the goal is not load testing.

**Three staging issues to catch:** a request returns 200 before the listener finishes; an event is published even though the source transaction rolls back; a trace exporter is configured yet the collector/backend receives no spans.

## 3. Spring Modulith Application Model in Staging

Suppose an ordering application has two modules in the same JVM:

- **orders:** creates orders and publishes `OrderPlaced`.
- **fulfillment:** receives the event, records fulfillment work, and may call a staging external API.

~~~mermaid
flowchart LR
    T[Client / CI smoke test] --> A[Spring Boot staging]
    subgraph M[Spring Modulith in the same JVM]
        O[orders] -->|OrderPlaced| F[fulfillment]
    end
    A --> M
    M --> P[(PostgreSQL staging)]
    M --> X[External HTTP API staging]
    M -->|OTLP spans| C[OTel Collector staging]
    C --> J[Jaeger / Tempo staging]
    M -->|Actuator metrics| E[Metrics endpoint]
    R[Prometheus staging] -->|Scrape| E
    M --> L[Structured logs staging]
~~~

The diagram highlights four boundaries to understand:

1. **Module boundary:** `orders` and `fulfillment` are logically independent application modules by design, yet still run in the same JVM. Spring application events do not automatically become network messages.
2. **Transaction boundary:** persisting the order, committing, and post-commit listener processing occur at distinct points in time.
3. **Thread boundary:** async listeners run on an executor; tracing context is not automatically propagated.
4. **Infrastructure boundary:** PostgreSQL, the external HTTP service, and the Collector live outside the process; networking, credentials, and end-to-end delivery must be verified.

During testing, verify each boundary rather than merely calling an API and checking for HTTP 200.

## 4. Configuration File Structure

Organize configuration resources following Spring Boot conventions:

~~~text
src/main/resources/
  application.yml
  application-local.yml
  application-staging.yml
  application-prod.yml
~~~

`application.yml` holds shared defaults, while `application-staging.yml` overrides values for staging. This approach is cleaner than duplicating `@Configuration` classes per environment when logic stays identical.

### 4.1. application.yml — Shared Configuration

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true

logging:
  level:
    root: INFO
~~~

The shared defaults expose only minimal Actuator information. Staging can add metric endpoints while protecting access.

### 4.2. application-staging.yml — Real Backends

~~~yaml
spring:
  datasource:
    url: ${STAGING_JDBC_URL}
    username: ${STAGING_DB_USER}
    password: ${STAGING_DB_PASSWORD}
    hikari:
      maximum-pool-size: 8

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: ${spring.application.name}
      environment: staging
  tracing:
    sampling:
      probability: ${STAGING_TRACING_SAMPLE_PROBABILITY:1.0}
  otlp:
    tracing:
      endpoint: ${STAGING_OTLP_TRACES_ENDPOINT}

integration:
  fulfillment:
    base-url: ${STAGING_FULFILLMENT_BASE_URL}

logging:
  pattern:
    level: "%5p [${spring.application.name:},traceId=%X{traceId:-},spanId=%X{spanId:-}]"
~~~

**Exact explanation of each group:**

- **spring.datasource:** connects to the staging database using runtime-injected credentials.
- **management.tracing.sampling.probability:** trace sampling rate; `1.0` helps in small labs but increases overhead under high load.
- **management.otlp.tracing.endpoint:** the **OTLP HTTP** endpoint receiving traces, such as `/v1/traces`; the collector must still be configured to forward to the backend.
- **management.endpoints.web.exposure:** exposes metrics/Prometheus endpoints; still requires the appropriate registry and access policy.
- **management.metrics.tags.environment:** bounded-cardinality tag distinguishing staging metrics.
- **integration.fulfillment.base-url:** a **custom property**; a `@ConfigurationProperties` class or client adapter must read it. Spring Boot will not call an external API merely because this key exists.
- **logging.pattern.level:** inserts `traceId` and `spanId` from MDC when the tracing bridge/context logging is active; fields can be empty when there is no active trace.

A sample set of environment variables:

~~~text
SPRING_PROFILES_ACTIVE=staging
STAGING_JDBC_URL=jdbc:postgresql://postgres.staging.internal:5432/shop_staging
STAGING_DB_USER=shop_staging_app
STAGING_DB_PASSWORD=<injected-by-secret-manager>
STAGING_OTLP_TRACES_ENDPOINT=http://otel-collector.staging.internal:4318/v1/traces
STAGING_FULFILLMENT_BASE_URL=https://fulfillment.staging.example.test
STAGING_TRACING_SAMPLE_PROBABILITY=1.0
~~~

The list above is illustrative, not a shared secrets file. Deployments should use Kubernetes Secrets, a secret manager, or equivalent mechanisms; never commit passwords, tokens, or private keys.

### 4.3. Profile Activation Rules

Activate via command line:

~~~bash
java -jar shop-modulith.jar --spring.profiles.active=staging
~~~

Or inject the environment variable `SPRING_PROFILES_ACTIVE=staging` when running containers.

Key points to remember:

- **Never put `spring.profiles.active` inside `application-staging.yml`** to activate that same profile; supply it externally outside profile-specific files.
- `spring.config.activate.on-profile` is for conditional YAML documents when multiple documents must live in one file.
- Environment variables / command-line flags override YAML values according to Spring Boot's property precedence.
- Avoid mixing `staging` and `prod` profiles in the same deployment, as unintended overrides can point staging at production resources.
- Use the **exact same artifact/image digest** across staging and production; only configuration and secrets change at deploy time.

## 5. Observability and Event Registry Dependencies

Gradle example where compatible Spring Boot / Spring Modulith BOMs already manage versions:

~~~groovy
dependencies {
    implementation("org.springframework.modulith:spring-modulith-starter-core")
    implementation("org.springframework.modulith:spring-modulith-starter-observability")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")

    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")

    // Needed if you want to use /actuator/prometheus:
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    // Select when using a persistent JDBC event publication registry:
    implementation("org.springframework.modulith:spring-modulith-starter-jdbc")
}
~~~

Real projects may also need Spring Web, Spring Data, Flyway/Liquibase, HTTP clients, and security. Depending on the version, artifact names or auto-configuration mechanics can vary; align your BOM before finalizing the design.

**Do not assume adding the JDBC starter automatically creates all tables.** A persistent event publication registry requires a schema/database compatible with the implementation in use and migrations or initializers matching that exact version's documentation. Migrations should run in the pipeline before smoke tests.

If the project already includes another event registry implementation, avoid registering multiple implementations simultaneously.

## 6. Real Integration Clients Must Read Staging Configuration

A service can boot under the right profile yet still call a mock server via a hardcoded URL in Java. Maintain a single adapter reading the endpoint from configuration:

~~~java
import java.net.URI;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "integration.fulfillment")
public record FulfillmentClientProperties(URI baseUrl) {
}
~~~

Register the record with `@ConfigurationPropertiesScan` on the Spring Boot application or `@EnableConfigurationProperties(FulfillmentClientProperties.class)` in configuration. The client injects `FulfillmentClientProperties` and uses `baseUrl()` to configure the real HTTP client.

Distinguish clearly:

- **fulfillment module:** an in-JVM component following the module graph.
- **fulfillment API:** an out-of-process backend that the module may call over HTTP.

For outbound HTTP, also configure connect/read timeouts, auth, TLS trust, bounded retries, and tracing header propagation. Do not disable TLS verification just to make smoke tests pass certificate errors.

## 7. Observing Event Publication and Async Listeners in Staging

Example flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant H as HTTP request
    participant O as orders
    participant DB as PostgreSQL staging
    participant R as Publication registry
    participant F as fulfillment listener
    participant B as External API staging
    H->>O: POST /orders
    O->>DB: Save Order
    O->>R: Record publication in transaction
    O->>O: publishEvent(OrderPlaced)
    O->>DB: Commit transaction
    O-->>H: HTTP response
    O-->>F: Post-commit async dispatch
    F->>B: Call real API
    B-->>F: Response
    F->>DB: Commit side effect
    F->>R: Completion when listener succeeds
~~~

This is a **conceptual** diagram for a transactional application module listener with a persistent publication registry. Internal operation ordering between the event infrastructure and registry depends on implementation and transaction phases; do not treat the diagram as an exact SQL or thread-scheduling guarantee.

### Sample Event and Listener

~~~java
// Public API in module orders
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID eventId, UUID orderId) {
}
~~~

~~~java
// Module fulfillment
package com.example.shop.fulfillment;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderPlaced;

@Component
public class OrderPlacedListener {

    private final FulfillmentService service;

    public OrderPlacedListener(FulfillmentService service) {
        this.service = service;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        service.handle(event.orderId(), event.eventId());
    }
}
~~~

`FulfillmentService` is the application business service to implement. In compatible Spring Modulith versions, `@ApplicationModuleListener` carries asynchronous, post-commit, separate-transaction semantics. Consequently, the HTTP request can return before the listener completes.

To trace an event across retries, give the event a stable **eventId**; keep the original ID when replaying the same publication. `eventId` can be placed in structured logs or controlled span attributes, but **never in metric tags** due to high cardinality.

### What Does the Event Publication Registry Prove?

With a persistent registry, the system records publications targeted at listeners and marks them completed upon processing outcome. Incomplete records aid diagnostics and recovery workflows appropriate to the version/configuration.

| Evidence | Valid Conclusion | Insufficient to Conclude |
| --- | --- | --- |
| HTTP 200/201 | Controller responded successfully | Listener has finished |
| `published` log | `publishEvent` was invoked | Transaction committed |
| Order record exists | Order state was durably saved | Fulfillment side effect succeeded |
| Listener-start log | Listener began a processing attempt | Fulfillment transaction committed |
| Consume span ended | Instrumented block finished | Publication registry marked completed |
| Publication completed | Registry confirms per its semantics | No duplicate side effect ever occurred |
| Single fulfillment record | Side effect satisfies postcondition | All traces/logs were exported |

If the process crashes after the side effect commits but before the registry records completion, a retry can reprocess the same event. Design **idempotency** around `eventId`/`orderId` and unique constraints rather than assuming exactly-once delivery.

## 8. Real Tracing: From Application to Jaeger or Tempo

Configuring an exporter is only the first step. A trace must traverse:

1. Spring Boot or custom Observations create spans.
2. Micrometer Tracing bridge translates data to OpenTelemetry.
3. OTLP exporter sends spans to the staging Collector.
4. Collector forwards along its configured pipeline.
5. Trace backend receives and serves queryable spans.

Seeing only an "application started" log or `/actuator/health` reporting `UP` **does not prove** steps 3–5 succeed.

### Adding Intentional Observations

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public class EventObservationSupport {
    private final ObservationRegistry registry;

    public EventObservationSupport(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void observePublish(Runnable callback) {
        Observation.createNotStarted("business.event.publish", registry)
            .lowCardinalityKeyValue("module", "orders")
            .lowCardinalityKeyValue("event.type", "OrderPlaced")
            .observe(callback);
    }

    public void observeConsume(Runnable callback) {
        Observation.createNotStarted("business.event.consume", registry)
            .lowCardinalityKeyValue("module", "fulfillment")
            .lowCardinalityKeyValue("event.type", "OrderPlaced")
            .observe(callback);
    }
}
~~~

Invoke `observePublish(() -> publisher.publishEvent(event))` in `orders` and `observeConsume(() -> service.handle(...))` in the listener in real flows. The publish observation measures the duration of the publish call, **not the total time until the listener finishes**. Custom span names may overlap with automatic instrumentation; inspect traces to avoid redundant spans.

### Context Propagation Across Executors

Async listeners run on another thread, so the parent trace and MDC may not carry over to worker threads. With Spring Framework supporting `ContextPropagatingTaskDecorator` (6.1+), configure:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncEventConfiguration {

    @Bean(name = "taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("event-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

If the application defines multiple executors, verify that `@ApplicationModuleListener` actually runs on the decorated executor. The decorator **only captures active context when the task is submitted**; if the publish span has already ended and no suitable parent context exists post-commit, the listener may still start a new trace. Linking across traces via `eventId` remains essential.

Do not blindly propagate thread-local transactions or security principals from the request thread into listeners. Listeners run in their own transactions and must authenticate/authorize per business requirements.

## 9. Metrics and Actuator in Staging

Enabling Actuator does not mean every required metric appears automatically. Verify meters are registered, traffic flows, and the registry/exporter genuinely receives data.

| Metric Category | Operational Value |
| --- | --- |
| HTTP request count/duration | Assess API latency and errors |
| Event publish attempts | Frequency of publish calls |
| Listener attempts, success/failure | Measure failure rate and retries |
| Listener duration | Spot slow processing inside modules |
| Outstanding event publications | Detect registry backlog |
| Executor active threads, queue depth | Diagnose listener delays |
| Hikari connection pool | Detect connection exhaustion |
| Outbound HTTP latency/error | Diagnose slow staging backends |

If automatic listener metrics are absent, add counters/timers via Micrometer. Use bounded-cardinality tags such as `module`, `event.type`, and `outcome`; avoid using `eventId`, `orderId`, or `traceId` as labels.

Sample verification commands (substitute your system's real URL):

~~~bash
curl -i "https://shop.staging.example.test/actuator/health"
curl -i "https://shop.staging.example.test/actuator/health/readiness"
curl -i "https://shop.staging.example.test/actuator/metrics"
curl -i "https://shop.staging.example.test/actuator/prometheus"
~~~

Endpoints return data only if exposed, backed by the right dependencies, and permitted for the client. The readiness endpoint exists only if probes/health groups are enabled. `/actuator/prometheus` requires the Prometheus registry; new metrics may appear only after the first request.

A health status of `UP` does not prove the collector and external API work unless dedicated indicators exist. Do not mechanically tie readiness to every non-essential service; follow system policy.

## 10. Module Graph and Runtime Traces Check Two Different Things

Generate the module graph and verify inter-module dependencies in CI:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModulithArchitectureTests {

    @Test
    void verifyModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }

    @Test
    void generateDocs() {
        var modules = ApplicationModules.of(ShopApplication.class);
        new Documenter(modules).writeDocumentation();
    }
}
~~~

`ShopApplication` is an assumed entrypoint; adapt it to your project and declare suitable docs/test dependencies. Run these checks on the **exact same source commit** as the artifact deployed to staging.

- **Module graph** describes structural relationships and published interfaces.
- **Traces** reflect one real execution path, with timestamps and durations.
- **Logs/`eventId`** correlate multiple attempts and multiple traces.
- **Registry/database** confirms saved postconditions and incomplete publications.
- **Metrics** describe environment-wide trends.

Do not substitute traces for architecture tests because no single request covers every dependency. Do not use the graph to claim a listener just ran successfully because the graph holds no runtime state.

## 11. End-to-End Smoke Test Against Staging Backends

A staging smoke test must call the **real deployed instance** over the network and inspect out-of-process evidence. The APIs below are illustrative; replace them with your application's routes and schemas.

### 11.1. Pre-Write Checks

1. Confirm API URLs point to staging, with no production hostnames.
2. Verify active profiles / environment variables expose no secrets in logs or uncontrolled deployment outputs.
3. Verify database migrations and schema readiness.
4. Confirm network reachability to staging backends, the OTLP Collector, and metrics sinks.
5. Check health/readiness and confirm no notable startup errors.

### 11.2. Send a Test Data Creation Request

~~~bash
curl -i -X POST "https://shop.staging.example.test/api/orders" \
  -H "Content-Type: application/json" \
  -H "X-Test-Run: stg-smoke-001" \
  --data '{"clientReference":"STG-SMOKE-001","items":[{"sku":"TEST-1","quantity":1}]}'
~~~

After the request, verify in order:

1. The response satisfies the contract and returns an order/correlation identifier.
2. The staging database has the committed order.
3. Logs/module `orders` show `OrderPlaced` with `orderId`/`eventId`.
4. The `fulfillment` listener actually ran and committed a side effect.
5. The publication is marked completed if using a registry.
6. The trace backend shows the `orders` request/span and allows finding the listener span via the same `traceId` or `eventId`.
7. Prometheus/Actuator reflects the request and event attempts.

**Do not stop at HTTP 200:** post-commit listeners run independently; tests must poll postconditions with a bounded timeout and fail if exceeded.

### 11.3. Controlled Failure Case

Use a test fixture that triggers an error in the **staging** fulfillment backend (for example, a dedicated SKU reserved for simulating downstream failures):

1. Send a valid request so `orders` commits and publishes the event.
2. Confirm the listener starts and reports the scoped error.
3. Inspect failure logs/traces/metrics and the outstanding publication.
4. Clear the error condition and execute retry/resubmit according to the configured mechanism.
5. Verify the final side effect has only a single valid record thanks to idempotency.
6. Confirm the registry marks completion according to your implementation.

Never trigger failure injection in production. Without idempotency, never retry repeatedly because side effects can be duplicated.

### 11.4. Minimum Test Matrix

| Test | How to Verify | Expected |
| --- | --- | --- |
| Active profile | Check deployment and startup logs | Exactly `staging` |
| Database | Create/read a test order | Staging PostgreSQL actually persists data |
| External API | Inspect request on target backend | Calls the staging service |
| OTLP traces | Query trace in staging Jaeger/Tempo | Spans carry correct service and timestamps |
| Metrics | Generate traffic then query meters | Valid values/series appear |
| Async listener | Await committed postcondition | Side effect succeeds |
| Failure | Force listener to throw | Failure recorded, no false completion |
| Recovery | Controlled retry | No duplicate records created |
| Module boundary | Run `ApplicationModules.verify()` | Zero dependency violations |
| Access control | Call Actuator from unauthorized source | Rejected per policy |

## 12. Suggested CI/CD Pipeline

~~~mermaid
flowchart TD
    A[Commit] --> B[Build + unit tests]
    B --> C[ApplicationModules.verify + docs]
    C --> D[Integration tests/Testcontainers]
    D --> E[Package image with digest]
    E --> F[Deploy to staging]
    F --> G[Inject profile + secrets]
    G --> H[Readiness + migration]
    H --> I[Smoke test API/events]
    I --> J[Correlate traces/metrics/registry]
    J --> K{Criteria met?}
    K -- Yes --> L[Allow next release step]
    K -- No --> M[Block release and investigate]
~~~

Do not use the `staging` profile for all unit tests: if unit tests accidentally touch a shared database or external HTTP service, they become slow, non-reproducible, and pollute data. Unit/integration tests use selective mocks or Testcontainers; **post-deploy smoke tests** target real staging backends.

Archive evidence for every test run: commit/image digest, timestamp, database schema version, test run ID, `eventId`, `traceId` (if available), postconditions, and publication status. These records help cross-check when the same artifact moves to another environment.

## 13. Diagnosing Common Staging Issues

| Symptom | Likely Cause | Investigation Step |
| --- | --- | --- |
| Startup succeeds but calls mock | Wrong profile/URL or mock bean still active | Check active profiles, effective config, and outbound logs |
| Health UP but no traces | Missing bridge/exporter, sampling, wrong endpoint, collector pipeline issue | Check exporter logs, collector receive/export, and backend |
| Publisher trace exists, listener missing | Listener hasn't run, lost context, uninstrumented, or sampled out | Search for `eventId` in logs/registry first |
| Listener logs finish but DB un-updated | Transaction rolled back or writing to wrong DB | Check datasource and commit |
| Publication stays outstanding | Listener error, mid-flight restart, migration/serialization issue | Check registry, exceptions, and resubmit procedure |
| Listener runs repeatedly | Retry or resubmission | Check idempotency/unique constraints and attempt counts |
| `/actuator/prometheus` returns 404 | Missing Prometheus registry or unexposed endpoint | Check dependencies, endpoint discovery, and security |
| Collector has spans but Jaeger doesn't | Pipeline/backend exporter, permissions, or filtering/sampling | Check collector logs and query by time/service |
| Metrics explode in series count | `orderId`/`eventId`/`traceId` used as tags | Redesign tags with low cardinality |
| Staging touches prod resources | Cross-wired secret/hostname/namespace | Check network isolation, service accounts, and secret mapping |

### Procedure for Investigating an Unfulfilled Order

First extract `orderId` and `eventId` from `orders` logs. Confirm the order-creation transaction committed, inspect the publication in the registry, find all listener attempts by `eventId`, open the corresponding traces, and check the fulfillment database plus requests on the staging external API. If traces split across two threads, continue linking via `eventId`; a different `traceId` alone does not prove an event was lost. Only resubmit after verifying whether the side effect may already exist.

## 14. Staging Operations and Security

- **Resource isolation:** staging uses dedicated databases, credentials, network policies, OTLP tenants, and log retention. Never use real customer data unless formally anonymized and explicitly authorized.
- **No secrets in source:** passwords, API keys, and certificate private keys come from a secret manager; avoid logging sensitive config during debugging.
- **Protect Actuator:** health can be opened per policy; metrics/Prometheus/module endpoints require private networks or appropriate auth.
- **Control trace costs:** 100% sampling suits small labs; production and high-load staging need appropriate sampling/retention.
- **Set timeouts and backpressure:** bound executor queues, connection pools, retries, and HTTP timeouts; watch for bottlenecks as listener volume grows.
- **Embrace at-least-once:** persistent publication and retries do not replace idempotency; monitor outstanding backlogs over time.
- **Reconcile configuration:** same artifact, different environment values; list intentional differences and keep production URLs out of staging.
- **Clean up test data:** generate unique test IDs per run; clean up only after listeners and downstream integrations finish processing.

## 15. Exercises and Completion Criteria

**Exercise A — Connect real backends.** Configure `application-staging.yml` with staging PostgreSQL, OTLP Collector, and external API. Deploy the built artifact and run a smoke test checking both the response and database state. Intentionally shut down one component in a controlled test to see how health, logs, and errors reflect it.

**Exercise B — Trace module interaction.** Use Spring Modulith to build `orders`/`fulfillment` modules and the `OrderPlaced` event. Extract `eventId` from logs, locate traces for the request and listener, and verify registry state and postconditions. Experiment with executor settings to understand context propagation.

**Exercise C — Failure and retry.** Cause the listener to fail once, observe the outstanding publication, and investigate via traces/metrics. Then allow reprocessing and verify unique constraints/idempotency prevent duplicate side effects.

**Exercise D — Architectural documentation.** Run `ApplicationModules.verify()` and generate the module graph from the exact commit deployed; compare the graph with observed runtime module interaction spans. Explain why both forms of evidence are necessary.

### Acceptance Checklist

- [ ] Staging runs under the right profile with no production URLs or secrets.
- [ ] Database, external API, and telemetry backends belong to staging and are verified through real operations.
- [ ] A test request yields traces, metrics, and logs; async context propagation limits are understood.
- [ ] Events carry correlation IDs; publish, commit, listener start, and completion milestones are distinguished.
- [ ] Post-listener side effects are confirmed committed; the registry reflects completed/outstanding status accurately.
- [ ] Failure/retry does not duplicate business side effects.
- [ ] Module graph/verification matches the deployed artifact's commit.
- [ ] Actuator and telemetry are secured; test data can be cleaned up and reports retain `traceId`/`eventId` for investigation.

**Expected outcome:** the staging profile becomes a reliable integration and observability testbench for Spring Modulith on real backends, surfacing misconfigurations, lost events, data errors, and module boundary violations before production release.
