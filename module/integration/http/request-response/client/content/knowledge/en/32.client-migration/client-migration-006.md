# Migrating Hand-Written Clients to HTTP Interface or OpenFeign

A Java service currently calls partner APIs using hand-written classes: manually assembling URIs, creating `HttpRequest`s, attaching headers, parsing JSON, converting statuses into exceptions, and adding retries inside a shared helper. Over several years, each partner accumulated its own variation; some configure timeouts per request, some on the client, and some have no timeout at all. The team wants to migrate to Spring HTTP Interface or Spring Cloud OpenFeign to cut boilerplate and make contracts clearer.

This is an **adapter architecture change**, not merely swapping HTTP calling syntax. If you replace `client.send(...)` with an interface proxy while forgetting proxies/TLS, authentication, URI encoding, status mapping, retries, connection pools, metrics, and deadlines, the service may compile and pass unit tests while production behavior shifts underneath.

This lesson belongs to the **Client Migration** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module: designing reliable HTTP clients for service integration from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and abnormal network testing; practicing JDK `HttpClient`, Spring `RestClient`/`WebClient`, and related client abstractions. This lesson focuses on **migrating hand-written clients to Spring HTTP Interface or OpenFeign**, preserving wire and operational behavior throughout migration. `SPECIAL_NOTE` is empty.

> **Principle:** Before changing the implementation, document the current HTTP contract and error behavior. After migration, identical inputs must yield identical request semantics, auth boundaries, deadline/retry policies, and domain outcomes—except for explicitly reviewed intentional changes.

## 1. Two Declarative Options Are Not the Same Product

Spring Framework offers **HTTP Service Clients (HTTP Interfaces)**: declare a Java interface using annotations like `@HttpExchange`, `@GetExchange`, and `@PostExchange`, then generate a proxy via `HttpServiceProxyFactory` and an adapter/connector such as `RestClient`, `WebClient`, or `RestTemplate`.

**Spring Cloud OpenFeign** integrates OpenFeign into the Spring Cloud ecosystem. Interfaces use `@FeignClient`, `@RequestMapping`/`@GetMapping`/`@PostMapping`, Spring MVC contract annotations, and extensions such as `RequestInterceptor`, `ErrorDecoder`, `Retryer`, load balancing, and circuit breaker integration depending on config/version.

| Criterion | Spring HTTP Interface | Spring Cloud OpenFeign |
| --- | --- | --- |
| API Origin | Spring Framework | Spring Cloud OpenFeign + OpenFeign core |
| Contract Declaration | `@HttpExchange`, `@GetExchange`, `@PostExchange` | `@FeignClient`, Spring MVC mapping annotations |
| Transport | Adapter for `RestClient`, `WebClient`, `RestTemplate` | Feign client + configured `Client`/transport |
| Blocking/reactive | Depends on adapter and supported return types | Spring Cloud OpenFeign is primarily blocking |
| Service discovery/load balancing | Configured via transport/LoadBalancer integration as appropriate | Integrated with Spring Cloud LoadBalancer when enabled |
| Error mapping | Adapter status handlers/response exceptions | `ErrorDecoder` |
| Request customization | `RestClient` interceptors, `WebClient` filters, adapters | `RequestInterceptor`, capabilities, client config |
| Retry | Owned by transport/application policy | Feign `Retryer`; Spring Cloud defaults must be verified |
| Circuit breaker | Integrated per application architecture | Integrates with Spring Cloud CircuitBreaker with matching starter/flags |
| Version alignment | Follows Spring Framework/Spring Boot BOM | Must match Spring Cloud release train to Spring Boot |
| Ecosystem coupling | Framework-level abstraction | Adds Spring Cloud/Feign dependencies and conventions |

Neither option is universally better. HTTP Interface fits when an app already uses Spring Framework clients and wants a thin declarative contract with a free choice of transport. OpenFeign fits when the system already uses Spring Cloud, relies on Feign conventions/LoadBalancer/capabilities, and the team understands those extension lifecycles.

### 1.1. Version Compatibility Must Be Checked First

- Spring Framework 6.0 introduced HTTP Interface and `HttpServiceProxyFactory`; adapters support `WebClient`/`RestTemplate` per API version.
- `RestClient` was introduced in Spring Framework 6.1; `RestClientAdapter` and `RestClient`-backed HTTP Interfaces work from that release onward.
- Spring Boot 3.x manages Spring Framework versions via its BOM. Never bump a single Spring Framework dependency manually if doing so breaks dependency management.
- Spring Cloud OpenFeign requires a Spring Cloud release train compatible with your Spring Boot release train. Use the matching BOM; never mix arbitrary versions of `spring-cloud-starter-openfeign`, Feign core, and Spring Framework.
- Examples in this lesson use Spring Framework 6.1+/Spring Boot 3.x syntax for `RestClient`, and the Spring Cloud OpenFeign 4.x annotation model for OpenFeign. Verify against your project's actual APIs/versions before copying.

Never use `latest` or ad-hoc version numbers in production builds. Use compatible Spring Boot/Spring Cloud BOMs and lock versions via dependency locks/CI per organizational policy.

## 2. When Should You Keep a Hand-Written Client?

Declarative interfaces reduce boilerplate yet do not automatically simplify complex clients. A hand-written adapter still makes sense when:

- The protocol is non-standard HTTP request/response (custom streaming, specialized request-signing canonicalization, complex streaming multipart).
- Request flows involve multi-step state machines, dynamic authentication, or one-shot streaming request bodies.
- Very fine-grained control over transport, pooling, cancellation, and backpressure is required.
- The client is a foundational library needing multi-framework/transport support without coupling to Spring.
- The new abstraction obscures critical observability/control points of the current transport.

Conversely, a gateway calling a handful of endpoints with stable URI/header/body/status contracts is usually a good fit for HTTP Interface or OpenFeign. Never introduce an interface for every HTTP call solely to save a few lines; the abstraction must clarify **contract, testability, and ownership**.

### 2.1. Initial Decision Tree

```mermaid
flowchart TD
    A["Existing hand-written client"] --> B{"App uses Spring Framework?"}
    B -->|No| C["Keep adapter / pick standalone client library"]
    B -->|Yes| D{"Already using Spring Cloud OpenFeign?"}
    D -->|Yes| E{"Need Feign ecosystem / LoadBalancer?"}
    E -->|Yes| F["Consider OpenFeign"]
    E -->|No| G["Consider HTTP Interface"]
    D -->|No| H{"Need end-to-end reactive?"}
    H -->|Yes| I["HTTP Interface + WebClient"]
    H -->|No| J["HTTP Interface + RestClient"]
    F --> K["Preserve contract, test, and migrate one adapter at a time"]
    G --> K
    I --> K
    J --> K
```

This is a decision aid, not a substitute for checking versions, support policies, and the project dependency graph. If a service already uses OpenFeign across many modules, introducing HTTP Interface for one client adds another operational model; benefits must outweigh that cost.

## 3. Hand-Written Client Example: Contracts Hidden in Code

An imperative client may look like this:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HandwrittenOrdersClient {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final String baseUrl;
    private final String token;

    public HandwrittenOrdersClient(
            HttpClient http,
            ObjectMapper mapper,
            String baseUrl,
            String token) {
        this.http = http;
        this.mapper = mapper;
        this.baseUrl = baseUrl;
        this.token = token;
    }

    public PartnerOrderDto getOrder(String id)
            throws IOException, InterruptedException {
        URI uri = URI.create(
            baseUrl + "/v1/orders/" + id);

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(3))
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + token)
            .GET()
            .build();

        HttpResponse<String> response = http.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 404) {
            throw new PartnerOrderNotFoundException(id);
        }
        if (response.statusCode() < 200 ||
                response.statusCode() >= 300) {
            throw new PartnerApiException(
                response.statusCode(), response.body());
        }
        return mapper.readValue(
            response.body(), PartnerOrderDto.class);
    }
}
```

This short snippet embeds many decisions:

1. String URI concatenation (can break if `id` contains `/`, `%`, `+`, or Unicode).
2. Token stored in a field, risking stale tokens and missing tenant isolation.
3. 3-second timeout is per request, not necessarily the overall operation deadline.
4. `404` is mapped specifically while other non-2xx statuses become a generic exception.
5. Raw error body is placed straight into the exception (risking PII/secret leakage).
6. No explicit proxy/TLS config in this class; it is hidden inside the injected `HttpClient`.
7. Retries/pooling/observability may live in another wrapper, invisible in this method.

During migration, **never accidentally drop required behaviors or blindly preserve unsafe ones just because they exist**. Classify each behavior as a contract to keep, an intentional bug fix, or an unimportant implementation detail.

Subsequent snippets assume corresponding DTO/command types exist in the adapter:

```java
import java.math.BigDecimal;

public record PartnerOrderDto(
    String id,
    String state) {}

public record CreateOrderRequest(
    BigDecimal amount,
    String currency) {}
