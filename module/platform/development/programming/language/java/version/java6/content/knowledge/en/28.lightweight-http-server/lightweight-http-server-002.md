# HttpHandler, HttpExchange, and Context Routing in Java HTTP Server

**`com.sun.net.httpserver.HttpServer`** is a lightweight HTTP server provided by the JDK in the **`jdk.httpserver`** module. It is suitable for creating internal endpoints, webhook demos, health checks, embedded applications, development utilities, and integration tests without needing Spring, a Servlet container, or an external web framework.

To use it properly, you need to understand three core types:

- **`HttpServer`** opens sockets, accepts connections, manages **`HttpContext`** registrations, and dispatches HTTP requests to the corresponding handler. It provides APIs such as `create(...)`, `createContext(...)`, `setExecutor(...)`, `start()`, and `stop(...)`.
- **`HttpHandler`** is a functional interface with a single method `handle(HttpExchange exchange)`. You write the logic to handle a routed request, such as checking the method, reading input, and sending the result.
- **`HttpExchange`** is one **request/response** processing session: it holds the HTTP method, URI, request headers/body, response headers/body, and response status. The handler must send the response in the proper order and **close streams/exchange** to release resources.

**`HttpContext`** links a **registered path** to an `HttpHandler`, while also holding `Filter`, `Authenticator`, and context attributes configuration. When multiple contexts exist, the server **selects the context whose path is the longest prefix matching the request path**. In the default JDK 17–26 API, matching is **literal, case-sensitive, does not automatically normalize or URL-decode**, and **does not consider the HTTP method or query string**. Therefore, adding route `"/api"` may accidentally catch `"/api2"`; in many cases you should register `"/api/"` and explicitly check exact paths when needed.

This lesson belongs to the **Lightweight HTTP Server** group. The APIs and techniques presented remain applicable in **Java 17+ and JDK 26**; outdated knowledge is not recommended. There are **two standalone Java 17+ programs**: one server with six contexts and 16 real HTTP checks via `HttpClient` over **loopback**, and another checking **filters, chunked/no-body responses, and `removeContext`** with 6 assertions. Both compile with `javac --release 17` and run on JDK 24 without external libraries.

## 1. Scope of jdk.httpserver

`jdk.httpserver` is a **JDK-specific** module, but package `com.sun.net.httpserver` is a **publicly exported** API from the module, **not** an internal `sun.*` package requiring `--add-exports`. A package name starting with `com.sun` **does not automatically mean** "internal unsupported API".

Key classes/interfaces:

| API | Role | Practical Usage |
| --- | --- | --- |
| `HttpServer` | HTTP server and context router. | Create server, bind, start, stop, add/remove contexts. |
| `HttpHandler` | Handles one request. | `handle(HttpExchange)` as a lambda/method reference. |
| `HttpExchange` | Request + response for one invocation. | Method, URI, headers, body, status, and stream lifecycle. |
| `HttpContext` | Path → handler mapping and route config. | `getPath()`, `getHandler()`, `getFilters()`, `setAuthenticator()`. |
| `Headers` | Case-insensitive collection of header names. | Request headers read-only; response headers writable. |
| `Filter` | Pre/post-handler processing. | Request logging/metadata/input validation per policy. |
| `Authenticator` | Per-context authentication mechanism. | Must be configured explicitly; **no built-in automatic auth**. |
| `HttpsServer` | Server supporting HTTPS. | Requires `HttpsConfigurator` and trusted TLS config. |

**Clear limitation:** Oracle describes this server as a **minimal HTTP server**, primarily intended for development, testing, debugging, and simple use cases. It **does not replace** the full security, traffic protection, TLS termination, quotas, metrics, reverse proxying, and operations of a production web stack. Do not expose a localhost HTTP demo directly to the Internet.

## 2. Creating HttpServer and Registering HttpContext

Basic syntax:

```java
HttpServer server = HttpServer.create(
        new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);

server.createContext("/health", exchange -> {
    // Handle HTTP exchange here.
});

server.start();
```

This is an **illustrative code snippet**; a complete application must handle `IOException`, close the exchange, and call `stop` upon completion. The runnable program in section 8 does this in full.

### 2.1. InetSocketAddress and Port 0

- `InetAddress.getLoopbackAddress()` binds to loopback, restricting incoming connections to the local machine; suitable for tests.
- Port `0` asks the OS to pick an available port, avoiding hardcoded `8080` conflicts in CI.
- `server.getAddress().getPort()` returns the actual bound port.
- If you want others on a LAN to connect, you must intentionally select the appropriate interface/address and add security/network policies; do not bind wildcard by habit in demos.
- `HttpServer.create(InetSocketAddress addr, int backlog)` binds immediately; the no-arg `create()` overload creates an unbound server that must call `bind(...)` before starting.

In this lesson's tests, the client uses `http://localhost:<port>` with the OS-assigned port and makes no external network requests. The server is stopped in `finally`.

### 2.2. Backlog Is Not Thread Count

The `backlog` parameter relates to the number of TCP connections waiting to be accepted in the kernel/socket queue. It is **not** the number of HTTP handlers that can run concurrently, the maximum number of requests, or a request-body size limit.

`backlog <= 0` lets the provider/JDK use an appropriate system default. Actual concurrency also depends on the `Executor` and resource limits. A server without request size or connection count limits can exhaust resources even with a small backlog.

### 2.3. createContext Returns HttpContext

```java
HttpContext context = server.createContext(
        "/api/items/", new ItemHandler());
```

This snippet is only valid when `ItemHandler` implements `HttpHandler` and `server` exists. `HttpContext` is the route registration; you can call `context.getPath()`, `getHandler()`, `getFilters()`, `setAuthenticator(...)`, or attach context-level configuration attributes.

Do not create two contexts with the same **path string** on one server: `createContext` can throw `IllegalArgumentException` if the path is already registered. Context paths must start with `"/"`; do not include query strings as part of the registration path.

## 3. Context Selection Rule: Longest Literal Prefix

This is the most important aspect of built-in routing in JDK 17–26.

Suppose the server registers:

```java
server.createContext("/", rootHandler);
server.createContext("/api/", apiHandler);
server.createContext("/api/items/", itemsHandler);
server.createContext("/hello", helloHandler);
```

**Each request is dispatched only to the context whose path is the longest literal prefix matching the request URI path.** With the paths above:

| Request path | Selected context | Explanation |
| --- | --- | --- |
| `/api/items/42` | `/api/items/` | Longer than `/api/` and `/`. |
| `/api/items/` | `/api/items/` | Exact path match. |
| `/api/items` | `/api/` | Missing trailing `/` so does not match `/api/items/`. |
| `/api/ping` | `/api/` | Path starts with `/api/`. |
| `/api2` | `/` | `/api/` does not match `/api2`. |
| `/hello` | `/hello` | Exact path match. |
| `/helloworld` | `/hello` | **This is a string prefix match**, even though it is not the segment `hello`. |
| `/HELLO` | `/` | Context matching is case-sensitive. |
| `/unknown` | `/` | Catch-all root context. |

