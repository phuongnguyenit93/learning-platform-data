# Closing Streams, Bounding Content, and Stopping HttpServer in Java

## 1. Why Does Lifecycle Management Matter for a Lightweight HTTP Server?

`com.sun.net.httpserver.HttpServer` is a compact HTTP server built into the JDK's `jdk.httpserver` module. It is useful for embedded apps, simple control endpoints, internal tools, integration tests, or small servers with controlled requirements. Although the API is concise, HTTP handling is **not just** reading `getRequestBody()` and writing `getResponseBody()`.

A handler can return `200 OK` and still cause problems if it:

- Fails to close the response stream or forgets to end `HttpExchange`: connections and workers may never be released.
- Calls `InputStream.readAllBytes()` on an unbounded request: a client sending a huge body exhausts heap memory.
- Trusts `Content-Length` unconditionally: clients can send unknown-length bodies or chunked transfers.
- Passes `sendResponseHeaders(200, text.length())` for UTF-8: character count differs from **byte** count, breaking fixed-length responses.
- Mistakes `responseLength=0` for an empty body: in this API **`0` means chunked transfer**, not an empty response.
- Calls `server.stop(0)` while requests are running and expects all requests to complete.
- Calls only `server.stop(delay)` without shutting down an application-created `ExecutorService`.
- Attempts to call `server.start()` to restart a stopped instance: the lifecycle forbids it.
- Overlooks prefix path matching or lacks method, concurrency, timeout, and request-size limits.

> Core rule: **every request must be read with bounds, every response must terminate with proper framing, every exchange must be closed, and the entire server/executor must follow an explicit shutdown sequence.**

This lesson uses Java 17+ with **currently supported APIs**: `HttpServer`, `HttpHandler`, `HttpExchange`, `InputStream`/`OutputStream`, `ExecutorService`, and `java.net.http.HttpClient` for self-testing. Examples bind the HTTP server to `127.0.0.1` without opening public network services.

## 2. Resource Structure and Ownership

~~~text
HttpServer (listening socket, contexts)
    |
    +--- Executor / worker threads
    |       |
    |       +--- HttpHandler.handle(HttpExchange)
    |                    |
    |                    +--- Request headers
    |                    +--- Request InputStream
    |                    +--- Response headers
    |                    +--- Response OutputStream
    |                    |
    |                    +--- Exchange.close()
    |
    +--- HttpServer.stop(delay)
    |
    +--- ExecutorService.shutdown()
            |
            +--- awaitTermination(...)
            +--- shutdownNow() fallback when needed
~~~

Different objects have **different lifecycles**:

| Object | Created Where | Terminated How |
| --- | --- | --- |
| `HttpServer` | `HttpServer.create(...)` | `server.stop(delay)` |
| `HttpContext` | `server.createContext(...)` | Removed when server stops or via explicit `removeContext` |
| `HttpExchange` | Passed by server to `HttpHandler.handle` | `exchange.close()` in `finally` |
| Request `InputStream` | `exchange.getRequestBody()` | Closed when exchange finishes; consume appropriately |
| Response `OutputStream` | `exchange.getResponseBody()` | **Close after writing body**; `try-with-resources` is ideal |
| Custom `ExecutorService` | `Executors.newFixedThreadPool(...)` | `shutdown()`, `awaitTermination(...)`, optionally `shutdownNow()` |
| Client `HttpResponse` | `HttpClient.send(...)` | `BodyHandlers.ofString` reads whole body; streaming handlers must close client stream separately |

**Distinction:** `server.stop(delay)` stops the HTTP server, yet **does not replace** the lifecycle of a custom application-created executor or other handler resources such as JDBC connections or file streams. Always establish **who owns each resource and who is responsible for closing it**.

## 3. Proper Lifecycle of an HttpExchange

Handler pattern:

~~~java
@Override
public void handle(HttpExchange exchange) throws IOException {
    try {
        // Validate method, path, headers; read bounded request body.
        // Prepare response headers.
        // sendResponseHeaders(...) before writing response body.
        // Write body if present and close response output stream.
    } finally {
        exchange.close();
    }
}
~~~

This is an **illustrative skeleton**, not a complete method since the processing steps must be filled in. Per current Javadoc, `HttpExchange.close()` finishes the exchange by closing the request input and response output in order if not already closed.

### 3.1. Why Must the Response Body Stream Be Closed?

An HTTP response has an end. For fixed-length framing, the client expects **the exact byte count**; for chunked transfer, the stream must be closed to complete transmission. If a handler leaves `OutputStream` open:

- The client may wait forever for the body.
- The connection continues holding a socket.
- The worker handling the exchange may never be released properly.
- The server may struggle to shut down.
- Subsequent requests on the same keep-alive connection may not be processed properly.

Response writing pattern:

~~~java
byte[] body = message.getBytes(StandardCharsets.UTF_8);
exchange.getResponseHeaders().set(
        "Content-Type", "text/plain; charset=utf-8");
exchange.sendResponseHeaders(status, body.length);
try (OutputStream out = exchange.getResponseBody()) {
    out.write(body);
}
~~~

**Use only when `body.length > 0`**; the code above is a snippet assuming `message`, `status`, and `exchange`. For an empty body, use `-1` instead of `0` unless chunked framing is intentionally desired.

### 3.2. Must the Request Stream Be Fully Read?

`HttpExchange` Javadoc recommends consuming the entire request body before closing when connection reuse is truly needed. Closing `getResponseBody()` may also close the request `InputStream`. If request input was not fully read:

- Closing the request stream may read and discard **an implementation-defined number of remaining bytes**.
- The connection may become ineligible for reuse on the next exchange.
- Never assume `close()` always drains an arbitrarily huge client body.
- Especially when detecting an oversized request, **do not read endlessly just to keep keep-alive**. Return `413` and explicitly request closing the connection.

The balance: **valid requests** should be fully consumed per HTTP framing; **oversized requests** must stop in a controlled manner without sacrificing memory or CPU safety merely to reuse a connection.

### 3.3. Use `finally` So Exceptions Are Never Missed

~~~java
public void handle(HttpExchange exchange) throws IOException {
    try {
        // Handle a request.
    } finally {
        exchange.close();
    }
}
~~~

This is a snippet. `finally` still executes on early returns for disallowed methods or rejected requests. If the response output stream was closed via `try-with-resources`, `exchange.close()` acts as the final safety cleanup.

Never write:

~~~java
exchange.sendResponseHeaders(200, 5);
exchange.getResponseBody().write(
        "hello".getBytes(StandardCharsets.UTF_8));
// Wrong: forgot to close output/exchange.
~~~

