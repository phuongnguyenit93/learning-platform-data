# Reusing Connections for Subsequent Requests

An application can call the same API hundreds of times per minute. If every HTTP request resolved DNS, opened a new connection, set up TLS, and only then sent data, substantial time and resources would be wasted. **Connection reuse** allows subsequent requests to reuse an established communication channel — provided that channel is still alive and matches the destination, protocol, and security policies.

This lesson belongs to the **Request Lifecycle** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. The goal is to understand the full HTTP request–response journey across URL, method, status, headers, body, HTTP version, and connection; specifically how clients and servers **keep, select, reuse, and close connections** after a response. We will also examine how caching, redirects, content negotiation, proxies, and transport errors affect connection reuse decisions.

After this lesson, you should be able to explain:

- Why **one HTTP request does not necessarily correspond to one TCP/QUIC connection**.
- The differences between **HTTP/1.1 persistent connections**, **HTTP/2 multiplexing**, and **HTTP/3 QUIC streams**.
- How clients manage a **connection pool**, select connections by origin, proxy, and security, and when reuse is disallowed.
- Why **reading the full response body** is especially critical in HTTP/1.1, and how **canceling/resetting a stream** differs from closing an entire connection in HTTP/2/3.
- How to recognize **idle timeouts, stale connections, GOAWAY, FIN/RST**, concurrency limits, and retry risks after network errors.
- How to practice observing connection reuse using `curl`, Java `HttpClient`, and logs/metrics.

## 1. Distinguishing requests, streams, connections, and security sessions

First, separate four levels:

| Concept | Meaning | Reusable across multiple requests? |
| --- | --- | --- |
| **HTTP request–response exchange** | One request and corresponding response in HTTP semantics. | The exchange itself is a single interaction. |
| **HTTP/2 or HTTP/3 stream** | Logical stream carrying a request and response message within a connection. | A request stream usually corresponds to one exchange; a connection has many streams. |
| **TCP connection / QUIC connection** | Stateful transport channel between endpoints. | Yes, while alive and eligible. |
| **TLS session/handshake** | Security and endpoint authentication mechanism (TLS over TCP or integrated in QUIC). | One secure connection can carry many requests; session resumption is a separate mechanism. |

Consider three calls:

```text
GET https://api.example.com/v1/products
GET https://api.example.com/v1/orders
GET https://api.example.com/v1/profile
```

A client can create **one** TCP/TLS connection and transmit all three exchanges over HTTP/1.1 **sequentially**; or use **one** HTTP/2/TLS connection with three active streams **concurrently**; or use one HTTP/3/QUIC connection with three QUIC request streams.

```mermaid
flowchart TD
    A["Application needs a new HTTP request"] --> B{"Eligible connection in pool?"}
    B -- "Yes" --> C{"Connection alive and has capacity?"}
    C -- "Yes" --> D["Assign request to suitable connection / stream"]
    C -- "No" --> E["Create or wait for another connection"]
    B -- "No" --> E
    E --> F["Select address / transport / TLS and HTTP version"]
    F --> G["New connection ready"]
    G --> D
    D --> H["Send request / receive response"]
    H --> I{"Can connection be retained?"}
    I -- "Yes" --> J["Return to pool / ready for new streams"]
    I -- "No" --> K["Close or evict from pool"]
```

A **new connection** may require DNS, TCP handshake, and TLS handshake for HTTP/1.1/2 over HTTPS/TCP, or a QUIC/TLS handshake for HTTP/3. A **new request** does not automatically need those steps if a matching connection already exists.

An **HTTP client object** in code is also not a single TCP socket. It typically manages multiple connections, multiple origins, active/idle connections, and its own policies.

### 1.1. What is an origin in reuse decisions?

The logical origin of an HTTP(S) URL is the **scheme + host + port** tuple after normalization per URL rules.

| URL | Logical origin |
| --- | --- |
| `https://api.example.com/orders` | `https://api.example.com:443` |
| `https://api.example.com/products` | Same origin as above, different path. |
| `https://api.example.com:8443/orders` | **Different origin** due to port. |
| `http://api.example.com/orders` | **Different origin** due to scheme. |
| `https://static.example.com/data` | **Different origin** due to hostname. |

**Same origin** is a strong signal that a connection can be reused, **not an absolute guarantee**: the connection might have closed, hit stream limits, been evicted by policy, or need a different TLS/proxy config. **Different origins** usually require different connections, though HTTP/2/HTTP/3 may perform **connection coalescing** across certain origins under strict conditions; see later sections.

Path, query, and fragment do not create different origins. Fragments are not sent in requests; method and body also do not inherently force the client to open a new connection.

## 2. Why does connection reuse improve performance?

Imagine a network with roughly 80 ms RTT where the client currently has no open connection to the origin:

```text
First request over HTTPS/TCP:
  DNS (if needed) → TCP handshake → TLS handshake/ALPN → request → response

Subsequent request with connection reuse:
  assigned to existing TCP/TLS connection → request → response
```

For a **new** connection, a typical TCP handshake adds roughly one RTT before sending application data; a full TLS handshake typically adds round trips depending on TLS version and implementation. For HTTP/3, QUIC integrates TLS 1.3 into the QUIC handshake yet still incurs the cost of opening a new connection. Connection reuse avoids repeating those steps for subsequent requests.

Benefits extend beyond RTT:

- **Lower CPU cost:** avoids repeatedly creating and tearing down TCP/QUIC/TLS state; reduces cryptographic handshake work.
- **Lower network overhead:** fewer handshakes, fewer route/flow state setups, and fewer control packets.
- **Less server resource churn:** fewer sockets, file descriptors, memory buffers, and connection setup operations, depending on workload.
- **More stable throughput:** an existing connection can keep utilizing established congestion state instead of constantly restarting slow start.
- **Lower application latency:** sequential/concurrent requests have a chance to travel sooner over a ready connection.

However, **fewer connections is not always better in every scenario**. A standard HTTP/1.1 connection handles only one request awaiting a response at a time; high concurrency may require multiple connections. An HTTP/2/3 connection has stream, flow-control, and congestion limits, so opening additional connections can help in specific deployments — though at a resource cost.

### 2.1. Connection reuse differs from DNS cache, TLS resumption, and HTTP cache

| Mechanism | What is retained? | Benefit | Sends a new HTTP request to the network? |
| --- | --- | --- | --- |
| **DNS cache** | Name resolution result for the permitted duration. | Reduces DNS lookups. | Usually still sends unless there is an HTTP cache hit. |
| **Connection reuse** | Open TCP/TLS or QUIC connection. | Skips new connection/handshake for that request. | **Yes**, if the request is not satisfied by a cache. |
| **TLS session resumption** | State/PSK/ticket to shorten TLS handshake on a new connection. | Cuts TLS cost when a new connection must be opened. | Yes, after the new connection is established. |
| **HTTP response cache** | Response representation and metadata. | May avoid calling the origin while the response remains usable. | **Possibly not**, depending on freshness/validation. |

