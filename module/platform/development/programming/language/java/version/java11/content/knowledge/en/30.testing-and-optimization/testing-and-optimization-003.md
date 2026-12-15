# Testing and Optimizing HTTP Status, Timeout, Redirect, and Connection Failures (Java 11+)

## 1. Objectives and Scope

When programming HTTP in Java, many bugs stem from **equating HTTP status codes with network errors**, **confusing connect timeout with request timeout**, or **failing to realize that a redirect can change POST to GET**. A program that works reliably in a test environment can still fail in production due to connection refusals, DNS/TLS failures, 503 responses, slow responses, cross-host redirects, or unbounded retries.

This lesson in the **Testing and Optimization** group uses the **`java.net.http`** module, the official public API of Java 11 and later (JEP 321), to address four areas:

1. **HTTP status:** `200`/`204`, `3xx`, `4xx`, and `5xx`; when you receive an `HttpResponse`, and when to handle business errors or retry.
2. **Timeouts:** `HttpClient.Builder.connectTimeout(Duration)` and `HttpRequest.Builder.timeout(Duration)`, exception types, and connection reuse cases.
3. **Redirects:** `HttpClient.Redirect.NEVER`, `NORMAL`, `ALWAYS`; `302`, `303`, `307`/`308`, HTTP method changes, redirect history, and sensitive information exposure risks.
4. **Connection failures:** `ConnectException`, `HttpConnectTimeoutException`, `UnknownHostException`, `SSLHandshakeException`, `IOException`, `InterruptedException`; differences between `send` and `sendAsync`, and how to test and optimize safely.

This lesson includes a **complete Java 11 program** that runs a self-contained loopback HTTP server, verifies 14 deterministic outcomes, and requires no Internet access. Scenarios requiring special environments (real DNS, TLS certificates, TCP blackholes, proxies) are presented **as integration test scenarios**, without fabricating deterministic stdout.

**Special Note:** Use only knowledge and APIs **that still apply in current JDKs**. Distinguish features available since Java 11 from APIs introduced in newer JDKs. This example **does not call `HttpClient.close()` or `shutdown()`** because those lifecycle methods were added after Java 11; it uses the public `java.net.http` API of Java 11 and `jdk.httpserver` in the test fixture.

## 2. Draw the Right Boundary: HTTP Response Differs from Transport Failure

Typical processing flow:

```text
Java HttpClient
   |
   +-- connection/DNS/TCP/TLS succeeded
   |       |
   |       +-- server sends HTTP response
   |               |
   |               +-- 2xx: receive HttpResponse, handle success
   |               +-- 3xx: receive or follow redirect per policy
   |               +-- 4xx: receive HttpResponse, handle client/business error
   |               +-- 5xx: receive HttpResponse, handle server error/backoff
   |
   +-- failed to establish/maintain HTTP exchange
           |
           +-- connect refused / DNS / TLS / I/O
           +-- connect timeout / request timeout
           +-- send(): IOException/InterruptedException
           +-- sendAsync(): CompletableFuture completed exceptionally
```

**Most important point:** `404 Not Found`, `429 Too Many Requests`, or `503 Service Unavailable` **do not automatically make `HttpClient.send(...)` throw an `IOException`**. The server sent a valid HTTP response, so you still receive an `HttpResponse<T>` to inspect `statusCode()`, headers, and body.

`IOException` covers **communication/read-write/transport** errors; 4xx/5xx status codes require **explicit business decisions** based on `statusCode()`.

### 2.1. Proper Branching Example

```java
HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();
if (status >= 200 && status < 300) {
    // HTTP success; continue checking payload/application contract.
} else if (status == 404) {
    // Resource does not exist or is not visible.
} else if (status == 429) {
    // Rate limited; consider Retry-After and retry policy.
} else if (status >= 500) {
    // Server error; do not blindly retry every request.
} else {
    // Handle remaining statuses per API contract.
}
```

This is a **snippet**: it requires `HttpClient client`, `HttpRequest request`, imports, and `IOException`/`InterruptedException` handling. The complete program in Section 9 runs a local server to demonstrate this behavior.

Do not wrap everything in `catch (IOException)` assuming it will catch 404 or 503.

### 2.2. Table of Meaningful Statuses in Testing

| Status | Common Meaning | Application Action |
| --- | --- | --- |
| `200 OK` | Success, may include body | Parse/validate payload per contract |
| `201 Created` | Resource created successfully | Inspect `Location`/body if API requires |
| `202 Accepted` | Accepted, processing may still be pending | Poll/callback per server protocol |
| `204 No Content` | Success with no body | Do not parse an empty string as JSON |
| `301 Moved Permanently` / `302 Found` | Resource relocated | Check redirect policy and method semantics |
| `303 See Other` | Redirect to another resource, typically via GET | Verify method after redirect |
| `307 Temporary Redirect` | Redirect preserving HTTP method/body per spec | Only follow if body can be safely replayed |
| `308 Permanent Redirect` | Permanent redirect preserving method/body per spec | Be careful replaying POST/PUT |
| `400 Bad Request` | Invalid request | Fix input/schema; usually do not retry identically |
| `401 Unauthorized` | Missing/invalid credentials | Follow auth/refresh policy |
| `403 Forbidden` | Insufficient permissions | Do not retry fruitlessly |
| `404 Not Found` | Resource missing or hidden | Per business logic: absent, fail, or fallback |
| `408 Request Timeout` | Server timed out waiting for request | May retry per idempotency policy |
| `409 Conflict` | State conflict | Reconcile instead of unconditionally retrying |
| `412 Precondition Failed` | `If-Match`/ETag precondition not met | Refresh state and resolve conflict |
| `422 Unprocessable Content` | Syntactically valid but unprocessable data | Fix data before calling again |
| `429 Too Many Requests` | Rate limited | Read `Retry-After` if present, bounded backoff |
| `500 Internal Server Error` | General server error | Analyze semantics/idempotency before retrying |
| `502 Bad Gateway` | Gateway received invalid upstream response | May retry with budget and backoff |
| `503 Service Unavailable` | Temporarily overloaded/maintenance | May retry with limits, honoring `Retry-After` |
| `504 Gateway Timeout` | Gateway did not receive upstream response in time | Consider retry vs double-processing risk |

