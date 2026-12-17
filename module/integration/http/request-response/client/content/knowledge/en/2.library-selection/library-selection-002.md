# Comparing JDK HttpClient, Apache HttpClient, and OkHttp

## 1. Context and Objectives

In a service-integration application, the HTTP client is responsible for building requests, establishing connections, sending headers/bodies, receiving responses, and translating network errors into signals the application can handle. Choosing the right library directly affects operational resilience when a target service is slow, drops connections, returns HTTP 429/503, or experiences traffic spikes.

This lesson belongs to the **Library Selection** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Its scope is comparing three popular Java options: **JDK HttpClient**, **Apache HttpClient**, and **OkHttp**, while connecting reliable HTTP client design to URIs, headers, methods, authentication, timeouts, retries, connection management, observability, and network error testing.

After this lesson, you will be able to:

- Distinguish the API models, HTTP/2 support, synchronous/asynchronous capabilities, and connection management of the three libraries.
- Configure timeouts, release response bodies, classify errors, and design safe retries.
- Choose a library based on real requirements, operational capabilities, and test-verified evidence rather than performance guesswork.
- Recognize the relationship between foundational HTTP clients and Spring's `RestClient`/`WebClient` abstractions.

**Version conventions:** Examples use Java 21 (the JDK HttpClient API has been available since Java 11), **Apache HttpClient 5.x**, and **OkHttp 4.x/5.x** with standard Java APIs. Apache HttpClient 4.x has different packages and configuration from 5.x; during implementation, verify against your project's actual version and dependency/BOM.

## 2. Three Libraries Solving the Same Problem with Different Focuses

| Criterion | JDK HttpClient | Apache HttpClient 5.x | OkHttp |
|---|---|---|---|
| Provenance | Built into the JDK; no extra HTTP client dependency needed | External library, Apache HttpComponents ecosystem | External library by Square |
| Core API | `HttpClient`, `HttpRequest`, `HttpResponse`; `send` and `sendAsync` | Separate **Classic** (blocking) and **Async** API branches | `OkHttpClient`, `Request`, `Call`, `Response`; `execute` and `enqueue` |
| HTTP/1.1 and HTTP/2 | Supports both; negotiated with the server | Classic is primarily HTTP/1.1; HTTP/2 uses the async/appropriate HttpClient 5 components | Supports HTTP/1.1 and HTTP/2 when negotiated |
| Connection pool | Internal connection reuse; fewer public configuration knobs | Detailed configuration for pool and total/per-route connection limits | `ConnectionPool`, `Dispatcher`, and connection reuse with a relatively concise API |
| Notable timeouts | Connect timeout; per-`HttpRequest` timeout | Pool acquire timeout, connect timeout, response/socket timeout (depending on configuration) | Connect, read, write, and call timeouts |
| Blocking / async execution | `send` / `sendAsync` with `CompletableFuture` | `CloseableHttpClient` / `CloseableHttpAsyncClient` | `Call.execute` / `Call.enqueue` with callbacks |
| Typical strengths | Lightweight, minimal dependencies, integrates cleanly with standard Java | Deep transport/pool/proxy control and operational configurability | Concise API, interceptors, `EventListener`, convenient HTTP/2 |
| Costs to consider | Fewer transport-customization hooks | Many concepts/settings; must pick Classic vs. Async properly | External dependency; callback model must be integrated carefully with the application |

This table reflects API capabilities and configurability, **not a speed ranking**. Actual latency and throughput also depend on TLS, DNS, HTTP/2, body size, how responses are consumed, host count, pool configuration, and server characteristics.

### 2.1. JDK HttpClient: Default Choice for Moderate Requirements

JDK HttpClient has a fairly clear immutable API: create a shared client, create a request per call, and receive an `HttpResponse<T>` with an appropriate `BodyHandler<T>`. `sendAsync` returns a `CompletableFuture`, which is convenient when the application already uses a future model. The library supports HTTP/2 and TLS according to JDK and server capabilities.

The trade-off is that tuning the pool or deeply observing individual connection phases is not as direct as in the two specialized libraries. If you need very specific pooling policies, complex proxy setups, or fine-grained network hooks, further evaluation is required.

### 2.2. Apache HttpClient 5.x: Focused on Transport Control

