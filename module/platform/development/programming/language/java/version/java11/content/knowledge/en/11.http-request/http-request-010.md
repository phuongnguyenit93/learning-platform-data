# Mutable Builder and Immutable Request in Java 11+

**Parent topic: HTTP Request.** The `java.net.http` API was standardized in Java 11 and remains in use in modern Java. When constructing an HTTP request, Java draws a clear distinction between a **mutable `HttpRequest.Builder`** and a **built `HttpRequest` with an immutable configuration**. Understanding these two stages prevents header leakage, overwriting earlier request settings, and bugs when multiple threads build requests.

This lesson progresses from the core mechanism, runnable Java 11+ examples, `header` vs. `setHeader`, `Builder.copy()`, body publishers, request reuse, concurrency safety, compile/runtime errors, and a regression test suite. We focus on **request** behavior; `HttpClient` is the sending component and has an independent lifecycle.

## 1. Lifecycle Model of an HTTP Request

```text
HttpRequest.newBuilder(uri)
          |
          v
HttpRequest.Builder (mutable)
  - uri(...), GET(), POST(...), PUT(...)
  - header(...), setHeader(...), timeout(...)
          |
       build()
          |
          v
HttpRequest A (immutable)
          |
          +-- client.send(A, ...)
          +-- client.sendAsync(A, ...)
          |
          v
Builder still exists and can be edited further
          |
       build()
          |
          v
HttpRequest B (immutable, new object)
```

At the builder stage, configuration calls mutate the **state of the builder itself** and return that builder so calls can be chained. At the request stage, the built object has no setters to change its URI, method, headers, timeout, or body publisher.

The `HttpRequest.Builder` Javadoc specifies:

- Setters modify the **current builder**; they do not silently return a new request.
- `build()` returns **a new `HttpRequest` instance on every call**.
- Built requests are **immutable in configuration** and **can be sent multiple times**.
- Setters on the builder are **not synchronized**. Do not share the same builder across multiple threads without external synchronization.

You can think of `HttpRequest` as a configuration snapshot taken at the moment `build()` is called. This is a useful mental model for reading code. It does **not** mean Java deep-copies every object referenced by the builder, particularly a stateful custom `BodyPublisher`.

## 2. What Can Be Configured on a Builder?

In Java 11, a builder accepts:

| Setting | Typical API | Meaning |
| --- | --- | --- |
| Target address | `uri(URI)` | Valid HTTP/HTTPS destination |
| HTTP method | `GET()`, `POST(BodyPublisher)`, `PUT(BodyPublisher)`, `DELETE()`, `method(...)` | How the request interacts with the resource |
| Headers | `header(name,value)`, `headers(...)`, `setHeader(name,value)` | Request metadata |
| Request timeout | `timeout(Duration)` | Time limit for this specific request |
| Preferred HTTP version | `version(HttpClient.Version)` | Preferred HTTP/1.1 or HTTP/2, without guaranteeing the actual protocol |
| Expect: 100-continue | `expectContinue(boolean)` | Optional handshake before emitting the body when appropriate |

Two points to note:

1. `HttpRequest.newBuilder()` starts without an initial URI: calling `build()` before setting a URI throws `IllegalStateException`. `HttpRequest.newBuilder(URI)` supplies the URI upfront.
2. When no other method is configured, the builder's default method is **GET**. Writing `GET()` explicitly is also valid and clarifies intent.

Invalid header names or values can throw `IllegalArgumentException`. Certain headers (such as fields managed by the HTTP client itself) are also restricted from being set directly. Do not assume you can arbitrarily set `Content-Length` or JDK-restricted headers.

## 3. Mutating the Builder After `build()` Does Not Change Earlier Requests

This is the most important mechanism in this lesson. The example below **sends no requests to the Internet**: it only builds objects and reads their properties back.

