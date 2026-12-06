# Forward proxy, reverse proxy, and the request path

When visiting a website or calling an API, we often imagine **a client sending an HTTP request directly to a server and receiving a response**. In practice, messages may pass through a corporate proxy, CDN, load balancer, reverse proxy, API gateway, or WAF. Each intermediate component (*HTTP intermediary*) can inspect, route, authenticate, cache, rate-limit, or transform messages — depending on its role and configuration.

Two concepts to distinguish first are **forward proxy** (acting on behalf of the client when accessing an origin) and **reverse proxy** (sitting in front of one or more origins to receive external requests). The difference is not just placement on a diagram: it affects **connection destination, request target, TLS, credentials, header handling, caching, errors, and trust**.

This lesson belongs to the **HTTP Intermediaries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, aiming to thoroughly understand the HTTP request–response journey across URL, method, status, headers, body, protocol versions, and connections; and to practice analyzing redirects, content negotiation, caching, and transport errors in client–server communication.

After this lesson, you will be able to:

- Explain forward proxy, reverse proxy, gateway, CDN, WAF, and load balancer based on **role** rather than just product names.
- Trace the path of a request/response across multiple **hops**, distinguishing the origin URL from the endpoint connected at each hop.
- Read HTTP/1.1 `absolute-form`, `origin-form`, and `authority-form` request-targets; understand `CONNECT` and HTTPS tunneling.
- Analyze reverse proxy **TLS termination**, upstream routing, `Host`/`:authority`, and forwarded information that must be verified.
- Distinguish **forwarding**, **redirect**, and **cache-generated responses**, without mistaking a network hop for a new HTTP request.
- Inspect `Via`, `Forwarded`, `X-Forwarded-*`, `Connection`, `Authorization`, `Proxy-Authorization`, `Content-Length`, and `Transfer-Encoding` fields.
- Diagnose `407`, `502`, `503`, `504`, wrong-variant caching, and intermediary-induced errors.
- Apply defenses against SSRF, open proxies, request smuggling, credential leaks, and client address spoofing.

## 1. Three path models: direct, forward proxy, reverse proxy

### 1.1. Client connects directly to the origin

~~~mermaid
flowchart LR
    C["Client / browser"] -->|"HTTPS request"| O["Origin server"]
    O -->|"HTTP response"| C
~~~

The client chooses a resource URL, resolves the host's network address, establishes the required connection, and exchanges HTTP with the origin or the endpoint providing that service. This model is the starting point for understanding methods, statuses, headers, and bodies.

However, even when the client *thinks* it is connecting to the website host, DNS configuration, a CDN, or infrastructure layers may cause an edge server to actually receive the connection. Therefore, the "origin address in the URL" and the "physical machine handling the request" are not necessarily identical.

### 1.2. Forward proxy stands on the client side

~~~mermaid
flowchart LR
    C["Client"] -->|"Connect to configured proxy"| F["Forward proxy"]
    F -->|"Request to origin"| O["Origin"]
    O -->|"Response"| F
    F -->|"Response to client"| C
~~~

A **forward proxy** receives a client's request to access a target server on the client's behalf. The client or its environment typically **knows and configures** the proxy, for example through OS settings, browser settings, HTTP client configuration, enterprise policy, or a discovery mechanism.

Common tasks: controlling outbound Internet connections, checking access policies, requiring proxy authentication, logging access, appropriate HTTP caching, and restricting destinations.

**Key distinction:** The origin is the destination **that the client wants to access**; the forward proxy is the **intermediate network endpoint that the client connects to** in order to reach that destination.

### 1.3. Reverse proxy stands in front of the origin

~~~mermaid
flowchart LR
    C["Browser / API client"] -->|"https://api.example"| R["Reverse proxy / ingress"]
    R -->|"Upstream A"| A["Application A"]
    R -->|"Upstream B"| B["Application B"]
    A --> R
    B --> R
    R -->|"Response"| C
~~~

A **reverse proxy** receives requests from clients as the public entry point of a service, then selects the appropriate **upstream** to serve them. The client typically **does not know** internal hostnames/ports or the number of backends and does not need to configure a proxy itself.

Common tasks: TLS termination, host/path-based routing, load balancing, WAF inspection, edge authentication, rate limiting, response compression, and caching.

**Key distinction:** The client thinks it is talking to `api.example`. The reverse proxy is the component **representing the origin on the request-receiving side**, even if there are multiple services behind it.

### 1.4. Quick comparison table

| Question | Forward proxy | Reverse proxy |
|---|---|---|
| Who usually deploys it? | Client side, organization managing clients or outbound network | Operator of the website/API |
| Does the client usually know the proxy address? | Yes, via configuration or discovery | Usually no; only knows the service domain |
| Entity represented | Client when accessing destination servers | Origin/backend when serving clients |
| Typical functions | Egress control, allowlist, proxy authentication, HTTP caching | Ingress routing, TLS termination, load balancing, WAF, caching |
| URL in client application | Still the **original resource** URL | Still the service's public URL |
| Can it require `407`? | Yes, when the proxy requires authentication | `407` has proxy authentication semantics; reverse proxies typically use service/client-specific auth mechanisms |
| Can it cache? | Yes, per HTTP policy | Yes, if configured as a cache/CDN |
| Can it handle HTTPS? | Commonly uses `CONNECT` to create a tunnel; delegated TLS inspection models also exist | Commonly terminates TLS at the edge or passes through to backend |
| Are all deployments identical? | No | No |

The term "proxy" reflects a **role in an interaction**, not a permanent label for a machine. A gateway can act as a reverse proxy toward external clients and simultaneously as an HTTP client when calling upstream; a system can traverse **both types**.

## 2. Requests and responses across multiple hops

Suppose an employee uses a browser on a corporate network to call a public API. The network requires a forward proxy; the API places a reverse proxy in front of the backend.

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant F as Forward proxy
    participant R as Reverse proxy
    participant O as Origin API
    C->>F: Connect HTTPS via CONNECT tunnel
    F->>R: TCP connection to api.example:443
    Note over C,R: TLS and HTTP between browser and reverse proxy through tunnel
    C->>R: GET /orders/7 (HTTP inside TLS)
    R->>O: GET /orders/7 over separate upstream
    O-->>R: 200 + JSON
    R-->>C: 200 + JSON (through tunnel)
~~~

The diagram intentionally **does not show the forward proxy reading the GET inside the tunnel**: when `CONNECT` establishes a tunnel and TLS is end-to-end from browser to reverse proxy, the forward proxy merely forwards the bytes of the TLS connection. It may know the tunnel destination and applicable network metadata, but **cannot inherently read TLS-protected HTTP headers/body**.

