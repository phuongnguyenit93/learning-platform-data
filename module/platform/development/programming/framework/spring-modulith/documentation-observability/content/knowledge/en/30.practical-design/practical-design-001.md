# Choosing Essential Telemetry for a Modular Monolith

> **Chapter:** Practical Design  
> **Scope:** `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` — using Spring Modulith to generate application module boundary documentation and observe interactions in a Spring Boot application. This practice combines **module graph, Actuator, event metrics, tracing, logs, and context propagation** to verify modular architecture while the application is running.  
> **Learning Goal:** Design a **just-enough-to-operate** telemetry set, clearly specifying which signals are available out of the box, which signals must be built custom, who is responsible, data budgets, and how to prove the signals work.

A **modular monolith** runs in the same process but is divided into application modules with clear boundaries. When a customer places an order, an HTTP request may pass through the `orders`, `inventory`, `payments`, and `notifications` modules. Running together in one JVM does not mean a single CPU chart or a generic log line is enough. Conversely, you do not need to create metrics for every Java method or export every span to understand the system.

The goal of telemetry is to answer **an operational question with a follow-up action**: did the transaction succeed, which module is slow, which event is stuck, which architectural change caused an impact, and who has to handle it. Every selected metric, span, and log must serve at least one such decision.

## 1. Start from the Business Path and Module Graph

Suppose a commerce application has the following flow:

```mermaid
flowchart LR
    C[HTTP: POST /orders] --> O[orders]
    O -->|OrderAccepted event| I[inventory]
    O -->|OrderAccepted event| P[payments]
    I -->|StockReserved event| O
    P -->|PaymentAuthorized event| O
    O -->|OrderCompleted event| N[notifications]
    N --> M[Email / external provider]
```

This diagram is **illustrative**; do not assume Spring Modulith automatically creates these modules or wires these events as shown. Module boundaries are determined by package organization, APIs, and application configuration. Interactions can be direct bean calls, synchronous event publications, or asynchronous listeners; each type requires different signals.

Distinguish **three maps**:

| Map | Question Answered | Source |
|---|---|---|
| **Static design** | Which module is allowed to depend on which module? Which beans/events are public API? | `ApplicationModules`, `verify()`, `Documenter` / Application Module Canvas |
| **Runtime structure** | How does the application currently recognize modules and dependencies? | Spring Modulith Actuator `/actuator/modulith` |
| **Execution path** | Which modules did today's requests/events actually traverse, how long did they take, and where did they fail? | Metrics, traces, structured logs, and event publication status |

**The module graph is not a live traffic map.** A dependency present in the graph might not have been invoked; a trace only reflects operations that are instrumented and sampled. Combine both types of evidence to avoid false conclusions.

For example, `orders` depends on `payments` in the graph, yet no `payments` span appears for a request: perhaps that business branch did not require payment, perhaps sampling dropped the span, or context propagation broke. Do not conclude "the module is not running" from a single missing trace alone.

## 2. Choose Signals by Question, Not by Collection Capability

First, write down the questions that the on-call operator or development team actually needs to answer.

| Operational Question | Priority Signal | Why | Owner / Handler |
|---|---|---|---|
| Can users create orders? | Request success/error rate and latency of the order placement flow | Reflects the user-visible outcome | `orders` team |
| Where is an accepted order getting delayed before completion? | Age of `pending` orders, time from accepted to completed; sampled traces along the flow | Measures business outcome and identifies slow stages | `orders` team with event-consuming modules |
| Are events being published at the expected rate? | `module.events.published` by module/event type | Detects changes in event emission rate | Event-publishing module owner |
| Are listeners failing or are events piling up? | Count of failed/incomplete publications, oldest publication age, and retry count | Successful event publication does **not** mean the consumer succeeded | Listener module owner / event registry operator |
| Which cross-module calls are consuming time? | Selective module-entry spans and timers for critical operations | Helps isolate bottlenecks without instrumenting every helper | Integration team |
| Were architectural boundaries broken after a release? | `ApplicationModules.verify()`, module graph/Canvas diff | Checks architecture via source code | Tech lead / architect |
| Is the overall system overloaded? | CPU, heap, GC, threads, connection pool, and HTTP server metrics | Diagnoses shared infrastructure issues | SRE / platform |
| Is there a specific error to investigate? | Structured logs with correlation/trace ID, bounded error codes | Supports investigating an individual transaction | Module-owning team |

