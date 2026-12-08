# Socket Acceptance and Request Line Parsing

## 1. From TCP Connection to HTTP Request

Before a Servlet can process a request, Tomcat must accept the network connection, read bytes from the socket, and determine the HTTP structure. With an HTTP/1.1 Connector using NIO, this work passes through several components: the operating system's listen socket, the acceptor, the NIO Endpoint/Poller, the Coyote protocol processor, and the HTTP parser.

High-level flow:

```text
Client
  |
  | 1. TCP handshake
  v
Kernel: SYN backlog / completed accept queue
  |
  | 2. accept()
  v
Tomcat Acceptor
  |
  | 3. check connection limit, create socket wrapper
  v
NIO Endpoint / Poller
  |
  | 4. monitor socket read events
  v
SocketProcessor / worker executor
  |
  | 5. TLS decode if using HTTPS
  v
Coyote HTTP/1.1 Processor
  |
  | 6. read and parse request line
  | 7. parse headers
  v
Coyote Request / Catalina Adapter
  |
  | 8. route Engine -> Host -> Context -> Wrapper
  v
Servlet
```

This is a conceptual model for understanding each layer's responsibilities. Internal class names, task dispatching, and I/O details may vary across Tomcat versions, Connector types, and Executor configurations. The key point is that the socket is accepted first, HTTP data is parsed next, and only then is the request handed into the container tree for routing to the application.

An open TCP port does not prove the application is ready. The port only indicates that the process is listening; a request can still fail due to a TLS handshake failure, an invalid request line, oversized headers, a mismatched Host, or a Context that has not started.

## 2. TCP Handshake and Connection Queues

When a client connects to Tomcat's IP address and port, the kernel performs the TCP handshake. On the server side, we can distinguish:

- **SYN backlog:** tracks connections currently performing the handshake that have not yet completed.
- **Completed accept queue:** holds connections that have completed the handshake but whose socket the application has not yet retrieved via `accept()`.

Tomcat's Acceptor retrieves sockets from the listen socket. With the NIO Endpoint, Tomcat registers the socket with an I/O event-monitoring mechanism to know when data is available to read or write. Many sockets can remain idle without holding a dedicated worker thread for the entire wait period.

Several Connector attributes affect this stage:

| Attribute | Scope | Meaning |
|---|---|---|
| `port` | Listen socket | The TCP port on which the Connector accepts connections. |
| `address` | Listen socket | The local address to which the Connector binds; should be restricted to required interfaces. |
| `acceptCount` | Kernel listen backlog | The backlog length Tomcat requests when creating the listen socket; the OS may enforce a lower limit. |
| `maxConnections` | Tomcat Endpoint | The maximum number of concurrent connections managed by the Endpoint. |
| `connectionTimeout` | Initial request read | The time the Connector waits for request data after a connection is accepted. |

Example HTTP/1.1 NIO configuration:

```xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    maxConnections="4000"
    acceptCount="150" />
```

The values above are illustrative only. `acceptCount` is not the number of pending HTTP requests, and `maxConnections` is not the number of requests currently being processed concurrently. With NIO, an idle keep-alive socket still occupies a connection slot and a file descriptor, though it does not necessarily occupy a worker thread.

When `maxConnections` reaches its limit, Tomcat throttles accepting additional connections. New connections may wait in the accept queue; if the queue fills up, clients may experience timeouts, resets, or connection errors depending on the OS and network conditions. If you only observe client timeouts, check the kernel backlog, connection count, and worker pool rather than immediately assuming the request parser is broken.

## 3. Roles of Acceptor, Poller, and Worker Threads

In the NIO Connector, the main components have distinct responsibilities:

- **Acceptor:** waits for new connections on the server socket and receives sockets that have completed the TCP handshake.
- **Poller:** monitors I/O events on registered sockets, such as when a socket has data to read or can accept further writes.
- **SocketProcessor/Executor:** submits socket processing work to the execution mechanism, typically using worker threads.
- **Coyote Processor:** manages protocol state and parses HTTP data into request/response objects.