This is an anti-pattern. On a tiny test request, the client might happen to read 5 bytes and look fine, yet the lifecycle is not guaranteed to be complete.

## 4. `sendResponseHeaders` and Response Byte Counts

Core API:

~~~java
exchange.sendResponseHeaders(int statusCode, long responseLength);
~~~

This is an illustrative call signature. How Java `HttpExchange` interprets it:

| `responseLength` | Meaning | When Used |
| --- | --- | --- |
| **> 0** | Fixed-length body; must write **exact byte count** | Pre-encoded response byte array / string |
| **= 0** | Uses **chunked transfer encoding**; arbitrary byte count | Streaming response of unknown upfront length |
| **<= -1** | **Send no response body** | Empty body or statuses/methods forbidding a body |

Newer JDK releases may declare convenience constants for empty/chunked, while **`0` and `-1` remain Java 17-compatible values** in the example.

### 4.1. Do Not Confuse `String.length()` with UTF-8 Byte Count

Wrong:

~~~java
String message = "Xin ch\u00E0o";
exchange.sendResponseHeaders(200, message.length());
// Wrong if using UTF-8: accented letters can occupy multiple bytes.
~~~

This snippet is intentionally wrong in the length parameter, not a complete pattern. Correct:

~~~java
String message = "Xin ch\u00E0o";
byte[] body = message.getBytes(StandardCharsets.UTF_8);
exchange.sendResponseHeaders(200, body.length);
try (OutputStream out = exchange.getResponseBody()) {
    out.write(body);
}
~~~

The string `"Xin chào"` has **8 Java characters** yet **9 UTF-8 bytes**. Depending on content, some Unicode code points require two UTF-16 code units as well; thus character counting via `String.length()` must never be used as an HTTP body byte length.

**Note:** the example's Java source uses escape `\u00E0` for `à`, so even tools saving source files with ASCII encoding compile the exact Unicode string. This is deliberate to keep byte-length tests consistent across environments.

### 4.2. Fixed Byte Count Must Be Written Exactly

If declaring a fixed response length of 5:

~~~java
exchange.sendResponseHeaders(200, 5);
try (OutputStream out = exchange.getResponseBody()) {
    out.write(new byte[] {1, 2, 3, 4, 5});
}
~~~

This is a snippet inside a valid handler; it succeeds because **5 bytes are written**. If 6 bytes are written, `write` can throw `IOException`. If only 4 bytes are written, `OutputStream.close()` can throw `IOException`; the exchange aborts and the TCP connection may be closed. Never catch that error and silently report success.

### 4.3. Why Is `0` Not "Empty Body"?

~~~java
exchange.sendResponseHeaders(200, 0);
~~~

Per Javadoc, `0` selects **chunked transfer**. If you truly want a response with no body:

~~~java
exchange.sendResponseHeaders(204, -1);
exchange.getResponseBody().close();
~~~

This is a snippet for `204 No Content`. `HEAD` also sends no body:

~~~java
exchange.sendResponseHeaders(200, -1);
exchange.getResponseBody().close();
~~~

In production, obey HTTP semantics for `HEAD` and statuses like `1xx`, `204`, and `304`; never send a body when forbidden. When implementing `HEAD` alongside `GET`, resource metadata headers should match the contract while no response body is sent. The main program illustrates `HEAD /status` returning `200` and body length `0`.

### 4.4. Streaming Responses of Unknown Length

If generating a large response incrementally:

~~~java
exchange.getResponseHeaders().set(
        "Content-Type", "application/octet-stream");
exchange.sendResponseHeaders(200, 0); // chunked
try (OutputStream out = exchange.getResponseBody()) {
    writeChunks(out); // Application-defined method.
}
~~~

This is a snippet; `writeChunks` is not a built-in JDK API. Because chunked allows an arbitrary byte count, you **still must impose total output caps**, timeouts, and cancellation per business rules to prevent infinite streams.

### 4.5. Headers Must Be Set Before Committing the Response

Correct pattern:

~~~java
exchange.getResponseHeaders().set(
        "Content-Type", "application/json; charset=utf-8");
exchange.getResponseHeaders().set("Cache-Control", "no-store");
exchange.sendResponseHeaders(200, length);
~~~

After `sendResponseHeaders(...)`, HTTP status/headers have been sent. Never continue modifying headers or try calling `sendResponseHeaders(500, ...)` a second time if an error occurs while writing the body. A response commits only once.

## 5. Bounding Request Bodies: Must Bound **Actual Bytes Read**

A common mistake:

~~~java
byte[] body = exchange.getRequestBody().readAllBytes();
if (body.length > MAX_BYTES) {
    // Too late: the huge body has already been allocated in RAM!
}
~~~

This code is unsuitable for untrusted requests. With large files/uploads/binary payloads, an attacker can force the app to allocate memory beyond its budget before checking the condition.

**Better approach:** read at most `MAX_BYTES + 1` bytes to distinguish:

- Input ends at or before `MAX_BYTES`: accept.
- Byte `MAX_BYTES + 1` is read: request is too large; return `413 Content Too Large` (older name "Payload Too Large" still appears in logs/clients), and close the connection if not fully consumed.

### 5.1. Bounded Reading Helper and Overflow Detection

~~~java
record LimitedBody(byte[] data, boolean tooLarge) {}

static LimitedBody readBounded(InputStream input, int limit)
        throws IOException {
    ByteArrayOutputStream bytes = new ByteArrayOutputStream();
    byte[] buffer = new byte[8];
    while (true) {
        int take = Math.min(
                buffer.length, limit + 1 - bytes.size());
        int n = input.read(buffer, 0, take);
        if (n == -1) {
            return new LimitedBody(bytes.toByteArray(), false);
        }
        bytes.write(buffer, 0, n);
        if (bytes.size() > limit) {
            return new LimitedBody(new byte[0], true);
        }
    }
}
~~~

This helper is taken from the full program. It assumes `0 <= limit < Integer.MAX_VALUE` so `limit + 1` does not overflow and `InputStream` obeys normal contracts. In real projects, validate the limit and use `long` counters if data larger than `int` max can arrive.

**Characteristics:**

- Memory held for buffered data never exceeds **`limit + 1` bytes**, aside from buffer and `ByteArrayOutputStream` overhead.
- The method stops before EOF as soon as an overflowing byte is seen.
- A request without `Content-Length` is still bounded by actual bytes.
- Because the body is handled as bytes, characters/UTF-16 units are never confused with bytes.
- Returns `tooLarge` rather than passing truncated invalid bytes into business processing.

If the workload involves valid large file uploads, do not hold the entire body in `ByteArrayOutputStream`: stream to a temporary file/object store with a byte counter and checksum, aborting if the max is exceeded. When an upload fails, clean up the temp file and never pass incomplete content to main processing.

