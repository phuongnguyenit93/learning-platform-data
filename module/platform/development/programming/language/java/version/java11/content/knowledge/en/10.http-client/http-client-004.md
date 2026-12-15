# Immutability and Reusing HttpClient (Java 11+)

**Topic: HTTP Client.** Starting in Java 11, `java.net.http.HttpClient` is the standard API for sending synchronous or asynchronous HTTP requests. A key point when designing long-lived applications: **create and configure a client once for a group of tasks sharing the same policy, then reuse that client to send many requests**. A built `HttpClient` is **configuration-immutable** (*immutable*), while still managing connections, tasks, and background resources.

This lesson explains what immutability means, the difference between `HttpClient.Builder` and `HttpClient`, the benefits and limits of connection reuse, how to share a client across multiple tasks, per-request configuration, lifecycle in Java 11 versus Java 21+, along with runnable examples for JDK 11 and later. The knowledge presented here still applies in modern Java.

## 1. The Three-Component Model: Client, Request, and Response

Basic flow:

```text
HttpClient.Builder --build()--> HttpClient (fixed configuration)
                                     |
                    +----------------+----------------+
                    |                                 |
                HttpRequest A                     HttpRequest B
                    |                                 |
               client.send(...)                 client.sendAsync(...)
                    |                                 |
               HttpResponse A                  CompletableFuture
                                                      |
                                                 HttpResponse B
```

- **`HttpClient`:** owns configuration spanning multiple requests: redirect policy, proxy, SSL/TLS, `Authenticator`, `CookieHandler`, executor, and preferred HTTP version. One client can send many requests.
- **`HttpRequest`:** describes *one request* (URI, method, headers, body publisher, timeout, and select options). A built request is also configuration-immutable and can be sent multiple times, provided the body publisher and business semantics allow it.
- **`HttpResponse<T>`:** the result *of one send*: status, headers, body, and associated metadata. Each send has its own response; do not confuse reusing a client with reusing a response.

A short example (illustrative snippet inside a method that handles `IOException` and `InterruptedException`):

```java
HttpClient client = HttpClient.newHttpClient();

HttpRequest first = HttpRequest.newBuilder(
        URI.create("https://example.org/first")).GET().build();
HttpRequest second = HttpRequest.newBuilder(
        URI.create("https://example.org/second")).GET().build();

HttpResponse<String> a = client.send(
        first, HttpResponse.BodyHandlers.ofString());
HttpResponse<String> b = client.send(
        second, HttpResponse.BodyHandlers.ofString());
```

You need to import the classes in `java.net.http` and `java.net.URI`. Both `send` calls use the **same** `client`. This snippet only illustrates the API structure, not a test requiring Internet access; the standalone runnable examples below use an internal HTTP server.

## 2. Immutable After Build: Distinguishing from the Mutable Builder

The Java 11 Javadoc explicitly states: once created with `build()`, `HttpClient` is *immutable* and can send multiple requests. Immutability here primarily means that **the configuration established at creation cannot be altered via setters on the client**.

`HttpClient.Builder` is different:

- `HttpClient.newBuilder()` returns a mutable builder.
- Calls such as `connectTimeout(...)`, `followRedirects(...)`, and `version(...)` mutate the builder's state and return the builder itself.
- `build()` creates a new `HttpClient` object from the current configuration.
- Modifying the builder **after creating client A** does not change A's finalized configuration; calling `build()` again creates a new client B.
- **Builder is not thread-safe** per the API contract: do not share one builder across multiple threads to call setters or build without external synchronization.

### Standalone Example: `ImmutableClientConfigDemo.java`

This example opens no network connections.

```java
import java.net.http.HttpClient;
import java.time.Duration;

public class ImmutableClientConfigDemo {
    public static void main(String[] args) {
        HttpClient.Builder builder = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .version(HttpClient.Version.HTTP_1_1);

        HttpClient first = builder.build();

        builder.connectTimeout(Duration.ofSeconds(8))
                .followRedirects(HttpClient.Redirect.NORMAL);

        HttpClient second = builder.build();

        System.out.println("first timeout: "
                + first.connectTimeout().orElseThrow().toSeconds());
        System.out.println("second timeout: "
                + second.connectTimeout().orElseThrow().toSeconds());
        System.out.println("first redirects: " + first.followRedirects());
        System.out.println("second redirects: " + second.followRedirects());
        System.out.println("same object: " + (first == second));
    }
}
```