A useful rule: **every important metric must have an associated decision**. If nobody knows what to do when a metric rises or falls, its priority is lower than signals already tied to an action.

## 3. Build a Minimal Telemetry Set: P0, P1, and P2

Not every signal type needs to be shipped on day one. Use the following order for a modular monolith with orders, payments, and asynchronous events.

| Tier | What to Include | Selection Criteria |
|---|---|---|
| **P0 — from day one in production** | Health/readiness; request throughput, error, duration; one key business SLI; critical event failures or backlogs; error logs with trace/correlation ID; architecture verification in CI | Missing these signals makes it hard to detect incidents directly impacting customers or data |
| **P1 — once the system has multiple modules and async flows** | Access-controlled `/actuator/modulith`; module-entry tracing; event publication metrics; lag per module/listener; module dashboards and trace propagation across executors | Needed to pinpoint where errors/latency originate, inspect coupling, and manage event recovery |
| **P2 — for targeted investigations** | Custom observations on business stages, dedicated metrics for specific event types, per-operation histograms, business funnels, profiling, adaptive trace sampling | Add only after knowing the exact question and storage/label cost |

**Note:** P0 does not mean Spring Modulith provides every metric in the table. Signals such as **age of pending events, failed event count, overdue orders, or checkout business-success** usually must be measured by the application, business state store, event publication registry, or monitoring infrastructure. Do not mistake a custom metric for a framework default metric.

### 3.1. Why Not Turn Everything On?

Instrumenting every repository method, every DTO mapping, or every loop produces:

- Overly long traces where most spans reveal nothing about module boundaries.
- Increased exporter, collector, and storage costs.
- High-cardinality metrics caused by class/method names, exception messages, transaction IDs, or dynamic endpoints.
- Difficulty distinguishing user-impacting failures from normal behavior.

Add more instrumentation only where there is a clear **decision point**: calls to a payment partner, critical transactions, event-processing steps, or business phases requiring a dedicated SLO.

## 4. What Does Spring Modulith Provide Out of the Box?

In the Spring Modulith 2.2 documentation, the production-ready capabilities include Actuator support to expose module structure and observability to record interactions at module APIs. The `spring-modulith-starter-insight` starter bundles these capabilities for runtime environments.

### 4.1. Architectural Information

- `ApplicationModules.of(ShopApplication.class)` builds the application module model.
- `verify()` checks structural and dependency rules.
- `Documenter` generates component diagrams and the **Application Module Canvas**: module APIs, beans, aggregate roots, published/listened events, and configuration.
- `/actuator/modulith` exposes module identifiers, display names, base packages, and dependencies at runtime when the endpoint is enabled.

