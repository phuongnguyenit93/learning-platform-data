# Java 11 — HTTP/1.1, HTTP/2, and the Negotiated Version

**Topic:** Java 11 → HTTP Client. This lesson explains the exact difference between **the HTTP version the client wants to use** and **the actual version used for each response**, how Java 11's `java.net.http.HttpClient` selects HTTP/1.1 or HTTP/2, the role of TLS/ALPN, servers/proxies, and how to verify via `HttpResponse.version()`. Only knowledge that remains useful and supported for Java 11 is presented; it does not use old incubator APIs or assume Java 11 has HTTP/3.

**After this lesson, you will be able to:** choose an HTTP version at the client/request level, read the actual version after sending, understand when HTTP/2 can fall back to HTTP/1.1, run an offline demo with deterministic stdout, probe the version of a real HTTPS endpoint, distinguish negotiation errors from HTTP statuses/errors, and design compatibility in proxy, load balancer, and CI environments.

## 1. HTTP Version Is a Property of One Exchange, Not a Single Configuration Label

**HTTP/1.1** and **HTTP/2** are versions of the HTTP exchange protocol between a client and the HTTP endpoint to which the client connects. Both share familiar core concepts: URIs, methods like GET/POST, headers, status codes, bodies, and cache/cookie rules per contract. The major difference lies in **how messages are framed and transmitted on the connection**.

For example, the same GET command can receive `200 OK` whether transmitted over HTTP/1.1 or HTTP/2. `200` is the **business/HTTP-protocol status code of the response**, not an indicator of the transport version.

In Java 11, three levels of information must be kept separate:

1. **Client preference** — `HttpClient.version()`: the version the client wants to use by default.
2. **Request preference** — `HttpRequest.version()`: `Optional<HttpClient.Version>`, populated only if the request builder set a specific version. When empty, the request inherits the preference of the client sending it.
3. **Actual response version** — `HttpResponse.version()`: the version **actually used for that response**. This is the authoritative answer when you need to know whether a request ran over HTTP/1.1 or HTTP/2.

Important distinction:

~~~text
Client prefers HTTP_2
         |
Does Request override?
    |             |
   Yes            No
    |             |
Use request     Inherit client
preference      preference
    \             /
     \           /
      Server / TLS ALPN / proxy / connection capabilities
                        |
          Response.version() = actual version
~~~

This is an explanatory flow, **not a promise that every HTTP_2 request will succeed on HTTP/2**. The final outcome may be HTTP/1.1; connection/TLS errors may result in **no response at all**.

## 2. HTTP/1.1 vs. HTTP/2: Where Do They Differ?

| Aspect | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Message representation | Text-based at the traditional framing layer (start line, headers, body). | Binary framing with frames and streams. |
| Multiple requests on a connection | Persistent connections and reuse exist, but concurrency on a single connection is limited; pipelining is not a common solution in practice. | Multiplexes multiple concurrent streams on a single connection when both sides support it; the client may still use more than one connection depending on the situation. |
| Headers | Transmitted in HTTP/1.1 format. | Uses HPACK header compression in HTTP/2. |
| Response ordering | How HTTP/1.1 transmits on the same connection limits overlapping request processing. | Frames from multiple streams can interleave; each stream still keeps its own response semantics. |
| Status codes and methods | GET/POST/PUT..., 2xx/4xx/5xx. | Still GET/POST/PUT..., 2xx/4xx/5xx; **not** a different business API. |
| Over HTTPS | HTTP/1.1 can run over TLS. | Typically HTTP/2 over TLS uses ALPN to select `h2`. |
| Over HTTP without TLS | Ordinary HTTP/1.1. | Cleartext HTTP/2 (`h2c`) has its own mechanism/upgrade if client, server, and intermediaries support it; do not assume it is always used. |
| Performance | Good enough for many loads and infrastructures; depends on keep-alive, caching, connections, and latency. | Can be better with many requests to the same origin, though gains depend on server, proxy, packet loss, load, and application. |

Some misconceptions to avoid:

- **HTTP/1.1 does not mean one request = one TCP connection.** Connections can be reused.
- **HTTP/2 does not make every request faster:** framing and multiplexing do not eliminate application latency, server CPU cost, or TCP bottlenecks. HTTP/2 can still suffer head-of-line blocking at the **TCP layer** under packet loss.
- **HTTP/2 does not automatically compress bodies.** HPACK is for headers; `Content-Encoding: gzip`/br and payload compression are a separate matter, negotiated/configured independently.
- **HTTP/2 is not inherently secure if run in cleartext.** Use HTTPS and certificate verification for traffic needing protection; version and TLS are two distinct concepts.
- **HTTP/2 does not replace error/idempotency design.** Requests sent over HTTP/2 can still time out, receive 429/503, or be partially processed.

For modern Java applications, the usual choice is to **allow HTTP/2 negotiation if infrastructure supports it**, maintain HTTP/1.1 compatibility, and observe `response.version()` to make decisions. Only "pin a version" when there is a verified technical need, such as a proxy workaround or comparative testing.

