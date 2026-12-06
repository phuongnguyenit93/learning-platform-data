# Authorization, Cookies, and the Risk of Cross-User Caching

A SaaS application provides `GET /api/v1/me` to retrieve a user's profile. Alice logs in with a cookie and receives her name and email properly. Moments later, Bob logs in from another device, calls the exact same URL, and sees Alice's information. The API still authenticates properly at the origin server, yet **the CDN returned a cached response before the request ever reached the authorization step**. This is a **cross-user cache leak**, which can expose personal data, permissions, or data across tenants.

Similar issues arise in REST APIs using `Authorization: Bearer ...`, session cookies, reverse proxies, application caches, Redis, browser caches, service workers, and SDK caches. HTTP provides very useful caching mechanisms for performance and cost, yet **it does not automatically understand application authorization contexts**. Designers must know which responses may be shared, which may only be stored privately, and which must never be stored; while controlling cache keys, lifetimes, revalidation, and invalidation when permissions change.

This lesson belongs to the **Caching** chapter of the **INTEGRATION_API_REST** module. Learners combine resources/URIs, HTTP methods and statuses, data contracts, authentication–authorization, OpenAPI, and Java/Spring testing to design safe caching. The goal is **never trading correctness or access control for speed**, even when APIs run behind CDNs or multiple cache layers.

## 1. Real-World Scenario: CDN Serves the Wrong Personal Response

Suppose two SaaS customers hit the same endpoint:

- Alice belongs to tenant A and calls `GET https://api.example.com/api/v1/dashboard` with a valid session or token.
- Bob belongs to tenant B and calls **the same URI** with different credentials.
- The server builds the dashboard per caller, yet a custom CDN rule caches by GET method and path, **ignoring identity**.
- Alice's response gets stored globally; when Bob calls, the CDN hits cache and serves it immediately.

```mermaid
sequenceDiagram
    participant A as Alice (tenant A)
    participant C as CDN / shared cache
    participant O as Origin API
    participant B as Bob (tenant B)
    A->>C: GET /dashboard + Cookie/Authorization A
    C->>O: Cache miss, forward request A
    O->>O: Auth A + check tenant A
    O-->>C: 200 + dashboard A
    Note over C: Misconfiguration: keyed by shared URI
    C-->>A: 200 + dashboard A
    B->>C: GET /dashboard + Cookie/Authorization B
    Note over C: Cache hit before proper authentication
    C-->>B: 200 + dashboard A (LEAK)
```

**Note on root cause:** standards-compliant HTTP caches have specific rules for requests carrying `Authorization` and may share them only under explicitly permitted conditions. The scenario above happens either because the CDN was configured to force caching while ignoring standard headers/constraints, or because the app used cookies without setting appropriate cache policies. Never assume every shared cache stores and reuses Bearer-token responses by default.

Once an incident occurs, leaked data can also persist in Bob's browser, app caches, logs, screenshots, or reports. Purging one CDN cache entry does not prove all fallout has been contained. Thus, caching personal data is a **security decision**, not merely a performance tweak.

## 2. Cache Layers Present Along a REST API Path

| Layer | Who Can Use the Cached Copy? | Examples | Security Question |
|---|---|---|---|
| **Browser/private HTTP cache** | Typically scoped to browser/user profile | Caching profile GET for faster page reloads | If a user switches accounts in the same browser, can the old copy still be used? |
| **Service worker / offline store** | Scoped to web app and code-controlled storage | Cache Storage, IndexedDB | Does the app clear/partition caches on logout/tenant switch? |
| **CDN, reverse proxy, shared HTTP cache** | Can serve **multiple clients** | CDN edge, proxy gateway | Do cache keys and HTTP policies prevent replaying private responses? |
| **Application cache** | Depends on app keys and logic | Spring `@Cacheable`, in-memory map | Do keys include tenant/actor/permissions and freshness state? |
| **Distributed cache** | Shared across multiple service instances | Redis, Memcached | Can one instance fetch another tenant's data via colliding keys? |
| **Client SDK/mobile cache** | App-managed, outside default HTTP cache | Repository storing "last profile" | When token/tenant changes, can stale data still render? |

A request traversing multiple caches is not automatically protected by a single unified policy. `Cache-Control` is a signal for **protocol-compliant HTTP caches**, and does not automatically apply to Redis, in-app tables, IndexedDB, or custom developer caching code.

```mermaid
flowchart LR
    U[Browser / Mobile] --> BC[(Private HTTP cache)]
    BC --> SW[(Service worker / SDK cache)]
    SW --> CDN[(Shared CDN / reverse proxy)]
    CDN --> API[API + Authentication / Authorization]
    API --> AC[(Application cache)]
    AC --> DB[(Database)]
    API --> DC[(Distributed cache)]
    DC --> DB
```

The diagram shows **possible layers**; not every system includes all of them or traverses them strictly in sequence. To evaluate yours, map the real product request path and highlight every layer capable of returning responses before origin permission checks run.

## 3. Cache-Control Semantics: Understand Before Optimizing

RFC 9111 defines response storage and reuse rules for HTTP caches. Key directives:

| Response Header | Primary Effect | Suitable for Personal Data? |
|---|---|---|
| `Cache-Control: no-store` | Instructs compliant HTTP caches **not to store** request/response for later use. | **Cautious default choice** for sensitive responses. |
| `Cache-Control: private` | Response must not be stored in shared caches; private caches may store if other policies allow. | Usable if browser caching for the same user is acceptable. |
| `Cache-Control: private, max-age=60` | Permits private caches to reuse for up to 60 seconds while fresh. | Only if account-switch/revocation risk in that window is acceptable with proper isolation. |
| `Cache-Control: no-cache` | **May store**, but must successfully revalidate with origin before reuse. | Not equivalent to `no-store`; may still persist data on the device. |
| `Cache-Control: public, max-age=300` | Permits sharing across HTTP caches when other cache conditions pass. | **Never** use for identity- or tenant-scoped responses. |
| `Cache-Control: s-maxage=60` | Sets freshness lifetime for shared caches; in eligible cases also allows reusing responses to requests with Authorization. | Use only when the representation is proven shareable. |
| `Cache-Control: must-revalidate` | Once stale, cache must revalidate per rules rather than arbitrarily serving stale. | **Never** treat as blocking shared caches; pair with proper privacy directives. |
| `Cache-Control: immutable` | Hints that a fresh response needs no revalidation on normal reloads. | Use only for truly immutable, permission-independent assets. |

