# Micrometer Observation and Spring Boot-Configured Client Builders

An integration application calls `GET https://orders.partner.example/v1/orders/42`. When the partner returns `503`, a request times out, or latency spikes, operations teams need to answer: did the error occur inside the HTTP client or the adapter, how many requests failed, when did p95 latency rise, which trace does the request belong to, and which downstream is impacted? A `System.out.println` or hand-rolled stopwatch cannot answer all of this while preserving consistent context.

**Micrometer Observation** provides a contextual observation lifecycle: start, attach key-values, record errors, and stop. `ObservationHandler` implementations can translate this lifecycle into **metrics** (Micrometer `MeterRegistry`) and **tracing spans** (Micrometer Tracing), depending on dependencies and configuration. In Spring Boot, the idiomatic way to obtain consistent HTTP client instrumentation is to **inject the Boot-auto-configured builder**, rather than casually calling static builders or instantiating transports manually and forgetting `ObservationRegistry`.

This lesson belongs to the **Request Observability** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module scope covers reliable HTTP client design: URIs, headers, methods, responses, authentication, timeouts, retries, connection management, error handling, observability, and abnormal network testing. Content focuses on Spring Boot 3.x, Spring Framework 6.x, Micrometer Observation, `RestClient`, `WebClient`, `RestTemplate`, and differences from JDK `HttpClient`; version-dependent APIs are called out explicitly. No additional `SPECIAL_NOTE` applies.

## 1. The Problem: At Which Layer Is an Outbound Request Observed?

Consider a service `order-api` executing:

```text
incoming HTTP request
    -> authentication / authorization
    -> OrderService.getOrder(42)
        -> PartnerOrdersGateway
            -> RestClient / WebClient
                -> request factory / connector
                    -> TCP + TLS + HTTP
                        -> orders.partner.example
```

There are at least three independent observation types:

1. **Inbound server observation:** the server receives `GET /orders/42` from the caller; measures total inbound handling time.
2. **Outbound client observation:** the client sends `GET /v1/orders/{id}` to the partner; measures the HTTP client exchange and records status/error.
3. **Business/adapter observation:** logic calling the partner, decoding the response, retrying, falling back, combining multiple calls, or applying domain rules; its duration can exceed a single outbound attempt.

If a logical operation retries three times, there may be **three outbound HTTP observations** yet only **one operation-level observation**. Never conflate these two; if instrumenting both layers, use distinct observation names to prevent double counting.

### 1.1. Observation Differs from Logging

| Component | Provides | Does not solve by itself |
| --- | --- | --- |
| `ObservationRegistry` | Coordinates contexts and handlers | Does not guarantee exporting metrics/traces without handlers/exporters |
| `MeterRegistry` | Counters/timers/gauges/histograms | Does not provide distributed traces from metrics alone |
| Micrometer Tracing | Span/trace IDs, propagation, sampling | Does not guarantee exporter/backend works if unconfigured |
| Application logs | Controlled event messages | Does not auto-correlate without trace/span context |
| HTTP wire logs | Low-level HTTP data | Easily leaks tokens/bodies; does not replace metrics/tracing |

**An observation does not automatically mean a span is exported.** Handlers, tracer bridges, sampling, exporters, network, and backends all affect what telemetry ultimately appears.

### 1.2. Observation → Metrics/Tracing Flow

```mermaid
flowchart LR
    A["Boot-configured RestClient.Builder<br/>or WebClient.Builder"] --> B["HTTP client instrumentation"]
    B --> C["ObservationRegistry"]
    C --> D["Meter ObservationHandler"]
    C --> E["Tracing ObservationHandler"]
    D --> F["MeterRegistry<br/>Prometheus / OTLP / backend"]
    E --> G["Tracer bridge<br/>OpenTelemetry or Brave"]
    G --> H["Trace exporter<br/>collector / backend"]
    B --> I["RequestFactory / Connector"]
    I --> J["Remote service"]
```

This diagram is a conceptual model; it does not assert that both handlers are installed in every application. Without a tracing bridge/exporter you can have HTTP metrics without distributed traces; without an active meter handler or `MeterRegistry`, no measurements will be exported either.

## 2. Lifecycle of a Micrometer Observation

An observation typically transitions through:

```text
start
  -> add low-cardinality / high-cardinality key-values
  -> open scope (if current observation is needed)
  -> execute operation
  -> record error (if an exception occurs)
  -> close scope
  -> stop
```

`ObservationRegistry` forwards these events to registered handlers. For HTTP clients, Spring Framework instrumentation creates and finishes the observation corresponding to the HTTP exchange.

### 2.1. Low-Cardinality vs. High-Cardinality

| Key-value type | Appropriate examples | Where used |
| --- | --- | --- |
| Low cardinality | `method=GET`, `status=200`, `uri=/v1/orders/{id}`, `partner=orders` | Metric tags; may also be used in tracing |
| High cardinality | `order.id=42`, bounded-visibility request ID reviewed for privacy | Usually only attached to tracing when truly needed |
| Forbidden in telemetry | Raw `Authorization`, `Cookie`, API keys, queries with signed URLs, PII, raw payloads | Never use as metric tags, span attributes, or logs |

Metrics backends allocate a time series per label-value combination. Putting an order ID or full URL into a low-cardinality tag can grow time series per request, inflating cost and causing data loss. **Route templates instead of actual paths** is the safe default.

### 2.2. Observation Name Is Not a Fixed Dashboard Name

With Spring HTTP client instrumentation, the default observation name is typically `http.client.requests`, and a meter timer is derived from it if a meter handler is present. Depending on Boot, Framework, Micrometer, and exporter, the exported name may be normalized or unit-suffixed—for example, Prometheus usually exposes the `http_client_requests_seconds_*` family. Always verify the actual exported name before writing static alert rules.

An HTTP observation may carry low-cardinality tags like method, URI template, client name/host, status, outcome, and error. **Do not assume every tag is always present and identical across every version/transport**; status can be unknown when no HTTP response was received.

## 3. What Does a Spring Boot-Managed Client Builder Do?

Spring Boot provides builder beans and customizers to standardize HTTP client configuration. When an application injects a builder from the Spring context, Boot can apply observability settings and ecosystem defaults consistently:

- Wires `ObservationRegistry` and appropriate conventions into supported HTTP clients.
- Applies `RestClientCustomizer`, `WebClientCustomizer`, or `RestTemplateCustomizer` beans from the context.
- Coordinates message converters/codecs, SSL bundles, and HTTP transport/request factories according to Boot version and customizers.
- Lets clients share Boot-managed tracing/metrics rules.

This does not mean **every builder bean is automatically instrumented** across all versions or construction styles. What matters is whether the **actual instance in use** received the `ObservationRegistry` and instrumentation.

### 3.1. Client Creation Paths: Preferred vs. Easily Missed

