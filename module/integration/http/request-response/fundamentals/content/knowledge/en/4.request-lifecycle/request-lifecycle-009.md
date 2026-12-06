# Requests Passing Through Multiple Intermediaries and Per-Connection Boundaries

When an application calls `https://api.example.com/v1/orders`, we often say briefly that **the client sends a request to the server and receives a response**. Yet in real-world systems, a request can traverse a **forward proxy, CDN, WAF, load balancer, reverse proxy, and API gateway** before reaching the application. Each component can authenticate, inspect, cache, forward, generate an error, or terminate the request on the spot. In particular, **one business-layer HTTP request–response chain does not mean a single TCP or QUIC connection runs end-to-end from the client to the final application**.

This lesson belongs to the **Request Lifecycle** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. It focuses on how an HTTP request–response traverses multiple hops, the relationships among URLs, methods, status codes, headers, bodies, HTTP versions, and **connection boundaries**. From there, you will accurately distinguish caching, redirects, content negotiation, transport errors, and the origin of HTTP responses in multi-intermediary architectures.

After this lesson, you should be able to:

- Sketch a flow **client → proxy/CDN/WAF/gateway → origin**, distinguishing a **hop** from a **connection** and an **HTTP exchange**.
- Explain cases where **HTTPS/TLS terminates at the edge**, when upstream is re-encrypted, and why client–edge TLS does not prove end-to-end TLS to the application.
- Distinguish **end-to-end fields** from **hop-by-hop fields**, handling `Connection`, `Host`, `:authority`, `Via`, and forwarded headers.
- Identify **forward proxies, CONNECT tunnels, reverse proxies, load balancers, API gateways**, cache hits, and redirects.
- Explain HTTP/3 on client–edge alongside HTTP/2 or HTTP/1.1 on edge–origin; framing and pooling can differ at each hop.
- Diagnose the source of `407`, `421`, `502`, `503`, `504`, and errors that **never produced an HTTP status**.
- Use logs, request IDs, distributed tracing, and `curl` to identify which hop stopped a request before deciding to retry.

## 1. The same URL can pass through multiple hops

Suppose an application calls:

```text
GET https://api.example.com/v1/catalog?lang=vi
Accept: application/json
```

A common architecture may include:

```mermaid
flowchart LR
    C["Client / browser"] -->|"Hop A: HTTPS, h3/QUIC"| E["CDN + WAF / edge"]
    E -->|"Hop B: HTTPS, h2/TCP"| G["API gateway / load balancer"]
    G -->|"Hop C: HTTP/1.1 or h2"| S["Application server"]
    S --> DB[("Database")]
    E -. "Cache hit: response at edge" .-> C
```

In the diagram:

1. **Client–edge** is one connection/transport channel with TLS and an HTTP version chosen for that hop.
2. **Edge–gateway** can be a **different connection**, with its own IP, TCP/QUIC, TLS session, and HTTP version.
3. **Gateway–application** uses yet another connection, possibly even without TLS if internal policy permits and the environment is appropriately protected.
4. **Database queries** are not mandatory HTTP hops; they are backend work performed by the handler/service.
5. On a **CDN cache hit**, the edge can return a response **without issuing a new request to the gateway/app**.
6. If the WAF or gateway rejects the request, the HTTP status the client receives is produced by an **intermediary**, not the controller.

**Hop** in this lesson refers to a communication segment between two adjacent components. A hop may have a **long-lived connection reused across many requests**, or multiple connections from a pool. One client-side HTTP exchange can trigger different exchanges at upstream hops; the ratio is not necessarily 1:1 due to caching, retries, internal redirects, request collapsing, and fan-out.

### 1.1. Four concepts to keep separate

| Concept | Meaning | Example |
| --- | --- | --- |
| **Logical origin** | The scheme–host–port tuple identifying the URL's HTTP target. | `https://api.example.com:443` |
| **HTTP hop** | Communication leg between consecutive components in the chain. | Client → edge |
| **Transport connection** | TCP or QUIC connection between transport endpoints. | TCP/TLS from gateway to app |
| **HTTP exchange** | One request and response bound to HTTP semantics at a processing point. | `GET /v1/catalog`, response `200` |

Path `/v1/catalog` and query `lang=vi` do not alter the origin. Conversely, changing scheme, hostname, or port can change the origin and connection selection conditions. **The destination IP on the wire may be a proxy or CDN edge IP**, not necessarily the application server's IP.

**Addresses `203.0.113.10`, `203.0.113.20`, and `198.51.100.10` in the examples below belong to documentation IP ranges, not real systems.**

### 1.2. Never assume “every request reaches the app”

When a client sees `HTTP 200`, it could be:

- The CDN returned a cached representation without the backend receiving a request this time.
- The API gateway handled a local endpoint such as a health check.
- The reverse proxy served a static file and never entered the app.
- The application handler actually processed and built the response.

When a client sees `403`, `429`, or `503`, the response can likewise come from a **WAF, rate limiter, or load balancer** in front of the app. Therefore, to find the cause, ask **which hop actually received the request and which hop generated the response**.

## 2. What types of HTTP intermediaries exist?

The components below often appear together, yet their names should not be used interchangeably.

| Component | Defining characteristic | Can read/modify HTTP messages? | Can return responses directly? |
| --- | --- | --- | --- |
| **Forward proxy** | Explicitly configured by client as an intermediary to reach the Internet. | Yes for plain HTTP at proxy; HTTPS via CONNECT tunnel normally hides TLS content unless TLS interception is used. | Yes, e.g., proxy auth or policy. |
| **Reverse proxy** | Stands in front of one or more origins; clients usually treat it as the service endpoint. | Yes when terminating HTTP/TLS at the hop. | Yes, e.g., cache, redirects, gateway errors. |
| **CDN edge** | Distributes content near users, optimizing caching/routing. | Often at the HTTP layer when configured as the edge HTTPS endpoint. | Yes, especially cache hits/errors. |
| **WAF** | Inspects traffic against security rules. | Yes when acting as an edge HTTP request-processing component. | Yes, typically returning block/challenge responses per policy. |
| **Layer-4 load balancer** | Forwards by IP/port and transport; may be a TCP/UDP proxy or packet forwarder. | Does not necessarily inspect HTTP headers/bodies. | More likely to generate transport errors/signals than HTTP responses. |
| **Layer-7 load balancer / API gateway** | Routes by host/path/method, auth, quotas, rewrites, upstream pools. | Yes. | Yes. |
| **Service mesh sidecar / ingress** | Adds routing, mTLS, retries/telemetry between services. | Can process HTTP if set up at L7, or transport at L4. | Yes, depending on proxy/mesh. |
| **Origin application server** | Handler/controller and business service. | Yes. | Yes. |

**Layer 4 vs Layer 7:** an L4 packet forwarder cannot modify `Host` or cache HTTP responses on its own. However, an L4 **TCP proxy** can still create separate connection boundaries (client–LB and LB–server), even without parsing HTTP. Thus **“load balancer” alone is not enough to conclude TLS termination or an end-to-end connection**; you need to know the exact mode.

### 2.1. Forward proxy: an agent chosen by the client

A client in a corporate network may configure a forward proxy:

```text
Client  ── TCP to proxy.internal:3128 ──> Forward proxy ──> Internet / origin
```

For **HTTP (no TLS)** through an HTTP/1.1 proxy, the request-target may use **absolute-form**:

```http
GET http://example.com/products?limit=5 HTTP/1.1
Host: example.com
Accept: application/json

```

The proxy uses the URL and policy to pick the origin and forward the request. This differs from requests directly to an origin, which typically use **origin-form** such as `GET /products?limit=5 HTTP/1.1`. Clients cannot assume the request-line has the exact same format in both cases.

The proxy may require **proxy authentication** and return `407 Proxy Authentication Required` with `Proxy-Authenticate`. This **differs from** `401 Unauthorized` and `WWW-Authenticate`, which semantically apply to HTTP resource authentication.

### 2.2. Reverse proxy: an agent on the server side

With a reverse proxy, the client normally does not configure “use a proxy”; it calls the service URL as usual:

```text
Client → https://api.example.com → Reverse proxy → app-node-2:8080
```

The proxy can route requests by `Host`/`:authority`, path, API version, cookies, or upstream health. The app server sees the request forwarded by the proxy, not necessarily a TCP peer matching the real client IP.

