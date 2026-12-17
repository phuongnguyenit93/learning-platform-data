# Migrating HttpURLConnection to JDK HttpClient

`HttpURLConnection` is the long-standing HTTP API in the JDK: each call typically begins with `URL.openConnection()`, configures method/headers/timeouts, manually writes the request body, and then retrieves the response code and reads the stream. Since Java 11, `java.net.http.HttpClient` provides a clearer model: a **reusable `HttpClient`**, an **immutable `HttpRequest` describing the request**, and an **`HttpResponse<T>` holding status, headers, and body** handled via a `BodyHandler`. The new API also offers `sendAsync`, HTTP/2, and builder-based TLS/proxy/authentication management.

A successful migration **is not simply replacing `openConnection()` with `send()`**. A seemingly small change can drop the body read timeout, alter redirect behavior, mistakenly retry POST, pass the wrong charset, fail to handle 404 as before, or create many HTTP clients and lose connection reuse. This lesson builds an endpoint-by-endpoint migration process with behavioral equivalence tests and a safe rollout path while the application calls real partner APIs.

This lesson belongs to the **Client Migration** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module: designing reliable Java HTTP clients for service integration, from URI, headers, methods, and responses to authentication, timeouts, retries, connections, observability, and abnormal network failures. Examples use **Java 17** as the baseline (foundational `java.net.http` APIs appeared in Java 11), noting changes introduced in JDK 21 separately. The lesson's `SPECIAL_NOTE` is empty, so there are no additional requirements.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify implicit behaviors of `HttpURLConnection` that must be inventoried before switching.
2. Design a shared `HttpClient` and per-call `HttpRequest` instances.
3. Rewrite GET, POST, PUT, DELETE, and custom methods while preserving the request contract.
4. Properly migrate `getInputStream()`/`getErrorStream()` handling to checking `HttpResponse.statusCode()`.
5. Contrast `setConnectTimeout`/`setReadTimeout` with `HttpClient.connectTimeout`/`HttpRequest.timeout`.
6. Manage streaming downloads/uploads, charsets, body framing, and resources.
7. Migrate proxy, TLS, authentication, cookies, and redirects without weakening security.
8. Classify transport failures, HTTP status errors, decode errors, interruption, and cancellation.
9. Implement controlled `sendAsync` instead of spawning threads per request manually.
10. Design regression tests, canary rollouts, metrics observation, and rollback during migration.

## 2. When to Migrate and When Not Yet?

### Common Drivers

- Need HTTP/2 and many concurrent requests to the same origin.
- Want to separate shared transport configuration from per-request metadata.
- Need a standard `CompletableFuture` asynchronous API without wrapping `HttpURLConnection` in a custom thread pool.
- Want a testable adapter with a clear request/response model.
- Need to standardize error mapping, timeouts/deadlines, security, and observability across multiple dependencies.
- Upgrading the JDK and wanting to avoid maintaining manual stream/redirect handling across many places.

### Do Not Switch Just Because "The New API Must Be Faster"

Not every workload benefits from HTTP/2 or `sendAsync`. If a service only makes a few short GETs per minute, performance gains may be smaller than migration costs. Decisions should be based on **maintainability, correctness, security, concurrency, and test evidence**, not uncalibrated benchmarks.

### Version Boundaries

| Platform | Considerations |
| --- | --- |
| Java 8 | No standard `java.net.http.HttpClient`; must upgrade JDK or use an external library |
| Java 9–10 | New HTTP client was in incubator; do not directly use Java 11 examples |
| Java 11/17 | `HttpClient`, `HttpRequest`, `HttpResponse`, `send`, `sendAsync` available |
| Java 21+ | `HttpClient` adds `close`, `shutdown`, `shutdownNow`, `awaitTermination`, and `isTerminated` |
| Spring Framework 6+ | Provides `JdkClientHttpRequestFactory` for `RestClient`/`RestTemplate` to use JDK transport |
| Spring Boot | Prefer Boot's auto-configured builder to retain observation/codec/customizers when integrating with Spring |

Do not call `client.close()` in examples targeting a Java 17 build. If the target runtime is Java 21+, shutdown lifecycle APIs can be explicitly included in the design and tests.

## 3. Two API Models and Resource Ownership

~~~text
HttpURLConnection (legacy)

Caller
  |
  +--> URL.openConnection()
          |
          +--> setRequestMethod()
          +--> setConnectTimeout()/setReadTimeout()
          +--> setRequestProperty()
          +--> setDoOutput(true) / OutputStream
          |
          +--> getResponseCode()
          +--> getInputStream() or getErrorStream()
          +--> close body streams / disconnect()
                  |
                  v
             Domain result
~~~

~~~text
JDK HttpClient (modern)

Spring singleton / service owner
  |
  +--> HttpClient (built once, reuses transport)
            |
Caller -----+--> HttpRequest.Builder (per exchange)
                 |
                 +--> URI + headers + timeout + BodyPublisher
                 +--> build(): HttpRequest
                 |
                 +--> client.send()/sendAsync()
                        |
                        +--> BodyHandler decides body processing
                        +--> HttpResponse<T> status/headers/body
                        |
                        +--> Map HTTP error/IO exception
                               |
                               v
                           Domain result
~~~

`HttpClient` is designed to be shared across concurrent calls. `HttpRequest` is immutable after `build()`; each request should still use its own request builder to avoid cross-talk between callers. `HttpResponse` represents a single exchange and may carry a stream that must be consumed/closed depending on the `BodyHandler`.

### API Mapping Table

| `HttpURLConnection` | `java.net.http` | What Must Be Verified |
| --- | --- | --- |
| `URL.openConnection()` | `HttpClient.newBuilder().build()` | Long-lived reusable client, not one instance per URL |
| `connection.setRequestMethod("GET")` | `HttpRequest.newBuilder(uri).GET()` | Body/method semantics |
| `setRequestMethod("POST")` + `getOutputStream()` | `POST(BodyPublisher)` | Exact bytes/charset/Content-Type |
| `setRequestProperty(k,v)` | `header(k,v)`/`headers(...)` | Header defaults, restrictions, duplicates |
| `setConnectTimeout(ms)` | `HttpClient.Builder.connectTimeout(Duration)` | Only applies when opening a new connection |
| `setReadTimeout(ms)` | No 1:1 mapping | Request timeout and streaming deadline are different concepts |
| `setInstanceFollowRedirects(...)` | `followRedirects(Redirect)` | Defaults and credential security change |
| `getResponseCode()` | `HttpResponse.statusCode()` | 4xx/5xx statuses do not throw automatically on `send` |
| `getHeaderFields()` | `HttpResponse.headers().map()` | Header name/case and multi-values |
| `getInputStream()` | `BodyHandlers.ofString()/ofInputStream()/ofFile()` | When body completes |
| `getErrorStream()` | The same chosen response body handler | No separate error stream by status |
| `getOutputStream()` | `BodyPublishers.ofString()/ofByteArray()/ofFile()/ofInputStream()` | Repeatability and memory |
| `disconnect()` | Reuse client; close body stream when needed | JDK 11/17 has no `HttpClient.close()` |
| `HttpsURLConnection.setSSLSocketFactory(...)` | `HttpClient.Builder.sslContext(...)` | CA, mTLS, hostname verification |
| `setRequestProperty("Authorization",...)` | `HttpRequest.Builder.header(...)` | Do not share credentials across wrong scopes |
| Blocking request call | `send()` | `InterruptedException` and I/O |
| Manual thread pool per call | `sendAsync()` | Callbacks, cancellation, executor ownership |
| HTTP/1.1 by default | HTTP/1.1 or HTTP/2 preference | Must measure negotiated protocol |

## 4. Inventory Current Behavior Before Editing Code

Before replacing the adapter, capture the **behavioral contract** of each upstream integration:

| Group | Questions to Answer |
| --- | --- |
| Method | Which GET/POST/PUT/PATCH/DELETE methods are used? Is there a request body? |
| URI | How are path/query encoded? Are there dynamic hosts, redirects, or proxies? |
| Headers | Accept, Content-Type, User-Agent, Idempotency-Key, auth, custom tracing? |
| Body | Charset, JSON library, body size, streaming or full buffering? |
| Status | What domain mapping exists for 2xx/3xx/4xx/5xx? What does the error body look like? |
| Timeouts | Connect, read, overall, pool acquire, and retry budget? |
| Retry | Who retries, on which status/exception, how many attempts? |
| Transport | HTTP/1.1, proxy, keep-alive, TLS settings, certificate chain? |
| Credentials | Basic, Bearer, mTLS, proxy auth, cookie scope? |
| Redirect | Followed? Does it change method or forward auth cross-host? |
| Streaming | Does download have expected length/hash? Does upload have a repeatable body? |
| Cancellation | If caller stops early, how are connection/body resources handled? |
| Observability | URI template, operation, status, exception class, trace ID? |
| Runtime | Java 11/17/21, TLS provider, OS, container, Spring version? |

**Do not infer the contract solely from client code.** The application may depend on upstream, proxy, gateway, or server behavior that code does not make explicit. Run contract tests against a local mock server and cross-check permitted environment logs.

### Migration Principles

1. Stabilize behavior first: same URI, method, headers, body bytes, and domain result.
2. Migrate **one dependency/operation** at a time; do not change HTTP transport and JSON schema/retry/TLS simultaneously.
3. Keep old/new adapters behind a common interface to compare results via tests.
4. Isolate **intentional changes** such as switching from auto-redirect to manual redirect and record the decision.
5. Measure before/after metrics and keep a fast rollback if errors/timeouts/data integrity worsen.

## 5. Legacy Example: GET Using HttpURLConnection

The code below shows a small JSON GET with error stream handling and resource cleanup:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

public final class LegacyCatalogClient {

    public String getProduct(String absoluteUrl) throws IOException {
        HttpURLConnection connection =
                (HttpURLConnection) new URL(absoluteUrl).openConnection();

        connection.setRequestMethod("GET");
        connection.setConnectTimeout(1000);
        connection.setReadTimeout(2000);
        connection.setRequestProperty("Accept", "application/json");
        connection.setInstanceFollowRedirects(false);

        try {
            int status = connection.getResponseCode();
            InputStream source = status >= 400
                    ? connection.getErrorStream()
                    : connection.getInputStream();

            byte[] bytes;
            if (source == null) {
                bytes = new byte[0];
            } else {
                try (InputStream body = source) {
                    bytes = body.readAllBytes(); // Java 9+, small payloads only
                }
            }

            String text = new String(bytes, StandardCharsets.UTF_8);

            if (status < 200 || status >= 300) {
                throw new IOException("Partner status=" + status);
            }
            return text;
        } finally {
            connection.disconnect();
        }
    }
}
~~~

### Limitations of the Legacy Example

- `absoluteUrl` passed by callers must be validated and never be arbitrary user input; otherwise it can cause SSRF.
- Despite `readTimeout`, `readAllBytes()` on large bodies can exhaust heap; read timeout usually bounds individual read waits, **not** total download time.
- The code discards the error body when throwing an exception (here it reads it without attaching it to the exception); proper domain error mapping is needed.
- `disconnect()` indicates completion/no intention to reuse that connection, though it does not mean the entire JVM HTTP keep-alive cache is disposed.
- Across many endpoints, repeating configuration blocks easily introduces hard-to-control drift.
- `URLConnection` uses global/system properties that can affect proxying/caching; inventory them before migrating.

**Do not turn legacy code into a production standard.** It is a baseline showing behaviors to migrate, not a guide to use `readAllBytes()` for large files.

## 6. Modern Example: GET Using JDK HttpClient

Create a shared `HttpClient`, setting connect timeout and redirect policy at the client level. Each request builds a new `HttpRequest`:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class ModernCatalogClient {

    private final HttpClient client;
    private final URI baseUri;

    public ModernCatalogClient(HttpClient client, URI baseUri) {
        this.client = client;
        this.baseUri = baseUri;
    }

    public String getProduct(String safeProductId)
            throws IOException, InterruptedException {

        // Demo: ID is validated as a safe path segment at the calling layer.
        URI uri = baseUri.resolve("/v1/products/" + safeProductId);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IOException(
                    "Catalog HTTP " + response.statusCode());
        }

        return response.body();
    }
}
~~~

Initialize once:

~~~java
HttpClient sharedClient = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1) // Pin legacy behavior first
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

ModernCatalogClient catalog = new ModernCatalogClient(
        sharedClient, URI.create("https://catalog.partner.example"));
~~~

### Why Temporarily Set HTTP/1.1?

`HttpURLConnection` primarily uses HTTP/1.1; the new `HttpClient` may prefer HTTP/2. If you change both the API and the protocol at the same time, proxy/H2/flow-control errors become harder to diagnose. A cautious path is keeping HTTP/1.1 while verifying behavior, then running a separate HTTP/2 measurement after establishing a baseline.

### Path Segment and Base URI Warnings

In the example, `safeProductId` is an **ID constrained to a safe single segment**. Never concatenate strings containing `/`, `?`, `#`, or `..` directly into a URI. If the ID is arbitrary input, use a URI builder that encodes **path segments**, or a reviewed URI normalization library; do not take `URLEncoder` meant for form queries and assume it applies cleanly to every path.

`URI.resolve("/...")` starting with a slash replaces the path portion of `baseUri` rather than appending to an existing subpath. If the base URI contains a prefix like `/api`, design explicit path joining and test it.

## 7. Migrating POST Bodies: Ensuring Bytes and Content-Type Stay Identical

Legacy code typically writes the body to an `OutputStream`:

~~~java
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

byte[] payload = "{\"sku\":\"A-104\",\"qty\":2}"
        .getBytes(StandardCharsets.UTF_8);

HttpURLConnection connection = (HttpURLConnection)
        new URL("https://inventory.partner.example/v1/reservations")
                .openConnection();

connection.setRequestMethod("POST");
connection.setDoOutput(true);
connection.setConnectTimeout(1000);
connection.setReadTimeout(2000);
connection.setRequestProperty(
        "Content-Type", "application/json; charset=utf-8");

// Do not copy this snippet into production without response cleanup.
try (OutputStream output = connection.getOutputStream()) {
    output.write(payload);
}

int status = connection.getResponseCode();
// Read success/error body and close, then disconnect per lifecycle.
~~~

In JDK HttpClient:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

byte[] payload = "{\"sku\":\"A-104\",\"qty\":2}"
        .getBytes(StandardCharsets.UTF_8);

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.partner.example/v1/reservations"))
        .timeout(Duration.ofSeconds(3))
        .header("Content-Type", "application/json; charset=utf-8")
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofByteArray(payload))
        .build();

// HttpResponse<String> response = sharedClient.send(
//     request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
~~~

`BodyPublishers.ofByteArray(payload)` sends the exact payload bytes; with `Content-Type`, the upstream decodes JSON/UTF-8 as before. If using `BodyPublishers.ofString(json, StandardCharsets.UTF_8)`, verify the encoding and `Content-Type` match.

### POST Does Not Mean You Can Automatically Retry

If a request was sent and the connection drops before receiving a response, **you cannot know whether the server committed the side effect**. During migration, do not enable POST retries just because you adopted the new `HttpClient`. If the API supports `Idempotency-Key`, reuse a stable key for the same logical operation and verify the server actually deduplicates; otherwise, use reconciliation/status lookup.

### Method Migration Table

| Method | HttpRequest Builder | Notes |
| --- | --- | --- |
| GET | `.GET()` | Do not attach arbitrary bodies |
| POST | `.POST(publisher)` | Content-Type, idempotency, repeatability |
| PUT | `.PUT(publisher)` | Preserve full/partial update contract |
| DELETE | `.DELETE()` | This API method takes no body |
| PATCH | `.method("PATCH", publisher)` | No `PATCH()` convenience method on this API |
| HEAD | `.method("HEAD", BodyPublishers.noBody())` | Response body is disallowed per HTTP semantics |
| OPTIONS | `.method("OPTIONS", BodyPublishers.noBody())` | Check gateway/CORS behavior |
| Custom | `.method(name, publisher)` | Requires upstream contract and method validation |

