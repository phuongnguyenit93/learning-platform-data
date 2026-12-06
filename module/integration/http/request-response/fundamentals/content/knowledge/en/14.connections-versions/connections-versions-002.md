# Persistent Connections and Connection Reuse in HTTP/1.1

When an application calls `GET /v1/products/42` and then calls `GET /v1/products/43`, must the client open **two TCP connections**? With **HTTP/1.1**, the answer is **not necessarily**: the client can send both requests over **the same persistent connection**, provided both sides still permit reuse and the preceding message has been processed enough to determine its end boundary.

Connection reuse is a major improvement in HTTP/1.1. It reduces the number of TCP connections (and TLS handshakes for HTTPS) that must be established, helping lower latency and use resources more efficiently. However, a **persistent connection is not a login session**, does not imply **HTTP caching**, and is not **multiplexing** like HTTP/2. Without a solid grasp of message boundaries, timeouts, proxies, and retries, connection reuse can even make failures harder to observe.

This lesson in the **Connections and Versions** chapter progresses from a concrete request–response to HTTP/1.1 connection mechanics, then hands-on examples with `curl`, Java `HttpClient`, and reverse proxy configuration. The goal is to accurately read **URL, method, status code, headers, body, and connection** when multiple requests travel over the same socket.

## 1. Distinguishing Three Entities: Request, Connection, and Session

Before discussing keep-alive, separate three levels:

| Entity | Nature | Lifecycle | Example |
| --- | --- | --- | --- |
| **HTTP request–response** | A logical transaction concerning a resource and operation | From sending the request until the response completes or errors | `GET /v1/products/42` → `200 OK` |
| **TCP/TLS connection** | Byte transport channel between two peers of one hop | From establishment until close/reset/timeout | Client ↔ gateway over HTTPS |
| **User session** | Application context linking requests | Bound to cookie/token/session store; can outlast many connections | Logged-in user via `sid` |

These are **many-to-one or many-to-many** relationships, with no default one-to-one mapping:

- **One HTTP/1.1 connection** can carry **multiple sequential request–response exchanges**.
- **One logical request–response** can traverse **multiple connections** across client → proxy → origin hops.
- **One login session** can be used across many requests over different connections.
- **One connection from a reverse proxy to an origin** can sequentially forward requests from **multiple users**, so a socket cannot be treated as user identity.

```mermaid
flowchart TB
    S["User session\nCookie or access token"] --> R1["Request 1: GET /v1/me"]
    S --> R2["Request 2: GET /v1/orders"]
    S --> R3["Request 3: POST /v1/orders"]
    R1 --> C1["HTTP/1.1 connection A"]
    R2 --> C1
    R3 --> C2["HTTP/1.1 connection B"]
    C1 --> E["HTTPS endpoint"]
    C2 --> E
```

This diagram only illustrates possibility: which request uses which connection is decided by the client HTTP stack, connection pool, and runtime conditions, **not by session rules**.

## 2. Why Does HTTP Need Persistent Connections?

### 2.1. Cost of Opening a New Connection

During a typical HTTPS call to an origin, a client may have to:

1. Resolve the hostname if no suitable result/connection is cached.
2. Establish a TCP connection (involving handshake, affected by RTT).
3. Establish TLS for encryption and server authentication, unless security/connection state is reused by design.
4. Send the HTTP request and wait for the HTTP response.
5. Release or retain the connection depending on HTTP version, policy, timeouts, and reusability.

If **every request opens a new TCP/TLS connection**, the application pays extra network round trips, CPU, and socket resources. With many requests to the same endpoint, the overhead can be substantial, especially when client–server latency is high.

### 2.2. Before and After Reuse

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as HTTP server

    Note over C,S: No reuse: two connections
    C->>S: TCP/TLS #1 established
    C->>S: GET /products/42
    S-->>C: 200 OK + body
    Note over C,S: Close connection #1
    C->>S: TCP/TLS #2 established
    C->>S: GET /products/43
    S-->>C: 200 OK + body
    Note over C,S: Close connection #2
```

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 client
    participant S as HTTP/1.1 server

    Note over C,S: One TCP/TLS connection
    C->>S: GET /products/42
    S-->>C: 200 OK + complete body
    Note over C,S: Connection remains open
    C->>S: GET /products/43
    S-->>C: 200 OK + complete body
    Note over C,S: Server or client may close later
```

These two diagrams compare **hop connection costs** only. They do not say the two responses are identical, that the origin skips permission checks, or that every GET must re-query the database. HTTP caching is a separate mechanism that can prevent the second request from going over the network at all.

## 3. From HTTP/1.0 to HTTP/1.1: The Default Changes

### 3.1. Traditional HTTP/1.0 Usage

A simple request:

```http
GET /v1/products/42 HTTP/1.0
Accept: application/json

```

In the basic HTTP/1.0 model, the server usually **closes the TCP connection after completing the response**. Keep-alive extensions exist in HTTP/1.0 implementations, so one should not claim all HTTP/1.0 forbids reuse. However, **persistent-by-default** is not HTTP/1.0's baseline model.

### 3.2. HTTP/1.1 Keeps Connections Open by Default

An HTTP/1.1 request:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Assumed response with body `{"id":42}` (9 ASCII bytes):

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9

