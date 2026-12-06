# Intermediaries and Preserving HTTP Semantics

## 1. Why Are Intermediaries Part of the API Contract?

In an integrated system, a client rarely communicates directly with the application process handling the request. Before reaching the target service, a request may traverse a CDN, reverse proxy, Web Application Firewall (WAF), API gateway, load balancer, or service mesh proxy. The response may travel back through several of the same layers.

For example, a sales application sends `POST /v1/payments` to capture a payment. An API gateway enforces rate limits, a proxy applies a timeout, and the payment service records the transaction, yet the response is lost on the return path. If the gateway automatically retries the POST without a deduplication mechanism, the buyer could be charged twice. Conversely, for `GET /v1/products`, a properly caching CDN can dramatically reduce load on the catalog system.

Intermediary layers deliver value in **security, routing, performance, and reliability**; however, they can also corrupt request–response meaning if they arbitrarily alter methods, statuses, headers, content, or retry behavior. That is the focus of **Intermediaries and Preserving HTTP Semantics**, in the chapter **HTTP Foundations and Message Structure** of module `INTEGRATION_API_FUNDAMENTALS`.

After this lesson, learners will be able to:

- Distinguish the roles of forward proxy, reverse proxy, API gateway, load balancer, CDN, and service mesh.
- Explain which parts of an HTTP message may be transformed and which must preserve their semantics.
- Distinguish **hop-by-hop headers** from metadata that must traverse across layers.
- Analyze how caching, content compression, redirects, timeouts, and retries affect the API contract.
- Design multi-layer tests to verify security, data integrity, and absence of unintended business side effects.

## 2. Which Components Does a Request Pass Through?

An illustrative architecture for a public API:

```mermaid
flowchart LR
    C[Mobile/Web Client] --> CDN[CDN / Edge Cache]
    CDN --> WAF[WAF / Reverse Proxy]
    WAF --> GW[API Gateway]
    GW --> LB[HTTP Load Balancer]
    LB --> S1[Orders Service A]
    LB --> S2[Orders Service B]
    S1 --> DB[(Orders DB)]
    S2 --> DB
    S1 -.-> M[Payment Service via mesh proxy]
    S2 -.-> M
```

Not every system needs all of these layers; one product may combine multiple functions in a single service, or a load balancer may operate at the transport layer without understanding HTTP. When investigating an error, determine **which layer actually received, forwarded, transformed, or originated the response**.

| Component | Typical Role | HTTP Considerations |
|---|---|---|
| **Forward proxy** | Acts on behalf of the client to reach external servers, controls egress | Determines target, supports proxy authentication, tunneling, or outbound policies; must not silently corrupt requests. |
| **Reverse proxy** | Server-side entry point; forwards to origin or backend | Preserves host/authority, method, URI, and metadata per policy; returns accurate upstream errors. |
| **Load balancer** | Distributes traffic across multiple instances | Layer-4 LBs may only handle connections; Layer-7 LBs can inspect and transform HTTP messages. |
| **API gateway** | Authentication, routing, rate limits, versioning, observability, sometimes contract translation | Needs explicit rules when adding headers, rewriting URLs, mapping statuses, or retrying. |
| **CDN / HTTP cache** | Stores and reuses eligible responses | Must obey `Cache-Control`, `Vary`, validators, and access-control context. |
| **WAF** | Detects/blocks dangerous request patterns | May actively return `403`; distinguish WAF-generated responses from origin business errors. |
| **Service mesh proxy / sidecar** | Observes, routes, and secures service-to-service traffic | Timeouts, retries, TLS, and circuit breaking must match each operation's semantics. |

An HTTP proxy can see methods, URIs, statuses, and headers. A component that merely forwards TCP bytes or TLS tunnels usually cannot inspect encrypted HTTP content. Therefore, do not assume "the load balancer modified a header" if that layer only balances TCP connections.

### Three Easily Confused Connection Types

- **Client → proxy → origin:** An HTTP proxy can receive, parse, and forward HTTP messages; the outbound hop may re-encode the message in a different protocol version.
- **HTTPS terminated at the edge:** The edge decrypts client TLS, then opens a new connection to the backend (potentially also using TLS). This is a **trust boundary** for content and connection identity.
- **Tunnel (e.g., `CONNECT`):** The proxy establishes a tunnel; once active, it typically forwards raw bytes rather than interpreting individual HTTP messages inside.

