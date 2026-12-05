# Bridge from Observation to Tracer

## 1. Why Is a Bridge Needed Between Observation and Tracer?

In a Spring Boot application, **Micrometer Observation** provides a common API to record program operations. An observation can be used to produce metrics, traces, or other observability signals through handlers registered in `ObservationRegistry`.

When an application uses **Spring Modulith**, the framework can create an observation at the entry point of an application module's API. For example, an order placement request moves from the `ordering` module to the `payment` API. Observation helps record the duration and metadata of this call. However, to see it as a **span** in Zipkin, Grafana Tempo, or Jaeger, the application also needs a tracer and a trace export path.

The **bridge from Observation to tracer** is the integration layer that turns the observation lifecycle into tracing operations. It allows instrumentation to create observations without depending directly on Brave or OpenTelemetry. A tracing handler receives the observation's start/stop events, uses the Micrometer Tracing API to create and finish spans, and the bridge implementation connects that API to the underlying tracer.

This lesson belongs to the **Micrometer tracing** chapter of the **`SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`** module. The goal of the module is to use Spring Modulith to document application module boundaries and observe interactions in a Spring Boot application, including the module graph, Actuator, event metrics, tracing, and context propagation.

After completing this lesson, you will be able to:

1. Distinguish between the Observation API, Micrometer Tracing API, bridge implementation, exporter, and tracing backend.
2. Describe the path from `ObservationRegistry` to a span.
3. Choose an appropriate Brave or OpenTelemetry bridge for a project.
4. Configure dependencies and sampling according to the Spring Boot version.
5. Understand the roles of `Tracer`, `Propagator`, and tracing observation handlers.
6. Create a business observation and verify it is converted into a span.
7. Read Spring Modulith module-entry spans and verify context propagation.
8. Diagnose cases where metrics work but traces do not appear.

## 2. Architectural Picture: From Observation to Span

A Micrometer-based tracing pipeline typically consists of the following components:

~~~mermaid
flowchart LR
    A["Instrumentation<br/>Spring Modulith / Spring Boot / application code"]
    B["ObservationRegistry"]
    C["Tracing ObservationHandler"]
    D["Micrometer Tracing API<br/>Tracer / Span / Propagator"]
    E["Bridge implementation<br/>Brave or OpenTelemetry"]
    F["Exporter / Reporter"]
    G["Tracing backend<br/>Zipkin / Tempo / Jaeger"]
    A --> B --> C --> D --> E --> F --> G
~~~

The diagram shows the logical responsibilities. In Spring Boot, several beans are auto-configured based on dependencies on the classpath; the application does not necessarily have to instantiate every layer manually in the exact order shown.

| Component | Role |
| --- | --- |
| **Instrumentation** | Creates an observation around the measured operation, such as an HTTP request, database call, or application module entry point. |
| **`ObservationRegistry`** | Manages active observations, conventions, filters, and handlers. |
| **Tracing ObservationHandler** | Receives observation lifecycle callbacks and maps them to spans. |
| **Micrometer Tracing API** | Provides abstractions such as `Tracer`, `Span`, and `Propagator`. |
| **Bridge implementation** | Connects the Micrometer Tracing API to an underlying tracing library such as Brave or OpenTelemetry. |
| **Exporter/Reporter** | Sends finished spans to a collector or backend. |
| **Tracing backend** | Stores, queries, and displays traces and related spans. |

### 2.1. Three Layers Often Confused

- **Observation** describes an execution region and its lifecycle.
- **Span** is the unit within a distributed trace, carrying trace ID, span ID, timing, parent/child relationships, attributes, and error status.
- **Exporter** ships span data out of the process for collection by a backend.

Therefore, having `ObservationRegistry` does not mean the application has a tracer; having a tracer does not guarantee an exporter; and having an exporter does not mean the collector/backend is receiving data. Each link in the chain must be verified.

## 3. Observation API and Micrometer Tracing API

### 3.1. Observation API

Micrometer Observation defines how to instrument code without coupling tightly to a specific tracing vendor. Key concepts:

| API | Function |
| --- | --- |
| `Observation` | Object representing an operation with start, stop, error, event, and scope. |
| `ObservationRegistry` | Registry coordinating observations and handlers. |
| `Observation.Context` | Holds data for a specific observation. |
| `ObservationConvention` | Defines name, contextual name, and key/value metadata. |
| `ObservationHandler` | Receives callbacks during the observation lifecycle to emit signals. |

Instrumentation can use `Observation.createNotStarted(...)` followed by `observe(...)` to manage the lifecycle. Spring Boot and Spring Modulith can also create observations automatically for instrumented points.

### 3.2. Micrometer Tracing API

Micrometer Tracing provides tracing abstractions so applications and instrumentation do not need to call Brave- or OpenTelemetry-specific APIs directly.

| API | Role |
| --- | --- |
| `Tracer` | Creates new spans, retrieves the current span, and places a span into the active scope. |
| `Span` | Represents a region in a trace; supports naming, tagging, recording errors, starting, and ending. |
| `TraceContext` | Holds trace ID, span ID, sampled flag, and related context fields. |
| `Propagator` | Injects context into a carrier when sending and extracts context when receiving. |
| `Baggage` | Carries selected context values across boundaries when configured. |

### 3.3. Bridge Implementations

Micrometer Tracing provides common bridges:

| Artifact | Connects To |
| --- | --- |
| `io.micrometer:micrometer-tracing-bridge-brave` | Brave tracer. |
| `io.micrometer:micrometer-tracing-bridge-otel` | OpenTelemetry tracer. |

A bridge provides implementations for the Micrometer Tracing abstractions. For example, when code calls `Tracer.nextSpan()`, the bridge translates that operation into the corresponding Brave or OpenTelemetry call.

**Choose one implementation for a given tracing pipeline.** Do not add both the Brave bridge and the OpenTelemetry bridge just to "keep options open"; they have different configurations, exporters, and propagation mechanisms. If you need to switch backends, change the bridge and configuration deliberately, then verify trace data.

## 4. What Does a Tracing ObservationHandler Do?

`ObservationRegistry` can have multiple handlers receiving the same observation. For example:

- A metrics handler creates timers/counters or updates meters.
- A tracing handler creates a span when the observation starts and completes the span when the observation stops.
- Other handlers can write logs or integrate with custom monitoring systems.

Thus, **a single observation can produce both a metric and a span** if both handlers are registered. Tracing does not replace metrics; two handlers process the same instrumentation source to emit different signal types.

In Micrometer Tracing, commonly used handlers include:

| Handler | Role |
| --- | --- |
| `DefaultTracingObservationHandler` | Creates a span from a standard observation and manages the span lifecycle. |
| `PropagatingSenderTracingObservationHandler` | Handles observations in a sender context, injecting trace context into a carrier before sending. |
| `PropagatingReceiverTracingObservationHandler` | Handles observations in a receiver context, extracting trace context from a carrier. |

Sender/receiver handlers only activate when instrumentation uses the corresponding context (such as `SenderContext` or `ReceiverContext`) and is configured properly. Not every observation represents a network send/receive.

### 4.1. Lifecycle of Mapping an Observation to a Span

~~~mermaid
sequenceDiagram
    participant I as Instrumentation
    participant R as ObservationRegistry
    participant H as Tracing ObservationHandler
    participant T as Micrometer Tracer
    participant B as Brave / OpenTelemetry
    I->>R: create and start Observation
    R->>H: onStart(context)
    H->>T: create or continue Span
    T->>B: delegate through bridge
    B-->>H: span context
    I->>I: execute business logic
    I->>R: stop Observation
    R->>H: onStop(context)
    H->>T: end Span
    T->>B: end/export pipeline
~~~

This is a conceptual diagram. Exact callback ordering also depends on the observation type, handler, and Micrometer version. A span may be created before business code runs and completed when the observation stops; exporters typically send data when the span finishes or via batching.

### 4.2. Scope and Parent–Child Relationships

When an observation opens a scope, its corresponding span can become the current span. An observation created inside that scope can create a **child span**, allowing the trace to show a larger operation composed of smaller steps.

Example:

~~~text
HTTP POST /orders
└── module-entry: ordering / placeOrder
    ├── module-entry: payment / authorize
    │   └── observation: payment.gateway.request
    └── observation: order.repository.save
~~~

This hierarchy only appears if each step has matching instrumentation. A normal Java method call does not automatically become a span simply because it executes beneath another span.

