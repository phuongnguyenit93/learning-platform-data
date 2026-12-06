# Host, :authority, and target server information across intermediaries

A client calls `https://api.example/v1/orders/42`, yet the request may pass through a CDN, reverse proxy, API gateway, and several internal backends. Reading gateway logs, you see `Host: api.example`; on the backend, you see `Host: orders.internal`. Did the client reach the wrong website? Not necessarily. **The public address the client requested, the authority in the HTTP request, the TLS server name, and the actual upstream server connected to can all differ** because each hop has its own routing and contract.

To accurately trace an HTTP request–response journey, you must understand:

- **Target URI** of the resource the request operates on, consisting of scheme, authority, path, and query.
- **`Host`** in HTTP/1.1 and **`:authority`** in HTTP/2–HTTP/3 used to carry authority information for the request.
- **Actual connection endpoint** to which each side opens TCP/QUIC, which may be a proxy or a specific backend instance.
- **SNI**, TLS certificates, ALPN, routing, forwarded metadata, and distinct trust boundaries at each hop.

This lesson belongs to the **HTTP Intermediaries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module focuses on understanding the full request–response flow across URL, method, status code, headers, body, protocol version, and connection, as well as reading messages, caching, redirects, content negotiation, and transport errors. In this lesson, we use target server information as the unifying thread across those topics.

After completing this lesson, you will be able to:

1. Separate scheme, host, port, path, and query in a URI and distinguish **authority** from DNS/IP or upstream names.
2. Explain `Host` rules in HTTP/1.1, including missing/duplicate/invalid values and **absolute-form** via a forward proxy.
3. Read `:scheme`, `:authority`, and `:path` pseudo-headers in HTTP/2–HTTP/3, and know why HTTP/1.1 request lines are not copied into field blocks.
4. Analyze **origin-form**, **absolute-form**, **authority-form**, and **asterisk-form** request-targets.
5. Trace how proxies select destinations, translate `Host`/`:authority`, rewrite paths, and emit `Forwarded` metadata in a controlled manner.
6. Recognize differences among HTTP target authority, DNS address, TLS SNI, and certificate identity.
7. Prevent Host header injection, virtual-host confusion, request smuggling, open redirects, SSRF, and cross-tenant cache mixing.
8. Practice simulating routing in Java 11 **without making network connections**.

## 1. Five concepts often lumped together as "host"

An illustrative URI:

~~~text
https://api.example:8443/v1/orders/42?view=summary
└─┬─┘   └─────┬────────┘└────┬──────┘└─────┬────┘
scheme    authority        path          query
          ├─ host: api.example
          └─ port: 8443
~~~

When analyzing requests through proxies, never use a single `host` variable for everything:

| Concept | What does it describe? | Example |
|---|---|---|
| **URI host** | The host component inside the target URI's authority | `api.example` |
| **Target authority** | Authority information of the target URI, typically host plus port if present | `api.example:8443` |
| **HTTP `Host`/`:authority`** | How authority information is carried inside an HTTP message for its protocol version | `Host: api.example:8443` |
| **TLS SNI/identity** | Hint name in the TLS handshake and server identity to verify | SNI `api.example`; cert matching `api.example` |
| **Connection peer/upstream endpoint** | Socket/QUIC endpoint address the current hop connects to | Edge IP, `orders.internal:8443`, or a specific pod |

They are often related, yet **are not synonymous and must not automatically be assumed equal**. For instance, DNS may resolve `api.example` to a CDN address; the CDN then connects to `orders.internal`. The URI the browser sees remains `https://api.example/...`.

### 1.1. Authority is not path

These two URIs share the **same authority** yet denote **different resources**:

~~~text
https://api.example/orders
https://api.example/users
~~~

These two URIs share the **same path** yet denote **different authorities**:

~~~text
https://tenant-a.example/profile
https://tenant-b.example/profile
~~~

Do not treat requests to two different tenants as the same target just because their paths match. Routing and caching must evaluate the full target URI per HTTP semantics, not just a path string.

### 1.2. Scheme affects origin and default port

Normally `http://api.example/` and `https://api.example/` are **two distinct origins**, even with the same hostname. Default ports are tied to schemes (typically 80 for `http` and 443 for `https`). Omitting or explicitly writing the default port in a URI must be canonicalized per URI/origin rules rather than manual string concatenation.

Do not treat `api.example:8080` and `api.example:8443` as the same authority just because the host matches. Ports can determine virtual hosts, services, TLS endpoints, and access policies.

## 2. HTTP/1.1 Host: mandatory authority on requests

A typical HTTP/1.1 request:

~~~http
GET /v1/orders/42?view=summary HTTP/1.1
Host: api.example
Accept: application/json

~~~

The HTTP/1.1 start-line here holds the method and **origin-form request-target**; the `GET /v1/orders...` line itself has no hostname. `Host` supplies the authority information needed for the server to identify the target host, enabling virtual hosting and routing.

### 2.1. Key rules

- An HTTP/1.1 client **must generate `Host`** in requests, even when the request-target is in absolute-form.
- A server must return `400 Bad Request` for HTTP/1.1 requests **missing `Host`**, having **more than one `Host` field line**, or carrying an invalid `Host` value.
- `Host` is not a free-form custom header: it carries host and port per authority syntax, never path or query.
- **Field names are case-insensitive**: `Host` and `host` refer to the same field name, so differing capitalization cannot create two distinct authorities.
- Ports, IPv6 literals, hostnames, and URI syntax must be parsed accurately; do not rely on naive `:` string splitting for all cases.

These two requests illustrate errors:

~~~http
GET /items HTTP/1.1
Accept: application/json

~~~

~~~http
GET /items HTTP/1.1
Host: api.example
host: admin.example

~~~

The first request **is missing `Host`**. The second contains **two `Host` field lines** regardless of case, so you must not arbitrarily pick the first or last value.

### 2.2. Host must align with the target URI

~~~http
GET /items HTTP/1.1
Host: api.example:8443

~~~

When a server receives a request directly and knows the connection/scheme, it can combine request-target and authority per routing rules to identify the target resource. Still, it must verify that the authority **belongs to the set of origins the server is configured to serve**, rather than accepting arbitrary Internet hosts as valid internal requests.

### 2.3. Host must not carry path or scheme

Illustrative values:

| Field value | Assessment |
|---|---|
| `Host: api.example` | Standard valid host form |
| `Host: api.example:8443` | Host and port form |
| `Host: [2001:db8::1]:8443` | IPv6 literal in square brackets plus port |
| `Host: https://api.example` | **Invalid purpose/syntax**: this is a URL with scheme, not a Host value |
| `Host: api.example/orders` | **Invalid**: Host must not carry a path |
| `Host: api.example?x=1` | **Invalid**: query does not belong in Host |

`2001:db8::1` is a documentation IPv6 address, not a real application server. With IPv6 and ports, **square brackets are significant**, so `split(":")` is not valid authority parsing.

## 3. Four request-target forms in HTTP/1.1

In HTTP/1.1, a request-target is not always a path string. There are four distinct forms with different purposes:

| Form | Example | Typical use case |
|---|---|---|
| **origin-form** | `GET /orders/42?view=full HTTP/1.1` | Regular request to an origin |
| **absolute-form** | `GET http://api.example/orders HTTP/1.1` | Regular HTTP request sent through a forward proxy |
| **authority-form** | `CONNECT api.example:443 HTTP/1.1` | Asking a proxy to establish a tunnel to an authority |
| **asterisk-form** | `OPTIONS * HTTP/1.1` | OPTIONS applying to the server in general |

Seeing `api.example` in the request line **is not enough** to classify a request as absolute-form: `CONNECT api.example:443` uses authority-form and has tunnel semantics completely different from `GET http://api.example/...`.

### 3.1. Origin-form

~~~http
GET /products?page=2 HTTP/1.1
Host: shop.example
Accept: application/json

~~~

The server combines `Host` with scheme and request-target to resolve the destination. Query `page=2` sits inside the request-target, **not inside `Host`**.

### 3.2. Absolute-form when talking to a forward proxy

~~~http
GET http://api.example:8080/v1/items HTTP/1.1
Host: api.example:8080
Accept: application/json

~~~

The client **connects to the configured forward proxy**, while the URI in the request line identifies the **origin the client wants to access**. The forward proxy parses the absolute URI and chooses the appropriate destination connection.

This is the distinction between **the socket address open to the proxy** and **the target resource inside the HTTP request**.

### 3.3. Authority-form with CONNECT

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

The client asks the proxy to open a tunnel to the specified authority. Once `CONNECT` is accepted and the successful response headers finish, subsequent bytes belong to the **tunnel**, typically carrying TLS to the origin.

`CONNECT` carries no path such as `/v1/orders`, and `200 Connection Established` for the tunnel **is not** the `200 OK` of an API request running inside the tunnel.

### 3.4. Asterisk-form with OPTIONS

~~~http
OPTIONS * HTTP/1.1
Host: api.example

~~~

`*` here means the request applies to the server in general per OPTIONS semantics. It is **not a wildcard host** or syntax asking every backend to run OPTIONS.

## 4. Forward proxy: the absolute URI governs the authority

The most important case when inspecting `Host` through a proxy is an **absolute-form** HTTP/1.1 request. Consider an intentionally conflicting message:

~~~http
GET http://catalog.example:8080/items HTTP/1.1
Host: attacker.example
Accept: application/json

~~~

In this case, **the forward proxy must determine the target from the absolute request-target**, ignoring the conflicting `Host`. When forwarding to the origin, it must regenerate `Host` from the authority in the received absolute URI.

An upstream request might be:

~~~http
GET /items HTTP/1.1
Host: catalog.example:8080
Accept: application/json

~~~

This is a core HTTP/1.1 proxy forwarding rule designed to prevent attackers from tricking routing with two conflicting authority sources.

### 4.1. Choosing an IP is not choosing Host

The proxy may resolve `catalog.example` to one or more IPs, then use a connection pool to a specific endpoint. Even so, **the logical HTTP target remains `catalog.example:8080`**. An IP identifies only the network connection used; multiple virtual hosts can share an IP, and one host can map to multiple IPs.

### 4.2. Clients must not rewrite the resource URL into a proxy URL

The client application wants to call:

~~~text
http://catalog.example/items
~~~

Configured proxy:

~~~text
proxy.corp.example:3128
~~~

Do not change the application URI to `http://proxy.corp.example/items`. Instead, the HTTP client manages **proxy selection** separately and formats the request-target per protocol/proxy rules. Mixing up the two addresses easily leads to DNS errors, wrong Host, wrong certificates, and credentials sent to unintended destinations.

### 4.3. HTTPS through a forward proxy normally uses CONNECT

For HTTPS, an ordinary HTTP forward proxy receives:

~~~http
CONNECT catalog.example:443 HTTP/1.1
Host: catalog.example:443

~~~

Then the client negotiates TLS through the tunnel and sends HTTP requests inside; the proxy **cannot inherently see `Host`/`:authority` of the encrypted HTTP** in a standard tunnel. Authorized TLS inspection is a different model with its own TLS termination point and must be analyzed under that trust boundary.

## 5. HTTP/2: `:authority`, `:scheme`, and `:path`

HTTP/2 does not use a text request line like HTTP/1.1. A normal H2 request is represented using **pseudo-header fields**:

~~~text
:method: GET
:scheme: https
:authority: api.example:8443
:path: /v1/orders/42?view=summary
accept: application/json
~~~

This is a **logical representation** of the field block for study purposes, **not HTTP/2 wire bytes**. On the wire, H2 uses binary framing and field block encoding.

### 5.1. Role of each pseudo-header

| Pseudo-header | Meaning |
|---|---|
| `:method` | HTTP method, e.g. `GET`/`POST` |
| `:scheme` | Target URI scheme, e.g. `https` |
| `:authority` | Target URI authority, e.g. `api.example:8443` |
| `:path` | Target URI path and query, e.g. `/v1/orders?x=1` |
| `:status` | Status in an HTTP/2/3 **response**, never a request |

Pseudo-headers **are not custom fields** you can invent freely: their names, ordering, and usage rules are defined by the protocol. For instance, `:hostname` is not a valid substitute for `:authority`.

### 5.2. When is Host used in H2?

HTTP/2 imposes strict rules on the format and consistency of authority information. **Clients creating new requests should use `:authority` to convey authority** per HTTP/2 rules; `Host` carries HTTP/1.1 legacy semantics and should not be arbitrarily added as a "second authority."

If an H2 request includes both `:authority` and a `host` field, the two values **must not conflict** under the protocol's rules. A gateway must never accept two different targets and let routing use one while authentication uses the other. When translating H2 → H1, the gateway must **generate a valid `Host` from the resolved target URI**.

### 5.3. HTTP/2 does not use Connection to describe authority

HTTP/1.1 connection-oriented fields like `Connection`, `Keep-Alive`, `Proxy-Connection`, and `Transfer-Encoding` are forbidden in HTTP/2. Do not write:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /items
connection: keep-alive
~~~

This is an **invalid H2 message**. Authority is part of request semantics, whereas HTTP/2 connection keep-alive/closing policies belong to dedicated stream/frame/transport mechanisms.

### 5.4. CONNECT in HTTP/2 differs from GET

A basic CONNECT in HTTP/2 uses `:method: CONNECT` and `:authority` with tunnel semantics; other pseudo-headers follow CONNECT rules rather than mechanically requiring the same `:scheme`/`:path` set as a normal GET request.

~~~text
:method: CONNECT
:authority: api.example:443
~~~

This illustrates **standard CONNECT**, not extended CONNECT for WebSockets or other protocol extensions. Extended CONNECT specifications can use extra pseudo-headers with corresponding support conditions. Do not assume every CONNECT uses the exact same header set.

## 6. HTTP/3: same authority semantics, different transport

HTTP/3 also represents HTTP requests with pseudo-headers and field sections, yet runs over **QUIC** instead of HTTP/2 over TCP. Logical example:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /catalog?page=2
accept-language: vi
~~~

What stays the same:

- `:authority` represents the target URI authority.
- Field names in HTTP/2/3 are transmitted in **lowercase**.
- HTTP/1.1-style connection-specific fields must not be copied into H3.
- Gateways must handle `:scheme`, `:authority`, and `:path` consistently before routing.