## 3. What Does "Preserving HTTP Semantics" Mean?

**Preserving semantics** does not mean every byte must be identical across both connections. HTTP allows intermediaries to re-encode messages, manage connections, handle caching, and in some cases transform representations. What is mandatory is that components preserve—or intentionally redefine per contract—**the meaning agreed upon by both ends**.

Consider the request:

```http
GET /v1/products/p_204?currency=VND HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access_token>
```

The client expects a product representation it is authorized to view. A reverse proxy can route the request to `catalog.internal:8080`, translate HTTP/2 to HTTP/1.1, or add a trace ID; yet it must not silently turn `GET` into a write command, drop `currency=VND`, strip required auth headers, or serve another client's private data from cache.

A design principles table:

| Message / Contract Element | Valid Transformation When Properly Designed | Distortions to Avoid |
|---|---|---|
| **Method** | Preserved when forwarding; changed only under published, protocol-compliant rules | Turning `POST` into `GET` or retrying unsafe writes. |
| **Target URI / authority** | Rewriting internal routes while keeping the requested resource intact | Dropping path, query, or misrouting tenants. |
| **Request headers** | Stripping hop-by-hop headers; adding trusted trace metadata | Dropping `Accept`, forging `Authorization`, or trusting client-claimed identity headers as authenticated. |
| **Request body** | Forwarded intact or transformed per explicit contract | Truncating body, decompressing without updating metadata, or altering signed content. |
| **Status code** | Gateway may return its own status when rejecting/failing itself | Turning all errors into `200 OK` or turning timeouts into "business failure". |
| **Response headers** | Updating framing, cache metadata, or `Content-Encoding` if representation actually changes | Keeping stale `Content-Length` after compression, dropping `Vary` causing cache mixing. |
| **Response body** | Rule-governed caching/transcoding preserving media type and content | Returning bodies on bodyless statuses or corrupting JSON data. |

Components are **allowed to originate responses** of their own, such as a gateway returning `401 Unauthorized` before reaching the service. This must be documented in the contract and observable via logs/traces so clients know which layer returned the error.

## 4. Routing to the Right Resource: URI, Host, and Authority

The URI identifies the target requested by the client. In HTTP/1.1, requests typically carry a path-form request-target and a `Host` header. In HTTP/2 and HTTP/3, pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path` replace the HTTP/1.1 start line. Proxies translating across versions must map these fields consistently.

External example:

```http
GET /v1/orders/o_204?include=items HTTP/1.1
Host: orders.example.test
Accept: application/json
```

The gateway may route to the backend using an internal mapping:

```text
Public route:   https://orders.example.test/v1/orders/o_204?include=items
Internal route: http://orders.internal:8080/orders/o_204?include=items
```

Stripping the `/v1` prefix can be valid **if the route is explicitly defined** and the backend still resolves the right resource. However, the proxy must not accidentally:

- Drop `?include=items` or alter how parameters with special characters are interpreted.
- Mix up two hostnames/tenants that have different access policies.
- Decode or normalize paths inconsistently with the backend, enabling authorization bypasses.
- Route requests to untrusted external hosts simply because of a client-supplied `Host` or forwarding header.

Consistently govern slashes, percent-encoding, dot-segments, casing (where case-sensitive), query strings, and authorities. For signed URLs, even seemingly harmless encoding tweaks can invalidate signatures. The contract must specify which URLs are public, which are internal, and where proxies are permitted to rewrite.

## 5. HTTP Methods and Business Impact Must Be Preserved

The HTTP method is part of the behavioral contract. Intermediaries must not treat every request as an operation that can be resent at will.

| Method | Core Semantics | Impact on Intermediaries |
|---|---|---|
| `GET` | Read representation; safe and idempotent | Eligible for caching/retries when appropriate, yet must preserve permissions and freshness. |
| `HEAD` | Metadata equivalent to GET, **no response body** | Never synthesize a body even on error statuses; never interpret `Content-Length` as a HEAD body. |
| `POST` | Request target resource to process payload per published semantics | Never auto-retry creation/payment calls without deduplication guarantees. |
| `PUT` | Set/replace target resource state at URI; idempotent | Conditionally retryable; must still preserve preconditions and handle conflicts. |
| `PATCH` | Apply partial modification document | Not idempotent by default; avoid repeating patches like "increment quantity". |
| `DELETE` | Request removing resource association; idempotent | Repeated calls may return different statuses; do not infer first call failed just because the next returns `404`. |
| `OPTIONS` | Query supported communication options | Gateways must distinguish CORS preflights from actual operation authorization checks. |

Bad example:

```text
Client → Gateway: POST /v1/payments
Gateway → Payments: POST /v1/payments
Payments: committed the charge
Gateway: timed out and auto-retried POST
Payments: created a second charge
```

This is a business semantics failure at the intermediary layer, even if it reduces surface HTTP error rates. For commands with side effects like payments, emails, or order creation, enforce **end-to-end idempotency keys**, status lookup mechanisms, and agreed retry policies.

### What Never to Do with GET

An endpoint `GET /v1/orders/o_204/cancel` where the server actually cancels the order is a flawed design. CDNs, crawlers, prefetchers, or monitoring tools may proactively issue GETs. If GET has business side effects, visits intended solely to read will mutate system state. Move commands to appropriate methods and resources—such as `POST /v1/orders/o_204/cancellation-requests`—with explicit intent and permission checks.

## 6. Hop-by-Hop Headers vs. End-to-End Semantic Headers

An HTTP intermediary may establish a **new connection** to the next hop. Certain header fields apply **only to the current connection** (*hop-by-hop*), and must not be forwarded as end-to-end metadata.

In HTTP/1.1, `Connection` can list field names reserved for the current hop:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Connection: X-Hop-Debug
X-Hop-Debug: local-value
Accept: application/json
```