Do not manually force wire-level headers like `Content-Length`, `Host`, or `Connection` when `HttpClient` manages framing/protocol. The JDK has **restricted headers** that may be rejected; flags that force internal headers are implementation details not to rely on in production.

## 8. URI Encoding: Small Differences Can Break Contracts

Suppose a product code is `A/B+C?D`. If concatenated directly:

~~~java
URI uri = URI.create(base + "/v1/products/" + productId); // Unsafe
~~~

`/` becomes a separator, `?` starts a query, `#` can become a fragment; the sent URI is no longer a single path segment containing the raw product code. The new API **does not automatically repair** malformed string concatenation.

### Rules

- Use static URI templates, paths with placeholders, and RFC 3986-compliant path segment encoding.
- Query values should use a query builder/encoder matching the contract, never concatenating raw user input.
- `URLEncoder` targets **application/x-www-form-urlencoded**: spaces usually become `+`; it is not suitable by default for every path component.
- Do not log expanded URLs containing secret IDs/queries; metrics should use templates like `/v1/products/{productId}`.
- Test URIs with Unicode, `%`, `/`, `+`, `?`, `#`, empty values, and long IDs.
- Do not allow callers to pass arbitrary schemes/hosts to prevent SSRF; allowlist upstream authorities and proxy/redirect targets.

### Separating URI and Query

A search API may use a query map:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String encoded = URLEncoder.encode(
        "nguyên liệu A+B", StandardCharsets.UTF_8);

URI uri = URI.create(
        "https://catalog.partner.example/v1/search?q=" + encoded);
~~~

This example demonstrates a **form-encoded query parameter** (`+` represents space per form conventions). If the upstream requires RFC 3986 percent-encoding with `%20` for spaces or preserves `+` with a specific meaning, use the URI builder/encoder matching the contract and test actual bytes/URIs. Never use it to encode path segments.

## 9. Migrating HTTP Status/Error Streams to HttpResponse

Legacy `getInputStream()` typically throws `IOException` on 4xx/5xx responses; applications call `getErrorStream()` to read the error body. With JDK HttpClient, `send` **does not automatically throw IOException simply because the server returned 404/429/500**.

~~~java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

int status = response.statusCode();
String responseBody = response.body();

if (status >= 200 && status < 300) {
    return responseBody;
}

throw new PartnerHttpException(status, safeErrorCategory(status));
~~~

A sample domain exception:

~~~java
public final class PartnerHttpException extends RuntimeException {
    private final int status;
    private final String category;

    public PartnerHttpException(int status, String category) {
        super("Partner HTTP " + status + " (" + category + ")");
        this.status = status;
        this.category = category;
    }

    public int status() { return status; }
    public String category() { return category; }
}
~~~

`safeErrorCategory(status)` is a contract-based mapping, such as `429 -> RATE_LIMITED`, `503 -> UPSTREAM_UNAVAILABLE`; do not put raw error response bodies, URLs, or `Exception.message` into metric labels.

### Statuses With and Without Bodies

- 200 may return JSON, plain text, or binary depending on `Content-Type`.
- 201 often has `Location`/body depending on the API; do not assume a body is always present.
- 202 means accepted, **not that the work is finished**.
- 204 and 304 have no message body by semantics; do not attempt to decode empty JSON.
- 301/302/307/308 have distinct redirect semantics; let the client follow them or handle the status as a response.
- 400/401/403/404/409/412/422 must be mapped per contract.
- 429 may include `Retry-After`; 503 may also include this header.
- 500/502/503/504 should distinguish gateway vs. origin where evidence exists.

**Memory note:** `BodyHandlers.ofString()` reads the entire body into a `String`. If an upstream can return very large error bodies, enforce a size/response limit or use a bounded subscriber/streaming handler to prevent OOM. Never log raw error bodies that may contain PII/tokens.

## 10. Timeouts: Copying Values Does Not Mean Preserving Semantics

This is the highest-risk area for regressions.

| Legacy `HttpURLConnection` | JDK HttpClient | Difference |
| --- | --- | --- |
| `setConnectTimeout(1_000)` | `connectTimeout(Duration.ofSeconds(1))` | Applies when opening a new connection; reused connections do not connect |
| `setReadTimeout(2_000)` | No equivalent `setReadTimeout` on `HttpRequest` | Legacy typically bounds blocking socket reads; new request timeout has different semantics |
| No clear total deadline | `HttpRequest.Builder.timeout(Duration)` | Bounds request per JDK API, does not automatically guard all downstream processing |
| Manual executor/future timeout | `sendAsync` + application deadline | Cancellation/transport cleanup is a separate concern |
| Long-running file stream reads | `BodyHandlers.ofInputStream()` + dedicated body-read deadline | `send()` may return before the body finishes |
| Per-attempt retry timeout | Overall deadline and remaining budget | Never reset total deadline on each retry |

Example:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();
~~~

**Do not interpret this as "1 second connect + 3 seconds read."** The JDK request timeout is not a clone of `setReadTimeout(3000)` that resets on every incoming byte. When using streaming responses or data-processing callbacks, enforce an explicit external overall deadline.

### When HttpClient Reuses Connections

`connectTimeout` may not apply because no new TCP connection is opened. A request sent over a stale connection can fail during write/receive. Therefore, test connection reuse, idle eviction, gateway idle timeouts, and appropriate retries—not just cold TCP connects.

### Overall Deadline Example With Retries

~~~text
Overall operation budget: 4 s
  attempt 1 connect+response: 1.5 s -> timeout
  backoff:                     0.4 s
  remaining:                   2.1 s
  attempt 2 must finish within remaining budget
~~~

If `Retry-After` from the server requests 30 seconds while the remaining budget is only 2.1 seconds, stop the operation or return a failure per policy; do not sleep for 30 seconds and breach the deadline.

## 11. Transport Exceptions Differ from HTTP Status Exceptions

A classification table for migration:

| Error | Common JDK HttpClient Exceptions | Handling |
| --- | --- | --- |
| DNS unresolved | `UnknownHostException` or `IOException` cause | Diagnose resolver/host |
| TCP refused | `ConnectException` or `IOException` wrapper | Do not treat as HTTP status |
| Connect timeout | `HttpConnectTimeoutException` | Distinguish from response timeout |
| Request/response timeout | `HttpTimeoutException` | Check request vs. overall deadline |
| TLS cert/handshake | `SSLHandshakeException` or `IOException` wrapper | Fail closed; check trust/SAN/mTLS |
| Socket reset/EOF | `IOException`/specific cause | Verify phase and partial response |
| HTTP 429/503 | `HttpResponse` with status 429/503 | Map status; `send` does not throw automatically |
| JSON parse error | Separate codec exception outside `send` | Schema/contract failure |
| Caller interrupt | `InterruptedException` from `send` | Propagate or restore interrupt if wrapping |
| Async failure | `CompletionException`/`ExecutionException` | Unwrap cause properly; preserve interruption/cancel |

`HttpConnectTimeoutException` extends `HttpTimeoutException`. If catching both separately, **catch the subclass first**.

### Proper Interruption Handling

~~~java
public String fetchAndWrap(
        HttpClient client, HttpRequest request) {

    try {
        return client.send(
                request, HttpResponse.BodyHandlers.ofString()).body();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(
                "Caller interrupted HTTP request", interrupted);
    } catch (IOException failure) {
        throw new IllegalStateException(
                "HTTP transport failed", failure);
    }
}
~~~

If your method can declare `throws InterruptedException`, propagating it directly to the caller is often clearer. When migrating from legacy blocking code, do not `catch (Exception)` and turn an interrupt into success/fallback; that breaks cancellation and graceful shutdown.