An illustrative architecture and documentation test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleArchitectureTest {

    @Test
    void verifyAndDocument() {
        var modules = ApplicationModules.of(ShopApplication.class);
        modules.verify();
        new Documenter(modules).writeDocumentation();
    }
}
```

`ShopApplication` is the Spring Boot application class defined by the project. The example requires the Modulith core and test/docs dependencies matching your version line. Documentation is generated only when the test runs. Save the graph/Canvas diff when modules change in a pull request so everyone knows who added a dependency on which module.

### 4.2. Event Publication Metrics

According to the Spring Modulith 2.2 reference, there are two counter forms:

| Logical Name | Meaning | Characteristics |
|---|---|---|
| `module.events.published` | Total domain event publications | Tagged with `module.identifier`, `module.name`, `module.event.type` |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Counter per module and event type | Metric name changes if the module identifier or event class name changes |

Therefore, if `orders` publishes `OrderAccepted`, the counter increment indicates that **the event was published**. It does **not** confirm that `inventory` reserved stock, `payments` recorded the transaction, or `notifications` sent an email. To alert on processing failures, examine the **event publication lifecycle** and business state.

Furthermore, class-specific metric names easily break charts when refactoring `OrderAccepted` to `OrderPlaced`. Long-lived dashboards should prefer the aggregate metric with bounded tags; when using dedicated metrics for investigation, note the naming risk.

### 4.3. Spans at Module Boundaries

Spring Modulith can create spans upon entering Spring components belonging to an **application module's API**, rather than automatically creating spans for every method in the JVM.

Documented module tags include:

- `module.identifier`: technical identifier of the module.
- `module.name`: display name.
- `module.invocation-type`: invocation type, such as bean or event listener.
- `module.method`: invoked method.

These help answer "which module does this span belong to?" or "which listener is involved?". However, without an exporter/tracing bridge, spans may not appear in Jaeger/Tempo/Zipkin. If sampling is low, an individual trace may also be incomplete.

**Preferred practice:** check built-in capabilities before adding custom annotations, aspects, or custom trace interceptors, avoiding double-counting latency and creating useless nested spans.

## 5. Choose SLIs/SLOs at the Business Flow Level

An SLO is a commitment on an important outcome; an SLI is the quantity measuring that outcome. Module-level telemetry helps find root causes, but **SLOs should reflect user experience or business outcomes**, not just span counts.

Suppose the team agrees on the following illustrative targets:

| SLI | Measurement Definition | Example SLO | Source |
|---|---|---|---|
| **Order acceptance success rate** | Accepted order requests / total valid requests | ≥ 99.9% over 30 days | HTTP outcome or clearly defined business counter |
| **Order acceptance latency** | Time from API start until acceptance is reported | p95 ≤ 500 ms | HTTP timer/Observation of the order creation operation |
| **Order completion delay** | From `OrderAccepted` until the order reaches `COMPLETED` | 99% completed within 2 minutes | Business timestamps in `orders` |
| **Event recovery** | Time critical publications stay incomplete | No critical publication pending over 5 minutes | Registry/query by state, age, listener |
| **Architecture integrity** | `verify()` result and graph diff on release branch | 100% of release builds have passing tests | CI, `Documenter` |

All numbers above are **exercises only**; real teams must choose them based on partner commitments, load, and business behavior. Several points must be clarified right when defining them:

1. **"Accepted" is different from "Completed".** An API returning `202 Accepted` or `201 Created` does not guarantee payment has finished processing. If the flow uses eventual consistency, include an SLI for completion latency or backlog.
2. Define what a **valid** request is. Validation errors (4xx) may be expected behavior and should not automatically count as system errors in the SLO.
3. If an event is retried, the number of listener executions can exceed the number of unique business events; avoid using publication execution count as the denominator for "completed order" rate.
4. Align measurement windows and data freshness intervals. Do not compare one-minute throughput against a 30-day latency SLO to declare the system healthy or unhealthy.
5. Trace sampling aids diagnosis; it is **not** a reliable source for total transaction counts. Count using meters and business data.

An SLO can be computed accurately using HTTP/application meters if success states are clearly classified. If no business counter exists yet, first define how success/failure outcomes are recorded; **do not build a dashboard solely on whether spans exist**.

## 6. What Telemetry Needs to Be Added Custom?

Choose very few custom measurements, focusing only on gaps not already covered by Spring Boot or Spring Modulith.

### 6.1. Custom Observation for a Business Phase

Suppose `orders` has an "order confirmation" step with its own SLO. Micrometer Observation can both measure duration and create trace context when paired with the appropriate handler/bridge.

```java
package com.example.shop.orders;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderConfirmationFacade {

    private final ObservationRegistry observations;
    private final OrderWorkflow orders;

    public OrderConfirmationFacade(
            ObservationRegistry observations,
            OrderWorkflow orders) {
        this.observations = observations;
        this.orders = orders;
    }

    public void confirm(String orderId) {
        Observation.createNotStarted("business.order.confirm", observations)
                .contextualName("order.confirm")
                .lowCardinalityKeyValue("module.identifier", "orders")
                .lowCardinalityKeyValue("business.operation", "confirm")
                .observe(() -> orders.confirm(orderId));
    }
}

