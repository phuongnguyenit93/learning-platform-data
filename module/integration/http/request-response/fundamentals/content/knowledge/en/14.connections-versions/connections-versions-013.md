# Distinguishing HTTP Keep-Alive from TCP Keepalive

A Java service calls `GET /v1/products/42` every minute. The first attempt succeeds; the next attempt after a period with no requests suddenly receives a `connection reset` error. The development team sees that the server supports `Connection: keep-alive` and the client has **TCP keepalive** enabled, and assumes the connection "cannot die". However, neither mechanism **guarantees** that: one allows **reusing an HTTP connection**; the other sends **TCP probes** to detect a peer/path that is no longer responding after the connection goes silent. Load balancers, NATs, server timeouts, and application state may each enforce separate limits.

Conversely, a browser using HTTP/3 can keep a QUIC connection alive with **QUIC PING**; calling that "TCP keepalive of HTTP/3" is inaccurate because HTTP/3 **does not run over TCP**. An HTTP/2 client can use both **HTTP/2 PING** and TCP keepalive on the same TCP/TLS connection, but the two signals operate at **different layers** and do not substitute for each other.

This lesson belongs to the **Connections and Versions** chapter in the **HTTP request–response fundamentals** module. We will properly read URL, method, status code, headers, body, TLS/ALPN, connections, caching, redirects, and transport errors; thereby tackling the problem of "first request fast, request after idle fails" without confusing network liveness with HTTP semantics.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **HTTP keep-alive / persistent connections** in HTTP/1.0 and HTTP/1.1.
2. Distinguish `Connection: keep-alive`, `Connection: close`, and the `Keep-Alive: timeout=...` header; understand the **hop-by-hop** nature of these fields.
3. Understand why **HTTP/1.1 is persistent by default** when messages are properly length-delimited and there is no request to close the connection.
4. Explain **TCP keepalive** via `SO_KEEPALIVE`, idle time before probe, probe interval, probe count, and conditions for detecting a dead TCP path.
5. Distinguish TCP keepalive from **normal TCP ACK**, **TCP retransmission**, **TCP receive window**, and **TCP congestion control**.
6. Distinguish **server idle timeout**, **client idle eviction**, **connection TTL**, **pool acquire timeout**, **read timeout**, **request deadline**, and **user session timeout**.
7. Understand **HTTP/2 PING**, **HTTP/3/QUIC PING**, QUIC idle timeout, and why they differ from TCP keepalive.
8. Explain the role of **reverse proxies, CDNs, API gateways, LBs, NATs, and firewalls** regarding idle connections.
9. Practice with `curl`, Java 17 `HttpClient`, Java `Socket.setKeepAlive`, connection reuse logging, and packet-level observation.
10. Classify **close/FIN, reset/RST, blackhole, HTTP `408`/`421`/`502`/`503`/`504`**, avoiding misattributing connection errors as server-generated statuses.
11. Respect **HTTP caching, redirects, content negotiation, authentication/sessions, and idempotency** when reconnecting/retrying.
12. Design controlled keep-alive configurations, avoiding ping storms, connection leaks, retry storms, and duplicate execution of requests with side effects.

## 2. Core Conclusion: Two Similar Names, Two Different Questions

| Mechanism | Question it answers | Layer | Example signals |
| --- | --- | --- | --- |
| **HTTP keep-alive** (persistence/reuse) | After an HTTP response, **can this connection be used for the next request?** | HTTP/1.x connection semantics + HTTP client/server lifecycle | `Connection: close`; historical `Connection: keep-alive` |
| **TCP keepalive** | If a TCP connection **has had no application data** for a while, does the peer/path still respond to probes? | TCP/OS socket | `SO_KEEPALIVE`, TCP keepalive probes/ACK |
| **HTTP/2 PING** | Does the HTTP/2 peer on this connection respond to control frames, and what is the RTT? | HTTP/2 frames | `PING` / `ACK` flag |
| **QUIC PING** | Does the QUIC path/connection need an ack-eliciting packet to maintain liveness/idle state? | QUIC transport (HTTP/3) | QUIC `PING` frame |
| **App heartbeat** | Is an application-level subscription/session/consumer still making progress per contract? | Application protocol | HTTP health request, SSE comment, WebSocket Ping/Pong |
| **Session expiration** | Is the user still authenticated per session/token policy? | Authentication/application | Cookie/session store/token expiry |

**No mechanism in this table automatically guarantees the others are working.** For example:

- An HTTP persistent connection does not mean the TCP peer will keep the socket open forever.
- TCP keepalive succeeding does not mean the Spring controller/DB is still serving requests.
- An HTTP/2 PING ACK does not mean a specific HTTP request will receive `200`.
- A QUIC PING does not refresh an expired access token.
- `Connection: keep-alive` is not a request for the server to maintain a user session.
- HTTP status `200` does not prove the TCP connection remains open after the response.

### 2.1. Layer Map

```mermaid
flowchart TB
    A["Application: login, session, business request"] --> B["HTTP request-response semantics"]
    B --> C["HTTP/1.1 persistence / HTTP/2 streams / HTTP/3 streams"]
    C --> D["HTTP/2 PING or QUIC PING where applicable"]
    C --> T["TCP/TLS connection when using H1/H2"]
    T --> K["TCP SO_KEEPALIVE: probe when TCP idle"]
    C --> Q["QUIC/UDP connection when using H3"]
    K --> N["Network: NAT / firewall / LB / router"]
    Q --> N
```

Conceptual diagram; it does not imply HTTP/2 PING traverses QUIC or HTTP/3 uses TCP.

## 3. HTTP Keep-Alive: Reusing One Connection for Multiple HTTP Messages

An HTTP request has a method, target URI, headers, and optionally a body; a response has a status, metadata, and optionally a body. In HTTP/1.1, a **persistent connection** lets multiple request–response pairs be sent over the **same TCP connection** over time without recreating the TCP/TLS connection each turn.

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP/1.1 Client
    participant S as HTTP/1.1 Server

    C->>S: TCP connect + TLS (if HTTPS)
    C->>S: GET /v1/products/42
    S-->>C: HTTP/1.1 200 + complete body
    Note over C,S: Connection stays open, may sit idle and be reused
    C->>S: GET /v1/products/43 on same connection
    S-->>C: HTTP/1.1 200 + complete body
    Note over C,S: Can continue reusing if peer/policy permits
```

The main benefit is **avoiding repeated connection/handshake setup** and reducing overhead. It does not necessarily make the HTTP business handler faster.

### 3.1. HTTP/1.0: Not Persistent by Default

In HTTP/1.0, connections typically **close after each exchange** unless client and server support and negotiate the corresponding keep-alive extension.

A historical example:

```http
GET /v1/products/42 HTTP/1.0
Host: api.example.test
Connection: keep-alive

```

A server may support the extension, but **do not assume all HTTP/1.0 peers interpret it identically**.

### 3.2. HTTP/1.1: Persistent by Default When Conditions Are Met

With HTTP/1.1, connections can default to persistent if:

- HTTP message framing is valid, so the receiver knows **where the body ends**.
- There is no `Connection: close` requesting closure.
- Peer/client/server/proxy does not terminate the connection due to timeout, resources, errors, or policy.
- The connection is healthy and the HTTP stack allows reuse.

**You do not need to add `Connection: keep-alive` for HTTP/1.1 to support reuse.** In HTTP/1.1 it is usually redundant during normal message exchanges.

### 3.3. Connection: close Is an Important Signal

For example, a client can ask not to keep a persistent connection:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: close

```

A server response can signal closing after the response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9
Connection: close

{"id":42}
```

Once the response is complete, the connection is no longer a reusable connection for the next exchange. **`Connection: close` does not mean HTTP `500`**; the request can still return `200 OK`.

### 3.4. "HTTP/1.1 Is Persistent by Default" Does Not Mean Infinite Lifetime

A server/proxy can still close an idle socket due to:

- Idle timeout.
- Connection max age/TTL or maximum request count.
- Shutdown/rolling deployment.
- Capacity pressure/file descriptor limits.
- Load balancer/NAT/firewall state expiration.
- TCP/TLS/HTTP protocol errors.

Thus **persistent** describes the capability for **reuse**, not a guarantee of lifetime.

## 4. Two Easily Confused Headers: Connection and Keep-Alive

### 4.1. Connection: keep-alive

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: keep-alive

```

The `keep-alive` token relates to the connection-keeping mechanism; in HTTP/1.1 it is generally unnecessary to enable persistence. Do not overuse it as a "forced command" telling the server never to close the socket.

### 4.2. Keep-Alive: timeout=5, max=100

An HTTP/1.x server can send a response like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9
Connection: keep-alive
Keep-Alive: timeout=5, max=100

{"id":42}
```

Common intent:

- `timeout=5`: the server hints at an **idle** time of about 5 seconds during which it may allow the connection to stay open.
- `max=100`: hints at the number of HTTP requests remaining/served per implementation, **not an HTTP status** or byte limit.
- This is a legacy/extension header mechanism whose support varies across implementations. **It is not a promise that the server will hold the socket for exactly 5 seconds or serve exactly 100 requests**.
- Clients may enforce a **shorter** policy, and LBs/NATs/firewalls may terminate earlier.

### 4.3. Header Fields and Protocol Options Differ

| String | Meaning | What does it do? |
| --- | --- | --- |
| `Connection: keep-alive` | HTTP/1.x connection option | Expresses contextual persistence, usually redundant in H1.1 |
| `Keep-Alive: timeout=5` | HTTP/1.x metadata/hint (if supported) | May influence reuse/idle policy; does not compel the peer |
| `Connection: close` | HTTP/1.x connection option | Signals the connection will not remain persistent |
| `SO_KEEPALIVE=true` | TCP socket option | Enables TCP keepalive probes when TCP is idle per OS settings |
| `HttpClient.Version.HTTP_2` | Java HTTP client preferred version | Does not enable/disable TCP keepalive |
| `Cache-Control: max-age=60` | HTTP cache freshness | Does not set socket idle lifetime |
| `server.servlet.session.timeout` | Session timeout (depends on Spring config) | Not synonymous with TCP connection timeout |

### 4.4. Connection and Keep-Alive Are Hop-by-Hop

`Connection` is a **hop-by-hop field**: when passing through a proxy, it governs the **current** connection hop, not a commitment across all proxies.

```mermaid
flowchart LR
    B["Browser"] -->|"H1.1 connection A"| E["Edge proxy"]
    E -->|"H2 connection B"| G["Gateway"]
    G -->|"H1.1 connection C"| O["Origin"]
```

If the browser says `Connection: close` on connection A, that **does not require the gateway to close connection C to the origin**. A reverse proxy can maintain/reuse its own upstream connections according to policy.

An HTTP/1.x proxy must handle hop-by-hop fields properly, stripping connection-specific fields when forwarding so it does not preserve a `Connection` list from an untrusted client that causes semantic mismatch or request smuggling.

### 4.5. HTTP/2 and HTTP/3 Do Not Use the Connection Header

In **HTTP/2** and **HTTP/3**, connection-specific header fields such as `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, and `Upgrade` **must not be sent HTTP/1.1-style** (with very narrow exceptions such as `TE: trailers` per specification rules).

- Do not attach `Connection: keep-alive` to HTTP/2 HEADERS to "keep the stream".
- Do not attach `Keep-Alive: timeout=30` to HTTP/3 HEADERS to extend the QUIC idle timeout.
- Prohibited fields can cause the message to be treated as malformed / a protocol error.
- Connection persistence in H2/H3 is a property of the transport/connection/streams; **it is not enabled via HTTP/1.1 hop-by-hop headers**.

## 5. HTTP Message Framing Determines Whether a Connection Is Reusable

HTTP/1.1 can only send a new request over the same connection if the parser knows **where the previous response ends**.

