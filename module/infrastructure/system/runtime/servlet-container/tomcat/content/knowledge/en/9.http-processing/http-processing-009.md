# Writing the Response, Finishing the Request, and Connection Reuse

After a Servlet finishes business processing, Tomcat still has HTTP-layer work to complete: finalizing status and headers, encoding the body, writing bytes to the socket, concluding the response, and deciding whether the TCP connection can stay open for the next request or must be closed. This bridges the Servlet lifecycle with how HTTP/1.1 and HTTP/2 transmit data over the network.

A response built correctly at the application layer is not necessarily transmitted immediately. Tomcat may buffer body bytes, add headers, apply compression or transfer coding, and only then write to the socket. Once a response has **committed**, status and headers can no longer change. When the request finishes, Tomcat can reuse the TCP connection if the protocol, response framing, request body consumption state, and keep-alive policies permit.

Understanding these steps prevents truncated responses, incorrect `Content-Length` values, headers failing to update, clients opening excessive TCP connections, or backends holding connections longer than necessary.

## 1. Path from Servlet to Network Response

At a high level, the response traverses these layers:

~~~mermaid
flowchart TD
    A[Servlet / Filter] --> B[HttpServletResponse]
    B --> C[Tomcat response buffer]
    C --> D[Coyote Response]
    D --> E[HTTP output filters]
    E --> F[Socket / Endpoint]
    F --> G[Client]
~~~

Servlets interact with `HttpServletResponse`. Tomcat manages buffering and response state; Coyote represents the response at the protocol layer; output filters handle compression or framing; the Endpoint writes bytes to the socket.

Internal class names and implementations vary by version, Connector, and protocol. The core boundary is that applications code against the Servlet API, while the container turns the response into valid HTTP wire output.

## 2. Building the Response: Status, Headers, and Body

An HTTP response consists of a status line (or equivalent status metadata), header fields, and a body if permitted by the status and method.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=UTF-8
Content-Length: 27

{"result":"created","id":7}
~~~

Applications normally configure status and headers first, then write the body:

~~~java
response.setStatus(HttpServletResponse.SC_CREATED);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.setHeader("Cache-Control", "no-store");
response.getWriter().write("{\"result\":\"created\",\"id\":7}");
~~~

In production code, use a JSON serializer rather than manual string concatenation. This snippet illustrates response configuration order.

Common APIs:

| API | Effect |
|---|---|
| `setStatus(code)` | Sets the HTTP status code |
| `setHeader(name, value)` | Sets or replaces a header value |
| `addHeader(name, value)` | Appends another value for the header |
| `setContentType(type)` | Sets the response media type |
| `setCharacterEncoding(name)` | Selects the charset for character output |
| `setContentLength(length)` | Declares body size in bytes as an `int` |
| `setContentLengthLong(length)` | Declares body size in bytes as a `long` |
| `getOutputStream()` | Writes binary body data |
| `getWriter()` | Writes character body data |

For binary content such as PDFs, images, or archives, use `ServletOutputStream`. For text content, use `Writer` and configure the charset before obtaining the `Writer`. A single response cannot use both `getWriter()` and `getOutputStream()`; pick the one suited to the payload.

### 2.1. Content-Type and Charset

`Content-Type` describes the media format being sent, such as `application/json`, `text/html`, or `application/pdf`. For textual content, `charset` specifies how characters map to bytes.

If you obtain `getWriter()` first and set character encoding afterward, the charset change may have no effect because the `Writer` has already been created. Always call `setCharacterEncoding` or `setContentType` with a charset before calling `getWriter()` and before response commitment.

Not every media type expects a charset parameter. JSON, for instance, is normally exchanged in UTF-8; follow the media type specification and API contract rather than appending charset parameters arbitrarily.

### 2.2. Content-Length Is Byte Count

`Content-Length` specifies the byte length of the message body, not the Java character count. In UTF-8, a single character may encode to multiple bytes. Computing `Content-Length` via `String.length()` can yield the wrong value.

Example starting from a byte array:

~~~java
import java.nio.charset.StandardCharsets;

byte[] body = "{\"message\":\"Xin chào\"}".getBytes(StandardCharsets.UTF_8);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.setContentLengthLong(body.length);
response.getOutputStream().write(body);
~~~

