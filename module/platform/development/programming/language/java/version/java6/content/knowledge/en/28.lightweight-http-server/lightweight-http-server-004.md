# Sending Status, Headers, and Body in the Right Order with Java 17+ Lightweight HTTP Server

## 1. Core Problem: An HTTP Response Has a Strict Order, Not Three Arbitrary Calls

With the JDK's built-in HTTP server, `com.sun.net.httpserver.HttpServer` and `HttpExchange` let you build a small HTTP service without external web libraries. The easiest mistake when starting out is **sending the status, response headers, and response body in the wrong order**, or confusing Java character length with the number of bytes sent.

**Key rules:**
1. Read/validate the request method, path, and request headers; if there is a request body, read, validate, and bound it.
2. **Determine the status and prepare all response headers** using `exchange.getResponseHeaders()`.
3. Call **`exchange.sendResponseHeaders(statusCode, responseLength)` exactly once**. This is the point where status/headers start being sent to the client.
4. **Only after that**, obtain `exchange.getResponseBody()` and write the **exact number of bytes** (if there is a body).
5. Close the response output stream and finish the exchange; if there is an input body, ensure it is handled/closed properly for its lifecycle.

```text
HTTP request
     |
getRequestMethod / getRequestHeaders
     |
read/validate request body if present
     |
decide status + MIME type + representation
     |
getResponseHeaders().set(...)
     |
sendResponseHeaders(status, responseLength)     <-- COMMIT
     |
getResponseBody()
     |
write bytes / finish streaming if present
     |
close output stream + close exchange
     |
HTTP client receives status, headers, body
```

There is **no** separate `setStatus(200)` method in `HttpExchange`. Status and body framing are decided in `sendResponseHeaders(int,long)`. Headers are set before calling this method. Once sending the response has begun, you cannot rely on modifying `Headers` to alter header bytes already transmitted over the wire.

According to `HttpExchange` documentation on Java 17/25, **`sendResponseHeaders` must be called before `getResponseBody()`**. If the response body has a non-zero fixed length, **the number of bytes written must match exactly**; writing too many or too few can raise `IOException` and abort the exchange. This is an **I/O contract**, not merely formatting advice.

This lesson belongs to the **Lightweight HTTP Server** group, focusing on how to send status/headers/body, handle fixed/chunked/no-body modes, UTF-8, common HTTP statuses, HEAD, resource cleanup, pre-/post-commit errors, security, and client testing. Only APIs still supported on Java 17 and later are used, per the Special Note requirement.

## 2. What Does the Lightweight HTTP Server in JDK 17+ Include?

Java provides the **`jdk.httpserver` module**, package **`com.sun.net.httpserver`**, containing:
- `HttpServer`: creates a listener, binds address/port, registers paths, starts/stops.
- `HttpHandler`: callback processing each request; method `handle(HttpExchange)`.
- `HttpExchange`: one request/response pair providing method, URI, request/response headers, and input/output streams.
- `Headers`: map of header names (case-insensitive), supporting `set`/`add`/`getFirst`.
- `HttpContext`: maps a path to a handler.
- `HttpsServer`: TLS-enabled server variant when properly configured for HTTPS.

```java
HttpServer server = HttpServer.create(
        new InetSocketAddress("127.0.0.1", 8080), 0);
server.createContext("/hello", exchange -> {
    try (exchange) {
        byte[] bytes =
                "Xin chào".getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(200, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }
});
server.start();
```

This is an **illustrative snippet**, not a standalone file; it requires imports `HttpServer`, `InetSocketAddress`, `StandardCharsets`, `OutputStream`, and server shutdown management code. Only bind localhost in learning environments. The complete program with stop, executor, and integration client is in section 10.

`HttpServer` is a simple HTTP server API still supported in current JDKs, **not considered legacy merely because its package starts with `com.sun`**. However, it is not a complete production gateway solution on its own: TLS, authentication, rate limits, request sizes/timeouts, metrics, complex routing, and HTTP edge cases require separate design/configuration. For public-facing systems, evaluate an appropriately operated and hardened framework or gateway.

### 2.1. Module and Classpath

In a standard JDK, these classes reside in module `jdk.httpserver`. For a simple classpath program, the Java 17 example in section 10 compiles with:

```bash
javac --release 17 -encoding UTF-8 HttpResponseOrderDemo.java
java HttpResponseOrderDemo
```

No `--enable-preview` or external JARs beyond the JDK are required. For projects using `module-info.java`, declare:

```java
module example.http {
    requires jdk.httpserver;
}
```

This is a `module-info.java` snippet. It does not mean Java `HttpClient` lives in the same module: the standard client belongs to **`java.net.http`**, so when using `module-info` for a program with both server and client, add `requires java.net.http;`. When building a runtime image with `jlink`, include all required modules.

### 2.2. One Exchange Is One Request-Response

Each time the handler is invoked, `HttpExchange` represents **a single exchange**. It is not a stream shared across requests; do not store `HttpExchange` in a singleton/global map and have multiple threads write to it. Every handler must end the exchange and release resources on every code path, including 4xx/5xx.

`HttpExchange` **implements `AutoCloseable` on Java 17**, so `try (exchange) { ... }` is valid and cleans up request/response streams. You can simultaneously use `try (OutputStream out = exchange.getResponseBody())` to close the output stream promptly and explicitly upon finishing writes. Avoid accidentally closing the stream before all fixed-length bytes have been sent.

## 3. Proper Order of Status, Headers, and Body

### 3.1. Prepare Before Sending

Before `sendResponseHeaders`, decide:
- **Status**: `200 OK`, `201 Created`, `204 No Content`, `400 Bad Request`, `404 Not Found`, `405 Method Not Allowed`, `500 Internal Server Error`...
- **Content-Type**: the actual body type, usually with charset if text.
- **Location**: when creating a new resource, redirecting, or in HTTP situations requiring a location.
- **Allow**: when rejecting an HTTP method with 405.
- **Cache-Control`/`ETag`**: if there is a caching policy.
- **Content-Encoding** if actually compressing the body (do not declare "gzip" for plain bytes).
- **Security headers** suitable for the content/site, without adding semantically incorrect headers.

Example:

```java
Headers headers = exchange.getResponseHeaders();
headers.set("Content-Type", "application/json; charset=utf-8");
headers.set("Cache-Control", "no-store");

byte[] response = "{\"ok\":true}".getBytes(
        StandardCharsets.UTF_8);

