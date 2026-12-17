# Application Interceptors and Network Interceptors

When implementing an HTTP client with **OkHttp**, an application may need to attach a correlation ID, log API call duration, track retries/redirects, count actual network requests, or inspect response headers. The exact same logic placed in an **application interceptor** versus a **network interceptor** can execute a different number of times and observe different requests and responses.

For instance, a GET served entirely from the HTTP cache passes through application interceptors but **never reaches network interceptors**. A GET redirected twice usually passes through an application interceptor once, while a network interceptor may observe three HTTP exchanges. Using interceptor invocation counts to count business requests or generate idempotency keys leads to inaccurate metrics and unpredictable behavior.

This lesson belongs to the **OkHttp** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, aiming to design reliable HTTP clients for service integration: URIs, headers, authentication, timeouts, retries, connection pooling, observability, and abnormal network testing. It focuses on OkHttp's interceptor mechanism, using Java examples with common **OkHttp 4.12.x** APIs; if using OkHttp 5.x, select matching artifacts, versions, and verify corresponding APIs.

> **Foundational rule:** application interceptors observe and act at the **boundary of an OkHttp call**; network interceptors observe **each HTTP exchange actually sent over the network**. Never assume one invocation of `Interceptor.intercept()` equals one wire request or one succeeded business transaction.

## 1. Distinguishing Call, HTTP Exchange, and Interceptor

A **Call** in OkHttp represents a request submitted by the application via `OkHttpClient.newCall(request)`. A Call may complete after one HTTP exchange or trigger additional exchanges due to redirects, re-authentication, or connection recovery. An HTTP cache may also serve a response with zero network exchanges.

An **HTTP exchange** is a single request/response round trip at the HTTP layer with a specific endpoint. Exchanges belonging to one Call may use one connection or several, depending on the connection pool, routes, HTTP/1.1 vs. HTTP/2, and network conditions.

An **Interceptor** executes logic around `chain.proceed(request)`. It can inspect or transform requests, read response metadata, handle I/O failures, and record metrics. Interceptor registration order matters because each interceptor wraps the remainder of the chain downstream.

| Concept | Unit to Count | Meaning |
| --- | --- | --- |
| Logical operation | Business ID such as `order-42` | An application task; may span multiple OkHttp Calls |
| OkHttp Call | `newCall(request)` followed by `execute()` or `enqueue()` | One OkHttp call with internal retries/redirects/caching per policy |
| Network exchange | One request actually sent to a server | May be greater than or equal to 0 per Call |
| Connection | TCP/TLS channel, or transport-level connection | Can be reused across multiple exchanges |
| Application interceptor invocation | One pass through the Call's application interceptor chain | Appropriate for measuring requests at the Call level |
| Network interceptor invocation | One pass through an exchange's network interceptor chain | Appropriate for observing actual wire exchanges |

**OkHttp does not automatically retry all error status codes.** Redirects and certain connection errors can be handled per configuration; statuses like `503` are not necessarily retried automatically. Application-level retry decisions must also weigh method and body safety/idempotency.

## 2. Position in the Interceptor Chain

Conceptual model matching typical OkHttp 4.x structure:

```mermaid
flowchart TD
    A[App calls newCall and execute/enqueue] --> B[Application interceptors]
    B --> C[Retry / follow-up, e.g. redirect or 401]
    C --> D[Bridge: adds headers, cookies, gzip]
    D --> E{Can HTTP cache satisfy?}
    E -->|Yes, cache hit| F[Response from cache]
    E -->|No or needs validation| G[Select route and connection]
    G --> H[Network interceptors]
    H --> I[Send request to server, receive HTTP response]
    I --> H
    H --> E
    E --> D
    D --> C
    C --> B
    B --> J[App receives response or exception]
    F --> D
```

This is an **explanatory diagram**, not an API guarantee of internal layer names or exact ordering across all versions. Key takeaways:

- Application interceptors sit **outside** standard caching, retry, and redirect mechanisms. For a single executed Call, each registered application interceptor typically runs **once**, regardless of how many network exchanges follow.
- Network interceptors sit on the network-exchange side. When the cache serves a response without contacting the server, **network interceptors do not run**.
- When following redirects or opening follow-up exchanges, network interceptors can run repeatedly with the **URL and headers of each wire send**.
- Internal layers may inject required headers, manage cookies, and apply transparent compression/decompression. Consequently, metadata seen at the two interceptor levels can differ.
- If DNS/TCP/TLS fails **before reaching the network interceptor stage**, network interceptors may not run at all. That does not mean "no network failure happened."

### Example: One Call, Multiple Observations

