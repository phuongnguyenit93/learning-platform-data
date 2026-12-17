# Separating Transport Configuration, Communication Client, and Business Orchestration

## 1. The Problem: One Service Handling Both HTTP Connections and Business Decisions

In the **Integration Layer Design** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, learning content focuses on designing reliable HTTP clients for integration applications: URIs, headers, methods, responses, authentication, timeouts, retries, connection pooling, and testing abnormal network conditions.

A Checkout application must retrieve product information from Catalog, receive a shipping quote from Shipping, and then call Billing to process payment. A first version easily bundles all work into a single method:

~~~java
public CheckoutReceipt checkout(CheckoutCommand command) {
    // Create a new HttpClient.
    // Concatenate Catalog/Shipping/Billing URLs.
    // Manually fetch an access token and write the Authorization header.
    // Parse HTTP 200/400/409/429/503.
    // Retry network errors directly inside a while loop.
    // Calculate totals, decide whether to create an order, update the database.
    // Return ResponseEntity to the caller.
    // ...
}
~~~

When written that way, a TLS/proxy change forces Checkout to be modified; an upstream JSON response change alters pricing calculation logic; a Billing timeout error might be retried like a safe GET even though the payment was actually created.

**Three responsibility groups must be separated:**

1. **Transport configuration**: creates and manages the HTTP client/connector, TLS, proxy, pool, connect/read timeouts, redirects, and resources.
2. **Upstream communication client (HTTP adapter)**: knows each provider's endpoints, methods, URI templates, headers, request/response DTOs, HTTP statuses, and errors.
3. **Business orchestration (application orchestration)**: decides whom to call, in what order, combines results, applies deadlines and idempotency, handles partial failures/sagas, and returns domain outcomes.

Separating responsibilities does not necessarily require creating multiple microservices or multiple build modules. It can be done in a single Spring or plain Java application using clear interfaces, constructors, and dependency rules.

### 1.1. Learning Outcomes

Learners will be able to:

- Identify who owns transport, HTTP protocol details, domain ports, and business workflows.
- Configure clients per upstream with explicit TLS, pools, credentials, and timeouts.
- Translate vendor DTOs into typed data/domain errors without forcing the domain to import HTTP classes.
- Allocate retries/bulkheads/deadlines at the right layer, avoiding multiplied attempts or duplicated side effects.
- Use Spring RestClient/WebClient and JDK HttpClient without mixing HTTP setup into use cases.
- Test orchestration using fake ports, test adapters with a mock HTTP server, and test real transport with network faults.
- Control N+1/fan-out, authorization scopes, and logs/metrics in the integration layer.
- Design lifecycle/shutdown and safely update configurations when upstreams change.

### 1.2. A Quick Question

When Billing returns HTTP 409, who understands that as "payment already exists"? When the proxy changes, who updates the configuration? When a POST whose body has already been sent times out, who decides whether it can be retried? If only one class answers all three questions, the boundaries are not yet clear.

## 2. Logical Architecture and Dependency Direction

~~~mermaid
flowchart TB
    ENTRY["Controller / Message Consumer"] --> USE["CheckoutUseCase — orchestration"]
    USE --> CPORT["CatalogPort"]
    USE --> SPORT["ShippingPort"]
    USE --> BPORT["BillingPort"]
    CPORT --> CAD["CatalogHttpAdapter"]
    SPORT --> SAD["ShippingHttpAdapter"]
    BPORT --> BAD["BillingHttpAdapter"]
    CAD --> CC["Catalog RestClient"]
    SAD --> SC["Shipping WebClient"]
    BAD --> BC["Billing RestClient"]
    CC --> TC["Transport configuration"]
    SC --> TC
    BC --> TC
    TC --> OUT["Upstream HTTPS endpoints"]
    SEC["Credential provider / secrets"] -.-> CAD
    SEC -.-> BAD
    O11Y["Tracing, metrics, redaction"] -.-> TC
    O11Y -.-> CAD
    O11Y -.-> SAD
    O11Y -.-> BAD
~~~

The diagram represents **logical** dependencies rather than requiring all three clients to share a single pool. In production, Catalog/Billing may use different TLS contexts, token sources, or network routes. A single upstream may also have multiple adapters sharing the same transport.

### 2.1. Responsibility Matrix

| Layer | Responsible For | Avoid Doing |
| --- | --- | --- |
| Transport | TLS, proxy, connections, executor, pooling, connect timeout, redirects | Payment confirmation rules |
| HTTP adapter | Endpoint, URI, headers, DTOs, HTTP status, error mapping | Deciding all workflow retries on its own |
| Application orchestration | Call order, deadlines, required/optional dependencies, idempotency, saga, result | Creating TCP clients, manually handling `HttpHeaders` |
| Domain/ports | Business semantics, typed ports/errors | Importing `WebClientResponseException` |
| Cross-cutting infrastructure | Tokens, secrets, tracing/metrics, bulkheads | Making domain decisions outside policy |

### 2.2. Dependency Direction

~~~text
application use case ---> domain/application ports
HTTP adapter -----------> port interface (implements)
HTTP adapter -----------> HTTP library / transport
Spring configuration ---> creates and wires transport + adapters + use case
~~~

This is a variant of ports-and-adapters/hexagonal architecture. The goal is not "putting an interface on every method," but preventing business policy from depending on volatile details such as RestClient, URIs, and vendor HTTP statuses.

### 2.3. One HTTP Endpoint Does Not Equal One Port

A port should reflect the **capability the application needs**: `CatalogPort.loadProduct(ProductId)`, `ShippingPort.quote(...)`, `BillingPort.createPayment(...)`. An HTTP adapter can call multiple endpoints to fulfill a single capability, provided lifecycle/timeouts/fan-out are controlled.

## 3. Classifying Changes to Place Code in the Right Layer

| What Changes | Appropriate Layer |
| --- | --- |
| Staging/prod base URL changes | Configuration |
| Trust store/mTLS certificate rotation | Transport/secret infrastructure |
| Proxy, HTTP/2, keep-alive, pool max | Transport |
| Vendor changes `GET /v1/products/{id}` to `/v2/...` | HTTP adapter |
| Vendor renames `price_cents` | DTO/mapper in adapter |
| Vendor returns 429 and Retry-After | HTTP adapter parsing + shared retry policy |
| Shipping fee unavailable, should checkout continue? | Application orchestration |
| Payment needs an order-based idempotency key | Domain/application workflow + adapter header |
| Tax calculation rules change | Domain |
| Public API must return 422 instead of 409 | Controller/API error mapper |
| Add trace ID and metrics for upstream | Cross-cutting instrumentation |
| Separate permissions for tenant A/B | Authentication/authorization, adapter credential scope |

### 3.1. HTTP 404 Example

The Catalog adapter receives `404 Not Found` from the vendor and translates it into `ProductNotFound(productId)`. `CheckoutUseCase` decides to stop, while the public API controller returns a status according to the **application's contract**. Do not blindly forward the vendor's HTTP 404 to the public API because the two contracts may differ.

### 3.2. Billing Timeout Example

The HTTP adapter distinguishes connect timeout, response timeout, transport reset, and status 503. However, the application use case knows which idempotency key the payment POST already used and that the remote outcome may be unknown. **Do not retry a POST simply because the HTTP adapter saw an IOException**, and do not treat a timeout as proof that the payment failed.

### 3.3. Expired Token Example

The credential provider knows how to cache/refresh tokens; the adapter knows how to attach `Authorization` and detect 401; application policy decides whether the operation may be replayed after re-authentication. Each layer holds part of the responsibility. Avoid interceptors that automatically re-authenticate indefinitely for every request, especially methods with side effects.

## 4. Anti-patterns: "God HTTP Service" and Fake Abstractions

~~~java
@Service
public final class CheckoutService {
    public Receipt checkout(String orderId) {
        // 1. new HttpClient inside the request.
        // 2. Build URL with string + orderId.
        // 3. Fetch token, add header.
        // 4. Deserialize JSON from Catalog/Shipping/Billing.
        // 5. Retry all exceptions in a while loop.
        // 6. Decide order status.
        // 7. Return public ResponseEntity.
        return null;
    }
}
~~~

Problems: any change can force edits to the same class, business tests must deeply mock HTTP, vendor coupling leaks into the domain, connection pools suffer churn, and retries risk creating duplicate payments.

### 4.1. Renaming Files Is Not Separating Responsibilities

Three classes named `TransportService`, `IntegrationService`, and `CheckoutService` still do not help if they all share global mutable URLs/tokens, issue requests directly, and enforce the same business rules. Proper separation must show up in the **API surface**, dependency direction, ownership, and tests.

### 4.2. Generic Request APIs Should Not Leak into Use Cases

~~~java
// Unsuitable for application use cases:
Object invoke(String url, String method, Object body);
Map<String, Object> request(String path, Map<String, String> headers);
~~~

A generic HTTP helper may be useful beneath adapters, but if `CheckoutUseCase` has to cast a `Map` and inspect vendor error codes, there is no protocol boundary yet. The business layer needs typed contracts and clear semantics.

### 4.3. Do Not Treat More Layers as a Goal in Itself

An application calling a single service with a single endpoint may only need a small adapter. Do not force an entire port/factory/mapper/repository/registry/service hierarchy if there is no vendor-swap, security, testing, or ownership reason. **Fewer layers with clear responsibilities** are better than many layers that merely forward method calls.

## 5. Transport Configuration: Establishing How Network Communication Happens

Transport decides **how bytes travel over the network**, not "whether an invoice should be created."

Primary responsibilities:

1. Choosing the HTTP stack: JDK HttpClient, Apache HC5, Reactor Netty, Jetty, OkHttp.
2. TLS validation, trust material, client certificates/mTLS, certificate rotation.
3. Proxies, network routes, egress allowlists, and redirects.
4. Connection pools, HTTP/1.1 keep-alive, HTTP/2 multiplexing, idle/TTL eviction.
5. Connect, pool-acquire, and response/read timeouts per implementation.
6. Executors/event loops/schedulers and shutdown lifecycle.
7. Cookie jars or HTTP response caches if required by contract and within security scope.
8. Redacted transport diagnostics and instrumentation.
9. Resource ownership: sockets, streams, pooled buffers, file handles.
10. Per-upstream isolation when TLS/credentials/pools differ.

### 5.1. Sensible Client Scoping

| Scenario | Choice |
| --- | --- |
| Stateless JSON API sharing host/TLS/timeouts | Reusable client/connector per dependency |
| Multiple endpoints on the same service | Can share transport and split adapters by capability |
| Two vendors with different mTLS certs | Separate TLS context/transport |
| Multiple users with session cookies | Separate cookie state per user, even if transport is safely shared |
| Background bulk download and interactive API | Consider separate pools/bulkheads to avoid starvation |
| APIs with different retry/timeout/quota rules | Separate policy profiles per operation/dependency |