When using `Writer`, letting the container handle length and framing is usually safer than computing bytes manually. If setting `Content-Length` yourself, ensure the exact number of bytes sent matches the declared value. Sending fewer bytes can stall clients or cause truncation errors; sending more bytes corrupts framing and breaks subsequent requests on the same connection.

## 3. Response Buffering and Commit Timing

Tomcat usually buffers the response body before writing to the socket. Buffering lets the application adjust status or headers while output has not yet been transmitted, and helps the container determine framing.

Key APIs:

- `setBufferSize(size)`: requests a response buffer size; must be called before writing body output.
- `getBufferSize()`: returns the current buffer size.
- `isCommitted()`: checks whether the response has committed.
- `flushBuffer()`: flushes the buffer and commits the response.
- `resetBuffer()`: clears buffered body bytes while uncommitted.
- `reset()`: clears the buffer and resets status/headers while uncommitted.

A response can commit when:

1. The application calls `flushBuffer()`.
2. The writer or output stream is flushed.
3. The buffer fills up and the container must transmit bytes to accept further writes.
4. The container finishes the response and transmits remaining buffered bytes.
5. APIs such as `sendError()` or `sendRedirect()` finalize the response per Servlet contract.

Once committed, the application cannot alter already-sent status or headers. To recover from an error before commit, reset the buffer and write a fresh error response. After commit, you can normally only close/finish the stream and log the failure.

### 3.1. Buffer Example Before Commit

~~~java
import java.io.PrintWriter;

response.setBufferSize(16 * 1024);
response.setStatus(HttpServletResponse.SC_OK);
response.setContentType("text/plain");
response.setCharacterEncoding("UTF-8");

PrintWriter writer = response.getWriter();
writer.write("Generating report...");

if (!response.isCommitted()) {
    response.setHeader("X-Report-State", "ready");
}

writer.write("\nComplete.");
~~~

Set buffer size before obtaining the `Writer` or writing body output. A 16 KiB size is merely an example; larger buffers do not automatically improve latency and increase memory footprint under high concurrency.

### 3.2. resetBuffer and reset

`resetBuffer()` clears uncommitted body data while retaining status and headers. `reset()` clears the body buffer and resets status and headers back to their initial state per Servlet API.

Both are valid only while the response is uncommitted; calling them after commit can throw `IllegalStateException`. Never treat `reset()` as a way to undo data already sent to a client.

## 4. Concluding the Response in a Servlet

### 4.1. Returning from the service Method

For synchronous requests, once `doGet`/`doPost` or `service` returns (and the request has not entered async mode), the container finalizes the response. It flushes remaining buffered content, applies framing, and completes the response.

Returning from the method does not guarantee the client has received every byte yet. Bytes may still be flushing over the socket or sitting in OS and network buffers. Applications must never close Tomcat's underlying connection socket directly.

### 4.2. flushBuffer Does Not Close the Connection

`flushBuffer()` commits and flushes the Servlet response buffer. It does not mean the TCP connection has closed or that the client has received the complete payload. After flushing, the application can write more body data while the response remains valid, though status and headers can no longer change.

Avoid flushing after every byte or line unless streaming requires it. Overly frequent flushes create small writes, add syscall overhead, and reduce buffering efficiency.

### 4.3. sendError and sendRedirect

`sendError(status)` instructs the container to generate an error response. The container clears the current buffer and invokes mapped error pages if configured. After `sendError`, the application should not write normal body output.

`sendRedirect(location)` builds a redirect response and sets the `Location` header, transitioning the response to completion per Servlet API. Supply a valid URI and never build redirects from unvalidated user input.

Example:

~~~java
if (order == null) {
    response.sendError(HttpServletResponse.SC_NOT_FOUND);
    return;
}

response.sendRedirect(request.getContextPath() + "/orders/" + order.getId());
return;
~~~

Return promptly after `sendError` or `sendRedirect` so subsequent code does not accidentally write to a container-handled response.

### 4.4. AsyncContext and Completion Timing

If a Servlet calls `request.startAsync()`, returning from `service()` does not end the request. Request and response remain active until the async cycle finishes via `complete()` or dispatches further via async dispatch rules.

For async requests:

1. Servlet enters asynchronous mode.
2. Async work executes or waits on I/O.
3. Application writes the response when ready.
4. Application calls `AsyncContext.complete()` once finished.
5. Container finalizes the response and releases request resources.