```mermaid
sequenceDiagram
    participant App as Application
    participant AI as Application interceptor
    participant NI as Network interceptor
    participant S as HTTP server
    App->>AI: GET /old
    AI->>NI: proceed /old
    NI->>S: GET /old
    S-->>NI: 302 Location /new
    NI-->>AI: Internal follow-up
    AI->>NI: Next exchange /new
    NI->>S: GET /new
    S-->>NI: 200 OK
    NI-->>AI: Final response
    AI-->>App: 200 OK
```

"Internal follow-up" in the diagram represents OkHttp's internal orchestration; the application interceptor is **not actually invoked a second time** and does not actively call `proceed` twice. In distributed tracing, separate Call-level spans from per-network-exchange spans.

## 3. Comparison Table: Application vs. Network Interceptor

| Criterion | Application interceptor | Network interceptor |
| --- | --- | --- |
| Registration | `OkHttpClient.Builder.addInterceptor(...)` | `OkHttpClient.Builder.addNetworkInterceptor(...)` |
| Scope | One OkHttp Call from the app's perspective | Each individual network exchange |
| Full cache hit | **Runs** | **Does not run** |
| Redirect / follow-up | Typically sees initial request and final response | Sees each intermediate request and response |
| OkHttp internal retry | Does not re-run per exchange | Can re-run for each new exchange |
| Observed request | Intent modified by earlier application interceptors | Request right before wire transmission, after internal bridge enrichment |
| Observed response | Response after internal processing, possibly already decompressed | Exchange's network response, possibly still compressed |
| Connection | `chain.connection()` is typically null/absent | Can inspect selected connection via `chain.connection()` |
| `chain.proceed(...)` | May short-circuit; may call multiple times if obeying contract and closing prior responses | Must call **exactly once**; cannot short-circuit |
| Best suited for | Call-wide headers, correlation IDs, Call-level latency, shared policies | Per-exchange logs/metrics, protocol/connection inspection, wire headers |
| Unsuitable for | Counting actual network requests, observing individual redirects | Generating a fresh operation ID per exchange, handling cache-hit responses |

Both interceptor types execute on the Call's execution thread and directly affect latency. Interceptors do not automatically run on a separate dedicated executor; avoid long blocking operations or heavy payload parsing inside interceptors without explicit bounds.

### Understanding "Once" Accurately

OkHttp documentation states that application interceptors run once per Call under standard follow-up/cache flows. However, if an **application interceptor itself** invokes `proceed` multiple times, or the application spawns a new Call, inner chains execute multiple times. Never treat "runs once" as an implicit guarantee of business-level exactly-once execution.

Network interceptors observe exchanges executed by OkHttp **after an eligible connection is obtained**; if the entire call fails during DNS or connect, they may execute zero times. Never treat "network interceptor logged nothing" as proof that the application never attempted an API call.

## 4. Registering Interceptors and Reusing an OkHttpClient

Share a single `OkHttpClient` instance across requests to reuse its dispatcher, connection pool, and thread resources. Register interceptors when building the client—never construct a new builder/client per request.

Java example using OkHttp 4.12.x APIs:

```java
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

import java.io.IOException;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class CatalogGateway {
    private final OkHttpClient client = new OkHttpClient.Builder()
            .addInterceptor(chain -> {
                Request original = chain.request();
                String requestId = original.header("X-Request-ID");
                if (requestId == null || requestId.isBlank()) {
                    requestId = UUID.randomUUID().toString();
                }

                Request decorated = original.newBuilder()
                        .header("X-Request-ID", requestId)
                        .build();

                // Runs once per Call, even when served from cache.
                return chain.proceed(decorated);
            })
            .addNetworkInterceptor(chain -> {
                Request request = chain.request();
                long start = System.nanoTime();

                try {
                    Response response = chain.proceed(request);
                    long millis = TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - start);

                    // Log only host, status, and duration; never tokens or query strings.
                    System.out.printf("network host=%s status=%d durationMs=%d%n",
                            request.url().host(),
                            response.code(),
                            millis);
                    return response;
                } catch (IOException error) {
                    // Record safe error type; never convert network failure into fake HTTP 500.
                    System.err.println(
                            "network exchange failed: " +
                            error.getClass().getSimpleName());
                    throw error;
                }
            })
            .connectTimeout(2, TimeUnit.SECONDS)
            .readTimeout(3, TimeUnit.SECONDS)
            .callTimeout(5, TimeUnit.SECONDS)
            .build();

    public String getProduct(String id) throws IOException {
        // Example assumes id is already validated/encoded per API contract.
        Request request = new Request.Builder()
                .url("https://catalog.example/products/" + id)
                .get()
                .build();

        try (Response response = client.newCall(request).execute()) {
            if (!response.isSuccessful()) {
                throw new IOException("Catalog HTTP " + response.code());
            }
            if (response.body() == null) {
                throw new IOException("Catalog returned no body");
            }
            return response.body().string();
        }
    }
}
```

