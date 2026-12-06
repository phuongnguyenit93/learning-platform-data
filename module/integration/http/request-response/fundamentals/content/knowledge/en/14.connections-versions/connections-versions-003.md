# Connection: close and the HTTP/1.1 Connection Closing Lifecycle

HTTP/1.1 typically allows **reusing a TCP connection** to exchange multiple request–response pairs instead of opening a new socket after every request. However, no connection stays open indefinitely. A client may wish to terminate after a single request; a server may proactively stop accepting new requests on an older connection; reverse proxies or load balancers also enforce their own connection lifetimes. The HTTP field `Connection: close` is a crucial HTTP/1.1 signal expressing intent **not to continue reusing the current connection**.

To understand this field properly, separate **completing an HTTP response**, **closing the TCP/TLS connection**, and **ending a user session**. They are not the same event. A server can return a complete `200 OK` and then close TCP normally. Conversely, a connection reset mid-body can leave the client with incomplete data even though it saw status `200` beforehand.

This lesson in the **Connections and Versions** chapter places `Connection: close` in the context of the full HTTP request–response journey: URLs, methods, headers, bodies, status codes, proxies/gateways, caching, redirects, content negotiation, transport errors, and protocol versions. After this lesson, you will know **when a connection is closed per protocol rules**, when closing signals an error, and why you must not automatically retry a `POST` merely because a socket closed.

## 1. Three Events to Distinguish

| Event | Layer where it occurs | Meaning | Example |
| --- | --- | --- | --- |
| **HTTP response complete** | HTTP semantics and framing | Client received complete status, headers, and body (if any), per response rules | `200 OK` + matching 11-byte JSON |
| **Connection no longer reusable** | HTTP connection management | Peers will not send further new HTTP requests on this connection | Response includes `Connection: close` |
| **Transport actually closes** | TCP, TLS, OS/network | Socket/byte stream terminates or is reset | TCP FIN, TCP RST, TLS `close_notify` in applicable contexts |

These can be **three distinct moments in time**. For example, a server may know it will accept no further requests after the current response, send the `Connection: close` header, transmit the full body, and then close TCP. The client may have completed the HTTP request before receiving the transport closure notification.

Do not confuse this with a **user session**: cookies, server-side sessions, or bearer tokens can remain valid across another TCP connection. `Connection: close` **is not a logout command**.

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP/1.1 Client
    participant S as HTTP/1.1 Server

    Note over C,S: TCP/TLS connection is open
    C->>S: GET /v1/products/42
    S-->>C: HTTP/1.1 200 OK + Content-Length + Connection: close
    S-->>C: Complete body
    Note over C,S: Response is fully processed
    Note over S,C: Connection terminates per transport mechanism
    Note over C: Next request needs another connection
```

This diagram describes a **logical sequence** only, not a packet capture showing the exact order of every byte and TCP segment.

## 2. HTTP/1.1 Defaults to Persistent Connections

In traditional HTTP/1.0, after sending a response, the server usually closes the connection. Some HTTP/1.0 implementations have keep-alive extensions, but **persistent-by-default** is a core trait of HTTP/1.1.

An HTTP/1.1 request can be very simple:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

The server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
```

With the 11-byte ASCII body `{"ok":true}`, the client reads the complete response without waiting for TCP to close. If both sides still permit it, the client can send `GET /v1/products/43` **over the same connection**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Origin server

    Note over C,S: One HTTP/1.1 connection
    C->>S: GET /products/42
    S-->>C: 200 OK + complete body
    Note over C,S: No close directive; connection stays alive
    C->>S: GET /products/43
    S-->>C: 200 OK + complete body
    Note over C,S: May continue or close later
```

**Important point:** in HTTP/1.1, there is no need to send `Connection: keep-alive` on every request. The absence of this field **does not mean** the connection closes after the response.

However, "persistent by default" **is not a promise to live forever**. A server can close on idle timeout, max request limit, maintenance, shutdown, or when message/protocol state prevents safe continuation.

## 3. What Does Connection: close Actually Say?

`Connection` is an **HTTP header field valid for a single connection hop (hop-by-hop)**. The `close` token announces the intent to terminate the connection after the current exchange finishes per applicable rules.

### 3.1. When the Client Sends Connection: close

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Connection: close

```

The client declares it **does not want to maintain this connection after the corresponding response**. After sending a request with `Connection: close`, the client **must not send further new requests on that connection** and must close the connection after reading the corresponding final response.

The server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: close

{"ok":true}
```

The client receives the complete JSON, handles the `200` status normally, and then closes or observes the connection closing. The business outcome **still succeeds** even though the transport ends immediately afterward.

### 3.2. When the Server Sends Connection: close

The server can choose to close the connection on its own, even if the request did not ask for closure:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: close

{"ok":true}
```

`Connection: close` in a **response** signals to the client that it **must not send a subsequent request on this connection**. The server must follow the rule to terminate the connection after the corresponding final response, rather than silently keeping it to serve additional HTTP requests.

Closing after returning a successful response can be **completely normal** behavior due to configuration or operational conditions.

### 3.3. Must Both Sides Send the close Header?

It is not required that every connection closure include `Connection: close` in both the request and response. One side may use the header to signal intent; a side may also close an idle connection when no HTTP response is being sent, and network errors can sever the transport before any header can be communicated.

**Do not treat "not seeing Connection: close" as guaranteed proof that the connection is still usable.** Clients must handle connection close events, EOF/reset, expiration, and pool state.

### 3.4. Close Does Not Change Status, Method, or Body

Both of these messages are valid in HTTP semantics despite differing connection lifecycles:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Content-Length: 0
Connection: close

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: close

{"ok":true}
```

`404` still means the resource was not found in the response context; `200` still means the request succeeded. `Connection: close` **does not** turn `200` into an error, nor does it force a `GET` endpoint to return an empty body.

## 4. Lifecycle of an HTTP/1.1 Connection from Open to Close

A typical connection goes through these states:

```mermaid
stateDiagram-v2
    [*] --> Unopened
    Unopened --> Active: TCP/TLS succeeded
    Active --> Exchanging: Send HTTP request
    Exchanging --> ReadyForReuse: Full response received and reusable
    ReadyForReuse --> Exchanging: Send next HTTP request
    Exchanging --> Closing: Client/server chooses close
    Exchanging --> TransportError: Reset, framing error, or lost connection
    ReadyForReuse --> Closing: Idle timeout, drain, shutdown
    Closing --> Closed: Complete response and close transport
    TransportError --> Closed: Abort or close failed connection
    Closed --> [*]
