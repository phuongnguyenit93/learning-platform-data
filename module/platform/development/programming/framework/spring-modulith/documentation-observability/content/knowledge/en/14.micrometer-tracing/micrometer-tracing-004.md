# OpenZipkin Brave and Zipkin

## 1. Context: From Observation to Viewable Traces

A modular monolith Spring Boot application may consist of **application modules** such as `orders`, `inventory`, and `payments`. When an order placement request passes through multiple modules, logs show individual processing lines, metrics show aggregate frequency and duration, and **distributed tracing** lets you inspect the exact steps a specific execution traversed.

In the Spring ecosystem, Micrometer Observation provides a common observability model. To turn those observations into traces and ship them to a query UI, you can use **OpenZipkin Brave** as the tracer implementation and **Zipkin** as the trace backend.

This lesson, **"OpenZipkin Brave and Zipkin,"** belongs to the **Micrometer tracing** chapter in the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The module uses Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application through the module graph, Actuator, event metrics, tracing, and context propagation.

After completing this lesson, you will be able to:

1. Distinguish between Micrometer Tracing, Brave, Zipkin Reporter, and Zipkin Server.
2. Select dependencies appropriate for the Spring Boot line in use.
3. Run Zipkin locally and configure the application to send spans to the backend.
4. Understand traces, spans, trace IDs, parent spans, and propagation headers.
5. Use Spring Boot and Spring Modulith observations to create spans.
6. Propagate trace context across HTTP clients and modules inside the application.
7. Read traces, cross-check them with logs and the module graph, and troubleshoot missing data.
8. Test tracing without accidentally sending test data to external backends.

> **Scope:** Examples use current Spring Boot 4.2 APIs and configurations, while explicitly noting Spring Boot 3.5 dependencies/properties where they differ. Use a BOM compatible with your project version; sample outputs are illustrative and not data from a running application.

## 2. Four Components to Distinguish

### 2.1. Micrometer Tracing: The Application's Common API

Micrometer Tracing provides a facade so Spring applications can work with traces/spans without coupling business logic directly to a specific tracer.

In Spring Boot, Micrometer Tracing integrates with Micrometer Observation. A single observation can be handled by multiple handlers; a tracing handler creates a span, while a metrics handler can record a corresponding timer/counter.

Through this facade layer, business code can use common concepts such as `ObservationRegistry`, `Observation`, and `Tracer`, while the tracer implementation is chosen via dependencies and auto-configuration.

### 2.2. OpenZipkin Brave: The Tracer Implementation

**Brave** is the tracing library from the OpenZipkin project. It manages concepts such as traces, spans, sampling, propagation, and span-creation operations.

In a Spring Boot application using Micrometer Tracing, `micrometer-tracing-bridge-brave` serves as the bridge between the Micrometer Observation/Tracing API and Brave. This bridge enables observations to be translated into Brave tracing operations.

Brave is the **in-process engine that creates and manages traces**. Brave is not a web UI for viewing traces.

### 2.3. Zipkin Reporter: Transporting Spans

Once a span finishes and is selected for export, the application needs a component to ship the data to the backend. With Brave, `zipkin-reporter-brave` provides reporter integration to convert spans to Zipkin format and send them over HTTP to Zipkin Server.

The reporter is responsible for exporting data; it is not where traces are stored and searched.

### 2.4. Zipkin Server: Receiving, Storing, and Displaying Traces

**Zipkin** is a system for collecting and querying distributed traces. The server receives spans from applications, stores them in a configured storage backend, and provides a UI to search traces.

When running the local quickstart, commonly used default addresses are:

| Component | Address |
| --- | --- |
| Zipkin Web UI | `http://localhost:9411` |
| Zipkin v2 span ingestion API | `http://localhost:9411/api/v2/spans` |
| Sample Spring Boot application | `http://localhost:8080` |

These are default addresses for local environments. In staging/production, addresses depend on networking, DNS, TLS, proxies, and deployment configuration.

### 2.5. Overall Data Flow

```mermaid
flowchart LR
    APP["Spring Boot application"] --> OBS["Micrometer Observation"]
    OBS --> BRIDGE["Micrometer Tracing bridge"]
    BRIDGE --> BRAVE["OpenZipkin Brave"]
    BRAVE --> REPORTER["Zipkin Reporter"]
    REPORTER --> SERVER["Zipkin Server"]
    SERVER --> UI["Zipkin UI / Query"]
```

Each component has a distinct responsibility:

- The application or instrumentation creates an observation.
- The Micrometer Tracing bridge passes the observation to Brave.
- Brave manages trace/span state and sampling.
- The reporter ships selected spans.
- Zipkin Server receives and stores the data.
- The Zipkin UI lets you search and analyze traces.

If any link is missing, the application may still run normally, but traces will not appear in the UI.

## 3. Trace, Span, and Propagation

### 3.1. A Trace Is an Entire Execution

A **trace** represents a related execution journey. A trace typically shares one trace ID and consists of multiple spans.

Example of an order placement request:

```text
Trace: POST /orders
traceId = 4bf92f3577b34da6a3ce929d0e0e4736

└── Span: HTTP POST /orders
    └── Span: orders.placeOrder
        ├── Span: inventory.reserve
        └── Span: payments.authorize
```

Spans can start and finish at different times while remaining linked by parent-child relationships. A trace can span multiple processes or services if context is propagated across communication boundaries.

### 3.2. A Span Describes an Operation

A **span** is a segment of work with a start time, end time, and metadata. A span typically contains:

| Field | Meaning |
| --- | --- |
| `traceId` | Shared ID grouping spans within the same trace |
| `spanId` | Unique ID of the span |
| `parentId` | Parent span ID, if any |
| `name` | Operation name, e.g., `inventory.reserve` |
| `kind` | Span role such as server/client/internal |
| `timestamp` | Start timestamp |
| `duration` | Execution duration |
| `tags/attributes` | Metadata such as module, method, status |
| `events` | Events attached to the span lifecycle, if any |

In a modular monolith, a span can represent entering the `inventory` module even though all modules run inside the same JVM. A module-entry span is a logical signal about an application boundary; it does not mean the module has become a separate microservice.

### 3.3. Parent–Child Relationships Express Processing Flow

A child span is typically created when an operation runs inside the scope of a parent span. In that case:

- The child span's trace ID usually matches the parent span's trace ID.
- The child span's parent ID references the parent span.
- The child span's time window usually falls within the parent span's time window.
- Multiple child spans can run concurrently under asynchronous processing.

Example:

```mermaid
flowchart TD
    A["HTTP server span"] --> B["orders.placeOrder"]
    B --> C["inventory.reserve"]
    B --> D["payments.authorize"]
```

The diagram only illustrates structure. Actual ordering and parent-child relationships depend on how the application invokes services, executors, transactions, and propagation mechanisms.

### 3.4. Propagation Is How Context Travels Over the Network

When an application calls another service, the trace context must be transmitted in request headers. The receiving service reads the context to create child spans belonging to the original trace.

Two common formats:

- **W3C Trace Context:** typically uses the `traceparent` header and optionally `tracestate`.
- **B3:** a format popularized by the Zipkin ecosystem; can be transmitted as a single `b3` header or separate headers such as `X-B3-TraceId`, `X-B3-SpanId`, and `X-B3-Sampled`.

A request without valid context may start a new trace. If two services do not agree on consume/produce formats, the trace can split into separate traces.

### 3.5. Baggage Differs from Span Tags

**Baggage** consists of key-value pairs that can travel across service boundaries to carry context such as tenant or an appropriate classification code. Baggage is not the same as a trace ID or span ID.

You should not put sensitive data such as access tokens, emails, card numbers, or personal payloads into baggage. If baggage is copied into span tags or log MDC, that data will appear more broadly across observability systems.

## 4. Choosing Dependencies by Spring Boot Version

How Brave + Zipkin are declared changes across Spring Boot lines. Do not mix the two options below in the same application.

### 4.1. Spring Boot 4.2: Using the Zipkin Starter

Current Spring Boot 4.2 documentation provides an integrated starter for OpenZipkin Brave and Zipkin:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-zipkin'
}
```

The starter brings the Brave/Zipkin tracing components and matching auto-configuration onto the classpath. The project still relies on Spring Boot's dependency management to keep versions aligned.

### 4.2. Spring Boot 3.5: Declaring Bridge and Reporter

For Spring Boot 3.5, official documentation instructs declaring these dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    implementation 'io.micrometer:micrometer-tracing-bridge-brave'
    implementation 'io.zipkin.reporter2:zipkin-reporter-brave'
}
```

- `spring-boot-starter-actuator` provides the required Actuator/Observation foundation and auto-configuration.
- `micrometer-tracing-bridge-brave` connects Micrometer to Brave.
- `zipkin-reporter-brave` sends spans to Zipkin.

