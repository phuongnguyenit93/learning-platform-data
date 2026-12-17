# RequestInterceptor and Per-Client Configuration

In an HTTP integration system, an application may call multiple partners simultaneously: an Inventory API using a service token, a Pricing API using an API key, and a Payment API requiring an idempotency key and strict timeout policies. If a `RequestInterceptor` is configured to overwrite the `Authorization` header for **every** Feign client, a token meant for Inventory could be sent to Payment. Conversely, manually assembling headers at every call site duplicates code, complicates tracing, and invites contract errors.

This lesson belongs to the **Spring Cloud OpenFeign** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, focusing on two topics: **`RequestInterceptor` modifying requests before sending** and **isolating configuration per `@FeignClient`**. The practical context is Java 21, Spring Boot 3.3, and the compatible Spring Cloud OpenFeign 4.x line. This also supports designing URIs, headers, authentication, timeouts, retries, connection pools, observability, and abnormal network testing.

**Main conclusion:** create Feign clients with explicit names and policies; place client-specific interceptors in the **appropriate client's child context**, keeping interceptors stateless and thread-safe; supply per-call data via method arguments or a safe token source; and never treat interceptors as the place for response handling, retries, timeouts, or business transaction logic.

## 1. Where Does RequestInterceptor Sit in the HTTP Pipeline?

OpenFeign lets you describe an external API using a Java interface with `@FeignClient` and Spring MVC annotations. When a method on the interface is called, OpenFeign creates a `RequestTemplate` from the method, arguments, and contract. Before the request is handed off to the underlying HTTP client for transmission, configured `RequestInterceptor`s are applied to the request template.

```mermaid
flowchart TD
    A["OrderService"] --> B{"Select Feign client"}
    B --> C["InventoryFeignClient"]
    B --> D["PaymentFeignClient"]
    C --> E["Inventory request template"]
    D --> F["Payment request template"]
    E --> G["Inventory RequestInterceptor"]
    F --> H["Payment RequestInterceptor"]
    G --> I["Feign Client / HTTP transport"]
    H --> I
    I --> J["DNS, proxy, TLS, pool, HTTP"]
    J --> K["Partner API"]
    K --> L["Response, Decoder / ErrorDecoder"]
    L --> A
```

`RequestInterceptor` defines one primary method:

```java
package feign;

public interface RequestInterceptor {
    void apply(RequestTemplate template);
}
```

In real code, import the interface from the Feign library; this snippet illustrates the signature. `RequestTemplate` is a mutable structure representing the **request being prepared for dispatch**. There, an interceptor can add or adjust headers and request metadata.

**Boundary of responsibilities:**

| Scenario | Is RequestInterceptor Appropriate? | Reason |
|---|---|---|
| Adding a service bearer token before each request | Yes, with a safe token provider | Operation on outbound request |
| Adding a static `X-Client-Name` header | Yes; or use default headers config | Request metadata |
| Adding a correlation ID passed via an explicit mechanism | Yes, if context propagation is sound | Per-request metadata |
| Turning HTTP `404` into a domain exception | **No** | This is **response** handling via `ErrorDecoder` or adapter |
| Retrying HTTP `503` | Not its primary role | Requires `Retryer`, resilience policy, idempotency |
| Configuring TCP/connect/read timeouts | **No** | Belongs to Feign `Request.Options` / transport |
| Selecting TLS/mTLS, proxies, or pools | **No** | Belongs to HTTP client and connection manager |
| Reconciling `POST /payments` outcomes after timeout | **No** | Belongs to business logic and partner contract |
| Signing requests over the actual transmitted body bytes | Only with designed canonicalization/bytes | Do not assume `RequestTemplate` always equals raw wire bytes |

Interceptors are invoked across many requests; a single instance can run concurrently. Mutable fields such as `currentToken` or `currentTenant` stored on an interceptor are therefore a source of race conditions.

## 2. Creating a Feign Client with @FeignClient

Spring Cloud OpenFeign provides declarative clients built on Spring MVC annotations. Suppose the Inventory API exposes:

```http
GET /v1/stock?sku=ABC-123 HTTP/1.1
Host: inventory.example.com
Accept: application/json
Authorization: Bearer <service-token>
```

Interface:

```java
package example.integration.inventory;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@FeignClient(
        name = "inventoryClient",
        url = "${integration.inventory.base-url}",
        configuration = InventoryFeignConfiguration.class
)
public interface InventoryFeignClient {

    @GetMapping(
            value = "/v1/stock",
            produces = MediaType.APPLICATION_JSON_VALUE)
    StockResponse getStock(@RequestParam("sku") String rawSku);
}
```

DTO:

```java
package example.integration.inventory;

public record StockResponse(String sku, Integer available) {}
```

Enable client scanning explicitly:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(clients = {
        InventoryFeignClient.class,
        PaymentFeignClient.class
})
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
```

In this example, `PaymentFeignClient` is defined in a later section. In smaller projects, `@EnableFeignClients(basePackages=...)` can also be used, but listing explicit clients or exact packages prevents scanning unintended clients.

**Notes:**

- `name` identifies the Feign client; when an explicit URL is provided, Feign sends directly to that URL rather than resolving names via a load balancer.
- `url` is a base URL from **controlled** configuration—never taken directly from user input—to prevent SSRF.
- `configuration` binds client-specific components; it is not necessarily global configuration.
- `@RequestParam` takes the raw value, letting Feign/Spring MVC contract handle URI encoding. Test URIs containing `+`, `&`, `/`, and `%` to avoid double encoding.
- `produces = application/json` describes the expected response media type, not a JSON request body. For `POST` with a body, add `consumes` accordingly.
- The interface proxy does not guarantee response schema validity: after deserialization, still validate fields like `sku` and `available`.

### Dependencies and Versions

Under Spring Boot 3.3, Spring Cloud OpenFeign is pulled via the **compatible** Spring Cloud release train (the OpenFeign 4.x branch in Spring Cloud 2023.0.x) managed by the Spring Cloud BOM. Never pin an arbitrary OpenFeign version or copy unverified 5.x configuration snippets onto Boot 3.3.

Example dependency:

```groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-openfeign'
}
```

The example assumes the project already imports the **compatible Spring Cloud BOM** in build/dependency management. Adding the starter does not replace enabling `@EnableFeignClients` in an appropriate configuration class.

## 3. Separating Configuration Classes for Inventory and Payment

The standard pattern is to create a **dedicated configuration class** per client:

```java
package example.feignconfig.inventory;