### Runnable Example: `RequestSnapshotDemo.java`

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class RequestSnapshotDemo {
    public static void main(String[] args) {
        HttpRequest.Builder builder = HttpRequest.newBuilder(
                URI.create("https://example.org/one"))
                .timeout(Duration.ofSeconds(2))
                .header("X-Trace", "alpha")
                .GET();

        HttpRequest first = builder.build();

        builder.uri(URI.create("https://example.org/two"))
                .timeout(Duration.ofSeconds(9))
                .setHeader("X-Trace", "beta")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "payload", StandardCharsets.UTF_8));

        HttpRequest second = builder.build();

        System.out.println("first URI: " + first.uri());
        System.out.println("first method: " + first.method());
        System.out.println("first timeout: "
                + first.timeout().orElseThrow().toSeconds());
        System.out.println("first trace: "
                + first.headers().firstValue("X-Trace").orElseThrow());
        System.out.println("first has body: "
                + first.bodyPublisher().isPresent());

        System.out.println("second URI: " + second.uri());
        System.out.println("second method: " + second.method());
        System.out.println("second timeout: "
                + second.timeout().orElseThrow().toSeconds());
        System.out.println("second trace: "
                + second.headers().firstValue("X-Trace").orElseThrow());
        System.out.println("second has body: "
                + second.bodyPublisher().isPresent());
        System.out.println("same request: " + (first == second));
    }
}
```

Compile and run with JDK 11 or later:

```bash
javac --release 11 -encoding UTF-8 RequestSnapshotDemo.java
java RequestSnapshotDemo
```

Stdout:

```text
first URI: https://example.org/one
first method: GET
first timeout: 2
first trace: alpha
first has body: false
second URI: https://example.org/two
second method: POST
second timeout: 9
second trace: beta
second has body: true
same request: false
```

**Explanation:** `first` captures URI `/one`, GET, 2-second timeout, and `X-Trace: alpha`. Modifying the builder to create `second` has no effect on `first`. Each `build()` produces a distinct object, yet both can still be passed to an `HttpClient` to send.

This example uses `.headers().firstValue(...)` to inspect the captured header and `.bodyPublisher().isPresent()` to check whether the request has a body publisher. `first` has no body publisher, while `second` holds a body publisher for POST; no network calls are needed to verify these properties.

## 4. How Does `header` Differ from `setHeader`?

Two similarly named APIs with different semantics:

- `builder.header("X-Mode", "one")` **adds a value** to that header's list of values.
- Calling `header("X-Mode", "two")` again **appends** a second value under the same name.
- `builder.setHeader("X-Mode", "three")` **replaces all previously set values** for that header name.
- HTTP header names are handled **case-insensitively**; do not rely on casing differences to create two independent headers.

### Runnable Example: `HeaderMutationDemo.java`

```java
import java.net.URI;
import java.net.http.HttpRequest;

public class HeaderMutationDemo {
    public static void main(String[] args) {
        HttpRequest.Builder builder = HttpRequest.newBuilder(
                URI.create("https://example.org/data"))
                .header("X-Mode", "one")
                .header("X-Mode", "two");

        HttpRequest multiple = builder.build();

        builder.setHeader("X-Mode", "three");
        HttpRequest replaced = builder.build();

        System.out.println("multiple: "
                + multiple.headers().allValues("X-Mode"));
        System.out.println("replaced: "
                + replaced.headers().allValues("X-Mode"));
        System.out.println("original unchanged: "
                + multiple.headers().allValues("X-Mode"));
    }
}
```

```bash
javac --release 11 -encoding UTF-8 HeaderMutationDemo.java
java HeaderMutationDemo
```

```text
multiple: [one, two]
replaced: [three]
original unchanged: [one, two]
```

When handling auth tokens or request IDs needing **a single value**, use `setHeader` to replace prior configuration on the builder; be cautious of unintentionally appending multiple values with `header`. Do not store secrets in headers on a builder shared across multiple users and swap them back and forth between requests: that invites state leakage and concurrency hazards.

Request immutability means a built `HttpRequest`'s header set is unaffected by subsequent builder edits. It does **not** mean the headers present on the request are automatically secure or business-valid; populate accurate values before building.

## 5. `Builder.copy()`: Branching Configuration Directly in Java 11

`HttpRequest.Builder.copy()` **has been available since Java 11**. It creates a new builder initialized with the current state, after which each builder can be modified independently. When multiple requests share common settings like Accept, User-Agent, and timeout, `copy()` reuses configuration **before building** without branches mutating one another.

### Runnable Example: `CopyBuilderDemo.java`

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

public class CopyBuilderDemo {
    public static void main(String[] args) {
        HttpRequest.Builder base = HttpRequest.newBuilder(
                URI.create("https://example.org/items"))
                .header("Accept", "application/json")
                .setHeader("X-Mode", "base")
                .timeout(Duration.ofSeconds(5))
                .GET();

        HttpRequest.Builder child = base.copy();
        child.uri(URI.create("https://example.org/items/42"))
                .setHeader("X-Mode", "detail");

        HttpRequest baseRequest = base.build();
        HttpRequest childRequest = child.build();

        System.out.println("base URI: " + baseRequest.uri());
        System.out.println("child URI: " + childRequest.uri());
        System.out.println("base mode: " + baseRequest.headers()
                .firstValue("X-Mode").orElseThrow());
        System.out.println("child mode: " + childRequest.headers()
                .firstValue("X-Mode").orElseThrow());
        System.out.println("child Accept: " + childRequest.headers()
                .firstValue("Accept").orElseThrow());
        System.out.println("same builder: " + (base == child));
    }
}
```