// Application-implemented interface; place in the appropriate public API.
interface OrderWorkflow {
    void confirm(String orderId);
}
```

Design notes:

- `business.order.confirm` and `order.confirm` are logical names that **do not change across environments**.
- `module.identifier=orders` and `business.operation=confirm` have bounded value sets.
- `orderId` must not be attached as a metric tag or span name. If you want to include IDs in traces for investigation, evaluate access control and sensitive data policy; typically use a controlled correlation ID.
- If `orders.confirm` already creates a module-entry span, the observation above only makes sense when measuring **a distinct business phase**; if it overlaps completely, consider removing the custom observation.

When the metric handler is active, the timer name is queried via the registry by observation name. When exported to Prometheus or another system, **exported meter names may be normalized**; inspect actual output at `/actuator/metrics` and the exporter before writing queries.

### 6.2. Pending Publication Count and Oldest Publication Age

Spring Modulith includes the **Event Publication Registry** to track event delivery to transactional listeners, along with publication states. On the 2.2 line, the states include:

```text
PUBLISHED -> PROCESSING -> COMPLETED
                 |
                 +----------> FAILED -> RESUBMITTED -> PROCESSING
                                    |
                                    +----------------> ABANDONED
                                    (policy-based; since 2.2)
```

The diagram above illustrates key state transitions, not the entire state machine. A publication can be marked `FAILED` when a listener throws an exception or by the staleness monitor (if enabled). `ABANDONED` means retries have been given up, which is **different** from `COMPLETED`.

For operations, you can add a collector/query via the registry interface or an appropriate persistence store and expose **application-defined** metrics, such as:

| Suggested Custom Metric | Type | Bounded Labels | Question |
|---|---|---|---|
| `business_event_publications_pending` | Gauge | `consumer_module`, `event_type`, `state` | How many publications are waiting to be processed? |
| `business_event_publication_oldest_age_seconds` | Gauge | `consumer_module`, `event_type` | How long has the oldest publication been stuck? |
| `business_event_publications_failed_total` | Counter | `consumer_module`, `reason_class` | How many processing failures occurred per failure category? |
| `business_order_completion_seconds` | Timer / histogram | `flow=order_checkout`, `outcome` | How long does it take from order acceptance to completion? |

**The names in the table are suggestions, not default Spring Modulith metrics.** Logic calculating `pending`/`oldest age` must define how to treat `FAILED`, `RESUBMITTED`, and `ABANDONED`, cleanup of completed publications, as well as the actual schema of the persistence implementation. Measure `ABANDONED` separately so permanent failures are not missed.

**Choose cheap measurements:** do not scan the entire publication table on every HTTP request. Use properly indexed aggregate queries, a periodic collection task, or data already available from monitoring persistence. Tune frequency to event rate and system budget.

### 6.3. Classify Errors with Bounded Codes

Payment errors typically have categories such as `timeout`, `validation`, `provider_error`, `declined`. You can use these as a `reason_class` tag if the value set is controlled. Never use exception messages, full URLs, UUIDs, or partner response text as metric labels.

This classification guides action: `declined` caused by business rules may not need to page SRE; a spike in `provider_error` combined with completion lag may require shifting traffic or isolating a dependency.

## 7. Logs and Traces: Maintain Correlation Without Leaking Data

Metrics reveal trends; traces follow the path of a sampled transaction; logs explain specific situations. A clean trace that cannot be linked to an asynchronous listener's logs still lacks operational value.

### 7.1. A Minimal Log Schema

An **illustrative** log record example:

```json
{
  "timestamp": "2026-11-27T04:30:00Z",
  "level": "ERROR",
  "service": "shop-app",
  "environment": "prod",
  "module": "payments",
  "operation": "authorize",
  "eventType": "OrderAccepted",
  "errorCode": "PARTNER_TIMEOUT",
  "traceId": "trace-id-example",
  "spanId": "span-id-example",
  "message": "Payment provider timed out"
}
```

The `traceId`/`spanId` fields are present only if the active tracing context is propagated and the logging pattern/appender is configured to include them. Do not hardcode illustrative trace IDs; the runtime generates IDs when a trace is created.

When logging:

- Use bounded error codes, event types, and module identifiers for structured filtering.
- Set `WARN`/`ERROR` levels according to impact; avoid logging every routine retry as a P0 incident.
- Log deliberately at business boundaries and where exceptions are handled; avoid logging the same full stack trace across 4 consecutive modules.
- Do not log tokens, secrets, PANs, payment details, sensitive payloads, Authorization headers, or entire event messages if they contain user data.
- When needing to look up a specific order, use access-controlled search over correlation IDs with defined log retention—do not put that ID into a metric label.

### 7.2. Spans and Context Propagation

An ideal trace flows through:

```mermaid
sequenceDiagram
    participant H as HTTP request
    participant O as orders
    participant E as Async executor
    participant P as payments
    participant L as Log/trace backend
    H->>O: submitOrder
    Note over O: business.order.confirm
    O->>E: publish OrderAccepted
    E->>P: handle event
    Note over P: module-entry span
    O-->>L: order accepted
    P-->>L: authorization result
    Note over O,P: Shares trace context when propagation is configured