For instance, an **HTTP cache hit** can return data **using no connection to the origin** for that request. By contrast, **HTTP connection reuse** still sends a new request over a live channel; the server may return `200`, `304`, `404`, or another status per semantics.

### 2.2. Cost math is not arbitrary addition

Tools such as `curl` report `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total`. These are usually **cumulative milestones** from transfer start, not independent durations to add directly. When reusing a connection, several handshake milestones may be 0 or carry tool-specific semantics; compare verbose logs, HTTP version, and reuse indicators before drawing performance conclusions.

## 3. HTTP/1.1: persistent connections and keep-alive

In HTTP/1.1, **persistent connections are used by default**, unless a condition, header, or error forces the connection to close. This is a major change from older HTTP/1.0 behavior where a connection was closed after a single response.

A sequential HTTP/1.1 exchange can look like this:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP/1.1 server
    C->>S: TCP handshake, TLS handshake if HTTPS
    Note over C,S: Same TCP connection
    C->>S: GET /products HTTP/1.1
    S-->>C: 200 OK + response body A (complete)
    C->>S: GET /orders HTTP/1.1
    S-->>C: 200 OK + response body B (complete)
    C->>S: GET /profile HTTP/1.1
    S-->>C: 200 OK + response body C (complete)
    Note over C,S: Then kept idle or closed per policy
```

Three requests/responses **do not require three TCP handshakes** if the connection remains eligible and open. With HTTPS, the client also avoids repeating the TLS handshake on that live connection.

### 3.1. Only messages with clear boundaries can be reused safely

HTTP/1.1 runs over a **TCP byte stream**. If server/client do not know where a response body ends, bytes from the current response can be misread as the start of the next response.

Suppose the server returns:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5

hello
```

Once **5 bytes** have been read, the client knows the response is complete, and in principle the connection can continue being used. For bodies framed with `Transfer-Encoding: chunked`, the client must read the **terminating chunk** and any related trailer fields per framing rules.

Special cases such as responses to `HEAD`, `1xx`, `204`, or `304` **have no message body** per HTTP rules; the client must apply those rules rather than trying to read body bytes to find an end.

**If the response body has not been read to completion, never send another request on the same HTTP/1.1 connection as if the old response ended.** A library may drain the remainder, close the connection, or handle it otherwise. If a streaming client abandons the body without properly releasing/canceling it, the connection may fail to return to the pool.

### 3.2. `Connection: close` and how it differs from HTTP keep-alive

An HTTP/1.1 response may declare:

```http
HTTP/1.1 200 OK
Content-Length: 5
Connection: close

hello
```

`Connection: close` signals that the connection **will not be kept persistent after that exchange**. After reading the full response, the client should not return that socket to the pool for new requests. Similarly, the client can send `Connection: close` in a request to signal it does not want to keep the connection open.

In HTTP/1.1, **you do not need to send `Connection: keep-alive` just to request default persistence**. Some servers may also send `Keep-Alive` indicating timeout/max parameters under implementation conventions; do not treat that as a guarantee the socket will stay alive until the exact advertised mark.

HTTP/1.0 often used `Connection: keep-alive` negotiation to maintain connections, though support and behavior depend on implementations. When dealing with legacy systems, verify the HTTP version and actual response rather than assuming every server behaves like HTTP/1.1.

**Distinguish two similarly named terms:**

- **HTTP keep-alive/persistence:** keeping an **HTTP transport connection** open to serve subsequent requests.
- **TCP keepalive:** optional OS probes that detect dead TCP connections while idle; it **does not govern HTTP request/response framing** and does not ensure a load balancer won't close the connection.

### 3.3. Why might one HTTP/1.1 connection not suffice for concurrency?

On a normal HTTP/1.1 connection, the next request is sent after the previous response has been consumed sufficiently for safe reuse. **HTTP/1.1 pipelining** once allowed sending multiple requests before awaiting responses, but the server had to respond in order, making it prone to HTTP-layer head-of-line blocking, so it is rarely used in modern clients.

Therefore, an HTTP/1.1 connection pool may open **multiple TCP/TLS connections to the same origin** to serve concurrent requests:

```text
HTTP/1.1 connection pool to api.example.com:443
  Connection #1: [request A → response A] [request D → response D]
  Connection #2: [request B → response B]
  Connection #3: [request C → response C] [request E → response E]
```

Opening multiple connections raises concurrency, yet consumes extra sockets, TLS state, and server resources. Clients need sensible pool limits rather than “create a new client/socket per request”.

## 4. HTTP/2: one connection, multiple concurrent streams

With HTTPS/TCP, HTTP/2 is commonly chosen via TLS **ALPN `h2`**. After the handshake, HTTP/2 uses **binary frames and stream IDs** so multiple requests/responses operate concurrently on **one TCP/TLS connection**.

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    Note over C,S: One TCP/TLS connection, ALPN h2
    C->>S: HEADERS: GET /products (stream 1)
    C->>S: HEADERS: GET /orders (stream 3)
    C->>S: HEADERS: GET /profile (stream 5)
    S-->>C: HEADERS + DATA (stream 3)
    S-->>C: HEADERS + DATA (stream 1)
    S-->>C: HEADERS + DATA (stream 5)
    Note over C,S: Responses can complete out of order