**Important:** `"/hello"` matches `"/helloworld"` because it is a **string prefix** comparison, not "path segment matching". If you only want to handle `/hello`, **the handler must check the exact path** and return 404 for `/helloworld`.

Similarly, `createContext("/api")` can match `/api2` and `/apix`. When you want a delimited branch, use `"/api/"`, or check the exact root `"/api"` inside the handler.

### 3.1. Query Strings Are Not Part of the Context Path

The request:

```text
GET /api/items/42?lang=vi HTTP/1.1
```

is routed based on **`/api/items/42`**; the query `lang=vi` does not affect context matching. Inside the handler:

```java
URI uri = exchange.getRequestURI();
String path = uri.getRawPath();
String query = uri.getRawQuery();
```

Requires `import java.net.URI` and an `exchange` variable. `getRawQuery()` can return `null` if there is no `?`.

**Do not call `URI.toString()` and then `startsWith("/api/")`**, because the URI string may include scheme/authority/query or encoded data.

### 3.2. Context Router Does Not Match HTTP Method

The same context `"/api/items/"` can receive `GET`, `POST`, `PUT`, `DELETE`, `HEAD`, etc. The built-in router **does not automatically create method-based endpoints**. In your handler you must check:

```java
if (!"GET".equals(exchange.getRequestMethod())) {
    exchange.getResponseHeaders().set("Allow", "GET");
    // Send status 405 and close response.
}
```

`405 Method Not Allowed` is appropriate when the resource/route exists but the method is unsupported. The `Allow` header should list allowed methods. Distinguish `404 Not Found` (invalid route), `400 Bad Request` (bad input), and `413 Content Too Large` (request payload exceeds policy).

For `HEAD`, `OPTIONS`, and `204 No Content`, the application must implement specific HTTP semantics; `HttpServer` does not turn a GET handler into a full REST framework.

### 3.3. Encoded Path and Decoded Path

Per the Javadoc, `HttpServer` matches paths **literally, without converting to/from encoded forms**. The `URI` from `exchange.getRequestURI()` provides:

- `getRawPath()`: keeps percent-encoded representation, e.g., `"/api/items/%34%32"`.
- `getPath()`: decoded path, e.g., `"/api/items/42"`.
- `getRawQuery()` and `getQuery()`: corresponding query accessors.

The test program verifies that `GET /api/items/%34%32` returns the suffix **`%34%32`** when the handler uses `getRawPath()`. If an application needs to decode route parameters, it must define the exact encoding and **re-validate input after decoding**; avoid double-decoding, encoded slashes/dot-segments, path traversal, or misidentifying filenames.

**Do not use `getPath()` to reconstruct a resource's security identity if a proxy/router/handler matches raw paths under different rules.** A path can have multiple encoded forms that are equivalent or non-equivalent across layers; your canonicalization policy must be consistent.

### 3.4. "/" Means Catch-All

If you register `server.createContext("/", fallback)`, every path that does not match a more specific context goes to the fallback handler; it will no longer receive the server's built-in 404 when nothing matches.

If there is **no** root catch-all and a request matches no context, `HttpServer` automatically returns HTTP 404. The second program in section 9 verifies this after removing the only context for `/stream`.

## 4. HttpHandler.handle(HttpExchange): One Request, One Response

`HttpHandler` is a functional interface:

```java
@FunctionalInterface
public interface HttpHandler {
    void handle(HttpExchange exchange) throws IOException;
}
```

This is an **illustrative** signature, not a standalone Java file. It can be implemented as:

```java
server.createContext("/health", exchange -> {
    try (exchange) {
        byte[] body = "ok".getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(200, body.length);
        try (var out = exchange.getResponseBody()) {
            out.write(body);
        }
    }
});
```

This snippet needs `server`, imports, and checked-exception handling in its enclosing method context. `HttpExchange` implements `AutoCloseable`, so `try (exchange)` (Java 9+ syntax) ensures the exchange is closed.

### 4.1. What Steps Should a Handler Perform?

Typically:

1. Read `exchange.getRequestMethod()` and `exchange.getRequestURI()`.
2. Validate route/method and perform appropriate authentication/authorization.
3. Read `exchange.getRequestHeaders()` as needed; trust content-type, credentials, or host/IP only after validating against policy.
4. Read `exchange.getRequestBody()` if the route accepts a body, with a clear **size limit** and charset/format.
5. Choose the status code and build the response body bytes.
6. Set headers in `exchange.getResponseHeaders()` **before** sending the status.
7. Call `sendResponseHeaders(status, responseLength)` **exactly once**.
8. Write the exact number of bytes to `getResponseBody()`.
9. Close the output stream, input stream, and exchange even on error.

If a handler throws an exception without sending a response or closing the exchange, the client may experience a connection reset or hanging request; do not assume `HttpHandler` has a global error handler that safely returns JSON/500 like a framework.

### 4.2. Headers Are Case-Insensitive but Not Inherently Trusted

`exchange.getRequestHeaders()` returns a **read-only** header collection, while `exchange.getResponseHeaders()` is mutable. `Headers` treats **header names case-insensitively**. Keys may have multiple values, so never assume a header always has only one value or is always valid.

Example:

```java
String contentType =
        exchange.getRequestHeaders().getFirst("Content-Type");
String userAgent =
        exchange.getRequestHeaders().getFirst("User-Agent");
exchange.getResponseHeaders().set(
        "Content-Type", "text/plain; charset=utf-8");
exchange.getResponseHeaders().set("X-Content-Type-Options", "nosniff");
```

This is a snippet. `getFirst` returns `null` if the header is absent; do not parse raw headers directly into trusted state. Never echo raw user-supplied header values into an HTML page without output encoding.

## 5. HttpExchange: Request Data and Response Lifecycle

One `HttpExchange` owns **one HTTP request and one HTTP response**. Methods:

| Method | Meaning | Notes |
| --- | --- | --- |
| `getRequestMethod()` | HTTP method string. | Handler must validate the method. |
| `getRequestURI()` | `java.net.URI`. | Distinguish raw/decoded path, query. |
| `getRequestHeaders()` | Request headers, read-only. | Do not trust user input. |
| `getRequestBody()` | Body `InputStream`. | Read with bounds; close properly. |
| `getResponseHeaders()` | Response headers, writable. | Set before `sendResponseHeaders`. |
| `sendResponseHeaders(int,long)` | Sends HTTP status + headers, sets body framing. | Must be called before `getResponseBody`. |
| `getResponseBody()` | `OutputStream` for sending the body. | Close stream to finish the exchange. |
| `getResponseCode()` | Configured status, or -1 if not yet set. | Useful in filters/loggers. |
| `getHttpContext()` | Selected context. | Has `getPath`, `getAttributes`. |
| `getLocalAddress()` | Local server address for the request. | Does not replace route/host validation. |
| `getRemoteAddress()` | Peer socket address. | Behind a proxy this may be the proxy, not the real user. |
| `getProtocol()` | HTTP protocol string. | Do not assume HTTP/2. |
| `getAttribute(name)` / `setAttribute` | Exchange-associated metadata. | JDK 26 changes attribute scoping; see section 11. |
| `getPrincipal()` | Principal if context has an Authenticator. | May be null if unauthenticated. |
| `close()` | Ends both request/response streams. | Call at end of lifetime. |