```bash
javac --release 11 -encoding UTF-8 CopyBuilderDemo.java
java CopyBuilderDemo
```

```text
base URI: https://example.org/items
child URI: https://example.org/items/42
base mode: base
child mode: detail
child Accept: application/json
same builder: false
```

`copy()` is helpful when building multiple requests with the same **base configuration** and varying individual fields. However, do not share one mutable builder across threads to call `copy()` while another thread updates it; that still creates a data race. Prefer giving each thread its own builder or coordinating copying/mutation explicitly.

**API version distinction:** `HttpRequest.newBuilder(existingRequest, headerFilter)` (creating a builder from an already-built `HttpRequest`) was added after Java 11, in Java 16. It is useful on newer JDKs, but **does not compile with `--release 11`**. When Java 11 source compatibility is required, use `Builder.copy()` **before discarding the original builder**, or build a fresh request from the required fields. Do not assume `first.toBuilder()` exists: `HttpRequest` has no such instance method.

## 6. Immutability Does Not Mean a Request Must Only Be Sent Once

Under the Java 11 contract, a built `HttpRequest` can be passed to `HttpClient.send(...)` or `sendAsync(...)` **multiple times**. Three distinct aspects must be separated:

1. **Request object:** the same URI/method/headers/timeout/body publisher configuration is reused; no need to rebuild just to resend a GET.
2. **HTTP exchange:** each send produces its own `HttpResponse`. Status, headers, and response body may differ because server state changed.
3. **Business effect:** resending a POST that creates an order, payment, or upload can **duplicate side effects**. Request immutability does not automatically make an HTTP operation *idempotent*.

For requests with a body, immutability also **does not guarantee the body can be replayed successfully**: a `BodyPublisher` may read from a file, stream, supplier, or custom source. A `BodyPublisher` backed by a one-shot source cannot be reused without a way to supply a fresh source.

- `BodyPublishers.ofString(...)` is a clear choice for existing string content. Pick the charset (e.g., UTF-8) per the API contract.
- `BodyPublishers.ofInputStream(supplier)` relies on `Supplier<InputStream>`; when resending is needed, the supplier must be able to create a **fresh `InputStream`** containing the intended data for each subscription.
- Request immutability **does not** prevent external resources from changing: for example, a file modified after building the request but before its data is read.
- For POST/PUT with side effects, retry policies must account for idempotency and server rules.

Therefore, "a request can be sent multiple times" is an **API capability**, not an instruction to retry indiscriminately in every situation.

## 7. Sending the Same Captured Request and a New Request After Mutating Builder

The complete example below uses a loopback HTTP server on `127.0.0.1` without depending on Internet access. We build `/one`, mutate the builder to `/two`, and then send the first request, the second request, and **the first request once more**. The server echoes the method, path, and header received on each call.

`com.sun.net.httpserver.HttpServer` belongs to the JDK module `jdk.httpserver` and serves purely as a test fixture.

### `RequestReuseLocalDemo.java`

