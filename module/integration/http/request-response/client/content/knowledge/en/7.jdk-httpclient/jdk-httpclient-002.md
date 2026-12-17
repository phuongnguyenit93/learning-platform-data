# Creating and Reusing HttpClient Based on Target System Configuration

An integration application rarely calls just one endpoint. An inventory service might require HTTPS and a Bearer token, a payment gateway might mandate mutual TLS (mTLS), and an external partner might only be reachable through a corporate proxy. Creating a new `HttpClient` for every request repeats connection-setup overhead and makes resource management difficult. Sharing a single client without considering each target system's configuration can cause the application to use the wrong proxy, wrong certificate, wrong authentication mechanism, or wrong timeout policy.

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, the goal is to design reliable HTTP clients for service integration: building URIs, methods, headers, and bodies, reading responses, and managing authentication, timeouts, retries, connections, observability, and network fault testing. This lesson in the **JDK HttpClient** chapter focuses on one architectural decision: **what should be configured once when creating `HttpClient`, what must be created per `HttpRequest`, and when can calls share the same client?**

## 1. Scenario: One Application, Three Target Systems

Suppose an order-processing application needs to call:

| Target System | Connection Characteristics | Main Requirements | Design Suggestion |
| --- | --- | --- | --- |
| **Inventory API** at `https://inventory.example` | Internal, frequent GET calls | HTTPS, Bearer token, short response time | One reused client; token and request timeout set per call |
| **Payment API** at `https://payment.example` | Sensitive and has side effects | mTLS, certificate management, POST results need idempotency | Separate client if TLS configuration differs; do not arbitrarily retry POST |
| **Partner API** at `https://partner.example` | Accessed via corporate proxy | Proxy, proper authentication, higher latency | Separate client per proxy/transport policy; control redirects and timeouts |

The `.example` domains are illustrative only and are not active services. Timeout numbers in this lesson are samples to show configuration points; in real deployments, you must measure latency, response-time targets, and limits of each real service.

An application can call multiple hosts through **the same `HttpClient`** if those hosts share client-level policies. Conversely, APIs on the same host may still require **separate clients** when TLS setup, proxy, authenticator, or resource management differs. Do not apply a rigid "one host equals one client" rule.

## 2. Understanding the Three Configuration Levels Properly

With Java 11+, the JDK provides `java.net.http.HttpClient`. The three core objects have distinct roles:

| Level | Object | Examples Placed Here | Lifecycle |
| --- | --- | --- | --- |
| Connection/transport level | `HttpClient` | Connect timeout, preferred HTTP version, proxy, TLS, redirect policy, executor, authenticator/cookie policy if needed | Created and reused per target system policy |
| Per-request level | `HttpRequest` | URI, method, headers, body, request timeout | Created new per request or intentionally reused for immutable operations |
| Result level | `HttpResponse<T>` | Status, response headers, body processed by body handler, actual HTTP version | Each send receives a response or exception |

`HttpClient` is configured via a builder and becomes an object **whose configuration cannot be modified directly** after `build()`. It is designed for concurrent use from multiple threads. `HttpRequest` is also an immutable object after building; it can be reused when everything is truly identical, but when URI, token, correlation ID, or body changes per call, the safer and clearer approach is to **create a new request**.

~~~mermaid
flowchart LR
    C["Shared client<br/>TLS / proxy / connect timeout / HTTP version"] --> R1["Request A<br/>GET + URI + Bearer A + timeout"]
    C --> R2["Request B<br/>GET + URI + Bearer B + timeout"]
    C --> R3["Request C<br/>POST + JSON + idempotency key"]
    R1 --> T["HTTP transport and reused connections"]
    R2 --> T
    R3 --> T
    T --> S["Target service"]
    S --> H["Each send returns response or error"]
~~~

**Do not put per-user tokens or single-transaction data into a shared client.** Bearer tokens usually belong to the request; connections and TLS/proxy configuration belong to the client. This separation enables connection reuse without mixing credentials across transactions.

