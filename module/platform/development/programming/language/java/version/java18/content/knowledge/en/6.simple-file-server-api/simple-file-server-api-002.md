# The Three Components of `SimpleFileServer`: `HttpServer`, `HttpHandler`, and `Filter`

> **Chapter:** SimpleFileServer API  
> **Scope:** `JAVA_VERSION_JAVA18`, focusing on functionality introduced in Java 18 that remains valid on modern JDKs.  
> **Goal:** Understand how the three components work together, choose the right factory method, combine custom HTTP endpoints with the file server, and use the logging filter according to the API contract.

## 1. The three-component model

`SimpleFileServer` belongs to the `com.sun.net.httpserver` package in the `jdk.httpserver` module. Starting in Java 18, this class provides a minimal HTTP file server for testing, development, and debugging. According to the current Javadoc, the file server is composed of **three components**:

| Component | Responsibility | Corresponding factory API |
| --- | --- | --- |
| **`HttpServer`** | Binds to an IP address/port, accepts connections, selects an `HttpContext`, and manages the server lifecycle. | `SimpleFileServer.createFileServer(addr, root, level)` |
| **`HttpHandler`** | Receives an `HttpExchange`, looks up resources under the root directory, and returns file contents or a directory listing. | `SimpleFileServer.createFileHandler(root)` |
| **`Filter` (optional)** | Logs HTTP exchange details after the handler runs; can be combined with other filters. | `SimpleFileServer.createOutputFilter(out, level)` |

`SimpleFileServer` is a **`final` class containing static factory methods**. It is **not** a distinct server type for `new SimpleFileServer()`; the returned objects remain `HttpServer`, `HttpHandler`, or `Filter` from the JDK's HTTP Server API.

`HttpContext` acts as the **link** between the three components: the server selects a context by request path, and the context holds a handler and a list of filters. `HttpExchange` represents one specific HTTP request and response.

```text
Client sends HTTP request
        │
        ▼
HttpServer (address, port, lifecycle)
        │ selects matching HttpContext
        ▼
HttpContext (URI path + handler + filters)
        │
        ├── Pre-handler Filter (if attached)
        │
        ▼
HttpHandler.handle(HttpExchange)
        │ reads request, sends status / headers / body
        ▼
Post-handler Filter (if attached)
        │
        ▼
HTTP response to client
```

The three components are **not three independent servers**. Creating an `HttpHandler` or `Filter` only produces a reusable object; to receive HTTP requests, an application still needs a running `HttpServer` and a context bound to the handler.

## 2. First component: `HttpServer` created via `createFileServer`

Public signature:

```java
static HttpServer createFileServer(
    InetSocketAddress addr,
    Path rootDirectory,
    SimpleFileServer.OutputLevel outputLevel
)
```

The factory returns an `HttpServer` configured to serve content from `rootDirectory`. It pre-creates an `HttpContext` at path `/`, with a file handler equivalent to the result of `createFileHandler(rootDirectory)`. The server is **not yet running**: you must call `start()` to begin accepting connections.

`addr` specifies the listening IP address and port. `rootDirectory` must be an **absolute path** pointing to an **existing, readable directory**. `outputLevel` controls logging to `System.out`.

### Example 1: serving a `public` directory with minimal code

Prepare a `public` directory in the program's working directory and place a `hello.txt` file containing a line of text inside it. Save the following code as `QuickFileServer.java`:

```java
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import com.sun.net.httpserver.SimpleFileServer.OutputLevel;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.file.Files;
import java.nio.file.Path;

public class QuickFileServer {
    public static void main(String[] args) {
        Path root = Path.of("public").toAbsolutePath().normalize();
        if (!Files.isDirectory(root) || !Files.isReadable(root)) {
            throw new IllegalArgumentException("public directory is not ready: " + root);
        }

        InetSocketAddress address =
                new InetSocketAddress(InetAddress.getLoopbackAddress(), 8000);

        HttpServer server = SimpleFileServer.createFileServer(
                address, root, OutputLevel.INFO);

        server.start(); // Required: the factory only creates the server.
        System.out.println("Serving files at http://localhost:8000/");
    }
}
```

Compile and run with JDK 18 or later:

```bash
javac QuickFileServer.java
java QuickFileServer
```

In another terminal, send requests:

```bash
curl -i http://localhost:8000/hello.txt
curl -I http://localhost:8000/hello.txt
curl -i -X POST http://localhost:8000/hello.txt
```

`GET` retrieves the content; `HEAD` retrieves response metadata without downloading the body; `POST` receives **405 Method Not Allowed** because the file handler only supports `GET` and `HEAD`. The server continues running after `main` returns; use `Ctrl+C` to stop the test process.

