# `HttpHandlers.handleOrElse()`: Composing Request Predicates with the File Handler and Custom Handlers

> **Chapter:** SimpleFileServer API  
> **Learning module:** JAVA_VERSION_JAVA18 — `HttpHandlers` and `SimpleFileServer` were added in Java 18; these APIs remain supported on modern JDKs.  
> **Goal:** Use `Predicate<Request>` to select a custom handler when a condition holds and delegate remaining requests to the file handler or a fallback handler.

## 1. Problem: a single context may need multiple handling behaviors

A `SimpleFileServer` file handler is convenient for serving static content, but it supports only two HTTP methods:

- `GET`: reads a file or views a directory listing.
- `HEAD`: retrieves corresponding headers without sending a response body.

Other methods such as `POST`, `PUT`, or `OPTIONS` receive `405 Method Not Allowed`. In a test application, you may want to keep the file handler for most requests while handling certain requests with a custom handler.

For example:

| Request | Desired handling |
| --- | --- |
| `GET /hello.txt` | File handler returns the file contents. |
| `HEAD /hello.txt` | File handler returns headers. |
| `OPTIONS /hello.txt` | Custom handler returns `204` and an `Allow` header. |
| `POST /hello.txt` | Fallback file handler returns `405`. |

Writing one large `HttpHandler` with many `if/else` branches can quickly become hard to read. Starting in Java 18, `HttpHandlers.handleOrElse(...)` provides a way to combine a conditional handler with a fallback handler.

## 2. Contract of `HttpHandlers.handleOrElse()`

Signature:

```java
public static HttpHandler handleOrElse(
        Predicate<Request> handlerTest,
        HttpHandler handler,
        HttpHandler fallbackHandler)
```

The method returns a new `HttpHandler` behaving like an `if/else` structure:

```java
if (handlerTest.test(request)) {
    handler.handle(exchange);
} else {
    fallbackHandler.handle(exchange);
}
```

This illustrates the logic to understand the API; the application does not need to write this pseudocode itself.

| Parameter | Type | Responsibility |
| --- | --- | --- |
| `handlerTest` | `Predicate<Request>` | Inspects request metadata and returns `true` or `false`. |
| `handler` | `HttpHandler` | Processes the exchange when the predicate returns `true`. |
| `fallbackHandler` | `HttpHandler` | Processes all remaining exchanges when the predicate returns `false`. |
| **Result** | `HttpHandler` | Composite handler that can be registered on an `HttpContext` like any ordinary handler. |

If any argument is `null`, the factory throws `NullPointerException`.

In an application using a named module, declare the HTTP server module:

```java
module demo.http {
    requires jdk.httpserver;
}
```

**Important point:** fallback does not mean error handler. The fallback is simply the branch invoked when the predicate returns `false`. It can be the file handler, a `404` handler, a `405` handler, or another business handler. The final HTTP result is determined by whichever handler is selected.

## 3. The predicate receives `Request`, not `HttpExchange`

`Request` is an interface representing an **immutable view of request state**. Primary data available to the predicate:

| Method | Data |
| --- | --- |
| `getRequestMethod()` | HTTP method such as `GET`, `HEAD`, `OPTIONS`. |
| `getRequestURI()` | Request URI; you can get the path via `getPath()`. |
| `getRequestHeaders()` | Read-only view of request headers. |

Keys in `Headers` are case-insensitive. If a header appears multiple times, its list of values preserves the received values in order.

The predicate receives only `Request`; it does not receive `HttpExchange` and has no API for reading the request body. When you need to read the body, let the predicate choose a handler and then read the body inside that handler via `exchange.getRequestBody()`.

Example predicate checking the method:

```java
Predicate<Request> isGet =
        request -> request.getRequestMethod().equals("GET");
```

Checking method and path together:

```java
Predicate<Request> isHealthGet = request ->
        request.getRequestMethod().equals("GET")
                && request.getRequestURI().getPath().equals("/health");
```

Checking a header:

```java
Predicate<Request> wantsDigest = request ->
        request.getRequestHeaders().containsKey("Want-Digest");
```