## 12. Redirects: New Defaults Can Differ from Legacy Behavior

`HttpURLConnection` follows redirects depending on configuration, method, and protocol. `HttpClient` defaults to `HttpClient.Redirect.NEVER` unless another policy is set. This is a **behavioral difference that must be tested**, especially when legacy code relied on `setInstanceFollowRedirects(true)`.

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

| Redirect Policy | Meaning | Risk |
| --- | --- | --- |
| `NEVER` | Return 3xx response to application to handle | Must handle `Location` if contract requires |
| `NORMAL` | Follow redirects but do not downgrade HTTPS → HTTP | May change method/body or destination |
| `ALWAYS` | Can follow even HTTPS → HTTP | May leak content/credentials if misused |

Test 301/302/303/307/308 individually, especially **POST/PUT with bodies**. 303 has semantics that switch to GET; 307/308 require preserving the method. Do not assume all clients handle 301/302 identically. For cross-host redirects, verify authorization/cookies are not forwarded outside an allowlist; do not enable `ALWAYS` just to silence a 3xx error.

## 13. Authentication: Distinguish Bearer, Basic, Proxy, and Cookies

Bearer tokens should usually be attached **per request**:

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .header("Authorization", "Bearer " + accessToken)
        .header("Accept", "application/json")
        .GET()
        .build();
~~~

`accessToken` is supplied by a token provider for the right caller/partner/scope. Never store per-user tokens in a mutable field on a singleton client, and never write `Authorization` to logs or metric labels.

### Basic/Digest Challenges and Authenticator

`HttpClient.Builder.authenticator(...)` handles authentication challenges per the Java HTTP client API. An example of **proxy authentication**:

~~~java
import java.net.Authenticator;
import java.net.PasswordAuthentication;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;

Authenticator proxyAuth = new Authenticator() {
    @Override
    protected PasswordAuthentication getPasswordAuthentication() {
        if (getRequestorType() != RequestorType.PROXY
                || !"proxy.internal.example".equalsIgnoreCase(
                        getRequestingHost())) {
            return null;
        }
        // Demo: production uses a controlled secret provider/rotation.
        String user = System.getenv("HTTP_PROXY_USER");
        String pass = System.getenv("HTTP_PROXY_PASSWORD");
        if (user == null || pass == null) return null;
        return new PasswordAuthentication(user, pass.toCharArray());
    }
};

HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.internal.example", 8080)))
        .authenticator(proxyAuth)
        .build();
~~~

Do not use `Authenticator` as a replacement for an OAuth2 bearer flow. Do not share broad credentials across all hosts; scope by partner/proxy, method, and trust boundary. Credentials should come from a managed secret store, never hardcoded in code or test files.

## 14. Proxy and DNS: Compare the Exact Network Path

Legacy code may use `openConnection(Proxy)`, proxy system properties, or `ProxySelector.getDefault()`. The new `HttpClient` can use `.proxy(...)` with a `ProxySelector`. **Do not assume proxy configuration and bypass lists are preserved automatically** when switching APIs.

~~~java
HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.internal.example", 8080)))
        .connectTimeout(Duration.ofSeconds(2))
        .build();
~~~

`ProxySelector.of` routes through the specified proxy; for `NO_PROXY`/host bypasses, write or configure an appropriate selector and test it. Scenarios to cover: HTTP proxy vs. HTTPS `CONNECT`, 407 proxy auth, DNS resolution at proxy vs. client, `http.nonProxyHosts`, IPv4/IPv6, split-horizon DNS, service mesh, and cross-host redirects.

Running `curl` on a laptop does not prove a client inside a Pod shares the same DNS/proxy/TLS path. Verify from the same Pod/VM/namespace when authorized, using synthetic endpoints and without printing proxy passwords.

## 15. TLS and mTLS: Maintain Verification Strength

Legacy `HttpsURLConnection` may have used a custom `SSLSocketFactory`/truststore. JDK HttpClient uses `SSLContext` at the builder level:

~~~java
import java.net.http.HttpClient;
import javax.net.ssl.SSLContext;

SSLContext approvedTls = secureTlsProvider.sslContext();
HttpClient client = HttpClient.newBuilder()
        .sslContext(approvedTls)
        .build();
~~~

`secureTlsProvider` is an application component loading trust material/client certificates from approved config; this example intentionally avoids creating a dangerous `TrustManager`. If mTLS is required, the `SSLContext` holds key managers for the client certificate and trust managers verifying the server certificate, scoped to the partner.

- Preserve hostname verification, CA trust, SNI, client certificates, and TLS policy.
- Never use a trust-all manager, never disable hostname verification, and never accept `--insecure` as a production mitigation.
- If the application previously connected through a TLS-inspecting proxy, compare the JVM truststore against the actual CA chain.
- During certificate rotation, **existing connections may retain old TLS sessions**; replacing a keystore file does not automatically update open sockets.
- If a new `SSLContext`/client must be created, shift traffic cleanly, drain old requests, and release resources in the proper owner.

### Checking the HTTP Version After TLS/ALPN

~~~java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
System.out.println("Negotiated protocol: " + response.version());
~~~

`HttpClient` may prefer HTTP/2, yet the server/proxy may negotiate HTTP/1.1. Do not infer protocol from the builder alone. On initial migration, consider pinning HTTP/1.1 to isolate the API behavior change, then benchmark HTTP/2 separately.

## 16. Cookies and HTTP Caching Are Not Automatically Equivalent

If legacy code relied on `CookieHandler`, `CookieManager`, or `ResponseCache`, inventory and test them. Do not assume the new `HttpClient` automatically shares cookies or caches responses like a browser.

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;

CookieManager cookies =
        new CookieManager(null, CookiePolicy.ACCEPT_NONE);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(cookies)
        .build();
~~~

This example **accepts no cookies**. If a real service uses session cookies, consider `CookiePolicy.ACCEPT_ORIGINAL_SERVER` with a properly scoped and retained cookie manager; never share session cookies across tenants or partners. For caching, implement `ETag`/`If-None-Match`/`Cache-Control` logic per contract rather than treating legacy `setUseCaches` as an automatic 1:1 mapping in JDK HttpClient.

## 17. Headers and Charsets: Keep Application Headers, Do Not Force Transport Framing

| Header | What to Do During Migration |
| --- | --- |
| `Accept` | Preserve media type per contract |
| `Content-Type` | Preserve charset and payload type |
| `Authorization` | Keep per-request scope, never log |
| `User-Agent` | Set explicitly if required by upstream |
| `Idempotency-Key` | Use one stable key per operation |
| `Accept-Encoding` | Only advertise encodings actually handled |
| `Cookie` | Use a cookie manager matching trust boundaries |
| `X-Correlation-ID` | Propagate per policy, not as a metric tag |
| `Host` | Let the client manage authority, avoid overriding |
| `Content-Length` | Let `BodyPublisher`/transport decide |
| `Transfer-Encoding` | Do not force H1 `chunked` onto H2 |
| `Connection` | Do not copy H1 `keep-alive`/`close` onto H2 |

HTTP header names are case-insensitive semantically; one key can have multiple values.

~~~java
response.headers().firstValue("Content-Type")
        .ifPresent(value -> {
            // Validate media type/charset before parsing.
        });
~~~

Do not assume the upstream uses UTF-8 if the contract specifies a legacy charset. For standard UTF-8 JSON, `BodyHandlers.ofString(StandardCharsets.UTF_8)` fits, whereas binary responses must use byte/stream handlers.

## 18. Streaming Downloads: Different from Reading a String

`BodyHandlers.ofInputStream()` may return the response right after headers, **before the body finishes downloading**:

~~~java
import java.io.InputStream;
import java.io.OutputStream;

public static void streamDownload(
        HttpClient client,
        HttpRequest request,
        OutputStream destination)
        throws IOException, InterruptedException {

    HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream body = response.body()) {
        if (response.statusCode() != 200) {
            throw new IOException(
                    "Download HTTP " + response.statusCode());
        }
        body.transferTo(destination);
    }
}
~~~

