# Proxies, Reverse Proxies, and Intermediaries Along the HTTP Path

In HTTP request–response, a client sends a request for a resource, while the **origin server** is the party authoritative for generating the response for that resource. In real-world systems, however, the client often **does not connect directly to the origin**. Requests may pass through an enterprise forward proxy, CDN, reverse proxy, API gateway, load balancer, or other network layers before reaching the application.

Understanding intermediaries answers key questions: *Who receives the request first? Who actually executes the business logic? Why does the client receive `200 OK` even when the origin sees no request? Where do `502` and `504` originate? At which hop is HTTPS decrypted?* This forms the foundation for reading URLs, methods, status codes, headers, bodies, connections, and HTTP versions across the entire client–server journey.

## 1. First: What Is a Proxy?

An **HTTP proxy** is an intermediary component involved in receiving a request from one side and communicating with the next side to serve that request. A proxy can forward messages, select an upstream, enforce policies, use a cache, issue redirects, or return an error directly at the intermediary layer.

The two most common deployment patterns:

- **Forward proxy** (client-side proxy): used by a client or the client's network to reach destination servers. It represents the side that **wants to access resources**.
- **Reverse proxy** (server-side proxy): sits in front of one or more origins/backends and receives requests from the Internet or internal networks. It represents the side that **provides resources**.

Both can receive and send HTTP requests; the names reflect **position, usage, and which side is represented**, not two different HTTP protocols.

### Quick Comparison

| Criterion | Forward proxy | Reverse proxy |
| --- | --- | --- |
| Who typically deploys it? | Enterprise, organization, or the client user | Website/API system owner |
| Typical purpose | Outbound connection control, access policy, access logging, caching | Traffic distribution, TLS termination, backend protection, routing, caching |
| Does the client know about the proxy? | With an *explicit proxy*, the client knows and is configured to use the proxy | The client usually calls the public hostname normally without needing to know about backend servers |
| Does the destination server see the client directly? | Usually only sees the proxy's network address unless an appropriate forwarding mechanism exists | The origin typically sees connections from the reverse proxy |
| Who chooses the destination server? | The client specifies the destination; the proxy applies policy and connects to that destination | The proxy selects a backend based on host, path, configuration, and system state |
| Examples | Corporate Internet access proxy | Nginx/Envoy/HAProxy in front of an app cluster; CDN edge in front of an origin |

> **Note:** "Whether the client sees the proxy" and "whether the server knows about the proxy" are two independent issues. A reverse proxy can still add headers indicating traversal; a forward proxy can also be transparent at the network layer even if the client did not explicitly configure it.

## 2. Three Common Request Journeys

### 2.1. No HTTP Proxy

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant O as Origin server
    C->>O: GET /v1/products/42
    O-->>C: 200 OK + JSON
```

The client connects to the endpoint it resolves from the URL's hostname. If that server is authoritative for the target resource, it processes and creates the response. There are still **network-layer** components such as routers, switches, or NAT along the path, but they are **not automatically HTTP proxies**: they typically do not read and process HTTP messages as protocol participants.

### 2.2. Through a Forward Proxy

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant P as Forward proxy
    participant O as Origin server
    C->>P: Request to origin
    P->>O: Forward request
    O-->>P: HTTP response
    P-->>C: Response or proxy-generated reply
```

The client is configured to use the proxy for outbound access. The proxy can control allowed destinations, require proxy authentication, create logs, or enforce network policy. If the proxy cannot forward, **it can return an HTTP error response itself** to the client without the origin receiving the request.

### 2.3. Through a Reverse Proxy

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant R as Reverse proxy
    participant O as Origin backend
    C->>R: GET https://api.example.test/v1/products/42
    Note over R: Select upstream per configuration
    R->>O: GET /v1/products/42
    O-->>R: 200 OK + JSON
    R-->>C: 200 OK + JSON