## 3. What Standard HTTP Client API Does Java 11 Provide?

The `java.net.http` module became a standard API in **Java 11** (JEP 321). Key types:

- `HttpClient` — shared client with preferences, proxy, redirect, connect timeout, SSL, and executor configuration.
- `HttpClient.Builder` — configures the client before `build()`; once created, the client is configuration-immutable.
- `HttpClient.Version` — on **JDK 11, only `HTTP_1_1` and `HTTP_2` exist**. Do not write `HttpClient.Version.HTTP_3` in code targeting Java 11.
- `HttpRequest` and `HttpRequest.Builder` — URI, method, headers, timeout, body, and per-request version preference.
- `HttpResponse<T>` — status, headers, body, URI, associated request, actual protocol version, and previous response on redirects/authentication.
- `HttpResponse.BodyHandlers` — how to receive the body; `ofString(StandardCharsets.UTF_8)`, `ofByteArray()`, `ofFile(path)`, `discarding()`, etc.
- `client.send(request, handler)` — synchronous and declares checked `IOException`/`InterruptedException`.
- `client.sendAsync(request, handler)` — asynchronous, returning `CompletableFuture<HttpResponse<T>>`.

Java 11 imports:

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
~~~

This is an **import snippet** for a Java 11 program, not a complete standalone program. Do not use Java 9/10 incubator HTTP packages for Java 11 lessons; nor do you need an external library just to inspect `response.version()`.

### 3.1. Default Value Is a Preference for HTTP/2

~~~java
HttpClient client = HttpClient.newHttpClient();
System.out.println(client.version());
~~~

This is an illustrative snippet that must be placed inside a method. On JDK 11, stdout of printing the version is:

~~~text
HTTP_2
~~~

**However, this is only the preferred version.** Even when the default client prefers `HTTP_2`, a request to a server that only supports HTTP/1.1 can still receive `response.version() == HTTP_1_1`. Saying "Java 11 sends every request over HTTP/2 by default" is inaccurate.

### 3.2. Setting Preference at the Client Level

~~~java
HttpClient preferHttp2 = HttpClient.newBuilder()
    .version(HttpClient.Version.HTTP_2)
    .build();

HttpClient preferHttp11 = HttpClient.newBuilder()
    .version(HttpClient.Version.HTTP_1_1)
    .build();
~~~

This is an **illustrative snippet**; HTTP/2 is the default, so calling `version(HTTP_2)` is useful mainly to convey explicit intent. Calling `version(...)` requests a specific version **where possible**; it does not turn the client into a unilateral protocol negotiator independent of the server/proxy.

### 3.3. Setting a Separate Preference for One Request

~~~java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/"))
    .version(HttpClient.Version.HTTP_1_1)
    .GET()
    .build();
~~~

This is an **illustrative snippet**, importing `java.net.URI`. If the client prefers HTTP/2 while the request sets `HTTP_1_1`, the request's preference is used for that send; the `HttpClient`'s configuration does not change. Setting a version **does not send the request** and **does not verify that the server supports that version**.

### 3.4. Distinguishing Three Inspection Calls

| Call | Return Type | What It Actually Tells You |
| --- | --- | --- |
| `client.version()` | `HttpClient.Version` | Default preference of the **client**, not a connection result. |
| `request.version()` | `Optional<HttpClient.Version>` | Preference set **directly on the request**, possibly empty to inherit from the client. |
| `response.version()` | `HttpClient.Version` | HTTP version **actually used for the received response**. |

For system auditing, prefer logging both **preference and actual**; do not use `client.version()` alone as proof that traffic is running over HTTP/2.

## 4. HTTPS and ALPN: How Is the HTTP Version Chosen?

With **HTTPS** (HTTP over TLS), client and server typically use the **ALPN — Application-Layer Protocol Negotiation** extension during the TLS handshake. The client presents a list of application protocols it supports/accepts; the server chooses an appropriate protocol, commonly:

- `h2` — HTTP/2 over TLS.
- `http/1.1` — HTTP/1.1 over TLS.

General model:

~~~text
Client sends HTTPS request, preferring HTTP/2
    |
    v
TCP connection + TLS handshake
    |
    v
Client/server ALPN agrees on application protocol
    |
    +-- selects h2 --------> HTTP/2 frames, response.version() == HTTP_2
    |
    +-- selects http/1.1 --> HTTP/1.1, response.version() == HTTP_1_1
    |
    +-- cannot establish valid TLS/HTTP --> exception, no response
~~~

This is a **simplified** model: proxies, TLS termination, connection reuse, and `HttpClient` policies can affect each step. When an eligible connection is reused, not every request performs a new TLS handshake. ALPN is negotiated on the **TLS connection**, not via an HTTP header set by the application.

**Do not manually add headers like `ALPN: h2` or `HTTP-Version: 2`** expecting the server to switch to HTTP/2. HTTP/2 uses binary framing, ALPN tokens live at the TLS layer, and the JDK HTTP Client manages protocol details. HTTP/2 pseudo-headers such as `:method` and `:path` are not configured as ordinary application headers.

