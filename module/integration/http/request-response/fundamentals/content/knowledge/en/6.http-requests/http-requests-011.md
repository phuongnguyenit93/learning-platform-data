# Separating Caller-Supplied Data from Intermediary-Added Information

When an HTTP request arrives at a Java application, you may see `Host`, `Origin`, `Authorization`, `X-Forwarded-For`, `Forwarded`, `Via`, `traceparent`, and a connection IP address. Treating all of that as “original user information” leads to flawed decisions in **routing, authorization, caching, redirects, and security**. Conversely, assuming every header starting with `X-Forwarded-` was created by a trusted proxy lets a client inject spoofed headers to trick the application.

**Core principle:** distinguish **caller-declared data**, **observations from the current connection**, **metadata added or modified by intermediaries**, and **context verified by a trusted component**. This is not merely reading header names; it is designing a **trust boundary** among clients, CDNs, proxies, gateways, and origin servers.

This lesson belongs to the **HTTP Requests** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module's goal is understanding the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, while practicing analysis of caching, redirects, content negotiation, and transport errors. This topic ties those pieces together with the question: **“Who stated this, at which hop, and what basis does the server have to trust it?”**

After this lesson, you will:

- Distinguish **caller-sent** data from **intermediary-added** data, and understand why a header can still be forged.
- Read `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `Via`, and tracing metadata within their proper scope.
- Understand the differences among **remote peer IP**, **declared client address**, **public scheme/authority**, and **authenticated identity**.
- Design trusted-proxy policies: **block bypass paths**, **strip untrusted headers**, **reconstruct metadata**, and **enforce permissions** in the right place.
- Avoid host-header poisoning, IP spoofing, open redirects, tenant confusion, token leakage, and wrong-variant caching.
- Practice inspection using HTTP, `curl`, and Java/Spring Boot.

## 1. A request can carry multiple “layers of provenance”

Suppose a browser on a user's network sends HTTPS to a CDN, the CDN forwards to a reverse proxy, and finally it reaches a Java backend:

```mermaid
flowchart LR
    U["Caller / Browser"] -->|"HTTPS request"| C["CDN / WAF"]
    C -->|"HTTP hop 2"| P["Reverse proxy"]
    P -->|"HTTP hop 3"| A["Java API"]
    U -. "Method, URI, body, many request fields" .-> C
    C -. "Forwarded metadata, trace context" .-> P
    P -. "Normalized / added metadata" .-> A
```

The application can see these groups of information:

| Group | Example | Actual source and trustworthiness |
|---|---|---|
| **Business request data** | Method `POST`, path `/orders`, query, JSON body | Created by client or influenced by intermediaries; **must validate syntax, schema, and permissions**. |
| **Caller-supplied HTTP fields** | `Accept`, `Authorization`, `Origin`, `User-Agent` | Received from HTTP request; the field name itself **does not prove** who set it. |
| **Current connection attributes** | Peer IP, TLS on proxy → app hop | Observed by the **current hop's** transport stack; not necessarily a direct connection from the end user. |
| **Forwarding metadata** | `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto` | May be added by proxies; can also be self-declared by clients if ingress fails to filter. |
| **Proxy/route metadata** | `Via`, edge identifier, internal request ID | Managed by intermediaries per policy; still requires verifying trusted source. |
| **Authenticated context** | Post-auth principal, verified tenant, validated token claims | Output of **authentication/authorization mechanisms**, not an arbitrary header value. |

Specifically, **“present in the request at the backend” does not mean “sent by the original caller”**, and **“inside the `Forwarded` header” does not mean “verified by a trusted proxy”**. Most HTTP fields can be fabricated directly by non-browser clients.

### 1.1. “Origin” has two distinct meanings

In HTTP, the **origin server** is the server ultimately responsible for the target resource. In browser security, a **web origin** is the triple **scheme, hostname, port** of a web context, such as `https://app.example.test`.

The `Origin: https://app.example.test` header describes the web origin of the context initiating the request in cases where browsers send this field; it **does not identify the receiving origin server** and **does not authenticate a user account**.

Clarifying both meanings before reading traces prevents confusing “the web page's origin” with “the backend origin” in proxy configs.

## 2. What callers typically supply: method, target, and content

A standard HTTP/1.1 request:

```http
POST /v1/orders?notify=true HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Authorization: Bearer TOKEN_REDACTED

{"sku":"sku-7","quantity":2}
```

This is a **readable logical representation**, omitting content framing. When sending real HTTP/1.1, libraries must generate byte-accurate `Content-Length` or another valid framing mechanism.

| Component | Meaning when reading request | Must verify at backend |
|---|---|---|
| `POST` | Client requests processing content per endpoint semantics | Is method supported, and is permission required? |
| `/v1/orders?notify=true` | Target URI and application parameters | Proper URL encoding, valid params, right route? |
| `Host` | Target authority in HTTP/1.1 | In valid public host allowlist and right route? |
| `Accept` | Desired **response** representation type | Which types endpoint supports; is `Vary` needed? |
| `Content-Type` | Media type of **request body** | Does body match declared type and schema? |
| `Authorization` | Credentials caller presents to origin server | Is token valid; what are issuer/audience/scopes/rights? |
| JSON body | Business payload to process | Schema, business rules, object-level authorization, transactions? |

