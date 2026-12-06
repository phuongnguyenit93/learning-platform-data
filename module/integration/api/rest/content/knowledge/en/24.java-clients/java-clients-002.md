# Initializing Shared Clients and Managing Resource Lifecycles

## 1. Problem: a single HTTP request should not spin up a new connection system

A Java application calls an inventory REST API thousands of times per minute. If every call creates a new HTTP client, opens a connection, and discards the object without managing its lifecycle, the system can increase TLS handshake overhead, DNS lookups, sockets, threads, buffers, and wait times. Conversely, creating **one shared client** while forgetting to close streaming response bodies can still hold connections open and exhaust the pool. Both manifest as timeout errors even when the target server is healthy.

```mermaid
flowchart LR
    A[Business request 1] --> C[Shared HTTP client]
    B[Business request 2] --> C
    D[Business request N] --> C
    C --> P[Connection pool / transport]
    P --> S[External REST API]
    C --> R[Response body]
    R --> X[Drain or close stream]
    X --> P
```

This lesson belongs to the **Java Clients** chapter of the **INTEGRATION_API_REST** module, focusing on REST design by resource, URI, HTTP method/status, data contracts, pagination, caching, idempotency, authentication, authorization, errors, and API testing with Java/Spring. Here we focus on **HTTP client lifecycle**, not just the syntax for sending `GET` or `POST`.

**Objectives:** choose the right lifetime scope for HTTP clients, pools, and executors; separate shared transport from per-request credentials; close bodies/streams properly; configure timeouts, TLS, and controlled retries; and test to detect connection leaks and resource exhaustion.

### 1.1. Three lifecycles that must not be conflated

| Resource | Typical lifetime scope | What must be guaranteed |
| --- | --- | --- |
| **Client/transport** (`HttpClient`, `RestClient`, `WebClient`) | Configured once and reused per service/upstream | Shared with proper configuration, never created per request |
| **Connection pool and executor** | Matches application or specific integration lifecycle | Bounded and released when the owner stops |
| **Single request/response** | From sending until body reception/processing completes | Read/close body, never hold unbounded streams or subscriptions |

**Sharing a client does not mean sharing user state.** `Authorization`, cookies, tenant, correlation ID, and request-specific headers must not be mistakenly stored as defaults on a singleton if they vary per caller.

## 2. Why creating a client per request is an anti-pattern

An example that should not be repeated inside a service:

```java
// Anti-pattern: executed on every business request.
HttpClient client = HttpClient.newBuilder().build();
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://inventory.example.test/api/items/sku-7"))
    .GET().build();
HttpResponse<String> response =
    client.send(request, HttpResponse.BodyHandlers.ofString());
```

This snippet **can work** in a one-off example, but placing it on a hot path is a poor lifecycle decision. The new client cannot fully reuse connections from the previous client; if each instance has its own pool/executor, connection and thread counts can grow with request rate.

Recommended approach:

Create the client per **upstream/configuration** at startup, reuse it across requests, attach headers/credentials per call, close response bodies properly, and shut down resources **that you own**. Pooling, idle eviction, and shutdown APIs **depend on the implementation/version**—do not infer them from the name `RestClient` or `WebClient`.

## 3. Java `java.net.http.HttpClient`: create once, send many times

Java 11+ provides `java.net.http.HttpClient`; this example uses **JDK 17**. The client instance is designed for reuse, is thread-safe across concurrent calls, owns transport settings, and manages internal connections.

```java
package example.clients;

import java.net.http.HttpClient;
import java.time.Duration;

public final class InventoryHttpTransport {
    private final HttpClient client;

    public InventoryHttpTransport() {
        this.client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .version(HttpClient.Version.HTTP_2)
            .build();
    }

    public HttpClient client() {
        return client; // Shared across many requests.
    }
}
```

`connectTimeout` limits establishing a new connection, **not** the entire request time budget. Depending on the server and network conditions, the client may negotiate HTTP/2 or use HTTP/1.1; `version(HTTP_2)` is a **preference**, not a contract that every upstream supports HTTP/2.

### 3.1. Per-request timeout and response status

