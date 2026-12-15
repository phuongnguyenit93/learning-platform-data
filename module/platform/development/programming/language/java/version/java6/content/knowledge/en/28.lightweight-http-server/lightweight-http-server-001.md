# HttpServer and the Current jdk.httpserver Module in Java

## 1. Objectives and Scope

When you need a small HTTP endpoint for internal tools, health checks, lab exercises, integration environments, or embedded applications, the JDK provides a lightweight HTTP server without requiring an external servlet container. This API resides in the **`jdk.httpserver` module**, package **`com.sun.net.httpserver`**. Even though the package name starts with `com.sun`, this is a **documented public API in a JDK module**, distinct from accessing internal classes such as `sun.net.httpserver.*`.

The lesson **"HttpServer and the Current jdk.httpserver Module"** belongs to the **Lightweight HTTP Server** topic. It covers:

1. When to choose `HttpServer` and the limitations of the default implementation.
2. The role of the `jdk.httpserver` module in the Java Platform Module System.
3. `HttpServer`, `HttpContext`, `HttpHandler`, `HttpExchange`, `Filter`, and `Headers`.
4. How to bind to loopback, use an ephemeral port, register routes, and configure an executor.
5. Reading requests and returning responses with UTF-8, status codes, `Content-Type`, and accurate byte length.
6. Distinguishing **fixed-length**, **chunked**, and **no-body** responses.
7. Context matching by **longest literal prefix** and path pitfalls.
8. Setting attributes properly with **JDK 26 changes**.
9. Basic authentication, HTTPS, request limits, and considerations when exposing services to a network.
10. `SimpleFileServer` / `jwebserver` for sharing files **for development/testing**, not as a production web hosting solution.
11. A **Java 17+ program that actually starts a server on loopback**, calls endpoints using `java.net.http.HttpClient`, self-verifies **38/38 cases**, and then stops the server.
12. A checklist when moving from a demo to a service with security and operational requirements.

**Current Special Note:** This lesson uses APIs that remain available in Java SE 26. Using internal `sun.net.httpserver.*`, applets, or legacy solutions is not recommended. Examples are Java 17-compatible, while JDK 26-specific changes are explicitly noted without assuming Java 17 already includes newer APIs or constants.

## 2. What Is the `jdk.httpserver` Module?

The Java SE 26 module page describes `jdk.httpserver` as a **JDK-specific** module providing a high-level HTTP server API and the `jwebserver` tool.

```text
Java runtime (JDK)
|
+-- java.base
|     +-- java.net, java.io, java.util...
|
+-- java.net.http
|     +-- java.net.http.HttpClient  (HTTP CLIENT)
|
+-- jdk.httpserver
      +-- com.sun.net.httpserver.HttpServer
      +-- com.sun.net.httpserver.HttpsServer
      +-- com.sun.net.httpserver.HttpExchange
      +-- com.sun.net.httpserver.HttpHandler
      +-- com.sun.net.httpserver.HttpContext
      +-- com.sun.net.httpserver.Filter
      +-- com.sun.net.httpserver.BasicAuthenticator
      +-- com.sun.net.httpserver.SimpleFileServer
      +-- com.sun.net.httpserver.HttpHandlers
      +-- com.sun.net.httpserver.spi.HttpServerProvider
      +-- jwebserver CLI
```

Two modules to distinguish:

| Module | Role | Representative Types |
| --- | --- | --- |
| `jdk.httpserver` | **Receives** TCP/HTTP requests and produces server-side responses | `HttpServer`, `HttpExchange` |
| `java.net.http` | **Sends** HTTP requests as a client | `HttpClient`, `HttpRequest`, `HttpResponse` |

In the test program, a single process uses **both**: `HttpServer` receives requests on localhost, while `HttpClient` sends automated requests. That is why the code imports from two different packages.

### 2.1. Which JDK Introduced the Module?

The `jdk.httpserver` module was declared in **Java 9**, wrapping the HTTP Server API that had existed since Java 6. It remains documented in Java SE 26.

Other utilities have their own introduction versions:
- `HttpServer` / `HttpsServer`: long-supported HTTP/HTTPS server APIs.
- `SimpleFileServer`, `HttpHandlers`, and `jwebserver`: introduced in **JDK 18**.
- `HttpExchange.RSPBODY_EMPTY` and `HttpExchange.RSPBODY_CHUNKED`: **symbolic constants introduced in JDK 26**. For Java 17 source target, use `-1` and `0` as specified by the contract.
- Starting in **JDK 26**, `HttpExchange` attribute maps are **per-exchange** by default, no longer shared directly with `HttpContext` as in earlier implementations. This is a change you should proactively understand when upgrading the JDK.

**Do not mix newer APIs with target 17** and expect them to compile. Examples in this lesson use methods that compile with `--release 17`; JDK 26 descriptions reflect current API/docs.

### 2.2. Using on the Classpath

With the `HttpServerModuleDemo.java` file in this lesson:

```bash
javac --release 17 --add-modules jdk.httpserver -encoding UTF-8 HttpServerModuleDemo.java
java --add-modules jdk.httpserver HttpServerModuleDemo
```

`--add-modules jdk.httpserver` declares the module present in the module graph when compiling/running on the classpath. In many classpath runs on a full JDK, modules may resolve automatically, but using the explicit flag makes test environments, build scripts, and `jlink` easier to understand.

### 2.3. Using in a Named Module (JPMS)

If your application has a `module-info.java`:

```java
module example.web {
    requires jdk.httpserver;
}
```

This is a **module declaration snippet**, not a standalone runnable file. If the same named module also uses `HttpClient`, add:

```java
module example.web {
    requires jdk.httpserver;
    requires java.net.http;
}
```

In a modular project, source classes must live in a named package, not the unnamed/default package used in learning fixtures. For example, you can use package `example.web`, compile using a modular layout, and run with `java --module-path ... -m example.web/example.web.Main` after building the proper source structure.

**Do not write `requires java.httpserver`** (that module does not exist) or `requires java.net.http` expecting `import com.sun.net.httpserver.HttpServer` to work. The correct server module is `jdk.httpserver`.

## 3. When Should and Shouldn't You Use HttpServer?

### 3.1. Suitable Use Cases

`HttpServer` is suitable for:
- Protected local health/diagnostics endpoints.
- Local integration tests for HTTP clients.
- Small embedded controls in closed environments.
- Demonstrating HTTP request/response handling and concurrency.
- Prototyping a small API without frameworks.
- Test harnesses creating internal fake HTTP services.

### 3.2. Not a Production Reverse Proxy / High-Performance Web Server

The Java SE 26 module Javadoc states clearly that the default implementation is **intended for simple needs such as local testing, development, and debugging**, not as a full-featured high-performance HTTP server. It does not natively provide all of:
- Load balancing, sophisticated routing, rate limiting, or request tracing.
- Service mesh/security policies.
- Dedicated HTTP/2, HTTP/3, or WebSocket server support.
- Servlet/Jakarta EE runtime.
- Full authentication/authorization/CSRF protections.
- TLS certificate lifecycle, automatic renewal, or mTLS policy orchestration.
- Request body size/deadline limits according to business semantics.
- Production metrics, graceful rolling deployments, or dynamic configuration.

**HttpServer has a separate `HttpsServer` class**, but that does **not turn** `jwebserver` into an HTTPS tool. The `jwebserver` tool serves files over **HTTP/1.1 only** and does not support HTTPS or HTTP/2 according to official documentation.

