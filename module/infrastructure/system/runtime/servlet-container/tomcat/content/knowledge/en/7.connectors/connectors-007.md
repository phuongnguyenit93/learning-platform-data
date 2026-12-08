# keepAliveTimeout and Per-Connection Request Limits

An HTTP connection can be used for a single request and closed, or kept open so the client can send subsequent requests. The second mechanism is commonly called a **persistent connection** or HTTP keep-alive. It reduces TCP/TLS setup counts, lowers latency, and saves resources when clients call multiple endpoints on the same server.

Apache Tomcat lets you tune how long it waits between two requests on the same connection via the `keepAliveTimeout` attribute, and cap how many requests are served on a single connection via `maxKeepAliveRequests`. These two attributes affect how the Connector reuses HTTP connections and must be coordinated with timeouts, connection limits, thread pools, and reverse proxy configuration.

## 1. How do HTTP persistent connections work?

### 1.1. One connection can carry multiple requests

With HTTP/1.1, connections stay open after a response by default, unless either side requests closing or a condition prevents the connection from continuing to be used. Clients can send the next request over the same TCP connection instead of opening a new socket.

For example, a browser loading a page with multiple assets:

~~~text
TCP connection #1
  GET /index.html
  <- 200 OK

  GET /assets/app.css
  <- 200 OK

  GET /assets/app.js
  <- 200 OK

  GET /images/logo.svg
  <- 200 OK
~~~

If requests share the same scheme, host, and port and the connection remains valid, the browser can reuse the connection. Each request still has its own request line, headers, and body; each response still has its own status line, headers, and body.

Without persistent connections, each request might have to establish a new TCP connection. With HTTPS, that can also incur TLS handshakes. When a page loads many resources, repeated connection-setup overhead can become significant.

### 1.2. Keep-alive does not mean a request runs forever

Distinguish two intervals:

- **Request processing time:** from when Tomcat receives the request until the response completes.
- **Idle time between requests:** the interval after the previous response finishes while Tomcat waits for the next request on the same connection.

`keepAliveTimeout` governs the second interval. It is not a cap on total servlet runtime, not a timeout for database queries, and not a timeout for a response actively streaming data.

For example, a servlet generating a report takes 30 seconds to return a response. Setting `keepAliveTimeout=5000` does not mean Tomcat cuts off the request after 5 seconds. Only after the response completes does Tomcat begin waiting up to roughly 5 seconds for the next request on that connection.

### 1.3. HTTP/1.1 and the Connection header

In HTTP/1.1, persistent connections are the default behavior. Either client or server can request closing the connection using:

~~~http
Connection: close
~~~

When either side sends the close directive, the connection cannot continue being used for subsequent requests after that response.

The `Connection: keep-alive` header is typically associated with connection persistence in HTTP/1.0 and older systems. With HTTP/1.1, applications do not need to add this header to every request to get persistent connections.

Keep-alive is an HTTP-layer behavior on a TCP connection. It is not the same as OS-level TCP keepalive; the two mechanisms serve different purposes and have different configurations.

## 2. keepAliveTimeout in Tomcat

### 2.1. Meaning

The `keepAliveTimeout` attribute specifies how many milliseconds the Connector waits for the next HTTP request before closing an idle persistent connection.

Example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="5000" />
~~~

In the configuration above:

- `connectionTimeout="20000"`: initial request wait timeout per Connector config is 20 seconds.
- `keepAliveTimeout="5000"`: after a response completes, Tomcat waits up to 5 seconds for the next request on the same connection.
- If the client sends the next request within that window and the connection remains valid, Tomcat can continue processing on that connection.
- If the timeout expires with no new request, Tomcat closes the connection.

The attribute unit is milliseconds. A value of 5000 corresponds to 5 seconds.

### 2.2. Default value

If `keepAliveTimeout` is not configured, Tomcat uses the value of `connectionTimeout` as the default wait duration for keep-alive.

In HTTP Connector documentation, the default value of `connectionTimeout` is 60000 ms. The sample `server.xml` distributed with Tomcat may set a different value, such as 20000 ms. Therefore, verify the running configuration instead of inferring solely from API defaults.