**Never equate “caller-sent data” with “trusted data”**. Even a syntactically valid method and path can carry an unauthorized request targeting someone else's object. `Authorization` becomes useful only after the server validates credentials; a JSON body never proves an account's rights on its own.

### 2.1. Browser-managed headers are not proof of identity either

Browsers normally generate or restrict headers like `Origin`, `Referer`, `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and forbidden headers that JavaScript cannot arbitrarily set. They are useful for **browser protection, CORS, CSRF**, and describing context.

However, a CLI client or standalone HTTP tool can send identical headers. Therefore:

- `Origin`/`Referer` **are not authentication credentials**.
- `Sec-Fetch-*` are supplementary defense signals, **not an authorization mechanism**.
- `User-Agent` is a client-declared software description and easily spoofed.
- A client-supplied `X-Tenant-Id` does not prove the user has access to that tenant.

## 3. Observed peer IP vs. declared client IP

Consider three hops:

```text
Client 192.0.2.60
    → CDN 198.51.100.9
    → Reverse proxy 203.0.113.8
    → Java backend
```

These addresses belong to **documentation example ranges**, not real IPs to look up.

On the reverse proxy → Java backend hop, the connection's **remote peer** is typically **`203.0.113.8`**, because that process opened the direct connection to the backend. It **is not necessarily the end user's IP**.

A proxy may additionally send:

```http
X-Forwarded-For: 192.0.2.60, 198.51.100.9
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.test

```

Under common `X-Forwarded-For` convention, each proxy appends the peer address it received the request from to the end of the list. Yet the first entry **is trustworthy only when the network path and stripping rules are controlled**. If a caller pre-sends `X-Forwarded-For: 127.0.0.1` to an unfiltered ingress, the backend might mistake the spoofed IP for the real client IP.

### 3.1. Four values whose provenance must stay explicit

| Value | What is it? | Can it grant authorization? |
|---|---|---|
| **Remote peer IP** at backend | Direct TCP/QUIC connection partner to backend | Proves the peer of **the current network hop**, not end-user identity. |
| **Forwarded client IP** | Address declared or derived along proxy chain | Trustworthy only when the full trust-chain rules are verified. |
| **User identity** | Principal from login or validated token | Valid input for authorization, yet still requires resource-level permission checks. |
| **Tenant/account ID** | Data scope identifier | Must be bound to principal/permissions; never trust self-declared headers or queries. |

Even a real source IP can represent NAT, a corporate network, VPN, or user proxy. Even a validly sourced IP is not a unique identifier of a person.

### 3.2. Do not blindly take the first element of `X-Forwarded-For`

Suppose a malicious client sends:

```http
GET /v1/admin HTTP/1.1
Host: api.example.test
X-Forwarded-For: 127.0.0.1

```

If the edge merely appends the peer address without stripping caller-supplied headers, the list can become:

```text
X-Forwarded-For: 127.0.0.1, 192.0.2.60, 198.51.100.9
```

**The leftmost element `127.0.0.1` is an untrusted claim** here. An app with a rule “IP starting with `127.0.0.1` gets admin” is fooled if it reads the wrong source.

Two common strategies exist, depending on infrastructure:

1. **Public edge strips and rewrites metadata:** drop any caller-supplied `Forwarded`/`X-Forwarded-*` headers, then generate fresh values from the observed connection and verified info.
2. **Walk the chain using trusted proxies:** step right-to-left starting from the direct peer and rightmost hops, continuing only while the current hop is a configured trusted proxy; stop at the first address outside the trusted proxy chain.

The second strategy must handle syntax, IPv6, whitespace, malformed values, and hop-count policies. Neither “take the first element” nor “take the last element” works universally across every system.

**If the backend allows callers to connect directly bypassing ingress**, even proxy rules fail: callers can deliver forged headers straight to the backend. Lock down network paths, identify trusted peers, and enforce the trust boundary.

## 4. Standard `Forwarded` and the `X-Forwarded-*` family

### 4.1. `Forwarded` per RFC 7239

`Forwarded` is the standardized HTTP field for intermediaries to describe forwarding details. Example value:

```http
Forwarded: for=192.0.2.60;proto=https;host=api.example.test

```

Common parameters:

| Parameter | General meaning | Notes |
|---|---|---|
| `for` | Info on the peer that connected to the proxy at a hop | Can be an IP, obfuscated label, or `unknown`; not always IPv4. |
| `by` | Identifier of the proxy interface receiving the request | May be obfuscated to avoid leaking internal infrastructure. |
| `host` | Authority received at the described hop | Usable for public URLs only if source is trusted and validated. |
| `proto` | Protocol scheme observed/represented by proxy | Not proof of end-to-end TLS all the way to the backend. |

Multiple hops can be represented as **comma-separated elements**:

```http
Forwarded: for=192.0.2.60;proto=https;host=api.example.test, for=198.51.100.9

```

For IPv6, syntax requires quoting rules, e.g.:

```http
Forwarded: for="[2001:db8::17]";proto=https

```

Do not parse `Forwarded` by naive string splitting on commas and semicolons without handling quoted-strings and escapes. More importantly, **the RFC standardizes syntax, not authenticity**: a client crafting its own `Forwarded` header can still inject fake data if the gateway fails to strip it.

### 4.2. `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`

Common legacy/de facto fields:

```http
X-Forwarded-For: 192.0.2.60, 198.51.100.9
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.test
X-Forwarded-Port: 443

