# Why You Should Reuse Clients and Connections Instead of Creating Them Per Request

## 1. The problem: a new request does not necessarily require a new HTTP client

In the **Connections and Pooling** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, designing a reliable HTTP client requires attention to both the request content and the lifecycle of network resources. An application might call the same Catalog service hundreds of times per second. If it creates a new `HttpClient`, `CloseableHttpClient`, `OkHttpClient`, or `WebClient` on every call, the application repeatedly pays the cost of configuration, pool creation, TCP/TLS setup, and resource management that could otherwise be shared.

A new HTTPS request may require:

1. DNS resolution to find the target address, depending on caching and the network path.
2. Establishing a TCP connection.
3. TLS negotiation, certificate verification, and potentially ALPN negotiation.
4. Executing the HTTP request and receiving the response.
5. Reading or closing the response body.
6. Keeping the connection in a reusable state, or closing it when it is no longer suitable.

When a client is reused, the connection pool can retain eligible connections for subsequent requests to reuse. With HTTP/2, a single connection can even serve multiple concurrent streams. The application saves handshake time, reduces new socket creation, lowers CPU usage, and limits pressure on the upstream.

**Reusing a client does not mean every request is guaranteed to use the same socket.** A shared client provides the opportunity to reuse the pool and configuration. Whether a connection can actually be reused depends on host/port, proxy, TLS, HTTP version, keep-alive policy, connection state, response body handling, pool limits, and server behavior.

### 1.1. An illustrative scenario

Suppose a service processes 100 business requests per second. Each request must call Catalog over HTTPS:

| Organization approach | What typically happens | Impact |
| --- | --- | --- |
| Creating a new HTTP client per request | Many independent clients/pools, difficult to leverage connection reuse | Increases handshakes, sockets, memory, and initialization overhead |
| One shared client configured for Catalog | Requests can share the pool/dispatcher/transport | Increases reuse likelihood, reduces connection overhead |
| One shared client for all upstreams without separating policies | May mix timeouts, auth, proxy, TLS, or pool settings | Hard to isolate incidents and control credentials |
| One shared client per upstream or compatible policy | Each destination has clear configuration, reusing resources within an appropriate scope | Balances performance, security, and operability |

What needs to be optimized is **aligning the client and connection lifecycle with the application lifecycle**, while separating target systems that have different policies.

## 2. Distinguishing client, request, connection, and connection pool

These concepts are often used interchangeably, yet they represent different layers:

| Component | Role | Typical lifecycle |
| --- | --- | --- |
| HTTP client | Configures transport, executor/dispatcher, connection pool, interceptors, and policies | Per application or per upstream/policy |
| Request | Describes an HTTP operation: method, URI, headers, body | Per invocation |
| Call/exchange | Executes the request and handles follow-ups/response | Per logical operation or per network exchange |
| Connection | TCP/TLS channel to a route | Can serve multiple sequential requests |
| Connection pool | Holds and allocates reusable connections | Tied to the client/manager lifecycle |
| Response body | Response payload, potentially a stream | Per response; must be consumed or closed |
| Retry attempt | A retry execution upon error or as permitted by policy | Per logical operation |

~~~mermaid
flowchart TD
    A["Application / Service"] --> B["Shared HTTP client"]
    B --> C["Connection pool"]
    A --> D["Request 1"]
    A --> E["Request 2"]
    A --> F["Request N"]
    D --> G["Lease connection"]
    E --> G
    F --> H["Wait for slot or use another connection"]
    G --> I["TCP/TLS connection"]
    H --> I
    I --> J["HTTP request/response exchange"]
    J --> K["Consume or close response body"]
    K --> L["Release connection back to pool if still reusable"]
~~~

An HTTP client does not typically correspond to a single connection. One client can manage multiple connections to multiple routes. One connection can be reused across multiple exchanges. With HTTP/2, multiple request streams can run concurrently over a single connection, within protocol and transport limits.

### 2.1. A connection pool is not a response cache

- **Connection pool** stores connections for sending subsequent requests.
- **HTTP response cache** stores response representations so data can be returned without a network call according to HTTP caching rules.
- **Application cache** stores business data by key/TTL defined by the application.

Having a connection pool does not mean a GET returns stale data; it still sends a new HTTP request over an existing connection. Only a response cache can return a representation without sending a network request, if cache policy permits.

### 2.2. HTTP-layer keep-alive vs. TCP keepalive

HTTP persistent connections allow reusing a connection after the previous response finishes properly and the server permits it. Headers such as `Connection: close` can instruct not keeping the connection under HTTP/1.1 semantics.

TCP keepalive is an OS-level TCP probing mechanism that helps detect certain unresponsive peers. It does not replace HTTP keep-alive, connection TTL, idle timeout, or the pool's stale connection validation.

## 3. Costs of creating clients and connections per request

### 3.1. Connection establishment cost

An HTTPS request may require DNS, TCP, and TLS. When opening new connections frequently:

- Adds round trips before sending business data.
- Increases CPU usage for TLS handshakes and certificate verification.
- Creates many sockets and file descriptors.
- Increases connection counts at proxies, load balancers, and upstreams.
- Can hit ephemeral port limits, NAT table limits, or connection quotas.
- Causes latency to fluctuate more sharply when the network is slow or the upstream is under heavy load.