### 4.1. HTTP/2 Does Not Require Manual Control of SSLParameters

Java 11's `HttpClient` automatically handles the parts needed for HTTPS connections and version negotiation. When there is no special need, let the implementation manage ALPN, SNI, trust stores, and `SSLParameters` under a secure configuration. Manually modifying the application protocols list or disabling certificate checks just to "enable HTTP/2" can break negotiation or compromise security.

**TLS protocol version differs from HTTP protocol version.** For example, "TLSv1.3" is a TLS version, whereas "HTTP_2" is an HTTP version. `response.sslSession()` provides TLS information when the response came over HTTPS, but `sslSession().getProtocol()` tells you **TLS**, while `response.version()` tells you **HTTP**. They do not substitute for each other.

### 4.2. HTTP/2 Over Cleartext (h2c) Is a Different Matter

With `http://` URIs, **there is no TLS/ALPN**. Cleartext HTTP/2 has an upgrade/`h2c` mechanism when the endpoint and intermediaries support it; Java 11's API may attempt an upgrade if HTTP/2 is preferred. If the server does not upgrade, the response can proceed over HTTP/1.1. Therefore, do not treat calling `version(HTTP_2)` against an `http://` address as proof that the request is guaranteed to use HTTP/2.

In production, **HTTPS** is normally used for network communication needing protection. The local `http://127.0.0.1` demo below is only for verifying Java behavior without Internet access or certificates, not a recommendation to transmit sensitive data in cleartext HTTP.

## 5. Why Request HTTP/2 and Still Receive HTTP/1.1?

That can be **valid fallback behavior**, not necessarily an error:

1. **The server only supports HTTP/1.1**, or the TLS endpoint does not advertise/select `h2`.
2. **A reverse proxy, API gateway, CDN, service mesh, or load balancer** between client and backend has its own version policy. The client→proxy connection may differ from proxy→backend; the client only directly observes the version on its own side's connection.
3. **An HTTP proxy** or JDK/implementation limitation restricts using HTTP/2 in the requested mode. Java 11 documentation notes that proxies can cause HTTP/1.1 to be selected instead.
4. **A request override** sets `HTTP_1_1` even though the client defaults to `HTTP_2`.
5. **A different endpoint after a redirect** may support a different version; the final response has its own version.
6. **An `http://` URI** has no ALPN; using h2c depends on server and path upgrade support.
7. **Inconsistent TLS/certificate/ALPN configuration:** some situations fall back, while others fail the connection completely. Do not lump every TLS error under "downgraded."

Some cases produce **no `HttpResponse`**: DNS failure, TCP connect failure, TLS/certificate handshake failure, request timeout, or interruption. In those cases, you must not print a guessed "actual HTTP version."

**Rule:** You can only conclude `HTTP_2` or `HTTP_1_1` for a completed request by reading `response.version()` (or the version from `HttpResponse.ResponseInfo` inside a body handler). Preference is a selection input; actual is the outcome.

## 6. Standalone Java 11 Program with Deterministic Stdout

The following example creates an HTTP server supporting only HTTP/1.1 at `127.0.0.1` on an ephemeral port. A client **preferring HTTP/2** is used to send:

- Request 1 **overrides HTTP/1.1**: the response certainly reflects the local server's HTTP/1.1.
- Request 2 **sets no per-request version**: the request inherits the HTTP/2 preference; the server does not support HTTP/2, so the actual version is still HTTP/1.1 via valid fallback.

It does not depend on external websites, public DNS, or HTTPS certificates. It uses `com.sun.net.httpserver.HttpServer` from the **`jdk.httpserver`** module to create the demo/test server; this is the JDK's small HTTP server, not a production framework.

**File:** `HttpVersionDemo.java`

~~~java
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class HttpVersionDemo {
    private HttpVersionDemo() {
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress(InetAddress.getByName("127.0.0.1"), 0), 0);
        server.createContext("/hello", exchange -> {
            byte[] data = "hello".getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
            exchange.sendResponseHeaders(200, data.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(data);
            }
        });

        server.start();
        try {
            URI uri = URI.create(
                "http://127.0.0.1:" + server.getAddress().getPort() + "/hello");

            HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

            HttpRequest pinned = HttpRequest.newBuilder(uri)
                .version(HttpClient.Version.HTTP_1_1)
                .timeout(Duration.ofSeconds(5))
                .GET().build();

            HttpResponse<String> first = client.send(pinned,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

            System.out.println("client.preferred=" + client.version());
            System.out.println("request.override=" +
                pinned.version().orElseThrow());
            System.out.println("response.actual=" + first.version());
            System.out.println("status=" + first.statusCode());
            System.out.println("body=" + first.body());

            HttpRequest inherited = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5)).GET().build();
            System.out.println("inherited.version.set=" +
                inherited.version().isPresent());

            HttpResponse<String> second = client.send(inherited,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            System.out.println("inherited.actual=" + second.version());
        } finally {
            server.stop(0);
        }
    }
}
~~~