{"id":42}
```

In HTTP/1.1, **persistent connections are the default** when there is no close directive and message framing allows exact boundary detection. After reading all 9 bytes of the response body above, the client can send another request on that very same connection.

There is no need to add `Connection: keep-alive` to **every** HTTP/1.1 request. This header sometimes appears due to tooling or historical compatibility, but by itself it **does not force the server to keep the connection open forever**.

### 3.3. Comparison Table

| Comparison Point | Basic HTTP/1.0 | HTTP/1.1 |
| --- | --- | --- |
| Common connection policy | Close after each response | **Persistent by default**, when conditions are met |
| `Host` header | May appear but not a baseline protocol requirement like HTTP/1.1 | Required for HTTP/1.1 requests per protocol rules |
| Message framing | May rely on closing the connection to mark end of body where applicable | `Content-Length`, `Transfer-Encoding: chunked`, and body/no-body rules delimit messages |
| Keep-alive support | Available via extensions/compatibility in some systems | Baseline protocol model |
| Standard multiplexing like HTTP/2 | No | No |
| Pipelining mechanism | Not a widespread deployment characteristic | Pipelining mechanism exists but is bound by response order |

**Key takeaway:** In HTTP/1.1, the question is not "was `Connection: keep-alive` sent?" but "**is the connection still active, do both sides permit keeping it, and has the response boundary been determined accurately?**"

## 4. Lifecycle of a Persistent HTTP/1.1 Connection

A typical lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Disconnected
    Disconnected --> Open: TCP/TLS established
    Open --> Exchanging: Send HTTP/1.1 request
    Exchanging --> Idle: Complete response received, no close requested
    Idle --> Exchanging: New request, connection still valid
    Idle --> Closed: Idle timeout / explicit close
    Exchanging --> Closed: Connection: close / EOF / transport error
    Exchanging --> Closed: Not reusable due to framing/upgrade/tunnel
    Closed --> [*]
```

**Explanation:**

1. **Establishment:** the client has a TCP connection, plus a secure TLS session if HTTPS is used on that hop.
2. **Exchange:** a request–response is sent and completes; the application receives `200`, `404`, or another status.
3. **Idle:** the connection stays open while currently unused. It may sit in a connection pool.
4. **Reuse:** the client sends the next request over that connection, **if the peer has not closed it and protocol state permits**.
5. **Close:** one side sends a close directive, idle timeout expires, a network error occurs, request count limit is reached, server shuts down, or another cause occurs.
6. **Reopen when needed:** a later request can be sent over a different connection. From the business API's perspective, this is still a normal new request with standard semantics.

Not every connection closure is an error. A server has the right to proactively close a connection after completing a response, even when the client wishes to reuse it; a well-behaved HTTP client must handle this normally.

## 5. Decisive Condition: Knowing Where a Response Ends

HTTP/1.1 transmits multiple messages over **a continuous TCP byte stream**. TCP has no built-in "message" boundary: one `read()` call can return part of the headers, multiple chunks, or data from multiple sends. So the next request does not bleed into the previous body, each side must **accurately determine HTTP message boundaries**.

### 5.1. Content-Length: Counting Body Bytes

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
```

The body `{"ok":true}` consists of **11 ASCII bytes**. Once all 11 bytes are read, the client knows the response is finished without waiting for the server to close TCP. It can begin the next request on the persistent connection.

Things to remember:

- `Content-Length` counts **bytes** of the message body per applicable framing, not visible character count.
- With UTF-8 Vietnamese text, the byte count is usually larger than the number of code points; applications must not measure a Java String length and assume it equals byte count.
- If a proxy or application modifies the body, length metadata must be updated validly; an incorrect value can cause hangs, truncation, misinterpretation into the next message, or security risks.
- For responses using content coding such as gzip, understand that **body bytes on the wire** correspond to the encoded representation, not the uncompressed JSON.

HTTP libraries/frameworks usually manage `Content-Length` automatically. Do not manually write this field unless you are certain of serialization and framing behavior.

### 5.2. Transfer-Encoding: chunked

When the total response length is not known upfront, HTTP/1.1 can use **chunked transfer coding**:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked

5
Hello
6
 World
0

```

On the wire, chunk sizes and delimiters are encoded per rules (line endings use CRLF). In the example: chunk `5` contains `Hello`, chunk `6` contains ` World`, and chunk `0` marks the end of chunks; optional trailer fields may follow before the message ends.

Once the final chunk is read properly, the client knows the response has ended **even while the TCP connection stays open**. The HTTP library layer typically **decodes this framing** before passing the representation body to application code.

`Transfer-Encoding: chunked` is not data compression. It is **different from** `Content-Encoding: gzip` or `br`, which govern how the representation body is encoded.

### 5.3. Responses Without a Body

You cannot apply a naive algorithm of "read up to Content-Length and wait for a body" to every status/method. Certain cases are defined by rule to **carry no response body**, including:

- All **`1xx`** (informational) responses.
- **`204 No Content`** and **`304 Not Modified`**.
- Responses to **`HEAD`** requests: headers may describe the corresponding representation, but no body is transmitted.
- **`2xx` responses to `CONNECT`** establishing a tunnel: the connection switches to tunnel mode afterward, **not** an ordinary HTTP response body.

Additionally, `101 Switching Protocols` changes the protocol on the connection upon a successful upgrade; you can no longer assume that connection remains a regular persistent HTTP/1.1 request–response channel.

### 5.4. When Boundaries Depend on Closing the Connection

In some valid HTTP/1.x cases, the response body is delimited by the **server closing the connection**. This determines the end of the body, but the connection **cannot continue serving subsequent requests**, because closing the transport is the end signal.

Diagram:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP/1.1 server
    C->>S: GET /streamed-content
    S-->>C: Response headers + close-delimited body
    Note over S,C: Close connection to signal end of response
    Note over C: Cannot reuse the closed connection
```

For request/responses requiring connection reuse, use proper framing and let the HTTP stack handle it. Do not use **waiting for TCP EOF** as a general way to read responses, because on a persistent connection **EOF may not arrive until the idle timeout**.

### 5.5. Inconsistent Framing Is a Real Risk

Messages with conflicting `Content-Length` and `Transfer-Encoding` headers, invalid framing headers, or differing parser interpretations across proxies and origins can lead to:

- Clients hanging indefinitely thinking the body is incomplete.
- Proxies treating part of a body as a new request.
- Request smuggling/desynchronization when intermediaries disagree on message boundary rules.

Implementers must not intentionally send HTTP/1.1 requests with both `Content-Length` and `Transfer-Encoding` for "better compatibility"; senders must obey framing rules and **must not send both arbitrarily**. Prefer up-to-date HTTP libraries, normalize hop-by-hop fields at proxies, and enforce header/body limits.

## 6. The Real Role of Connection: keep-alive and Connection: close

### 6.1. HTTP/1.1 Does Not Require Sending keep-alive

A typical request:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

If framing allows and there is no close directive, the connection can stay open after the response. HTTP/1.1 is **persistent by default**.

Some clients/servers may still send:

```http
Connection: keep-alive
```

This is a historical/compatibility connection signal, **not a "guaranteed reuse toggle"**. The server can still close due to idle timeout, request limit, overload, or failure.

### 6.2. Connection: close

A client can ask the server to close after the response with:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: close

```