The Poller allows Tomcat to monitor many sockets without dedicating one thread per connection. Worker threads are used when request processing work needs to be performed. If the worker pool is busy, tasks may wait in the execution queue or be rejected when limits are exhausted.

This produces different operational scenarios:

1. Many idle sockets: connection count is high while busy thread count may be low.
2. Many short requests: worker threads are cycled rapidly, and throughput can be high even with a steady connection count.
3. Requests waiting on a database: worker threads remain occupied while waiting on dependencies, saturating the thread pool.
4. Sudden spike in new connections: the accept backlog and `maxConnections` can become bottlenecks before any Servlet runs.

You should not infer the number of active requests solely from socket count or total thread count. Inspect connection count, current/busy threads, queue size, and request processing duration together.

## 4. HTTPS: TLS Handshake Occurs Before HTTP Parsing

With HTTPS, the client first establishes TCP and then performs a TLS handshake. During the handshake, the client and server negotiate the TLS version and cipher suite and verify certificates; the client may send SNI (*Server Name Indication*) so the server selects the TLS configuration matching the domain name.

After the TLS handshake succeeds, HTTP data is transmitted inside TLS records. Tomcat decrypts the TLS layer before the Coyote HTTP/1.1 parser reads the request line. Therefore:

- Certificate, SNI, or TLS handshake errors occur before Tomcat has a valid HTTP request line to parse.
- The request line does not carry certificate information; the domain in the request line does not replace SNI.
- If TLS is terminated at a reverse proxy, Tomcat may receive plain HTTP or backend HTTPS depending on the architecture. The proxy must forward the correct `Host` and scheme information that the application needs.

Do not use a plain HTTP tool such as `nc` to test an HTTPS Connector directly and conclude the parser is broken. For HTTPS, use `curl -v`, `openssl s_client`, or a TLS-aware tool to distinguish handshake failures from HTTP errors.

## 5. HTTP/1.1 Request Line Structure

In HTTP/1.1, the request line has the structure:

```text
method SP request-target SP HTTP-version CRLF
```

Where:

- `method`: HTTP method name such as `GET`, `POST`, `PUT`, `DELETE`, `HEAD`, or `OPTIONS`.
- `SP`: a single ASCII space character.
- `request-target`: the target of the request, typically a path and query string.
- `HTTP-version`: protocol version, typically `HTTP/1.1`.
- `CRLF`: carriage return and line feed pair (`\r\n`) terminating the line.

Example:

```http
GET /products?id=42 HTTP/1.1

```

The request line is followed by headers, an empty CRLF line, and then the message body if the request has a body:

```http
POST /orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json
Content-Length: 15

{"item":"book"}
```

The parser must accurately identify the boundaries between method, request-target, and HTTP-version before it can process headers. If the request line is missing components, has invalid delimiters, or contains syntax-violating data, Tomcat may reject the request with a client error, typically `400 Bad Request`.

Method names follow token syntax and are case-sensitive according to the protocol. Standard methods are typically uppercase, but the server should not automatically treat arbitrary custom methods as standard methods. Whether a method is supported by the application also depends on Servlet mappings, security constraints, filters, and application logic after the parsing phase.

## 6. Forms of request-target

HTTP/1.1 defines multiple forms of request-target depending on the request type and client role:

| Form | Example syntax | Use case |
|---|---|---|
| Origin-form | `/orders/42?expand=items` | Common form when a client sends a request to an origin server. |
| Absolute-form | `http://shop.example.com/orders/42` | Client sends a request through an HTTP proxy using an absolute URI. |
| Authority-form | `shop.example.com:443` | `CONNECT` request to establish a tunnel to a host and port. |
| Asterisk-form | `*` | `OPTIONS *` request applying to the entire server. |

For typical requests to Tomcat, the most common form is origin-form:

```http
GET /catalog/search?q=tomcat&page=2 HTTP/1.1
Host: shop.example.com

```

The request-target may contain a path and a query string. The query string starts with `?`; parsing parameters typically occurs in a subsequent step of request processing. Do not confuse request line length limits with parameter count limits. Tomcat enforces separate limits for header/request sizes and parameter counts; exact attribute names depend on the version.