When forwarding, a proxy must process connection options per HTTP, stripping `X-Hop-Debug` listed in `Connection` as well as `Connection` itself on the outbound hop. Do not forward a connection-specific field simply because its name is unfamiliar. Fields related to connection management/framing such as `Transfer-Encoding`, `Upgrade`, and similar mechanisms must be handled according to protocol version, never copied blindly.

In HTTP/2 and HTTP/3, most HTTP/1.1 connection-specific headers are **invalid**; `TE: trailers` is a specific HTTP/2 exception under protocol rules. Proxies converting HTTP/1.1 ↔ HTTP/2 must reconstruct valid framing/metadata for each side. Do not assume every request–response pair traversing a proxy keeps identical header bytes.

### Headers to Distinguish Clearly

| Header / Group | Role | Principle Across Intermediaries |
|---|---|---|
| `Host` / `:authority` | Identifies target authority | Route consistently; prevent host spoofing and tenant mix-ups. |
| `Authorization` | Credentials for origin access | Forward only to authorized destinations; never log values or send to unfamiliar hosts. |
| `Proxy-Authorization` | Credentials for an applicable proxy | Never treat as an access token for the target application. |
| `Accept`, `Accept-Language`, `Accept-Encoding` | Representation selection | Preserve or update if the proxy actively renegotiates; relates to `Vary`. |
| `Content-Type` | Media type of content | Never leave `application/json` if body was transformed to another format. |
| `Content-Encoding` | Representation coding | If compressing/decompressing, update corresponding metadata. |
| `Content-Length` | Content length transmitted per HTTP rules | Must match actual message content where applicable. |
| `ETag`, `Last-Modified` | Representation validators | Do not reuse stale validators when content or variant changes. |
| `Cache-Control`, `Vary` | Caching and variant selection rules | Must be respected by shared/private caches. |
| `traceparent` | W3C trace context | Can be propagated per trust policy; never treat trace IDs as proof of authentication. |

### Via and Forwarding Metadata

HTTP provides the standard `Via` header to record intermediaries forwarding messages and aid version/protocol-hop diagnostics per RFC 9110. Proxies acting in standard roles should generate/update `Via` appropriately. Do not use `Via` as the sole source for user identity or business authorization.

The standard `Forwarded` header can carry `for`, `by`, `host`, and `proto`; deployments also frequently use `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host`. These are **claims asserted by intermediaries**, not self-proving authenticators. Gateways should only trust them from explicitly configured trusted proxies; strip or sanitize untrusted client-supplied values before appending verified info.

For instance, if a service reads `X-Forwarded-Proto: https` to build absolute links, it must know that header was set cleanly by a trusted edge. Trusting a spoofed header can cause apps to issue wrong redirects or bypass HTTPS checks.