If the application does not use Spring MVC or Spring WebFlux, Spring Boot 3.5 documentation also notes adding an appropriate sender, such as `io.zipkin.reporter2:zipkin-sender-urlconnection`, depending on your project's transport configuration.

### 4.3. Selection Table

| Spring Boot | Primary Dependencies | Notes |
| --- | --- | --- |
| 4.2 | `org.springframework.boot:spring-boot-starter-zipkin` | Brave + Zipkin starter per Boot 4 organization |
| 3.5 | `spring-boot-starter-actuator` + `micrometer-tracing-bridge-brave` + `zipkin-reporter-brave` | Explicit bridge and reporter declaration |
| 3.4 and earlier | Follow the exact minor version docs | Do not blindly copy dependencies or properties from Boot 4 |

**Choose only one tracer implementation** for this setup. Do not simultaneously add both the Brave bridge and the OpenTelemetry bridge unless the application intentionally supports multiple tracers; auto-configurations can compete or produce hard-to-diagnose setups.

If the application already uses `spring-modulith-starter-insight`, that starter provides Spring Modulith's module observability; it does not replace choosing a tracer bridge and Zipkin exporter compatible with Spring Boot.

## 5. Running Zipkin Server Locally

### 5.1. Using Docker

A quick way to run Zipkin for learning is using the official image:

```bash
docker run -d --name zipkin -p 9411:9411 openzipkin/zipkin
```

Once the container is running, open:

```text
http://localhost:9411
```

The UI page lets you query received traces.

### 5.2. Checking Server Readiness

Before starting the application, check the UI or health/diagnostic endpoint for the Zipkin version in use. If port 9411 is already used by another process, change the port mapping and update the endpoint in Spring Boot.

Do not confuse the **UI URL** with the **ingestion API URL**. The application sends spans to `/api/v2/spans`, while users open the UI at the root path.

### 5.3. Stopping the Learning Environment

```bash
docker stop zipkin
docker rm zipkin
```

These commands apply only to the container named `zipkin` created from the example. Do not use container names belonging to other environments.

### 5.4. Quickstart Is Not a Production Storage Configuration

The Zipkin quickstart is suited for learning and experimentation. Production requires decisions around storage backends, retention, scalability, authentication, TLS, backups, and monitoring Zipkin itself. Do not treat a quickstart container with default configuration as a production-ready long-term trace store.

## 6. Configuring Spring Boot to Send Traces to Zipkin

### 6.1. Basic Configuration for Spring Boot 4.2

Example `application.yml`:

```yaml
spring:
  application:
    name: shop-service

management:
  tracing:
    sampling:
      probability: 1.0
    export:
      zipkin:
        endpoint: http://localhost:9411/api/v2/spans
        connect-timeout: 1s
        read-timeout: 10s
```

Meaning:

- `spring.application.name` identifies the service in the trace backend.
- `management.tracing.sampling.probability` determines the probability a trace is selected for export.
- `management.tracing.export.zipkin.endpoint` is Zipkin's span ingestion endpoint.
- Timeouts control connection and response wait times from the backend.

Per Spring Boot 4.2 documentation, the default sampling probability is `0.1` (10%). Setting `1.0` in the example makes it easy to observe every request in a learning environment; you should not default to exporting 100% of traces in high-traffic production systems.

### 6.2. Spring Boot 3.5 Property Namespace

With Spring Boot 3.5, Zipkin configuration uses the `management.zipkin.tracing.*` namespace:

```yaml
spring:
  application:
    name: shop-service

management:
  tracing:
    sampling:
      probability: 1.0
  zipkin:
    tracing:
      endpoint: http://localhost:9411/api/v2/spans
```

**Do not mix** Boot 4.2's `management.tracing.export.zipkin.endpoint` with Boot 3.5's `management.zipkin.tracing.endpoint` in the same configuration without verifying the version. If the property fails to bind, the application may start normally while the reporter sends to the default endpoint or fails to send as intended.

### 6.3. Sampling in Development and Production Environments

Sampling controls the rate of traces stored/exported. Examples:

| Probability | Meaning | Suitable Use Case |
| ---: | --- | --- |
| `0.0` | Select no traces | Disable export in environments not needing tracing |
| `0.1` | Select roughly 10% of traces | Spring Boot default |
| `0.25` | Select roughly 25% of traces | Moderate load testing |
| `1.0` | Select all traces | Low-traffic local/staging or short-term investigation |

Sampling does not alter business logic. However, when probability is less than 1.0, **not seeing a trace does not mean the request did not run**. Use metrics and logs alongside sampled traces.