```

The client only needs to know the public URL. The reverse proxy accepts the request, chooses the target backend, and returns the response. The origin can listen on a private network and not be exposed directly to the Internet.

### 2.4. Forward Proxy and Reverse Proxy Can Both Be Present

```mermaid
flowchart LR
    C["App inside company"] --> F["Corporate forward proxy"]
    F --> E["Public CDN / Reverse proxy"]
    E --> G["API gateway / Load balancer"]
    G --> O["Origin server"]
    O --> DB[("Database")]
```

At each hop, an intermediary can act **both as a server to the previous hop and as a client to the next hop**. The database in the diagram is not an HTTP intermediary merely because the origin queries it; the database is a dependency serving business logic.

## 3. What Are "Intermediaries Along the Transmission Path"?

The components below may all participate, yet they are **not synonymous**:

| Component | Primary job | Always an HTTP intermediary? |
| --- | --- | --- |
| DNS resolver | Resolves domain names to routing information / network addresses | **No**; DNS operates before or outside the HTTP exchange |
| Router/switch/NAT | Forwards packets or translates network addresses | **No**; typically does not process HTTP requests/responses |
| Network firewall | Applies traffic filtering rules | Not necessarily; depends on inspection layer |
| Forward proxy | Forwards outbound client access, applies policy | **Yes**, when operating as an HTTP proxy |
| CDN edge | Brings content close to clients, caches, sometimes runs edge logic | Usually **yes** when serving HTTP |
| Reverse proxy | Receives requests in front of origins and routes to upstreams | **Yes** |
| API gateway | Manages APIs: routing, auth, rate limits, quotas, transformations | Usually **yes**, can generate responses itself |
| Load balancer | Distributes traffic across multiple backends | **Depends on type**: L4 balances TCP/UDP; L7 can understand HTTP |
| Origin server | Generates authoritative responses for target resources | The authoritative endpoint; not called an intermediary for that same resource |

**Do not count "HTTP hops" merely by counting network routers.** A request may traverse many IP routers yet pass over a single HTTP connection from client to origin. Conversely, a reverse proxy can create two separate HTTP connections even if the client and origin are physically close.

### "The Server Returning Data" Is Not Always "The Origin Processed It"

A CDN/reverse proxy can complete a request via a cache HIT. An API gateway can return `401 Unauthorized`, `403 Forbidden`, or `429 Too Many Requests` before the backend runs. A load balancer or proxy can return `502 Bad Gateway` when an upstream fails. To know how far a request actually traveled, inspect **per-hop logs/tracing** rather than relying solely on the response status.

## 4. Reading HTTP Messages Through a Forward Proxy

### 4.1. Unencrypted HTTP Through an Explicit Forward Proxy

When a client is configured to use an explicit proxy for the URL `http://shop.example.test/products/42`, the request sent **to the proxy** may use the *absolute-form* request target in HTTP/1.1:

```http
GET http://shop.example.test/products/42 HTTP/1.1
Host: shop.example.test
Accept: application/json

```

The proxy inspects the URL and sends a request to the destination server. A request created by the proxy on the hop toward the origin typically uses *origin-form*:

```http
GET /products/42 HTTP/1.1
Host: shop.example.test
Accept: application/json
Via: 1.1 company-proxy.example.test

```

In this example, `Via` is a standard header indicating that the message passed through a proxy. In practice, multiple intermediaries or privacy policies can affect what is exposed; **never treat `Via` as a complete, trustworthy log of all hops**.

Both snippets illustrate the same method, host, and target resource, differing in how the HTTP/1.1 request target is written. The proxy may modify some headers or block the request per policy; clients should not assume the two messages are byte-for-byte identical.

### 4.2. HTTPS Through an Explicit Forward Proxy and the CONNECT Method

For the URL `https://api.example.test/v1/products/42`, an ordinary HTTP proxy cannot read the HTTPS request inside. First, the client asks the proxy to open a **tunnel** to the target host and port:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

