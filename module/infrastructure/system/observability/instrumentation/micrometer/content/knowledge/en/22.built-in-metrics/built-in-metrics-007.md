# Client-Side HTTP Metrics and Selecting Instrumented Clients

Micrometer and Spring Boot can record the latency and outcomes of outbound HTTP calls made by an application. These are **client-side HTTP metrics**: they measure calls to external services from the perspective of the calling application. For telemetry to be recorded, you must use an HTTP client configured with Spring Boot's instrumentation—such as a `RestTemplate` built from `RestTemplateBuilder`, a `WebClient` built from `WebClient.Builder`, or a `RestClient` built from `RestClient.Builder` on supported Spring Boot versions.

A common pitfall is assuming any injected HTTP client automatically carries observation instrumentation. Creating an instance with `new RestTemplate()`, `WebClient.create()`, or a self-instantiated builder can bypass the customizers Spring Boot uses to wire Micrometer. Inject the builder provided by the application context, build the client from it, and inject the resulting client bean into your business services.

## 1. What Do Client-Side Metrics Measure?

HTTP client metrics record each outbound request an application sends to another server. For example, when `order-service` calls `inventory-service` to check stock, the client-side timer measures from the moment the client executes the request until it receives a response or terminates with an error, as defined by the HTTP client instrumentation.

The standard meter is `http.client.requests`. This is typically a `Timer`, providing request count, total duration, and distribution statistics when configured. Standard tags typically describe the target client, HTTP method, URI template, status, outcome, and error. Exact tag names may vary by Spring Boot version, Spring Framework version, and convention.

Client-side metrics help answer:

- Which external services does the application call most frequently?
- Do `GET` or `POST` requests show high latency?
- Which error status codes are target services returning?
- How are error rates and response times changing?
- Is an external dependency slowing down the application's request path?

These measurements capture the duration of the HTTP client call. They do not necessarily include surrounding business processing—such as work done prior to the HTTP call, retries implemented outside the instrumentation, or post-response processing.

## 2. Distinguishing HTTP Server Metrics and HTTP Client Metrics

The two metric groups observe traffic from opposite sides:

| Type | What Operation Is Measured? | Example |
| --- | --- | --- |
| HTTP server metrics | Inbound requests arriving at the current application | A caller hits `order-service`, and the server times `/orders`. |
| HTTP client metrics | Outbound requests sent by the current application to another system | `order-service` calls `inventory-service`, and the client times that call. |

HTTP server metrics typically use `http.server.requests`; HTTP client metrics typically use `http.client.requests`. Never use server metrics alone to directly infer the latency of an outbound dependency.

For instance, an order-creation request might emit:

1. One server observation when `POST /orders` arrives.
2. One client observation when `order-service` calls `inventory-service`.
3. Another client observation when `order-service` calls `payment-service`.

When end-to-end requests are slow, comparing server duration against each client duration pinpoints whether time was spent inside the application tier or waiting on external dependencies.

## 3. How Spring Boot Wires Instrumentation into Builders

Spring Boot registers HTTP client builders in the application context and applies customizers that integrate observations. When Actuator/Micrometer observation support is present, clients created from Boot-managed builders record HTTP client observations and publish meters into `MeterRegistry`.

Key builders:

| HTTP Client | Builder to Inject | Object Used in Service |
| --- | --- | --- |
| `RestTemplate` | `RestTemplateBuilder` | `RestTemplate` |
| `WebClient` | `WebClient.Builder` | `WebClient` |
| `RestClient` | `RestClient.Builder` | `RestClient` |

`RestClient` was introduced in Spring Framework 6.1 and is supported in Spring Boot starting with Boot 3.2. On older Boot versions, this option will not exist; use `RestTemplate` or `WebClient` as appropriate for your version.

Best practice: inject the Boot-managed builder in configuration classes, build the client once as a bean, and inject that client into services via constructor injection. Do not build a new client per request.

## 4. Using RestTemplateBuilder to Create an Instrumented RestTemplate

Example configuring a client calling `inventory-service`:

```java
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestTemplate;

@Configuration
public class HttpClientConfiguration {
    @Bean
    RestTemplate inventoryRestTemplate(RestTemplateBuilder builder) {
        return builder
                .rootUri("http://inventory-service")
                .build();
    }
}
```

`RestTemplateBuilder` is injected by Spring Boot. This builder carries Boot-configured customizers, including observation integration for client metrics. The `inventoryRestTemplate` bean is created once and reused.

The business service receives that bean:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