If a server must be exposed to the Internet or needs to scale, choose an appropriate HTTP server/container/framework, or place it behind a gateway/reverse proxy with TLS, authentication, rate limiting, and security controls after evaluating the whole application.

## 4. Component Model of `HttpServer`

```text
HTTP client
     |
     v
TCP listening socket (host:port)
     |
     v
HttpServer
     |
     +-- HttpContext "/health"
     |       |
     |       v
     |   HttpHandler -> HttpExchange
     |
     +-- HttpContext "/api/"
     |       |
     |       +-- Filter(s)
     |       |
     |       v
     |   HttpHandler -> HttpExchange
     |
     +-- HttpContext "/api/health"
     |       |
     |       v
     |   HttpHandler (more specific prefix)
     |
     +-- HttpContext "/private/"
             |
             +-- Authenticator
             |
             v
         HttpHandler
```

| Type | Responsibility |
| --- | --- |
| `HttpServer` | Bind, listen, register contexts, set executor, start/stop |
| `HttpContext` | Maps path prefix → handler; holds filters/authenticator/context attributes |
| `HttpHandler` | Functional interface handling a single `HttpExchange` |
| `HttpExchange` | One request/response cycle and request/response streams |
| `Headers` | Request/response headers (multi-valued map) |
| `Filter` | Pre/post-handler processing; calls `chain.doFilter(exchange)` |
| `Authenticator` | Authenticates requests before entering the handler |
| `BasicAuthenticator` | Convenient HTTP Basic auth (suitable only over TLS or loopback demos) |
| `HttpsServer` | HTTP server with HTTPS/TLS, requiring `HttpsConfigurator` |
| `HttpServerProvider` | SPI used to replace the default implementation |

Distinguish **context path** from **HTTP method**. `createContext("/health", handler)` does not automatically restrict GET/POST; handler code must inspect the method or use a conditional handler/filter/auth.

## 5. Creating a Server, Binding Loopback, and Ephemeral Ports

### 5.1. Creating the Server

```java
HttpServer server = HttpServer.create(
        new InetSocketAddress(
                InetAddress.getLoopbackAddress(), 0),
        16);
```

- `InetAddress.getLoopbackAddress()`: binds only to the loopback interface, preventing accidental exposure of a test server on the LAN.
- `port = 0`: the operating system picks an available port; retrieve the actual port with `server.getAddress().getPort()`.
- `backlog = 16`: number of pending connections in the TCP accept backlog, **not** the number of concurrent requests the application is allowed to process.
- No-arg `HttpServer.create()` creates an unbound server; you can call `bind(...)` later.
- `HttpServer.create(address, backlog)` binds upon creation, **not started yet**.

Using `new InetSocketAddress(8080)` typically binds all interfaces, which is unsuitable for demos containing sensitive data. If you want safe defaults, **explicitly bind to the loopback address** as in the fixture.

### 5.2. Lifecycle

```text
CREATE (unbound or bound)
    |
    +-- createContext(...)
    +-- context.getFilters().add(...)
    +-- setAuthenticator(...) if needed
    +-- setExecutor(...) before start
    |
    v
start()
    |
    v
Accept and handle exchanges
    |
    v
stop(delay)
    |
    v
STOPPED (cannot restart same HttpServer object)
```

`server.start()` creates a thread to accept connections. `server.stop(delay)` stops accepting new exchanges, waits for current exchanges to finish or up to roughly `delay` seconds, and then closes TCP connections. **After `stop`, the same server instance cannot be restarted**. If you want to restart, create a new `HttpServer`.

If you create an `ExecutorService` to pass to the server, you must explicitly call `shutdown()`/`shutdownNow()` on the executor after stopping. `HttpServer.stop()` is not an API that manages every application-created resource.

## 6. Configuring the Executor and Concurrency

```java
ExecutorService workers = Executors.newFixedThreadPool(4);
server.setExecutor(workers);
server.start();
```

`HttpServer.setExecutor(Executor)` must be called **before `start()`**. If unspecified, the default implementation uses the thread created by `start()` to process requests. Do not assume by default that it has a large thread pool.

### 6.1. Why Not Use Unlimited Threads?

Each request may wait on I/O (reading a body, database, external service). If the system allows requests/threads to grow without bound, resource exhaustion easily occurs.

For a small HTTP server:
- Use an executor with an appropriate capacity.
- Cap concurrent connections at the ingress/gateway.
- Limit request body size.
- Restrict processing time and downstream calls.
- Use a controlled queue/rejection policy.
- Handle shutdown and request draining.

`Executors.newFixedThreadPool(4)` in the fixture is simply to ensure the test uses a dedicated executor, not an optimal production configuration. This factory has an unbounded task queue logically; under heavy load you must understand backpressure and may need a bounded executor/gateway.

### 6.2. About Virtual Threads

Virtual threads are a modern option on Java 21+ for blocking I/O workloads, though you should not assume `HttpServer` uses virtual threads automatically. You can supply an appropriate `Executor` on supported runtimes, while still evaluating request limits, shared-state concurrency, and lifecycle. The Java 17-targeted example chooses a fixed thread pool so it compiles and runs there.

## 7. Context Matching: Longest Literal Prefix

According to the Javadoc, `HttpServer` selects the context with the **longest matching prefix** against the request URI path. Matching is **literal**, case-sensitive, and does not automatically decode/encode paths when selecting a context.

Registration example:

```java
server.createContext("/api/", apiHandler);
server.createContext("/api/health", specialHandler);
```

Results:

| Request path | Selected handler | Why |
| --- | --- | --- |
| `/api/items` | `/api/` | Prefix matches |
| `/api/health` | `/api/health` | Longer prefix |
| `/api/HEALTH` | `/api/` | Case-sensitive; does not match `health` |
| `/unknown` | No context | Server automatically returns 404 |
| `/api2` | No `/api/` prefix | Does not match |
| `/api/health/extra` | `/api/health` | Literal prefix still matches |

**Pitfall:** Context `"/admin"` can also match `"/administrator"` because they share the same prefix. If you want a directory-style route, usually register `"/admin/"` and handle exact `"/admin"` explicitly (redirect/reject) depending on your protocol. Do not treat context matching like full web framework route syntax.

Because path matching is literal, if you process file paths or authorization by URI, you must also watch out for encoded slashes, dot segments, normalized paths, case, and decoded values. Never construct a file path from a request URL using unchecked string concatenation.

## 8. `HttpExchange`: Proper Request/Response Ordering

`HttpExchange` represents one HTTP processing turn.

```text
HttpHandler.handle(exchange)
    |
    +-- exchange.getRequestMethod()
    +-- exchange.getRequestURI()
    +-- exchange.getRequestHeaders()
    +-- exchange.getRequestBody()   (if needed)
    |
    +-- validate method/headers/body/authorization
    |
    +-- exchange.getResponseHeaders().set(...)
    +-- exchange.sendResponseHeaders(status, length)
    +-- exchange.getResponseBody().write(...)
    |
    +-- close request/response streams or exchange
```

### 8.1. Important Getters

| Method | Meaning |
| --- | --- |
| `getRequestMethod()` | `GET`, `HEAD`, `POST`... |
| `getRequestURI()` | Request path/query |
| `getRequestHeaders()` | Request headers |
| `getRequestBody()` | `InputStream` containing the body |
| `getResponseHeaders()` | Mutable headers for the response |
| `sendResponseHeaders(status, length)` | Sends status/headers and defines the body mode |
| `getResponseBody()` | `OutputStream` to write the body |
| `getLocalAddress()` | Local endpoint address |
| `getRemoteAddress()` | Client address seen on the connection |
| `getProtocol()` | For example `HTTP/1.1` |
| `getHttpContext()` | Selected context |
| `getAttribute()/setAttribute()` | Passes attributes across filters/handler |
| `close()` | Ends the exchange and releases streams |

