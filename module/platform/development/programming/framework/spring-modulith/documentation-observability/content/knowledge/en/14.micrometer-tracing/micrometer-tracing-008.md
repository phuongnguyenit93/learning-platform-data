# Propagation via HTTP Client

## 1. The Problem: One Trace Crossing Multiple Services

In a Spring Boot system organized with **Spring Modulith**, the `order` module might call the `payment` module's API inside the same application. When `payment` is extracted into a separate service, that call becomes an HTTP request over the network. We still want the trace to depict one continuous journey:

```text
Browser
  └─ order-service: HTTP POST /orders
      └─ module order: OrderService.place(...)
          └─ HTTP client: POST payment-service/payments
              └─ payment-service: HTTP POST /payments
                  └─ module payment: PaymentService.authorize(...)
```

If trace context is not sent over HTTP, each service may start an independent trace. When that happens, operations teams struggle to answer which services a request traversed, where latency accumulated, and which step failed first.

**Propagation via HTTP client** is the act of placing the current trace context into an outgoing request so the receiving service can continue the same trace. With Micrometer Tracing and Spring Boot, most of this works out of the box when you use the right Spring Boot-managed HTTP client builder.

This lesson belongs to the **Micrometer tracing** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The overarching module uses Spring Modulith to document application module boundaries and observe interactions inside a Spring Boot application; this lesson extends the tracing lens from a single application to services communicating over HTTP.

After completing this lesson, you will be able to:

1. Distinguish trace context propagation from exporting spans to a backend.
2. Understand W3C Trace Context headers such as `traceparent`, `tracestate`, and `baggage`.
3. Configure `RestClient`, `WebClient`, or `RestTemplate` to propagate trace context automatically.
4. Configure consume/produce formats when services use W3C or B3.
5. Propagate baggage in a controlled manner and verify traces across services.
6. Diagnose split traces caused by manually constructed clients, gateways stripping headers, sampling, or incompatible configurations.

## 2. Two Separate Tasks: Propagate and Export

Distributed tracing has two data paths that must work:

| Activity | Purpose | Example |
| --- | --- | --- |
| **Propagation** | Transfers trace identifiers and relationships across HTTP boundaries | Service A sends `traceparent` to service B |
| **Export** | Ships collected spans to storage/visualization | Micrometer Tracing sends spans to Zipkin or an OTLP Collector |

Propagation lets services know which trace the current request belongs to and what its parent span is. Export lets the backend receive spans to build a timeline. With propagation but without export, services can still create linked spans, yet you will not see them in the backend. With export but without propagation, each service reports disconnected traces.

```mermaid
flowchart LR
    A["order-service"] -->|"HTTP + trace context"| B["payment-service"]
    A --> E1["Trace exporter"]
    B --> E2["Trace exporter"]
    E1 --> C["Zipkin / OTLP backend"]
    E2 --> C
```

Within a single application, Spring Modulith can create module entry spans when calling Spring components on a module API. When crossing HTTP, HTTP client instrumentation creates a client span; the receiving service creates a server span if it is also instrumented. Trace context stitches spans together across the network.

## 3. W3C Trace Context Over HTTP

### 3.1. The traceparent Header

**W3C Trace Context** defines the standard `traceparent` header to transmit parent information for a request. For version `00`, the value takes the form:

```text
traceparent: 00-{trace-id}-{parent-id}-{trace-flags}
```

| Part | Length | Meaning |
| --- | ---: | --- |
| Version | 2 hex chars | Format version; `00` is the initial version |
| Trace ID | 32 hex chars | Trace identifier shared across services |
| Parent ID | 16 hex chars | Span ID treated as parent of the next server span |
| Trace flags | 2 hex chars | Flags, where the sampled bit indicates the sampling decision |

Illustrative example:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

In this example:

- `4bf92f3577b34da6a3ce929d0e0e4736` is the trace ID.
- `00f067aa0ba902b7` is the sender's span ID, which becomes the parent ID of the next server span.
- `01` has the sampled bit enabled.

When service B receives the request, tracing instrumentation reads the header and creates a server span with the **same trace ID** but a **new span ID**, and sets parent ID pointing to A's span. When B calls service C, B creates a new client span and forwards that new span's context. Hence spans have different IDs yet share the same trace ID.

### 3.2. tracestate and baggage

- `tracestate` is an optional header for vendor-specific details propagated alongside trace context. Applications should let the propagator manage it rather than crafting or overwriting it manually.
- `baggage` is a standard header for carrying key-value pairs along with a trace, such as a business region or an authorized tenant. Baggage does not replace a trace ID and is not a place to store credentials.