**Notes on the sample code:**

- `X-Request-ID` is generated in the application interceptor so internal exchanges of the same Call share one correlation ID. In production, use a unified tracing mechanism and ensure sensitive IDs are not exposed.
- The network interceptor measures the exchange's `proceed` execution, typically up to receiving response headers. **It does not necessarily include the time the application spends reading the full response body** after `proceed` returns.
- `Response` is closed via `try-with-resources` by the caller. Reading the body with `string()` suits small, bounded payloads, **not large files or streams**, as it buffers everything in memory.
- The example checks HTTP status before reading the body, while production error handling should read bounded error bodies, inspect headers (e.g., `Retry-After`), and apply domain context.
- `callTimeout` caps total Call duration per OkHttp's lifecycle, whereas `connectTimeout`/`readTimeout` apply to their respective phases. Internal retries and follow-ups also consume the `callTimeout` budget.
- Interceptor lambdas are shared across threads. If adding counters, caches, or state, use thread-safe structures or attach data to request tags—never store a current ID in a global mutable field.

**Do not confuse interceptor duration with application SLA.** A multi-service chain can spend time outside the Call, such as queueing in an executor, parsing JSON, or running business-layer retries. Measure end-to-end latency at the appropriate boundary.


## 5. Rules for `chain.proceed()`: The Most Important Difference

In both interceptor types, `chain.proceed(request)` passes control down the chain and returns a `Response` or throws `IOException`. Yet the contract at each level differs sharply.

### Application Interceptor: Can Short-Circuit or Retry Carefully When Necessary

An application interceptor **is allowed** to skip calling `proceed` and return a controlled response directly (such as a defined fallback). It can also call `proceed` multiple times, provided it closes the prior response before retrying and respects idempotency, deadlines, and retry policy.

Example **illustrating only header attachment and forwarding**, without self-retrying:

```java
import okhttp3.Interceptor;
import okhttp3.Request;
import okhttp3.Response;

import java.io.IOException;

public final class ClientVersionInterceptor implements Interceptor {
    @Override
    public Response intercept(Chain chain) throws IOException {
        Request request = chain.request().newBuilder()
                .header("X-Client-Version", "catalog-gateway/1")
                .build();

        return chain.proceed(request);
    }
}
```

If implementing a synthetic fallback response, construct a `Response` with valid request, protocol, code, message, and body/headers; never use this to mask network failures with a fake `200`. For side-effecting operations, never fabricate a "success" response when server execution is unknown.

**Incorrect manual retry example:**

```java
Response first = chain.proceed(request);
if (first.code() == 503) {
    return chain.proceed(request); // Wrong: old response is still open.
}
return first;
```

The first response must be closed before calling `proceed` again. Even after closing, **retrying 503 is not automatically safe**: check method/body replayability, `Retry-After` headers, retry budgets, idempotency keys, and the risk that the server already processed the request before failing. A cleaner architecture delegates attempts and observability to a dedicated retry policy layer instead of scattering complex retry loops across interceptors.

### Network Interceptor: Must Call `proceed` Exactly Once

A network interceptor must forward the request **exactly once** per invocation. It must never return a synthetic response without calling `proceed`, nor call `proceed` twice to retry. It executes with an established network exchange context and can inspect the connection via `chain.connection()`.

Example:

```java
import okhttp3.Connection;
import okhttp3.Interceptor;
import okhttp3.Request;
import okhttp3.Response;

import java.io.IOException;

public final class ProtocolObserver implements Interceptor {
    @Override
    public Response intercept(Chain chain) throws IOException {
        Request request = chain.request();
        Connection connection = chain.connection();

        // Inside a network interceptor, the exchange's connection is already selected.
        String protocol = connection == null
                ? "unknown" : connection.protocol().toString();

        try {
            Response response = chain.proceed(request); // Exactly once.
            System.out.printf("host=%s protocol=%s status=%d%n",
                    request.url().host(), protocol, response.code());
            return response;
        } catch (IOException failure) {
            // Do not swallow errors; caller must know the exchange did not finish.
            throw failure;
        }
    }
}
```

Do not attempt to change the request's scheme, host, or port after OkHttp has already selected a connection: in a network interceptor, the connection may already be bound to a specific route. URL or route modifications belong prior to connection selection, not inside network interceptors.

### Every Response Body Must Have Clear Ownership

- An interceptor must never call `response.body().string()` just to log and then hand the same response back to the caller: `string()` consumes the body once, leaving the caller unable to read it normally.
- Never close `Response` right before returning it if the caller still needs to read the body.
- If an interceptor **performs a retry and discards the old response**, it must close the old body/response before calling `proceed` again.
- Callers of `execute()` must close `Response` via `try-with-resources`; with `enqueue()`, `Callback.onResponse` must close it after use.
- For large/streaming bodies, avoid buffering everything in RAM just to log. If previewing a few bytes is genuinely needed, use an API like `peekBody(limit)` with a small bound and check buffering/latency impact; never log tokens, cookies, or personal data.