This snippet **lacks** a body size limit, overall read deadline, checksum, temp file, or output cleanup. For production files/artifacts:

~~~text
HTTP response
    |
    v
Stream -> temporary file + running SHA-256/byte counter
    |
    v
Read full body / EOF and close InputStream
    |
    v
Compare actual length + trusted digest
    |
   +----------------+
   |                |
  match             mismatch/error/cancel
   |                |
   v                v
Atomic publish     Delete temp, log safe error
~~~

Do not publish a file simply because HTTP 200 headers arrived. A connection reset can occur after 90% of the body is written. For HTTP responses without a declared length, rely on application-level expected size/checksum/record count to confirm completeness.

### BodyHandlers.ofFile()

~~~java
HttpResponse<java.nio.file.Path> response = client.send(
        request, HttpResponse.BodyHandlers.ofFile(tempPath));
~~~

The JDK writes to the target file before `send` completes; on I/O failure, the temp file may hold partial data. Do not write directly to a public destination, and verify status/length/digest before moving it to the final location.

### Stream Read Timeout

`HttpRequest.timeout` should not be relied upon as a guaranteed deadline for the entire duration the application spends reading `InputStream` **after** `send()` returns. Enforce an application-level deadline and proper cancellation/closing; a slow-drip server sending one byte before idle timeout triggers can still drag on for many minutes.

## 19. Streaming Uploads and BodyPublisher Repeatability

Choose a `BodyPublisher` based on payload characteristics:

| Publisher | Scenario | Notes |
| --- | --- | --- |
| `noBody()` | Bodyless GET/HEAD | Does not create a body |
| `ofString(text, charset)` | Small text/JSON | Encoding and `Content-Type` |
| `ofByteArray(bytes)` | Small binary/JSON | Memory proportional to payload |
| `ofFile(path)` | File on disk | File must remain unchanged during send |
| `ofInputStream(supplier)` | Stream supplied by supplier | Supplier must produce valid streams; conditional replay |
| `fromPublisher(...)` | Custom backpressure/streaming | Publisher lifecycle/cancellation needs testing |

~~~java
import java.nio.file.Path;

Path file = Path.of("/safe/staging/upload.bin");

HttpRequest upload = HttpRequest.newBuilder(
        URI.create("https://files.partner.example/v1/upload"))
        .timeout(Duration.ofSeconds(20))
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofFile(file))
        .build();
~~~

Do not read multi-GB files into a `byte[]` just to simplify migration. Also avoid letting callers pass arbitrary file paths; enforce size limits, permissions, checksums, snapshots, and upload protocol rules.

**Do not use `BodyPublishers.ofInputStream(() -> sameInputStream)` for retries**: an already-read/closed `InputStream` cannot be replayed. Retries/redirects require repeatable bodies and idempotency; many POST mutations require reconciliation instead of replay.

## 20. sendAsync: Not Merely send() on Another Thread

Legacy blocking code is sometimes wrapped in `CompletableFuture.supplyAsync`. `HttpClient` provides a true async API:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public CompletableFuture<String> fetchAsync(
        HttpClient client, HttpRequest request) {

    return client.sendAsync(request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8))
            .thenApply(response -> {
                if (response.statusCode() / 100 != 2) {
                    throw new CompletionException(
                            new PartnerHttpException(
                                    response.statusCode(),
                                    "UPSTREAM_HTTP_ERROR"));
                }
                return response.body();
            });
}
~~~

`sendAsync` performs the HTTP operation without blocking the caller thread like `send()`, though `thenApply` callbacks may run on the thread completing the stage. Do not run blocking JDBC/file I/O, CPU-intensive JSON parsing, or unbounded retries on the callback thread; use `thenApplyAsync(..., boundedExecutor)` to offload work with a bounded queue.

~~~java
CompletableFuture<String> mapped =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString())
              .thenApplyAsync(response -> response.body(),
                      boundedExecutor);
~~~

`boundedExecutor` is managed by the application and must be shut down. Never create an executor per request.

### Future Cancellation and Timeout

~~~java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString());

future.cancel(true); // Best effort; does not guarantee the server did not process it.
~~~

`orTimeout` completes the future on timeout but does not by itself prove the socket/stream was cancelled. **Cancelling a derived future from `thenApply` also does not guarantee backward propagation to cancel the root future**; if needed, design explicit propagation and test it. For mutations, client-side cancellation does not mean server-side transaction rollback.

## 21. Retries: One Owner and One Total Deadline

JDK HttpClient may perform recovery under certain transport conditions depending on JDK/runtime, but applications **should not assume it automatically retries HTTP 429/503 according to business policy**.

~~~text
Caller
  |
  +--> Overall deadline 4s
           |
           +--> Attempt 1 (JDK HttpClient)
           |
           +--> Backoff if transient + operation safe
           |
           +--> Attempt 2 if remaining budget suffices
           |
           +--> Domain result or error
~~~

| Case | Reference Policy |
| --- | --- |
| GET 503/502 | May retry bounded, with jitter |
| GET 429 | Honor `Retry-After` and remaining deadline |
| GET connect timeout | May retry if safe and budget remains |
| POST payment lost response | Do not blindly replay; idempotency/reconciliation |
| Upload stream reset | Retry only if body/offset/checksum are repeatable |
| TLS validation error | Do not retry repeatedly; fix trust/certs |
| Invalid JSON/schema | Do not retry indefinitely |
| Caller cancellation | Do not issue further attempts |

Designate a single retry owner at the adapter/app boundary; avoid stacking retries in gateway, HTTP client, Spring, and business loops simultaneously, which causes amplification. Metrics should distinguish attempt counts from overall operations and avoid putting dynamic request IDs/URLs in tags.

## 22. Lifecycle: Singleton HttpClient, Per-Request HttpRequest, Owned Bodies

A common migration anti-pattern:

~~~java
// Wrong: creating a new HttpClient on every request.
public String call(URI uri) throws Exception {
    HttpClient client = HttpClient.newHttpClient();
    HttpRequest req = HttpRequest.newBuilder(uri).GET().build();
    return client.send(
            req, HttpResponse.BodyHandlers.ofString()).body();
}
~~~

Instead, create the client at application startup and share it:

~~~java
public static HttpClient catalogTransport() {
    return HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
}
~~~

Ownership:

- `HttpClient`: application/dependency client manager.
- `HttpRequest.Builder`: local per request; never share mutable builders.
- `HttpResponse<InputStream>`: caller reads/closes the stream.
- Custom `ExecutorService`: application owner shuts down.
- `SSLContext`, proxy, authenticator, `CookieManager`: managed per trust boundary.
- Temp files: operation owner deletes on failure/cancellation.
- Retry/bulkhead: application owner and end-to-end deadline.

**Java 11/17 vs. 21+:** Java 17 `HttpClient` lacks public `close()/shutdown()` like JDK 21. On Java 21+, `close`, `shutdown`, `shutdownNow`, and `awaitTermination` exist; test shutdown with in-flight/body streams before adding destroy callbacks. Do not copy Java 21 lifecycle calls into a module built on Java 17, and do not close a shared client per request.

## 23. Spring RestClient Can Reuse JDK Transport