```

This is **multiplexing**: frames from multiple streams are interleaved over the same connection. Each stream maintains its own request/response state; **opening a new stream does not open another TCP connection or repeat the TLS handshake**.

### 4.1. One HTTP/2 connection does not have infinite streams

A server can advertise **`SETTINGS_MAX_CONCURRENT_STREAMS`**, limiting how many concurrent streams one side permits. The client must also respect flow control, HTTP/2 protocol state, memory, and application policy.

If too many requests arrive at once, an HTTP client may:

- Wait for a stream slot on the existing connection.
- Open an additional connection if policy/implementation permits.
- Fail with an error when queue/pool/deadline limits are exceeded.

Never turn “HTTP/2 has multiplexing” into “HTTP/2 always uses exactly one connection per origin” or “requests never wait”. TCP still suffers **head-of-line blocking** if a segment is lost, because bytes for the entire HTTP/2 connection must be delivered in order by TCP.

### 4.2. Ending a stream differs from ending a connection

When a response stream receives a valid `END_STREAM`, that exchange is finished; other streams may still be downloading. If the client wants to cancel a download, it can send **`RST_STREAM`** per HTTP/2 rules without closing the whole TCP connection.

`GOAWAY` is an HTTP/2 frame signaling that a peer will not accept certain new streams on the connection; it includes info such as the **last stream ID** so the peer can distinguish requests that may not have been processed. After GOAWAY, the client must stop allocating new streams on the draining connection and can open a replacement connection.

**GOAWAY does not mean every active request failed, nor does it guarantee every request can be retried unconditionally.** You must evaluate processing scope, HTTP method, and observed outcomes.

### 4.3. Origin coalescing in HTTP/2

Normally, clients manage connections per HTTPS origin. However, one HTTP/2 connection **can** be used for requests to multiple origins when the client verifies the connection/endpoint **is authorized to serve each origin** per specification and implementation policy.

For example, a certificate valid for both `api.example.com` and `static.example.com` is **a helpful condition but not sufficient on its own**: authority, route/address, server authenticity, and client coalescing rules all matter. Do not assume two hostnames sharing an IP or certificate always share a TCP socket.

A server receiving a request for an authority it cannot or will not serve on the existing connection may return **`421 Misdirected Request`**. The client may need to pick a different connection, and any retry must follow appropriate safety policies.

## 5. HTTP/3: reusing a QUIC connection

HTTP/3 uses **QUIC over UDP**, TLS 1.3 integrated into QUIC, and ALPN **`h3`**. Once a QUIC connection is established, the client can open **multiple QUIC request streams** for subsequent HTTP exchanges.

```text
HTTP/3 QUIC connection to HTTPS origin
  ├─ Request stream A: HEADERS GET /products → response
  ├─ Request stream B: HEADERS GET /orders   → response
  ├─ Request stream C: HEADERS GET /profile  → response
  └─ Control streams: SETTINGS and protocol metadata
```

QUIC handles flow control, stream numbering, ACKs, and transport packet-loss recovery. QUIC streams have independent byte ordering so they avoid TCP-style cross-stream head-of-line blocking, though they still share congestion control, bandwidth, connection-level limits, and server resources.

### 5.1. How does HTTP/3 keep the connection between requests?

When stream A ends, the QUIC connection **does not have to close**. The client can continue opening stream B while the connection stays alive and within stream limits. In HTTP/3, **FIN** ends a stream's transmission direction, not the entire QUIC connection.

HTTP/3 has `GOAWAY` at the HTTP/3 layer to signal stopping acceptance of a set of new requests per stream ID rules; QUIC also has **`CONNECTION_CLOSE`** at the transport/application layer. Do not equate `GOAWAY` with a single stream's FIN or immediately closing every UDP socket.

### 5.2. Connection migration relates to reuse

QUIC uses **connection IDs** and path validation, enabling a connection to continue after an IP/UDP port change, such as a client switching from Wi-Fi to cellular. This differs from TCP, where changing the endpoint IP/port pair normally invalidates the old connection.

Yet migration **is not guaranteed**: NAT, firewalls, idle timeouts, endpoint policies, path validation, and QUIC transport parameters may force the client to create a new connection. Connection migration **is not an HTTP redirect** — logical URL/origin does not change just because the network path changed.

### 5.3. HTTP/3 fallback is not reusing an HTTP/2 connection

An origin may support both HTTP/2/TCP and HTTP/3/QUIC. Clients discover HTTP/3 via `Alt-Svc`, DNS HTTPS/SVCB records, or configuration. If QUIC fails and the client allows fallback, it may choose HTTP/2 or HTTP/1.1 over **a separate TCP/TLS connection**.

**You cannot take an HTTP/2 TCP/TLS connection and “upgrade it in place” to QUIC/HTTP/3**; they are two distinct transports. The HTTP version is chosen for a connection via protocol mechanisms, not changed mid-connection just because a new request hits the same URL.

## 6. Connection pool: who manages reusable connections?

A **connection pool** is the component managing multiple connections so the client can borrow a suitable channel for the next request. It usually lives inside `HttpClient`, an HTTP library, a browser, or a proxy — not an HTTP header named `Connection-Pool`.

Typical states:

```mermaid
stateDiagram-v2
    [*] --> Connecting: new connection needed
    Connecting --> Active: connect / TLS / ALPN succeeded
    Connecting --> Closed: timeout or handshake error
    Active --> Idle: exchange done, eligible for reuse
    Idle --> Active: matching next request
    Idle --> Draining: idle timeout / max lifetime / server close
    Active --> Draining: GOAWAY / Connection close / policy
    Draining --> Closed: finish remaining exchanges, close transport
    Active --> Closed: connection failure / reset
    Idle --> Closed: stale / RST / abnormal close
    Closed --> [*]