## 3. Why Create Few HttpClients and Keep Them Long-Lived?

Each new connection may go through DNS, TCP handshake, and TLS handshake before transmitting HTTP. An HTTP client also needs to manage sockets, buffers, task executors, and connection states. When creating a new client per request, the application reduces connection reuse opportunities and tends to increase network overhead, socket count, file descriptors, or connections lingering in closing states.

~~~text
Avoid:
  Request #1 -> new HttpClient -> new connection -> API
  Request #2 -> new HttpClient -> new connection -> API
  Request #3 -> new HttpClient -> new connection -> API

Prefer:
  Application startup -> Shared HttpClient
                           |-> Request #1 -> API
                           |-> Request #2 -> API
                           |-> Request #3 -> API
                      (transport can reuse connections)
~~~

"Can" is an important qualifier here: connections are only reused when compatible with the origin, protocol, socket state, and implementation policy; the server may close connections, a proxy may affect the path, and the next request may still need a new connection. Reusing a client **does not guarantee every request uses the exact same socket**.

With HTTP/1.1, keep-alive connections typically let sequential requests reuse a socket; with HTTP/2, multiple requests can exchange data over concurrent streams on the same connection if both ends support it and stream limits allow. `HttpClient.Version.HTTP_2` is a **preferred version**, not a guarantee the server will ultimately use HTTP/2; inspect `HttpResponse.version()`.

### Choosing Sharing Boundaries

You should group calls by **shared transport configuration**:

- Share a client when TLS/trust store, proxy, redirect, executor, and connection policies are identical; many GET/POST endpoints can share it.
- Create a different client when separate `SSLContext`/mTLS, a different proxy, or an authenticator and cookie policy could leak scope across parties.
- With multiple tenants, do not assume client-level resources/cookies/authenticators may be shared; choose isolation policies matching security requirements.
- For services with different load profiles, consider separate application-level concurrency quotas even when sharing transport.

**Key distinction:** using the same client to save connections does not mean allowing all target systems to share the same security policy or the same concurrency limits.

## 4. Creating HttpClient Once with Explicit Configuration

Java 11+ example for an inventory service:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

public final class InventoryHttpClientFactory {
    private InventoryHttpClientFactory() {}

    public static HttpClient create() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .version(HttpClient.Version.HTTP_2)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }
}
~~~

Decisions in the example:

| Configuration | Meaning | What to Keep in Mind |
| --- | --- | --- |
| `connectTimeout(1s)` | Limits time to establish a **new connection** | Does not replace request timeout; reused connections usually skip a new connect phase |
| `version(HTTP_2)` | Prefers HTTP/2 when supported | May negotiate or use HTTP/1.1; inspect response version |
| `followRedirects(NEVER)` | Does not automatically follow 3xx | Application actively verifies new targets, especially for requests with credentials |
| `build()` | Finalizes client configuration | Retain the created object for reuse; do not recreate it in every request-handling method |

`HttpClient.newHttpClient()` also creates a client with default configuration and is suitable for simple experiments. However, for real production integrations, the builder makes target-dependent decisions explicit instead of implicitly relying on environment defaults.

**Important:** `connectTimeout` only controls the connection phase per JDK semantics. To limit request duration, set `HttpRequest.Builder.timeout(...)` at the request level, and also maintain an overall budget for the retry chain and other business steps.

## 5. Keeping a Shared Client, Creating HttpRequest Per Call

A gateway is a convenient place to hold the configured client and build requests per transaction. The following example compiles with Java 11; it returns raw JSON to stay focused on HTTP design. Mapping to DTOs and classifying errors are covered later.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;
import java.util.function.Supplier;

public final class InventoryGateway {
    private final HttpClient client;
    private final URI origin;
    private final Supplier<String> accessTokenSupplier;