Illustrative headers:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
baggage: tenant-zone=ap-southeast,channel=partner
```

Do not concatenate these header strings manually in application code. Micrometer Tracing uses the configured propagator to inject/extract context in the configured format.

## 4. Configuring Tracing in Spring Boot

### 4.1. Choosing a Tracer and Exporter

Spring Boot supports Micrometer Tracing with popular options:

| Tracer | Backend/Export | Typical Dependencies |
| --- | --- | --- |
| OpenZipkin Brave | Zipkin | `org.springframework.boot:spring-boot-starter-zipkin` |
| OpenTelemetry | OTLP Collector or compatible backend | OpenTelemetry starter for the matching Spring Boot line |

Example with Spring Boot 4.x and Brave/Zipkin:

```groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-actuator"
    implementation "org.springframework.boot:spring-boot-starter-zipkin"

    // If the application needs spans at application module boundaries:
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
}
```

Example with Spring Boot 4.x and OpenTelemetry/OTLP:

```groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-actuator"
    implementation "org.springframework.boot:spring-boot-starter-opentelemetry"

    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
}
```

For Spring Boot 3.5 or 3.x lines, OpenTelemetry dependencies typically include `micrometer-tracing-bridge-otel` and `opentelemetry-exporter-otlp` alongside Actuator; exporter configuration also differs between lines. Use the BOM and docs matching your project's Boot version, and do not mix Boot 4 starters into a Boot 3 application.

Spring Modulith Insight adds module instrumentation/Actuator support. It does not replace the tracer, exporter, and backend used to ship traces over the network.

### 4.2. Configuring Sampling and Propagation Format

Example configuration in `application.yml` for a development environment:

```yaml
spring:
  application:
    name: order-service

management:
  tracing:
    sampling:
      probability: 1.0
    propagation:
      consume:
        - W3C
        - B3
        - B3_MULTI
      produce:
        - W3C
```

Meaning:

- `spring.application.name` identifies the service in the backend.
- `sampling.probability: 1.0` requests sampling all requests in a test environment. Spring Boot defaults to sampling a portion of requests (10%) to avoid overloading backends.
- `propagation.consume` lists the formats the service **accepts** from incoming requests.
- `propagation.produce` lists the format the service **emits** when calling other services.

Current Spring Boot documentation defaults to consuming W3C, B3, and B3 multi-header, and producing W3C. Without special compatibility needs, you can keep the defaults. When you need a single format for both directions, the `management.tracing.propagation.type` property can override the two detailed lists; do not configure both in conflicting ways.

In production, pick sampling based on traffic and investigation goals. Header propagation can still happen even if a trace is not stored/exported; **absence of a trace in the backend does not by itself prove headers were not sent**.

## 5. Using Spring Boot-Managed HTTP Client Builders

This is the most important rule of this lesson:

> To propagate traces automatically over the network, inject builders auto-configured by Spring Boot: `RestTemplateBuilder`, `RestClient.Builder`, or `WebClient.Builder`. If you instantiate clients manually with `RestTemplate`, `RestClient.create()`, or `WebClient.create()`, automatic trace propagation will not work under default configuration.

Auto-configured builders receive the necessary instrumentation and customizers. Do not bypass these builders just for convenience when constructing a static client.

### 5.1. RestClient — The Imperative Choice

For Spring MVC applications or synchronous code, you can use `RestClient`:

```java
package com.example.shop.order;

import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class PaymentHttpClient {

    private final RestClient client;

    public PaymentHttpClient(RestClient.Builder builder) {
        this.client = builder
            .baseUrl("http://payment-service")
            .build();
    }

    public PaymentResponse authorize(PaymentRequest request) {
        return client.post()
            .uri("/payments/authorize")
            .body(request)
            .retrieve()
            .body(PaymentResponse.class);
    }
}
```

`RestClient.Builder` is injected from Spring Boot. When tracing/HTTP client observation is configured, requests to `payment-service` produce a client observation and inject trace context automatically. There is no need to call `tracer.currentSpan()` manually to attach headers.

### 5.2. WebClient — The Reactive Choice

For Spring WebFlux applications:

```java
package com.example.shop.order;

import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Component
public class PaymentWebClient {

    private final WebClient client;

    public PaymentWebClient(WebClient.Builder builder) {
        this.client = builder
            .baseUrl("http://payment-service")
            .build();
    }