```java
package example.clients;

import java.io.IOException;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;

public final class InventoryGateway {
    private final HttpClient client;

    public InventoryGateway(HttpClient client) {
        this.client = client;
    }

    public String getInventory() throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://inventory.example.test/api/items/sku-7"))
            .timeout(Duration.ofSeconds(4))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() == 404) {
            throw new IllegalArgumentException("Item not found");
        }
        if (response.statusCode() != 200) {
            throw new IOException(
                "Inventory HTTP status: " + response.statusCode());
        }
        return response.body();
    }
}
```

`BodyHandlers.ofString()` receives and buffers the body into a `String`, which is convenient for **small, size-bounded** payloads. Do not use it to download multi-gigabyte files. This illustrates HTTP and lifecycle; a real application should parse JSON into a validated DTO, handle `401/403/429/503` explicitly, and cap response size.

### 3.2. Response streams must be closed

When a response is returned as an `InputStream`, **the caller owns the stream** and must close it, even when the status is non-2xx:

```java
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://files.example.test/api/files/f-204/download"))
    .timeout(Duration.ofSeconds(30))
    .GET().build();

HttpResponse<java.io.InputStream> response =
    client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        throw new IOException(
            "Download failed, status=" + response.statusCode());
    }
    body.transferTo(targetOutputStream);
}
```

`targetOutputStream` in this example is supplied by the caller and **the caller manages its lifecycle**; do not close it implicitly when you only intend to finish reading the HTTP body. `try-with-resources` ensures the stream from the HTTP response is closed on both success and error paths. If the body is not read/closed, the connection may not be reusable and may hold resources longer than necessary.

For large files, use streaming or `BodyHandlers.ofFile(...)` according to your file-writing policy; verify permissions and content, prevent path traversal, bound total bytes, and handle partial files on error. `send()` returning 200 does not prove the receiver has read the entire file.

### 3.3. Java HttpClient lifecycle differs across JDKs

On **JDK 17**, `java.net.http.HttpClient` does not yet have a `close()`/`shutdown()` API for applications to invoke directly like closeable clients. Lifecycle design must therefore match the **actual runtime JDK**; newer JDKs added lifecycle management APIs, so do not copy a `client.close()` call into Java 17 code and assume it will compile.

If `HttpClient.Builder.executor(...)` is configured with a custom `ExecutorService`, the application **owns that executor** and must `shutdown()`/await termination at the appropriate lifecycle shutdown hook. Do not create `newFixedThreadPool` per API call or leave it alive after the application stops.

### 3.4. Synchronous vs. asynchronous does not change client ownership

```java
java.util.concurrent.CompletableFuture<HttpResponse<String>> future =
    client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

future.thenAccept(response -> {
    // Check status, parse data, and record errors per contract.
});
```

`sendAsync` keeps the calling thread from blocking for the result, but still uses **the same client/transport**. Handle errors via `exceptionally`/`handle` or full composition; never fire-and-forget a future. Canceling a future does not mean canceling side effects already started on the target server.

## 4. Spring `RestClient`: singleton facade, request factory decides transport

Starting with **Spring Framework 6.1 / Spring Boot 3.2+**, `RestClient` provides a fluent **synchronous** HTTP API. It fits when business services are blocking (e.g., JPA/JDBC) yet require clear HTTP contracts. `RestClient` is normally **built once and reused**; never call `RestClient.create()` inside each controller invocation.

**Technical note:** `RestClient` is an abstraction layer. Socket creation, pooling, timeouts, and shutdown depend on the underlying `ClientHttpRequestFactory`: JDK HttpClient, Apache HttpComponents, simple factory, etc. If you want a specific transport, configure it **explicitly** rather than guessing what Spring auto-selects from the classpath.

### 4.1. Spring configuration for a stable upstream

Example using Spring Boot 3.2+, JDK 17, and the JDK request factory:

```java
package example.catalog;

import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class CatalogClientConfiguration {

    @Bean
    HttpClient catalogHttpTransport() {
        return HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
    }

    @Bean
    RestClient catalogRestClient(
            RestClient.Builder builder,
            HttpClient catalogHttpTransport,
            @Value("${integrations.catalog.base-url}") String baseUrl) {

        var factory = new JdkClientHttpRequestFactory(catalogHttpTransport);
        factory.setReadTimeout(Duration.ofSeconds(4));
        return builder.baseUrl(baseUrl)
            .requestFactory(factory)
            .build();
    }
}
```