**Do not call `getResponseBody()` and write data before `sendResponseHeaders()`**. Do not leave exchanges open indefinitely; the body stream must be closed so the server finishes the response and reuses resources.

### 8.2. Request Headers and Response Headers

`getRequestHeaders()` returns headers received from the client and is not meant for arbitrary request modification. `getResponseHeaders()` returns a mutable object before sending:

```java
exchange.getResponseHeaders().set(
        "Content-Type", "text/plain; charset=utf-8");
exchange.getResponseHeaders().set(
        "X-Content-Type-Options", "nosniff");
```

Use `Headers.set` for single values and `add` when a header permits multiple values. Header names are case-insensitive per HTTP semantics. Never write sensitive tokens into responses or logs.

If the application returns JSON, use `application/json; charset=utf-8` and **escape/serialize JSON properly** with an appropriate library; never concatenate untrusted data directly into a string and assume it is safe JSON.

### 8.3. UTF-8 and Byte Length

When returning a Unicode string, measure the **number of UTF-8 bytes**, not `String.length()`:

```java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
exchange.sendResponseHeaders(200, bytes.length);
try (OutputStream out = exchange.getResponseBody()) {
    out.write(bytes);
}
```

`String.length()` counts UTF-16 code units. For Vietnamese or emoji, that differs from UTF-8 byte length. Writing fewer or more bytes than the declared fixed response length can abort the connection and throw `IOException`.

## 9. Easily Confused Rule: `responseLength` > 0, = 0, = -1

This is one of the most important parts of `HttpExchange`.

| `responseLength` Value | Meaning | Usage |
| --- | --- | --- |
| `> 0` | Fixed length: must write **that exact number of bytes** | Pre-computed text/JSON/bytes |
| `0` | **Chunked transfer encoding**, indeterminate length | Streaming responses |
| `-1` (or other negative) | **No response body** | `204`, `HEAD`, or empty responses |
| `HttpExchange.RSPBODY_CHUNKED` | Symbolic name for `0`, from **JDK 26** | Code targeting 26+ |
| `HttpExchange.RSPBODY_EMPTY` | Symbolic name for `-1`, from **JDK 26** | Code targeting 26+ |

**Do not pass `bytes.length` when `bytes.length == 0` thinking it means "empty body"**: `0` means a *chunked response*. For responses with no body, use `-1` in Java 17 code.

Fixed body example:

```java
byte[] body = "ready".getBytes(StandardCharsets.UTF_8);
exchange.sendResponseHeaders(200, body.length);
try (OutputStream out = exchange.getResponseBody()) {
    out.write(body);
}
```

Chunked example:

```java
exchange.sendResponseHeaders(200, 0);
try (OutputStream out = exchange.getResponseBody()) {
    out.write("part-A|".getBytes(StandardCharsets.UTF_8));
    out.write("part-B".getBytes(StandardCharsets.UTF_8));
}
```

No-content example:

```java
exchange.sendResponseHeaders(204, -1);
```

These three snippets belong inside a handler that has `exchange`. `HttpExchange.close()` or closing the output stream completes the request/response. For a chunked response, the output stream **must be closed** to send the terminating chunk.

## 10. Handling HTTP Methods: GET, HEAD, POST, 405, 413

`HttpServer` does not restrict methods just because a handler is named `/health`. The application defines it itself:

```java
if (!"GET".equals(exchange.getRequestMethod())) {
    exchange.getResponseHeaders().set("Allow", "GET");
    // send 405 Method Not Allowed
}
```

Notes:
- `GET`: should not mutate server data in unexpected ways.
- `HEAD`: like GET for retrieving metadata, **must not return a response body**. Handle the header/body contract properly.
- `POST`: may carry a body; **bound its size while reading**.
- `405 Method Not Allowed`: should include an `Allow` header listing supported methods.
- `404 Not Found`: automatically returned by the server if no context matches; handlers must also return 404 if a resource within the context does not exist.
- `413 Content Too Large`: reject bodies exceeding the limit; do not materialize the entire body before checking.

Example reading up to 64 bytes:

```java
try (InputStream input = exchange.getRequestBody()) {
    byte[] bytes = input.readNBytes(65);
    if (bytes.length > 64) {
        // Send HTTP 413; do not process the request.
        return;
    }
    // Decode as UTF-8 and validate content.
}
```

This snippet **only illustrates how to check for exceeding the limit**; the caller must send status 413 before returning (the full fixture does so). In production, do not rely solely on a `Content-Length` header that may be missing or wrong; bound the actual bytes read, and set ingress/timeouts.

If the server rejects a request before reading the entire body, the connection might not be reused. The JDK implementation may drain some bytes and close the connection depending on configuration; do not assume keep-alive always remains open.

## 11. `Filter`: Pre- and Post-Handler Processing

`HttpContext.getFilters()` lets you add filters. A filter has two basic parts:
- `description()` describes its purpose.
- `doFilter(HttpExchange exchange, Filter.Chain chain)` executes before/after the handler.

Example:

```java
HttpContext ctx = server.createContext("/api/", handler);
ctx.getFilters().add(new Filter() {
    @Override
    public String description() {
        return "Add request-local marker";
    }

    @Override
    public void doFilter(
            HttpExchange ex, Chain chain) throws IOException {
        ex.setAttribute("trace", "filter-ok");
        chain.doFilter(ex);
    }
});
```

This snippet requires `server`/`handler` and imports `HttpContext, Filter, HttpExchange, IOException`. `chain.doFilter(ex)` forwards the exchange through remaining filters and the handler. Do not call it multiple times or skip it arbitrarily.

### 11.1. What Are Filters Used For?

- Attaching a correlation ID / trace marker.
- Recording latency/metrics.
- Performing simple checks on request method or headers.
- Wrapping streams via `setStreams` when truly necessary.
- Blocking a request under a condition with an appropriate response.
- Standardizing logging without writing secrets.

Do not treat a simple filter as a full replacement for security middleware/frameworks. Authorization and quotas must be designed around trust boundaries.

### 11.2. `HttpHandlers` Since JDK 18

Java SE 26 provides utilities:
- `HttpHandlers.of(int statusCode, Headers headers, String body)`: creates a static response handler.
- `HttpHandlers.handleOrElse(Predicate<Request>, handler, fallbackHandler)`: selects a handler conditionally.

Example **for source target JDK 18+**:

```java
HttpHandler allowGet = HttpHandlers.handleOrElse(
        req -> "GET".equals(req.getRequestMethod()),
        HttpHandlers.of(
                200,
                Headers.of("Content-Type", "text/plain; charset=utf-8"),
                "ready"),
        HttpHandlers.of(
                405,
                Headers.of("Allow", "GET"),
                "method not allowed"));
```

This snippet requires imports `HttpHandler, HttpHandlers, Headers`. **Do not** include it in a `--release 17` fixture because `HttpHandlers` was introduced in JDK 18. It is a concise way to compose handlers and does not replace other validation or security checks.

## 12. Important Change in JDK 26: Per-Exchange Attributes

**This is the current detail most easily overlooked when reading older HttpServer examples.**

Before JDK 26, in the JDK's default `jdk.httpserver` implementation, `HttpExchange` attributes **shared a single attribute map** with the enclosing `HttpContext`. This created a risk of exchange data accidentally being shared across requests.

