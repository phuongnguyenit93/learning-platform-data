# Headers added, modified, or cached by CDNs

> **Chapter:** Proxy and origins  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser defenses with Spring Security, from CSRF, CORS, security headers, CSP, HSTS, HTTP firewall to sessions, across both Servlet and Reactive.  
> **Lesson focus:** Tracking **request headers** that a CDN adds/modifies/strips/forwards to Spring and **response headers** that a CDN stores, overwrites, or replays from cache; designing trust boundaries and cache policies so authentication, private data, CORS, CSP, HSTS, and CSRF are never compromised.

## 1. Learning outcomes

After this lesson, learners can:

1. Trace request/response paths through browser → CDN → load balancer → Spring, distinguishing **cache HIT** and **cache MISS**.
2. Classify headers a CDN **adds**, **overwrites**, **strips**, **forwards**, **normalizes**, and **replays from cache** in both directions.
3. Explain the differences between **cache key policy**, **origin request policy**, and **viewer response headers policy**.
4. Design a trust contract for `Forwarded`, `X-Forwarded-*`, `Host`, `Origin`, `Authorization`, `Cookie`, and vendor-specific headers.
5. Accurately distinguish `Cache-Control: no-store`, `private`, `no-cache`, `public`, `max-age`, `s-maxage`, and `Vary`.
6. Avoid accidentally caching personalized HTML/APIs, tenant data, sessions, CSRF tokens, `Set-Cookie`, login redirects, or `Authorization`-bearing responses.
7. Understand why a cache HIT can **bypass Spring Security completely**, and why a response that looks "right at origin" can still break in the browser.
8. Keep CORS accurate by `Origin` and cache keys, HSTS/CSP aligned with response policies, without treating security headers as "authenticated" signals.
9. Write defensive configs for Servlet, WebFlux, and CDNs, testing two users/tenants, HIT/MISS, purge/invalidation, and edge spoofing.
10. Establish operational checklists and incident response workflows if a CDN ever caches sensitive data accidentally.

**Principle:** **"Sent to origin" differs from "included in cache key", and "origin emitted header" differs from "browser received the right header".** Never judge a Spring Security app's safety solely from responses obtained by calling the backend directly.

## 2. A CDN has two completely different request paths

Suppose the browser calls:

```text
GET https://shop.example.test/api/catalog
```

Deployment:

```mermaid
flowchart TD
    U["Browser: GET /api/catalog"] --> C["CDN / Edge"]
    C --> K{"Object already in cache?"}
    K -- "HIT" --> V["Fetch cached object + metadata\napply viewer response policy"]
    V --> U
    K -- "MISS" --> O["Build origin request\nheader forwarding policy"]
    O --> S["Spring Boot\nSpring Security + handler"]
    S --> R["Origin response\nCache-Control, Vary, security headers"]
    R --> D{"Allowed to store?"}
    D -- "Yes" --> W["CDN stores response/metadata\nunder cache key"]
    D -- "No" --> N["Forward response only"]
    W --> V
    N --> U
```

This conceptual diagram simplifies revalidation, tiered caching, stale responses, and edge rules. Yet it highlights the critical points:

- **MISS:** The CDN builds an origin request per policy. Spring Security can run, authenticate, enforce CSRF/CORS, and the handler returns a response.
- **HIT:** The CDN can serve the response **without contacting Spring**, so Spring Security **does not re-authenticate that request** unless the edge enforces its own check on **every HIT**.
- **Viewer response policy:** The CDN can add/modify/strip headers when delivering to the browser on **both HIT and MISS**.
- **Cached response metadata:** The CDN may store response headers and replay or regenerate them depending on implementation/policy. Do not equate the cached record with every header on the wire.
- **Revalidation:** The CDN may query the origin via `If-None-Match`/`If-Modified-Since`; a `304 Not Modified` can update stored response metadata.

**Acceptance rule:** Always test **first-request MISS** and **subsequent HIT**, never sending just one request and checking for status 200.

### 2.1. Distinguishing three observation points

| Perspective | What is visible | What it cannot prove |
|---|---|---|
| Browser → CDN | Public URL, viewer request headers | Does not prove what the origin request received |
| CDN → origin | Actual headers sent by CDN to Spring | Does not prove which headers a cached HIT retains |
| CDN → browser | Final headers after CDN policies/cache | Does not guarantee Spring Security ran on HIT |

Add a controlled correlation request ID to match origin logs and CDN logs; never log raw session cookies, JWTs, CSRF tokens, or webhook signatures.

## 3. Operations a CDN can perform on headers

A CDN is not a naive "copy everything" proxy. Depending on product and config, it can:

| Operation | Example | Question to ask |
|---|---|---|
| **Add** | Add trace ID, client-country, `Via`, `X-Forwarded-For` | Did the CDN **verify** the value or echo client input? |
| **Overwrite** | Set `X-Forwarded-Proto` from edge TLS; override HSTS on viewer response | Does it conflict with origin intent? |
| **Strip** | Drop `Authorization` or request headers outside origin policy | Does it break authentication, CSRF, or CORS? |
| **Forward** | Pass `Origin`, `Authorization`, `Cookie` to Spring | Are they included in the **cache key**? |
| **Normalize** | Normalize `Accept-Encoding`, `Host`, casing, or multi-values | Do origin/framework and cache interpret them identically? |
| **Store** | Store body alongside `Cache-Control`, `ETag`, or security headers | Does the object contain per-user/per-tenant data? |
| **Replay** | Return cached response on HIT | Could user A's data/headers go to user B? |
| **Inject on delivery** | Add `Strict-Transport-Security` or `Access-Control-Allow-Origin` by policy | Is it consistent across HIT, MISS, 304, and error responses? |
| **Remove on delivery** | Strip `Vary` or `Set-Cookie` | Could it cause cache poisoning/CORS mismatch or drop sessions? |

**Never generalize one CDN's features as default behavior for all CDNs.** CloudFront, Cloudflare, Fastly, Akamai, self-hosted reverse proxies, and internal gateways manage headers, cache keys, and HIT behavior differently.

## 4. Two header groups: request and response

### 4.1. Request headers traveling from client/edge to Spring

| Header | Typical source | Purpose | Risk when altered |
|---|---|---|---|
| `Host` / HTTP/2 `:authority` | Browser, validated/mapped by edge | Public host, multi-tenant routing | Host poisoning / wrong callbacks |
| `Forwarded` / `X-Forwarded-Proto` | Created by trusted proxy | Public HTTPS | Broken HSTS/redirects/cookies |
| `X-Forwarded-Host/Port/Prefix` | Created by trusted proxy | Public host/port/prefix | Broken URLs/chains/paths |
| `X-Forwarded-For` / `X-Real-IP` | Trusted proxy chain | Audit/rate-limit source | Spoofed client IP / bypassed IP rules |
| `Authorization` | Client credential | Bearer/API auth | Dropped header → 401; leaked into wrong shared cache |
| `Cookie` | Browser | Session, CSRF state | Not forwarded → logout/403; cached across users |
| `Origin` | Browser or self-declared by non-browser client | CORS/origin checks | Dropped header or wrong key → CORS mismatch |
| `Access-Control-Request-*` | Browser preflight | Intended method/headers | Wrong OPTIONS policy |
| `Accept-Encoding` | Client, possibly CDN-normalized | gzip/br variants | Wrong encoding if cache key/response metadata diverge |
| `Accept-Language` | Client | Language | Unseparated variants or key-cardinality explosion |
| `If-None-Match` / `If-Modified-Since` | Client/cache | Revalidation | Inconsistent 304/metadata |
| `Sec-Fetch-*` | Supported browsers | Fetch Metadata, defense-in-depth | Policy must have sane fallback if stripped |
| CDN country/device/trace headers | Added by CDN per rule | Analytics/routing/observability | Not identity/authorization |
| `X-HTTP-Method-Override` and path override headers | Client/proxy if supported | Stack-specific routing | Cache-key/path-parser differential |

Spring Security does not read all of these headers directly. They must be **audited across the logic of edge, web server, filters, and application**.

### 4.2. Response headers from Spring/CDN to browser