Apache HttpClient offers a rich connection-management configuration system, making it well-suited when you need total/per-route connection limits, pool acquisition timeouts, proxies, authentication, and low-level network tuning.

You must distinguish between **Classic** and **Async**. The `CloseableHttpClient` pattern shown below is blocking and suits thread-per-request or bounded virtual-thread models. When you need Apache's async architecture and HTTP/2, you must choose the proper async client/API; you cannot simply rename a Classic method and treat it as non-blocking.

### 2.3. OkHttp: Concise API and Clear Observability Hooks

OkHttp bundles core configuration in a typically shared `OkHttpClient`, while each request creates a separate `Call`. `Interceptor` is useful for headers, controlled logging, authentication, or modifying requests/responses; `EventListener` supports observing DNS, connect, TLS, and call phases.

`enqueue` runs asynchronously via callbacks; this is **not synonymous** with end-to-end reactive backpressure. If the application uses `CompletableFuture`, Reactor, or coroutines, an adapter layer plus proper cancellation and concurrency limits are still needed.

## 3. The Same GET Request Across Three APIs

Assume integration with endpoint `GET https://api.example.com/orders/42`, sending `Accept: application/json`. All three examples reuse one client across multiple requests in the application and read the body as a string because the illustrative payload is small. For large files or streaming responses, see Section 5.5.

### 3.1. JDK HttpClient

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class JdkClientExample {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .version(HttpClient.Version.HTTP_2)
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public static void main(String[] args) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/orders/42"))
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response =
                CLIENT.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP " + response.statusCode());
        System.out.println(response.body());
    }
}
```

- `connectTimeout` bounds establishing a new connection; `request.timeout` sets a limit for that specific request. They do not replace enforcing a business deadline at the calling layer.
- `version(HTTP_2)` is a preference; the actual connection may fall back to HTTP/1.1 depending on peer support and negotiation.
- `send` blocks the calling thread; `sendAsync(request, BodyHandlers.ofString())` returns a future. When cancelling a future or hitting a timeout, verify actual cancellation and resource behavior for your JDK version.

### 3.2. Apache HttpClient 5 Classic

The Maven/Gradle dependency coordinates are `org.apache.httpcomponents.client5:httpclient5`. The following example illustrates declaring pool and timeouts across two layers: **connection management** and **per-request**.

```java
import java.nio.charset.StandardCharsets;

import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.ClassicHttpResponse;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.util.Timeout;

public class ApacheClientExample {
    public static void main(String[] args) throws Exception {
        var manager = PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(ConnectionConfig.custom()
                        .setConnectTimeout(Timeout.ofSeconds(3))
                        .build())
                .build();

        RequestConfig config = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(5))
                .build();

        // Create once at application startup; close on application shutdown.
        try (CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(config)
                .build()) {

            HttpGet request = new HttpGet("https://api.example.com/orders/42");
            request.setHeader("Accept", "application/json");

            try (ClassicHttpResponse response =
                    client.executeOpen(null, request, null)) {
                HttpEntity entity = response.getEntity();
                String body = entity == null ? ""
                        : EntityUtils.toString(entity, StandardCharsets.UTF_8);
                System.out.println("HTTP " + response.getCode());
                System.out.println(body);
            }
        }
    }
}
```

- `setMaxConnTotal` limits total pooled connections, and `setMaxConnPerRoute` limits connections per route. These limits must be sized according to actual traffic.
- `connectionRequestTimeout` bounds waiting to lease a connection from the pool; `connectTimeout` applies to new connections; `responseTimeout` controls waiting for a response according to HttpClient 5 semantics. **Do not assume `responseTimeout` is an overall task deadline.**
- `ClassicHttpResponse` and `CloseableHttpClient` must be closed according to their lifecycle. In a real application, the client lives at service/application scope rather than rebuilding the pool for every request.

**API note:** Do not mix `org.apache.http.*` imports (HttpClient 4.x) into HttpClient 5.x code; 5.x uses the `org.apache.hc.*` namespace. Retry/SSL options and response-opening methods vary across specific 5.x releases, so check the Javadoc of your pinned version.

### 3.3. OkHttp

The dependency coordinates are `com.squareup.okhttp3:okhttp`. The example below uses timeout configuration supported by OkHttp's standard Java API.

```java
import java.util.concurrent.TimeUnit;

