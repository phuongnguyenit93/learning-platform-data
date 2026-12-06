# TLS termination and protocols at downstream hops

You open `https://api.example/v1/orders/42`. The browser indicates the connection uses HTTPS. Does that prove **the entire path from browser to order-processing service is TLS-encrypted**? Not necessarily. A CDN or reverse proxy may have terminated the browser's TLS connection, decrypted the HTTP message, and called the backend over a separate connection. That downstream connection might use cleartext HTTP/1.1, HTTP/2 over TLS, or another protocol per the system's architecture.

Understanding **TLS termination** is the key to not confusing "HTTPS in the public URL" with "every hop is secure," not confusing the edge's certificate with upstream identity, and not assuming the HTTP version used by the client is the version the backend actually receives. A system may receive HTTP/3 from clients while calling HTTP/1.1 behind the edge, or enforce mTLS between services even when inbound requests only use one-way HTTPS.

This lesson belongs to the **HTTP Intermediaries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. It connects knowledge of URLs, methods, status codes, headers, bodies, protocol versions, and connections to the real request–response path, cache/redirect/content-negotiation decisions, and transport error diagnostics.

After this lesson, you will be able to:

- Draw TLS and HTTP boundaries at **each hop**, distinguishing TLS passthrough, TLS termination, and TLS re-encryption/bridging.
- Explain HTTPS, certificate verification, **SNI**, **ALPN**, HTTP `Host`/`:authority`, and upstream identity — related concepts that are not synonymous.
- Read a model such as HTTP/3 client → HTTP/2 edge → HTTP/1.1 backend without assuming a single protocol version across the journey.
- Distinguish **one-way TLS**, **mutual TLS (mTLS)**, application-layer user authentication, and proxy-trusted identity.
- Understand why a gateway must handle message framing, `Connection`, `Transfer-Encoding`, and trailers when translating HTTP versions.
- Explain redirect loops, `Secure` cookies, spoofed `Forwarded`/`X-Forwarded-Proto`, certificate mismatches, `421`, `502`, `503`, and `504`.
- Analyze streaming, WebSocket, gRPC, HTTP/3 QUIC, draining/retries, and early-data replay risks.
- Use Java 11 to model client configuration and upstream selection **without generating network I/O**.

## 1. Distinguishing HTTPS, TLS, HTTP, and connection hops

An HTTPS URL provides the **scheme** and **authority** telling the client which resource to access:

~~~text
https://api.example/v1/orders/42
│       │           └── resource path
│       └── public authority
└── HTTPS scheme
~~~

In direct communication, the client normally establishes one transport connection, performs TLS with the server, verifies the server against the target name, and exchanges HTTP inside the protected channel. When intermediaries are present, however, each link can be a **new connection** with different roles and security policies.

~~~mermaid
flowchart LR
    C["Browser"] -->|"TLS A: public HTTPS"| E["Edge / reverse proxy"]
    E -->|"Connection B: HTTP or HTTPS"| G["Gateway"]
    G -->|"Connection C: HTTP or HTTPS"| O["Origin service"]
~~~

Three questions must be answered **separately**:

1. **Who connects to whom?** Client ↔ edge, edge ↔ gateway, gateway ↔ service.
2. **Where does TLS terminate?** Does each hop have TLS, and who is permitted to read HTTP content?
3. **What is the HTTP version on each hop?** HTTP/1.1, HTTP/2, HTTP/3, or another protocol?

You cannot deduce answers to questions 2 or 3 merely from seeing `https://` in the address bar.

### 1.1. End-to-end HTTP semantics do not imply end-to-end TLS

HTTP preserves concepts like `GET`, `POST`, `200 OK`, `Content-Type`, or `Cache-Control` across versions and intermediaries. TLS, however, protects **a single connection within the boundary of a TLS session**; if the edge terminates TLS and opens a new session, the HTTP bytes have been **decrypted at the edge**.

Example:

~~~text
Logical HTTP request: GET /v1/orders/42

Client == TLS A ==> Gateway -- HTTP/1.1 --> Origin
                    (can read HTTP)
~~~

The HTTP message retains its end-to-end method/target semantics, yet TLS A **does not pass through** the gateway. Therefore, saying "requests have end-to-end semantics" does not give them end-to-end cryptographic confidentiality.

### 1.2. Distinguishing encryption in transit from data protection at endpoints

TLS protects confidentiality, integrity, and authentication of a **properly configured connection channel**. TLS alone does not:

- Prevent a trusted-but-compromised proxy from reading requests.
- Keep credentials out of access logs.
- Prevent a backend from granting wrong permissions to a user.
- Prevent a cache from serving tenant A's data to tenant B.
- Guarantee the body is application-layer encrypted while in RAM or on disk.

Do not judge security solely by the browser padlock icon; evaluate the **entire hop chain and which parties are allowed to decrypt**.

## 2. Three common models: passthrough, termination, and re-encryption

### 2.1. TLS passthrough

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS maintained across edge"| L["L4 / TLS passthrough"]
    L -->|"Forward TLS bytes"| O["Backend TLS endpoint"]
~~~

In **TLS passthrough**, the intermediary forwards TLS traffic **without terminating the client's TLS session**. The backend (or a downstream TLS endpoint) receives the TLS handshake and decrypts application data.

Consequences:

- A passthrough intermediary **cannot inherently read TLS-encrypted methods, paths, cookies, or HTTP bodies**.
- It can load-balance using network/connection info; in some architectures it may inspect unencrypted handshake metadata such as SNI, yet **has no HTTP path** for L7 routing.
- The server certificate the client verifies typically belongs to the **downstream** TLS endpoint, not an edge-terminated certificate.
- If a WAF needs to inspect HTTP content or route by `/v1/orders`, an **authorized HTTP decryption point** must exist somewhere.

**Caution with terminology:** "L4 load balancer" does not automatically guarantee passthrough in every product; one product can offer both passthrough and TLS termination modes.

### 2.2. TLS termination at the edge

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTPS / TLS A"| E["Reverse proxy: terminates TLS A"]
    E -->|"Cleartext HTTP B"| O["Origin"]
~~~

In this model:

1. The client verifies the edge's public certificate for the origin it accesses.
2. The edge completes the TLS handshake and **decrypts the HTTP request**.
3. The edge performs routing/auth/WAF/caching or forwarding.
4. The edge sends the upstream request over a **separate connection B**, e.g., HTTP/1.1 without TLS.

Pros: the edge can implement host/path routing, CORS handling, caching, and HTTP policies. Risk: the **edge → origin** leg is unencrypted in this example, so network trust, data sensitivity, eavesdropping risks, and deployment policy must be evaluated.

Cleartext HTTP on an internal network **is not automatically wrong in every infrastructure**, yet cannot be described as "encrypted end-to-end." Systems handling sensitive data commonly use TLS on the upstream leg as well.

### 2.3. TLS termination followed by re-encryption (TLS bridging)

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS A: client ↔ edge"| E["Edge: decrypt and process HTTP"]
    E -->|"TLS B: edge ↔ origin"| O["Origin"]
~~~

