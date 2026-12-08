# HTTP Keep-Alive and Connection Reuse

## 1. What is HTTP keep-alive?

HTTP keep-alive, also called a *persistent connection*, allows a client to send multiple request–response pairs over the same TCP connection. After the server answers a request, the connection remains open for a period of time so the client can send the next request without establishing a new connection.

In HTTP/1.1, connections are persistent by default. Either the client or the server can end the connection using the `Connection: close` header. In HTTP/1.0, the default behavior was typically to close the connection after each response; `Connection: keep-alive` was used as an extension to request keeping the connection open.

For example, a browser loading a page may request HTML and then sequentially request CSS, JavaScript, and images from the same origin. When an HTTP/1.1 connection is reused, these requests can travel over the same TCP connection instead of repeating the TCP handshake and, for HTTPS, the TLS handshake for every resource.

```text
Client                         Tomcat
  |                               |
  |------ GET /index.html ------->|
  |<----- 200 OK + HTML ----------|
  |                               |  Connection stays open
  |------ GET /app.css ---------->|
  |<----- 200 OK + CSS -----------|
  |                               |  Same TCP connection
  |------ GET /app.js ----------->|
  |<----- 200 OK + JavaScript ----|
  |                               |
  |------ GET /next ------------->|
  |       Connection: close       |
  |<----- 200 OK -----------------|
  |             TCP closes        |
```

Keep-alive is an HTTP-layer policy on continuing to use a connection. It differs from TCP keepalive (`SO_KEEPALIVE`), which is a TCP/operating-system mechanism that sends probes to detect whether a peer or network path has stopped responding. Enabling TCP keepalive does not automatically cause HTTP requests to reuse connections; conversely, HTTP persistent connections still work even when TCP keepalive is not enabled.

## 2. What happens inside a persistent connection?

In HTTP/1.1, client and server exchange multiple messages back-to-back over the same connection. Both sides must determine the exact end of each message so they know which request or response the next bytes belong to. Common body framing methods include:

- `Content-Length`: specifies the exact byte count of the message body. The value is the number of bytes, not the number of characters.
- `Transfer-Encoding: chunked`: the body is transmitted in chunks; a chunk of length `0` marks the end of the body.
- Some responses are delimited by closing the connection. When closing the connection signals the end of the body, that connection cannot be reused for a subsequent response.

Thus, keeping the socket open is not enough on its own. Message framing must be unambiguous and consistent. Tomcat usually manages response headers and framing automatically based on how the application writes data. Servlet applications should use the `HttpServletResponse` API rather than setting `Transfer-Encoding` manually or manipulating sockets directly to force keep-alive.

Common headers:

| Header | Meaning |
|---|---|
| `Connection: close` | Requests closing the connection after the current message. |
| `Connection: keep-alive` | Common way to request keeping a connection open in HTTP/1.0; unnecessary in HTTP/1.1. |
| `Keep-Alive: timeout=..., max=...` | Hint about idle time or request count; not a guarantee that the connection will stay open up to those limits. |

In HTTP/1.1, clients do not need to send `Connection: keep-alive` on every request. Persistent connections are the default unless a close directive or protocol condition requires closing. `Connection` and `Keep-Alive` are hop-by-hop headers; proxies must handle them per connection hop rather than forwarding them blindly like end-to-end headers.

## 3. Benefits and limits of connection reuse

Connection reuse reduces connection setup overhead. Clients avoid repeated TCP handshakes; with HTTPS, clients can also avoid repeated TLS handshakes and certificate verifications. This lowers latency, TLS CPU usage, short-lived connection churn, and control packet volume. The clearest gains typically appear when a client calls multiple endpoints on the same origin within a short window.

Keep-alive also carries costs. Every idle connection still consumes a socket, a file descriptor, memory, and a slot against the server's connection limit. If timeouts are too long or clients open too many connections, Tomcat and the OS may end up holding many resources that generate no useful requests. If timeouts are too short, connections close before the next request arrives, forcing clients to reconnect frequently.

