# HTTP/3 and QUIC: Identifying a Non-TCP Transport Path

When an application calls `https://api.example.com/v1/orders`, we often picture the path **DNS → TCP → TLS → HTTP request → HTTP response**. That model fits **HTTP/1.1 and HTTP/2 over HTTPS/TCP**, but **not every HTTPS request travels over TCP**. With **HTTP/3**, HTTP is carried over **QUIC**, a transport protocol running on top of **UDP**, with its own connection setup, security, data retransmission, and flow control mechanisms.

This lesson belongs to the **Request Lifecycle** chapter in module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. The goal is to accurately identify the request–response path from a URL, understand when HTTP/3/QUIC is used instead of HTTP/2/TCP, why the same URL may take different transport paths, and analyze caching, redirects, content negotiation, or transport errors **at the right layer**.

After this lesson, you should be able to explain:

- Why `https` is **not synonymous** with TCP/443, and HTTP/3 typically uses **UDP/443**.
- How QUIC establishes connections, integrates **TLS 1.3**, and uses **ALPN `h3`** to identify HTTP/3.
- How HTTP/3 handles multiple requests using **QUIC streams**, avoiding one form of head-of-line blocking present in HTTP/2 over TCP while still having shared limits.
- How clients learn HTTP/3 support via `Alt-Svc`, DNS HTTPS/SVCB records, or configuration, and what happens when UDP/QUIC fails.
- How to read traces from `curl`, browsers, or packet captures to distinguish DNS, TCP, QUIC, and TLS errors from HTTP status codes.

## 1. Where does HTTP/3 sit in the request–response lifecycle?

Before diving into QUIC, separate **HTTP semantics** from the **message transport mechanism**:

| Component | HTTP/1.1 over HTTPS | HTTP/2 over HTTPS | HTTP/3 |
| --- | --- | --- | --- |
| Common URL | `https://...` | `https://...` | `https://...` |
| Transport protocol | TCP | TCP | **QUIC over UDP** |
| New transport setup | TCP three-way handshake | TCP three-way handshake | QUIC handshake |
| Security | TLS over TCP | TLS over TCP | **TLS 1.3 integrated into QUIC** |
| ALPN with HTTPS | `http/1.1` | `h2` | `h3` |
| HTTP-layer exchange unit | HTTP/1.1 messages | Binary frames on HTTP/2 streams | HTTP/3 frames on QUIC streams |
| Multiple requests on one connection | Usually sequential; may open multiple connections | Multiplexes multiple streams on one TCP connection | Multiplexes multiple QUIC streams on one QUIC connection |
| Transport packet loss | Later bytes may wait for TCP retransmission | TCP head-of-line blocking can affect all HTTP/2 streams on the connection | Data loss on stream A does not force stream B to wait for stream A's byte order; shared limits still apply |

All versions **preserve core HTTP semantics**. `GET` is still GET; `POST`, `Content-Type`, `Accept`, `ETag`, `Cache-Control`, `Location`, and statuses `200`, `301`, `404`, `503` keep their meaning at the HTTP layer. HTTP/3 changes **how messages are carried and encoded on the wire**, not the meaning of methods, status codes, or headers.

```mermaid
flowchart TD
    A["Application calls https://api.example.com/orders"] --> B["Find endpoint / protocol policy"]
    B --> C{"Is HTTP/3 available and attempted?"}
    C -- "Yes" --> D["UDP → QUIC handshake + TLS 1.3"]
    D --> E{"QUIC and ALPN h3 succeed?"}
    E -- "Yes" --> F["HTTP/3 frames on QUIC streams"]
    E -- "No" --> G["Client may attempt HTTP over TCP"]
    C -- "Not yet / unsupported" --> G
    G --> H["TCP handshake → TLS handshake"]
    H --> I{"ALPN"}
    I -- "h2" --> J["HTTP/2 frames over TCP/TLS"]
    I -- "http/1.1" --> K["HTTP/1.1 over TCP/TLS"]
    F --> L["HTTP response"]
    J --> L
    K --> L
```

The diagram depicts a client supporting multiple protocols with a fallback policy. **Not every client automatically attempts HTTP/3 or falls back**: if configured as “HTTP/3 only”, a QUIC failure can cause the request to fail. DNS, connections, and protocol selection may run in parallel or use existing connections/cached information.