### 6.4. Service Names and Environment Separation

Use a meaningful, stable service name, for example:

```yaml
spring:
  application:
    name: shop-order-service
```

If multiple environments share the same Zipkin backend, separate environments using metadata/resources or an appropriate backend organization scheme. Avoid putting user IDs or request IDs into the service name, as it is not a per-transaction label.

## 7. Integrating Micrometer Observation with Brave

### 7.1. Observation Handlers Create Spans

Spring Boot automatically registers `TracingAwareMeterObservationHandler` on `ObservationRegistry` when tracing is configured. This handler converts completed observations into spans via the selected tracer.

Processing flow:

```mermaid
flowchart TD
    APP["Application code / auto instrumentation"] --> REG["ObservationRegistry"]
    REG --> HANDLER["TracingAwareMeterObservationHandler"]
    HANDLER --> MIC["Micrometer Tracing"]
    MIC --> BRAVE["Brave tracer"]
    BRAVE --> ZIP["Zipkin reporter"]
    ZIP --> SERVER["Zipkin Server"]
```

You do not need to manually create a Brave span for every method if Spring Boot or Spring Modulith already instruments that point. Manual instrumentation overlapping with auto-instrumentation can produce unnecessary nested spans.

### 7.2. Creating Custom Observations

When you need to observe a dedicated business operation, inject `ObservationRegistry`:

```java
package com.example.shop.orders;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderConfirmationService {

    private final ObservationRegistry observationRegistry;

    public OrderConfirmationService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public void confirmOrder() {
        Observation.createNotStarted(
                "orders.confirm",
                observationRegistry
            )
            .lowCardinalityKeyValue("module", "orders")
            .lowCardinalityKeyValue("operation", "confirm")
            .observe(this::performConfirmation);
    }

    private void performConfirmation() {
        // Order confirmation business logic.
    }
}
```

The observation name `orders.confirm` and low-cardinality values are defined by the application. When the tracing handler is active, the observation can become a span and be exported to Zipkin.

An observation can also produce a metric via a metrics handler. If the goal is **only to create a span without creating a metric**, Spring Boot documentation advises using Micrometer Tracing's lower-level `Tracer` API instead of Observation.

### 7.3. Avoiding High-Cardinality Values

Do not attach per-request varying values to low-cardinality tags:

```java
// Good: finite set of values
.lowCardinalityKeyValue("module", "orders")
.lowCardinalityKeyValue("operation", "confirm")

// Avoid putting unique IDs into metric tags
// .lowCardinalityKeyValue("orderId", orderId.toString())
```

If you need to look up a specific order, use trace ID/log correlation or appropriate metadata in traces under your data policy. Do not turn order IDs, emails, tokens, or payment details into metric tags.

## 8. Brave and Zipkin in a Spring Modulith Application

### 8.1. Module-Entry Spans

Spring Modulith Observability can instrument Spring components belonging to an **application module's published API**. When a call passes through a supported entry point, a module-entry observation/span can be created.

Example application with three modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   └── OrderManagement.java
├── inventory
│   └── InventoryManagement.java
└── payments
    └── PaymentManagement.java
```

When `orders` calls the `inventory` API, the trace can include a span for entering the inventory module. If `payments` listens to an event from `orders`, a listener span can be recorded depending on the event listener mechanism and supported instrumentation points.

### 8.2. Module Metadata on Spans

Spring Modulith module-entry spans can carry metadata such as:

| Key | Meaning |
| --- | --- |
| `module.identifier` | Technical identifier of the application module |
| `module.name` | Module display name |
| `module.invocation-type` | Interaction type, e.g., bean or event listener |
| `module.method` | Method invoked |

These tags help correlate traces with the module graph generated from source code or the `/actuator/modulith` endpoint.

### 8.3. The Module Graph Is Not a Trace

The two sources answer different questions:

- **Module graph:** Which module depends on which module according to source structure?
- **Trace:** Which operations did a specific execution traverse, in what order, and with what duration?

For example, `payments → orders` may appear as a dependency because a payments listener references an event type from orders. At runtime, the event is published by orders and then handled by the payments listener. Dependency direction in the module graph is not a timeline diagram of a trace.

### 8.4. Event Metrics Are Not Spans

Spring Modulith also exposes event publication counters such as `module.events.published` and per-event-type counters. Counters record how many times an event was published; spans record instrumented execution and operation duration.

An incremented counter does not prove a listener succeeded. To know how a listener behaved, inspect traces, logs, event publication state, or appropriate business outcomes.

## 9. Propagating Traces Over HTTP

### 9.1. Using Spring Boot Auto-Configured HTTP Client Builders

To automatically add propagation headers, use builders auto-configured by Spring Boot.

Example with `RestClient`:

```java
package com.example.shop.orders;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
class InventoryClientConfiguration {

