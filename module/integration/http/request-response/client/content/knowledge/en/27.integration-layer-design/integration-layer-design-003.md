# Configuring Base URLs, Timeouts, and Credentials Per Provider

## 1. Why Does Each Provider Need Its Own HTTP Client Configuration?

An Order application integrates with Inventory, Billing, and Shipping. The three providers have distinct characteristics:

| Provider | Base URL | Authentication | Network Policy |
| --- | --- | --- | --- |
| Inventory | `https://inventory.partner-a.example` | OAuth 2.0 client credentials | Fast responses, high traffic |
| Billing | `https://billing.partner-b.example/api` | Dedicated API key | Responses may be slower, never blindly retry POST |
| Shipping | `https://shipping.partner-c.example` | mTLS + client certificate | Dedicated timeout/handshake and certificate rotation |

If the application uses a single global `RestClient`/`WebClient` with a shared base URL, token, timeout, and retry policy, a misconfiguration on one provider can affect every provider. For example:

- Inventory's token is accidentally attached to a Billing request.
- Slow Billing causes the global timeout to be raised, letting Inventory hold connections too long.
- Changing Shipping's API key alters another client's configuration.
- A redirect from one provider causes credentials to be sent to another host.
- A retry policy meant for GET is mistakenly applied to a POST payment command.
- A slow provider saturates a shared connection pool's entire capacity.

**The integration layer must be configured per provider and per trust boundary.** Each provider has its own base URL, credentials, timeouts, pool, TLS, retry, and observability policies; the adapter handles translating between the domain model and the provider's contract.

This lesson belongs to the **Integration Layer Design** chapter of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module. The module teaches how to design reliable HTTP clients covering URIs, headers, methods, responses, authentication, timeouts, retries, and connection management; practicing JDK HttpClient, Spring RestClient/WebClient, error handling, and testing abnormal network conditions.

After this lesson, you will be able to:

1. Design typed, externalized, and validated configurations per provider.
2. Validate base URLs, URI resolution, and path prefixes, and prevent user-controlled URLs from crossing trust boundaries.
3. Build named HTTP clients per provider using RestClient, WebClient, and JDK HttpClient.
4. Distinguish connect timeout, response/read timeout, pool-acquire timeout, and overall deadline.
5. Manage API keys, Basic credentials, OAuth 2.0 client credentials, and mTLS securely.
6. Handle secret rotation, token refresh, multi-tenant identities, and client lifecycles.
7. Design startup validation, observability, integration tests, and configuration rollouts.

> **Scope:** Examples use Java 17+, Spring Framework 6.x/Spring Boot 3.x, Jackson, JDK HttpClient, and Reactor Netty. API names may vary across minor versions and HTTP connectors. Code illustrates core boundaries; real projects must confirm connector, pool, timeout, TLS, and OAuth implementations against the exact dependencies in use. `SPECIAL_NOTE` for this lesson is empty.

## 2. Configuration Is Part of the Integration Contract

A provider configuration is more than a URL and password. It describes **destination, identity, time budget, resource limits, and failure policy**:

```mermaid
flowchart TD
    A["Provider configuration"] --> B["Destination"]
    A --> C["Authentication"]
    A --> D["Timeout / deadline"]
    A --> E["Connection pool"]
    A --> F["TLS / proxy"]
    A --> G["Retry / circuit breaker"]
    A --> H["Observability"]
    B --> I["Named HTTP client"]
    C --> I
    D --> I
    E --> I
    F --> I
    G --> J["Provider adapter"]
    H --> J
    I --> J
    J --> K["Domain service"]
```

You should distinguish:

- **Static provider configuration:** base URL, connect timeout, response timeout, pool size, token endpoint, auth mode, TLS trust policy.
- **Secret material:** API keys, client secrets, passwords, private keys. Supplied from a secret manager/secret volume/workload identity.
- **Per-request data:** business identifiers, correlation IDs, minted access tokens, request deadlines. Never written back into global configuration.
- **Domain policy:** which endpoints are called, which methods are idempotent, amount/status semantics. Never let a config toggle accidentally alter business rules.

### 2.1. An Illustrative Configuration Structure

```yaml
integration:
  providers:
    inventory:
      base-url: https://inventory.partner-a.example
      connect-timeout: 2s
      response-timeout: 3s
      overall-timeout: 5s
      pool:
        max-connections: 80
        pending-acquire-timeout: 500ms
      auth:
        type: OAUTH2_CLIENT_CREDENTIALS
        registration-id: inventory
        token-refresh-skew: 60s
      retry:
        max-attempts: 2
        retryable-statuses: [502, 503, 504]

    billing:
      base-url: https://billing.partner-b.example/api
      connect-timeout: 3s
      response-timeout: 8s
      overall-timeout: 10s
      pool:
        max-connections: 30
        pending-acquire-timeout: 1s
      auth:
        type: API_KEY
        header-name: X-Partner-Key
        secret-ref: billing-api-key
      retry:
        max-attempts: 1
        retryable-statuses: []

    shipping:
      base-url: https://shipping.partner-c.example
      connect-timeout: 3s
      response-timeout: 6s
      overall-timeout: 8s
      auth:
        type: MTLS
        key-store-ref: shipping-client-identity
        trust-store-ref: shipping-trust
```

This is an **application-defined schema**, not built-in Spring Boot auto-configured properties. The application must bind, validate, and use these values to build the proper clients/connectors. `secret-ref`, `key-store-ref`, and `trust-store-ref` are reference names; they do not hold secret values.

### 2.2. Do Not Use One Global `defaultTimeout` for Every Provider

Timeouts should reflect SLAs, network paths, payload sizes, operation types, and caller deadlines. Billing may respond more slowly than Inventory; Shipping may incur TLS handshake overhead. A global timeout can be:

- Too short for a legitimately slow provider.
- Too long for a fast provider that is failing, tying up threads/sockets.
- Blind to pool/token acquisition wait times.
- Ignorant of the caller request's overall deadline.

**Each provider has its own baseline; each operation may apply a tighter deadline than that baseline.**

## 3. Externalize Configuration While Keeping a Typed Schema

Never hardcode production URLs/credentials in Java:

```java
// Anti-pattern
RestClient client = RestClient.builder()
        .baseUrl("https://billing.partner-b.example")
        .defaultHeader("X-Partner-Key", "real-secret-value")
        .build();
```

Better approach:

- Read base URLs and timeouts from environment configuration.
- Retrieve credentials from a secret manager or secret volume.
- Bind configuration into typed objects (`URI`, `Duration`, enums, integers).
- Run validation at startup to catch bad configuration before receiving traffic.
- Build each client from an immutable provider configuration.
- Ensure secrets never appear in `toString()`, logs, exception messages, or metrics.

### 3.1. Per-Provider Spring Boot Configuration

A typed record for Inventory:

```java
import java.net.URI;
import java.time.Duration;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "integration.providers.inventory")
public record InventoryProperties(
        @NotNull URI baseUrl,
        @NotNull Duration connectTimeout,
        @NotNull Duration responseTimeout,
        @NotNull Duration overallTimeout,
        @Valid @NotNull Pool pool,
        @Valid @NotNull Auth auth) {

    public record Pool(
            @Positive int maxConnections,
            @NotNull Duration pendingAcquireTimeout) {}

    public enum AuthType {
        OAUTH2_CLIENT_CREDENTIALS
    }

    public record Auth(
            @NotNull AuthType type,
            @NotBlank String registrationId,
            @NotNull Duration tokenRefreshSkew) {}
}
```

Registering properties:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(InventoryProperties.class)
class InventoryConfiguration {}
```

In production, add Bean Validation (`@Positive`, `@NotBlank`, custom validators) and constructor checks for cross-field relationships. `@NotNull` only checks presence; it does not ensure positive durations, valid URL hosts, sensible pool sizes, or appropriate token refresh skews.

### 3.2. Use `URI` Instead of `String` for Base URLs

Binding to `URI` catches syntax errors early. However, a syntactically valid `URI` is **not necessarily safe or contract-compliant**. For example, `file:///etc/passwd`, `http://user:pass@host`, URLs with fragments, or arbitrary hosts still parse cleanly.

Create a dedicated validator:

```java
import java.net.URI;

public final class ProviderUrlValidator {
    private ProviderUrlValidator() {}

    public static URI requireHttpsBaseUrl(URI uri) {
        if (uri == null
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getUserInfo() != null
                || uri.getQuery() != null
                || uri.getFragment() != null
                || !uri.equals(uri.normalize())
                || (uri.getPort() != -1
                    && (uri.getPort() < 1 || uri.getPort() > 65535))) {
            throw new IllegalArgumentException(
                    "Provider base URL is invalid");
        }
        return uri;
    }
}
```

This example accepts an **HTTPS base URL with a host**, allowing a fixed API prefix in the path while rejecting userinfo/query/fragment, unnormalized dot-segments, or invalid ports. The API prefix must come from approved provider configuration, not callers; production also needs an environment-specific host/port allowlist. If you want pure origins only, add a rule rejecting non-empty paths.

### 3.3. Never Put Secrets in Base URLs

Avoid:

```text
https://username:password@billing.partner-b.example/api
https://billing.partner-b.example/api?api_key=...
```

Credentials in URLs can surface in exceptions, access logs, tracing attributes, proxy logs, and browser/history tooling. Use headers/authenticators/credential providers per contract; inject secrets into requests only after confirming the destination is trusted.

## 4. Base URL Rules and URI Resolution

A base URL may be a pure origin or include an API prefix:

```text
Origin:
  https://billing.partner-b.example

API prefix:
  https://billing.partner-b.example/api/v2

Endpoint:
  /invoices/{invoiceId}
```

A common mistake is string concatenation:

```java
String url = baseUrl + "/" + path;
```

This easily creates `//`, drops prefixes, misencodes path segments, or injects special characters into queries/paths.

### 4.1. Leading Slashes Can Strip the Base Path

When resolving relative URIs:

```java
URI base = URI.create("https://billing.example/api/v2/");

System.out.println(base.resolve("invoices/42"));
// https://billing.example/api/v2/invoices/42

System.out.println(base.resolve("/invoices/42"));
// https://billing.example/invoices/42
```

A path starting with `/` replaces the existing path from the root. Therefore, the contract must specify where the API prefix resides and how endpoint paths are joined. Never rely implicitly on `RestClient.baseUrl`/`WebClient.baseUrl` to handle every combination; test the resulting URI.

### 4.2. Encode Path Segments, Not Arbitrary Whole URIs

An identifier may contain `/`, `?`, `%`, or Unicode. When it is a single path segment, encode it as **one segment**:

```java
import java.net.URI;
import org.springframework.web.util.UriComponentsBuilder;

URI base = URI.create("https://inventory.partner-a.example");
String sku = "part/blue 42";

URI target = UriComponentsBuilder.fromUri(base)
        .pathSegment("v1", "stocks", sku)
        .build()
        .encode()
        .toUri();
```

Never concatenate identifiers directly into path strings. At the same time, avoid double encoding: `%2F` can become `%252F`, causing the provider to receive the wrong ID. Test encoded slashes, Unicode, spaces, percent signs, and reserved characters against the upstream contract.

### 4.3. Base URLs Are Decided by Configuration, Not Callers

Never allow requests to pass an arbitrary `baseUrl` and then invoke it with service client credentials. That opens a path to SSRF and credential forwarding. Select providers from an internal registry/enum; retrieve base URLs from allowlisted configuration. If a use case genuinely requires dynamic destinations (webhooks/fetch URLs), use a dedicated SSRF guard, DNS/IP validation, redirect revalidation, and an isolated egress policy.

### 4.4. Redirects Can Cross Trust Boundaries

A provider might return a `Location` pointing to another host. Clients may follow redirects automatically depending on configuration; credentials, cookies, or signed headers risk going to the wrong destination if handled carelessly. For service-to-service clients:

- Disable auto-redirects or permit only validated same-origin redirects.
- Revalidate scheme/host/port on every hop.
- Never forward `Authorization`/API keys/client certificates to disallowed hosts.
- Cap redirect counts and enforce the overall deadline.
- Test 301/302/307/308 with cross-origin targets and HTTPS downgrades.

## 5. Provider Registry Model and Named Adapters

Do not pass arbitrary name strings through business logic. Create concrete adapters:

```java
public interface InventoryPort {
    Stock findStock(String sku);
}

public interface BillingPort {
    Invoice createInvoice(CreateInvoice command);
}

public interface ShippingPort {
    Shipment createShipment(CreateShipment command);
}
```

Each adapter owns:

- Provider base URL and endpoint paths.
- Provider authentication strategy.
- Dedicated HTTP client/connector and connection pool.
- Timeouts/deadlines and retry policies suited to each operation.
- Wire DTO ↔ domain model mapping.
- Error classification and telemetry.

Domain services depend only on `InventoryPort`, `BillingPort`, and `ShippingPort`; they know nothing about token endpoints, API key headers, or Reactor Netty proxy configuration.

### 5.1. Registries Must Not Hold Per-Request Mutable Credentials

A `providerName -> ClientConfig` map can remain immutable after startup. Credentials are supplied through a credential/token provider with a clear lifecycle; never use a singleton field like `currentApiKey` and mutate it per tenant or request. When multiple identities exist, key clients/caches by registration/tenant identity and isolate connection pools when security boundaries require it.

### 5.2. Provider Selection Must Be Allowlisted

Example:

```java
public enum ProviderId {
    INVENTORY,
    BILLING,
    SHIPPING
}
```

Never accept `"https://some-host"` from a request and select a client by URL. External input may select only an approved provider ID; the server-side registry determines the base URL and credentials.

## 6. Timeouts: Distinguishing Each Phase of an Outbound Call

A real request may traverse:

```text
Caller deadline
  -> wait for bulkhead / concurrency permit
  -> acquire token or credential
  -> wait for connection pool
  -> DNS lookup
  -> TCP connect
  -> TLS handshake
  -> send request
  -> wait for response headers
  -> read response body
  -> decode / validate
```

No single timeout automatically bounds every phase above across every HTTP stack.

| Timeout | Meaning | Failure Example |
| --- | --- | --- |
| Pool acquire | Waiting for connection/stream slot | Pool saturated |
| Connect | Opening TCP connection | Connection refused/timeout |
| TLS handshake | Negotiating TLS/certificates | Slow handshake |
| Response/read | Waiting for response or I/O read gap | Slow provider/stalled stream |
| Request timeout | Bounds request per client semantics | Response not received in time |
| Token acquisition | Fetching/refreshing access token | Slow authorization server |
| Overall deadline | Total budget of the operation | Individual steps together exceed SLA |

### 6.1. Deadlines Must Shrink Across Each Step

Suppose the caller allows at most 5 seconds:

```text
T = 5,000 ms

Pool acquire         200 ms
Token cache/refresh  300 ms
Connect + TLS        700 ms
Response/body      2,000 ms
Decode/validation    100 ms
Remaining budget   1,700 ms
```

If a request must retry, the next attempt uses the **remaining budget**, not a fresh 5 seconds from scratch. If token refresh takes 1 second and the first provider call takes 3 seconds, only 1 second remains; retrying for another 3 seconds violates the deadline even though each component timeout looked reasonable on its own.

### 6.2. Use a Monotonic Clock to Compute Deadlines

Do not compute elapsed time using the wall clock `Instant.now()`, because system clocks can be adjusted or synced. Use `System.nanoTime()` for elapsed intervals:

```java
import java.time.Duration;

public final class Deadline {
    private final long deadlineNanos;

    private Deadline(long deadlineNanos) {
        this.deadlineNanos = deadlineNanos;
    }

    public static Deadline after(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException(
                    "Deadline budget must be positive");
        }
        return new Deadline(
                System.nanoTime() + budget.toNanos());
    }

    public Duration remaining() {
        long nanos = deadlineNanos - System.nanoTime();
        if (nanos <= 0) {
            throw new DeadlineExceededException();
        }
        return Duration.ofNanos(nanos);
    }
}

class DeadlineExceededException extends RuntimeException {}
```

This is an illustrative in-process helper; never send `nanoTime` values over the network or store them as timestamps. When calling downstream, pass the **remaining duration** and maintain one logical deadline per operation. Handle overflow/maximum budget limits when accepting durations from callers; never allow clients to specify infinite or arbitrarily huge deadlines.

### 6.3. Response Timeout Is Not Necessarily the Overall Deadline

