# Separating the Health Check Route from the Static Resource Route in Development Examples

> **Chapter:** SimpleFileServer API  
> **Learning module:** JAVA_VERSION_JAVA18 — SimpleFileServer was added in Java 18; this lesson combines that API with HttpServer and HttpContext, which still work on modern JDKs.  
> **Goal:** Create a separate health endpoint, keep the file handler on a static context, understand how HttpServer selects contexts, and test both routes in a local development server.

## 1. Why separate the health route from the static route?

A file server typically serves HTML, CSS, JavaScript, images, or sample documents. If you attach the file handler directly to the root context `/`, every request not matching a more specific context goes to that handler. A status-check endpoint like `/health/` should have its own handler to return a short, stable response that does not depend on whether a file exists in the static directory.

For instance, a development server might have two routes:

| Route | Handler | Responsibility |
| --- | --- | --- |
| /health/ | Custom health handler | Returns status of the demo HTTP process. |
| / | `SimpleFileServer.createFileHandler(root)` | Serves files and directory listings under the root directory. |

When a client sends `GET /health/`, the server selects the `/health/` context because it is more specific than `/`. When a client sends `GET /hello.txt`, the `/` context dispatches the request to the file handler, which looks for `hello.txt` under the root directory.

Separating these two responsibilities ensures:

- Health probes do not require creating a `health` file in the `public` directory.
- Health response content does not depend on the file server.
- You can set distinct method, header, and cache policies for the health endpoint.
- Logs/filters for each context can be configured independently.
- Mistyped paths are still handled by the static handler or return `404`, rather than accidentally receiving a health response.

## 2. Two routing layers: HttpContext first, handler second

HttpServer selects an HttpContext by request URI path. The context with the longest matching prefix wins. Only after the context is determined do that context's filter chain and handler run.

With two contexts:

~~~text
/health/  -> healthHandler
/         -> fileHandler
~~~

Processing flow:

~~~text
HTTP request
     |
     v
HttpServer selects HttpContext by URI path
     |
     +---- /health/... ----> /health/ context
     |                           |
     |                           v
     |                      healthHandler
     |
     +---- other paths ----> / context
                                 |
                                 v
                              fileHandler
     |
     v
HTTP response
~~~

On modern built-in JDKs, path-prefix matching preserves segment boundaries. The `/health/` context matches `/health/` and subpaths like `/health/details`, but does not match `/healthcheck`. The trailing `/` makes the route boundary explicit and also avoids depending on string-prefix differences in some third-party HttpServerProvider implementations.

In this example, `/health/` is the canonical health URL. A request to `/health` lacking the trailing `/` enters the `/` context; if the static directory has no corresponding resource, the file handler returns `404`. If an application wants to support both `/health` and `/health/`, register and test both paths explicitly or normalize URLs with a dedicated handler.

## 3. What should a health handler return?

A health handler for development examples only needs to return a short response without reading files or listing directories. The example below:

- `GET /health/` returns `200 OK` with body `OK`.
- `HEAD /health/` returns `200 OK` with no body.
- Other methods return `405 Method Not Allowed` with header `Allow: GET, HEAD`.
- Header `Cache-Control: no-store` asks clients/caches not to cache the health response.
- Header `Content-Type` describes the body as UTF-8 plain text.

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;

import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

static HttpHandler healthHandler() {
    return exchange -> {
        String method = exchange.getRequestMethod();
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        exchange.getResponseHeaders().set("Cache-Control", "no-store");

        if (method.equals("GET")) {
            sendText(exchange, 200, "OK\n");
            return;
        }

        if (method.equals("HEAD")) {
            // HEAD has the same status but sends no response body.
            exchange.sendResponseHeaders(200, -1);
            exchange.close();
            return;
        }

        exchange.getResponseHeaders().set("Allow", "GET, HEAD");
        sendText(exchange, 405, "Method Not Allowed\n");
    };
}

static void sendText(
        HttpExchange exchange, int status, String text) throws IOException {
    byte[] body = text.getBytes(StandardCharsets.UTF_8);
    exchange.sendResponseHeaders(status, body.length);
    try (OutputStream output = exchange.getResponseBody()) {
        output.write(body);
    }
}
~~~