Here there are **two independent TLS sessions**:

- **TLS A:** the client authenticates the public termination point (edge) per URL.
- **TLS B:** the edge acts as a TLS client, authenticating the origin/upstream per configured identity.

The edge still **reads HTTP** in the middle. Re-encryption protects data on hop B, **without creating a single continuous TLS session from client → origin**.

| Model | Who reads HTTP request at edge? | Is there TLS on edge → backend? | Can edge route by path? |
|---|---|---|---|
| Pure passthrough | No | TLS passes through to downstream endpoint | No, without decrypting HTTP |
| Termination + HTTP upstream | Yes | No | Yes |
| Termination + HTTPS upstream | Yes | Yes, new TLS session | Yes |
| Termination + mTLS upstream | Yes | Yes, both upstream sides verify certificates if configured properly | Yes |

**Do not equate "TLS bridging" with "TLS passthrough."** Both may have TLS behind the edge, yet only passthrough preserves the client's TLS channel all the way to the distant endpoint without intermediate decryption.

## 3. One-way TLS and mTLS: authenticating whom?

### 3.1. Standard one-way HTTPS/TLS

In an everyday HTTPS connection, the TLS client verifies the server's identity:

~~~text
Browser -- TLS --> api.example
   verifies server certificate and target name per trust policy
~~~

The server presents an appropriate certificate and completes the handshake; the client validates certificate chain, expiration, hostname identity, and trust policy conditions. **This does not prove the user is logged in**: login/cookies/Bearer tokens belong to the application layer.

### 3.2. Mutual TLS between gateway and backend

~~~text
Gateway (TLS client) == mTLS ==> Backend (TLS server)
          verifies server cert   verifies client cert
~~~

With **mTLS**, both sides are configured to authenticate the TLS peer identity. That suits protecting service-to-service connections and enforcing policies on who may open connections upstream.

Yet mTLS **does not replace per-API-call authorization**. A gateway holding a valid certificate must still verify whether a request for user A is authorized to read user B's orders.

### 3.3. Client-to-edge mTLS does not "carry forward automatically" after termination

A client may authenticate with a certificate to the edge:

~~~text
Client == client certificate + TLS A ==> Edge
Edge   == mTLS B ==> Backend
~~~

On TLS B, the backend **directly sees only the edge's TLS identity**, not TLS A's handshake or client certificate as a natural part of TLS B.

If the backend needs to know the client authenticated via certificate, there must be a **secure identity-assertion mechanism** across the trust boundary, such as edge-verified metadata, signatures, or an internal channel protected per contract. Never trust a header like:

~~~http
X-Client-Cert-Verified: true
~~~

just because an external client sent it. The edge must strip forged fields, and the backend must trust assertions only from authorized upstreams.

### 3.4. TLS identity and API identity are two distinct layers

| Question | Component normally responsible |
|---|---|
| "Am I connected to the real `api.example`?" | TLS certificate/hostname validation |
| "Is the gateway connected to the real `orders.internal`?" | Upstream TLS validation / service identity |
| "Which caller is allowed to use the backend connection?" | mTLS/service policy, network authorization |
| "Is this user allowed to view order 42?" | Application authentication and authorization |
| "Can this response be stored for other users?" | HTTP caching policy and sensitivity rules |

Never drop authorization because mTLS is enabled; likewise, never disable TLS verification just because a Bearer token is present.

## 4. Certificates, hostnames, and trust when calling HTTPS upstreams

### 4.1. Verifying the right target name

Gateway connects to:

~~~text
https://orders.internal:8443
~~~

It should verify the server certificate against the **authorized upstream identity**, such as a DNS name or service identity in the appropriate certificate/trust domain. Certificate verification is not just "chain signed by any CA": it also requires hostname/identity matching, validity period checks, and verification policy conditions.

If a backend only holds a certificate for `orders.internal` while the gateway uses a different name, do not "fix" it by **disabling hostname verification globally**. Fix the upstream name, certificate SAN, or trust/identity configuration properly.

### 4.2. Public and upstream certificates do not have to match

Across two independent TLS sessions:

~~~text
Client == TLS A: cert for api.example ==> Gateway
Gateway == TLS B: cert for orders.internal ==> Backend
~~~

This can be an entirely sound architecture: the client only verifies the public origin `api.example`, while the gateway verifies upstream `orders.internal`. **Never use the internal hostname to build public `Location` redirects**, and do not force backends to always present the edge's public certificate when upstream identity is designed separately.

### 4.3. Expired certificates, untrusted CAs, and name mismatches

| Failure | Likely hop | How to analyze |
|---|---|---|
| Client sees certificate name mismatch | Client ↔ public edge | URL, certificate SAN, SNI, virtual host |
| Client does not trust public edge CA | Client ↔ edge | Trust store, chain, certificate deployment |
| Gateway fails to verify upstream | Edge/gateway ↔ backend | Upstream certificate, CA trust, identity matching |
| Backend rejects TLS client certificate | mTLS gateway ↔ backend | Client cert, policy, chain, expiration, permissions |
| Certificate rotated yet some clients fail | Hop-dependent | Deployment rollout, session reuse, trust config |

**Do not describe all cases above categorically as "HTTP 502."** A gateway might translate an upstream TLS failure into `502`, `503`, or another configured response. If client–edge TLS fails to establish, the client may **receive no HTTP response/status code at all**.

### 4.4. Rotation and avoiding single points of failure

When rotating certificates:

1. Ensure valid certificates/CA trusts are distributed to the right TLS peers.
2. Avoid deploying expired certificates or ones lacking SANs for required names.
3. Test handshakes from the **actual hop using** the certificate, not just inspect files on one machine.
4. Monitor verification errors by hostname, service, and connection pool.
5. Restrict private-key read permissions and enforce auditing.

Certificate rotation belongs to **identity and key governance**, not routine changes like changing `Content-Type` or editing an HTTP route.

## 5. SNI, ALPN, and HTTP authority: three different signals

These three pieces of information are easily lumped together as "hostname/HTTP protocol," yet belong to separate layers:

| Signal | Layer where it appears | Primary role |
|---|---|---|
| **SNI** (Server Name Indication, when used) | TLS handshake | Helps the TLS endpoint select an identity/config matching the hinted name |
| **ALPN** (Application-Layer Protocol Negotiation) | TLS handshake / TLS integrated in QUIC | Negotiates application protocol such as `h2` or `http/1.1` per mutual capability |
| `Host` (HTTP/1.1) | HTTP request | Authority of the resource/request target |
| `:authority` (HTTP/2/3) | HTTP field block | Request authority in newer HTTP versions |
| **Upstream address/service identity** | Gateway routing + connection config | Actual destination the gateway connects to and verifies |

### 5.1. SNI is not Host

Suppose a client initiates a TLS handshake with SNI `api.example`. Over TLS, each HTTP request's authority must still be validated by the server per origin/virtual-host rules. **Do not assume every request on the same connection shares the initial SNI authority.**

Specifically with HTTP/2, one TLS connection may be used for requests to other origins **when coalescing conditions and origin-serving authority are satisfied**. If the server rejects an authority on that connection, `421 Misdirected Request` may apply.