Explicitly declare `keepAliveTimeout` when you need to control idle duration between requests independently from the timeout for receiving the first request.

### 2.3. What happens when the timeout expires?

Suppose Tomcat has finished sending the response for the first request:

1. The Connector transitions the connection into waiting for the next request.
2. The keep-alive timer begins.
3. If the next request arrives before the timer expires, the connection is reused.
4. If no new request arrives within the configured interval, Tomcat closes the connection.
5. A client wanting to send a later request must open a new connection.

Closing idle connections frees sockets, file descriptors, and some connection-tracking resources. It also avoids holding large numbers of inactive connections open for long periods.

A connection can close earlier than the timeout if the client sends `Connection: close`, a proxy closes the connection, the server stops, the network errors, or another limit is reached. Thus, `keepAliveTimeout` is the maximum wait set by the Connector, not a guarantee that the connection will remain open for the full duration.

### 2.4. Choosing too short or too long a timeout

| Setting | Benefit | Cost or risk |
|---|---|---|
| Too short | Frees idle connections quickly | Clients reopen TCP/TLS frequently, raising handshakes and latency |
| Balanced | Balances reuse against idle connections | Requires traffic measurement and proxy coordination |
| Too long | Increases connection reuse opportunities | Many idle sockets can consume connection capacity and file descriptors |

No single value fits every system. Websites with many small consecutive assets can benefit from holding connections long enough for browsers to finish fetching resources. APIs with sparse traffic or many clients may need shorter timeouts to limit idle sockets.

Measure connection reuse rate, concurrent connection counts, latency, CPU spent on TLS handshakes, and file descriptor headroom before deciding.

## 3. maxKeepAliveRequests: capping requests per connection

### 3.1. Meaning

The `maxKeepAliveRequests` attribute sets the maximum number of HTTP requests Tomcat serves on a single persistent connection before closing it.

Example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    keepAliveTimeout="5000"
    maxKeepAliveRequests="100" />
~~~

With a value of 100, a connection can be reused for up to 100 requests per Connector limits. Once the limit is reached, Tomcat closes the connection after the final response within that limit. The client can open a new connection to continue sending requests.

### 3.2. Defaults and special values

Commonly used values:

| Value | Meaning |
|---|---|
| 100 | Tomcat's default if unspecified |
| 1 | Disables HTTP keep-alive reuse; each connection serves one request |
| -1 | No request count limit imposed by this attribute |

A value of 1 is useful when testing or temporarily disabling keep-alive to isolate a connection issue. Do not use it as a production default without measuring the impact, because every request will require a new connection.

A value of -1 does not mean a connection lives forever. The connection can still be closed by `keepAliveTimeout`, the client, a proxy, resource limits, network errors, or shutdown.

### 3.3. Per-connection request limit differs from concurrent request limits

`maxKeepAliveRequests` limits sequential requests served over one HTTP/1.1 connection. It does not limit:

- Total requests Tomcat as a whole can handle.
- Number of connected clients.
- Number of requests running concurrently across the server.
- Concurrent streams in HTTP/2.
- How many requests a single user is allowed to send over a time window.

To limit concurrency or traffic rate, examine connection/thread attributes, rate limiting, reverse proxies, and application-layer policies.

### 3.4. Example with value 3

Suppose `maxKeepAliveRequests="3"` and a client sends consecutive requests:

~~~text
Connection A
  Request 1 -> Response 1
  Request 2 -> Response 2
  Request 3 -> Response 3
  Connection A closes after the 3rd response

Connection B
  Request 4 -> Response 4
  Request 5 -> Response 5
~~~

The client does not need to receive an error on the fourth request. It can open a new connection to send subsequent requests. If a client or connection pool does not handle server-initiated connection closure properly, errors can appear when reusing stale sockets; therefore, test client library and proxy behavior.

## 4. Distinguishing connection timeouts and limits

Connector attributes are often read together, yet each controls a different resource or stage.