Actions a reverse proxy may perform include:

- **TLS termination** and optionally opening new TLS connections to upstream.
- **Load balancing** and connection pooling to app instances.
- **Path rewriting** (e.g., stripping an `/api` prefix) when configured.
- **Caching**, response compression, and cache revalidation.
- **Rate limiting**, authentication, or WAF policies.
- **Timeouts/retries** on upstream hops under safe conditions.
- **Response rewriting**, adding headers such as caching, security, or correlation metadata.

When a proxy rewrites paths or headers, the request seen by the controller **may differ from the bytes the client created**, though HTTP intent should still be preserved per the service contract.

### 2.3. A CONNECT tunnel is not an HTTP-decrypting reverse proxy

For HTTPS through an HTTP/1.1 forward proxy, the client typically sends:

```http
CONNECT api.example.com:443 HTTP/1.1
Host: api.example.com:443

```

When the proxy allows and completes the tunnel, it returns a **2xx response to CONNECT** (usually `200 Connection Established`), then relays bytes bidirectionally. The **TLS handshake with the HTTPS origin** takes place through the tunnel. In a pure tunnel model, the proxy cannot see the TLS-encrypted HTTP content inside (though network/CONNECT metadata remains visible).

```mermaid
sequenceDiagram
    participant C as HTTPS client
    participant P as Forward proxy
    participant O as HTTPS origin
    C->>P: CONNECT api.example.com:443
    P->>O: Establish connection to origin
    P-->>C: 200 Connection Established
    Note over C,O: Byte channel through tunnel
    C->>O: TLS handshake through tunnel
    O-->>C: TLS handshake, certificate
    C->>O: HTTP request inside TLS
    O-->>C: HTTP response inside TLS
```

**`200` for CONNECT only indicates the tunnel was established under proxy mechanics**, not `200 OK` for `GET /v1/orders` inside HTTPS. If an organization uses a **TLS inspection / interception proxy**, the appliance terminates client TLS and initiates a separate upstream TLS session; in that case it is no longer a pure pass-through TLS tunnel, and managed trust/certificate policies apply.

With HTTP/2 and newer proxy mechanisms, CONNECT has different protocol representations and multiplexing; do not treat the text status-line above as “raw bytes” for HTTP/2/3.

## 3. Each hop has its own connection, TLS, and HTTP version

An **application-layer L7 reverse proxy** normally receives an HTTP exchange on a **downstream connection**, then creates a corresponding exchange on its **upstream connection**. These two connections have independent lifecycles and do not have to share transport or HTTP version.

Example:

| Attribute | Hop A: Client → CDN edge | Hop B: CDN → Gateway | Hop C: Gateway → App |
| --- | --- | --- | --- |
| Transport | **QUIC/UDP:443** | **TCP:443** | **TCP:8080** |
| HTTP version | **HTTP/3** (`h3`) | **HTTP/2** (`h2`) | **HTTP/1.1** |
| TLS | TLS 1.3 integrated into QUIC | TLS over TCP | No TLS in this internal example |
| Target endpoint | CDN edge IP | Gateway upstream IP | App instance IP |
| Message framing | HEADERS/DATA on QUIC stream | HTTP/2 frames over TCP | HTTP/1.1 request-line/headers/body |
| Reuse | Client-side QUIC connection/streams | CDN h2 pool | Gateway HTTP/1.1 pool |
| Who holds connection? | Client and CDN | CDN and gateway | Gateway and app |

**All three hops can serve the same logical HTTPS URL**, yet **there is no single TCP connection from client to app** in that setup. Here, the client does not even use TCP on the first hop. HTTP/3 over QUIC **cannot be transformed raw frame-for-frame into HTTP/2 over TCP**: the proxy must understand the HTTP messages and re-encode them into the next hop's framing.

The diagram below distinguishes the **logical HTTP exchange** from **transport connections**:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN edge
    participant G as API gateway
    participant A as App server
    Note over C,E: Connection A: QUIC/UDP + TLS 1.3, ALPN h3
    Note over E,G: Connection B: TCP/TLS, ALPN h2
    Note over G,A: Connection C: HTTP/1.1 over TCP
    C->>E: h3 HEADERS + DATA (GET /v1/catalog)
    E->>G: h2 HEADERS + DATA (upstream request)
    G->>A: HTTP/1.1 GET + headers
    A-->>G: HTTP/1.1 200 + JSON
    G-->>E: h2 :status 200 + DATA
    E-->>C: h3 :status 200 + DATA
    Note over C,A: Each hop defines its own response boundary
```

**Note:** A true **L4 packet forwarder** might not terminate HTTP or TCP; do not apply the L7 diagram above to every network device. To identify boundaries, check whether the mode is packet forwarding, TCP proxy, TLS passthrough, TLS termination, or HTTP reverse proxy.

### 3.1. TLS termination and TLS re-encryption

When a client sends `https://api.example.com` to a CDN:

1. **Client–edge:** the client establishes TLS with the edge and validates an accepted certificate for hostname `api.example.com`.
2. **Edge reads HTTP:** as the TLS endpoint, the edge can decrypt and enforce L7 policies like caching, WAF, and routing.
3. **Edge–gateway:** can use a **new** TLS connection with its own upstream identity, SNI, ALPN, and trust policy.
4. **Gateway–app:** may be plaintext HTTP inside an appropriately governed network, or use its own TLS/mTLS.

Therefore:

- **TLS between client and edge does not mean end-to-end TLS to the app**. It is hop-by-hop security unless the application protocol adds end-to-end content encryption.
- **“Re-encryption” does not mean the same TLS session continues**. The edge decrypts permitted messages, then sends them over a fresh upstream TLS session.
- The `api.example.com` certificate verified by the browser **differs** from the TLS identity of `gateway.internal` or `app.internal` when upstream uses different names and trust profiles.
- **mTLS** can be applied separately on edge–gateway/gateway–app; the app must not treat a client-supplied header as proof of mTLS.

A **TLS passthrough** intermediary forwards TLS traffic without seeing HTTP content, whereas a TLS-terminating reverse proxy can read and generate HTTP responses. These two modes strongly impact WAF, caching, tracing, and policies.

### 3.2. SNI, Host/:authority, and IP address are not the same thing

For URL `https://api.example.com/v1/catalog`:

| Field | Example | Where is it used? |
| --- | --- | --- |
| **DNS lookup / target IP** | `203.0.113.10` | Selects the network endpoint for the connection. |
| **TLS SNI** | `api.example.com` | TLS endpoint picks matching certificate/config (when sent). |
| **HTTP/1.1 `Host`** | `Host: api.example.com` | Selects HTTP authority/virtual host on an HTTP/1.1 hop. |
| **HTTP/2/3 `:authority`** | `:authority: api.example.com` | Represents authority in request pseudo-headers. |
| **Request path** | `/v1/catalog` | Application router or reverse proxy selects endpoint. |

One IP can serve multiple origins. A proxy can connect upstream via an IP/private hostname while still forwarding the right HTTP authority so the app routes cleanly; how this works **depends on config and contract**.

**TLS hostname verification must not be replaced by “DNS pointed to the right IP”.** SNI helps pick a certificate, while the client verifies identity against the HTTPS origin/connection target defined in TLS policy. If a proxy rewrites `Host`/`:authority` or picks the wrong target origin, the server may route to the wrong tenant, return `404`, `421 Misdirected Request`, or fail.

### 3.3. One hop finishing a response does not mean all hops close connections

Suppose the edge finishes returning a `200` response on an HTTP/3 stream. The client–edge QUIC connection can remain open for later requests. Simultaneously:

- The edge–gateway TCP/TLS connection can stay open in the upstream pool.
- The gateway–app HTTP/1.1 connection can be reused if the full response was read and policy permits.
- The gateway may close an upstream connection due to idle timeout while the client–edge QUIC connection remains alive.
- An upstream may return `Connection: close`, making the gateway close **that hop**, without forcing client–edge to close.

Each hop has its own **pool, max connection age, idle timeout, flow control, keep-alive, and errors**. Seeing a final HTTP status on the client does not tell you whether upstream sockets closed or were reused.

### 3.4. Connection reuse and multiplexing are not preserved across hops

One HTTP/3 connection from client to edge can carry **multiple concurrent QUIC streams**. The edge can consolidate or fan them out into:

- Several HTTP/2 streams on one upstream TCP connection.
- Multiple HTTP/1.1 connections each serving one request.
- Zero upstream requests, if the edge returns a cache hit or block.

Thus **three requests on one HTTP/3 connection do not equal three requests on one HTTP/1.1 socket** at the backend. When measuring connection counts/active streams or debugging pool exhaustion, measure **per hop**.

## 4. End-to-end semantics and hop-by-hop metadata

An HTTP intermediary's job is to preserve essential message semantics while handling fields/properties that apply only to the **current connection**. This distinction becomes vital when a request crosses multiple HTTP versions.

### 4.1. What does end-to-end mean?

Information such as `:method`/method, request target, response status, `Content-Type`, `Accept`, `ETag`, `Cache-Control`, and body semantics normally must be preserved/interpreted across HTTP hops, **unless a proxy is authorized to alter them by contract or policy**.

However, **end-to-end does not mean all header bytes and framing stay immutable**:

- An HTTP/1.1 → HTTP/2 proxy must convert **request-line/`Host`** into pseudo-headers and binary frames.
- A proxy may apply content coding, caching, header policies, or rewrites per configuration, updating related metadata accordingly.
- Response status and body can be **newly generated** by a proxy due to a cache hit, redirect, auth, or upstream error.
- Fields like `Via` are added by intermediaries to reflect forwarding.

Distinguish **the HTTP semantics of the exchange** from **the byte/frame representation on each connection**.

### 4.2. Hop-by-hop fields in HTTP/1.1

An HTTP/1.1 message might contain:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.com
Accept: application/json
Connection: keep-alive, X-Hop-Token
X-Hop-Token: internal-value
```

In HTTP/1.1, `Connection` is a **connection-specific** field that can **list names of fields designated to apply only to the current connection**. When forwarding, an intermediary must process `Connection` and **strip those named fields** along with related connection-specific fields per protocol rules, rather than forwarding them verbatim to the next hop. `X-Hop-Token` in the example merely illustrates a client-set field; **never use it as trusted security info**.

Common names carrying hop-local semantics or restrictions:

| Field | Meaning / point to remember |
| --- | --- |
| `Connection` | HTTP/1.1 connection control listing connection options; never forward verbatim to HTTP/2/3. |
| `Keep-Alive` | Implementation/HTTP/1.1 persistence hint; never confuse with TCP keepalive. |
| `Proxy-Connection` | Non-standard field seen in some legacy proxies; do not rely on it as a contract. |
| `Transfer-Encoding` | HTTP/1.1 transfer framing; intermediaries may decode/re-frame and must not forward raw chunk delimiters into HTTP/2/3. |
| `Upgrade` | Part of specific HTTP/1.1 protocol upgrade mechanisms; does not switch to ALPN h2/h3 on an existing connection. |
| `TE` | Declares transfer codings/trailers per rules; has a narrow exception `TE: trailers` in HTTP/2. |

**HTTP/2 and HTTP/3 forbid forwarding `Connection` and many HTTP/1.1 connection-specific fields verbatim.** They use their own binary framing and stream termination. Intermediaries must enforce translation rules and prevent malformed fields from creating parsing discrepancies across hops.

### 4.3. Why not forward `Transfer-Encoding: chunked` verbatim to HTTP/2?

An HTTP/1.1 server might stream a chunked response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: chunked

5
hello
0

```

When an L7 proxy translates the message to HTTP/2:

1. It **parses** the HTTP/1.1 chunked framing per protocol rules.
2. It places **content bytes** into **HTTP/2 DATA frames**; it may emit HEADERS and trailing HEADERS if applicable.
3. It ends the stream with `END_STREAM` when complete.
4. It **never sends raw chunk size lines** such as `5` and `0` as application content, and never keeps `Transfer-Encoding: chunked` as an HTTP/2 header.

Likewise, translating from HTTP/2/3 back to HTTP/1.1 requires the proxy to pick valid HTTP/1.1 framing (valid `Content-Length`, chunked, or another compliant option), rather than arbitrarily stringifying binary frames.

### 4.4. `Content-Length` and cross-hop consistency

`Content-Length`, when validly used, counts exchanged **content bytes**, not TCP packet sizes, not TLS overhead, and not Unicode character counts.

Intermediaries may compress/decompress, buffer/stream, or change framing. Whenever body bytes are transformed, `Content-Length` must **be removed or updated accurately** for the transformed representation; never keep a stale length. In HTTP/2/3, even though stream end marks completion, any `Content-Length` present must still match the actual content.

Disagreements between client and proxy over `Content-Length`/`Transfer-Encoding` pose a major risk of desynchronization or HTTP request smuggling. Never try to “be lenient on malformed messages”; proxies and servers require strict parsers, input limits, and consistent message boundaries.

## 5. Real client info and URL when behind a proxy

An application server behind a reverse proxy usually sees the **socket peer as the proxy**, not the end user's IP address. It may also see an internal HTTP scheme even though the client initially used HTTPS to the edge. To convey the original context, proxies can use forwarded headers — but **this is data requiring trust-source controls**, not automatic security proof.

### 5.1. `Forwarded` and the `X-Forwarded-*` family

An HTTP request from edge to app might include:

```http
GET /v1/orders HTTP/1.1
Host: api.example.com
Forwarded: for=198.51.100.10;proto=https;host=api.example.com
X-Forwarded-For: 198.51.100.10, 203.0.113.20
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Request-ID: req-7a1

```

These values are **illustrative only**, not a live trace. Understand each field:

| Field | Common intent | What must be verified |
| --- | --- | --- |
| `Forwarded` | Standardized field describing `for`, `by`, `host`, `proto` across proxy hops. | Trusted proxy chain, syntax, and field limits. |
| `X-Forwarded-For` | List of addresses at preceding hops; proxies may append addresses. | Trusted hop position, how proxies append/overwrite, spoofing. |
| `X-Forwarded-Proto` | Scheme used by client at the first trusted hop. | Trust only when controlled by trusted proxies. |
| `X-Forwarded-Host` | Host/authority before a proxy rewrite. | Host validation to prevent poisoning or bad redirects. |
| `X-Real-IP` | Non-standard field often carrying one client address. | Reverse proxy policy and trust source. |
| `X-Request-ID` | Correlation ID for tracing logs across hops. | Format, length, uniqueness, whether client can spoof it. |

**There is no rule that “the first item in X-Forwarded-For is always the real client IP” across all architectures.** A malicious client can send a fake `X-Forwarded-For` header before reaching the proxy. If the edge merely appends and the backend blindly trusts the first entry, attackers can spoof IPs to bypass rate limits or corrupt audit trails.

Safe configuration requires defining:

1. **Which proxies are trusted** (by IP/range, network identity, or equivalent trust mechanism).
2. **The first proxy at the trust boundary** strips or overwrites untrusted client-supplied forwarded headers, or normalizes them per policy.
3. Subsequent proxies append info using **consistent conventions** preserving hop-chain integrity.
4. The backend picks client IP/scheme/host **according to configured trusted proxy hops**, not merely because a header exists.
5. Size/format limits to prevent header bloat and injection.

### 5.2. Why do applications generate wrong redirects behind a proxy?

Suppose a browser requests:

```text
https://shop.example.com/login
```

The edge terminates TLS, then forwards internally:

```text
Edge → http://app.internal:8080/login
```

If the app's framework inspects the **internal socket scheme `http`** to build an absolute redirect, it may emit:

```http
HTTP/1.1 302 Found
Location: http://shop.example.com/login
```

This can be an unintended redirect because the client originally used HTTPS. One solution is configuring the framework to recognize the **trusted forwarded scheme/host** from the reverse proxy and generate URLs using the validated public origin. **Never fix this by blindly trusting every client-sent `X-Forwarded-Proto` or `X-Forwarded-Host`.**

Related bugs in the same family include:

- Cookies missing the `Secure` attribute because the app mistakenly thinks the request is HTTP.
- Redirects pointing to an internal hostname like `app.internal` due to picking the wrong authority.
- Generated links/hypermedia using port 8080 instead of public port 443.
- Wrong client IP identified during rate limiting, auditing, or fraud detection.
- Tenant isolation relying on an unvalidated host string, risking cross-tenant data access.

### 5.3. `Host` and `:authority` must be handled strictly