### 5.2. SNI is not user authentication proof

SNI is a hint for selecting a TLS context, **not credentials**, and contains no HTTP path. It may be visible or protected differently depending on deployed TLS mechanisms; never base authorization on an arbitrary SNI string.

### 5.3. ALPN decides one connection's protocol, not the whole system's

Client and edge can negotiate:

~~~text
TLS A: ALPN = h2
~~~

While the gateway opens an upstream connection:

~~~text
TLS B: ALPN = http/1.1
~~~

There is no contradiction: **two independent TLS connections**, each making its own protocol choice. A backend supporting only HTTP/1.1 does not force the browser down to HTTP/1.1 if the gateway receives HTTP/2 and translates properly.

## 6. HTTP/1.1, HTTP/2, and HTTP/3 across hops

### 6.1. Valid path combinations

~~~text
Model A
Client -- H1 over TLS --> Edge -- H1 cleartext --> Service

Model B
Client -- H2 over TLS --> Edge -- H1 over TLS --> Service

Model C
Client -- H3 over QUIC/TLS 1.3 --> Edge -- H2 over TLS --> Service

Model D
Client -- H2 over TLS --> Gateway -- H2 over mTLS --> Service
~~~

These are **architectural examples**, not mandatory combinations. A gateway can perform protocol conversion according to each hop's configuration and capabilities.

### 6.2. Comparing transport layers

| Feature | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| HTTP message representation | Text start-line and header lines | Binary frames/streams, pseudo-headers | Field sections/frames over QUIC streams |
| Typical transport | TCP, usually TLS for HTTPS | TCP + TLS for HTTPS (cleartext modes also specified) | QUIC, integrated TLS 1.3 |
| Independent HTTP stream multiplexing | Not like H2/H3 | Yes | Yes |
| H1-style `Connection` field | Used per H1 rules | **Forbidden** | **Forbidden** |
| `Transfer-Encoding: chunked` | Usable for H1 framing | **Not used / forbidden** | **Not used / forbidden** |
| `Content-Encoding: gzip` | Valid representation metadata | Still valid | Still valid |
| Graceful connection close | H1 connection management | Stream/`GOAWAY` and transport | QUIC stream/connection management, `GOAWAY` |

**HTTP/3 is not "HTTP/2 over TCP plus TLS 1.3."** HTTP/3 uses QUIC; TLS 1.3 is integrated into QUIC's handshake and security. Advertising H3 support requires matching UDP/QUIC paths, firewall rules, routing, and observability.

### 6.3. HTTP/3 at the public edge does not require HTTP/3 at the backend

A practical architecture:

~~~mermaid
flowchart LR
    B["Browser"] -->|"UDP/QUIC + HTTP/3"| C["CDN edge"]
    C -->|"TCP/TLS + HTTP/2"| G["API gateway"]
    G -->|"TCP/TLS + HTTP/1.1"| O["Origin"]
~~~

It remains **one logical request** to the public URL, yet three protocol versions can span the hops. The gateway will:

1. Extract HTTP semantics from the inbound field block/stream.
2. Select target/upstream.
3. Construct a valid HTTP message in the outbound version.
4. Forward request content and trailers in the proper format.
5. Receive status, headers, content, and build a valid response for the return hop.

There is no reason the client should observe upstream framing bytes if the gateway translates properly; conversely, a conversion error can trigger `502` or a stream error.

### 6.4. How is H3 advertised?

Clients can learn that a service supports HTTP/3 through discovery/advertisement mechanisms such as `Alt-Svc` or DNS HTTPS records when deployed. That **does not guarantee** every request will use H3: client capabilities, UDP network conditions, policies, and service health may keep it on H2/H1.

An illustrative response:

~~~http
HTTP/2 200
alt-svc: h3=":443"; ma=86400
content-type: application/json
~~~

This is a **human-readable presentation of an HTTP/2 response**, not H2 wire format. `Alt-Svc` is an alternative-service advertisement mechanism with its own validation and usage rules; it does not alter the displayed URL or grant permission to bypass TLS checks.

## 7. Message framing when changing protocols: reconstruct, do not just copy headers

### 7.1. HTTP/1.1 chunked

An illustrative H1 response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

~~~

Lines in this transcript represent wire syntax with proper H1 CRLFs. After dechunking, actual content is **5 ASCII bytes `hello`**, without the chunk-size lines `5` and `0`.

If a gateway translates this response to H2/H3, it **must not** remove `Transfer-Encoding` while leaving chunk markers inside DATA frames. The gateway must parse H1 framing and generate content/frames for the target protocol.

### 7.2. Content-Encoding is not Transfer-Encoding

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
~~~

Here:

- `Content-Type` states the representation's media type.
- `Content-Encoding: gzip` states the content bytes must be decompressed to read JSON.
- `Transfer-Encoding: chunked` states the **H1 framing on this hop**.

A gateway **dechunking** H1 content can keep the gzip bytes intact; `Content-Encoding` remains valid. If the gateway actually decompresses/transforms the representation, it must update field metadata, content length, validators, and cache policy where applicable.

### 7.3. `Content-Length`, stream length, and dangerous conflicts

~~~http
POST /orders HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100
~~~

An HTTP/1.1 sender **must not send both** `Transfer-Encoding` and `Content-Length` in the same message. Parser disagreement between gateway and backend over request boundaries can cause **HTTP request smuggling**.

A gateway must:

1. Parse input per RFC and reject malformed/conflicting framing as needed.
2. Never forward both interpretations upstream.
3. When changing versions, build valid framing/content and verify content-length if present.
4. Handle methods/statuses with constrained content—like `HEAD`, `204`, or `304`—per their rules.
5. Preserve valid trailer metadata per recipient capability; never let trailers control framing or subvert authentication.

### 7.4. HTTP/1.1 connection-specific fields

H1 request:

~~~http
GET /items HTTP/1.1
Host: api.example
Connection: X-Hop-ID, close
X-Hop-ID: edge-7
Accept: application/json

~~~

When forwarding, a proxy must remove the received `Connection` header and fields nominated by it, such as `X-Hop-ID`. `close` applies only to the current connection, **not requiring the next hop to close identically**.

