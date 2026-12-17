# RestClient.Builder and Spring Boot Managed Configuration

When integrating partner APIs, an application typically has multiple HTTP clients: one client reads the product catalog, one client creates orders, and one client calls a payment service. Each partner has a different base URL, authentication scheme, timeout, load limit, and observability policy. If each class calls `RestClient.create()` and configures it arbitrarily, the application easily develops hard-to-find bugs: clients missing timeouts, lost tracing, inconsistent TLS configurations, or accidentally sending one partner's Bearer token to another partner.

**`RestClient.Builder` combined with Spring Boot managed configuration** solves that problem: Spring Boot provides a builder that already applies the application's appropriate configurations; each adapter receives the builder via dependency injection, adds partner-specific details, and builds a long-lived `RestClient`. It is important to understand the boundary between what Boot manages and what the application must decide for itself so as not to mistakenly assume the builder will automatically handle all network errors or retries.

This lesson belongs to the **Spring RestClient** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The goal is to design reliable HTTP clients, from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, error handling, observability, and testing abnormal network scenarios. Examples use Java and **Spring Framework 6.1+ / Spring Boot 3.2+** as the API baseline; auto-configuration, transport, SSL, and property details may vary depending on the project's actual Boot/JDK version.

## 1. What is RestClient, and where does Builder fit in?

`RestClient` belongs to the `org.springframework.web.client` package. It is a **synchronous (blocking)** HTTP client with a fluent API:

```java
OrderDto order = restClient.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .body(OrderDto.class);
```

The steps are expressed close to an HTTP request: choose the method, URI, headers, and body, execute, and read the response. Do not confuse `RestClient` with the reactive `WebClient`: a standard call retrieving a response via `retrieve().body(...)` still blocks the caller thread during I/O.

`RestClient.Builder` is the **configuration object used to build the client**. After `build()`, the resulting `RestClient` object is used to execute requests. Key components:

| Component | Responsibility |
| --- | --- |
| `RestClient.Builder` | Configures base URL, default headers, request factory, interceptors, converters, status handlers, observation |
| `RestClient` | Fluent API for actual requests; typically reused within an adapter |
| `ClientHttpRequestFactory` | HTTP execution transport: connections, TLS, proxy, timeouts, pooling depending on the implementation |
| `HttpMessageConverter` | Serializes request bodies and deserializes response bodies such as JSON/text/bytes |
| `ClientHttpRequestInterceptor` | Customizes requests, e.g., adding dynamic headers, correlation, and controlled observation |
| `ResponseSpec` / `ResponseEntity<T>` | Extracts body, status, headers, and handles errors |
| Spring Boot's `RestClientCustomizer` | Mechanism to apply shared configuration to the Boot-provided builder |

```mermaid
flowchart TD
    BOOT["Spring Boot auto-configuration"] --> BUILDER["Boot-configured RestClient.Builder"]
    GLOBAL["Shared RestClientCustomizer"] --> BUILDER
    BUILDER --> A["Builder + Partner A configuration"]
    BUILDER --> B["Builder + Partner B configuration"]
    A --> CA["RestClient A"]
    B --> CB["RestClient B"]
    CA --> TA["HTTP transport / pool / TLS"]
    CB --> TB["HTTP transport / pool / TLS"]
    TA --> PA["API A"]
    TB --> PB["API B"]
```

The diagram represents **independent or cloned builders** when needed, not two clients mutating a shared builder concurrently. Shared observability or converter configuration comes from Boot/customizers; base URLs, credentials, and dedicated policies are applied in the appropriate adapter.

## 2. Comparing `RestClient.create`, `RestClient.builder`, and the injected builder

Three common initialization approaches:

```java
// 1. Quick creation, using Spring Framework defaults:
RestClient client1 = RestClient.create();

// 2. Obtain a plain Spring Framework builder:
RestClient client2 = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

// 3. Preferred approach in Spring Boot when using DI:
@Bean
RestClient partnerRestClient(RestClient.Builder builder) {
    return builder
        .baseUrl("https://api.partner.example")
        .build();
}
```

The `@Bean` declaration is a snippet inside a `@Configuration` class with the appropriate imports. Key differences:

- `RestClient.create()` is suitable for small examples, but does not by default receive all customizers provided by Spring Boot for the **injected builder**.
- `RestClient.builder()` is created directly by Spring Framework; when running in a Boot application, it can **bypass auto-configuration** intended for the `RestClient.Builder` bean (such as observation/customizers).
- The `RestClient.Builder` **injected by Spring Boot** is a convenient starting point to consistently use Boot-managed settings, and then add per-partner configuration.