Keep predicates short, easy to test, and restricted to reading metadata. Do not perform write operations or consume the request body inside a predicate.

## 4. Complete example: handling OPTIONS separately with file handler as fallback

This example creates a custom file server:

- `GET` and `HEAD` go through the file handler.
- `OPTIONS /hello.txt` is handled by a custom handler.
- Other methods such as `POST` fall through to the file handler and receive `405`.
- `OPTIONS` on other paths fails the predicate and therefore also goes through the file handler.

Prepare the `public` directory and `public/hello.txt`. Save the code as `ConditionalFileServer.java`:

```java
import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.HttpHandlers;
import com.sun.net.httpserver.SimpleFileServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.file.Files;
import java.nio.file.Path;

public class ConditionalFileServer {
    public static void main(String[] args) throws IOException {
        Path root = Path.of("public").toAbsolutePath().normalize();
        if (!Files.isDirectory(root) || !Files.isReadable(root)) {
            throw new IllegalArgumentException(
                    "public directory does not exist or is not readable: " + root);
        }

        // Default handler serving files and directory listings.
        HttpHandler fileHandler = SimpleFileServer.createFileHandler(root);

        // Custom handler for OPTIONS /hello.txt.
        Headers optionsHeaders = new Headers();
        optionsHeaders.set("Allow", "GET, HEAD, OPTIONS");
        HttpHandler optionsHandler =
                HttpHandlers.of(204, optionsHeaders, "");

        // Predicate selects OPTIONS only for the exact hello.txt resource.
        HttpHandler combined = HttpHandlers.handleOrElse(
                request ->
                        request.getRequestMethod().equals("OPTIONS")
                                && request.getRequestURI().getPath()
                                        .equals("/hello.txt"),
                optionsHandler,
                fileHandler);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/", combined);

        server.start();
        try {
            int port = server.getAddress().getPort();
            System.out.println("File server: http://127.0.0.1:" + port + "/");
            System.out.println("Press Enter to stop...");
            System.in.read();
        } finally {
            server.stop(1);
        }
    }
}
```

Compile and run with JDK 18 or later:

```bash
javac ConditionalFileServer.java
java ConditionalFileServer
```

Replace `<port>` with the port printed by the program:

```bash
curl -i http://127.0.0.1:<port>/hello.txt
curl -I http://127.0.0.1:<port>/hello.txt
curl -i -X OPTIONS http://127.0.0.1:<port>/hello.txt
curl -i -X POST http://127.0.0.1:<port>/hello.txt
curl -i -X OPTIONS http://127.0.0.1:<port>/missing.txt
```

Expected results:

| Request | Predicate | Selected handler | Result |
| --- | --- | --- | --- |
| `GET /hello.txt` | `false` | File handler | `200` if the file exists. |
| `HEAD /hello.txt` | `false` | File handler | Headers, no body. |
| `OPTIONS /hello.txt` | `true` | Options handler | `204`, header `Allow: GET, HEAD, OPTIONS`. |
| `POST /hello.txt` | `false` | File handler | `405 Method Not Allowed`. |
| `OPTIONS /missing.txt` | `false` | File handler | `405 Method Not Allowed`. |

The example shows that `handleOrElse` does not decide the status code itself. A `POST` request gets `405` because the fallback is the file handler, and the file handler only supports `GET`/`HEAD`. If you swap the fallback for another handler, the result changes according to that handler.

Press Enter in the Java terminal to call `server.stop(1)`.

## 5. Using `HttpHandlers.of()` to create static-response handlers

`HttpHandlers` also has a factory method:

```java
public static HttpHandler of(
        int statusCode,
        Headers headers,
        String body)
```

This method creates a handler that returns a fixed status, headers, and body. The `String` body is encoded in UTF-8. If the body is empty, no response body is sent; the length passed is `-1`.

Example handler returning a 405 error:

```java
Headers allowGet = new Headers();
allowGet.set("Allow", "GET");

HttpHandler notAllowed =
        HttpHandlers.of(405, allowGet, "Method Not Allowed");
```