What differs:

- HTTP/3 uses **QUIC streams** and field sections rather than TCP-based H2 frames.
- TLS 1.3 is integrated into QUIC security/handshakes.
- A request can enter an H3 public edge and continue over H2/H1 upstream; **origins are not required to support H3**.

### 6.1. One request with three representations through a gateway

~~~mermaid
flowchart LR
    C["Browser: HTTP/3"] -->|"GET + :authority api.example"| E["CDN"]
    E -->|"HTTP/2 :authority api.example"| G["Gateway"]
    G -->|"HTTP/1.1 Host orders.internal"| O["Orders service"]
~~~

This is **one logical request across multiple hops**, not three URLs typed by the user. A gateway may replace the **upstream target authority** when calling an internal service, while preserving/preventing leaks of **public target identity** per the application contract.

## 7. From request line/field block to the full target URI

When debugging, instead of only asking "What is Host?", determine the **target URI** of the request that the intermediary is permitted to handle.

### 7.1. HTTP/1.1 origin-form

~~~http
GET /v1/orders/42?view=summary HTTP/1.1
Host: api.example

~~~

In the context of an origin **HTTPS** connection and valid `Host: api.example`, the logical target URI is:

~~~text
https://api.example/v1/orders/42?view=summary
~~~

That does not mean you can infer scheme from `Host` **alone**: `Host` does not encode scheme. Scheme comes from the connection, protocol, and corresponding target URI reconstruction rules.

### 7.2. HTTP/1.1 absolute-form

~~~http
GET http://api.example:8080/v1/items HTTP/1.1
Host: wrong.example

~~~

When a proxy receives absolute-form, the target URI is the URI **directly inside the request-target**; the proxy must not let `wrong.example` override that URI's authority.

### 7.3. HTTP/2/3

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /v1/items?limit=10
~~~

The pseudo-headers specify the logical target URI:

~~~text
https://api.example/v1/items?limit=10
~~~

Yet `:authority` is still **not** the IP address the QUIC/TCP connection dials; DNS, proxy routing, and CDN/service discovery resolve the network endpoint.

### 7.4. CONNECT is an exception in target meaning

`CONNECT api.example:443` or an equivalent H2/H3 CONNECT specifies the **authority of a tunnel endpoint**, not an automatic `GET https://api.example/`. Once the tunnel is established, the protocol running inside may send requests to different targets per tunnel capabilities and policy. Never append `/` and call it a CONNECT resource request.

## 8. Reverse proxy: public Host and upstream Host may differ

Architecture:

~~~mermaid
flowchart LR
    C["Client"] -->|"https://api.example/v1/orders/42"| E["Reverse proxy"]
    E -->|"http://orders.internal:8080/orders/42"| O["Orders backend"]
    O --> E
    E --> C
~~~

The two concrete requests can be shown as:

**Hop A — client → reverse proxy:**

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Accept: application/json

~~~

**Hop B — reverse proxy → backend (an illustrative configuration):**

~~~http
GET /orders/42 HTTP/1.1
Host: orders.internal:8080
Accept: application/json

~~~

The proxy performed two contract-driven transformations:

1. **Path rewrite:** stripped prefix `/v1` before calling the backend.
2. **Target authority/upstream:** selected `orders.internal:8080` as the authority for the backend request and connected to a matching endpoint.

The client **does not** know or need to know `orders.internal`. This behavior is not an HTTP error; it is intentional reverse proxy design.

### 8.1. Two common Host strategies

| Strategy | Upstream Host | When appropriate |
|---|---|---|
| **Preserve public authority** | `Host: api.example` | Backend is designed to serve the public virtual host and routes by public host |
| **Use upstream authority** | `Host: orders.internal:8080` | Backend routes by internal service host; proxy conveys public origin via another trusted mechanism if needed |

Both appear in valid systems. There is no rule that "reverse proxies **always** preserve `Host`" or "reverse proxies **always** replace `Host`." What must hold is that **the outbound hop's target URI aligns with routing, TLS, and security policies**, while features depending on the public URL do not break.

### 8.2. HTTP Host does not prove the backend received a direct client connection

The backend seeing `Host: api.example` does not prove the client **connected directly** to the backend. A reverse proxy may have preserved the public Host while the backend's TCP peer is the gateway's IP.

Conversely, the backend seeing `Host: orders.internal` does not mean the browser visited an internal URL. Cross-check **upstream URL**, `Forwarded`, traces, and proxy configuration.

### 8.3. Do not blindly copy Host when the target has changed

A proxy forwarding to a new upstream endpoint must explicitly know which authority the backend serves. Keeping `Host: api.example` when the backend only accepts `orders.internal` can yield `404`/`421`/`400` or misrouting. Changing `Host` when the backend needs the public host for links can emit internal redirects.

This is an **end-to-end architectural contract problem**, unfixable by a generic string-copy rule.

## 9. SNI, TLS certificate, DNS, and ALPN: destination info at each layer

Example diagram:

~~~text
Browser
   DNS api.example → edge address
   TLS A: SNI api.example, certificate matching public origin
   HTTP/2: :authority api.example
       ↓
   Edge / gateway
       DNS/service discovery orders.internal → backend address
       TLS B: SNI orders.internal, certificate matching upstream identity
       HTTP/1.1: Host orders.internal
       ↓
   Orders backend
~~~

**DNS, TLS, and HTTP answer different questions.**

### 9.1. DNS answers "which address do I connect to?"

DNS typically resolves a hostname to network addresses. One host may have many IPs; one IP may serve many names. A DNS result **does not prove** the hostname in `Host` is authorized or that the server's certificate is valid.

In proxied setups, DNS may be performed **by the proxy** or **by the client**, depending on architecture. Never assume that because a browser knows `api.example`, it must connect straight to the origin IP.

### 9.2. TLS SNI answers "which TLS server name is hinted?"

SNI is part of the TLS handshake when used, helping the receiver select a TLS context/certificate. It holds no HTTP path and **is not credentials**. The SNI name can differ from `Host`/`:authority` in valid or misconfigured scenarios; the server must still validate the **actual request authority** per origin policy.

### 9.3. TLS certificate identifies the TLS endpoint

The client verifies the TLS termination endpoint's certificate against the allowed host/identity, chain, and trust policy. When a proxy terminates TLS:

- The browser verifies the **edge** for the public origin.
- The edge initiates upstream TLS and verifies the **backend** against the configured upstream identity.
- The two hops have **two independent TLS sessions**; public and backend certificates do not have to share the same names.

Never disable hostname verification just because an upstream uses a different host from the public Host. Fix the certificate SAN, service identity, or endpoint hostname configuration instead.

### 9.4. ALPN answers "which protocol do we speak on this connection?"

ALPN during the TLS handshake can negotiate `h2` or `http/1.1`. A gateway can accept H2 externally and speak H1 internally. **Hop A's ALPN does not dictate hop B's HTTP version.**

HTTP/3 runs over QUIC with integrated TLS 1.3. It is not "HTTP/2 over TCP with a bumped version number," and a gateway receiving H3 can still translate to H2/H1 upstream.