```

This is a **conceptual model**, not a mandatory state API for every HTTP client. In HTTP/2/3, a connection can simultaneously process active streams while still having capacity for new streams; hence distinguishing `Active` and `Idle` in the diagram does not capture full concurrency.

### 6.1. What does the pool check before picking a connection?

When a new request is needed, the client must evaluate **logical target, network path, and security conditions**, not merely whether a socket is open.

| Attribute | Why does it affect connection reuse? |
| --- | --- |
| **Scheme/host/port (origin)** | The connection must be permitted to send requests to the target authority. |
| **HTTP version and transport** | HTTP/1.1/TCP, HTTP/2/TCP, and HTTP/3/QUIC have different framing and setups. |
| **Proxy/tunnel/route** | A connection to a proxy differs from a direct connection; an HTTPS CONNECT tunnel is usually bound to the tunneled target. |
| **TLS identity/policy** | Certificate, SNI, trust store, client certificate/mTLS, and security profile must match. |
| **Target address/routing** | Pools/implementations may key by route, IP, or endpoint info; do not assume all IPs are interchangeable. |
| **Connection health/state** | The socket may have received FIN/RST, QUIC close, GOAWAY, expired idle timeout, or stopped accepting new requests. |
| **Capacity** | An HTTP/1.1 connection is busy; an HTTP/2/3 connection may be out of stream slots or flow-control capacity. |
| **Isolation/privacy rules** | Browsers, multi-tenant clients, or apps may partition pools by network partition, credentials, or policy. |

There is no universal rule that “same hostname always reuses”. For instance, an application using two `HttpClient` instances with **different proxies**, **different client certificates**, or **different trust settings** must not mix their connections arbitrarily.

### 6.2. Sequence of borrowing and returning a connection

A client sending `GET /v1/orders` typically goes through:

1. Determine origin and route; check whether a valid cached response exists.
2. Search for a connection meeting protocol/security/route constraints.
3. If an HTTP/1.1 connection is idle, lend the connection to the request for the duration of the exchange.
4. If HTTP/2/3 has stream capacity, open a new stream on the live connection.
5. If no capacity is available, **wait for a slot or open a new connection** within client limits.
6. Send request, read response per framing, and transition the connection/stream to the appropriate state.
7. If the server closed the connection or an error occurred, **do not return the dead connection to the pool**; use another connection for later requests.

**Response body completion** is especially important. A streaming client that reads headers and forgets the `InputStream` can hold resources and exhaust pool slots, even when status was `200 OK`.

### 6.3. Pool size and concurrency are not the same number

Suppose a pool limits connections to **4** per origin:

- For normal HTTP/1.1, if all 4 are awaiting responses, the fifth request must wait or fail on acquisition timeout.
- For HTTP/2, one connection carries multiple concurrent streams, so 4 connections can serve well over 4 exchanges.
- Same for HTTP/3, subject to QUIC stream limits, flow control, and client policy.

Never pick `maxConnections = concurrent requests` as a universal formula. Tune based on request duration, throughput, concurrency, server limits, origin count, stream limits, and real metrics. Avoid raising connection limits infinitely to “fix” every timeout, which can cause socket exhaustion, TLS overload, NAT/ephemeral port pressure, or resource contention.

### 6.4. One pool per origin or multiple origins sharing one connection?

Normally pools are organized per origin/route. HTTP/2/HTTP/3 **origin coalescing** can allow sharing a connection across origins under strict authentication and authority eligibility conditions, yet it is not a simple default for arbitrary hostnames. Until you verify whether client and server support valid coalescing, design and test assuming **different origins may require separate connections**.

In particular, **`Host` or `:authority`** must reflect the actual request target. If a client sends the wrong authority on a coalesced connection, the server can misroute, reject, or return `421 Misdirected Request`; never “fix” this by disabling TLS hostname verification.

## 7. Lifecycle and ways connections get closed

A connection is not permanent. Servers, proxies, clients, firewalls, NATs, and transport layers all affect its lifetime.

### 7.1. Easily confused timeouts

| Concept | Scope | Possible consequence |
| --- | --- | --- |
| **Connect timeout** | Waiting to open a new TCP or QUIC connection. | Connection not ready; request may fail or try another target. |
| **TLS/QUIC handshake timeout** | Waiting for security/protocol negotiation. | No qualified connection established. |
| **Pool acquisition timeout** | Waiting for a connection/stream slot from the pool. | No capacity in time even if the origin is healthy. |
| **Request/overall deadline** | Total HTTP call budget on the client. | May expire mid-upload or mid-download. |
| **Read/idle timeout** | Waiting for data during an idle gap in an exchange. | May cancel an in-flight download without closing all connections. |
| **Connection idle timeout** | Connection inactive for a configured period. | Client/server/proxy closes an idle connection to free resources. |
| **Connection max lifetime / max age** | Maximum age of a connection even if active. | Connection may enter draining and open a fresh one. |
| **Server keep-alive timeout** | Wait limit for the next request on a persistent connection. | Server may close an idle connection before the client reuses it. |

Names and config options **vary across libraries and servers**; some close only when idle, while others let in-flight requests finish before retiring. Never treat an HTTP `Keep-Alive: timeout=...` header, when present, as an absolute lifetime guarantee across proxies.

### 7.2. FIN, RST, GOAWAY, and QUIC CONNECTION_CLOSE

| Signal | Layer | Meaning for reuse decisions |
| --- | --- | --- |
| **TCP FIN** | TCP | One side orderly closes byte transmission; a closing connection should not be handed to new requests. |
| **TCP RST** | TCP | Connection reset; in-flight requests/responses may fail. |
| **`Connection: close`** | HTTP/1.1 | Do not keep the HTTP/1.1 connection persistent after that exchange. |
| **HTTP/2 `GOAWAY`** | HTTP/2 | Retires connection from receiving new streams per rules; does not mean resetting all active streams. |
| **HTTP/2 `RST_STREAM`** | HTTP/2 stream | Terminates one reset stream; the connection can keep serving other streams. |
| **HTTP/3 `GOAWAY`** | HTTP/3 | Signals stopping new request streams per HTTP/3 rules, enabling graceful shutdown. |
| **QUIC `CONNECTION_CLOSE`** | QUIC | Closes the entire QUIC connection; streams are affected. |
| **QUIC `RESET_STREAM`** | QUIC stream | Aborts one sending side of a stream; does not necessarily close the connection. |

**TCP keepalive probes, HTTP/2 PING, and QUIC PING** are distinct mechanisms for liveness checking or maintaining activity per specific goals and policies. They **do not replace** response framing rules and do not guarantee firewalls/proxies keep connections open.

### 7.3. Stale connections: believed alive but already closed

A classic issue:

```mermaid
sequenceDiagram
    participant C as Client connection pool
    participant N as Proxy / firewall
    participant S as Server
    Note over C,S: Connection #1 is idle after response A
    N--xC: Proxy/server closes idle connection
    Note left of C: Pool does not immediately detect closed state
    C->>N: Client tries sending request B on connection #1
    N--xC: Reset/EOF or write/read error
    Note left of C: Remove dead connection from pool
    C->>S: Open connection #2 if policy allows
    Note over C,S: Retry request B only when semantically safe
```

The diagram is simplified: packet/FIN/RST timing and when the kernel surfaces errors differ. A **stale reuse race** can occur even with pre-send socket checks: between checking and sending, the peer can still close the connection.

Common engineering mitigations include configuring **sensible idle eviction/max connection lifetime**, honoring close/GOAWAY signals, properly consuming response bodies, controlled client-side retries, and reviewing logs/metrics. No `isOpen()` check can ever 100% guarantee a connection stays alive until the next request finishes.

## 8. Reuse, DNS, load balancers, and proxies

### 8.1. DNS changes do not automatically migrate live TCP connections

Suppose `api.example.com` initially resolves to `203.0.113.10`, then DNS switches to `203.0.113.20`. An **open TCP connection** to `203.0.113.10:443` does not automatically switch destination IP just because the DNS record updated.

When reusing that connection, requests can keep hitting the **old backend/edge** as long as the connection remains valid and the server serves the origin. When opening a new connection, the client can pick up the new DNS result per cache, TTL, and address-selection algorithm. This affects rollouts, load balancing, failovers, and draining.

**Do not treat DNS TTL as a mandatory “TCP socket close deadline”**. DNS cache policy and connection lifetime are separate mechanisms. For fast traffic shifting, systems combine pool/lifetime management with load balancers and graceful shutdown rather than just lowering TTL.

### 8.2. Load balancers and per-hop connection persistence

A request through a reverse proxy can involve **two independent connections**:

```text
Client --(TCP/TLS or QUIC)--> Edge --(HTTP/TCP/TLS...)--> Origin app
                  connection A                  connection B