```

Typical meanings implemented across systems:

- **`X-Forwarded-For`**: chain of addresses appended by proxies.
- **`X-Forwarded-Proto`**: public scheme at a hop, often helping backends behind TLS termination construct HTTPS links.
- **`X-Forwarded-Host`**: public authority/hostname prior to proxy rewriting `Host`.
- **`X-Forwarded-Port`**: port associated with the public endpoint per product convention.

These are **common conventions**, with no guarantee every product generates or interprets them identically. Some stacks prefer `Forwarded`, others prefer `X-Forwarded-*`. If both appear and conflict, the application needs **a clear precedence or rejection policy** at the trust boundary; never blindly combine conflicting sources.

### 4.3. `Via` describes intermediary paths, not client authentication

Per HTTP Semantics, proxies generating or forwarding messages must handle `Via` appropriately to indicate protocol hops. Example:

```http
Via: 1.1 edge.example.test, 2 gateway.example.test

```

`Via` aids diagnosing loops, protocol versions, and proxy traversal. However:

- Not every device or hop in production exposes the full path.
- Clients can pre-add `Via` before hitting the public edge if unfiltered.
- Never use `Via` to prove user identity, admin rights, or client source IP.

Unlike `Forwarded`, `Via` mainly describes **intermediaries/protocol hops**, not a verified client identity record.

### 4.4. PROXY protocol sits outside HTTP headers

Some load balancers or reverse proxies pass the original connection address to upstreams via **PROXY protocol** (v1/v2). This is connection-layer metadata, **not a `Forwarded` or `X-Forwarded-For` field**, and works only when both ends of the connection are configured compatibly.

**Never enable trusting PROXY protocol on a public port open to arbitrary peers**: senders can forge metadata if the server fails to restrict allowed peers. Just like HTTP headers, combine **network isolation and trusted-peer allowlists**.

## 5. End-to-end fields vs. hop-by-hop fields

An intermediary forwards most request fields to the origin, yet HTTP also defines fields meant **for a single connection hop only**.

### 5.1. `Connection` and hop-by-hop fields in HTTP/1.1

Example HTTP/1.1 request:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Connection: keep-alive, X-Hop-Debug
X-Hop-Debug: edge-only
Accept: application/json

```

When forwarding, an HTTP/1.1 proxy must process `Connection` and any fields listed inside it under hop-by-hop rules. `X-Hop-Debug` here is listed for **the current hop**, not end-to-end metadata guaranteed to reach the backend.

Fields tied to connection/transfer management such as `Connection`, `Keep-Alive`, `Proxy-Connection` (non-standard though historically seen), `Transfer-Encoding`, and `Upgrade` carry special rules; **never forward them blindly**. `TE` has its own rules/restrictions—notably HTTP/2 permits only `trailers`-related usage per protocol rules.

HTTP/2 and HTTP/3 **do not use `Connection` or HTTP/1.1 connection-specific fields**; a version-translating gateway must strip or translate those fields per spec. HTTP/2/3 DATA-frame content framing differs from HTTP/1.1's `Transfer-Encoding: chunked`.

### 5.2. “End-to-end” does not mean immutable

A field like `Accept` or `Authorization` carries client-to-origin semantics, yet an intermediary can still:

- Enforce rejection or authentication policies.
- Modify certain metadata under permitted configuration.
- Handle caching, compression/decompression, and response header adjustments per HTTP rules.
- Rewrite authority/path when reverse-proxying to an internal upstream.

If the trust boundary lets an intermediary alter data, the backend must recognize **it receives the request as constructed by the intermediary**, not necessarily the exact original bytes sent by the client.

| Data type | Use it for | Do not assume |
|---|---|---|
| `Accept`/`Accept-Language` | Representation negotiation | That it is a trustworthy identity signal. |
| `Authorization` | Credentials verified by origin | That proxies never inspect, alter, or accidentally log it. |
| `Forwarded`/`X-Forwarded-*` | Routing/source metadata when controlled | Inherent authenticity just from the header name. |
| `Via` | Describing some intermediary hops | An immutable, exhaustive inventory of every device. |
| `Connection` and listed fields | HTTP/1.1 hop control | That they pass verbatim across H2/H3. |

## 6. TLS termination and public scheme/Host information

Suppose a browser calls `https://api.example.test/v1/orders`. TLS terminates at the CDN, which then speaks internal HTTP to a reverse proxy and backend:

```text
Browser ──HTTPS──> CDN ──Internal HTTP or TLS──> Proxy ──HTTP──> Backend
```

The backend observes its direct connection as **HTTP**, even though the user used **HTTPS on the public hop**. If the app looks only at its local connection scheme, it can build broken redirects:

```http
HTTP/1.1 302 Found
Location: http://api.example.test/login
Content-Length: 0

```

In a proper design, the gateway forwards public scheme metadata via a trusted mechanism:

```http
Forwarded: for=192.0.2.60;proto=https;host=api.example.test

```

Or `X-Forwarded-Proto` and `X-Forwarded-Host` per internal contract. The application can use an **explicitly configured public base URL** or metadata **validated, filtered, and normalized** by ingress to generate HTTPS links and redirects.