## 7. Preserving Body, Framing, and Encoding

A proxy does not have to send the body using the exact same byte framing on both connections. HTTP/1.1 uses framing headers; HTTP/2 and HTTP/3 use their own frame mechanisms. Even across protocol translation, **the content received by the client must match the metadata and representation semantics**.

### 7.1. `Content-Length` Must Not Stay Stale After Transformation

Suppose the origin returns uncompressed JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 62

{"id":"p_204","name":"Bottle","available":true,"price":249000}
```

The ASCII JSON body in the example is **62 octets** long; in real HTTP, `Content-Length` **must equal the exact octet count of the body**. If an intermediary compresses the JSON with gzip, the byte payload changes. It must send `Content-Encoding: gzip` and handle framing/`Content-Length` for the actual encoded version, or omit `Content-Length` where protocol and framing allow. Never keep the old length or an ETag/metadata belonging to the unmodified representation.

**Do not confuse**:

- `Content-Type` tells the *data type* (e.g., JSON).
- `Content-Encoding` tells the *content coding* (e.g., gzip).
- `Transfer-Encoding` in HTTP/1.1 handles *hop framing* with its own forwarding rules; it is not a synonym for `Content-Encoding`.

For `HEAD`, although there is no response body, the server may send `Content-Length` reflecting the length of the corresponding GET content if accurately known. For `204 No Content` and `304 Not Modified`, special rules govern bodies and metadata; do not apply `200` rules mechanically.

### 7.2. Content Negotiation and Variants

Two requests to the same URL can select two different representations:

```http
GET /v1/catalog/p_204 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip
```

If a CDN compresses responses based on `Accept-Encoding`, it must ensure caches distinguish variants using appropriate policy, typically `Vary: Accept-Encoding`. When content also depends on `Accept-Language` or `Accept`, those headers may likewise belong in `Vary`. Never serve a gzip body to a client that does not accept gzip, or return HTML when the client expects JSON without an appropriate content contract.

If a response is signed or integrity-checked at the application layer, a proxy **cannot arbitrarily alter the body** while ignoring verification/signature rules. Transforming representations requires revisiting validators, digests, signatures, and client compatibility.

### 7.3. Responses Without a Body

Certain responses or methods prohibit content: `HEAD` returns no body; statuses `1xx`, `204`, and `304` carry no response content per HTTP. Proxies must not wrap these responses in arbitrary error JSON or "add a body for easier debugging". `304` confirms a cached copy remains valid, not an opportunity to resend full JSON.

## 8. Preserving Status Codes and Error Semantics

A gateway can proactively reject requests for missing authentication, rate limits, or routing errors. Clients need to know whether an **error came from the protocol, gateway, upstream, or business logic**, and the status code must report accurately.

| Status | Common Situation | What Must Be Preserved |
|---|---|---|
| `200 OK` | Read or operation returning a successful representation | Do not turn business errors into `200` just to make frontend handling "easier". |
| `201 Created` | Resource creation | If `Location` is present, the target must align with public URIs and access permissions. |
| `202 Accepted` | Accepted for later processing | Do not treat as completed; provide a way to query status. |
| `204 No Content` | Success without body | Do not inject arbitrary JSON or bodies. |
| `206 Partial Content` | Satisfying a valid `Range` request | Keep `Content-Range`/byte ranges accurate for the selected representation. |
| `301` / `302` | Redirects with historical method quirks | Watch for method rewriting when clients follow redirects; avoid carelessly on write commands. |
| `307` / `308` | Method-preserving standard redirects | Preserve method and body semantics; protect credentials across host changes. |
| `304 Not Modified` | Cache revalidation | No body; update cache metadata accurately. |
| `401` / `403` | Unauthenticated or forbidden | Do not rewrite to `404`/`200` arbitrarily without an explicit security policy. |
| `404 Not Found` | Not found or intentionally hidden | Distinguish gateway routing misses from backend not-found when diagnosing. |
| `409 Conflict` | Business state conflict | Do not retry blindly without inspecting the cause. |
| `429 Too Many Requests` | Rate limit | Respect `Retry-After` if provided. |
| `502 Bad Gateway` | Gateway/proxy received invalid upstream response | Do not automatically conclude upstream business side effects never happened. |
| `503 Service Unavailable` | Component temporarily unavailable | Can include `Retry-After`; consider backoff. |
| `504 Gateway Timeout` | Gateway did not get upstream response in time | **Does not prove upstream rolled back**. |

### Example: Business Errors Must Keep Their Meaning

Origin rejects order cancellation because the order already shipped:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "The order has already shipped"
}
```

