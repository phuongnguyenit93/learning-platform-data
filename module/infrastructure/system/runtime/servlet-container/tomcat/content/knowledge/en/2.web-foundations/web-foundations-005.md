# HTTP/1.1 and HTTP/2 Multiplexing

HTTP/1.1 and HTTP/2 are both versions of the HTTP protocol used to exchange requests and responses between clients and servers. They share application-layer concepts such as methods, URIs, status codes, headers, and message bodies, yet the way messages are transmitted over a network connection differs significantly.

HTTP/1.1 typically keeps a TCP connection open for reuse, but a single connection does not multiplex multiple independent request/response pairs the way HTTP/2 does. HTTP/2 splits data into frames belonging to separate streams, allowing multiple requests and responses to be interleaved over the same connection. This reduces waiting caused by HTTP-layer queuing and reduces the need to open multiple TCP connections to the same server.

In Apache Tomcat, this difference primarily lives in the connector and transport protocol layer. Servlet applications continue handling requests, responses, cookies, and sessions under the familiar model; HTTP/2 changes how messages are framed and carried across the connection.

## Learning objectives

After this lesson, you will be able to:

- Describe how HTTP/1.1 reuses connections and the limitations of sending multiple requests over one connection.
- Explain HTTP/2 connections, streams, frames, and multiplexing.
- Distinguish HTTP-layer head-of-line blocking from TCP-induced blocking.
- Compare HTTP/1.1 and HTTP/2 across connections, message ordering, header compression, and flow control.
- Check which HTTP version a client actually negotiates and identify configuration points when running Tomcat.

## 1. How does HTTP/1.1 work?

### 1.1. Request and response structure

HTTP/1.1 uses text-based request or status lines and headers; the body (if present) contains payload data and may be arbitrary bytes. A request consists of a request line, headers, a blank line separating headers from content, and an optional body:

```http
GET /products/42 HTTP/1.1
Host: shop.example.test
Accept: application/json
Cookie: session=abc123

```

A response has a similar structure, beginning with a status line:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 27

{"id":42,"name":"Keyboard"}
```

The request line contains the method, request target, and HTTP version. The status line contains the HTTP version, status code, and reason phrase. Headers carry metadata such as content type, authentication credentials, caching directives, or cookies. The body carries application data when the message needs to send content.

### 1.2. Persistent connection (Keep-Alive)

HTTP/1.1 allows connections to remain open by default after a response completes. The client can send the next request over the same TCP connection instead of establishing a new connection per request. The `Connection: close` header requests closing the connection after the current message; in HTTP/1.1, sending `Connection: keep-alive` is generally unnecessary to enable this default behavior.

Connection reuse cuts TCP handshake costs and, with HTTPS, reduces TLS handshakes. However, a persistent connection is not the same as multiplexing. Unless the client uses pipelining, it usually must finish receiving the current response before sending the next request on that connection. Additional requests may be sent over parallel TCP connections.

### 1.3. Pipelining and HTTP-layer head-of-line blocking

HTTP/1.1 defines pipelining: a client can send multiple requests back-to-back without waiting for each individual response. The server must still return responses in the exact order requests arrived on that connection. Consequently, if the first request takes a long time to process, subsequent responses must wait even if the server has already finished computing them. This is a form of HTTP-layer head-of-line blocking (HOL).

```text
HTTP/1.1 - single connection, no pipelining

Client                         Server
  | -------- Request A --------> |
  | <------- Response A -------- |
  | -------- Request B --------> |
  | <------- Response B -------- |

HTTP/1.1 - pipelining

Client                         Server
  | -------- Request A --------> |
  | -------- Request B --------> |
  | -------- Request C --------> |
  | <------- Response A -------- |
  | <------- Response B -------- |
  | <------- Response C -------- |
              (responses must follow order A, B, C)
