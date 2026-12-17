# Limitations of HttpURLConnection and Migrating to java.net.http

**HttpURLConnection** is a long-standing HTTP API in the JDK. It remains useful for maintaining legacy systems or making tiny calls, yet its connection- and I/O-stream-based design makes many modern integration needs cumbersome: HTTP/2, asynchronous calls, redirect control, request/response management, and reusing service-call policies. Since **Java 11**, the **java.net.http** package provides **HttpClient**, **HttpRequest**, and **HttpResponse**, offering an API better suited to these scenarios.

This lesson belongs to the **JDK HttpClient** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The purpose is to understand the exact limitations of the legacy API and migrate each behavior—from URIs, headers, and methods to timeouts, authentication, error handling, observability, and abnormal network testing. Successful migration means **preserving HTTP and business contracts** while improving operability; renaming classes alone is not enough.

## Learning Objectives

After this lesson, you will be able to:

1. Identify practical limitations of HttpURLConnection and cases that do not yet need immediate replacement.
2. Map legacy operations to HttpClient, HttpRequest, HttpResponse, and BodyHandlers in java.net.http.
3. Migrate a GET/POST method with error handling from the legacy API to the new API without losing status, header, or body information.
4. Understand changes in redirects, timeouts, HTTP/2, cookies, proxies, TLS, and async execution.
5. Plan a migration with compatibility tests, ensuring resource cleanup and avoiding duplicate transactions.

## 1. Two Different Mental Models

### HttpURLConnection: Configure Then Manipulate the Connection Directly

With the legacy API, developers typically:

1. Create a URL and call openConnection().
2. Cast to HttpURLConnection and configure method, headers, and timeouts.
3. If sending a body, call getOutputStream() to write it.
4. Call getResponseCode(), inspect headers, and call getInputStream() or getErrorStream().
5. Read and close streams, then disconnect when appropriate.

~~~text
URL
 |
 v
openConnection() -> HttpURLConnection (mutable)
                      |
                      +-- setRequestMethod / setRequestProperty
                      +-- setConnectTimeout / setReadTimeout
                      +-- getOutputStream() [if sending body]
                      |
                      v
                 getResponseCode()
                      |
                 headers + input/error stream
                      |
                      v
                 Close streams and handle connection
~~~

### java.net.http: Describe Request, Execute via Client, Receive Response

~~~text
HttpClient.Builder ----> HttpClient (shared)
                             |
HttpRequest.Builder ---> HttpRequest (call description)
                             |
                             v
                      send() / sendAsync()
                             |
                       BodyHandler<T>
                             |
                             v
                       HttpResponse<T>
                   status + headers + body
~~~

**HttpClient** holds configuration typically shared across many calls; **HttpRequest** describes a specific request; **HttpResponse<T>** holds the result matching the body type chosen by the application. Requests are built before sending, so there is no need to keep mutating a connection object while processing a response.

There is no public **HttpResponse.Builder** in the JDK: responses are created after HttpClient sends the request and receives network data.

## 2. Why Can HttpURLConnection Become Difficult?

HttpURLConnection is not automatically a wrong choice. It already includes useful mechanisms: HTTPS via HttpsURLConnection, connect/read timeouts, body sending, header retrieval, proxy handling, and implementation-level keep-alive. However, the following points often make integration code hard to scale:

| Need | HttpURLConnection | java.net.http.HttpClient |
| --- | --- | --- |
| Programming model | Manipulate a mutable connection across multiple calls | Build immutable requests and send via a reusable client |
| Asynchronous execution | No Future-based async HTTP send API; must manage threads manually | sendAsync() returns CompletableFuture |
| HTTP/2 | Standard HttpURLConnection API/impl lacks HTTP/2 support | HTTP/2 supported, with fallback to HTTP/1.1 when needed |
| 4xx/5xx responses | Must manage getErrorStream() and exceptions from getInputStream() | Response carries status; error statuses do not become IOExceptions automatically |
| PATCH and extended methods | setRequestMethod() supports only a limited set of methods | method("PATCH", publisher) and arbitrary valid methods |
| Choosing body reception | Read InputStream directly | BodyHandlers: String, byte[], file, stream, discard… |
| Timeouts | connectTimeout and stream-oriented readTimeout | connectTimeout on client, timeout on request; streaming managed separately |
| Redirects | Relies on global/instance settings; check behavior per status | Explicit Redirect.NEVER/NORMAL/ALWAYS policies |
| Shared client | No single explicit HttpClient object to share policies | HttpClient holds shared config and manages internal resources |
| Result API | Connection exposes status/headers and streams needing manual lifecycle | HttpResponse<T> bound to chosen BodyHandler |