**Compile and run with Java 11** (or a newer JDK with `--release 11`), on a machine that permits loopback ports:

~~~bash
javac --release 11 --add-modules jdk.httpserver HttpVersionDemo.java
java --add-modules jdk.httpserver HttpVersionDemo
~~~

**Exact expected stdout** when the loopback server operates normally:

~~~text
client.preferred=HTTP_2
request.override=HTTP_1_1
response.actual=HTTP_1_1
status=200
body=hello
inherited.version.set=false
inherited.actual=HTTP_1_1
~~~

Note that this code requires an environment permitted to bind/connect to loopback, and the local HTTP server supports only HTTP/1.1; there is no Internet connection. If the environment forbids local sockets, the program may fail with an I/O error before printing full stdout.

### 6.1. Reading the Output Carefully

- `client.version()` is `HTTP_2` because the builder requested that preference. It **does not change** after sending to an HTTP/1.1 server.
- `pinned.version().orElseThrow()` is `HTTP_1_1` because a request override is present. This is still the **requested version**, not yet actual.
- `first.version()` is `HTTP_1_1` because the local endpoint returned an HTTP/1.1 response.
- `status=200` is the response status; it is independent of version.
- `inherited.version().isPresent()==false`: the second request **declared no override**, which does not mean it requested HTTP/1.1. It inherits the `HTTP_2` preference from the client.
- `second.version()` is also `HTTP_1_1` because the local server does not support HTTP/2; Java can use HTTP/1.1 when negotiation/upgrade does not succeed.
- `server.stop(0)` stops the test server. Do not hard-code port 8080 to avoid collisions; the JDK assigns an available port from 0.

**Key point:** In the same program, `client.version()==HTTP_2`, yet both actual responses have `HTTP_1_1`. That is not an API contradiction; it is the essence of **preference vs. actual**.

## 7. Probing a Real HTTPS Endpoint: Results Depend on the Environment

When you need to verify HTTP/2 over TLS/ALPN, write a program that inspects a real response. **Do not assign a fixed version stdout** to public-network examples: the same URL can be served via different CDNs, proxies, or policies at different times or on different networks.

**File:** `HttpsVersionProbe.java`

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HttpsVersionProbe {
    private HttpsVersionProbe() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println(
                "Usage: java HttpsVersionProbe https://host/path");
            return;
        }

        URI uri = URI.create(args[0]);
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("HTTPS is required");
        }

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding());

        System.out.println("client.preferred=" + client.version());
        System.out.println("request.override.present=" +
            request.version().isPresent());
        System.out.println("response.actual=" + response.version());
        System.out.println("status=" + response.statusCode());
        System.out.println("final.uri=" + response.uri());
    }
}
~~~

Commands:

~~~bash
javac --release 11 HttpsVersionProbe.java
java HttpsVersionProbe https://example.com/
~~~

**Predictable first lines:**

~~~text
client.preferred=HTTP_2
request.override.present=false
~~~

**Remaining lines have no fixed stdout:** `response.actual` may be `HTTP_2` or `HTTP_1_1`; `status` depends on the endpoint; `final.uri` is the final URI received (in this example auto-following redirects is disabled, so it is typically the sent URI itself). The command can throw `IOException`/`InterruptedException` if DNS, network, proxy, TLS, or the server fails to respond. The example uses `BodyHandlers.discarding()` to avoid holding the body in memory; the client must still receive/classify the response.

**Avoiding SSRF when turning this into a service:** A command-line probe program where an operator enters a URL is a demo. If deployed as an API accepting URLs from external users, you must enforce a host/scheme allowlist, block access to internal IPs/metadata endpoints, and control DNS rebinding/redirects and proxy policies. Do not turn the demo into an arbitrary open HTTP-fetch service.

## 8. Setting the Right Version for Each Requirement

Depending on the system, you have three choices:

### 8.1. Prefer HTTP/2 by Default

~~~java
HttpClient client = HttpClient.newBuilder()
    .version(HttpClient.Version.HTTP_2)
    .build();
~~~

Good when endpoints and gateways support H2 but HTTP/1.1 fallback is needed for compatibility. **Measure actual**, do not infer from preference. One `HttpClient` can be reused across many requests; do not create a new client for each call without a clear connection/configuration management reason.

### 8.2. Prefer HTTP/1.1 When Compatibility with Special Systems Is Required

~~~java
HttpClient client = HttpClient.newBuilder()
    .version(HttpClient.Version.HTTP_1_1)
    .build();
~~~

For example, when needing a workaround for a buggy HTTP/2 gateway, compatibility testing, or an upstream environment certified only for HTTP/1.1. Document the reason in configuration docs and monitor when infrastructure is fixed; avoid hard-coding H1.1 everywhere across the system merely because H2 has not yet been measured.

### 8.3. Override Only One Request