```

The proxy allows the connection and responds, for example:

```http
HTTP/1.1 200 Connection Established

```

After that, the client establishes **TLS through the tunnel** with the HTTPS destination and transmits HTTP data inside the TLS channel. With standard CONNECT tunneling **without TLS interception**, the forward proxy knows the connection destination and session metadata, but cannot decrypt the HTTP method, path, headers, and body inside the tunnel.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Explicit proxy
    participant O as HTTPS origin / entrypoint
    C->>P: CONNECT api.example.test:443
    P->>O: Open TCP connection to destination
    P-->>C: 200 Connection Established
    Note over C,O: TLS handshake through tunnel
    C->>O: GET /v1/products/42 inside TLS
    O-->>C: HTTP response inside TLS
    Note over P: Forwards bytes; does not decrypt HTTP in ordinary tunnel
```

**Exception to distinguish:** if an organization uses a TLS inspection solution and the device is trusted by the client as a TLS termination point, the device can decrypt, inspect, and re-encrypt traffic. That is a different operational model from pure CONNECT tunneling, requiring appropriate policies, trust configuration, and certificate management.

Some modern proxies use other tunnel mechanisms or CONNECT variants over HTTP/2/HTTP/3; the example above focuses on **HTTP/1.1 CONNECT** to make the request–response structure easy to observe.

### 4.3. Proxy Authentication Differs from Origin Authentication

- `407 Proxy Authentication Required`: the **proxy** requires the client to authenticate to the proxy; related headers are `Proxy-Authenticate` and `Proxy-Authorization`.
- `401 Unauthorized`: the **server serving the target resource** requires authentication for the resource, typically using `WWW-Authenticate` and `Authorization`.

Do not mix these two credential types. When a proxy forwards a request, it must respect the scope of authentication headers; **`Proxy-Authorization` is meant for the proxy, not a secret to forward to the origin**.

## 5. How Does a Reverse Proxy Receive a URL and Choose an Upstream?

Suppose a user calls:

```text
https://api.example.test/v1/orders/123?include=items
└https┘ └────host─────┘└────path──────┘└─query───┘
```

The browser resolves the hostname and connects to the address published by DNS. That address may point to a CDN or reverse proxy, **not necessarily to the machine running Order Service**.

After receiving the request, the reverse proxy can route by host, path, method, and configuration. Illustrative example:

| Public request | Selected upstream | Backend responsibility |
| --- | --- | --- |
| `GET /v1/products/42` | `product-service:8080` | Read product data |
| `POST /v1/orders` | `order-service:8080` | Create order |
| `GET /v1/orders/123` | `order-service:8080` | Read order |
| `GET /health` | Reverse proxy responds locally, if configured | Origin app not needed |
| `GET /unknown` | May return `404` at gateway | Does not reach backend if no route matches |

These are **hypothetical rules** for an illustrative system, not fixed HTTP rules. Depending on configuration, the proxy can **preserve path/query**, **rewrite the path**, change `Host`, or add headers. The backend must know which URLs are exposed publicly and how the app is mounted behind the proxy.

### Host, Authority, and SNI Serve Different Roles

- In HTTP/1.1, the `Host` field identifies the request's authority to route to the right virtual host.
- In HTTP/2 and HTTP/3, target info usually resides in the `:authority` pseudo-header alongside `:scheme` and `:path`.
- With HTTPS, TLS usually uses **SNI** during connection setup to pick the certificate or TLS config. It operates at the TLS layer, not as an HTTP header.

Configurations must handle inconsistent routing info per protocol rules and server policy. Do not automatically trust arbitrary client-supplied `Host` or other headers when building absolute URLs in responses, handling redirects, or validating links.

### A Reverse Proxy Does Not Replace the Origin's Business Responsibility

A reverse proxy can terminate TLS, select backends, filter requests, and enforce policies. Yet when `Order Service` is responsible for creating orders, **that service still needs to validate business rules and operation permissions**. Do not assume a request that passed through the gateway is guaranteed valid unless the architecture has an explicit trust contract and ensures access paths cannot bypass policies.