```

When a listener runs on another thread, you cannot rely on the original request's `ThreadLocal` to automatically attach a parent span. For custom executors on supported Framework/Boot versions, register `ContextPropagatingTaskDecorator`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class TraceContextConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
```

The bean snippet above follows current Spring Boot/Framework guidance for custom `AsyncTaskExecutor` setups. **Verify that the executor actually uses the decorator.** If Boot auto-configures `AsyncTaskExecutor` and your version supports it, you can enable `spring.task.execution.propagate-context=true`; for Reactor, use `spring.reactor.context-propagation=auto`. These mechanisms are options depending on execution model and version, not a universal switch for every system.

When events cross a **message broker or another process**, propagate context via headers/protocol according to the chosen tracing propagation format. When an event is retried after an application restart, do not assume the old span is still active; trace continuation and linking must be intentional.

To prove context propagation works, run a test with an async listener and inspect the trace backend or an in-memory tracing handler: the listener span has the parent/link as designed, the module tag is correct, and logs include the trace ID when context is active. Do not treat matching span names as proof of propagation.

## 8. Stand Up a Just-Enough Telemetry Stack

This section assumes an application already using Spring Boot and a **compatible Spring Modulith release line per the compatibility matrix**. Illustrative Maven dependencies with the project-managed Modulith BOM:

```xml
<!-- Spring Modulith Insight: Actuator module info + module observability -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>

<!-- Export metrics if Prometheus is chosen -->
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>

<!-- Test boundaries and generate module documentation -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

The `insight` starter includes Modulith Actuator and observability support. To see traces in a backend, you also need the **bridge, exporter, and collector** matching your Spring Boot/Micrometer version and chosen observability stack; adding `insight` alone does not guarantee traces are shipped.

Example `application.yml`:

```yaml
spring:
  application:
    name: shop-app

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
  metrics:
    tags:
      application: ${spring.application.name}
      environment: ${DEPLOYMENT_ENV:local}
  tracing:
    sampling:
      probability: ${TRACE_SAMPLE_PROBABILITY:0.10}