### 5.1. Body with Content-Length

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9

{"id":42}
```

The parser knows the response has a 9-octet body. If the server keeps the connection open, the client can process the next exchange without confusing bytes.

### 5.2. Chunked Transfer Coding

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
0

```

This is a simple example of chunked encoding (lines terminated by CRLF on the wire). Chunk `0` terminates the chunked body, not a signal that the TCP socket must close. HTTP/2/3 **do not use `Transfer-Encoding: chunked`** to frame DATA.

### 5.3. Body Delimited by Connection Close

In some HTTP/1.x responses, closing the connection serves as the **body-delimiting mechanism** when neither length nor chunked coding applies. In this case, you cannot simultaneously keep the connection persistent for the next request: connection EOF participates in marking the end.

### 5.4. Cases Without a Body

- Responses to `HEAD` carry no message body.
- `204 No Content` and `304 Not Modified` carry no response content per HTTP semantics.
- Certain `1xx` informational responses follow separate framing rules.
- HTTP CONNECT tunnels and protocol upgrades are special cases; do not mechanically apply "read JSON body then reuse".

**Do not rely solely on HTTP status `200` to verify the response body is complete.** If the body is truncated due to a reset, the client must not silently treat the exchange as successful.

## 6. How Do Connection Pools and HTTP Keep-Alive Work Together?

An HTTP client typically has a **connection pool** managing active or idle connections and deciding reuse.

```mermaid
flowchart TD
    A["Application issues GET"] --> B["Client connection pool"]
    B --> C{"Idle reusable connection available?"}
    C -->|"Yes"| D["Reuse connection, skip connect/TLS"]
    C -->|"No"| E["Open new TCP/TLS connection if budget permits"]
    D --> F["Send HTTP request"]
    E --> F
    F --> G["Receive status/headers/body"]
    G --> H{"Message complete and connection valid?"}
    H -->|"Yes"| I["Return connection to pool / continue streams"]
    H -->|"No"| J["Close/evict; handle error/cancel"]
    I --> B
```

### 6.1. An Idle Connection Is Not Equivalent to a Login Session

- The pool may retain a TCP/TLS connection after a `401 Unauthorized` response.
- A cookie session can expire while the socket stays healthy.
- A bearer token can expire while a connection is reused.
- A user can log out while the same connection serves another request.
- Connection ID/socket address is not an identity for authorization decisions.

### 6.2. Closing the Body and Returning the Lease to the Pool

An H1 client using `BodyHandlers.ofInputStream` or a streaming entity where the application **neither reads to completion nor closes** can hold a lease/connection indefinitely:

```mermaid
sequenceDiagram
    participant A as Java App
    participant P as H1 Pool
    participant O as Origin

    A->>P: GET /reports/7
    P->>O: Send GET on connection A
    O-->>P: 200 headers + long body
    P-->>A: Response stream
    Note over A: Neither read to end nor close body
    Note over P: Lease may not be released
    A->>P: GET /products/42
    Note over P: May have to wait for pool slot
```

**Consuming the body to the end** typically enables reuse evaluation. **Closing early** frees resources but can render an H1 connection **non-reusable** because the body was not consumed. Exact behavior depends on the library, protocol, and stream state.

Do not raise the keep-alive timeout to cure a **body leak**.

### 6.3. Pool Idle Timeout Differs from HTTP Persistence

A client may be configured to "evict idle connections after 30 seconds" even if the server is willing to hold them for 120 seconds. That is **client pool lifecycle policy**. TCP keepalive can simultaneously be on or off; the two limits do not adjust to each other automatically.

## 7. TCP Keepalive: Probing at the OS TCP Layer

TCP maintains connection state between two endpoints, yet when the application **sends no data**, a socket appearing established on machine A may already have lost reachability due to a peer crash, network partition, NAT reset, or firewall closing state.

**TCP keepalive** is an optional mechanism: when a TCP connection has been **idle long enough**, the TCP stack can send **keepalive probes** asking the peer to respond at the TCP layer. If no response arrives per policy/retry count, the stack can report the connection dead and release resources.

### 7.1. SO_KEEPALIVE and OS Parameters

`SO_KEEPALIVE` enables/disables TCP keepalive for a **TCP socket**. Three common parameters (names/availability depend on OS):

| Conceptual parameter | Common Linux sysctl | Purpose |
| --- | --- | --- |
| Idle before first probe | `net.ipv4.tcp_keepalive_time` | How long to wait while TCP is idle before probing |
| Probe interval | `net.ipv4.tcp_keepalive_intvl` | Interval between subsequent probes when no response arrives |
| Probe count | `net.ipv4.tcp_keepalive_probes` | How many failed probes before considering peer unresponsive |

The sysctl names in the table are for **Linux TCP**, not portable Java/Spring configs. Other operating systems have different APIs/defaults; client libraries may also configure sockets individually or omit exposure.

### 7.2. An Illustrative Probe Cycle

```mermaid
sequenceDiagram
    participant A as Client TCP stack
    participant N as Network
    participant B as Server TCP stack

    Note over A,B: Established connection, no application bytes
    Note over A: TCP idle for configured duration
    A->>N: TCP keepalive probe
    N->>B: Probe reaches peer
    B-->>N: TCP ACK
    N-->>A: ACK reaches client
    Note over A: Stack considers peer/path still responsive at TCP layer
    Note over A,B: No HTTP GET or HTTP 200 generated
```

How keepalive packets are represented on the TCP wire belongs to stack/protocol details; in practice, a probe is typically a special segment designed to trigger an ACK. **Do not treat it as an HTTP request or a JSON message**.

### 7.3. What Does a Probe Failure Mean?

```mermaid
sequenceDiagram
    participant A as Client TCP
    participant N as Network
    participant B as Server TCP

    Note over A,B: Connection has gone silent
    A->>N: Keepalive probe 1
    Note over N: Path/peer does not return ACK
    A->>N: Keepalive probe 2 after interval
    Note over N: Still no ACK
    A->>N: Next probe per policy
    Note over A: Probe budget exhausted
    Note over A: Stack may report peer unresponsive, close connection
```

It helps **detect some half-open connections** without waiting for the next request. However, it is **not an absolute guarantee**:

- The peer TCP stack returns ACK even if the application process is deadlocked.
- A NAT/LB may have an idle timeout shorter than the time before the first probe is sent.
- Firewalls/NATs may not count keepalive packets as application traffic.
- Some network devices have different rate-limit/drop policies.
- Probes can be answered yet the next HTTP request still fails due to backend/resource/authentication issues.
- TCP keepalive failure can be reported late depending on OS defaults and probe schedules.

### 7.4. Is TCP Keepalive Enabled by Default?

There is no single "global default" across all OSes/JDKs/libraries. Some sockets disable `SO_KEEPALIVE` by default, and many OSes have a very long idle time before the first probe (sometimes measured in hours). Runtimes/frameworks can alter defaults.

**Do not write configurations assuming "every system pings every 30 seconds".** Inspect the actual socket option and OS parameters in your runtime environment.

## 8. TCP Keepalive Differs from TCP ACK/Retransmission/Flow/Congestion Control

| TCP mechanism | When does it typically happen? | Purpose |
| --- | --- | --- |
| **Normal TCP ACK** | Upon receiving TCP segments | Acknowledge byte reception progress |
| **TCP retransmission** | When data is not properly ACKed | Resend lost bytes, ensure ordered delivery |
| **TCP receive window** | Advertising peer receive capacity | Receiver-driven flow control |
| **TCP congestion control** | Per RTT/ACK/loss/path | Pace bytes sent onto the network |
| **TCP keepalive probe** | After an **idle** period if enabled | Detect unresponsive peer/path when no data is flowing |
| **TCP FIN** | One side closes sending direction per rules | Graceful transport close |
| **TCP RST** | Connection reset/aborted per context | Abort connection, typically causing a network error |

TCP retransmission can occur **while a request is transmitting**, whereas keepalive primarily targets **idle connections**. If an app continuously sends a body, TCP still performs ACK/retransmission without needing keepalive probes.

### 8.1. TCP Keepalive Is Not "Sending HTTP GET /health"

A request:

```http
HEAD /health HTTP/1.1
Host: api.example.test

```

is an **HTTP application request**: it can traverse caches, auth, routing, handlers, DBs, and receive HTTP `200`/`204`/`503`.

A TCP keepalive probe **does not translate into** a method, path, headers, or HTTP status. It can receive an ACK from the TCP peer even if the HTTP application layer is not answering any requests.

### 8.2. TCP Keepalive Is Not an HTTPS Keep-Alive Cookie

- HTTPS is HTTP over TLS over an appropriate transport.
- TCP keepalive happens on the TCP socket **beneath TLS** when using HTTPS/TCP.
- TLS session resumption reduces certain handshake costs **for a new connection**; it does not mean an old TCP socket stays alive.
- HTTP cookies/sessions are application state in request headers, not TCP connection liveness.

## 9. Comparing via Three Timelines

### 9.1. HTTP Persistent, But TCP Keepalive Disabled

```text
t=0s     TCP/TLS connect
t=0.1s   HTTP/1.1 GET /a → 200 OK
t=0.2s   Client keeps socket idle for reuse
t=20s    Gateway/NAT deletes idle state
t=40s    Client sends GET /b on old socket
         May receive reset/timeout; library must reconnect/classify
```

HTTP/1.1 persistence **does not guarantee** the NAT keeps state until t=40s.

### 9.2. TCP Keepalive Enabled, But HTTP Server Closes Idle Early

```text
TCP keepalive first probe: 120s (example)
HTTP server idle timeout: 30s (example)

t=0s   HTTP GET /a → 200
t=30s  Server actively closes idle TCP connection
t=120s No socket remains on which to send keepalive probes
```

An HTTP server **has the right to close a connection before the first TCP probe occurs**. There is no way to "enable TCP keepalive" to force the server to ignore its own idle timeout.

### 9.3. TCP Probes Receive ACK, But the Application Is Failing

```text
t=0s   TCP connection established
t=30s  TCP probe → ACK succeeds
t=40s  Client sends HTTP GET /a
t=70s  Client read timeout, incomplete response

Possibilities:
  HTTP handler deadlock / DB pool exhausted / long upstream queue /
  application overloaded even though TCP peer is alive.
```

A TCP keepalive ACK proves a form of **transport reachability**, **not HTTP business readiness**.

## 10. Idle Timeout and Easily Confused Durations

| Mechanism | Clock starts | Who sets/observes | What happens on expiration |
| --- | --- | --- | --- |
| **HTTP keep-alive idle timeout** | After suitable exchange/activity when connection goes idle | HTTP server/client/proxy | May close/reap connection |
| **TCP keepalive idle-before-probe** | TCP has no traffic long enough | OS/socket options | Begins sending keepalive probes |
| **TCP probe interval/count** | After un-ACKed probe | TCP stack | Retries then may report dead peer |
| **Connection max age/TTL** | Since connection creation | Pool/LB | Closes/drains even if not idle |
| **Pool acquire timeout** | Task waiting for lease/socket/stream slot | HTTP client manager | Fails possibly without sending HTTP |
| **Connect timeout** | Establishing TCP/QUIC connection | Network/client | No connection in time |
| **TLS handshake timeout** | TLS/QUIC handshake | TLS/QUIC stack/client | Negotiation/trust incomplete |
| **Response/read timeout** | Waiting for headers/body/progress per library | HTTP client | Request may already have been sent |
| **Overall deadline** | From request start per app | Application/client | Cancels/fails request including queue wait |
| **User session timeout** | Per session/auth policy | Server/session store/IdP | May require login/token renewal |
| **HTTP cache freshness** | Per cache metadata | Browser/CDN/cache | Revalidates/fetches when stale |

### 10.1. Example with Different Timeouts