~~~java
HttpRequest legacyEndpoint = HttpRequest.newBuilder(
        URI.create("https://service.example/resource"))
    .version(HttpClient.Version.HTTP_1_1)
    .GET()
    .build();
~~~

This is an **illustrative snippet**; the example address is not a verified endpoint; requires importing `java.net.URI`. This approach keeps the global H2 preference while requesting HTTP/1.1 specifically for an endpoint known to have issues. A new request that does not call `version()` inherits the client's configuration, not another request's override.

**Do not confuse "preferred version" with "mandatory version."** If the application contract truly **accepts only HTTP/2**, you must check `response.version()==HTTP_2` and decide how to handle a mismatch (per service requirements); calling `request.version(HTTP_2)` alone is not enough.

## 9. HTTP Status, TLS, and Response Version Are Three Independent Axes

Suppose:

~~~java
HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

int status = response.statusCode();
HttpClient.Version actual = response.version();
~~~

This is an illustrative snippet where `client`/`request` variables and imports are already declared; `send` can throw `IOException`/`InterruptedException`.

A response might be:

| Actual Version | HTTP Status | How to Interpret |
| --- | --- | --- |
| HTTP_2 | 200 | Successful HTTP-layer response over H2. |
| HTTP_2 | 404 | Server returned "not found" **over H2**; not a negotiation error. |
| HTTP_1_1 | 200 | Success over H1.1; may be due to H1.1 preference or fallback. |
| HTTP_1_1 | 503 | Server/proxy unavailable, yet the response arrived over H1.1. |
| No response | No status | DNS, connection, TLS, timeout, or another error prevented the client from receiving a response to inspect its version. |

Do not write:

~~~java
if (response.statusCode() == 200) {
    // "Used HTTP/2" — false inference.
}
~~~

**Proper check:** `response.version()` determines the actual version; `response.statusCode()` determines the status returned by the server. With HTTPS, `sslSession()` provides the TLS session if available, yet TLSv1.2/TLSv1.3 also does not prove H2 or H1.1.

### 9.1. If You Must Reject Fallback When Business Rules Require H2

~~~java
if (response.version() != HttpClient.Version.HTTP_2) {
    throw new IllegalStateException(
        "Server did not negotiate HTTP/2");
}
~~~

This is an **illustrative snippet** inside a method that already has `response`. You must recognize that **the request has already been sent and may have already been processed** before code checks the version. For POST/PUT or transactions with side effects, **do not immediately resend over H2** without a valid idempotency key/retry rule. If "H2 required" is a security/architectural requirement, verify capability during health-checks/handshakes and gateway configuration, rather than discovering it only after a data-mutating operation.

## 10. Redirects and Multiple Hops Can Cause Versions to Differ

Java 11's `HttpClient` can be configured to follow redirects:

~~~java
HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NORMAL)
    .version(HttpClient.Version.HTTP_2)
    .build();
~~~

This is an illustrative snippet. When redirects are actually followed, the target URL, server, certificate, proxy, and actual version may differ. `HttpResponse.version()` on the final response indicates **the version of the final response**, and does not assert that all preceding hops used the same version.

To inspect intermediate responses when provided by the API:

~~~java
HttpResponse<?> current = response;
while (current != null) {
    System.out.println(
        current.statusCode() + " " + current.version() + " " + current.uri());
    current = current.previousResponse().orElse(null);
}
~~~

This is an **illustrative snippet**, assuming `response` already exists. `previousResponse()` can hold intermediate responses due to redirects or authentication. The printed output depends on the actual response chain; there is no fixed stdout. Setting `Redirect.NEVER` in the probe program above intentionally avoids this issue when you want to measure the exact endpoint passed in.

**Safety:** When following redirects from untrusted URLs, restrict destinations and scheme/host transitions per policy; do not forward sensitive tokens without strict control. If a request is not idempotent, understand the API's specific redirect behavior and policy rather than assuming auto-following is safe.

## 11. Timeouts, Connection Errors, and Asynchronous Calls

Version negotiation happens along the same network/TLS path; errors during that process can prevent any response from being produced at all. Therefore, distinguish:

- **`connectTimeout` on the client:** time limit for establishing a new connection.
- **`timeout` on the request:** limit on request wait time per Java's contract.
- **`HttpConnectTimeoutException`:** connection timeout; a subclass of `HttpTimeoutException`.
- **`HttpTimeoutException`:** broader HTTP request timeout.
- **`SSLHandshakeException`/`SSLException`:** TLS/certificate/handshake errors; never a license to disable certificate verification to "try H2."
- **`IOException`:** other I/O errors; **`InterruptedException`** from `send` must preserve the interrupted flag if caught to handle.

Classification pattern:

~~~java
try {
    HttpResponse<Void> response = client.send(
        request, HttpResponse.BodyHandlers.discarding());
    System.out.println("actual=" + response.version());
} catch (java.net.http.HttpConnectTimeoutException e) {
    report("CONNECT_TIMEOUT", e);
} catch (java.net.http.HttpTimeoutException e) {
    report("REQUEST_TIMEOUT", e);
} catch (java.io.IOException e) {
    report("IO_OR_TLS_ERROR", e);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    report("INTERRUPTED", e);
}
~~~