Some transports define response timeout as waiting for a response or a gap between socket reads. With streaming responses, each chunk may arrive within the read timeout while the total stream lasts much longer. Enforce an overall deadline at the operation layer to bound total time; use read/response timeouts to detect silent connections.

## 7. Creating a Dedicated RestClient Per Provider

With Spring Framework 6.1+, `RestClient` can use a request factory backed by JDK `HttpClient`. Example for Inventory:

```java
import java.net.http.HttpClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class InventoryHttpConfiguration {

    @Bean
    HttpClient inventoryJdkHttpClient(
            InventoryProperties properties) {
        return HttpClient.newBuilder()
                .connectTimeout(properties.connectTimeout())
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    @Bean
    RestClient inventoryRestClient(
            InventoryProperties properties,
            @Qualifier("inventoryJdkHttpClient")
            HttpClient inventoryJdkHttpClient,
            InventoryAuthInterceptor authInterceptor) {
        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(
                        inventoryJdkHttpClient);
        factory.setReadTimeout(properties.responseTimeout());

        return RestClient.builder()
                .baseUrl(properties.baseUrl().toString())
                .requestFactory(factory)
                .requestInterceptor(authInterceptor)
                .build();
    }
}
```

`JdkClientHttpRequestFactory` is an example for Spring 6.1+; on Spring 6.0 or with other connectors, timeout configuration differs accordingly. The factory's `setReadTimeout`/request timeout **does not replace an overall deadline** covering token lookup, application queuing, retries, and decoding. Verify the exact semantics of your factory and JDK runtime.

### 7.1. Qualifiers for Multiple Clients of the Same Type

If the application has multiple `RestClient` beans, inject by name/qualifier:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
class InventoryAdapter {
    private final RestClient client;

    InventoryAdapter(
            @Qualifier("inventoryRestClient")
            RestClient client) {
        this.client = client;
    }
}
```

Do not rely on `@Primary` across integration adapters: an adapter missing a qualifier would silently call the wrong provider. With multiple clients, bean/qualifier names should clearly match the provider and be verified by context startup tests.

### 7.2. Request-Specific Deadlines

A `RestClient` bean is shared; per-request timeouts depend on the request factory and connector API. If the factory configures only a fixed timeout, tighter caller deadlines must be enforced via appropriate wrappers/cancellation or by using a client/transport supporting per-request timeouts. Never mutate a shared factory's timeout per request, as concurrent requests will overwrite one another's settings.

## 8. WebClient with Reactor Netty: Pool, Connect, and Response Timeouts

Example dedicated configuration for Inventory:

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
class InventoryWebClientConfiguration {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryConnectionProvider(
            InventoryProperties properties) {
        return ConnectionProvider.builder("inventory-pool")
                .maxConnections(
                        properties.pool().maxConnections())
                .pendingAcquireTimeout(
                        properties.pool().pendingAcquireTimeout())
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(5))
                .build();
    }

    @Bean
    WebClient inventoryWebClient(
            InventoryProperties properties,
            @Qualifier("inventoryConnectionProvider")
            ConnectionProvider inventoryConnectionProvider,
            InventoryAuthExchangeFilter authFilter) {
        HttpClient nettyClient = HttpClient
                .create(inventoryConnectionProvider)
                .option(
                        ChannelOption.CONNECT_TIMEOUT_MILLIS,
                        Math.toIntExact(
                                properties.connectTimeout()
                                        .toMillis()))
                .responseTimeout(properties.responseTimeout())
                .followRedirect(false);

        return WebClient.builder()
                .baseUrl(properties.baseUrl().toString())
                .clientConnector(
                        new ReactorClientHttpConnector(nettyClient))
                .filter(authFilter.filter())
                .build();
    }
}
```

APIs such as `ConnectionProvider`, `responseTimeout`, and redirect configuration depend on the Reactor Netty version; `@Bean(destroyMethod="dispose")` ensures the pool closes with the application lifecycle. Never call `dispose()` after each request. If Spring Boot manages shared resources, clearly identify resource ownership to avoid double-disposal or pools outliving shutdown.

### 8.1. Enforcing an Overall Deadline on Reactive Operations

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

public Mono<Stock> findStock(String sku, Duration remaining) {
    return inventoryWebClient.get()
            .uri("/v1/stocks/{sku}", sku)
            .retrieve()
            .bodyToMono(Stock.class)
            .timeout(remaining);
}
```

`Mono.timeout` bounds how long to wait for the publisher at the reactive layer. When a timeout triggers, cancellation propagates upstream; resource cleanup depends on the connector/body consumption. Test that sockets/responses/bodies are released. `remaining` must be the budget calculated after queuing/token acquisition, not a fresh timeout reset on each retry.

### 8.2. Pool Acquire Timeout Is Part of Latency

When `pendingAcquireTimeout` expires, the request may fail **before ever connecting to the provider**. Classify this as pool saturation rather than attributing it to Inventory connection timeout. Observe active/idle/pending connections, acquisition duration, response latency, and concurrency to pinpoint the cause.

## 9. Standalone JDK HttpClient: Connect Timeout and Request Timeout

With JDK `HttpClient`:

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;
import java.net.URI;

HttpClient inventoryClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(
                "https://inventory.partner-a.example/v1/stocks/SKU-42"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();
```

- `HttpClient.Builder.connectTimeout` applies when a new connection must be established.
- `HttpRequest.Builder.timeout` bounds the request per JDK semantics; do not treat it as the deadline for an entire business operation including token retrieval, retry/backoff, and downstream processing.
- Clients should be reused to leverage connection management; never create a new `HttpClient` per call.
- `followRedirects(NEVER)` is appropriate when credentials must stay scoped to the exact provider; if redirects are required, validate the origin policy manually.

### 9.1. Async Cancellation Requires Testing

With `sendAsync`, caller timeout/cancel and network cancellation are behaviors that must be verified on your JDK version/runtime. `CompletableFuture.orTimeout` only completes the future exceptionally on timeout; **it does not automatically mean the socket/HTTP exchange was cancelled**. Use proper cancellation APIs and test resource cleanup, especially for streaming bodies.

## 10. Per-Provider Connection Pools and Bulkheads

Separate pools provide isolation:

```mermaid
flowchart TD
    A["Order Service"] --> B["Inventory adapter"]
    A --> C["Billing adapter"]
    A --> D["Shipping adapter"]
    B --> E["Inventory pool: 80"]
    C --> F["Billing pool: 30"]
    D --> G["Shipping pool: dedicated"]
    E --> H["Inventory host"]
    F --> I["Billing host"]
    G --> J["Shipping host"]
```

If Billing slows down, Billing's connection pool can saturate without exhausting Inventory's pool. However, separate pools do not automatically bound the number of waiting requests at the application layer; apply appropriate bulkheads/semaphores/queue bounds.

### 10.1. Choosing Pool Size by Concurrency and Latency

A starting point for estimation:

```text
Concurrent in-flight calls ≈ arrival rate × average latency

Example:
  40 calls/second × 0.5 second ≈ 20 concurrent calls
```

This is Little's Law for a steady-state system, **not the final formula for pool sizing**. You must measure p95/p99, bursts, HTTP/2 multiplexing, provider quotas, connection reuse, retries, and per-route constraints. Too large a pool can overload upstream; too small a pool causes pending acquire timeouts.

### 10.2. Max Connections Does Not Equal Max Concurrent Requests

HTTP/2 can multiplex many streams over a single TCP connection; HTTP/1.1 typically uses separate connections for concurrent exchanges depending on the pool. The meaning of `maxConnections` depends on transport/protocol. Check the actual connector and enforce concurrency limits at the application layer per provider quota.

### 10.3. Do Not Create a Client Per Request

Creating a client per request causes:

- Loss of connection reuse and TLS session reuse.
- Increased DNS/TCP/TLS handshakes.
- Higher ephemeral port/socket pressure.
- Harder lifecycle management and leaks.
- Inconsistent timeout/proxy/auth configurations.

Create clients during startup/configuration lifecycle, reuse them per provider, and close/dispose on application shutdown.

## 11. Choosing Authentication Strategy Per Provider Contract

There is no single authentication mechanism for all partners:

| Mechanism | Where Credential Lives | Common Java Components | Notes |
| --- | --- | --- | --- |
| API key | Dedicated header or contract-defined query (prefer header) | Request interceptor/filter | Dedicated key per provider; controlled rotation |
| Basic | `Authorization: Basic ...` | Authenticator/credential provider | TLS only; never build loggable headers |
| OAuth 2.0 client credentials | `Authorization: Bearer ...` | Spring Security OAuth2 client manager/token provider | Cache, refresh, dedicated scope/audience |
| mTLS | Client certificate/private key in TLS handshake | `SSLContext`/`KeyManager` | Does not replace HTTP-layer authorization |
| Signed request | Signature header/canonical request | Provider-specific signer | Clock skew, canonicalization, key version |

Each provider config must explicitly declare `auth.type`; do not infer the mechanism from header names or 401 responses. **401 from origin**, **407 from proxy**, and **TLS handshake failure** are three distinct failures at three different layers.

### 11.1. Credentials Bind to a Provider, Not the Whole Application

Example:

```text
Inventory:
  OAuth registration = inventory
  scopes = inventory.read

Billing:
  API key reference = billing-api-key

Shipping:
  client identity = shipping-client-certificate
```

Do not share one bearer token or API key merely because three services belong to the same enterprise. Tokens carry audience, scope, issuer, expiration, and tenant context; API keys carry distinct permissions and quotas.

### 11.2. Separate Origin Credentials from Proxy Credentials

If outbound traffic goes through a forward proxy:

- `Authorization` authenticates to the origin.
- `Proxy-Authorization` authenticates to the proxy.
- mTLS certificates authenticate TLS client identity during the handshake.

Never place proxy passwords into origin headers, never use an origin bearer token to answer 407, and never log any of these values.

## 12. API Keys: Provisioned Per Provider and Attached Only to the Right Host

Create a credential abstraction:

```java
public interface ApiKeyProvider {
    String currentKey();
}

public final class BillingApiKeyInterceptor
        implements org.springframework.http.client.ClientHttpRequestInterceptor {
    private final ApiKeyProvider keyProvider;

    public BillingApiKeyInterceptor(ApiKeyProvider keyProvider) {
        this.keyProvider = keyProvider;
    }

    @Override
    public org.springframework.http.client.ClientHttpResponse intercept(
            org.springframework.http.HttpRequest request,
            byte[] body,
            org.springframework.http.client.ClientHttpRequestExecution execution)
            throws java.io.IOException {
        String key = keyProvider.currentKey();
        if (key == null || key.isBlank()) {
            throw new IllegalStateException(
                    "Billing API credential is unavailable");
        }
        request.getHeaders().set("X-Partner-Key", key);
        return execution.execute(request, body);
    }
}
```

This interceptor is registered **only on the Billing RestClient**. Never register it on Inventory or a global client. `ApiKeyProvider` may read secrets from a secret manager/cache; avoid synchronous secret manager calls on every request if that adds latency, while still supporting lifecycle refresh/rotation.

### 12.1. Validate Destination Before Attaching an API Key

Never attach keys to a request whose host could change due to caller control or redirects. The client must use an allowlisted base URL and strict redirect policy. If an interceptor applies across URIs, add origin verification against provider config or ensure URIs are built solely by trusted adapters.

### 12.2. Query API Keys Only When Mandatory by Provider

Some legacy APIs require query-parameter keys. Query strings often show up in access logs, proxy logs, tracing attributes, and exception messages. If the provider contract cannot be changed:

- Use HTTPS only.
- Disable/sanitize raw URI logging across all layers.
- Never follow cross-origin redirects.
- Never include URLs in error messages/metrics.
- Maintain a migration plan to move to headers or OAuth.

## 13. Basic Authentication: Header Constructed at the Proper Boundary

Basic auth is Base64 encoding of username/password, **not encryption**. Use only over TLS and per provider contract:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.HttpHeaders;

String username = credentialProvider.username();
char[] password = credentialProvider.password();

// This API takes String; avoid logging headers or encoded values.
String basic = HttpHeaders.encodeBasicAuth(
        username,
        new String(password),
        StandardCharsets.UTF_8);

headers.set(HttpHeaders.AUTHORIZATION, basic);
```

This example shows the header-construction boundary; `char[]` helps lifecycle management in some secret providers, though converting to an immutable `String` prevents zeroing its contents afterward. If the transport supports a credential provider/authenticator, prefer that mechanism to avoid holding plain strings for long periods. Never log the encoded header—Base64 is trivially decoded.

### 13.1. Basic Auth Must Not Be Sent Across Arbitrary Redirects

If a server returns a redirect to a different origin, never auto-copy `Authorization`. Use `NEVER` redirects or a same-origin allowlist and revalidate the destination. Cross-origin redirects must be treated as a new integration with their own credential policy.

## 14. OAuth 2.0 Client Credentials: Token Lifecycle Is a Dependency

Service-to-service OAuth typically looks like:

```mermaid
sequenceDiagram
    participant A as Order Adapter
    participant T as Token Provider
    participant AS as Authorization Server
    participant P as Inventory API
    A->>T: token(registration=inventory, scope=inventory.read)
    T->>T: Check cache + expiry skew
    alt Token still valid
        T-->>A: Cached access token
    else Needs refresh/mint
        T->>AS: Client credentials grant
        AS-->>T: Access token + expires_in
        T->>T: Cache by registration/scope/audience
        T-->>A: Access token
    end
    A->>P: Authorization: Bearer token
    P-->>A: Response
```

A token provider needs:

- Provider-specific client registration and token endpoint.
- Contract-defined scope/audience/resource parameters.
- Client secret retrieved from a secret store, not hardcoded.
- Cache keyed by identity tuple (registration, client, scope, audience/tenant if needed).
- Pre-expiry refresh with safety skew.
- Synchronized concurrent refreshes (single-flight) to prevent token storms.
- Dedicated timeouts/retries for the authorization server.
- No logging of access tokens, client secrets, or raw token responses.

### 14.1. Spring Security OAuth2 Client Manager

With Spring Security, `OAuth2AuthorizedClientManager` can power a `RestClient` interceptor:

```java
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.http.HttpHeaders;
import org.springframework.http.client.ClientHttpRequestInterceptor;

public final class InventoryOAuthInterceptor {
    private final OAuth2AuthorizedClientManager manager;

    public InventoryOAuthInterceptor(
            OAuth2AuthorizedClientManager manager) {
        this.manager = manager;
    }

    public ClientHttpRequestInterceptor interceptor() {
        return (request, body, execution) -> {
            OAuth2AuthorizeRequest authorizeRequest =
                    OAuth2AuthorizeRequest
                            .withClientRegistrationId("inventory")
                            .principal("order-service")
                            .build();
            OAuth2AuthorizedClient authorized =
                    manager.authorize(authorizeRequest);
            if (authorized == null
                    || authorized.getAccessToken() == null) {
                throw new IllegalStateException(
                        "Inventory authorization unavailable");
            }
            request.getHeaders().setBearerAuth(
                    authorized.getAccessToken().getTokenValue());
            return execution.execute(request, body);
        };
    }
}
```

This is a skeleton: properly configure the manager/client registration for `client_credentials` and an `AuthorizedClientService` suited to a service application. For reactive `WebClient`, use the corresponding reactive authorized-client manager/filter and never call a blocking manager on the event loop. Registration configuration must inject client ID/secret securely; the manager handles lifecycle/caching per actual setup.

### 14.2. The Token Endpoint Is a Separate Provider

Token acquisition can fail due to DNS/TLS/timeouts/invalid client/scope. Classify separately:

| Error | Meaning | Action |
| --- | --- | --- |
| Token endpoint connect timeout | Authorization server unreachable | Fail per deadline; bounded retries may apply |
| `invalid_client` | Invalid client identity/secret | Do not retry repeatedly; alert/rotate |
| `invalid_scope` | Misconfigured scope | Fail fast, fix config |
| `invalid_grant` | Invalid grant for flow | Investigate registration/identity |
| Expired token | Cache/lifecycle issue or provider reject | Reauthorize once per policy if allowed |
| Resource server 403 | Token may be valid but lacks permission | Do not refresh endlessly |

**401 does not always mean an expired token.** It could be wrong audience, issuer, signature, clock skew, or credentials. Refresh once only when the response/contract clearly indicates an invalid/expired token and request replay is safe.

### 14.3. Prevent Token Refresh from Causing Recursive Authentication

The token client must not use the same Inventory `WebClient` with the OAuth filter to call the token endpoint; otherwise the token provider needs a token to fetch a token. Create a **separate token HTTP client** without the resource-server bearer filter, with its own TLS, timeouts, and credentials.

### 14.4. Do Not Cache Tokens in a Global Static Variable

Token caches must be keyed by registration/client/scope/audience/tenant identity. A static `currentToken` can send tenant A's token to tenant B or Inventory's token to Billing. Use a proper Spring Security authorized-client manager/cache or a token provider with explicit keys, thread safety, and an eviction policy.

## 15. mTLS: Client Identity and Server Trust Are Two Distinct Configurations

With mutual TLS:

- **KeyStore/KeyManager:** client certificate + private key presented by the application.
- **TrustStore/TrustManager:** CA/certificates trusted by the client to verify the server (or TLS proxy).
- **Hostname verification:** checks that the certificate matches the target hostname.
- **HTTP authorization:** the API may still require a bearer token, API key, or role after TLS.

Do not confuse "TLS handshake succeeded" with "authorized to call the endpoint." mTLS authenticates client identity at the transport layer; business authorization is still enforced by the API.

### 15.1. Dedicated SSLContext Per Provider

JDK `HttpClient` can use a per-provider configured `SSLContext`:

```java
import java.net.http.HttpClient;
import javax.net.ssl.SSLContext;
import java.time.Duration;