Spring Boot typically creates `RestClient.Builder` with **prototype** scope per injection point, because the builder is **mutable** and should not have its configuration modified simultaneously by multiple components. If the same builder instance is used to create multiple clients, use `clone()` or separate configuration points to avoid client A's base URL/default headers leaking into client B.

**Do not infer:** Boot providing a builder **does not mean** every `RestClient` created anywhere automatically has timeouts, retries, mTLS, or quotas. Transport and business policies must be configured or verified against the actual version.

## 3. What does Spring Boot manage, and what must the application manage?

| Topic | Boot can support via auto-config/customizers | Adapter must still decide |
| --- | --- | --- |
| Builder creation | Provides `RestClient.Builder` via DI | Bean names, number of clients, and where they are used |
| HTTP transport | Selects/creates `ClientHttpRequestFactory` based on classpath/version config | Timeouts, connection pool, proxy, connection limits matching SLA |
| Message converters | Registers converters based on dependencies/Spring config | DTO schemas, endpoint media types, validation |
| Observability | Integrates observation/tracing when appropriate dependencies and config exist | Safe routes/tags, correlation, business error classification |
| SSL | Supports TLS configuration and SSL bundles in compatible Boot versions | Trusted CAs, mTLS, certificate rotation, trust boundaries |
| Default headers | Customizers can apply shared configuration | Authorization, per-partner API keys, idempotency keys, sensitive data |
| Retry | Can integrate application-declared libraries/policies | Idempotency of POST/PATCH, retry budget, reconciliation after timeout |
| Status/error | Spring provides `retrieve`, `onStatus`, `exchange` APIs | Mapping `404`/`409`/`412`/`429`, error bodies, and business rules |

Boot's choice of request factory can depend on the **Spring Boot version**, which HTTP client libraries are present on the classpath, and the application's configuration. Do not hardcode the assumption "Boot always uses transport X". Verify the dependency tree, effective configuration, and test with an HTTP stub running on the real transport.

## 4. Creating a client for a partner with externalized configuration

In practice, base URLs should not be duplicated across multiple classes. `@ConfigurationProperties` can be used to bind configuration from the environment.

### 4.1. Example application configuration

```yaml
integration:
  partner:
    base-url: https://api.partner.example
```

In deployment, `integration.partner.base-url` can be overridden by environment configuration according to Spring Boot rules. Do not put Bearer tokens or private keys directly into source configuration files committed to the repository.

### 4.2. Properties record and bean configuration

```java
import java.net.URI;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "integration.partner")
public record PartnerApiProperties(URI baseUrl) {}
```

Spring Boot 3.x uses Java 17 or later, so a `record` is an appropriate choice. To catch configuration errors early, a real application can use Jakarta Bean Validation on the `baseUrl` field and verify that the scheme is `https` and the host is on an allowlist.

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(PartnerApiProperties.class)
public class PartnerHttpConfiguration {