**Beware absolute claims.** HttpURLConnection does not mean every request must open a new TCP connection, since implementations can keep connections for reuse. HttpClient likewise does not guarantee every request uses HTTP/2 or that every body is safe to load into RAM. Both need proper limits and error handling.

## 3. Identifying Legacy Code Behavior Before Changing It

Consider a GET example using HttpURLConnection:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

public final class LegacyCatalogClient {
    public String getProduct(long id) throws IOException {
        URL url = new URL("https://api.example.com/v1/products/" + id);
        HttpURLConnection connection =
                (HttpURLConnection) url.openConnection();

        try {
            connection.setRequestMethod("GET");
            connection.setRequestProperty("Accept", "application/json");
            connection.setConnectTimeout(3_000);
            connection.setReadTimeout(5_000);

            int status = connection.getResponseCode();
            InputStream responseStream =
                    status >= 400
                            ? connection.getErrorStream()
                            : connection.getInputStream();

            if (responseStream == null) {
                return "";
            }
            try (InputStream input = responseStream) {
                String body = new String(
                        input.readAllBytes(), StandardCharsets.UTF_8);
                if (status < 200 || status >= 300) {
                    throw new IOException("Catalog API HTTP " + status);
                }
                return body;
            }
        } finally {
            connection.disconnect();
        }
    }
}
~~~

The snippet accurately shows legacy style yet is **not production-ready**: readAllBytes() does not cap response size; for 3xx or certain responses, stream selection may need separate branches; decoding everything as UTF-8 must match the charset contract; and the error message drops the error body which may carry API error codes.

A common mistake in legacy code is calling only **getInputStream()** and catching generic IOException: when the server returns 404/500, getInputStream() can throw IOException while **getErrorStream()** holds useful error details. Ignoring the error stream loses both status and business error codes. Moreover, getErrorStream() **can be null**, so never assume content is always present.

Before migrating, verify actual current behavior instead of relying solely on the original author's intent: whether redirects are followed in practice, whether error bodies are read, how queries are encoded, whether multi-value headers are preserved, and which layer performs retries.

## 4. Mapping Legacy APIs to the New API

| HttpURLConnection Code | Equivalent in java.net.http |
| --- | --- |
| new URL(url).openConnection() | Build HttpRequest via HttpRequest.newBuilder(uri) |
| setRequestMethod("GET") | HttpRequest.Builder.GET() |
| setRequestMethod("POST") + getOutputStream() | Builder.POST(BodyPublishers.ofString/ofByteArray/ofFile/…) |
| setRequestMethod("PATCH") | Builder.method("PATCH", BodyPublishers…) |
| setRequestProperty(name, value) | Builder.header(name, value) or setHeader(name, value) |
| setConnectTimeout(milliseconds) | HttpClient.Builder.connectTimeout(Duration) |
| setReadTimeout(milliseconds) | No one-to-one mapping; use request.timeout() and separate stream read bounds |
| setInstanceFollowRedirects(boolean) | HttpClient.Builder.followRedirects(policy) |
| getResponseCode() | response.statusCode() |
| getHeaderField(name) | response.headers().firstValue(name) |
| getHeaderFields() | response.headers().map() |
| getInputStream()/getErrorStream() | Appropriate BodyHandler and inspecting response.statusCode() |
| Read InputStream as String | BodyHandlers.ofString(charset) |
| Write entire response to file | BodyHandlers.ofFile(path) |
| No body needed | BodyHandlers.discarding() |
| Spawn manual thread | sendAsync() with CompletableFuture (when appropriate) |

This is an **intent mapping table**, not a line-by-line literal substitution table. In particular, HttpURLConnection's readTimeout and HttpRequest's timeout differ in scope. Determine SLAs and body-reading timing before choosing corresponding timeouts.

## 5. Migrating GET to HttpClient

First, create a shared HttpClient for the service. Reusing the client enables connection reuse and policy sharing.

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_2)
        .build();
~~~