```java
import com.sun.net.httpserver.HttpServer;

import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class RequestReuseLocalDemo {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/", exchange -> {
            String reply = exchange.getRequestMethod() + " "
                    + exchange.getRequestURI().getPath() + " "
                    + exchange.getRequestHeaders().getFirst("X-Mode");
            byte[] bytes = reply.getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(200, bytes.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(bytes);
            }
        });

        server.start();
        try {
            String origin = "http://127.0.0.1:"
                    + server.getAddress().getPort();

            HttpRequest.Builder builder = HttpRequest.newBuilder(
                    URI.create(origin + "/one"))
                    .setHeader("X-Mode", "first")
                    .GET();

            HttpRequest first = builder.build();

            builder.uri(URI.create(origin + "/two"))
                    .setHeader("X-Mode", "second");
            HttpRequest second = builder.build();

            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .build();

            HttpResponse.BodyHandler<String> handler =
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8);

            System.out.println(client.send(first, handler).body());
            System.out.println(client.send(second, handler).body());
            System.out.println(client.send(first, handler).body());
        } finally {
            server.stop(0);
        }
    }
}
```

Compile and run (Java 11+):

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 RequestReuseLocalDemo.java
java --add-modules jdk.httpserver RequestReuseLocalDemo
```

Stdout when the loopback server receives and handles all three requests:

```text
GET /one first
GET /two second
GET /one first
```

The third send still carries path `/one` and header `first`, because `first` was built **before** the builder switched to `/two`. The output also demonstrates that an immutable GET request can be resent multiple times in this example.

Limitation of the example: it inspects response content, not TCP socket count. Three `send` calls do not imply all three requests shared a single physical connection. The focus here is **builder/request** semantics, not evaluating connection pooling.

## 8. Concurrency Safety: Mutable Builder Is Not Thread-Safe, Built Request Can Be Shared

Per the Javadoc, setters on `HttpRequest.Builder` are not synchronized. If two threads mutate the same builder concurrently, the outcome depends on unsynchronized operation ordering. Example of an anti-pattern causing logic bugs:

```java
// Anti-pattern illustration; never share a mutable builder like this.
// Thread A: sharedBuilder.uri(uriA).setHeader("X-User", "A");
// Thread B: sharedBuilder.uri(uriB).setHeader("X-User", "B");
// Thread A: HttpRequest requestA = sharedBuilder.build();
```

The configuration of `requestA` may no longer match the URI/header intended by Thread A because Thread B also modified the builder's state. This example only illustrates the concept; no specific interleaving is guaranteed.

**Recommended organization:**

- A single created `HttpClient` can be shared to send many requests.
- Each call or thread creates **its own `HttpRequest.Builder`** for its request.
- After `build()`, `HttpRequest` has an immutable configuration and can be passed between threads if the body publisher and business logic permit.
- If shared defaults are desired, write a builder/request factory method, or copy a builder during controlled initialization. Avoid keeping a global mutable builder written by arbitrary threads.

### Pattern for Creating Independent Requests per Call

File **`RequestFactory.java`** (helper class, no `main`):

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;
import java.util.Objects;

public final class RequestFactory {
    private final URI origin;

    public RequestFactory(URI origin) {
        this.origin = Objects.requireNonNull(origin);
    }

    public HttpRequest getItem(String id, String token) {
        Objects.requireNonNull(id);
        Objects.requireNonNull(token);

        return HttpRequest.newBuilder(
                    origin.resolve("/items/" + id))
                .timeout(Duration.ofSeconds(10))
                .setHeader("Accept", "application/json")
                .setHeader("Authorization", "Bearer " + token)
                .GET()
                .build();
    }
}
```

```bash
javac --release 11 -encoding UTF-8 RequestFactory.java
```

This illustrative example assumes `id` is a trusted path segment; for untrusted data, **encode the path component** properly to avoid building an unintended URI. `token` is placed into a dedicated request per call. If the system handles sensitive credentials, never print entire requests/headers to logs.

`RequestFactory` holds an immutable base URI and creates a fresh builder inside `getItem`. It stores no shared mutable builder. Once the request is returned, no setter exists for another thread to mutate `Authorization` or `timeout` on that request.

## 9. Request-Managed State vs. Client-Managed State

Do not lump all configuration into one place:

| Object | Configuration / Input | Scope |
| --- | --- | --- |
| `HttpRequest.Builder` | URI, method, headers, timeout, body publisher | Draft of a single request |
| `HttpRequest` | Built properties readable via getters | An immutable request configuration |
| `HttpClient.Builder` | Redirect policy, proxy, SSL context, connect timeout, executor, shared options | Draft of a client |
| `HttpClient` | Built client capable of sending multiple requests | Client configuration, connection/task management |
| `HttpResponse<T>` | Status, headers, body, actual HTTP version | Result of a single exchange |