    public InventoryGateway(
            HttpClient client,
            URI origin,
            Supplier<String> accessTokenSupplier) {
        this.client = Objects.requireNonNull(client);
        this.origin = Objects.requireNonNull(origin);
        this.accessTokenSupplier = Objects.requireNonNull(accessTokenSupplier);

        // Exercise uses a pure origin, e.g. https://inventory.example.
        if (!"https".equalsIgnoreCase(origin.getScheme())
                || origin.getHost() == null
                || (origin.getRawPath() != null
                    && !origin.getRawPath().isEmpty()
                    && !origin.getRawPath().equals("/"))
                || origin.getRawQuery() != null
                || origin.getRawFragment() != null) {
            throw new IllegalArgumentException(
                    "origin must be an HTTPS origin without path/query/fragment");
        }
    }

    public String getStockJson(String sku)
            throws IOException, InterruptedException {
        Objects.requireNonNull(sku);
        String encodedSku = URLEncoder.encode(
                sku, StandardCharsets.UTF_8);
        URI uri = origin.resolve(
                "/api/stocks?sku=" + encodedSku);

        String accessToken = Objects.requireNonNull(
                accessTokenSupplier.get(), "accessToken");
        if (accessToken.isBlank()) {
            throw new IllegalStateException("Missing access token");
        }

        // Create a new request: URI, token, and timeout for the current operation.
        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + accessToken)
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (response.statusCode() != 200) {
            // Minimal example; production must classify each error group.
            throw new IOException(
                    "Inventory returned HTTP " + response.statusCode());
        }
        return response.body();
    }
}
~~~

During application startup, create the gateway with the shared client:

~~~java
// Example initialization at the composition root / dependency injection.
HttpClient inventoryClient = InventoryHttpClientFactory.create();

InventoryGateway inventory = new InventoryGateway(
        inventoryClient,
        URI.create("https://inventory.example"),
        () -> tokenService.currentAccessToken());

// tokenService is the application's token management service;
// each call fetches the current token through the Supplier.
~~~

In a Spring application, you can declare `HttpClient` and `InventoryGateway` as singleton beans based on dependencies. In plain Java, keep them in startup configuration or the application's dependency container. Do not put `InventoryHttpClientFactory.create()` inside `getStockJson`.

The example uses `URLEncoder` **only for query parameter values** per form-encoding rules; do not use `URLEncoder` to encode an entire URI or path. Spring's URI builder makes building complex URIs easier to control. Avoid accepting full URLs from users and calling them directly; fix the origin or use an allowlist to mitigate SSRF.

### Why Use a Supplier for Tokens?

Access tokens can expire or rotate. If you store one token as a fixed field when creating a singleton gateway, requests hours later might still send the old token. `Supplier<String>` lets you fetch the current token on each call without recreating `HttpClient`.

That **does not automatically build a token refresh mechanism**: the token provider must manage expiration, refresh synchronization, and authentication errors appropriately. Do not log tokens, and do not place them in URIs or metric labels. If requests belong to multiple users, the token supplier must receive the authentication context of **each request**; do not use a singleton storing a mutable "current user token".

## 6. Placing Target System Configuration at the Right Level

A common architectural mistake is placing every configuration value into the client builder, or conversely trying to swap proxy/TLS per request. Categorize as follows:

| Decision | Appropriate Level | Why |
| --- | --- | --- |
| TLS trust/mTLS identity | `HttpClient.Builder.sslContext` | Defines the security context of connections |
| Proxy | `HttpClient.Builder.proxy` | Determines the network path used for connections |
| Connect timeout | `HttpClient.Builder.connectTimeout` | Belongs to establishing new connections |
| Preferred HTTP version | `HttpClient.Builder.version` | Shared protocol policy; requests can also suggest a version |
| Redirect policy | `HttpClient.Builder.followRedirects` | Client policy when encountering 3xx responses |
| Authenticator/HTTP cookies (if used) | `HttpClient` level | May hold state and scope; isolation must be evaluated |
| URI, method, query, body | `HttpRequest.Builder` | Tied to a specific business operation |
| Bearer token, correlation ID, idempotency key | `HttpRequest` headers | Changes per transaction, permissions, or attempt |
| Request timeout | `HttpRequest.Builder.timeout` | Can differ between fast GETs and slow queries |
| Retry, deadline, concurrency limit | Gateway/resilience layer around client | Depends on business rules and safe repeatability |