Next, build the request and send it:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/products/42"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

int status = response.statusCode();
String contentType = response.headers()
        .firstValue("Content-Type").orElse("");

if (status == 200 && contentType.startsWith("application/json")) {
    System.out.println(response.body());
} else if (status == 204) {
    System.out.println("Success, no content");
} else {
    System.err.println("HTTP " + status);
}
~~~

**Important difference:** send() returns **HttpResponse** even when the server returns 404 or 503. Classify HTTP statuses yourself and decide whether to read error bodies. IOException and InterruptedException indicate other problems, such as I/O, network, or thread interruption errors.

The short snippet uses ofString() to clarify the API. When responses are large or untrusted, prefer **ofInputStream()**, count actual bytes, and close the stream in try-with-resources.

### Java Version Considerations

- **java.net.http** has been standard since **JDK 11**; this is an appropriate baseline for migration examples in this lesson.
- HttpClient supports HTTP/1.1 and HTTP/2; preferring HTTP/2 does not force server support.
- Examples use Java 11 syntax without relying on text blocks, records, switch expressions, or later language features.
- HttpClient lifecycle APIs differ across JDK versions; for instance, **close()** appeared in newer JDKs. When targeting Java 11, do not assume HttpClient works in try-with-resources.

## 6. Migrating POST and Sending Request Bodies

In HttpURLConnection, POST often looks like:

~~~java
HttpURLConnection connection = (HttpURLConnection) url.openConnection();
connection.setRequestMethod("POST");
connection.setDoOutput(true);
connection.setRequestProperty("Content-Type", "application/json");

byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
try (java.io.OutputStream out = connection.getOutputStream()) {
    out.write(bytes);
}
int status = connection.getResponseCode();
~~~

Here, code has to manage opening OutputStream and writing data. With java.net.http, **BodyPublisher** describes how to emit request bytes:

~~~java
String json = "{\"sku\":\"KB-01\",\"quantity\":2}";

HttpRequest createOrder = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/orders"))
        .timeout(Duration.ofSeconds(8))
        .header("Content-Type", "application/json")
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();

HttpResponse<String> response = client.send(
        createOrder,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

if (response.statusCode() == 201) {
    String location =
            response.headers().firstValue("Location").orElse("");
    System.out.println("New resource: " + location);
}
~~~

BodyPublisher **does not automatically convert a DTO to JSON**. You still need an appropriate JSON mapper, set the right Content-Type, and follow the endpoint contract. For large payloads, consider BodyPublishers.ofFile() or ofInputStream() with a supplier providing valid streams.

**Do not automatically retry an order-creating POST just because send() throws a timeout.** The server may have already received the body and created the resource before the connection dropped. If the API supports Idempotency-Key or business request IDs for reconciliation, follow that contract; otherwise, resolve state before resending.

### PATCH: A Helpful Difference During Migration

Traditional HttpURLConnection.setRequestMethod() only accepts a fixed set of common methods and does not support PATCH in the standard way. With HttpRequest:

~~~java
String patch = "{\"displayName\":\"An\"}";
HttpRequest updateProfile = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/profiles/42"))
        .header("Content-Type", "application/merge-patch+json")
        .header("If-Match", "\"revision-7\"")
        .method("PATCH", HttpRequest.BodyPublishers.ofString(
                patch, StandardCharsets.UTF_8))
        .build();
~~~

With JSON Merge Patch, the media type **application/merge-patch+json** must match the server API. If-Match lets the server reject stale updates, typically with HTTP 412. PATCH is not inherently idempotent; that depends on operation semantics and the API contract.

## 7. Biggest Difference in Handling Statuses and Error Bodies

Consider this response:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"about:blank","title":"Invalid order","status":422}
~~~

With HttpURLConnection, the application often has to do:

~~~java
int status = connection.getResponseCode();
InputStream bodyStream =
        status >= 400
                ? connection.getErrorStream()
                : connection.getInputStream();
~~~

With HttpClient, there is no need to select a different stream based on HTTP status:

~~~java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

int status = response.statusCode();
String body = response.body();
String type = response.headers()
        .firstValue("Content-Type").orElse("");

if (status >= 400) {
    // Classify error by status, then parse error body if media type matches.
    System.err.println("HTTP error: " + status + ", type=" + type);
}
~~~