    @Bean
    RestClient inventoryClient(RestClient.Builder builder) {
        return builder
            .baseUrl("http://inventory-service")
            .build();
    }
}
```

When the builder is configured with tracing by Spring Boot, client observations can create client spans and inject trace context into request headers. The receiving service can continue the trace if it supports a matching propagation format.

With `WebClient`, likewise use the `WebClient.Builder` injected from Spring:

```java
@Bean
WebClient inventoryWebClient(WebClient.Builder builder) {
    return builder
        .baseUrl("http://inventory-service")
        .build();
}
```

### 9.2. Why Constructing Clients Manually Can Break Traces

If you use `RestClient.create(...)`, manually instantiate `new RestClient`, or use `WebClient.create(...)` instead of a Boot-configured builder, automatic trace propagation may not work.

When that happens:

- Service calls still succeed functionally.
- Zipkin may display a separate trace at the target service or miss the expected client span.
- The trace ID does not continue across the HTTP request.
- Logs on the two sides do not share the same correlation ID.

When you need to customize an HTTP client, customize the Boot-provided builder so instrumentation stays intact.

### 9.3. Inspecting Propagation Headers

With W3C Trace Context, requests typically carry the header:

```text
traceparent: 00-<trace-id>-<parent-span-id>-01
```

With B3, either a single `b3` header or multi-header fields `X-B3-TraceId`, `X-B3-SpanId`, and `X-B3-Sampled` may be used.

Do not log all request headers in production just to verify tracing. You can use test clients, bounded diagnostic logs, or the trace backend for confirmation.

## 10. Choosing a Propagation Format and Using Baggage

### 10.1. W3C and B3

Spring Boot supports propagation types such as W3C, B3, and B3_MULTI. In Spring Boot 4.2, detailed properties include:

- `management.tracing.propagation.produce`: the format produced by the application.
- `management.tracing.propagation.consume`: the formats accepted when receiving requests.

Spring Boot 4.2 defaults to producing W3C and consuming W3C, B3, and B3_MULTI. This configuration allows an application to accept trace contexts from diverse systems while emitting the standard format.

If your organization requires B3 as the outbound format:

```yaml
management:
  tracing:
    propagation:
      produce:
        - B3
      consume:
        - B3
        - B3_MULTI
        - W3C
```

Configuration must align with neighboring services and your Spring Boot version. Do not change propagation types merely to make traces look prettier; this affects trace linkage across services.

### 10.2. Baggage with B3

According to Spring Boot documentation, baggage is not automatically propagated over the network with B3 the way W3C handles baggage. If you need to propagate baggage fields remotely, configure `management.tracing.baggage.remote-fields`.

Example:

```yaml
management:
  tracing:
    baggage:
      remote-fields:
        - tenant-id
      correlation:
        fields:
          - tenant-id
```

The configuration above illustrates one field that can be propagated over the network and added to logging context. Select only truly necessary fields with bounded values and no secrets/PII.

### 10.3. Baggage Tags and Cardinality

You can configure baggage fields to be added as span tags using `management.tracing.baggage.tag-fields`. However, adding a field to a span does not mean it should be used as a metric tag.

Do not put `orderId`, `userEmail`, access tokens, or sensitive data into baggage. Baggage can spread across many services and appear in logs/spans; maintain strict allowlists and backend access controls.

## 11. Correlation IDs in Logs

### 11.1. Linking Logs with Traces

When using Micrometer Tracing, Spring Boot integrates trace ID and span ID into MDC. Logs can display a correlation ID such as:

```text
[traceId-spanId] INFO ... OrderManagement - Order confirmed
```

This lets you jump from a log line to the corresponding trace in Zipkin. Because a trace has multiple spans, the span ID can change at each step while the trace ID acts as the shared link.

### 11.2. Configuring the Correlation Pattern

You can configure the Logback correlation pattern:

```yaml
logging:
  pattern:
    correlation: "[%X{traceId:-},%X{spanId:-}] "
