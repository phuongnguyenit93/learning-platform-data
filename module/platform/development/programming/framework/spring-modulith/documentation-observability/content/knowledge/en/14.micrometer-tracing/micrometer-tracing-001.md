# The Role of Micrometer Tracing

## Learning Objectives

In the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, Spring Modulith is used to describe application module boundaries and observe how modules interact within a Spring Boot application. This lesson introduces the role of **Micrometer Tracing** in that picture: from a single execution inside the application to a trace that can be followed across multiple components or services.

After completing this lesson, you will be able to:

1. Explain what Micrometer Tracing is and why it serves as an **intermediate API layer** between the application and a tracer implementation such as OpenTelemetry or Brave.
2. Distinguish between **trace, span, trace ID, span ID, parent span, attributes, events, and baggage**.
3. Describe how Micrometer Observation integrates with Micrometer Tracing to create spans from instrumented operations.
4. Understand the roles of **Tracer, Propagator, sampler, exporter, and tracing backend** in the distributed trace lifecycle.
5. Configure tracing in Spring Boot with dependencies and properties appropriate for the version in use.
6. Explain how Spring Modulith creates module spans at application module boundaries and how these spans appear in a trace.
7. Maintain trace context across HTTP, executors, asynchronous listeners, and reactive pipelines.
8. Correlate logs with traces using MDC/correlation IDs, while using baggage in a controlled manner.
9. Read traces to investigate latency and errors without mistaking observability signals for proof of business correctness.

**Scope:** The content focuses on Micrometer Tracing within the Spring Boot and Spring Modulith ecosystem. Dependency names, starters, and configuration properties may change across major versions of Spring Boot/Micrometer; always check the documentation for your project's exact release before applying examples verbatim.

---

## 1. The Problem: Knowing Where a Request Went

Suppose an e-commerce application is organized into the following application modules:

- **orders:** receives orders and coordinates the order lifecycle;
- **inventory:** reserves and updates stock;
- **payments:** interacts with the payment gateway;
- **shipping:** prepares deliveries.

An order creation request might call an inventory API, persist the order state, publish an event, and trigger a listener in payments. If you only look at isolated logs, operations engineers have to piece together log lines from multiple classes and threads to answer:

- Which step took the most time?
- Which call caused the first error?
- Which module received the event?
- Did the request call out to an external service?
- Why did a listener start processing late after the initial request had already returned a response?

**Distributed tracing** solves this correlation problem by representing related operations as a **trace** composed of multiple **spans**. Each span describes a unit of work with its own start time, end time, and metadata. Parent–child relationships between spans show how one operation invoked or triggered another.

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["orders"]
    B --> C["inventory"]
    B --> D["Application event"]
    D --> E["payments listener"]
    E --> F["Payment provider"]
    A -.-> T["One trace"]
    B -.-> T
    C -.-> T
    D -.-> T
    E -.-> T
    F -.-> T
~~~

The diagram above is an **illustrative flow**. Whether steps actually appear in the same trace depends on the system's instrumentation, propagation, and sampling. A business arrow does not automatically correspond to a span; there must be a library or code creating an observation/span at that point.

## 2. What Is Micrometer Tracing?

**Micrometer Tracing** is a tracing facade/API in the Micrometer ecosystem. It provides a unified set of types and operations so applications can create, manage, and propagate trace information without coupling all their logic directly to a specific tracing library.

Common tracer implementations in this ecosystem include:

- **OpenTelemetry:** a broad tracing/telemetry ecosystem, typically exporting data via OTLP to a collector or OTLP-compatible backend.
- **OpenZipkin Brave:** a tracer implementation from the Zipkin ecosystem, typically used with a Zipkin reporter/backend.

An application can use Micrometer Tracing APIs such as `Tracer`, `Span`, and `Propagator`. A **bridge** connects that API to a specific implementation, while an exporter/reporter sends completed spans to the receiving system.

### 2.1. Micrometer Tracing Is Not a Backend

Distinguish between the components:

| Component | Responsibility | Examples |
| --- | --- | --- |
| **Micrometer Tracing API** | Intermediate API for creating and managing traces/spans. | `Tracer`, `Span`, `Propagator`. |
| **Tracer implementation** | Executes span creation, context management, and sampling. | OpenTelemetry SDK, Brave. |
| **Bridge** | Connects the Micrometer API to a tracer implementation. | `micrometer-tracing-bridge-otel`, `micrometer-tracing-bridge-brave` in their respective configurations. |
| **Exporter/reporter** | Sends completed spans out of the application. | OTLP exporter, Zipkin reporter. |
| **Collector/backend** | Receives, stores, queries, and serves traces. | OpenTelemetry Collector, Zipkin, Jaeger, or compatible observability platforms. |
| **Query UI** | Enables searching traces, viewing timelines, and filtering spans. | Zipkin UI, Jaeger UI, Grafana Tempo via Grafana. |

Simply adding an API or bridge **does not mean** you already have a backend receiving and displaying traces. If an exporter is not configured, data may only exist in-process or not be sent anywhere.

### 2.2. Why Use a Facade?

A business library or module should not force the entire codebase to depend on a specific tracing vendor unless vendor-specific features are needed. Micrometer Tracing provides a relatively consistent API layer to:

- write instrumentation with minimal backend coupling;
- swap tracer implementations based on infrastructure choices;
- integrate with Micrometer Observation and Spring Boot;
- share common concepts of spans, context, propagation, and baggage;
- combine tracing data with metrics/logs in a consistent way.

A facade does not make every backend identical. Certain advanced features, sampling configurations, baggage handling, or exporters still depend on the implementation and version.

## 3. Trace and Span: Two Foundational Concepts

### 3.1. What Is a Trace?

A **trace** is a collection of spans associated with the same tracked operation, typically representing a request or workflow spanning multiple components/services.

A trace has:

- **trace ID:** the identifier of the trace, used to correlate spans belonging to the trace;
- one or more spans;
- parent–child or link relationships between spans;
- timestamps and metadata for each span.

A trace does not necessarily correspond to the entire business lifecycle. For example, an order may exist for several days, whereas each HTTP request or event execution may create a separate trace. To link traces belonging to the same order, include a business ID in logs/traces under an appropriate policy—do not use the trace ID as an order ID.

### 3.2. What Is a Span?

A **span** represents a unit of work with a defined time range. A span typically has:

- **span ID:** the unique identifier of the span;
- **trace ID:** the trace to which the span belongs;
- **parent span ID** or an appropriate parent relationship;
- a name describing the operation;
- start and end timestamps, from which duration is calculated;
- attributes/tags;
- events or annotations;
- result status and error details when recorded.

Example of an order processing trace:

~~~text
Trace: 4bf92f3577b34da6a3ce929d0e0e4736

Span A  HTTP POST /orders             0 ms ───────────── 180 ms
  Span B  orders.placeOrder            8 ms ─────── 145 ms
    Span C  inventory.reserve         22 ms ─── 51 ms
    Span D  payments.prepare           72 ms ───────── 132 ms
      Span E  POST payment-provider    85 ms ─── 119 ms
~~~

The timestamps and span names are illustrative only. In a real trace, spans can overlap if steps run in parallel or asynchronously.

### 3.3. How Do Trace ID and Span ID Differ?

| Identifier | Scope | Role |
| --- | --- | --- |
| **trace ID** | One trace | Find all spans belonging to the same trace. |
| **span ID** | One span | Identify a specific operation within a trace. |
| **parent span ID** | Relationship between spans | Show which span context created the span. |
| **orderId** | Business entity | Correlate data for the same order across multiple traces and over time. |
| **eventId** | One business event | Identify an event when deduplication or reconciliation is needed. |

A trace typically has many span IDs sharing one trace ID. An order ID can appear across many different traces because a customer may view an order, pay, cancel, or request a refund across multiple independent requests.

**Do not use a trace ID as a business key or idempotency key.** A trace ID is for observability; business keys must be managed by the domain and persistence layers.

## 4. Parent–Child Relationships and Distributed Structure

When a span is the current span in context, a new span created within that context typically becomes a child span. For example:

- an HTTP server span is the parent span of the request-handling logic;
- a module entry span is a child span when code enters a module API;
- an HTTP client span is a child span when the application calls another service;
- a receiver span at the receiving service continues the trace if the context from the request is properly extracted.

~~~mermaid
flowchart TD
    A["Trace ID: T\nHTTP server span"] --> B["orders span"]
    B --> C["inventory module span"]
    B --> D["HTTP client span"]
    D --> E["Remote service server span"]
    B --> F["event processing span"]
~~~

In practice, an asynchronous event may be represented via a parent span or a span link depending on the messaging/tracing mechanism and instrumentation. You should not assume every asynchronous operation must be a direct child of the HTTP span that published the event.

### 4.1. Trace Context Is More Than Just a Trace ID

To connect spans across process boundaries, the system must propagate the **trace context**. The context typically contains the trace ID, span ID, and flags related to sampling/trace state. A propagator encodes the context into appropriate headers or a carrier, and the receiving side extracts it to continue the trace.

For example, with the W3C Trace Context standard, an HTTP request can carry the `traceparent` header and, depending on the case, `tracestate`. Other systems may use the B3 format. The exact format depends on the tracer implementation and propagation configuration.

## 5. Role of Micrometer Observation in Span Creation

Micrometer has two related but distinct APIs:

- **Micrometer Observation:** models an operation to be observed and manages context, conventions, predicates, filters, and handlers.
- **Micrometer Tracing:** provides a dedicated tracing API to manage spans, tracers, propagation, and baggage.

Observation is the common integration point so that a single instrumentation can produce both metrics and tracing. When an appropriate tracing handler is present, an observation can be turned into a span.

In Spring Boot, observation handlers are auto-configured based on dependencies. The tracing infrastructure integrates with the Observation Registry to create spans from completed observations. As a result, code can be instrumented once at the Observation layer instead of writing separate logic for each backend.

~~~mermaid
flowchart TD
    A["Code / Spring Boot / Spring Modulith"] --> B["Micrometer Observation"]
    B --> C["Observation.Context"]
    C --> D["ObservationHandler"]
    D --> E["Meter handler"]
    D --> F["Tracing handler"]
    E --> G["MeterRegistry"]
    F --> H["Micrometer Tracing"]
    H --> I["Brave or OpenTelemetry"]
    I --> J["Exporter / Reporter"]
    J --> K["Collector / Trace backend"]
~~~

This diagram outlines the role of each layer. Actual configurations may include composite handlers, multiple registries, or multiple export pipelines.