Consequently, the same body-reading API works for both success and error responses. However, **error bodies can still be empty or non-JSON**: proxies or gateways sometimes return HTML. A solid client preserves status and headers even when parsing the error body fails.

### Distinguishing HTTP Statuses from Exceptions

| Event | HttpURLConnection | HttpClient |
| --- | --- | --- |
| 404/500 from server | getResponseCode() gives status; getInputStream() may throw, requiring getErrorStream() | send() returns HttpResponse with corresponding status |
| DNS host not found | IOException, often UnknownHostException | IOException or corresponding subtype |
| Invalid TLS certificate | TLS-related IOException | TLS-related IOException |
| Connect timeout | I/O exception on connection timeout | HttpConnectTimeoutException (subtype of HttpTimeoutException) |
| Error while reading stream | IOException from InputStream | IOException during body stream read or inside send depending on BodyHandler |
| Thread interrupted | Experience depends on blocking operation | send() can throw InterruptedException |

Never turn every exception into a fake status 500; that obscures error origins and complicates retries/observability. Keep **HTTP errors**, **transport errors**, **timeouts**, and **body decoding errors** distinct.

## 8. Timeouts: Do Not Mechanically Map readTimeout to request.timeout

HttpURLConnection typically has:

~~~java
connection.setConnectTimeout(3_000);
connection.setReadTimeout(5_000);
~~~

- **Connect timeout**: limits connection establishment time; 0 means infinite in the legacy API.
- **Read timeout**: limits wait time for a single read from InputStream; essentially an inter-read wait cap, not a total duration cap for the entire request.

java.net.http provides:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/products/42"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
~~~

**HttpClient.Builder.connectTimeout** applies when a new connection must be established. If the pool already has a connection, this step may be skipped. **HttpRequest.Builder.timeout** bounds receiving a response per HttpClient semantics; it is not an exact replica of legacy readTimeout and does not automatically cover downstream work, especially when reading InputStream from ofInputStream().

For instance, a streaming API sends response headers immediately and emits one line every 4 seconds:

- Legacy 5-second readTimeout might let the stream keep running as long as individual reads do not stall longer than 5 seconds.
- A total 5-second deadline cuts off the entire operation even while data is still arriving.
- With HttpClient streaming, enforce a **timeout/deadline policy at the stream consumption layer** matching business and transport requirements. Never assume setting request.timeout alone cuts off every InputStream at that exact deadline.

If the total operation must finish within 10 seconds, that budget must cover HTTP calls, parsing, retries, and backoff times. A command with three retries of 10 seconds each cannot satisfy a 10-second SLA.

## 9. Redirects: Verify Default Behavior Changes

This is an easy spot for subtle behavioral shifts during migration.

- HttpURLConnection follows redirects automatically via global/instance defaults; legacy code may rely on that implicitly without stating it.
- **HttpClient defaults to Redirect.NEVER** unless a policy is specified.
- HttpClient offers **NEVER**, **NORMAL**, and **ALWAYS**; NORMAL avoids redirecting from HTTPS down to HTTP.

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NORMAL)
        .build();
~~~

Still, do not enable redirect following just to mimic legacy code without inspecting:

| Status | What to Review |
| --- | --- |
| 301/302 | Some clients convert POST to GET for historical compatibility |
| 303 | Redirects to another resource, typically fetched with GET |
| 307/308 | Preserves method and body when resending to Location |
| Cross-host redirect | Protect Authorization/cookie headers and host allowlists |
| HTTPS to HTTP redirect | Risk of downgrading transport security; NORMAL prevents this |

Bound redirect counts per policy and API contract; prevent redirects to internal network addresses when URIs/Locations can be influenced by untrusted input. If a request creates transactions or uses a one-shot body, verify safe replayability before permitting redirects.

## 10. From Synchronous Flows to CompletableFuture

HttpURLConnection lacks a standard CompletableFuture-based async HTTP API. Legacy applications typically spawned threads manually or wrapped blocking calls in executors. HttpClient provides **sendAsync()**:

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/products/42"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

java.util.concurrent.CompletableFuture<String> result =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
              .thenApply(response -> {
                  if (response.statusCode() != 200) {
                      throw new IllegalStateException(
                              "HTTP " + response.statusCode());
                  }
                  return response.body();
              });