```

In a real project, place each public top-level record in its own file and expand fields to match the actual request/response schema. `PartnerOrderMapper`, `PartnerOrder`, and custom exceptions are application domain types, not classes generated by Spring.

## 4. Inventory Before Designing the Interface

Before picking annotations, build a table for each operation:

| Item | What to Record | Example |
| --- | --- | --- |
| Operation | Use case/domain name | `getOrder(id)` |
| Method/URI | HTTP method, route template, query | `GET /v1/orders/{id}` |
| Encoding | Path/query rules, repeated parameters | How is ID `A/B` encoded? |
| Headers | `Accept`, `Content-Type`, tenant/correlation, custom | `Accept: application/json` |
| Authentication | Token source, audience/scope, refresh | OAuth2 client credentials |
| Request body | DTO, charset, multipart/streaming | JSON `CreateOrderRequest` |
| Response | DTO, status variants, empty body | 200 DTO, 404 domain not found |
| Error mapping | Status → domain exception | 429 rate limited, 503 unavailable |
| Timeout | Connect, response/read, operation deadline | Connect 1s, operation 3s |
| Retry | Status/exception, max attempts, jitter | GET 503 retry once |
| Redirect | Follow/stop, allowed origins | Stop by default |
| Transport | JDK, HC5, Reactor Netty, proxy, TLS | JDK HTTP/1.1 |
| Pool | Max connections, pending, idle eviction | Per partner |
| Observability | Metrics, traces, log redaction | operation + attempt metrics |
| Tests | Unit, wire, fault, contract | `MockWebServer` + sandbox |

### 4.1. Do Not Migrate Based on "It Looks Like That in Code"

A behavior might reside in:

- `HttpClient.Builder` or JVM system properties.
- `ClientHttpRequestFactory` / Apache HC5 pool.
- `WebClient` `ExchangeFilterFunction` / Reactor Netty `ConnectionProvider`.
- Feign `RequestInterceptor`, `ErrorDecoder`, `Retryer`.
- Spring Security OAuth2 client manager.
- Resilience4j retry/circuit breaker/bulkhead.
- Gateways/service meshes/forward proxies.
- Load balancers and DNS.

Inspect the exact beans/configurations injected in production and observe real requests. A single client class rarely tells the whole story.

## 5. Migrating to Spring HTTP Interface

HTTP Interface separates **contract declaration** from **transport implementation**. An interface describes methods, paths, queries, headers, and bodies; a proxy generated by `HttpServiceProxyFactory` delegates requests to the configured adapter.

### 5.1. Declaring a Partner Contract

```java
import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;

@HttpExchange(
    url = "/v1",
    accept = MediaType.APPLICATION_JSON_VALUE)
public interface PartnerOrdersHttpApi {

    @GetExchange("/orders/{id}")
    PartnerOrderDto getOrder(
        @PathVariable("id") String id,
        @RequestHeader("Authorization") String authorization,
        @RequestHeader("X-Tenant-ID") String tenantId,
        @RequestParam(name = "include", required = false)
            List<String> include);

    @PostExchange(
        url = "/orders",
        contentType = MediaType.APPLICATION_JSON_VALUE)
    PartnerOrderDto createOrder(
        @RequestHeader("Authorization") String authorization,
        @RequestHeader("Idempotency-Key") String idempotencyKey,
        @RequestBody CreateOrderRequest request);
}
```

Annotations:

- `@HttpExchange` sets base URL/path, default headers, content type, and accept across the contract.
- `@GetExchange`/`@PostExchange` declare HTTP method and path.
- `@PathVariable` populates path segments via the framework's URI builder.
- `@RequestParam` maps query parameters; for collections, verify how repeated values serialize per contract.
- `@RequestHeader` passes per-call headers; handy for request-scoped tenant/token/correlation values.
- `@RequestBody` serializes the payload using the adapter's message converters/codecs.

Specify parameter names explicitly (`@PathVariable("id")`, `@RequestParam(name="include")`) to avoid relying on the compiler `-parameters` flag or parameter names across builds. Test IDs with reserved characters and repeated query values.

### 5.2. Creating the Proxy With `RestClientAdapter` (Spring Framework 6.1+)

```java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

@Configuration(proxyBeanMethods = false)
class PartnerOrdersHttpInterfaceConfig {

    @Bean
    PartnerOrdersHttpApi partnerOrdersHttpApi(
            RestClient.Builder bootBuilder,
            @Value("${partners.orders.base-url}") String baseUrl) {

        var jdk = java.net.http.HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .followRedirects(
                java.net.http.HttpClient.Redirect.NEVER)
            .build();

        var requestFactory =
            new JdkClientHttpRequestFactory(jdk);
        requestFactory.setReadTimeout(Duration.ofSeconds(3));

        RestClient restClient = bootBuilder
            .baseUrl(baseUrl)
            .requestFactory(requestFactory)
            .build();

        var adapter = RestClientAdapter.create(restClient);
        var factory = HttpServiceProxyFactory
            .builderFor(adapter)
            .build();

        return factory.createClient(PartnerOrdersHttpApi.class);
    }
}
```

This configuration illustrates Spring Framework 6.1+; `JdkClientHttpRequestFactory`/request factory timeout APIs depend on version and JDK transport. Connect and read timeouts **do not replace a total operation deadline**. When production uses Apache HC5 or a custom factory, wire that exact factory instead of defaulting to JDK. If the Boot-injected builder includes customizers/observability, calling `requestFactory(...)` may replace the default transport; verify metrics, TLS, proxy, and interceptors afterward.

### 5.3. Calling the Client From a Domain Gateway

```java
import java.util.List;
import org.springframework.stereotype.Component;

@Component
public class PartnerOrdersGateway {
    private final PartnerOrdersHttpApi api;
    private final PartnerTokenProvider tokens;
    private final TenantContext tenantContext;

    public PartnerOrdersGateway(
            PartnerOrdersHttpApi api,
            PartnerTokenProvider tokens,
            TenantContext tenantContext) {
        this.api = api;
        this.tokens = tokens;
        this.tenantContext = tenantContext;
    }

    public PartnerOrder getOrder(String id) {
        var dto = api.getOrder(
            id,
            "Bearer " + tokens.currentAccessToken(),
            tenantContext.requiredTenantId(),
            List.of("items"));
        return PartnerOrderMapper.toDomain(dto);
    }
}
```

The gateway isolates DTOs/partner schemas at the adapter boundary, mapping to domain types so the rest of the app stays decoupled from partner APIs. **Never store access tokens in singleton fields or default annotations** if tokens change per tenant or expire. Token providers must issue credentials matching the caller's audience/scope; never share one token across unrelated requests.

### 5.4. Mapping Statuses to Domain Exceptions at the Transport Boundary

HTTP Interface methods returning DTOs normally throw adapter response exceptions on HTTP error statuses unless a handler is configured. Set status handlers on `RestClient`:

```java
import org.springframework.web.client.RestClient;

RestClient client = bootBuilder
    .defaultStatusHandler(
        status -> status.value() == 404,
        (request, response) -> {
            throw new PartnerOrderNotFoundException();
        })
    .defaultStatusHandler(
        status -> status.value() == 429 ||
                  status.value() == 503,
        (request, response) -> {
            throw new PartnerTemporarilyUnavailableException(
                response.getStatusCode());
        })
    .build();
```

This status-mapping snippet must be combined with the `baseUrl`, request factory, and proxy/TLS settings of `RestClient` above. Never collapse all 4xx/5xx into a single exception if callers distinguish not-found, rate-limited, validation, authentication, and transient failures. Error bodies may hold PII; parse only allowlisted fields and redact logs.

### 5.5. When Response Headers/Status Are Needed, Not Just the DTO

An operation sometimes needs `ETag`, `Location`, `Retry-After`, or the response status:

```java
import org.springframework.http.ResponseEntity;

@GetExchange("/orders/{id}")
ResponseEntity<PartnerOrderDto> getOrderWithMetadata(
    @PathVariable("id") String id);
```

Choose return types supported by your API and adapter/version; verify behavior on empty bodies/204. If the domain only needs the DTO, do not let `ResponseEntity` leak into the service layer. Map metadata into an explicit gateway result/domain type.

## 6. HTTP Interface With `WebClient` When Reactive Is Needed

HTTP Interface can also be backed by `WebClient` via `WebClientAdapter`, keeping contract annotations while changing transport/reactive lifecycle.

### 6.1. Declaring a Reactive Contract

```java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Mono;

@HttpExchange("/v1")
public interface ReactivePartnerOrdersApi {
    @GetExchange("/orders/{id}")
    Mono<PartnerOrderDto> getOrder(
        @PathVariable("id") String id);
}
```

Never mix `Mono`/`Flux` into an interface proxied by blocking `RestClientAdapter`. Keep adapters and return types consistent; `WebClientAdapter` is the reactive choice. If the application is blocking end-to-end, do not convert the entire flow to reactive merely to use declarative annotations.

### 6.2. Creating a Proxy From `WebClient`

```java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.netty.http.client.HttpClient;