| Header | Role | How a CDN can break it |
|---|---|---|
| `Cache-Control`, `Expires` | Store/reuse/revalidate policy | Override TTL/`no-store` |
| `Vary` | Select variant by request header | Strip/drop key dimension |
| `Set-Cookie` | Session, CSRF cookies, and other cookies | Drop cookies or cache/replay wrongly |
| `Strict-Transport-Security` | HSTS on HTTPS | Missing, duplicated, conflicting `max-age` |
| `Content-Security-Policy` | Restrict script, connect, form sources... | Strip, override, stale CSP, reused nonce |
| `Access-Control-Allow-*` | CORS responses and preflights | ACAO/credentials misaligned with `Origin` |
| `Location` | HTTPS/login/OAuth redirects | Cache personalized redirect / wrong host |
| `X-Content-Type-Options`, `X-Frame-Options` | Browser protections | Strip/overwrite policy |
| `Referrer-Policy`, `Permissions-Policy` | Curb referrer leaks / restrict browser APIs | Lost/divergent policy |
| `ETag`, `Last-Modified` | Cache validation | Revalidation against wrong variant |
| `Age`, `Via`, vendor cache-status headers | Diagnose cache behavior | Missing/altered; never proves authorization |
| `Content-Encoding`, `Content-Type` | How browsers parse bodies | Body/header mismatch after CDN transforms |
| `WWW-Authenticate` | Authentication challenge | 401 wrongly cached or challenge stripped |

A CDN can **store** one object and apply a different policy when **emitting the viewer response**. Always inspect the final output, not just the stored body.

## 5. Three CDN policies that must stay separate

### 5.1. Cache key policy: "Are two requests considered the same object?"

Example two requests:

```http
GET /public/catalog HTTP/1.1
Host: shop.example.test
Accept-Language: vi
```

```http
GET /public/catalog HTTP/1.1
Host: shop.example.test
Accept-Language: en
```

If responses differ by language while the CDN key uses only the URL, the two requests collide on variants and receive wrong content. Use controlled cache key dimensions (e.g., normalized language) or avoid varying responses on the same URL.

**Questions:** Which hostname, scheme, path, query, selected headers/cookies, and tenant identities enter the CDN key? Are there normalizations or rules dropping query params/headers?

### 5.2. Origin request policy: "Which headers reach the backend on MISS?"

Some CDNs let you forward `Origin`, `Authorization`, cookies, and other headers to Spring **without putting them in the cache key**.

This is highly dangerous if Spring uses that header to **vary the response content** while the CDN stores it under an unpartitioned key.

Example:

```text
Cache key:             GET /api/profile
Origin request policy: forward Cookie
Origin logic:          Cookie SESSION=alice -> Alice profile
CDN store decision:    shared cache allowed by bad policy
Next request:          Cookie SESSION=bob, same key
Result:                Bob can receive Alice content on HIT
```

**Never treat forwarding headers as a promise that the CDN partitions the cache.** CloudFront is a clear example: **origin request policy and cache policy are two separate configurations**; forwarded headers do not enter the cache key automatically.

### 5.3. Viewer response headers policy: "Which headers does the browser receive?"

CloudFront has **response headers policies** that add, strip, or override `Cache-Control`, CORS, and security headers on responses from origin **or cache**.

Crucial detail: Per CloudFront documentation, adding `Cache-Control` via a **viewer response headers policy** does not alter how CloudFront already decided to store the object at the edge.

Example:

```text
Origin:     /api/private/balance -> response wrongly cached
CDN viewer: adds Cache-Control: private, no-store
Browser:    sees private, no-store
CDN edge:   object may still persist under separate cache policy
```

**Never treat browser-facing `no-store` as proof the edge does not store the object.** Inspect the **edge cache behavior** and purge any wrongly stored objects.

### 5.4. Decision verification table

| Question | Config/evidence |
|---|---|
| Does CDN forward `Cookie` to Spring? | Origin request policy / edge function |
| Does CDN use `Cookie` to partition cache entries? | Cache key policy, cache behavior |
| Does CDN cache session-bearing endpoints? | Route eligibility/bypass, TTL, response directives |
| Does CDN add HSTS to cache HITs? | Viewer response policy |
| Does Spring see public HTTPS? | Trusted forwarded metadata on origin MISS |
| Is the cookie returned to the browser? | Final `Set-Cookie` on viewer response |
| Who checks authentication on HIT? | Edge auth on **every request** or mandatory bypass |

## 6. `Cache-Control`: directives are not interchangeable

Under **RFC 9111**, critical distinctions exist:

| Response directive | Meaning | Suitable for personal data? |
|---|---|---|
| `no-store` | Compliant caches must not store the request/response | **Preferred** for auth/session/private sensitive data |
| `private` | Shared caches must not store; private browser caches may store per rules | Only if local caching is acceptable |
| `no-cache` | May **store**, yet must revalidate successfully before reuse | Does not replace `no-store` |
| `max-age=600` | Freshness lifetime for eligible caches | Do not apply to unprotected private responses |
| `s-maxage=600` | Freshness for shared caches, overriding max-age in shared caches | **Dangerous** for personalized responses |
| `public` | Permits shared caching even in restricted cases when eligible | Never use for private auth responses |
| `must-revalidate` | When stale, requires revalidation before reuse per RFC | Does not replace `private`/`no-store` |
| `stale-while-revalidate` | Allows serving stale briefly in supporting caches | Never use for sensitive content |
| `no-transform` | Restricts proxies from altering representation/content | Does not control cache keys or authentication |
| `immutable` | Hints resource rarely changes, typically versioned static assets | Never use for session/private HTML |

`Cache-Control: private, no-store` is an effective expression for sensitive responses. `no-store` strongly demands **no storage**, yet cannot protect against non-compliant caches, CDN rules deliberately overriding headers, or previously stored objects.

### 6.1. Three reference responses

**Private response:**

```http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{"account":"alice","balance":"..."}
```

**Shareable public catalog:**

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=600
Vary: Accept-Encoding
Content-Type: application/json

{"items":[...]}
```

**Content-fingerprinted static asset:**

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=31536000, immutable
Content-Type: text/javascript
```

Static files need genuinely immutable names/versions; never set a one-year cache on `/app.js` if contents can change at the same URL without an explicit invalidation strategy.

### 6.2. `Set-Cookie` does not automatically forbid caching

A dangerous misconception is: "If a response has `Set-Cookie`, the CDN definitely won't cache it." **No universal HTTP rule guarantees that.** Different CDNs handle `Set-Cookie` differently depending on mode/rules: one CDN may bypass, another may strip cookies while caching assets, or keep them per policy.

For example, Cloudflare documentation describes **multiple distinct `Set-Cookie` behaviors** depending on cache mode, origin cache control, and edge TTL. Never rely on a behavior unless verified for your exact **account, product, rule, and tier**.

Lesson rule: **Never use `Set-Cookie` as your primary cache controller.** Classify routes at the edge and emit explicit `Cache-Control` from the application.

### 6.3. `Authorization` has special rules, what about `Cookie`?

RFC 9111 restricts shared caches when requests carry `Authorization`: they must not reuse responses unless specific directives permit compliant shared storage and caching.

However:

- If the origin accidentally returns `public` or `s-maxage` on an authenticated response, you can **permit shared caching** under HTTP semantics.
- Requests containing `Cookie` **receive no identical automatic prohibition** merely for carrying cookies.
- CDN vendors can strip/modify `Authorization` when forwarding per policy, changing origin behavior from expectations.
- Spring authentication **never runs on a CDN cache HIT** if the CDN serves the object before calling origin.

Therefore, **bypass caching entirely for authenticated/personalized endpoints** rather than trusting `Vary: Cookie`/`Authorization` to safely share private objects.

### 6.4. `private` vs. `no-store` for browser history

`private` blocks shared caches while allowing private caches to store per semantics; `no-store` instructs compliant caches not to store. For sensitive pages/account data, `no-store` is the standard defense.

However, browser history/back-forward cache and rendered data follow their own mechanisms; never claim `no-store` guarantees users can never see prior data after logout in every browser. Test UX, session invalidation, and real data policies.

## 7. Endpoint classification: what can be cached, what must bypass?