```text
Client pool idle eviction:      45s
Server H1 idle timeout:         60s
L7 load balancer idle timeout:  30s
TCP first keepalive probe:      120s
Application response deadline:  5s
Session timeout:                15min

Values are illustrative only, not recommended configurations.
```

If a connection sits **idle for 40s**, the LB may have closed it before client eviction and long before the TCP probe. When the client reuses it, it may hit a stale connection. When a user sends a new request after 16 minutes, even if a new TCP connection succeeds normally, the session may have expired and the server returns `401`/login redirect per policy.

**Do not assume all timeouts must be set equal**; their purposes and scopes differ.

## 11. Intermediary Network Layers: NAT, Firewall, Load Balancer, Proxy

A request path often spans multiple hops:

```mermaid
flowchart LR
    C["HTTP Client"] -->|"TCP/TLS A"| E["CDN / edge"]
    E -->|"TCP/TLS or QUIC B"| G["API Gateway"]
    G -->|"TCP/TLS C"| O["Origin"]
```

If the client enabled TCP keepalive on socket **A**, that does not mean the gateway enabled TCP keepalive on socket **C**. When a reverse proxy terminates a connection and creates another upstream connection, **every timer/keepalive policy applies per hop**.

### 11.1. L4/L7 LBs Have Separate Idle Policies

- L4 load balancers may manage state per TCP/UDP flow.
- L7 proxies manage HTTP idle connections, stream limits, health checks, and upstream pools.
- NATs/firewalls have connection tracking tables and expiration policies.
- Servers have keep-alive idle timeouts and graceful shutdown/draining.
- Clients have idle eviction, TTL, stale validation, and retry policies.

There is no guarantee intermediaries will always treat TCP keepalive probes as valid activity to renew state; device behavior must be verified.

### 11.2. TCP Keepalive Does Not "Wake Up" the Origin Handler

When a browser→CDN TCP probe is ACKed by the edge, the origin may be experiencing downtime; the edge still has a responding TCP stack. Similarly, a separate health check may get `200` from a trivial endpoint while a heavy DB route still fails.

Design **liveness vs readiness vs dependency health** explicitly and do not conflate their results.

### 11.3. Frontend HTTP Headers Do Not Apply Verbatim Upstream

If an H1 frontend has:

```http
Connection: keep-alive
Keep-Alive: timeout=30

```

the gateway may translate upstream to HTTP/2, where these connection headers are invalid. It does not simply "forward headers to keep upstream h2 alive". Upstream connection pooling and idle timers belong to the gateway's own configuration.

## 12. HTTP/2: Persistent + Multiplexing + Its Own PING

HTTP/2 runs over TCP/TLS in typical HTTPS. It allows multiple HTTP requests as **streams** on the same connection without HTTP/1.1 `Connection: keep-alive`.

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    Note over C,S: TCP/TLS connection selected ALPN h2
    C->>S: Stream 1 HEADERS GET /v1/products/42
    C->>S: Stream 3 HEADERS GET /v1/products/43
    S-->>C: Stream 3 :status=200 + DATA + END_STREAM
    S-->>C: Stream 1 :status=200 + DATA + END_STREAM
    Note over C,S: Connection remains open for new streams
```

### 12.1. What Is an HTTP/2 PING Frame?

HTTP/2 defines a **PING frame** at the **connection** level (stream ID 0) with **8 octets of opaque data** and an `ACK` flag. Upon receiving a PING without the ACK flag, the peer replies with a PING carrying ACK and the matching payload per protocol rules.

```mermaid
sequenceDiagram
    participant C as HTTP/2 Peer A
    participant S as HTTP/2 Peer B

    Note over C,S: No active HTTP request streams
    C->>S: HTTP/2 PING opaque=8 octets, ACK=0
    S-->>C: HTTP/2 PING opaque=8 octets, ACK=1
    Note over C: Can measure RTT / verify HTTP/2 peer responds
```

This PING:

- Is not an HTTP `GET /health`.
- Carries no `:method`, `:path`, or HTTP status code.
- Does not increase `SETTINGS_MAX_CONCURRENT_STREAMS` or `WINDOW_UPDATE`.
- Does not prove a backend DB is healthy.
- Can help detect an unresponsive H2 peer according to client/runtime timeouts.
- Sending too frequently may be rate-limited or treated as abuse by the peer; do not set an ultra-short interval without measuring.

### 12.2. HTTP/2 PING Differs from TCP Keepalive on the Same TCP Socket

An H2 connection can have **both**:

| HTTP/2 PING | TCP keepalive |
| --- | --- |
| HTTP/2 control frame at application protocol layer | OS TCP probe |
| Travels through TLS/TCP byte stream and H2 decoder | In TCP stack, below TLS |
| Handled by peer HTTP/2 implementation | Answered by peer TCP stack with ACK |
| Usable for H2 RTT/liveness | Detects stale TCP peer/path after idle |
| Can keep some intermediary idle states alive via traffic, policy-dependent | May not be counted as activity by intermediaries |
| Separate library/server PING policy | Separate OS/socket keepalive timers |

**TCP ACK success does not equal H2 PING ACK success.** If the HTTP/2 event loop deadlocks while the kernel still answers TCP probes, TCP keepalive may still report the connection as "alive".

### 12.3. HTTP/2 SETTINGS and GOAWAY Are Not Keepalive

- `SETTINGS_MAX_CONCURRENT_STREAMS` limits active streams; it does not set idle socket lifetime.
- `WINDOW_UPDATE` grants DATA flow-control credit; it does not act as a heartbeat.
- `GOAWAY` signals connection drain/shutdown per protocol, not a "ping" request.
- `RST_STREAM` cancels a stream without necessarily closing the whole H2 connection.
- An HTTP/2 TCP connection can still close due to idle timeout or shutdown even if PINGs previously responded.

### 12.4. Do Not Send Connection/Keep-Alive Headers in H2

H2 forbids connection-specific fields like `Connection` and `Keep-Alive` (per applicable rules). An H1→H2 proxy must strip/translate properly instead of forwarding these fields verbatim.

## 13. HTTP/3: No TCP Keepalive, Has QUIC PING

HTTP/3 runs over **QUIC/UDP** with integrated TLS 1.3. It **has no TCP connection**, so TCP's `SO_KEEPALIVE` **does not apply** to an HTTP/3 connection.

QUIC has a transport **`PING`** frame. PING is **ack-eliciting** and can assist with:

- Verifying path/protocol progress per policy.
- Prompting the peer to send an ACK and aiding measurement.
- Keeping the connection alive before QUIC idle timeout when needed and properly implemented.
- Keeping some NAT/firewall mappings alive if the device counts it as activity (not guaranteed).
- Algorithms like PTO/probing when required by QUIC, distinct from "TCP keepalive".

### 13.1. QUIC Idle Timeout

QUIC endpoints negotiate/set **max_idle_timeout** via transport parameters. A connection can close if there is **no appropriate activity** within the effective idle timeout.

```mermaid
sequenceDiagram
    participant C as H3 Client / QUIC
    participant N as Network
    participant S as H3 Server / QUIC

    Note over C,S: Connection established ALPN h3
    Note over C: No active requests, nearing idle timeout
    C->>N: QUIC packet containing PING frame
    N->>S: PING arrives at server
    S-->>N: QUIC ACK per rules
    N-->>C: ACK arrives at client
    Note over C,S: QUIC transport continues if policy/timers permit
```

Not all H3 clients are required to send periodic PINGs. QUIC implementations also have idle timeouts, connection migration, congestion control, path validation, and dedicated power/bandwidth policies.

### 13.2. Does HTTP/3 Have an HTTP/2 PING Frame?

**No.** HTTP/2 `PING` is an HTTP/2 frame; HTTP/3 uses **QUIC transport PING**, rather than copying HTTP/2 PING verbatim into H3 frames.

### 13.3. QUIC PING Does Not Guarantee HTTP Application Readiness

A QUIC peer ACKs a PING even while the application request handler is slow, the DB is out of connections, or an auth token has expired. Clients can still receive `503`, `504`, `401`, or timeouts when calling a specific endpoint.

## 14. Comparison Table: HTTP/1.1, HTTP/2, and HTTP/3

| Property | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Common HTTPS transport | TCP + TLS | TCP + TLS | QUIC/UDP + TLS 1.3 |
| Multiple requests on one connection | Yes, typically sequential reuse | Yes, multiplexed streams | Yes, multiplexed QUIC streams |
| Requires `Connection: keep-alive` for persistence? | No, H1.1 persistent by default when valid | No; field prohibited | No; field prohibited |
| `Connection: close` in request | H1.x hop-by-hop close option | Must not be used like H1.x | Must not be used like H1.x |
| TCP `SO_KEEPALIVE` | Applicable on TCP socket | Applicable on TCP socket | **Not** applicable (QUIC is not TCP) |
| Protocol-level PING | No H2 PING frame | HTTP/2 PING / ACK | QUIC PING / ACK |
| Stream concurrency | Client connection/pipeline policy | `SETTINGS_MAX_CONCURRENT_STREAMS` | QUIC `MAX_STREAMS` + client policy |
| Flow control | TCP + app buffering | H2 DATA windows + TCP | QUIC per-stream/connection limits |
| Idle closure | Client/server/proxy/TCP timers | H2/pool/TCP timers, GOAWAY/drain | QUIC idle timeout/pool/drain |
| User session expiration? | Independent of connection | Independent of connection | Independent of connection |
| Cache/redirect/status semantics | HTTP | HTTP | HTTP |

A single architecture may serve an H3 browser over QUIC while running an H1 Java origin behind a reverse proxy. **Keepalive policies and transport liveness differ per hop.**


## 15. Why Doesn't TCP Keepalive Beat HTTP Idle Timeout?

Suppose an HTTP/1.1 server sets the wait time for the next request to **20 seconds**, and the client enables TCP keepalive with the first probe at **60 seconds**:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP Server

    C->>S: HTTP/1.1 GET /a
    S-->>C: HTTP/1.1 200 + body
    Note over C,S: Connection idle from second 0
    Note over S: Second 20: HTTP idle timeout, actively closes TCP
    S-->>C: TCP FIN (graceful close) when transport allows
    Note over C: Second 60: No connection left to send TCP keepalive probe
```

Key takeaways:

- TCP keepalive can only send a probe **once the TCP socket has been idle long enough** and still exists.
- An HTTP server can close earlier based on **HTTP connection management**.
- TCP keepalive **does not command** the HTTP server to extend its idle timeout.
- When the server closes with FIN and the client receives it, the library should recognize the closed connection and not reuse it. Only if FIN does not arrive or is missed does a stale/half-open risk arise.
- Compare **effective timeouts** across client, server, gateway, and LB, not just a single setting.

### 15.1. Client Idle Eviction Is Often a Helpful Solution

If an LB clears idle state after 30 seconds, the client can **proactively evict idle connections before that mark** per policy — say 20 seconds in a measured workload. When a new request arrives after 40 seconds, the client opens a fresh connection cleanly instead of attempting a stale socket.

This is **not a universal default formula**: constant reconnection increases DNS/TLS/CPU/latency. Balance reuse hit rate, connection setup cost, LB policy, and stale failure rates.

### 15.2. An "Alive" Connection Does Not Have to Be Reused

Even if a TCP probe ACK succeeds, client/server may choose not to reuse due to:

- TLS policy/certificate/credential lifecycle.
- Connection TTL.
- Server drain/shutdown.
- Change in route/backend/authority.
- HTTP/2 GOAWAY.
- Configured cap on requests per connection.
- Connection pool load redistribution.

TCP keepalive checks one **aspect of network liveness**; it does not replace the HTTP client manager's policy.

## 16. Half-Open, Stale Connection, FIN, RST, and Blackhole

"Connection died" takes several different forms that are often lumped into one generic error.

### 16.1. FIN: Orderly Close

