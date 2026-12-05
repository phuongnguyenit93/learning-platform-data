# Distinguishing Code, Configuration, and Backend Errors

## 1. Why Must You Identify the Exact Failing Layer?

In a Spring Boot application using **Spring Modulith**, a request might pass through the `orders` module, publish `OrderPaid`, and trigger an asynchronous listener in `notifications`. The system may complete business processing normally while dashboards show no new metrics; or metrics appear with no traces; or traces reach the collector yet vanish when queried in the UI.

The same symptom—**"missing observability data"**—can stem from three root-cause groups:

1. **Code errors:** the execution branch never ran, the listener was never invoked, instrumentation is missing, a span closed prematurely, an exception was swallowed, or context was not propagated across the executor.
2. **Configuration errors:** missing dependency/bean, Actuator config does not expose the endpoint, wrong profile, sampling set to 0, wrong collector URL, invalid token/TLS, or mismatched environment tags.
3. **Backend errors:** Prometheus fails to scrape or drops series, collector receives but fails to forward, backend rejects ingest/overloads, retention expired, wrong tenant, or index/query/dashboard filters.

A single issue can span **multiple layers**. For example, code creates spans and the exporter is enabled, yet configuration targets the wrong tenant so the backend appears empty. Diagnosis must locate **the last point where data is still valid** and **the first point where data is lost**, instead of changing multiple configurations simultaneously.

The lesson **"Distinguishing code, configuration, and backend errors"** belongs to the **Troubleshooting** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. Scope covers **module graph, Actuator, event metrics, tracing, and context propagation**; the ultimate goal is verifying application module boundaries alongside real runtime interactions.

### Objectives

After this lesson, you will be able to:

- State the minimum evidence needed to classify an incident under code, configuration, or backend.
- Use Spring Modulith boundary tests and event listener tests to verify business logic.
- Distinguish *instrumentation*, *export*, *ingestion*, *storage*, and *querying* in the observability pipeline.
- Investigate missing metrics/traces across Actuator, Prometheus, collector, and backend in a repeatable order.
- Recognize context propagation, sampling, cardinality, time range, tenant, and environment label errors.
- Write a playbook and preventive tests to avoid regressions.

## 2. Map of Boundaries to Inspect

Assume a single application containing `orders`, `payments`, and `notifications` application modules. Spring Modulith describes and verifies relationships between modules; that **does not automatically turn each module into a networked service**.

```mermaid
flowchart LR
    subgraph APP["Spring Boot + Spring Modulith"]
        REQ["HTTP Request"] --> O["orders"]
        O -->|"Event OrderPaid"| E["Async executor"]
        E --> N["notifications"]
        N --> EXT["Partner API"]
        O -.-> OBS["Micrometer / Observation"]
        N -.-> OBS
        ACT["Actuator /prometheus"] --- OBS
        OBS --> EXP["Trace exporter"]
    end
    ACT -->|"Prometheus scrapes"| PROM["Prometheus"]
    EXP -->|"OTLP"| COL["Collector"]
    COL --> TB["Trace backend"]
    PROM --> DASH["Dashboard/query"]
    TB --> DASH
```

Track two parallel flows:

- **Business flow:** request → service/module → event → listener → side effect/transaction.
- **Telemetry flow:** instrumentation → meter/observation → exporter or scrape → collector/backend → query/dashboard.

An event can reach `notifications` without emitting a span; a span can be created and queued in the exporter without being persisted in the backend. Always check **both business outcomes and telemetry evidence**.

### 2.1. Three Error Layers and Types of Evidence

| Layer | Scope | Primary Evidence | How to Isolate |
| --- | --- | --- | --- |
| **Code** | Publisher/listener, module dependencies, instrumentation, exception handling, context propagation | Unit/integration tests, breakpoints, structured logs, in-memory counters, local spans | Run tests with fake dependencies and `SimpleMeterRegistry` |
| **Configuration** | Spring beans, profiles, property sources, Actuator, exporters, sampling, credentials, URLs, TLS | Redacted effective config, bean availability, HTTP endpoint responses, exporter diagnostics | Compare local/staging/prod; inspect startup and networking |
| **Backend** | Scrape targets, collector pipeline, ingest, storage, retention, queries, dashboards, tenancy | `up`, target labels, collector logs/metrics, ingest status, raw queries | Query backend directly and compare with raw telemetry in app |

**Definition note:** collector/Prometheus setups are operationally "configuration" as well. In this lesson, "configuration error" refers to **application-side configuration and outbound connectivity**, while "backend error" covers **configuration and operations on the telemetry-receiving side**. Always name the exact system and owner when filing an incident.

### 2.2. "Sent" Differs from "Visible"

| Observed Evidence | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Business HTTP returns 200 | Request succeeded per HTTP contract | Async listener finished, or spans exported |
| `publishEvent` log appears | Code called publisher | Listener executed or event persisted durably |
| Counter in `MeterRegistry` increments | Code is instrumented and meter recorded sample | Prometheus scraped it |
| `/actuator/prometheus` has series | Registry exposes data at call time | Prometheus target scrape succeeded |
| Prometheus `up = 1` | Latest scrape succeeded | All custom metrics carry accurate data |
| Exporter reports send success | Connection from exporter to receiver works | Trace is stored/indexed and queryable in the right tenant |
| Collector sees OTLP request | Receiver received traffic | Downstream storage exporter succeeded |
| Dashboard shows a trace | One trace was queried successfully | All requests are sampled and observed |

A "healthy" component only proves **its own health check scope**. Specifically, `/actuator/health` status `UP` does not automatically prove tracing or Prometheus works.

## 3. Trace-Guided Isolation Workflow