**Starting in JDK 26**, by default:
- `exchange.setAttribute("trace", value)` stores the attribute **per HttpExchange**.
- `exchange.getAttribute("trace")` reads that exchange's attribute.
- Context attributes must be accessed via **`exchange.getHttpContext().getAttributes()`**.
- System property `jdk.httpserver.attributes=context` can restore pre-JDK 26 behavior for compatibility, **not recommended as a new design pattern**.

Source: Oracle JDK 26 Release Notes and `jdk.httpserver` module summary.

### 12.1. Writing Code That Works on Both JDK 17 and 26

To store **context-scoped** configuration:

```java
HttpContext api = server.createContext("/api/", handler);
api.getAttributes().put("service", "demo-service");
```

Read it directly in the handler:

```java
Object service = exchange.getHttpContext()
        .getAttributes().get("service");
```

To store **request/exchange-scoped** metadata in a filter:

```java
exchange.setAttribute("trace", "filter-ok");
```

In the corresponding handler:

```java
Object trace = exchange.getAttribute("trace");
```

**Avoid** using `exchange.getAttribute("service")` to read context configuration. On pre-26 JDKs it might happen to work due to the shared map, but on JDK 26 by default it will no longer do so.

### 12.2. Do Not Share Request State via Context

Putting `requestId` or user identity into `HttpContext.getAttributes()` is a dangerous design because the context is shared across multiple requests and threads. Shared data must be immutable/thread-safe; request metadata should stay in exchange-specific scope.

The fixture code only sets a static marker `"filter-ok"`; since the test ran on JDK 24, it does **not** claim to have tested the new JDK 26 behavior at runtime. Version differences are verified from JDK 26 documentation, while the code deliberately reads context attributes via the explicit context API for compatibility.

## 13. Authentication: `BasicAuthenticator` Is Only a Starting Point

`BasicAuthenticator` supports HTTP Basic authentication:

```java
HttpContext restricted =
        server.createContext("/private/", handler);

restricted.setAuthenticator(
        new BasicAuthenticator("demo-only") {
            @Override
            public boolean checkCredentials(
                    String username, String password) {
                return "student".equals(username)
                        && "local-test-password".equals(password);
            }
        });
```

This snippet is **only suitable for learning/testing on loopback**. Hardcoded passwords **must never enter real applications**. For production:
- Do not send Basic credentials over **plaintext HTTP**; at minimum use end-to-end TLS.
- Store secrets in a secret store and hash credentials with an appropriate mechanism.
- Protect against brute-force, apply rate limiting, auditing, and session management.
- Check authorization **after authentication**.
- Do not treat demo credentials or `Base64` as encryption security: Base64 is merely encoding.
- Consider mTLS/token validation/gateway policies where appropriate.

Without an `Authorization` header, `BasicAuthenticator` may return HTTP 401 and a `WWW-Authenticate` challenge. In the fixture, an authenticated GET on localhost returns 200.

### 13.1. `HttpsServer` Is a Separate API

`HttpsServer` opens an HTTPS listener. Using it requires:
- `HttpsServer.create(...)`.
- `HttpsConfigurator` with an `SSLContext` configured with a certificate/private key.
- TLS versions, ciphers, certificate lifecycle, and client-auth policy if needed.
- Validation and operation of the security boundary.

Do not simply swap `HttpServer` for `HttpsServer` and expect code to automatically have trusted certificates. Never put self-signed certificate examples into production without implementing a trust policy.

### 13.2. Network Exposure

The learning snippet binds loopback. To expose to a LAN or the Internet, you must **proactively** evaluate your threat model, firewall/gateway, TLS, authentication/authorization, rate limiting, and observability. Never bind `0.0.0.0` just to "curl from another machine" when a service has sensitive endpoints.

## 14. Real Runnable Example: Server and Client in the Same JVM

A complete program will:
- Open a server on loopback with an OS-chosen port.
- Create a fixed executor with 4 threads before starting.
- Register `/health` handling GET, HEAD, and 405.
- Register `/api/` with a `Filter` and context-scoped `service` setting.
- Register `/api/health` to verify longest-prefix matching.
- Register `/echo` accepting UTF-8 POST, capped at 64 bytes, returning 413 if exceeded.
- Register `/empty` returning HTTP 204 with no body.
- Register `/chunk` returning a body with chunked encoding.
- Register `/private/` with `BasicAuthenticator` solely for loopback verification.
- Use `java.net.http.HttpClient` to execute GET/HEAD/POST and read status/body/headers.
- Verify **38 assertions**, stop the server, and shut down the executor in `finally`.

**Verification level:** Uses real HTTP connections over TCP loopback, without mocking `HttpExchange` or fabricating results. Compiled with `javac --release 17` and run on OpenJDK 24 with **38/38 PASS**.

### 14.1. File `HttpServerModuleDemo.java`

Save the exact content below as **`HttpServerModuleDemo.java`**:

```java
import com.sun.net.httpserver.BasicAuthenticator;
import com.sun.net.httpserver.Filter;
import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpContext;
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
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.atomic.AtomicInteger;

public final class HttpServerModuleDemo {
    private static int passed;

    private static void check(String label, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + label);
        System.out.println("PASS " + label);
        passed++;
    }

    private static void reply(
            HttpExchange ex, int status, String text)
            throws IOException {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        ex.getResponseHeaders().set(
                "X-Content-Type-Options", "nosniff");

        if (bytes.length == 0) {
            ex.sendResponseHeaders(status, -1);
        } else {
            ex.sendResponseHeaders(status, bytes.length);
            try (OutputStream body = ex.getResponseBody()) {
                body.write(bytes);
            }
        }
    }

    private static boolean require(
            HttpExchange ex, String method)
            throws IOException {
        if (method.equals(ex.getRequestMethod())) {
            return true;
        }
        ex.getResponseHeaders().set("Allow", method);
        reply(ex, 405, "method not allowed");
        return false;
    }

    private static HttpRequest req(
            URI uri, String method, String body) {
        HttpRequest.Builder builder =
                HttpRequest.newBuilder(uri)
                        .timeout(Duration.ofSeconds(5));

        if ("GET".equals(method)) {
            return builder.GET().build();
        }
        if ("HEAD".equals(method)) {
            return builder.method(
                    "HEAD",
                    HttpRequest.BodyPublishers.noBody())
                    .build();
        }
        if ("POST".equals(method)) {
            return builder.POST(
                    HttpRequest.BodyPublishers.ofString(
                            body, StandardCharsets.UTF_8))
                    .build();
        }
        throw new IllegalArgumentException(method);
    }

    private static HttpResponse<String> send(
            HttpClient client,
            URI uri,
            String method,
            String body) throws Exception {
        return client.send(
                req(uri, method, body),
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        ExecutorService workers =
                Executors.newFixedThreadPool(4);

        HttpServer server = HttpServer.create(
                new InetSocketAddress(
                        InetAddress.getLoopbackAddress(), 0),
                16);

        AtomicInteger filterCalls = new AtomicInteger();
        AtomicInteger echoCalls = new AtomicInteger();

        server.createContext("/health", ex -> {
            try (ex) {
                if ("HEAD".equals(ex.getRequestMethod())) {
                    ex.getResponseHeaders().set(
                            "Content-Type",
                            "text/plain; charset=utf-8");
                    ex.sendResponseHeaders(200, -1);
                    return;
                }

                if (!require(ex, "GET")) return;
                reply(ex, 200, "ready");
            }
        });

        HttpContext api =
                server.createContext("/api/", ex -> {
            try (ex) {
                if (!require(ex, "GET")) return;

                String service = String.valueOf(
                        ex.getHttpContext()
                                .getAttributes()
                                .get("service"));

                String marker = String.valueOf(
                        ex.getAttribute("trace"));

                reply(ex, 200,
                        "api;service=" + service
                        + ";trace=" + marker);
            }
        });

        api.getAttributes().put("service", "demo-service");
        api.getFilters().add(new Filter() {
            @Override
            public String description() {
                return "Adds request-local marker";
            }

            @Override
            public void doFilter(
                    HttpExchange ex, Chain chain)
                    throws IOException {
                filterCalls.incrementAndGet();
                ex.setAttribute("trace", "filter-ok");
                chain.doFilter(ex);
            }
        });

        server.createContext("/api/health", ex -> {
            try (ex) {
                if (!require(ex, "GET")) return;
                reply(ex, 200, "api-ready");
            }
        });

        server.createContext("/echo", ex -> {
            try (ex) {
                if (!require(ex, "POST")) return;
                echoCalls.incrementAndGet();

                byte[] bytes;
                try (InputStream in = ex.getRequestBody()) {
                    bytes = in.readNBytes(65);
                }
                if (bytes.length > 64) {
                    reply(ex, 413, "payload too large");
                    return;
                }
                reply(ex, 200, "echo:"
                        + new String(bytes,
                                StandardCharsets.UTF_8));
            }
        });

        server.createContext("/empty", ex -> {
            try (ex) {
                if (!require(ex, "GET")) return;
                ex.sendResponseHeaders(204, -1);
            }
        });

        server.createContext("/chunk", ex -> {
            try (ex) {
                if (!require(ex, "GET")) return;

                ex.getResponseHeaders().set(
                        "Content-Type",
                        "text/plain; charset=utf-8");

                // 0 means chunked, NOT empty response.
                ex.sendResponseHeaders(200, 0);

                try (OutputStream out =
                        ex.getResponseBody()) {
                    out.write("part-A|".getBytes(
                            StandardCharsets.UTF_8));
                    out.write("part-B".getBytes(
                            StandardCharsets.UTF_8));
                }
            }
        });

        HttpContext restricted =
                server.createContext("/private/", ex -> {
            try (ex) {
                if (!require(ex, "GET")) return;
                reply(ex, 200, "secret-demo");
            }
        });

        // Demo credentials for loopback tests ONLY.
        restricted.setAuthenticator(
                new BasicAuthenticator("demo-only") {
            @Override
            public boolean checkCredentials(
                    String username,
                    String password) {
                return "student".equals(username)
                        && "local-test-password".equals(password);
            }
        });

        server.setExecutor(workers);
        server.start();

        try {
            int port = server.getAddress().getPort();
            URI base = URI.create(
                    "http://127.0.0.1:" + port);

            HttpClient client = HttpClient.newBuilder()
                    .version(
                            HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(5))
                    .build();

            check("module-is-present",
                    ModuleLayer.boot()
                            .findModule("jdk.httpserver")
                            .isPresent());
            check("loopback-ephemeral-address",
                    port > 0
                    && server.getAddress().getAddress()
                            .isLoopbackAddress());
            check("executor-configured",
                    server.getExecutor() == workers);

            HttpResponse<String> health = send(
                    client, base.resolve("/health"),
                    "GET", "");
            check("get-health-200",
                    health.statusCode() == 200);
            check("health-body",
                    health.body().equals("ready"));
            check("health-utf8-contenttype",
                    health.headers().firstValue(
                            "content-type").orElse("")
                            .contains("utf-8"));
            check("health-http11",
                    health.version()
                            == HttpClient.Version.HTTP_1_1);

            HttpResponse<String> head = send(
                    client, base.resolve("/health"),
                    "HEAD", "");
            check("head-200",
                    head.statusCode() == 200);
            check("head-without-body",
                    head.body().isEmpty());

            HttpResponse<String> wrong = send(
                    client, base.resolve("/health"),
                    "POST", "");
            check("method-405",
                    wrong.statusCode() == 405);
            check("method-allow-header",
                    wrong.headers().firstValue("allow")
                            .orElse("").equals("GET"));

            HttpResponse<String> apiParent = send(
                    client, base.resolve("/api/items"),
                    "GET", "");
            check("prefix-context-matches",
                    apiParent.statusCode() == 200);
            check("context-attributes-read-directly",
                    apiParent.body().contains(
                            "service=demo-service"));
            check("filter-populates-exchange-attribute",
                    apiParent.body().contains(
                            "trace=filter-ok"));
            check("api-filter-called",
                    filterCalls.get() == 1);

            HttpResponse<String> child = send(
                    client, base.resolve("/api/health"),
                    "GET", "");
            check("longest-prefix-context",
                    child.body().equals("api-ready"));
            check("child-no-parent-filter",
                    filterCalls.get() == 1);

            HttpResponse<String> caseVariant = send(
                    client, base.resolve("/api/HEALTH"),
                    "GET", "");
            check("context-case-sensitive",
                    caseVariant.body().contains(
                            "service=demo-service"));
            check("parent-filter-on-case-variant",
                    filterCalls.get() == 2);

            HttpResponse<String> notFound = send(
                    client, base.resolve("/unknown"),
                    "GET", "");
            check("missing-context-404",
                    notFound.statusCode() == 404);

            String unicode = "Xin chào 🌿";
            HttpResponse<String> echo = send(
                    client, base.resolve("/echo"),
                    "POST", unicode);
            check("post-echo-200",
                    echo.statusCode() == 200);
            check("post-utf8-body",
                    echo.body().equals(
                            "echo:" + unicode));
            check("post-handler-called",
                    echoCalls.get() == 1);

            HttpResponse<String> tooLarge = send(
                    client, base.resolve("/echo"),
                    "POST", "x".repeat(65));
            check("post-overlimit-413",
                    tooLarge.statusCode() == 413);
            check("post-overlimit-message",
                    tooLarge.body().equals(
                            "payload too large"));

            HttpResponse<String> echoWrong = send(
                    client, base.resolve("/echo"),
                    "GET", "");
            check("echo-get-405",
                    echoWrong.statusCode() == 405);
            check("echo-handler-not-called-on-get",
                    echoCalls.get() == 2);

            HttpResponse<String> empty = send(
                    client, base.resolve("/empty"),
                    "GET", "");
            check("no-content-204",
                    empty.statusCode() == 204);
            check("no-content-empty-body",
                    empty.body().isEmpty());

            HttpResponse<String> chunk = send(
                    client, base.resolve("/chunk"),
                    "GET", "");
            check("chunked-200",
                    chunk.statusCode() == 200);
            check("chunked-body",
                    chunk.body().equals("part-A|part-B"));
            check("chunked-transfer-encoding",
                    chunk.headers().firstValue(
                            "transfer-encoding")
                            .orElse("")
                            .equalsIgnoreCase("chunked"));

            HttpResponse<String> unauthorized = send(
                    client, base.resolve("/private/"),
                    "GET", "");
            check("basic-auth-401",
                    unauthorized.statusCode() == 401);
            check("basic-auth-challenge",
                    unauthorized.headers()
                            .firstValue("www-authenticate")
                            .orElse("").startsWith("Basic"));

            String credentials =
                    Base64.getEncoder().encodeToString(
                            "student:local-test-password"
                                    .getBytes(
                                            StandardCharsets.UTF_8));

            HttpRequest authed = HttpRequest.newBuilder(
                    base.resolve("/private/"))
                    .timeout(Duration.ofSeconds(5))
                    .header(
                            "Authorization",
                            "Basic " + credentials)
                    .GET()
                    .build();

            HttpResponse<String> privateOk = client.send(
                    authed,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            check("basic-auth-200-on-loopback",
                    privateOk.statusCode() == 200);
            check("basic-auth-returned-demo-response",
                    privateOk.body().equals("secret-demo"));

            check("filter-count-is-context-local",
                    filterCalls.get() == 2);
            check("module-name",
                    HttpServer.class.getModule().getName()
                            .equals("jdk.httpserver"));

            System.out.println("passed=" + passed);
        } finally {
            server.stop(1);
            workers.shutdownNow();
        }
    }
}
```

