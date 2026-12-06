# Host and Authority: Identifying the Target Server in a Request

A single IP address can serve dozens of websites, and a single hostname can point to multiple IP addresses through DNS or a CDN. Therefore, **knowing which IP address a client is connecting to is not enough to know which website or resource an HTTP request is targeting**. HTTP uses **authority** information — typically expressed via the `Host` field in HTTP/1.1 and the `:authority` pseudo-header in HTTP/2 and HTTP/3 — to identify the target server within the context of the target URI.

This lesson belongs to the **HTTP Requests** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module's goal is to understand the complete HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, enabling accurate analysis of caching, redirects, content negotiation, and transport errors. This lesson focuses on **Host and authority**, particularly how they affect routing, virtual hosting, proxies, TLS, and error handling.

After this lesson, you will be able to:

- Separate the `scheme`, `host`, `port`, `authority`, `path`, and `query` of a URI.
- Explain why HTTP/1.1 requires `Host`, and why HTTP/2/3 use `:authority`.
- Correctly identify the target server when a client goes through a forward proxy, reverse proxy, load balancer, or TLS.
- Recognize incorrect `Host`/`:authority` cases that cause routing, caching, and security bugs.

## 1. Distinguishing host, authority, origin, and connection address

Consider the URI:

```text
https://api.example.test:8443/orders/42?view=short#details
│       │                │    │          │         │
scheme  host             port path       query     fragment
        └──────── authority ────────┘
```

In the diagram, **the authority consists only of `api.example.test:8443`**; the brackets illustrate the concept and are not URI syntax. The `/orders/42` part is the path and **does not belong to the authority**.

| Concept | Example value | What is it used for? |
|---|---|---|
| Scheme | `https` | Identifies the access protocol and TLS-protected connection context. |
| Host | `api.example.test` | Identifies the logical server via DNS name or literal IP address. |
| Port | `8443` | Identifies the service port on the target; part of the authority if specified. |
| Authority | `api.example.test:8443` | The host and port identification portion of an HTTP URI. |
| Origin | `https://api.example.test:8443` | The normalized `scheme`, `host`, `port` triple per origin rules; used in models such as same-origin. |
| Path + query | `/orders/42?view=short` | Identifies the resource/query inside the target. |
| Fragment | `#details` | Used client-side for navigation; not sent as a fragment in the HTTP request-target. |
| Connection address | e.g., `192.0.2.10:8443` | The network address the client actually connects to; may be a CDN or load balancer. |

**Host differs from authority:** `api.example.test` is the host, while `api.example.test:8443` is the authority. When no port is specified in the URI, the authority consists only of the hostname, e.g., `api.example.test`. For HTTP, the default port of `http` is **80** and of `https` is **443**. For instance, `https://api.example.test/` and `https://api.example.test:443/` share the same origin after normalization, yet **the authority strings in the two URIs can differ** because the second specifies the port explicitly.

**Host is not always a DNS name:** an IPv4 or IPv6 literal address can also serve as a host. For IPv6, URI syntax requires square brackets so the colons `:` inside the address are not confused with the port separator:

```text
http://127.0.0.1:8080/health
http://[2001:db8::10]:8080/health
```

When using internationalized hostnames, the client must convert them into a domain representation compatible with DNS and URI syntax (typically IDNA/Punycode). Do not manually concatenate Unicode hostnames or strings containing spaces into headers without going through a valid URI library.

A standard HTTP URI **does not include username/password in the authority**. Although general URI syntax includes `userinfo`, you should not construct or accept `https://user:password@api.example.test/` as a target address in modern HTTP communication: doing so easily causes host identity confusion and credential leakage.

## 2. Why might one IP address need multiple Hosts?

Suppose the same reverse proxy listens at `203.0.113.20:443` for two domain names:

```text
             DNS                          TLS / HTTP
shop.example.test  ──┐
                     ├──> 203.0.113.20:443 ──> Reverse proxy
blog.example.test  ──┘                              │
                                               ┌─────┴─────┐
                                               ▼           ▼
                                             Shop         Blog
```

Clients send `GET / HTTP/1.1` to the same IP, but with `Host: shop.example.test` or `Host: blog.example.test`. The reverse proxy can select the corresponding application based on the host; the application then routes by path and method.

```http
GET /products/42 HTTP/1.1
Host: shop.example.test
Accept: application/json

```

```http
GET /articles/42 HTTP/1.1
Host: blog.example.test
Accept: text/html

```

