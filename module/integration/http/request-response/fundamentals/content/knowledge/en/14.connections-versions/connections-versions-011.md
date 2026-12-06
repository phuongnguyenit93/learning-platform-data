# ALPN, Alt-Svc, and Identifying the Actual Version Used

For the exact same URL `https://api.example.test/v1/products/42`, a browser might use **HTTP/1.1**, **HTTP/2**, or **HTTP/3** depending on client, endpoint, transport, and connection policy. One load might show `h2` in DevTools; another shows `h3`; meanwhile, the Java origin behind the CDN logs `HTTP/1.1`. All three observations **can simultaneously be true** because HTTP version is chosen **per hop**, never inferred directly from URL, port, or status code.

To answer "what version was actually used?", separate three questions:

1. **ALPN (*Application-Layer Protocol Negotiation*)**: during the TLS handshake, which **application protocol** did the endpoints choose for the connection, such as `h2`, `http/1.1`, or `h3` in a QUIC context?
2. **Alt-Svc (*Alternative Services*)**: did the origin **advertise an alternative service** that the client *may* try on future requests, such as HTTP/3 over UDP 443?
3. **Version actually used**: over which protocol was a given request actually transmitted **on the measured hop**, after negotiation, fallback, caching, proxies, and connection reuse?

**ALPN selects the protocol on a connection; Alt-Svc is discovery metadata for another connection target; actual version must be confirmed via tools and logs.** No ordinary HTTP header turns an already-open TCP connection into QUIC.

This lesson belongs to the **Connections and Versions** chapter of the **HTTP request–response fundamentals** module. We will connect discovery/negotiation to URLs, methods, status codes, headers, bodies, caching, redirects, content negotiation, and transport errors to read client–server journeys accurately.

## 1. Learning Objectives

After this lesson, you can:

1. Explain that ALPN is a **TLS extension**, distinct from HTTP request headers and **SNI**.
2. Read ALPN identifiers `http/1.1`, `h2`, and `h3`, distinguishing them from log labels `HTTP/1.1`/`HTTP/2`/`HTTP/3`.
3. Compare `h2` over **TLS/TCP** with `h3` over **QUIC/TLS 1.3/UDP**.
4. Explain cleartext `h2c` and why `Upgrade: h2c` is not a way to enable HTTP/3.
5. Parse `Alt-Svc: h3=":443"; ma=86400`, alternative hostnames/ports, and `clear`.
6. Distinguish **advertised**, **offered**, **selected**, and **used**; never treat one signal as proof of another.
7. Distinguish Alt-Svc from HTTP `3xx Location` redirects, DNS HTTPS/SVCB records, and HTTP caches.
8. Understand **authority/certificate validation** requirements when using an alternative service.
9. Diagnose differences across client–CDN, CDN–gateway, and gateway–origin hops.
10. Observe versions using `curl`, `openssl s_client`, Java 17 `HttpClient`, DevTools, and gateway logs.
11. Separate **TLS/ALPN/QUIC handshake** failures from HTTP `421`, `502`, `504`, and truncated response bodies.
12. Preserve HTTP semantics, especially **caching, redirects, content negotiation, and idempotency on retries**.

## 2. HTTP Semantics Stay Unchanged When Transport Protocol Changes

Consider the resource:

```text
URL:
https://api.example.test:8443/v1/products/42?locale=vi

Scheme:    https
Authority: api.example.test:8443
Path:      /v1/products/42
Query:     locale=vi
Method:    GET
```

Readable HTTP/1.1 request:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test:8443
Accept: application/json
Accept-Language: vi

```

**Semantically equivalent** request info, in decoded HTTP/2/3 form:

```text
:method         GET
:scheme         https
:authority      api.example.test:8443
:path           /v1/products/42?locale=vi
accept          application/json
accept-language vi
```

Equivalent response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
ETag: "p42-v7"
Vary: Accept-Language

{"id":42}
```

In HTTP/2/3, the status is represented as `:status=200`, the field section is HPACK/QPACK-encoded, and the body travels in DATA frames. Yet **method, target resource, status, representation, and cache semantics do not change**.

| Question | Right Way to Check |
| --- | --- |
| Is the URL HTTPS? | `https://` scheme |
| HTTP version on the client hop? | Actual negotiated/observed version |
| Did the server respond successfully? | HTTP status and **complete body** |
| Is the data the Vietnamese version? | `Accept-Language`, `Content-Language`, `Vary` |
| Is the body compressed? | `Content-Encoding`, not ALPN |
| Can a cache reuse it? | `Cache-Control`, `ETag`, `Vary` |
| Does the server advertise HTTP/3 capability? | `Alt-Svc` or matching discovery records |
| Did the request truly use HTTP/3? | QUIC/TLS ALPN `h3` and actual hop version |

**Do not look at `https://`, port 443, or a JSON response body and deduce HTTP/3.**

## 3. Three Protocol Branches: h1, h2, and h3

```mermaid
flowchart TB
    A["Client has HTTPS URL"] --> B{"Transport/protocol chosen"}
    B --> T["TCP connection"]
    T --> TL["TLS handshake, ALPN: h2 or http/1.1"]
    TL --> H2["HTTP/2 binary frames over TLS/TCP"]
    TL --> H1["HTTP/1.1 text messages over TLS/TCP"]
    B --> Q["QUIC connection over UDP"]
    Q --> QT["Integrated TLS 1.3, ALPN h3"]
    QT --> H3["HTTP/3 HEADERS/DATA over QUIC streams"]
```

- **HTTP/1.1 + HTTPS:** TCP + TLS, HTTP/1.x request/status lines.
- **HTTP/2 + HTTPS:** TCP + TLS, usually ALPN `h2`, binary frames and HPACK.
- **HTTP/3:** QUIC over UDP, integrated TLS 1.3, ALPN `h3`, HTTP/3 frames/QPACK.
- The two transports **TCP and QUIC/UDP** never share a single byte-stream connection.
- A client can keep multiple connections with different fallback and coalescing policies.

### 3.1. Table Separating Signals

| Information | Layer | Meaning | Does Not Prove |
| --- | --- | --- | --- |
| `https` | URI | Origin uses HTTPS | h2 or h3 |
| DNS A/AAAA | DNS | IP address for hostname | Actual HTTP version |
| TLS SNI | TLS | Server name requested for TLS context | Method/path/status |
| **ALPN** | TLS handshake | Selected application protocol | Target URL or upstream endpoint |
| **Alt-Svc** | HTTP response | Advertised alternative service | Current request used alternative |
| `Host` / `:authority` | HTTP | Target authority | Peer IP, user identity |
| QUIC version | QUIC transport | Transport version | ALPN or HTTP status |
| `:status=200` | HTTP response | Semantic success | Complete body arrived or h3 |
| Request/trace ID | Observability | Correlation | TLS session/stream ID |

## 4. ALPN: TLS Extension Negotiating the Application Protocol

**Application-Layer Protocol Negotiation**, standardized in **RFC 7301**, enables two TLS endpoints to agree on the **application protocol** before exchanging application-layer data.

A client can send a list of ALPN protocols inside **TLS ClientHello**. The server selects an appropriate protocol. If no mutually acceptable protocol exists per rules/context, the handshake can fail (e.g., TLS alert `no_application_protocol`).

### 4.1. TLS/TCP Handshake with HTTP/2

```mermaid
sequenceDiagram
    participant C as HTTPS Client
    participant S as HTTPS Server

    C->>S: TCP connect
    C->>S: TLS ClientHello: SNI=api.example.test, ALPN=[h2,http/1.1]
    Note over S: Select common compatible application protocol
    S-->>C: TLS handshake: ALPN selected h2
    Note over C,S: Verify certificate + complete TLS
    C->>S: HTTP/2 connection preface/SETTINGS
    C->>S: Stream 1 HEADERS: GET /v1/products/42
    S-->>C: Stream 1 HEADERS :status=200 + DATA
```

This diagram does not lock down exact TLS byte placement. **In TLS 1.3, the selected ALPN is carried in EncryptedExtensions**; do not claim it always sits in ServerHello as a blanket rule across all TLS versions.