HTTP/1.1 uses `Host`; HTTP/2 and HTTP/3 use `:authority` and pseudo-headers for the request target. When a gateway translates protocols, it must preserve the true target semantics and avoid blindly forwarding conflicting fields.

A host-based multi-tenant app needs:

- An allowlist of served hosts/origins or equivalent authority-validation policy.
- Tenant isolation based on **authenticated identity and business bindings**, not solely a self-declared host string.
- Clear separation of TLS SNI, HTTP authority, upstream Host rewrites, and internal server names.
- Consistent path/URL normalization between edge and app.

If a server receives a request for an authority incompatible with the connection it accepted, `421 Misdirected Request` may apply. This status **is not** proof of broken TCP/TLS; it can stem from routing, connection coalescing, or authority issues.

### 5.4. `Via` and intermediary traces

HTTP proxies may use `Via` to record forwarding protocols/paths, e.g., illustrative format:

```http
Via: 1.1 edge.example.net, 2 gateway.example.net
```

`Via` helps inspect hops and avoid forwarding loops, yet **it is not unforgeable security proof** and may be hidden/filtered by security policy. Some systems also add `Server-Timing`, `X-Request-ID`, or custom metadata; never rely on an unauthenticated header as the sole basis for access-control decisions.

**Not every proxy visible in network tooling must expose its full internal identity in responses.** Observing the path should combine access logs, traces, and configs at hops you are authorized to inspect.

## 6. Caching and redirects can shorten or lengthen the journey

With multiple intermediaries, one HTTP call from a client does not necessarily mean one call to the origin. Caching and redirects alter **hop counts**, **exchange counts**, and **which component actually generates the response**.

### 6.1. Cache hit at CDN: a response with no origin request

Suppose a client calls:

```http
GET /v1/catalog?lang=vi HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Encoding: gzip
```

The edge holds a fresh cached representation permitted to be served. Then:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN edge cache
    participant O as Origin
    C->>E: GET /v1/catalog?lang=vi
    E->>E: Lookup cache key / freshness / Vary
    E-->>C: 200 OK + cached JSON
    Note over E,O: No new origin request on this cache hit
```

Criteria affecting the cache key and eligibility include:

- URL (scheme/authority/path/query per cache policy).
- Request method; GET/HEAD are the common cases with caching semantics.
- Response `Cache-Control`, freshness, authorization-related rules, and cache implementation.
- `Vary` to separate representations by headers like `Accept-Encoding`, `Accept-Language`.
- Cookies, authentication, and CDN policies for personalized content.
- `ETag` and `Last-Modified` when revalidation is needed.

**Never cache responses containing personal data just because you saw `200 OK`.** `Cache-Control: private` restricts shared caching; `no-store` forbids storage per HTTP semantics; responses with authorization or related fields have strict rules. Cache policies must be verified against standards and the API's security contract.

### 6.2. Revalidation: the edge can call the origin itself

When a cached representation is stale yet retains a validator, the edge can send a conditional request upstream:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN cache
    participant O as Origin
    C->>E: GET /v1/catalog
    E->>E: Cache stale, has ETag "v7"
    E->>O: GET /v1/catalog + If-None-Match: "v7"
    O-->>E: 304 Not Modified + metadata
    E->>E: Update metadata, use cached representation
    E-->>C: 200 OK + representation from cache
```

In this example, **the origin returned `304` to the CDN**, while **the client can receive `200` with the representation** from cache. Hence the client's status **need not match the upstream hop's status**. In another scenario, the client directly sends a conditional request and receives `304` per applicable semantics.

Caching/diagnostic headers:

| Header | How to read it? |
| --- | --- |
| `Cache-Control` | Policy for freshness, storage, revalidation, and cache scope. |
| `ETag` | Validator to check whether the representation changed. |
| `Last-Modified` | Modification-time validator where applicable. |
| `Vary` | Request headers affecting selection of a cached representation. |
| `Age` | Estimated age of the response in cache per HTTP rules; not backend processing time. |
| `Cache-Status` | When implemented by proxy/cache, provides hit/miss/forwarding metadata; syntax/values depend on cache components. |
| `Via` | HTTP proxy forwarding trail, not a cache-hit indicator by itself. |

Do not treat `X-Cache: HIT` or vendor-specific headers as universal mandatory standards; interpret them using system-specific documentation.

### 6.3. Redirect to another URL is not internal routing

An edge may return:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://www.example.com/v1/catalog
Content-Length: 0
```

The client decides whether to follow the redirect and send a **new** request to the URL in `Location`. If the origin changes from `api.example.com` to `www.example.com`, it may need to open a new connection and validate the new hostname. Even if the CDN serves both hostnames on the same IP, **do not assume connection reuse or coalescing is always valid**.

**Internal rewrite/route:** the proxy modifies the upstream route or path before forwarding **within the same processing chain**; the client does not receive a redirect status just because the proxy picked another app.

**HTTP redirect:** the client **receives `3xx + Location`** and may start a new exchange. Rules for keeping/converting the method depend on the status:

- `307`/`308` preserve method/body per redirect semantics.
- `303` typically causes the client to use GET in the corresponding case.
- `301`/`302` have a history of converting POST to GET in some clients; do not treat all redirects as identical.

When redirecting to a different origin, never blindly forward `Authorization`/Cookies or sensitive data to the new target.

### 6.4. Content negotiation can occur at the edge or origin

The client sends `Accept: application/json` and `Accept-Encoding: gzip, br`. Either the proxy or origin can select a matching representation/coding. If the edge compresses the response on the origin's behalf, it must update `Content-Encoding`, byte length/framing, cache variants, and related metadata. HTTP/2/HTTP/3 **HPACK/QPACK header compression** is different from content codings like gzip/br.

If the origin returns `406 Not Acceptable` because no representation satisfies `Accept`, that is an **HTTP response**, not proof of a broken network path. Likewise, `415 Unsupported Media Type` concerns unsupported request content; a proxy may inspect and reject early if policy demands.

## 7. Request and response bodies crossing boundaries

An L7 intermediary can inspect a request **as soon as headers arrive**, decide whether to forward, and then handle the body using one of two models:

- **Buffering:** the proxy reads part or all of the body before forwarding; helps enforce size/policy checks and shield upstream, at the cost of memory/disk and latency.
- **Streaming:** the proxy forwards data as it arrives; reduces latency and memory for large payloads, while requiring backpressure, mid-stream cancellation, and upstream error handling.

The two models are not mutually exclusive: a proxy might buffer up to a limit and then stream, or buffer requests while streaming responses.

### 7.1. Bodies do not preserve packet/chunk boundaries across hops

Suppose a client uploads JSON over HTTP/3:

```text
Client → Edge:
  QUIC stream #8: HEADERS, DATA, DATA, FIN

Edge → Gateway:
  HTTP/2 stream #13: HEADERS, DATA, END_STREAM

Gateway → App:
  HTTP/1.1 POST /v1/orders + Content-Length: N + N body bytes
```

The request keeps its method/path/content semantics, yet **`DATA` frames, stream IDs, QUIC packet numbers, TCP segments, and chunk boundaries are not preserved**. Proxies can re-split payloads in transit; the app must never assume “one read = one client message/chunk”.

On an HTTP/1.1 hop, `Transfer-Encoding: chunked` delimits a body of unknown length; on HTTP/2/3, framing is defined by frames and stream termination. If a proxy decompresses or transforms content for an authorized feature, it must update `Content-Encoding` and `Content-Length`/stream termination accordingly.

### 7.2. Backpressure can propagate backward across hops

Suppose an app writes an upload to a slow disk:

1. The app reads the request body slowly.
2. Gateway–app flow control/socket buffering slows down the gateway pushing data.
3. The gateway slows reading from the edge; the edge may fill buffers or throttle reading from the client.
4. Eventually the client stalls while uploading even though the client–edge network has zero packet loss.

```mermaid
flowchart LR
    C["Client upload"] -->|"fast send"| E["Edge proxy"]
    E -->|"backpressure"| G["Gateway"]
    G -->|"app reads slowly"| A["Application"]
    A --> D[("Disk / database")]
    A -. "resource pressure" .-> G
    G -. "slow down / buffer" .-> E
    E -. "throttle sending" .-> C
