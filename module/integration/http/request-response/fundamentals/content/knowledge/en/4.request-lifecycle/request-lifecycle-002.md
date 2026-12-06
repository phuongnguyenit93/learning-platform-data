# Establishing TCP for HTTP/1.1 and HTTP/2 in Their Respective Cases

In the **HTTP request–response** lifecycle, after the client identifies the URL and obtains a suitable network address, it must have a transport channel to exchange messages with the receiver. For **HTTP/1.1** and **HTTP/2 over TCP**, the underlying channel is a **TCP connection**. However, the actual sequence differs depending on whether the URL uses `http` or `https`, which HTTP version the client and server agree upon, whether a proxy is present, and whether an existing connection is available for reuse.

This lesson belongs to the **Request Lifecycle** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`: tracing from needing a connection to being able to send a request, clearly distinguishing the **TCP handshake**, **TLS handshake**, **HTTP/1.1 or HTTP/2 negotiation**, connection reuse patterns, and common errors. Being able to read each step accurately helps diagnose client–server issues before analyzing methods, status codes, headers, bodies, redirects, caching, or content negotiation.

## 1. Where does TCP sit in the HTTP request lifecycle?

Consider a request to:

```text
https://api.example.com:443/v1/orders?limit=10
```

A client connecting **directly** with no existing open connection typically goes through:

1. Parsing the URL: scheme `https`, hostname `api.example.com`, port `443`, path `/v1/orders`, and query `limit=10`.
2. Determining the target IP address from configuration, cache, DNS, or an IP literal already in the URL; multiple IPv4/IPv6 addresses may be tried.
3. The operating system selects a source IP address, an ephemeral source port, and a network route, then **establishes TCP** with `target_IP:443`.
4. Because this is **HTTPS over TCP**, both sides continue with a **TLS handshake** for authentication and security setup; **ALPN** may select `h2` or `http/1.1`.
5. The client sends the HTTP request according to the agreed version; the server returns the HTTP response over the connection.

If the application already has a suitable connection in its connection pool, steps 2–4 may not need to be repeated for the new request. If HTTP/3 is used, the transport step belongs to **QUIC/UDP**, which is outside the scope of TCP setup in this lesson.

```mermaid
flowchart TD
    U["Client has a URL to call"] --> P{"Suitable connection already exists?"}
    P -- "Yes" --> R["Reuse connection, send HTTP request"]
    P -- "No" --> D["Determine IP, port, and network route"]
    D --> T["TCP three-way handshake"]
    T --> S{"Scheme and communication mode?"}
    S -- "http, no TLS" --> A["HTTP/1.1 or cleartext HTTP/2 if supported"]
    S -- "https" --> L["TLS handshake and ALPN"]
    L --> H{"Selected HTTP version"}
    H -- "http/1.1" --> B["Send HTTP/1.1 request"]
    H -- "h2" --> C["HTTP/2 connection preface then streams"]
    A --> R2["Send request/receive response"]
    B --> R2
    C --> R2
```

**Distinguishing the concepts:**

| Concept | Function | What it does **not** guarantee |
| --- | --- | --- |
| DNS | Finds information to determine candidate addresses for a hostname. | Does not prove the port is open or the HTTP server is healthy. |
| TCP | Creates a bidirectional, ordered byte stream with retransmission for lost data. | Does not encrypt data itself and does not decide the HTTP version. |
| TLS | Protects and authenticates HTTPS connections; can negotiate the application protocol via ALPN. | Does not turn HTTP/1.1 into HTTP/2 if both sides do not support it. |
| HTTP/1.1, HTTP/2 | Defines how requests and responses are represented and how message exchanges are managed. | Does not require opening a new TCP connection for every request. |

## 2. How does the TCP three-way handshake work?

TCP communicates between a pair of socket endpoints and identifies a connection by the address/port tuple at both ends along with the TCP protocol. For an outbound connection, the client typically uses an **ephemeral port** (a source port assigned by the operating system), such as:

```text
Client  10.0.0.25:53142   →   Server 203.0.113.20:443   (TCP)
```

The IPs in the example belong to ranges reserved for documentation or private networks; they are not real API endpoints.

### 2.1. Three steps to open a connection

```mermaid
sequenceDiagram
    participant C as Client (TCP)
    participant S as Server (TCP)
    Note over C,S: Server is listening on IP:port
    C->>S: SYN, seq = x
    Note left of C: SYN-SENT
    S-->>C: SYN + ACK, seq = y, ack = x+1
    Note right of S: SYN-RECEIVED
    C->>S: ACK, ack = y+1
    Note over C,S: TCP connection in ESTABLISHED state
