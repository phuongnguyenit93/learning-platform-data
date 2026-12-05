# Integrating with OpenTelemetry or Brave

> **Chapter:** Insight starter  
> **Context:** Spring Modulith in a Spring Boot application with multiple application modules. This lesson focuses on shipping inter-module interaction traces to an observability system via **OpenTelemetry** or **Brave**, allowing runtime behavior to be cross-checked against architectural boundaries.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of Spring Modulith Insight starter, Micrometer Observation, Micrometer Tracing, OpenTelemetry, Brave, and the trace backend.
2. Choose **one** appropriate tracing pipeline: OpenTelemetry → OTLP or Brave → Zipkin, and configure dependencies and exporters matching your Spring Boot version.
3. Read spans entering application modules, especially the `module.identifier`, `module.method`, and `module.invocation-type` tags.
4. Preserve or restore trace context across HTTP, `@Async`, and `@ApplicationModuleListener`; avoid confusing event publication with guaranteed processing success.
5. Diagnose cases where the module graph displays normally, yet traces are missing, split across branches, or logs lack correlation IDs.

## 1. Why Does Insight Starter Need OpenTelemetry or Brave?

Spring Modulith views an application as a collection of **application modules**. It can detect module boundaries, expose dependency relationships via Actuator, and record interactions of Spring components in module APIs. When a call enters a module, Modulith's observability layer can produce measurement metadata to observe the invoked method, invocation type, and target module.

However, distinguish carefully:

- **Spring Modulith Insight starter:** activates Actuator support and module-related instrumentation; supplies information about *which module is being entered*.
- **Micrometer Observation:** unified model for creating observations and metadata; connects measurement capabilities with tracing.
- **Micrometer Tracing:** API/bridge layer working with concrete tracing implementations.
- **OpenTelemetry or Brave:** tracing implementations that create/manage spans and trace context.
- **OTLP exporter or Zipkin reporter:** ships spans externally.
- **Collector/backend/UI:** ingests, stores, and displays traces for investigation.

```mermaid
flowchart LR
  A["Spring Boot application<br/>orders / payments / inventory"] --> M["Spring Modulith<br/>Insight starter"]
  M --> O["Micrometer Observation<br/>module entry spans"]
  O --> T["Micrometer Tracing"]
  T --> B{"Choose one<br/>tracer"}
  B -->|OTel bridge| E["OpenTelemetry<br/>OTLP exporter"]
  B -->|Brave bridge| R["Brave<br/>Zipkin reporter"]
  E --> C["OTel Collector<br/>or OTLP backend"]
  R --> Z["Zipkin server"]
```

**Core point:** You do not need to write custom instrumentation per module just to generate module entry spans. Spring Modulith provides module semantic information; Micrometer and the tracer turn that information into exportable traces. Adding Insight starter alone **is not enough** to guarantee a trace appears in Zipkin, Jaeger, or Grafana Tempo: you also need a tracer bridge, exporter, configuration, and a running backend.

### 1.1. Module Graph and Traces Answer Two Different Questions

| Data | Question answered | Do not infer |
| --- | --- | --- |
| `/actuator/modulith` | Which module depends on which module, and with what dependency type? | That the dependency actually executed in the recent request. |
| Module entry span | Which call entered which module, and how long did it take? | That every method in the module has its own span. |
| Trace by `traceId` | How are spans linked within a single execution? | That every async task always stays inside the parent trace. |
| `module.events.published` | How many events were published according to instrumentation? | That listeners committed successfully. |
| Event publication registry, logs, and business data | Are events still pending/retrying, and what is the actual outcome? | That this data comes automatically just from a tracing exporter. |

## 2. Choosing OpenTelemetry or Brave

Both options receive observation data from Micrometer; they differ mainly in tracing ecosystem and how data is reported.

| Criterion | OpenTelemetry (OTel) | Brave |
| --- | --- | --- |
| Spring Boot integration | Micrometer Tracing OTel bridge; dedicated starter in Boot 4.x | Micrometer Tracing Brave bridge; Zipkin starter in Boot 4.x |
| Common export path | OTLP over HTTP/gRPC to a Collector or OTLP-capable backend | Zipkin reporter sending spans to the Zipkin API |
| Compatible receivers | OTel Collector, Tempo, Jaeger, or OTLP-accepting platforms | Zipkin; platforms with Zipkin-compatible ingestion |
| Propagation | Supports W3C Trace Context and compatible configurations | Supports W3C/B3 per framework configuration |
| How to choose | When infrastructure standardizes on OTLP or has a central Collector | When already running Zipkin/Brave and wanting direct integration |

