# `createFileHandler()`: Reusing the File Server in a Self-Configured `HttpServer`

> **Chapter:** SimpleFileServer API  
> **Learning module:** `JAVA_VERSION_JAVA18` — `SimpleFileServer` was added in Java 18; the foundational HTTP server APIs used alongside it still apply on modern JDKs.  
> **Goal:** Create a standalone file handler, attach it to an `HttpContext` on an application-managed `HttpServer`, combine other endpoints and filters, and clearly understand the limits of the built-in handler.

## 1. What does `createFileHandler()` return?

`SimpleFileServer.createFileHandler(Path rootDirectory)` is a static factory method returning an object of type **`HttpHandler`**:

```java
HttpHandler fileHandler =
        SimpleFileServer.createFileHandler(rootDirectory);
```

This handler serves files and directory listings from `rootDirectory`. When handling a request, it resolves the request URI against the root directory to locate the resource to serve:

- If the resource is a **file**, the response includes a `Content-Type` header inferred from the system's MIME table and a body containing the file contents.
- If the resource is a **directory**, the response body contains an HTML-formatted directory listing.
- The handler supports only two methods: **`GET`** and **`HEAD`**. Other methods receive status **`405 Method Not Allowed`**.

Crucially, this factory creates only a **handler**. It does not create a socket, bind an address/port, register an `HttpContext`, choose an executor, or call `start()`. Those tasks belong to the application using the handler.

If the application uses a named module, declare the dependency:

```java
module demo.files {
    requires jdk.httpserver;
}
```

`HttpHandler` is a functional interface with the method `handle(HttpExchange)`. When attached to a context, the server invokes this handler for each exchange routed to that context.

## 2. Input contract and exceptions

API signature:

```java
public static HttpHandler createFileHandler(Path rootDirectory)
```

`rootDirectory` must simultaneously:

1. Be an absolute path.
2. Exist.
3. Be a directory.
4. Be readable by the JVM process.

If any of these conditions is violated, the factory throws `IllegalArgumentException`. If the argument is `null`, the factory throws `NullPointerException`.

Preparation example:

```java
Path root = Path.of("public").toAbsolutePath().normalize();
if (!Files.isDirectory(root) || !Files.isReadable(root)) {
    throw new IllegalArgumentException("Invalid public directory: " + root);
}

HttpHandler fileHandler = SimpleFileServer.createFileHandler(root);
```

`toAbsolutePath().normalize()` converts a relative path to an absolute one and normalizes path components. It does not create the directory. If `public` does not exist yet, create the test directory beforehand or fix the configuration. Checking ahead of time gives clearer error messages, though the factory still enforces its own contract when creating the handler.

## 3. Integrating the file handler into a self-configured `HttpServer`

Integration flow:

```text
Application selects rootDirectory
          │
          ▼
SimpleFileServer.createFileHandler(root)
          │ returns HttpHandler
          ▼
HttpServer.create(address, backlog)
          │
          ▼
server.createContext(path, fileHandler)
          │ returns HttpContext
          ├── add Filters if needed
          ├── configure Executor if needed
          ▼
server.start()
          │
          ▼
HTTP request ──► HttpContext ──► Filter chain ──► fileHandler
          │
          ▼
HTTP response
          │
          ▼
server.stop(delay) when finished
```

Minimal example:

```java
Path root = Path.of("public").toAbsolutePath().normalize();
HttpHandler fileHandler = SimpleFileServer.createFileHandler(root);

HttpServer server = HttpServer.create(
        new InetSocketAddress(InetAddress.getLoopbackAddress(), 8080), 0);
HttpContext files = server.createContext("/", fileHandler);

server.start();
```

`HttpServer.create(address, 0)` creates and binds the server to the chosen address; backlog `0` requests the system default. The `/` context receives requests for which there is no more specific context. The server does not serve requests until `start()` is called.

Unlike `SimpleFileServer.createFileServer(...)`, the code above gives the application control over:

- The bind IP address and port.
- The context path to which the file handler is attached.
- Other contexts such as `/health/` or `/api/`.
- Filters applied to each context.
- The executor used to process requests.
- When the server stops.

## 4. Complete example: file handler, health endpoint, and filters

The following example creates a custom HTTP server with two contexts:

- `/`: serves static content from the `public` directory.
- `/health/`: returns `200 OK` and the body `OK`.

The file context has one filter adding a response header and one output filter for logging. Filters on the file context do not automatically apply to the health context.

Save as `CustomFileHandlerServer.java`:

```java
import com.sun.net.httpserver.Filter;
import com.sun.net.httpserver.HttpContext;
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import com.sun.net.httpserver.SimpleFileServer.OutputLevel;

import java.io.IOException;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class CustomFileHandlerServer {
    public static void main(String[] args) throws IOException {
        Path root = Path.of("public").toAbsolutePath().normalize();
        if (!Files.isDirectory(root) || !Files.isReadable(root)) {
            throw new IllegalArgumentException(
                    "public directory does not exist or is not readable: " + root);
        }

        // Listen only on loopback; port 0 lets the OS assign an available port.
        InetSocketAddress address = new InetSocketAddress(
                InetAddress.getLoopbackAddress(), 0);
        HttpServer server = HttpServer.create(address, 0);

        // Handler created by SimpleFileServer, attached to an app-chosen context.
        HttpContext files = server.createContext(
                "/", SimpleFileServer.createFileHandler(root));

        // Pre-handler filter: add header to responses from the file context.
        files.getFilters().add(Filter.beforeHandler(
                "Add nosniff header",
                exchange -> exchange.getResponseHeaders()
                        .set("X-Content-Type-Options", "nosniff")));

        // Post-processing filter: log exchanges on this context.
        files.getFilters().add(SimpleFileServer.createOutputFilter(
                System.out, OutputLevel.INFO));

        // Separate endpoint, not using the file handler.
        server.createContext("/health/", exchange -> {
            byte[] body = "OK".getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders()
                    .set("Content-Type", "text/plain; charset=utf-8");
            exchange.sendResponseHeaders(200, body.length);
            try (var output = exchange.getResponseBody()) {
                output.write(body);
            }
        });

        try {
            server.start();
            InetSocketAddress bound = server.getAddress();
            InetAddress boundIp = bound.getAddress();
            String host = boundIp.getHostAddress();
            if (boundIp instanceof Inet6Address) {
                host = "[" + host + "]";
            }
            System.out.println("File root: " + root);
            System.out.println("Server URL: http://" + host + ":"
                    + bound.getPort() + "/");
            System.out.println("Press Enter to stop...");
            System.in.read();
        } finally {
            server.stop(1);
        }
    }
}
```

Create a `public` directory and place `hello.txt` inside it. Compile and run with JDK 18 or later:

```bash
javac CustomFileHandlerServer.java
java CustomFileHandlerServer
```

The program prints a URL based on the actual bound address. In another terminal, replace `<host>` and `<port>` with the values from the printed URL:

```bash
curl -i "http://<host>:<port>/hello.txt"
curl -I "http://<host>:<port>/hello.txt"
curl -i -X POST "http://<host>:<port>/hello.txt"
curl -i "http://<host>:<port>/health/"
```

If the host is IPv6, the printed value already includes square brackets, e.g., `[0:0:0:0:0:0:0:1]`; keep the square brackets when substituting into the URL.

Expected results:

| Request | Context/handler | Result |
| --- | --- | --- |
| `GET /hello.txt` | `/` → file handler | `200` if file exists; body is file content; includes `X-Content-Type-Options` header. |
| `HEAD /hello.txt` | `/` → file handler | Returns corresponding headers, no response body sent. |
| `POST /hello.txt` | `/` → file handler | `405 Method Not Allowed`. |
| `GET /health/` | `/health/` → health handler | `200 OK`, body `OK`; does not pass through the file context's filters. |

Press Enter in the Java terminal to call `server.stop(1)`. If using PowerShell 5.1, call `curl.exe` instead of `curl` if `curl` is an alias.

## 5. Context paths and routing

`HttpContext` binds a URI path to an `HttpHandler`. When receiving a request, `HttpServer` selects the context whose path has the longest match with the request URI path. Matching is case-sensitive.

In the example:

- The `/` context serves as the file-serving fallback.
- The `/health/` context is more specific, so it receives `GET /health/` and subpaths under that path.

End context paths with `/` when representing a directory boundary, such as `/static/`, `/assets/`, or `/health/`. This makes routing intent explicit and avoids ambiguity with paths that merely start with the same prefix characters.

An `HttpServer` can have multiple contexts, each with its own handler and filters. If no context matches, the server returns `404`. When placing the file handler at `/`, most requests are handled by it unless a more specific context exists.

## 6. Combining the file handler with another handler

The built-in file handler only handles `GET` and `HEAD`. If an application needs to handle another method, you can build a combined handler with `HttpHandlers.handleOrElse(...)`: the predicate picks the custom handler, while other requests pass to the file handler.

For example, handling `OPTIONS` to advertise supported methods while leaving the rest to the file handler:

```java
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpHandlers;
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;

// Assume root and address are already declared as in Section 4.
HttpHandler fileHandler = SimpleFileServer.createFileHandler(root);

HttpHandler combined = HttpHandlers.handleOrElse(
        request -> request.getRequestMethod().equals("OPTIONS"),
        exchange -> {
            exchange.getResponseHeaders().set("Allow", "GET, HEAD, OPTIONS");
            exchange.sendResponseHeaders(204, -1);
            exchange.close();
        },
        fileHandler);

HttpServer server = HttpServer.create(address, 0);
server.createContext("/", combined);
server.start();
```

In this snippet:

- `OPTIONS` requests are handled by the first handler.
- `GET` or `HEAD` requests go through `fileHandler`.
- `POST`, `PUT`, `DELETE` requests do not match the predicate, fall through to the file handler, and receive `405`.

`HttpHandlers.handleOrElse` does not implement uploads or file modification on its own. If `PUT`/`POST` is needed, the application must validate paths, content, size, write permissions, and business rules before saving data. Never attach an arbitrary file-writing handler to a test file server without those controls.

