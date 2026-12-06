# DNS, Connection, TLS Costs and the Effects of Connection Reuse

Two HTTP requests to the same API with identical bodies can take vastly different amounts of time. **The first time**, the client must resolve the server address, establish a transport connection, and authenticate the HTTPS channel before sending the request. **The next time**, the client can send over an already open connection, skipping most of those steps. In an interface making many small API calls, repeatedly creating new connections alone can inflate total latency and add load to the client, gateway, and server.

The lesson **"DNS, Connection, TLS Costs and the Effects of Connection Reuse"** belongs to the **Performance** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. We trace the URL → DNS → TCP or QUIC → TLS → HTTP request/response journey, explaining **cold connections**, **warm connections**, session resumption, connection pooling, HTTP/1.1 keep-alive, HTTP/2 multiplexing, and HTTP/3; and practice measuring with `curl`, Java 17, and the browser Performance API. The material connects URLs, methods, statuses, headers, bodies, redirects, caching, timeouts, and transport errors to evaluate performance with proper semantics.

## 1. An HTTP Request Costs More Than Business Processing Time

Take the same logical request:

```http
GET /catalog/items/SKU-42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Phases that may participate:

```mermaid
flowchart LR
    U["Client has URL"] --> D["DNS: name → address"]
    D --> C["Transport setup: TCP or QUIC"]
    C --> T["TLS: auth, security keys"]
    T --> W["Send HTTP request"]
    W --> G["CDN / gateway / app / DB"]
    G --> R["Response status + headers"]
    R --> B["Read full body"]
    B --> P["Decode / parse / validate"]
    P --> X["Use result"]
```

Not every request traverses the entire diagram:

- DNS may already be cached, or the endpoint uses a direct IP.
- A connection may **already be open** and still usable.
- TLS may be reused over an **established channel**, or newly set up using **session resumption**.
- A proxy may terminate TLS and open a separate connection to the origin.
- An HTTP cache may return a response directly without calling the origin.
- HTTP/3 uses QUIC, where TLS 1.3 is integrated into the transport handshake with **no separate TCP handshake step**.
- A single navigation/redirect can trigger **multiple** HTTP exchanges, even across multiple origins.

### Estimation Formula for a TCP + HTTPS Path

To analyze an initial exchange over TCP, you can picture:

\[
T_{\text{total}}
\approx T_{\text{pool}}
+ T_{\text{DNS}}
+ T_{\text{TCP}}
+ T_{\text{TLS}}
+ T_{\text{upload}}
+ T_{\text{upstream}}
+ T_{\text{download}}
+ T_{\text{parse}}
\]

This is only a **decomposition model for learning**, not a strict equality: some phases can overlap, run in parallel, hit cache, involve retries/redirects, or differ by protocol. For QUIC/TLS in HTTP/3, do not add `T_TCP` and `T_TLS` as two sequential handshakes.

**Measure at the same boundary.** `Server handler duration=12ms` does not contradict `client total=230ms` if the remaining 218 ms sits in DNS/connect/TLS/network/pool/body.

## 2. Cold Connection, Warm Connection, and Cold Application Are Three Separate Concepts

| Term | Meaning | Must Redo DNS? |
|---|---|---|
| **Cold connection** | No reusable transport/TLS connection available for the exchange | No: DNS may still be cached |
| **Warm connection** | An open, valid connection selected from the pool to send the request | No: usually no new DNS/connect/TLS handshake needed that time |
| **Warm DNS, cold socket** | IP address already known, yet a new socket/QUIC connection must open | No |
| **TLS resumed connection** | A new connection uses prior TLS session state to shorten negotiation | Still requires establishing a new connection |
| **Cold application** | Newly started backend / unheated JIT / cold DB cache | Can be independent of network connection state |
| **Cold CDN cache** | Cache miss requiring an origin fetch | Can be independent of client connection state |

**TLS session resumption is not connection reuse.** Resumption still establishes a new TLS connection per protocol rules; reuse means **sending new HTTP requests over an already established connection** that remains eligible.

A warm connection can accompany a **cache miss** and a very slow backend. Conversely, a cold connection to a nearby CDN can receive a fast cache-hit response.

## 3. DNS: From the Name in the URL to a Connectable Address

A URL like `https://api.example.test/v1/orders` provides:

- `https`: scheme and security requirement;
- `api.example.test`: hostname;
- Default port for HTTPS is typically 443 unless explicitly specified in the URI;
- `/v1/orders`: path used for HTTP routing, **not sent to DNS**.

The client needs one or more suitable IP addresses to connect. General flow:

```text
Application / browser
    |
    ├─ Application/host cache?
    ├─ OS stub resolver / local cache?
    └─ Recursive DNS resolver
           |
           ├─ Cached answer?
           └─ If not: query via DNS delegation
                    |
                    └─ A / AAAA / CNAME and related records
    |
    └─ Client picks an address to attempt connection
```

DNS returns name/address records; **it does not send the HTTP request for the client**, and cannot guarantee the server is ready to handle `GET /v1/orders`.

### Relevant DNS Records

| Record | Common Role |
|---|---|
| `A` | IPv4 address |
| `AAAA` | IPv6 address |
| `CNAME` | Alias to another name, potentially triggering multiple lookup steps |
| `HTTPS` / `SVCB` | Service info, endpoint/transport/ALPN hints when supported by the client; per RFC 9460 |
| DNS record `TTL` | Suggested caching duration under DNS mechanisms |
| Negative response (e.g., NXDOMAIN) | Can be cached per negative caching rules; not HTTP 404 |

**DNS `NXDOMAIN` differs from HTTP `404 Not Found`**. NXDOMAIN can prevent the HTTP client from establishing any connection and yield **no HTTP status whatsoever**.

### Same Hostname Does Not Guarantee the Same Machine

A hostname can map to multiple addresses, load balancing, Anycast, or CDN routing. A client in Hanoi and a client in Singapore may be directed to different edges. DNS answers can change over time depending on TTL, resolver, or query source address.

Do not assume "fast DNS resolution" implies "fast TCP connect": connecting to the chosen IP also depends on routing, RTT, packet loss, firewalls, server capacity, and IPv4/IPv6 behavior.

## 4. Why Is DNS Fast on the Second Request Yet Slow on the First?

DNS has **multiple cache layers**:

- Browser/application cache, depending on runtime;
- OS, local stub, or local resolver cache;
- Recursive resolver cache;
- CDN/service-discovery resolver, depending on architecture;
- Negative cache for nonexistent names per policy.

If an answer remains valid under cache policy, the client/resolver can reply much faster than a lookup traversing multiple nameservers. Thus **DNS timing is not constant across every request**.

### DNS TTL Does Not Equal Socket Lifetime

An A record with a 60-second TTL **does not mean** a TCP/TLS connection to that address **must close after 60 seconds**. DNS TTL governs caching of name answers; a connection has its own lifecycle managed by the HTTP client, TCP/QUIC, server, proxy, and load balancer.

Conversely, a still-cached DNS record does not mean the socket is still open. The client may have to open a new connection to the already-known IP.

### Short TTLs and DNS Volatility

A low TTL can raise resolver refresh/miss frequency, yet there is no simple formula like "10x lower TTL means 10x higher latency". Application caches, prefetching, stale-DNS answering, resolver policies, proxies, connection reuse, and client counts all matter.

**Never crank TTL up indefinitely** just to "boost performance": it can pin stale addresses after failovers, infrastructure moves, or service discovery changes. TTL must align with operational strategy, fault recovery, and DNS policy.

### Measuring localhost DNS Has Limited Value

`http://127.0.0.1:8095` requires no hostname DNS lookup in the normal sense. `localhost` typically goes through hosts/local resolvers and **does not represent** public DNS lookups. Using localhost to observe **connection reuse** is fine, but never report `time_namelookup` there as "Internet DNS latency".

## 5. DNS Also Involves IPv4/IPv6 and Endpoint Selection

A hostname may publish both `A` and `AAAA` records. Clients may apply **Happy Eyeballs** or connection-racing/fallback strategies to avoid hanging on a broken address family.

This can prevent timings from splitting neatly into a pure DNS column followed by a pure TCP column:

- A/AAAA lookups may run concurrently or overlap;
- The client may try multiple addresses;
- A slow or blackholed address delays connection setup;
- Proxies or VPNs can alter the resolver and path;
- HTTP/3 discovery may involve Alt-Svc/HTTPS records;
- Hostnames are resolved at the client or at the proxy depending on proxy type.

If the same URL is occasionally very slow, do not immediately blame backend DB slowness. Check **DNS cache misses, address selection, IPv6 fallback, connect timeouts, and remote IP** first.

### Connecting to a Hostname Through a Proxy

When using an HTTP proxy or HTTPS forward proxy, `curl`/browsers may connect **to the proxy first**, then issue CONNECT for HTTPS. Origin DNS may be performed by the proxy. Timing markers then reflect **the proxied path**, not necessarily direct origin measurement.

For fair comparisons, state clearly whether a **VPN, corporate proxy, service mesh, or CDN** is in the path.

## 6. TCP Handshake: New-Connection Cost for HTTP/1.1 and HTTP/2

A new TCP connection normally starts with a **three-way handshake**:

```text
Client                               Server
   │──────────── SYN ─────────────────>│
   │<──────── SYN+ACK ─────────────────│
   │──────────── ACK ─────────────────>│
   │                                    │
   │      TCP connection established   │
```

Under normal conditions, this handshake takes roughly **one network round-trip time (RTT)** before the client has an established TCP connection ready for application data in typical operation. Not every implementation or network path equals exactly one RTT: packet loss, retransmissions, SYN backlogs, proxies, TCP Fast Open (where supported and safe), and scheduling can alter it.

### RTT Differs from Bandwidth

**RTT** measures signal round-trip time; **bandwidth** describes how much data can be transferred per unit of time. A small HTTP request can be dominated by RTT when opening a new connection, even over a high-bandwidth link.

Hypothetical example:

```text
Client ↔ edge RTT = 80 ms
TCP handshake ≈ 1 RTT = 80 ms
TLS 1.3 full handshake after TCP ≈ 1 RTT = 80 ms
----------------------------------------------
Estimated handshake setup ≈ 160 ms
(Excludes DNS, HTTP request/response, server work)
```

