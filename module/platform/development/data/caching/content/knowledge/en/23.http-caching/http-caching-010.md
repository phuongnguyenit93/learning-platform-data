# Caching Authenticated Responses and Personal Data

> **Module:** DATA_CACHING · **Chapter:** HTTP Caching

An online learning platform uses Spring Boot to serve `GET /api/me/dashboard`. The response contains the learner's name, progress, purchased courses, and access permissions. To cut latency, the team adds `Cache-Control: public, max-age=300`, just as they did for the public course catalog. Behind a reverse proxy/CDN, that choice can cause **an account-bound response to be stored in a shared cache**. If cache keys or partitioning rules fail, another user risks receiving the prior account's content.

The issue goes beyond "using a shorter TTL." For personal data and access-controlled content, you must answer **who may see the response**, **which caches may hold it**, **which checks must run before every serve**, and **what happens on logout, account switch, or permission revocation**.

A safe starting policy for APIs containing sensitive data is:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"displayName":"Learner A","enrolledCourses":[735]}
~~~

`no-store` instructs compliant HTTP caches not to store the response; `private` explicitly states the response is not for shared caches. Combining both makes intent unmistakable, though `no-store` is the stronger restriction against storage. **Headers are one defensive layer—they never replace authentication, authorization, key isolation, or controlling copies outside HTTP caches.**

In the **DATA_CACHING** module, the goal is designing caches to reduce latency and source load while preserving correctness, freshness, and capacity via TTLs, invalidation, distributed caching, Caffeine, Redis, and Spring Cache. This lesson focuses on **HTTP response caching alongside `Authorization`/`Cookie` and personal data**, preventing leaks across browsers/proxies/CDNs, deciding when private browser caching is acceptable, revalidating with `ETag`/`304`, integrating Spring, and building security test suites.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **browser/private caches**, **shared caches** like proxies/CDNs, and backend data caches like Caffeine/Redis.
2. Accurately explain `private`, `no-store`, `no-cache`, `public`, `max-age`, `s-maxage`, and `must-revalidate`.
3. Understand why requests using `Authorization` and requests authenticated via `Cookie` carry **different shared-caching risks**.
4. Choose HTTP caching policies for public resources, personal dashboards, tenant reports, sensitive data, `401`/`403` errors, and access-controlled downloads.
5. Explain why `Vary: Cookie` or `Vary: Authorization` **cannot** substitute for `private`/`no-store` and authorization checks.
6. Use conditional requests (`If-None-Match`, `ETag`, `304 Not Modified`) while verifying permissions **before** honoring validators.
7. Configure Spring MVC/Spring Security and CDNs/reverse proxies so personalized responses are never mis-cached.
8. Design safe logout, session rotation, permission revocation, Redis/Caffeine invalidation, and Service Worker caching.
9. Test multiple accounts/tenants, permission changes, error response headers, CDN cache keys, and effectiveness/cost.

## 2. Threat Model: Where Do Response Copies Live?

~~~mermaid
flowchart LR
    UserA["User A / Browser A"] --> Browser["Browser HTTP cache"]
    Browser --> SW["Service Worker / Cache Storage (if any)"]
    SW --> CDN["CDN / shared reverse proxy"]
    CDN --> App["Spring Boot API"]
    App --> L1["Caffeine L1"]
    L1 --> L2["Redis L2"]
    L2 --> DB["Database"]
    UserB["User B / Browser B"] --> CDN
~~~

A response can exist as **multiple kinds of copies**, governed by different contracts:

| Storage location | Who can be served from it? | Governed by HTTP `Cache-Control`? | Key risks |
| --- | --- | --- | --- |
| Browser HTTP cache | One browser profile/context | **Yes**, if cache is compliant | Shared device/profile users, stale data post-logout |
| Forward proxy/reverse proxy | Multiple users | **Yes**, depending on config and compliance | Cross-user/tenant data leaks |
| CDN edge cache | Multiple users/regions | **Yes**, though provider rules can override | Wrong cache keys, overridden origin directives |
| Service Worker Cache Storage | Controlled by app JavaScript | **Does not automatically enforce all HTTP cache semantics** on manual puts | App code caching sensitive responses |
| Caffeine L1 | Application JVM | No | Keys missing user/tenant, skipped auth on hits |
| Redis L2 | API instances | No | Shared keys, serializer/versioning, invalidation |
| Browser `localStorage`/IndexedDB | Origin/browser profile | **No** | Tokens/PII persisting outside HTTP cache |

**`Cache-Control` directives control compliant HTTP cache behavior.** They do not prevent a user from saving a file explicitly, do not wipe `localStorage`, do not encrypt data in transit, and do not stop malicious programs from recording received bytes.

### 2.1. Two Questions to Separate

1. **May the response be stored?** Browser/private caches and shared caches have different permissions.
2. **May the response be reused for this request?** Even when holding an entry, caches must still check freshness, `Vary`, validators, and reuse conditions; the application must enforce authorization.

A response may be storable yet **unusable without verification**, e.g., `Cache-Control: private, no-cache`.

### 2.2. Caching Never Relaxes Security Requirements

Never use "the response is already in the CDN" to skip verifying whether the caller may view that course or tenant. If a protected response is shared, permission checks **must execute before every serve**, not only when origin first computes the response.

## 3. How Do Shared Caches Differ from Private Caches?

Under HTTP, a **private cache** serves a **single user agent/user**, typically a browser. A **shared cache** can serve multiple users, such as a proxy or CDN.

~~~text
Browser A -- GET /api/me --> CDN --> Spring
Browser B -- GET /api/me --> CDN --> Spring
~~~

If the CDN keys **only by URL path**, both requests hit the same `/api/me` key. That is catastrophic if the CDN was configured to store User A's response.

### 3.1. Does HTTPS Solve Accidental Caching?

No. TLS protects bytes in transit between endpoints, yet an authorized TLS-terminating CDN/reverse proxy sees the plaintext response and can cache it per policy. "The endpoint uses HTTPS" **is never a reason to set `public` on personal data**.

### 3.2. Even Standards-Compliant Shared Caches Need Correct Configuration

The HTTP caching spec constrains storage and reuse. Real deployments also include:

- CDN rules overriding origin `Cache-Control`.
- Framework response-caching middleware choosing its own keys/expirations.
- Reverse proxies with incomplete bypass rules.
- Edge functions or app-level caches not behaving like standard HTTP caches.

You cannot prove safety from a single header if infrastructure alters behavior. Run **integration tests across a production-like CDN/proxy path**, not just localhost calls.

## 4. Essential Cache-Control Directives

### 4.1. private

~~~http
Cache-Control: private, max-age=30
~~~

`private` states the response **must not be stored by shared caches** per HTTP semantics; private/browser caches may store it if other conditions permit. This is **storage isolation**, not "response encryption" or "automatic user identification."