```

Pipelining was rarely deployed broadly in browsers due to compatibility issues, error handling complications, and HOL blocking. A common way to increase concurrent requests with HTTP/1.1 is opening multiple TCP connections to the same origin. This can improve latency in some cases, but consumes extra sockets, server resources, and connection setup overhead; nor does it eliminate all ordering and transport limits.

## 2. HTTP/2: framing and streams

HTTP/2 retains familiar HTTP semantics while changing how messages are encoded on the wire. Instead of sending entire requests/responses in HTTP/1.1's text layout, HTTP/2 uses a binary framing protocol. One HTTP/2 connection can contain multiple streams; each stream is an independent exchange flow identified by a stream ID.

### 2.1. Connection, stream, message, and frame

- **Connection:** the HTTP/2 connection between two endpoints, typically running over one TCP connection. With HTTPS, both sides usually negotiate `h2` via TLS ALPN.
- **Stream:** a bidirectional sequence of frames with its own ID. Many streams can exist concurrently on the same connection.
- **Message:** an HTTP request or response transmitted within a stream.
- **Frame:** the smallest transmission unit in HTTP/2. A frame has a binary header containing frame type, length, and stream ID; its payload carries the corresponding data.

A request is typically opened with a `HEADERS` frame, followed optionally by one or more `DATA` frames. The response travels back on the same stream in the reverse direction. The `END_STREAM` flag indicates that one side has finished sending data on that stream. Frames such as `SETTINGS`, `PING`, and `GOAWAY` manage the connection; `WINDOW_UPDATE` adjusts flow-control windows; `RST_STREAM` terminates a stream.

Frames belonging to different streams can be interleaved on the connection. However, frame order within the same stream is preserved so the receiver reassembles the message accurately. HTTP/2 does not require stream A's response to finish before stream B's response is sent.

### 2.2. Multiplexing

Suppose a browser needs to load HTML, CSS, JavaScript, and an image from the same origin. With HTTP/1.1, the browser typically has to use multiple connections or wait for previous requests to finish on one connection. With HTTP/2, the requests can be placed on separate streams and their frames interleaved on a single connection:

```text
HTTP/2 - one connection, multiple streams

Client                                      Server
  | ---- HEADERS (stream 1: HTML) ----------> |
  | ---- HEADERS (stream 3: CSS) -----------> |
  | ---- HEADERS (stream 5: JavaScript) ----> |
  | <--- HEADERS (stream 3) ----------------- |
  | <--- DATA    (stream 1) ----------------- |
  | <--- DATA    (stream 5) ----------------- |
  | <--- DATA    (stream 1) ----------------- |
  | <--- DATA    (stream 3) ----------------- |
  | <--- DATA    (stream 5, END_STREAM) ----- |
  | <--- DATA    (stream 1, END_STREAM) ----- |
  | <--- DATA    (stream 3, END_STREAM) ----- |

  Frames from different streams may interleave; each stream is still
  reassembled in the exact order of that stream's own frames.
