# Choosing Client Scope and Connection Reuse

## 1. Why Reuse `HttpClient`?

`java.net.http.HttpClient` in Java 21 is designed to send multiple HTTP requests through the same client. Once created, an `HttpClient` is immutable (its configuration does not change) and can be used for many requests. Each instance typically manages its own connection pool for reuse when appropriate; pools are generally not shared across different `HttpClient` instances.

Therefore, creating a new client for every request often loses connection reuse opportunities and repeats network resource initialization overhead. For requests sharing the same configuration and security scope, use a client that lives long enough to serve multiple requests.

```java
private static final HttpClient HTTP_CLIENT = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .version(HttpClient.Version.HTTP_2)
        .build();

static HttpResponse<String> get(URI uri)
        throws IOException, InterruptedException {
    HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

    return HTTP_CLIENT.send(request, HttpResponse.BodyHandlers.ofString());
}
```

In this example, multiple calls to `get` share `HTTP_CLIENT`. The client configuration remains fixed, while each request has its own URI and timeout. This structure lets the client manage resources and connections across multiple request dispatches.

Reusing a client does not mean the application is guaranteed to reuse the exact same TCP connection for every request. The specific connection also depends on the HTTP protocol, server, proxy, TLS, connection state, idle time, and network conditions. The API does not expose a connection handle for the application to manually select or force a specific socket.

## 2. Distinguishing Client, Request, and Response Body Lifecycles

These three scopes have different lifecycles:

| Component | Typical Lifetime | Responsibility |
|---|---|---|
| `HttpClient` | Lifetime of the application or an integration component with a shared network configuration | Manages client configuration and shared network resources |
| `HttpRequest` | A single request dispatch or business operation | Describes the URI, method, headers, body publisher, and timeout |
| `HttpResponse`/response body | From receiving the response until the body is read or closed according to the body handler type | Reads data and releases streams/subscriptions if using a streaming body |

Do not close a client after each request if the client is designed for long-term shared use. Conversely, do not leave an unread or unclosed response stream open indefinitely just because the client is still alive.

With `BodyHandlers.ofString()` or `BodyHandlers.ofByteArray()`, the body is read into memory before the response completes for that body type. With `BodyHandlers.ofInputStream()` or `BodyHandlers.ofLines()`, the application receives a stream to read on its own and must close the stream when finished. With publisher/subscriber streaming, data must be consumed or the subscription canceled properly.

## 3. Immutable `HttpClient` Shared Across Multiple Requests

A client is configured via `HttpClient.Builder` and then created with `build()`. Once built, the client's configuration can no longer be changed. This makes it suitable for sharing a single instance across multiple threads or tasks, including concurrent requests.

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NORMAL)
        .version(HttpClient.Version.HTTP_2)
        .build();

// Can be called concurrently from multiple threads.
CompletableFuture<HttpResponse<String>> first = client.sendAsync(
        HttpRequest.newBuilder(URI.create("https://api.example.com/a")).build(),
        HttpResponse.BodyHandlers.ofString());

CompletableFuture<HttpResponse<String>> second = client.sendAsync(
        HttpRequest.newBuilder(URI.create("https://api.example.com/b")).build(),
        HttpResponse.BodyHandlers.ofString());
```

The client is immutable; individual requests can still run concurrently. There is no need to create a separate `HttpClient` for each thread. Creating separate clients should only come from genuine configuration or state-isolation needs.

Note that `HttpClient.Builder` is not thread-safe. Configure the builder in a single initialization thread, call `build()`, and then share the created client. Do not share one builder across multiple threads to mutate configuration and call `build()`.

## 4. Connection Pools and Limits of Reuse Guarantees

An `HttpClient` instance usually manages its own connection pool and can reuse those connections when appropriate. Creating many independent clients generally means multiple separate resource groups/pools, increasing connection overhead and reducing reuse across requests.

However, it is important to understand the exact level of guarantee:

- The API guarantees the client can be used for multiple requests; it does not guarantee every request will use the same connection.
- A connection may be closed by the server, proxy, peer timeout, network error, or idle policy.
- Requests to different origins cannot necessarily share a connection.
- An HTTP/2 connection can serve multiple concurrent streams; HTTP/1.1 has a different exchange model and reuse depends on connection state.
- `HttpClient` does not provide a public API to inspect or directly manage individual connections in the pool.

Therefore, reuse the client to give the implementation the opportunity to manage the pool effectively, but do not build business logic that depends on a specific connection always remaining open.

## 5. HTTP/1.1, HTTP/2, and Multiplexing

`HttpClient.Builder.version(...)` selects the preferred protocol version when available. In Java 21, the client prefers HTTP/2 by default. If HTTP/2 is not supported under the specific connection conditions, the client can fall back to HTTP/1.1.

```java
HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .build();