### 6.1. Host header poisoning and forged URLs

A non-browser client can send:

```http
GET /v1/password-reset/link HTTP/1.1
Host: attacker.example.test
X-Forwarded-Host: attacker.example.test

```

If the application builds password-reset email links from an untrusted `X-Forwarded-Host`, an attacker can cause the server to emit URLs pointing to the wrong host. This is a form of **host-header poisoning**; exact impact depends on the application and how tokens/links are used.

Countermeasures:

1. **Restrict/validate allowed `Host` values** at the edge and application against owned public domains.
2. **Strip caller-supplied forwarded host/proto headers** at the Internet-facing ingress.
3. Derive scheme/host only from **verified metadata** or **configured public base URLs** when generating sensitive URLs.
4. Validate redirect targets and never forward credentials to unapproved origins.

**`Host` is the request's authority, not a user authentication mechanism**. In HTTP/2/3, `:authority` must also be managed consistently; gateways must never trust conflicting authority fields for security decisions without validation.

### 6.2. Do not infer every hop is encrypted from `X-Forwarded-Proto: https`

`X-Forwarded-Proto: https` is merely **a claim about the scheme**. It does not prove the proxy → backend hop is encrypted, that tokens are safe from internal sniffing, or that the client truly used HTTPS if the gateway failed to verify provenance. Protecting credentials in transit requires proper TLS, mTLS, or protected internal networking on the relevant hops.

## 7. Trust boundaries: where is metadata allowed to be created?

A clear architecture:

```mermaid
flowchart TD
    U["Internet / Untrusted caller"] --> B["Public edge: trust boundary"]
    B --> C["Backend zone accepting only from trusted edge"]
    B -. "Strip caller forwarding headers" .-> D["Normalize client IP, scheme, host"]
    D --> C
    C --> E["Authenticate credentials and bind principal"]
    E --> F["Authorize on resources"]
```

Achieving this takes more than adding one line reading `X-Forwarded-For`. You must design **both metadata provenance and transport paths**:

1. **Define a single public ingress or explicit allowed ingresses.** Backends must not be reachable directly from the Internet on unfiltered ports.
2. **Restrict backends to accept connections only from trusted peers** (such as reverse proxy pools, service mesh, or properly authenticated connections).
3. **At the public edge, define which fields callers may set**, and strip/overwrite forwarding fields the backend plans to trust.
4. **Construct metadata from observed facts:** peer IP, public-hop TLS/scheme, allowlisted host, and verified values.
5. **Across multiple proxies**, each hop must know who set which field and exact append/overwrite rules; never let a proxy blindly trust unverified upstream claims.
6. **Separate identity data from authorization data:** resolve identity/tenant from authentication and check resource permissions, rather than turning “client IP/header” into admin.
7. **Log with provenance:** distinguish transport peer, trusted-chain resolved client IP, and raw untrusted headers if needed for diagnostics.

### 7.1. Example policy at a public reverse proxy

**Illustrative** snippet—not a complete hardened config for every Nginx deployment:

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    # ssl_certificate / ssl_certificate_key and TLS controls
    # must be validly configured in real deployments.

    location / {
        proxy_set_header Host api.example.test;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host api.example.test;
        proxy_set_header Forwarded "";
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://backend;
    }
}
```

Assumptions in this snippet: **Nginx is the edge directly receiving HTTPS from callers**, `$remote_addr` is truly the public peer, valid hostnames are enforced, and upstream `backend` accepts traffic only from this edge. If a CDN sits in front of Nginx, `$remote_addr` would be **the CDN's IP**, not the end user's IP; configuration would need a CDN/trusted-peer list and managed forwarding.

In Nginx, setting an upstream header to an empty string can suppress forwarding; exact syntax and behavior must be tested on the **real proxy version**. This does not automatically handle every metadata flavor (e.g., `X-Real-IP`, vendor headers, PROXY protocol, or special routing). Enforce an explicit end-to-end policy and test header spoofing.

### 7.2. Why `proxy_add_x_forwarded_for` is not automatically safe at every edge

Some proxies offer directives that **append** an address to `X-Forwarded-For` rather than **replacing** it. Appending is useful **inside a chain of trusted proxies** to preserve hops, yet at the Internet edge it preserves a caller-spoofed entry.

If the backend naively reads the leftmost entry without checking a trust chain, it picks the caller's forged IP. Hence you must explicitly decide **where to strip old chains**, **where to append**, and **how the backend walks the trusted proxy list**.

## 8. Authentication, authorization, and multi-tenancy cannot rely on forwarding headers

Suppose an app receives:

```http
GET /v1/tenants/t-99/invoices HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
X-Tenant-Id: t-99
X-Forwarded-For: 127.0.0.1

```

What **must NOT be done**:

- Granting admin because `X-Forwarded-For` is loopback.
- Allowing access to tenant `t-99`'s invoices because `X-Tenant-Id` is `t-99`.
- Trusting claims inside a JWT-shaped token without verifying signature, issuer/audience, expiration, and scopes.

What **must be done**:

1. Authenticate credentials using the system's auth mechanism.
2. Bind the principal to authorized tenants/roles.
3. Enforce permissions **on the specific object/endpoint**, regardless of whether IDs sit in path, query, body, or headers.
4. Apply IP allowlists only if genuinely needed as **an extra defense layer**, using addresses resolved from trusted network metadata.
5. Log denials with machine codes and correlation IDs, without logging secrets.

### 8.1. `Authorization` differs from `Proxy-Authorization`

`Authorization` sends credentials to the **origin server** per supported scheme. `Proxy-Authorization` targets an **authenticating proxy**, usually paired with `407 Proxy Authentication Required` and `Proxy-Authenticate`.

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

```