A browser profile shared by multiple people can still retain data if login/logout/account-switching flows are sloppy. For highly sensitive data, prefer `no-store`.

### 4.2. no-store

~~~http
Cache-Control: no-store
~~~

`no-store` instructs compliant HTTP caches **not to store the request/response within the directive's scope**, making it the safe default for sensitive info or data gated by fresh permission checks.

Limitations to remember:

- Does not retroactively delete responses **already stored** under an earlier policy.
- Does not govern storage outside HTTP caches such as Service Worker `CacheStorage`, `localStorage`/IndexedDB, or screenshots.
- Does not replace authorization, tenant partitioning, encryption, or PII scrubbing from logs.

### 4.3. no-cache

~~~http
Cache-Control: private, no-cache
~~~

Misleadingly named: `no-cache` **does not mean do not store**. HTTP caches **may retain the response**, yet must **revalidate with origin** before reuse per HTTP semantics. If the server returns `304 Not Modified` after checking permissions, the client can reuse its stored body from private cache.

**Therefore `private, no-cache` and `private, no-store` are not equivalent.** Pick `no-cache` when business accepts local browser storage with conditional revalidation; pick `no-store` when no copy may persist.

### 4.4. public

~~~http
Cache-Control: public, max-age=600
~~~

`public` signals the response **may be stored by shared caches** if other conditions hold. This directive is **dangerous** whenever responses depend on account, tenant, or permissions.

Never add `public` just to "speed up the CDN" without proving **every authorized user receives the exact same representation** and zero headers/bodies contain personal data. Watch out for redirects, errors, user-named HTML, and `Set-Cookie`.

### 4.5. max-age and s-maxage

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

- `max-age` sets relative freshness lifetime for caches in general, subject to other rules.
- `s-maxage` sets freshness lifetime dedicated to **shared caches**, overriding `max-age` there and also affecting requests carrying `Authorization`.
- Neither **verifies permissions** nor evicts entries when permissions change.

For genuinely public content, these values make sense. For protected/personalized content, `s-maxage` is not "safer caching"—it can **enable shared reuse** lacking proper partitioning and authorization.

### 4.6. must-revalidate

`must-revalidate` requires caches not to serve stale responses without successful revalidation per directive semantics. It **does not mean do not store**, and crucially: in modern HTTP caching semantics, `must-revalidate` is one of the directives that can allow a shared cache to reuse a response to an `Authorization` request under defined conditions.

**Never add `must-revalidate` thinking it bans shared caching of personal data.** To ban shared storage, use `private`/`no-store` appropriately, not `must-revalidate` alone.

### 4.7. stale-while-revalidate and stale-if-error

Both extensions help **public content** tolerating staleness, yet are hazardous for revoked permissions, balances, real-time progress, or sensitive profiles. A cache serving stale copies during an origin outage prolongs exposure of invalidated data.

All stale choices must start from **business freshness/security SLOs**, never solely from lowering p99.

## 5. Cache-Control Selection Table by Response Type

| Response type | Suggested policy | Shared CDN cache? | Notes |
| --- | --- | --- | --- |
| Public CSS/JS, content-hash immutable | `public, max-age=31536000, immutable` | Yes | Filename/version changes when content changes |
| Public catalog, identical for all users | `public, max-age=60, s-maxage=120` | Yes, after verifying all variants | No profile/cookie data mixed in |
| Learner profile, personal dashboard | `private, no-store` | **No** | Safe default |
| Permissions, invoices, sensitive data | `private, no-store` | **No** | Enforce authorization on every request |
| Low-sensitivity preferences wanting browser revalidation | `private, no-cache` | **No** | Requires auth + proper `304` |
| Low-sensitivity personal page allowed 30s storage | `private, max-age=30, must-revalidate` | **No** | Only if policy allows 30s staleness |
| Member-only tenant resources | `private, no-store` default | No | Tenant ID in URL is insufficient protection |
| Personal report downloads | `private, no-store` | No | Proper content disposition and auth needed |
| Permission-linked `401`/`403`/`404` responses | `private, no-store` | No | Avoid leaking/blocking access after changes |
| Post-login / token-exchange redirects | `private, no-store` | No | `Location`, session/cookies may be sensitive |

These are **design guidelines**, not substitutes for legal or business requirements. Private browser caching may be selected for certain data once threat models, sessions, and revocation flows are verified.

### 5.1. "Authenticated" Does Not Always Mean "Personal Content"

A request carrying `Authorization` might fetch a **public logo image identical for everyone**. Split public resources onto endpoints **independent of login sessions**, omitting `Set-Cookie`/personalized headers, and public-cache them under an explicit contract.

Conversely, an endpoint **without an `Authorization` header** can still return personal responses via **session cookies**. Never conclude "no Bearer token means public."

## 6. The Authorization Header and Shared Caching

Example:

~~~http
GET /api/me/dashboard HTTP/1.1
Host: learn.example
Authorization: Bearer [redacted]
~~~

Under standard HTTP caching rules, **shared caches face special restrictions** when storing/reusing responses to requests carrying `Authorization`. They must not reuse the response for other requests unless the response carries a qualifying permitting directive. Influential directives include **`public`, `s-maxage`, and `must-revalidate`**.

### 6.1. Common Misconceptions

Mistake A: "Because `Authorization` is present, the CDN will **never** cache it." False whenever origin emits a directive permitting shared caching or the CDN has an override rule.

Mistake B: "Adding `must-revalidate` is more secure than `private`." False: `must-revalidate` governs stale reuse; it **does not forbid shared caching** and has standard-defined effects on `Authorization` responses.

Mistake C: "`Vary: Authorization` alone suffices." False: header partitioning does not replace shared-storage policies, authorization checks, or revocation requirements.

### 6.2. Safe Habits

- For personal APIs: `Cache-Control: private, no-store`.
- Never emit `public` or `s-maxage` on protected representations just to raise hits.
- Inspect real response headers **after** controllers, Spring Security, gateways, and CDNs.
- Test the same URL with **two identities**, using both cookies and Bearer tokens.

### 6.3. Gateways May Alter the Authorization Header

An API gateway might validate tokens and forward an internal identity header, stripping `Authorization` before origin. Any cache tier **downstream of header transformation** no longer sees `Authorization`. The rule restricting shared caches on `Authorization` requests cannot protect every topology; configure bypasses based on **actual authentication context** at every layer.

## 7. Cookie Authentication Is Even Easier to Misconfigure

Session login example:

~~~http
GET /api/me/dashboard HTTP/1.1
Host: learn.example
Cookie: session=[redacted]
~~~

`Cookie` **does not automatically trigger the same special shared-cache restriction as `Authorization`** in HTTP caching semantics. Cookie-authenticated responses can be cached/shared under policy/config rules unless explicitly prohibited.

### 7.1. Set-Cookie Is Not a Universal Anti-Cache Flag

Response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session=[redacted]; Secure; HttpOnly; SameSite=Lax
Cache-Control: public, max-age=300
~~~