Reuse only happens when necessary conditions are met:

1. Neither client nor server requests closing the connection (`Connection: close`).
2. Requests and responses have clear message boundaries; the response does not rely on closing the socket to delimit the body.
3. The client has read the entire response body or handled the remaining body according to the HTTP library's mechanism. If a client abandons reading the body, the library may have to close the connection instead of returning it to the pool.
4. The connection has not been closed by Tomcat, the client, a proxy, a load balancer, or a network device due to timeouts or other limits.
5. The connection remains valid for the client's route, origin, TLS state, and pool policy.

Never assume a connection will live forever. The server can close idle connections to reclaim resources; clients must handle closed connections and establish new ones when needed.

## 4. How does Tomcat manage keep-alive?

For HTTP/1.1, Tomcat manages keep-alive at the Connector layer, typically through an HTTP/1.1 Connector such as `Http11NioProtocol`. The Connector accepts the socket, parses the request, dispatches processing work to the request processor/Executor, and decides whether to continue waiting for the next request on that connection.

With NIO, idle connections are monitored by the endpoint's asynchronous I/O mechanism. A persistent connection waiting for the next request does not mean a servlet thread must remain busy for the entire wait period. Only when data arrives and a request needs processing does Tomcat allocate a processing thread. This is why connection limits must be distinguished from concurrent request-processing limits.

Connector attributes directly tied to keep-alive:

| Attribute | Effect | Operational interpretation |
|---|---|---|
| `keepAliveTimeout` | Time Tomcat waits for the next request on a connection after the previous response finishes. | Too low reduces reuse opportunities; too high holds many idle sockets. |
| `maxKeepAliveRequests` | Maximum number of requests processed on a single persistent connection. | Limits requests per connection; setting `1` disables HTTP/1.1 reuse. |
| `connectionTimeout` | Time to wait for initial request data after accepting a connection; exact scope depends on Connector configuration. | Do not confuse with servlet processing time or keep-alive idle timeout after a response. |
| `maxConnections` | Maximum concurrent connections managed by the endpoint. | Connection limit, including some idle connections. |
| `acceptCount` | Queue length for incoming connections when active connections have reached the limit. | Not the number of requests Tomcat can process concurrently. |
| `maxThreads` | Maximum request-processing threads on the Connector when not using a separate Executor. | Applies to active work; not a limit on persistent sockets. |

Illustrative configuration example in `conf/server.xml`:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    maxConnections="8192"
    acceptCount="100"
    maxThreads="200" />
```

These are example values to illustrate configuration syntax, not recommendations to copy verbatim for every system. Consult the documentation for your specific Tomcat version and actual workload. If the Connector references a shared Executor, thread limits are configured on the Executor; `maxThreads` on the Connector may no longer determine thread counts. Default values and attribute support may also vary by version or Connector type.

### Distinguishing important limits

Suppose Tomcat allows 8,000 connections but has only 200 request threads. That does not mean 8,000 requests run concurrently. Many connections may simply be waiting for the next request while the number of threads actually running servlets is bounded. Conversely, if connections reach `maxConnections`, new clients may wait in the `acceptCount` queue or encounter connection errors, even if some request threads are idle.

When tuning configurations, examine open connections, active requests, processing times, queue sizes, OS file descriptor limits, and upstream proxy capacity together.

## 5. Client pools and reverse proxies

Tomcat controls how long connections are kept on the server side, but actual reuse also depends on the client. An HTTP client should use a connection pool or an HTTP client with a lifecycle long enough to reuse its pool. If a Java application creates a new `HttpClient` per request, it forfeits most application-level pooling benefits.

Example with Java's `HttpClient`, creating a shared client instead of re-instantiating it on every call:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class TomcatApiClient {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();

    private TomcatApiClient() {}

    public static HttpResponse<String> get(String url)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .GET()
                .build();

        return CLIENT.send(request,
                HttpResponse.BodyHandlers.ofString());
    }
}
```