### 5.2. Content-Length Is Only an Early Check

A client may send:

~~~text
Content-Length: 40
~~~

If the endpoint limit is 32 bytes, the server can reject it **before reading** the body. However, never write only:

~~~java
long size = Long.parseLong(
        exchange.getRequestHeaders().getFirst("Content-Length"));
if (size <= 32) {
    processBodyWithoutCounting(); // Wrong: trusting header as sole source.
}
~~~

This is an anti-pattern; `processBodyWithoutCounting` is an illustrative name, not an existing API. Because:

- HTTP/1.1 supports **unknown-length** request bodies using `Transfer-Encoding: chunked`.
- `Content-Length` may be omitted.
- A gateway/proxy may transform framing along the path.
- Never build a custom HTTP parser for conflicting headers; that belongs to the HTTP implementation/gateway.
- At the server API layer, **always count actual bytes read** from `getRequestBody()` to enforce the application's max body size.

The demo checks `Content-Length` if present to return 413 early, yet **still calls `readBounded` regardless of headers** for requests passing the early check.

### 5.3. Handling Oversized Bodies and Keep-Alive

When byte 33 is detected (with max 32):

~~~java
exchange.getResponseHeaders().set("Connection", "close");
respond(exchange, 413, "request too large");
return;
~~~

This is a handler snippet. `Connection: close` is set **before** `sendResponseHeaders`. This signals not to reuse the connection when the request body remains unconsumed.

Understand the nuances accurately:

- `Connection: close` expresses intent to close the connection after the exchange; it is an application/JDK choice, not a replacement for network timeouts.
- Javadoc states that closing an unread input stream may **discard some additional bytes**, without promising to drain the whole stream.
- If a client sends body bytes very slowly, **a byte cap does not enforce a timeout**, so socket/read deadlines, reverse proxies, or a production-grade server are needed.
- When a client is actively pushing a large body, an early 413 response can cause a client-side connection close/reset; integration tests should account for this rather than assuming the client always receives a full error body.
- Never drain an unbounded body just to keep keep-alive alive.

### 5.4. Limits Beyond Body Bytes

Bounding the body is only part of abuse prevention:

| Limit | Risk If Ignored | Mitigation |
| --- | --- | --- |
| Request body bytes | Memory/IO DoS | Count every byte; stop when exceeding max |
| Header count/size | Header abuse | Reverse proxy/framework/runtime limits |
| URL path/query length | Routing/log memory abuse | Gateway / URL validation |
| Request duration | Slowloris / held connections | Socket/proxy read timeouts and deadlines |
| Concurrent requests | Thread pool exhaustion | Concurrency caps, bounded work queues, backpressure |
| Response bytes | Infinite data streaming | Precompute/cap output bytes or bounded stream |
| Decompressed bytes | Compression bombs | Bound **decompressed** bytes if `Content-Encoding` accepted |
| JSON/XML nesting | CPU/memory parsing spikes | Parser depth/element count limits |
| Temp upload storage | Disk exhaustion | Quotas, cleanup, file sizes, and timeouts |
| Client idle timeout | Connections hogging sockets | Front HTTP proxy/runtime settings |

`HttpServer` is a small server; in public/high-traffic environments, you normally need a reverse proxy/API gateway and an HTTP stack with explicit quotas, timeouts, TLS, header limits, and observability. Never advertise it as a complete production server merely because `readBounded` is present.

## 6. Closing Streams Properly for Each Response Type

### 6.1. Success with Fixed-Length Body

~~~java
static void respond(
        HttpExchange exchange, int status, String message)
        throws IOException {
    byte[] body = message.getBytes(StandardCharsets.UTF_8);
    exchange.getResponseHeaders().set(
            "Content-Type", "text/plain; charset=utf-8");
    exchange.sendResponseHeaders(
            status, body.length == 0 ? -1 : body.length);
    try (OutputStream out = exchange.getResponseBody()) {
        out.write(body);
    }
}
~~~

This is a complete response-stream helper: fixed length if body > 0, no body if empty. The main demo adds a 128-byte max response check and `Cache-Control: no-store`.

### 6.2. Early Return for Disallowed Method

~~~java
if (!"POST".equals(exchange.getRequestMethod())) {
    exchange.getResponseHeaders().set("Allow", "POST");
    respond(exchange, 405, "use POST");
    return;
}
~~~

Include `Allow` on 405 to advertise supported methods. The handler's `finally { exchange.close(); }` still runs after `return`.

### 6.3. Early Return for Oversized Body

~~~java
if (request.tooLarge()) {
    exchange.getResponseHeaders().set(
            "Connection", "close");
    respond(exchange, 413, "request too large");
    return;
}
~~~

Close the exchange so request/response streams are not held open. Never pass a truncated body into a parser.

### 6.4. No-Body Response with HEAD

~~~java
if ("HEAD".equals(exchange.getRequestMethod())) {
    exchange.sendResponseHeaders(200, -1);
    exchange.getResponseBody().close();
    return;
}
~~~

This snippet sits in a handler with `finally { exchange.close(); }`. Sends the right status without writing a body. Never use `sendResponseHeaders(200, 0)` when you actually want no body: `0` selects chunked mode in this API.

## 7. Exception Handling: Before and After Sending Response Headers

Inside a handler, error handling has two phases:

1. **Before calling `sendResponseHeaders`**: you can send an error response such as 400/405/413/500 if safe and the parser is not corrupted.
2. **After calling `sendResponseHeaders`**: status/headers are already committed. If writing output fails, **you cannot switch to another 500 response on the same exchange**; log the failure, close the exchange, and let the client see an incomplete response/closed connection.

One management pattern:

~~~java
boolean committed = false;
try {
    validateRequest(exchange);
    byte[] body = buildResponseBytes(exchange);
    exchange.sendResponseHeaders(200, body.length);
    committed = true;
    try (OutputStream out = exchange.getResponseBody()) {
        out.write(body);
    }
} catch (IOException failure) {
    // Already committed? Close exchange, log safely, do not resend headers.
    // Not yet committed? May attempt an error response if connection is usable.
    throw failure;
} finally {
    exchange.close();
}
~~~

This is an **illustrative snippet**, not standalone source; `validateRequest`/`buildResponseBytes` are application helpers, and `committed` must be integrated into a concrete error policy. The demo keeps logic small using `try/finally` and returning errors before commit. In production, classify client aborts, malformed requests, timeouts, and internal errors for proper logging; never log full requests containing confidential data.