import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public class OkHttpExample {
    private static final OkHttpClient CLIENT = new OkHttpClient.Builder()
            .connectTimeout(3, TimeUnit.SECONDS)
            .readTimeout(5, TimeUnit.SECONDS)
            .writeTimeout(5, TimeUnit.SECONDS)
            .callTimeout(8, TimeUnit.SECONDS)
            .build();

    public static void main(String[] args) throws Exception {
        Request request = new Request.Builder()
                .url("https://api.example.com/orders/42")
                .header("Accept", "application/json")
                .get()
                .build();

        try (Response response = CLIENT.newCall(request).execute()) {
            ResponseBody body = response.body();
            String text = body == null ? "" : body.string();
            System.out.println("HTTP " + response.code());
            System.out.println(text);
        }
    }
}
```

- `callTimeout` sets a time limit on an entire `Call`, including processing phases and internal redirects/retries; `readTimeout` and `writeTimeout` apply to individual I/O operations and are not a total business deadline across multiple calls.
- Each `Call` can only be executed once. Create a fresh `newCall(request)` for a new call or retry.
- You must close `Response`/`ResponseBody`. `body.string()` consumes the content once and loads the entire payload into memory; do not call it again to read a second time.

## 4. Looking Properly at the Connection Lifecycle

A successful request does not necessarily open a new TCP/TLS connection. The client attempts to acquire a valid idle connection from the pool, reusing it or creating a new one within configured limits. HTTP/2 allows multiplexing multiple streams over a single connection depending on client and server capabilities; however, that does not mean the number of open connections is always one.

```mermaid
flowchart LR
    A[Application creates Request] --> B[Timeout / retry policy]
    B --> C[Shared HTTP client]
    C --> D{Suitable connection available?}
    D -->|Yes| E[Reuse connection]
    D -->|No| F[DNS / TCP / TLS]
    E --> G[Send request / receive response]
    F --> G
    G --> H[Read or stream body]
    H --> I[Close response / return resource to pool]