In HTTP/2 and HTTP/3, H1-style connection-specific fields such as `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, and `Upgrade` are **forbidden**. `TE` has a limited exception in requests for value `trailers`. Never forward forbidden fields into H2/H3 to "keep keep-alive."

## 8. Public HTTPS scheme and forwarded info to the backend

With TLS termination at the edge:

~~~text
Browser --HTTPS--> Edge --HTTP--> Backend
~~~

The backend sees its direct connection from the edge as **cleartext HTTP**, yet the public URL the browser called is HTTPS. This mismatch affects generating redirects, absolute URLs, cookies, and HTTPS policies.

### 8.1. Example upstream request with metadata

Client sends:

~~~http
GET /account HTTP/1.1
Host: api.example
Cookie: sid=REDACTED

~~~

Edge may create upstream request:

~~~http
GET /account HTTP/1.1
Host: account.internal
Forwarded: for=192.0.2.10;proto=https;host=api.example
Cookie: sid=REDACTED

~~~

This is an **example of a specific proxy contract**, not a mandatory header set across all systems. Here, the gateway forwards the cookie only to a backend **permitted to receive that session cookie**; proxies may apply different policies per service. `for=192.0.2.10` uses a documentation address; `proto=https` describes the **proxy-reported client-side scheme**, and does not turn the upstream hop into HTTPS.

### 8.2. `X-Forwarded-Proto` and `Forwarded` can be spoofed

A client on the Internet can also send:

~~~http
X-Forwarded-Proto: https
Forwarded: proto=https;host=admin.example
~~~

**Never trust those lines by default.** A sound design:

1. The edge determines public scheme/host from the verified connection and routing.
2. The edge strips/normalizes forwarded fields arriving from untrusted sources.
3. The edge emits fresh metadata upstream per contract.
4. The backend trusts metadata only from connections/gateways inside the configured trust boundary.
5. For sensitive apps, use a **configured public base URL** rather than constructing URLs from client-supplied values.

### 8.3. Why do HTTPS redirect loops happen?

A common failure:

~~~text
Browser GET https://api.example/login
  → Edge terminates TLS, forwards http://backend/login
  → Backend sees scheme=http, returns 301 Location: https://api.example/login
  → Browser GET https://api.example/login again
  → Repeats
~~~

Here the backend **does not know the public scheme**, so it redirects endlessly despite the client already using HTTPS. Fixes:

- Configure public origin/proxy-awareness on the backend.
- Trust `Forwarded: proto=https` or `X-Forwarded-Proto` only from trusted edges.
- Designate **one layer responsible for canonical HTTPS redirects** to avoid two layers misfiring.
- Inspect the full `Location` chain and which hop produced the status.

Do not "fix" it by disabling all HTTPS redirects if product requirements mandate HTTPS.

## 9. Secure cookies, HSTS, Origin, and URLs generated after TLS termination

### 9.1. Secure cookies

A browser session cookie may be set as:

~~~http
Set-Cookie: sid=REDACTED; Secure; HttpOnly; SameSite=Lax; Path=/
~~~

`Secure` instructs user agents to send the cookie only over channels meeting cookie security requirements—typically HTTPS—per current browser rules. The backend receiving HTTP behind an edge **does not mean the browser used HTTP**.

The backend needs to know the **trusted public scheme** to set cookies properly. `HttpOnly` reduces JavaScript cookie access, and `SameSite` governs certain cross-site behaviors; those attributes **do not replace TLS** and do not automatically prevent CSRF.

### 9.2. Cookie Domain and Path belong to the public URL

If the backend hostname is `orders.internal` while the browser is on `api.example`, the response:

~~~http
Set-Cookie: sid=REDACTED; Domain=orders.internal; Secure
~~~

may be rejected by the user agent because the domain does not match the public origin. Scope cookies to the public URL; never leak internal hostnames via `Set-Cookie` or `Location`.

### 9.3. HSTS signals the browser; it does not encrypt upstreams

A public HTTPS response may include:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

HSTS per RFC 6797 instructs user agents to use HTTPS for the specified host and scope for the stated duration once validly recorded. It **does not guarantee** gateway ↔ backend uses TLS, nor is it a policy every non-browser HTTP client enforces automatically.

When enabling `includeSubDomains`, ensure related subdomains properly support HTTPS; do not enable it blindly if legacy services remain. HSTS operates at the **user agent and public origin boundary**, not as an upstream TLS config replacing mTLS.

### 9.4. `Origin`, CORS, and mixed content

A browser making a cross-origin call sends:

~~~http
Origin: https://app.example
~~~

`Origin` identifies the origin of the initiating context per browser rules, **not proof of user authentication**. CORS controls whether browsers allow cross-origin access to responses; the server must still enforce authentication and authorization.

An HTTPS web app calling an unprotected HTTP resource can hit browser **mixed content** restrictions. Edge TLS termination does not relax the requirement that the **public API URL** satisfy browser protocol/scheme rules.

## 10. HTTP authentication, proxy authentication, and identity across hops

### 10.1. Authorization on API requests

~~~http
GET /orders/42 HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

The Bearer token may be forwarded by the edge to the backend, or verified by the edge and replaced with a protected identity assertion per contract. **There is no universal rule requiring gateways to forward raw tokens verbatim**, yet a gateway must not alter authorization semantics without an authorized model.

Specifically:

- Never put tokens in access logs.
- Never send tokens to unauthorized upstreams.
- Never trust a client-crafted `X-Authenticated-User`.
- Validate **audience, scope, and resource permissions**, not just token signature.
- Never treat mTLS between edge and backend as authority to act for arbitrary users.

### 10.2. Forward proxies have 407, origins have 401

A request may traverse:

~~~text
Client → Corporate forward proxy → Public edge → Backend
~~~

The forward proxy can return `407 Proxy Authentication Required` using `Proxy-Authenticate`/`Proxy-Authorization`. The target API can return `401 Unauthorized` with `WWW-Authenticate`.

Do not confuse the two credential sets:

| Context | Auth-required status | Related fields |
|---|---|---|
| Proxy receiving current hop | `407` | `Proxy-Authenticate`, `Proxy-Authorization` |
| Origin/resource | `401` | `WWW-Authenticate`, `Authorization` |

If the forward proxy uses `CONNECT` to tunnel HTTPS, `407` can occur **before TLS to the public origin is established**. In that case, the client has not received any response from the API endpoint.

### 10.3. CONNECT tunnels and TLS termination

With a normal HTTP forward proxy:

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

After a successful CONNECT response establishes the tunnel, the client can negotiate TLS directly with `api.example`'s TLS endpoint through the tunnel. **A forward proxy tunnel does not terminate that TLS**; it forwards bytes. If an organization employs authorized TLS inspection, the termination point and trust model differ and must be evaluated separately.

HTTP `CONNECT` merely sets up the tunnel; never mistake the proxy's `200 Connection Established` for the `200 OK` of `GET /orders/42` run afterward.

## 11. Streaming, SSE, WebSocket, and gRPC: impact of TLS termination

### 11.1. HTTP streaming and Server-Sent Events (SSE)

A server may return a streaming response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Transfer-Encoding: chunked
~~~

This is an **illustrative H1 response header block**, not a full wire transcript. The server may emit events over time. If the gateway **buffers the entire response before sending**, clients will not see events on time even though TLS and HTTP status succeeded.

For streaming, evaluate:

- Gateway buffering and flush policies.
- Idle timeouts and total request deadlines.
- Backpressure/flow control.
- Outbound framing style (H1 chunked differs from H2/H3 DATA frames).
- Stream cancellation when clients disconnect.

### 11.2. WebSocket over HTTP/1.1

An H1 WebSocket handshake can look like:

~~~http
GET /chat HTTP/1.1
Host: chat.example
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

~~~

If accepted per standard:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

~~~

A TLS-terminating gateway can support **`wss://`** and continue WebSocket downstream/upstream, provided it handles the handshake/tunnel properly. Never copy `Connection: Upgrade` into HTTP/2/3 because H1 connection-specific fields are prohibited in those versions.