Externalized configuration example:

```yaml
integrations:
  catalog:
    base-url: https://catalog.example.test
```

The builder provided by Spring Boot can retain observability and converters; the built bean is shared. Check timeout APIs against your **actual Spring version**; connect timeout is not a business deadline.

### 4.2. Authentication data belongs to a request, not the singleton

```java
package example.catalog;

import org.springframework.http.HttpHeaders;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

record CatalogItem(String sku, int available) {}

@Service
public class CatalogGateway {
    private final RestClient client;

    public CatalogGateway(RestClient catalogRestClient) {
        this.client = catalogRestClient;
    }

    public CatalogItem get(String sku, String accessToken) {
        CatalogItem item = client.get()
            .uri("/api/items/{sku}", sku)
            .headers(headers -> headers.setBearerAuth(accessToken))
            .header(HttpHeaders.ACCEPT, "application/json")
            .retrieve()
            .body(CatalogItem.class);
        if (item == null) {
            throw new IllegalStateException(
                "Catalog returned no item representation");
        }
        return item;
    }
}
```

The client is shared, while the request builder and headers belong to **each call**. Never `mutate` a shared client to set a default per-user `Authorization`; user A's token can leak to user B. With OAuth2, prefer an appropriate authorized-client manager.

`retrieve().body(...)` parses DTOs via message converters and normally lets the framework close the response. When working with **low-level streams**, respect the callback/ownership scope and never let a response live indefinitely.

### 4.3. Handling distinct statuses

With `RestClient.retrieve()`, `4xx/5xx` errors are normally converted by default into `RestClientResponseException` (configurable via status handlers); the application should map errors according to contract rather than returning `500` for every upstream `404`.

`200` requires parsing/validating a DTO; `204` has no body to read. `401/403` require checking credentials/permissions; `404` may mean a non-existent resource; `409/412` indicate business/version conflicts. For `429/503`, retry only finitely per contract and `Retry-After`; `502/504` or a socket timeout on a POST with side effects may leave an **uncertain outcome**.

Some services return `application/problem+json`; the client should extract stable `type`, `status`, `code` fields and cap error body length. Never log raw error payloads containing personal data, access tokens, or secret content.

## 5. Spring `WebClient`: shared facade, managing the Reactor Netty pool

`WebClient` supports a non-blocking HTTP client via `Mono`/`Flux`; it works in **Spring WebFlux as well as Spring MVC**. A built WebClient instance is normally immutable and reusable. Creating a new `WebClient` per item in a `Flux` yields no benefit; it can bloat configurations, connectors, or transports if created anew alongside it.

### 5.1. Default WebClient bean

```java
package example.inventory;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class InventoryWebClientConfiguration {

    @Bean
    WebClient inventoryWebClient(
            WebClient.Builder builder,
            @Value("${integrations.inventory.base-url}") String baseUrl) {

        return builder.baseUrl(baseUrl)
            .build();
    }
}
```

In a Spring Boot application, prefer the **framework-configured builder** to preserve necessary customizers, codecs, and observability. The client above uses the shared connector/resources per global configuration; do not assume every `WebClient` gets a fresh pool. If the application configures a custom connector, the creator must decide **who owns and disposes** connection provider/event-loop resources.

### 5.2. Example without blocking the event loop

```java
package example.inventory;

import java.time.Duration;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record InventoryItem(String sku, int available) {}

@Service
public class InventoryGateway {
    private final WebClient client;

    public InventoryGateway(WebClient inventoryWebClient) {
        this.client = inventoryWebClient;
    }

    public Mono<InventoryItem> get(String sku, String token) {
        return client.get()
            .uri("/api/inventory/{sku}", sku)
            .headers(h -> h.setBearerAuth(token))
            .retrieve()
            .bodyToMono(InventoryItem.class)
            .timeout(Duration.ofSeconds(5));
    }
}
```

In a WebFlux request pipeline, **return/compose the `Mono`**; do not call `.block()` on the event loop or manually call `.subscribe()` and ignore errors. With `retrieve().bodyToMono(...)`, WebClient manages consuming/releasing the response body on normal flows. If using `exchangeToMono`/`exchangeToFlux`, handle the body in every branch; if the stream is canceled, measure/verify cancellation, cleanup, and committed HTTP state.