If a server sends TCP FIN and the client receives it, the TCP stack knows that sending direction is closed. With HTTP/1.1, servers often close persistent connections after completing a response or idle deadline.

```text
Server:
  200 OK + complete body
  TCP FIN

Client:
  Receives complete response.
  Observes EOF/connection closure.
  Next request must use another appropriate connection.
```

This can be **normal behavior**, not an application `500`.

### 16.2. RST: Connection Reset

If a TCP connection is aborted/reset, the application may see:

```text
java.net.SocketException: Connection reset
java.io.IOException: ...
```

Exact exception names depend on OS/library and stage. A TCP RST **is not an HTTP status code**. Do not map `RST = HTTP 502` automatically. A reverse proxy might **generate** `502` due to an upstream failure, but that is **a separate HTTP response**.

### 16.3. Blackhole / Lost NAT State

A firewall/NAT can expire state and silently **drop** packets without sending FIN/RST. The client still sees the socket as locally "established". A new request may hang waiting for TCP retransmissions before timing out.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as NAT/Firewall
    participant O as Origin

    C->>N: Active TCP connection
    N->>O: Forward TCP bytes
    O-->>C: Previous HTTP 200 response
    Note over N: Idle state expires, mapping deleted
    C->>N: Reuse socket and send GET /b
    Note over N: Packet dropped / no valid mapping path remains
    Note over C: Waits for retransmission/timeout, possibly no HTTP status
```

TCP keepalive probes **sent early enough and accepted by the device** can sometimes preserve mappings; however, not all NATs/firewalls treat probes as traffic to renew state. Tuning SO_KEEPALIVE is not guaranteed to prevent blackholes.

### 16.4. Peer Application Dead While Kernel Remains Alive

If HTTP workers are deadlocked while the kernel and socket still answer TCP ACKs, TCP-layer keepalive **will not detect the application deadlock**. You need HTTP request timeouts, health/readiness monitoring, and cancellation.

### 16.5. A Closed TCP Connection Does Not Mean User Logout

The user may still have a valid cookie/session/token, and the next request opens a new socket normally. Conversely, an expired token does not force a TCP socket to close. The two lifecycles are independent.

## 17. Choosing Timers: Measure Before Tuning

### 17.1. Ask the Right Questions

1. At the time of failure, had the request **already been sent**?
2. Was the connection **new or reused**?
3. Did the server/proxy **actively send FIN/GOAWAY**?
4. Was there TCP RST, TLS alert, QUIC CONNECTION_CLOSE, or packet drop?
5. If the socket was idle, for **how many seconds**?
6. Did the OS actually enable `SO_KEEPALIVE` on that exact socket?
7. Did the first keepalive probe occur **before** the intermediary's idle timeout?
8. Was the probe ACKed? Which **peer TCP stack** sent the ACK?
9. Did the error occur only on one **network path/edge POP/LB**?
10. Could retrying duplicate a POST or amplify load?

### 17.2. TCP Probe Arithmetic Is Illustrative, Not an SLA

Assume a (hypothetical) TCP keepalive policy:

```text
Idle before first probe:   30 s
Probe interval:            10 s
Un-ACKed probe count:      3

Conceptually:
  idle 30 s → probe 1
  no ACK → probe 2 after interval
  no ACK → probe 3 after interval
  after thresholds/timers exhaust → stack may close connection
```

Do not assume a rigid formula `30 + 10 × 3` is **always exact** across every OS. Retransmission details, timers, socket state, and implementation alter actual timings.

### 17.3. Keeping Mappings Alive with Probes Has Trade-Offs

- Many idle connections × frequent probes = significant periodic traffic.
- Mobile devices can suffer battery/radio wakeups.
- Overly frequent QUIC/HTTP2 PINGs increase packet/CPU load.
- Gateways may rate-limit or flag PING floods as unhealthy.
- Aggressive timeouts can trigger reconnect storms on flaky networks.
- Probes still do not replace application readiness checks or request deadlines.

**Do not configure intervals of a few seconds across millions of idle sockets without a capacity model.**

## 18. Java 17: `Socket.setKeepAlive` Is a TCP Option, Not an HTTP Header

For TCP `java.net.Socket`, Java provides:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;

public final class TcpKeepAliveSocketDemo {
    public static void main(String[] args) throws IOException {
        try (Socket socket = new Socket()) {
            socket.connect(
                new InetSocketAddress("127.0.0.1", 8080),
                2_000);

            socket.setKeepAlive(true);

            System.out.println(
                "TCP SO_KEEPALIVE=" + socket.getKeepAlive());
            System.out.println(
                "Remote=" + socket.getRemoteSocketAddress());
        }
    }
}
```

**This snippet does not send any HTTP GET.** `setKeepAlive(true)` enables TCP keepalive per OS/socket policy on that TCP socket; it **does not**:

- Add `Connection: keep-alive` to HTTP headers.
- Set how long a server keeps an HTTP/1.1 connection.
- Perform an HTTPS/TLS handshake.
- Send an HTTP/2 PING.
- Enable QUIC/HTTP/3.
- Refresh cookies/sessions or access tokens.

The loopback host and port are a **lab environment**, requiring a matching listener for `connect` to succeed. If no server is listening on `127.0.0.1:8080`, connection refused is expected.

### 18.1. Extended TCP Keepalive Options in Java 17

Some JDK 17 environments support extended socket options in `jdk.net.ExtendedSocketOptions`:

```java
import java.net.InetSocketAddress;
import java.net.Socket;
import jdk.net.ExtendedSocketOptions;

public final class TcpKeepAliveExtendedOptionsDemo {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket()) {
            socket.setKeepAlive(true);

            // These options depend on OS/JDK support.
            try {
                socket.setOption(
                    ExtendedSocketOptions.TCP_KEEPIDLE, 30);
                socket.setOption(
                    ExtendedSocketOptions.TCP_KEEPINTERVAL, 10);
                socket.setOption(
                    ExtendedSocketOptions.TCP_KEEPCOUNT, 3);
            } catch (UnsupportedOperationException |
                     IllegalArgumentException unsupported) {
                System.out.println(
                    "Platform does not support a requested keepalive option: "
                    + unsupported.getClass().getSimpleName());
            }

            socket.connect(
                new InetSocketAddress("127.0.0.1", 8080),
                2_000);

            System.out.println(
                "SO_KEEPALIVE=" + socket.getKeepAlive());
        }
    }
}
```

Important notes:

- `jdk.net` is a JDK module; in modular builds/environments you may need to declare the corresponding module dependency.
- `TCP_KEEPIDLE`, `TCP_KEEPINTERVAL`, and `TCP_KEEPCOUNT` vary in availability/limits across OSes. **There is no guarantee all exist or that the OS applies your exact values**.
- Do not take `30/10/3` as a default production setting.
- `setKeepAlive` applies to **that specific socket instance**, not every connection of a separate Java HTTP library.
- For an HTTP client that manages sockets internally, you cannot apply `setKeepAlive` to its sockets via a separate standalone `Socket`.

### 18.2. Does JDK HttpClient Have setKeepAlive on Builder?

`java.net.http.HttpClient.Builder` in **Java 17** has no universal public setters like:

```java
// Not a standard public API on Java 17 HttpClient.Builder:
HttpClient.newBuilder().setTcpKeepAlive(true);
HttpClient.newBuilder().setHttpKeepAliveTimeout(30);
```

This **illustrates non-existent calls**, not compilable code. The JDK HTTP stack has its own connection management policy; do not infer from `Socket#setKeepAlive` that `HttpClient.Builder` must have the same API.

When specific TCP keepalive/HTTP idle pool tuning is required, pick a client/library/container with **official APIs** meeting your requirements, verify the version, and test on real connections. Avoid relying on uncommitted internal properties.

## 19. Java 17 HttpClient: Reusing One Client and Observing Responses

`java.net.http.HttpClient` supports HTTP/1.1 and HTTP/2 on JDK 17. Creating one reusable instance for HTTP calls lets the HTTP stack reuse connections.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HttpPersistenceClientDemo {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    public static void main(String[] args)
            throws IOException, InterruptedException {

        for (int i = 0; i < 3; i++) {
            HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("http://127.0.0.1:8080/health"))
                .timeout(Duration.ofSeconds(4))
                .header("Accept", "application/json")
                .GET()
                .build();

            HttpResponse<String> response = CLIENT.send(
                request, HttpResponse.BodyHandlers.ofString());

            System.out.printf(
                "iteration=%d, version=%s, status=%d, body=%s%n",
                i, response.version(),
                response.statusCode(), response.body());

            // Brief pause to compare reuse/idle during lab.
            Thread.sleep(1_000);
        }
    }
}
```

**Reading the output properly:**

- Using **one `HttpClient`** across three requests makes reuse **possible**, though it **does not guarantee** all use the exact same TCP socket.
- `HTTP_1_1` on the builder is a preference; `response.version()` reports the actual HTTP version.
- `BodyHandlers.ofString()` consumes the body appropriately for small responses, enabling release/reuse; large streaming bodies must be read/closed properly.
- A `200` response does not mean the connection necessarily stays open after body completion.
- `HttpRequest` timeout is not "TCP keepalive idle time".
- In labs, a cleartext HTTP endpoint simplifies observation; **never send real credentials over HTTP without TLS**.

### 19.1. Creating a New Client Per Request Destroys Reuse

Pattern to avoid:

```java
for (int i = 0; i < 1_000; i++) {
    HttpClient client = HttpClient.newHttpClient();
    // Send a single request then discard the client.
}
```

Many client instances can spawn many pools/sockets, hurting reuse and raising resource overhead. Applications should generally use **long-lived clients** with appropriate lifecycle management.

## 20. Local Java Lab Server: Observing New Connections and Keep-Alive

The JDK includes `com.sun.net.httpserver.HttpServer` (`jdk.httpserver` module) to create an **HTTP/1.1 lab server** on loopback. It is not an H2/H3 server.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public final class HttpKeepAliveLabServer {
    private static final AtomicInteger COUNTER = new AtomicInteger();

    private static void handle(HttpExchange exchange)
            throws IOException {
        try {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                exchange.sendResponseHeaders(405, -1);
                return;
            }

            String responseText = "{\"ok\":true,\"n\":"
                + COUNTER.incrementAndGet() + "}";
            byte[] body = responseText.getBytes(
                StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                "Content-Type", "application/json");
            exchange.getResponseHeaders().set(
                "Cache-Control", "no-store");

            System.out.printf(
                "remote=%s protocol=%s connectionField=%s%n",
                exchange.getRemoteAddress(),
                exchange.getProtocol(),
                exchange.getRequestHeaders()
                    .getFirst("Connection"));

            exchange.sendResponseHeaders(200, body.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(body);
            }
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0);
        server.createContext("/health",
            HttpKeepAliveLabServer::handle);
        server.setExecutor(Executors.newFixedThreadPool(4));
        server.start();

        System.out.println(
            "HTTP/1.1 lab server: http://127.0.0.1:8080/health");
    }
}
```

Compile/run **in a lab directory chosen by the learner**, not part of the current worker task:

```bash
javac --add-modules jdk.httpserver HttpKeepAliveLabServer.java
java --add-modules jdk.httpserver HttpKeepAliveLabServer
```

### 20.1. What to Observe

- The server prints remote IP:port for each request.
- If consecutive turns show the same remote ephemeral port on the same listening endpoint, it suggests TCP connection reuse in a simple lab.
- **Do not treat an identical remote port as absolute proof** in every NAT/proxy/port-reuse environment. Use packet captures or infrastructure connection IDs/logs for stronger verification.
- `exchange.getProtocol()` only reports the inbound HTTP protocol to the lab server; it does not reflect whether an external browser speaks H3 to a CDN.
- Try `Connection: close` and compare whether server/client open a new connection.
- This lab **does not run HTTP/2 PING or QUIC PING**, as JDK HttpServer is not an H2/H3 server.