For plain HTTP without a tunnel, a forward proxy can receive and process HTTP messages directly:

~~~text
Request from client
    → HTTP/1.1 forward proxy receives absolute-form request target
    → proxy checks policy and selects origin
    → proxy creates/forwards HTTP request upstream
    → origin processes URL, method, headers, body
    → origin returns status and response
    → proxy may process/cache/forward response
    → client receives result
~~~

### 2.1. Distinguishing a "hop" from a "request"

An **HTTP hop** is a single message transfer between two HTTP peers, typically over a corresponding protocol connection. One logical request can be **forwarded** by proxies across multiple hops.

Do not confuse this with:

- **Redirect**: the server returns `3xx` with `Location`; the client decides to make a **new request** to a different URL.
- **Retry**: the client or an intermediary repeats an operation conditionally; if the request has side effects, idempotency must be considered.
- **Cache hit**: a proxy/cache satisfies the request **without calling the origin**.
- **Internal subrequest**: a gateway may call multiple services for business logic; not all are verbatim copies of the client request.

### 2.2. Who produces the status the client sees?

The response status may come from the origin **or an intermediary**:

| Observed result | Component that may produce it |
|---|---|
| `200 OK` with cached data | Cache/CDN returns a valid stored response |
| `302 Found` | Origin or gateway configured for redirection |
| `401 Unauthorized` | Origin or service authentication component |
| `407 Proxy Authentication Required` | Forward proxy requiring credentials |
| `429 Too Many Requests` | Gateway, rate limiter, or origin |
| `502 Bad Gateway` | Gateway/proxy received an invalid upstream response or corresponding error |
| `503 Service Unavailable` | Gateway or origin is currently unavailable |
| `504 Gateway Timeout` | Gateway/proxy did not receive an upstream response in time |

Therefore, **the status does not tell you with certainty which layer failed**. When debugging, inspect logs/traces at each hop and valid response fields rather than relying on a single "server error" label.

## 3. What happens when the client picks a URL

Suppose the client requests:

~~~text
https://api.example/v1/orders/7?view=detail
~~~

This URL provides scheme `https`, authority `api.example`, path `/v1/orders/7`, and query `view=detail`. However, the **network connection endpoint** depends on the path:

- Direct access or via a public reverse proxy: the client connects to the address of `api.example` (which DNS may point to a CDN/edge).
- Using an HTTP forward proxy: the client typically connects to the **configured proxy**, and the proxy handles the final destination.
- Using HTTPS through an HTTP forward proxy: the client may send `CONNECT api.example:443` to the proxy, then establish TLS and exchange HTTP through the tunnel.

**The resource URI does not change just because a forward proxy is present.** An HTTP client should not rewrite the request URI to `http://proxy.corp.example/...` to "visit a website through a proxy." Proxy configuration and resource URL are two independent concepts.

### 3.1. Where is DNS resolved?

Depending on the proxy type and protocol:

- With a direct connection, the client typically resolves the target host to pick an IP address.
- With an HTTP forward proxy, the client connects to the proxy's address; **the proxy may** resolve the target host address for the outbound request.
- With a `CONNECT` tunnel to host:port, the proxy typically establishes a connection to the destination based on the requested authority and proxy policy.
- With a reverse proxy, the client resolves the public domain to an edge address; the reverse proxy may resolve or select upstream via internal DNS/service discovery.

Do not conclude "the proxy always does DNS" or "the browser always does DNS for every destination" without identifying the architecture. Similarly, DNS pointing to a CDN does not mean the client is allowed to trust arbitrary `X-Forwarded-For` values.

### 3.2. TCP/QUIC connection, TLS, and HTTP are different layers

~~~text
Resource URL
    ↓
Path selection: direct / forward proxy / tunnel / edge
    ↓
Transport: TCP or QUIC depending on version and connection path
    ↓
TLS if HTTPS (TLS termination point per architecture)
    ↓
HTTP/1.1, HTTP/2, or HTTP/3
    ↓
Method + target + fields + content
    ↓
Application / cache / gateway
~~~

A gateway may receive HTTP/2 over TLS from the client, then call upstream HTTP/1.1 over a separate connection. Version translation **does not change the basic semantics of `GET`, `200`, or `Content-Type`**, but changes framing, connection management, and field block representation.

## 4. Forward proxy with HTTP/1.1: absolute-form and Host

When a client uses an **HTTP/1.1 forward proxy** to access an HTTP resource, it typically sends an **absolute-form request target**:

~~~http
GET http://news.example/articles/7?lang=vi HTTP/1.1
Host: news.example
Accept: text/html

~~~

Difference from a direct request:

~~~http
GET /articles/7?lang=vi HTTP/1.1
Host: news.example
Accept: text/html

~~~

In a request through a forward proxy, the request line contains an **absolute URI** so the proxy identifies the target resource. In a direct request to an origin, **origin-form** containing path and query is common.

### 4.1. Forward proxy must determine the target correctly

Suppose a client sends an intentionally conflicting message:

~~~http
GET http://api.example:8080/v1/items HTTP/1.1
Host: wrong.example

~~~

With an absolute-form request-target, the proxy must use the authority of the **absolute URI** to determine the target and regenerate an appropriate `Host` when forwarding, rather than trusting the conflicting `Host`. If the proxy forwards to the origin using origin-form, the result might be:

~~~http
GET /v1/items HTTP/1.1
Host: api.example:8080

~~~

**This is target/authority handling, not proof that `Host` is a hop-by-hop field.** A forward proxy must not apply string concatenation or drop every `Host` and leave the origin guessing the tenant.

### 4.2. Request-target forms to distinguish

| Form | HTTP/1.1 example | When used |
|---|---|---|
| **origin-form** | `GET /items?q=1 HTTP/1.1` | Normal request to origin |
| **absolute-form** | `GET http://api.example/items HTTP/1.1` | Client sends normal HTTP request to forward proxy |
| **authority-form** | `CONNECT api.example:443 HTTP/1.1` | Establishing a tunnel through a proxy |
| **asterisk-form** | `OPTIONS * HTTP/1.1` | OPTIONS applying to the server in general, per protocol rules |

Do not take `https://...` from a URL and put it into the request-target the same way for **every** connection type; HTTPS via a forward proxy commonly goes through `CONNECT`, after which HTTP runs **inside a TLS tunnel**.

### 4.3. HTTP method does not change by itself when forwarding

If a client calls `POST /payments`, passing through a forward proxy **does not** turn the method into `GET`. A proxy may reject per policy, but must not invent new business behavior by changing the method. The same applies to the request body, status, and fields with end-to-end semantics.