```

Several points to note:

1. **Opening the connection:** the client establishes TCP, then TLS if the hop is HTTPS. DNS may have been resolved earlier or served from cache.
2. **Sending the request:** URL/method/headers/body carry semantics specific to the current request.
3. **Reading the response:** the HTTP client must read the complete response per framing rather than simply "waiting for the socket to close".
4. **Choosing reuse:** only when the connection remains valid and not marked close does the client return it to the pool or send the next request.
5. **Intentional close:** send/receive `Connection: close` when appropriate, complete the current message, and terminate the connection at the transport layer.
6. **Failure close:** the socket may reset or time out while the request/body is incomplete; this differs from intentional close after a response.

### 4.1. The "Complete Response" Milestone Is Crucial

An HTTP/1.1 connection is a **continuous byte stream**. If a client reads only part of response 1's body and sends request 2, and the parser misidentifies boundaries, bytes can be misinterpreted and cause desynchronization. Standard HTTP libraries manage framing and reuse.

Therefore, when explaining a close, always ask: **did the client receive the entire final response, or was the connection closed mid-message?** These two cases determine whether the request succeeded or failed.

## 5. Framing: Knowing a Response Ended Before TCP Closes

It is not true that you only know an HTTP response ended when the connection closes. HTTP/1.1 supports several ways to determine body boundaries.

### 5.1. Content-Length: Enough Bytes Ends the Message

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: close

{"ok":true}
```

Here:

- The response has an **11-byte ASCII body**.
- After reading exactly 11 bytes, the client knows the **HTTP response is complete**.
- `Connection: close` indicates the **connection must not be reused**.
- The server closes the transport after the final response; closing is a step **after** transmitting the full message in normal scenarios.

Do not compute `Content-Length` from Java `String` Unicode character count if the body uses UTF-8 Vietnamese text. The value must match the **actual byte length** per framing.

### 5.2. Transfer-Encoding: chunked: Dedicated End-of-Body Marker

When streaming content without knowing the total byte count upfront, HTTP/1.1 can use **chunked transfer coding**:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Connection: close

5
Hello
6
 World
0

```

This is a **human-readable** representation; on the wire, lines and delimiters use CRLF, with a trailer section if present. Chunk `5` is `Hello`, chunk `6` is ` World`, and chunk `0` marks the end of chunks; after any valid trailer/message termination, the client can consider the response complete.

**There is no need to wait for TCP EOF to finish a chunked body.** `Connection: close` only states that the connection will not serve more requests. `Transfer-Encoding: chunked` is not `Content-Encoding: gzip`/`br`; one is HTTP/1.1 framing, the other is representation encoding.

### 5.3. When There Is No Body

Responses ruled to carry no message body include:

- Responses to **`HEAD`** requests.
- **`1xx`** responses.
- **`204 No Content`**.
- **`304 Not Modified`**.

A `HEAD` response can contain a `Content-Length` describing the corresponding `GET` representation length, yet **there is no HEAD body to wait for**. If the server sends `Connection: close` with `HEAD`, the client completes the response at the headers and then closes/observes closure per rules.

When `CONNECT` returns a `2xx` response establishing a tunnel, or `101 Switching Protocols` switches protocols successfully, subsequent bytes follow the tunnel/upgraded protocol and **cannot be parsed as a sequence of ordinary HTTP/1.1 responses**.

### 5.4. Close-Delimited Body: Closing TCP Is the Boundary

In some valid HTTP/1.x responses **lacking explicit length/framing**, the receiver may have to read the body **until the connection closes**:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Connection: close

Hello from server
```

In this example, the server can send the body and then close the connection to mark the end. This is a **close-delimited response**. Because the body boundary is tied to transport closure, that connection **cannot be reused**.

Key limitation: seeing TCP close does not always distinguish **normal closing after the full body** from **premature closing leaving the body truncated** when there is no application-level length or validator. Thus, for responses where length or chunked framing can be determined, let the HTTP stack emit explicit framing.

### 5.5. Wrong Content-Length or Chunked Is a Framing Error, Not "Broken" Keep-Alive

If a server declares `Content-Length: 100` but sends only 40 bytes and resets, the client **does not have a complete response body** even if it read status `200`. If a server declares `Content-Length: 10` but tries to send 30 bytes before connection reuse, parsers risk misinterpreting the surplus bytes unexpectedly.

An intermediary interpreting `Content-Length` and `Transfer-Encoding` inconsistently with the origin can cause **request smuggling/desynchronization**. Do not arbitrarily send both headers for "compatibility"; HTTP parsers/proxies must adhere to framing rules and reject or properly handle invalid cases.

## 6. HTTP Close, TCP FIN, TCP RST, and TLS close_notify

`Connection: close` is an **HTTP/1.1-layer signal**. TCP and TLS have **their own termination mechanisms**, not the same header.

### 6.1. TCP FIN: Closing a Direction of Transmission

In TCP, **FIN** signals that one side **will send no more data in that direction**. TCP supports *half-close*: one side can stop sending while at the transport level still receiving data in the opposite direction under certain conditions. Bidirectional closing typically involves FIN/ACK according to corresponding TCP state.

```mermaid
sequenceDiagram
    participant C as TCP client
    participant S as TCP server
    Note over C,S: HTTP response has been sent completely
    S-->>C: TCP FIN (stop sending in server direction)
    C-->>S: TCP ACK
    Note over C,S: Remaining FIN/ACK steps per socket state
    C->>S: TCP FIN (when client closes its send side)
    S-->>C: TCP ACK
```

This diagram is **one illustrative sequence** only and does not cover every variant of the TCP state machine. FIN can arrive at different times/directions and is processed independently of which HTTP headers were received.

**Reading FIN after a complete `Content-Length` response and `Connection: close`** normally matches an orderly close. Conversely, FIN mid-response with missing bytes can leave the response incomplete.

### 6.2. TCP RST: Aborting/Resetting a Connection

**RST (reset)** indicates the connection was aborted/cannot continue as a normal TCP stream under the circumstances. It can happen when an application performs an abortive socket close, the peer lacks connection state, a middlebox intervenes, or another error occurs.