Do not call `complete()` before background work finishes writing output, and never write to the response after `complete()`. Coordinate timeout and error callbacks so completion runs once and resources are released cleanly.

## 5. Response Framing: Content-Length, Chunked, and Connection Close

HTTP requires an unambiguous end-of-body boundary so the client can separate the current response from subsequent data on the same connection.

### 5.1. Content-Length

When the body size is known upfront, the server can send `Content-Length`. The client reads that exact byte count to know the response is finished. This is the simplest framing for fixed-size responses.

Applications should set `Content-Length` only when they can guarantee the exact byte count. If compression or an output filter modifies the representation after the application computes length, the container/proxy must manage framing; never leave a stale `Content-Length` attached.

### 5.2. Chunked Transfer Coding in HTTP/1.1

When an HTTP/1.1 response has a body whose size is unknown upfront, the server can use `Transfer-Encoding: chunked`. The body is sent as a sequence of size-prefixed chunks ending with a zero-length chunk.

Illustrative wire format:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
Hello
6
 World
0

~~~

Servlet applications must never write chunk size lines manually or set `Transfer-Encoding: chunked`. Tomcat manages protocol-level framing automatically when needed. Double-chunking corrupts the response.

### 5.3. Connection-Close Delimiting

In HTTP/1.1 cases where length cannot be determined by `Content-Length` or chunked coding, the response can be delimited by closing the connection. In that mode, the connection cannot be reused for another request.

Connection-close framing is inefficient for multi-request traffic because the client must open a fresh TCP connection and potentially repeat TLS handshakes on the next call.

### 5.4. HTTP/2 Does Not Use Chunked Transfer Coding

HTTP/2 uses `DATA` frames and stream state to mark message termination. It does not use `Transfer-Encoding: chunked`. Connection-specific headers such as `Connection`, `Keep-Alive`, `Proxy-Connection`, and `Transfer-Encoding` are prohibited in HTTP/2.

Tomcat or a reverse proxy translates framing when hops use different protocols—such as HTTP/2 from client to proxy and HTTP/1.1 from proxy to Tomcat—with each hop obeying its own framing rules.

## 6. Responses Without a Body

Not every response is permitted to carry a body. Common cases include:

| Method/status | Body rule |
|---|---|
| `HEAD` | No response body sent; metadata headers matching `GET` may still appear |
| `1xx` Informational | No body in informational responses |
| `204 No Content` | No body |
| `304 Not Modified` | No body |
| `205 Reset Content` | No body per status semantics |

Do not write body output for bodyless responses, and avoid emitting `Content-Length` or framing headers inconsistent with the status/method. Tomcat may strip bodies or normalize responses per protocol, but applications should build compliant responses directly.

Example endpoint acknowledging success without a payload:

~~~java
response.setStatus(HttpServletResponse.SC_NO_CONTENT);
return;
~~~

Do not obtain `getWriter()` just to write an empty string for a `204`; no body is needed.

## 7. Deciding Whether to Keep an HTTP/1.1 Connection Open

Once a response completes, Tomcat determines whether the connection can serve another request or must close. Keeping the connection open is known as **HTTP persistent connection** or **keep-alive**.

HTTP/1.1 uses persistent connections by default unless something requires closure. A client can send `Connection: close` to request closure after the response. The server can also close the connection due to limits, timeouts, protocol errors, or unsafe framing.

Factors affecting the decision:

- Which protocol/version the request and response use.
- Whether `Connection: close` is present.
- Whether the response body is cleanly delimited by `Content-Length` or chunked coding.
- Whether the prior request body was fully consumed or safely discarded.
- Whether the per-connection request limit has been reached.
- Whether the connection hit a keep-alive timeout or socket error.
- Whether the server is shutting down or draining connections per policy.

~~~mermaid
flowchart TD
    A[Response processing complete] --> B{Protocol permits reuse?}
    B -->|No| X[Close connection]
    B -->|Yes| C{Request/response framing complete?}
    C -->|No| X
    C -->|Yes| D{Connection: close or limit reached?}
    D -->|Yes| X
    D -->|No| E[Keep socket open]
    E --> F[Wait for next request]
    F --> G{Next request arrives before timeout?}
    G -->|Yes| H[Parse next request on same connection]
    G -->|No| X
~~~