### 11.3. WebSocket with HTTP/2/3

HTTP/2 defines **extended CONNECT** per RFC 8441 when supported; HTTP/3 has a corresponding mechanism per RFC 9220. Setup **differs from the HTTP/1.1 `101 + Upgrade` handshake**. If a gateway translates between versions, it must explicitly support the extension and corresponding mapping rather than assuming every WebSocket upgrade works through any proxy.

### 11.4. gRPC and HTTP/2

Standard gRPC uses HTTP/2 for its streaming patterns, binary gRPC framing, and trailers. A gateway accepting public HTTP/3 or H1 from another client does not automatically call gRPC upstreams properly without the needed protocol support.

Common failures:

- Gateway lacks h2 upstream support while the service only accepts HTTP/2 gRPC.
- Timeouts/buffering cut streams short.
- Trailers are dropped, preventing clients from receiving accurate gRPC status.
- Transport HTTP status `200` does not prove the gRPC application call succeeded when separate status/trailers exist.

**Takeaway:** TLS termination lets the edge read requests, yet **does not automatically ensure every protocol layered on HTTP will be proxied properly**.

## 12. Connections, pools, keep-alive, and draining are per-hop

~~~text
Browser -- H2 connection A --> Gateway
Gateway -- H1 pooled connection B --> Service
~~~

The gateway can reuse B across many requests while the browser reuses A across many H2 streams. The two pools and lifecycles have no one-to-one dependency.

### 12.1. `Connection: close` does not propagate to HTTP/2

H1 backend returns:

~~~http
HTTP/1.1 200 OK
Connection: close
Content-Length: 2

OK
~~~

The gateway must **close connection B** after the response per H1 rules. It **is not required** to close browser H2 connection A, and must not emit a `connection: close` field in the H2 response.

### 12.2. GOAWAY and graceful draining

When an edge/gateway or backend prepares to stop:

1. Stop accepting new requests/streams using protocol mechanisms.
2. Let in-flight work finish within a time limit.
3. Use appropriate signals like `GOAWAY` for H2/H3 as needed.
4. Close connections once finished or when the deadline expires.

If a gateway closes an upstream connection mid-flight, clients may see stream resets or `502`/`504` depending on timing and product behavior. For side-effectful `POST` requests, **never auto-retry** without idempotency guarantees.

### 12.3. Early data (0-RTT) and replayability

TLS 1.3 provides **early data (0-RTT)** under certain conditions. With QUIC/HTTP/3, using 0-RTT also carries **replay** risk: a request may be replayed under an applicable threat model.

A payment or state-mutating API must not rely solely on TLS to ensure once-only execution. You must:

- Disallow early-data processing for non-replay-safe operations per appropriate policy.
- Use idempotency contracts and transaction deduplication where needed.
- Understand `425 Too Early` (RFC 8470) as a signal tied to early-data processing risk, **not** an assurance that every POST can safely be retried unconditionally.
- Control retries at client, proxy, and backend, since retry amplification can also come from layers outside 0-RTT.

**0-RTT is not enabled by default for every request**, nor is it unique to HTTP/3; inspect the actual TLS session and configuration.

## 13. Failures that only appear across multiple TLS/protocol hops

### 13.1. Pre-HTTP TLS failures differ from HTTP error responses

| Situation | What might client/gateway see? | Hop to inspect |
|---|---|---|
| Public edge certificate does not match `api.example` | TLS validation failure, possibly **no HTTP status** | Client ↔ edge |
| Gateway does not trust backend certificate | Upstream handshake failure; client may see `502` depending on gateway | Gateway ↔ backend |
| Backend rejects mTLS client cert | TLS handshake/auth failure; may produce upstream error at gateway | Gateway ↔ backend |
| Edge supports HTTP/3 but UDP/QUIC is blocked | Client may fall back per capability, or timeout/fail to connect | Client ↔ edge |
| Expected ALPN protocol unsupported | Failed negotiation or valid fallback | TLS/HTTP protocol negotiation |
| Wrong `Host`/`:authority` or connection coalescing | Possibly `421 Misdirected Request` | HTTP routing/origin validation |
| Gateway has no available backend | Possibly `503 Service Unavailable` | Route/upstream pool |
| Gateway receives invalid upstream response | Possibly `502 Bad Gateway` | Upstream protocol/framing |
| Gateway waits past upstream deadline | Possibly `504 Gateway Timeout` | Upstream/timeout policy |

**Do not try to force an HTTP status code onto every TLS error.** A TLS handshake failing before any HTTP message begins has no HTTP response to carry a status.

### 13.2. `421 Misdirected Request`

If a server receives a request on a connection but cannot/will not serve that authority per HTTP semantics, `421` is a possible status. Diagnosis should examine:

- SNI/TLS certificate and authority to serve the origin.
- The actual request `Host`/`:authority`.
- HTTP/2 connection reuse/coalescing.
- Gateway routes and virtual hosts.

Never assume `421` always means "broken DNS" or try to fix it by disabling certificate validation.

### 13.3. 502, 503, and 504

~~~text
Gateway → upstream
  ├─ invalid response received                → commonly 502
  ├─ no ready instances / overloaded          → commonly 503
  └─ upstream did not reply within deadline   → commonly 504
~~~

This is a **common classification pattern**, not an absolute mapping across all products. Timeouts can happen during connect, TLS handshake, request write, or response read; logs should record **hop phase** and deadline so causes are not confused.

### 13.4. Redirect loops after TLS offload

Symptoms:

~~~text
GET https://api.example/
  301 Location: https://api.example/
  301 Location: https://api.example/
  ...
~~~

Checks:

1. Does the backend view the public scheme as HTTPS or HTTP?
2. Are `Forwarded`/`X-Forwarded-Proto` normalized by the edge?
3. Are two layers both redirecting to HTTPS or canonical hosts?
4. Is `Location` constructed from a valid public base URL?
5. Is a cache holding an old redirect, e.g. `301`/`308`?

### 13.5. Streaming stalls despite `200` status

If the edge buffers a response long-term or times out the stream, the client may observe `200` headers without timely events/body. Do not conclude "upstream is healthy" solely from the status; measure time-to-first-byte, streaming flushes, bytes over time, and end-of-stream.

## 14. Caching, redirects, and content negotiation when the edge terminates TLS

### 14.1. A CDN receiving HTTPS can serve from cache

~~~mermaid
flowchart TD
    C["Client HTTPS GET"] --> E["TLS edge / CDN"]
    E --> K{"Valid cached response?"}
    K -->|"Hit"| R["Return directly over TLS A"]
    K -->|"Miss / revalidate"| O["Connect to upstream B"]
    O --> R
~~~

On a cache hit, **there is no upstream request B for that call**. That is valid when the cache complies with HTTP Caching and freshness, `Vary`, authentication, status, and validator conditions.

### 14.2. `Vary` and representation selection

Client:

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=120
~~~