SSLContext shippingSslContext =
        shippingTlsMaterial.buildSslContext();

HttpClient shippingClient = HttpClient.newBuilder()
        .sslContext(shippingSslContext)
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

`shippingTlsMaterial.buildSslContext()` is an application factory reading key/trust material from a secret/certificate provider to build `KeyManager`/`TrustManager`; never use trust-all or `NoopHostnameVerifier`. Never share private keys across providers if the security model requires isolated identities.

### 15.2. Certificate Rotation

Certificates have expiration/rotation schedules. Monitor `not-after`, issuer, serial/key version, and expiry alerts without logging private keys. When rotating:

1. Load the new certificate and verify chain/hostname/client identity.
2. If the provider supports overlap, roll out trust/identity in phases.
3. Rebuild/reload `SSLContext`/clients as supported by the transport.
4. Warm up and verify handshakes.
5. Remove the old certificate after all replicas switch over.

Never assume replacing a keystore file on disk automatically reloads an existing `SSLContext`. Many clients cache TLS contexts in memory; plan controlled lifecycle/recreation.

## 16. Secret Management and Zero-Downtime Rotation

Base URLs and timeouts often belong in config maps/environment variables. API keys, client secrets, passwords, and private keys must have a dedicated **secret lifecycle**:

```mermaid
flowchart LR
    A["Secret manager / workload identity"] --> B["Credential provider"]
    B --> C["Immutable provider client"]
    C --> D["Outbound request"]
    A --> E["Rotation event"]
    E --> B
    B --> F["Refresh/rebuild policy"]
    F --> C
```

### 16.1. Never Commit Secrets into `application.yml`

Placeholder example:

```yaml
integration:
  providers:
    billing:
      base-url: https://billing.partner-b.example
      auth:
        type: API_KEY
        header-name: X-Partner-Key
        api-key: BILLING_API_KEY_INJECTED_BY_SECRET_PROVIDER
```

`BILLING_API_KEY_INJECTED_BY_SECRET_PROVIDER` is a placeholder for a value injected by the deployment environment's secret provider; it must never live in the repository, Docker image, build args, source maps, or config dump logs. On Kubernetes, options include Secret volumes, external secrets integrations, or workload identity; each carries its own threat model and RBAC considerations.

### 16.2. Secret Reference vs. Secret Value

Configuration may store only `secret-ref: billing-api-key`; the credential provider resolves the reference to the runtime secret. Benefits:

- Deployment config contains no credentials.
- Secrets can rotate without source changes.
- Auditing shows who/which app accessed secrets.
- Secret read permissions can be isolated per workload/provider.

Secret references still require validation: the reference must exist, the workload must have read access, and the secret version must be right. Never print resolved values in startup diagnostics.

### 16.3. Two-Phase API Key Rotation

If the provider allows simultaneous old/new keys:

1. Provider issues a new key; the old key remains valid during an overlap window.
2. Secret manager updates the new version.
3. Credential provider refreshes the key and replicas begin using the new key.
4. Smoke test each provider/replica and watch for 401/403.
5. Provider revokes the old key after rollout finishes.
6. Log an audit event containing only the key reference/version, never the key value.

If the provider allows only one active key at a time, coordinate a cutover and rollback plan; do not endlessly try both old and new keys on every request.

### 16.4. Rotation Must Not Mutate Shared Headers

Do not do this:

```java
// Anti-pattern: shared mutable client state
sharedHeaders.set("X-Partner-Key", newKey);
```

Mutating `defaultHeader`/shared mutable state during concurrent requests causes races or indeterminate old/new key usage. Use `ApiKeyProvider.currentKey()` to grab a credential snapshot per request, or rebuild the client/config atomically through a controlled mechanism.

### 16.5. Credential Outages and Stale Secrets

If the secret manager is temporarily unavailable, policy must define:

- Whether valid cached credentials may continue to be used.
- Maximum cache duration.
- Whether to fail fast or enter degraded mode upon expiration.
- Alerting by secret reference/version.

Never cache passwords/API keys indefinitely just to "keep the service running." For expired tokens, never continue using them past expiry, as that causes 401 storms and violates security contracts.

## 17. Startup Validation: Fail Fast Before Receiving Traffic

An application should validate all provider configurations at startup:

| Group | Checks |
| --- | --- |
| Base URL | Absolute URI, HTTPS in production, host allowlist, valid port/path, no userinfo/query/fragment |
| Timeouts | Positive, upper-bounded, overall timeout sufficient for component budget |
| Pool | Positive max connections, bounded pending queue, sensible idle/lifetime |
| Auth type | Supported and has required fields |
| Secret reference | Exists, workload has permission, secret version readable |
| OAuth | HTTPS/allowlisted token URI, explicit registration/scope/audience |
| mTLS | KeyStore/trust material parseable, valid certificate dates, hostname verification enabled |
| Retry | Bounded max attempts, explicit statuses, matches method/idempotency |
| Redirects | Explicit policy, no cross-origin credential forwarding |
| Observability | Bounded cardinality for upstream alias/route template/error category |

### 17.1. Validate Relationships Between Timeouts

Example:

```java
static void validateTimeouts(
        Duration connect,
        Duration response,
        Duration overall) {
    if (connect == null || response == null || overall == null
            || connect.isZero() || connect.isNegative()
            || response.isZero() || response.isNegative()
            || overall.isZero() || overall.isNegative()) {
        throw new IllegalArgumentException(
                "Timeouts must be positive");
    }
    if (connect.compareTo(overall) >= 0
            || response.compareTo(overall) > 0) {
        throw new IllegalArgumentException(
                "Component timeout exceeds overall budget");
    }
}
```

This is an illustrative baseline; not every flow requires connect timeout < overall in isolation, as token acquisition, TLS handshakes, pool waits, and retries also need budget. Simply summing component timeouts can also exceed overall because not all stages run sequentially or consume their full budgets. Validate against a realistic **operation budget model**, not naive addition alone.

### 17.2. Validate Auth Type with Discriminated Configuration

If `auth.type=API_KEY`, require a valid header name and secret reference; if `OAUTH2_CLIENT_CREDENTIALS`, require registration/token endpoint/scope; if `MTLS`, require key/trust references. Disallow configs containing both API key and OAuth credentials without explicit precedence. Unknown auth types must make startup **fail closed**, never silently fall back to no-auth.

### 17.3. Do Not Call Providers Indefinitely During Startup to "Test Credentials"

A readiness/smoke check can be useful, but startup should not depend on every provider being online if the service can still serve other requests. Separate:

- **Configuration validation:** local checks, secret reference access, and client construction.
- **Liveness:** process is alive.
- **Readiness:** application is ready per policy; may evaluate critical dependencies.
- **Provider health:** per-provider health indicators with timeouts and caching to avoid spamming.

Do not let one non-critical provider send the whole service into a restart loop. Conversely, a payment-critical provider may need to fail readiness when credentials are invalid.

