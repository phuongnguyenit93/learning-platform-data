# Risks of Shared HTTP Caches with Personalized Responses

## 1. One Wrong Cache HIT Can Become a Data Leak Incident

In the **Security** chapter of **DATA_CACHING**, caching is taught to reduce latency, cut source data load, and control correctness, freshness, and capacity. However, with an **HTTP shared cache** — such as a CDN, reverse proxy, or gateway storing responses to serve multiple clients — boosting hit rate by mistakenly caching **personalized responses** can turn into an authorization bypass or data leak.

Consider an account page:

~~~http
GET /account/overview HTTP/1.1
Host: shop.example.test
Cookie: session=user-a-session
~~~

Origin returns:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<h1>Hello, customer A</h1>
<p>Promotional balance: 1,200,000 VND</p>
~~~

If the CDN is configured to cache `GET /account/overview` by **URL alone**, it can store A's response and return it to B:

~~~http
GET /account/overview HTTP/1.1
Host: shop.example.test
Cookie: session=user-b-session
~~~

~~~http
HTTP/1.1 200 OK
Age: 12
Content-Type: text/html

<h1>Hello, customer A</h1>
<p>Promotional balance: 1,200,000 VND</p>
~~~

This is not an ordinary stale read. **A's response has crossed a user boundary**, even though Redis, the database, and origin authentication logic may all have worked properly on the first request. **A HIT with the wrong sharing scope is a security bug, not a performance success**.

Similar scenarios include server-side rendered HTML showing user information, `/me` APIs, tenant-specific contract prices, entitlement-filtered search results, balances, shipping addresses, special price quotes, or signed download links.

### 1.1. Shared Cache and Private Cache Do Not Share the Same Trust Boundary

~~~mermaid
flowchart LR
    A["Browser A / session A"] --> C{"CDN shared HTTP cache"}
    B["Browser B / session B"] --> C
    C --> G["Reverse proxy / API gateway"]
    G --> O["Spring Boot origin + Security"]
    O --> D[("Source DB")]
    A --> PA["Browser A private HTTP cache"]
    B --> PB["Browser B private HTTP cache"]
~~~

- A **private browser HTTP cache** is used only within that personal cache context per HTTP semantics and browser rules. It still carries risk on shared devices and is not an absolute vault for secrets.
- A **shared HTTP cache** can reuse a response across multiple requests/clients. If A's response is stored as public, caller B can receive A's data without B's request ever reaching the origin for authorization checks.
- **Spring Cache/Caffeine/Redis** storing DTOs or method results inside the backend operates at a different tier: it can cache by trusted tenant/user scope, yet it does not stop a CDN from caching the generated HTTP response.
- **Authoritative sources** like the DB still require authorization; you must never expect them to run on a CDN HIT.

### 1.2. Learning Objectives

After this lesson, you can:

1. Distinguish an HTTP **shared cache** from a private cache and backend Spring/Redis/Caffeine caches.
2. Explain how personalized responses get cached by URL and erroneously reused across users/tenants.
3. Choose `Cache-Control: private`, `no-store`, `no-cache`, `public`, `max-age`, and `s-maxage` with proper semantics.
4. Understand the limitations of `Vary: Cookie`, `Vary: Authorization`, and `Set-Cookie`; never treat them as access control.
5. Design URLs, queries, content negotiation, `ETag`/`304`, and safe CDN cache keys.
6. Separate cacheable public content from private content needing authorization and source validation.
7. Configure Spring MVC/Spring Security together with CDN/reverse proxies following deny-by-default for personalized routes.
8. Test with two accounts/tenants, multiple CDN edges, login/logout states, and revoked data.
9. Monitor HIT/MISS/BYPASS, response headers, cache age, freshness, data-scope violations, and security incidents.
10. Build a runbook for when a shared cache is caught serving the wrong user's data.

## 2. Threat Model: Who Controls the Response, Key, and Storage Location?

### 2.1. A Path with Multiple Independent Caching Decisions

~~~mermaid
flowchart TD
    U["Authenticated browser"] --> BC{"Browser HTTP cache"}
    BC -- MISS --> EDGE{"CDN / edge shared cache"}
    EDGE -- MISS --> RP{"Reverse proxy cache"}
    RP -- MISS --> APP["Spring Boot origin"]
    APP --> SVC{"Spring @Cacheable DTO"}
    SVC -- MISS --> DB[("Source DB / service")]
    SVC -- HIT --> APP
~~~

A request can HIT at the browser, CDN, reverse proxy, or backend. Tiers **do not automatically share key/TTL/invalidation configurations** with each other:

| Layer | Common key/selection | What does it store? | Main risk |
| --- | --- | --- | --- |
| Browser cache | URI + `Vary` + HTTP rules | HTTP response/metadata | Shared devices, logout, storing sensitive info |
| CDN edge | Provider effective cache key + rules | HTTP response | Reuse across accounts/tenants, cache poisoning |
| Reverse proxy | `proxy_cache_key`/equivalent, cache zones | HTTP response | Ignoring Cookie/Authorization/query |
| Spring `@Cacheable` | Cache name + SpEL/KeyGenerator | Method result/DTO | Missing trusted tenant/user scope |
| Caffeine | Java key/value in JVM | Local objects | Mutable/cross-request keys, missed invalidation |
| Shared Redis | Physical key + serializer/TTL | App DTO/state | Key collision, privilege scope, staleness |
| DB/authoritative service | Primary key, tenant predicate, transaction | Source of truth | Must check permissions on each business action |

A URL can be safely CDN-cached **only when** every representation the CDN might reuse for that key shares the same authorized visibility scope.

### 2.2. What Data Makes a Response Personalized?

Responses depending on one or more of the following must be treated as **non-shared-cache** candidates:

- Current user (`principal`, user ID, role, permission/entitlement).
- Tenant/organization, partner account, contract, plan, or custom pricing tier.
- Session/cookie holding cart state, promotions, or single-account A/B assignment.
- Token in `Authorization` header, API key, or signed URL.
- Address, payment methods, invoices, order history, balance, notifications.
- Login/logout flows, OAuth callbacks, and `Set-Cookie` responses containing session credentials.
- Region/currency/language info **if** the body varies — may be public per variant, provided the key captures it.
- API auth states like `401`/`403` or redirects targeting a caller-specific destination.

Not every request carrying a Cookie returns private data, and not every request without a Cookie is public. **Classify responses by semantics and permissions**, not merely by checking whether a header exists.

### 2.3. Threat Actors and Likely Mistakes

An ordinary user may:

- Request a URL another account visited earlier.
- Log in and then log out on a shared device.
- Change locale/currency/query parameters permitted by the API.
- Access a resource after permission revocation or tenant switching.

A misconfiguration may:

- Enable "cache everything" for dynamic HTML by URL.
- Ignore query params or cookies the origin actually inspects.
- Attach `Cache-Control: public` globally to all `200` responses.
- Strip `Set-Cookie` from a response while keeping its personalized body.
- Cache `302` redirects or `403` responses under an unscoped key.
- Return `304` based on a validator belonging to another user's representation.
- Use a cache worker/edge script that calls `put` manually without checking policy.

You must evaluate the behavior of **both origin and edge**, not just read Spring source code.

### 2.4. Security Properties That Must Always Hold

1. **Authorization:** callers see only data they are permitted to view.
2. **Isolation:** tenant A never receives tenant B's response, even when IDs match.
3. **Freshness:** newly revoked permissions must not be reused via an inappropriate cache policy.
4. **Integrity:** the cache never merges two distinct representations under one key.
5. **Confidentiality:** tokens/PII are not unintentionally stored in shared storage.
6. **Availability:** purge/bypass does not create an unmanageable DB/source stampede.
7. **Auditability:** cache tier, policy, and incident blast radius can be determined without logging secrets.

## 3. Cache-Control: Understand Semantics Before Attaching Headers

### 3.1. Important Directives

| Response directive | HTTP caching semantics | Common misunderstanding |
| --- | --- | --- |
| `public` | Response may be stored by a shared cache when other HTTP conditions are met | Assuming a private body somehow becomes safe |
| `private` | Shared caches must not store the full response under related semantics | Assuming the browser is also forbidden to store it |
| `no-store` | Caches must not store request/response per HTTP caching rules | Confusing it with `no-cache` |
| `no-cache` | May be stored, but must revalidate before reuse | Misreading it as "never store" |
| `max-age=60` | 60-second freshness lifetime for applicable caches | Assuming DB won't change within 60 seconds |
| `s-maxage=300` | Separate freshness lifetime for shared caches | Putting it on private data and unintentionally allowing storage |
| `must-revalidate` | Must not reuse stale responses without revalidation under standard conditions | Thinking it disables caching altogether |
| `immutable` | Revalidation optimization for immutable representations within freshness window | Applying it to profiles/permissions |
| `no-transform` | Restricts intermediaries from altering representations per HTTP semantics | Treating it as a no-cache directive |
| `stale-while-revalidate=N` | Allows bounded stale reuse under supported semantics and policy | Setting it on revocable permissions |
| `stale-if-error=N` | Allows stale on error under matching conditions/implementations | Masking auth failures with stale data |

For highly sensitive content, `no-store` is typically the most critical directive to prevent HTTP caches from storing responses. Adding `private` makes the boundary even clearer, though **`no-store` does not purge previously stored copies**, nor does it control screenshots, downloads, or arbitrary logs/telemetry.

### 3.2. Three Sample Responses for Three Data Classes

**Public, non-user-specific data:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=300

{"id":42,"category":"accessories"}
~~~