Every `HttpServer` must manage its lifecycle with `start()` and `stop(int delay)`. You can create additional contexts or assign an `Executor` before calling `start()`. A stopped server cannot be restarted; to run again, create a new server.

> **Port note:** The example uses port `8000` for easy testing. If it is in use, switch to another port. `InetAddress.getLoopbackAddress()` keeps access local to the machine; when intentionally binding to all network interfaces, understand that others can access the served files.

## 3. Second component: `HttpHandler` created via `createFileHandler`

Public signature:

```java
static HttpHandler createFileHandler(Path rootDirectory)
```

This factory returns only a **handler**; it does not open a port, create a server, or create a context. This is useful when an application already has an `HttpServer` and needs to combine the file server with other endpoints, such as `/health`.

Key contract of the file handler:

| Request | Behavior |
| --- | --- |
| `GET /hello.txt`, file exists | Returns the file contents and a `Content-Type` inferred from the system's MIME mechanism. |
| `HEAD /hello.txt` | Returns the corresponding response metadata without sending a body. |
| `GET /`, path corresponds to a directory | Returns an **HTML-formatted directory listing**; do not assume automatic `index.html` selection like a web framework. |
| `GET /missing.txt`, resource does not exist | Returns the corresponding error response, typically `404 Not Found`. |
| `POST`, `PUT`, `DELETE`, or any method other than `GET`/`HEAD` | Returns `405 Method Not Allowed`. |

The `rootDirectory` path must also be absolute, exist, be a directory, and be readable. Passing a relative path or one that fails these requirements throws `IllegalArgumentException`; passing `null` throws `NullPointerException`. Avoid constructing file-serving paths by concatenating unvalidated URI strings: use the built-in handler while specifying the exact directory permitted to be public.

### `HttpHandler` as an extension point

`HttpHandler` is a functional interface with the method `handle(HttpExchange)`. Within one server, the `/health` context can use a static handler, while the `/` context uses the file handler.

`HttpServer` selects a context by **longest matching path prefix**, matched case-sensitively. Thus, a request to `/health` is routed to the `/health` context instead of `/`; however, the path `/healthcheck` also starts with `/health`, so if exact matching is required, the handler must inspect the URI path itself.

Java 18 also provides `HttpHandlers.of(status, headers, body)` to create static responses and `HttpHandlers.handleOrElse(predicate, first, fallback)` to choose a handler conditionally. These APIs can be combined with `createFileHandler` without modifying the file handler itself.

## 4. Third component: `Filter` created via `createOutputFilter`

Public signature:

```java
static Filter createOutputFilter(
    OutputStream out,
    SimpleFileServer.OutputLevel outputLevel
)
```

The factory returns a **post-processing filter** that writes information about processed `HttpExchange` instances to `out` using **UTF-8**. A filter only runs when attached to an `HttpContext` via `context.getFilters().add(filter)` (or passed when creating a server/context through an API that accepts filters).

Log levels belong to the `SimpleFileServer.OutputLevel` enum:

| Value | When passed to `createFileServer` | When passed to `createOutputFilter` |
| --- | --- | --- |
| `NONE` | Server does not produce automatic logs. | **Invalid:** throws `IllegalArgumentException`. If no logging is wanted, do not attach the filter. |
| `INFO` | Writes basic HTTP exchange information to `System.out`. | Writes HTTP exchange information to the specified `OutputStream`. |
| `VERBOSE` | Writes more detailed logs to `System.out`. | Writes more detailed logs, which may include headers and absolute resource paths. |

Key difference to remember: `createFileServer(..., OutputLevel.INFO)` **already has built-in logging**; when you create an `HttpServer` manually and use `createFileHandler`, attach `createOutputFilter` if logging is needed. Attaching a duplicate logging filter to a server that already logs can produce duplicated output.

`Filter` is a broader API than logging. The factories supported on modern JDKs include:

- `Filter.beforeHandler(description, operation)`: runs an operation **before** subsequent filters or the handler; for example, adding response headers.
- `Filter.afterHandler(description, operation)`: runs an operation **after** the handler or rest of the chain completes; suitable for observing status, and should not send a new response at this point.
- `Filter.adaptRequest(description, operator)`: adapts the `Request` view before further processing, such as adding a request header for downstream handlers.

Filters are attached **per context** and do not automatically apply to every route on the same server. Order in the filter list affects execution order: `beforeHandler` operations run in attachment order as the chain enters; `afterHandler` operations run in reverse order as the chain unwinds.

## 5. Example 2: composing `HttpServer`, `HttpHandler`, and `Filter`