### 3.1. `no-cache` Differs from `no-store`

This is the single most common bug source:

```http
Cache-Control: no-cache
```

Means caches **may store** the response, yet cannot reuse it without successful revalidation. It **does not mean** "do not cache". When the goal is preventing compliant HTTP caches from storing sensitive responses, use:

```http
Cache-Control: no-store
```

Still, `no-store` **is not a universal secure wipe**: it does not delete older entries in app caches, service workers, logs, backups, or user-downloaded files. Manage each place explicitly and never treat directives as substitutes for access control.

### 3.2. What Does `private` Mean?

`private` indicates **shared caches must not store the response** (aside from field-qualified `private` syntax and detailed rules). It **does not** force browsers to delete the response. It works for data allowed in local caches yet barred from sharing with others:

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=30
Content-Type: application/json

{"displayName":"Alice"}
```

If the same browser switches from Alice to Bob, the app must ensure Alice's data is no longer served to Bob. Setting `private` alone does not partition caches per account across every layer or clear SPA state.

### 3.3. Heuristic Caching and Why Policies Must Be Explicit

Some GET responses may be stored/reused by HTTP caches when explicit directives are absent, depending on cacheability rules and heuristic freshness. Never assume "omitting Cache-Control" equals no caching.

**Safe policy:** every endpoint returning data by identity, role, or tenant should carry explicit cache headers; every CDN "cache everything" rule must be audited along the real data path.

## 4. The Authorization Header: Conditional Protection, Not Magic

When a request includes:

```http
Authorization: Bearer <access_token>
```

RFC 9111 imposes an important restriction: **a shared cache must not use a cached response from a request with Authorization to satisfy a subsequent request**, unless the response contains an explicit permitting directive—such as `public`, `s-maxage`, or `must-revalidate`—and meets all remaining cache rules.

This yields two consequences:

1. **A Bearer token is not a secure cache key by itself.** When the origin explicitly permits sharing or a CDN is configured to force caching, assess the risk of replaying personal responses.
2. **Do not assume Authorization alone frees you from setting Cache-Control.** Custom proxies, gateways, or app caches may not implement this HTTP rule. Application policies must be explicit.

### 4.1. Directives That Can Accidentally Open Shared Caching

Dangerous example if the response is user-scoped:

```http
GET /api/v1/me HTTP/1.1
Authorization: Bearer <token_A>
```

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Content-Type: application/json

{"userId":"alice","email":"alice@example.invalid"}
```

A shared cache could become permitted to store and reuse the response under matching HTTP rules; without another differentiator in the cache key, the response could be served to the wrong caller. Therefore, **never put `public`, `s-maxage`, or shared-reuse directives on personal responses just to raise cache hits**.

`must-revalidate` serves a different purpose: forcing revalidation when stale, **not promising cache privacy**. For requests carrying Authorization, it also features in standard exceptions enabling shared caches to reuse responses; hence never use it as identity isolation.

### 4.2. Standard Response for `/me` Endpoints

```http
GET /api/v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "user-42",
  "displayName": "Alice",
  "tenantId": "tenant-A",
  "roles": ["viewer"]
}
```

The API must verify tokens, permissions, and tenant **every time a new request is handled** at the responsible enforcement boundary. Headers never replace authentication or authorization.

### 4.3. When Can a Response to an Authorization Request Still Be Shared-Cached?

For example, an API returns a **public catalog identical for everyone** even though clients attach Authorization automatically via an HTTP library. If data is genuinely credential-independent, safe to publish, covered by invalidation, and served by a public branch, the system **can** design shared caching:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Content-Type: application/json

{"categories":[{"id":"keyboard"},{"id":"mouse"}]}
```

Apply this only after verifying there are no user-specific fields like `isFavorite`, `discountForYou`, or `availableToTenant`, and no differences by role/permission, Accept-Language, or other variants. If the endpoint alters semantics by credential, never use this public policy.

## 5. Cookie and Set-Cookie: An Easily Overlooked Risk

Unlike `Authorization`, the presence of:

```http
Cookie: SESSION=<session_id>
```

**does not automatically forbid shared HTTP caches from storing/reusing responses** with the same special protection as Authorization. Browsers attach cookies to GETs; the origin returns session-specific content, yet the CDN has no idea the response is private without explicit policies.

Anti-pattern example:

```http
GET /api/v1/dashboard HTTP/1.1
Host: api.example.com
Cookie: SESSION=<session_A>
```

```http
HTTP/1.1 200 OK
Content-Type: text/html
Cache-Control: public, max-age=600