    public Mono<PaymentResponse> authorize(PaymentRequest request) {
        return client.post()
            .uri("/payments/authorize")
            .bodyValue(request)
            .retrieve()
            .bodyToMono(PaymentResponse.class);
    }
}
```

`WebClient.Builder` is configured by Boot and uses observation suited to reactive execution. Do not replace it with `WebClient.create()` if you want automatic instrumentation/propagation.

### 5.3. RestTemplate — Legacy Applications

If a project still uses `RestTemplate`:

```java
package com.example.shop.order;

import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestTemplate;

@Component
public class LegacyPaymentClient {

    private final RestTemplate client;

    public LegacyPaymentClient(RestTemplateBuilder builder) {
        this.client = builder
            .rootUri("http://payment-service")
            .build();
    }

    public PaymentResponse authorize(PaymentRequest request) {
        return client.postForObject(
            "/payments/authorize",
            request,
            PaymentResponse.class
        );
    }
}
```

An auto-configured `RestTemplateBuilder` is what you should use. For new projects, Spring Boot currently recommends `RestClient` for imperative APIs; `RestTemplate` remains useful when maintaining legacy code.

## 6. Trace Flow from order-service to payment-service

Suppose there are two services:

- `order-service` receives `POST /orders`, processes the `order` module, and makes an HTTP call to payment.
- `payment-service` receives `POST /payments/authorize`, processing the `payment` module.

If both services have tracing enabled and the client uses an auto-configured builder, the trace can look like:

```text
Trace ID: T

order-service
└── HTTP server: POST /orders
    └── module order: OrderService.place()
        └── HTTP client: POST payment-service/payments/authorize
            └── payment-service
                └── HTTP server: POST /payments/authorize
                    └── module payment: PaymentService.authorize()
```

This is an illustrative diagram. Actual span names depend on framework version, HTTP route templates, and instrumentation.

What to confirm:

1. Spans across both services share the **same trace ID**.
2. `order-service`'s client span has its parent set to the active module span or server span.
3. `payment-service`'s server span has its parent pointing to the client span that sent the request.
4. The `payment` module span sits beneath `payment-service`'s server span.
5. Spans show sensible durations and statuses; HTTP errors or exceptions are recorded at the appropriate layer.

Client spans and server spans have different span IDs. W3C Trace Context sends the sender's span ID as the parent ID; it does not require both sides to share the same span ID.

## 7. Baggage: Carrying Business Context Data

Beyond trace ID/span ID, small pieces of contextual data may need to accompany a request, such as a processing region or sales channel. Micrometer Tracing supports **baggage**.

### 7.1. Creating Baggage with Tracer

Example inside a service:

```java
package com.example.shop.order;

import io.micrometer.tracing.BaggageInScope;
import io.micrometer.tracing.Tracer;
import org.springframework.stereotype.Component;

@Component
public class OrderWorkflow {

    private final Tracer tracer;
    private final PaymentHttpClient payment;

    public OrderWorkflow(Tracer tracer, PaymentHttpClient payment) {
        this.tracer = tracer;
        this.payment = payment;
    }

    public PaymentResponse authorize(PaymentRequest request) {
        try (BaggageInScope scope =
                tracer.createBaggageInScope("sales-channel", "partner")) {
            return payment.authorize(request);
        }
    }
}
```

Baggage lives within the scope of the execution block. When HTTP client instrumentation injects context, baggage can be forwarded depending on propagation format and configuration.

### 7.2. Differences Between W3C and B3

Spring Boot documents:

- When using **W3C propagation**, baggage is propagated over the network automatically.
- When using **B3 propagation**, baggage is not propagated over the network automatically in that way. You can configure `management.tracing.baggage.remote-fields` to declare fields to send as HTTP headers.

Example:

```yaml
management:
  tracing:
    baggage:
      remote-fields:
        - sales-channel
      correlation:
        fields:
          - sales-channel
