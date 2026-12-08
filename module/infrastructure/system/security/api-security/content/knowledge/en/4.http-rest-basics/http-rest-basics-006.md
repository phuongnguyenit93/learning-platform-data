# How Caches, Proxies, and Intermediaries Affect Security

## 1. Why Are Caches and Intermediaries Part of the Security Model?

An API rarely communicates directly from client to application. Requests often traverse CDNs, reverse proxies, load balancers, API gateways, WAFs, service meshes, and multiple caches before reaching the application service. Responses can also be stored, transformed, compressed, decompressed, forwarded, or re-served by these components.

Each intermediary can alter how the system perceives the caller's identity, target address, scheme, path, headers, connection state, and response payload. Caches can also serve stored data without invoking the application at all. Consequently, a sound authorization check in application code can still be defeated if a cache serves another user's response; IP-based rate limits can fail if a proxy forwards untrusted addresses; and a WAF may inspect a request differently from the backend, creating parsing vulnerabilities.

Common risks include:

- Personal data, tokens, or tenant-specific responses stored in a shared cache and served to other users.
- Cache keys missing a critical parameter, causing two distinct requests to receive the same response.
- Attackers poisoning caches via `Host`, headers, or parameters excluded from the cache key.
- Proxies overwriting or mistakenly trusting `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, or `Host`, corrupting the source IP, scheme, or trusted application host.
- CDNs, WAFs, and backends interpreting body length, paths, or headers differently, enabling request smuggling or control bypasses.
- TLS terminating at the first proxy while subsequent internal network hops carry sensitive data unencrypted.
- Proxies automatically retrying a request with side effects, causing orders, transactions, or notifications to execute multiple times.

In API security design, map the entire path of both requests and responses. At every hop, define which data is trusted, which component has authority to modify headers, which caches are allowed to store data, and which controls must be re-enforced by the application.

## 2. Types of Intermediaries and Trust Boundaries

| Component | Common Role | Security Risks to Evaluate |
|---|---|---|
| Forward proxy | Acts on behalf of clients to access external networks | Credential leakage, destination control, and access logging |
| Reverse proxy | Receives public requests and forwards them to backends | Trusting spoofed Host/Forwarded headers, path rewrites, TLS termination |
| Load balancer | Distributes requests across instances | Affinity mismatches, duplicate retries, backend address disclosure, inconsistent limits |
| CDN / edge cache | Serves content near clients and caches responses | Personal response leakage, cache poisoning, incomplete cache keys |
| API gateway | Routing, preliminary auth, quotas, and protocol translation | Policy drift from application, headers modified or dropped |
| WAF | Detects or blocks suspicious requests | Parser differentials with backend, false negatives/positives, bypasses |
| Service mesh / sidecar | Encrypts, routes, and observes internal traffic | Incorrect workload identity, policy mismatch across services |
| Browser cache | Stores responses on the client side | Sensitive data persisting on shared devices or after logout |

Not all intermediaries deserve equal trust. A CDN may be operated by a third party; an internal proxy may be managed by another team; user devices may be shared or compromised. Clarify:

1. Who operates the component and who has permission to change its configuration?
2. Can the component read bodies, cookies, `Authorization`, or personal data?
3. Can it add, modify, or strip headers or rewrite paths?
4. Does it store requests/responses, log bodies, or create copies of data?
5. How does the backend authenticate the intermediary: private network, mTLS, workload identity, or cryptographic signatures?
6. If the component fails or is bypassed, does the backend still enforce authentication, authorization, and resource limits?

The trust model must cover both external and internal hops. Never treat a request as trustworthy merely because it arrives from a private IP address or a cluster subnet.

## 3. How HTTP Caching Works

An HTTP cache stores responses so they can be reused for matching future requests. Caches can live in browsers, reverse proxies, CDNs, or gateways. Whether a response can be stored and reused depends on the method, status code, cache-control headers, validators, and the cache's own policy.

A cache typically follows these steps:

1. Compute a cache key from the request, usually starting with the method and target URI; headers listed in `Vary` may extend the key.
2. Look up a stored response matching the cache key.
3. Check whether the response is fresh or stale based on freshness lifetime and response age.
4. If fresh and allowed for reuse, return the stored response.
5. If stale, optionally send a conditional request to the origin using `If-None-Match` or `If-Modified-Since`.
6. If the origin returns `304 Not Modified`, the cache may reuse the stored body and update metadata; if the origin returns a new response, the cache updates its entry per policy.

Critical security point: when a cache serves a response, the application may not be called at all. Therefore, permission checks inside application code alone cannot protect a cached response. Cache keys and cache directives must ensure responses are only reused within the exact identity and context scope.

### 3.1 Distinguishing Cache-Control Directives

| Directive | Meaning | Security Notes |
|---|---|---|
| `no-store` | Compliant caches must not store the request or response | Use for sensitive data that must never be cached; does not purge previously stored copies |
| `no-cache` | May store, but must revalidate with origin before reuse | Does not mean "do not store" |
| `private` | Response is only for a private cache, not a shared cache | Useful for personal responses cacheable in the user's browser |
| `public` | Allows shared caches to store the response under appropriate conditions | Do not use carelessly for user-dependent data |
| `max-age=N` | Maximum freshness lifetime in seconds | Choose duration based on sensitivity and data change rate |
| `s-maxage=N` | Freshness lifetime for shared caches; overrides `max-age` on shared caches | Carefully audit CDNs/reverse proxies using shared caches |
| `must-revalidate` | Once stale, must revalidate before reuse | Prevents serving stale responses when the origin is unreachable |
| `proxy-revalidate` | Requires shared caches to revalidate stale responses | Applies to shared caches |
| `no-transform` | Prohibits compliant intermediaries from altering payload content | Useful when transformations could break signatures or integrity checks |

Example of a response that must not be stored:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
~~~

Example of a personal response cacheable privately in the browser but not in shared caches:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
Vary: Accept-Language
Content-Type: application/json
~~~

Example of a public response safely cacheable by a CDN for a short duration:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=120
ETag: "catalog-v42"
Content-Type: application/json
~~~

These examples are illustrative. Real policies must consider data sensitivity, identity, volatility, CDN behavior, and service contracts. `no-store` is a directive for HTTP-compliant caches; it cannot stop malicious actors, debugging tools, or logging systems from deliberately copying data.

### 3.2 `no-cache` vs. `no-store`

These two directives are frequently confused:

- `Cache-Control: no-cache` allows a cache to store the response, but forces revalidation before reusing it.
- `Cache-Control: no-store` instructs the cache not to store the response at all.

If a response contains personal data or secrets that neither browsers nor shared caches should store, use `no-store`. If you want the browser to retain a copy while checking with the server before every reuse, `no-cache` combined with validators and proper authorization checks may be considered.

Do not infer policy solely from directive names in application code. Inspect the actual headers after traversing CDNs and gateways, since intermediaries can overwrite, merge, or strip headers.

## 4. Classifying Data Before Enabling Caching

Not every response shares the same security requirements. Responses can be classified as follows:

| Response Type | Examples | Starting Policy |
|---|---|---|
| Public, non-personalized | Public catalog, version metadata | Shared cache acceptable with TTL and validators |
| Public, frequently changing | Displayed exchange rates, public status | Short TTL, revalidation, or controlled purging |
| Personalized | User profile, shopping cart, order history | Usually `private`; consider `no-store` based on sensitivity |
| Sensitive | Tokens, payment data, identity records | `no-store`; also control intermediary logs and copies |
| Tenant-scoped content | Reports, settings, project data | Do not put in shared caches unless tenant partitioning in keys is proven safe |
| Context-dependent error responses | `401`, `403`, `404`, `429` | Avoid shared caching if outcomes depend on principal, quota, or current state |

These are starting guidelines, not absolute rules for every status code. Evaluate the body, headers, cookies, and access permissions of every response. For instance, a `404` page can disclose object existence; a `429` response can reflect a tenant's quota; a `401` response can carry challenges or authentication details.

For authenticated APIs, the safer default is setting explicit cache policies per endpoint category. Never let a CDN assume all `GET` responses are public. `GET` can return personal data; conversely, some public data can be safely cached if cache keys and policies are properly designed.

## 5. Cache Keys, `Vary`, and Data Leakage Risks

The cache key determines which stored response can be reused for a given request. If two requests differ in access permissions but the cache maps them to the same key, a response can be served to the wrong user.

Example endpoint:

~~~http
GET /api/me HTTP/1.1
Authorization: Bearer user-A-token
~~~

If the CDN caches solely by URL and ignores identity, User A's response may be served to User B. Setting `Vary: Authorization` is not a good default fix for this design flaw: tokens have high cardinality, risk leaking into cache keys or logs, and shared caches have specific rules around `Authorization`. For personal endpoints, it is usually best to avoid shared caching and return `Cache-Control: private` or `no-store` as required.

### 5.1 When to Use `Vary`

`Vary` declares which request headers affect the response representation. Example:

~~~http
Vary: Accept-Encoding, Accept-Language
~~~

Caches need to distinguish gzip-compressed responses from uncompressed ones, or Vietnamese content from English content. If the origin varies responses by a header that the cache omits from its key variants, clients may receive the wrong content.

Key considerations:

- Only include headers in `Vary` that genuinely affect the representation.
- Never use `Vary` as an authorization mechanism.
- `Vary: Cookie` or `Vary: Authorization` can explode key cardinality and increase operational risk; consider disabling shared caching instead.
- If responses depend on tenant, role, or permissions, enforce controls at the application layer and avoid plain URL-based shared caching.
- Verify how your CDN normalizes headers and cache keys; some providers allow custom cache-key configurations beyond `Vary`.

### 5.2 Is Putting Identity in the Cache Key Always Safe?

No. Adding a user ID or tenant ID to a cache key can partition responses across users, but it is only safe when that value is derived from an authenticated identity at a trusted layer. Never use client-set `X-Tenant-ID`, `X-User-ID`, or query parameters as identity proof. If a proxy builds cache keys from unverified headers, attackers can spoof values or flood the cache with entries.

If caching personalized responses at an intermediary layer is truly necessary, build keys from the verified principal, active permissions, data version, and every factor affecting content. Include cross-tenant/cross-user tests, invalidation upon permission changes, and controls ensuring raw tokens never appear in keys or logs.

## 6. Cache Poisoning and Cache Deception

### 6.1 Cache Poisoning

Cache poisoning occurs when an attacker tricks a cache into storing an unsafe response and serving it to other users. A common cause is the origin using an unkeyed header or request value to generate response content while the cache omits that value from its cache key.

For example, an application builds absolute links from `Host` or `X-Forwarded-Host`. An attacker sends a request with an arbitrary `Host`; the origin reflects that value in the response; the CDN caches the response under the canonical URL without differentiating the altered header. Other users then receive the poisoned content.

Countermeasures:

- Only accept `Host` values on an allowlist of valid domains; reject unexpected hosts at both edge and application.
- Never construct absolute URLs, redirects, or sensitive links from arbitrary client-supplied headers.
- Only trust `Forwarded`/`X-Forwarded-*` when requests arrive from an authenticated proxy that strips client-supplied values.
- Audit every header influencing output; intentionally include them in the cache key or disable shared caching.
- Never reflect unvalidated input into cacheable responses.
- Purge poisoned cache entries immediately upon discovery; fix both the root cause and cache key scope.

### 6.2 Web Cache Deception

Web cache deception happens when a cache interprets a URL as a cacheable static asset while the application resolves it to a personal endpoint. For example, an application serves a user's profile at `/account/profile`; an overly broad CDN rule caches any path ending in `.css` or `.jpg` as a static asset. If path routing or normalization still routes `/account/profile/avatar.css` to the profile endpoint and the CDN caches it, personal data is exposed.

Countermeasures:

- Only cache an explicit allowlist of defined static paths/assets; avoid broad rules based solely on file extensions.
- Align path normalization behavior across CDN, proxy, and application.
- Ensure personal endpoints always emit explicit cache directives; configure the CDN to respect them or apply equivalent protection rules.
- Test paths containing dots, encoded slashes, parameters, trailing slashes, and path variants.
- Never let fallback routes return personal content for URLs the CDN treats as public assets.

### 6.3 Invalidation and Permission Changes

Short TTLs do not solve every case. If a user's permissions are revoked, a cached response may still be served until expiration. For data with changing access rights, determine:

- Should shared caching be used at all?
- Which events must trigger a purge/invalidation: data updates, tenant changes, permission revocations, account locks, logouts, or object deletions?
- Is purging guaranteed to reach all edge locations, and what is the maximum propagation delay?
- While purging is in progress, can the endpoint temporarily switch to `no-store` or enforce origin checks?

Cache invalidation is part of permission lifecycle and data lifecycle management. Never assume logging out of the application automatically clears browser caches or CDN caches.

## 7. Conditional Requests, ETags, and Revalidation Risks

`ETag` and `Last-Modified` save bandwidth by letting clients/caches ask whether a response has changed:

~~~http
GET /api/reports/123 HTTP/1.1
If-None-Match: "report-v7"
~~~

If the representation has not changed, the server may return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "report-v7"
Cache-Control: private, no-cache
~~~

The client/cache then reuses its stored body. Therefore, a `304` response also carries security significance: it affirms that the corresponding representation remains valid for reuse.

Rules to follow:

1. Authenticate the caller and verify object access permissions before returning `304`.
2. Never treat a client knowing an ETag as proof that they are authorized to read the data.
3. When permissions change, ensure old validators and cache entries can no longer authorize reuse of the stored body.
4. Do not derive ETags predictably from sensitive data if comparison could leak content or state.
5. Consider weak ETags (`W/`) when only semantic equivalence is needed; strong ETags apply when byte-for-byte equivalence is required.
6. Ensure ETags are computed per exact representation, including language or compression variants when applicable.

`Last-Modified` likewise does not replace authorization. Timestamps may lack granularity or fail to reflect permission changes. Always evaluate authorization against the current principal.

## 8. Proxy Headers and Source Identity

Reverse proxies typically terminate client connections and open new connections to backends. As a result, the backend sees the proxy's IP rather than the client's original IP. Proxies can forward metadata via:

- `Forwarded` per RFC 7239.
- `X-Forwarded-For` for client/proxy addresses.
- `X-Forwarded-Proto` for the original scheme, e.g., `https`.
- `X-Forwarded-Host` for the original host.
- `X-Forwarded-Port` for the external port.
- Vendor-specific headers such as `X-Real-IP` or `X-Original-URI`.

These headers are not automatically trustworthy. Clients can send them directly. If a proxy simply appends to a client-sent header and the backend reads the first element, an attacker can spoof source IPs, bypass IP allowlists, or evade rate limits.

### 8.1 Safe Handling Patterns

- Ensure the backend only accepts traffic from designated proxies; enforce source restrictions via firewalls, network policies, or mTLS/workload identity.
- Edge proxies must strip client-supplied forwarding headers before generating authoritative values.
- Configure the application framework to trust only the exact hop count or known proxy IP ranges.
- When parsing `X-Forwarded-For` chains, understand proxy ordering and extract the client IP relative to trusted proxies; never blindly pick the first or last element.
- Never use forwarding headers to grant business permissions; IP should only serve as a signal for logging, anomaly detection, or network policies.
- Log both the direct peer IP connected to the backend and the resolved client IP alongside its derivation source for investigations.

Example chain:

~~~text
Client -> Edge proxy -> Internal load balancer -> API

TCP peer at API: 10.0.4.12 (load balancer)
X-Forwarded-For: 198.51.100.27, 10.0.2.8
~~~

If `10.0.4.12` and `10.0.2.8` belong to the trusted proxy list and the edge proxy overwrote incoming headers, the resolved client IP is `198.51.100.27`. If you do not know who constructed the chain, never use it as a basis for blocking or granting access.

### 8.2 Scheme and Host After TLS Termination

A proxy may accept HTTPS from the client and forward plain HTTP internally. If the backend does not know the original scheme, the application may:

- Generate redirects to HTTP, exposing data or causing redirect loops.
- Issue cookies missing the `Secure` attribute.
- Generate absolute URLs with the wrong host.
- Create callbacks or password reset links pointing to an attacker-controlled domain.

Only trust `X-Forwarded-Proto` and `X-Forwarded-Host` from trusted proxies. Configure a canonical host in application settings whenever possible; validate against a host allowlist before generating redirects, email URLs, or callbacks. Session cookies should carry `Secure`, `HttpOnly`, and appropriate `SameSite` attributes even when TLS terminates at the edge.

## 9. TLS Termination and Protecting Internal Hops

Terminating TLS at a CDN or load balancer can be sensible for offloading computation and certificate management. However, client-to-edge TLS does not automatically protect the edge-to-backend segment.

Evaluate each segment:

| Connection Segment | Security Questions |
|---|---|
| Client → CDN/edge | Does certificate match domain? Are TLS versions/ciphers strong? Is HSTS enabled? |
| CDN → load balancer | Is it encrypted? Is origin authenticated? Can the CDN be bypassed via direct access? |
| Load balancer → service | Is TLS or mTLS enabled? Is workload identity verified? |
| Service → service | Is mutual authentication, network policy, and audience/identity validation enforced? |
| Proxy → external dependency | Are certificates, hostnames, and egress policies verified? |

For sensitive data or multi-zone networks, encrypt internal hops as well and authenticate peers using mTLS or workload identity. If plain internal HTTP is used, document a clear risk assessment covering network isolation, infrastructure tenancy, sniffing exposure, and access controls.

Backends should block direct access whenever the architecture requires all traffic to flow through a controlled edge. If the backend remains directly reachable from the Internet, attackers can bypass the WAF, rate limits, and header sanitization at the proxy. Never treat a private IP address as sole proof of service identity.

## 10. Parsing Differentials Between Proxy and Backend

A single request may be parsed by multiple components under slightly different rules. If a proxy and backend disagree on message boundaries, paths, or headers, an attacker can make them see two different requests.

### 10.1 HTTP Request Smuggling

Request smuggling typically stems from disagreements in how hops determine body length, especially when requests contain conflicting indicators such as `Content-Length` and `Transfer-Encoding`. One component may honor one header while another honors the other, causing trailing bytes to be interpreted as the start of the next request on a reused connection.

Countermeasures:

- Keep proxies and backends updated and configured with aligned HTTP framing behavior.
- Reject requests with ambiguous framing or conflicting length headers rather than trying to "fix" them differently across hops.
- Normalize and strip hop-by-hop headers per HTTP specifications before forwarding.
- Restrict or disable connection reuse if any component cannot guarantee safe framing.
- Test HTTP/1.1, HTTP/2, and HTTP/3 paths, paying special attention to HTTP/2-at-edge to HTTP/1.1-at-origin downgrades.
- Monitor anomalies such as mismatched responses, hanging requests, inconsistent `400` errors, or abrupt connection closes.

Never write custom HTTP parsers when maintained libraries and proxies are available. When chaining multiple products, test the entire chain rather than testing each component in isolation.

### 10.2 Hop-by-Hop Headers

Certain headers apply only to a single connection and must not be forwarded verbatim across hops. The `Connection` header can also list additional hop-by-hop headers. Proxies must process these properly so headers intended for an upstream hop do not influence downstream hops.

Never blindly forward all client headers to the backend. Define an allowlist of required business headers, strip client-spoofed internal headers, and attach authoritative proxy metadata. Headers such as `Connection`, `Keep-Alive`, `Transfer-Encoding`, `TE`, `Trailer`, `Upgrade`, and `Proxy-Authorization` must be handled according to hop-by-hop semantics.

### 10.3 Path Normalization and Routing

Proxies, WAFs, and frameworks may differ in how they decode `%2F`, resolve `.` and `..` dot segments, collapse duplicate slashes, handle trailing slashes, handle case sensitivity, or normalize Unicode characters. If a WAF inspects `/public/../admin` one way while the backend normalizes it to `/admin`, a request can bypass security policies.

Countermeasures:

- Enforce one canonical path rule consistently across edge, gateway, and application.
- Never evaluate authorization against one path form and route using a differently normalized form.
- Reject paths with ambiguous or unnecessary encodings.
- Test encoded slashes, double encoding, dot segments, duplicate slashes, trailing slashes, and Unicode normalization.
- Prefer structured route matching; never concatenate arbitrary input paths into internal paths.

## 11. Proxy Retries, Timeouts, and Side Effects

Reverse proxies or load balancers may automatically retry when an upstream errors, resets a connection, or times out. While helpful for availability, this can cause operations to execute multiple times.

For example, a client sends `POST /payments`; the backend creates the transaction, but the response is lost before reaching the proxy. The proxy retries against another instance, creating a second transaction. The client only sent one request, yet the system recorded two side effects.

Design rules:

- Only automatically retry safe or idempotent methods/operations unless the application explicitly guarantees duplicate safety.
- For order creation, payments, notifications, or resource provisioning, use idempotency keys validated at the business layer and persisted durably.
- Align timeouts across client, proxy, gateway, and service; outer timeouts should exceed inner timeouts plus response-handling overhead.
- Do not let independent retry layers multiply total attempts. Set an overall retry budget and limit retries to one layer with sufficient context.
- When timeouts yield uncertain outcomes, offer a status-lookup API using the idempotency key or operation ID instead of blindly re-issuing the command.
- Track request IDs and attempt IDs to distinguish initial requests from retries.

Proxies may buffer request bodies before forwarding to backends. Bound buffer sizes, body read timeouts, connection counts, and concurrent requests to prevent memory exhaustion or connection starvation. Edge limits do not replace re-validation at the application layer.

## 12. Caching, Authentication, and Authorization in Multi-Tenant APIs

In multi-tenant systems, caches must preserve tenant and permission boundaries. A response may depend on:

- The active tenant.
- The user and roles.
- Object-level permissions.
- Business state, such as an order's current workflow step.
- Feature flags or subscription tiers.
- Language, format, and data region.

If a cache key omits factors affecting the response, or if a cache fails to revalidate permissions before serving, cross-tenant data leakage can occur. Not every factor belongs in a cache key; for personalized responses, disabling shared caching is usually simpler and safer.

Core principles:

1. Authenticate and authorize at the application for every request that reaches the origin.
2. Never treat a cache hit as proof that the caller is authorized.
3. Never partition caches using client-supplied IDs without validating against the principal.
4. For public data, cache only when responses genuinely do not depend on permissions or identity.
5. For private data, use `private` caches or `no-store` per sensitivity; configure CDNs not to override headers and force-cache.
6. Implement invalidation when permissions change, objects are deleted, or tenants are switched.
7. Test two users and two tenants hitting identical URLs with different permissions.

If the application uses internal caches (Redis, in-memory caches), the same rules apply. Internal caching is never a reason to skip tenant scoping, authorization, or TTLs.

## 13. Security Headers Across Intermediaries

Proxies can add, remove, or overwrite response headers. Decide which component holds final responsibility for each header:

| Header | Purpose | Considerations with Proxies |
|---|---|---|
| `Strict-Transport-Security` | Instructs browsers to prefer HTTPS | Only emit over valid HTTPS hosts; evaluate `includeSubDomains` scope |
| `Content-Security-Policy` | Restricts content sources browsers may load | Prevent proxies from overwriting policies in ways that weaken protection |
| `X-Content-Type-Options: nosniff` | Prevents certain MIME sniffing behaviors | Ensure it is not stripped from final responses |
| `Referrer-Policy` | Limits referrer information sent outbound | Verify responses through CDNs and across redirects |
| `Permissions-Policy` | Restricts browser features | Keep aligned with application policy |
| `Cache-Control` | Controls response storage and reuse | CDNs may apply override rules; inspect actual edge headers |
| `Set-Cookie` | Sets or updates cookies | Avoid improperly merging multiple `Set-Cookie` headers; preserve `Secure`/`HttpOnly`/`SameSite` |

Never assume headers emitted by the application reach the client intact. Inspect responses at the edge and from real clients. If a proxy injects security headers, manage configurations centrally to avoid two layers emitting conflicting values. For cookies, ensure proxies do not accidentally strip `Secure` or corrupt `Domain`/`Path`.

## 14. Designing Cache and Proxy Policies per Endpoint

An endpoint matrix prevents overly broad global configurations:

| Endpoint | Data / Side Effect | Cache | Proxy / Gateway |
|---|---|---|---|
| `GET /catalog` | Public catalog | Shared cache, short TTL, ETag | Host allowlist, request rate limits |
| `GET /me` | Personal profile | `private` or `no-store`; no shared cache | Authentication; forwarding headers only from trusted proxies |
| `GET /orders/{id}` | Object-scoped data | Usually no shared cache; check permissions before `304` | Block gateway bypass; bound body/timeouts |
| `POST /payments` | Financial side effect | No cache | Idempotency, no blind retries, audit logging |
| `GET /reports/{id}/download` | Tenant-scoped file | Custom policy; time-limited signed URLs if using CDN | Authorize when issuing URLs; enforce egress limits |
| `GET /health` | Operational status | Usually non-public; minimal exposure | Restrict access to monitoring networks only |

For CDN downloads, short-lived signed URLs or tokens can grant temporary access. Tokens must be time-bounded, scoped to specific resources, and least-privilege; avoid exposing tokens in logs or referrers. When permissions are revoked, use short TTLs, revocation lists, or origin-validation hooks as required.

## 15. Example: Response Configuration for Profile and Catalog APIs

Suppose a system exposes two endpoints:

- `GET /api/me`: returns the logged-in user's profile.
- `GET /api/catalog`: returns a public catalog.

Profile response:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
Vary: Accept
~~~

The application validates the token, extracts the user ID from the principal, checks account status, and returns the exact user's profile. The CDN is configured to bypass caching for `/api/me`, and browsers are instructed not to store the response. Never use client-sent `X-User-ID` to select the profile.

Catalog response:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=120
ETag: "catalog-v42"
Vary: Accept-Language, Accept-Encoding
Content-Type: application/json
~~~

The CDN can cache the catalog response by URL and language/compression variants. The origin enforces canonical hosts and serves strictly public data. When the catalog changes, the system updates the ETag and purges the cache per defined procedures.

If a `GET /api/catalog` request carries a login cookie while its content remains completely public, verify that the cookie does not alter the response and the CDN does not use cookies to personalize or fragment caches unexpectedly. If content depends on subscription tier or tenant, the endpoint is no longer a simple public response and requires a different policy.

## 16. Testing Cache and Intermediary Security

Tests must traverse the real production-like path rather than calling the application directly:

| Test Category | Scenario | Expected Result |
|---|---|---|
| Cache isolation | User A requests first, then User B requests the same URL | B does not receive A's private response |
| Tenant isolation | Two tenants request an endpoint with the same resource ID | No cross-tenant data leakage |
| Cache directives | Inspect sensitive responses across browser/CDN | No shared cache entries outside policy |
| Conditional requests | User loses access and sends an old ETag | Server checks permissions and refuses unauthorized `304` |
| `Vary` | Change `Accept-Language`/`Accept-Encoding` | Receives matching variant without mixing responses |
| Cache poisoning | Alter `Host`, `Forwarded`, query, or unkeyed headers | Does not poison responses served to other users |
| Cache deception | Append static suffixes/encoded paths to personal endpoints | CDN does not cache personal responses |
| Forwarded headers | Client injects fake `X-Forwarded-For` | Edge proxy strips and sets authoritative metadata |
| Direct origin | Call backend bypassing CDN/gateway | Blocked or still fully protected |
| TLS hops | Inspect edge-to-origin and service-to-service configs | Encrypted and authenticated per requirements |
| Parser differentials | Send ambiguous framing and varied path encodings | Consistently rejected; no smuggling or bypass |
| Retries | Upstream times out after processing POST | No duplicate side effects created |
| Header integrity | Inspect final response after CDN/proxy | Security headers and `Set-Cookie` preserved |

In test environments, use two separate accounts and two separate tenants; never use real production data. Test cache poisoning and request smuggling only in authorized environments with visibility into both edge and backend layers.

## 17. Monitoring and Investigation

Trace request paths using correlation IDs or trace IDs across proxies, gateways, and services. Useful telemetry fields include:

- Verified client IP, direct peer IP, and trusted proxy chain.
- Canonicalized host/scheme, resolved route, and selected upstream.
- Cache status: `HIT`, `MISS`, `BYPASS`, `REVALIDATED`, or provider equivalents.
- Cache keys with secrets stripped; never log tokens, cookies, or sensitive data.
- Final response status, `Age`, `ETag`, `Cache-Control`, and `Vary`.
- Retry counts, upstream attempts, timeouts, and parsing errors.
- CDN/gateway/WAF configuration version and change timestamps.

Monitor for warning signals:

- Cache `HIT`s on endpoints classified as personal or sensitive.
- Sudden spikes in cache hit ratio following rule changes.
- High volume of requests carrying non-allowlisted `Host` or `Forwarded` headers.
- Unusual divergence between derived client IP and peer IP, or sudden shifts.
- Spikes in `304` responses, especially on endpoints where permissions change frequently.
- Requests accepted at the edge but repeatedly rejected by the backend.
- Rising retries, multiple attempts for the same operation ID, or repeated POST executions.
- Disappearing security headers or `Cache-Control` mismatches between origin and edge.

Logs must avoid capturing `Authorization`, session cookies, full signed URLs, or sensitive bodies. When investigating cache keys, use fingerprints or masked values. Restrict log access and retention because proxy logs often capture URLs, query strings, and sensitive metadata.

Treat CDN and proxy configuration changes as security changes: review, stage-test, roll out gradually, monitor metrics, and maintain a rollback plan. A single misconfigured cache rule can leak data even when application code has not changed.

## 18. Common Design Mistakes

1. **Caching every GET:** ignoring that GET requests can return personal or tenant-scoped data.
2. **Confusing `no-cache` with `no-store`:** responses can still be stored.
3. **Relying solely on `Vary: Authorization`:** turning a header into a cache key does not replace authorization and cache-scope design.
4. **Trusting `X-Forwarded-For` from any source:** enables IP spoofing, rate-limit evasion, and allowlist bypass.
5. **Directly reachable backends:** requests can bypass the WAF, gateway, and header sanitization.
6. **Un-allowlisted `Host` headers:** enables redirects, reset link hijacking, or response poisoning via `Host`.
7. **Mismatched path normalization between proxy and backend:** enables route or authorization bypasses.
8. **Skipping permission checks before `304`:** re-authorizes cached responses for callers who lost access.
9. **Automatic POST retries:** creates duplicate side effects or transactions.
10. **Encrypting only client-to-edge:** leaves internal network traffic exposed in plaintext.
11. **Not testing final response headers:** proxies may overwrite security headers or `Cache-Control`.
12. **Failing to purge on permission/data changes:** stale responses remain accessible after policy updates.

## 19. Cache and Intermediary Review Workflow for an API

When designing or modifying an endpoint, work through these steps in order:

1. Diagram the request path from client through CDN, proxy, gateway, WAF, and load balancer to the service, along with the return path.
2. Identify trust boundaries, the owner of each intermediary, and which headers each hop may add or modify.
3. Classify responses as public, personal, tenant-scoped, or sensitive; specify whether browser and shared caches may store them.
4. Set `Cache-Control`, validators, `Vary`, and cache keys based strictly on factors that genuinely affect the response.
5. Verify consistent `Host`, `Forwarded` headers, path normalization, and HTTP framing across all hops.
6. Define TLS termination and internal encryption/authentication at every internal hop.
7. Control retries, timeouts, buffering, body sizes, and concurrency at both proxies and applications.
8. Define purge/invalidation triggers when data or permissions change.
9. Test cross-user, cross-tenant, cache poisoning/deception, parser differentials, and direct-origin access.
10. Set up safe logging/metrics, govern config changes, and rehearse rollbacks.

## 20. Review Checklist

- [ ] All relevant CDNs, proxies, gateways, WAFs, load balancers, meshes, and caches are mapped.
- [ ] Trust boundaries and trusted sources are defined for every forwarding header.
- [ ] Host and scheme are canonicalized; redirects and absolute URLs never depend on arbitrary input.
- [ ] Personal/sensitive endpoints set explicit `Cache-Control` and cannot be overridden by shared caches.
- [ ] Cache keys and `Vary` cover every factor affecting representations; caches are never used as an authorization mechanism.
- [ ] Cross-user, cross-tenant, conditional request, and permission-revocation invalidation tests are complete.
- [ ] Proxies strip client-spoofed headers and backends only accept traffic from authorized sources.
- [ ] Framing, path, and header parsing are consistent between intermediaries and origin.
- [ ] TLS and peer authentication are evaluated at every hop, including edge-to-origin.
- [ ] Retries are bounded and side effects are protected by idempotency.
- [ ] Security headers, cookies, and `Cache-Control` are verified on the final response.
- [ ] Logs and metrics do not expose tokens, cookies, signed URLs, or personal data.

Caches and intermediaries improve performance, availability, and perimeter defense, while also becoming part of the trust boundary and data flow. When cache scoping, header forwarding, TLS, parsing, and retries are designed consistently with API authentication, authorization, and business logic, intermediary layers reinforce security instead of accidentally creating bypass paths.