This diagram shows the conceptual decision flow. Exact handling depends on the Tomcat version and protocol implementation.

## 8. HTTP Keep-Alive in Tomcat Connectors

### 8.1. keepAliveTimeout

`keepAliveTimeout` defines how long Tomcat waits for the next request on a persistent connection after the previous response finishes. It is the idle timeout between requests, not the total timeout for an active request.

Example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    keepAliveTimeout="15000" />
~~~

`15000` represents 15 seconds. If omitted, behavior inherits from or depends on `connectionTimeout` and the Tomcat version. Check the Connector reference for your Tomcat branch before tuning.

Too short a timeout forces clients to open new connections frequently. Too long a timeout leaves many idle sockets holding file descriptors, connection slots, and memory. Balance against traffic patterns, client connection pools, and reverse proxies.

### 8.2. maxKeepAliveRequests

`maxKeepAliveRequests` caps how many requests a persistent connection serves before Tomcat closes it. This bounds socket lifetime and reuse.

Example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxKeepAliveRequests="100" />
~~~

`100` is an illustrative value, not a universal optimum. Some versions allow `-1` for unlimited requests; verify behavior for your running version. Too low a limit increases TCP/TLS handshakes; too high a limit allows long-lived connections, though they remain subject to timeouts and other limits.

### 8.3. Connection: close

If an application or intermediary needs to close the connection after a response, it can use `Connection: close` in HTTP/1.1. However, avoid adding this header to every response when keep-alive reuse is desired.

Normally, let Tomcat manage persistent connections per protocol and Connector settings. Applications do not need to send `Connection: keep-alive` in HTTP/1.1 because persistence is already the default. Never emit connection-specific headers in HTTP/2.

### 8.4. Combined Connector Configuration Example

~~~xml
<Connector
    address="10.0.0.15"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    maxConnections="8192"
    maxThreads="200"
    acceptCount="100" />
~~~

These values illustrate the interplay among timeouts, per-connection request limits, connection limits, and worker threads. Benchmark and monitor before applying in production. If the Connector references a shared `Executor`, check thread limits on the `Executor` rather than assuming `maxThreads` on the Connector governs the pool.

## 9. HTTP Keep-Alive vs TCP Keepalive

Despite similar names, these two concepts belong to different network layers:

| Concept | Layer | Purpose |
|---|---|---|
| HTTP persistent connection | HTTP | Keeps a TCP connection open to exchange multiple HTTP requests/responses |
| TCP keepalive | TCP/socket | Sends TCP-layer probes to detect unresponsive peers or dead idle connections per OS settings |

Tomcat's `keepAliveTimeout` and `maxKeepAliveRequests` govern persistent HTTP connections. TCP `SO_KEEPALIVE` is a socket option with its own OS probe intervals, usually far longer than HTTP timeouts. Enabling TCP keepalive does not replace `keepAliveTimeout`, and keeping an HTTP connection open does not mean TCP keepalive probes are active.

In infrastructures with NAT, firewalls, or load balancers, intermediary idle timeouts can also close connections before Tomcat does. Align timeouts across client, proxy, load balancer, and backend.

## 10. How Connection Reuse Happens

With HTTP/1.1 keep-alive, a client can send its next request over the same TCP connection once the preceding response is completely delimited. Tomcat keeps the socket open, returns it to I/O wait, and parses the next request when bytes arrive.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    C->>T: TCP connect
    C->>T: GET /orders
    T-->>C: 200 OK + Content-Length
    Note over C,T: TCP connection remains open
    C->>T: GET /orders/7 on same socket
    T-->>C: 200 OK + Content-Length
    Note over C,T: Same connection reused
    C->>T: Connection: close request
    T-->>C: Final response
    T-xC: Close TCP connection
~~~

Reusing connections reduces TCP handshakes and, for HTTPS, reduces TLS handshakes. It also avoids new socket accept overhead and improves latency when clients issue multiple requests to the same origin.

Still, an idle connection holds socket state across Tomcat, the kernel, proxies, and clients. Bound keep-alive with timeouts and request limits.

### 10.1. Request Bodies Must Be Handled Before the Next Request

HTTP/1.1 runs over a continuous byte stream. If a prior request's body was not fully consumed, Tomcat must handle the leftover bytes per protocol rules before parsing the next request. Otherwise, leftover bytes could be misparsed as a new request and break framing synchronization.