If a client sees `connection reset by peer`, check the timing:

- Reset **before sending the request**: may be a stale pooled socket / idle close race.
- Reset **while sending the request body**: uncertain whether the server received the full request.
- Reset **after sending the request but before the response**: uncertain whether the origin processed and committed the business operation.
- Reset **mid-response body**: the client may have received status/headers but an incomplete body.

Do not automatically translate every RST into HTTP `500`. Without an HTTP response, the client only has a **transport error/exception**, with no HTTP status code to read.

### 6.3. TLS close_notify

When the hop uses HTTPS, TLS also has a secure closure alert such as **`close_notify`** in an appropriate clean shutdown sequence. It differs from `Connection: close`: one is a TLS alert/mechanism, the other is an **HTTP header field**.

The presence or absence of `close_notify` must be interpreted based on TLS version, stack, and how the application reads responses. Do not assume `Connection: close` automatically generates the exact same TLS/TCP packet sequence across every product.

### 6.4. Layers Do Not Replace One Another

| Signal | Layer | What does it say? |
| --- | --- | --- |
| `Connection: close` | HTTP/1.1 | Do not continue using this connection for subsequent HTTP requests |
| `Content-Length: 11` | HTTP message framing | Indicates this response body is 11 bytes long |
| Final `0` chunk | HTTP/1.1 transfer coding | Ends chunked message body (after valid trailers/termination) |
| TCP FIN | Transport/TCP | Sender stopped transmitting data in that direction |
| TCP RST | Transport/TCP | Connection was reset/aborted |
| TLS `close_notify` | Security/TLS | Ends TLS communication via TLS mechanism |
| Logout, token/session revoked | Application | Ends/revokes user session, **not synonymous with closing TCP** |

## 7. Which Side May Initiate Closing? Client and Server

### 7.1. Client Requests Closing After the Request

When a client sends `Connection: close` in a request, it signals **no further requests will be sent on that connection**. The server processes the request and returns a final response as able. After the response, the connection terminates; the client can open another connection for subsequent requests.

For example, a client uses `curl` and wants to measure new connection open times on each run. Disabling reuse via `Connection: close` **can increase TCP/TLS overhead**, yet is useful for learning or resolving a compatibility scenario.

### 7.2. Server Proactively "Retires" a Connection

A server may choose to stop reusing a connection after returning a response because:

- It reached the **maximum requests per connection**.
- It is preparing for **shutdown/redeploy/drain**.
- It enforces a security policy, resource reduction, or lifetime limit.
- It detects a condition making reuse unsuitable.
- It chooses to close per general policy, even after handling the request successfully.

The server can send `Connection: close` with the final response to give advance notice; for an **idle connection** with no new response to attach headers to, the server can also close directly upon idle timeout.

### 7.3. A Closed Connection Does Not Necessarily Fail the Request

Example:

```mermaid
sequenceDiagram
    participant C as Browser
    participant O as Origin

    C->>O: GET /v1/products/42
    O-->>C: 200 OK, Content-Length: 11, Connection: close
    O-->>C: {"ok":true}
    Note over C: Complete response received
    Note over C,O: TCP/TLS closes per rules
    Note over C: Next GET can open a new connection
```

From the application's viewpoint, the request completed successfully. If logs simply print "closed connection" without the phase, it is easy to mistake it for an incident.

## 8. Connection: close Is Hop-by-Hop, Not Forwarded Verbatim Through Proxies

A public URL may be served across multiple hops:

```mermaid
flowchart LR
    C["Client"] -->|"HTTP/1.1 connection A"| E["CDN / Reverse proxy"]
    E -->|"HTTP/1.1 connection B"| G["API gateway"]
    G -->|"HTTP/1.1 connection C"| O["Origin"]
```

**A, B, and C are three separate connections**, with their own pools, lifetimes, timeouts, and close signals. Thus a client's `Connection: close` on **hop A** **does not automatically force** the gateway and origin to close **B/C**.

### 8.1. Example: Client Closes, Origin Keeps Upstream Connection

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Reverse proxy
    participant O as Origin

    Note over C,P: Downstream connection A
    Note over P,O: Upstream connection B
    C->>P: GET /v1/products/42 + Connection: close
    P->>O: GET /v1/products/42 (per proxy config)
    O-->>P: 200 OK + body
    P-->>C: 200 OK + body + Connection: close
    Note over C,P: Connection A ends
    Note over P,O: B can remain in the upstream pool
```

Proxies must handle **connection-specific fields** per current-hop rules, rather than simply forwarding `Connection: close` from client to origin. They may add/remove `Connection` appropriately for each connection.

### 8.2. Fields Listed in Connection

Besides the `close` token, `Connection` can list names of header fields valid only for the current connection. An HTTP/1.1 intermediary must process listed fields per hop-by-hop rules and avoid passing them onward as end-to-end metadata.

Illustrative example of a hop-specific header:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: X-Hop-Debug, close
X-Hop-Debug: trace-for-this-hop

```

Here `X-Hop-Debug` is a fictional name illustrating the mechanism, **not a standard header** to send in production. An HTTP/1.1-aware proxy must not blindly keep this hop-by-hop metadata for the origin as an end-to-end header.

### 8.3. Origin Should Not Guess Client Connections from Peer IP

The origin sees the proxy/gateway's IP as the direct peer; upstream pools can send requests from many users over the same connection. User identity must be verified **on every request** via trusted cookies/tokens/identity context, not inferred from connection reuse or closure.

## 9. Idle Timeout, Max Requests, and TCP Keepalive Differ

A server may close a connection after a period **without new requests** without sending `Connection: close` beforehand.

| Concept | When Does It Apply? | Consequence |
| --- | --- | --- |
| **HTTP keep-alive idle timeout** | While connection is idle between messages | Server/client/proxy may close the connection |
| **Maximum requests per connection** | When threshold is reached per policy | Stops allowing new requests on connection; may close after response |
| **Maximum connection lifetime** | By connection age | Rotates/retires connection even if healthy |
| **Request deadline** | While processing a request | Request may time out, error response, or cancel |
| **Read timeout** | Waiting for data read progress | May cause I/O error/close, depending on stack |
| **TCP keepalive probes** | TCP/OS-layer feature to check long-lived connections | Not the same as HTTP/1.1 persistence |
| **TLS session resumption** | When re-establishing a TLS connection | Can reduce handshake overhead; does not keep the same TCP socket |