A server can also announce its intent to close:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: close

{"ok":true}
```

Upon seeing `Connection: close` in a response, the client must not send further requests over that connection. It can finish reading the complete body and then close/observe the connection closing. Closing after returning a successful response **is not automatically an HTTP error**.

### 6.3. Is the Keep-Alive Header a Guarantee?

In some implementations, you may see:

```http
Connection: keep-alive
Keep-Alive: timeout=30, max=100
```

`Keep-Alive` provides **hint/limit information** in environments that support it; these parameters must not be treated as a contract guaranteed to be followed strictly by every server. Interpretation and support depend on the product and the peers on that hop.

Specifically:

- `timeout=30` does not mean a single HTTP request is allowed to run for 30 seconds; **idle keep-alive timeout** and **request processing timeout** are different.
- `max=100` does not guarantee every connection will serve 100 requests; it can close earlier.
- Server or proxy policies may **not advertise** actual limits in response headers.

### 6.4. Connection Is a Hop-by-Hop Header

`Connection` applies only to the **current connection** between two peers. If a request passes through a reverse proxy, it is not an end-to-end command forcing the origin to maintain a connection with the browser.

For instance, a client might send `Connection: close` to a CDN; the CDN can still reuse its **own upstream connections** to the gateway/origin according to its policy. A proxy must process connection-specific fields per protocol rules, including fields listed in `Connection`, rather than forwarding them verbatim.

Do not use `Connection` to smuggle business metadata or user identifiers.

## 7. Reuse Does Not Mean Pipelining, and Even Less Multiplexing

Three concepts often lumped together:

| Mechanism | Request sending pattern | Response rule | Common in HTTP/1.1? |
| --- | --- | --- | --- |
| **Sequential reuse** | Send request 2 **after** response 1 is complete | Response 1 then response 2 | **Yes** |
| **Pipelining** | Send request 2 before response 1 finishes returning | Responses must return **in request order** on the connection | Mechanism exists, but client/browser adoption is limited |
| **Multiplexing** | Multiple independent streams progress interleaved | Can complete out of request order | **No** in HTTP/1.1; present in HTTP/2/3 |

### 7.1. Sequential Reuse

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 client
    participant S as Server
    C->>S: GET /fast
    S-->>C: 200 + complete body
    C->>S: GET /next
    S-->>C: 200 + complete body
```

The connection stays open across two requests, but the two responses **never** overlap.

### 7.2. HTTP/1.1 Pipelining

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 client
    participant S as Server
    C->>S: GET /slow
    C->>S: GET /fast (pipelined)
    Note over S: Responses must follow request order
    S-->>C: 200 for /slow
    S-->>C: 200 for /fast
```

Even if the server finishes processing `/fast` first, the `/fast` response on the same connection cannot jump ahead of `/slow`. This is **head-of-line blocking** caused by response ordering in HTTP/1.1 pipelining.

In practice, many HTTP clients **do not use pipelining**, opting instead for sequential reuse or opening multiple connections for concurrency. Do not assume "having keep-alive means two requests automatically run in parallel on the same connection".

### 7.3. Compared with HTTP/2 and HTTP/3

- **HTTP/2:** uses binary frames, multiple HTTP streams on one TCP connection, and can interleave response frames.
- **HTTP/3:** uses QUIC streams over UDP, supporting multiplexing and avoiding a class of inter-stream head-of-line blocking caused by ordered TCP byte recovery.
- **HTTP/1.1:** sends textual/HTTP/1.1-framed messages without standard stream multiplexing.

Nonetheless, both HTTP/2 and HTTP/3 preserve **HTTP semantics** such as `GET`, `POST`, `200`, `404`, `Cache-Control`, and `ETag`. Versions change transport, not authorization, transactions, or business retry policies.

## 8. Connection Pooling: How Do Libraries Reuse Connections?

A **connection pool** is a set of connections managed by an HTTP client, gateway, or runtime to avoid repeatedly creating new ones.

An HTTP client can:

1. Receive a call to `https://api.example.test/v1/products/42`.
2. Check if the pool has a suitable and still-usable connection to that endpoint.
3. If so, reuse it; otherwise, open a new TCP/TLS connection.
4. Send the request and read the response according to protocol/framing.
5. Return the connection to the pool when possible, or discard it if the response is incomplete, closed, or errored.

```mermaid
flowchart TD
    R["Application requests GET"] --> P{"Pool has matching connection?"}
    P -->|"Yes"| V{"Connection still valid?"}
    V -->|"Yes"| USE["Send HTTP/1.1 request"]
    V -->|"No"| OPEN["Create new connection"]
    P -->|"No"| OPEN
    OPEN --> USE
    USE --> RESP{"Response complete?"}
    RESP -->|"Yes, connection reusable"| IDLE["Return connection to pool"]
    RESP -->|"No or closed/error"| DISC["Discard from pool"]
```

This is a conceptual model. Real HTTP clients may implement connection limits, queueing, coalescing policies, proxy tunneling, eviction, idle socket checks, and other optimizations.

### 8.1. "Same Hostname" Is Not Enough to Guarantee the Same Connection

Reusability also depends on:

- **Scheme, host, port**, and endpoint address per library policy.
- **Proxy configuration:** direct requests and requests via a forward proxy may belong to different pools/hops.
- **TLS:** certificates, SNI, trust policies, and secure connection properties.
- **Server/peer state:** connection alive, no `Connection: close`, idle timeout not expired, valid framing.
- **Concurrency limits:** an HTTP/1.1 connection usually serves one in-flight response via sequential reuse; concurrent requests may require multiple connections.
- **Connection policy:** the client may close or open new ones for safety, max age, configuration, or endpoint balancing.

