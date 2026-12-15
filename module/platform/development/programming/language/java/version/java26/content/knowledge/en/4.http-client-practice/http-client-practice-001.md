# Reusing HttpClient and Managing Connection Pools

In a Java application, create one HttpClient per long-lived communication configuration and reuse it across multiple requests. Each JDK HttpClient typically manages its own connection pools; creating a new client for every request usually forfeits connection reuse and incurs additional TCP, TLS, or QUIC setup overhead.

Java 26 provides the official HttpClient API in the java.net.http module. The API supports sending synchronous or asynchronous requests over HTTP/1.1, HTTP/2, and HTTP/3, while managing connections internally within the client. Applications need to understand the client lifecycle, how response bodies are consumed, and the actual scope of system properties before tuning connection pools.

## 1. Why Reuse HttpClient?

Establishing a new HTTP connection can require multiple steps: DNS resolution, opening a TCP connection, performing a TLS handshake, and negotiating HTTP/2 via ALPN. With HTTP/3, the client must establish a QUIC connection and the integrated TLS handshake within QUIC. These steps consume time, CPU, and network resources.

When reusing a single HttpClient, the implementation can reuse valid existing connections to the same origin. Common benefits include:

- Fewer socket opens and handshakes.
- Lower latency for subsequent requests to the same host.
- Lower CPU cost for TLS and protocol setup.
- Reuse of HTTP/2 or HTTP/3 connections to carry multiple concurrent streams when the server and network allow.
- Centralized configuration of proxy, TLS, authenticator, cookies, and redirect policies in one place.
- Fewer clients, executors, and background resources to manage.

Once created, an HttpClient is immutable: its configuration does not change after building. The same instance can be used to send multiple requests from different parts of the application. Each client typically manages its own connection pool; pools are generally not shared across different HttpClient instances.

Therefore, creating a new client on every API call is usually disadvantageous:

~~~java
// Do not create a new client for each request.
HttpResponse<String> fetch(URI uri)
        throws IOException, InterruptedException {

    HttpClient client = HttpClient.newHttpClient();

    HttpRequest request = HttpRequest.newBuilder(uri)
            .GET()
            .build();

    return client.send(
            request,
            HttpResponse.BodyHandlers.ofString());
}
~~~

The client in the example above is used only once. Subsequent requests create another client and typically cannot reuse the previous client's pool. Furthermore, it becomes difficult for the application to control the lifecycle of background resources created by many clients.

## 2. Connection Pools Behave Differently Across HTTP Versions

The connection pool is an internal mechanism that retains reusable connections. The Java API does not require the application to manage sockets manually or return connections to the pool itself.

| Protocol | Typical Reuse Pattern | Key Considerations |
|---|---|---|
| HTTP/1.1 | Keep-alive connections can serve sequential requests to the same origin | Concurrent requests may require multiple connections; the response body must be consumed or closed for the connection to have a chance of being reused |
| HTTP/2 | One connection has multiple streams, allowing multiple requests/responses to be active concurrently | Concurrent stream count is affected by peer limits and implementation; do not assume one request always gets its own connection |
| HTTP/3 | One QUIC connection can carry multiple HTTP/3 streams | Connections use UDP and QUIC; idle connection retention time can be configured via dedicated JDK properties |

**HTTP/1.1:** after a response is fully read, the keep-alive connection can return to the cache to serve the next request. If the application holds a streaming response body without reading it completely or closing it, the connection may not be ready for reuse.

**HTTP/2:** multiplexing allows multiple streams over the same connection. The client can send multiple concurrent requests without opening a TCP connection per request. However, the server may limit the number of concurrent streams, and the client may need additional connections in specific situations.

**HTTP/3:** multiple streams can run on the same QUIC connection. The connection can be reused for subsequent requests while still valid. Proxy configuration, UDP, TLS, and HTTP/3 discovery mechanisms still affect whether the protocol is used.

Applications must not assume that an origin always has exactly one connection, or that every request will always use the same connection. The specific decision belongs to HttpClient and depends on the protocol, network conditions, server limits, idle time, and connection errors.

## 3. Creating a Shared HttpClient in an Application

An application should generally manage HttpClient at a scope matching the application lifecycle:

- Command-line applications: create the client at program startup, pass it to functions that send requests, and close it when the program finishes.
- Web applications or services: register the client as a shared dependency or container-managed singleton.
- Applications with multiple endpoint groups requiring different TLS, proxy, or authentication settings: create one client per isolated configuration and reuse each of those clients.