## 5. HTTPS through a forward proxy: CONNECT is not GET

To access an HTTPS origin through an **HTTP forward proxy**, a client typically requests tunnel creation:

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

If permitted, the proxy may return:

~~~http
HTTP/1.1 200 Connection Established

~~~

The snippet above only illustrates the handshake. After the headers of a successful CONNECT response, the connection switches to a **byte-forwarding tunnel**, rather than the proxy continuing to parse every byte as HTTP/1.1 response content. The client can establish TLS to `api.example` through the tunnel and send HTTP resource requests inside.

~~~text
Client                           Forward proxy                      HTTPS origin
  |--- CONNECT api.example:443 ------>|                                   |
  |<-- 200 Connection Established ----|                                   |
  |================================= TUNNEL ==============================|
  |--- TLS handshake through tunnel ------------------------------------->|
  |--- GET /v1/items over TLS ------------------------------------------->|
  |<-- HTTP response over TLS --------------------------------------------|
~~~

### 5.1. What does the proxy know and not know?

In a **standard CONNECT tunnel**, the proxy may know the **requested destination address/port**, connection addresses, and byte count/duration; however, if TLS is established between the client and the origin/edge, the proxy **cannot inherently read the TLS-encrypted HTTP content**.

An organization sometimes deploys authorized **TLS interception**: the proxy terminates TLS from the client and opens another TLS session to the origin. In that case it really can observe/inspect HTTP content, but that is a **different trust architecture** requiring appropriate policies, certificates, privacy controls, and consent/legal basis. Do not assume "using a forward proxy means the proxy sees the entire HTTPS body."

### 5.2. `CONNECT` is not a redirect or resource response

- `CONNECT` targets an **authority**, not a path like `/orders`.
- A `200` returned for CONNECT signals **successful tunnel establishment**, not the `200 OK` of a GET request inside TLS.
- If the proxy rejects or fails to establish the tunnel, the client has not received a response from the origin application.
- In HTTP/2/3, CONNECT is represented via dedicated **pseudo-headers and streams**; you cannot copy a raw HTTP/1.1 request line into the new field block.

### 5.3. Proxy Authentication: 407 differs from 401

A forward proxy may require authentication:

~~~http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

~~~

The client can supply credentials according to the scheme using `Proxy-Authorization`. This is **not** `Authorization` meant for the destination website.

| Component | Who communicates with whom? | Common fields |
|---|---|---|
| Proxy authentication | Client ↔ forward proxy | `407`, `Proxy-Authenticate`, `Proxy-Authorization` |
| Origin authentication | Client ↔ resource requiring auth | `401`, `WWW-Authenticate`, `Authorization` |

Never mix proxy credentials with origin Bearer tokens or cookies; those values have different trust scopes and intended recipients.

## 6. Reverse proxy: public URI, internal upstream, and TLS termination

In the architecture:

~~~mermaid
flowchart LR
    C["Client<br/>https://shop.example"] --> E["Reverse proxy / TLS edge"]
    E -->|"Route /api/*"| A["orders-service:8080"]
    E -->|"Route /assets/*"| B["static-service:8080"]
~~~

The client only accesses `https://shop.example`. The reverse proxy may:

1. Accept the HTTPS connection and handle certificate/TLS checks.
2. Read the request `Host`/`:authority`, path, method, and relevant fields.
3. Apply WAF, rate limiting, authentication, or caching.
4. Choose upstream `orders-service` or `static-service`.
5. Create/forward the request over a **new connection** to the upstream.
6. Receive the upstream response, potentially handling `Location`, cookies, compression, or caching.
7. Send an appropriate response back to the client.

### 6.1. TLS termination at the edge

~~~text
Client --HTTPS/TLS--> Reverse proxy --HTTP or HTTPS--> Backend
~~~

When a reverse proxy **terminates TLS**, the client's TLS session ends at the edge. The connection to the backend is a **separate connection**, which may be cleartext HTTP on a trusted network or HTTPS/mTLS if policy requires.

**HTTPS on the client side does not prove the upstream is encrypted.** For sensitive data, protect the reverse proxy ↔ backend leg as well and control credentials/logs, rather than treating an internal network as inherently safe.

### 6.2. SNI, Host, and :authority are distinct

| Information | Layer used | Meaning |
|---|---|---|
| TLS SNI (when present) | TLS handshake | Hostname hint the client wants to use to select the TLS certificate/context |
| HTTP/1.1 `Host` | HTTP request | Authority of the target resource per HTTP/1.1 rules |
| HTTP/2/3 `:authority` | HTTP field block | Authority of the request in newer protocol formats |
| Upstream host/port | Internal proxy routing | Actual address the proxy selects to connect to the backend |

These values **are related but do not have to be byte-identical**. A reverse proxy must validate valid hostname/authority, virtual host policy, and required TLS/origin consistency. Never take an arbitrary `Host` from the Internet to pick a tenant or build password reset links.

### 6.3. Path rewriting requires a clear contract

Client calls:

~~~http
GET /api/orders/7 HTTP/1.1
Host: shop.example
Accept: application/json

~~~

The reverse proxy may route internally as:

~~~http
GET /orders/7 HTTP/1.1
Host: orders.internal
Accept: application/json

~~~

This is an **example of a specific routing rule**: the proxy stripped the `/api` prefix and regenerated `Host` for the upstream. Not every reverse proxy does this. If the backend generates a redirect `Location: http://orders.internal/login` or cookie `Domain=orders.internal`, external clients may receive **invalid values or leaked internal information**. Public URLs, response metadata handling, and proxy trust must be designed consistently.

## 7. Headers through proxies: preserving semantics, handling scope

An intermediary does not simply copy bytes from socket A to socket B. It must distinguish:

- **Message semantics and representation metadata**: method, status, `Accept`, `Content-Type`, `Content-Encoding`, `ETag`, `Cache-Control`, etc.
- **Connection-specific fields**: `Connection`, `Keep-Alive`, `Upgrade`, HTTP/1.1-style `Transfer-Encoding`, and fields listed by `Connection`.
- **Authority/routing fields**: `Host`, `:authority`, request target, `Forwarded` depending on role.
- **Sensitive/auth fields**: `Authorization`, `Cookie`, `Proxy-Authorization`; requiring clear policy on who is allowed to receive them.

### 7.1. `Connection` and hop-by-hop fields in HTTP/1.1

Client → proxy:

~~~http
GET /reports HTTP/1.1
Host: api.example
Connection: X-Hop-Debug, keep-alive
X-Hop-Debug: edge-only
Accept: application/json

~~~

A request the proxy might forward:

~~~http
GET /reports HTTP/1.1
Host: api.example
Accept: application/json

~~~

The proxy must parse `Connection`, remove **every field nominated by name** (here `X-Hop-Debug`), and remove the received `Connection` header before forwarding. Known connection-specific fields must also be handled per hop. Do not copy connection A's options onto connection B.

**Field names are case-insensitive**: `Connection: x-hop-debug` still nominates `X-Hop-Debug`. However, never blindly lowercase the values of `Authorization` or `ETag`.

### 7.2. `Transfer-Encoding` and Content-Length must be handled per framing

An HTTP/1.1 response using chunked:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

~~~

This is a readable representation; on the wire proper CRLF syntax is required. When translating to HTTP/2, a proxy must not simply strip `Transfer-Encoding` and send the literal lines `5`, `0` as content. It must **dechunk**, then send the exact five bytes `hello` in H2 DATA frames.

If an HTTP/1.1 message contains both `Transfer-Encoding` and `Content-Length`, that is a dangerous sign capable of causing **request smuggling** if proxy and origin determine boundaries differently. A gateway should reject invalid/ambiguous cases or handle them under strict RFC rules; never arbitrarily pick one length.

### 7.3. `Content-Encoding` differs from `Transfer-Encoding`

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
~~~

`gzip` is a **representation content coding**; `chunked` is an **HTTP/1.1 transfer coding/framing**. A proxy may dechunk while keeping the gzip bytes intact, in which case `Content-Encoding: gzip` remains meaningful. If the proxy decompresses the content, it also needs to update metadata, length, and validators if needed.

### 7.4. HTTP/2 and HTTP/3 reject H1-style Connection headers

In HTTP/2/3:

- Field names are transmitted in **lowercase** and use pseudo-headers such as `:method`, `:scheme`, `:authority`, `:path`.
- `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, and HTTP/1.1-style connection-specific fields are **forbidden** in the field block.
- `TE` has a limited exception: requests may only use the value `trailers`.
- Bodies are transported via frames/streams, not `Transfer-Encoding: chunked`.

A gateway must reconstruct a valid message for the target protocol. That is why "a proxy just forwards all headers" is an insufficient model.

## 8. `Via`, `Forwarded`, and `X-Forwarded-*`: knowing whom you trust

### 8.1. Via: trace of HTTP intermediaries

A proxy may add or update:

~~~http
Via: 1.1 edge-proxy
~~~

`Via` has its own semantics to provide information about intermediaries in the HTTP chain, aiding diagnostics and loop detection. It is **not `Connection`** and is not automatically stripped at the next hop simply because it contains proxy info.

In practice, what is shown can be affected by configuration, topology changes, and security policy. **Do not use `Via` as sole authentication proof** of an intermediary's identity.

### 8.2. Forwarded: client and original request info declared by proxies

A trusted reverse proxy may emit:

~~~http
Forwarded: for=192.0.2.10;proto=https;host=shop.example
~~~

Or a system may use common conventions:

~~~http
X-Forwarded-For: 192.0.2.10
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example
~~~

These values **only carry meaning relative to a proxy chain and trust contract**. A client on the Internet can self-send:

~~~http
X-Forwarded-For: 127.0.0.1
~~~

That does not prove the real request originated from loopback. If a backend uses that value to "skip authentication because of localhost," there is serious risk.

### 8.3. Trust boundary model

~~~mermaid
flowchart LR
    U["Untrusted client"] --> E["Trusted edge<br/>strip/sanitize forwarded fields"]
    E --> G["Trusted gateway"]
    G --> A["Backend<br/>trust only configured proxies"]
~~~

A sound design:

1. **The edge distinguishes request sources**: external clients must not specify identity metadata trusted downstream.
2. **The edge strips or normalizes** untrusted forwarded fields before adding actually observed information.
3. **The backend only trusts metadata** from permitted proxy addresses/connections, with appropriate network controls or mTLS.
4. **Multi-proxy chains** have clear ordering and processing rules; do not arbitrarily pick the first or last element of `X-Forwarded-For`.
5. **Host/proto** are validated against the public origin to avoid open redirects and poisoned links.

### 8.4. Addresses in examples are illustrative

`192.0.2.10` is a documentation example address, **not a real user address**. Likewise, `api.example` and `orders.internal` in examples describe a hypothetical architecture, not endpoints to access.

## 9. Authentication and cookies with proxies

### 9.1. Authorization is for the origin, Proxy-Authorization is for the proxy

An API request:

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

A forward proxy needing its own authentication can use `Proxy-Authorization`. The two credentials **are not interchangeable**:

- `Authorization` serves HTTP authentication for the target resource.
- `Proxy-Authorization` serves authentication with the proxy receiving that hop.
- A forward proxy must not accidentally leak proxy credentials to the origin.
- A reverse proxy may validate tokens at the edge **if authorized**, but must ensure the backend does not trust a client-injected principal header.

### 9.2. Cookies are selected by resource URL and cookie policy

~~~http
GET /account HTTP/1.1
Host: shop.example
Cookie: sid=REDACTED

~~~

Browsers select cookies by domain/path/scheme/SameSite and active policy. They **do not by default send cookies of `shop.example` to internal host `orders.internal`** as a fresh cookie jar operation; the reverse proxy is responsible for preserving or handling forwarded request semantics per contract.

If an upstream returns:

~~~http
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The reverse proxy needs to check whether headers forwarded to the browser still fit the **public host/path/scheme**. Avoid leaking internal domains, and do not fold multiple `Set-Cookie` headers into a single comma-separated line.

### 9.3. TLS termination and accurate scheme

A backend may receive cleartext HTTP from a reverse proxy while the public URL is HTTPS. If the backend does not know the original request arrived over TLS at the edge, it might:

- Emit a redirect `Location: http://shop.example/login`, causing downgrade or loops.
- Misconfigure the `Secure` flag in cookies.
- Generate absolute URLs with the wrong scheme.

The solution is configuring the public base URL/HTTPS policy and **trusting `Forwarded: proto=https` or `X-Forwarded-Proto` only from authorized reverse proxies**. Do not let external clients supply that value to trick the application.

## 10. Are CDNs, caches, WAFs, and load balancers reverse proxies?

They can operate **as reverse proxies**, though the terms describe **different functions**.