**A status code only describes the outcome of the HTTP exchange**, not whether the business operation fully succeeded or failed. For instance, the server may have received and committed an order right before the response connection dropped; retrying POST without an idempotency key can create a duplicate order.

### 2.3. 204 and 404 with BodyHandler

When using `HttpResponse.BodyHandlers.ofString()`:

- `200` with text body: returns the corresponding String.
- `204`: successful response, body is typically an empty string. **Do not make a JSON parser try to read an empty String as a JSON object**.
- `404`/`503`: the body may also contain error details (JSON or text). Read/validate it separately according to status rather than ignoring it.
- Using `BodyHandlers.discarding()` gives `HttpResponse<Void>` without retaining the body; suitable when only metadata/status are needed.

Never log entire error bodies in production logs. They can be huge, contain sensitive data, or hold untrusted content; bound size, strip secrets, and determine encoding from the API contract.

## 3. Configuring HttpClient and HttpRequest for Java 11

A typical HTTP client configuration:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NORMAL)
        .version(HttpClient.Version.HTTP_2)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/items"))
        .timeout(Duration.ofSeconds(8))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
```

This is an **illustrative snippet**: `api.example.com` is a sample URL and does not require live access. Requires imports `java.net.URI`, `java.net.http.*`, `java.time.Duration`, and exception handling.

### 3.1. Reuse One Client Across Many Requests

Once built with `build()`, `HttpClient` has immutable configuration and manages connection pools, protocol negotiation, and shared resources. Creating a new client for **every request** reduces connection reuse and increases DNS/TCP/TLS overhead.

**Recommendation:** reuse one client over the service lifecycle or per distinct configuration group; each request carries its own URI, timeout, and headers. Do not share a single mutable `HttpRequest.Builder` across threads without synchronization; build independent `HttpRequest` instances instead.

**Version note:** Java 11's `HttpClient` **does not implement `AutoCloseable`**. Shutdown/close APIs appeared in newer JDKs and must not be used in `--release 11` source. On Java 11, manage any custom executor you supplied yourself, and avoid creating clients indefinitely.

### 3.2. HTTP/2 Is a Preference, Not a Guarantee

`version(HttpClient.Version.HTTP_2)` sets the preferred protocol version; it does not force every server to speak HTTP/2. With servers that do not support it or use HTTP/1.1, the client can negotiate HTTP/1.1. `response.version()` reports the actual negotiated version.

In the loopback test in Section 9, we choose `HTTP_1_1` for compatibility with `com.sun.net.httpserver.HttpServer`, a minimal test server fixture.

## 4. Connect Timeout vs. Request Timeout

These two timeouts operate at **different layers**:

| Property | Configuration | Meaning |
| --- | --- | --- |
| Connect timeout | `HttpClient.newBuilder().connectTimeout(Duration)` | Time allowed for **establishing a new connection** |
| Request timeout | `HttpRequest.newBuilder().timeout(Duration)` | Response deadline for a request per `HttpClient` contract |
| Application deadline | Managed by the application | May cover retries, backoff, parsing, and downstream ops |
| Server-side timeout | Server, proxy, LB, gateway config | Independent of client timeouts; can yield HTTP 408/504 |

### 4.1. `connectTimeout` Only Applies When Opening a New Connection

Example:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();
```

If the client needs to open a new TCP connection and cannot establish it within the specified duration, `send(...)` can throw `HttpConnectTimeoutException`; `sendAsync(...)` completes the future exceptionally with the corresponding cause.

**Important:** when a request **reuses an existing pooled connection**, connect timeout **no longer provides a useful bound** on how long the server takes to respond. Never set only `connectTimeout` and assume every request is bounded.

### 4.2. `HttpRequest.Builder.timeout` Bounds the Request

```java
HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://api.example.com/report"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
```

If the response is not received within the timeout, `send(...)` throws `HttpTimeoutException`; with `sendAsync(...)`, the future completes exceptionally with a cause that can be `HttpTimeoutException`.

Do not assume this means "timeout only while reading the body" or "guaranteed limit on the entire business flow from button click to database commit". The JDK API bounds receiving the HTTP response; an application deadline must also account for queueing, retry delays, parsing, and downstream work. With `BodyHandlers.ofInputStream()`, the application receives the stream and may keep reading long after `send` returns; design stream lifecycle/timeouts accordingly.

### 4.3. How Do the Two Timeouts Interact?

- `connectTimeout=2s`, `request.timeout=5s`: a slow new connection can trigger connect timeout; if connection succeeds in time but the server responds slowly, request timeout can trigger.
- `connectTimeout=10s`, `request.timeout=1s`: the shorter request timeout can terminate the request first. Do not rely on a strict exception ordering when multiple timers race.
- Omitting request timeout on a request can allow an HTTP exchange to hang for a very long time. Java 11 docs state that setting no timeout corresponds to an infinite wait with respect to that property.
- `Duration` values must be **positive**; do not pass `Duration.ZERO` to mean "wait forever".

### 4.4. Distinguishing Exception Subtypes

`HttpConnectTimeoutException` **extends `HttpTimeoutException`**, and `HttpTimeoutException` extends `IOException`. Therefore catch subclasses before superclasses:

```java
try {
    HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());
    // Handle statusCode here.
} catch (HttpConnectTimeoutException e) {
    // New connection exceeded allowed duration.
} catch (HttpTimeoutException e) {
    // Request exceeded allowed duration.
} catch (IOException e) {
    // Other transport/I/O error.
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Cancel or transition current task state appropriately.
}
```