## 2. What does UDP lack, and what does QUIC add?

**UDP (User Datagram Protocol)** delivers datagrams to a target IP/port, but UDP itself has no TCP three-way handshake, no delivery guarantee, no retransmission, and no byte-order preservation like TCP. Saying “HTTP/3 runs over UDP” **does not mean requests/responses are lossy datagrams that get dropped without recovery**.

**QUIC** is a **connection-oriented transport protocol** built on top of UDP. QUIC provides the mechanisms HTTP/3 needs:

1. **Connection establishment and identification:** QUIC uses packets, connection IDs, transport state, and protocol versions to open and maintain connections over UDP.
2. **Integrated security:** QUIC uses **TLS 1.3** for authentication, key exchange, and packet protection; it does not place a separate TLS record layer “on top of UDP” like TLS over TCP.
3. **Reliable stream delivery:** data on a QUIC stream has offsets, is acknowledged, and is retransmitted when needed; each stream carries its own ordered byte sequence.
4. **Packet loss detection:** QUIC uses ACKs, packet numbers, RTT measurement, loss detection, and retransmits lost frames/data in **new packets**.
5. **Flow control and congestion control:** regulates sending rates to avoid overflowing receiver buffers and mitigate network congestion, at both stream and connection levels where appropriate.
6. **Connection migration:** when an endpoint's IP address or UDP port changes, connection IDs and path validation can help keep the connection alive when supported.

```text
HTTP/3
 ├─ HEADERS / DATA / SETTINGS / HTTP/3 control frames
 └─ QUIC streams (multiple independent streams)
      ├─ Packet protection and key exchange via integrated TLS 1.3
      ├─ ACKs, data retransmission, congestion/flow control
      ├─ Connection IDs and path validation
      └─ QUIC packets
           └─ UDP datagrams
                └─ IP / network
```

**Layer recognition:** UDP datagrams are the underlying transport carrier; QUIC manages streams, ACKs, connections, and security; HTTP/3 manages requests, responses, headers, statuses, and application frames. If a packet is lost, QUIC can recover the stream data without forcing the application to re-send the entire GET.

QUIC also has an unreliable datagram extension for certain applications, but **ordinary HTTP/3 requests/responses run on reliable QUIC streams**, not raw UDP datagrams carrying whole bodies.

## 3. HTTP/3 connection endpoint: URL, UDP port, and connection ID

Consider the URL:

```text
https://api.example.com/v1/orders?limit=10
```

Scheme `https`, hostname, and default port 443 identify the **logical origin**. If a client chooses HTTP/3 directly, it typically attempts **QUIC over UDP to port 443** of the endpoint identified via DNS/configuration/alternative service. **443 is just a port number**, not a protocol name: a server can listen on **TCP/443** for HTTP/1.1/HTTP/2 and **UDP/443** for HTTP/3 simultaneously.

| Concept | Illustrative example | Role |
| --- | --- | --- |
| URL origin | `https://api.example.com:443` | HTTP target the client intends to access and verify |
| Target IP | `203.0.113.20` | Network address being attempted; may vary with DNS/CDN |
| Target UDP port | `443` or alternative port | Port on which the QUIC endpoint listens |
| ALPN | `h3` | Application protocol running over QUIC |
| Connection ID | Opaque byte string used by QUIC endpoints | Identifies/routes a QUIC connection across certain IP:port changes |
| Hostname to verify | `api.example.com` | TLS identity of the HTTPS origin, not the resolved IP |

The ranges `203.0.113.0/24` and `2001:db8::/32` in this lesson are reserved for documentation.

**The source UDP port** is chosen by the OS/client; it can change across networks and connection attempts. QUIC may use multiple connection IDs over a connection's lifetime. A Connection ID **is not a URL, does not replace the hostname, and does not itself prove the endpoint is trusted**.

## 4. QUIC handshake, TLS 1.3, and ALPN: no TCP SYN

With HTTPS over TCP, the sequence is usually **TCP handshake → TLS handshake → ALPN h2/http/1.1 → HTTP**. With HTTP/3, the client sends a **QUIC Initial packet over UDP**, starting a QUIC handshake with integrated TLS 1.3. There is no TCP `SYN`, `SYN–ACK`, `ACK` to open a QUIC connection.

### 4.1. Conceptual sequence