If DNS for the same host changes its IP, existing connections may remain connected to the old endpoint until closed by policy; DNS TTL **is not a command to immediately close all existing connections**.

### 8.2. A Pool Is Not a Content Cache

A connection pool holds **reusable transport channels**, whereas an HTTP cache holds **received representations**.

| Situation | New network HTTP request? | Can reuse TCP/TLS connection? |
| --- | --- | --- |
| Fresh browser/CDN cache HIT | At that layer, may send **no** new request to origin | No new upstream connection needed for this turn |
| Cache MISS | Sends request to next hop | May use an existing connection |
| Revalidate with `If-None-Match` | Sends conditional HTTP request | May reuse old connection; response may be `304` |
| Two consecutive uncached GETs | Two logical requests | Can run sequentially on one HTTP/1.1 connection |
| Two independent POSTs | Two requests and potentially two side effects | Can share a connection while business logic stays independent |

**Serving a response from cache** and **reusing a connection** are two independent optimizations. Do not conclude "`200` from cache" solely from a log message saying "Re-using existing connection".

## 9. Idle Timeouts, Connection Limits, and the Close–Send Race

A persistent connection does not stay open forever.

### 9.1. Different Timeouts

| Limit Type | Starts/Ends Where | Typical Impact |
| --- | --- | --- |
| **TCP connect timeout** | While client/proxy attempts to establish a new connection | Fails to reach endpoint within limit |
| **TLS handshake timeout** | While establishing TLS | Fails to establish secure channel |
| **HTTP request timeout / deadline** | Over the request lifecycle per client/runtime | Cancels, errors, or returns appropriate status |
| **Read/write timeout** | Waiting for I/O progress per library semantics | Disconnects or times out during exchange |
| **Keep-alive idle timeout** | While connection sits **idle** between requests | Server/client/proxy closes unused connection |
| **Maximum requests per connection** | Number of requests allowed on one connection | Closes after a threshold per policy |
| **Connection lifetime** | Maximum age of a connection | Rotates/retires connections periodically even if healthy |

**Idle timeout is not request timeout.** Allowing a connection to sit idle for 30 seconds does not mean a 30-second request execution is valid; conversely, a fast request does not guarantee the connection will remain open for 30 seconds afterward.

### 9.2. Idle Close Race

A common scenario:

1. The client keeps a connection in the pool after a response.
2. The server closes the connection due to idle timeout.
3. Around the same time, the client picks that connection to send a new request.
4. The client may hit EOF, connection reset, or an I/O error.

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 client pool
    participant S as Server
    Note over C,S: Previous response completed
    Note over C,S: Connection is idle
    S-->>C: Close TCP due to idle timeout
    Note over C: Pool may not notice in time
    C->>S: Attempt new GET on old connection
    Note over C,S: May encounter EOF / connection reset
    Note over C: Library may open another connection per policy
```

**Do not assume this is automatically a business bug.** Whether the library may retry the request depends on policy and when the failure occurred. If the new request is a payment `POST`, it must not be resent unconditionally when it is **unknown whether the server already received and processed it**.

### 9.3. Connection State on Both Sides Can Drift Out of Sync

TCP provides no guarantee that "the client always knows immediately when the peer just closed" before attempting the next I/O. Load balancers, NAT, firewalls, or intermediary networks can also invalidate a connection without notifying the application.

Operational mitigations include:

- Aligning idle timeouts and pool eviction between client and upstream.
- Managing max connection age, max requests per connection, readiness, and graceful shutdown.
- Controlling bounded retries for recoverable errors.
- Monitoring socket errors, upstream connection resets, and reuse ratios.
- Not confusing OS **TCP keepalive probes** with **HTTP/1.1 persistent connections**: they are different mechanisms and do not replace HTTP framing rules.

## 10. HTTP/1.1 and Proxies: Each Hop Has Its Own Connection

Suppose a request follows this path:

```mermaid
flowchart LR
    C["Mobile client"] -->|"HTTPS, HTTP/1.1"| E["CDN / Edge"]
    E -->|"HTTP/1.1 upstream"| G["API gateway"]
    G -->|"HTTP/1.1 pool"| O["Origin service"]
```

These are **three connection hops that can be reused independently**. The client may close its connection to the edge, while the edge maintains upstream connections to the gateway; the gateway may pool connections to the origin across requests from many different clients.

### 10.1. One Request Traversing Multiple TCP Connections

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge reverse proxy
    participant O as Origin
    Note over C,E: Connection A
    Note over E,O: Connection B (pooled separately)
    C->>E: GET /v1/products/42
    E->>O: Forward GET over connection B
    O-->>E: 200 OK + body
    E-->>C: 200 OK + body
    Note over C,E: Connection A may close
    Note over E,O: Connection B may still be reused
```

Therefore:

- `Connection: close` on the **client → edge hop** does not automatically require **edge → origin** to close as well.
- `Connection: keep-alive` on a public response does not prove upstream uses a single connection.
- The origin sees the gateway's IP/port, not necessarily the browser's.
- An upstream connection to the origin can serve multiple users sequentially; authentication/authorization must rely on **per-request credentials/context**, not connection ID.

### 10.2. Per-Hop TLS Termination

The client may use HTTPS to the CDN, and then the CDN opens HTTPS or plain HTTP to the origin. Persistent connections are managed on a **specific hop**; the TLS session to the edge does not automatically extend to the origin.

If a forward proxy uses `CONNECT` to create an HTTPS tunnel, the tunnel has its own lifecycle: the proxy forwards raw TLS bytes without seeing the HTTP inside unless it performs TLS inspection. A CONNECT tunnel carrying opaque data is **not** a normal HTTP/1.1 connection where the proxy can split inner `GET` requests without decrypting TLS.

### 10.3. Hop-by-Hop Fields Across Proxies