| Creation style | Boot config inheritance | Risk |
| --- | --- | --- |
| Inject `RestClient.Builder`, call `build()` | Preferred in Spring Boot with RestClient auto-config | Still requires dependencies/registry/handlers |
| Inject `WebClient.Builder`, call `build()` | Preferred for reactive clients in Boot | Replacing connectors/filters can alter behavior |
| Inject `RestTemplateBuilder`, call `build()` | Preferred for legacy RestTemplate | `new RestTemplate()` elsewhere misses customizers |
| `RestClient.create()` | Bypasses Boot-managed builder customizers | May lack observation, timeouts, interceptors, SSL config |
| `RestClient.builder()` directly | Pure Framework static builder | Does not automatically include Boot-managed `ObservationRegistry` |
| `WebClient.create()` / `WebClient.builder()` directly | Pure Framework builder | Does not automatically receive Boot customizers |
| `new RestTemplate()` | Manually constructed instance | Does not automatically receive Boot instrumentation/customizers |
| JDK `HttpClient.newHttpClient()` | JDK transport, not a Spring builder | Does not automatically emit Micrometer HTTP client observations |

This compares **automatic receipt of Boot configuration**, not whether the options on the right are impossible to instrument: they can be manually configured with an explicit registry/convention and custom instrumentation where appropriate.

### 3.2. Version Scope

| Component | Lesson scope |
| --- | --- |
| Spring Boot 3.x | Based on Micrometer Observation; verify your exact project version |
| Spring Framework 6.x | `WebClient`, `RestTemplate`, HTTP observation APIs |
| Spring Framework 6.1+ / Boot 3.2+ | `RestClient` and Boot auto-configured `RestClient` builder |
| Reactor Netty | Common `WebClient` transport with its own metrics when configured |
| Spring Boot 4.x | Package names/auto-config details may differ; do not copy Boot 3 config mechanically |

When using Spring Boot BOM/dependency management, avoid pinning mismatched Micrometer/Tracing/Framework versions individually. Code below illustrates Boot 3.2+; verify exact APIs in your project where versions differ.

## 4. Minimal Observability Dependencies and Configuration

With Spring Boot 3.x, typically add the corresponding HTTP starter, Actuator, and metrics registry/exporter according to your target backend.

### 4.1. Maven: Blocking `RestClient` or `RestTemplate`

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
```

For reactive `WebClient`, use `spring-boot-starter-webflux` accordingly. If an app uses both blocking and reactive stacks, choose the right threading model at the call site—never insert `.block()` on a Reactor event loop just to unify examples.

### 4.2. If Distributed Tracing Is Needed

```xml
<dependencies>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
```

This is one **Micrometer Tracing + OpenTelemetry** option for Boot 3.x. Other tracing bridges or exporters can be used per organizational standards; avoid stacking multiple tracers/exporters/agents without checking for double instrumentation. Having Actuator does not mean a tracing backend receives spans automatically: you must configure sampling, exporter endpoints, and verify connectivity.

### 4.3. Illustrative `application.yml`

```yaml
partners:
  orders:
    base-url: https://orders.partner.example

management:
  tracing:
    sampling:
      probability: 0.1
  endpoints:
    web:
      exposure:
        include: health, info, prometheus
```

`management.tracing.sampling.probability` is an example sampling rate (10%); in integration tests you can raise it to 1.0 for deterministic verification where appropriate. Do not expose `/actuator/prometheus` unauthenticated to the public Internet; restrict access to authorized collectors/scrapers only.

Properties for trace exporters/OTLP vary by Boot version and backend. Do not assume the snippet above automatically configures an external cluster endpoint. Verify exporter logs, sampling, and traces in your real observability backend.

## 5. `RestClient`: Using the Boot-Injected `RestClient.Builder`

### 5.1. Per-Partner Bean, Base URL, and URI Template

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
class OrdersRestClientConfiguration {

    @Bean("ordersRestClient")
    RestClient ordersRestClient(
            RestClient.Builder builder,
            @Value("${partners.orders.base-url}") String baseUrl) {
        return builder
            .baseUrl(baseUrl)
            .defaultHeader(
                HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
            .build();
    }
}
```

This builder is **injected by Spring Boot**. You do not manually instantiate `ObservationRegistry` in this bean when Boot instrumentation is properly configured. With multiple partner clients, define separate beans with explicit base URLs, auth contexts, timeouts, and SSL settings. If a single builder instance is reused to build multiple clients, use `builder.clone()` (where supported) or obtain independent builders so partner A's state does not leak to partner B.

Never attach a shared default `Authorization` header across all users/tenants. If tokens depend on the caller, supply them per request after verifying URI and credential scope; never log secrets via interceptors.

### 5.2. Service Receiving the Configured Client

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class OrdersGateway {
    private final RestClient client;

    public OrdersGateway(
            @Qualifier("ordersRestClient") RestClient client) {
        this.client = client;
    }

    public String fetchOrder(String id) {
        return client.get()
            .uri("/v1/orders/{id}", id)
            .retrieve()
            .body(String.class);
    }
}
```

**Key point:** `.uri("/v1/orders/{id}", id)` preserves the **URI template** so instrumentation can use route pattern `/v1/orders/{id}` as a low-cardinality tag instead of the expanded ID `/v1/orders/42`. Actual convention behavior depends on Spring version and URI construction; if the `uri` tag turns into the concrete path, fix URI construction or the convention rather than just “lowering sampling”.

### 5.3. Direct Builder Pitfall

```java
// Can bypass Boot customizers and ObservationRegistry:
RestClient unconfigured = RestClient.create(
    "https://orders.partner.example");

// Recommended in Spring Boot:
@Bean
RestClient configured(RestClient.Builder bootBuilder) {
    return bootBuilder
        .baseUrl("https://orders.partner.example")
        .build();
}
```

Calling `RestClient.create()` is not wrong for every use case, but do not expect it to inherit all Boot-managed observability, timeouts, SSL bundles, and customizers. If you must construct a builder manually, apply `ObservationRegistry` and the corresponding settings explicitly.

## 6. `WebClient`: Observation in a Reactive Pipeline

### 6.1. `WebClient` Bean with Boot-Managed Builder

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration(proxyBeanMethods = false)
class OrdersWebClientConfiguration {

    @Bean("ordersWebClient")
    WebClient ordersWebClient(
            WebClient.Builder builder,
            @Value("${partners.orders.base-url}") String baseUrl) {
        return builder.baseUrl(baseUrl).build();
    }
}
```

In Boot 3.x, the Boot-provided `WebClient.Builder` is typically registered with prototype semantics so injection points do not accidentally share mutable builder state; verify actual version behavior if you define custom builder beans. Once built, `WebClient` can be safely reused across calls as an immutable client, while per-request headers/URIs/bodies are specified at each call site.

### 6.2. Returning `Mono` and Preserving Trace Context

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public class ReactiveOrdersGateway {
    private final WebClient client;

    public ReactiveOrdersGateway(
            @Qualifier("ordersWebClient") WebClient client) {
        this.client = client;
    }

    public Mono<String> fetchOrder(String id) {
        return client.get()
            .uri("/v1/orders/{id}", id)
            .retrieve()
            .bodyToMono(String.class);
    }
}
```

`Mono` describes a request that executes when subscribed to—it does not mean I/O has happened when `fetchOrder()` returns. Instrumentation/observation must be evaluated along the actual subscribe/terminate path. Calling `subscribe()` manually and discarding the publisher, cancelling, or running outside Reactor context can produce unexpected trace propagation.

**Do not block the event loop.** When a reactive application calls `WebClient`, return `Mono`/`Flux` upward for composition; only call `block()` at an intentionally designed blocking boundary.

### 6.3. Avoiding Losing Boot Config When Customizing the Connector

When replacing the connector:

```java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
    .responseTimeout(java.time.Duration.ofSeconds(5));