```mermaid
sequenceDiagram
    participant C as Client (QUIC/UDP)
    participant S as Server (QUIC/UDP)
    Note over C,S: Client knows endpoint IP and UDP port
    C->>S: UDP datagram: QUIC Initial + TLS ClientHello
    Note right of S: Processes QUIC/TLS, version, connection ID
    S-->>C: QUIC Initial + Handshake containing TLS messages
    Note left of C: Verifies certificate, hostname, ALPN h3
    C->>S: QUIC Handshake: TLS Finished
    Note over C,S: Session keys and QUIC handshake complete
    C->>S: HTTP/3 control stream / SETTINGS and request
    S-->>C: HTTP/3 SETTINGS / response on request stream
```

The diagram simplifies a **typical full handshake** and does not require a strict one-to-one mapping of packets/flights to arrows. QUIC may require a **Retry** for address validation, or TLS may take a `HelloRetryRequest` branch. Packet count, coalescing, and when application data is sent depend on QUIC/TLS and implementations.

During the handshake:

- **QUIC transport** exchanges transport parameters and manages connection state, packet number spaces, flow control, and related limits.
- **TLS 1.3** runs the handshake with `ClientHello`, certificate, `CertificateVerify`, and `Finished` as applicable. TLS handshake messages are carried inside **QUIC CRYPTO frames**.
- **SNI** selects the configuration/certificate for the hostname. The client verifies the certificate against the origin hostname, including trust chain, SAN, validity period, and verification policy.
- **ALPN** indicates the application protocol: for HTTP/3, **`h3`**. `h2` is for HTTP/2 over TLS/TCP; it is not an alternate protocol toggled inside an HTTP/3 QUIC connection.
- Once keys and required state are ready, both sides exchange **HTTP/3 frames on QUIC streams**.

QUIC uses TLS 1.3 to establish keys and **does not use the TLS record protocol** as over TCP. Hence an HTTP/3 trace lacks the “TCP connected” then “TLS records” stages of HTTP/2. Certain QUIC Initial packets can be decrypted using public QUIC version information; that **does not mean HTTP requests and bodies are sent in the clear**. IP, port, timing, size, and some metadata remain observable.

### 4.2. HTTP/3 still requires HTTPS certificate validation

Example:

```text
URL:                  https://api.example.com/orders
Endpoint address:     203.0.113.20, UDP port 443
TLS SNI:              api.example.com (when sent)
Certificate SAN:      DNS:api.example.com
ALPN:                 h3
```

The client must verify the certificate and hostname under HTTPS policy. A CDN or alternative endpoint serving the origin must still be authorized for the origin and hold a matching identity. **DNS pointing to the right IP and a reachable QUIC handshake are not enough to accept a certificate with the wrong hostname**.

QUIC/TLS can use **session resumption** and, where supported, send **0-RTT early data**. 0-RTT reduces latency but introduces a **replay** risk. Do not send critical state-changing requests such as creating a payment transaction as early data without appropriate policies, anti-replay protections, and idempotency controls.

### 4.3. RTT cost and limits of speed gains

A full QUIC/TLS 1.3 handshake can typically become ready for application data after roughly **one RTT** from the start of the handshake, whereas a fresh HTTPS/TCP connection must go through a **TCP handshake** and then a **TLS handshake**. HTTP/3 can thus reduce connection setup latency on high-RTT networks.

However, **HTTP/3 is not always faster than HTTP/2**:

- An already-open HTTP/2/TLS connection can send a request immediately, while a new QUIC connection must handshake.
- Firewalls, NATs, or proxies may restrict UDP, causing the client to spend time trying QUIC and then falling back.
- Congestion, packet loss, server capacity, body size, CDN caching, and network distance all affect timing.
- 0-RTT/resumption depends on session state, capabilities, and policies, and does not apply to every request.

**Reduced RTT is never a reason to skip certificate validation.** HTTP/3's TLS 1.3 must still authenticate the HTTPS origin.

## 5. How does a client know an origin supports HTTP/3?

A browser may access the same HTTPS URL via HTTP/2/TCP on the first visit and via HTTP/3/QUIC on subsequent visits. **The URL stays the same**; what changes is the endpoint or transport chosen by the client.

### 5.1. Alt-Svc: advertising an alternative service