### 5.1. Low-Cardinality and High-Cardinality Values

Observation allows adding key-values at two levels:

- **Low-cardinality:** values from a finite, controlled set; these can usually become both metric tags and span attributes.
- **High-cardinality:** values that can vary per request/entity; under standard handlers these are typically used only as span attributes.

Example:

~~~java
Observation.createNotStarted("shop.checkout", registry)
    .lowCardinalityKeyValue("shop.channel", "WEB")
    .highCardinalityKeyValue("order.id", orderId.toString())
    .observe(this::processCheckout);
~~~

In this example, `shop.channel` has a finite set of values; `order.id` typically has a distinct value per order. Do not turn order IDs, customer IDs, emails, or tokens into metric tags. High-cardinality does not mean automatically safe for security; the trace backend still stores the data and requires appropriate access controls and retention policies.

## 6. What Do Tracer, Span, and Propagator Do?

Micrometer Tracing provides several key APIs:

| API | Responsibility |
| --- | --- |
| **Tracer** | Create spans, access the current span, place a span in scope, and access baggage. |
| **Span** | Represent a tracing operation; set name, tags, events, errors, and end it. |
| **Propagator** | Inject trace context into an outbound carrier and extract context from an inbound carrier. |
| **Baggage** | Carry configured contextual values along with the trace. |
| **CurrentTraceContext** | Manage the active trace context within the implementation's execution context. |
| **SpanInScope** | Make a span current within a scope and restore the previous context when the scope is closed. |

### 6.1. Creating a Span Manually

Spring Boot and libraries usually create spans automatically for HTTP, messaging, or instrumented observations. Create spans manually only when an important piece of code lacks suitable instrumentation or requires a custom measurement boundary.

~~~java
package com.example.shop.tax;

import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import org.springframework.stereotype.Service;

@Service
public class TaxCalculator {

    private final Tracer tracer;

    public TaxCalculator(Tracer tracer) {
        this.tracer = tracer;
    }

