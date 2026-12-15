# The `jdk.httpserver` Module and Public APIs in `com.sun.net.httpserver`

> **Chapter:** SimpleFileServer API  
> **Scope:** Java 18 and later, focusing on APIs still present in modern JDKs. `SimpleFileServer`, `HttpHandlers`, and the `jwebserver` tool were added in Java 18; the `jdk.httpserver` module and foundational HTTP server components existed earlier.

## 1. Why understand the `jdk.httpserver` module?

When developing Java applications, sometimes you only need to serve a directory of HTML/CSS/JavaScript to test a UI, share files on a development machine, or create a small HTTP endpoint for integration testing. Java 18 provides `SimpleFileServer` to handle these scenarios with less code, built on top of the HTTP server APIs already included in the JDK.

Those components live in the **`jdk.httpserver` module**:

- `com.sun.net.httpserver`: public types for receiving HTTP/HTTPS requests, routing, handling requests/responses, creating file servers, composing handlers, and adding filters.
- `com.sun.net.httpserver.spi`: **Service Provider Interface (SPI)**, mainly used when you need to provide a custom HTTP server implementation via `HttpServerProvider`.

These are **JDK-specific APIs**, not part of the standard Java SE API set. Even though the package names start with `com.sun`, both packages above are **publicly exported** by the `jdk.httpserver` module. With them, applications do not need to use `--add-exports` to bypass module encapsulation. Do not equate these exported APIs with internal `sun.*` or `jdk.internal.*` classes.

> **Choose the right tool:** `SimpleFileServer` and `jwebserver` are designed for **testing, development, and debugging**. They do not replace application servers or content-serving solutions with full access control, security, and production operations.

## 2. Declaring the dependency and inspecting the API

If the application is a **named module** (with `module-info.java`), declare:

```java
module demo.fileserver {
    requires jdk.httpserver;
}
```

Classes in a named module must belong to a named package; this is only an example of a module descriptor. In applications running on the traditional classpath, you can import APIs from `com.sun.net.httpserver` directly when using a JDK that includes this module.

You can check the JDK in use:

```bash
java --list-modules
javap --module jdk.httpserver com.sun.net.httpserver.SimpleFileServer
```

The first command lists available modules; look for `jdk.httpserver`. The second command displays the API signature of `SimpleFileServer` on the exact JDK being run. Custom runtimes packaged with `jlink` might not contain this module if the developer did not include it in the image.

## 3. Map of public APIs

To read the Javadoc more easily, distinguish between **server** (accepts connections), **context** (matches paths), **handler** (processes requests), **exchange** (one request/response round trip), and **filter** (pre/post-handler processing).

| Component | Role and use case |
| --- | --- |
| `HttpServer` | Creates and manages an HTTP server; configures address, `HttpContext`, `Executor`; calls `start()`/`stop(int)`. |
| `HttpsServer`, `HttpsConfigurator`, `HttpsParameters`, `HttpsExchange` | Extensions for HTTPS/TLS; TLS must be configured properly. `SimpleFileServer` does **not** create an HTTPS server on its own. |
| `HttpContext` | Associates a URI path with an `HttpHandler`, a filter list, and configuration for the context. |
| `HttpHandler` | Functional interface implementing `handle(HttpExchange)` to process a single HTTP exchange. |
| `HttpExchange` | Reads method, URI, headers, and request body; sets response headers, status code, and writes the response body. |
| `Headers` | Collection of HTTP headers; `getFirst`, `set`, and `add` are convenient when reading/writing headers. |
| `Request` | Interface for observing request state; used in predicates of `HttpHandlers` and `Filter.adaptRequest`. |
| `HttpHandlers` | Composes handlers via `handleOrElse(...)`; creates static responses via `of(...)`. |
| `Filter` | Adds pre/post-handler operations, such as logging or attaching response headers; includes `beforeHandler`, `afterHandler`, and `adaptRequest`. |
| `Authenticator`, `BasicAuthenticator`, `HttpPrincipal` | Authentication components of the HTTP server API; must be explicitly configured if the application requires authentication. |
| `SimpleFileServer` | Creates a complete file server, file handler, or logging filter from the built-in APIs. |
| `SimpleFileServer.OutputLevel` | Controls logging verbosity: `NONE`, `INFO`, `VERBOSE`. |

`com.sun.net.httpserver.spi.HttpServerProvider` resides in the separately exported SPI package. Typical applications use the default provider through `HttpServer.create(...)` and do not need to implement the SPI themselves.

General processing flow:

```text
HTTP client
    │ request
    ▼
HttpServer ── finds HttpContext matching URI path
    │
    ▼
Filters attached to context (before handler)
    │
    ▼
HttpHandler.handle(HttpExchange)
    │       └─ reads request, sends status/headers/body
    ▼
Filters after handler (if any)
    │
    ▼
HTTP response to client
```

Note that `HttpServer` selects the context with the **longest matching path prefix**, matched case-sensitively. For example, `/health` takes precedence over `/`, but a `/api` context also matches the path `/apix`; if you need a `/api/` scope, choose the path and check the path accordingly.

## 4. The three factory methods of `SimpleFileServer`

`SimpleFileServer` is a `final class` providing three **static factory methods** instead of forcing applications to implement each class themselves:

| Method | Return value | When to use |
| --- | --- | --- |
| `createFileServer(InetSocketAddress, Path, OutputLevel)` | `HttpServer` | When you want an immediately usable file server with context `/` and logging at the chosen level. |
| `createFileHandler(Path)` | `HttpHandler` | When you want to integrate file serving into an existing `HttpServer` and routing setup. |
| `createOutputFilter(OutputStream, OutputLevel)` | `Filter` | When you want to attach HTTP exchange logging to a specific context. |

For both `createFileServer` and `createFileHandler`, **`rootDirectory` must be an absolute path that exists, is a directory, and is readable**. Otherwise, the API throws `IllegalArgumentException`. You can convert a relative path to an absolute one using `Path.of("public").toAbsolutePath().normalize()`, though the `public` directory must still be created beforehand.

### 4.1. Creating a file server directly

Create a `public` directory next to where you run the program and place an `index.html` file inside it. Save the snippet below in `FileServerDemo.java`:

```java
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import com.sun.net.httpserver.SimpleFileServer.OutputLevel;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.file.Path;

public class FileServerDemo {
    public static void main(String[] args) {
        Path root = Path.of("public").toAbsolutePath().normalize();
        InetSocketAddress address =
                new InetSocketAddress(InetAddress.getLoopbackAddress(), 8000);

        HttpServer server =
                SimpleFileServer.createFileServer(address, root, OutputLevel.INFO);

        server.start(); // The factory returns a server that is NOT yet started.
        System.out.println("File server is running on port 8000");
    }
}
```

Compile and run with **JDK 18 or later**:

```bash
javac FileServerDemo.java
java FileServerDemo
```

From another terminal, test:

```bash
curl -i http://localhost:8000/index.html
curl -I http://localhost:8000/index.html
curl -i -X POST http://localhost:8000/index.html
```

The first two requests use `GET` and `HEAD`. The last request uses `POST`, so the file handler returns **405 Method Not Allowed**. If the file does not exist, the handler returns an appropriate error (typically `404`). When the URL points to a directory, the file handler can return an **HTML directory listing**: do not assume it will automatically serve `index.html` like a web server with its own directory index mechanism.

`OutputLevel.INFO` produces informational logs. `OutputLevel.VERBOSE` adds request/response headers and the absolute path of the resource; avoid enabling verbose logging if headers contain sensitive data. `OutputLevel.NONE` causes `createFileServer` to produce no logs. Note that `createOutputFilter(...)` **does not accept `OutputLevel.NONE`**; if you do not want logging, do not attach the filter.

### 4.2. Attaching a file handler to a server with custom endpoints

Suppose you want both a `/` path for browsing files and `/health` for system health checks. Instead of letting the factory create the entire server, you can create an `HttpServer` and attach the handlers:

```java
import com.sun.net.httpserver.Filter;
import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpContext;
import com.sun.net.httpserver.HttpHandlers;
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.file.Path;

public class ComposedServerDemo {
    public static void main(String[] args) throws IOException {
        Path root = Path.of("public").toAbsolutePath().normalize();
        var address = new InetSocketAddress(InetAddress.getLoopbackAddress(), 8000);
        HttpServer server = HttpServer.create(address, 0);

        HttpContext files = server.createContext(
                "/", SimpleFileServer.createFileHandler(root));
        files.getFilters().add(SimpleFileServer.createOutputFilter(
                System.out, SimpleFileServer.OutputLevel.INFO));
        files.getFilters().add(Filter.beforeHandler(
                "Add nosniff header",
                exchange -> exchange.getResponseHeaders()
                        .set("X-Content-Type-Options", "nosniff")));

        server.createContext("/health", HttpHandlers.of(
                200,
                Headers.of("Content-Type", "text/plain; charset=utf-8"),
                "OK"));

        server.start();
        System.out.println("Server is running on port 8000");
    }
}
```