The example below creates a client once and uses it for multiple requests:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ReusedHttpClientDemo {

    private static HttpResponse<String> get(
            HttpClient client,
            URI uri)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(15))
                .GET()
                .build();

        return client.send(
                request,
                HttpResponse.BodyHandlers.ofString());
    }

    public static void main(String[] args)
            throws IOException, InterruptedException {

        try (HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NORMAL)
                .build()) {

            URI firstUri = URI.create("https://api.example.test/profile");
            URI secondUri = URI.create("https://api.example.test/orders");

            HttpResponse<String> first = get(client, firstUri);
            HttpResponse<String> second = get(client, secondUri);

            System.out.println(first.statusCode());
            System.out.println(second.statusCode());
        }
    }
}
~~~

This example illustrates passing the same client to two operations. Replace the two URIs with your application's actual HTTPS endpoints. If both URIs share the same origin and the connection remains valid, HttpClient can reuse the opened connection.

In applications using dependency injection, do not build the client inside per-request handler methods. Register the client at the application configuration layer and inject that instance into services that need to make HTTP calls. If multiple clients are needed, distinguish them by clear configuration and purpose—for example, a client for internal services and a client for a partner with a separate truststore.

Do not share a single client if request groups require different security or proxy settings that cannot be safely represented by the same client configuration. In that case, create separate clients along configuration boundaries while still reusing each instance.

## 4. Lifecycle Management: Create Once, Close at the Right Time

Since Java 21, HttpClient implements AutoCloseable and provides lifecycle management methods such as close(), shutdown(), shutdownNow(), and awaitTermination(). These APIs are available in Java 26.

Practical rules:

1. Create the client when the application component starts.
2. Use that client for requests throughout the component's lifecycle.
3. When the application stops, stop accepting new work and wait for in-flight requests to finish.
4. Close the client after tasks have completed or been handled according to the shutdown policy.

A try-with-resources block in main is suitable for short-lived applications:

~~~java
try (HttpClient client = HttpClient.newHttpClient()) {
    // Send the required requests here.
    // When exiting the block, the client is closed.
}
~~~

Do not wrap each individual request in try-with-resources inside a long-running service:

~~~java
// Do not do this: closing the client after every call.
HttpResponse<String> getOne(URI uri)
        throws IOException, InterruptedException {

    try (HttpClient client = HttpClient.newHttpClient()) {
        HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
        return client.send(
                request,
                HttpResponse.BodyHandlers.ofString());
    }
}
~~~

Closing the client immediately after each operation negates the benefits of connection reuse and creates extra resource initialization/teardown cycles.

### Shutdown Methods

| Method | Meaning |
|---|---|
| shutdown() | Stops accepting new requests and allows already-submitted requests to complete; does not wait |
| awaitTermination(Duration) | Waits for submitted operations to complete within the specified duration |
| close() | Performs an orderly shutdown and waits for the client to terminate |
| shutdownNow() | Requests immediate termination; in-flight operations may be interrupted and there is no guarantee all operations terminate immediately |
| isTerminated() | Checks whether the client has terminated after shutdown |

For running services, close the client in an application shutdown hook or container lifecycle callback. Ensure no other component submits requests after shutdown begins.

Do not routinely call shutdownNow() after every request. It is an emergency stop option that can interrupt in-flight operations. Prefer an orderly shutdown and close() when waiting for completion.

## 5. Consuming the Response Body to Release Resources

A request does not end simply when the status code or headers are received. Reading the response body is also part of the HTTP exchange lifecycle.

Common BodyHandlers manage this differently:

- BodyHandlers.ofString() reads the body into a string before the response completes.
- BodyHandlers.ofByteArray() reads the body into a byte array.
- BodyHandlers.ofFile() writes the body to a file.
- BodyHandlers.ofInputStream() returns an InputStream for the application to read and close itself.
- BodyHandlers.ofPublisher() provides the body as a reactive publisher; the subscriber must follow flow control and complete or cancel the subscription.

Example with BodyHandlers.ofInputStream():

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.test/large-export"))
        .GET()
        .build();

HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    body.transferTo(java.io.OutputStream.nullOutputStream());
}
~~~

This example reads the entire body and closes the stream. In a real application, replace the null output with appropriate storage or a data processor. If you need to stop midway, close the stream to signal to the client that the application is no longer reading data.

With a custom BodySubscriber, you must request data until receiving onComplete or onError, or cancel the subscription when data is no longer needed. Failing to read, close, or cancel the body properly can leave the request open, delay resource release, and cause close() to wait for a long time.

Do not retain a response InputStream in a cache or object field after processing is complete. Close the stream in the exact scope where it is used, even if processing throws an exception.