The gateway must not return `200 OK` wrapping the body as `{"error": true}`, because clients, monitoring, and retry policies rely on HTTP status codes. If a gateway must translate error schemas for a public contract, it must preserve **semantic equivalence** and publish the mapping consistently.

### Redirects Should Not Unexpectedly Alter Intent

Suppose `POST /v1/payments` returns a `302` to another host. Some clients historically switch the follow-up request to GET; that can drop the body or alter the original intent. To redirect while preserving method and body, `307 Temporary Redirect` or `308 Permanent Redirect` express method-preserving semantics explicitly, yet you must still evaluate credential forwarding, body replayability, and write-command policies. Better yet, gateways should normally route internally to the right backend rather than forcing clients through redirects to execute payments.

## 9. CDNs and HTTP Caches: Fast Yet Accurate Data

Proper caching lowers latency and origin load. Improper caching causes stale data, wrong languages, or **cross-user data leaks**. When an intermediary serves a response from cache, it must still honor representation and access-control contracts.

### 9.1. Common Directives

| Directive | General Meaning | Use Case |
|---|---|---|
| `Cache-Control: public, max-age=60` | Permits shared caching when other conditions hold; fresh for ~60 seconds | Public product catalogs tolerating brief staleness. |
| `Cache-Control: private` | Must not be stored by shared caches; private caches may store if permitted | User-dependent data. |
| `Cache-Control: no-store` | Caches must not store the message under this directive | Sensitive data or when policy forbids storage. |
| `Cache-Control: no-cache` | May be stored, yet must revalidate before reuse | Data requiring freshness checks. |
| `s-maxage` | Lifetime in shared caches per caching contract | Configuring CDN TTL separately from private caches when needed. |
| `Vary: Accept-Encoding` | Distinguishes responses by representation-selection header value | Avoid mixing gzip with other variants. |

**`no-cache` does not mean `no-store`.** The `Authorization` header also carries special shared-cache rules: never assume an authenticated response may be cached publicly just because it uses GET. Follow RFC 9111 and design safe policies for personalized data.

Cache keys must isolate resources by relevant URI components, host/authority, `Vary` variants, and any boundaries required by system policy. For example, `GET /v1/orders/o_204` for User A and User B must never share an unprotected private response simply because the path is identical.

### 9.2. Conditional GET and ETag Across Proxies

Initially, the origin returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-p_204-v7"

{"id":"p_204","price":249000}
```

When the stored entry needs revalidation, an intermediary or client can send:

```http
GET /v1/products/p_204 HTTP/1.1
Host: api.example.test
If-None-Match: "product-p_204-v7"
```

If the representation has not changed, the origin may reply:

```http
HTTP/1.1 304 Not Modified
ETag: "product-p_204-v7"
Cache-Control: public, max-age=60
```

The proxy/cache follows HTTP rules to update metadata and reuse the valid stored body. It receives no new body from `304`. If the representation changed, the origin returns `200` with the new body and validator.

If a proxy compresses or transforms content, validators and variants must be managed correctly. Never attach the same strong ETag to two byte-different representations and expect clients using `If-Match` or `If-Range` to receive byte-identity guarantees.

### 9.3. Caches Do Not Replace Transaction Checks

Prices shown from a cache may be fine for a catalog page; at order confirmation, the authoritative system must still verify price and inventory per business rules. A CDN does not guarantee a consistent snapshot across Payments, Inventory, and OMS. When responses allow stale data, the contract should document freshness bounds and re-verification steps where authoritative results are needed.

## 10. Timeouts, Retries, and Multi-Hop Uncertainty

A request can traverse multiple time budgets: client sets 5s timeout, gateway 4s, service 3s, and each service calls downstream systems. When configured inconsistently, the gateway can return an error before the backend finishes committing, or vice versa.

Example:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Orders Service
    participant P as Payments
    C->>G: POST /orders + Idempotency-Key
    G->>O: POST /orders
    O->>P: Charge via paymentIntentId
    P-->>O: Payment recorded
    Note over G,O: Gateway wait timeout expires
    G-->>C: 504 Gateway Timeout
    Note over O: OMS may continue processing after 504
    O-->>G: Success response arrives too late
```