@Configuration(proxyBeanMethods = false)
class ReactivePartnerOrdersConfig {
    @Bean
    ReactivePartnerOrdersApi reactivePartnerOrdersApi(
            WebClient.Builder bootBuilder,
            @Value("${partners.orders.base-url}") String baseUrl) {
        HttpClient transport = HttpClient.create()
            .responseTimeout(Duration.ofSeconds(3));
        WebClient webClient = bootBuilder
            .baseUrl(baseUrl)
            .clientConnector(
                new ReactorClientHttpConnector(transport))
            .build();
        var adapter = WebClientAdapter.create(webClient);
        return HttpServiceProxyFactory.builderFor(adapter)
            .build()
            .createClient(ReactivePartnerOrdersApi.class);
    }
}
```

`responseTimeout` is a transport response timeout per Reactor Netty semantics, not a total logical deadline spanning queues, retries, and backoff. Production config also needs appropriate proxy/TLS/connection provider/metrics settings and verification of Boot customizers. When creating a `Mono`, the request normally starts only upon subscription; tests must subscribe and await a terminal signal.

### 6.3. Avoid Calling `.block()` on Event-Loops

Reactive gateways should return `Mono<PartnerOrder>`/`Flux<...>` and compose end-to-end. If a servlet/blocking caller needs a result, that boundary can intentionally block on an appropriate thread with an explicit timeout; **never** call `.block()` inside a Reactor event-loop or a callback running on a Netty event-loop. Migrating from blocking to reactive requires a dedicated plan for thread models, cancellation, and context propagation.

## 7. Migrating to Spring Cloud OpenFeign

OpenFeign creates client proxies from interfaces annotated with `@FeignClient`. Spring Cloud OpenFeign integrates with the Spring Environment, Spring MVC annotations, and Feign extensions; actual transport depends on the client implementation/auto-configuration and classpath dependencies.

### 7.1. Dependencies and Enabling Scanning

In Maven, import the Spring Cloud BOM compatible with your Spring Boot version, then add the starter:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-dependencies</artifactId>
      <version><!-- compatible release train --></version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-openfeign</artifactId>
  </dependency>
</dependencies>
```

Select the BOM version from your project's official Spring Boot/Spring Cloud compatibility matrix. Never paste an arbitrary version number or bump Feign core independently.

```java
import org.springframework.cloud.openfeign.EnableFeignClients;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.SpringApplication;

@SpringBootApplication
@EnableFeignClients(basePackages = "com.example.integration.partner")
public class IntegrationApplication {
    public static void main(String[] args) {
        SpringApplication.run(
            IntegrationApplication.class, args);
    }
}
```

Scope `basePackages` or list client classes explicitly to avoid scanning unrelated interfaces outside the module. Never enable Feign scanning across the entire root package if the application holds test clients, internal interfaces, or unrelated configs.

### 7.2. Declaring a Feign Contract

```java
import java.util.List;
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.http.MediaType;

@FeignClient(
    name = "partner-orders",
    contextId = "partnerOrdersClient",
    url = "${partners.orders.base-url}",
    configuration = PartnerOrdersFeignConfiguration.class)
public interface PartnerOrdersFeignApi {

    @GetMapping(
        value = "/v1/orders/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE)
    PartnerOrderDto getOrder(
        @PathVariable("id") String id,
        @RequestHeader("Authorization") String authorization,
        @RequestHeader("X-Tenant-ID") String tenantId,
        @RequestParam(name = "include", required = false)
            List<String> include);

    @PostMapping(
        value = "/v1/orders",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    PartnerOrderDto createOrder(
        @RequestHeader("Authorization") String authorization,
        @RequestHeader("Idempotency-Key") String idempotencyKey,
        @RequestBody CreateOrderRequest request);
}
```

`name` identifies the service/client in the Feign context; `contextId` disambiguates configurations when multiple clients target the same service name. With `url` set, the client calls that URL directly; without `url`, Spring Cloud LoadBalancer resolves by service name when dependencies/integration are enabled. Do not assume `name="partner-orders"` automatically enables service discovery in every project.

### 7.3. Scoped Configuration for a Feign Client

```java
import feign.Request;
import feign.Retryer;
import feign.codec.ErrorDecoder;
import java.util.concurrent.TimeUnit;
import org.springframework.context.annotation.Bean;

// Intentionally omit @Configuration if this class is used
// exclusively via @FeignClient(configuration = ...).
public class PartnerOrdersFeignConfiguration {

    @Bean
    Request.Options partnerRequestOptions() {
        return new Request.Options(
            1, TimeUnit.SECONDS,
            3, TimeUnit.SECONDS,
            false);
    }

    @Bean
    Retryer partnerRetryer() {
        return Retryer.NEVER_RETRY;
    }

    @Bean
    ErrorDecoder partnerErrorDecoder() {
        ErrorDecoder defaults = new ErrorDecoder.Default();
        return (methodKey, response) -> {
            if (response.status() == 404) {
                return new PartnerOrderNotFoundException();
            }
            if (response.status() == 429 ||
                    response.status() == 503) {
                return new PartnerTemporarilyUnavailableException(
                    response.status());
            }
            return defaults.decode(methodKey, response);
        };
    }

}
```

`Request.Options` constructor signatures vary across Feign versions; this example uses the timeout + `TimeUnit` overload for its Feign version. Verify compilation/APIs against your BOM. `Retryer.NEVER_RETRY` is chosen here to **avoid accidentally doubling retries**; if the system requires retries, design a clear policy and test attempt counts at one single owner layer.

**Bean scoping:** if a per-client Feign configuration class is picked up globally by component scan as `@Configuration`, its beans can apply more broadly than intended. Keep it outside component scan or isolate its package/registration per Spring Cloud OpenFeign recommendations. Never accidentally apply one partner's error decoder or timeouts to all Feign clients. An auth interceptor is an alternative shown in Section 9.4; do not enable an interceptor and simultaneously pass the same headers as method parameters unless intended.

### 7.4. Path From Proxy to Domain

```java
import org.springframework.stereotype.Component;
import java.util.List;

@Component
public class PartnerOrdersFeignGateway {
    private final PartnerOrdersFeignApi api;
    private final PartnerOrderMapper mapper;
    private final PartnerTokenProvider tokens;
    private final TenantContext tenant;

    public PartnerOrdersFeignGateway(
            PartnerOrdersFeignApi api,
            PartnerOrderMapper mapper,
            PartnerTokenProvider tokens,
            TenantContext tenant) {
        this.api = api;
        this.mapper = mapper;
        this.tokens = tokens;
        this.tenant = tenant;
    }

    public PartnerOrder getOrder(String id) {
        PartnerOrderDto dto = api.getOrder(
            id,
            "Bearer " + tokens.currentAccessToken(),
            tenant.requiredTenantId(),
            List.of("items"));
        return mapper.toDomain(dto);
    }
}
```

This gateway passes token/tenant explicitly via method parameters; if using a `RequestInterceptor`, drop those two header parameters from the signature. **Choose one auth owner** to avoid duplicate headers. With dynamic tokens, an interceptor must fetch the token at request time rather than capturing an expiring token at bean creation.

### 7.5. OpenFeign `ErrorDecoder` Is Not `Retryer`

`ErrorDecoder` maps **non-2xx HTTP responses** into exceptions. `Retryer` decides whether to retry Feign-retryable exceptions. Returning a normal domain exception from `ErrorDecoder` usually does not trigger retries; retrying requires an explicit policy (such as `RetryableException`), idempotency, and a budget. Never mark all 503s retryable by default.

Spring Cloud OpenFeign provides its own defaults, including Spring Cloud retry behavior vs. Feign core. **Never rely on implicit defaults:** explicitly configure `Retryer.NEVER_RETRY` when Feign should not retry, or a bounded `Retryer` when Feign owns retries. Check SDK, application service, and Resilience4j retries so attempts do not multiply across layers.

## 8. Annotation Mapping: Similar Names Do Not Guarantee Identical Semantics

| Purpose | HTTP Interface | OpenFeign |
| --- | --- | --- |
| Base contract | `@HttpExchange("/v1")` | `@FeignClient(..., url=...)` + path in mappings |
| GET | `@GetExchange("/orders/{id}")` | `@GetMapping("/v1/orders/{id}")` |
| POST | `@PostExchange(...)` | `@PostMapping(...)` |
| Path variable | `@PathVariable("id")` | `@PathVariable("id")` |
| Query parameter | `@RequestParam("include")` | `@RequestParam("include")` |
| Request header | `@RequestHeader("X-Tenant-ID")` | `@RequestHeader("X-Tenant-ID")` |
| Request body | `@RequestBody` | `@RequestBody` |
| Content negotiation | `accept`/`contentType` on exchange | `produces`/`consumes` on mapping |
| Client-specific config | Adapter/transport beans | `configuration` on `@FeignClient` |
| Error mapping | `RestClient`/`WebClient` status handler | `ErrorDecoder` |
| Retry | Transport/application layer | Feign `Retryer` and/or application layer |