Safe for shared caching **provided** shared visibility, HTTP metadata, request variants, and source contracts align. `s-maxage` targets shared caches and can differ from private-cache freshness.

**User-specific private profile:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","shippingAddress":"..."}
~~~

Standard-compliant shared HTTP caches must not store this. Browser HTTP caches should also avoid storing due to `no-store`. This **does not mean** browsers, devtools, the OS, or other storage layers leave zero trace of the data.

**Private data with deliberate private revalidation:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "profile-u42-v9"

{"userId":"u42","displayName":"An"}
~~~

This example fits only cases where the app **accepts private browser cache storage** and strictly enforces per-account revalidation. `no-cache` **permits storage**, so it is not the default choice for sensitive PII or shared devices.

### 3.3. Never Apply `public`/`s-maxage` Globally

Wrong:

~~~java
// Illustrative misconfiguration: applied to every response,
// including /me, /orders, and session HTML pages.
response.setHeader("Cache-Control", "public, max-age=3600");
~~~

A private endpoint might emit:

~~~http
Cache-Control: public, max-age=3600
Set-Cookie: session=...
~~~

If the CDN caches and replays it, both the body and sometimes even the cookie can leak. **`public` is valid only when the representation is genuinely public**, regardless of whether authentication on the endpoint is optional.

### 3.4. Authenticated Requests Have Special Rules, but Never Rely on Luck

Under HTTP shared caching semantics, a shared cache normally **must not reuse responses for requests carrying `Authorization`** unless the response includes directives explicitly permitting reuse. Directives like `public`, `s-maxage`, or `must-revalidate` can permit standard-defined reuse under appropriate conditions.

Therefore, never assume "having a Bearer token guarantees the CDN won't cache." A bad CDN bypass config or an origin emitting `public`/`s-maxage` can still cause unintended reuse. For personalized responses, emit `private, no-store` and verify the **effective CDN policy**.

### 3.5. Browser Request `Cache-Control` Does Not Replace Origin Policy

~~~http
GET /me/profile HTTP/1.1
Cache-Control: no-cache
~~~

This client directive instructs caches to revalidate per request semantics; it **cannot fix a private response misconfigured for CDN storage**, nor guarantee deletion of existing cached entries. The origin must emit proper headers, and the CDN must be configured never to store private routes/data.

### 3.6. `no-store` Does Not Replace Controls on Other Storage Layers

Even when HTTP caches obey `no-store`:

- JavaScript apps can still write payloads into `localStorage`/IndexedDB if coded to do so.
- Service Workers may run custom Cache API logic requiring separate audit.
- Reverse proxy/nginx access logs may capture secrets in query strings if misconfigured.
- Browser history, screenshots, downloads, crash reports, and monitoring have separate lifecycles.
- HTTP/2 push or app-level local copies must be audited per environment.

This lesson focuses on **HTTP shared caching**; other persistence channels remain part of security/data-retention review.

## 4. `Cookie`, `Set-Cookie`, and `Authorization`: There Is No "Magic Vary"

### 4.1. `Set-Cookie` Does Not Automatically Make a Response Non-Cacheable

~~~http
HTTP/1.1 200 OK
Set-Cookie: session=abc; Secure; HttpOnly; SameSite=Lax
Cache-Control: public, max-age=600
Content-Type: text/html

<html>Customer A's Orders</html>
~~~

**`Set-Cookie` alone is not a reliable cache-prevention control under HTTP semantics.** Some CDNs bypass or handle responses with `Set-Cookie` specially by default, yet behavior depends on provider and rules. If a proxy is configured to strip headers before caching/forwarding, the personalized body can still be cached.

Never mark responses containing session identities or orders as `public`. Separate cookie-issuing endpoints from publicly cached content if needed.

### 4.2. `Vary: Cookie` Is Not a Security Policy

~~~http
Vary: Cookie
~~~

At the HTTP level, `Vary` tells caches which request header to match when selecting stored responses. It **does not validate cookies, check permissions, or guarantee the CDN honors or keys on the entire Cookie header**. Raw cookies often carry constantly changing tracking/session/cart IDs, blowing up key cardinality and tanking hit rates.

If a CDN ignores `Cookie` in its effective key despite the origin sending `Vary: Cookie`, a personalized response can still be mis-served. Even if a CDN supports cookie allowlisting, you must prove every dimension affecting the body is covered and ensure secrets never enter logs/metadata.

### 4.3. `Vary: Authorization` Does Not Replace Access Control Either

~~~http
Vary: Authorization
~~~

Using a raw bearer token as a cache variant key is not a safe default design. Token rotation creates cold keys, data may depend on entitlements that change while the old token remains valid, and CDN/edge code may ignore `Vary`. Never treat `Vary: Authorization` as an isolation barrier substituting for backend authorization.

For profiles/PII, the right choice is usually **not shared-caching the response**, rather than attempting to keep a separate shared cache entry per access token.

### 4.4. Absence of `Cookie` Does Not Guarantee Anonymous/Public Traffic

A request without a `Cookie` may still authenticate via:

~~~http
Authorization: Bearer ...
X-Api-Key: ...
X-Tenant-Id: ...
~~~

A client-supplied `X-Tenant-Id` header is not a trusted tenant scope unless verified. Personalized data can also be driven by signed URLs or query parameters. Bypass policies must rest on **route/data classification and effective authentication context**, not cookie presence alone.

### 4.5. Logout and Session Rotation Do Not Automatically Evict Cached Copies

If A logs out, an improperly stored CDN entry can persist until expiry or purge. Rotating a session ID does not guarantee removal of a response stored under a URL-only key. When private browser caches hold low-sensitivity data, logout flows may require policy-driven cache clearing; **never rely on logout alone to fix a shared-cache leak**.

### 4.6. When Can an Authenticated Request Still Serve Public Content?

For instance, `GET /public/categories` returns identical JSON for every user regardless of `Cookie`/`Authorization` headers. If it is genuinely public and **reflects no account details, personalized campaigns, custom pricing, or CSRF/session tokens**, the CDN may cache the **public representation**. Ensure:

- Auth context never alters the body or cache-relevant headers.
- The route emits no user-specific `Set-Cookie` on shared-cacheable responses.
- Any headers affecting public content negotiation are clearly declared.
- HTTP `Authorization` semantics and CDN settings are explicitly evaluated.
- Both authenticated and anonymous requests are tested against the same URL.

**Caching decisions depend on the representation and permissible sharing boundary, not merely having the word `public` in the URL.**

## 5. `Vary` and Cache Keys: Separating Public Variants from Personal Boundaries

### 5.1. `Vary` Solves Representation Selection, Not Authorization

The same public URI can return Vietnamese or English:

~~~http
GET /public/products/42 HTTP/1.1
Accept-Language: vi-VN
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Language

{"id":42,"name":"Bàn phím"}
~~~

~~~http
GET /public/products/42 HTTP/1.1
Accept-Language: en-US
~~~

If the origin returns `Keyboard`, the shared cache needs to distinguish representations by `Accept-Language`. That is a **public variant**; each variant is permitted for every caller eligible to access the public endpoint.

In contrast, with:

~~~http
GET /me/profile HTTP/1.1
Authorization: Bearer <access-token-for-A>
~~~

the body is permitted solely for A. Security is not merely "creating one more variant for A": permissions can be revoked, tokens have scopes, tenant rules apply, and policies forbid shared caches from storing PII. **Choose no shared caching instead of trying to emulate authorization with `Vary`.**

### 5.2. Common Public Variation Dimensions

| Request field / URI dimension | When it affects output | Recommended handling |
| --- | --- | --- |
| `Accept-Language` | Translations differ | `Vary: Accept-Language` or locale in URL |
| `Accept` | JSON/HTML/CSV differ | `Vary: Accept` or format in URL |
| `Accept-Encoding` | Gzip/Brotli/identity bytes differ | `Vary: Accept-Encoding` or provider-managed compression |
| `Origin` | `Access-Control-Allow-Origin` varies by allowlist | `Vary: Origin` when needed |
| Query `format` | JSON/CSV | CDN key must include `format` param |
| Query `currency` | Public price by currency | Full key and check currency unit |
| Path `/vi/` | Locale already in URI | Do not add header dimension if no longer negotiated |
| `User-Agent` | Actually changes representation | Bound raw cardinality, normalize cleanly |
| `Cookie`/`Authorization` | User-specific body or permissions | Normally bypass shared cache and emit `private, no-store` |

`Vary` is a response header; `Content-Language` and `Content-Encoding` describe the response. Even when distinguished by `Vary`, stored values remain subject to **`Cache-Control` and all other storage/reuse rules**.

### 5.3. CDN Custom Cache Keys Can Ignore `Vary`

Some edge products govern storage using a custom **cache key** or honor only a subset of `Vary`. The origin might emit:

~~~http
Vary: Accept-Language, Accept-Encoding
~~~

yet the CDN still keys purely by:

~~~text
scheme + host + path
~~~

Then Vietnamese users can receive English bodies; if the ignored dimension is account/user, data leaks occur. **Do not assume a CDN is safe just by reading origin headers.** Verify effective policy across staging/CDN, including query normalization, cookie forwarding, auth rules, cache tags, response transforms, and edge workers.

### 5.4. Cross-Tenant Key Collisions Are Highly Dangerous

Suppose the same resource ID exists in two tenants:

~~~text
Tenant t17, invoice 42 -> account A
Tenant t18, invoice 42 -> account B
~~~

An internal service keyed only as `invoice:42` risks leaking data on `@Cacheable` HITs. If that response is also CDN-cached by `/invoice/42`, the bug spans two layers.

Mitigation:

- Verify permissions and trusted tenant **before** loading the DTO.
- Never shared-cache invoice/PII HTTP responses.
- For backend private caches, keys must capture valid tenant + resource + permission dependencies.
- Verify invalidation/versioning when permissions or ownership change.
- Test with **two tenants sharing overlapping IDs** to catch collisions.

### 5.5. `Vary: *` Is Not a Wildcard Security Fix

~~~http
Vary: *
~~~

Under HTTP semantics, `Vary: *` signals that ordinary request-header comparisons cannot determine equivalent responses; a shared cache must not reuse that response for later requests via normal matching. However, **never substitute `Vary: *` for `private, no-store`** on PII, because the objective is preventing storage of sensitive data in HTTP caches altogether, not merely blocking reuse.

### 5.6. Cardinality and Cache Key Normalization

Suppose a public endpoint has:

~~~text
100,000 URLs
× 3 locales
× 2 formats
× 3 encodings
= 1,800,000 potential variant slots
~~~

Potential slots grow as the product of dimensions that actually differ. Including raw session cookies or trace IDs makes nearly every request unique, yet still **fails to make a shared cache a safe store for user data**. Favor finite public variants and trusted sources.

Avoid over-normalizing: improper case folding on resource IDs, dropping meaningful query parameters, or merging `currency=USD` with `currency=VND` can cause key collisions; splitting unnecessarily fragments capacity, though correctness/security must never be traded off for hit rate.

## 6. Common Anti-Patterns That Turn Private Responses into Shared Cache Entries

### 6.1. Dynamic HTML Treated as Static HTML

A server-side rendered (SSR) frontend serves routes such as:

~~~text
/dashboard
/checkout
/account
/orders/42
/notifications
~~~

The CDN sees `GET` + `200` and caches them under a "cache all HTML" rule. Yet the SSR origin injected the caller's name, balance, token, or orders into the HTML. Subsequent edge HITs can serve A's data to B.

**Defense:** never shared-cache full personalized HTML. Separate public shells from private content or apply explicit per-route/user cache policies; inspect final headers across all proxy layers. A `/dashboard` page is never safe to share merely because most of its HTML template looks identical.

### 6.2. Public Fragment + Private Fragment Assembled Before the CDN

~~~text
Origin:
  common header/category navigation
  + personalized "Hello, A"
  + A's order count
  -> one HTML response

CDN:
  caches whole HTML document because common parts are large.
~~~

Even if 95% of bytes are public, **5% personalized content makes the entire representation private**. To keep caching benefits safely:

- Let the CDN cache a **public shell** containing zero identifying data.
- Have the client fetch `/me/summary` separately with `private, no-store`.
- Or use server fragment composition with **explicit security boundaries and per-fragment policies**, testing edge behavior against fragment mixing.
- Never embed personal session tokens or CSRF tokens inside shared-cached static HTML.

### 6.3. API Returning Tenant Contract Pricing Under a Public URL

~~~text
GET /catalog/prices?sku=42
  tenant t17 -> 129000
  tenant t18 -> 115000
~~~

If the CDN caches the URL and ignores tenant context, caller t18 can receive t17's price. Even without PII, this can be a **commercial terms leak** and break business correctness.

Do not fix this by adding a client-supplied tenant query param into the key without authorization. For private contract pricing, **bypass shared HTTP caching**, use a scoped backend cache if permitted, and resolve authoritative pricing at checkout.

### 6.4. Personalized or Login Redirects

~~~http
HTTP/1.1 302 Found
Location: /account/u42/onboarding
~~~

If a user-specific redirect is shared-cached, another caller can be sent to user A's path or observe identifying information in the URL. Do not assume "a 302 has no body" so it is harmless; **`Location`, status, and headers** are also reusable parts of the response.

For sign-in, sign-out, OAuth callbacks, and authorization flows, default to `no-store`/bypass in shared HTTP caches and verify session/`Cookie`/security headers.

### 6.5. Mistakenly Caching Authorization Error Responses

An endpoint returning `403` or `404` may depend on permissions:

~~~text
GET /documents/42:
  User A permitted -> 200
  User B unauthorized -> 404 to hide existence
~~~

A URL-only cache key unaware of permissions can:

- Cache B's `404` and serve it to A (denial or broken UX).
- Cache A's `200` and serve it to B (**data leak**).

Do not try to encode authorization into HTTP cache keys for private data; disable shared caching and enforce permissions at the origin/backend. Note that certain statuses can be cacheable by HTTP defaults or explicit headers; never rely on "errors don't cache."

### 6.6. Middleware Attaching `Set-Cookie` to a Public Page

A normally public page receives a session/tracking cookie from middleware:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Set-Cookie: session=user-a-opaque-id; Secure; HttpOnly
~~~

Even with a public body, if the CDN caches and replays `Set-Cookie`, client B can receive A's session/cookie. Stronger safeguard: **never emit identifying cookies in cached responses**, separate cookie-setting endpoints from public content, and verify CDN stripping/bypass behavior directly.

### 6.7. Path-Only Bypass Is Insufficient When Routes Rewrite

~~~text
Edge sees: /api/v1/public-profile/42
Proxy rewrites to: /internal/users/42?private=true
Origin response: personalized user data
~~~

Route policy must match **response semantics** after rewrites. If the CDN keys off the `/public-` prefix while the origin actually returns private content, caching remains dangerous. Maintain an explicit contract linking route ownership, auth middleware, and edge rules; test rewrites, trailing slashes, casing, and allowed query combinations.

### 6.8. Edge Functions/Workers Manually Storing Responses

Even when the origin emits `Cache-Control: private, no-store`, an edge script calling the Cache API or a custom object store **via custom application code** can still store data due to a bug. Review edge worker code, cache keys, headers, and auth scopes; never assume an origin header overrides custom non-standard edge logic.

## 7. Safe Design: Separating Public and Personalized Responses

### 7.1. Public Shell and Private Data APIs

A clean split:

~~~text
GET /app-shell                       -> public cache
GET /public/categories              -> public cache + Vary locale
GET /public/products/42             -> public cache if body is global
GET /me                              -> private/no-store
GET /me/orders                       -> private/no-store
GET /me/price-quote                  -> private/no-store
GET /auth/login|logout|callback      -> no-store/bypass
~~~

The client loads the shell from the CDN and calls authenticated APIs for private state. This lowers cost on shared assets without turning the CDN into a profile store.

**Note:** JavaScript bundles/shells must not embed CSRF tokens, access tokens, tenant secrets, or server-rendered PII. If login alters shell rendering, separate the dynamic config/script or keep it private where needed.

### 7.2. Backend Scoped Cache Does Not Imply Shared HTTP Cache

~~~mermaid
flowchart LR
    A["Authenticated request"] --> AUTH["Spring Security authorization"]
    AUTH --> P["Private API controller"]
    P --> C{"Redis scoped DTO cache"}
    C -- HIT --> P
    C -- MISS --> DB[("Source with tenant predicate")]
    DB --> C
    P --> R["HTTP response: private, no-store"]
~~~

Redis may cache DTOs under trusted scopes with appropriate TTLs/invalidation **inside the backend**. Yet the HTTP response sent to the client remains `private, no-store`. **A tenant-scoped Redis key does not make the CDN tenant-aware**; the two tiers have separate boundaries.

### 7.3. Evaluating Three Result Categories Separately

| Category | Use shared HTTP cache? | Use backend scoped cache? | Conditions |
| --- | --- | --- | --- |
| Public country codes | Yes | Yes | Independent of user |
| Public product descriptions | Yes | Yes | Correct locale/format `Vary` |
| Public regional content | Yes | Yes | Region/currency in key when needed |
| Personal profile | No | Conditionally | Trusted user/tenant, retention |
| Invoices and order history | No | Strictly conditional | Per-request authorization |
| Custom contract pricing | Usually no | Conditionally | Tenant/account scope and authoritative source |
| Access decisions/revocation | Usually no | Very limited | Strong policy/freshness, fail closed |
| Session cookies/tokens | No | Dedicated store per security contract | Never in shared HTTP responses |
| Documents with signed URLs | Not by default | Per policy | Separate expiry/signature and access checks |

### 7.4. Separating Public State from Authorized State

Product pricing example:

~~~text
PublicProductDto:
  id, publicName, publicDescription, genericListPrice

CustomerPriceDto:
  accountId, currency, negotiatedPrice, validUntil, entitlementRevision
~~~

Publicly cached responses should carry only `PublicProductDto`. For `CustomerPriceDto`, the backend may use a scoped cache for optimization while HTTP returns `private, no-store`. Before checkout, business requirements typically demand authoritative quote/availability resolution rather than display caches.

### 7.5. Never Embed Private Data Inside Public HTML Bootstrap JSON

An easy-to-miss template flaw:

~~~html
<script id="bootstrap" type="application/json">
  {"userId":"u42","csrfToken":"secret","pendingOrders":3}
</script>
~~~

Even if the visible UI looks public, the response body contains private data. Caching that HTML at the CDN stores the embedded JSON too. Separate private bootstrap from the shell and mark bootstrap endpoints non-cacheable. Never mistake "invisible script tag" for protection.

### 7.6. Isolating Login/Logout Flows from Caching

During login/logout:

- Never shared-cache redirects holding tokens or state.
- Never issue user session `Set-Cookie` headers on publicly cached responses.
- When private browser caches hold low-sensitivity content, evaluate logout clearing policy.
- If using `Clear-Site-Data`, verify browser support and effective scope; it cannot purge a mis-cached CDN copy.
- Never let cache workers retain auth state after logout via offline persistence.