HttpResponse<String> response = client.send(
        HttpRequest.newBuilder(URI.create("https://example.com/health")).build(),
        HttpResponse.BodyHandlers.ofString());

System.out.println(response.version()); // Actual protocol version of the response
```

`client.version()` represents the configured/preferred version. `response.version()` indicates the version actually used for that specific response.

HTTP/2 supports multiplexing: multiple request/response streams can operate concurrently over a single connection. Therefore, when the server and network path support HTTP/2, reusing one client helps leverage connection reuse and multiplexing effectively. With HTTP/1.1, persistent connections can also be reused when appropriate, but without multiplexing multiple independent requests over the same connection in the way HTTP/2 provides.

Do not assume that simply requesting HTTP/2 guarantees every response uses HTTP/2. Check `HttpResponse.version()` if the application needs to observe the actual protocol used.

## 6. Choosing an Appropriate Lifetime Scope

### 6.1. Application- or Service-Level Client

For a service calling the same group of endpoints and sharing proxy, TLS, redirect, authentication, and cookie policy settings, it is usually best to create one client when the service initializes and use it until the service stops.

```java
final class CatalogApi implements AutoCloseable {
    private final HttpClient client;

    CatalogApi() {
        this.client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .version(HttpClient.Version.HTTP_2)
                .followRedirects(HttpClient.Redirect.NORMAL)
                .build();
    }

    HttpResponse<String> find(String id)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://catalog.example.com/items/" + id))
                .timeout(Duration.ofSeconds(8))
                .GET()
                .build();

        return client.send(request, HttpResponse.BodyHandlers.ofString());
    }

    @Override
    public void close() {
        client.close();
    }
}
```

The application container or lifecycle-management component calls `close()` when `CatalogApi` stops. The `find` method neither creates nor closes the client on each call.

### 6.2. Short-Lived Batch Task Client

If an independent task executes a group of requests and then finishes, the client can be placed in a try-with-resources block:

```java
try (HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build()) {

    for (URI uri : uris) {
        HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());
        process(response);
    }
}
```

The client is reused for all requests in the batch and closed when the batch finishes. This is a reasonable scope when the task truly owns the client and does not need to keep it alive for other work.

### 6.3. Avoid Creating a Client Inside Every Request Handler

An anti-pattern to avoid for frequently called endpoints:

```java
// Avoid: creating a new client on every handler invocation.
HttpResponse<String> call(URI uri) throws IOException, InterruptedException {
    try (HttpClient client = HttpClient.newHttpClient()) {
        return client.send(
                HttpRequest.newBuilder(uri).build(),
                HttpResponse.BodyHandlers.ofString());
    }
}
```

Closing the client immediately after each call reduces connection reuse opportunities for subsequent requests and increases resource initialization frequency. Promote the client to a field managed by the service or application lifecycle.

## 7. When Should You Create Multiple Clients?

An entire application does not necessarily need only one client. Creating multiple clients makes sense when they require different configurations or state boundaries.

| Difference | Why a separate client may be needed |
|---|---|
| Different `SSLContext` or trust/key material | Separate trust stores, client certificates, or TLS policies are required |
| Different proxy or network route | Requests traverse different proxies or network interfaces |
| Different `Authenticator` or credentials | Service-calling identities and permission scopes must be separated |
| Different `CookieHandler`/cookie store | Sessions and cookie state must be isolated, e.g., across tenants or accounts |
| Different redirect/protocol/timeout policies | Endpoint groups have different protocol requirements or operational policies |
| Different asynchronous executor | Client callback/task execution resources and policies must be separated |

For example, do not share one client with a cookie store containing sessions for multiple users if cookies could mix authentication state. In that case, separate clients or cookie handlers along appropriate session boundaries.

Each additional client can maintain its own pool and resources. Do not create separate clients merely for different URLs if configuration, security policy, and state can be shared. Conversely, do not force sharing a single client when doing so mixes credentials, cookies, or trust boundaries.

## 8. Client-Level vs. Request-Level Configuration

An important design decision is whether to place an attribute at the client level or the request level.

| Client Level (`HttpClient.Builder`) | Request Level (`HttpRequest.Builder`) |
|---|---|
| Preferred HTTP version | URI and HTTP method |
| Proxy selector | Request headers |
| `SSLContext` and `SSLParameters` | Request body publisher |
| `Authenticator` | Request timeout |
| `CookieHandler` | Specific headers such as `Accept`, `Content-Type` |
| Redirect policy | Per-call details |
| Connect timeout |  |
| Executor for async/dependent tasks |  |

For example, connect timeout is configured on the client and only takes effect when establishing a new connection. If a connection is reused, the connect timeout does not apply to that request. Request timeout is set on `HttpRequest` to bound the duration of that request according to its own policy.

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(7))
        .header("Accept", "application/json")
        .GET()
        .build();
```