## 18. Retry Policies Per Provider and Operation

Timeouts/retries are not uniform across all requests:

| Operation | Retry Considerations |
| --- | --- |
| Inventory GET stock | Usually idempotent; may retry certain network/502/503/504 errors within deadline |
| Billing POST create payment | Requires idempotency key and provider contract; do not retry blindly on unknown outcome |
| Shipping POST create label | Verify idempotency/replay contract; avoid creating duplicate labels |
| OAuth token request | Bounded retries on network/transient errors; never retry `invalid_client`/scope |
| API key 401/403 | Usually config/permission issue; do not retry continuously |
| mTLS handshake failure | Certificate/trust/config issue; retries will not fix it |

### 18.1. Retry Budgets Must Fit Inside Overall Deadlines

Example:

```text
Overall deadline: 5 seconds

Attempt 1: 1.2 s
Backoff:    0.2 s
Attempt 2: 1.5 s
Remaining:  2.1 s
```

A subsequent attempt runs only if sufficient remaining budget exists. Use exponential backoff with jitter and small `maxAttempts`; never multiply retries across layers (HTTP client + service mesh + gateway + caller) without accounting for total attempts.

### 18.2. Timeout After POST Has an Unknown Outcome

A client timeout does not prove the provider did not process the request. The provider may have charged/created a payment/shipment before the response was lost. Maintain a stable idempotency key for the logical operation, plus status queries or reconciliation endpoints. Never mint a new idempotency key per retry if the goal is preventing duplicate side effects.

### 18.3. Bounded Auth Refresh Retries

When a resource server returns 401:

1. Distinguish expired/invalid token from audience/scope/config errors per contract.
2. Invalidate/refresh the token for the exact registration once if permitted.
3. Replay the request only when the method/body are replayable and the operation is idempotent or carries an idempotency key.
4. Do not repeat refreshes if the response remains 401.
5. 403 insufficient permissions should not trigger a refresh by default.

### 18.4. Per-Dependency Circuit Breakers and Bulkheads

Inventory and Billing have different error rates and latencies; use per-provider or per-dependency-route circuit breakers and bulkheads. Do not lump 401 auth configuration errors, 400 validation errors, and 503 availability outages into a single bucket. Breakers should ignore business 4xx per policy and count transport/5xx failures accurately.

## 19. Per-Provider Observability Without Exposing Credentials

A production HTTP client must know which provider a request is calling and at which phase a failure occurred. Logs/metrics should use standardized metadata:

| Field/Metric | Example | Purpose |
| --- | --- | --- |
| `provider` | `inventory`, `billing`, `shipping` | Identify dependency |
| `operation` | `get-stock`, `create-invoice` | Business operation |
| `route` | `/v1/stocks/{sku}` | Free of dynamic identifiers |
| `auth_type` | `OAUTH2_CLIENT_CREDENTIALS` | Diagnose configuration |
| `timeout_phase` | `POOL_ACQUIRE`, `CONNECT`, `RESPONSE` | Distinguish phases |
| `status_class` | `2xx`, `4xx`, `5xx` | HTTP classification |
| `error_category` | `TOKEN_EXPIRED`, `TLS_FAILURE` | Root-cause classification |
| `duration_ms` | `84` | Latency |
| `attempt` | `1` | Retry count |
| `pool_pending` | `3` | Saturation |
| `credential_version` | `billing-key-v7` | Track rotation, if permitted |

### 19.1. Never Put Secrets into Logs or Metric Labels

Never log or emit:

- API keys, Bearer tokens, Basic headers, client secrets, or passwords.
- Private keys, raw certificate key material, or token responses.
- Query strings containing credentials, full user-provided URLs, or raw request/response bodies.
- Raw exception messages if they may include URIs/headers/bodies.
- Tenant IDs/customer IDs/request IDs as high-cardinality metric labels.

You may log `secret_reference` or a version alias if organizational policy permits, but never the secret value. Avoid `toString()` on properties objects containing secrets.

### 19.2. Logging Structured Failure Events

```java
log.warn(
        "provider_call_failed provider={} operation={} "
        + "route={} phase={} category={} attempt={} duration_ms={}",
        "billing",
        "create-invoice",
        "/v1/invoices",
        "RESPONSE",
        "UPSTREAM_TIMEOUT",
        1,
        elapsedMillis);
```

Do not log the request object for extra detail. Route templates/upstream aliases come from adapter config; never take raw caller-controlled paths. Redact headers/bodies at all logger layers, including HTTP wire loggers and tracing instrumentation.

### 19.3. Metrics Must Have Bounded Cardinality

Metric tags should come from a finite set: provider ID, operation name, route template, method, status class, auth type, error category. Never use raw base URLs containing tenant hosts, arbitrary API key versions, access tokens, full URIs, or per-request IDs as labels.

### 19.4. Tracking Config Drift and Secret Rotation

You can log a secret-stripped config fingerprint (e.g., hash of normalized non-secret fields) to detect replicas running mismatched configs. Do not hash secrets and log the fingerprint if doing so creates an unapproved side-channel/credential correlation. Track key version/reference aliases and deployment versions instead of secret values.

## 20. Per-Environment Configuration and Deployment

Local, CI, staging, and production have different networks/credentials; keep the same schema and substitute values via controlled config sources:

| Environment | Base URL | Credentials | Timeouts/Diagnostics |
| --- | --- | --- | --- |
| Local | Sandbox/mock server | Fake test credentials | Short; wire debug with fake data only |
| CI | Test fixture/container | Ephemeral secrets | Deterministic timeouts, no production secrets |
| Staging | Provider sandbox/staging | Dedicated staging identity | Near production; tests rotation/TLS |
| Production | Allowlisted host | Secret manager/workload identity | SLO-based; wire/body logging off by default |

### 20.1. Profiles Must Not Carry Production Secrets into CI

Never copy an `application-prod.yml` containing resolved secrets into tests. Use placeholders/references and separate secret stores. CI credentials should have minimal scopes/quotas, be automatically revocable, and access only sandboxes.

### 20.2. Container Environments and Secret Injection

A deployment may inject non-secret config via environment variables:

```yaml
env:
  - name: INVENTORY_BASE_URL
    value: "https://inventory.partner-a.example"
  - name: INVENTORY_CONNECT_TIMEOUT
    value: "2s"
  - name: INVENTORY_RESPONSE_TIMEOUT
    value: "3s"
  - name: BILLING_API_KEY
    valueFrom:
      secretKeyRef:
        name: billing-credentials
        key: api-key
```

This is an illustrative Kubernetes container spec snippet, not a complete manifest. Secret env vars can show up in process inspection/diagnostics; depending on the environment, prefer secret volumes/external secret integrations/workload identity. Never dump the entire environment while debugging.

### 20.3. Do Not Assume Every HTTP Stack Reads the Same Environment Proxies

If the deployment sets `HTTP_PROXY`, `HTTPS_PROXY`, and `NO_PROXY`, do not assume JDK, Apache, OkHttp, and Reactor Netty clients all interpret them identically. Configure proxies explicitly on each chosen transport/client and test actual routing. Keep proxy credentials separate from provider origin credentials.

### 20.4. One Application May Need Multiple Clients for One Provider

For example, Billing has a token endpoint and a resource API:

- `billingTokenClient`: calls only the authorization server, without the resource bearer interceptor.
- `billingResourceClient`: calls the Billing API, attaching bearer/API-key credentials per contract.

The two clients can have different timeouts, base URLs, TLS trust, and connection pools. Never use the resource client to call the token endpoint and trigger authentication recursion.

## 21. Testing Configuration Before Rollout

Testing must prove **the real client uses the right configuration**, not just that properties bound onto an object:

1. Base URL matches the provider and path prefixes are not lost.
2. Inventory requests carry only Inventory credentials.
3. Billing API keys never appear in Inventory/Shipping logs or requests.
4. Cross-origin redirects never receive `Authorization`/API keys.
5. Connect timeout, response timeout, and overall deadline are distinguished.
6. Pool acquire timeout and resource cleanup operate properly.
7. Token cache refreshes match registration/scope/audience.
8. Secret rotation switches keys/certificates per lifecycle.
9. mTLS uses the right client certificate and truststore.
10. Unknown auth types/invalid URLs/invalid timeouts fail startup.
11. Retries never exceed the overall deadline or create duplicate POSTs.
12. Observability logs no secrets/raw URLs/bodies.