If a CDN caches a gzip copy for Vietnamese, it must not serve it indiscriminately to clients not accepting gzip or requesting a different language. TLS termination allows the CDN to inspect request fields and apply caching policies, yet does not make the policy automatically correct.

### 14.3. Personalized responses

Request:

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Cookie: sid=REDACTED

~~~

A shared cache must obey special restrictions for requests carrying `Authorization` and response directives. For sensitive personal data, APIs typically set:

~~~http
Cache-Control: private, no-store
~~~

`Vary: Cookie` **does not replace authentication** and does not ensure caches are safe for private data. Edge TLS permission to read tokens does not permit storing or logging those tokens.

### 14.4. HTTPS redirects and caching

An edge may return:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example/v2/orders
Cache-Control: max-age=600
Content-Length: 0

~~~

`308` is a permanent redirect by status semantics; `Cache-Control` governs response freshness, **not** "wait 600 seconds before following the redirect." When an origin returns a wrong scheme/host due to misunderstanding TLS offload, the redirect can be cached and persist even after the configuration is fixed.

## 15. Practical debugging: identifying TLS and HTTP per hop

### 15.1. Build a hop table before guessing

| Hop | Source → destination | Transport/TLS | HTTP version | Who authenticates whom? |
|---|---|---|---|---|
| A | Browser → public edge | QUIC/TLS 1.3 | H3 | Browser verifies public origin |
| B | Edge → gateway | TCP/TLS | H2 | Edge verifies gateway, possibly mTLS |
| C | Gateway → service | TCP/TLS | H1 | Gateway verifies service, possibly mTLS |

This is an **illustrative architecture**, not the actual layout of any real website. Replace entries with actual configuration and logs **from each real hop**.

### 15.2. Observation questions

1. What are the public URL's scheme, authority, method, and path?
2. Where does TLS terminate? Passthrough, termination, or bridging?
3. Which certificate is presented on hop A/B/C? What name is verified?
4. Is mTLS used on any hop? Which peer identity authorizes connections?
5. What are SNI/ALPN on each connection, and what is the actual HTTP protocol?
6. Is H2/H3 downgraded to H1 upstream? Are buffering or framing conversions taking place?
7. Does the backend receive the public scheme/host **from a trusted proxy**?
8. Do `Location`, `Set-Cookie`, CORS, and HSTS align with the public URL?
9. Did the status originate at origin, edge, gateway, cache, or WAF?
10. At which layer do timeouts/retries occur, and are requests state-changing?
11. Do logs redact `Authorization`, `Cookie`, proxy credentials, and sensitive payloads?
12. Are `Vary`/caching and `Content-Encoding` conversions verified properly?

### 15.3. Reference commands for observing protocols

~~~bash
# Observe handshake, HTTP version/status/response headers per curl capabilities.
curl -v https://api.example/

# Request HTTP/2 if curl supports it; does not force servers to choose H2.
curl --http2 -v https://api.example/

# Use only if curl is built with HTTP/3 support.
curl --http3 -v https://api.example/

# Inspect certificate/TLS ALPN over an H1/H2-style TCP/TLS connection.
openssl s_client -connect api.example:443 \
  -servername api.example -alpn h2,http/1.1
~~~

These domains are **illustrative**; commands are not executed in this lesson. These tools observe only the **client → connected endpoint hop**; they do not reveal what version gateway → backend uses without infrastructure logs, telemetry, or configuration. `openssl s_client` here uses **TCP/TLS**, not inspecting HTTP/3 handshakes running over QUIC.

**Caution:** curl's `-k`/`--insecure` flag skips TLS validation and should only be used in controlled testing when truly needed; never turn it into a production workaround for certificate errors.

### 15.4. Common symptoms and causes

| Symptom | Potential cause | Specific check |
|---|---|---|
| Browser shows certificate error before loading page | Public TLS certificate/hostname/trust | SAN, chain, SNI, expiration, TLS config |
| Client uses HTTPS yet backend sees HTTP | Edge TLS termination | Intended design vs missing upstream TLS; trusted public scheme |
| API loops redirecting to the same HTTPS URL | Backend misreads scheme or multiple redirect policies | `Forwarded`/`X-Forwarded-Proto`, public base URL |
| Cookie fails to store | Incompatible Domain/Path/Secure/SameSite | Public host/scheme, `Set-Cookie` |
| Gateway returns `502` for one backend only | Upstream certificate/ALPN/protocol mismatch | TLS B, certificate identity, port, H1/H2 |
| Client sees `421` | HTTP authority and connection mismatch | `:authority`/`Host`, origin policy, H2 coalescing |
| HTTP/3 fails to connect while H2 works | QUIC/UDP/network/client support | UDP path, H3 advertisement, edge support |
| SSE lags despite immediate backend sends | Gateway buffering/flush/timeouts | TTFB and per-chunk timing per hop |
| gRPC errors despite HTTP `200` | Trailers/gRPC status never reached client | H2 stream/trailers/protocol support |
| HTTP/2 malformed message | H1 connection-specific fields leaked into H2 | `Connection`, `Transfer-Encoding`, gateway conversion |
| `504` after POST, backend logged processing | Timeout across hops | Deadlines and idempotency/reconciliation |
| Cache serves wrong language | Wrong `Vary` or representation metadata | `Accept-Language`/`Accept-Encoding`/cache key |

## 16. Java 11+: simulating client configuration and upstream plan without network calls

The following example illustrates **two separate concerns**: a client may *prefer* HTTP/2 when calling a public URL, while a gateway may have an independent **HTTPS/H1 upstream plan**. All objects live in memory; the program **does not call `send()`**, open connections, or perform TLS handshakes.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;
import java.util.Map;
import java.util.Set;

public class TlsHopPolicyDemo {
    static final class UpstreamPlan {
        final URI target;
        final String protocol;
        final boolean requireMutualTls;

        UpstreamPlan(URI target, String protocol, boolean requireMutualTls) {
            this.target = target;
            this.protocol = protocol;
            this.requireMutualTls = requireMutualTls;
        }
    }

    static final Set<String> ALLOWED_PUBLIC_HOSTS =
        Set.of("api.example");

    static final Map<String, UpstreamPlan> ROUTES = Map.of(
        "/v1/orders",
        new UpstreamPlan(
            URI.create("https://orders.internal:8443"),
            "HTTP/1.1", true)
    );

    static boolean isSegmentPrefix(String path, String prefix) {
        return path.equals(prefix) || path.startsWith(prefix + "/");
    }

    static UpstreamPlan selectPlan(URI publicUri) {
        // Assumes URL was already parsed and validated by the HTTP gateway.
        if (!"https".equalsIgnoreCase(publicUri.getScheme())
                || publicUri.getHost() == null
                || !ALLOWED_PUBLIC_HOSTS.contains(
                    publicUri.getHost().toLowerCase(
                        java.util.Locale.ROOT))) {
            throw new IllegalArgumentException("Unexpected public origin");
        }

        String path = publicUri.getRawPath();
        if (path == null || path.contains("%")) {
            // Demo rejects encoded paths to avoid ambiguity in a minimal model.
            throw new IllegalArgumentException("Unsupported raw path");
        }
        for (Map.Entry<String, UpstreamPlan> route : ROUTES.entrySet()) {
            if (isSegmentPrefix(path, route.getKey())) {
                return route.getValue();
            }
        }
        throw new IllegalArgumentException("No matching route");
    }