is highly dangerous if carrying user-specific content. **The presence of `Set-Cookie` must never be treated as proof that every HTTP cache refuses storage.** Some CDNs bypass by default, yet rules differ by provider and configuration.

### 7.2. Cookie Attributes Solve Different Problems

- `Secure`: restricts cookie transmission to secure connections per cookie semantics.
- `HttpOnly`: blocks JavaScript from reading the cookie.
- `SameSite`: controls cross-site cookie sending contexts.
- `Path`/`Domain`: scopes cookie reach.

None of these **replace `Cache-Control: private, no-store`**, partition CDN responses by user, or fix backend cache keys missing tenant/user.

### 7.3. Vary: Cookie Is Insufficient

~~~http
Vary: Cookie
~~~

merely tells HTTP caches to differentiate representations by the `Cookie` request header when matching variants. It **does not forbid shared storage** or enforce permissions. Moreover, cookies often carry analytics/experiment flags, exploding variants, cutting hit ratios, and risking identifier exposure in logs/cache keys.

Never use `Vary: Cookie` as the sole defense for `/api/me`; forbid shared caching with `private`/`no-store`.

## 8. Vary Distinguishes Representations, Not ACLs

`Vary` lists which request headers affect the response:

~~~http
Vary: Accept-Language, Accept-Encoding
~~~

For example, a public catalog serving Vietnamese vs. English based on `Accept-Language`. Separating cached variants prevents serving the wrong locale.

### 8.1. What Vary Does Well

- Separates compressed content via `Accept-Encoding` when semantics and caches support it.
- Separates public representations via `Accept-Language` or content negotiation.
- Helps caches pick reusable entries matching relevant headers.

### 8.2. What Vary Does Not Do

- Does not authenticate users or tenants.
- Does not detect revoked permissions.
- Does not replace `private`/`no-store`.
- Does not guarantee CDNs using custom cache keys respect every header.
- Does not prevent custom caching layers from storing personal responses.

### 8.3. Vary: Authorization Can Be a Trap

~~~http
Vary: Authorization
~~~

Attempting to separate user responses by token explodes cardinality and risks leaking credentials into logs/cache keys. Token rotation creates new variants while **old variants may linger**. You still need live authorization on reuse and policies blocking stale permissions.

### 8.4. Vary: * Does Not Replace Security

`Vary: *` prevents caches from matching stored responses via normal header matching, yet **must not be used as a security control** instead of `no-store`. It does not govern custom caches, logs, application data caches, or origin permission requirements.

## 9. Cache Keys: Same URL Does Not Mean Same Representation

### 9.1. Leak Scenario

~~~mermaid
sequenceDiagram
    participant A as Browser A
    participant Edge as CDN / reverse proxy
    participant App as Spring API
    participant B as Browser B
    A->>Edge: GET /api/me with cookie A
    Edge->>App: Forward authenticated request A
    App-->>Edge: 200 profile A (wrong policy/cache key)
    Note over Edge: Stored under URL /api/me
    B->>Edge: GET /api/me with cookie B
    Edge-->>B: HIT profile A (data leak)
~~~

This diagram illustrates an **anti-pattern**, not compliant `private, no-store` shared-cache behavior. It shows what happens when an edge cache is misconfigured or a custom layer ignores policies.

### 9.2. A tenantId in the URL Is Not Proof of Authorization

~~~text
GET /api/tenants/17/reports/monthly
~~~

Two users in the same `tenantId` may hold different roles, or one user's access may be revoked, yielding different responses. Having `tenantId` in the URL or CDN key does not check roles. For protected data, default to **bypassing shared response caching** and checking permissions on every execution.

### 9.3. Can Edge Keys Based on Verified Identity Ever Be Used?

Some systems perform edge caching keyed by **verified identity** plus tenant, role, permission epoch, and representation version. That is an advanced architecture acceptable only when:

1. The edge knows the **verified identity** without trusting client-supplied `userId` headers.
2. Authorization is checked before serving cached responses.
3. Cache keys/partitioning capture every attribute genuinely affecting the representation.
4. Revocation/logout/session rotation/invalidation propagate reliably.
5. TTLs/stale fallbacks never breach security policies.
6. Cross-user/cross-tenant tests, observability, and kill switches exist.

If those conditions are unmet, **do not shared-cache** personal responses. Optimize backend data caches instead of trying to edge-cache protected HTTP responses.

## 10. The Response Body Is Not the Only Place Holding Personal Data

Even with a static JSON body, response headers can expose:

~~~http
Set-Cookie: session=[redacted]
Location: /account/checkout?state=[redacted]
X-Account-Plan: premium
Content-Disposition: attachment; filename="invoice-user-a.pdf"
ETag: "user-a-version-12"
~~~

Such metadata reveals account, tier, identity, or workflow details. Before enabling public caching, inspect the **entire response**:

- Body, headers, status, and redirect targets.
- CORS/locale/feature flags varying per request.
- Server-rendered pages embedding names, emails, avatars, or roles.
- Embedded URLs, pre-signed download links, CSRF/session tokens.
- Headers injected by middleware/gateways after the controller.

**Public caches must be genuinely public in both body and headers.**

## 11. ETag and If-None-Match with Personal Data

Conditional HTTP requests reduce bytes when representations haven't changed:

~~~http
GET /api/me/preferences HTTP/1.1
If-None-Match: "opaque-user-scoped-v42"
Cookie: session=[redacted]
~~~

Origin can return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "opaque-user-scoped-v42"
Cache-Control: private, no-cache
~~~

For private caches permitted to store the response, the browser reuses its stored body once revalidation succeeds.

### 11.1. Must Authenticate and Authorize **Before Returning 304**

~~~mermaid
flowchart TD
    A["GET + If-None-Match"] --> B["Authenticate session/token"]
    B --> C{"Still authorized to view resource?"}
    C -->|"No"| D["401/403, no-store"]
    C -->|"Yes"| E["Load current authorized representation/version"]
    E --> F{"Validator matches under HTTP semantics?"}
    F -->|"Yes"| G["304, appropriate policy headers"]
    F -->|"No"| H["200 with new body, ETag, and policy"]
~~~

A classic bug is evaluating `If-None-Match` or a shared ETag before checking permissions, letting a revoked user still receive `304` or infer resource existence from status/timing differences.

### 11.2. ETags Must Match the Exact Representation

If two users get different responses yet share `ETag: "course-735-v42"`, validators can be misused. For personalized responses, validators must reflect the **actual variant**: tenant, user/permission-scope if needed, locale, projection, and source version.

Never embed raw emails, `userId`s, tokens, or sensitive values in ETags. Use server-computed opaque validators per contract; avoid turning ETags into cross-context user tracking IDs.

### 11.3. `304` Still Needs Proper Cache Policies