<h1>Xin chào Alice</h1>
```

If a shared cache treats the same URI as one representation, Bob can see Alice's page. Personal API/HTML routes must declare `Cache-Control: no-store` or a verified private policy—never advertise `public`.

### 5.1. Does Set-Cookie Guarantee No Caching?

**No.** `Set-Cookie` in a response also **does not automatically forbid all HTTP caches from storing** under the standard. Some CDNs have vendor defaults skipping cache when `Set-Cookie` is seen, yet that is product or configuration behavior, not a reliable invariant.

Therefore:

- Never protect account pages by assuming "the response has Set-Cookie so the CDN will skip it".
- Do not assume a cookie-bearing response is always private: static assets or public catalogs can still be identical for everyone; design policies by **response content**, not solely by header presence.
- Session cookies should carry `Secure`, `HttpOnly`, and `SameSite` suited to the architecture; these are **session/CSRF** controls, not substitutes for cache partitioning.
- Never place session IDs, access tokens, or refresh tokens in URIs, ETags, logs, or public cache keys.

### 5.2. Is `Vary: Cookie` Enough?

`Vary` tells caches which request headers affect the representation:

```http
Vary: Accept-Language
```

or:

```http
Vary: Cookie
```

Yet `Vary: Cookie` **should not be the sole protection for private content**:

1. Cookies often contain high-entropy, volatile values, causing cache key cardinality explosion and low hit rates.
2. CDNs may strip/normalize Cookies or ignore Vary depending on config; test in reality.
3. Cookies rotate, clear, or get reused per session; if application layers have separate caches, Vary has no effect on them.
4. A shared cache still holds copies of sensitive data, enlarging blast radius and access exposure.

For user data, **`Cache-Control: no-store` is the more verifiable default**. Choose complex private/partitioned caching only when gains are measured and threat models/tests prove isolation.

## 6. Cache Keys and Vary: Data Partitioning Boundaries

Cache keys distinguish representations. Standard HTTP caches differentiate by URI and method per rules; variants can involve `Vary`. CDNs and application caches also provide system-configured keying mechanisms.

For multi-tenant data, a cache key like:

```text
GET:/api/v1/orders?status=PAID
```

is **insufficient** when responses are authorized per tenant A/B. Application caches must isolate by verified context, e.g., an internal key:

```text
orders:v3:tenant-A:actor-42:permission-set-hash:status-PAID:cursor-first:limit-20
```

This illustrates an **internal key**—never put raw user IDs/permissions/tokens into URLs or logs. Keys must derive from **backend-verified tenant/actor/rights**, never trusting client-supplied `tenantId`. Even per-actor keys fall short if permissions change between calls: add invalidation, low TTL, policy versions, or access checks at read time.

### 6.1. Components Frequently Omitted from Keys

| Information Affecting Representation | Example | What Happens If Omitted? |
|---|---|---|
| Tenant and data scope | Tenant A vs. Tenant B | Cross-customer order leaks. |
| Identity or permission set | Admin sees more fields than Viewer | Viewer receives Admin-only fields. |
| Query/filter/sort | `status=PAID` vs. `status=CANCELLED` | Returns wrong result set. |
| Pagination/cursor | First page vs. next page | Duplicate or missing records. |
| Projection | `fields=id,total` vs. including `customerEmail` | Leaks role-restricted fields. |
| Language/format | `Accept-Language`, `Accept` | Wrong representation or broken cache validation. |
| Schema/logic version | API v1 and v2 | Clients get wrong format or old policy. |
| Permission changes | User leaves tenant or loses role | Cached copy stays fresh yet is no longer authorized. |

In many systems, packing all these dimensions into a shared CDN key is too complex and error-prone. **The simpler, safer solution is bypassing shared caches for private data**, and if application caching is genuinely needed, designing/testing it specifically in the backend.

### 6.2. Is `Vary: Authorization` a Shield?

Adding `Vary: Authorization` can signal caches supporting the standard to differentiate by header, yet:

- It does not override the rule **never share personal responses**; never use it to justify `Cache-Control: public` on `/me`.
- Many CDNs apply custom cache key rules; verify whether the cache stores/reuses by Authorization at all.
- Tokens have high entropy and rotate over time, hurting cache efficiency; never log or expose token values to debug keys.
- It does not address cookies, permission changes, tenant switching, or application caches.

Hence, never adopt "`public + Vary: Authorization`" as a generic security recipe.

## 7. Choosing Cache Policies by Resource Type

| Endpoint | Data | Recommended Starting Policy | Reason |
|---|---|---|---|
| `GET /public/categories` | Genuinely public categories | `public, max-age=120` or equivalent CDN policy | Shareable when representation is identical. |
| `GET /assets/app.8f3c2.js` | Static file with content-hashed name | `public, max-age=31536000, immutable` | New URL on content change; needs proper rollout process. |
| `GET /api/v1/me` | User profile | **`no-store`** | Contains private identity and permissions. |
| `GET /api/v1/orders` | Orders per user/tenant | **`no-store`** by default | Data and permissions can change; pagination/cursors are sensitive. |
| `GET /api/v1/invoices/{id}` | Personal invoice | **`no-store`** | Keep out of shared HTTP caches and limit local storage. |
| `GET /api/v1/user-preferences` | Low-sensitivity personal preferences | `private, max-age=30` **if** evaluated | Permits short-term private caching; handle account switch/revocation. |
| `GET /api/v1/tenant-pricing` | Tenant contract pricing | **`no-store`** by default | Risk of leaking prices/deals across tenants; likely unshareable. |
| `POST /api/v1/orders` | Order creation | Never use shared response caching for idempotency | Transaction-bound response; use Idempotency-Key for retries where suitable. |
| `GET /api/v1/auth/session` | Session status | **`no-store`** | Changes rapidly on login/logout/refresh. |
| `401/403` on authenticated APIs | Errors reflecting identity/permission state | **`no-store`** | Prevent wrong reuse or leaking permission reasons to other requests. |

Durations in the table are **design-learning assumptions**, not universal service defaults. Decisions depend on sensitivity, volatility, tolerable staleness, permissions, CDNs, and compliance requirements.

### 7.1. When to Use ETag/304 for Private Data?

ETags let clients check whether a representation has changed. However, **HTTP conditional requests do not check permissions automatically**. To use revalidation on personal data permitted in private caches, the server must authenticate/authorize the current request and pick the context-right representation **before** evaluating `If-None-Match`.

Example for a **private cache** allowed to store low-sensitivity data:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "prefs-u42-v8"
Vary: Accept-Language
Content-Type: application/json

{"theme":"dark"}
```

Later, the client revalidates:

```http
GET /api/v1/user-preferences HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
If-None-Match: "prefs-u42-v8"
```

If **that exact current actor** still holds permission and the representation is unchanged, the server can return:

```http
HTTP/1.1 304 Not Modified
Cache-Control: private, no-cache
ETag: "prefs-u42-v8"
Vary: Accept-Language
```

`304` **contains no representation body**. If Bob sends Alice's ETag, the origin must never confirm Alice's representation to Bob. Check actor and resource-accurate versions; never emit a shared ETag for `/me` across users whose bodies differ.

If the response is genuinely sensitive, **`no-store` is often better** even when ETag would save bandwidth.

## 8. Cross-Tenant Caching in Redis and Spring `@Cacheable`

HTTP caching is only part of the picture. A common bug happens in the Java layer:

```java
// ANTI-PATTERN: orderId might not be globally unique;
// per-actor permissions are also skipped on cache hits.
@Cacheable(cacheNames = "orders", key = "#orderId")
public OrderDto findOrder(String orderId) {
    return repository.findById(orderId).orElseThrow();
}
```

Suppose order IDs are tenant-scoped and both tenants A and B have `ORD-100`. User A calls first, populating the cache with A's copy. User B calls next and gets A's copy because the key only includes `orderId`. Even with global UUIDs, a cache hit can **bypass resource-level authorization** if the cache short-circuits the read path.

### 8.1. Separating Permission Checks from Cacheable Data

Safer design:

1. Authenticate actor and tenant via verified backend context.
2. Check permissions on resource/tenant on every call at the right boundary.
3. Cache only **clearly scoped data** whose key includes tenant + resource + key version.
4. Bound TTLs and invalidate caches when data/permissions change.
5. Never cache privileged DTOs and return them directly to lower-privilege actors; cache controlled internal records and build permission-filtered representations afterward.

Illustrative layered pattern:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {
    private final OrderAuthorization authorization;
    private final OrderDataCache dataCache;
    private final TenantContext tenantContext;

    public OrderQueryService(
            OrderAuthorization authorization,
            OrderDataCache dataCache,
            TenantContext tenantContext) {
        this.authorization = authorization;
        this.dataCache = dataCache;
        this.tenantContext = tenantContext;
    }

    public OrderDto getOrder(UUID orderId) {
        UUID tenantId = tenantContext.requireVerifiedTenantId();
        // Check permissions before retrieving/serving data representation.
        authorization.requireReadAccess(tenantId, orderId);
        OrderRecord record = dataCache.findTenantOrder(tenantId, orderId);
        return OrderDto.fromAuthorizedRecord(record);
    }
}
```

`OrderAuthorization`, `OrderDataCache`, `TenantContext`, `OrderDto`, and `OrderRecord` are **application abstractions** you implement, not built-in Spring classes. Ensure `requireReadAccess` uses sufficiently fresh permission data; if permission checks themselves are cached, establish revocation policies and test permission validity.

At the storage layer:

```java
import java.util.UUID;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Component;

@Component
public class OrderDataCache {
    private final OrderRepository repository;

    public OrderDataCache(OrderRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "tenant-order-data",
               key = "#tenantId.toString() + ':' + #orderId.toString()")
    public OrderRecord findTenantOrder(UUID tenantId, UUID orderId) {
        return repository.findByTenantIdAndId(tenantId, orderId)
            .orElseThrow(OrderNotFoundException::new);
    }
}
```

**Important:** this example is still insufficient if `OrderRecord` contains fields that someone within the same tenant must not see. In that case, cache neutral data inside a trusted boundary and **filter fields and enforce per-actor permissions** before returning, or skip caching. Never build keys from client-submitted tenants.

### 8.2. Spring Cache Is Not HTTP Cache-Control

`@Cacheable` controls an in-application cache (via CacheManager); **it does not set HTTP response headers**. Conversely, `Cache-Control: no-store` on a controller does not evict or block `@Cacheable`, Redis, in-memory caches, or retained data copies.

Both mechanisms require separate policies. Especially on tenant switches, membership revocations, or role changes, you may need to invalidate **permission caches**, **data caches**, **session stores**, and **HTTP response caches** wherever applicable.

## 9. Spring Boot: Returning Proper Cache-Control from Controllers

In Spring Boot 3/Spring MVC REST APIs, set `Cache-Control: no-store` explicitly on private responses:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1")
public class ProfileController {
    private final ProfileService profiles;

    public ProfileController(ProfileService profiles) {
        this.profiles = profiles;
    }

    @GetMapping("/me")
    public ResponseEntity<ProfileDto> me(Authentication authentication) {
        // Authentication must be verified by security filters.
        ProfileDto profile = profiles.findForAuthenticatedUser(authentication);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(profile);
    }
}
```

Spring Security adds some default headers depending on config/version, yet **never rely on defaults without testing**. Ensure `/me` allows only valid actors, `ProfileService` verifies resource permissions, and the real response at the gateway/CDN keeps `no-store`.

### 9.1. Public Data Suitable for Short-Term Caching

```java
import java.util.concurrent.TimeUnit;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PublicCatalogController {
    private final CatalogService catalog;

    public PublicCatalogController(CatalogService catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/api/v1/public/categories")
    public ResponseEntity<CategoriesDto> categories() {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.maxAge(120, TimeUnit.SECONDS).cachePublic())
            .body(catalog.publicCategories());
    }
}
```

Use only when data is **genuinely public and identical for everyone**. If a later release adds `discountForCurrentUser` to the DTO, update cache policies, tests, and CDN config immediately—do not just edit the controller.

### 9.2. Consistent Handling of 401/403 and Errors