### 9.5. `421 Misdirected Request` and connection coalescing

With HTTP/2, a client may reuse one TLS connection across multiple origins under **permitted conditions**. If the server is not configured or authorized to serve the requested origin on that connection, `421 Misdirected Request` can be returned.

When seeing `421`, inspect **`:authority`, certificate/TLS, connection reuse, and virtual-host routing**, rather than assuming DNS is always broken.

## 10. `Forwarded` and `X-Forwarded-Host`: describing the public origin across proxies

When a reverse proxy replaces `Host` with an upstream name, the backend may still need the **public host/scheme** to generate redirects, absolute URLs, or cookies. One mechanism is the standard `Forwarded` field:

~~~http
Forwarded: for=192.0.2.10;proto=https;host=api.example
~~~

Or common conventions:

~~~http
X-Forwarded-Host: api.example
X-Forwarded-Proto: https
X-Forwarded-For: 192.0.2.10
~~~

`192.0.2.10` is a documentation example address. These fields can describe the original request as observed by proxies, yet **are not self-authenticating**.

### 10.1. Forwarded is not a default replacement for Host

`Host`/`:authority` helps identify the target URI of the **current request**. `Forwarded` reports one or more attributes declared by proxies about the request as it traversed intermediaries. They have **different semantics and trust boundaries**.

If a backend receives:

~~~http
GET /orders/42 HTTP/1.1
Host: orders.internal
Forwarded: proto=https;host=api.example

~~~

then the current request targets upstream authority `orders.internal`, while `Forwarded` may indicate the prior public origin per proxy policy.

**Never let client-supplied `Forwarded` values override Host/routing or build sensitive links.**

### 10.2. Spoofing attacks

An Internet client can send:

~~~http
GET /reset-password HTTP/1.1
Host: api.example
X-Forwarded-Host: attacker.example
X-Forwarded-Proto: http

~~~

If the edge fails to strip/normalize these fields and the backend trusts them, the backend may produce:

~~~http
Location: http://attacker.example/reset-password
~~~

That is a **trust-boundary flaw capable of causing open redirects or link poisoning**, not an HTTP requirement.

### 10.3. Proxy trust policies should be explicit

1. **The external-facing edge** must distinguish client-injected metadata from metadata it directly observes/verifies.
2. The edge **strips or normalizes** untrusted `Forwarded` and `X-Forwarded-*` before passing source information.
3. The backend trusts metadata only when the hop arrives from an **allowlisted trusted proxy** over an appropriately protected channel.
4. Across multiple proxies, define the algorithm for processing **element chains**; never blindly grab the first or last entry as client IP or public host.
5. For login/password-reset/payment flows, prefer a **configured/allowlisted public base URL** rather than concatenating arbitrary Host/Forwarded values.

### 10.4. `Via` is a different field

~~~http
Via: 1.1 edge-proxy
~~~

`Via` records HTTP intermediaries participating in forwarding per HTTP rules. It is **not** `Connection`, nor does it authenticate proxy identity; never grant privileges based on a self-declared `Via` value.

## 11. Host- and path-based routing at an API gateway

A gateway typically uses **both authority and path**, not just a single field:

| Public authority | Path rule | Upstream pool |
|---|---|---|
| `api.example` | `/v1/orders` and sub-segments | `orders-service` |
| `api.example` | `/v1/users` and sub-segments | `users-service` |
| `admin.example` | `/dashboard` and sub-segments | `admin-service` |
| `static.example` | `/assets` and sub-segments | `static-service` |
| Unauthorized authority | Any | **Reject** |

### 11.1. Host validation before routing

~~~mermaid
flowchart TD
    A["HTTP request"] --> B{"Valid and served authority?"}
    B -->|"No"| X["Reject / error"]
    B -->|"Yes"| C{"Matching path rule?"}
    C -->|"No"| Y["404 or intentional fallback"]
    C -->|"Yes"| D["Auth / quota / cache policies"]
    D --> E["Upstream pool"]
    E --> F["Backend instance"]
~~~

This is an illustrative pipeline; concrete policy ordering depends on the product. What matters is that **clients must never reach a privileged backend simply by sending an arbitrary Host or path** before authority validation and authorization run.

### 11.2. Exact host, wildcard, and default

A system might define routes:

~~~text
api.example              → public API
admin.example            → admin application
*.tenant.example         → tenant router
unknown host             → reject
~~~

There is no guarantee all products prioritize exact/wildcard/default in the same default order. Define and test precedence explicitly to prevent wildcards from spilling onto sensitive hosts.

### 11.3. Path matching must be consistent

If a prefix route is `/api` on **segment boundaries**, `/api` and `/api/users` match; `/apis` and `/api-v2` do not. A raw `startsWith("/api")` will match incorrectly.

Forms such as `/api/../admin`, `/api/%2e%2e/admin`, and `/api%2Fadmin` must follow a **consistent URI canonicalization policy** across gateway and backend. Never authorize on the raw path while the backend normalizes differently.

### 11.4. Routing does not equal authorization

`Host: admin.example` and path `/dashboard` do not prove the caller is an admin. Gateway/backend must still authenticate the principal and check roles/scopes/tenant and resource permissions. Client-sent `Forwarded: host=admin.example` is **even less** proof of authorization.

## 12. Absolute URLs, Location, and redirects behind a reverse proxy

A backend configured with `orders.internal` may return:

~~~http
HTTP/1.1 201 Created
Location: http://orders.internal/orders/42
Content-Length: 0

~~~

If the gateway forwards `Location` verbatim, external clients receive an unreachable hostname or internal network exposure. Public URLs should be generated per the **API contract**:

~~~http
HTTP/1.1 201 Created
Location: https://api.example/v1/orders/42
Content-Length: 0

~~~

### 12.1. `201 Created` is not automatically a redirect

`201` reports successful resource creation; `Location` can identify the new resource's URI. It **does not force the client to send a new GET request** like a `3xx` redirect.

### 12.2. 3xx redirects create a new request

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example/upload
Content-Length: 0

~~~

This is a **response instructing the client**. If followed, the client initiates a new request to the target in `Location`, applying its redirect policy and evaluating credentials/body—especially on cross-origin hops. This is not equivalent to a gateway **internally forwarding the same request** to another backend.

### 12.3. Relative Location

A response may use a relative URI reference:

~~~http
HTTP/1.1 303 See Other
Location: /v1/orders/42
Content-Length: 0

~~~

The client resolves a relative `Location` against the response's target URI per URI rules. This avoids some backend-hostname hardcoding bugs, yet **does not solve every issue automatically**: path prefixes, reverse proxy rewrites, scheme, and public origin must still remain consistent.

### 12.4. Redirect loops from wrong scheme/host

~~~text
Client GET https://api.example/login
 → Edge terminates TLS, sends http://backend/login
 → Backend thinks public request is HTTP and returns:
   301 Location: https://api.example/login
 → Client requests the exact same initial URL again
 → Repeats
~~~

Fix this using a **trusted public scheme**/base URL and designating which layer performs HTTPS redirects. Never trust an arbitrary `X-Forwarded-Proto` from an external client to "fix" the loop.