### 21.1. Unit Testing Base URL Validation

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import org.junit.jupiter.api.Test;

class ProviderUrlValidatorTest {
    @Test
    void acceptsAllowlistedHttpsOriginShape() {
        URI uri = ProviderUrlValidator.requireHttpsBaseUrl(
                URI.create("https://inventory.example.com/api/v1/"));
        assertEquals("inventory.example.com", uri.getHost());
        assertEquals("/api/v1/", uri.getPath());
    }

    @Test
    void rejectsHttpInProductionPolicy() {
        assertThrows(IllegalArgumentException.class,
                () -> ProviderUrlValidator.requireHttpsBaseUrl(
                        URI.create("http://inventory.example.com")));
    }

    @Test
    void rejectsUserInfoAndQuery() {
        assertThrows(IllegalArgumentException.class,
                () -> ProviderUrlValidator.requireHttpsBaseUrl(
                        URI.create(
                                "https://user:pass@inventory.example.com")));
        assertThrows(IllegalArgumentException.class,
                () -> ProviderUrlValidator.requireHttpsBaseUrl(
                        URI.create(
                                "https://inventory.example.com?key=secret")));
    }
}
```

The sample validator checks URI shape, not a specific host allowlist. Add per-environment expected host/port checks and test `localhost`, IP literals, trailing dots, IDN/punycode, IPv6, alternate ports, and lookalike hosts.

### 21.2. Integration Tests Proving Credentials Are Never Misrouted

Use MockWebServer/WireMock or dedicated test HTTP servers:

```java
// Pseudocode: start two local mock servers on different ports.
inventoryServer.enqueue(response(200, "{\"available\":5}"));
billingServer.enqueue(response(200, "{\"invoiceId\":\"inv-42\"}"));

inventoryAdapter.findStock("SKU-42");
billingAdapter.createInvoice(command);

RecordedRequest inventory = inventoryServer.takeRequest();
RecordedRequest billing = billingServer.takeRequest();