HttpExchange represents a specific request/response round trip. The handler reads the method via `getRequestMethod()`, sets response headers, sends status/body length with `sendResponseHeaders(...)`, and then writes the response body. For `HEAD`, the example passes `-1` so no body is sent.

Do not return excessive internal information in a health response. A brief `OK` response is usually sufficient for development examples; do not print stack traces, disk paths, environment variables, or credentials on public endpoints.

## 4. Attaching the health context and file context to the same HttpServer

Core configuration snippet:

~~~java
Path root = Path.of("public").toAbsolutePath().normalize();
HttpServer server = HttpServer.create(address, 0);

server.createContext(
        "/health/", healthHandler());
server.createContext(
        "/", SimpleFileServer.createFileHandler(root));

server.start();
~~~

Where:

- `root` is the filesystem directory served by the file handler.
- `healthHandler()` returns an HttpHandler written by the application.
- Context `/health/` is selected for the health route.
- Context `/` acts as the default static route.
- `start()` starts accepting and processing requests.

The `createFileHandler(root)` factory creates only the handler. The application still has to create the HttpServer, register contexts, choose the address/port, and manage the server lifecycle.

In an application using a named module, declare:

~~~java
module demo.simplefileserver {
    requires jdk.httpserver;
}
~~~

## 5. Complete example: testing the health route and static route

This example automatically creates a temporary directory and `hello.txt`, binds the server to loopback with port `0`, sends requests using `HttpClient`, verifies status/body, and then stops the server and deletes temporary data. No manual file creation or waiting on terminal Enter is required.

Save as `SeparatedHealthAndStaticRoutes.java`:

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;

public class SeparatedHealthAndStaticRoutes {
    private static HttpHandler healthHandler() {
        return exchange -> {
            String method = exchange.getRequestMethod();
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
            exchange.getResponseHeaders().set("Cache-Control", "no-store");

            if (method.equals("GET")) {
                sendText(exchange, 200, "OK\n");
                return;
            }

            if (method.equals("HEAD")) {
                exchange.sendResponseHeaders(200, -1);
                exchange.close();
                return;
            }

            exchange.getResponseHeaders().set("Allow", "GET, HEAD");
            sendText(exchange, 405, "Method Not Allowed\n");
        };
    }

    private static void sendText(
            HttpExchange exchange, int status, String text)
            throws IOException {
        byte[] body = text.getBytes(StandardCharsets.UTF_8);
        exchange.sendResponseHeaders(status, body.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(body);
        }
    }