When a session/token is invalid, protected APIs usually return `401 Unauthorized` with an appropriate `WWW-Authenticate`; valid tokens lacking permissions return `403 Forbidden`. For identity/permission-related responses, consider `Cache-Control: no-store`:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/authentication",
  "title": "Authentication required",
  "status": 401
}
```

`@RestControllerAdvice` does not automatically catch every error in the Spring Security filter chain. Configure appropriate `AuthenticationEntryPoint` and `AccessDeniedHandler` beans when customizing headers/error bodies; never drop Bearer challenges when customizing Problem Details.

### 9.3. Cookie-Based BFFs and CSRF

If a web app uses a Backend-for-Frontend managing session cookies, ensure:

- Session cookies carry `Secure`, `HttpOnly`, and `SameSite` appropriately; audit cookie scope/path/domain.
- CSRF protection is active since browsers attach cookies automatically on state-changing requests.
- Responses containing profiles, carts, or identities carry private cache policies, typically `no-store`.
- CORS and `Access-Control-Allow-Credentials` are configured strictly for trusted origins where needed; CORS does not replace auth.
- On logout/tenant switch, revoke sessions/refresh tokens per policy and clear app caches/state that could show stale data.

**Cookie flags, CSRF, CORS, and caching are distinct mechanisms.** An app with `HttpOnly` cookies can still leak content via a shared cache if responses are cached improperly.

## 10. CDN and Reverse Proxy: Verifying Actual Configuration

At the CDN layer, answer concretely:

1. **Which routes are cached?** Only static/public GETs, or a wildcard rule covering `/api/*`?
2. **Does the CDN obey origin Cache-Control?** Are there "cache everything", "ignore origin headers", or forced TTL rules?
3. **Are Cookies forwarded to origin or stripped?** Stripping cookies can make the server see anonymous requests; if the CDN caches an earlier response, data leaks.
4. **How is Authorization handled?** Is the token forwarded to origin? Does the cache bypass requests with credentials?
5. **What forms the cache key?** Method, URI, query parameters, headers, content negotiation; are any queries dropped that collapse distinct responses?
6. **Can responses carry Set-Cookie?** Does the CDN store/replay that header? Custom rules can override defaults.
7. **Is stale serving enabled?** `stale-while-revalidate`, `stale-if-error`, or vendor stale modes may suit public content yet require caution for permission-gated data.
8. **How does purge/invalidation work?** After edits/deletes, can all required variants be invalidated reliably?

### 10.1. "Deny by Default" Policy Pattern for Private APIs

| Path Group | Suggested CDN Policy |
|---|---|
| `/assets/*` with content-hashed filenames | Long-term cache, immutable when appropriate. |
| `/api/v1/public/*` audited for public content | Caching allowed with tested TTL, Vary, and invalidation. |
| `/api/v1/me`, `/api/v1/orders/*`, `/api/v1/tenants/*` | **Bypass shared cache**; origin emits `no-store`. |
| `/auth/*`, `/login`, `/logout`, `/callback` | Never cache private responses; never log tokens/authorization codes unnecessarily. |
| Unclassified routes | Never force cache; review before enabling shared caching. |

The policies in this table are **logical patterns**, not config syntax for any specific provider. Each CDN has different precedence across cache rules, origin headers, and security rules; **test live HTTP requests through the actual CDN**.

### 10.2. Test Cache Hits, Not Just Headers

An origin emitting `Cache-Control: no-store` is insufficient if the edge is misconfigured and rewrites outbound headers. Tests must:

- Call as A through the CDN, then as B on the same URL and inspect the body.
- Observe diagnostic headers like `Age` or vendor HIT/MISS signals if present; never fabricate meaning for values.
- Inspect response headers at both origin and edge, especially when proxies rewrite headers.
- Test URLs with varying queries, cookies, tokens, logout/relogin, and role changes.
- Test a CDN that already held stale entries before deploying fixes to confirm proper purging/expiry.

Never publish real tokens or cookies in logs/traces or test evidence captures.

## 11. Switching Users, Logout, and Permission Revocation

Suppose Alice visits a page and caches store `/api/v1/me`. Alice logs out; Bob logs in **on the same browser profile**. Even without CDN bugs, the app could display Alice's data from:

- Unreset SPA state.
- Local storage/IndexedDB or service worker Cache Storage.
- Browser private HTTP caches permitted to store per policy.
- Client SDK/in-memory caches using static keys like `profile`.

Therefore, account-switching flows must **clear or partition all identity-bound state**, not merely send a logout request. For private HTTP caches holding responses, evaluate auth-aware revalidation, TTLs, and browser-supported cleanup features. Some environments offer `Clear-Site-Data`, though browser support and impact vary; never treat it as the sole solution.

### 11.1. Permissions Changing While a Response Remains Fresh

Suppose a user loses report-reading permission at 10:00 while their private cache retains a `max-age=600` entry from 09:59. At 10:05, the browser may reuse the fresh copy without contacting origin, **even though the token or membership was revoked**. If business rules require revocations to take immediate effect for data that must not persist, avoid policies allowing offline reuse like this.

Distinguish three goals:

- **Blocking new server access:** origin checks fresh permissions.
- **Preventing cached response reuse:** proper policy/TTL/invalidation/partitioning.
- **Handling copies received prior to revocation:** no HTTP header can guarantee deleting files or screenshots already saved by a user.

State realistic revocation limits and SLOs rather than promising "logout erases all previously seen data".

## 12. ETag, 304, and Intermediate Proxy Effects

ETag is a representation validator, not proof of authorization. Common mistakes:

- ETag computed solely from a shared version while Admin and Viewer responses expose different fields.
- Server evaluates `If-None-Match` before authenticating; a new actor gets `304` based on another actor's old entry.
- Shared cache serves responses by ETag across different credentials due to flawed key config.
- `304` responses omit proper cache policy headers, leaving stale cache metadata active.
- CDN transforms response content while leaving an ETag mismatched against the delivered representation.

### 12.1. Wrong Sequence vs. Right Sequence

**Architecturally wrong:**

```text
GET /me + If-None-Match
  → match shared ETag "profile-v8" before authenticating
  → 304 or cache HIT
  → browser reuses prior actor's representation
```

**Target-aligned:**

```text
GET /me + current credential
  → authenticate credential
  → check current permissions/tenant
  → determine representation authorized for actor
  → validate against that exact representation (if cacheable)
  → return 304 or 200 per conditions, zero data leak
```

`304 Not Modified` carries no body and is used by caches to update metadata on stored responses. For sensitive data, avoid conditional caching unless there is a clear benefit backed by permission tests.

## 13. Protecting Collections, Pagination, and Negative Caching

Cross-user leaks do not happen only on `/me`; collections easily leak data at scale.

For example:

```http
GET /api/v1/orders?status=PAID&cursor=abc&limit=20 HTTP/1.1
Authorization: Bearer <token_A>
```

A's response can differ from B's despite identical URIs. If an application cache keys by `status` without tenant/query context, result pages or `nextCursor` values can mix. Cursors must also bind to tenant, permissions, query fingerprint, and sort so B cannot replay A's cursor.

**Negative caching** also needs assessment: `404 Not Found` is cacheable under HTTP conditions, sometimes with heuristic freshness. If A lacks permission to view B's resource and gets a "concealing" 404 while B is allowed to view it, a broken shared cache could serve A's 404 to B. While not a data leak, this breaks functionality, and cache keys/statuses can create side channels revealing resource existence.

For permission-related `401/403/404`, generally prefer `no-store`; never treat errors as "just errors" safe to share. Test both **positive cases** (B views B's resource) and **negative cases** (A is denied), in both A→B and B→A orders.

### 13.1. Continuously Changing Pagination

Even with proper tenant-scoped keys, lists change as new orders arrive, statuses update, items soft-delete, or permissions shift:

- Caching page 1 without invalidation on new orders can omit records.
- Caching `totalCount` by global filter while filtering items by tenant can leak another tenant's data scale.
- Reusing cursors built from stale snapshots after permission changes can expose unauthorized items.
- Publish consistency guarantees explicitly: snapshot, eventual consistency, or point-in-time per request.

Never put sensitive aggregates like counts/facets into public caches even if items themselves are filtered.

## 14. Balancing Security, Performance, and Operations

Caching aims to cut latency, backend load, and cost, yet a data leak invalidates all those gains. Options ranked by risk:

| Option | Benefit | Risk / Cost |
|---|---|---|
| No HTTP caching for private data (`no-store`) | Easy to reason about, minimizes HTTP cache replay | More origin requests; still requires DB optimization and app cache audits. |
| Short-term private caching | Reduces browser round-trips within a session | Must handle user switches, revoked permissions, TTLs, and offline behavior. |
| Cache neutral backend data, filter permissions afterward | Offloads DB reads while keeping authorizer as gatekeeper | Needs invalidation design, key protection, and avoiding leaked out-of-scope fields. |
| Cache results by tenant/actor/scope | Boosts hit rates for repetitive workloads | High key cardinality, complex invalidation, and policy drift. |
| Public caching via CDN | Strong offload for shared content | Safe only when responses are user/tenant-independent and CDN is properly configured. |

A practical approach: **cache public data at the edge, enforce strict privacy at the origin**, and optimize private read paths using indexes/queries, batching, permission-aware read replicas, or carefully audited internal application caches. Never turn on CDN caching across all `GET /api/*` routes just for attractive hit ratios.

### 14.1. Metrics Worth Observing

- Cache hit/miss by public vs. private route class, never putting tokens in metric labels.
- Frequency of CDN cache HITs on private routes (target is generally **0** per bypass policy).
- Cache evictions and invalidations after permission changes or resource updates.
- GET p95 latency and origin load before/after enabling caching.
- Rate of anomalous authorization denials following cache hits.
- Cache entry age, stale responses, revalidation errors.
- Read amplification/DB load from bypassing shared caches and effectiveness of safe internal caches.

Never place user IDs, session IDs, access tokens, or raw PII-bearing queries into high-cardinality metric tags. Retain only redacted, access-controlled logs.

## 15. OpenAPI: Documenting Cache Contracts Instead of Letting Clients Guess

OpenAPI 3.1 does not automatically turn Cache-Control descriptions into enforced policies, yet it documents response headers and semantics.

```yaml
openapi: 3.1.0
info:
  title: Safe Caching API
  version: 1.0.0
paths:
  /api/v1/me:
    get:
      summary: Read the authenticated user's profile
      description: |
        Response depends on the current authenticated principal.
        The server disallows HTTP caching with Cache-Control: no-store.
      security:
        - bearerAuth: []
      responses:
        "200":
          description: Private profile
          headers:
            Cache-Control:
              description: Always no-store for this response
              schema:
                type: string
              example: no-store
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Profile"
        "401":
          description: Missing or invalid access token
          headers:
            WWW-Authenticate:
              schema:
                type: string
            Cache-Control:
              schema:
                type: string
              example: no-store
        "403":
          description: Access denied
          headers:
            Cache-Control:
              schema:
                type: string
              example: no-store
  /api/v1/public/categories:
    get:
      summary: Read a public, user-independent category list
      responses:
        "200":
          description: Cacheable public category representation
          headers:
            Cache-Control:
              schema:
                type: string
              example: "public, max-age=120"
          content:
            application/json:
              schema:
                type: object
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Profile:
      type: object
      properties:
        id:
          type: string
        displayName:
          type: string
        tenantId:
          type: string
```

A specification is only a **contract**; verify actual responses from Spring and through the CDN. If using cookie sessions instead of Bearer, document security schemes and auth flows accordingly. Include `304`, ETag, and Vary only if the API truly supports conditional GET—never advertise unimplemented capabilities.

## 16. Cross-User and Cross-Tenant Leak Test Matrix

### 16.1. Preparing the Test Environment

Create two tenants **A** and **B** and two actors **Alice** (A) and **Bob** (B). Optionally add **Carol** in A as a Viewer while Alice is Admin to test role-based field leaks within one tenant. Fixtures must have clearly distinguishable data:

- Distinct names, emails, and tenants for Alice and Bob.
- Distinct order lists, counts, and reports per tenant.
- A document where Admin sees sensitive fields hidden from Viewer.
- A scenario switching tenants or revoking permissions mid-session.
- CDN/reverse proxy active along the test path like production, with direct origin calls available for comparison.

Before running tests, ensure only test accounts/synthetic data with proper permissions are used—never production customer data. Redact cookies/tokens and personal fields when archiving evidence.

### 16.2. Test Matrix

| Code | Scenario | Pass Criteria |
|---|---|---|
| **PRIV-01** | Alice calls `GET /me` twice | Shows Alice's profile accurately; `no-store` header; shared cache serves no private entry of Alice's. |
| **PRIV-02** | Alice calls `/me`, immediately followed by Bob on **same URI** | Bob sees only Bob, never Alice's fields/ETag. |
| **PRIV-03** | Bob calls first, Alice calls second | Alice sees only Alice; test both cache warm-up orders. |
| **PRIV-04** | Alice logs out, Bob logs in on same browser | UI, SDK caches, service workers, and private HTTP cache never show Alice's data to Bob. |
| **PRIV-05** | User's membership/role is revoked | Never reuses responses or fields user lost access to; meets revocation SLO. |
| **COOKIE-01** | Two distinct session cookies call `/dashboard` | Never serves wrong HTML/JSON from CDN. |
| **COOKIE-02** | Response carries `Set-Cookie` and personal content | Not shared-cached due to accidental freshness or vendor defaults. |
| **AUTH-01** | Two distinct Bearer tokens call `/orders` | Never shares body, pagination, counts, or validators across users. |
| **AUTH-02** | Invalid token hits protected route after a public cache HIT | 401 + Bearer challenge; authentication never bypassed via broken cache. |
| **TEN-01** | Tenants A, B share path/query `/orders?status=PAID` | Never mixes items, counts, or cursors; origin and cache stay isolated. |
| **ROLE-01** | Admin and Viewer in same tenant GET sensitive fields | Viewer never receives Admin's cached body. |
| **NEG-01** | A receives 404 reading B's resource; B reads that same URI | B succeeds if authorized; A's cached 404 never breaks B. |
| **ETAG-01** | Send Alice's `If-None-Match` as Bob | Never returns 304 confirming Alice's private representation. |
| **ETAG-02** | Revoke permissions then send old ETag | Denied per policy; never confirms 304 against unauthorized copy. |
| **PUBLIC-01** | `/public/categories` with and without token | Responses truly identical; public cache leaks no personalization. |
| **PUBLIC-02** | Public categories updated | TTL/ETag/invalidation updates data per contract. |
| **CDN-01** | Origin emits `no-store`, traffic traverses CDN | Edge does not force cache; headers and HIT/MISS match config. |
| **CDN-02** | Fix cache rule and purge old entries | No longer serves previously mis-cached personal responses. |
| **APP-01** | Redis caches identical order ID across two tenants | Partitioned keys or policy prevent A/B leaks. |
| **APP-02** | Spring `@Cacheable` after role change | Does not bypass authorization; permissions checked freshly. |
| **PAGE-01** | Two actors send out-of-scope cursor | Cursor rejected; never leaks another tenant's page. |
| **ERR-01** | 401/403/404 across different actors | Never leaks data or cross-caches permission errors. |

Do not assert status `200` alone. Compare fixture contents, permissions, response headers, CDN cache status **when provider-verified**, and post-logout app state. An `Age: 0` or `X-Cache` header does not prove leak-free caching without cross-actor testing.

### 16.3. MockMvc: Checking Origin Response Headers

With `spring-security-test`, testing a `/me` controller:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ProfileCachingContractTest {
    @Autowired MockMvc mvc;

    @Test
    void authenticatedProfileIsNotHttpCacheable() throws Exception {
        mvc.perform(get("/api/v1/me")
                .with(jwt().jwt(jwt -> jwt.subject("alice"))
                    .authorities(new SimpleGrantedAuthority("SCOPE_profile:read"))))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL, containsString("no-store")));
    }

    @Test
    void unauthenticatedProfileRequestIsRejected() throws Exception {
        mvc.perform(get("/api/v1/me"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, containsString("Bearer")));
    }
}
```

This sample assumes the security filter requires `SCOPE_profile:read` and `ProfileService` supports the fixture user. `jwt()` in MockMvc **does not verify production JWT signatures**; add tests with real decoders/tokens, tenant checks, and the CDN path. Origin header tests **do not replace** real edge cache tests.

### 16.4. Testing with curl and Two Distinct Sessions

```bash
# Illustrative example: use two legitimately issued test tokens.
curl -i -H "Authorization: Bearer <token_alice>" \
  https://api.example.com/api/v1/me

curl -i -H "Authorization: Bearer <token_bob>" \
  https://api.example.com/api/v1/me

# Public route may return ETag or public Cache-Control.
curl -i https://api.example.com/api/v1/public/categories
```

**Never** paste real tokens into docs, shell history, issue trackers, or public logs. In automated scripts, manage test tokens through secret stores and redaction.

## 17. Design Exercise: Controlling Caching for a SaaS REST API

### Problem Statement

A multi-tenant sales management system uses Spring Boot, Redis, and a CDN. Endpoints:

1. `GET /api/v1/public/categories` returns public categories.
2. `GET /api/v1/me` returns id, email, avatar, and permissions.
3. `GET /api/v1/orders?status=PAID` returns tenant orders using Bearer tokens.
4. `GET /app/dashboard` uses session cookies and returns HTML with the user's name.
5. `GET /api/v1/reports/{id}` returns reports authorized by owner.

Current configuration:

- CDN caches every GET request for 5 minutes, cache key uses path and query, and strips Cookie from cache key.
- Spring controller sets `Cache-Control: public, max-age=300` on all GETs.
- Redis stores orders under key `order:{orderId}`.
- `/me` returns an identical `ETag: "profile-v1"` for everyone.
- On logout, the SPA clears only the access token without clearing Cache Storage or in-memory state.

**Practical tasks:**

1. Identify every path capable of leaking data across actors/tenants, including cases with Authorization and session cookies.
2. Build a per-endpoint policy table: shared cache, private cache, or no-store; explain `public`, `private`, `no-cache`, and `no-store`.
3. Redesign CDN cache rules, Cookie/Authorization handling, and a policy against caching unclassified routes.
4. Redesign Redis keys or the cache layer so order permission checks are never bypassed.
5. Propose logout/tenant-switch, permission revocation, and document edit/delete invalidation workflows.
6. Design a test matrix covering A→B, B→A, Admin→Viewer, distinct cookies, ETag/304, negative caching, and CDN HITs.
7. Document OpenAPI headers and write one MockMvc test verifying `Cache-Control: no-store`.

### Analysis Guide

A sound solution:

- Shared-caches **only** public categories verified to contain zero personalization, with TTL and invalidation.
- `/me`, `/orders`, `/dashboard`, and `/reports` all **bypass the shared cache**, with origin returning `Cache-Control: no-store` for private responses.
- Redis uses trusted tenant/resource keys and checks permissions independently before returning; never serves any actor via raw `orderId`.
- ETag must uniquely reflect the authorized representation, and `If-None-Match` must run **after authentication/authorization**; `/me` can drop ETag if using `no-store`.
- Logout/tenant switches clear state/Cache Storage/SDK caches and revoke sessions per contract.
- Tests execute through the real CDN or equivalent environment, not MockMvc alone.

Trade-off: bypassing shared caches raises origin load while cutting tenant leak risks. Offset it via indexing, optimized read paths, and backend application caches built with strict permission boundaries—never trade safety for cache hit ratio.

## 18. Anti-Patterns and Pre-Release Checklist

### 18.1. Anti-Patterns to Avoid

1. **Defaulting all GETs to public-cache:** GET is only a read method; it does not prove responses are identical for all callers.
2. **Thinking Authorization always forbids caching:** HTTP defines exceptions, and CDNs/app caches can be configured differently.
3. **Thinking Cookie/Set-Cookie means never cached:** missing response policies can still cause improper sharing.
4. **Using `no-cache` as `no-store`:** caches are still allowed to store and revalidate.
5. **Relying solely on `Vary: Cookie` or `Vary: Authorization` for security:** overlooks CDN key overrides, permission changes, and non-HTTP caches.
6. **Adding tenant to Redis keys while skipping the authorizer:** users in the same tenant with different roles can still view unauthorized data.
7. **Returning 304 before checking permissions:** a shared validator can falsely confirm a cached representation.
8. **Clearing only the access token on logout:** state, service workers, and SDK caches can retain the prior user's data.
9. **Publicly caching concealing 404 errors:** causes authorized users to get the denied user's cached 404.
10. **Ignoring pagination/counts/fields:** metadata or cached cursors can leak another tenant's data.
11. **Inspecting headers only at the origin:** CDNs can still force caching or override headers.
12. **Treating `no-store` as universal secure deletion everywhere:** fails to clear app caches, files, logs, backups, or downloads.

### 18.2. Technical Checklist

- [ ] Responses classified as **public / private / sensitive** across the real path of every cache.
- [ ] Key personal/tenant endpoints emit `Cache-Control: no-store` and bypass shared CDN caches.
- [ ] `public` or `s-maxage` used only when representations are genuinely shareable; requests with Authorization audited closely.
- [ ] Never assumes Cookie or Set-Cookie automatically makes responses uncacheable.
- [ ] `private`, `no-cache`, and `no-store` are properly understood and tested by use case.
- [ ] Backend cache keys include tenant/actor/permission/query context where needed, **never trusting unverified client inputs**.
- [ ] Permissions checked before serving from app caches; membership/role revocations have clear invalidation and SLOs.
- [ ] ETag/304, Vary, and conditional requests apply only to authenticated/authorized representations.
- [ ] Logout/user/tenant switches clean up relevant client state and caches; never promises wiping already-downloaded copies.
- [ ] CDN cache rules, header forwarding, cache keys, TTLs, stale behavior, and purges tested at the edge.
- [ ] Collections, pagination, counts/facets, 401/403/404, and downloadable reports tested against cross-user caching.
- [ ] OpenAPI documents headers, security, and cache policies matching actual implementation.
- [ ] Tested A→B, B→A, Admin→Viewer, cookies/Bearer, permission changes, ETags, cache HIT/MISS; evidence stripped of secrets.
- [ ] Metrics and logs scoped by route/permission case, never putting raw tokens/sessions/PII in cache keys or labels.

## 19. Standards and Reference Documents

- **RFC 9111 — HTTP Caching:** `Cache-Control`, how shared caches treat requests with `Authorization`, `private`/`no-store`/`no-cache`/`public` rules, Vary, heuristic freshness, and validation. https://www.rfc-editor.org/rfc/rfc9111.html
- **RFC 9110 — HTTP Semantics:** GET/HEAD, response status codes, `ETag`, `If-None-Match`, and `304 Not Modified`. https://www.rfc-editor.org/rfc/rfc9110.html
- **RFC 6265 / RFC 6265bis (depending on implementation version):** HTTP cookies, sessions, and cookie attributes; check current provider/browser docs. https://www.rfc-editor.org/rfc/rfc6265.html
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `Authorization: Bearer` usage and error challenges. https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 9457 — Problem Details for HTTP APIs:** `application/problem+json` error contracts. https://www.rfc-editor.org/rfc/rfc9457.html
- **OpenAPI Specification 3.1:** documenting security, response headers, and representations. https://spec.openapis.org/oas/v3.1.0
- **Spring Framework / Spring Security / Spring Cache:** separating HTTP Cache-Control, security filters, and application caches in Java implementations.

**Key takeaway:** HTTP caches do not automatically understand users or tenants. `Authorization` receives special protection in the caching standard yet allows exceptions; cookies and `Set-Cookie` do not automatically block shared caching. `no-cache` is not `no-store`, while `private` forbids only shared cache storage—not browser storage. For private data, **set explicit policies, check permissions at the right boundary, bypass shared caches, partition app caches by trusted context, and test A→B/B→A scenarios through the real CDN**.