The following example creates a server with `HttpServer.create`, attaches a file handler at `/`, adds a response header before serving files, attaches a logging filter after serving, and creates a `/health` endpoint. Do not run this example simultaneously with `QuickFileServer` if both use port `8000`.

Save as `ComposedFileServer.java`:

```java
import com.sun.net.httpserver.Filter;
import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpContext;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpHandlers;
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import com.sun.net.httpserver.SimpleFileServer.OutputLevel;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.file.Files;
import java.nio.file.Path;

public class ComposedFileServer {
    public static void main(String[] args) throws IOException {
        Path root = Path.of("public").toAbsolutePath().normalize();
        if (!Files.isDirectory(root) || !Files.isReadable(root)) {
            throw new IllegalArgumentException("public directory is not ready: " + root);
        }

        InetSocketAddress address =
                new InetSocketAddress(InetAddress.getLoopbackAddress(), 8000);
        HttpServer server = HttpServer.create(address, 0);

        // HttpHandler: responsible for reading and serving files.
        HttpHandler fileHandler = SimpleFileServer.createFileHandler(root);
        HttpContext fileContext = server.createContext("/", fileHandler);

        // Pre-handler filter: applies a header to file-serving responses.
        fileContext.getFilters().add(
                Filter.beforeHandler("Add nosniff header",
                        exchange -> exchange.getResponseHeaders()
                                .set("X-Content-Type-Options", "nosniff")));

        // Post-handler filter: logs exchanges to stdout.
        fileContext.getFilters().add(
                SimpleFileServer.createOutputFilter(System.out, OutputLevel.INFO));

        // A separate context: handler returning a static response for health checks.
        HttpHandler healthHandler = HttpHandlers.handleOrElse(
                request -> request.getRequestMethod().equals("GET"),
                HttpHandlers.of(200,
                        Headers.of("Content-Type", "text/plain; charset=utf-8"),
                        "OK"),
                HttpHandlers.of(405, Headers.of("Allow", "GET"), ""));
        server.createContext("/health", healthHandler);

        server.start();
        System.out.println("Server is running at http://localhost:8000/");
    }
}
```

Run with JDK 18 or later:

```bash
javac ComposedFileServer.java
java ComposedFileServer
```

Try the following requests in another terminal:

```bash
curl -i http://localhost:8000/hello.txt
curl -I http://localhost:8000/hello.txt
curl -i -X POST http://localhost:8000/hello.txt
curl -i http://localhost:8000/health
curl -i -X POST http://localhost:8000/health
```

| Request | Selected context | Expected observation |
| --- | --- | --- |
| `GET /hello.txt` | `/` | Receives file contents, `X-Content-Type-Options: nosniff`, logged to stdout. |
| `HEAD /hello.txt` | `/` | Receives response headers, no body. |
| `POST /hello.txt` | `/` | File handler returns `405`; the `/` context's logging filter logs the exchange. |
| `GET /health` | `/health` | Returns `200` and `OK`, does not pass through the two filters on `/`. |
| `POST /health` | `/health` | Returns `405` with `Allow: GET`; still does not pass through the filters on `/`. |

Here, `server.createContext("/health", healthHandler)` creates a separate context. `/health` matches more specifically than `/`; `fileContext`'s filter list does not apply to the `/health` context. That is why the logging filter records only requests handled by the file handler, not all traffic to the server.

**Path note:** because `/health` is a *prefix*, requests to `/healthcheck` can also be routed into the `/health` context. The example prioritizes illustrating component composition; a system requiring exact routes must check `exchange.getRequestURI().getPath()` inside the handler.

## 6. Walkthrough of a single request

For `GET /hello.txt` in `ComposedFileServer`:

1. `HttpServer` receives the request on port `8000` and selects the `/` context.
2. `Filter.beforeHandler` sets `X-Content-Type-Options: nosniff` in the response headers, **before headers are sent**.
3. The logging filter forwards the request to `fileHandler`.
4. `fileHandler` reads the contents of `public/hello.txt` and sends the HTTP status, headers, and body.
5. When the handler returns, the logging filter writes exchange details to `System.out`.
6. The client receives the response; the server lifecycle continues for subsequent requests.

In this example, the logging filter is a **post-processing filter**. It does not produce a response and does not replace `HttpHandler`. If you implement a `Filter` manually via `doFilter(exchange, chain)`, the application must call `chain.doFilter(exchange)` to proceed. If it intentionally halts the chain and does not call forward, the filter itself must send a valid response to the client.

Practical distinctions:

- **Errors inside a handler** can leave a response incomplete; do not rely on a logging filter to handle all exceptions by itself.
- **Response headers** should be set before the handler sends status/headers. `Filter.afterHandler` is useful for observation, but is usually too late to modify the response.
- **Logs with sensitive data:** `VERBOSE` level can log headers and absolute paths. Enable it only when serving test data and control where logs are stored.