```

1. **SYN:** the client requests to open a connection, sending an initial sequence number and appropriate TCP options, such as MSS or window scaling support.
2. **SYN–ACK:** the server agrees to establish the connection, acknowledges the client's SYN, and sends the server's SYN.
3. **ACK:** the client acknowledges the server's SYN. Once the handshake completes, both sides have a TCP byte stream for application use.

In the typical case, the **three-way handshake costs about one RTT (round-trip time)** before the client can send application data on a new connection. This is not a fixed duration: it also depends on latency, packet loss, SYN retransmissions, and OS behavior. Optional mechanisms like TCP Fast Open can change when data is sent, so the three-step model should not be treated as an absolute description of every deployment.

**TCP `ESTABLISHED` does not mean HTTPS is ready.** After TCP, HTTPS still requires TLS. Conversely, for unencrypted HTTP/1.1 over `http://`, the client can send HTTP once TCP is ready without TLS.

### 2.2. What does TCP guarantee when carrying HTTP?

TCP provides an **ordered byte stream**; it does not preserve boundaries of individual `send()` calls or individual HTTP messages. One HTTP request can be split across multiple TCP segments; parts of multiple HTTP payloads can sit in the same segment. TCP uses ACKs, retransmission of lost packets, receive windows, and congestion control to deliver bytes reliably in order within a connection.

Consequently:

- HTTP/1.1 must use message syntax and **message framing** rules such as `Content-Length` or `Transfer-Encoding: chunked` to know where the body ends.
- HTTP/2 uses **binary frames** and **streams** to separate messages over the same TCP byte stream.
- If TCP loses a segment, bytes arriving afterward may have to wait for the missing part to be retransmitted before the application can read them in order. This causes **TCP-level head-of-line blocking**, even when HTTP/2 multiplexes multiple streams.

TCP knows nothing about `GET`, `POST`, `404`, or JSON; that information is interpreted at higher layers.

## 3. The HTTP/1.1 case: TCP directly, then optionally TLS

HTTP/1.1 can run directly over unencrypted TCP or over TCP protected by TLS.

### 3.1. HTTP/1.1 over `http://`

Example:

```text
http://example.com:80/products?sort=asc
```

If no suitable connection exists yet, the client may perform:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP server
    C->>S: TCP SYN
    S-->>C: TCP SYN-ACK
    C->>S: TCP ACK
    C->>S: GET /products?sort=asc HTTP/1.1 + Host
    S-->>C: HTTP/1.1 200 OK + headers + body
    Note over C,S: TCP may be kept open for reuse
```

A request sent directly to the origin looks like:

```http
GET /products?sort=asc HTTP/1.1
Host: example.com
Accept: application/json

```

This is an example of a request-line, headers, and an empty line ending the headers; this `GET` request carries no body. If the URL has a non-default port, the `Host` value normally needs to include the port, such as `Host: example.com:8080`.

There is no TLS merely because the client uses TCP or the server listens on port 443; **the scheme and service configuration** determine the communication sequence.

### 3.2. HTTP/1.1 over `https://`

With:

```text
https://example.com:443/products
```

The client establishes TCP, proceeds with the **TLS handshake**, verifies the certificate, and only then sends the HTTP/1.1 request as encrypted data. In cases where the server supports both HTTP/1.1 and HTTP/2, TLS **ALPN** may select `http/1.1` when appropriate. The outcome is not HTTP/2 merely because the URL uses HTTPS.

```mermaid
sequenceDiagram
    participant C as HTTPS client
    participant S as HTTPS server
    C->>S: TCP three-way handshake
    Note over C,S: TCP ESTABLISHED
    C->>S: TLS ClientHello (SNI, ALPN)
    S-->>C: TLS handshake, certificate, ALPN selection
    Note over C,S: TLS complete and verified
    C->>S: HTTP/1.1 request over TLS
    S-->>C: HTTP/1.1 response over TLS
```