WebClient custom = bootBuilder
    .clientConnector(new ReactorClientHttpConnector(netty))
    .baseUrl("https://orders.partner.example")
    .build();
```

This example swaps the network connector on the **Boot-injected builder**, so customizers already applied to the builder have a chance to remain intact. However, swapping the connector can alter proxy, TLS, pool, wire metrics, and Netty-layer tracing behavior; verify in practice. Never create a fresh `WebClient.builder()` inside a bean and assume it inherited Boot configuration.

## 7. `RestTemplate`: Legacy Applications Can Still Use Observation

`RestTemplate` is a common blocking HTTP client in older Spring systems. With Spring Boot 3.x, inject `RestTemplateBuilder` rather than calling `new RestTemplate()` so customizers/observation configuration are applied.

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
class OrdersLegacyClientConfig {

    @Bean("ordersRestTemplate")
    RestTemplate ordersRestTemplate(
            RestTemplateBuilder builder,
            @Value("${partners.orders.base-url}") String baseUrl) {
        return builder
            .rootUri(baseUrl)
            .build();
    }
}
```

Call site:

```java
String body = ordersRestTemplate.getForObject(
    "/v1/orders/{id}", String.class, orderId);
```

`rootUri` is a convenience on `RestTemplateBuilder` for relative calls; if an absolute URL is passed at the call site, it may no longer route via `rootUri` as expected. Always enforce an origin allowlist and credential scope, especially if one `RestTemplate` serves multiple upstreams. In Spring Framework 6, `RestTemplate` can have `ObservationRegistry` set at the Framework level, though Boot's preferred path is via the configured builder.

### 7.1. Comparing Clients Within Observation Scope

| Client | Synchronous/reactive | Configuration point | When observation starts/stops |
| --- | --- | --- | --- |
| `RestClient` | Blocking | Boot-managed `RestClient.Builder` | Per Framework instrumentation HTTP exchange |
| `RestTemplate` | Blocking | Boot-managed `RestTemplateBuilder` | Per Framework instrumentation HTTP exchange |
| `WebClient` | Reactive | Boot-managed `WebClient.Builder` | Per subscription/client exchange lifecycle |
| JDK `HttpClient` | Blocking/async | JDK builder, not a Spring Boot builder | Does not emit Spring HTTP client observations automatically |
| Direct OkHttp/Apache HC5 | Depends on API | Own builder/interceptor/handler | Only if corresponding instrumentation is integrated |

**Key lesson:** metrics/tracing belong to **the actual instrumented API/transport**, not simply a library's presence on the dependency tree. An app may send 80% of requests via `RestClient` and 20% via a JDK `HttpClient` SDK; Spring client metrics dashboards will miss that 20% unless the SDK is instrumented.

## 8. Manual `ObservationRegistry`: Knowing How to Wire Without a Boot Builder

If you have a specific reason to construct clients from Framework APIs, you can attach `ObservationRegistry` explicitly:

```java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.web.client.RestClient;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.client.RestTemplate;

RestClient manualBlocking(
        ObservationRegistry registry, String baseUrl) {
    return RestClient.builder()
        .observationRegistry(registry)
        .baseUrl(baseUrl)
        .build();
}

WebClient manualReactive(
        ObservationRegistry registry, String baseUrl) {
    return WebClient.builder()
        .observationRegistry(registry)
        .baseUrl(baseUrl)
        .build();
}

RestTemplate manualLegacy(ObservationRegistry registry) {
    RestTemplate template = new RestTemplate();
    template.setObservationRegistry(registry);
    return template;
}
```

This is **manual registry wiring**, not fully equivalent to Boot-managed builders: request factories, codecs, SSL/trust, proxies, timeouts, custom conventions, tracing integration, and other customizers may still be missing. Do not confuse `ObservationRegistry.create()` inside a service bean with the Boot-provided application registry; creating a fresh registry with no handlers lets code mark observations without emitting expected timers or spans.

### 8.1. Why Should You Not Arbitrarily Declare a Builder Bean?

```java
// Anti-pattern if the team assumes this bean receives Boot customization:
@Bean
RestClient.Builder rawBuilder() {
    return RestClient.builder();
}
```

A user-defined builder bean can cause auto-configuration to back off or produce a builder different from the Boot-configured one. Verify behavior for your exact version. If you need custom builder-wide settings, use Boot-supported customizers or the version's builder configurers, and test actual observability.

### 8.2. Customizing at the Right Layer Instead of Replacing the Builder

Spring Boot 3.2+ example:

```java
import org.springframework.boot.web.client.RestClientCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.util.concurrent.atomic.AtomicLong;

@Configuration(proxyBeanMethods = false)
class ClientCustomization {
    @Bean
    RestClientCustomizer partnerUserAgentCustomizer() {
        return builder -> builder
            .defaultHeader("User-Agent", "integration-client/1");
    }
}
```

Boot applies customizers to Boot-managed `RestClient` builders. Do not add an interceptor creating parallel HTTP timing if Boot already instruments the client; that causes duplicate measurements. For tracing auth headers, never add a filter logging all request headers; use redaction/allowlists.

## 9. URI Templates and Cardinality: Lifeblood of HTTP Metrics

Suppose a service executes:

```java
// Prefer: keeps template:
client.get().uri("/v1/orders/{id}", orderId).retrieve()
    .body(String.class);

// Cardinality and route-tracking risk:
client.get().uri("/v1/orders/" + orderId).retrieve()
    .body(String.class);
```

In the first case, the Framework can record the route template; in the second, it only sees an already-expanded URI and does not know the placeholder. Depending on the observation convention/transport, `uri` may become `UNKNOWN` or the concrete path. Do not assume concatenation always creates ID tags; **measure in practice** and fix at the URI builder or convention.

### 9.1. Standardized Low-Cardinality Tag Examples

| Illustrative tag name | Recommended values | Avoid using |
| --- | --- | --- |
| `method` | `GET`, `POST`, `PUT`, `DELETE` | Body/ID or arbitrary custom methods |
| `uri` | `/v1/orders/{id}` | `/v1/orders/836421` |
| `status` | `200`, `404`, `503` or fixed category | Entire error message |
| `outcome` | `SUCCESS`, `CLIENT_ERROR`, `SERVER_ERROR`, `UNKNOWN` | JSON body |
| `client.name` / `partner` | Registered partner name, e.g. `orders` | User-supplied hostnames, arbitrary URLs |
| `error` | Finite error class/category | Exception message containing URI/token |
| `retry.attempt` | Small bounded number, only in tracing if needed | High-cardinality per-attempt ID |

Tag names in the table are **illustrative**; some are Spring HTTP client conventions, while others are app-defined. Do not assume `retry.attempt` exists out of the box on metrics. Stable partner names are often more useful than dynamic host tags.

### 9.2. Cardinality Formula

If a meter has:

- 5 methods,
- 30 URI templates,
- 8 status buckets/codes,
- 12 partners,

then the theoretical maximum number of combinations is:

\[
5\times 30\times 8\times 12 = 14\,400
\]