Do not use connect timeout as an overall timeout for every request. The two timeouts protect different stages.

## 9. `HttpClient` Lifecycle Management in Java 21

Starting in Java 21, `HttpClient` implements `AutoCloseable` and provides lifecycle management methods: `shutdown()`, `shutdownNow()`, `awaitTermination(Duration)`, `isTerminated()`, and `close()`.

| Method | Meaning |
|---|---|
| `shutdown()` | Begins an orderly shutdown: stops accepting new requests, while already-submitted requests are allowed to complete; the method does not wait for completion |
| `awaitTermination(duration)` | Waits up to the specified duration after shutdown; returns `true` if terminated, `false` if the timeout elapsed |
| `isTerminated()` | Checks whether all operations have finished after shutdown |
| `close()` | Begins an orderly shutdown and waits for submitted operations to complete; the client stops accepting new requests |
| `shutdownNow()` | Attempts to start an immediate shutdown; there is no guarantee that all running operations will stop successfully |

For a client owned by a single component, `close()` can be called when the component stops. For an application-wide shared client, close it in a lifecycle hook during application shutdown after stopping new work and handling in-flight requests according to your shutdown policy.

Do not call `close()` on a shared client after each individual request. `close()` ends the client's lifecycle, not a single request.

### 9.1. Orderly Shutdown and Waiting for Completion

If you need to separate the moment of rejecting new requests from waiting for completion, call `shutdown()` followed by `awaitTermination`:

```java
client.shutdown();

try {
    boolean terminated = client.awaitTermination(Duration.ofSeconds(20));
    if (!terminated) {
        // Record that the client did not finish within the wait deadline.
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
}
```

`shutdown()` does not wait for existing requests to finish. `awaitTermination` performs the bounded wait. `close()` is the more concise option when you want an orderly shutdown and to wait until the client terminates.

`shutdownNow()` should only be used when an emergency stop policy requires it. The API does not guarantee that running operations will end or that all waiting parties will be notified. Handle timeouts and interruption at the application layer rather than assuming `shutdownNow` always stops all I/O immediately.

### 9.2. Closing Streaming Response Bodies Before Closing the Client

The JDK's built-in `HttpClient` requires submitted requests to complete for an orderly shutdown to finish. If an application receives a stream but does not finish reading it, close it, or cancel the stream/subscription, the request may still be considered incomplete and cause shutdown to stall.

Example with `InputStream`:

```java
HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    body.transferTo(destination);
}
```

With `BodyHandlers.ofLines()`, close the stream:

```java
HttpResponse<Stream<String>> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofLines());

try (Stream<String> lines = response.body()) {
    lines.forEach(this::processLine);
}
```

With a body publisher or custom subscriber, demand data until completion or cancel the subscription when no further reading is needed. Proper body management both frees resources and lets the client complete its orderly shutdown.