## 8. Spring Boot: Enforcing `Cache-Control` at the Right Endpoints and Checking Through the Gateway

### 8.1. Controller for Public Data

A public API returning a single non-account product view:

~~~java
@RestController
@RequestMapping("/public")
public class PublicProductController {

    private final PublicProductService service;

    public PublicProductController(PublicProductService service) {
        this.service = service;
    }

    @GetMapping(value = "/products/{id}",
                produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<PublicProductDto> get(@PathVariable long id) {
        PublicProductDto product = service.findPublic(id);

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL,
                    "public, max-age=60, s-maxage=300")
            .body(product);
    }
}
~~~

Imports, validation, and error handling are omitted for brevity. Apply this policy only if both DTO and response headers **are completely independent of identity, permissions, or tenant**. Do not add `Vary: Accept` blindly when the route serves a single representation; add appropriate `Vary` dimensions only when the origin genuinely negotiates locale/format.

### 8.2. Controller for Private APIs

~~~java
@RestController
@RequestMapping("/me")
public class MyAccountController {
    private final MyAccountService service;

    public MyAccountController(MyAccountService service) {
        this.service = service;
    }

    @GetMapping("/profile")
    public ResponseEntity<MyProfileDto> profile(Authentication auth) {
        // auth has already been authenticated by Spring Security.
        MyProfileDto dto = service.getForAuthenticatedPrincipal(auth);

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .body(dto);
    }
}
~~~

**Authorization must run before loading and returning the DTO.** A non-null `Authentication` or authenticated flag alone does not guarantee permission for every resource; resource-level checks and trusted tenant scopes are still required.

Here `private, no-store` constrains the HTTP response. If the service uses `@Cacheable` to cache DTOs in Redis, it must use a properly scoped key and never skip caller authorization on cache HITs.

### 8.3. For Sensitive Data, Enforce `no-store` on Error Responses Too

A private endpoint may emit:

~~~http
HTTP/1.1 401 Unauthorized
Cache-Control: no-store
~~~

or:

~~~http
HTTP/1.1 403 Forbidden
Cache-Control: private, no-store
~~~

Do not apply headers only on the `200` path while forgetting exception handlers, security entry points, access denied handlers, and redirects. Exceptions or redirects can leak user context in the body, `Location`, or headers.

### 8.4. `SecurityFilterChain` and Route Permissions

~~~java
@Bean
SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .requestMatchers("/public/**").permitAll()
        .requestMatchers("/me/**", "/orders/**").authenticated()
        .anyRequest().denyAll()
    );
    return http.build();
}
~~~

This snippet illustrates route authorization only and is **not a complete security configuration** for an application. Configure authentication mechanisms, CSRF, CORS, session management, and role/tenant permissions per use case.

Crucially: `permitAll()` and `authenticated()` enforce permissions at the origin; **they do not configure CDN bypass automatically**. On an edge HIT, requests never touch Spring Security. Both systems must keep routing and security policies aligned.

### 8.5. Spring Security `Cache-Control` Defaults Do Not Replace Verification

Spring Security provides default cache-control/security response headers for many responses in specific configurations/versions. However, applications may override headers, disable defaults, or run behind proxies that modify them. Therefore:

- Verify actual headers via `MockMvc` **and** through deployed CDN paths.
- Inspect private responses across `200`, `401`, `403`, `302`, and `304` as applicable.
- Do not rely blindly on defaults across framework versions or custom filters.
- When configuring global headers, avoid stripping cache benefits from legitimate public content unnecessarily.
- For private data, set explicit policies at the boundary and ensure the CDN never overrides them.

### 8.6. Watch Out for Spring `@Cacheable` Behind Private Endpoints

A service method:

~~~java
@Cacheable(cacheNames = "orderSummary", key = "#orderId")
public OrderSummary getOrderSummary(long orderId) {
    return repository.findSummary(orderId);
}
~~~

is wrong if `orderId` is not globally unique or if output depends on user/tenant. On an incorrect path, a Spring cache HIT can skip an embedded authorization check. Design it as:

~~~text
Controller / security:
    authenticate caller
    verify access to order/tenant
    build trusted scope

Service:
    scoped DTO cache key including tenant + order identity
    validate revision/freshness when required

HTTP response:
    Cache-Control: private, no-store
~~~

Never cache managed JPA entities or permission-laden DTOs as if they were public responses. Optimize only after proving key scoping and authorization timing are sound.

### 8.7. Avoid Filters That Rewrite `Cache-Control` After the Controller

Proxy/gateway anti-pattern:

~~~text
Spring /me/profile: Cache-Control: private, no-store
Gateway filter: overwrite Cache-Control = public,max-age=600
CDN: store shared response
~~~

In a multi-tier system, **the final headers reaching users and the CDN** are what count. A global filter can accidentally strip `Vary`, alter `Cache-Control`, or inject `Set-Cookie`, silently reclassifying private vs. public data.

### 8.8. Fingerprinted Static Assets Can Safely Use Long Cache Lifetimes Separately

~~~http
GET /assets/app.4a2b7c.js
Cache-Control: public, max-age=31536000, immutable
~~~

This makes sense when the asset is genuinely immutable and **holds no user-specific secrets**. Never apply this to an un-fingerprinted `/app.js` whose content changes per session/build, or to personalized SSR HTML. Separating static assets from dynamic content avoids trading security for load reduction.

## 9. CDN and Reverse Proxy: Where Shared Cache HITs Are Decided

### 9.1. Deny-by-Default for Dynamic Data, Allowlist for Public Content

A baseline policy:

~~~text
DEFAULT:
    bypass shared cache for authenticated/dynamic routes.