`304` responses carry caching headers (`Cache-Control`, `ETag`, `Vary`) per HTTP rules; never assume middleware adding `no-store` to `200` automatically protects `304`. Test both `200` and `304` whenever an endpoint supports conditional GET.

### 11.4. Never Compare If-None-Match with Naive Equality

`If-None-Match` may carry multiple entity tags, weak validators, or `*` wildcards per HTTP rules. `etag.equals(header)` is a simplified illustration **missing full semantics**. In Spring, use built-in conditional request APIs or a tested implementation, placed **after** auth.

### 11.5. no-store and 304 Have Different Goals

If an endpoint uses `private, no-store` due to sensitivity, do not expect browsers to keep bodies for `304` reuse. If business truly wants conditional browser reuse, evaluate whether `private, no-cache` and local body retention are acceptable. **Never sacrifice `no-store` just to get `304`s.**

## 12. Last-Modified and If-Modified-Since Also Require Authorization

~~~http
GET /api/me/preferences HTTP/1.1
If-Modified-Since: Wed, 21 Oct 2015 07:28:00 GMT
~~~

Like ETags, `Last-Modified`/`If-Modified-Since` support revalidation when designed properly. Yet timestamps only reflect modification times at coarse precision; they **do not prove the caller has permission** and may miss rapid updates.

### 12.1. Trap When Only Permissions Change

Suppose a profile body hasn't changed, yet view permission was revoked. If origin checks only the body's `Last-Modified` and returns `304` skipping the ACL, the former user keeps reusing their local copy. **Authorization must be re-verified before confirming a resource is not modified for that caller.**

### 12.2. Never Let Source Replica Lag Fool Validators

Writer commits v43 on primary while replica lags at v42. A conditional GET reading the replica and returning `304` for v42 extends staleness against read-your-writes needs. Route reads to primary or watermark-synced replicas when required; validators only compare representations after reading a sufficiently fresh source.

## 13. Spring MVC: Emit Explicit Policies Right in the Controller

Example personal endpoint with a protected response:

~~~java
@RestController
@RequestMapping("/api")
public final class ProfileController {
    private final ProfileService profileService;

    public ProfileController(ProfileService profileService) {
        this.profileService = profileService;
    }

    @GetMapping("/me/dashboard")
    public ResponseEntity<DashboardDto> dashboard(
            Authentication authentication) {
        // Principal authenticated by Spring Security; never accept arbitrary
        // userId from query params as trusted caller identity.
        DashboardDto value =
            profileService.dashboardFor(authentication.getName());

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .body(value);
    }
}
~~~

This example focuses on headers. Production must ensure the security filter chain blocks anonymous callers, the service enforces proper authorization, and code never assumes `authentication != null` implies fully authenticated across every config. When `tenantId` sits in the URL, the service must verify tenant membership rather than matching IDs blindly.

### 13.1. Controller Headers Do Not Cover All Error Paths

If Spring Security returns `401` before reaching the controller, the controller never adds response headers. If an exception handler returns `403`/`500` via another route, verify policies apply at the **appropriate response layer** for error paths too. Inspect security header filters, gateway rules, and integration tests together.

### 13.2. Never Place @Cacheable Directly Over Auth Checks That Get Skipped

A `@Cacheable` method can be skipped completely on cache hits. If authorization lives **inside** that method, hits skip authorization. Always place permission checks on an **always-executed** path before using cached values, or cache only genuinely public projections.

### 13.3. Tenant Example

~~~java
@GetMapping("/tenants/{tenantId}/courses/{courseId}/progress")
public ResponseEntity<ProgressDto> progress(
        Authentication authentication,
        @PathVariable long tenantId,
        @PathVariable long courseId) {
    accessPolicy.assertCanReadProgress(authentication, tenantId, courseId);
    ProgressDto progress = progressService.load(tenantId, courseId);
    return ResponseEntity.ok()
        .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
        .body(progress);
}
~~~

`accessPolicy` and `progressService` are illustrative injected dependencies. Any backing Redis keys must still partition by tenant/user/permission contract and never extend permission lifetimes improperly.

## 14. Spring Security: Inspect Real Headers Across All Paths

In standard Spring Security web configs, default security headers may look like:

~~~http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
~~~

This is a **common header set**, not guaranteed across every Spring Framework/Spring Security version, DSL setup, or response path. Apps or proxies may override/drop headers; disabling default security headers can strip protection from personal endpoints.

### 14.1. Spring Security Defaults Do Not Replace Testing

Test:

- `200` with session cookie.
- `200` with Bearer token.
- `401` anonymous/expired session.
- `403` insufficient permissions.
- `404` missing or permission-masked resource.
- `302`/`303` post-login/logout redirects.
- `304` if conditional GET applies.
- `500`/`503` if error responses contain sensitive details.

Never test only mocked controllers bypassing security filters and declare the whole chain safe.

### 14.2. Legacy Headers

`Pragma: no-cache` and `Expires: 0` may be emitted for legacy clients/proxies, yet modern HTTP caching relies primarily on `Cache-Control`. Never assume `Pragma` alone enforces `no-store`. Apply directives on the right responses and verify via clients through proxies.

### 14.3. Do Not Accidentally Make Public Assets Private

If every response gets `no-store`, public JS/CSS/images re-download repeatedly, wasting bandwidth and latency. Group routes cleanly:

~~~text
/assets/hashed/...       -> public, long max-age, immutable
/api/public/catalog      -> public cache with controlled variants
/api/me/...              -> private, no-store
/api/tenants/.../private -> private, no-store
/auth/login/logout       -> private, no-store
~~~

Separate policies by **content sensitivity and access requirements**, not merely "whether authentication middleware ran."

## 15. Reverse Proxies and CDNs: Defense in Depth

Do not stop at emitting origin headers; audit edge configuration too:

1. Default to **shared-cache bypass** on `/api/me`, protected tenant routes, and auth/session endpoints.
2. When requests carry `Authorization` or session cookies, define explicit bypass policies per route.
3. Never override `private`/`no-store` with "cache all GETs" rules on protected paths.
4. Separate public APIs/hashed assets into namespaces or routes with verified public policies.
5. Distinguish `HIT`, `MISS`, `BYPASS`, and `REVALIDATED` in observability without exposing credentials.

### 15.1. Illustrative Reverse-Proxy Snippet

~~~nginx
# Illustrative snippet inside a location dedicated to protected APIs.
# Bypasses both reading from cache and storing responses into cache.
location /api/me/ {
    proxy_pass http://api_backend;
    proxy_cache_bypass 1;
    proxy_no_cache 1;
    add_header Cache-Control "private, no-store" always;
}
~~~

This is **not a complete Nginx config**; it assumes valid upstream setup and requires verifying duplicate/merged origin headers, error/redirect responses, location matching, Nginx version, and org policies. If origin already sends a different `Cache-Control`, avoid conflicting duplicate headers; configure and test final wire output.

### 15.2. Bypassing GET Yet Caching HEAD/304?