For a 300-byte JSON body, trimming another 50 bytes helps far less than **reusing the connection and avoiding 160 ms of setup** in this example.

## 7. TLS Handshake: Security Has a Cost, Not Paid on Every Request

HTTPS uses TLS to authenticate the endpoint and protect data in transit. In traditional **TLS over TCP**, once TCP is established, client and server negotiate the TLS session. Cost depends on TLS version, session resumption, cipher/key exchange, certificate chain validation, and network conditions.

### TLS 1.2 vs. TLS 1.3

| Case | Handshake Latency Mental Model | Notes |
|---|---|---|
| TLS 1.2 **full handshake** over TCP | Often roughly **2 TLS RTTs** after TCP in common flows | Varies with resumption, extensions, and topology |
| TLS 1.3 **full handshake** over TCP | Often roughly **1 TLS RTT** after TCP | Certificate verification and CPU still take time |
| TLS session resumption | Can reduce setup cost compared to a full handshake | **Still opens a new connection** if socket is not reused |
| TLS 1.3 **0-RTT early data** | Can send some application data early when resuming, if supported | Carries **replay risk**; not safe for all HTTP methods |
| HTTP/3 + QUIC/TLS 1.3 | Transport and TLS handshakes integrated | **Does not add a separate TCP handshake** |

These RTT counts are protocol mental models under normal conditions, **not latency guarantees**. TLS handshakes are also affected by scheduling, CPU, certificate trust checks, packet loss, and middleboxes.

### Simplified TLS 1.3 Steps

```text
Client                       HTTPS Server
  │──── ClientHello ────────────>│
  │<── ServerHello + encrypted   │
  │    extensions/certificate... │
  │──── Finished ────────────────>│
  │       Application Data        │
```

TLS 1.3 cuts round trips compared to many TLS 1.2 flows and uses modern security primitives. That never justifies **disabling certificate verification** to save CPU. Running `curl -k` or turning off certificate checks to benchmark "faster" creates an invalid security test and must never be used in production.

### Session Resumption Differs from Keeping a Connection Alive

- **Reuse:** sending subsequent GETs over an already established TLS connection.
- **Resumption:** opening a new connection while leveraging prior session state/PSK/ticket to shorten TLS negotiation.
- **0-RTT:** an optional resumption optimization carrying replay risk for certain application payloads.

Over an open connection, no full TLS handshake is needed **per HTTP request**. Thus optimizing **pooling/reuse** often yields large gains when applications issue many small requests to the same service.

## 8. HTTP/3: QUIC and TLS Integrated, No TCP

HTTP/3 uses QUIC over UDP with integrated TLS 1.3. For a new connection, QUIC performs its transport/cryptographic handshake differently from TCP+TLS:

```text
HTTP/1.1 or HTTP/2 (typical HTTPS/TCP case):
  DNS → TCP handshake → TLS handshake → HTTP request

HTTP/3:
  DNS/service discovery → integrated QUIC + TLS handshake → HTTP/3 request
```

On the common path, QUIC can complete a new-connection handshake in 1-RTT; resumption can enable 0-RTT under appropriate conditions. Costs such as DNS, certificate validation, path validation, congestion control, and network transit still exist.

### Not Just the Handshake

HTTP/3 can reduce certain forms of **transport head-of-line blocking across streams** compared to HTTP/2 over a single TCP connection, because losing a packet for one QUIC stream does not necessarily stall data on another stream the way a single TCP byte stream does. However:

- Server CPU/DB limits still apply;
- Connection/stream flow control still applies;
- QUIC still performs congestion control and packet loss recovery;
- UDP may be blocked or degraded on some networks;
- Clients may fall back to HTTP/2;
- First visits may require discovery/Alt-Svc, so HTTP/3 is not "automatically faster by default" in every scenario.

### Connection Migration and Reuse

QUIC uses connection IDs; in some scenarios it can keep a connection alive across network path changes, unlike traditional TCP connections tied to an IP/port tuple. Still, **there is no guarantee every Wi-Fi↔cellular switch preserves the connection**: client/server policy, path validation, NAT/firewalls, connection lifetimes, and session state still govern behavior.

## 9. "Cold" and "Warm" Paths to the Same Origin

Consider two small requests with the same scheme/host/port and a pooled HTTP client:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant R as DNS Resolver
    participant S as HTTPS Server
    Note over C: First request (cold)
    C->>R: Resolve api.example.test
    R-->>C: A/AAAA
    C->>S: TCP SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    C->>S: TLS ClientHello ...
    S-->>C: TLS handshake response ...
    C->>S: GET /a
    S-->>C: HTTP 200 complete body
    Note over C: Connection remains valid in pool
    Note over C: Second request (warm)
    C->>S: GET /b (reused connection)
    S-->>C: HTTP 200 complete body
```

**A warm request is not always faster.** For example, if the server becomes overloaded, proxy queues grow, the body is larger, or the second request hits a cache miss, it can be slower than the cold request. Performance comparisons must separate **setup cost** from **application/response cost**.

### Illustrative Formulas

Assume non-overlapping phases and fairly steady RTT in a simplified example:

\[
T_{\mathrm{cold}} \approx T_{\mathrm{DNS}} + T_{\mathrm{TCP}} +
T_{\mathrm{TLS}} + T_{\mathrm{HTTP}}
\]

\[
T_{\mathrm{warm}} \approx T_{\mathrm{HTTP}} +
T_{\mathrm{pool\ wait}}
\]

The benefit of reuse *can* approximate the avoided DNS/connect/TLS cost, **minus** pool wait and differences in workload or RTT. This is an intuition model, not a universal measurement law. For HTTP/3, replace `T_TCP + T_TLS` with the integrated QUIC/TLS cost.

### An Illustrative Timing Table

| Phase | Cold HTTPS/TCP (example) | Warm Connection (example) |
|---|---:|---:|
| DNS lookup | 15 ms | 0 ms extra for exchange if cached/reused |
| TCP connect | 80 ms | 0 ms new handshake |
| TLS negotiation | 80 ms | 0 ms new handshake |
| HTTP request + server + response | 100 ms | 100 ms |
| **Total under simple model** | **275 ms** | **100 ms** |

These numbers are **not real measurements**. Even with the same server, certificate, network, and workload, results vary with caching, scheduling, congestion control, and keep-alive timeouts.

## 10. HTTP/1.1 Persistent Connections: Keeping TCP/TLS for Subsequent Requests

In HTTP/1.1, persistent connections are typically default behavior when both sides allow them. A complete response per HTTP framing lets the client know the current exchange has finished so it can consider reusing the socket.

Example of two sequential exchanges on the same TCP connection:

```http
GET /items/SKU-42 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 16

{"sku":"SKU-42"}
```

**Wire example note:** sequential requests/responses on an HTTP connection are not one single message as shown in this Markdown block; whitespace is only for visually separating the two messages. `Content-Length` in an example must match actual UTF-8 byte length if sent on the wire.

Next request on the open connection:

```http
GET /items/SKU-43 HTTP/1.1
Host: api.example.test
Accept: application/json
```

### To Reuse, the Client Must Know the Response Ended

In HTTP/1.1, body boundaries are determined via `Content-Length`, `Transfer-Encoding: chunked`, or other framing rules. If the client **does not finish reading the response body** or fails to close/release the response stream properly, the library may decline to return the connection to the pool.

This is a frequent reason a pool appears "not to reuse" even though the application uses the same HTTP client instance.

### `Connection: close`

`Connection: close` in HTTP/1.1 signals the connection will not be kept alive for subsequent exchanges:

```http
GET /items/SKU-42 HTTP/1.1
Host: api.example.test
Connection: close
```

**Do not add `Connection: close` to every production request** thinking "each request is cleaner". It destroys reuse opportunities and forces DNS/connect/TLS setup on the next request needing a connection. Furthermore, the **`Connection` header is hop-by-hop** and must not be used arbitrarily in HTTP/2 or HTTP/3.

### Do Not Confuse HTTP Keep-Alive with TCP Keepalive

**HTTP persistent connections** concern **reusing the same connection across multiple HTTP exchanges**; **TCP keepalive** is a transport probe mechanism that can help detect dead peers/paths after idle intervals. Enabling TCP keepalive **does not create an HTTP pool**, and disabling TCP keepalive **does not necessarily disable HTTP keep-alive**.

## 11. HTTP/2 Multiplexing: Stronger Reuse, Yet Still Bounded

HTTP/2 organizes multiple HTTP streams over a single connection:

```text
One HTTP/2 TCP/TLS connection
  ├─ Stream 1: GET /items/42
  ├─ Stream 3: GET /items/43
  ├─ Stream 5: GET /inventory
  └─ Stream 7: GET /price