Compile and run with JDK 11 or newer:

```bash
javac --release 11 -encoding UTF-8 ImmutableClientConfigDemo.java
java ImmutableClientConfigDemo
```

Stdout:

```text
first timeout: 3
second timeout: 8
first redirects: NEVER
second redirects: NORMAL
same object: false
```

`first` still retains its 3-second timeout and `NEVER` redirect policy even though the builder was modified afterward. `second` is a different client, with an 8-second timeout and `NORMAL` policy. Reusing the same builder **does not** make the two clients the same object or share all internal resources.

**Distinguishing configuration immutability from runtime state immutability:** the client can still open/close connections, update its internal pool, send new requests, and complete asynchronous tasks. Objects passed into the configuration such as `CookieHandler`, `Authenticator`, or `Executor` can also hold their own state. "Immutable client" does not mean every related object is immutable.

## 3. Why Should You Reuse HttpClient?

A client provides shared configuration and resource sharing across the requests it sends. In the JDK implementation, clients typically manage **their own connection pool**; creating a new client for every request can forfeit the opportunity to reuse connections.

**Potential benefits:**

1. **Reduces connection setup overhead:** with HTTP/1.1, an eligible connection can be kept alive to serve subsequent requests; new HTTPS connections can also incur an extra TLS handshake.
2. **Supports more efficient concurrent exchanges:** when HTTP/2 is successfully negotiated, multiple requests/responses can be multiplexed over an appropriate connection.
3. **Shares policies:** requests targeting the same service can share consistently configured proxy, SSL context, redirect policy, authenticator, cookie handler, and executor.
4. **Reduces repeated creation of background objects and resources:** especially when a service sends many requests.

However, **reusing `HttpClient` does not guarantee reusing the exact same TCP connection**. The server may close the connection; the network, timeouts, proxies, TLS, destination origin, pool limits, protocol version, or request state can all cause the client to open a new connection. This is an optimization opportunity the implementation can leverage, not a promise that "100% of requests share a single socket."

`HttpClient.Version.HTTP_2` is the **preferred/requested version when possible**; it is not a guarantee of the actual protocol for every response. Check `HttpResponse.version()` if your application needs to know whether HTTP/1.1 or HTTP/2 was used. In Java 11, the client defaults to preferring HTTP/2 but may fall back to HTTP/1.1 when conditions do not permit HTTP/2.

### Habit to Avoid

```java
// Do not create a new HttpClient for every request on a hot path:
HttpResponse<String> response = HttpClient.newHttpClient()
        .send(request, HttpResponse.BodyHandlers.ofString());
```

The illustrative snippet is syntactically valid; the downside lies in its **lifecycle** when executed repeatedly in an application. With thousands of calls, creating clients continuously is usually far less suitable than using a long-lived client for the same policy group.

A shared client does not mean the entire application is forced to have strictly one client. Create **multiple clients intentionally** when you need to isolate SSL contexts, proxies, authenticators, cookie/session policies, or separate resource groups.

## 4. Sending Multiple Requests with the Same Client: No-Internet Example

This example starts an HTTP server on `127.0.0.1` with an OS-chosen port, and sends **two synchronous requests** and **two asynchronous requests** through **the same `HttpClient` variable**. The output has fixed content so it does not depend on external servers.

The JDK provides a small HTTP server for testing in the `jdk.httpserver` module. This is only a fixture for demonstration; the client portion still uses Java 11's `java.net.http` API.

File **`ClientReuseLocalDemo.java`**:

```java
import com.sun.net.httpserver.HttpServer;

import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;

public class ClientReuseLocalDemo {
    public static void main(String[] args) throws Exception {
        AtomicInteger handled = new AtomicInteger();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/ping", exchange -> {
            handled.incrementAndGet();
            byte[] body = "pong".getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
            exchange.sendResponseHeaders(200, body.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(body);
            }
        });

        server.start();
        try {
            URI uri = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort() + "/ping");

            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

            HttpResponse<String> first = client.send(
                    request, HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            HttpResponse<String> second = client.send(
                    request, HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            CompletableFuture<HttpResponse<String>> async1 =
                    client.sendAsync(request,
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));
            CompletableFuture<HttpResponse<String>> async2 =
                    client.sendAsync(request,
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));

            CompletableFuture.allOf(async1, async2).join();

            System.out.println("sync: "
                    + first.statusCode() + "/" + first.body()
                    + ", " + second.statusCode() + "/" + second.body());
            System.out.println("async: "
                    + async1.join().body() + ", " + async2.join().body());
            System.out.println("requests handled: " + handled.get());
        } finally {
            server.stop(0);
        }
    }
}
```