If the application uses Spring Framework 6+ (Java 17+), you do not necessarily have to write `HttpRequest` manually everywhere. You can migrate legacy `HttpURLConnection` to `JdkClientHttpRequestFactory` while keeping the `RestClient` facade with Spring codecs, observations, and interceptors:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class CatalogClientConfiguration {

    @Bean
    HttpClient catalogJdkHttpClient() {
        return HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    @Bean
    RestClient catalogRestClient(
            RestClient.Builder builder, HttpClient catalogJdkHttpClient) {
        return builder
                .baseUrl("https://catalog.partner.example")
                .requestFactory(
                        new JdkClientHttpRequestFactory(catalogJdkHttpClient))
                .build();
    }
}
~~~

Here `RestClient.Builder` is assumed to be provided and auto-configured by Spring Boot. Create separate named client beans per partner if base URLs, TLS, auth, timeouts, quotas, or isolation differ. Do not reuse a mutable builder across concurrent requests/threads; the built client is reused.

### What to Verify

- Are Spring Boot customizers/`ObservationRegistry` still applied?
- Are HTTP exchange timing and body decoding behaving as expected?
- `RestClient.retrieve()` converts many 4xx/5xx responses into exceptions by default; this behavior **differs** from raw JDK `HttpClient.send()`, which returns an `HttpResponse` on error statuses.
- If the app already uses `RestTemplate`, you can use `JdkClientHttpRequestFactory` on `RestTemplate` rather than changing both the facade and transport simultaneously.
- `JdkClientHttpRequestFactory` does not share identical pooling/response-timeout settings with the Apache HttpComponents factory; check docs and test with the real connector.
- Reactive Spring `WebClient` uses a suitable `ClientHttpConnector` (typically Reactor Netty); do not attach a blocking `ClientHttpRequestFactory` directly to `WebClient`.

**Separate two migration types:** (A) direct `HttpURLConnection` to raw `java.net.http`; (B) legacy Spring request factory to JDK transport within Spring. Both have different APIs and error mappings; do not conflate them when building test baselines.

## 24. Put a Common Interface in Place to Swap Transport Without Changing Business Code

Instead of calling the network directly from controllers/business services, define a stable interface:

~~~java
public interface CatalogGateway {
    ProductDetails getProduct(String productId)
            throws CatalogAccessException;
}

public record ProductDetails(String id, String name, long priceInCents) {}

public class CatalogAccessException extends RuntimeException {
    public CatalogAccessException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Two adapters:

~~~text
Business Service
       |
       v
CatalogGateway
  +----+----+
  |         |
Legacy      Modern
URLConnection  JDK HttpClient
  |         |
  +----+----+
       |
    Same partner
~~~

During rollout, a switcher can select the implementation:

~~~java
import java.util.function.BooleanSupplier;

public final class SwitchingCatalogGateway implements CatalogGateway {

    private final CatalogGateway legacy;
    private final CatalogGateway modern;
    private final BooleanSupplier useModern;

    public SwitchingCatalogGateway(
            CatalogGateway legacy,
            CatalogGateway modern,
            BooleanSupplier useModern) {
        this.legacy = legacy;
        this.modern = modern;
        this.useModern = useModern;
    }

    @Override
    public ProductDetails getProduct(String productId) {
        return useModern.getAsBoolean()
                ? modern.getProduct(productId)
                : legacy.getProduct(productId);
    }
}
~~~

A feature flag should have an owner, audit trail, rollback mechanism, and stability per request/operation. Never swap runtime `SSLContext`, global proxies, or pooled clients per request just to toggle a migration flag.

### Shadow Traffic Must Be Bounded

You can compare old/new adapter results on **permitted, read-only** GET endpoints using synthetic data and load caps. Never shadow payment POSTs, creations, order mutations, or per-call billed APIs. Never send duplicate requests to a partner already experiencing 429/503s, and never store raw PII when diffing responses. For rapidly changing data, watch for natural response divergence rather than mistaking it for a migration bug.

## 25. JUnit Contract Tests With Local JDK HttpServer

`com.sun.net.httpserver.HttpServer` is an HTTP/1.1 test server built into the JDK `jdk.httpserver` module. It is suitable for testing request methods, headers, and response statuses/bodies on an ephemeral loopback port; **do not use it to verify HTTP/2 or TLS/ALPN**.

JUnit Jupiter 5, Java 17 example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class JdkClientContractTest {

    @Test
    void http404StillHasStatusAndErrorBody() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/v1/items", exchange -> {
            byte[] bytes = "{\"code\":\"NOT_FOUND\"}"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            try {
                exchange.sendResponseHeaders(404, bytes.length);
                try (var output = exchange.getResponseBody()) {
                    output.write(bytes);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();

        try {
            URI uri = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort()
                    + "/v1/items");

            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(1))
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(2))
                    .GET()
                    .build();

            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            assertEquals(404, response.statusCode());
            assertTrue(response.body().contains("NOT_FOUND"));
            assertEquals(HttpClient.Version.HTTP_1_1, response.version());
        } finally {
            server.stop(0);
        }
    }
}
~~~

Key verification points:

- The client receives the **HTTP 404 response normally**; it does not auto-throw like legacy `getInputStream()`.
- The error response body is still readable via the chosen `BodyHandler`.
- Dynamic port avoids CI collisions; the server stops even if assertions fail.
- HTTP/1.1 is pinned on both client and fixture.
- No Internet calls, no real tokens/test secrets required.

### When Using the Java Module Path

If the project has `module-info.java` or a test runner restricting the module graph, `jdk.httpserver` must be resolved in build/test configuration. Never use this test fixture as a production HTTP server.

### Testing POST Method/Body/Header Equivalence

Beyond status checks, a POST test should record on the server:

~~~java
// Inside HttpServer test fixture handler:
String method = exchange.getRequestMethod();
String contentType =
        exchange.getRequestHeaders().getFirst("Content-Type");
byte[] body = exchange.getRequestBody().readAllBytes();

// Assert from the test thread using AtomicReference/BlockingQueue
// to capture a snapshot of method, Content-Type, and body bytes.
~~~

Compare **bytes** rather than only deserialized Java objects: differences in newlines, charset, number formatting, or escaping can break request signatures or downstream contracts. Tests should also verify the request body is sent only once when retries/redirects are disabled.

## 26. Test Network Failures Before Enabling Real Traffic

Use WireMock/MockWebServer or local raw TCP fixtures in the test suite. A test that merely mocks `send()` returning HTTP 500 does not test the network.

| Scenario | Fixture | Expectation on New Adapter |
| --- | --- | --- |
| GET 200 | Local HTTP server | Same result as legacy |
| GET 204 | No-body response | Do not parse empty JSON |
| GET 404 with body | Local HTTP server | Map domain not-found, preserve status |
| GET 429 Retry-After | Stub headers | Respect budget, do not retry past deadline |
| GET 503 | Stub responses | Bounded retry if allowed by policy |
| POST 201 | Capture method/body | Exact bytes, headers, single effect |
| POST lost response after commit | Reset after request | No duplicate mutation |
| 301/302/303 | Redirect test server | Method/Location policy matches target |
| 307/308 | Redirect test server | Replay body only when safe |
| Connection refused | Unused loopback port | Transport error, not HTTP 500 |
| Connect timeout | Controlled network blackhole | Connect deadline, never arbitrary IPs |
| Slow response headers | Server accepts then delays | Request deadline |
| Slow-drip body | Small steady chunks | Overall deadline and cancellation |
| Body truncated per Content-Length | Raw TCP | Integrity failure, do not publish |
| Gzip/charset | Stub response | Decode correctly or fail clearly |
| TLS CA invalid | Local TLS test cert | Fail closed |
| mTLS cert rotated | Test certificates | New context/connection policy |
| Proxy 407 | Local proxy fixture | Do not confuse with origin 401 |
| HTTP/2 fallback | TLS ALPN test server | Correct `HttpResponse.version()` |
| 100 concurrent calls | Load fixture | Shared client does not mix headers/tokens |
| Cancel download | Streaming fixture | Stream closes, no new attempts |
| Shutdown | Context/test teardown | No dangling unmanaged executors/file handles |

**Do not simulate connect timeouts** using "non-existent host" public Internet addresses; VPNs/firewalls may return refused/unreachable immediately. Use a controlled-drop network harness or test connect-timeout configuration separately.

### Assertions More Valuable Than Exception Messages

Tests should assert: domain error category, presence/absence of HTTP status, attempt count, elapsed deadline, body completeness, resource release, and no authorization leakage. Exception strings like `"Connection reset by peer"` vary across JDK/OS/connectors and are brittle. If a test requires a specific JDK exception, pin the runtime/version and document its scope.