Effective investigation generally answers in order: **Did business logic run? Did instrumentation run? Do endpoints/exporters emit data? Did the backend receive it? Is the query right?**

```mermaid
flowchart TD
    A["Missing metrics/traces or lost event"] --> B{"Did business logic run properly?"}
    B -->|"No"| C["Check code/modules/events/transactions"]
    B -->|"Yes"| D{"Are metrics/spans created in app?"}
    D -->|"No"| E["Check instrumentation code,<br/>sampler, and beans/config"]
    D -->|"Yes"| F{"Can raw /actuator/prometheus<br/>or exporter emit them?"}
    F -->|"No"| G["Check registry/exporter config,<br/>exposure, URL, credentials, TLS"]
    F -->|"Yes"| H{"Did receiver/scrape receive them?"}
    H -->|"No"| I["Check network, targets,<br/>auth, collector/scrape config"]
    H -->|"Yes"| J{"Does raw backend query return data?"}
    J -->|"No"| K["Check ingest, storage,<br/>drop rules, tenant, retention"]
    J -->|"Yes"| L["Check dashboard filters,<br/>time range, labels, permissions"]
```

This decision tree is a **prioritized guide**, not absolute proof. For example, missing metrics inside the app can also stem from configuration disabling instrumentation; proceed using evidence rather than labeling a root cause on the very first branch.

### 3.1. First 10-Minute Diagnostic Order

1. **Frame the symptom:** application/module/operation name, environment, start time, loss pattern (total, single instance, single event, metrics only, or traces only).
2. **Verify business execution:** does a sample request ID or event ID exist? Are DB state or listener side effects right? Are there unexpected exceptions or retries?
3. **Inspect the application:** startup logs, meters in registry, local/test traces, active profiles, and observability dependencies.
4. **Inspect the app exit point:** HTTP `/actuator/prometheus` or OTLP exporter; verify URL, port, path, token, TLS, and sampling.
5. **Inspect the receiver:** Prometheus targets, collector receiver/exporter errors, ingest status, drop rules.
6. **Query raw first, then check dashboards:** use exact series/service/tenant names and a wide enough time range; verify `environment`, `region`, and `instance` labels.
7. **Record an evidence-backed hypothesis:** where the fault begins, who owns that boundary, and what changed right before symptoms started.

Do not raise all log levels, set production sampling to 100%, or expose Actuator publicly to hunt bugs. Every test must have bounded scope, duration, and sensitive-data redaction.

## 4. Code Errors: Modules Look Right on Paper, Flow Fails at Runtime

### 4.1. Wrong Boundaries or Missing Listener

Spring Modulith analyzes dependencies between application modules from package structure and module configuration. A hidden dependency from `orders` into `notifications`'s implementation/internal package can violate design. An unhandled event can trace back to the wrong event type, a bean outside Spring scanning, an unregistered handler, or an uncommitted transaction.

Verify boundaries in JUnit 5:

```java
package com.example;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {
    @Test
    void modulesRespectDeclaredBoundaries() {
        ApplicationModules.of(OrderPlatformApplication.class)
                .verify();
    }
}
```

`verify()` checks architectural constraints Spring Modulith enforces on the current module model. **Passing this test does not prove runtime listeners run, partner HTTP succeeds, or exporters deliver traces.** If the module graph differs from expectations, inspect package layout, exposed APIs, allowed dependencies, and Spring Modulith version; check that before debugging dashboards.

An event example:

```java
package com.example.orders;

import java.util.UUID;

public record OrderPaid(UUID eventId, String orderId) {}
```

```java
package com.example.notifications;

import com.example.orders.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaymentNotificationListener {
    private final NotificationDelivery delivery;

    PaymentNotificationListener(NotificationDelivery delivery) {
        this.delivery = delivery;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        delivery.send(event);
    }
}
```

`@ApplicationModuleListener` is a common way to register transactional, asynchronous Spring Modulith listeners; exact execution and publication handling depend on version and event publication repository configuration. To verify a listener executes, write an integration test publishing the event inside a **real, committed transaction**, then await conditionally with a timeout. Avoid calling `listener.on(event)` directly and concluding event dispatch works: doing so bypasses Spring events, transaction synchronization, async executors, and the registry.

**Code-leaning clues:** breakpoints/logs enter the publisher yet never reach the listener even though the listener bean exists in the app context; or module verification reports a dependency violation. However, an uninvoked listener can also reflect transaction, component-scan, or async-executor configuration, so verify runtime conditions together.

### 4.2. Transactional Listener Without the Expected Transaction

A listener using `@TransactionalEventListener(phase = AFTER_COMMIT)` or annotation helpers built on transactional events typically fires only after a valid transaction commits. When the publisher runs **without a transaction**, `@TransactionalEventListener` will not fire by default (unless `fallbackExecution` is explicitly enabled). When a transaction rolls back, an after-commit listener not running is the right behavior.

| Symptom | Questions to Answer |
| --- | --- |
| Publish log exists, listener missing | Was a real transaction active at publish time? Did it commit or roll back? |
| Listener runs in integration test, fails in prod | Is execution self-invoking an internal `@Transactional` method, bypassing the proxy? |
| Listener receives event, side effect fails | Did the exception propagate out? Is incomplete-publication persistence enabled? |
| Listener re-runs after restart | Are an event publication registry and resubmission active? Are event ID/idempotency preserved? |

`@Transactional` applies via proxies under standard AOP setups. Self-invocation inside the same bean can bypass advice; the method looks annotated yet no real transaction starts. Verify transaction status in tests and transaction logs in dev rather than trusting annotations in source alone.