| Attribute | Controls | Example impact |
|---|---|---|
| `connectionTimeout` | Wait time for request line after accepting connection | Client opens TCP but sends request too slowly |
| `keepAliveTimeout` | Wait time for next request after a response | Connection idle between two requests |
| `maxKeepAliveRequests` | Maximum requests on a persistent connection | Rotates connections after a set number of requests |
| `maxConnections` | Concurrent connections accepted and handled by Connector | Limits actively managed sockets |
| `acceptCount` | Incoming connection queue length when connection limit is reached | New connections wait to be accepted or are refused |
| `maxThreads` | Max threads in internal thread pool for request processing | Caps request-processing concurrency via worker threads |
| `connectionUploadTimeout` | Wait time for upload data in upload-timeout mode | Client sends request body slowly |
| `asyncTimeout` | Default timeout for Servlet asynchronous processing | Async request has not completed |

### 4.1. connectionTimeout is not the same as keepAliveTimeout

`connectionTimeout` primarily governs how long the Connector waits for the request line after accepting a TCP connection. It pertains to the stage where a client has just connected without sending a complete request yet.

`keepAliveTimeout` governs how long to wait for the next request after the previous response completed.

Examples:

- Client opens a socket without sending a request line: check `connectionTimeout`.
- Client sends a request, gets a response, then holds the connection idle: check `keepAliveTimeout`.
- Client sends a large or slow request body: inspect body-read timeout mechanisms and upload settings, not keep-alive timeout.

### 4.2. maxConnections is not the same as maxThreads

With non-blocking Connectors like NIO, Tomcat can manage more socket connections than worker threads. An idle keep-alive connection still consumes a connection slot and socket, without necessarily holding a request-processing thread while idle.

- `maxConnections` caps connections managed concurrently by the Connector.
- `maxThreads` caps worker threads processing requests in the internal thread pool.
- `acceptCount` controls the queue of new connections when the connection limit is reached.

If an external Executor is configured for the Connector, thread management may belong to that Executor and the Connector's `maxThreads` may no longer be the effective limit. Inspect the actual configuration.

### 4.3. Idle connections still consume resources

Keep-alive reduces connection-creation overhead, but it is not free. Each idle connection can still occupy:

- A server-side socket/file descriptor.
- Memory and connection-management state.
- One slot in the `maxConnections` budget.
- Corresponding resources on the client, proxy, or load balancer.

With NIO, an idle socket does not mean a thread is occupied continuously. However, thousands of idle connections can still raise memory consumption and press against socket limits. That is why `keepAliveTimeout`, `maxConnections`, and host capacity must be coordinated.

## 5. Configuring the HTTP Connector in Tomcat

### 5.1. Basic configuration example

The following example is for HTTP/1.1 with the NIO Connector:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="5000"
    maxKeepAliveRequests="100"
    maxConnections="8192"
    acceptCount="100"
    maxThreads="200" />
~~~

Meaning:

- The first request must arrive within the configured timeout.
- After a response, the connection stays idle up to 5 seconds waiting for the next request.
- Each connection serves up to 100 requests before being closed.
- The Connector manages up to the configured connection limit.
- When the limit is reached, new connections follow queuing behavior and OS limits.
- The internal thread pool is capped at 200 worker threads if the Connector does not use an external Executor.

The numbers above are illustrative configurations. Default `maxConnections` depends on the Connector implementation; values in the example are not universal recommendations for every server.

### 5.2. Separating initial request timeout from keep-alive timeout

Another configuration can use a longer initial request timeout than the idle interval between two requests:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="30000"
    keepAliveTimeout="3000"
    maxKeepAliveRequests="200" />
~~~

In this example, Tomcat waits up to 30 seconds for the request line after accepting a connection, but only waits 3 seconds for the next request on a persistent connection after a response completes.

This separation is useful when the server wants to allow enough time for clients to initiate requests without holding completed, idle connections open too long.

### 5.3. Setting maxKeepAliveRequests to manage connection lifecycle

Example setting a 50-request cap:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    keepAliveTimeout="5000"
    maxKeepAliveRequests="50" />
~~~

A lower limit rotates connections more frequently. That can shorten individual socket lifetimes while increasing TCP/TLS setups. A higher limit lets clients reuse connections longer without reducing idle connection counts if the timeout remains long.