import feign.RequestInterceptor;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpHeaders;

public class InventoryFeignConfiguration {

    @Bean
    RequestInterceptor inventoryAuthenticationInterceptor(
            ServiceTokenProvider tokenProvider) {

        return template -> {
            String token = tokenProvider.currentAccessToken();

            if (token == null || token.isBlank()) {
                throw new IllegalStateException(
                        "Inventory service token is unavailable");
            }

            template.removeHeader(HttpHeaders.AUTHORIZATION);
            template.header(
                    HttpHeaders.AUTHORIZATION, "Bearer " + token);
        };
    }
}
```

Here `ServiceTokenProvider` is an application-supplied abstraction, for example:

```java
public interface ServiceTokenProvider {
    String currentAccessToken();
}
```

A production implementation must handle OAuth2 client credentials or secrets-manager credentials per organizational policy; token caching/refreshing must be thread-safe and never log secrets. The example omits OAuth2 token endpoint calls to keep the focus on Feign structure.

`InventoryFeignConfiguration` sits in a package **outside the application's general component scan**. Placing `@Configuration` on this class is not required for Feign to use it as a client configuration. If annotated with `@Configuration` and picked up by the root context's `@ComponentScan`, its beans are published into the **parent context**, causing the interceptor to affect other clients.

### Why Place Configuration Classes Outside Component Scan?

Spring Cloud OpenFeign creates a **named client context** (a per-client configuration context) to wire decoders, encoders, contracts, interceptors, and options. By default, child contexts inherit beans from the parent context.

If a client-specific `RequestInterceptor` bean is created in the **parent context**, other Feign clients can see and apply it. This mistake commonly happens when writing:

```java
// ANTI-PATTERN: if this class is within the application's @ComponentScan.
@Configuration
public class InventoryFeignConfiguration {
    @Bean
    RequestInterceptor inventoryAuth() {
        return template ->
                template.header("Authorization", "Bearer inventory-token");
    }
}
```

When the Payment client sends a request, it may receive the Inventory token header. Even if the code only specifies `configuration = InventoryFeignConfiguration.class` on the Inventory client, a parent-context bean can still act as a shared default if component-scanned.

**How to prevent this:**

1. Place client-specific configuration classes in packages excluded from global `@ComponentScan`, or explicitly exclude them from scanning.
2. Reference them solely via `@FeignClient(configuration = InventoryFeignConfiguration.class)`.
3. Put beans in the parent context **only when every client is genuinely meant to receive them**.
4. Test real requests for both Inventory **and** Payment to prove tokens/headers do not leak.
5. If stronger control is needed, Spring Cloud OpenFeign offers `FeignClientConfigurer` to tune parent configuration inheritance; design this per client and verify its effect on required framework beans and capabilities.

**Package separation is a configuration boundary, not the sole security control.** Write tests confirming the parent context contains no client-specific interceptors and that property config does not inadvertently apply them to other clients.

## 4. Stateless and Thread-Safe RequestInterceptor

### 4.1. Right Way: Fetch Token per Request, Never Store in Mutable Fields

A safer interceptor holds a **reference to a concurrency-safe provider** rather than storing `currentToken` on the bean:

```java
import feign.RequestInterceptor;
import feign.RequestTemplate;
import org.springframework.http.HttpHeaders;

public final class ServiceBearerInterceptor
        implements RequestInterceptor {

    private final ServiceTokenProvider tokenProvider;

    public ServiceBearerInterceptor(ServiceTokenProvider tokenProvider) {
        this.tokenProvider = tokenProvider;
    }

    @Override
    public void apply(RequestTemplate template) {
        String token = tokenProvider.currentAccessToken();
        if (token == null || token.isBlank()) {
            throw new IllegalStateException("Missing service credential");
        }

        template.removeHeader(HttpHeaders.AUTHORIZATION);
        template.header(HttpHeaders.AUTHORIZATION, "Bearer " + token);
    }
}
```

`RequestTemplate` belongs to the specific invocation, so modifying template headers is **different** from mutating a global header map. `tokenProvider` must ensure consistency when multiple threads read or refresh tokens concurrently; if refreshing makes a network call, coordinate refreshes to prevent stampedes.

Note that `removeHeader` followed by setting the value is only right if **this client always uses the service token** per contract. If some calls pass a caller-supplied `Authorization` header, the interceptor above will **overwrite** it. In that case, define a separate client for user-scoped tokens or establish an explicit precedence policy.

### 4.2. Wrong Way: Interceptor with Mutable Per-Request Field

```java
// DO NOT USE: interceptor bean is shared across requests.
public final class UnsafeAuthInterceptor
        implements RequestInterceptor {

    private String currentToken;

    public void setToken(String token) {
        this.currentToken = token;
    }

    @Override
    public void apply(RequestTemplate template) {
        template.header("Authorization", "Bearer " + currentToken);
    }
}
```

Two threads can interleave as follows:

```text
Thread A: interceptor.setToken(token-A)
Thread B: interceptor.setToken(token-B)
Thread A: calls Feign method → interceptor.apply()
                                 ↓
                         may send token-B
                                 ↓
                    leaks caller B's credential