## 6. Where Does HTTPS Terminate When a Reverse Proxy Is Present?

A common setup:

```mermaid
flowchart LR
    C["Client"] -->|"HTTPS/TLS #1"| E["CDN / Reverse proxy\nTLS termination"]
    E -->|"HTTPS/TLS #2 or internal HTTP"| O["Origin"]
```

When a reverse proxy performs **TLS termination**, it receives and decrypts the client's HTTP request, can inspect method/headers/body, and then opens a new connection to the upstream. Therefore:

1. **TLS #1** protects the client → reverse proxy hop.
2. **The reverse proxy → origin hop** must be evaluated separately. It might use HTTPS with a new TLS session, or HTTP on an internal network if the architecture permits.
3. An encrypted connection from client to edge **does not automatically prove** the edge → origin connection is also encrypted.
4. If the client needs server authentication and end-to-end data protection along the journey, trust and protection must be designed at each appropriate TLS termination point.

An L4 load balancer may **not decrypt TLS**, merely forwarding the byte stream to the backend. This is a fundamental difference from an L7 reverse proxy that parses and processes HTTP.

## 7. What Changes in HTTP Requests/Responses After Each Hop?

Suppose the client calls:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
Connection: keep-alive

```

The reverse proxy forwards to the origin over a different connection. The request on the downstream hop **must still preserve resource and method semantics**, but does not necessarily preserve every byte and header of the original request.

| Component | When passing through a reverse proxy |
| --- | --- |
| Target URL / `Host` | May keep public authority or be configured to use an upstream hostname; the origin must understand the matching route |
| Method, path, query | Usually forwarded with the same semantics; path may be rewritten per configuration |
| Application headers like `Accept`, `Content-Type` | Usually forwarded; may be intentionally inspected or modified |
| `Authorization` / `Cookie` | Contain sensitive data; must be forwarded or replaced according to auth scope and trust design |
| `Connection` and hop-by-hop fields | Apply only to the current connection; intermediaries must handle them rather than forwarding verbatim |
| `Content-Length`, `Transfer-Encoding` | Relate to message framing; may change when the proxy reads/buffers/re-sends the body |
| `Content-Encoding` | Describes content encoding (e.g., `gzip`), distinct from TLS transport encryption; proxy may compress/decompress and adjust metadata accordingly |
| HTTP version | Can change per hop |
| Peer IP address | Origin usually sees the proxy as its direct network peer, not the client's IP |

### Hop-by-Hop and End-to-End

**Hop-by-hop** refers to information meaningful only on a single connection between two adjacent parties. In HTTP/1.1, `Connection` and fields listed in `Connection` apply to the current connection and must be handled when forwarding. `Transfer-Encoding` is likewise part of message framing/transmission under corresponding rules, not the JSON business format.

**End-to-end** refers to semantics intended for the client and the resource-serving component, such as `Accept`, `Content-Type`, and status meanings. That does not mean every intermediary is forbidden from changing them: a reverse proxy configured for representation transformation can alter a response, provided it maintains consistency across body, `Content-Type`, `Content-Encoding`, length, cache, and validators.

HTTP/2 and HTTP/3 have their own rules for connection fields; for instance, one cannot arbitrarily carry HTTP/1.1's `Connection` header into HTTP/2. When a proxy converts protocol versions, it must reconstruct a valid message for the next hop.

### Client Source Information Across Proxies

The origin usually only sees the proxy's address. Systems can pass additional info:

- `Forwarded`: standard header describing details such as preceding peer address, host, and scheme in a proxy chain.
- `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`: common headers, not standardized to the same degree as `Forwarded`.
- Request ID / trace context headers, e.g., `X-Request-ID` or `traceparent` fields per tracing standards if implemented by the system.

**These headers are not inherently trustworthy.** Internet clients can deliberately send forged values. A proxy at the trust boundary must strip or normalize incoming values per policy; the origin application should only derive the real client IP/scheme from **a list of trusted proxies and clear proxy-chain parsing rules**.

Misconfiguration can lead to rate-limiting the wrong IP, logging false sources, tricking apps into generating `http` links instead of `https`, or wrongly trusting a host header supplied by an attacker.

## 8. Caching at CDN/Reverse Proxy: Requests Can Stop at the Edge

A CDN or caching reverse proxy can store responses according to HTTP policy. Calling the same URL does not guarantee every call reaches the origin.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN edge/cache
    participant O as Origin
    C->>E: GET /v1/products/42
    alt Cache HIT still fresh
        E-->>C: 200 OK + body from cache
        Note over O: Does not receive this request
    else Cache MISS
        E->>O: GET /v1/products/42
        O-->>E: 200 OK + Cache-Control + ETag
        E-->>C: 200 OK + body
    else Cache needs revalidation
        E->>O: GET + If-None-Match
        O-->>E: 304 Not Modified
        E-->>C: 200 OK + stored body
    end
```