This snippet requires imports; never place `catch (HttpTimeoutException)` before `HttpConnectTimeoutException`, or the subclass branch becomes unreachable.

### 4.5. Timeout Does Not Guarantee the Server Did Not Act

When the client times out, the request may **already have been sent**, and the server may **still be processing** or may have committed to the database. This matters most for POST/PUT/DELETE with side effects.

Never infer from `HttpTimeoutException` that "the server received nothing". Safe retries require **idempotency** or API-side idempotency keys/operation IDs and state reconciliation.

## 5. Redirects: NEVER, NORMAL, ALWAYS

`HttpClient.Redirect` offers three policies since Java 11:

| Policy | Behavior | Note |
| --- | --- | --- |
| `NEVER` | **Do not follow** redirects automatically | **Default** of `HttpClient` in Java 11; returns 3xx response directly |
| `NORMAL` | Follow redirects except **HTTPS → HTTP** | Blocks HTTPS-to-HTTP downgrade; usually safer than `ALWAYS` |
| `ALWAYS` | Follow redirects per `HttpClient` rules, including **HTTPS → HTTP** | Security risk of leaking data on downgrade |

Example:

```java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NORMAL)
        .build();
```

**If `followRedirects(...)` is omitted, the default is `NEVER`.** When receiving `302`, `HttpResponse.statusCode()` can be `302` and `headers().firstValue("Location")` holds the redirect target.

### 5.1. Method and Body May Change on Redirect

| Status | Typical Redirect Behavior | What to Test |
| --- | --- | --- |
| `301` / `302` | In JDK `HttpClient`, a POST receiving these statuses may be **converted to GET** per Java 11 implementation notes | Do not assume the POST body continues to be sent |
| `303` | After POST, client uses GET to fetch target resource | Do not expect POST to be preserved |
| `307` | Preserves HTTP method and body per spec | Ensure body publisher is replayable |
| `308` | Permanent redirect preserving method/body per spec | Be careful replaying POST/PUT |

**Tested example:** POST to `/redirect307` returns response body `POST` from the target endpoint; POST to `/redirect303` returns response body `GET`.

### 5.2. Redirect History and Final URI

When following automatically, the returned response is normally the **final response**:

```java
HttpResponse<String> response =
        client.send(req, HttpResponse.BodyHandlers.ofString());

int finalStatus = response.statusCode();
URI finalUri = response.uri();

boolean had302 = response.previousResponse()
        .map(previous -> previous.statusCode() == 302)
        .orElse(false);
```

`previousResponse()` returns an `Optional` to traverse the redirect chain if present. You can walk multiple hops by looping through `previousResponse()`, while avoiding logging full headers containing credentials. `response.uri()` is the actual final response URI; check it when the final endpoint must belong to an allowlist.

### 5.3. Security Risks of Automatic Redirect Following

- **HTTPS → HTTP downgrade:** avoid `ALWAYS` for sensitive data; `NORMAL` blocks this transition.
- **Cross-origin redirect:** `Location` can point to an attacker-controlled host; never send credentials/cookies/tokens to untrusted targets. Even though the client applies header policies, the application must still manage credentials and host allowlists.
- **Redirect loops:** enforce hop limits; the client has its own internal limit, yet the application should not assume arbitrary redirect chains are valid.
- **Body replay:** streaming POST/PUT bodies may not be replayable. A one-shot `BodyPublisher` can cause redirects/retries to fail.
- **Method conversion:** automatically following `302` from POST can switch it to GET, causing unexpected server behavior.
- **SSRF:** never build a proxy/crawler taking user URLs and following redirects to localhost/private/internal metadata endpoints without validating every hop in the chain.

When strict control is needed, use `NEVER`, read `Location` manually, validate scheme/host/port/path, block private networks, or use an HTTP layer with controlled redirect policies.

## 6. Distinguishing Connection Errors from HTTP Error Statuses

### 6.1. Common Error Table

| Category | Example Exception/Status | Scenario |
| --- | --- | --- |
| HTTP error | `404` / `429` / `503` | Server returned an HTTP response; does not automatically throw `IOException` |
| TCP connect refused | `java.net.ConnectException` | No listener on host:port or firewall actively rejects |
| TCP connect timeout | `HttpConnectTimeoutException` | New connection did not complete in time |
| Request timeout | `HttpTimeoutException` | HTTP response not received within deadline |
| DNS failure | `UnknownHostException` or corresponding I/O cause | Hostname could not be resolved |
| TLS handshake | `SSLHandshakeException` | Certificate, trust chain, protocol/cipher mismatch |
| Remote peer reset / I/O | `IOException` and subclasses, possibly wrapped | Connection closed abruptly during transfer |
| Application thread interrupted | `InterruptedException` with `send()` | Waiting thread interrupted/cancelled |
| Async failure | `CompletableFuture` completed exceptionally | Cause is transport/timeout/TLS or other error |
| Body parsing | Application JSON parser exception | HTTP exchange succeeded, but payload is invalid |

**Do not write logic relying solely on `getMessage()` strings** like `"Connection refused"`: text varies across OSes, JDKs, TLS providers, and locales. Classify by type/cause and log sufficient context.

### 6.2. ConnectException Is Not Connect Timeout

- **ConnectException:** TCP connection refused or certain connect errors; often happens nearly instantaneously.
- **HttpConnectTimeoutException:** timed out waiting to establish a new connection; may result from network filtering/packet loss or an unresponsive path.
- **HttpTimeoutException:** request deadline exceeded, not necessarily during the TCP connect phase.