| Path group | Example | Recommended CDN policy |
|---|---|---|
| Fingerprinted static resources | `/assets/app.4fa2.js` | Long public cache; versioned URLs |
| Public images/fonts/CSS | `/assets/logo.svg` | Public cache per TTL/invalidations |
| Shared public catalog | `/public/catalog` | Shared cache if independent of user/tenant; right key |
| Public localized pages | `/public/help` | Partition variants by normalized language when needed |
| Personal endpoints | `/api/me`, `/account/balance` | **Bypass; `no-store`** |
| Authenticated browser HTML | `/dashboard`, `/profile` | **Bypass; `no-store`** |
| Login/logout/refresh/session | `/login`, `/logout`, `/session` | **Bypass; `no-store`** if response touches auth/session |
| OAuth2/OIDC initiation/callback | `/oauth2/authorization/**`, `/login/oauth2/code/**` | **Bypass**; avoid caching redirects/state/cookies |
| CSRF token issuance | `/csrf`, bootstrap HTML containing token | **Bypass; `no-store`** |
| Bearer-only private API | `/api/m2m/**` | **Bypass**, unless separately reviewed auth-aware cache design |
| Webhooks and all unsafe mutations | `POST /integrations/events`, `POST /api/orders` | **No shared cache**; verify tokens/signatures at origin |
| Sensitive 401/403/errors | `/api/private/**` | Never cache principal-specific responses; policy blocks |
| Tenant-specific catalog | `/tenant/{id}/catalog` | Cache only if tenants are isolated and response is contractually public |
| `OPTIONS` CORS preflight | `/api/web/**` | Explicit origin/method/headers policy; do not confuse browser preflight cache |
| `/.well-known/**` or public metadata | Depends on content | Inspect for secrets or tenant-specific fields |

A `GET` is not public/cacheable by default. HTTP technically allows caching certain POST responses under strict conditions, yet **application security policy** should bypass state-changing endpoints and auth-sensitive flows to prevent misbehavior.

### 7.1. Both aspects of "do not cache" must hold

1. **Application response:** `Cache-Control` forbids caching per endpoint contract.
2. **CDN cache behavior:** Route/policy explicitly disables storing objects even if origin or another rule is misconfigured.

When one layer slips, the other mitigates/exposes risk; yet if the CDN forces a TTL ignoring origin, sending `no-store` from Spring **is no longer enough**.

### 7.2. Rule against credential-keyed caching

One might imagine `Vary: Cookie` or putting access tokens in the cache key isolates users, but it creates:

- Massive key cardinality, leaking user/token metadata in logs or keys.
- Risks around token rotation, permission changes, logout, and stale cached data.
- Possibility that the CDN **omits** cookies/tokens from keys under active rules.
- Difficulty proving authentication ran **on every HIT**.

For profile/account/order/private APIs, **bypassing shared caches** is far easier to audit. If a specialized architecture caches with signed URLs/edge authorization, that is a **custom design** requiring per-request verification, expiry, key isolation, and threat modeling—never a default.

## 8. CDNs can alter `Authorization` or `Cookie` when calling origin

### 8.1. Origin MISS receives missing credentials

Suppose an SPA calls:

```http
GET /api/me HTTP/1.1
Host: shop.example.test
Cookie: SESSION=<opaque>
```

If the origin request policy does not forward `Cookie`, Spring sees an anonymous request and may redirect to `/login`. Conversely, if cookies are forwarded properly yet the CDN caches responses under a shared key, private data can leak to other users.

**Verify two separate questions:** "Does the cookie reach Spring?" and "Is the response cached?"

### 8.2. Bearer-only API

```http
GET /api/m2m/orders HTTP/1.1
Authorization: Bearer <access-token>
```

CDNs handle `Authorization` according to policies and HTTP methods. For instance, CloudFront documentation for custom origins notes differing default rules between `GET/HEAD` and `OPTIONS` in certain cache behaviors.

Never claim "CloudFront always drops Authorization" across all distributions; inspect **actual cache behaviors and origin request policies**.

If the token is stripped, the backend returns 401; if that 401 response gets cached under an overly broad key, valid subsequent requests may receive a cached 401. Worse, if an authenticated response is cached under a shared key, **cross-user data exposure** occurs.

### 8.3. Never fix by blindly enabling forward-all

Enabling "forward all headers/cookies/queries" can:

- Leak unnecessary personal data to origin.
- Explode cache key cardinality or create conflicts when key policy covers only a subset.
- Pass spoofable headers into Spring.
- Increase cache poisoning / unkeyed input risks.
- Make debugging brittle across vendor/product modes.

Allowlist only headers the origin truly needs; for private routes, configure **cache bypass** rather than stuffing credentials into cache keys.

## 9. Headers added by CDNs for client IP, location, and tracing

A CDN may attach headers like `X-Forwarded-For`, request IDs, country/region/device hints, or vendor-specific headers.

### 9.1. Headers "spoken by CDN" are trustworthy only if traffic truly came through the CDN

```http
X-Forwarded-For: 198.51.100.25
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example.test
X-Edge-Country: VN
X-Request-ID: <opaque-id>
```

The header names above are **illustrative examples**; `X-Edge-Country` is not a universal standard header across all CDNs.

Any client can send colliding header names unless the edge **strips/overwrites** them and the backend has no bypass path. Thus:

- Edge must verify TLS, public Host/SNI, peer IP, and strip client-declared forwarding headers.
- CDN/ingress preserves metadata only from **trusted upstreams**; requests bypassing the CDN must never share the same trust policy.
- Spring must never treat `X-Forwarded-For` or `X-Edge-Country` as proof of user login.
- Geo/device hints may inform light personalization or analytics, **never replacing authentication/authorization**.
- IP + geo can constitute personal data; restrict logging/retention per policy.

### 9.2. CDN → LB → ingress chain

```mermaid
flowchart LR
    A["Client\nuntrusted headers"] --> B["CDN: strip/overwrite\nauthoritative metadata"]
    B --> C["LB: accept trusted CDN\npreserve per contract"]
    C --> D["Ingress: trusted upstream\nnormalize once"]
    D --> E["Spring\nforwarded strategy"]
```

XFF `append` is safe only after the first hop stripped forged values and every subsequent hop is verified. Never parse `X-Forwarded-For.split(",")[0]` and use it for Spring Security admin privileges.

### 9.3. Cache metadata is not a credential

`Age: 120`, `X-Cache: Hit from ...`, or `CF-Cache-Status: HIT` (vendor-dependent) diagnose cache behavior; they **never prove this object was authorized for the current viewer**. A mistaken HIT is the exact risk to test against.

## 10. CORS: the CDN forwards `Origin`, but does the key differentiate it?

Suppose a public API returns shared data, yet CORS allows only two frontends:

```text
https://app.example.test
https://partner.example.test
```