### 4.3. Swallowing Exceptions Corrupts Both Business State and Metrics

```java
@ApplicationModuleListener
public void on(OrderPaid event) {
    try {
        delivery.send(event);
    } catch (Exception ex) {
        log.warn("Send failed for event {}", event.eventId(), ex);
        // Wrong if the system needs to recover from failure:
        // method returns normally
    }
}
```

If a listener merely logs and returns, the framework may mark the publication **completed successfully** while the business side effect failed. `invocations_success` dashboards rise and backlogs drop while notifications silently vanish. The bug begins in **code deciding listener outcomes**, not in Prometheus.

Fix by swallowing exceptions only when a genuinely durable fallback outcome exists in the design; if retry/republication is required, let the failure propagate:

```java
@ApplicationModuleListener
public void on(OrderPaid event) {
    delivery.send(event); // Throws if execution does not succeed
}
```

Do not assume throwing an exception makes the system retry forever: persisting and replaying publications requires matching infrastructure and policies. Maintain separate metrics for business success, listener invocations, and attempts; never lump them into an ambiguous `events_processed` metric.

### 4.4. Measuring in the Wrong Place: Instrumentation Outside the Execution Path

Suppose the endpoint returns 200, yet code increments counters only in a success branch of a client adapter while production wires a different implementation. `MeterRegistry` receives zero updates even though `/actuator/prometheus` and the backend are healthy.

Direct instrumentation example for a specific use case:

```java
package com.example.notifications;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class NotificationDelivery {

    private final PartnerClient partnerClient;
    private final MeterRegistry meters;

    public NotificationDelivery(PartnerClient partnerClient,
                                MeterRegistry meters) {
        this.partnerClient = partnerClient;
        this.meters = meters;
    }

    public void send(OrderPaid event) {
        Timer.Sample sample = Timer.start(meters);
        try {
            partnerClient.send(event);

            meters.counter("app.notification.delivery",
                    "module", "notifications",
                    "result", "success").increment();

        } catch (RuntimeException ex) {
            meters.counter("app.notification.delivery",
                    "module", "notifications",
                    "result", "error").increment();
            throw ex;
        } finally {
            sample.stop(Timer.builder("app.notification.duration")
                    .tag("module", "notifications")
                    .register(meters));
        }
    }
}
```

This assumes `PartnerClient` and `OrderPaid` belong to permitted APIs/modules defined in the app; adjust packages/imports accordingly. `app.notification.delivery` increments when the invocation finishes; `app.notification.duration` times the entire invocation, which is **not** strictly the partner HTTP call if the method performs multiple steps.

**How to isolate code:** use `SimpleMeterRegistry` in a unit test, call `NotificationDelivery.send` with a fake partner, and assert counter/timer values in the registry. If meters fail to increment, it is a code/instrumentation bug—no Prometheus needed to prove it. If the test passes while the Boot app lacks series, investigate wiring/registry/config/production branches next rather than blaming the backend immediately.

### 4.5. Broken Traces During Asynchronous Processing

When publisher and listener run on separate threads, trace context is not guaranteed to cross every executor automatically. If the publisher has a trace while the listener starts a brand-new trace, check:

- Which executor do `@Async` or `@ApplicationModuleListener` actually use?
- Does that executor configure Micrometer context propagation / a matching `TaskDecorator`?
- Are tracing/observation bridges, sampling, and context scopes valid on that thread?
- Did the listener run after a restart/republication? Thread-local context from the old process is gone.