Example origin response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
ETag: "product-42-v7"
Vary: Accept-Language

{"id":42,"name":"Bình giữ nhiệt"}
```

Important headers:

| Header | Role for proxy caches |
| --- | --- |
| `Cache-Control: public, max-age=60` | Permits shared caches to use the representation under the stated time rules, if cache conditions are met |
| `Cache-Control: private` | Shared caches must not store the response; private caches may store if appropriate |
| `Cache-Control: no-store` | Instructs caches not to store the corresponding response or request |
| `ETag` / `If-None-Match` | Enables revalidating whether the representation has changed |
| `Last-Modified` / `If-Modified-Since` | Revalidation mechanism based on modification timestamps |
| `Vary: Accept-Language` | Cache must distinguish variants by the `Accept-Language` header |
| `Age` | Indicates response age under the caching model when served via a cache |

If the representation is unchanged, the origin can return `304 Not Modified` **with no body**. The edge uses the stored body to construct an appropriate response for the client, possibly `200 OK`. Therefore, a **client seeing `200`** does not prove the origin just generated `200` on the internal hop.

**Security note:** personalized content or responses with tokens/cookies require appropriate caching policies. `public` in the example is only suitable for genuinely public product data. Responses containing personal info must never be placed in a shared cache merely because an operator wants faster responses.

### GET, POST, and Caching

HTTP caching typically focuses on `GET` responses; whether a response is cacheable depends on method semantics and permitted metadata. `POST` is not naturally an operation served from stale copies like `GET`. Proxies must not "cache every request" or automatically replay data-modifying operations without understanding the API contract.

## 9. Proxies Can Generate Redirects and Handle Content Negotiation

### Redirects

A reverse proxy can be configured to return `301 Moved Permanently` or `308 Permanent Redirect` to switch hostnames/paths; the origin can also emit business redirects. Example:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/products/42

```

The client receives `3xx` and can send a **new request** to the URL in `Location`. If the hostname changes, the new request may go through a different proxy/CDN. With `307` and `308`, when automatically following redirects, the client must preserve method and body; `303` typically directs the client to retrieve another resource via `GET` (except `HEAD`). `301`/`302` have historical compatibility behaviors for `POST`, so check how your library handles them.

**Redirects differ from proxy forwarding:** forwarding happens when the proxy itself connects to an upstream to fulfill the request; a redirect is an **HTTP response** asking the client to consider making a new request.

### Content Negotiation

A client might send:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi
Accept-Encoding: gzip, br