Adding `user.id` across 100,000 users raises the theoretical series count to `1,440,000,000` — not every combination will appear, yet it illustrates how **a single unbounded tag can break a metrics backend**. Be especially cautious with user-supplied `Host` values and full paths/queries.

### 9.3. When a URI Template Is Unavailable

You can:

1. Use URI template APIs instead of string concatenation.
2. Keep route template metadata at the adapter, rather than blindly tagging from the raw path.
3. Customize `ClientRequestObservationConvention` per your Framework version's API to map routes against an allowlist.
4. Use a finite fallback alias like `uri=unknown` or `uri=partner-orders` when a route is unrecognized.

Do not map routes with complex regexes over sensitive data and treat that as authorization; conventions only format telemetry and never replace URL validation.

## 10. HTTP Responses, Exceptions, and Business Failures

An HTTP client exchange can end with:

| Situation | HTTP status? | What does HTTP client observation see? | Adapter should supplement |
| --- | --- | --- | --- |
| `200`, valid body | Yes | Method, route, status, duration | Domain result if needed |
| `404` | Yes | 404, outcome/client error | Mapped business not-found |
| `429` + `Retry-After` | Yes | 429, duration | Retry budget, rate-limit events |
| `500/503` | Yes | Status, server error category | Retry decision, circuit breaker |
| DNS failure | No | Exception, usually no real HTTP status | `dns/connect` stage if measurable |
| TCP connect timeout/refused | No | Transport exception, unknown status | Network failure reason |
| TLS handshake/certificate failure | No | Exception, no origin HTTP status | TLS configuration/peer category |
| Read timeout/reset | May lack status or have headers | Error + duration per lifecycle | Uncertain outcome, replay safety |
| JSON deserialization failure after body | HTTP status may be 200 | Depends on observation stop point; may miss deserialize error | Domain decode observation |
| Caller cancels in reactive chain | Possibly not | Cancellation, lifecycle depends on Framework version | Cancellation counter and caller budget |

**No response ≠ HTTP 500.** When DNS/connect/TLS fails, do not assign `status=500` as if the server responded; use the convention's network/unknown status category. If a framework emits values such as `IO_ERROR`, `UNKNOWN`, or `CLIENT_ERROR`, dashboards must align with the actual labels of the deployed version.

### 10.1. HTTP Status and Exception Are Not Identical

With `RestClient.retrieve()`, HTTP `4xx`/`5xx` responses are usually mapped to response exceptions under default status handling, even though an HTTP response reached the client. Whether a status sets the `error` tag or only updates `status/outcome` depends on instrumentation and the call path. You can also customize `onStatus` to map responses into domain exceptions.

Do not rely solely on a single `error` label to compute HTTP 5xx rates. Dashboards should separate:

- HTTP status-based error rate.
- Transport exception rate.
- Application decode/domain error rate.
- Retry/fallback outcomes.

### 10.2. Time Measurement Has Limits

The `http.client.requests` timer measures the lifecycle as defined by client instrumentation. By default it does not break out:

- DNS lookup.
- Pool acquisition/wait.
- TCP connect.
- TLS handshake.
- Time to first byte.
- Reading an entire streaming body.

Some transports/Frameworks offer extra events/metrics for these phases. Especially when using streaming `Flux` or deferred body consumption, when the HTTP observation stops can differ from `time to fully consume body`. Verify lifecycle behavior in your exact version and create an operation-level observation when end-to-end timing is required.

## 11. Retries, Fallbacks, and Traces: One Operation Is Not One Attempt

Example `GET /orders/{id}` hitting `503` and succeeding on retry:

```mermaid
sequenceDiagram
    participant S as OrderService
    participant A as Adapter + retry policy
    participant P as Partner HTTP
    S->>A: getOrder(42)
    Note over S,A: logical operation observation
    A->>P: GET /v1/orders/42 attempt 1
    P-->>A: 503 Service Unavailable
    Note over A: backoff + retry budget
    A->>P: GET /v1/orders/42 attempt 2
    P-->>A: 200 OK
    A-->>S: OrderDto
    Note over S,A: operation success, 2 HTTP attempts
```

If the HTTP client is instrumented, there are usually **two outbound exchanges**; the business operation succeeds even though the first attempt returned a server error. Measuring only operation success hides 503s and retry amplification. Measuring only HTTP 503s understates actual business availability. You need both:

| Signal | Meaning |
| --- | --- |
| `http.client.requests` | Count/timing/status of each HTTP attempt through the client |
| `partner.operation.duration` | Total logical time including backoff/retry/decode |
| `partner.retry.total` | Retry attempts by partner/reason |
| `partner.operation.outcome` | Success/fail/cancel after all retries |
| `partner.circuit.state` | Circuit breaker state if used |

The `partner.*` names are **suggested custom metrics**, not Boot defaults. Never double-count an HTTP exchange if retries exist across Feign, HTTP transport, Spring Retry, and Resilience4j simultaneously. Identify the exact layer executing retries and which attempts emit real HTTP requests.

### 11.1. Retries and Idempotency Connect to Observability

A timed-out payment POST may already have committed upstream. Tracing can show timeout/cancellation, yet cannot prove the operation rolled back. Never retry a POST solely because a `timeout` metric rises; you need a stable idempotency key, replayable body, business reconciliation, and total deadline.

### 11.2. Separate Logical Operation Timeout from HTTP Attempt Timeout

If an operation has a 2-second budget while each HTTP attempt has a 5-second timeout, retries can blow past the budget. Observe:

- `operation.deadline_exceeded`.
- `attempt.timeout`.
- `retry.backoff.duration`.
- `cancel.reason`.

Never use trace ID as a low-cardinality metric label; trace IDs are for correlation in tracing/logs, not timer dimensions.

## 12. Distributed Tracing and Propagation Through HTTP Clients

An inbound request can produce a trace:

```text
Trace X
  Span A: SERVER GET /orders/{id}
    Span B: CLIENT GET orders.partner.example/v1/orders/{id}
      Span C: remote server (if partner propagates and instruments)
```

In systems with Micrometer Tracing and a suitable bridge, client instrumentation can inject context propagation headers such as `traceparent` and `tracestate` (W3C Trace Context) onto outbound requests; configuration can choose another propagation format depending on tracer/Boot version. The partner only connects spans into the same trace if it accepts and propagates compatible context.

### 12.1. Conditions for Cross-Service Traces

1. The HTTP client actually uses the Boot-configured builder or equivalent manual instrumentation.
2. The application has a valid `ObservationRegistry` and tracer/handler.
3. The sampling policy allows recording/exporting the span; sampled-out traces will not appear.
4. HTTP headers reach the destination host; proxies/security policies do not strip them unexpectedly.
5. Reactive/async thread contexts propagate through proper APIs/integrations.
6. The collector/exporter/backend receives spans and displays service names correctly.

If a server-side trace exists without a client span, inspect the builder first. If a client span exists without a remote server span, check remote instrumentation, propagation, and sampling; **do not conclude the request was never sent**.

### 12.2. How Async Boundaries Lose Context

Example:

```java
CompletableFuture.supplyAsync(() -> gateway.fetchOrder("42"));
```