```

This example displays trace ID and span ID. Default MDC keys are `traceId` and `spanId`; if you customize MDC keys, the correlation pattern must reference the exact keys.

### 11.3. Special Note for Brave

Current Spring Boot documentation notes that with Brave, MDC key names are applied when baggage is enabled. If you set `management.tracing.baggage.enabled=false`, Brave will not populate trace/span IDs into MDC in that default manner, and log correlation IDs may stop working.

When logs lack IDs, check MDC configuration and baggage settings before concluding the tracing bridge failed to create spans.

## 12. Sampling and Limiting Trace Data

### 12.1. Default 10% Sampling

Spring Boot defaults to sampling roughly 10% of requests to avoid overloading the backend. Thus, when sending 10 requests under default settings, Zipkin is not guaranteed to show all 10 traces.

Locally or during short tests, you can set probability to 1.0 so every trace is selected. In production, choose a sampling rate suited to traffic, cost, and investigation needs.

### 12.2. Traces Are Not Full Logs

Tracing helps observe structure and duration of a flow, not record every piece of business data in spans. Keep metadata concise and meaningful:

- Use span names reflecting stable operations.
- Use low-cardinality attributes for module/operation grouping.
- Add high-cardinality attributes only when genuinely needed for investigation and permitted.
- Do not record passwords, tokens, payment data, emails, or sensitive payloads.
- Limit attribute count and string lengths if supported by the platform.

### 12.3. Sampling Is Not Context Propagation

Sampling decides whether a trace is recorded/exported. Propagation decides whether context is transferred between processes.

If the trace ID breaks across HTTP, check client builders, headers, and propagation formats. If requests run but Zipkin does not store traces, check sampling, exporter, and backend. These are two different categories of root causes.

## 13. Testing Tracing

### 13.1. Unit and Integration Testing

Unit tests can verify custom observation logic, operation names, or tags. However, verifying that spans are created and exported requires integration tests with proper tracing configuration.

Spring Boot 4.2 includes the `spring-boot-micrometer-tracing-test` test module and `@AutoConfigureTracing` annotation.

Gradle example:

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-micrometer-tracing-test'
}
```

Test example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.micrometer.tracing.test.autoconfigure.AutoConfigureTracing;

@SpringBootTest
@AutoConfigureTracing
class OrderTracingIntegrationTests {

    @Test
    void applicationContextStartsWithTracingSupport() {
        // Invoke an instrumented use case or endpoint.
        // Assert spans through a suitable test handler/exporter.
    }
}
```

In test slices, `@AutoConfigureTracing` provides a no-op tracer; do not use a test slice to assert data was sent to Zipkin. With `@SpringBootTest`, tracing components that perform export are not auto-configured by default; `@AutoConfigureTracing` is required if a test needs reporting components.

If tests must not send data to an external backend, use test configuration to disable export or swap the exporter with a test handler.

### 13.2. Do Not Confuse Test Harness Requests with Application Requests

Auto-configured `RestTestClient` or `WebTestClient` instances in a test harness are not instrumented as business HTTP clients. They do not generate client metrics or act as the application's root trace.

If you need to test how the application handles an incoming trace context, send a request with a known header, such as W3C `traceparent`, and assert that the trace ID is accepted properly.

### 13.3. What to Verify

| Item | Evidence |
| --- | --- |
| Observation created | Handler/test probe receives callback |
| Tracing bridge active | Corresponding span from Micrometer/Brave |
| Parent-child accurate | Trace ID, span ID, and parent ID |
| Export works | Zipkin receives spans or test exporter captures data |
| Sampling behaves as set | Traces appear at configured probability |
| Propagation works | Trace ID continues across HTTP requests |
| Logs correlate | MDC has `traceId`/`spanId` and correlation pattern renders |
| Module instrumentation active | Span contains module attributes from Spring Modulith |

## 14. Hands-On Lab: Spring Modulith + Brave + Zipkin

### 14.1. Scenario

A shop application has three modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   └── OrderManagement.java
├── inventory
│   └── InventoryManagement.java
└── payments
    └── PaymentListener.java
```

Business flow:

1. An HTTP request invokes `orders` to place an order.
2. `orders` calls the `inventory` API to reserve stock.
3. `orders` publishes `OrderPlaced`.
4. `payments` receives the event and processes payment.
5. Tracing should show instrumented steps and Zipkin should store the trace.

### 14.2. Preparation

- Choose the right dependency set for your Spring Boot version.
- Enable Spring Modulith Insight/Observability if module-entry spans are desired.
- Run Zipkin via Docker.
- Configure the Zipkin endpoint and sampling suitable for the test environment.
- Ensure HTTP clients use Spring Boot auto-configured builders.
- Verify the module API and module graph before analyzing traces.