This is an **illustrative snippet**; `client`/`request` and the `report` helper belong to the application. The catch order places specific subclasses before superclasses. If an error occurs before a response is received, **there is no `response.version()` to log**; record a state such as "no_response" instead of arbitrarily filling in `HTTP_1_1`.

For async:

~~~java
client.sendAsync(request, HttpResponse.BodyHandlers.discarding())
    .thenAccept(r -> System.out.println("actual=" + r.version()))
    .exceptionally(error -> {
        System.err.println("Request failed: " + error.getClass().getName());
        return null;
    });
~~~

This is an **illustrative snippet** where `client` and `request` already exist; the application must retain/coordinate the `CompletableFuture` so the task completes properly within its lifecycle. Async does not guarantee HTTP/2; it is an execution mechanism, while the response still carries `version()`. With many requests, H2 multiplexing can help, yet connection/stream counts, backend load, backpressure, and timeouts still need management.

## 12. Proxies, Gateways, and Observability

A common architecture:

~~~text
Java HttpClient ── HTTPS/HTTP2 ──> CDN / API Gateway
                                       |
                                       | HTTP/1.1 or HTTP/2
                                       v
                                  Backend Service
~~~

This example illustrates **two independent connections/protocol layers**. If `response.version()==HTTP_2`, you know the protocol between the client and the HTTP peer the client directly talks to over that connection; it **does not prove** the gateway used HTTP/2 to the backend. Likewise, backend logs showing H1.1 do not contradict client→gateway using H2.

Observability is needed at each layer:

| Measurement Point | Source | Question Answered |
| --- | --- | --- |
| Java client | `client.version()` and `request.version()` | Which version did the application **want** to use? |
| Java client | `response.version()` | Which **HTTP version** did the response arrive on? |
| Java client | `statusCode()`, latency, timeouts, exceptions | Did the request succeed, get rejected, or fail where? |
| Edge/API Gateway | Access/TLS/ALPN logs, upstream protocol | Which protocol do the gateway's frontend and backend use? |
| Backend | Access logs, trusted proxy headers, tracing | Under which protocol did the backend receive the request? |

When logging, use clear field names such as `http.client.preferred_version`, `http.response.actual_version`, `http.status_code`, and `error.type`; do not treat these as mandatory field names of a specific telemetry schema. Log version and error separately, and avoid unbounded cardinality from raw URLs/queries/tokens. When tracing requests through multiple proxies, use correlation IDs and trusted telemetry sources; do not populate the backend version using the value observed at the client.

**If a proxy downgrades:** do not assume it is a security bug by default; it may be normal configuration/protocol behavior for each hop. Report an error only when a technical contract/expectation requires a specific hop to use HTTP/2 and telemetry from that exact hop confirms it is not.

## 13. Diagnosing When HTTP/2 Is Not Used

A useful procedure, in order:

1. **Check which client actually sent the request.** Is `HttpClient` reused or newly instantiated? What is `client.version()`?
2. **Check for overrides:** is `request.version().isPresent()` `true`? If so, what version did it request? An override may explain the entire issue.
3. **Read the actual version:** from a real response, print `response.version()`, `statusCode()`, and `uri()`. If the request fails before a response, classify the exception.
4. **Separate HTTPS from HTTP:** for `https://` URIs inspect TLS/ALPN; for `http://` inspect h2c/upgrade capability. Do not assume ALPN for cleartext.
5. **Check the origin/gateway:** does the server/CDN advertise `h2`? Does TLS termination differ by domain, port, or route?
6. **Check the Java process's proxy:** dev, CI, container, and production environments may use different proxies. The same URL can yield different results.
7. **Check redirects:** if auto-following, log each hop or disable following to probe the initial endpoint; the final server may be a different origin.
8. **Compare using an independent HTTP client** only as supporting data: many tools can display the negotiated protocol. Results from another tool do not replace `response.version()` from the **Java process itself** because proxy/TLS stacks differ.
9. **Check JDK/runtime and security policies:** use a patched JDK 11, and do not assume every patch, JDK vendor, or proxy behaves identically.
10. **Verify performance/anomalies:** connection count, streams, retries, timeouts, 4xx/5xx, server latency, network loss; do not draw conclusions from a single version line alone.

If the application runs behind an ingress/mesh, clearly state **which hop is being inspected**. Saying "the system is using HTTP/2" without specifying the hop easily causes confusion.

## 14. Performance: HTTP/2 Benefits Do Not Appear Automatically

HTTP/2 can reduce overhead across many requests via multiplexing and header compression, especially for many concurrent requests to the same origin. However, completion time also depends on:

- DNS, TCP connect, TLS handshake, and connection reuse.
- Stream limits and server/proxy policies, congestion control, and network quality.
- Response size, **body** compression, caching, database time, and backend processing time.
- How many requests are actually sent concurrently. Synchronous `send()` calls in a sequential `for` loop do not become concurrent load merely by using H2.
- HTTP/2 stream flow control/backpressure, connection limits, memory, timeouts, and retries.
- TCP path behavior: packet loss can affect all streams sharing a connection, even though H2 solves HTTP/1.1's application-layer limitation.

When benchmarking, hold endpoint/payload/network constant and measure **p50/p95/p99 latency**, throughput, timeout rate, and client/server resources. Compare H1.1 and H2 on the same infrastructure and configuration, warm up properly, and test both many small requests and large responses. Do not declare one protocol always faster from just a few trials.

**Do not try to force HTTP/2 to fix a slow API** when the real bottleneck is SQL, a backend queue, CPU load, or oversized payloads. Choosing a version is one part of design, not a substitute for performance profiling.

## 15. Testing with JUnit and a Test Server

### 15.1. Unit Testing Preferences Without Network Calls

When a project already configures **JDK 11-compatible JUnit Jupiter 5.x**, you can unit-test the semantics of the builders immediately. Example file `HttpVersionPreferenceTest.java`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class HttpVersionPreferenceTest {
    @Test
    void java11DefaultClientPrefersHttp2() {
        HttpClient client = HttpClient.newHttpClient();
        assertEquals(HttpClient.Version.HTTP_2, client.version());
    }

    @Test
    void requestWithoutOverrideDefersToClient() {
        HttpRequest request = HttpRequest.newBuilder(
            URI.create("https://example.com/")).GET().build();
        assertFalse(request.version().isPresent());
    }

    @Test
    void perRequestOverrideIsVisible() {
        HttpRequest request = HttpRequest.newBuilder(
            URI.create("https://example.com/"))
            .version(HttpClient.Version.HTTP_1_1)
            .GET().build();
        assertEquals(HttpClient.Version.HTTP_1_1,
            request.version().orElseThrow());
    }
}
~~~

This is a **complete test class when the project already has the JUnit Jupiter dependency and Maven/Gradle test runner**, not a Java file runnable solely with the JDK. The three tests above **make no network calls**, so they should not check actual negotiated version: there is no response to inspect.

### 15.2. Integration Tests to Confirm Actual Version

Use an **HTTP/1.1 test server** like the `HttpVersionDemo` program, send a real request, and assert:

~~~java
assertEquals(HttpClient.Version.HTTP_1_1, response.version());
assertEquals(200, response.statusCode());
~~~

This is an **illustrative assertion snippet**, assuming `response` was received from a local server. Use `@BeforeEach`/`@AfterEach` or a fixture managing server/port lifecycle. Do not make integration tests depend on a public website and assert `HTTP_2` every time; external infrastructure, CDNs, proxies, and networks are outside a unit test's control.

To verify **real HTTP/2**, you need an HTTPS server/test fixture with TLS/ALPN and explicit H2 support configured, an appropriate test trust store/certificate, and an assertion for `response.version()==HTTP_2`. The small JDK `HttpServer` in this lesson **is not an HTTP/2 test server**; do not use it to "test successful h2 negotiation."

### 15.3. Important Test Cases

| Case | What to Verify |
| --- | --- |
| Default client | `client.version()==HTTP_2`; that is the preference. |
| Request without override | `request.version().isEmpty()`; inherits from client when sent. |
| Request overriding H1.1 | `request.version()==Optional.of(HTTP_1_1)`. |
| Local H1.1 server | `response.version()==HTTP_1_1`, regardless of whether client prefers H2. |
| HTTPS H2 fixture | `response.version()==HTTP_2` if the fixture genuinely supports H2/ALPN. |
| Fallback endpoint | Does not crash solely for not getting H2 if contract allows H1.1. |
| Redirect across origins | Actual version is tied to each hop's response. |
| Connect timeout / TLS error | No `response.version`, error classified; never fabricate an actual version. |
| POST with side effects | Do not auto-retry just because actual was H1.1 after a response was received. |

## 16. Programming Mistakes and Fixes

| Wrong Approach | Why Wrong | How to Fix |
| --- | --- | --- |
| `client.version()==HTTP_2` → log "HTTP/2 used" | That is the preference, not actual. | Log `response.version()` after receiving the response. |
| `request.version().isEmpty()` → conclude H1.1 | Empty only means no override was set. | Check `client.version()` and `response.version()`. |
| Setting `version(HTTP_2)` and assuming H2 is guaranteed | Server/proxy/ALPN can fall back. | Accept H1.1 or inspect actual if contract mandates H2. |
| Using status 200 as proof of HTTP/2 | Status and version are independent. | Read both `statusCode` and `version`. |
| Adding arbitrary "ALPN", "Upgrade" headers to force H2 | Wrong protocol layer / restricted headers exist. | Let `HttpClient` and the TLS stack negotiate properly. |
| Disabling certificate validation to "enable H2" | Opens MITM risk and hides real TLS errors. | Fix trust store/certificates/endpoint configuration securely. |
| Recording `actual=HTTP_1_1` when `send` throws an exception | There is no response to verify. | Record the error category and `actual=unknown/no_response`. |
| Assuming client→backend and proxy→backend share the same version | Hops can negotiate differently. | Measure at each hop with separate telemetry. |
| Thinking H2 automatically compresses the body | HPACK applies to headers, not payloads. | Handle `Content-Encoding` separately. |
| Retrying POST because the response used H1.1 | Request may have already completed its side effect. | Design idempotency/retry policies per business rules. |
| Using `HTTP_3` in JDK 11 code | Java 11's enum only has `HTTP_1_1` and `HTTP_2`. | Keep Java 11 target or upgrade JDK after evaluating requirements. |
| Creating new `HttpClient` instances repeatedly to "try H2" | Loses connection/configuration reuse benefits. | Reuse the client over an appropriate lifecycle, measuring from responses. |