```

The edge can reuse **connection A** with the client while using a separate **connection B pool** to call upstream; lifetime, idle timeout, HTTP version, and TLS config of the two hops can differ. Client-observed connection reuse does not prove the edge reuses upstream connections.

An edge cache hit might **not even send a new request to the app**. During backend scaling, a proxy could keep using an old connection to a drained instance unless proper draining/pool policies are configured.

### 8.3. Forward proxies and CONNECT tunnels

When using a forward proxy, the client may establish a TCP connection **to the proxy**, not directly to the origin.

- For plain HTTP requests through an HTTP proxy, the proxy connection may be reused per proxy/protocol rules, while request-target and routing still depend on the proxy.
- For HTTPS through a common HTTP/1.1 proxy, the client sends **`CONNECT host:port`** to create a tunnel. TLS to the origin then runs **through the tunnel**, and that tunneled connection is usually bound to that target endpoint.
- For HTTP/2/HTTP/3 proxies, multiplexed tunnels/streams may exist; behavior depends on protocol and implementation.

Never assume an open TCP connection to a proxy can be arbitrarily reused as an authenticated TLS tunnel to **any HTTPS origin**. Respect origin boundaries, proxy policies, and authentication.

### 8.4. TLS certificate rotation, client certs, and security boundaries

TLS server identity is checked at connection setup per client policy. Rotating a server certificate or TLS config generally affects **new handshakes**; existing connections can continue for their lifetime per policy. To revoke or rotate active sessions quickly, plan connection draining or specific security policies rather than just swapping certificate files.

With **mTLS**, HTTP client identity may be bound to the TLS connection. Never use a connection established with client certificate A to send a request whose policy requires TLS client identity B. Also keep pools separated if routing via proxies with different trust settings, SNIs, or credentials.

## 9. Conditions for reusing a connection after a response

After receiving a response, the client cannot simply see `HTTP 200` and immediately put the connection back into the pool. It must check **whether the response ended properly**, whether the connection remains eligible, and whether the application canceled it.

### 9.1. Reading the complete response body is a critical gate

An HTTP/1.1 response has:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1000

...1000 content bytes...
```

If the app reads only 200 bytes and drops the `InputStream`, 800 bytes of the **current response** remain on the TCP connection. Handing that connection straight to a new request without handling the remainder will corrupt parser framing. The HTTP client library may:

- Drain the rest to enable reuse.
- Close the connection because the response was not fully consumed.
- Keep the connection busy until the caller reads/closes/cancels the stream.

In **HTTP/2/3**, the client can cancel/reset **a single stream**, and the connection can keep serving other streams. Still, stream lifecycle, flow-control state, and resources must be freed properly. **Not reading the body** can still leak resources or exhaust the pool if not canceled via the API.

```mermaid
flowchart TD
    A["Client received response headers"] --> B{"Does response carry content?"}
    B -- "No per method/status" --> C["Exchange ends per protocol"]
    B -- "Yes" --> D["Read/consume content"]
    D --> E{"Reached end marker and valid framing?"}
    E -- "Yes" --> C
    E -- "No" --> F{"Did caller cancel/close body properly?"}
    F -- "Yes" --> G["Client drains/closes or resets stream"]
    F -- "No" --> H["Resources may remain held"]
    C --> I{"Connection alive and meets policy?"}
    G --> I
    I -- "Yes" --> J["Eligible for reuse"]
    I -- "No" --> K["Close/evict from pool"]
```

Additionally, `HEAD`, `1xx`, `204`, and `304` follow rules **forbidding response content**; do not use `Content-Length` metadata on HEAD/304 to read nonexistent body bytes. In HTTP/2/3, stream termination must still conform to protocol state.

### 9.2. Situations where reuse should not or cannot happen

- Peer sent `Connection: close` in HTTP/1.1, or server started closing the socket at transport.
- Connection is **draining/GOAWAY** and cannot accept new requests/streams.
- Connection is unusable due to TCP RST, QUIC close, timeout, or protocol error.
- Proxy, origin, TLS identity, or client certificate does not match the new request.
- HTTP/1.1 response had unreliable framing or was not properly consumed/canceled.
- Connection exceeded pool max lifetime, idle timeout, stream capacity, or violated isolation policy.
- Client process terminated, pool closed, or connection manager object was released per implementation.

A `4xx` or `5xx` status does not automatically force closing the connection. A `404` or `503` delivered with valid framing **can still** allow connection reuse if no close directive or condition applies. Conversely, a `200` response truncated mid-body **does not** guarantee the connection is safe to reuse.

## 10. Connection reuse does not alter HTTP semantics or retry safety

### 10.1. Method, status, and body do not uniquely dictate reuse

An HTTP client can send `GET`, `POST`, `PUT`, `DELETE` over an eligible connection; choosing a method **does not inherently force** a new TCP connection. `Authorization` and `Cookie` are per-request metadata, whereas the TLS connection holds its own security state; protect identity/tenant boundaries and policies when sharing pools.

`Content-Type`, `Accept`, and `Accept-Encoding` control how the server interprets request content and picks the response representation, **not re-selecting the HTTP version on an existing connection**. Content negotiation can yield `406` or `415`, which are still HTTP responses, not TCP handshake failures.

### 10.2. Redirects and connection reuse

If the server returns:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.example.com/v2/orders
Content-Length: 0

```

The redirect target shares the same origin `https://api.example.com:443`, so the client can reuse an eligible connection after handling the redirect response per policy. If `Location` points to `https://accounts.example.org/login`, the different origin normally requires a different connection; HTTP/2/3 coalescing is a special case only when all conditions are satisfied.

**A redirect issues a new HTTP request**; it does not make an existing connection “morph” into a connection to another host. Method-preservation/conversion rules for `301`/`302`/`303`/`307`/`308` follow redirect semantics, regardless of whether the connection was reused.

### 10.3. Caching can eliminate the need to send a request altogether

A GET with a fresh cached response can be served immediately from browser/CDN/cache without using a connection to the origin. A conditional GET with `If-None-Match` can travel over a reused connection and receive `304 Not Modified`.

Thus:

- **HTTP cache hit:** may have no network request at that hop.
- **Connection reuse:** sends a request over an open connection.
- **`304`:** server/intermediary returned an HTTP response validating the representation; not merely a “socket reuse succeeded” indicator.

In logs, never equate origin request counts with client API call counts if a CDN/proxy/cache sits in front.

### 10.4. Errors on old connections and retry safety

Suppose a client reuses a pooled connection and gets TCP RST while sending a request. Possible scenarios:

1. The peer closed the connection **before** the new request arrived.
2. Part or all of the request reached the server, yet the response was lost or the connection reset.
3. A proxy received and forwarded the request even though the client saw only a transport error.

**Never conclude the server did not process a request solely from a “connection reset” error.**

| Request at error | Safe handling direction |
| --- | --- |
| `GET` or `HEAD` | May retry with appropriate limits/deadlines and backoff on transient errors; check cache and API contract. |
| `PUT` / `DELETE` | Idempotent in intended effect, though still check concurrency/preconditions and prior results. |
| `POST` / `PATCH` | Do not auto-retry if there is risk of duplicate state mutation, unless the API supports mechanisms like an idempotency key. |
| Partially sent large stream upload | Check whether the server supports resume, a status endpoint, and operation semantics. |
| HTTP/2 GOAWAY / HTTP/3 GOAWAY | Identify which streams may remain unprocessed per protocol state, then decide safe retry by method/API. |