A JVM-wide singleton is not an immutable rule; a per-request `HttpClient` is also usually wrong. Share by **trust/configuration boundary** and manage lifecycles explicitly.

### 5.2. Transport Timeouts Differ from Operation Deadlines

| Type | Meaning |
| --- | --- |
| Connect timeout | Applies only when establishing a new connection, not necessarily on connection reuse |
| Pool acquire timeout | Limits waiting for a lease from the pool |
| Response timeout | Library-dependent: waiting for response/headers/first byte |
| Read-idle timeout | Detects an upstream that stops sending bytes |
| Per-attempt timeout | Limits a single HTTP attempt |
| Logical operation deadline | Total across list calls, subcalls, retries, backoff, parsing, and orchestration |

For example, in JDK `HttpClient`, `connectTimeout` has no effect on an already-established pooled connection. And when `BodyHandlers.ofInputStream()` returns a response after headers, reading the stream on the caller side has its own lifecycle: **do not assume the request timeout automatically protects all subsequent file processing steps**.

## 6. HTTP Adapter: Translating Vendor Protocol into Internal Contracts

An HTTP adapter owns:

- Endpoint paths, HTTP methods, URI templates, and encoding.
- Query/headers such as `Accept`, `Content-Type`, API version, `If-None-Match`.
- Vendor request/response DTOs and schema mapping into the domain.
- HTTP status parsing, bounded error body reading, and vendor-specific codes.
- Attaching credentials for the right origin/scope via a controlled provider.
- Managing body streams and releasing responses on success/error/cancel.
- Handling protocol details such as pagination cursors, `Retry-After`, ETag, and idempotency headers.
- Dependency metrics/traces without exposing secrets.
- Contract tests to catch upstream changes.

### 6.1. Typed Internal APIs Instead of Generic Invoke

Good:

~~~java
Product findProduct(ProductId productId);
ShippingQuote quoteShipping(ShippingRequest request);
PaymentOutcome createPayment(
        PaymentCommand command, IdempotencyKey idempotencyKey);
~~~

Do not expose generic HTTP APIs up to the use case:

~~~java
ResponseEntity<JsonNode> get(
        String arbitraryUrl, HttpHeaders vendorHeaders);
Object invoke(String method, String path, Object requestBody);
~~~

A generic helper may exist inside infrastructure, but `CheckoutUseCase` should not cast `Map` or check vendor error codes.

### 6.2. Vendor DTOs Differ from Domain Models

~~~text
VendorProductResponse:
  sku = "SKU-17"
  price_minor = 125000
  currency_code = "VND"
        |
        | validate + map
        v
Product(ProductId, Money)
        |
        v
CheckoutUseCase
~~~

The adapter layer checks valid currency, non-negative amount, nullability, encoding, and field limits. If the vendor renames `price_minor` to `price_cents`, only the adapter/mapper needs to change, not the entire business flow. Never assume every money unit is cents: VND and other currencies have different minor-unit rules.

### 6.3. ResponseEntity and ClientResponse Are Infrastructure Types Only

Spring `ResponseEntity`, `ClientResponse`, `WebClientResponseException`, and JDK `HttpResponse` are useful inside adapters, not as domain APIs. If a use case calls `response.getStatusCode() == 404` to tell whether a product exists, the protocol has leaked across the boundary.

## 7. Business Orchestration: Choosing Order, Policy, and Outcome

Application orchestration knows **what the user wants to do**. For example, during checkout:

1. Validate the command, authenticated principal, and idempotency.
2. Fetch Catalog information for the requested product.
3. Request a Shipping quote, verifying currency and quote expiration.
4. Compute the total amount according to business rules.
5. Persist order state aligned with transaction boundaries.
6. Call Billing with a stable idempotency key.
7. If Billing returns an unknown outcome due to a network timeout, record pending/reconciliation instead of creating a new payment.
8. Return `CheckoutReceipt` or a typed business failure.

Adapters merely execute the calls. Transport merely sends/receives bytes. **No layer should quietly treat a payment as succeeded just because the HTTP status is 200** if the response body/business contract does not confirm it.

### 7.1. Required and Optional Dependencies

| Scenario | Potentially Valid Policy | Decision Owner |
| --- | --- | --- |
| Preview shipping estimate fails | Return "temporarily unavailable" with a partial indicator | Use case |
| Submit checkout requires exact total | Fail/stop, do not default shipping fee to 0 | Use case |
| Catalog lacks product | Return business not found | Adapter maps, use case decides |
| Billing HTTP 409 duplicate idempotency | Reconcile payment by key | Use case + Billing contract |
| Billing network timeout after POST | Unknown outcome, reconcile | Use case |
| Product image unavailable | Placeholder may be used | Use case/UI contract |
| 429 from Shipping | Rate limit / Retry-After | Adapter parses + operation policy |

### 7.2. Do Not Use Catch-All to "Increase Availability"

~~~java
try {
    return billing.createPayment(command, key);
} catch (Exception ignored) {
    return PaymentOutcome.SUCCESS;
}
~~~

This is a critical bug: exceptions may stem from network issues, schema errors, security failures, or code bugs. If the business allows best-effort handling, return an explicit `UNKNOWN/PENDING` state with telemetry and reconciliation, never fake `SUCCESS`.

## 8. Application Ports and Domain Types: Minimal Example

Define types independent of HTTP/Spring:

~~~java
import java.util.Currency;

public record ProductId(String value) {
    public ProductId {
        if (value == null ||
                !value.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Bad ProductId");
        }
    }
}

public record Money(long minorUnits, Currency currency) {
    public Money {
        if (minorUnits < 0 || currency == null) {
            throw new IllegalArgumentException("Invalid money");
        }
    }
}

public record Product(ProductId id, Money unitPrice) {}
public record ShippingQuote(Money charge, String quoteId) {}
public record CheckoutCommand(
        ProductId productId, int quantity, String addressId) {}
public record CheckoutReceipt(
        String orderId, String paymentStatus) {}
~~~

A port is a dependency of the use case:

~~~java
public interface CatalogPort {
    Product getProduct(ProductId id);
}

public interface ShippingPort {
    ShippingQuote quote(
            ProductId id, int quantity, String addressId);
}

public interface PaymentPort {
    PaymentOutcome authorize(
            String orderId,
            Money amount,
            String idempotencyKey);
}

public record PaymentOutcome(
        String paymentId, String status) {}
~~~

For production code, use enums for payment statuses and stricter validation, such as `AUTHORIZED`, `DECLINED`, `UNKNOWN`. The snippets show multiple top-level types for readability; Java requires public top-level declarations to reside in matching files when compiled.

### 8.1. Error Model Separating HTTP and Business

~~~java
public enum DependencyProblem {
    NOT_FOUND,
    UNAUTHORIZED,
    FORBIDDEN,
    RATE_LIMITED,
    TEMPORARY_UNAVAILABLE,
    NETWORK_FAILURE,
    INVALID_RESPONSE,
    UNKNOWN_REMOTE_OUTCOME
}

public final class RemoteDependencyException
        extends RuntimeException {
    private final String dependency;
    private final DependencyProblem problem;

    public RemoteDependencyException(
            String dependency,
            DependencyProblem problem) {
        super(dependency + " failed: " + problem);
        this.dependency = dependency;
        this.problem = problem;
    }

    public String dependency() { return dependency; }
    public DependencyProblem problem() { return problem; }
}
~~~

This is an **adapter/application-boundary error**, not a replacement for all domain errors. Catalog's `NOT_FOUND` may map to `ProductNotFound`; `NETWORK_FAILURE` may cause orchestration to return `ServiceTemporarilyUnavailable`. Do not put raw URLs, tokens, cookies, full response bodies, or sensitive stack traces into public exception messages.

### 8.2. Typed Result or Exception?

Both can be appropriate:

- **Typed exceptions** for transport/contract failures that are unexpected in the normal flow.
- **Domain results/enums** for business outcomes such as payment declined or product out of stock.
- **UNKNOWN outcome** for a POST whose remote result is unclear and requires reconciliation.

Do not use `null` for all of "not found," "unauthorized," "timeout," and "no result yet."

## 9. Externalized Configuration: URIs, Timeouts, Quotas, and Secrets

A Spring Boot deployment can use per-upstream configuration instead of a single global `HTTP_TIMEOUT` variable for every dependency.

~~~yaml
integration:
  catalog:
    base-url: https://catalog.partner.example
    connect-timeout: 3s
    request-timeout: 2s
    max-response-bytes: 65536
  shipping:
    base-url: https://shipping.partner.example
    connect-timeout: 3s
    response-timeout: 4s
    max-in-memory-bytes: 262144
  billing:
    base-url: https://billing.partner.example
    connect-timeout: 3s
    request-timeout: 5s
    max-response-bytes: 65536
~~~

This is an **application-defined schema**, not Spring Boot's built-in default property names. You must define binding classes, validate values, and create clients from this configuration.

### 9.1. ConfigurationProperties and Validation

~~~java
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "integration.catalog")
public record CatalogProperties(
        URI baseUrl,
        Duration connectTimeout,
        Duration requestTimeout,
        int maxResponseBytes) {

    public CatalogProperties {
        if (baseUrl == null ||
                !"https".equalsIgnoreCase(baseUrl.getScheme())
                || baseUrl.getHost() == null
                || connectTimeout == null
                || connectTimeout.isZero()
                || connectTimeout.isNegative()
                || requestTimeout == null
                || requestTimeout.isZero()
                || requestTimeout.isNegative()
                || maxResponseBytes < 1) {
            throw new IllegalArgumentException(
                    "Invalid Catalog configuration");
        }
    }
}
~~~

In a Spring Boot application, register `@ConfigurationPropertiesScan` at the entrypoint or `@EnableConfigurationProperties(CatalogProperties.class)` on configuration classes. Values are validated **fail-fast at startup** so the service does not start with plain HTTP URLs or negative timeouts.

### 9.2. Base URL Must Not Be Treated as an SSRF Policy

`baseUrl` eliminates hardcoded URLs, but if the application accepts an absolute URI from user input, requests can go to a different host. Adapters should construct paths themselves from validated IDs and must not expose `get(String arbitraryUrl)` to arbitrary callers. Block redirects/egress outside the allowlist at the appropriate boundary.

### 9.3. Credentials Differ from Non-Sensitive Configuration

Do not store API keys, tokens, or keystore passwords in plaintext inside committed YAML. Use a secret provider, environment injection appropriate to the threat model, or workload identity. Credential rotation has its own lifecycle; tokens/signed headers should be selected per request or managed session, not cached as a permanent Bearer token from startup.

### 9.4. Quotas Are More Than Just Timeouts

Configuration can also include `maxConcurrentRequests`, `requestsPerSecond`, `maxRetryAttempts`, and `maxInFlightBytes`. These policies should have per-dependency defaults and allow per-operation overrides **within safe bounds**, rather than letting callers raise them arbitrarily.