The origin may echo one origin **after allowlist matching**:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: public, max-age=60, s-maxage=600
```

If the CDN caches by URL **without differentiating `Origin`**, requests from `partner.example.test` can receive the cached ACAO for `app.example.test`. Browsers reject the response (availability bug); with misconfigured wildcards/credentials, it escalates into a security vulnerability.

### 10.1. `Vary: Origin` requires cache comprehension and enforcement

Per RFC 9111, compliant caches must key on request fields listed in `Vary` when reusing representations, yet **how CDNs implement cache keys often depends on vendor-specific configuration**.

Therefore enforce all of:

1. App emits CORS headers matching an **allowlisted** origin, never echoing arbitrary `Origin`s.
2. App emits `Vary: Origin` whenever responses vary by Origin.
3. CDN cache policy keys on `Origin`/variants per product and config.
4. CDN viewer response policy never overwrites `Access-Control-Allow-Origin` to `*` alongside credentials.
5. Test sequentially origin A → origin B → origin A across **MISS/HIT**, never testing each origin in isolation.

Current Cloudflare docs describe Vary/cache key features; CloudFront has explicit cache-key policies. Read docs for your **exact CDN version and plan** rather than assuming one `Vary` line configures everything.

### 10.2. Credentialed CORS must never open wildcards

When browsers send cookies/credentials and the server allows credentials, policy must specify an explicit allowed origin and matching `Access-Control-Allow-Credentials`. `Access-Control-Allow-Origin: *` cannot grant response-read access to credentialed requests under browser CORS semantics.

**CORS does not replace CSRF.** A cross-site page can still trigger state-changing requests wherever browsers permit sending; blocking JavaScript from reading responses does not block side effects.

### 10.3. Preflight: two different caches

Browsers can cache preflight results per `Access-Control-Max-Age`. CDNs can also cache `OPTIONS` responses if policy allows.

These are **two independent caches**:

| Cache type | Managed by | What to separate |
|---|---|---|
| Browser preflight cache | Browser per CORS semantics | Origin, method, requested headers, credentials/context |
| CDN edge cache for OPTIONS | CDN cache behavior | Key must separate every request variant the response depends on |
| Shared HTTP cache for GET | CDN/proxy | Never store private API data even when CORS is right |

If caching `OPTIONS`, test `Origin` + `Access-Control-Request-Method` + `Access-Control-Request-Headers`. If unable to prove exact variant keying/policy, **bypassing OPTIONS** at the edge is safer.

### 10.4. Cache CORS policy at CDN or in Spring?

Letting the CDN own CORS can work for **simple public resources**. However, if Spring Security enforces CORS per API/tenant/credentials, having the CDN inject a static `Access-Control-Allow-Origin` across the distribution can exceed intended policy.

Pick one owner per route, verify origin override precedence, and remove duplicate/conflicting headers from viewer responses.

## 11. HSTS, CSP, and security headers on cache HIT

### 11.1. HSTS may come from the edge instead of Spring

Spring Security typically emits `Strict-Transport-Security` only when requests are recognized as HTTPS. When a CDN terminates TLS and calls origin over HTTP, Spring may not see public HTTPS unless forwarded proto is restored.

Two valid architectures:

1. **CDN/TLS edge owns HSTS** on public HTTPS responses, including cached responses.
2. **Spring Security owns HSTS**, the CDN preserves the header, and Spring receives accurate public HTTPS via trusted forwarding.

**Never emit two conflicting HSTS policies between edge and origin.** `max-age`, `includeSubDomains`, and `preload` must be reviewed at hostname/domain level. HSTS applies per host, not per path or cache status.

### 11.2. CSP: body and policy must stay consistent per object version

Example HTML with a CSP nonce:

```http
Content-Security-Policy: script-src 'nonce-abc123' 'strict-dynamic'
Content-Type: text/html
```

If a CDN caches HTML **with a per-response random nonce**, body and header must match on delivery; more importantly, **reusing the same nonce across multiple responses undermines the unpredictability/per-response security of CSP nonces**. Never shared-cache dynamic pages containing CSP nonces, session state, or CSRF tokens unless a specialized security design has been reviewed.

Other risks:

- CDN overrides origin CSP while the body contains scripts/resources not allowlisted.
- CDN caches only the body while viewer policy injects a mismatched CSP breaking the app.
- CDN omits CSP on HIT responses or CDN-generated error pages.
- Edge injects `Access-Control-Allow-Origin: *` while strict CSP cannot stop credentialed data leaks.
- CDN serves stale-cached HTML after deployments changing script hashes/policies.

CSP **is not a cache isolation control**, nor does it replace CSRF. Test the **final** response CSP paired with its body on both MISS and HIT.

### 11.3. Other security headers

Check as well:

- `X-Content-Type-Options: nosniff` on cached scripts/styles.
- `X-Frame-Options` and CSP `frame-ancestors` on HTML.
- `Referrer-Policy`, especially on flows with tokens in URLs.
- `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy`, or `Cross-Origin-Embedder-Policy` if used.
- `Content-Type`/`Content-Encoding` aligned with body after CDN transformations.
- HSTS on CDN-generated HTTPS errors/redirects if required by the organization.

Policies should distinguish **HTML, static JS/CSS, and JSON APIs**, never slapping one CSP or CORS response policy across every route and calling it secure.

## 12. HTTP caching and Spring Security defaults

Spring Security docs document default cache-control headers on responses passing through security filters (unless the app sets `Cache-Control` itself):

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
```

These headers are designed to curb caching of sensitive content. Per Spring Security docs, **when the application supplies its own cache-control**, the default header writer steps aside, permitting static content caching when appropriate.

### 12.1. Never disable cache headers globally just to optimize static assets

A common hasty fix:

```java
// ANTI-PATTERN: disabling all cache-control security defaults
// when account/session endpoints share the same chain.
http.headers(headers -> headers
    .cacheControl(cache -> cache.disable()));
```

Doing so without explicitly adding `no-store` to sensitive routes lets CDNs cache responses under other policies or heuristic caching. Never do this just to boost CSS cache HITs.

**Instead:** Classify static/public routes, apply explicit caching policies to eligible resources, retain `no-store` on private endpoints, and configure matching CDN cache bypasses.

### 12.2. Servlet controller: setting `no-store` for user data

Illustrative Spring MVC/Servlet example:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

record ProfileView(String username) {}

@RestController
class ProfileController {

    @GetMapping("/api/me")
    ResponseEntity<ProfileView> me(Authentication authentication) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new ProfileView(authentication.getName()));
    }
}
```

**Prerequisite:** `/api/me` already requires authentication in Spring Security; this code solely illustrates response policy. Never treat `getName()` as sufficient authorization in real logic. CDN route `/api/me` must still be configured to **bypass shared cache** regardless of this response.

### 12.3. Servlet public catalog: controlled caching

```java
import java.time.Duration;
import java.util.List;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PublicCatalogController {

    @GetMapping("/public/catalog")
    ResponseEntity<List<String>> catalog() {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.maxAge(Duration.ofMinutes(5))
                .cachePublic())
            .body(List.of("book", "course"));
    }
}
```

Do this only when content is **truly public and identical across all users/tenants**, independent of `Authorization`/`Cookie`/`Origin` or unkeyed headers. When the CDN uses separate `s-maxage`/edge TTLs, design both client TTL and shared cache TTL explicitly; this example does not set `s-maxage` on its own.

### 12.4. WebFlux controller: cache policy stays on the response

```java
import java.security.Principal;
import reactor.core.publisher.Mono;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

record ReactiveProfileView(String username) {}

@RestController
class ReactiveProfileController {