## 5. How Does Spring Boot Auto-Configure the Tracing Pipeline?

Spring Boot integrates Micrometer Observation and Micrometer Tracing. When the required dependencies are present, auto-configuration can create the tracer, propagator, and observation handlers matching the chosen bridge.

### 5.1. Dependencies for Brave + Zipkin

Gradle Kotlin DSL example for a Spring Boot 3.x application using Brave and Zipkin:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    // Bridge Micrometer Tracing to Brave.
    implementation("io.micrometer:micrometer-tracing-bridge-brave")

    // Reporter sending spans to Zipkin.
    runtimeOnly("io.zipkin.reporter2:zipkin-reporter-brave")
}
~~~

Dependency versions should be managed by Spring Boot's dependency management/BOM; do not pin arbitrary Micrometer or Zipkin versions if the BOM already provides compatible versions.

### 5.2. Dependencies for OpenTelemetry + OTLP

Another option:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    // Bridge Micrometer Tracing to OpenTelemetry.
    implementation("io.micrometer:micrometer-tracing-bridge-otel")

    // Exporter using the OTLP protocol.
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
~~~

This follows the Spring Boot 3.x/Micrometer Tracing model. In newer Spring Boot generations, starters and auto-configuration mechanisms may change; use dependency management and the tracing guide for your specific Boot line. **Do not add both bridges to the same configuration just as a fallback.**

### 5.3. Spring Modulith Insight Starter

When you want to add Spring Modulith's instrumentation, you can use:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
~~~

The Insight Starter provides Spring Modulith's Actuator and observability support. It does not imply that an exporter or backend has been selected. You still need a suitable bridge/tracer and exporter if you want to view module-entry observations as spans outside the application.

If you only need module-entry instrumentation, Spring Modulith 2.x also provides the `spring-modulith-observability-core` artifact; if Java sources need to import customization APIs such as `ModulithObservationConvention`, add `spring-modulith-observability-api` at compile scope.

### 5.4. Dependency Selection Diagram

~~~mermaid
flowchart TB
    A["Need Spring Modulith module-entry observations?"]
    A -->|"Yes"| M["spring-modulith-starter-insight<br/>or observability-core"]
    A -->|"No"| B["Spring Boot Observation instrumentation"]
    M --> C["Choose one Micrometer Tracing bridge"]
    B --> C
    C --> D{"Tracer backend"}
    D -->|"Brave"| E["micrometer-tracing-bridge-brave"]
    D -->|"OpenTelemetry"| F["micrometer-tracing-bridge-otel"]
    E --> G["Zipkin reporter / matching exporter"]
    F --> H["OTLP exporter"]
    G --> I["Tracing backend"]
    H --> I
~~~

## 6. Configuring Endpoints and Sampling

### 6.1. Sampling in a Development Environment

Example `application.yml`:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus,modulith"
  tracing:
    sampling:
      probability: 1.0
~~~

`management.tracing.sampling.probability` is the trace sampling ratio in the corresponding Spring Boot configuration. A value of `1.0` allows observing every request in a small hands-on exercise. In production, you must weigh traffic volume, cost, retention duration, and incident investigation requirements; do not default to 100% sampling for high-load systems.

Endpoint meanings:

- `/actuator/health`: health status reported by health contributors.
- `/actuator/metrics`: registered meters.
- `/actuator/prometheus`: available only when a Prometheus registry is present and exposed.
- `/actuator/modulith`: application module structure, not a trace endpoint.

### 6.2. Configuring Zipkin

If using the Zipkin reporter and Spring Boot provides the corresponding configuration, the endpoint is typically set via:

~~~yaml
management:
  zipkin:
    tracing:
      endpoint: http://localhost:9411/api/v2/spans
~~~

Property names and auto-configuration must be verified against your specific Spring Boot version. The Zipkin backend must be running and reachable from the application.

### 6.3. Configuring OTLP

With the OpenTelemetry exporter, endpoint configuration depends on the protocol and the Spring Boot/OTel exporter version. For OTLP/HTTP, collectors typically listen on a traces endpoint like `http://localhost:4318/v1/traces`; for OTLP/gRPC, the port and endpoint may differ.