**Do not confuse `Keep-Alive: timeout=...` with an HTTP status or business processing deadline.** The `Keep-Alive` field and its parameters have product-dependent compatibility/support; they do not guarantee the server holds the connection for the exact suggested duration.

### 9.1. Losing a Connection While Idle

Diagram:

```mermaid
sequenceDiagram
    participant C as HTTP client pool
    participant S as HTTP server

    C->>S: GET /a
    S-->>C: 200 OK + complete body
    Note over C,S: Connection kept idle
    S-->>C: TCP FIN due to idle timeout
    Note over C: Pool may not update in time
    C->>S: Try GET /b on old connection
    Note over C,S: May receive EOF / reset, must handle recovery
```

This is an **idle close race**: the client believes the socket is still reusable right around when the server closes it. Seeing EOF/reset in this situation **does not automatically prove the application server crashed**.

However, if request `/b` already started sending, the client needs to evaluate **whether the server received it** before retrying. HTTP libraries may automatically handle some safe errors per policy, but not all retries can be assumed valid.

### 9.2. Timeout Mismatch Between Hops

Hypothetical example:

- Client connection pool keeps idle sockets up to 60 seconds.
- Reverse proxy closes downstream idle connections after 20 seconds.
- Origin keeps upstream idle connections up to 30 seconds.

If the client picks a connection at second 25 without knowing the proxy closed it, it may hit EOF/reset. Fixes depend on client/OS/proxy: configure idle eviction, listen for close events, limit lifetimes, use safe retries, and check logs; **there is no single universal timeout number** fitting every architecture.

**Important:** changing keep-alive timeout **will not fix** an operation needing 30 seconds of processing when the gateway has a 5-second upstream response timeout. Those are two different limits at two different stages.

## 10. Connection Pooling and Conditional Reuse

An HTTP client library or gateway typically manages a **connection pool**.

```mermaid
flowchart TD
    R["Application wants to send HTTP request"] --> P{"Pool has matching connection?"}
    P -->|"No"| N["Open new TCP/TLS connection"]
    P -->|"Yes"| V{"Connection still valid and reusable?"}
    V -->|"Yes"| SEND["Send HTTP/1.1 request"]
    V -->|"No"| N
    N --> SEND
    SEND --> B{"Complete response received?"}
    B -->|"Yes, no close"| I["Return connection to pool"]
    B -->|"Yes, close"| C["Close/discard connection"]
    B -->|"No / I/O error"| C
```

A request with `Connection: close` or a response containing the `close` token must ensure the connection **is not returned to the pool as a reusable socket**.

Other factors preventing a pool from reusing a connection:

- Host/scheme/port, proxy route, or TLS configuration mismatch for the old connection.
- Peer closed TCP/TLS or client detected the socket is no longer valid.
- Response framing not fully read; streaming body not consumed/closed per library API.
- Connection transitioned to tunnel/upgrade protocol.
- Idle timeout, connection lifetime, or request limit reached.
- Client wants concurrency across multiple requests in HTTP/1.1 and uses additional connections.

**Connection reuse does not mean responses are cached.** For two different `GET`s on the same socket, the server still receives and processes two independent HTTP requests.

### 10.1. Can One HTTP/1.1 Connection Process Two Responses Concurrently?

HTTP/1.1 is typically used by clients via **sequential reuse**: the second request is sent after the first response finishes. The protocol also has **pipelining** (sending the next request before the previous response finishes), but responses **must be sent in exact request order** on the same connection. This is not multiplexing.

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 client
    participant S as Server

    C->>S: GET /slow
    C->>S: GET /fast (pipelining)
    Note over S: Server must return responses in order
    S-->>C: Response for /slow
    S-->>C: Response for /fast
```

If a server intends to **close the connection** while pipelined requests are pending, both sides must respect rules on ordering, final responses, and not processing/sending further requests past the close point; the client may need to determine which requests went unanswered before considering method-appropriate retries. Pipelining is rarely used in modern browsers due to limitations like head-of-line blocking and complex error/retry handling.

**HTTP/2 and HTTP/3** provide true multiplexed streams; `Connection: keep-alive` does not magically create streams in HTTP/1.1.

## 11. Connection Closing Lifecycle During Load Balancing and Server Deploys

In multi-replica architectures, **graceful shutdown** and **connection draining** are often more important than closing TCP immediately.

### 11.1. Rolling Deployment Scenario

Suppose `order-1` is about to be replaced by a new instance:

1. The system marks `order-1` as no longer receiving **new requests** via readiness/drain mechanisms.
2. In-flight requests are given time to complete within policy limits.
3. The HTTP server/proxy can return `Connection: close` on appropriate final responses so clients stop sending next requests over old connections.
4. Idle connections can be closed; busy connections are handled per the grace period.
5. Once finished or after the grace period expires, the process shuts down completely.

```mermaid
sequenceDiagram
    participant C as Client / Proxy
    participant L as Load balancer
    participant O as Old origin
    participant N as New origin

    C->>L: GET /v1/orders/123
    L->>O: Forward request (before drain)
    Note over O: Start draining; stop accepting new requests
    O-->>L: 200 OK + body + Connection: close
    L-->>C: 200 OK + body (per client hop)
    Note over L,O: Upstream connection to old origin closes
    C->>L: GET /v1/orders/124 (new request)
    L->>N: Pick healthy new origin
    N-->>L: 200 OK + body
    L-->>C: 200 OK + body