For instance, **connect timeout** configured on `HttpClient.Builder.connectTimeout(...)` differs from **request timeout** on `HttpRequest.Builder.timeout(...)`. Do not create multiple clients just to set different timeouts per request: you can normally keep one client and build new requests with the appropriate timeouts.

For HTTP version, `HttpRequest.Builder.version(...)` sets the **preferred** version for the request; server and client may negotiate a different version. Inspect `HttpResponse.version()` to see the actual version used.

Making `HttpRequest` immutable does not mean `HttpClient` automatically solves all network errors, retries, backpressure, cookies/sessions, or authentication. Those concerns require explicit policies at the calling layer.

## 10. Input Errors and Commonly Confused Behaviors

When working with the builder, the following cases have practical learning value:

1. **Missing URI:** `HttpRequest.newBuilder().build()` throws `IllegalStateException` because a valid request cannot be created without a URI.
2. **Non-positive timeout:** `timeout(Duration.ZERO)` or a negative duration throws `IllegalArgumentException`.
3. **URI with unsupported scheme:** e.g., `file:///tmp/data` is not a valid HTTP request URI for this builder; the setter can throw `IllegalArgumentException`.
4. **Invalid header name/value:** empty header names or values containing illegal control characters may be rejected. Some header names are restricted by the JDK; do not try to set `Content-Length` manually when the `BodyPublisher` manages length.
5. **Confusing `header`/`setHeader`:** appending multiple values when expecting a single value can break requests or produce unexpected behavior.
6. **Mutating the builder after `build()` thinking the old request changes:** the old request retains its captured state.
7. **Sharing one builder across threads:** the builder has no thread-safety contract.
8. **Resending a POST assuming it is safe:** a request can be sent multiple times at the API level, yet business logic may create duplicate data or side effects.
9. **Assuming a body publisher is a deep immutable copy:** the request captures the publisher reference/configuration, yet external data or a custom publisher can mutate.
10. **Failing to consume response bodies:** some `BodyHandler`s return streams or publishers that must be read/closed/canceled properly to release connection resources.

**API version note:** `HttpRequest.Builder.copy()` is present in Java 11; newer helpers were added later, such as `HttpRequest.newBuilder(request, headerFilter)` in Java 16 and `HttpRequest.Builder.HEAD()` in Java 21+. If an assignment requires `javac --release 11`, use only APIs actually present in Java 11. Newer utilities do not change the mutable builder / immutable request rule.

## 11. Offline Regression Test Suite

The example below directly verifies request immutability, `copy()` independence, creation of distinct objects, and key error cases. It throws `AssertionError` on mismatch rather than using Java's `assert` statement, which can be disabled by the JVM without `-ea`.

### `RequestBuilderRegression.java`

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class RequestBuilderRegression {
    private static int checks = 0;

    private static void check(String label, boolean actual) {
        checks++;
        if (!actual) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        HttpRequest.Builder builder = HttpRequest.newBuilder(
                URI.create("https://example.org/v1"))
                .setHeader("X-State", "first")
                .timeout(Duration.ofSeconds(2))
                .GET();

        HttpRequest first = builder.build();
        HttpRequest firstAgain = builder.build();

        check("build creates new object", first != firstAgain);
        check("first URI", first.uri().toString().endsWith("/v1"));
        check("first method", first.method().equals("GET"));
        check("first timeout", first.timeout().orElseThrow()
                .equals(Duration.ofSeconds(2)));
        check("first header", first.headers()
                .firstValue("X-State").orElseThrow().equals("first"));
        check("first has no body", first.bodyPublisher().isEmpty());

        builder.uri(URI.create("https://example.org/v2"))
                .setHeader("X-State", "second")
                .timeout(Duration.ofSeconds(7))
                .POST(HttpRequest.BodyPublishers.ofString(
                        "payload", StandardCharsets.UTF_8));

        HttpRequest second = builder.build();
        check("second URI", second.uri().toString().endsWith("/v2"));
        check("second method", second.method().equals("POST"));
        check("second timeout", second.timeout().orElseThrow()
                .equals(Duration.ofSeconds(7)));
        check("second header", second.headers()
                .firstValue("X-State").orElseThrow().equals("second"));
        check("second has body", second.bodyPublisher().isPresent());

        HttpRequest.Builder copy = builder.copy();
        copy.setHeader("X-State", "third");
        HttpRequest third = copy.build();

        check("copy changed independently", third.headers()
                .firstValue("X-State").orElseThrow().equals("third"));
        check("original builder intact", builder.build().headers()
                .firstValue("X-State").orElseThrow().equals("second"));
        check("first still intact", first.headers()
                .firstValue("X-State").orElseThrow().equals("first"));

        boolean missingUriRejected = false;
        try {
            HttpRequest.newBuilder().build();
        } catch (IllegalStateException expected) {
            missingUriRejected = true;
        }
        check("missing URI rejected", missingUriRejected);

        boolean badTimeoutRejected = false;
        try {
            HttpRequest.newBuilder().timeout(Duration.ZERO);
        } catch (IllegalArgumentException expected) {
            badTimeoutRejected = true;
        }
        check("zero timeout rejected", badTimeoutRejected);

        System.out.println("PASS: " + checks + " checks");
    }
}
```

```bash
javac --release 11 -encoding UTF-8 RequestBuilderRegression.java
java RequestBuilderRegression
```

```text
PASS: 16 checks
```

**Test count:** 6 for the first request, 5 for the second request, 3 for independent `copy()` builder modification, 2 for input errors = **16**. All checks inspect `HttpRequest` state without sending network requests. On failure, an `AssertionError` naming the case is thrown.

In projects using JUnit, you can convert these cases into unit tests in your project's test framework. For actual HTTP sending, add integration tests using a test-controlled server instead of relying on the Internet or nondeterministic async completion order.

## 12. Recommended Usage Pattern

A predictable pattern in applications:

```java
// Create and store HttpClient at an appropriate service scope.
HttpClient client = HttpClient.newHttpClient();