### 5.3. When a dedicated pool is needed for an upstream

With Reactor Netty, a dedicated `ConnectionProvider` can be configured for concurrency needs and queue bounds:

```java
package example.inventory;

import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
public class InventoryPoolConfiguration {
    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryConnectionProvider() {
        return ConnectionProvider.builder("inventory")
            .maxConnections(80)
            .pendingAcquireMaxCount(120)
            .pendingAcquireTimeout(Duration.ofSeconds(2))
            .build();
    }

    @Bean
    WebClient pooledInventoryClient(
            WebClient.Builder builder,
            ConnectionProvider inventoryConnectionProvider,
            @Value("${integrations.inventory.base-url}") String baseUrl) {

        HttpClient transport = HttpClient.create(inventoryConnectionProvider)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
            .responseTimeout(Duration.ofSeconds(4));

        return builder.baseUrl(baseUrl)
            .clientConnector(new ReactorClientHttpConnector(transport))
            .build();
    }
}
```

The limits `80` and `120` are **illustrative assumptions** that must be tuned to downstream capacity. `ConnectionProvider` here is owned by Spring as a bean and disposed when the context closes; Reactor Netty's global event-loop resources have a **different** lifecycle and must not be disposed mid-run while other clients still use them. If creating custom `LoopResources`/connectors, register corresponding shutdown hooks. Verify TLS, proxy, tracing, and metrics settings when overriding Spring Boot's auto-configured connector.

Never grow pools unboundedly when downstream is slow; use bounded pools/queues, timeouts, and bulkheads.

The two configurations `inventoryWebClient` and `pooledInventoryClient` above are **alternative options**; do not register both and inject `WebClient` by type without appropriate `@Qualifier`/`@Primary`.

## 6. Security when reusing HTTP clients

### 6.1. Share transport, isolate identity

A shared HTTP client can serve requests belonging to different users/tenants **provided** authentication and authorization are attached per request and do not leak through mutable singleton state. Distinguish:

- **Stable upstream configuration**: `baseUrl`, TLS trust, proxy, timeouts, tracing, and redirect policy. These can belong to the shared bean.
- **Per-call data**: access token, tenant context, correlation ID, conditional headers, and idempotency key. These must be determined **per request**.
- **Connection-layer identity**: mTLS client certificates, proxy authentication, cookie jars, or separate transport security policies. If tenants require distinct certificates/trust/identities, **do not** carelessly share one client/pool across incompatible policies.

Incorrect example:

```java
// Anti-pattern: a singleton mutated when another user calls concurrently.
this.sharedToken = accessTokenFromCurrentUser;
// A subsequent request may mistakenly use the previous request's token.
```

Never use `defaultCookie` or an interceptor with an instance variable holding the "current user". With Java HttpClient, client-level `CookieHandler`/`Authenticator` may hold state; evaluate sharing scope per application. With WebClient, passing context through reactive flows must rely on proper mechanisms (e.g., Reactor Context/authorized-client manager), not servlet ThreadLocal.

### 6.2. TLS, redirects, and SSRF

- Use **HTTPS** and verify hostnames/certificates per trust policy. Never disable certificate validation or use trust-all TLS in production to fix connection errors.
- Avoid automatically following redirects to another host when requests carry bearer tokens/API keys; check credential forwarding to redirect targets and specific client policies.
- `baseUrl` should come from **trusted configuration**, with path/query variables encoded via URI builders. Never let user-supplied URL parameters turn an internal client into a tool calling metadata services or private networks (**SSRF**).
- Never log raw `Authorization`, cookies, API keys, or signed URLs. On TLS errors, log safe host/error types and correlation IDs, never credentials.
- When rotating secrets/certificates operationally, check the TLS client's hot-reload capability. A singleton may need **controlled replacement** if trust/key material does not auto-update, closing the old client's resources once no in-flight requests remain.

Sharing a client **does not grant permission to read resources**: the target server still checks tokens, scopes, and object-level authorization; a `200` from upstream also does not replace the current service checking whether it is allowed to forward that data to the caller.

### 6.3. Memory limits and error responses