### 14.3. Trigger a Test Request

Send a valid request to the order endpoint exposed by the application. Illustrative command if the controller exposes `POST /orders`:

```bash
curl -i -X POST http://localhost:8080/orders \
  -H "Content-Type: application/json" \
  -d '{"sku":"SKU-100","quantity":1}'
```

Adjust the path and JSON body to match your actual controller. Spring Modulith does not generate the `POST /orders` endpoint automatically; that endpoint is the application's responsibility.

### 14.4. Find the Trace in Zipkin

Open `http://localhost:9411`, select service name `shop-service`, and run a query. Open the matching trace to inspect:

- HTTP server span.
- Module-entry span for `orders` if supported by instrumentation.
- Span for `inventory` when calling the module API.
- `payments` event listener span if the listener is instrumented and context propagated cleanly.
- Module tags/attributes and duration per step.

Do not assume all steps must appear in a single trace if the event listener executes asynchronously without context propagation. If the trace splits, check the async/executor mechanism and propagation configuration.

### 14.5. Cross-Check with the Module Graph

Compare the trace against the application structure:

| Source | Question |
| --- | --- |
| `/actuator/modulith` | Which modules exist and which modules do they depend on? |
| Module-entry spans | Which module entry points were instrumented during this request? |
| HTTP/client spans | Did the request call any external services? |
| Event publication metrics | How many times was the event published? |
| Zipkin trace | In what order and duration did one execution take place? |

The module graph describes **dependency structure**; a trace describes **a single execution**. Do not substitute one for the other.

## 15. Common Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| Zipkin UI opens, but no traces appear | App is not exporting, sampling drops trace, or no observations exist | Dependencies, sampling, exporter endpoint, code paths |
| HTTP span only, no module spans | Modulith observability disabled or method bypassed instrumentation | Insight starter, module API, Spring beans/proxies |
| Trace missing after request | Default sampling is only 10% | Temporarily raise sampling locally/in staging |
| App logs span export errors | Zipkin Server not running, wrong endpoint, network/TLS error | API URL, port 9411, reporter logs |
| Span appears as separate trace | Propagation header not sent/read or format mismatch | Client builder, B3/W3C consume/produce |
| Only client span is missing | HTTP client created manually without auto-configured builder | Use Boot's `RestClient.Builder`/`WebClient.Builder` |
| No correlation ID in logs | Misconfigured MDC/pattern/baggage | `traceId`, `spanId`, `logging.pattern.correlation` |
| Tests do not send traces | `@SpringBootTest` does not auto-configure reporting components | `@AutoConfigureTracing` or test exporter |
| Child span lacks parent in async listener | Context propagation not forwarded across executor | `TaskDecorator`, async executor, event listener |
| Traces appear, but some requests missing | Sampling or export failure | Sampling probability, exporter queue, backend health |
| Multiple spans with duplicate names | Auto-instrumentation and custom observations overlap | Inspect observation sources and scopes |
| Baggage does not reach target service under B3 | B3 baggage does not auto-propagate like W3C | `management.tracing.baggage.remote-fields` |
| Zipkin cannot distinguish environments | Insufficient service/resource metadata | Service names and backend organization |
| Too many traces consuming resources | Sampling too high, overly granular spans/attributes | Lower sampling, limit spans and metadata |

### 15.1. Step-by-Step Inspection Order

When traces are missing, trace through each layer:

1. **Does the app create observations?** Check HTTP instrumentation, custom observations, or module-entry instrumentation.
2. **Are observations turned into spans?** Check the Micrometer Tracing Brave bridge and tracing handler.
3. **Is the span sampled?** Check `management.tracing.sampling.probability`.
4. **Can the reporter send?** Check endpoint, timeouts, logs, and network.
5. **Did Zipkin receive the data?** Open the UI and check service name/time range.
6. **Is the query right?** Check time range, service, operation, and tags.

Do not modify business code when the real cause is simply sampling or a wrong Zipkin endpoint.

## 16. Implementation Checklist

### 16.1. Dependencies and Configuration

- [ ] Selected Brave/Zipkin dependencies matching the Spring Boot line.
- [ ] Enabled only one primary tracer bridge.
- [ ] Configured Zipkin endpoint with the right API path.
- [ ] Confirmed Zipkin Server receives requests.
- [ ] Selected an appropriate sampling probability.
- [ ] Checked for a meaningful service name.
- [ ] Aligned propagation formats with neighboring services.

### 16.2. Application Instrumentation