**Especially:** `OutputStream.close()` can throw `IOException` if fixed-length byte counts mismatch. Never catch that exception and pretend the client received the response cleanly.

## 8. Complete Java 17+ Example: Bounded POST, 413, HEAD, and Shutdown

### 8.1. Test Objectives

Program `HttpServerLifecycleDemo.java`:

- Creates an `HttpServer` on `127.0.0.1` with port `0` so the OS picks a free port; listens on loopback only.
- Registers `/echo` accepting `POST`, bounded at **32 bytes**.
- If `Content-Length` is present and exceeds max, returns `413` early with `Connection: close`.
- If the body has unknown length / chunked encoding, still counts actual bytes via `readBounded`.
- Returns `accepted bytes=N` in UTF-8 with an exact byte `Content-Length`.
- Returns `405` and `Allow: POST` for other methods; enforces exact path so `/echo/extra` receives 404 despite prefix context matching.
- Adds `/status` supporting `GET` returning `200/ready` and `HEAD` returning 200 with an empty body.
- Uses a separate `ExecutorService`, calls `server.stop(1)`, `workers.shutdown()`, and `awaitTermination`.
- Proves the same `HttpServer` instance **cannot be restarted** after `stop`.
- Test client uses `java.net.http.HttpClient` over HTTP/1.1 with request timeouts, targeting loopback only.

**Limitations:** The example uses a 32-byte input cap and 128-byte response cap purely for easy testing. These are not recommended limits for all APIs. The code has no TLS/authentication/public endpoints and is not a production HTTP application framework.

### 8.2. Full File `HttpServerLifecycleDemo.java`

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class HttpServerLifecycleDemo {
    private static final int MAX_REQUEST_BYTES = 32;
    private static final int MAX_RESPONSE_BYTES = 128;

    record LimitedBody(byte[] data, boolean tooLarge) {}

    static LimitedBody readBounded(InputStream input, int limit)
            throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        byte[] buffer = new byte[8];
        while (true) {
            int take = Math.min(
                    buffer.length, limit + 1 - bytes.size());
            int n = input.read(buffer, 0, take);
            if (n == -1) {
                return new LimitedBody(bytes.toByteArray(), false);
            }
            bytes.write(buffer, 0, n);
            if (bytes.size() > limit) {
                return new LimitedBody(new byte[0], true);
            }
        }
    }

    static void respond(
            HttpExchange exchange, int status, String message)
            throws IOException {
        byte[] body = message.getBytes(StandardCharsets.UTF_8);
        if (body.length > MAX_RESPONSE_BYTES) {
            throw new IOException("Response too large");
        }
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        exchange.getResponseHeaders().set(
                "Cache-Control", "no-store");
        exchange.sendResponseHeaders(
                status, body.length == 0 ? -1 : body.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(body);
        }
    }

    static final class EchoHandler implements HttpHandler {
        @Override
        public void handle(HttpExchange exchange) throws IOException {
            try {
                if (!"/echo".equals(
                        exchange.getRequestURI().getPath())) {
                    respond(exchange, 404, "not found");
                    return;
                }
                if (!"POST".equals(exchange.getRequestMethod())) {
                    exchange.getResponseHeaders().set(
                            "Allow", "POST");
                    respond(exchange, 405, "use POST");
                    return;
                }

                String declared = exchange.getRequestHeaders()
                        .getFirst("Content-Length");
                if (declared != null) {
                    long length;
                    try {
                        length = Long.parseLong(declared);
                    } catch (NumberFormatException malformed) {
                        exchange.getResponseHeaders().set(
                                "Connection", "close");
                        respond(exchange, 400,
                                "invalid content length");
                        return;
                    }
                    if (length < 0) {
                        exchange.getResponseHeaders().set(
                                "Connection", "close");
                        respond(exchange, 400,
                                "invalid content length");
                        return;
                    }
                    if (length > MAX_REQUEST_BYTES) {
                        exchange.getResponseHeaders().set(
                                "Connection", "close");
                        respond(exchange, 413,
                                "request too large");
                        return;
                    }
                }

                LimitedBody request = readBounded(
                        exchange.getRequestBody(),
                        MAX_REQUEST_BYTES);
                if (request.tooLarge()) {
                    exchange.getResponseHeaders().set(
                            "Connection", "close");
                    respond(exchange, 413, "request too large");
                    return;
                }

                respond(exchange, 200,
                        "accepted bytes=" + request.data().length);
            } finally {
                exchange.close();
            }
        }
    }

    static final class StatusHandler implements HttpHandler {
        @Override
        public void handle(HttpExchange exchange) throws IOException {
            try {
                String method = exchange.getRequestMethod();
                if ("HEAD".equals(method)) {
                    exchange.sendResponseHeaders(200, -1);
                    exchange.getResponseBody().close();
                } else if ("GET".equals(method)) {
                    respond(exchange, 200, "ready");
                } else {
                    exchange.getResponseHeaders().set(
                            "Allow", "GET, HEAD");
                    respond(exchange, 405,
                            "unsupported method");
                }
            } finally {
                exchange.close();
            }
        }
    }

    static HttpResponse<String> send(
            HttpClient client, HttpRequest request)
            throws Exception {
        return client.send(request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 16);
        ExecutorService workers =
                Executors.newFixedThreadPool(4);
        server.setExecutor(workers);
        server.createContext("/echo", new EchoHandler());
        server.createContext("/status", new StatusHandler());
        server.start();
        boolean stopped = false;

        try {
            String base = "http://127.0.0.1:"
                    + server.getAddress().getPort();
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(3)).build();

            byte[] utf8 = "Xin ch\u00E0o".getBytes(
                    StandardCharsets.UTF_8);
            HttpResponse<String> ok = send(client,
                    HttpRequest.newBuilder(
                            URI.create(base + "/echo"))
                    .timeout(Duration.ofSeconds(5))
                    .POST(HttpRequest.BodyPublishers.ofByteArray(utf8))
                    .build());
            System.out.println(
                    "UTF-8 POST status: " + ok.statusCode());
            System.out.println(
                    "UTF-8 POST body: " + ok.body());
            System.out.println("UTF-8 counted as bytes: "
                    + ok.body().equals(
                            "accepted bytes=" + utf8.length));

            HttpResponse<String> full = send(client,
                    HttpRequest.newBuilder(
                            URI.create(base + "/echo"))
                    .timeout(Duration.ofSeconds(5))
                    .POST(HttpRequest.BodyPublishers.ofByteArray(
                            new byte[MAX_REQUEST_BYTES]))
                    .build());
            System.out.println(
                    "Exactly-at-limit status: "
                    + full.statusCode());
            System.out.println(
                    "Exactly-at-limit body: " + full.body());

            HttpResponse<String> tooLarge = send(client,
                    HttpRequest.newBuilder(
                            URI.create(base + "/echo"))
                    .timeout(Duration.ofSeconds(5))
                    .POST(HttpRequest.BodyPublishers.ofByteArray(
                            new byte[MAX_REQUEST_BYTES + 8]))
                    .build());
            System.out.println(
                    "Oversize fixed POST status: "
                    + tooLarge.statusCode());

            HttpResponse<String> chunked = send(client,
                    HttpRequest.newBuilder(
                            URI.create(base + "/echo"))
                    .timeout(Duration.ofSeconds(5))
                    .POST(HttpRequest.BodyPublishers.ofInputStream(() ->
                            new ByteArrayInputStream(
                                    new byte[MAX_REQUEST_BYTES + 8])))
                    .build());
            System.out.println(
                    "Oversize unknown-length POST status: "
                    + chunked.statusCode());

            HttpResponse<String> badMethod = send(client,
                    HttpRequest.newBuilder(
                            URI.create(base + "/echo"))
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build());
            System.out.println(
                    "Wrong method status: " + badMethod.statusCode());
            System.out.println(
                    "Wrong method Allow: "
                    + badMethod.headers().firstValue("Allow")
                            .orElse("?"));

            HttpResponse<String> badPath = send(client,
                    HttpRequest.newBuilder(
                            URI.create(base + "/echo/extra"))
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build());
            System.out.println(
                    "Prefix-matched bad path status: "
                    + badPath.statusCode());

            HttpResponse<String> health = send(client,
                    HttpRequest.newBuilder(
                            URI.create(base + "/status"))
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build());
            System.out.println(
                    "Health GET status/body: "
                    + health.statusCode() + "/" + health.body());

            HttpResponse<String> head = send(client,
                    HttpRequest.newBuilder(
                            URI.create(base + "/status"))
                    .timeout(Duration.ofSeconds(5))
                    .method("HEAD", HttpRequest.BodyPublishers.noBody())
                    .build());
            System.out.println(
                    "Health HEAD status/body length: "
                    + head.statusCode() + "/" + head.body().length());

            server.stop(1);
            stopped = true;
            workers.shutdown();
            boolean ended = workers.awaitTermination(
                    3, TimeUnit.SECONDS);
            System.out.println(
                    "Executor terminated: " + ended);

            boolean restartRejected = false;
            try {
                server.start();
            } catch (IllegalStateException expected) {
                restartRejected = true;
            }
            System.out.println(
                    "Restart same server rejected: " + restartRejected);
        } finally {
            if (!stopped) {
                server.stop(0);
            }
            workers.shutdownNow();
        }
    }
}
~~~