```

That is what multiplexing means: multiple HTTP flows share one connection and make progress independently at the HTTP layer. The server can process the requests concurrently if application architecture and resources allow. Multiplexing does not guarantee every request executes in parallel, nor does it make application code run faster by itself; it removes certain queuing constraints in message transport.

### 2.3. Header compression with HPACK

Web requests frequently repeat headers such as `:authority`, `user-agent`, `accept`, and cookies. HTTP/2 uses HPACK to encode headers more compactly by combining a static table, a dynamic table, and value encoding. As a result, repeated headers can be represented much more concisely once table state is synchronized between both endpoints.

HPACK only processes headers. It does not compress response bodies. To compress payloads such as JSON, HTML, or CSS, applications and servers still rely on content coding mechanisms like gzip or Brotli depending on mutual support and configuration.

### 2.4. Flow control and stream limits

HTTP/2 includes flow control so a sender cannot overwhelm a receiver's buffers. This mechanism operates at two scopes:

- **Stream-level flow control** limits the amount of `DATA` in flight on each individual stream.
- **Connection-level flow control** limits the total amount of `DATA` in flight across the entire connection.

A receiver can send `WINDOW_UPDATE` to enlarge the window once data has been processed. Both endpoints also exchange parameters via `SETTINGS`; for instance, `SETTINGS_MAX_CONCURRENT_STREAMS` advertises the maximum concurrent streams an endpoint is willing to accept. Effective limits also depend on the client, server, proxies, and system resources.

Some implementations support stream prioritization hints for resource allocation, though support and scheduling behavior vary across clients, servers, and proxies. Do not rely on stream ID ordering to infer processing order or when responses will complete.

## 3. Comparing HTTP/1.1 and HTTP/2

| Aspect | HTTP/1.1 | HTTP/2 |
|---|---|---|
| Wire representation | Text-based start line and headers; body is payload data | Binary frames |
| Connections | Reusable via persistent connections | Multiple streams share one connection |
| Multiple concurrent requests on one connection | No multiplexing; pipelining constrained by response ordering | Streams can interleave frames |
| Response ordering | Pipelining requires responses in request order | Streams are independent at HTTP layer; order preserved within each stream |
| Headers | Sent in HTTP/1.1 header format | HPACK header compression |
| Flow control | No HTTP/2-style per-stream flow control | Per-stream and per-connection flow control |
| Head-of-line blocking | Can occur from request/response queuing on one connection | Reduces HTTP-layer HOL; still subject to TCP HOL |
| HTTP semantics | Method, status, headers, body | Preserves HTTP semantics; changes framing and transport |

HTTP/2 does not render HTTP/1.1 obsolete. Both versions can coexist in a system: the client negotiates a protocol with the connection termination point, while a proxy or load balancer may use a different version on the next connection hop.

## 4. Distinguishing two forms of head-of-line blocking

Multiplexing solves an important HTTP/1.1 problem, yet two layers must be distinguished:

1. **HTTP-layer HOL:** requests/responses queue behind each other due to how HTTP/1.1 handles multiple messages on one connection, especially with pipelining where responses must stay in order. HTTP/2 lets frames from multiple streams interleave, mitigating this issue.
2. **TCP transport-layer HOL:** TCP provides an ordered byte stream. If a TCP segment is lost, data following that segment cannot be delivered up to HTTP/2 until TCP recovers the missing segment. Because all HTTP/2 streams share one TCP connection, packet loss can temporarily stall every stream on that connection.

HTTP/3 runs over QUIC on top of UDP and maintains independent transport streams at the QUIC stream level, so packet loss on one stream does not necessarily block delivery for other streams. HTTP/3 is a distinct protocol; do not treat it merely as a framing option of HTTP/2.

## 5. HTTP/2 in Apache Tomcat

### 5.1. Impact on Servlet applications

Tomcat accepts connections through a connector, decodes the protocol, and hands requests into the container's processing pipeline. When HTTP/2 is enabled, Tomcat handles HTTP/2 framing and streams before requests reach the web application. The application continues working with Servlet APIs such as `HttpServletRequest`, `HttpServletResponse`, filters, listeners, and sessions.

This means:

- `request.getMethod()`, URIs, headers, and bodies still reflect application request semantics.
- Cookies and `HttpSession` are used as usual; HTTP/2 does not alter the session model.
- A browser can send multiple concurrent requests over one connection, yet each request still consumes processing resources, memory, and potentially worker threads depending on Tomcat's configuration, version, and processing path.
- Concurrency limits, timeouts, header sizes, request sizes, and application capacity must be evaluated when enabling HTTP/2.

### 5.2. HTTPS connector configuration example

A Tomcat HTTPS connector can declare `Http2Protocol` as follows. This is an illustrative example; replace ports, keystore paths, passwords, and certificates with your deployment environment's settings:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    SSLEnabled="true">

    <UpgradeProtocol className="org.apache.coyote.http2.Http2Protocol" />

    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="conf/server-keystore.p12"
            certificateKeystorePassword="change-this-password"
            certificateKeystoreType="PKCS12" />
    </SSLHostConfig>
</Connector>
```

For browser clients to use HTTP/2 over HTTPS, the TLS termination point must support ALPN and advertise the `h2` protocol. ALPN support depends on the Tomcat version, Java runtime, and TLS implementation in use. Verify against the documentation for your system's exact Tomcat and Java versions before applying configurations; never copy sample test keystores directly into production.

HTTP/2 can also be terminated at a reverse proxy instead of directly at Tomcat. For example, browsers connect over HTTP/2 to Nginx or a load balancer, while the proxy forwards requests to Tomcat over HTTP/1.1. In that setup, the browser still sees HTTP/2, whereas Tomcat's connector may only receive HTTP/1.1. When troubleshooting, identify the protocol on each hop rather than inferring the backend protocol from what the browser reports.