Do not use `maxKeepAliveRequests` as a rate-limiting measure. A client can still send many requests by opening new connections.

## 6. TCP keepalive and HTTP keep-alive are different mechanisms

Their names sound similar, yet the two mechanisms operate at different layers:

| Mechanism | Layer | Purpose |
|---|---|---|
| HTTP persistent connection | HTTP | Reuse a single TCP connection for multiple HTTP requests |
| TCP keepalive | TCP / OS | Send probes to detect an unresponsive peer or broken path |
| Tomcat `keepAliveTimeout` | HTTP Connector | Close connection when waiting too long for the next request |
| Tomcat socket `soKeepAlive` | TCP socket | Enable OS-level TCP keepalive |

TCP keepalive does not replace HTTP keep-alive timeouts. A socket may remain alive at the TCP layer while Tomcat closes it due to an HTTP idle timeout. Conversely, an HTTP connection kept open for reuse can still be dropped by the network or peer.

If TCP keepalive is enabled, probe intervals and retry counts usually depend on the OS. Do not expect TCP keepalive to detect a dead peer within seconds if the OS uses much longer probe intervals.

## 7. Reverse proxies and load balancers

In production, Tomcat typically receives connections from Nginx, Apache HTTP Server, an ingress controller, or a load balancer. That creates at least two connection hops:

~~~text
Browser / API client
       |
       | HTTP or HTTPS
       v
Reverse proxy / Load balancer
       |
       | Upstream HTTP/1.1 or HTTP/2 connection
       v
Tomcat Connector
~~~

Timeouts on the two legs can be independent:

- Clients hold connections to the proxy per client-side timeouts.
- The proxy manages its connection pool to Tomcat per upstream timeouts.
- Tomcat holds connections from the proxy per `keepAliveTimeout` and Connector limits.

### 7.1. Avoiding reuse of closed upstream connections

Suppose a proxy keeps an upstream socket in its pool longer than Tomcat allows. Tomcat may have closed the idle socket while the proxy still treats it as reusable. When the next request goes out over that stale socket, the proxy may hit a reset or upstream error and return 502.

To reduce this scenario:

1. Identify the proxy's upstream idle timeout.
2. Identify Tomcat's `keepAliveTimeout`.
3. Configure the proxy to proactively evict idle pooled connections before Tomcat closes them, leaving an adequate safety margin.
4. Verify that the proxy detects closed connections and retries safely per policy.
5. Also check timeouts at load balancers or ingresses if another intermediate hop exists.

Do not look only at browser-side timeouts. The timeouts that must align are those on the connection between the proxy and Tomcat.

### 7.2. Which hop does maxKeepAliveRequests affect?

`maxKeepAliveRequests` on Tomcat applies to connections Tomcat receives from its immediate peer, which is usually the reverse proxy or load balancer in proxied architectures.

Keep-alive limits for browser-to-proxy and proxy-to-Tomcat are configured separately. A browser may hold a connection to the proxy for a long time while the proxy cycles multiple upstream connections to Tomcat.

When debugging, verify which leg the observed socket belongs to. Closing a connection at Tomcat does not necessarily drop the browser's connection to the proxy.

## 8. HTTP/2 and per-connection request limits

HTTP/2 also uses persistent connections, typically over a single TCP/TLS connection, but its processing model differs from HTTP/1.1:

- One HTTP/2 connection can carry many concurrent streams.
- Each stream represents one request/response exchange.
- Multiple streams are multiplexed on the same connection.
- HTTP/2 does not use the hop-by-hop `Connection: keep-alive` header like HTTP/1.1.

Therefore, `maxKeepAliveRequests` does not cap concurrent HTTP/2 streams. When deploying HTTP/2, read the HTTP/2 configuration for your exact Tomcat version, especially stream and resource limits such as `maxConcurrentStreams`.

Also distinguish active request/stream count from connection idle duration. Concurrent stream limits protect parallel execution capacity; idle timeouts control how long an inactive connection persists. Test on the actual protocol negotiated by clients and proxies.

## 9. Choosing values based on load characteristics

Do not copy a Connector parameter set from another environment without examining client behavior.

### 9.1. Websites with many small assets