The test in Section 9 creates a loopback `HttpServer`, stops it, and calls the closed port with a new `HttpClient`. It observes **`ConnectException`**; it does not try to simulate a TCP blackhole to force `HttpConnectTimeoutException` because real network environments rarely allow deterministic blackhole tests without firewall privileges.

### 6.3. DNS and TLS Branches Need Controlled Tests

- **DNS:** use a test resolver/fake network layer or dedicated integration environment. Do not assume every fake domain produces `UnknownHostException`: proxies, DNS search domains, and network configurations vary.
- **TLS:** test untrusted certificates, hostname mismatches, expired certs, or TLS version mismatches using an intentionally configured local TLS fixture. Never "fix" errors by disabling certificate validation in production.
- **Proxy:** distinguish errors connecting to the proxy from upstream errors, and check `407 Proxy Authentication Required` where appropriate.
- **Service discovery:** verify host/port, IPv4/IPv6, container namespaces, DNS TTL, and connection reuse. An app working on a laptop does not guarantee identical addressing in Kubernetes.

### 6.4. IOException While Reading Body After a Valid Status

Even after receiving the status line and headers, **reading the body** can still fail due to network reset or truncated data. With `BodyHandlers.ofString()`, reading the body happens as part of receiving the response. With `BodyHandlers.ofInputStream()` or other streaming handlers, errors can arise while **the application reads the stream** after `send()` returns.

Always close `InputStream`/resources when streaming; do not hold references to response bodies indefinitely. Reading huge JSON bodies with `ofString()` causes memory pressure, so use streaming and size limits for large or untrusted payloads.

## 7. Synchronous send() vs. Asynchronous sendAsync()

### 7.1. send(): Direct Exceptions

```java
try {
    HttpResponse<String> r =
            client.send(request, HttpResponse.BodyHandlers.ofString());
    System.out.println("status=" + r.statusCode());
} catch (HttpTimeoutException e) {
    // Timeout.
} catch (IOException e) {
    // Network/I/O error.
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Do not swallow interruption signal.
}
```

**`InterruptedException`** indicates the thread was interrupted while waiting. Restore the interrupt flag via `Thread.currentThread().interrupt()` if the handler does not rethrow, then exit/cancel work cleanly. Interruption or cancellation does not prove the server never received the request.

### 7.2. sendAsync(): Returns CompletableFuture

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