### 20.2. Do Not Equate a Connection with a Handler Thread

An HTTP server can handle multiple requests over time on one connection, yet handler concurrency/worker pools are separate resources. A TCP keepalive ACK does not indicate a worker thread is free to serve requests.

## 21. curl: Distinguishing HTTP Reuse and TCP Keepalive via Commands

### 21.1. Check HTTP/1.1 Reuse Within One curl Process

```bash
curl --verbose --http1.1 \
  'http://127.0.0.1:8080/health' \
  'http://127.0.0.1:8080/health'
```

Curl can reuse the TCP connection between both URLs if server and client permit. Check verbose output for "connection reused" / "left intact" (wording varies by curl version). **Do not treat a single run as proof of reusability across all network paths.**

### 21.2. Signal Server to Close Connection at HTTP Layer

```bash
curl --verbose --http1.1 \
  -H 'Connection: close' \
  'http://127.0.0.1:8080/health' \
  'http://127.0.0.1:8080/health'
```

This is an **HTTP/1.1 header**. It changes close/reuse policy for the respective exchange; it is **not** the TCP socket option `SO_KEEPALIVE`.

### 21.3. Disable TCP Keepalive Probes While Keeping HTTP Reuse

```bash
curl --verbose --http1.1 --no-keepalive \
  'http://127.0.0.1:8080/health' \
  'http://127.0.0.1:8080/health'
```

curl's `--no-keepalive` **disables the TCP keepalive mechanism** on curl-managed sockets, **not equivalent** to HTTP `Connection: close`. Curl can still reuse the HTTP/1.1 connection where applicable.

**This is an important experiment:** if disabling TCP keepalive still shows HTTP connection reuse, you have direct visual proof the two concepts are independent.

### 21.4. Adjust TCP Keepalive Timing in curl When Supported

```bash
# Configures TCP keepalive probe timing; not an HTTP idle timeout.
curl --verbose --http1.1 --keepalive-time 30 \
  'https://api.example.test/v1/products/42'
```

`--keepalive-time 30` governs **TCP keepalive probe wait/cadence** per curl/libcurl and OS capability; it does not force an HTTP server to hold the HTTP connection for **30 seconds**. Setting a shorter time may still not trigger probes in this command if the transfer completes and the curl process exits before the socket sits idle long enough.

### 21.5. HTTP Version Must Also Be Checked

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version} total=%{time_total}\n' \
  --http2 'https://api.example.test/v1/products/42'
```

This prints the protocol curl **actually used** (against a real HTTPS endpoint). If curl uses h2, do not inject `Connection: keep-alive` into the H2 request to test persistence.

### 21.6. A Small But Important Caveat About Test Timing

If you pass two URLs in one curl invocation **back-to-back**, the socket may never sit idle long enough for TCP probes to fire. That test measures **HTTP connection reuse**, not TCP keepalive activity. Testing probes requires holding the connection idle long enough in a lab environment and observing packet/timer states.

### 21.7. Do Not Expose Secrets in Verbose/Trace Output

`curl --verbose`/`--trace` can print Authorization, cookies, and request URLs containing sensitive data. Run only against endpoints you are authorized to test and redact details before sharing logs.

## 22. Observing TCP Keepalive at OS/Network Level

### 22.1. Inspect Linux sysctl Read-Only

```bash
# Read values; do not alter system-wide configuration in this lab.
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
```

These are Linux **OS-level defaults/settings**; they do not prove a specific Java HTTP client enabled `SO_KEEPALIVE`. Verify socket options and practical packet/timer logs on that socket.

### 22.2. Inspect TCP Sockets/Timers

```bash
# Linux: check TCP socket state/timers if supported by the tool.
ss -tno
```

Output and privileges vary by OS/tool. An `ESTAB` socket **does not prove** application requests are succeeding; it is merely local TCP state.

### 22.3. Packet-Level Probe Observation

In an authorized capture lab, Wireshark or equivalent tools can classify "TCP Keep-Alive" and "TCP Keep-Alive ACK". Capturing TCP/TLS traffic reveals TCP headers/ACKs even when the HTTP body is encrypted by TLS.

Notes:

- Do not capture raw production traffic containing user data without authorization.
- TCP keepalive is a **TCP segment/ACK behavior technique**; do not look for an HTTP `Keep-Alive` header in the payload to prove OS probes.
- Some stacks use hardware offload/different timers, so host captures and network taps may not look identical.
- If no probes appear, check `SO_KEEPALIVE`, idle duration, and OS defaults before concluding "TCP keepalive is broken".

## 23. Spring Boot/Tomcat: HTTP Idle Differs from Session Timeout

In a Spring Boot application using **embedded Tomcat** (version-dependent), conceptual configs may separate:

```yaml
server:
  tomcat:
    # Time to wait for the next HTTP request on a keep-alive connection.
    keep-alive-timeout: 20s
    # Cap on HTTP requests per keep-alive connection.
    max-keep-alive-requests: 100
  servlet:
    session:
      # HTTP session inactivity duration, not socket idle.
      timeout: 30m
```

Check your **Spring Boot/Tomcat version and documentation** before using these properties. They are not "standard HTTP headers" and not every server stack supports identical property names. Settings can also behave differently behind a reverse proxy, with HTTP/2 connectors, or with custom containers.

### 23.1. Read Property Names Accurately

- `server.tomcat.keep-alive-timeout`: timeout policy of the **Tomcat HTTP connection connector** within supported implementation scope.
- `server.tomcat.max-keep-alive-requests`: request count policy per keep-alive connection/connector per implementation.
- `server.servlet.session.timeout`: **application/session inactivity**, distinct from TCP sockets.
- `spring.datasource.hikari.maximum-pool-size` if using HikariCP: **DB connection pool**, not HTTP keepalive.
- `HttpClient.connectTimeout`: **connection establishment time**, not socket idle time.

### 23.2. Why Not Copy Configurations Verbatim?

A system might:

- Run Netty/WebFlux instead of Tomcat.
- Terminate HTTPS at ingress so Tomcat only sees H1.
- Have an LB idle timeout shorter than 20s.
- Have thousands of idle connections where long timeouts waste resources.
- Use an HTTP client library with a separate lifecycle policy for outbound connections.

**Configurations must fit real infrastructure, not just match names from a tutorial.**

## 24. Boundary Between TCP Keepalive and HTTP Application Heartbeat

In subscription/streaming APIs, an **application-level heartbeat** is sometimes needed because the concern goes beyond whether a TCP socket still returns ACKs.

### 24.1. HEAD /health Is a Real HTTP Request

```http
HEAD /health HTTP/1.1
Host: api.example.test

```

Server may return:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

A health request:

- Needs a real network route and HTTP handler.
- May traverse auth, gateways, and cache/routing policies.
- Has an **HTTP status** like `200`/`204`/`503`.
- May hit origin or only edge depending on architecture.
- Measures application readiness at the level defined by the endpoint.
- Is not equivalent to a TCP keepalive probe.

If a health endpoint returns cached `200` at the CDN, it also **does not prove** the origin DB is healthy.

### 24.2. SSE Comment Heartbeat

With Server-Sent Events, a server may send comment lines to maintain stream/consumer progress:

```text
HTTP/1.1 response:
  Content-Type: text/event-stream

: heartbeat

event: notification
data: {"count":3}

```

On the wire, SSE uses properly formatted lines/newlines; the simple snippet only illustrates the payload. A `: heartbeat` comment is not TCP keepalive; it consists of **application bytes** inside a streaming HTTP response, helping detect consumer/proxy idleness per policy.

### 24.3. WebSocket Ping/Pong

If an application has upgraded to WebSocket (or established via a supported mechanism), the WebSocket protocol has **Ping/Pong control frames**. These are neither HTTP/2 PING nor QUIC PING, despite similar names.

### 24.4. Heartbeats Have Side Effects and Costs

Sending `GET /health` every second for 100,000 devices creates substantial load. You need rate/sampling/backoff, auth isolation, and specific policy goals. Sometimes you need **transport keepalive**, sometimes **application heartbeats**, and sometimes **no pinging** because new requests reconnect safely.

## 25. ALPN, Alt-Svc, and When TCP Keepalive Applies

An HTTPS origin may be reached via:

```text
HTTP/1.1 over TLS/TCP:
  ALPN: http/1.1
  TCP keepalive: usable

HTTP/2 over TLS/TCP:
  ALPN: h2
  TCP keepalive: usable
  HTTP/2 PING: usable if stack supports/enables it

HTTP/3 over QUIC/UDP:
  ALPN: h3 in TLS 1.3 integrated with QUIC
  TCP keepalive: not applicable
  QUIC PING: usable
```

`Alt-Svc: h3=":443"; ma=3600` can advertise an HTTP/3 alternative. It **does not turn an open HTTP/2 TCP connection into QUIC**, nor does it alter the SO_KEEPALIVE setting on the old TCP socket.

### 25.1. Actual Versions Per Hop

```mermaid
flowchart LR
    B["Browser"] -->|"h3 QUIC/UDP"| E["CDN Edge"]
    E -->|"h2 TLS/TCP"| G["Gateway"]
    G -->|"h1 TLS/TCP"| O["Java Origin"]
```

Result:

- Browser→CDN **has no TCP keepalive** because it uses h3/QUIC.
- CDN→gateway **can have TCP keepalive** and H2 PING.
- Gateway→origin **can have TCP keepalive** and HTTP/1.1 persistence.
- Spring origin seeing `request.getProtocol() = HTTP/1.1` does not contradict the browser using h3.

### 25.2. Do Not Use X-Forwarded-Proto as Proof of h3

`X-Forwarded-Proto: https` is scheme metadata across a proxy (when trusted). It **does not prove** ALPN `h3`. Inspect browser DevTools Protocol, curl `%{http_version}`, and per-hop logs to determine actual versions.

## 26. How Do Cache/ETag/304 Relate to Keep-Alive?

HTTP caching avoids sending requests or re-transferring entire bodies; however, **caching and keeping TCP/HTTP connections alive are two independent layers**.

### 26.1. Fresh Cache HIT

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN Cache
    participant O as Origin

    C->>E: GET /v1/products/42
    Note over E: Fresh cache HIT
    E-->>C: HTTP 200 + cached body
    Note over O: No origin request this turn
```

If a browser serves data from **browser memory cache**, there may be **no new network request** and thus no connection liveness to check at that moment.

### 26.2. Conditional GET

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v7"

```

Server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Cache-Control: public, max-age=60

```

`304` carries no response body; the cache uses the stored representation when valid. This reduces network bytes, yet does not automatically extend the TCP keepalive interval or change HTTP idle timers.

### 26.3. Keep-Alive Timeout Is Not Cache-Control max-age

| Field/mechanism | Definition |
| --- | --- |
| `Keep-Alive: timeout=5` | Hint regarding HTTP/1.x connection idle persistence per implementation |
| `Cache-Control: max-age=60` | HTTP response freshness |
| `ETag: "p42-v7"` | Representation validator |
| `If-None-Match` | Conditional request using validator |
| `Vary: Accept-Language` | Variant cache key/selection semantics |
| `Alt-Svc: ma=3600` | Lifetime of alternative-service advertisement |
| TCP `SO_KEEPALIVE` | Socket-level keepalive probes |

Do not treat a max-age value as "hold socket for 5 minutes" or assign an Alt-Svc TTL to sessions.

## 27. Redirects/Content Negotiation and Connection Reuse

### 27.1. Redirects May Need Another Connection

```http
HTTP/1.1 308 Permanent Redirect
Location: https://files.example.test/download/42
Content-Length: 0

```

If the client follows `Location`:

1. The client handles the `308` response and body per framing.
2. Creates a **new HTTP request** to `files.example.test`.
3. May need a new DNS/TCP/TLS/ALPN connection or an existing valid pooled connection.
4. TCP keepalive from the old connection **does not automatically apply to the new socket** unless configured by the library.
5. Credential scope, cookies, and Authorization must be verified.
6. `307`/`308` preserve method/body if followed automatically; `303` usually switches to GET except HEAD.

A redirect is **HTTP semantics**, not "the server sent a TCP keepalive".

### 27.2. Content Negotiation Does Not Depend on Connection

Two GETs to the same URL can differ:

```text
GET /v1/reports/7
Accept: application/pdf
Accept-Language: vi

GET /v1/reports/7
Accept: application/json
Accept-Language: en
```

A 20 MB PDF response and a 2 KB JSON response differ in transfer/stream hold time; an HTTP persistent connection can be reused once the body completes. `Vary` and `Content-Type` govern representation/caching; they **do not enable SO_KEEPALIVE**.

### 27.3. A Reused Connection Does Not Guarantee Unchanged Authorization

Every request must carry valid authorization. Reusing a TCP/TLS connection does not replace cookie/token checks; a reverse proxy can handle requests from multiple principals on a single connection. Never bind user permissions solely to a socket ID.

## 28. HTTP Errors vs. Transport Failures: Classification Table

| Phenomenon | Standard HTTP response status? | Interpretation |
| --- | --- | --- |
| HTTP `200` + complete body | **Yes** | Response succeeded |
| HTTP `204 No Content` | **Yes** | No response content |
| HTTP `304 Not Modified` | **Yes** | Revalidation; no body |
| HTTP `408 Request Timeout` | **Yes** if server generated | Server did not receive complete request in time per semantics |
| HTTP `421 Misdirected Request` | **Yes** | Target authority/connection routing unsuitable |
| HTTP `429 Too Many Requests` | **Yes** | Rate limit policy |
| HTTP `502 Bad Gateway` | **Yes** if gateway generated | Upstream failure response |
| HTTP `503 Service Unavailable` | **Yes** | Server/gateway temporarily unavailable |
| HTTP `504 Gateway Timeout` | **Yes** if gateway generated | Gateway timed out waiting for upstream |
| TCP keepalive probe failure | **Not inherently** | TCP liveness/transport error |
| TCP FIN | **Not inherently** | Graceful transport half-close |
| TCP RST | **Not inherently** | Reset/aborted transport connection |
| TLS handshake/certificate failure | **Not inherently** | TLS error before HTTP |
| HTTP/2 PING no ACK, connection timeout | **Not inherently** | H2 connection liveness failure |
| HTTP/2 `GOAWAY` | **Not inherently** | Protocol drain |
| QUIC PING/ACK failure | **Not inherently** | QUIC transport/path error |
| QUIC `CONNECTION_CLOSE` | **Not inherently** | QUIC connection closing |

### 28.1. Connection Close Is Not HTTP 408

A server can close an idle HTTP connection **without sending HTTP `408`**. `408` is an HTTP status returned when the server explicitly generates a response for a timed-out request per semantics. Do not instinctively map TCP FIN to `408`.

### 28.2. Gateway 502/504 Is Just One Possible Reaction

When a gateway encounters a stale upstream connection or timeout, it can generate `502`/`504` **if it can still send a valid HTTP response downstream**. If the downstream connection has also died, the client may see only a network exception.

### 28.3. Status 200 Before Stream Reset Is Not Enough

If a server sends `:status=200` on H2/H3 and then the connection/stream resets before the body completes, the client must treat the transfer as **incomplete**, even though HTTP headers contained `200`. Check HTTP/2 END_STREAM, QUIC FIN, Content-Length if present, and contract integrity checks.

### 28.4. "Status 0" Is Usually a Client Convention

An SDK may represent a network error as `status=0`, yet **HTTP has no status code 0**. Logs must separate transport failures from real HTTP statuses.

## 29. Retrying After a Stale Connection: Be Careful with POST

An HTTP/1.1 client reuses an idle socket and sends `POST /v1/orders`. No response comes back due to a TCP reset/path failure. There are at least two possibilities:

1. The request never reached the origin.
2. The origin received/committed it and the response was lost.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Database

    C->>G: POST /v1/orders on pooled connection
    G->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: COMMIT OK
    Note over C,G: Network socket reset / response lost
    O-->>G: HTTP 201 Created + Location
    Note over C: Business outcome uncertain despite not receiving 201
```

### 29.1. Retry Safety by Method/Contract

| Method | HTTP semantics | Retry when response lost |
| --- | --- | --- |
| `GET`/`HEAD` | Safe and idempotent | Usually retryable within budget if endpoint honors semantics |
| `PUT` | Idempotent per intended effect | Consider ETag/`If-Match` and side effects |
| `DELETE` | Idempotent per intended effect | Different status across attempts can still be valid |
| `POST` | Not idempotent by default | **Do not retry blindly**; server-backed idempotency/reconciliation |
| `PATCH` | Not idempotent by default | Depends on patch contract |
| Pool acquire timeout **confirmed before send** | Request did not hit network on that attempt | Bounded retry/requeue can be considered without overload |

### 29.2. Idempotency-Key

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: create-order-req-001

{"productId":42,"quantity":1}
```

This field works **only when the API/server genuinely supports and implements** idempotency semantics: persisting outcomes, binding payload/key/TTL, and handling concurrent duplicates. TCP keepalive **does not** make POST idempotent.

### 29.3. Retry Budgets and Reconnect Storms

When an LB idle timeout hits 10,000 clients simultaneously with stale connections, immediate retries without backoff can spark a connection/handshake burst:

- Cap retry attempts.
- Exponential backoff + jitter.
- Set a total deadline.
- Apply admission control/bounded queues.
- Avoid multiplicative retries across client/gateway/service layers.
- For write operations, guarantee idempotency or reconcile.
- Enable probing only at sustainable scale and frequency.

**Keeping one connection alive at all costs** is less important than **ensuring correct operations without overloading resources**.


## 30. Incident Diagnosis: First Request Succeeds, Request After Idle Fails

A real-world scenario often mislabeled a "keep-alive bug":

```text
12:00:00  Client opens TCP/TLS to api.example.test:443.
12:00:00  GET /v1/products/42 → HTTP 200.
12:00:01  Client puts connection into idle pool.
12:01:01  GET /v1/products/43 → connection reset/timeout.
12:01:01  Client creates new connection.
12:01:02  GET /v1/products/43 → HTTP 200.
```

The **only** initial conclusion is: the error correlates with **reuse after idle**. We do not yet know who closed the connection, whether the client knew beforehand, whether TCP keepalive was enabled, or whether the request reached the origin.

### 30.1. Start from the Timeline, Not from Headers

Collect:

1. When the connection was created, remote IP:port/route.
2. How many requests the connection had served and whether response bodies completed.
3. When it went idle and total idle duration.
4. Client pool reuse decision: existing connection or newly created.
5. TCP FIN/RST/timeout, TLS alert, or QUIC close.
6. Actual HTTP version of the hop: H1/H2/H3.
7. Whether there are intermediary proxies/LBs/NATs and their idle timers.
8. Whether the new request sent HEADERS or was blocked before send.
9. Whether origin/gateway saw the new request.
10. Whether failure occurred during handshake, send, first byte, or mid-body.
11. Whether the server decided/logged closing the connection due to idle policy.
12. Whether the method has side effects; whether retries are implemented safely.

### 30.2. Separate Three Different Outcomes

| Observation | Priority hypothesis | What to check |
| --- | --- | --- |
| Client receives FIN while idle | Peer actively closed connection | HTTP idle timeout/TTL/graceful shutdown |
| Client only sees RST upon reuse | Stale connection, reset by peer/intermediary | Packet captures, LB logs, socket state |
| Client waits long then times out | NAT/firewall blackhole, packet loss, or response timeout | TCP retransmissions, route, connect/read timers |
| Client hasn't sent request due to pending queue | Connection pool exhausted | Leased/idle/pending metrics, body lifecycle |
| Client hits `401`/`403` on reused connection | Auth/session/authorization | Cookie/token policy, not TCP keepalive |
| Client gets `503` with valid body | HTTP service unavailable | Gateway/origin capacity; don't assume keepalive |
| Client sees h3 and QUIC close | QUIC/HTTP3 lifecycle | QUIC max_idle_timeout, PING/path, don't use SO_KEEPALIVE |
| HTTP/2 PING timeout | H2 peer/frame processing unresponsive | Event loop, H2 PING policy, TCP state |
| HTTP/2 TCP ACKs still arrive, request times out | Transport responsive yet app slow | Handler, DB, upstream pool/locks |

### 30.3. Do Not "Fix" Every Case with "keepalive timeout = 1 hour"

Setting one side excessively long can:

- Increase idle sockets/FDs/memory.
- Fail to defeat shorter LB/NAT timeouts.
- Retain connections to old backends during rolling deployments.
- Increase stale reuse risk without validation.
- Retain useless resources longer when networks fail.
- Fail to fix a hung application endpoint.

Conversely, overly short TTL/idle causes constant TCP/TLS handshakes. **Tuning is a measurable trade-off**; no single value fits every topology.

## 31. Useful Logging and Metrics Models

To distinguish connection errors from request errors, separate **per-connection** and **per-request** telemetry.

### 31.1. Logging a Request Through the Pool

```text
timestamp:       2026-11-29T00:00:00Z       (illustrative)
trace_id:        11f0...                    (truncated)
method:          GET
url_path:        /v1/products/42
client_http:     HTTP/1.1
pool_route:      https://api.example.test:443
pool_reused:     true
connection_id:   conn-a1                   (internal ID)
connection_age:  120s
idle_duration:   45s
acquire_wait:    2ms
connect_time:    0ms                       (reuse)
request_sent:    true
headers_received:false
transport_error: connection_reset
http_status:     null
retry_attempt:   1
```

These fields are a **telemetry design sample**, not a standard Java or proxy format. `http_status:null` denotes **no status received**, not HTTP status 0.

### 31.2. Logging a Request Succeeding via Reconnect

```text
timestamp:       2026-11-29T00:00:01Z
trace_id:        11f0...
method:          GET
pool_reused:     false
connection_id:   conn-a2
connect_time:    20ms
tls_time:        35ms
client_http:     HTTP/2
request_sent:    true
http_status:     200
response_complete:true
total_duration:  90ms
```

The output shows the retry request **ran on another connection and succeeded**. It **does not prove** the first request definitely never reached the origin; `GET` is usually retryable per semantics, whereas `POST` requires verifying transaction outcome.

### 31.3. Metrics to Track

| Group | Metrics |
| --- | --- |
| HTTP client pool | total/max, leased, idle, pending acquire, acquire latency |
| Connection reuse | reuse rate, connection age, idle duration before failure, create/close rate |
| Transport | TCP FIN/RST, retransmissions, established sockets, TLS failures |
| TCP keepalive | SO_KEEPALIVE state, OS timers, probes sent/ACKed/failed where telemetry exists |
| HTTP/2 | active streams, SETTINGS limit, PING RTT/failure, GOAWAY |
| HTTP/3/QUIC | max idle timeout, PING/path events, connection close code, RTT/loss |
| Gateway/LB | frontend vs upstream idle timeouts, connection churn, 502/504 |
| Origin | handler latency, worker saturation, DB pool wait |
| HTTP semantics | status distribution, method, response complete, cache HIT/MISS |
| Reliability | retry attempts, backoff, duplicate/idempotency-key hits |
| Capacity | CPU, file descriptors, memory, opened/idle connections |

### 31.4. Do Not Collect Secrets in Logs

Request paths may contain sensitive IDs; headers like `Authorization`, `Cookie`, and query params can leak tokens. Store only necessary metadata, redact per policy, and restrict telemetry access.

### 31.5. One Responsive Socket Does Not Prove the Origin Route Is Healthy