```

In common HTTP/1.1, concurrent requests normally need multiple connections or must wait. In HTTP/2, streams can be **concurrently active** over the same TLS connection. Benefits:

- Avoids opening separate sockets and TLS sessions for requests that can be multiplexed;
- Cuts new handshake costs while using a live connection;
- Uses HPACK header compression, reducing header bytes;
- Provides stream/connection flow control and prioritization depending on version/implementation;
- Can carry traffic for many small APIs over fewer connections.

### Multiplexing Does Not Make Capacity Infinite

HTTP/2 enforces limits such as `SETTINGS_MAX_CONCURRENT_STREAMS`, flow-control windows, and memory/socket resources. A single TCP connection can suffer **transport-level head-of-line effects upon packet loss**, impacting multiple streams simultaneously.

Moreover, **a reused connection that hits its stream-slot limit** can force requests to **wait in a connection/stream pool**. Pool wait time can then exceed opening a new connection; whether to open additional connections or queue depends on the HTTP client and policy.

### Connection Coalescing Across Multiple Origins

Some HTTP/2 clients can reuse a connection across multiple origins when **protocol and security conditions** are met (certificate, origin authority, IP address, and client policy, depending on case). Never assume:

> "Same IP guarantees sharing the same TLS connection."

Two domains on the same IP may have different SNI, certificates, authorities, security policies, routing, or tenants. Improper coalescing can trigger `421 Misdirected Request`. Let the **HTTP client enforce authority/certificate checks** rather than merging connections arbitrarily.

## 12. HTTP/3: Multiple Streams Over One QUIC Connection

HTTP/3 also multiplexes requests over one connection, at the QUIC layer. Reusing a QUIC connection can save:

- New QUIC/TLS handshakes;
- Address/path discovery and connection state setup per policy;
- Certificate/session setup overhead;
- Setup overhead across many small requests to the same endpoint.

However, with HTTP/3:

- Connection and stream limits still exist;
- The server may send `GOAWAY` to drain traffic per HTTP/3 semantics;
- QUIC idle timeouts can close connections even if the application wanted them kept;
- NAT/firewalls can disrupt UDP paths;
- Some requests may fall back to HTTP/2/TCP;
- The client may need a new connection when alternative services change, sessions fail, or origins switch.

**Never count TCP connections to measure total HTTP/3 concurrency**: HTTP/3 does not run on TCP. Measure **QUIC connections, streams, and reuse/handshake counts** with appropriate telemetry.

## 13. Connection Pools: Deciding Between Reuse and New Connections

A modern HTTP client typically manages a **pool** of open connections. When the application calls `GET`, the client may:

1. Search for a connection/stream matching the origin and security policy;
2. Use an existing connection if alive and within capacity;
3. Wait for a slot if the pool is at its limit;
4. Open a new connection if policy permits;
5. Send the request and read the response;
6. Return the connection/stream to reusable state if body framing and transport remain valid.

### A Pool Is More Than a `maxConnections` Variable

| Property / Policy | Potential Impact |
|---|---|
| Max connections per origin | Limits sockets/QUIC connections to an endpoint |
| Max total connections | Prevents opening too many connections across all origins |
| Idle connection timeout | Closes unused connections after a period |
| Max connection lifetime | Drains overly old connections even if still active |
| Max concurrent HTTP/2/3 streams | Caps concurrent requests sharing one connection |
| Pool acquisition timeout | How long callers wait for a connection/stream slot |
| Connection validation/health | Detects closed or unsuitable connections |
| DNS/route changes | Whether a new connection to a changed endpoint is needed |
| TLS/SNI/ALPN policy | Which connection qualifies for which host/protocol |
| Max pending requests | Bounds queue when no connection/stream slot is free |

No single identical parameter set exists across every HTTP library. For instance, **Java 17 `java.net.http.HttpClient`** manages connections internally without exposing the same public pool configuration API as Apache HttpClient, OkHttp, Netty, or a gateway. Never assume flags or TTLs from library A apply to library B.

### Reusing the Same Client Instance

A Java application that creates a fresh `HttpClient.newHttpClient()` **inside every business request** undermines connection reuse, because each instance typically owns separate connection-management state. Creating one client scoped to the application lifecycle (aligned with config, auth, and tenant boundaries) favors pooling.

**This does not mean forcing one global singleton regardless of security scope.** Separate client contexts may need distinct cookie stores, proxies, certificates, authentication, or isolation.

### Pool Wait Is Real Latency

Suppose a fifth request arrives at a client whose pool has no free stream slots:

```text
t=0ms    request starts
t=110ms  acquires connection/stream slot
t=112ms  sends HTTP request
t=140ms  receives headers
t=160ms  receives full body
```

The server may log a **20 ms** handler duration while client total is **160 ms**. The first 110 ms is not DNS/TLS—it is **pool wait**. Looking only at curl TTFB or server metrics misses this unless client pool-acquisition timing is instrumented.

## 14. HTTP Keep-Alive, TCP Keepalive, and HTTP/2 PING Are Not the Same Thing

Easily confused names:

| Mechanism | Layer | What Is It For? |
|---|---|---|
| **HTTP persistent connection / keep-alive** | HTTP connection lifecycle | Sending multiple requests on the same underlying transport connection |
| **`Connection: keep-alive`** | Historical/hop-by-hop HTTP/1.x header | Related to HTTP/1.0 persistence or stack parameters; unnecessary to scatter on HTTP/1.1 |
| **TCP keepalive** | TCP/OS | Idle-time probes helping detect dead connections/peers per configuration |
| **HTTP/2 PING** | HTTP/2 frame | Checks liveness/RTT of an HTTP/2 connection per policy |
| **QUIC PING / idle timeout** | QUIC | Liveness/lifecycle mechanism in QUIC, distinct from TCP probes |
| **Application heartbeat** | HTTP body/SSE/app protocol | Signals application-level liveness or progress |

**Do not send `Connection: keep-alive` or `Connection: close` in HTTP/2/HTTP/3 as general tuning knobs**: these are connection-specific header fields invalid under those protocols' semantics, aside from unrelated special cases.

### `curl --no-keepalive` Does Not Equal `Connection: close`

curl's `--no-keepalive` flag relates to **TCP keepalive probes**. It is **not a general switch to disable HTTP connection reuse**. To observe non-reuse with HTTP/1.1, use an HTTP/1.1 response/request with `Connection: close` in an authorized test environment, or run separate clients/processes, while understanding each tool's rules.

### Servers and Proxies Also Govern Idle Timeouts

A client may want to keep a connection for 120 seconds, yet the gateway closes idle connections after 30 seconds. A request arriving at second 60 will need a new connection. **The smallest effective timeout along the path** usually dictates when connections close, though load balancers, NATs, deployments, errors, or policies can close them even earlier.

Avoid pinging every few milliseconds just to dodge timeouts: probes cost network, battery, and server resources and may conflict with proxy policies. Weigh **reuse benefit**, resource cost, and stale-connection handling.

## 15. Why Warm Connections Sometimes Cannot Be Reused

A client may use the exact same hostname and HTTP client object yet still open a new connection. Common reasons:

- Server/proxy sent `Connection: close` in HTTP/1.1 or closed the socket after the response.
- The connection exceeded its **idle timeout** or max lifetime.
- The connection was reset, NAT mappings expired, the network changed, or the server restarted.
- HTTP/2/3 received `GOAWAY` or underwent session drain/connection close.
- The connection hit a TLS/QUIC error or no longer matched route/authority/security rules.
- The previous response was not fully read/closed, leaving the socket non-reusable.
- The pool exhausted stream/concurrency slots and the client chose to open another connection.
- Actual origin differed in scheme/host/port, or proxy settings differed.
- The client application instantiated a new HTTP client or pool.
- DNS/service discovery changed; the implementation dialed a new address.
- Browser/OS proactively closed idle connections to conserve resources.
- Load balancer routing shifted or connection failover occurred.

### Troubleshooting by Symptom

| Observation | Hypotheses to Check |
|---|---|
| `num_connects=1` on most transfers | Low reuse: new process/client, server closes, idle lifetime, route/proxy |
| `num_connects=0` yet total is slow | Slow network/app/body/queue; not new setup cost |
| Low DNS time, high TLS time | DNS cache hit, yet a new TLS connection had to be opened |
| High pool wait, low connect time | Connection/stream slots exhausted, client-side queueing |
| Many `TIME_WAIT` TCP sockets | Frequent opening/closing of connections; check OS, RPS, ports, and policy |
| Connect spikes after deploy | Pools drained/restarted, caches warming up again |
| Proxy 502/504 under load | Check upstream connect/response times, backlogs, and retries |
| HTTP/2 `421 Misdirected Request` | Potential coalescing/authority mismatch; follow client/protocol rules |

Never diagnose from one metric alone. **Connection churn** raises handshake CPU, creates ephemeral port / `TIME_WAIT` pressure, and increases tail latency. Yet keeping connections idle forever to eliminate churn incurs **idle FD/memory costs** and stale-connection issues.

## 16. CDNs, Reverse Proxies, and TLS Termination: Multiple Separate Connections

Common path:

```text
Browser                 CDN                  Gateway                  Origin
   │   TLS/HTTP/3       │    TLS/HTTP/2      │       HTTP/1.1/TLS     │
   │<==================>│<==================>│<======================>│
   │    connection A    │    connection B    │      connection C      │
```

Connections A, B, and C can differ in:

- Protocol / ALPN;
- TLS certificates and handshakes;
- DNS lookups;
- Idle timeouts and pool policies;
- IP addresses and network paths;
- Independent reuse lifecycles.

**A browser reusing a connection to a CDN does not guarantee the CDN reuses a connection to the origin.** Edge servers manage origin connections on a different lifecycle from browser-to-edge connections.

### Cache Hits Obscure Origin Setup Costs

On a CDN cache hit:

```text
Browser (cold HTTPS handshake) → CDN (cache hit) → HTTP 200
                                                Origin NOT called
```

The client still pays DNS/TCP/TLS setup to the CDN, while origin throughput does not rise. On a cache miss, the CDN may perform DNS/connect/TLS to the origin or pull from an already-open upstream pool.

When analyzing, combine **edge access logs** and **origin logs**, along with cache hit/miss status. Do not add timings from two tiers directly into client total if they overlap.

### Reverse Proxy Upstream Reuse

A reverse proxy configured with sensible upstream keepalive/pooling cuts handshakes to application servers. Even so, it still requires **connection limits, idle timeouts, upstream health checks, and DNS/endpoint updates**. For example, NGINX upstream `keepalive` configures a per-worker/group idle cache per module/version semantics, not a global cap on concurrent backend requests in all cases.

Never "set keepalive to infinity" because holding thousands of idle origin connections consumes resources and complicates draining during deploys.

## 17. Redirects, HSTS, Alt-Svc, and DNS Service Records Alter Setup Paths

A request to `http://example.test` may redirect to `https://example.test`. If the browser already knows valid **HSTS**, it can upgrade the URL to HTTPS locally per policy without an HTTP network redirect. The two paths have very different costs.

A cross-origin redirect chain:

```text
http://example.test/entry   → 301 https://www.example.test/entry
https://www.example.test/entry → 302 https://assets.example.test/final
https://assets.example.test/final → 200
```

This can trigger:

- DNS lookups for other hostnames (possibly cached);
- New connections/TLS if no matching connection exists;
- Certificate/SNI/ALPN negotiations;
- Extra network RTT per redirect;
- Caching or HTTP/2/3 coalescing only where permitted by client policy.

### Alt-Svc and HTTP/3 Discovery