Proxies should not confuse credentials meant for them with origin credentials. Across multiple hops, explicitly manage which token goes to which party. Client-supplied headers become trusted identity inputs **only after verification by the intended recipient**, never simply because a proxy forwarded them.

### 8.2. `Origin`, CORS, and CSRF do not replace authentication

`Origin: https://app.example.test` describes the browser's initiating context when sent. `Access-Control-Allow-Origin` in responses determines whether JavaScript from an origin may read cross-origin responses under browser policy.

**CORS is not an access-control list of allowed users**. Non-browser HTTP clients are unconstrained by browser same-origin policy and can forge `Origin`. Conversely, cookie-authenticated apps still need **CSRF** protection on state-changing operations via SameSite, CSRF tokens, and/or origin verification per model.

## 9. Tracing and correlation IDs: who gets to choose identifiers?

To trace a request across hops, services commonly exchange observability fields:

```http
X-Request-ID: req-812
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

```

`traceparent` (W3C Trace Context) carries trace and parent span IDs to link distributed spans; `tracestate` carries vendor-specific tracing metadata. W3C `baggage` **propagates application metadata across hops**. `X-Request-ID` is a common implementation convention, not a standard authentication header.

Safety considerations:

- Callers can **proactively send** `traceparent` or `X-Request-ID`; never treat them as authentication proof.
- Ingress may **preserve or regenerate** trace IDs per policy while enforcing format/size validation. If accepting external trace IDs, mitigate ID spoofing, unwanted sampling, and tracing cost.
- `baggage` travels across services; **never put tokens, passwords, personal data, or sensitive authorization claims** into it.
- Trace IDs and request IDs are for **correlation**, not keys unlocking data access. Log/trace viewers still require authorization.
- When logging raw headers, enforce redaction, length caps, and control-character sanitization against log injection.

### 9.1. Separating raw and verified values in logs

A helpful log record might emit distinct fields:

```text
requestId=req-edge-812
traceId=4bf92f3577b34da6a3ce929d0e0e4736
transportPeer=203.0.113.8
resolvedClientIp=192.0.2.60
resolvedClientIpSource=trusted-edge-chain
authenticatedPrincipal=user-42
tenantId=t-12
httpMethod=GET
targetPath=/v1/tenants/t-12/orders
responseStatus=200
```

This is an **application-defined log format**, not standardized HTTP fields. Record `resolvedClientIpSource=trusted-edge-chain` only when a genuine trusted-proxy verification mechanism exists; never use that label to mask naively reading `X-Forwarded-For`.

IPs, account IDs, and request details can be personal data: enforce log access permissions, retention periods, and omit sensitive tokens, cookies, and bodies.

## 10. How are HTTP caching, redirects, and content negotiation affected?

### 10.1. Caches inspect target URI and variant-selecting fields

HTTP caches generally distinguish responses by **method and target URI**, combined with cache directives and request fields listed in `Vary`. Fields like `Accept`, `Accept-Language`, and `Accept-Encoding` can govern representation selection:

```http
GET /docs/start HTTP/1.1
Host: docs.example.test
Accept-Language: vi
Accept-Encoding: gzip

```

The response may carry:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=300

```

This is an **illustrative response-header snippet**, omitting the full body. `Vary` instructs caches to distinguish corresponding variants; it **does not prove whether header values came from the real caller or a proxy**.

### 10.2. Conflicting authorities can corrupt caches or redirects

If a CDN keys its cache on one host, a proxy rewrites `Host`, and the application reads an untrusted `X-Forwarded-Host` to build responses, content, cookies, or redirects can carry wrong domains. Always:

- Define the **canonical public authority** and allowed host list.
- Prevent cross-virtual-host routing or cache mixing.
- Use forwarded host/proto only after crossing a verified trust boundary.
- Never generate redirects or absolute URLs from spoofable caller fields without validation.

Some proxies add cache telemetry like `Age`, `Via`, or `Cache-Status` to responses per spec/implementation. They help observe **intermediary** handling, yet **do not prove user authentication** and vary across products.

### 10.3. Responses containing private data

When responses depend on credentials, cookies, or tenants, shared caches must obey appropriate HTTP caching rules; APIs commonly use `Cache-Control: private` or `no-store` as needed. Never assume `Vary: Authorization` alone makes it safe for every shared cache to serve user-specific responses.

If a CDN performs authentication and injects internal headers, verify that the backend **trusts those headers only over protected paths**, and ensure external clients cannot bypass the CDN and send identical headers directly.

## 11. Java/Spring Boot: read data without implicitly trusting it

### 11.1. Forwarded headers and how Spring builds URLs

In Spring Boot 3, you can configure how forwarded headers are applied. Example:

```yaml
server:
  forward-headers-strategy: framework