In this example:

1. `HttpServer.create(address, 0)` initializes the server; `backlog = 0` lets the system use the default value. You still must call `start()`.
2. `createContext("/", ...)` attaches an `HttpHandler` that serves the directory to the root path.
3. `getFilters().add(...)` adds **filters for the `/` context**. The logging filter provided by `SimpleFileServer` and the custom `beforeHandler` filter both run in that context's chain.
4. `createContext("/health", ...)` creates a static endpoint returning `200`, the `Content-Type` header, and the body `OK`. The `/health` context matches more specifically than `/`, so it is selected for requests with path `/health`.

If you want the same filter to apply to multiple contexts, you must attach it to each respective context. The example above attaches it only to the file-serving context, so that logging filter does not log requests handled by `/health`.

## 5. Creating dynamic handlers and understanding `HttpExchange`

For endpoints that need to compute a response, you can write an `HttpHandler` as a lambda. This is the foundational component shared with `SimpleFileServer`:

```java
server.createContext("/time", exchange -> {
    if (!exchange.getRequestMethod().equals("GET")) {
        exchange.getResponseHeaders().set("Allow", "GET");
        exchange.sendResponseHeaders(405, -1);
        exchange.close();
        return;
    }

    byte[] body = java.time.Instant.now().toString()
            .getBytes(java.nio.charset.StandardCharsets.UTF_8);
    exchange.getResponseHeaders()
            .set("Content-Type", "text/plain; charset=utf-8");
    exchange.sendResponseHeaders(200, body.length);
    try (var out = exchange.getResponseBody()) {
        out.write(body);
    }
});
```

This is an **extension snippet** to insert into `main` of the second example, before calling `server.start()`. `HttpExchange` lets you retrieve the request method, URI, headers, and body, and construct the HTTP response. You must send the status and response headers **before** writing the response body; after processing, close the response stream or exchange to release resources. In the example, `405` with an `Allow` header is returned if the method is anything other than `GET`.

With `sendResponseHeaders(int status, long responseLength)`, a positive length specifies the number of response bytes; `0` means the response is sent using chunked encoding; `-1` means no response body is sent. Therefore, do not use `0` when intending to send an empty body.

### `HttpHandlers` and `Request`

`HttpHandlers.of(status, headers, body)` creates a handler that returns fixed content; this is a concise choice for health checks or mock responses. If conditional routing is needed, `HttpHandlers.handleOrElse(predicate, a, b)` chooses handler `a` when the predicate on `Request` returns `true`, and chooses `b` otherwise:

```java
var getOnly = HttpHandlers.handleOrElse(
        request -> request.getRequestMethod().equals("GET"),
        HttpHandlers.of(200, Headers.of("Content-Type", "text/plain"), "ready"),
        HttpHandlers.of(405, Headers.of("Allow", "GET"), ""));

server.createContext("/ready", getOnly);
```

`Request` describes the request state for filters or handlers to inspect. `Headers.of(...)` returns an **immutable** set of headers to pass into `HttpHandlers.of`; by contrast, `exchange.getResponseHeaders()` returns headers that can be modified **before sending the response**.

## 6. Filters, logging, and lifecycle

The factory methods on `Filter` help add behavior to the processing chain without having to write a subclass:

| API | Execution point | Typical use |
| --- | --- | --- |
| `Filter.beforeHandler(description, operation)` | Before the handler or next filter | Adding response headers, inspecting request information. |
| `Filter.afterHandler(description, operation)` | After the handler/next filter completes | Observing status codes for logging, metrics. |
| `Filter.adaptRequest(description, operator)` | Before the handler or next filter | Creating an adjusted view of the request, e.g., adding request headers. |
| `SimpleFileServer.createOutputFilter(out, level)` | After the handler | Writing exchange information to an `OutputStream` at `INFO` or `VERBOSE` level. |

`Filter.afterHandler` is usually suitable for **observing** post-processing state. You should not modify headers or attempt to send a new response here, because the handler may already have sent the response. For a custom filter, calling `chain.doFilter(exchange)` determines whether the processing chain continues; if it intentionally stops the chain, the filter must send an appropriate response to the client.

`HttpServer` has a clear lifecycle: create server → register contexts/filters → (optionally) set `Executor` → `start()` → `stop(delay)`. If you want the server to handle requests concurrently, you can configure an `Executor` **before** `start()`; otherwise, the server uses the default executor. `stop(delay)` stops accepting new connections and waits up to roughly `delay` seconds for in-flight exchanges; a stopped server **cannot be restarted**.