The diagram condenses the TLS messages and does not show the exact flights of TLS 1.2/TLS 1.3. **SNI** helps the server select the TLS configuration for the hostname; the certificate must be valid for the service name the client is accessing. **ALPN** enables negotiating an application protocol identifier such as `http/1.1` or `h2` during the TLS handshake.

### 3.3. HTTP/1.1 and keep-alive

In HTTP/1.1, **persistent** connections are used by default unless an agreement or header forces closure. Once an HTTP response has been completely read according to framing rules, another request can reuse the **same TCP connection**.

```text
TCP connection #1:
  [TCP handshake] [TLS if HTTPS]
  [HTTP/1.1 request A] → [response A]
  [HTTP/1.1 request B] → [response B]
  [HTTP/1.1 request C] → [response C]
  [close TCP when needed]
```

A few notes:

- `Connection: close` indicates that the sender does not wish to keep the connection open after the corresponding response/request.
- **HTTP/1.1 pipelining** once allowed sending multiple requests before receiving responses, but it is rarely used in modern clients due to implementation complexity and response-level blocking issues. In practice, exchanges usually run sequentially on each HTTP/1.1 connection, or multiple TCP connections are opened for concurrency.
- A connection pool can maintain multiple connections to the same origin. Idle timeouts, connection counts, and reuse conditions depend on the client and server.
- **HTTP keep-alive** (connection reuse) differs from **TCP keepalive** (optional OS probes used to detect dead connections while idle).

## 4. The HTTP/2 case: still uses TCP, but uses the connection differently

HTTP/2 is commonly deployed over HTTPS, where the ALPN protocol identifier is **`h2`**. HTTP/2 **does not replace the TCP handshake**: if a new connection is needed, TCP is still established via SYN → SYN–ACK → ACK. The difference lies in **negotiating the HTTP version and how multiple requests share a single connection**.

### 4.1. HTTP/2 over HTTPS (`h2`)

Typical sequence:

1. The client opens a TCP connection to the IP address/port of the origin or corresponding target.
2. During the TLS handshake, the client advertises the application protocols it supports via **ALPN**, for example `h2` and `http/1.1`.
3. The server selects `h2` if conditions are met. The client validates TLS as usual.
4. Both sides initialize the **HTTP/2 connection**, including the connection preface and protocol `SETTINGS` frames.
5. The client sends requests as frames on **streams**, using pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path`. The server returns responses on the corresponding streams.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: TCP SYN
    S-->>C: TCP SYN-ACK
    C->>S: TCP ACK
    C->>S: TLS ClientHello, ALPN: h2 / http/1.1
    S-->>C: TLS handshake, selected ALPN: h2
    Note over C,S: TLS established
    C->>S: HTTP/2 connection preface + SETTINGS
    S-->>C: HTTP/2 SETTINGS
    C->>S: HEADERS (stream 1)
    C->>S: HEADERS (stream 3)
    S-->>C: HEADERS/DATA (stream 3)
    S-->>C: HEADERS/DATA (stream 1)
    Note over C,S: Two responses may complete out of order
```

HTTP/2 has a client connection preface (including a characteristic opening byte sequence) and exchanges `SETTINGS` frames. The diagram omits SETTINGS ACKs, detailed TLS flows, and other control frames to emphasize stage ordering.

**Logical HTTP/2 request example:**

```text
:method: GET
:scheme: https
:authority: api.example.com
:path: /v1/orders?limit=10
accept: application/json
```

This is **not a text request-line sent directly on the wire**: HTTP/2 encodes headers into header blocks and packages them in binary frames. HTTP/1.1's `Host` header corresponds primarily to `:authority` in HTTP/2; protocol rules still govern authority validity.

### 4.2. Multiplexing: multiple streams on one TCP connection

HTTP/2 allows multiple active requests/responses simultaneously on **separate logical streams**, even though their frames are interleaved on the same TCP connection.