    public long calculate(long amountInMinorUnit) {
        Span span = tracer.nextSpan()
            .name("calculate-tax")
            .start();

        try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
            span.tag("tax.currency", "VND");

            long tax = Math.round(amountInMinorUnit * 0.1);

            span.event("tax-calculated");
            return tax;
        } catch (RuntimeException exception) {
            span.error(exception);
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

This is an illustrative example of the Micrometer Tracing API. `tax.currency` is a tag with bounded values; you should not attach entire inputs or personal data to a span. In production code, tax calculation must follow your project's business policies and exact monetary data types.

Notable operations:

- `tracer.nextSpan()` creates a span under the current context if one exists.
- `name(...)` assigns a descriptive name to the operation.
- `start()` starts the span.
- `tracer.withSpan(span)` puts the span into the current scope; the scope must be closed.
- `span.tag(...)` adds an attribute for investigation.
- `span.event(...)` records a timestamped milestone event within the span.
- `span.error(exception)` records an error via the API.
- `span.end()` finishes the span so the implementation can process and export it.

Never forget to end the span in `finally`. Otherwise, the span may not be completed and reported properly.

### 6.2. Do Not Create a Span for Every Method

Creating manual spans for every method usually makes traces overly granular, increases overhead, and hurts readability. Create spans at meaningful boundaries:

- an outbound call to an external system;
- a major business processing step;
- an expensive computation;
- an async step that needs separate investigation;
- a module boundary not yet instrumented by the framework.

If Spring Modulith already creates a module entry span for an API, adding a manual span directly inside that same method may cause duplication. Only add one when the new span provides distinct information.

## 7. Micrometer Tracing and Spring Boot

Spring Boot integrates Micrometer Observation and Micrometer Tracing through Actuator and auto-configuration. When the appropriate tracing dependencies are present, Boot configures the tracer implementation, handlers, and exporter according to the chosen combination.

### 7.1. Supported Tracer Implementations

Current Spring Boot documentation describes the common setups:

- **OpenTelemetry with OTLP:** sends spans using the OpenTelemetry Protocol to an OTLP-compatible collector/backend.
- **OpenZipkin Brave with Zipkin:** uses Brave and a Zipkin reporter to export traces to Zipkin.

Depending on the Spring Boot version, starter and dependency names may differ. For instance, some newer Boot lines provide a higher-level integrated starter, whereas earlier lines declare the bridge and exporter directly. Always use the **compatible Spring Boot dependency management/BOM** rather than mixing arbitrary versions manually.

### 7.2. Illustrative OpenTelemetry Dependencies

For newer Spring Boot versions that provide an OpenTelemetry starter, the setup can be as concise as:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    // This starter is supported in Spring Boot lines that provide it.
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
~~~

For some earlier Spring Boot lines, dependencies are commonly declared via the bridge and exporter:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
~~~

These two snippets are **two version-dependent alternatives**—do not blindly declare both at the same time. Spring Boot manages compatible component versions when using the project's BOM/plugin properly. Check the reference guide for your exact version before choosing.

### 7.3. Illustrative Sampling and OTLP Configuration

Example sampling configuration for a development environment:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: "http://localhost:4318/v1/traces"
~~~

The exact OTLP exporter configuration depends on the Spring Boot release, HTTP/gRPC protocol, and collector endpoint. In a development environment, 1.0 sampling lets you observe every trace for instrumented requests; **do not default to 100% sampling in production** without evaluating load and cost.

Current Spring Boot documentation notes a default sampling rate of 10% to avoid overloading the trace backend. This value can be adjusted via `management.tracing.sampling.probability`. Some OpenTelemetry samplers also support parent-based behavior; choosing a sampler should be based on topology and collection requirements.

### 7.4. A Running Backend Is Required

To view traces, the system needs a backend or collector actively receiving data. The general pipeline is:

1. The application creates an observation/span.
2. The tracing handler connects Observation to Micrometer Tracing.
3. The tracer implementation completes the span.
4. The exporter/reporter sends the span to the collector/backend.
5. The backend stores and indexes the trace.
6. Operators query by trace ID, service, operation, time, or attributes.

If the backend is not running or the endpoint is wrong, the application may still start up without showing any data in the UI. Check exporter logs, network connectivity, authentication, sampling, and endpoint configuration before concluding that instrumentation is broken.

## 8. Role of Micrometer Tracing in Spring Modulith

Spring Modulith focuses on **application module boundaries**. When observability support is enabled, Spring components belonging to an application module's API can be instrumented via an aspect to record module entry/exit and create Micrometer spans.

For example, suppose an application has:

- `orders` exposing `OrderManagement`;
- `inventory` exposing `InventoryOperations`;
- `payments` exposing `PaymentOperations`.

When `orders` calls `InventoryOperations.reserve(...)`, Spring Modulith can create a module entry span for the call into `inventory`. When another module calls the `payments` API, the trace can show an additional corresponding module span.

The module entry span tags documented by Spring Modulith include:

| Tag | Meaning |
| --- | --- |
| `module.identifier` | Technical identifier of the application module. |
| `module.name` | Module name. |
| `module.invocation-type` | Entry point type, such as `bean` or `event listener`. |
| `module.method` | Method executed at the instrumented point. |

These attributes make it easier to read traces by module structure rather than only by class names or HTTP URLs.

### 8.1. Module Graph and Tracing Answer Different Questions

| Module graph / Actuator | Micrometer Tracing |
| --- | --- |
| Describes modules and dependency relationships discovered from the application. | Describes runtime operations that were instrumented and collected. |
| Can display modules not invoked during a particular request. | Produces spans only when the handler actually runs and is sampled/recorded. |
| Supports reviewing structure and boundaries. | Supports investigating the path, duration, and errors of a single execution. |
| Does not show execution time of a specific call. | Does not by itself prove all static dependencies or workflow correctness. |

The Spring Modulith Insight starter enables Actuator and observability support. However, **the Insight starter does not automatically provide every exporter/backend**; the application still needs the tracing dependencies and configuration matching the chosen monitoring tools.

### 8.2. Example Cross-Module Flow

~~~mermaid
sequenceDiagram
    participant Web as HTTP
    participant O as orders
    participant I as inventory
    participant E as Application event
    participant P as payments
    participant T as Trace backend

    Web->>O: POST /orders
    Note over Web,O: HTTP server span
    O->>I: InventoryOperations.reserve()
    Note over O,I: Module entry span
    I-->>O: Reservation result
    O->>E: publish OrderSubmitted
    E->>P: PaymentPreparationListener
    Note over E,P: Listener/module observation if instrumented
    P-->>E: Listener result
    O-->>Web: Response
    T-->>T: Receives exported spans
~~~

The diagram only illustrates business and observability relationships. Event listeners may execute synchronously or asynchronously; in the async case, the trace may continue via propagated context or appear with a span link depending on the instrumentation mechanism.

## 9. Propagation: Connecting Traces Across Services

Creating spans within a single process is not enough for distributed tracing to work. When an application calls another service over HTTP, the sender must **inject** the trace context into the request; the receiver must **extract** the context to create spans that continue the trace.

Workflow:

~~~mermaid
sequenceDiagram
    participant A as Service A
    participant PropA as Propagator A
    participant Net as HTTP headers
    participant PropB as Propagator B
    participant B as Service B

    A->>PropA: Inject current trace context
    PropA->>Net: traceparent / configured headers
    Net->>PropB: Request headers
    PropB->>B: Extract parent context
    B->>B: Create server/child span
~~~

The specific headers depend on the configured propagation format, such as W3C Trace Context or B3. Both sides must have compatible configurations; if the sender uses one format that the receiver does not extract, the trace may split into two unrelated traces.

### 9.1. Using Spring Boot Auto-Configured HTTP Client Builders

In Spring Boot, you should use auto-configured builders so trace propagation works out of the box:

~~~java
package com.example.shop.shipping;

import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class ShippingClient {

    private final RestClient client;

    public ShippingClient(RestClient.Builder builder) {
        this.client = builder
            .baseUrl("http://shipping-service")
            .build();
    }

    public String createShipment(String orderReference) {
        return client.post()
            .uri("/shipments")
            .body(orderReference)
            .retrieve()
            .body(String.class);
    }
}
~~~

Using the auto-configured `RestClient.Builder` allows Spring Boot to attach observation and propagation according to the current configuration. If you instantiate a client manually using a builder not managed by Boot, automatic trace propagation may not work.

Similarly, when using `WebClient`, use the builder configured by Spring Boot. Check your exact framework version because APIs and observation interceptor registration details can change.

### 9.2. Propagation Does Not Guarantee Processing

Propagation transfers trace metadata, not database transactions or exactly-once message delivery guarantees. A request with a valid trace context can still:

- fail at the target service;
- time out even though the target service already processed it;
- be retried and execute multiple times;
- lose data when storage fails;
- be dropped by sampling and not appear in the backend.

You must combine it with retry policies, idempotency, event persistence, and dedicated business testing.

## 10. Context Propagation Across Threads and Reactive Pipelines

Many Spring Boot applications do not run solely on a single thread:

- `@Async` offloads work to an executor;
- schedulers run periodic tasks;
- event listeners run asynchronously;
- Project Reactor switches execution across schedulers;
- message consumers run on threads managed by a broker/container.

Micrometer Tracing needs the proper context to know which span is current in subsequent code. Context can be managed via ThreadLocal or Reactor Context, but **ThreadLocal does not automatically follow every thread switch**.

### 10.1. Spring Boot Propagation Support

Current Spring Boot documentation describes:

- For Reactor, the `spring.reactor.context-propagation` property can be set to `auto` to enable automatic propagation through supported mechanisms.
- For `@Async` using an auto-configured `AsyncTaskExecutor`, there is the `spring.task.execution.propagate-context` property.
- If you configure a custom executor, you may need `ContextPropagatingTaskDecorator`.

Configuration example:

~~~yaml
spring:
  reactor:
    context-propagation: auto
  task:
    execution:
      propagate-context: true
~~~

Check the property names and supported behavior against your exact Spring Boot release. For a custom executor, an example decorator bean is:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class TaskContextConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
~~~

The decorator bean must be attached to the actual executor according to your application's configuration style. Simply declaring the bean does not guarantee every custom executor automatically uses it.

### 10.2. Span Scopes Must Be Closed on the Same Thread

When using the API directly, open and close the scope on the same thread. Example:

~~~java
Span span = tracer.nextSpan().name("reconcile-stock").start();

try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
    reconcile();
} finally {
    span.end();
}
~~~

Do not leave a ThreadLocal scope open and pass the scope object to another thread to close. For async work, use supported continuation/context propagation mechanisms to make the appropriate span current on the executing thread.

### 10.3. Verifying Propagation in Practice

A test can verify:

1. Send a request to service A.
2. A calls service B using an auto-configured client builder.
3. B creates a server span.
4. Compare the trace IDs of the spans.
5. Inspect the parent relationship or span link according to the propagation mechanism.
6. Exercise an async branch and verify the context is restored properly.
7. Verify that after the scope ends, the thread does not retain stale context from the previous request.

Without propagation, traces can break or thread-pool logs can attach the wrong correlation context. This is why both happy paths and error/timeout scenarios must be tested.

## 11. Baggage: Carrying Metadata Alongside a Trace

**Baggage** consists of configured contextual values that travel with a trace across process boundaries. Examples:

- `tenant-tier` to distinguish service tiers allowed for use;
- `locale` for investigating language-specific issues;
- `workflow-kind` to classify processing flows.

Baggage is not a business database, not a metric label, and should not carry arbitrary sensitive data. Because it can be transmitted over HTTP headers or other carriers, fields should be whitelisted with length and value limits.

### 11.1. How Does Baggage Differ from Span Tags?

| Concept | Role |
| --- | --- |
| **Span tag/attribute** | Metadata attached to a single span for querying that span. |
| **Baggage** | Metadata attached to the trace context that can propagate downstream if propagation is configured to allow it. |
| **Metric tag** | A dimension classifying a meter/time series; must remain low-cardinality. |
| **Business ID** | A business identifier managed by the application, not something to broadcast broadly as baggage. |

Baggage propagation and copying baggage into span tags are two separate configurations. A field allowed over the network does not necessarily appear automatically as a span attribute.

### 11.2. Configuring Baggage in Spring Boot

Spring Boot provides properties to specify remote baggage fields, fields added to MDC for correlation, and fields attached as span tags. Illustrative example:

~~~yaml
management:
  tracing:
    baggage:
      remote-fields:
        - workflow-kind
      correlation:
        fields:
          - workflow-kind
      tag-fields:
        - workflow-kind
~~~

This configuration should only be used for whitelisted fields with bounded values. Check the documentation for your exact Boot release to confirm the property structure and support in your tracer implementation.

### 11.3. Do Not Propagate Sensitive Data

Avoid putting the following in baggage:

- access tokens, session cookies, or credentials;
- emails, phone numbers, or addresses;
- payment details;
- full business payloads;
- personal information unnecessary for investigation.

Headers can pass through multiple services, proxies, and intermediate logs. Baggage should be small, stable, and governed by your organization's security policies.

## 12. Log Correlation: Connecting Logs with Traces

Traces show relationships between operations; logs provide event details and message content. When trace ID and span ID are present in MDC, logs can be searched for the same trace.

Spring Boot with Micrometer Tracing typically populates `traceId` and `spanId` into MDC for correlation. A log line might look like:

~~~text
[4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7] INFO  OrderService - Order submitted
~~~

This is an illustrative format. The actual format depends on your logging framework, pattern, and configured MDC keys.

### 12.1. Why Is Log Correlation Useful?

Suppose a trace shows that the `payments.prepare` span took 2.4 seconds. An operator can open logs for the same trace ID to find:

- payment provider timeouts;
- retry attempts;
- response codes;
- validation messages;
- fallback states.

You do not need to put every log message into a span. Spans should hold metadata needed for locating and aggregating operations; logs retain details in line with security and retention policies.

### 12.2. Correlation IDs Do Not Replace Traces

An application may have its own generated request ID or correlation ID. A trace ID is specifically for distributed tracing correlation. Both IDs can coexist:

| ID | Purpose |
| --- | --- |
| `traceId` | Links spans within a distributed trace. |
| `spanId` | Identifies a specific span. |
| `requestId` | Identifies a request according to application/gateway conventions. |
| `orderId` | Links business activities for an order. |

Do not overwrite the trace ID with an order ID. If you need to find all traces related to an order, record the order ID in logs or span attributes under appropriate cardinality and data-governance policies.

## 13. Sampling: Why Doesn't Every Trace Appear?

In high-traffic environments, sending every span of every request can consume substantial CPU, network bandwidth, storage, and query cost. **Sampling** decides which traces are kept and exported.

Current Spring Boot defaults to sampling 10% of requests in standard tracing configurations to avoid overloading the backend. The `management.tracing.sampling.probability` property controls sampling probability; `1.0` corresponds to 100% under a matching sampler configuration.

### 13.1. Head-Based Sampling

Head-based sampling makes the decision early at the start of a trace. If a trace is not selected, downstream spans are typically not exported under that trace context. This saves resources but can miss a request whose error only happens near the end.

Example:

| Probability | General Meaning |
| --- | --- |
| `0.0` | Selects no traces under ratio sampling. |
| `0.1` | Selects roughly 10% of traces probabilistically. |
| `0.5` | Selects roughly 50% of traces. |
| `1.0` | Selects all traces under ratio configuration. |

The actual observed rate in a small window may fluctuate around the configured probability.

### 13.2. Parent-Based Sampling

In distributed systems, a sampler can base its decision on the parent context's sampled flag so downstream services stay consistent with the selected trace. Spring Boot/OpenTelemetry offer parent-based sampler options depending on the version and implementation.

You should not simply raise the sampling probability on one service while other services have incompatible policies without understanding how parent context is handled.

### 13.3. When Should You Use 100% Sampling?

- local development to inspect full traces;
- integration tests needing to verify every span in a scenario;
- low-traffic test environments;
- short-term, controlled investigations.

Production generally requires evaluating traffic volume, trace length, backend cost, sensitive data, and intentional sampling capabilities. 100% sampling is not a safe default for high-load systems.

### 13.4. Missing Traces Do Not Prove Code Did Not Run

A trace may be absent because:

- the request was not sampled;
- the code path was not instrumented;
- the exporter failed to send;
- the backend rejected or filtered the data;
- context propagation broke;
- the span was never ended;
- the trace expired past retention or did not match the query.

When investigating, check sampling and the exporter before modifying business logic under the assumption that "no trace means no execution."

## 14. Exporters and Backends: Getting Spans Out of the Application

A trace is only useful when the data can be queried. Micrometer Tracing requires a suitable implementation and exporter/reporter.

### 14.1. OTLP Pipeline

~~~mermaid
flowchart LR
    A["Spring Boot app"] --> B["Micrometer Observation"]
    B --> C["Micrometer Tracing"]
    C --> D["OpenTelemetry bridge/SDK"]
    D --> E["OTLP exporter"]
    E --> F["OpenTelemetry Collector"]
    F --> G["Jaeger / Tempo / backend"]
    G --> H["Trace UI / queries"]
~~~

OTLP is OpenTelemetry's telemetry export protocol. A collector can receive OTLP, process, filter, enrich metadata, and forward to a backend.

### 14.2. Zipkin Pipeline

~~~mermaid
flowchart LR
    A["Spring Boot app"] --> B["Micrometer Observation"]
    B --> C["Micrometer Tracing"]
    C --> D["Brave bridge"]
    D --> E["Zipkin reporter"]
    E --> F["Zipkin backend"]
    F --> G["Zipkin UI"]
~~~

These two diagrams illustrate two common choices. An application typically selects one tracer implementation and matching exporter rather than putting multiple competing bridges on the classpath unintentionally.

### 14.3. Checking the Exporter

When traces do not appear in the backend, check:

1. Is the tracer implementation auto-configured?
2. Is the bridge on the runtime classpath?
3. Is the exporter/reporter configured properly?
4. Is the collector/backend endpoint reachable?
5. Are there TLS, DNS, authentication, or network policy errors?
6. Is sampling dropping the trace?
7. Did the backend receive it, or is the query using the wrong service/time range?
8. Does the batch processor flush properly on graceful shutdown?

Successful application startup **does not prove** the exporter is sending spans successfully. Check exporter logs, pipeline metrics, or data at the collector.

## 15. Micrometer Tracing in Spring Modulith: End-to-End Example

Suppose an application has modules `orders`, `inventory`, and `payments`.

- An HTTP request calls `OrderService`.
- `OrderService` calls the public API `InventoryFacade`.
- After creating the order, the application publishes `OrderPlaced`.
- A listener in `payments` receives the event and prepares payment.

Spring Modulith observability support can instrument Spring components belonging to an **application module's API**, creating module entry spans when they are invoked. Those spans become part of the trace through Micrometer Observation/Tracing when tracing is configured.

### 15.1. Configuring Spring Modulith Insight

If you want both the module Actuator and observability support, you can use the starter:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

If you only need module observability:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'
}
~~~