### 8.3. Compiling and Running

Save the code to `HttpServerLifecycleDemo.java`. Module `jdk.httpserver` is officially exported by the JDK. Java 17-compatible compile/run:

~~~sh
javac --release 17 --add-modules jdk.httpserver HttpServerLifecycleDemo.java
java --add-modules jdk.httpserver HttpServerLifecycleDemo
~~~

**Exact stdout**, run on JDK 24 with the Unicode escape for `à`:

~~~text
UTF-8 POST status: 200
UTF-8 POST body: accepted bytes=9
UTF-8 counted as bytes: true
Exactly-at-limit status: 200
Exactly-at-limit body: accepted bytes=32
Oversize fixed POST status: 413
Oversize unknown-length POST status: 413
Wrong method status: 405
Wrong method Allow: POST
Prefix-matched bad path status: 404
Health GET status/body: 200/ready
Health HEAD status/body length: 200/0
Executor terminated: true
Restart same server rejected: true
~~~

### 8.4. Why Do These Tests Matter?

**UTF-8 POST:** `"Xin chào"` has 9 UTF-8 bytes, so the server returns `accepted bytes=9`. This verifies **byte counting**, not Java character count or HTTP header length.

**Exactly-at-limit:** a 32-byte body is accepted, while 40 bytes is rejected. Depending on business rules, clearly specify whether **"max 32"** includes 32 itself; the demo uses `<= 32`.

**Oversize fixed vs. unknown-length:** `BodyPublishers.ofByteArray` sends a request whose size the client knows; `BodyPublishers.ofInputStream` does not declare size upfront and typically uses chunked transfer over HTTP/1.1. Both are caught by the **actual byte count**, without relying solely on `Content-Length`.

**405 and Allow:** `GET` is disallowed at `/echo`, returning 405 and `Allow: POST`.

**Prefix-matched bad path:** `HttpServer.createContext("/echo", handler)` matches by path prefix; `/echo/extra` can reach the same handler. The demo checks the exact path itself and returns 404 instead of treating every prefix as a valid endpoint.

**GET/HEAD health:** GET returns body `ready`; HEAD returns status 200 with body length 0, matching HEAD semantics.

**Stop and executor:** `stop(1)` stops the server after requests finish or the timeout expires; `workers.shutdown()` and `awaitTermination` shut down the separate worker pool. Afterward, `server.start()` on the stopped instance is rejected.

### 8.5. What the Program Does NOT Guarantee

- No TLS, authentication, authorization, reverse proxy, or production request logging.
- No server-side read timeout/socket deadline at the HTTP stack layer; the client timeout in tests protects only the **test client**.
- Does not bound concurrent work queue size with a bounded `ThreadPoolExecutor`; `newFixedThreadPool` still uses a queue that can grow under heavy load.
- Does not validate payloads against JSON/XML/schemas; only counts bytes.
- Does not support all HTTP methods or `Content-Encoding` schemes.
- Does not handle valid very-large uploads via streaming-to-disk.
- Does not claim every client will always observe the 413 error body if the server closes the connection early.

For public environments, use a gateway/proxy or server framework with explicit connection, header, body, timeout, and concurrency limits. This demo serves to teach the basic API in a verifiable way.

## 9. What Exactly Does `stop(int delay)` Do?

`HttpServer.stop(int delay)` Javadoc specifies:

1. Closes the listening socket; **no new exchanges are accepted**.
2. Waits for current exchange handlers to finish, **or** up to roughly `delay` seconds, whichever happens first.
3. Then closes open TCP connections, the background server thread exits, and the method returns.
4. A stopped instance **cannot be reused with `start()`**.

`delay` is in **seconds**, not milliseconds. `delay < 0` throws `IllegalArgumentException`.