```text
                     TCP connection (1)
┌─────────────────────────────────────────────────────────┐
│ TLS when using h2                                       │
│ [S1 HEADERS] [S3 HEADERS] [S1 DATA] [S3 DATA] [S1 DATA] │
└─────────────────────────────────────────────────────────┘
  Stream 1: GET /orders      ↔ response /orders
  Stream 3: GET /products    ↔ response /products
```

Compared with typical HTTP/1.1 usage:

| Criterion | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| TCP handshake when opening a new connection | Required. | Also required. |
| TLS for HTTPS URLs | Required. | Required when using `h2`. |
| Message representation | Text request-line/status-line and headers; body framed per HTTP/1.1. | Binary frames, HPACK-compressed headers, independent streams at the HTTP layer. |
| Concurrency on one connection | Usually one request awaiting a response at a time; pipelining rarely used. | Multiple concurrent streams; frames can be interleaved. |
| Connections to one origin | Clients may open multiple TCP connections for concurrency. | Typically reuses fewer connections due to multiplexing, though not guaranteed to be only one. |
| Retransmission of lost packets | Handled by TCP. | Still handled by TCP; other streams may be delayed by lost bytes on the same TCP connection. |

Do not interpret “HTTP/2 has multiple streams” as “HTTP/2 has multiple TCP connections”. A **stream** is an HTTP/2-layer concept, while TCP still provides a single ordered byte stream. Servers/clients have concurrent stream limits and may open additional connections depending on policy.

### 4.3. When ALPN does not select `h2`

If the client supports HTTP/2 but the server only negotiates `http/1.1`, the HTTPS session typically proceeds using **HTTP/1.1** (if the client accepts it). Simply enabling a `--http2` flag on the client does not guarantee the server will use HTTP/2.

If there is no common application protocol, ALPN requirements or client/server policy can cause the connection to fail; behavior depends on the implementation. **Never send HTTP/2 frames** over a TLS connection where both sides negotiated HTTP/1.1.

### 4.4. Cleartext HTTP/2 (`h2c`)

HTTP/2 is also defined for cleartext connections using the `http` scheme; its common identifier is **`h2c`**. Two startup mechanisms are described in the protocol:

- **Upgrade from HTTP/1.1:** the client sends an HTTP/1.1 request with valid `Upgrade: h2c` and `HTTP2-Settings` headers; the server accepts with `101 Switching Protocols`, after which both sides switch to HTTP/2 exchange.
- **Prior knowledge:** the client already knows the server supports cleartext HTTP/2 at the destination, so it opens TCP and sends the HTTP/2 connection preface directly without an HTTP/1.1 Upgrade step.

Both approaches use **TCP**, but neither performs TLS or ALPN for that cleartext connection. **`h2c` support is uncommon or may be disabled** in browsers, proxies, and public Internet servers. Do not assume every `http://` URL runs HTTP/2.

Note that `101 Switching Protocols` in the `h2c` branch is an **HTTP response for protocol upgrade**, unlike an ALPN `h2` result inside a TLS handshake; when HTTPS negotiates `h2` via ALPN, **no 101 response is needed**.

## 5. Decision table: When are TCP and TLS created?

| Situation | New TCP connection? | TLS handshake? | Subsequent HTTP protocol |
| --- | --- | --- | --- |
| `http://...`, no existing connection, server uses HTTP/1.1 | Yes. | No. | HTTP/1.1. |
| `https://...`, no existing connection, ALPN selects `http/1.1` | Yes. | Yes. | HTTP/1.1 over TLS. |
| `https://...`, no existing connection, ALPN selects `h2` | Yes. | Yes. | HTTP/2 over TLS. |
| `http://...`, client/server agree on `h2c` | Yes. | No. | Cleartext HTTP/2. |
| New request uses an eligible existing HTTP/1.1 connection | No. | Not repeated. | HTTP/1.1 on existing connection. |
| Request opens a new HTTP/2 stream on an eligible existing connection | No. | Not repeated. | HTTP/2 on a new stream. |
| HTTPS using HTTP/3 | Does not use TCP for the HTTP/3 connection. | TLS 1.3 is integrated into QUIC. | HTTP/3 over QUIC/UDP. |

The table describes connections **to the origin in the direct case**. If going through a proxy, the client may establish TCP to the proxy instead of the origin IP; refer to Section 7.