## 13. Cookies, Origin, and CORS by public authority

### 13.1. Cookie scope does not use backend hostnames

The browser calls `https://api.example`, while the gateway calls `orders.internal`. A response:

~~~http
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

is evaluated by the browser against the **public response URL, cookie attributes, and cookie policy**. If the backend tries to emit:

~~~http
Set-Cookie: sid=REDACTED; Domain=orders.internal; Path=/
~~~

the domain is invalid for `api.example`, which the browser is visiting, so the cookie is rejected. Gateway/backend must ensure `Domain`, `Path`, and `Secure` match the public origin; never copy internal hostnames out to the browser.

### 13.2. Host alone does not govern every security scope

Cookies use domain/path scope and attributes like `Secure`/`SameSite`, whereas `Origin` in CORS combines **scheme + host + port**. Two URLs:

~~~text
https://app.example
https://api.example
~~~

are **cross-origin** under the browser model even if they share a registrable domain. Browser `fetch` calls between them can require CORS. You cannot compare part of a hostname and conclude "same site = same origin."

### 13.3. The Origin request header is not the target authority

Example:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example
Origin: https://app.example

~~~

- `Host` specifies the target request authority.
- `Origin`, when sent, identifies the **origin of the context initiating the request** per browser/web rules.

Never route to `app.example` upon seeing `Origin: https://app.example`. CORS governs whether browsers let scripts read cross-origin responses; **it does not authenticate users**.

### 13.4. CORS through a gateway

A preflight can look like:

~~~http
OPTIONS /v1/orders HTTP/1.1
Host: api.example
Origin: https://app.example
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type

~~~

A gateway may answer CORS preflights directly per policy without forwarding to the backend, or let the backend handle them. Either way, **target request Host** and **browser Origin** must be treated as distinct concepts.

## 14. Cache keys, Vary, and cross-host data mixing risks

Suppose a CDN serves:

~~~text
https://tenant-a.example/profile
https://tenant-b.example/profile
~~~

If a broken cache key contains only path `/profile`, tenant A's response can be served to tenant B. **Target URI/authority is a crucial part of response selection semantics**; two distinct hosts cannot be treated as one resource just because they share an IP or backend.

### 14.1. Cacheable responses and variants

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=120

~~~

Caches must inspect target URI, freshness, `Vary`, and response reuse restrictions. Never key on path alone while ignoring `Accept-Language` or `Accept-Encoding` when they affect the representation.

### 14.2. Public Host and upstream Host in caches

If a CDN/gateway rewrites `Host: api.example` to `Host: orders.internal`, a shared cache must not accidentally collapse all public hosts into one entry just because the backend host is shared. Keep a **cache key model matching the logical target URI, representation, and tenant boundary**.

### 14.3. Authorization and cookies

For request:

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Cookie: sid=REDACTED

~~~

shared caches face strict constraints on requests carrying `Authorization`, alongside `Cache-Control` and scope rules. For sensitive personal data, APIs commonly use:

~~~http
Cache-Control: private, no-store
~~~

Never replace authentication with `Vary: X-User-ID` or by stuffing arbitrary cookies into cache keys. **Host validation, authorization, and cache policy must jointly enforce tenant isolation.**

## 15. Hop-by-hop fields, framing, and Host: do not conflate them

A proxy forwarding HTTP messages across hops must strip or handle **connection-specific fields** like `Connection`. However, **`Host` is not a connection option like `Connection: close`**; it specifies target authority per HTTP rules.

### 15.1. Connection options example

Client sends:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example
Connection: X-Hop-Trace, close
X-Hop-Trace: edge-7
Accept: application/json

~~~

When forwarding, the proxy must remove `Connection` and the nominated `X-Hop-Trace`. `close` applies only to the current connection, not forcing the upstream connection closed. `Host` must be **handled consistently with the outbound hop's target**, never arbitrarily dropped for the origin to guess.

### 15.2. Do not let Connection mark Host as hop-only

A suspicious message:

~~~http
GET /private HTTP/1.1
Host: api.example
Connection: Host

~~~

A sender **must not use `Connection` to nominate essential end-to-end message fields** like `Host` in an ordinary request. Gateways should detect anomalous input and apply appropriate rejection/validation so an attacker cannot trick an intermediary into stripping Host and routing to a sensitive default virtual host.

### 15.3. HTTP/1.1 framing differs from HTTP/2/3

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
0

~~~

A proxy translating H1 → H2 must decode **chunk framing** and emit the five ASCII bytes `hello` over H2 DATA frames. It must **not** just delete `Transfer-Encoding` while passing `5`/`0` markers as application data.

### 15.4. Content-Encoding is not Transfer-Encoding

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
~~~

`Content-Encoding: gzip` describes representation coding; `Transfer-Encoding: chunked` describes H1 transfer coding/framing on the current hop. Dechunking does not decompress gzip; if content is transformed, metadata and framing must be updated accordingly.

### 15.5. Conflicting framing can cause request smuggling

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

~~~

A sender must not emit a message carrying both `Transfer-Encoding` and `Content-Length`. If proxy and origin disagree on message boundaries, **HTTP request smuggling** can arise. Gateways should reject ambiguous inputs or process them under strict RFC rules rather than arbitrarily picking whichever parser is "easier."

**A valid Host/authority cannot rescue a request with broken framing**, and valid framing cannot rescue misrouted authority.

## 16. Common vulnerabilities involving Host and authority

### 16.1. Host header injection

An application generates a link:

~~~text
passwordResetUrl = "https://" + request.host + "/reset?token=..."
~~~

If an attacker sends `Host: attacker.example` and the server fails to validate authority, password reset emails can contain attacker-controlled links. Likewise, `Location` redirects or canonical links can be poisoned.

**Mitigation:** configure a public base URL, allowlist authorities, validate verified tenant mappings, and check both scheme and port; never build sensitive URLs by concatenating untrusted Host strings.

### 16.2. Virtual-host confusion

An edge serves both `api.example` and `admin.example`. If a default route accepts unknown Hosts and forwards them to the admin backend, attackers may reach unintended functionality. Always enforce **default-deny or safe fallbacks**, and never let host wildcards bypass authentication.

### 16.3. Domain fronting and SNI/authority mismatch

TLS SNI and HTTP target authority exist at **two different layers**. A system may encounter requests whose SNI specifies one host while `Host`/`:authority` asks for another. Do not declare that universally valid or invalid in all situations; evaluate **origin coalescing, TLS identity, routing policy, and service permissions**.

If policy requires them to match under a specific relationship, **enforce** it at the edge/gateway instead of relying on DNS or trusting a single value.

### 16.4. Authority parsing: IPv6, port, IDNA, and unusual characters

A hand-rolled parser can trip over:

~~~text
api.example:8443
[2001:db8::1]:8443
api.example.
API.EXAMPLE
xn--example-idna.example
~~~

No simple string split handles every host/port case properly. Use standards-compliant URI/HTTP parsers, consistent hostname canonicalization, IDNA and IPv6 support, plus port/allowlist validation. Avoid multi-pass percent-decoding or stripping trailing dots without consistent rules.

### 16.5. Forwarded Host spoofing