HTTP libraries manage the pool, select suitable connections, and can negotiate HTTP/2 automatically. The application must read or consume the response body via the library's API so the connection can return to the pool. With other libraries such as Apache HttpClient or OkHttp, configure pool limits, connection lifetimes, and idle-connection eviction according to that library's documentation.

In systems with Nginx, Apache HTTP Server, an ingress controller, or a load balancer, there may be multiple independent connection hops: client–proxy and proxy–Tomcat. Each hop has its own timeouts and pools. If the proxy keeps backend connections longer than Tomcat allows, the proxy may try to reuse a socket Tomcat has already closed; a common symptom is intermittent connection resets or failures on the first request after an idle period.

Compare idle timeouts across hops and configure the proxy to retire connections before the server closes them, or keep server idle timeouts longer than the proxy pool's idle timeout with a safety margin. Also configure appropriate retries for requests that can be safely retried; never blindly retry write requests or non-idempotent operations, as that can cause duplicate side effects.

## 6. How does HTTP/1.1 differ from HTTP/2?

With HTTP/1.1, a persistent connection typically processes requests in order. HTTP/1.1 has pipelining, though it is rarely used widely; requests/responses on the same connection still suffer from head-of-line blocking at the HTTP/1.1 layer.

HTTP/2 still reuses a single TCP/TLS connection, but splits exchanges into multiple streams. Multiple requests and responses can be interleaved over the same connection, reducing the need to open many parallel connections to the same origin. HTTP/2 has its own flow control and stream management; keep-alive here is no longer governed by `Connection: keep-alive`.

Hop-by-hop headers such as `Connection` and `Keep-Alive` are prohibited in HTTP/2. When liveness checks are needed on an HTTP/2 connection, the protocol provides `PING` frames; this mechanism differs from HTTP/1.1 persistent connections and from OS-level TCP keepalive.

Tomcat can support HTTP/2 by configuring `Http2Protocol` on an appropriate Connector. Exact configuration depends on Tomcat version, TLS, ALPN, and front-end proxies. Verify the actual protocol negotiated between client and server; do not assume HTTP/2 is in use merely because the site uses HTTPS.

## 7. Keep-alive is not an HTTP session

HTTP keep-alive manages the lifecycle of a network connection. `HttpSession` manages user session state at the application layer. These two concepts are independent:

- An `HttpSession` can persist across many different TCP connections, provided the client sends a valid session identifier, typically the `JSESSIONID` cookie.
- One persistent TCP connection can carry many requests; each request must still identify the user and session via cookies or the appropriate authentication mechanism.
- Closing a connection does not delete `HttpSession`. A session expires according to its session timeout policy or when explicitly invalidated by the application.

Therefore, closing keep-alive should not be used to log users out, nor should you assume a user is always tied to a single TCP connection.

## 8. Choosing and tuning timeouts

When choosing `keepAliveTimeout`, start from actual traffic patterns: intervals between consecutive requests from the same client, idle connection counts, TLS handshake overhead, and resource limits. Short timeouts suit systems with large connection volumes and few follow-up requests; longer timeouts help when clients frequently send bursts of nearby requests. There is no single optimal value for all applications.

A practical tuning workflow:

1. Measure the connection reuse rate and the frequency of new TCP/TLS handshakes before changing settings.
2. Check timeouts across the client, proxy, load balancer, and Tomcat; identify which hop closes the connection first.
3. Change one parameter at a time in a test environment or small rollout.
4. Monitor p50/p95/p99 latency, throughput, CPU, open connections, active requests, file descriptors, and reset/timeout errors.
5. Run load tests covering both multi-request-per-connection and fresh-connection cases, using identical payloads and load levels for a fair comparison.

`maxKeepAliveRequests` caps the number of requests per connection. This limit can be useful for rotating connections periodically and bounding socket lifetimes, though setting it too low increases handshake and connection creation overhead. Setting it to `1` disables HTTP/1.1 reuse; use that only for diagnostics or when there is a clear operational reason.