Using a manually created executor without context propagation integration means worker threads may lack the original request's current observation/trace context. The HTTP client still calls upstream, yet the span may become a new root or miss its parent. With Reactor, context lives in the Reactor Context rather than unconditionally in `ThreadLocal` across `publishOn`/`subscribeOn`.

In production applications, configure Micrometer Context Propagation and use executors/task decorators or Reactor integration matching your Spring Boot/Reactor version; test end-to-end across real async paths. Never copy trace IDs manually into `ThreadLocal` without guaranteed cleanup.

### 12.3. Baggage and Sensitive Information

Trace propagation headers are not a secure transport for secrets. Never place `Authorization`, tokens, cookies, emails, addresses, identifying user IDs, or raw request bodies into `baggage`. Baggage can traverse multiple services and end up in partner span attributes or logs.

When crossing external trust boundaries, decide:

- Whether `traceparent`/`tracestate` propagation is permitted.
- Whether certain baggage fields must be dropped or allowlisted.
- Whether per-partner/per-tenant policies apply.
- Ensure custom interceptors cannot overwrite security headers or allow trace spoofing.

## 13. Do Not Confuse HTTP Observations with Connection-Pool Metrics

A slow HTTP request may be waiting on a pool slot, DNS, TLS, or server processing. `http.client.requests` is only a high-level vantage point; many transports expose their own metrics:

| Layer | Signals to watch | Meaning |
| --- | --- | --- |
| HTTP request observation | attempts, duration, status/error | Client-side end-to-end outcome |
| Connection pool | active/idle/pending/acquire wait | Is there client resource contention? |
| TCP connect | latency/errors | Route/connectivity |
| TLS handshake | latency/failures | Truststore/cert/SNI/mTLS |
| DNS | resolution latency/failures | DNS/proxy behavior |
| Reactor Netty event loop | pending tasks, event-loop saturation | Is the reactive client thread-blocked? |
| Retry/bulkhead | in-flight, rejected, retry attempts | Is load being amplified? |

Spring Boot HTTP observations **do not guarantee** all pool/Netty/Apache/JDK metrics are present. Enable underlying transport metrics explicitly and bound tags. If using native Netty instrumentation alongside Micrometer Tracing and the OpenTelemetry Java agent, check whether two spans are emitted for a single HTTP request.

### 13.1. Layered Dashboard

A reliable outbound dashboard should include at least:

1. Request rate by partner, method, route template.
2. Error rate by HTTP status class and transport exceptions.
3. p50/p95/p99 latency by route/partner against SLO.
4. Retry attempts and logical operation success/failure.
5. Pool acquisition wait/pending connections and saturation.
6. Tracing exemplars or trace links for latency/error spikes.

Never use `http.client.requests` p95 alone to declare downstream processing slow without checking client pool and network signals.

## 14. Creating Business-Layer Observations Without Double-Counting HTTP

Spring already observes HTTP exchanges; sometimes you need an observation for the **logical operation** spanning token lookup, retries, backoff, and decoding. Never create another observation named `http.client.requests` around `RestClient` — that can double-count timers or produce two client spans for the same attempt.

### 14.1. Manual Adapter-Layer Observation Example

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
public class ObservedOrdersAdapter {
    private final ObservationRegistry observations;
    private final OrdersGateway gateway;

    public ObservedOrdersAdapter(
            ObservationRegistry observations,
            OrdersGateway gateway) {
        this.observations = observations;
        this.gateway = gateway;
    }

    public String getOrder(String id) {
        Observation operation = Observation
            .createNotStarted("partner.orders.operation", observations)
            .lowCardinalityKeyValue("partner", "orders")
            .lowCardinalityKeyValue("operation", "get-order")
            .start();

        try (Observation.Scope ignored = operation.openScope()) {
            return gateway.fetchOrder(id);
        } catch (RuntimeException | Error failure) {
            operation.error(failure);
            throw failure;
        } finally {
            operation.stop();
        }
    }
}
```

`Observation.Scope` makes the operation the current observation on the active thread, assuming appropriate handlers/context-propagation are present. `stop()` resides in `finally` so timers are not missed when an HTTP call throws. `Error` is rethrown, not swallowed. Never pass `id` into `lowCardinalityKeyValue`; if you need ID traceability, use a governed tracing attribute or controlled log field, never metric tags.

This example is a synchronous adapter. **Do not copy the exact same `try/finally` directly around *creating* a `Mono`**: the `Mono` typically executes after the method returns, so the observation would `stop()` before I/O begins. Reactive operations need lifecycles scoped to subscription/completion/cancellation and version-appropriate Reactor context propagation, or built-in/Observation-aware Reactor integrations.

### 14.2. When to Create a Custom Observation?

| Use case | Should create? | Should name differ from HTTP observation? |
| --- | --- | --- |
| Single already-instrumented outbound `RestClient.get()` | Usually no | Do not create a duplicate HTTP observation |
| Partner call + retry + decode + fallback | Maybe | Yes, use `partner.orders.operation` |
| Calling two partners and merging responses | Maybe | Yes, one observation for the composite operation |
| Manually built JDK `HttpClient` without HTTP instrumentation | Yes, if needed | Use client-specific name or custom HTTP observation with clear convention |
| Per-response status logging | Not necessarily | Use structured logging in policy; do not register a new meter per status |

If manual instrumentation is needed for JDK `HttpClient`, align start/stop with the actual HTTP call, record status/exception, and ensure no double counting alongside a Java agent or instrumented wrapper.

## 15. Testing Metrics: MockWebServer + Micrometer `ObservationRegistry`

A trustworthy test must **send requests through a real HTTP client**, not merely mock `OrdersGateway`. This example uses `MockWebServer`, Spring Framework 6.1+ `RestClient`, and Micrometer `SimpleMeterRegistry`. The test wires a dedicated meter observation handler to the registry so it does not depend on Actuator auto-configuration in a unit/integration test.

### 15.1. HTTP GET Produces Timer `http.client.requests`

```java
import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class RestClientObservationTest {
    @Test
    void restClientRegistersHttpTimerWhenRegistryHasMeterHandler()
            throws Exception {
        try (SimpleMeterRegistry meters = new SimpleMeterRegistry()) {
            ObservationRegistry observations =
                ObservationRegistry.create();
            observations.observationConfig().observationHandler(
                new DefaultMeterObservationHandler(meters));

            MockWebServer upstream = new MockWebServer();
            upstream.enqueue(
                new MockResponse().setResponseCode(200)
                    .setBody("{\"orderId\":\"42\"}"));
            upstream.start();

            try {
                RestClient client = RestClient.builder()
                    .baseUrl(upstream.url("/").toString())
                    .observationRegistry(observations)
                    .build();

                String body = client.get()
                    .uri("/v1/orders/{id}", "42")
                    .retrieve()
                    .body(String.class);

                assertNotNull(body);
                assertTrue(body.contains("42"));
                assertEquals(1, upstream.getRequestCount());

                Timer timer = meters.find("http.client.requests")
                    .tag("method", "GET")
                    .timer();
                assertNotNull(timer,
                    "Expected HTTP client timer from observation");
                assertEquals(1L, timer.count());
            } finally {
                upstream.shutdown();
            }
        }
    }
}
```

**This test proves** that when the registry has a meter handler and `RestClient` is wired with that registry, an HTTP request generates a timer. It **does not prove** Boot auto-configured the builder in the real app. In a Boot integration test, inject `RestClient.Builder` from the Spring context, make the same HTTP call to `MockWebServer`, and verify the timer on the Boot-managed `MeterRegistry`.

The metric name `http.client.requests` and `method=GET` reflect defaults in the corresponding Spring 6/Micrometer stack; if using a custom convention/version, assert against the actual convention rather than altering production code to fit a test.

### 15.2. Testing the Boot-Injected Builder Bean

Integration-test *skeleton* with Spring Boot 3.2+:

```java
import static org.junit.jupiter.api.Assertions.*;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.client.RestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
class BootManagedRestClientObservationIT {
    @Autowired RestClient.Builder bootBuilder;
    @Autowired MeterRegistry meters;
    @Autowired ObservationRegistry observations;