### 4.2. Offered Does Not Equal Selected

```text
Client offers:
  h2
  http/1.1

Server selects:
  http/1.1

Actual application protocol on this TLS/TCP connection:
  HTTP/1.1
```

A log saying "client offered h2" **is insufficient** to conclude the server picked HTTP/2. Inspect the **selected protocol** and how requests are parsed on the connection.

There is no general requirement that the server pick the first token in the client's list; selection depends on capability and policy.

### 4.3. No Common ALPN

If no compatible application protocol can be chosen, the TLS handshake may fail. **Do not assume** every ALPN mismatch automatically falls back to HTTP/1.1; fallback happens only if client/endpoint permit and execute it per policy.

If the handshake fails **before any HTTP response**, the client receives neither status `500` nor any status at all. That is a **TLS/network error**, not an application-generated HTTP response.

### 4.4. ALPN Is Not an HTTP Header

Do not do this:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
ALPN: h3

```

A regular header named `ALPN` **cannot change** the protocol chosen during the TLS handshake. Nor can adding `?version=h3` to a URL turn TCP into QUIC.

### 4.5. ALPN Selection Is Bound to the Connection

A TLS/QUIC connection has already chosen its application protocol. When multiple HTTP/2/3 request streams run on the same connection, **ALPN is not renegotiated per stream**.

If a client opens a different connection or falls back to another transport, the new connection may end up with a **different ALPN result**.

## 5. Common ALPN Protocol Identifiers

| Identifier | Used In Context | Meaning |
| --- | --- | --- |
| `http/1.1` | TLS/TCP | HTTP/1.1 |
| `h2` | TLS/TCP | HTTP/2 |
| `h3` | QUIC/TLS 1.3 | HTTP/3 |
| `h2c` | Common name for cleartext HTTP/2 | **Not** an ALPN token for negotiating HTTP/2 over TLS |
| `HTTP/2.0` (log) | Application/server logs | Version label, not an ALPN protocol ID |
| `HTTP/3` (log) | Application/server logs | Version label, not an ALPN protocol ID |

### 5.1. HTTP/1.1 Without ALPN

In some compatibility contexts over TLS/TCP, HTTP/1.1 can be used even **without negotiated ALPN**. Thus not seeing `ALPN: http/1.1` in a log does not prove the connection lacks TLS encryption.

Conversely, to require HTTP/2 over TLS, proper protocol negotiation is needed; never "guess h2" if the server never confirmed it.

### 5.2. h2c: HTTP/2 Without TLS

In supporting environments, HTTP/2 can run in cleartext as `h2c` via **HTTP/1.1 Upgrade** or **prior knowledge**, without TLS ALPN.

Illustrative Upgrade request layout:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: Upgrade, HTTP2-Settings
Upgrade: h2c
HTTP2-Settings: <spec-compliant encoded value>

```

The `HTTP2-Settings` placeholder is not a valid literal wire value. HTTP/2 prior knowledge is a separate mechanism. **Never send `Upgrade: h2c` inside HTTPS to replace ALPN**, and **never send `Upgrade: h3` to upgrade to QUIC**.

## 6. HTTP/3 Uses ALPN Inside QUIC/TLS 1.3

HTTP/3 uses **QUIC transport over UDP** and **integrated TLS 1.3**. TLS handshake messages travel in **QUIC CRYPTO frames**, not TLS records over TCP like HTTPS/h2.

```mermaid
sequenceDiagram
    participant C as QUIC/HTTP3 Client
    participant S as QUIC/HTTP3 Server

    C->>S: QUIC Initial CRYPTO: ClientHello + ALPN h3
    S-->>C: QUIC Initial/Handshake CRYPTO: TLS handshake + select h3
    Note over C,S: Certificate validation, key schedule, and handshake finish
    C->>S: QUIC STREAM: HTTP/3 control stream SETTINGS
    S-->>C: QUIC STREAM: HTTP/3 control stream SETTINGS
    C->>S: QUIC request stream: HEADERS GET /v1/products/42
    S-->>C: Same stream: :status=200 + DATA + FIN
```

The sequence is simplified, omitting full TLS flights, SETTINGS ordering, 0-RTT/1-RTT, and QUIC packetization. The core point: **ALPN `h3` is negotiated inside the QUIC connection's TLS handshake**.

### 6.1. A TLS/TCP Probe Does Not Prove HTTP/3

`openssl s_client -connect host:443 -alpn h2,http/1.1` establishes **TLS/TCP**, letting you see negotiated h1/h2. It **does not open a QUIC connection**.

Passing `-alpn h3` to a TLS/TCP probe does not turn the connection into HTTP/3. Confirming h3 requires a **QUIC-capable client** and actual HTTP/3 transfer.

### 6.2. QUIC Version Differs from ALPN

- QUIC version determines transport packet/protocol format.
- ALPN `h3` determines the application protocol is HTTP/3.
- QUIC Version Negotiation is not HTTP `300`.
- A valid TLS certificate proves endpoint/origin identity as appropriate, **not** that the HTTP business request will succeed.

### 6.3. Handshake Failures May Have No HTTP Status

If UDP is blocked, QUIC handshake fails, certificate is invalid, or ALPN fails to select h3, failure occurs **before HTTP/3 HEADERS reach the server**. Never claim the server returned `404`/`500` when no HTTP response existed at all.

## 7. ALPN, SNI, Authority, and Peer IP

| Concept | Example | Meaning |
| --- | --- | --- |
| SNI | `api.example.test` | Hostname for TLS virtual hosting/certificate selection |
| ALPN | `h2` or `h3` | Connection's application protocol |
| HTTP/1.1 Host | `Host: api.example.test` | HTTP target authority |
| HTTP/2/3 `:authority` | `api.example.test` | Target authority inside HTTP message |
| Socket/QUIC peer | Edge IP and port | Network endpoint of current hop |
| `Forwarded` / `X-Forwarded-Proto` | `proto=https` | Proxy-supplied metadata if trusted |
| Tracing ID | `traceparent` | Multi-hop application correlation |

**SNI/ALPN belong to the handshake; Host/:authority belong to the request.** A single secure connection can serve multiple origins via connection coalescing if certificate/authority/endpoint checks pass; SNI and `:authority` need not match on every request over that connection.

### 7.1. Can One h2/h3 Connection Carry Multiple Authorities?

Yes, under valid **connection coalescing**:

```text
Connection negotiated h2/h3 and eligible:
  Stream 1: :authority = images.example.test
  Stream 3: :authority = api.example.test

Requirements:
  Certificate/origin authority checks,
  compatible endpoint, routing, and client policy.
```

Never treat "two hostnames resolve to the same IP" as sufficient alone. If the endpoint is not configured to serve a request's origin on that connection, HTTP **`421 Misdirected Request`** can be returned.

### 7.2. HTTPS Scheme Does Not Mean h3

A reverse proxy can accept browser h3 externally while forwarding to the origin over HTTP/1.1. On the internal hop, `request.getScheme()`/`X-Forwarded-Proto` may say `https`, yet **say nothing about the browser's ALPN**.

## 8. Alt-Svc: Advertising Alternative Services

**Alternative Services (Alt-Svc)**, specified in **RFC 7838**, lets an origin advertise **an alternative protocol/host/port** a client may use to reach resources **of that same origin**.

`Alt-Svc` commonly appears as an **HTTP response field**. It does not force immediate switching, open a socket on its own, or change the resource URL.

### 8.1. Basic Example

```text
Response sent over HTTP/2:
  :status      200
  alt-svc      h3=":443"; ma=86400
  content-type application/json

DATA:
  {"id":42}
```

Explanation:

- `h3`: alternative supports HTTP/3.
- `":443"`: port 443; the alternative's hostname **defaults to the origin hostname** in this shorthand.
- `ma=86400`: maximum lifetime of the advertisement in **seconds**, per rules and client policy.
- This current response **still traveled over HTTP/2**; Alt-Svc merely informs the client it may try h3 on another connection/request.
- If the network blocks UDP or the client lacks HTTP/3 support, it can keep using h2.

### 8.2. Alternative Host/Port