```

That is why investigating an **upload timeout** requires inspecting downstream read speed, buffer sizes, flow control, disk/DB, and proxy configs — you cannot blame everything on the first TCP connection.

### 7.3. A response can be truncated after the client already saw the status

Example:

```text
App → Gateway: 200 OK, Content-Length: 100000, sent 40000 bytes
App → Gateway: upstream connection reset
Gateway → Edge: already forwarded 200 headers + 40000 bytes
Edge → Client: received 200, yet body has only 40000/100000 bytes
```

Once the gateway has forwarded **final response headers** to the client/edge, it **cannot always validly change the status to `502`**. It may have to close/reset the downstream stream. Therefore:

- **`200 OK` does not prove the full body was received.**
- The actual error may be a **truncated response** or stream reset, rather than a new HTTP status.
- The client must read until the proper end marker (`Content-Length`, chunked termination, `END_STREAM`, QUIC FIN) and verify length if declared.
- Diagnosis requires knowing which hop sent/received how many bytes and where the upstream reset happened.

For streaming responses like SSE, staying open long-term without finishing is normal; distinguish **intentionally open streams** from **truncated finite downloads**.

### 7.4. `Expect: 100-continue` across intermediaries

An HTTP/1.1 client uploading a large body can send `Expect: 100-continue` and wait for `100 Continue` before sending the body. A proxy/gateway may also participate in handling 1xx states depending on its role and rules:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy / gateway
    participant O as Origin
    C->>P: POST headers + Expect: 100-continue
    P->>O: Forward headers if policy allows
    O-->>P: 100 Continue (possibly)
    P-->>C: 100 Continue per appropriate handling
    C->>P: Request body
    P->>O: Forward body
    O-->>P: 201 Created (final response)
    P-->>C: 201 Created
```

This is **one illustrative branch**; not every proxy forwards `100` verbatim or waits for the origin before replying `100`. A component may reject early with `401`/`413` or another final response. **`100` is not a business outcome**; the client still needs the final response.

### 7.5. Trailers, informational responses, and stream completion

HTTP/1.1 chunked can carry trailer fields after the final chunk; HTTP/2/3 uses trailing HEADERS on the stream where applicable. Intermediaries may not support all trailers or may strip fields by policy; **do not design a critical workflow around trailers unless every proxy in the chain supports them**.

`103 Early Hints` can arrive before the final response, e.g., when edge or origin tells the client to preload related resources. Receiving `103` **does not finish the HTTP exchange**. Similarly, `100` is not a final response.

## 8. Which hop failed: distinguishing HTTP statuses from connection errors

A multi-intermediary chain introduces many failure points. Always ask: **did the failure occur before an HTTP response existed, or did an intermediary generate a final response?**

| Client observation | Layer/hop to investigate | What not to jump to concluding |
| --- | --- | --- |
| DNS cannot find `api.example.com` | Resolver, DNS cache, endpoint selection | Origin returned `404` |
| TLS handshake/certificate error with edge | Client–edge TLS/hostname/trust | App controller ran |
| QUIC times out while HTTP/2 fallback works | Client–edge UDP/QUIC, firewall, network policy | Entire API is down |
| `407 Proxy Authentication Required` | Forward proxy and proxy credentials | Origin requires `401` |
| `400 Bad Request` on invalid headers | Edge/gateway/app parser | Business service processed it |
| `413 Content Too Large` | Request size limit at edge/proxy/app | App received the full body |
| `421 Misdirected Request` | Authority/routing/coalescing on connection | URL is always 404 |
| `429 Too Many Requests` | Rate limit at CDN/gateway/app | Every request should retry immediately |
| `502 Bad Gateway` | Proxy/gateway error or invalid upstream response | App itself returned `502` |
| `503 Service Unavailable` | Edge/gateway/origin overload, maintenance, no healthy backends | Definitely caused by controller code |
| `504 Gateway Timeout` | A gateway timed out waiting on upstream | Client timeout without an HTTP response is also a 504 |
| `200` followed by stream reset/missing body | Upstream/downstream body transmission or framing | File/response is complete |
| `304 Not Modified` | Cache validation | HTTP transport failed |

**`502`, `503`, and `504` carry different semantics:**

- **`502 Bad Gateway`:** the gateway/proxy received an invalid response or encountered a gateway error toward upstream per HTTP semantics.
- **`503 Service Unavailable`:** the service is temporarily unable to handle the request (overload/maintenance or equivalent); a proxy layer can generate it when no healthy upstream exists.
- **`504 Gateway Timeout`:** the gateway/proxy did not receive a timely response from upstream when needed.

Implementations map upstream errors differently; an upstream TCP reset may become `502` if the proxy has not sent headers yet, or a **downstream reset** if headers were already forwarded. **The status at the client does not prove the origin returned the exact same status.**

### 8.1. A timeout can happen at multiple places

```text
Client timeout:            10 seconds
Edge → Gateway timeout:     8 seconds
Gateway → App timeout:      5 seconds
App → DB timeout:           3 seconds
```

Numbers are illustrative. When app–DB times out, the app may return an HTTP error or abort; the gateway may time out before or after the app; the edge may return `502`/`504`/`503` per config; and the client may give up **before receiving any response**.

Never assume every timeout is HTTP `504`. If a client-side deadline expires before a response arrives, **there is no server-generated HTTP status to read**. Only when a proxy actively generates `504` is it a valid HTTP response status.

### 8.2. Retrying at multiple hops can amplify load unexpectedly

Suppose:

- Client retries a GET up to **2 times** after the initial call.
- Edge is allowed to retry the upstream request up to **2 times** after the initial attempt.
- Gateway also retries upstream up to **2 times** after the initial attempt.

In the worst case of this example, one client GET intent can trigger **3 × 3 × 3 = 27 upstream attempts** if every layer exhausts its retries. This illustrates **retry amplification** — not a fixed formula for all systems.

Production policies should enforce **an overall retry budget, deadlines, exponential backoff with jitter, limits on which hops retry, error types, and HTTP methods**; never blindly enable retries at every layer.

For state-changing **POST/PATCH**, the risk is even higher:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API gateway
    participant A as Application
    C->>G: POST /payments (Idempotency-Key: pay-42)
    G->>A: Forward POST
    A->>A: Transaction may already have committed
    A--xG: Lost response / upstream reset
    Note over G,C: Gateway unsure if request was processed
    G->>A: Retry only if API contract allows
    A-->>G: Result from idempotency store if supported
    G-->>C: Response
```

**Adding `Idempotency-Key` at one hop does not magically create “exactly once”.** The server must implement an atomic key store/mechanism, scope/TTL, concurrent duplicate handling, and rules for mismatched bodies reusing the same key. A proxy must also ensure its retry policy does not violate the API contract. Without idempotency, it may be safer to return an error to the caller and provide a status query.

### 8.3. Certain non-standard proxy codes

Some reverse proxies record **`499`** in **internal access logs** to indicate the client closed the connection before the server/proxy finished. This is **not a universal standard HTTP status** and is not necessarily sent to the client. Never treat vendor-specific log codes as general HTTP rules.

Likewise, some platforms log **upstream** status and **downstream** status in two separate fields. Always check context and field names before concluding which server issued the response.

## 9. Trust boundaries: which data passing through proxies can be used?

Every HTTP request may carry data sent by the **client itself**, added by a **trusted intermediary**, or inserted at another hop. Presence of a header inside the application is never proof that its value was authenticated.

### 9.1. Establishing a trusted proxy boundary

A typical model:

```text
Internet client (untrusted)
  → Trusted ingress / edge (TLS endpoint, strips untrusted headers)
  → Trusted gateway (adds forwarding context per policy)
  → Application (trusts only configured proxy chain)