```

This setting tells the framework to participate in processing forwarded headers to derive public scheme/host/client metadata as supported by the version in use. **It does not authenticate proxies itself** and **does not stop callers from forging headers**. If public ingress passes `Forwarded` or `X-Forwarded-*` untouched from the Internet, enabling this strategy can cause the application to emit forged absolute URLs or read spoofed request metadata.

Other Spring Boot options include servlet container handling (`native`), framework handling, or disabling forwarded header processing. Exact property names, defaults, and scope must be checked against your **actual Spring Boot and web server versions**.

**The safest starting point is network and proxy configuration:** allow backends to receive only from trusted ingress; have ingress strip/rewrite forwarding metadata; validate host/proto; and only then enable forwarded-field handling if the app genuinely needs it.

### 11.2. `HttpServletRequest.getRemoteAddr()` depends on configuration

In servlet environments, `request.getRemoteAddr()` usually reports the peer address of the connection observed by the container. However, **filters/valves/wrappers processing forwarded headers can rewrite what this API returns to reflect a derived client address** rather than the physical peer IP.

Consequently, before naming a variable `trustedClientIp` from `getRemoteAddr()`, know which filters or native handlers are active. If you need to compare **transport peer** against **resolved client address**, log/observe at a layer that retains access to both rather than guessing after the request has been wrapped.

### 11.3. Reading headers in a controller is not authenticating headers

Spring MVC example:

```java
import java.security.Principal;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    ResponseEntity<OrderView> get(
            @PathVariable String orderId,
            Principal principal) {
        // Executes only after security filters authenticate principal.
        // Service must check authorization on orderId itself.
        if (principal == null) {
            throw new IllegalStateException(
                    "Endpoint requires authenticated principal");
        }
        return ResponseEntity.ok(
                service.findVisibleOrder(principal.getName(), orderId));
    }
}
```

`OrderService` and `OrderView` are hypothetical application types. The code emphasizes **never taking identity from caller-supplied `X-User-Id` or `X-Tenant-Id`**. In real applications, Spring Security must require authentication on the endpoint, and the service/policy layer must enforce authorization. The `IllegalStateException` branch merely illustrates never treating a null principal as a user; production APIs should return an appropriate `401` via the security chain.

### 11.4. What if a proxy passes authenticated identity via a header?

Some architectures terminate JWT/session authentication at an API gateway and inject an internal header like `X-Authenticated-User`. That pattern **can work**, under strict conditions:

1. The gateway must **strip any same-named header from callers**, including duplicate fields or variants parsed differently.
2. The backend **accepts zero direct Internet traffic**, accepting connections only from authorized/authenticated gateways.
3. The gateway → backend channel is protected under the trust model (private network, mTLS, or equivalent).
4. Identity/tenant/claims are normalized under a clear contract; the backend still enforces authorization.
5. If multiple gateways or bypass paths exist, every hop enforces the exact same policy.

Without these guarantees, a caller can send `X-Authenticated-User: admin` and deceive the backend. **A header name is never proof of authentication**.

## 12. Practice with `curl`: safe observation and spoofing tests

Examples apply only to **test servers you own or are authorized to test** at `http://localhost:8080`. Never attempt header spoofing against third-party services, and never include real tokens/cookies in shared traces.

### 12.1. Sending a normal request

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  'http://localhost:8080/v1/orders/o-149'
```

Inspect method, target URI, `Host`, status, and response fields. If traversing a proxy, compare **proxy** and **application** logs to see which fields were added or rewritten.

### 12.2. Testing caller-declared `X-Forwarded-For`

```bash
curl --http1.1 -i -v \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -H 'X-Forwarded-Proto: https' \
  'http://localhost:8080/v1/debug/request-context'
```

`/v1/debug/request-context` is a **hypothetical** endpoint that should only exist in restricted test environments and never expose sensitive metadata publicly. Verify:

- When passing through the **public edge**, are forged headers stripped or overwritten?
- Which value does the backend receive, and does it know where it came from?
- Are authentication/authorization decisions affected by `127.0.0.1`?
- Does the app generate HTTPS absolute links over a plain HTTP local connection because it trusted forged headers?

**Safe expectation:** untrusted metadata **must never grant extra privileges** or trick the app into accepting uncontrolled origins, schemes, or hosts.

### 12.3. Testing conflicting `Forwarded` and `Host`

```bash
curl --http1.1 -i -v \
  -H 'Forwarded: for=192.0.2.60;proto=https;host=unexpected.example.test' \
  'http://localhost:8080/v1/debug/request-context'
```

Do not assume that because controller output shows `unexpected.example.test`, the header is trusted. The goal is to check **whether the framework consumes forwarded host/proto** and whether ingress strips it. In public APIs, use only validated allowed public hosts for links and redirects.

### 12.4. Sending `Origin` to inspect CORS, not authentication

```bash
curl --http1.1 -i \
  -H 'Origin: https://app.example.test' \
  'http://localhost:8080/v1/public-catalog'
```

`curl` can still read the response even without `Access-Control-Allow-Origin` because **it does not enforce a browser's JavaScript CORS policy**. `Origin` is contextual info, not access permission; if an endpoint requires auth, authentication and authorization must still be enforced independently.

### 12.5. Comparing multi-hop tracing

In a test environment with an edge and backend, send a request with a client-set `X-Request-ID`:

```bash
curl --http1.1 -i \
  -H 'X-Request-ID: caller-chosen-123' \
  'http://localhost:8080/v1/orders/o-149'