exchange.sendResponseHeaders(200, response.length);
try (OutputStream out = exchange.getResponseBody()) {
    out.write(response);
}
```

This is a **snippet** inside a handler with an existing `HttpExchange exchange`; requires imports `Headers`, `StandardCharsets`, `OutputStream`. It demonstrates **headers → sendResponseHeaders → response stream**. The exchange must be closed in an enclosing scope.

### 3.2. Why Not Call getResponseBody() First?

`getResponseBody()` has a precondition in the Javadoc: `sendResponseHeaders(int,long)` must be called first. Calling them in the wrong order can cause errors from the server implementation or leave the response improperly initialized; do not try to work around it by calling `getResponseBody()` and "letting the server add the status later".

```java
// WRONG: getting the body stream before sending status/headers.
OutputStream out = exchange.getResponseBody();
exchange.sendResponseHeaders(200, 100);
out.write(data);
```

This is an **intentionally wrong** snippet; variables `exchange` and `data` are undefined here. Never use in production.

### 3.3. Headers Modified After Commit Do Not Update on the Wire

`sendResponseHeaders` sends the status line and currently configured response headers. Therefore:
- Set `Content-Type`, `Location`, `Allow` beforehand.
- Do not send a body before deciding status/headers.
- Do not expect `getResponseHeaders().set("X-...", "...")` after `sendResponseHeaders` to be received by the client.
- Do not call `sendResponseHeaders` a second time to "change 200 to 500"; a second call violates the contract and can throw `IOException`.
- If you need to check whether a response code has been set, `getResponseCode()` returns `-1` before a code is set, though **that is not a guaranteed recovery mechanism** if I/O has already failed mid-stream.

**Commit point:** once status/headers have started going onto the network, an error in body-generation code cannot turn into a new HTTP response with a different status. You must log/cancel/close and let the client observe an incomplete or failed response; pre-build small bodies beforehand, or design explicit streaming/error protocols.

## 4. Understanding responseLength in sendResponseHeaders

`sendResponseHeaders(int rCode, long responseLength)` has **three critically important modes** that differ from the meaning of `Content-Length` in HTTP:

| `responseLength` | Meaning in `HttpExchange` | When to Use |
| --- | --- | --- |
| **`> 0`** | **Fixed-length body of exactly N bytes**; write exact N bytes. | Known payload, e.g., JSON/text already encoded to `byte[]`. |
| **`0`** | Uses **chunked transfer encoding** for HTTP/1.1, arbitrary length, ended by closing `OutputStream`. | Streaming when body length is unknown upfront. |
| **`-1`** (or ≤ -1 per API) | **Send no response body**. | `204`, `304`, `HEAD`, or responses with no body. |

**Zero trap:** in `HttpExchange`, **`sendResponseHeaders(200, 0)` does NOT mean "Content-Length: 0"**. It selects chunked mode (under HTTP/1.1). If you want to **send no body**, use `-1` instead of `0`.

**Fixed-length trap:** `sendResponseHeaders(200, 100)` requires **exactly 100 bytes**, not 100 Java `char`s, 100 Unicode code points, or "about 100". Writing 101 bytes can make `write` throw `IOException`; writing only 99 bytes can cause `OutputStream.close()` to throw `IOException`, aborting the exchange and closing the TCP connection. This behavior is explicitly stated in the Java 17/25 Javadoc.

### 4.1. Fixed Body: Encode First, Measure Bytes, Write Exact Count

```java
String text = "Xin chào 🌏";
byte[] payload = text.getBytes(StandardCharsets.UTF_8);

exchange.getResponseHeaders().set(
        "Content-Type", "text/plain; charset=utf-8");
exchange.sendResponseHeaders(200, payload.length);

try (OutputStream out = exchange.getResponseBody()) {
    out.write(payload);
}
```

This is a snippet. `String.length()` for a Unicode string is the number of **UTF-16 code units**, while `payload.length` is the number of **UTF-8 bytes**. On the string `"Xin chào 🌏"`, the example verified **`payload.length == 14`**; never pass `text.length()` as `responseLength`.

**Do not set `Content-Length` manually** when returning a normal fixed-length body via `sendResponseHeaders`. The API already knows the byte count and manages the header appropriately. Manually setting a `Content-Length` header that conflicts with the actual byte count can cause client errors or framing mismatches. A notable exception to consider carefully: `HEAD` may send a `Content-Length` describing the **GET representation** while sending absolutely no body.

### 4.2. Streaming/Chunked: Total Bytes Unknown Upfront

```java
exchange.getResponseHeaders().set(
        "Content-Type", "text/plain; charset=utf-8");
exchange.sendResponseHeaders(200, 0);