assertNotNull(inventory.getHeader("Authorization"));
assertNull(inventory.getHeader("X-Partner-Key"));
assertNotNull(billing.getHeader("X-Partner-Key"));
assertNull(billing.getHeader("Authorization"));
```

This is pseudocode for a test harness; use fake credentials and assert exact sent headers/bodies. Add tests for wrong provider/base URL/redirects to prove keys never leave the trust boundary.

### 21.3. Testing Timeouts with a Controllable Server

A fake server can:

- Refuse TCP accepts or close sockets immediately.
- Accept connections but delay response headers.
- Send headers and then drip the body slowly.
- Send an oversized or unending response body.
- Return 429/503 with `Retry-After`.
- Redirect to a different host.

Assert the timeout phase, total elapsed time, retry attempts, cancellation, leased/pending pool counts after failure, and body/connection cleanup. Never rely solely on `assertThrows` to assume network resources were released.

### 21.4. Testing OAuth Token Refresh and Concurrent Calls

Have a fake authorization server return short-lived tokens; launch multiple concurrent requests:

- Only one refresh executes for the same cache key if single-flight is designed.
- Token caches are not shared across registrations/scopes/audiences/tenants.
- Tokens refresh ahead of expiry according to skew.
- `invalid_client` does not cause an infinite retry loop.
- Resource server 401 does not trigger continuous refreshes.
- The token endpoint is never called through the resource client carrying the bearer filter.
- No tokens/client secrets appear in captured logs/traces.

### 21.5. Testing mTLS

In the test environment, use synthetic CAs/certificates with dedicated lifecycles:

- The server accepts only the provider-specific client cert.
- The client rejects untrusted server certificates or hostname mismatches.
- Expired certificates produce clear TLS errors.
- New client certs work after rotation/SSLContext rebuild.
- The Inventory client never presents Shipping's certificate.

Never use production private keys in test fixtures and never enable trust-all just to make tests pass.

## 22. Classifying Errors by Provider and Phase

When calling multiple providers, generic exceptions like `ResourceAccessException` or `WebClientRequestException` are insufficient for retry/fallback decisions. Standardize error categories in the adapter:

| Category | Source | Example | Default Retry |
| --- | --- | --- | --- |
| `CONFIG_INVALID` | Startup/config | Invalid base URL, negative timeout | No |
| `SECRET_UNAVAILABLE` | Secret provider | Cannot read API key | Do not retry request indefinitely |
| `AUTH_TOKEN_FAILURE` | Authorization server | `invalid_client`, token endpoint timeout | Subtype-dependent; bounded |
| `ORIGIN_UNAUTHORIZED` | Provider API | 401 | Refresh once if matching expired-token contract |
| `ORIGIN_FORBIDDEN` | Provider API | 403 scope/permission | No by default |
| `PROXY_AUTH_FAILURE` | Forward proxy | 407 | Do not use origin token |
| `TLS_VALIDATION_FAILURE` | TLS layer | PKIX/hostname/mTLS | No |
| `POOL_ACQUIRE_TIMEOUT` | Client pool | Could not acquire connection | Only if budget remains and overload subsided |
| `CONNECT_TIMEOUT` | TCP connect | Provider/proxy unreachable | Bounded |
| `RESPONSE_TIMEOUT` | Provider/stream | Slow response | Per method/idempotency only |
| `UPSTREAM_5XX` | Provider/gateway | 502/503/504 | Possibly bounded |
| `RATE_LIMITED` | Provider | 429 + Retry-After | Per quota/deadline |
| `CONTRACT_VIOLATION` | JSON/domain mapping | Invalid timestamp/amount/enum | Do not retry blindly |
| `CALLER_CANCELLED` | Caller | Request no longer needed | No |
| `DEADLINE_EXCEEDED` | Operation budget | Total budget exhausted | No |

### 22.1. Error Responses Must Not Expose Internal Configuration

Never return to callers:

- Internal base URLs, token endpoints, proxy hosts, or sensitive credential references.
- Raw exception stack traces/messages from transport.
- API key/token/certificate details.
- Unsanitized response bodies from providers.

Map to stable problem codes/descriptions and include a validated correlation ID so operators can investigate. Logs may record provider aliases and error categories per policy, without dumping secrets.

### 22.2. Do Not Apply One Generic Fallback to All Providers

Inventory may use a read-only cache; Billing may need to decline payments when unreachable; Shipping may queue jobs durably. Fallbacks are **per-operation business decisions**, never automatically calling another host or returning fabricated data.

## 23. Runbook: A Provider Just Changed Its URL, Secret, or Certificate

When a new deployment spikes provider timeouts/401s/TLS failures:

1. **Identify provider and client bean:** which Inventory/Billing/Shipping adapter did the request traverse? Was the wrong `RestClient`/`WebClient` injected?
2. **Verify effective base URL:** scheme/host/port/path prefix, DNS, allowlist, and environment source.
3. **Check routes/redirects:** is the client following redirects, and did the final host change?
4. **Check timeout phase:** pool acquire, connect, TLS handshake, response, token acquisition, or overall deadline?
5. **Check auth type:** does API key, OAuth, Basic, or mTLS match the provider contract?
6. **Check secret version:** secret reference/version per replica; never print resolved values.
7. **Check OAuth registration:** token URI, client ID alias, scope, audience, expiry skew, and cache key.
8. **Check TLS:** client cert/truststore/hostname, expiry, issuer, and JDK/connector runtime.
9. **Check pool:** pending/leased counts, max connections, body cleanup, concurrency, and upstream quota.
10. **Check retry amplification:** attempts across application, HTTP connector, gateway/service mesh, and caller.
11. **Apply fix to the right provider:** update config/secret/client lifecycle; avoid changing global system properties.
12. **Run smoke tests:** success, bad credentials, timeout, redirect, TLS failure, and body cleanup.
13. **Canary rollout:** update a subset of replicas first; watch error categories, latency, pools, and secret version aliases.
14. **Verify completion:** all replicas run desired config; revoke old keys/certificates after the overlap window.

### 23.1. When a Base URL Changes

- Verify the new host is on the list approved by provider/security owners.
- Update allowlists, DNS/egress/proxy policies, and certificate trust/SANs.
- Check path prefixes, trailing slashes, redirects, and API versions.
- Never adopt a base URL from responses or user input.
- Run contract smoke tests against the new host before shifting all traffic.

### 23.2. When a Secret Rotates but 401s Persist

- Verify every replica received the new secret version.
- Verify the key matches the provider/environment/tenant.
- Check header name, audience, scope, issuer, and auth scheme.
- Confirm the provider activated the new key and the overlap window is still active.
- Never try credentials endlessly or log headers to "compare."
- If old tokens are cached, invalidate properly by registration; do not wipe the entire cache if multiple tenants/clients share it.

### 23.3. When mTLS Fails After Certificate Rotation

- Determine whether the TLS failure is on the client certificate or the server trust chain.
- Check expiry, SAN/hostname, issuer, chain, key usage, and client identity mapping.
- Verify the `SSLContext`/client reloaded the new certificate.
- Verify the provider trusts the new certificate.
- Never disable hostname verification or install trust-all as a temporary workaround.

## 24. Common Anti-Patterns

| Anti-Pattern | Consequence | Proper Approach |
| --- | --- | --- |
| One global base URL/client for all providers | Wrong host/credentials sent | Named clients + dedicated adapters |
| Hardcoded URLs in code | Hard to switch environments, requires rebuild | Externalized typed config |
| Secrets in URL/query/source | Leaks in logs/traces/repos | Secret provider + auth headers/TLS |
| Callers passing arbitrary base URLs | SSRF, credential forwarding | Allowlisted Provider IDs |
| One global timeout | Fast/slow providers disrupt each other | Per-provider/operation timeouts |
| Setting only connect timeout | Response/queue/overall can hang | Full timeout budget |
| Mutating timeouts on shared factories | Race between requests | Immutable clients, per-request budgets |
| Creating HTTP clients per request | No connection reuse, socket pressure | Reuse clients per lifecycle |
| Static token cache | Mixes scopes/audiences/tenants | Fully keyed cache |
| Calling token endpoint with resource client | Recursive auth | Dedicated token client |
| Attaching API key to every request | Cross-provider credential leak | Per-provider interceptor/filter |
| Auto-following redirects with credentials | Forwards secrets to another origin | Strict redirect policy |
| Trust-all certificates | MITM | Proper truststore/hostname validation |
| Blindly retrying POST after timeout | Duplicate payments/shipments | Idempotency keys/reconciliation |
| Retrying 401/403 infinitely | Auth storm | Classify, bounded refresh |
| One unbounded shared pool | One provider starves capacity | Per-provider pool/bulkhead |
| Logging entire config objects | Exposes secrets | Safe config projections |
| Startup calling all providers continuously | Restart loop on transient outage | Local validation + separate health checks |
| Treating HTTP 2xx as sole success check | Invalid JSON/domain data accepted | Contract validation |

## 25. Pre-Production Provider Configuration Checklist

1. **Ownership:** Are provider ID, business owner, and technical owner defined?
2. **Base URL:** Are absolute URI, HTTPS, host/port allowlist, API prefix, and redirect policy tested?
3. **URI building:** Are path segments/query values properly encoded without double-encoding?
4. **SSRF:** Are arbitrary caller destinations disallowed, with proper DNS/IP/redirect policies?
5. **Typed config:** Do URL/Duration/auth mode/pool/retry bind to strict types?
6. **Validation:** Do unknown auth types, bad URLs, or invalid timeouts fail startup?
7. **Isolation:** Does each provider have separate clients/adapters/connection pools when needed?
8. **Timeouts:** Are pool/connect/TLS/response/request/overall deadlines distinguished?
9. **Deadlines:** Do token acquisition/retries/backoff consume remaining budget?
10. **Authentication:** Do API key/Basic/OAuth/mTLS match provider contracts?
11. **OAuth:** Are registration, token URI, scope, audience, expiry skew, and cache keys right?
12. **mTLS:** Are `KeyManager`/`TrustManager`/hostname verification and certificate lifecycles right?
13. **Secrets:** Are secrets uncommitted, unlogged, referenced/versioned, with a rotation plan?
14. **Concurrency:** Is token refresh single-flight, pool/bulkhead bounded, with no shared mutable credentials?
15. **Retries:** Are method idempotency, body replayability, max attempts, jitter, and deadlines clear?
16. **Redirects:** Are cross-origin credential forwarding and HTTPS downgrades prevented?
17. **Observability:** Do provider/route/error-phase tags have bounded cardinality without raw URLs/headers/bodies?
18. **Lifecycle:** Are clients/pools/`SSLContext` closed/reloaded properly per application lifecycle?
19. **Tests:** Do mock providers verify base URLs/headers/timeouts/redirects/rotation?
20. **Rollout:** Are canary, rollback, provider health, and config drift monitoring ready?

## 26. Scenario Exercise

**Context:** Order Service integrates with three providers. Inventory uses OAuth client credentials, Billing uses an API key, and Shipping uses mTLS. After a deployment:

- Inventory returns 401 on some pods.
- Billing request timeouts rise from 500 ms to 8 seconds.
- Shipping handshakes fail after a certificate rotation.
- Some Billing requests leak `X-Partner-Key` in logs.
- Adapters currently inject a single shared `@Primary` `RestClient` bean.

**Questions:**

1. Why does one global `RestClient` increase the risk of misrouting credentials/base URLs?
2. Design the three provider properties and named clients.
3. Explain how to verify the effective base URL/host/path prefix per pod.
4. Distinguish connect timeout, response timeout, pool acquire timeout, and overall deadline.
5. Identify potential causes of 401 occurring only on certain Inventory pods.
6. Why could the Billing timeout spike come from pool/response timeout config rather than the API key?
7. When Shipping mTLS fails after rotation, how should certificates, trust chains, and `SSLContext` be checked?
8. How do you prevent `X-Partner-Key` from appearing in logs/traces?
9. If a Billing POST times out after the provider may have created an invoice, what must retries rely on?
10. Propose a test proving the client does not forward credentials across cross-origin redirects.

**Solution Guidance:**

- Split `InventoryRestClient`, `BillingRestClient`, and `ShippingWebClient`/JDK client and inject via explicit qualifiers/adapters; avoid `@Primary` as a default across providers.
- Inspect config sources/secret versions per replica, OAuth registration/scope/audience/token caches, and refresh synchronization to address pod-skewed 401s.
- Compare timeout/pool configs and measure each phase; API keys rarely explain 8-second response latency spikes when authentication succeeds.
- Inspect client cert expiry/chain/SAN/key usage, provider trust, and whether `SSLContext` was rebuilt/reloaded.
- Redact headers in app/wire logs/traces, allowlist event metadata, and test canary markers across all log sinks.
- POST retries require a stable idempotency key, provider support, and reconciliation; timeouts do not prove the provider did not process the request.
- Have a mock server return 302/307 to another host and assert neither API key nor `Authorization` arrives at the second server.

## 27. Summary

**Configuring HTTP clients per provider is how you keep each dependency's destination, identity, and resource budgets accurate.**

- **Base URLs** must come from typed, allowlisted configuration; URI builders and redirect policies must preserve paths and trust boundaries.
- **Timeouts** must be separated into pool, connect, TLS, response, and overall deadlines. Retries consume remaining budget instead of resetting clocks.
- **Authentication** is a per-provider policy: API keys, Basic, OAuth 2.0 client credentials, and mTLS have distinct lifecycles. Origin credentials, proxy credentials, and TLS identities must never be mixed.
- **Secret management** requires secret references, access control, rotation, proper token cache keys, and certificate lifecycles. Never hardcode or log resolved secrets.
- **Isolation** includes named adapters, dedicated clients/connection pools, bulkheads, and circuit breakers per dependency.
- **Retries** must depend on error categories, method idempotency, body replayability, idempotency keys, and provider contracts.
- **Validation and observability** must detect config drift, timeout phases, auth failures, and contract errors without exposing credentials.
- **Testing/rollout** must prove real requests hit the right hosts, carry the right identities, obey deadlines, never forward secrets across redirects, and clean up resources.

In the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, an integration layer is reliable when each provider has **a clear configuration, a properly scoped identity, a bounded deadline, and an adapter enforcing the contract**. This organization allows changing one partner's URL, credential, timeout, or certificate without unintended impact on other integrations.