```

`remote-fields` declares baggage to send externally; `correlation.fields` requests putting baggage into logging MDC to assist log correlation. If you want baggage turned into span tags, configure `management.tracing.baggage.tag-fields`.

Never put sensitive data such as access tokens, passwords, emails, card numbers, or business payloads into baggage. Baggage travels across multiple services and may be recorded in logs/traces; propagate only small, purposeful, governed fields.

## 8. W3C and B3: Ensuring Both Services Understand the Same Format

Services must have compatible configurations. For example:

| Service | Consume | Produce | Result |
| --- | --- | --- | --- |
| order-service | W3C, B3, B3_MULTI | W3C | Accepts multiple formats, sends W3C |
| payment-service | W3C, B3, B3_MULTI | W3C | Receives W3C from order |
| legacy-service | B3 | B3 | Understands only B3; needs gateway translation or matching config |

If `order-service` sends W3C while `payment-service` only consumes B3, `payment` will fail to join the existing trace and start a new one. When integrating legacy systems:

1. Identify the format the source service produces.
2. Identify the list of formats the target service consumes.
3. Choose a common format or use a gateway/bridge capable of translating.
4. Verify headers actually pass through load balancers, ingress, and service meshes.
5. Verify baggage separately because B3 trace context support does not imply automatic baggage transmission.

Do not send multiple sets of W3C/B3 headers simultaneously "just to be safe" without understanding service configurations and compatibility policies. Choose one clear propagation contract to avoid broken stitching or competing contexts.

## 9. When Clients Are Created Manually or Use Another Library

### 9.1. Why Manually Created Clients Do Not Auto-Propagate

Examples to avoid if expecting auto-instrumentation:

```java
// Does not use a Spring Boot auto-configured builder.
RestClient client = RestClient.create("http://payment-service");
```

Or:

```java
WebClient client = WebClient.create("http://payment-service");
```

Direct instantiation bypasses the customizers/instrumentation that Spring Boot attaches to builders. As a result, requests may lack client observations and fail to inject trace context.

### 9.2. When a Custom Client Is Unavoidable

If an HTTP library does not use a Spring Boot builder, integrate observation/tracing via the APIs supported by that library:

- Create a client observation around the request using `ObservationRegistry` or use matching framework-provided instrumentation/customizers.
- Use the Micrometer Tracing propagator to inject/extract context in the chosen format.
- Ensure the active span is open when sending the request and closed upon receiving the response/error.
- Test cancellation, timeouts, retries, and exceptions so the observation lifecycle never leaks.
- Do not hard-code `traceparent` or copy a trace ID into a custom header and treat it as standard distributed tracing.

For Spring Boot-supported HTTP clients, prefer auto-configured builders; implement manually only when there is a clear technical reason and verification tests.

## 10. Gateways, Proxies, and Security Boundaries

Trace context can only reach the target service if intermediaries do not drop or improperly alter headers. Check:

- Do reverse proxies, ingress controllers, and API gateways allow `traceparent` and `tracestate` headers through?
- If using B3, are `b3` or `X-B3-TraceId`, `X-B3-SpanId`, and `X-B3-Sampled` headers preserved properly?
- Are `baggage` or remote baggage headers bounded by policy?
- Does the gateway create its own span and forward updated context to upstream?

Never use trace IDs/baggage as authentication credentials or authorization grounds. External requests can carry client-forged trace context; treat it strictly as observability metadata, not trusted identity. On public ingress, consider context sanitization/acceptance policies and baggage size limits to prevent oversized headers.

## 11. Verifying Propagation End-to-End

### 11.1. Sending a Test Request

Call `order-service`:

```powershell
curl.exe -X POST http://localhost:8080/orders
```

`order-service` calls `payment-service` using the builder-injected client. Open the tracing backend and filter by service `order-service` and the request time window.

To test how a service accepts a known incoming context, you can pass a W3C header in a test environment:

```powershell
curl.exe -X POST http://localhost:8080/orders -H "traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
```

This is a synthetic trace context for testing. Never reuse a fixed trace ID in production.

### 11.2. What You Should See

| Checkpoint | Expected Result |
| --- | --- |
| Incoming request at order-service | Server span present with valid trace ID |
| Outgoing request to payment-service | Client span present; HTTP request carries matching trace context |
| Incoming request at payment-service | Server span uses the same trace ID, parent is client span |
| Module span at payment-service | Module API span sits inside the incoming request's trace |
| Logs on both services | Correlatable via trace ID/span ID if logging correlation is enabled |

Spans are not expected to share the same span ID. Every operation has its own span ID; the parent-child relationship is what you verify.

### 11.3. Testing in Spring Boot Tests

Spring Boot notes that tracing components responsible for **reporting/exporting** are not auto-configured in every `@SpringBootTest`. If an integration test requires real exporter/tracing reporting, use appropriate test tracing configuration (such as `@AutoConfigureTracing` in supported versions) or supply a dedicated test exporter/recorder.

A test that merely mocks `RestClient` can verify the endpoint call, but does not prove propagation headers are injected. To verify headers, use an HTTP test server or a client request interceptor/recorder at the right instrumentation layer, and assert:

1. The header is present when sending the request.
2. The trace ID matches the active context.
3. The parent span ID is the newly created client span.
4. Once the response/error completes, the client span closes and no context leaks into the next request.

## 12. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Each service shows a separate trace | Header not sent, incompatible format, or uninstrumented client | Use auto-configured builders; verify produce/consume |
| No client span | HTTP client observation disabled or manually created client | Check Actuator/tracing and client instantiation |
| Client span exists, server span missing | Downstream tracing disabled, header stripped by gateway, or wrong target | Check server instrumentation, ingress, and request headers |
| Server span starts a new trace | Downstream cannot extract incoming format or header invalid | Check W3C/B3 consume settings and header value |
| Trace missing despite proper propagation | Sampling dropped trace, or exporter/backend down | Check sampling, exporter endpoint, and backend |
| Baggage does not reach downstream | Using B3 without remote-fields config, or field unregistered | Check W3C/B3 and `management.tracing.baggage.remote-fields` |
| Trace ID exists, logs lack correlation ID | Logging pattern/MDC correlation or context propagation misconfigured | Inspect MDC and logging configuration |
| HTTP retries produce multiple spans | Each send is a separate attempt | Read retry spans and distinguish attempts from logical operations |
| Header lost behind gateway | Proxy drops or sanitizes header | Configure gateway to pass propagation headers |

A short flow:

```mermaid
flowchart TD
    A["Trace splits at HTTP boundary"] --> B{"Outgoing client span present?"}
    B -- "No" --> C["Check auto-configured client builder and tracing"]
    B -- "Yes" --> D{"Request carries trace header?"}
    D -- "No" --> E["Check propagation producer and custom client"]
    D -- "Yes" --> F{"Downstream consumes matching format?"}
    F -- "No" --> G["Align W3C/B3 or configure translation"]
    F -- "Yes" --> H["Check server instrumentation, sampling, and exporter"]