Do not confuse the **collector endpoint** with the backend's query UI. For example, Tempo can ingest OTLP at a collector/gateway while users view traces through Grafana. You must configure the right span export endpoint, protocol, TLS, and authentication for your environment.

## 7. Example: Creating an Observation and Letting the Bridge Convert It to a Span

Spring Modulith can automatically create observations at module entry points. For a specific business step inside a module, the application can also create an observation manually via `ObservationRegistry`. When tracing handlers are registered, this observation can be converted into a span without calling Brave/OpenTelemetry APIs directly.

Example in the `payment` module:

~~~java
package com.example.shop.payment;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class PaymentCaptureService {

    private final ObservationRegistry registry;
    private final PaymentGateway gateway;

    public PaymentCaptureService(
            ObservationRegistry registry,
            PaymentGateway gateway) {
        this.registry = registry;
        this.gateway = gateway;
    }

    public void capture(String orderId, String channel) {
        Observation.createNotStarted("payment.capture", registry)
            .contextualName("capture payment")
            .lowCardinalityKeyValue("payment.channel", channel)
            .observe(() -> gateway.capture(orderId));
    }
}
~~~

`PaymentGateway` is an illustrative interface that must be defined in the application. `channel` should be normalized to a finite set of values, such as `web`, `mobile`, or `pos`. Do not use an order ID or customer ID as a low-cardinality metric tag.

Once the bridge/tracing handler is configured:

1. `Observation.createNotStarted(...)` creates an observation bound to the registry.
2. `observe(...)` starts the observation, opens a scope, runs the callback, and stops the observation.
3. The tracing handler receives the lifecycle callbacks and creates a span via `Tracer`.
4. The bridge translates Micrometer Tracing operations to Brave or OpenTelemetry.
5. The span is ended and forwarded to the exporter/backend according to the configured pipeline.

If only a metrics handler is present, the observation may create a timer/metric without creating a span. If a tracing handler is present without an exporter, the span may be created in-process but remain invisible on external backends.

### 7.1. Accessing the Current Tracer for Inspection

An application can inject `io.micrometer.tracing.Tracer`:

~~~java
package com.example.shop.payment;

import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import org.springframework.stereotype.Component;

@Component
class TraceContextInspector {

    private final Tracer tracer;

    TraceContextInspector(Tracer tracer) {
        this.tracer = tracer;
    }

    void logCurrentTrace() {
        Span current = tracer.currentSpan();
        if (current == null) {
            // No active span in this scope.
            return;
        }

        String traceId = current.context().traceId();
        String spanId = current.context().spanId();
        // Write to logs according to the application's data policy.
    }
}
~~~

`currentSpan()` may return `null` if no span is active. That does not necessarily prove tracing is unconfigured: code may be running outside an observation scope, or context may have been lost across a thread switch.

### 7.2. When Should You Call `Tracer` Directly?

Most business instrumentation should prefer the **Observation API** because it is backend-independent and can serve both metrics and traces simultaneously. Calling `Tracer` directly is useful in specific cases requiring manual span management or trace context manipulation. However, code that depends directly on `Tracer` is more tightly coupled to the tracing stack and must carefully manage scopes, errors, and start/end calls.

## 8. Propagator: Carrying Trace Context Across Boundaries

Creating spans inside a single process is only part of distributed tracing. When a request crosses an HTTP client, message broker, or executor thread, steps on the receiving side need the **sender's trace context** to stitch the trace together properly.

`Propagator` provides two conceptual operations:

- **Inject:** writes the current trace context into a carrier, such as HTTP headers or message headers.
- **Extract:** reads the context from the carrier on the receiving end and restores the context for the next span.

~~~mermaid
sequenceDiagram
    participant A as Service A
    participant P as Propagator
    participant H as HTTP / message headers
    participant B as Service B
    A->>P: inject current TraceContext
    P->>H: write traceparent / baggage if configured
    A->>B: send request/message
    B->>P: extract headers
    P->>B: create receiving context
    B->>B: create child span / continue trace
~~~

In systems supporting W3C Trace Context, the `traceparent` header carries trace ID, parent span ID, and flags; `tracestate` can carry vendor-specific details. Baggage is a separate mechanism for propagating allowed key/value pairs.