try (OutputStream out = exchange.getResponseBody()) {
    out.write("A\n".getBytes(StandardCharsets.UTF_8));
    out.write("B\n".getBytes(StandardCharsets.UTF_8));
}
```

This snippet appears in the complete program in section 10. It sends status/headers **first**, then body segments. Closing `OutputStream` signals end-of-body. Over HTTP/1.1, the client receives a stream framed with chunked transfer encoding.

**Chunked does not mean each `write()` is one HTTP chunk.** Chunk boundaries are transport/implementation details; apps and clients must never rely on "1 write = 1 chunk". A client `BodyHandler` typically reassembles the body. To delimit business records in a stream, use a payload-level framing format (such as newline-delimited JSON) rather than HTTP chunks.

**Do not promise chunked across every HTTP version.** Java `HttpServer` implements HTTP/1.1 in these tests; when HTTP/2 is used at a gateway, body framing differs. The goal here is understanding the `HttpExchange` contract, not designing an HTTP/2 framing protocol.

### 4.3. No Response Body: -1

```java
exchange.sendResponseHeaders(204, -1);
```

This is a snippet inside a handler with the exchange closed in an appropriate scope. `204 No Content` sends no representation body. **Do not call `out.write(...)` afterward**. Return the right status/headers and close the exchange.

Certain statuses/methods forbid sending content:
- `1xx`: interim informational status, not a normal representation response.
- `204 No Content`: no body.
- `205 Reset Content`: per HTTP semantics generates no content; apply the appropriate no-body contract.
- `304 Not Modified`: sends no representation body.
- `HEAD`: client receives status/headers describing the corresponding GET response, with **no** body.

With `HttpExchange`, use `-1` for these no-body cases, and only set headers permitted by HTTP semantics.

### 4.4. Empty 200: -1 vs 0

If a handler needs to return `200` with truly no body:
- `sendResponseHeaders(200, -1)` indicates sending no body.
- `sendResponseHeaders(200, 0)` selects a chunked response stream; closing the stream immediately terminates an empty body using chunked framing.

Both may cause the client to read an empty string, **but wire framing and headers differ**. Do not write code claiming `0` produces `Content-Length: 0`.

### 4.5. Do Not Arbitrarily Mix Content-Length and Transfer-Encoding

For fixed `N > 0`, let `HttpExchange` produce the framing/`Content-Length`. For `0`, let the implementation select chunked framing. Never manually set `Transfer-Encoding: chunked` in `Headers` while also passing a fixed byte count; never manually write chunk framing bytes into `getResponseBody()`, because the framework handles framing.

**HTTP response splitting:** never put untrusted CR/LF or arbitrary header names from user input into `Headers`. Validate values, bound lengths/sizes, and use well-defined header names and values. Never reflect raw query parameters into response headers without sanitization.

## 5. Using Headers.set, Headers.add, and getFirst

`getResponseHeaders()` returns mutable `Headers`; `getRequestHeaders()` returns request headers for reading. Header names are **case-insensitive**. Common operations:

```java
Headers h = exchange.getResponseHeaders();
h.set("Content-Type", "application/json; charset=utf-8");
h.set("Cache-Control", "no-store");
h.add("Vary", "Accept-Encoding");
h.add("Vary", "Accept-Language");
```

This is a snippet; `exchange` already exists. Per Javadoc:
- `set(name, value)` replaces all values for that header with **one** value.
- `add(name, value)` appends **another** value, creating repeated fields where appropriate.
- `getFirst(name)` returns the first value (or null) if present.
- For single-valued headers like `Content-Type`, usually use `set`.
- For multi-valued headers, understand the header's specific semantics before using `add`; not every header is safe to emit as multiple separate lines.
- For `Set-Cookie` (when used), separate lines often matter; watch multiple cookies, `SameSite`/`Secure`/`HttpOnly`, and framework/session policies.

**Do not confuse request and response headers:**
- `exchange.getRequestHeaders()` is metadata sent by the client; do not mutate it trying to "add a response header".
- `exchange.getResponseHeaders()` is the server's outgoing header set, which must be modified **before** `sendResponseHeaders`.

### 5.1. Content-Type and Charset

Valid examples:
- Plain text: `text/plain; charset=utf-8`.
- UTF-8 HTML: `text/html; charset=utf-8`.
- JSON: `application/json` (UTF-8 is default per current JSON interoperability rules; `application/json; charset=utf-8` may be used if peers expect it, as in the demo).
- Binary: an appropriate MIME type such as `application/octet-stream` or the exact media type.

`Content-Type` must **match the bytes actually sent**. Never declare UTF-8 while encoding bytes with the platform-default charset. Use `StandardCharsets.UTF_8` at the boundary.

**Do not calculate Content-Length from `String.length()`.** With non-ASCII Vietnamese and emoji, characters/UTF-16 units do not equal bytes, and fixed-length streams can abort for writing more bytes than declared.

### 5.2. Location, Allow, Caching, and Security

- `201 Created` can include `Location` pointing to the newly created resource when the operation creates one.
- `405 Method Not Allowed` needs `Allow` listing usable methods for the target resource; the demo uses `GET, HEAD`.
- `304 Not Modified` uses metadata/cache validators (`ETag` or `Last-Modified`) matching conditional requests; sends no body.
- `Cache-Control: no-store` on responses containing sensitive info, where appropriate for business requirements.
- `X-Content-Type-Options: nosniff` and `Content-Security-Policy` in appropriate web contexts; do not inject arbitrary policies without understanding the target.
- CORS headers do not automatically authenticate an endpoint; specify origins/methods/headers according to policy.
- Do not let clients dictate an arbitrary `Location` to avoid open redirects.

## 6. Choosing Status Codes from Actual Outcomes, Before Commit

| Status | Typical Meaning | Body | Headers to Consider |
| --- | --- | --- | --- |
| `200 OK` | Request succeeded. | May have body; if fixed `N > 0`, pass `N`. | `Content-Type`, cache policy. |
| `201 Created` | Resource created successfully. | May include confirmation JSON. | `Location` when a new URI exists. |
| `202 Accepted` | Request accepted for later processing. | May include status/job ID. | Retry/polling contract per application. |
| `204 No Content` | Succeeded with no representation body. | **No body**, use `-1`. | `ETag` if appropriate, no body `Content-Length`. |
| `301/302/303/307/308` | Redirect per each code's semantics. | May or may not have body. | `Location`. |
| `304 Not Modified` | Conditional request matched cache validator. | **No body**, use `-1`. | Appropriate `ETag`, `Cache-Control`/`Last-Modified`. |
| `400 Bad Request` | Invalid request. | Usually small error JSON/text. | `Content-Type`, protect sensitive data. |
| `401 Unauthorized` | Valid authentication required. | May return error body. | `WWW-Authenticate` as required by HTTP semantics. |
| `403 Forbidden` | Not permitted. | May return error body. | Do not leak internal authorization details. |
| `404 Not Found` | Route/resource not found. | May return error body. | `Content-Type`. |
| `405 Method Not Allowed` | Method unsupported for target. | May return error body. | **`Allow`**. |
| `413 Content Too Large` | Payload exceeds size policy. | May return error body. | Connection/stream cleanup. |
| `415 Unsupported Media Type` | Unsupported body media type. | May return error body. | Supported media type in message. |
| `429 Too Many Requests` | Quota/rate limit exceeded. | May return error body. | `Retry-After` if a meaningful value is known. |
| `500 Internal Server Error` | Server processing failure **before commit**. | Generic error body, no internal stack trace. | `Content-Type`, `no-store` per policy. |
| `503 Service Unavailable` | Service unavailable. | May return error body. | `Retry-After` if outage duration is known. |

**Distinguish HTTP status from Java exceptions:** There is no rule that "any `IOException` automatically returns 500". If a response already committed 200 and then the output stream fails, Java cannot retract the status sent on the wire. Log/record metrics, close the connection, and let the client detect an incomplete response.

**Do not return 200 and stuff `{"error":...}` into the body for a failed request**, unless that is an intentional application-specific contract. HTTP statuses should reflect outcomes per API semantics. Try to detect predictable errors before calling `sendResponseHeaders`.

## 7. Handling HEAD, 204, 304, and 205 Properly

### 7.1. HEAD: Same Metadata as GET, Write No Body

Per HTTP semantics, HEAD lets a client retrieve metadata for a representation without downloading the content. The Java demo in section 10 includes this branch:

```java
if ("HEAD".equals(exchange.getRequestMethod())) {
    exchange.getResponseHeaders().set(
            "Content-Type", "text/plain; charset=utf-8");
    exchange.getResponseHeaders().set(
            "Content-Length",
            Integer.toString(
                "Xin chào 🌏".getBytes(StandardCharsets.UTF_8).length));

    exchange.sendResponseHeaders(200, -1);
    // Do not write a body for HEAD.
}
```

This is a snippet; in the full handler it sits inside `try (exchange)`. `Content-Length=14` is **metadata about the corresponding GET body**, not data actually sent for HEAD. This is one HTTP case where manually setting `Content-Length` **before** `sendResponseHeaders(200,-1)` is permitted; the JDK demo verified the client receives `headContentLength=14` and an empty body.

**Do not call `sendResponseHeaders(200, bytes.length)` and then write zero bytes for HEAD**—the fixed-length contract can trigger warnings or stream mismatches. Use `-1` to express no-body. When a GET body is dynamically generated, be careful before attaching `Content-Length` to HEAD if the GET representation length is not known with certainty.

### 7.2. 204 No Content

```java
exchange.sendResponseHeaders(204, -1);
```

No body. HTTP `204` must not contain response content; do not set unnecessary `Content-Type`/`Content-Length`. In the demo, the client receives `204` and an empty string body.

### 7.3. 304 Not Modified

When a conditional request uses a cache validator and the server determines the client already holds the valid version:

```java
exchange.getResponseHeaders().set("ETag", "\"revision-7\"");
exchange.sendResponseHeaders(304, -1);
// Do not send a representation body.
```

This is a snippet using an existing `exchange`, not a standalone program. `304` must follow HTTP cache semantics rather than returning 200 with an empty body, even though both leave the client with zero body bytes. Matching `If-None-Match`/`If-Modified-Since` and emitting cache headers must conform to the specification/application; the snippet shows only the **sending order**.

### 7.4. 205 Reset Content and 1xx

`205 Reset Content` requires the server not to send content. In `HttpExchange`, no-body mode `-1` is the simple way to avoid writing a payload; HTTP response framing constraints must still be respected. For `1xx`, do not use a simple handler as a mechanism for multiple informational responses; `HttpServer` is a minimal server and does not turn multiple `sendResponseHeaders` calls into a `100 Continue` + `200` sequence like a full HTTP stack.

**Remember:** certain statuses forbid sending a body per the HTTP specification, **not because `body.length == 0`**, but because of the status/method semantics.

## 8. Errors Before and After Sending Response Headers

### 8.1. Before Commit: Still Possible to Pick an Appropriate Status

A sound pattern:
1. Parse and validate input with a **size limit**.
2. Check authentication/authorization.
3. Execute or prepare business results.
4. Determine success/error status, content type, and payload.
5. Finally call `sendResponseHeaders` + write.

If code may fail before commit, catch anticipated exceptions and produce a controlled error response. Example:

```java
try {
    Result result = performBusinessAction();
    byte[] bytes = result.toJson()
            .getBytes(StandardCharsets.UTF_8);
    exchange.getResponseHeaders().set(
            "Content-Type", "application/json; charset=utf-8");
    exchange.sendResponseHeaders(200, bytes.length);
    try (OutputStream out = exchange.getResponseBody()) {
        out.write(bytes);
    }
} catch (BadInputException ex) {
    // Can send 400 only if response has not started committing.
    // Write an error helper when certain headers have not been sent.
}
```

This is **pseudocode**; `Result`, `BadInputException`, and `performBusinessAction()` are undefined and this is not a runnable Java program. It emphasizes **separating response preparation from commit**. In real implementations, avoid catching `IOException` after commit and trying to send another 500 response; at that point you can only close/abort the exchange and record the error.

### 8.2. After Commit: Cannot Change 200 to 500

Intentionally wrong example:

```java
exchange.sendResponseHeaders(200, 0);
try (OutputStream out = exchange.getResponseBody()) {
    streamPotentiallyFailingData(out);
} catch (IOException problem) {
    // WRONG: status 200 was already sent; cannot re-send headers:
    exchange.sendResponseHeaders(500, -1);
}
```

This is an **anti-pattern pseudocode**, with `streamPotentiallyFailingData` undefined. Calling `sendResponseHeaders` a second time violates the contract. If streaming fails after 200 has begun, log metrics under a correlation ID and close the exchange; for streaming protocols, you can report errors within the **payload protocol** if designed upfront, but you cannot change an already-transmitted HTTP status.

### 8.3. Fixed Length Mismatch

Suppose `byte[] payload` has 14 bytes, yet:
- `sendResponseHeaders(200, 10)` → `write(payload)` tries to write excess bytes, which can throw `IOException`.
- `sendResponseHeaders(200, 20)` → writes only 14 bytes and closes; `close()` can throw `IOException` because fewer than N bytes were sent.
- `sendResponseHeaders(200, payload.length)` → exact 14 bytes, complete body.
- `sendResponseHeaders(200, 0)` → switches to chunked mode, not a way to "fix the number 14" when you already know the exact length.

Do not run tests that deliberately break connections in production to probe mismatched lengths. Unit/integration tests on loopback can verify success cases, while failure behavior relies on Javadoc and controlled fault-injection tests.

### 8.4. Prefer Consistency Over Catching Everything

A catch-all `catch (Exception e)` handler that always sends `500` is wrong when:
- Client sent bad data → should be `400`.
- Request method is disallowed → `405` and `Allow`.
- Resource not found → `404`.
- Headers already sent → cannot emit a new HTTP response.
- Connection closed before completion → might simply be a client disconnect.
- Source was partially read or downstream committed a DB transaction → needs rollback/idempotency.

Handle errors based on the **stage of the exchange** and business semantics. Never log raw tokens, passwords, or PII from requests/bodies for debugging.

## 9. Ending the Exchange, Reading Request Bodies, and Managing the Executor

### 9.1. Closing the Response Body Is Part of the Protocol

Per `HttpExchange` Javadoc, an exchange completes when both the request `InputStream` and response `OutputStream` are closed. `OutputStream.close()` implicitly closes the request input if not yet closed; `HttpExchange.close()` also closes both in order. Do not stop at `out.flush()` and forget `close()`, especially with chunked bodies, because the client may wait for the stream terminator.

Example:
```java
try (exchange) {
    exchange.sendResponseHeaders(204, -1);
}
```

This is a snippet; `HttpExchange` implements `AutoCloseable` in Java 17. For responses with a body, use try-with-resources for `OutputStream` as in the full code. If a request has a body, read and validate it with bounds, then close it before responding when appropriate.

### 9.2. Do Not Read Request Bodies Unboundedly

A POST handler:
- Bounds bytes before and while reading the body, without relying solely on `Content-Length`.
- Enforces request timeouts and authentication/authorization.
- Checks method/content type, CSRF/CORS per web architecture.
- Never calls `exchange.getRequestBody().readAllBytes()` on untrusted sources without a budget.
- If the body is not fully consumed before closing, keep-alive/TCP reuse may be affected; consider bounded draining or closing the connection per policy.
- Never reflects raw request headers/bodies into error responses.

The demo uses `HttpRequest.BodyPublishers.noBody()` for the simulated resource-creation POST, so it does not parse a request body and does not demonstrate unbounded reads.

### 9.3. Executor, Stop, and Shutdown

`HttpServer.setExecutor(Executor)` controls the threads handling requests. With a self-created `ExecutorService`, the program must manage its lifecycle:
1. Create the server and executor.
2. Register contexts before `start()`.
3. Start the server and handle requests.
4. When finished, call `server.stop(delaySeconds)` per the API semantics.
5. Call `executor.shutdown()` or `shutdownNow()` per policy and handle in-flight tasks.

The demo uses a 2-thread fixed thread pool and `shutdownNow()` at the end of the test, suitable for local environments. In production, shutdown requires graceful draining/in-flight semantics and reasonable deadlines; never use `shutdownNow()` as the default for active financial requests.

### 9.4. Route Matching Is Prefix Matching

An `HttpContext` registered for `"/fixed"` can also match paths starting with `"/fixed"`, such as `"/fixed-extra"`, because `HttpServer` picks contexts via longest matching prefix (case-sensitively by path). Do not assume `createContext("/users", ...)` implements an exact or safe `/users/{id}` route pattern.

If routes have distinct authorization requirements, check `exchange.getRequestURI().getPath()` and explicit route semantics before acting. Do not treat an unexpectedly matched path as permitted. The JDK 17 `HttpServer` docs note that `/foo` can match `/foobar`.

## 10. Complete Java 17+ Program and In-Process HTTP Client Tests

The program **`HttpResponseOrderDemo.java`** starts an HTTP server on **127.0.0.1 with an ephemeral port**. It sends responses with status/headers/body in proper order, then uses `java.net.http.HttpClient` (supported on Java 17+) to verify them.

Endpoints:
- `GET /fixed`: status `200`, UTF-8 `Content-Type`, custom header, and fixed-length Vietnamese/emoji body.
- `GET /stream`: status `200`, `responseLength=0`, two-part chunked body.
- `POST /created`: status `201`, `Location`, and small JSON body. **The demo creates a static response**, without writing to a real database.
- `GET /empty`: status `204`, no body.
- `HEAD /fixed`: status `200`, `Content-Length` metadata `14`, no body.
- `PUT /fixed`: status `405`, `Allow: GET, HEAD`.
- `GET /missing`: status `404`, Vietnamese text.

Every response is verified with `expect/require` for status, headers, and body; if anything mismatches, the program throws `AssertionError` instead of printing fake success.

### 10.1. Full File HttpResponseOrderDemo.java

```java
import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class HttpResponseOrderDemo {
    private static final String TYPE = "text/plain; charset=utf-8";
    private static final String GREETING = "Xin chào 🌏";

    private static void sendText(HttpExchange ex,
                                 int status, String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set("Content-Type", TYPE);
        ex.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = ex.getResponseBody()) {
            out.write(bytes);
        }
    }

    private static void fixed(HttpExchange ex) throws IOException {
        try (ex) {
            Headers headers = ex.getResponseHeaders();
            if ("HEAD".equals(ex.getRequestMethod())) {
                headers.set("Content-Type", TYPE);
                headers.set("Content-Length", Integer.toString(
                        GREETING.getBytes(StandardCharsets.UTF_8).length));
                ex.sendResponseHeaders(200, -1);
            } else if ("GET".equals(ex.getRequestMethod())) {
                headers.set("X-Demo", "fixed");
                sendText(ex, 200, GREETING);
            } else {
                headers.set("Allow", "GET, HEAD");
                sendText(ex, 405, "Method Not Allowed");
            }
        }
    }

    private static void stream(HttpExchange ex) throws IOException {
        try (ex) {
            ex.getResponseHeaders().set("Content-Type", TYPE);
            ex.sendResponseHeaders(200, 0);
            try (OutputStream out = ex.getResponseBody()) {
                out.write("A\n".getBytes(StandardCharsets.UTF_8));
                out.write("B\n".getBytes(StandardCharsets.UTF_8));
            }
        }
    }

    private static void created(HttpExchange ex) throws IOException {
        try (ex) {
            if (!"POST".equals(ex.getRequestMethod())) {
                ex.getResponseHeaders().set("Allow", "POST");
                sendText(ex, 405, "Method Not Allowed");
                return;
            }
            byte[] bytes = "{\"id\":7}".getBytes(StandardCharsets.UTF_8);
            ex.getResponseHeaders().set(
                    "Content-Type", "application/json; charset=utf-8");
            ex.getResponseHeaders().set("Location", "/created/7");
            ex.sendResponseHeaders(201, bytes.length);
            try (OutputStream out = ex.getResponseBody()) {
                out.write(bytes);
            }
        }
    }

    private static void empty(HttpExchange ex) throws IOException {
        try (ex) {
            ex.sendResponseHeaders(204, -1);
        }
    }

    private static void notFound(HttpExchange ex) throws IOException {
        try (ex) {
            sendText(ex, 404, "Không tìm thấy");
        }
    }

    private static void require(boolean good, String label) {
        if (!good) throw new AssertionError(label);
    }

    private static HttpRequest get(URI uri) {
        return HttpRequest.newBuilder(uri).GET().build();
    }

    private static HttpResponse<String> call(
            HttpClient client, HttpRequest request) throws Exception {
        return client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        server.setExecutor(pool);
        server.createContext("/fixed", HttpResponseOrderDemo::fixed);
        server.createContext("/stream", HttpResponseOrderDemo::stream);
        server.createContext("/created", HttpResponseOrderDemo::created);
        server.createContext("/empty", HttpResponseOrderDemo::empty);
        server.createContext("/", HttpResponseOrderDemo::notFound);
        server.start();
        try {
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .build();
            URI base = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort());

            HttpResponse<String> fixed =
                    call(client, get(base.resolve("/fixed")));
            require(fixed.statusCode() == 200, "fixed status");
            require(GREETING.equals(fixed.body()), "fixed UTF-8 body");
            require(TYPE.equals(fixed.headers()
                    .firstValue("content-type").orElse("")), "fixed type");
            require("fixed".equals(fixed.headers()
                    .firstValue("x-demo").orElse("")), "fixed header");
            System.out.println("fixedStatus=" + fixed.statusCode());
            System.out.println("fixedBody=" + fixed.body());
            System.out.println("fixedByteLength="
                    + GREETING.getBytes(StandardCharsets.UTF_8).length);

            HttpResponse<String> stream =
                    call(client, get(base.resolve("/stream")));
            require(stream.statusCode() == 200, "stream status");
            require("A\nB\n".equals(stream.body()), "stream body");
            require("chunked".equalsIgnoreCase(stream.headers()
                    .firstValue("transfer-encoding").orElse("")),
                    "chunked HTTP 1.1");
            System.out.println("streamStatus=" + stream.statusCode());
            System.out.println("streamChunked=true");
            System.out.println("streamBody=" + stream.body().replace('\n', '|'));

            HttpRequest post = HttpRequest.newBuilder(
                    base.resolve("/created"))
                    .POST(HttpRequest.BodyPublishers.noBody()).build();
            HttpResponse<String> created = call(client, post);
            require(created.statusCode() == 201, "201");
            require("/created/7".equals(created.headers()
                    .firstValue("location").orElse("")), "location");
            require("{\"id\":7}".equals(created.body()), "json");
            System.out.println("createdStatus=" + created.statusCode());
            System.out.println("createdLocation="
                    + created.headers().firstValue("location").orElse(""));
            System.out.println("createdBody=" + created.body());

            HttpResponse<String> empty =
                    call(client, get(base.resolve("/empty")));
            require(empty.statusCode() == 204 && empty.body().isEmpty(),
                    "204 no body");
            System.out.println("emptyStatus=" + empty.statusCode());
            System.out.println("emptyBodyEmpty=" + empty.body().isEmpty());

            HttpRequest headRequest = HttpRequest.newBuilder(
                    base.resolve("/fixed"))
                    .method("HEAD", HttpRequest.BodyPublishers.noBody()).build();
            HttpResponse<String> head = call(client, headRequest);
            require(head.statusCode() == 200 && head.body().isEmpty(),
                    "HEAD no body");
            require(Integer.toString(
                    GREETING.getBytes(StandardCharsets.UTF_8).length)
                    .equals(head.headers()
                            .firstValue("content-length").orElse("")),
                    "HEAD Content-Length");
            System.out.println("headStatus=" + head.statusCode());
            System.out.println("headContentLength=" + head.headers()
                    .firstValue("content-length").orElse(""));
            System.out.println("headBodyEmpty=" + head.body().isEmpty());

            HttpRequest put = HttpRequest.newBuilder(base.resolve("/fixed"))
                    .PUT(HttpRequest.BodyPublishers.noBody()).build();
            HttpResponse<String> method = call(client, put);
            require(method.statusCode() == 405, "405");
            require("GET, HEAD".equals(method.headers()
                    .firstValue("allow").orElse("")), "Allow");
            System.out.println("methodStatus=" + method.statusCode());
            System.out.println("methodAllow="
                    + method.headers().firstValue("allow").orElse(""));

            HttpResponse<String> missing =
                    call(client, get(base.resolve("/missing")));
            require(missing.statusCode() == 404, "404");
            require("Không tìm thấy".equals(missing.body()), "404 text");
            System.out.println("missingStatus=" + missing.statusCode());
            System.out.println("missingBody=" + missing.body());
        } finally {
            server.stop(0);
            pool.shutdownNow();
        }
    }
}
```

**Design explanation:**
- `sendText()` prepares bytes and `Content-Type` before calling `sendResponseHeaders`; the helper is only invoked in the demo with **non-empty bodies**. If you extend it so bodies can be empty, explicitly pick `-1` or chunked `0` rather than treating `bytes.length == 0` as fixed zero.
- `fixed()` distinguishes HEAD/GET/other; HEAD sets `Content-Length` metadata without a body; disallowed methods return 405 with `Allow`.
- `stream()` selects chunked mode via `responseLength=0`, closing output to finish.
- `created()` returns 201 + `Location` before the body, without storing a real entity; it illustrates the response protocol only.
- `empty()` sends 204 + `-1` with no payload.
- `notFound()` returns 404 with UTF-8 text.
- `try (ex)` is valid in Java 17 because `HttpExchange` implements `AutoCloseable`.
- `HttpClient` in Java 17 **is not used directly in try-with-resources** because that API version does not yet implement `AutoCloseable`; the code keeps the client within the `try/finally` scope for loopback testing. Newer APIs have different lifecycle methods, while the example maintains Java 17 compatibility.
- `HttpClient.Version.HTTP_1_1` is chosen explicitly to inspect `Transfer-Encoding: chunked` over loopback. The client strips framing when returning the body; `streamBody=A|B|` simply formats newlines for display.
- `server.stop(0)` and `pool.shutdownNow()` in `finally` ensure the test does not leave listening ports and threads open after finishing.

### 10.2. Compile and Run Commands

Requires JDK **17 or later**; tested with `--release 17`:

```bash
javac --release 17 -encoding UTF-8 HttpResponseOrderDemo.java
java HttpResponseOrderDemo
```

No Maven, Gradle, Spring, or third-party libraries needed; uses only `jdk.httpserver` and `java.net.http`. The program opens an ephemeral port on loopback, runs client tests, and stops the server; no public port opening is needed.

### 10.3. Exact Verified Stdout

```text
fixedStatus=200
fixedBody=Xin chào 🌏
fixedByteLength=14
streamStatus=200
streamChunked=true
streamBody=A|B|
createdStatus=201
createdLocation=/created/7
createdBody={"id":7}
emptyStatus=204
emptyBodyEmpty=true
headStatus=200
headContentLength=14
headBodyEmpty=true
methodStatus=405
methodAllow=GET, HEAD
missingStatus=404
missingBody=Không tìm thấy
```

**Compiled with `javac --release 17` and verified on OpenJDK 24.** Stdout is the exact 18 lines above. Timing, random TCP ports, and automatic HTTP headers like `Date` are not printed so the output does not depend on them.

**Meaning of the assertions:**
1. `fixedStatus=200` and `fixedBody=...` prove status, content type, and UTF-8 body were read accurately.
2. `fixedByteLength=14` proves `byte[]` length must be used rather than counting Java `char`s.
3. `streamChunked=true` confirms the HTTP/1.1 server returns chunked encoding when calling `sendResponseHeaders(200, 0)`.
4. `createdStatus=201`, `createdLocation=/created/7`, `createdBody={"id":7}` prove the server sends metadata for the new resource before the JSON bytes.
5. `emptyStatus=204` and `emptyBodyEmpty=true` verify the no-body response.
6. `headStatus=200`, `headContentLength=14`, `headBodyEmpty=true` verify HEAD preserves GET metadata without sending content.
7. `methodStatus=405`, `methodAllow=GET, HEAD` verify method failures include `Allow`.
8. `missingStatus=404` and `missingBody=Không tìm thấy` verify negative responses contain valid UTF-8 text.

**Demo limitations:** this is an educational HTTP server without user authentication, TLS, request-body quotas, session management, production logging/metrics, or persistence. It handles bodyless requests and creates a simulated resource. Exposing it on a network requires full operational/gateway controls, request limits, and proper authentication.

## 11. Testing with curl and HTTP Tools

The program in section 10 opens a random port and immediately shuts down, so **you cannot manually run curl against that port after the program exits**. To inspect responses with curl, start a longer-lived server bound to localhost on a designated fixed port. The commands below are **samples** against a server running at `http://127.0.0.1:8080`, not executed output of the demo:

```bash
curl -i http://127.0.0.1:8080/fixed
curl -i http://127.0.0.1:8080/stream
curl -i -X POST http://127.0.0.1:8080/created
curl -i http://127.0.0.1:8080/empty
curl -I http://127.0.0.1:8080/fixed
curl -i -X PUT http://127.0.0.1:8080/fixed
curl -i http://127.0.0.1:8080/missing
```

`curl -i` displays response headers alongside the body, while `curl -I` sends HEAD and requests headers only. `-X POST` specifies POST; for real APIs with bodies, pass `--data` and an appropriate `Content-Type`. To inspect raw framing without decoding, use packet capture in an authorized test environment rather than relying on `HttpClient.BodyHandlers.ofString`, which handles transfer encoding transparently.

### 11.1. Minimum Test Matrix

| Case | Key Assertions |
| --- | --- |
| GET fixed UTF-8 | Status 200, correct `Content-Type`, accurate Unicode body, fixed byte length. |
| GET chunked | Status 200, `Transfer-Encoding: chunked` on HTTP/1.1, complete body upon close. |
| POST Created | Status 201, accurate `Location`, JSON `Content-Type`, valid body. |
| GET No Content | Status 204 and empty body. |
| HEAD | Status/headers matching GET, no body, `Content-Length` metadata if known. |
| Unsupported method | Status 405, `Allow` lists valid methods. |
| Unknown route | Status 404 and consistent error representation. |
| Fixed-length body too few bytes | Exchange fails/aborts rather than hanging indefinitely; verify in fault-injection tests. |
| Fixed-length body too many bytes | Write throws error and connection aborts per contract. |
| `sendResponseHeaders` twice | `IOException`/contract violation; handler does not attempt a fresh 500 after 200. |
| Header modified after commit | Client does not receive late-added headers. |
| Empty 200 body | Verify `-1` vs `0` choice yields intended framing/headers. |
| Oversized request body | 413 and resource cleanup, no unbounded `readAllBytes`. |
| Client disconnect | `IOException` cleaned up/logged, no thread leak. |
| Malformed input | 400 before commit, not 200 disguised with error JSON. |
| Multiple requests | Each request exchange closes, executor remains stable, keep-alive works when valid. |
| Concurrent requests | Never share `HttpExchange`; avoid response-state race conditions. |
| Retry/idempotency | POST does not double-create simply from client retries; use idempotency keys if business logic requires. |