// Chain processing steps or return future to caller.
result.whenComplete((body, error) -> {
    if (error != null) {
        System.err.println("Error calling catalog API");
    } else {
        System.out.println("Received " + body.length() + " characters");
    }
});
~~~

Never blindly call **join()** right after sendAsync() just to feel asynchronous: join() blocks the calling thread again. Compose CompletionStages using thenApply, thenCompose, handle, and related APIs when coordinating multiple async operations.

**Calling asynchronously does not make the server reply faster**; the main benefit is not holding the caller thread while waiting for I/O. Futures can complete exceptionally, often wrapped in CompletionException. In callbacks, avoid logging raw exceptions carrying sensitive info and never ignore errors.

### Task Cancellation and Consistency

Cancelling CompletableFuture can ask HttpClient to cancel the exchange, yet **does not prove** the server did not execute the request. For payment or order-creation calls, do not automatically resend after future cancellation or timeout. Use server-provided idempotency mechanisms or status reconciliation.

## 11. Handling Response Streams and Releasing Connections

In HttpURLConnection code, developers are already accustomed to closing InputStream. That rule **remains intact** when choosing HttpClient's BodyHandlers.ofInputStream().

~~~java
HttpResponse<java.io.InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
);

try (java.io.InputStream stream = response.body()) {
    if (response.statusCode() == 200) {
        byte[] firstBytes = stream.readNBytes(1_024);
        System.out.println("Read " + firstBytes.length + " bytes");
    }
}
~~~

When using **ofString()** or **ofByteArray()**, the body is already buffered in memory before send() returns. When using **ofInputStream()** or **ofLines()**, the application must finish reading or close the stream; reading partially and abandoning it may force transport to reset the stream or drop the connection from the pool.

With **ofFile(path)**, BodyHandler writes the body to disk, fitting large downloads while requiring size caps, safe destination paths, and temp file cleanup on errors. With **discarding()**, the application gets status and headers without retaining the body in memory.

**Distinguish releasing the body from closing the client:** HttpClient is normally a shared resource; you do not create and close a client after every request. On application shutdown, client-closing policy depends on JDK version and application lifecycle management. Never call close() per request as a substitute for closing InputStream.

## 12. Cookies, Proxy, Authentication, and TLS After Migration

These features exist in the HttpURLConnection world, yet their configuration APIs and sharing scopes differ.

| Need | Legacy | java.net.http |
| --- | --- | --- |
| Bearer token | setRequestProperty("Authorization", "Bearer ...") | HttpRequest.Builder.header("Authorization", "Bearer ...") |
| Basic/Digest challenge | JVM- or connection-scoped Authenticator/config | HttpClient.Builder.authenticator(...) |
| Cookies | CookieHandler, CookieManager, or manual headers | HttpClient.Builder.cookieHandler(...) |
| Proxy | URL.openConnection(proxy) or ProxySelector | HttpClient.Builder.proxy(ProxySelector) |
| TLS | HttpsURLConnection and related SSLSocketFactory | HttpClient.Builder.sslContext(SSLContext) |
| Host and URI | URL and URLConnection | URI and HttpRequest |

Example per-client cookie store:

~~~java
java.net.CookieManager cookies = new java.net.CookieManager(
        null,
        java.net.CookiePolicy.ACCEPT_ORIGINAL_SERVER
);

HttpClient clientWithCookies = HttpClient.newBuilder()
        .cookieHandler(cookies)
        .build();
~~~

This scopes the client's cookies much more clearly than a global cookie handler. Still, CookieManager must be scoped per trust boundaries and business needs; never share cookies across multiple accounts or services merely because they run in the same process.

For Bearer tokens, Authenticator is not an OAuth2 token refresh tool; fetch valid tokens from an auth layer and attach them to **requests**. Never log Authorization, Cookie, Set-Cookie, or personal info from queries and bodies.

Migration is never a reason to disable hostname verification or trust all certificates. Keep TLS trust chains and SSLContext configuration sound. If the legacy environment uses an internal proxy, re-test CONNECT tunneling, certificates, redirects, and proxy authentication before shifting live traffic.

## 13. Migrating URIs and Headers Without Introducing New Bugs

The two APIs take different address types: HttpURLConnection typically starts from **URL**, whereas HttpRequest takes **URI**. Never construct URIs by concatenating untrusted user input directly into a String.