```

Practical rules:

1. Identify trusted proxies via IP/identity, routing, and connection controls.
2. At the **first trust boundary**, strip or overwrite untrusted forwarded headers supplied by the client.
3. Subsequent hops must follow the same append/overwrite policy, length limits, and syntax rules.
4. The backend uses `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host` only after verifying the trusted source.
5. If the edge authenticates the user and passes identity to the app, authenticate the **edge–app hop itself** and protect the assertion's integrity; never accept a self-declared `X-User-ID` header from the Internet.

There is no universal rule that “the first address in `X-Forwarded-For` is definitely the client IP”. Misconfiguration lets spoofed IPs bypass rate limits, auditing, and authorization.

### 9.2. Parsing discrepancies between proxy and app

Classes of pitfalls to prevent when requests traverse multiple HTTP parsers:

- **Message framing:** reject conflicting `Content-Length`/`Transfer-Encoding`, suspicious duplicate fields, or structures parsed differently by two hops.
- **Path normalization:** align percent-decoding, slashes, dot segments, Unicode, and case sensitivity across edge, router, and app.
- **Authority/hostname:** accept only served hosts/origins; never build links or pick tenants from unvalidated host strings.
- **Content transformation:** compression/decompression must keep `Content-Encoding`, `Content-Length`, cache validators, and payload limits consistent.
- **Protocol translation:** HTTP/1.1 hop-by-hop fields must not leak into HTTP/2/3 as end-to-end fields; invalid HTTP/2/3 frames must not be loosely coerced into another request.
- **Resource limits:** enforce sensible limits on header size, body size, read timeouts, JSON depth, and request/stream counts.

Framing discrepancies can lead to **request desynchronization / request smuggling**; that is why strict parsers and aligned configs are mandatory, rather than trying to accept malformed messages.

### 9.3. TLS and secrets across multiple hops

TLS protects data **within that TLS connection**. When the edge terminates HTTPS and forwards plaintext HTTP to the backend, client–edge security does not prove edge–backend traffic is encrypted.

Explicitly verify:

- Which hops use **TLS or mTLS**, server/client identities, trust stores, and hostname validation.
- Which components can **read HTTP headers and bodies**.
- Whether proxies log `Authorization`, `Cookie`, tokens, personal info, or payment data.
- Whether credentials are forwarded only to intended recipients, especially on redirects or cross-service routes.
- During certificate/key rotation, whether old connections are drained per required policy.

`Content-Encoding: gzip` is **compression**, not security encryption. If confidentiality is required **even against intermediaries permitted to read HTTP**, consider application-layer payload protection.

### 9.4. CORS, WAF, auth, and proxy auth differ

**CORS** controls when browsers let JavaScript read cross-origin responses; it does not replace server authentication/authorization. **WAF** can block requests at the edge; a `403` from a WAF does not prove a controller ran. `407` relates to forward proxy access, distinct from `401` on an HTTP resource. A gateway validating a token does not automatically ensure the user owns **a specific order**; the service still needs business-level authorization.

## 10. Tracing and logs: pinpointing which hop generated the response

A multi-intermediary system should be able to correlate one logical request across **multiple downstream/upstream exchanges**, including cache hits, retries, redirects, and timeouts.

### 10.1. Useful observability fields

| Field or metric group | What does it measure? |
| --- | --- |
| Request ID, trace ID, span ID | Correlates events belonging to one call or related downstream attempts |
| Method, route template, scheme, authority | Identifies the API without logging raw PII in URL/query |
| Downstream protocol/ALPN | Whether client reached edge via `h3`, `h2`, or HTTP/1.1 |
| Upstream protocol/route | Which protocol and instance edge used to call gateway/app |
| Downstream status | Actual status returned to the calling hop |
| Upstream status | Status received from the next hop if called |
| Cache status | HIT, MISS, revalidation, or applicable policy |
| Connection lifecycle | New/reused, pool wait, stream ID when applicable, FIN/RST/GOAWAY |
| Latency | Connect, upstream acquisition, headers/TTFB, body completion |
| Byte counts | How many body bytes were read/sent and whether the stream truncated |
| Retry attempts | Whether upstream was retried, count, and reason |

These represent what to record, **not a mandatory standard set of field names** for every gateway.

Example: edge uses a cached representation after revalidating with the origin:

```text
edge downstream_status=200 cache=REVALIDATED
origin upstream_status=304 etag="catalog-v7"
```

**`200` at the client and `304` at the origin do not contradict**: the edge served cached content after revalidation and returned a full representation to the client.

### 10.2. `traceparent` is not proof of authentication

Services can propagate `traceparent`/`tracestate` to link spans, yet client-supplied trace IDs are **untrusted input**. Validate format/size, enforce trust boundaries, and generate new trace context when necessary. `baggage` should not carry secrets or user data violating policy.

Correlation IDs aid debugging, yet **never replace user identity, certificates, or API authorization**. A retry, cache revalidation, or fan-out can produce multiple spans; do not expect a strict 1:1 ratio between user requests and upstream requests.

### 10.3. Two illustrative timelines

**Cache HIT:**

```text
Client  t=0ms    GET /v1/catalog
Edge    t=10ms   ingress h3
Edge    t=11ms   cache=HIT
Edge    t=23ms   response 200 + cached body
Client  t=27ms   body complete
Gateway          no new exchange
App              no new request
```

**Cache MISS, independent connections:**

```text
Edge      ingress=h3, downstream_connection=QUIC-1
Edge      cache=MISS, upstream_protocol=h2
Gateway   ingress=h2, upstream_protocol=http/1.1
App       route=GET /v1/catalog, return status=200
Gateway   upstream_status=200, downstream_status=200
Edge      upstream_status=200, downstream_status=200
Client    status=200, body complete
```

Timestamps may come from different clocks/baselines. Comparing latency across hops requires correlated logs/traces and separating **cumulative** milestones from **per-hop** durations without adding overlapping intervals.

### 10.4. When the client gets `504`, trace root cause in order

1. Client records **response status/headers**, final URL, request ID, and wait duration.
2. Did the edge see the request? Did it **generate `504` itself** or receive an upstream response?
3. Which upstream did the gateway choose; were there connect/read timeouts, pool waits, or resets?
4. Did the app parse and route the request; did the service make a slow DB/payment gateway call?
5. If the request mutates state, did the app commit even though the client timed out?
6. How far did the response travel; was there a downstream reset after headers were forwarded?

Never assume `504` must appear in the origin's logs. A gateway can generate `504` while the app sees an in-flight request or nothing at all.

## 11. Hands-on with curl: spotting proxies, redirects, and hops

Use `curl` to inspect request headers, response headers, HTTP version, and proxy indicators. Examples use `example.com` as a documentation domain; actual HTTP version, cache policies, and headers vary by time, network, and server. **Never infer internal CDN topology from a single curl run.**

### 11.1. Observing direct request–response

**Linux/macOS:**

```bash
# Verbose: connection, TLS/ALPN, request and response headers
curl -v https://example.com/

# View final status, protocol, remote endpoint, and timing milestones
curl -sS -o /dev/null \
  -w 'status=%{http_code} http=%{http_version} remote_ip=%{remote_ip} remote_port=%{remote_port} connect=%{time_connect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -v https://example.com/

curl.exe -sS -o NUL -w 'status=%{http_code} http=%{http_version} remote_ip=%{remote_ip} remote_port=%{remote_port} connect=%{time_connect} first_byte=%{time_starttransfer} total=%{time_total}\n' https://example.com/
```

Read output in order:

1. Check if **proxy environment/config** is active; with a proxy, `remote_ip` may be the proxy IP.
2. Read **DNS/connect**, TLS handshake, and ALPN info. Readable `HTTP/2` or `HTTP/3` lines in output are not raw wire status-lines.
3. Identify the **final response status** and headers such as `Via`, `Age`, `Cache-Control`, `Location`, `Cache-Status` if present.
4. Verify **body transfer completed**; `curl` can display an HTTP status while exiting non-zero on network/stream errors.
5. `time_connect`, `time_starttransfer`, and `time_total` are **cumulative milestones** per curl's definition, not three independent numbers to add.

**Never assume HTTPS always uses TCP**: HTTP/3, when supported by client and endpoint, uses QUIC/UDP. Observing HTTP/3 requires a curl build with HTTP3 and a supporting server; verify with `curl --version` and verbose logs.

### 11.2. Testing a forward proxy when running a proxy lab

The following examples assume you **already run a valid HTTP forward proxy at `127.0.0.1:3128`**. Without a local proxy, connection failure is the expected outcome; do not assume the public domain has an issue.

```bash
# HTTPS through an HTTP forward proxy; curl usually uses a CONNECT tunnel
curl -v --proxy http://127.0.0.1:3128 https://example.com/