An HTTP response from an origin may carry the header:

```http
HTTP/2 200
alt-svc: h3=":443"; ma=86400
content-type: application/json

{"ok":true}
```

This is a **representation of how tools display it**: HTTP/2 does not send a text status-line `HTTP/2 200` on the wire. The `Alt-Svc` header indicates **HTTP/3 may be available on port 443**; `ma=86400` is the maximum age in seconds for the client to remember the advertisement per rules/configuration.

When the endpoint serves on a different port:

```http
Alt-Svc: h3=":8443"; ma=3600
```

The client may attempt QUIC to **UDP port 8443**, yet **the URL origin remains `https://api.example.com`**. The alternative port **does not necessarily change the request's `:authority`**. This is **not an HTTP redirect**.

```mermaid
sequenceDiagram
    participant C as Client
    participant H as HTTPS/TCP Origin
    participant Q as HTTP/3 QUIC endpoint
    C->>H: First request via HTTP/2 over TCP/TLS
    H-->>C: Response + Alt-Svc: h3=":443"
    Note left of C: Cached per policy and max-age
    C->>Q: Subsequent request via QUIC/UDP, TLS 1.3, ALPN h3
    Q-->>C: HTTP/3 response
    Note over C,Q: URL and HTTPS origin unchanged
```

Notes:

- The client might not support HTTP/3, might not store Alt-Svc, might use a proxy, or might have UDP blocked by organizational policy.
- The client may race QUIC alongside TCP, or only pick QUIC on a later visit; timing depends on implementation.
- Cached Alt-Svc entries can become stale; an advertisement does not guarantee the endpoint is still reachable.
- The alternative endpoint must satisfy authentication requirements and be authorized to serve the HTTPS origin.

**`Alt-Svc` differs from `Location`:** Alt-Svc describes how to reach the **same origin** via an alternative endpoint/protocol; `Location` in `301`/`302`/`307`/`308` points to a **different URL** and follows HTTP redirect rules. The two mechanisms solve different problems.

### 5.2. DNS HTTPS/SVCB records and client configuration

Some clients can read **HTTPS** records of the **SVCB** family to discover endpoint info, ALPNs, alternate targets, or connection hints. This enables discovering HTTP/3 capability without having to receive `Alt-Svc` from a prior response. However:

- DNS records **do not replace TLS certificate validation**.
- Not all resolvers, operating systems, browsers, and HTTP clients use HTTPS/SVCB information in the same way.
- Applications can also be explicitly configured to use HTTP/3 or remember an origin's capabilities from prior cache.

Thus **the same URL** can run over HTTP/1.1, HTTP/2, or HTTP/3 depending on environment, protocol policies, network, cache, and connection pool. Never infer the HTTP version solely from the `https` scheme.

## 6. How are requests and responses sent on QUIC streams?

HTTP/3 uses **QUIC streams** to transmit HTTP frames. A request still has the familiar logical parts:

```text
:method: GET
:scheme: https
:authority: api.example.com
:path: /v1/orders?limit=10
accept: application/json
```

This is a **representation of header semantics**, not raw text transmitted intact over UDP. In HTTP/3:

1. Both endpoints create necessary **unidirectional streams**, including the **control stream** and `SETTINGS` frame.
2. A normal request is sent on its own **client-initiated bidirectional QUIC stream**, which also carries the response.
3. Header blocks are compressed with **QPACK** inside an HTTP/3 `HEADERS` frame; any body sits in `DATA` frames.
4. Pseudo-headers include `:method`, `:scheme`, `:authority`, `:path`; responses carry the `:status` pseudo-header.
5. JSON, HTML, binary files, and content negotiation retain their meaning regardless of the transport change.

```mermaid
sequenceDiagram
    participant C as HTTP/3 client
    participant S as HTTP/3 server
    Note over C,S: QUIC/TLS established, ALPN h3
    C->>S: Control stream: SETTINGS
    S-->>C: Control stream: SETTINGS
    C->>S: Stream A: HEADERS GET /orders
    C->>S: Stream B: HEADERS GET /products
    S-->>C: Stream B: HEADERS :status 200, DATA
    S-->>C: Stream A: HEADERS :status 200, DATA
    Note over C,S: Two streams can complete out of order
```