### 5.1. Response Headers Must Precede the Body

Wrong order:

```java
// WRONG: sendResponseHeaders has not been called yet.
exchange.getResponseBody().write(bytes);
exchange.sendResponseHeaders(200, bytes.length);
```

Correct:

```java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
exchange.getResponseHeaders().set(
        "Content-Type", "text/plain; charset=utf-8");
exchange.sendResponseHeaders(200, bytes.length);
try (var output = exchange.getResponseBody()) {
    output.write(bytes);
}
```

Use this snippet only when `bytes.length > 0`, because **length 0 means chunked**, not "empty response body" on `HttpExchange`. For an empty body, use `-1`. See section 6 and the second program.

### 5.2. Do Not Use String.length() Instead of Byte Count

For the text `"Xin chào 😀"`, the number of Java UTF-16 code units and the number of UTF-8 bytes are **different**. When using fixed length:

```java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
exchange.sendResponseHeaders(200, bytes.length);
output.write(bytes);
```

If `sendResponseHeaders` receives `text.length()` while the output writes `text.getBytes(UTF_8)`, you may send **more bytes than declared**, causing an `IOException` and closing the connection.

### 5.3. Request Input Streams Must Also Be Handled

`getRequestBody()` returns an `InputStream`; reading large inputs without a bound easily leads to memory exhaustion:

```java
// This is a fragment; MAX_BYTES is defined by the application.
byte[] data;
try (var input = exchange.getRequestBody()) {
    data = input.readNBytes(MAX_BYTES + 1);
}
if (data.length > MAX_BYTES) {
    // Return 413; do not parse/echo large payloads.
}
```

`readNBytes(MAX+1)` is a bounded-read technique for small bodies. Real production systems also need max header/body bytes, timeouts, rate limits, and a streaming parser for large bodies. Closing the stream before reading the full request may prevent HTTP keep-alive connection reuse; that is preferable to reading unbounded data in a demo.

## 6. sendResponseHeaders: >0, 0, and -1 Are Not the Same

This is a **very easy-to-miswrite rule** of `HttpExchange`:

| `responseLength` | Meaning on Java 17+ | What the Application Must Do |
| --- | --- | --- |
| `> 0` | **Fixed length**, exact to the byte. | Write the **exact** number of bytes declared. |
| `0` | **Chunked transfer encoding**, indeterminate length. | May write multiple chunks; close output to finish. |
| `-1` or less | **Send no response body**. | Do not write bytes; still close the exchange. |

**JDK 26** also adds the constants `HttpExchange.RSPBODY_CHUNKED` and `HttpExchange.RSPBODY_EMPTY` to clarify the `0` and `-1` states. Because the demo compiles with `javac --release 17`, the program **uses literal `0` and `-1`**, not the newer constants absent in Java 17's API.

### 6.1. Fixed-Length

```java
byte[] data = "Chào 😀".getBytes(StandardCharsets.UTF_8);
exchange.sendResponseHeaders(200, data.length);
try (var out = exchange.getResponseBody()) {
    out.write(data);
}
```

You must write the **exact** number of bytes. Writing too few may cause `close` to throw `IOException`; writing too many causes `write` to throw `IOException`. Both cases can abort the exchange.

### 6.2. Chunked

```java
exchange.sendResponseHeaders(200, 0);
try (var out = exchange.getResponseBody()) {
    out.write("part-1".getBytes(StandardCharsets.UTF_8));
    out.write("+part-2".getBytes(StandardCharsets.UTF_8));
}
```

On JDK HTTP/1.1 server, the client sees the body `part-1+part-2`, which may be transmitted with the `Transfer-Encoding: chunked` header. **Do not** pass `responseLength` `0` assuming "no body".

### 6.3. No Body

```java
exchange.sendResponseHeaders(204, -1);
exchange.getResponseBody().close();
```

`204 No Content` has no response body; explicitly choose `-1`. `HEAD` and `304 Not Modified` also have specific HTTP body rules; for these statuses, follow the proper semantics rather than trying to write a payload assuming the client will ignore it.

## 7. Complete Minimal Router on Localhost

The first program creates a server and registers six contexts:

| Context path | Handler | Purpose |
| --- | --- | --- |
| `/health` | `health` | GET health status; query does not change route. |
| `/hello` | `hello` | GET with UTF-8, checks exact path. |
| `/api/` | `api` | GET for general API branch. |
| `/api/items/` | `items` | GET simulated list/ID, inspects raw path and raw query. |
| `/api/echo` | `echo` | POST accepting up to 64 bytes and echoing text. |
| `/` | `fallback` | 404 for all other routes. |

`HttpServerRoutesDemo` also uses `java.net.http.HttpClient` to **send real HTTP requests** to the server it just started. It requires no second terminal, no hardcoded port, and no Internet access.

### 7.1. Source: HttpServerRoutesDemo.java

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetAddress;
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

public final class HttpServerRoutesDemo {
    private static final int MAX_ECHO_BYTES = 64;