These examples assume a compatible Spring Modulith BOM is configured. The Insight starter bundles Modulith's Actuator and observability support; **you still need to configure a tracing implementation/bridge/exporter** to send spans to a backend such as OTLP or Zipkin.

### 15.2. Module API Code

~~~java
package com.example.shop.inventory;

import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class InventoryFacade {

    public void reserve(UUID orderId) {
        // Check inventory and record reservation according to application logic.
    }
}
~~~

Another module calls this API bean via Spring dependency injection:

~~~java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryFacade;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final InventoryFacade inventory;

    public OrderService(InventoryFacade inventory) {
        this.inventory = inventory;
    }

    public void place(UUID orderId) {
        inventory.reserve(orderId);
    }
}
~~~

When the `InventoryFacade` entry point is recognized by Spring Modulith and instrumentation is active, the trace can include a module entry span with metadata such as `module.identifier=inventory`, `module.name`, `module.invocation-type=bean`, and `module.method`.

### 15.3. Application Event Listener

~~~java
package com.example.shop.payments;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentPreparationListener {

    @EventListener
    public void on(OrderPlaced event) {
        // Prepare payment processing according to application policy.
    }
}
~~~

When the listener is invoked and instrumentation recognizes the entry point, the module entry span can carry invocation type `event listener`. If the listener runs asynchronously, inspect context propagation and the actual trace relationships.