```

Three principles apply to all three libraries:

1. **Reuse the client:** Initialize the client/pool at application scope or per specific upstream configuration. Do not create a new client per request if you want keep-alive, TLS session reuse, and connection pooling.
2. **Consume or close the body:** With JDK, remember to close the `InputStream` when using `BodyHandlers.ofInputStream()`; with Apache, close the response and properly consume the entity; with OkHttp, close `Response` via try-with-resources. Failing to release the body can exhaust the connection pool and stall subsequent requests.
3. **Shut down cleanly:** Wait for in-flight requests to finish or cancel them according to policy, then release client/pool/executor resources if managed by the application. Do not close a shared client after every single call.

**Pool limits are not total request limits.** The pool limits the number of connections, whereas concurrent requests can differ (especially over HTTP/2). You should enforce concurrent-call limits, queuing, and backpressure at the integration layer. Apache provides per-route limits directly; OkHttp has `Dispatcher` for asynchronous calls; with JDK, manage concurrency at the application layer when needed.

## 5. Differences That Determine Reliability

### 5.1. Timeouts Must Specify Their Scope

| Phase / Limit | JDK HttpClient | Apache HttpClient 5 Classic | OkHttp |
|---|---|---|---|
| Establishing a new connection | `HttpClient.Builder.connectTimeout` | `ConnectionConfig.connectTimeout` | `connectTimeout` |
| Waiting to acquire a connection from the pool | No directly exposed per-request API equivalent | `RequestConfig.connectionRequestTimeout` | No API-level "lease" timeout equivalent |
| Waiting for / reading response | Request timeout; body handler and data-receipt mechanism determine completion | `RequestConfig.responseTimeout`; socket timeout can be configured separately | `readTimeout` |
| Writing request body | No separate write-timeout setter like OkHttp | Depends on socket/configuration and I/O model | `writeTimeout` |
| Limit on an entire single call | `HttpRequest.timeout` for that request; check semantics for streaming/cancel | Often requires application-layer deadline/cancellation to cover all phases | `callTimeout` across the entire `Call` |

For example, if a business requirement mandates a result within **8 seconds** max: setting only a 3-second connect timeout and a 5-second read timeout is **not enough** to guarantee total time under 8 seconds when DNS, pool wait, multiple reads, redirects, or retries occur. The design should enforce an **end-to-end deadline** at the calling layer, allocate a time budget per attempt, and stop retrying when insufficient time remains.

Verify timeouts with tests that intentionally introduce **slow handshakes, slow headers, and slow body chunks**; do not infer outcomes from setting names alone, as semantics can vary across libraries and versions.

### 5.2. HTTP Status Codes and I/O Errors Are Two Different Signals

All three libraries normally allow retrieving the HTTP response when the server returns 4xx/5xx, instead of automatically turning every error status into an exception.

- **HTTP 2xx:** Process the payload according to the API contract; 204 has no body, 206 is partial content.
- **HTTP 3xx:** Decide whether to allow redirects; watch for host changes, method changes, and sensitive headers.
- **HTTP 400/401/403/404/409/422:** Usually request or business errors; do not retry blindly. 401 may tie into a bounded token-refresh flow.
- **HTTP 408/429/502/503/504:** Possibly transient; retry only if the method/operation is safe and within the time budget and server policy.
- **I/O errors:** DNS failure, connection refused/reset, TLS handshake failure, timeout, cancelled request. Classify these to decide on retries, alerts, and error reporting; certificate/TLS failures usually require fixing configuration rather than retrying.

Map errors to a common boundary model, such as `UpstreamHttpError(status, safeBody)`, `NetworkTimeout`, `TlsFailure`, and `Cancelled`. Avoid hiding every case under a generic `RuntimeException("HTTP failed")`, which loses diagnostic signals and leads to wrong retry behavior.

### 5.3. Retries Need an Explicit Policy, Not Reliance on "Library Defaults"

Libraries differ in their default auto-recovery, redirect, and retry mechanisms depending on version and configuration. For instance, OkHttp's `retryOnConnectionFailure` targets certain connection failures; it is **not** a contract to "auto-retry every HTTP 500." Apache has a configurable retry strategy, while JDK has its own internal behavior for specific situations. If the application needs identical rules across three backends, implement and enforce the policy at the **integration layer** and review built-in retries to avoid multiplying attempts.

A reference policy:

1. Retry only operations that are idempotent under the real contract: usually GET/HEAD; for PUT/DELETE check server semantics. Retry POST only when a safety mechanism like an **idempotency key** is supported by the server.
2. Retry only errors on an approved list, such as a connection reset before receiving a response or HTTP 429/502/503/504. If the server might have processed the request while the client lost the response, you must control side effects and duplication.
3. Cap the **total number of attempts** and the deadline; use exponential backoff with jitter to avoid thundering herds; honor `Retry-After` (seconds or HTTP-date) when present.
4. Never retry invalid certificates, malformed URLs, non-replayable bodies, business 4xx errors, or user-cancelled requests.
5. Emit `attempt_count`, `retry_reason`, and `final_outcome` metrics. A request that succeeds after a retry should still be tracked as a signal of upstream instability.

Example policy: `maxAttempts=3` **including the initial call**, backoff of 200 ms then 400 ms with jitter, and an 8-second business deadline. These numbers are only a starting point to test against real SLOs; no single timeout/retry set fits every service.

### 5.4. Authentication, Headers, TLS, and Redirects

- **Headers & URI:** Encode query parameters properly; never concatenate unencoded data directly into URL strings. Attach `Authorization: Bearer …` per request scope or via an interceptor/wrapper that ensures it never leaks to another host.
- **Tokens:** Control concurrency during token refresh so multiple requests do not refresh simultaneously; prevent infinite loops when the server returns 401.
- **TLS:** Use standard certificate and hostname verification, and configure truststores/mTLS when required by a partner. Never "fix" errors using trust-all certificates or by disabling hostname verification.
- **Redirects:** Control cross-domain redirects, especially for requests carrying `Authorization`, cookies, or bodies; consider disabling automatic redirects for APIs with strict rules.
- **Proxies:** Apache offers many detailed configuration options; JDK and OkHttp also support proxies. Test both CONNECT tunnels and proxy authentication if used in your enterprise environment.

### 5.5. Streaming, Memory, and Releasing Responses

The examples in Section 3 read the entire JSON response as a string for clarity. That approach is unsuitable if a partner returns a multi-hundred-MB file, unbounded JSON, or an indefinite stream.

- JDK: consider `BodyHandlers.ofInputStream()` or `ofFile()`; close the stream after use.
- Apache Classic: read `HttpEntity` as a bounded stream and close the response; for the async API, use the corresponding consumer model.
- OkHttp: obtain the stream from `ResponseBody.byteStream()`, read within bounds, and close `Response`.

Enforce response size limits, verify `Content-Type`, and avoid unbounded JSON deserialization. For non-replayable request bodies, either exclude them from automatic retries or design controlled body regeneration.

## 6. Observability, Measurement, and Testing

A reliable client should tell you **where it is slow**, not just the total API call duration.

| Signal | How to Leverage It |
|---|---|
| Success rate and status by endpoint | Separate 2xx, 4xx, 429, and 5xx; do not turn every 4xx into an infrastructure incident |
| p50/p95/p99 latency and timeouts | Track by upstream, method, and operation type; distinguish business deadlines from read/connect errors |
| Concurrency, connection pool, pool wait time | Especially useful with Apache when tuning max-total and per-route limits |
| DNS, connect, TLS, request/response | OkHttp `EventListener` provides per-phase hooks; Apache has contexts/interceptors and transport observability; JDK usually needs wrappers and appropriate instrumentation |
| Retry count and retry success rate | Detect retry storms, overloaded upstreams, and multi-layer attempt multiplication |
| Trace/correlation ID | Attach spans for outbound calls and propagate `traceparent` or correlation headers per system standards |

Log security: **never log tokens, Cookies, passwords, secrets, PII, or sensitive bodies**. If logging URIs, redact query parameters containing secrets. Use low-cardinality tags (route templates instead of raw IDs) to avoid exploding metrics systems.

Use a mock server such as **MockWebServer** or **WireMock** to test all three clients over real HTTP without depending on external services. A valuable test suite includes:

| Simulated Scenario | What to Verify |
|---|---|
| 200 small JSON and 204 no body | Correct status reading, empty-body handling, and charset |
| 400/401/429/503 with `Retry-After` | Error classification, policy-compliant retries, no secret logging |
| Server slow to send headers or streaming chunks very slowly | Actual timeouts and overall deadline; whether request cancellation frees resources |
| Server closes socket mid-request/response | I/O error detection and retry safety check |
| 50–200 concurrent requests to multiple hosts | Pool/concurrency, queuing, sockets, p95/p99, and resource limits |
| Invalid TLS certificate or proxy rejection | TLS not bypassed, root cause recorded, no infinite retries |
| Cross-host redirect, large body, unread response | Sensitive headers check, memory usage, and connection return |

In benchmarks, use the same payload, same server, same TLS/keep-alive/HTTP version, warm up the JVM and connection pool, and measure **latency distribution, throughput, CPU, allocations, and open sockets**. A single localhost run is not enough basis to conclude which library is faster in production.

## 7. Choosing by Scenario

### Scenario A — Simple Java Service Calling a Few Standard APIs

**Evaluate JDK HttpClient first** if the application already runs a suitable JDK, needs GET/POST, TLS, HTTP/2, basic async futures, and has no highly specialized pool/proxy demands. The main benefit is avoiding extra dependencies while keeping standard Java APIs; you still need a shared wrapper for auth, error mapping, retries, and observability.

### Scenario B — Multi-Partner Integration Gateway with High Load and Per-Host Limits

**Evaluate Apache HttpClient 5 first** if you need per-route connection quotas, pool wait timeouts, proxies, and detailed transport control. This is especially useful when one slow upstream must not exhaust resources for other upstreams. If goals include HTTP/2 or non-blocking I/O, choose the appropriate Async branch and benchmark it separately.

### Scenario C — SDK or Service Wanting Interceptors and Network Event Hooks

**Evaluate OkHttp first** if you need a concise API, header/auth integration via interceptors, detailed phase observability via `EventListener`, and convenient HTTP/2. Design the `Call` lifecycle and cancellation/dispatcher rules clearly, especially when integrating with thread pools or asynchronous frameworks.

### Scenario D — Spring Applications

**Spring RestClient** is a framework-level synchronous HTTP API; it can use a request factory backed by JDK HttpClient or Apache HttpComponents depending on your Spring version and chosen dependencies. **Spring WebClient** is a reactive API, typically paired with Reactor Netty. Do not assume the three libraries covered here can directly swap out `WebClient`'s backend with a single setting; inspect the actual adapter, concurrency model, and lifecycle.

Here, decide first on the **application processing model** (blocking, virtual threads, async future, reactive) and operational requirements; only then select the matching API and client transport.

### Short Decision Tree

```mermaid
flowchart TD
    A[Load, deadline, and call model defined?] --> B{Need deep pool / route / proxy control?}
    B -->|Yes| C[Evaluate Apache HttpClient 5]
    B -->|No| D{Need detailed interceptors / EventListener?}
    D -->|Yes| E[Evaluate OkHttp]
    D -->|No| F[Evaluate JDK HttpClient]
    C --> G[Test network errors and benchmark]
    E --> G
    F --> G
    G --> H[Select by SLO, maintainability, and complexity]