// For each operation, construct a dedicated request and finalize its configuration:
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(10))
        .setHeader("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

This is an illustrative snippet inside a method that already has `uri`, imports, and `IOException`/`InterruptedException` handling. `HttpClient` is an object suitable for reuse per general policy; `HttpRequest.Builder` is created fresh per call; `HttpRequest` is the finalized configuration.

If many requests share a template, consider writing a factory or using `Builder.copy()` in a controlled setup step. For user-specific content, always set headers, URI, and body individually per request, avoiding a global mutable builder. A bodyless GET request can be sent multiple times; a POST with a body requires evaluating source replayability and business idempotency.

## 13. Practice Questions and Answers

**A.** Call `builder.build()` once, then call `builder.setHeader("X-Mode","new")`. Have the first request's headers changed?

**B.** Do two calls to `builder.build()` without modifying the builder return the exact same `HttpRequest` reference?

**C.** How does `builder.header("X-Tag","a").header("X-Tag","b")` differ from `builder.setHeader("X-Tag","b")`?

**D.** Can two threads concurrently mutate the same `HttpRequest.Builder` and call `build()` without synchronization?

**E.** Since `HttpRequest` is immutable, can you resend an order-creation POST infinitely many times without worrying about duplicate processing?

**F.** On JDK 11, is `Builder.copy()` available? Is `HttpRequest.newBuilder(existingRequest, filter)` available?

**Answers:**

1. **A:** No. The old request's configuration is finalized; only the builder was modified.
2. **B:** No. By contract, each `build()` returns a new `HttpRequest` instance.
3. **C:** `header` appends values; `setHeader` replaces existing values for the same name.
4. **D:** You should not. The builder is not thread-safe; give each thread its own builder or use proper synchronization.
5. **E:** No. Request immutability guarantees neither idempotency nor replayability for every `BodyPublisher`.
6. **F:** `copy()` is in Java 11. The overload creating a builder from an `HttpRequest` with a header filter was added later, in Java 16.

## Official Documentation Sources

- [Java SE 11 — HttpRequest.Builder: setters, build(), copy(), header(), setHeader()](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html).
- [Java SE 11 — HttpRequest: built requests and BodyPublisher](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html).
- [Java SE 11 — HttpClient: send(), sendAsync()](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html).
- [Java SE 11 — HttpHeaders: firstValue(), allValues()](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpHeaders.html).
- [Java SE 16 — HttpRequest.newBuilder(request, headerFilter)](https://docs.oracle.com/en/java/javase/16/docs/api/java.net.http/java/net/http/HttpRequest.html).
- [Java SE 21 — HttpRequest.Builder: still-supported APIs](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html).