## 27. Comparing Old/New Behavior Across Every Dimension

Before canary, complete the comparison table:

| Dimension | Legacy Expected | Modern Expected | Tested? |
| --- | --- | --- | --- |
| GET path/query encoding | Actual request URI | Same actual request URI | ☐ |
| POST method/body bytes | Fixed-length/chunked | Equivalent `BodyPublisher` | ☐ |
| Accept/Content-Type | Correct values | Correct values | ☐ |
| Bearer/Basic/proxy auth | Proper scope | Proper scope | ☐ |
| Cookie behavior | Present/absent per contract | Preserved properly | ☐ |
| Redirect | Known policy | Explicitly pinned | ☐ |
| Status 2xx | Domain success | Same business result | ☐ |
| Status 3xx | Follow or return | Same decision | ☐ |
| Status 4xx/5xx | Error stream mapping | `HttpResponse` mapping | ☐ |
| Timeout | Connect/read semantics | Explicit deadline policy | ☐ |
| DNS/Proxy | Same egress path | Same egress path | ☐ |
| TLS/mTLS | Proper truststore/cert | Proper `SSLContext` | ☐ |
| Response body | Decode/stream | Proper `BodyHandler` | ☐ |
| Retry | Attempts/budget | No multiplied attempts | ☐ |
| Cancellation | Close streams | Cancel/close response | ☐ |
| Connection reuse | Keep-alive if any | Shared client | ☐ |
| HTTP protocol | H1 baseline | H1 first, H2 in separate phase | ☐ |
| Logging/metrics | Safe operation tags | No raw URL/token | ☐ |
| Error contract | Exception types | Stable domain mapping | ☐ |
| Resource cleanup | Streams/connection | Streams/future/executor | ☐ |

This table is a **checklist template**, not an automatic guarantee of "same semantics" between two libraries. Accepted differences must have justification, tests, and owner approval.

## 28. Controlled Rollout: Baseline, Canary, Rollback

Reference roadmap:

~~~text
1. Inventory all outbound calls
             |
             v
2. Record legacy behavior + tests
             |
             v
3. Implement ModernGateway behind interface
             |
             v
4. Local contract + network fault tests
             |
             v
5. Staging with production-like proxy/TLS/upstream contract
             |
             v
6. Canary 1% traffic, idempotent/safe operations first
             |
             v
7. Compare errors, p95/p99, bytes, business outcomes
             |
             v
8. Gradually raise traffic OR rollback
             |
             v
9. Remove legacy code after stability + ownership review
~~~

Canary percentages are illustrative; adjust per traffic volume, SLOs, release policy, and operation risk. For payments/side effects, prioritize thorough testing and a separate controlled canary.

### Metrics to Compare Before/After

- Total operation success/error rate by dependency and operation.
- Separate HTTP 2xx/3xx/4xx/5xx status counts and transport error categories.
- End-to-end p50/p95/p99 latency, separating time-to-headers and body completion.
- Connect/response/overall timeouts, cancellations, and retry attempts.
- Active connections/pool pending (if exposed by connector), in-flight calls.
- Bytes sent/received, file checksum/length mismatches.
- TLS/hostname/auth failures and proxy 407s.
- Negotiated protocol H1/H2, fallback percentage.
- JVM heap/direct memory, CPU, threads, GC, and open sockets.

JDK HttpClient does not expose the same set of public pool metrics as Reactor Netty; combine app counters, JFR, OS sockets, and upstream logs. **Do not conclude there is no pool just because no meter appears.**

### Setting Rollback Triggers

For example: roll back migration if, for the same workload/region, error rates exceed error budgets, p99 breaches SLOs, cross-tenant authentication occurs, file integrity is lost, or duplicate side effects appear. Rollback must return traffic to legacy **without generating extra concurrent requests** and without disrupting in-flight operations. Keep config/secret compatibility throughout the canary window.

### Data Integrity Takes Priority Over Throughput

If the new client is 10% faster but occasionally writes truncated files or replays POSTs, roll back and investigate integrity first. Performance never compensates for business data corruption.

## 29. Minimum Observability After Migration

A safe log event:

~~~json
{
  "event": "partner_http_attempt",
  "dependency": "catalog",
  "operation": "product.lookup",
  "uriTemplate": "/v1/products/{productId}",
  "method": "GET",
  "attempt": 1,
  "httpStatus": 503,
  "errorCategory": "UPSTREAM_UNAVAILABLE",
  "elapsedMs": 219,
  "protocol": "HTTP_1_1",
  "clientVariant": "jdk",
  "traceId": "synthetic-trace-id"
}
~~~

`clientVariant` has a bounded set `legacy|jdk` during rollout; never attach user ID, product ID, actual URL, error message, or trace ID to metric tags. `traceId` belongs only in access-controlled logs/traces. Never print `Authorization`, signed queries, raw error responses, or tokens to general logs.

### Manual Instrumentation

`java.net.http.HttpClient` does not automatically guarantee the same metrics/trace spans as Spring `WebClient`/`RestClient`. With raw JDK, wrap the adapter with chosen Micrometer Observation/OpenTelemetry instrumentation, keeping the route template/operation catalog bounded.

Key milestones:

~~~text
T0 start overall operation
  |
  +--- T1 begin HTTP attempt
  |       |
  |       +--- T2 response headers available
  |       |
  |       +--- T3 response body complete
  |       |
  |       +--- T4 decode/validate complete
  |
  +--- retry backoff if necessary
  |
T_end domain result
~~~

Do not measure latency only around `send()` when using `BodyHandlers.ofInputStream()`: the body may still be downloading after `send` returns the response. If Spring Observation is already active, avoid creating duplicate timers without distinguishing semantic boundaries.

## 30. Migration Anti-Patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating `HttpClient.newHttpClient()` per request | Loss of reuse, wasted resources | Singleton/shared client |
| Assuming `send()` throws on HTTP 404/500 | Wrong business error mapping | Check `statusCode` |
| Copying `setReadTimeout` to `request.timeout` as equivalent | Truncated streams/slow drip breach deadline | Test read phase and overall |
| Not closing `ofInputStream` body | Holds connection/pool | `try-with-resources` |
| Reading huge files with `ofString`/`ofByteArray` | OOM | Streaming, max bytes, temp file |
| Copying `Content-Length`/`Transfer-Encoding` manually | Framing/protocol errors | Let `BodyPublisher` handle it |
| Concatenating raw path IDs into URI | Encoding bugs/SSRF | Segment encoding and host allowlist |
| Assuming redirect defaults are identical | 3xx regressions or credential leaks | Explicit `Redirect` policy |
| Enabling `Redirect.ALWAYS` for every partner | HTTPS downgrade/cross-host risk | `NEVER`/`NORMAL` with policy |
| Using a trust-all `SSLContext` | MITM risk | Proper truststore/SAN/mTLS |
| Storing user tokens in global client state | Cross-user credential leak | Per-request header |
| Sharing one `CookieManager` across all tenants | Session leak | Scope/isolation |
| Using a one-shot `InputStream` body for retries | Cannot replay | Repeatable body/contract |
| Retrying POST after unknown response | Double side effect | Idempotency/reconciliation |
| Calling `sendAsync` then immediately `join()` | Still blocks caller, adds complexity | Keep async pipeline or use `send` |
| Doing blocking I/O in async callbacks | Thread starvation | Bounded executor/async API |
| Cancelling derived future assuming root cancels | Transport may keep running | Explicit cancellation propagation |
| Calling `client.close()` on Java 17 | Fails to compile | Version-specific lifecycle |
| Closing shared client per response | Breaks other callers | Owner manages client |
| Switching H1 to H2 alongside library change | Hard to isolate root cause | Pin H1 first, measure H2 separately |
| Using mocks that only return 200 | Misses timeouts/TLS/body truncation | Local HTTP + TLS/raw socket tests |
| Shadowing POST mutations in production | Double side effects | Mirror only safe GETs |
| Logging full URLs/headers | Leaks credentials/PII | URI templates + safe categories |