Compile/run using JDK 11+ with the fixture module enabled:

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 ClientReuseLocalDemo.java
java --add-modules jdk.httpserver ClientReuseLocalDemo
```

Stdout when the local server handles all four requests:

```text
sync: 200/pong, 200/pong
async: pong, pong
requests handled: 4
```

Explanation:

- **`HttpClient` is created only once**, yet there are four request-sending calls. Two `send` calls wait for the response; two `sendAsync` calls return `CompletableFuture`s.
- `CompletableFuture.allOf(...).join()` waits for both async tasks to finish before printing results. Both async responses have identical content, so internal completion order does not alter stdout.
- The same immutable GET `HttpRequest` is sent multiple times. Each send returns its own response; the server counts four requests.
- The example uses `HTTP_1_1` to match the minimal test server; do not infer that a single TCP connection served all four requests. To measure actual connection reuse, you need server/network-layer socket/connection inspection tools.
- If the local server is blocked from opening sockets by the OS or a sandbox, that environment error does not mean the client API is wrong.

## 5. Sharing a Client When Multiple Threads Send Requests Concurrently

A built `HttpClient` is designed to serve many requests, including synchronous and asynchronous calls. Therefore, a service can hold **a single shared client reference** and let multiple callers send requests through it, rather than creating a new client per thread.

Distinguish these objects:

| Object | Appropriate Usage |
| --- | --- |
| `HttpClient.Builder` | Mutable, **not thread-safe**; configure during initialization |
| Built `HttpClient` | Configuration-immutable, can be shared to send many concurrent requests |
| `HttpRequest.Builder` | Mutable, **not thread-safe**; create a separate builder for requests needing different configs |
| Built `HttpRequest` | Configuration-immutable; can be resent when body publisher and business logic permit |
| `HttpResponse<T>` | Result of a single send; handle body/resources per `BodyHandler` type |

**Important:** Do not share a single `HttpRequest.Builder` and let multiple threads concurrently modify URI, headers, or body. Using one shared client while creating a **new** request builder inside each call is usually easiest to reason about.

### Dependency Injection Organization Pattern

Below is a complete service class that compiles under JDK 11. It assumes a client is created and passed in from application startup.

File **`TextApi.java`**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;

public final class TextApi {
    private final HttpClient client;

    public TextApi(HttpClient client) {
        this.client = Objects.requireNonNull(client);
    }

    public CompletableFuture<String> getText(URI uri) {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        return client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
                .thenApply(response -> {
                    if (response.statusCode() != 200) {
                        throw new IllegalStateException(
                                "HTTP status: " + response.statusCode());
                    }
                    return response.body();
                });
    }
}
```

Compile separately (the class has no `main`, so it cannot run directly):

```bash
javac --release 11 -encoding UTF-8 TextApi.java
```

Example of how application startup might use it:

```java
HttpClient shared = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .followRedirects(HttpClient.Redirect.NORMAL)
        .build();

TextApi api = new TextApi(shared);
// Multiple api.getText(uri) calls use the same shared client.
```

This is an **integration snippet**, not a program with `main` or stdout. The `client` reference is assigned once and stored in a `final` field; each call to `getText` builds its own request with its own timeout.

Reusing the client does **not** automatically guarantee the service has proper logic for retries, authentication, idempotency, backpressure, or concurrency limits. Handle those requirements explicitly in the calling layer.

## 6. Which Configuration Belongs to the Client, and Which to the Request?

| Scope | Example Configuration | When You Want to Change It |
| --- | --- | --- |
| **Client** | `connectTimeout`, `followRedirects`, proxy, `SSLContext`, `Authenticator`, `CookieHandler`, executor, preferred HTTP version | Build another client for a different policy |
| **Request** | URI, HTTP method, headers, body publisher, per-request timeout, version if specified | Create another `HttpRequest`; keep the client |
| **Response** | Status code, headers, body, actual HTTP version | Receive a fresh result from each send |

Two timeouts to distinguish:

- `HttpClient.Builder.connectTimeout(Duration)`: applies **when a new connection must be established**. If a suitable existing connection is reused, this connect timeout does not govern the request's execution duration.
- `HttpRequest.Builder.timeout(Duration)`: timeout for the **specific request**. You can set different values for two requests sent through the same client.