    @GetMapping("/api/me")
    Mono<ResponseEntity<ReactiveProfileView>> me(
            Mono<Principal> principal) {

        return principal.map(p -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new ReactiveProfileView(p.getName())));
    }
}
```

WebFlux uses `SecurityWebFilterChain`/`WebFilter` rather than Servlet `SecurityFilterChain`/`Filter`, yet browser/CDN HTTP caching semantics are identical. Test responses from the real reactive pipeline; a `bindToController` test omits full Security/edge layers.

### 12.5. A controller cannot change the policy of a cache HIT

If the CDN already holds a cached response under a shared key, HIT requests **never invoke the controller above**. Changing Java from `public` to `no-store` does not evict stale objects automatically. You must **fix the CDN policy, invalidate/purge cached objects**, and confirm new requests are no longer served from the wrongly cached entry.

## 13. Sessions, CSRF, and endpoints prone to accidental caching

### 13.1. Cookie-session HTML and user-specific JSON

A `GET /dashboard` page may embed usernames, balances, hidden CSRF fields, or bootstrap state. Require:

- Full CDN bypass for the route.
- Response `Cache-Control: private, no-store` or an equivalent reviewed policy.
- Never add `public`/`s-maxage` just to make the frontend "load faster".
- Never rely on `Vary: Cookie` as primary security.
- Never cache 302 redirects containing URLs/`state`/session-specific data.

**A non-mutating GET** does not mean its response is safe to share.

### 13.2. CSRF token issuance

A `GET /csrf` endpoint or HTML form carrying an anti-CSRF token may issue per-session/per-request tokens. If a CDN caches them jointly:

```text
Alice GET /csrf -> token for Alice -> CDN stores
Bob   GET /csrf -> CDN HIT -> receives Alice's token
```

Outcomes range from token mismatch/403 to attack surfaces depending on repository/token semantics. Never claim "Alice's token will always work for Bob"—actual impact depends on token validation design.

**Defense:** Shared-cache bypass and `no-store` on token issuance, token-bearing HTML, and session bootstrap. Test two users, session cookies, and HIT/MISS ordering.

### 13.3. POST, logout, refresh, webhooks

- CDN must forward method, body, `Authorization`/`Cookie`, CSRF headers, or webhook signatures cleanly to origin.
- A state-changing `POST` **must never be served from a cached GET** due to faulty key/path/method-override handling.
- Browser POSTs using session cookies still require CSRF tokens.
- Bearer-only routes may have narrow CSRF exemptions **if free of cookie fallback**.
- HMAC-signed webhooks require dedicated verifiers/anti-replay, never relying on caches.
- Logout and refresh responses carry `Set-Cookie`/session state and must never be shared-cached.

### 13.4. `Sec-Fetch-*` as defense-in-depth, not a default cache key

Fetch Metadata headers (`Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest`) can strengthen cross-site defenses. Yet non-browser clients differ, and CDNs may strip headers per origin policy. If the app uses them, verify forwarding paths, fallbacks, and tests; never permit unsafe operations merely because a header "looks same-origin" without checking full auth/CSRF policy.

## 14. 301/302/401/403/404 can all be affected by caching

Caches do not store only `200 OK`.

### 14.1. Login redirects or OAuth2 initiation

Suppose an anonymous request to `/account` returns:

```http
HTTP/1.1 302 Found
Location: /login
Set-Cookie: SESSION=<opaque>
Cache-Control: no-store
```

CDNs must never store or share this redirect and session cookie. If a rule force-caches 302s by URL alone, logged-in users can keep getting redirected as anonymous; worse, flows embedding tokens/state in redirect URIs or sensitive `Set-Cookie` headers leak across users.

### 14.2. Cached 401/403

If user A receives 403 due to missing permissions and the CDN caches that response globally, authorized user B may receive a cached 403 HIT. Conversely, if a 200 is cached wrongly, unauthorized users receive protected data.

Never patch this by keying caches on "status code": **authorization must run per request or the endpoint must bypass cache**.

### 14.3. 404 negative caching

CDNs may cache 404s per configuration, whether origin- or CDN-generated. If a newly deployed route keeps returning a cached 404, inspect error-caching TTLs/invalidations. For resources whose existence is user-sensitive, shared 404 caching can also leak or obscure resource state.

Never enable caching across all `/api/**` just to offload 404 traffic.

### 14.4. 304 and revalidation

`ETag`/`Last-Modified` enables CDN revalidation. A 304 can refresh cached metadata and continue serving the stored body.

Test:

1. Origin emits HSTS/CSP/CORS/Vary on initial 200.
2. Cache sends conditional request; origin returns 304.
3. CDN serves stored entry post-revalidation.
4. Browser receives final headers matching policy.

Never test only `200 MISS` assuming 304 leaves security headers untouched. For private data, prefer **`no-store` + bypass** rather than having to prove every validator mechanism safe.

## 15. CDN cache poisoning via unkeyed headers

Any input affecting the **response** without entering the **cache key** is a cache poisoning surface.

### 15.1. Example: Host/forwarded host causing malicious redirects

```http
GET /go HTTP/1.1
Host: shop.example.test
X-Forwarded-Host: attacker.example
```

If origin uses unverified `X-Forwarded-Host` to build:

```http
HTTP/1.1 302 Found
Location: https://attacker.example/login
Cache-Control: public, max-age=600
```

and the CDN keys solely on `/go`, subsequent viewers receive the poisoned redirect.

**Defense:** Trusted edge strips/overwrites forwarding headers, host allowlisting, absolute URLs from canonical config/verified hosts, and never caching auth redirects.

### 15.2. Prefix/path overrides and route partitioning

`X-Forwarded-Prefix`, `X-Original-URL`, or `X-Rewrite-URL` must only be used when the real stack supports that contract. If the CDN keys by path A while origin routes to path B after untrusted header rewriting, responses get stored under the wrong key.

Never "fix" this by shoving every client-sent header into the key. Prioritize **stripping untrusted headers** before routing, unifying path normalization, and aligning route cache policies.

### 15.3. Queries and tenant routing

If the CDN drops query parameters from the key while origin uses them to return distinct data:

```text
/api/public/products?region=vn
/api/public/products?region=sg
```

two responses share one cached object. If region/tenant data is private, bypass cache; if public, key accurately and normalize.

### 15.4. Cache keys are not authenticators

Even if a cache key includes a user ID from `X-User-ID`, clients can forge that header unless the edge authenticates it. Never build cache identity from self-declared headers.

For edge-authenticated content, prove authentication runs **before cache lookup** and every HIT checks entitlement; that is a specialized reviewed design, never the default for Spring session APIs.

## 16. `Vary` is not a magic wand

Valid example for a public resource varying by encoding:

```http
Cache-Control: public, max-age=600
Vary: Accept-Encoding
Content-Encoding: br
```

An app may emit `Vary: Origin` for CORS reflection and `Vary: Accept-Language` for localization. Yet:

- Caches/CDNs enforce **their own policies** on which fields truly enter the cache key.
- `Vary: Cookie` creates huge key cardinality and does not make data private by itself.
- `Vary: Authorization` does not replace user authorization on a cache HIT.
- `Vary: *` forbids reuse without revalidation per HTTP; vendors may simply bypass.
- If a CDN response policy **strips `Vary`**, browsers/intermediate caches may reuse wrong variants.
- Headers normalized at the edge yet unnormalized in the key also cause variant mismatches.
- Cached responses generated before fixing `Vary` require invalidation.

Always measure the **tuple**: request headers reaching origin, `Vary` returned by Spring, and the **actual cache key** used by the CDN.

## 17. Defining a header contract in practice

A contract table prevents the platform/CDN team and Spring team from guessing about each other.

| Route group | Viewer headers needed | Origin headers needed | Cache key dimensions | Response policy |
|---|---|---|---|---|
| `/assets/**` | `Accept-Encoding` | Minimal | Host/path/version, matching encoding variant | Public TTL, security headers |
| `/public/catalog` | `Accept-Language` if localized | Normalized language | Host/path/query + locale when varianted | Public `max-age`/`s-maxage` |
| `/api/me` | `Cookie`, `Authorization` per auth contract | Valid credentials, `Origin` if CORS | **No cache** | `private, no-store` |
| `/api/web/**` | Cookie, CSRF header, Origin | All needed security headers | **No cache** | `no-store` for private responses, separate CORS |
| `/api/m2m/**` | Authorization | Bearer + tracing | **No cache** by default | `no-store` |
| `/login`/`/logout` | Cookies/session flow | Cookie, Origin, CSRF per contract | **No cache** | `no-store`, accurate Set-Cookie |
| `/oauth2/**` | Cookies, redirect state | Cookie/correlation metadata | **No cache** | Never cache redirects/state |
| `/integrations/webhook` | Signature, timestamp | Signature + intact body | **No cache** | Verifier at origin |
| `OPTIONS /api/**` | Origin, requested method/headers | Needed CORS headers | Bypass or explicit variant-aware | CORS policy without wildcard credentials |

Document the owner and version of CDN distributions/rules, Spring security chains, ingestion endpoints, and rollback steps. Review the contract whenever CDN cache behavior changes, without waiting for Java code changes.

## 18. Nginx illustrating the edge-to-origin boundary

This is an **Nginx reverse-proxy example**, not a substitute for CDN cache config. Assume TLS terminates directly at Nginx with app at `spring.internal:8080`, public hostname `portal.example.test` allowlisted, and backend non-public.

```nginx
server {
    listen 443 ssl;
    server_name portal.example.test;

    # TLS certs, default deny vhost, firewalls, and logs
    # are deployed separately outside this illustrative snippet.

    location /api/ {
        proxy_pass http://spring.internal:8080;

        # Authoritative metadata from vhost/TLS listener.
        proxy_set_header Host portal.example.test;
        proxy_set_header Forwarded "";
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host portal.example.test;
        proxy_set_header X-Forwarded-Port 443;

        # Direct edge: do not preserve client-sent XFF.
        proxy_set_header X-Forwarded-For $remote_addr;

        # If Nginx also enables proxy_cache at this tier,
        # disable it on private APIs. A CDN in front of Nginx
        # still requires independent route cache bypass.
        proxy_cache off;
    }
}
```

**Limitation:** `server_name` alone is insufficient to block unknown Hosts without a default deny vhost. Nginx behind a CDN requires a separate trusted upstream/real-IP config, and must not overwrite public HTTPS to HTTP merely because the CDN→Nginx hop is internal HTTP.

When caching static content, configure caching **separately** at the CDN or static route, never reusing the same rule for `/api/me`/`/login`.

### 18.1. Two dangerous anti-patterns

```nginx
# ANTI-PATTERN 1: Internet edge accepting raw client headers
# and letting origin trust them.
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
proxy_set_header X-Forwarded-Host  $http_x_forwarded_host;

# ANTI-PATTERN 2: forcing Nginx to ignore Cache-Control / Set-Cookie
# without a verified safe data model.
proxy_ignore_headers Cache-Control Set-Cookie;
```

`proxy_ignore_headers` is shown as an **anti-pattern**, not a recommendation. Beyond breaking cache semantics, it can cause data/cookie leaks if route caching is enabled.

## 19. Servlet Spring Security: cache headers and browser chains

Suppose three zones exist:

- `/public/**` holds public content eligible for caching.
- `/api/web/**` uses browser session cookies, requiring CSRF.
- `/api/m2m/**` accepts only Bearer headers, no cookie fallback.

Example chain split:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain machineApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/m2m/**")
        .sessionManagement(s -> s
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable)
        .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()))
        .authorizeHttpRequests(a -> a.anyRequest().authenticated())
        .build();
}

@Bean
@Order(2)
SecurityFilterChain browserAndPublic(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(a -> a
            .requestMatchers("/public/**", "/assets/**", "/login")
                .permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        // Keep CSRF and security cache-control defaults.
        .build();
}
```

**Testing notes:**

1. `permitAll` does **not** automatically make responses public-cacheable.
2. `csrf.disable()` applies strictly inside the matched machine chain; ensure zero cookie fallback there.
3. The first matching chain owns the request—yet on a CDN HIT, **no chain executes**.
4. `SessionCreationPolicy.STATELESS` does not prove a custom auth filter ignores cookies; write a cookie-only test.
5. `Cache-Control` headers on private responses must appear in the final public response.
6. To cache a public catalog, the app sets matching explicit `Cache-Control` **and** the CDN applies the right route/key.

Never use `web.ignoring()` to exclude broad routes from Spring Security just for caching. Cacheable static routes can still keep appropriate security headers/authorization policies.

## 20. Reactive WebFlux: same HTTP semantics, different filter pipeline

WebFlux uses `SecurityWebFilterChain`/`CsrfWebFilter` instead of Servlet `Filter`. Yet every caching principle remains identical.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Bean
@Order(1)
SecurityWebFilterChain machineApi(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/api/m2m/**"))
        .securityContextRepository(
            NoOpServerSecurityContextRepository.getInstance())
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()))
        .authorizeExchange(a -> a.anyExchange().authenticated())
        .build();
}

@Bean
@Order(2)
SecurityWebFilterChain browserAndPublic(ServerHttpSecurity http) {
    return http
        .authorizeExchange(a -> a
            .pathMatchers("/public/**", "/assets/**", "/login")
                .permitAll()
            .anyExchange().authenticated())
        .formLogin(Customizer.withDefaults())
        // Keep cache headers and CSRF defaults.
        .build();
}
```

When using Spring Boot `framework` forwarding (in WebFlux, `ForwardedHeaderTransformer`), the edge must still sanitize incoming forwarded headers first. Never assume server-native Netty handles caches or trusted proxies like Servlet Tomcat.

### 20.1. Setting cache responses in WebFlux does not equal edge bypass

`Mono<ResponseEntity<T>>` can return `Cache-Control: no-store`, yet if the CDN holds a stale object under a shared key, HIT requests never reach the WebFlux handler. Both WebFlux tests and CDN negative tests must pass.

### 20.2. Spring Boot versions for forwarded headers

In Spring Boot 2.2–4.1, the property is typically `server.forward-headers-strategy=framework/native/none`. From Spring Boot 4.2, the new namespace is `server.request.header.forwarded.strategy=framework/web-server/none`; if `X-Forwarded-Prefix` is needed, enable `use-prefix` per version.

Regardless of version, **never** let a CDN or viewer-controlled header self-declare public host/proto/port/prefix to Spring. Those attributes affect `Location`/HSTS/cookies and are **not** solved by `Cache-Control` alone.

## 21. Direct origin testing: proving Spring emits the right policy

### 21.1. MockMvc on a private route

Assuming `/api/me` requires authentication and the controller from section 12 is registered:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class PrivateCacheHeadersServletIT {

    @Autowired
    MockMvc mvc;

    @Test
    void authenticatedProfileIsNotStoreable() throws Exception {
        mvc.perform(get("/api/me")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Cache-Control", containsString("no-store")));
    }
}
```

**Limitation:** This test exercises Spring Security + MVC when the test fixture is configured cleanly; it does not prove CDN route `/api/me` is bypassed, nor does it simulate a cache HIT.

### 21.2. Reactive WebTestClient

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void reactiveProfileResponseHasNoStore() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .get().uri("/api/me")
        .exchange()
        .expectStatus().isOk()
        .expectHeader()
        .value("Cache-Control",
            value -> org.junit.jupiter.api.Assertions.assertTrue(
                value.contains("no-store")));
}
```

**Prerequisite:** `webTestClient` runs through real Spring Security and handlers; `mockUser` tests only app-level authentication behavior, **not CDN `Cookie`/`Authorization` forwarding**, and certainly not whether cache HITs enforce authorization.

### 21.3. CORS response contract

Test with two origins:

```http
GET /public/info HTTP/1.1
Origin: https://app.example.test
```

```http
GET /public/info HTTP/1.1
Origin: https://partner.example.test
```

If the app echoes each allowlisted origin, assert exact `Access-Control-Allow-Origin` per request and `Vary: Origin`. Then test CDN cache key/edge behavior with the **same request sequence**.

### 21.4. Never measure session cookies using a GET that creates no session

A simple public GET may emit no `Set-Cookie`. When testing session security/cache policy, create/login a **real** session and assert each `Set-Cookie` by name, `Secure`, `HttpOnly`, `SameSite`/`Path`, alongside `Cache-Control`.

Never log cookie values into CI artifacts.

## 22. Testing through a real CDN: HIT/MISS, two users, and two origins

The requests below are strictly for **project-owned staging**, never unauthorized targets.

### 22.1. Public route: checking HIT and headers

```bash
curl -i 'https://shop.example.test/public/catalog'
curl -i 'https://shop.example.test/public/catalog'
```

Per CDN policy, inspect `Age`, `Via`, or vendor cache-status headers like `X-Cache`/`CF-Cache-Status` **where present**. They help diagnose HIT/MISS without replacing logs/policy evidence.

Verify the final response includes:

- Public `Cache-Control` with expected TTL.
- Accurate `Vary` for variants.
- HSTS/CSP/`nosniff` per route policy.
- Zero `Set-Cookie` carrying session secrets replayed from cache.
- `Content-Type`/`Content-Encoding` matching the body on both requests.

### 22.2. Private route: two real sessions, no dummy cookies

Create **two separate sessions** for Alice and Bob in staging via authorized login/test fixtures.

```text
1. Alice GET /api/me  -> Alice body, no-store, CDN BYPASS
2. Bob   GET /api/me  -> Bob body,   no-store, CDN BYPASS
3. Alice GET /api/me  -> Alice body, no-store, CDN BYPASS
4. Anonymous GET      -> 401/302 per policy, no Alice/Bob data
```

Never print real access cookies/JWTs into shell history, CI logs, or chat. A fake `Cookie: SESSION=alice` proves no isolation because it may not even be a valid session.

### 22.3. Bearer API

With valid staging tokens:

- Sufficient scope → valid response; private endpoints never shared-cached.
- Missing token → 401/403 per auth policy.
- Invalid token or insufficient scope → never receives a cached 200.
- Valid browser cookie **without Bearer** → bearer-only endpoints must not fall back.
- Cache HIT from an unauthenticated source must never bypass Spring auth via cached 200.

Use a secret-managed test harness; never expose tokens in `curl -v` or public build logs.

### 22.4. CORS A → B → A

```bash
curl -i -H 'Origin: https://app.example.test' \
  'https://shop.example.test/public/info'

curl -i -H 'Origin: https://partner.example.test' \
  'https://shop.example.test/public/info'

curl -i -H 'Origin: https://app.example.test' \
  'https://shop.example.test/public/info'
```

If the app allowlists both origins and varies responses by Origin, verify exact ACAO for each origin, `Vary`, and cache keys. Test disallowed origins too; do not check only status 200—check whether **CORS permission was granted**.

### 22.5. OPTIONS preflight

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token' \
  'https://shop.example.test/api/web/orders'
```

Verify CORS preflight policy and whether the CDN caches OPTIONS. If cached, test variants across Origin, method, requested headers, and vendor policies.

### 22.6. Negative forwarded-header spoofing

```bash
curl -i \
  -H 'Forwarded: for=127.0.0.1;proto=http;host=attacker.example' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-For: 127.0.0.1' \
  'https://shop.example.test/public/info'
```

Expectation: Edge **rejects** or **strips/overwrites** per policy; responses/redirects/cache keys are unaffected by forged client host/proto/IP. Also test the direct-origin network boundary so the backend cannot be reached bypassing the CDN.

### 22.7. Header preservation across 304

If public static resources support `ETag`, send an appropriate conditional/revalidation request:

```bash
# ETag obtained from a prior valid response.
curl -i \
  -H 'If-None-Match: "test-etag-from-staging"' \
  'https://shop.example.test/assets/app.versioned.js'
```

An illustrative ETag value will likely be rejected by origin; capture a real ETag in your test harness. Inspect security/cache headers after revalidation and in the final cached response rather than assuming `304` always comes from origin or passes unchanged through CDNs.

### 22.8. When CDN cache-status keeps reporting MISS

The route may be properly bypassed, TTL=0, `Cache-Control: no-store`, overly broad `Vary`, requests carrying cookies, or vendor behavior/rules preventing storage. **Never fix this by force-caching everything**; first verify whether the route should even be cacheable.

## 23. Acceptance test matrix

| Scenario | Expectation |
|---|---|
| Public static GET 1st / 2nd | MISS/HIT or revalidation per policy; consistent final headers |
| Public catalog by locale | No cross-language mix-ups when cached |
| Private `/api/me` Alice/Bob | Bypass, zero cross-leakage of body/headers |
| Session login/logout | Never caches redirects, `Set-Cookie`, or state |
| OAuth2 callback `state` | Never caches, never replays |
| CSRF token endpoint | Bypass, never shares tokens across sessions |
| Bearer-only GET | Never serves cached 200 for missing/invalid tokens |
| 401/403/404 | Never caches authorization-sensitive responses wrongly |
| `Origin` A/B/C | Accurate ACAO, Vary, and cache keys |
| OPTIONS method/header variants | Never reuses preflight policy across mismatched variants |
| Spring Security cache defaults | `no-store` on private responses |
| CDN response header override | Never stores private objects at edge despite browser seeing `no-store` |
| `Set-Cookie` on public cached object | No wrongly replayed session cookies |
| HSTS/CSP after HIT | Accurate owner/policy, neither duplicated nor missing |
| CSP nonce on dynamic HTML | Never shared-cached or dangerously replayed across users |
| 304/ETag | Security/cache metadata remains intact after revalidation |
| Compression/`Accept-Encoding` | Body and Content-Encoding match variants |
| `Authorization`/`Cookie` forwarding | Backend receives them on MISS while private routes still bypass |
| `Forwarded`/XFF spoofing | Edge strips/overwrites or rejects |
| Direct-origin bypass | Blocked by network controls |
| Route changes cache policy | Purge/invalidation completed; stale objects no longer served |
| Spring Servlet & WebFlux | Same HTTP policy, right chains, zero cookie fallback |

**Never treat a lone 200/302/403 status or a single `Cache-Control` header as security proof.** Combine body isolation, cache behavior, headers, logs/traces, and authorization checks.

## 24. When you discover a CDN accidentally cached sensitive data

Treat this as a **potential security incident**, not a routine performance tuning bug.

### 24.1. Response workflow

1. **Contain impact:** Disable cache eligibility / force bypass immediately on private routes; temporarily disable dangerous edge rules if needed.
2. **Stop further emission:** Ensure origin returns proper `Cache-Control: no-store`/`private`; fix authenticated route policies, `Set-Cookie` handling, tenant selection, and CORS keys where involved.
3. **Purge/invalidate:** Evict wrongly cached objects at the edge and related tiers; fixing origin headers alone **does not** delete stale cached entries.
4. **Scope the incident:** Safely review logs for URLs/keys, timestamps, HIT counts, cache tiers, paths/queries/tenants, and headers; omit tokens/PII from broad reports.
5. **Assess exposed data:** Were personal bodies, private redirects, tokens, cookies, or secrets cached? Who could have received them? Coordinate with security/privacy incident response.
6. **Verified recovery:** Test Alice/Bob/anonymous, cache HIT/MISS, CORS A/B, auth fail/OK, HSTS/CSP, 304, and direct bypass.
7. **Regression monitoring:** Monitor private-route cache HITs (expecting zero), cache rule edits, and release pipelines.
8. **Postmortem:** Document owners, policy controls, test gaps, invalidation procedures, and change-approval gates.

Do not claim a breach occurred merely because a rule looks risky; **investigate facts**. Yet never delay containment when evidence shows shared caches stored private bodies.

### 24.2. Insufficient "fixes"

- Adding `no-store` in Spring while **leaving** CDN force-cache rules intact.
- Turning on `Vary: Cookie` instead of bypassing private endpoints.
- Stripping `Set-Cookie` so the CDN caches authenticated pages "cleanly".
- Adding HSTS/CSP to mask data leaks caused by bad cache keys.
- Setting `Cache-Control: private` solely in a viewer response policy.
- Renaming URI paths temporarily to dodge cached objects while keeping dangerous route cache rules.
- Disabling CSRF because browsers received wrongly cached tokens/sessions.

**Root cause** must be fixed across **policy + origin responses + cache key/trust boundaries**, followed by purging and regression testing.

## 25. Case study: CDN cache mixing two accounts

A Spring Boot service exposes:

```text
https://portal.example.test/assets/**
https://portal.example.test/public/catalog
https://portal.example.test/api/me
https://portal.example.test/api/web/orders
https://portal.example.test/oauth2/authorization/oidc
```

The platform team adds a CDN behavior on `/api/**` to boost HITs:

```text
Cache key:             host + path + query
Origin request policy: forward Cookie, Authorization, Origin
Edge TTL:              300 seconds, override origin Cache-Control
Viewer header policy:  add Cache-Control: private, no-store
CORS response:         ACAO echoes allowlisted Origin
```

On Spring's side:

- `GET /api/me` returns profile data from session cookies.
- `POST /api/web/orders` uses CSRF tokens.
- `GET /public/catalog` is public and cacheable.
- HSTS is written by Spring when requests are recognized as HTTPS.
- The CDN terminates TLS, yet a downstream LB sets `X-Forwarded-Proto=http` because the internal hop speaks HTTP.

### 25.1. Symptoms

- Alice calls `/api/me` and sees accurate data; Bob calls next and receives Alice's body on a cache HIT.
- Spring access logs record no request from Bob.
- CDN viewer returns `Cache-Control: private, no-store`, fooling developers into thinking it is safe.
- An SPA from origin B receives origin A's ACAO or hits CORS errors on HIT responses.
- HSTS is intermittently absent on responses not owned by a CDN response policy.
- A user hits 403 CSRF because CSRF tokens/session bootstraps were wrongly cached.
- An engineer proposes dropping `Set-Cookie` or disabling CSRF to stop errors.

### 25.2. Questions

1. Why could Bob receive Alice's body even though the CDN **forwards Cookie** to origin?
2. Why did viewer `no-store` fail to stop caching the wrong object?
3. How must `Vary: Origin` and CDN cache keys coordinate?
4. Should CDN or Spring own HSTS here? Where is the proto bug?
5. Should this be fixed via `Vary: Cookie` or disabling CSRF?
6. What does a safe fix plan and negative test suite include?

### 25.3. Reference analysis

1. **Origin request policy ≠ cache key policy.** Spring received Alice's cookie on MISS and returned her profile; the CDN cached it under a key lacking auth context. Bob hit the same URL and got a HIT **without reaching Spring**.
2. Viewer policy alters only browser-bound responses, not edge object storage eligibility/TTL. Require **route bypass + origin `no-store` + purge**.
3. Origin must enforce CORS allowlists and emit `Vary: Origin` when responses vary; CDN must use compatible keys/policies (or bypass) and never overwrite ACAO to a wildcard with credentials. Test A→B→A.
4. Designate one HSTS owner and verify public HTTPS. The LB must not overwrite external proto from the trusted CDN to internal HTTP. Fix the trust chain.
5. **No.** `Vary: Cookie` does not perform auth on HIT and blows up key cardinality. CSRF protects unsafe browser-cookie requests; keep it and stop caching token/session flows.
6. Disable CDN caching for `/api/me`/`/api/web/**`/OAuth/session routes, emit `no-store`, purge caches, test Alice/Bob/anonymous, auth success/fail, OPTIONS CORS variants, HSTS/CSP HIT/MISS, edge forwarding spoofing, and direct-origin blocking.

**Case conclusion:** A single **cache key** bug can stop Spring Security from running at all on HITs. That is why caches are **part of your security perimeter**, not merely an acceleration layer.

## 26. Review and CI checklist

- [ ] Diagram covers browser → CDN → LB/ingress → Spring, including cache HIT/MISS and TLS termination.
- [ ] Exact request headers added/modified/stripped/forwarded by the CDN are known **per route/behavior**.
- [ ] Response headers preserved, altered, stripped, or injected on HIT and MISS are known.
- [ ] **Cache key**, **origin request**, and **viewer response headers** policies are separated clearly.
- [ ] Headers "forwarded to origin" are never assumed included in the cache key.
- [ ] Viewer `Cache-Control: no-store` is never treated as proof the edge does not store objects.
- [ ] `Set-Cookie` alone is never relied upon to block caching.
- [ ] Requests carrying cookies are not assumed automatically private under HTTP caching.
- [ ] Personalized/auth/session/CSRF/OAuth responses enforce `no-store` and CDN bypass.
- [ ] `public`/`s-maxage` are never forced on responses depending on `Authorization`/`Cookie`.
- [ ] Public/static routes have clear cache TTLs and invalidation/versioned URLs.
- [ ] Query, locale, origin, encoding, and host variants enter cache keys whenever content varies by them.
- [ ] `Vary: Cookie` is never used instead of bypassing private routes.
- [ ] `Vary` is never stripped unintentionally by viewer response policies.
- [ ] CORS `Access-Control-Allow-Origin` reflects an **allowlist**, never arbitrary `Origin`s.
- [ ] CORS responses varying by Origin emit `Vary: Origin` with compatible CDN keys.
- [ ] CORS preflight OPTIONS has variant-aware caching by Origin/method/headers or bypasses cache.
- [ ] Credentialed CORS never uses policy-violating wildcard ACAO.
- [ ] Edge trusts only public Host/proto/port/IP verified by trusted TLS/network hops.
- [ ] Client-declared `Forwarded`/`X-Forwarded-*` are stripped/overwritten before Spring.
- [ ] Backend has no direct-origin bypass or is protected by network/service identity.
- [ ] Raw XFF, geolocation, or request ID headers are never used for authorization.
- [ ] `Authorization` and `Cookie` reach Spring cleanly on MISS for auth-required routes.
- [ ] Cache HITs never bypass authentication for private resources: **must bypass**, unless using separately reviewed edge authorization.
- [ ] Spring Security cache-control defaults are never disabled globally just for static assets.
- [ ] WebFlux/Servlet controllers set explicit `no-store` on private outputs where needed.
- [ ] `Set-Cookie` on login/session is never stripped, cached, or replayed wrongly by CDNs.
- [ ] Session-specific CSRF tokens/HTML are never shared-cached.
- [ ] Bearer-only APIs have no cookie fallback, and CDNs never cache auth results under shared keys.
- [ ] Login/logout/OAuth2 callbacks/401/403/404 have policy-aligned cache behavior.
- [ ] HSTS has one clear owner and is tested on final HTTPS responses.
- [ ] CSP and HTML bodies/nonces are never stale-cached or replayed across users.
- [ ] `nosniff`, frame controls, `Referrer-Policy`, and other security headers stay intact on HIT.
- [ ] `ETag`/`304`/compression variants preserve security metadata.
- [ ] Tests cover two real sessions (Alice/Bob/anonymous) and tenant separation where applicable.
- [ ] Tests cover CORS A→B→A across cache HIT/MISS.
- [ ] Tests cover spoofing `Forwarded`/XFF/Host/Origin per contract and direct backend access.
- [ ] CDN↔origin correlation logs/traces omit tokens, cookies, and PII.
- [ ] Runbooks exist for purging/invalidating and rolling back CDN rules if private objects are ever cached.
- [ ] Review triggers are defined after changing cache policies, CDN providers/plans, ingress, Spring Boot/Security versions, login/session flows, or routes.

## 27. References

Read the resources below alongside your **exact running version, plan, and cache behavior** (references verified at time of writing, 26/11/2026):

1. [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): shared caches, authorization, `Vary`, `no-store`, `private`, `public`, `s-maxage`, revalidation.
2. [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): default `Cache-Control`, HSTS, and HTTP security headers.
3. [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): WebFlux cache-control and `SecurityWebFilterChain`.
4. [OWASP — Web Cache Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Cache_Security_Cheat_Sheet.html): classifying private responses, cache key consistency, `no-store` vs. `no-cache`, not relying on `Set-Cookie`.
5. [Amazon CloudFront — Origin Request Policies](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/controlling-origin-requests.html): policies forwarding headers/cookies/queries to origin and differences from cache policies.
6. [Amazon CloudFront — Origin Request & Cache Policy Interaction](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/understanding-how-origin-request-policies-and-cache-policies-work-together.html): forwarded inputs do not enter cache keys automatically.
7. [Amazon CloudFront — Response Headers Policies](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/modifying-response-headers.html): adding/removing/overriding security/CORS/`Cache-Control` in viewer responses; separate from edge storage policy.
8. [Amazon CloudFront — Custom Origin Request/Response Behavior](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/RequestAndResponseBehaviorCustomOrigin.html): handling of `Authorization`, `X-Forwarded-*`, and other headers by behavior.
9. [Cloudflare — Cache Behavior and Set-Cookie](https://developers.cloudflare.com/cache/concepts/cache-behavior/): `Set-Cookie` variations by cache configuration.
10. [Cloudflare — Vary](https://developers.cloudflare.com/cache/concepts/vary/): vary/cache keys by configuration and plan.
11. [Cloudflare — Cache Keys](https://developers.cloudflare.com/cache/how-to/cache-keys/): fields included in keys and customizations.
12. [Cloudflare — Cache and CORS](https://developers.cloudflare.com/cache/cache-security/cors/): `Origin`, CORS headers, and cache behavior.
13. [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control) and [Vary](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Vary): HTTP browser/cache semantics.
14. [Spring Framework — Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers): forwarding trust boundaries for Servlet and Reactive.

**Remember:** CDNs can **add/modify request headers**, **forward credentials to origin without keying the cache on them**, **store sensitive responses**, and **overwrite response headers before the browser receives them**. Design **cache key + origin request + viewer response** as three independent policies, bypass user/session/CSRF-dependent responses, keep CORS/HSTS/CSP consistent across HIT/MISS, and block all spoofed forwarding metadata at the trusted edge. Correctness is proven only when testing **Spring Security at origin, cache behavior at the CDN, and real browser responses** together.
