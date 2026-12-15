# Lightweight HTTP Server in Java: Reading Method, URI, Headers, and Body

## Lesson Objectives

When writing a small HTTP server in Java, a request is more than just a "URL path" and a "data string". It consists of an **HTTP method**, a **request-target URI**, **headers that may repeat and have case-insensitive names**, and a **byte-stream request body**. Each part has different APIs, syntax, decoding rules, and security requirements. The Java Development Kit provides a minimal HTTP server, `com.sun.net.httpserver.HttpServer`, in the **`jdk.httpserver`** module, along with `HttpHandler` and `HttpExchange` for reading requests and sending responses.

This is a **JDK-specific module** documented in Oracle Java SE 26 & JDK 26, not part of the vendor-independent Java SE specification. It suits learning examples, integration tests, internal tools, or simple endpoints; it does not equate to having all the features of a web framework or production HTTP reverse proxy.

After this lesson, you will be able to:

1. Initialize a server via `HttpServer.create`, register `createContext`, attach handlers, and shut down the server cleanly according to its lifecycle.
2. Read the HTTP method via `exchange.getRequestMethod()`; distinguish `GET`, `POST`, `PUT`, `DELETE`, and return `405 Method Not Allowed` semantically when an endpoint does not support a method.
3. Read the URI via `exchange.getRequestURI()`; distinguish `getRawPath` from `getPath`, `getRawQuery` from `getQuery`, and avoid confusing raw percent-encoding with decoded characters.
4. Retrieve headers using `exchange.getRequestHeaders()` and `Headers.getFirst` or `get`, knowing header names are case-insensitive, a name may have multiple values, and request headers are immutable.
5. Read the request body via `exchange.getRequestBody()` as an `InputStream`, without assuming it is a `String`, JSON object, or pre-bounded.
6. Bound body size **before materializing**, validate content type, and decode UTF-8 using a `CharsetDecoder` configured with **REPORT** to reject malformed bytes.
7. Understand what `Content-Length`/`Transfer-Encoding`/chunked framing mean and why you cannot rely solely on `Content-Length` to enforce limits.
8. Send responses in the right order: response headers → `sendResponseHeaders` → write output stream → close exchange/streams.
9. Handle 200/400/404/405/413/415 in a tested way and close resources on errors.
10. Recognize security boundaries: URL decoding, path normalization, header trust, proxy-layer request smuggling, timeouts, concurrency, body uploads, logging, and not turning a demo API into a public web service.
11. Run a **standalone Java 17+ program** using the JDK HTTP server and `java.net.http.HttpClient` calling loopback `127.0.0.1`, confirming **31 automated checks** executed on OpenJDK 24.

**Special Note:** Only use knowledge that **remains applicable today**; deprecated/legacy libraries or APIs are not recommended. `jdk.httpserver` and `java.net.http` remain current. Examples compile with `javac --release 17` to run on JDK 17+ containing both modules; no Spring, servlet container, or external dependencies are required.

## 1. Request/Response Flow Overview

An illustrative HTTP request:

```http
POST /api/echo/%C4%91?name=Mai%20Anh&flag=a%2Bb HTTP/1.1
Host: 127.0.0.1
Content-Type: text/plain; charset=UTF-8
X-Trace: alpha
X-Trace: beta
Content-Length: 26

Xin chào
Java 🌏 & bạn
```

This is a **structural illustration**, not a real byte dump: port, request framing, `Content-Length` byte count, and additional headers depend on the client and encoding. **Do not use the `Content-Length` number in this diagram to set real headers manually.** In the full runnable example, `HttpClient` manages request framing.

The server needs to understand each part:

| Part | Meaning | `HttpExchange` API |
| --- | --- | --- |
| `POST` | Method indicating the HTTP operation | `getRequestMethod()` |
| `/api/echo/%C4%91?...` | Request URI with path/query | `getRequestURI()` |
| `Content-Type`, `X-Trace` | Metadata, possibly multi-valued | `getRequestHeaders()` |
| Data after headers | Request body as a byte stream | `getRequestBody()` |
| Response status | Request outcome (200/4xx/5xx) | `sendResponseHeaders(status,length)` |
| Response headers | Content-Type, cache, policy... | `getResponseHeaders()` |
| Response body | Bytes written to the client | `getResponseBody()` |

### 1.1. HTTP Method Is Not the URI

`POST /api/echo/item` and `GET /api/echo/item` share the same request path but have **different methods**. Routers/handlers usually need to examine both. Never decide a request is "read-only" based solely on path or headers; the method carries distinct HTTP semantics.

### 1.2. URI Is Not a Pre-Parsed Query Map

`getRequestURI()` returns `java.net.URI`. `URI.getRawQuery()` returns the raw query string; it does **not** turn it into a `Map<String,String>`, nor does it know which parameter is an array or how to handle duplicate keys. If query parameters are needed, your application parser must define decoding/form conventions, duplicate-key policy, and size limits.

### 1.3. Body May Not Exist, and May Not Be Text

For a typical `GET`, the body may be empty. A `POST` can carry JSON, form data, multipart, protobuf, or raw bytes depending on media type. `getRequestBody()` simply returns an `InputStream`; the method/URI/headers do not automatically decode it into a business object.

## 2. Current JDK Server: Module `jdk.httpserver`

Key classes:

```java
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.Headers;
```

`HttpServer` is a simple HTTP server in the JDK; the API was introduced in JDK 6 and remains present in JDK 26. `com.sun.net.httpserver` is officially exported by the JDK in module `jdk.httpserver`; **do not confuse** it with unsupported `sun.*` classes.

From a Java modules perspective:

```java
module my.demo {
    requires jdk.httpserver;
}
```

This is an **illustrative `module-info.java`** for a named module. If the same module also uses `java.net.http.HttpClient` for testing, add `requires java.net.http;`. For source running on the standard classpath, `javac --release 17 MiniHttpRequestDemo.java` and `java MiniHttpRequestDemo` were tested successfully on JDK 24.

### 2.1. Initializing the Server on Loopback Only

```java
InetSocketAddress address =
        new InetSocketAddress(InetAddress.getByName("127.0.0.1"), 0);
HttpServer server = HttpServer.create(address, 0);
server.createContext("/api/echo/", exchange -> {
    // Handle request in HttpExchange.
});
server.start();
```

This is a **snippet** requiring imports, shutdown management, and error handling. Port `0` asks the OS to assign a free port; read the actual port with `server.getAddress().getPort()` **after binding**.

**Why bind `127.0.0.1`?** The example does not need public inbound traffic, avoiding accidental exposure to other machines on the network. To expose a public API, you need HTTPS infrastructure, authentication, rate limits, network policies, and proper monitoring—not just changing the host to `0.0.0.0` and calling it secure.

### 2.2. Context Paths Use Prefix Matching

According to `HttpServer.createContext` Javadoc, the context path is the root URI path used to choose a handler. Matching is **prefix matching**, not a built-in REST router checking segment boundaries. For example, context `"/foo"` can also match `"/foobar"`.

Therefore, using `"/api/echo/"` avoids some unintended prefix matches, yet if an endpoint allows only one exact path, **the handler must still inspect the path/segments itself**. Do not rely on context prefixes as access-control boundaries.

### 2.3. Executor and Shutdown