### 8.1. Differences Requiring Concrete Tests

- **Base path:** HTTP Interface can place a base path on type-level `@HttpExchange("/v1")`; Feign often combines URL/name with paths on mappings. Avoid duplicating `/v1`.
- **Parameter names:** specify names explicitly in annotations; compiler flags/reflection metadata may differ across modules.
- **Collections:** `List<String>` in queries may generate repeated parameters while servers expect comma-delimited values. Test the actual URI.
- **Optional/null:** null query/header/body parameters may be omitted, serialized empty, or cause errors depending on annotations/encoders. Verify the contract.
- **Media types:** `accept`, `produces`, `contentType`, and `consumes` are not arbitrarily interchangeable; request body encoding and response negotiation are opposite directions.
- **Response types:** DTO, `ResponseEntity<T>`, `void`, `Mono<T>`/`Flux<T>` depend on the adapter. Specifically test `204 No Content` and empty bodies.
- **Multipart/streams:** encoders and replayability differ; test payload bytes/boundaries and retry policies.
- **URI encoding:** URI builders and Feign encoders may encode reserved characters differently; never infer wire parity from matching annotation names.

### 8.2. Do Not Share One Interface to Mask Transport Differences

A contract can be reused across blocking/reactive adapters if return types and APIs fit; however, creating multiple proxies for one interface does not guarantee matching timeouts, pools, retries, or auth. Configure transports explicitly and maintain separate integration tests for each transport in use.

## 9. Keeping Authentication and Tenant Context Properly Scoped

This is one of the riskiest migration bugs: the old client fetched a fresh token per request while the new declarative client captured a token at bean initialization; or a `RequestInterceptor` reads `ThreadLocal` while requests execute on another thread.

### 9.1. Three Ways to Supply Credentials

| Approach | When Suitable | Risk |
| --- | --- | --- |
| Method parameter `@RequestHeader` | Explicit token/tenant per operation | Longer interface signatures; callers must supply correctly |
| `RestClient` interceptor / `WebClient` filter | Centralized auth provider, clear client scope | Must ensure token is fetched at request time |
| Feign `RequestInterceptor` | Auth applies to all calls on one Feign client | Interceptor may become global or suffer context propagation bugs |

Never put a static access token into `defaultHeader("Authorization", "...")` on a singleton client if the token expires/refreshes or serves multiple tenants. Static headers are only reasonable for truly fixed credentials rotated securely and belonging to one partner identity.

### 9.2. Token Providers Must Resolve Tokens per Request Context

A simple abstraction:

```java
public interface PartnerTokenProvider {
    String currentAccessToken();
}

public interface TenantContext {
    String requiredTenantId();
}
```

Production implementations may use Spring Security OAuth2 Client or an internal token service; these interfaces clarify dependencies. If tokens are issued per registration/tenant, methods should accept the principal/tenant or rely on controlled context propagation. Never assume `ThreadLocal` carries automatically across `CompletableFuture`, Reactor schedulers, or Feign async executors.

### 9.3. HTTP Interface: Per-Call Headers

`PartnerOrdersHttpApi` in Section 5 passes `Authorization` and `X-Tenant-ID` as parameters. This makes credential boundaries easy to audit. To keep headers out of method signatures, attach a `ClientHttpRequestInterceptor` to `RestClient` or an `ExchangeFilterFunction` to `WebClient` injecting the token provider; tests must prove tokens are fetched **per request**, not once at startup.

### 9.4. OpenFeign: `RequestInterceptor` Is Not a Token Cache

```java
import feign.RequestInterceptor;

RequestInterceptor authInterceptor(
        PartnerTokenProvider tokens,
        TenantContext tenant) {
    return template -> {
        String token = tokens.currentAccessToken();
        template.removeHeader("Authorization");
        template.header("Authorization", "Bearer " + token);
        template.removeHeader("X-Tenant-ID");
        template.header("X-Tenant-ID", tenant.requiredTenantId());
    };
}
```

Feign interceptors generally run while building each request; providers must be thread-safe and return context-appropriate tokens. If `TenantContext` uses a servlet `ThreadLocal`, verify context propagation on all execution paths. Never store tokens in interceptor fields, never log `RequestTemplate.headers()`, and never attach an admin token for all callers.

### 9.5. Redirects and Credential Forwarding

Migration can alter redirect defaults. Keep `Redirect.NEVER` during initial triage if the legacy client stopped on 3xx. If the old client followed redirects, document:

- 301/302/303/307/308 status and method/body behavior.
- Same-origin vs. cross-origin; whether scheme/host/port changes.
- Whether `Authorization`/`Cookie` are forwarded or stripped.
- Whether body publishers are replayable.
- Redirect loops/max hops and HTTPS → HTTP downgrades.

Never enable automatic redirect following on Bearer-authenticated clients without an allowlist and cross-origin tests. Never let partner A's credentials reach origin B.

## 10. Timeouts: Preserve Both Attempt Timeouts and Operation Deadlines

An old config might set a 1s connect timeout and 3s request timeout; migrating to Feign `Request.Options` or Reactor Netty `responseTimeout` does not automatically keep identical semantics.

### 10.1. Separating Timeout Types

| Budget | What It Protects | Typical Configuration Layer |
| --- | --- | --- |
| DNS/route | Name resolution and route discovery | Resolver/runtime/network |
| Connect timeout | Establishing new TCP/TLS connection | JDK/HC5/Netty request factory |
| Pool acquire timeout | Waiting for connection/stream slot | Connection provider/pool |
| Response/read timeout | Waiting for response or bytes per transport | Request factory/Netty/Feign options |
| Per-attempt timeout | Single HTTP exchange | Request/transport |
| Logical operation deadline | Entire use case including queues, attempts, backoff, decode | Application/gateway/resilience layer |

Never add individual timeouts together assuming the sum stays under a deadline. If a caller has a 2s budget—and pool acquire takes 500 ms, attempt 1 times out at 1s, backoff takes 300 ms, and attempt 2 receives another full 1s—total time exceeds 2s. Every new attempt must compute and use the **remaining budget**.

### 10.2. OpenFeign `Request.Options`

`Request.Options` configures connect/read timeouts for a Feign client per version/transport. It **does not enforce** a logical deadline spanning retries or application queues. To preserve legacy behavior, reconcile connect/read timeouts, redirects, pool acquires, TLS handshakes, and total operation budgets separately.

### 10.3. `RestClient`/JDK Request Factory

With HTTP Interface backed by `RestClient`, the request factory dictates how connect/read timeouts operate. `JdkClientHttpRequestFactory` wraps JDK `HttpClient`; the Apache HC5 factory has different pool and timeout configs. Do not change factories without verifying proxy, TLS, response body streaming, redirects, pooling, and metrics.

### 10.4. `WebClient`/Reactor Netty

`responseTimeout` is a transport-specific response timeout; `.timeout(Duration)` on `Mono`/`Flux` is a reactive operator timeout. Pool acquire timeout is yet another layer. Maintain an outer operation deadline and cancellation cleanup. Never assign the same number to every layer assuming exceptions pinpoint which layer expired.

### 10.5. Testing Deadlines During Migration

Create an upstream stub delaying headers/body and verify:

1. Client timeout triggers per policy.
2. Test harness itself uses a bounded wait timeout.
3. No orphaned requests/retries remain after the deadline.
4. Connection/stream resources are released per transport contract.
5. Errors map to the right category (`timeout`, `not-found`, `rate-limited`, `decode`).

Test with `MockWebServer` or WireMock using response delays; never hit "unresponsive" Internet IPs to test connect timeouts. A delayed-headers test does not prove TCP connect timeouts.

## 11. Retries, Circuit Breakers, and Load Balancing Need One Owner

Migrating from a hand-written client to a declarative proxy easily causes **stacked retries**:

```text
Application service: retry 2 times
  -> OpenFeign Retryer: retry 2 times
      -> HTTP SDK/transport: retry once

Worst-case attempts may multiply across layers.
```

Do not count retries in just one class. Assign clear ownership:

| Policy | Recommended Owner | Required Tests |
| --- | --- | --- |
| HTTP status → domain error | Client adapter/`ErrorDecoder` | 404/429/503 mapping |
| Business operation retry | One application/resilience layer | Total attempts + deadline |
| Transport-level retry | Only when semantics & idempotency are explicit | Wire attempts and body replay |
| Circuit breaker | One layer protecting upstream | State transitions, open rejection |
| Bulkhead/concurrency | Service/partner quota boundary | Active/pending/reject behavior |
| Load balancing | Spring Cloud LoadBalancer/transport | Instance selection, cross-instance retries |

### 11.1. Idempotency and Body Replayability