In both examples, **the socket address can be identical**, yet **the target URIs differ**. Even `GET / HTTP/1.1` with two different `Host` headers can receive two completely different websites. This mechanism is called **name-based virtual hosting**.

> The `example.test` domains and documentation-range IPs like `203.0.113.20` are illustrative only; they do not assume any live server.

## 3. The `Host` header in HTTP/1.1

HTTP/1.1 sends standard requests using a **request-line** and header fields:

```http
GET /orders/42?view=short HTTP/1.1
Host: api.example.test:8443
Accept: application/json

```

Here:

- `GET` is the method.
- `/orders/42?view=short` is the **origin-form request-target**, which contains no host.
- `Host: api.example.test:8443` provides the target URI's authority.
- `HTTP/1.1` indicates the protocol version on the request-line.

On an HTTPS connection configured for `api.example.test:8443`, the server can determine the corresponding target URI as `https://api.example.test:8443/orders/42?view=short`. In HTTP/1.1, the request-line **does not carry the scheme itself** when using origin-form; the scheme is determined from the context in which the request is received.

### 3.1. Mandatory rules for `Host`

Under HTTP/1.1:

1. **The client must send the `Host` field** in an HTTP/1.1 request; even standard `OPTIONS *` or `CONNECT` requests include `Host`.
2. If the target URI has an authority, the client constructs `Host` from that authority **without including userinfo**.
3. A request may have only **one `Host` field**, with a valid value. The server must respond **`400 Bad Request`** if an HTTP/1.1 request lacks `Host`, has multiple `Host` fields, or has an invalid `Host`.
4. `Host` must represent the exact host and port of the target the client intends to request. Do not arbitrarily substitute the connected IP for the hostname just because DNS resolved the hostname to that IP.
5. When a port is explicitly written in the target URI's authority, `Host` must carry the corresponding port.

Example request missing Host:

```http
GET /health HTTP/1.1
Accept: application/json

```

Example containing two Hosts:

```http
GET /health HTTP/1.1
Host: api.example.test
Host: admin.example.test

```

Both must be treated by an HTTP/1.1 server as invalid requests returning `400 Bad Request`. **There is no “last Host wins” or “first Host wins” rule** for the application to choose between them.

### 3.2. Ports in `Host`: present and absent

```http
GET /health HTTP/1.1
Host: api.example.test

```

If the target URI is `https://api.example.test/health`, the authority omits the port. Conversely, for `https://api.example.test:8443/health`, the request has:

```http
GET /health HTTP/1.1
Host: api.example.test:8443

```

Do not deduce “seeing `:443` in `Host` guarantees the request uses HTTPS.” `Host` **does not carry the scheme**, and arbitrary ports can run various services. The scheme is known from the target URI or connection context. Conversely, `Host: api.example.test` does not dictate which network port the client connected to.

DNS names are case-insensitive under DNS comparison rules, whereas **path and query may be case-sensitive**, and authority normalization must follow URI and system rules. When logging or generating cache keys, use a URI parser with explicit rules rather than comparing arbitrary unnormalized strings.

### 3.3. `Host` across the four forms of request-target

| HTTP/1.1 request-target | Illustrative request-line | Role of `Host` |
|---|---|---|
| **Origin-form** | `GET /items/42 HTTP/1.1` | Indicates host/port because the request-line carries only path and query. |
| **Absolute-form** | `GET http://shop.example.test/items HTTP/1.1` | Client still sends `Host`; the proxy uses the authority in the request-line URI to determine the target. |
| **Authority-form** | `CONNECT shop.example.test:443 HTTP/1.1` | `Host` header also carries target authority; request-target is specific to CONNECT. |
| **Asterisk-form** | `OPTIONS * HTTP/1.1` | `Host` identifies the server being queried, while `*` means no specific resource path is targeted. |

**Absolute-form via forward proxy** deserves special attention. If the request-line contains the full URI:

```http
GET http://shop.example.test/catalog HTTP/1.1
Host: unexpected.example.test

```

A compliant **HTTP/1.1 forward proxy** must take the authority from the **absolute-form request-target**, ignore the received `Host` value when determining the target, and regenerate an appropriate `Host` when forwarding. It must not choose `unexpected.example.test` as the target merely because of the conflicting Host field. This is a proxy rule for handling absolute-form, **not** permission for clients to intentionally craft inconsistent requests.

### 3.4. `Host` is not authentication information

`Host: admin.example.test` is merely a **client-supplied value**; on its own, it does not prove the client is an administrator, on an internal network, or authorized to access the resource. The server must authenticate and authorize independently, even if certain hostnames are dedicated to admin interfaces.