`setExecutor` must be called **before** `start`. The integration example uses `Executors.newFixedThreadPool(4)` and calls `server.stop(0)` along with `workers.shutdownNow()` in `finally`. This pattern suffices for a short test, not as advice to "always use 4 threads" in production.

Choosing a thread pool must account for processing time, slow body uploads, timeouts, and backpressure. If a handler blocks too long reading a body, its thread stays occupied. The small JDK server does not automatically provide all resource-limiting policies required by a public application.

## 3. Reading the Method with `getRequestMethod()`

```java
String method = exchange.getRequestMethod();
if (!"POST".equals(method)) {
    exchange.getResponseHeaders().set("Allow", "POST");
    sendText(exchange, 405, "Method Not Allowed");
    return;
}
```

This is a **snippet** needing the application's `sendText` helper. For an endpoint accepting only `POST`, returning `405` and `Allow: POST` is far more meaningful than accepting any method or returning `200` without handling it.

### 3.1. `GET` and `POST` Do Not Determine Body Type

The method reflects the request's semantics. Content type identifies the **representation** sent by the client in the body. `POST` does not automatically mean JSON; `GET` does not automatically have a body, nor should the server assume from the method that the body has already been decoded.

### 3.2. Do Not Return 404 for Every Method Error

- `404 Not Found`: the server has no matching resource/route, e.g., `/unknown`.
- `405 Method Not Allowed`: the endpoint exists, but **the method is unsupported**; include `Allow` listing accepted methods.
- `415 Unsupported Media Type`: the body media type is unsupported by the endpoint.
- `400 Bad Request`: request data violates input rules, e.g., invalid UTF-8 on an endpoint requiring UTF-8.
- `413 Content Too Large`: body exceeds the endpoint's byte limit.
- `200 OK`: valid request processed successfully.

Do not return HTTP 200 with a JSON error object to mask all failures. Clients and monitoring need status codes that reflect the true outcome.

### 3.3. HEAD, OPTIONS, and Other Methods

The learning example restricts `/health` to `GET` and `/api/echo/` to `POST`; it does **not** automatically support HEAD/OPTIONS/CORS. If a product needs HEAD/OPTIONS, implement them explicitly per HTTP semantics, especially response bodies and Allow/CORS headers. Do not treat all non-POST requests as equivalent in security impact.

## 4. Reading the URI with `getRequestURI()`

```java
URI uri = exchange.getRequestURI();
String rawPath = uri.getRawPath();
String path = uri.getPath();
String rawQuery = uri.getRawQuery();
String decodedQuery = uri.getQuery();
```

This snippet is complete with respect to accessor APIs but is not a full HTTP server. `java.net.URI` is immutable. The `getRaw...` methods preserve percent-encoded representation; methods without `Raw` return the component decoded according to URI rules.

### 4.1. Raw vs. Decoded Example

Input:

```text
/api/echo/%C4%91?name=Mai%20Anh&flag=a%2Bb
```

Java values in the fixture:

| Method | Result |
| --- | --- |
| `uri.getRawPath()` | `/api/echo/%C4%91` |
| `uri.getPath()` | `/api/echo/đ` |
| `uri.getRawQuery()` | `name=Mai%20Anh&flag=a%2Bb` |
| `uri.getQuery()` | `name=Mai Anh&flag=a+b` |

**Important difference:** `getQuery()` decodes `%2B` into `+`, whereas Java `URI` **does not apply form-url-encoded rules converting `+` into space**. If the input is `x=a+b`, `getQuery()` will still contain `a+b`.

### 4.2. `URLDecoder` Has Its Own Scope

`java.net.URLDecoder` is designed for `application/x-www-form-urlencoded` data, where `+` denotes a space. It is **not** a general URI path parser. Never take `uri.getPath()` (already decoded) and call `URLDecoder.decode` on it again: **double decoding** can turn `%252F` into `/` on the second pass, breaking path boundaries.

If you need form query data, define clearly:
- Take the **raw query** from `uri.getRawQuery()`.
- Split names/values according to proper rules, then decode each component **exactly once** using a consistent charset.
- Handle duplicate keys, empty parameters, invalid percent escapes, `=` inside values, and maximum length.
- Preserve unknown parameters or reject per contract; never run a decoder a second time.

### 4.3. Do Not Map URI Paths Directly to File Paths

An API like `GET /files/...` must not simply concatenate `uri.getPath()` with a directory and call `Files.readAllBytes(...)`. Account for encoded slashes `%2F`, `..`, dot-segments, symbolic links, Unicode normalization, platform-specific separators, and path containment after normalization.

Specifically, `getPath()` is a decoded component; it does not enforce **authorization** or block path traversal. Route matching and filesystem access must have separate validation and canonical filesystem resolution.

### 4.4. Absolute URI, Host Header, and Proxies

`exchange.getRequestURI()` represents the request target received by the server, not a "verified public address" of the system. If an app builds redirects or absolute URLs, do not blindly trust `Host`/`Forwarded`/`X-Forwarded-*` from any client. Configure trusted reverse proxies and a clear canonical origin; otherwise, attackers can try to control domains in server-generated links/redirects.

### 4.5. Query Strings Are Not a Good Place for Secrets

Queries frequently appear in logs, browser history, analytics, and proxy traces. Never put tokens, passwords, or sensitive information in query parameters when better transport options exist. In the demo, the query contains only an example name and special characters to test decoding.

## 5. Reading Headers with `getRequestHeaders()`

`HttpExchange.getRequestHeaders()` returns an **immutable** `com.sun.net.httpserver.Headers`, representing `Map<String, List<String>>`. Header names are **case-insensitive**. A header name may appear multiple times, and `Headers` retains the list of values.

```java
Headers headers = exchange.getRequestHeaders();

String firstTrace = headers.getFirst("x-TrAcE");
List<String> traces = headers.get("X-TRACE");
String contentType = headers.getFirst("Content-Type");
String missing = headers.getFirst("X-Missing"); // null if absent
```

This is a snippet; requires imports `com.sun.net.httpserver.Headers` and `java.util.List`.

### 5.1. `getFirst` and `get` Are Not Equivalent

- `getFirst(name)` gets the **first value** in the list, or `null`.
- `get(name)` returns `List<String>` (or `null`) containing all value occurrences.
- `Headers.add` appends a value, `Headers.set` replaces the list with a single value; mutators only work on **mutable headers**, such as `exchange.getResponseHeaders()`.
- `exchange.getRequestHeaders()` is **immutable**; do not try to modify request headers to "fix them".

For example, a request has:

```http
X-Trace: alpha
x-trace: beta
```

Code calling `getFirst("X-TRACE")` receives `alpha`; `get("x-trace")` has **two values** in the fixture. Header names are case-insensitive, but you should not turn every multi-valued header into a comma-joined string—some headers follow different rules, and security-sensitive headers require strict handling.

### 5.2. Case-Insensitive Names, Header-Specific Value Semantics

`Content-Type`, `Accept`, `Authorization`, `Cookie`, and `Set-Cookie` have different structural rules. Do not treat all of them by "splitting on comma and taking the last item". For `Authorization`, you generally expect **a single scheme token** with its own policy. Never use `getFirst` to ignore suspicious duplicate headers in fields critical for routing, authorization, or request framing.

### 5.3. Missing Headers

`headers.getFirst("X-Missing")` returns `null`, **not an empty string**. Check for null rather than calling `.equals` on it. Example:

```java
String trace = headers.getFirst("X-Trace");
if (trace == null) {
    // Header was not sent.
}
```

This is a snippet. Do not force optional headers to be non-null unless your API contract requires them.

### 5.4. Request Headers Are Client-Provided Data

Some headers are hints/metadata sent by the client and are **not inherently trustworthy**. Never use `X-User-Id` or `X-Role=admin` as authentication proof. If deployed behind a trusted proxy, explicitly define which headers the proxy overwrites and which proxies are trusted; reject direct untrusted traffic spoofing forwarded headers.

### 5.5. Content-Length and Transfer-Encoding Must Be Handled at the HTTP Layer

The HTTP server framework/parser determines request body framing. `getRequestBody()` provides the byte stream after framing. Do not manually parse raw HTTP from TCP when using `HttpExchange`. Likewise, **do not rely solely on `Content-Length`** to enforce body size: clients may send chunked bodies, `Content-Length` may be absent, or proxies/servers may have differing policies.

Bound the **actual bytes read**, while also enforcing HTTP header size limits, timeouts, and front-proxy alignment at deployment level. Request smuggling/desynchronization when HTTP intermediaries parse framing differently must be addressed at the HTTP stack/proxy level, not merely by `if(contentLength<MAX)` in a handler.

## 6. Reading the Body: `getRequestBody()` Returns an InputStream

```java
InputStream input = exchange.getRequestBody();
```

Javadoc confirms calling `getRequestBody()` multiple times on the same exchange returns the **same stream object**. It does not "rewind and re-read from the beginning" on each call, nor does it provide an automatic JSON parser.

### 6.1. Why Is `readAllBytes()` Unsafe for Untrusted Input?

`InputStream.readAllBytes()` can allocate huge buffers if a client sends an unbounded body. A multi-GB `POST` can exhaust heap memory. For endpoints with a small known limit, read at most `MAX+1`:

```java
private static final int MAX_BODY_BYTES = 4096;

byte[] payload;
try (InputStream input = exchange.getRequestBody()) {
    payload = input.readNBytes(MAX_BODY_BYTES + 1);
}
if (payload.length > MAX_BODY_BYTES) {
    // Return HTTP 413 instead of processing further.
}
```

This is a snippet requiring imports `InputStream`, `HttpExchange`, and HTTP status sending code. `readNBytes` exists in Java 17. The `MAX+1` technique distinguishes a body **at the limit** from a body **exceeding the limit**, **without** reading an entire oversized body into memory.

**Important:** when rejecting an oversized body and closing the request stream before fully consuming it, the underlying connection might not be reused. Javadoc notes closing input early may drain/discard some data depending on the implementation; that is a resource cost to account for, not a reason to read multi-GB bodies into RAM.

### 6.2. Content-Length Does Not Dictate Actual Bytes Read

`Content-Length` is HTTP framing metadata when present, but **must not be used as the sole limiter**. For example, `Transfer-Encoding: chunked` or intermediary configurations may have no fixed length. In the handler, after the HTTP stack resolves framing, count bytes **from the InputStream**.

You may use `Content-Length` as an early-rejection hint for obviously oversized requests, but you must still bound streaming reads and set server/proxy max body sizes.

### 6.3. Byte Length Differs from Character Length

`"đ"` takes multiple UTF-8 bytes even though it is one Unicode character. An emoji like `🌏` takes 4 UTF-8 bytes. `String.length()` in Java counts UTF-16 code units, **not** HTTP body bytes. Upload quotas must therefore specify clear units: bytes, characters, JSON nodes, or total resources.

The fixture uses:

```java
TEXT.getBytes(StandardCharsets.UTF_8).length
```

to verify the **byte count** read matches the original Unicode text.

## 7. Content-Type and Choosing How to Decode the Body

Before interpreting a payload as text, read `Content-Type`:

```java
String contentType = exchange.getRequestHeaders()
        .getFirst("Content-Type");
```

The `POST /api/echo/` endpoint in the example accepts only:

- `text/plain` (this **endpoint's convention** is UTF-8).
- `text/plain; charset=UTF-8` (allowing simple case and whitespace variations).

Other media types or missing `Content-Type` receive `415`. This is an **example-defined API contract**; standard HTTP does not mandate that every `POST` have a `Content-Type` or body. The lesson narrows it intentionally for easy verification, not as a full media-type parser.

### 7.1. Why Avoid `new String(bytes, UTF_8)` When Invalid Bytes Must Be Rejected?

Some convenience decoders **replace invalid bytes with a replacement character** instead of failing. If an API requires valid UTF-8, use:

```java
String text;
try {
    text = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(payload))
            .toString();
} catch (CharacterCodingException e) {
    // HTTP 400 Invalid UTF-8
    return;
}
```

This snippet uses `java.nio.ByteBuffer` and `java.nio.charset`; `payload` is a size-bounded `byte[]`. `REPORT` prevents silently treating malformed byte sequences as valid input.

### 7.2. Content-Type Can Have More Parameters Than the Example

A real `Content-Type` can contain quoted parameters, whitespace, and additional attributes. The demo uses **narrow matching** to accept two straightforward forms rather than trying to write a general HTTP media-type parser via naive `split(";")`. In production, use a well-tested parser adhering to HTTP standards with a clear charset policy.

### 7.3. JSON, Form, Multipart, and Binary Need Different Parsers

- `application/json`: use a chosen JSON parser, guarding depth, token count, and input size. JDK `java.xml` is not a JSON parser.
- `application/x-www-form-urlencoded`: decode per form conventions; `+` can mean space. Do not use that method to decode URI paths.
- `multipart/form-data`: boundary parsing, file quotas, filename policies, file scanning, and storage isolation are separate topics; do not convert the raw body to a String and split arbitrarily.
- `application/octet-stream`: keep raw bytes, process as a binary stream, do not auto-decode as UTF-8.
- `Content-Encoding: gzip`: if decompression is supported, bound **decompressed bytes** and compression ratios to prevent zip bombs; the demo does not support request compression.

The focus of this lesson is **reading method, URI, headers, and body** properly before choosing a business parser.

## 8. HTTP Response: Status, Headers, and Output Stream

After reading/validating the request, the handler must send a response. Javadoc order:

1. `getResponseHeaders()` to set `Content-Type` and other headers.
2. `sendResponseHeaders(status, responseLength)`.
3. `getResponseBody()`, write bytes.
4. Close the response stream and exchange.

Complete response helper (snippet inside a class with imports):

```java
private static void respond(HttpExchange exchange, int status, String message)
        throws IOException {
    byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
    Headers out = exchange.getResponseHeaders();
    out.set("Content-Type", "text/plain; charset=UTF-8");
    out.set("X-Content-Type-Options", "nosniff");
    exchange.sendResponseHeaders(status, bytes.length);
    try (OutputStream body = exchange.getResponseBody()) {
        body.write(bytes);
    }
}
```

This helper uses a **non-empty** body in the fixture. If you need to return a no-body response—especially `204 No Content`, `304 Not Modified`, or `HEAD`—follow the `sendResponseHeaders` contract and HTTP semantics; **do not assume `responseLength=0` always means "no body"**. In `HttpExchange`, length `0` selects transfer-encoded/chunked responses capable of carrying a body, while a negative length means no response body. For fixed-length bodies, write the **exact** number of declared bytes; fewer or more bytes can abort the exchange.

### 8.1. Response Content-Type Must Match the Bytes

The example writes UTF-8 bytes and sets `text/plain; charset=UTF-8` consistently. Never receive a request with `Content-Type: application/json` and send plain text claiming to be JSON.

### 8.2. `getRequestHeaders()` and `getResponseHeaders()` Differ in Mutability

Request headers from `exchange.getRequestHeaders()` are **immutable**; response headers from `exchange.getResponseHeaders()` are **mutable**. To set `Allow` on `405` or `Content-Type`, modify response headers **before `sendResponseHeaders`**.

### 8.3. Closing Streams and Exchange

In Java SE 26, `HttpExchange` implements `AutoCloseable`, so you can write:

```java
@Override
public void handle(HttpExchange exchange) throws IOException {
    try (exchange) {
        // Read method/URI/headers/body and send response...
    }
}
```

This snippet belongs inside an `HttpHandler`. `close()` ends the exchange; Javadoc notes the request body should be consumed when connection reuse is desired. The demo also closes the request `InputStream` and response `OutputStream` explicitly via try-with-resources, then closes the exchange to prevent resource leaks on exceptions.

**An HTTP handler must either send a response or terminate the exchange**, never leaving streams open. Once response sending has started, you cannot simply change status 200 to 500 after bytes have been written; perform error handling and validation **before** calling `sendResponseHeaders` whenever possible.

## 9. Designing the Request-Reading Endpoint in the Example

The fixture uses two contexts:

| Context | Allowed Method | Purpose |
| --- | --- | --- |
| `/api/echo/` | `POST` | Read method, URI, request headers, body; return observed data as text |
| `/health` | `GET` | Health check and illustrate method/query |
| `/unknown` | Unregistered | JDK server returns 404 |

All traffic runs over `127.0.0.1` with an OS-assigned port. The server itself provides no public API. Tests verify status codes using real HTTP requests via `java.net.http.HttpClient`, rather than merely calling the handler as a Java method with mock data.

### 9.1. Contract of `POST /api/echo/`

- Method must be `POST`; otherwise return **405** and `Allow: POST`.
- `Content-Type` must be `text/plain` or `text/plain; charset=UTF-8` per demo policy; otherwise return **415**.
- Body max **4096 bytes**; read up to 4097 bytes to detect exceeding the limit, returning **413** if needed.
- UTF-8 must be valid; otherwise return **400**.
- Return text response containing method, raw/decoded path, raw/decoded query, first `X-Trace` header, count of values for that header, missing-header status, body byte count, and decoded text.
- Do not render user text input as HTML or SQL; response is `text/plain` with `nosniff` to keep context clear.

**Demonstration limitation:** the echo endpoint intentionally echoes received data to teach the API; never log or echo full headers or bodies of real requests in production, as they may contain credentials, personal data, or secrets.

### 9.2. Why Check Actual Byte Count

A client sending `Content-Length` does not require application code to inspect it just to read `getRequestBody`. The HTTP stack handles request framing. The limit must protect process heap **even when `Content-Length` is absent**. `4096` is just a fixture value; production must define limits based on use case, memory budget, and API contract.

### 9.3. Fail-Fast and Leak-Safe Rules

The handler checks method/media type before materializing the body, then bounds bytes, then decodes strictly. Every error branch calls the response helper and completes within the `try (exchange)` scope. Because method/media type errors may not consume the entire body, that connection might not be reused; this trade-off is documented in the Javadoc.

## 10. Standalone Java 17+ Program with Real Integration Tests

Create a file named **`MiniHttpRequestDemo.java`** and copy the exact code below. The program uses two modules built into the JDK:

- `jdk.httpserver` for `HttpServer`/`HttpExchange`.
- `java.net.http` for `HttpClient`/`HttpRequest`/`HttpResponse`.

No Maven, Spring Boot, servlets, database, or Internet access is required. The server binds local loopback only and shuts down after testing. Assertions print deterministic results without hardcoding random ports.

### 10.1. Full Source Code `MiniHttpRequestDemo.java`

```java
import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MiniHttpRequestDemo {
    private static final int MAX_BODY_BYTES = 4096;
    private static final String TEXT = "Xin chào\nJava 🌏 & bạn";

    private static void respond(HttpExchange exchange, int status, String message)
            throws IOException {
        byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
        Headers out = exchange.getResponseHeaders();
        out.set("Content-Type", "text/plain; charset=UTF-8");
        out.set("X-Content-Type-Options", "nosniff");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream body = exchange.getResponseBody()) {
            body.write(bytes);
        }
    }

    private static boolean acceptsUtf8Text(String contentType) {
        if (contentType == null) return false;
        String compact = contentType.toLowerCase(Locale.ROOT)
                .replace(" ", "").replace("\t", "");
        return compact.equals("text/plain")
                || compact.equals("text/plain;charset=utf-8");
    }

    private static final class EchoHandler implements HttpHandler {
        @Override
        public void handle(HttpExchange exchange) throws IOException {
            try (exchange) {
                String method = exchange.getRequestMethod();
                if (!method.equals("POST")) {
                    exchange.getResponseHeaders().set("Allow", "POST");
                    respond(exchange, 405, "Method Not Allowed");
                    return;
                }
                URI uri = exchange.getRequestURI();
                Headers headers = exchange.getRequestHeaders();
                String contentType = headers.getFirst("Content-Type");
                if (!acceptsUtf8Text(contentType)) {
                    respond(exchange, 415, "Use text/plain; charset=UTF-8");
                    return;
                }
                byte[] bytes;
                boolean sameBody;
                try (InputStream requestBody = exchange.getRequestBody()) {
                    sameBody = requestBody == exchange.getRequestBody();
                    bytes = requestBody.readNBytes(MAX_BODY_BYTES + 1);
                }
                if (bytes.length > MAX_BODY_BYTES) {
                    respond(exchange, 413, "Body too large");
                    return;
                }
                final String decodedBody;
                try {
                    decodedBody = StandardCharsets.UTF_8.newDecoder()
                            .onMalformedInput(CodingErrorAction.REPORT)
                            .onUnmappableCharacter(CodingErrorAction.REPORT)
                            .decode(ByteBuffer.wrap(bytes)).toString();
                } catch (CharacterCodingException invalid) {
                    respond(exchange, 400, "Invalid UTF-8");
                    return;
                }
                String trace = headers.getFirst("x-TrAcE");
                List<String> traces = headers.get("X-TRACE");
                String reply = String.join("\n",
                        "method=" + method,
                        "rawPath=" + uri.getRawPath(),
                        "path=" + uri.getPath(),
                        "rawQuery=" + uri.getRawQuery(),
                        "query=" + uri.getQuery(),
                        "traceFirst=" + trace,
                        "traceCount=" + (traces == null ? 0 : traces.size()),
                        "missingHeader=" + (headers.getFirst("X-Missing") == null),
                        "sameBodyStream=" + sameBody,
                        "bodyBytes=" + bytes.length,
                        "body=" + decodedBody);
                respond(exchange, 200, reply);
            }
        }
    }

    private static final class HealthHandler implements HttpHandler {
        @Override
        public void handle(HttpExchange exchange) throws IOException {
            try (exchange) {
                if (!exchange.getRequestMethod().equals("GET")) {
                    exchange.getResponseHeaders().set("Allow", "GET");
                    respond(exchange, 405, "Method Not Allowed");
                    return;
                }
                respond(exchange, 200, "health=" + exchange.getRequestMethod()
                        + "\nrawQuery=" + exchange.getRequestURI().getRawQuery());
            }
        }
    }

    private static HttpResponse<String> send(HttpClient client, HttpRequest request)
            throws Exception {
        return client.send(request, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));
    }

    private static void check(String name, boolean value) {
        if (!value) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) throws Exception {
        InetSocketAddress address =
                new InetSocketAddress(InetAddress.getByName("127.0.0.1"), 0);
        HttpServer server = HttpServer.create(address, 0);
        ExecutorService workers = Executors.newFixedThreadPool(4);
        try {
            server.createContext("/api/echo/", new EchoHandler());
            server.createContext("/health", new HealthHandler());
            server.setExecutor(workers);
            server.start();
            int port = server.getAddress().getPort();
            String base = "http://127.0.0.1:" + port;
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();

            check("ephemeralPortAssigned", port > 0);
            HttpRequest post = HttpRequest.newBuilder(
                    URI.create(base + "/api/echo/%C4%91?name=Mai%20Anh&flag=a%2Bb"))
                    .timeout(Duration.ofSeconds(6))
                    .header("Content-Type", "text/plain; charset=UTF-8")
                    .header("X-Trace", "alpha")
                    .header("x-trace", "beta")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            TEXT, StandardCharsets.UTF_8))
                    .build();
            HttpResponse<String> result = send(client, post);
            String response = result.body();
            check("postStatus200", result.statusCode() == 200);
            check("methodRead", response.contains("method=POST\n"));
            check("rawPathPreserved",
                    response.contains("rawPath=/api/echo/%C4%91\n"));
            check("decodedPath",
                    response.contains("path=/api/echo/đ\n"));
            check("rawQueryPreserved",
                    response.contains("rawQuery=name=Mai%20Anh&flag=a%2Bb\n"));
            check("decodedQuery",
                    response.contains("query=name=Mai Anh&flag=a+b\n"));
            check("headerCaseInsensitive",
                    response.contains("traceFirst=alpha\n"));
            check("duplicateHeaderValues",
                    response.contains("traceCount=2\n"));
            check("missingHeaderNull",
                    response.contains("missingHeader=true\n"));
            check("getRequestBodySameStream",
                    response.contains("sameBodyStream=true\n"));
            check("unicodeBodyRoundTrip",
                    response.contains("body=" + TEXT));
            check("bodyBytesUtf8NotChars",
                    response.contains("bodyBytes="
                            + TEXT.getBytes(StandardCharsets.UTF_8).length
                            + "\n"));
            check("responseUtf8ContentType",
                    result.headers().firstValue("Content-Type")
                            .orElse("").equalsIgnoreCase("text/plain; charset=UTF-8"));
            check("responseNoSniff",
                    result.headers().firstValue("X-Content-Type-Options")
                            .orElse("").equals("nosniff"));

            HttpResponse<String> health = send(client, HttpRequest
                    .newBuilder(URI.create(base + "/health?probe=true"))
                    .GET().build());
            check("healthStatus200", health.statusCode() == 200);
            check("healthGetMethod", health.body().contains("health=GET\n"));
            check("healthRawQuery",
                    health.body().contains("rawQuery=probe=true"));

            HttpResponse<String> wrongMethod = send(client, HttpRequest
                    .newBuilder(URI.create(base + "/api/echo/item"))
                    .GET().build());
            check("wrongMethod405", wrongMethod.statusCode() == 405);
            check("allowPost", wrongMethod.headers()
                    .firstValue("Allow").orElse("").equals("POST"));

            HttpResponse<String> healthPost = send(client, HttpRequest
                    .newBuilder(URI.create(base + "/health"))
                    .POST(HttpRequest.BodyPublishers.noBody()).build());
            check("healthPost405", healthPost.statusCode() == 405);
            check("healthAllowsGet", healthPost.headers()
                    .firstValue("Allow").orElse("").equals("GET"));

            HttpResponse<String> notFound = send(client, HttpRequest
                    .newBuilder(URI.create(base + "/unknown"))
                    .GET().build());
            check("unknownPath404", notFound.statusCode() == 404);

            HttpResponse<String> badType = send(client, HttpRequest.newBuilder(
                            URI.create(base + "/api/echo/item"))
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString("{}"))
                    .build());
            check("unsupportedMedia415", badType.statusCode() == 415);

            HttpResponse<String> noType = send(client, HttpRequest.newBuilder(
                            URI.create(base + "/api/echo/item"))
                    .POST(HttpRequest.BodyPublishers.ofString("ABC"))
                    .build());
            check("missingMedia415", noType.statusCode() == 415);

            byte[] invalidUtf8 = {(byte) 0xc3, (byte) 0x28};
            HttpResponse<String> invalid = send(client, HttpRequest.newBuilder(
                            URI.create(base + "/api/echo/item"))
                    .header("Content-Type", "text/plain")
                    .POST(HttpRequest.BodyPublishers.ofByteArray(invalidUtf8))
                    .build());
            check("invalidUtf8Rejected400", invalid.statusCode() == 400);

            String big = "x".repeat(MAX_BODY_BYTES + 1);
            HttpResponse<String> huge = send(client, HttpRequest.newBuilder(
                            URI.create(base + "/api/echo/item"))
                    .header("Content-Type", "text/plain; charset=UTF-8")
                    .POST(HttpRequest.BodyPublishers.ofString(big))
                    .build());
            check("oversizedBody413", huge.statusCode() == 413);

            String exact = "y".repeat(MAX_BODY_BYTES);
            HttpResponse<String> boundary = send(client, HttpRequest.newBuilder(
                            URI.create(base + "/api/echo/item"))
                    .header("Content-Type", "text/plain")
                    .POST(HttpRequest.BodyPublishers.ofString(exact))
                    .build());
            check("exactLimitAccepted", boundary.statusCode() == 200);
            check("exactLimitByteCount",
                    boundary.body().contains("bodyBytes=4096\n"));

            HttpResponse<String> empty = send(client, HttpRequest.newBuilder(
                            URI.create(base + "/api/echo/item"))
                    .header("Content-Type", "text/plain")
                    .POST(HttpRequest.BodyPublishers.noBody())
                    .build());
            check("emptyBodyAccepted", empty.statusCode() == 200);
            check("emptyBodyCountZero", empty.body().contains("bodyBytes=0\n"));
        } finally {
            server.stop(0);
            workers.shutdownNow();
        }
    }
}
```

### 10.2. Compiling and Running

In the directory containing `MiniHttpRequestDemo.java`:

```bash
javac --release 17 MiniHttpRequestDemo.java
java MiniHttpRequestDemo
```

No `--add-exports` is needed, and no `sun.*` classes are used. On a standard JDK 17+ with the `jdk.httpserver` module, the classpath example compiles and runs successfully. If the application uses named modules, declare `requires jdk.httpserver;` and `requires java.net.http;`. If a CI environment restricts loopback sockets, the integration test may be blocked by the sandbox, not by a Java syntax error.

### 10.3. Exact Stdout Executed on OpenJDK 24

```text
ephemeralPortAssigned=true
postStatus200=true
methodRead=true
rawPathPreserved=true
decodedPath=true
rawQueryPreserved=true
decodedQuery=true
headerCaseInsensitive=true
duplicateHeaderValues=true
missingHeaderNull=true
getRequestBodySameStream=true
unicodeBodyRoundTrip=true
bodyBytesUtf8NotChars=true
responseUtf8ContentType=true
responseNoSniff=true
healthStatus200=true
healthGetMethod=true
healthRawQuery=true
wrongMethod405=true
allowPost=true
healthPost405=true
healthAllowsGet=true
unknownPath404=true
unsupportedMedia415=true
missingMedia415=true
invalidUtf8Rejected400=true
oversizedBody413=true
exactLimitAccepted=true
exactLimitByteCount=true
emptyBodyAccepted=true
emptyBodyCountZero=true
```

**31/31 assertions PASS.** Each line prints only when the condition holds; `check` throws `AssertionError` if any test fails. The program was compiled with `javac --release 17` and actually executed on **OpenJDK 24** over a loopback socket, not simulated stdout or guessed figures. The OS-assigned port is random, so the port number is intentionally omitted for stable stdout.

### 10.4. Explanation of Test Groups

| Assertion | Verification |
| --- | --- |
| `ephemeralPortAssigned` | Real server bound to a port greater than 0 |
| `postStatus200` | Valid POST handled successfully |
| `methodRead` | Handler received `POST` |
| `rawPathPreserved` | URI raw path still contains `%C4%91` |
| `decodedPath` | `getPath` returns Unicode character `đ` |
| `rawQueryPreserved` | Raw query retains `%20` and `%2B` |
| `decodedQuery` | URI query decodes to `Mai Anh` and `a+b` |
| `headerCaseInsensitive` | `getFirst` finds `X-Trace` even with mixed-case key |
| `duplicateHeaderValues` | `Headers.get` has two values for `X-Trace` |
| `missingHeaderNull` | Absent header returns null |
| `getRequestBodySameStream` | Two calls to `getRequestBody` return the exact same stream object |
| `unicodeBodyRoundTrip` | Vietnamese/emoji body read and returned verbatim |
| `bodyBytesUtf8NotChars` | Counts **UTF-8 bytes**, not `String.length` |
| `responseUtf8ContentType` | UTF-8 response body has consistent `Content-Type` |
| `responseNoSniff` | Response sets `X-Content-Type-Options` |
| `healthStatus200`, `healthGetMethod` | `GET /health` works |
| `healthRawQuery` | Health handler reads raw query |
| `wrongMethod405`, `allowPost` | GET to POST endpoint rejected with `Allow: POST` |
| `healthPost405`, `healthAllowsGet` | POST to health rejected with `Allow: GET` |
| `unknownPath404` | Non-existent context receives HTTP 404 |
| `unsupportedMedia415` | `application/json` rejected by `text/plain` endpoint |
| `missingMedia415` | Endpoint requires `Content-Type`; missing returns 415 |
| `invalidUtf8Rejected400` | `CharsetDecoder` `REPORT` rejects invalid UTF-8 bytes |
| `oversizedBody413` | 4097-byte body exceeds 4096 limit |
| `exactLimitAccepted`, `exactLimitByteCount` | Exact 4096-byte body is accepted |
| `emptyBodyAccepted`, `emptyBodyCountZero` | `POST text/plain` with empty body processes validly |

**Do not overgeneralize:** The 31 tests prove behavior in the tested Java/HTTP client/server environment. They do not test TLS, authentication, proxy traversal, max concurrent connections, header count limits, multipart parsers, JSON validation, or public Internet deployment. Those are separate policies required in real systems.

## 11. Reading Request Body with Resource Responsibility

### 11.1. Stream Lifecycle Tied to the Exchange

`HttpExchange.getRequestBody()` provides the `InputStream` for **one request**. Read and close the stream per exchange; do not hold onto it across workers after the handler finishes. Javadoc recommends consuming the entire request body before closing so the connection has a chance to be reused, but if the body is too large or the client misbehaves, the app should **reject early and release resources** instead of reading endlessly.

### 11.2. Chunked Requests

HTTP/1.1 supports framing with `Transfer-Encoding: chunked`. Handlers do not have to manually parse chunk-size lines from the `InputStream`; the HTTP server implementation handles framing. The data received from `getRequestBody()` is the body content stream. Software must still manage end-of-body, timeouts, and client disconnection errors.

**Do not** read directly from the TCP socket at the application layer when using `HttpExchange`, as it easily creates two conflicting HTTP parsers.

### 11.3. Request Stream May Fail Mid-Way

`readNBytes` can throw `IOException` if the client resets the connection, times out, or encounters a transport error. Once the response has started, returning a different status may no longer be feasible. Therefore, separate receiving/validating the body from sending the response, and handle I/O exceptions at the server/monitoring layer.

### 11.4. Do Not Read a Second Time as a Fresh Stream

Calling `getRequestBody()` multiple times returns the same object. If you already consumed 100 bytes and call it again, it does **not** reset the offset. If multiple passes are needed on a small body, store the size-bounded `byte[]`; for large bodies, design a single-pass streaming parser rather than arbitrary caching.

## 12. Security When Reading Method, URI, Headers, and Body

| Boundary | Risk | Mitigation |
| --- | --- | --- |
| Method | Endpoint accepts unintended methods | Per-route method allowlist; return 405 + `Allow` |
| URI raw/decoded path | Encoded slashes, traversal, double decode | Decode once, validate segments, canonical containment |
| Query | Duplicate params, encoded values, secrets in logs | Parser/size limits, privacy policy |
| Headers | Spoofed roles/forwarded host, multiple values | Scope proxy trust properly, validate duplicates |
| Content-Length | Missing/wrong/differs from proxy framing | Bound actual bytes, reverse-proxy hardening |
| Content-Type | Mistaking binary/JSON for UTF-8 plain text | Media type allowlist, charset policy |
| Body | Memory exhaustion, slow uploads | Body byte limits, timeouts, concurrency quotas |
| Text decoding | Invalid UTF-8 silently replaced | `CharsetDecoder` `REPORT` |
| Response | Data leak, MIME sniff, reflection | Restrict echo/logging, `Content-Type`, `nosniff` |
| Network | Test server exposed to network | Bind loopback for demos; HTTPS/auth/ACLs for public |
| Thread pool | Blocking reads hold threads | Bounded concurrency, timeouts, metrics |
| Request logging | Tokens/PII in path/headers/body | Redaction, structured logging, retention policy |

### 12.1. Do Not Trust `X-Forwarded-*` Unconditionally

Clients can send their own `X-Forwarded-For`, `X-Forwarded-Host`, or `Forwarded`. If deployed behind a proxy, identify trusted proxies and ensure the proxy **overwrites/strips** client-supplied headers. Never use those values for authorization decisions or redirects without a trust boundary.

### 12.2. Do Not Trust `Host` for Authorization

The `Host` header can be supplied arbitrarily by a client, and servers behind load balancers have separate routing. If a backend uses `Host` to identify a tenant, validate it against a configured domain/tenant allowlist and ensure the gateway controls the header. Never use raw `Host` for password-reset links or absolute redirects.

### 12.3. Restrict Query/Body Logging

Requests may contain emails, tokens, auth credentials, account numbers, or sensitive files. Do not log full URIs or bodies by default in production. When debugging is needed, log the method, **route template**, status code, duration, and non-sensitive correlation ID.

### 12.4. HTTP Request Smuggling Cannot Be Fixed with Simple String Parsing

When clients, reverse proxies, and backends disagree on how to interpret `Content-Length` and `Transfer-Encoding`, HTTP desynchronization can occur. JDK handlers receive a **parsed request**; applications should not re-interpret framing with ad-hoc string splitting. Use updated HTTP server/proxy stacks, configure them consistently, block ambiguous framing, and test the infrastructure.

### 12.5. Content-Type Sniffing and Injection

If an echo response contains user text, use `text/plain; charset=UTF-8` and `X-Content-Type-Options: nosniff`. If rendering HTML, use **HTML-context-appropriate output encoding**, CSP, and additional controls—do not just add `nosniff` and assume all XSS is prevented.

### 12.6. A Minimal Server Is Not a Production Platform

`HttpServer` is valuable for small tools and learning the API, but a public Internet service requires TLS and rotation, authentication, authorization, multi-layer request size/time limits, proxy/load balancer policies, observability, graceful shutdown, overload handling, HTTP protocol/security updates, and integration/regression testing. Do not assume those capabilities exist simply because `HttpServer` runs.

## 13. Common Mistakes

| Mistake | Why It Is Wrong | Correction |
| --- | --- | --- |
| Reading URI only and ignoring method | GET and POST have different semantics | Check `getRequestMethod` before dispatch |
| Returning HTTP 200 for all errors | Client cannot tell request failed | Return appropriate status code |
| Returning 404 instead of 405 for disallowed method | The endpoint does exist | `405` and `Allow` header |
| Calling `getRequestURI().toString()` and slicing strings | Encoding/query/authority nuances | Use `URI.getRawPath/getPath/getRawQuery` |
| Decoding URI path twice | Can cause traversal and segment confusion | Decode once, validate path |
| Using `URLDecoder` for all URL paths | Form `+` semantics differ from URI paths | Use only in form context |
| Assuming query is already a map | `URI` does not parse key/values | Query parser with duplicate policy |
| Using `Host`/`X-Forwarded-*` as auth proof | Clients can spoof headers | Trusted proxy + allowlist |
| Assuming header names are case-sensitive | HTTP fields are case-insensitive | `Headers` handles case-insensitively |
| Using `getFirst` for ambiguous duplicate security headers | Can ignore other values | Validate count/value per header semantics |
| Mutating request `Headers` | Immutable | Modify response `Headers` if needed |
| Treating body as an existing Java String | `InputStream` contains bytes | Verify `Content-Type`/charset first |
| `readAllBytes()` on untrusted input | OOM on large payloads | Bounded reads or streaming parser |
| Relying solely on `Content-Length` | Requests may use other/no length framing | Count actual bytes |
| Using `String.length` for byte limits | UTF-8 bytes differ from UTF-16 code units | Byte-size limit on `InputStream` |
| `new String(bytes, UTF_8)` when bad bytes must fail | Can silently replace malformed input | `CharsetDecoder` `REPORT` |
| Decoding JSON as text and treating it as validated | JSON needs its own schema/parser | JSON parser + size/depth limits |
| Confusing `text/plain` with multipart/binary | Wrong media type | Choose parser by `Content-Type` |
| Writing body without `sendResponseHeaders` | Violates `HttpExchange` lifecycle | Headers → `sendResponseHeaders` → body |
| Forgetting to close `OutputStream`/exchange | Resource leak, unfinished connection | try-with-resources |
| Thinking `responseLength=0` always means empty | HTTP server uses chunked behavior | Read the response length contract |
| Sending user data as HTML | XSS/context injection risk | Proper `Content-Type` + encoding |
| Opening demo server on all interfaces | Exposes unauthenticated endpoint | Bind loopback |
| Not shutting down `ExecutorService` | App may keep threads alive after `server.stop` | Shut down app-owned thread pool |
| Not testing malformed UTF-8 or large bodies | Real failures go unnoticed | Integration tests for HTTP 400/413 |

## 14. Additional Test Matrix for Real Systems

| Test | Expectation |
| --- | --- |
| Valid and invalid methods | 200, 405 + accurate `Allow` |
| Unknown route | 404 |
| URI with percent-encoded Unicode | Correct `getRawPath`/`getPath` |
| URI with `%2B` and `+` | Do not confuse URI decode with form decode |
| URI dot-segments / encoded slashes | No traversal / authorization bypass |
| Duplicate or long query keys | Parser policy enforces bounds |
| Header keys with varying case | Same lookup results |
| Repeated headers | Proper multi-value policy |
| Missing optional header | `getFirst` returns null |
| Repeated/conflicting security headers | Reject or handle per spec, not arbitrary first/last |
| Missing/wrong `Content-Type` | 415 per endpoint contract |
| Valid UTF-8 with Vietnamese/emoji | Accurate body round-trip |
| Malformed or truncated UTF-8 sequence | 400 |
| Empty body | Per endpoint contract |
| Body at exact byte limit | Accepted |
| Body > byte limit | 413 without full materialization |
| Chunked request | Actual body byte limit still works |
| Extremely slow client upload | Timeouts/resource policy triggers |
| Client disconnect mid-body | `IOException` handled cleanly |
| Missing `Content-Length` | Limit is not bypassed |
| Ambiguous HTTP framing | Backend/proxy do not desync |
| Response byte length | Exact fixed-length writes |
| HEAD/OPTIONS if supported | Follows semantics, no invalid body |
| Request logging | Never leaks `Authorization`/cookies/body |
| TLS, auth, reverse proxy | Correct security boundaries |
| Concurrent requests | No data races/leaks/executor starvation |
| Shutdown | Server and executor stop, ports released |

The 31-check fixture tests only the implemented cases; the remaining rows in this matrix are recommended integration tests for production deployments, **not already-tested results**.

## 15. Practice Exercises

### Exercise 1 — Add the PUT Method

Allow `/api/echo/` to accept `PUT` alongside `POST`. Update the method allowlist and `Allow: POST, PUT` header. Add a `PUT` `HttpClient` request with a UTF-8 body and test status 200; do not override the method via a query parameter.

### Exercise 2 — Return Raw Query When Absent

Send `POST /api/echo/item` without `?`. Observe `uri.getRawQuery() == null`. Update the response to use a distinct representation for null if needed, without equating "no query" with "empty query" if the contract distinguishes them.

### Exercise 3 — Parse Form Query Parameters

Accept `?x=a%2Bb&y=Mai+Anh` in an API defining data as `application/x-www-form-urlencoded`. Write a parser that preserves the raw query, splits on `&`, splits on the first `=`, and decodes each component **once** as UTF-8. Test duplicate keys `x=1&x=2` and invalid escapes.

### Exercise 4 — Security-Sensitive Duplicate Header

Send two different custom `X-Role` headers and notice `getFirst` ignores the second. Add a rule rejecting duplicates for policy-deciding headers; never treat a client-supplied `X-Role` as authentication.

### Exercise 5 — Unicode Body Limit

Send `"đ".repeat(4096)` instead of `"y".repeat(4096)`. Count **UTF-8 bytes** and compare with the limit. Why does `String.length() == 4096` not mean the request body is acceptable?

### Exercise 6 — Truncated UTF-8 Error

Try byte payload `0xE2 0x82` (missing the final byte of a UTF-8 code point) with `Content-Type: text/plain; charset=UTF-8`; expect `400` in the strict-decoder fixture.

### Exercise 7 — Exceeding the Stream Limit

Change `MAX_BODY_BYTES` to 1024. Send bodies of 1023, 1024, and 1025 bytes. Verify appropriate statuses and confirm the app does not call `readAllBytes` to read an entire large request.

### Exercise 8 — Content-Type Parameters

Extend the endpoint to accept quoted charset parameters using a well-tested media type parser. Stop relying on `replace(" ", "")` as if it were a general RFC parser.

### Exercise 9 — Path Normalization

Write a simulated `GET /files/...` endpoint **without opening real files**. Test `..`, `%2e%2e`, `%2F`, `%252F`, and double decoding. Define a canonical path containment policy before allowing file access.

### Exercise 10 — Streaming Large Bodies

Build a parser processing chunks via `InputStream.read(buffer)`, counting bytes with `long`, capping total bytes without keeping the whole body in memory. Test when the client aborts mid-transfer.

### Exercise 11 — Empty Response Body

Add `HEAD /health` or an endpoint returning `204`. Read the `sendResponseHeaders` contract, distinguish zero-length **chunked** from **no response body** mode, and test with `HttpClient`. Do not apply the current `respond` helper blindly to every status/method.

### Exercise 12 — Concurrent Requests

Send multiple simultaneous requests via `HttpClient.sendAsync` and measure results. Choose executor size based on workload, timeouts, and resource budgets; if increasing thread count, measure rather than guess.

## 16. Self-Check Questions

**1. Which Java API receives an HTTP request in the lightweight server?**

`com.sun.net.httpserver.HttpExchange`. It provides `getRequestMethod`, `getRequestURI`, `getRequestHeaders`, and `getRequestBody`.

**2. Which Java module does `HttpServer` belong to?**

`jdk.httpserver`, a currently supported JDK-specific module, not a vendor-independent portable Java SE API.

**3. Why use `HttpServer.create(...,0)` with local loopback?**

Port 0 lets the OS assign an ephemeral port; loopback avoids exposing the demo service to other machines.

**4. Does the POST method imply a JSON body?**

No. Method and media type have different meanings.

**5. What does `getRequestURI` return?**

A `java.net.URI`. Use `getRawPath/getPath/getRawQuery/getQuery` to retrieve the appropriate components.

**6. How do `getRawPath` and `getPath` differ?**

Raw path preserves percent encoding; decoded path converts URI escapes to characters, e.g., `%C4%91` to `đ`.

**7. Does `URI.getQuery` automatically turn `+` into a space?**

Not per `application/x-www-form-urlencoded` rules. `URI` decoding and `URLDecoder` form decoding are two different contexts.

**8. Can `getRequestHeaders` be modified?**

Request headers are immutable in Java SE 26. Response headers are mutable.

**9. Are HTTP header names case-sensitive?**

No. `Headers` uses case-insensitive keys.

**10. Does `getFirst("X-Trace")` return all values?**

No. It returns the first value; `get` returns the list of values.

**11. When a header is absent, what does `getFirst` return?**

`null`.

**12. Does `getRequestBody` return a String?**

No, it returns an `InputStream`.

**13. Why doesn't calling `getRequestBody` again re-read the body?**

Javadoc specifies repeated calls return the same `InputStream`. Consumed bytes do not automatically rewind.

**14. Why not rely only on `Content-Length` to enforce body limits?**

Because `Content-Length` may be absent or the body may use different framing; you must bound actual bytes read.

**15. What is a simple way to check if a body exceeds `MAX`?**

Read up to `MAX+1` bytes and check `bytes.length > MAX`, without materializing the entire large body.

**16. Is Java `String.length` equal to HTTP body bytes?**

No. Java `String` uses UTF-16 code units; UTF-8 byte length differs.

**17. When valid UTF-8 is required, why use `CharsetDecoder` `REPORT`?**

To reject malformed byte sequences rather than silently substituting replacement characters.

**18. How do `415` and `400` differ in the fixture?**

`415` is a missing/unsupported media type per contract; `400` is an invalid UTF-8 body.

**19. What extra header should `405` send?**

`Allow` listing the methods supported by the endpoint.

**20. When must `sendResponseHeaders` be called?**

Before getting/writing the response body stream, after setting necessary response headers.

**21. Does response length `0` always mean no body?**

No. With `HttpExchange`, length zero means chunked semantics; for no body, use the mode matching the API/HTTP status.

**22. Does closing `HttpExchange` replace managing the server executor?**

No. Exchange lifecycle and server/executor lifecycle are two separate responsibilities.

**23. Can you blindly copy the request `Content-Type` into the response `Content-Type`?**

You should not. Response bytes must have a media type matching the actual data the server writes.

**24. Can raw `Host`/`X-Forwarded-Host` be used as the canonical origin?**

Not without a trusted-proxy policy and domain allowlist.

**25. Does `createContext("/foo")` match `/foobar`?**

It can according to the prefix matching described in the Javadoc; proper routing/path validation is needed.

**26. Is `HttpServer` secure enough for the public Internet by itself?**

Do not assume so. It is a lightweight server; public deployments need TLS, auth, limits, proxy, logging, monitoring, and integration tests.

## Current Official Documentation

- [Oracle Java SE 26 — HttpServer](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): creating/binding servers, `createContext`, prefix path matching, executor, start, and stop.
- [Oracle Java SE 26 — HttpExchange](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): method, URI, headers, request body, response stream, `sendResponseHeaders`, and closing exchanges.
- [Oracle Java SE 26 — Headers](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/Headers.html): case-insensitive multi-valued headers, `getFirst`/`get`, immutable request headers, and mutable response headers.
- [Oracle Java SE 26 — HttpHandler](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandler.html): `handle(HttpExchange)` and request-handling responsibilities.
- [Oracle Java SE 26 — jdk.httpserver module](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/module-summary.html): module and public packages of the JDK HTTP server.
- [Oracle Java SE 26 — URI](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URI.html): raw vs decoded components, URI percent encoding, path/query.
- [Oracle Java SE 26 — URLDecoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URLDecoder.html): form-url-encoded decoding and `+` handling.
- [Oracle Java SE 26 — InputStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStream.html): `readNBytes`, stream lifecycle, bounded reads.
- [Oracle Java SE 26 — CharsetDecoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html): malformed input handling and `CodingErrorAction.REPORT`.
- [Oracle Java SE 26 — HttpClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): Java HTTP client used in integration tests.
- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, status codes, field semantics, media types, and request/response behavior.
- [IETF RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP/1.1 message framing and notes on `Content-Length`/`Transfer-Encoding`.

**Takeaway:** With `HttpExchange`, read **`getRequestMethod()` → `getRequestURI()` → `getRequestHeaders()` → `getRequestBody()`**, while distinguishing each data layer. Methods are allowlisted; URIs have raw/decoded components; Headers are case-insensitive and possibly multi-valued; Body is an `InputStream` that must be **byte-bounded** before decoding/parsing per `Content-Type`. Do not double-decode paths, do not trust self-declared security-sensitive headers, and do not use `Content-Length` as the sole limiter. After validation, set response headers, call `sendResponseHeaders`, write/close the response stream, close the exchange, and separately manage the server lifecycle. This lesson uses current Java 17+ APIs rather than legacy HTTP parsing tricks.