    @Test
    void injectedBuilderProducesObservedRequest() throws Exception {
        assertNotNull(observations);
        MockWebServer partner = new MockWebServer();
        partner.enqueue(
            new MockResponse().setBody("{\"ok\":true}"));
        partner.start();

        try {
            RestClient client = bootBuilder
                .baseUrl(partner.url("/").toString())
                .build();

            String response = client.get()
                .uri("/v1/orders/{id}", "42")
                .retrieve()
                .body(String.class);

            assertTrue(response.contains("true"));
            assertEquals(1, partner.getRequestCount());
            assertNotNull(
                meters.find("http.client.requests")
                    .tag("method", "GET")
                    .timer());
        } finally {
            partner.shutdown();
        }
    }
}
```

For this test to be meaningful, **the test context must include Actuator starter and a real `MeterRegistry`** (such as `SimpleMeterRegistry`/Prometheus) without disabling client observations via configuration. If run in a `@SpringBootTest` project lacking auto-configured `RestClient.Builder`, injection will fail—signaling missing dependencies or a Boot version mismatch. `MockWebServer` binds a local socket and does not call real partners. Do not treat the skeleton code above as an already-executed test from this lesson.

### 15.3. Testing Response Errors and Transport Errors Separately

```java
import static org.junit.jupiter.api.Assertions.*;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