This is a **test plan**, not a claim that all failure injections were run. The fixed/chunked/201/204/HEAD/405/404 cases are executed by the automated test program in section 10.

## 12. Common Mistakes

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Calling `getResponseBody()` before `sendResponseHeaders`. | Violates `HttpExchange` order. | Send status/headers first, then obtain stream. |
| Modifying `Content-Type` after `sendResponseHeaders`. | Headers seen by client may not reflect the change. | Set all headers before commit. |
| Calling `sendResponseHeaders` twice. | `IOException`; cannot change sent status. | An exchange commits its response only once. |
| Passing `text.length()` as fixed byte length. | Wrong for UTF-8 with Vietnamese/emoji; may abort connection. | Use `text.getBytes(UTF_8).length`. |
| Calling `sendResponseHeaders(200,0)` expecting an empty body. | JDK selects chunked mode. | Use `-1` for no body; `0` only when chunked is desired. |
| Declaring N bytes but writing only N-1. | `close()` throws `IOException`; response aborted. | Precompute bytes or use chunked `0`. |
| Setting a `Content-Length` conflicting with `responseLength`. | Mismatch/framing error. | For fixed bodies, generally let the API manage the header. |
| Forgetting `OutputStream.close()`. | Client may wait for chunk terminator; resource leak. | Try-with-resources on output and close exchange. |
| Sending a body for 204/304/HEAD. | Violates HTTP semantics. | Use `-1` and do not write. |
| Passing fixed length >0 for HEAD without writing bytes. | Violates contract; warning/abort depending on implementation. | Set metadata `Content-Length` and send `-1`. |
| Returning 405 without `Allow`. | Response lacks supported methods info. | `headers.set("Allow", "...")` before 405. |
| Setting 201 `Location` after writing body. | Client does not receive `Location`. | Set `Location` before `sendResponseHeaders`. |
| Only logging stack trace after 200 committed. | Cannot retract partial success signal. | Streaming protocols need error semantics; close/log/monitor. |
| Treating `HttpServer.createContext("/api")` as exact-match router. | `/apiSomething` may falsely match. | Validate path/URI; use explicit routing. |
| Reading request input with unbounded `readAllBytes()`. | DoS, heap exhaustion. | Bounded reading, timeouts, and quotas. |
| Putting `HttpClient` in try-with-resources when compiling Java 17. | Compile failure because `HttpClient` is not `AutoCloseable` in Java 17 API. | Use compatible lifecycle; check target JDK API. |
| Binding `0.0.0.0` in demos. | Exposes endpoint on network unintentionally. | Bind `127.0.0.1` in tests. |
| Forgetting to stop server / shut down executor. | Process/threads linger. | Shut down in `finally`/managed lifecycle. |
| Assuming "the JDK server" protects public traffic by itself. | Missing TLS, authentication, quotas, and metrics. | Use an appropriate gateway/framework for deployment. |