## 10. Spring: Composition Root Creating JDK Transport and RestClient

The following example uses Spring Framework 6.1+ and Java 21 to illustrate lifecycle. Spring `RestClient.Builder.requestFactory(...)` selects an explicit transport rather than relying on classpath auto-detection.

~~~java
import java.net.http.HttpClient;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(CatalogProperties.class)
public class PartnerClientConfiguration {

    @Bean(destroyMethod = "close")
    public HttpClient catalogTransport(CatalogProperties props) {
        return HttpClient.newBuilder()
                .connectTimeout(props.connectTimeout())
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    @Bean("catalogRestClient")
    public RestClient catalogRestClient(
            @Qualifier("catalogTransport") HttpClient transport,
            CatalogProperties props) {

        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(transport);

        factory.setReadTimeout(props.requestTimeout());

        return RestClient.builder()
                .baseUrl(props.baseUrl().toString())
                .requestFactory(factory)
                .defaultHeader("Accept", "application/json")
                .build();
    }
}
~~~

**Important version notes:**

- Java 21 `HttpClient` has `close/shutdown` lifecycle methods; on Java 17 do not use `@Bean(destroyMethod="close")` as above without checking the JDK API. Lifecycle configuration can be separated by JDK version.
- Spring's `JdkClientHttpRequestFactory.setReadTimeout` has factory/JDK-specific semantics; check the Javadoc for your specific version and do not treat it as Checkout's overall deadline.
- `RestClient` is built once and can serve many concurrent requests. Do not call `new RestClient.Builder` on every request or close the underlying `HttpClient` after each call.
- Bearer token configuration should reside in a credential provider/interceptor suited to each request and security context; the example above intentionally does not hardcode a token.
- If certificate pinning, custom SSL context/mTLS, proxy, or observability are needed, configure transport/adapter explicitly and verify the exact library version.

### 10.1. Why a Dedicated Transport Bean for Catalog?

Catalog has a single trust boundary, fixed base URL, and timeout profile. If Billing requires mTLS and a different deadline, it should have its own `billingTransport` instead of reusing `catalogTransport` just because both use HTTPS.

### 10.2. Spring Boot and Connector Defaults

Spring Boot and Spring Framework may choose the underlying client based on dependencies on the classpath or Boot version configuration. For reproducible behavior (TLS, redirects, timeouts), explicitly choose the request factory or verify the actual runtime factory; do not assume all `RestClient` instances use JDK or Apache.

### 10.3. Bean Names and Injection

When multiple `RestClient` beans exist, use `@Qualifier("catalogRestClient")` or custom qualifiers. Never accidentally inject the Billing `RestClient` into the Catalog adapter; that bug both hits the wrong endpoint and leaks auth headers.

## 11. CatalogHttpAdapter with Spring RestClient: Status Checking and DTO Mapping

The example below implements `CatalogPort` using the `RestClient` configured in section 10. Assumed upstream JSON:

~~~http
GET /v1/products/SKU-17 HTTP/1.1
Host: catalog.partner.example
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-17","price_minor":125000,"currency_code":"VND"}
~~~

### 11.1. Adapter Code

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.Currency;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

record CatalogProductDto(
        @JsonProperty("sku") String sku,
        @JsonProperty("price_minor") long priceMinor,
        @JsonProperty("currency_code") String currencyCode) {}

@Component
public final class CatalogHttpAdapter implements CatalogPort {
    private static final int MAX_BYTES = 64 * 1024;

    private final RestClient client;
    private final ObjectMapper json;

    public CatalogHttpAdapter(
            @Qualifier("catalogRestClient") RestClient client,
            ObjectMapper json) {
        this.client = client;
        this.json = json;
    }

    @Override
    public Product getProduct(ProductId id) {
        try {
            return client.get()
                    .uri("/v1/products/{id}", id.value())
                    .accept(MediaType.APPLICATION_JSON)
                    .exchange((request, response) -> {
                        int status = response.getStatusCode().value();

                        if (status == 404) {
                            throw failure(DependencyProblem.NOT_FOUND);
                        }
                        if (status == 401 || status == 403) {
                            throw failure(status == 401
                                    ? DependencyProblem.UNAUTHORIZED
                                    : DependencyProblem.FORBIDDEN);
                        }
                        if (status == 429) {
                            throw failure(DependencyProblem.RATE_LIMITED);
                        }
                        if (status >= 500) {
                            throw failure(
                                    DependencyProblem.TEMPORARY_UNAVAILABLE);
                        }
                        if (status != 200) {
                            throw failure(
                                    DependencyProblem.INVALID_RESPONSE);
                        }

                        MediaType type =
                                response.getHeaders().getContentType();
                        if (type == null ||
                                !MediaType.APPLICATION_JSON
                                        .isCompatibleWith(type)) {
                            throw failure(
                                    DependencyProblem.INVALID_RESPONSE);
                        }

                        // Limit actual response bytes.
                        byte[] bytes = response.getBody()
                                .readNBytes(MAX_BYTES + 1);
                        if (bytes.length > MAX_BYTES) {
                            throw failure(
                                    DependencyProblem.INVALID_RESPONSE);
                        }

                        CatalogProductDto dto =
                                json.readValue(
                                        bytes, CatalogProductDto.class);

                        if (dto == null ||
                                !id.value().equals(dto.sku()) ||
                                dto.currencyCode() == null ||
                                dto.priceMinor() < 0) {
                            throw failure(
                                    DependencyProblem.INVALID_RESPONSE);
                        }

                        try {
                            Currency currency = Currency.getInstance(
                                    dto.currencyCode());
                            return new Product(
                                    id,
                                    new Money(
                                            dto.priceMinor(), currency));
                        } catch (IllegalArgumentException badCurrency) {
                            throw failure(
                                    DependencyProblem.INVALID_RESPONSE);
                        }
                    });
        } catch (ResourceAccessException transportError) {
            throw failure(DependencyProblem.NETWORK_FAILURE);
        }
    }

    private static RemoteDependencyException failure(
            DependencyProblem problem) {
        return new RemoteDependencyException("catalog", problem);
    }
}
~~~

**Notable points:**

- Returns `Product`, not `ResponseEntity` or raw JSON.
- Uses a URI variable to encode the product ID; the product ID is also validated at the domain boundary.
- `exchange()` lets the caller inspect 200/404/429/5xx directly. **Status handlers configured for `retrieve()` do not apply to `exchange()`**.
- On errors, it does not attempt to deserialize an error page into `CatalogProductDto`.
- Bounds bytes while reading. Production must also bound error bodies, headers, and decompressed size per contract.
- Verifies that the response ID matches the requested ID to avoid mapping data for another identity.
- Does not perform HTTP retries inside `getProduct`. The policy layer decides retries for this operation.
- Timing, DNS, TLS, proxy, and client pooling live in transport configuration; the adapter does not create a new client.

### 11.2. Example Limitations Requiring Expansion

- `ResourceAccessException` represents certain Spring I/O failures; other runtime errors may come from message converters/interceptors. Do not catch every exception and label it `NETWORK_FAILURE`.
- With `gzip` responses, `Content-Length` may refer to the compressed body. Bound actual bytes after decompression and test the production connector.
- The Java primitive `long priceMinor` cannot distinguish a "missing field" from `0` when Jackson maps primitives. If required by contract, use `Long`/validation or a schema-aware deserializer.
- Validating `Currency.getInstance` alone is insufficient: ensure the currency is within the business-allowed set.
- `Retry-After` on 429/503 may need to preserve **safe metadata** in the exception without logging raw headers.
- Upstream redirects must be disabled or host-checked; never follow vendor-returned URLs to out-of-policy hosts.

## 12. Orchestrator: Coordinating via Ports Without Knowing HTTP Statuses

The use case needs ports and a repository managing order state. Illustrative example:

~~~java
public interface CheckoutRepository {
    String getOrCreateOrderId(
            String authenticatedCustomerId,
            String clientOperationKey);
    void markAuthorized(String orderId, String paymentId);
    void markPendingReconciliation(String orderId);
}

public final class CheckoutUseCase {
    private final CatalogPort catalog;
    private final ShippingPort shipping;
    private final PaymentPort billing;
    private final CheckoutRepository orders;

    public CheckoutUseCase(
            CatalogPort catalog,
            ShippingPort shipping,
            PaymentPort billing,
            CheckoutRepository orders) {
        this.catalog = catalog;
        this.shipping = shipping;
        this.billing = billing;
        this.orders = orders;
    }