## 10. Custom Executors and Separate Lifecycles

An executor can be passed to `HttpClient.Builder.executor(...)` to run the client's asynchronous and dependent tasks:

```java
ExecutorService callbackExecutor = Executors.newVirtualThreadPerTaskExecutor();

HttpClient client = HttpClient.newBuilder()
        .executor(callbackExecutor)
        .build();
```

An application-provided executor has a lifecycle that must be managed explicitly. `HttpClient` accepts an `Executor` to use; do not assume closing the client automatically closes the executor passed in by the application. If the executor is an `ExecutorService`, its owner must decide when to shut down or close it.

Example managing both resources:

```java
try (ExecutorService callbackExecutor = Executors.newVirtualThreadPerTaskExecutor()) {
    try (HttpClient client = HttpClient.newBuilder()
            .executor(callbackExecutor)
            .build()) {

        CompletableFuture<HttpResponse<String>> response = client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

        System.out.println(response.join().statusCode());
    }
}
```

In this example, the client is closed first, and then the executor is closed. For an executor shared across multiple components, only the owning component may close the executor; never let a client or service accidentally close a shared resource.

Note: the client's executor applies to asynchronous and dependent tasks according to the builder contract. It does not mean every socket operation or every internal operation of the implementation runs directly on the application-supplied executor.

## 11. Common Mistakes When Choosing Scope and Reuse

| Practice | Consequence | Appropriate Design |
|---|---|---|
| Creating an `HttpClient` per request | Hard to reuse the connection pool; increases resource-creation cost | Use a long-lived client for groups of requests with the same configuration |
| Closing the client after each request | Subsequent requests cannot reuse the old client or pool | Close when the owning service or batch finishes |
| Sharing one client across multiple auth/cookie boundaries | Can mix session state or credentials | Separate clients or cookie handlers by security boundary |
| Leaving a response stream unclosed | Connections/requests may not be released; shutdown may stall | Read to completion, close the stream, or cancel the subscription |
| Assuming `client.version()` guarantees the protocol of every response | Server or proxy may cause a different actual protocol | Inspect `response.version()` |
| Confusing connect timeout with request timeout | Fails to properly bound response wait time | Set connect timeout on the client and request timeout on the request |
| Closing an application-supplied executor from a non-owning component | Other components lose task execution capability | Manage executor according to its own ownership |
| Using `shutdownNow()` as a guarantee to cancel all I/O | Running operations may not stop as expected | Design coordinated timeouts, cancellation, and shutdown |

## 12. Scope Selection Checklist

Before deciding to create or close a client, determine:

1. Does the request group share the same proxy, TLS, authentication, cookie, and redirect policies?
2. Can the client be created at the application or service level to serve multiple requests?
3. Which component owns the client and is responsible for closing it?
4. Are there streaming or publisher response bodies that must be closed or canceled?
5. Do requests need HTTP/2, and is the actual protocol checked via the response?
6. Are connect timeout and request timeout configured at the right levels?
7. Is there a custom executor, and who owns that executor's lifecycle?
8. Are there tenant, session, or credential boundaries that require separate clients?
9. Does shutdown stop accepting new requests, wait for existing requests, and handle timeouts/interruption properly?

## 13. Official References

- [Java SE 21 API — `HttpClient`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): immutability, connection pool management, sending multiple requests, HTTP version, and Java 21 lifecycle APIs.
- [Java SE 21 API — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): client configuration, connect timeout, executor, proxy, TLS, and version.
- [Java SE 21 API — `HttpRequest`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html): request timeout and request structure.
- [Java SE 21 API — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): handling string, byte array, input stream, lines, and publisher response bodies.
- [Java SE 21 API — `HttpResponse`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): status, headers, body, and actual HTTP version.

Create `HttpClient` instances according to the configuration and security scope to be shared, keep each client alive long enough to serve multiple requests, and close it when its owner reaches the end of its lifecycle. Reusing a client lets the implementation take advantage of connection pooling, though it does not guarantee a specific socket is always reused. With Java 21, also manage the `close`/`shutdown` lifecycle and properly close response streams so requests complete and resources are released.