- GET is normally safe/idempotent per contract; still subject to rate limits.
- PUT can be idempotent per resource semantics; body must be replayable.
- POST mutations must not auto-retry on timeouts when outcomes are unclear; use stable idempotency keys and reconciliation.
- One-shot multipart/streaming bodies may not replay after redirects/retries.
- TLS trust failures, scope-related 401/403s, and contract 400/415s must not be retried blindly.

### 11.2. OpenFeign Retry Behavior Must Be Explicit

Spring Cloud OpenFeign may default to `Retryer.NEVER_RETRY`, differing from Feign core defaults. Configure it explicitly so readers never guess; when retries live at the application layer, keep Feign retries disabled. If Feign owns retries, use a bounded `Retryer` with backoff/jitter, `Retry-After`, and remaining deadline; assert actual request counts on a server stub.

### 11.3. Circuit Breakers Do Not Replace Retry Policies

Circuit breakers stop calling an upstream once health thresholds trip; retries re-attempt transient failures. When a breaker is `OPEN`, never retry local rejections as if they were remote 503s. If integrating Spring Cloud CircuitBreaker with Feign, check active starters/flags and fallback behavior; fallbacks must never fabricate fake data making callers believe transactions succeeded.

### 11.4. Load Balancing Changes Destination Semantics

When Feign uses a service name instead of a static URL, Spring Cloud LoadBalancer picks instances and retries/failovers may target different instances. When HTTP Interface uses `RestClient`/`WebClient`, load balancing must be integrated per transport/framework version if needed. Do not compare a static-URL client against a service-discovery client and blame latency deltas on annotations.

## 12. Connection Pooling and Transport Lifecycle

HTTP Interface is a proxy abstraction, not a connection pool. Pooling is governed by the transport adapter:

| HTTP Interface Adapter | Common Transport | Configs to Check |
| --- | --- | --- |
| `RestClient` + JDK factory | JDK `HttpClient` | Connection reuse, redirects, proxy, connect/request timeouts, HTTP version |
| `RestClient` + Apache factory | Apache HttpClient 5 | Max total/per-route, pending lease, idle eviction, TLS, proxy |
| `WebClient` + Reactor Netty | Reactor Netty | `ConnectionProvider`, max connections, pending acquire, response timeout, event-loop |
| `RestTemplate` adapter | Chosen request factory | Pool/timeout/SSL/proxy per factory |
| OpenFeign | Feign `Client` implementation | Apache HC5/OkHttp/default client, pool, timeout, retry, lifecycle |

Do not assume adding `spring-cloud-starter-openfeign` automatically enables Apache HC5 or OkHttp. Classpath dependencies, Spring Cloud versions, and properties dictate the Feign transport. Inspect the actual runtime `Client` and pool metrics.

### 12.1. One Client Instance per Upstream/Configuration Scope

Normally create one shared client/proxy bean per upstream/configuration scope; never build new clients per request, which breaks connection reuse and spikes TLS handshakes. However, never share mutable state like tenant tokens or cookie jars across callers. Separate:

- **Transport lifecycle:** shared, bounded, closed per application lifecycle.
- **Request identity:** supplied per request.
- **Operation context:** deadline, correlation, idempotency key per use case.
- **Response body:** consumed/closed per contract to avoid holding connections.

### 12.2. Pool Config Must Preserve Legacy Behavior

Record max total/per-route connections, max pending acquires, acquire timeouts, idle/lifetime, keep-alive, eviction, and HTTP/2 stream concurrency. Post-migration, monitor:

- Active/idle/pending connections.
- Acquire wait p95/p99 and timeouts.
- Connection churn/TLS handshake rate.
- In-flight requests and response latency.
- Upstream 429/503s as concurrency climbs.

Growing the pool does not increase upstream capacity; with tight partner quotas, larger pools cause faster overload.

### 12.3. Close Resources per Lifecycle

Spring-managed transport beans need corresponding cleanup (e.g., Reactor Netty `ConnectionProvider.dispose()` when created by the app). Never close a shared client after a single call. Never call newer JDK `close()` APIs in code targeting Java 17 if unsupported. Response streams must be consumed/closed per API; cancellation does not guarantee remote mutation rollback.

## 13. Proxy, TLS, mTLS, and Redirects During Migration

Switching abstractions can accidentally change transports and drop proxy/truststore/client-certificate settings:

| Factor | Verify Before/After |
| --- | --- |
| Forward proxy | Proxy host/port, scheme, credentials, no-proxy bypass |
| HTTPS `CONNECT` | `CONNECT` routing, 407 handling, tunnel timeout |
| TLS trust | CA roots/intermediates, corporate inspection CA |
| Hostname verification | SAN and URL hostname, never disable endpoint identification |
| SNI | Server name matching URI host |
| mTLS | Client certificate/key, key rotation, peer trust |
| TLS versions/ciphers | Supported protocols and policy |
| ALPN | HTTP/1.1 vs. HTTP/2 negotiation |
| Redirect | Same-origin/cross-origin, auth forwarding, downgrades |
| Egress IP | NAT/proxy/service mesh path, partner allowlist |

### 13.1. HTTP Interface Does Not Automatically Inherit Hand-Written JDK Client Config

If the old client used an `HttpClient` configured with an explicit `ProxySelector`, custom `SSLContext`, client certificate, `connectTimeout`, and `Redirect.NEVER`, building a new `RestClient` from the default builder **does not** inherit those settings. Pass the existing transport into `JdkClientHttpRequestFactory` where appropriate, or port configs to the new factory/connector and test real handshakes and routes.

### 13.2. OpenFeign Transport Also Needs Explicit Configuration

Feign `Client` may be JDK, Apache HC5, or OkHttp depending on versions/dependencies. Proxy/TLS/pooling settings must be wired onto the actual `Client` implementation; `Request.Options` does not configure CA trust or mTLS. Never assume `@FeignClient` reads all JVM/env proxy settings like `curl`.

### 13.3. Test TLS and Proxies After Changing Transport

At minimum:

- Local HTTPS stub with a test CA verifying trust chain and hostname checks.
- Negative tests for untrusted certificates/hostname mismatches.
- Proxy stub for HTTP and `CONNECT` paths if production uses a proxy.
- mTLS success/failure if upstreams demand client certificates.
- Cross-origin redirect tests proving `Authorization`/`Cookie` do not leak.
- Staging smoke tests over the real egress/proxy path before canary.

Never disable TLS verification or use trust-all to pass tests. Never commit private keys, truststore passwords, or production tokens into repositories.

## 14. Observability: Preserving Metric and Trace Continuity

A migration can keep responses working yet cause metrics to vanish or metric names/tags to shift, blinding on-call during upstream failures.

### 14.1. Track Both Operations and HTTP Attempts

| Signal | Purpose |
| --- | --- |
| Logical operation count/outcome | Did the caller receive a business outcome? |
| HTTP client request count/status | How many exchanges actually went out? |
| Attempt count per operation | Retry amplification |
| Operation latency p95/p99 | Includes acquire/retry/backoff per definition |
| HTTP attempt latency | Duration of each exchange |
| Pool active/pending/acquire | Saturation before sending |
| Circuit/bulkhead state | Local rejection vs. remote response |
| DNS/connect/TLS errors | Transport failures with no HTTP status |
| Decode/domain errors | Response arrived yet unusable |

HTTP Interface using `RestClient`/`WebClient` can integrate Spring/Micrometer observations depending on Boot version and builder/connector. OpenFeign can use Micrometer capabilities when dependencies/configs match. **Do not assume swapping clients preserves identical metric names, tag sets, or span topologies.** Compare dashboards and alert queries before/after.

### 14.2. Never Lose Trace Context

Check `traceparent` and baggage/correlation propagation across interceptors/filters/Feign capabilities and async contexts. Avoid putting order IDs, tenant IDs, raw URLs, tokens, or exception messages into metric labels. Ensure secret headers are redacted in logs/traces.

### 14.3. Logging Must Not Alter Payload Semantics

An interceptor that logs request bodies can buffer bodies or exhaust streams; streaming bodies after migration may no longer replay. Use structured logging at method/route/status/latency granularity, redacting secrets and sampling. Never enable full wire logging across production traffic to prove parity.

## 15. Test Strategy: Contract First, Transport Second

A migration test suite should prove **the same contract** and **the same operations** at every layer:

| Layer | Goal | Tools / Examples |
| --- | --- | --- |
| Mapper/domain unit | DTO → domain, invariants | Plain JUnit |
| Annotation/contract | Method/path/query/header/body | HTTP Interface/Feign proxy + local server |
| JSON codec | Naming, decimals, dates, nulls | Jackson configured `ObjectMapper` |
| HTTP status mapping | 404/409/429/503 → domain exceptions | `MockWebServer`/WireMock |
| Transport | Proxy/TLS/redirect/connection reuse | Local proxy + HTTPS stub |
| Reliability | Timeouts/retries/cancel/bulkhead | Delayed responses, resets, request counts |
| Observability | Metrics/spans/redaction | Spring context integration tests |
| Contract/provider | Partner API compatibility | OpenAPI/Pact/provider verification |
| Sandbox E2E | Real credentials/routes in test env | Approved partner sandbox |