The accurate mental model is: **a TCP handshake occurs only when a new TCP connection is needed**, whereas a **new HTTP request** may simply be the next exchange on an already-open connection.

## 6. How does connection setup time affect request latency?

A first request over HTTPS/TCP may pay the cost of several stages:

```text
Request start
  |-- address resolution if needed --|
                                     |-- TCP connect (≈ 1 RTT) --|
                                                                |-- TLS handshake --|
                                                                                    |-- send HTTP request --|
                                                                                                          |-- receive first response byte
```

**RTT** is the round-trip time for a signal between the two parties. In a typical model, the TCP three-way handshake takes about one RTT. A typical TLS 1.3 full handshake can complete in roughly one additional RTT before normal application data is sent; a TLS 1.2 full handshake may require more round trips. These figures are only for intuition: TLS session resumption, packet loss, TCP Fast Open, existing connections, proxies, IPv4/IPv6 probing, and client/server implementations can alter actual timings.

Total time can be broken down into observable phases:

- **DNS time:** how long the client takes to obtain a domain answer if a lookup is required.
- **TCP connect time:** how long it takes to open the transport connection.
- **TLS time:** time to establish and authenticate TLS for HTTPS.
- **Time to first byte (TTFB):** when the first byte of the response arrives, measured from the tool's defined start point; includes request sending and server-side processing, not just network time.
- **Transfer time:** time to receive the remainder of the response, affected by bandwidth, flow control, congestion, and body size.

**Tool timestamps may be cumulative.** For instance, in `curl`, `time_connect` is the time from the start of the transfer until transport connection establishment; `time_appconnect` is the time until application/TLS setup completes. Do not add cumulative timestamps together to get a total.

Reusing a TCP connection and resuming a TLS session save different setup steps: **connection reuse** skips both the TCP and TLS handshakes for a new request on that connection, whereas **TLS resumption** can shorten the TLS handshake when a new TCP connection still has to be created.

## 7. Special branches in the request lifecycle

### 7.1. Client connecting through a proxy

With an explicitly configured HTTP proxy, **the first TCP connection usually goes to the proxy**:

```text
Client --TCP--> Proxy --(connect to origin)--> HTTP origin
```

For HTTPS through a typical HTTP/1.1 proxy, the client may send `CONNECT api.example.com:443 HTTP/1.1`. After the proxy accepts the tunnel, the client performs TLS **through the tunnel** with the origin and then sends HTTP/1.1 or HTTP/2 as negotiated. The proxy may be the party resolving the origin name; the client only resolves the proxy's hostname.

Therefore, client TCP logs may not show the origin's IP, and `connect` time may only measure connecting to the proxy. Different proxies have their own mechanisms; the example above only illustrates the common case and does not cover all proxy deployments or HTTP/2 proxying.

### 7.2. Multiple IPs, IPv4/IPv6, and connection retries

The same hostname can have multiple A/AAAA records. The client may try IPv6 then IPv4, or coordinate nearly in parallel via **Happy Eyeballs**. Each candidate address is tried with its own connection setup attempt; one timed-out attempt does not necessarily fail the whole request if other candidates are usable.

TCP automatically retransmits lost SYNs or segments per TCP retransmission policy; this mechanism **differs** from an HTTP client deciding to retry an entire request. If the application retries a request, it must consider the method, idempotency, and the possibility that the server already processed the request before the connection broke.

### 7.3. Redirecting to another origin and the connection pool

If the server returns `301`, `302`, `307`, or `308` pointing to another origin, the client may have to resolve the host and open a corresponding TCP/TLS connection to the new origin. If it remains the same origin and the connection is still eligible, the client can reuse the connection.

An HTTP/2 connection can also be reused across multiple origins under **strict conditions** regarding certificates, authority eligibility, addresses, policies, and implementation. Do not assume “one TCP connection per hostname” or “two hostnames always share a connection”.

### 7.4. Connection termination: FIN, RST, and GOAWAY

- **TCP FIN** is typically used when one side closes data transmission cleanly; a connection can undergo half-closed termination in each direction.
- **TCP RST** typically indicates a transport-layer connection reset/abort. It is not an HTTP status code.
- **HTTP/1.1 `Connection: close`** signals intent not to keep the connection persistent after the exchange.
- **HTTP/2 `GOAWAY`** is an HTTP/2-layer frame signaling a stop to accepting new streams on the connection; this does not mean TCP is immediately RST. The client may need to create a new connection per protocol rules.