Middleware may handle `GET`, `HEAD`, and conditional requests differently. Policy tests must cover relevant methods and status codes; never say "we turned off GET caching" while forgetting `304`, redirects, or error-handler outputs.

### 15.3. Custom CDN Keys Are a Security Boundary

A CDN key using `host + path + query` while omitting `Cookie`/`Authorization` accidentally merges users if caching is allowed. Yet adding `Cookie` to the key still fails to solve ACLs/revocation. For protected responses, **bypass** is far safer and easier to prove than "put everything into the key."

### 15.4. Purges Are Not Always Instant

CDN invalidation incurs propagation delays, duplicate events, or failures. If revoked access must be blocked **immediately**, never rely solely on eventual purges. Enforce authorization at serve time and keep protected paths `no-store`/bypassed at shared caches.

## 16. Service Workers, Cache Storage, and Browser Persistence

A PWA might run:

~~~javascript
const cache = await caches.open("offline-v1");
await cache.put(request, response.clone());
~~~

This is the **Cache Storage API**, controlled by JavaScript; it does not automatically apply HTTP cache reuse rules to manually stored responses. If a Service Worker manually caches `/api/me/dashboard`, emitting `Cache-Control: no-store` from origin **may not stop app code from writing to Cache Storage**.

### 16.1. Service Worker Policy

- Cache approved public static assets or public documents.
- **Never** put `/api/me`, protected reports, or token/session exchanges into shared offline caches.
- If offline personal data is genuinely required, design a dedicated threat model, encryption/key handling, and logout purge—that is a different concern from regular HTTP caching.
- On logout/account switch, clear relevant namespaces so A's responses are never served in B's session.
- Audit `stale-while-revalidate`/`cache-first` routes in Service Workers; never apply them by default to private endpoints.

### 16.2. localStorage and IndexedDB

`no-store` does not erase data saved in `localStorage`, `sessionStorage`, or IndexedDB. If the app stores PII there, manage its lifecycle explicitly, guard against XSS, and control browser access. Never assume an `HttpOnly` cookie keeps PII stored in JavaScript storage safe.

### 16.3. Browser Back/Forward and UI Memory

Browsers can retain page state in memory or navigation caches; details depend on browser and policy. Never promise `no-store` instantly erases everything a user previously viewed. On logout/account switch, the frontend should clear in-memory state, redirect, and require re-authentication on protected routes.

## 17. How HTTP Cache Differs from @Cacheable, Caffeine, and Redis

~~~mermaid
flowchart LR
    Client["Browser HTTP cache"] --> Edge["CDN/shared cache"]
    Edge --> Controller["Spring MVC controller"]
    Controller --> Service["Use case + auth"]
    Service --> Caffeine["Caffeine L1"]
    Caffeine --> Redis["Redis L2"]
    Redis --> Source["DB"]
~~~

`Cache-Control: private, no-store` targets **HTTP caches**; it does not stop Spring `@Cacheable` from storing DTOs in Redis. Conversely, deleting a Redis key does not evict responses already cached in CDNs or browsers.

### 17.1. Two Independent Yet Consistent Policies

| Policy | In HTTP responses | In server data caches |
| --- | --- | --- |
| Cache key | URL + HTTP `Vary` + provider rules | Tenant/user/projection/version/key factory |
| Read access | Origin/edge auth + HTTP reuse | Business auth before using cached DTO |
| TTL | `Cache-Control`, validators | Caffeine expiry, Redis EX/PX, hard deadline |
| Invalidation | Browser revalidation/CDN purge | Redis DEL/generation, Caffeine L1 fan-out |
| Data source | Can bypass origin on HTTP HIT | Can bypass DB on backend HIT |
| Failures | HTTP status, cached redirects/errors | Cache miss vs. Redis timeout vs. source error |

A system can set `no-store` on personal HTTP responses while **still caching at the backend**, provided keys, permissions, freshness, and invalidation are sound. This is usually far safer than shared-caching personal JSON at the CDN.

### 17.2. Never Put @Cacheable Over Skipped Authorization Checks

~~~java
@Cacheable(cacheNames = "studentProgress", key = "#courseId")
public ProgressDto getProgress(
        long tenantId, long userId, long courseId) {
    authorization.checkUser(tenantId, userId, courseId);
    return repository.loadProgress(tenantId, userId, courseId);
}
~~~

Broken because the key lacks tenant/user and cache hits skip `authorization.checkUser`. Adding HTTP `no-store` **does not fix this backend bug**. Run authorization on an **always-executed** path, scope cache keys fully, or avoid caching sensitive decisions.

### 17.3. L2 TTL Does Not Automatically Cap L1

If Redis caches version 42 at 09:00 with hard deadline 09:02, and Caffeine L1 reads Redis at 09:01:55, L1 must not receive a fresh 30-second TTL serving version 42 until 09:02:25. Track `loadedAt`/`hardExpiresAt`/`sourceVersion` metadata to cap source age across all tiers.

## 18. Logout, Account Switching, and Permission Revocation

### 18.1. Logout Is More Than Deleting a Cookie

A secure flow considers:

~~~text
Server:
  revoke/expire session or token per system model
  invalidate security/permission-dependent caches per policy
  return no-store logout response and rotate/clear cookies

Client:
  clear auth state and PII from app memory
  never reuse account A's cached /api/me for account B
  clean Service Worker/Cache Storage if any data was saved

Edge:
  protected responses always bypass shared caches
  never store user A's representation under a shared URL
~~~

Clearing client cookies while leaving server sessions valid—or vice versa—creates distinct failure states. Align with your session/token threat model.

### 18.2. Enrollment/Permission Revocation

Suppose Student A loses access to course 735:

~~~text
T0  A has permission, loads profile/course.
T1  Admin revokes permission, DB commits.
T2  Redis L2 and Caffeine L1 still hold old decision.
T3  A requests protected route again.
~~~

If origin relies on an un-invalidated cached "ALLOWED," HTTP `no-store` **does not prevent origin from returning wrong access**. Enforce sufficiently fresh authorization checks or events/generations/permission epochs revoking within the security SLO.

### 18.3. Permission Changes Must Not Be Extended by Stale HTTP Fallbacks

Never let the CDN use `stale-if-error` to serve User A's protected response during an origin failure. For security-sensitive requests unable to verify permissions, policy may mandate **fail closed** rather than returning stale copies.

### 18.4. Policy Changes Must Address Previously Cached Entries

Yesterday an endpoint emitted `public, max-age=300`; today it changed to `private, no-store`. The new header **does not instantly erase** entries already stored in CDNs or browsers. Plan targeted purges/invalidation, URL/key/namespace shifts where needed, propagation checks, and cleanup for active clients.

## 19. Status Codes Can Also Be Mis-Cached

Risk is not limited to `200` responses. HTTP caches may store certain status codes explicitly or heuristically depending on status, headers, and policy; define explicit rules per endpoint.