HTTP/1.1 has fields specific to the current connection, notably `Connection` and the fields listed within it. Intermediaries must process them per hop-by-hop rules, **not forward them verbatim as end-to-end business metadata**.

When a proxy translates HTTP/1.1 to HTTP/2 or HTTP/3, it must also follow the newer version's header/framing rules. For example, **do not send `Connection: keep-alive` or `Transfer-Encoding: chunked` as ordinary HTTP/2/3 headers**.

## 11. Load Balancing and Keep-Alive: Request Distribution Is Not Always Uniform

With an **L4 load balancer**, backend selection typically happens per connection/flow. If a client keeps a TCP connection open for a long time, **many HTTP/1.1 requests** on that connection may keep hitting the same backend, even though round-robin distributes **new connections**.

```mermaid
flowchart LR
    C["Client with long-lived TCP connection"] --> LB["L4 load balancer"]
    LB --> A["Backend A"]
    LB -.-> B["Backend B"]
    LB -.-> D["Backend C"]
```

Dashed arrows in the diagram represent the other backends, **not** three requests sent to every backend. When balancing per HTTP request is needed, an L7 proxy/load balancer can make request-level decisions, though it may still apply affinity, upstream connection reuse, and its own policies.

### 11.1. Impact of Long-Lived Connections

- Balancing by **connection count** may poorly reflect true load when individual requests vary in duration and cost.
- When adding a new backend, **existing connections do not automatically migrate to the new backend**.
- When draining an instance, the system must stop sending new requests per policy and let in-flight requests finish where possible; then close idle connections or terminate per limits.
- Just because a client sends "keep-alive" does not mean an LB must keep using an unhealthy backend.

### 11.2. Do Not Bind a Login Session to One Socket

If a server stores user sessions solely in one instance's memory, a subsequent request routed to another replica can lose application state. The right fix belongs to a **shared session store**, token mechanisms, or properly designed sticky sessions, **not merely trying to keep a TCP connection open**.

Sticky sessions also do not equal persistent connections: an LB can maintain affinity across **multiple connections** via cookies or other configured keys.

## 12. Retrying After Errors on a Reused Connection

Retrying is hardest when a connection drops after a request starts sending.

### 12.1. Distinguishing Two Moments

**Case A — definitely not yet transmitted to the server:** the client can open another connection and execute the request if policy permits. However, concluding "definitely not sent" requires reliable signals from the HTTP stack; looking only at a generic exception may be insufficient.

**Case B — unknown whether the server received the request:** the client sent part or all of the bytes, then hit a reset/timeout before receiving a response. In that case, the server may **have already performed side effects**.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order origin
    participant D as Database
    C->>G: POST /v1/orders
    G->>O: Forward POST
    O->>D: Write order and COMMIT
    D-->>O: Succeeded
    Note over C,G: Connection closed/reset before response
    O-->>G: 201 Created + Location
    Note over C: Response/side effect uncertain
```

Failure **does not** automatically mean "order not created". Re-sending `POST` without an idempotency contract can create a second order.

### 12.2. Method Semantics Determine Retry Safety

| Method | Retry-related semantics |
| --- | --- |
| `GET` | Safe, idempotent per HTTP semantics; usually suitable for retry on transient errors, with limits/backoff |
| `HEAD` | Safe/idempotent, usually similar to GET for retry policy |
| `PUT` | Idempotent per method semantics, though the system must still implement and observe side effects correctly |
| `DELETE` | Idempotent in intended effect, though first/subsequent responses may differ |
| `POST` | Not idempotent by default; needs an explicit contract for safe replay |
| `PATCH` | Not idempotent by default; depends on how the patch and update conditions are defined |

For critical write operations, use **idempotency keys**, versions/preconditions, status lookup, or API-defined reconciliation workflows. An `Idempotency-Key` header is only effective if the server **actually implements key validation and result storage**.

### 12.3. Multi-Layer Retries Can Amplify Load

If the client, gateway, and origin each retry three times on the same downstream error, request volume can multiply rapidly across layers. You must define:

- Which layer is responsible for retries.
- Which error types are retryable and which methods are safe.
- Retry count limits, total deadline, and backoff/jitter.
- Handling `Retry-After` on applicable statuses when provided.
- How to verify the business outcome if the response is lost.

**Persistent connections improve transmission cost**; they do not promise "exactly-once processing" and do not solve idempotency.

## 13. Caching, Redirects, and Content Negotiation Still Work by HTTP Semantics

### 13.1. Cache HIT Does Not Mean TCP Reuse

Suppose the origin returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product42-v7"

{"id":42}
```

If the browser HTTP cache hits, the next request may **not go out over the network**. If the cache is stale and sends a conditional GET:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product42-v7"

```

The server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "product42-v7"
Cache-Control: public, max-age=60

```

`304` **has no body**. The cache uses its stored representation. That conditional request might use an existing TCP connection **or open a new one**; caching and connection reuse do not constrain each other.

### 13.2. Redirects Create New HTTP Requests

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/products/42
Content-Length: 0

```

After this response, the client **may make a new request** to `Location`. If it shares the same scheme/host/port and the connection remains suitable, the client **can reuse** the connection; if redirected to another host, a different connection may be needed. Do not infer from a redirect that the server must close TCP, nor infer from "TCP was reused" that it is still **the same logical request**.

With `307`/`308`, a client following redirects must preserve method/body. `303` usually leads to `GET` (except `HEAD`). `301`/`302` have historical behaviors with some POST requests; check the policy when enabling auto-follow in an HTTP client.

### 13.3. Content Negotiation

A client may send:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi
Accept-Encoding: gzip, br

```

The origin can produce a Vietnamese PDF or return `406 Not Acceptable` if no representation meets the conditions. The `Vary` header helps HTTP caches distinguish representations by relevant request headers. `Content-Encoding` describes body compression, distinct from `Transfer-Encoding: chunked` used to frame HTTP/1.1 messages, and **distinct from TLS** encrypting the connection.

These semantics **do not change** merely because the second request uses an existing TCP connection.