## 31. Migration Readiness Checklist

- [ ] Module runs JDK 11+; source/target release matches runtime and Spring version.
- [ ] List of operations, URL templates, methods, headers, and body contracts documented.
- [ ] Legacy baseline behavior documented: statuses, redirects, timeouts, TLS, proxy, cookies.
- [ ] `HttpClient` created once per trust boundary, not per request.
- [ ] `HttpRequest.Builder` mutable state not shared across callers.
- [ ] Path segments and query values encoded/validated per contract.
- [ ] `HttpResponse.statusCode()` mapped to the same domain outcomes.
- [ ] Large error/response bodies not read unboundedly into RAM.
- [ ] Connect timeout and request/overall deadlines fit streaming/retries.
- [ ] Interrupts/cancellations preserved, never swallowed.
- [ ] HTTP/2 enabled intentionally and negotiated version verified.
- [ ] Redirects have explicit policy, no downgrade/cross-host credential leaks.
- [ ] Authorization, proxy auth, mTLS, and cookies maintain proper scope.
- [ ] Request body repeatability/idempotency verified before retries.
- [ ] Downloads use temp files, expected size/checksum, and cleanup.
- [ ] Executor/`SSLContext`/client/response streams have clear resource owners.
- [ ] Contract tests and fault tests exist for HTTP statuses/network/partial bodies.
- [ ] Canary/feature flags and quantitative rollback triggers are in place.
- [ ] Metrics/logs/traces use URI templates and contain no secrets/PII.
- [ ] Transport and domain JSON schema are not changed simultaneously if avoidable.
- [ ] Legacy code removal happens only after rollout stabilizes.

## 32. Hands-On Exercise

**Scenario:** A Java 17 application uses `HttpURLConnection` to call three partners:

- **Catalog**: GET `/v1/products/{productId}`, returns 404 when the product does not exist.
- **Inventory**: POST `/v1/reservations`, JSON body, each request carries `Idempotency-Key`.
- **Artifacts**: GET `/v1/files/{fileId}`, large file with an expected SHA-256 from a manifest.

Legacy code currently uses `setConnectTimeout(1000)`, `setReadTimeout(2000)`, auto-follows redirects for GET, and sometimes uses a proxy. A developer proposes replacing everything with `HttpClient.newHttpClient().send(...)` inside every service method and switching all responses to `BodyHandlers.ofString()`.

**Requirements:**

1. Analyze at least six dangerous flaws in the proposal.
2. Design one or more shared `HttpClient` instances with clear trust boundaries.
3. Implement Catalog GET with 404 mapped properly to domain.
4. Implement Inventory POST with proper Content-Type/UTF-8/`Idempotency-Key`.
5. Design Artifacts download using `InputStream`, temp file, checksum, and cleanup.
6. Decide redirect policy and test 302/307.
7. Explain why the new connect/request timeouts are not fully equivalent to the legacy read timeout.
8. Write tests for 200, 404, 503, connect refused, slow response, and truncated body.
9. Propose how to enable H2 after the H1 migration stabilizes.
10. Design canary, metrics, rollback, and policy for handling unknown POST outcomes.

**Solution Guidance:** Shared clients, per-request immutable requests; `send` returns a response even for HTTP errors, so map statuses explicitly. Preserve method/headers/body bytes; do not auto-retry mutations on request timeout. Artifacts must stream and validate; never publish after receiving only 200 headers. Timeouts need an overall operation budget and body-read deadline. Keep TLS/proxy/redirect security policies; test against local HTTP/TLS servers, not real partners. Canary per dependency, starting with Catalog GET, then Inventory with idempotency, Artifacts with integrity metrics; keep H2 enablement as a separate phase.

## 33. Self-Check Questions

1. How do `HttpClient` and `HttpRequest` differ in responsibility?
2. Why should you not create a new `HttpClient` per request?
3. What is the minimum Java version with stable `java.net.http`?
4. Why do `HttpURLConnection.getInputStream()` and `HttpClient.send()` handle 404 differently?
5. Is `BodyHandlers.ofString` suitable for a 2 GB file?
6. Does `BodyHandlers.ofInputStream()` guarantee the full body arrived when `send` returns?
7. Why does `connectTimeout` not apply to a reused connection?
8. Is there a one-to-one mapping from `setReadTimeout` to `HttpRequest.timeout`?
9. If a body sends one byte every second, what kind of deadline is needed?
10. What is the default redirect policy of the new `HttpClient`?
11. When should you not follow an HTTPS → HTTP redirect?
12. Does `Authenticator` replace a Bearer token provider?
13. Why should one `CookieManager` not be shared across multiple tenants?
14. Should `Transfer-Encoding: chunked` be copied from H1 to H2?
15. Is `URLEncoder` always right for path segments?
16. Does `sendAsync` guarantee all callbacks are non-blocking?
17. Does `future.cancel(true)` guarantee the upstream did not commit a POST?
18. Can you call `HttpClient.close()` on Java 17?
19. How do you verify JDK HttpClient actually used HTTP/2?
20. Should a 200 response missing 80% of the file be considered a success?
21. Why pin HTTP/1.1 when first changing the API?
22. Can you shadow a payment POST to compare new/old clients?
23. When should you use Spring `JdkClientHttpRequestFactory`?
24. Is a migration successful if throughput rises while duplicate side effects appear?

**Suggested Answers:** (1) Client is reusable transport; Request is an immutable description of one call. (2) Loses pooling/handshake reuse and wastes resources. (3) Java 11. (4) Legacy input stream usually throws on 4xx; new `send` returns the response. (5) No; it buffers into RAM. (6) No, caller must read/close the stream. (7) No new connection is opened. (8) No. (9) Overall deadline for the entire body. (10) `NEVER`. (11) Credential/TLS downgrade risk. (12) No. (13) Leaks cookies/sessions. (14) No, let the transport manage framing. (15) No; URL form encoding differs from URI path encoding. (16) No. (17) No. (18) No. (19) `HttpResponse.version()` and server/ALPN metrics. (20) No, must verify bytes/checksum. (21) Isolate protocol changes from API changes. (22) No, risks duplicate side effects. (23) When using Spring 6+/Java 17+ and wanting JDK transport under a Spring facade. (24) No; correctness and data integrity come first.

## References

- [Oracle JDK 17 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): builder, `send`/`sendAsync`, redirects, proxy, `SSLContext`, and HTTP/2 preference.
- [Oracle JDK 17 — HttpRequest](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.html): request builder, URI, headers, methods, and timeout.
- [Oracle JDK 17 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): `ofString`, `ofByteArray`, `ofFile`, `ofInputStream`.
- [Oracle JDK 17 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofString`, `ofFile`, `ofInputStream`, and body lifecycle.
- [Oracle JDK 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): `close`, `shutdown`, and termination methods in newer JDKs.
- [Oracle JDK 17 — HttpURLConnection](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/HttpURLConnection.html): method, redirect, error stream, and legacy API.
- [Oracle JDK 17 — URLConnection](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLConnection.html): connect/read timeout and stream behavior.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, request factories, observability, error handling.
- [Spring Framework — JdkClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/JdkClientHttpRequestFactory.html): integration between Spring and JDK HttpClient.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, statuses, idempotency, redirects, and `Retry-After`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing, connection reuse, and `Content-Length`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): multiplexed streams, framing, and flow control.
- [OWASP — Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): egress/URL allowlist and SSRF risks.

**Key Takeaway:** Migrating `HttpURLConnection` to `JDK HttpClient` changes the **request/response model, resource management, and transport behavior**, not just syntax. Preserve the HTTP contract, secure TLS/proxy/credentials, handle statuses and error streams explicitly, design timeouts/streams/retries properly, reuse the client, and test/canary per operation before removing legacy code.