### 14.2. Compiling and Running

```bash
javac --release 17 --add-modules jdk.httpserver -encoding UTF-8 HttpServerModuleDemo.java
java --add-modules jdk.httpserver HttpServerModuleDemo
```

These commands work in PowerShell, Linux, or macOS with JDK 17+. The port is chosen by the OS, so no source edit is needed. The server binds loopback only and accepts no direct connections from external networks. The client uses HTTP/1.1; no certificates/TLS are required because this is **a local-machine demo only**.

### 14.3. Exact Verified Stdout

```text
PASS module-is-present
PASS loopback-ephemeral-address
PASS executor-configured
PASS get-health-200
PASS health-body
PASS health-utf8-contenttype
PASS health-http11
PASS head-200
PASS head-without-body
PASS method-405
PASS method-allow-header
PASS prefix-context-matches
PASS context-attributes-read-directly
PASS filter-populates-exchange-attribute
PASS api-filter-called
PASS longest-prefix-context
PASS child-no-parent-filter
PASS context-case-sensitive
PASS parent-filter-on-case-variant
PASS missing-context-404
PASS post-echo-200
PASS post-utf8-body
PASS post-handler-called
PASS post-overlimit-413
PASS post-overlimit-message
PASS echo-get-405
PASS echo-handler-not-called-on-get
PASS no-content-204
PASS no-content-empty-body
PASS chunked-200
PASS chunked-body
PASS chunked-transfer-encoding
PASS basic-auth-401
PASS basic-auth-challenge
PASS basic-auth-200-on-loopback
PASS basic-auth-returned-demo-response
PASS filter-count-is-context-local
PASS module-name
passed=38
```

**Content QA:** The program was compiled with `javac --release 17` and run on OpenJDK 24, with **38/38 assertions PASS**, covering real HTTP, Unicode data, and the described endpoints. Specific ports/timings are omitted to avoid nondeterministic values.

### 14.4. Explanation of Key Results

| Group | Test | What Was Verified |
| --- | --- | --- |
| Module | `module-is-present`, `module-name` | Class resides in `jdk.httpserver` |
| Port | `loopback-ephemeral-address` | Not exposed on LAN; OS selects port |
| Executor | `executor-configured` | Server uses the provided executor |
| GET | `get-health-200` | HTTP 200 response |
| UTF-8 | `health-utf8-contenttype`, `post-utf8-body` | Body/headers use the proper encoding |
| HEAD | `head-200`, `head-without-body` | Returns no response body |
| Method | `method-405`, `method-allow-header` | Rejects method, includes `Allow` |
| Context routing | `longest-prefix-context` | Specific context wins over general prefix |
| Case | `context-case-sensitive` | `/api/HEALTH` differs from `/api/health` |
| 404 | `missing-context-404` | No matching context |
| Filter | `filter-populates-exchange-attribute` | Filter metadata reaches the handler |
| Context attrs | `context-attributes-read-directly` | Reads config via `getHttpContext().getAttributes()` |
| POST | `post-echo-200` | UTF-8 body read and echoed |
| Size limit | `post-overlimit-413` | Rejects bodies exceeding 64 bytes |
| 204 | `no-content-204` | Empty body with `-1` |
| Chunked | `chunked-transfer-encoding` | `responseLength=0` produces chunked encoding |
| Basic auth | `basic-auth-401`, `basic-auth-200-on-loopback` | Authorization challenge and demo credentials |
| Cleanup | `passed=38` in `finally` flow | Server stopped and executor shut down after tests |

### 14.5. What the Fixture Does NOT Prove

- Does not benchmark throughput or latency under heavy load.
- Does not prove `HttpServer` is a production-grade API gateway.
- Does not test HTTPS certificates/mTLS or HTTP/2; HTTP/1.1 loopback only.
- Does not test Basic authentication security over a public network; **never use demo credentials outside localhost**.
- Does not measure timeouts/Slowloris, queue overload, or rate limiting; separate configuration and integration tests are required.
- Does not run on JDK 26; the JDK 26 attribute map change is verified from **official documentation**, not mislabeled as a JDK 24 fixture runtime result.

## 15. `jwebserver`: Quick Local File Serving Since JDK 18+

`jwebserver` is the CLI tool for the **Java Simple Web Server**. Per the JDK 26 tool guide:
- Serves **static files/directory listings** only.
- Handles **GET** and **HEAD** only.
- Supports **HTTP/1.1** only; **no HTTPS and no HTTP/2**.
- Binds **loopback** by default, port **8000**, current working directory.
- Serves a chosen directory hierarchy; hidden/symlink behavior follows implementation docs.
- Intended only for prototyping/testing/debugging; do not expose files containing sensitive data.

Example in a directory you control:

```bash
jwebserver -b 127.0.0.1 -p 8000 -d ./public -o info
```

If `./public` does not exist, create it first. Stop the tool with `Ctrl+C`. To view help:

```bash
jwebserver --help
```

Or run the module main class:

```bash
java -m jdk.httpserver
```

**Do not** bind `0.0.0.0` just to quickly share an entire project directory containing secrets. The tool may return a directory listing; it defaults to the current directory if `-d` is omitted.

### 15.1. Distinguishing `jwebserver` and `HttpServer`

| Aspect | `jwebserver` | Programmatic `HttpServer` |
| --- | --- | --- |
| Launched via | CLI | Java source |
| Create custom endpoints | No | Yes, via `HttpHandler` |
| GET/HEAD | Yes | Depends on handler code |
| POST/PUT | Not intended for dynamic handling | Programmable |
| Serve static files | Yes | Write yourself or use `SimpleFileServer` |
| HTTPS | No | Via `HttpsServer` |
| Module | `jdk.httpserver` | `jdk.httpserver` |
| Purpose | Development/test | Embedded/test/small HTTP service |

### 15.2. `SimpleFileServer` Since JDK 18+

With Java 18+:

```java
HttpServer files = SimpleFileServer.createFileServer(
        new InetSocketAddress(
                InetAddress.getLoopbackAddress(), 8080),
        Path.of("public").toAbsolutePath().normalize(),
        SimpleFileServer.OutputLevel.INFO);
files.start();
```

This snippet must be placed in a method with imports `HttpServer`, `SimpleFileServer`, `InetAddress`, `InetSocketAddress`, and `Path`. It serves files in the specified directory and is **for development/testing only**, not a production file CDN.

`SimpleFileServer.createFileHandler(root)` returns an `HttpHandler`; `createOutputFilter(output, level)` creates a logging filter. With JDK 18+, it can be combined with `HttpHandlers.handleOrElse` to add custom method handling, but authorization and path security must be checked if clients are allowed to write files.