## 6. Cache Hits, Revalidation, and Redirects: Invocation Counts Can Diverge

Consider a client with one application interceptor and one network interceptor. The table below outlines **typical counts under the stated conditions**:

| Scenario for One Call | Application interceptor | Network interceptor | Why? |
| --- | ---: | ---: | --- |
| First GET, sent to network and succeeds | 1 | 1 | Single exchange |
| Second GET served fresh from cache | 1 | 0 | No network exchange |
| Stale cached GET, server returns `304 Not Modified` | 1 | 1 | Cache validation exchange; application can receive merged cached representation |
| GET redirected once from `/old` to `/new` | 1 | 2 | Two network exchanges |
| GET redirected twice then `200` | 1 | 3 | Three network exchanges |
| Connection fails at DNS before an exchange | 1 if Call reaches interceptor | 0 | Network interceptor never reached |
| `Cache-Control: only-if-cached` with cache miss | 1 | 0 | OkHttp may synthesize a local `504` response |
| Internal retry triggers another exchange | 1 | Increments per exchange passing network chain | Application interceptor does not re-run per exchange |

This table does not guarantee every redirect is followed: behavior depends on `followRedirects`, `followSslRedirects`, follow-up limits, status/URL, and body replayability. Likewise, connection recovery depends on method, connection state, body replayability, and `retryOnConnectionFailure`. A response returned directly by a custom application interceptor can prevent any network exchange from running.

### HTTP Caching in OkHttp Must Be Explicitly Configured

A client **does not cache responses to disk automatically just for GET**. To enable HTTP caching, configure `okhttp3.Cache` and ensure the server returns proper caching headers such as `Cache-Control: max-age=60`. Cache eligibility depends on method, headers, status, `Vary` policies, and HTTP caching semantics.

```java
import java.io.File;
import okhttp3.Cache;
import okhttp3.OkHttpClient;

// cacheDir is a dedicated directory owned by a single Cache instance;
// the application must manage lifecycle and permissions.
File cacheDir = new File("http-cache");
Cache cache = new Cache(cacheDir, 10L * 1024L * 1024L);

OkHttpClient client = new OkHttpClient.Builder()
        .cache(cache)
        .addInterceptor(new ClientVersionInterceptor())
        .addNetworkInterceptor(new ProtocolObserver())
        .build();
```

In real applications, use an OS/config-provided directory, verify write permissions, and never share the same directory across multiple active `Cache` instances. Close the cache on application shutdown and avoid caching sensitive data without understanding `Cache-Control: private/no-store` and data protection rules.

### Application Response and Network Response Can Differ in Status

Suppose the cache holds an expired `200 OK` representation with an ETag. OkHttp sends a conditional GET to the server; the server replies `304 Not Modified`. Then:

- The **network interceptor** sees the HTTP exchange returning `304`.
- The **application interceptor** may see a final `200` response whose body comes from the cache after OkHttp merges updated validation metadata.
- `Response.networkResponse()` and `Response.cacheResponse()` (when present) identify the response origin; never look at a single status in logs and assume the two interceptors are inconsistent.
- A locally synthesized cache response may lack a `networkResponse`; an unsatisfied `only-if-cached` request may be surfaced by OkHttp as `504` **without any gateway response from the network**.

If dashboards aggregate application `504` counts without distinguishing local/cache misses from network responses, operations teams may mistakenly think an actual gateway timed out. Record both status **and response origin**.

### Redirects and Final Request

With `followRedirects(true)`, the application interceptor receives the final response after OkHttp executes eligible follow-ups. `response.request().url()` may reflect the final URL, differing from the initial request URL seen by the application interceptor. Follow-up history can be inspected via `priorResponse()`, though it should not be treated as an exhaustive log of every network event or TCP failure.

Network interceptors normally see each exchange's URL in transmission order. If you need actual wire request counts caused by redirects, measure in a network interceptor or transport event instrumentation; to measure caller-perceived experience, measure in the application interceptor or caller.

## 7. Bridge, Headers, Cookies, and Transparent Gzip

OkHttp performs internal preparation before transmitting requests. Headers such as `Host`, `Connection`, `Accept-Encoding`, `Cookie`, `Content-Length`, or `Transfer-Encoding` may be added or normalized by the library based on protocol and body. Hence the two interceptor levels observe different views:

| Element | Application interceptor | Network interceptor |
| --- | --- | --- |
| `Host` and framing headers | May be absent unless set by app | Usually populated/adjusted by OkHttp before wire write |
| `Cookie` from `CookieJar` | May not appear yet in app-built request | Usually visible after cookie injection |
| Automatic `Accept-Encoding: gzip` | May not appear yet | Usually visible when OkHttp enables transparent gzip |
| Response `Content-Encoding: gzip` | Often already transparently decompressed by OkHttp | Can observe raw compressed network response |
| Correlation header added in app interceptor | Seen before `proceed` | Carried on eligible network exchanges unless stripped by follow-up policy |

**Transparent gzip** lets OkHttp add `Accept-Encoding: gzip` automatically when appropriate, decompress the payload, and adjust response metadata returned to the app. Manually setting `Accept-Encoding` or using `Range` alters decompression behavior. Never write code assuming network and application interceptors see identical `Content-Length`, `Content-Encoding`, or raw body bytes.

When computing an **HMAC signature over a request** based on final headers/bytes, signing inside an application interceptor runs **before** OkHttp adds automatic headers. Placing signing in a network interceptor also carries constraints: the connection is already chosen, and retries/redirects can alter targets/formats. Signing contracts should explicitly list canonicalized fields, confirm body replayability, and define the signing layer—never blindly sign "all wire headers" while the library can still mutate them.

### Cookies and Authentication Are Not Just Interceptors

- `CookieJar` is OkHttp's mechanism for cookies; use it to manage cookies by host/path/session rather than building an unsafe global `Cookie` header.
- `Authenticator` handles authentication challenges (`401`; and `proxyAuthenticator` for `407`) per OkHttp's contract. Keep it distinct from interceptors attaching initial tokens.
- Tokens shared across calls require thread-safe storage and lifecycle management. Never generate a fresh token per network exchange if the token represents a single logical operation.
- On cross-host redirects, enforce security policies for `Authorization`, cookies, and custom secrets. Never blindly re-attach credentials to **every** URL just because a network interceptor ran again.
- Trace IDs/correlation IDs are technical observability metadata; **idempotency keys** must be generated and held constant at the business layer across retries of the same operation—never generated per network exchange.

## 8. Counting, Timing, and Logging: Pick the Right Unit

A common pattern logs at both levels with consistent metric naming:

| Metric / Log | Recommended Layer | Why |
| --- | --- | --- |
| `client.call.started` / `client.call.completed` | Caller or application interceptor | Counts one Call, without inflating on redirects |
| `client.exchange.sent` | Network interceptor | Reflects actual HTTP exchanges sent over the wire |
| `client.exchange.status` | Network interceptor | Captures intermediate statuses like `302`/`304` |
| `client.call.final.status` | Application interceptor | Captures final status returned to the app |
| Cache hit/miss/revalidation | Use `networkResponse()`/`cacheResponse()` and cache metrics | Prevents counting cache hits as network exchanges |
| DNS/TCP/TLS/connection acquire | `EventListener` or transport instrumentation | Network interceptors do not cover all connection stages |
| Body download duration | Caller/stream wrapper or appropriate `EventListener` hooks | `proceed` may return before the body is fully read |
| Business retry attempts | Business-layer retry policy | One logical operation may span multiple Calls |
| HTTP request ID or trace span | Instrumentation aligned with Call and exchange | Links layers without double-counting operations |

**Do not measure "total body download time" solely with `System.nanoTime()` around `chain.proceed()`.** When an interceptor returns a `Response` carrying a streaming body, the caller has not consumed the body yet; the elapsed interval typically excludes downloading, decompressing, and parsing the payload.

To observe DNS, connect, TLS handshakes, connection acquired/released, request/response headers, and call failures, `okhttp3.EventListener` is the proper API. EventListener captures transport-level events invisible to HTTP interceptors. Still, ensure event listeners **never slow down or break a Call** while recording metrics or logs.

### Logging Safely

- Never log full `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, tokens in query strings, or payloads containing personal data.
- When using `HttpLoggingInterceptor` from the logging-interceptor artifact, configure `redactHeader(...)` for sensitive headers; enable `BODY` level only when approved and in controlled environments.
- For streaming, duplex, or one-shot request/response bodies, never pre-read the body and attempt to resend unless supported.
- Use URL **route templates** (e.g., `/orders/{id}`) as metric labels instead of URLs containing specific IDs to prevent high cardinality.
- Interceptors must be thread-safe. Use `AtomicInteger` or thread-safe metric registries; never use unsynchronized `int` counters across threads.

## 9. Network Errors, Cancellation, and Retries Do Not Become Success Responses

Application interceptors wrap `chain.proceed(...)`, so they catch `IOException` even when no response arrives. Network interceptors may never run if a call fails during DNS resolution or connection setup; hence never place error telemetry exclusively inside network interceptors.

```java
import okhttp3.Interceptor;
import okhttp3.Response;
import java.io.IOException;