    public CheckoutReceipt execute(
            String authenticatedCustomerId,
            String clientOperationKey,
            CheckoutCommand command) {

        if (authenticatedCustomerId == null ||
                authenticatedCustomerId.isBlank() ||
                clientOperationKey == null ||
                clientOperationKey.isBlank() ||
                command.quantity() < 1 ||
                command.quantity() > 100) {
            throw new IllegalArgumentException(
                    "Invalid checkout command");
        }

        // Ports hide vendor HTTP/JSON specifics.
        Product product = catalog.getProduct(
                command.productId());
        ShippingQuote quote = shipping.quote(
                command.productId(),
                command.quantity(),
                command.addressId());

        if (!product.unitPrice().currency()
                .equals(quote.charge().currency())) {
            throw new IllegalStateException(
                    "Currency mismatch");
        }

        long items = Math.multiplyExact(
                product.unitPrice().minorUnits(),
                command.quantity());
        long totalMinor = Math.addExact(
                items, quote.charge().minorUnits());

        Money amount = new Money(
                totalMinor, product.unitPrice().currency());

        // This must be an idempotent operation in the repository.
        String orderId = orders.getOrCreateOrderId(
                authenticatedCustomerId, clientOperationKey);

        // A stable key per logical order.
        // Production uses a collision-resistant key generation/persistence scheme.
        String paymentKey = "authorize:" + orderId;

        try {
            PaymentOutcome outcome = billing.authorize(
                    orderId, amount, paymentKey);

            if ("AUTHORIZED".equals(outcome.status())) {
                orders.markAuthorized(
                        orderId, outcome.paymentId());
                return new CheckoutReceipt(
                        orderId, "AUTHORIZED");
            }
            if ("UNKNOWN".equals(outcome.status())) {
                orders.markPendingReconciliation(orderId);
                return new CheckoutReceipt(
                        orderId, "PENDING_RECONCILIATION");
            }

            // DECLINED/FAILED must be mapped per domain contract.
            return new CheckoutReceipt(orderId, "DECLINED");
        } catch (RemoteDependencyException error) {
            if (error.problem() ==
                    DependencyProblem.UNKNOWN_REMOTE_OUTCOME) {
                orders.markPendingReconciliation(orderId);
                return new CheckoutReceipt(
                        orderId, "PENDING_RECONCILIATION");
            }
            throw error;
        }
    }
}
~~~

### 12.1. Why Billing Retries Do Not Belong in a Catch Block

If Billing receives the POST and creates an authorization but the response is lost, a new attempt with a different key may create a duplicate payment. The orchestrator must persist the **idempotency key** and be able to query/reconcile remote state; retrying is safe only if the Billing contract guarantees idempotency by key. A network exception does not prove the remote transaction rolled back.

### 12.2. This Is Not Yet a Complete Production Saga

The example lacks a transactional outbox, concurrency locks, full state transitions, double-spending protection, or crash handling after remote success but before `orders.markAuthorized`. In production:

1. Lock/identify the logical operation and durably store the idempotency key.
2. Separate local DB transactions from network I/O.
3. Persist a `PENDING` state before external side effects when needed.
4. Query Billing by key to reconcile if the outcome is unknown.
5. Use a state machine to prevent double authorization or overwriting a "paid order."
6. Run controlled retry jobs with proper access controls and auditing.
7. If compensation is needed, model refunds/cancellations and eventual consistency rather than faking a distributed transaction.

These decisions belong to the use case/application domain, **not to the connection pool or a RestClient interceptor**.

## 13. Error Taxonomy: Errors Look Similar in HTTP but Differ in Meaning

A resilient integration layer must preserve certainty level and retryability.

| Source | Example | Adapter Mapping | What Use Case Typically Does |
| --- | --- | --- | --- |
| HTTP 404 Catalog | SKU does not exist | NOT_FOUND/ProductMissing | Stop checkout |
| HTTP 404 Billing | Payment ID does not exist | Billing-specific result | May reconcile by order key |
| HTTP 401 | Wrong/expired token | UNAUTHORIZED | Bounded re-auth if allowed |
| HTTP 403 | Insufficient permission | FORBIDDEN | Do not retry blindly |
| HTTP 409 | Resource conflict | Domain/vendor conflict | Reconcile operation |
| HTTP 422 | Rejected data | Validation failure | Inform caller to fix request |
| HTTP 429 | Rate limit | RATE_LIMITED + sanitized Retry-After | Budget-aware wait/retry |
| HTTP 503 | Upstream unavailable | TEMPORARY_UNAVAILABLE | Bounded retry for reads/idempotent ops |
| TCP connect timeout | Request did not reach app server | NETWORK_FAILURE | May retry reads |
| Read timeout after POST body | Remote outcome unknown | UNKNOWN_REMOTE_OUTCOME | Reconcile/avoid duplicate |
| TLS certificate mismatch | Origin not trusted | Security/transport failure | Never disable verification |
| Invalid JSON/schema | HTTP 200 but body violates contract | INVALID_RESPONSE | Fail/alert, do not use data |
| Local deadline exceeded | Operation ran out of time | CANCELLED/DEADLINE_EXCEEDED | Stop subcalls and report |

### 13.1. Retryability Depends on More Than Just the Error

`NETWORK_FAILURE` on a Catalog GET can be retried, whereas `NETWORK_FAILURE` after a Billing POST may have an unknown remote outcome. Therefore, a blanket `retryable=true` flag for all operations is too simplistic. The decision must consider method semantics, body replayability, idempotency key, stage, deadline, and retry policy.

### 13.2. Do Not Leak Raw Vendor Errors to the Public API

A vendor may return:

~~~json
{
  "code":"BILLING_DUPLICATE_778",
  "message":"Duplicate payment against internal provider id 91627"
}
~~~

The public API should not return raw responses containing provider details or internal identifiers. The adapter translates them into safe domain error metadata; controller mapping returns our system's error code, correlation ID, and appropriate guidance.

### 13.3. Error Bodies Are Also Untrusted Input

Do not assume 4xx/5xx responses always return valid schema JSON. They may be HTML error pages, huge bodies, binary data, or empty. Read error bodies only up to a limit and avoid logging raw payloads. When a vendor code cannot be parsed, still retain HTTP status/route template/dependency identifier as safe metadata.

## 14. Ownership of Timeouts, Retries, Circuit Breakers, and Idempotency

### 14.1. Policy Matrix

| Policy | Primary Configuration Location | Final Decision Owner |
| --- | --- | --- |
| Connect timeout | Transport | Independent of use case |
| Pool acquire/idle | Transport pool | Infrastructure |
| Per-attempt response/read timeout | Transport/client adapter | Infrastructure per operation profile |
| Total logical deadline | Application orchestration | Use case |
| Retry conditions | Resilience/dependency policy | Based on operation semantics |
| Retry-After parsing | Adapter | Policy decides delay |
| Idempotency key | Application/domain | Use case stores and manages |
| Circuit breaker | Shared dependency infrastructure | Operational policy, does not alter domain outcome |
| Bulkhead/rate limit | Dependency-scoped resilience | Infrastructure + business quotas |
| Fallback/cached data | Application + cache policy | Use case/contract |
| Compensation/reconciliation | Application orchestration | Domain workflow |

### 14.2. One Logical Operation May Have Multiple Attempts

~~~mermaid
sequenceDiagram
    participant U as CheckoutUseCase
    participant P as PaymentPort adapter
    participant H as HTTP transport
    participant B as Billing service
    U->>P: authorize(orderId, key)
    P->>H: POST /authorizations attempt 1
    H->>B: HTTP body sent
    Note over B,H: Response lost / network timeout
    H-->>P: IOException / unknown outcome
    P-->>U: UNKNOWN_REMOTE_OUTCOME
    U->>U: Persist PENDING_RECONCILIATION
    U->>P: lookupByIdempotencyKey(key) (separate safe operation)
    P->>B: GET/lookup endpoint
    B-->>P: Existing authorization found
    P-->>U: Authorized payment outcome
~~~

The diagram illustrates a workflow where Billing supports a lookup endpoint. Do not invent a `lookupByIdempotencyKey` method if the vendor does not offer one; if no reconciliation API exists, design manual reconciliation and appropriate policies.

### 14.3. Multi-Layer Retries Cause Storms

If the API gateway retries 3 times, the RestClient interceptor retries 3, and the use case retries 3 more, one logical operation can produce up to 27 attempts (if each layer interprets "3 attempts"). Choose **one owner** for retries, stay consistent with the overall budget, and measure network attempts rather than just method calls.

### 14.4. Avoid Retries Inside Generic Transport

Transport does not know whether a POST already caused a side effect. If a transport/library automatically retries socket errors, verify specifically which methods/bodies/statuses are retried; disable or restrict it when unsafe. For read-only GETs, retries may make sense; for Billing POSTs, an idempotency contract is mandatory.

## 15. Authentication and Security Boundaries: Tokens Are Per Upstream, Not Per Application

One HTTP client application may call:

- Catalog with an OAuth2 service-account token scoped to the Catalog audience.
- Shipping with an API key restricted to Shipping.
- Billing with mTLS plus an idempotency header.
- A legacy partner with a per-session `CookieManager`/`HttpClientContext`.

Do not set a single global default `Authorization` header for all URLs merely because all clients run in the same JVM.

### 15.1. Credential Provider

~~~java
public interface AccessTokenProvider {
    String tokenFor(String authorizedAudience);
}
~~~

The adapter is configured with a fixed audience (e.g., `catalog-api`) or receives an authenticated security context; the provider owns refresh/expiry/single-flight behavior. Application services do not read secrets from YAML or log tokens.

### 15.2. Injecting Headers in Adapters or Safe Filters

~~~java
return catalogRestClient.get()
        .uri("/v1/products/{id}", id.value())
        .headers(headers ->
                headers.setBearerAuth(
                        tokens.tokenFor("catalog-api")))
        .retrieve()
        .body(CatalogProductDto.class);
~~~

This snippet illustrates auth wiring and does not replace the response validation of §11. `AccessTokenProvider` returns a managed token. For multi-tenant delegated access, never cache tokens in static fields or hardcode a token at `RestClient` initialization. Do not allow callers to pass arbitrary audiences or URLs.

### 15.3. Redirects and SSRF

A request carrying `Authorization` or `Cookie` must check redirect hops before following. A 302 to an untrusted host can leak credentials if headers are copied manually. `baseUrl` is not an SSRF boundary if the application accepts absolute URIs. Enforce fixed origins, validate host/scheme/port, apply egress policies, and never forward credentials to a different origin.

### 15.4. TLS Is Not "Flipping a Flag"

TLS clients require valid trust chain/hostname verification, certificate rotation, and mTLS when required by contract. Never disable the trust manager or hostname verification to "fix" staging errors. A cert/key belonging to Billing must not be loaded into Catalog's transport unless security architecture explicitly allows it.

## 16. Spring WebClient: Reactor Netty Transport and Reactive Adapter Are Two Parts

`WebClient` is Spring's non-blocking HTTP API. Like `RestClient`, you must separate the **transport/connector** from the **code that knows endpoints and business DTOs**. Do not treat `WebClient` as merely a `RestClient` with `Mono` added: event loops, cancellation, and pooled buffer ownership behave differently.

### 16.1. Configuring Connection Pools Per Upstream

~~~java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration(proxyBeanMethods = false)
public class ShippingWebClientConfiguration {

    @Bean(destroyMethod = "dispose")
    public ConnectionProvider shippingConnectionPool() {
        return ConnectionProvider.builder("shipping-pool")
                .maxConnections(40)
                .pendingAcquireTimeout(Duration.ofMillis(300))
                .maxIdleTime(Duration.ofSeconds(30))
                .build();
    }