## 4. HTTP/2 and HTTP/3: `:authority` replaces the request-line

HTTP/2 and HTTP/3 preserve the semantics of target URI, but **do not transmit** the text line `GET /orders HTTP/1.1`. They represent method, scheme, authority, and path inside **pseudo-header fields**.

Logical example of an HTTP/2 or HTTP/3 request:

```text
:method: GET
:scheme: https
:authority: api.example.test:8443
:path: /orders/42?view=short
accept: application/json
```

| Meaning | HTTP/1.1 with origin-form | HTTP/2 and HTTP/3 |
|---|---|---|
| Method | In the request-line | `:method` |
| Scheme | From target URI / connection context | `:scheme` |
| Authority | `Host: api.example.test:8443` | `:authority: api.example.test:8443` |
| Path and query | `/orders/42?view=short` in request-line | `:path: /orders/42?view=short` |
| Version | `HTTP/1.1` in request-line | From connection protocol |

**Note:** the example above is a **semantic display**, not wire data. HTTP/2 uses framing and HPACK header compression; HTTP/3 uses QUIC and QPACK header compression. Pseudo-headers must appear before regular headers, and regular header names are lowercase.

In standard HTTP/2/3 requests, `:authority` expresses the target URI's authority. If a `host` header is also present, the two values should not conflict; gateways and servers must apply protocol-compliant syntax and consistency checks rather than arbitrarily picking one over the other. When `:authority` is present, an intermediary should not use a differing `host` header to guess the target URI.

### `CONNECT` and `OPTIONS *` still have exceptions

For traditional `CONNECT` semantics over HTTP/2:

```text
:method: CONNECT
:authority: api.example.test:443
```

This request carries neither `:scheme` nor `:path` as standard requests do. **Extended CONNECT** variants extended for other protocols have their own rules, so do not apply this example to every tunnel type.

For `OPTIONS *` when represented in HTTP/2/3, `:path` can be `*` according to the semantics of targeting the server in general.

### Gateways translating between HTTP/1.1 and HTTP/2/3

A gateway receives:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /health
```

If converting to HTTP/1.1 on the next hop, it must represent the request consistently, for example:

```http
GET /health HTTP/1.1
Host: api.example.test

```

When translating, the gateway must preserve the **exact target URI and authority**, validate conflicting values, and obey rules for connection-specific headers. Protocol “downgrading” does not allow silently changing the target the client requested.

## 5. DNS, target IP, TLS SNI, and Host are separate layers

When calling an HTTPS URL, a client typically goes through these steps:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant D as DNS resolver
    participant E as CDN / TLS endpoint
    participant A as HTTP application
    C->>D: Look up address for api.example.test
    D-->>C: Return IP (possibly multiple IPs)
    C->>E: Connect to IP:443
    C->>E: TLS ClientHello (may include SNI and ALPN)
    E-->>C: TLS handshake, certificate
    Note over C,E: Client verifies server identity against intended hostname
    C->>E: HTTP request to api.example.test
    E->>A: Route by authority, path, method...
    A-->>E: HTTP response
    E-->>C: HTTP response
```

These pieces of information serve distinct purposes:

| Layer | Common value | Purpose |
|---|---|---|
| DNS | `api.example.test → 203.0.113.20` | Finds network address(es) to open a connection. |
| TCP/QUIC | `203.0.113.20:443` | Selects the transport endpoint. |
| TLS SNI | `api.example.test` | Helps the server choose the TLS configuration/certificate when needed. |
| TLS certificate | Valid identity for hostname | Client verifies the connected server is authorized to represent the requested hostname. |
| ALPN | e.g., `h2`, `http/1.1` | Negotiates the application protocol over the TLS connection. |
| HTTP `Host` / `:authority` | `api.example.test` | Selects the logical HTTP target and virtual host. |
| Path + method | `GET /orders/42` | Selects the resource and operation of the request. |

**SNI is not `Host`.** SNI is part of the TLS handshake, whereas `Host`/`:authority` belongs to the HTTP message. They often share the same hostname in simple requests, but can differ in systems using shared connections, proxies, or HTTP/2 connection coalescing; the server must still verify authority eligibility for each request.

**An IP address is not proof of authority to serve arbitrary hostnames.** A CDN can share the same IP across many domains. Browsers/clients must verify the TLS certificate matches the URL's hostname; a successful encrypted connection does not automatically make any `Host` valid.