Tomcat can read and discard leftover body bytes up to `maxSwallowSize`. If remaining data exceeds that cap or the connection cannot be safely resynchronized, Tomcat closes the connection. Consequently, an application returning an early error while a client is still uploading can result in connection closure even though the error response was generated.

Applications should not read bodies partially or abandon streams without understanding container behavior. For uploads, coordinate body limits, timeouts, and swallow policies to protect the server while preserving connections when safe.

### 10.2. Client Connection Pools

Connection reuse also depends on the client. HTTP clients normally maintain per-origin connection pools with limits on max connections, idle connections, and idle TTLs. If a client closes the socket after each request, Tomcat cannot reuse it.

On the client side, the pool must evict expired connections or sockets closed by a proxy. If a client writes to a stale socket, it can hit connection resets or I/O errors; clients may retry according to policy, though retries are safe only for idempotent methods or guarded operations.

## 11. HTTP/2: Reusing Connections Across Streams

HTTP/2 also uses long-lived connections, yet multiple requests and responses execute concurrently on independent streams within a single connection. Finishing one stream does not close the TCP connection while other streams remain active or the connection stays open.

| HTTP/1.1 | HTTP/2 |
|---|---|
| Multiple requests are normally sent sequentially on a connection without pipelining | Multiple streams are multiplexed concurrently over one connection |
| Each response uses `Content-Length`, chunked coding, or connection close | `DATA` frames and stream state mark completion |
| `Connection: close`/`keep-alive` are HTTP/1.1 control headers | Connection-specific headers such as `Connection` and `Keep-Alive` are unused |
| A slow response blocks subsequent sequential requests on the same connection | Streams progress more independently, subject to flow control and resource limits |

Never count HTTP/2 requests by counting TCP connections. A single connection can carry many concurrent streams and responses. Tomcat must manage stream state, flow control, and stream concurrency limits accordingly.

## 12. Reverse Proxies and Two Connection Legs

When Tomcat runs behind a reverse proxy, two independent connection legs exist:

1. Client to reverse proxy.
2. Reverse proxy to Tomcat.

~~~mermaid
flowchart LR
    C[Client] <-->|Client-side keep-alive| P[Reverse proxy]
    P <-->|Backend connection pool| T[Tomcat]
    T --> A[Web application]
~~~

The proxy may speak HTTP/2 with clients while speaking HTTP/1.1 to Tomcat. Client-side keep-alive and backend keep-alive have distinct timeouts, pools, and connection counts.

Checkpoints to verify:

- Whether client idle timeouts are longer or shorter than proxy timeouts.
- Whether the proxy's backend pool reuses connections to Tomcat.
- Whether the proxy sends `Connection: close` or closes backend sockets after every request.
- Whether backend read/write timeouts fit application processing durations.
- Whether Tomcat detects and cleans up sockets promptly when the proxy closes idle connections.
- Whether health checks and deployment draining let in-flight requests finish.

Timeouts across hops do not have to be identical. Size each hop for its role and ensure the proxy never holds a connection idle longer than the backend permits.

## 13. Closing Connections and Shutdown

Tomcat can close connections when:

- The client sends `Connection: close`.
- `maxKeepAliveRequests` is reached.
- `keepAliveTimeout` expires while awaiting the next request.
- Request/response framing is invalid or cannot resynchronize.
- A socket error, client reset, or network interruption occurs.
- The server/Connector is shutting down or draining connections.
- A proxy, firewall, or load balancer closes idle connections.

During shutdown, Connectors stop accepting new connections per the shutdown sequence. In-flight requests may be given time to finish depending on shutdown method and configuration. Applications should support graceful shutdown: remove the instance from load-balancer rotation, wait for active requests, stop background workers, and release resources.

Never treat a closed TCP connection as proof that the client processed the business result. A client can receive part of a response and lose connectivity; for write operations, use idempotency keys or application-level confirmation if clients may retry safely.

## 14. Diagnosing Broken Responses or Failed Connection Reuse