    @Bean("shippingWebClient")
    public WebClient shippingWebClient(
            @Qualifier("shippingConnectionPool")
            ConnectionProvider pool) {

        reactor.netty.http.client.HttpClient transport =
                reactor.netty.http.client.HttpClient.create(pool)
                        .responseTimeout(Duration.ofSeconds(4))
                        .followRedirect(false);

        return WebClient.builder()
                .baseUrl("https://shipping.partner.example")
                .clientConnector(
                        new ReactorClientHttpConnector(transport))
                .build();
    }
}
~~~

These are illustrative values, not production defaults. In a real system, base URL, pool/timeout/TLS/proxy, codec max-in-memory size, and credentials come from validated properties/secret providers. Reactor Netty's `responseTimeout` does not replace Checkout's overall deadline. HTTP/2 multiplexing, connection pools, and rate limiters are distinct limits.

### 16.2. Reactive Adapter Returning Business Models

~~~java
import java.util.Currency;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record ShippingQuoteDto(
        long chargeMinor, String currency, String quoteId) {}

interface ReactiveShippingPort {
    Mono<ShippingQuote> quote(
            ProductId id, int quantity, String addressId);
}

@Component
final class ShippingWebClientAdapter
        implements ReactiveShippingPort {

    private final WebClient client;

    ShippingWebClientAdapter(
            @Qualifier("shippingWebClient") WebClient client) {
        this.client = client;
    }

    @Override
    public Mono<ShippingQuote> quote(
            ProductId id, int quantity, String addressId) {

        if (quantity < 1 || quantity > 100 ||
                addressId == null ||
                !addressId.matches("[A-Za-z0-9_-]{1,64}")) {
            return Mono.error(new IllegalArgumentException(
                    "Invalid quote arguments"));
        }

        return client.get()
                .uri(builder -> builder.path("/v1/quotes")
                        .queryParam("productId", id.value())
                        .queryParam("quantity", quantity)
                        .queryParam("addressId", addressId)
                        .build())
                .retrieve()
                .onStatus(code -> code.value() == 429,
                        response -> response.releaseBody()
                                .thenReturn(new RemoteDependencyException(
                                        "shipping",
                                        DependencyProblem.RATE_LIMITED)))
                .onStatus(code -> code.is5xxServerError(),
                        response -> response.releaseBody()
                                .thenReturn(new RemoteDependencyException(
                                        "shipping",
                                        DependencyProblem.TEMPORARY_UNAVAILABLE)))
                .bodyToMono(ShippingQuoteDto.class)
                .switchIfEmpty(Mono.error(
                        new RemoteDependencyException(
                                "shipping",
                                DependencyProblem.INVALID_RESPONSE)))
                .map(dto -> {
                    if (dto.currency() == null ||
                            dto.chargeMinor() < 0 ||
                            dto.quoteId() == null ||
                            dto.quoteId().isBlank()) {
                        throw new RemoteDependencyException(
                                "shipping",
                                DependencyProblem.INVALID_RESPONSE);
                    }

                    try {
                        return new ShippingQuote(
                                new Money(
                                    dto.chargeMinor(),
                                    Currency.getInstance(dto.currency())),
                                dto.quoteId());
                    } catch (IllegalArgumentException invalidCurrency) {
                        throw new RemoteDependencyException(
                                "shipping",
                                DependencyProblem.INVALID_RESPONSE);
                    }
                });
    }
}
~~~

This is an illustrative client adapter where 401/403/404 currently rely on default `retrieve()` status behavior; production must map these statuses into a unified taxonomy. Bound response bytes and codec memory, validate `Content-Type`/headers if required by contract, and test timeout/cancel faults on the actual connector.

### 16.3. Reactive Orchestration and Combining Independent Calls

~~~java
Mono<CheckoutPreview> preview(
        ReactiveCatalogPort catalog,
        ReactiveShippingPort shipping,
        CheckoutCommand input) {

    return Mono.zip(
            catalog.getProduct(input.productId()),
            shipping.quote(
                    input.productId(),
                    input.quantity(),
                    input.addressId()))
            .map(pair -> toPreview(
                    pair.getT1(), pair.getT2()));
}
~~~

`ReactiveCatalogPort` and `toPreview` are application interfaces/helpers. `Mono.zip` suits two **independent** read calls. Do not parallelize the Billing POST step if the application must persist order/idempotency state first. Never call `block()` or a blocking `RestClient` on a Reactor Netty event-loop thread.

### 16.4. Cancellation Does Not Roll Back Remote Side Effects

When a caller cancels a `Mono`, upstream publishers may be cancelled and HTTP response resources released, but if the POST has already reached the server, cancellation **does not undo** the transaction. Idempotency/reconciliation remains the use case's responsibility.

## 17. Plain JDK HttpClient: Same Port, No Spring Required

Plain Java still applies dependency injection via constructors and the same `CatalogPort`:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Currency;

public final class JdkCatalogAdapter implements CatalogPort {
    private static final int MAX_BYTES = 64 * 1024;

    private final HttpClient http;
    private final ObjectMapper json;
    private final String trustedBase;

    public JdkCatalogAdapter(
            HttpClient http,
            ObjectMapper json,
            String trustedBase) {
        this.http = http;
        this.json = json;
        this.trustedBase = trustedBase;
    }

    @Override
    public Product getProduct(ProductId id) {
        // ProductId already restricts allowed characters.
        URI target = URI.create(
                trustedBase + "/v1/products/" + id.value());

        HttpRequest request = HttpRequest.newBuilder(target)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

        try {
            HttpResponse<InputStream> response = http.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            try (InputStream in = response.body()) {
                if (response.statusCode() == 404) {
                    throw new RemoteDependencyException(
                            "catalog", DependencyProblem.NOT_FOUND);
                }
                if (response.statusCode() != 200) {
                    throw new RemoteDependencyException(
                            "catalog",
                            DependencyProblem.TEMPORARY_UNAVAILABLE);
                }

                byte[] raw = in.readNBytes(MAX_BYTES + 1);
                if (raw.length > MAX_BYTES) {
                    throw new RemoteDependencyException(
                            "catalog",
                            DependencyProblem.INVALID_RESPONSE);
                }

                CatalogProductDto dto = json.readValue(
                        raw, CatalogProductDto.class);
                if (dto == null || dto.currencyCode() == null ||
                        !id.value().equals(dto.sku()) ||
                        dto.priceMinor() < 0) {
                    throw new RemoteDependencyException(
                            "catalog",
                            DependencyProblem.INVALID_RESPONSE);
                }

                try {
                    return new Product(
                            id, new Money(dto.priceMinor(),
                                    Currency.getInstance(
                                            dto.currencyCode())));
                } catch (IllegalArgumentException badCurrency) {
                    throw new RemoteDependencyException(
                            "catalog",
                            DependencyProblem.INVALID_RESPONSE);
                }
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new RemoteDependencyException(
                    "catalog", DependencyProblem.NETWORK_FAILURE);
        } catch (java.io.IOException io) {
            throw new RemoteDependencyException(
                    "catalog", DependencyProblem.NETWORK_FAILURE);
        }
    }
}
~~~

In the composition root, validate `trustedBase` **before creating the adapter**: HTTPS, fixed host/port, no arbitrary user-supplied URLs, clear slash/path rules. String concatenation in the example is safe only because `ProductId` has a very narrow charset and the origin is validated. Use a proper URI builder when IDs/path segments allow broader charsets.

### 17.1. What Changes When Using JDK Instead of Spring

- Manually build `HttpRequest`, choose `BodyHandler`, check HTTP status, parse JSON, and map errors.
- No Spring message converters/filters; however, `CatalogPort` and `CheckoutUseCase` remain unchanged.
- Reuse the same `HttpClient` to reuse connections; Java 21 provides `close/shutdown`, while Java 17 lacks equivalent lifecycle APIs.
- Close the `InputStream` on every branch. Never swallow `InterruptedException` without restoring the interrupt flag.
- Add header/content-type/response-length checks, reason-specific error mapping, and diagnostics per production contract.

## 18. Connection Pooling, Cookies, and Lifecycles with Clear Owners

### 18.1. Per-Request Client Is an Anti-Pattern

~~~java
// Wrong for regular traffic:
HttpClient client = HttpClient.newHttpClient();
HttpResponse<?> response = client.send(request, handler);
~~~

Creating clients repeatedly reduces socket/TLS session reuse and can increase DNS/TCP/TLS overhead. Build the client in configuration/composition root and inject it into the adapter.

### 18.2. Sharing Transport Does Not Mean Sharing Sessions

| Resource | Shareable? | Condition |
| --- | --- | --- |
| TCP/TLS connections | Yes | Same route/security transport boundary |
| JDK HttpClient | Yes | Same immutable config and trust boundary |
| CookieStore/CookieJar | Never share blindly across users | Per principal/session policy |
| Bearer token | Only same audience/scope/principal | Owned by credential provider |
| HTTP response cache | Only when private data is isolated | Auth/tenant/Vary/key policy |
| Bulkhead | Per dependency/quota | Do not let batch jobs starve interactive traffic |
| Retry budget | Per logical operation | Never reset endlessly across layers |
| TLS client certificate | Per upstream trust requirement | Do not reuse Billing cert for Catalog |

### 18.3. Body Ownership

- JDK `BodyHandlers.ofInputStream()`: caller owns `InputStream` and must read/close it.
- Spring `RestClient.exchange()`: process response inside the callback; `retrieve()` status handlers do not apply.
- Spring `WebClient.exchangeToMono()`: response body must be consumed/released according to publisher lifecycle.
- Apache HttpClient 5: response handler or response close per API version.
- File downloads: temp files and output streams/channels have a dedicated owner, cleaned up on error/cancel.

Never return a raw `InputStream` from a finished `RestClient` exchange callback for an outer caller to keep reading. Closing a body early can prevent connection reuse, yet you must never leak resources just to increase pool hit rate.

### 18.4. Graceful Shutdown

Stop accepting new work, allow in-flight operations to finish within a grace period, cancel remaining calls per policy, persist pending reconciliations, and then close HTTP clients/connection providers/executors **once by their owner**. Never close transport per request. Never let background retries or stream writers continue after the credential context has been revoked.

## 19. Observability: Business Operations Differ from HTTP Attempts

One logical Checkout may involve:

~~~text
Checkout operation
  ├─ CatalogPort.getProduct
  │   ├─ HTTP attempt 1: 503
  │   └─ HTTP attempt 2: 200
  ├─ ShippingPort.quote
  │   └─ HTTP attempt 1: 200
  └─ PaymentPort.authorize
      └─ HTTP attempt 1: network timeout
          └─ state PENDING_RECONCILIATION
~~~

One inbound checkout is not 4 checkouts just because there were 4 network attempts. Instrumentation should distinguish logical operations, dependency calls, and physical attempts.

~~~json
{
  "event": "outbound_dependency_attempt",
  "operation": "checkout",
  "dependency": "billing",
  "routeTemplate": "/v1/authorizations",
  "httpMethod": "POST",
  "attempt": 1,
  "networkOutcome": "READ_TIMEOUT",
  "businessOutcome": "PENDING_RECONCILIATION",
  "durationMillis": 2413,
  "correlationId": "safe-example-id"
}
~~~

### 19.1. Recommended Metrics

| Metric | Meaning |
| --- | --- |
| `outbound_http_attempts_total` | Physical calls by dependency/status |
| `outbound_http_latency_seconds` | p50/p95/p99 of a single attempt |
| `dependency_operations_total` | Logical port calls/outcomes |
| `dependency_retries_total` | Additional attempts |
| `dependency_circuit_state` | Closed/Open/Half-open |
| `dependency_bulkhead_active` | Number of active permits |
| `dependency_bulkhead_rejections_total` | Rejected calls |
| `dependency_pool_pending_acquires` | Connection wait queue |
| `dependency_rate_limit_rejections_total` | Quota/bulkhead pressure |
| `checkout_business_outcomes_total` | AUTHORIZED/DECLINED/PENDING |
| `reconciliation_pending_count` | Unreconciled unknown remote outcomes |

Do not use raw URIs containing PII, customer IDs, tenant IDs, access tokens, Cookies, or request bodies as metric labels. Layers can use OpenTelemetry/Micrometer instrumentation, but logs/traces must redact secrets.

### 19.2. Interceptors Are Not Use Cases

A filter can add correlation headers, measure latency, and sanitize logs. It should not quietly retry a Payment POST or turn HTTP 409 into "paid" without idempotency/business context.

## 20. Unit Testing Orchestration with Fake Ports

Because the application depends on `CatalogPort`/`ShippingPort`/`PaymentPort`, `CheckoutUseCase` can be tested without an HTTP server.

~~~java
final class FakeCatalog implements CatalogPort {
    int calls;