### Standalone Example: `ClientAndRequestTimeouts.java`

The example sends no network requests; it only prints the built configurations.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

public class ClientAndRequestTimeouts {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(4))
                .build();

        URI endpoint = URI.create("https://example.org/api");
        HttpRequest quick = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(2))
                .GET()
                .build();
        HttpRequest slower = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(20))
                .GET()
                .build();

        System.out.println("client connect: "
                + client.connectTimeout().orElseThrow().toSeconds());
        System.out.println("quick request: "
                + quick.timeout().orElseThrow().toSeconds());
        System.out.println("slower request: "
                + slower.timeout().orElseThrow().toSeconds());
    }
}
```

```bash
javac --release 11 -encoding UTF-8 ClientAndRequestTimeouts.java
java ClientAndRequestTimeouts
```

```text
client connect: 4
quick request: 2
slower request: 20
```

Two requests have different timeouts while the client configuration stays the same. The address `example.org` is used only to construct a URI; this example performs no network I/O.

**Note on HTTP version:** choosing `client.version()` or `HttpRequest.Builder.version(...)` only expresses the preferred/requested version when possible; inspect `response.version()` to learn the actual version. Do not treat an HTTP/2 preference as a promise that every server uses HTTP/2.

## 7. The Client Is Immutable, but Cookies, Auth, and Executors Have State

`HttpClient`'s "immutability" does not mean everything attached to the client is a constant:

- `CookieHandler` can store, add, or remove cookies depending on responses and policies. If sharing a cookie handler, consider user/tenant or session boundaries.
- `Authenticator` may consult a credential source, cache, or internal state. Do not accidentally share one user's session/credentials with another user merely out of a desire to reuse a client.
- A custom `Executor` is an object managing tasks and threads; it has its own lifecycle and capacity limits.
- `SSLContext`, `ProxySelector`, and custom handlers have policies whose sharing scope must be evaluated.

**Principle:** Reuse a client within an **appropriate configuration and security boundary**. One client shared for many requests under the same policy is sensible; if two groups of requests require genuinely different cookies/authorization/TLS/proxy settings, create separate clients with clear configurations.

For instance, a multi-tenant service should review how Authorization headers, cookies, and handlers are attached before creating a singleton client. You can continue reusing a client while setting headers on **each `HttpRequest`** if security policy allows; do not store per-user changing tokens in unsynchronized shared variables.

## 8. Resending an HttpRequest: Immutability Does Not Mean Operations Are Always Safe to Repeat

The Javadoc for `HttpRequest.Builder` states that an `HttpRequest` object after `build()` is immutable and **can be sent multiple times**. This is useful for GET requests with the same URI and headers, as in the local server example.

However, you must check the **body publisher** and **business semantics**:

- A GET with no body is usually easy to reuse data-wise. Still, the server may change its response between calls.
- A POST that creates an order or transfers money can cause **duplicate side effects** if sent multiple times; request immutability does not make POST idempotent. When retries are needed, use a server-supported idempotency mechanism and an explicit policy.
- If the body comes from a data source that can only be read once, ensure the publisher can supply data for **every send**. Do not assume every custom `BodyPublisher` can replay indefinitely.
- `BodyPublishers.ofInputStream(...)` uses a `Supplier<InputStream>` to provide a stream; when resending, the supplier must be capable of providing a fresh source if the payload must be repeated.
- Authentication headers or `X-Request-ID` values that vary per attempt must be placed into a **new** request, even while still using the shared client.

Example of good organization:

```java
// client has already been created and stored outside the loop
for (String id : ids) {
    HttpRequest request = HttpRequest.newBuilder(
            URI.create("https://example.org/items/" + id))
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();
    client.sendAsync(request, HttpResponse.BodyHandlers.discarding());
}
```

This is an **illustrative snippet**, assuming `ids` and `client` are already declared. In a real application, you must **retain and manage the returned `CompletableFuture`s**, handle errors, and await or bound task concurrency appropriately; firing and discarding futures can leave errors unobserved. The address in the example is not meant to be run directly.

## 9. Lifecycle Management: Java 11 vs. Java 21 and Later

This is an important version distinction to write modern code correctly:

**Java 11 through Java 20:**

- `HttpClient` **does not implement `AutoCloseable`** and does not have today's `close()` or `shutdown()` methods.
- Consequently, `try (HttpClient client = ...)` and `client.close()` **do not compile when targeting `--release 11`**.
- The usual sound practice: keep the client for the lifecycle of the component/service; manage request results, streaming bodies, and custom executors as the application's responsibility.

**Java 21 and later:**

- `HttpClient` implements `AutoCloseable`; it has `close()`, `shutdown()`, `shutdownNow()`, `awaitTermination(Duration)`, and `isTerminated()` (these APIs were added in Java 21).
- `close()` initiates an orderly shutdown: it rejects new requests and waits for prior requests to finish per its contract.
- `shutdown()` initiates stopping acceptance of new requests without waiting; `awaitTermination(...)` can be used when a bounded wait is needed.
- `shutdownNow()` is best effort, not a guarantee of instantaneously stopping every activity. Avoid interrupting requests whose results the application still needs.
- In both generations, streaming response bodies or publishers must be fully read/closed/cancelled properly. From Java 21 onward, if a streaming body is abandoned, an orderly `close()` may block for a long time because the request has not completed.

Illustration **for Java 21+ only**:

```java
// Java 21+ (does not compile with --release 11)
try (HttpClient client = HttpClient.newHttpClient()) {
    // Send requests and handle responses/bodies here.
} // close() at end of scope
```

This is an **illustrative snippet**, not a standalone program. In a server application handling incoming requests, you should not create a client in try-with-resources **per request handler invocation** if the goal is long-lived pool sharing. Close the client when its owning component reaches the end of its lifecycle, after handling tasks that need to finish.

**Why is the client still called immutable in Java 21+ despite having `close()`?** Immutability refers to the client's **configuration** after building; opening connections, sending requests, completing tasks, or transitioning to a shutdown state is **operational/lifecycle state**, not mutating the proxy, SSL context, or redirect policy.

## 10. Executors and Application Resources

If no executor is supplied, the JDK implementation creates a default executor to serve the client's asynchronous tasks. Repeatedly creating many clients can bring along many resource pools that are hard to track.

When a dedicated executor is needed:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
HttpClient client = HttpClient.newBuilder()
        .executor(executor)
        .build();
```