If the CDN returns an H2 PING ACK to the browser, the gateway→origin connection might still be broken. If client TCP keepalive is ACKed by the edge, the origin DB might be down. Metrics must record the **hop** reflected by the measurement.

## 32. Controlled Comparison Test: Disable TCP Keepalive, Keep HTTP Reuse

A way to verify mechanisms without changing system-wide settings:

### 32.1. Run the Local H1 Server

Use `HttpKeepAliveLabServer` from Section 20.

### 32.2. Test with Default curl

```bash
curl --verbose --http1.1 \
  'http://127.0.0.1:8080/health' \
  'http://127.0.0.1:8080/health'
```

Observe whether the connection is reused.

### 32.3. Disable TCP Keepalive

```bash
curl --verbose --http1.1 --no-keepalive \
  'http://127.0.0.1:8080/health' \
  'http://127.0.0.1:8080/health'
```

Expected in normal conditions: **the HTTP connection can still be reused**, because `--no-keepalive` only affects TCP probes and does not disable HTTP/1.1 persistence.

### 32.4. Disable HTTP Reuse for the Exchange via Close Option

```bash
curl --verbose --http1.1 \
  -H 'Connection: close' \
  'http://127.0.0.1:8080/health' \
  'http://127.0.0.1:8080/health'
```

Expected: peer/client closes the connection after the corresponding response, and the next request uses a different connection. If behavior differs, inspect **actual request/response headers and library/proxy behavior** rather than looking only at flags.

### 32.5. Lab Conclusion

| Test | TCP keepalive | HTTP/1.1 persistence | What to distinguish |
| --- | --- | --- | --- |
| Default curl | Depends on build/OS | Reusable | Baseline |
| `--no-keepalive` | TCP probes disabled by curl | Still reusable | TCP liveness differs from reuse |
| `Connection: close` | Does not directly alter socket option | Not kept persistent after exchange | HTTP lifecycle differs from TCP probes |

**This lab does not prove probes actually appeared.** Observing keepalive packets requires holding the socket idle long enough, enabling the socket option on that exact connection, and capturing in an authorized environment.

## 33. Counter-Test: Enable TCP Keepalive, Yet HTTP Server Can Still Close

Create two idle durations in a well-controlled lab:

1. HTTP server has a **short idle timeout** (e.g., 10 seconds).
2. Client enables TCP `SO_KEEPALIVE` with a **late first probe** (e.g., 60 seconds).
3. Send the first GET, then sit idle for 15 seconds.
4. Observe the server closing with FIN/close per policy, or reset depending on transport/OS.
5. Client sends the next GET and checks whether a new connection opens.
6. Conclusion: TCP keepalive **does not force** the server to hold the HTTP connection for 60 seconds.

Next, test an LB/NAT device with a shorter idle cutoff than the server and see who closes first. Do not modify production sysctls to practice; use a test environment.

## 34. Choosing a Strategy by Workload

### 34.1. Short JSON APIs, Frequent Requests

E.g., continuous service-to-service GET/POST:

- Shared HTTP client instance/pool.
- HTTP/1.1 persistent reuse or HTTP/2 multiplexing.
- Idle eviction/TTL aligned with LB/server.
- Reasonable total request deadlines and timeouts.
- Very frequent TCP keepalive is not strictly necessary, since **application traffic is already frequent**.
- Safe GET retries with budget; POST needs idempotency.

### 34.2. Infrequent APIs, Hours Apart

You can **close idle connections early** and reopen on demand; this pays a handshake cost yet avoids thousands of idle sockets/probes. If calling an API every 3 hours, configuring 15-second TCP keepalive on an idle socket for 3 hours is sometimes an unnecessary cost.

### 34.3. Long-Lived SSE/WebSocket/Subscriptions

- Long-lived streams/connections per contract.
- Specify **application-layer heartbeats/liveness** if detecting lost subscribers or complying with proxy idle rules is desired.
- TCP keepalive/HTTP2 PING/QUIC PING can supplement, but do not replace message-level progress.
- Enforce backpressure, max clients, cancellation, authentication refresh, and buffer caps.
- "Idle" timeouts must suit streaming semantics rather than blindly copying JSON GET values.

### 34.4. Mobile/IoT on Changing Networks

- QUIC/HTTP3 has path/connection migration mechanisms where supported, unlike TCP.
- Cellular NATs/firewalls have distinct timeouts, and probes consume battery.
- Balance app heartbeats, radio wakeups, and realtime needs.
- Do not force holding TCP sockets forever; reconnecting/resuming with tokens/idempotency may fit better.

### 34.5. Systems Requiring Rolling Deployments

- Set connection TTL/draining behavior so pools do not pin to old backends forever.
- HTTP/2 GOAWAY/H3 GOAWAY per protocol stops accepting new streams.
- Clients keep retry/fallback budgets without multiplying load.
- Use liveness/readiness health checks for LB routing, not TCP keepalive ACKs as readiness.
- Monitor connection churn after deployment.

## 35. Anti-Patterns and Fixes

### 35.1. "Enabling TCP keepalive means it will never time out"

**Wrong:** OS probes do not override server HTTP idle timeouts, LB policies, or read deadlines.

**Right:** Check who closes, when, and on which hop; use idle eviction/reconnect and probes for specific goals.

### 35.2. "Add a Keep-Alive header in HTTP/2"

**Wrong:** H2/H3 forbid H1.x connection-specific fields; it can make messages malformed.

**Right:** Use the protocol stack and PING/idle policies of H2/H3; do not send H1 hop-by-hop headers.

### 35.3. "Use TCP keepalive to stay logged in"

**Wrong:** Session expiration/token validity belong to the application/security layer.

**Right:** Design safe session refresh/auth flows without binding user identity to a socket.

### 35.4. "Ping every second on all connections"

**Wrong:** Can trigger load, battery/CPU cost, and proxy abuse protections.

**Right:** Identify failure-detection requirements and LB/NAT deadlines; pick a reasoned cadence with jitter if needed.

### 35.5. "Retry POST immediately upon connection reset"

**Wrong:** The server may already have committed before the response was lost.

**Right:** Server-supported idempotency keys, transaction reconciliation, and retry budgets.

### 35.6. "A 200 response guarantees the connection is reusable"

**Wrong:** The body may be incomplete, or the server may send `Connection: close` or GOAWAY/drain.

**Right:** Consume/close the body per library contract; check framing and connection state.

### 35.7. "TCP ESTABLISHED means the app server is healthy"

**Wrong:** The kernel still ACKs during an application deadlock.

**Right:** HTTP readiness checks, request deadlines, and handler/upstream metrics.

### 35.8. "Tuning just one hop is enough"

**Wrong:** Browser→CDN H3, CDN→gateway H2, and gateway→origin H1 have separate connections/timers.

**Right:** Draw the topology, measure each hop, and tune with the right owner.

## 36. 16-Step Diagnostic Checklist

1. **Identify the actual HTTP version** on the failing hop: H1, H2, or H3.
2. **Identify the socket/connection/stream**: was it reused?
3. **Collect the timeline**: connection creation, last activity, idle duration, request send, response end.
4. **Distinguish unsent requests from sent requests**; especially when considering retries.
5. **Inspect HTTP/1.1 headers**: `Connection: close`, historical `Keep-Alive` hints, `Content-Length`/`chunked` framing.
6. **Inspect body lifecycle**: was the response properly consumed/closed/cancelled?
7. **Inspect the client pool**: idle/leased/pending, TTL, eviction, stale validation.
8. **Check the TCP socket option**: was `SO_KEEPALIVE` actually enabled on that socket?
9. **Check OS keepalive timing**: idle, interval, count; do container/host settings differ?
10. **Compare server/LB/NAT/firewall idle timeouts**: which device has the lowest cutoff?
11. **Check FIN/RST/blackholes** via authorized logs/packet captures.
12. **If H2**: check HTTP/2 PING ACK, GOAWAY, stream state, and TCP loss/flow control.
13. **If H3**: check QUIC idle timeout, PING/path validation, congestion; do not use TCP SO_KEEPALIVE.
14. **Separate HTTP statuses from transport errors**; distinguish `408`/`502`/`504` from TCP resets.
15. **Verify auth/cache/redirect/session**: do not misattribute `401`/`304` or redirects as keepalive issues.
16. **Measure after changes**: reuse rate, reconnects/s, request p95/p99, error rate, probes/connection, CPU/FD, retries, duplicate operations.

### 36.1. Quick Decision Tree

```mermaid
flowchart TD
    A["Request after idle fails"] --> B{"Real HTTP response status?"}
    B -->|"Yes"| C["Classify HTTP semantics: 401/408/429/502/503/504..."]
    B -->|"No"| D{"Was request sent?"}
    D -->|"No"| E["Pool/acquire/connect/TLS/QUIC diagnostics"]
    D -->|"Yes or unsure"| F{"Actual transport?"}
    F -->|"TCP H1/H2"| G["FIN/RST/retransmission, SO_KEEPALIVE, LB idle, H2 PING"]
    F -->|"QUIC H3"| H["QUIC idle, PING, path, CONNECTION_CLOSE, ALPN"]
    C --> I["Verify body completeness and outcome"]
    E --> I
    G --> I
    H --> I
    I --> J{"Method has side effects?"}
    J -->|"Yes"| K["Idempotency/reconcile before retry"]
    J -->|"No"| L["Bounded retry per request policy"]
```

The decision tree is an investigative framework; **it does not turn an unknown-cause timeout into proof of committed or uncommitted state**.

## 37. Common Misconceptions

- **"HTTP keep-alive and TCP keepalive are the same thing."** False: HTTP reuse vs TCP liveness probes.
- **"`Connection: keep-alive` forces the server to keep the connection forever."** False.
- **"HTTP/1.1 must send `Connection: keep-alive` on every request."** False: persistent by default when eligible.
- **"HTTP/1.0 is persistent by default like HTTP/1.1."** False.
- **"`Keep-Alive: timeout=5` is the user session expiration time."** False.
- **"`Keep-Alive: max=100` is a limit of 100 requests/second."** False.
- **"`Connection: close` means the server returned error 500."** False.
- **"A client sending `Connection: close` causes all upstream connections to close."** False: hop-by-hop.
- **"Putting a Keep-Alive header in HTTP/2 enables H2 persistence."** False: connection-specific fields must not be sent.
- **"HTTP/3 uses TCP keepalive."** False: HTTP/3 runs over QUIC/UDP.
- **"HTTP/2 PING and TCP ACK are the same packet."** False: H2 frame vs TCP segment-level ACK.
- **"QUIC PING is HTTP GET /health."** False: QUIC transport frame.
- **"TCP keepalive sends a small HTTP request body."** False.
- **"TCP keepalive succeeding proves the DB is healthy."** False.
- **"TCP ACK from the edge proves the origin can process requests."** False.
- **"Enabling SO_KEEPALIVE sets the response timeout."** False: different timers.
- **"TCP retransmission is a keepalive probe."** False.
- **"When TCP is idle, probing once always detects every failure."** False: OS interval/count/network policies.
- **"NAT definitely extends mappings upon seeing a keepalive probe."** Not guaranteed.
- **"Client and server idle timeouts must be equal."** No such rule exists.
- **"A reusable connection means it must be reused."** False: pool/server policies may close it.
- **"TLS session resumption is HTTP persistent connection."** False.
- **"One socket must bind to one user session."** False.
- **"An old TCP connection closing means the user logged out."** False.
- **"A still-valid cookie/token means the socket stays alive."** False.
- **"`Cache-Control: max-age=60` keeps the socket open 60 seconds."** False.
- **"`Alt-Svc: ma=3600` is a TCP keepalive interval."** False.
- **"`304 Not Modified` carries a full response body without needing keepalive."** False: 304 carries no body.
- **"`Connection: close` in H1 solves H2 GOAWAY."** False: protocol-specific.
- **"Java Socket#setKeepAlive applies to other HttpClient sockets."** False.
- **"JDK 17 HttpClient.Builder has standard setTcpKeepAlive."** False.
- **"`curl --no-keepalive` disables HTTP/1.1 reuse."** False: it disables TCP keepalive, not equivalent to HTTP close.
- **"`curl -H 'Connection: close'` configures OS TCP probes."** False.
- **"TCP ESTAB on Linux always proves the response will arrive."** False.
- **"Because the browser uses h3, it must have TCP SO_KEEPALIVE."** False.
- **"HTTP/2 PING ACK guarantees HTTP 200 from a business endpoint."** False.
- **"`408` is a mandatory signal of idle socket closure."** False.
- **"`502` is another name for TCP reset."** False: a gateway may generate HTTP response 502.
- **"HTTP `200` headers mean the full body was received."** False.
- **"Retrying POST after a stale socket is always safe."** False.
- **"The more frequent the probes, the better the system."** False: overhead/battery/limits can climb.