### 15.4. What Does the Trace Tell Us?

A trace can help answer:

- How long did the call into inventory take?
- When did the payments listener start and how long did it run?
- In which module did the error occur?
- Is there an HTTP client span to the payment provider?
- Did trace context continue across the HTTP call or executor?

A trace does not by itself prove:

- inventory was committed properly;
- payment was captured exactly once;
- the listener was not retried;
- the order is eligible for shipping;
- all uninstrumented code paths are error-free.

To verify correctness, you need module tests, invariants, transactions, idempotency, event publication tracking, and data reconciliation.

## 16. Distinguishing Tracing from Metrics and Logging

These three signal types play complementary roles:

| Signal | Primary Question | Examples |
| --- | --- | --- |
| **Metrics** | What trends is the system showing across a large set of operations? | Error rate, requests/second, p95 latency, event publication counts. |
| **Tracing** | Where did a specific request or workflow go? | HTTP spans, module entry, database, external calls. |
| **Logging** | What detailed messages or events occurred? | Payment provider timeout, validation failed, retry attempt. |

Example:

- A metrics dashboard shows `payments` p95 latency increasing.
- A trace helps find a slow request and pinpoint that the HTTP span to the payment provider took the longest.
- Log correlation by trace ID shows the provider returned a timeout error and the application retried.