future.thenAccept(r -> {
    // HTTP 404/503 also arrive here if a valid response was received.
    System.out.println(r.statusCode());
}).exceptionally(error -> {
    // I/O/timeout error or future processing error.
    System.err.println(error.getClass().getSimpleName());
    return null;
});
```

This **snippet** needs imports, `client/request` variables, and future lifecycle management. Calling `future.join()` on an exceptionally completed future normally throws `CompletionException` whose `getCause()` is the original exception. Calling `future.get()` wraps errors in `ExecutionException`; inspect `getCause()` and preserve interruption.

**Conclusion:** `sendAsync()` does not "synchronously throw `IOException` on call". Most HTTP exchange failures flow into an **exceptionally completed future**.

### 7.3. Why Retrying a Failed Future Can Still Cause Duplicates

An exceptionally completed future can occur **after the server has already executed side effects**. A network reset, timeout, or client cancellation only means **the client did not receive a success response**, not that the server never processed the request.

For payment/order POSTs, if the API supports it, use an **idempotency key** (reusing the same key across retries) or operation ID and state reconciliation. For GET/HEAD (side-effect-free per contract), retries are generally safer, though still requiring bounds to prevent request storms.

## 8. Practical Retry and Optimization Strategies

### 8.1. Do Not Use a Blanket "Retry All 5xx" Rule

A solid policy evaluates:

1. **Operation type:** GET/HEAD vs. write request; is the body replayable?
2. **Error type:** 503/502/504/429/408 are common **retry candidates**, yet retrying is not always right; 400/401/403/404 mostly should not be retried identically.
3. **Server guidance:** `Retry-After`, rate-limit headers, circuit breakers.
4. **Retry budget:** max attempts, deadline, backoff, jitter, concurrency limits.
5. **Idempotency:** ensuring duplicate requests do not cause unintended side effects.
6. **Observability:** log/metric causes and attempt counts without logging credentials.

### 8.2. Classify Status to Decide, Instead of Throwing Identically on Everything

```java
static boolean retryCandidate(int status) {
    return status == 408 || status == 429
            || status == 502 || status == 503 || status == 504;
}
```

This is an **illustrative function**, not a complete retry policy. Even when `retryCandidate(503)` is true, **only retry** if the method, body, idempotency, and deadline permit. Other statuses, including `500` or `409`, may require specific handling per the API contract.

### 8.3. Backoff, Jitter, and Retry-After

`Retry-After` can be expressed in seconds or as an HTTP-date. The application should:

- Prefer the server-advertised delay if valid and within budget.
- Apply exponential backoff with jitter and a **max delay** to avoid synchronized retry bursts.
- Enforce max attempts (e.g., 2–3 for suitable endpoints) and an **overall deadline**.
- Use a circuit breaker or outbound rate limit if failures persist.
- Never call `Thread.sleep` directly on an event loop or busy executor thread; use a scheduler suited to async architecture.

Example:

```text
Attempt 1: response 503 + Retry-After: 2
Wait (if remaining deadline allows) >= 2s per policy.
Attempt 2: idempotent GET, same correlation ID.
If still failing: return categorized error, do not retry forever.
```

**This is an illustrative scenario**, not output from the main program. `Retry-After` is not a command to exceed all deadlines. With 100 ms left in the budget, do not wait 2s only to fire an already expired request.

### 8.4. Connection Reuse and Time Management

To optimize:

- Reuse `HttpClient` instead of creating one per call.
- Set sensible connect timeout, request timeout, and application-level deadlines, measuring p95/p99 rather than guessing.
- Choose a `BodyHandler` suited to payload size and type.
- Close streams when streaming to avoid connection leaks.
- Do not follow untrusted redirects or excessive hops.
- Bound concurrency and retry budgets to avoid amplifying load on a struggling server.
- Emit metrics for latency, status, exception class, redirect count, and destination host/endpoint template, **never logging access tokens**.
- Watch the executor used for `sendAsync`/continuations; do not block I/O threads with heavy parsing or arbitrary `sleep` calls.

## 9. Complete Java 11 Program: 14 HTTP Test Cases

The lab creates an HTTP server **listening only on loopback `127.0.0.1`** with an OS-assigned port. It needs no Internet access, calls no external APIs, and writes no production files.

It tests:

- Returning `200` + body; `404` + body; `503`; `204` with empty body.
- Default `Redirect.NEVER` preserving status `302`.
- `Redirect.NORMAL` following `302` to `200 OK` and inspecting `previousResponse()`.
- `307` preserving POST method; `303` changing POST to GET.
- Synchronous request timeout `HttpTimeoutException`; async HTTP `404` completing normally; async timeout wrapped in `CompletionException`.
- Stopping the server and using a new `HttpClient` to verify `ConnectException`.
- Cleaning up the server executor in `finally`.

**File `HttpFailureModesDemo.java`:**

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.ConnectException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class HttpFailureModesDemo {
    static void reply(HttpExchange ex, int status, String text) throws IOException {
        ex.getRequestBody().readAllBytes();
        byte[] data = text.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set("Content-Type", "text/plain; charset=utf-8");
        if (status == 204) {
            ex.sendResponseHeaders(204, -1);
        } else {
            ex.sendResponseHeaders(status, data.length);
            try (var body = ex.getResponseBody()) {
                body.write(data);
            } catch (IOException clientDisconnected) {
                // Expected for deliberately timed-out /slow test.
            }
        }
        ex.close();
    }

    static void redirect(HttpExchange ex, int status, String location)
            throws IOException {
        ex.getRequestBody().readAllBytes();
        ex.getResponseHeaders().add("Location", location);
        ex.sendResponseHeaders(status, -1);
        ex.close();
    }

    static HttpRequest get(String base, String route) {
        return HttpRequest.newBuilder(URI.create(base + route))
                .GET().build();
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService serverPool = Executors.newFixedThreadPool(4);
        server.setExecutor(serverPool);
        server.createContext("/ok", ex -> reply(ex, 200, "OK"));
        server.createContext("/missing", ex -> reply(ex, 404, "MISSING"));
        server.createContext("/unavailable", ex -> reply(ex, 503, "RETRY LATER"));
        server.createContext("/no-content", ex -> reply(ex, 204, ""));
        server.createContext("/redirect302", ex -> redirect(ex, 302, "/ok"));
        server.createContext("/redirect307", ex -> redirect(ex, 307, "/method"));
        server.createContext("/redirect303", ex -> redirect(ex, 303, "/method"));
        server.createContext("/method", ex -> reply(ex, 200, ex.getRequestMethod()));
        server.createContext("/slow", ex -> {
            try {
                Thread.sleep(500);
                reply(ex, 200, "LATE");
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                ex.close();
            }
        });
        server.start();
        String base = "http://127.0.0.1:" + server.getAddress().getPort();

        HttpClient noRedirect = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(2))
                .build();
        HttpClient follow = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .followRedirects(HttpClient.Redirect.NORMAL)
                .connectTimeout(Duration.ofSeconds(2))
                .build();
        try {
            var ok = noRedirect.send(
                    get(base, "/ok"), HttpResponse.BodyHandlers.ofString());
            System.out.println("200 body: " + ok.body());

            var missing = noRedirect.send(
                    get(base, "/missing"), HttpResponse.BodyHandlers.ofString());
            System.out.println("404 status: " + missing.statusCode());
            System.out.println("404 body: " + missing.body());

            var unavailable = noRedirect.send(
                    get(base, "/unavailable"), HttpResponse.BodyHandlers.ofString());
            System.out.println("503 status: " + unavailable.statusCode());

            var noContent = noRedirect.send(
                    get(base, "/no-content"), HttpResponse.BodyHandlers.ofString());
            System.out.println("204 body empty: " + noContent.body().isEmpty());

            var redirectRaw = noRedirect.send(
                    get(base, "/redirect302"), HttpResponse.BodyHandlers.ofString());
            System.out.println("default redirect status: "
                    + redirectRaw.statusCode());

            var redirectFollowed = follow.send(
                    get(base, "/redirect302"), HttpResponse.BodyHandlers.ofString());
            System.out.println("NORMAL redirect result: "
                    + redirectFollowed.statusCode() + " "
                    + redirectFollowed.body());
            System.out.println("redirect history 302: " +
                    redirectFollowed.previousResponse()
                        .map(r -> r.statusCode() == 302).orElse(false));

            HttpRequest post307 = HttpRequest.newBuilder(
                    URI.create(base + "/redirect307"))
                    .POST(HttpRequest.BodyPublishers.ofString("payload")).build();
            var response307 = follow.send(
                    post307, HttpResponse.BodyHandlers.ofString());
            System.out.println("307 preserves method: " + response307.body());

            HttpRequest post303 = HttpRequest.newBuilder(
                    URI.create(base + "/redirect303"))
                    .POST(HttpRequest.BodyPublishers.ofString("payload")).build();
            var response303 = follow.send(
                    post303, HttpResponse.BodyHandlers.ofString());
            System.out.println("303 changes method: " + response303.body());

            HttpRequest slow = HttpRequest.newBuilder(
                    URI.create(base + "/slow"))
                    .timeout(Duration.ofMillis(100))
                    .GET().build();
            try {
                follow.send(slow, HttpResponse.BodyHandlers.ofString());
                System.out.println("sync timeout: NOT THROWN");
            } catch (HttpTimeoutException expected) {
                System.out.println("sync timeout: "
                        + expected.getClass().getSimpleName());
            }

            var asyncStatus = follow.sendAsync(
                    get(base, "/missing"), HttpResponse.BodyHandlers.ofString())
                    .join();
            System.out.println("async 404 status: " + asyncStatus.statusCode());
            try {
                follow.sendAsync(
                        slow, HttpResponse.BodyHandlers.ofString()).join();
                System.out.println("async timeout: NOT THROWN");
            } catch (CompletionException expected) {
                System.out.println("async timeout cause: "
                        + expected.getCause().getClass().getSimpleName());
            }
        } finally {
            server.stop(0);
            serverPool.shutdownNow();
        }

        HttpClient newClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();
        try {
            newClient.send(
                    get(base, "/ok"), HttpResponse.BodyHandlers.ofString());
            System.out.println("connection refusal: NOT THROWN");
        } catch (ConnectException expected) {
            System.out.println("connection refusal: "
                    + expected.getClass().getSimpleName());
        }
    }
}
```