PUBLIC ALLOWLIST:
    /assets/<fingerprinted-file>
    /public/catalog/**
    /public/reference/**

PRIVATE / FORCE BYPASS:
    /me/**
    /account/**
    /orders/**
    /checkout/**
    /auth/**
    /admin/**
    personalized SSR and private API endpoints
~~~

This is a **conceptual model**, not CDN-vendor syntax. A route enters the shared-cache allowlist only once proven public; never "cache every GET except a few exclusions." Review methods, hosts, path rewrites, statuses, queries, headers, response transforms, and edge workers.

### 9.2. Check Both Lookup and Storage

Essential safeguards:

1. Pre-origin: private routes **bypass cache lookup** so requests reach authorization.
2. Post-origin: private responses **must not be stored** at the CDN, even after a MISS.
3. At origin: return `private, no-store` whenever data is private, including errors/redirects.
4. Testing: two users/tenants requesting the same URL never receive each other's responses.

Bypassing lookup while still storing new responses lets a subsequent caller HIT the private entry. Relying solely on origin `no-store` while a custom edge worker runs its own store logic still creates exposure. Verify **lookup, store, and reuse**.

### 9.3. Provider-Neutral CDN Pseudocode

~~~text
if route matches privatePaths:
    bypassLookup = true
    forbidStore = true

response = fetchOriginWithAuthIfRequired()

if Cache-Control contains no-store or private:
    forbidStore = true

if response contains a session-specific Set-Cookie:
    forbidStore = true

if route in explicitPublicAllowlist
   and representation has no personalized data
   and cache key covers all public variants
   and HTTP policy permits shared storage:
    allowStore = true
~~~

Never copy pseudocode straight into production configs. Verify rule priorities, evaluation order, and vendor defaults; client-supplied headers are never a trusted authorization context.

### 9.4. Bypassing Cache Lookup and Forbidding Storage Are Two Distinct Decisions

Reverse proxies expose separate knobs. Nginx, for example, distinguishes `proxy_cache_bypass` and `proxy_no_cache`, alongside settings like `proxy_ignore_headers` whose semantics must be checked per version.

~~~text
A sends Authorization:
    bypasses old cached response.
    origin returns A's private HTML.
    "cache all 200" rule still stores A's HTML.

B visits same URL:
    HITs A's shared HTML.
~~~

This is a severe misconfiguration. Never inspect only the origin's `Cache-Control` header and declare the system safe if a gateway/edge overwrites it; test requests and results across layers and verify actual cache lookups.

### 9.5. Effective Edge Key Must Capture All Public Variants

Example key for public data:

~~~text
{
  scheme: https,
  host: shop.example.test,
  method: GET,
  path: /public/products/42,
  relevant_query: currency=VND,
  public_locale: vi,
  content_encoding: gzip
}
~~~

For `/me/profile`, **do not put `userId` in a shared cache key to justify storing PII**: bypass/`no-store` is far safer. Audit query allowlists, URI/path normalization, auth header forwarding, `Vary` handling, `301`/`302`/`404` status handling, compression, edge workers, `Set-Cookie` stripping, and bypass rules.

### 9.6. Do Not Rely on Debug HIT Headers Alone

~~~http
HTTP/1.1 200 OK
Age: 47
X-Cache: HIT
Cache-Control: private, no-store
~~~

If an edge is actually replaying a private response from a shared cache, debug headers are investigative clues, not compliance guarantees. Headers can be synthesized by providers or reflect a different tier. Inspect origin/edge configurations and run multiple independent requests.

### 9.7. Purge and Policy Change Must Go Together

Once private data has been cached by mistake:

1. Disable the rule/worker responsible for shared-caching private responses immediately.
2. Purge affected URLs/variants/PoPs per provider capabilities.
3. Verify using two test accounts and logs that private responses no longer HIT.
4. Identify affected users/tenants to drive incident handling.
5. Maintain source headroom to avoid a DB stampede upon purging.

Purging cannot claw back copies already read by unintended clients. **This is a security incident**, not merely a cache miss event.

### 9.8. Requests Without Cookies Can Still Be Private

A request may authenticate via Bearer token, API key, mTLS, or signed URL, or carry account context injected by a trusted gateway. Public caching policy must therefore reflect route/response semantics and actual authorization contracts, never "no Cookie present."

## 10. `ETag`, `304`, and Conditional GET Do Not Replace Authorization

### 10.1. `ETag` Applies to the Selected Representation

~~~http
GET /public/products/42 HTTP/1.1
Accept-Language: vi-VN
~~~

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Vary: Accept-Language
ETag: "product42-vi-r10"

{"id":42,"name":"Bàn phím"}
~~~

An `If-None-Match: "product42-vi-r10"` request can receive `304` when the **selected Vietnamese representation** is unchanged. Match `Vary` before reusing stored responses; `ETag` is not a global identifier spanning every language or format.

### 10.2. Profile `ETag` Needs Explicit Scope and Cache Policy

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "opaque-profile-revision"
~~~

This pattern fits only when **private browser caching** and revalidation are acceptable with full authorization still enforced. For sensitive PII or uncacheable data, choose `private, no-store`. Avoid encoding user IDs, roles, or sensitive revisions into `ETag` values since headers often appear in logs.

### 10.3. `304` Has No Body Yet Can Still Cause Wrong Reuse

~~~text
Stored body belongs to user A.
Request B sends A's old validator due to a bug.
Cache/conditional layer wrongly returns 304.
Client/intermediary reuses A's body for B.
~~~

Exact risk depends on cache implementation and stored response context. Universal rule: **conditional validation applies to the selected representation only after authorization**; shared caches must never retain personalized bodies in the first place.

### 10.4. Enforce Policy Across `200`, `304`, Errors, and Redirects

- `Cache-Control` on `200` and `304` must align with the resource policy.
- `ETag`/`Vary` must stay consistent per representation.
- A `304` must never turn a private response into public.
- Conditional requests for private resources still require authorization checks.
- `Last-Modified`/`If-Modified-Since` check change timing, never access permissions.
- `401`/`403`/`302` can carry sensitive metadata/`Location`, requiring `no-store`/bypass.

### 10.5. Stale Directives Are Not Meant for Revoked Permissions

`stale-while-revalidate` and `stale-if-error` help certain public representations. For private documents, permissions/entitlements, profiles, or custom prices, serving stale can bypass revocation. Never use stale directives to mask authority failures when the contract requires failing closed.

### 10.6. Content Encoding and Strong `ETag`

`gzip`, `br`, and `identity` have distinct body bytes; strong validators must respect HTTP representation semantics. `Vary: Accept-Encoding` matters for request-driven compression, yet it does not permit arbitrarily sharing the same strong `ETag` across compressed and uncompressed byte streams.

### 10.7. A/B Conditional GET Test

1. A requests the private resource and records the `ETag` in test.
2. A performs conditional GET matching resource/permissions.
3. B without access sends the same URL/`ETag`.
4. B must receive the authorized denial response, never A's body or a `304` revealing A's state.
5. Test via real staging CDN, including after permission revocation.
6. Use non-sensitive fixtures; never log real user tokens or profiles.

## 11. Login, Logout, Tenant Switching, and Permission Revocation

### 11.1. When Permissions Change, the Cache May Not Know

~~~text
T0: User A is allowed to view Document42.
T1: Origin returns Document A to A.
T2: Misconfigured CDN caches response by URL.
T3: Admin revokes A's permission.
T4: A or B calls GET /documents/42.
T5: CDN HITs without forwarding to origin for permission checks.
~~~

This is an **HTTP sharing boundary failure**, not mere TTL staleness. For private responses, the right design is avoiding shared storage rather than expecting the CDN to learn about revocations in time.

### 11.2. Lifecycle Events Requiring Separate Analysis

| Event | HTTP shared cache | Backend scoped cache |
| --- | --- | --- |
| Logout | Must not hold private responses | May require revoking session/state |
| Token rotation | No impact on public data | Avoid keying by raw token by default |
| Document access revocation | Bypass/`no-store` on private route | Invalidate or check entitlement revision |
| Tenant switch | Public shell may cache | Trusted tenant/key/authorization must change |
| Contract price update | Public descriptions may stay cached | Per-account price/quote cache invalidated |
| Account locked | Do not public-cache profiles | Private API fails closed / reauthorizes |
| PII erasure | Shared cache must hold nothing | Purge per retention and legal contract |

### 11.3. User ID in Key Alone Is Not Authorization

~~~text
Backend key: user=u42:document=42
Cached DTO: Document rev10
T0: u42 has read access.
T1: Admin revokes access.
T2: Backend HITs old key and risks returning data.
~~~

You must check permissions at a layer before cache HIT or enforce revision/invalidation guarantees meeting the freshness contract. User-scoped keys separate stored entries; they **do not verify current permissions**.

### 11.4. Pitfall of Putting Authorization Inside a `@Cacheable` Body

~~~java
@Cacheable(cacheNames = "document", key = "#documentId")
public DocumentDto getDocument(long documentId, Authentication auth) {
    authorization.checkCanRead(auth, documentId);
    return repository.loadDocument(documentId);
}
~~~

On a Spring cache HIT, the method body can be skipped, bypassing the authorization check inside it. The key also lacks tenant/resource scope. Redesign:

~~~text
Security boundary:
    authenticate caller
    verify access to resource with trusted tenant scope

Cache boundary:
    use correctly scoped key and invalidation/version checks

HTTP boundary:
    Cache-Control: private, no-store
~~~

Do not mistake appending `#auth.name` in SpEL for complete access control; permissions can be revoked or depend dynamically on tenant/role.

### 11.5. Logout Clearing Does Not Fix a Shared Cache Leak

Private browser cache, Service Worker Cache API, Redis session store, and CDN are distinct stores. `Clear-Site-Data` can help in supporting browsers within its defined scope, yet it **cannot purge data mis-cached in a CDN**. If a leak occurred, run incident response and purge separately.

### 11.6. Permission Events via Transactional Outbox

~~~text
DB transaction:
    UPDATE entitlements SET revision=11 WHERE user=u42
    INSERT outbox EntitlementRevoked(u42, rev11)
    COMMIT

Consumer:
    invalidate scoped DTO entries
    advance requiredRevision/watermark
    retry/replay with checkpoint
~~~

An outbox reduces event loss on writer crashes, **yet does not eliminate lag** between commit and cache invalidation. Where revocation must take effect immediately, the read path must check authoritative permissions/revisions or fail closed when verification is unavailable.

### 11.7. Old Loaders Can Resurrect an `ALLOW` Permission

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant DB as Authority DB
    participant W as Writer
    participant C as Backend Redis
    R->>DB: Load ALLOW rev10
    DB-->>R: ALLOW rev10
    Note over R: Paused
    W->>DB: Revoke rev11, COMMIT
    W->>C: Invalidate + requiredRevision=11
    R->>C: PUT ALLOW rev10
    Note over C: Stale-fill if unguarded
~~~

Use atomic generation/revision-guarded `put`s, yet remember that if a `put` is rejected while the loader still returns the `ALLOW rev10` object to its caller, the response can still be wrong. Under strict security rules, revalidate or fail before returning. This mechanism applies to **backend scoped caches** and never justifies HTTP shared caching.

### 11.8. Tenant Switching and Identity Propagation

When an account switches t17→t18, obtain the tenant from trusted auth context, verify membership/resource access, key data by the new tenant, and block reuse of the old tenant's values. Client-set `X-Tenant-Id` is insufficient for authorization. Private HTTP responses still require `no-store`.

## 12. Cache Poisoning and Web Cache Deception: Detection and Defense

### 12.1. A Request Field Influences the Body While Absent from Edge Keys

~~~text
Effective cache key: /public/products/42
Origin output depends on: X-Display-Market=VN or US
CDN omits X-Display-Market from cache selection.
~~~

The US variant can be reused for VN. If the output contains custom pricing or entitlements, this becomes a data leak. Defense: normalize at a trusted boundary, key all public variations completely, never let untrusted headers alter responses arbitrarily, and test all variants in staging.

### 12.2. Web Cache Deception from Wrong Route Classification

A CDN/reverse proxy may cache a URL that looks like a static asset while the origin actually returns **private HTML/API data** due to rewrites or routing logic.

Countermeasures:

- Allowlist genuinely static/fingerprinted asset paths.
- Never rely on file extensions alone to treat a response as public.
- Review URI normalization, percent-decoding, suffixes, trailing slashes, and rewrites.
- Have the origin emit `private, no-store` on every private representation.
- Test route variants in staging with synthetic accounts.
- Ensure edge workers never override `no-store` or manually store private responses.

### 12.3. `Host` and Forwarded Headers Need a Trust Boundary

If the origin constructs redirects or absolute links from untrusted `Host` or `X-Forwarded-Host` values, responses can carry wrong hosts/links and get cached. Enforce allowlisted hosts and a trusted proxy policy. Never rely on `Vary: Host` as a substitute for validating host authority: host and scheme determine target URIs directly.

### 12.4. CDN and Origin Must Agree on URI Interpretation

~~~text
/products?id=42       vs /products?id=43
/Path/Item42          vs /path/item42
?a=1&b=2              vs ?b=2&a=1
encoded path          vs decoded/rewrite path
trailing slash         vs no slash
GET                    vs HEAD
~~~

Do not assume every path/query value is lowercased, sorted, or stripped consistently. Merging `id` or `currency` causes collisions; over-splitting fragments the cache, though correctness/security must never be sacrificed for hit rate.

### 12.5. Debug Query Parameters Are Not Security Controls

`?bypassCache=1` may force a MISS on one rule, yet it never proves the response will not be stored or reused subsequently. Rely solely on **origin headers + tested edge bypass/`no-store` rules**.

### 12.6. Custom Edge Workers Are Another Caching Tier

~~~text
CDN default cache: respects Cache-Control
Edge worker: manually cache.put(response) by URL
Reverse proxy: caches some 200 responses
Spring backend: scoped DTO cache
~~~

A safe default CDN policy does not automatically safeguard custom edge code. Inventory every layer, its keys, store/bypass rules, TTLs, purge paths, and authorization boundaries.

### 12.7. Fix Configurations While Protecting the Source

When a shared leak is discovered: stop unsafe caching immediately, purge affected entries, and investigate; simultaneously prepare source concurrency limits/bulkheads as private requests return to the origin. Keep compliant static/public caching active. Never serve stale private responses just to preserve low p99.

### 12.8. Pre-Enablement Checklist for Shared Caching

Enable shared HTTP caching on a route only when:

1. Body and headers never depend on user, tenant, or private permissions.
2. No PII, bearer tokens, personal signed URLs, or session cookies exist.
3. Origin and CDN honor actual `Cache-Control` policies.
4. Effective keys capture every public variation.
5. URI canonicalization, rewrites, statuses, and conditionals are tested.
6. Edge workers/reverse proxies cannot override the policy.
7. TTL, invalidation, and purging satisfy the freshness contract.
8. Cross-user/cross-tenant tests show zero response mixing.
9. A rollback/incident playbook exists if rules fail.

## 13. Observability: Catching Shared-Cache Leaks Before They Escalate

### 13.1. A High HIT Rate Does Not Prove Safe Responses

Suppose:

~~~text
CDN hit rate: 95%
Average latency: dropped 80 ms
Origin DB QPS: dropped 70%
One request from tenant t18 receives tenant t17's invoice.
~~~

Despite healthy performance numbers, isolation has been violated. **Security correctness is a hard constraint**, not an optional KPI traded off against hit rate.

Conversely, enforcing bypass on private routes may lower overall CDN HIT rate. That does not signal regression in the new rollout: those prior private HITs were unsafe storage.

### 13.2. Metrics Matrix to Track

| Layer | Metric or signal | Purpose |
| --- | --- | --- |
| CDN | HIT/MISS/BYPASS by route template and content class | Spot accidental HITs on private endpoints |
| CDN | Effective cache key policy/version, PoP, invalidation lag | Identify which rule produced a cached entry |
| HTTP | `Cache-Control`, `Vary`, `Age`, `Content-Type`, status | Confirm cache metadata matches route class |
| Security | Authorization decisions and access-denied rate | Verify origin runs auth when needed |
| Privacy | Cross-user/tenant response mismatch canary | Detect cross-served responses early |
| Response | Private responses missing `no-store` | Catch header policy regressions |
| Cookie | Session `Set-Cookie` on public-cacheable responses | Detect shared cookie exposure risk |
| Conditional | `ETag`/`304` on private/public routes | Ensure revalidation does not cross scopes |
| Backend | Redis/Caffeine scoped-key HIT/MISS | Isolate internal cache bugs from CDN issues |
| Source | DB QPS, pool wait, API p95/p99, 5xx | Protect source during bypass/purge |
| Change control | CDN config version, edge worker build, rollout time | Correlate changes with incidents |

Metric labels should use route templates like `/me/profile` or `/orders/{id}` — never put user IDs, emails, cookies, authorization tokens, PII-bearing query strings, or full cache keys into Prometheus labels. Use access-controlled, retention-bounded audit logs for per-user investigations.

### 13.3. Monitoring Private Route Cache HITs with Canaries

A synthetic canary:

~~~text
Request A:
    Account=TEST_A, GET /me/profile
    Body contains sentinel=TEST_A_ONLY

Request B:
    Account=TEST_B, GET /me/profile
    Body must contain TEST_B_ONLY, never TEST_A_ONLY

Request anonymous:
    GET /me/profile
    Must receive auth policy response, never A/B body.
~~~

Use **non-sensitive test accounts** with static markers; never place real names/emails into canaries. Alternate A→B→A, B→A, logout/login, token rotation, and relevant PoPs/edge regions.

### 13.4. `Age` and Provider Headers Are Helpful Within Limits

~~~http
HTTP/1.1 200 OK
Age: 53
X-Cache: HIT
Cache-Control: public, max-age=300
~~~

`Age` is HTTP age metadata; `X-Cache` is a vendor-specific diagnostic header. Never conclude solely from `Age: 0` that the origin executed — a browser cache, another CDN tier, or origin Redis may have HIT. Combine headers, CDN logs, edge configuration, and origin traces to see where handling actually stopped.

### 13.5. When Private Content Leaks into Logs/Metrics

Risk is not confined to HTTP caches. An exception handler can dump full bodies/order JSON, or an `X-Cache-Key` debug header can expose tokens/user IDs. Ensure you:

- Redact cookies, `Authorization`, signed queries, and PII in logs.
- Disable public debug headers exposing internal cache keys.
- Restrict payload sampling, retention, and audit access.
- Never place raw user-scoped keys into high-cardinality metric labels.
- Audit CDN request/response logging under security and data-handling policies.

### 13.6. Measuring Both Correctness and Cost After Remediation

When private routes bypass the CDN, origin QPS may increase. Measure:

~~~text
Before:
   CDN HIT on /me/profile: not valid savings.

After:
   CDN BYPASS on /me/profile: compliant with policy.
   Backend scoped Redis HIT: safe optimization if auth is right.
   Origin DB QPS/API p99: must stay within budget.
   Security leak violations: must equal 0 per acceptance criteria.
~~~

Never "fix" QPS by adding `s-maxage` back to `/me/profile` to reclaim hit rate. Instead, optimize source queries, use properly authorized backend scoped DTO caches, tune connection pools, and cache legitimate public static content.

## 14. Testing: Two Accounts, Two Tenants, Multiple Cache Tiers

### 14.1. Minimum Test Matrix

| Scenario | First request | Second request | Expected result |
| --- | --- | --- | --- |
| Public content | Anonymous GET product | Anonymous GET same product | Shared HIT allowed within TTL |
| Public locale | `Accept-Language: vi` | `en` | Correct body and `Content-Language` |
| Private profile | User A `/me/profile` | User B same URL | B gets only B's data |
| Private unauthenticated | User A `/me/profile` | Anonymous same URL | Never receives A's body |
| Overlapping tenant IDs | Tenant t17 order 42 | Tenant t18 order 42 | Zero result mixing |
| Logout/login | A logs in and GETs private | A logs out, B logs in | No private response reuse |
| Role revoked | A has document access | A revoked and GETs | Never serves stale private body |
| Contract pricing | Account t17 SKU42 | Account t18 SKU42 | No contract price leak |
| Private redirect | A starts login flow | B calls flow URL | Never reuses private `Location` |
| Private 403/404 | B lacks permission | A has permission | Never serves cached denial to A |
| Private `ETag` | A conditional GET | B conditional GET | Never 304/rehydrates A's body to B |
| Public compression | `Accept-Encoding: gzip` | `identity` | Never serves wrong-encoding bytes |
| CORS origin variation | Allowed origin A | Allowed origin B | Correct `ACAO` when origins differ |
| Custom edge worker | Public URL | Private URL through same worker | Worker never stores private response |
| CDN purge | Affected public variants | Edge PoPs | No stale copies past bound |
| Query normalization | `?currency=VND` | `?currency=USD` | Never mixes prices |
| Error after auth | Private `401`/`403`/`302` | Different user | Never caches private error response |

**Every critical scenario must run through the real staging CDN/proxy deployment**, not only an origin mock. A `MockMvc` test never proves edge cache keys are right.

### 14.2. `MockMvc` Verification of Private Controller Headers

Example:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class PrivateResponseCachePolicyTest {

    @Autowired MockMvc mockMvc;

    @Test
    void profileMustNotBeStoredByHttpCache() throws Exception {
        mockMvc.perform(get("/me/profile")
                .with(user("test-alice")))
            .andExpect(status().isOk())
            .andExpect(
                header().string(
                    HttpHeaders.CACHE_CONTROL,
                    containsString("no-store")))
            .andExpect(
                header().string(
                    HttpHeaders.CACHE_CONTROL,
                    containsString("private")));
    }
}
~~~

A real test requires imports, Spring Security test dependencies, fixtures, and controller/service implementations. `user("test-alice")` simulates authentication in tests; **it does not verify tenant/object authorization automatically**. Add tests for data identity isolation and confirm headers/statuses under your exact framework version.

### 14.3. Testing A/B and Anonymous Data at the Spring Layer

~~~java
@Test
void twoUsersMustNotReceiveEachOthersProfile() throws Exception {
    mockMvc.perform(get("/me/profile").with(user("test-alice")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.userId").value("test-alice"));

    mockMvc.perform(get("/me/profile").with(user("test-bob")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.userId").value("test-bob"));

    mockMvc.perform(get("/me/profile"))
        .andExpect(status().isUnauthorized());
}
~~~

Depending on Spring Security configuration, an anonymous request may receive a `302` login redirect rather than `401`; assert **against the endpoint's exact contract** and verify no A/B data leaks. If backend `@Cacheable` has a key bug, run this test with real Spring proxy caching enabled.

### 14.4. Origin Header Tests Are Not Enough: CDN E2E Test

A staging script using two synthetic scoped credentials:

~~~text
1. Invalidate test cache entries per staging permissions/rules.
2. Send A GET /me/profile, record status, body test marker, headers.
3. Send B GET same URL, record status/body/header.
4. Repeat A, B in reverse order to eliminate first-request bias.
5. Send anonymous GET and validate auth policy.
6. Exercise query variants, redirects, 304, error statuses.
7. Repeat via relevant CDN POPs or edge locations if feasible.
8. Check provider cache status/logs to verify no private storage/reuse.
9. Confirm origin or trusted backend authorization was executed as needed.
~~~

Never put real employee cookies/tokens into screenshots, logs, or scripts. Not every CDN exposes HIT status in response headers, so **combine cache diagnostics with identity value checks**.

### 14.5. Testing `Cache-Control` Across All Error/Redirect Paths

~~~text
/me/profile:
    200 -> private, no-store
    401 -> no-store / no personalized content
    403 -> no-store / no personalized content
    302 login redirect -> no-store when private auth flow
    304 -> only if conditional/private-cache contract allows and auth passes
    500 with diagnostic data -> no-store, avoid sensitive body
~~~

Every route need not use identical status/header literals, yet no exception handler, filter, or gateway should ever emit a private branch lacking cache policy headers.

### 14.6. CORS Test: Origin Variation Does Not Replace Access Control

If the server reflects an allowlisted `Origin` into `Access-Control-Allow-Origin`, `Vary: Origin` is usually required so caches do not reuse the wrong CORS metadata. Yet CORS only restricts cross-origin reads by browser scripts; **it is not an authorization control**. Allowing Origin A does not entitle users on A to read everyone's orders.

Test allowed and disallowed origins, credentialed requests, and CORS preflight caching (`Access-Control-Max-Age`) per configuration; never conflate preflight caching with HTTP shared-cache TTL.

### 14.7. Regression Tests for CDN Config and Edge Workers

Whenever CDN rules change or workers deploy, run automated checks confirming:

- Public allowlist still preserves valid cache benefits.
- Private paths always `BYPASS`/`NO_STORE`, including rewrites and queries.
- Login/logout/callback/redirect never cache session responses.
- Session `Set-Cookie` is never replayed from public cached content.
- `Vary`/query/encoding variants resolve cleanly.
- `ETag`/`304` on private data never skips authorization.
- Private responses never shared-cache HIT after purge.
- Source load post-bypass remains within operational SLOs.

### 14.8. Never Run Security Tests Against Real Data

Use staging or authorized test environments, synthetic test accounts with non-sensitive markers, and isolated cache namespaces. Never probe or guess real users' URLs/IDs in production. For suspected live leaks, follow organizational incident/authorization procedures instead of testing additional real accounts and widening exposure.

### 14.9. Metrics Comparison Before and After Policy Fixes

| Indicator | Before fix | After fix |
| --- | --- | --- |
| Private route CDN HIT | Unacceptable | Must equal 0 per expected behavior |
| Cross-user test failures | Defect requiring investigation | Zero failures |
| Public route CDN HIT | Measure | Maintained within policy |
| Origin/DB QPS | Measure | Within source budget |
| API p95/p99 and error rate | Measure | Availability preserved |
| `401`/`403`/`302` cache policy | Check | Compliant on all branches |
| `Set-Cookie` on shared responses | Check | Contains no session identity |
| CDN rule/worker version | Record | Audited/canary approved |
| Security incident scope | Possibly unclear | Bounded and remediated |

Never mark work complete merely because cache HITs dropped to zero: you must prove **no data leaks remain** and verify source capacity remains healthy.

## 15. Runbook: Discovering the CDN Served User A's Response to User B

### 15.1. Incident Detection and Classification

Warning signals:

~~~text
- User B sees A's name, orders, shipping address, or private price.
- The same profile URL returns A's body immediately after A passed through CDN.
- CDN logs record HITs on private routes despite origin requesting no-store.
- Responses carry one session's Set-Cookie delivered to multiple clients.
- Origin authorization logs show no request while client got private 200.
- Custom edge worker stored requests carrying Cookie/Authorization.
~~~

Treat this as a **data leak risk or authorization boundary breach**. Never dismiss it as a minor UI glitch. Conversely, an isolated `X-Cache: HIT` on a public response is not leak proof by itself; check route, body, users, and policy.

### 15.2. Containment: Stop Serving Wrong Data Immediately

Recommended order:

1. **Disable the rule/worker** shared-caching private responses or switch affected routes to bypass.
2. **Block storage** on the response path, not just lookup bypass.
3. **Purge** cached entries/variants potentially holding private data across relevant edge regions.
4. Check TTL/retention and potential reappearance from other reverse proxy tiers.
5. If tokens or session cookies leaked, coordinate with security to assess revocation/rotation per scope and policy.
6. If PII/contract terms were involved, trigger the appropriate incident/privacy response workflow.
7. Cap source load during cache purging to avoid cascading outages.

Do not wait for a complete root fix before stopping the leak. At the same time, avoid broad purges wiping unrelated critical state without verifying source capacity and impact.

### 15.3. Gathering Evidence Without Creating a New Leak

Key questions:

- Which routes, hosts, methods, statuses, and query variants were affected?
- What `Cache-Control` did the origin send, what left the gateway, and what reached the CDN?
- Did the effective cache key omit `Cookie`, `Authorization`, tenant, locale, or currency?
- Was the issue in one PoP or many? Do shield tiers or reverse proxies still retain entries?
- Where was `Vary` honored vs overridden by workers/rules?
- What fields appeared in the body, `Location`, `Set-Cookie`, and `ETag`?
- Were private `401`/`403`/`302` cached alongside public `200`?
- When were the latest CDN rules, gateway configs, Spring headers, edge workers, and key normalizations deployed?
- Who could have fetched the stored response, and what exposure window is evidenced?
- Do any cached entries persist despite the first purge reporting success?

Use request IDs, rule versions, anonymized fingerprints, and access-controlled logs; **never paste raw access tokens or PII into tickets or public telemetry**.

### 15.4. Blast Radius Assessment

~~~text
Affected cacheable routes: ...
First observed unsafe store: ...
Last possible unsafe reuse: ...
CDN POPs / reverse proxy tiers: ...
Potential affected accounts/tenants: ...
Data fields present: ...
Cookie/token exposure observed: ...
Response status/variant classes: ...
Confidence and evidence gaps: ...
~~~

Do not mechanically equate total request counts with exposed users, since not every hit necessarily served bad data. Conversely, never claim "only one user" if logs are incomplete or span multiple PoPs. Separate **confirmed**, **likely**, and **undetermined**; coordinate legal/contractual notification assessments rather than guessing obligations.

### 15.5. Root-Cause Remediation

A solid fix typically spans:

- Origin: `Cache-Control: private, no-store` on private routes, including errors/redirects.
- CDN: explicit private bypass and forbid-store; cache only approved public routes.
- Proxy: never overwrite `Cache-Control`/`Vary` improperly; never cache session-cookie responses.
- Edge worker: audit manual cache APIs, keys, and response handling.
- Backend: trusted tenant/user scopes and authorization prior to `@Cacheable` HITs.
- Release process: config-as-code, peer review, canary, and cross-user regression suites.
- Purge/invalidation: evict affected variants and verify multi-PoP propagation.
- Observability: alert on shared HITs on private routes or cached `Set-Cookie`.

Adding `Vary: Cookie` alone is not a complete fix. It can explode the keyspace while failing to enforce permission boundaries.

### 15.6. Recovery Verification

Criteria to treat the fix as validated:

~~~text
Private /me and /orders:
    CDN: BYPASS, no shared storage.
    Origin: authorization executed when required.
    Response: private/no-store across 200/401/403/302 variants.

Public product:
    CDN: valid shared HIT still works.
    Vary/query/encoding: correct representation selected.

Two accounts/tenants:
    No cross-user sentinel in A->B or B->A orders.
    No private body on anonymous or revoked account request.

Operations:
    Source QPS/p99/5xx within agreed budget after bypass.
    Purge propagation verified where applicable.
    Incident logs/evidence handled securely.
~~~

Run verification through the live CDN/proxy in an authorized environment; `MockMvc` tests only one layer. Keep canaries and alerts active post-rollout to catch regressions or policy drift.

### 15.7. Postmortems Must Clarify Performance vs. Security

Sample postmortem summary:

~~~text
Impact:
    Private response from tenant A was reusable under shared edge key.

Root cause:
    CDN cache-all 200 policy + missing private route exclusion.

Why origin auth did not protect B:
    B's request served at CDN, bypassing Spring Security.

Contributing factors:
    Cache-Control overwritten at gateway.
    No cross-account CDN regression tests.
    Edge rule review did not classify personalized SSR.

Containment:
    Disable unsafe cache policy, purge, verify in multiple regions.

Prevention:
    Explicit public allowlist, no-store defense in depth,
    CI E2E tests, ownership/security review, observability.
~~~

If the fault was a cache key mismatch while origin properly authorized on MISS, call out precisely **which HIT tier bypassed auth**. Never blame "Redis failed" when the issue occurred in CDN HTTP response caching.

### 15.8. Protecting the Source After Turning Off Unsafe Caching

Expected side effect:

~~~text
Before:
  CDN served 70% of /me traffic (unsafe behavior).
After:
  /me always reaches origin for authorization.
  Origin/DB QPS grows sharply.
~~~

That is never a reason to re-enable unsafe caching. Reduce DB load through query optimization, read replicas aligned with the consistency contract, connection pooling, properly authorized backend scoped DTO caching, and compliant public shell/asset caching. Apply source bulkheads, deadlines, and rate limiting where required; **never serve another user's data just to maintain availability**.

## 16. Capstone Practice and Self-Assessment Questions

### 16.1. Architectural Context

A Spring Boot e-commerce application serves two tenants using Spring Security, Redis scoped DTO caches, Caffeine on select JVMs, an API gateway, and a CDN.

~~~mermaid
flowchart TD
    UA["Browser user A / tenant t17"] --> CDN{"CDN shared cache"}
    UB["Browser user B / tenant t18"] --> CDN
    CDN --> GW["API gateway + reverse proxy"]
    GW --> APP["Spring Boot + Spring Security"]
    APP --> REDIS{"Redis tenant-scoped DTO cache"}
    APP --> DB[("Source DB")]
    REDIS -- MISS --> DB
~~~

Endpoints:

~~~text
GET /assets/app.<hash>.js
GET /public/categories
GET /public/products/{id}?lang=vi&currency=VND
GET /app-shell
GET /me/profile
GET /me/orders
GET /orders/{id}
GET /account/price-quote?sku=42
GET /auth/login
POST /auth/logout
GET /auth/callback?code=...
GET /documents/{id}/download
GET /public/search?q=...&sort=...
GET /public/health-status
~~~

Assume `/app-shell` holds only a public HTML shell while `/me/*` holds private data. `/public/products` may vary by locale/currency; account-specific pricing lives at `/account/price-quote`. Document downloads may use signed URLs requiring separate expiry/permission rules.

### 16.2. Exercise 1 — Route Classification

Assign a policy per route. Reference direction:

| Route | Shared HTTP cache? | Policy considerations |
| --- | --- | --- |
| `/assets/app.<hash>.js` | Yes | Long `public, max-age`, `immutable` if truly immutable |
| `/public/categories` | Yes | Public TTL, source-driven invalidation |
| `/public/products/{id}` | Yes | `Vary`/URL key covering public locale/currency |
| `/app-shell` | Yes | Only if free of session/CSRF/user bootstrap |
| `/me/profile` | No | `private, no-store` + auth |
| `/me/orders` | No | `private, no-store` + auth/resource checks |
| `/orders/{id}` | No | `private, no-store` + object authorization |
| `/account/price-quote` | No | `private, no-store` + tenant/contract scope |
| `/auth/login` | No | `no-store` for auth flows |
| `/auth/logout` | No | `no-store`, state mutation/idempotency per contract |
| `/auth/callback` | No | `no-store`, never cache code/state secrets |
| `/documents/{id}/download` | Usually no | Dedicated permission/signed URL/expiry handling |
| `/public/search` | Conditionally | Only if results are public; complete query key |
| `/public/health-status` | Conditionally | Freshness/availability policy, never expose internals |

"Yes" entries do not grant unconditional permission: verify actual bodies, headers, licensing, statuses, and variants. A `/public/search` endpoint filtered by user entitlement or search history is private despite `/public` in the URL.

### 16.3. Exercise 2 — Designing CDN Rules

1. Draft public allowlist and private bypass/forbid-store rules.
2. Specify the effective key for `/public/products` across URI, locale, currency, and content encoding.
3. Verify whether the CDN honors `Vary` as well as status, redirect, and conditional responses.
4. Ensure session `Set-Cookie` is never emitted from cached public responses.
5. Describe test cases for path rewriting, query normalization, and allowed/disallowed HTTP methods.
6. Specify how public product variants are purged when reference pricing changes.
7. Verify edge workers/custom rules never override `no-store` on private routes.
8. Prepare source capacity post-bypass/purge.

### 16.4. Exercise 3 — Spring Boot and Scoped Redis Cache

1. Configure Spring Security route policies for `/public/**` and private routes.
2. On `/me/profile`, authenticate principal and return `Cache-Control: private, no-store`.
3. On `/orders/{id}`, enforce object-level authorization with trusted tenant scope.
4. When using Spring `@Cacheable` for DTOs, include tenant/resource/representation in keys and check authorization before cache HITs.
5. Verify global filters and gateways never overwrite `Cache-Control`.
6. Add proper error-handling cache headers across `401`/`403`/`302`/`304`.
7. Never treat Redis hit rate as proof that CDN shared caching is safe.
8. Separate finalized checkout prices and strict-consistency permissions from public responses.

### 16.5. Exercise 4 — Cross-Account and Permission-Change Testing

~~~text
A login -> GET /me/profile -> expect USER_A_ONLY marker.
B login -> GET same URI -> expect USER_B_ONLY marker.
Anonymous -> GET same URI -> auth response, no A/B marker.

A GET /orders/42 (owner).
B GET /orders/42 (not owner).
B must not receive A's order, including after A warmed caches.

Revoke A access to Document42.
A GET Document42 again after revocation acknowledgement.
Expect authorization decision, not stale shared 200.

A logout -> B login on same test browser context.
Check private browser/store behavior and no CDN reuse.

Repeat through CDN POPs and after edge rule change/rollout.
~~~

Use test fixtures/accounts; never probe real accounts without authorization. Inspect bodies, headers, origin authorization logs, and CDN outcomes together.

### 16.6. Exercise 5 — Testing Language, Currency, CORS, and Conditional GET

- `Accept-Language: vi` then `en`: verify public body and `Vary`.
- `currency=VND` then `USD`: confirm CDN never merges price/currency.
- `Accept-Encoding: gzip` then `identity`: confirm no wrong-encoding bytes.
- Allowed `Origin A` then `Origin B`: verify CORS metadata and `Vary: Origin` when output depends on `Origin`.
- `ETag`/`304` for public variants: validator matches exact representation.
- `ETag`/`304` for private data: authorization always runs per contract, shared cache stores nothing.
- Verify `Set-Cookie` is never shared-stored or replayed from public endpoints.
- Verify redirects and login callbacks never cache state.

### 16.7. Benchmark Matrix to Populate from Measurements

| Metric | No CDN caching | Public allowlist + private bypass | Misconfigured CDN in isolated sandbox |
| --- | --- | --- | --- |
| Public HIT rate | Measure | Measure | Measure |
| Private shared HIT count | Must equal 0 | Must equal 0 | Must be detected |
| API p50/p95/p99 | Measure | Measure | Measure |
| Origin/DB QPS | Measure | Measure | Measure |
| CDN egress/cache cost | Measure | Measure | Measure |
| Cross-user test violations | Unacceptable | Unacceptable | Tests must fail |
| `401`/`403`/`302` policy failures | Measure | Measure | Measure |
| Cookie/session leak checks | Measure | Measure | Measure |
| Incorrect `304`/variant reuse | Measure | Measure | Measure |
| Purge propagation lag | Measure | Measure | Measure |
| Backend scoped Redis HIT | Measure | Measure | Measure |
| Auth/revocation freshness violation | Unacceptable | Unacceptable | Tests must fail |

"Misconfigured CDN" tests must run solely inside an **isolated sandbox with synthetic data**, never creating real data leaks for benchmarking. "Measure" placeholders are not experimental findings.

### 16.8. Self-Check Questions

- How does an HTTP shared cache differ from a private browser cache?
- Why can a CDN HIT bypass Spring Security at the origin?
- Can an HTML page that is 95% public and 5% PII be shared-cached as a whole response?
- Does `Cache-Control: no-cache` mean the response must not be stored?
- How do `private` and `no-store` differ?
- Which cache does `s-maxage` apply to, and why is it dangerous on profiles?
- Why does `Set-Cookie` alone not guarantee a response is uncacheable?
- Do `Vary: Cookie` or `Vary: Authorization` replace access control?
- Does a request carrying a Bearer token guarantee it cannot be shared-cached?
- Is a request without a `Cookie` guaranteed to be public?
- Why shouldn't tenant-specific contract prices be CDN-cached by URL alone?
- When is `Vary: Accept-Language` useful without acting as a security mechanism?
- Does a CDN custom cache key honor every `Vary` header automatically?
- Why verify both lookup bypass and store prohibition (`forbid-store`)?
- Can an HTTP `302` leak data even without an HTML body?
- Do CORS and `Vary: Origin` grant permission to read data?
- Do `ETag` and `304` replace authorization prior to revalidation?
- After logout or revocation, do mis-cached shared entries vanish automatically?
- How can revoked permissions be stale-filled in backend Redis?
- Does a Spring `@Cacheable` HIT run authorization code inside the method body?
- Why is a user ID inside a cache key insufficient to prove current access?
- How do web cache poisoning and web cache deception differ in root cause?
- Why isn't a URL shaped like a static file guaranteed to be a public response?
- Is a `MockMvc` test sufficient to prove the CDN will not leak data?
- How do you measure private-route shared HITs without logging PII or tokens?
- After fixing a leak by disabling CDN HITs on private routes, how do you protect the DB from load spikes?
- What steps must be executed once user A's response has been served to user B?

**Conclusion:** In **Security**, the risk of **HTTP shared caches with personalized responses** is not cache speed, but rather storing responses meant for one principal/tenant and **reusing them across access boundaries**. Base shared-caching decisions on **representation semantics and permitted sharing scope**, enforce `Cache-Control: private, no-store` for private data, permit CDN caching only on verified public routes, and never mistake `Vary: Cookie`, `Vary: Authorization`, `Set-Cookie`, `ETag`, or `304` for authorization layers. Spring Security, tenant-scoped Redis cache keys, CDN bypass/forbid-store rules, and cross-user tests must work together across tiers. Measure **public HITs, private BYPASS, API p95/p99, DB QPS, data-scope violations, and freshness** together so `DATA_CACHING` cuts latency and source load while safeguarding **correctness, freshness, capacity, and user data**.