`Alt-Svc` advertises alternative services/protocols per contract/standard; HTTPS/SVCB DNS records can also provide service binding and ALPN hints. Clients **may** use these on subsequent connections; do not assume a server advertising Alt-Svc switches the browser to HTTP/3 on the very first request.

When comparing `HTTP/2` vs. `HTTP/3`, record the **actually negotiated protocol**, not just the server's preference.

### HSTS, Coalescing, and Security

Never forward credentials across origins due to arbitrary redirects. Cookies, Authorization headers, SNI/certificate authorities, and HTTP origins each enforce distinct security boundaries. Never attempt to "merge all hosts onto one connection" by skipping hostname or certificate checks to save a handshake.

## 18. DNS/Connect/TLS Timings in `curl --write-out`

`curl` exposes timing milestones to **inspect each HTTP transfer**. Example syntax for an authorized HTTPS staging URL; replace the hostname with a service you manage or are permitted to test:

```bash
curl --silent --show-error \
  --connect-timeout 3 \
  --max-time 10 \
  --output /dev/null \
  --write-out 'http=%{http_code} exit=%{exitcode} version=%{http_version} new_conn=%{num_connects}\ndns=%{time_namelookup}s tcp_connect=%{time_connect}s tls_done=%{time_appconnect}s pretransfer=%{time_pretransfer}s ttfb=%{time_starttransfer}s total=%{time_total}s\nremote_ip=%{remote_ip} bytes=%{size_download} redirects=%{num_redirects}\n' \
  'https://staging.example.test/health'
```

**`staging.example.test` is only an illustrative hostname**, with no promise that such an endpoint exists. Ensure you have permission before substituting a real URL. Never use `-k`/`--insecure` to skip certificate validation.

### Timing Variables Are Cumulative Milestones

| Variable | Meaning to Know |
|---|---|
| `time_namelookup` | Until name resolution finished per curl |
| `time_connect` | Until TCP (or proxy connection) was established per curl |
| `time_appconnect` | Until TLS/SSH handshake completed; usually 0 for plain HTTP |
| `time_pretransfer` | Until file transfer was ready to start |
| `time_starttransfer` | Until the first byte of the response arrived per curl |
| `time_total` | Total elapsed time for the transfer |
| `num_connects` | Number of new connections created during the transfer; `0` typically indicates reuse on a prior connection |
| `http_version` | HTTP version curl used for the transfer |
| `remote_ip` | Remote IP of the connection used |
| `size_download` | Downloaded body bytes reported by curl |
| `num_redirects` | Number of redirects curl **actually followed**, not every 3xx seen in logs |
| `exitcode` | curl's exit code, not the HTTP status |
| `http_code` | Final HTTP response status if received |

**Never add `time_namelookup + time_connect + time_appconnect + time_total`.** These milestones are cumulative from transfer start; later ones already include earlier phases in typical connections.

When phases are sequential on a **cold HTTPS/TCP** transfer:

\[
T_{\mathrm{DNS}} \approx \mathrm{time\_namelookup}
\]

\[
T_{\mathrm{TCP\ increment}} \approx
\mathrm{time\_connect}-\mathrm{time\_namelookup}
\]

\[
T_{\mathrm{TLS\ increment}} \approx
\mathrm{time\_appconnect}-\mathrm{time\_connect}
\]

These differences are **approximations under suitable conditions**, not blindly applicable across reuse, proxies, QUIC, or overlapping connection attempts. `time_appconnect` can be 0 when TLS is absent or reused, which does not mean "TLS is free" across all protocols.

### Separating TTFB vs. Body Transfer

\[
T_{\text{after-first-byte}}\approx
\mathrm{time\_total}-\mathrm{time\_starttransfer}.
\]

This duration can include downloading body bytes after the first byte, flow control, and network/backpressure; it is not directly equal to "server serialization latency".

**curl version note:** Certain `--write-out` variables were added in specific versions; if your curl build lacks `%{http_version}`/`%{exitcode}`/`%{num_connects}`, inspect `curl --version` and your local manpage. Never silently fill 0 for an unsupported field.

## 19. To Test Connection Reuse in curl, Stay in the Same Process

Running two separate **curl shell commands** typically spawns **two processes** that do not share libcurl's connection pool. Thus:

```bash
curl 'http://127.0.0.1:8095/inspect'
curl 'http://127.0.0.1:8095/inspect'
```

**is not a valid experiment to demonstrate same-process HTTP connection reuse**, even though OS DNS caches and TLS resumption mechanisms operate separately.

Instead, use **one curl invocation with two URLs**:

```bash
curl --http1.1 --silent --show-error \
  --output /dev/null \
  --write-out 'new_conn=%{num_connects} dns=%{time_namelookup}s connect=%{time_connect}s total=%{time_total}s\n' \
  'http://127.0.0.1:8095/inspect' \
  --output /dev/null \
  'http://127.0.0.1:8095/inspect'
```

If the server uses HTTP/1.1 persistent connections and curl keeps the socket appropriately, typically:

```text
First transfer:  new_conn=1
Second transfer: new_conn=0  (reused)
```

That is a **conditional expectation**, not pre-executed output captured in this lesson. The client might open a new connection if the server closes, a proxy intervenes, or transport errors occur. `num_connects` counts connection creations per curl, not requests handled by the server.

### Comparing Against Forced Connection Close in HTTP/1.1

In localhost or authorized staging, try:

```bash
curl --http1.1 --silent --show-error \
  --header 'Connection: close' \
  --output /dev/null \
  --write-out 'new_conn=%{num_connects} total=%{time_total}s\n' \
  'http://127.0.0.1:8095/inspect' \
  --output /dev/null \
  'http://127.0.0.1:8095/inspect'
```

Client/server may then open a new connection for the second request. However, **localhost RTT is tiny**, so the total time difference may hide inside measurement noise. Never generate heavy load against public APIs to "prove" handshake costs.

**Never apply `Connection: close` to HTTP/2 or HTTP/3**. The test forces `--http1.1` for clear semantics.

### Preserving Per-Transfer Results

`--write-out` runs for each transfer; when printing to stdout, label URL order clearly. In scripts handling multiple transfers/redirects, attach explicit identifiers or structured formatting so metrics never get mixed up.

## 20. Diagnostic Table from curl Timings

These hypothetical cases show where to investigate next.

| Observation | Do Not Jump To | Where to Inspect |
|---|---|---|
| DNS 120 ms, connect 140 ms, TLS 170 ms | "App server took 170 ms" | Resolver/cache, A/AAAA, remote IP, DNS network |
| DNS 2 ms, connect 200 ms, TLS 270 ms | "DNS is the bottleneck" | Network RTT, TCP retransmits, IPv6/address fallback |
| DNS 1 ms, connect 10 ms, TLS 300 ms | "Server JSON processing is slow" | TLS handshake/certificate/proxy/CPU |
| `num_connects=0`, TTFB 2 s | "Handshake caused slowness" | Backend queue, DB, cache miss, upstream/TTFB |
| TTFB 50 ms, total 3 s | "Server returned everything in 50 ms" | Body size, bandwidth, backpressure, parsing |
| New connections jump after deploy | "User traffic spiked suddenly" | Drain/restart/proxy pool reset/DNS changes |
| HTTP/2 stream reset | "Gateway must have returned 504" | Stream error vs. HTTP response status |
| TLS verification error | "DNS took too long" | Certificate trust/hostname/SNI, never disable verification |
| `exit=28, http=000` | "Received HTTP 504" | Local curl timeout; no real status received |
| 304 valid cache validator | "JSON body disappeared" | No new body is the semantics of 304 |

A multi-tier HTTP trace is far more informative than one curl call when latency splits across edge, proxy, and origin.

## 21. Java 17 HttpServer Localhost: Observing the Same Remote TCP Port

This exercise observes **reused HTTP/1.1 connections** without Internet access. A standard Java server using the `jdk.httpserver` module binds strictly to `127.0.0.1:8095` and returns JSON with the **remote TCP port** observed on each request.

When sequential requests arrive on **the same TCP connection**, the server normally sees the same remote socket endpoint (`remote IP + remote port`). Opening a new connection from the same client host typically yields a different remote port. **Remote port is not a globally immutable connection ID**: the OS can later reuse ephemeral ports, so matching ports across separate processes does not automatically prove socket reuse. In a short demo, reading the port alongside curl `num_connects` and client instances is informative.

### Code `ReuseServerDemo.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicLong;

public final class ReuseServerDemo {
    private static final AtomicLong REQUEST_COUNT =
        new AtomicLong();

    static void send(HttpExchange x,
                     int status,
                     String type,
                     String body) throws IOException {
        byte[] data = body.getBytes(StandardCharsets.UTF_8);

        x.getResponseHeaders().set("Content-Type", type);
        x.getResponseHeaders().set(
            "Cache-Control", "no-store"
        );
        x.sendResponseHeaders(status, data.length);

        try (var output = x.getResponseBody()) {
            output.write(data);
        }
    }

    static void handle(HttpExchange x)
            throws IOException {
        if (!"GET".equals(x.getRequestMethod())) {
            send(x, 405, "text/plain", "GET required");
            return;
        }

        if (!"/inspect".equals(
                x.getRequestURI().getPath())) {
            send(x, 404, "text/plain", "Not found");
            return;
        }

        long delayMs = 0;
        String query = x.getRequestURI().getRawQuery();

        try {
            if (query != null && !query.isBlank()) {
                if (!query.startsWith("delayMs=")) {
                    send(x, 400, "text/plain",
                        "Only delayMs is supported");
                    return;
                }
                delayMs = Long.parseLong(
                    query.substring("delayMs=".length())
                );
            }
        } catch (NumberFormatException e) {
            send(x, 400, "text/plain",
                "Invalid delayMs");
            return;
        }

        if (delayMs < 0 || delayMs > 1000) {
            send(x, 400, "text/plain",
                "delayMs out of range");
            return;
        }

        try {
            Thread.sleep(delayMs);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            send(x, 503, "text/plain",
                "Interrupted");
            return;
        }

        long id = REQUEST_COUNT.incrementAndGet();
        int remotePort = x.getRemoteAddress().getPort();
        String protocol = x.getProtocol();

        System.out.println(
            "id=" + id
            + " client=" + x.getRemoteAddress()
            + " protocol=" + protocol
        );

        String json = "{\"requestId\":" + id
            + ",\"remotePort\":" + remotePort
            + ",\"protocol\":\"" + protocol + "\"}";

        send(x, 200, "application/json", json);
    }