| Call | Intended Behavior | Risk If Misunderstood |
| --- | --- | --- |
| `server.stop(0)` | Stops immediately without waiting for exchanges | Can cut off in-flight requests |
| `server.stop(2)` | Waits up to about 2 seconds for active exchanges | Does not guarantee slow requests finish |
| `server.stop(10)` | Waits up to about 10 seconds | Blocks the thread calling `stop` for up to that duration |
| `server.stop(-1)` | Invalid | Throws `IllegalArgumentException` |
| `server.start()` after `stop` | Cannot restart | Create a new instance if needed |

**Do not call `stop` inside individual handlers.** Run `stop` in a lifecycle controller, shutdown hook, or authenticated admin path after transitioning the system to draining and blocking admission if needed.

### 9.1. `stop(delay)` Is Not Full-Application Draining

The server can wait for current handlers, yet a handler may have launched work outside the HTTP exchange scope, such as an async database task or queue job. Those tasks must be managed with their own lifecycles. Once `delay` expires, active TCP connections may be closed **even if business tasks have not finished**.

If a handler ignores cancellation or blocks indefinitely on database/file I/O, `stop` returning **does not mean** all tasks finished safely. Deadlines, cancellation, transaction boundaries, and idempotency are still needed.

### 9.2. Why Stop the Server Before Shutting Down the Executor?

Typical order:

~~~java
server.stop(5);
workers.shutdown();
if (!workers.awaitTermination(10, TimeUnit.SECONDS)) {
    workers.shutdownNow();
}
~~~

This snippet sits in a lifecycle method with `server` and `workers`, declaring `throws InterruptedException` or handling interrupts explicitly. Stop the listener first, give running handlers time to finish, then stop accepting new tasks in the pool and clean up the pool.

Never call `workers.shutdownNow()` before `server.stop(delay)` expecting active responses to finish normally: interrupts can abort requests depending on the handler. If the app wants to proactively stop receiving **new requests** before calling `stop`, pair a readiness/draining flag with HTTP routing or a load balancer.

### 9.3. Illustrative Shutdown Hook

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    server.stop(5);
    workers.shutdown();
    try {
        if (!workers.awaitTermination(10, TimeUnit.SECONDS)) {
            workers.shutdownNow();
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        workers.shutdownNow();
    }
}, "http-shutdown"));
~~~

This snippet assumes `server` and `workers` have been created; avoid registering multiple hooks managing the same resources. In real systems, shutdown hooks must be **idempotent**, avoid acquiring locks held by request handlers, and respect the orchestration platform's grace-period budget. If a container kills the process right after its deadline, the hook is not guaranteed to finish.

## 10. Second Example: Proving `stop(2)` Waits for an Active Handler

`HttpServerStopDelayDemo.java` uses `CountDownLatch` to coordinate a waiting handler:

1. The client starts `GET /slow`.
2. The handler signals entry and **waits** on a latch.
3. The main thread calls `server.stop(2)` from another thread.
4. The test verifies `stop` has **not returned yet** while the handler is still blocked.
5. Release the latch; the handler returns `200/done` and closes the response/exchange.
6. `stop` finishes, and then the executor terminates.

This is an **explicitly synchronized integration test**, avoiding arbitrary sleeps to guess whether the handler is truly running.

### 10.1. File `HttpServerStopDelayDemo.java`

~~~java
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.HttpExchange;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class HttpServerStopDelayDemo {
    public static void main(String[] args) throws Exception {
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        CountDownLatch stopCalled = new CountDownLatch(1);
        CountDownLatch stopReturned = new CountDownLatch(1);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 8);
        ExecutorService workers =
                Executors.newFixedThreadPool(2);
        server.setExecutor(workers);
        server.createContext("/slow", exchange -> {
            try {
                entered.countDown();
                try {
                    if (!release.await(5, TimeUnit.SECONDS)) {
                        exchange.sendResponseHeaders(503, -1);
                        return;
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IOException(
                            "Handler interrupted", interrupted);
                }
                byte[] body = "done".getBytes(StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(200, body.length);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } finally {
                exchange.close();
            }
        });
        server.start();

        Thread stopper = null;
        try {
            HttpClient client = HttpClient.newHttpClient();
            HttpRequest request = HttpRequest.newBuilder(URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort() + "/slow"))
                    .timeout(Duration.ofSeconds(4))
                    .GET()
                    .build();
            CompletableFuture<HttpResponse<String>> pending =
                    client.sendAsync(request,
                            HttpResponse.BodyHandlers.ofString());

            boolean active = entered.await(3, TimeUnit.SECONDS);
            if (!active) {
                throw new IOException("Handler did not start");
            }
            System.out.println(
                    "Handler active before stop: " + active);

            stopper = new Thread(() -> {
                stopCalled.countDown();
                try {
                    server.stop(2);
                } finally {
                    stopReturned.countDown();
                }
            }, "http-stop");
            stopper.start();
            if (!stopCalled.await(2, TimeUnit.SECONDS)) {
                throw new IOException("stop did not begin");
            }
            boolean early =
                    stopReturned.await(100, TimeUnit.MILLISECONDS);
            System.out.println(
                    "Stop returned while handler blocked: " + early);

            release.countDown();
            HttpResponse<String> reply =
                    pending.get(3, TimeUnit.SECONDS);
            System.out.println(
                    "In-flight response: "
                    + reply.statusCode() + "/" + reply.body());

            boolean ended =
                    stopReturned.await(3, TimeUnit.SECONDS);
            System.out.println("Stop completed: " + ended);
            stopper.join(3000);
            workers.shutdown();
            System.out.println(
                    "Executor terminated: "
                    + workers.awaitTermination(3, TimeUnit.SECONDS));
        } finally {
            release.countDown();
            server.stop(0);
            if (stopper != null) {
                stopper.join(3000);
            }
            workers.shutdownNow();
        }
    }
}
~~~

### 10.2. Compilation and Output

Save as `HttpServerStopDelayDemo.java`:

~~~sh
javac --release 17 --add-modules jdk.httpserver HttpServerStopDelayDemo.java
java --add-modules jdk.httpserver HttpServerStopDelayDemo
~~~

**Exact stdout** in the JDK 24 test:

~~~text
Handler active before stop: true
Stop returned while handler blocked: false
In-flight response: 200/done
Stop completed: true
Executor terminated: true
~~~

**Analysis:** `stop` does not return immediately while an active handler exists; after the handler releases and closes the exchange, `stop` completes. The test waits 100 ms to observe the blocked state; on an unusually stalled machine, thread scheduling might alter timing, so production CI should use generous time budgets and assert lifecycles via synchronization/controlled schedulers if strict flakiness immunity is desired. Do not treat 100 ms itself as part of the `stop` specification.

### 10.3. What If the Handler Runs Longer Than `delay`?

Per API, after roughly `delay` seconds, `stop` closes remaining open connections even if handlers have not completed on their own. The client may observe an incomplete response or I/O error depending on timing.