```

This diagram is illustrative and does not claim every load balancer automatically detects `Connection: close` and immediately swaps instances. **Health checks, readiness, routing, and drain policies** must be configured consistently.

### 11.2. L4 vs L7 Load Balancer

- **L4 LB** typically distributes connections/flows using network/transport information. It may not read HTTP `Connection: close`, especially with TLS passthrough.
- **L7 LB/reverse proxy** understands HTTP and can actively send a close header on one hop, maintain a separate upstream pool, or route later requests to new replicas.

If clients hold long-lived connections, multiple requests can keep reaching a backend picked by L4 for the initial flow; adding new backends **does not automatically move** existing connections. Therefore, connection draining and max connection lifetimes help rollouts reach steady state.

### 11.3. Do Not Use Close as an Authorization Mechanism

Closing a TCP connection does not revoke bearer tokens, session cookies, or user permissions. If logout/revocation is needed, it must be handled **at the authentication/application layer** and credentials verified on applicable requests. A client can simply open a new TCP/TLS connection and resend a still-valid token.

## 12. HTTP/2 and HTTP/3 Do Not Use Connection: close Like HTTP/1.1

This is a major distinction between **shared method/status semantics** and **version-specific connection management**.

| Criterion | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Connection | TCP, HTTPS adds TLS | TCP, usually TLS on the web | QUIC over UDP, integrated TLS 1.3 |
| Multiple requests/connection | Sequential reuse; ordered pipelining if used | Multiplexed HTTP streams | Multiplexed QUIC request streams |
| `Connection: close` | **Meaningful** and a hop-by-hop field | **Invalid** in HTTP/2 messages | **Invalid** in HTTP/3 messages |
| Signal to stop accepting new streams/requests | Close header/closing connection per HTTP/1.1 | `GOAWAY` mechanism and dedicated stream/connection management | `GOAWAY` mechanism and HTTP/3/QUIC closing mechanisms |
| Response framing | `Content-Length`, chunked, or response-specific rules | Frames/streams; no HTTP/1.1 chunked | HTTP/3 frames over QUIC; no HTTP/1.1 chunked |

**Do not manually add `Connection: close` to HTTP/2/3 requests.** HTTP/2 and HTTP/3 forbid HTTP/1.x connection-specific header fields in regular messages (with a narrow exception for `TE: trailers` per rules). HTTP/2/3 have dedicated mechanisms to end streams, reject new streams, and close connections.

### 12.1. Version-Translating Proxies Must Translate Metadata Properly

An architecture might look like:

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as CDN edge
    participant O as Origin

    Note over C,E: HTTP/2 or HTTP/3
    C->>E: GET /v1/products/42
    Note over E,O: HTTP/1.1
    E->>O: GET /v1/products/42
    O-->>E: 200 OK + Connection: close (HTTP/1.1 hop only)
    Note over E,O: Upstream connection closes
    E-->>C: 200 OK + body, do not forward Connection: close
    Note over C,E: Downstream H2/H3 connection may remain active
```

In this example, the origin closes its upstream HTTP/1.1 connection, while the browser can keep its HTTP/2/3 connection to the CDN open. The CDN **must not pass raw `Connection: close`** onto HTTP/2/3 as an ordinary header.

That is why you must determine the **HTTP version of each hop** when debugging; DevTools showing `h3` in the browser does not prove the origin is using HTTP/3.

### 12.2. GOAWAY Is Not a Status Code

`GOAWAY` is an HTTP/2/HTTP/3 protocol-layer signal indicating limits or stopping new request/stream creation per version rules. It is **not equivalent to a `503` response** and does not alter the already-completed status of a request. Rules for handling in-flight streams, retries, and connection closure differ across versions; do not mechanically port HTTP/1.1 close logic onto HTTP/3.

## 13. Caching, Redirects, and Content Negotiation When a Connection Closes

Closing a connection **does not change HTTP semantics** of the response. Other mechanisms continue operating per request.

### 13.1. Caching

An origin may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Cache-Control: public, max-age=60
ETag: "product-v7"
Connection: close

{"ok":true}
```

If the response is cacheable, the browser/CDN can keep the representation and serve another request without calling the origin. `Connection: close` **does not mean "do not cache"**; it is a connection-management field, not a replacement for `Cache-Control`.

When a cache needs to revalidate, it can send:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-v7"

```

The origin can return `304 Not Modified` with no body, and the cache uses the stored representation. The conditional request can travel over a **new connection** while the old body remains cached; do not equate cache freshness with TCP lifetime.

### 13.2. Redirects

```http
HTTP/1.1 308 Permanent Redirect
Location: /v2/products/42
Content-Length: 0
Connection: close

```

The client receives `308` and **can issue a new request** to `Location` if following redirects. Because the old connection is not reusable, the next request needs another eligible connection. However, **the redirect creating a new request is not caused by `Connection: close`**; redirects still occur when connections stay open.

With `307`/`308`, clients following redirects must preserve method/body; `303` typically switches to `GET` (except `HEAD`). `301`/`302` have historical compatibility behaviors for certain POST requests, so do not enable auto-redirects while ignoring credential and method rules.

### 13.3. Content Negotiation

Request:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi
Connection: close

```

The server may return a Vietnamese PDF with `Content-Type: application/pdf`, `Content-Language: vi`, and `Vary: Accept, Accept-Language` when representation selection depends on these request fields, and then close the connection after the response. Data/format selection is based on **the request and API contract**, not whether the socket is reused or closed.

If no media type accepted by the client is supported, `406 Not Acceptable` may apply; for a request body with an unsupported media type, `415 Unsupported Media Type` is typically appropriate. `Connection: close` does not change how these two cases are distinguished.

## 14. When a Request Fails: Safe Close or Transport Error?

Practical analysis requires checking **how far the HTTP outcome was transmitted**.

| Observation on Client | What May Have Happened | Correct Interpretation |
| --- | --- | --- |
| Received `200` and full `Content-Length`, then socket closed | Server closed normally after response | **Request succeeded**, no reuse |
| Received `404` and `Connection: close` | Resource/route not found; server chose to close | `404` is a business/route status; close is connection policy |
| Received `204` then closed | Response has no body, ended normally | Do not wait for JSON/body |
| Received `304` then closed | Conditional request succeeded per cache semantics | `304` has no body; needs stored copy to reuse data |
| Received `200` headers, body shorter than length, then EOF | Peer closed prematurely or framing error | **Incomplete response** |
| TCP reset before receiving HTTP headers | No complete HTTP response | No HTTP status code to read |
| Client-side timeout waiting for origin | Client stopped waiting; server may still be running | **Side effect uncertain** |
| `502 Bad Gateway` | Gateway did not receive valid upstream response | This is an HTTP response from gateway/proxy, not a TCP RST |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream | Status `504` exists; root cause needs tracing |
| `Connection: close` upstream while H2 client stays open | Proxy separates connections per hop | Not a protocol violation |

**Do not use "status = 0" as a standard HTTP status code** when no response is received; if an SDK returns 0, that is usually its own convention representing a transport error or missing status.

### 14.1. Error After Sending Partial Body

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Origin

    C->>O: GET /download
    O-->>C: HTTP/1.1 200 OK + Content-Length: 1000000
    O-->>C: 400000 body bytes
    Note over C,O: Connection reset / unable to transfer more
    Note over C: Saw 200 but body is incomplete
```