    public static void main(String[] args) {
        URI publicUri = URI.create(
            "https://api.example/v1/orders/42");

        // Only constructs client; HTTP_2 is a preferred version setting,
        // not proof of the actual negotiated protocol.
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(4))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder(publicUri)
            .header("Accept", "application/json")
            .GET()
            .build();

        UpstreamPlan plan = selectPlan(request.uri());
        System.out.println(request.uri());
        // https://api.example/v1/orders/42
        System.out.println(client.version());
        // HTTP_2 (client configuration level, no network)
        System.out.println(plan.target);
        // https://orders.internal:8443
        System.out.println(plan.protocol);
        // HTTP/1.1 (illustrative upstream policy)
        System.out.println(plan.requireMutualTls);
        // true (intended policy, no real mTLS)
    }
}
~~~

### 16.1. What the example shows

- Public URL and upstream URI **differ**; the gateway is a routing boundary.
- The client's HTTP version connecting to the edge **does not force** the backend to use the same version.
- `https://orders.internal:8443` only expresses an intent to connect over upstream TLS; it **does not prove** the server certificate is valid.
- `requireMutualTls = true` is an **example policy flag**, not actual `SSLContext`, client certificate, or trust store setup.
- `followRedirects(NEVER)` lets the application inspect `Location` before issuing any follow-up request.

### 16.2. Do not copy into a production gateway

The code does not:

1. Accept raw HTTP connections, parse `Host`/`:authority`, or handle SNI/ALPN.
2. Validate certificate SANs, chains, mTLS peer identity, revocation policies, or TLS ciphers.
3. Read `Forwarded` from a trusted edge or enforce authentication/authorization.
4. Pick healthy instances, rewrite paths, build upstream HTTP requests, or stream content.
5. Support HTTP/3 in Java 11's standard `HttpClient`; the example Java 11 API only configures `HTTP_1_1`/`HTTP_2`.
6. Implement caching, retries, per-hop timeouts, protocol bridging, or trailer conversion.

Rejecting all paths containing `%` in the code is an **intentional limitation of the demo**; a real gateway must handle standard URI encoding under a tested canonicalization policy. Checking raw path here **is not** a full security model.

### 16.3. Architectural test scenarios

| Public client hop | Gateway upstream hop | What to verify |
|---|---|---|
| H2 over TLS | H1 over cleartext | Is the cleartext security boundary acceptable? Is framing conversion correct? |
| H2 over TLS | H1 over TLS | Are upstream certificate/hostname verified properly? |
| H3 over QUIC | H2 over mTLS | Public UDP/QUIC, upstream trust, and HTTP conversion |
| H1 WebSocket Upgrade | H2 extended CONNECT | Does the gateway support both WebSocket mechanisms? |
| H2 gRPC stream | H2 gRPC backend | Are trailers and streaming timeouts preserved properly? |
| Browser HTTPS → edge | HTTP backend | Are Secure cookies, public scheme, Location, and HSTS correct? |

## 17. Practice exercises with solutions

### Exercise A — Does browser HTTPS prove upstream HTTPS?

Browser calls `https://api.example/orders`; the reverse proxy terminates TLS and forwards cleartext HTTP/1.1 to the backend.

**Solution:** No. Browser–proxy has TLS; proxy–backend **has no TLS** in the described architecture. Assess network boundaries and data protection on the downstream leg.

### Exercise B — Does passthrough route by path?

An L4 device only forwards TLS-encrypted bytes to the backend.

**Solution:** It cannot directly route by `/v1/orders` without decrypting HTTP. It can use transport data and available handshake metadata, yet the path is protected inside TLS.

### Exercise C — Are two TLS sessions one end-to-end channel?

~~~text
Client == TLS A ==> Edge == TLS B ==> Backend
~~~

**Solution:** These are **two independent TLS sessions**. The edge decrypts HTTP in the middle, even though both hops are encrypted in transit. Do not call this a direct client–backend TLS session.

### Exercise D — Client mTLS and backend identity

The client presents a certificate to the edge, and the edge uses the gateway's own mTLS toward the backend.

**Question:** Does the backend automatically see the original client's TLS certificate?

**Solution:** No, the backend sees the TLS peer of the **second hop**. Passing the original client's identity requires secure assertions/metadata per contract and trust boundary, never trusting client-crafted headers.

### Exercise E — SNI and Host

A TLS connection has SNI `api.example`, while an HTTP/2 request on that connection carries `:authority: other.example`.

**Solution:** Do not assume that authority is valid merely because TLS succeeded. The server must check permission to serve the origin, certificates, and routing/coalescing policy; `421` may apply if the request is misdirected.

### Exercise F — ALPN on two hops

Client ↔ edge negotiates `h2`; edge ↔ backend negotiates `http/1.1`.

**Solution:** Valid in a protocol-translating gateway architecture. Each hop has its own **connection and ALPN**; HTTP semantics must be preserved and framing translated accurately.

### Exercise G — Does HTTP/3 run over TCP?

Someone claims "HTTP/3 is HTTP/2 on a different TCP port."

**Solution:** False. HTTP/3 runs over **QUIC**, with integrated TLS 1.3; it is not HTTP/2 framing over TCP. Infrastructure must also support UDP/QUIC appropriately.

### Exercise H — Public H3 yet H1 backend

Client uses HTTP/3 to CDN; CDN uses HTTP/1.1 over TLS to origin.

**Solution:** Valid. The CDN extracts HTTP semantics and builds new H1 requests/responses; the origin need not support H3. Verify forwarding, framing, and TLS identity on the origin hop.

### Exercise I — Certificate mismatch at backend

Gateway connects to `https://orders.internal:8443` while the upstream certificate is valid only for `api.example`.

**Solution:** Never disable hostname verification. Fix the upstream identity used, the certificate SAN, or service identity/trust settings to authenticate the right peer.

### Exercise J — Backend HTTPS redirect loop

The browser already uses HTTPS, yet the backend behind TLS termination repeatedly returns `301` to the same HTTPS URL.

**Solution:** The backend may see the upstream HTTP hop and think the public request was HTTP. Check public base URL, trusted edge-generated forwarded scheme, and redirect rules between edge and backend.

### Exercise K — Fake X-Forwarded-Proto

A client sends `X-Forwarded-Proto: https` directly to the backend/gateway.

**Solution:** This is not proof of public TLS. Only trust values from authenticated proxies that previously stripped/normalized client-supplied data.

### Exercise L — Secure cookie on an HTTP backend

Edge receives HTTPS; backend over HTTP generates `Set-Cookie`.

**Question:** Can `Secure` be set for the browser cookie?

**Solution:** Yes, if the cookie is delivered to the browser over HTTPS and policy permits. The backend must know the accurate **public scheme**; an internal HTTP hop does not dictate dropping `Secure`.

### Exercise M — Does HSTS protect upstreams?