### Two Target Systems Using Two Differently Configured Clients

~~~java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;
import javax.net.ssl.SSLContext;

HttpClient inventoryClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

// mTlsContext must be initialized from trusted key/trust material,
// never using a TrustManager that skips certificate verification.
SSLContext mTlsContext = obtainConfiguredMtlsContext();

HttpClient paymentClient = HttpClient.newBuilder()
        .sslContext(mTlsContext)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpClient partnerClient = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.internal.example", 8080)))
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

This is an **illustrative configuration snippet**, not a standalone runnable program: `obtainConfiguredMtlsContext()` represents the system's logic to load a secure key store/trust store. Do not use this example to disable hostname verification or trust all certificates. If the proxy requires authentication, configure the corresponding proxy authentication mechanism and protect its credentials.

mTLS and proxy values are **sensitive resources**: store paths/certificates/secrets in an appropriate configuration mechanism, manage key lifecycles, and avoid putting private keys or passwords in source code. An `SSLContext` for mTLS must be created from the target system's exact trust policy and client identity.

### Do Not Duplicate Clients Just for Different Request Timeouts

Suppose `GET /api/stocks` needs a 2-second timeout, while `GET /api/reports` allows 10 seconds. If both share the same TLS, proxy, and connection policies, they can share a client:

~~~java
HttpRequest quickRequest = HttpRequest.newBuilder(stockUri)
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

HttpRequest reportRequest = HttpRequest.newBuilder(reportUri)
        .timeout(Duration.ofSeconds(10))
        .GET()
        .build();

// Both can be sent through the same commonly configured HttpClient.
~~~

Splitting clients solely to set two different request timeouts creates unnecessary transport boundaries. Conversely, if two APIs require different mTLS/proxy settings, separate request timeouts **do not solve** that difference.

## 7. Connection Reuse, Pooling, and Concurrency Limits

JDK `HttpClient` manages connection reuse automatically. In the standard Java 11 API, there is no public builder equivalent to Reactor Netty's `ConnectionProvider.maxConnections(...)` or `pendingAcquireMaxCount(...)` to configure per-client pools in the same way. Some implementation customizations may exist via system properties, but you should not treat them as a portable contract for application load-limiting policies.

**Reusing a client does not automatically limit the number of in-flight calls.** Even if connections/streams are reused, firing thousands of concurrent GETs can still put pressure on memory, sockets, queues, and the target service. Therefore, there should be a concurrency quota at the gateway layer, shared by callers invoking the same dependency.

Example limiting to **20 concurrent synchronous calls**:

~~~java
import java.io.IOException;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class LimitedInventoryGateway {
    private final InventoryGateway delegate;
    private final Semaphore slots = new Semaphore(20);

    public LimitedInventoryGateway(InventoryGateway delegate) {
        this.delegate = delegate;
    }

    public String getStockJson(String sku)
            throws IOException, InterruptedException {
        if (!slots.tryAcquire(250, TimeUnit.MILLISECONDS)) {
            throw new RejectedExecutionException(
                    "Inventory concurrency limit reached");
        }
        try {
            return delegate.getStockJson(sku);
        } finally {
            slots.release();
        }
    }
}
~~~

Every caller must use the **same instance** of `LimitedInventoryGateway` for the limit of 20 to apply to that group. `tryAcquire` has a finite wait time; if no slot is available, the application fails fast for overload. This is a **blocking** pattern, suitable for synchronous environments with a managed thread count. Do not block event-loop threads waiting on a `Semaphore` in reactive applications; there, use a non-blocking bulkhead or publisher-limiting mechanism.

The 250 ms slot wait, 1-second connect timeout, and 2-second request timeout in the examples **do not automatically combine into a 2-second deadline**. If a business request must finish within 2.5 seconds, the gateway needs to maintain an **overall deadline**, subtracting elapsed time at each step and bounding the time for any remaining attempts.