Do not let the client automatically load entire error bodies or large responses onto the heap when the target server returns hundreds of megabytes. Cap `maxInMemorySize`/codec buffers in WebClient where appropriate; stream large files, limit bytes, and ensure cleanup on parse failure. The `Content-Length` response header may be missing or wrong; never rely on it alone to enforce quotas.

## 7. Timeouts, retries, and connection state

A healthy HTTP client needs bounds at **every possible waiting point**:

| Limit | Operational question |
| --- | --- |
| Pool acquire timeout | How long to wait for an idle connection? |
| Connect timeout | How long to establish a TCP/TLS connection? |
| Response/read timeout | How long to wait for the server to return results/bytes? |
| Overall business deadline | Maximum time for the entire call, retry, and processing step? |
| Max connections/pending requests | When the target is overloaded, is the queue bounded? |
| Idle/max lifetime | How are old or invalid connections replaced? |

Timeout APIs **are not synonymous**. For instance, a `Mono` timeout may bound time to a signal or between signals depending on the operator; streaming a request body can still drag on. With Java HttpClient and `BodyHandlers.ofInputStream`, receiving headers and returning the stream does not guarantee the caller finishes reading the body within a deadline. Design a deadline for **the entire work** at the business layer.

### 7.1. Retries must be separated from pooling

Pooling enables transport reuse; it does not resolve **outcome ambiguity** of an already-sent request. Suppose a client sends:

```http
POST /api/payments HTTP/1.1
Idempotency-Key: opaque-intent-789
Content-Type: application/json

{"orderId":"ord-789","amountMinor":125000,"currency":"VND"}
```

The socket closes after the server commits but before the client receives the response: **never conclude the payment failed**. The client may retry with the **same key and payload** if the server has a durable idempotency contract, or query operation/status; never issue a new charge with a different key.

Principles:

1. Use a finite retry budget/deadline, exponential backoff, and jitter; on `429`/`503`, consider `Retry-After`.
2. Retry only methods/operations **permitted** by contract; `GET` is usually safer than POST with side effects, though GET also needs load limits.
3. Never retry `401`, `403`, `409`, `412` as transient timeouts; fix credentials, permissions, or business conflicts.
4. For `POST`, retry only with a concrete idempotency guarantee and **preserve the key/payload**. Never assume the HTTP client/framework automatically prevents double charges.
5. Track retry/replay/timeout rates alongside operation IDs and never mask failures by "retrying forever until success".

### 7.2. Never close a shared client because one request failed

If one request returns `500`, times out, or is canceled, never `close()` the entire HTTP client or dispose the connection provider serving other requests. Request failures are handled at request scope; broken transports require pool eviction/reconnect mechanisms. Close the entire pool only during **owner shutdown/reconfiguration** or planned client replacement.

### 7.3. DNS, keep-alive, and pooling

Reused connections may point to stale IPs when an upstream changes DNS/load balancers. Pool policies, connection max-age/idle eviction, DNS resolvers, and service discovery infrastructure determine how quickly traffic shifts to new endpoints. Never disable keep-alive to "fix" a DNS issue without measuring the root cause; likewise, never grow connections unboundedly when 503 errors appear.

## 8. Observability and proper lifecycle shutdown

Monitor **active/idle/pending connections**, pool acquire latency, p95/p99 HTTP latency, statuses, timeouts/retries/cancellations, bytes, thread/socket counts, and event-loop lag (if applicable). Trace correlation IDs, idempotency replays, and JSON parse errors; metric labels should use only route template/service/status—**never** tokens, user/order IDs, or high-cardinality URLs.

### 8.1. Whoever owns it closes it

| Case | Appropriate lifecycle |
| --- | --- |
| Shared JDK 17 `HttpClient` | Do not create per request; manage custom executors separately, understand JDK closing API limits |
| Custom Apache `CloseableHttpClient` | Close when the owning component/context stops; if a Spring bean, declare appropriate destroy method |
| Dedicated Reactor Netty `ConnectionProvider` | `dispose()` when the application/integration no longer uses it |
| Reactor Netty global resources | Let the application/context lifecycle manager handle it; never dispose prematurely |
| Response `InputStream` | `try-with-resources` upon completion or error |
| Reactive subscription/stream | Ensure complete/error/cancel cleanup; never leave orphaned subscriptions |