Connection reuse eliminates most establishment costs **when the connection is still valid and permitted to be reused**. It does not eliminate request processing time, body transmission time, or server latency.

### 3.2. Cost of creating a new client

Beyond the connection itself, each new client may create or own:

- Its own connection pool.
- Its own executor or dispatcher.
- Threads, schedulers, or eviction tasks depending on the implementation.
- Cache, cookie store, or interceptor state.
- TLS/proxy configuration and DNS-related state.
- Buffers, metrics hooks, and configuration object graphs.

If every request creates a new client, the pools do not share connections with one another. For example, 100 concurrent requests creating 100 clients can lead to 100 small pools instead of one bounded, centrally observable pool.

Not every library spawns threads immediately in its constructor, but each independent client still increases the number of managed objects and can increase resource usage once utilized.

### 3.3. Impact on the upstream

The server/proxy must also handle:

- TCP accept and socket lifecycle.
- TLS handshakes and session management.
- Connection tracking, NAT, and firewall state.
- Rate and concurrency limits.
- Logs and metrics for connect/disconnect events.

Continuously creating new connections increases load on both client and server. Connection pooling reduces churn and stabilizes load when requests repeatedly target the same upstream.

## 4. Reusing clients at the right scope

The common pattern is to create the client at application startup, reuse it across calls, and release resources at application shutdown.

~~~mermaid
flowchart LR
    A["Application startup"] --> B["Create Catalog client"]
    A --> C["Create Billing client"]
    B --> D["Catalog pool"]
    C --> E["Billing pool"]
    F["Multiple Catalog requests"] --> B
    G["Multiple Billing requests"] --> C
    D --> H["Eligible connections to Catalog"]
    E --> I["Eligible connections to Billing"]
    J["Application shutdown"] --> K["Stop new requests"]
    K --> L["Close bodies / cancel active calls"]
    L --> M["Close clients and pools by owner"]
~~~

### 4.1. One client per upstream or compatible policy

You do not necessarily need a single client for the entire application. Choose clients according to a set of configurations that can be safely shared:

- Base URL/host and proxy route.
- TLS truststore, mTLS identity, and hostname policy.
- Authentication audience/credential policy.
- Timeout and retry semantics.
- Connection pool limits and idle/TTL policy.
- Cookie jar, cache, and interceptor state.
- HTTP version and connector.

If Catalog and Billing have different token audiences, you should not attach a global interceptor that automatically injects the token into every host. Create separate clients or ensure the request interceptor verifies the exact destination and credential before sending.

### 4.2. A shared client does not mean shared mutable state

A client can be designed for concurrent use, but per-user or per-request data must never be placed into global mutable variables.

Do not store the following values in mutable fields on a singleton client:

- Access token from the request just processed.
- Current tenant ID or user ID.
- Correlation ID of the current request.
- Idempotency key of another operation.
- A request body or response body currently being read.

Those values must be passed per request or via a safe, explicitly scoped context.

### 4.3. Application-scoped singletons, not an absolute singleton

An application can have multiple singleton clients:

| Bean/client | Scope | Reason |
| --- | --- | --- |
| `catalogHttpClient` | Catalog | Catalog's token, base URL, timeouts, and pool |
| `billingHttpClient` | Billing | Dedicated TLS/auth/timeouts for Billing |
| `shippingHttpClient` | Shipping | Dedicated rate limit, retry, and connection quota |
| `internalHttpClient` | Internal API | Internal network proxy/DNS/trust policy |

Each client is reused within its policy scope. Do not force all systems to share a single pool if sharing sacrifices fault isolation or security boundaries.

## 5. Response bodies must be closed so connections return to the pool

Client reuse is only effective when the previous response is handled properly. An unclosed response body can keep a connection in the leased state or prevent the transport from reusing the socket as intended.

### 5.1. Wrong example: receiving a response and neglecting the body

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() != 200) {
    throw new IllegalStateException("Unexpected status");
}
// Stream has not been read or closed.
~~~

In the example above, the response holds an `InputStream`, but the error-status branch throws an exception without closing the stream. This can hold onto resources or prevent the exchange/connection from being released promptly.

### 5.2. Correct example: try-with-resources

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        // Only read the error body within a bounded limit if truly needed.
        throw new IllegalStateException(
                "Unexpected HTTP status " + response.statusCode());
    }

    byte[] content = body.readNBytes(64 * 1024);
    process(content);
}
~~~

The example above caps data read into an array at 64 KiB; if the body can be larger, stream it to a file or consumer with an explicit byte/time budget. Closing a stream early may cause the connection to be discarded rather than reused, which is still far better than holding resources indefinitely.

For `String`/`byte[]` response bodies already completely collected by the BodyHandler, there is no caller-owned `InputStream`. However, payload size limits must still be enforced at the appropriate layer to avoid oversized buffers.

### 5.3. Close the body on every branch

Use `try-with-resources` for `Response`, `CloseableHttpResponse`, `InputStream`, or `Stream<String>` whenever the API requires it. In a reactive stack, consume or cancel the publisher following its lifecycle. Do not close the body only on the success branch; HTTP 4xx/5xx paths, decode errors, and cancellation must all be checked.