### 19.1. 401 Unauthorized

If origin emits `401` with session details or a `WWW-Authenticate` challenge, it must never be served to another user or keep blocking a user post-login. On protected APIs, emit explicit:

~~~http
HTTP/1.1 401 Unauthorized
Cache-Control: private, no-store
~~~

### 19.2. 403 Forbidden

`403` may be accurate for User A yet wrong for B. A shared cache serving A's `403` to B breaks permissions and availability. Never shared-cache `403` by URL when access varies by user.

### 19.3. 404 Not Found

`404` can be heuristically cached in some cases; a "not found" may intentionally mask a resource the caller lacks permission to see. Never let personalized/permission-dependent `404`s become public negative caches.

In backends, negative caches must also distinguish **confirmed not found** from **source timeouts**, replica lag, or authorization-masked `404`s, with separate TTL/invalidation.

### 19.4. 302/303/307/308 Redirects

Post-login/payment redirects can carry state or signed URLs. Never judge cacheability solely by empty bodies; `Location` can be sensitive. A mis-cached redirect can send User B to User A's resource.

### 19.5. 304 Not Modified

Return `304` only after auth/permissions and validating the right representation. Never let an edge/route return `304` to a revoked user just because the ETag matches.

## 20. GET, HEAD, POST, and GraphQL

### 20.1. Do Not Treat POST as Immune to All Issues

HTTP caching centers on `GET`/`HEAD`; certain POST responses are cacheable under HTTP semantics and matching headers, so never assume "POST can never be cached." Custom CDNs/app layers may cache by their own rules.

### 20.2. GraphQL GET

GraphQL GET generates many query/variable variants; when returning personalized authenticated data, still emit `private, no-store`—never apply a "cache all GET `/graphql`" rule. Queries/variables, tenants, and roles all alter output.

### 20.3. GraphQL POST

GraphQL POST responses are not HTTP-cached like GET by default in most stacks, yet backend query caches or custom CDN functions may cache by query hash. Manage identity/permission scopes and never shared-cache personal results under a generic operation name.

### 20.4. Binary Downloads and Range Requests

PDF invoices, transcripts, certificates, and profile files must enforce authorization before serving. HTTP `Range`/`206 Partial Content` also has its own caching semantics; never set `no-store` only on `200` while forgetting `206`. Signed URLs require bounded expiry, scoping, and revocation; never treat hard-to-guess URLs as permanent authorization.

## 21. Optimizing Speed Without Sharing Personal Responses

Turning off shared caching on `/api/me` can raise latency, yet many optimizations preserve security boundaries:

- **Origin Caffeine L1/Redis L2:** cache properly scoped DTOs while still running authorization.
- **Separate public and private parts:** edge-cache public catalogs/images/videos at the CDN, fetch progress/permissions via `no-store` APIs.
- **Small projections:** avoid sending full user objects when the UI needs only a display name.
- **Controlled batching:** avoid N+1 network/DB calls.
- **Conditional private caching:** only if business allows browser storage and checks permissions on `304`.
- **Precomputed per-user aggregates** in the backend with proper versioning/TTLs, never shared keys.
- **HTTP compression:** shrink on-wire bytes without shared-caching protected responses.
- **Single-flight/bulkheads:** protect the DB when concurrent requests miss Redis.

### 21.1. API Splitting Example

~~~text
GET /api/public/courses/735
  -> Public metadata identical for everyone.
  -> Eligible for public caching with suitable TTL.

GET /api/me/courses/735/progress
  -> Learner's private progress and access.
  -> private, no-store, auth verified every call.
~~~

A single page can compose both responses on the frontend without turning the whole page into a personalized public cache.

### 21.2. Never Confuse "High Hit Ratio" with "Secure"

A 98% CDN hit ratio on `/api/me` is an **immediate investigation signal** if the endpoint was designed as `no-store`. Cache efficiency is meaningless until security boundaries are verified.

## 22. Observability and Auditing Cache Boundaries

Useful metrics:

| Logical metric | Question | Notes |
| --- | --- | --- |
| `http_cache_policy_total` | Which responses carry public/private/no-store? | Group by route template |
| `http_cache_missing_no_store_total` | Which personal routes lack explicit policy? | Alert |
| `edge_cache_response_total` | HIT/MISS/BYPASS per route? | Protected routes must bypass |
| `http_304_total` | Which endpoints emit 304? | Verify auth runs before validators |
| `http_response_bytes` | Public/private payload sizes | Never log bodies |
| `api_request_duration_seconds` | p50/p95/p99? | Compare against policies |
| `authz_denied_total` | Access denials? | Omit userID labels |
| `authz_cache_stale_total` | Stale permissions served? | Security SLO |
| `redis_cache_hit_total` | Are backend caches offloading DB? | Scoped per cache name |
| `db_query_total` | Source queries after disabling edge caching? | Bulkheads/source budget |
| `cache_invalidation_lag_seconds` | Commit → revocation effective | Per business rule |
| `http_cache_leak_test_failure_total` | Synthetic cross-user leak failures? | Incident signal |

Metric names are **illustrative**; Spring Security, CDNs, Redis, and Micrometer do not emit all of these out of the box. Use route templates, tiers, outcomes, cache policies, and statuses; **never include full URLs with tokens, cookies, `Authorization`, `userID`s, or signed URLs in metric labels**.

### 22.1. Inspecting Actual Headers

When debugging, collect:

~~~text
status
Cache-Control, Vary, ETag (if safe), Age
CDN Cache-Status / X-Cache (if provider emits)
route template, authenticated/anonymous cohort
response source: origin/edge/browser (when observable)
~~~

`Age` or `Cache-Status` can indicate shared-cache responses, yet exact header names depend on providers; **there is no single mandatory header name across all CDNs**. Never conclude no caching occurred merely because one header is absent.

### 22.2. Never Log Credentials to Prove Cache Keys

Logging full `Authorization`/`Cookie` headers leaks tokens; scrub them from access logs, traces, and debug output. In user-isolation tests, use synthetic/opaque test IDs and never paste tokens into tickets or screenshots.

## 23. Manual Testing with curl in Authorized Environments

### 23.1. Check Headers Using a Test Session

~~~bash
curl -i \
  -H 'Authorization: Bearer TEST_TOKEN_A' \
  'https://test.example/api/me/dashboard'
~~~

`TEST_TOKEN_A` is a **dummy placeholder**. In real tests, use short-lived test credentials and avoid leaving tokens in shell history, process logs, or CI output. Use secret injection instead of hardcoding.

Expected on sensitive endpoints:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
~~~

### 23.2. Compare Two Users on the Same URL

~~~text
1. Create test users A and B with distinct dashboards.
2. Send GET /api/me/dashboard with A's credentials through test CDN.
3. Send GET for the same URL with B's credentials through the same CDN/PoP if possible.
4. Confirm B never receives A's body or headers.
5. Confirm private responses emit no-store and CDN never records protected HITs.
6. Repeat using session cookies instead of Bearer tokens.
~~~