# Plain HTTP request through proxy; compare request-target in verbose output
curl -v --proxy http://127.0.0.1:3128 http://example.com/
```

When testing HTTPS through a standard HTTP/1.1 forward proxy:

- The client first connects to the **proxy**.
- The client sends `CONNECT example.com:443`.
- The proxy may return `200 Connection Established` if it opens the tunnel.
- Afterward, the client runs TLS and sends GET **inside the tunnel**.
- CONNECT's HTTP `200` status **differs** from GET's HTTP status.

If the proxy requires authentication, `407 Proxy Authentication Required` may appear. **Never put proxy passwords, bearer tokens, or cookies on command lines/logs readable by others**. Only test proxies/endpoints you are authorized to access.

To compare direct versus proxied traffic, inspect `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, or environment policies. When permitted to bypass a proxy, curl has `--noproxy` to select hostnames; never use bypasses to circumvent organizational security controls.

### 11.3. Distinguishing redirects from proxy forwarding

```bash
# Observe initial response without auto-following redirects
curl -v https://example.com/

# Auto-follow redirects per curl policy, observing new HTTP hops
curl -v -L --max-redirs 5 https://example.com/

# Print final URL and redirect count
curl -sS -L --max-redirs 5 -o /dev/null \
  -w 'status=%{http_code} final_url=%{url_effective} redirects=%{num_redirects}\n' \
  https://example.com/
```

**`-L` lets curl follow redirects**; avoid using it automatically on state-changing requests without understanding method/body behavior and `301`/`302`/`303`/`307`/`308` policies. When redirecting to another origin, check the client's credentials and cookie policies so secrets are not leaked to unintended targets.

When a proxy **rewrites a path internally** or routes to a different app without sending `3xx + Location`, curl **sees no new HTTP redirect**, even though internal hops changed.

### 11.4. Observing caching and conditional requests

When testing an authorized endpoint that publishes an ETag, you can try:

```bash
# Inspect cache metadata/ETag; response varies by environment
curl -i https://example.com/

# Example conditional request with a hypothetical ETag
curl -i -H 'If-None-Match: "catalog-v7"' https://example.com/
```

The ETag in the example is **illustrative only**; do not expect `example.com` to return `304`. For a proper lab, use an **actual ETag returned by the server** on an endpoint whose policy permits revalidation. With a cache/CDN, never rely solely on `Age` or an `X-Cache` header to conclude the origin was called; cross-check cache logs and origin traces.

### 11.5. Notes when using verbose output or packet capture

- `curl -v` can expose `Authorization`, `Cookie`, query PII, proxy credentials, and internal endpoints; **redact sensitive data before sharing**.
- With HTTPS through a CONNECT tunnel without TLS interception, the proxy sees the CONNECT target but cannot read the encrypted HTTPS payload directly.
- With HTTP/2/3, curl prints readable HTTP text; raw frames/QUIC packets are **not** HTTP/1.1-style text status/header lines.
- Captures on the client machine only see the **client–edge** connection; understanding edge–gateway requires telemetry/captures at the edge or upstream with proper access permissions.
- **Not seeing a request at the origin** may be due to a cache hit, WAF block, error at an earlier hop, log sampling/loss, or a different route; gather further evidence.

## 12. Hands-on Java HttpClient: proxy and redirect are not the same thing

Java 11+ includes `java.net.http.HttpClient` supporting HTTP/1.1 and HTTP/2. The example below logs **status, HTTP version, final URI, Via, Age**, and redirect history followed by the client. It cannot reveal which internal transport a CDN used on upstream hops.

### 12.1. Using one HttpClient and following redirects safely

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class MultiHopHttpClientDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NORMAL)
                .version(HttpClient.Version.HTTP_2)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/"))
                .timeout(Duration.ofSeconds(15))
                .header("Accept", "text/html")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Final URI: " + response.uri());
        System.out.println("HTTP version: " + response.version());
        System.out.println("Final status: " + response.statusCode());
        System.out.println("Via: " +
                response.headers().firstValue("Via").orElse("(none)"));
        System.out.println("Age: " +
                response.headers().firstValue("Age").orElse("(none)"));

        HttpResponse<?> previous =
                response.previousResponse().orElse(null);
        while (previous != null) {
            System.out.println("Redirect hop: "
                    + previous.statusCode() + " " + previous.uri());
            previous = previous.previousResponse().orElse(null);
        }
    }
}
```

**Explanation:**

- `followRedirects(NORMAL)` sets Java HttpClient's policy to follow certain redirects; a redirect is a **new HTTP exchange**, not an internal proxy hop.
- `response.uri()` is the URI of the final response; `previousResponse()` inspects earlier responses in the redirect chain.
- `version(HTTP_2)` prefers HTTP/2 without guaranteeing the server uses h2; inspect `response.version()`.
- `Via` and `Age` may be absent; **their absence does not prove no proxy/cache exists**.
- `BodyHandlers.ofString()` reads the full body on success and suits small bodies; large files should use file/streaming handlers.
- Java HttpClient in this example cannot see through a TLS-terminating CDN to learn whether edge–gateway used h2 or h1. Seeing that hop requires edge/gateway logs or traces.

### 12.2. Configuring a forward proxy for testing

**Only when you are running an HTTP forward proxy at `127.0.0.1:3128`** and authorized to use it, the following snippet builds a proxied client:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;

HttpClient viaProxy = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("127.0.0.1", 3128)))
        .version(HttpClient.Version.HTTP_2)
        .build();
```

This is a **snippet** to place inside a valid Java scope, not a standalone class. It does not start a proxy or supply credentials. Calling an HTTPS URL via an HTTP proxy typically requires a **CONNECT tunnel**; if no proxy exists or it rejects, connecting will fail.

**Never disable TLS certificate verification just to test a proxy**. In environments requiring a proxy, use the `ProxySelector`/policy provided by administrators without bypassing access controls.

### 12.3. Proxy errors can be HTTP responses or exceptions

When a forward proxy returns `407` or a gateway returns `503`, Java HTTP Client can return an `HttpResponse` holding that status. Conversely, unresolvable proxies, refused connections, failed CONNECTs, or TLS errors throw exceptions; **never map every exception to HTTP `500`**.

## 13. Case study: same URL, different outcomes across hops

Consider a hypothetical architecture:

```text
Client
  └─ HTTPS/h3 → CDN edge + WAF
       └─ HTTPS/h2 → API gateway
            └─ HTTP/1.1 → Order service
                 └─ Database
```

### 13.1. Case A — Cache hit at edge

Suppose `GET /v1/catalog` is a public resource configured as appropriately cacheable. Client calls:

```text
Client: GET /v1/catalog, h3
CDN edge: cache HIT, response 200 + cached JSON
Gateway: no new exchange
Application: no new corresponding request
```

**Conclusion:** A client receiving `200` while the app sees no new request can be completely correct. Do not assume an endpoint with customer data is eligible for shared caching; cache policies must evaluate `Cache-Control`, `Vary`, authentication, and security scope.

### 13.2. Case B — Cache miss; edge changes protocol

Edge lacks a cached response, so it forwards:

```mermaid
sequenceDiagram
    participant C as Client h3
    participant E as CDN edge
    participant G as Gateway h2
    participant A as App HTTP/1.1
    C->>E: GET /v1/catalog
    E->>E: Cache MISS
    E->>G: h2 HEADERS: GET /v1/catalog
    G->>A: HTTP/1.1 GET /v1/catalog
    A-->>G: HTTP/1.1 200 + JSON
    G-->>E: h2 :status 200 + DATA
    E-->>C: h3 :status 200 + DATA
    Note over C,A: No single TCP socket exists from client to app
```

**Conclusion:** The client observing `h3` does not mean the app supports h3; the gateway may use h1. Three exchanges on one client–edge QUIC connection do not mean they used the same upstream TCP socket at gateway–app.

### 13.3. Case C — POST committed yet gateway timed out

```text
Client → Edge:       POST /v1/orders, request ID=req-42
Edge → Gateway:      Forward POST
Gateway → App:       Forward POST
App → Database:      COMMIT order #43
Gateway:             Timed out waiting for app response
Gateway → Edge:      504 Gateway Timeout
Edge → Client:       504 Gateway Timeout
```

**Conclusions:**

1. `504` generated by the gateway does not prove the app rolled back or generated that status itself.
2. POST may have finished mutating state before the client got `504`.
3. Retries require an idempotency contract or business state lookup, not just reacting to transport errors.
4. Trace request ID across gateway and app to locate the commit point.
5. If `200` headers were already forwarded before the error, downstream might receive a **truncated response/reset** instead of a fresh `504`.