With absolute-form, a proxy can receive an absolute URI and forward the request to the origin. When traversing multiple proxies, ensure each tier interprets the URI, `Host`, and path consistently. With authority-form, `CONNECT` is typically handled at a proxy to open a tunnel rather than being a normal Servlet request. Asterisk-form typically only appears with `OPTIONS *`.

## 7. How Does Tomcat Parse the Request Line?

In the HTTP/1.1 Connector, Coyote uses an HTTP protocol processor to read bytes from the socket. In modern Tomcat versions, request-line reading logic lives in components such as `Http11InputBuffer`, while `Http11Processor` coordinates parsing the request line, headers, and message processing.

Conceptually, the parser performs these steps:

1. Read available data from the socket or internal buffer.
2. Locate the method and the first delimiter.
3. Read the request-target up to the next delimiter.
4. Read the HTTP-version and validate the line ending against expected syntax.
5. Check size limits and component validity.
6. Store the method, URI, and version on the Coyote request object.
7. Continue parsing headers until the blank line ending the header section.

The parser must handle cases where the request line arrives across multiple reads. TCP is a byte stream and does not guarantee that one `read()` call corresponds to one HTTP line or one complete request. For example, a client might send `GET /orders` in one packet and the remainder ` HTTP/1.1\r\n` in the next packet. Tomcat maintains buffer state to resume parsing when more data arrives.

Successfully parsing the request line does not mean the request has already been routed to a Servlet. Tomcat still needs to parse headers, determine body framing, inspect the `Host`, construct the request object, and pass it through the Catalina Adapter. The Engine selects the Host, the Host selects the Context, and the Context selects the Wrapper by mapping. If the Context or servlet does not exist, the request can still return 404 even though the request line was completely valid.

## 8. Request Line and Header Size Limits

Both the request line and headers sent by a client are untrusted input. Tomcat must enforce size limits to prevent a client from sending an oversized line or header block that consumes excessive memory and processing resources.

Limits to review regularly:

| Limit | Effect | What to distinguish |
|---|---|---|
| Request line/header size | Limits bytes allocated for the request line and headers per Connector configuration. | The request line is typically counted within the request header budget; attribute names vary by version. |
| Header count | Limits the number of accepted header fields. | A request can contain many small headers and still incur parsing overhead. |
| Parameter count | Limits the number of parameters parsed from the query string or form body. | Not the same as the request line byte limit. |
| Body size | Controlled via application or Connector upload/body limits. | The body is read after the request line and headers; this is a separate limit layer. |

In supported versions, `maxHttpRequestHeaderSize` can be configured to limit the size of the request line and request headers. Some older versions use or document `maxHttpHeaderSize`; always verify the documentation for your running Tomcat version before applying changes. Illustrative example:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384"
    maxHeaderCount="100" />
```

These values are examples, not default recommendations. Raising limits may be necessary if the application uses large cookies or authentication headers, but it also increases the amount of data each connection can force the server to hold. Set limits just high enough for real traffic and verify compatibility with upstream reverse proxies.

If the request line exceeds the limit, the parser rejects the request before the Servlet is invoked. The specific response status code may depend on the Tomcat version and where the error is detected. Do not blindly raise limits when errors occur; inspect access logs, proxy logs, and actual request sizes first to determine whether clients are sending abnormal data.

## 9. Invalid Characters, URI Encoding, and Path Normalization

The request-target contains the URI path and query string. Certain characters must be percent-encoded according to URI rules; UTF-8 bytes are represented as `%HH` sequences. Tomcat must distinguish request-line syntax from subsequent URI decoding and path normalization steps.

Examples:

```text
/search?q=java%20servlet
/files/report%20final.pdf
```

`%20` represents a space byte in a URI. Raw spaces should not be sent inside a request-target because spaces act as delimiters between request line components. A request line such as `GET /search?q=java servlet HTTP/1.1` no longer has an unambiguous structure and may be rejected by the parser.

Tomcat validates disallowed characters in the request line and URI. Attributes such as `relaxedPathChars` or `relaxedQueryChars` allow relaxing specific character sets in the path or query for special compatibility cases. Only allow characters that are strictly necessary after evaluating their impact on proxies, application firewalls, and frameworks. Do not use broad relaxation settings to mask client encoding bugs.

URI decoding and path normalization directly affect routing and security. Percent-encoded sequences, dot segments `.`/`..`, repeated slashes, or encoded slashes can be handled differently between a reverse proxy and Tomcat if configurations do not align. This can create discrepancies between the URL a proxy inspects and the path Tomcat actually routes.

Do not decode the URI multiple times in filters or application code. Double decoding can turn original input into unexpected path-control characters. Let the container process the URI according to its version rules, then use appropriate Servlet APIs to retrieve the container-provided path and parameters.

## 10. Host Header and Post-Parse Routing

The request line only specifies the method, request-target, and HTTP-version. In HTTP/1.1, the `Host` header provides the hostname the client intends to reach. After parsing headers, Tomcat uses this information so the Engine can select the corresponding virtual Host.

Example:

```http
GET /orders/42 HTTP/1.1
Host: shop.example.com
Accept: application/json