    private static void respond(HttpExchange exchange, int code, String text)
            throws IOException {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type",
                "text/plain; charset=utf-8");
        exchange.getResponseHeaders().set("X-Content-Type-Options", "nosniff");
        exchange.sendResponseHeaders(code, bytes.length == 0 ? -1 : bytes.length);
        try (var out = exchange.getResponseBody()) {
            if (bytes.length != 0) out.write(bytes);
        }
    }

    private static boolean requireMethod(HttpExchange exchange, String method)
            throws IOException {
        if (method.equals(exchange.getRequestMethod())) return true;
        exchange.getResponseHeaders().set("Allow", method);
        respond(exchange, 405, "method-not-allowed");
        return false;
    }

    private static void health(HttpExchange exchange) throws IOException {
        try (exchange) {
            if (!"/health".equals(exchange.getRequestURI().getRawPath())) {
                respond(exchange, 404, "not-found");
            } else if (requireMethod(exchange, "GET")) {
                respond(exchange, 200, "ok");
            }
        }
    }

    private static void hello(HttpExchange exchange) throws IOException {
        try (exchange) {
            if (!"/hello".equals(exchange.getRequestURI().getRawPath())) {
                respond(exchange, 404, "hello-prefix-rejected");
            } else if (requireMethod(exchange, "GET")) {
                respond(exchange, 200, "xin-chào");
            }
        }
    }

    private static void api(HttpExchange exchange) throws IOException {
        try (exchange) {
            if (requireMethod(exchange, "GET")) {
                respond(exchange, 200,
                        "api:" + exchange.getRequestURI().getRawPath());
            }
        }
    }

    private static void items(HttpExchange exchange) throws IOException {
        try (exchange) {
            if (!requireMethod(exchange, "GET")) return;
            String path = exchange.getRequestURI().getRawPath();
            String prefix = "/api/items/";
            String item = path.substring(prefix.length());
            String query = exchange.getRequestURI().getRawQuery();
            respond(exchange, 200,
                    "items:" + (item.isEmpty() ? "index" : item)
                    + (query == null ? "" : ";query=" + query));
        }
    }

    private static void echo(HttpExchange exchange) throws IOException {
        try (exchange) {
            if (!"/api/echo".equals(exchange.getRequestURI().getRawPath())) {
                respond(exchange, 404, "echo-prefix-rejected");
                return;
            }
            if (!requireMethod(exchange, "POST")) return;
            byte[] data;
            try (var body = exchange.getRequestBody()) {
                data = body.readNBytes(MAX_ECHO_BYTES + 1);
            }
            if (data.length > MAX_ECHO_BYTES) {
                respond(exchange, 413, "payload-too-large");
                return;
            }
            respond(exchange, 200,
                    "echo:" + new String(data, StandardCharsets.UTF_8));
        }
    }

    private static void fallback(HttpExchange exchange) throws IOException {
        try (exchange) {
            respond(exchange, 404,
                    "not-found:" + exchange.getRequestURI().getRawPath());
        }
    }

    private static HttpResponse<String> get(
            HttpClient client, String base, String path) throws Exception {
        return client.send(HttpRequest.newBuilder(URI.create(base + path))
                .timeout(Duration.ofSeconds(5)).GET().build(),
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }

    private static HttpResponse<String> post(
            HttpClient client, String base, String path, String content)
            throws Exception {
        return client.send(HttpRequest.newBuilder(URI.create(base + path))
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "text/plain; charset=utf-8")
                .POST(HttpRequest.BodyPublishers.ofString(
                        content, StandardCharsets.UTF_8)).build(),
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }

    private static void check(String label, int expectedCode,
                              String expectedText,
                              HttpResponse<String> response) {
        if (response.statusCode() != expectedCode
                || !expectedText.equals(response.body())) {
            throw new AssertionError(label + " expected " + expectedCode + " "
                    + expectedText + ", got " + response.statusCode() + " "
                    + response.body());
        }
        System.out.println(label + "=" + response.statusCode()
                + "|" + response.body());
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
        ExecutorService pool = Executors.newFixedThreadPool(4);
        server.setExecutor(pool);
        server.createContext("/health", HttpServerRoutesDemo::health);
        server.createContext("/hello", HttpServerRoutesDemo::hello);
        server.createContext("/api/", HttpServerRoutesDemo::api);
        server.createContext("/api/items/", HttpServerRoutesDemo::items);
        server.createContext("/api/echo", HttpServerRoutesDemo::echo);
        server.createContext("/", HttpServerRoutesDemo::fallback);
        try {
            server.start();
            String base = "http://localhost:" + server.getAddress().getPort();
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(5)).build();
            check("health", 200, "ok",
                    get(client, base, "/health"));
            check("queryIgnoredForContext", 200, "ok",
                    get(client, base, "/health?x=1"));
            check("helloUtf8", 200, "xin-chào",
                    get(client, base, "/hello"));
            check("literalPrefixCaught", 404, "hello-prefix-rejected",
                    get(client, base, "/helloworld"));
            check("caseSensitive", 404, "not-found:/HELLO",
                    get(client, base, "/HELLO"));
            check("longestItems", 200, "items:42;query=lang=vi",
                    get(client, base, "/api/items/42?lang=vi"));
            check("itemsIndex", 200, "items:index",
                    get(client, base, "/api/items/"));
            check("itemsWithoutTrailingSlash", 200, "api:/api/items",
                    get(client, base, "/api/items"));
            check("apiGeneric", 200, "api:/api/ping",
                    get(client, base, "/api/ping"));
            check("encodedRawPath", 200, "items:%34%32",
                    get(client, base, "/api/items/%34%32"));
            check("notFound", 404, "not-found:/api2",
                    get(client, base, "/api2"));
            check("postEcho", 200, "echo:Xin chào 😀",
                    post(client, base, "/api/echo", "Xin chào 😀"));
            check("postTooLarge", 413, "payload-too-large",
                    post(client, base, "/api/echo", "x".repeat(65)));
            check("echoPrefixCaught", 404, "echo-prefix-rejected",
                    post(client, base, "/api/echoBad", "x"));
            check("wrongMethod", 405, "method-not-allowed",
                    get(client, base, "/api/echo"));
            HttpResponse<String> method = get(client, base, "/api/echo");
            if (!method.headers().firstValue("Allow")
                    .orElse("").equals("POST")) {
                throw new AssertionError("Expected Allow: POST");
            }
            System.out.println("allowHeader=PASS");
        } finally {
            server.stop(0);
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

### 7.2. Compiling and Running

With JDK 17 or later, save as a UTF-8 file matching the class name and run:

```bash
javac --release 17 -encoding UTF-8 HttpServerRoutesDemo.java
java HttpServerRoutesDemo
```

`HttpServer` is in module `jdk.httpserver`, and `HttpClient` is in module `java.net.http`. In a standard JDK environment, the classpath source above compiles as tested with no external dependencies or `--add-exports`. If you use a **named JPMS module** with `module-info.java`, you must declare `requires jdk.httpserver;` and `requires java.net.http;` when using both.

### 7.3. Exact Verified Stdout

```text
health=200|ok
queryIgnoredForContext=200|ok
helloUtf8=200|xin-chào
literalPrefixCaught=404|hello-prefix-rejected
caseSensitive=404|not-found:/HELLO
longestItems=200|items:42;query=lang=vi
itemsIndex=200|items:index
itemsWithoutTrailingSlash=200|api:/api/items
apiGeneric=200|api:/api/ping
encodedRawPath=200|items:%34%32
notFound=404|not-found:/api2
postEcho=200|echo:Xin chào 😀
postTooLarge=413|payload-too-large
echoPrefixCaught=404|echo-prefix-rejected
wrongMethod=405|method-not-allowed
allowHeader=PASS
```

**16 lines of stdout**, all conditions verified on **JDK 24** when compiled with `--release 17`. Each test line compares status/body exactly; `allowHeader=PASS` also confirms the 405 response includes `Allow: POST`.

### 7.4. Breakdown of the Routing Tests

**`health=200`**: the server selects context `/health` and the handler verifies the exact raw path.

**`queryIgnoredForContext=200`**: `/health?x=1` still enters the same context; query parameters do not alter routing.

**`helloUtf8=200`**: body contains Vietnamese text; `getBytes(UTF_8)` declares the exact fixed response byte length.

**`literalPrefixCaught=404`**: the server actually routes `/helloworld` into context `/hello` due to raw text prefix matching, but the handler rejects it because the path is not exactly `"/hello"`.

**`caseSensitive=404`**: `/HELLO` does not match `/hello`; the fallback `/` route receives it.

**`longestItems=200`**: `/api/items/42` has both prefixes `/api/` and `/api/items/`, so the longer context is chosen. `getRawQuery()` returns `lang=vi` and is included in the output for illustration; the demo does not decode the query into business parameters.

**`itemsIndex=200`**: `/api/items/` matches the items context itself; an empty suffix is represented as `index`.

**`itemsWithoutTrailingSlash=200`**: `/api/items` lacks the trailing slash so it does **not** match `/api/items/`; it matches the general `/api/` context, returning `api:/api/items`.

**`apiGeneric=200`**: `/api/ping` enters context `/api/`.

**`encodedRawPath=200`**: `%34%32` is preserved raw inside the handler rather than automatically converted to `42` before display.

**`notFound=404`**: `/api2` does not match `/api/`, so fallback returns 404.

**`postEcho=200`**: POST body with Vietnamese/emoji, reads up to 65 bytes and echoes UTF-8.

**`postTooLarge=413`**: 65-byte input exceeds the 64-byte policy; the handler rejects it without unbounded reading or parsing.

**`echoPrefixCaught=404`**: context `/api/echo` would also catch `/api/echoBad`, but the handler rejects it via exact-path check.

**`wrongMethod=405`**: a GET to a POST-only route returns 405 instead of accidentally processing a body.

**`allowHeader=PASS`**: HTTP 405 responds with the list of permitted methods in the `Allow` header.

### 7.5. What the Program Does NOT Do

- Does not serve the Internet: binds loopback only, with the client calling localhost itself.
- Does not add authentication/authorization/TLS automatically.
- Does not decode JSON, multipart uploads, cookies, or manage sessions.
- Does not write files or access a database.
- Does not use a web framework; route/method policies are written manually.
- Does not present `readNBytes(MAX+1)` as a complete production solution for large uploads; size limits at proxy/other server layers are still needed.
- Does not guarantee protection against all path traversal/SSRF simply because `getRawPath` is used.
- Does not use a global exception handler; this is a demo with intentionally bounded scope and test inputs.

## 8. HttpContext: Filters, Authenticator, and removeContext

`HttpContext` represents a handler's mapping. You obtain it from `server.createContext(...)`.

```java
HttpContext context = server.createContext("/stream", handler);
String registered = context.getPath();
HttpHandler registeredHandler = context.getHandler();
```

This snippet requires a suitable `handler`/`server`. `HttpContext` also provides:

- `context.getFilters()`: list of filters applied to requests for the context; filter order matters.
- `context.setAuthenticator(authenticator)` and `getAuthenticator()`: authenticates before the handler if configured.
- `context.getAttributes()`: configuration map **shared per context**.
- `context.setHandler(...)`: sets the handler if the context was created without one.
- `server.removeContext(context)` or `removeContext(path)`: removes the mapping so new requests no longer reach that handler.

### 8.1. Pre-Handler Filter

Since Java 17, the `Filter.beforeHandler` utility is available:

```java
HttpContext ctx = server.createContext("/stream", handler);
ctx.getFilters().add(Filter.beforeHandler(
        "count", e -> counter.incrementAndGet()));
```

This snippet requires `counter` and appropriate imports. Filters can record metadata, perform basic policy validation, or measure timing, but should not turn into arbitrary dangerous read/write logic before routes and methods are validated.

There is also `Filter.afterHandler` (observes the response after the handler completes), and `Filter.doFilter(HttpExchange, Filter.Chain)` to control the chain directly. If a custom filter does not call `chain.doFilter(exchange)`, it **must take responsibility for sending an appropriate response**.

### 8.2. Authenticator Does Not Exist Automatically

`HttpContext.setAuthenticator(...)` attaches an authentication mechanism to a context. If unset, `getPrincipal()` is typically `null` and requests reaching the handler are not automatically authenticated.

**Do not expose sensitive endpoints to the Internet** just because context routing works. Real systems require identity authentication, per-resource/tenant authorization, TLS, rate limiting, and proper reverse proxy policies. Headers like `X-Forwarded-For` can be spoofed by clients without a trusted-proxy policy.

### 8.3. removeContext Does Not Kill In-Flight Exchanges

`server.removeContext(context)` prevents new requests from being dispatched to the removed context; in-progress exchanges are **not immediately canceled by `removeContext`**. The test in section 9 removes the `/stream` context and sends a new request, verifying the server returns 404 when there is no root catch-all and no matching context remains.

## 9. Program 2: Chunked, No-Body, Filter, and Context Removal

`HttpContextAndResponseDemo.java` verifies six independent behaviors:

1. Using `sendResponseHeaders(200, 0)` and writing two chunks; the client receives the combined body.
2. The client sees `Transfer-Encoding: chunked`.
3. `Filter.beforeHandler` increments a counter before the handler runs.
4. HTTP 204 with `sendResponseHeaders(204, -1)` has no body.
5. Fixed-length UTF-8 sends the text `Chào 😀` accurately.
6. After `removeContext`, a new `/stream` request has no handler and receives 404.

### 9.1. Source: HttpContextAndResponseDemo.java

```java
import com.sun.net.httpserver.Filter;
import com.sun.net.httpserver.HttpContext;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

public final class HttpContextAndResponseDemo {
    private static void text(HttpExchange e, int code, String value)
            throws IOException {
        byte[] b = value.getBytes(StandardCharsets.UTF_8);
        e.getResponseHeaders().set("Content-Type", "text/plain; charset=utf-8");
        e.sendResponseHeaders(code, b.length == 0 ? -1 : b.length);
        try (var out = e.getResponseBody()) {
            out.write(b);
        }
    }
    private static HttpResponse<String> get(HttpClient c, String base, String path)
            throws Exception {
        return c.send(HttpRequest.newBuilder(URI.create(base + path))
                .timeout(Duration.ofSeconds(5)).GET().build(),
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }
    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        System.out.println(name + "=PASS");
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
        AtomicInteger hits = new AtomicInteger();
        HttpContext context = server.createContext("/stream", e -> {
            try (e) {
                e.getResponseHeaders().set("Content-Type",
                        "text/plain; charset=utf-8");
                e.sendResponseHeaders(200, 0); // 0 => chunked, not empty
                try (var out = e.getResponseBody()) {
                    out.write("part-1".getBytes(StandardCharsets.UTF_8));
                    out.write("+part-2".getBytes(StandardCharsets.UTF_8));
                }
            }
        });
        context.getFilters().add(Filter.beforeHandler(
                "count", e -> hits.incrementAndGet()));
        server.createContext("/empty", e -> {
            try (e) {
                e.sendResponseHeaders(204, -1); // -1 => no body
                e.getResponseBody().close();
            }
        });
        server.createContext("/fixed", e -> {
            try (e) {
                text(e, 200, "Chào 😀");
            }
        });
        try {
            server.start();
            String base = "http://localhost:" + server.getAddress().getPort();
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(5)).build();
            HttpResponse<String> chunked = get(client, base, "/stream");
            check("chunkedBody", chunked.statusCode() == 200
                    && chunked.body().equals("part-1+part-2"));
            check("chunkedHeader",
                    chunked.headers().firstValue("Transfer-Encoding")
                            .orElse("").equalsIgnoreCase("chunked"));
            check("filterHit", hits.get() == 1);
            HttpResponse<String> empty = get(client, base, "/empty");
            check("noBody204", empty.statusCode() == 204
                    && empty.body().isEmpty());
            HttpResponse<String> fixed = get(client, base, "/fixed");
            check("fixedUtf8", fixed.statusCode() == 200
                    && fixed.body().equals("Chào 😀"));
            server.removeContext(context);
            HttpResponse<String> missing = get(client, base, "/stream");
            check("removedContext404", missing.statusCode() == 404);
        } finally {
            server.stop(0);
        }
    }
}
```

### 9.2. Compiling and Running

```bash
javac --release 17 -encoding UTF-8 HttpContextAndResponseDemo.java
java HttpContextAndResponseDemo
```

**Exact stdout, 6/6 PASS on JDK 24:**

```text
chunkedBody=PASS
chunkedHeader=PASS
filterHit=PASS
noBody204=PASS
fixedUtf8=PASS
removedContext404=PASS
```

In Java 17–26, the program uses `-1` and `0` with `sendResponseHeaders`. `Filter.beforeHandler` was added in Java 17. There are no database or external network requirements.

### 9.3. Conclusions from the Second Program

- `chunkedBody=PASS` shows that chunked encoding does not force the client to receive each chunk as separate messages; the HTTP client can reassemble them into one response body.
- `chunkedHeader=PASS` shows that the JDK HTTP server sent HTTP/1.1 chunked transfer encoding in the test.
- `filterHit=PASS` shows the pre-handler filter ran once for a request to the context.
- `noBody204=PASS` confirms status 204 and empty body use `responseLength` `-1`.
- `fixedUtf8=PASS` demonstrates fixed length must be measured in UTF-8 bytes.
- `removedContext404=PASS` confirms new requests no longer match `/stream` after removal. The server **has no `/` fallback** in this program.

## 10. Executor, Concurrency, and Server Lifecycle

`HttpServer.start()` creates a background thread to accept connections. `server.setExecutor(executor)` lets the server dispatch HTTP exchanges to an application-supplied `Executor`. **Call `setExecutor` before `start`**, otherwise `IllegalStateException` may be thrown.

Example from this lesson:

```java
ExecutorService pool = Executors.newFixedThreadPool(4);
server.setExecutor(pool);
try {
    server.start();
    // Send requests; handlers run on the executor.
} finally {
    server.stop(0);
    pool.shutdownNow();
    pool.awaitTermination(5, TimeUnit.SECONDS);
}
```

If you do not call `setExecutor`, the JDK uses the server's default executor, which is **not** a magic bullet providing a robust request scheduling system. For applications with concurrent I/O, consider executor/queue sizes, timeouts, rate limits, and concurrent request caps.

### 10.1. start, stop, restart

- `start()` begins serving requests.
- `stop(delay)` closes the listening socket and stops accepting new exchanges; waits up to roughly `delay` seconds for current handlers.
- `stop(0)` stops immediately in tests; in-progress work may be interrupted when connections close.
- **You cannot restart the same `HttpServer` instance after it has stopped**. To start a new server, create a new instance.
- `removeContext(...)` differs from `stop(...)`: it removes one route without stopping the entire server.
- An application-supplied executor must be cleaned up according to application ownership; the demo calls `shutdownNow()` on it after `stop`.

### 10.2. Do Not Hold Handlers Too Long

If a handler occupies a thread reading an unbounded body, waiting too long on a database, or streaming a response without a timeout, the thread pool becomes exhausted. For use cases requiring high concurrency and full HTTP features, consider a more suitable server/framework with built-in metrics and operational protections.

### 10.3. Backlog, Connection Limits, and Timeouts

The default JDK server has system properties for idle connections, request/response timeouts, and header limits; they depend on the provider/JDK version. Check the [jdk.httpserver JDK 26 module docs](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/module-summary.html) before setting up production tests.

Provider-specific settings do not replace:

- Application-level deadlines/timeouts for downstream calls.
- Request body size limits.
- Per-client/tenant/token quotas.
- Rate limiting.
- Connection pool/worker limits.
- Logging/health metrics and alerting.
- TLS/authentication/authorization.

## 11. What to Update for JDK 26: Exchange Attributes

This is a notable current change, especially when reading older blog posts.

Oracle JDK 26 module docs state: **before JDK 26**, in the default implementation, the map for `HttpExchange` attributes was shared with `HttpContext`. **Starting in JDK 26**, `HttpExchange` attributes are **per-exchange by default**; when you want context-shared configuration, access:

```java
Map<String, Object> shared =
        exchange.getHttpContext().getAttributes();
```

And when you want metadata for the current request:

```java
exchange.setAttribute("requestId", requestId);
Object stored = exchange.getAttribute("requestId");
```

These two snippets are API illustrations only; `requestId` is generated by the application. Do not rely on `exchange.setAttribute` to pass state across requests because semantics differ across versions. Use `HttpContext.getAttributes()` for shared configuration, and synchronize if multiple threads modify mutable structures.

### 11.1. Compatibility Property

JDK 26 provides the system property `jdk.httpserver.attributes=context` to restore the legacy exchange attribute behavior in the default implementation. This is a compatibility mechanism, **not a recommended architectural choice for new code**. Refactor code not to depend on shared exchange attributes, because request-scoped state is safer and clearer.

**Note:** This property and these details apply to the **default JDK provider**, not a mandatory constraint on every external `HttpServer` provider. For systems requiring strict concurrency control, test real behavior on your target runtime.

## 12. Securing a Minimal HTTP Server

An HTTP server receives untrusted data. A few minimum measures before using outside a test environment:

### 12.1. Bind Loopback by Default

The demo uses:

```java
new InetSocketAddress(InetAddress.getLoopbackAddress(), 0)
```

This restricts the socket to loopback. If the server serves an internal LAN or the Internet, proactively place it behind a reverse proxy, TLS, auth, and firewall/network ACLs; avoid carelessly using `new InetSocketAddress(0)` because it can bind more broadly than intended.

### 12.2. No Authentication/Authorization by Default

`HttpContext.setAuthenticator` is a tool, not an automatic guarantee of:

- Valid user identity and verified token/session.
- User permission to access the right resource/tenant.
- CSRF protection when using cookie authentication in web browsers.
- Protection against rate abuse or brute force.
- Prevention of cross-tenant data leaks.
- Controlled principal/trace data.

For sensitive data, TLS via carefully configured `HttpsServer` or a trusted reverse proxy is essential. Plain HTTP on loopback is appropriate for demos; never send real credentials over plain HTTP on untrusted networks.

### 12.3. Validate Method, Path, Query, and Body

- **Method:** allowlist `GET`/`POST`..., returning 405 with `Allow` for unsupported methods.
- **Raw path:** determine exact paths/prefixes; do not confuse `/hello` with `/helloworld`.
- **Encoded path:** be consistent with percent decoding; watch for encoded separators, `..`, Unicode normalization, and double decoding.
- **Query:** read via `getRawQuery()` and parse with proper rules; do not use substring or naive splits if percent-encoded `&`/`=` may appear.
- **Body:** validate `Content-Type`, check `Content-Length` if present without trusting it blindly; always cap actual bytes read.
- **Charset:** explicitly use UTF-8 both when reading and sending text.
- **Headers:** set `Content-Type` and `X-Content-Type-Options: nosniff` appropriately.
- **Output:** escape/serialize for the output format; never take raw input and render it directly as HTML, SQL, shell commands, or uncontrolled logs.

### 12.4. Do Not Use Remote Address as Identity

`getRemoteAddress()` is the **peer socket address**. Behind a reverse proxy, the peer may be the proxy, not the end user. Headers like `X-Forwarded-For` or `Forwarded` can also be spoofed by clients if the proxy does not strip/overwrite them properly. Use explicit trusted-proxy chains and authenticators.

### 12.5. Error Handling

Handlers should distinguish:

| Situation | Appropriate HTTP Status in Examples |
| --- | --- |
| Path does not exist | `404 Not Found`. |
| Unsupported method | `405 Method Not Allowed` + `Allow`. |
| Body exceeds limit | `413 Content Too Large`. |
| Invalid input data | `400 Bad Request` (instead of an unhandled Java exception). |
| Unauthenticated | `401 Unauthorized` + appropriate challenge, if auth is used. |
| Authenticated but lacking permission | `403 Forbidden`. |
| Server internal failure | `500 Internal Server Error`, safe response, internal log. |
| System temporarily unavailable | `503 Service Unavailable` when appropriate. |

**Do not promise you can change the status after `sendResponseHeaders` has sent.** If an error occurs while streaming the body, the status may already have reached the client, and the remedy is usually aborting the stream/closing the connection and logging diagnostics, rather than trying to send a second 500 response.

## 13. HttpServer vs HttpsServer and Web Frameworks

`HttpServer` helps you understand the HTTP request/response lifecycle, but does not provide everything out of the box:

| Capability | Lightweight JDK Server | When Production Apps Need More |
| --- | --- | --- |
| HTTP endpoint | `HttpServer` and contexts. | May suffice for simple health checks/embedded services. |
| HTTPS | `HttpsServer` + TLS configuration. | Needs certificates/trust, rotation, TLS policy, and monitoring. |
| HTTP method + variable router | Hand-written on `HttpHandler`. | Framework router when there are many endpoints. |
| Body validation | Hand-written reading/bounding/parsing. | Dedicated schema/validation layer. |
| Sessions/auth | Context-level `Authenticator`, not full policy. | AuthN/AuthZ, identity provider, tenant binding. |
| Rate limit/timeout | Partial provider config + application logic. | Network gateway/filters, quotas, and observability. |
| Structured logging/metrics | Add `Filter`/instrumentation manually. | Full telemetry/health/alerts. |
| HTTP/2/WebSocket | Do not assume present in this minimal API. | Choose a server/framework explicitly supporting them if required. |

**Do not call `com.sun.net.httpserver` "legacy and must be dropped"**: the API is current and supported by the JDK. But also **do not equate** it with an enterprise server stack offering comprehensive default protections.

## 14. Implementation Checklist

- [ ] Using the public `com.sun.net.httpserver` API in the `jdk.httpserver` module?
- [ ] Chosen an appropriate bind address/port, preferring loopback in tests?
- [ ] Registered context paths starting with `/`, avoiding duplicates?
- [ ] Understand longest **literal** prefix matching and case sensitivity?
- [ ] Avoided having `"/api"` unintentionally match `"/api2"`?
- [ ] For exact-path endpoints, checked `getRawPath()` inside the handler?
- [ ] Handled query strings separately, not as part of the context path?
- [ ] Allowlisted HTTP methods, returning 405/`Allow` when needed?
- [ ] Checked headers/body and enforced byte limits/timeouts?
- [ ] Used UTF-8 byte length for fixed responses?
- [ ] Distinguished `sendResponseHeaders(len>0)`, `(0)`, and `(-1)`?
- [ ] Called `sendResponseHeaders` before `getResponseBody`?
- [ ] Closed input/output streams and exchanges even on error?
- [ ] For filters, called `chain.doFilter` or sent a response when short-circuiting?
- [ ] Configured `setExecutor` before `start` and cleaned up the pool on stop?
- [ ] Understand `removeContext` differs from `stop` and stopped servers cannot restart?
- [ ] Applied authN/authZ/TLS if endpoints handle sensitive data?
- [ ] Avoided trusting raw queries, encoded paths, `Forwarded`/`X-Forwarded-For`?
- [ ] Checked JDK 26 attribute scoping if using `getAttribute`/`setAttribute`?
- [ ] Tested 404/405/413, percent encoding, Unicode, path prefixes, and resource cleanup?
- [ ] Observed actual behavior on the deployment runtime and provider?

## 15. Common Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Calling `createContext("/api")` expecting it only matches `/api/...`. | Can also match `/api2`. | `/api/` + exact root path policy. |
| Assuming the router understands REST methods. | POST can enter a GET handler. | Check `getRequestMethod`. |
| Omitting an exact path check in `/hello`. | `/helloworld` enters the same handler. | Compare `getRawPath()` to `"/hello"`. |
| Treating query as path. | Broken routing logic. | Separate `getRawPath` and `getRawQuery`. |
| Decoding paths multiple times. | Path traversal / route confusion. | Define and test a single decoding policy. |
| Calling `sendResponseHeaders(200, text.length())`. | Wrong byte length with Unicode. | `text.getBytes(UTF_8).length`. |
| Passing `0` to represent an empty body. | Sends a chunked response. | `-1` for no-body. |
| Writing more bytes than fixed-length declared. | `IOException`, connection abort. | Write the exact count. |
| Not closing the response output stream. | Exchange never finishes, leaks. | Try-with-resources or `exchange.close`. |
| Reading bodies with unbounded `readAllBytes()`. | Heap exhaustion / DoS. | Bounded reads or streaming. |
| Setting headers after `sendResponseHeaders`. | Headers may not reach the client. | Set before commit. |
| Calling `setExecutor` after `start`. | `IllegalStateException`. | Set executor before starting. |
| Not cleaning up the thread pool. | JVM/tests may fail to exit. | Shut down pool in `finally`. |
| Stopping and trying to restart the same server. | Unsupported. | Create a new instance. |
| Assuming `removeContext` aborts in-flight requests. | In-flight exchanges keep running. | Distinguish route removal from cancellation. |
| Assuming `getAttribute` is always shared context state. | Differs in JDK 26. | `getHttpContext().getAttributes()` for shared config. |
| Assuming request `Headers` are writable. | API is read-only. | Modify response headers only. |
| Logging bodies/headers containing tokens. | Data exposure. | Sanitize/redact. |
| Binding wildcard in demos. | Exposes endpoint to other machines. | Bind loopback. |
| Using the minimal server as an Internet gateway without auth. | Missing protective layers. | Reverse proxy/TLS/auth/rate limits. |

## 16. Practice Exercises

**A — Prefix trap.** Change context `"/api/"` to `"/api"`, call `GET /api2`. Analyze which handler receives it and why. Then restore the trailing slash to block unintended matches.

**B — Longest prefix.** Add context `"/api/items/special/"` and call `/api/items/special/42`. Compare with `/api/items/` and `/api/`.

**C — Case sensitivity.** Call `/HELLO`, `/Hello`, `/hello`; describe the results. If case-insensitive application routing is required, design an explicit policy and negative tests.

**D — Query vs path.** Call `GET /api/items/42?lang=vi&debug=1`. Build a safe query parser with single-pass percent decoding that does not blindly accept duplicate parameters.

**E — UTF-8 length.** Send response `"Chào 😀"` with fixed-length; compare `String.length()` and `getBytes(UTF_8).length`. Why must you use byte count?

**F — Method policy.** Add `PUT /api/items/42` with validation; if unsupported, return 405 and `Allow: GET` instead of 500.

**G — Request limit.** Change `MAX_ECHO_BYTES` to 32; test 31, 32, and 33 bytes (not 31/32/33 Unicode characters). Verify 200/413 statuses.

**H — Chunked.** Send three chunks using `sendResponseHeaders(200, 0)`. Observe how `HttpClient` returns a single assembled body.

**I — No body.** Return `204` with `-1`, try `0` in a sandbox, and inspect the differences in headers and connection lifecycle.

**J — Filters.** Add `Filter.beforeHandler` to attach a correlationId to the exchange. Do not store per-request state in the shared context map.

**K — Context removal.** Remove `HttpContext /health`, call `/health` again when `/` fallback is present; explain why the fallback (not built-in 404) handles the request.

**L — Concurrency.** Send 20 parallel HTTP requests on localhost using a 4-thread fixed thread pool. Measure throughput/latency without claiming pool size 4 means at most 4 TCP connections.

**M — Binding.** Compare loopback vs wildcard binding in an authorized test environment. Explain why demos should never open on `0.0.0.0`.

**N — JDK 26 attributes.** Store config in `getHttpContext().getAttributes()` and per-request data in `exchange.setAttribute`; test behavior on your target JDK version and avoid relying on legacy semantics.

## 17. Self-Check Questions

**1. What is `HttpHandler`?** — An interface with `handle(HttpExchange)` that processes a request dispatched by `HttpServer`.

**2. What is `HttpContext` used for?** — Mapping a context path to a handler, optionally attaching filters and an authenticator.

**3. Which context does `HttpServer` pick when multiple paths match?** — The context with the **longest literal prefix**, by default in JDK 17–26.

**4. Does `/hello` match `/helloworld`?** — Yes, by literal prefix; the handler must check exact path if only `/hello` is desired.

**5. Does the router distinguish GET and POST automatically?** — No. Methods must be checked in the handler/filter.

**6. Does query `?x=1` participate in context path matching?** — No. Context matching inspects the path.

**7. How does `getRawPath()` differ from `getPath()`?** — Raw preserves percent-encoded characters; decoded path converts escapes into their characters.

**8. Does `sendResponseHeaders(200, 0)` mean no body?** — No; `0` means chunked, `-1` means no body.

**9. When a fixed-length response contains Unicode, which length is used?** — The number of UTF-8 bytes in the sent array, not `String.length()`.

**10. What happens if the handler does not close the response output stream?** — The exchange may not finish, leaking resources and hanging the client.

**11. Why use port 0 in tests?** — Lets the OS pick an available port to avoid conflicts; read it via `server.getAddress().getPort()`.

**12. Should `setExecutor` be called before or after `start`?** — Before; calling after start may throw `IllegalStateException`.

**13. Does `removeContext` stop the whole server?** — No, it only removes that context registration; the server continues serving other routes.

**14. Can the same `HttpServer` be restarted after `stop`?** — No; a new server must be created.

**15. What changed in JDK 26 regarding `HttpExchange` attributes?** — Per-exchange by default; shared configuration should use `HttpContext.getAttributes`.

**16. Do the two example programs require the Internet or Maven?** — No. They use only the JDK and localhost, compiled for Java 17 target and verified on JDK 24.

## 18. Current Official Documentation

- [HttpServer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): create/bind/start/stop/createContext/removeContext, longest literal prefix matching, backlog, and executor.
- [HttpExchange — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): request/response lifecycle, headers, streams, `sendResponseHeaders`, and new constants since JDK 26.
- [HttpHandler — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandler.html): `handle(HttpExchange)`.
- [HttpContext — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpContext.html): context path/handler/filter/authenticator/attributes.
- [Filter — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/Filter.html): `beforeHandler`, `afterHandler`, `doFilter`.
- [Headers — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/Headers.html): case-insensitive names, multiple values, and `getFirst`.
- [jdk.httpserver module summary — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/module-summary.html): minimal server scope, config/limits, and **JDK 26 exchange attributes change**.
- [HttpServer — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): API compatible with `javac --release 17`.
- [HttpExchange — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): clarifies `0` chunked, `-1` no-body, and streams/headers lifecycle.
- [HttpClient — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): standard JDK client used to send integration requests to loopback.

**Takeaway:** `HttpServer` routes by **longest literal prefix context path**, without automatically checking methods or route parameters; `HttpHandler` processes requests and `HttpExchange` owns the full request-response lifecycle. Call `sendResponseHeaders` before writing the body, calculate the **exact UTF-8 byte length**, distinguish **0 = chunked** from **-1 = no body**, and always close the exchange. In real systems, add validation, auth, TLS, rate limits, and bounded resources; on JDK 26, avoid relying on the old shared `HttpExchange` attributes behavior.