In Spring, **a singleton bean does not imply all associated resources are automatically released properly**: for clients with `close()`/`dispose()` and self-owned resources, register `@Bean(destroyMethod = "...")`, `DisposableBean`, or an equivalent shutdown hook with **exactly one owner**. On graceful shutdown, stop accepting new work, allow in-flight requests to finish within a bound, and only then clean up pools/executors.

## 9. Testing Java client lifecycle and contracts

### 9.1. Testing one shared `RestClient` with per-request tokens

`MockRestServiceServer` verifies requests/responses without calling the Internet. The test below uses `CatalogGateway` from section 4; **one gateway and one client** perform two requests with two different tokens:

```java
package example.catalog;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class CatalogGatewayTest {
    @Test
    void oneClientDoesNotLeakAuthorizationBetweenCalls() {
        RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://catalog.example.test");
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

        for (String token : new String[]{"token-A", "token-B"}) {
            server.expect(requestTo(
                    "https://catalog.example.test/api/items/sku-7"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + token))
                .andRespond(withSuccess(
                    "{\"sku\":\"sku-7\",\"available\":3}",
                    MediaType.APPLICATION_JSON));
        }

        CatalogGateway gateway = new CatalogGateway(builder.build());
        assertEquals(3, gateway.get("sku-7", "token-A").available());
        assertEquals(3, gateway.get("sku-7", "token-B").available());
        server.verify();
    }
}
```

This test proves headers are set **per call**, not that pooling works: the mock opens no real sockets. With Spring Security, also test OAuth token managers, audiences, and unauthorized paths.

### 9.2. Integration/load tests to run beyond mocks

| Test | What to prove |
| --- | --- |
| 100–500 concurrent requests to a stub HTTP server | No client/pool created per request; connections/threads do not grow unboundedly |
| `200` response with slow/mid-stream canceled body | Streams/subscriptions are cleaned up; pool recovers |
| Upstream returns `404`, `429`, `503`, or closes socket abruptly | Statuses mapped accurately; failed requests do not close the shared client |
| Target server delays accept or response | Connect/read/total deadlines hold; pending pool is bounded |
| POST retry after stub commits then drops response | Same idempotency key; does not cause two side effects |
| Two tenants calling the same shared transport | No mixing of tokens/cookies/tenants or responses |
| Application shutdown during file download | Graceful deadline enforced and app-owned streams, executors, pools released |

Tests can use WireMock/MockWebServer or a local stub HTTP server and collect metrics from the connection provider. A simple HTTP test asserting only `200` status **is not enough** to detect connection leaks; measure active/idle/pending connections after load cycles complete.

## 10. Exercise and checklist

**Scenario:** `OrderService` calls `InventoryService` 300 times/second. The current code creates `HttpClient.newHttpClient()` on every call and reads the body with `BodyHandlers.ofInputStream()` without closing the stream on `404`. Meanwhile, a singleton `WebClient` has user A's token set in default headers while serving multiple tenants.

**Tasks:** (1) identify three lifecycle/security bugs; (2) propose shared bean/configuration definitions; (3) choose closing scopes for streams and pools; (4) describe how to test when upstream closes sockets and when two users call concurrently.

**Solution guide:** turn the client into a per-upstream bean with proper timeouts and pool limits; use `try-with-resources` to close `InputStream` on both 2xx and non-2xx paths; pass tokens **per request** or via trusted OAuth client context; dispose pools only on owner shutdown. Load-test with connection metrics, 404/timeout cleanup, and two independent tokens; never use unbounded retries to mask socket leaks.

**Quick checklist:** shared client without shared credentials; finite timeouts and pending queues; safe HTTPS/redirect policies; read/close response bodies; retries grounded in HTTP semantics and idempotency; clear owner for executor/pool lifecycles; monitoring and real fault testing.

## 11. Conclusion

**Initializing an HTTP client once and reusing it** generally reduces connection overhead, but is only safe when separating **client/transport**, **pool/executor**, and **response body**. In Java/Spring, choose management strategies matching the specific implementation and JDK, attach authentication per request, close streams promptly, and shut down only resources you own. Pooling does not replace controlled retries, idempotency, or REST API authorization.