When combined with the file handler:

```java
Predicate<Request> isGet =
        request -> request.getRequestMethod().equals("GET");

HttpHandler getOrNotAllowed = HttpHandlers.handleOrElse(
        isGet,
        fileHandler,
        notAllowed);
```

Here only `GET` requests are forwarded to the file handler; `HEAD` is also rejected by the predicate and receives 405 from the fallback. This differs from the original file handler, which supports both `GET` and `HEAD`. To keep both methods:

```java
Predicate<Request> isReadMethod = request -> {
    String method = request.getRequestMethod();
    return method.equals("GET") || method.equals("HEAD");
};
```

`HttpHandlers.of` reads and discards the request body before sending the response. This suits static-response handlers, but if you need to process body data, write a custom handler to read and validate the body first.

The `of` factory throws `IllegalArgumentException` if the status code is not a three-digit positive integer per the API contract; it throws `NullPointerException` if headers or body is null.

## 6. Combining multiple conditions with Predicate

Because `handlerTest` is a `Predicate<Request>`, you can use standard `Predicate` combinators:

- `and(other)`: both conditions must be true.
- `or(other)`: at least one condition must be true.
- `negate()`: inverts the condition result.

Example selecting `GET` requests with a `Want-Digest` header:

```java
import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpHandlers;
import com.sun.net.httpserver.Request;
import java.util.function.Predicate;

Predicate<Request> isGet =
        request -> request.getRequestMethod().equals("GET");

Predicate<Request> wantsDigest =
        request -> request.getRequestHeaders().containsKey("Want-Digest");

Predicate<Request> isGetWithDigest = isGet.and(wantsDigest);
```

Then use the combined predicate:

```java
Headers digestHeaders = new Headers();
digestHeaders.set("Content-Type", "text/plain; charset=utf-8");
HttpHandler digestHandler =
        HttpHandlers.of(200, digestHeaders, "Digest response");
HttpHandler fallback = fileHandler;

HttpHandler combined = HttpHandlers.handleOrElse(
        isGetWithDigest,
        digestHandler,
        fallback);
```

Only requests satisfying both conditions enter `digestHandler`. A `GET` without the header, a `POST` with the header, or any other request goes to the fallback.

### Nesting multiple handlers

The Javadoc illustrates nesting multiple `handleOrElse` calls:

```java
HttpHandler h1 = fileHandler;
HttpHandler getHandler =
        HttpHandlers.of(200, new Headers(), "GET response");

HttpHandler h2 = HttpHandlers.handleOrElse(
        isGet,
        getHandler,
        h1);

HttpHandler h3 = HttpHandlers.handleOrElse(
        wantsDigest.and(isGet),
        digestHandler,
        h2);
```

Execution order:

1. `h3` checks `wantsDigest.and(isGet)`; if true, it invokes `digestHandler`.
2. If false, `h3` delegates to `h2`.
3. `h2` checks `isGet`; if true, it invokes `getHandler`.
4. If false, `h2` delegates to `h1`, i.e., the file handler.

Thus, a `GET` request with `Want-Digest` is prioritized for the digest handler; a `GET` without the header goes to the get handler; all remaining methods are handled by the file handler. This is a way to build a conditional chain without writing one giant handler with deeply nested branches.

## 7. Distinguishing HttpContext routing from handleOrElse

These two mechanisms operate at different layers:

| Mechanism | Question answered | Input |
| --- | --- | --- |
| `HttpServer` / `HttpContext` | Which context/route does the request belong to? | Request URI path. |
| `HttpHandlers.handleOrElse` | Inside the selected context's handler, which handler should run? | Predicate accepting `Request` metadata. |

Processing flow:

```text
HTTP request
     |
     v
HttpServer selects HttpContext by URI path
     |
     v
Context's Filter chain
     |
     v
Composite HttpHandler from handleOrElse
     |
     +---- predicate true ----> handler
     |
     +---- predicate false ---> fallbackHandler
     |
     v
HTTP response
```