```

Adding `volatile` does not solve this, because the requirement is to **bind the exact token to its specific request**, not merely ensure threads see the latest write.

### 4.3. User/Tenant Credentials Should Be Method Arguments

When the caller already holds an explicit token:

```java
@FeignClient(
        name = "userInventoryClient",
        url = "${integration.inventory.base-url}"
)
public interface UserInventoryFeignClient {

    @GetMapping("/v1/account/stock")
    StockResponse getForCurrentUser(
            @RequestParam("sku") String sku,
            @RequestHeader("Authorization") String authorization);
}
```

Call:

```java
StockResponse stock = userInventoryClient.getForCurrentUser(
        rawSku, "Bearer " + userAccessToken);
```

With this pattern, **do not install a service-token interceptor that could overwrite the header on the same client**. Method parameters make context explicit, easy to test, and independent of thread-local state.

If an interceptor must read tokens from Spring Security context, ensure the request runs on a thread carrying a valid security context and that context propagation is properly configured across thread pools, async tasks, or virtual threads. Never assume `ThreadLocal` is automatically populated on every execution path.

## 5. Adding Correlation IDs and Request Metadata

A shared interceptor can safely attach non-sensitive metadata:

```java
import feign.RequestInterceptor;
import org.springframework.http.HttpHeaders;

public final class ClientIdentityInterceptor
        implements RequestInterceptor {

    @Override
    public void apply(feign.RequestTemplate template) {
        template.header("X-Client-Name", "order-service");
    }
}
```

For correlation IDs, verify how IDs are assigned at ingress and propagated across calls. If absent, generating a fresh ID per request is possible, though that does not replace W3C Trace Context or a unified tracing system.

Example interceptor reading an ID from an abstraction:

```java
public interface CorrelationContext {
    String currentCorrelationId();
}

public final class CorrelationInterceptor
        implements RequestInterceptor {

    private final CorrelationContext context;

    public CorrelationInterceptor(CorrelationContext context) {
        this.context = context;
    }

    @Override
    public void apply(feign.RequestTemplate template) {
        String correlationId = context.currentCorrelationId();
        if (correlationId != null && !correlationId.isBlank()) {
            template.header("X-Correlation-Id", correlationId);
        }
    }
}
```

`CorrelationContext` must propagate context according to the execution model; a singleton bean holding a mutable `currentId` field is unsafe. If the system already uses Micrometer Tracing/OpenTelemetry, prefer standard propagation over custom headers that compete with tracing interceptors.

### Do Not Modify Transport Headers Outside Interceptor Scope

Avoid setting `Host`, `Content-Length`, `Transfer-Encoding`, or hop-by-hop headers in an interceptor unless there is a rare, transport-supported reason. Those headers are typically computed by Feign/encoder/HTTP client from the actual transmitted bytes, especially with compressed or streaming bodies.

Never blindly copy inbound `Authorization` and `Cookie` headers to every outbound service; enforce explicit delegation, audience, scope, and data-classification rules.

## 6. Multiple Feign Clients: Separating Named Configurations per Partner

Recommended package structure:

```text
example.order
  OrderApplication.java
  service/
    OrderService.java
  integration/
    inventory/
      InventoryFeignClient.java
      InventoryGateway.java
    payment/
      PaymentFeignClient.java
      PaymentGateway.java

example.feignconfig
  inventory/
    InventoryFeignConfiguration.java
  payment/
    PaymentFeignConfiguration.java
```

If `OrderApplication` resides in `example.order` using default component scanning, packages under `example.feignconfig.*` sit outside the scan root, so they can be referenced exclusively by `@FeignClient(configuration=...)` without automatically becoming global beans.

A Payment interface:

```java
package example.order.integration.payment;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;

@FeignClient(
        name = "paymentClient",
        url = "${integration.payment.base-url}",
        configuration = PaymentFeignConfiguration.class
)
public interface PaymentFeignClient {

    @PostMapping(
            value = "/v1/payments",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    PaymentResponse create(
            @RequestBody PaymentRequest request,
            @RequestHeader("Idempotency-Key") String idempotencyKey);
}
```

DTOs:

```java
public record PaymentRequest(String orderId, long amountMinor) {}

public record PaymentResponse(String paymentId, String state) {}
```

The Payment configuration can **omit** Inventory interceptors and attach only Payment-specific request metadata:

```java
package example.feignconfig.payment;

import feign.RequestInterceptor;
import org.springframework.context.annotation.Bean;

public class PaymentFeignConfiguration {