public final class CallOutcomeInterceptor implements Interceptor {
    @Override
    public Response intercept(Chain chain) throws IOException {
        long started = System.nanoTime();
        try {
            Response response = chain.proceed(chain.request());
            long ms = (System.nanoTime() - started) / 1_000_000L;
            System.out.printf("Call response code=%d headersAfterMs=%d%n",
                    response.code(), ms);
            return response;
        } catch (IOException failure) {
            // Timeout / reset does not prove server skipped business processing.
            System.err.println("Call failed: " +
                    failure.getClass().getSimpleName());
            throw failure;
        }
    }
}
```

An `IOException` yields no complete `Response`. Never fabricate a `500` or `200` response to silence an error and mislead downstream layers. For a payment-creation POST, a read timeout or connection reset **does not prove** the server failed to commit; the application needs an operation ID, server-supported idempotency key, or status-reconciliation API.

`Call.cancel()` can stop client waiting/reading, without necessarily reversing server-side effects. OkHttp's automatic connection recovery and any manual retry in an application interceptor must be coordinated to avoid unexpected attempt counts; non-replayable bodies can also block retries. On `429`/`503`, respect `Retry-After`, deadlines, and upstream load rather than looping endlessly inside an interceptor.

**Choose the right tool per layer:** Interceptors observe/modify HTTP requests and responses; `EventListener` exposes connection events; retry/idempotency policies and state reconciliation belong at the business-appropriate layer rather than buried inside a network interceptor.


## 10. Testing Redirects with MockWebServer: 1 Application, 2 Network

Use **MockWebServer** to run a local server and verify exact interceptor invocation counts. The example below assumes test dependencies compatible with OkHttp 4.12.x and JUnit Jupiter:

```groovy
dependencies {
    implementation "com.squareup.okhttp3:okhttp:4.12.0"
    testImplementation "com.squareup.okhttp3:mockwebserver:4.12.0"
    testImplementation "org.junit.jupiter:junit-jupiter:5.10.2"
}
```

If the project uses a version catalog/BOM, align OkHttp and MockWebServer versions with project standards. OkHttp 5.x changes test artifacts/APIs in some releases; verify dependencies before copying this snippet.

### Java Test

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class InterceptorRedirectTest {

    @Test
    void redirectRunsApplicationOnceAndNetworkTwice() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(302)
                    .addHeader("Location", "/final"));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("OK"));
            server.start();

            AtomicInteger applicationCount = new AtomicInteger();
            AtomicInteger networkCount = new AtomicInteger();

            OkHttpClient client = new OkHttpClient.Builder()
                    .followRedirects(true)
                    .addInterceptor(chain -> {
                        applicationCount.incrementAndGet();
                        return chain.proceed(chain.request());
                    })
                    .addNetworkInterceptor(chain -> {
                        networkCount.incrementAndGet();
                        return chain.proceed(chain.request());
                    })
                    .build();

            Request request = new Request.Builder()
                    .url(server.url("/start"))
                    .get()
                    .build();

            try (Response response = client.newCall(request).execute()) {
                assertEquals(200, response.code());
                assertNotNull(response.body());
                assertEquals("OK", response.body().string());
                assertEquals("/final", response.request().url().encodedPath());
            }

            assertEquals(1, applicationCount.get());
            assertEquals(2, networkCount.get());

            RecordedRequest first =
                    server.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest second =
                    server.takeRequest(2, TimeUnit.SECONDS);

            assertNotNull(first);
            assertNotNull(second);
            assertEquals("/start", first.getPath());
            assertEquals("/final", second.getPath());
        }
    }
}
```

Results demonstrate:

- The caller created one `Call` and received one final `200` response.
- The application interceptor ran **once** for that Call.
- The network interceptor ran **twice** because `302` and `200` were two distinct exchanges.
- Changing to `followRedirects(false)` yields a final `302` response and the network interceptor runs only once in this test.

Test conditions are controlled: no anomalous retries, same-origin redirect, and client allowed to follow. Do not extrapolate exact invocation counts across real network configurations without accounting for retries, caching, and I/O errors.

## 11. Testing HTTP Cache: Application Runs, Network Skipped