You should not use traces instead of metrics for all aggregate statistics because trace sampling can omit data. Nor should you use metrics instead of logs to find detailed error messages for a specific order.

## 17. Limitations and Risks of Using Micrometer Tracing

### 17.1. Not Every Code Path Automatically Gets a Span

Automatic instrumentation applies only to supported libraries and entry points. Internal methods, private methods, unproxied calls, or uninstrumented libraries may not emit spans. When needed, add manual observations/spans at meaningful boundaries.

### 17.2. Traces Are Not Complete Proof of Business State

A span with status OK only indicates the span finished as recorded. An outer transaction might roll back, a consumer might retry, or a subsequent step might fail. Always verify committed state and business invariants.

### 17.3. Sampling Causes Missing Data

A missing trace may mean the sampler did not select it. Do not treat trace counts in the backend as exact request counts when sampling is below 100%.

### 17.4. Context Propagation Can Break

If context is not propagated across executors, Reactor, or message brokers, downstream work may start a new trace or lack the expected parent. Test each specific integration rather than assuming every thread shares ThreadLocal.

### 17.5. Baggage Can Spread Further Than Expected

Baggage propagates across multiple services as configured. If it contains sensitive data or overly large values, it can leak through headers, logs, or backends. Whitelist only necessary fields.

### 17.6. Span Attributes Can Cause Cardinality and Cost Issues

Tracing backends can store many attributes, but that does not mean you should attach full request payloads or arbitrary business IDs. Keep attributes useful for investigation and bound their size and retention.

### 17.7. Clocks and Batch Export Affect Interpretation

Different services may have clock skew. Span timelines are useful for analysis, not a replacement for authoritative timestamps/transaction records. Batch exporters may send data after a span finishes, so traces may appear in the UI after a delay.

## 18. Procedure for Investigating a Broken Trace

**Symptom:** A request to `orders` has a trace ID, but the call to `inventory` or the `payments` listener does not appear in the same trace.

Follow this sequence:

1. **Confirm sampling:** was the initial trace selected? Does the parent context carry the appropriate sampled flag?
2. **Confirm instrumentation:** is the module API within Spring Modulith's instrumentation scope? Is the core/starter runtime dependency present?
3. **Confirm the HTTP client:** are you using a Spring Boot auto-configured builder or a manually created client?
4. **Confirm propagation format:** do the sender inject and receiver extract compatible formats?
5. **Check thread boundaries:** are there `@Async`, executors, schedulers, or Reactor pipelines? Is context propagated?
6. **Check event listeners:** does the listener run synchronously, after commit, or async? Was it actually invoked?
7. **Check exporter/backend:** was the span created but not exported? Are there collector errors or filters?
8. **Cross-check business IDs:** use orderId/eventId in appropriate business data/logs to determine whether two steps belong to the same workflow even if the trace context broke.