Example payment-creation POST:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Payment server
    Note over C,S: Pooled connection reused
    C->>S: POST /payments + Idempotency-Key: pay-42
    S->>S: Transaction may already have committed
    S--xC: Connection reset before response reaches client
    Note left of C: Client unsure whether server processed it
    C->>S: Use another connection, retry same key if API allows
    S-->>C: Recorded transaction result
```

This diagram **assumes the server implements idempotency keys per contract with atomic race handling**. An `Idempotency-Key` header alone does not guarantee “exactly once”. Beyond retries, the client also needs deadlines, request IDs, status lookups, and backoff limits to avoid overloading the server.

### 10.5. Do not confuse connection reuse with a user's HTTP session

**Session cookies**, bearer tokens, and server-side user sessions are application concepts; they can span many HTTP connections. Conversely, one HTTPS connection can carry multiple requests with different headers/cookies when library and policy allow.

Do not use connection identity as the sole proof of user authentication. With mTLS, identity bound to the TLS session directly affects connection eligibility, so pools/connections must be partitioned per security requirements.

## 11. Hands-on with curl: observing a reused connection

**Key point:** two separate `curl` invocations as **separate processes** have separate connection pools, so you will not normally observe reuse between them. To test reuse with curl, pass **multiple URLs in the same invocation** (or use a long-lived HTTP client app) and inspect the verbose output.

`example.com` is a hostname reserved for documentation; servers, HTTP versions, and keep-alive policies vary by environment.

### 11.1. HTTP/1.1: multiple GETs in one curl invocation

**Linux/macOS:**

```bash
curl -v --http1.1 \
  https://example.com/ \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -v --http1.1 https://example.com/ https://example.com/
```

Look in the verbose output for clues like:

- First request opens a new TCP/TLS connection, e.g., `Trying...`, `Connected to...`, TLS/ALPN info.
- After the first response, curl may print `Connection #... to host ... left intact` or an equivalent message.
- On the second request, curl may print `Re-using existing connection` (exact wording depends on version) instead of performing a new TCP/TLS handshake.

**Reuse is not guaranteed:** the server might close the connection, the response might not be reusable, curl/proxy may have specific policies, or route/transport may differ. If curl opens a new connection, examine why instead of assuming a bug.

### 11.2. HTTP/2: multiplexing and reuse can be observed

```bash
curl -v --http2 \
  https://example.com/ \
  https://example.com/
```

This requires HTTP/2 support in both your `curl` build and the endpoint; verify `curl --version` includes `HTTP2` and inspect actual results. **`--http2` does not force the server to support HTTP/2**: HTTPS may still negotiate HTTP/1.1 if that is chosen.

The two URLs above are processed sequentially in simple curl invocations. To test **concurrent multiplexing**, you need a client/setup capable of sending concurrent requests (such as Java `sendAsync`). **Sequential reuse and concurrent multiplexing are not the same test.**

With a curl build and endpoint supporting HTTP/3, you can use `curl -v --http3 ...` to study QUIC connection reuse. `--http3-only` attempts only HTTP/3 where applicable; it does not fall back like `--http3` in supporting curl builds. Always check `curl --version` and actual HTTP version logs instead of guessing from the HTTPS scheme.

### 11.3. Tracking new connections and timing

Some curl versions support `--write-out` variables such as `%{num_connects}`, `%{time_connect}`, `%{time_appconnect}`, `%{time_starttransfer}`, and `%{http_version}`.

Start with a single URL example:

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} version=%{http_version} new_connections=%{num_connects} connect=%{time_connect} total=%{time_total}\n' \
  https://example.com/
```

`num_connects` reports the number of new connections created in the transfer per curl's definition, **not the number of requests processed**, and when proxies or redirects participate, interpret it using the full log. A standalone single GET in a fresh invocation is not a reuse measurement.

### 11.4. Very common confusion with `--no-keepalive`

The option `curl --no-keepalive` controls **TCP keepalive probes**, not a global switch to “disable HTTP/1.1 persistent connection reuse”. Do not cite it as proof that the client opens a new TCP connection for every request.

To test intentionally closing an HTTP/1.1 connection, use a lab endpoint supporting HTTP/1.1 and inspect a request with `Connection: close`; still check actual behavior. **Never inject `Connection: close` into HTTP/2 or HTTP/3**: it is an HTTP/1.1 connection-specific header and is invalid in the same role under h2/h3.

### 11.5. Hands-on checking causes of non-reuse

Repeat tests under isolated conditions and compare:

1. **Same origin:** call two different paths under the same scheme/host/port.
2. **Different port:** replace `https://example.com` with a valid endpoint on the same host but a different port and observe the client opening another connection.
3. **Different hostname:** call two origins and watch how the client picks connections; do not assume coalescing.
4. **Wait idle:** call spaced apart beyond the server/proxy idle limit; closing/timeout behavior depends on specific settings.
5. **With proxy:** record `HTTPS_PROXY`, `HTTP_PROXY`, `NO_PROXY`, or proxy config so you do not confuse proxy connections with origin connections.
6. **H2/H3:** observe protocol support limits on client/server; different protocols do not share the same transport connection.

You do not need heavy load to observe keep-alive. When testing public endpoints, keep request counts small, respect service policies, and exclude sensitive payloads from verbose logs.

## 12. Hands-on Java: using one HttpClient across multiple requests