If a request matches no context, the composite handler is never invoked. Thus, `fallbackHandler` is not a server-wide fallback route and does not automatically catch all `404` errors. It is only the `else` branch inside an already-invoked HttpHandler.

## 8. Common design mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Assuming predicate receives `HttpExchange` | The API declares `Predicate<Request>`; the predicate receives only a metadata view. | Use `getRequestMethod()`, `getRequestURI()`, `getRequestHeaders()`. |
| Assuming fallback automatically returns 404 | Fallback is an arbitrary HttpHandler, not a default error mechanism. | Explicitly choose the file handler or a handler returning the needed status. |
| Using a method-only predicate when path routing is intended | Every request in the context matching that method enters the true branch. | Also check `getRequestURI().getPath()` when needed. |
| Using file handler as fallback while expecting POST to save files | File handler supports only GET/HEAD. | Write a dedicated POST/PUT handler with validation and write permissions. |
| Forgetting HEAD when creating a GET-only predicate | HEAD gets routed to fallback even though the original file handler supports HEAD. | Check both GET and HEAD if you want to preserve file-reading behavior. |
| Reading request body in the predicate | `Request` provides no API to read the body. | Move body reading into the chosen HttpHandler. |
| Passing null to any of the three parameters | The factory does not accept null arguments. | Provide valid predicate, handler, and fallback. |
| Nesting too many hard-to-read conditions | Branch ordering becomes difficult to trace. | Extract named predicates, write dedicated handlers, and test each branch. |

## 9. Principles for real applications

1. **Scope predicates to specific business requirements:** combine method, path, and headers when needed; do not check only one attribute if a route requires multiple conditions.
2. **Keep predicates lightweight:** read only immutable metadata; do not read bodies, write files, or perform side effects.
3. **Choose the fallback intentionally:** file handler suits static resources; a `405` handler suits when only certain methods are allowed; a custom handler suits when a dedicated API is needed.
4. **Remember context selection happens first:** register routes/contexts properly at the `HttpServer` layer before composing handlers.
5. **Preserve GET and HEAD intentionally:** if you guard a file handler with a GET-only predicate, HEAD will no longer reach the file handler.
6. **Do not confuse dispatch with authorization:** a predicate choosing a handler does not authenticate users or authorize resource access.
7. **Test both branches:** test predicate true, false, unsupported methods, non-matching paths, and missing/extra headers.

## 10. Self-check questions

1. What type does `HttpHandlers.handleOrElse` return?
2. What are the roles of the three parameters to `handleOrElse`?
3. When the predicate returns false, which handler is invoked?
4. Why is the fallback handler not synonymous with an error handler?
5. What metadata does `Request` provide to a predicate?
6. Why can a predicate not read the request body?
7. If the fallback is `SimpleFileServer.createFileHandler(root)`, what result does POST receive?
8. Why does a predicate checking only GET prevent HEAD from reaching the file handler?
9. What is the difference between context routing and `handleOrElse`?
10. When should you use `HttpHandlers.of` instead of writing a manual HttpHandler?

**Hands-on exercise:** run `ConditionalFileServer`, send GET, HEAD, OPTIONS, POST to `/hello.txt`, and OPTIONS to `/missing.txt`. Observe true/false predicates and which handler runs. Next, change the predicate to GET-or-HEAD and the fallback to `HttpHandlers.of(405, ...)`; confirm HEAD still reaches the file handler. Finally, build a predicate combining method and the `Want-Digest` header, and nest two `handleOrElse` calls to observe precedence.

## Official references

- [Oracle JDK 27 — `HttpHandlers`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandlers.html): signatures, true/false conditions, nested composition, `of`, and exceptions.
- [Oracle JDK 27 — `Request`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/Request.html): immutable request state, method, URI, headers, and `with`.
- [Oracle JDK 27 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): file handler, GET/HEAD, and combining with other handlers.
- [Oracle JDK 27 — `HttpServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): context selection and attaching handlers.
- [Oracle JDK 18 — `HttpHandlers`](https://docs.oracle.com/en/java/javase/18/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandlers.html): API introduced in Java 18.