**There is no text request-line** `GET /orders HTTP/3` on the wire. Tools like `curl` may print `HTTP/3 200` for readability. HTTP/3 also does not use HTTP/1.1's `Connection: keep-alive` header; hop-by-hop fields are not forwarded verbatim into HTTP/3.

### 6.1. QPACK and stream independence

HTTP/3 uses **QPACK** for header compression instead of HTTP/2's **HPACK**. QPACK is designed for multiple independent QUIC streams to reduce blocking dependencies. A header block can reference a dynamic table; if decoding state has not arrived yet, **decoding a stream's headers can still block**.

So do not interpret “HTTP/3 eliminates head-of-line blocking” as “no stream can ever be delayed by other resources or state”. The primary benefit is that QUIC **does not force all bytes of every stream in a connection through a single TCP byte sequence**.

### 6.2. Which stream does packet loss affect?

Suppose two requests are running on two QUIC streams:

```text
QUIC connection
  ├─ Stream A: GET /large-file
  │    ├─ DATA segment 1
  │    ├─ DATA segment 2 (packet lost)
  │    └─ DATA segment 3 → waits for segment 2 to read in order on stream A
  │
  └─ Stream B: GET /health
       └─ HEADERS + DATA → can complete independently
```

In HTTP/2/TCP, losing a TCP segment can hold back subsequent bytes, so frames of other streams may wait as well. With QUIC, **data loss on A does not itself create transport head-of-line blocking for B**.

Yet streams **still share** the congestion window, bandwidth, and connection-level flow control. B can still be delayed by path congestion, QPACK dependencies, server scheduling, or loss of B's own packets. Do not promise HTTP/3 solves all latency causes.

## 7. Connection migration, NAT rebinding, and connection IDs

With TCP, a connection is typically tied to the endpoint IP/port pair. If a device switches from Wi-Fi to cellular and its IP changes, an open TCP connection usually cannot continue merely by changing the source address.

QUIC features **connection IDs** allowing endpoints to recognize a connection even when IP addresses or UDP ports change. **Path validation** verifies the new network path and mitigates traffic amplification risks.

```text
Before:
  Wi-Fi client  10.0.0.25:51515 --UDP/QUIC--> Edge 203.0.113.20:443

After network switch / NAT rebinding:
  LTE client    10.20.0.8:60991 --UDP/QUIC--> Edge 203.0.113.20:443

If both sides support it and the new path is validated,
the QUIC connection can continue using an appropriate connection ID.
```

There are limits to understand:

- **Not every network change migrates successfully**: endpoint policies, connection IDs, path validation, NAT/firewalls, idle timeouts, or prolonged disconnects can force opening a new connection.
- QUIC may use **multiple connection IDs** over a connection's lifetime for operational and privacy reasons.
- Migration does not change the HTTPS origin, the hostname to verify, or HTTP methods/statuses.
- Migration **is not an HTTP redirect**: a redirect creates a request to the URL in `Location`, possibly opening a new connection to a different origin.

Migration is especially useful on mobile networks, though it does not mean “uploads never fail” in all scenarios.

## 8. When HTTP/3 fails, where does the request go?

When UDP is restricted by a firewall/NAT/proxy or the QUIC endpoint does not respond, the client can use **HTTP/2 or HTTP/1.1 over TCP/TLS** if policy allows and the origin supports it.

```mermaid
flowchart TD
    A["Client knows origin may support h3"] --> B["Attempt UDP/QUIC to endpoint"]
    B --> C{"QUIC + TLS + ALPN h3 succeed?"}
    C -- "Yes" --> D["HTTP/3 request"]
    C -- "No" --> E{"Does client allow fallback?"}
    E -- "Yes" --> F["Open or use TCP/TLS connection"]
    F --> G["ALPN h2 or http/1.1"]
    G --> H["Send request over HTTP/2 or HTTP/1.1"]
    E -- "No" --> I["Report transport/protocol error"]
    D --> J["Read HTTP response"]
    H --> J
```