**Never simulate this by hanging indefinitely** in production. Tests should use latches/timeouts and strict cleanup. For payment/queue/job operations, transactions and idempotency dictate recovery after a closed connection, rather than expecting the socket to remain open.

## 11. Thread Pool, Backlog, and Saturation

When calling:

~~~java
HttpServer server = HttpServer.create(
        new InetSocketAddress("127.0.0.1", 0), 16);
ExecutorService workers = Executors.newFixedThreadPool(4);
server.setExecutor(workers);
~~~

- Parameter `16` is a socket **backlog hint**, not max requests/connections or a handler queue limit.
- `setExecutor` must be called **before `start()`**.
- `newFixedThreadPool(4)` bounds concurrent worker threads, but the executor's default task queue can grow **unboundedly**; it is not a request-flood protection policy.
- If no executor is set, `HttpServer` uses its default implementation, which per Javadoc may run work on the thread created by `start()`; never assume high parallel throughput by default.
- `stop(delay)` does not automatically release a custom executor's resources.

For servers facing heavy request volume, choose explicit concurrency bounds. For instance, you can use `ThreadPoolExecutor` with a bounded queue and rejection policy, checking how `HttpServer` handles `RejectedExecutionException` and never assuming task rejection automatically sends a proper HTTP `503`. Public-facing products should place observable, controllable admission/load-shedding in a gateway or server framework.

### 11.1. Bounded Body Reads Can Still Let Slow Clients Hold Threads

A byte cap alone does not enforce a deadline. A client sending 1 byte every 30 seconds stays under the cap while tying up a worker indefinitely. Systems need:

- Real read/idle timeouts at the network/HTTP stack or reverse proxy layer.
- End-to-end request deadlines.
- Caps on concurrent sockets/handlers.
- Bounded queues and cancellation/backpressure.
- Client authentication and quotas when applicable.
- Policies to close connections on early-rejected requests.

Do not treat `HttpClient.Builder.connectTimeout` in the **test client** as protecting the server from other slow HTTP clients.

## 12. HTTP Error Statuses and Response Streams

| Situation | Usable HTTP Status | Handling |
| --- | --- | --- |
| Valid request | `200` or `201` per business logic | Write exact bytes, close output/exchange |
| No body to return | `204` or matching method | `sendResponseHeaders(status, -1)` |
| Wrong method | `405` | Set `Allow`, respond, close |
| Path does not exist | `404` | Enforce exact path when context matches prefixes |
| Invalid body-size header | `400` | Never manually parse untrusted framing |
| Request body too large | `413` | Stop reading indefinitely; consider `Connection: close` |
| Handler errors before response commit | `500` | Send bounded error body if connection usable |
| Server draining / overloaded | `503` | Admission policy, retry hint if appropriate |
| Read timeout | `408` where server detects it appropriately | Socket/timeouts; avoid writing errors onto broken connections |

Note that `413` is named "Content Too Large" in current HTTP Semantics; older docs still use "Payload Too Large". Status code `413` is unchanged. `Connection: close` is helpful when abandoning a request body, though the client may still hit a connection reset depending on timing.

## 13. Tests Needed for Production Handlers

| Test | Setup | Expectation |
| --- | --- | --- |
| Empty body | POST 0 bytes | Valid if allowed by contract; response does not confuse `0` |
| Body at exact limit | 32/32 bytes | 200 and full processing |
| Body 1 byte over | 33/32 bytes | 413 |
| Large body with `Content-Length` | POST 40 bytes | 413 before or during read |
| Large unknown-length body | Chunked POST 40 bytes | 413 caught by byte counter |
| UTF-8 body | `"Xin chào"` | Counts **9 bytes**, not 8 characters |
| UTF-8 response | Accented text | Fixed `Content-Length` = encoded byte length |
| Wrong method | `GET /echo` | 405, `Allow: POST` |
| Bad path | `/echo/extra` | 404 if endpoint allows exact path only |
| HEAD | `/status` | 200, empty body |
| Empty response | 204 | `sendResponseHeaders(204, -1)` |
| Chunked response | Unknown upfront response length | `sendResponseHeaders(200, 0)` and close stream |
| Fixed-length too few | Write fewer bytes than declared | `IOException`/abort; never report false success |
| Fixed-length too many | Write excess bytes | `IOException`/abort |
| Handler throws before commit | Processing failure | Return 5xx if feasible, close exchange |
| Handler throws after commit | I/O failure while writing body | Close connection; never resend headers |
| Output not closed | Handler intentionally omits close (isolated test) | Detect resource leak / client hang |
| Large body + keep-alive | Reject early | Do not drain endlessly; close connection per policy |
| Slow client | Sends very slowly | Timeouts/concurrency budgets protect server |
| High concurrency | Exceeds worker pool | Bounded admission/queuing, no OOM |
| Stop with no active exchange | `stop(0)` | Returns once stopped |
| Stop with short exchange | `stop(2)` | Exchange finishes, stop completes |
| Stop with slow exchange | Exceeds delay | Active connections may be closed |
| Custom executor | Server stopped | Custom executor shut down separately |
| Restart server | `start` after `stop` | `IllegalStateException` |
| Double shutdown hook | Two stop signals | Idempotent controller, no deadlock |
| Port conflict | Bind occupied port | Handle `BindException` |
| No public bind | Bind loopback | Unreachable from external interfaces |

To prevent flaky tests, use port `0`, loopback `127.0.0.1`, latches, request timeouts, and `finally` cleanup. Never rely on a fixed port that another process might occupy.

## 14. Common Mistakes and Fixes