### 9.1. Compiling and Running

Because the server fixture belongs to the JDK `jdk.httpserver` module, declare this module when compiling and running. `java.net.http` is available from the unnamed module on the classpath without needing a `module-info.java` in this example.

Linux/macOS:

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 HttpFailureModesDemo.java
java --add-modules jdk.httpserver HttpFailureModesDemo
```

Windows PowerShell:

```powershell
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 .\HttpFailureModesDemo.java
java --add-modules jdk.httpserver -cp . HttpFailureModesDemo
```

The program uses `var` for local variables, supported since Java 10; it **compiles cleanly with `--release 11`**.

**Verified exact output (14 lines):**

```text
200 body: OK
404 status: 404
404 body: MISSING
503 status: 503
204 body empty: true
default redirect status: 302
NORMAL redirect result: 200 OK
redirect history 302: true
307 preserves method: POST
303 changes method: GET
sync timeout: HttpTimeoutException
async 404 status: 404
async timeout cause: HttpTimeoutException
connection refusal: ConnectException
```

Confirmed `javac --release 11` succeeds, the program exits with code 0, and prints the exact 14 lines in the local test environment. The connection refusal result depends on the port remaining closed at call time; in specially intercepted network environments, the `IOException` subtype may differ. Do not hardcode every network failure to `ConnectException`.

### 9.2. Why Is the Timeout Test Reliable?

The `/slow` endpoint intentionally sleeps **500 ms**, while `HttpRequest.timeout` is **100 ms**. The margin is wide enough for much greater stability than sleeping 101 ms against a 100 ms timeout. Even so, OS scheduling and system load can still affect runs; CI must report timeouts/test failures clearly rather than silently ignoring them.

The server uses its own thread pool so other requests are not blocked by `/slow`. After the client times out, the server may still attempt to write the response and hit an `IOException` on the closed connection. In the fixture, write errors on client disconnect are caught so they do not clutter the test.

### 9.3. Why Must Redirect Tests Check the Method?

A test asserting only a final status of `200` can miss a dangerous bug: the initial request was POST, yet the destination server received GET. Both `/redirect307` and `/redirect303` echo back the method observed at the destination server, explicitly verifying:

```text
POST -> 307 -> POST
POST -> 303 -> GET
```

For APIs with side effects, also verify body, headers, and idempotency policies when following redirects. Never allow a client to automatically follow redirects to an uncontrolled origin simply because the initial status was 302.

### 9.4. Why Are 404/503 Not Caught?

The test calls `HttpClient.send(...)` and receives an `HttpResponse` object for both `404` and `503`. If an application policy states "non-2xx is an error", it must **translate that response into a business result or application-level exception** in the API client layer rather than expecting `HttpClient` to do so.

The async test receives `404` normally through `sendAsync(...).join()` without a `CompletionException`. Conversely, async timeout produces an exceptionally completed future, and `join()` wraps the cause in `CompletionException`.

### 9.5. Do Not Use Illustrative Outputs as Benchmarks

This program spawns an HTTP server in the same JVM, uses sleeps, and manages connections; it exists to **verify semantics**, not to benchmark production throughput/latency. Never cite the program's execution time or thread count as performance metrics. Proper benchmarks require an independent setup, warm-up, load generator, metrics, repeated runs, and proper statistics.

## 10. Test Matrix Needed in a Real API Client

| Case | Fixture / Condition | Assertion |
| --- | --- | --- |
| 200 + valid JSON | Server returns schema-compliant payload | Parses cleanly, headers/status valid |
| 204 | Empty response body | Does not attempt to parse empty JSON |
| 404 | Resource does not exist | Returns absent or mapped error per contract |
| 400/422 | Invalid request | Does not retry identically forever |
| 401 | Missing credentials | Bounded auth/refresh flow |
| 403 | Insufficient permissions | Fails with permission classification |
| 409/412 | Conflict or precondition failed | Reconciles state, honors ETag/version |
| 429 | Rate-limited, `Retry-After` | Bounded backoff if idempotent |
| 500 | Server error | Does not blindly retry non-idempotent POST |
| 502/503/504 | Gateway/upstream unavailable | Retry candidate per deadline/idempotency |
| 301/302 | Redirect with `Location` | Correct policy and method handling |
| 303 after POST | Server redirects endpoint | Final method is GET if followed per contract |
| 307/308 after POST | Temporary/permanent redirect | Method/body preserved if followed |
| Redirect HTTPS→HTTP | Downgrade destination | `NORMAL` does not follow |
| Redirect to untrusted host | `Location` points to another domain | No secrets leaked, allowlist enforced |
| Slow response | Local handler slower than request timeout | `HttpTimeoutException` |
| Connect blackhole | Network fixture dropping packets | `HttpConnectTimeoutException` if in connect phase |
| Connection refused | No listener on port | `ConnectException` or corresponding connect error |
| DNS failure | Dedicated DNS fixture | Classify cause without relying on message text |
| TLS invalid certificate | Local HTTPS fixture | `SSLHandshakeException` per TLS flow |
| Body truncated mid-stream | Server closes/resets | `IOException` from exchange/stream; not treated as complete 2xx |
| Async 404 | Server returns 404 | Future succeeds with status 404 |
| Async timeout | Delay > timeout | Future completes exceptionally, unwrap cause |
| Interrupt sync send | Interrupt worker | `InterruptedException`, restore flag |
| Retry POST | With/without idempotency key | No duplicate side effects |
| Retry budget exhausted | N failures, deadline expired | Stop retrying and propagate structured error |

A test suite should avoid depending on the Internet, real wall clocks, or third-party APIs outside dedicated integration tests. A **local HTTP fixture** gives full control over status/redirect/delay. DNS/TLS/blackhole tests may require a containerized integration environment with explicit resource/permission management.

## 11. Designing Outcomes at the API Client Layer

An application's HTTP client library should separate at least three outcome categories:

```text
1) Success HTTP and business content
   - status, parsed payload, trace/correlation ID