In Java 11+, `java.net.http.HttpClient` manages connection pooling and reuses connections for eligible requests. The example below creates **one HttpClient** and uses it for **three sequential GETs**.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ConnectionReuseDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .version(HttpClient.Version.HTTP_2)
                .build();

        URI uri = URI.create("https://example.com/");

        for (int i = 1; i <= 3; i++) {
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(uri)
                    .timeout(Duration.ofSeconds(15))
                    .GET()
                    .build();

            long startNanos = System.nanoTime();
            HttpResponse<byte[]> response = client.send(
                    request, HttpResponse.BodyHandlers.ofByteArray());
            long elapsedMillis =
                    (System.nanoTime() - startNanos) / 1_000_000;

            System.out.printf(
                    "request=%d status=%d version=%s bytes=%d ms=%d%n",
                    i,
                    response.statusCode(),
                    response.version(),
                    response.body().length,
                    elapsedMillis);
        }
    }
}
```

**Explanation:**

- **`HttpClient` is created once**, giving it the opportunity to keep connections/config for subsequent requests. Creating a new client per request generally reduces reuse and adds overhead, though exact resource sharing depends on implementation.
- `HttpClient.Version.HTTP_2` is the preferred version in Java HTTP Client; the actual connection may use HTTP/1.1. `response.version()` reveals which version was used for the exchange.
- `BodyHandlers.ofByteArray()` reads the **entire response content** before `send(...)` completes on success; fine for illustrating small bodies. For large responses, use `ofFile()`, `ofInputStream()`, or a suitable subscriber.
- `elapsedMillis` measures the entire application-level call, **not solely TCP/TLS handshake milliseconds**. Server, network, cache, system load, and JVM also affect it.
- Three successful calls **are not enough to prove only one TCP socket was used**. Check connection logs, packet captures, or HTTP client diagnostics in your environment.

**Java `java.net.http.HttpClient` in the Java 11 example offers `HTTP_1_1` and `HTTP_2`, not an equivalent standard HTTP/3/QUIC API via an `HTTP_3` flag.** If an application needs HTTP/3, use an implementation/client with h3 support.

### 12.1. Sending concurrent requests with `sendAsync`

To observe the difference between reuse and multiplexing, use the **same HttpClient** to send two concurrent requests:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

public class ConcurrentHttpDemo {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .build();

        URI uri = URI.create("https://example.com/");
        HttpRequest a = HttpRequest.newBuilder(uri).GET().build();
        HttpRequest b = HttpRequest.newBuilder(uri).GET().build();

        CompletableFuture<HttpResponse<Void>> first =
                client.sendAsync(a, HttpResponse.BodyHandlers.discarding());
        CompletableFuture<HttpResponse<Void>> second =
                client.sendAsync(b, HttpResponse.BodyHandlers.discarding());

        CompletableFuture.allOf(first, second).join();

        System.out.println("A: " + first.join().statusCode()
                + " " + first.join().version());
        System.out.println("B: " + second.join().statusCode()
                + " " + second.join().version());
    }
}
```

`BodyHandlers.discarding()` **consumes and discards response content** per the API, unlike abandoning an unread `InputStream`. If server/client select HTTP/2, the two exchanges **may** multiplex on the same connection. Still, **calling `sendAsync` concurrently does not guarantee a single connection**: check HTTP version, stream capacity, policies, and logs/capture. If h1 is selected, the client may open multiple TCP connections.

### 12.2. Never abandon the response body stream

With `BodyHandlers.ofInputStream()`, Java HTTP Client can return the response object **before the caller finishes reading the body**. For example:

```java
HttpResponse<java.io.InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream input = response.body()) {
    byte[] buffer = new byte[8192];
    while (input.read(buffer) != -1) {
        // Process received bytes
    }
}
```

Assume `client` and `request` are declared in scope. Reading to EOF and closing the stream lets the client manage response lifecycle. If canceling early, close the stream via the API, understanding that for HTTP/1.1 the client may have to **close the socket rather than reuse it**, whereas HTTP/2 can reset just the stream.

Not every `send()` call returning a response has already read the body: **the selected BodyHandler/BodySubscriber determines when the caller sees completion**.

## 13. Observing and diagnosing connection reuse in real systems

When investigating latency or connection failures, do not ask only **“How many milliseconds did the API take?”**. Ask further:

- Did the request use an **existing connection** or open a new one?
- Was the old connection **idle**, **active**, **draining**, or **already dead**?
- Which protocol was selected: HTTP/1.1, HTTP/2, or HTTP/3?
- Did the request wait for a **pool slot** or **stream capacity**?
- Did the failure occur **before sending the request**, **while sending the body**, or **while receiving the response**?
- Was the connection closed by the **client, server, reverse proxy, or a network middlebox**?
- Did a **cache hit or redirect** make origin exchanges differ from application calls?

### 13.1. Useful metrics

Exact metric names depend on libraries, frameworks, and observability tools; the table describes **what needs to be measured**, not mandatory standard names.

| Observation group | Metric/event to track | What it reveals |
| --- | --- | --- |
| Connection lifecycle | New, active, idle, closed counts, connection age | Churn, short-lived connections, socket growth |
| Pool pressure | Requests waiting on pool, acquisition wait, timeouts | Pool too small, abandoned bodies, or slow backend |
| TLS/QUIC setup | New/resumed handshakes, handshake latency/failures | Unavoidable cost when reuse fails |
| HTTP/2/3 | Active streams, stream limits, GOAWAY, resets | Multiplexing, draining, stream capacity exhaustion |
| TCP/QUIC errors | FIN/RST, connection reset, idle timeouts, packet loss | Stale connections, middleboxes, or network issues |
| Response lifecycle | TTFB, download duration, bytes read, truncated bodies | Status arrived yet content incomplete |
| Per-route latency | Method/route template/status/upstream duration | Slowness in business service or reverse proxy |
| Retry behavior | Retry count, reason, idempotency key outcomes | Retry storms, duplicated POST actions |
| HTTP cache/redirect | Cache hits/revalidation, redirect hops | Network requests may not match 1:1 with API calls |

**Representativeness note:** one TCP connection can carry many HTTP/1.1 exchanges over time, one HTTP/2 connection can carry many concurrent streams, and a proxy can hold two independent pools across two hops. Therefore, **connection count** cannot be used as **request count**.

### 13.2. Common troubleshooting table

| Symptom | Causes to examine | Troubleshooting steps |
| --- | --- | --- |
| First request slow, later requests fast | DNS, TCP/TLS/QUIC handshake, connection reuse, JIT, cache | Compare connect/TTFB/total, HTTP version, and handshake logs |
| Every request opens a new TCP connection | New client each time, server closes, proxy policy, unconsumed body, idle limits | Inspect reuse logs, `Connection: close`, pool config |
| First request after long idle gets reset | Stale pooled connection or middlebox timeout | Check FIN/RST, idle timeouts on both ends, retry policy |
| Many concurrent requests wait | Pool/stream limit, too few connections, slow server | Pool-acquisition wait, active streams, server capacity |
| HTTP/2 still opens multiple TCP connections | Stream limits, policy, coalescing, network routing, client implementation | Log protocol and pool config, `SETTINGS_MAX_CONCURRENT_STREAMS` |
| HTTP/3 does not reuse old HTTP/2 connection | Two different transports | Check ALPN `h2`/`h3` and QUIC UDP |
| Redirect causes a new connection | Origin/route/TLS policy changed | Compare scheme, host, port, proxy, and certificates |
| Status `200` yet connection not reused | Body not read to end, server `Connection: close`, timeout | Check framing and body lifecycle |
| `421 Misdirected Request` | HTTP/2 coalescing/authority rejected by server | Check hostname, certificate, authority, and routing |
| DNS changed yet requests still hit old edge | Old connection not closed, load balancer/proxy reuse | Check per-connection remote IP and draining |

### 13.3. Security considerations when optimizing pools

While performance matters, never compromise security boundaries:

- Do not disable TLS certificate verification to ease origin coalescing.
- Do not reuse tenant A's TLS client certificate for a request requiring TLS client identity B.
- Do not treat a request's `Cookie` or bearer token as state automatically shared with the next request.
- Do not mix connections from mismatched proxies or trust profiles.
- Do not let untrusted servers/proxies control `Forwarded`/`X-Forwarded-Host` as security authority.
- Do not allow unbounded connections/streams or retries; enforce resource limits to prevent self-inflicted overload.