## 13. Advanced Cases

### 13.1. Streaming Large Files

If the body is a large file of known size `N`:
- Verify the file exists, permissions, and size.
- If using fixed-length `N > 0`, ensure **exactly N bytes** are written; if the file changes mid-transfer, the contract easily breaks.
- If length is uncertain or generated as a stream, consider `sendResponseHeaders(200, 0)` and write chunks with bounded memory.
- For zero-byte files, choose no-body semantics or content framing matching policy.
- Guard against path traversal, validate MIME types, download filenames, and header value injection.
- Close file input/output on all error paths and handle client disconnects.

**Do not solve file streaming by reading the entire file into RAM just to compute `Content-Length`** if the file is very large. Obtain file size from a trusted/stable source or use chunked transfer while managing file lifetime.

### 13.2. Streaming JSON/NDJSON

For a very large list of records:
- Prepare an appropriate `Content-Type` (`application/x-ndjson` if the contract uses NDJSON).
- Call `sendResponseHeaders(200, 0)`.
- Write each record as a complete JSON object followed by a newline.
- Do not hold all records in a `List`.
- Ensure each JSON line encodes UTF-8 cleanly; never concatenate unescaped raw input.
- If an error happens mid-stream, the client may already have received some records; establish a contract for **partial results**, transaction/idempotency, and how clients distinguish complete streams (e.g., an application end sentinel) if required.
- Do not expect to change status mid-stream after sending the first record.