- [ ] Observations are created at points needing tracking.
- [ ] Spring Modulith Insight is configured if module-entry spans are needed.
- [ ] Custom spans do not duplicate automatic instrumentation.
- [ ] HTTP clients use auto-configured builders.
- [ ] Async listeners have proper context propagation.
- [ ] Low-cardinality attributes are used for grouping.
- [ ] No secrets/PII are recorded in spans or baggage.

### 16.3. Backend and Operations

- [ ] Zipkin UI and ingestion endpoint are operational.
- [ ] Traces contain the necessary spans.
- [ ] Logs correlate with trace ID/span ID.
- [ ] Sampling and trace storage costs are monitored.
- [ ] Storage/retention are suitable for production.
- [ ] Access to Zipkin UI/API is controlled.
- [ ] Runbooks exist for exporter or backend outages.

## 17. Misconceptions to Avoid

1. **Brave and Zipkin are the same library.** Brave is the tracer; Zipkin is the backend receiving/storing/querying traces.
2. **Simply adding dependencies gives every method a span.** Only instrumented operations or created observations produce spans.
3. **No trace means the request didn't run.** Default sampling can drop most requests.
4. **Observation name and span name are always identical.** Contextual names and conventions can make span names differ from the observation's technical name.
5. **Having a trace ID means propagation definitely works across all services.** You must verify headers are produced, transmitted, and read in compatible formats.
6. **Any HTTP client automatically propagates traces.** You must use builders auto-configured by Spring Boot.
7. **An incremented event publication counter means the listener succeeded.** The counter only measures publishing; listener outcomes require separate evidence.
8. **Baggage can hold any business data.** Baggage propagates broadly, can show up in logs/traces, and must be data-governed.
9. **100% sampling is always better.** It helps for learning/short-term investigation, but can overload backends in production.
10. **Spring Boot tests automatically export traces like production.** Reporting components are not auto-configured by default in `@SpringBootTest`.

## 18. Self-Assessment Questions

1. How do Micrometer Tracing, Brave, Zipkin Reporter, and Zipkin Server differ in responsibility?
2. Why does Spring Boot use a bridge between the Observation API and Brave?
3. How do trace ID, span ID, and parent ID link processing steps?
4. How do the Zipkin UI URL and Zipkin v2 ingestion API URL differ?
5. Why do Spring Boot 3.5 dependencies differ from Spring Boot 4.2?
6. What is Spring Boot's default sampling probability? When should you use 1.0?
7. Why must HTTP clients be built from auto-configured builders for automatic propagation?
8. What header formats distinguish W3C Trace Context and B3?
9. How does baggage differ from span tags and metric tags?
10. Why can't the module graph and Zipkin traces replace each other?
11. When does an observation created by Spring Modulith become a span?
12. If an HTTP span exists but module-entry spans are missing, what should you check?
13. Why does `@SpringBootTest` need `@AutoConfigureTracing` when testing reporting?
14. How do you correlate logs with traces in Spring Boot?
15. Why shouldn't order IDs, emails, or access tokens be placed into baggage/metric tags?
16. When an async listener runs and the trace splits, what executor/context propagation settings should you check?

## 19. Official References

- [Spring Boot — Tracing (current)](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Brave, Zipkin starter, sampling, propagation, logging correlation, and custom observations.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): `bridge-brave`/reporter dependencies and Boot 3.5 property namespace.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): Zipkin endpoint, sampling, baggage, and propagation properties.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@AutoConfigureTracing` and tracing export in tests.
- [Spring Boot — AutoConfigureTracing API](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/micrometer/tracing/test/autoconfigure/AutoConfigureTracing.html): test support annotation for tracing.
- [OpenZipkin — Zipkin Quickstart](https://zipkin.io/pages/quickstart): running Zipkin with Docker, Java, or from source.
- [Micrometer Tracing Reference](https://docs.micrometer.io/tracing/reference/): tracer API, propagation, bridges, and reporting.
- [Micrometer Observation Reference](https://docs.micrometer.io/micrometer/reference/observation.html): Observation API and handlers.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability, module spans, and event metrics.

> **Key takeaway:** Micrometer Tracing is the common API layer, **Brave** creates and manages traces/spans, **Zipkin Reporter** ships spans, and **Zipkin Server** receives and displays data. When combined with Spring Modulith, module-entry observations can become spans to cross-check runtime behavior against the module graph. Always verify the right dependencies/properties for your Spring Boot version, use appropriate sampling, propagate context properly across HTTP/async, and protect metadata before taking tracing to production.