| Component | Typical responsibility | Can act as HTTP intermediary? |
|---|---|---|
| Reverse proxy | Sits in front of backends, forwards/routes responses | Yes |
| HTTP-layer load balancer (L7) | Distributes requests across backends by host/path/health | Yes; usually a reverse proxy |
| Transport-layer load balancer (L4) | Distributes TCP/QUIC flows without necessarily parsing HTTP | Not necessarily an HTTP intermediary |
| CDN | Serves content close to users, caches, edge processing | Yes, often plays reverse proxy/cache role |
| WAF | Detects/blocks requests per security policy | May be integrated in a reverse proxy or separate service |
| API gateway | Routing, authentication, quotas, contract transformation | Usually an origin-side HTTP intermediary |
| Service mesh sidecar | Calls/forwards internal services, policies, and telemetry | Can be an HTTP proxy for both outbound/inbound directions |

A single system can combine multiple functions in **the same product or the same process**. Do not equate "CDN" with "caching is definitely enabled," or "load balancer" with "it always sees HTTP headers."

### 10.1. Cache hit and cache miss

~~~mermaid
flowchart TD
    A["Client GET /manual"] --> B{"Does CDN have a valid response?"}
    B -->|"Cache hit"| C["Serve matching cached copy"]
    B -->|"Miss / needs revalidation"| D["Forward to origin"]
    D --> E["Origin response"]
    E --> F["CDN applies cache policy"]
    F --> G["Return to client"]
    C --> G
~~~

Caches must check `Cache-Control`, `Vary`, `ETag`, `Age`, `Authorization`, and applicable rules. Not every proxy caches responses, and not every `200` can be shared across all users.

### 10.2. Content negotiation at the edge

Client:

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept-Encoding: gzip
Accept-Language: vi

~~~

The response may be:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Encoding: gzip
Content-Language: vi
Vary: Accept-Encoding, Accept-Language
Cache-Control: public, max-age=120
~~~

`Vary` tells caches which request fields the response depends on. If a CDN ignores `Accept-Encoding`, it might serve gzip to a client that does not accept gzip; if it ignores `Accept-Language`, it might serve Vietnamese/English versions to the wrong requester.

### 10.3. Authorization and personalized responses

Shared caches have special rules for responses to requests containing `Authorization`. For account data, applications typically set:

~~~http
Cache-Control: private, no-store
~~~

Do not design caching for `GET /account` around a client-declared custom header `X-User-ID`. Nor does `Vary: Cookie` replace authentication or safe cache policy. Prevent CDNs from serving one person's data to another.

### 10.4. WAF blocking a request before it reaches the origin

If an edge WAF returns `403 Forbidden` or a custom designed response, the origin **may never see the request at all**. When debugging:

- Check the request ID/trace at the edge.
- Identify which policy/rule rejected it.
- Do not assume "no origin log" means packet loss.
- Avoid returning raw internal rules or sensitive details to untrusted clients.

## 11. Forwarding differs from redirect, retry, and subrequest

### 11.1. Forwarding: proxy sends on behalf of client over a new hop

~~~text
Client GET /a → Reverse proxy → Origin GET /a
                          ← 200 ←
Client           ← 200 ←
~~~

The proxy can keep the logical method and target while building messages/framing for its own hop. The client still receives the response of the same HTTP interaction.

### 11.2. Redirect: server returns 3xx, client makes another request

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example/a
Content-Length: 0

~~~

If the client follows, it creates a **new request** to the URI in `Location` per redirect semantics. With `307`, the method is preserved when auto-following; that does not justify leaking `Authorization`, cookies, or a POST body to an untrusted origin.

| Aspect | Proxy forwarding | HTTP redirect |
|---|---|---|
| Who sends the next request? | Intermediary | Client/user agent (if following) |
| Does the client receive a 3xx status? | Not required | Yes, before the new request |
| URL shown on client | Can stay unchanged | Can change to Location |
| Credentials | Per forwarding policy and trust boundary | Must be re-evaluated for the new URI/origin |
| Caching | Proxy may serve from cache | Redirect responses can also be cached per rules |

### 11.3. Retry is not the same as proxy forwarding

Suppose a reverse proxy times out while sending `POST /payments` to the backend. If the proxy automatically re-POSTs, it could create a **duplicate transaction** if the backend already processed the first attempt and the response was lost.

Retrying must consider method/idempotency, processing state, deadlines, backoff, body replayability, and an idempotency key when supported by the API. **Never auto-retry every POST** solely because a `502`/`504` or network error occurred.

### 11.4. 202 is not an automatic redirect

An API gateway might return `202 Accepted` and a URI to check job progress:

~~~http
HTTP/1.1 202 Accepted
Location: /jobs/42
Content-Length: 0

~~~

That can be an **application contract for asynchronous work**; `202` does not automatically force clients to follow `Location` like `303`. When a backend is asynchronous, the client must know when and with which method to poll the status endpoint.

## 12. Error codes per hop: 400, 401, 407, 502, 503, 504

When a request traverses proxies, the same status can arise from different causes. The following table helps ask the right questions:

| Status / situation | Basic meaning | What to inspect |
|---|---|---|
| `400 Bad Request` | Request is syntactically malformed or cannot/will not be processed | Did edge or origin reject? Are headers, target, framing valid? |
| `401 Unauthorized` | Valid credentials required for origin/resource | `WWW-Authenticate`, token/cookie, authentication service |
| `403 Forbidden` | Server understood but refuses | WAF, authorization, block policy, account/tenant |
| `407 Proxy Authentication Required` | Forward proxy requires authentication | `Proxy-Authenticate`, proxy credentials, proxy config |
| `408 Request Timeout` | Server did not receive a complete request in time | Slow client send, framing, connection, deadline |
| `421 Misdirected Request` | Request cannot be handled by server on this connection per rules | Authority/origin, TLS, connection reuse, routing |
| `429 Too Many Requests` | Rate limited | Rate limiter at edge or origin? `Retry-After`, quota |
| `502 Bad Gateway` | Gateway/proxy received an invalid upstream response or encountered corresponding error | Upstream DNS, TLS, protocol mismatch, malformed response |
| `503 Service Unavailable` | Server temporarily unable to handle requests | Overload, maintenance, unavailable backend pool |
| `504 Gateway Timeout` | Gateway/proxy did not receive a timely upstream response | Timeout at which hop, upstream latency, networking |

`502` does not mean "the Java backend threw an exception" in every case; a reverse proxy can return `502` before the backend handles the request due to connection errors or invalid upstream responses. `504` states that the gateway did not receive an upstream response on time, not proof that the origin certainly never executed the operation.

### 12.1. A multi-hop diagnostic trace

Suppose:

~~~text
Client → CDN → gateway → orders-service
   |       |         |
   |       |         └─ upstream timeout
   |       └─ gateway returns 504
   └─ client sees 504
~~~

Accurate analysis:

1. The client received an HTTP `504` response, not necessarily a TCP/TLS failure.
2. The CDN may simply have forwarded the `504` response generated by the gateway.
3. The gateway must have logs/traces for the upstream target, deadline, connect timeout, and read timeout.
4. `orders-service` might not have received the request yet, might be mid-processing, or might have completed with a late response.
5. If the request is a non-idempotent POST, **do not assume retrying is safe**.

### 12.2. When 503 instead of 504?

`503` typically fits when a service is **unavailable** (e.g., overloaded or no healthy backends available). `504` typically fits when the gateway waited for an upstream and **did not receive a response within the deadline**. Which status a specific product chooses depends on configuration and actual cause, so read logs at the layer emitting the status.

## 13. Security at proxy boundaries

### 13.1. Open forward proxies and egress control

If a forward proxy lets anyone use it to reach any address without policy, it can become an **open proxy** abused to mask traffic sources, scan networks, or perform unauthorized actions.

Controls:

- Restrict which users/networks may use the proxy, applying authentication when needed.
- Use allowlists or egress policies covering scheme, port, host, and destination address.
- Block access to loopback, private/link-local addresses, and management endpoints unless permitted.
- Limit rate, total connections, byte volume, and duration.
- Log with credentials redacted, under clear retention and privacy policies.

### 13.2. SSRF through proxies or redirects

A backend accepting user-supplied URLs and having a forward proxy fetch them can be abused to reach internal systems. Even when the initial URL is an allowed host, a `302 Location: http://127.0.0.1/...` response can redirect the connection to a forbidden destination.

Defense requires checking **every redirect hop**, restricting scheme, port, resolved IP addresses after DNS resolution, and the actual connection destination to prevent DNS rebinding. Never check only the initial URL and trust subsequent URLs.

### 13.3. Host header injection and forwarded header spoofing

A request containing:

~~~http
GET /password-reset HTTP/1.1
Host: attacker.example
X-Forwarded-Host: attacker.example

~~~

If a reverse proxy/application uses these untrusted values to construct `Location` or password reset links, an attacker can manipulate the destination. Validate `Host`/`:authority` against valid public hosts, configure a public base URI, and only trust forwarded metadata supplied by trusted proxies.

### 13.4. HTTP request smuggling and proxy parsing

An HTTP/1.1 request with:

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100
~~~

has **conflicting framing**. If proxy and origin handle it differently, leftover bytes may be interpreted as another request. Hardening steps:

1. Use an RFC-compliant parser, rejecting ambiguous messages or duplicate/conflicting `Content-Length`.
2. Dechunk/reframe properly when translating between H1 and H2/H3.
3. Do not forward forbidden connection-specific fields.
4. Test the actual edge proxy–origin pair, especially when protocol downgrades occur.
5. Never assemble raw HTTP strings from user-supplied headers/bodies.

### 13.5. Credential leaks and logs

Do not log raw `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, or JWTs in access logs/tracing. `Via`, `Forwarded`, and request IDs aid debugging but should not contain excessive personally identifiable information. Because a proxy has broader visibility than a client, it needs **least privilege**, retention policies, and auditing.

### 13.6. Authentication layers must not contradict each other

Suppose a gateway validates a Bearer token and then adds:

~~~http
X-Authenticated-User: user-42
~~~

This is **an example of internal metadata**, not a standard HTTP field carrying self-proving identity. The backend may trust it only when the request comes from an authenticated gateway and the edge stripped client-supplied values. Never grant access solely because a header name sounds trustworthy.

## 14. Java 11+: configuring a forward proxy while keeping the resource URI intact

The following Java example only **constructs a client and request in memory**, without sending network connections. It demonstrates that an HTTP client has a target URL and an independent **ProxySelector**.

~~~java
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.util.List;
import java.util.Map;

public class ForwardProxyPathDemo {
    public static void main(String[] args) {
        // Both proxy and origin addresses are illustrative; no network call is made.
        ProxySelector proxySelector = ProxySelector.of(
            InetSocketAddress.createUnresolved("proxy.corp.example", 3128));

        HttpClient client = HttpClient.newBuilder()
            .proxy(proxySelector)
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        URI resource = URI.create(
            "https://api.example/v1/orders/7?view=detail");
        HttpRequest request = HttpRequest.newBuilder(resource)
            .header("Accept", "application/json")
            .GET()
            .build();

        // Application URI remains the target resource, not the proxy address.
        System.out.println("Resource URI: " + request.uri());
        System.out.println("Method: " + request.method());
        System.out.println("Accept: "
            + request.headers().firstValue("accept").orElse(""));

        // Only looks up proxy configuration for the URI; does NOT open a socket.
        List<Proxy> selected = client.proxy()
            .orElseThrow()
            .select(resource);
        for (Proxy proxy : selected) {
            System.out.println("Proxy type: " + proxy.type());
            System.out.println("Proxy address: " + proxy.address());
        }

        // Simulated headers of a response passing through an intermediary.
        HttpHeaders syntheticResponse = HttpHeaders.of(
            Map.of(
                "Via", List.of("1.1 edge-proxy"),
                "Content-Type", List.of("application/json"),
                "Cache-Control", List.of("private, no-store")
            ),
            (name, value) -> true
        );
        System.out.println("Via: "
            + syntheticResponse.firstValue("via").orElse("(missing)"));
    }
}
~~~

Key takeaways:

1. `resource` stays `https://api.example/...`. `ProxySelector` is **connection-path configuration**, not a change to the resource URL in application code.
2. `InetSocketAddress.createUnresolved(...)` avoids DNS resolution when creating the illustrative address. `client.proxy().orElseThrow().select(resource)` only demonstrates proxy selection from configuration; it does not prove a connection was established or the proxy is reachable.
3. For HTTPS through an HTTP forward proxy, the implementation generally must establish a **CONNECT tunnel**; the example does not show actual wire request bytes or the TLS handshake.
4. `HttpHeaders.of` only creates a simulated header collection, not proof that a real origin or proxy generated them.
5. Do not manually inject `Proxy-Authorization`, `Connection`, or `Host` without reading the API rules and library policies. Java `HttpClient` handles many protocol, framing, and authentication details according to configuration.
6. `followRedirects(NEVER)` is useful when you need to inspect `Location` yourself and avoid accidentally sending credentials to another destination; this example **does not follow redirects**.

### 14.1. A reverse proxy is not built with ProxySelector alone

`ProxySelector` addresses **the HTTP client side using a forward proxy**. It does not turn a Java application into a reverse proxy.

A reverse proxy needs an **inbound listener**, upstream routing, an HTTP parser/serializer or corresponding HTTP server/client framework, timeouts, hop-by-hop header handling, TLS controls, cache/auth/security policies, and response forwarding logic. Do not treat the example above as a complete reverse proxy implementation.