    @Bean
    RequestInterceptor paymentSourceHeader() {
        return template -> template.header(
                "X-Payment-Caller", "order-service");
    }
}
```

If Payment requires mTLS and a dedicated service token, configure them on the Payment HTTP client/transport and an audience-scoped token provider. Never reuse the Inventory token simply because both services accept an `Authorization` header.

### How Do name and contextId Differ?

Normally `@FeignClient(name="inventoryClient")` suffices to distinguish a named client. When **multiple interfaces target the same service name** with distinct configurations, use `contextId` to prevent configuration/bean name collisions:

```java
@FeignClient(
        name = "inventory-service",
        contextId = "inventoryReadClient",
        configuration = InventoryReadFeignConfiguration.class)
public interface InventoryReadClient {
    // ...
}

@FeignClient(
        name = "inventory-service",
        contextId = "inventoryAdminClient",
        configuration = InventoryAdminFeignConfiguration.class)
public interface InventoryAdminClient {
    // ...
}
```

In this example, if `url` is omitted, both clients can use the service name for resolution/load balancing **only when Spring Cloud LoadBalancer/discovery is properly configured**. Do not assume service discovery works merely because `@FeignClient` is present.

Verify how YAML configuration keys map to client `name`/`contextId` in your exact Spring Cloud version, especially when multiple clients share a `name`. For a simple client with a unique `name`, matching that name in properties is clearest.

## 7. Configuring Timeouts, Logger, and RequestInterceptor via Properties

Spring Cloud OpenFeign 4.x provides `spring.cloud.openfeign.client.config` to define policies per client name.

Example `application.yml`:

```yaml
integration:
  inventory:
    base-url: https://inventory.example.com
  payment:
    base-url: https://payments.example.com

spring:
  cloud:
    openfeign:
      client:
        config:
          default:
            connectTimeout: 1000
            readTimeout: 2500
            loggerLevel: none
          inventoryClient:
            connectTimeout: 500
            readTimeout: 1200
            loggerLevel: basic
          paymentClient:
            connectTimeout: 800
            readTimeout: 2000
            loggerLevel: none
```

Here:

- `default` applies a baseline policy to matching Feign clients.
- `inventoryClient` and `paymentClient` bind to the `name` of each declared interface.
- `connectTimeout` and `readTimeout` here are in **milliseconds** per OpenFeign client configuration (not `Duration` strings used by some other Spring Boot properties).
- `loggerLevel` controls how much data Feign logs, though **actual output also depends on the logging level configured** for the interface/client.
- These values are illustrative; choose real values from SLAs, downstream latency, network paths, and overall business deadlines.
- `readTimeout` is not the deadline for an entire business flow across multiple requests and retries; connect timeout applies only to connection establishment per transport semantics.

Beyond timeouts, per-client properties can configure components such as `decoder`, `encoder`, `contract`, `retryer`, `errorDecoder`, `requestInterceptors`, `defaultRequestHeaders`, `defaultQueryParameters`, `queryMapEncoder`, and `capabilities` depending on version.

Example using only static default headers without writing an interceptor:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventoryClient:
            defaultRequestHeaders:
              X-Client-Name: order-service
              Accept: application/json
```

**When to choose properties vs. interceptors:**

| Requirement | Appropriate Mechanism |
|---|---|
| Static, non-secret headers | `defaultRequestHeaders` or a simple interceptor |
| Refreshable bearer tokens | `RequestInterceptor` + thread-safe token provider |
| Per-user token on specific calls | `@RequestHeader` argument, avoiding shared mutable state |
| Per-client timeouts | `spring.cloud.openfeign.client.config.<name>.*` or `Request.Options` |
| Custom codecs/decoders | Dedicated Feign configuration with response tests |
| HTTP status → domain error | Dedicated `ErrorDecoder`/adapter |
| TCP, TLS, proxy, pooling | HTTP client transport/connection manager |
| Retries with idempotency | Explicit policy in one owning layer |

### Properties vs. @FeignClient(configuration=...): Which Takes Precedence?

Spring Cloud OpenFeign supports both Java configuration beans and properties. By default in OpenFeign 4.x, **properties take precedence over configuration beans** for matching options. A flag exists to reverse this rule:

```yaml
spring:
  cloud:
    openfeign:
      client:
        default-to-properties: true
```

Setting it to `false` gives Java configuration precedence per framework rules. Before flipping this flag, audit which clients rely on which precedence, because a global change can unexpectedly alter retries, codecs, or timeouts.

More important than precedence order is **never declaring conflicting policies in two places** without tests. For instance, setting `readTimeout=1200` in properties while defining a different `Request.Options` bean in Java config invites confusion over which wins.

### requestInterceptors via YAML

Spring Cloud OpenFeign supports listing interceptor class names in properties depending on version and bean instantiation rules:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventoryClient:
            requestInterceptors:
              - example.integration.feign.ClientIdentityInterceptor
```

Only use this when the class can be instantiated and its dependencies supplied appropriately. For interceptors requiring an injected token provider, **configuring a `@Bean` inside per-client configuration** is clearer and easier to test than supplying class names lacking suitable constructors.

Do not declare the same interceptor simultaneously in the parent context, client configuration, and YAML unless intended: doing so can apply it multiple times, overwrite headers, or produce unpredictable ordering.

## 8. Bean Scope and Interceptor Ordering: Common Pitfalls

### 8.1. RequestInterceptor in Parent Context Can Affect All Feign Clients

Example `@Component`:

```java
@Component
public class GlobalAuthInterceptor implements RequestInterceptor {
    @Override
    public void apply(RequestTemplate template) {
        template.header("Authorization", "Bearer shared-token");
    }
}
```

When placed in the parent application context, OpenFeign collects it for multiple named clients. That is only valid if **every client genuinely shares the same credential and audience**, which is rarely safe in multi-partner integrations.

Keep shared interceptors limited to benign metadata like client identity or policy-approved correlation headers; sensitive headers should normally be per-client or per-request.

### 8.2. Do Not Rely on Ordering When Interceptors Conflict

Suppose two interceptors exist:

```text
Interceptor A: Authorization = Bearer inventory-token
Interceptor B: Authorization = Bearer payment-token
```

If both apply to one client, headers may be overwritten, duplicated, or behave according to Feign template internals. Do not treat this as something to patch with `@Order`.

**Correct design:** each client has **one clear owner for `Authorization`**. Only use ordering when an intentional dependency exists between interceptors and you have verified that the framework enforces it.

### 8.3. Never Build a RequestInterceptor with Per-Request State

A `RequestInterceptor` is configuration shared across many HTTP calls. When headers differ per user, method arguments or safe context propagation are far better choices than mutable fields on the interceptor.

Any bean relying on `ThreadLocal`, security context, or `RequestContextHolder` must be tested across:

- Servlet request threads.
- Async executors and task schedulers.
- Virtual threads (Java 21), if enabled.
- Retries and callbacks executing on different threads.
- Background jobs with no inbound HTTP request.

If no context is present, fail cleanly instead of reusing a previous request's token.

## 9. Retries, Timeouts, and HTTP Clients Do Not Belong in RequestInterceptor

A reliable Feign client must bound resources, but at the right layers.

### 9.1. Spring Cloud OpenFeign Retry Defaults Differ from Plain Feign

Feign core defines a default retry strategy for certain I/O/transient errors, whereas Spring Cloud OpenFeign typically configures **`Retryer.NEVER_RETRY`** by default—meaning **no automatic retries** simply because Feign core once retried. Never assume a `RequestInterceptor` enables resilience.

When retries are desired:

- Verify whether the HTTP method and business operation permit retrying.
- Retry only specific statuses/errors such as `503`/`429` or transient network failures permitted by contract.
- Cap attempts, use backoff with jitter, and enforce a total deadline.
- Honor `Retry-After` where appropriate.
- Avoid stacking retries across layers (Feign `Retryer`, resilience decorators, gateways, SDKs) to prevent traffic amplification.

If `POST /payments` times out after uploading the body, upstream may already have captured funds. Never retry with a fresh idempotency key or blindly "try again to be sure"; rely on reconciliation and an idempotency contract.

### 9.2. Per-Client connectTimeout and readTimeout

Suppose Inventory requires fast reads while Payment has different limits:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventoryClient:
            connectTimeout: 500
            readTimeout: 1200
          paymentClient:
            connectTimeout: 800
            readTimeout: 2000
```

These bounds are enforced by Feign/transport per attempt, not across the entire use-case deadline. If Inventory makes 3 attempts with backoff, total elapsed time can exceed the SLA even though every individual call honored `readTimeout`.

Timeout phases to distinguish:

| Phase | Related Configuration | Must Not Be Mistaken For |
|---|---|---|
| Waiting for connection from pool | Transport pool acquisition/lease timeout | TCP connect timeout |
| Establishing new connection | Feign connect timeout / transport option | Server processing timeout |
| Waiting for response data | Feign read timeout / transport option | Total business deadline |
| Multiple calls/retries/backoff | Use-case deadline | Provided automatically by Feign proxy |

### 9.3. Pooling, TLS, Proxies, and HTTP Compression

OpenFeign is a declarative facade. Actual connections and resources are managed by the underlying HTTP client; Spring Cloud OpenFeign 4.x can use Apache HttpClient 5, OkHttp, or another compatible transport depending on dependencies and config.

When using Apache HttpClient 5:

- Pools bound total/per-route connections, TTL, idle eviction, and lease wait times.
- TLS truststores/mTLS must match each partner.
- Proxies and redirect policies must be constrained.
- Request compression should be enabled only if upstream supports the matching `Content-Encoding`.
- Never manually set `Content-Length` from uncompressed bodies; let the transport compute it from actual wire bytes.

**Do not assume Apache HC5 is active merely because the OpenFeign starter is present.** Verify actual dependencies and client/connection-manager auto-configuration in your Spring Cloud version. After switching transports, re-run timeout, TLS, header, and pooling tests.

## 10. RequestInterceptor vs. ErrorDecoder, Logger, and Capability

A common design flaw is stuffing everything into `RequestInterceptor`. Each extension point has a distinct job:

| Extension Point | Primary Timing | Responsibility |
|---|---|---|
| `RequestInterceptor` | Before sending request | Headers, query params, request metadata |
| `Encoder` | Converting method body to HTTP representation | JSON/form/multipart serialization |
| `Decoder` | Reading successful response | Bytes/body to DTO |
| `ErrorDecoder` | Receiving non-success HTTP response per Feign semantics | HTTP status to exception |
| `Retryer` | On retryable errors reported by Feign/policy | Bounded retry rules |
| `Logger.Level` | When Feign logging is enabled appropriately | Detail level logged for request/response |
| `Capability`/observation | Augmenting client capabilities | Metrics/tracing integration |

### Example ErrorDecoder Scoped Only to Inventory

```java
import feign.Response;
import feign.codec.ErrorDecoder;

public final class InventoryErrorDecoder implements ErrorDecoder {
    private final ErrorDecoder defaultDecoder = new ErrorDecoder.Default();

    @Override
    public Exception decode(String methodKey, Response response) {
        if (response.status() == 404) {
            return new InventoryNotFoundException(
                    "Inventory resource not found");
        }
        return defaultDecoder.decode(methodKey, response);
    }
}
```

Registered solely inside Inventory configuration:

```java
@Bean
ErrorDecoder inventoryErrorDecoder() {
    return new InventoryErrorDecoder();
}
```

`InventoryNotFoundException` is an application-defined exception. **Do not share this 404 rule with the Payment client**: in Inventory, 404 may mean unknown SKU; in Payment, 404 may mean wrong route or a missing transaction requiring reconciliation.

`ErrorDecoder` only handles HTTP error responses under Feign semantics; it does not fix DNS/TLS, turn timeouts into HTTP 504, or guarantee 2xx payloads match schemas. Error bodies may be gateway HTML, Problem Details JSON, or empty; if parsing, cap bytes and do not let parser exceptions obscure the original HTTP status.

### Logging Levels and Sensitive Data

Feign logging offers levels such as `NONE`, `BASIC`, `HEADERS`, and `FULL`. Example:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventoryClient:
            loggerLevel: basic

logging:
  level:
    example.integration.inventory.InventoryFeignClient: DEBUG
```

`BASIC` logs method/URL/status/duration; `HEADERS` and `FULL` can capture sensitive data. Never enable header/body logging in production without redacting tokens, cookies, card numbers, and personal data and restricting log access. Configure both Feign's level and the logging framework together.

## 11. RequestInterceptor Does Not Replace Server Auth and Idempotency

Suppose the Payment API requires:

```http
POST /v1/payments HTTP/1.1
Host: payments.example.com
Content-Type: application/json
Authorization: Bearer <payment-service-token>
Idempotency-Key: order-901

{"orderId":"901","amountMinor":125000}
```

A sound design:

- Authentication: dedicated Payment interceptor fetching a **payments**-audience token from a secure provider, or a method header when caller-owned.
- Idempotency key: method argument tied to the **payment intent**, never a random UUID per attempt.
- DTO: JSON encoder per contract.
- TLS/mTLS: configured on the Payment HTTP transport.
- Timeouts: per-attempt connect/read bounds plus business deadline.
- Error decoder: maps status/Problem Details cleanly.
- Retries: only when Payment contract guarantees identical idempotency keys prevent duplicate charges.

A broken interceptor example:

```java
// WRONG for idempotency if retries generate a new key.
template.header(
        "Idempotency-Key", java.util.UUID.randomUUID().toString());
```

If a `POST` times out, retrying with a new key causes upstream to treat it as a **brand-new transaction**. Instead, declare `@RequestHeader("Idempotency-Key")` on the method so the calling service passes the persisted key bound to the order.

If upstream returns `401` when a token expires, do not loop infinitely inside `RequestInterceptor#apply()`. The token provider can refresh under proper locking/limits, while response handling and bounded retries belong in the appropriate resilience layer to avoid loops and connection exhaustion.

## 12. Observability and Logging Control per Client

A good integration system distinguishes Inventory failures from Payment failures rather than aggregating one generic Feign call counter.

| Observability Signal | Example | Purpose |
|---|---|---|
| Feign client name | `inventoryClient` | Isolate upstream |
| Operation / method key | `InventoryFeignClient#getStock` | Compare endpoints |
| URI template | `/v1/stock?sku={sku}` | Avoid high cardinality |
| HTTP status | `429`/`503` if received | Separate HTTP errors |
| Failure kind | `DNS`, `CONNECT`, `READ_TIMEOUT`, `DECODE` | Accurate root-cause diagnosis |
| Retry attempt count | `1`, `2` | Detect retry amplification |
| Duration p95/p99 | Per client/operation | Tune timeouts |
| Pool leased/pending | Per transport | Detect pool saturation |
| Downstream request ID | Safe partner-issued ID | Incident reconciliation |

In compatible Spring Cloud OpenFeign setups, Micrometer/Observation capabilities can integrate automatically when dependencies and an `ObservationRegistry` are present; enabling/disabling can be configured per client. Check actual dependencies and version properties before assuming which metrics are emitted.

Avoid placing raw URLs containing SKUs/customers or tokens into metric labels. Never print tokens or sensitive payloads from `RequestInterceptor`.

**HTTP status 504 differs from a client-side read timeout.** If a gateway returns HTTP 504, record `status=504`. If the client times out without receiving a response, record `failure_kind=TIMEOUT` with no HTTP status; never fabricate an HTTP status.

## 13. Unit-Testing RequestInterceptor Independently

### 13.1. Unit Testing Interceptors with RequestTemplate

`ServiceBearerInterceptor` can be tested directly using Feign's `RequestTemplate`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import feign.RequestTemplate;
import java.util.Collection;
import org.junit.jupiter.api.Test;

class ServiceBearerInterceptorTest {