## 9. Monitoring and troubleshooting

When keep-alive does not behave as expected, check the client, Tomcat, and proxy:

| Symptom | Common causes | What to check |
|---|---|---|
| TCP/TLS handshakes occur too frequently | Client not pooling; server or proxy sends `Connection: close`; `maxKeepAliveRequests` too low; timeout too short. | Check client logs, response headers, pool config, and new connection counts. |
| First request after an idle period fails with reset | Client or proxy holds sockets longer than server; network device dropped idle connection. | Compare timeouts per hop, Connector logs, and pool stale-connection eviction. |
| High open connections but low CPU | Many persistent connections sitting idle or overly large client pools. | Track connection counts, file descriptors, timeouts, and connections per client. |
| New clients rejected or waiting long | `maxConnections` reached, accept queue full, or OS resource limit hit. | Check Connector, `acceptCount`, file descriptor limits, backlog, and system logs. |
| Thread pool busy despite modest connection count | Long-running requests, synchronous I/O, or application tasks holding threads. | Inspect `currentThreadsBusy`, thread dumps, processing times, and downstream calls. |

Tomcat exposes JMX MBeans for Connector/ThreadPool and request statistics. Exact MBean names and observable attributes depend on Connector type, Executor, and version. Monitor at least connection count, busy thread count, thread/connection limits, request processing time, errors, and byte throughput. Combine these with access logs, proxy logs, and OS metrics to determine which hop actually closed the connection.

You can use a single `curl` invocation to observe HTTP/1.1 behavior and connection reuse details:

```bash
curl -v --http1.1 https://example.com/one https://example.com/two
```

Replace `example.com` with your system's test endpoint. In the verbose output, observe whether the client creates a new connection or reuses the existing one. You can compare this with a request that explicitly closes the connection:

```bash
curl -v --http1.1 -H "Connection: close" https://example.com/one
```

Do not treat a single `curl` run as sole proof of production performance. Combine header inspection, logs, metrics, and representative load tests.

## 10. Notes when deploying Servlet applications

Servlet applications do not need to enable keep-alive per response. Tomcat's Connector manages HTTP connections. The application should focus on producing valid responses, writing bodies through the proper API, avoiding closing sockets directly, and not adding `Connection: keep-alive` arbitrarily.

Some long-lived response types such as Server-Sent Events or streaming keep a connection busy for extended periods. With HTTP/1.1, an open response that has not ended prevents that connection from simultaneously serving another regular response. With HTTP/2, streams can coexist on one connection, though stream limits and resources still apply. WebSocket is a protocol upgraded from an HTTP handshake; after the upgrade, connection lifecycle is governed by the WebSocket protocol rather than standard HTTP request–response exchanges.

In production deployments, examine the entire path through TLS terminators and reverse proxies. An application might speak HTTP/2 to clients while the proxy speaks HTTP/1.1 to Tomcat; each hop then has its own keep-alive characteristics. The right configuration is one that fits the entire path, actual load, and system resource limits.

## 11. Operational checklist

- Identify which protocol is used on each hop: HTTP/1.1 or HTTP/2.
- Confirm clients reuse an HTTP client/connection pool with an appropriate lifecycle.
- Verify response framing and `Connection: close` directives.
- Set `keepAliveTimeout` and `maxKeepAliveRequests` based on measured traffic.
- Distinguish `maxConnections`, `acceptCount`, and `maxThreads` when handling load limits.
- Align idle timeouts across Tomcat, proxies, load balancers, and client pools.
- Monitor connection counts, busy threads, latency, reset errors, and file descriptors.
- Test behavior when a peer closes the socket and ensure clients can reconnect safely.

Keep-alive reduces network overhead when multiple requests can share a connection. Real-world effectiveness depends on accurate HTTP framing, client pooling, per-hop timeouts, and how Tomcat allocates resources across connections and active requests.