This is an illustrative snippet requiring imports for `java.util.concurrent.ExecutorService` and `java.util.concurrent.Executors`. The application must manage an executor **it created itself**, matching its actual lifecycle and load. Do not call `executor.shutdown()` arbitrarily while requests or dependent tasks still need the executor; doing so can cause errors or disrupt completion. On Java 21+, closing the client and shutting down a custom executor must be coordinated according to the system's shutdown policy.

Do not assume that every `sendAsync` call uses a single fixed thread or that a client has only one connection. Thread counts, pools, and task scheduling are implementation details that vary by JDK and workload. When you need to cap load, enforce concurrency limits at the application level, measure with appropriate tools, and do not infer capacity from client count.

## 11. What Should You Test When Reusing a Client?

A reliable test suite should separate **API-guaranteed behavior** from **environment-dependent performance/connection behavior**.

| Test Group | What to Verify | What Not to Assume |
| --- | --- | --- |
| Configuration immutability | Changing builder after build does not alter the already-created client | Two clients from the same builder are the same instance |
| Logical reuse | One client can send multiple requests and receive separate responses | Every request shares the exact same socket |
| Sync / async | `send` waits for response; `sendAsync` returns a future and completes | Async requests always finish in submission order |
| Request scope | Different URIs, headers, and timeouts do not force creating a new client | `connectTimeout` replaces per-request timeout |
| Concurrent builders | Each thread/call uses its own request builder | Sharing a mutable builder is thread-safe |
| Body streaming | Consume/close body per handler | Reading partially and abandoning still frees all resources |
| Java 21+ lifecycle | Shutdown/close after task completion; no new sends after shutdown | `shutdownNow` guarantees immediate cancellation of all work |

### Offline Configuration Test Suite

File **`ClientReuseAssertions.java`**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

public class ClientReuseAssertions {
    private static int checks = 0;

    static void check(String label, boolean condition) {
        checks++;
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        HttpClient.Builder builder = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER);

        HttpClient first = builder.build();
        builder.connectTimeout(Duration.ofSeconds(7))
                .followRedirects(HttpClient.Redirect.ALWAYS);
        HttpClient second = builder.build();

        check("first timeout",
                first.connectTimeout().orElseThrow().equals(
                        Duration.ofSeconds(3)));
        check("second timeout",
                second.connectTimeout().orElseThrow().equals(
                        Duration.ofSeconds(7)));
        check("first redirects",
                first.followRedirects() == HttpClient.Redirect.NEVER);
        check("second redirects",
                second.followRedirects() == HttpClient.Redirect.ALWAYS);
        check("different clients", first != second);