    public static void main(String[] args)
            throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8095), 0
        );

        server.createContext("/inspect", x -> {
            try {
                handle(x);
            } catch (IOException e) {
                System.err.println(
                    "Response delivery error: "
                    + e.getClass().getSimpleName()
                );
            } finally {
                x.close();
            }
        });

        server.setExecutor(
            Executors.newFixedThreadPool(4)
        );
        server.start();

        System.out.println(
            "Listening at http://127.0.0.1:8095/inspect"
        );
        // Stop with Ctrl+C when finished.
    }
}
```

Run with JDK 17+ in terminal A:

```bash
java --add-modules jdk.httpserver ReuseServerDemo.java
```

Run two GETs inside **the same curl process** in terminal B:

```bash
curl --http1.1 --silent --show-error \
  --write-out '\nnew_connections=%{num_connects} total=%{time_total}s\n' \
  'http://127.0.0.1:8095/inspect' \
  'http://127.0.0.1:8095/inspect'
```

Because curl can keep the HTTP/1.1 connection across both URLs, you will **typically** see `num_connects=1` for the first transfer and `num_connects=0` for the second; both JSON payloads may share the same `remotePort`. That is an **expectation**, not pre-run output: server/pool/OS/timing behavior can cause a fresh connection.

### With Unconsumed Response Bodies

An HTTP client library that abandons a response body or leaves resource streams unclosed may decline to return the socket to its pool. The demo sets `Content-Length` equal to exact UTF-8 bytes and closes the output stream after writing, enabling the client to read the full response and reuse the connection. **The server closing its response body stream does not immediately close the underlying TCP connection** when HTTP/1.1 persistence remains valid.

### Demo Limitations

- This is **plain HTTP**, performing no TLS or public DNS. It illustrates only **HTTP/1.1 TCP connection reuse**.
- `remotePort` is a server-side observation; never turn it into a security identity.
- Single-host loopback has tiny RTT; cold/warm latency differences may fall below measurement noise.
- The server uses a fixed thread pool with an unbounded queue; never run heavy load tests against this demo.
- No auth, TLS, reverse proxy, DNS failover, or HTTP/2/3 is present; never deploy this code to production.

## 22. Java 17 HttpClient: Reusing One Client and Reading the Full Response

The next example illustrates **reuse opportunities** when a Java application keeps one `java.net.http.HttpClient` instance across multiple requests.

### Code `ReuseClientDemo.java`

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public final class ReuseClientDemo {
    private static final URI ENDPOINT =
        URI.create("http://127.0.0.1:8095/inspect");

    private static HttpClient createClient() {
        return HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
    }

    private static void makeCall(
            HttpClient client,
            String label) throws Exception {

        HttpRequest request = HttpRequest.newBuilder()
            .uri(ENDPOINT)
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

        long startedNanos = System.nanoTime();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        double elapsedMs =
            (System.nanoTime() - startedNanos) / 1_000_000.0;

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "Unexpected status: "
                + response.statusCode()
            );
        }

        System.out.printf(
            Locale.ROOT,
            "%s HTTP/%s elapsed=%.3fms body=%s%n",
            label,
            response.version() == HttpClient.Version.HTTP_1_1
                ? "1.1" : "2",
            elapsedMs,
            response.body()
        );
    }

    public static void main(String[] args)
            throws Exception {
        System.out.println(
            "Phase A: ONE reused HttpClient for 6 requests"
        );
        HttpClient reused = createClient();

        for (int i = 1; i <= 6; i++) {
            makeCall(reused, "reused-" + i);
        }

        System.out.println(
            "Phase B: 3 separately created clients"
        );

        for (int i = 1; i <= 3; i++) {
            HttpClient separate = createClient();
            makeCall(separate, "separate-" + i);
        }
    }
}
```

Run while `ReuseServerDemo` is still active:

```bash
java ReuseClientDemo.java
```

### Reading the Output

Inspect the `remotePort` values returned by the server:

- In **Phase A**, requests share the same client instance sequentially and read the full body. If transport allows reuse, `remotePort` can **stay the same** across multiple calls.
- In **Phase B**, each `HttpClient` is a new instance with separate connection-management state, so it generally **does not share Phase A's pool**; `remotePort` can change.
- `elapsedMs` includes overhead from invoking `send` until `BodyHandlers.ofString()` finishes reading the response per API; it does not isolate DNS/TCP.
- If the port does not stay identical, **do not hastily blame a library bug**: server connection policies, JDK internals, scheduling, HTTP version, and networking all play a role.

**JDK 17 note:** `HttpClient` lacks the same `close()` lifecycle API found in newer JDK releases. Creating huge numbers of clients per second in production wastes connections and resources. The demo creates **only three** separate instances for observation; real applications should manage client lifetimes carefully.

### TLS/H2 in Other Environments

The demo uses HTTP/1.1 loopback to make ports easy to read. In real HTTPS:

- `response.version()` may be HTTP/2 or HTTP/1.1 via ALPN negotiation;
- TLS handshake and cert verification require dedicated tooling/telemetry;
- HTTP/2 can run concurrent requests over one connection, so **identical remotePort** does not prove sequential execution;
- For HTTP/3, standard Java 17 `java.net.http.HttpClient` **must not be assumed to support HTTP/3**; use a client/library that genuinely supports QUIC when measuring it.

## 23. Java: How Applications Accidentally Lose Reuse

A common anti-pattern:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

static String getOneItem(String sku) throws Exception {
    // Avoid creating a new client on EVERY call in a hot path.
    HttpClient client = HttpClient.newHttpClient();

    HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(
            "https://api.example.test/items/" + sku
        ))
        .GET()
        .build();

    return client.send(
        request,
        HttpResponse.BodyHandlers.ofString()
    ).body();
}
```

This creates a new client on every call with no request timeout, losing pool reuse and complicating resource management. Furthermore, `sku` must be **encoded as a path segment** if sourced from external input; never concatenate raw untrusted data into URLs in production code.

### A Better Pattern

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

final class CatalogApi {
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

    String getKnownItem(String fixedSku) throws Exception {
        // Demo uses only hardcoded/validated SKUs.
        URI uri = URI.create(
            "https://api.example.test/items/" + fixedSku
        );

        HttpRequest request = HttpRequest.newBuilder()
            .uri(uri)
            .timeout(Duration.ofSeconds(3))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> result = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        if (result.statusCode() != 200) {
            throw new IllegalStateException(
                "HTTP " + result.statusCode()
            );
        }

        return result.body();
    }
}
```

The application constructs `CatalogApi` once for an appropriate lifecycle. `BodyHandlers.ofString()` reads the entire small response body per API; for large bodies, enforce **size limits/streaming** so you do not buffer unbounded data in RAM. Never compromise data safety or auth isolation just to force connection reuse.

### Streaming Bodies and Releasing Resources

If the application uses `BodyHandlers.ofInputStream()`, it must **read/close the stream properly** after use. Abandoning a response mid-stream can force the library to cancel/close the stream or entire connection depending on HTTP version and implementation. Never assume an unclosed `InputStream` allows safe socket reuse.

Effective client pooling requires **disciplined response lifecycles**, not just a global instance.

## 24. Browser Performance API: Inspecting DNS, Connect, and TLS on the Same Origin

Browsers provide the **Resource Timing API** to inspect milestones:

| `PerformanceResourceTiming` Field | Interpretation |
|---|---|
| `startTime` | Start timestamp of resource fetch in the page timeline |
| `domainLookupStart/End` | DNS phase reported by the browser |
| `connectStart/End` | Connection setup phase |
| `secureConnectionStart` | Start timestamp of TLS handshake if available |
| `requestStart` | Start timestamp of sending request |
| `responseStart` | First response milestone |
| `responseEnd` | Final response milestone per Resource Timing |
| `duration` | Span between startTime and responseEnd per API |
| `transferSize` | Transfer size subject to browser/cache/CORS policy |

**Not every field always holds independent, complete measurements.** When reusing an existing connection, DNS/connect/TLS phases may report **0-duration** or equal timestamps; cross-origin HTTPS is further governed by **`Timing-Allow-Origin`** and privacy restrictions. Browsers may also coarsen timer resolution to mitigate fingerprinting.

### Code Running on a Same-Origin Page

Open a page belonging to an **origin you control** that exposes a small GET endpoint. Measure twice sequentially:

```javascript
async function measureTwice(path = "/small.json") {
  const url = new URL(path, location.href);

  if (url.origin !== location.origin) {
    throw new Error("Only same-origin measurement in demo");
  }

  const samples = [];

  for (let i = 0; i < 2; i++) {
    const started = performance.now();

    const response = await fetch(url.href, {
      method: "GET",
      cache: "no-store"
    });

    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }

    const bodyBytes =
      (await response.arrayBuffer()).byteLength;
    const finished = performance.now();

    const resources = performance
      .getEntriesByName(url.href, "resource")
      .filter(entry => entry.startTime >= started - 2);

    const entry = resources.at(-1) ?? null;

    samples.push({
      attempt: i + 1,
      elapsedFullBodyMs:
        Number((finished - started).toFixed(2)),
      bodyBytes,
      dnsMs: entry
        ? Number(
            (entry.domainLookupEnd -
             entry.domainLookupStart).toFixed(2)
          )
        : null,
      connectMs: entry
        ? Number(
            (entry.connectEnd -
             entry.connectStart).toFixed(2)
          )
        : null,
      responseWaitMs: entry
        ? Number(
            (entry.responseStart -
             entry.requestStart).toFixed(2)
          )
        : null,
      protocol: entry?.nextHopProtocol ?? null,
      transferSize: entry?.transferSize ?? null
    });
  }

  console.table(samples);
  return samples;
}

// Replace /small.json with an authorized same-origin endpoint.
await measureTwice("/small.json");
```

### Accurate Analysis