```http
HTTP/1.1 200 OK
Alt-Svc: h3="quic-edge.example.test:8443"; ma=3600
Content-Type: application/json
Content-Length: 9

{"id":42}
```

`quic-edge.example.test:8443` is the **alternative connection endpoint**. It **does not turn the target origin URL** `https://api.example.test/v1/products/42` into a new URL.

### 8.3. Common Parameters

| Component | Example | Function |
| --- | --- | --- |
| Protocol token | `h3` | Alternative protocol |
| Shorthand authority | `":443"` | Uses origin's hostname, port 443 |
| Full authority | `"quic-edge.example.test:8443"` | Alternative host/port |
| `ma` | `ma=3600` | Max advertisement validity age, in seconds |
| `persist` | `persist=1` | Hint to retain alternative across network changes per rules; optional |
| `clear` | `Alt-Svc: clear` | Requests clearing stored alternative services in matching scope |

Multiple alternatives can be advertised:

```http
Alt-Svc: h3=":443"; ma=86400, h2="tls-edge.example.test:8443"; ma=3600
```

This does not force the client to try all of them simultaneously; the client decides per policy, capability, and reliability.

### 8.4. Switching Protocol Does Not Change Target Authority

```text
User URL:
  https://api.example.test/v1/products/42

Alternative:
  h3="quic-edge.example.test:8443"

Network connection target:
  quic-edge.example.test:8443 (QUIC/UDP)

Logical HTTP/3 request:
  :method    GET
  :scheme    https
  :authority api.example.test
  :path      /v1/products/42
```

**`:authority` still represents the logical origin**, not the alternative edge's hostname. Mistakenly rewriting it can break virtual hosting, cache keys, and authorization.

### 8.5. Alternative Services Must Be Authoritative for the Origin

For HTTPS, the client needs appropriate assurance/certificate validation confirming the alternative endpoint **is authorized to serve the original origin**. Never skip hostname verification to force HTTP/3. An `Alt-Svc` string from an untrusted source is not permission to send secrets to an arbitrary server.

## 9. Alt-Svc Is Advertisement, ALPN Is Negotiation, Actual Is Outcome

```mermaid
flowchart TD
    A["Client sends GET over h2"] --> B["Response includes Alt-Svc: h3=:443"]
    B --> C["Client stores alternative if accepted"]
    C --> D{"Client chooses to try h3 on later request?"}
    D -->|"No"| H2["Keep appropriate h2/h1"]
    D -->|"Yes"| Q["QUIC UDP connect + TLS 1.3 + ALPN h3"]
    Q --> E{"QUIC/ALPN/certificate succeeded?"}
    E -->|"Yes"| H3["Actual h3 for new request"]
    E -->|"No"| F["Fallback or fail per policy"]
    F --> H2
```

Actually getting an h3 request requires multiple steps: client supports QUIC/H3, knows the alternative, has a working UDP path, passes certificate/authority validation, and negotiates the protocol.

### 9.1. Things That Can Keep the Client on h2

- No Alt-Svc state yet or state expired.
- Browser/tool lacks HTTP/3 support.
- UDP/443 blocked, or packet loss/MTU/path issues.
- Invalid certificate or ALPN `h3` mismatch.
- Client reusing an existing h2 connection.
- Parallel h3 connection attempt still connecting while h2 answers first.
- Enterprise/privacy/network policy disabling alternatives.
- Resource served from cache/Service Worker with no network request.
- Server advertising stale/wrong-port Alt-Svc.
- Anycast/POP differences where some edge locations support it and others do not.

**"Saw Alt-Svc" differs from "used h3".** Actual outcome belongs to the measured request/connection.

## 10. Alt-Svc Differs from HTTP Redirects

```text
Alternative service:
  URL: https://api.example.test/v1/p
  Alt-Svc: h3=":443"; ma=3600
  Target URL unchanged; transport/endpoint may change.

HTTP redirect:
  URL: https://api.example.test/v1/p
  HTTP 308 + Location: https://api.example.test/v2/p
  Client creates a new HTTP request to Location.
```

| Criterion | Alt-Svc | HTTP 3xx Redirect |
| --- | --- | --- |
| Signal | `Alt-Svc` response field | `3xx` + `Location` |
| Changes origin URL? | Never changes origin URL | Can change path/authority/scheme |
| Switches protocol? | Hints alternative protocol | Not its direct purpose |
| When applied? | Per client cache/policy after advertisement | Client acts per redirect semantics |
| Method/body | Does not alter HTTP semantics | `307`/`308` preserve method/body when followed; `303` usually switches to GET |
| Credential scope | Keeps original origin, still validates alternative | Must evaluate new origin and credential policy |
| Advertisement age | `ma` | Redirect caching per HTTP rules |

**Alt-Svc is not a "301 to enable h3".** And QUIC Retry handles address validation during handshakes, **not** an HTTP `307` redirect.

## 11. Alt-Svc Cache Differs from HTTP Response Cache

```http
HTTP/1.1 200 OK
Alt-Svc: h3=":443"; ma=86400
Cache-Control: public, max-age=60
ETag: "p42-v7"
Content-Type: application/json
Content-Length: 9

{"id":42}
```

- `ma=86400` governs **alternative service state**.
- `max-age=60` in `Cache-Control` governs **freshness of the HTTP response representation**.
- `ETag` is a representation validator, not an ALPN/Alt-Svc version.
- `Vary` governs cached variant selection by request fields.
- A browser cache HIT can **send zero new network requests**, so there is no "new HTTP version" for that cache-only lookup.

| State | What It Stores | Mechanism |
| --- | --- | --- |
| Alt-Svc state | Alternative protocol/host/port per origin | `Alt-Svc` and `ma` |
| HTTP cache | Response body, headers, freshness/validators | `Cache-Control`, `ETag`, `Vary` |
| DNS cache | Host/address and DNS metadata | DNS TTL/resolver policy |
| TLS resumption state | Info assisting future handshakes | TLS 1.3/session state |
| Connection pool | Connections with already-negotiated protocols | Client runtime/network |
| HPACK/QPACK tables | Field entries for header compression | HTTP/2/3 compression, not HTTP cache |

### 11.1. Alt-Svc: clear

```http
Alt-Svc: clear
```

The `clear` value tells clients to remove stored alternative services in the matching scope. During an h3 rollback, ensure stale advertised state does not keep sending clients to an endpoint no longer serving h3; whether clients receive and process `clear` depends on receiving a valid response and policy.

Never assume every browser instantly wipes all DNS, TLS sessions, HTTP response caches, and connection pools solely because `Alt-Svc: clear` arrived.

## 12. DNS HTTPS/SVCB Records: Another Discovery Channel

**DNS HTTPS/SVCB records** (e.g., per RFC 9460) can advertise ALPN tokens and alternative endpoint hints without waiting for the first HTTP response, if resolver and client support them.

Distinguish:

- **DNS HTTPS/SVCB:** service discovery metadata via DNS.
- **Alt-Svc:** alternative service advertisement inside an HTTP response.
- **ALPN:** negotiated application protocol in the actual connection's TLS handshake.
- **Actual HTTP version:** observed on the processed request over the chosen connection.

A DNS hint for h3 **does not prove** the UDP path, certificate/authority, ALPN, or HTTP/3 request actually succeeds.

### 12.1. A DNS Record Is Not an HTTP Response

DNS supplies metadata; it never returns `HTTP/3 200 OK` or a JSON representation. The client must still connect and perform the HTTP request. Never allow a DNS hint to bypass TLS hostname verification.

## 13. Typical Scenario: First Turn h2, Next Turn h3

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser
    participant E as HTTPS Edge

    C->>E: TCP connect
    C->>E: TLS ClientHello ALPN=[h2,http/1.1]
    E-->>C: ALPN selected h2
    C->>E: HTTP/2 GET /v1/products/42
    E-->>C: HTTP/2 200 + Alt-Svc h3=:443
    Note over C: Client records alternative if accepted
    C->>E: QUIC/UDP Initial + TLS1.3 ClientHello ALPN=h3
    E-->>C: QUIC/TLS h3 negotiated
    C->>E: HTTP/3 GET /v1/products/43
    E-->>C: HTTP/3 200 + DATA