**An application should pick one primary tracer bridge** for the Spring Boot-managed tracing pipeline. Do not arbitrarily put both `micrometer-tracing-bridge-otel` and `micrometer-tracing-bridge-brave` on the classpath: auto-configuration selection becomes hard to control and tracing risks duplication or inconsistency.

Choosing OTel or Brave **does not alter the nature of application module boundaries**. In both cases, Modulith observes the same module entry points if instrumentation and runtime environment are equivalent.

## 3. Preparing the Foundation and Versions

The configuration section below separates two branches because **Spring Boot 3.5 and 4.x have different tracing dependencies and properties**. Use the branch matching your application version; never mix half of a Boot 3 configuration with half of a Boot 4 configuration.

General prerequisites:

1. The application is a Spring Boot app with valid application modules identifiable from packages/Spring Modulith metadata.
2. Use a Spring Modulith version compatible with your Spring Boot version; prefer official dependency management/BOMs rather than guessing individual artifact versions.
3. Have a running trace receiver: for example, OTLP HTTP at `localhost:4318` or Zipkin at `localhost:9411`.
4. The environment permits sending data from the application to the exporter endpoint; Actuator is configured to expose the endpoints needed for verification.

In the Gradle snippets below, **Spring Boot and Spring Modulith BOMs are assumed to manage versions**. Omitting versions is intentional. If dependency management is not set up yet, configure the BOM first.

### 3.1. What does Insight starter provide?

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

This starter pulls in Spring Boot Actuator support, Spring Modulith Actuator, and observability. Thus, the application can expose the module model endpoint `/actuator/modulith` and produce module entry observations/spans when the tracing layer is configured.

To use individual pieces separately, a project can declare `spring-modulith-actuator` or `spring-modulith-observability-core`, but when learning about **Insight starter**, using the starter alone is the cleanest path.

### 3.2. Common endpoints and options

Common example for a practice environment:

```yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics
  tracing:
    sampling:
      probability: 1.0
```

`spring.application.name` gives observability components an easily identifiable service name. `sampling.probability: 1.0` enables 100% sampling in the lab; in production systems, weigh traffic volume, cost, and security policy. `/actuator/modulith` is an architecture structure endpoint, **not** a trace viewer UI.

## 4. Option A — Spring Boot 3.5 + OpenTelemetry/OTLP

Add Insight starter along with the OTel bridge and OTLP exporter:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
```

In `application.yml`, in addition to the shared config in section 3.2:

```yaml
management:
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
```

This address assumes the Collector/backend has **OTLP over HTTP** open. Port `4317` is typically used for OTLP gRPC; do not blindly change `4318/v1/traces` to `4317/v1/traces` while keeping the HTTP exporter. When running inside Docker/Kubernetes, `localhost` points to the application container/pod itself, so the endpoint usually needs the network service name.

Data flow:

```text
Modulith module entry observation
  -> Micrometer Tracing
  -> micrometer-tracing-bridge-otel
  -> OpenTelemetry SDK/OTLP exporter
  -> OTLP endpoint (Collector/Tempo/Jaeger...)
  -> trace UI
```

OpenTelemetry Collector is **optional**: if the backend accepts OTLP directly, the exporter can connect straight to it. Using a Collector adds batching, filtering, resource limits, and routing to different observability backends.

## 5. Option B — Spring Boot 3.5 + Brave/Zipkin

Swap the tracer bridge and reporter:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-brave'
    runtimeOnly 'io.zipkin.reporter2:zipkin-reporter-brave'
}
```

Configure the Zipkin endpoint:

```yaml
management:
  zipkin:
    tracing:
      endpoint: http://localhost:9411/api/v2/spans
```

If an application does not use Spring MVC or WebFlux, some Boot 3.x combinations may require adding the HTTP sender `io.zipkin.reporter2:zipkin-sender-urlconnection`. Cross-check dependencies against the documentation for your exact Spring Boot minor version.