| Symptom | Possible cause | What to check |
|---|---|---|
| Header updates have no effect | Response already committed | Check `isCommitted()`, `flushBuffer()`, and buffer overflow |
| Client reports truncated response | `Content-Length` larger than bytes sent, client disconnect, or socket error | Compare `Content-Length` against actual bytes; check proxy/Tomcat logs |
| Client hangs waiting for response end | Ambiguous body framing or connection-close delimiting | Check `Content-Length`, chunked coding, and connection state |
| Next request on same connection fails parsing | Prior request body not fully consumed or framing mismatch | Check body consumption, `maxSwallowSize`, and `Content-Length` |
| Every request opens a new TCP connection | Client/proxy sends `close`, timeout too short, or pooling disabled | Inspect `Connection` headers and pool/timeout settings |
| High idle socket count | Long `keepAliveTimeout`, client pools, or proxy backend pools | Inspect connection counts, idle ages, and per-hop timeouts |
| Duplicate bytes or missing bytes in response | Double writes, unsafe retries, or streaming offset bug | Check write paths, async callbacks, and request IDs |
| HTTP/2 active but requests far exceed connections | Multiplexed streams sharing one connection | Monitor stream metrics rather than counting TCP sockets alone |
| Gzipped response has mismatched `Content-Length` | Compression/output filter changed byte size after length was set | Let container/proxy manage framing or compute final compressed size |

### 14.1. Observing Responses with curl

Inspect status, headers, and connection lifecycle:

~~~bash
curl -v --http1.1 https://app.example.com/orders
~~~

Request connection closure after the response:

~~~bash
curl -v --http1.1 -H "Connection: close" https://app.example.com/orders
~~~

Compare headers, status, and logs across both runs. Verbose `curl` output shows whether connections are opened fresh or reused across multiple URLs/transfers. Redact tokens or sensitive data before sharing verbose logs.

### 14.2. Inspecting Sockets on the Tomcat Host

On Linux:

~~~bash
ss -tanp
~~~

List `ESTABLISHED` connections:

~~~bash
ss -tan state established
~~~

Filter by backend port:

~~~bash
ss -tan '( sport = :8080 or dport = :8080 )'
~~~

These commands show TCP state at a point in time, though they do not distinguish an idle keep-alive socket from one actively serving a request. Correlate with access logs, Connector metrics, proxy metrics, and connection lifetimes.

### 14.3. Checking Logs and Metrics

Track:

- Open connection counts, new connections, and closed connections.
- Request processing duration and keep-alive idle wait times.
- Average requests served per connection.
- Rate of responses carrying `Connection: close`.
- Error responses, reset connections, and socket write failures.
- Busy worker threads and Executor queue depth.
- Backend connection counts in reverse proxy pools.

Access logs record individual HTTP requests rather than one line per TCP connection. A single keep-alive connection can produce many access log entries; never infer socket count from access log line counts.

## 15. Production Configuration Checklist

- Set status, `Content-Type`, charset, and headers before response commit.
- Never compute `Content-Length` from character count; set it only when byte count is exact.
- Let Tomcat manage chunked transfer coding and protocol framing.
- Never write bodies for `HEAD`, `1xx`, `204`, `304`, or other bodyless HTTP semantics.
- Flush only when streaming or intentional commit is required.
- Leave persistent connections enabled by default when reuse is desired.
- Size `keepAliveTimeout` and `maxKeepAliveRequests` to match traffic and socket limits.
- Align idle timeouts across client, reverse proxy, load balancer, and Tomcat.
- Ensure request bodies are fully read or safely swallowed before connection reuse.
- For async requests, call `complete()` only after response generation finishes.
- Monitor connections, requests, framing errors, socket errors, and worker pools.
- Test fast clients, slow clients, early disconnects, and proxy restarts.

## 16. Summary

A response follows the path: **Servlet sets status/headers/body → Tomcat buffers and commits → Coyote frames HTTP → Endpoint writes to socket → container finalizes request**. Commit is the point of no return: afterward, status and headers cannot change.

HTTP/1.1 delimits bodies via `Content-Length`, chunked transfer coding, or closing the connection. Connections can be reused only when framing and request/response state allow, no `close` is requested, and keep-alive limits have not been reached. Tomcat manages idle duration and per-connection request caps via `keepAliveTimeout` and `maxKeepAliveRequests`.

Distinguish HTTP keep-alive from TCP keepalive, and distinguish TCP connection counts from HTTP request and HTTP/2 stream counts. When troubleshooting truncated responses or missing connection reuse, inspect byte framing, unconsumed request bodies, `Connection` headers, timeouts, and pools on both proxy and backend sides.