@Service
public class InventoryClient {
    private final RestTemplate restTemplate;

    public InventoryClient(
            @Qualifier("inventoryRestTemplate") RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    public InventoryItem findItem(String itemId) {
        return restTemplate.getForObject(
                "/api/items/{itemId}", InventoryItem.class, itemId);
    }
}
```

When `findItem()` sends a request, instrumentation on `RestTemplate` records the observation into the registry. Pass the URI template `/api/items/{itemId}` so metrics record a stable route instead of generating a separate tag value for every item ID.

### 4.1. Avoid Creating RestTemplate Directly with the Constructor

The following code bypasses the Spring Boot-configured builder:

```java
// Avoid this if you rely on Spring Boot customizers/observations.
RestTemplate restTemplate = new RestTemplate();
```

The client still sends requests normally, yet it will lack the instrumentation automatically applied by the builder. If you must instantiate a client manually, explicitly configure its observation registry and test that requests actually generate meters.

## 5. Using WebClient.Builder to Create an Instrumented WebClient

For reactive applications or non-blocking I/O, inject the `WebClient.Builder` managed by Spring Boot:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class ReactiveHttpClientConfiguration {
    @Bean
    WebClient inventoryWebClient(WebClient.Builder builder) {
        return builder
                .baseUrl("http://inventory-service")
                .build();
    }
}
```

Then inject the `WebClient` bean into the client adapter:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Component
public class ReactiveInventoryClient {
    private final WebClient webClient;

    public ReactiveInventoryClient(
            @Qualifier("inventoryWebClient") WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<InventoryItem> findItem(String itemId) {
        return webClient.get()
                .uri("/api/items/{itemId}", itemId)
                .retrieve()
                .bodyToMono(InventoryItem.class);
    }
}
```

The Boot-managed `WebClient.Builder` is preconfigured with the observation registry and required customizers. Do not replace it with `WebClient.create()` if you rely on that auto-configuration.

With `WebClient`, requests execute only when the reactive publisher is subscribed to. Consequently, when testing metrics, subscribe or use a reactive test utility such as `StepVerifier`; merely constructing a `Mono` without subscribing will not send the request or record the timer.

## 6. Using RestClient.Builder on Spring Boot 3.2+

`RestClient` is the modern synchronous HTTP client API in Spring Framework 6.1. On Spring Boot 3.2 and later, inject the Boot auto-configured builder:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class RestClientConfiguration {
    @Bean
    RestClient paymentRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("http://payment-service")
                .build();
    }
}
```

Use the created bean:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class PaymentClient {
    private final RestClient restClient;

    public PaymentClient(@Qualifier("paymentRestClient") RestClient restClient) {
        this.restClient = restClient;
    }

    public PaymentResult authorize(PaymentCommand command) {
        return restClient.post()
                .uri("/api/payments/authorize")
                .body(command)
                .retrieve()
                .body(PaymentResult.class);
    }
}
```

Using the builder from the context applies Boot's observation customizers to `RestClient`. If your project constructs builders or clients manually, verify that the observation registry is attached.

## 7. Selecting the Right Instrumented Client in the Application

An application may talk to multiple HTTP services: inventory, payment, identity, or external partners. Build each client bean from a Boot-managed builder with a clear bean name.

Example with two `RestTemplate` beans:

```java
@Configuration
public class ExternalClientsConfiguration {
    @Bean
    RestTemplate inventoryRestTemplate(RestTemplateBuilder builder) {
        return builder.rootUri("http://inventory-service").build();
    }