| Mistake | Consequence | Correct Practice |
| --- | --- | --- |
| `getRequestBody().readAllBytes()` on untrusted input | Memory exhaustion | `readBounded` or streaming with byte counter |
| Checking `Content-Length` only | Misses chunked/unknown-length | Count actual bytes read |
| Using `String.length()` as response length | Wrong `Content-Length` with UTF-8 | `getBytes(UTF_8).length` |
| `sendResponseHeaders(..., 0)` to send empty | Triggers chunked encoding | Use `-1` for no body |
| Writing different byte count than fixed length | `IOException`/abort, client errors | Write exact byte count |
| Not closing response output | Client hangs, resource leak | `try-with-resources` |
| Forgetting `exchange.close()` on early return | Connections/resources retained | `try/finally` |
| Closing unread request expecting keep-alive | Connection may become unusable | Consume valid bodies; actively close on oversize |
| Draining entire oversized request to reuse socket | DoS / worker held hostage | Stop at `max+1` and close connection |
| Not checking method | Endpoint acts outside contract | 405 + `Allow` |
| Creating `/echo` context assuming exact path | `/echo/extra` also matches | Check `getRequestURI().getPath()` |
| Calling `getResponseBody` and writing before `sendResponseHeaders` | Violates API sequence | Call `sendResponseHeaders` first |
| Trying to send 500 after committing 200 | Invalid second response | Log, abort/close exchange |
| Calling `server.stop(0)` expecting to wait for requests | Cuts off connections early | `stop(delay > 0)` in shutdown plan |
| Assuming `delay` is milliseconds | Wrong shutdown timing | `delay` is in **seconds** |
| Calling `stop` without shutting down custom executor | Process keeps worker threads alive | `shutdown + awaitTermination` |
| Calling `start` on a stopped server | `IllegalStateException` | Create a new `HttpServer` instance |
| Treating fixed thread pool as a bounded queue | Queue can grow endlessly | Bounded admission/queue framework |
| Thinking byte max blocks Slowloris | Tiny slow client holds thread | Read/idle timeouts, proxy, cancellation |
| Binding `0.0.0.0` in demos | Exposes endpoint on LAN | Bind loopback for learning/tests |
| No TLS/auth when public-facing | Data leak / missing identity | HTTPS/proxy/authorization |
| Not closing client-side streaming body | Leaks client connection | Close client response stream if `BodyHandlers.ofInputStream` |
| Ignoring `InterruptedException` during shutdown | Disregards cancellation | Restore interrupt, `shutdownNow` fallback |

## 15. Self-Check Questions

**Question 1.** Why must the response `OutputStream` be closed?

**Answer:** To terminate the HTTP response/exchange with proper framing and release resources; with chunked encoding, closing also signals body completion.

**Question 2.** What is the role of `HttpExchange.close()`?

**Answer:** Ends the exchange and closes request input and response output if not yet closed. Placing it in `finally` covers both early returns and exceptions.

**Question 3.** Why shouldn't large requests call `readAllBytes`?

**Answer:** It allocates and tries to read the entire request before checking the max; attackers can exhaust memory.

**Question 4.** Why isn't checking `Content-Length` alone sufficient?

**Answer:** Because requests may omit `Content-Length` or use chunked/unknown-length transfer; you must count actual bytes from the request stream.

**Question 5.** What does reading byte `MAX + 1` accomplish?

**Answer:** Distinguishes a body of exactly `MAX` bytes (valid) from one exceeding `MAX`, without reading unboundedly.

**Question 6.** When a request is oversized, should you drain endlessly to keep keep-alive?

**Answer:** No. Stop reading, return 413 if feasible, set `Connection: close` per policy, and close the exchange.

**Question 7.** What does `sendResponseHeaders(200, 0)` mean?

**Answer:** Chunked transfer, **not** an empty body.

**Question 8.** What should you pass to send an empty body?

**Answer:** `-1` (a value `<= -1`) for no response body, then close response/exchange.

**Question 9.** Why does `"Xin chào"` require writing 9 bytes despite having 8 characters?

**Answer:** UTF-8 uses multiple bytes for `à`. Fixed-length HTTP bodies require encoded byte count, not `String.length()`.

**Question 10.** If `sendResponseHeaders(200, ...)` already ran and writing output fails, can you send 500?

**Answer:** You should not. Status/headers are already committed; handle the error, close/abort the exchange, and log safely.

**Question 11.** What does `stop(2)` wait for and for how long?

**Answer:** Waits for current exchanges to finish or about 2 seconds, whichever comes first; then closes TCP connections and stops the server.

**Question 12.** Does `stop(0)` guarantee graceful completion?

**Answer:** No. It stops immediately and can interrupt running requests.

**Question 13.** Can `HttpServer` be restarted after `stop`?

**Answer:** No. A new instance must be created.

**Question 14.** Does `server.stop(5)` shut down an `Executors.newFixedThreadPool` you created?

**Answer:** Do not rely on it. The application must call `shutdown`/`awaitTermination` on its own pool.

**Question 15.** Why is `newFixedThreadPool(4)` insufficient to block request floods?

**Answer:** It caps concurrent worker threads, while its queue can grow without bound; bounded queues/admission and upstream rate limits are needed.

**Question 16.** Why does testing `/echo/extra` get 404 even though `/echo` is registered?

**Answer:** Because default context routing is prefix-based; the demo handler checks exact path and returns 404.

**Question 17.** Can `HttpServer` be exposed publicly with no extra protective layers?

**Answer:** Do not do so. TLS/auth, quotas, header/body limits, timeouts, safe logging, concurrency management, and production evaluation are needed.

**Question 18.** Does `HttpClient.connectTimeout` in tests protect the server against slow HTTP clients?

**Answer:** No. That is only the test client's timeout; the server needs network-stack/proxy read and idle timeout policies.

**Question 19.** Why doesn't `stop(delay)` replace transaction cancellation?

**Answer:** Because server `stop` manages listeners, exchanges, and TCP sockets; business tasks, database transactions, and async jobs have separate lifecycles.

**Question 20.** When is a handler considered safely finished?

**Answer:** When the request was read/validated within budget, the response was written with exact framing and closed, the exchange terminated, and no dangling side effects remain (or they are handed off per transaction/idempotency policy).

**Summary:** With `com.sun.net.httpserver.HttpServer`, put `exchange.close()` in `finally`, close `getResponseBody()` (even when sending no body), read requests up to `MAX + 1` bytes instead of `readAllBytes`, and count actual bytes rather than trusting `Content-Length` alone. `sendResponseHeaders` uses **> 0** for fixed bytes, **0** for chunked, and **-1** for no-body; for UTF-8 use `getBytes(UTF_8).length`. When stopping, `stop(delay)` waits for current exchanges up to `delay` **seconds**, the server cannot be restarted, and custom executors must be shut down separately. Combine byte caps with concurrency, timeout, and network/security limits when deploying beyond testing environments.

### Current Official References

- [Oracle Java SE 27 — HttpExchange](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): request/response streams, framing lengths, close semantics.
- [Oracle Java SE 26 — HttpServer](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): `start`, `setExecutor`, `stop(delay)`, context prefix matching.
- [Oracle Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): Java 17 compatibility and lifecycle.
- [Oracle Java SE 17 — HttpExchange](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): `sendResponseHeaders`, closing request/response streams.
- [Oracle Java SE 17 — HttpHandler](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandler.html): `handle(HttpExchange)`.
- [Oracle Java SE 17 — ExecutorService](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): shutdown/awaitTermination/cancellation.
- [Oracle Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): test client with timeouts.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, `HEAD`, `413 Content Too Large`, status codes.