## 14. Case study: three requests, one connection, and one failure

Suppose a Java application uses **one HttpClient** calling the same HTTPS origin:

```text
T0  GET  /v1/catalog
    TCP connect → TLS/ALPN h2 → HTTP/2 stream 1 → 200 OK, complete body

T1  GET  /v1/products
    Opens HTTP/2 stream 3 on old connection → 200 OK, complete body

T2  POST /v1/orders
    Opens HTTP/2 stream 5 on old connection → server processes order creation
    Proxy/server closes connection before response reaches client
```

Reading the situation by layer:

1. **T0** creates a new connection, paying TCP/TLS cost; the first response is read in full.
2. **T1** can reuse the authenticated connection. No new handshake occurs, yet it is still a new HTTP request with its own response.
3. **T2** also opens a new stream on the old connection, and **is not automatically safe to retry** just because a reset followed. POST may have created the order while the response was lost.
4. If the API supports `Idempotency-Key` and status lookup, the client can use that per contract; otherwise, inspect state before resending.
5. If the server sent `GOAWAY` before T2, the client must honor stream info and decide whether to open another connection; GOAWAY does not mean every request automatically rolled back.
6. If T1 was served from an HTTP cache with no network request, do not count T1 as an actual exchange over the connection at that hop.

**Lesson:** reuse solves **transport setup overhead**, without erasing **business semantics**, transport failures, or the responsibility of handling an uncertain POST state.

## 15. Self-check questions

### Question 1. “Every HTTP request must have a new TCP handshake.”

**False.** HTTP/1.1 has persistent connections; HTTP/2 multiplexes over TCP/TLS; HTTP/3 uses multiple QUIC streams on a QUIC connection. New requests can use existing connections.

### Question 2. “To keep an HTTP/1.1 connection alive, you must always send `Connection: keep-alive`.”

**False.** HTTP/1.1 uses persistent connections by default when applicable. `Connection: close` is the explicit signal not to retain the connection after that exchange.

### Question 3. “HTTP/2 allows many concurrent streams, so a second connection is never needed.”

**False.** Stream concurrency limits, flow control, client/server policies, routing, and connection health still apply. A single connection is not guaranteed in all situations.

### Question 4. “Once a client reads HTTP/1.1 response headers, it can immediately use that connection for another request.”

**False while body remains unconsumed.** The client must read the full body per framing, or cancel/close per policy so old response data does not mix with the next request/response.

### Question 5. “`Connection: close` in HTTP/2 is the standard way to stop keep-alive.”

**False.** `Connection` is an HTTP/1.1 connection-specific header and must not be used that way in HTTP/2/3. HTTP/2/3 has its own stream, GOAWAY, and transport-close mechanisms.

### Question 6. “Two hostnames sharing an IP and certificate will definitely share one HTTP/2 connection.”

**False.** Authority/connection coalescing requirements and client/server policies must still be met; `421 Misdirected Request` can occur. Never disable certificate checks to force connection sharing.

### Question 7. “When a DNS A record changes, all existing TCP connections automatically switch to the new IP.”

**False.** Live TCP connections do not switch endpoints when a DNS record updates. Only new connections can use the new address info, depending on DNS caching and routing policies.

### Question 8. “A TCP RST when sending a request on an old connection proves the POST never reached the server.”

**False.** The server or proxy may already have received the request and executed business logic. Retrying POST must rely on safety/idempotency contracts, not just transport errors.

### Question 9. “HTTP/3 can use the same old HTTP/2 TCP connection since it is the same HTTPS URL.”

**False.** HTTP/3 runs on QUIC/UDP; HTTP/2 typically runs on TCP/TLS. The two transports cannot be converted into each other in place.

### Question 10. “From `200 OK` you can conclude the connection is returned to the pool.”

**False.** You must also read the complete body, honor framing/stream lifecycle, and check `Connection: close`, GOAWAY, timeouts, and connection health. `200` is an HTTP status, not pool state.

## 16. Checklist when designing and debugging connection reuse

1. **Request target:** do scheme, host, port, and proxy/route match an existing connection?
2. **Current protocol:** HTTP/1.1, HTTP/2, or HTTP/3; do TLS identity and ALPN match?
3. **Pool lifecycle:** is the client reused across requests; does the pool have sensible timeouts/max connections/limits?
4. **Response consumption:** was the body read in full or canceled/closed properly?
5. **Server signals:** were there `Connection: close`, FIN/RST, GOAWAY, QUIC close, or idle timeouts?
6. **Concurrency:** is HTTP/1.1 waiting for an idle connection; do h2/h3 still have stream slots and flow-control capacity?
7. **Proxy/cache layers:** is reuse occurring on client–edge or edge–origin; did a cache hit prevent a network request?
8. **Error/business state:** if a request was reset after sending, do method and API permit retrying?
9. **Metrics:** are connection creations/reuses, pool waits, HTTP versions, TTFB, body completion, and stream errors logged?
10. **Security:** are origins, client certificates, tenants, and trust profiles partitioned per policy?

## 17. Key takeaways

- **Connection reuse is not the same as HTTP response caching**: reuse sends a new request over an open transport, whereas a cache hit may avoid any network request.
- **HTTP/1.1 persistence** exchanges multiple sequential requests on one TCP/TLS connection; reading the full response body is essential for safe reuse.
- **HTTP/2 multiplexes** multiple concurrent streams over a TCP/TLS connection; new streams avoid new handshakes yet still face stream limits, flow control, and GOAWAY.
- **HTTP/3 multiplexes** multiple QUIC streams over a QUIC/UDP connection with integrated TLS 1.3; falling back to HTTP/2 needs a separate transport connection.
- **The pool must match origin, proxy, TLS identity, protocol, capacity, and policy**; different hostnames or DNS updates do not guarantee an existing socket stays usable.
- **Keep-alive does not mean permanent**: idle timeouts, max lifetimes, FIN/RST, GOAWAY, QUIC close, and middleboxes can all retire a connection from reuse.
- **Unconsumed bodies or abandoned streams** can hold pool slots or force connections closed; use proper BodyHandlers/stream cancellation.
- **Errors on old connections do not prove the server never processed the request**. Retries require proper method, idempotency, and business state checks.
- **Actual observation verifies reuse**: send multiple requests within one process/client and inspect HTTP versions, connection logs, pool metrics, and transport events.

Once you separate an **HTTP exchange, a stream, and a connection**, you will understand why the first request can be slow while subsequent ones are faster, how one HTTP/2 connection carries many concurrent requests, and why timeouts/closures must be handled carefully to keep client–server communication both fast and semantically sound.