    @Bean
    RestTemplate paymentRestTemplate(RestTemplateBuilder builder) {
        return builder.rootUri("http://payment-service").build();
    }
}
```

The service calling inventory must inject `@Qualifier("inventoryRestTemplate")`; the service calling payment injects `@Qualifier("paymentRestTemplate")`. This gives each client explicit base URL, timeout, authentication, and instrumentation settings.

Do not inject `RestTemplateBuilder` into every service and build a new client per request. Builders belong in the configuration layer; built clients belong in the service layer and should be reused.

### 7.1. Do not confuse instrumented builders with manually constructed clients

| How Client Is Obtained | Receives Spring Boot Customizers? | Recommendation |
| --- | --- | --- |
| Inject `RestTemplateBuilder`, then `build()` | Yes | Use for `RestTemplate` in Spring Boot. |
| Inject `WebClient.Builder`, then `build()` | Yes | Use for `WebClient` in Spring Boot. |
| Inject `RestClient.Builder`, then `build()` | Yes, on Boot versions supporting `RestClient` | Use for `RestClient` on Boot 3.2+. |
| `new RestTemplate()` | Bypasses Boot builder | Use only when intentionally configuring observations yourself. |
| `WebClient.create()` | Bypasses Boot builder | Avoid when relying on Boot auto-instrumentation. |
| Self-created `WebClient.builder()` or `RestClient.builder()` | Does not automatically receive Boot customizers | Must configure observations explicitly. |

A client can function normally without emitting metrics. Therefore, a successful API call does not prove the client is instrumented.

## 8. ObservationRegistry and Manual Client Configuration

Spring Framework uses the Observation API to instrument HTTP clients. Spring Boot bridges observations to Micrometer metrics when properly configured.

If you instantiate clients outside Boot-managed builders, configure the observation registry or corresponding instrumentation according to your framework version and API. Example for `RestTemplate` in Spring Framework 6:

```java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.web.client.RestTemplate;

RestTemplate restTemplate = new RestTemplate();
restTemplate.setObservationRegistry(observationRegistry);
```

With `WebClient`, the builder supports configuring an observation registry:

```java
WebClient webClient = WebClient.builder()
        .observationRegistry(observationRegistry)
        .baseUrl("http://inventory-service")
        .build();
```

For `RestClient`, the builder API also supports setting an observation registry in supported Spring Framework versions. Verify exact method names and capabilities against your specific version.

Attaching an `ObservationRegistry` allows the framework to emit observations. To turn those into metrics in `MeterRegistry`, the application also needs the appropriate observation handler/bridge, typically auto-configured by Spring Boot when Actuator and Micrometer are present. If configuring everything manually, verify both the observation handler and meter registry; attaching an empty registry alone will not generate backend metrics.

## 9. HTTP Client Metric Names and Tags

The standard client metric is `http.client.requests`. This is typically a timer with dimensions such as:

| Tag/Convention | Meaning | Example |
| --- | --- | --- |
| `clientName` or `client.name` | Target host/service name per convention | `inventory-service` |
| `method` | HTTP method | `GET`, `POST` |
| `uri` | Normalized URI template or route | `/api/items/{itemId}` |
| `status` | HTTP response status | `200`, `404`, `503` |
| `outcome` | Outcome group | `SUCCESS`, `CLIENT_ERROR`, `SERVER_ERROR` |
| `error` | Error type if request failed | Exception class name or convention value |

Exact tag keys and tag sets can vary across Spring Boot, Spring Framework, and convention versions. Inspect `/actuator/metrics/http.client.requests` or actual observations in the registry to confirm emitted tags.

### 9.1. Use URI templates to avoid high cardinality

This is especially critical for client metrics. If you call a URL with an embedded dynamic ID and instrumentation receives no template, every ID can become a distinct `uri` tag value.

Use templates instead:

```java
restTemplate.getForObject(
        "http://inventory-service/api/items/{itemId}",
        InventoryItem.class,
        itemId);
```

Or with `WebClient`:

```java
webClient.get()
        .uri("/api/items/{itemId}", itemId)
        .retrieve()
        .bodyToMono(InventoryItem.class);
```

Avoid concatenating `/api/items/` with individual item IDs and passing the literal string. Never let query strings containing search terms, emails, or tokens end up in metric tags.

### 9.2. Client name must remain stable

`clientName` should represent a stable target service or host. Avoid using full URLs with query strings, request IDs, or tenant IDs as client names. When multiple endpoints belong to the same dependency, keep grouping consistent so dashboards are not fragmented into excessive series.

## 10. Inspecting Client Metrics via Actuator

Once the Actuator metrics endpoint is exposed, you can inspect the meter:

```bash
curl.exe "http://localhost:8080/actuator/metrics/http.client.requests"
```

The response may include `COUNT`, `TOTAL_TIME`, `MAX`, and `availableTags`. Filter using tags to isolate a specific client or method. Example:

```bash
curl.exe "http://localhost:8080/actuator/metrics/http.client.requests?tag=method:GET"
```

If your version's convention emits a `clientName` tag, you can filter by client:

```bash
curl.exe "http://localhost:8080/actuator/metrics/http.client.requests?tag=clientName:inventory-service"
```

Use the exact tag keys and values reported in `availableTags`. Do not assume every version uses `clientName` verbatim; conventions or exporters may format keys differently.

The Actuator endpoint returns a current snapshot. To observe latency trends, rates, and percentiles over time, export to Prometheus or another time-series backend.

## 11. Testing Instrumented HTTP Clients

Tests should verify both that the request was executed and that the meter was updated. For `RestTemplate`, create a Spring test context that injects the bean built from `RestTemplateBuilder`, use `MockRestServiceServer` to stub the server, and inspect `MeterRegistry` afterward.

Example test structure:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

@SpringBootTest
class InventoryClientMetricsTest {
    @Autowired
    RestTemplate inventoryRestTemplate;

    @Autowired
    MeterRegistry registry;

    @Test
    void recordsClientRequest() {
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(inventoryRestTemplate).build();
        server.expect(requestTo("http://inventory-service/api/items/42"))
                .andRespond(withSuccess(
                        "{\"id\":\"42\"}",
                        org.springframework.http.MediaType.APPLICATION_JSON));

        inventoryRestTemplate.getForObject(
                "http://inventory-service/api/items/{itemId}",
                InventoryItem.class,
                "42");

        server.verify();
        assertThat(registry.find("http.client.requests").timers())
                .isNotEmpty();
    }
}
```

This test demonstrates verifying a context-injected client and checking that the client request meter is registered. Bean names, URLs, and response DTOs should match your application's actual setup. If registries or observation handlers are customized, assert specific tags and counts rather than merely checking meter presence.

With `WebClient`, use `WebTestClient` or an appropriate mock exchange function, and subscribe to the publisher. Without subscribing, the request will not run and no observation will be recorded.

## 12. Reasons HTTP Client Metrics May Not Appear

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Requests succeed but `http.client.requests` is missing | Client instantiated manually instead of via instrumented builder | Check whether the bean is built from a Boot-injected builder. |
| Only server metrics appear | Server observation works, but client observation is unconfigured | Inspect HTTP client builder and observation registry. |
| Metric exists but lacks client name | Host unrecognized or different convention | Check `availableTags` and your version's convention. |
| Excessive URI tag values | Dynamic URLs passed instead of URI templates | Use `{id}` placeholders and pass variables separately. |
| Failed requests show no status | Connection failed before receiving a response | Check the `error` tag and how exceptions are recorded. |
| `WebClient` produces no metrics in tests | Publisher was never subscribed to | Use `StepVerifier` or controlled blocking in tests. |
| Metric appears only after first request | Meter is registered lazily on first client call | Send a test request, then query the endpoint. |
| Custom client lacks observations | Custom HTTP connector replaced or bypassed customizers | Verify connector supports observations and configure handlers. |

## 13. Common Design Mistakes

- **Creating `RestTemplate` with `new` and expecting Boot auto-instrumentation:** the instance bypasses builder customizers.
- **Calling `WebClient.create()` inside services:** bypasses the Boot-configured builder.
- **Building a new client on every request:** allocates extra objects and breaks the reusable client pattern.
- **Injecting the wrong bean when multiple clients exist:** calls route to a different dependency than the one being inspected.
- **Passing full URLs with dynamic IDs:** explodes `uri` tag cardinality.
- **Confusing `http.server.requests` with `http.client.requests`:** the two meters measure opposite traffic directions.
- **Assuming tag names stay identical across all versions:** conventions evolve.
- **Testing only 2xx requests:** overlooks timeouts, connection failures, and 4xx/5xx responses.
- **Assuming having a metric means having historical data:** you need a registry exporter and time-series backend to analyze over time.

## 14. Checklist for Choosing and Using Instrumented HTTP Clients

- [ ] Determine whether you need to measure inbound or outbound requests.
- [ ] Inject `RestTemplateBuilder`, `WebClient.Builder`, or `RestClient.Builder` provided by Spring Boot.
- [ ] Build each client as a bean and reuse it via constructor injection.
- [ ] Use `@Qualifier` when the application defines multiple clients of the same type.
- [ ] Avoid constructors or static factories if relying on Boot auto-instrumentation without manual configuration.
- [ ] Ensure Actuator/Micrometer observation support and a registry are configured.
- [ ] Use URI templates to bound cardinality.
- [ ] Verify actual tags via `/actuator/metrics/http.client.requests`.
- [ ] Test successful calls, error responses, and connection failures.
- [ ] With `WebClient`, ensure reactive publishers are subscribed to.
- [ ] Distinguish client metrics from server metrics and backend retention.

HTTP client metrics appear only when outbound calls pass through an instrumented client whose observations feed into a Micrometer registry. In Spring Boot, inject context-managed builders, expose shared client beans, and inject the right bean into services. Pair URI templates, low-cardinality tags, and tests exercising real calls so telemetry accurately reflects the external dependencies your application calls.