**Chunked transfer encoding is an HTTP framing mechanism**, whereas NDJSON newlines are application framing; they are completely separate layers.

### 13.3. Compression and Content-Encoding

If the body is compressed:
- `Content-Encoding: gzip` is valid only when **the bytes are actually gzipped**.
- `Content-Length` (if fixed) must measure **compressed bytes**.
- If gzipping on-the-fly with unknown total bytes, use chunked mode for HTTP/1.1 and close `GZIPOutputStream` to emit its trailer before ending the body.
- `Vary: Accept-Encoding` is appropriate when the server selects compressed content based on request headers.
- Do not double-compress or send plaintext `Content-Length` for compressed bytes.

This is an extension design; the runnable program does not compress bodies in order to keep the focus on response ordering.

### 13.4. Conditional GET / ETag

Before commit:
1. Check `If-None-Match`/`If-Modified-Since` and cache policy.
2. If the representation is unchanged, return `304` with appropriate validators and **no body**.
3. If data changed, send `200` with `ETag`/`Content-Type` and body.
4. Ensure `ETag` is computed over the representation per application contract (if content varies by compression, language, or parameters, handle `Vary` properly).
5. Do not treat `304` as 200 with JSON `null`.

### 13.5. Custom Headers, Content-Disposition, and Redirects

When users supply filenames or redirect targets:
- Never place raw CR/LF into headers.
- For `Content-Disposition`, encode/escape filenames per HTTP header syntax (especially UTF-8/non-ASCII) and apply an allowlist.
- For `Location`, prevent arbitrary open redirects or URLs containing credentials.
- When multiple headers share a name, use `Headers.add` only if header semantics permit.
- Set security/cache headers before commit; never edit late.

### 13.6. External HTTP Clients and Reverse Proxies

The server may sit behind a reverse proxy:
- The proxy may buffer, chunk, or recompress bodies, or translate HTTP/1.1 ↔ HTTP/2.
- Clients may observe a different `Transfer-Encoding` than internal traffic even though the application streams correctly.
- Never use chunk boundaries as business records.
- Gateways may apply policies to status codes and headers; integration tests should run through the real proxy path.
- If the proxy terminates TLS, validate forwarded headers across an explicit trust boundary; never trust arbitrary client `X-Forwarded-*`.