## 6. JDK HttpClient: create once and reuse

`java.net.http.HttpClient` is designed to send multiple requests and manage connection reuse. Create the instance during service initialization instead of creating a new one inside each method.

### 6.1. Example of creating a shared client

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

public final class CatalogTransport {
    private final HttpClient client;

    public CatalogTransport() {
        this.client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .version(HttpClient.Version.HTTP_2)
                .build();
    }

    public HttpClient client() {
        return client;
    }
}
~~~

The `CatalogTransport` object is created in the application lifecycle and injected into the adapter. Different requests use the same `HttpClient`, enabling the implementation to manage connections and reuse resources.

Do not create it like this:

~~~java
// Anti-pattern: creating a new client per request.
public String getItem(URI uri) throws Exception {
    HttpClient client = HttpClient.newHttpClient();
    // ...
}
~~~

### 6.2. Reusing across multiple requests

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public String fetch(HttpClient client, URI uri)
        throws Exception {
    HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(8))
            .header("Accept", "application/json")
            .GET()
            .build();

    return client.send(
            request, HttpResponse.BodyHandlers.ofString())
            .body();
}
~~~

The method above receives a client already created externally. It only builds a new request—it neither creates a new transport nor closes the shared client.

### 6.3. Java 21 and the HttpClient lifecycle

Starting in Java 21, `HttpClient` implements `AutoCloseable` and provides lifecycle methods such as `shutdown()`, `awaitTermination(...)`, `shutdownNow()`, and `close()`. If the application owns the client, close it during the shutdown phase after stopping new incoming requests and handling open response streams.

~~~java
HttpClient client = HttpClient.newBuilder().build();

// Application uses the client throughout its lifecycle.
// When stopping the service:
client.shutdown();
if (!client.awaitTermination(Duration.ofSeconds(10))) {
    client.shutdownNow();
}
~~~

This illustration uses Java 21 APIs. In Java 17, `HttpClient` does not have the same `close()` lifecycle API; do not apply the code above to Java 17. Regardless of version, never create and close a client after every request if the goal is to leverage connection reuse.

## 7. Apache HttpClient 5: explicit pool and concurrency limits

Apache HttpClient 5 classic provides `PoolingHttpClientConnectionManager` to manage connections per route. The application can set total limits and per-route limits, while managing TTL, idle cleanup, and policy-driven timeouts.

### 7.1. Creating a shared pool

~~~java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(3))
        .setSocketTimeout(Timeout.ofSeconds(8))
        .setTimeToLive(TimeValue.ofMinutes(5))
        .build();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionConfig)
                .build();

CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(manager)
        .evictExpiredConnections()
        .build();
~~~

This is a shared classic client. The limits `maxConnTotal=100` and `maxConnPerRoute=20` are illustrative numbers only; do not adopt them as production defaults. Pool sizing must be based on actual concurrency, latency, upstream quotas, and route counts.

### 7.2. Using a response handler to release the response

~~~java
import org.apache.hc.client5.http.classic.methods.HttpGet;

int status = client.execute(
        new HttpGet("https://catalog.partner.example/health"),
        response -> response.getCode());
~~~

The response handler lets the library manage consuming/closing the response entity per the API contract. If using raw `CloseableHttpResponse` or streams, the caller must close them on every branch.

### 7.3. Observing the pool

~~~java
var stats = manager.getTotalStats();

int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();
~~~

| Metric | Meaning | Signs requiring investigation |
| --- | --- | --- |
| `leased` | Connections currently in use by requests | Sustained high values, unclosed responses |
| `available` | Idle connections eligible for reuse consideration | Pool holding many sockets that are no longer needed |
| `pending` | Requests waiting to lease a connection | Pool saturation, timeouts waiting for a connection |
| `max` | Pool limit | Needs balancing against concurrency and upstream quotas |

When the application stops, the owner closes `CloseableHttpClient`. If the manager is shared across multiple clients via a shared configuration, a single dedicated owner must close the manager; do not let one component close the pool while another component is still using it.

## 8. OkHttp: a shared OkHttpClient

OkHttp recommends reusing `OkHttpClient` because each instance maintains its own connection pool and dispatcher. `newBuilder()` can create a new client inheriting shared components when a compatible configuration variant is needed, but you should not create an independent client per request.

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;

OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(3, TimeUnit.SECONDS)
        .readTimeout(8, TimeUnit.SECONDS)
        .writeTimeout(8, TimeUnit.SECONDS)
        .callTimeout(15, TimeUnit.SECONDS)
        .build();
~~~

Sending multiple requests through the same instance:

~~~java
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
        .url("https://catalog.partner.example/health")
        .get()
        .build();

try (Response response = client.newCall(request).execute()) {
    System.out.println(response.code());
    // Read body per contract if needed.
}
~~~

Closing `Response` is required for every call. Do not shut down or evict the connection pool after each response; connections are managed for reuse. When the application stops, clean up application-owned resources such as `Cache` or a custom executor according to their respective lifecycles. Do not apply a blanket shutdown command to all instances if they share resources with other clients.

### 8.1. Why is creating a new client in every method harmful?

If every method calls `new OkHttpClient()`, each client has an independent pool and dispatcher. As a result:

- Connections from request A are unavailable for client B to reuse.
- Additional thread/executor resources may be created.
- Metrics and lifecycle management become fragmented.
- Caches or cookie stores are easily forgotten, opening excessive file handles.
- Accidentally shutting down a pool or executor can impact other calls.

Creating a new client only makes sense when **a genuinely distinct transport configuration** with its own owner/lifecycle is required—not merely because the request URL differs.

## 9. Spring RestClient and WebClient: reusing beans/clients

Spring provides high-level APIs, while the underlying request factory or connector determines the transport and pool behavior.

### 9.1. Shared RestClient in Spring

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
class CatalogClientConfiguration {

    @Bean
    RestClient catalogRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://catalog.partner.example")
                .defaultHeader("X-Client-Name", "integration-app")
                .build();
    }
}
~~~

Spring Boot can provide an auto-configured `RestClient.Builder` that can be customized. Build `RestClient` once as a bean and inject it into gateways/services. Do not call `RestClient.builder().build()` inside each business method.

If multiple upstreams are needed, create separate beans with their respective base URLs, auth, timeouts, and request factories. Do not place per-user changing tokens into `defaultHeader` on a singleton shared across multiple identities.

### 9.2. Shared WebClient in reactive services

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
class CatalogWebClientConfiguration {

    @Bean
    WebClient catalogWebClient(WebClient.Builder builder) {
        return builder
                .baseUrl("https://catalog.partner.example")
                .defaultHeader("X-Client-Name", "integration-app")
                .build();
    }
}
~~~

`WebClient` is immutable once built and can be reused across multiple requests. Each invocation creates a new request specification; the connection pool belongs to the underlying connector (for example, Reactor Netty) and is typically managed according to the connector's provider/lifecycle.

### 9.3. Do not create WebClient per request

Anti-pattern:

~~~java
public Mono<Item> find(String sku) {
    WebClient client = WebClient.builder()
            .baseUrl("https://catalog.partner.example")
            .build();

    return client.get()
            .uri("/v1/items/{sku}", sku)
            .retrieve()
            .bodyToMono(Item.class);
}
~~~

This approach creates many clients and can spawn multiple connection providers/pools. Inject the bean instead:

~~~java
public final class CatalogGateway {
    private final WebClient client;

    public CatalogGateway(WebClient catalogWebClient) {
        this.client = catalogWebClient;
    }

    public Mono<Item> find(String sku) {
        return client.get()
                .uri("/v1/items/{sku}", sku)
                .retrieve()
                .bodyToMono(Item.class);
    }
}
~~~

### 9.4. The connector's connection pool

If WebClient uses Reactor Netty, you can configure a dedicated `ConnectionProvider` and attach it to `ReactorClientHttpConnector`. Creating a custom provider must be paired with lifecycle disposal; never create a provider per request.

~~~java
import java.time.Duration;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider provider = ConnectionProvider.builder("catalog-pool")
        .maxConnections(100)
        .pendingAcquireTimeout(Duration.ofSeconds(2))
        .maxIdleTime(Duration.ofSeconds(30))
        .build();

HttpClient reactorClient = HttpClient.create(provider)
        .responseTimeout(Duration.ofSeconds(8));

WebClient catalogClient = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .clientConnector(new ReactorClientHttpConnector(reactorClient))
        .build();
~~~

This is an illustrative configuration for Reactor Netty. If using JDK HttpClient or another connector, the APIs and pool semantics will differ. When the application owner creates a `ConnectionProvider`, it must be disposed during lifecycle shutdown after in-flight requests have been handled according to policy.

## 10. Spring Cloud OpenFeign: proxies should also be reused

Spring Cloud OpenFeign creates proxy beans from `@FeignClient` interfaces. These proxies are managed by Spring and are typically injected and reused across services.

~~~java
@FeignClient(
        name = "catalog-provider",
        contextId = "catalogReadClient")
public interface CatalogFeignClient {

    @GetMapping("/v1/items/{sku}")
    ItemDto find(@PathVariable("sku") String sku);
}
~~~

The service simply injects the proxy:

~~~java
@Service
public class CatalogService {
    private final CatalogFeignClient client;

    public CatalogService(CatalogFeignClient client) {
        this.client = client;
    }

    public ItemDto find(String sku) {
        return client.find(sku);
    }
}
~~~

Do not manually build a Feign proxy or call `Feign.builder()` on every invocation. Client configuration, transport, load balancer, and pool must be created at the application lifecycle level. If there are multiple upstreams or two clients sharing the same service ID with different policies, use `contextId` and separate configurations.

## 11. HTTP/1.1 and HTTP/2: how does reuse differ?

### 11.1. HTTP/1.1 persistent connections

In HTTP/1.1, a persistent connection typically serves exchanges sequentially; you should not assume multiple requests on the same socket are processed in parallel. A connection pool can keep multiple sockets open to the same route to satisfy concurrency.

If there are 30 concurrent requests to an upstream and each connection handles one exchange at a time, the pool needs enough connections or requests will wait. When a body has not been read/closed, the connection may remain leased and unavailable to other requests.

### 11.2. HTTP/2 multiplexing

HTTP/2 supports multiple concurrent streams over a single connection. This reduces the need to open a separate socket for each request, though limits still apply:

- Peer's `SETTINGS_MAX_CONCURRENT_STREAMS`.
- Connection-level and stream-level flow control.
- Server resources, CPU, buffers, and network.
- Connection health, TLS session, and client policy.
- The pool may open additional connections if stream capacity or route policy requires it.

**A single HTTP/2 connection does not mean unlimited concurrency.** If the server only allows a limited number of concurrent streams, requests can still sit pending even with a single socket. Metrics should also measure stream/request concurrency if provided by the transport.

### 11.3. You cannot force HTTP/2 simply by setting one value

JDK HttpClient can select HTTP/2 when both sides support it and negotiation permits; proxies, servers, and ALPN affect the outcome. If the server only supports HTTP/1.1, the client may use HTTP/1.1. Version configuration expresses a preference/desire via the API and does not replace verifying the actual negotiated protocol.

## 12. Choosing pool sizes based on concurrency

Increasing `maxConnections` does not automatically make a system faster. Too small a pool forces requests to wait; too large a pool can push excessive requests to the upstream, increase socket/CPU usage, and overload the partner.

### 12.1. Initial concurrency estimation

A rough estimate based on Little's Law:

\[
L \approx \lambda \times W
\]

Where:

- \(L\): average number of in-flight requests.
- \(\lambda\): throughput (requests/second).
- \(W\): average duration of a request (seconds).

For example, an upstream processes 120 requests/second with an average latency of 250 ms:

\[
L \approx 120 \times 0.25 = 30
\]

The system needs roughly 30 average in-flight requests to sustain that load. With HTTP/1.1, the pool may need approximately that number of concurrent connections plus headroom; with HTTP/2, multiple streams can share a single connection. This is only an initial estimate, not the final configuration value.

### 12.2. Factors to include in sizing

| Factor | Impact |
| --- | --- |
| Throughput | Higher requests/second can increase required concurrency |
| Latency | Slow responses cause requests to hold connections longer |
| Burst | Sudden traffic spikes can create queues |
| HTTP version | HTTP/1.1 and HTTP/2 have different concurrency per connection |
| Upstream quota | Partner's request/connection limits |
| Body size | Large uploads/downloads hold connections and buffers longer |
| Retry | One logical operation can generate multiple attempts |
| Route count | Total pool must serve multiple distinct hosts/proxies |
| Timeouts | Waiting too long can hold leases and increase pending counts |

### 12.3. Do not use the pool to mask an upstream bottleneck

If `pending` rises, merely increasing the pool can send even more requests to the upstream and worsen the situation. Before raising limits, check:

- Is response latency increasing?
- Are response bodies being closed?
- Are requests hanging or streaming unboundedly?
- Is there a retry storm?
- Does the upstream enforce rate/concurrency quotas?
- Is one route consuming most of the pool?

When needed, use a bulkhead/concurrency limiter, rate limiter, circuit breaker, or bounded queue. A pool is only a connection management layer, not a substitute for business load control.

## 13. Timeouts related to connection reuse

An HTTP client can have several distinct timeouts:

| Timeout | When does it start? | Purpose |
| --- | --- | --- |
| Pool acquire / connection request timeout | When a request waits for a connection from the pool | Caps queuing wait time |
| Connect timeout | When establishing a new TCP/TLS connection | Avoids waiting indefinitely to connect |
| Response/read timeout | When waiting for a response or reading data per transport semantics | Avoids waiting too long for data |
| Write timeout | When sending a request body where supported by the transport | Caps write duration |
| Call/request timeout | Total duration of a single call/request per client | Bounds a single invocation |
| Logical deadline | Entire business operation including retries/backoff/reconciliation | Keeps total time within SLO |

If a connection is reused, no new TCP/TLS connection may need to be created; connect timeout does not bound time spent waiting in the pool. If the pool is full, a request can time out during acquisition even when the server is healthy.

Do not set only a connect timeout and assume every request has a deadline. Configure response/read timeouts, pool acquire timeout (if supported by the transport), and an overall deadline at the orchestration layer.

## 14. Retries, idempotency, and connection reuse

Retries generate additional request exchanges. They must be designed around **operation safety**, not merely socket errors.

| Scenario | Should retry? | Notes |
| --- | --- | --- |
| GET hits connection reset | Possibly | With deadline and bounded attempts |
| GET returns 503 | Possibly per contract | Backoff, jitter, `Retry-After` |
| POST times out after sending body | Do not retry blindly | The server may have already committed |
| POST with supported idempotency key | Possibly per contract | Keep the same key for the same logical operation |
| HTTP 400/422 | Usually no | Input or contract must be fixed |
| HTTP 401 | Do not retry indefinitely | Refresh credentials in a bounded flow |
| Non-replayable body stream | Do not resend automatically | Requires a replayable body source or abort |
| Pool acquire timeout | Could be internal overload | Investigate pending/leased causes before retrying |

Reusing a client does not automatically make retries safe. A request resent over a new connection can still create duplicate side effects. If the server-side outcome is uncertain, use an idempotency key or a status-lookup API before retrying.

## 15. DNS, routes, and upstream address changes

Connection reuse reduces DNS lookups because requests can use already-open connections. This is a performance benefit, but it also carries a trade-off when backends or DNS records change.