        URI uri = URI.create("https://example.org/ping");
        HttpRequest a = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2)).GET().build();
        HttpRequest b = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10)).GET().build();

        check("request A timeout",
                a.timeout().orElseThrow().equals(Duration.ofSeconds(2)));
        check("request B timeout",
                b.timeout().orElseThrow().equals(Duration.ofSeconds(10)));
        check("client unchanged",
                first.connectTimeout().orElseThrow().equals(
                        Duration.ofSeconds(3)));

        System.out.println("PASS: " + checks + " checks");
    }
}
```

```bash
javac --release 11 -encoding UTF-8 ClientReuseAssertions.java
java ClientReuseAssertions
```

```text
PASS: 8 checks
```

Check count: two client timeouts, two redirect policies, two different clients, two request timeouts, and one check that the client stayed unchanged — **8** total. If any condition is false, the program throws `AssertionError` with the case name. Because there is no `send`, the test does not access `example.org`.

**To verify real connection reuse**, use integration tests against a server/proxy with connection-ID logging or network analysis tools, while considering keep-alive policies, HTTP version, TLS, and environment timeouts. Do not write an assertion that 100 requests are guaranteed to open strictly one socket; that is not a Javadoc guarantee.

## 12. Common Mistakes

1. **Creating `HttpClient.newHttpClient()` on every call.** The system loses the chance to share resources/connections; prefer a client retained for the service lifecycle.
2. **Having multiple threads mutate the same `HttpClient.Builder` or `HttpRequest.Builder`.** Builders are mutable and not thread-safe; share only built objects when their contracts allow.
3. **Thinking immutable means no connection pool, cookies, or background tasks.** It is **configuration** immutability, not elimination of runtime state.
4. **Setting the whole request's timeout via `connectTimeout`.** That value only applies when establishing a connection; use `HttpRequest.timeout` for a request's specific deadline.
5. **Assuming `version(HTTP_2)` forces every server to use HTTP/2.** Check `HttpResponse.version()` instead of looking only at client preference.
6. **Reusing a request containing a one-shot body or a POST with side effects.** Review the publisher and retry/idempotency semantics.
7. **Sharing cookies/credentials across inappropriate security boundaries.** Design auth/session policies before reusing a client.
8. **Abandoning the `CompletableFuture` from `sendAsync`.** Observe errors and manage task count, completion, and cancellation.
9. **Closing a shared client too early on Java 21+.** A shared client should live until its owning component shuts down; complete or cancel requests per policy.
10. **Calling `client.close()` in code that must run on Java 11.** The `HttpClient` close API exists only from Java 21 onward; distinguish versions when compiling.
11. **Failing to consume/close streaming response bodies.** Doing so can hold connections and resources open and block graceful shutdown.

## 13. Review Questions

**A.** Must two `client.send(...)` calls using the same client object necessarily use the same TCP connection?

**B.** Does modifying `HttpClient.Builder.followRedirects(...)` after `build()` update the already-created client?

**C.** An application needs two requests with timeouts of 3 and 20 seconds; must it create two clients?

**D.** Should a single `HttpRequest.Builder` be shared across multiple threads?

**E.** Does `try (HttpClient client = HttpClient.newHttpClient())` compile with `--release 11`?

**F.** If the same POST `HttpRequest` is sent a second time, is business logic automatically protected from duplicate processing?

**Answers:** A: No; there is an opportunity for connection reuse, not a guarantee. B: No; a built client has a fixed configuration. C: No; use different `HttpRequest.timeout(...)` values. D: No, builders are not thread-safe. E: No; `AutoCloseable/close` on `HttpClient` appeared in Java 21. F: No; you must consider idempotency and body replayability.

## Official Documentation

- [Java SE 11 — HttpClient: immutable after build; send and sendAsync](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html).
- [Java SE 11 — HttpClient.Builder: configuration and non-thread-safety of builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html).
- [Java SE 11 — HttpRequest.Builder: immutable request after build, can be sent multiple times](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html).
- [Java SE 11 — HttpRequest and BodyPublisher](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html).
- [Java SE 21 — HttpClient.close, shutdown, AutoCloseable (added in 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html).
- [Java SE 26 — HttpClient: modern resource management and connection sharing](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html).