### HTTP/1.1 and HTTP/2 Change How Connection Limits Are Understood

- **HTTP/1.1:** keep-alive connections can be reused for subsequent requests; typical usage does not multiplex multiple in-flight responses over the same socket concurrently.
- **HTTP/2:** can multiplex multiple streams over one socket, though stream limits and flow control still apply. One socket does not mean only one in-flight request.
- **Connection pool:** is a set of transport resources, not a response cache or business queue.
- **Thread pool:** executes Java code; the number of threads does not necessarily equal the number of sockets or requests. With `sendAsync`, the caller thread does not block waiting for the response like `send`.

When evaluating performance, measure throughput, latency, timeouts, in-flight request count, and upstream health. Do not infer that you need more sockets solely from an increase in call count.

## 8. Synchronous and Asynchronous Calls Use the Same Client

### Calling Synchronously with send

~~~java
HttpResponse<String> response = inventoryClient.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

`send` blocks the calling thread until a response is produced per the body handler or an exception occurs. It fits blocking application flows (such as servlet controllers or synchronous background tasks), but you must account for threads held when upstream is slow.

### Calling Asynchronously with sendAsync

~~~java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> jsonFuture =
        inventoryClient.sendAsync(
                request, HttpResponse.BodyHandlers.ofString())
        .thenApply(response -> {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Inventory HTTP " + response.statusCode());
            }
            return response.body();
        });
~~~

`sendAsync` returns a `CompletableFuture` so the rest of the application can continue working, yet it **does not make HTTP requests free**: sockets, body buffers, pending requests, and callback-executing threads still consume resources. `thenApply` may run on the thread that completes the future; avoid running long-blocking operations inside callbacks. If you need to offload heavy CPU or blocking work, use `thenApplyAsync(..., executor)` with a bounded, lifecycle-managed executor.

Do not call `join()` immediately after `sendAsync` if the goal is to free the calling thread; doing so keeps the calling thread waiting. Each send can use **the same instance** of `inventoryClient`, regardless of whether the caller chooses `send` or `sendAsync`.

### Should You Provide a Custom Executor for HttpClient?

`HttpClient.Builder.executor(Executor)` lets you pass an executor to run asynchronous work per the JDK's design. This configuration is optional; the client still has a default executor mechanism when none is provided. If using a custom executor:

1. Do not mix long-blocking tasks into an executor responsible for critical callbacks/I/O without understanding the consequences.
2. Monitor queue, threads, and rejection policy; do not create an unbounded queue that hides overload.
3. Manage the executor as a long-lived resource alongside the client; do not shut it down after every request while work is still running.

Do not assume JDK `HttpClient` has the same event-loop model, thread pool, or pooling API as Reactor Netty just because both provide asynchronous interfaces.

## 9. HttpClient Lifecycle at Application Startup and Shutdown

The operational flow should be:

~~~mermaid
flowchart TD
    A["Read target system config and secret references"] --> B["Create HttpClient per transport policy group"]
    B --> C["Create gateway/service sharing the client"]
    C --> D["Receive business calls"]
    D --> E["Create separate HttpRequest per call"]
    E --> F["send or sendAsync on shared client"]
    F --> G["Read/close body, classify response or error"]
    G --> D
    D --> H["Application stops accepting new work"]
    H --> I["Wait for or cancel in-flight requests per policy"]
    I --> J["Release application-owned lifecycle resources"]
~~~

**JDK version affects client closing APIs:** newer JDK releases, starting from Java 21, provide additional shutdown/close mechanisms for `HttpClient`; the original Java 11 API did not have the same set of lifecycle management methods. Therefore, code must choose resource management matching the JDK version in use. Do not create an `HttpClient` inside a `try-with-resources` block per request on newer JDKs and close it immediately, as that defeats the benefits of sharing.

Body release is directly tied to reuse:

| Body Handler | Characteristics | Responsibility |
| --- | --- | --- |
| `BodyHandlers.ofString()` | Collects response content into a string | Avoid overly large responses consuming memory |
| `BodyHandlers.ofByteArray()` | Collects the entire body into a byte array | Control payload size |
| `BodyHandlers.ofInputStream()` | Reads the body as a stream | Read completely or close the stream properly |
| `BodyHandlers.discarding()` | Discards body when not needed | Convenient when only status is needed; still handle response lifecycle |
| Custom subscriber/handler | For streaming or memory control | Manage backpressure, cancellation, completion, and cleanup |

If using a streaming handler without consuming or closing the stream, connection resources may not be returned/reused as expected. During application shutdown, stop accepting new requests, handle in-flight requests within a budget, and then release resources the application actually owns. Do not close a shared executor or SSL-related resources while other components still need them.

## 10. Handling Timeouts, Errors, and Retries Without Losing Safety

Keeping a long-lived client only solves the transport lifecycle. Every call still faces DNS, TCP, TLS, timeouts, HTTP 4xx/5xx, malformed response bodies, and situations where the server processed the request but the response never reached the client.

**Three time-limit layers to distinguish:**

1. **Connect timeout:** used when creating a connection; does not include time waiting for a gateway slot and does not replace response reading time.
2. **Request timeout:** set on `HttpRequest`, limits waiting for a response per JDK semantics; must consider body reading and specific async handling.
3. **Business deadline:** total limit across admission queue, all attempts, backoff, decoding, and application processing. Must be coordinated manually when retrying.

A practical error classification:

| Case | Java/HTTP Signal | Recommended Reaction |
| --- | --- | --- |
| New connection too slow | `HttpConnectTimeoutException` | Check host/proxy/TLS/network; retry only when safe and budget remains |
| Request exceeded time | `HttpTimeoutException` | Record timeout and note that outcome state may be unknown |
| Other network errors | `IOException` and subtypes | Classify DNS/TLS/reset; do not treat as HTTP 500 |
| Caller interrupted | `InterruptedException` | Respect cancellation; if caught to translate error, restore interrupt flag |
| HTTP 401/403 | Response present, status indicates auth/permission error | Check token, permissions; do not retry identical request endlessly |
| HTTP 429 or 503 | Response present, upstream may be temporarily overloaded | May retry finitely with backoff/jitter and `Retry-After` |
| HTTP 200 but invalid JSON | HTTP succeeded, data violates contract | Report separate parse/schema error |

When catching timeouts, the catch order for subtypes must be right:

~~~java
import java.io.IOException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;

try {
    String json = inventory.getStockJson("SKU-42");
    // Parse JSON and validate schema here.
} catch (HttpConnectTimeoutException e) {
    // Timeout while establishing connection.
} catch (HttpTimeoutException e) {
    // Timeout while waiting for request/response.
} catch (IOException e) {
    // Other I/O error or HTTP error converted to IOException by example gateway.
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Stop processing per calling thread policy.
}
~~~

JDK `HttpClient` does not provide a general-purpose automatic business retry policy for 429, 503, backoff, idempotency, and deadlines. Some internal transport retry behavior may be implementation-dependent; **do not rely on it** to handle business retries. Write or use an explicit retry coordinator with a maximum attempt count that can be tested.

Specifically, `POST /payments` or `POST /reservations` timing out **does not prove the server did not process the request**. If the API supports `Idempotency-Key`, the key must remain stable for the same operation across attempts and the server must genuinely guarantee idempotent handling. If unsupported, you must query or reconcile state before recreating side effects.

## 11. Security: Sharing Does Not Mean Sharing Credentials

Each target system has its own security boundary. When configuring clients:

- Always prefer HTTPS; keep certificate and hostname verification enabled. Never use a "trust-all" `TrustManager` to fix TLS errors.
- Only use trust stores, client keys, and mTLS identities corresponding to authorized upstreams; have a policy for rotating certificates.
- Use Bearer tokens in per-request headers fetched from a secret/token management source; do not log tokens or place them in query strings.
- If using `HttpClient.Builder.authenticator(...)` or `cookieHandler(...)`, treat them as client-level state/scope and evaluate sharing risks across hosts or tenants.
- Pin destinations or enforce an allowlist of permitted hosts/schemes; do not send a client carrying credentials to user-controlled URLs.
- Monitor 3xx responses and validate `Location` before following automatically; the `Redirect.NEVER` policy in the examples helps prevent unintended credential forwarding.
- Do not write raw `Authorization` headers, private keys, full queries containing personal data, or sensitive bodies into logs/traces.

A gateway should expose **business APIs** like `inventory.getAvailableStock(sku)`, rather than letting every caller assemble URLs and sensitive headers manually. Transport configuration stays centralized, easy to audit, and easy to test.

## 12. Observing the Effectiveness of Client Reuse

Simply checking "used a singleton" is not enough to conclude an integration operates well. You must observe latency, errors, and actual load:

| Signal | Purpose | Notes |
| --- | --- | --- |
| Total operation duration | See latency experienced by business flow | Includes quota wait, attempts, retries, parsing |
| Per-HTTP-attempt duration | Identify which request caused slowness | Record attempt number and dependency |
| In-flight request count | Detect load piling up on upstream | Enforce per-dependency limits |
| Connect timeout, request timeout | Distinguish connection errors from response delays | Do not merge all timeouts into one error |
| HTTP 429/5xx counts | Detect rate limits/upstream incidents | Categorize by method and route template |
| Actual HTTP version | Verify HTTP/2 negotiation | Obtained from `HttpResponse.version()` |
| Retry count, backoff, final outcome | See if retries help or amplify load | Count even when the final attempt fails |
| CPU/threads/sockets and network resources | Spot configurations with abnormal overhead | Use JFR, OS metrics, suitable APM |

JDK `HttpClient` does not expose the same set of public pool metrics as every external HTTP client. You can instrument at the gateway layer, use available runtime/JFR/OS tools, and measure at the server/proxy side; do not claim you can directly read `activeConnections` or `pendingAcquire` from a portable `HttpClient` API.

Example structured log when a GET fails:

~~~json
{
  "dependency": "inventory",
  "method": "GET",
  "route": "/api/stocks",
  "status": 503,
  "attempt": 2,
  "elapsed_ms": 740,
  "http_version": "HTTP_2",
  "outcome": "upstream_unavailable",
  "trace_id": "4d1e...a91b"
}
~~~

The illustrative log contains no tokens, cookies, SKUs, or JSON bodies. If a correlation ID is needed in headers to link traces, generate it at the operation scope and pass it per request; protect user-identifying information.

## 13. Testing Configuration and Lifecycle Against Abnormal Network Errors

Use a mock HTTP server or test environment where responses, delays, and connection failures can be controlled. Tests must verify **behavior**, not just object identity of `HttpClient`.

| Scenario | How to Simulate | What to Prove |
| --- | --- | --- |
| Multiple sequential GETs | Return 200 JSON quickly | Gateway keeps one shared client; requests and tokens are accurate per call |
| Multiple parallel GETs | Send concurrently, server replies with delay | No mixing of tokens/correlation IDs; concurrency limit truly takes effect |
| Token rotation | Supplier returns a new token after prior call | New request uses new token without creating a new client |
| HTTP/1.1 response | Mock server only supports 1.1 | Client prefers 2 but handles 1.1 responses normally |
| Redirect to another host | 302 + `Location` outside allowlist | Does not automatically forward Bearer token to another host |
| Proxy error or unreachable | Mock proxy refuses/drops | Error is classified properly; connect timeout is reasonable |
| Invalid TLS certificate | Mock TLS server with invalid cert | Client refuses connection; does not skip verification |
| Slow response | Delay exceeds request timeout | Transaction stops within budget; metric records timeout |
| 503 then 200 | Mock returns transient error then succeeds | Finite retries, backoff/jitter, and deadline are honored |
| Large response body | Return payload exceeding limit | Does not hold unbounded body in memory or lack control |
| Partially read stream | Use `ofInputStream` and cancel midway | Stream is closed; does not hold socket forever |
| POST processed but response lost | Server persists transaction then drops connection | Retry does not create duplicate transaction when idempotency is designed |
| Overloaded gateway | Multiple callers exceed quota | Fails fast on overload; does not spawn unbounded requests |