~~~java
String userInput = "sạc USB-C & phụ kiện";

// Avoid: string contains unencoded spaces and &.
String unsafeUri = "https://api.example.com/v1/search?q=" + userInput;
~~~

Use a URI builder separating **path segments**, **query parameters**, and scheme/host, or percent-encode each component accurately. URLEncoder targets form-urlencoded format (spaces become `+`), not arbitrary full-URL encoding.

**Headers** also have migration subtleties:

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/products"))
        .header("Accept", "application/json")
        .setHeader("X-Request-ID", "req-abc")
        .GET()
        .build();
~~~

- header(name, value) appends a value; the same header name can hold multiple values.
- setHeader(name, value) replaces existing values with the new value.
- Do not manually set transport-level headers like Content-Length or Host when the HTTP stack manages them.
- Response headers can repeat; e.g., Set-Cookie must not be arbitrarily collapsed into a single comma-joined string.

When migrating from URL.openConnection() to HttpRequest.newBuilder(URI), verify percent-encoding, trailing slashes, repeated query parameters, default ports, and fragment handling. Never place tokens in queries because URLs appear in logs and monitoring tools.

## 14. Migrate Incrementally Instead of Big-Bang Replacement

When an application has multiple integrations, structure the migration around **behavior** rather than raw code swaps:

1. **Inventory endpoints** currently using HttpURLConnection: hosts, methods, schemas, auth types, request/response sizes, timeouts, and error handling.
2. **Document actual behavior**: redirect defaults, cookies, proxies, encoding, header handling, error responses, and current retries.
3. **Define a stable contract** for callers: return DTOs or an integration result carrying status, needed metadata, and error categories.
4. **Inject HttpClient via dependency injection** or shared per-service config; ensure the HTTP stack is reused.
5. **Migrate a low-risk endpoint first**, such as a read-only GET, and test against the same pre/post suite.
6. **Migrate write operations** (POST/PUT/PATCH/DELETE) after confirming idempotency, timeouts, and reconciliation.
7. **Monitor metrics**: error rates by status, new connections, latencies, timeouts, retries, and memory usage.
8. **Roll out gradually with rollback** if supported; never bundle HTTP-stack migration with business-contract changes.

A simple application interface lets you swap implementations without changing callers:

~~~java
public interface CatalogGateway {
    ProductData getProduct(long productId) throws CatalogGatewayException;
}
~~~

**ProductData** and **CatalogGatewayException** are application-defined types. One implementation can use HttpURLConnection while another uses HttpClient, both returning business results and error categories per the interface contract. Once the new implementation is verified compatible, remove legacy code paths to avoid maintaining two diverging API-calling policies indefinitely.

## 15. Pre- and Post-Migration Compatibility Test Matrix

Do not test only 200 OK. Production clients encounter much uglier cases:

| Simulated Scenario | What to Verify |
| --- | --- |
| 200 returning valid JSON | Exact URI, method, Accept, Content-Type, DTO |
| 201 with Location | Preserves new resource URI |
| 204/304/HEAD | Does not attempt to parse JSON from empty body |
| 400/404/422 with application/problem+json | Preserves status and API error code |
| 500 returning HTML or empty body | Does not assume error body is always JSON |
| 301/302 and 307/308 | Redirect policy, method, body, host, and credentials |
| 429 or 503 with Retry-After | Retries only per semantics, deadline, and proper backoff |
| Large response without Content-Length | Does not buffer unboundedly onto heap |
| Server drops mid-response | Reports incomplete body failure, closes stream |
| Bad DNS / TCP refused / invalid TLS cert | Separates transport errors from HTTP status |
| Slow connect, slow headers, slow body | Timeouts act per stage accurately |
| POST processed but response lost | Does not create duplicate transaction on retry |
| Multiple Set-Cookie headers | Neither lost nor wrongly merged |
| High concurrency | No connection/thread exhaustion, bodies released |
| SendAsync cancelled | No resource leaks, no automatic transaction retry |
| HTTP/2 unsupported by server | Fallback works without assuming fixed protocol |

Mock HTTP servers or network-simulating proxies are useful for generating deterministic failures. For each case, verify both **caller return value** and **operational metadata**: status/error group, latency, request ID, attempt count, and body cleanup.

### Practical Scenario: Payment Timeout