**CORS `Origin` differs from the target host.** The `Origin: https://app.example.test` header describes the origin of the sending context (e.g., a web app), whereas `Host: api.example.test` specifies the receiving server:

```http
GET /profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test

```

Here `app.example.test` is the sending source in a CORS context; `api.example.test` is the target. Do not use `Origin` in place of `Host` for routing, and do not treat either header as a user authentication mechanism.

## 6. Proxies and load balancers: authority across multiple hops

### 6.1. Client-side forward proxy

When sending HTTP through a forward proxy, the client typically uses **absolute-form** so the proxy knows the origin:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Forward proxy
    participant O as Origin
    C->>P: GET http://shop.example.test/items/42 HTTP/1.1
    Note over P: Determine target from absolute URI
    P->>O: GET /items/42 HTTP/1.1, Host: shop.example.test
    O-->>P: HTTP/1.1 200 OK
    P-->>C: HTTP/1.1 200 OK
```

In this example, the proxy can send origin-form when talking directly to the origin, but if it forwards to **another proxy**, that hop may still need absolute-form.

For HTTPS through a traditional HTTP forward proxy, the client typically requests a tunnel first:

```http
CONNECT shop.example.test:443 HTTP/1.1
Host: shop.example.test:443

```

After a 2xx response to `CONNECT`, the client conducts a TLS handshake with the target inside the tunnel and then sends standard HTTP requests. The proxy sees only the tunnel endpoint; with end-to-end TLS, the proxy cannot by default read the path, body, or HTTP `Host` inside.

### 6.2. Server-side reverse proxy and ingress

In the reverse proxy model, the client calls the public URL; the proxy receives the request and selects the appropriate upstream:

```text
Client: https://api.example.test/orders/42
             │
             ▼
    Ingress / reverse proxy
      ├── Host: api.example.test  -> order-service.internal:8080
      └── Host: blog.example.test -> content-service.internal:8081
```

On the hop between client and proxy, the public authority is `api.example.test`. On the hop from proxy to upstream, the network connection host may be `order-service.internal`; depending on proxy configuration, the `Host` header is either preserved or rewritten for upstream routing. Therefore:

- **The Host seen by the client** does not necessarily equal the upstream's hostname.
- **The Host received by the upstream** depends on the proxy's rewrite policy.
- If the backend needs to generate absolute URLs or redirects, it must use a **verified public origin from trusted configuration**, rather than guessing from a header a client can spoof.

In some deployments, proxies add `Forwarded: host=api.example.test;proto=https` or common headers like `X-Forwarded-Host` and `X-Forwarded-Proto`. These headers reflect metadata from the previous hop **only when managed by trusted proxies**. The application must know the list of trusted proxies and how to strip spoofed headers injected by clients.

### 6.3. Connection coalescing and `421 Misdirected Request`

HTTP/2 can reuse a single TLS connection across multiple origins when strict identity and eligibility conditions are satisfied. That **does not merge those origins into one**: each request still carries its own target's `:authority`.

If a server receives a request on a connection that it is not configured or authorized to serve for the specified target URI, the server can return:

```http
HTTP/1.1 421 Misdirected Request
Content-Length: 0

```

`421` illustrates that **the authority and connection do not match**. This status can appear in scenarios involving connection selection, SNI, upstream routing, and connection reuse. Do not “fix” every `421` error by trying a different Host; inspect origin serving configuration, certificates, proxy routes, and connections.

## 7. How does Host/authority affect caching, redirects, and security?

### 7.1. Caches must distinguish targets properly

The following two requests **do not target the same target URI**, even though their method and path are identical:

```http
GET /offers HTTP/1.1
Host: store-a.example.test

```

```http
GET /offers HTTP/1.1
Host: store-b.example.test

```

A properly keyed cache must distinguish **scheme, authority, and path/query** according to cache-key rules. `Vary` in a response accounts for representation-selecting headers (such as `Accept-Language`), but **does not replace authority in the cache key**. If a proxy keys its cache solely on the `/offers` path, site A's data could be erroneously served to site B — a critical bug in multi-tenant systems.

### 7.2. Redirects and absolute URLs must use the right authority

Suppose the server wants to send users from `/old` to `/new`:

```http
HTTP/1.1 308 Permanent Redirect
Location: /new
Content-Length: 0

```

This is a redirect using a **relative reference**, which the client resolves against the current request's URI. If the server constructs `Location: https://api.example.test/new`, the hostname in the absolute URL must come from valid configuration/authority. Never concatenate an unvalidated `Host` value directly into `Location`, email verification links, or password-reset URLs; attackers can send a spoofed Host to cause **Host header injection**, open redirects, or wrong-domain links.