### 15.1. Golden Request Comparison

From both old and new clients, send identical synthetic inputs to separate local stubs/recorders and compare:

- Method, request-target, query parameters, and encoding.
- Non-sensitive header names/values, auth header presence/scheme.
- `Content-Type`/`Accept`, JSON body trees/bytes per contract.
- Redirect hops and destinations.
- Attempt counts per logical operation.
- Status/error categories and domain outcomes.

Do not compare raw header order/case or JSON whitespace/property order unless required by contract; compare semantics. Never store `Authorization`/`Cookie`/PII in fixtures.

### 15.2. `MockRestServiceServer` Is Not an HTTP Socket

`MockRestServiceServer` is great for testing Spring request construction and status handling, yet intercepts at the request-factory boundary; it does not test DNS/TCP/TLS/proxying. For wire behavior, use `MockWebServer`/WireMock on an ephemeral loopback port and assert recorded requests. For HTTPS, use a test CA. For corporate proxies, test proxy `CONNECT` separately.

### 15.3. Test Both Positive and Negative Cases

- Valid 200 JSON and empty body/204.
- 404, 409, 401/403, 429/503.
- Invalid JSON schema, wrong `Content-Type`, oversized body.
- Path IDs with reserved characters; query collections/repeated values.
- Missing/expired tokens, tenant isolation.
- Cross-origin redirects, invalid TLS certs, proxy 407.
- Connect/response/pool acquire timeouts.
- Exact retry counts with preserved idempotency keys.
- Cancellation/stream closing and pool resource release.