~~~mermaid
flowchart TD
    A["Downstream span missing from trace"] --> B{"Was parent trace sampled?"}
    B -->|"No"| C["Check sampling policy"]
    B -->|"Yes"| D{"Is handler instrumented?"}
    D -->|"No"| E["Enable instrumentation or add observation"]
    D -->|"Yes"| F{"Across HTTP or message boundary?"}
    F -->|"HTTP"| G["Check auto-configured client,\nheader inject/extract"]
    F -->|"Thread/async/reactive"| H["Check context propagation"]
    F -->|"No"| I["Check proxy, module API,\nlistener invocation"]
    G --> J["Check exporter/backend"]
    H --> J
    I --> J
~~~

## 19. Micrometer Tracing Implementation Checklist

- [ ] Chosen a suitable tracer implementation (OpenTelemetry or Brave) and verified Spring Boot compatibility.
- [ ] Used BOM/dependency management to keep bridge/exporter versions aligned.
- [ ] Configured the exporter/reporter and confirmed the backend is receiving traces.
- [ ] Verified Observation handlers create spans in a real runtime environment.
- [ ] Enabled Spring Modulith observability if module entry spans are desired.
- [ ] Verified module span tags such as `module.identifier` and `module.invocation-type`.
- [ ] Used auto-configured `RestClient.Builder`/`WebClient.Builder` or equivalent propagation setup.
- [ ] Tested propagation across HTTP, executors, async listeners, and reactive pipelines in use.
- [ ] Defined sampler and sampling rates for each environment.
- [ ] Enabled log correlation if needed and verified traceId/spanId in MDC.
- [ ] Whitelisted baggage, bounded its size, and excluded secrets/PII.
- [ ] Kept span attributes meaningful and avoided putting large payloads into telemetry.
- [ ] Separated metrics, traces, and logs in dashboards; avoided using trace counts as transaction counts.
- [ ] Established a way to correlate traces with orderId/eventId without using business IDs as trace IDs.
- [ ] Added tests/diagnostics for exporter failures, context propagation, and sampling.

## 20. Self-Study Exercises

1. **Trace and span:** An order creation request produces one trace with six spans. Explain why there are six span IDs but only one trace ID.
2. **Facade:** Why is Micrometer Tracing called a facade? What roles do the bridge and exporter perform?
3. **Observation:** An Observation is created in Spring Boot. Under what condition does it produce a span instead of only recording a metric?
4. **Module spans:** Spring Modulith creates a module entry span for a call into inventory. What metadata can be used to identify the module and invocation type?
5. **Propagation:** Service A sends an HTTP call to service B, but the trace splits. List the steps to check sender injection, receiver extraction, and propagation format.
6. **Async:** A listener using `@Async` runs on a different thread and loses trace context. Propose how to configure context propagation in Spring Boot.
7. **Sampling:** Production samples at 10%. Why can't the number of visible traces be used to report exact request counts?
8. **Baggage:** A team wants to propagate `tenant-id` across services. What security, cardinality, and propagation considerations must be evaluated?
9. **Log correlation:** A trace shows an error at the payment provider. How do you use traceId/spanId to find the related logs?
10. **Limitations:** A payment span has status OK, yet the database rolled back. Why is a trace insufficient to prove the transaction succeeded?
11. **Spring Modulith:** The Insight starter has enabled module observability, yet no traces appear in Zipkin. What dependencies and configurations might still be missing?
12. **Design:** When should you create a manual span? Why should you avoid creating a span for every method?

## 21. Summary

**Micrometer Tracing provides a unified API layer for creating, managing, and propagating distributed traces in Spring applications.** It turns instrumented operations into spans with relationships, metadata, and durations, allowing operators to follow a request across multiple components and services.

In the Spring Boot ecosystem:

- Micrometer Observation provides the common instrumentation point;
- Micrometer Tracing connects observations to the span lifecycle;
- a bridge connects the API to OpenTelemetry or Brave;
- a propagator maintains trace context across boundaries;
- an exporter/reporter sends spans to a collector/backend;
- sampling controls how much data is retained;
- MDC correlation helps find logs by trace;
- Spring Modulith adds module entry spans to expose interactions at application module boundaries.

When combining the module graph, Actuator, event metrics, tracing, and context propagation, development teams can verify modular architecture from both structural and runtime perspectives. However, tracing is **observability evidence bounded by instrumentation, sampling, and propagation**; business correctness must still be safeguarded through transactions, invariants, idempotency, testing, and reconciliation.

### References

1. [Micrometer Tracing — Reference Documentation](https://docs.micrometer.io/tracing/reference/).
2. [Micrometer Tracing — Configuring with Micrometer Observation](https://docs.micrometer.io/tracing/reference/configuring.html).
3. [Micrometer Tracing — Using Micrometer Tracing Directly](https://docs.micrometer.io/tracing/reference/api.html).
4. [Micrometer Tracing — Span and Baggage Scopes](https://docs.micrometer.io/tracing/reference/context-contracts.html).
5. [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).
6. [Spring Boot — Observability and Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html).
7. [Spring Modulith — Production-ready Features: Observing Application Modules](https://docs.spring.io/spring-modulith/reference/production-ready.html).