**Fallback does not convert QUIC into TCP:** the client chooses **a different connection/protocol**. Many clients race QUIC and TCP nearly simultaneously, whereas an **HTTP/3-only** configuration may not fall back.

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Cannot resolve hostname | Incorrect DNS/cache/VPN/proxy | Check DNS before concluding QUIC is broken |
| TCP/443 works, UDP/443 does not | Firewall/NAT/proxy blocking UDP, QUIC endpoint disabled | Check UDP, QUIC logs; compare `--http3-only` vs `--http2` |
| UDP sent but QUIC handshake times out | Endpoint not listening or bidirectional packets blocked/lost | Inspect QUIC Initial/response, routing, timeouts |
| TLS/QUIC hostname/certificate mismatch | Endpoint certificate invalid for origin | Check SAN, trust store, hostname, Alt-Svc |
| ALPN fails to agree on `h3` | Client/server lack common protocol over QUIC | Check client features and h3 configuration |
| First visit h2, next visit h3 | Client just learned `Alt-Svc` or used cache/config | Observe Alt-Svc, HTTPS/SVCB, and actual protocol |
| Received `HTTP/3 404` or `HTTP/3 503` | **An HTTP response was received** | Check URL, routes, application, gateway/upstream |
| Browser stays on h2 even though server advertises h3 | Proxy, firewall, client, or cache not eligible | Check browser DevTools, policy, and network |
| Subsequent request times out after idle | Idle timeout, NAT mapping, connection close | Check lifetimes, QUIC logs, retries |

**UDP has no TCP connect handshake**, so using a TCP-only test on port 443 does not verify HTTP/3. Conversely, seeing UDP datagrams to port 443 **does not prove** QUIC/TLS/HTTP/3 succeeded.

### 8.1. Distinguishing transport failures from HTTP responses

- **DNS `NXDOMAIN`:** the client lacks a valid address. There is no HTTP `404` simply because a DNS name does not exist.
- **QUIC handshake timeout/TLS alert:** an error before a valid HTTP response exists; do not assume HTTP `500`.
- **HTTP `429`, `503`, or `504`:** the HTTP layer returned a response, possibly generated by a gateway/proxy; check `Retry-After`, upstream, and retry policy.
- **HTTP `301`/`308`:** HTTP-layer redirect; the HTTP version does not alter `Location` or method-preservation rules of status codes.
- **UDP packet loss:** QUIC can recover stream data without retrying the whole request. If the connection breaks after the request was sent, retries must consider **idempotency** and whether the server may already have processed it.

Do not blindly retry a payment-creating POST just because a transport error occurred: the server may have received and processed the request even though the response never reached the client. An idempotency key or business status check may be necessary.

## 9. Two HTTPS paths to the same origin

An HTTPS origin can serve both simultaneously:

```text
                       https://api.example.com/orders
                                    |
                    +---------------+--------------+
                    |                              |
                HTTP/2 (h2)                    HTTP/3 (h3)
                    |                              |
               HTTP/2 frames                  HTTP/3 frames
                    |                              |
                TLS records                 QUIC streams/frames
                    |                              |
                   TCP                         QUIC + TLS 1.3
                    |                              |
                    IP                             UDP
                                                   |
                                                   IP
```

On the left branch, TCP handles byte ordering and retransmission; TLS sits over TCP. On the right branch, QUIC uses UDP and integrates TLS 1.3 to protect packets and provide reliable transport. **Both are still HTTPS** and require a valid certificate for the hostname.

| Diagnostic question | HTTP/2/TCP | HTTP/3/QUIC |
| --- | --- | --- |
| Is DNS queried for the endpoint? | Usually yes when opening a new connection | Also usually yes; may use Alt-Svc/SVCB |
| Is there a TCP `SYN`? | **Yes** when opening a new TCP connection | **No** for an HTTP/3 connection |
| Is there TLS? | **Yes**, TLS over TCP | **Yes**, TLS 1.3 integrated into QUIC |
| What is the usual ALPN? | `h2` | `h3` |
| What does port 443 use? | TCP/443 | UDP/443 or UDP alternative port |
| Multiple requests on one connection? | Yes, via HTTP/2 streams | Yes, via QUIC streams |
| Does packet loss stall other streams via transport byte order? | Possibly, due to TCP head-of-line blocking | Not in the same TCP way; shared congestion and limits remain |
| Can changing client IP keep the connection? | Usually no | **Possibly**, if migration/path validation succeeds |

## 10. Hands-on observing HTTP/3, QUIC, and fallback

Use an HTTPS endpoint you are authorized to test. `example.com` is reserved for documentation and **is not guaranteed to have HTTP/3 enabled**. `--http3-only` failing on an endpoint that does not support `h3` **does not prove your machine's QUIC is broken**.