## 6. Using sendAsync and Controlling Concurrent Requests

sendAsync() lets you send a request without blocking the calling thread. Multiple requests can share a single HttpClient. This is useful when calling multiple independent endpoints or building I/O pipelines.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;
import java.util.concurrent.CompletableFuture;

List<URI> uris = List.of(
        URI.create("https://api.example.test/users"),
        URI.create("https://api.example.test/products"),
        URI.create("https://api.example.test/orders"));

List<CompletableFuture<HttpResponse<String>>> futures =
        uris.stream()
                .map(uri -> {
                    HttpRequest request = HttpRequest.newBuilder(uri)
                            .GET()
                            .build();

                    return client.sendAsync(
                            request,
                            HttpResponse.BodyHandlers.ofString());
                })
                .toList();

CompletableFuture.allOf(
        futures.toArray(CompletableFuture[]::new)).join();

for (CompletableFuture<HttpResponse<String>> future : futures) {
    HttpResponse<String> response = future.join();
    System.out.println(
            response.statusCode() + " " + response.version());
}
~~~

allOf(...).join() completes when all futures complete, but it throws CompletionException if any request fails. In real applications, handle errors per future or use appropriate exceptionally/handle branches so one failed request does not lose results from the remaining requests.

The same client is used for all requests. If the URIs share the same origin and the client has negotiated HTTP/2 or HTTP/3 with the server, they can be multiplexed over the same connection. With HTTP/1.1, multiple concurrent requests may require more connections.

Do not dispatch an unbounded number of requests simply because sendAsync() is non-blocking. A large number of concurrent futures still consumes memory, bandwidth, sockets, processing threads, and server capacity. The connection pool is not a business-level load-limiting mechanism.

In real applications, enforce concurrency limits at the application layer using a bounded queue, a Semaphore, or a framework bulkhead mechanism. Limits can be categorized by target service, priority, or operation type. When the limit is reached, the system should wait, reject in a controlled way, or return an appropriate error rather than continuing to create unlimited requests.

Conceptual example using Semaphore:

~~~java
Semaphore permits = new Semaphore(32);

// Before sending a request:
permits.acquire();

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

future.whenComplete((response, error) -> permits.release());
~~~

The snippet above limits the number of waiting or active requests within the scope sharing the Semaphore to at most 32. In production code, handle InterruptedException on acquire, ensure the permit is released exactly once across all error branches, and do not hold the permit longer than necessary for processing. If there are multiple request types, choose limits based on actual load rather than defaulting to 32.

The stream limit advertised by a server over HTTP/2 or HTTP/3 and application-layer concurrency limits are two different concerns. Do not use an HTTP/2 or HTTP/3 push stream system property as a substitute for controlling business request concurrency.

## 7. Connection Pool Configuration Properties in JDK 26

The public HttpClient API does not expose methods such as setMaxConnections(), getPoolSize(), or retrieving the list of currently held sockets. Pool mechanics are an implementation detail. However, the JDK 26 java.net.http module documentation publishes several system properties for configuring the JDK's built-in implementation.

Properties directly related to the idle connection cache:

| System property | Default in JDK 26 | Scope |
|---|---:|---|
| jdk.httpclient.connectionPoolSize | 0 | Maximum number of connections kept in the HTTP/1.1 keep-alive cache; 0 means the cache is unbounded by this property |
| jdk.httpclient.keepalive.timeout | 30 seconds | How long idle HTTP connections are kept in the keep-alive cache; by default applies to HTTP/1.1, HTTP/2, and HTTP/3 |
| jdk.httpclient.keepalive.timeout.h2 | Follows keepalive.timeout | How long idle HTTP/2 connections are kept; if unset, uses keepalive.timeout |
| jdk.httpclient.keepalive.timeout.h3 | Follows keepalive.timeout.h2 | How long idle HTTP/3 connections are kept; if unset, uses the HTTP/2 value |

Understanding the exact scope:

- connectionPoolSize only describes the number of connections kept in the HTTP/1.1 keep-alive cache. It is neither a limit on total concurrent requests nor a limit on total active connections across all protocols.
- HTTP/2 and HTTP/3 multiplex multiple streams over a connection. Do not use connectionPoolSize to infer how many streams or requests can run concurrently.
- keepalive.timeout controls how long idle connections are retained in the cache. It is not a request timeout, connect timeout, or maximum duration for an active request.
- These properties apply to the JDK's built-in HttpClient implementation. Another implementation may not support them.
- The JDK documentation does not guarantee that changing properties via System.setProperty() at runtime will take effect. Configure them at JVM startup or in conf/net.properties according to JDK guidance.