In this state, the server cannot simply "change" the already-sent status to `500` as if no bytes went on the wire. The client must detect the incomplete transfer via framing, I/O errors, and application-layer checksums/formats if needed.

### 14.2. Connections Can Drop Even Without Connection: close

A peer can crash, networks can drop packets, NAT/firewalls can drop state, TLS handshakes/connections can fail, or servers can close idle connections. Thus `Connection: close` is an **explicit signal**, not the only way a connection ends and not a mechanism preventing transport failures.

## 15. Retrying After Close: Method Semantics Matter More Than the Socket

A severe mistake is automatically retrying an order-creation operation simply because the connection closed:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order origin
    participant D as Database

    C->>G: POST /v1/orders
    G->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: Succeeded
    Note over C,G: Response has not reached client; connection lost
    O-->>G: 201 Created + Location
    Note over C: Outcome uncertain, should not retry blindly
```

**Connection closure conditions** do not by themselves answer "did the origin process the request?". When a response is lost, the request might have:

- **Failed to be sent** to the peer.
- **Been partially sent** and rejected.
- **Been fully received**, with the origin currently processing it.
- **Committed**, while the response was lost on the way back.

### 15.1. Distinguishing Retries by Method

| Method | Basic Semantics | Retry Notes After Connection Error |
| --- | --- | --- |
| `GET` | Safe and idempotent | Can consider retrying on transient errors, with attempt limits and deadline |
| `HEAD` | Safe and idempotent | Similar to GET in many scenarios |
| `PUT` | Idempotent per intended effect | Must ensure endpoint/side effects are implemented properly |
| `DELETE` | Idempotent per intended effect | First and subsequent responses may differ |
| `POST` | Not idempotent by default | Needs an idempotency key or dedicated reconciliation |
| `PATCH` | Not idempotent by default | Depends on patch semantics, preconditions, and contract |

HTTP libraries may automatically retry **certain connection errors** per default/configured policies. The application remains responsible for **business safety**, total timeouts, backoff/jitter, and avoiding simultaneous retries across multiple layers.

### 15.2. Idempotency Keys Only Help If the Server Supports Them

An order-creation request may use:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: create-order-req-001

{"productId":42,"quantity":1}
```

If the API commits to an idempotency mechanism, the server must store/retrieve key state, verify parameters, ensure duplicate orders are not created for the same valid operation, and return results per contract. **Sending the `Idempotency-Key` header from the client alone does not automatically guarantee exactly-once execution.**

When a client does not receive `201`, use the API's lookup key/endpoint per contract instead of concluding "socket closed means the order wasn't created".

## 16. Java HttpClient: Observing Status/Headers, Not Guessing Reuse

Java 17+ provides `java.net.http.HttpClient`. The following example uses **one reusable client object** to perform two HTTP/1.1 GETs. The local endpoint only exists if you run a matching API at `http://127.0.0.1:8080`.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class Http11CloseDemo {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    private static void fetch(String path)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8080" + path))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        // ofString() receives the entire body before send() completes.
        HttpResponse<String> response =
            CLIENT.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Path: " + path);
        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Connection header: " +
            response.headers().firstValue("Connection").orElse("(none)"));
        System.out.println("Body: " + response.body());
    }

    public static void main(String[] args) throws Exception {
        fetch("/v1/products/42");
        fetch("/v1/products/43");
    }
}
```

Analysis points:

1. **Reusing `HttpClient`** lets the library manage a connection pool rather than creating a new client object each time.
2. `Version.HTTP_1_1` selects HTTP/1.1 on the corresponding Java client hop; it does not tell you the HTTP version between proxy → origin.
3. `BodyHandlers.ofString()` consumes the entire body before `send()` completes per standard API, letting the library know the request finished so it can manage the connection.
4. If the server sends `Connection: close`, the HTTP client must not reuse that connection for the next request.
5. If the `Connection` header is absent, there is **no guarantee** the actual connection will be reused; the peer can close due to timeout or policy.
6. `response.version()` and `statusCode()` **are not connection IDs**; use HTTP stack logs or authorized packet captures to verify real socket reuse.
7. JDK's `HttpClient` restricts applications from manually setting certain hop-by-hop fields like `Connection` via the request builder. **Do not try enabling internal properties to bypass restrictions just to test close**; use `curl` or a controllable test server/proxy instead.

For transport errors, `send()` may throw `IOException` or a specific exception subtype such as timeout; in that case there is not necessarily an `HttpResponse`. You cannot infer from the exception that the origin did not execute the request.

## 17. Practicing with curl: Forcing Close and Observing Connections

The following commands assume you have a local HTTP/1.1 endpoint at `127.0.0.1:8080`. If no endpoint exists, you will get a connection error, **not an HTTP keep-alive test result**.

### 17.1. Observing Reuse with Two URLs in One Process

```bash
curl --verbose --http1.1 \
  http://127.0.0.1:8080/v1/products/42 \
  http://127.0.0.1:8080/v1/products/43
```

Depending on `curl` version and how the server responds, output may show:

- One TCP connection created.
- First response having complete framing with no close requested.
- A message such as **"Re-using existing connection"** or matching connection ID.
- If the server proactively closes, the second request may create a new connection.

**Two separate `curl` runs in two processes** usually do not share a connection pool; therefore, to verify reuse, pass two URLs in the **same command**.

### 17.2. Proactively Requesting Connection: close

```bash
curl --verbose --http1.1 \
  --header 'Connection: close' \
  http://127.0.0.1:8080/v1/products/42 \
  http://127.0.0.1:8080/v1/products/43
```

In this test, the client asks to close the connection after the response and should not reuse it for the next request on the same connection. Read **verbose connection events** instead of guessing from status codes; a `200` can still end with a normal close.

### 17.3. Viewing Status and Response Headers Separately

```bash
# GET: status + response headers + body
curl --include --http1.1 \
  http://127.0.0.1:8080/v1/products/42

# HEAD: headers only, no response body
curl --head --http1.1 \
  http://127.0.0.1:8080/v1/products/42