```

The subsequent flow can be visualized as:

```text
Request line parsed
       |
       v
Headers parsed (Host, Connection, Content-Length, ...)
       |
       v
Coyote Request / Catalina Adapter
       |
       v
Engine selects Host
       |
       v
Host selects Context by context path
       |
       v
Context selects Wrapper by servlet mapping
       |
       v
Servlet handles request
```

If `Host` does not match a configured host, the Engine may fall back to its configured `defaultHost`. If the Host matches but the context path does not exist, the request may return 404. If the request line is valid but the method is not supported by the Servlet or security constraints, the result may be 405 or another error depending on mappings and application logic.

Do not rely solely on the `Host` header to authenticate users or isolate tenants. The `Host` header is client-controlled input; the reverse proxy should validate an allowlist of domains and overwrite sensitive forwarding headers before sending requests to Tomcat.

## 11. Header Parsing and Message Body Boundaries

After the request line, Tomcat parses headers until the blank line. Each header has the general form `field-name: field-value`; header names are case-insensitive in HTTP. Headers convey metadata about host, content type, content length, transfer coding, cookies, authentication, and connection management.

Example:

```http
POST /api/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 15
Connection: keep-alive

{"sku":"A-100"}
```

The request line and headers determine how the body is read. `Content-Length` declares the body length; `Transfer-Encoding: chunked` specifies how the body is transmitted in chunks in HTTP/1.1. Tomcat must apply exact framing rules to know which bytes belong to the body and when the request completes.

Do not confuse parsing the request line with parsing the body. A request line may parse cleanly while subsequent headers are invalid, framing is inconsistent, or the body exceeds limits. In such cases, the request can still be rejected before the application receives the complete body.

## 12. Request Smuggling and Consistency Between Proxy and Tomcat

HTTP request smuggling can occur when a reverse proxy and a backend interpret request boundaries differently. One high-risk class of scenarios involves handling `Content-Length` and `Transfer-Encoding`, duplicate headers, or malformed framing data.

For example, if a proxy determines that a request ends according to `Content-Length` while Tomcat interprets it according to `Transfer-Encoding`, remaining bytes may be treated as part of the previous request body by one tier and as the start of the next request by the other tier. An attacker can exploit that discrepancy to inject unintended requests onto a shared backend connection.

To reduce risk:

- Keep Tomcat and reverse proxies updated to security-patched versions.
- Use strict parser configurations; do not relax syntax just for compatibility with an unverified client.
- Ensure the proxy and Tomcat handle `Content-Length`, `Transfer-Encoding`, and duplicate headers consistently.
- Do not allow clients to reach the backend directly if the architecture requires every request to pass through proxy inspection.
- Close connections or reject requests with ambiguous framing according to the running version's policy.
- Monitor logs and alert on spikes in malformed requests or parse errors.

Never test request smuggling payloads against production systems or systems you are not authorized to administer. Consistency testing should be conducted in a test environment matching the target proxy and Tomcat versions and configurations.

## 13. Inspecting the Request Line with Tools

For unencrypted HTTP/1.1 endpoints in a test environment, `curl` helps observe connection and request behavior:

```bash
curl -v --http1.1 http://127.0.0.1:8080/health
```

To test a `Host` header when reaching the backend directly:

```bash
curl -v --http1.1 \
  -H "Host: shop.example.com" \
  http://127.0.0.1:8080/orders