## 8. Diagnosing errors: did the TCP connection succeed?

An error saying “cannot call API” can occur at many stages. Look at the traces at each layer:

| Symptom | Stage to investigate | Trace reading hints |
| --- | --- | --- |
| Cannot find host address | DNS / domain configuration. | `NXDOMAIN`, resolver timeout, `hosts`, VPN, proxy. |
| `Connection refused` | TCP setup. | No listener at IP:port, TCP RST, firewall/policy rejection. |
| TCP connect timeout | TCP setup / network. | Filtered SYN, packet loss, network path, unreachable host. |
| TCP succeeds but TLS fails | TLS. | SNI, certificate, CA trust, version/cipher, TLS policy. |
| TLS succeeds but does not use HTTP/2 | ALPN / HTTP support. | ALPN selected `http/1.1`, `curl` build lacks HTTP/2, server has not enabled h2. |
| HTTP/2 `PROTOCOL_ERROR` / `GOAWAY` | HTTP/2 protocol. | Frames, streams, settings, proxy, or server closing session. |
| Received HTTP `400`, `404`, or `503` | Reached the HTTP response stage. | Method, path, headers, upstream, application; do not treat as TCP handshake failure. |
| First request works, later requests fail | Connection reuse / pool / timeout / connection close. | Server idle timeout, stale connection, retry handling, and health checks. |

Distinguish a few practical signs:

- **A log showing “Connected to …”** usually indicates TCP connect succeeded; TLS and HTTP still need checking.
- **A TLS certificate error** means execution progressed beyond the TCP step in the HTTPS/TCP case.
- **An HTTP response status** shows HTTP messages were exchanged on that connection, even if the status is a `4xx` or `5xx` error.
- **The server did not receive an HTTP request** can be due to a failure before HTTP, a proxy/disconnect, or incomplete logging; you cannot infer this from only one side.

## 9. Hands-on observing TCP, TLS, and HTTP version

You can test against `example.com` (a domain reserved for documentation examples). Results vary depending on network, proxy, and features compiled into the installed tool version.

### 9.1. Windows PowerShell

```powershell
# 1. Test TCP connectivity to port 443
Test-NetConnection example.com -Port 443

# 2. Check curl version and compiled features
curl.exe --version

# 3. Request HTTP/1.1 over HTTPS, showing connection/TLS details
curl.exe -v --http1.1 https://example.com/

# 4. Propose HTTP/2 over HTTPS (requires curl with HTTP/2 support)
curl.exe -v --http2 https://example.com/

# 5. Read cumulative timing milestones of a transfer
curl.exe -sS -o NUL -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} version=%{http_version}\n' https://example.com/
```

In PowerShell, explicitly use `curl.exe` to avoid confusion with the `curl` alias in some versions. `Test-NetConnection` tests TCP; **it does not verify TLS or HTTP**. `curl --http2` only offers HTTP/2 when negotiation is possible; inspect `version` or ALPN logs for the actual protocol used.

### 9.2. Linux/macOS

```bash
curl --version
curl -v --http1.1 https://example.com/
curl -v --http2 https://example.com/

curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} version=%{http_version}\n' \
  https://example.com/
```

If you want to view ALPN and certificates directly when OpenSSL is available:

```bash
openssl s_client -connect example.com:443 \
  -servername example.com -alpn h2,http/1.1
```

Meaningful observations:

1. In verbose output, look for “Trying …” and “Connected to …”: these indicate the IP selection and TCP setup stage (or connecting to a proxy).
2. Look for the offered ALPN list and accepted result: e.g., `h2` or `http/1.1`. Never infer HTTP/2 just from an HTTPS URL.
3. Compare `time_connect` with `time_appconnect`: on a typical new HTTPS connection, the difference partially reflects TLS time; cumulative milestones are not independent, and proxies/connection reuse alter interpretation.
4. Look for lines showing the actual HTTP version, response status, and reuse behavior when making multiple requests.
5. If `curl --version` does not list HTTP2 under Features or `--http2` reports unsupported, that is a limitation of your tool build, **not proof that the server lacks HTTP/2 support**.