**`504` reports a failure observed at the gateway**, not a final verdict on the business transaction. If the gateway or client resends POST with a new key, duplicate risk increases.

Design rules:

1. **Separate idempotent requests:** GET/HEAD can have bounded retries when appropriate. For POST/PATCH with side effects, retry only when the contract guarantees safety.
2. **Use intent identifiers:** The idempotency key or operation ID must stay **identical** across retries of the same business action; the backend must enforce deduplication, not only the gateway.
3. **Provide status lookup:** On lost responses, clients must query an authoritative source by operation ID instead of guessing the transaction failed.
4. **Align overall budgets:** Timeouts, retry counts, backoff, jitter, and `Retry-After` must avoid load amplification when upstream slows down.
5. **Per-hop observability:** Track whether the gateway forwarded, whether upstream received and committed, and where the response dropped via correlated logs/traces.

### Gateway Retries Are Easily Overlooked

A client might suppress retrying POSTs, yet a proxy or service mesh may have automatic retries configured for all `5xx` responses or timeouts. When reviewing a contract, inspect **every layer** capable of replaying calls. "The client only sends one request" is insufficient to guarantee the service only receives one.

## 11. Security and Identity Boundaries Across Proxies

### 11.1. TLS Termination and Inter-Layer Connections

HTTPS protects the connection between the client and the TLS termination point. If TLS terminates at a reverse proxy, the proxy → backend leg is a separate connection requiring appropriate protection, typically TLS or a secured internal network matching the threat model. Seeing the HTTPS lock icon at the client does not automatically prove every internal hop is encrypted.

The gateway must validate tokens and propagate identity under a trusted contract. The backend must never accept a self-declared header like `X-User-Role: admin` merely because it appears in the request; it must verify the header was set by a trusted component, protected in transit, and permissions actually authorized.

### 11.2. Conditionally Trusting IP and Host Metadata

`X-Forwarded-For` can contain a list of IPs across multiple proxies. Using the first value directly when clients can supply their own header lets callers spoof IP-based rate limits or access controls. Define which proxies may set the header, strip/sanitize untrusted values, and determine the client IP from the verified proxy chain.

Similarly, applications must not use unvalidated `Host` or `X-Forwarded-Host` values to build password-reset links, callback URLs, or redirects to domains outside an allowlist. This is both a security issue and a URI contract integrity issue.

### 11.3. Inconsistent HTTP Parsing Creates Vulnerabilities

If a proxy and backend interpret an ambiguous HTTP/1.1 message differently—for example, conflicting or malformed `Content-Length` and `Transfer-Encoding` framing—it can lead to **request smuggling** or request boundary confusion. Layers must enforce strict parsing/framing rules, reject invalid messages, and never reinterpret them into different requests while forwarding.

Test cases to cover: duplicate headers, invalid lengths, control characters in headers, multi-layer encoded URIs, path traversal, oversized headers/bodies, and HTTP/1.1 vs. HTTP/2 differences. Public contracts need not expose sensitive security configs, yet consistent multi-layer handling must be verified.

### 11.4. Data That Must Not Pass Through Intermediaries Unconditionally

- Tokens/secrets: never log verbatim; never forward automatically to a different host on redirect.
- Cookies and session info: never reuse across wrong domains, paths, or tenants; verify `Secure`, `HttpOnly`, and `SameSite` for browser flows.
- Personalized data: never cache publicly without verified safety rules.
- Internal identity headers: accept only from authenticated, authorized components.
- Callback/webhook URLs: never open connections to internal addresses or untrusted origins merely because caller data asks for them.

## 12. Performance and Reliability: Optimizations Must Not Break Contracts

Intermediary layers are often added to boost performance: keep-alive pooling, HTTP/2 multiplexing, compression, edge caching, load balancing, and upstream protection. Each optimization carries conditions.