The response carries `Strict-Transport-Security: max-age=31536000`, yet the gateway calls the origin over HTTP.

**Solution:** HSTS affects user agents toward the public host per standard; it **does not enable TLS** for gateway ↔ origin. Configure upstream TLS separately.

### Exercise N — Chunked to H2

Gateway receives H1 chunked carrying `hello`, removes `Transfer-Encoding`, yet keeps bytes `5`, `0` inside H2 DATA frames.

**Solution:** Wrong. Must **dechunk** H1 and send real content in H2 frames. Chunk markers are not application content.

### Exercise O — Upstream Connection: close

H1 backend returns `Connection: close` while the client uses H2 to the gateway.

**Solution:** The gateway closes/stops reusing the **upstream H1 connection** per rules; that does not mean adding `Connection: close` or forcing the client's H2 connection closed.

### Exercise P — 502 due to upstream TLS

Gateway returns `502`; logs indicate backend certificate validation failure.

**Solution:** The failure is on the **gateway ↔ backend hop**, not proving public client ↔ gateway TLS is wrong. Inspect upstream SAN/CA/identity without disabling TLS verification.

### Exercise Q — Browser TLS error without status

The client does not trust the public edge certificate and receives no `4xx`/`5xx` status.

**Solution:** Expected: TLS handshake/validation failed **before any HTTP response**. HTTP status codes only exist once an HTTP message is sent.

### Exercise R — 504 after POST

Gateway timed out waiting on upstream and returned `504` after forwarding `POST /payments`.

**Solution:** Do not re-POST automatically. The backend may have committed; use idempotency keys/transaction lookup, retry budgets, and side-effect controls.

### Exercise S — gRPC through gateway returns HTTP 200

Gateway sees HTTP `200`, yet the gRPC client reports an error.

**Solution:** Inspect gRPC status/trailers, stream resets, proxy support, and timeouts; HTTP status alone does not convey the full RPC outcome.

### Exercise T — Buffered SSE

Backend emits an event every second; gateway delivers after 30 seconds despite an initial `200`.

**Solution:** Likely caused by response buffering/flush policy or timeouts; measure stream timing hop by hop and configure settings suitable for SSE, not just TLS or status checks.

### Exercise U — 0-RTT and payments

Client/gateway want to enable early data for `POST /payments` to cut latency.

**Solution:** Evaluate replay risk and avoid processing non-replay-safe operations under early-data policy. Use idempotency contracts, restrict early data, and understand `425 Too Early` where applicable.

### Exercise V — Per-user response caching

TLS edge serves `GET /account` with `Authorization`, yet a shared cache reuses one copy for all tokens.

**Solution:** Dangerous. TLS does not replace cache policy; enforce RFC 9111, verify principals, and use `Cache-Control: private`/`no-store` properly rather than mixing personal data.

### Exercise W — Does Alt-Svc guarantee H3?

An H2 response includes `Alt-Svc: h3=":443"; ma=86400`.

**Solution:** It does not guarantee clients always use H3. It only advertises alternative service availability per rules; client/network/policy/UDP availability may keep subsequent requests on H2.

### Exercise X — Proxy tunnel and TLS interception

Client uses `CONNECT api.example:443` through a corporate forward proxy.

**Solution:** With a standard tunnel, the proxy forwards TLS bytes and cannot read inner HTTP content. With authorized TLS inspection, the proxy terminates TLS and initiates another session; the trust boundary and privacy policy differ completely.

## 18. Design checklist and references

### 18.1. Design checklist

1. **Draw every hop:** client, CDN, edge, gateway, mesh, origin.
2. **Mark TLS boundaries:** passthrough, termination, re-encryption; which hops are cleartext?
3. **Identify peer identities:** public certificate/hostname, upstream server identity, mTLS client identity.
4. **Verify trust:** never disable certificate verification; never accept self-declared forwarded identities.
5. **Record HTTP version per hop:** ALPN, H1/H2/H3, QUIC/UDP, and protocol conversions.
6. **Check message framing:** Content-Length, Transfer-Encoding, trailers, and connection-specific fields.
7. **Design public scheme:** redirects, `Location`, `Set-Cookie`, HSTS, CORS, and canonical URLs.
8. **Protect credentials:** tokens/cookies/cert private keys must not leak to logs or unauthorized upstreams.
9. **Handle caching:** shared-cache restrictions, `Vary`, content negotiation, and validators.
10. **Support streaming:** buffering, idle timeouts, WebSocket/gRPC, and graceful draining.
11. **Control retries:** idempotency, deadlines, backoff, early-data/replay policies.
12. **Test per-hop failures:** certificate mismatches, upstream TLS handshakes, ALPN mismatches, 421/502/503/504, and timeouts.

### 18.2. When debugging, start from the failing hop rather than technology labels

~~~text
Public URL / resource identity
          ↓
Client transport + TLS handshake
          ↓
HTTP protocol A + request
          ↓
TLS termination / proxy policy
          ↓
Upstream transport + TLS handshake B
          ↓
HTTP protocol B + service processing
          ↓
Response framing + content + TLS return path
~~~

**Core takeaway:** Public HTTPS authenticates and protects **the connection up to the public TLS termination point**. Every connection behind it is **a separate hop with its own TLS config, HTTP version, authority, and trust boundary**. To ensure safe request–response flows, inspect each hop while preserving method, status, headers, body, cache, redirect, and streaming semantics across protocol conversions.

### 18.3. Normative sources and foundational reading

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP semantics, schemes, intermediaries, authentication, authority, statuses, message forwarding.
- [RFC 9110 — Section 3: Terminology and Core Concepts](https://www.rfc-editor.org/rfc/rfc9110.html#section-3): resource, representation, origin, intermediary, and connections.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): framing, chunked, persistent connections, Content-Length, and Transfer-Encoding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): pseudo-headers, ALPN, streams, origin validation, GOAWAY, and connection-specific field restrictions.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP over QUIC, field sections, streams, H3 mechanisms.
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000.html): QUIC connections, streams, transport, and connection management.
- [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001.html): how TLS 1.3 integrates into QUIC.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS handshake, session resumption, and early data.
- [RFC 7301 — TLS ALPN Extension](https://www.rfc-editor.org/rfc/rfc7301.html): application protocol negotiation.
- [RFC 6066 — TLS Extensions](https://www.rfc-editor.org/rfc/rfc6066.html): Server Name Indication (SNI).
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): describing proxy client/proto/host and forwarding chains.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797.html): user-agent HSTS policy.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): shared caches, Vary, Cache-Control, and validators.
- [RFC 7838 — HTTP Alternative Services](https://www.rfc-editor.org/rfc/rfc7838.html): Alt-Svc and advertising alternative services.
- [RFC 8441 — WebSocket over HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html) and [RFC 9220 — WebSocket over HTTP/3](https://www.rfc-editor.org/rfc/rfc9220.html): extended CONNECT.
- [RFC 8470 — Using Early Data in HTTP](https://www.rfc-editor.org/rfc/rfc8470.html): replay risk and `425 Too Early`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): protecting Bearer credentials across intermediaries.
