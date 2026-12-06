# Differences between calling a server directly and calling through a gateway

You test the same API in two ways. From the internal network, `GET https://orders.internal:8443/orders/42` returns JSON in 40 ms. From the browser, `GET https://api.example/v1/orders/42` through the gateway takes 300 ms, occasionally returns `503`, includes extra security headers, and on repeat loads can appear unusually fast. Did the origin code change, did HTTP slow down, or did the gateway misbehave? **You cannot conclude from just two calls taking different paths.**

Direct-to-origin calls and gateway-mediated calls may execute the same business operation, yet **are not two identical HTTP exchanges**. Differences can arise before sending the request (DNS/TLS), when building the target (Host, path, scheme), during processing (authentication, quotas, WAF, routing, buffering), or on return (caching, compression, cookies, redirects, streaming, retries, and error mapping). A gateway can even return a response **without the current request ever reaching the origin**.

This lesson belongs to the **HTTP Intermediaries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module scope covers understanding the request–response journey across URL, method, status, headers, body, protocol version, and connection, while practicing reading messages and analyzing caching, redirects, content negotiation, and transport errors for semantically sound client–server communication. Here, we apply that knowledge to **fairly compare both paths**, pinpoint where differences arise, and avoid breaking security boundaries.

After this lesson, you will be able to:

1. Draw both journeys—**client→origin** and **client→gateway→origin**—and distinguish HTTP exchanges from connections.
2. Explain DNS, public/internal URLs, HTTP authority, `Host`, `:authority`, TLS/SNI/ALPN, and how calling by IP skews comparisons.
3. Track path/query/method rewrites, header normalization, public schemes, `Forwarded`/`X-Forwarded-*`, and trust limits.
4. Locate where authentication, rate limits, WAF, request size policies, CORS, redirects, and cookie scopes apply.
5. Explain cache hits, `304`, content negotiation, compression, request/response buffering, and SSE/gRPC streaming.
6. Analyze timeouts, `502`/`503`/`504`, health checks, connection pools, load balancing, retries, and idempotency.
7. Design controlled tests comparing HTTP requests/responses **with equivalent semantics** across both paths rather than just comparing URLs or durations.
8. Read a Java 11 example simulating gateway behavior in memory **without opening network connections**, and solve 24 practical scenarios.

## 1. Two paths: same business function, different topology

### 1.1. Calling the origin directly

~~~mermaid
flowchart LR
    C["HTTP client"] -->|"HTTPS request"| O["Origin service"]
    O -->|"HTTP response"| C
~~~

The client opens a connection to the origin endpoint, sends the HTTP request, and receives the response. **"Direct" only means bypassing the gateway under comparison**; it does not guarantee absence of DNS resolvers, NATs, firewalls, host TLS terminators, or lower-layer load balancers between client and origin.

### 1.2. Calling through a gateway

~~~mermaid
flowchart LR
    C["HTTP client"] -->|"Public HTTPS"| E["CDN / edge"]
    E -->|"Upstream HTTP"| G["API gateway"]
    G -->|"Internal HTTP"| O["Origin"]
    O --> G
    G --> E
    E --> C
~~~

The gateway path spans multiple **HTTP hops**. At each hop, an intermediary can act as **server to the downstream caller** and **client to the next backend**, with its own connection pool, HTTP version, TLS context, and timeouts.

### 1.3. Same final status does not prove identical processing

| Client observes | Direct origin | Through gateway |
|---|---|---|
| `200 OK` | Origin likely created response | Origin may have created it; CDN/cache may also return a valid stored entry |
| `401 Unauthorized` | Origin may require auth | Gateway may block upfront or forward origin 401 |
| `404 Not Found` | Origin app lacks resource at that target | Route/prefix rewrite or origin can equally cause 404 |
| `429 Too Many Requests` | Origin may rate-limit | Edge/gateway may rate-limit before origin |
| `502 Bad Gateway` | Fits only if the directly called endpoint acts as a gateway to a dependency | An intermediary can emit 502 due to upstream issues |
| `503 Service Unavailable` | Origin may be unavailable | Origin or gateway/edge may emit the response |
| `504 Gateway Timeout` | Possibly origin itself acting as gateway to a dependency | Gateway/edge may time out waiting on upstream |

There is no rule that "via gateway is always slower" or "direct is always faster": cache hits can be faster, gateways may sit closer to clients, direct origin paths may cross a WAN, or direct tests may skip expensive edge policies.

### 1.4. One call can become multiple calls

~~~text
Client request #42
  → Edge request #42
      → Gateway upstream attempt A
          → Origin instance 1: connection reset
      → Gateway upstream attempt B
          → Origin instance 2: 200 OK
  ← Client sees only 200 OK
~~~

If the gateway retries per policy, **one logical client request can trigger multiple upstream attempts**. A direct-to-origin test does not necessarily reproduce production retries, load balancers, caches, or circuit breakers. To compare fairly, log per-hop attempts.

## 2. URL, DNS, and the actual connected address

### 2.1. Public URL and internal URL differ

Architectural example:

~~~text
Public:
  https://api.example/v1/orders/42

Internal:
  https://orders.internal:8443/orders/42
~~~

These two URLs **are not the same HTTP target URI**: host, port, and path differ. They map to the same operation only because the gateway enforces a routing/rewrite contract:

~~~text
Host api.example + path /v1/orders/*
     → upstream orders.internal:8443
     → path /orders/*
~~~

If a direct test calls `/v1/orders/42` on the origin while the gateway actually forwards `/orders/42`, differing results do not prove a gateway bug; the two calls hit **different application endpoints**.

### 2.2. DNS resolution is part of the journey

~~~text
Public DNS:
  api.example → edge IP / traffic management

Private DNS/service discovery:
  orders.internal → one or more origin endpoints
~~~

DNS can return different addresses by network, geography, split-horizon DNS, and policy. Edges may also pick backends via service discovery rather than DNS alone. A "direct origin" test should record the **actual connected IP address**, not just the displayed hostname.

### 2.3. Calling by IP is not equivalent to calling by hostname

~~~bash
# Call using configured hostname:
curl -v https://api.example/health

# Changing the URL to an IP alters URI host and can change SNI/Host behavior:
curl -v https://203.0.113.10/health
~~~

`203.0.113.10` is a documentation example IP (not a live endpoint to call). Putting an IP in the URL host changes `Host`/`:authority`, and virtual-host certificates may not match. Hence a `404`/`421`/TLS error when calling an IP **does not prove** the API hostname suffers the same error.

### 2.4. Testing a specific address while keeping the hostname intact

In **authorized environments that you own**, you can use:

~~~bash
# Illustrative only: pin api.example:443 to a test IP.
# Preserves URL host, HTTP Host, and TLS hostname validation for api.example.
curl --resolve api.example:443:203.0.113.10 \
  https://api.example/health
~~~

`--resolve` instructs curl to use the specified address for that hostname/port in the request. Still, **that does not guarantee the test origin's certificate is valid for `api.example`**, nor that firewalls/routes allow direct access. Never use `-k`/`--insecure` to "fix" tests: it skips TLS identity checks and makes security comparisons invalid.

### 2.5. `--connect-to` changes connection destination without altering URL identity

~~~bash
# Illustrative on authorized test infrastructure.
curl --connect-to api.example:443:origin.test.internal:8443 \
  https://api.example/health
~~~

This connects to another destination while keeping curl's public URL semantics per tool rules. It still depends on DNS, TLS, certificates, routes, and networks; it is not a universal "bypass gateway switch" regardless of architecture. **Never attempt to bypass production gateways** when policy mandates public ingress.

### 2.6. DNS caching and connection reuse can mask changes

HTTP clients and proxies can cache DNS or reuse open connections. Updating a DNS record does not force every next request to switch IPs instantly. During tests, record:

- Resolved IP and DNS source.
- Local/remote socket endpoints when available.
- TLS SNI/certificate identity.
- Actual connection HTTP version.
- Whether the connection was fresh or reused.

Never assume "DNS updated, so every backend instance immediately gets traffic" while connection pools, TTLs, and service discovery still hold stale state.

## 3. Host, authority, virtual hosting, and route selection

### 3.1. H1 request target and Host

Public request:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Accept: application/json

~~~

The gateway selects a service from the validated target/route context. Upstream H1 can be:

~~~http
GET /orders/42 HTTP/1.1
Host: orders.internal:8443
Accept: application/json

~~~

This is **valid** when route rewriting is configured that way. Calling `orders.internal` directly while sending `Host: api.example` can fail at the origin virtual host even while the gateway path works cleanly.

### 3.2. H2/H3 use pseudo-headers

~~~text
Inbound H2 request (decoded field representation):
  :method: GET
  :scheme: https
  :authority: api.example
  :path: /v1/orders/42
  accept: application/json
~~~

This is a logical description, **not H2/H3 wire format**. The gateway can build an H1 origin-form request or H2/H3 upstream request depending on target protocol. `:authority` and `Host` must not be chosen arbitrarily from conflicting headers; validation is required to prevent host confusion, cache poisoning, and cross-tenant misrouting.

### 3.3. Virtual host and TLS SNI are not quite the same thing

A TLS connection carries **SNI** during the handshake; an HTTP request carries `Host` or `:authority` identifying target authority. Certificates/connections can serve multiple hosts under right conditions, yet **HTTP authority must still be checked per request**.

Example direct route failure:

~~~text
SNI = api.example
HTTP Host = orders.internal
Origin certificate valid only for orders.internal
~~~

To know whether failure struck TLS or HTTP routing, inspect TLS handshake/peer validation separately alongside any HTTP status. `421 Misdirected Request` can appear when a server cannot serve the requested origin on the current connection.

### 3.4. Origins need public host to build absolute URLs

A backend application may emit:

~~~http
HTTP/1.1 302 Found
Location: https://orders.internal:8443/login
Content-Length: 0

~~~

If this escapes to the Internet, the internal host leaks and redirects fail. Backends/gateways need a trusted contract for **public scheme/host** to build `Location` and cookies properly; never fix it by blindly trusting client-sent `X-Forwarded-Host`.

### 3.5. Route matching can evaluate multiple factors

Gateways can match on:

| Component | Example |
|---|---|
| Host / authority | `api.example` |
| Path prefix | `/v1/orders/` |
| Method | `GET` vs `POST` |
| Verified header | Tenant/locale per contract |
| Query | `include=items` |
| Version/path convention | `/v2/...` |
| Weight/experiment | Split backend A/B per policy |

Direct calls skip this routing table; hitting one origin instance directly does not prove the gateway picks the **same instance** or the **same API version**.

## 4. TLS, ALPN, and HTTP versions can differ at every hop

### 4.1. Comparing connections

~~~text
Direct path:
  Client --TLS/TCP (H1 or H2)--> Origin

Gateway path:
  Client --QUIC/TLS (H3)--> CDN
  CDN --TLS/TCP (H2)--> Gateway
  Gateway --TLS/TCP (H1)--> Origin
~~~

Public HTTPS does not guarantee the backend also speaks HTTPS; that is an architectural/security decision. Secure systems need proper peer authentication and transport protection on each hop, especially when carrying credentials and private data.

### 4.2. HTTP protocol version is **per-hop**

| Connection | Example version | Who confirms it? |
|---|---|---|
| Browser↔CDN | H3 | QUIC/ALPN/connection telemetry at edge/client |
| CDN↔gateway | H2 | CDN outbound + gateway inbound telemetry |
| Gateway↔origin | H1 | Gateway outbound + origin inbound logs |
| Client↔origin direct | H2 or H1 | Client/origin in direct test |

Never infer the gateway→origin version from client-side `Via` or from running `curl --http2` against the public endpoint. H2 uses HPACK/binary frames and DATA streams; H3 uses QPACK/QUIC; H1 uses text start-lines and separate content framing.

### 4.3. TLS termination differs from TCP passthrough

An HTTP-aware L7 API gateway can inspect fields, verify auth, route, and emit outbound HTTP requests. An L4 load balancer **passing encrypted traffic through** cannot read HTTP content inside TLS to rewrite paths or add headers unless it performs termination/decryption.

Never call every proxy or load balancer an HTTP gateway. Not knowing the active layer leads to blaming the app for TLS or routing failures.

### 4.4. Internal mTLS does not replace public user authentication

A gateway may use mTLS to prove **gateway service identity** to the origin. That does not mean every end user may call every API. Origin/gateway still require user/tenant authentication and authorization or service-to-service policies.

### 4.5. Direct TLS failures can appear before HTTP

A direct client rejecting the origin certificate raises a TLS exception **with no `502` status**. Along the gateway path, the gateway can hit that same TLS error on the upstream hop and return an HTTP 5xx to the client (mapping depends on implementation). Two different observations arise because **the failing party and ability to emit an HTTP response differ**.

### 4.6. H3 discovery and fallback

Public edges can advertise `Alt-Svc` or use matching discovery mechanisms so clients speak H3/QUIC. If QUIC is blocked or unsupported, clients fall back to H2/H1 per policy. That does not touch the origin backend. Distinguish "client fell back on public protocol" from "gateway downgraded upstream protocol" when reading logs.

## 5. How gateways transform requests

### 5.1. Typical steps

~~~mermaid
flowchart TD
    A["Receive public request"] --> B["Validate HTTP syntax, authority, headers"]
    B --> C["TLS/identity/auth/rate/WAF policies"]
    C --> D["Match route and pick upstream"]
    D --> E["Rewrite path/authority if contract permits"]
    E --> F["Translate version & hop-by-hop headers"]
    F --> G["Read/buffer/stream request body"]
    G --> H["Send request upstream"]
~~~

This is a **logical** diagram, not a rigid internal sequence mandated across all products. Some checks run chunk-by-chunk or post-routing. What matters is that any step can **halt a request before the origin** or alter the representation the origin receives.

### 5.2. Path prefix stripping

~~~text
Client:
  GET /api/v1/products/123

Gateway:
  matches prefix /api
  upstream request path: /v1/products/123

Origin controller:
  GET /v1/products/{id}
~~~

If a direct call requests `/api/v1/products/123`, the origin may return `404` even though the gateway returns `200`. Check the gateway's **upstream request path** rather than assuming public paths match app routes.

### 5.3. Query preservation and encoding

~~~text
Public:   /search?q=a%2Bb&sort=new
Upstream: /search?q=a%2Bb&sort=new
~~~

`a%2Bb` holds a percent-encoded plus sign. If a proxy decodes and re-encodes inaccurately or normalizes paths/queries carelessly, downstream apps receive altered values. Tests must go beyond visually comparing strings: verify parsing/encoding rules, duplicate query params, and whether parameter order matters to the app.

### 5.4. Method must not change arbitrarily

~~~http
POST /v1/orders HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Length: 17

{"amountCents":1}
~~~

A gateway converting H1→H2 or rewriting paths **must not turn POST into GET**. Method changes can happen when a client follows certain redirects per redirect semantics, yet that is **a separate HTTP request**, not normal gateway protocol translation.

### 5.5. Hop-by-hop fields must be handled

~~~http
Connection: keep-alive, X-Debug-Hop
X-Debug-Hop: only-on-this-connection
Keep-Alive: timeout=5
~~~

Gateways must process `Connection` options and omit hop-local fields when forwarding, never copying them straight into regular H2/H3 fields. `Authorization`, `Accept`, `Content-Type`, and `Cache-Control` can retain end-to-end semantics per rules/policy, though **need not all be copied verbatim** if the gateway performs contracted authentication or transforms.

### 5.6. Responses can also be transformed

A gateway may:

- Add security/correlation headers.
- Intentionally rewrite `Location` to the public origin.
- Add or remove headers per policy.
- Compress/decompress response bodies.
- Cache or return stale responses when permitted.
- Replace error body formats when it **generates** an error response itself.

If the body changes, update `Content-Length`, `Content-Encoding`, `Vary`, validators/ETags, and byte-range semantics where applicable. Never change content while leaving stale length metadata behind.

## 6. Forwarded, X-Forwarded-*, Via, and trust boundaries

### 6.1. Direct origins typically see the client (or NAT) as peer

Direct call:

~~~text
Client connection → Origin
Observed peer at origin = IP of inbound connection
~~~

The IP seen by the origin may be a NAT or network proxy IP, not necessarily the user's device. Via gateway:

~~~text
Client → CDN → Gateway → Origin
Observed peer at origin = Gateway or sidecar peer
~~~

Thus **the direct peer IP at the origin differs from "original end-user IP."** If an app rate-limits or logs from socket remote addresses without understanding topology, direct and gateway paths behave differently.

### 6.2. `Forwarded` per RFC 7239

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

This records prior-hop attributes declared by intermediaries. `proto=https` is a scheme, **not** proof of HTTP/2 or H3; `host=api.example` helps backends learn public authority when supplied by trusted ingress.

### 6.3. X-Forwarded-* are common conventions

~~~http
X-Forwarded-For: 198.51.100.77
X-Forwarded-Proto: https
X-Forwarded-Host: api.example
~~~

These names are widely used yet **lack a single uniform trust algorithm across all products**. Internet clients can send them too; edges must strip/normalize or apply clear trust-chain rules before backends rely on them.

### 6.4. `Via` is neither remote IP nor trace ID

~~~http
Via: 3 cdn-edge, 2 api-gateway
~~~

`Via` records forwarding intermediaries and **received protocols** per HTTP semantics, not authenticating service identity or caller IP. Entries may use pseudonyms to hide topology; request and response Via can differ in order.

### 6.5. Trusted proxy chains

| Data | What can it be used for? | Trust requirement |
|---|---|---|
| Socket peer address | Peer address of the current hop | Available from transport/socket context |
| TLS client certificate | Identity of mTLS peer | Proper validation and authorization |
| `Forwarded: for` | Prior client node info | Only across trusted proxy chains and policies |
| `X-Forwarded-For` | Conventional prior-IP chain | Requires ingress normalization and trusted hops |
| `Via` | Forwarding/received protocol info | Not authentication |
| `traceparent` | Correlating distributed spans | Not a bearer token |
| `X-Request-ID` | Conventional correlation | Validate/replace untrusted input |

### 6.6. A very real security flaw

~~~http
GET /admin HTTP/1.1
Host: api.example
X-Forwarded-For: 127.0.0.1
X-Forwarded-Host: admin.internal
X-Forwarded-Proto: https

~~~

If gateway/backend trust client-declared fields to assume the request came from localhost or holds admin rights, attackers bypass security boundaries. **Routing through a gateway only protects you if the gateway actually enforces trust policies**; adding a proxy alone creates no trustworthiness.

## 7. Authentication and authorization: where are they checked?

### 7.1. Direct origins can use different mechanisms from public APIs

Example:

~~~text
Direct:
  Developer → orders.internal
  Auth: mTLS service identity / internal token

Gateway:
  Browser → api.example → gateway → orders.internal
  Auth: public OAuth/Bearer token at gateway
  Upstream: service credential or trusted principal assertion
~~~

The two paths can enforce **different authentication contracts**. A token with public audience `api.example` may not be accepted directly by the origin; an internal service token should never be handed to browsers. Getting `401` directly while getting `200` through the gateway **does not prove the gateway bypassed auth**.

### 7.2. `Authorization` and `401` challenges

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

The gateway can verify the token (issuer, audience, expiry, scope, signature) and then:

1. Forward the token if the origin is permitted and contracted to accept it.
2. Swap it for an upstream service credential per policy.
3. Pass a principal/claims assertion over a trusted, protected channel validated by the origin.
4. Reject the request before the origin if invalid.

Illustrative response:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

~~~

`401` can come from either origin or gateway. Identify the **response producer** before debugging passwords/tokens. When a policy understands identity yet denies permission on the resource, `403 Forbidden` applies, though never infer the 401/403 split solely from middleware names.

### 7.3. `407 Proxy Authentication Required` differs from `401`

A forward proxy can require `Proxy-Authorization` and emit `407`/`Proxy-Authenticate` per HTTP semantics. That differs from a reverse API gateway verifying a resource server's Bearer token. Never copy `Proxy-Authorization` across upstream hops as end-user login credentials.

### 7.4. Gateways can add service identity, yet must prevent spoofing

For example, a gateway authenticates a user and passes:

~~~http
X-Authenticated-Subject: user-42
~~~

This is an **illustrative header**, not a standard self-authenticating header. If clients can send it directly, trusting backends suffer impersonation. Public edges must strip forged inputs, gateways must emit assertions only over **authenticated connections/channels**, and origins must verify the trust boundary.

### 7.5. Security context across redirects

If a public API returns `307`/`308` to another origin, clients can create new requests preserving method/body. Never auto-forward Bearer tokens/cookies to a new hostname without checking credential scope policies. An endpoint allowed to receive a token directly does not make cross-origin redirects through a gateway safe for that token.

### 7.6. Debugging auth differences

| Direct vs gateway | Hypotheses to check |
|---|---|
| Direct `401`, gateway `200` | Gateway authenticated user and supplied upstream service credential |
| Direct `200`, gateway `401` | Public token missing/wrong audience/scope, or gateway requires separate auth |
| Direct `403`, gateway `200` | Differing policies/identities/routes; verify rather than assuming a bypass |
| Gateway `403`, origin has no log | WAF/access policy blocked before upstream |
| Same token, different results | Audience, issuer, clock skew, proxy stripping, casing/encoding, scopes |

Never "fix" mismatches by turning off gateway auth to match direct calls; enforcing the public security boundary is the gateway's job.

## 8. Rate limits, WAF, size limits, and other admission policies

### 8.1. Gateways can reject while the origin stays healthy

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: POST /v1/orders
    Note over G: Rate limit / WAF / body cap
    G-->>C: 429 / 403 / 413 depending on trigger
    Note over O: Never receives request
~~~

Direct origin calls can succeed because **they skip those gateway policies**. That can be intended behavior. If security mandates all external traffic pass through the gateway, allowing direct Internet reachability to the origin is the vulnerability to close.

### 8.2. `429 Too Many Requests`

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

~~~

Gateways can enforce quotas per verified API key, tenant, route, or observed peer source, whereas direct origins may not. `Retry-After: 30` suggests a 30-second wait; **it never authorizes auto-replaying side-effectful POSTs**.

### 8.3. `413`/`414`/`431` across layers

| Status | Limit type | Why do direct and gateway differ? |
|---|---|---|
| `413 Content Too Large` | Request content | Edge body cap 10 MiB vs origin 100 MiB |
| `414 URI Too Long` | Request-target URI | Gateway rewrite adds prefix or edge has shorter URI cap |
| `431 Request Header Fields Too Large` | Header section | Oversized cookie/JWT/trace baggage; differing H2 field limits |
| `429 Too Many Requests` | Quota/rate | Gateway enforces tenant quota, direct origin does not |
| `503 Service Unavailable` | Service unavailable/overload | Gateway no healthy upstream/full queue vs origin self-reply |

Do not lump every "request too big" case into `413`. HTTP header compression (HPACK/QPACK) also does not remove decoded header size limits.

### 8.4. WAF inspection and body buffering

A gateway scanning the entire request body before the origin sees it buffers the body in RAM/disk first. Direct call:

~~~text
Client → Origin: body stream starts immediately
~~~

Via gateway:

~~~text
Client → Gateway: reads full body + WAF scan
                      ↓
                 Origin receives later
~~~

So origin logs appearing late need not mean the origin is slow. Still, the gateway needs body caps, disk quotas, timeouts, and safe handling of sensitive payloads.

### 8.5. WAFs can alter response status and body

A WAF may return `403` or a custom error response when triggered, with no guarantee all rules emit the same status. An HTML challenge/error page from a CDN where the client expects origin JSON triggers JSON parser errors regardless of 4xx/5xx status. Inspect **response `Content-Type`/producer**, instead of blindly parsing every body as JSON.

### 8.6. Firewalls, allowlists, and network-layer mTLS

Internal origins often accept only gateway IPs or mTLS identities. Direct calls from developers hit TCP refused or TLS failures while the public gateway succeeds. That can be sound design, not an origin outage. Never punch holes in allowlists or expose origins to the Internet just to make direct debugging easier.

## 9. Caching/CDN: when the gateway replies without the origin knowing

### 9.1. Two paths with different outcomes

~~~mermaid
flowchart TD
    C["Client GET /docs"] --> E["CDN"]
    E --> H{"Usable cache entry?"}
    H -->|"Fresh hit"| R["CDN serves cached response"]
    H -->|"Miss / needs validation"| G["Gateway"]
    G --> O["Origin"]
    O --> G
    G --> E
    E --> R
    R --> C
~~~

Receiving `200` from a cache hit while the origin returns `503` to fresh calls **can be completely valid** under HTTP caching rules. Check whether requests actually reached the origin.

### 9.2. `Cache-Control`, `Vary`, and representation variants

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
Cache-Control: public, max-age=120
Vary: Accept-Language, Accept-Encoding

~~~

Caches evaluate target URI, method, freshness, and `Vary` fields when picking representations. A direct curl test sending different headers than a browser through the gateway can receive a different body **even with `200` on both**. Never call that cache poisoning when two calls simply requested different valid languages/encodings.

### 9.3. `304 Not Modified` and conditional requests

~~~http
GET /docs HTTP/1.1
Host: docs.example
If-None-Match: "v42"

~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "v42"

~~~

Gateways/caches revalidate using `ETag`, `Last-Modified`, and policy. A client holding a cached representation renders a logical 200 payload even though the wire exchange returned `304`. When comparing direct vs gateway, separate **wire status**, **cache state**, and **application body**.

### 9.4. Cache hits must obey authorization

User- or tenant-specific responses must never be reused from shared caches in violation of `Cache-Control`, HTTP caching rules, or auth scopes. `private`/`no-store` carry distinct meanings; a CDN must never serve user A's order to user B solely because URLs match.

### 9.5. Stale-if-error during upstream failures

A cacheable response may carry the extension:

~~~http
Cache-Control: public, max-age=60, stale-if-error=300
~~~

Supporting caches meeting conditions can serve stale responses during the error window. Browsers seeing `200` while the origin returns `503` **do not prove the outage cleared**. Never assume all CDNs support `stale-if-error` or that every response is cacheable.

### 9.6. `Age` and `Cache-Status`

`Age` (RFC 9111) and `Cache-Status` (RFC 9211) when implemented help reveal cache behavior. Still, intermediaries can alter or strip response headers; **trusted CDN logs** combined with origin request ID correlation remain stronger evidence than any single header.

### 9.7. Buffering is not caching

A gateway can buffer responses to compress or scan **without storing them for later requests**. Conversely, cache hits serve rapidly without hitting the origin. `Cache-Control: no-cache` is not a general switch turning off proxy response buffering; it carries specific HTTP caching semantics.

## 10. Content negotiation, compression, and response transforms

### 10.1. Clients state representation preferences

~~~http
GET /reports/42 HTTP/1.1
Host: api.example
Accept: application/json
Accept-Encoding: gzip, br
Accept-Language: vi

~~~

Origins select representations using `Accept`, `Accept-Encoding`, and `Accept-Language` per contract. Direct curl tests omitting those headers can differ in **content type, language, content encoding**, or even receive `406` if no acceptable variant exists.

### 10.2. Gateways can compress responses

Direct origin:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9

{"id":42}
~~~

Through gateway:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

~~~

In the second case, the real body must be **valid gzip-encoded bytes** matching the header. Because compressed bytes differ in size from raw JSON, `Content-Length: 9` must not be kept intact once invalid. HTTP clients auto-decompressing gzip show identical JSON in the UI despite different wire bytes.

### 10.3. H1 chunked differs from `Content-Encoding`

~~~http
Transfer-Encoding: chunked
Content-Encoding: gzip
~~~

`chunked` is HTTP/1.1 transfer framing; `gzip` is representation coding. A gateway translating H1→H2 **dechunks and emits DATA** over H2 while keeping gzip content intact. Never strip `Content-Encoding` solely because the protocol version changed.

### 10.4. Gateways decompressing or transcoding charsets

If a proxy actually decompresses, recompresses, or transforms a representation:

- `Content-Encoding` must match outbound content.
- `Content-Length` must be recomputed or omitted per protocol/framing.
- `Content-Type`/charset must reflect actual data.
- Strong `ETag`/digests and byte-range semantics may need updates.
- `Vary` and shared-cache behavior must remain accurate.

Do not expect byte-for-byte identical responses to verify functional equivalence; compare **decoded semantic content** alongside metadata/representation contracts.

### 10.5. Common confusion in JSON parsing

Client gets `200`, yet its JSON parser throws unexpected token `<`. A gateway/WAF/CDN may have served an **HTML error/challenge page** instead of origin JSON, or the client mis-decoded content encoding. Check `Content-Type`, actual decoded body, response producer, and wire status before blaming the app's JSON serializer.

### 10.6. Header casing and duplicate fields

HTTP field names are case-insensitive; H2/H3 transmit lowercase. A gateway can normalize `Content-Type` to `content-type` without changing semantics. Yet it **must never lowercase credential tokens**, fold `Set-Cookie` improperly, or arbitrarily resolve conflicting duplicate `Content-Length` headers—bugs that break auth and desynchronize messages.

## 11. Differences in request buffering and upload behavior

### 11.1. Direct requests can reach the origin incrementally

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Origin
    C->>O: POST headers + chunk A
    O->>O: Starts reading/validating body
    C->>O: Chunk B
    C->>O: Chunk C (end)
    O-->>C: Final response
~~~

Direct uploads let the origin start reading initial bytes before the client finishes sending the file. Still, streaming is not guaranteed by every framework/client: an app can buffer the whole body before invoking its handler.

### 11.2. Through a gateway, full requests may be buffered

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: Headers + chunk A
    C->>G: Chunk B, C ... EOF
    Note over G: Buffer body + WAF/quota/checksum
    G->>O: Begins forwarding after full receipt
    O-->>G: Response
    G-->>C: Response
~~~

A browser upload bar hitting 100% **does not prove the backend received 100%**. It may reflect only client→edge progress before WAF scanning, disk spooling, or upstream delivery.

### 11.3. `Expect: 100-continue` and large uploads

~~~http
POST /uploads HTTP/1.1
Host: api.example
Content-Length: 52428800
Expect: 100-continue

~~~

Senders can use `Expect: 100-continue` to avoid wasted uploads when appropriate, yet interim `100 Continue` **does not guarantee final success**. Clients can also start sending the body after a timeout depending on HTTP implementation. Gateways must still enforce limits/timeouts rather than trusting clients to wait for 100.

### 11.4. H1 chunked is not resumable upload

`Transfer-Encoding: chunked` only frames H1 messages chunk by chunk. It creates no upload session IDs, offsets/checkpoints, or application-level part acknowledgments. Resuming after network failures requires an explicit application upload protocol with idempotency and integrity checks.

### 11.5. `413` at the gateway but not at the origin

Edge caps at 20 MiB; origin caps at 100 MiB. A 30 MiB upload gets blocked at the edge with `413` **before reaching the origin**, even though direct origin calls succeed. Document **per-hop limits** and what they measure (encoded vs decoded bytes) — raising the origin limit will not change the edge.

### 11.6. Which layer decompresses the request body?

A tiny compressed body can expand massively when decompressed by the backend. Gateways may inspect compressed or decoded content per policy; origins enforce their own decoded body caps. Direct/gateway differences can come from **pre- vs post-decompression sizes**, not just `Content-Length` byte counts.

## 12. Response buffering, SSE, and streaming across layers

### 12.1. Origin emits early, client receives late

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: GET /events
    G->>O: GET /events
    O-->>G: Response headers + event A
    O-->>G: Event B after 1s
    O-->>G: Event C after 1s
    Note over G: Accumulate response per policy
    G-->>C: A, B, C all together
~~~

Direct origin calls show events A/B/C arriving one per second; gateway calls may deliver all three at once due to **response buffering**. Still, treat that as a hypothesis until verified: missing app flushes, compression, client parsers, and network backpressure can cause identical symptoms. Measure timestamps at **origin, gateway, edge, and client**.

### 12.2. SSE with `text/event-stream`

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Transfer-Encoding: chunked

~~~

After decoding H1 framing, logical SSE bodies look like:

~~~text
event: progress
data: {"percent":25}

event: progress
data: {"percent":50}

: keepalive

~~~

SSE event boundaries do not equal H1 chunk boundaries. `Cache-Control: no-cache` carries caching semantics; it **does not disable response buffering on every proxy**. Gateways need flush policies tailored for streaming responses.

### 12.3. gRPC streaming

Standard gRPC uses HTTP/2; responses carry H2 `:status: 200`, DATA containing gRPC-framed messages, and trailing metadata:

~~~text
grpc-status: 0
~~~

Calling a gRPC backend directly over H2 succeeds, while calling through a gateway translating to H1 without gRPC streaming/trailer support fails or drops metadata. Never equate "HTTP 200 == RPC success" before processing gRPC status/trailers; never copy raw H2 frames into an H1 response body and call it valid translation.

### 12.4. WebSocket and CONNECT

H1 WebSockets use `Upgrade`/`101 Switching Protocols`, while H2/H3 use extended CONNECT when supported. Gateways need matching tunnel/upgrade semantics. When direct WebSockets work while the public gateway returns `400`/`404`/`502`, inspect routing, WebSocket support, header policies, or idle timeouts rather than blaming WebSocket app code alone.

### 12.5. Stream timeouts must be separated

| Timeout | Meaning | Can direct/gateway differ? |
|---|---|---|
| Time to response headers | Waiting for initial status/headers | Yes, extra queue and upstream connect |
| Time to first body/event | Waiting for first business data | Yes, due to buffering/flushes/compression |
| Response body idle | Interval with no counted activity | Yes, each hop enforces its own |
| Absolute request deadline | Total request duration | Yes, gateway has its own timer |
| Connection idle/keepalive | Managing idle connections | Yes, distinct pools |

Heartbeats reset idle timeouts if forwarded, yet **never defeat absolute deadlines**. Once the gateway sends `200` and partial body and the upstream resets, it cannot swap the final status to `504` on the same response; clients see incomplete/reset streams.

### 12.6. Backpressure on the response path

~~~text
Origin produces 10 MB/s
      ↓
Gateway receives 10 MB/s
      ↓
Client reads only 1 MB/s
~~~

The gateway must pace the producer via network/HTTP flow control or bounded buffers; unbounded buffering fills memory or disk. HTTP/2 flow-control windows and QUIC/H3 flow control pace data per stream/connection, yet **do not guarantee immediate flushing of application events**.

## 13. Connection pools, multiplexing, load balancing, and health checks

### 13.1. Direct clients pick one origin; gateways distribute across multiple instances

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway"]
    G --> A["Origin A"]
    G --> B["Origin B"]
    G --> D["Origin C"]
~~~

A direct test to instance A does not represent a gateway balancing across A/B/C. If only instance B is misconfigured, public calls fail intermittently while direct tests to A always return 200. Log **`selected_upstream_instance`**, not just cluster name.

### 13.2. Healthy differs from reachable and ready

An origin may have:

- An open TCP port while the HTTP handler is not ready yet.
- Readiness false due to DB/dependency issues.
- A TLS certificate mismatching gateway SNI.
- A health-check path requiring different auth or Host.
- Active graceful draining rejecting new requests.

A gateway can mark all endpoints unavailable and emit local `503` even while you directly hit a different health endpoint and get 200. Compare **health-check protocol/Host/path/credentials** and actual routing, not just CPU.

### 13.3. Gateways maintain separate connection pools

~~~text
Client → Gateway:
  1 HTTP/2 connection, many concurrent streams

Gateway → Origin:
  10 H1 keep-alive connections (example)
~~~

H2/H3 multiplex many streams; H1 persistent connections reuse connections over time without H2/H3-style multiplexed streams. Gateways manage queues, pool caps, active requests, and per-stream flow control. `max_connections=10` does not mean 10 requests/s or 10 users.

### 13.4. Long-lived streams hold slots

SSE/gRPC streaming/WebSockets hold connection/stream slots far longer than unary JSON APIs. Gateways may enforce concurrent stream quotas and graceful draining differently from direct origins. Public `503`s can stem from queue/concurrency saturation while origin worker CPU stays low.

### 13.5. Circuit breakers and outlier ejection

A gateway can temporarily eject a backend from its pool based on health/error policies. If all instances eject or the circuit opens, the gateway returns `503` without dialing upstream. Direct calls to one instance can succeed simultaneously because the two tests follow **different policy decisions**.

### 13.6. Load balancing and session affinity

An app storing session state in one instance's memory works when calling A directly, yet loses sessions when the gateway balances A→B. The durable fix is proper shared session/state design—or affinity with known trade-offs—**never blaming the gateway for randomly mutating cookies** before checking connection/user/session routing.

### 13.7. Graceful shutdown and deployments

When an origin drains, the gateway stops sending new requests there and finishes in-flight requests within budget. H2 `GOAWAY`, H3 GOAWAY/QUIC close, and H1 connection-close differ in semantics. A direct test may still sit on an old connection to a shutting-down instance while the gateway already shifted to new instances.

## 14. Timeouts and latency: gateways add hops yet can also cut latency

### 14.1. Break down phases instead of staring at one number

~~~text
Direct:
  DNS → TCP/QUIC connect → TLS → send request → origin → response

Gateway:
  DNS → client-edge TLS → edge queue/validation
      → edge-gateway connect/TLS → gateway routing/WAF
      → gateway-origin connect/TLS → origin
      → gateway response transform/cache → edge → client
~~~

A gateway path adds phases, yet **connection reuse, edge proximity, cache hits, and compression** can lower total duration for many requests. Never assert "through a gateway is always slower" unconditionally.

### 14.2. Illustrative timeline

~~~text
Client t=0 ms:   starts public request
Edge   t=20 ms:  receives request headers
Gateway t=35 ms: receives request
Gateway t=45 ms: picks upstream
Origin  t=75 ms: starts processing
Origin  t=120 ms: response ready
Edge    t=145 ms: receives response
Client  t=170 ms: receives response
~~~

A direct test on the same origin taking 45 ms **does not prove a 125 ms gateway bug**; the two tests differ in network paths, TLS/queues, origin instance, and cache state. Only controlled testing with per-hop spans isolates where time went.

### 14.3. Which timeout expired?

| Timeout | Where enforced | Common symptom |
|---|---|---|
| Client connect timeout | Client→public or client→origin | Local exception, possibly no HTTP status |
| Edge request body read timeout | Edge reading upload | Client cut off/blocked before origin |
| Gateway upstream connect timeout | Gateway→origin | Gateway may return 5xx per policy |
| Gateway response-header timeout | Gateway waiting on origin headers | Can emit `504` if uncommitted |
| Response body idle timeout | Origin→gateway→edge→client | Stream reset/close after headers |
| Absolute deadline | Single hop or end-to-end | Expires despite active traffic |
| Pool queue timeout | Gateway waiting on slot | `503`/timeout per policy |

### 14.4. `408` differs from `504`

`408 Request Timeout` applies when a server receives no complete request message in time per HTTP semantics. `504 Gateway Timeout` means a gateway received no timely required upstream response. A client-local timeout before receiving any HTTP response **never turns itself into a wire `504`**.

### 14.5. Consequences when outer timeouts are shorter than inner timeouts

~~~text
Client total deadline = 6 s
Edge wait gateway = 8 s
Gateway wait origin = 10 s
Origin handler deadline = 12 s
~~~

The client aborts at 6 seconds while the origin keeps running. If the origin commits a side-effectful POST, the caller observes only an **unknown** outcome. Propagate cancellation and build transaction status/idempotency rather than retrying blindly.

### 14.6. Do not raise every timeout to "erase 504"

Long gateway queues, exhausted DB pools, or slow backends pin in-flight requests. Raising upstream timeouts hides some 504s while worsening memory/pool pressure, cutting throughput, and fueling retry storms. Measure queue wait, connect/TLS, header wait, body idle, retries, and saturation before tuning.

## 15. Reading error codes and finding the response producer

### 15.1. Comparing response producers

| Phenomenon | Direct origin | Through gateway |
|---|---|---|
| Backend proactively returns `503` | Client sees origin 503 | Gateway may forward 503 |
| Gateway has no healthy upstream | Does not happen on **this direct path** | Gateway may generate 503 locally |
| Malformed origin response | Client raises parse/protocol error | Gateway may emit 502 before commit |
| Gateway waits past origin deadline | No gateway present on direct path | May generate 504 |
| CDN waits past gateway deadline | No CDN present on direct path | CDN may generate timeout response |
| Pre-HTTP TLS error | Client sees only TLS exception | Gateway may map upstream TLS error to 5xx |
| Gateway rate limit | Direct skips gateway quota | Client sees 429 |
| Valid cached response | Direct may skip CDN cache | Client gets 200 from cache |

### 15.2. `502 Bad Gateway`

Per RFC 9110, `502` means a gateway/proxy received an **invalid** upstream response while fulfilling the request. Many implementations also map TCP/TLS/connect/reset errors to `502`, yet **no mandatory exception→status table governs all products**. Inspect the actual upstream error phase and commit state.

### 15.3. `503 Service Unavailable`

`503` can reflect origin overload/maintenance, or a gateway lacking healthy upstreams, open circuits, or full queues per policy. Zero origin request logs during a gateway local-reply `503` is normal. `Retry-After` suggests a wait without guaranteeing retry success.

### 15.4. `504 Gateway Timeout`

`504` arises when a gateway/proxy misses a timely upstream response. If CDN waits 5s on gateway and gateway waits 10s on origin, the CDN expires first. Identify **which proxy emitted 504** rather than blaming the origin automatically.

### 15.5. Committed responses cannot swap status retroactively

Once a gateway emits final `200 OK` and partial body to the client, an upstream reset prevents emitting a fresh `502` replacing `200` on that exchange. H1 closes the connection; H2/H3 resets the stream. Clients observe an **incomplete body/stream error**, not a final HTTP 502.

### 15.6. Do not read only `Server`/`Via`

`Server: edge-proxy` or `Via: 2 edge` does not prove the edge was the **response producer**; intermediaries can rewrite headers/error pages while forwarding. Trusted logs need `upstream_status`, `downstream_status`, `response_source`, `error_phase`, and attempt count—not just final status.

### 15.7. Statuses differ from network errors

A direct client calling an origin IP and hitting a certificate error **is not `502`** because no HTTP response occurred. Calling the public gateway and receiving `502` because gateway upstream TLS validation failed is an HTTP exchange carrying an error response. Gateway `502` does not mean client-facing TLS is broken.

## 16. Retries, failover, redirects, and business outcomes

### 16.1. Gateways may retry when direct tests do not

~~~text
Direct:
  Client → Origin A → timeout (1 attempt)

Gateway:
  Client → Gateway
       → Origin A → timeout
       → Origin B → 200, if policy permits
~~~

Direct failure alongside gateway success can result from retries/failover. Never use that to justify retrying every `POST`: examine method semantics and idempotency contracts.

### 16.2. GET and POST carry different risks

`GET` is safe/idempotent per HTTP semantics (when apps comply), making transient retries viable. `POST /payments` can commit even if the response is lost:

~~~text
t=0  Gateway forwards POST
t=1  Origin commits payment
t=3  Gateway times out, client gets 504
t=4  Origin response arrives too late
~~~

If gateway or client replays POST without an idempotency key/deduplication, duplicate charges occur. Full-body buffering only gives the gateway **bytes to resend**, not business authorization to retry.

### 16.3. Timeouts do not prove backend rollback

Client aborts or gateway `504`s never undo committed database transactions. Designs require:

1. Idempotency keys and origin deduplication.
2. Transaction/order status lookups.
3. Bounded retries, backoff/jitter, remaining deadlines.
4. Correlation between original request and attempts.
5. Controlled cancellation propagation without promising rollback unless supported.

### 16.4. Redirects create new requests

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://api.example/v2/orders
Content-Length: 0

~~~

Following creates a **new request** potentially changing DNS/host/TLS/protocol/route. `307`/`308` preserve method semantics when followed; inspect body replayability and credential scope. If direct origin does not redirect while gateway redirects, record the **full redirect chain**, not just the final URL.

### 16.5. Retries and caching interact

A CDN cache hit skips origin calls, while a cache miss can trigger multiple gateway attempts. Never equate origin GET counts with user request counts. Log cache hits/misses alongside attempt counts to understand real traffic and outcomes.

### 16.6. Retry storms

When HTTP client, CDN, and gateway all retry on timeouts, one user action fans out into many upstream attempts. Coordinate retry ownership/budgets and avoid multiplying load during outages, especially when long-lived streams saturate connections.

## 17. Browsers, CORS, cookies, and direct-path safety

### 17.1. CORS is browser-enforced, not universal across HTTP clients

A frontend on `https://app.example` calling `https://api.example` is **cross-origin** because web origins comprise scheme, host, and port. Browsers enforce Cross-Origin Resource Sharing (CORS). CLI tools like curl ignore CORS, so:

~~~text
curl direct origin: HTTP 200 + JSON
Browser via gateway: fetch rejected by CORS
~~~

does not mean gateway or origin returned 5xx. The browser may have received a response yet **blocked JavaScript access** per CORS policy.

### 17.2. Preflight OPTIONS is a real request, not the executed API POST

Requests with non-simple methods/headers trigger a CORS preflight:

~~~http
OPTIONS /v1/orders HTTP/1.1
Host: api.example
Origin: https://app.example
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type

~~~

A valid configured preflight response may carry:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Vary: Origin

~~~

If the gateway blocks OPTIONS or misroutes it, the browser **never sends the actual POST**. Seeing no POST in origin logs is normal here. Debug the **network preflight exchange**, not just POST handler logs.

### 17.3. Credentials and wildcard origins

For credentialed cross-origin browser requests, responses need matching policies, including `Access-Control-Allow-Credentials` where appropriate and explicit allowed origins; `Access-Control-Allow-Origin: *` **is incompatible** with credentialed access under CORS rules. Never slap permissive headers on the gateway just to unblock a browser if the API exposes private data.

### 17.4. Cookie scope shifts when URL hosts differ

Browsers scope cookies by domain/path, `Secure`, `SameSite`, and related rules. A cookie for `api.example` will not automatically be sent to direct `orders.internal`. Behind a gateway, a backend may set:

~~~http
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Gateway/public scheme must be known accurately. If the backend sees internal `http`, omits `Secure`, or redirects to internal URLs, browsers behave differently from direct curl. Inspect actual `Set-Cookie`, request cookies, and public origin—not just statuses.

### 17.5. Redirects, cookies, and URL normalization

A gateway can rewrite `Location` to keep users on the public host; clients follow redirects and send cookies per the new target. Direct origin paths may skip that redirect chain. When comparing, capture **intermediate 3xx responses** rather than only final `200`, and guard against credentials leaking to foreign hosts.

### 17.6. Gateways can be mandatory security boundaries

Backends are frequently designed **never to be exposed to the Internet**. Public gateways enforce auth, rate limits, WAF, auditing, and routing. Trying to "prove direct is faster" by opening firewalls or bypassing gateways strips controls:

- Access token/public policy checks vanish.
- Rate limiting and WAF vanish.
- Internal-only APIs get exposed.
- Audit/correlation vanishes.
- Edge DDoS defenses vanish.

Run direct tests only in **authorized environments**, never bypassing production security controls for performance numbers.

### 17.7. SSRF and Host confusion on misconfigured proxies

If a gateway lets callers choose upstream hosts via query/header without allowlists, attackers can turn the gateway into an HTTP client probing internal services. Public gateways need route allowlists, target URI/authority validation, trusted proxy metadata, and redirect checks against sensitive addresses for any server-side fetches.

### 17.8. SameSite and CORS are independent mechanisms

`SameSite` constrains when browsers attach cookies across site boundaries; CORS governs when browsers let cross-origin JavaScript read responses (and when preflights run). **Enabling CORS does not force browsers to send every cookie**, and `SameSite=None; Secure` does not let cross-origin JavaScript read responses. Evaluate both independently when comparing direct vs gateway.

### 17.9. Failures with no HTTP status

Browser console errors like "CORS error," "mixed content," invalid TLS certificates, or DNS failures can yield no usable HTTP status. Never record them as `502` when no server emitted that status. Use browser network inspectors and trusted edge logs to see **how far the HTTP request actually got**.

## 18. Workflow for comparing both paths and a Java 11 example

### 18.1. Principles for fair comparison

Before concluding direct differs from gateway, align everything that **contractually should match**:

| What to align | Reason |
|---|---|
| Method and logical target resource | Avoid comparing different GET/POST or paths |
| Query, content bytes, and Content-Type | Backend may process payloads differently |
| Authorization context / principal | Gateway may use upstream service credentials |
| Accept / Accept-Encoding / Accept-Language | Avoid comparing different representation variants |
| Cache conditions and validators | Never compare a cache hit to an origin miss |
| Redirect follow policy | Final status can mask 3xx hops |
| DNS/IP, TLS/SNI, HTTP version | Separate protocol/network differences |
| Origin instance and route | Direct A differs from gateway hitting B |
| Concurrency/load and test timing | Avoid incomparable system load |
| Timeout and retry budgets | One path retries while the other makes one attempt |
| Response headers/body/trailers | Look past status codes alone |

**Not everything can or should match**—for instance, public bearer tokens vs internal mTLS identities differ by design. Where parity is impossible, record the difference as an explicit variable in the experiment.

### 18.2. Decision tree for locating differences

~~~mermaid
flowchart TD
    A["Direct differs from gateway"] --> B{"Actual HTTP status on both paths?"}
    B -->|"No"| N["DNS/TCP/TLS/QUIC/client CORS/local error"]
    B -->|"Yes"| C{"Did gateway forward request to origin?"}
    C -->|"No"| D["Auth, WAF, quota, cache, route, health, queue"]
    C -->|"Yes"| E{"Did origin get same method/target/body?"}
    E -->|"No"| F["Rewrite, Host, encoding, body buffering"]
    E -->|"Yes"| G{"Did origin emit semantically same response?"}
    G -->|"No"| H["Instance, auth context, state, negotiation, timing"]
    G -->|"Yes"| I["Gateway/cache/response transform/streaming/timeout"]
~~~

This is a **reasoning flow**, not a claim every discrepancy has a single cause. Route rewrites, cache hits, and timeouts can overlap. Correlate per-hop logs and traces.

### 18.3. Logs/metrics needed from both sides

~~~text
request_id=req-example-42
public_method=GET
public_target=https://api.example/v1/orders/42
edge_cache=miss
gateway_route=orders-v1
gateway_received_http_version=2
gateway_upstream_http_version=1.1
gateway_upstream_authority=orders.internal:8443
gateway_upstream_path=/orders/42
gateway_selected_origin=orders-a
gateway_upstream_attempts=1
gateway_upstream_status=200
gateway_downstream_status=200
gateway_response_source=origin
origin_request_id=req-example-42
~~~

This is an **illustrative log**, not a fixed schema. Real systems may omit fields; record **unknown** where evidence is absent. Avoid logging raw bearer tokens, cookies, confidential query params, or PII bodies.

### 18.4. Four-direction byte analysis

~~~text
Client --request--> Gateway --request--> Origin
               A recv       B sent

Client <--response-- Gateway <--response-- Origin
               D sent       C recv
~~~

If A rises while B has not started, check request buffering/WAF/pool/routing. If C rises while D stays idle, check response buffering/compression/downstream slow-client backpressure. If requests never go upstream due to **cache hits**, B and C stay zero legitimately. Never diagnose from one counter without considering policy.

### 18.5. Safe testing commands, not executed in this lesson

Examples are purely for **endpoints/environments the operator is authorized to test**:

~~~bash
# Public route, capturing HTTP headers and version.
curl -v https://api.example/v1/orders/42

# Direct internal origin call where authorized, using the backend's actual target.
curl -v https://orders.internal:8443/orders/42

# Compare connect, first-byte, and total timings on the public route.
curl -sS -o /dev/null \
  -w 'code=%{http_code} version=%{http_version} connect=%{time_connect} tls=%{time_appconnect} first=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example/health

# Test public protocol choices available to the client.
curl --http1.1 -v https://api.example/health
curl --http2 -v https://api.example/health

# Only if curl build and infra support HTTP/3.
curl --http3 -v https://api.example/health

# SSE: -N disables only curl's stdout buffering, not proxy buffers.
curl -N https://api.example/events
~~~

Note: `curl -v` prints request/response headers, exposing secrets if tokens are passed. Redact sensitive values in logs/terminal captures. `curl --http2` applies only to **client→public endpoint**, never forcing gateway→origin to use H2. For non-terminating streams, total duration exists only once stopped.

### 18.6. Java 11: simulating direct vs gateway in memory

This example demonstrates how the **same logical resource** yields different statuses due to **auth, routing, and gateway admission**, even when origin behavior never changes. The code **opens no sockets, never uses `HttpClient.send`, and runs no real networking or HTTP parser**. Requests/responses are simulated objects; statuses are *demo policy results*, not real system measurements.

~~~java
import java.util.Objects;

public final class DirectVsGatewayDemo {
    static final class Request {
        final String method;
        final String host;
        final String path;
        final String bearer;

        Request(String method, String host, String path, String bearer) {
            this.method = method;
            this.host = host;
            this.path = path;
            this.bearer = bearer;
        }
    }

    static final class Response {
        final int status;
        final String producer;
        final String body;
        final String upstreamPath;

        Response(int status, String producer, String body,
                 String upstreamPath) {
            this.status = status;
            this.producer = producer;
            this.body = body;
            this.upstreamPath = upstreamPath;
        }

        @Override
        public String toString() {
            return "status=" + status + " producer=" + producer
                + " upstreamPath=" + upstreamPath + " body=" + body;
        }
    }

    // Simulates origin expecting only internal host and app path.
    static Response origin(Request r) {
        if (!Objects.equals(r.host, "orders.internal")) {
            return new Response(400, "origin", "invalid host", r.path);
        }
        if (!Objects.equals(r.method, "GET")) {
            return new Response(405, "origin", "method not allowed", r.path);
        }
        if (Objects.equals(r.path, "/orders/42")) {
            return new Response(200, "origin", "{\"id\":42}", r.path);
        }
        return new Response(404, "origin", "not found", r.path);
    }

    // Gateway here accepts only public Host api.example and GET.
    static Response gateway(Request publicRequest,
                            boolean quotaExceeded,
                            boolean noHealthyUpstream) {
        if (!Objects.equals(publicRequest.host, "api.example")) {
            return new Response(
                400, "gateway", "invalid public host", "not forwarded");
        }
        if (!Objects.equals(publicRequest.bearer, "demo-token")) {
            return new Response(
                401, "gateway", "public auth required", "not forwarded");
        }
        if (quotaExceeded) {
            return new Response(
                429, "gateway", "demo rate limit", "not forwarded");
        }
        if (noHealthyUpstream) {
            return new Response(
                503, "gateway", "no healthy origin", "not forwarded");
        }
        if (!publicRequest.path.startsWith("/v1/orders/")) {
            return new Response(
                404, "gateway", "no route", "not forwarded");
        }

        // Route rewrite /v1/orders/* -> /orders/*.
        String internalPath = publicRequest.path.substring(3);
        Request upstream = new Request(
            publicRequest.method, "orders.internal",
            internalPath, null);

        // Proxy forwards a response created by origin.
        return origin(upstream);
    }

    public static void main(String[] args) {
        Request direct = new Request(
            "GET", "orders.internal", "/orders/42", null);
        Request throughGateway = new Request(
            "GET", "api.example", "/v1/orders/42", "demo-token");

        System.out.println(origin(direct));
        // status=200 producer=origin upstreamPath=/orders/42 ...

        System.out.println(
            gateway(throughGateway, false, false));
        // status=200 producer=origin upstreamPath=/orders/42 ...

        System.out.println(gateway(new Request(
            "GET", "api.example", "/v1/orders/42", null),
            false, false));
        // status=401 producer=gateway; origin never called

        System.out.println(
            gateway(throughGateway, true, false));
        // status=429 producer=gateway; origin never called

        System.out.println(
            gateway(throughGateway, false, true));
        // status=503 producer=gateway; origin never called

        System.out.println(origin(new Request(
            "GET", "orders.internal", "/v1/orders/42", null)));
        // status=404 producer=origin; direct path differs from upstream path
    }
}
~~~

### 18.7. Interpreting the simulation results

| Case | Path | Status | Response producer | Did origin receive request? |
|---|---|---|---|---|
| Direct matching internal path | Direct | 200 | origin | Yes |
| Gateway valid token | Via gateway with rewrite | 200 | origin | Yes |
| Missing public token | Via gateway | 401 | gateway | No |
| Quota exceeded | Via gateway | 429 | gateway | No |
| Gateway no healthy upstream | Via gateway | 503 | gateway | No |
| Direct using wrong public prefix | Direct | 404 | origin | Yes, wrong app path |

**Takeaway:** Direct vs gateway discrepancies can arise **before** the origin controller ever runs. And matching 200s do not mean the gateway was passive: it authenticated, routed, rewrote host/path, and selected the upstream.

### 18.8. What the demo intentionally omits

- Does not simulate HTTP/1.1 start-lines, H2/H3 pseudo-headers/framing, or QUIC.
- No real TLS, mTLS, DNS, ALPN/SNI, IPs, or token verification.
- No caching, retries, body buffering, compression, or response streaming.
- No CORS/browser cookie behavior, WAF rules, or time-window rate limits.
- No timeouts, concurrency/connection pools, circuit breakers, or transactions.
- No full HTTP error bodies/content negotiation; statuses are purely logical illustrations.
- Does not replace production testing over authorized ingress and grants no permission to bypass gateways.

Production deployments require proven HTTP server/proxy frameworks, strict security boundaries, and visibility across both upstream and downstream connections. This simulation teaches **the separation between application routing and gateway policy**, not a deployable gateway.

## 19. Worked scenario exercises

### Exercise A — Same API, two different paths

~~~text
Public:   https://api.example/v1/orders/42
Internal: https://orders.internal:8443/orders/42
~~~

Gateway strips prefix `/v1` and routes to the internal service.

**Question:** Does calling `/v1/orders/42` directly and getting 404 prove the gateway is broken?

**Solution:** No. The backend controller likely registers only `/orders/42`. The direct test hit a path unequal to what the gateway forwards. Inspect the upstream path in gateway logs and call the **matching internal path** in an authorized environment.

### Exercise B — HTTPS URL yet unknown version

Browser calls `https://api.example/orders`.

**Question:** Can you assume gateway→origin uses H2 because the browser opened HTTPS?

**Solution:** No. The HTTPS scheme does not dictate each hop's version. Browser–CDN may use H3, CDN–gateway H2, and gateway–origin H1; check per-hop TLS/ALPN/HTTP connection telemetry.

### Exercise C — Direct IP call hits certificate error

Client calling `https://203.0.113.10/health` hits a TLS hostname mismatch, while `https://api.example/health` succeeds.

**Solution:** Putting an IP in the URL alters the hostname used for certificate validation/SNI and HTTP authority. Do not conclude the API is broken. Where authorized, test while preserving hostname/authority via `curl --resolve`, keeping **TLS validation enabled**.

### Exercise D — Public Host differs from internal Host

Gateway receives `Host: api.example` and sends upstream H1 `Host: orders.internal:8443` per route contract.

**Question:** Is this necessarily an HTTP error?

**Solution:** No. A reverse proxy can rewrite outbound target authority per config; public origin and upstream service have distinct hosts. Validate both authorities and prevent clients from specifying internal hosts directly.

### Exercise E — Direct 401, gateway 200

Origin requires service-to-service mTLS identity. Gateway verifies a user Bearer token and calls origin with its service identity. A developer calling directly with the public token gets 401; the public route returns 200.

**Solution:** Likely valid: public auth and upstream service auth are two distinct contracts. Do not jump to thinking the gateway skipped auth. Audit the credential flow, issuer/audience, gateway decision, and origin peer identity.

### Exercise F — Gateway 401, direct origin 200

Gateway rejects due to missing Bearer token; a developer authorized to call a direct health/test endpoint gets 200.

**Solution:** The gateway acts as the public security boundary, rejecting before forwarding. Direct public/internal endpoints can carry different policies. Never disable gateway auth just to make both paths return the same status.

### Exercise G — Gateway 403 yet origin has no log

Browser sends a payload blocked by WAF policy. Gateway/edge emits 403.

**Solution:** Zero origin logs makes sense when blocked upstream. Inspect the WAF rule ID, safe audit logs, response source, and route. Never assume the origin returned 403 or "the network dropped the request."

### Exercise H — Direct 30 MiB upload succeeds, gateway returns 413

Origin allows up to 100 MiB bodies; edge allows up to 20 MiB.

**Solution:** Edge returns `413 Content Too Large` because 30 MiB > 20 MiB, even though direct origin accepts it. Align per-route upload contracts and limits; raising origin limits does not raise edge limits.

### Exercise I — Direct 200, gateway 429

Caller exceeded its 100 requests/minute quota at the public gateway yet tested only one direct request.

**Solution:** Gateway `429 Too Many Requests` is consistent with quota/rate enforcement. Direct tests bypass that policy. Inspect the authenticated quota key and `Retry-After` if present; never use spoofable `X-Forwarded-For` as the key.

### Exercise J — Direct origin 200, gateway 503

Gateway sees no healthy upstreams because instance readiness is false, while a developer calls instance A directly and gets 200.

**Solution:** Gateway can emit `503 Service Unavailable` locally per policy when no selectable backend exists. A direct health/test call does not guarantee **gateway readiness checks** use the same scheme, path, Host, credentials, or port.

### Exercise K — Multiple origin instances

Gateway spreads traffic across A/B/C; A and C return 200, B always returns 500. Developer hitting A directly sees 200.

**Solution:** Direct testing A does not represent the cluster. Collect logs for `selected_upstream_instance`, attempts, load-balancer weights, and per-instance versions/configs. Successful gateway retries can also mask B's failures; check attempt-level metrics.

### Exercise L — Gateway 200, origin has no current log

CDN holds a fresh cached entry for a public GET and returns a valid response.

**Solution:** A cache hit explains the missing origin log. Check CDN cache status, `Age`/`Cache-Status` if present, `Cache-Control`, `Vary`, cache keys, and authorization. Never conclude origin logging broke from a single hit.

### Exercise M — Direct returns English, gateway returns Vietnamese

Direct curl omits `Accept-Language`; browser through gateway sends `Accept-Language: vi`. Origin supports both representations.

**Solution:** Content negotiation selects different variants. Align request headers/targets and inspect `Content-Language` and `Vary: Accept-Language`. Never blame the gateway for translating text before checking origin negotiation.

### Exercise N — Response gzipped through gateway

Direct origin returns JSON `{"id":42}` with `Content-Length: 9`. Gateway gzip-compresses the body and sets `Content-Encoding: gzip`.

**Solution:** Valid transformation. Compressed payloads are not 9 bytes long, so the gateway must update `Content-Length` if emitted or use appropriate framing if unknown ahead of time. Clients auto-decompress and render identical JSON.

### Exercise O — Upload finishes yet backend has not started

Client finishes uploading 100 MiB to edge; origin receives the request only after full WAF scanning.

**Solution:** Likely request buffering. "100% uploaded at client" does not prove origin received the body. Measure edge bytes received, upstream-forward start, temp storage/WAF time, and origin first-byte timestamps.

### Exercise P — SSE events clumped

Direct `GET /events` delivers one SSE event per second; through the gateway, three events arrive together after three seconds.

**Solution:** Check response buffering, flushing, compression, client-side readers, and each hop. `Cache-Control: no-cache` does not turn off buffering. Use per-event timestamps rather than just `200` status.

### Exercise Q — gRPC HTTP 200 yet RPC error

Through the gateway, client sees HTTP/2 `:status: 200` yet `grpc-status` holds an error code; direct gRPC succeeds.

**Solution:** HTTP status does not replace gRPC status. Check H2 support, trailers, deadlines, message framing, and gateway translation. If an H1 hop breaks the gRPC contract, route through an appropriate protocol-aware gateway.

### Exercise R — Direct WebSocket works, public gateway fails

H1 origin accepts `Upgrade: websocket`/`101`; public H2 gateway lacks WebSocket extended CONNECT support.

**Solution:** Missing gateway capability/routing rather than a broken WebSocket handler. H2/H3 WebSockets need extended CONNECT where supported; never copy raw H1 `Connection: Upgrade` into H2.

### Exercise S — Browser CORS error, direct curl 200

Frontend `https://app.example` calls `https://api.example` with preflight `OPTIONS`; gateway has no route for OPTIONS.

**Solution:** Browsers skip the actual POST if preflight fails. Curl ignores browser CORS policies. Inspect `Origin`, `Access-Control-Request-Method`, gateway OPTIONS routes, and CORS headers; never call it an origin 500 if the origin never saw a request.

### Exercise T — Cookies not reaching direct origin

Browser holds a cookie with `Domain=api.example`; direct test targets `orders.internal`.

**Solution:** Cookies scope by domain/path, `Secure`, `SameSite`, and browser rules. Public-host cookies do not automatically get sent to internal hosts. The two tests lack identical authentication contexts, so statuses/bodies can differ.

### Exercise U — Spoofed Forwarded header

A public client sends:

~~~http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Host: admin.internal
~~~

Backend uses them to bypass auth and select admin routes.

**Solution:** Trust-boundary vulnerability. Trusted edges must strip/normalize fields from untrusted sources, and origins must trust metadata only from mTLS/authenticated proxy peers per contract. Peer socket address differs from client-supplied prior-IP claims.

### Exercise V — Gateway 504 after POST committed

Gateway forwarded `POST /payments`, origin committed the payment and replied slowly, and gateway returned `504`.

**Solution:** `504` does not prove unpaid. Callers must query transaction state by ID/idempotency key rather than auto-retrying into duplicate charges. Bounded retries and remaining deadlines still apply.

### Exercise W — Direct TLS exception, gateway 502

Direct client distrusts the origin's certificate and sees no HTTP status. Gateway also fails to validate the upstream certificate yet returns HTTP `502` to the public client per policy.

**Solution:** Differing symptoms make sense: direct fails pre-HTTP; gateway accepts public HTTP and maps upstream TLS failure to an HTTP 5xx. Fix upstream TLS SNI, SANs/trust, and peer identity; never disable TLS verification to make both paths "pass."

### Exercise X — Comprehensive synthesis

Hypothetical system:

~~~text
Public browser → CDN → Gateway → Origin A/B
  Public URL: https://api.example/v1/orders/42
  Gateway rewrite: /v1/orders/* → /orders/*
  Gateway requires public bearer token
  Edge max request body: 20 MiB
  CDN caches eligible public GET responses
  Origin direct URL: https://orders.internal:8443/orders/42
~~~

Scenarios:

1. Developer calls `/v1/orders/42` directly and gets 404.
2. Browser without token gets 401 via gateway; origin has no request log.
3. Cacheable public GET hits cache; client gets 200; origin has no new request log.
4. 30 MiB upload gets 413 via edge; direct origin permits 100 MiB.
5. POST reaches origin and commits, yet client gets 504.

**Solution:**

1. Direct call used the **wrong internal path**; test `/orders/42` where permitted.
2. Gateway generated `401` ahead of upstream; that is the public auth boundary.
3. CDN cache hit explains missing origin logs; confirm cache semantics and non-private data.
4. Edge's 20 MiB cap blocked before origin; adjust the right layer/policy rather than only raising the origin cap.
5. Client cannot know the outcome from 504; use idempotency/transaction status lookup rather than unconditionally replaying POST.

**Lesson:** Comparing direct vs gateway calls requires aligning **HTTP target and request semantics, identity, routing, policy, cache state, upstream attempts, and response producer**. Two calls to "the same API" are not automatically equivalent just because the business operation name matches.

## 20. Practical checklists, conclusion, and references

### 20.1. Checklist for developers testing direct vs gateway

1. **Diagram both paths explicitly:** public URL, gateway, selected upstream service, internal URL.
2. Confirm **whether direct access is authorized**; never bypass production firewalls, mTLS, WAFs, or public auth solely for debugging.
3. Record public and upstream **method, target path/query, Host/`:authority`, scheme**; never assume zero rewrites.
4. Record DNS-resolved addresses, TLS peer/certificate/SNI, ALPN/QUIC, and HTTP version on **every** connection.
5. Align identity/auth contexts: end-user tokens, service credentials, mTLS principals, cookies, and scopes.
6. Align `Accept`, `Accept-Encoding`, `Accept-Language`, `Content-Type`, and payload bytes.
7. Check gateway admission/WAF/quotas/body/header caps before digging into application logs.
8. Distinguish **cache hits/misses/revalidations**, freshness/`Vary`/private responses, and origin attempts.
9. Measure request bytes received/forwarded and response bytes received/sent per hop when buffering/streaming applies.
10. Track connect/TLS, queues, response-header timeouts, body-idle timeouts, and total deadlines separately.
11. For 5xx, identify **response producer, `upstream_status`, `downstream_status`, `attempt_count`, and `error_phase`**.
12. For browsers, check CORS preflights, cookies, `SameSite`, `Secure`, redirect chains, and local network/TLS errors.
13. For SSE/gRPC/WebSocket, measure time to first event/message, trailers/stream statuses, and connection resets.
14. Never auto-retry side-effectful POSTs on unknown outcomes; use idempotency keys/status lookups.
15. Conclude with evidence pinpointing **which step diverged** rather than saying "gateway is slow/broken."

### 20.2. Checklist for gateway/CDN operators

1. Publish clear public API routes, internal targets, and prefix-rewriting conventions.
2. Validate `Host`/`:authority`/SNI; block user-supplied upstream targets and open proxy/SSRF paths.
3. Strip/normalize untrusted `Forwarded`, `X-Forwarded-*`, and client identity assertions; protect upstreams with mTLS/service identity.
4. Separate public token validation from backend authorization; never trust spoofable "logged-in" headers.
5. Enforce WAF, rate limits, and byte quotas per tenant/route with traceable counters and rejection reasons.
6. Support needed HTTP versions/ALPN/QUIC; handle H1 chunked, H2/H3 DATA, hop-by-hop fields, trailers, and stream lifecycles accurately.
7. Configure request and response buffering **per route**, avoiding whole-body buffering on SSE/gRPC/WebSockets.
8. Cap memory/disk buffers, connection pools, active streams, queues, body read deadlines, and slow downstream clients.
9. Align gateway/origin readiness/health checks, timeouts, retry ownership, and graceful draining.
10. Cache strictly per RFC 9111/route contracts, obeying `Cache-Control`, `Vary`, and auth/private isolation; log cache hit/miss/stale clearly.
11. Log upstream attempts, selected instances, response sources, upstream/downstream statuses, and error phases.
12. Once bodies stream and final statuses commit, handle failures via resets/closes/contracts without emitting a second final status.
13. Never disable TLS peer validation or expose origins straight to the Internet to "cut down 502 errors."
14. Emit a safe public correlation ID; redact internal hostnames, secrets, and PII from error pages and logs.

### 20.3. Checklist for origins/backends

1. Know exact internal routes and virtual hosts the gateway calls; never assume public paths match upstream paths.
2. Trust only verified proxy peers and metadata; never authorize using client-supplied `X-Forwarded-For`.
3. Log inbound method, trusted scheme/host context, body bytes, auth principal, request ID, and selected app handler.
4. Enforce authorization independently of whether calls arrive via gateway or direct tests; internal mTLS does not replace user/tenant policies.
5. Support representation negotiation, conditional requests/`ETag`, matching `Content-Encoding`/`Content-Length`, and error schemas.
6. For streaming, flush intentionally, apply backpressure, and handle cancellation without unbounded response buffering.
7. Separate health/readiness/draining from liveness so gateways avoid unready instances.
8. Provide idempotency/transaction status APIs when POST has side effects and callers can time out.
9. Log transaction commit and response write/stream completion **separately** rather than assuming "client received no response" means uncommitted.
10. Test via the public gateway path after internal tests — both are needed to verify end-to-end behavior.

### 20.4. Quick incident decision table

| Direct | Gateway | Check first |
|---|---|---|
| 200 | 404 | Prefix/path rewrite, Host/authority, routing |
| 404 | 200 | Direct used wrong internal path; gateway stripped prefix |
| 200 | 401/403 | Public auth, WAF, tenant policy |
| 401 | 200 | Internal vs public auth credentials/identities |
| 200 | 413/431/414 | Gateway body/header/URI caps |
| 200 | 429 | Gateway quota/rate-limit key |
| 200 | 503 | No healthy upstream, circuit, queue, route |
| 200 | 504 | Gateway/edge upstream timeout and phase |
| TLS failure | 502 | Upstream TLS mapping vs direct client cert validation |
| 200 fresh | 200 stale/fresh cache | `Age`, `Cache-Status`, cache correctness |
| 200 body A | 200 body B | Accept/Vary, content encoding, route/instance, transforms |
| Realtime SSE | Clumped SSE | Buffer/flush/compression/client parser |
| gRPC OK | gRPC error | H2 support, trailers/`grpc-status`, deadlines |
| cURL 200 | Browser CORS failure | Preflight/`Origin`, credentials policy |
| POST committed | Client 504 | Idempotency/transaction outcome |

Every cell is an **investigation lead**, not a guaranteed root cause. Especially when two tests differ in caller identity, route/instance, or load timing, record **confounding variables**.

### 20.5. Five-question workflow

~~~mermaid
flowchart TD
    A["Two paths yield different results"] --> B{"1. Same logical resource/identity?"}
    B -->|"No"| T["Align method/path/authority/auth"]
    B -->|"Yes"| C{"2. Did gateway send request upstream?"}
    C -->|"No"| P["Policy, cache, route, health, queue"]
    C -->|"Yes"| D{"3. Did origin get same content?"}
    D -->|"No"| R["Rewrite, headers, encoding, body buffering"]
    D -->|"Yes"| E{"4. Did origin return same response semantics?"}
    E -->|"No"| O["Instance/state/negotiation/deadlines"]
    E -->|"Yes"| F["5. Was response cached/transformed/timed out?"]
    F --> G["Isolate hop and phase via logs"]
~~~

### 20.6. Ten principles to remember

1. **Direct differs from gateway in topology**, not necessarily business logic.
2. **Public URLs differ from internal URLs**: inspect routes, prefixes, queries, and authorities.
3. **Hostnames differ from IPs**: SNI, certificates, and HTTP `Host`/`:authority` can shift when testing by IP.
4. **TLS/HTTP versions are per-hop**: H3 at the browser never forces the origin to speak QUIC.
5. **Gateways can reject on their own** via auth/WAF/quotas/health/queues before the origin sees requests.
6. **Direct origin 200 does not prove a gateway bug**; the gateway may be enforcing an intended policy.
7. **Gateway 200 does not prove the origin just handled the request**; cache hits or retries can mask execution paths.
8. **Content can differ byte-for-byte while staying semantically valid** via content negotiation/compression; conversely, identical bodies do not prove auth/caching is right.
9. **Multi-hop timeouts and retries can leave outcomes unknown**, especially on side-effectful POSTs.
10. **Compare using per-hop evidence**: bytes received/sent, route/identity, response producer, cache status, attempt IDs, and timestamps.

**Conclusion:** Calling through a gateway differs from calling an origin directly by far more than "an extra hop." A gateway can **authenticate, rate-limit, route, rewrite, compress, cache, buffer, pace connections, retry, or generate HTTP responses itself**. To evaluate differences accurately, identify **which request actually reached the origin, under which target and identity, where the response originated, and what changed on the return trip**. Well-designed systems intentionally route all public traffic through gateways; authorized direct access is a diagnostic tool, **never a bypass around security controls**.

### 20.7. Normative sources and further reading

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): target URI, methods, statuses, intermediaries, `Host`/authority, `Via`, `Authorization`, and `Retry-After`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): start-lines, request-target forms, `Host`, `Content-Length`, `Transfer-Encoding`, hop-by-hop connections.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): pseudo-headers, streams, flow control, header field restrictions, trailers, and resets.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP over QUIC, request/response streams, and H3 framing.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html): connection/stream flow control, transport errors, QUIC idle timeouts.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness, `Cache-Control`, `Vary`, validators, authenticated/shared-cache restrictions.
- [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861.html): `stale-if-error` and `stale-while-revalidate`.
- [RFC 9211 — Cache-Status HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9211.html): cache behavior diagnostics when proxies support it.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): `Forwarded`, client node, prior scheme/host, and trust/privacy considerations.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` and `431 Request Header Fields Too Large`.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html): extended CONNECT for WebSockets over H2 when supported.
- [RFC 9220 — Bootstrapping WebSockets with HTTP/3](https://www.rfc-editor.org/rfc/rfc9220.html): WebSockets over H3.
- [RFC 7838 — HTTP Alternative Services](https://www.rfc-editor.org/rfc/rfc7838.html): `Alt-Svc` and alternative service selection.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): handshakes, certificate validation, and per-hop TLS.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): browser request model, CORS/preflights, redirects, and credentials.
- [WHATWG HTML — Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): EventSource/`text/event-stream`, event formatting, and connection handling.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): distributed trace identifiers, not authentication.
- [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/): unary and server/client/bidirectional streaming, deadlines, and cancellation.
- [gRPC over HTTP/2 Protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md): gRPC message framing, trailers, and `grpc-status`.
- [Java 11 `java.net.http.HttpClient` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): client HTTP versions, timeouts, and response handling; the Java example in this lesson **simulates objects in memory only**.