Websites fetching HTML, CSS, JavaScript, fonts, and images sequentially often benefit from connection reuse.

You can start with:

- `keepAliveTimeout` long enough for browsers to send subsequent requests during the same page load.
- `maxKeepAliveRequests` at default or higher if measurements show a need.
- Monitoring idle connections and TLS handshake rates.
- Reviewing caching, HTTP/2, and proxy config before raising limits.

### 9.2. APIs with sparse traffic

API clients may send one request and wait tens of seconds or minutes before calling again.

If the timeout is too long, many idle sockets can consume connection capacity. Consider a shorter keep-alive timeout while checking client connection pooling to avoid creating excessive new connections.

### 9.3. High-traffic APIs with steady connection pools

A well-managed client pool reuses connections steadily. In that case, too short a timeout can force the pool to constantly open and close sockets, raising TCP/TLS handshakes and CPU load.

Measure:

- Open connections and idle connections.
- Connection reuse rate.
- TCP/TLS setup duration.
- Connection closures due to idle timeout.
- Resets, broken pipes, or proxy 502 errors.

### 9.4. Services with many untrusted clients

For public endpoints, protect both initial request wait and request processing stages. `keepAliveTimeout` only addresses idle connections between requests; it does not replace header/body send-rate limits, request size limits, connection limits, or rate limiting.

You can combine:

- Appropriate request-receive and data-read timeouts.
- Concurrent connection limits.
- Request/header/body size limits.
- Rate limiting at the reverse proxy or gateway.
- Thread and queue limits matched to server capacity.

## 10. Verifying keep-alive configuration

### 10.1. Testing HTTP/1.1 reuse with curl

Pass multiple URLs in a single `curl` invocation to observe connection reuse:

~~~bash
curl --http1.1 -v \
  http://localhost:8080/health \
  http://localhost:8080/health \
  http://localhost:8080/health
~~~

In verbose output, inspect messages showing new connections created versus reused. Ensure URLs share the same scheme, host, and port, the server does not return `Connection: close`, and no proxy or client option alters behavior.

### 10.2. Testing maxKeepAliveRequests

In a test environment, temporarily set:

~~~xml
maxKeepAliveRequests="2"
~~~

Then send at least three sequential HTTP/1.1 requests from the same client process. Observe via `curl` verbose output or packet capture whether the third request has to open a new connection after the first two used the original connection.

Results also depend on whether the client reuses connections. Do not conclude a Tomcat attribute failed from a single `curl` run if the client closed the connection itself.

### 10.3. Testing keepAliveTimeout

To verify idle timeout, use a test client capable of:

1. Opening a TCP connection.
2. Sending an HTTP/1.1 request and reading the full response.
3. Keeping the socket open without sending a new request.
4. Waiting longer than `keepAliveTimeout`.
5. Observing socket closure, then attempting to send a subsequent request on that socket.

You can use an HTTP test client, a small socket script, or a load-testing tool that supports persistent connections. When verifying with packet capture, observe FIN/RST packets and the exact timestamp the server closes the socket.

### 10.4. Observing connections on the server

On Linux, view sockets to the Tomcat port with:

~~~bash
ss -tanp | grep ':8080'
~~~

`ESTAB` states indicate established sockets. Combine this tool with access logs, connector logs, and system metrics to distinguish active connections from idle connections.

Access logs record requests; a single access log line alone does not prove whether a request used a new socket or a reused socket. When verifying reuse, combine client-side tooling or packet capture.

### 10.5. Monitoring in production

Monitor at least:

| Metric | Meaning |
|---|---|
| Open connections | Pressure on `maxConnections` and file descriptors |
| Idle connections | Connections held waiting for the next request |
| Request count and request rate | Application load level |
| New connections created | TCP/TLS setup cost |
| Response time | Impact on user experience and connection hold duration |
| 502 / reset / broken pipe errors | Sign of misaligned proxy and Tomcat timeouts |
| CPU and memory | Cost of TLS, threads, and connection management |

Do not optimize keep-alive solely around requests/second. Also examine inter-request time distributions, response times, client connection pools, and host resource limits.