```

Points to verify:

- `/actuator/metrics` requires an active Actuator/meter registry; `/actuator/prometheus` requires the Prometheus registry.
- `/actuator/modulith` requires Spring Modulith Actuator infrastructure to be enabled and the endpoint exposed.
- `management.tracing.sampling.probability` only controls sampling rate; the exporter/collector determines whether traces reach the backend.
- `environment` should have a fixed set of values (`local`, `dev`, `staging`, `prod`). Put the environment into tracer resource attributes, such as OpenTelemetry `deployment.environment.name`, using the appropriate exporter/collector mechanism. **Metric common tags do not automatically propagate to trace resource attributes.**
- Management endpoints and module documentation can expose internal structure. Place them on a management network or require authentication/authorization; do not open them publicly just to make Grafana scraping easier.

**Configurations are implementation examples, not a substitute for version documentation.** Starter names, context propagation properties, and test APIs can differ between Modulith 1.x/2.x or Boot 3.x/4.x. Lock down your BOM pair before copying.

## 9. Design Metrics and Tags to Avoid Cardinality Explosion

A metric name must remain stable across environments. Tags enable grouping; use only values with strict bounds.

| Good Bounded Tag | Do Not Use as Metric Label | Where to Put It When Truly Needed? |
|---|---|---|
| `module.identifier=orders` | `orderId=78a...` | Policy-protected trace attribute/log |
| `business.operation=confirm` | `requestId=<uuid>` | Correlation ID in logs/traces |
| `outcome=success|failure` | `errorMessage=<free text>` | Data-controlled logs |
| `reason_class=timeout|validation|provider` | `customerEmail=<email>` | Exclude from telemetry unless strictly required |
| `environment=dev|staging|prod` | `instanceId=<thousands of pods>` if multiplied across many other labels | Platform-managed resource/instance dimensions |

Not every key in the first column needs to appear on every meter. Add a tag only when a dashboard or alert uses it. The `module.identifier` value from Modulith should match the module graph. Renaming packages can change inferred module names; when a stable identifier is needed, consider declaring `@ApplicationModule(id = "orders")` in `package-info.java` and verifying it.

**Telemetry budgets** should explicitly bound: number of modules, event types, operations, environments, application versions, retention, and sampling. Series count grows by the **Cartesian product** of label dimensions; adding just one label with tens of thousands of values is enough to drive massive cost.

Do not count total transactions via sampled spans. Do not create a timer named `confirm-order-<orderId>`. Do not copy all domain event fields into labels via `ModulithEventMetricsCustomizer` without controlling values; doing so can trigger unexpected cardinality.

## 10. Design Three Actionable Dashboard Views

### 10.1. Service Overview View

Prioritize **what users experience**:

- Request rate, error rate, and duration of order/payment endpoints.
- Counts of `accepted`/`completed`/`failed` orders by business outcome and completion latency.
- Availability, connection pool, CPU/heap/GC, and exporter health.

P0 alerts should be based on user impact (for example, a sufficiently large and sustained 5xx error rate), rather than merely `CPU > 80%` or "an exception occurred."

### 10.2. Module Flow View

Prioritize **cross-module interactions**:

- Event publication rate by `module.identifier` and `module.event.type`.
- Pending/failed/abandoned publications and oldest age by listener or critical event group — these metrics **must be added by the application** if no other measurement system exists.
- Latency by intentionally instrumented business phases.
- Links from charts to sampled traces and logs filtered by correlation ID.

Illustrative PromQL query **after verifying the exact names produced by your exporter**:

```promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total{
    application="shop-app",
    environment="prod"
  }[5m])
)
```

`module_events_published_total` and the underscore-formatted labels are **examples of Micrometer/Prometheus naming conversion**. Different registries/versions may name them differently. Before using, inspect `/actuator/prometheus`, metric metadata, and actual labels directly; do not copy queries blindly.

If the query above shows events continuing to be published steadily while pending publications keep rising, that signals suspected **consumer lag/failure**, not that the producer stopped publishing.

### 10.3. Architecture and Change View

- Module diagrams generated at build time, versioned and diffed.
- Added/removed dependencies between modules.
- Module identifiers in `/actuator/modulith` compared against the build baseline.
- Links to dashboards for modules that changed in the release.

This does not have to be a live-streaming screen. Module dependency changes only happen when code or deployments change; checking in **CI and at release time** is usually more useful than scraping the module graph every few seconds.

## 11. Alert Based on Risk and Ownership

| Illustrative Alert | Suggested Condition | Severity | First Action |
|---|---|---|---|
| **Order acceptance error budget burn** | Valid-request error rate exceeds threshold across multiple windows | P0 if many customers affected | Check recent release, errors in `orders` and dependencies |
| **Order completion backlog** | `oldest_age_seconds` exceeds target, or pending grows continuously | P0/P1 depending on affected order count | Check `inventory`/`payments` listeners, registry, and dependencies |
| **Failed/abandoned publication** | Critical failed publications exceed threshold | P1 or P0 depending on impact | Classify failure, check retry policy and transactions |
| **Partner payment latency** | Sustained increase in partner operation p95 accompanied by error outcomes | P1 | Open `payments` traces, inspect timeouts/circuit breakers |
| **Actuator/telemetry pipeline missing** | Scrape target or exporter stops receiving metrics | Operational P1 | Check service discovery, network, credentials, collector |
| **Unexpected module dependency** | `ApplicationModules.verify()` fails or graph diff unapproved | Release blocker in CI | Check imports, API boundaries, module configuration |

Alert on **symptoms first, causes second**. An `OrderAccepted` event published but not yet processed does not mean a customer failed immediately; however, if it exceeds the 5-minute threshold and delays order completion, it can become a directly impacting error.

Alerts must specify the module owner, dashboard/query, and a concise runbook. Avoid paging or emailing the whole team on every retry, which creates noise and causes responders to ignore real alerts.

## 12. Verify Telemetry with Tests and Simulated Incidents

Successfully configuring an exporter is not enough: you must prove signals increment at the right time, carry the right tags, preserve trace relationships, and provide enough data to investigate.

### 12.1. Architecture Checks

- Run `ApplicationModules.of(ShopApplication.class).verify()` in CI.
- Generate `Documenter.writeDocumentation()` and compare the module graph/Canvas against the baseline.
- If using `@ApplicationModule(id)`, confirm the identifier matches the `module.identifier` tag at runtime.

### 12.2. Metric Checks

- Send a valid order request; verify the HTTP success/latency meter and business SLI if present.
- Publish an `OrderAccepted`; verify `module.events.published` increments on the right module.
- Send two events of the same type and confirm the counter increments twice — **do not** infer that the listener succeeded twice.
- If the application has custom gauges for publications, simulate a listener failure and confirm `pending/failed/oldest-age` reflect the state.
- Inspect the exporter: bounded labels, stable metric names across dev/staging/prod, no `orderId` in labels.

### 12.3. Trace and Log Checks

- Call the `orders` → `payments` path directly; inspect the module-entry span and `module.identifier`.
- Run an asynchronous `@ApplicationModuleListener`; verify context propagation via parent/link per tracing policy.
- Simulate a payment timeout; follow the trail from alert to a sampled trace, then to a log containing `errorCode=PARTNER_TIMEOUT`.
- Lower sampling to production levels to test exporter behavior; confirm meters/SLOs still count accurately even when spans are not always captured.

### 12.4. Actionability Check

Have someone who **did not write the instrumentation** read the dashboard and answer:

1. How many orders are affected?
2. When did the error start, and which module does it belong to?
3. Are events failing to publish, or published but not completed by listeners?
4. Can a representative trace/log be found?
5. What is the first step in the runbook, and who should be contacted?

If they cannot answer, improve signal definitions or dashboard links instead of adding dozens of purposeless metrics.

## 13. Rollout Roadmap for a Small Team

### Phase 1 — Architectural Baseline and User Outcomes

Finalize `orders`, `payments`, `inventory`, `notifications` along with owners. Run `verify()` and generate the Canvas. Define the `order acceptance success` and `order completion delay` SLIs. Enable HTTP server metrics and structured logs with correlation/tracing context if infrastructure permits.

**Deliverable:** a dashboard answering "can customers place orders and do orders complete?".

### Phase 2 — Explain Module Interactions

Enable the Insight starter, expose `/actuator/modulith` within protected boundaries, add the registry/exporter and event publication dashboard. Enable module-entry traces with controlled sampling. Use consistent module identifiers across the graph, metrics, and traces.

**Deliverable:** ability to trace from a transaction to the module likely causing latency or failure.

### Phase 3 — Event Reliability

If using the Event Publication Registry, design collectors for `pending`, `FAILED`, `ABANDONED`, and oldest age. Verify rollback behavior, retry/resubmission, staleness, and completed-publication cleanup policies. Add backlog alerts with runbooks for critical listeners.

**Deliverable:** visibility into which events are stuck and a recovery path, rather than only seeing the published-event counter go up.

### Phase 4 — Cost and Precision Optimization

Measure telemetry cost, remove spans/meters that drive no decisions, audit cardinality, redact sensitive data, run game-day failure tests, and prove alerts are actionable. Add custom observations only when needed to measure uncovered business phases.

**Deliverable:** a right-sized telemetry suite, stable across environments and releases, backed by dashboards and response procedures.

## 14. Common Telemetry Selection Mistakes

| Wrong Choice | Problem | How to Redesign |
|---|---|---|
| Using `module.events.published` to conclude event processing succeeded | The counter counts **event emission**, not listener success | Track the event publication lifecycle and business state |
| Using the module graph to infer requests hit every dependent module | The graph is static structure, not live traffic | Compare sampled spans and path metrics |
| Only collecting CPU/heap metrics | Unknown whether customer orders or payments succeed | Add SLIs based on business outcomes |
| Treating HTTP `200/202` as order completion | Eventually consistent flow has not finished | Add completion latency and backlog signals |
| Putting order IDs in metric names/tags | High cardinality, high cost, and data leak risk | Keep labels bounded; use correlation IDs in logs/traces per policy |
| Enabling 100% trace sampling in production without a budget | Exporter load and storage surge sharply | Set appropriate sampling, retention, and exporter limits |
| Adding custom observations to every method | Overlaps with default instrumentation and clutters traces | Instrument module boundaries and critical business phases |
| Context missing across async listeners | Traces split, making cross-module root cause hard | Configure executor propagation and test the execution path |
| Failing to distinguish log, metric, and resource labels | Dashboards cannot filter consistently across environments | Standardize schema for service/module/environment |
| Checking only `/actuator/health` | App stays alive while event backlogs and business failures grow | Add business SLIs + publication reliability signals |
| Building too many alerts upfront | Causes duplicate/noisy alerts | Start with user-impact and backlog; add alerts from real incidents |

## 15. Complete Design Exercise

**Scenario:** A modular monolith processes 1,000 orders/minute (assumed figure for discussion) with four modules: `orders`, `inventory`, `payments`, `notifications`. `orders` publishes `OrderAccepted`, and listeners handle it asynchronously. Symptoms: customers see orders stuck in "processing" for a long time; the HTTP dashboard remains green; the system has many payment retries; most traces break when listeners run.

**Tasks:**

1. Draw the module graph and distinguish static dependencies from actual event flows.
2. Select **at most eight P0/P1 signals**. For each signal, specify its name, source, meaning, module owner, threshold, action, and cost/cardinality.
3. Separate signals provided out of the box by Spring Boot/Spring Modulith from signals that must be built custom. Explicitly state what `module.events.published` measures.
4. Write the SLI for `order completion delay` using business timestamps, without substituting HTTP acceptance duration.
5. Design backlog/failed publication metrics and handle the `ABANDONED` case.
6. Propose how to propagate context across async listeners, correlate logs with traces, and cap sampling.
7. Create an overview dashboard, a module dashboard, and a runbook for handling `payments` timeouts.
8. Simulate a listener failure and explain which telemetry catches it before customers report an issue.

**A reference set of eight signals:** (1) request success rate, (2) request latency, (3) order completion delay, (4) event published rate, (5) pending publication count, (6) oldest pending age, (7) failed/abandoned publication count, (8) module-entry traces with correlation IDs in logs. Architecture verification and the module graph run through CI/documentation and do not necessarily occupy a time-series metric in this set of eight.

**Acceptance criteria:**

- Know **what to measure to decide what**; every alert has an owner.
- Never confuse **published** events with **completed** events.
- Have signals across user experience, module interaction, and event recovery.
- Have a troubleshooting path from dashboard to trace/log and from trace to module graph.
- Keep metric/span/tag names stable without unbounded-cardinality values.
- Have practical verification tests for async context propagation and at least one failed publication case.
- Be able to explain why certain types of instrumentation are **not needed yet**.

## 16. References

The references below are based on current Spring Modulith/Spring Boot documentation. When applying them to another branch, use version-locked URLs to verify APIs, dependencies, and properties.

1. [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module boundaries, public APIs, dependencies between application modules.
2. [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): `Documenter`, module graph, Application Module Canvas.
3. [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, Modulith Actuator, module-entry spans, and `module.events.published`.
4. [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, Event Publication Registry, lifecycle, and handling failed events.
5. [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): metrics, traces, Micrometer Observation, and context propagation.
6. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): core meters, exporters, common tags, and Prometheus.
7. [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): observation lifecycle, low-/high-cardinality key-values.
8. [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): resource attributes and common semantic names for telemetry.

**Operational principle:** start with signals for **user outcomes and event reliability**; use Spring Modulith to tie those signals to **verified module boundaries**. Expand telemetry only when new questions, new risks, or game-day incident tests reveal a real gap.