Data flow:

```text
Modulith module entry observation
  -> Micrometer Tracing
  -> micrometer-tracing-bridge-brave
  -> Zipkin reporter
  -> Zipkin API /api/v2/spans
  -> Zipkin UI
```

**You do not need to write tracing code using Brave-specific APIs** just to see inter-module calls. To keep the application tracer-agnostic, prefer Spring/Micrometer APIs whenever additional instrumentation is needed.

## 6. If the Project Uses Spring Boot 4.x

Spring Boot 4.x provides **dedicated starters** for common tracing options. For systems using a Boot 4-compatible Spring Modulith, choose one of the two configurations below.

### 6.1. Boot 4.x + OTel/OTLP

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
```

```yaml
management:
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
```

In Boot 4, use the `management.opentelemetry.tracing.export.otlp.*` property group. `management.otlp.tracing.*` belongs to the Boot 3.x example above and should not be copied verbatim to Boot 4.

### 6.2. Boot 4.x + Brave/Zipkin

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'org.springframework.boot:spring-boot-starter-zipkin'
}
```

```yaml
management:
  tracing:
    export:
      zipkin:
        endpoint: http://localhost:9411/api/v2/spans
```

The corresponding property path is `management.tracing.export.zipkin.*`. When upgrading a project from Boot 3.x to 4.x, review both dependencies and configuration property names.

| Component | Spring Boot 3.5 | Spring Boot 4.x |
| --- | --- | --- |
| OTel bridge + exporter | `micrometer-tracing-bridge-otel` and `opentelemetry-exporter-otlp` | `spring-boot-starter-opentelemetry` |
| OTLP tracing property | `management.otlp.tracing.endpoint` | `management.opentelemetry.tracing.export.otlp.endpoint` |
| Brave bridge + reporter | `micrometer-tracing-bridge-brave` and `zipkin-reporter-brave` | `spring-boot-starter-zipkin` |
| Zipkin property | `management.zipkin.tracing.endpoint` | `management.tracing.export.zipkin.endpoint` |
| Modulith instrumentation | Boot 3.x-compatible `spring-modulith-starter-insight` | Boot 4.x-compatible `spring-modulith-starter-insight` |

These snippets are **two independent options** for each Spring Boot line, not dependencies to declare together. Treat the running application's effective version and configuration as the final source of truth.

## 7. Seeing Module Calls in Traces

Suppose there are three modules:

```text
com.example.shop
├── orders
│   ├── OrderConfirmed.java
│   └── internal/Checkout.java
├── pricing
│   ├── PriceCalculator.java
│   └── internal/DefaultPriceCalculator.java
└── notifications
    └── internal/OrderConfirmedListener.java
```

`Checkout` directly calls `PriceCalculator` to calculate pricing, then publishes `OrderConfirmed`. `notifications` has a listener handling the event after commit:

```java
// com.example.shop.orders.OrderConfirmed
package com.example.shop.orders;

import java.util.UUID;

public record OrderConfirmed(UUID orderId) {}
```

```java
// com.example.shop.notifications.internal.OrderConfirmedListener
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedListener {

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        // Example: store a request to send confirmation email for event.orderId().
        // Processing must be idempotent in case the event is replayed.
    }
}
```

The key distinction is **two different interaction forms**:

- **Bean invocation:** `orders.Checkout` calls the API bean `pricing.PriceCalculator`; this is a synchronous inter-module interaction using a regular method call.
- **Event listener invocation:** `notifications` receives `OrderConfirmed`; with `@ApplicationModuleListener`, the listener executes asynchronously as a transactional event listener and runs inside a new transaction per this annotation's semantics.

An illustrative trace may look like this (exact names and ordering depend on instrumentation, executor, and backend):

```text
Trace: HTTP POST /orders
└── orders.Checkout.placeOrder
    ├── pricing.PriceCalculator.totalFor
    │   ├── module.identifier=pricing
    │   └── module.invocation-type=bean
    └── publish OrderConfirmed

After transaction commit:
notifications.OrderConfirmedListener.on
    ├── module.identifier=notifications
    └── module.invocation-type=event listener
```