```

What holds true:

1. The first response **traveled over HTTP/2**, even while advertising h3.
2. The next response **may** travel over h3, if the client tries and QUIC succeeds.
3. Browsers are not forced into this exact sequence; they may race in parallel, fall back, or already hold cached Alt-Svc.
4. Origin URL and HTTP semantics stay unchanged.
5. TLS ALPN is never "swapped in place" on the h2 connection: h3 uses a **separate QUIC connection**.

## 14. Fallback: Why h2 Is Still Used Even When h3 Was Advertised

```mermaid
sequenceDiagram
    participant C as Browser
    participant N as Network
    participant E as Edge

    Note over C: Has Alt-Svc h3 for origin
    C->>N: Try QUIC/UDP 443 + ALPN h3
    Note over N: UDP blocked or QUIC handshake fails to finish
    Note over C: Fallback per policy
    C->>E: TCP/TLS ClientHello ALPN=[h2,http/1.1]
    E-->>C: ALPN selected h2
    C->>E: GET /v1/products/42 via HTTP/2
    E-->>C: HTTP/2 response :status=200
```

This turn's **actual protocol is HTTP/2** on client–edge, regardless of Alt-Svc previously advertising HTTP/3. If a client runs in **h3-only** mode, it will fail instead of falling back.

### 14.1. UDP Errors Differ from Application Errors

- UDP blocked by firewall: QUIC handshake fails to complete.
- Invalid certificate/ALPN: TLS/QUIC error prior to HTTP.
- HTTP `404`: an **HTTP response** came back from application/proxy.
- HTTP `504`: the gateway generated a timeout response waiting on upstream.
- Browser uses h2 due to cached connection: does not necessarily mean the h3 endpoint is broken.

Never blame every "missing h3" case on a broken backend Spring controller.

## 15. Version Is Per Hop: CDN h3, Gateway h2, Origin h1

```mermaid
flowchart LR
    B["Browser"] -->|"HTTP/3 over QUIC/UDP, ALPN h3"| E["CDN Edge"]
    E -->|"HTTP/2 over TLS/TCP, ALPN h2"| G["API Gateway"]
    G -->|"HTTP/1.1 over TCP or TLS/TCP"| O["Java Origin"]
```

All of the following **can be true simultaneously**:

- Browser DevTools reports `h3`.
- CDN upstream log reports `HTTP/2`.
- Gateway upstream log reports `HTTP/1.1`.
- Java Servlet request log reports `HTTP/1.1`.
- Client receives `200` and identical JSON to other versions.

### 15.1. Proxies Translate Representations, Never Copy Raw Bytes

| Frontend Hop | Upstream Hop | What Must the Proxy Do? |
| --- | --- | --- |
| h3/QPACK/QUIC | h2/HPACK/TCP | Decode/encode header fields and frames/streams |
| h2/HPACK/TCP | h1/TCP | `:method`/`:path`/`:authority` → request line/Host |
| h1/TCP | h2 or h3 | Request line/Host → pseudo-headers, handle hop-by-hop fields |
| h1 response | h2/h3 response | Status line → `:status`, body → DATA framing |

HTTP/1.1's `Connection: keep-alive` and `Transfer-Encoding: chunked` **must not be sent verbatim** as regular HTTP/2/3 fields. Alt-Svc and forwarded metadata also need proper policies; never let clients dictate internal routing via untrusted headers.

### 15.2. Never Use One Single "Version" Field for the Entire Request Chain

Describe per hop:

```text
client_to_edge:
  transport = QUIC/UDP
  selected_alpn = h3
  http_version = HTTP/3

edge_to_gateway:
  transport = TLS/TCP
  selected_alpn = h2
  http_version = HTTP/2

gateway_to_origin:
  transport = TCP/TLS
  http_version = HTTP/1.1
```

If a **CDN cache HIT** avoids calling upstream, there are no edge→gateway/origin hops for that turn.

## 16. Connection Reuse and Coalescing Complicate Measurement

TLS/QUIC ALPN is negotiated when the **connection is established**. An HTTP client can keep that connection open across many requests, and connection pools can reuse it when origin/authority/security policies allow.

### 16.1. Not Every Request Performs a New TLS Handshake

```text
Connection C1:
  t=0      TLS ClientHello ALPN h2,http/1.1
  t=100ms  Selected ALPN h2
  t=150ms  HTTP/2 stream 1 GET /a
  t=500ms  HTTP/2 stream 3 GET /b
  t=900ms  HTTP/2 stream 5 GET /c
```

All three requests `/a`, `/b`, `/c` use the **one negotiated ALPN result** of connection C1. Not seeing a new ClientHello when `/c` begins **does not mean** HTTP/2 wasn't negotiated.

### 16.2. Connection Coalescing and Request Authority

HTTP/2 or HTTP/3 can reuse one connection across multiple origins when protocol, server authority/certificate, DNS/endpoint, and policy checks pass.

```text
HTTP/2 connection with selected ALPN h2:

  Stream 1:
    :authority images.example.test
    :path      /v1/banner.png

  Stream 3:
    :authority api.example.test
    :path      /v1/products/42

Valid only if matching coalescing checks are satisfied.
```

Never assume two hosts sharing an IP is sufficient. If a target authority is not properly served on the current connection, HTTP `421 Misdirected Request` can occur.

### 16.3. QUIC Migration Does Not Renegotiate ALPN per Stream

When a QUIC connection selected ALPN `h3` and later switches network paths (Wi-Fi → cellular) via valid QUIC connection migration, **the connection's ALPN does not change automatically**. Switching networks may fail the connection or require path validation, which is a transport event, not "h3 turning into h2" on the same connection.

If the client falls back to HTTP/2/TCP, it opens a **different connection** per policy.

## 17. Browser DevTools: Actual Protocol per Request

In many browsers, the Network panel has a **Protocol** or **Version** column (name/visibility depends on browser/version). Typical values:

- `h2` — HTTP/2 on browser → network endpoint hop.
- `h3` — HTTP/3 on browser → network endpoint hop.
- `http/1.1` — HTTP/1.1.
- Blank/unclear — may be Service Worker, cache, non-network request, or UI quirk.

### 17.1. Observation Workflow

1. Open DevTools → **Network** and enable the Protocol/Version column if hidden.
2. Trigger the specific API request.
3. Inspect **Request URL**, **Method**, **Status**, **Protocol**, and **Remote Address** if shown.
4. Check **Response Headers** for `Alt-Svc` and `Location`.
5. Check **Size/Transferred** and whether served from **memory cache/disk cache/Service Worker**.
6. Inspect Timing, waterfall, and redirect chain.
7. Repeat across clean/warmed states; separate first load from warmed-alternative runs.
8. Cross-check CDN/gateway access logs to learn upstream protocols.

### 17.2. A Seemingly Contradictory Log

```text
DevTools request:
  URL:      https://api.example.test/v1/products/42
  Protocol: h2
  Status:   200

Response header:
  alt-svc: h3=":443"; ma=86400
```

**Correct explanation:** the observed request used **h2**. The `Alt-Svc` header only advertises that the client may try h3 at a suitable later time. Do not conclude the browser "should have displayed h3".

### 17.3. Disable Cache Does Not Necessarily Clear Alt-Svc State

Browsers store separately:

- DNS cache and DNS HTTPS/SVCB hints.
- TLS resumption state.
- HTTP connection pools.
- Alt-Svc/alternative services state.
- HTTP response cache.
- Service Worker state.

Checking **Disable cache** in DevTools does not necessarily wipe all of these. When designing tests, know which state was reset or use a controlled profile/network lab. Never assume all browsers manage these states identically.

### 17.4. The Protocol Column Does Not Reveal the Origin Hop

If the browser talks to a CDN, Protocol describes only **browser↔CDN**. The Java origin behind it may receive HTTP/1.1. On a CDN cache HIT, the origin might **see no request at all**.

## 18. curl: Checking Actual HTTP Version, Not Just Desired Version

`curl` is convenient because it can attempt h1/h2/h3, log verbose ALPN, and print the transfer's version. However, capabilities depend on **how the binary was built**.

### 18.1. curl Preflight

```bash
curl --version
```

Verify support for **HTTP2** and **HTTP3/QUIC**. A binary built without HTTP3 will error on `--http3`; that is a **tool limitation**, not proof the server lacks support.

### 18.2. Testing Each Version

```bash
# api.example.test is an illustrative hostname.
# Replace with a real HTTPS endpoint you are permitted to test.

curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42'

# Only when curl build includes HTTP3/QUIC:
curl --verbose --http3 \
  'https://api.example.test/v1/products/42'

# Require h3-only, no fallback in this mode:
curl --verbose --http3-only \
  'https://api.example.test/v1/products/42'
```

Interpret carefully:

- `--http1.1` selects HTTP/1.1 for that transfer.
- `--http2` requests/prefers HTTP/2 and may use HTTP/1.1 when h2 cannot be negotiated per policy/conditions.
- `--http3` can attempt HTTP/3 and fall back to h2/h1 depending on build/implementation.
- `--http3-only` is ideal for testing the real h3 path; if UDP/QUIC fails, it errors rather than falling back.

**Always print and verify the actual version.**

### 18.3. Printing Status and Version

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http2 \
  'https://api.example.test/v1/products/42'
```

Example output:

```text
status=200 version=2
```

This is the **HTTP version for the transfer curl just executed**, not every hop through a CDN. On Windows, output sink may need `NUL` instead of `/dev/null` depending on shell environment.

### 18.4. Distinguishing Offer from Accept in Verbose Output

Verbose output may show lines like:

```text
ALPN: curl offers h2,http/1.1
ALPN: server accepted h2
using HTTP/2
```

This is an **illustrative log format**; exact formatting varies by curl/TLS backend version. "Offers" is **what the client proposed**, while "accepted" is **what the server selected**.

Never treat "ALPN: curl offers h2" as the negotiation outcome before seeing server selection and actual transfer.

### 18.5. Reading an Alt-Svc Response

```bash
curl --include --http2 \
  'https://api.example.test/v1/products/42'
```

If the response includes:

```text
alt-svc: h3=":443"; ma=86400
```

what is confirmed is that **the edge advertised the alternative**. To prove h3 actually works, test HTTP/3 with a QUIC-enabled build and check `%{http_version}`/verbose logs.

### 18.6. Using curl's Alt-Svc Cache

Curl provides `--alt-svc` to persist alternative-service cache if supported by the build:

```bash
# Run in a lab directory. Command may create alt-svc-cache.txt.
curl --verbose --alt-svc alt-svc-cache.txt \
  'https://api.example.test/v1/products/42'

# Next turn may consider the stored alternative:
curl --verbose --alt-svc alt-svc-cache.txt \
  'https://api.example.test/v1/products/43'
```

Do not claim the next turn **will definitely** be h3. It still depends on Alt-Svc validity, HTTP3/QUIC support, certificates, network path, client policy, and `ma` expiration.

### 18.7. Separating DNS/Connect/TLS/TTFB/Total

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'version=%{http_version} status=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  --http2 \
  'https://api.example.test/v1/products/42'
```

These milestones show the client's perspective and **are insufficient alone** to attribute timeouts to ALPN, QPACK, origin DB, or TCP HOL.

### 18.8. Keep Logs Safe

`curl --verbose`/`--trace` can expose Authorization, cookies, tokens, and sensitive URL queries. Never share raw production logs before redacting these fields.

## 19. openssl s_client: Checks ALPN on TLS/TCP Only

If an endpoint runs HTTPS/TCP, an OpenSSL build supporting `-alpn` lets you inspect whether the server picks `h2` or `http/1.1`:

```bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -alpn h2,http/1.1
```

Output may include:

```text
ALPN protocol: h2
```

### 19.1. Which Conclusions Are Valid?

**Valid:** the TCP/TLS connection **just opened by s_client** negotiated `h2`, if the output confirms it.

**Invalid:**

- Concluding the server served a `200` HTTP request after merely completing a handshake.
- Concluding the browser also selects h2 on another connection.
- Concluding CDN→origin uses h2.
- Concluding HTTP/3/QUIC works. Standard `s_client` uses TCP/TLS and **never opens QUIC**.
- Treating a handshake that proceeded without certificate verification as proof trust is valid.

### 19.2. SNI and ALPN Are Two Different Options

- `-servername api.example.test`: sets **SNI**.
- `-alpn h2,http/1.1`: advertises **application protocols**.

Do not pass `-alpn h3` to a TLS/TCP probe and treat it as an HTTP/3 test.

## 20. Java 17 HttpClient: Preferred Differs from Actual

JDK 17's `java.net.http.HttpClient` supports HTTP/1.1 and HTTP/2. **There is no `HttpClient.Version.HTTP_3` in the standard JDK 17 API.**

### 20.1. Example Using HttpClient

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class ActualHttpVersionDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/42?locale=vi"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString());

        System.out.println("Preferred: HTTP_2");
        System.out.println("Actual: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type")
                .orElse("(absent)"));
        System.out.println("Alt-Svc: " +
            response.headers().firstValue("Alt-Svc")
                .orElse("(not advertised)"));
    }
}
```

### 20.2. Proper Interpretation

1. `Version.HTTP_2` is the desired/preferred version, not a guarantee the server chose h2.
2. `response.version()` reflects the **actual HTTP version of the Java transfer**.
3. `response.statusCode()` is the **HTTP status**, not an ALPN protocol identifier.
4. `Alt-Svc` is a response field that may advertise an alternative; standard Java 17 HttpClient does not magically turn into an H3 stack.
5. `Redirect.NEVER` shows the initial `3xx` response without executing another request along a redirect chain.
6. `api.example.test` is an example hostname, **not guaranteed to resolve to a live server**; replace with an authorized test URL.
7. `BodyHandlers.ofString()` suits modestly sized bodies; a response body can still hit a transfer error before returning.

### 20.3. Request-Level Preferred Version

```java
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/products/42"))
    .version(HttpClient.Version.HTTP_2)
    .GET()
    .build();
```

You must still inspect `response.version()` to know the actual version. Never infer it from the version set on the request builder.

### 20.4. Do Not Fake ALPN via a Custom Header

```java
// Wrong goal: application headers do not control TLS/QUIC ALPN.
HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/products/42"))
    .header("ALPN", "h3")
    .GET();
```

That snippet does not enable HTTP/3, add QUIC transport to JDK 17, or alter the handshake that already occurred.

### 20.5. Spring Controller Logs Only the Inbound Hop's Protocol

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OriginProtocolDiagnostics {
    @GetMapping("/internal/diag/protocol")
    Map<String, String> getProtocol(HttpServletRequest request) {
        return Map.of(
            "inboundProtocol", request.getProtocol(),
            "requestScheme", request.getScheme()
        );
    }
}
```

Only enable diagnostic endpoints with **access control**. A Spring origin behind a gateway converting h3→h1 will log `HTTP/1.1`, while the browser speaks h3 to the CDN. `getScheme()` or `X-Forwarded-Proto` represents scheme in that context, **not an ALPN audit**.

## 21. Per-Hop Logs: How to Report Versions Reliably

Example conceptual structured log layout:

```text
edge_request:
  trace_id: 4a... (truncated)
  url_origin: https://api.example.test
  client_http_version: HTTP/3
  client_transport: QUIC/UDP
  client_selected_alpn: h3
  cache_status: MISS
  upstream_http_version: HTTP/2
  upstream_authority: gateway.internal.example.test

gateway_request:
  trace_id: 4a...
  inbound_http_version: HTTP/2
  inbound_selected_alpn: h2
  upstream_http_version: HTTP/1.1

origin_request:
  trace_id: 4a...
  inbound_http_version: HTTP/1.1
  route: GET /v1/products/{id}
  response_status: 200