You should not expect to see every individual TCP packet in `curl -v`: that tool mainly reports client-level activity. If you need to see exact SYN, SYN–ACK, and ACK packets, use packet capture appropriate to your permissions and environment; HTTPS payload after TLS is encrypted.

### 9.3. Analysis practice

Suppose the first call to `https://api.example.com/orders` records:

```text
DNS: returned IPv4 and IPv6
TCP: connected successfully to an IPv4 address, port 443
TLS: succeeded; ALPN selected h2
HTTP: sent GET /orders on stream 1; received status 200
```

Immediately afterward, the application concurrently sends two more GET requests to the same origin and can use the existing HTTP/2 connection.

Answer for yourself:

1. Which handshakes did the first request go through?
2. Do the next two requests need to open two new TCP connections and TLS handshakes?
3. If one HTTP/2 stream slows down due to a lost TCP segment, can the other stream be affected?
4. If the client only offers HTTP/1.1 in ALPN, can it continue using HTTP/2 frames as before?

**Suggested answers:**

1. TCP three-way handshake, followed by a TLS handshake with ALPN selecting `h2`; then the HTTP/2 connection preface and request/response exchange.
2. Not necessarily; by assumption they use the still-alive HTTP/2 connection, so the new requests only open new streams without repeating TCP/TLS handshakes.
3. Yes. HTTP/2 multiplexes at the HTTP layer but still uses a single ordered TCP byte stream, so packet loss can delay other streams on the same TCP connection.
4. No. If HTTP/1.1 is negotiated and selected, the client must send proper HTTP/1.1 messages; using h2 requires a suitable connection with proper negotiation/setup.

## 10. Self-check on common misconceptions

| Statement | True/False | Explanation |
| --- | --- | --- |
| “Every GET must have a new SYN/SYN–ACK/ACK.” | **False.** | Keep-alive, connection pools, and HTTP/2 multiplexing can reuse TCP. |
| “HTTP/2 does not need TCP.” | **False for h2/h2c.** | HTTP/2 in the cases discussed uses TCP; HTTP/3 is the one using QUIC/UDP. |
| “HTTP/1.1 using HTTPS needs TCP and TLS.” | **True for a new, direct connection.** | TCP first, TLS second, then HTTP/1.1 if selected. |
| “Once TCP is connected, the HTTP request will definitely succeed.” | **False.** | TLS, ALPN, HTTP routing, and application processing can still fail. |
| “ALPN selects h2 so send a text HTTP/1.1 request-line.” | **False.** | HTTP/2 uses pseudo-headers and binary frames. |
| “HTTP/2 multiplexing eliminates all head-of-line blocking.” | **False.** | Multiplexing reduces HTTP-layer blocking, but byte-loss blocking on TCP still exists. |
| “Cleartext HTTP/2 requires TLS ALPN.” | **False.** | `h2c` uses Upgrade or prior knowledge over cleartext TCP. |

## 11. Things to remember

- **A new TCP connection** for HTTP/1.1 or HTTP/2 over TCP starts with TCP setup; a **new HTTP request** can reuse an already-open connection.
- **`http://` and `https://` are not the same**: HTTPS over TCP also requires TLS. With HTTPS, **ALPN** decides `h2` or `http/1.1` when both sides support and agree on it.
- **HTTP/1.1** typically exchanges sequentially per TCP connection; **HTTP/2** multiplexes multiple streams over a single connection.
- **HTTP/2 is still subject to TCP's behavior**, especially latency, segment retransmission, and transport-layer head-of-line blocking.
- **Proxies, connection caching, IPv4/IPv6, TLS resumption, and redirects** can make the actual path differ from a simple direct-connection diagram.
- When debugging, determine in order **DNS → TCP connect → TLS/ALPN → HTTP version → HTTP request/response** to locate which layer has the issue. An HTTP status code only appears once the HTTP exchange phase is reached.

With this foundation, you can read HTTP/1.1 and HTTP/2 traffic accurately by layer, understand why some requests spend time in the `connect` step, why some reuse connections without handshakes, and why choosing HTTP/2 lets many requests run concurrently without making TCP's limits disappear.