### 10.1. Checking with curl

**Windows PowerShell:**

```powershell
# Check version and compiled features
curl.exe --version

# HTTPS/TCP: try HTTP/2
curl.exe -v --http2 https://example.com/

# Try HTTP/3; fallback behavior depends on curl build
curl.exe -v --http3 https://example.com/

# HTTP/3 only: may fail if endpoint/network does not support it
curl.exe -v --http3-only https://example.com/

# Timing milestones and actual protocol
curl.exe -sS -o NUL --http3 -w 'http=%{http_version} ip=%{remote_ip} port=%{remote_port} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' https://example.com/
```

**Linux/macOS:**

```bash
curl --version
curl -v --http2 https://example.com/
curl -v --http3 https://example.com/
curl -v --http3-only https://example.com/

curl -sS -o /dev/null --http3 \
  -w 'http=%{http_version} ip=%{remote_ip} port=%{remote_port} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://example.com/
```

Read in order:

1. Check if `curl --version` lists the **HTTP3** feature. A build lacking HTTP3 may report `--http3` or `--http3-only` unsupported, unrelated to the server.
2. `--http2` proposes HTTP/2 per client and server capabilities; the actual version may differ. Read verbose output and `http_version`.
3. `--http3` may try HTTP/3 and fall back to TCP in supporting curl builds; `--http3-only` attempts only HTTP/3. Consult logs and documentation for your exact tool version.
4. `remote_port` shows the port number but **is insufficient** to tell UDP from TCP. Combine `http_version`, verbose logs, and packet capture if needed.
5. `time_connect`, `time_appconnect`, and `time_total` are **cumulative milestones** defined by the tool. When using HTTP/3, do not interpret `time_connect` as TCP three-way handshake time.
6. Proxies or the tool's Alt-Svc cache can affect protocol selection; record curl version, flags, network, and endpoint.

Some curl builds support options to save/read Alt-Svc to observe advertisements across invocations; this depends on build features and is unnecessary for basic protocol checks.

### 10.2. Observing via browser

In a supporting browser's DevTools, open **Network**, enable the **Protocol** column (the label may vary by browser), then load an HTTPS origin with HTTP/3 enabled. Observe:

- `h3` means the request is using HTTP/3; `h2` means that request uses HTTP/2.
- An `alt-svc` response header, if present, can advertise future h3 support, **not prove the current request used h3**.
- Redirect chain: each hop may use a different protocol and go to a different origin.
- Timing, connection reuse, response status: separate handshake time from application processing time.
- VPNs, proxies, or corporate networks can influence protocol selection.

Do not guess the HTTP version from the padlock icon or the HTTPS scheme; HTTP/1.1, HTTP/2, and HTTP/3 can all protect data with TLS.

### 10.3. Observing packets: TCP SYN or QUIC Initial?

When you have capture permissions on a test machine, filter by endpoint, **TCP port 443**, and **UDP port 443** (or the UDP alternative port) using Wireshark/tcpdump:

- A new HTTPS/TCP connection typically shows `SYN → SYN-ACK → ACK`, then TLS handshake and encrypted data.
- HTTP/3 typically shows **UDP datagrams carrying QUIC packets**, such as QUIC Initial, instead of a TCP SYN for that connection.
- HTTP/3 request headers and bodies are **encrypted**, so a plain packet capture generally cannot read them directly without valid decryption capabilities.
- Seeing no QUIC packets could mean the connection was already open before capture began, traffic went through a proxy, the client used h2, or the capture was on the wrong network interface.

To confirm the HTTP version, combine packet traces with application-layer logs/DevTools; a single UDP packet alone does not prove an HTTP/3 request and response occurred.

## 11. Case study: same URL, two transport paths

A browser calls:

```text
GET https://api.example.com/catalog?lang=vi
```

**Attempt 1:**

```text
DNS → CDN IP
TCP/443 connected
TLS 1.3, ALPN: h2
HTTP/2 response: 200 OK
Alt-Svc: h3=":443"; ma=3600
```

**Attempt 2:**

```text
UDP/443 → QUIC Initial / Handshake
TLS 1.3 inside QUIC, ALPN: h3
HTTP/3 request: GET /catalog?lang=vi
HTTP/3 response: 304 Not Modified
```