One detail to note when reading older examples: starting in **JDK 26**, `HttpExchange` attributes in the default implementation are per-exchange rather than shared with `HttpContext` by default as before. To store data shared across a context, access `exchange.getHttpContext().getAttributes()`; do not rely on `exchange.setAttribute(...)` to pass data between different requests. This is the appropriate behavior when building applications on modern JDKs.

## 7. `jwebserver`: using a file server without writing Java

When the goal is simply to test a directory of static files, the `jwebserver` CLI in the `jdk.httpserver` module is even more concise than writing a program:

```bash
jwebserver -b 127.0.0.1 -p 8000 -d ./public -o info
```

Main options:

| Option | Meaning |
| --- | --- |
| `-b`, `--bind-address` | Listen address; defaults to loopback, suitable for local testing. |
| `-p`, `--port` | Port; defaults to `8000`. |
| `-d`, `--directory` | Directory to serve; defaults to the current working directory. |
| `-o`, `--output` | Log level `none`, `info`, or `verbose`; defaults to `info`. |

You can also launch it via `java -m jdk.httpserver` with the corresponding options. Stop the server with `Ctrl+C`. This CLI uses the JDK's file server and does not provide dynamic API endpoints or complex HTTP server configuration; use the Java API when you need to compose additional `HttpContext`, `HttpHandler`, or `Filter` instances.

## 8. Limitations and safe usage

1. **Serve only content meant to be public:** `SimpleFileServer` can display directory listings and serve nested files. Point `rootDirectory` to a directory dedicated to test content; do not choose a directory containing confidential source code, keys, tokens, private documents, or an entire user home directory.
2. **Keep access local when sharing is not needed:** use `InetAddress.getLoopbackAddress()` or bind to `127.0.0.1`. Binding to `0.0.0.0` makes the service reachable from other network interfaces if the network/firewall allows it.
3. **No built-in HTTPS or authentication by default:** `SimpleFileServer` is HTTP-only. For services requiring TLS, use `HttpsServer` and configure SSL/TLS properly; for sensitive access, choose a server architecture suitable for the deployment environment.
4. **The file handler supports `GET` and `HEAD`:** other methods receive `405`. Do not use `SimpleFileServer` expecting it to handle uploads (`POST`/`PUT`), file edits, or deletions. Creating custom handlers to process other methods must include validation, authorization, and input limits.
5. **Protect sensitive information in logs:** `VERBOSE` can log request/response headers and absolute paths; review logged data carefully. Do not write detailed logs to broadly shared locations.
6. **Distinguish testing from long-running production operation:** the module's server API is designed to be minimal and does not aim for the full feature set or performance of a production web server.

## 9. Self-check questions

1. Why can the `com.sun.net.httpserver` package be used via `requires jdk.httpserver` without `--add-exports`?
2. Distinguish `HttpServer`, `HttpContext`, `HttpHandler`, and `HttpExchange` by their role in a request to `/health`.
3. When should you use `SimpleFileServer.createFileServer(...)`, and when should you use `createFileHandler(...)`?
4. Why is `createOutputFilter(System.out, OutputLevel.NONE)` not a valid way to disable logging?
5. A server has two contexts, `/` and `/health`. Which context receives `GET /health`? If you need to avoid matching `/healthcheck`, what should you note about prefix matching?
6. Why should you restrict the bind address and root directory when testing with `jwebserver`?

**Hands-on exercise:** create a `public` directory containing `hello.txt`; run `ComposedServerDemo`; use `curl` to observe `GET /hello.txt`, `HEAD /hello.txt`, `POST /hello.txt`, and `GET /health`. Inspect the status codes, headers, response bodies, and logs; then change `OutputLevel.INFO` to `VERBOSE` to see the different level of detail (use non-sensitive test data only).

## Official documentation

- [JDK 27 — Module `jdk.httpserver`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/module-summary.html): list of exported packages, module purpose, and attribute behavior change since JDK 26.
- [JDK 27 — Package `com.sun.net.httpserver`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/package-summary.html): public HTTP/HTTPS APIs.
- [JDK 27 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): three factory methods, path contract, HTTP method restrictions.
- [JDK 27 — `HttpHandlers`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandlers.html): handler composition and static responses.
- [JDK 27 — `HttpServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): lifecycle and path-matching rules.
- [JDK 24 — `jwebserver` command documentation](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jwebserver.html): CLI options maintained on modern JDK releases.