    @Test
    void addsCurrentServiceToken() {
        ServiceTokenProvider provider = () -> "test-abc";
        ServiceBearerInterceptor interceptor =
                new ServiceBearerInterceptor(provider);

        RequestTemplate template = new RequestTemplate();
        interceptor.apply(template);

        Collection<String> values =
                template.headers().get("Authorization");

        assertFalse(values == null || values.isEmpty());
        assertEquals("Bearer test-abc", values.iterator().next());
    }
}
```

This test proves the interceptor sets the header from the provider. It **does not prove** Spring wired it to the right named client, that other clients do not receive it, or that TLS/pooling/timeouts work. Integration tests are needed for those.

### 13.2. Testing Token Refresh and Concurrent Requests

Create a thread-safe test token provider that returns token A in one phase and token B after a controlled update. Have multiple threads invoke the client and verify each request carries the token issued for that call without leaking another request's token.

Do not write a mutable `currentToken` bean and call it from threads hoping tests "pass by coincidence"—that is the exact anti-pattern being eliminated. To catch races, run parallel barrier/latch tests and inspect headers recorded at a mock HTTP server.

## 14. Integration Testing Configuration Isolation Across Clients

To prove per-client configuration works properly, spin up **two HTTP mock servers** on distinct addresses (or one server with distinct routes asserting identity clearly). Boot a Spring Boot test context with:

- `inventoryClient` using `InventoryFeignConfiguration` pointing to the mock Inventory base URL.
- `paymentClient` using `PaymentFeignConfiguration` pointing to the mock Payment base URL.
- Dedicated timeouts and error decoders, ensuring no client-specific interceptor beans reside in the parent context.
- A test token provider bean for service tokens as needed.

Essential test matrix:

| Scenario | Simulated Request/Response | Assertions Required |
|---|---|---|
| Inventory GET | `GET /v1/stock` | Has Inventory token header, no Payment token |
| Payment POST | `POST /v1/payments` | Has Payment metadata, no Inventory token |
| Concurrent calls | Callers A and B using different tokens | No cross-request header/token mixing |
| Missing credential | Provider returns `null`/blank | Fails before sending; never reuses stale token |
| Token refresh | Provider safely rotates token | Next call gets new token without mutating interceptor |
| Default headers | `X-Client-Name` | Only contract-approved headers present |
| Inventory HTTP 404 | Mock returns 404 | Only Inventory maps to NotFound |
| Payment HTTP 404 | Mock returns 404 | Not misclassified by Inventory's decoder |
| 429 + Retry-After | Mock returns 429 | Retry policy bounded, no overload |
| HTTP 503 | Mock returns 503 | Feign error captures HTTP status, not network failure |
| Connect failure | Unreachable host/port | No HTTP status; classified as transport error |
| Read timeout | Server accepts request then delays response | Classified as timeout, not fabricated HTTP 504 |
| POST timeout after server processing | Mock persists payment then holds response | Retries do not duplicate transactions |
| DEBUG/BASIC logging | Calls through Feign | `Authorization` and sensitive payloads absent from logs |
| Pool saturation | Multiple requests holding connections | Observe pending leases and concurrency bounds |
| URI special chars | SKU containing `&`/`+`/`%` | No double encoding, no malformed query parameters |

### Testing for Parent Context Configuration Leaks

Create a minimal Spring application context test containing both clients, then:

1. Mock Inventory receives a request and asserts `Authorization: Bearer inventory-test`.
2. Mock Payment receives a request and asserts **absence** of `Authorization: Bearer inventory-test`.
3. Run concurrent requests across both.
4. Verify any intentionally shared interceptor headers appear on both clients as designed.
5. If Payment receives the Inventory token, inspect component scanning, client configuration, `requestInterceptors` properties, and parent inheritance.

This catches a dangerous bug that `RequestTemplate`-level unit tests of a single interceptor **cannot detect**.

### Testing Timeout Phases Properly

A server handler calling `Thread.sleep(...)` after accepting TCP **does not test connect timeout**. It tests slow server responses / read timeout. Testing connect stalls requires controlled network proxies/fault injection; testing pool acquisition timeout requires capping the pool and holding connections open; testing TLS mismatches requires HTTPS/truststore tests. Never run a single mock HTTP response and claim full resilience under abnormal networks.

## 15. Easily Confused Cases: Global vs. Per-Client Configuration

### Case A: Same Non-Sensitive Header for All Clients

If every external service accepts `X-Client-Name: order-service`, a shared interceptor or default header policy may be reasonable. Ensure it does not duplicate headers or inject disallowed headers on strict partners.

### Case B: Inventory Token Belongs Only to Inventory

Place the `RequestInterceptor` inside `InventoryFeignConfiguration` outside the root component scan and bind it via `configuration=...`. Unit-test the interceptor and integration-test that Payment never receives the token.

### Case C: Two Clients Sharing `name` with Different Policies

Give the two interfaces distinct `contextId` values and matching configurations. Avoid bean/configuration name collisions and verify property mapping and inheritance in your active version.

### Case D: Spring Property Silently Overrides Java Bean

A developer edits `Request.Options` timeouts in Java configuration while `spring.cloud.openfeign.client.config.inventoryClient.readTimeout` still holds an older value. Under default property-first precedence, the Java number is ignored. Standardize one source of truth or explicitly configure `default-to-properties` and test at runtime.

### Case E: Interceptor Always Attaches Token, Yet API Returns 401

The token may have the wrong audience, scope, signature, or be expired. Fix by inspecting the OAuth2/token provider, clock skew, mTLS, and redacted outbound headers. Never blindly retry the exact same credential just because the interceptor ran.

## 16. Comparing OpenFeign with HTTP Interface, RestClient, and WebClient

In Spring Framework 6.1, learners encounter both **Spring HTTP Interface** (`@HttpExchange`/`HttpServiceProxyFactory`) and **Spring Cloud OpenFeign**. Both enable HTTP calls via Java interfaces, but their architectures differ.

| Criterion | Spring Cloud OpenFeign | Spring HTTP Interface |
|---|---|---|
| Client declaration | `@FeignClient` + Spring MVC mapping annotations | `@HttpExchange`, `@GetExchange`, `@PostExchange` |
| Proxy creation | Spring Cloud OpenFeign infrastructure with `@EnableFeignClients` | `HttpServiceProxyFactory.createClient(...)` |
| Adapter/transport | Feign client, encoder/decoder, HTTP transport | `RestClientAdapter`, `WebClientAdapter`, or other adapter |
| Adding request metadata | `RequestInterceptor` | Request headers, `RestClient` interceptor, or `WebClient` filter |
| Per-client configuration | Named Feign client context, `configuration=...`, OpenFeign properties | Build/configure dedicated `RestClient`/`WebClient` before creating proxy |
| HTTP error mapping | `ErrorDecoder` | Underlying `RestClient`/`WebClient` status handling |
| Reactive model | Primarily synchronous Feign client in common Spring Cloud OpenFeign usage | Can use `WebClientAdapter` returning `Mono`/`Flux` |
| Lifecycle/pooling | Transport beneath Feign | Transport beneath `RestClient`/`WebClient` |

Neither automatically guarantees timeouts, retries, or idempotency. Choose the tool fitting your existing system, Spring Cloud dependencies, and synchronous/reactive needs. Never attempt to pass a Feign `RequestInterceptor` to `WebClient` as if it were an `ExchangeFilterFunction`: their APIs and lifecycles differ.

## 17. Design Exercise: OrderService Integrating Three Partners

An ordering system integrates with:

- **Inventory API:** GET stock lookup, dedicated service token, short timeout.
- **Pricing API:** GET price calculation, dedicated API key, requires response size limits and schema validation.
- **Payment API:** POST payment execution, dedicated mTLS/credentials, idempotency key, reconciliation on unknown outcomes.

Requirements:

1. Each partner has its own Feign client with explicit `name`, base URL, and configuration.
2. Inventory has a `RequestInterceptor` fetching a thread-safe service token; Payment never receives Inventory's token.
3. Pricing sends an API key header from a dedicated provider, excluded from global parent interceptors if only Pricing needs it.
4. Payment accepts the idempotency key as a service method argument, keeping it constant across all attempts of the same transaction.
5. Timeouts, pools, and TLS are configured on the HTTP transport per SLA; business deadlines cover retries and backoff.
6. HTTP 4xx/5xx responses are classified by `ErrorDecoder`/adapter; DTO decode failures are never masked as "out of stock."
7. `RequestInterceptor` stores no mutable per-caller state; tokens never appear in logs.
8. Test each client against independent HTTP mock servers, including concurrent calls and abnormal network conditions.

Architecture diagram:

```mermaid
flowchart TB
    A["OrderService"] --> B["InventoryGateway"]
    A --> C["PricingGateway"]
    A --> D["PaymentGateway"]
    B --> E["InventoryFeignClient"]
    C --> F["PricingFeignClient"]
    D --> G["PaymentFeignClient"]
    E --> H["Inventory config + token provider"]
    F --> I["Pricing config + API key"]
    G --> J["Payment config + idempotency"]
    H --> K["HTTP transport / timeout / pool"]
    I --> K
    J --> L["Payment transport / mTLS / pool"]
    K --> M["Inventory + Pricing APIs"]
    L --> N["Payment API"]
```

In production code, separate pools per policy or a shared managed transport pool can be used as appropriate; the diagram illustrates responsibility boundaries rather than requiring one pool per client. Balance resource isolation against connection-management overhead.

## 18. Self-Check Questions

1. When does `RequestInterceptor.apply(RequestTemplate)` run relative to transmitting the HTTP request?
2. Why is `RequestInterceptor` unsuitable for decoding a `404` response or handling HTTP `503`?
3. How does `@FeignClient(configuration=...)` isolate configuration per client?
4. Why can placing a client-specific configuration class inside a `@ComponentScan` package cause its interceptor to apply to other clients?
5. What roles do `name` and `contextId` play when multiple Feign clients target the same service?
6. If tokens refresh, should an interceptor store the token in a mutable field or query a thread-safe provider per request?
7. For user/tenant tokens, when is `@RequestHeader("Authorization")` safer than an interceptor reading a `ThreadLocal`?
8. Why can `volatile currentToken` still mix credentials between two threads?
9. How does `defaultRequestHeaders` differ from `requestInterceptors`?
10. When properties and Java beans both set the same option, what role does `default-to-properties` play?
11. Does Spring Cloud OpenFeign retry all network errors by default like Feign core?
12. Why is `readTimeout` not equivalent to the deadline of an entire order-placement workflow?
13. When HTTP `504` arrives, why must it not be classified as a local connect timeout?
14. If the Payment API returns `404`, why shouldn't it share `InventoryErrorDecoder` by default?
15. Why must an idempotency key never be generated randomly inside an interceptor per attempt?
16. Which headers should interceptors generally avoid setting because transport manages them?
17. When enabling `HEADERS` or `FULL` logging, what kinds of data must be protected?
18. What does a `RequestTemplate` unit test prove, and what does it fail to prove?
19. How do you test that an Inventory token does not leak to the Payment Feign client?
20. Why does a mock handler sleeping after accepting a request fail to test connect timeout?
21. How does OpenFeign's `RequestInterceptor` differ from WebClient's `ExchangeFilterFunction`?
22. When should Feign clients/transports be separated per partner instead of sharing one global HTTP configuration?

## 19. References

- Spring Cloud OpenFeign Reference: [Spring Cloud OpenFeign](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html). When using Spring Boot 3.3, cross-check the documentation for the matching Spring Cloud branch rather than assuming the latest release behaves identically.
- Spring Cloud project documentation: [Spring Cloud](https://spring.io/projects/spring-cloud), covering release trains and Spring Boot version compatibility.
- OpenFeign core: [OpenFeign project](https://github.com/OpenFeign/feign), explaining `RequestInterceptor`, `RequestTemplate`, `ErrorDecoder`, `Retryer`, and HTTP client transports.
- Spring Framework 6.1 Reference: [Spring HTTP Interface](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface), for comparing `@HttpExchange` and OpenFeign.

These links serve as API and conceptual references; verify exact versions before applying them to a real repository.

**Key takeaway:** Spring Cloud OpenFeign's `RequestInterceptor` mutates the **outbound `RequestTemplate` before dispatch**, making it suited for headers and request metadata—**not** response handling, retries, timeouts, or connection pools. Across multiple upstreams, isolate interceptors via `@FeignClient(configuration=...)` and named client contexts, keeping client-specific beans out of parent component scanning. Keep interceptors stateless, token providers thread-safe, pass per-user credentials via method headers, and test multiple clients concurrently. Timeouts, TLS, error decoding, retries, idempotency, and observability must still be configured at their respective layers for a reliable HTTP client.