    private static URI uri(
            InetAddress address, int port, String path) {
        String host = address.getHostAddress();
        if (address instanceof Inet6Address) {
            host = "[" + host + "]";
        }
        return URI.create("http://" + host + ":" + port + path);
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("static-root-")
                .toAbsolutePath().normalize();
        Files.writeString(
                root.resolve("hello.txt"),
                "Hello from static files\n",
                StandardCharsets.UTF_8);

        HttpServer server = HttpServer.create(
                new InetSocketAddress(InetAddress.getLoopbackAddress(), 0),
                0);

        server.createContext("/health/", healthHandler());
        server.createContext(
                "/", SimpleFileServer.createFileHandler(root));

        try {
            server.start();

            InetSocketAddress bound = server.getAddress();
            URI healthUri = uri(
                    bound.getAddress(), bound.getPort(), "/health/");
            URI staticUri = uri(
                    bound.getAddress(), bound.getPort(), "/hello.txt");
            URI nearMatchUri = uri(
                    bound.getAddress(), bound.getPort(), "/healthcheck");

            HttpClient client = HttpClient.newHttpClient();

            HttpResponse<String> health = client.send(
                    HttpRequest.newBuilder(healthUri).GET().build(),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            HttpResponse<String> staticFile = client.send(
                    HttpRequest.newBuilder(staticUri).GET().build(),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            HttpResponse<String> nearMatch = client.send(
                    HttpRequest.newBuilder(nearMatchUri).GET().build(),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            HttpResponse<String> unsupported = client.send(
                    HttpRequest.newBuilder(healthUri)
                            .POST(HttpRequest.BodyPublishers.noBody())
                            .build(),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            if (health.statusCode() != 200
                    || !health.body().equals("OK\n")) {
                throw new AssertionError("Invalid health response");
            }
            if (staticFile.statusCode() != 200
                    || !staticFile.body().equals("Hello from static files\n")) {
                throw new AssertionError("Invalid static response");
            }
            if (nearMatch.statusCode() != 404) {
                throw new AssertionError(
                        "/healthcheck must be routed to the static handler");
            }
            if (unsupported.statusCode() != 405
                    || !unsupported.headers().firstValue("Allow")
                            .orElse("").equals("GET, HEAD")) {
                throw new AssertionError("Invalid health method policy");
            }

            System.out.println("Health: " + health.statusCode()
                    + " " + health.body().trim());
            System.out.println("Static: " + staticFile.statusCode()
                    + " " + staticFile.body().trim());
            System.out.println("Near match /healthcheck: "
                    + nearMatch.statusCode());
            System.out.println("POST health: " + unsupported.statusCode()
                    + ", Allow=" + unsupported.headers()
                            .firstValue("Allow").orElse(""));
        } finally {
            server.stop(1);
            try (var paths = Files.walk(root)) {
                for (Path path : paths
                        .sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
~~~

Compile and run on JDK 18 or later:

~~~bash
javac SeparatedHealthAndStaticRoutes.java
java SeparatedHealthAndStaticRoutes
~~~

Expected output:

~~~text
Health: 200 OK
Static: 200 Hello from static files
Near match /healthcheck: 404
POST health: 405, Allow=GET, HEAD
~~~

The port is assigned by the OS and varies across runs. URLs are built from the actual bound address; if loopback is IPv6, the host is placed inside square brackets.

## 6. Why is /healthcheck not a health route?

The health context is registered as `/health/`, with a trailing `/`. Under the built-in JDK's path-prefix matching, this route matches paths starting with the `/health/` segment, such as:

| Request path | Selected context | Result in example |
| --- | --- | --- |
| /health/ | /health/ | Health handler returns 200. |
| /health/details | /health/ | Health handler returns 200 if the handler does not inspect subpaths. |
| /healthcheck | / | File handler looks for `root/healthcheck`; missing file gives 404. |
| /hello.txt | / | File handler returns the file contents. |
| /health | / | File handler looks for `root/health`; missing file gives 404. |

If you want only the exact `/health/` endpoint, add a check on `exchange.getRequestURI().getPath()` inside the health handler and return `404` for subpaths. In the current example, all subpaths under `/health/` are treated as the health route; that is a simple choice for a development endpoint.

Avoid registering `/health` when you want strict route boundaries without checking your provider: modern built-in JDKs use segment-based path-prefix matching, but the API Note allows another HttpServerProvider to match differently when a context path does not end with `/`. Using `/health/` makes intent clearer and more portable.

## 7. Health checks differ from static resource checks

The health handler and the file handler answer two different questions:

- The health handler answers: can the demo HTTP process accept requests and produce a response?
- The file handler answers: does the requested resource exist and is it readable under the root directory?

Therefore:

- `/health/` returning `200` does not prove every file exists or is readable.
- `/hello.txt` returning `404` does not necessarily mean the HTTP server is dead; the file may simply be missing.
- The health route should not list directory contents or expose filesystem structure.
- A file route should not be used as a health signal because a specific file might be deleted or renamed.

In development examples, a health response only proves the handler can return a response. A real system may distinguish **liveness** (the process is alive) from **readiness** (ready to receive traffic). Readiness checks may verify dependencies the application genuinely needs; avoid turning a liveness endpoint into a long chain of dependency checks where one external outage triggers unnecessary process restarts.

## 8. Filters, logging, and per-context policies

Because health and static are two distinct HttpContexts, separate filters can be attached:

~~~java
HttpContext health = server.createContext(
        "/health/", healthHandler());
HttpContext files = server.createContext(
        "/", SimpleFileServer.createFileHandler(root));

health.getFilters().add(/* filter for health */);
files.getFilters().add(/* filter for static files */);
~~~

For example:

- The health route might log only method, status, and processing time.
- The static route can use `SimpleFileServer.createOutputFilter(...)` to write request logs.
- Avoid logging sensitive headers from health probes unless diagnostics require it.
- Filters added to one context do not automatically apply to the other context.

If you enable `OutputLevel.VERBOSE` on the static context, remember that request/response headers and absolute paths can appear in logs. Use test data only and do not store logs inside the served root directory.

## 9. Common errors

| Symptom | Cause | How to fix |
| --- | --- | --- |
| `/health/` returns a directory listing | Health context not registered or path does not match. | Check `server.createContext("/health/", healthHandler())` and trailing `/` in URL. |
| `/healthcheck` handled as health | Context path lacks a segment boundary or provider uses string-prefix rules. | Use `/health/` and test on target JDK/provider. |
| `/hello.txt` returns 404 | File not in root, or root is not the expected directory. | Check `root.resolve("hello.txt")` and working directory. |
| Health route returns 405 | Handler permits only defined methods, e.g. GET/HEAD. | Send an allowed method or intentionally update the policy. |
| Health returns 200 but static file fails | The two handlers check different conditions. | Separately check read permissions, root directory, and target file. |
| Static route accidentally serves private files | Too broad a root directory was chosen. | Use a dedicated `public` directory containing only content meant to be shared. |
| No logs seen for health route | Filter attached only to the static context. | Attach a separate filter to the health context if logging is actually needed. |
| Test URL cannot connect | `server.start()` not called, wrong port, or wrong IP family. | Read `server.getAddress()` after bind, build URL properly for IPv4/IPv6, and call start. |

## 10. Principles for development environments

1. **Register the specific health context before start:** configure both health and static routes completely before `server.start()`.
2. **Keep health responses short:** return minimal status and content without putting internal details in the body.
3. **Use paths with trailing `/`:** `/health/` establishes a clear segment boundary.
4. **Keep the static root small and intentional:** do not serve home directories, source code, secrets, or user data.
5. **Bind loopback when testing locally:** use `InetAddress.getLoopbackAddress()` and port `0` to avoid exposing the server to the network unintentionally.
6. **Test each route:** health GET/HEAD, unsupported methods, existing static file, missing static file, and near-matching path `/healthcheck`.
7. **Distinguish demo health from production readiness:** this example illustrates routing and handlers, not a replacement for production application health monitoring design.

## 11. Self-check questions

1. Why should `/health/` be separated from the file-serving context?
2. Given contexts `/health/` and `/`, which context receives `/health/`? Why?
3. Why is `/healthcheck` not treated as `/health/` under built-in JDK path-prefix matching?
4. What type does `SimpleFileServer.createFileHandler(root)` return, and what part does it handle?
5. Why can the health handler return `200` while the static file handler returns `404`?
6. In the example, why does the health handler allow only `GET`/`HEAD`?
7. Do filters attached to the health context automatically run for the static context?
8. Why should you bind loopback and use port `0` in development examples?
9. Does a minimal health endpoint prove all application dependencies are ready?
10. Why should a directory containing source code or secrets never be used as the static root?

**Hands-on exercise:** run `SeparatedHealthAndStaticRoutes` and observe the four printed results. Add a `healthcheck` file to root and run again to see that `/healthcheck` belongs to the static route, not the health route. Then change the health context to `/health` and test `/healthcheck` on the built-in JDK; compare with `/health/` and note why the trailing `/` makes routing clearer. Restore `/health/` afterward.

## Official references

- [Oracle JDK 27 — SimpleFileServer](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): `createFileHandler`, serving files, directory listings, and supported methods.
- [Oracle JDK 27 — HttpServer](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): creating contexts, selecting contexts by URI path, `start()`, and `stop(delay)`.
- [Oracle JDK 27 — HttpContext](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpContext.html): handler, filters, and context path.
- [Oracle JDK 27 — HttpExchange](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): request method, response headers, `sendResponseHeaders`, and response body.
- [Oracle JDK 27 — HttpClient](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html): sending requests to test health and static routes.
- [Oracle JDK 18 — SimpleFileServer](https://docs.oracle.com/en/java/javase/18/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): file server API introduced in Java 18.