With async execution, the span in `notifications` may appear in a separate branch of the trace or in a new trace if context is lost. Do not claim a listener is guaranteed to be a child span of the HTTP request solely because `@ApplicationModuleListener` is used.

### 7.1. Module Entry Span Metadata

Spring Modulith exposes typical module entry span tags:

| Tag | Meaning | Illustrative example |
| --- | --- | --- |
| `module.identifier` | ID of the application module receiving the call | `pricing` |
| `module.name` | Display name of the module | `Pricing` |
| `module.method` | Method entered | `PriceCalculator.totalFor(..)` |
| `module.invocation-type` | Type of invocation entering the module | `bean` or `event listener` |

These tags answer *which modules participated in the request*, unlike HTTP tags that show routes/statuses. In a tracing backend, search by service name then filter by span or the `module.identifier` tag. Not every UI renders field names in the same place.

### 7.2. Connection to the Module Graph

```mermaid
flowchart LR
  O["orders"] -->|"USES_COMPONENT"| P["pricing"]
  N["notifications"] -->|"EVENT_LISTENER"| O
  O -.->|"OrderConfirmed runtime event"| N
```

In the static graph, `notifications → orders` shows the listener referencing an **event type** defined by `orders`. At runtime, the event flows from `orders` to the listener in `notifications`. These diagrams do not contradict each other: one shows code dependencies, while the other shows notification delivery direction.

## 8. Trace Context Propagation: More Than Just Having an Exporter

A span carries `traceId` and `spanId`. If parent/child relationships are preserved, investigators can follow a request from HTTP into application modules, across external services, or into async tasks.

### 8.1. Synchronous calls on one thread

In synchronous bean calls, the active tracing context normally propagates within the current scope. When calling an API on another service over HTTP, context must be injected/extracted via headers.

- With `RestClient` or `WebClient`, use the **Spring Boot-auto-configured builder**; instantiating a completely standalone client can bypass instrumentation and propagation.
- When using messaging, the framework/binder/producer/consumer must be instrumented and configured for propagation appropriately.
- Both services must agree on the header format, such as W3C `traceparent` or B3. OTel/Brave cannot link traces if one side sends a format the other does not read.

Example W3C HTTP header (illustrative value):

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

These headers carry **tracing context**, and do not by default contain business IDs like `orderId`. To query by order across the system, store business IDs in appropriate events/logs; do not set high-cardinality IDs as metric tags.

### 8.2. Across `@Async` and `@ApplicationModuleListener`

Async execution moves work onto another thread/executor. Tracing `ThreadLocal` state and MDC do not automatically follow every executor. Thus, an application may still record a listener span while losing its link to the trace originating from the request.

**For Spring Boot 3.4/3.5**, you can register a decorator per the observability guide:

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

Spring Boot's auto-configured task executor can apply this decorator. **If you configure a custom executor yourself**, attach `ContextPropagatingTaskDecorator` to the exact executor running the listener. Having a decorator bean in the context does not guarantee every custom-built executor uses it.

**For Spring Boot 4.x**, when using Boot's auto-configured `AsyncTaskExecutor`, you can enable:

```yaml
spring:
  task:
    execution:
      propagate-context: true
```

If you define custom executors, you still must configure propagation on those executors; do not assume the property above affects every custom executor. Context propagation carries scope capture/restore overhead, so enable it only where observability is needed.

With Reactive, there is also a distinction between Reactor's context and `ThreadLocal`; `spring.reactor.context-propagation: auto` can be used when the application uses Reactor and the framework version supports it.

### 8.3. Trace context vs. transaction context

`@ApplicationModuleListener` combines transactional listening, async execution, and a new transaction. Propagating tracing context across an executor **does not mean** the old transaction is retained. In the order example:

1. The `orders` transaction saves the order and publishes `OrderConfirmed`.
2. After successful commit, the listener may run in a new transaction.
3. Traces can link these steps if propagation works, yet a rollback in the listener does not roll back the already-committed order transaction.

This matters when reading traces: a trace depicts execution progression, **not** proof that all spans share a single database transaction.

### 8.4. Logs and baggage

Spring Boot with Micrometer Tracing can add correlation IDs including `traceId` and `spanId` to logs. For custom baggage, configure explicitly which fields propagate across services and which enter MDC. Baggage and log fields can carry sensitive data, so propagate only truly necessary information; avoid placing emails, tokens, or customer info in baggage/tracing tags.