## 16. Resource Limits Related to the Default HTTP Server

Java SE 26 module documentation lists several **JDK-specific system properties** of the default implementation. Examples:

| Property | Meaning | Documented Default in JDK 26 Docs |
| --- | --- | --- |
| `jdk.httpserver.maxConnections` | Number of open TCP connections (active+idle) | `-1` (unlimited by this property) |
| `sun.net.httpserver.maxIdleConnections` | Number of keep-alive idle connections | `200` |
| `sun.net.httpserver.idleInterval` | Duration an idle connection is kept | `30s` |
| `sun.net.httpserver.drainAmount` | Maximum remaining request body bytes auto-discarded to consider connection reuse | `65536` |
| `sun.net.httpserver.maxReqHeaders` | Maximum number of header fields | `200` |
| `sun.net.httpserver.maxReqHeaderSize` | Total size of the header section | `393216` bytes |
| `sun.net.httpserver.maxReqTime` | Maximum time to read request headers/body, in milliseconds | `-1` (unlimited by this property) |
| `sun.net.httpserver.maxRspTime` | Maximum time to send response headers/body, in milliseconds | `-1` (unlimited by this property) |
| `sun.net.httpserver.nodelay` | `TCP_NODELAY` configuration | `false` |

**These are implementation-specific settings of the JDK default provider**, not portable constants or contracts for every `HttpServerProvider`. Values/defaults may change between JDK versions. They can be set with `-Dname=value` at JVM startup; read the module docs for your runtime before deploying.

These limits **do not replace**:
- Per-endpoint POST maximum body byte counts.
- Authentication and authorization.
- Business-logic request processing deadlines.
- Downstream/database timeouts.
- Rate limiting and total memory/threads/backpressure.
- Payload format/schema validation.
- Reverse proxy limits.

In particular, `sun.net.httpserver.maxReqTime` and `maxRspTime` default to negative values (no corresponding limit enforced) in JDK 26 docs. If exposing a service with untrusted clients, you must proactively establish network/security policies. Do not assume all limits are enabled by default.

## 17. Exception Handling in `HttpHandler`

A handler may encounter:
- `IOException` when the client disconnects or socket read/write fails.
- `IllegalArgumentException` when parameters/routes/headers are invalid.
- JSON/data parsing errors in business code.
- Timeouts from downstream services.
- `RuntimeException` from bugs.

### 17.1. Returning Intentional Status Codes

Before calling `sendResponseHeaders()`, the server can decide to return an appropriate HTTP 400/401/403/404/405/413/500. Once headers are sent, **do not** attempt to send a second response on the same exchange.

Pattern:

```java
try (exchange) {
    // Validate and process; send response only once.
} catch (IOException socketFailure) {
    // Client disconnected or I/O failed; log safely and finish.
}
```

This is a snippet. Do not catch `Exception` and return `exception.toString()` or a stack trace in the HTTP response, as it can leak secrets and internal system details. Use a correlation ID, error code, and redacted logging.

### 17.2. Closing the Exchange to Prevent Resource Leaks

`HttpExchange` implements `AutoCloseable`. Using `try (exchange) { ... }` closes both request and response streams when the handler exits. If the body was already written and `OutputStream` closed, closing the exchange afterward is safe per the API lifecycle.

If the exchange is closed before the full request body is read, the TCP connection might not be reusable, but that is an acceptable trade-off when the application intentionally rejects an oversized body.

### 17.3. Do Not Block Indefinitely in a Handler

Even a small server can stall due to thread exhaustion:
- Calling external services without timeouts.
- Reading an unbounded body while the client sends indefinitely.
- Holding synchronized/global locks for too long.
- Waiting on tasks in the same executor, causing deadlock.
- Failing to handle client aborts.

Set timeouts on outbound `HttpClient`, database query timeouts, ingress request time/size budgets, and a bounded executor for real operating environments.

## 18. Common Mistakes

**1. Thinking the server module is `java.net.http`.**  
`java.net.http` is the HTTP **client**; the server is `jdk.httpserver`.

**2. Using internal `sun.net.httpserver.*` classes.**  
No. Use the module's public `com.sun.net.httpserver.*` API.

**3. Omitting `requires jdk.httpserver` in a named module.**  
Modular applications must declare the dependency properly.

**4. Assuming `HttpServer.create(...)` is already listening.**  
You must call `server.start()`.

**5. Calling `setExecutor` after `start()`.**  
The API throws `IllegalStateException`. Configure the executor before starting.

**6. Failing to shut down a self-created executor after `server.stop()`.**  
This can leave non-daemon worker threads alive, preventing JVM exit.

**7. Trying to start a stopped `HttpServer` again.**  
Once stopped, the instance cannot be reused; create a new one.

**8. Thinking `backlog=16` means at most 16 concurrent requests.**  
Backlog pertains to the TCP accept queue, not an HTTP request concurrency cap.

**9. Accidentally binding all interfaces.**  
Use explicit loopback for local tests unless network requirements and protections are clearly established.

**10. Registering a path and assuming HTTP methods are automatically protected.**  
You must check GET/HEAD/POST or use a conditional handler.

**11. Using `"/admin"` thinking it will not match `"/administrator"`.**  
Context matching is literal prefix; use `"/admin/"` if you want directory-style paths.

**12. Misunderstanding longest-prefix matching.**  
`/api/health` wins over `/api/` when requesting that exact lowercase path.

**13. Assuming request URI paths are always normalized/decoded.**  
No. Validate raw/decoded paths against a security policy before file access.

**14. Using `String.length()` as the HTTP fixed response length.**  
Wrong for UTF-8 Unicode; use `bytes.length`.

**15. Passing `0` to `sendResponseHeaders` to return an empty body.**  
`0` means chunked; use `-1` for no body in Java 17.

**16. Calling `getResponseBody().write(...)` before `sendResponseHeaders(...)`.**  
Violates the API lifecycle.

**17. Failing to close the output stream when using chunked encoding.**  
The client may hang waiting for the end of the response.

**18. Failing to read/close the request body.**  
Reduces connection reuse or leaks resources.

**19. Reading the entire POST body before checking its size.**  
Causes memory exhaustion; use bounded reads and ingress limits.

**20. Treating Basic Auth over plaintext HTTP as secure.**  
Basic credentials are only Base64-encoded; require TLS or restrict to local demos.

**21. Treating user authentication as sufficient for every endpoint.**  
Authorization per user/role/resource is required.

**22. Omitting `Allow` when returning 405.**  
HTTP clients cannot easily tell which methods are supported.

**23. Returning internal stack traces/exceptions in responses.**  
May leak secrets, paths, configuration, or service tokens.

**24. Using `exchange.getAttribute("service")` to read a context attribute on JDK 26.**  
JDK 26 defaults to a per-exchange map; read via `exchange.getHttpContext().getAttributes()`.

**25. Putting request IDs or user identities into `context.getAttributes()`.**  
Context is shared across requests; risks data leaks and cross-request data races.

**26. Enabling `jdk.httpserver.attributes=context` and treating it as the recommended pattern for new code.**  
That is a compatibility switch to restore old behavior; do not design new code to depend on it.

**27. Using `HttpExchange.RSPBODY_EMPTY` in code targeting Java 17.**  
That constant was added in JDK 26; Java 17 code uses `-1`.

**28. Using `HttpHandlers` / `SimpleFileServer` while compiling for target Java 17.**  
Those two utilities are from JDK 18; raise the target/runtime or use the basic API.