```

## 13. Hands-On Exercise

Perform this with two separate Spring Boot applications:

1. Create `order-service` with endpoint `POST /orders` and a client calling `payment-service`.
2. Create `payment-service` with endpoint `POST /payments/authorize`.
3. Add Actuator and a compatible tracer/exporter to both applications.
4. In `order-service`, inject Boot's auto-configured `RestClient.Builder` (or `WebClient.Builder`) to construct the client.
5. Set sampling to `1.0` locally and start a Zipkin/OTLP backend.
6. Send a request to `order-service`; verify the same trace ID spans the client span and `payment-service`'s server span.
7. Try instantiating a client via `RestClient.create()` in a test branch; compare to observe the difference when bypassing the auto-configured builder.
8. Try configuring order to produce W3C while payment consumes only B3; confirm the trace splits, then fix consume/produce compatibility.
9. Create baggage `sales-channel=partner` inside a scope and verify downstream delivery with W3C. Try B3 with `remote-fields` to see the difference.
10. Inspect gateway/proxy behavior and log correlation if traces only drop across a deployed environment.

Completion checklist:

- [ ] Distinguished propagation from export.
- [ ] Explained `traceparent`, `tracestate`, and `baggage`.
- [ ] Used the proper auto-configured HTTP client builder.
- [ ] Configured produce/consume for W3C and B3.
- [ ] Verified shared trace ID and proper span ID/parent span ID relationships.
- [ ] Understood how baggage differs between W3C and B3 in Spring Boot.
- [ ] Avoided hard-coding trace headers or using baggage for credentials.
- [ ] Checked sampling, gateways, exporters, and server instrumentation when traces split.
- [ ] Recognized that each HTTP retry can create a separate client attempt/span.

## 14. References

- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracers, sampling, automatic propagation via `RestTemplateBuilder`, `RestClient.Builder`, `WebClient.Builder`, baggage, and exporters.
- [Spring Boot 4.0 — Tracing](https://docs.spring.io/spring-boot/4.0/reference/actuator/tracing.html): propagation produce/consume settings, OTLP, and Zipkin.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html): injecting and using auto-configured builders for `RestClient` and `WebClient`.
- [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `management.tracing.propagation.*`, sampling, and baggage properties.
- [Micrometer Tracing — Reference](https://docs.micrometer.io/tracing/reference/): tracer API, propagation, and baggage.
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate` header specifications.
- [W3C — Baggage](https://www.w3.org/TR/baggage/): format for propagating baggage across services.