| Optimization | Benefit | Risk Without a Contract |
|---|---|---|
| Connection pooling / keep-alive | Reduces connection setup overhead | Framing mismatches can corrupt subsequent requests. |
| HTTP/2 multiplexing | Multiple streams per connection | Must handle pseudo-headers, flow control, and stream limits properly. |
| Response compression | Saves bandwidth | Wrong `Content-Encoding`, `Content-Length`, `Vary`, or validators. |
| Edge caching | Lowers latency and origin load | Stale data or leaking personalized responses. |
| Load balancing | Spreads load, improves availability | Inconsistent local state/sessions; shallow health checks masking real issues. |
| Timeouts and circuit breakers | Bounds wait times, stops cascading failures | Missing response does not guarantee backend did not run the command. |
| Rate limiting | Protects infrastructure | Clients need consistent `429`/`Retry-After` to avoid synchronized retry storms. |
| Mesh/gateway retries | Recovers transient failures | Duplicate side effects on POST/PATCH without idempotency. |

A `GET /health` check is appropriate when read-only and side-effect-free. However, an HTTP `200` from a reverse proxy does not prove downstream payment dependencies are healthy; distinguish liveness, readiness, and operational business checks.

## 13. Tracing a Request Across Multiple Layers

When an error occurs, the practical question is: "Where did this response originate, and how far did the original request get?" Observability data must correlate across layers.

### Trace Analysis Example

A customer sends:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: 9f37c62c-8c22-49b3-bde4-5f791ba3cf90
Content-Type: application/json
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

{"cartId":"cart_204"}
```

Corresponding logs might show:

| Layer | Observation | Meaning |
|---|---|---|
| Edge | Request received at 10:00:00.000; authenticated and forwarded | Proves edge saw the request, not that OMS committed. |
| Gateway | Sent upstream at 10:00:00.020; 3-second deadline | Shows forwarding time and wait threshold. |
| OMS | Accepted operation key, created processing record | Shows idempotency trace; final outcome still uncertain. |
| OMS/DB | Committed order `o_204` at 10:00:02.700 | Business effect confirmed at the source of truth. |
| Gateway | Wait timed out and returned `504` at 10:00:03.000 | Gateway did not receive the response in time. |
| Client | Received `504` and marked outcome unknown | Must look up by key/operation ID instead of creating a new order. |

The table data **only illustrates** one possible event sequence. In real operations, synchronize clocks and correlate logs/traces properly; timestamps across machines can drift. `traceparent` serves tracing, whereas idempotency keys identify business intent. Never use a trace ID as a deduplication key without an explicit contract and durable storage.

Useful metrics: `4xx`/`5xx` rates by originating layer, cache hit/miss ratios, per-hop latency, upstream timeouts, retry counts, WAF/rate-limit block counts, encoding error rates, and idempotency replay rates.

## 14. Testing Contracts Through Intermediaries

Testing services directly is insufficient: public APIs run **through the full chain of proxies, gateways, and caches**. Tests must traverse the exact endpoints real clients hit, while cross-checking authoritative backend state.

| Test Case | How to Verify | Expected Result |
|---|---|---|
| **URI routing** | Send same method and query through gateway; include percent-encoded chars | Backend receives exact resource and params, without tenant mix-ups. |
| **Method semantics** | Test GET, HEAD, POST, PUT, PATCH per contract | Methods are not altered unexpectedly; HEAD has no body. |
| **Status mapping** | Origin returns `201`, `202`, `204`, `409`, `429`, `503` | Gateway preserves or consistently maps semantics; no "wrapping in `200`". |
| **Hop-by-hop fields** | Send HTTP/1.1 `Connection` listing a field | Connection-specific field is not forwarded as end-to-end metadata. |
| **Compression** | Call with and without `Accept-Encoding: gzip` | Valid `Content-Encoding`, length, `Vary`, body, and validators. |
| **Conditional GET** | Matching and non-matching ETags | `304` has no body; cached copy is valid; `200` returns fresh data when updated. |
| **Private caching** | Two users/tenants call same URI with different permissions | Neither receives the other's data; shared caches obey policy. |
| **Range requests** | Send GET with `Range` to supported file | Appropriate `206` and `Content-Range`, never wrong byte ranges. |
| **Redirects** | Test `307`/`308` and cross-host links | Method/body preserved; credentials not leaked to unfamiliar hosts. |
| **Timeout after commit** | Simulate dropped response between backend and gateway | Client sees unknown outcome; recovery does not duplicate transactions. |
| **Multi-layer retries** | Both gateway/mesh and client have retry logic | Net business effect stays accurate under the idempotency contract. |
| **Forwarded metadata** | Try spoofing `X-Forwarded-For`/`Host` from external internet | Auth/IP limits/redirects never trust client-spoofed values. |
| **HTTP version translation** | Call via HTTP/1.1 and HTTP/2 through the same edge | Identical method/target/representation/semantics; no connection-specific header leaks. |
| **Malformed parsing** | Duplicate headers, conflicting framing, unusual encoded paths in safe tests | Layers reject consistently or follow well-defined rules. |

Quick header inspection tool:

```bash
curl -i --max-time 10 \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/products/p_204'
```

To test HEAD:

```bash
curl -I --max-time 10 \
  'https://api.example.test/v1/products/p_204'