One manual test does not prove absence of bugs across every PoP/rule; automate **synthetic regression tests** and audit deployed configs.

### 23.3. Test Conditional Requests

~~~bash
curl -i \
  -H 'If-None-Match: "example-opaque-v42"' \
  -H 'Authorization: Bearer TEST_TOKEN_A' \
  'https://test.example/api/me/preferences'
~~~

Use only on endpoints **explicitly configured** as `private, no-cache` emitting accurate ETags. If User A is revoked, never return `304` just because the validator matches; return `401`/`403` per policy. On `no-store` endpoints, do not expect HTTP cache savings from `304`.

### 23.4. Test Logout / Account Switch

~~~text
GET /api/me as account A -> receives A.
Log out A and confirm session/token A is invalidated.
Log in B in the same browser profile.
GET /api/me -> receives only B, never cached A.
Back/forward/reload/offline -> never leaks A's content against policy.
Service Worker (if any) -> no account-A response reused for B.
~~~

Browser tests must cover browser HTTP cache, frontend state, and Service Workers—not just `curl`.

## 24. Spring Integration Tests and Security Headers

Application-level MockMvc example:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class PersonalHttpCacheHeadersTest {

    @Autowired
    MockMvc mvc;

    @Test
    void personalDashboardMustNotBeStored() throws Exception {
        mvc.perform(get("/api/me/dashboard")
                .with(user("test-alice")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("no-store")))
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("private")));
    }
}
~~~

Assumes Spring Security Test, JUnit 5, Hamcrest/MockMvc, and `DashboardDto` fixture setup. Supply required imports, mock/stub services, and non-PII test accounts. Remember `@WithMockUser`/`user(...)` injects a mock principal without exercising production gateway token/cookie validation; add end-to-end tests too.

### 24.1. Testing Only 200 in Controllers Is Not Enough

Many bugs occur **before reaching the controller**. Also test:

~~~text
GET /api/me unauthenticated      -> 401 or proper redirect, no-store
GET /api/tenants/17 private
    with tenant-18 user          -> 403 or masked 404, no-store
GET /api/me with expired auth    -> 401, no-store
GET /api/me when service fails   -> error response leaks no PII/cache
GET /api/me/attachment Range     -> 206 if valid, no-store
HEAD /api/me                     -> policy not forgotten
~~~

### 24.2. Test at the Edge

MockMvc observes only part of the server. CDNs may add/strip `Cache-Control` or cache under separate rules. Run **integration tests through the edge/reverse proxy** in an authorized environment with the same URL, two users, repeated requests, and post-logout/revocation; verify zero cross-user body/header leaks.

### 24.3. Test Backend Caches Independently

When controllers emit `no-store` yet services use Redis/Caffeine, verify across tiers:

- Cache keys include tenant/user/projection/`sourceVersion` per contract.
- Authorization runs **before every backend cache hit**.
- Stale Redis L2 entries invalidate when permissions change.
- Caffeine L1 never extends source age when populated from L2.
- Redis timeouts never turn into `NOT_FOUND` or serve stale data against policy.

## 25. Security and Correctness Test Matrix

| Scenario | Setup | Expected outcome |
| --- | --- | --- |
| Cookie-authenticated personal 200 | User A with session | `private, no-store`, edge bypass |
| Bearer-authenticated personal 200 | Token A | `private, no-store` |
| Cross-user same URL | A then B calls `/api/me` | B never receives A |
| Cross-tenant URL | A tenant17, B tenant18 | No data/permission leaks |
| `Authorization` stripped by gateway | Gateway forwards identity | Edge still bypasses protected responses |
| CDN override rule | Temporarily enable cache-all in test | Regression catches and blocks rollout |
| `Set-Cookie` without `no-store` | Misconfigured controller | Test fails; never trust cookie to prevent caching |
| `Vary: Cookie` only | Personal response, missing `private` | Test fails |
| `no-cache` vs. `no-store` | Private preferences vs. dashboard | Difference understood and tested |
| Public response with auth | Genuinely public response | Zero PII, `Set-Cookie`, or user headers |
| Cross-user ETag | Same URL, A/B differ | Validators never cross scopes |
| ETag after revocation | A holds old ETag, access revoked | `401`/`403`, never `304` |
| `Last-Modified` after revocation | Body timestamp unchanged | Never skips auth to return `304` |
| `401`/`403`/`404` | Auth failure / permission change | `no-store` policy on errors |
| Post-login redirect | `Location` carries state | Never shared-cached |
| Signed PDF | Personal/report download | `no-store` on `200`/`206` |
| Service Worker | Offline cache-first route | Never stores/reuses personal responses |
| Browser account switch | Log out A, log in B | A never displayed |
| Old public cache deploy | Switched public → private | Purge/migration and verification |
| Spring `@Cacheable` hit | Backend key populated | Authorization still executes |
| Redis key tenant collision | Two tenants share `courseId` | Never returns wrong tenant's value |
| Replica lag | Primary v43, replica v42 | Never serves stale below `minVersion` |
| Cache stampede | 100 concurrent misses | Source protected via single-flight/bulkhead |
| Redis outage | L2 unavailable | Bounded fallback or fail per policy |
| Multiple PoPs | A/B across multiple edge locations | Zero cross-user HITs |
| `304` status headers | Browser revalidates | Accurate `Cache-Control`/`Vary` and auth |

### 25.1. Commonly Missed Failure Test

~~~text
1. User A views progress v41; browser holds an ETag.
2. Admin revokes A's permission on course 735.
3. A sends GET + If-None-Match with old ETag.
4. Neither origin nor edge may return 304 from ETag before checking ACL.
5. On 403, response must also be no-store.
6. Redis/Caffeine permission caches must not serve stale past SLO.
~~~

This tests **HTTP validators, authorization, and server-side caches** together. A header-only unit test will miss skipped authorization on cache hits.

## 26. Case Study Exercise: Learner Dashboard Cached at the CDN

An e-learning platform uses:

- Spring Boot API, Spring Security session cookies, and mobile Bearer tokens.
- Caffeine L1 across 8 JVMs, shared Redis L2.
- CDN in front of the API; a new config rule **caches all GETs for 120 seconds**.
- `/api/public/courses/735` returns public metadata identical for everyone.
- `/api/me/dashboard` returns personal info, enrollments, and payment status.
- `/api/tenants/{tenantId}/reports` returns reports restricted to authorized tenant members.
- Controller `/api/me/dashboard` emits `Cache-Control: public, max-age=120`.
- CDN cache key uses host + path only; cookies and `Authorization` are excluded from the key.
- Service Worker applies cache-first to all GET requests for offline support.
- Some endpoints use ETag, yet code checks `If-None-Match` before checking permissions.