```

Check whether the edge **preserves, normalizes, or replaces it with its own generated ID** per policy. Compare IDs in logs across hops. Never treat a caller-chosen `X-Request-ID` as a credential or secret key to view logs.

## 13. Practical diagnostic scenarios

| Symptom | Hypothesis and inspection steps | Do not jump to conclusions |
|---|---|---|
| Backend logs `127.0.0.1` for public clients | Spoofed `X-Forwarded-For`, wrong trusted-chain config, or local/proxy setup. | “The real caller is on localhost.” |
| Backend emits `http://...` redirects despite HTTPS site | TLS termination at proxy, missing/wrong forwarded proto or public base URL config. | “The client sent unencrypted HTTP.” |
| Redirect or email link points to unfamiliar host | Unvalidated `Host`/`X-Forwarded-Host`, flawed proxy rewrite. | “A proxy added Host so it must be safe.” |
| Only requests via CDN fail CORS | Edge alters `Origin`/response `Vary`/CORS headers, or preflight handled differently. | “The user's token is wrong.” |
| Confusing trace IDs appear in tracing | Caller set `traceparent`, gateway preserved/changed ID, differing sampling. | “Trace ID authenticates the caller.” |
| Client gets `403`, yet curl with another Origin reads data | App misuses Origin as an authorization mechanism. | “CORS is authentication.” |
| Shared cache serves mixed variants across two hosts | Wrong cache key, authority rewrite, `Vary`, or tenant cache policy. | “Just increase cache TTL.” |
| Spring `getRemoteAddr()` differs from proxy-logged socket IP | Forwarded filter/native handler rewrote effective request metadata. | “The servlet container is broken.” |
| One hop reports HTTP/2, backend reports HTTP/1.1 | Gateway performs protocol translation. | “Client and backend must share HTTP version.” |
| No HTTP status at backend | CDN/WAF/proxy blocked early, or DNS/TLS/transport failure. | “The controller must have returned `500`.” |

### 13.1. Concise investigation workflow

1. **Pick one request ID** and locate it across client, edge, proxy, and backend if correlation is enabled.
2. **Record each hop:** source peer IP, destination authority, scheme/TLS, HTTP version, path rewrites, and response origin.
3. **Separate raw input from effective context:** what the caller sent, what proxies stripped/overwrote, and what the framework derived.
4. **Check trusted proxies and network access:** confirm no bypass paths reach the backend directly.
5. **Verify authorization independently:** which auth mechanism established user/tenant, and was object access checked?
6. **Inspect caching/redirects/CORS** if direct and edge-routed paths behave differently.
7. **Redact secrets and personal data** before sharing logs or traces externally.

## 14. Scenario exercises and answers

### Exercise 1 — Where is the real IP?

Client `192.0.2.60` passes through CDN `198.51.100.9` and reverse proxy `203.0.113.8` to the backend. The app has a direct connection from `203.0.113.8`, while `X-Forwarded-For` holds `192.0.2.60, 198.51.100.9`. Is default `getRemoteAddr()` guaranteed to be the client IP?

**Answer:** No. Unless a forwarding handler rewrites the effective request, remote peer is usually the reverse proxy `203.0.113.8`. If Spring/container forwarded handling is enabled, the API may return the derived address; you must know the active configuration. Client IP is trustworthy only along a verified trusted chain.

### Exercise 2 — Spoofed header sent by caller

A caller manually adds `X-Forwarded-For: 127.0.0.1`. The backend sees loopback and grants access to the admin panel. Where is the bug?

**Answer:** The backend turned **caller-forgeable metadata** into **authorization proof**. Enforce proper authentication/authorization, trust forwarding metadata only from trusted ingress while stripping forged edge inputs, and never grant admin privileges based on a header-declared loopback IP.

### Exercise 3 — Is standard `Forwarded` always safer than `X-Forwarded-For`?

An application switches from `X-Forwarded-For` to RFC 7239 `Forwarded` and trusts every `for` value. Does that eliminate spoofing?

**Answer:** No. RFC 7239 standardizes **syntax and semantics**, not sender authenticity. Clients can still send forged `Forwarded` headers if the edge fails to filter them. Trust boundaries matter far more than the header name.

### Exercise 4 — Why do both `Host` and `Origin` appear?

Do `Host: api.example.test` and `Origin: https://app.example.test` in the same request conflict?

**Answer:** No. `Host` expresses the **target authority**, while `Origin` expresses the **initiating web origin**. They commonly differ in CORS requests; neither proves user identity.

### Exercise 5 — External HTTPS, internal HTTP

Browsers call HTTPS, the backend sees HTTP and builds `http://api.example.test/login`. Should it blindly trust `X-Forwarded-Proto: https` in the request?

**Answer:** Only when the field is set/normalized by a **trusted proxy** and cannot be spoofed or bypassed by clients. You can also configure a trusted public base URL. The header does not guarantee TLS across every internal hop.

### Exercise 6 — Which header is hop-by-hop?

An HTTP/1.1 request carries `Connection: X-Hop-Debug` and `X-Hop-Debug: edge-only`. Should a reverse proxy automatically forward `X-Hop-Debug` to the backend?