# Time limits on the client hop
curl --verbose --http1.1 \
  --connect-timeout 3 --max-time 5 \
  http://127.0.0.1:8080/v1/products/42
```

`--connect-timeout` and `--max-time` are not HTTP `Connection: close` directives. A timeout can cut off a request/body mid-flight; if calling a write API, verify side effects before retrying.

### 17.4. curl's TCP Keepalive Is Not HTTP/1.1 Persistence

**`curl --no-keepalive`** controls **TCP keepalive probes** in the tool's context, **not** the standard way to force HTTP/1.1 to close after each response. To test HTTP close, use `Connection: close` and observe sockets/reuse.

Output from `--verbose` may include `Authorization` headers, cookies, or secrets if present. Do not share raw output containing credentials; redact sensitive data before attaching logs to tickets.

## 18. Nginx: Client and Upstream Keep-Alive Are Two Separate Policies

A reverse proxy can use HTTP/1.1 on both sides while managing connections independently. The following Nginx configuration is illustrative only, **not a complete production setup**:

```nginx
upstream api_backend {
    server 127.0.0.1:8080;
    # Max idle upstream connections kept in the pool per worker.
    keepalive 16;
}

server {
    listen 8081;
    server_name api.internal.example.test;

    # Policy for client -> Nginx connections:
    keepalive_timeout 20s;
    keepalive_requests 1000;

    location /v1/ {
        # Policy for Nginx -> origin connections:
        proxy_pass http://api_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }
}
```

Read the configuration **by the right hop**:

- `keepalive_timeout 20s` in `server` is the idle keep-alive policy for **client → Nginx**, not the total timeout of a business handler.
- `keepalive_requests 1000` limits the number of requests per client-side connection under that setting, **not a promise to serve 1000 requests**.
- `keepalive 16` in `upstream` is the number of **idle upstream connections** cached in the pool per corresponding Nginx processing unit, **not a global limit on active system requests**.
- `proxy_http_version 1.1` uses HTTP/1.1 on the Nginx → backend hop.
- `proxy_set_header Connection "";` avoids passing an inappropriate connection header upstream and enables reuse per policy.
- `proxy_connect_timeout` differs from `proxy_read_timeout`; read timeout is not necessarily a simple absolute deadline for the entire response.
- When upstream returns `Connection: close` or closes TCP, Nginx handles that upstream connection via its mechanism; the downstream connection can stay alive independently.

If Nginx terminates TLS for public HTTPS, certificates, proxy headers/trust boundaries, access logs, buffer/size limits, graceful draining, and upstream security must be configured per architecture. These cannot be inferred from the snippet alone.

## 19. How to Investigate a "Connection Closed" Error

When encountering a connection-closed error, record the **timing**, **hop**, and **how far the request progressed**.

### 19.1. Diagnostic Checklist

1. **URL and endpoint:** is the client connecting to a CDN, LB, or origin? Are host/port correct?
2. **Was an HTTP response received?** Did you get status, response headers, and full body per framing?
3. **Was connection close announced beforehand?** Was `Connection: close` in that hop's request/response?
4. **How did the transport close?** Normal TCP FIN, reset, TLS closure, or timeout? Check appropriate logs/traces.
5. **Does the response have valid framing?** Full `Content-Length` bytes, proper chunked termination, body/no-body status/method rules?
6. **What state was the connection in?** Idle too long, reached max requests, draining, or picked by pool at an unlucky moment?
7. **Are there proxies in between?** Closing on client ↔ edge can be independent of edge ↔ origin.
8. **Did the origin run business logic?** For `POST`/`PUT`/`DELETE`, check commits, traces, and idempotency.
9. **Are multiple layers retrying?** Retries across client, proxy, and service can generate unexpected extra requests.
10. **HTTP version per hop?** Do not look for `Connection: close` in HTTP/2/3; use version-appropriate closing mechanisms.
11. **Was caching or redirecting involved?** The request might not have reached the origin, or the client might have issued a new request.
12. **Is sensitive data in logs?** Use normalized request/trace IDs; do not attach tokens/cookies to tickets.

### 19.2. A Hypothetical Log Table

| Time | Hop | Event | Interpretation |
| --- | --- | --- | --- |
| `t0` | Client → Edge | `GET /v1/products/42` | Request starts |
| `t1` | Edge → Origin | HTTP/1.1 GET | Origin is called |
| `t2` | Origin → Edge | `200`, full body, `Connection: close` | Origin signals it will close upstream connection |
| `t3` | Edge/Origin | TCP FIN, upstream socket closed | Normal close after response |
| `t4` | Edge → Client | `200` and JSON | Client may still keep using downstream connection |
| `t5` | Client → Edge | Another GET | New client request, not necessarily opening a new TCP socket |

Timestamps are **illustrative**, not real measurements. Having only the client log at `t4` is not enough to tell whether upstream closed due to a close header or idle timeout; origin/proxy hop logs are required.

### 19.3. Should Keep-Alive Timeouts Be Increased to Fix Errors?

Only when evidence shows **idle connections are closing prematurely relative to expectations** and extending lifetime genuinely helps. Increasing timeouts unboundedly can raise open socket counts, file descriptors, memory usage, and complicate draining during deploys. Meanwhile, `504` errors from slow database queries usually require inspecting **upstream request timeouts and business logic**, not increasing idle keep-alive.

The operational goal is **reusing when beneficial, closing cleanly when needed, and recovering safely if the peer already closed**.

## 20. Pitfalls to Avoid

- **"HTTP/1.1 requires sending `Connection: keep-alive` to allow reuse."** False. Persistent connections are the default when eligible.
- **"`Connection: close` means the request failed."** False. A server can return a full `200 OK` body and then close normally.
- **"Seeing `200` guarantees the response body is complete."** False. The body can be truncated after status/headers were sent.
- **"TCP FIN alone proves the body is complete."** False if framing requires byte counts or chunks not yet received.
- **"`Connection: close` logs the client out."** False. User sessions and network connections have separate lifecycles.
- **"`Connection: close` forbids HTTP caches from storing data."** False. Caching is governed by `Cache-Control` and related rules.
- **"Without a close header, the server never closes a connection."** False. Idle timeouts, shutdowns, and network errors can close it.
- **"Closing a connection at a proxy forces the origin to close its upstream connection."** False. Each hop is a separate connection with its own policy.
- **"`Content-Length` is the Java character count."** False. It relates to **byte count** per HTTP framing.
- **"`Transfer-Encoding: chunked` is like gzip."** False. One is framing; the other is content coding.
- **"HTTP/1.1 pipelining allows responses to complete out of order."** False. HTTP/1.1 pipelines must maintain response order.
- **"HTTP/2 receiving `Connection: close` is normal."** False. It is an HTTP/1.x-style field invalid in HTTP/2/3.
- **"`GOAWAY` in HTTP/2 is `503 Service Unavailable`."** False. GOAWAY is a protocol signal managing streams/connections, not an HTTP response status.
- **"`curl --no-keepalive` disables HTTP/1.1 keep-alive."** False. It relates to TCP keepalive probes.
- **"Connection close after `POST` proves the server did not write data."** False. The origin may commit before the response is lost.
- **"`502`/`504` are TCP close packets."** False. They are HTTP gateway statuses when a corresponding response exists.
- **"Extending all keep-alive timeouts fixes all network errors."** False. You must distinguish connect, idle, read, request deadline, and root cause.
- **"One connection ID corresponds to one user or one request."** False. Proxy pooling and independent sessions make the relationship more complex.

## 21. Self-Check Scenarios

**Scenario A.** A client sends `GET /v1/products/42 HTTP/1.1` without `Connection: keep-alive`; the server returns `200` with complete `Content-Length` and no `Connection: close`. *Can* the connection be reused? Is it guaranteed?

**Scenario B.** A server returns `HTTP/1.1 200 OK`, `Content-Length: 11`, `Connection: close`, and body `{"ok":true}`. When is the HTTP response complete? From when may no further requests be sent on the socket?

**Scenario C.** A client sends `Connection: close` in a GET request. Can the client send a second GET on the same connection while waiting for the first final response?

**Scenario D.** A server omits `Content-Length` and `Transfer-Encoding` for a response whose body is delimited by closing the connection. Why is it hard to tell a complete response from one truncated mid-transfer?

**Scenario E.** A `HEAD` response has `Content-Length: 400` and `Connection: close`. Must the client read 400 body bytes before considering the response complete?

**Scenario F.** A client receives `200` and 400,000 bytes of a body declared with `Content-Length: 1000000` and then hits RST. Can this be considered a complete HTTP response?

**Scenario G.** A browser sends `Connection: close` to a reverse proxy, but the proxy keeps its upstream connection to the origin in the pool. Is this a violation?

**Scenario H.** A client uses HTTP/2 to a CDN; the CDN uses HTTP/1.1 to the origin and receives `Connection: close`. Can the CDN keep the HTTP/2 connection with the browser? Should it forward the raw close header onto HTTP/2?

**Scenario I.** A server closes an idle connection right as an HTTP client picks it from the pool for a new request. Why can a connection reset happen? May any `POST` be retried?

**Scenario J.** A `POST /v1/orders` operation committed, but the client never received the response due to a lost connection. What information must be reconciled before resending?

**Scenario K.** An API returns `308 Location: /v2/products/42` and `Connection: close`. How many HTTP requests occur if the client follows the redirect? Can the connection be reused?

**Scenario L.** After deploying a new application version, an LB begins draining an old instance. Why can returning `Connection: close` in some final responses help, and why is it insufficient to drain all connections?

**Scenario M.** A GET request hits the browser cache, sending no network request. Can `Connection: close` in an old response be used to prove the browser opened/closed a new connection for this request?

**Scenario N.** In Nginx, are `keepalive_timeout 20s` and `proxy_read_timeout 10s` two ways of expressing the same limit?

**Scenario O.** A user logs out of an application while a TCP connection remains open. How should a subsequent request carrying the revoked cookie be handled? Must the socket be closed to enforce logout?

### Suggested Answers

1. **A:** It can be reused due to HTTP/1.1 persistent-by-default behavior and complete framing. Not guaranteed, as server/client may close due to timeout, shutdown, or another policy.
2. **B:** After exactly 11 body bytes, the response is complete. Because of `Connection: close`, the connection must not be used for a subsequent request; transport closes after the message per applicable rules.
3. **C:** No. After sending `Connection: close` in a request, the client must not send additional HTTP requests on that connection.
4. **D:** When EOF itself marks the end of the body, missing bytes from an error and genuine end-of-body can be indistinguishable without extra verification data.
5. **E:** No. A `HEAD` response carries no body; `Content-Length` can describe the corresponding GET representation.
6. **F:** No. The body is short of the declared framing, so the response is incomplete even though the client saw `200`.
7. **G:** Not necessarily. `Connection` is hop-by-hop; downstream and upstream are two distinct connections managed by the proxy.
8. **H:** It can keep the HTTP/2 connection with the browser. Do not forward `Connection: close` as an ordinary header because it is invalid in HTTP/2.
9. **I:** This may be a race where the client reused the connection just as the peer closed it. Retrying depends on the error, whether bytes were sent, and idempotency; never retry POSTs unconditionally.
10. **J:** Use request/trace IDs, order/transaction state, idempotency keys, origin/gateway logs, and reconciliation endpoints per API contract.
11. **K:** If the client follows the redirect, that is **two HTTP requests**. The connection marked close cannot be reused; the new request requires an eligible connection.
12. **L:** The header signals stopping reuse after the response, aiding retirement of old connections. However, the LB must also stop sending new traffic and manage idle/in-flight requests, timeouts, and graceful shutdown.
13. **M:** No. The browser cache can serve entirely locally with no network request or new connection.
14. **N:** No. One manages client-side idle keep-alive, while the other manages upstream read wait time per Nginx semantics.
15. **O:** The server must reject the revoked credential/session per policy (typically `401` on authenticated endpoints). Closing TCP does not replace server-side revocation.

---

**Remember:** `Connection: close` is an **HTTP/1.1 hop-by-hop signal** to stop reusing the **current connection**, not an error HTTP status, a no-cache directive, or a logout command. A request can return a complete `200` and close TCP normally; conversely, a socket reset mid-body can leave a response incomplete. To read connection-closing lifecycles accurately, check **framing (Content-Length/chunked/no-body), which side initiated close, FIN/RST/TLS, idle timeouts, connection pools, and each proxy hop**. For failures after sending write requests, **never retry unconditionally before verifying side effects and idempotency**.