## 17. Practice Exercises

**Exercise 1 — Predict:** A client has `version(HTTP_2)`, a request overrides `HTTP_1_1`, and the server supports only H1.1. Predict `client.version()`, `request.version()`, and `response.version()`. **Answer:** `HTTP_2`; `Optional.of(HTTP_1_1)`; `HTTP_1_1`.

**Exercise 2 — No override:** A request does not call `version(...)`, the client prefers H2, and the server is H1.1. Why is `request.version().isEmpty()` `true` while `response.version()==HTTP_1_1`? **Hint:** empty on the request means "inherit preference," while actual is decided by the connection/endpoint.

**Exercise 3 — Run offline:** Run `HttpVersionDemo.java` and check all seven lines of stdout. Change the client preference to `HTTP_1_1` and explain which line changes; observe that the responses remain H1.1.

**Exercise 4 — HTTPS probe:** Compile `HttpsVersionProbe.java` and run it against an authorized HTTPS endpoint. Record actual version, status, and redirect policy. Try another endpoint or another network; do not treat differences as a bug in your program if servers/proxies differ.

**Exercise 5 — Proxy:** Sketch client → CDN → reverse proxy → backend, with H2 on the first hop and H1.1 on the later hop. Identify which logs are sufficient to confirm which version each hop used. Explain why `HttpResponse.version()` does not prove the backend's version.

**Exercise 6 — Concurrent load:** Send N GET requests to the same test service with `sendAsync` and measure duration/timeouts on H1.1 and H2, keeping comparison conditions fair. Discuss why H2 is not necessarily faster in every case.

**Exercise 7 — Security check:** An internal API requires HTTPS and H2. Propose how to detect fallback in a health-check, how to report an error when the server only speaks H1.1, and why a data-writing request must not be retried merely because the response used H1.1.

**Exercise 8 — Negotiation error:** The program receives `SSLHandshakeException` before getting a response. Should it report "server only supports HTTP/1.1"? **No.** That is a TLS error; analyze certificates, protocols, proxy, and handshake before drawing conclusions about H2 support.

## 18. Operational Checklist

Before finalizing HTTP version configuration:

1. Have **client preference**, **request preference**, and **response actual** been distinguished in code and logs?
2. Are the URL, HTTPS/HTTP scheme, origin, and intermediary proxies accurately identified?
3. If H2 is required, does the endpoint actually support ALPN `h2` and has a test verified the actual response?
4. If falling back to H1.1, do business rules permit it? If not, where is it detected and handled so duplicate side effects are avoided?
5. Are connect timeout, request timeout, and TLS/I/O error handling configured with cause preservation and proper retry policies?
6. If following redirects, are the final response's version and necessary hops verified?
7. Is `HttpClient` appropriately reused, avoiding unnecessary connections and accounting for backpressure under high concurrency?
8. Have latency, throughput, and actual errors been measured rather than guessed from the protocol name?
9. Are there deterministic offline H1.1 tests and an appropriate H2 fixture when H2 must be enforced?
10. Have raw URLs/tokens/sensitive headers been kept out of telemetry?

## 19. Official Documentation and Key Takeaways

- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): default HTTP_2 preference, client usage.
- [Java SE 11 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `version(...)` requests a version where possible, fallback and proxy constraints.
- [Java SE 11 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): per-request preference override.
- [Java SE 11 — HttpRequest](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html): `version()` returns `Optional`, empty means inherit.
- [Java SE 11 — HttpResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): `version()` is the actual version, `statusCode()`, and `previousResponse()`.
- [Java SE 11 — HttpClient.Version](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Version.html): enum `HTTP_1_1` and `HTTP_2`.
- [JEP 321 — HTTP Client API](https://openjdk.org/jeps/321): standardized API in JDK 11.

**Most important takeaway:** `client.version()` reflects only the **preferred** HTTP version; `request.version()` only states whether an override exists; **`response.version()` is what reflects the HTTP version actually used**. Java 11 defaults to preferring HTTP/2 yet can still exchange over HTTP/1.1, especially when servers/proxies do not support H2. With HTTPS, understand TLS/ALPN and individual hops; rely on observation and testing rather than assuming a configuration equals a negotiated protocol.