Example configuration at JVM startup:

~~~powershell
java -Djdk.httpclient.connectionPoolSize=32 -Djdk.httpclient.keepalive.timeout=20 -Djdk.httpclient.keepalive.timeout.h2=45 -Djdk.httpclient.keepalive.timeout.h3=45 -jar app.jar
~~~

In this example, the HTTP/1.1 cache is capped at 32 idle connections; the default retention time is 20 seconds, while HTTP/2 and HTTP/3 are set separately to 45 seconds. These numbers only illustrate configuration syntax, not optimal values for every application. Measure load and observe the server before changing them.

If you want to configure a specific JDK installation, you can inspect conf/net.properties in the JDK installation directory and add properties according to that version's documentation. Values passed on the JVM command line override those in the file. Document any modified values in operational documentation to avoid hard-to-spot differences between development machines and production.

Do not confuse java.net.http properties with legacy URLConnection properties such as http.keepAlive, http.maxConnections, or http.keepAlive.time.server. Those are not published connection pool configuration APIs for java.net.http.HttpClient. Avoid copying configurations from old HttpURLConnection guides into applications using the modern HttpClient.

Properties prefixed with jdk.httpclient are JDK implementation configuration details, not a portable Java SE contract. When upgrading JDK versions or switching vendors, re-check the module documentation and benchmark before relying on them.

## 8. Timeout and Connection Keep-Alive Duration Are Different Concepts

Time-related settings that are often confused:

| Setting | Purpose | Where Configured |
|---|---|---|
| connectTimeout | Limits time to establish a new connection | HttpClient.Builder.connectTimeout() |
| HttpRequest.timeout | Limits execution time for a single request | HttpRequest.Builder.timeout() |
| keepalive.timeout | How long an idle connection is kept in the cache | JDK system property |
| keepalive.timeout.h2 / keepalive.timeout.h3 | How long an idle HTTP/2 or HTTP/3 connection is kept | JDK system property |

Timeout configuration example:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.test/data"))
        .timeout(Duration.ofSeconds(20))
        .GET()
        .build();
~~~

Connect timeout applies only to establishing a new connection. If the client already has a suitable connection in the pool, the request may not need to open a new connection. Request timeout applies to the request operation per the API; it is not an idle connection retention policy.

Do not shorten keepalive timeout to deal with a slow-responding API. Investigate the root cause using request timeout, logs, server processing time, and network conditions. Similarly, do not increase connect timeout to make the connection pool hold sockets longer.

## 9. Observing Connection Reuse

There is no public Java SE API to query how many connections HttpClient currently holds in its pool or which connection is being reused. Do not use reflection on JDK internal classes to retrieve this information, because the implementation may change across updates.

Reuse can be verified using multiple sources of evidence:

1. **HTTP Client logging:** enable logging in a test environment to observe requests, errors, and channel activity.
2. **Server access/connection logs:** record connection IDs, peer ports, or handshake counts on the server if the server platform supports it.
3. **Packet capture:** observe TCP/TLS connection opens or QUIC handshakes with Wireshark.
4. **Timing measurements:** compare the first request and subsequent requests under the same conditions; this is a performance indicator, not standalone proof.
5. **Response metadata:** log response.version() to see whether the request used HTTP/1.1, HTTP/2, or HTTP/3; the HTTP version alone does not directly tell you which connection the pool reused.

JDK 26 publishes the jdk.httpclient.HttpClient.log property for the built-in HttpClient implementation. You can enable log categories such as errors, requests, trace, and channel via a JVM option:

~~~powershell
java -Djdk.httpclient.HttpClient.log=errors,requests,trace,channel -jar app.jar
~~~

The logger is named jdk.httpclient.HttpClient and uses the Platform Logging API at INFO level. Configure an appropriate logging backend to capture the logs. When analyzing HTTP/3, JDK 26 also supports the http3 and quic log categories; for example, quic:control:retransmit can help observe QUIC control and packet recovery.

Enable detailed logging only in test environments or during active investigation windows. Avoid enabling headers or content logging in production if logs could contain access tokens, cookies, personal data, or sensitive business payloads. Protect log files, restrict access permissions, and purge data according to retention policies.

A basic test:

- Send 10 sequential requests to the same origin using a single HttpClient.
- Send 10 requests again by creating a new client for each request in a separate test program.
- Compare the number of connection/handshake setups on the server or in packet capture.
- Repeat with HTTP/1.1 and HTTP/2; if supported by the environment, test HTTP/3.
- Read the full response body in both cases for a fair comparison.
- Repeat the test multiple times, accounting for DNS caching, application caches, server load, and pre-existing connections.