## 11. Common errors and troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| Many TCP/TLS handshakes | Keep-alive disabled or timeout too short | Check response `Connection` header, `keepAliveTimeout`, and proxy |
| Rising idle socket count | `keepAliveTimeout` too long or large client population | Measure idle connections, `maxConnections`, and file descriptors |
| Proxy returns 502 when reusing upstream | Proxy holds sockets longer than Tomcat or socket closed between uses | Align idle timeouts and check retries |
| Clients see connection reset | Peer or proxy closed connection while client reused it | Check pool validation, timeouts, and packet captures |
| Subsequent requests open new sockets frequently | `maxKeepAliveRequests` reached, timeout expired, or client closed proactively | Check config and verbose output |
| Tomcat hits `maxConnections` | Too many active or idle sockets | Check `keepAliveTimeout`, connection pools, and load limits |
| Requests slow down under high load | Thread pool or downstream bottleneck | Check `maxThreads`, Executor, database, and queues |
| Slow upload clients disconnected | Request body read timeout or proxy timeout | Check `connectionUploadTimeout` and proxy timeouts |

### 11.1. Setting maxKeepAliveRequests to 1

A value of 1 disables HTTP keep-alive reuse. If the system is only stable with this setting, that is a signal to investigate:

- Misconfigured client or proxy connection pool management.
- An intermediate component mishandling the `Connection` header.
- An HTTP or TLS implementation bug on one of the hops.
- Stale connections being reused after the peer already closed them.

Use `1` to isolate the problem in a test environment, then fix the root cause and restore an appropriate setting. Leaving keep-alive disabled long-term can increase handshakes, socket churn, and latency.

### 11.2. Long keepAliveTimeout yet connections still close

The timeout is the upper bound Tomcat waits for the next request. A connection can still close early because:

- The client sends `Connection: close`.
- A proxy or load balancer has a shorter idle timeout.
- The client closes the socket or switches networks.
- The Connector shuts down or reloads.
- The OS/network detects an error.
- The connection reaches its request limit.

Inspect both ends of the connection and intermediate components before blaming Tomcat.

## 12. Production configuration checklist

Before modifying keep-alive, confirm:

1. Whether the Connector uses HTTP/1.1 or HTTP/2.
2. The effective `connectionTimeout` value.
3. The `keepAliveTimeout` value and millisecond unit.
4. The `maxKeepAliveRequests` value and behavior upon reaching the cap.
5. `maxConnections`, `acceptCount`, and `maxThreads` match server capacity.
6. If using an external Executor, verified which thread limits actually take effect.
7. Reverse proxy/load balancer upstream timeouts are aligned with Tomcat.
8. Client connection pools detect closed connections and manage reuse cleanly.
9. Tested with HTTP/1.1 and HTTP/2 per the real protocol in use.
10. Monitored idle connections, handshakes, resets, 502s, and file descriptors.
11. Tested uploads, async requests, long polling, or WebSockets with dedicated timeouts.
12. Prepared a configuration rollback plan if latency or connection errors rise.

## 13. Conclusion

`keepAliveTimeout` determines how long Tomcat waits for the next request after the previous response finishes. `maxKeepAliveRequests` limits how many requests are served on a single persistent connection before closing it. One attribute governs idle time, while the other governs reuse count.

Both attributes must be balanced against `connectionTimeout`, `maxConnections`, `acceptCount`, `maxThreads`, and reverse proxy timeouts. Keep-alive connections save TCP/TLS handshakes, yet idle connections still consume sockets and connection capacity. Appropriate settings depend on actual traffic patterns, the HTTP protocol in use, and production telemetry.

## References

- [Apache Tomcat 11 – HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): `connectionTimeout`, `keepAliveTimeout`, `maxKeepAliveRequests`, `maxConnections`, `acceptCount`, and thread pool attributes.
- [Apache Tomcat 11 – HTTP/2 Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http2.html): HTTP/2 configuration and stream limits.
- [Apache Tomcat 11 – Connector Overview](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): overview of HTTP Connector settings.
- [RFC 9112 – HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP/1.1 connection semantics and persistent connections.
- [RFC 9113 – HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HTTP/2 stream model and multiplexing.