## 14. Java 17 HttpClient: Reusing the Same Client Object

In Java, the practical way to enable reuse is to **create one `HttpClient` and reuse it**, rather than continually creating a new client for every request. The following pattern uses Java 17+, `java.net.http.HttpClient`, focusing on HTTP/1.1.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class Http11PersistentDemo {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    private static void get(String path)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080" + path))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        // send() reads the complete body via BodyHandlers.ofString().
        HttpResponse<String> response = CLIENT.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Path: " + path);
        System.out.println("Version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Body: " + response.body());
    }

    public static void main(String[] args) throws Exception {
        get("/v1/products/42");
        get("/v1/products/43");
    }
}
```

**Points to understand:**

1. **The same `HttpClient`** can manage a connection pool and enable reuse of eligible connections.
2. `Version.HTTP_1_1` is used to focus on HTTP/1.1 mechanics; this is not a way to change the HTTP version used by upstream proxies.
3. `CLIENT.send()` with `BodyHandlers.ofString()` receives the body as a string; the sample code finishes receiving the response before sending the next request.
4. **You cannot conclude with certainty that the two requests used the same TCP connection from the code snippet alone.** Server, client, HTTP headers, and network conditions could cause the old connection to close and the client to open a new one.
5. Each request has its own timeout; a pooled connection can persist between two calls or close due to an idle timeout.
6. `response.version()` tells you the version the Java client communicated with, **not a connection ID or proof of connection reuse**.
7. A local API must actually be running; `/v1/products/42` and `/v1/products/43` are just example endpoint paths.

### 14.1. Business Applications Do Not Need to Manipulate TCP Sockets Directly

Business code can simply call a client method such as `getProduct(42)`. The HTTP library itself handles sockets, framing, connections, and I/O errors. Applications should manage client lifecycle per environment, deadlines, statuses, and retry policies; do not hand-craft raw HTTP/1.1 strings to optimize keep-alive.

If multiple threads call the client concurrently, the HTTP library may **create multiple connections** or apply an appropriate concurrency policy; do not assume all concurrent calls share one HTTP/1.1 connection.

## 15. Using curl to Observe Reuse Instead of Guessing from Headers

To observe HTTP/1.1 connection reuse with `curl`, pass **multiple URLs in the same curl invocation** to the same endpoint and read the verbose output.

### 15.1. Local Example

Suppose an HTTP/1.1 server is running at `http://127.0.0.1:8080`:

```bash
curl --verbose --http1.1 \
  http://127.0.0.1:8080/v1/products/42 \
  http://127.0.0.1:8080/v1/products/43
```

Signs `curl` may print (depending on version/build and actual response):

- A connection is opened to `127.0.0.1:8080`.
- After the first response, the tool keeps the connection for the next request.
- A line similar to **"Re-using existing connection"** or an unchanged connection ID.
- If the server returns `Connection: close` or closes early, `curl` opens a new connection and verbose logs show it.

Two **separate curl processes** normally do not share a TCP connection pool. Therefore, running `curl` twice in two terminal invocations **is not a valid test** for verifying reuse within one client instance.

### 15.2. Observing Connection: close

```bash
curl --verbose --http1.1 \
  --header 'Connection: close' \
  http://127.0.0.1:8080/v1/products/42 \
  http://127.0.0.1:8080/v1/products/43
```

When the client requests closing the connection per HTTP/1.1, you should not expect the same connection to be used for the next request. Still, rely on verbose output rather than just looking at headers; some servers may close for other reasons in both runs.

**Important note:** `curl`'s `--no-keepalive` flag relates to **TCP keepalive probes**, **not the standard switch to disable HTTP/1.1 persistent connections**. To observe HTTP-level differences, use the `Connection: close` header or appropriate tool connection options.

### 15.3. Reading Timings Carefully

A tool like curl can output:

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'connect=%{time_connect} starttransfer=%{time_starttransfer} total=%{time_total}\n' \
  --http1.1 http://127.0.0.1:8080/v1/products/42
```

- `time_connect` relates to when the TCP connection finished establishing as measured by the tool.
- `time_starttransfer` relates to time until the first byte of the response.
- `time_total` is the total request duration measured by curl.

A very small or zero value on a single run **does not prove connection reuse**, especially on localhost and due to rounding. Combine **verbose connection events**, server access logs, and multiple samples instead of inferring from one number.

### 15.4. Observing Response Framing

```bash
curl --include --http1.1 \
  http://127.0.0.1:8080/v1/products/42

curl --head --http1.1 \
  http://127.0.0.1:8080/v1/products/42
```

Check `Content-Length` or `Transfer-Encoding` if the server sends them. `HEAD` carries no response body, even though `Content-Length` may describe the length of the corresponding `GET` representation. Never treat `HEAD` as having a body and wait for that byte count.

`curl --head` sends a HEAD request; the real endpoint needs to support it or behave appropriately. Do not share raw wire output containing tokens/cookies publicly; `--verbose` can expose sensitive information.

## 16. Nginx Reverse Proxy Example: Two Independent Connection Sides

Suppose Nginx sits in front of an HTTP backend server `127.0.0.1:8080`, receiving HTTP/1.1 on port `8081` and forwarding upstream. Illustrative example:

```nginx
upstream product_backend {
    server 127.0.0.1:8080;
    keepalive 16;
}