~~~http
Host: api.example
X-Forwarded-Host: admin.example
~~~

If external clients reach the edge directly and can supply `X-Forwarded-Host`, the backend **must never** treat it as a verified authority or tenant identity. The edge must strip/normalize metadata before emitting trusted headers upstream.

### 16.6. Open redirect and SSRF

A service taking destinations from Host/Forwarded or user URLs to build `Location` or perform server-side fetches can be steered toward attacker domains or internal networks. For outbound HTTP fetches:

1. Allowlist scheme, host/port, and allowed destinations.
2. Check resolved IP addresses after DNS resolution and the actual connection destination per policy.
3. Re-check **every redirect hop**, not just the initial URL.
4. Block loopback/private/link-local/metadata endpoints unless permitted.
5. Never let custom Host/Forwarded headers override an already-checked URL without re-validation.

### 16.7. Conflicting Host and Content-Length are two distinct defect classes

A request with two `Host` field lines fails target authority validation. A request with two conflicting framing mechanisms fails message boundary validation. **Both can create disagreement between edge and origin**; parsers should cleanly reject invalid inputs and keep decisions consistent across hops.

### 16.8. Logging and privacy

Logging public authority, route name, and upstream identity aids debugging; never log raw `Authorization`, `Cookie`, `Set-Cookie`, URL credentials, or query tokens. Forwarded fields can be attacker-supplied, so **sanitize** them before writing to logs/tracing or displaying in admin UIs.

## 17. Java 11+: building a target URI and simulating routing without network calls

The example below uses `java.net.URI` and `HttpRequest` to **inspect the host/scheme/port/path seen by a Java app**, then selects an upstream from a permitted route table. It **opens no sockets**, runs no TLS handshake, and is not a real reverse proxy.

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.util.List;
import java.util.Locale;

public class AuthorityRoutingDemo {
    static final class Route {
        final String publicHost;
        final String prefix;
        final URI upstreamBase;

        Route(String publicHost, String prefix, URI upstreamBase) {
            this.publicHost = publicHost;
            this.prefix = prefix;
            this.upstreamBase = upstreamBase;
        }
    }

    // Illustrative contract, not production discovery or configuration.
    static final List<Route> ROUTES = List.of(
        new Route("api.example", "/v1/orders",
            URI.create("https://orders.internal:8443")),
        new Route("api.example", "/v1/users",
            URI.create("https://users.internal:8443")),
        new Route("static.example", "/assets",
            URI.create("https://static.internal:8443"))
    );

    static boolean segmentPrefix(String path, String prefix) {
        return path.equals(prefix) || path.startsWith(prefix + "/");
    }

    static Route chooseRoute(URI publicTarget) {
        // Demo accepts a narrow subset of URLs; does not replace an edge parser.
        if (!"https".equalsIgnoreCase(publicTarget.getScheme())
            || publicTarget.getUserInfo() != null
            || publicTarget.getHost() == null
            || !(publicTarget.getPort() == -1
                 || publicTarget.getPort() == 443)) {
            throw new IllegalArgumentException("Invalid public target");
        }

        String host = publicTarget.getHost().toLowerCase(Locale.ROOT);
        String path = publicTarget.getRawPath();

        // Minimal model rejects encoded/ambiguous paths.
        if (path == null || path.isEmpty() || path.contains("%")
            || path.contains("//") || path.contains("/../")
            || path.contains("/./")) {
            throw new IllegalArgumentException("Unsupported path");
        }

        for (Route route : ROUTES) {
            if (route.publicHost.equals(host)
                && segmentPrefix(path, route.prefix)) {
                return route;
            }
        }
        throw new IllegalArgumentException("No permitted route");
    }

    public static void main(String[] args) {
        URI target = URI.create(
            "https://api.example/v1/orders/42?view=summary");
        HttpRequest request = HttpRequest.newBuilder(target)
            .header("Accept", "application/json")
            .GET()
            .build();

        Route route = chooseRoute(request.uri());
        System.out.println("Public URI: " + request.uri());
        System.out.println("Scheme: " + request.uri().getScheme());
        System.out.println("Host: " + request.uri().getHost());
        System.out.println("Port: " + request.uri().getPort());
        // -1: URI omits port; HTTPS defaults to 443
        System.out.println("Raw path: " + request.uri().getRawPath());
        System.out.println("Route prefix: " + route.prefix);
        System.out.println("Upstream base: " + route.upstreamBase);
        // https://orders.internal:8443
    }
}
~~~

### 17.1. What the example demonstrates

1. **Public target URI** and **upstream base URI** are two separate values.
2. `getHost()` reads the host from the URI; `getPort() == -1` indicates **no explicit port was written**, not that the connection uses port -1.
3. Routing must check **scheme + host + path**, not route by path alone.
4. `segmentPrefix("/v1/orders/42", "/v1/orders")` is true, whereas `/v1/orders-admin` does not match.
5. `HttpRequest.newBuilder` creates a request object; it **does not expose H1 `Host` or H2 `:authority` wire bytes**, because those are handled by the library and protocol when sending.

### 17.2. Security limitations — do not use this code as a production gateway

- The code **does not read HTTP requests off the wire**, nor validate duplicate `Host`, H2 pseudo-header ordering, SNI, ALPN, or TLS certificates.
- It **does not fully canonicalize IDNA/IPv6/port**. `URI.getHost()` does not replace an HTTP parser and a properly configured public-origin allowlist.
- It intentionally rejects percent-encoded paths; real APIs may require valid path encoding and need a **consistent canonicalization policy** rather than naive string checks.
- It **does not rewrite paths**, build upstream requests, load-balance, check instance health, or authenticate users.
- It **does not implement caching, CORS, redirects, cookies, framing, trailers, HTTP/2/3 translation, or security middleware**.
- Actual HTTP forwarding requires an HTTP server/proxy framework that understands request-targets, URIs, message framing, connection lifecycles, and trust boundaries per standard.

### 17.3. Sample route test cases

| URI | Result per example |
|---|---|
| `https://api.example/v1/orders/42` | `https://orders.internal:8443` |
| `https://api.example/v1/users/7` | `https://users.internal:8443` |
| `https://static.example/assets/a.css` | `https://static.internal:8443` |
| `https://api.example/v1/orders-admin` | No match |
| `https://unknown.example/v1/orders` | Not permitted |
| `http://api.example/v1/orders` | Scheme not permitted |
| `https://api.example:9443/v1/orders` | Port not permitted |
| `https://api.example/v1/orders%2Fadmin` | Example rejecting encoded path |

These are **tests of the illustrative route model**, not a claim that every standard gateway must reject percent-encoded URIs or ports other than 443.

## 18. Workflow for debugging Host/authority across multiple hops

When encountering "wrong Host," "404 at gateway yet backend works," "421 on H2," or "Location points to internal domain," draw the path first.

~~~text
Browser
  URL: https://api.example/v1/orders/42
  TLS: SNI api.example
  HTTP: :authority api.example
      ↓
CDN / edge
  public origin / virtual host
  gateway routing and proxy trust
      ↓
API gateway
  upstream target: orders.internal:8443
  TLS: server identity orders.internal
  HTTP/1.1: Host orders.internal:8443
      ↓