## 9. How Do Event Metrics and Tracing Complement Each Other?

Spring Modulith exposes metrics for published events:

- `module.events.published`: aggregate publication counts by event type and module.
- `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`: meter for a specific event, allowing appropriate tags to be attached.

These metrics are managed by Micrometer and readable via Actuator/matching registries. To ship metrics to Prometheus or an OTLP metrics backend, configure the corresponding **metric exporter/registry**; adding only an OTLP **trace exporter** does not automatically export all metrics via OTLP.

Sample query in the lab:

```http
GET /actuator/metrics/module.events.published
```

For a given event:

| Evidence | Interpretation |
| --- | --- |
| Publish counter increases | Event was published according to instrumentation. |
| Span enters `notifications` | Listener was instrumented and an execution path was observed. |
| Listener span succeeds | Does not mean all business side effects are verified if handler logic lacks verification. |
| Publication registry present with completed record | Additional evidence of delivery/completion tracking depending on registry setup. |
| Data/email state updated | Business evidence needed to conclude the real-world outcome. |

Spring Modulith supports the **Event Publication Registry** for transactional listeners if the application configures publication persistence infrastructure. Use it when you need to determine whether publications are still incomplete or need resubmission. Traces and metrics help investigate timing/errors; they do not replace delivery guarantees, idempotency, or retries.

## 10. Hands-On Workflow from Module Graph to Trace UI

### Step 1 — Check application module structure

Start the application with Insight starter and open the endpoint once exposure is enabled:

```http
GET http://localhost:8080/actuator/modulith
```

Look for the three modules `orders`, `pricing`, and `notifications`. The static graph should reflect `orders → pricing` due to the bean dependency and `notifications → orders` due to the listener referencing the event type. JSON content depends on the actual module structure.

### Step 2 — Verify the trace shipping path

Confirm the backend listens on the right protocol and endpoint: OTLP HTTP `...:4318/v1/traces` or Zipkin HTTP `...:9411/api/v2/spans`. Inside containers, check DNS/networking and connectivity to the real service, avoiding `localhost` in the wrong context.

### Step 3 — Call a business API

Place a test order with a known ID. Let the flow call `pricing` synchronously and publish `OrderConfirmed`, waiting for commit and listener execution long enough for the exporter to flush span batches.

### Step 4 — Search traces and logs

In the Zipkin/Tempo/Jaeger UI, search for `shop-modulith` or your configured service name. Open the request's trace and locate spans with `module.identifier=pricing` and `module.identifier=notifications`. Check `module.invocation-type`, duration, error status, and `traceId` in logs.

### Step 5 — Cross-check event metrics and data state

Compare publication counts against actual processing/commit counts. If a registry is present, check for incomplete publications. If a trace is missing the listener, inspect transaction phase, executor, sampling, and exporter health.

## 11. Troubleshooting Common Issues

| Symptom | Causes to consider | How to verify |
| --- | --- | --- |
| `/actuator/modulith` returns module structure, yet backend has no traces | Insight/Actuator present, but missing tracer bridge, exporter, backend, or sampling dropped spans | Check dependencies, properties, exporter connectivity, sample rate |
| HTTP span exists, no module spans | Interaction did not hit an instrumented module API, or observability config was not activated as expected | Check boundaries, Spring beans/proxies, Modulith dependencies, specific call path |
| Boot 4 does not ship traces using Boot 3 properties | OTLP/Zipkin property names changed | Use `management.opentelemetry.tracing.export.otlp.*` or `management.tracing.export.zipkin.*` |
| Trace starts in `orders`, listener appears in another trace | Trace context not propagated across async executor, propagation mismatch, or listener runs outside original trace | Check decorator, actual executor used, header/context format |
| Logs inside `@Async` lack `traceId` | MDC or observation context not restored on the new thread | Enable context propagation for the exact executor |
| Event counter visible, yet no business effect | Listener errored, transaction did not commit, processing pending, or side effect failed | Check logs, transaction phase, publication registry, real data |
| Duplicate spans | Multiple instrumentation mechanisms wrapping the same method, or both agent and auto-configuration instrumenting | Check OpenTelemetry Java Agent, `@Observed`, AOP, active starters/tracers |
| Only some requests appear | Trace sampling below 100%, filters, exporter/backend limits | Check sampling rate and exporter status; use 100% only in labs |