### 14.2. A Java client is not a browser

A Java HTTP client may not manage cookies like a browser unless configured with a `CookieHandler`. Nor does it enforce CORS like a browser. So when debugging "browser fails while Java succeeds," examine **CORS, cookie policy, credentials mode, TLS trust store, and proxy settings** before concluding the API is broken.

## 15. Hop-by-hop debugging workflow

An effective diagnostic approach is to draw the request path first, then inspect **both sides of each intermediary**.

### 15.1. Sketch a minimal path diagram

~~~text
Client/browser
  └─ outbound proxy?  -->  proxy.example:3128
                          └─ CONNECT tunnel?
  └─ public origin    -->  api.example:443
                          └─ CDN / reverse proxy / WAF?
                             └─ gateway
                                └─ upstream service
~~~

Do not guess real upstream addresses or ports without configuration or logs. In systems with multiple proxies, every component is not necessarily present on every request.

### 15.2. Data checklist to cross-reference

1. **Client URL and method:** scheme, host, path, query, GET/POST/PUT?
2. **Proxy config:** does the client use a forward proxy, use CONNECT for HTTPS, receive `407`?
3. **DNS/TLS:** which edge does the public name resolve to; do SNI/certificate/ALPN match?
4. **HTTP version at each hop:** H1/H2/H3; is protocol conversion happening?
5. **Authority/routing:** `Host`/`:authority`, request target, path rewrite, and selected upstream?
6. **Hop-by-hop fields:** were `Connection`/`Transfer-Encoding` processed and reconstructed properly?
7. **Forwarded metadata:** do `Forwarded`/`X-Forwarded-*` reflect a trusted proxy chain?
8. **Credentials/cookies:** are `Authorization`/`Proxy-Authorization`/`Cookie` scoped properly?
9. **Cache/content negotiation:** do `Vary`, `Cache-Control`, `Age`, `ETag`, and `Content-Encoding` match?
10. **Response status and source:** which hop produced 401, 407, 429, 502, 503, 504?
11. **Timeout/retry:** total deadline, connect/read timeout, retry count, idempotency?
12. **Logs/tracing:** is there a secret-redacted request ID/correlation ID consistent across hops?

### 15.3. Quick symptom table

| Symptom | First check | Notes |
|---|---|---|
| Client sees `407` | Forward proxy credentials/config | Do not confuse with origin 401 |
| Browser succeeds but CLI fails | Proxy config, TLS trust, cookie/CORS differences | Do not assume both clients take the same network path |
| CLI succeeds but browser hits CORS | CORS response, preflight, and credentials mode | CORS is enforced by browsers |
| `502` at ingress | Upstream DNS/TLS/protocol/response | Origin might not have received the request |
| `504` after POST | Upstream timeout and idempotency | Do not auto-retry POST |
| Redirect to internal host | `Location` and public base URL | Reverse proxy/backend built wrong URI |
| Cookie not stored or not sent | `Set-Cookie`, Secure/Domain/Path/SameSite | TLS termination and public scheme are involved |
| Cache returns wrong language | `Vary: Accept-Language` | Check cache key and variants |
| Cache returns unreadable gzip | `Content-Encoding`, `Accept-Encoding`, proxy transform | Distinguish content coding and transfer coding |
| HTTP/2 malformed header | `Connection`, `Keep-Alive`, `Transfer-Encoding` | Do not copy H1 fields into H2 |
| Backend thinks all requests come from localhost | `X-Forwarded-For`/trusted proxies | Never skip auth based on client-injected headers |
| Origin sees no request | Cache hit, WAF block, or routing error before origin | Check edge logs first |

## 16. Worked scenario exercises

### Exercise A — Classifying forward proxy and reverse proxy

**Scenario 1:** Employee machines configure `proxy.corp.example:3128` so all outbound Internet connections go through egress policy.

**Scenario 2:** Users only know `https://api.example`; the system accepts requests at the edge and selects one of three API backends.

**Solution:** Scenario 1 is a **forward proxy** representing the client side. Scenario 2 is a **reverse proxy** representing the origin side. An organization may use both along the same path.

### Exercise B — Absolute-form request target

~~~http
GET http://news.example/articles/3 HTTP/1.1
Host: news.example

~~~

**Question:** Why does the request line have an absolute URI?

**Solution:** This is **absolute-form**, used when an HTTP/1.1 client sends a regular request to a forward proxy. The proxy determines the target origin from that URI. When forwarding directly to the origin over HTTP/1.1, the request target can become `/articles/3`.

### Exercise C — Host conflicting with URI

~~~http
GET http://api.example:8080/items HTTP/1.1
Host: wrong.example

~~~

**Question:** Which authority should the forward proxy trust?

**Solution:** For an absolute-form request target, the proxy must use the authority from the absolute URI and regenerate `Host` when forwarding per HTTP/1.1 rules, preventing the conflicting `Host` from steering routing.

### Exercise D — CONNECT and HTTPS

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

**Question:** Can the forward proxy definitely read the JSON body of the subsequent HTTPS request?

**Solution:** No. With a standard CONNECT tunnel and TLS between client and destination, the proxy only forwards TLS bytes; it cannot inherently decrypt the HTTP content. Authorized TLS inspection is a separate architecture.

### Exercise E — Is CONNECT's 200 an API 200?

The forward proxy returns `HTTP/1.1 200 Connection Established`.

**Question:** Can you conclude that the `GET /orders/7` endpoint succeeded?

**Solution:** No. The `200` here confirms **the tunnel is established**, not the status of the HTTP GET subsequently run inside TLS.

### Exercise F — 407 or 401?

**Scenario:** The client lacks credentials to use the proxy and receives `407`; once past the proxy, the API returns `401`.

**Solution:** `407` is **proxy authentication** and leads to `Proxy-Authorization`. `401` is **origin/resource authentication**, involving `WWW-Authenticate`/`Authorization`. The two credential types have different scopes.

### Exercise G — Reverse proxy path rewrite

Client calls `GET https://shop.example/api/orders/7`; the reverse proxy forwards to the backend with path `/orders/7`.

**Question:** Will the browser automatically change its URL to `orders.internal`?

**Solution:** No. The proxy can rewrite the request on the upstream hop while the client still sees the public URL. Only if the client receives a redirect with `Location` and chooses to follow it will it create a new request to the specified URI.

### Exercise H — Is X-Forwarded-For trustworthy?

~~~http
X-Forwarded-For: 127.0.0.1
~~~

**Question:** Can the backend grant internal privileges based on this line?