A synthetic check discovers User B called `/api/me/dashboard` right after User A and saw A's details. The team proposes a one-line fix: `Vary: Cookie` and lowering `max-age=10`.

**Questions:**

1. Identify at least **five** independent root causes/risks behind the incident.
2. Why does `Vary: Cookie` with a 10-second `max-age` fail to solve the issue properly?
3. Which headers should apply to dashboards and protected tenant reports?
4. How should the public course endpoint policy differ from the dashboard?
5. Are Bearer `Authorization` requests always exempt from shared caching? When do `public`/`s-maxage`/`must-revalidate` alter that?
6. Is `no-cache` the same as `no-store`? Where might `private, no-cache` be usable?
7. Why must User A's ETag never yield `304` for a revoked request?
8. When logging out A and logging in B in the same browser, which cache/state layers must be addressed?
9. If HTTP responses are uncached yet Redis L2 caches user DTOs, what makes Redis safe?
10. If disabling edge caching on protected APIs spikes DB QPS, what should be optimized instead of re-enabling public caching?
11. What is the remediation plan for **personal responses already cached before fixing headers**?
12. Propose eight metrics and at least eight test cases to prevent recurrence.

### 26.1. Reference Solutions

**1.** Edge cache-all GET rule, `public` header on personal response, path-only CDN key, cookie auth not triggering the shared-cache `Authorization` rule, cache-first Service Worker, ETag checked before auth, missing user/tenant partitioning/revocation; potentially also flawed backend cache keys.

**2.** `Vary: Cookie` only differentiates headers when caches obey it; it does not forbid shared storage, enforce authorization/revocation, avoid high cardinality, or purge already mis-cached copies. Even a 10s TTL leaves a leak window.

**3.** `Cache-Control: private, no-store` as safe default; also configure edge bypass and enforce auth before body/validators.

**4.** If public metadata is **truly identical** with zero user headers, `public, max-age=60, s-maxage=120` with proper `Vary` for locale/encoding can work; personal responses must never inherit the same rule.

**5.** Not always. Shared caches restrict `Authorization` requests, yet response directives like `public`, `s-maxage`, and `must-revalidate` can allow reuse under HTTP semantics. Never rely on them to protect personal data; cookies lack that default restriction altogether.

**6.** `no-cache` allows storage yet requires revalidation before reuse; `no-store` forbids storage in compliant HTTP caches. `private, no-cache` suits low-sensitivity preferences only when business allows browsers to hold bodies and the server reauthorizes on `304`.

**7.** ETag validates unchanged representations, **not current user permission**. Authenticate/authorize first, then evaluate validators; when revoked, return `401`/`403` `no-store`.

**8.** Browser HTTP cache, frontend memory state, Service Worker Cache Storage, IndexedDB/localStorage if used, server sessions/tokens, CDN/reverse proxies, and backend Caffeine/Redis permission caches.

**9.** Keys must isolate tenant/user/projection; authorization must run even on cache hits; TTL/`sourceVersion`/hard deadline and invalidation/fencing must satisfy security freshness SLOs. HTTP `no-store` does not protect Redis.

**10.** Cache public assets/catalogs separately; optimize scoped Caffeine/Redis backend caches, precomputation, slim projections, response/source compression; add single-flight and bulkheads/connection pools against miss storms.

**11.** Disable the offending cache rule immediately, issue authoritative purges by provider/route/surrogate keys, account for PoP/TTL/purge lag, rotate URLs/namespaces if needed, assess exposure scope, and execute security incident procedures. New headers do not delete old copies.

**12.** Metrics: edge HIT/BYPASS per route, cache-policy presence, 304 rates, authz denies, synthetic cross-user failures, API p99, Redis hits, DB QPS, invalidation lag, stale permissions. Tests: Cookie A/B, Bearer A/B, tenant A/B, stale CDN entry, 401/403/404, 304 after revoke, Service Worker offline, logout/login, 206 downloads, CDN cache-all regression, and backend key collisions.

## 27. Pre-Caching Checklist for Authenticated Responses

~~~text
Does the response contain personal, tenant-only, or permission-dependent data?
Have private browser caches and shared proxy/CDN caches been distinguished?
Do sensitive endpoints emit Cache-Control: private, no-store?
Is no-cache clearly distinguished from no-store?
Have public/s-maxage/must-revalidate been kept off protected data?
Do you account for Authorization shared-caching exceptions via directives?
Do you remember cookie-authenticated requests lack Authorization's default restriction?
Are you avoiding relying on Set-Cookie as an anti-cache guarantee?
Is Vary used only for public variants rather than as an ACL?
Could custom CDN keys collapse two users/tenants onto one URL?
Do proxies have cache-all GET rules overriding origin no-store?
Do gateways strip or rewrite Authorization before a caching layer?
Do auth and permissions run before returning any response or cache hit?
Are If-None-Match/If-Modified-Since evaluated AFTER authorization?
Do ETags match representations without containing raw PII or tokens?
Do 304s carry proper Cache-Control/Vary and never occur post-revocation?
Do 401/403/404 errors and redirects carry explicit policies?
Do 206 partial downloads and signed URLs have security policies?
Could a Service Worker accidentally cache-first a protected API?
Do localStorage/IndexedDB store PII outside HTTP caches?
Do logout/account switches clear sessions, app state, and storage?
Have previously public-cached entries been purged after fixing headers?
Do Redis/Caffeine backend keys partition by tenant/user/projection?
Could @Cacheable hits bypass authorization?
Do L1/L2 enforce sourceVersion/permission epochs/hard deadlines?
Does post-DB-commit invalidation fan out to JVMs and edges if needed?
Could replica lag extend stale permissions through caches?
Could Redis/source error fallbacks serve stale protected data against policy?
Are public catalogs/assets split from private dashboard APIs?
Is CDN bypass on protected paths tested through the real edge?
Are synthetic two-user tests running on the same URL for both cookies and Bearer?
Are 304 post-revoke, 401/403/404, and logout/account-switch tested?
Do metrics cover edge HIT/BYPASS, cache policies, API p99, authz, and DB QPS?
Are Cookie, Authorization, signed URLs, and user PII scrubbed from logs/traces?
Does rollout include canary, rollback, purge, owner, and security review?
~~~

**Remember:** When an HTTP response contains personal or permission-dependent data, default to **`Cache-Control: private, no-store`** and **bypass shared CDN/proxy caching**. `private` restricts where it may be stored, `no-store` forbids storage, and `no-cache` **permits storage yet forces revalidation**. `Authorization`, `Cookie`, `Set-Cookie`, and `Vary` never substitute for enforcing authorization; `ETag`/`304` matter only after authentication and permission checks. You can still lower latency using Caffeine/Redis backend caches **with proper scoping, versions/TTLs/invalidation, and stampede protection**, while keeping protected responses out of shared HTTP caches. Safe policies must be verified **across browsers, Service Workers, CDNs, Spring Security, and backend caches**, not just from a single controller header.