    @Override
    public Product getProduct(ProductId id) {
        calls++;
        return new Product(
                id,
                new Money(
                        125_000,
                        java.util.Currency.getInstance("VND")));
    }
}

final class FakeShipping implements ShippingPort {
    @Override
    public ShippingQuote quote(
            ProductId id, int qty, String addressId) {
        return new ShippingQuote(
                new Money(
                        20_000,
                        java.util.Currency.getInstance("VND")),
                "quote-fake");
    }
}

final class FakePayment implements PaymentPort {
    String lastKey;
    Money lastAmount;

    @Override
    public PaymentOutcome authorize(
            String orderId, Money amount, String key) {
        lastKey = key;
        lastAmount = amount;
        return new PaymentOutcome(
                "payment-fake", "AUTHORIZED");
    }
}
~~~

With a fake `CheckoutRepository`, business tests should assert:

1. Quantity 2, unit price 125,000 VND, and shipping 20,000 VND produce total amount 270,000 VND.
2. When Catalog lacks the Product, Shipping/Billing are not called.
3. Shipping is required, so Billing is not called if the quote cannot be verified.
4. A Billing `UNKNOWN` outcome produces `PENDING_RECONCILIATION` state.
5. The same `clientOperationKey` does not create a new order or a new payment key.
6. Currency mismatch forbids authorization.
7. Two concurrent requests with the same idempotency key do not produce double authorization under the repository contract.

### 20.1. Mock Only at the Right Boundary

`CheckoutUseCaseTest` does not need to verify `HttpHeaders.setBearerAuth`, SSL config, or HTTP 429. Those belong in adapter/transport tests. Conversely, adapter-only tests do not need to simulate the entire payment saga.

### 20.2. Fake Repositories Do Not Prove Production Transactions

In-memory fakes help test rules, but proving idempotent concurrent writes/unique constraints and crash recovery requires integration tests against a real DB/transaction manager. Do not treat a fake as proof of "exactly once."

## 21. HTTP Adapter Contract Tests: Use a Local Server Instead of Mocking the Whole Use Case

Adapters must prove they speak the HTTP protocol properly: method/path, URI variable encoding, `Accept`/`Content-Type`, statuses, error bodies, response schemas, auth scopes, and body cleanup.

### 21.1. MockWebServer Test Example

With a test library such as OkHttp `MockWebServer`, you can test the `RestClient` adapter without calling the real vendor:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

@Test
void catalogAdapterMaps200ToDomainProduct() throws Exception {
    MockWebServer server = new MockWebServer();
    server.start();
    try {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody(
                    "{\"sku\":\"SKU-17\","
                    + "\"price_minor\":125000,"
                    + "\"currency_code\":\"VND\"}"));

        RestClient http = RestClient.builder()
                .baseUrl(server.url("/").toString())
                .build();

        CatalogPort adapter = new CatalogHttpAdapter(
                http, new ObjectMapper());

        Product result = adapter.getProduct(
                new ProductId("SKU-17"));

        assertEquals("SKU-17", result.id().value());
        assertEquals(125_000, result.unitPrice().minorUnits());

        RecordedRequest received = server.takeRequest();
        assertEquals("GET", received.getMethod());
        assertEquals(
                "/v1/products/SKU-17", received.getPath());
        assertEquals(
                "application/json", received.getHeader("Accept"));
    } finally {
        server.shutdown();
    }
}
~~~

The example uses the classic `MockWebServer` API; with MockWebServer 5/Kotlin or other versions, check package/method signatures for your dependency version. This test verifies **adapter behavior over HTTP** without running production Catalog.

### 21.2. Mandatory Test Cases for the Catalog Adapter

| Response from Test Server | Must Assert |
| --- | --- |
| 200 + valid JSON | Accurate Product/Money mapping |
| 200 + SKU mismatch with request | `INVALID_RESPONSE` |
| 200 + negative price | Reject |
| 200 + invalid currency | `INVALID_RESPONSE` |
| 200 + Content-Type HTML | Reject |
| 200 + JSON exceeding max bytes | Reject before OOM |
| 200 + JSON missing required field | Reject instead of faking a default |
| 204 No Content | Do not construct an empty Product |
| 404 | `NOT_FOUND` clearly mapped |
| 401/403 | Auth failure, do not log out other users |
| 429 + Retry-After | `RATE_LIMITED` and safe metadata if needed |
| 500/503 | `TEMPORARY_UNAVAILABLE` |
| Malformed JSON | Contract/parse error, do not treat as `NOT_FOUND` |
| TCP reset mid-body | Do not return a truncated Product |
| Timeout | `NETWORK_FAILURE` with appropriate cause/trace |
| 302 to unknown origin | Do not forward bearer token or call unknown host |

### 21.3. Is MockRestServiceServer Enough?

Spring's `MockRestServiceServer` works well for unit/integration tests at the `RestClient` layer, but behaviors like TLS, DNS, redirects, pooling, JDK request factory, and socket resets may **bypass real transport**. Use a local HTTP server with the actual production request factory for critical network and security cases.

### 21.4. Contract Tests Also Check API Versions

If a vendor changes a response from `price_minor` to `price_cents`, a 200 test with the new JSON must catch the mapping break (or validate migration). Do not let `ObjectMapper` default a missing primitive field to `0` and miscalculate money.

## 22. Testing Transport Configuration with Controlled Real Network Faults

Transport tests do not need the full Checkout use case. They need to verify properties of the HTTP stack built by configuration:

1. **Fixed HTTPS origin:** absolute endpoints outside the allowlist are never called.
2. **Hostname verification and trust:** invalid certificates are rejected; never disable TLS to pass tests.
3. **mTLS:** upstreams requiring client certificates verify a valid test cert.
4. **Redirects:** a 302 to another host does not leak `Authorization`/`Cookie`.
5. **Connect timeout:** an unestablishable connection terminates within budget.
6. **Read-idle/response timeout:** a peer failing to send data/headers on time produces an error.
7. **Pool exhaustion:** waiting for a lease is bounded and does not queue indefinitely.
8. **Keep-alive reuse:** multiple requests share the client without leaking connections/streams.
9. **Shutdown:** in-flight/cancel semantics match the version; no new transport opened after shutdown.
10. **HTTP/2 fallback/ALPN:** if H2 is requested, verify actual behavior when upstream only supports H1.
11. **Proxy routing:** requests go through the right proxy when configured; credentials are not misforwarded.
12. **Response body cleanup:** 404/429 statuses and byte-limit failures do not leave the pool stuck.

### 22.1. What Pure Mocks Cannot Prove

A Mockito mock `RestClient` does not prove TLS config or pooling; nor does it prove Reactor cancellation released `DataBuffer`. Separate test types:

| Test | Scope | Tooling |
| --- | --- | --- |
| Domain unit | Business rules | Fake ports |
| HTTP adapter contract | Methods/headers/status/DTOs | Local test server |
| Transport integration | TLS, pool, redirects, timeouts | Real HTTP stack + controlled server |
| End-to-end staging | Deployment contracts and auth | Test environment/contract provider |
| Chaos/fault testing | Resets/delays/429/503/rate bursts | Budgeted fault injection |

Never inject intentional faults directly against production credentials or partner upstreams without a testing agreement.

### 22.2. Test with the Actual Configured Transport

If adapter tests use a default `RestClient.builder().build()` while production uses an Apache HC5 pool with proxy/mTLS, redirect/timeout results may not represent production. Import the matching factory/connector configuration or create a test profile that swaps only origins/trust fixtures without unintentionally changing the HTTP stack.

## 23. Separating Retry Policy from HTTP Calls Without Separating Semantics

A useful strategy is for the adapter to return typed failures and for the resilience policy to decide attempts based on dependency/operation:

~~~java
enum OperationKind {
    SAFE_READ,
    IDEMPOTENT_WRITE,
    NON_IDEMPOTENT_WRITE
}

record CallPolicy(
        OperationKind kind,
        int maxAttempts,
        java.time.Duration overallDeadline) {}
~~~

This policy alone is insufficient for production: you also need `Retry-After`, backoff, jitter, response/body replayability, auth refresh, rate limits, and idempotency keys. However, it avoids semantically blind `retryEveryHttpCall=true` designs.

### 23.1. Applying Policies in the Right Place

| Failure | SAFE_READ | IDEMPOTENT_WRITE with key | NON_IDEMPOTENT_WRITE |
| --- | --- | --- | --- |
| Connect failure before send | Retryable | Retryable if contract allows | Evaluate transport stage |
| HTTP 429 | Retry per Retry-After/budget | Per contract | Do not retry by default |
| HTTP 503 | Bounded retry may be valid | Per idempotency contract | Do not retry blindly |
| Timeout after sending body | Reads may retry | Safe only with key/reconciliation | Unknown outcome |
| HTTP 400/422 | Do not retry | Do not retry | Do not retry |
| HTTP 401/403 | Bounded re-auth if appropriate | Do not auto-replay mutation | Do not retry blindly |
| Local deadline exceeded | Stop | Stop, reconcile if needed | Stop, outcome per contract |

Never assume a connect failure always proves "the server has not processed it" if the HTTP library reports a generic `IOException` without a clear stage. When the remote outcome of a mutation cannot be determined, **keeping the state as unknown** is the prudent choice.

### 23.2. Multi-Layer Retry Storms

A gateway retrying 3 attempts, a client interceptor retrying 3 attempts, and a use case retrying 3 attempts can produce 27 physical HTTP attempts. Choose one retry owner, budget from the overall deadline, cap concurrent retries, and measure actual attempts.

### 23.3. Circuit Breakers Do Not Replace Business Fallbacks

A circuit breaker stops calling an unhealthy dependency; it does not decide whether to complete Checkout with shipping fee 0. The adapter may map `CallNotPermittedException` to dependency unavailable, and the use case decides fail/partial per contract.

## 24. Cross-Cutting Concerns: Share Policies Safely Without Leaking Dependencies

Configuration/logic libraries can be reused across adapters:

- URI builder conventions, header whitelists, and trust policies.
- Typed `RemoteDependencyException` or outcome taxonomy.
- Sanitized logging/tracing/Micrometer instrumentation.
- Shared bounded response readers.
- Retry/bulkhead/rate-limit executors with per-operation policy profiles.
- Credential provider interfaces and token rotation.
- Timeout/deadline context propagation.
- Reusable test fixtures, contract validators, and fake upstreams.

However, each upstream still has its own:

- Credential audience and auth scheme.
- Endpoints/paths/DTOs/error codes.
- Pool/quota/latency/response-size profile.
- Retry-safe operations and idempotency guarantees.
- Customer/tenant data visibility rules.

### 24.1. Do Not Build an Over-Abstracted "Universal Remote API Gateway"

A `HttpIntegrationFactory<T,E>` class with dozens of generic parameters, retry flags, and callbacks can be harder to review than three clear adapters. Reuse **mechanisms** (e.g., executors, metrics, HTTP error parsers), while keeping **policies and contracts** explicit per dependency.

### 24.2. Filter/Interceptor Order Affects Behavior

Example:

~~~text
Application use case
   ↓
Logical retry policy
   ↓
Bulkhead/rate limiter
   ↓
Credential insertion / trace propagation
   ↓
HTTP serialization + transport
   ↓
Response parsing / error mapping
   ↑
Domain outcome
~~~

This is a conceptual flow, not a requirement that every interceptor be installed in that exact order. If a retry wrapper wraps the bulkhead, each attempt acquires a permit; if the bulkhead wraps the whole operation, the permit is held across backoff. Both have trade-offs; decide based on quotas, queuing, and SLOs. **Do not install two retrying wrappers** just because two libraries both support retries.

### 24.3. Response Sizes and Streaming

A small-JSON reader helper with `MAX_BYTES` is unsuitable for a 2 GiB file download. Transport/adapter layers should provide dedicated streaming APIs, temp files, and checksum/atomic publishing, while the application use case orchestrates the workflow and access control. Do not return huge `byte[]` arrays just so the domain "never sees HTTP."

## 25. N+1 and Fan-Out: Orchestration Chooses Batching, Adapter Executes HTTP

A page of 100 orders can cause:

~~~text
1 GET /orders
+100 GET /shipments/{id}
=101 outbound HTTP calls
~~~

Even with clean per-ID adapters, an orchestration loop causes N+1. Design batch-capable ports:

~~~java
public interface ShippingStatusReader {
    Map<String, ShippingStatus> getStatuses(
            List<String> orderIds);
}
~~~

Use case:

1. Fetch a bounded page.
2. Deduplicate IDs within the same tenant/scope.
3. Call `getStatuses` in contract-sized lists/chunks.
4. Validate missing/duplicate/unrequested IDs.
5. Merge by ID back into the original page order.
6. Return partial/error per business policy.

The adapter translates the batch port into `POST /shipments:batchGet` or a valid GET query, while the application decides whether Shipping statuses or partial fallback are required.

### 25.1. Connection Pooling Does Not Fix N+1

HTTP/2 multiplexing and keep-alive make many calls more efficient, but the total request count is still N. Batching, caching, request coalescing, DataLoader, and materialized read models actually reduce fan-out. Also measure upstream DB query counts: a batch HTTP endpoint might still run N internal SQL queries.

### 25.2. Do Not Collapse All Pages into One Giant Batch

A page/window is a bounded unit of work. Cap `pageSize`, `maxPages`, `maxItems`, `batchItems`, `requestBytes`, `responseBytes`, concurrency, and overall deadline; stop per the `nextCursor` contract. For large exports, stream output instead of calling `collectList()` on every page.

## 26. Multi-Environment, Multi-Tenant Configuration, and Credential Rotation

A common mistake is configuration that works for one tenant and then accidentally shares state as the system scales.

### 26.1. Clearly Separate Three Dimensions

| Dimension | Example | Requirement |
| --- | --- | --- |
| Environment | local/staging/prod | Separate base URLs/certs/keys |
| Upstream | Catalog/Shipping/Billing | Separate pools, auth audiences, quotas |
| Principal/tenant | Tenant A/Tenant B | Separate token/cookie/cache scopes and authorization |

A `RestClient` can be reused if requests carry tokens minted **per authorized principal** and retain no improper session state. If a connector uses tenant-specific client certificates or per-session cookie jars, you may need separate transports or a registry with quotas/eviction and lifecycle management.

### 26.2. Config Rotation Is Not Mutating Live Objects Arbitrarily

Changing base URL/cert/timeout at runtime must define:

- Whether transport/SSL context/pools are rebuilt.
- Whether old in-flight calls complete or are cancelled.
- When old tokens and certificates are revoked/expired.
- Whether config versions can be rolled back and audited.
- Whether rotation increases client instances and leaks threads/sockets.

For static configurations, immutable validated properties and rolling restarts are usually easier to control. For dynamic rotation, require lifecycle ownership and atomic switching rather than mutating a shared `RestClient` while concurrent requests are running.

### 26.3. Token/Audience Must Not Depend on User-Entered URLs

If a client uses a credential selector `tokenFor(audience)`, the audience must come from trusted adapter configuration; never let callers supply arbitrary hosts/audiences to receive another service's token. Auth context must propagate properly rather than relying on mutable global `ThreadLocal` values inside reactive pipelines.

### 26.4. Secret Hygiene During Debugging

Never log the raw Spring `Environment`, HTTP headers, truststore passwords, API keys, or bearer tokens. Actuator/config endpoints, tracing baggage, and exception messages also require redaction review. Prefer dependency/operation metric labels instead of customer/token values.

## 27. Refactoring Roadmap from a Monolithic HTTP Service

When an application is already in production, you do not have to rewrite every client and use case at once. Proceed incrementally on the principle of **preserve behavior, change structure, verify step by step**.

| Stage | Work | Completion Evidence |
| --- | --- | --- |
| 1. Survey | Map current calls/owners, trace dependency graph | Known URLs, auth, retries, timeouts, and actual attempts |
| 2. Baseline tests | Freeze 200/4xx/5xx/timeout cases | Contract & outcome tests pass |
| 3. Extract configuration | Configure fixed base URL/SSL/pool/timeouts | No per-request HTTP client creation |
| 4. Extract adapters | Move URI/DTO/status mapping to dedicated classes | Use cases import no HTTP classes |
| 5. Define ports | Domain APIs based on application capabilities | Fake port tests run without network |
| 6. Move policy to rightful owner | Retry, deadline, idempotency, fallback | No double retries or duplicate side effects |
| 7. Add observability | Logical operation vs physical attempts | Per-dependency metrics/tracing exist |
| 8. Real network tests | Redirects/TLS/pool/connection resets/oversized bodies | Integration fault matrix passes |
| 9. Canary/feature flag | Compare old/new adapters | No p95/p99, error, or security regressions |
| 10. Remove legacy code | Delete per-request clients and raw mappings | Clear ownership, no duplicated helpers |

### 27.1. Strangler Migration Per Upstream

Start with Catalog, which is read-only and easy to measure and retry; defer Billing mutations until full idempotency/reconciliation contracts are in place. Do not migrate Billing by swapping the client and enabling retries on all 5xx just because Catalog worked well.

### 27.2. Swapping Implementations Without Changing Use Cases

~~~java
CatalogPort catalog =
        featureFlag.useNewCatalogAdapter()
                ? new JdkCatalogAdapter(transport, mapper, base)
                : legacyCatalogAdapter;
~~~

This is an illustrative wiring sketch. In Spring, use clean conditional bean/adapter composition and preserve each instance's lifecycle. Do not instantiate per request via a feature flag, do not initialize unbounded duplicate pools, and remember two adapters may differ on redirects/cookies/timeouts.

### 27.3. Side-by-Side Comparison Must Avoid Duplicate Writes

For Catalog GETs, bounded shadow-reads can compare response schemas/latency (without leaking credentials). For Billing POSTs, **never shadow-send the same operation to both old and new adapters** as it may cause duplicate side effects; use mock/test environments or read-only verification endpoints.

### 27.4. Do Not Pass HTTP Errors Straight Through as Public API Statuses

If the old service accidentally returned Billing's HTTP 404 to callers, migration is an opportunity to fix the semantic boundary, though changing a public contract can be a breaking change. Version APIs/test consumers and roll out intentionally.

## 28. Cross-Layer Testing Matrix

| Scenario | Primary Test Layer | Result to Prove |
| --- | --- | --- |
| Valid product price | Adapter contract | DTO → valid `Money` |
| Product 404 | Adapter + orchestration | `NOT_FOUND`, Billing not called |
| Catalog 429/503 | Adapter/resilience | Typed error, bounded retry per policy |
| Billing timeout after body | Use case + adapter | `UNKNOWN/PENDING`, no duplicate authorize |
| Billing 409 idempotency | Billing adapter/contract | Properly reconciles existing payment |
| Invalid currency | Adapter/domain | Rejects, never uses wrong amount |
| Optional vs required shipping | Use case | Partial/fail per contract |
| Expired token | Credential provider + adapter | Bounded refresh, no cross-tenant leak |
| Redirect to another origin | Transport integration | Credentials not sent to unknown host |
| mTLS cert mismatch | Transport integration | Fails TLS validation |
| Pool exhausted | Transport integration | Bounded acquire wait, no leaked connections |
| Oversized response body | Adapter integration | Rejects, bounded memory |
| Malformed JSON | Adapter | `INVALID_RESPONSE`, not faked `NOT_FOUND` |
| Duplicate HTTP retry layers | Resilience integration | Attempts do not exceed operation budget |
| Many inbound requests | Load test | Global bulkhead, bounded queues |
| N+1 list aggregation | Use case/integration | Batches requests by ID/chunk |
| Users A/B on same service | Security integration | Ports/cache/cookies properly scoped |
| Controller response | API contract | Does not leak upstream status/body/secrets |
| Shutdown during streaming | Lifecycle | Releases body/files/connections/workers |
| Config changes | Startup/rotation test | Fail-fast validation, owner lifecycle |

### 28.1. Assertions Should Not Check Only HTTP 200

An upstream 200 may carry an invalid JSON schema, mismatched ID, or a business failure inside the body. Tests must assert exact domain results, tenant identity, status mapping, attempt counts, and resource cleanup.

### 28.2. Load/Fault Tests Also Check Side-Effect Ordering

Simulate slow Catalog, Shipping timeout, and Billing returning 409; verify the operation does not call Billing before the amount is verified, does not commit domain success before remote confirmation, and does not mint a new token/idempotency key on every retry.

### 28.3. Testing the "No-HTTP" Boundary

A `CheckoutUseCase` unit test using fake ports must run even with no network/proxy/TLS. If you have to initialize a real `WebClient` just to test pricing math, infrastructure is leaking into the application layer.

### 28.4. Resource Cleanup

When an adapter receives 404/429 or a decoder rejects a body, after thousands of requests the client must still be able to send new requests through the pool. With WebClient/Netty, enable direct-memory leak detection in tests; with JDK `InputStream`, verify try-with-resources; with file streaming, verify temp cleanup on cancellation.

## 29. Design Exercise: Order–Catalog–Shipping–Billing System

Suppose an application provides two use cases:

**(A) Order preview:** retrieves Product, price, Shipping Quote, and delivery terms notice.

**(B) Payment confirmation:** creates or finds an order by idempotency key, calls Billing, and records the outcome; Billing timeout may leave an unknown state.

Upstream characteristics:

- Catalog: read-only GET, uses Bearer token with Catalog audience.
- Shipping: GET quote; API returns 429 and enforces 20 requests/second.
- Billing: mTLS + POST authorize with `Idempotency-Key`; supports lookup by key.
- A paginated reporting service could call Catalog repeatedly if unbatched.
- System serves multiple tenants; each tenant has separate permissions and token scopes.

### 29.1. Architecture Tasks

1. Draw a three-layer diagram: transport, HTTP adapters, orchestration.
2. Define `CatalogPort`, `ShippingPort`, and `PaymentPort` using domain types.
3. Create configuration properties for Catalog, Shipping, and Billing with validated HTTPS origins and timeouts/quotas.
4. Configure separate pools/connectors when TLS/mTLS or latency profiles differ.
5. Build HTTP adapters using URI variable encoding, bounded response parsing, and error mapping.
6. Separate vendor DTOs from domain `Money`/`Product`/`ShippingQuote`/`PaymentOutcome`.
7. Inject ports into `CheckoutUseCase` via constructor without importing `RestClient`/`WebClient`.
8. On Billing timeout, use unknown outcome and reconciliation by key.
9. Set an overall deadline for preview, and a separate deadline and state machine for the payment flow.
10. Determine which operations are retryable: Catalog GET, Shipping GET, Billing POST only per key/contract.
11. Use audience-scoped token providers; never pass Catalog tokens to Billing.
12. Enforce redirects/SSRF checks and never accept arbitrary URLs from user requests.
13. Add global bulkhead/rate limiter for Shipping.
14. Avoid N+1 in list views via batch lookup or tenant-scoped caching.
15. Write unit tests for use cases using fake ports.
16. Write adapter contract tests with a local HTTP test server.
17. Test TLS/pool/connection resets on real transport.
18. Log logical operation ID, attempt number, duration, and domain outcome without exposing secrets.
19. Design graceful shutdown and a pending reconciliation runbook.
20. Choose a rollout/rollback strategy for migrating off legacy code.

### 29.2. Acceptance Criteria

- `CheckoutUseCase` does not import `HttpClient`, `RestClient`, `WebClient`, or `HttpStatus`.
- URLs, headers, and JSON mapping live only in adapters/config.
- Connection pools are not recreated on each request.
- A Catalog 404 never triggers a Billing call.
- A Billing timeout never causes double payment.
- User A never uses User B's token/cookie/cache.
- Logs and traces distinguish logical operations from network attempts.
- Mocked unit tests and local HTTP contract tests verify each boundary.
- Batch/list flows bound fan-out, enforce deadlines, and do not mix tenants.
- Switching from the JDK HTTP stack to Spring (or vice versa) requires no domain model changes.

## 30. Common Anti-Patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Use case calls `new HttpClient` | No pool reuse, hard to test | Inject transport at composition root |
| Business method concatenates URLs | Path injection/SSRF and coupling | Adapter uses URI variables |
| API returns vendor `ResponseEntity` | Public contract coupled | Domain result + controller mapper |
| All 4xx treated as NotFound | Loss of auth/rate/error semantics | Typed per-status mapping |
| 200 always treated as business success | Body may carry business failure | Validate response DTO/outcome |
| Catch Exception and return null | Hides remote outcome/bugs | Typed failures |
| Global Bearer token for all upstreams | Credential leak/wrong audience | Per-upstream token provider |
| Shared session cookie jar across tenants | Cross-tenant security breach | Partition state per principal |
| Configure TLS with trust-all | MITM/cert bypass | Proper trust material + verification |
| Treat Base URL as SSRF boundary | Absolute URI can bypass | Fixed routes + egress controls |
| Auto-retry Billing POST | Duplicate payment | Idempotency/reconciliation |
| Two layers both retrying | Retry storm | One owner and overall budget |
| No global bulkhead | Inbound burst floods vendor | Dependency-scoped quota |
| Set timeout=5s at every layer | Total operation still exceeds deadline | Remaining-time budgeting |
| Interceptor chooses business fallback | Silent wrong outcome | Use case owns partial/fallback |
| Vendor DTO passes directly to domain | Schema drift spreads across codebase | Adapter mapping/validation |
| Port has `call(url, body)` method | Coupling remains | Typed capability interfaces |
| WebClient blocks on event loop | Saturation and latency | Reactive chain/bounded scheduler |
| Return InputStream outside exchange callback | Stream used after close | Clear resource ownership |
| Test use cases only with HTTP mocks | Slow/brittle tests | Fake ports |
| Mock only RestClient, skip network tests | Misses TLS/redirect/pool bugs | Local integration server |
| Treat pooling as fixing N+1 | Requests remain excessive | Batch/expand/read model |
| Unversioned schemas/error taxonomy | Silent failures | Contract tests and telemetry |
| Do not close client on shutdown | Resource leaks | Lifecycle ownership |

## 31. Production Checklist for the Integration Layer

1. Are transport → adapter → application orchestration diagrams and dependency directions clear?
2. Do ports reflect use-case capabilities without leaking HTTP library types?
3. Are URLs/trust/credentials/timeouts/limits configured per upstream?
4. Is configuration validated fail-fast with no plaintext secrets in source?
5. Does transport have an owner, get reused, and close properly per lifecycle?
6. Do adapters enforce URI encoding, header allowlists, and redirect/SSRF policies?
7. Do adapters perform bounded response parsing and validate content/schema/ID/currency?
8. Are HTTP 401/403/404/409/422/429/503 mapped according to contract?
9. Are error bodies/headers read and logged safely within limits?
10. Does the credential provider handle token rotation and audience/scope isolation?
11. Are TLS/hostname verification and mTLS secrets managed securely?
12. Are body streams/pooled buffers/temp files released on error/cancel?
13. Are per-attempt timeouts and total logical operation deadlines distinguished?
14. Are retries applied only to operations with safe semantics/proper idempotency contracts?
15. Is there exactly one retry owner, with physical attempts recorded?
16. Are circuit breakers/bulkheads/rate limiters configured per dependency/quota?
17. Are Billing/payment timeouts classified as unknown and reconciled?
18. Do local DB transactions and remote side effects have a clear state machine/saga?
19. Is N+1/fan-out during page aggregation controlled via batching/deduplication?
20. Is there cache/cookie/credential isolation across tenants and environments?
21. Does observability track logical operations, adapter attempts, and transport/pool metrics?
22. Do tracing/logging redact `Authorization`/Cookies/keys/PII?
23. Do orchestration unit tests run using fake ports without an HTTP server?
24. Do adapter contract tests check method/path/status/schema/missing fields?
25. Do transport integration tests cover TLS, redirects, socket resets, timeouts/pool/close?
26. Are there workload/chaos tests for saturation, retries, cancellation, and shutdown?
27. Are there runbooks for auth refresh, vendor 429/503, cert rotation, and unknown payments?
28. Is there a canary/rollback plan when changing adapters/transport in production?
29. Are API/error mappings versioned and retry/idempotency policies documented?
30. Can operators clearly distinguish transport, protocol, and business-policy errors?

## 32. Official References

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, builders, request factories, `exchange()`, and status handling.
- [Spring Framework 6.1 — RestClient.Builder Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestClient.Builder.html): `requestFactory`, interceptors, headers.
- [Spring Framework 6.1 — JdkClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/http/client/JdkClientHttpRequestFactory.html): JDK adapter and `setReadTimeout`.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive requests/responses, configuration.
- [Spring Framework — WebClient exchange](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html): `exchangeToMono()`, body lifecycle.
- [Spring Framework — WebClient filters](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-filter.html): `ExchangeFilterFunction` and cross-cutting behavior.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html): client builders/integration and transport selection by version.
- [Spring Boot — Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html): externalized configuration, typed binding, validation.
- [Java 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): reuse, lifecycle, transport settings.
- [Java 21 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `connectTimeout`, proxy, SSL, redirects, executor.
- [Java 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): body ownership.
- [Reactor Netty — HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection pools, `responseTimeout`, redirects.
- [Project Reactor — Core Reference](https://projectreactor.io/docs/core/release/reference/): `Mono`/`Flux`, backpressure, and cancellation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET/POST, safe/idempotent semantics, status codes.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): framing and connection behavior.
- [OWASP — API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): broken authorization and unsafe API consumption.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): endpoint allowlists, redirects, and egress.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): HTTP tracing conventions.

The Catalog, Shipping, and Billing classes/DTOs and contracts in this article are **learning examples**, not real SDKs or vendor endpoints. Spring/JDK/Netty libraries change across versions: always check the Javadoc of the deployed dependency, especially for timeouts/lifecycle/connector defaults. Deep academic QA belongs to the content verification step after authoring.

## 33. Key Takeaways

1. **Transport configuration** owns TLS, proxy, connection pools, connectors, technical timeouts, and lifecycle.
2. **HTTP adapters** own upstream endpoints, methods, headers, DTOs, and response/status/error mapping.
3. **Application orchestration** owns call ordering, idempotency, total deadlines, business fallbacks, and sagas/reconciliation.
4. **Domain ports must be typed and semantic**, not merely wrap a generic `invoke(url)`.
5. **Sharing transport does not mean sharing token/cookie/cache state** across upstreams or tenants.
6. **Close body streams according to ownership**, preventing response leaks on HTTP 404, size caps, or cancellation.
7. **An HTTP timeout does not prove a remote mutation failed**; a POST may have an unknown outcome.
8. **Retries must follow method/idempotency contracts and budgets**, never enabled blindly across multiple layers.
9. **Do not turn vendor HTTP statuses directly into public API statuses**; use cases/controllers have their own contracts.
10. **Reactive clients require reactive ownership**, without blocking the event loop or treating cancel as a transaction rollback.
11. **Batching, caching, and fan-out limits are application decisions**, while client adapters execute the protocol.
12. **Fake-port tests verify business logic; local HTTP tests verify adapters; transport integration tests verify networking**.
13. **Observability distinguishes business operations, logical port calls, and physical HTTP attempts**.
14. **Refactor one upstream at a time, canary, and measure correctness**, especially avoiding shadow writes or duplicate payment retries.
15. **Clean layering makes failures easy to locate**, keeps security scopes clear, and lets you swap transports without altering business rules.

When the integration layer is organized as **transport configuration → communication client → business orchestration**, every change has an appropriate owner: TLS/proxy/pool concerns stay out of Checkout, vendor JSON/status codes do not become domain language, and retries/payment outcomes are never decided by a contextless interceptor. This architecture makes HTTP clients easy to test, observe, replace, and resilient to abnormal network conditions while preserving business semantics.