**Do not hand-roll custom headers if the library already provides a Propagator.** Use HTTP client/server or messaging instrumentation integrated with Micrometer Tracing to avoid spec violations, lost parent contexts, and compatibility errors.

### 8.1. Context Propagation Across Executor Threads

An application event may be handled asynchronously on another thread. `ThreadLocal` is not automatically copied from the publishing thread to the worker thread. With Spring Framework, you can use `ContextPropagatingTaskDecorator` on the actual executor:

~~~java
package com.example.shop;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncConfiguration {

    @Bean(name = "taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
~~~

The decorator captures context when the task is scheduled and restores it when the task executes. If there are multiple executors or a listener specifies `@Async("otherExecutor")`, you must attach the decorator to the **executor actually used**. Across a message broker to another process, a task decorator is not sufficient; header inject/extract is required.

`ContextPropagatingTaskDecorator` requires a Spring Framework version supporting this API and Micrometer Context Propagation (`io.micrometer:context-propagation`) on the classpath to capture/restore registered accessors. Spring Boot may manage the corresponding dependency in certain configurations; if you configure custom executors or minimal dependencies, inspect your dependency tree and version-specific docs.

## 9. Spring Modulith and Module-Entry Spans

When Spring Modulith observability is enabled, the framework creates observations at entry points of Spring components belonging to instrumented module APIs. These observations can be converted into spans by a tracing handler through the bridge.

A module-entry span can carry tags such as:

| Tag | Meaning |
| --- | --- |
| `module.identifier` | Technical identifier of the module. |
| `module.name` | Display name of the module. |
| `module.method` | Method at the module entry point. |
| `module.invocation-type` | Invocation type, such as `bean` or `event listener`. |

Trace example:

~~~text
Trace: POST /orders
└── HTTP server span
    └── module-entry: ordering / placeOrder
        └── module-entry: payment / authorize
            └── observation: payment.capture
~~~

Which spans appear depends on the execution path and instrumentation scope. A graph edge `ordering → payment` does not guarantee every request passes through `payment`; only a recorded trace of a specific call shows which instrumented points that execution traversed.

### 9.1. Event Metrics Do Not Replace Spans

Spring Modulith records domain event publications using meters such as:

- `module.events.published`: aggregate counter, tagged with module and event type.
- `module.events.published.$moduleIdentifier.$simpleEventTypeName`: dedicated counter for a single event type, with tags customizable via `ModulithEventMetricsCustomizer`.

Counters report how many instrumented event publications occurred. Module-entry spans report an observed execution region and its duration. An incremented counter does not prove a listener succeeded; a span does not replace mechanisms that ensure reliable event processing.

### 9.2. Relationship with the Event Publication Registry

Spring Modulith's Event Publication Registry tracks publications to transactional listeners and listener completion status according to the configured mechanism. It addresses **tracking and recovering event processing**. The tracing bridge addresses **turning observations into spans**. Context propagation addresses **linking context as execution crosses threads/processes**.

A retry after an application restart may be a fresh execution, not necessarily continuing the original HTTP request's trace ID. When you need to correlate business history, use a controlled correlation ID alongside the trace ID.

## 10. Verifying the Pipeline End-to-End

### 10.1. Creating a Reproducible Flow

In a development environment:

1. Start the application with Spring Modulith Insight Starter.
2. Choose one tracing bridge: Brave or OpenTelemetry.
3. Configure the exporter to point to Zipkin or an OTLP collector.
4. Set sampling high for a small hands-on exercise.
5. Send an order creation request that calls into the `payment` module API.
6. Look up the corresponding trace in the backend.
7. Confirm the presence of the HTTP span, module-entry span, and business observation if instrumented.

Illustrative API call:

~~~bash
curl -X POST http://localhost:8080/orders \
  -H "Content-Type: application/json" \
  -d '{"sku":"BOOK-1","quantity":1}'
~~~

Adjust the path and payload to match your actual controller. A successful request **does not prove** the exporter sent a trace; search for the trace in the backend or inspect exporter/collector logs.

### 10.2. Link-by-Link Verification Checklist

| Check | How to Verify |
| --- | --- |
| Observation created | Instrumentation ran; can be verified via a metric or custom handler in a test environment. |
| Tracing handler registered | Auto-configuration detected the tracing bridge and created the matching handler. |
| Micrometer Tracer present | `Tracer` bean can be injected; `currentSpan()` is non-null within an appropriate scope. |
| Correct bridge chosen | Classpath contains a single implementation matching Brave or OpenTelemetry. |
| Span ended | Observation stopped; tracing handler received the stop callback. |
| Exporter working | Collector receives data with no connection/authentication errors. |
| Backend displays trace | Search by service name, trace ID, or request timestamp. |
| Context propagated | HTTP/message headers or executor context properly injected/extracted. |

### 10.3. Cross-Checking with Actuator

~~~bash
# Application health
curl -s http://localhost:8080/actuator/health

# Module structure
curl -s http://localhost:8080/actuator/modulith

# Registered meters
curl -s http://localhost:8080/actuator/metrics

# Prometheus data if registry is present
curl -s http://localhost:8080/actuator/prometheus
~~~

There is no default `/actuator/traces` endpoint just because a bridge was added. Traces are queried on the configured backend. Actuator endpoints must be exposed and secured properly.

## 11. Common Pitfalls and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Metrics exist, but no traces | Only a metrics handler is present; missing bridge or tracing handler. | Check bridge dependency and auto-configuration. |
| `Tracer` injects fine, but backend is empty | Missing exporter/reporter, wrong endpoint, or collector not receiving. | Check exporter dependency, URL, protocol, TLS, and exporter logs. |
| Trace has only HTTP span | Module instrumentation disabled, or request did not cross an instrumented module API entry point. | Check Insight Starter/observability-core, module boundaries, and execution path. |
| Module graph exists, but no module spans | The graph is static structure; traces only record actual instrumented calls. | Send a request through the module API and check the tracing handler. |
| Child span becomes a separate trace | Parent context was not preserved or not properly extracted. | Check scopes, executor decorators, and HTTP/messaging propagation. |
| Async listener runs, but with different trace | Context was not passed to the executor thread, or this is a separate retry attempt. | Attach `ContextPropagatingTaskDecorator` to the actual executor; use correlation IDs for retries. |
| Traces appear inconsistently | Sampling drops a portion of requests, or exporter/backend has limits. | Inspect sampling settings and collection policies. |
| Trace missing finished spans | Exception or improper manual span lifecycle management. | Prefer Observation API; ensure scope/span always close in `finally`/try-with-resources. |
| Both bridges present simultaneously | Dependency tree includes both Brave and OpenTelemetry bridges. | Pick one implementation for the pipeline and exclude unused dependencies. |
| Span names/tags differ from expectations | Conventions or instrumentation changed across versions. | Check `ObservationConvention` and metadata schemas for your version. |
| Trace ID missing from logs | Logging correlation disabled or log pattern lacks MDC keys. | Check logging integration and pattern; do not assume traces do not exist. |

### Step-by-Step Diagnostic Order

When traces do not show up, inspect in order:

1. **Instrumentation:** was the observation actually created?
2. **Registry:** is the observation using the configured `ObservationRegistry`?
3. **Handler:** did the tracing observation handler receive the observation?
4. **Tracer/bridge:** were the Micrometer Tracer and bridge implementation created?
5. **Span lifecycle:** was the span started and stopped?
6. **Exporter:** was the span sent to the collector?
7. **Backend:** did the backend receive and store it?
8. **Propagation:** if the trace broke at a boundary, was context injected/extracted or passed across the executor?

Do not change sampling, bridge, exporter, and module instrumentation all at once before identifying which link is failing.

## 12. Production Deployment Principles

1. **Use unified dependency management:** let Spring Boot manage compatible versions of Micrometer, bridges, and exporters.
2. **Pick one tracing implementation:** Brave or OpenTelemetry according to your backend ecosystem; avoid registering two competing bridges.
3. **Keep instrumentation backend-agnostic:** prefer the Observation API in business code; avoid calling vendor APIs directly unless needed.
4. **Choose appropriate sampling:** 100% is only for small environments or controlled investigation windows.
5. **Protect sensitive data:** do not put payment info, emails, or personal data into span attributes/baggage unless permitted.
6. **Manage cardinality:** metric tags must have a small value set; unique IDs belong in controlled traces/logs.
7. **Propagate context deliberately:** configure executor, HTTP client/server, and messaging propagation at the right boundaries.
8. **Do not equate traces with reliability:** rely on the Event Publication Registry, transactions, and idempotency for reliable event handling.
9. **Cross-check with architecture:** use the module graph and `ApplicationModules.verify()` to validate dependencies rather than relying solely on traces for structural verification.
10. **Keep naming stable:** observation names and conventions should follow standards so dashboards do not break on refactoring.

## 13. Hands-On Exercises

### Exercise 1 — Observe the Same Observation with Metrics and Tracing

Create the `payment.capture` observation using `ObservationRegistry`. Run the application with only the metrics handler and record the data. Then add a tracing bridge and exporter, rerun, and compare: the observation can produce a timer first and add a span afterward. Explain why the instrumentation API does not need to change.

### Exercise 2 — Compare Brave and OpenTelemetry Bridges

Create two separate configurations in an experimental branch: one using `micrometer-tracing-bridge-brave`, one using `micrometer-tracing-bridge-otel`. Compare dependencies, exporters, collector connections, and displayed traces. Do not register both bridges simultaneously in the same configuration.

### Exercise 3 — Create a Trace Across Module Boundaries

Send an `ordering → payment` request and confirm the module-entry span has `module.identifier=payment`. Compare with `/actuator/modulith` to understand how the static graph and dynamic spans differ.

### Exercise 4 — Reproduce Context Loss

Have `notification` handle `OrderPlaced` via an executor. Temporarily remove the task decorator in dev and inspect the listener trace. Then configure `ContextPropagatingTaskDecorator` on the actual executor and compare trace IDs. Document sampling/exporter settings so results are reproducible.

### Exercise 5 — Verify the Exporter

Keep instrumentation and the bridge unchanged, and change the collector endpoint in a test environment. Observe the difference between spans created in-process and spans received by the backend. The goal is to isolate the specific role of the exporter.

### Self-Check Questions

**Question 1.** What does the bridge from Observation to tracer do?

**Answer:** The tracing observation handler uses the Micrometer Tracing API to convert the Observation lifecycle into spans; the bridge implementation connects the Micrometer Tracing API to Brave or OpenTelemetry.

**Question 2.** Does having `ObservationRegistry` mean you already have a trace backend?

**Answer:** No. You still need a tracing handler, tracer/bridge, exporter, and a backend receiving data.

**Question 3.** Why can an Observation produce a metric without producing a span?

**Answer:** The registry may have a metrics handler without a matching tracing handler/bridge; the two handler types are independent.

**Question 4.** What is the role of `Propagator`?

**Answer:** It injects trace context into a carrier on the sending side and extracts context on the receiving side to link spans across boundaries.

**Question 5.** Does Spring Modulith Insight Starter provide Zipkin or Tempo by itself?

**Answer:** No. The starter provides Spring Modulith's observability/Actuator capabilities; a tracing bridge, exporter, and backend are still required separately.

**Question 6.** When an async listener does not share the same trace ID as the original request, what should you check?

**Answer:** Context propagation on the executor, task decorator, listener instrumentation, sampling, and the possibility that it is a fresh retry execution.

## 14. References

- [Micrometer Tracing — Reference](https://docs.micrometer.io/tracing/reference/): Micrometer Tracing API, Brave/OpenTelemetry bridges, propagators, and exporters.
- [Micrometer Observation — Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): Observation, ObservationRegistry, conventions, and handlers.
- [Micrometer Tracing — Tracer API](https://docs.micrometer.io/tracing/reference/api.html): `Tracer`, `Span`, `TraceContext`, and scopes.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): bridge dependencies, sampling, propagation, and exporters.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): ObservationRegistry and handler integration.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight Starter, module-entry spans, and event metrics.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): injecting/extracting trace context across service boundaries.

**Key takeaway:** Observation describes an execution region; the tracing handler converts the observation lifecycle into spans via the Micrometer Tracing API; the bridge connects that API to Brave or OpenTelemetry; the exporter sends spans to the backend. Spring Modulith provides module-entry observations, and context propagation connects them across threads/processes. For tracing to work end-to-end, you must verify the entire chain: **instrumentation → registry/handler → tracer/bridge → exporter → backend**.