Analysis:

1. **Did the URL change?** No: the application's origin, path, and query remained identical.
2. **Why was there no TCP SYN on Attempt 2?** The client used HTTP/3/QUIC over UDP, opening no TCP connection for the HTTP/3 connection.
3. **Who decided ALPN `h3`?** The client offered it and the endpoint/server selected the shared protocol during the TLS handshake inside QUIC.
4. **Is `304` a QUIC error?** No. It is an HTTP status for a conditional request when cache validation matches; check `If-None-Match` or `If-Modified-Since`. HTTP/3 does not generate `304` on its own.
5. **What if UDP/443 is blocked?** The browser may use HTTP/2/TCP or HTTP/1.1/TCP if fallback is allowed.
6. **What if there is an HTTP `307` to another host?** The client applies redirect semantics, chooses the new origin, and opens an appropriate connection; this is not connection migration.

## 12. Self-check questions

### Question 1. “HTTP/3 does not use TCP, so data is not retransmitted if packets are lost?”

**Answer:** False. UDP lacks TCP's reliability, but **QUIC adds ACKs, loss detection, and stream data retransmission**. Normal HTTP requests/responses still run on reliable streams.

### Question 2. “If a server enables UDP/443, the browser will definitely use HTTP/3?”

**Answer:** False. The client needs h3 support, discovery/configuration info, a working UDP/QUIC path, TLS 1.3 with a valid certificate, and **ALPN `h3`**. The browser may still use h2.

### Question 3. “Receiving `Alt-Svc: h3=":8443"` means the URL must be changed to `https://api.example.com:8443`?”

**Answer:** False. Alt-Svc advertises an **alternative service** on another port for the **same logical origin**; the URL and request authority still belong to the original origin.

### Question 4. “If stream A loses a packet, stream B is guaranteed not to slow down?”

**Answer:** Not entirely. QUIC avoids TCP byte-order transport head-of-line blocking between streams, yet streams still **share congestion, bandwidth, and flow control**, along with other dependencies like QPACK.

### Question 5. “QUIC handshake times out while HTTP/2 returns 200: is the API broken?”

**Answer:** There is no basis to conclude the API is broken. The UDP/QUIC path or h3 endpoint may have an issue while HTTP/2/TCP still works; check firewalls, NAT, proxies, endpoints, and `--http3-only` results.

### Question 6. “QUIC supports connection migration, so switching Wi-Fi to LTE always keeps the same session?”

**Answer:** False. Connection IDs and path validation provide migration **capability**, not a guarantee across every network or after every timeout.

### Question 7. “Does HTTP/3 change the meaning of `GET`, `POST`, `ETag`, and `503`?”

**Answer:** No. **HTTP semantics remain unchanged**. Caching, redirects, idempotency, and retry rules still apply per HTTP.

## 13. Things to remember

1. **HTTP/3 runs over QUIC/UDP**, with no TCP three-way handshake for the HTTP/3 connection. HTTP/1.1 and HTTP/2 over TCP can coexist with h3 on the same origin.
2. **QUIC provides stream reliability**, ACKs, packet loss recovery, flow/congestion control, and connection IDs even though underlying UDP does not provide them.
3. **TLS 1.3 is integrated into QUIC** and still requires HTTPS certificate validation. **ALPN `h3`** specifies HTTP/3; HTTP/2/TCP typically uses `h2`.
4. **HTTP/3 multiplexes multiple QUIC streams**, avoiding TCP byte-order head-of-line blocking across streams without eliminating all causes of slowness.
5. **`Alt-Svc`, DNS HTTPS/SVCB, and client configuration** aid h3 discovery; advertising support does not guarantee the current request uses HTTP/3.
6. **When QUIC fails, the client may fall back to HTTP/2 or HTTP/1.1 over TCP** if permitted. Successful UDP packets do not equate to a successful HTTP response.
7. **HTTP semantics do not change**: methods, statuses, headers, bodies, conditional requests, caching, and redirects keep their meaning across transports.

When reading an HTTP request–response, identify **URL/origin → endpoint selection → TCP or UDP/QUIC → TLS/certificate → ALPN/HTTP version → HTTP request/response**. Identifying the transport path accurately helps you analyze timeouts, retries, handshakes, caching, and HTTP responses properly.