    @Bean("partnerRestClient")
    RestClient partnerRestClient(
            RestClient.Builder builder,
            PartnerApiProperties properties) {

        return builder
            .baseUrl(properties.baseUrl().toString())
            .defaultHeader(
                HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
            .build();
    }
}
```

Here:

1. Spring Boot injects the **managed builder** into the bean factory method.
2. The `PartnerApiProperties` bean retrieves the base URL from configuration rather than relying on individual call sites.
3. `defaultHeader(Accept, application/json)` is the default **specific to this client**; individual requests can still specify another media type per contract.
4. `build()` creates a reusable `RestClient` for the partner. There is no need to create a new `RestClient` for each GET/POST.
5. The configuration does not yet guarantee specific timeouts: the runtime request factory must be verified/configured before going to production.

### 4.3. Injecting the client into an adapter

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public final class PartnerOrderGateway {
    private final RestClient client;

    public PartnerOrderGateway(
            @Qualifier("partnerRestClient") RestClient client) {
        this.client = client;
    }

    public OrderDto findById(String id) {
        OrderDto order = client.get()
            .uri("/v1/orders/{id}", id)
            .retrieve()
            .body(OrderDto.class);

        if (order == null) {
            throw new IllegalStateException(
                "Partner returned success without required body");
        }
        return order;
    }
}
```

`OrderDto` is a DTO defined by the application according to the API contract; a minimal definition might be `record OrderDto(String id, String status) {}` when the JSON mapper supports records. Successfully mapping to an object is not enough; field values and business invariants must also be validated.

**Important boundary:** the builder is managed by Spring Boot, while `OrderDto`, `404` handling, timeouts/retries, Authorization, and validating partner data still belong to the adapter design.

## 5. Multiple partners: isolating base URLs, headers, and credentials

Within the same application, multiple `RestClient` beans can be declared:

```java
@Bean("catalogRestClient")
RestClient catalogRestClient(RestClient.Builder builder) {
    return builder.baseUrl("https://catalog.partner.example")
        .defaultHeader("X-Client-App", "integration-catalog")
        .build();
}

@Bean("billingRestClient")
RestClient billingRestClient(RestClient.Builder builder) {
    return builder.baseUrl("https://billing.partner.example")
        .defaultHeader("X-Client-App", "integration-billing")
        .build();
}
```

This is a snippet placed in a `@Configuration` class with the required imports. When the builder is provided by Boot with its usual scope, the two injection points receive appropriate builders. If you obtain the **same builder instance** from a helper and configure both with it, you can separate them with:

```java
RestClient catalog = baseBuilder.clone()
    .baseUrl("https://catalog.partner.example")
    .build();

RestClient billing = baseBuilder.clone()
    .baseUrl("https://billing.partner.example")
    .build();
```

`baseBuilder` is a builder previously created/received by the application. `clone()` copies the configuration at the time of the call to continue building another client, avoiding modifying a shared builder in unpredictable order.

**Never** place `Authorization: Bearer <billing-token>` inside a global customizer applied to both clients. Each partner's API key, Bearer token, SSL client certificate, and proxy must be restricted to the exact allowed origin/scope.

## 6. `RestClientCustomizer`: shared configuration under Boot management

Spring Boot provides the `org.springframework.boot.web.client.RestClientCustomizer` interface in compatible Boot 3.x versions. A customizer is used to add a shared policy to **Boot-managed builders**, such as an application-identifying `User-Agent` or an approved observability interceptor.

```java
import org.springframework.boot.web.client.RestClientCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;

@Configuration(proxyBeanMethods = false)
public class CommonRestClientConfiguration {

    @Bean
    RestClientCustomizer appUserAgent() {
        return builder -> builder.defaultHeader(
            HttpHeaders.USER_AGENT, "integration-service/1.0");
    }
}
```

**Choose customizer contents by scope of applicability:**

| Should configure globally | Should not configure globally |
| --- | --- |
| Application User-Agent if partners accept it | Bearer token for a single partner |
| Non-sensitive correlation headers, if verified | API keys, cookies, or private credentials |
| Consistent observation/tracing | Base URL of a specific endpoint |
| Converters/codecs needed across multiple adapters | Fixed `Content-Type` for all body types |
| Broadly applicable safety or rate/limit policies | SSL truststore/client keystore dedicated to one partner |

**Be careful with application order:** Boot may have its own customizers from auto-configuration alongside application-declared customizers. When multiple customizers modify the same setting, ordering can matter; configure ordering when necessary and test the final behavior. Do not rely on arbitrary bean registration order.

If code directly calls `new RestClient.Builder` or `RestClient.builder()`, Spring Boot's `RestClientCustomizer` beans are **not automatically applied**. That is a common cause of losing observation or default interceptors when switching from constructor injection to manual instantiation.

## 7. Default headers, dynamic headers, and authentication

Default headers should only be used for stable, non-sensitive values. An API may have multiple authentication mechanisms; having TLS alone does not grant access to a resource.

### 7.1. Per-request tokens

```java
OrderDto order = client.get()
    .uri("/v1/orders/{id}", "42")
    .headers(headers -> headers.setBearerAuth(accessToken))
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(OrderDto.class);
```

`accessToken` is supplied by the token management layer and can be refreshed. Attaching it per request avoids storing an expiring token permanently in the default headers of a bean created at application startup.

### 7.2. Interceptor fetching the current token

When every request to **a single dedicated partner** requires a token, an interceptor can be configured for that client:

```java
RestClient secureClient = builder
    .baseUrl("https://secure.partner.example")
    .requestInterceptor((request, body, execution) -> {
        String currentToken = tokenProvider.currentToken();
        request.getHeaders().setBearerAuth(currentToken);
        return execution.execute(request, body);
    })
    .build();
```

`tokenProvider` is an application-managed abstraction, not a built-in Spring API. If tokens must be refreshed, a mechanism is needed to prevent multiple threads from refreshing simultaneously and causing a request storm; the interceptor should not block regardless of deadlines.

**Security note:** this interceptor attaches Authorization to requests made by the client; redirects, proxies, and origin boundaries must be controlled so the token is not forwarded to untrusted systems. Do not put raw tokens into logs, exception messages, or metric labels. If call flows carry multiple user identities, per-request headers may make the scope clearer than a shared token.

### 7.3. Idempotency keys are not global headers

```java
ResponseEntity<OrderDto> created = client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .header("Idempotency-Key", businessIntentKey)
    .body(createOrderRequest)
    .retrieve()
    .toEntity(OrderDto.class);
```

The key must remain stable across retries of **the same order creation intent** and differ across independent intents. Do not put a fixed `Idempotency-Key` in `defaultHeader` for every POST. Sending the header does not guarantee the server implements deduplication; always verify the API contract.

## 8. `ClientHttpRequestFactory`: the actual transport

`RestClient.Builder.requestFactory(...)` selects the transport. Implementations can use JDK HTTP APIs or external HTTP libraries depending on dependencies and versions. This affects:

- Connection timeouts and read/response timeouts.
- Connection pooling, keep-alive, TLS/mTLS, and proxies.
- Ability to use the PATCH method or send streaming bodies.
- HTTP version, proxy authentication support, and redirect behavior.
- Resource management during application shutdown.

Spring Boot may automatically select/configure a request factory based on the classpath. **Calling `builder.requestFactory(customFactory)` can replace that default choice** and lose pooling/timeouts/SSL/observation at the transport layer if the custom factory is not equivalent.

### 8.1. Minimal request factory example

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory factory =
    new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(2_000); // milliseconds
factory.setReadTimeout(5_000);    // milliseconds

RestClient simpleClient = managedBuilder.clone()
    .requestFactory(factory)
    .baseUrl("https://api.partner.example")
    .build();
```

In the example, `managedBuilder` is a previously injected `RestClient.Builder`. This is an **illustration of timeout configuration**, not a recommended production configuration for all systems. `SimpleClientHttpRequestFactory` is based on a simple JDK transport, has limitations around connection pooling, and supports certain methods like PATCH depending on the JDK; if the API requires PATCH, HTTP/2, or high load, an appropriate request factory must be chosen.

In a Spring Boot project, prefer verifying how Boot and the active transport support timeouts, rather than replacing the request factory just to set two values. Some Boot versions provide builder APIs and centralized HTTP client configuration features; exact usage depends on the version, so check the runtime contract during implementation.

### 8.2. Connections and timeouts are not the same thing

| Component | Question to answer |
| --- | --- |
| **Connect timeout** | How long to wait to establish a new connection before failing? |
| **Read/response timeout** | How long to wait for a response or data on the socket? |
| **Connection pool** | How many idle/active connections; is TLS reused? |
| **Overall deadline** | What is the total time budget for the business operation, including multiple requests and backoff? |
| **Concurrency limit** | How many concurrent requests are allowed to each partner? |
| **Retry budget** | How many additional attempts are allowed and when must retries stop? |

Setting a two-second connect timeout **does not guarantee the entire request finishes within two seconds**. Setting a read timeout also does not guarantee total integration time stays within a business deadline. With synchronous `RestClient`, each waiting request still occupies a caller thread; concurrency must be bounded to prevent thread exhaustion when downstream is slow.

### 8.3. TLS and SSL bundles

Standard HTTPS should verify the CA chain and hostname by default. When a partner requires mTLS or a custom CA, the application must configure the proper truststore/keystore on the transport. Spring Boot can provide **SSL bundles** in compatible versions to group certificates and private keys by name, though how a bundle is attached to `RestClient` depends on the Boot version.

Some Boot versions support `RestClientSsl` to apply an SSL bundle to the builder, for example:

```java
// Illustrative only when the Spring Boot version supports RestClientSsl
// and an SSL bundle named "partner" has been defined.
RestClient secure = builder
    .baseUrl("https://secure.partner.example")
    .apply(ssl.fromBundle("partner"))
    .build();
```

`ssl` is a `RestClientSsl` bean provided by Boot in supported versions; it is not a default method of plain `RestClient.Builder`. Always verify the class/package and syntax of the version in use before copying into an application. Do not write a trust manager that accepts every certificate, do not disable hostname verification, and do not reuse the same client certificate across all partners if contracts forbid it.

**Certificate rotation:** an already created SSL context/client may retain old TLS material; replacing files on disk does not guarantee existing connections immediately use the new certificate. A process is needed to refresh configuration/clients and drain active connections.

## 9. Requests and responses in a properly configured adapter

### 9.1. GET requiring a body

```java
OrderDto order = client.get()
    .uri("/v1/orders/{id}", "42")
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(OrderDto.class);

if (order == null) {
    throw new InvalidPartnerResponseException(
        "GET 200 without required OrderDto");
}
```

`InvalidPartnerResponseException` is an **application-defined** exception type. The example demonstrates that `body(...)` can be `null` if the response has no body; if the endpoint requires a JSON object, that must be classified as a contract violation. Fields and business enums should also be validated.

### 9.2. GET requiring status and ETag

```java
ResponseEntity<OrderDto> response = client.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .toEntity(OrderDto.class);

int status = response.getStatusCode().value();
String etag = response.getHeaders().getETag();
OrderDto body = response.getBody();
```

When using `retrieve()`, `4xx`/`5xx` responses throw an exception by default; `toEntity(...)` does not mean you always receive a `ResponseEntity` regardless of status. With `204 No Content`, the body is allowed to be absent; do not force the JSON parser to run when the contract specifies success without content.

### 9.3. POST and Location

```java
ResponseEntity<OrderDto> created = client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .header("Idempotency-Key", businessIntentKey)
    .body(createOrderRequest)
    .retrieve()
    .toEntity(OrderDto.class);

int status = created.getStatusCode().value();
java.net.URI location = created.getHeaders().getLocation();
```

`201 Created` and `202 Accepted` have different meanings; `202` usually only states the request was accepted and does not guarantee business completion. For a POST whose response is lost after server processing, an idempotency contract or lookup/reconciliation must be used before retrying.

### 9.4. Conditional PATCH and empty response

```java
ResponseEntity<Void> patched = client.patch()
    .uri("/v1/orders/{id}", "42")
    .contentType(
        MediaType.parseMediaType("application/merge-patch+json"))
    .header(HttpHeaders.IF_MATCH, etag)
    .body(java.util.Map.of("note", "urgent"))
    .retrieve()
    .toBodilessEntity();

int status = patched.getStatusCode().value();
String newEtag = patched.getHeaders().getETag();
```

PATCH only works when the actual transport supports this method and the server accepts the media type. When `If-Match` is no longer valid, the server may return `412 Precondition Failed`; do not strip the precondition and retry, as that may overwrite another client's changes.

### 9.5. URIs and query parameters

```java
OrderDto[] orders = client.get()
    .uri(uriBuilder -> uriBuilder
        .path("/v1/orders")
        .queryParam("status", "PAID", "SHIPPED")
        .queryParam("q", "java")
        .build())
    .retrieve()
    .body(OrderDto[].class);
```

The example uses repeated `status` names to represent a list; an API might require `status=PAID,SHIPPED` instead of repeating the parameter name, so read the contract. Do not concatenate raw queries from user data; check percent-encoding, empty/absent values, overly long URLs, and the risk of putting sensitive data in the URI.

## 10. `retrieve()`, `onStatus(...)`, and `exchange(...)`

### 10.1. Default `retrieve()` handling of 4xx/5xx

```java
try {
    ResponseEntity<OrderDto> response = client.get()
        .uri("/v1/orders/{id}", "42")
        .retrieve()
        .toEntity(OrderDto.class);
} catch (HttpStatusCodeException ex) {
    int status = ex.getStatusCode().value();
    String rawErrorBody = ex.getResponseBodyAsString();
    // Use status to classify; do not log the raw error body verbatim.
} catch (ResourceAccessException ex) {
    // DNS, TLS, timeout, connection reset, or other I/O error.
} catch (RestClientException ex) {
    // Other Spring conversion/request errors.
}
```

`HttpStatusCodeException` holds the response status for the respective 4xx/5xx group; `ResourceAccessException` typically indicates an I/O error when calling the partner. HTTP status `503` is an **HTTP response**, whereas a timeout without a response should not be labeled "HTTP 503" to simplify metrics.

### 10.2. `onStatus` for specific business errors

```java
OrderDto order = client.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .onStatus(status -> status.value() == 404, (request, response) -> {
        throw new OrderNotFoundException("Order 42 does not exist");
    })
    .body(OrderDto.class);
```

`OrderNotFoundException` is an assumed application exception. A status handler is just a way to map `404` according to the endpoint's contract; do not turn every `404` in the system into "not found" when a URI might be misrouted or access permissions masked.

To keep logic consistent for all calls to **one** partner, the builder can use `defaultStatusHandler(...)`. However, a customizer applied globally to all partners can obscure each API's specific semantics. Handlers configured at the request level and builder level follow Spring's precedence/application order; test how handlers interact with default handlers at runtime.

### 10.3. `exchange(...)` when status must be read first

`exchange` provides a callback for lower-level request/response access:

```java
Integer status = client.get()
    .uri("/v1/orders/{id}", "42")
    .exchange((request, response) -> {
        int actualStatus = response.getStatusCode().value();
        // Classify status and manage body inside the callback if needed.
        return actualStatus;
    });
```

**Specifically:** the `exchange(...)` path **does not automatically apply `retrieve()` status handlers** in the same way; the callback is responsible for checking `404`/`503`, reading the response, and handling errors. Choose `exchange` when special handling or streaming is needed, not to bypass all default errors and ignore the status.

## 11. Boot-managed observability and tracing configuration

When Micrometer/Actuator dependencies and appropriate configuration are present, Spring Boot can attach `ObservationRegistry` and instrumentation components to the builder/client. This measures HTTP client calls and correlates traces between the application and partners.

Some useful operational fields:

```text
client=partner-order-api
method=GET
uri_template=/v1/orders/{id}
http_status=200
elapsed_ms=128
retry_attempt=1
error_kind=none
trace_id=<trace-id>
```

The fields above are only an **example telemetry structure**, not exact automatic metric names across every Spring Boot version. Do not use raw URLs containing customer IDs, sensitive queries, tokens, or entire JSON bodies as metric labels. For connection errors without a response, omit the HTTP status and record the I/O error kind separately.

### Why does using a Boot-managed builder keep observability consistent?

If some adapters use the builder injected from Boot while another adapter calls `RestClient.create()` directly, the clients may not share the same observation registry, interceptors, or conventions. During an incident, request traces "disappear" on certain integrations; that is usually an inconsistent client initialization bug rather than a server failing to return data.

However, observation is **not automatically** active just by using Spring Boot. Dependencies, configuration, and real testing are needed: verify whether metrics/traces are recorded on `200`, `503`, or when a TLS handshake fails.

## 12. Retries and circuit breakers do not appear automatically when injecting Builder

A Boot-managed `RestClient.Builder` bean **does not by default provide** a safe retry mechanism for every request. If adding Spring Retry, Resilience4j, or retries in an interceptor/adapter, there must be a clear policy:

| Scenario | Should retry? |
| --- | --- |
| Truly read-only GET receiving transient network error | Possibly, bounded, if deadline remains |
| GET receiving `429` with `Retry-After` | Wait per policy, retry only if quota and deadline allow |
| PUT with same representation, with `If-Match` | Consider carefully; `412` after an initial success may require reconciliation |
| Payment-creation POST timing out after sending | **Do not auto-retry** without an idempotency key/reconciliation |
| PATCH appending an array element | Do not auto-retry if the transformation is non-idempotent |
| `401` due to expired token | Refresh token per contract; avoid infinite retry loops |
| Incorrect TLS certificate/hostname | Usually a fixed configuration error; do not retry continuously |
| `200` JSON failing schema validation | Not a transient infrastructure error eligible for default retry |

Use backoff with jitter, cap the **total number of attempts** (including SDK/proxy), and enforce an end-to-end deadline. If an application wrapper retries three times and the transport/SDK also retries three times per turn, the server may receive up to nine requests for a single intent. For POSTs with side effects, this issue is especially severe.

### Why not write retry logic inside a shared interceptor?

An interceptor runs at the HTTP level and may **not know** whether the payload can be replayed, whether the POST contract has an idempotency key, or whether server-side effects already occurred. A naive retry policy based on status `503` in a global interceptor can easily duplicate payments. Retries should live at a layer with sufficient business context, or have strictly defined metadata/reconciliation mechanisms.

## 13. Testing a Boot-configured RestClient

There should be two test layers: testing the **request/response contract** and testing the **real transport**.

### 13.1. `MockRestServiceServer` with `RestClient.Builder`

Spring Test supports binding a mock server to the builder to test methods, URIs, bodies, and statuses without calling a real partner:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class PartnerRestClientTest {
    public record OrderDto(String id, String status) {}

    @Test
    void getForEntityKeepsStatusAndBody() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

        RestClient client = builder
            .baseUrl("https://api.partner.example")
            .build();

        server.expect(requestTo(
                "https://api.partner.example/v1/orders/42"))
            .andExpect(method(HttpMethod.GET))
            .andRespond(withSuccess(
                "{\"id\":\"42\",\"status\":\"PAID\"}",
                MediaType.APPLICATION_JSON));

        ResponseEntity<OrderDto> response = client.get()
            .uri("/v1/orders/{id}", "42")
            .retrieve()
            .toEntity(OrderDto.class);

        assertEquals(200, response.getStatusCode().value());
        assertNotNull(response.getBody());
        assertEquals("42", response.getBody().id());
        server.verify();
    }
}
```

The test example **intentionally** uses a plain builder to isolate testing the Java API. To confirm Spring Boot's customizers were applied, test inside a **Spring context**, injecting the Boot-configured builder or client bean instead of constructing `RestClient.builder()` in the test method.

### 13.2. `@RestClientTest` and test slices

Spring Boot supports testing clients via test slices such as `@RestClientTest` in compatible versions. This is useful when you need to:

- Verify the adapter bean is created from the `RestClient.Builder` provided by Spring Boot.
- Bind `MockRestServiceServer` to assert request methods, paths, headers, and responses.
- Load only the configurations required for the client, reducing overhead compared to the full application.

If the adapter uses `@ConfigurationProperties`, a token provider, or custom beans, those required components must be brought into the test slice via `@Import`/`@EnableConfigurationProperties` or an appropriate test configuration. Do not work around a "missing bean" error by replacing the Boot-managed builder with a plain builder and then claiming auto-configuration has been tested.

### 13.3. Test matrix

| Test case | What to verify |
| --- | --- |
| Boot-injected builder | Shared customizers are applied; client is not created via `RestClient.create()` |
| Two different partners | Base URL and Authorization are not mixed up |
| GET `200` + JSON | DTO matches schema and passes validation |
| GET `200` + empty body | Does not turn into an empty DTO if the contract requires an object |
| GET `404` | `retrieve()` takes the default error branch or configured `onStatus` |
| POST `201` + `Location` | Response status/headers are read and keys are not reused across intents |
| POST timeout after server commit | Does not auto-resend without deduplication/reconciliation |
| PATCH `204` + ETag | Transport supports PATCH, handles empty body, and extracts header |
| `412 Precondition Failed` | Preserves ETag/conflict, does not drop `If-Match` |
| `429` with `Retry-After` | Bounded retry, does not exceed deadline |
| `503` returning HTML or empty body | Preserves status, does not parse as success DTO |
| DNS/TLS/connect/read timeout | Distinguishes I/O errors from HTTP statuses |
| Invalid CA certificate or hostname | Does not accept TLS just to make the request succeed |
| High-concurrency connections | Verifies concurrency/pooling limits and timeouts |
| Observation/tracing | Metrics/tracing emitted when enabled, without leaking tokens or sensitive data |
| Credential/SSL rotation | Client uses new configuration per procedure, without leaking old connections |

**Distinguish mocks from real transport:** `MockRestServiceServer` checks serialization, headers, and statuses, but **does not prove** actual timeouts, TLS, pooling, or PATCH support of the request factory. Those cases require an HTTP/HTTPS stub running on loopback or an authorized staging environment, using the same transport that real deployment uses.

## 14. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Always calling `RestClient.create()` in every adapter | Bypasses Boot-managed builder/customizers, hard to align observability | Inject `RestClient.Builder` via DI |
| Using one mutable builder to configure multiple partners in parallel | Base URL/header leakage, unpredictable configuration | Use separate injection points or `clone()` |
| Putting a partner's Bearer token in a global customizer | Credential leakage to other endpoints | Per-request header or per-client interceptor |
| Assuming an available builder implies safe timeouts | Requests hang indefinitely, thread exhaustion | Verify actual request factory and timeouts |
| Overriding the request factory without evaluation | Loses pooling, desired PATCH/TLS/HTTP version support | Base on verified transport, backed by tests |
| Using `retrieve().body(...)` and treating `null` as not found | Masks `200` missing required data | Validate status/body per contract |
| Using `exchange(...)` and forgetting to classify 4xx/5xx | Returns false success on error status | Handle status explicitly in callback |
| Retrying every `503` via an interceptor | Duplicates payment or update POSTs | Retry with idempotency context and budget |
| Logging raw URLs/bodies/tokens in traces | Information leakage and increased metric cardinality | Route templates, redaction, and safe metadata |
| Testing only with HTTP mocks | Misses TLS, timeout, and connection pool bugs | Add tests on real transport |

## 15. Applied exercises

A system integrates three partners: **Catalog**, **Order**, and **Payment**. Catalog uses GET, Order uses POST to create orders with an idempotency key, and Payment uses mTLS and returns `202 Accepted` for asynchronous processing.

**Question 1.** How should the three clients be created to preserve Boot's observability configurations?

**Answer:** Define separate `RestClient` beans for each partner using the `RestClient.Builder` injected from Spring Boot, add the appropriate base URL/transport/credentials, and inject each bean into its adapter via `@Qualifier` or bean name.

**Question 2.** Should `defaultHeader("Authorization", "...")` be configured in a shared `RestClientCustomizer` for all three clients?

**Answer:** No. Each partner has different secrets and trust scopes; credentials should be scoped to the exact client/request. A shared customizer can be used for user-agent, observation, or truly application-wide rules.

**Question 3.** The Order API times out after POST, yet the request body is still in memory. Is that sufficient to retry?

**Answer:** Not yet. You need to know whether the server supports an idempotency key/reconciliation; having a replayable body does not prove business-level safety.

**Question 4.** If you only need status `204` from a PATCH and no DTO, which `RestClient` method should be used?

**Answer:** `patch().uri(...).retrieve().toBodilessEntity()`, which allows reading the status and ETag from `ResponseEntity<Void>`. A transport that supports PATCH must be used.

**Question 5.** `GET` receives `503` but the body is gateway HTML. Should this be treated as a JSON error and retried?

**Answer:** Preserve `503` as the downstream HTTP error, record that the body does not match the expected media type, and then apply retries according to method, idempotency, and deadline; do not lose the status just because the error body cannot be parsed.

**Question 6.** Tests with `MockRestServiceServer` pass, but production fails on PATCH. What could be the cause?

**Answer:** The mock does not use a real transport; the production request factory may not support PATCH, or a proxy/gateway configuration may block the method. It must be tested against a real HTTP server using the exact request factory.

## 16. Pre-deployment checklist

- [ ] Use the Spring Boot-injected `RestClient.Builder` rather than creating plain builders in every adapter when auto-configuration is needed.
- [ ] Configure base URLs via `@ConfigurationProperties`/environment and scope clients per partner.
- [ ] Never mutate a shared mutable builder from multiple threads or leak headers/base URLs between clients.
- [ ] Verify shared customizers only contain policies applicable to every client.
- [ ] Keep Bearer tokens/API keys/client certificates scoped to the proper origin and lifecycle; never log secrets.
- [ ] Verify the actual request factory, PATCH support, proxy, TLS, connection reuse, and timeouts.
- [ ] Enforce an overall deadline and concurrency limit suited to `RestClient`'s blocking threads.
- [ ] Distinguish `retrieve()` from `exchange()`, preserving status, headers, body, and HTTP errors.
- [ ] Explicitly handle empty `200`, `204`, `404`, `409`, `412`, `429`, `503`, and I/O errors.
- [ ] Base retries on operation semantics, idempotency keys, body replayability, and retry budgets; do not blindly retry POSTs.
- [ ] Verify observation/tracing is enabled and applied to Boot-managed clients; metrics must not contain sensitive data.
- [ ] Have unit/slice tests for builders, headers, codecs, statuses, and HTTP stub tests for TLS, transport, timeouts, PATCH, and abnormal networks.
- [ ] Have plans for config changes, token refresh, certificate rotation, and transport resource shutdown.

**Key takeaway:** Spring Boot-managed `RestClient.Builder` is a **consistent configuration starting point**, not an HTTP client that inherently knows every partner's contract. Use the injected builder to retain customizers/observation, build a dedicated `RestClient` per target, configure request factory/timeouts/TLS for the real environment, and handle statuses, bodies, and retries via business rules. Done right, Spring `RestClient`'s fluent API keeps integration code concise while preserving reliability and operability.