## 7. Choosing a factory for real requirements

| Need | Choose API | Reason |
| --- | --- | --- |
| Quickly serve a file directory on a dev machine | `createFileServer(addr, root, INFO)` | Immediately get a server preconfigured with `/` context and logging. |
| Existing server with custom routes needs file serving | `createFileHandler(root)` | Can attach the handler to an `HttpContext` on the existing server. |
| Log requests for one specific route | `createOutputFilter(out, INFO)` | Just attach the filter to the corresponding context. |
| No logging needed | `createFileServer(..., NONE)` or omit the output filter | `createOutputFilter(..., NONE)` is invalid. |
| Add headers, measure responses, or adapt requests | `Filter.beforeHandler`, `afterHandler`, `adaptRequest` | Custom filters can run alongside the file handler or other handlers. |
| Handle valid `POST`/`PUT` requests | Write a custom `HttpHandler` or compose via `HttpHandlers.handleOrElse` | The built-in file handler serves only `GET` and `HEAD`. |

When using a **named module**, the application declares:

```java
module example.files {
    requires jdk.httpserver;
}
```

Both `com.sun.net.httpserver` and `com.sun.net.httpserver.spi` are publicly exported by `jdk.httpserver`. They are JDK-specific APIs, not Java SE HTTP APIs guaranteed across every JDK implementation. In standard classpath-based Java applications, they can be compiled and used directly when the runtime includes the `jdk.httpserver` module.

## 8. Common mistakes

1. **Forgetting `server.start()`:** the factory only creates and configures the server; it has not started serving requests yet.
2. **Passing `Path.of("public")` directly:** this is usually a relative path; call `toAbsolutePath()` and ensure the directory exists and is readable.
3. **Assuming `HttpHandler` listens on a port by itself:** a handler executes only when attached to a context on a running server.
4. **Assuming filters apply to the whole server:** filters are attached to a specific context's filter list.
5. **Using `OutputLevel.NONE` to create an output filter:** the filter factory throws `IllegalArgumentException`; omit the filter instead.
6. **Assuming the file handler accepts all HTTP methods:** only `GET` and `HEAD` are supported; other methods return `405`.
7. **Trying to write a new response in a post-processing filter:** by that time the response may already have been sent; use it only for observation.
8. **Deploying the file server to production as a full web server:** `SimpleFileServer` is designed for testing, development, and debugging, and does not provide production-grade protection, authentication, monitoring, and operations out of the box.

In particular, never point `rootDirectory` to a directory containing internal source code, private keys, tokens, or sensitive files. The handler can serve HTML directory listings, so share only a directory dedicated to test content. For local testing, prefer binding to a loopback address.

## 9. Self-check exercises

1. Describe the exact responsibilities of `HttpServer`, `HttpHandler`, `Filter`, and the mediating role of `HttpContext`.
2. What type does `createFileServer(..., OutputLevel.INFO)` return? Does it start automatically? What path is the default context?
3. Why is `createFileHandler(root)` more convenient than `createFileServer(...)` when you need to add a `/health` endpoint?
4. What does `OutputLevel.NONE` mean in each factory? Why is it allowed in one factory but not the other?
5. When `GET /hello.txt` is processed in the example, does the header-adding filter run before or after the file handler? When does the logging filter log?
6. Why does `GET /health` not pass through the filters attached to the `/` context? If you want to log both contexts, what must you do?
7. If `POST /hello.txt` returns `405`, which component decides this status?
8. Why should you not enable `VERBOSE` or bind to all network interfaces on a directory with sensitive data?

**Extended practice:** change `OutputLevel.INFO` in `ComposedFileServer` to `VERBOSE` and observe the log differences between `GET` and `HEAD`. Next, add a `Filter.beforeHandler` to the `/health` context to clearly see the independence of each context's filter chain. Use mock data only when testing verbose logging.

## Official references

- [Oracle JDK 27 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): three components, factory methods, file handler and log filter contracts.
- [Oracle JDK 27 — `HttpServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): server lifecycle, `HttpContext`, and context-selection rules.
- [Oracle JDK 27 — `HttpContext`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpContext.html): context-handler-filter relationship, filter list.
- [Oracle JDK 27 — `Filter`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/Filter.html): `doFilter`, `beforeHandler`, `afterHandler`, `adaptRequest`.
- [Oracle JDK 27 — `HttpHandlers`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandlers.html): static responses and conditional handlers.
- [Oracle JDK 27 — `jdk.httpserver` module](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/module-summary.html): module scope and exported packages.