The legacy system sends POST /payments using HttpURLConnection. getInputStream() fails due to a dropped connection, yet the server already recorded the payment. If migrating to HttpClient and adding uncontrolled auto-retries, duplicate-payment risk remains and can worsen.

Safer design:

- Issue a unique **idempotency key** per logical transaction if supported by the server.
- Send the key with POST per the API contract and persist the mapping to the business transaction.
- If a timeout occurs before response, query status or retry **per deduplication contract** rather than assuming failure.
- Honor total deadline, bound attempt counts, and retain request IDs for reconciliation.

Switching HTTP libraries only upgrades the execution tool; business consistency must be designed independently of the library.

## 16. Reviewer Migration Checklist

- [ ] Application runs on at least Java 11 and API compatibility with the actual JDK version has been verified?
- [ ] HttpClient created once or per reasonable config profile, with clear lifecycle ownership?
- [ ] URIs and queries encoded per component, mitigated against SSRF for untrusted inputs?
- [ ] Method, Content-Type, Accept, Authorization, and body bytes unchanged unintentionally?
- [ ] Multi-value headers handled cleanly, tokens/cookies excluded from logs?
- [ ] Redirect policy stated explicitly instead of relying on differing API defaults?
- [ ] 4xx/5xx responses separated from IOException, timeouts, and body-parse errors?
- [ ] Replaced getInputStream/getErrorStream with appropriate BodyHandlers and body-reading policies?
- [ ] Large or streaming bodies have byte/time limits, and streams close even on error?
- [ ] Connect timeout and request timeout chosen per SLA; overall deadline spans retries?
- [ ] No dangerous retries added to POST/PATCH or non-replayable body requests?
- [ ] Cookies, proxies, TLS trust, and authentication scoped properly?
- [ ] Tested abnormal networks, concurrent load, HTTP/2 fallback, and connection management?
- [ ] Logs/metrics capture status, request ID, duration, and error type while redacting sensitive data?

## 17. Self-Check Questions

1. Why can HttpURLConnection still reuse TCP connections even without a shared HttpClient object?
2. If legacy code calls getInputStream() and catches IOException on HTTP 404, where should error details be read from?
3. In java.net.http, does a server returning 503 make client.send() automatically throw IOException?
4. Why should you not replace setReadTimeout(5_000) directly with request.timeout(Duration.ofSeconds(5)) without analyzing body handling?
5. Does HttpClient.Builder.version(HTTP_2) guarantee every request travels over HTTP/2?
6. When migrating POST to BodyPublishers.ofString(), what is responsible for serializing the DTO to JSON and setting Content-Type?
7. What makes PATCH more convenient when moving from HttpURLConnection to HttpRequest.Builder?
8. After receiving HttpResponse<InputStream>, what must you do once done reading or deciding not to read the body?
9. During migration, why must redirects be tested even if business code never calls Location directly?
10. A payment times out after sending the request: should you automatically resend without checking state?

**Suggested Answers:** (1) The legacy implementation has its own keep-alive mechanism. (2) getResponseCode() and getErrorStream(), noting error stream may be null. (3) No; 503 is a valid HTTP response. (4) Per-read timeout differs from request timeout/deadlines and how streaming works. (5) No, it also depends on server, proxy, and protocol negotiation. (6) Application layer/JSON mapper; BodyPublisher only emits bytes. (7) method(name, publisher) supports arbitrary methods. (8) Read/close the stream inside try-with-resources to free resources. (9) Default redirect policies differ, and methods and credentials can be affected. (10) No; idempotency or reconciliation is required.

## Official References

- [Java SE 11 — HttpURLConnection](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/HttpURLConnection.html): methods, headers, timeouts, response codes, error streams.
- [Java SE 11 — java.net.http package](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/module-summary.html): standard HTTP Client since JDK 11.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): send, sendAsync, configuration, and client reuse.
- [Java SE 11 — HttpRequest](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html): builder, methods, headers, and body publishers.
- [Java SE 11 — HttpResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): status, headers, body, and body handlers.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): semantics of methods, statuses, redirects, headers, and request conditions.

Migrating from HttpURLConnection to java.net.http yields a cleaner API separation, supports asynchronous sending and HTTP/2, and makes body-reception strategies explicit. The greatest value comes when changes to timeouts, redirects, errors, resources, and retries are tested against the service's actual contract.