```

The origin decides the suitable representation or returns `406 Not Acceptable` if it cannot satisfy supported negotiation constraints. A CDN can keep **multiple variants** based on headers affecting representation, declared via `Vary`. A proxy can compress responses per configuration, but if it alters the encoded body, it must keep `Content-Encoding`, validators, and cache metadata synchronized.

Do not confuse:
- `Accept` = media type the client wants to receive.
- `Content-Type` = media type of the body sent in this message.
- `Accept-Encoding` = content encodings the client can accept.
- `Content-Encoding` = how the body has been encoded at the representation level.
- TLS = encryption and authentication of **the secure connection between TLS endpoints**, not `Content-Encoding`.

## 10. Which Error Codes Originate at a Proxy?

| Scenario | Response the client might see | What to understand |
| --- | --- | --- |
| Explicit forward proxy requires authentication | `407 Proxy Authentication Required` | Authentication **to the proxy**, distinct from origin's `401` |
| Reverse proxy/gateway denies access | `403 Forbidden` | Origin may not have received the request |
| Gateway enforces quota/rate limit | `429 Too Many Requests` | May include `Retry-After`; slow down per policy |
| Proxy has no available upstream | `503 Service Unavailable` | Can be returned by gateway/load balancer |
| Proxy receives invalid upstream response or encounters an appropriate upstream error | `502 Bad Gateway` | Proxy is acting as a gateway; error is not necessarily inside an origin handler |
| Gateway times out waiting for upstream | `504 Gateway Timeout` | An HTTP response came from the gateway; origin may not have replied in time |
| Origin encounters unexpected business processing error | `500 Internal Server Error` | May be created by the origin and forwarded by the proxy |
| DNS, TCP, or TLS fails before an HTTP response is received | No reliable HTTP status to read | Client observes a connection error or timeout |

**`502`, `503`, and `504` are signals for investigation**, not absolute proof of which device caused the failure. The same status can be generated or forwarded by multiple components.

### Timeouts at Each Hop

```text
Client ─────── Reverse proxy ─────── Origin ─────── Database
  8s timeout       5s upstream timeout    10s query
```

If a database query takes too long, the proxy can return `504` after its configured wait time while the origin is still processing (depending on server/framework and task cancellation behavior). If the client times out first, **the client may receive no HTTP response**, even though the proxy or origin continues working.

With a `POST` creating an order or payment, the client not receiving a response **does not mean the operation did not happen**. Retries must be bounded and usually require an **idempotency key** or reconciliation mechanism to avoid duplicate processing.

## 11. Protocol Version and Connections Are Per-Hop

```mermaid
flowchart LR
    C["Client"] -->|"HTTP/3 over QUIC"| E["CDN edge"]
    E -->|"HTTP/2 over TLS"| P["Internal reverse proxy"]
    P -->|"HTTP/1.1"| O["Origin application"]