Backend
  builds response per public URL contract
      ↓
Browser receives status / Location / Cookie / content
~~~

### 18.1. Ordered checklist

1. **Target public URL:** what are the initial request's scheme, authority, explicit port, path, and query?
2. **Request-target format:** origin-form, absolute-form, CONNECT authority-form, or H2/H3 pseudo-headers?
3. **Host validation:** is the H1 request missing or duplicating `Host`, or has invalid Host syntax?
4. **Authority consistency:** are there conflicting destination values across request-target, `Host`, or `:authority`?
5. **TLS/DNS:** where did the client connect, and do SNI and certificate match the public origin?
6. **Virtual host routing:** how do exact/wildcard/default and route priority select the backend?
7. **Path rewrite:** which URI/path did upstream receive, and is there encoded-path confusion?
8. **Upstream connection:** what are server identity, SNI, ALPN, IP/port, and TLS policy on that hop?
9. **Forwarded metadata:** did `Forwarded`/`X-Forwarded-Host` come from a trusted source or self-declared by a client?
10. **Response fields:** do `Location`, `Set-Cookie`, `Cache-Control`, `Vary`, and `Content-Encoding` match the public origin?
11. **Framing/version:** are H1 `Transfer-Encoding`/`Content-Length`, H2/H3 field blocks, and DATA frames valid?
12. **Status source:** was the response emitted by edge, gateway, cache, or origin, and are secrets redacted from logs?

### 18.2. Common symptoms

| Symptom | Hypothesis to check | Action |
|---|---|---|
| H1 gets `400` immediately at edge | Missing/duplicate/invalid `Host` or malformed request | Inspect valid raw HTTP message; fix client/parser |
| `404` on one domain only | Virtual host mismatch, wrong default route | Check Host/authority allowlist and route table |
| `421` only on HTTP/2 | Origin/connection coalescing/authority mismatch | Check TLS, `:authority`, origin policy |
| Backend logs `orders.internal`, client calls `api.example` | Proxy intentionally rewrote upstream Host | Cross-check public URL and upstream contract |
| Redirect to `http://orders.internal` | Backend built Location from upstream host | Use public base URL or trusted proxy metadata |
| HTTPS → HTTPS redirect loop | Backend unaware of public scheme | Check edge TLS termination/`Forwarded` |
| Cookie fails to save | Domain/Path/Secure/SameSite wrong for public origin | Inspect `Set-Cookie` actually received by browser |
| H2 malformed request | H1 connection-specific fields or invalid pseudo-headers | Fix protocol conversion; do not copy H1 header lines |
| CDN serves another tenant's data | Cache key omits authority or wrong auth policy | Inspect target URI/cache key and response reuse |
| Gateway builds links to attacker domain | Host/Forwarded spoofing | Public host allowlist; strip untrusted forwarded fields |
| GET hits right backend yet gateway returns 502 | Upstream TLS/ALPN/framing mismatch | Inspect phase on gateway → backend hop |
| Calling API by IP throws certificate error | TLS identity does not match validated name | Use valid hostname/certificate; never disable checks |

## 19. Worked scenario exercises

### Exercise A — Does Host equal IP?

Client calls `https://api.example`; DNS returns a CDN's IP address.

**Question:** Does the HTTP target automatically change to a URI using the CDN's IP?

**Solution:** No. The target URI remains `https://api.example`. The IP is the chosen network endpoint; HTTP authority, TLS identity, and caching retain public-origin semantics.

### Exercise B — Missing Host in HTTP/1.1

~~~http
GET /items HTTP/1.1
Accept: application/json

~~~

**Question:** Should the server derive the hostname from the socket IP address?

**Solution:** No. An HTTP/1.1 request missing `Host` is invalid; the server must return `400 Bad Request` per H1 rules.

### Exercise C — Two Host lines differing in case

~~~http
GET /items HTTP/1.1
Host: api.example
host: admin.example

~~~

**Question:** Can these be treated as two distinct header names?

**Solution:** No. Field names are case-insensitive, so these are two `Host` field lines; an H1 server must reject the request rather than picking one value.

### Exercise D — Absolute-form conflicting with Host

~~~http
GET http://api.example:8080/items HTTP/1.1
Host: attacker.example

~~~

**Question:** Which authority does a forward proxy use?

**Solution:** With an absolute-form request-target, the proxy must use the authority of the **absolute URI** to determine the destination and regenerate `Host` when forwarding; do not trust conflicting `attacker.example`.

### Exercise E — Is CONNECT a GET?

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

**Question:** Is this `GET https://api.example/`?

**Solution:** No. It is a request to establish a **tunnel** to authority `api.example:443`. Actual HTTPS requests can be sent inside the tunnel once connected.

### Exercise F — IPv6 in Host

~~~http
Host: [2001:db8::1]:8443
~~~

**Question:** Can a parser extract the host by splitting on the first colon?

**Solution:** No. IPv6 literals contain multiple `:` characters and are enclosed in `[ ]`. Use a URI/authority parser that understands IPv6 and ports.

### Exercise G — H2 pseudo-headers

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /orders/42
~~~

**Question:** Which field gives the authority and which gives the path?

**Solution:** `:authority` holds authority `api.example`; `:path` holds `/orders/42`. `:scheme` holds `https`. Do not fabricate an HTTP/1.1 start-line inside an H2 field block.

### Exercise H — H2 with Host differing from :authority

A gateway reads `:authority: api.example` while a `host` field carries `admin.example`.

**Question:** Should it route by `:authority` and authorize by `host`?

**Solution:** No. Two conflicting authority sources must trigger validation/rejection per protocol rules; never let routing and security interpret two different destinations.

### Exercise I — Is H3 just H2 over TCP?

**Solution:** No. H3 uses QUIC, whereas H2 typically uses TCP/TLS for HTTPS. Both share similar pseudo-header semantics, yet transport and framing differ.

### Exercise J — Reverse proxy changing upstream Host

Client calls `https://api.example/v1/orders/42`, and the backend sees `Host: orders.internal`.

**Question:** Did the client send the wrong host?

**Solution:** Not necessarily. A proxy can translate a public target into an upstream request using an internal authority per contract. Check the routing policy and how the public origin is preserved for links/cookies.

### Exercise K — Keeping public Host

The gateway preserves `Host: api.example` when calling backend `orders.internal:8080`.

**Question:** Is this always wrong or always right?

**Solution:** Neither. It can be valid if the backend is configured to serve that public virtual host, or cause routing/certificate errors if incompatible. Define authority and upstream identity per hop.

### Exercise L — :authority is not a DNS address

An H2 request specifies `:authority: api.example`, while the client socket connects to a CDN IP.

**Solution:** This is normal. `:authority` specifies the HTTP request's target authority, not a requirement that the socket peer carry an identical string.

### Exercise M — SNI and :authority

Client sends TLS SNI `api.example`, and an H2 request requests `:authority: other.example`.

**Solution:** Do not automatically assume validity. The server must check certificates, permission to serve the origin/coalescing, and routing; `421` may be used if misdirected onto the wrong connection.

### Exercise N — Spoofed X-Forwarded-Host