Illustrative configuration when using Spring Framework with `ContextPropagatingTaskDecorator`:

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
class AsyncObservationConfig implements AsyncConfigurer {
    @Override
    public Executor getAsyncExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("module-events-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

This pattern targets releases supporting that API; check your app's dependencies and executor selection. Task decorators capture/restore context **within the same process**. When publications recover after a restart, use durable `eventId`/`correlationId` in logs/traces to connect runs; never expect parent traces to resurrect automatically.

## 5. Configuration Errors: Code Is Right, Data Never Arrives

Configuration errors frequently appear after changing environments, upgrading versions, rotating secrets, or moving management ports. A `SimpleMeterRegistry` test can pass while production lacks the Prometheus registry; spans can be created while the exporter is disabled. In those cases, application code may need zero edits.

### 5.1. Check Dependencies and Observability Beans

Common components in a Spring Boot 3.x + Spring Modulith stack (align versions with your project BOM):

```kotlin
dependencies {
    implementation("org.springframework.modulith:spring-modulith-starter-core")
    implementation("org.springframework.modulith:spring-modulith-observability")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    // Choose a tracing bridge matching the exporter/backend.
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")

    // For the Prometheus scrape endpoint.
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

This is a **guiding example**, not a claim that every project needs this exact library set. Across Spring Boot/Spring Modulith major versions, artifact names, auto-configurations, and properties vary. Before editing dependencies, ask: which registry is injected? Which tracing bridge? Which exporter? Is `@Observed` enabled and its aspect registered if instrumentation relies on AOP annotations?

**Quick distinguishing observations:**

- `MeterRegistry` exists in context, `/actuator/prometheus` is missing: check Prometheus registry, endpoint exposure, and management path.
- `/actuator/prometheus` works, **one custom metric** is missing: trigger the code branch recording that metric; meters can register *lazily* on first invocation.
- Actuator metrics exist, traces are missing: check bridge, exporter, sampling, observation/span sources, URL, and outbound network.
- HTTP requests have traces, listeners do not: check async context propagation, listener instrumentation, and sampling—not just the OTLP URL.

Do not rely on seeing `spring-modulith-observability` in dependencies to assume every method in every module automatically produces spans/metrics. Module interaction observability depends on instrumentation config and version, while custom code metrics require explicit instrumentation.

### 5.2. Read Applied Configuration, Not Just YAML Files

Suppose intended production configuration is:

```yaml
spring:
  application:
    name: order-platform

management:
  server:
    port: 8081

  endpoints:
    web:
      exposure:
        include: health,info,prometheus

  metrics:
    tags:
      application: ${spring.application.name}
      environment: ${DEPLOYMENT_ENV}
      region: ${DEPLOYMENT_REGION}

  tracing:
    sampling:
      probability: ${TRACING_SAMPLE_PROBABILITY:0.20}

  otlp:
    tracing:
      endpoint: ${OTLP_TRACES_ENDPOINT}
```

These variables are supplied by deployment; e.g., `DEPLOYMENT_ENV=prod` and `OTLP_TRACES_ENDPOINT=https://collector.example.internal/v1/traces`. The snippet illustrates **OTLP HTTP** export; do not pass an HTTP/protobuf endpoint if the exporter uses gRPC or another protocol. OTLP gRPC commonly uses port 4317; OTLP HTTP commonly uses port 4318 and signal paths like `/v1/traces`. Confirm the collector's actual protocol and port rather than guessing from hostnames.

Any environment value can be overridden by `application-prod.yml`, environment variables, system properties, or command-line flags. When diagnosing, record **source name, key name, profile, and redacted non-sensitive effective value**, while **masking tokens and URLs containing credentials**. You can inspect Actuator `env`/`configprops` inside a secured management environment, but never expose those endpoints publicly or change `show-values` policies just to debug.

| Item to Verify | Inspection Tip | Frequent Drift |
| --- | --- | --- |
| Runtime profile | Startup logs and deployment env | `dev` active on prod pod |
| `spring.application.name` | Metric labels / trace service name | Name mismatch between exporter and dashboard |
| `management.server.port` | Actual management HTTP port | Prometheus still scrapes business port |
| `management.endpoints.web.exposure.include` | Status of `/actuator/prometheus` | Endpoint unexposed or typo |
| Prometheus registry | Bean / Actuator Prometheus | Missing registry dependency |
| `management.tracing.sampling.probability` | Effective property for active profile | `0.0` sampling drops traces despite working app |
| `management.otlp.tracing.endpoint` | Scheme/host/port/path/protocol | Collector speaks gRPC while exporter uses HTTP |
| Exporter credentials/TLS | Connection tests and exporter logs | 401/403, PKIX, expired certs |
| `management.metrics.tags.environment` | Raw series at app | `environment=staging` in prod |
| Async executor | Runtime beans/config | Task decorator created yet unused |

**Output of this step** should be a diff table of *expected* vs. *effective*, e.g.: "expected management port 8081; actual 8080" or "expected environment=prod; raw series reports staging." That is far stronger evidence than guessing from committed files.

### 5.3. Read Actuator Directly on the Right Port and With Permissions

From an internal network authorized for management access:

```bash
# Scenario using HTTP on loopback, example port 8081
curl -i http://127.0.0.1:8081/actuator/health
curl -i http://127.0.0.1:8081/actuator/prometheus

# Meter names in Actuator JSON, if the metrics endpoint is exposed
curl -i http://127.0.0.1:8081/actuator/metrics
```

Do not conflate statuses:

| HTTP Status / Symptom | Investigation Direction |
| --- | --- |
| `200` and raw metrics contain data | App registry/exposure likely works; move on to Prometheus |
| `404` | Wrong port/base path, Prometheus unexposed, missing registry; or security hides endpoint |
| `401/403` | Spring Security/proxy/network identity; may be intentional protection |
| Connection refused/timeout | Wrong port, no listener, network policy, bind address |
| `200` yet custom metric missing | Code branch not executed, meter not yet created, metric filters/config, different meter name |
| `200` yet wrong environment label | Incorrect profile/variable/tag config at runtime |

`/actuator/metrics` and `/actuator/prometheus` are **two separate endpoints**: having the Prometheus registry and exposure does not automatically expose the `metrics` web endpoint if config lists only `health,info,prometheus`. Seeing 404 on `/actuator/metrics` when unexposed can be completely expected; check operational requirements before enabling it.

A separate management port **does not replace access control**. Scrapers must authenticate, and you should never expose `/actuator/env`, `/actuator/configprops`, `heapdump`, or control endpoints to the Internet.

### 5.4. Distinguish Telemetry Config Errors from Network/Credential Errors

The OTLP path can fail at several points:

1. App is not configured to export traces; exporter bean is absent.
2. Exporter is active, yet URL/protocol/port/path is wrong.
3. DNS, proxy, egress firewall, or TLS trust blocks the connection.
4. Receiver returns 401/403 due to expired token, wrong scope, or wrong tenant.
5. Receiver accepts the request, yet the downstream collector pipeline fails.

Steps 1–4 typically fall under **application-side configuration or connectivity**. Step 5 falls under **backend/pipeline**. Ultimate ownership, however, depends on where that configuration is managed, not merely error category names.

Inspect exporter logs at a safe detail level; record error type, endpoint host, request status, certificate expiry, or token version, **never logging `Authorization` headers or private keys**. If the tracing backend lacks data while exporter logs are silent, check sampling and receiver logs—absence of exporter errors **does not prove** a specific request reached storage.

### 5.5. Confusing Metric Tags or Sampling with Data Loss

A counter inside the app may look like:

```text
app_notification_delivery_total{
    application="order-platform",
    environment="staging",
    module="notifications",
    result="success"
} 42
```

If the dashboard queries `environment="prod"`, this series will not appear. That is a **label/config/query** mismatch, not unexecuted code. Compare raw series at the application with scraped series in Prometheus to pinpoint which side supplies the wrong label.

For tracing, sampling differs from metrics. At `0.05` sampling probability, only a small fraction of traces are stored. Missing a trace for one specific request in the UI is **insufficient** to conclude the exporter or backend is broken. Run a controlled test in a test environment with elevated sampling or a canary with explicit sampling rules; check bridges, SDKs, and collector/backend sampling policies.

## 6. Backend Errors: App Emits Signals, Receiver Fails to Store or Display

Once raw metrics from `/actuator/prometheus` are right and reachable, check **Prometheus scraping and the storage/query pipeline**. For traces, check receiver, processors, exporters, storage, and backend queries.

### 6.1. For Prometheus: Targets, Scraping, Relabeling, Queries

Sample scrape config (in Prometheus, not Spring Boot's `application.yml`):

```yaml
scrape_configs:
  - job_name: "order-platform"
    metrics_path: "/actuator/prometheus"
    scrape_interval: 15s
    static_configs:
      - targets: ["order-platform-management:8081"]
```

Addresses are examples; in Kubernetes, use ServiceMonitor/PodMonitor or service discovery instead of `static_configs`. If the management endpoint requires authentication, configure permitted credentials in the scrape config rather than opening it publicly for testing.

Raw queries:

```promql
# Most recent scrape success per target
up{job="order-platform"}

# Samples read by scraper before metric relabel/drop
scrape_samples_scraped{job="order-platform"}

# Samples remaining after metric relabel (if any)
scrape_samples_post_metric_relabeling{job="order-platform"}

# Deliveries per second by environment (custom metric)
sum by (environment) (
  rate(app_notification_delivery_total[5m])
)
```

Accurate interpretation:

- `up = 0`: scrape failed. Check target URL, DNS, port, TLS, auth, response format, and timeouts. This **does not prove the app is unhealthy**.
- `up = 1` yet `app_notification_delivery_total` is missing: metric not created yet, absent on raw endpoint, dropped by `metric_relabel_configs`, renamed/relabeled, or wrong dashboard query.
- Raw endpoint has the metric and `scrape_samples_scraped` rises, yet `scrape_samples_post_metric_relabeling` is abnormally low: inspect relabel/drop rules.
- Query returns no series in a 5-minute window: check latest scrape time, whether the metric only has its first sample, cardinality, selectors, and tenant/datasource.
- Backend lacks enough history: check retention, storage, `remote_write`, and long-term reader health.

Prometheus `up` is **generated by Prometheus per scrape target**, distinct from Actuator health's `UP` status. The two "up" values are not interchangeable.

### 6.2. For Tracing: Collector Success Does Not Guarantee Storage Has Traces

An OTLP pipeline typically contains:

```mermaid
flowchart LR
    A["Spring Boot<br/>Micrometer/OTel bridge"] --> B["OTLP SDK/exporter"]
    B --> C["Collector receiver<br/>HTTP/gRPC"]
    C --> D["Processors<br/>filter/batch/sampling"]
    D --> E["Collector exporter"]
    E --> F["Trace storage/ingest"]
    F --> G["Query API"]
    G --> H["Tracing UI"]
```

Common drop-off points:

| Point | Symptom | What to Check |
| --- | --- | --- |
| App → receiver | Exporter timeout, connection refused, 401/403 | URL, TLS, token, DNS, egress, protocol |
| Receiver → processor | Receiver gets requests, output shrinks | Filters, tail sampling, attribute/tenant rules |
| Processor → exporter | Queue full, high retries, dropped spans | Collector logs/metrics, queue limits, backpressure |
| Exporter → storage | HTTP 429/5xx, throttling, disk full | Ingest limits, retries, quotas, disk/cluster health |
| Storage → query | Data ingested yet unsearchable | Index delay, retention, time range, tenant, service name |
| Query → UI | API returns data yet dashboard is blank | Filters, permissions, datasource, timezone |

A receiver returning success proves **protocol-level request acceptance**, not that every span survived until indexing completed. If the collector runs filter or sampling processors, spans may be dropped **by policy** rather than runtime bugs. Cross-check expected sampling/retention policies.

Monitor collector internal metrics if enabled—such as accepted/refused spans at receivers, sent/failed spans at exporters, and queue utilization. **Collector metric names change across versions**, so verify exact names from your collector's metrics output before writing alerts instead of copying names from older releases.

### 6.3. When Backend Appears Empty While Ingestion Works

Before concluding "no traces exist", query the Query API or UI directly with no filters and confirm:

- Time window covers when the event happened; clock drift or timezone offsets easily hide results.
- `service.name` matches what the exporter actually sent, not merely an intended `spring.application.name` in a file.
- Right environment/cluster/tenant is selected; query credentials have access to the ingested tenant.
- The span was sampled; with tail sampling, a specific trace might be intentionally dropped.
- Retention and indexing delay allow searching within the requested range.
- Dashboard targets the right backend datasource; filter variables do not retain stale staging/prod values.

A "backend" issue can turn out to be a query/dashboard rule rather than the collector. Save raw queries and responses to demonstrate **ingestion succeeded while display failed**.

## 7. Quick Symptom Classification Table

| Symptom | Code Hypothesis | Config Hypothesis | Backend Hypothesis | First Test |
| --- | --- | --- | --- | --- |
| Event published, listener doesn't handle | Wrong event type, unregistered listener, exception | No transaction/commit, wrong scan, executor | Rarely telemetry backend | Event integration test + publication registry |
| Module graph reports forbidden dependency | Illegal import/use of internal API | Wrong allowed dependency rule | Unrelated | `ApplicationModules.verify()` |
| Business logic OK, counter stays flat in app | Missing `counter.increment()`, took another branch | Registry/metric filter disabled it | Unrelated | `SimpleMeterRegistry` in unit test |
| `/actuator/prometheus` 404 | Rarely business logic | Missing registry, exposure, wrong path/port | Unrelated when calling app localhost | Check dependencies + management config |
| Raw metrics exist, Prometheus lacks them | Unlikely meter code | Wrong target/scrape creds/path | Broken scrape/relabel/remote storage | `up` and Prometheus target status |
| HTTP request has trace, async listener does not | Span not created / not propagated | Wrong executor/decorator/bridge, sampling | Backend filters span | Inspect trace parent on listener |
| Collector receiver gets spans, UI empty | Span may lack expected attributes | Wrong tenant/service/resource attributes | Processor filter, ingest/query/retention | Raw backend query + collector exporter |
| Prod shows metrics tagged `staging` | Hardcoded tag in code | Wrong profile/env/common tags | Scrape relabel injects wrong tag | Compare raw app series vs. backend series |
| Only one pod lacks metrics | Code branch/traffic misses that pod | Pod has different config/secret | Target for that one pod is down | Query by `instance`/pod |
| Retried events rise while success metric looks good | Swallowing errors or wrong success count | Retry config differs from expected | Wrong query aggregation | Compare outstanding registry, event ID, attempts, invocations |

Each cell is a **hypothesis to test**, not a foregone conclusion. When the same failure spans multiple places, prioritize locating the *first failing boundary* and the smallest reproducible change.

## 8. Minimal Test Suite to Isolate Root Causes

A useful test suite separates **logic/instrumentation**, **Spring Boot runtime config**, and **backend integration** into independent layers. The same bug should not have to wait for production to be discovered.

### 8.1. Unit Test Proving Instrumentation Code Executes

The snippet below assumes `PartnerClient` is a functional interface with `send(OrderPaid event)` and `NotificationDelivery` from Section 4 is implemented. Use an in-memory registry to avoid depending on Prometheus:

```java
package com.example.notifications;

import com.example.orders.OrderPaid;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.UUID;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class NotificationMetricsTest {

    @Test
    void successIncrementsCounterOnce() {
        try (var meters = new SimpleMeterRegistry()) {
            PartnerClient fakePartner = event -> {};
            var delivery = new NotificationDelivery(fakePartner, meters);

            delivery.send(new OrderPaid(UUID.randomUUID(), "ORD-42"));

            assertEquals(1.0,
                meters.get("app.notification.delivery")
                    .tags("module", "notifications", "result", "success")
                    .counter().count());
            assertEquals(1L,
                meters.get("app.notification.duration")
                    .tag("module", "notifications")
                    .timer().count());
        }
    }

    @Test
    void failureIsCountedAndRethrown() {
        try (var meters = new SimpleMeterRegistry()) {
            PartnerClient fakePartner = event -> {
                throw new IllegalStateException("partner unavailable");
            };
            var delivery = new NotificationDelivery(fakePartner, meters);

            assertThrows(IllegalStateException.class,
                () -> delivery.send(
                    new OrderPaid(UUID.randomUUID(), "ORD-43")));

            assertEquals(1.0,
                meters.get("app.notification.delivery")
                    .tags("module", "notifications", "result", "error")
                    .counter().count());
        }
    }
}
```

If this test fails, the nearest bug is in the code/instrumentation under test; **no need to inspect the backend yet**. If it passes, it proves the counter increments when calling this object, **not that Spring wiring uses the right object or branch in production**.

### 8.2. Integration Test Confirming Context and Actuator HTTP Path

If the Prometheus endpoint is an application requirement, a test can boot real HTTP on a random port. The example below assumes Spring Boot includes the Prometheus registry, Actuator config, and test security policy allows reading the endpoint; in environments requiring authentication, supply valid credentials instead of disabling security.

```java
package com.example;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "management.endpoints.web.exposure.include=health,prometheus",
        "management.metrics.tags.environment=test",
        "management.server.port=0"
    }
)
class PrometheusEndpointIT {

    // Since management.server.port=0, management port may differ
    // from the business app's @LocalServerPort.
    @org.springframework.beans.factory.annotation.Value(
        "${local.management.port}")
    private int managementPort;

    @Test
    void managementPortExposesPrometheus() throws Exception {
        URI uri = URI.create(
            "http://127.0.0.1:" + managementPort
            + "/actuator/prometheus");
        var request = HttpRequest.newBuilder(uri).GET().build();
        var client = HttpClient.newHttpClient();

        var response = client.send(request,
            HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertTrue(response.body().contains("jvm_")
                || response.body().contains("process_"));
    }
}
```

**Critical detail:** `@LocalServerPort` only injects the business web server port; when management runs on a separate port, read `local.management.port` or the mechanism supported by your Spring Boot version. The example sets `management.server.port=0` intentionally to avoid port collisions, using `@Value` to capture the actual management port. The goal is cleanly separating the **application port** from the **management port**, since confusing ports is a top cause of `404`/connection refused.

If the HTTP test returns `200` yet lacks the custom `app_notification_delivery_total` metric, **trigger the metric-producing flow first** before asserting its presence. Do not assume custom meters exist before code emits them.

Where security configs apply, also test that an unauthorized request returns `401/403` and an authorized scraper request returns `200`. Tests should never work around this by opening endpoints publicly.

### 8.3. Testing Real Transactions and Publication Registry

Spring Modulith can persist publications for transactional event listeners with proper durable infrastructure, yet **having a listener bean does not guarantee publications are persisted**. Create an integration test against a test database and your active event publication repository:

1. Publish an event with a fixed `eventId` **inside a transaction** and commit.
2. Intentionally make the listener fail and ensure the exception escapes the listener.
3. Verify the publication remains incomplete via the supported API or store, rather than reading exception logs alone.
4. Trigger the resubmission/republication mechanism matching your Spring Modulith version.
5. Let the listener succeed; confirm the publication completes and the actual side effect occurs exactly once via idempotency.
6. Verify `invocation_error`, `attempts`, and backlog counters reflect accurate semantics, including across replays.

If Step 3 shows no persisted publication, inspect publication persistence dependencies, transaction boundaries, repositories, and event configuration **before looking at the collector**. If the publication exists yet recovery metrics do not, revisit listener instrumentation and the meter registry.

### 8.4. Smoke Test with Real Collector and Backend

In `staging`, run a **controlled canary**, such as a request carrying a synthetic correlation ID and an event that does not send real customer notifications. Set sampling high enough to observe the canary; if sampling policy cannot guarantee capture, remember missing traces may be expected behavior.

Proceed sequentially:

1. Record timestamp, environment, instance, and correlation ID in permitted logs.
2. Confirm the request/event processed; record business outcome.
3. Open `/actuator/prometheus` and confirm the expected metric on that exact instance.
4. Check Prometheus target `up` and query series by `job/instance/environment`.
5. Check collector receiver then collector exporter; look for auth, queue, sampling, or filter errors.
6. Query the tracing backend by `service.name` and time range; use trace ID if captured.
7. If the backend has data yet the dashboard stays blank, inspect filters, tenant, and datasource.
8. Record **the exact stage where data drops** to classify and route to the right owner.

Canaries must never execute real monetary transactions or irreversible side effects solely to verify tracing. Choose read-only actions or sandboxed/synthetic test data designed for verification.

## 9. Three Concrete Investigation Scenarios

### 9.1. Scenario A: Actuator Has Metrics, Dashboard Is Empty

**Symptom:** after deploying `order-platform`, calling `http://127.0.0.1:8081/actuator/prometheus` inside the pod returns:

```text
# HELP app_notification_delivery_total ...
# TYPE app_notification_delivery_total counter
app_notification_delivery_total{
  application="order-platform",
  environment="prod",
  module="notifications",
  result="success"
} 12
```

Yet the Production chart reports 0 requests.

**Ordered checks:**

1. Run a raw Prometheus query: `app_notification_delivery_total` with no label filters.
2. If no series appear, check `up{job="order-platform"}`; `up=0` points to scrape target/auth/TLS/network. If `up=1`, inspect target labels and metric relabel/drop rules.
3. If series appear, check whether `environment` is actually `prod` or whether the dashboard query mistakenly filters `production`, `staging`, or the wrong tenant.
4. If raw queries return right data while the dashboard stays empty, inspect datasource, time range, step/rate windows, permissions, and panel expressions.

**Classification:** when the raw endpoint is accurate, code meters emitted samples; the fault likely sits in **scrape/backend/query**. If the dashboard filtered `environment=production` while the app emitted `environment=prod`, the root cause is a **tag-naming/query contract mismatch** between teams, not a counter instrumentation bug.

### 9.2. Scenario B: HTTP Request Has Trace, Async Listener Does Not

**Symptom:** `POST /orders/{id}/pay` returns 200 and the controller span appears. `PaymentNotificationListener` logs processing `OrderPaid`, yet the tracing UI shows no listener span as a child of the request span.

**Procedure:**

1. Check whether listener code is instrumented to emit observations/spans; never assume every listener automatically emits a span.
2. Identify the thread name and executor running the listener; check whether a decorator/context propagation is configured on that exact executor.
3. Check source trace sampling and collector sampling policies; test enough requests or use canary sampling.
4. Check whether listener logs have a trace ID; if the ID changes, verify async context capture/restore.
5. If the listener ran as a **republication after restart**, the original parent trace no longer exists in-process; correlate using durable `eventId`/`correlationId` instead of expecting automatic parent-child restoration.
6. If the listener span exists in the collector yet not the UI, check receiver/exporter/backend queries.

**Classification:** missing instrumentation is **code**; wrong executor or bridge is **code/configuration**; collector span filtering or wrong queries are **backend**. Looking solely at the UI cannot tell you which layer failed.

### 9.3. Scenario C: Error Logged Yet Publication Marked Completed

**Symptom:** `notifications` calls partner returning HTTP 503. Logs record the exception. The publication table has zero incomplete items and listener success metrics increment, yet the business side effect never occurred.

**Analysis:** the listener caught the exception and returned, or a retry layer's recover handler returned normally without executing a fallback path. The framework observed the listener complete, so the registry marked it completed and success metrics incremented.

**Evidence to gather:** a unit test reproducing `delivery.send` throwing; an integration test showing the listener method returning normally; a completed publication record even though the partner call never succeeded.

**Fix in code:** propagate the exception so the system knows it failed, or define a durable fallback path with accurate metrics. When adding retries, use a stable idempotency key so replays never duplicate side effects. After fixing, re-test incomplete publication → resubmit → completed. **Increasing Prometheus retention will not solve this incident.**

## 10. Evidence Recording and Incident Handoff Template

When multiple teams investigate together, document each finding in a template so the receiving engineer can reproduce it.

| Field | Example |
| --- | --- |
| Incident | `OBS-2026-021` |
| Start time | `2026-11-27 10:42 +07:00` |
| Environment / deployment | `prod / order-platform 2.4.1` |
| Module / operation | `notifications / sendOrderPaidNotification` |
| Specific symptom | "Business delivery finished; 0 spans in tracing UI at 10:40–10:50" |
| Code evidence | Listener invoked, synthetic event ID `E-42` appears in structured logs |
| App evidence | `/actuator/prometheus` has counter, trace exporter enabled |
| Transport evidence | Collector receiver accepted spans, exporter retries increasing |
| Backend evidence | Storage ingest returned 429 during incident window |
| Hypothesis | Backend ingest throttling, exporter queue saturated |
| Next-step owner | Observability platform owner |
| Exit condition | Canary trace query succeeds, error rate returns to baseline |

Values in the table are **illustrative**, not a real incident. Avoid putting credentials, tokens, private keys, customer data, or private payloads into incident logs. When identifying requests, use synthetic correlation IDs or approved safe identifiers.

### 10.1. Incident Discipline

- **One observable change at a time:** change exporter URL and verify; only then inspect sampling. Changing multiple variables simultaneously hides the root cause.
- **Record a baseline:** capture metrics/traces/health before editing and after fixing.
- **Separate ownership:** module code; platform deployment/config; SRE/observability backend. Hand off with evidence and expected/actual, never just "dashboard broken."
- **Do not confuse remediation with masking symptoms:** raising sampling hides label-selection bugs; lengthening scrape intervals will not fix a listener swallowing exceptions; restarting the collector will not fix invalid tokens.
- **Record non-sensitive config fingerprints:** commit, image digest, active profile, endpoint host, secret version (not secret value), collector/backend versions, and change timestamp.
- **Protect data:** traces, logs, and diagnostics can contain personal/business data; enforce retention, access control, and redaction per policy.

## 11. Comprehensive Troubleshooting Exercise

**Assumed system:** `order-platform` has three modules: `orders`, `payments`, and `notifications`. `orders` publishes `OrderPaid` after transaction commit. The `notifications` listener calls a partner API and increments `app.notification.delivery`. The system uses Spring Boot Actuator, Prometheus, and an OTLP collector.

The deployment team reports three independent symptoms:

**Symptom 1:** `NotificationDelivery` unit tests pass; running the staging app, `/actuator/prometheus` returns `404`, while `/actuator/health` returns `200`.

- Nearest hypothesis: **configuration** of exposure/registry/port/path. Health `200` only proves the health endpoint; it does not prove the Prometheus endpoint exists.
- Action items: check `micrometer-registry-prometheus` dependency, `management.endpoints.web.exposure.include`, `management.server.port`, base path, and security.
- Completion criteria: an authorized client receives Prometheus text format, and a custom metric appears after emitting a canary event.

**Symptom 2:** Staging has a working `/actuator/prometheus` and `up=1`; trace UI is empty, and the collector logs `401` errors.

- Nearest hypothesis: **tracing export credentials/config** or authentication at the receiver. Unrelated to Prometheus scraping.
- Action items: compare OTLP endpoint/protocol/tenant against backend policy, verify secret version/role, and rotate or fix config safely. Never log raw tokens or disable TLS verification.
- Completion criteria: exporter stops logging `401`, collector receiver accepts spans, and UI queries the canary successfully under the right tenant/time range.

**Symptom 3:** The event publication registry marks an event completed even though the partner never received it; listener code has `catch (Exception e) { log.warn(...); }`.

- Nearest hypothesis: **exception-handling code** allowing the listener to return normally.
- Action items: update the listener to surface failures after retries exhaust; enforce idempotency; add an integration test using a real transaction and event publication repository.
- Completion criteria: on partner failure, the publication stays incomplete; after recovery and resubmission, the side effect occurs exactly once and backlog returns to 0.

Tasks to perform:

1. For each symptom, write an **expected/actual** statement, pick one first test, and state which layer its result routes the investigation to.
2. Run the unit test with `SimpleMeterRegistry`, the Actuator integration test using a random management port, and the staging smoke test when a test environment is available.
3. Run `ApplicationModules.of(...).verify()` to validate architectural boundaries; explain why passing does not prove event delivery or exporter success.
4. Trace the full flow from publisher, listener, and meter/span to Prometheus and collector, marking *the last point where data is still valid* for each fault.
5. Produce a release checklist: module verification, transaction tests, effective profile, endpoints/credentials, scrape targets, OTLP pipeline, dashboard labels/retention.

### Self-Assessment Questions

1. An event processes properly, yet no metric appears in `SimpleMeterRegistry`: should you investigate code or backend first? Why?
2. `/actuator/prometheus` returns `200` with metrics, yet `up=0`: how do those two signals differ?
3. When `up=1` yet custom series are missing, which possibilities should you check before editing code?
4. Why can `@TransactionalEventListener(AFTER_COMMIT)` fail to run if the publisher is called outside a transaction?
5. What state can a listener that logs an error and returns cause the event publication registry to record? Where should the fix go?
6. The HTTP controller has a trace, while the async listener does not: why might this be a propagation bug or a post-restart replay?
7. Does a collector receiving spans mean traces were stored and successfully queryable? Which intermediate steps can drop data?
8. If `prod` series carry `environment=staging`, how do you determine whether the wrong label originates in the app, scrape relabeling, or dashboard filters?
9. Why can low sampling cause a request to lack a trace without the exporter being broken?
10. When escalating to the observability backend team, what evidence package lets them triage fastest?

**Mastery criteria:** You can prove which application module executed the business flow, pinpoint where telemetry first dropped, explain root causes with evidence at each boundary, and route fixes to the right owner. Separating code, configuration, and backend errors avoids changing the wrong component, keeps Spring Modulith applications stable, and maintains trustworthy metrics and traces in production.