- `elapsedFullBodyMs` covers both `fetch()` and `arrayBuffer()`; use it to measure full-body arrival at the app.
- `dnsMs≈0` or `connectMs≈0` on the second request **may** indicate setup phases were skipped via reuse, yet does not alone prove a specific TCP socket; caching, browser policies, and Resource Timing semantics still apply.
- `protocol` from `nextHopProtocol` may report `h2`, `h3`, or `http/1.1` depending on runtime and negotiation.
- `connectMs` does not isolate TLS cost on its own; to estimate TLS, inspect `secureConnectionStart` and `connectEnd` when a new connection was opened and timing data is exposed.
- `cache: "no-store"` avoids browser HTTP cache reuse in the demo; **it does not guarantee** CDNs, proxies, or service workers will not affect the network path.
- `performance.getEntriesByName` can return multiple entries for the same URL; the snippet filters by recent start time, whereas real apps should use dedicated instrumentation/observers under heavy duplicate-URL traffic.
- Cross-origin requests may restrict or zero out timing fields unless the server grants `Timing-Allow-Origin`; **never** disable TLS/CORS to "unlock timing".

### Browsers May Preconnect/Prefetch Before You Measure

Even the first JavaScript request may hit a **warm connection** opened earlier by the page, browser speculative preconnects, or another resource on the same origin. Measuring a true cold path requires controlling caches, connection lifecycles, profiles, network state, and preconnect policies; in-page JavaScript **has no reliable API to force browsers to close all existing connections**.

## 25. Speed Tests Must Separate Cold vs. Warm Instead of Mixing Them into One p95

If 95% of requests use warm connections and 5% open cold connections, client latency can form a **bimodal distribution**.

Hypothetical data example:

```text
Warm requests:
  count=9500
  p50=30ms
  p95=55ms

Cold requests:
  count=500
  p50=180ms
  p95=350ms
```

Combined percentiles depend on both distributions and group weights. Never average warm p95 and cold p95 and call it overall p95.

### Useful Dimensions to Segment

- `connection_reused = true/false` (when client instrumentation can confirm);
- `protocol = http/1.1 / h2 / h3`;
- `remote region/IP/edge`, route, proxy;
- `DNS cache hit/miss` when real telemetry is available;
- `TLS full/resumed/0-RTT` when exposed by the TLS stack;
- Response size, cache hit/miss, compression;
- Success/error/timeout;
- Backend cold starts separated from cold connections;
- Connection churn after deploys or idle periods.

### Percentiles and Error Rates

If cold requests often time out after 300 ms and vanish from a histogram of successful responses only, "p95 latency" can look artificially good. Always include **failed attempts, local timeouts, certificate failures, DNS errors, and HTTP statuses**.

**Never treat localhost latency from one request as an Internet SLO.** RTT between users and edges, TLS termination, Wi-Fi/mobile networks, and public DNS add huge components absent from localhost.

## 26. A/B Experiment: Change One Variable and Keep Responses Equivalent

A connection experiment should compare two configurations against the same authorized endpoint:

**A — Reuse:** one HTTP client/pool, same origin, full bodies read, sequential or bounded-concurrency requests.

**B — No reuse:** force new connections via a mechanism suited to the protocol/test harness, while **never disabling TLS verification** or changing payloads/servers. For HTTP/1.1, test `Connection: close` on localhost or a few separate client instances; for HTTP/2/3, forcing non-reuse carries different semantics.

Document:

- URL, DNS answer/remote IP, actual protocol;
- Certificate/TLS version, full vs. resumed where telemetry exists;
- Connection reuse / new-connection counts;
- TTFB and total/full-body latency;
- Response status, body length, cache state;
- Offered load, completed RPS, in-flight count, and errors;
- Sample count, warm-up, and inter-request spacing;
- CPU/memory/FD/ephemeral-port usage when comparing churn.

### Example Setup Cost Across N Requests

Assume over a TCP+TLS path each new cold connection costs roughly 150 ms of setup, and each subsequent HTTP request takes 50 ms.

**N = 10 sequential requests, keeping one connection:**

\[
T_{\mathrm{reuse}} \approx 150 + 10\times50
=650\ \text{ms}.
\]

**N = 10 sequential requests, opening a new connection per request:**

\[
T_{\mathrm{new}} \approx 10\times(150+50)
=2000\ \text{ms}.
\]

This 1,350 ms gap is a **hypothetical problem**. In reality, TLS resumption, DNS caches, variable RTT, HTTP/2 multiplexing, queueing, client scheduling, congestion control, proxies, and server compute all interact. For **parallel** requests, you cannot simply take the sequential 2,000 ms sum as user latency.

### Balancing Reuse Benefits and Resource Costs

An idle connection still consumes memory, socket descriptors, TLS/QUIC state, and proxy/LB table entries. Reuse pays off when subsequent requests arrive **before the connection closes and while capacity suffices**; holding tens of thousands of idle sockets for hours with zero traffic may be suboptimal.

## 27. Layer-by-Layer Diagnosis: DNS, TCP, TLS, or HTTP Response?

An investigation workflow when client p95 rises:

1. **Identify what the client sees:** local timeout, `502/503/504`, reset, cert failure, or HTTP `200` with slow body?
2. **Separate cold vs. warm:** do slow requests show `new connection`? Did remote IP, HTTP version, or proxy change?
3. **Inspect DNS:** lookup time, cache misses, resolver, A/AAAA, TTL/failovers, and network.
4. **Inspect TCP/QUIC connect:** RTT, loss, retransmissions, IPv4/IPv6 fallback, NAT/LB.
5. **Inspect TLS:** full/resumed, cert verify/SNI/ALPN, handshake CPU, and errors.
6. **Inspect pool wait:** max connections/streams, pending requests, exhausted slots, unclosed response streams.
7. **Inspect gateway/origin:** queues, cache, DB, thread pools, upstream connections.
8. **Inspect response body:** Content-Length/chunked/framing, compression, download speed, and parser.
9. **Separate retries/redirects:** one user operation can issue multiple HTTP exchanges.
10. **Re-measure after changes:** never tune pool sizes, TTLs, or idle timeouts by intuition alone.

### A Hypothetical Example

```text
Before deploy:
  new_connections/s = 80
  total_requests/s   = 3000
  p95_client          = 120ms

After deploy:
  new_connections/s = 2400
  total_requests/s   = 3000
  p95_client          = 410ms
  backend_handler_p95 = 45ms (unchanged)
```

Reasonable hypothesis: **connection churn** increased due to a client/pool/server/proxy lifecycle change; the added latency sits mainly before the handler. Inspect keep-alive, response completion, TLS handshake counts, drain config, pool reuse, and rollout diffs. Do not declare certainty from three metric lines alone.

### Another Example

```text
num_connects = 0 (reused)
dns/connect/tls near 0 for transfer
TTFB         = 900ms
body read    = 20ms
```

Here **connection setup is not the primary suspect**. Look at gateway queues, DB pools, workers, locks, or upstreams; do not waste time tweaking TLS ciphers first.

## 28. Security: Never Trade Authentication for a Few Milliseconds

DNS/connection/TLS optimizations must respect **security boundaries**:

- **TLS certificate validation:** must verify chain/trust, hostname, and policy. Never use `curl -k` or disable certificate checks in production to make handshakes "faster".
- **SNI and ALPN:** SNI lets servers select certificates/endpoints by hostname during the TLS handshake; ALPN negotiates application protocols like `h2` or `http/1.1`. Connection reuse must never bypass authority checks.
- **HTTP/2 connection coalescing:** allowed only when the client permits it and security/origin/certificate/routing criteria are fully met. `421 Misdirected Request` can occur if a server cannot serve an authority on that connection.
- **TLS session tickets/resumption:** cuts handshake cost, yet requires careful ticket lifetime, key rotation, privacy/linkability, and security policies.
- **DNS rebinding/SSRF:** backends must never connect to arbitrary internal IPs simply because a user supplied a hostname. Enforce origin/redirect allowlists and block disallowed destinations; DNS answers can change between lookups.
- **Proxy boundaries:** never leak bearer tokens or cookies to untrusted origins or proxies via redirects or Alt-Svc under the guise of "optimization".
- **Tenant isolation:** shared connection pools must never mix cookies, auth contexts, client certificates, or unauthorized data across tenants.

### TLS 1.3 0-RTT and HTTP `425 Too Early`

0-RTT early data allows sending request data immediately on a resumed connection where supported. However, early data carries **replay risk**, which is especially dangerous for side-effecting requests.

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":"O-42","amountMinor":1999}
```

Never enable 0-RTT for `POST /payments` just to save one RTT without **replay protection, idempotency, and an explicit contract**. `425 Too Early` (RFC 8470) is an HTTP status indicating a server is unwilling to risk processing a replayable early-data request. It is **not a generic code for slow TLS handshakes**.

### Safer Optimizations

Before considering 0-RTT or loosening security checks, prioritize:

1. **Reusing valid HTTPS connections**;
2. **Eliminating unnecessary HTTP round trips and redirects**;
3. **Using HTTP/2/3** where compatible and verified by measurement;
4. **Caching per HTTP semantics**, never mis-scoping sensitive data;
5. **Enabling policy-compliant session resumption** in the TLS stack without disabling certificate checks;
6. **Reducing body/serialization overhead** and managing connection pools properly.

Saving 20–100 ms is never worth risking data exposure or duplicate transactions.

## 29. Separating Pre-HTTP Failures from Actual HTTP Statuses

A request can fail **before sending or receiving any HTTP message**:

| Symptom | Guaranteed HTTP Status? | Suggested Classification |
|---|---|---|
| DNS `NXDOMAIN` / resolver timeout | No | DNS resolution failure |
| TCP SYN timeout / connection refused | No | Connect/transport failure |
| TLS certificate hostname mismatch | No | TLS verification failure |
| TLS negotiation/ALPN failure | No | TLS/protocol setup failure |
| QUIC connection timeout | No | QUIC transport failure |
| Pool acquisition timeout | Not necessarily | Client pool wait failure |
| HTTP `421 Misdirected Request` | **Yes**, if response reaches client | Authority/coalescing/routing issue |
| HTTP `425 Too Early` | **Yes** | Early data replay safety response |
| HTTP `429 Too Many Requests` | **Yes** | Caller/route rate-limit |
| HTTP `502 Bad Gateway` | **Yes** | Gateway received erroneous/invalid upstream response per semantics |
| HTTP `503 Service Unavailable` | **Yes** | Service temporarily unavailable |
| HTTP `504 Gateway Timeout` | **Yes** | Gateway timed out waiting on upstream |
| Client `curl exit 28` | Not automatically | Local curl timeout |
| `200 OK` then truncated body | Status arrived, body incomplete | Incomplete response / stream reset |

**Never log `http_status=504` solely because of a Java `HttpConnectTimeoutException` or `curl exit=28`**. Only if a gateway actually sends a `504` response does the client observe 504; local exceptions have no HTTP status at all.

### Mid-Body Connection Reset Is Not a "Successful Response"

Suppose the client receives:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 1024

{"items":[
```