```

The `example.test` URLs in this lesson are illustrative examples, not live services. Against real systems, use test environments and securely managed credentials. Client-side `curl` output should be correlated with gateway and backend logs/traces when investigating incidents.

## 15. Case Study Exercise: Gateway, CDN, and Orders Service

A team deploys the architecture: Mobile Client → CDN → API Gateway → Orders Service. They propose the following configurations:

1. CDN caches every `GET /v1/orders/{id}` response for 10 minutes keyed solely by path.
2. Gateway automatically retries every request on upstream `504`, including `POST /v1/orders`.
3. Reverse proxy compresses JSON responses with gzip while keeping the origin's `Content-Length` and strong `ETag` from the uncompressed body.
4. Gateway converts every `409 Conflict` from Orders Service into `200 OK` with body `{"success":false}`.
5. Backend uses the first `X-Forwarded-For` value to enforce IP rate limits even when clients can send that header.
6. API returns `GET /v1/orders?limit=50` with public cache headers, even though private orders require authentication.

**Question:** For each configuration, identify the HTTP semantics or security risk and propose a fix. Which cases risk duplicate business effects? Which risk data exposure?

**Suggested Resolutions:**

- **(1)** Caching private orders keyed solely by path can serve one user's/tenant's data to another and return stale data. Enforce authorization at origin/gateway and apply `private`/`no-store` or properly partitioned shared-cache policies per RFC 9111; never use a path-only cache key.
- **(2)** `504` does not prove the backend did not record the order. Forbid blind POST retries; use durable idempotency keys, status lookups, bounded retries, and retry deadlines.
- **(3)** Compression changes byte content, so `Content-Encoding`, framing/`Content-Length`, `Vary: Accept-Encoding`, and validators must be updated accordingly; verify signatures/digests if present.
- **(4)** `409` conveys state conflict; converting it to `200` misleads clients, metrics, and retries. Preserve `409` or publish a genuinely semantic-preserving error mapping and schema.
- **(5)** Forwarding headers must be sanitized by trusted proxies; backends should rely only on verified proxy chains. Never treat arbitrary client-supplied headers as verified IPs.
- **(6)** Public catalog GETs may be cached under suitable policies; private order GETs must honor authorization and private caching. No single cache rule applies to every GET merely because they share the same method.

**Extension Exercise:** Redraw the connection chain showing TLS termination points and per-layer deadlines. Design a "commit upstream then drop response" test and describe how to prove only one order is created despite gateway retries. Then build a contract test table specifically covering `ETag`, `304`, `Accept-Encoding`, and two-tenant data isolation.

## 16. Key Takeaways

**Intermediaries may change how messages are transported, yet must preserve HTTP semantics and the business contract.** URIs, methods, statuses, headers, and representations carry information clients and servers rely on to make decisions; proxy corruption of any element can cause everything from display bugs to duplicate transactions or data leaks.

Clearly separate **hop-by-hop** headers from end-to-end metadata; honor caching and content negotiation; protect identity across TLS/proxies; govern redirects, timeouts, and retries; and above all, never infer an operation failed solely because a gateway returned `504`. A reliable integration API is tested **through the exact chain of components real users traverse**, verifying both HTTP responses and final business state.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (methods, statuses, intermediaries, headers, representations); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (caching and conditional requests); [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) (message framing and parsing); [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) (protocol versions); [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239) (forwarding metadata); [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) (link relations); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (error representation); [W3C Trace Context](https://www.w3.org/TR/trace-context/) (cross-layer tracing).