```

Within the same logical request:

- The client might negotiate HTTP/3 with the CDN.
- The CDN might use HTTP/2 to the reverse proxy.
- The reverse proxy might use HTTP/1.1 to the origin.
- Each hop has its **own connection, timeouts, connection reuse mechanism, and framing rules**.
- HTTP/2 has connection multiplexing and HTTP/3 uses QUIC; both preserve the core semantics of HTTP methods, statuses, and fields.

Therefore, when observing a browser using HTTP/3, **you cannot conclude the origin server also uses HTTP/3**. Proxy connection pooling, idle timeouts, and upstream connection limits can all cause errors or bottlenecks even when the client sees only one API call.

Do not infer the actual hop topology from a single `HTTP/2` value printed by a client tool: that value usually only reflects **the hop that tool is communicating with**.

## 12. Illustrative Reverse Proxy Configuration with Nginx

The following example is for learning purposes, assuming Nginx has a valid certificate/key and an internal app listening on `127.0.0.1:8080`. The configuration forwards `/api/` requests to the backend while **preserving the path**.

```nginx
upstream application_backend {
    server 127.0.0.1:8080;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;

    location /api/ {
        proxy_pass http://application_backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }
}
```

Reading the configuration along the journey:

1. The client sends HTTPS to `api.example.test`; **Nginx terminates TLS** at port `443`.
2. Requests with path `/api/products/42` match `location /api/`.
3. `proxy_pass http://application_backend` has no trailing URI component, so the request is forwarded to the backend with the matching path rather than automatically stripping `/api/`.
4. `Host` is set to the received host. `X-Forwarded-Proto` tells the backend the scheme on the public hop.
5. The example sets `X-Forwarded-For` to `$remote_addr` to pass the address of **Nginx's direct peer**; if another CDN or proxy sits in front, that could be the CDN's IP, **not the end user's IP**.
6. `proxy_connect_timeout` and `proxy_read_timeout` apply to upstream connect/read phases per Nginx's mechanics; they do not mean the entire request must finish in strictly 3 or 10 seconds.

In a real deployment, you must complete network/trust policies, handling of headers from upstream proxies, TLS from proxy to upstream if needed, authentication and authorization, size limits, logging, and upstream health monitoring. Do not take `X-Forwarded-*` headers from the Internet as trusted sources without normalization. The config above only illustrates reverse proxy roles and hops.

## 13. Practical Observation with curl

The `*.example.test` hostnames are illustrative names; to run in practice, replace them with an endpoint in your learning environment and a working forward proxy.

### 13.1. Observing Public Responses

```bash
# Show status, response headers, and body
curl --include https://api.example.test/v1/products/42

# Inspect connection negotiation and request/response exchange
curl --verbose https://api.example.test/v1/products/42

# See the redirect chain when a 3xx response occurs
curl --include --location https://api.example.test/old-path
```

`--verbose` shows extensive details about the connection hop seen by curl. It **does not automatically provide logs of every internal proxy**. Never share output containing `Authorization`, cookies, or user data.

### 13.2. Going Through an Explicit Forward Proxy

```bash
# Proxy 127.0.0.1:3128 is only an example address; a real running proxy is required
curl --verbose \
  --proxy http://127.0.0.1:3128 \
  http://shop.example.test/products/42

# For HTTPS, curl normally requests CONNECT to establish a tunnel
curl --verbose \
  --proxy http://127.0.0.1:3128 \
  https://api.example.test/v1/products/42
```

Notice the difference: with plain HTTP, the proxy can receive an absolute-form target; with HTTPS, the client typically sends `CONNECT` to the proxy and then performs TLS through the tunnel. If the proxy requires authentication, `407` may be received before the tunnel is established.

### 13.3. Inspecting Caching/Revalidation

```bash
# Normal request: pay attention to Cache-Control, ETag, Age, Vary
curl --include \
  --header 'Accept: application/json' \
  https://api.example.test/v1/products/42

# Suppose the previous response had ETag "product-42-v7"
curl --include \
  --header 'If-None-Match: "product-42-v7"' \
  https://api.example.test/v1/products/42
```

A `304` response to conditional `GET` means a stored representation can be reused; it does not mean "returned empty JSON." Some CDNs provide `X-Cache`, `CF-Cache-Status`, or proprietary headers to report cache HIT/MISS; these are **not universal standard headers across all proxies**, so check the provider's documentation or configuration.

### 13.4. Diagnosing Hop by Hop

When the client sees slow responses or `502`/`504`, trace sequentially:

1. **Client → edge:** DNS, destination IP, TLS, HTTP version, request ID, connect time, and wait time.
2. **Edge/gateway:** was the request received, cache HIT/MISS, which route was chosen, was upstream called, was the status generated by edge or received from upstream.
3. **Gateway → origin:** internal DNS/address, TLS if used, connection, upstream timeout, busy connections, health checks.
4. **Origin:** handler logs and traces, authentication, data queries, processing time, downstream errors.
5. **Response path:** status/headers emitted by origin, whether proxies transformed anything, whether caching, compression, or redirects applied.

Using a **consistent request ID/trace ID** across systems and logs from **trusted components** helps trace a request accurately. Relying solely on public response headers or a single browser log line is usually insufficient to pinpoint the failing party.

## 14. Common Misconceptions

- **"Proxies and reverse proxies are two different HTTP protocols."** No. Both are deployment roles for intermediaries; HTTP still has its methods, versions, and rules applied per hop.
- **"Getting status `200` means the origin just ran."** No. A CDN can return `200` from cache without calling the origin.
- **"HTTPS guarantees every hop down to the database is encrypted."** No. HTTPS protects its corresponding TLS endpoints; you must check where TLS terminates and how subsequent hops are secured.
- **"A proxy can always see HTTPS content."** No. A forward proxy using a standard CONNECT tunnel does not decrypt HTTP inside TLS; TLS inspection is a different model.
- **"`X-Forwarded-For` is always the user's real IP."** No. It can be a spoofed value or a chain across multiple proxies; trusted sources must be verified.
- **"`502` is definitely a bug at the origin."** No. The failure can be in connectivity, TLS, routing, an invalid response, or an upstream component.
- **"`504` means the client received no HTTP response."** No. `504` itself is a **gateway-generated HTTP response**; a client timing out before any response arrives is a different case.
- **"Redirects and proxy forwarding are the same operation."** No. A redirect returns a new address to the client; proxy forwarding contacts the upstream itself.
- **"HTTP/3 in the browser means HTTP/3 all the way to the origin."** No. Each hop can use a different HTTP version.
- **"Every network device traversed is an HTTP proxy."** No. Ordinary DNS resolvers, routers, switches, or NAT do not forward at the HTTP semantic layer.

## 15. Self-Check Questions

**Scenario 1.** The browser receives `200 OK` from the CDN, but the backend team sees no request in the origin logs. Is this definitely lost logging? Give one plausible explanation.

**Scenario 2.** An application uses a forward proxy to call `https://api.example.test/v1/orders`. When the proxy establishes a standard CONNECT tunnel, can it read the JSON in the `POST`? What condition changes the answer?

**Scenario 3.** A client receives `407 Proxy Authentication Required`; how should it be handled differently from `401 Unauthorized`?

**Scenario 4.** The gateway returns `504 Gateway Timeout`. Why can you not be certain the origin has not altered data yet? What must be kept in mind if retrying `POST`?

**Scenario 5.** The browser uses HTTP/3 while the backend API only supports HTTP/1.1. Must this fail? How can a reverse proxy solve it?

**Scenario 6.** The origin logs the client address using an arbitrary `X-Forwarded-For` value from the request. Why can this be a security issue?

### Reference Answers

1. Not necessarily lost logs. The CDN may have served a **cache HIT**, so the origin never received a new request.
2. With a standard CONNECT tunnel and end-to-end TLS, the proxy cannot read the JSON inside. If **TLS inspection/termination** is deployed with appropriate trust, the intermediary can read/inspect content.
3. `407` is authentication toward the **proxy** using proxy auth mechanisms; `401` belongs to the resource/origin, typically using the API's authentication scheme.
4. `504` indicates the gateway waited too long for upstream; the origin may still be processing or may have already executed the operation. `POST` can create duplicates; bounded timeouts/retries and an **idempotency key** or reconciliation are needed.
5. It does not have to fail. A reverse proxy can speak HTTP/3 with the browser and HTTP/1.1 with the backend; hops have separate connections and versions.
6. A client can set that header itself to **spoof an IP**, corrupting logs, bypassing rate limits, or subverting policies. Only trust info injected by trusted proxies after normalization.

---

**Remember:** Forward proxies primarily represent the client side; reverse proxies sit in front of resource-serving systems. An HTTP request can pass through many hops and be blocked, cached, or redirected before reaching the origin. At each hop, HTTP version, connections, and TLS may differ; requests/responses can also be transformed by intermediaries per protocol rules. When reading URLs, methods, status codes, headers, and bodies, always identify **which component received the request, which component generated the response, and whether an actual HTTP response exists**.