Results can vary by server, proxy, protocol, and JDK version. The goal is to confirm reuse behavior in your specific environment, not to infer a fixed connection count from a single measurement.

## 10. Common Issues and How to Handle Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Every request creates a new connection | Application creates a new HttpClient per request | Reuse the same instance within the appropriate configuration scope |
| Subsequent requests still do not use old connections | Server closes connections, idle timeout expires, body was not read/closed, or network errors occurred | Check server logs, body lifecycle, timeouts, and HttpClient logs |
| HTTP/1.1 connection count grows high | Many concurrent requests or multiple independent HttpClients | Reuse the client; enforce application-layer concurrency limits; review pool size if evidence supports it |
| Increasing connectionPoolSize does not change concurrent requests | This property only limits the HTTP/1.1 keep-alive cache | Manage concurrency with a queue or Semaphore; do not treat cache size as a request limit |
| HTTP/2 or HTTP/3 does not multiplex as expected | Server limits streams, protocol was not negotiated, or proxy/network constraints exist | Check response.version(), server settings, and protocol logs |
| Application shutdown hangs | Requests have not completed or streaming bodies were not closed/drained | Stop accepting new requests, drain or cancel bodies, wait for operations to finish, then close the client |
| Property has no effect | Wrong property name, wrong JDK, set after client initialization, or different implementation | Check the module summary of the exact JDK; configure at JVM startup |
| Shutdown/close APIs not found at compile time | Compiler uses a JDK older than Java 21 | Check toolchain; these lifecycle methods were added in Java 21 |
| Logging enabled but no output appears | Logging backend or logger level not configured | Check the Platform Logging API and configure the jdk.httpclient.HttpClient logger |

## 11. Verification Exercise

Create a Java 26 program that sends multiple requests to the same test server. Prefer an endpoint you control so you can inspect connection logs on the server side.

1. Create a single HttpClient outside the request-sending method and pass the same instance across calls.
2. Send 10 sequential requests to the same origin using BodyHandlers.ofString(). Record the status code, response.version(), and duration of each request.
3. Create a second test program that creates a new HttpClient for every request. Compare the number of connection opens and handshakes.
4. Re-run with HTTP/1.1 and HTTP/2. Identify the difference between keep-alive connections and multiplexed streams.
5. If the server and network support HTTP/3, test HTTP_3 and verify the actual response.version().
6. Try sendAsync() with a group of independent requests. Then apply a concurrency limit using a Semaphore or bounded queue.
7. Test an InputStream response body. Observe how closing the stream and reading data completely affect request completion and shutdown.
8. In a test environment, configure jdk.httpclient.keepalive.timeout and observe its effect on idle connections.
9. If needed, set jdk.httpclient.connectionPoolSize and verify that it affects the HTTP/1.1 keep-alive cache rather than limiting total concurrent requests.
10. Enable selective logging and correlate it with server logs or Wireshark. Do not log sensitive content.
11. Close the client at the end of the application lifecycle and verify that in-flight requests have completed.

**Completion criteria:** ability to explain why HttpClient should be reused; distinguish HTTP/1.1 pooling from HTTP/2 and HTTP/3 multiplexing; properly manage client and response body lifecycles; use sendAsync with application-layer load limiting; accurately understand the scope of connectionPoolSize and keepalive.timeout; and know how to observe connections without relying on internal JDK classes.

## 12. Official References

- [Java 26 HttpClient API](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html) — immutability, client reuse, connection pools, synchronous/asynchronous requests, and lifecycle management.
- [Java 26 java.net.http module summary](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/module-summary.html) — list of JDK implementation system properties, connectionPoolSize scope, and keepalive timeouts.
- [Java 26 HttpClient.Builder](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html) — client configuration, executor, timeouts, proxy, and HTTP version.
- [Java 26 HttpRequest.Builder](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html) — request timeouts and configuration.
- [Java 26 HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — handling response bodies via String, byte array, file, InputStream, and publisher.
- [Java 26 System Properties](https://docs.oracle.com/en/java/javase/26/docs/api/system-properties.html) — catalog of properties and their modules.
- [RFC 9113: HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) — multiplexing, streams, and HTTP/2 protocol limits.
- [RFC 9114: HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html) — HTTP/3 streams and connections over QUIC.

System properties prefixed with jdk.httpclient are JDK implementation configuration details, not a portable Java SE contract. When switching JDK versions or vendors, check the documentation for that exact release and re-test before applying to production.