```

These are **illustrative field names**, not standard config keys of any specific gateway.

### 21.1. What Changes on a Cache HIT?

If the edge gets a cache HIT, there may be no `gateway_request` or `origin_request` for that turn. Do not invent h2/h1 records in your analysis merely because a gateway/origin exists in the architecture.

### 21.2. Forwarded Headers Must Cross Trust Boundaries Safely

`Forwarded`, `X-Forwarded-Proto`, and `X-Forwarded-Host` may be used per proxy config, yet internet clients **can forge headers with identical names**. The gateway must strip/overwrite/normalize them before the origin trusts them.

Never use `X-Forwarded-Proto=https` to conclude the real client negotiated `h3`. Scheme `https` does not mean HTTP/3.

### 21.3. Trace IDs Differ from Connection IDs and ALPN

- `traceparent`/request ID: cross-hop correlation per policy.
- TLS/QUIC connection ID: per-hop connection identifier.
- HTTP/2 stream ID / QUIC stream ID: local stream identifier.
- ALPN: protocol selected during connection handshake.

If a proxy converts h3→h2→h1, no shared end-to-end stream ID exists. Use trace correlation, never match logs by identical stream IDs.

## 22. HTTP Cache and 304: Independent of ALPN

An HTTP cache can serve responses per `Cache-Control` or revalidate via `ETag`/`If-None-Match` over h1, h2, or h3.

### 22.1. Conditional Request

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v7"
Accept-Language: vi

```

The origin may respond:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Vary: Accept-Language

```

`304` **has no response body**. A cache with a valid stored copy reuses the older representation instead of re-downloading. In h2/h3, the equivalent status is `:status=304`.

### 22.2. CDN Cache HIT May Have No Origin Request

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as CDN Edge cache
    participant O as Origin

    B->>E: HTTP/3 GET /v1/products/42
    Note over E: Cache HIT, valid body present
    E-->>B: HTTP/3 :status=200 + DATA from cache
    Note over O: No request this turn
```

Client–edge actual version may be h3; the origin had no protocol at all **for a request that never reached it**. Never label the origin h3 just because the browser saw h3.

### 22.3. Vary and Content Negotiation

```text
Request A:
  accept: application/pdf
  accept-language: vi

Request B:
  accept: application/json
  accept-language: en
```

If the server returns different representations based on these fields, HTTP caches need matching `Vary`. ALPN/Alt-Svc/HTTP version **do not** select Vietnamese or PDF instead of `Accept`/`Accept-Language`.

### 22.4. Content-Encoding Differs from HPACK/QPACK

- `Content-Encoding: gzip`/`br`: compresses **representation/body** when used.
- HPACK: compresses HTTP/2 **header field sections**.
- QPACK: compresses HTTP/3 **header field sections**.
- ALPN: selects application protocol in TLS handshake.
- Alt-Svc: advertises an alternative service.
- HTTP cache: stores representations per caching semantics.

## 23. Redirects and Protocol Switching Between Two Requests

An HTTP response may return:

```text
:status  308
location https://files.example.test/download/42
```

If the client follows the redirect, it creates a new HTTP request to the target URL:

```text
Request 1:
  URL https://api.example.test/v1/download/42
  Protocol HTTP/2 (TLS/TCP ALPN h2)
  Response 308 Location files.example.test

Request 2:
  URL https://files.example.test/download/42
  Protocol HTTP/3 (QUIC/TLS ALPN h3)
  Response 200 + file bytes
```

No contradiction: two requests/destinations can pick different protocols.

### 23.1. Redirect Rules to Remember

- `307`/`308`: when auto-following, clients preserve method/body.
- `303`: usually transitions to GET except HEAD.
- `301`/`302`: many clients have historical compatibility behaviors for certain POSTs.
- When changing authority: protect Authorization/cookie scope, TLS validation, and origin policies.
- A redirect can create a **new request** and a **new connection**, triggering a **new ALPN handshake** if no matching connection is pooled.

Alt-Svc, by contrast, **keeps the target origin** and is never a reason to forward bearer tokens to a different origin URL.

## 24. HTTP Response Statuses Differ from TLS/QUIC Errors

| Observation | HTTP Response Status? | Meaning |
| --- | --- | --- |
| `200 OK` + complete body | Yes | HTTP success |
| `301`/`308` + `Location` | Yes | HTTP redirect |
| `304 Not Modified` | Yes | HTTP cache revalidation; no body |
| `400`/`404`/`415` | Yes | HTTP error per semantics |
| `421 Misdirected Request` | Yes | Authority/endpoint does not serve request on that connection |
| `425 Too Early` | Yes | HTTP early-data/replay protection |
| `429 Too Many Requests` | Yes | Rate-limit policy |
| `502 Bad Gateway` | Yes if gateway sent | Upstream error |
| `504 Gateway Timeout` | Yes if gateway sent | Gateway timed out waiting for upstream |
| TLS `no_application_protocol` | Not necessarily | ALPN negotiation failure |
| TLS certificate verify failure | No | Trust/handshake error |
| QUIC handshake/UDP timeout | No | Transport error prior to HTTP response |
| HTTP/2 `RST_STREAM` | Not necessarily | H2 stream aborted/errored |
| QUIC `RESET_STREAM` | Not necessarily | QUIC stream aborted/errored |
| QUIC `CONNECTION_CLOSE` | Not necessarily | Connection closed |
| QPACK field section undecoded | Indeterminate yet | Header decoder blocked |

### 24.1. "HTTP Status 0" Is Not Standard

An SDK may record `status=0` on network errors, yet HTTP defines no code 0. To confirm whether the server returned a real HTTP response, inspect the protocol's field section/status line and message completion.

### 24.2. 200 in HEADERS Does Not Guarantee Full Body Delivery

An HTTP/2 response with `:status=200` hit by `RST_STREAM` before `END_STREAM`, or an HTTP/3 stream reset before QUIC FIN, can be an **incomplete transfer**.

Check `Content-Length` if present, framing termination, expected bytes, and application checksums/integrity. Never treat a response as successful based solely on status headers.

## 25. Retries and Idempotency During Connection Fallback

**A QUIC handshake failing before sending the request** differs completely from **a POST reaching the origin whose response was lost**.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN/Gateway
    participant O as Order Service
    participant D as Database

    C->>E: HTTP/3 POST /v1/orders
    E->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: Commit succeeded
    Note over C,E: QUIC path failed before response returned to client
    O-->>E: HTTP 201 Created + Location
    Note over C: Uncertain whether side effect occurred
```

The client **not receiving `201`** does not prove the order was not created. Unconditionally falling back to HTTP/2 and resending POST risks creating duplicate orders.

### 25.1. Retrying by HTTP Semantics

| Method/Case | Property | Retry |
| --- | --- | --- |
| `GET`/`HEAD` | Safe/idempotent | Can retry in controlled fashion if endpoint obeys semantics |
| `PUT`/`DELETE` | Idempotent in intended effect | Check preconditions and side effects |
| `POST` | Not idempotent by default | Needs server-backed idempotency key or reconciliation |
| `PATCH` | Not idempotent by default | Per contract |
| H3 handshake failed before request | No application processing of h3 attempt yet | May try h2/h1 per policy |
| Lost POST response after sending | Side effects may have happened | Never retry blindly |

### 25.2. Idempotency-Key Example

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-create-req-001

{"productId":42,"quantity":1}
```

`Idempotency-Key` is a **regular HTTP field** per API contract if implemented by the server, **unrelated directly to ALPN or Alt-Svc**. The server must store/verify the key and payload and return the appropriate outcome, not merely check header presence.

### 25.3. 0-RTT and `425 Too Early`

HTTP/3/QUIC can use 0-RTT under TLS 1.3 resumption when conditions permit. Early data carries **replay risk**, so operations with side effects must be protected. `425 Too Early` is an HTTP status governing early-data handling, **not** a signal that "Alt-Svc expired".

## 26. Playbook: Server Advertised h3 Yet Browser Still Uses h2

Operations sees `Alt-Svc: h3=":443"` in responses, yet the Protocol column shows `h2`. Investigate in order:

### 26.1. Check Advertisement/Discovery

1. Did the actual response carry `Alt-Svc`?
2. Are origin, host, port, and `ma` valid?
3. Was there a `clear` value or an expired entry?
4. Does the advertised endpoint actually listen on UDP/QUIC/HTTP3?
5. Are DNS HTTPS/SVCB hints present, and does the client support them?
6. Is the resource served from browser cache/Service Worker?