and the network resets after 100 bytes. Status 200 arrived, yet the body is truncated and the JSON is incomplete. Reusing that failed connection may no longer be valid. Clients must validate **framing, body completion, and parsing**, never counting such a response as a successful operation merely because status 200 arrived.

### Safe Retries

- For `GET`/`HEAD`, bounded retries within an overall deadline may be appropriate on connection failures, still needing backoff/jitter and storm protection.
- For `POST` with side effects, a connect failure or timeout does not always clarify whether the request reached the server. Use server-supported idempotency keys and operation-status reconciliation.
- If an HTTP client automatically retries on a stale pooled connection, know whether the library replays the request body and whether doing so is valid under the API contract.
- Never open 10 new connections to "retry faster" while the server is overloaded.

## 30. Metrics and Tracing to Prove Reuse Works

Well-instrumented systems separate metrics by **phase and responsibility**.

| Metric / Field | Question |
|---|---|
| `dns_lookup_duration_seconds` | How long do lookups and cache misses take? |
| `connection_establishment_duration_seconds` | Is TCP/QUIC setup slow? |
| `tls_handshake_duration_seconds` | How do full vs. resumed TLS handshakes compare? |
| `new_connections_total` | How many connections open per second? |
| `connection_reused_requests_total` | How many requests reuse open connections? |
| `connection_pool_wait_duration_seconds` | How long do callers wait for a slot? |
| `connection_pool_active/idle` | Is the pool saturated or holding too many idle sockets? |
| `http2_active_streams` / `quic_active_streams` | Concurrency across multiplexed connections |
| `tls_handshake_failures_total` | Are cert/protocol errors rising? |
| `dns_resolution_failures_total` | Is DNS becoming a failure point? |
| `client_request_duration_seconds` | Full client HTTP exchange latency |
| `server_handler_duration_seconds` | App handler latency apart from setup/client pool wait |
| `response_body_bytes` | Did body size change? |
| `http_response_status_counts` | 2xx/3xx/4xx/5xx and 421/425/502/504 |
| `transport_error_counts` | Timeouts, resets, early closes, incomplete bodies |
| `redirect_count` | How many HTTP exchanges per user operation? |
| `cache_hit_rate` | Separate edge vs. origin requests for analysis |

**Metric names in the table are examples**, not mandatory OpenTelemetry or Java HttpClient conventions. Follow your system's naming conventions with clear units and reasonable label cardinality.

### An Illustrative Trace Record

```text
trace_id=tr-875
operation_id=read-catalog-42
http.method=GET
http.route=/catalog/items/{id}
http.version=h2
peer.region=ap-southeast
connection.reused=true
dns.elapsed_ms=0
connect.elapsed_ms=0
tls.elapsed_ms=0
pool.wait_ms=3
http.ttfb_ms=37
http.body_read_ms=12
client.full_body_ms=52
status=200
response.complete=true
```

This is a **self-defined learning schema**. The `0` values mean "no new setup phase measured for this exchange" in the model, not a rule that every reused connection reports exact 0 in every runtime.

### Grouping Metrics to Avoid False Conclusions

Compare **cold vs. warm** within the same route, payload, region, protocol, and status. If cold requests typically happen at app launch while warm requests are tiny status polls, latency differences also stem from **different endpoints and bodies**, not connection reuse alone.

A `remote_ip` field can be helpful in secured logs/traces, yet putting raw IPs into **histogram labels** creates huge cardinality. Use route templates, protocol, and service/region groupings instead.

### Server Handshake CPU Also Matters

If a backend accepts 10,000 new connections/s, TLS handshakes, key exchanges, certificates, and connection state can saturate CPU before business logic does. Connection reuse can cut both **client latency** and **server CPU**; conversely, oversized pools inflate memory, FD counts, and idle resources. Watch both sides.

## 31. Prioritized Checklist for Optimizing DNS, Connections, and TLS

- [ ] Identified whether slow requests hit **cold paths or warm paths**?
- [ ] Measured **client full-body latency**, not just TTFB or server handlers?
- [ ] Checked if DNS lookups hit the network or cache, and checked A/AAAA/IPv6 fallback?
- [ ] Verified HTTP connections are reused via `num_connects` or client pool telemetry?
- [ ] Verified responses are **fully read and streams closed** to return connections to the pool?
- [ ] Checked that code is not creating a **new HTTP client per business request**?
- [ ] Checked whether HTTP/1.1 persistent connections are broken by `Connection: close` or proxy policy?
- [ ] For HTTP/2/3, checked **concurrent stream limits** and pool acquisition wait?
- [ ] Verified idle timeouts and max lifetimes across client, proxy, LB, and backend are compatible?
- [ ] Checked for connection churn after rolling deploys, DNS updates, or TLS ticket rotation?
- [ ] Verified TLS version, certificate validation, SNI, and ALPN?
- [ ] Verified session resumption works per TLS policy through actual measurements, not guesses?
- [ ] Separated **TCP keepalive** from **HTTP connection reuse**?
- [ ] Checked whether redirects trigger extra lookups/connects/TLS to other origins?
- [ ] Measured CDN cache hits/origin misses and TLS termination per hop separately?
- [ ] Verified HTTP/3 was actually negotiated rather than falling back to HTTP/2?
- [ ] Enforced backoff, overall deadlines, and idempotency for retries with side effects?
- [ ] Checked `421`/`425`/`502`/`504` and pre-HTTP errors separately?
- [ ] When tuning pools, monitored **CPU, FDs, memory, TLS handshakes/s, and error rates**?
- [ ] Ensured load tests are authorized, bounded in concurrency/rate, and keep TLS verification enabled?
- [ ] Kept **payload, cache policy, region, protocol, sample counts, and timing** comparable?
- [ ] Excluded raw IPs, tokens, cookies, and request IDs from high-cardinality metric labels?

### Evidence-Based Tuning Loop

1. Measure a **baseline** for cold/warm paths with sample counts and phase breakdowns.
2. Identify the largest cost: DNS, connect, TLS, pool wait, TTFB, body, or parsing.
3. Change **one variable** (client lifecycle, connection pool, idle timeout, redirect, compression, etc.) in authorized staging.
4. Re-measure **latency + successful throughput + error rate + resource usage**.
5. If improvement appears only on localhost or introduces resource leaks/errors, **do not declare production success**.
6. Keep rollback ready and monitor post-deploy for connection churn.

## 32. Common Misconceptions

| Wrong Claim | Why It Is Wrong | Accurate Understanding |
|---|---|---|
| "Every HTTP request always runs a new DNS lookup" | DNS caches and connection reuse exist | Lookups occur only per client/cache/route state |
| "When DNS TTL expires, the socket must close" | DNS caching and TCP lifecycle are independent | Sockets obey their own timeouts and policies |
| "Same hostname guarantees the same TCP connection" | Pools, capacity, idle timeouts, and routing affect reuse | Measure actual connection reuse |
| "Same IP lets any origins merge freely" | TLS authority, certs, origins, and security differ | Coalescing enforces strict rules |
| "TLS handshakes always take 2 RTTs" | TLS 1.2/1.3, resumption, and QUIC differ | Specify TLS version and mode |
| "Session resumption = reusing a TCP socket" | Resumption still opens a new connection | Separate resumed vs. persistent connections |
| "HTTPS always pays TLS setup on every GET" | Reused TLS connections skip full re-handshakes | Pooling is crucial |
| "HTTP/3 is just HTTP/2 on a newer TCP" | HTTP/3 runs over QUIC/UDP with integrated TLS | Measure QUIC handshakes and streams |
| "HTTP/2 has 1 connection so concurrency is 1" | Streams are multiplexed | Concurrency is governed by stream caps/policies |
| "HTTP/3 is always faster than HTTP/2" | Paths, UDP, fallbacks, and workloads vary | Benchmark in the target environment |
| "Disabling TCP keepalive disables HTTP reuse" | Two mechanisms at different layers | Inspect the right setting |
| "`curl --no-keepalive` forces new TCP sockets" | Controls TCP keepalive probes | Test reuse within one process and HTTP policy |
| "Two curl shell commands share a connection" | Separate processes have separate pools | Pass multiple URLs in one curl invocation |
| "`num_connects=0` proves DNS/TLS never cost anything" | Reuse means none were opened in *this* transfer | Setup already happened on an earlier transfer |
| "Low TTFB means the file finished downloading" | Body still has to transfer and parse | Measure full response |
| "Add `time_connect` and `time_total`" | Curl timing milestones are cumulative | Subtract appropriately |
| "0 ms DNS on localhost means fast Internet DNS" | Direct IPs and hosts files are unrepresentative | Measure DNS against authorized real endpoints |
| "Unread response bodies still reuse sockets safely" | Connections may leak or be discarded | Read completely and close streams properly |
| "Larger pools are always better" | Idle FD/memory overhead and backend overload | Tune pools with concurrency and resource caps |
| "`200` then mid-body reset is still a success" | Message is incomplete | Validate framing and body completion |
| "Cert errors so use `-k` for speed" | Breaks security and invalidates the model | Keep certificate verification enabled |
| "0-RTT on payment POST is always safe" | Early data carries replay risk | Enforce idempotency/replay policies |
| "HTTP 504 occurs on every connect timeout" | 504 only exists when a gateway returns it | Separate local exceptions from HTTP statuses |
| "Fast server handlers mean DNS/TLS have no issue" | Handler spans omit client setup | Measure end-to-end and per phase |