```

For HTTPS, use:

```bash
curl -v --http1.1 https://shop.example.com/orders
```

Or inspect the TLS handshake and SNI separately:

```bash
openssl s_client -connect shop.example.com:443 \
  -servername shop.example.com
```

To observe raw HTTP/1.1 in a lab, you can use `nc`:

```bash
printf 'GET /health HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n' \
  | nc 127.0.0.1 8080
```

This command applies only to a plain HTTP Connector, not HTTPS or AJP. When testing the parser, record the status code, response headers, access logs, and Catalina logs. Confirm the request reached the intended instance and Connector.

## 14. Common Errors and Investigation Steps

| Symptom | Possible cause | What to check |
|---|---|---|
| TCP connection times out before HTTP response | Backlog full, `maxConnections` reached, firewall, or routing issue. | Check `ss`, connection count, `acceptCount`, kernel limits, and firewall rules. |
| TLS handshake fails | Certificate, SNI, protocol/cipher, or TLS configuration mismatch. | Use `openssl s_client`, inspect TLS logs, and verify where TLS terminates. |
| Tomcat returns `400 Bad Request` | Malformed request line or headers, invalid characters, or framing issue. | Inspect the actual request at the proxy, access logs, and Connector logs; avoid logging sensitive data. |
| Long requests are rejected | Request line/headers exceed size limit or header count limit. | Measure actual sizes and inspect limits at both proxy and Tomcat. |
| URL with spaces or special characters fails | Client did not percent-encode the URI properly or relaxed character settings differ. | Inspect raw URL, fix client encoding, and compare proxy/Tomcat rules. |
| Valid request reaches the wrong site | Incorrect `Host` header, proxy rewrites `Host`, or Engine falls back to `defaultHost`. | Inspect `Host` header arriving at backend and Engine/Host configuration. |
| Request line parses cleanly but returns 404 | Context path or resource does not exist, or application is not deployed. | Check context path, deployment logs, and servlet mappings. |
| Request parses cleanly but body fails | Framing headers, `Content-Length`, `Transfer-Encoding`, or body limits mismatch. | Inspect proxy/backend parsers, framing headers, and upload limits. |

When investigating, classify the failure in order: TCP accept, TLS handshake, request line, headers, body framing, Host/Context routing, and Servlet. This layered approach pinpoints how far the request progressed before failing.

## 15. Operational Checklist

- Identify the exact Connector and protocol receiving requests: HTTP/1.1, HTTPS, or AJP.
- Verify socket bind address, TCP backlog, `maxConnections`, and OS limits.
- Distinguish TCP errors from TLS errors and HTTP parser errors.
- Understand request line syntax: method, request-target, HTTP-version, and CRLF.
- Recognize origin-form, absolute-form, authority-form, and asterisk-form.
- Size request line/header byte limits and header count limits based on real requirements.
- Do not relax path/query characters without evaluating security impact.
- Ensure proxy and Tomcat agree on URI handling, `Host`, and message framing.
- Inspect `Content-Length`/`Transfer-Encoding` handling and reject ambiguous requests.
- Monitor parse error codes, latency, connection count, and proxy/backend logs.
- Use `curl`, `openssl s_client`, or `nc` appropriate to the Connector type when testing.
- Keep Tomcat and proxies patched for HTTP parser and request smuggling fixes.

Socket acceptance and request line parsing are the first steps in turning a TCP byte stream into a structured HTTP request. By understanding the acceptor, poller, TLS, request line syntax, parser limits, and the transition into headers and body, operators can pinpoint the exact layer where a request fails and configure Tomcat securely.