2) HTTP response but non-success status
   - status, safe error payload, retry hints

3) Transport/protocol failure
   - exception category, endpoint, latency,
     retryability (only after method/idempotency checks)
```

Do not turn every failure into `null` or a generic `RuntimeException("HTTP failed")` that discards context. Equally, avoid forcing every caller to catch raw network exception classes at every layer when a typed result/error abstraction is cleaner.

### 11.1. Exception Example When Turning Non-2xx Into an Application Error

```java
int code = response.statusCode();
if (code < 200 || code >= 300) {
    throw new IllegalStateException(
            "Remote service returned HTTP " + code);
}
```

This is an **illustrative snippet**, not the default behavior of `HttpClient` and not suitable for every API. For `404` meaning "resource absent", returning `Optional.empty()` may fit; for `409`, routing to conflict resolution may be appropriate.

### 11.2. Do Not Lose Response Diagnostics

In error mapping, record:

- Actual status code.
- Endpoint template (without credentials).
- Correlation/trace ID if provided by the server.
- Validated, parsed `Retry-After` if present.
- Latency measured via `System.nanoTime()` for elapsed duration.
- Exception class and cause chain, stripped of tokens/PII.

Never log full URLs when query strings contain secrets. Limit logging of error bodies and sensitive headers like `Authorization`, `Cookie`, and `Set-Cookie`.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Catching `IOException` to handle HTTP 404 | Catch block skipped; business error missed | Inspect `response.statusCode()` |
| Treating HTTP 503 as a connection failure | Skewed retry policy/metrics | Classify HTTP responses separately |
| Treating HTTP 200 as guaranteed business success | JSON payload may be invalid/semantic error | Validate body/schema/contract |
| Parsing JSON from a 204 body | Empty body crashes parser | Handle 204 separately |
| Setting only connect timeout | Connection reuse renders timeout ineffective | Set an appropriate request timeout |
| Setting only request timeout and treating it as total SLA | Excludes retry/backoff/parsing | Enforce an overall deadline |
| Setting timeout to 0 or negative | Builder throws exception | Use a positive `Duration` |
| Catching `HttpTimeoutException` before `HttpConnectTimeoutException` | Subclass branch unreachable | Catch subtypes first |
| Not restoring the interrupt flag | Cancellation signal lost | `Thread.currentThread().interrupt()` |
| Assuming timeout means server did not process | Retrying POST creates duplicates | Idempotency keys/reconciliation |
| Not unwrapping `CompletionException` | Only wrapper seen; timeout misclassified | Use `getCause()` and check type |
| Calling `CompletableFuture.join()` on an event loop | Blocks and degrades concurrency | Use proper async composition |
| Creating a new `HttpClient` per request | Loses connection reuse, adds TCP/TLS overhead | Reuse client |
| Setting redirect `ALWAYS` with credentials | HTTPS→HTTP downgrade / cross-origin leak | `NORMAL`/`NEVER` + allowlist |
| POST following 302 and assuming POST remains | May switch to GET | Test method or handle redirect manually |
| 307 redirect with a one-shot body publisher | Body cannot be re-sent | Follow only if replay-safe |
| Following redirects indefinitely | Redirect loops/latency | Policy with hop limits |
| Retrying all 5xx and 429 endlessly | Retry storms, amplified overload | Backoff jitter, max attempts/deadline |
| Retrying POST without idempotency | Duplicate transactions/orders | Operation ID/idempotency key |
| Logging full error payloads | Exposes PII/secrets, floods logs | Mask/bound body, bounded logs |
| Using sleep right on the timeout boundary in assertions | Flaky tests due to scheduler | Clear gap between delay and timeout |
| Calling external servers to test 404/503 | Tests depend on third-party network/DNS | Local fixture |
| Disabling TLS validation for convenience | Insecure connections | Use proper certificate fixtures |
| Assuming Java 11 has `HttpClient.close()` | Compile error under `--release 11` | Avoid APIs added only in newer JDKs |

## 13. Self-Check Questions

**Question 1.** Does `HttpClient.send()` throw `IOException` when the server returns `404`?  
**Answer:** No, if the server sends a valid response; you receive an `HttpResponse` with `statusCode()==404`.

**Question 2.** Does connect timeout still apply when reusing a connection?  
**Answer:** Not in the sense of establishing a new connection; you need a request timeout to bound slow exchanges.

**Question 3.** Does `HttpConnectTimeoutException` extend `HttpTimeoutException`?  
**Answer:** Yes, and both belong to the `IOException` hierarchy.

**Question 4.** Does Java 11 `HttpClient` automatically follow redirects by default?  
**Answer:** No; the default policy is `NEVER`.

**Question 5.** What is the most important difference between `NORMAL` and `ALWAYS`?  
**Answer:** `NORMAL` does not follow HTTPS-to-HTTP redirects; `ALWAYS` can follow downgrades.

**Question 6.** After POST + 303, what method does the destination server receive in the example?  
**Answer:** `GET`.

**Question 7.** After POST + 307, what method does the destination server receive?  
**Answer:** `POST` if the body publisher is replayable.

**Question 8.** Does `sendAsync` complete exceptionally by default on HTTP 503?  
**Answer:** No, 503 is still a valid HTTP response; the future can complete successfully with status 503.

**Question 9.** What does `sendAsync(...).join()` throw on timeout?  
**Answer:** Typically `CompletionException`, whose cause is `HttpTimeoutException` or a subtype.

**Question 10.** Could `ConnectException` be a connect timeout?  
**Answer:** Connection refusal and connect timeout are distinct; when a new connection actually times out, `HttpConnectTimeoutException` is used per the API.

**Question 11.** Why is a POST timeout not a sufficient basis for safely retrying?  
**Answer:** The server may have already committed the operation even though the client did not receive the response; idempotency/reconciliation is required.

**Question 12.** Why does the lab avoid simulating TLS handshakes against public certificates?  
**Answer:** You need controlled TLS/cert fixtures; external Internet/CA/network factors make tests non-reproducible.

**Question 13.** Can Java 11 use `try (HttpClient c = ...)` because the client is `AutoCloseable`?  
**Answer:** No. Java 11's `HttpClient` does not implement `AutoCloseable`; lifecycle APIs were added later.

**Question 14.** On a 204 response, should you always parse the body as a JSON object?  
**Answer:** No; the body is empty per No Content semantics.

**Question 15.** What else does a good retry policy need besides HTTP status?  
**Answer:** HTTP method, idempotency, retry budget/deadline, `Retry-After`, backoff/jitter, and data safety.

## 14. Production Readiness Checklist for HTTP Clients

- [ ] Use only public Java 11+ `java.net.http` APIs, without relying on close/shutdown methods added in newer JDKs.
- [ ] Configure separate `connectTimeout` and `request.timeout` with positive `Duration` values.
- [ ] Enforce an overall deadline covering retries, backoff, and parsing.
- [ ] Distinguish HTTP error responses from `IOException`/timeouts.
- [ ] Handle 204, 4xx, 429, and 5xx according to the business contract.
- [ ] Distinguish `ConnectException`, `HttpConnectTimeoutException`, `HttpTimeoutException`, and TLS/DNS errors.
- [ ] Catch subclasses before superclasses; restore the interrupt flag after `InterruptedException`.
- [ ] Unwrap `CompletionException`/`ExecutionException` properly in async flows.
- [ ] Reuse `HttpClient`; bound concurrency and streaming resources.
- [ ] Define an explicit redirect policy; check downgrade, cross-origin, method changes, and replayability.
- [ ] Never retry non-idempotent POSTs without idempotency protection.
- [ ] Configure max attempts, exponential backoff, jitter, `Retry-After`, and circuit breakers where appropriate.
- [ ] Test 200, 204, 302, 303, 307, 404, 503, timeout, and connect refusal with local fixtures.
- [ ] Maintain a dedicated integration environment for DNS/TLS/proxy/blackhole scenarios.
- [ ] Emit metrics for latency, status, redirect counts, exception causes, and retry attempts.
- [ ] Ensure logs omit Authorization tokens, cookies, secrets, and sensitive bodies.
- [ ] Validate/allowlist endpoints and redirect targets to prevent SSRF.
- [ ] Keep API documentation aligned with Java 11 runtime and newer JDKs when upgrading.

## 15. Conclusion and Official References

**Summary principles:**

- **HTTP 4xx/5xx are still `HttpResponse`s**, not `IOException`s by default.
- **Connect timeout** applies only to establishing a new connection; **request timeout** bounds a single HTTP exchange, not the entire business workflow.
- **Default redirect policy is `NEVER`**; `NORMAL` blocks HTTPS→HTTP downgrades; `303` can switch POST to GET, while `307` preserves the method.
- **`send()`** throws `IOException`/`InterruptedException` directly; **`sendAsync()`** returns a future where transport errors surface as causes of `CompletionException`/`ExecutionException`.
- **Timeouts do not prove the server has not executed side effects**; bound retries and tie them to idempotency.
- Use a **local HTTP fixture** for deterministic status/redirect/timeout tests, and dedicated integration tests for DNS/TLS/blackholes.
- `HttpFailureModesDemo` compiles with `--release 11` and produces **14 lines of stdout** with no Internet access.

**Maintained and currently applicable documentation:**

1. [Oracle Java 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html).
2. [Oracle Java 11 — HttpClient.Builder / connectTimeout](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html).
3. [Oracle Java 11 — HttpClient.Redirect](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html).
4. [Oracle Java 11 — HttpRequest.Builder / timeout](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html).
5. [Oracle Java 11 — HttpResponse / previousResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html).
6. [Oracle Java 11 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpTimeoutException.html).
7. [Oracle Java 11 — HttpConnectTimeoutException](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html).
8. [Oracle Java 11 — BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html).
9. [OpenJDK JEP 321 — HTTP Client (Standard)](https://openjdk.org/jeps/321).
10. [Oracle Java 26 — Current HttpClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html).
11. [IETF RFC 9110 — HTTP Semantics, status codes, and redirects](https://www.rfc-editor.org/rfc/rfc9110).
12. [IETF RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111).

**Compatibility note:** In Java 11, `java.net.http` supports HTTP/1.1 and HTTP/2. When consulting newer JDK docs with different version/lifecycle APIs, check each method's `Since` tag instead of assuming it exists in Java 11.