server {
    listen 8081;
    server_name api.internal.example.test;

    # Idle keep-alive limits for Nginx's client-facing connections.
    keepalive_timeout 30s;
    keepalive_requests 1000;

    location /v1/products/ {
        proxy_pass http://product_backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }
}
```

Read each setting accurately:

1. `upstream product_backend` defines an internal backend. `keepalive 16` configures caching **up to that many idle upstream connections per worker per Nginx's mechanism**, not "at most 16 active requests" system-wide.
2. `proxy_http_version 1.1` makes Nginx use HTTP/1.1 on the **Nginx → backend hop**.
3. `proxy_set_header Connection "";` avoids passing an unnecessary `Connection` field upstream, allowing the upstream connection to remain open per policy and backend capability.
4. `keepalive_timeout 30s` inside the server block is the idle keep-alive policy on the **client → Nginx** side. It is not the maximum time the backend has to process a request.
5. `keepalive_requests 1000` limits the maximum requests per client-side connection in this example config; **it does not guarantee every connection reaches 1000**.
6. `proxy_connect_timeout` governs establishing the upstream connection; `proxy_read_timeout` is the wait period for upstream read progress per Nginx semantics, **not a simple absolute deadline for every request**.
7. `Host $host` in this example is a configuration choice; production must ensure the upstream expects the right authority and control Host/forwarded headers at trust boundaries.

For specific products and versions, read official documentation for default values and limits, especially regarding TLS, connection draining, upstream health checks, or multiple workers.

### 16.1. Two Independent Pools

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx reverse proxy
    participant O as Origin

    Note over C,N: Downstream connection A
    Note over N,O: Upstream connection B
    C->>N: GET /v1/products/42
    N->>O: GET /v1/products/42 over B
    O-->>N: 200 + body
    N-->>C: 200 + body
    Note over C,N: A may close due to idle
    Note over N,O: B may remain in the upstream keepalive pool
    Note over N,O: B may also close independently per origin policy
```

**Takeaway:** A client's `Connection: close` does not automatically ask the origin to close connection B; Nginx must handle connection-specific fields according to proxy rules and its pools.

## 17. Diagnosing Common Keep-Alive Issues

| Symptom | Possible Cause | Evidence to Look For |
| --- | --- | --- |
| First request succeeds, later request occasionally hits `connection reset` | Server/proxy closed idle connection right as client reused it | Client pool logs, FIN/RST, idle timeouts on both sides |
| Every request opens a new TCP/TLS connection | Client not reusing object/pool, server sends `Connection: close`, non-reusable response/framing | Verbose connect events, response headers, server config |
| Client hangs forever after a short body | Wrong message framing or client waiting for EOF on a persistent connection | `Content-Length`, chunked delimiters, packet/parser logs |
| Client gets `unexpected EOF` before receiving full body | Peer closed mid-body or wrong body length | Framing, timeouts, proxy logs |
| Proxy holds many upstream connections despite few requests | Pool size, idle timeout, per-worker pools, multiple targets, or affinity | Active/idle connection metrics, per-upstream logs |
| Connections to old instance persist after deploy | Inadequate graceful drain/connection lifetime | LB config, active connection metrics, rollout timing |
| Server returns `502 Bad Gateway` | Failed to connect or receive valid upstream response | Gateway connect/error logs and origin logs |
| Server returns `504 Gateway Timeout` | Gateway waited too long for upstream | Upstream read timeout, origin latency, DB spans |
| Client sees only timeout, no HTTP status | Transport error or client deadline before response | Client logs, request ID, server transaction |
| POST processed twice | Unsafe retry after connection error | Idempotency records, per-request traces, record creation logic |

### 17.1. Distinguishing Status Codes from Transport Errors

- `502 Bad Gateway` and `504 Gateway Timeout` are **HTTP responses** when a gateway generates/forwards those codes under given conditions.
- TCP resets, TLS errors, and client-side socket timeouts may have **no HTTP status**.
- `408 Request Timeout` is an HTTP status generated by the server when it does not receive a complete request under matching conditions, **not the same as** a client-side timeout.
- Receiving `200 OK` completely does not tell you whether the server keeps the connection open afterward.
- `401 Unauthorized` or `404 Not Found` **do not automatically force closing the TCP connection**, unless framing or another policy requires it.

When an error occurs **after response headers have already been sent**, the server cannot always change the already-transmitted status to `500`. A streaming response can be cut mid-body while the client has already seen status `200`.

### 17.2. Hop-by-Hop Investigation Approach

1. **Client:** request ID, URL/method, whether a connection was reused, socket open time, and I/O errors.
2. **DNS/TLS:** were there pre-HTTP errors? If so, you cannot infer an HTTP status.
3. **CDN/gateway:** on which hop was the connection closed/kept, cache HIT/MISS, upstream status, and connect/read timeouts.
4. **Origin HTTP runtime:** was the request parsed/routed, is response body framing valid, how many active/idle connections exist.
5. **Business service:** what did the endpoint do, did it commit data or call downstream services, latency, and retry behavior.
6. **Response path:** was the full response body delivered back to the client, or closed by proxy/transport.
7. **Finally:** adjust timeouts, pool size, request limits, connection draining, or retry policy at **the layer backed by evidence**, rather than raising every timeout to the same number.

### 17.3. Observing Without Exposing Sensitive Information

To correlate component logs, use a request/trace ID validated across trust boundaries. `X-Request-ID` or `traceparent` serve correlation; they are **not** credentials. Do not log `Authorization`, session cookies, passwords, or personal data just to verify reuse.

A connection ID usually has meaning **within a single hop only**, especially across proxies. A request ID can follow a request across multiple hops; **do not use a remote IP/port as a unique identifier for a user or request**.

## 18. Common Misconceptions

- **"Every HTTP request must open a TCP connection."** False. HTTP/1.1 has persistent connections by default and supports reuse.
- **"With `Connection: keep-alive`, the server must keep the socket open forever."** False. Either peer may close due to timeout, policy, shutdown, or error.
- **"No `Connection: keep-alive` means HTTP/1.1 closes after the response."** False. Persistent is the default when eligible.
- **"`Connection: close` is an error HTTP status."** False. It is a connection lifecycle directive.
- **"Reading the full JSON response always guarantees the connection is reusable."** You also need valid framing and the peer not closing; close-delimited/upgrade/tunnel responses follow separate rules.
- **"`Content-Length` is the number of UTF-8 characters."** False. It relates to the byte count of the HTTP message body per applicable framing.
- **"`Transfer-Encoding: chunked` is gzip."** False. Chunked is HTTP/1.1 framing; gzip is content coding.
- **"HTTP/1.1 keep-alive lets multiple requests run concurrently on one stream."** False. Sequential reuse is not multiplexing; pipelining enforces ordering.
- **"Pipelining is HTTP/2."** False. HTTP/2 allows interleaved streams, while pipelined HTTP/1.1 returns responses in request order.
- **"A connection pool is an HTTP cache."** False. Pools hold sockets; caches hold representations.
- **"Idle timeout equals request timeout."** False. One measures idle gaps; the other applies while processing/waiting on a request.
- **"TCP keepalive probes and HTTP keep-alive are the same setting."** False. They belong to two different layers.
- **"`Connection: close` from a browser forces the origin to close its socket through a proxy."** False. Connection-specific fields apply only to the current hop.
- **"One upstream socket is one user session."** False. A gateway can reuse the same socket for multiple users.
- **"Clients can retry any POST when idle keep-alive resets."** False. The server may have already executed the operation; idempotency/reconciliation is required.
- **"HTTP/3 is just HTTP/1.1 with longer keep-alive."** False. HTTP/3 uses QUIC transport and different streams/framing.
- **"Cache HIT means the server reused a connection."** False. Caching can avoid creating a new request to the origin altogether.
- **"Status `504` proves the origin never received the request."** False. It indicates a gateway timeout, without establishing exact upstream processing state.

## 19. Self-Check Scenarios

**Scenario A.** A client sends two consecutive `GET` requests to the same host over HTTP/1.1; the server returns the first response with a valid `Content-Length` and no `Connection: close`. *Can* the client reuse the TCP connection? Is it *guaranteed*?

**Scenario B.** A `200` response has `Content-Length: 11` and body `{"ok":true}`. Why does the client not need to wait for TCP close to know the response has ended?

**Scenario C.** A server returns a response using `Transfer-Encoding: chunked`, sends the final chunk `0`, and keeps the connection open. Up to where must the client read to finish the body?

**Scenario D.** A client sends `HEAD /v1/products/42`, and the response includes a `Content-Length` describing the corresponding representation. Should the client wait for that many body bytes before sending another request?

**Scenario E.** `curl --verbose` shows the connection was reused for two GETs, yet both return different JSON. Is this a connection reuse bug?

**Scenario F.** An HTTP/1.1 client pipelines `GET /slow` followed by `GET /fast`. `/fast` finishes processing first. Can the server return `/fast`'s response first on the same connection?

**Scenario G.** Nginx has connection A to the browser and connection B to the origin. The browser sends `Connection: close`. Must the origin also close connection B at the same time?

**Scenario H.** A pool reuses an idle connection, but the server just closed it due to idle timeout. The new request hits `connection reset`. Is this definitely a business logic bug? May all POSTs be retried?

**Scenario I.** A client calls `POST /v1/orders` over a reused connection; the origin commits the order, and the response is lost. The client sees only a timeout. What must be checked before resending?

**Scenario J.** A browser gets a cache HIT for `GET /v1/products/42`, sending no network request. Can one say the browser "reused the HTTP/1.1 connection to the origin" for this request?

**Scenario K.** An L4 load balancer assigns backends per connection. A client holds a long-lived HTTP/1.1 connection and sends 20 sequential GETs. Must the GETs go to multiple backends?

**Scenario L.** A gateway uses HTTP/2 toward the client and HTTP/1.1 toward the origin. Should a `Connection: keep-alive` header from the HTTP/1.1 hop appear verbatim in HTTP/2?

**Scenario M.** Java code uses the same `HttpClient` for two requests and observes `response.version() == HTTP_1_1`. Does that prove connection reuse? How should it be observed?

**Scenario N.** Is `curl --no-keepalive` the standard way to force HTTP/1.1 to close after each response? What mechanism should be used to test HTTP-level closing specifically?

### Suggested Answers

1. **A:** It can reuse when the connection remains alive, both sides permit it, and framing is complete. **Not guaranteed**, because the peer may close early or the pool may pick another connection.
2. **B:** `Content-Length: 11` specifies the exact number of body bytes to read; after 11 bytes, the response has ended according to framing.
3. **C:** Read and decode chunks per the rules up to chunk size `0` and any valid trailer/message terminator; there is **no** need to wait for TCP EOF.
4. **D:** No. A `HEAD` response carries no body; the header can describe the size of the corresponding GET representation.
5. **E:** No. Two independent HTTP requests can receive different data over the same connection; socket reuse is not a response cache.
6. **F:** No. HTTP/1.1 pipelining preserves response order, causing HOL when the first request is slow.
7. **G:** No. A and B are two independent connections; the proxy handles `Connection` at the hop scope.
8. **H:** This may be a transport-level idle-close race. Retries depend on method, whether bytes were already sent, and idempotency contracts; do not retry POST unconditionally.
9. **I:** Check the idempotency key, order/transaction status, and traces; a client timeout does not prove the commit did not happen.
10. **J:** No. A browser cache HIT can be served directly without sending an HTTP request over the network.
11. **K:** No. An L4 LB may pin the entire TCP connection to one backend; all 20 requests on that connection may hit the same target.
12. **L:** No. HTTP/2 has its own connection/header rules; HTTP/1.1 hop-by-hop `Connection` must be processed/removed.
13. **M:** Not yet. `response.version()` only reports the HTTP version on the Java client hop. Client connection logs, verbose traces, or endpoint network/server logs are needed to prove reuse.
14. **N:** No. `--no-keepalive` relates to TCP keepalive probes. To test HTTP-level close, send `Connection: close` in the request and observe connection events.

---

**Remember:** **HTTP/1.1 allows persistent TCP/TLS connections and reuse by default**, enabling sequential request–response exchanges without reopening a socket every time. For safe reuse, both sides must know **where the response ends** (via `Content-Length`, chunked framing, or no-body rules), the connection must stay active, and neither side may have requested closure. `Connection: close`, idle timeouts, connection pooling, proxies, and retries all shape this lifecycle. **Reusing a connection is not multiplexing, not caching, and not a login session**; when a response is lost, verify side effects and idempotency before resending the request.