**Answer:** No. Proxies must handle fields listed in `Connection` as hop-by-hop; they do not automatically become end-to-end metadata. HTTP/2/3 also prohibit HTTP/1.1 connection-specific fields.

### Exercise 7 — Generating password-reset links

A backend uses an unverified `X-Forwarded-Host` as the hostname in password-reset links. What is the risk?

**Answer:** Callers can spoof the header to make the app generate links pointing to an attacker-controlled hostname. Enforce a host allowlist or public base URL, trusted ingress, inbound header stripping, and strict validation on sensitive links.

### Exercise 8 — Proxy injects `X-Authenticated-User`

An API gateway validates JWTs and attaches `X-Authenticated-User: user-42`. When can the backend safely use that field as identity?

**Answer:** Only when the gateway **strips matching client headers**, the backend accepts traffic solely from authorized/authenticated gateways over a protected channel, claims are normalized, and the backend enforces appropriate authorization. If callers can bypass the gateway, that field is untrusted.

### Exercise 9 — `Via` and `traceparent`

A request has `Via: 1.1 edge` and `traceparent`. Do these two fields prove who the logged-in user is?

**Answer:** No. `Via` helps describe protocol hops; `traceparent` supports correlation/tracing and can be caller-supplied. Identity must come from authentication, and permissions must be checked separately.

### Exercise 10 — Does CORS enforce authorization?

A non-browser client uses `curl` with `Origin: https://trusted.example.test` and reads responses from an unauthenticated API. Did CORS protect the API?

**Answer:** No. CORS primarily restricts **browser JavaScript reading cross-origin responses**; `curl` is not bound by browser CORS policy. Sensitive APIs must enforce independent authentication and authorization.

### Exercise 11 — Which value should logs record?

An app logs `clientIp=X-Forwarded-For[0]` and `verified=true`. Why is this error-prone?

**Answer:** The leftmost element can be forged by the caller. A `verified=true` flag is accurate only when a trusted proxy chain has been validated. Logs should distinguish transport peer, raw forwarded claims, and client IPs derived via trusted-proxy policy.

### Exercise 12 — Backend sees no CDN-level rejection

A client receives `431 Request Header Fields Too Large`, yet zero controller logs appear. Can that happen?

**Answer:** Yes. A CDN, WAF, or reverse proxy can return `431` for oversized request fields **before** the request ever reaches the backend. Inspect the response source and logs at the rejecting hop rather than assuming controllers handle every HTTP error.

## 15. Checklist for enforcing the caller–intermediary data boundary

| Verification question | Desired outcome |
|---|---|
| Is there a map of all hops and trust zones? | Client, CDN, ingress, service mesh, backend, and allowed connections are known. |
| Can the backend be reached by bypassing the edge? | No, or every path enforces equivalent controls. |
| Are client-set forwarding headers handled? | Stripped/overwritten at the edge or parsed along an explicit trusted chain. |
| Who creates `Forwarded`/`X-Forwarded-*`? | Clear contract, trusted peer list, and conflict-resolution policy exist. |
| Are transport IP and derived client IP kept distinct? | Yes; source and derivation method for each are explicit. |
| Are scheme/Host used for redirects verified? | Allowlist/public base URL and trusted TLS metadata are enforced. |
| Are hop-by-hop headers prevented from blind forwarding? | Yes; `Connection`/framing obey HTTP version rules. |
| Are tokens, cookies, and tenants protected? | Authentication, resource-level authorization, TLS, and redaction are enforced. |
| Is gateway-injected identity protected against spoofing? | Gateway strips caller headers; backend trusts only protected gateway channels. |
| Are tracing/baggage headers bounded and validated? | Format/size limits exist, carrying no secrets. |
| Are caching and CORS decoupled from auth? | Yes; `Vary`/cache policy, Origin/CORS, and user permissions are never conflated. |
| Is header spoofing tested in test environments? | Yes; caller headers cannot escalate privileges, hijack hosts, or spoof IPs. |
| Are multi-hop logs sufficient for diagnostics? | Correlation IDs, response source, and raw vs. effective context are captured. |

## Key Takeaways

**An HTTP request traversing intermediaries is no longer simply “what the client originally sent” passed untouched.** Proxies can add, strip, or rewrite metadata for routing, telemetry, caching, or connection provenance. `Forwarded`, `X-Forwarded-*`, `Via`, and tracing headers are valuable operationally, **yet a header name never creates trust on its own**.

To use intermediary-provided data for client IP, public scheme/host, or authenticated identity, you need **trusted network paths, edge stripping rules, consistent proxy configs, and independent permission checks**. Clearly separating **raw caller input**, **transport peer**, **forwarded claims**, and **verified context** keeps Java systems routing cleanly, redirecting accurately, caching safely, and resisting metadata spoofing across HTTP/1.1, HTTP/2, and HTTP/3.

**Authoritative references:** RFC 9110 (*HTTP Semantics*: target URI, HTTP fields, intermediaries, Via, authentication); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9111 (*HTTP Caching*); RFC 7239 (*Forwarded HTTP Extension*); RFC 6454 (*The Web Origin Concept*); RFC 9457 (*Problem Details for HTTP APIs*). For `traceparent`/`tracestate`/`baggage`, consult W3C Trace Context and W3C Baggage; for Spring Boot, Nginx, and PROXY protocol, verify against documentation for your exact deployed versions.