## 38. Self-Check Exercises

**Scenario A.** An HTTP/1.1 response lacks `Connection: keep-alive` yet has complete body framing and no `Connection: close`. Can the connection be reused?

**Scenario B.** An HTTP/1.0 client does not send keep-alive extensions. Should it by default expect a persistent connection like H1.1?

**Scenario C.** An H1 response has `Connection: close` yet status `200`. Is that an HTTP failure?

**Scenario D.** Server sends `Keep-Alive: timeout=5, max=100`. Can the client rely on the server holding the socket for exactly 5 seconds and allowing 100 more requests?

**Scenario E.** Browser→edge uses H1 with `Connection: close`, edge→origin is a pooled H2 connection. Must the edge close the upstream H2 connection too?

**Scenario F.** Client sends `Connection: keep-alive` in HTTP/2 HEADERS. Is this a valid way to enable persistence?

**Scenario G.** Does TCP `SO_KEEPALIVE=true` automatically send `GET /health` and receive status `200`?

**Scenario H.** Does Java `Socket.setKeepAlive(true)` automatically configure `HttpClient.Builder` keepalive for all outbound requests?

**Scenario I.** Linux has a large `tcp_keepalive_time` while the LB idle cutoff is very short. Will TCP probes arrive in time to prevent stale sockets?

**Scenario J.** A TCP keepalive probe is ACKed while the Spring handler is stuck waiting on DB. What is proven and what is not?

**Scenario K.** An H1 connection receives a `Content-Length: 1000000` response and the application only reads 50 bytes. Can it return the connection to the pool immediately by default?

**Scenario L.** An H1 response has a chunked body ending with chunk `0`. Is that a sign the TCP socket must close?

**Scenario M.** Client explicitly closes an H1 response body before EOF. Is the socket guaranteed to remain reusable?

**Scenario N.** Client uses HTTP/2 over TLS/TCP. Can both TCP keepalive and HTTP/2 PING exist simultaneously?

**Scenario O.** H2 PING ACK responds. Is route `/v1/orders` guaranteed to return HTTP `200`?

**Scenario P.** An H2 connection receives GOAWAY. Does that mean all active requests receive HTTP `503`?

**Scenario Q.** HTTP/3 runs over QUIC/UDP. Is TCP `SO_KEEPALIVE` needed to maintain this connection?

**Scenario R.** QUIC PING is ACKed. Does that mean the auth token is still valid?

**Scenario S.** An H3 client has not received the request body because flow-control `MAX_STREAM_DATA` ran out. Is this a TCP keepalive failure?

**Scenario T.** Server actively sends FIN after a complete HTTP response when idle. Could this be normal behavior?

**Scenario U.** NAT deletes state and drops packets; client sees neither FIN nor RST. How might symptoms differ from a graceful close?

**Scenario V.** Client sends GET on a stale socket and receives TCP RST before an HTTP response. Is any standard HTTP status code required to accompany RST?

**Scenario W.** HTTP `408 Request Timeout` is sent by the server. Is that a TCP keepalive probe failure packet?

**Scenario X.** Gateway sends `504 Gateway Timeout` because upstream did not respond. Did the browser receive an HTTP status?

**Scenario Y.** `curl --no-keepalive --http1.1` sends two sequential GETs in the same invocation. Is the HTTP connection still eligible for reuse?

**Scenario Z.** `curl -H 'Connection: close' --http1.1` changes OS TCP probe timings or HTTP connection lifecycle?

**Scenario AA.** An app sends GET every 100 ms. Must a TCP keepalive probe after 30s idle fire steadily during active HTTP data traffic?

**Scenario AB.** Client holds 100,000 idle sockets and sends PING every second. Name two trade-offs.

**Scenario AC.** Spring session timeout=30m, Tomcat keep-alive timeout=20s. Client goes idle for 40s then sends a request with a valid cookie. What can happen to connection/session?

**Scenario AD.** A CDN cache HIT serves `GET /products/42`. Must the origin receive a new TCP request?

**Scenario AE.** Server returns `304 Not Modified`. Does a response body exist? Is it directly tied to TCP keepalive?

**Scenario AF.** An HTTP `308 Location` redirects to another host. Does the old origin's TCP keepalive automatically apply to the new destination socket?

**Scenario AG.** Browser uses H3 to edge, edge uses H2 to gateway, gateway H1 to origin. On which hops must keepalive be measured?

**Scenario AH.** Does `X-Forwarded-Proto: https` prove the client used HTTP/3?

**Scenario AI.** Client receives `:status=200` on H2 then the stream resets before END_STREAM. Should the body be considered complete?

**Scenario AJ.** `POST /orders` committed, yet the response was lost due to a stale connection. What risk does immediate retry without idempotency carry?

**Scenario AK.** Pool acquire timeout happens before sending the request. Can we conclude the origin generated an error response?

**Scenario AL.** Server TCP ACKs work yet the application event loop is deadlocked. Which layer's liveness health check detects this better?

**Scenario AM.** After 35s idle, new requests frequently fail when the LB idle timeout is 30s and TCP first probe is 120s. What three approaches should be examined?

**Scenario AN.** Why doesn't increasing `Cache-Control: max-age` automatically fix a stale pooled socket?

### Suggested Answers

1. **A:** Potentially yes. HTTP/1.1 is persistent by default when message framing/peer policy are valid; no `Connection: keep-alive` header is needed.
2. **B:** No. HTTP/1.0 is generally not persistent by default; extensions require mutual support.
3. **C:** No. `200` indicates HTTP success; `close` expresses not keeping the connection reusable.
4. **D:** No. Values are hints/implementation-specific and can be superseded by other timeout/capacity policies.
5. **E:** No. Hop-by-hop: the edge manages upstream connections separately.
6. **F:** No. HTTP/2 prohibits H1.x-style connection-specific fields.
7. **G:** No. SO_KEEPALIVE generates TCP probes/ACKs, carrying no HTTP method/path/status.
8. **H:** No. It applies only to the Socket object you configured.
9. **I:** Usually not; the first probe arrives too late relative to the cutoff. Verify actual config/path/OS behavior.
10. **J:** TCP peer/path responds; it does not prove handler/DB and HTTP responses are healthy.
11. **K:** No. The body is unfinished; the lease/socket may not be reusable yet.
12. **L:** No. The zero chunk terminates the message body; the connection can remain persistent.
13. **M:** No. The library may have to close the H1 connection instead of reusing it.
14. **N:** Yes. They operate at two layers and do not replace each other.
15. **O:** No. PING ACK does not guarantee the business endpoint.
16. **P:** No. GOAWAY serves draining and does not mandate returning `503` to active streams.
17. **Q:** No. H3/QUIC does not use TCP; QUIC has its own PING/idle timeout.
18. **R:** No. QUIC ACK is transport liveness, not token validation.
19. **S:** No. That is QUIC flow control, distinct from TCP keepalive.
20. **T:** Yes. Idle closing can be normal policy rather than a business error.
21. **U:** The client may see local ESTAB, then subsequent requests hang/retransmit and time out rather than seeing FIN promptly.
22. **V:** No. TCP RST is a transport event without a mandatory HTTP status.
23. **W:** No. 408 is an HTTP response status, not a TCP probe.
24. **X:** Yes. If the gateway actually constructs and sends a `504` response to the browser, that is an HTTP status; distinct from a raw network timeout.
25. **Y:** Potentially yes. `--no-keepalive` disables TCP keepalive; HTTP persistence remains independent.
26. **Z:** Changes HTTP/1.1 close/reuse semantics; does not configure OS TCP probes.
27. **AA:** No. While application traffic is active, TCP is not idle per keepalive rules.
28. **AB:** Packet/CPU/memory/battery cost, network/NAT/abuse limits, and reconnect/failure storms.
29. **AC:** Tomcat may close the TCP connection after 20s idle; the next request uses another connection while the session can still be valid per cookie/session policy.
30. **AD:** No. A cache HIT can be satisfied without calling the origin.
31. **AE:** `304` carries no body and relates to HTTP cache revalidation; it does not tune TCP keepalive.
32. **AF:** No. Redirect creates a request to a new authority; the destination's socket/connection policy applies separately.
33. **AG:** Browser–edge QUIC idle/PING; edge–gateway H2 PING/TCP; gateway–origin H1 persistence/TCP; measure per hop.
34. **AH:** No. The `https` scheme does not prove ALPN `h3`.
35. **AI:** No. Status 200 headers are insufficient; the body was cut short before stream completion.
36. **AJ:** Creating duplicate orders; requires a server-backed idempotency key or reconciliation.
37. **AK:** No. The request may not have reached the network; do not fabricate an HTTP status.
38. **AL:** HTTP application readiness/request deadlines/handler metrics are more suitable than TCP ACKs.
39. **AM:** Client idle eviction shorter than LB; tune timeouts/keepalive probes per policy if appropriate; verify LB/NAT/path and safe reconnect/retry.
40. **AN:** `Cache-Control` governs representation freshness, not TCP socket state.

## 39. Normative References Worth Knowing

| Document | Aspect to verify |
| --- | --- |
| [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) | Persistent connections, message framing, connection-specific fields |
| [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) | Methods, statuses, redirects, connection semantics, and HTTP fields |
| [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) | Streams, PING, GOAWAY, and prohibition of connection-specific headers |
| [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) | HTTP/3 over QUIC, request streams, and header requirements |
| [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000) | QUIC PING, idle timeout, streams, connection close |
| [RFC 9293 — TCP](https://www.rfc-editor.org/rfc/rfc9293) | TCP transport behavior, keepalive, and connection state |

RFCs explain the **protocol**; default timeout values, connection pool behavior, and socket option APIs must still be verified against the exact **JDK/library/server/OS version** in use.

---

**Remember:** **HTTP keep-alive** is the ability to **keep and reuse an HTTP connection** for subsequent request–responses: HTTP/1.1 is **persistent by default** when framing and policy allow, `Connection: close` signals no reuse, and `Keep-Alive: timeout=...` is only an implementation-specific HTTP/1.x hint/extension. **TCP keepalive** consists of **TCP stack `SO_KEEPALIVE` probes when a socket is idle**, used to detect certain unresponsive paths; it **does not send HTTP requests, keep user sessions alive, force servers/LBs to retain sockets, or prove business handlers are healthy**. HTTP/2 over TCP has its own **HTTP/2 PING** and can simultaneously use TCP keepalive; HTTP/3 over QUIC/UDP **does not use TCP keepalive**, instead having **QUIC PING/idle timeouts**. When a post-idle request fails, determine **protocol/hop, idle duration, who closed first, FIN/RST/blackhole, connection reuse, body completion, and whether the request reached the origin**. Never treat TCP reset as an HTTP status; **do not retry POST unconditionally** when the response may have been lost after commit.