**Solution:** No. External clients on the Internet can send the exact same header. Only trust information normalized by configured trusted proxies; authorization must be independent.

### Exercise I — Does a cache hit violate forwarding?

A CDN receives a GET and returns a valid cacheable response without calling the origin.

**Question:** Is this a bug because "proxies must forward every request"?

**Solution:** No. A cache can satisfy requests per HTTP Caching when freshness, `Vary`, authentication, and reuse rules are met. A **cache hit** is normal permitted intermediary behavior.

### Exercise J — Connection: close through a reverse proxy

The client sends `Connection: close` on an HTTP/1.1 connection to a reverse proxy.

**Question:** Must the proxy close every upstream persistent connection after the response?

**Solution:** No. `Connection: close` applies to the **client–proxy hop**. The proxy manages upstream connections independently and must handle connection-specific fields per hop.

### Exercise K — Translating chunked to HTTP/2

A gateway receives an HTTP/1.1 chunked body containing chunk `5` with `hello`, removes the `Transfer-Encoding` header, but leaves the chunk markers intact in H2.

**Solution:** Wrong. The gateway must **dechunk** and place the actual content bytes `hello` into H2 DATA frames; H2 does not use `Transfer-Encoding: chunked`.

### Exercise L — 502 and 504

**Scenario 1:** The gateway receives an invalid upstream HTTP response.

**Scenario 2:** The gateway does not receive an upstream response before its deadline.

**Solution:** `502 Bad Gateway` typically fits Scenario 1; `504 Gateway Timeout` typically fits Scenario 2. Check the layer producing the status and logs to confirm the exact cause.

### Exercise M — Timed-out POST

The reverse proxy sent `POST /payments` to the backend; the client sees `504`.

**Question:** Is it safe for the client to immediately re-POST?

**Solution:** Not by default. The backend may have processed the transaction while the response arrived late. Use a transaction/idempotency key, status lookup mechanism, and contract-defined retry limits/backoff.

### Exercise N — Redirect differs from proxy forwarding

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example/upload
Content-Length: 0

~~~

**Question:** Does this mean the reverse proxy forwarded the upload to another server and completed it?

**Solution:** No. The client **received a redirect**; if it follows, the client creates a new request. `307` preserves the method on follow, but does not authorize sending tokens/bodies to an untrusted destination.

### Exercise O — HTTPS termination and cookies

The client uses HTTPS to the edge, while the backend receives HTTP from the edge and generates `Set-Cookie` without `Secure`.

**Question:** Where should this be fixed?

**Solution:** Check the public scheme contract, application cookie policy, edge/proxy configuration, and trusted `Forwarded`/`X-Forwarded-Proto`. Do not let external clients assert the scheme; for sensitive sessions, set `Secure` appropriately and protect the upstream.

### Exercise P — Does a reverse proxy always cache?

**Question:** Must a reverse proxy that only handles routing and TLS termination, with no cache store, store responses?

**Solution:** No. **Reverse proxy** describes the role in front of backends; **caching** is an optional configured function. A CDN/caching reverse proxy may do both, but the two concepts are not synonymous.

### Exercise Q — HTTP proxy and L4 load balancer

**Question:** Must a TCP load balancer that does not read HTTP headers always add `Via` and strip `Connection`?

**Solution:** Not if it only forwards transport flows and **does not act as an HTTP intermediary**. HTTP forwarding obligations apply to components that actually process/forward HTTP messages. Determine the operating layer before expecting header processing.

## 17. Implementation checklist and references

### 17.1. For clients

1. Use the **resource URL** and configure the proxy separately; do not replace the target host with the proxy host in the application URI.
2. Distinguish HTTP over a forward proxy from an **HTTPS CONNECT tunnel**.
3. Identify whether `407` came from the proxy or `401` from the origin.
4. Do not blindly forward Bearer tokens/cookies when redirects cross origins.
5. Inspect status/framing/content coding before parsing the body or retrying.
6. Review proxy configuration, TLS trust store, cookie policy, CORS, and redirect handling in your specific HTTP library.

### 17.2. For reverse proxies/gateways

1. Validate `Host`/`:authority` and public domains, selecting upstreams from trusted configuration.
2. Define TLS termination points, protect upstreams, and secure original client metadata.
3. **Strip connection-specific headers** and reconstruct HTTP framing when forwarding or changing versions.
4. Never trust client-declared `X-Forwarded-*`; normalize them at a trusted edge.
5. Protect `Authorization`, `Proxy-Authorization`, `Cookie`, and `Set-Cookie`, and never log secrets.
6. Manage caching/`Vary`, compression, response transformations, and validators consistently.
7. Defend against open proxies, SSRF, malformed framing, and request smuggling.
8. Bound connect/read timeouts, retries, max redirects, request body size, and upstream concurrency.
9. Propagate correlation IDs across hops, but never use unauthenticated custom headers to grant access.

### 17.3. When debugging

1. **Draw the real path** first: client → forward proxy? → CDN/edge → gateway → origin.
2. **Find the first hop that diverges from expectations**: connection, TLS, routing, headers, content, or status.
3. **Inspect requests and responses on both sides of that hop** within authorized logs.
4. **Distinguish forwarding from redirects, retries, and cache hits** to avoid misdiagnosis.
5. **Verify using method, URL, status, and fields**, not just machine names or error text.

**Core takeaway:** A forward proxy acts on **behalf of the client** when accessing target servers; a reverse proxy acts on **behalf of the origin** when receiving public requests. Both can span multiple HTTP hops, yet each hop has its own connection, authority, framing, and trust boundary. To understand request–response behavior accurately, track **who receives the request, who creates the upstream request, who returns the response, and who is allowed to trust which data**.

### Normative sources and further reading

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): method/status/header semantics, proxies/gateways, target URI, CONNECT, authentication, and message forwarding.
- [RFC 9110 — Section 3.7: Intermediaries](https://www.rfc-editor.org/rfc/rfc9110.html#section-3.7): definitions of proxy, gateway, tunnel, and intermediary roles.
- [RFC 9110 — Section 7: Routing HTTP Messages](https://www.rfc-editor.org/rfc/rfc9110.html#section-7): target URI, authority, routing, message forwarding, and `Via`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): request-target forms, persistent connections, `Content-Length`, `Transfer-Encoding`, and framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): pseudo-headers, streams, connection-specific field restrictions, CONNECT.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP over QUIC, streams, field sections, and CONNECT.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): intermediary caches, `Cache-Control`, `Vary`, `Age`, validators, and shared caches.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): `Forwarded` syntax and proxy metadata.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html): example of extending CONNECT/streams beyond HTTP/1.1.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): URI, authority, and relative reference resolution.