### 13.4. Case D — App emits HTTP redirect due to misconfigured trusted proxy

Client calls `https://shop.example.com/login`. Edge terminates TLS and calls app over internal HTTP. App infers public scheme from the internal connection and returns:

```http
HTTP/1.1 302 Found
Location: http://shop.example.com/login
Content-Length: 0
```

**Conclusion:** This can stem from misconfigured public origin / trusted forwarded scheme. Configure proxy and framework to rely on **controlled trust-boundary information**, never unconditionally trusting arbitrary client-sent `X-Forwarded-Proto`.

## 14. Self-check questions

### Question 1. “Client calls HTTPS, so the TCP/TLS connection definitely extends all the way to the application server.”

**Answer:** False. HTTP/3 may use **QUIC/UDP** at client–edge; reverse proxies can terminate TLS and open a **separate connection** to gateway/app. In multi-hop L7 setups, each hop has its own TLS, transport, and HTTP version. Client–edge TLS alone does not prove end-to-end TLS to the app.

### Question 2. “Client sees `HTTP/3 200`, meaning database and application both speak HTTP/3.”

**Answer:** False. The client only observes the HTTP version on the hop it speaks to directly. Edge can speak HTTP/3 with the client, HTTP/2 with the gateway, and HTTP/1.1 with the app. Databases are not required HTTP hops.

### Question 3. “Proxy sent `200 Connection Established` for CONNECT, so the GET inside HTTPS already succeeded.”

**Answer:** False. CONNECT's `200` only means **the tunnel was established**; TLS handshake and HTTP request–response still follow inside the tunnel. GET can still return `404`, `503`, or errors, or TLS can fail.

### Question 4. “Backend sees `X-Forwarded-For: 1.2.3.4`, so the real client definitely used that IP.”

**Answer:** False. Clients can forge that header. Interpret forwarded headers strictly per **trusted proxy configuration**; ingress must strip/overwrite or normalize untrusted input.

### Question 5. “CDN returned `200` while origin returned `304`, so the gateway has a bug.”

**Answer:** Not necessarily. The CDN can revalidate using `If-None-Match`, receive `304 Not Modified`, and serve the full cached representation to the client with `200 OK`. Check cache keys, validators, and per-hop logs.

### Question 6. “Gateway timeout is an HTTP `504` generated by the application.”

**Answer:** False. `504 Gateway Timeout` is typically generated by a **gateway/proxy component** when upstream fails to respond in time. The application may still be processing or already committed. Conversely, a client timing out before any response arrives may have **no HTTP status** at all.

### Question 7. “You can forward `Transfer-Encoding: chunked` verbatim from HTTP/1.1 to HTTP/2.”

**Answer:** False. An L7 proxy must parse chunked framing, extract content bytes, and build proper HTTP/2 `DATA` frames and stream termination. `Transfer-Encoding: chunked` must not be sent as a normal HTTP/2 header.

### Question 8. “A proxy `Connection: close` means every connection in client–edge–app must close.”

**Answer:** False. HTTP/1.1 `Connection: close` applies to **that specific connection/hop**, not forcing all other downstream/upstream connections closed. HTTP/2/3 have their own GOAWAY, stream reset, and connection close mechanisms.

### Question 9. “`307 Temporary Redirect` and internal path rewriting are the same thing.”

**Answer:** False. An HTTP redirect returns `3xx + Location` so **the client can send a new request**. Internal rewriting changes how the proxy routes the request **without necessarily sending a redirect response to the client**. Method/body preservation rules on redirect depend on the status code.

### Question 10. “Client receives `200 OK`, so the response is definitely complete.”

**Answer:** False. Headers can arrive before the body drops mid-stream. The client must read until a **valid message/stream end**, check Content-Length if present, and handle transport errors. If headers were already forwarded, a gateway cannot always change status after a body failure.

### Question 11. “POST got reset at the gateway, meaning the server definitely processed nothing, so retry freely.”

**Answer:** False. The app may have committed while the response could not return. For POST/PATCH, retries need a **server-supported idempotency contract**, transaction ID, or status lookup endpoint; enabling retries at multiple layers can also cause **retry amplification**.

### Question 12. “Seeing a single `Via` header is enough to prove the entire hop chain and every proxy identity.”

**Answer:** False. `Via` helps read the HTTP path, yet is neither absolute security proof nor an exhaustive inventory of every L4/L7 appliance. Combine authorized logs/tracing from relevant components.

## 15. Checklist for reading multi-intermediary request–responses

When an API fails or is slow, analyze in order:

1. **URL/origin:** scheme, host, port, method, path/query of the initial request; any redirects or rewrites?
2. **Client network path:** DNS, configured proxies, TLS tunnels, HTTP version, is remote IP a proxy/CDN?
3. **L4/L7 hops:** which components act as TCP proxies, TLS passthrough, TLS termination, HTTP reverse proxies, or CDN caches?
4. **Connection boundaries:** does each hop have its own TCP or QUIC, TLS/mTLS, ALPN, reuse/idle timeout/GOAWAY?
5. **Authority and trust:** are `Host`/`:authority`, SNI, and `Forwarded`/`X-Forwarded-*` validated against trusted proxy sources?
6. **Request framing:** were headers/body parsed strictly; any `Content-Length`/`Transfer-Encoding` conflicts; is HTTP/2/3 translated safely?
7. **Caching and policies:** did cache HIT/MISS/revalidation, WAF block, authentication, rate limiting, or redirects cut short or alter the path?
8. **Origin reachability:** did the gateway forward; which upstream instance received it; did handler/service/DB run?
9. **Status origin:** does downstream status differ from upstream status; who generated `407`, `421`, `502`, `503`, `504`?
10. **Response completion:** did the client get the full body or only headers; were there resets, Content-Length mismatches, or canceled streams?
11. **Retries:** which hops retry, for which methods, and are deadlines/backoff/idempotency valid and aligned?
12. **Traces:** request ID/trace ID, connection/protocol, byte counts, per-hop timings, and have secrets been redacted from logs?

Never tune timeouts, retries, or cache policies based solely on one client-side HTTP status. Usually you must know **where the status originated**, how far the upstream request traveled, and **which connection actually failed**.

## 16. Key takeaways

1. **One URL does not mean one end-to-end connection.** A client can speak HTTP/3 to CDN, CDN speaks HTTP/2 to gateway, and gateway speaks HTTP/1.1 to app.
2. **Forward proxies and reverse proxies serve different roles.** HTTPS over a pure CONNECT tunnel differs from a TLS-terminating proxy permitted to read HTTP content.
3. **TLS protects within each connection's scope.** TLS termination and re-encryption create separate security boundaries; SNI, IP, and HTTP authority do not replace each other.
4. **Hop-by-hop fields must not be forwarded as end-to-end fields.** `Connection`, `Transfer-Encoding`, chunked framing, and h2/h3 binary framing require compliant translation.
5. **Forwarded headers are trustworthy only per trust boundaries.** `X-Forwarded-For`, `X-Forwarded-Proto`, or `X-Forwarded-Host` alone does not verify client IP, scheme, or hostname.
6. **Caches, WAFs, gateways, and redirects reshape the request journey.** CDN cache hits can skip the origin; upstream `304` can yield downstream `200`; redirects trigger new requests.
7. **Response and connection lifetimes differ per hop.** Client receiving status does not mean full body read; upstream resets after headers can produce truncated responses instead of a new error status.
8. **Distinguish HTTP statuses from transport failures.** `407` belongs to proxy auth, `421` can relate to authority, `502`/`503`/`504` often involve gateways, while TLS/QUIC/connect errors may have no HTTP response.
9. **Retries across intermediaries require budgets and idempotency.** A POST timeout does not prove the backend did not commit.
10. **Reading traces per hop** — protocol, connection, upstream/downstream statuses, cache, bytes, and request IDs — pinpoints what actually needs fixing.

Once you separate the **logical HTTP exchange**, **intermediaries**, **trust boundaries**, and **independent TCP/QUIC connections**, you can accurately explain why a client receives a response different from the origin's, why one URL traverses multiple HTTP versions, and how to diagnose caching, redirects, content negotiation, or transport failures without conflating them with a single client–server socket.