```

This tree is a **starting point for evaluation**, not a mandatory verdict. The same project can meet its SLOs with any of the three libraries.

## 8. Verification-Driven Selection Lab

**Prompt:** Build an adapter calling `GET /inventory/{sku}` and `POST /reservations` against a mock service. Requirements: 2-second overall deadline for GET, max 3 attempts, 429 response with `Retry-After`, POST must include a server-recognized idempotency key, no token logging, and max 20 concurrent requests per upstream.

Step-by-step execution:

1. Write an application interface `InventoryGateway` so business code does not depend on JDK/Apache/OkHttp. Define a success response and error types `Timeout`, `Unavailable`, `ClientError`, and `Cancelled`.
2. Implement one backend using JDK HttpClient, then try Apache or OkHttp. Reuse the client, close bodies properly, and map HTTP statuses clearly.
3. Use a mock server to emit 200, 429, 503, socket drops, 3-second slow responses, and 50 concurrent requests; record attempt counts, p95 latency, and failed request counts.
4. Tune pool/concurrency and retries to meet the deadline. If all three fit, compare code simplicity, dependencies, and the team's debugging capability.
5. Explain with metrics why the final choice meets the requirements, while explicitly noting the limitation when the upstream processes a POST and the response is lost.

**Completion criteria:** No POST retries that cause duplicate side effects; GET stops at the deadline; responses are closed on errors; concurrency is bounded; logs contain no credentials; abnormal conditions emit metrics/traces for diagnosis.

## 9. Common Pitfalls

- **Creating an HTTP client per request:** Loses pool benefits, increases TCP/TLS handshakes, and complicates thread/socket management.
- **Assuming HTTP 500 always throws an exception:** Misses status checks, leading to ambiguous parse errors or wrong results.
- **Setting only a connect timeout:** Requests can still stall waiting on the pool, receiving slow bodies, or retrying too long.
- **Retrying every POST:** Can create duplicate orders or transactions when the server processed the request but the response was lost.
- **Forgetting to close responses/bodies:** Exhausts the pool, increases latency, and causes hard-to-reproduce failures under load.
- **Equating async with reactive:** Callbacks/futures do not automatically provide backpressure, concurrency limits, or end-to-end cancellation.
- **Comparing Apache 4.x with Apache 5.x code:** Wrong namespaces/APIs; timeout, retry, and HTTP/2 configurations can differ substantially.
- **Choosing a library for being "fastest" in an isolated benchmark:** Ignores TLS, p99, failover, HTTP versions, operations, and maintenance complexity.

## 10. Knowledge Summary

- **JDK HttpClient** is a lean foundational choice built into the JDK and sufficient for many standard Java applications.
- **Apache HttpClient 5** fits when fine-grained pool/route/proxy management and transport tuning are needed; make sure to choose Classic vs. Async properly.
- **OkHttp** provides a concise API, interceptors, and useful event hooks, especially when call-lifecycle visibility and HTTP/2 are needed.
- Regardless of library choice, reliability primarily comes from **explicit deadlines, conditional retries, proper auth/TLS, response lifecycle management, load limits, metrics/traces, and network-fault tests**.

**Self-check questions:** Why is `readTimeout = 5s` insufficient to guarantee a call finishes within 5 seconds? What happens if a POST is processed by the server but the client receives a `connection reset`? Why does Apache's `connectionRequestTimeout` matter when the connection pool is saturated? Answering these three questions is an important step before choosing a library for a real integration system.