## 7. Adding filters and an executor as needed

### Filters belong to a context

A filter attached to `context.getFilters()` runs for exchanges in that context. You can use:

- `Filter.beforeHandler(...)`: runs before the handler, e.g., adding response headers.
- `Filter.afterHandler(...)`: observes the exchange after the handler runs, e.g., recording status codes.
- `SimpleFileServer.createOutputFilter(...)`: writes post-processing logs for exchanges passing through the context.

An `afterHandler` filter is suitable for observing state. You should not send a new response or alter response headers at that point, as the handler may have already sent the response. A logging filter added to the file context does not automatically log the health context.

### Application-managed executor

If you want explicit control over how requests execute, configure an `Executor` before calling `start()`:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
server.setExecutor(executor); // Before server.start()
server.start();

try {
    System.in.read();
} finally {
    server.stop(1);
    executor.shutdown();
}
```

This is an addition to the server example; import `java.util.concurrent.ExecutorService` and `java.util.concurrent.Executors`. You do not need a custom executor if `HttpServer`'s default mechanism meets your testing needs. If the application creates its own executor, it must shut it down as part of the lifecycle when the server stops.

## 8. Common errors and troubleshooting

| Symptom | Cause | How to fix |
| --- | --- | --- |
| Handler created but receives no requests | Handler not attached to an `HttpContext`, or server not started (`start()`). | Call `server.createContext(path, fileHandler)`, then `server.start()`. |
| `IllegalArgumentException` in `createFileHandler` | Root is not absolute, does not exist, is not a directory, or is unreadable. | Normalize path and check `Files.isDirectory`/`Files.isReadable`. |
| `NullPointerException` at factory | `null` passed as root. | Pass a valid `Path`. |
| File request returns `404` | File does not exist under root, URI is wrong, or an unintended context was matched. | Check root, URL, and context paths. |
| `POST`/`PUT` returns `405` | The file handler supports only `GET`/`HEAD`. | Use a custom handler or combine via `HttpHandlers.handleOrElse`. |
| No filter logs appear on another endpoint | Filter was attached to only one context. | Attach the filter to every context you want to observe. |
| Executor does not behave as expected | Configured after server started, or executor already shut down. | Call `setExecutor` before `start()`; manage executor lifecycle. |
| Logs or sensitive files downloadable via HTTP | Log or private data placed inside the served root. | Serve only a dedicated public directory; store logs outside root. |

## 9. Safe usage boundaries

`SimpleFileServer` is described by the JDK as a tool for **testing, development, and debugging**. `createFileHandler` lets you reuse file serving, but does not by itself meet all requirements of a production web service:

- No file uploads, edits, or deletions via `POST`/`PUT`/`DELETE`.
- Does not add authentication or business-level authorization for resources automatically.
- Does not turn HTTP into HTTPS; if TLS is required, configure an HTTPS server separately.
- Directory listings can reveal filenames and directory structure; serve only an intentionally chosen root.
- Filters can log URLs, headers, or absolute paths; avoid logging credentials and private data.

Prefer binding to loopback when testing on a personal machine. Do not use a home directory, source code, a directory containing secrets, or customer data as the root. When serving resources in production, choose an appropriate web server/framework and design authentication, authorization, TLS, request limits, and logging to match application requirements.

## 10. Self-check questions

1. What type does `createFileHandler(root)` return? Why does calling the factory not start the server listening?
2. What are the four conditions for `rootDirectory`? Which exceptions occur when root is invalid or null?
3. How do `createFileServer(...)` and `createFileHandler(...)` differ in how the application manages the server and contexts?
4. Why does the file handler return an HTML directory listing when the URI corresponds to a directory?
5. Which methods does the file handler handle? How can you compose a custom handler for `OPTIONS`?
6. Why do filters added to `files.getFilters()` not automatically apply to the `/health/` context?
7. Which context does `HttpServer` choose when multiple paths match a request?
8. Why should only a dedicated public directory be selected for serving over HTTP?

**Hands-on exercise:** run `CustomFileHandlerServer`; send `GET`, `HEAD`, `POST` to `/hello.txt` and `GET /health/`. Observe statuses, headers, bodies, and logs. Then remove the output filter, re-add a filter to the health context, and compare logs. Finally, try `HttpHandlers.handleOrElse` to handle `OPTIONS` yourself while keeping the file handler as fallback.

## Official references

- [Oracle JDK 27 — `SimpleFileServer.createFileHandler`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): file handler contract, request URI resolution, directory listings, MIME types, `GET`/`HEAD` methods, and exceptions.
- [Oracle JDK 27 — `HttpServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): server creation, `createContext`, path routing, executor, `start()`, and `stop()`.
- [Oracle JDK 27 — `HttpContext`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpContext.html): relationship among handler, filter, and context, and filter list.
- [Oracle JDK 27 — `HttpHandlers`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandlers.html): conditional handler composition with `handleOrElse`.
- [Oracle JDK 18 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/18/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): original API introduced in Java 18 and handler reuse example.