**29. Treating `jwebserver` as a public HTTPS/HTTP2 production server.**  
Per JDK 26 tool docs, it is an HTTP/1.1 static file server for testing/dev, supporting GET/HEAD only.

**30. Assuming `HttpServer` has built-in bounded request rates and comprehensive timeouts.**  
You must configure ingress/threads/body/timeouts yourself.

**31. Sharing mutable maps/lists across handlers without synchronization.**  
The executor uses multiple threads; use thread-safe state.

**32. Testing only the handler directly without sending real HTTP requests.**  
Can miss status/header/protocol/transfer-encoding bugs; use `HttpClient` loopback integration tests.

**33. Not testing 404, 405, 413, HEAD, and empty/chunked responses.**  
Endpoints can easily break HTTP semantics even when GET succeeds.

**34. Failing to restrict the file-serving root and filesystem permissions when using `SimpleFileServer`.**  
Never serve a whole directory containing secrets.

**35. Using `HttpsServer` without properly configuring certificates/TLS.**  
HTTPS requires an `SSLContext` and certificate lifecycle; security does not appear automatically.

## 19. Checklist for Deployment and JDK Upgrades

- [ ] Choose `jdk.httpserver` only when needs are genuinely small/embedded/testing.
- [ ] Use the public `com.sun.net.httpserver` API; avoid internals.
- [ ] Include `requires jdk.httpserver` in `module-info.java` if using a named module.
- [ ] Bind loopback in tests; choose network interfaces intentionally.
- [ ] Initialize contexts/filters/authenticator/executor **before starting**.
- [ ] Understand longest literal prefix and case-sensitive path matching.
- [ ] Validate methods and status codes properly; send `Allow` for 405.
- [ ] Use UTF-8 and **byte length** when sending fixed-length bodies.
- [ ] Distinguish `responseLength: >0` fixed, `0` chunked, `-1` no body.
- [ ] Close request/response streams and exchanges.
- [ ] Bound request bytes/headers/time/depth and concurrency.
- [ ] Never hardcode secrets or allow Basic auth over public HTTP.
- [ ] Use context attributes for shared config and exchange attributes for request metadata.
- [ ] When upgrading to JDK 26, check the per-exchange attribute map change.
- [ ] Do not rely long-term on the compatibility property `jdk.httpserver.attributes=context`.
- [ ] Log safely with correlation IDs; never log credentials or raw bodies.
- [ ] Choose HTTPS/reverse proxy for external network exposure.
- [ ] Stop the server and shut down the executor; create a new instance to restart.
- [ ] Run integration tests on the target JDK/provider matching your deployment environment.
- [ ] Do not treat `jwebserver`/`SimpleFileServer` as a hardened production web server.

## 20. Review Questions

**1. Which module does `HttpServer` belong to?**  
`jdk.httpserver`.

**2. Is `java.net.http.HttpClient` a server API?**  
No. It is a client; the server-side API is in `com.sun.net.httpserver`.

**3. What directive does a named module need?**  
`requires jdk.httpserver;`.

**4. Can a server start listening without calling `start()`?**  
No. `create`/`bind` does not start it.

**5. How do you avoid port conflicts during tests?**  
Bind `port=0`, and retrieve the actual port via `server.getAddress().getPort()`.

**6. Why bind loopback in demos?**  
To avoid accidentally exposing the service over the network.

**7. How does `HttpContext` choose a handler?**  
By **longest literal matching path prefix**, case-sensitively.

**8. Can context `"/api"` match `"/apiX"`?**  
Yes, because it is a literal prefix; consider using `"/api/"`.

**9. Will a POST request to a GET-only handler be blocked automatically by the server?**  
No. The handler or a conditional policy must return 405.

**10. Does `sendResponseHeaders(200, 0)` mean an empty body?**  
No. It selects chunked transfer encoding.

**11. What should be used to return 204 no body in Java 17?**  
`sendResponseHeaders(204, -1)`.

**12. Why use `bytes.length` instead of `text.length()`?**  
Because HTTP fixed body length counts **bytes**, and UTF-8 can use multiple bytes per character.

**13. When must the executor be set?**  
Before `start()`.

**14. After `stop(delay)`, can the same `HttpServer` be restarted?**  
No. Create a new server instance.

**15. Can request code via `HttpExchange.getAttribute` fetch context attributes by default on JDK 26?**  
Do not rely on that. JDK 26 defaults to per-exchange; read shared context attributes via `exchange.getHttpContext().getAttributes()`.

**16. What is `jdk.httpserver.attributes=context` used for?**  
Restoring pre-JDK 26 shared attributes behavior; it is a compatibility switch.

**17. Which version introduced `HttpHandlers` and `SimpleFileServer`?**  
JDK 18.

**18. When were the symbolic constants `RSPBODY_EMPTY/CHUNKED` added?**  
JDK 26.

**19. Does `jwebserver` support HTTPS and HTTP/2?**  
No. It serves static files over HTTP/1.1, primarily for development/testing.

**20. Why does the `BasicAuthenticator` demo run on loopback only?**  
Basic auth over plaintext HTTP does not protect credentials on the network; the demo is not a production policy.

**21. What should be done when a POST body is too large?**  
Perform bounded reads, return 413, close the exchange properly, and apply ingress limits.

**22. Does `HttpServer` include a built-in rate limiter and full business request limits?**  
No. Separate gateway/limits/executor/backpressure and monitoring are needed.

**23. What does 38/38 PASS prove?**  
The Java 17 HTTP server fixture worked on OpenJDK 24 for the tested requests and responses. It does not prove production throughput or security.

## 21. Current Java SE 26 Documentation

- [Java SE 26 — `jdk.httpserver` module summary](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/module-summary.html): module purpose, system properties, and JDK 26 attribute map changes.
- [Java SE 26 — `HttpServer`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): create/bind, contexts, longest-prefix matching, executor, start/stop, and backlog.
- [Java SE 26 — `HttpExchange`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): lifecycle, status, streams, and `RSPBODY_EMPTY/CHUNKED`.
- [Java SE 26 — `HttpContext`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpContext.html): filters, authenticator, and context attributes.
- [Java SE 26 — `HttpHandler`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandler.html): request handlers.
- [Java SE 26 — `Filter`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/Filter.html): request pre/post processing.
- [Java SE 26 — `Headers`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/Headers.html): multi-value HTTP headers.
- [Java SE 26 — `BasicAuthenticator`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/BasicAuthenticator.html): basic auth mechanism.
- [Java SE 26 — `HttpsServer`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsServer.html): TLS-enabled HTTP server.
- [Java SE 26 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): file server for testing/development.
- [Java SE 26 — `HttpHandlers`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandlers.html): static/conditional handler factories.
- [Java SE 26 — `jwebserver` tool guide](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jwebserver.html): flags, loopback defaults, static GET/HEAD only, and HTTP/1.1.
- [Oracle JDK 26 Release Notes — HttpContext Attributes No Longer Shared with HttpExchange by Default](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): JDK 26 `jdk.httpserver.attributes` change.
- [Java SE 26 — `java.net.http.HttpClient`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): client used to test the HTTP server.

**Summary:** `HttpServer` in `jdk.httpserver` remains a public JDK API useful for **lightweight HTTP servers and local integration tests**. Declare the module properly, configure contexts/executor before starting, bound and close streams, distinguish response length modes, understand longest-prefix routing, and note that **JDK 26 separates exchange attributes from context attributes by default**. `SimpleFileServer`/`jwebserver` make sharing static files quick during development, but they are not a secure, high-performance production web gateway choice.