A separate test should verify that two identical Calls do not necessarily produce two network exchanges. When the first response carries valid cache headers and is stored, the second response can be served straight from the cache.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Path;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.Cache;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class InterceptorCacheTest {

    @Test
    void cacheHitSkipsNetworkInterceptor(@TempDir Path tempDir)
            throws Exception {

        try (MockWebServer server = new MockWebServer();
             Cache cache = new Cache(
                     tempDir.resolve("http-cache").toFile(),
                     2L * 1024 * 1024)) {

            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Cache-Control", "public, max-age=3600")
                    .setBody("cached-product"));
            server.start();

            AtomicInteger applicationCount = new AtomicInteger();
            AtomicInteger networkCount = new AtomicInteger();

            OkHttpClient client = new OkHttpClient.Builder()
                    .cache(cache)
                    .addInterceptor(chain -> {
                        applicationCount.incrementAndGet();
                        return chain.proceed(chain.request());
                    })
                    .addNetworkInterceptor(chain -> {
                        networkCount.incrementAndGet();
                        return chain.proceed(chain.request());
                    })
                    .build();

            Request request = new Request.Builder()
                    .url(server.url("/products/42"))
                    .get()
                    .build();

            try (Response first = client.newCall(request).execute()) {
                assertEquals(200, first.code());
                assertNotNull(first.body());
                assertEquals("cached-product", first.body().string());
                assertNotNull(first.networkResponse());
            }

            try (Response second = client.newCall(request).execute()) {
                assertEquals(200, second.code());
                assertNotNull(second.body());
                assertEquals("cached-product", second.body().string());
                assertNotNull(second.cacheResponse());
            }

            assertEquals(2, applicationCount.get());
            assertEquals(1, networkCount.get());
            assertEquals(1, server.getRequestCount());
        }
    }
}
```

Because the test uses valid caching, an identical GET request, and an eligible `max-age=3600` response, the second call needs no server request. **Counting Calls in a network interceptor misses cache hits**; conversely, counting network exchanges in an application interceptor misses redirects and revalidations.

Write a separate test for **stale cache + 304**: enqueue a `200` with `ETag` and expired cache lifetime, followed by `304`. The network interceptor logs `304`, while the application interceptor receives a final `200` merging cached content with fresh metadata. Assert not just status codes, but `cacheResponse()`/`networkResponse()` and the conditional `If-None-Match` request header.

Note on closing `Cache` in the test: in production, the cache is a shared resource closed only at shutdown, never after individual Calls. Reading/closing both Response bodies is also essential so tests do not suffer from connection/resource leaks.

## 12. Testing Network Faults and Edge Cases

Lessons cannot stop at the "happy path." Interceptors sit inside an execution pipeline facing many unguaranteed scenarios:

| Scenario | How to Simulate | What to Verify |
| --- | --- | --- |
| DNS unresolvable or connect failure | Fake DNS or closed local test host/port with bounded timeout | Application interceptor catches I/O failure; network interceptor may not run |
| Server accepts request then closes socket | MockWebServer with matching socket policy | Network interceptor may run, error propagates; never becomes `200` |
| Response truncated mid-body | Server declares Content-Length but sends fewer bytes | Error may surface **when caller reads body**, after interceptor returned `Response` |
| 1–2 redirects | Two or three `MockResponse`s with `Location` | Application counts one Call; network counts each exchange |
| Cross-origin redirect | Redirect to another test host/port | No leaking Authorization or custom secrets; policy enforced |
| GET cache hit | `Cache-Control: max-age` and isolated test cache | Network interceptor skipped; application interceptor still runs |
| Cache revalidation | `ETag`, `If-None-Match`, `304` | Network status and final application status may differ |
| Server sends gzip | Real compressed body with `Content-Encoding` | Network sees compressed representation; application may receive decompressed body |
| Large response body or slow stream | Mock response with large/throttled body | Interceptor does not buffer entire body to log; caller caps size and closes response |
| `cancel()` mid-flight | Test async call against slow server | Callback reports cancellation/error per OkHttp; never assume server rollback |
| Two parallel Calls | Executor or concurrent `enqueue()` | Interceptor counters are thread-safe; no overwriting request IDs |
| Network interceptor misuses `proceed` | Test interceptor intentionally calls 0 or 2 times | OkHttp enforces network interceptor contract; error caught early |

For network fault tests, avoid relying on public DNS or random ports that another process might bind. Use a local test server, socket policies, and explicit timeouts for deterministic runs. With `enqueue()`, close responses in `Callback.onResponse()` and observe errors in `onFailure()`; never ignore callback failures.

### An Often-Missed Bug: Failures While Reading the Body

```java
try (Response response = client.newCall(request).execute()) {
    // execute() may have already returned after headers arrived.
    // I/O errors while reading the streaming body can still happen below.
    String body = response.body() == null
            ? "" : response.body().string();
    // Parse JSON, validate business status...
} catch (java.io.IOException failure) {
    // Could be an error before headers or mid-body read.
    // Classify using telemetry captured at each layer.
}
```

A network interceptor observing `proceed()` succeed does not prove the caller read the full body or validated JSON successfully. If a funds-transfer endpoint returns an operation ID in the body and half the body drops, the client may need to reconcile using an ID sent upfront.

## 13. Exercise: Selecting Interceptors for an Integration System

Suppose a service uses OkHttp to call three endpoints: a cached product GET, an order GET that frequently redirects during a migration, and a payment-charge POST requiring idempotency.

Operations defines three requirements:

1. Count **application-initiated calls** and user-perceived latency.
2. Count **actual HTTP requests hitting the network**, classified by `301`, `302`, `304`, and `200`.
3. Attach a stable transaction identifier ensuring that if POST retries, the client does not create an unintended duplicate charge.

### Design Hints

**Requirement 1:** Instrument at the caller or application interceptor. Cache hits still count; redirects do not inflate logical Call counts. To measure body read/parse time too, measure outside `chain.proceed()` or use body/event instrumentation.

**Requirement 2:** Instrument in a network interceptor paired with `EventListener` for DNS/connect/TLS and pre-exchange errors. Network interceptors capture redirects and revalidations while skipping cache hits—without implying the system skipped handling the Call.

**Requirement 3:** Generate the **idempotency key at the business layer** before building the Call and reuse the exact same key/payload across attempts for that operation. An application interceptor may attach the header if carried in a request tag/context, but never generate a fresh key inside a network interceptor. Verify the server genuinely honors idempotency and provides status lookup or reconciliation when outcomes are unknown.

### Self-Check Questions

1. Why can a Call returning `200` cause a network interceptor to observe `302` followed by `200`?
2. Why is a network interceptor unsuitable for counting Calls served from cache?
3. If a network interceptor generates a new ID on every invocation, what can happen when OkHttp retries a POST?
4. Why can calling `response.body().string()` inside an interceptor to log break the caller?
5. A request fails DNS before connecting; do application and network interceptors necessarily execute the same number of times?
6. A response carries `Content-Encoding: gzip` on the wire; why might the content seen by the caller differ?
7. When is `EventListener` a better fit than a network interceptor?
8. Can `chain.proceed()` be called twice in an application interceptor? What are the safety prerequisites?

**Summary answers:** (1) Redirects create two exchanges while the application sees the final response. (2) Cache hits bypass the network. (3) It can trigger duplicate operations if the server keys off that ID; keys must remain stable per business operation. (4) The body stream is single-use. (5) No, the network interceptor may not run. (6) OkHttp may decompress transparently in its bridge layer. (7) When detailed DNS, TCP, TLS, connection acquisition, and body events are needed. (8) Yes, provided the prior response is closed and method/idempotency, deadlines, Retry-After, and overall retry policies are respected; network interceptors must call it strictly once.

## 14. Pre-Production Interceptor Design Checklist

- [ ] Clarify whether the goal is **counting Calls** or **counting HTTP exchanges** before choosing an interceptor.
- [ ] Put Call-level logic in `addInterceptor(...)` and exchange-level logic in `addNetworkInterceptor(...)`.
- [ ] Remember cache hits can skip network interceptors, while redirects/retries can run network interceptors multiple times.
- [ ] Never short-circuit or invoke `chain.proceed(...)` more than once in a network interceptor.
- [ ] In self-retrying application interceptors, close the previous response and enforce clear retry/idempotency/deadline policies.
- [ ] Never consume or close the caller's response body just to log; streaming bodies must be managed properly by the caller.
- [ ] Account for OkHttp's bridge adding headers/cookies and transparent gzip, causing metadata differences between layers.
- [ ] Use `EventListener` to track DNS, connect, TLS, connection pool, and I/O events where needed.
- [ ] Never log `Authorization`, cookies, tokens, or personal data; configure redaction on logging interceptors.
- [ ] Protect cross-origin redirects from leaking secrets; use `Authenticator`/`CookieJar` for their intended roles.
- [ ] Generate stable idempotency keys at the business layer; never let retries/follow-ups turn into new operations.
- [ ] Share `OkHttpClient` and manage `Cache`, `Dispatcher`, and `ConnectionPool` across the application lifecycle.
- [ ] Test with MockWebServer: redirects, cache hits, `304`, gzip, truncated bodies, timeouts, and cancellation.
- [ ] Ensure every metric, log, and span states its exact unit: Call, network exchange, connection, or logical operation.

### References

- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/) — application/network interceptor contracts and `chain.proceed()` examples.
- [OkHttp — Caching](https://square.github.io/okhttp/features/caching/) — HTTP cache, `Cache-Control`, cached responses, and revalidation.
- [OkHttp — Events](https://square.github.io/okhttp/features/events/) — `EventListener` for DNS, connection, TLS, headers, and body.
- [OkHttp — Calls](https://square.github.io/okhttp/features/calls/) — synchronous/asynchronous Calls, callbacks, timeouts, and cancellation.
- [OkHttp — Configuration](https://square.github.io/okhttp/features/configuration/) — `OkHttpClient`, pooling, and client configuration.
- [OkHttp source code](https://github.com/square/okhttp) — library versions and interceptor implementation details.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — semantics of HTTP statuses, redirects, and methods.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — cache freshness, validation, and conditional requests.