### 26.2. Check Client

1. Does the browser/curl support and enable h3?
2. Is an existing h2 connection being reused?
3. Has the client recorded Alt-Svc yet or does it need another request?
4. Does an enterprise/privacy policy block QUIC?
5. Are network changes or Alt-Svc cache policies affecting it?
6. Did the client attempt h3 yet choose h2 fallback?

### 26.3. Check Network, TLS, QUIC

1. Does UDP reach the endpoint/port?
2. Did QUIC Initial/Handshake succeed?
3. Were TLS 1.3 certificate and origin authority verified?
4. Did ALPN on **QUIC** select `h3`?
5. Did MTU/path validation/packet loss cause handshake failure?
6. Does an h3-only client succeed on another lab network?

### 26.4. Check Actual Path

1. Which Protocol does DevTools actually show on **that specific request**?
2. What does curl `%{http_version}` report?
3. What inbound protocol/transport do edge access logs record?
4. Which protocols run on edge→gateway→origin?
5. Did a CDN HIT prevent the request from reaching origin?
6. Did a redirect send it to another origin?
7. Were there fallback attempts, connection resets, or errors?

### 26.5. Sample Diagnostic Conclusion

```text
Evidence:
  curl --http3-only: QUIC timeout on network A
  curl --http2: 200 via HTTP/2
  Browser: Protocol h2
  Edge: Alt-Svc h3=:443 advertised
  QUIC access logs: no completed handshakes from network A

Appropriate conclusion:
  h3 is advertised yet not successfully used from network A.
  Investigate UDP/QUIC path and re-test via lab network/endpoint.

Unsupported by evidence:
  Origin Java controller is broken.
  ALPN h2 is an error.
  HTTP status 200 must mean h3.
```

## 27. Quick Diagnostic Table

| Symptom | Accurate Understanding | Evidence Needed |
| --- | --- | --- |
| Protocol h2, Alt-Svc h3 | Actual h2, advertised h3 | DevTools + response |
| Client offers h2, server selects h1 | Actual h1 | Selected ALPN |
| `curl --http3` prints version 2 | H3 attempt fell back | Version + verbose |
| `curl --http3-only` unsupported | Binary lacks HTTP3 | `curl --version` |
| H3-only timeout, h2 OK | QUIC/UDP/path/config issue | UDP/QUIC logs |
| OpenSSL s_client ALPN h2 | TLS/TCP peer selected h2 | Do not infer h3 |
| Browser h3, origin h1 | Per-hop translation | CDN/gateway logs |
| HTTP `421` | Authority/coalescing routing | `:authority` and connection context |
| HTTP `504` | Gateway upstream timeout | Proxy/origin timings |
| DNS hint h3, actual h2 | Discovery does not force usage | Handshake/fallback |
| `Alt-Svc: clear` | Alternative state cleared per scope | Client stored state |
| HTTP `308` to new origin | Redirect chain | `Location`, credential policy |
| Cache HIT, no origin log | No upstream call this turn | Cache status |
| `200` then stream reset | Body may be incomplete | END_STREAM/FIN/length |

## 28. Correct Deployment Checklist

1. Define **origin URL** and target authority clearly.
2. Enable HTTP/1.1/2 over HTTPS/TCP with proper ALPN.
3. Enable HTTP/3/QUIC UDP listener with TLS 1.3, ALPN `h3`, and valid certificates.
4. Advertise Alt-Svc only for protocols/hosts/ports actually capable of serving.
5. Choose `ma` fitting rollout/canary/rollback; have a way to emit `clear` if needed.
6. Test DNS HTTPS/SVCB if used, yet verify actual handshakes.
7. Test h2/h3 on networks filtering UDP and verify fallback behavior.
8. Log version/ALPN/transport **per hop** and cache status.
9. Use request IDs/`traceparent` rather than matching stream IDs across different connections.
10. Maintain Host/:authority mapping and trusted forwarded-header boundaries.
11. Never leak credentials across origins on redirects against policy.
12. Never share bearer tokens/cookies in verbose/trace logs.
13. Verify cache `ETag`/`304`/`Vary` and representation integrity.
14. Enforce timeouts/retry budgets; avoid multiplying retries across layers.
15. Implement idempotency for POST/PATCH per application contract.
16. Measure protocol adoption, QUIC handshake success, fallbacks, p95/p99, and error rates.
17. Ensure clean rollback/fallback if h3 fails.
18. Never claim "h3 enabled system-wide" from an Alt-Svc header alone.

## 29. Controlled Investigative Practice

Suppose you own a lab endpoint with:

- TCP/443 supporting h1 and h2, proper TLS/ALPN.
- UDP/443 supporting QUIC/HTTP3 and ALPN h3.
- Health path response advertising `Alt-Svc: h3=":443"; ma=300`.
- Per-hop logs and ability to simulate blocked UDP in the lab.

| Test | How to Try | Outcome to Verify |
| --- | --- | --- |
| 1 | `curl --http1.1` | Actual h1 |
| 2 | `curl --http2` | Actual h2 if selected by peer, or logged fallback |
| 3 | `curl --http3-only` | Actual h3 or explicit QUIC failure |
| 4 | `curl --alt-svc` two turns | Client may store/apply alternative per policy |
| 5 | Block UDP in lab network | H3-only fails; supporting clients can fall back |
| 6 | Browser Network Protocol | Version per request and cache source |
| 7 | Redirect to another origin | May negotiate different ALPN on new request |
| 8 | CDN cache HIT | No origin request on HIT turn |
| 9 | `Alt-Svc: clear` | Alternative state cleared per scope |
| 10 | Conditional GET receiving `304` | Cache semantics stay version-independent |

Metrics to record:

```text
trace_id
url_origin
request_method
client_to_edge_transport
client_to_edge_http_version
client_selected_alpn
edge_cache_status
edge_to_gateway_http_version
gateway_to_origin_http_version
http_status_if_any
response_body_complete
connection_reused_or_new
redirect_count
alt_svc_advertised
fallback_attempts
handshake_or_network_error_if_no_status
```

You never need to store real tokens or raw cookies to measure protocols.

## 30. Common Misconceptions

- **"HTTPS automatically means HTTP/2."** False. Scheme does not determine HTTP version.
- **"Port 443 means h3."** False. TCP/443 differs from UDP/443.
- **"ALPN is an HTTP request header."** False. ALPN is a TLS extension.
- **"Client offered h2 means server selected h2."** False. Must check selected.
- **"Servers must always pick the first ALPN token."** Not a universal rule.
- **"ALPN h2 turns TCP into QUIC."** False. H2 and H3 use different transports.
- **"TLS 1.3 ALPN is always in ServerHello."** Inaccurate; TLS 1.3 uses EncryptedExtensions for the selected ALPN.
- **"`h2c` is the standard ALPN token for HTTP/2 over HTTPS."** False. Cleartext h2 uses other mechanisms.
- **"`Upgrade: h3` is enough to switch to HTTP/3."** False. H3 requires a QUIC/TLS handshake.
- **"OpenSSL s_client over TCP proves HTTP/3."** False. It does not use QUIC.
- **"SNI and ALPN identify the HTTP resource path."** False. HTTP target sits in Host/:authority/:path.
- **"`:authority` always equals peer IP."** False. It represents the HTTP origin target.
- **"`Alt-Svc` means the current request is h3."** False. Alt-Svc only advertises an alternative.
- **"`ma=86400` is the TTL of the JSON body."** False. It is the lifetime of the alternative advertisement.
- **"With Alt-Svc, clients must switch to h3 immediately."** False. Client policy decides.
- **"An alternative hostname changes the URL."** False. The target origin stays the same.
- **"Alt-Svc is like an HTTP 308 redirect."** False. Redirects create a new request to Location.
- **"An alternative endpoint needs no certificate for the original origin."** False. Authority/trust must still be verified.
- **"DNS HTTPS/SVCB hinting h3 forces requests to use h3."** False. Hints are not actual usage.
- **"A TLS connection picks a new ALPN for every HTTP/2 stream."** False. ALPN is chosen per connection.
- **"Connection coalescing is always valid whenever two hosts share an IP."** False. Security/authority checks apply.
- **"Browser h3 means Java origin also uses h3."** False. CDNs can translate h3→h2→h1.
- **"`X-Forwarded-Proto: https` proves HTTP/3."** False. Scheme is not HTTP version.
- **"`curl --http3` always forces h3 to succeed."** False. Fallback and feature constraints apply.
- **"`curl --http3-only` failing proves the API is broken."** False. Could be tool/UDP/h3 endpoint issue.
- **"Alt-Svc and DevTools h2 contradict each other."** False. Advertised differs from actual.
- **"Response cache HIT means the origin received the request."** False. There may be no upstream hop.
- **"`421` is always an ALPN failure."** False. It concerns target origin/connection routing.
- **"TLS/QUIC handshake failure yields HTTP status 500."** Not necessarily any HTTP response.
- **"`504` proves UDP is blocked."** False. Gateway timeouts have many causes.
- **"`200` in headers means the whole body arrived."** False. Stream completion is required.
- **"0-RTT for POST is always safe because TLS is present."** False. Anti-replay/idempotency are required.
- **"Not receiving a POST response proves the origin did not commit."** False. Reconciliation is required.