## 6. Checking which protocol is in use

### 6.1. Using curl

Check the actual HTTP version `curl` uses:

```bash
curl -sS -o /dev/null -w 'HTTP version: %{http_version}\n' https://example.com/
```

Force HTTP/1.1:

```bash
curl -v --http1.1 https://example.com/
```

Request HTTP/2:

```bash
curl -v --http2 https://example.com/
```

Depending on the build, `curl` must be compiled with a library supporting HTTP/2. If `curl` lacks HTTP/2 support, the command may error or fail to run the intended check. In the verbose output, look closely at the ALPN negotiation result and the line describing the HTTP version used.

### 6.2. Checking with a browser

In Chrome or Edge, open Developer Tools, switch to the Network tab, and enable the Protocol column. Values typically show `h2` for HTTP/2 and `http/1.1` for HTTP/1.1. If service workers, caches, or proxies are involved, verify the actual requests and network path before concluding which version the origin server uses.

### 6.3. Reading results hop by hop

When verifying a Tomcat system, answer in sequence:

1. Did the client negotiate `h2` with the TLS endpoint?
2. Does TLS terminate at Tomcat or at a reverse proxy/load balancer?
3. Is Tomcat's connector receiving HTTP/2 or HTTP/1.1?
4. Is any proxy converting protocols between the frontend and backend?
5. Are stream limits, timeouts, and resource settings appropriate for actual load?

A successful HTTPS connection only proves TLS works; it does not prove HTTP/2 was negotiated. Similarly, configuring `Http2Protocol` in Tomcat does not prove clients are using HTTP/2 if ALPN or proxy configuration is incorrect.

## 7. Operational and troubleshooting notes

**Clients still use HTTP/1.1:** check client HTTP/2 support, ALPN on the TLS endpoint, and reverse proxy configuration. Also inspect Tomcat startup logs for connector or HTTP/2 protocol handler initialization failures.

**Frontend uses HTTP/2 while backend does not:** determine where TLS terminates and which protocol the proxy uses to connect to Tomcat. This can be a normal design; simply ensure timeouts, headers, and connection limits match on each hop.

**Throughput does not increase as expected:** multiplexing reduces queuing overhead and connection counts, but does not eliminate Servlet processing time, database queries, external service calls, or CPU bottlenecks. Measure per-request latency, CPU usage, memory, threads, connection pools, and I/O wait times before changing limits.

**Requests reset or slow down under high load:** check `SETTINGS_MAX_CONCURRENT_STREAMS`, flow control, timeouts, header limits, and matching proxy settings. Do not raise concurrency limits arbitrarily; more streams can increase pressure on the heap, thread pool, database pool, and downstream services.

**Invalid headers across proxies:** HTTP/2 disallows HTTP/1.x connection-specific headers such as `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, and `Upgrade` inside HTTP/2 messages. `TE` is only allowed with the value `trailers`. Proxies must translate headers according to specification rules when converting between HTTP/2 and HTTP/1.1.

When benchmarking performance, compare the same endpoint, payload, cache state, and concurrency level. Track p50/p95/p99 latency, throughput, errors, connection count, and server resources. Measuring the download time of a single small file is not enough to conclude HTTP/2 is always faster than HTTP/1.1 across all workloads.

## 8. When to use HTTP/1.1 or HTTP/2?

HTTP/2 fits well when both clients and infrastructure support it, especially for pages with many assets and requests to the same origin. It reduces the need for multiple connections and lets responses progress interleaved. For new applications or systems able to configure TLS/ALPN properly, evaluate HTTP/2 at the frontend and test under production-like load.

HTTP/1.1 remains necessary for compatibility with legacy clients, older proxies, or internal systems lacking HTTP/2 support. In practice, a service can support both versions simultaneously; client and server choose the protocol per connection based on negotiation capabilities.

Remember three core points: HTTP/1.1 has persistent connections without HTTP/2-style standard multiplexing; HTTP/2 multiplexes multiple streams by interleaving frames on a single connection; and when HTTP/2 runs over TCP, packet loss can still affect all streams on that connection. Keeping these three points clear helps configure Tomcat, reverse proxies, and monitoring tools accurately for the actual request path.