~~~http
Host: api.example
X-Forwarded-Host: attacker.example
~~~

**Question:** May the backend build password-reset URLs from that `X-Forwarded-Host`?

**Solution:** Not if the value could come from an untrusted client. Only trust metadata normalized by a trusted edge or use an allowlisted public URL configuration.

### Exercise O — Host and path routing

Gateway has `api.example /v1/orders` and `admin.example /dashboard`.

**Question:** Can a request with `Host: api.example` and path `/dashboard` enter the admin backend?

**Solution:** Not under the illustrative route table. Host and path must be matched together; if unmatched, return an error or safe fallback rather than routing by path alone to a privileged backend.

### Exercise P — Internal absolute Location

Backend returns:

~~~http
HTTP/1.1 201 Created
Location: http://orders.internal/orders/42
Content-Length: 0

~~~

**Question:** What problem can an external Internet client encounter?

**Solution:** The internal host may be unreachable and leaked. The public API should generate the corresponding public URI such as `https://api.example/v1/orders/42`. `201` is not an automatic redirect.

### Exercise Q — Host differs from Origin

~~~http
Host: api.example
Origin: https://app.example
~~~

**Question:** Which host should the gateway route the request to?

**Solution:** The request's target authority is `api.example`; `Origin` is used in browser/CORS contexts, not as the destination hostname for routing.

### Exercise R — Cache key containing only path

Two tenants have URLs `https://a.example/profile` and `https://b.example/profile`; the cache key is just `/profile`.

**Solution:** Risk of serving responses across authorities/tenants. Caches must consider target URI and appropriate auth/`Vary` policies, never relying solely on path.

### Exercise S — Host inside Connection

~~~http
Host: api.example
Connection: Host
~~~

**Question:** Should this cause the origin to ignore Host?

**Solution:** No. Senders must not turn essential end-to-end message fields into arbitrary connection options. Gateways should detect and reject conflicting/suspicious input per policy.

### Exercise T — Content-Length and Transfer-Encoding

~~~http
Transfer-Encoding: chunked
Content-Length: 100
~~~

**Question:** Does a valid `Host` make the request framing valid?

**Solution:** No. Senders must not emit both framing indicators; gateways must handle/reject per RFC to prevent request smuggling.

### Exercise U — Proxy and 407

Client sends `CONNECT api.example:443` to a forward proxy and receives `407 Proxy Authentication Required`.

**Question:** Did the API origin reject the user's `Authorization`?

**Solution:** Cannot be concluded. `407` relates to proxy authentication before the tunnel is successfully opened; the origin may have received no HTTP request at all.

### Exercise V — HTTPS redirect loop

Browser calls `https://api.example/login`, yet the backend behind TLS termination keeps returning `301 Location: https://api.example/login`.

**Solution:** The backend may be unaware of the public scheme, or two layers are redirecting. Verify trusted forwarded scheme, public base URL, and which hop emits `301`.

### Exercise W — Cookie Domain set to internal hostname

~~~http
Set-Cookie: sid=REDACTED; Domain=orders.internal; Secure
~~~

**Question:** Will a browser on `api.example` definitely store this cookie?

**Solution:** No. An internal domain does not match the public host, so the cookie may be rejected. Set `Domain`/`Path` for the origin visible to the browser.

### Exercise X — Relationship between Host and upstream TLS

Gateway calls `https://orders.internal` while keeping `Host: api.example` for the backend.

**Question:** Must the upstream certificate carry `api.example`?

**Solution:** Not by default. TLS B verifies the upstream identity configured by the gateway, which may be `orders.internal`. HTTP Host serves target/virtual-host semantics under a different contract; ensure both are permitted and consistent with security policy without disabling hostname verification.

## 20. Summary and references

### 20.1. Destination info map

~~~text
CLIENT URL:
  https://api.example/v1/orders/42
       ├─ scheme: https
       ├─ authority: api.example
       └─ path: /v1/orders/42

HOP A (HTTP/2):
  TLS SNI: api.example
  HTTP :authority: api.example
  TCP peer: CDN / edge

HOP B (HTTP/1.1):
  Upstream target: https://orders.internal:8443/orders/42
  TLS peer identity: orders.internal
  HTTP Host: orders.internal:8443
  Forwarded: proto=https;host=api.example  (trust only if emitted by proxy)

RESPONSE TO CLIENT:
  Location and Cookie: use public URI contract
  Cache: distinguish target authority, representation, and principal
~~~

### 20.2. Long-term checklist

1. **Never confuse target URI with IP, socket peer, or upstream host.**
2. **HTTP/1.1 `Host`:** must have exactly one valid field line; missing/duplicate/malformed causes errors.
3. **Absolute-form via forward proxy:** the absolute URI's authority determines the target; never let conflicting `Host` steer routing.
4. **HTTP/2/3 `:authority`:** read alongside `:scheme` and `:path`; verify consistency and never invent pseudo-headers.
5. **Host and SNI live at different layers:** validate TLS identity and origin routing per hop.
6. **Reverse proxies can change Host:** maintain clear public-origin, upstream-routing, and trust contracts.
7. **Forwarded is not proof:** trust metadata only from authenticated proxies after stripping forged fields.
8. **Location, Cookies, and caches** must fit the public URI without leaking internal hosts or mixing tenants.
9. **Framing and authority both matter:** never let a valid Host mask conflicting Transfer-Encoding/Content-Length.
10. **Debug per hop:** locate where authority, scheme, path, or identity changes before modifying the backend.

**Conclusion:** `Host` and `:authority` describe the **authority of the request**, not simply the name of the machine holding the socket. In a proxied architecture, you must track the **public target**, **per-hop authority**, **TLS/DNS endpoint**, and **proxy-reported metadata** as distinct pieces of data. Only when those values align with routing and trust boundaries is the HTTP request–response path both semantically accurate and secure.

### 20.3. Normative documents and further reading

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): target URI, authority, origin, Host, `:authority`, routing, forwarding, status, and representations.
- [RFC 9110 — Section 7: Routing HTTP Messages](https://www.rfc-editor.org/rfc/rfc9110.html#section-7): target URI, Host, and processing across intermediaries.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): four request-target forms, Host, absolute-form forward proxy, framing, and persistent connections.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): request pseudo-headers, `:authority`, origin coalescing, `421`, and connection-specific field restrictions.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP request fields over QUIC, pseudo-headers, and gateway interoperability.
- [RFC 3986 — Uniform Resource Identifier Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): scheme, authority, host, port, path, query, IPv6 literals, and relative URI references.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): `Forwarded` syntax, `for`, `host`, `proto`, and proxy metadata.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache keys, `Vary`, `Cache-Control`, `Age`, validators, and authenticated caching.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS handshakes, identity, and security properties.
- [RFC 6066 — TLS Extensions](https://www.rfc-editor.org/rfc/rfc6066.html): Server Name Indication (SNI).
- [RFC 7301 — TLS ALPN](https://www.rfc-editor.org/rfc/rfc7301.html): application protocol negotiation.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html) and [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001.html): QUIC/TLS for HTTP/3.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cookie scoping by Domain/Path/Secure and user-agent rules.