**Note on `@Observed` and Java Agents:** If a method is already instrumented by Modulith, adding manual instrumentation or an agent also tracking that method can create duplicate observations. Only add manual spans when you truly need finer-grained measurements inside a module, and verify real traces before going to production.

## 12. Limitations When Interpreting Telemetry

1. **No span does not mean no dependency.** The graph detects source-code relationships; traces are affected by runtime calls, sampling, proxies, and exporters.
2. **Having a trace does not mean business success.** A listener can execute and then fail in business logic, retry, or fail while updating an external system.
3. **Trace ID is not a business ID.** Traces observe a single execution; use a key like `orderId` to track multiple retries for the same order.
4. **Metrics have cardinality limits.** Do not attach orderId, customerId, email, or requestId as metric tags; series counts can explode and strain storage.
5. **Actuator must be secured.** The module model endpoint reveals internal architecture; in real environments restrict network/access and expose only truly needed endpoints.
6. **Trace sampling affects investigations.** At low sample rates, a missing span may simply mean the request was not sampled.
7. **OTLP traces are not OTLP metrics/logs.** A trace exporter only solves the pipeline for spans; other signals need separate pipelines and exporters as required.

## 13. Self-Check Exercises

**Exercise A — choosing a bridge.** A Spring Boot 3.5 application is sending traces to an OTel Collector over HTTP port 4318. Which dependencies do you need in addition to Insight starter? Which configuration property do you use?

**Exercise B — upgrading.** After migrating from Boot 3.5 to Boot 4.x, a project still uses `management.zipkin.tracing.endpoint`. Traces do not arrive in Zipkin. What should be reviewed?

**Exercise C — broken trace.** An order request has spans for `orders` and `pricing`, yet the `notifications` listener appears with a different `traceId`. Does that prove the event was not received? Where would you check?

**Exercise D — numbers.** The `module.events.published` counter reports 100 publications, while the system recorded only 98 successful notifications sent. What can you accurately conclude from each source?

**Suggested answers:**

- **A:** with Boot 3.5, use `micrometer-tracing-bridge-otel` and `opentelemetry-exporter-otlp`, and set `management.otlp.tracing.endpoint=http://...:4318/v1/traces`.
- **B:** check the `spring-boot-starter-zipkin` dependency and the Boot 4 property `management.tracing.export.zipkin.endpoint`, as well as Zipkin connectivity, sampling, and exporter logs.
- **C:** no. The event may have been processed while trace context failed to propagate across the executor. Check the decorator/`spring.task.execution.propagate-context`, listener logs, publication registry, and business state.
- **D:** the metric only reports measured publication attempts; success requires evidence from handlers, transaction/registry, and actual data. The remaining two events may be pending, failed, or retrying; investigate before concluding.

## 14. Key Takeaways

- Spring Modulith Insight starter helps generate **module-aware observations**; OpenTelemetry or Brave turns them into exportable traces viewable in observability systems.
- **OpenTelemetry + OTLP** fits pipelines with an OTel Collector/OTLP backend; **Brave + Zipkin** fits systems already using Zipkin.
- Declare dependencies and properties **matching your exact Spring Boot version**; Boot 3.5 and Boot 4.x have important differences.
- Preserving trace context across `@Async` and listeners is the responsibility of executor/context propagation, not the module graph.
- Read the module graph, spans, event metrics, and business processing state together to verify modular architecture while the application operates.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, Actuator, module entry spans, tags, and event metrics.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): Micrometer Tracing bridges, OTel/OTLP, and Brave/Zipkin.
- [Spring Boot 4.0 — Tracing](https://docs.spring.io/spring-boot/4.0/reference/actuator/tracing.html): new tracing starters and property groups.
- [Spring Boot 3.5 — Observability](https://docs.spring.io/spring-boot/3.5/reference/actuator/observability.html): observations, metrics, and context propagation.
- [Spring Boot 4.0 — Observability](https://docs.spring.io/spring-boot/4.0/reference/actuator/observability.html): propagation for auto-configured executors and observability signals.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners and the event publication registry.