### 7.3. Application rules do not replace target authorization

Some systems use subdomains to partition tenants, such as `tenant-a.example.test` and `tenant-b.example.test`. In that case, `Host` can help identify **the requested tenant**, but the backend still needs to verify **whether the user is authorized to access that tenant**. Relying solely on a client-supplied hostname easily leads to cross-tenant access.

Regarding security, three boundaries must remain clear:

1. **Host/authority is a routing input that can be client-controlled.** Validate against an allowlist of hosts, valid suffixes, and permitted ports; do not trust every hostname pointing to the same IP.
2. **TLS authenticates the endpoint's identity for the intended hostname**, while HTTP authorization authenticates and authorizes the user/token. These two checks are independent.
3. **Proxies/gateways must parse authority consistently**, avoiding a setup where the front layer permits one Host while a downstream layer routes using another header or request-target. Discrepancies can cause cache poisoning, policy bypass, or misrouted upstream traffic.

## 8. Hands-on Host analysis with `curl`

These examples use a test HTTP server you control at `127.0.0.1:8080`. They demonstrate the `Host` header sent to the server and do not assume the server already defines those routes.

### 8.1. One IP, two different Hosts

```bash
curl --http1.1 -v \
  -H 'Host: shop.example.test' \
  'http://127.0.0.1:8080/'
```

```bash
curl --http1.1 -v \
  -H 'Host: blog.example.test' \
  'http://127.0.0.1:8080/'
```

In both runs, the TCP connection goes to `127.0.0.1:8080`, yet the `Host` value differs. If the server is configured for name-based virtual hosting, it can route the two requests to two different websites. Otherwise, it may serve a default site or return an error; that depends on server configuration.

### 8.2. Verifying consistent Host and SNI with HTTPS

If you have a **test HTTPS server** at `127.0.0.1:8443` with a valid certificate for `api.example.test`, you can direct the connection using `--resolve` while keeping the hostname in the URL:

```bash
curl --http1.1 -v \
  --resolve 'api.example.test:8443:127.0.0.1' \
  'https://api.example.test:8443/health'
```

This tells curl to connect to the test address while still using the `api.example.test` hostname for matching TLS/SNI verification and producing `Host: api.example.test:8443`. If the certificate does not match or the CA is untrusted, curl may stop at a TLS error **before sending the HTTP request**. Do not disable certificate validation just to test `Host`.

### 8.3. Observing HTTP/2 `:authority`

With a server supporting HTTP/2 and curl built with HTTP/2 support:

```bash
curl --http2 -v 'https://api.example.test/health'
```

curl's verbose output may display information rendered as `:authority: api.example.test`. This is a logical depiction of the header block; HTTP/2 does not transmit an HTTP/1.1-style request-line. If your goal is to inspect virtual hosting in HTTP/2, examine `:scheme`, `:authority`, `:path`, and the TLS context rather than looking solely for a `Host:` string.

## 9. Diagnosing errors layer by layer

| Symptom | Check first | Common interpretation |
|---|---|---|
| `400 Bad Request` | `Host` count, authority syntax, IPv6 brackets, port | HTTP/1.1 request missing/duplicate/invalid Host or invalid request syntax. |
| `404 Not Found` | `Host`/`:authority`, route, path, virtual host config | Request may have been routed to a site or app lacking that resource. |
| `421 Misdirected Request` | Served origins, SNI, certificate, HTTP/2 reuse, ingress | Server/connection is not appropriate for the request's authority. |
| `502 Bad Gateway` | Host-to-upstream mapping, upstream address/port | Gateway may have failed to receive a valid upstream response; insufficient alone to conclude Host is wrong. |
| `403 Forbidden` | Host allowlist, access policy, account permissions | Server may reject the host or operation by policy; check logs. |
| TLS certificate mismatch | URL hostname, SNI, certificate SANs | Happens before any HTTP status; changing `Host` cannot fix a wrong certificate. |
| Redirect to unfamiliar domain | `Host`, `Forwarded`, `X-Forwarded-Host`, base URL | Server may be constructing absolute URLs from untrusted metadata. |
| Content from another site | Host/authority, cache key, virtual host, proxy rewrite | Likely caused by routing or cache failing to distinguish authority. |

When debugging a multi-hop request, record the **initial scheme**, **client-intended authority**, **connection IP/port**, **`Host` or `:authority` at each hop**, **SNI/TLS**, **selected upstream**, and **final status**. Log only necessary data; avoid logging cookies, access tokens, or sensitive query parameters.