### A/B Experiment on Client Lifecycle

In a dedicated benchmark environment, keep the same load and same upstream to compare:

1. Approach A: creating a new `HttpClient` inside every call.
2. Approach B: initializing `HttpClient` once and reusing it for all compatible calls.
3. Measure p50/p95 latency, throughput, CPU, new connections, and TLS handshakes if observability tools support it.
4. Repeat after increasing concurrency and mock server latency.

Results depend on the environment, protocol, connection keep-alive duration, and upstream capacity. Do not invent fixed improvement percentages. If using HTTP/2, explain why a low connection count can still serve many concurrent in-flight requests.

## 14. Practical Exercise: Designing a ClientRegistry for Three Upstreams

**Problem:** Build a `ClientRegistry` or dependency injection configuration to supply clients for inventory, payment, and partner. Only build transport configurations that are genuinely distinct; keep request-specific fields in the gateway.

Requirements:

1. Draw a policy matrix for each upstream: origin, TLS/mTLS, proxy, connect timeout, HTTP version, redirects, credential scope, and max in-flight limit.
2. Initialize clients at application startup; prove concurrent calls to the same upstream reuse the same instance.
3. Set distinct request timeouts for `GET /api/stocks` and a longer report endpoint; do not duplicate clients just because timeouts differ.
4. Obtain access tokens via a per-call token supplier mechanism; do not hard-code tokens or store mutable user tokens in a singleton client.
5. Limit total concurrent calls to inventory; enforce an end-to-end deadline including quota wait time.
6. Decode HTTP statuses and headers/bodies, classifying 401, 429, 503, timeouts, SSL failures, and invalid data.
7. Design retries only for safe cases; for payment POSTs, demonstrate idempotency key/reconciliation.
8. Handle shutdown and close streaming bodies properly per the JDK version in use.
9. Run the network fault test matrix, record latency, timeout, and retry metrics; prove no credentials appear in logs.

Result template:

| System | TLS/Proxy Policy | Where Is Client Shared? | Connect/Request Timeout | Max In-Flight | Error Strategy |
| --- | --- | --- | --- | --- | --- |
| Inventory | *(fill in)* | *(fill in)* | *(fill in)* | *(fill in)* | *(fill in)* |
| Payment | *(fill in)* | *(fill in)* | *(fill in)* | *(fill in)* | *(fill in)* |
| Partner | *(fill in)* | *(fill in)* | *(fill in)* | *(fill in)* | *(fill in)* |

### Self-Check Questions

1. Why does creating a new `HttpClient` per API call typically increase connection overhead, even when the endpoint does not change?
2. Can you use the same `HttpClient` to call two different hosts? When should you separate them?
3. Why does `HttpRequest` hold per-request tokens while `HttpClient` holds proxy/TLS policies?
4. Does a 1-second connect timeout guarantee a request finishes within 1 second?
5. Why does `version(HTTP_2)` not mean every response uses HTTP/2?
6. Why does sharing one client not guarantee the number of in-flight requests is bounded?
7. When using `BodyHandlers.ofInputStream()`, what action is required to avoid holding resources for a long time?
8. Why does a timeout after a POST not prove the server did not execute the transaction?
9. If the system uses per-user Bearer tokens, should the current token be stored in a mutable field of a singleton gateway?
10. When switching from `send` to `sendAsync`, which resources still need limiting and monitoring?

**Completion Criteria:** The learner can distinguish **client-level** configuration from **request-level** data, initialize clients at application lifecycle boundaries, intentionally share clients per target system transport policy, manage timeouts and concurrency, protect credentials, observe errors, and prove behavior with tests. This forms the foundation for operating any integrated HTTP client, whether built on plain Java, Spring `RestClient`, or `WebClient`.