class RestClientErrorPathTest {
    @Test
    void recordsHttp503AsResponseNotAsMissingHttpStatus()
            throws Exception {
        MockWebServer partner = new MockWebServer();
        partner.enqueue(
            new MockResponse().setResponseCode(503)
                .setBody("temporary outage"));
        partner.start();
        try {
            RestClient client = RestClient.builder()
                .baseUrl(partner.url("/").toString())
                .build();

            RestClientResponseException error = assertThrows(
                RestClientResponseException.class,
                () -> client.get().uri("/v1/orders/{id}", "42")
                    .retrieve().body(String.class));

            assertEquals(503, error.getStatusCode().value());
            assertEquals(1, partner.getRequestCount());
        } finally {
            partner.shutdown();
        }
    }
}
```

This test verifies **HTTP status mapping**, not metrics since no registry/handler is attached. To test observations, attach the registry/handler as in Section 15.1 and assert `status` or `outcome` matching your version. Add separate tests for connection refused, stalled body, TLS failure, and caller cancellation: those failures may **have no** HTTP status.

## 16. Testing Tracing and Propagation

In a tracing integration test, checking spans inside an in-memory tracer alone is insufficient if you need to prove headers reach the partner. Use `MockWebServer` to capture the actual request:

1. Start an inbound/root observation or send a request to an embedded server so a parent span exists.
2. Call the partner using the **Boot-managed** `RestClient.Builder` or `WebClient.Builder`.
3. On upstream `RecordedRequest`, verify presence of `traceparent` (or your configured propagation format), without assuming every system uses W3C.
4. Verify the client span has the right parent trace when tracer/sampling permit.
5. Dispatch an outbound request across an async boundary/`publishOn` to confirm context does not drop.
6. Verify no `Authorization`, `Cookie`, or PII appears in baggage/span attributes.
7. If a trace exporter is used, verify traces reach a local collector/backend without requiring tests to hit an external SaaS.

### 16.1. How Sampling Causes Flaky Tests

If sampling probability is `0.1`, roughly 90% of traces will not be exported per policy (this is statistical expectation, not strictly 1 trace every 10 requests). Tests should not assert “a span always appears in the backend” under this sampling rate. Use a test tracer/collector with 100% sampling in the test context, or test propagation/instrumentation before the exporter.

### 16.2. Outbound Headers Can Be Altered by Filters or Proxies

Correct outbound client instrumentation in code does not guarantee the upstream receives context: custom interceptors, API gateways, proxies, or security rules may strip headers. Separate:

- **Span creation** in-process.
- **Header injection** on outbound requests.
- **Transport delivery** to upstream.
- **Upstream extraction** and sampling.
- **Exporter delivery** to the tracing backend.

Do not assume a missing downstream span automatically means `RestClient` is uninstrumented; isolate each step.

## 17. Test Matrix by Layer and Client Type

| Scenario | Key assertion |
| --- | --- |
| `RestClient` via Boot-managed builder | One HTTP request emits timer/span when handlers configured |
| `RestClient` via pure Framework builder | Lacks Boot config unless registry wired manually |
| `WebClient` via Boot-managed builder | Subscription runs → HTTP client observation |
| `WebClient` `Mono` created but unsubscribed | Zero outbound HTTP requests |
| `RestTemplate` via Boot-managed builder | Instrumented in supported Boot versions |
| Direct JDK `HttpClient` | Not automatically included in Spring HTTP client metrics |
| GET with URI template | Metric URI tag is bounded, contains no order ID |
| GET with concatenated path | Detects tag cardinality issue / missing route pattern |
| 200 success | Appropriate HTTP status/timer and business outcome |
| 404/503 response | Has HTTP response status, distinct from network failure |
| DNS/connect/TLS error | Does not fabricate 500; records exception category |
| Deserialization fail after 200 | Adapter-level error recorded separately if needed |
| Retry GET 503 → 200 | HTTP attempt count vs. single logical operation distinguished |
| Circuit breaker rejects before HTTP | No fake HTTP attempt; operation marked rejected |
| Cancellation in Reactor | Stops I/O per transport and records cancellation per policy |
| Async executor not propagating context | Test detects broken parent trace |
| Redaction | No Bearer token/cookie/body in logs/tags/baggage |
| User-supplied dynamic host/URL | Metrics do not spawn unbounded host labels |
| Connection pool exhaustion | HTTP timer rises; pool pending/acquire metrics reveal cause |
| HTTP/2 multiplexing | Do not equate socket count with request count |
| Low tracing sampling | Missing exported span is not treated as lost HTTP request |
| Two instrumentation layers / Java agent | Does not emit duplicate HTTP client spans |

## 18. Playbook: HTTP Client Is Slow Yet Traces Are Incomplete

Suppose after a deployment, `orders.partner.example` p95 latency rises from ~250 ms to 4 seconds, `503`s climb, and some requests fail to appear in the tracing backend.

### Step 1. Inventory Actual HTTP Clients

- Does `OrdersGateway` inject the `ordersRestClient` bean or call `RestClient.create()`?
- Does another SDK call JDK `HttpClient` directly?
- Were custom `WebClient.Builder` beans defined, causing customizers to be skipped?
- Was the `ClientHttpRequestFactory` or connector swapped, changing transport behavior?

**Goal:** ensure dashboards capture all outbound traffic; if 20% of requests travel through an uninstrumented SDK, current metrics miss part of the traffic.

### Step 2. Distinguish Missing Metrics, Missing Spans, and Missing Log Correlation

- If the `http.client.requests` timer is absent, check the builder instance, registry/handler, meter filters, and exporter.
- If the timer exists without tracing spans, check the tracing bridge, sampler, exporter, propagation, and backend.
- If spans exist while logs lack trace IDs, check logging correlation and async context; never embed tokens/baggage.
- If upstream misses `traceparent` while local spans exist, check propagation format and interceptors/proxies.

### Step 3. Compare Attempt Count Against Operation Count

If logical operations are 100 req/s while outbound HTTP attempts are 270 req/s, retry amplification may be occurring. Inspect `503`, `429`, backoff, retry budgets, and circuit breakers. Watching only operation success can hide failing HTTP attempts.

### Step 4. Inspect Connection Pool and Transport Phases

If the timer increases while upstream latency remains normal, inspect:

1. Pool pending/acquire wait and max connections.
2. TLS handshakes and connection churn.
3. DNS/connect timeouts.
4. Event-loop saturation or blocked threads.
5. Operation-level retry/backoff.

Never raise pool size solely because HTTP p95 rose; if the root cause is an overloaded proxy, adding connections can worsen things.

### Step 5. Inspect URI Tags and Metric Cost

Check the actual tag list on the timer:

```text
http.client.requests{
    client.name="orders.partner.example",
    method="GET",
    uri="/v1/orders/{id}",
    status="503"
}
```

This is an **illustrative example**, not guaranteed default output across every Spring version. If you see `uri="/v1/orders/42"`, `uri="/v1/orders/43"` growing per resource, fix the URI template or observation convention. Avoid metric labels containing `traceId`, `requestId`, user ID, or error message.

### Step 6. Check Exporter and Sampling

Send a verified test request through the Boot-configured builder, capture a safe trace ID, and check:

- Local observation/span creation.
- W3C trace context or configured propagation format.
- Exporter connectivity to the collector with valid credentials/network.
- Whether the sampler permitted export.
- Whether the backend query targets the right service and time window.

At 10% sampling, a single request lacking an exported span **is not** proof of broken instrumentation. Use a test collector and 100% sampling in a test environment.

### Step 7. Verify After Fixing

After switching to the proper builder, fixing context propagation, or tuning the pool:

- Do HTTP client timers/attempt counts correlate with gateway traffic?
- Do traces for sampled requests show proper parent-child relationships?
- Did p95/p99 and network error rate drop?
- Is metric tag cardinality bounded and free of PII?
- Are there zero duplicate client spans per attempt?

## 19. Designing Alerts and SLOs Without Misreading Metrics

### 19.1. Separate Availability from Latency

For partner orders:

- **Attempt availability:** ratio of HTTP attempts returning a policy-defined successful response; may be lower when some attempts return `503` and succeed on retry.
- **Operation availability:** ratio of logical operations returning a valid result within total deadline; usually better suited for business SLOs.
- **Outbound latency:** HTTP exchange time; may exclude full decode/retries.
- **Operation latency:** from when the adapter begins until returning a domain result or final error.

Maintain two separate measurement groups. Do not rely on one timer to infer overall quality. Error rate can be computed by status class for HTTP attempts; network errors must be totaled separately rather than folded into 5xx.

### 19.2. Useful Alerting Signals

| Alert / SLO | Purpose | Conditions to consider |
| --- | --- | --- |
| Partner HTTP 5xx rate | Detect upstream errors | HTTP attempts; keep network failures separate |
| Connection/TLS failure rate | Detect egress/trust incidents | Do not lump into fake status 500 |
| p95 HTTP attempt duration | Detect HTTP-layer slowdown | Pair with pool metrics to diagnose |
| p95 logical operation duration | Protect caller deadline | Includes retry/backoff if applicable |
| Retry amplification ratio | Detect retry storms | Attempts per operation, bounded per policy |
| Pool pending wait | Detect saturation | Avoid blindly raising concurrency |
| Missing spans/propagation | Detect tracing drift | Account for sampling, exporter, and remote support |
| Unbounded tag cardinality | Protect telemetry backend | Route/partner aliases instead of raw URIs |

For production alerts, apply baselines, sampling/traffic volume thresholds, and appropriate window lengths. Never alert on “missing span for every request” when sampling intentionally sits below 100%.

## 20. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `RestClient.create()` expecting Boot observation | Missing expected metrics/traces | Inject Boot-managed builder |
| Calling `WebClient.builder()` inside every class | Bypasses customizers and registry | Inject `WebClient.Builder` |
| Using `new RestTemplate()` for some calls | Portion of traffic uninstrumented | Inject `RestTemplateBuilder` |
| Using raw JDK `HttpClient` while watching only Spring metrics | Misses SDK/JDK attempts | Instrument separately or wrap at adapter |
| Calling `ObservationRegistry.create()` inside each service | Registry lacks handlers; spans disconnect | Use context-managed registry |
| Adding meter registry without tracing bridge | Metrics exist, no distributed spans | Configure tracer/bridge/exporter |
| Adding tracing bridge with wrong exporter/sampler | Spans missing in backend | Verify pipeline and sampling |
| Putting `orderId`/raw URI into low-cardinality `uri` | Time-series explosion | Use URI templates and bounded route aliases |
| Putting raw exception message into `error` tag | High cardinality, may leak URL/PII | Use error class/category |
| Logging `Authorization`, cookies, arbitrary baggage | Credential leakage | Redact/allowlist telemetry |
| Creating manual HTTP observation with built-in name | Double counting, duplicate spans | Use a distinct operation-level name |
| Wrapping synchronous scope around unsubscribed `Mono` | Timer stops before HTTP runs | Reactive-aware instrumentation |
| Using `CompletableFuture.supplyAsync` without context propagation | Broken parent trace | Context-propagating executor |
| Treating 404/503 exceptions as missing HTTP status | Misclassified dashboards | Separate response status from transport failure |
| Mapping DNS/TLS failure to HTTP 500 | Misleading server error reports | Use network/error category |
| Counting only succeeded operations, ignoring retries | Hides retry storms | Measure both attempts and logical operations |
| Counting only failed attempts, ignoring recoveries | Understates business availability | Track terminal operation outcomes |
| Assuming client timer includes pool/TLS/decode breakdown | Wrong root cause | Add transport/operation signals |
| Treating exporter metrics as proof of working tracing | Insufficient | Verify tracer/propagation/exporter |
| Setting `sampling.probability=0.1` then asserting 100% traces | Flaky tests | Controlled test sampler/collector |
| Defining custom builder bean causing Boot auto-config back-off | Instrumentation/config drift | Use Boot customizers or proper configurers |
| Enabling OTel Java agent alongside Micrometer client instrumentation unchecked | Duplicate spans | Establish one authoritative owner per layer |
| Sending trace baggage to every partner | Leaks metadata across trust boundaries | Baggage allowlist and propagation policy |
| Querying Prometheus with verbatim dotted Micrometer names | Broken dashboard queries | Check names after exporter normalization |
| Treating every timeout as server 5xx | Misdirected investigation | Classify connect/read/deadline/cancel |

## 21. Practice Scenarios and Answers

**Scenario 1.** You declare `RestClient client = RestClient.create(baseUrl)` in a Spring Boot 3.2 service with Actuator/Prometheus enabled, yet no client timer appears. Why?

**Answer:** `RestClient.create` bypasses the Boot-managed builder and customizers. Inject `RestClient.Builder` to build the client bean; verify `ObservationRegistry`, meter handler, and actual requests.

**Scenario 2.** The HTTP client timer has label `uri=/v1/orders/1234`, creating a new label per order. What is the risk?

**Answer:** High cardinality / time-series explosion. Pass the URI template `/v1/orders/{id}` when constructing requests, or use a custom observation convention mapping to bounded routes.

**Scenario 3.** A `503` request is retried and returns `200`. The dashboard shows two HTTP client attempts but one logical operation success. Is that contradictory?

**Answer:** No. HTTP attempts and business operations are two distinct observation units. Keep metric names and SLOs separate.

**Scenario 4.** The `http.client.requests` timer exists, yet there are no traces. Is Micrometer Observation broken?

**Answer:** Not necessarily. The meter handler can work while the tracing bridge, exporter, or sampling is misconfigured. Verify each stage.

**Scenario 5.** You wrap `Observation.createNotStarted("http.client.requests")` around an already-instrumented `RestClient`. What is the risk?

**Answer:** Double-counting the HTTP timer, emitting extra spans, and distorting attempt counts. For overall business logic, use a different name such as `partner.orders.operation`.

**Scenario 6.** `WebClient` returns a `Mono` with no subscriber. Are an HTTP call or observation recorded?

**Answer:** Normally no HTTP exchange happens until a subscriber triggers it. Do not measure by wrapping `try/finally` around `Mono` construction.

**Scenario 7.** `CompletableFuture.supplyAsync` creates an outbound client span missing the inbound request parent. How do you fix it?

**Answer:** Check context propagation across executors; use Micrometer Context Propagation / Spring integration for async boundaries and test parent-child traces end-to-end.

**Scenario 8.** The client throws `SSLHandshakeException` with no HTTP status code. Should you record `status=500`?

**Answer:** No. No HTTP response arrived from the origin. Record the exception/network error category and convention status placeholder rather than inventing a server status.

**Scenario 9.** A team attaches a raw Bearer token to `highCardinalityKeyValue` because “tracing allows high cardinality”. Is that safe?

**Answer:** No. High cardinality does not authorize sending secrets. Tokens can export to collectors, tracing backends, and logs. Remove tokens and use approved opaque correlation metadata.

**Scenario 10.** A backend runs 10% sampling probability. You send one request and see no span. Does this prove instrumentation is missing?

**Answer:** No. The trace may have been sampled out or not yet exported. Use deterministic sampling in tests and verify local context, headers, and backend step by step.

**Scenario 11.** A service injects Boot's `WebClient.Builder` yet replaces the Reactor Netty connector. Why must instrumentation still be tested?

**Answer:** The builder may retain observation config while the new connector changes wire-level metrics, proxy/TLS/pool behavior, or causes double instrumentation if native metrics/tracing are also enabled. Test real requests against a stub and inspect timers/spans.

**Scenario 12.** `http.client.requests` p95 spikes while upstream server telemetry remains ~100 ms. What should you inspect?

**Answer:** Pool pending/acquire wait, DNS/connect/TLS, proxies, client thread/event-loop saturation, retry/backoff, and streaming lifecycles. An HTTP timer alone does not break down all stages.

## 22. Implementation and Acceptance Checklist

### Builders and Configuration

- [ ] Verify Boot/Framework/Micrometer versions; for `RestClient`, use Boot 3.2+/Framework 6.1+ or compatible versions.
- [ ] `RestClient` is built from the Boot-injected `RestClient.Builder`.
- [ ] `WebClient` is built from the Boot-injected `WebClient.Builder`.
- [ ] Legacy `RestTemplate` is built from the Boot-injected `RestTemplateBuilder`.
- [ ] No code paths accidentally bypass configuration with `RestClient.create()`, `WebClient.create()`, or `new RestTemplate()`.
- [ ] Custom builders/connectors/request factories retain `ObservationRegistry`, transport config, and customizers.
- [ ] Separate client beans by partner/credential/SSL scope; reuse clients/pools rather than creating one per request.
- [ ] Do not assume JDK `HttpClient` or third-party SDKs appear in Spring HTTP metrics unless separately instrumented.

### Observation, Metrics, and Tracing

- [ ] Boot-managed `ObservationRegistry` and at least one handler/export pipeline matching goals are present.
- [ ] `http.client.requests` (or custom observation name) appears after a **real request**.
- [ ] URI templates are used to prevent high-cardinality ID/path/query tags.
- [ ] Low-cardinality labels are bounded; never tag by token, cookie, email, trace ID, or error message.
- [ ] 4xx/5xx responses are separated from pre-response DNS/connect/TLS/timeouts.
- [ ] Tracer bridge, sampling, and exporter exist when distributed tracing is needed; verify outbound propagation format.
- [ ] Async/reactive thread boundaries propagate context properly.
- [ ] Baggage and span attributes exclude credentials/PII; trust-boundary policies are enforced.
- [ ] HTTP client observations do not double-count with manual operation spans or Java agents.

### Operations and Testing

- [ ] Metrics cover attempt rate, latency, status/error, operation outcome, and retry amplification.
- [ ] Connection pool/pending/acquire/TLS/DNS metrics are added when root-cause analysis requires them.
- [ ] Tested `RestClient` with `ObservationRegistry` + `MeterRegistry` + `MockWebServer`.
- [ ] Integration tests inject Boot-managed builders rather than manually constructed builders.
- [ ] Tested `WebClient` subscription, cancellation, and async-boundary context propagation.
- [ ] Tested `503`, connection refused, timeouts, TLS failures, decode failures, and retry attempts.
- [ ] Tested `traceparent`/`tracestate` (or configured propagation format) over real requests.
- [ ] Tested exporter/sampling separately; never expect 100% spans in backend when sampler < 1.
- [ ] Checked metric name/tag conventions after exporter normalization and deployment versions.
- [ ] Dashboards/alerts separate HTTP attempt SLOs from business operation SLOs.
- [ ] Logs, traces, metrics, and Actuator endpoints are secured, redacted, and bounded in retention/cost.

**Key takeaway:** In Spring Boot, always prefer **injecting the Boot-configured `RestClient.Builder`, `WebClient.Builder`, or `RestTemplateBuilder`** to build per-partner clients. Micrometer `ObservationRegistry` is the hub for metrics and tracing, yet **does not guarantee either signal appears** without proper handlers, tracing bridge/exporters, and sampling. Observe **HTTP attempts**, **logical operations**, and **transport pools** as three distinct layers; keep `uri` tags templated, never attach secrets or IDs to metrics, and verify using real HTTP calls to a stub with the Spring-injected builder. When a span or timer is missing, trace instrumentation → registry/handlers → propagation → exporter before concluding the downstream was never called.