A simple log-reading workflow:

1. **Identify the URI the user intended to call:** e.g., `https://api.example.test/orders/42`.
2. **Identify where the connection went:** DNS, load balancer, TLS endpoint, proxy.
3. **Compare target information at each layer:** SNI, `Host`/`:authority`, trusted `Forwarded` headers.
4. **Check routing after host selection:** method and path, actual upstream/service.
5. **Cross-check the response:** `400`, `404`, `421`, TLS errors, or timeouts point to different categories of root causes.

## 10. Practice exercises

### Exercise 1 — Separating authority

Given the URI `https://[2001:db8::10]:9443/v1/items?lang=vi#top`, identify the scheme, host, port, authority, path, query, and the part not sent in the HTTP request.

**Answer:** Scheme `https`; host is the IPv6 literal `[2001:db8::10]` per URI syntax; port `9443`; authority `[2001:db8::10]:9443`; path `/v1/items`; query `lang=vi`. The fragment `#top` is used only client-side and is not sent as a fragment in the request-target. With HTTP/1.1 origin-form, the request-line is `GET /v1/items?lang=vi HTTP/1.1`, and the `Host` header is `[2001:db8::10]:9443`.

### Exercise 2 — Two requests to the same IP

A client connects to `203.0.113.20:80` and sends:

```http
GET / HTTP/1.1
Host: tenant-a.example.test

```

Next time it connects to the same IP/port and sends `Host: tenant-b.example.test`. Must the two requests receive the same content?

**Answer:** No. The same network address does not mean the same target URI. With name-based virtual hosting, the server can select two different sites/tenants based on `Host`. Authorization to read tenant data must still be checked independently by the application.

### Exercise 3 — Missing or duplicate `Host`

An HTTP/1.1 client sends:

```http
GET /health HTTP/1.1
Host: api.example.test
Host: backup.example.test

```

May the server pick `backup.example.test` because it is the last Host line?

**Answer:** No. Multiple `Host` lines in an HTTP/1.1 request are invalid; the server must return `400 Bad Request` rather than choosing one line.

### Exercise 4 — Forward proxy and mismatched Host

```http
GET http://catalog.example.test/items HTTP/1.1
Host: portal.example.test

```

If an HTTP/1.1 forward proxy receives this request, what does it rely on to choose the origin?

**Answer:** For absolute-form, the proxy determines the target from the URI in the request-line: `catalog.example.test`. The proxy must ignore the conflicting `Host` value when identifying the target and generate an appropriate `Host` if forwarding. Clients should construct consistent requests to avoid discrepancies across processing layers.

### Exercise 5 — Distinguishing Origin and Host

```http
POST /checkout HTTP/1.1
Host: payments.example.test
Origin: https://store.example.test
Content-Length: 0

```

Which hostname is the HTTP target and which is the source of the calling context?

**Answer:** The target is `payments.example.test`; the sending context's origin is `https://store.example.test`. `Origin` does not replace `Host`, and the server must still check authentication/authorization for the checkout operation.

### Exercise 6 — `:authority` over HTTP/2

A gateway receives the logical header block:

```text
:method: GET
:scheme: https
:authority: docs.example.test
:path: /guides/http?edition=2026
```

When converting to direct HTTP/1.1 toward the origin, what are the appropriate request-line and Host?

**Answer:** `GET /guides/http?edition=2026 HTTP/1.1` and `Host: docs.example.test`. The gateway must preserve the target URI's semantics when changing protocol representations.

## Key Takeaways

**Host** is the hostname or literal IP address identifying the logical server; **authority** is typically `host[:port]`; **origin** is the normalized `scheme + host + port`. HTTP/1.1 uses the mandatory **`Host`** header, while HTTP/2 and HTTP/3 represent authority primarily through **`:authority`**.

When identifying the target server, always separate **DNS/connection IP**, **TLS SNI and certificate identity**, **HTTP Host/authority**, **path/method**, and **user permissions**. Discrepancies among these layers explain many virtual hosting, redirect, caching, and proxy communication failures.

**Authoritative references:** RFC 9110 (*HTTP Semantics*: URI, origin, target URI, Host, `421`), RFC 9112 (*HTTP/1.1*: Host and request-target), RFC 9113 (*HTTP/2*: pseudo-headers), RFC 9114 (*HTTP/3*), RFC 3986 (*URI Generic Syntax*), and RFC 6454 (*The Web Origin Concept*).
