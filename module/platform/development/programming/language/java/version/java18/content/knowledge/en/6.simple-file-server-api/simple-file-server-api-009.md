# HttpContext and Path Prefixes: Verifying How URIs Are Mapped When Attaching a File Handler

## 1. What is HttpContext?

An HttpServer can serve multiple parts of an application on the same IP address and port. Each part is attached to an HttpContext: an object linking a root URI path to an HttpHandler. A context also holds a list of Filters and shared attributes for exchanges processed through that context.

Example:

| Context path | Handler | Purpose |
| --- | --- | --- |
| / | File handler | Serves default static content. |
| /assets/ | File handler | Serves static resources under the assets area. |
| /api/health/ | Custom handler | Returns health status. |

Create a context via the API:

~~~java
HttpContext context = server.createContext(
        "/assets/", SimpleFileServer.createFileHandler(root));
~~~

Where:

- **server** is an already created and bound HttpServer.
- **/assets/** is the context path, which must start with a forward slash.
- **createFileHandler(root)** returns an HttpHandler that serves files inside root.
- **HttpContext** is where you can attach Filters, an Authenticator, and other settings.

The createContext(path, handler) method throws IllegalArgumentException if the path is invalid or a context with the same path already exists; it throws NullPointerException if path or handler is null. A context path is a URI path, not a directory path on disk.

## 2. How does HttpServer choose a context?

Upon receiving an HTTP request, HttpServer takes the **path of the request URI** and finds the context whose path is the **longest matching prefix**. A more specific context takes precedence over a more general one.

For example, with three contexts:

~~~text
/                  -> root context
/assets/           -> assets context
/assets/icons/     -> icons context
~~~

A request `/assets/icons/logo.svg` matches all three prefixes, but `/assets/icons/` is longest, so that context is chosen. Request `/assets/site.css` selects `/assets/`; request `/index.html` selects `/`.

The routing rule can be pictured as:

~~~text
HTTP request
    |
    v
Extract URI path (excluding query string)
    |
    v
Find matching HttpContexts
    |
    v
Select context with the longest matching prefix
    |
    +---- no matching context ----> 404 Not Found
    |
    v
Run that context's Filter chain
    |
    v
Invoke the context's HttpHandler
    |
    v
HTTP response
~~~

Context registration order does not decide which context wins. The length of the matching prefix is what decides. If two contexts share the same path, createContext refuses duplicate registration.

## 3. Path matching behavior on modern JDKs

This is a detail worth verifying on the JDK you are running. JDK 27 documentation describes two concepts:

- **Path prefix matching:** path segments must match completely. Context `/assets` matches `/assets`, `/assets/`, and `/assets/site.css`, but does not match `/assets-old/site.css`.
- **String prefix matching:** compares only string prefixes. Under this rule, `/assets` also matches `/assets-old/site.css`.

**Modern built-in JDK:** the JDK's default HttpServer implementation uses **path prefix matching** in JDK 26 and JDK 27. With this default implementation, segment boundaries are preserved:

| Context path | Request path | Matches? | Reason |
| --- | --- | --- | --- |
| /assets | /assets | Yes | Identical paths. |
| /assets | /assets/ | Yes | Segment assets matches. |
| /assets | /assets/site.css | Yes | Request continues from the assets segment. |
| /assets | /assets-old/site.css | No | assets and assets-old are two different segments. |
| /assets/ | /assets | No | Request lacks the trailing `/` of the context path. |
| /assets/ | /assets/site.css | Yes | Request starts with the context path. |
| /assets/ | /assets-old/site.css | No | There is no `/` segment after assets. |
| /Assets/ | /assets/site.css | No | Matching is case-sensitive. |

The HttpServer API Note points out that different HttpServerProvider implementations may match differently when a context path does not end with a slash. Therefore, when designing routes, **end directory-style context paths on a slash boundary**, such as `/assets/`, `/api/`, or `/health/`. This makes route scope clear and reduces dependence on implementation differences.

Do not carry old string-prefix assumptions over to modern JDKs blindly. When consistent behavior is needed, use context paths with trailing slashes and test on the exact JDK/provider being deployed.

## 4. Literal matching, case sensitivity, and encoded paths

JDK 27 Javadoc describes path matching as **literal**:

- Comparison is case-sensitive.
- Does not automatically decode percent-encoded URI paths to find a context.
- Does not automatically encode decoded paths back to encoded forms to find a context.
- The query string is not part of the URI path and therefore does not determine context selection.

For example, a context `/café/` should not be expected to match request path `/caf%C3%A9/`. When URLs contain characters needing percent-encoding, inspect the actual request URI and use a clear routing convention, preferring ASCII paths for contexts.

| Request URI | URI path used for routing | Notes |
| --- | --- | --- |
| /assets/site.css?v=2 | /assets/site.css | Query `?v=2` plays no role in context selection. |
| /assets/site.css | /assets/site.css | Matches context `/assets/`. |
| /Assets/site.css | /Assets/site.css | Differs in casing from `/assets/`. |
| /caf%C3%A9/menu | /caf%C3%A9/menu | `%C3%A9` is not automatically treated as `é` when matching contexts. |

Context routing is not a URL normalization or file access control mechanism. Once a context is chosen, the handler must still process the resource according to its own contract.

## 5. Attaching a SimpleFileServer file handler to a context

SimpleFileServer.createFileHandler(rootDirectory) creates a standalone HttpHandler. When attaching it to a context, there are two distinct path concepts:

- **Context path** determines which requests are routed to the handler.
- **rootDirectory** is the filesystem directory the file handler uses as the base to resolve the request URI into a resource.

The Javadoc states that the file handler resolves the request URI relative to rootDirectory. The context path does not turn into a disk directory path, and you should not assume the server automatically strips the context prefix from the URI before the handler sees the request.

This also explains the difference between the two factories:

- SimpleFileServer.createFileServer(addr, root, level) pre-creates the file handler at the root context `/`.
- SimpleFileServer.createFileHandler(root) returns only the handler. When you want to mount the handler at `/assets/` or a custom path, the application creates the HttpServer and calls createContext(path, handler).

Therefore, to use the file handler across multiple contexts or alongside custom API routes, use createFileHandler. The createFileServer factory fits when you just want a simple file server serving from context `/`.

For example, with root `public` and context `/assets/`, the appropriate layout is:

~~~text
public/
    index.html
    assets/
        site.css
        icons/
            logo.svg
~~~

Routed requests and their corresponding resources:

| Request URI | Selected context | Resource under root |
| --- | --- | --- |
| /index.html | / | public/index.html |
| /assets/site.css | /assets/ | public/assets/site.css |
| /assets/icons/logo.svg | /assets/icons/ | public/assets/icons/logo.svg |

If you attach a file handler to `/assets/`, organize root so the full URI path resolves beneath root. Do not just create `public/site.css` and expect a request for `/assets/site.css` to strip the `/assets/` segment automatically.

## 6. Complete example: verifying the selected context

The following example creates three nested file-handler contexts. A wrapper handler adds an `X-Demo-Context` response header to indicate which context processed the request. All handlers share the `public` root, so a request to `/assets/icons/logo.svg` is served from `public/assets/icons/logo.svg`.

Prepare the directory:

~~~text
public/
    index.html
    assets/
        site.css
        icons/
            logo.svg
~~~

Save as `ContextMappingDemo.java`:

~~~java
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.file.Files;
import java.nio.file.Path;

public class ContextMappingDemo {
    private static HttpHandler markContext(
            String contextName, HttpHandler delegate) {
        return exchange -> {
            exchange.getResponseHeaders()
                    .set("X-Demo-Context", contextName);
            delegate.handle(exchange);
        };
    }

    public static void main(String[] args) throws IOException {
        Path root = Path.of("public").toAbsolutePath().normalize();
        if (!Files.isDirectory(root) || !Files.isReadable(root)) {
            throw new IllegalArgumentException(
                    "Invalid public directory: " + root);
        }

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        // General context: handles requests without a more specific route.
        server.createContext("/", markContext(
                "root",
                SimpleFileServer.createFileHandler(root)));

        // Assets context: matches /assets/... but does not match /assets-old/...
        server.createContext("/assets/", markContext(
                "assets",
                SimpleFileServer.createFileHandler(root)));

        // Most specific context: prioritized for /assets/icons/...
        server.createContext("/assets/icons/", markContext(
                "icons",
                SimpleFileServer.createFileHandler(root)));

        server.start();
        try {
            int port = server.getAddress().getPort();
            System.out.println("Server: http://127.0.0.1:" + port + "/");
            System.out.println("Press Enter to stop...");
            System.in.read();
        } finally {
            server.stop(1);
        }
    }
}
~~~

Compile and run with JDK 18 or later:

~~~bash
javac ContextMappingDemo.java
java ContextMappingDemo
~~~

Replace `<port>` with the port printed by the program:

~~~bash
curl -i http://127.0.0.1:<port>/index.html
curl -i http://127.0.0.1:<port>/assets/site.css
curl -i http://127.0.0.1:<port>/assets/icons/logo.svg
curl -i http://127.0.0.1:<port>/assets-old/site.css
curl -i http://127.0.0.1:<port>/Assets/site.css
~~~

Observe the `X-Demo-Context` response header:

| Request | Expected header | Explanation |
| --- | --- | --- |
| /index.html | root | Only the `/` context matches. |
| /assets/site.css | assets | `/assets/` is more specific than `/`. |
| /assets/icons/logo.svg | icons | `/assets/icons/` is the longest matching prefix. |
| /assets-old/site.css | root | `/assets/` does not match across segment boundary. |
| /Assets/site.css | root | Paths are case-sensitive. |

For the last two requests, the root handler still receives the request because the `/` context exists. If the `/` context is omitted, requests matching neither `/assets/` nor another context receive `404`.

The file handler supports only `GET` and `HEAD`; other methods receive `405 Method Not Allowed`. If routes are needed for `POST`, `PUT`, or `OPTIONS`, register a separate handler or compose handlers conditionally.

## 7. Context path is not file path

Three frequently confused concepts:

| Concept | Example | Meaning |
| --- | --- | --- |
| Context path | /assets/ | URI prefix used to select an HttpContext. |
| Request URI path | /assets/site.css | Path requested by client; used during routing and request handling. |
| Root directory | D:/demo/public or /opt/demo/public | Filesystem directory acting as the base for the file handler. |

Context `/assets/` does not mean root must be a directory named `assets`. However, because the file handler resolves the URI path relative to root, if the request is `/assets/site.css`, the file layout should have `root/assets/site.css`.

If you want shorter URLs while storing files in another layout, you can write a custom HttpHandler to map the URI per application rules and read files safely. Do not assume `createFileHandler` has prefix-stripping or base-path configuration options; the factory API does not provide such parameters.

## 8. Common mistakes when designing contexts

| Symptom | Cause | How to fix |
| --- | --- | --- |
| `/assets-old/a.css` enters context `/assets/` | Context path registered without trailing `/`, or provider uses different matching rules. | Use `/assets/` and verify JDK/provider behavior. |
| `/Assets/a.css` misses `/assets/` | Path matching is case-sensitive. | Standardize casing in URLs and context paths. |
| `/assets/a.css` selects root handler instead of assets | Assets context not registered, wrong path, or URI does not match literally. | Check `context.getPath()` and the actual request URI path. |
| Request reaches file handler but gets 404 | File is not at the path resolved from root and request URI. | Check the `root/assets/...` layout, not just the context path. |
| Request matches no context | Server has no appropriate root/fallback context. | Register needed contexts or handle fallback routes. |
| Registering two contexts with the same path fails | Context paths must be unique within a server. | Choose distinct paths or replace the existing context's handler via the API. |
| `%2F` or encoded paths miss expected context | Context matching does not decode encoded URI forms automatically. | Use consistent URLs/paths; handle controlled decoding in the handler layer if business logic requires it. |

## 9. Modern route-design principles

1. **Use context paths ending in `/` for directory-like routes:** e.g., `/assets/`, `/api/`, `/health/`. This marks segment boundaries clearly and avoids confusion with similarly named prefixes.
2. **Design specific routes deliberately:** even though registration order does not determine priority, `/assets/icons/` is clearly a sub-route of `/assets/`.
3. **Use longest matching prefix intentionally:** child routes receive requests before parent routes; test matching, wrong-casing, and near-matching segments.
4. **Separate context path from filesystem layout:** clearly verify what path under root the file handler will resolve a request URI to.
5. **Do not rely on legacy string-prefix behavior:** on modern built-in JDKs, path-prefix matching is the default. When using another provider, read its docs and test actual routes.
6. **Do not treat route matching as file security:** the file handler still needs a safely chosen root directory; never serve directories containing secrets or private data.

## 10. Self-check questions

1. Which components of HttpServer does HttpContext connect?
2. Why does a request for `/assets/icons/logo.svg` select `/assets/icons/` instead of `/assets/`?
3. On built-in JDK 26/27, does `/assets/` match `/assets-old/`? Why?
4. Why should a context path end with `/` when representing a route directory?
5. Based on which part of the URI is a request `/assets/site.css?v=3` routed?
6. Why does `/Assets/site.css` not match the `/assets/` context?
7. When attaching `createFileHandler(root)` to the `/assets/` context, in what layout must root contain the files?
8. If no context matches the request URI, what does the server return?
9. Why should you not assume the context prefix is stripped from the URI before the file handler resolves paths?
10. Why should behavior be tested on the exact JDK and HttpServerProvider that will be used?

**Hands-on exercise:** run `ContextMappingDemo`, send the five requests in the example, and record `X-Demo-Context`. Then change the `/assets/` context to `/assets` and test `/assets-old/site.css`; observe that the modern built-in JDK still respects segment boundaries. Try adding `/assets/icons/` and check longest matching prefix. Restore the trailing `/` context afterward.

## Official references

- [Oracle JDK 27 — HttpServer](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): longest matching prefix rule, literal matching, case sensitivity, and `createContext` API.
- [Oracle JDK 27 — module jdk.httpserver](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/module-summary.html): built-in JDK default path matching is `pathPrefix`; segment boundary examples and implementation scope.
- [Oracle JDK 27 — HttpContext](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpContext.html): relationship among URI path, handler, filter, and context.
- [Oracle JDK 27 — SimpleFileServer](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): `createFileHandler`, how request URI is resolved against root directory, supported methods, and directory listings.
- [Oracle JDK 18 — HttpServer](https://docs.oracle.com/en/java/javase/18/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): context and routing API used since the introducing release.