For example, upstream DNS switches from IP A to IP B while the client still holds an open TCP connection to A. Requests reusing that connection can continue hitting A until the connection closes or pool policy evicts it.

Distinguish between:

- Resolver DNS TTL/caching.
- Pool connection TTL.
- HTTP keep-alive duration.
- Idle timeout and stale validation.
- Service discovery/load balancer instance updates.

Connection TTL is not DNS TTL. If fast failover is required, coordinate DNS/discovery policies, connection lifetimes, and health checks. Do not create a new client per request just hoping DNS will refresh; that wastes resources and does not guarantee resolver semantics.

## 16. Security and isolation when reusing clients

Using a shared client enables pool reuse, but sensitive data must remain isolated:

### 16.1. Credentials per upstream

Do not create a global interceptor that attaches a bearer token to every host if the application calls multiple partners. Tokens must match the proper audience, origin, and permissions. When a client is reused, a token provider can fetch fresh tokens per request; never store an expiring token in an immutable default header.

### 16.2. CookieJar and cache

A cookie jar can hold session state. Do not share one jar across multiple users/tenants if cookies could be sent to the wrong party. HTTP caches must also segregate data by policy; do not assume `Cache-Control: private` automatically isolates accounts inside the same process.

### 16.3. TLS and proxy

A client/pool is bound to a specific TLS context, proxy, and route policy. If two upstreams require different mTLS identities or different proxies, create separate clients/transports. Never reuse a pool across incompatible security policies.

### 16.4. Do not log secrets in requests/responses

Log method, dependency, route template, status, and latency. Avoid logging `Authorization`, `Cookie`, query tokens, sensitive bodies, or full URLs containing PII. Client reuse should not imply attaching a global logging interceptor that records every request indiscriminately.

## 17. Lifecycle management and shutdown

Creating a client once is only half the job. The application must close resources properly at the right time.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Gate as Request admission
    participant Client as HTTP client
    participant Pool as Connection pool
    App->>Gate: Stop accepting new work
    Gate-->>App: No new logical calls
    App->>Client: Wait for in-flight calls
    Client->>Pool: Complete or release exchanges
    App->>Client: Cancel remaining calls by deadline
    App->>Client: Close/shutdown (owner only)
    Client->>Pool: Release sockets and resources
    App-->>App: Shutdown complete / report timeout
~~~

### 17.1. Who is the owner?

| Resource | Typical owner | Action on shutdown |
| --- | --- | --- |
| Spring `RestClient` | Spring bean/application context | Stop new requests; close transport if the bean owns closeable resources |
| Spring `WebClient` | Application bean + connector/provider | Dispose application-created provider/connector |
| Apache `CloseableHttpClient` | Application bean or factory | Close client; close manager if owned by client |
| JDK `HttpClient` Java 21 | Application bean | `shutdown`, `awaitTermination`, fallback by deadline |
| OkHttp client | Application singleton | Close app-owned cache/custom executor; handle active calls |
| Response body | Method/callback receiving response | Consume or close/cancel on every branch |
| Custom scheduler/executor | Component that created it | Shut down separately in lifecycle order |

Do not close a resource owned by another component. With a connection manager shared across multiple clients, only the shared owner may close the manager. With Spring Boot auto-configuration, clarify which bean creates the transport and which framework manages shutdown.

### 17.2. Deadline-bounded graceful shutdown

A sound procedure:

1. Mark the service to stop accepting new requests.
2. Wait for in-flight logical operations for a bounded period.
3. Close owned response streams or cancel remaining calls once the deadline expires.
4. Close application-owned clients/pools/providers.
5. Stop application-created schedulers/executors.
6. Record the count of unfinished calls and the reason if shutdown exceeded its deadline.

Do not call a blocking `close()` on an event-loop thread if doing so could block completion of responses that need that same event loop to finish.

## 18. Observability: measuring reuse and pool saturation

Measuring total HTTP latency alone is insufficient to know whether the client is utilizing the pool well. Track these metrics:

| Metric | Meaning | Operational question |
| --- | --- | --- |
| Request count | Logical calls or network exchanges | Are retries/redirects inflating attempts? |
| Connection create count | Number of new connections | Is there abnormal handshake churn? |
| Connection reuse rate | Ratio of exchanges reusing existing connections if provided by transport | Is the pool providing benefit? |
| Leased/active | Connections currently in use | Are there unclosed responses or hung requests? |
| Available/idle | Connections ready for reuse | Are too many idle sockets being held? |
| Pending/acquire wait | Requests waiting for a lease | Is the pool being exhausted? |
| Connect/TLS latency | Cost of creating new connections | Is DNS/proxy/TLS slow? |
| Response latency | Time to receive/read response | Is the upstream slow? |
| Timeout/cancel count | Stopped calls | Caused by deadline or infrastructure? |
| Retry attempts | Number of retries | Is there a retry storm or side-effect risk? |

Not every HTTP client exposes identical connection reuse metrics. Apache pools provide `leased`/`available`/`pending`/`max`; other transports may require `EventListener`, metrics hooks, JFR, or proxy telemetry. State the scope of each metric clearly—do not label every request count as a connection count.

### 18.1. Distinguishing logical calls from network exchanges

A single logical call can generate multiple exchanges due to:

- Redirects.
- Authentication challenges.
- Retries/recovery on connection failures.
- Conditional cache validation (when caching is enabled).

Conversely, a response may be served entirely from cache with no new network exchange. Metrics should be named clearly: `logical_operations_total`, `http_exchanges_total`, `connection_created_total`—never collapse them into a single request count.

### 18.2. Safe structured logging

~~~json
{
  "dependency": "catalog-provider",
  "operation": "findItem",
  "method": "GET",
  "routeTemplate": "/v1/items/{sku}",
  "httpStatus": 200,
  "elapsedMillis": 84,
  "connectionReused": true,
  "attempt": 1,
  "failureKind": null
}
~~~

This is example metadata; record the `connectionReused` field only when the transport genuinely provides a reliable signal. Do not infer it merely from using a singleton client. Never log tokens, cookies, raw queries, customer IDs, or response bodies.

## 19. Testing to prove clients and connections are reused

A unit test mocking `HttpClient` or `WebClient` does not prove TCP connections are actually reused. Testing must occur across multiple layers.

### 19.1. Essential tests

| Test | How to execute | Expectation |
| --- | --- | --- |
| Client singleton | Invoke gateway multiple times and verify the same bean/client is injected | No new client created per request |
| HTTP/1.1 keep-alive | Send multiple requests to a test server that keeps connections open | Can observe the same socket/connection serving multiple requests |
| `Connection: close` | Server closes connection after response | Subsequent request opens a new connection |
| Unclosed response body | Hold response stream open and send more requests | Observe leased/pending or lack of expected reuse |
| Closed response body | Read fully/close then send next request | Connection has the opportunity to return to pool |
| Pool limit | Set small pool and generate high concurrency | Observable increase in pending/acquire wait |
| Slow upstream | Server delays response | Measure pool occupancy and timeouts |
| Idle server close | Server closes connection after idle period | Client handles stale/reconnect cleanly |
| HTTP/2 multiplexing | Test server supporting HTTP/2 and multiple concurrent calls | Multiple streams can share a connection |
| Shutdown | Stop app while calls/streams remain | Graceful deadline and proper owner cleanup |
| Multiple upstreams | Two fake servers with different auth | No mixing of credentials or pool policies |
| Retry | Server receives request then drops response | Idempotency protects against side effects |

### 19.2. Inspect connection counts, not just status codes

With MockWebServer, WireMock, or a test HTTP server, observe accepted socket counts or connection IDs if supported by the tool. Send multiple sequential requests through the same client, ensuring response bodies are consumed/closed and the server allows keep-alive. Then compare against creating a new client per request.

Do not conclude reuse occurred simply because all requests return 200. A server can close the socket after every response while still returning 200; a proxy may terminate connections; HTTP/2 may multiplex so socket counts and request counts do not correspond 1:1.

### 19.3. Fair benchmarking

Compare two approaches under identical conditions:

- Same upstream, TLS, payload, and request count.
- Same concurrency and warm-up period.
- Same timeouts, retries, and HTTP version.
- Same response body consumption pattern.
- Record p50/p95/p99 latency, throughput, CPU, heap, connection count, and handshake count.

Do not run just once and draw conclusions. Results depend on JVM warm-up, TLS session resumption, DNS caching, server load, and the network. Separate cold-start metrics from steady-state metrics.

## 20. Anti-patterns and fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Creating `HttpClient` in every method | No shared transport/pool | Inject singleton client per policy |
| Creating `CloseableHttpClient` per request | Spawns multiple pools and resources | Manage one client/pool in application lifecycle |
| Creating `OkHttpClient` per call | Fragmented pools/dispatchers | Use a single shared instance |
| Calling `WebClient.builder().build()` in every service method | Multiple connectors/providers/pools | Register a `WebClient` bean |
| Creating `RestClient` per request | Repeats configuration and may create new request factories/transports | Create beans per upstream |
| Manually creating Feign proxies per call | Loses lifecycle/config consistency | Inject Spring-managed proxies |
| Not closing response bodies | Holds connections/resources | Consume or close on every branch |
| Closing client after every request | Breaks reuse and can disrupt other calls | Only the lifecycle owner closes at shutdown |
| One shared pool for different credentials/TLS | Security/config risks and poor isolation | Separate clients by compatible policy |
| Growing pool unboundedly when pending is high | Pushes upstream into overload | Measure latency/quotas, bound concurrency |
| Retrying every `IOException` | Duplicate side effects or retry storms | Policy based on idempotency, deadline, and error type |
| Treating connect timeout as pool acquire timeout | Requests can still queue waiting for a slot | Configure a dedicated pool wait timeout |
| Using `collectList()` on unbounded streams | Memory growth or failure to complete | Process `Flux` incrementally with bounds |
| Assuming a singleton client guarantees a single socket | Misunderstanding pooling/protocol | Measure actual connection reuse |
| Using TCP keepalive instead of HTTP pool policy | Does not address stale/TTL/idle reuse | Configure the right layer and handle I/O errors |

## 21. Practical scenario: optimizing a service calling three upstreams

An order integration application calls:

- Catalog: 120 requests/second, average latency 250 ms.
- Billing: 20 requests/second, average latency 400 ms.
- Shipping: 40 requests/second, average latency 150 ms.
- Billing requires a distinct token audience and has a low quota.
- Shipping can return `202 Accepted` and stream status updates over SSE.
- The upstreams have different timeout/keep-alive policies.

Tasks:

1. Create shared HTTP clients for Catalog, Billing, and Shipping under three separate policies.
2. Do not create new clients/connection pools per request; inject beans or proxies into gateways.
3. Estimate concurrency via Little's Law: Catalog around 30 in-flight, Billing around 8, Shipping around 6 at the given average latencies. Add headroom based on bursts and percentile latencies.
4. Set pool/concurrency limits according to upstream quotas; do not treat 30/8/6 as final settings without testing.
5. Ensure response bodies are consumed/closed and SSE has explicit timeout/cancel/lifecycle handling.
6. Configure separate connect, response, pool acquire, and logical deadlines.
7. Attach the Billing token only to Billing; never share cookie/cache state across tenants.
8. Monitor connections created/reused, leased/available/pending, acquire wait, timeouts, retries, and p95/p99 latency.
9. Use a test server to verify connection reuse when the server maintains HTTP/1.1 persistent connections, and reconnect when the server closes idle sockets.
10. Simulate a Billing POST losing its response after the server commits; use an idempotency key/reconciliation to avoid duplicate invoices.
11. Close clients/pools/providers by their proper owner during shutdown; log calls still unfinished past the deadline.

**Acceptance criteria:** the same client/pool is reused within its proper configuration scope, connection churn decreases, the pool suffers no response leaks, upstreams are not overloaded, credentials remain isolated, and the system shuts down cleanly by lifecycle.

## 22. Pre-production review checklist

1. Is the client created at the application lifecycle level rather than recreated per request?
2. Does each upstream/policy have its own client when isolation of auth, TLS, proxy, timeouts, or pools is needed?
3. Are connection pools and HTTP/2 streams reused when supported by the transport?
4. Are response bodies read/closed on every success, error, timeout, and cancellation branch?
5. Does the pool have appropriate total/per-route limits and a pending acquire timeout?
6. Is sizing based on throughput, latency, bursts, HTTP version, and upstream quotas?
7. Are connect timeout, pool acquire timeout, response/read timeout, and logical deadline separated?
8. Do retries account for idempotency, body replayability, `Retry-After`, and deadlines?
9. Are DNS/connection TTL/keep-alive/idle policies aligned with upstream infrastructure?
10. Are cookies, caches, and `Authorization` isolated per user, tenant, and origin?
11. Are leased/available/pending, connection creation/reuse, and latency observed?
12. Do clients, pools, providers, executors, caches, and response bodies have clear owners?
13. Does shutdown stop new requests, handle in-flight calls, and release resources in the right order?
14. Do tests inspect connection IDs/sockets and body cleanup rather than merely asserting HTTP 200?
15. Do benchmarks include warm-up and measure p50/p95/p99, throughput, CPU, and handshake counts?

## 23. References

- [JDK HttpClient — Java API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): client lifecycle, `send`/`sendAsync`, and HTTP version.
- [Apache HttpClient 5 — Connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html): pooling, lease, TTL, idle eviction, and route limits.
- [OkHttp — Project documentation](https://square.github.io/okhttp/): client reuse recommendations, connection pool, and response lifecycle.
- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, `WebClient`, and request factory/connector configuration.
- [Spring WebFlux — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive request/response and lifecycle.
- [Reactor Netty — HTTP client](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection provider, pool, timeouts, and metrics.
- [Spring Cloud OpenFeign](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html): Feign client configuration and transport integration.

## 24. Key takeaways

1. **HTTP clients and connections are two distinct resource levels.** One client can manage many connections; one connection can serve many exchanges.
2. **Creating clients once per application/upstream lifecycle** enables reuse of pools, dispatchers, and configuration; creating clients per request increases connection churn and resource overhead.
3. **A shared client does not mean sharing all state.** Tokens, cookies, tenants, request IDs, and idempotency keys must be properly scoped.
4. **Response bodies must be consumed or closed.** Neglecting the body can hold leases and exhaust the pool even when `maxConnections` is large.
5. **HTTP/1.1 and HTTP/2 have different concurrency models.** One HTTP/2 connection can multiplex multiple streams, yet remains subject to flow control and peer limits.
6. **Pool sizing relies on throughput, latency, bursts, and quotas.** Growing the pool does not automatically solve slow upstreams or retry storms.
7. **Timeouts and retries are distinct policies.** Pool acquire, connect, response, and logical deadlines do not substitute for one another; POST retries require idempotency/reconciliation.
8. **DNS, keep-alive, and connection TTL are distinct concepts.** Reuse may continue routing to an old backend until the connection is replaced.
9. **Every resource needs clear ownership and shutdown.** Close clients/pools/providers at application shutdown, never after individual requests.
10. **Measure real connection reuse.** Status 200 does not prove a socket was reused; inspect connections, pool stats, latency, and run real network tests.

Reusing HTTP clients and connections at the right scope helps applications reduce connection setup costs, stabilize latency, and control resources under rising load. When combined with response lifecycle management, timeouts, retries, security isolation, and observability, connection pooling becomes a foundational pillar of reliable HTTP clients for service integration systems.