### 15.4. HTTP Interface: Testing the Proxy Over Local HTTP Sockets

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class PartnerOrdersHttpInterfaceTest {
    @Test
    void preservesMethodPathQueryAndHeaders() throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {"id":"ord-42","state":"PAID"}
                """));
        upstream.start();

        try {
            RestClient restClient = RestClient.builder()
                .baseUrl(upstream.url("/").toString())
                .build();
            var adapter = RestClientAdapter.create(restClient);
            var factory = HttpServiceProxyFactory
                .builderFor(adapter).build();
            PartnerOrdersHttpApi api =
                factory.createClient(PartnerOrdersHttpApi.class);

            PartnerOrderDto result = api.getOrder(
                "42",
                "Bearer synthetic-test-token",
                "tenant-test",
                List.of("items"));

            assertEquals("ord-42", result.id());
            RecordedRequest sent = upstream.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("GET", sent.getMethod());
            assertEquals(
                "/v1/orders/42?include=items", sent.getPath());
            assertEquals("application/json",
                sent.getHeader("Accept"));
            assertEquals("Bearer synthetic-test-token",
                sent.getHeader("Authorization"));
            assertEquals("tenant-test",
                sent.getHeader("X-Tenant-ID"));
        } finally {
            upstream.shutdown();
        }
    }
}
```

This runs real HTTP over loopback sockets without calling production partners. It uses plain `RestClient` to isolate the contract; to prove **Boot-managed production transport**, inject the actual bean/builder in `@SpringBootTest`, override base URL via a dynamic property, and retain proxy/TLS/observability customizers under test.

### 15.5. OpenFeign: Integration Testing via Spring Context

For Feign, test the context-created proxy to verify `@EnableFeignClients`, named client configuration, `RequestInterceptor`, `ErrorDecoder`, and actual transport work together. Pattern:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.NONE)
class PartnerOrdersFeignIntegrationTest {
    static final MockWebServer upstream = new MockWebServer();

    static {
        try {
            upstream.start();
        } catch (IOException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    @DynamicPropertySource
    static void partnerUrl(DynamicPropertyRegistry registry) {
        registry.add(
            "partners.orders.base-url",
            () -> upstream.url("/").toString());
    }

    @Autowired
    PartnerOrdersFeignApi api;

    @BeforeEach
    void enqueueResponse() {
        upstream.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"id\":\"ord-42\",\"state\":\"PAID\"}"));
    }

    @Test
    void usesFeignProxyAndItsScopedConfiguration()
            throws Exception {
        PartnerOrderDto result = api.getOrder(
            "42", "Bearer synthetic-test-token",
            "tenant-test",
            java.util.List.of("items"));

        assertEquals("ord-42", result.id());
        var sent = upstream.takeRequest(2, TimeUnit.SECONDS);
        assertNotNull(sent);
        assertEquals("/v1/orders/42?include=items",
            sent.getPath());
        assertEquals("Bearer synthetic-test-token",
            sent.getHeader("Authorization"));
        assertEquals("tenant-test", sent.getHeader("X-Tenant-ID"));
    }

    @AfterAll
    static void stopServer() throws IOException {
        upstream.shutdown();
    }
}
```

This test passes synthetic credentials as method parameters without needing a token provider/interceptor. When testing a `RequestInterceptor` instead, create a test variant removing auth parameters from the interface and verifying the interceptor fetches tokens per request. The test application context still needs Feign scanning enabled for the right package.

`@DynamicPropertySource` needs the server URL before the Spring context initializes. Never start the server in `@BeforeEach` expecting the property to be read retroactively. If context caching interacts with differing URLs across test classes, manage context keys/lifecycles explicitly.

### 15.6. Testing Status Mapping and Attempt Counts

Enqueue 404/429/503 and assert domain exceptions per contract; for retries, enqueue 503 then 200, invoke the logical operation once, and assert the server received the exact expected request count. Also test with retries disabled to prove migration added no hidden attempts. Never assert only the final domain result.

## 16. Strangler Pattern Migration: Replacing One Adapter at a Time

You do not need to migrate an entire module in one release. Pick one small partner/client, introduce the new abstraction, and switch consumers incrementally via dependency injection. Keep the old client as fallback during canary.

### 16.1. Stages

```mermaid
flowchart TD
    A["Inventory + contract tests"] --> B["Build new declarative adapter"]
    B --> C["Wire tests + fault tests"]
    C --> D["Canary one consumer/traffic slice"]
    D --> E{"SLOs and behavior parity met?"}
    E -->|No| F["Rollback bean/feature flag"]
    F --> B
    E -->|Yes| G["Expand consumers/traffic"]
    G --> H["Monitor soak + partner errors"]
    H --> I["Remove old client after stabilization"]
```

### 16.2. Phase 0 — Freeze the Contract

Before writing the interface:

- Save redacted golden request/response fixtures.
- Define methods, URIs, headers, bodies, statuses, and domain mappings.
- Record timeout/retry/pool/proxy/TLS/auth behavior.
- Add tests for current error behaviors, including edge cases.
- Record baseline metrics and dashboard/alert queries.

If the old client has bugs, separate **behavior parity** from **bug fixes** as distinct changes or document them explicitly in a migration ADR. Never silently alter encoding, retries, or permission semantics.

### 16.3. Phase 1 — Build the New Adapter Without Changing Business Services

Maintain a domain-facing port interface:

```java
public interface OrdersPort {
    PartnerOrder getOrder(String id);
    PartnerOrder createOrder(CreateOrderCommand command);
}
```

Both implementations can coexist:

```java
@Component("handwrittenOrdersAdapter")
class HandwrittenOrdersAdapter implements OrdersPort { /* old */ }

@Component("declarativeOrdersAdapter")
class DeclarativeOrdersAdapter implements OrdersPort { /* new */ }
```

This is a structural sketch; never leave both ambiguously injectable. Select the bean via profile/property/qualifier/feature flag with clear ownership. Business services depend on `OrdersPort`, unaware whether HTTP Interface or Feign is behind it.

### 16.4. Phase 2 — Canary With One Traffic Source

Pick an authorized consumer, tenant, or traffic slice. Never run **shadow POST/PUT/DELETE** in parallel, as that executes side effects twice. Even for read-only GETs, shadow traffic consumes quotas/cost and must be authorized by the partner/staging setup, with properly scoped data/tokens.

Monitor:

- Success/error outcomes and domain payload parity.
- p50/p95/p99 operation latency.
- HTTP attempts per operation/retry amplification.
- Proxy/TLS/connect/read/pool acquisition errors.
- Partner 429/503s, rate limits, and egress sources.
- Metrics/trace continuity and secret redaction.

### 16.5. Phase 3 — Expand and Roll Back

Expand gradually once SLOs hold across a soak window. Keep a rollback path to the old client during the release window. Rollback must not lose idempotency keys or break data consistency. If schemas/contracts change simultaneously, use a separate backward-compatibility strategy.

### 16.6. Phase 4 — Remove the Legacy Client

Delete the hand-written code only when:

- Zero consumers/beans/configs still reference it.
- Zero retries/interceptors/pool beans exist solely for the legacy client.
- Tests/metrics/alerts have been ported and observed.
- Runbooks and ownership docs are updated.
- No rollback requirement remains, or another rollback mechanism is established.

Do not keep dual implementations indefinitely if doing so breeds config drift; equally, do not delete early before canary/soak finishes.

## 17. Migrating Configuration by Transport, Not by Annotation

During migration, group settings by **upstream client** and concrete transport. Example shared properties:

```yaml
partners:
  orders:
    base-url: https://api.partner.example
    connect-timeout: 1s
    response-timeout: 3s
    operation-deadline: 4s
    redirects: never
    retry:
      max-attempts: 1
    auth:
      registration-id: partner-orders
```

This is an illustrative application config structure; Spring Boot does not auto-bind these keys without matching `@ConfigurationProperties`/configuration. Never assume `response-timeout` and `operation-deadline` are the same value; they guard different boundaries.

### 17.1. One Owner per Setting

| Setting | Clear Owner |
| --- | --- |
| Base URL/service name | Environment/config service |
| Proxy route | Network/client transport config |
| Truststore/client cert | Security/SSL bundle config |
| Connect/read/pool timeouts | Transport config |
| Operation deadline | Gateway/application layer |
| Auth token acquisition | OAuth2/token provider |
| Retry budget | One resilience layer |
| Circuit breaker/bulkhead | Application resilience boundary |
| Metrics/tracing | Observation/telemetry configuration |
| Request contract | HTTP Interface/Feign interface |

Never blindly copy old properties under `spring.cloud.openfeign.*` or `WebClient` and ignore unmapped keys. Verify every setting is actually read by the new transport; otherwise migration silently falls back to defaults.

### 17.2. OpenFeign Properties and Bean Configuration

Spring Cloud OpenFeign supports per-client properties such as connect/read timeouts and logger levels. Config can come simultaneously from `@Configuration` classes, properties, `Request.Options` beans, or defaults. Precedence can shift based on properties like `spring.cloud.openfeign.client.default-to-properties`; check your exact release train and avoid declaring the same timeout in multiple places with unclear precedence.

Never enable `FULL` Feign logging in production when bodies/headers contain credentials or PII. Use lower log levels, redaction, and controlled sampling.

### 17.3. HTTP Interface Has No Built-In Per-Client Property Namespace

With HTTP Interface, you typically build individual `RestClient`/`WebClient` beans, adapters, and proxies. Name beans and configuration properties clearly per partner. Never share one mutable `RestClient.Builder` while mutating base URLs/interceptors across beans or requests; clone/configure independently per API version and owner.

### 17.4. Separate Shared Config from Client-Specific Config

You can share codecs, SSL policies, and observation conventions across clients, yet proxy hosts, token registrations, rate limits, pool capacities, error mappings, and redirect policies vary by partner. Avoid a "universal client" riddled with `if (partnerName...)` inside interceptors. Every client config should be easy to audit and test.

## 18. Final Comparison: HTTP Interface or OpenFeign?

| Context | Direction to Evaluate First | Why |
| --- | --- | --- |
| Small Spring Boot service needing a few HTTP contracts | HTTP Interface + `RestClient` | Minimal new dependencies, uses existing Spring transport |
| End-to-end reactive service | HTTP Interface + `WebClient` | Preserves `Mono`/`Flux` and reactive connectors |
| System already using Spring Cloud OpenFeign broadly | Continue OpenFeign | Keeps conventions, tooling, and operational knowledge |
| Need Spring Cloud LoadBalancer and Feign capabilities | OpenFeign | Built-in integration when dependencies/config enabled |
| Client needs multiple transport choices | HTTP Interface | Interface decouples transport adapters |
| Not using Spring or needing a framework-neutral library | Keep adapter/client library | Avoids unnecessary coupling |
| Very specialized streaming/backpressure | Prototype directly first | Declarative proxies may not express full lifecycle |
| Need reactive while currently using OpenFeign | Evaluate HTTP Interface/`WebClient` separately | Spring Cloud OpenFeign is primarily blocking |

### 18.1. Decision Questions

1. Is Spring Cloud OpenFeign already the operational standard in this service?
2. Is end-to-end reactive required?
3. Does the client need load balancing/service discovery or a static URL?
4. Are there many partner-specific auth/proxy/TLS policies?
5. Does the team understand the transport implementation, retry/error semantics, and metrics?
6. Does the new abstraction cut boilerplate without sacrificing necessary control?
7. Can wire contracts and fault cases be tested against local stubs?

Pick the solution with the **fewest operational models** that still satisfies requirements. If both fit equally well, prefer the technology already standardized, operated, and observed by your organization.

## 19. Common Migration Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Swapping imperative call for interface proxy only | Loses timeouts/proxy/TLS/retries | Inventory all behaviors first |
| Using HTTP Interface on Spring Framework 6.0 and copying `RestClientAdapter` | Fails to compile / API missing | Check version; `RestClientAdapter` is 6.1+ |
| Pairing incompatible Spring Cloud OpenFeign and Boot release trains | Dependency/classpath errors | Use compatible BOM |
| Enabling Feign scanning too broadly | Unintended client/config beans | Restrict packages/client classes |
| Global component-scan picking up Feign config class | Partner settings leak to all Feign clients | Isolate config packages/registration |
| Setting both static URL and service discovery with unclear precedence | Wrong route or bypassed LoadBalancer | Verify URL vs. name behavior |
| Capturing token in singleton field | Stale tokens / cross-tenant leaks | Per-request token provider |
| Passing auth header parameter while adding auth interceptor | Duplicate/overwritten headers | One auth owner |
| Relying on `ThreadLocal` in async paths | Tenant/trace context lost or mixed | Tested context propagation |
| Forgetting `/v1` base path | 404 or duplicated paths | Assert `RecordedRequest` path |
| Not testing path/query encoding | IDs with slashes/plus/Unicode break | Wire contract tests |
| Using `@RequestParam` list when partner expects comma-delimited | Differing query semantics | Test repeated vs. joined values |
| Forgetting `Content-Type`/`Accept` | 415/406 or wrong body | Declare `consumes`/`produces`/`contentType` |
| Testing only 200 responses | Error mapping drifts | Test 404/409/429/503/204 |
| OpenFeign `ErrorDecoder` returns non-retryable exception yet expects retry | Retries never happen | Separate `ErrorDecoder` and `Retryer` |
| Omitting explicit `Retryer` | Defaults differ between Feign and Spring Cloud | Configure/test explicitly |
| Retrying in both Feign and Resilience4j | Attempts multiply | Single retry owner |
| Retrying POST after timeout without idempotency | Duplicate mutations | Idempotency keys/reconciliation |
| Treating `Request.Options` as operation deadline | Total duration exceeds caller budget | Outer deadline across attempts |
| Using `responseTimeout` instead of connect timeout | Connections can still hang | Separate connect/pool/read/operation |
| Changing request factory and losing corporate proxy | 407/connect timeouts in pods | Check egress/`ProxySelector`/connector |
| Changing transport and losing truststore/mTLS | TLS handshake failures | HTTPS/mTLS integration tests |
| Disabling hostname verification | MITM risk | Keep TLS verification |
| Not preserving connection pool config | Pool starvation/churn | Measure active/pending/acquire |
| Creating a client per request | Lost connection reuse | Scoped singleton transport |
| Not closing response streams | Pool/resource leaks | Consume/close/cancel properly |
| Running only `MockRestServiceServer` and calling it socket-tested | Does not test TCP/TLS/proxies | Local `MockWebServer`/WireMock |
| Only unit-testing the interface proxy | Misses Spring wiring/Feign scans | Spring context integration tests |
| Skipping metrics/span tests | Dashboards/alerts go dark | Compare before/after telemetry |
| Shadowing all POST/PUT during migration | Double side effects | Shadow only authorized read-only calls |
| Deleting old client before canary/soak | No fast rollback | Strangler rollout per consumer |
| Returning fake DTOs from fallback | Hides outages and corrupts business results | Explicit, observable, safe fallbacks |

## 20. Case-Based Exercises With Answers

**Scenario 1.** A Spring Boot 3.2 service uses `RestClient` and JDK `HttpClient`. The team wants declarative interfaces without adding Spring Cloud. What should they evaluate first?

**Answer:** Spring HTTP Interface with `RestClientAdapter` (Spring Framework 6.1+) is the natural fit to evaluate. Keep the existing request factory/proxy/TLS/timeouts and avoid adding OpenFeign if Spring Cloud isn't needed.

**Scenario 2.** A module uses Spring Framework 6.0 without `RestClient`. Can you copy the `RestClientAdapter` example?

**Answer:** No. `RestClient` arrived in Spring Framework 6.1. On 6.0, evaluate `WebClientAdapter`/`RestTemplateAdapter` supported in that version, or upgrade Boot/Framework per the compatibility matrix.

**Scenario 3.** A Spring Cloud OpenFeign client declares `name="partner-orders"` and `url` pointing to the partner. The team assumes LoadBalancer will pick instances. Correct?

**Answer:** Not necessarily. Static URLs usually hit the endpoint directly; service-name resolution/load balancing requires omitting `url` and having proper LoadBalancer integration/dependencies.

**Scenario 4.** A Feign `ErrorDecoder` maps 503 to `PartnerUnavailableException`; the team expects Feign to retry automatically. Guaranteed?

**Answer:** No. The returned exception must be retryable and Feign's `Retryer` must allow it. `ErrorDecoder` and `Retryer` are separate responsibilities; verify policy and actual HTTP attempt counts.

**Scenario 5.** Spring Cloud OpenFeign uses `Retryer.NEVER_RETRY`, while the application service retries twice. Are there retries?

**Answer:** Yes, at the application layer. `NEVER_RETRY` disables only the Feign layer; inventory all layers and measure total attempts.

**Scenario 6.** An HTTP Interface method has `@RequestParam List<String> include`. The partner expects `include=a,b` yet the client sends `include=a&include=b`. Where to fix?

**Answer:** Query serialization/URI builder contract. Write wire tests comparing repeated params vs. comma-delimited and configure the encoder/parameter representation per the partner contract.

**Scenario 7.** The old client followed redirects; the new client uses JDK `Redirect.NEVER` and receives 302. Is this a bug?

**Answer:** It is a behavioral change to evaluate. Inspect initial status/`Location`, auth scope, and origins. Never blindly enable redirects if tokens could forward cross-origin; document an intentional policy.

**Scenario 8.** A token was fetched during bean creation and saved in `RequestInterceptor`. After an hour, calls fail with 401. Cause?

**Answer:** The interceptor is reusing a stale token. Fetch tokens per request from a token provider/authorized client manager and test refresh/expiry.

**Scenario 9.** After changing the `RestClient` request factory, the app hits PKIX failures in a pod while Postman on a laptop returns 200. What to inspect?

**Answer:** Actual truststore/`SSLContext`, proxy/TLS interception CA, SNI/SAN, and pod egress path. Never disable TLS verification.

**Scenario 10.** OpenFeign request timeout is 3 seconds, yet callers wait 8 seconds due to retries. Explain?

**Answer:** The 3-second timeout applies per attempt; retries/backoff/queues accumulate. Enforce a logical operation deadline and remaining budget across attempts.

**Scenario 11.** HTTP Interface + `WebClient` returns `Mono<PartnerOrder>`, caller never subscribes yet expects the request was sent. Why is this wrong?

**Answer:** Reactive publishers are normally lazy; the request starts on subscription. Test using `StepVerifier` or a bounded-timeout subscriber.

**Scenario 12.** The team enables `@FeignClient(configuration=...)`, yet the config class falls under component scan and `Request.Options` applies to every client. How to fix?

**Answer:** Isolate the Feign configuration class from component scan or scope registration per Spring Cloud OpenFeign conventions; inspect the bean context of each named client.

**Scenario 13.** Mapper unit tests and mock exchanges pass after migration; production fails with proxy 407. Which test was missing?

**Answer:** Proxy integration/`CONNECT` path tests or staging smoke tests over the real egress route. Mock exchanges never open sockets or test proxy auth.

**Scenario 14.** The team shadows POSTs across both old and new clients to compare responses. Risk?

**Answer:** Side effects may execute twice. Shadow only authorized read-only operations; for writes, use synthetic sandboxes/controlled replay and idempotency design.

**Scenario 15.** `http.client.requests` metrics vanish after changing transport. Possible causes?

**Answer:** Boot-managed builder/customizers/`ObservationRegistry` were bypassed, or Feign Micrometer capability isn't configured. Inspect the exact transport bean and telemetry wiring instead of patching dashboard queries.

## 21. Migration Acceptance Checklist

### HTTP Contract

- [ ] Methods, paths, base paths, and query parameters match the old contract.
- [ ] Path/query encoding tested with slashes, percents, plus signs, Unicode, and repeated values.
- [ ] `Accept`, `Content-Type`, charset, request body, and response codec match.
- [ ] Required headers (tenant, correlation, idempotency) sent once accurately.
- [ ] Authentication tokens resolved for exact principal/tenant/audience and refreshed timely.
- [ ] Cookie/session behavior and redirect policies documented clearly.
- [ ] 200/201/204, 3xx, 400/401/403/404/409/415/429/5xx mapped properly.
- [ ] Domain DTO mapping/validation kept separate from transport error handling.

### Versions and Transport

- [ ] Spring Boot, Spring Framework, and Spring Cloud release trains align via BOM.
- [ ] Explicit HTTP Interface adapter or Feign `Client` implementation chosen.
- [ ] No unintended out-of-scope client/configuration scanning.
- [ ] Proxy, `CONNECT`, no-proxy, and DNS/egress routes preserved.
- [ ] TLS truststore, hostname verification, SNI, mTLS, and ALPN preserved.
- [ ] Connect/read/pool acquire timeouts and logical operation deadline separated.
- [ ] Connection pool/concurrency/idle eviction/lifecycle tested.
- [ ] Negotiated HTTP/1.1/HTTP/2 behavior verified where relevant.

### Reliability and Resilience

- [ ] Retries have one owner, clear max attempts, backoff/jitter, and remaining deadline.
- [ ] Never retry TLS/auth/validation errors or local rejections as transient remote errors.
- [ ] POST mutations carry stable idempotency keys/reconciliation if retried.
- [ ] Redirects never forward credentials cross-origin.
- [ ] Circuit breaker, bulkhead, rate limiter, and fallback semantics verified.
- [ ] Fallbacks never return fabricated data pretending success.
- [ ] Cancellation/stream body cleanup and connection release verified.

### Observability and Tests

- [ ] Logical operation metrics and HTTP attempt metrics remain present.
- [ ] Retry amplification, pool pending, and timeout/error categories observable.
- [ ] Trace context/correlation propagation neither lost nor mixed across tenants.
- [ ] Secret headers, cookies, signed URLs, and PII redacted.
- [ ] Wire-contract tests cover HTTP Interface/Feign proxies.
- [ ] Local socket tests exist; TLS/proxy fault tests exist where required by production.
- [ ] Spring context integration tests exercise real production beans/configs.
- [ ] Appropriate provider/contract/sandbox tests in place.
- [ ] Tests assert request counts, headers, URIs, statuses, and domain results.
- [ ] CI never calls production partners with real credentials.

### Rollout

- [ ] Baselines and dashboards/alerts exist before migration.
- [ ] Migrated one small partner/client first.
- [ ] Canary has feature flags/bean selection and a rollback path.
- [ ] No shadowing of write operations causing double side effects.
- [ ] Observed full soak window and error budgets before expanding.
- [ ] Old client removed only after consumers/configs and rollback obligations finish.
- [ ] Runbooks, owners, and dependency/version docs updated.

## 22. End-to-End Practical Workflow

A safe migration can proceed in this order:

1. **Pick a small client:** few endpoints, stable contract, clear owner, and sandbox/local fixtures.
2. **Capture current behavior:** locate exact HTTP client beans, transport, proxy/TLS, auth, retries, pool, timeouts, and metrics.
3. **Write contract tests:** method/path/query/header/body/status/error mapping using synthetic fixtures.
4. **Pick the abstraction:** HTTP Interface for a Spring Framework-level contract with selectable adapters; OpenFeign when Spring Cloud/Feign conventions fit.
5. **Build the new adapter:** preserve a domain-facing port so business services stay technology-agnostic.
6. **Port configuration:** carry over transport, proxy, TLS, auth, pool, deadlines, retry owner, and observations.
7. **Run wire/fault tests:** local HTTP, HTTPS, proxy, redirects, timeouts, retries, body replay.
8. **Compare telemetry:** operation latency/outcomes, attempts, pool pending, TLS/proxy errors, and traces.
9. **Canary and rollback:** open traffic only when behavior parity/SLOs pass; shadow writes only with approved idempotent/sandbox setups.
10. **Retire legacy code:** delete old clients, interceptors, properties, and unused dependencies after soak.

### 22.1. Completion Criteria

Migration is not finished merely because a proxy interface compiles and returns a DTO on the happy path. It is complete when:

- Wire contracts are verified.
- Security/auth boundaries are unchanged except intentionally.
- Timeouts/retries/deadlines and resource lifecycles have clear semantics.
- Proxies/TLS/pools/observability are verified on the new transport.
- Error mapping and domain behavior match.
- Canary/soak hit SLOs and rollback is proven.
- Legacy client is retired cleanly without leaving config drift.

**Key Takeaway:** HTTP Interface and OpenFeign express HTTP contracts via interfaces, yet **never replace transport policies on their own**. HTTP Interface lets you select `RestClient`/`WebClient`/`RestTemplate` adapters; OpenFeign brings Spring Cloud/Feign configs and conventions. Migration must preserve URI/header/body contracts, auth, status mappings, proxy/TLS, pooling, timeouts, retries, circuit breakers, and observability. Choose one retry owner, one auth owner, and one place enforcing deadlines; verify wire requests with local servers, fault behavior with controlled tests, and roll out one adapter at a time with canary/rollback. Only once these behaviors are verified can the new declarative client truly replace the hand-written one.