## 31. Self-Check Exercises

**Scenario A.** A URL begins with `https://`. Is that enough evidence the request uses h2/h3?

**Scenario B.** Client offers `h2,http/1.1`, server selects `http/1.1`. What protocol runs on the TLS/TCP connection?

**Scenario C.** Logs show only "ALPN offered h2". What info is needed to confirm actual HTTP/2?

**Scenario D.** With TLS 1.3, is it accurate to say the server always sends the ALPN choice inside ServerHello?

**Scenario E.** You run `openssl s_client -alpn h3` over TCP. Does that prove QUIC/H3 is working?

**Scenario F.** DevTools Protocol shows `h2`, and the response includes `Alt-Svc: h3=":443"; ma=86400`. Which protocol did that request use?

**Scenario G.** Origin `api.example.test` advertises `Alt-Svc: h3=":443"`. What are the alternative hostname and port?

**Scenario H.** Origin advertises `h3="quic-edge.example.test:8443"`. Does the client rewrite the URL to `quic-edge`?

**Scenario I.** A client uses the alternative to fetch `https://api.example.test/v1/p`. What must the logical HTTP `:authority` be?

**Scenario J.** What effect does `Alt-Svc: clear` have on alternative state?

**Scenario K.** Do `Cache-Control: max-age=60` and `Alt-Svc: ma=86400` serve the same function?

**Scenario L.** DNS HTTPS record hints h3, while the actual request uses h2. Is there a contradiction?

**Scenario M.** A client has Alt-Svc h3, yet UDP/443 is blocked. If fallback is permitted, what can it use?

**Scenario N.** `curl --http3-only` reports the binary lacks support. Is that proof the server does not support h3?

**Scenario O.** `curl --http3` prints `version=2`. What was the actual protocol for that transfer?

**Scenario P.** The browser reports h3, while the Java origin logs h1. Describe a proxy chain explaining both.

**Scenario Q.** Does `X-Forwarded-Proto: https` prove the browser used HTTP/3?

**Scenario R.** Two origins point to the same IP, yet the certificate is invalid for the second origin. Should coalescing happen by default?

**Scenario S.** A server returns `421` after TLS ALPN h2 succeeded. Why can this still occur?

**Scenario T.** An HTTP `308 Location` redirects to `files.example.test`. Is that Alt-Svc? Might the next request need a new ALPN?

**Scenario U.** A CDN returns a cache HIT over h3 and the origin has no log. Was there any origin HTTP/3 request for that turn?

**Scenario V.** A client receives `:status=200` and then QUIC stream resets mid-body. Is the response complete?

**Scenario W.** An order-creation POST committed yet the response was lost; should the client retry uncontrollably after falling back h3→h2?

**Scenario X.** Java 17 uses `HttpClient.Version.HTTP_2`, yet `response.version()` is `HTTP_1_1`. What was the actual version of the Java transfer?

**Scenario Y.** An ALPN mismatch causes TLS to fail before any HTTP request. Is any standard HTTP status guaranteed?

**Scenario Z.** A QUIC connection selected `h3` and then switched networks via migration. Does each stream need a new ALPN?

**Scenario AA.** A browser does not use h3 despite the server advertising a valid Alt-Svc. Name three areas to inspect.

**Scenario AB.** A conditional GET receives `304`. Is there a body, and does it alter Alt-Svc discovery?

**Scenario AC.** An HTTP/3 response carries `Content-Encoding: br`. Which mechanism chose HTTP/3, compressed headers, and compressed the body?

**Scenario AD.** Browser→CDN uses h3, CDN→gateway uses h2, gateway→origin uses h1. How should "the HTTP version of the request" be reported?

### Suggested Answers

1. **A:** No. `https` is a scheme; actual version is determined by negotiation and connection.
2. **B:** HTTP/1.1 over TLS/TCP.
3. **C:** Selected ALPN, actual transfer version, and connection context.
4. **D:** No. TLS 1.3 sends the selected ALPN in EncryptedExtensions.
5. **E:** No. A TLS/TCP probe does not open QUIC/H3.
6. **F:** Actual `h2`; the header only advertises `h3`.
7. **G:** Host `api.example.test`, port `443`.
8. **H:** No. The alternative endpoint differs from the origin target URL.
9. **I:** `api.example.test`.
10. **J:** Clears stored alternatives per the scope/semantics of `clear`.
11. **K:** No. One governs response freshness; the other governs alternative advertisement lifetime.
12. **L:** No. A DNS hint does not guarantee actual h3; network, ALPN, and policy still apply.
13. **M:** Possibly h2 or h1 over TLS/TCP depending on support and policy.
14. **N:** No. That is a curl binary limitation.
15. **O:** HTTP/2 for that transfer.
16. **P:** Browser→CDN h3, CDN→gateway h2, gateway→origin h1.
17. **Q:** No. The `https` scheme does not indicate browser ALPN.
18. **R:** No. Certificate/origin authority and coalescing conditions must be satisfied.
19. **S:** ALPN selected the protocol, yet the server does not serve the request's `:authority` on that connection.
20. **T:** An HTTP redirect. The new origin URL may require a new connection/ALPN.
21. **U:** No. A CDN HIT can skip calling the origin.
22. **V:** No. The body is incomplete even though status headers arrived.
23. **W:** No. POST has side effects; an idempotency key or reconciliation is required.
24. **X:** HTTP/1.1 on the Java client hop.
25. **Y:** No. No HTTP response may exist at all.
26. **Z:** No. ALPN belongs to the connection, not individual streams.
27. **AA:** Client capability/state; UDP/QUIC/TLS/ALPN; actual protocol/fallback per-hop logs.
28. **AB:** `304` has no body; HTTP cache validation is separate from Alt-Svc discovery.
29. **AC:** ALPN `h3` selected the protocol; QPACK compressed header fields; `br` compressed the body.
30. **AD:** Report per-hop h3/h2/h1 rather than collapsing into one end-to-end version.

---

**Remember:** **ALPN** chooses the application protocol during a **connection's TLS handshake**: `h2` or `http/1.1` over TLS/TCP, `h3` over QUIC/TLS 1.3. **Alt-Svc** merely **advertises an alternative protocol/host/port** serving the same origin, with `ma` as advertisement validity rather than JSON cache TTL; it does not switch the current request and is not an HTTP `3xx` redirect. **Actual version** must be verified from **selected ALPN/actual transfer, `curl %{http_version}`, Java `response.version()`, DevTools Protocol, and per-hop logs**. Because clients can reuse/fallback/coalesce connections, serve from cache, or traverse CDN h3→gateway h2→origin h1, always separate **offered**, **selected**, **advertised**, and **actually used**. When errors happen, separate TLS/QUIC handshake failures from HTTP statuses, confirm complete response bodies, and **never retry POST blindly** without knowing whether the transaction committed.