## 33. Self-Check Exercises

**Question 1.** The first request takes 250 ms and the second takes 80 ms to the same API. Is the 170 ms difference guaranteed to be DNS/TCP/TLS?

**Answer:** No. The gap could come from DNS/connect/TLS setup, yet also from caching, backend load, body size, scheduling, or pool wait. Measure phase timings.

**Question 2.** Which part of `https://api.example.test/items/42` is used for DNS?

**Answer:** Hostname `api.example.test` (and related service records when supported). The path `/items/42` is not part of DNS queries.

**Question 3.** Does a 60-second DNS record TTL force a TCP connection to close at second 60?

**Answer:** No. TTL governs cached DNS answer lifetime; connections have their own lifecycle and timeouts.

**Question 4.** Under normal conditions, roughly how many RTTs does a TCP three-way handshake take before the connection is established?

**Answer:** Roughly **one RTT**, though packet loss, proxies, Fast Open, and scheduling can alter timing.

**Question 5.** How many additional TLS RTTs does a TLS 1.3 full handshake over TCP typically take after TCP?

**Answer:** Typically roughly **one TLS RTT** in common models, excluding DNS, TCP, application, and network effects.

**Question 6.** Does TLS session resumption mean the request reuses the exact same previously opened TCP socket?

**Answer:** No. Session resumption trims TLS cost for a **new connection**; socket reuse is a separate mechanism.

**Question 7.** Does HTTP/3 need TCP SYN/SYN-ACK/ACK before establishing QUIC?

**Answer:** No. HTTP/3 uses QUIC over UDP with integrated TLS 1.3.

**Question 8.** Why shouldn't you use `time_namelookup` against `127.0.0.1` to evaluate public DNS?

**Answer:** Direct IP addresses require no hostname DNS resolution; localhost/hosts entries are also unrepresentative.

**Question 9.** How can HTTP/1.1 `Connection: close` affect reuse?

**Answer:** It signals the connection will not be kept for subsequent exchanges per HTTP/1.1 semantics, forcing new requests to set up another connection.

**Question 10.** Is TCP keepalive a mechanism that automatically multiplexes HTTP/2 requests?

**Answer:** No. TCP keepalive sends transport probes; HTTP/2 stream multiplexing is an HTTP-layer mechanism.

**Question 11.** Can HTTP/2 have 20 active streams on a single TLS connection?

**Answer:** Yes, if protocol, client, and server limits allow. Connection count does not equal stream count.

**Question 12.** Do two origins sharing the same IP automatically share a single HTTP/2 TLS connection?

**Answer:** No. Coalescing also depends on authority, certificates, DNS/routing, and client/server policy.

**Question 13.** What can HTTP `421 Misdirected Request` indicate during connection coalescing?

**Answer:** The server cannot serve that authority over the connection used; follow protocol and client routing rules.

**Question 14.** Do two separate curl processes share curl's socket pool by default?

**Answer:** Normally no. Each process keeps its own state; to observe reuse in curl, pass two URLs in one invocation.

**Question 15.** What does curl `num_connects=0` on the second transfer typically mean?

**Answer:** curl did not have to open a new connection during that transfer, typically indicating connection reuse; still check context and transport policy.

**Question 16.** Given `time_connect=0.100s` and `time_namelookup=0.030s` on a sequential cold TCP path, what is the estimated incremental connect cost?

**Answer:** `0.100 - 0.030 = 0.070 s = 70 ms` under a valid sequential measurement model.

**Question 17.** Given `time_appconnect=0.180s` and `time_connect=0.100s` in a full HTTPS/TCP handshake, what is the estimated incremental TLS cost?

**Answer:** Roughly `80 ms` as the difference between two cumulative milestones under suitable conditions.

**Question 18.** Given `time_starttransfer=0.060s` and `time_total=2.000s`, roughly how long did body/after-first-byte take?

**Answer:** `1.940 s`, without yet distinguishing server streaming, network flow control, and other overheads.

**Question 19.** Does passing `--no-keepalive` to curl necessarily disable HTTP persistent connections?

**Answer:** No. That option controls TCP keepalive probes, distinct from HTTP reuse.

**Question 20.** Why must `BodyHandlers.ofInputStream()` read and close the response stream?

**Answer:** Unreleased streams can hold connection/stream slots or prevent the library from reusing underlying resources properly.

**Question 21.** A Java app creates a new `HttpClient` for every request. What is the performance risk?

**Answer:** Loses pool/connection reuse, increases connection churn and resource overhead; manage client lifecycle appropriately.

**Question 22.** Browser Resource Timing records `connectStart===connectEnd` for a request. Does this prove zero network setup ever happened earlier?

**Answer:** No. The request may have reused an existing connection or timing details may be restricted; it does not mean the connection was created for free.

**Question 23.** Can an HTTP/3 QUIC connection always survive every network switch?

**Answer:** No. Connection migration is conditional on path validation, NAT/firewalls, client/server policy, and state.

**Question 24.** An origin backend sees only 1,000 RPS while the CDN receives 5,000 RPS. Does this prove the backend can handle 5,000 RPS?

**Answer:** No. The CDN may be serving cache hits without calling the origin. Measure origin and edge separately.

**Question 25.** Why shouldn't uncontrolled TLS 1.3 0-RTT be enabled for `POST /payments`?

**Answer:** Early data carries replay risk, potentially repeating side effects. Strict replay/idempotency policies and contracts are required.

**Question 26.** Is a TLS certificate verification failure an HTTP `502` response?

**Answer:** Not automatically. It can occur before any HTTP response; `502` occurs only if a gateway actually constructs and returns that response.

**Question 27.** A pool holds 10 idle connections, yet a client waits 500 ms for a slot to another origin. What should be checked?

**Answer:** Pool partitioning by origin/proxy/TLS policy, stream availability, max per-origin caps, capacity, and routing; idle connections may not be eligible for the new request.

**Question 28.** Each cold setup hypothetically costs 150 ms and each request costs 50 ms. How long do **10 sequential requests** take on one reused connection in this model?

**Answer:** `150 + 10×50 = 650 ms`, compared to `10×(150+50) = 2,000 ms` if opening a new connection every time in the simple model.

**Question 29.** `num_connects=0`, yet TTFB is 2 seconds. Does it make sense to tune TLS ciphers first?

**Answer:** Not based on this number. Investigate server queues, DB, proxies, app compute, and cache misses first; the connection was already reused.

**Question 30.** Why must both p95/p99 and error rates be measured when optimizing connection reuse?

**Answer:** Slow cold requests may time out and drop out of success-only histograms, making percentiles look falsely good. Track completions/failures and segment cold vs. warm.

## Key Takeaways

- **Cold HTTP requests** may pay DNS, transport connection, and TLS costs before exchanging HTTP; **warm requests** can use open connections and avoid new handshakes.
- **DNS caching, connection reuse, and TLS session resumption are three separate mechanisms.** DNS TTL is not a socket timeout; resumed TLS may still open a new connection.
- **TCP handshakes typically take ~1 RTT**, and a full TLS 1.3 handshake over TCP adds ~1 RTT in common models; **HTTP/3 uses integrated QUIC/TLS** with no TCP handshake.
- HTTP/1.1 supports persistent connections and HTTP/2/3 support multiplexed streams, yet all protocols enforce **connection, stream, flow-control, and resource limits**.
- **Connection reuse requires proper pool lifecycles**, response body framing/cleanup, idle policies, authority/cert/ALPN checks, and avoiding post-deploy connection churn.
- **HTTP keep-alive is not TCP keepalive**. `curl --no-keepalive` is not a general switch to disable HTTP connection reuse.
- curl's `time_namelookup, time_connect, time_appconnect, time_starttransfer, time_total` are **cumulative milestones**; compute differences under valid conditions rather than summing all values.
- Measure cold/warm behavior using **one client/process** when verifying reuse, remembering localhost illustrates connection lifecycle only and **does not reveal Internet DNS/TLS latency**.
- In browsers, **Resource Timing** can expose DNS/connect/TLS phases; reuse, caching, Timing-Allow-Origin, and privacy policies affect data completeness.
- **Client-reused connections do not imply origin-reused upstream connections** through CDNs/gateways. Separate hops and cache hit/miss rates.
- **TTFB is not full-body latency**; headers arriving before a reset/truncated body still leave an incomplete transfer.
- Never skip TLS verification, never enable 0-RTT on unsafe side-effecting operations, and never force coalescing across incompatible origins/certificates.
- When optimizing, evaluate **latency, new connections/s, successful throughput, handshake CPU, errors, FD/memory, and resource headroom** together.

### References

- [RFC 1034 — Domain Names: Concepts and Facilities](https://www.rfc-editor.org/rfc/rfc1034.html)
- [RFC 1035 — Domain Names: Implementation and Specification](https://www.rfc-editor.org/rfc/rfc1035.html)
- [RFC 2308 — Negative Caching of DNS Queries](https://www.rfc-editor.org/rfc/rfc2308.html)
- [RFC 8305 — Happy Eyeballs Version 2](https://www.rfc-editor.org/rfc/rfc8305.html)
- [RFC 9460 — SVCB and HTTPS DNS Resource Records](https://www.rfc-editor.org/rfc/rfc9460.html)
- [RFC 9110 — HTTP Semantics: methods, responses, 421, 425, 502–504](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: validators and cache behavior](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1: persistent connections and message framing](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2: streams, multiplexing and connection management](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3: QUIC-based HTTP semantics](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 5246 — TLS 1.2](https://www.rfc-editor.org/rfc/rfc5246.html)
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001.html)
- [RFC 8470 — Using Early Data in HTTP (425 Too Early)](https://www.rfc-editor.org/rfc/rfc8470.html)
- [RFC 7838 — HTTP Alternative Services (Alt-Svc)](https://www.rfc-editor.org/rfc/rfc7838.html)
- [RFC 6797 — HTTP Strict Transport Security (HSTS)](https://www.rfc-editor.org/rfc/rfc6797.html)
- [MDN — HTTP connection management](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Connection_management_in_HTTP_1.x)
- [MDN — Resource Timing API](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming)
- [MDN — Timing-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Timing-Allow-Origin)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [curl — Documentation for timing and connection statistics](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