## 14. Review Q&A

**Question 1. What are the three core ordered steps of `HttpExchange`?**

**Answer:** `getResponseHeaders().set(...)` → `sendResponseHeaders(status, length)` → `getResponseBody()` and `write(...)`; then close output/exchange.

**Question 2. Can you write the body first and decide the status afterward?**

**Answer:** No. `getResponseBody()` requires `sendResponseHeaders` to have been called. Status/headers must be determined before writing the body.

**Question 3. Does `sendResponseHeaders(200,0)` mean `Content-Length: 0`?**

**Answer:** No. With `HttpExchange`, it selects chunked transfer encoding for HTTP/1.1. For no body, use `-1`.

**Question 4. If a UTF-8 body contains emoji, can `String.length()` be passed as `responseLength`?**

**Answer:** No. `responseLength` is in bytes. Use `byte[] payload = text.getBytes(StandardCharsets.UTF_8)` and then `payload.length`. For example, `"Xin chào 🌏"` is 14 UTF-8 bytes.

**Question 5. What happens if you declare a 20-byte body but only write 14 bytes?**

**Answer:** Per the fixed-length output Javadoc, closing the stream can throw `IOException`, abort the exchange, and close the TCP connection.

**Question 6. Can you change `Content-Type` after calling `sendResponseHeaders`?**

**Answer:** You cannot rely on it being sent; headers are already committed. Set `Content-Type` before sending.

**Question 7. Should `HEAD` send a body?**

**Answer:** No. It may include `Content-Length` metadata matching the GET representation, but must use `sendResponseHeaders(200, -1)` and write no body.

**Question 8. Do `204` and `304` send a body?**

**Answer:** No. Use no-body mode; `304` uses cache validators appropriate for conditional requests.

**Question 9. What header should accompany `405`?**

**Answer:** `Allow` listing the methods supported by the target resource, set before `sendResponseHeaders(405, ...)`.

**Question 10. Why must `OutputStream` be closed after chunked streaming?**

**Answer:** Closing the stream terminates the response body; otherwise the client may wait indefinitely for more data and resources remain unreleased.

**Question 11. Does a Java `HttpServer` handler need to construct raw TCP protocol headers manually?**

**Answer:** No. The API manages the status line, HTTP headers, and `Content-Length`/chunk framing. The app supplies status/headers/bytes through the proper methods rather than writing raw `HTTP/1.1 200 OK` into the body.

**Question 12. How do `Headers.set` and `Headers.add` differ?**

**Answer:** `set` replaces all values for a header name with one value; `add` appends a value. Header semantics dictate which to use.

**Question 13. When a stream has committed 200 and the backend throws an `IOException`, can you send 500 instead?**

**Answer:** No. Already-sent status/headers cannot be retracted. Close/abort, log/monitor, and define a streaming error contract if needed.

**Question 14. Is `HttpExchange.close()` valid in try-with-resources on Java 17?**

**Answer:** Yes. `HttpExchange` implements `AutoCloseable` in the JDK 17 API. Closing the exchange closes both request input and response output.

**Question 15. Can Java 17 `HttpClient` be used in try-with-resources like `HttpExchange`?**

**Answer:** Not in the Java 17 API: `HttpClient` did not yet implement `AutoCloseable` for that target; avoid writing `try (HttpClient client = ...)` when compiling `--release 17`. Newer JDKs add lifecycle methods.

**Question 16. Does `createContext("/foo", handler)` match only `/foo`?**

**Answer:** Not necessarily. `HttpServer` uses prefix matching, so `/foobar` can match. Verify/restrict the path inside the handler.

**Question 17. What must be tested to trust a `201` response?**

**Answer:** Status 201, `Location` matching the actual resource, `Content-Type` and body if any, plus the corresponding business side effect; the demo only uses a static 201.

**Question 18. Why should a learning server not bind `0.0.0.0`?**

**Answer:** It can listen on external interfaces, exposing an endpoint without authentication/TLS/limits. Loopback `127.0.0.1` is appropriate for local testing.

## 15. Ordered Implementation Checklist

1. Validate HTTP method/URI, request headers, and bounded body, and authenticate/authorize before commit.
2. Determine the status code from business outcomes before sending.
3. Prepare `Content-Type`, cache/redirect/`Allow`, and appropriate security headers in `getResponseHeaders()`.
4. If fixed-length, encode text to bytes with an explicit charset and use `byte[].length`.
5. Call `sendResponseHeaders(status, length)` **once** before `getResponseBody()`.
6. Use `length > 0` for fixed N bytes; `length = 0` for chunked streaming; `length = -1` when sending no body.
7. Do not manually set a `Content-Length` that conflicts with the API; use metadata `Content-Length` only where HTTP semantics allow, such as `HEAD`.
8. Never send a body for `HEAD`, `204`, `304`, `205`, and other no-body status/method cases.
9. Write the exact N fixed-length bytes or close output to end chunked streaming.
10. Close `OutputStream` and `HttpExchange` in `finally`/try-with-resources; manage request input lifecycle properly.
11. If an error occurs before commit, select an appropriate error status/payload; if after commit, never send status/headers a second time.
12. Never log secrets/raw request bodies and never reflect untrusted header values.
13. Bound body bytes, duration, concurrency, and queues; never use unbounded `readAllBytes` on client input.
14. Check `HttpContext` prefix routing to avoid sensitive paths matching unintentionally.
15. For public traffic, configure TLS, authn/authz, rate limiting, metrics, graceful shutdown, and gateway protection.
16. Test fixed/chunked GET, 201, 204, HEAD, 405, 404, UTF-8 byte lengths, and error cases.
17. Behind a proxy or HTTP/2, test framing/headers end-to-end; never treat chunk boundaries as records.
18. Use current Java 17+ `jdk.httpserver` and `java.net.http` APIs; do not use legacy HTTP parsers or raw response writing.

## 16. Official Sources and Standards

- [Java SE 17 — HttpExchange](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): request/response ordering, `sendResponseHeaders`, fixed/chunked/no-body, closing exchange, byte count errors.
- [Java SE 25 — HttpExchange](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): confirms the response contract still applies on modern JDKs.
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): server creation, contexts/prefix matching, executor, start/stop.
- [Java SE 17 — HttpHandler](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandler.html): handling an `HttpExchange`.
- [Java SE 17 — Headers](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/Headers.html): `set`, `add`, `getFirst`, and case-insensitive header names.
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): client integration tests on Java 17.
- [Java SE 17 — HttpResponse](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.html): reading status, response headers, and body.
- [Java SE 17 — StandardCharsets](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html): `UTF_8` for determining bytes.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): `HEAD` method, 201/204/304/405 statuses, `Allow`/`Location`/`Content-Length` semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message framing, `Content-Length`, and chunked transfer encoding.
