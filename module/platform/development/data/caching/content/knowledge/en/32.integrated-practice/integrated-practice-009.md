# Designing Safe HTTP Caching for Personalized Responses

> **Chapter:** Integrated Practice  
> **Module:** DATA_CACHING  
> **Problem:** Designing Safe HTTP Caching for Personalized Responses

This lab builds an end-to-end design for a web/API application serving both public and personalized content. The goal is reducing latency and data source load by caching at the right tiers while ensuring one user's response is never served to another user, data stays strictly tenant-isolated, revoked permissions take effect per contract, and caches remain within capacity and source-load budgets.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish browser/private caches, shared proxy caches, CDN/edge caches, and application caches.
2. Choose accurate `Cache-Control` semantics: `public`, `private`, `no-store`, `no-cache`, `max-age`, `s-maxage`, and `must-revalidate`.
3. Understand `Vary`, `ETag`, `Last-Modified`, `If-None-Match`, and `304` in multi-user contexts.
4. Recognize why a single URL can produce distinct representations by user, tenant, role, locale, currency, or feature flags.
5. Design cache keys and authorization boundaries for personalized content.
6. Separate public page shells/fragments from private data.
7. Use Spring Boot/Spring Cache to emit safe HTTP headers and manage internal caches.
8. Audit reverse proxy/CDN rules, cache statuses, and bypass paths.
9. Build integration tests catching cross-user, cross-tenant, and stale-permission leakage.
10. Calculate hit ratios, memory, source QPS, and freshness budgets when enabling caches.
11. Operate purges, invalidation, logout/revocation, rollouts, and incident response.

## 1. Problem Statement: One URL, Multiple Representations

Suppose an e-commerce application exposes:

```http
GET /api/account/summary
```

User A receives:

```json
{
  "displayName": "An",
  "tenant": "north",
  "membership": "GOLD",
  "openOrders": 2
}
```

User B calls the exact same URL yet must receive different data:

```json
{
  "displayName": "Binh",
  "tenant": "south",
  "membership": "BASIC",
  "openOrders": 0
}
```

If a CDN or reverse proxy caches the response solely by `/api/account/summary`, B's request may receive A's body. That is cross-user data leakage, not a hit-ratio bug.

A single URL can depend on:

- Authenticated subject/user.
- Tenant or organization.
- Role, entitlements, and policy generation.
- Locale, timezone, and currency.
- Subscription plan or feature flags.
- Device/client capabilities.
- Request headers such as `Accept` and `Accept-Language`.
- Cookie/session state.
- Source revision and timestamp when data was produced.

An HTTP cache is safe only when every factor altering the representation is accounted for in the cache policy/key, or the response is excluded from shared caching.

## 2. Expected Outcomes of This Lab

The design must handle four content classes:

| Class | Example | Default Cache Policy |
| --- | --- | --- |
| Public immutable/static | Logos, versioned JS/CSS, public images | Long shared caching allowed |
| Public dynamic | Product catalogs, landing pages | Shared caching with controlled TTL/validators |
| Personalized, low sensitivity | Per-user dashboard widgets | Private cache or scoped internal cache per contract |
| Sensitive/private | Profiles, orders, billing, permissions | Typically `no-store` over HTTP; internal caches require authz/revision guards |

Never choose caching policies solely on whether an endpoint requires login. A page combining a public shell and a private widget must separate representations to use a CDN without accidentally caching personal data.

## 3. HTTP and Application Cache Layer Model

```mermaid
flowchart LR
    B["Browser / private cache"] --> E["CDN / edge shared cache"]
    E --> P["Reverse proxy / gateway"]
    P --> A["Spring Boot API"]
    A --> L["Caffeine L1"]
    A --> R["Redis L2"]
    L --> S["Authoritative source"]
    R --> S
    A --> S
```

Each layer carries different semantics and trust boundaries:

- **Browser cache:** tied to a browser profile on a device; may persist across logout or on shared devices.
- **Shared proxy/CDN:** serves the same cached object across many users; requires public representations or rigorously verified cache partitioning.
- **Reverse proxy/gateway:** may enforce its own rules, ignoring or overriding origin headers if misconfigured.
- **Application cache:** keys/values/authorization controlled in code; Caffeine is process-local, Redis is shared across instances.
- **Source:** authoritative DB/service; a cache HIT never automatically proves current permissions or latest source revision.

**`Cache-Control` governs compliant HTTP caches; it does not automatically configure every CDN/proxy or internal application cache.** Verify both headers and provider rules.

## 4. How Shared Caches Differ from Private Caches

A **private cache** serves a single user agent/client, such as one browser profile. The `private` directive forbids compliant shared caches from storing that response, while allowing browsers to retain it locally.

A **shared cache** serves multiple users/requests—such as a CDN, reverse proxy, or corporate proxy. Whenever a representation depends on the user, shared caches must bypass or use a tightly verified partitioning model.

Example:

```http
Cache-Control: private, max-age=60
```

The browser may retain the response for up to 60 seconds. Compliant CDNs must not cache it as a shared representation. Still, on a shared device the data lingers in browser cache; if permissions are revoked within 60 seconds, the user may still see cached data under this policy.

For sensitive data, use:

```http
Cache-Control: private, no-store
```

`no-store` instructs caches not to retain the response anywhere. It is strong for sensitive data, though it cannot erase copies the user already screenshotted, copied, exported, or saved outside HTTP caching.

## 5. Distinguishing `no-store`, `no-cache`, and `private`

Similar-looking directives have distinct meanings:

| Directive | Practical Meaning |
| --- | --- |
| `private` | Response intended for a private cache; compliant shared caches must not store it |
| `public` | Permits shared caching when other conditions allow |
| `no-store` | Caches must not store the response |
| `no-cache` | May store, yet must revalidate with the origin before reuse |
| `max-age=N` | Freshness lifetime for private caches (and shared caches unless overridden) in seconds |
| `s-maxage=N` | Freshness lifetime for shared caches; overrides `max-age` on shared caches |
| `must-revalidate` | Once stale, must revalidate before reuse |
| `proxy-revalidate` | Requires shared caches to revalidate once stale |
| `stale-while-revalidate` | Permits serving stale within the specified window while revalidating asynchronously |
| `stale-if-error` | Permits serving stale on errors within the directive window |

Common misconceptions:

- `no-cache` does **not** mean "do not store."
- `private` does **not** mean encrypted or safe on shared devices.
- `max-age=0` makes the response immediately stale, yet does not forbid storing it.
- `no-store` does not revoke data already viewed by the client.
- `public` on user-specific data is dangerous without an explicitly designed partitioned cache model.

## 6. Choosing Policy by Sensitivity and Freshness

A pragmatic baseline:

| Representation | Suggested Header | Notes |
| --- | --- | --- |
| Versioned public assets | `public, max-age=31536000, immutable` | Only when URL changes on content/version updates |
| Public catalog | `public, max-age=30, s-maxage=120, stale-while-revalidate=30` | Illustrative TTLs; align with freshness contract |
| Public dynamic needing revalidation | `public, no-cache` or low `max-age` | Cacheable yet revalidated |
| Personalized, short browser caching allowed | `private, max-age=30, must-revalidate` | Only if 30s staleness is acceptable |
| Personalized needing per-read revalidation | `private, no-cache` | Stored locally yet revalidated every time |
| Sensitive account/order/billing | `private, no-store` | Prevent HTTP cache storage |
| Authz decisions | Usually uncached over HTTP | Check current permissions |

These figures are starting points for discussion. Base final decisions on business freshness, privacy, shared-device risks, CDN config, and logout flows.

## 7. Threat Model: What Can Leak?

Your design must consider at least:

1. **Cross-user leakage:** A's response served to B.
2. **Cross-tenant leakage:** North tenant data served to south tenant.
3. **Privilege escalation/stale authorization:** cached responses retaining revoked rights.
4. **Shared-device exposure:** browser cache holding data after logout.
5. **Cache poisoning:** attackers tricking caches into storing poisoned representations via headers/queries.
6. **Validator leakage:** `ETag`/`304` allowing content inference or cross-user body reuse.
7. **Cookie variation bugs:** CDNs omitting cookies from cache keys while the origin personalizes on cookies.
8. **Authorization bypass:** cache HITs returning bodies before security middleware runs.
9. **Stale private data:** `stale-while-revalidate`/`stale-if-error` serving private content after policy changes.
10. **Unbounded cardinality:** keys incorporating every cookie/header explode memory.
11. **Negative response leakage:** 404/403 cached for one user masks valid data for another.
12. **Logout/revocation races:** revoked tokens/sessions still accepted for cached responses or 304s.

No single header solves every threat. Split responsibilities cleanly across authentication, authorization, cache policies, cache keys, gateways, and origins.

## 8. Default Rule for Personalized Responses

Any response whose body depends on user or tenant should **bypass shared caches by default**. Over HTTP, the safe baseline is:

```http
Cache-Control: private, no-store
```

When business requirements ask for browser revalidation or short local caching, choose another `private` policy only after answering:

- What is the data classification?
- Might devices be shared?
- Does logout purge caches?
- Must permission revocations take effect immediately?
- Does the client operate offline?
- Are `ETag`/`304` and authorization checks implemented properly?
- Do browsers/service workers maintain separate caches?

**Never switch from `no-store` to `public` just to raise CDN hit ratios.** Separate public representations from personalized representations first.

## 9. Public Page Shell vs. Private Data: Safe Separation

A dashboard page can split cleanly:

```text
Public shell:
  HTML layout, logo, navigation frame, static JS/CSS

Private data:
  account name, open orders, billing status, personal recommendations
```

Implementation approach:

1. Cache public shells and static assets on the CDN.
2. Fetch private data via dedicated endpoints with `private, no-store` or `private` revalidation per policy.
3. Never embed private data inside an HTML shell cached on a shared CDN.
4. If server-side rendering injects private fields into HTML, apply the `private` policy to the entire HTML response.
5. Verify service workers do not save private API responses in Cache Storage.
6. Verify browser prefetch/prerender does not cache mismatched representations.
7. If using ESI/SSI/edge includes, each fragment needs an independent policy verified on the CDN; never assume private fragments stay safe automatically.

This retains CDN efficiency for public content without exposing user data in shared objects.

## 10. `Vary`: Selecting Representations by Request Headers

`Vary` declares which request headers alter the response. Example public localized response:

```http
Vary: Accept-Language
Cache-Control: public, max-age=60
```

Shared caches may store separate variants per `Accept-Language`. Yet `Vary` is not an authorization mechanism.

Caveats:

- Vary only on headers that genuinely change representation.
- `Vary: Cookie` explodes cardinality and destroys hit rates.
- `Vary: Authorization` does not guarantee safe CDN/proxy partitioning automatically; provider behavior must be tested and origin authz must still execute.
- Never slap `Vary: *` on a broken cache design as a "fix."
- Header canonicalization/casing/normalization must align with cache behavior.
- If query parameters alter responses, CDN cache keys must handle queries accurately.
- Never omit locale/currency/tenant when they change content.

For personalized responses, bypassing shared caches remains the default rather than trying to encode every user dimension into `Vary`.

## 11. `Cookie` and `Authorization` Headers Are Not Safe Cache Keys by Default

An origin may personalize via session cookie:

```http
Cookie: SESSION=opaque-session-token
```

Or bearer token:

```http
Authorization: Bearer <access-token>
```

Never assume CDNs include full `Cookie`/`Authorization` headers in cache keys. Providers apply custom rules; some strip, normalize, or forward without varying. Read provider documentation and test using two distinct principals.

Even if cache keys include tokens:

- Token rotation inflates cardinality.
- Tokens can leak via logs/metrics/keyspaces.
- Token scopes/audiences/expiries shift.
- A cache HIT does not prove the token remains valid.
- Logout/revocation does not automatically purge all keyed entries.

When server-side caching is needed for personalized data, use stable opaque subject/tenant references and policy generations—never raw bearer tokens.

## 12. Architectural Decisions per Endpoint

Before implementing, fill out a contract:

| Attribute | Question |
| --- | --- |
| Representation | Which fields appear in the body? |
| Data class | Public, internal, personal, sensitive? |
| Principal dependency | Depends on user/tenant/role? |
| Freshness | Maximum tolerable staleness? |
| Authorization | Enforced at gateway, service, or both? |
| HTTP cache | Permitted in browser/private/shared/CDN? |
| Application cache | Uses internal Caffeine/Redis caches? |
| Key dimensions | Tenant, subject, locale, currency, policy revision? |
| Validators | Do ETag/Last-Modified carry safe scopes? |
| Invalidation | Triggers on CREATE/UPDATE/DELETE/role change/logout? |
| Error semantics | Are 404/403/429/5xx cached? |
| Verification | Which test proves A never sees B's data? |

Enable shared caching on an endpoint only when the contract proves the response is public or safely partitioned, and integration tests confirm provider behavior.

## 13. `ETag` Is Not an Authorization Token

`ETag` validates a version of a representation. Clients send:

```http
GET /api/account/summary
If-None-Match: "summary-v42"
```

Origin may reply:

```http
HTTP/1.1 304 Not Modified
ETag: "summary-v42"
Cache-Control: private, no-cache
```

`304` carries no body; browsers/proxies pair refreshed metadata with a previously stored body. If ETags or cached entries leak across users, a user can end up reusing someone else's body.

Generate ETags within exact representation scopes:

- If bodies depend on user, validators must never let another user's cache reuse a body.
- If bodies depend on tenant/role/policy, changing those dimensions must alter the validator or bypass shared caching.
- If an ETag hashes only a single source revision while different users see different fields, the same revision generates matching ETags for differing bodies.
- Never treat an unpredictable ETag as a security control.
- Never embed PII or easily inferred raw user IDs inside ETags.

For private responses, an opaque ETag hashed over canonical representation bytes and scope version works only if the server authenticates and authorizes the user before returning `304`.

## 14. `If-None-Match` and `304`: Authorization Must Run First

A severe bug:

```text
1. Browser A has body A and ETag "v42".
2. A logs out; browser state or shared proxy still sends If-None-Match.
3. User B logs in on same device/session context.
4. Gateway checks ETag before authenticating B.
5. Origin returns 304.
6. Browser reuses the previously stored body A.
```

Correct processing order:

1. Authenticate request.
2. Resolve current tenant and principal.
3. Authorize access to the resource and representation.
4. Determine current representation scope/version.
5. Only then evaluate conditional headers within that authorized representation.
6. Return `304` only if the validator matches in that scope.
7. Otherwise return the current body and headers.

**`304` is still a content-serving decision.** It must never skip authentication/authorization simply because it lacks a body.

For sensitive `no-store` data, do not rely on `304` for browser caching. For private revalidation, re-verify permissions on every revalidation request.

## 15. `ETag` Must Change Whenever Representation Changes

An ETag derived purely from DB row version is insufficient when roles, locales, currencies, or feature flags alter the response.

Example:

```text
Product source revision: 205
User A sees: title, publicPrice, memberDiscount
User B sees: title, publicPrice
Both use ETag: "product-205"
```

If B receives A's ETag, the origin may return `304` and leave B displaying an old body with `memberDiscount`. Bind validators to representation variants or turn off caching/conditional reuse for those responses.

Options:

- Hash canonical serialized representations after authorization and projection.
- Include policy/projection version in validator inputs.
- Split endpoints/representations by data class.
- Use `no-store` for sensitive private data.
- Base public shared ETags strictly on public projection revisions.

Keep raw principal/tenant secrets out of ETags. Keep validators opaque and never substitute them for access control.

## 16. `Last-Modified` and Timestamp Granularity

`Last-Modified` in HTTP-date typically has one-second resolution. Two updates inside the same second cannot be distinguished by timestamp alone. Cross-service clock skew also erodes reliability.

For personalized responses:

- `Last-Modified` cannot depend solely on entity `updated_at` when roles/entitlements change the body.
- Permission grants/revocations must change the representation validator or bypass caching.
- Never allow browsers to reuse `304` based on an old timestamp when current authorization changed.
- `ETag` usually fits multi-dimensional representations better.
- Both `ETag` and `Last-Modified` may be sent, provided precedence/semantics are defined.

**A newer timestamp never proves permissions remain valid; an unchanged timestamp never proves bodies match.**

## 17. Application Cache Keys for Personalized Data

HTTP shared caches should bypass personalized responses by default. Still, servers can use Caffeine/Redis internally to cut repeated source queries using complete keys and strict authorization checks.

Logical key example:

```text
dashboard:
  tenantRef
  subjectRef
  projectionVersion
  policyGeneration
  locale
  currency
```

Serialized example:

```text
cache:dashboard:v3:t=opaque-tenant-7:s=opaque-subject-42:p=18:authz=91:loc=vi:ccy=VND
```

Keys require:

- Tenant scope from authenticated context.
- Subject or appropriate audience.
- Projection/schema version.
- Policy/authorization generation whenever policies affect bodies.
- Locale/currency/query dimensions when altering representations.
- Canonical encoding, delimiter escaping, and collision tests.
- No raw bearer tokens/session cookies in keys.
- No raw PII in Redis keys or metric labels.
- TTL/hard age plus invalidation when profiles/orders/permissions change.

**Complete keys provide cache isolation, not authorization.** Every request must still authenticate and authorize before returning private data.

## 18. Authorization Before Cache HIT

An anti-pattern:

```text
request
  -> Redis GET by requested resource ID
  -> cache HIT
  -> return cached private body
  -> authorization filter never runs
```

A safer pipeline:

```mermaid
flowchart TD
    R["HTTP request"] --> A["Authenticate"]
    A --> T["Resolve tenant and subject"]
    T --> Z["Authorize current action/resource"]
    Z --> K["Build scoped internal cache key"]
    K --> C{"Caffeine / Redis HIT?"}
    C -->|Valid HIT| V["Check revision, policy generation, age"]
    C -->|MISS| S["Load authoritative source"]
    V --> O["Return private response"]
    S --> P["Build allowed projection"]
    P --> W["Cache with bounded TTL"]
    W --> O
```

Exact wiring varies by framework, yet cache interceptors must never serve sensitive bodies before verifying the current principal and resource access. If authorization and caching live in the same service layer, check proxy/advice ordering so cache advice never short-circuits authorization.

## 19. Spring Boot: Setting `Cache-Control` for Private Responses

Controller example returning sensitive data that must never be stored in HTTP caches:

```java
@RestController
@RequestMapping("/api/account")
public class AccountController {
    private final AccountService accountService;

    public AccountController(AccountService accountService) {
        this.accountService = accountService;
    }

    @GetMapping("/summary")
    public ResponseEntity<AccountSummary> summary(
            Authentication authentication) {
        AccountSummary result =
            accountService.loadAuthorizedSummary(authentication);

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .header(HttpHeaders.PRAGMA, "no-cache")
            .header(HttpHeaders.EXPIRES, "0")
            .body(result);
    }
}
```

Illustrative snippet; imports, security config, and error handling depend on your Spring version. Under HTTP/1.1, `Cache-Control` is the primary directive; `Pragma`/`Expires` support legacy clients/proxies without replacing `Cache-Control`.

Do not set headers only on 200 responses. Error responses, exception handlers, redirects, and 304 paths need consistent policies too. Centralized response advice or filters prevent individual controllers from omitting headers.

## 20. Spring Boot: Private Responses Requiring Revalidation

If the business lets browsers store responses while mandating revalidation before reuse:

```http
Cache-Control: private, no-cache
ETag: "opaque-user-representation-validator"
Vary: Accept-Language
```

Conditions:

- Revalidation requests always traverse authentication.
- Authorization re-verifies before returning `304`.
- ETags compute over the current representation.
- Zero shared caches store the private response.
- Cookie/session logout cannot let a new principal reuse old responses.
- For sensitive data on shared devices, choose `no-store` over `private, no-cache`.

Do not blindly add `Vary: Cookie`; `private` already prevents shared caching, whereas varying on all cookies inflates cardinality and risks leaking session metadata.

## 21. Spring Cache: Internal Cache Is Not HTTP Cache

Internal projections can be cached as follows:

```java
@Cacheable(
    cacheNames = "accountSummary",
    key = "#scope.tenantRef + ':' + #scope.subjectRef"
        + ":projection-v3:policy-" + "#scope.policyGeneration"
)
public AccountSummary loadAuthorizedSummary(CacheScope scope) {
    return repository.loadSummary(
        scope.tenantRef(), scope.subjectRef());
}
```

Illustrative only. In production:

- **scope** must come from authenticated principals and trusted authorization services, never directly from request bodies.
- Include all dimensions that change the projection.
- Execute after current authorization checks; cache keys do not grant permissions.
- Use immutable DTOs holding only authorized fields.
- Configure per-region TTLs.
- Cache provider errors must never become empty/default user objects.
- Keep raw `subjectRef` out of metric labels.
- Test cross-tenant/cross-user access and policy-generation transitions.

Separating the authorization method from the cacheable method is safer, provided you avoid self-invocation bypassing Spring proxies. Integration tests must call through the Spring context.

## 22. Separating Public Projections from Private Projections

Instead of packing all fields into one object:

```java
public record ProductPage(
    String title,
    BigDecimal publicPrice,
    BigDecimal memberDiscount,
    boolean canPurchase,
    String privateSupplierNote
) {}
```

Split them:

```java
public record PublicProductPage(
    String title,
    BigDecimal publicPrice
) {}

public record MemberProductView(
    BigDecimal memberDiscount,
    boolean canPurchase
) {}
```

Benefits:

- Public projections can use shared caches when other conditions allow.
- Member projections go through authorization and private cache policies.
- Private fields never serialize into CDN-cached public objects.
- Public ETags never depend on role-specific fields.
- TTLs and invalidation rules can diverge cleanly.

Never rely on frontend code hiding fields to protect data. Once a private field enters the response body, it has already been transmitted to the client.

## 23. Tenant and User Cache Keys: Collision Testing

Suppose two tenants share the same local user ID:

```text
tenant=north, user=42
tenant=south, user=42
```

Keys with only `user=42` collide. Likewise, one subject can belong to multiple tenants with different roles.

Test:

- Same user ID, different tenants.
- Same tenant, different users.
- Same user/tenant, policy generation changes.
- Same user/tenant, locale/currency changes.
- Same resource ID across environments.
- Same URI with different `Authorization` headers.
- Cookie session rotation and logout/login cycles.
- Projection version upgrades.

Use opaque stable identifiers managed by identity/domain services. Never use usernames/emails as canonical cache scopes since they change and constitute PII.

## 24. Logout, Session Expiry, and Token Revocation

Logout does not automatically purge every cached copy:

- Browser memory/disk cache may retain responses.
- Service worker Cache Storage may retain API responses.
- CDNs/reverse proxies may retain responses under misconfigured rules.
- Internal Redis/Caffeine caches may retain projections.
- An in-flight request may complete after logout.
- Refresh token/session revocation may happen between revalidation and response.

Designs must ensure:

1. Private sensitive responses send `no-store`.
2. Service workers skip caching sensitive routes; logout clears app-managed caches.
3. Auth middleware checks token/session status per revocation contract.
4. Permission-sensitive caches enforce policy generations and short hard ages.
5. Invalidation events to Caffeine/Redis use durable replay or revision guards.
6. In-flight requests validate authz appropriately before sending bodies.
7. Client-side cache clearing is never treated as a security boundary.
8. Browser tests verify shared-device behavior and account switching.

## 25. 404, 403, and Negative Responses on Personalized Endpoints

Error responses can also carry caller-dependent information:

- User A lacks permission, so the API returns 404 to conceal existence.
- User B has permission, so the API returns 200.
- User A receives 404; a shared cache stores 404 by URI.
- User B receives the cached 404 even though the origin would return 200.

Therefore:

- Personalized 403/404 responses need `private/no-store` or private revalidation per policy.
- Never shared-cache authorization-dependent status codes.
- Never cache 429/5xx as `NOT_FOUND`.
- Internal negative caches must carry tenant/principal/policy scopes.
- When permissions change, invalidate or advance policy generation.
- Authorization runs before conditional `304`.
- Test status codes alongside bodies/headers, not just response payloads.

A concealment 404 is still an authorization-dependent response. Never treat "empty/not-found" statuses as public representations.

## 26. CDN/Reverse Proxy: Configuring Bypass by Route and Identity

A safe CDN configuration classifies routes explicitly:

| Route Family | CDN Behavior | Origin Policy |
| --- | --- | --- |
| `/assets/versioned/*` | Cache public immutable | `public` long `max-age` |
| `/catalog/public/*` | Cache public variants | `public` TTL/ETag |
| `/api/account/*` | Bypass shared cache | `private, no-store` |
| `/api/orders/*` | Bypass shared cache | `private, no-store` |
| `/api/member/*` | Bypass shared cache by default | `private` policy |
| `/auth/*` | Bypass cache | `no-store` |
| `/health/*` | Usually bypass or very short cache per goal | Must contain no secrets |

Verify rules against the **actual CDN configuration**:

- Cache eligibility by path/method/status.
- Cache key query parameters and request headers.
- Cookie forwarding and cookie-based bypasses.
- `Authorization` header handling.
- Respecting vs. overriding origin `Cache-Control`.
- Edge TTL overrides.
- Error caching (404/403/429/5xx).
- Stale serving, request collapsing, and background revalidation.
- Cache purge tags/URLs and propagation.

Never inspect a single response header in local dev and assume the production CDN obeys it. One TTL override rule can make the edge store responses the origin expected bypassed.

## 27. `Authorization` Header: Protocol Defaults Have Exceptions

HTTP caching includes safeguards for requests carrying `Authorization`, yet exceptions exist depending on response directives and cache implementations. For example, responses containing `public` or specific shared-cache directives can permit shared caching per protocol.

Therefore:

- Never assume every `Authorization` request is automatically uncacheable.
- Never add `public`/`s-maxage` to personalized bodies.
- Never treat `Vary: Authorization` as an authorization layer.
- Test real CDN behavior using two distinct tokens/principals.
- Origins must authorize before returning bodies or 304s.
- Explicitly configure edge and gateway bypass rules for routes carrying personalized data.

**Putting `Authorization` headers in cache keys is not a sound default**: tokens are secrets, rotate frequently, explode cardinality, and do not reflect real-time policy revocation.

## 28. `Set-Cookie` Does Not Guarantee a Response Won't Be Cached

Responses carrying `Set-Cookie` are handled inconsistently across browsers, proxies, and CDNs; never infer non-cacheability solely from `Set-Cookie`.

For responses containing session/bootstrap/auth data:

- Emit explicit `Cache-Control`, typically `private, no-store`.
- Configure explicit CDN bypass rules for auth/session endpoints.
- Never cache responses by shared URI.
- Never log `Set-Cookie` or tokens.
- Verify `302`/redirect and error paths emit appropriate headers too.
- Ensure service workers never store responses carrying cookie/session metadata.

A header alone cannot act as a security boundary if provider config can override it.

## 29. `Surrogate-Control` and CDN-Specific Directives

Some CDNs honor proprietary headers like `Surrogate-Control` or vendor cache rules. These can separate edge TTL from browser TTL, yet browsers and non-target proxies do not interpret them uniformly.

Before using them:

1. Identify your exact provider and active config version.
2. Check precedence between `Cache-Control`, `Surrogate-Control`, and edge rules.
3. Ensure `private`/`no-store` routes are never overridden.
4. Keep personalized bodies out of public surrogate caches.
5. Test tag/URL purges and propagation.
6. Put configuration under change control and code review.
7. Add regression tests whenever provider rules change.

If browsers cache public content for 30s while the CDN caches it for 2 minutes, verify the content is truly public and the freshness contract tolerates 2 minutes.

## 30. Public Cache Keys: Neither Missing Variants Nor Over-Fragmenting

A public catalog may vary by locale/currency:

```http
GET /catalog/p17?currency=VND
Accept-Language: vi
```

An edge key may require canonical dimensions:

```text
host + normalized path + allowlisted query(currency) + normalized Accept-Language
```

Avoid:

- Omitting query parameters that change prices.
- Keying on unsorted raw query strings that cause needless misses.
- Caching user-specific discounts inside public catalog responses.
- Including all cookies in the key.
- Allowing arbitrary query params to blow up cardinality.
- Reading locale from cookies without including it in the key.
- Caching geo/currency-tailored content without keying on those dimensions.

**Define public representations strictly.** If prices depend on user membership, separate public base prices from private discounts.

## 31. Browser Cache and Service Workers Are Separate Layers

Even when CDNs bypass, a service worker can store responses inside Cache Storage under its own JavaScript cache logic.

Verify:

- Runtime caching rules do not match `/api/account/*` or `/api/orders/*`.
- Navigation fallbacks never serve cached personalized HTML.
- Cache Storage keys include necessary URL/query/headers.
- Logout clears app-managed user-specific caches.
- Account switching cannot reuse cached responses from a prior principal.
- Offline mode never displays stale private data.
- Service worker updates clean up old-schema caches.

For sensitive data, never assume `no-store` keeps service workers out; service worker code can call `Cache.put` explicitly unless restricted.

## 32. `ETag` and Internal Cache Keys Are Independent Layers

`ETag` validates an HTTP representation; Redis/Caffeine keys identify internal data. They may share a source revision without being mechanically identical.

Example:

```text
Internal cache key:
  accountSummary:tenant42:subject7:policy91

HTTP ETag:
  "opaque-hash-of-authorized-account-summary"
```

- Internal keys must isolate subjects/tenants.
- ETags must change whenever bodies/representations change.
- Authorization still executes before cache HITs and `304`.
- Never expose Redis keys as ETags if keys reveal user/tenant metadata.
- Never look up private Redis values by ETag while skipping principal scope.
- Internal cache TTLs and HTTP freshness lifetimes can differ; define both explicitly.

## 33. Freshness Across HTTP Responses and Internal Caches

A private response may come from Redis L2. If the Redis value is stale, `no-store` does not freshen the body; it only stops HTTP caches from storing it.

Separate:

- **Source freshness:** source revision/time.
- **Internal cache freshness:** Caffeine/Redis TTL and revision floor.
- **HTTP freshness:** `Cache-Control` age/validators.
- **Authorization freshness:** policy generation/revocation.
- **Client freshness:** browser/service worker cache state.

A response sent with `no-store` can still carry stale Redis data. Conversely, Redis can be fresh while browser caches show outdated data if HTTP policies allow caching.

## 34. `stale-while-revalidate` / `stale-if-error` with Personalized Data

Stale directives help public content when the business accepts brief staleness. For personalized/private content, they can prolong representations whose data or permissions changed.

Do not enable stale serving for private responses without answering:

- Must permission revocations take effect immediately?
- Is the data sensitive or financial?
- Could cached bodies reveal newly removed/hidden fields?
- What is the maximum allowed stale age?
- Who signs off on stale fallback risk?
- Does the client revalidate via the origin with current authz?
- Might the CDN serve stale on origin errors?

Baseline: sensitive private responses use `no-store`; low-sensitivity private responses serve stale only within approved bounds and after current authorization checks. Public static/catalog content may use stale directives per freshness contract.

## 35. Negative HTTP Caching and Personalized Errors

HTTP caches can store certain status/error responses per protocol/provider rules or explicit directives. Define explicit policies for:

- 404 from genuinely non-existent resources.
- 404 from authorization concealment.
- 403 from current permissions.
- 429 from rate limiting.
- 500/502/503/504 from dependencies.
- 410 Gone from tombstones.

For personalized endpoints, error responses usually need `private/no-store` or private revalidation. Never let a CDN cache one user's 404 and serve it to another authorized user. Never turn timeouts/503s into negative application caches. Audit CDN error-caching rules too.

## 36. Cache Invalidation When Profile, Role, or Tenant Membership Changes

A user may switch from tenant north to south, gain a role, or get revoked. Invalidation must follow dependencies:

- Profile updates: invalidate profile/dashboard projections.
- Role grants/revocations: bump policy generation or invalidate affected private projections.
- Tenant membership changes: invalidate tenant-scoped keys and session context.
- Account disabled: fail closed at auth layer; purge/reject cached private projections.
- Logout: clear client-managed app caches; server-side session revocation stays authoritative.
- Locale/currency preference updates: switch representation variant/key.
- Feature flag rollouts: include version/dimension or invalidate affected views.

Never rely on a single `DEL` event; events can drop or lag. Hard TTLs, generation guards, and authorization checks provide defense-in-depth.

## 37. Source Budget When Bypassing HTTP Caches

Moving a route from shared CDN caching to bypass spikes origin QPS. Example:

- CDN handles 50,000 requests/s.
- Prior shared cache hit was 95%.
- After bypass, nearly all requests reach the origin.
- Internal Caffeine/Redis absorbs DB load, yet API pods, auth service, and Redis handle full traffic.

Calculate separately:

1. Edge requests/s.
2. Post-bypass origin requests/s.
3. Authentication/authorization checks/s.
4. Caffeine hit ratio and Redis lookups/s.
5. DB source fallback QPS.
6. Cache key cardinality/memory.
7. p95/p99 and connection pool saturation.

Protect the source with properly scoped internal caches, single-flight, bulkheads, admission control, and rate limits. Never turn bypass on for 100% of traffic without verifying capacity; roll out by canary/route cohort.

## 38. CDN Request Collapsing Does Not Replace Authorization

CDNs can coalesce concurrent requests sharing a cache key into one origin fetch. This works well for public objects. Yet if personalized requests collapse under a shared key, one origin response gets broadcast across principals.

Therefore:

- Enable request collapsing only for public/shared representations.
- Personalized routes must bypass shared caches and URI-level collapsing.
- Never enable collapsing by stripping `Authorization`/`Cookie` from keys.
- If edge compute builds per-user keys, identity resolution must be trusted, keys opaque, and provider behavior tested.
- Origin authorization remains mandatory; edge partitioning never replaces access control.

## 39. Hybrid Design: Public Catalog + Private Account Widget

A product page can split cleanly:

```mermaid
flowchart TD
    B["Browser"] --> CDN["CDN: public page shell/catalog"]
    CDN --> O["Origin public endpoint"]
    B --> API["Private account API"]
    API --> AUTH["Authenticate + authorize"]
    AUTH --> L1["Caffeine scoped projection"]
    L1 -->|miss| R["Redis scoped projection"]
    R -->|miss| DB["Account/order source"]
```

Headers:

- Public catalog page: `public, max-age=30, s-maxage=120` if free of personalized fields.
- Private account widget: `private, no-store`.
- Static assets: `public, max-age=31536000, immutable` on content-hashed URLs.

If the server renders the widget directly into the HTML, the HTML becomes personalized and ceases to be a public shell. Split into separate APIs/fragments or apply private policies to the whole response.

## 40. Final Decision Table for HTTP Cache Policies

| Question | If YES | Direction |
| --- | --- | --- |
| Is body identical for every user/tenant? | Yes | Consider shared caching |
| Does body depend on `Authorization`/`Cookie`? | Yes | Bypass shared cache by default |
| Does body contain PII/billing/private fields? | Yes | `private, no-store` |
| Is short browser storage acceptable? | Yes | Short `private max-age` after risk review |
| Must every request revalidate? | Yes | `private, no-cache` + authz before `304` |
| Is public response localized? | Yes | Canonical `Vary`/cache key |
| Does response vary by currency/geo? | Yes | Allowlisted variant dimensions |
| Can permissions change within freshness window? | Yes | `no-store` or current authz + strict validator |
| Does the CDN override headers? | Yes | Fix provider rules and test |
| Is a service worker active? | Yes | Test Cache Storage/logout |
| Can the source not absorb bypass QPS? | Yes | Scoped internal cache + staged capacity rollout |
| Cannot prove safe partitioning? | Yes | Do not shared-cache |

## 41. CORS and `Vary: Origin`

An API may emit differing CORS headers per `Origin`. If a public/shared-cached response omits `Vary: Origin`, the CDN can reuse `Access-Control-Allow-Origin` from another origin.

Example:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Notes:

- Echo `Origin` only after validating against an allowlist; never reflect arbitrary origins.
- Never combine wildcard origin with credentialed requests.
- Whenever CORS headers vary by `Origin`, include `Vary: Origin` if cached.
- `Vary: Origin` does not protect personalized content.
- Private APIs should still bypass shared caches and send `private, no-store`.
- Test preflight `OPTIONS` caching separately; preflight responses must never grant data access.
- CORS is a browser cross-origin control, not server-side authorization.

## 42. Content Negotiation and `Vary: Accept-Encoding`

A representation may be compressed (`gzip`/`br`) or formatted as JSON/XML. Shared caches must track variants properly:

```http
Vary: Accept, Accept-Encoding
Content-Type: application/json
Content-Encoding: br
```

Without variant separation, caches can serve bytes with mismatched encodings or content types. Still, avoid dumping unnecessary headers into `Vary` if the representation does not depend on them.

For private responses, `private, no-store` remains the baseline; `Vary` aids representation correctness without making responses shared-safe.

## 43. Sample Endpoint Contract for an E-Commerce App

Concrete decision table:

| Endpoint | Body Depends On | HTTP Policy | Internal Cache |
| --- | --- | --- | --- |
| `GET /catalog/p17` | Public title/base price, locale/currency | `public` short TTL + ETag; Vary locale if needed | Caffeine/Redis public projection |
| `GET /account/summary` | User + tenant + role | `private, no-store` | Scoped internal projection post-authz |
| `GET /orders` | User + tenant + permission | `private, no-store` | Page/query cache by subject/policy generation |
| `GET /member/discount` | Membership/policy | `private, no-store` | Scoped key, short hard age |
| `GET /assets/app.hash.js` | Static versioned bytes | `public`, long `max-age`, `immutable` | CDN |
| `GET /auth/session` | Session state | `private, no-store` | No HTTP cache |

This is a baseline; adjust each endpoint to its data classification and business freshness.

## 44. Spring Security: Authentication/Authorization Before Controllers

Illustrative configuration:

```java
@Configuration
@EnableMethodSecurity
public class SecurityConfiguration {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**").permitAll()
                .requestMatchers("/api/account/**").authenticated()
                .requestMatchers("/api/orders/**").authenticated()
                .anyRequest().permitAll())
            .build();
    }
}
```

Filter-chain authentication alone does not prove the user can read every resource. Services enforce resource/tenant authorization:

```java
public AccountSummary loadAuthorizedSummary(
        AuthenticatedPrincipal principal) {
    authorization.requireAccountRead(
        principal.subjectRef(), principal.tenantRef());

    CacheScope scope = CacheScope.fromTrustedPrincipal(principal);
    return cachedSummaryLoader.load(scope);
}
```

Architectural example; type/method names are illustrative. Avoid accepting tenant from query/body without checking against the principal. Align method security with service authorization; cache interceptors must never execute before authorization decisions.

## 45. Internal Cache: Separating Authorization and Loaders Carefully

A controllable pattern:

```java
public AccountSummary getSummary(AuthenticatedPrincipal principal) {
    authorization.requireAccountRead(
        principal.subjectRef(), principal.tenantRef());

    CacheScope scope = CacheScope.fromTrustedPrincipal(principal);
    return cachedLoader.load(scope);
}

@Cacheable(
    cacheNames = "accountSummary",
    key = "#scope.tenantRef + ':' + #scope.subjectRef + ':projection-v3:policy-' + #scope.policyGeneration"
)
public AccountSummary load(CacheScope scope) {
    return repository.loadSummary(scope.tenantRef(), scope.subjectRef());
}
```

Spring SpEL-like pseudocode; verify string concatenation and record property access on your exact Spring/SpEL version. `cachedLoader` must be a Spring bean called via proxy. Putting `getSummary` and `load` in the same class and calling `this.load` bypasses caching advice.

Authorization in `getSummary` must consult current trusted policies. If policies can change between the check and cache HIT, enforce policy-generation consistency or recheck at return time. For immediate-effect revocations, do not rely solely on generation TTLs.

## 46. Computing ETags from Canonical Authorized Representations

An opaque ETag can be computed from serialized bytes after authorization and projection complete:

```java
byte[] body = objectMapper.writeValueAsBytes(authorizedView);
byte[] digest = MessageDigest.getInstance("SHA-256").digest(body);
String etag = "\"" + Base64.getUrlEncoder()
    .withoutPadding()
    .encodeToString(digest) + "\"";
```

Illustrative example; consider weak vs. strong validator semantics, canonical serialization, content encoding, and Spring ETag configuration. Never log raw body digests.

Ensure:

- Body is already projected per current permissions.
- Serialization is deterministic if stable ETags are desired.
- Field/locale/currency/role changes alter the ETag.
- Hashing never replaces authorization checks.
- `304` returns only after authentication/authorization.
- Sensitive responses can use `no-store` and omit ETags to minimize reuse risk.

An ETag hashing the body can act as a stable fingerprint allowing content-guessing in some contexts; to resist enumeration, use keyed opaque validators or omit validators on sensitive private responses.

## 47. Response Headers for Public vs. Private Endpoints

Public endpoint:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120, stale-while-revalidate=30
ETag: "catalog-public-rev205-vi"
Vary: Accept-Language, Accept-Encoding
```

Private endpoint:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Pragma: no-cache
Expires: 0
```

Illustrative headers. The public ETag represents only the public projection; it excludes member discounts or account data. Private responses must never be overridden to cacheable by the CDN.

## 48. Test Matrix: Two Users, Two Tenants, Same URI

Mandatory integration test matrix whenever personalized responses exist:

| Request | Expected Status | Expected Body | Shared Cache |
| --- | --- | --- | --- |
| User A, tenant north | 200 | Data A/north | BYPASS |
| User B, tenant south | 200 | Data B/south | BYPASS |
| User B repeats A's URL | 200 | Only Data B/south | BYPASS |
| User A after logout | 401/redirect per contract | Never reuse body A | BYPASS |
| User A after revoke | 403/404 per contract | Never reuse stale ALLOW | BYPASS |
| User B sends A's ETag | 200 or authorized 304 for B | Never body A | BYPASS |
| Anonymous request | 401/redirect | Never personalized body | BYPASS |
| Public catalog, locale vi | 200 | Public vi | Cache variant vi |
| Public catalog, locale en | 200 | Public en | Cache variant en |

Verify statuses, bodies, headers, cache provider statuses, and source calls. Tests checking JSON bodies without checking `Cache-Control`/CDN behavior are incomplete.

## 49. MockMvc: Verifying `Cache-Control` and Principal Isolation

Test skeleton:

```java
@SpringBootTest
@AutoConfigureMockMvc
class PersonalizedResponseCacheTest {
    @Autowired MockMvc mvc;

    @Test
    void accountSummaryIsPrivateAndNotStored() throws Exception {
        mvc.perform(get("/api/account/summary")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Cache-Control", "private, no-store"));
    }

    @Test
    void differentPrincipalsReceiveDifferentRepresentations() throws Exception {
        String alice = mvc.perform(get("/api/account/summary")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andReturn().getResponse().getContentAsString();

        String bob = mvc.perform(get("/api/account/summary")
                .with(user("bob").roles("USER")))
            .andExpect(status().isOk())
            .andReturn().getResponse().getContentAsString();

        assertNotEquals(alice, bob);
    }
}
```

Skeleton needing MockMvc/Test security imports, fixtures, and real tenant/role setup. `assertNotEquals` is only a baseline check; assert exact fields proving user A never sees tenant/user B.

Also test exception responses, 304s, redirects, CORS, service workers/browsers, and edge providers. MockMvc does not simulate a CDN.

## 50. Testing `ETag`/`304` Never Bypasses Authorization

Test scenario:

1. User A GETs summary, receiving body A and ETag A.
2. User B GETs the same URL sending `If-None-Match: <ETag A>`.
3. Origin authenticates/authorizes B.
4. When B's representation differs, origin returns 200 with body B and ETag B.
5. Never return 304 merely because ETag A matches a shared cached object.
6. User A gets revoked; requests carrying ETag A must never receive 304 reusing stale bodies.
7. Test the same user across a policy generation change.
8. Test the same user across a tenant membership change.

With `private, no-store`, browsers should not retain representations under HTTP caching; if the server still handles conditional requests from other clients, authorization must run first.

## 51. Testing CDNs and Reverse Proxies in Staging

Staging tests should run against production-like URLs/domains and rules:

- Send request A and check edge status (HIT/MISS/BYPASS).
- Send request B to the same URL with a different token/cookie.
- Confirm personalized routes always report BYPASS on shared caches.
- Send an anonymous request after request A; must not get body A.
- Verify response headers returned from the edge, not just the origin.
- Test 404/403/429/503 error responses.
- Test redirects and `Set-Cookie`.
- Test query parameter/locale/currency variants on public routes.
- Test `If-None-Match`/`304` after account switching.
- Purge public tags and verify propagation.
- Test a temporary TTL-override rule in staging to prove tests catch misconfigurations.
- Save cache status/header evidence without storing raw tokens or private bodies.

Providers emit custom headers like `X-Cache`, `CF-Cache-Status`, or `Age`; names and meanings vary by CDN. Never assume identical header semantics across vendors.

## 52. Cache Poisoning and Request Normalization

Attackers can craft unusual headers/queries causing origins to generate responses that shared caches store erroneously.

Vectors:

- Unvalidated `Host` headers participating in absolute URL generation.
- `X-Forwarded-Host`/`Proto` not normalized by trusted proxies.
- Duplicate query parameters interpreted differently by origin vs. CDN.
- Differing header case/whitespace normalization.
- `Accept-Language`/currency parsed inconsistently.
- Origin reading cookies omitted from CDN cache keys.
- Request smuggling/proxy parsing discrepancies splitting cache vs. origin interpretation.

Controls:

1. Trusted proxy allowlists and canonical forwarded headers.
2. Host allowlists; never reflect unvalidated `Host` into cached responses.
3. Canonical query parsing and rejection of ambiguous duplicates.
4. Allowlist cache-key dimensions.
5. Bypass shared caches on authenticated/personalized routes.
6. Test edge/origin normalization parity.
7. Never cache malformed/invalid requests or auth errors under loose policies.

## 53. CORS Credentials, Origin Reflection, and Cache Isolation

If an API returns `Access-Control-Allow-Credentials: true`:

- Never send `Access-Control-Allow-Origin: *`.
- Validate `Origin` against an allowlist.
- Whenever responses depend on `Origin`, emit `Vary: Origin`.
- Keep credentialed personalized responses `private, no-store`.
- Preflight responses may cache by method/headers with exact `Vary` dimensions.
- Never treat CORS as authentication: non-browser clients ignore CORS.
- Server-side authorization is always required.

Test allowed origins, disallowed origins, missing `Origin`, preflight `OPTIONS`, and multiple users/tenants.

## 54. Capacity and Hit-Ratio Model for Hybrid Designs

Assume:

- Public catalog receives 40,000 requests/s.
- CDN public cache hit ratio is 95%.
- Account API receives 8,000 requests/s.
- HTTP shared caching is bypassed for Account API.
- Caffeine L1 hit ratio is 70% on account requests.
- Redis L2 hit ratio is 90% on L1 misses.
- DB/background baseline is 500 reads/s.

Public origin requests:

\[
Q_{public,origin}=40.000(1-0{,}95)=2.000/s
\]

Account Redis lookups:

\[
Q_{account,L2}=8.000(1-0{,}70)=2.400/s
\]

Account DB cache misses:

\[
Q_{account,DB}=2.400(1-0{,}90)=240/s
\]

Total DB reads in this model:

\[
Q_{DB,total}=500+240=740/s
\]

Removing internal caches while bypassing the CDN on Account API could drive DB demand near 8,500/s (with baseline) instead of 740/s. Even with internal caches, the auth service, API pods, and Redis still process all 8,000 account requests/s.

This is a simplified model omitting key skew, query batching, single-flight, negative lookups, writes, replica lag, and invalidations. Measure each tier using conditional hit ratios; never multiply L1 and L2 ratios over the wrong denominator.

## 55. Memory/Cardinality for Internal Personalized Projections

Assume:

- 200,000 active subjects.
- Average 2 tenant memberships per subject.
- 3 locale/currency/projection variants.
- 1.5 KiB average serialized projection.
- One key retained per combination.

Estimated entries:

\[
N=200.000\times2\times3=1.200.000
\]

Approximate payload memory:

\[
M=1.200.000\times1{,}5\ \mathrm{KiB}
\approx1.716{,}6\ \mathrm{MiB}
\]

This covers payload only; add Redis key overhead, object overhead, allocator fragmentation, replication, persistence, and overlap peaks when policy generations rotate.

Required controls:

- TTL/hard age and `maxmemory` policies.
- Cardinality budgets per subject/tenant/variant.
- Never add raw cookies/tokens as key dimensions.
- Invalidate old policy generations or let TTLs reclaim within horizon.
- Monitor evictions and source refills.
- Keep headroom for rolling deployments.
- Avoid caching combinations that are never actually accessed.

## 56. Rollout Plan When Switching a Personalized Route to Bypass CDN

A system that mistakenly cached personalized responses must fix both correctness and source capacity.

**Phase 0 — Containment**

1. Disable shared caching on affected routes using reviewed rules.
2. Emit `private, no-store` from the origin for personalized responses.
3. If data leakage is possible, trigger your security incident process.
4. Stop the CDN from storing new objects immediately; do not wait for old TTLs to expire while exposure continues.
5. Purge affected objects/tags after fixing origin policies.
6. Avoid purging the entire zone if a narrower scope can be isolated.

**Phase 1 — Verification**

1. Send requests across two principals/tenants.
2. Verify edge cache statuses and response headers.
3. Check bodies/ETags/304s after logout/revocation.
4. Inspect service workers and browser Cache Storage.
5. Confirm origin authorization runs before cache lookups/conditional responses.
6. Verify application cache key scoping.

**Phase 2 — Capacity Canary**

1. Bypass a small route cohort or traffic fraction.
2. Monitor origin QPS, auth service QPS, Redis/Caffeine hit ratios, and DB pools.
3. Check single-flight/hot-key behavior.
4. Ramp traffic in steps with stop thresholds.
5. If source budgets saturate, pause rollout and improve internal cache capacity/key accuracy.

**Phase 3 — Completion**

1. Enable bypass across the entire personalized route.
2. Retain CDN caching for public shells/assets/catalogs.
3. Verify across edge POPs and error responses.
4. Confirm purge completion via edge probes.
5. Archive evidence and add route policy regression tests.
6. Monitor post-deploy long enough to observe TTL, browser, and service worker behavior.

## 57. Feature Flags and Config Rollouts Need a Single Source of Truth

Policies can be managed per route:

```yaml
httpCachePolicy:
  routes:
    - pattern: /assets/versioned/**
      classification: PUBLIC_IMMUTABLE
      sharedCache: true
      browserTtlSeconds: 31536000
      sharedTtlSeconds: 31536000
    - pattern: /catalog/public/**
      classification: PUBLIC_DYNAMIC
      sharedCache: true
      browserTtlSeconds: 30
      sharedTtlSeconds: 120
      vary: [Accept-Language, Accept-Encoding]
    - pattern: /api/account/**
      classification: PERSONALIZED_SENSITIVE
      sharedCache: false
      cacheControl: private, no-store
    - pattern: /api/orders/**
      classification: PERSONALIZED_SENSITIVE
      sharedCache: false
      cacheControl: private, no-store
```

Illustrative policy schema, not a built-in Spring/CDN schema. Require:

- Validation of route overlaps and rule precedence.
- Default-deny shared caching for unknown authenticated routes.
- CI checks ensuring new routes never fall under public wildcards.
- Version-controlled and peer-reviewed configurations.
- Automated parity checks across CDN/gateway/origin policies.
- Feature flags blocked from enabling shared cache without completed security review.
- Clear owners and rollback plans.

Adding a new controller route must never inherit a public cache rule implicitly via a broad prefix match.

## 58. Invalidation Matrix for Personalized Responses

| Event | Internal Cache | HTTP/Browser/CDN |
| --- | --- | --- |
| Profile update | Invalidate subject projection | `private, no-store`; private cached clients revalidate/clear |
| Order status update | Invalidate order/dashboard projections | `private, no-store` |
| Role grant/revoke | Bump policy generation + invalidate affected entries | Purge any wrongly cached shared objects; force reauth/revalidate |
| Tenant membership change | Invalidate tenant-scoped projections | Refresh logout/session context; private response |
| Account disabled | Reject authorization immediately | Purge mistaken public entries; `no-store` |
| Locale/currency preference | Switch variant key | Private variant or `Vary` if public |
| Public catalog update | Invalidate public projection by tag/revision | Purge public CDN tag or revalidate ETag |
| Logout | Revoke session/clear app cache appropriately | Clear service worker/Cache Storage; `no-store` |
| Schema/projection deploy | Version key/namespace and migrate safely | Update public ETag/version where relevant |

Never depend on a single `DEL` event. Events can lag or drop; read-time authorization, policy generations, and hard expirations provide layered safety.

## 59. Runbook: Detecting a Personalized Response Was Shared-Cached

**Symptoms:** user B receives A's data, CDN reports `HIT` on an authenticated route, or `ETag`/`304` serves the wrong principal.

### Containment

1. Assign an incident ID and preserve edge/origin metadata safely.
2. Identify affected routes, response classes, POPs, cache key configs, and exposure window.
3. Disable shared caching/enable bypass for the route via approved emergency config.
4. Set `Cache-Control: private, no-store` at the origin.
5. Block stale authorization at the origin; fail closed when permissions cannot be verified.
6. Purge targeted objects/tags once the origin is safe.
7. Never paste private bodies or tokens into incident channels.

### Investigation

1. Compare CDN cache key against true representation dimensions.
2. Inspect `Cookie`/`Authorization` forwarding and cache-key allowlists.
3. Inspect TTL override rules, `public`/`s-maxage`, stale directives, and error caching.
4. Inspect `Vary`, query parameters, locale/currency, and CORS `Origin`.
5. Inspect `ETag` generation and `304` paths.
6. Inspect gateway authorization order.
7. Inspect service workers and browser Cache Storage.
8. Inspect internal Redis/Caffeine key scoping.
9. Identify affected principals/tenants/representations using audit metadata.
10. Add regression tests and staged provider tests.

### Recovery

1. Re-enable public caching only for cleanly separated public representations.
2. Run two-principal/two-tenant tests against the edge.
3. Confirm `BYPASS` cache status on private routes.
4. Confirm public routes still `HIT` on valid variants.
5. Audit source/authz logs and incident impact.
6. Complete organizational security incident follow-up.

## 60. Runbook: User Revoked Yet Old Responses Remain Usable

1. Confirm revocation committed at the identity/policy source.
2. Verify origin authorization rejects new requests immediately per contract.
3. Never wait on cache TTLs for old permissions to expire.
4. Invalidate internal subject/tenant projections or increment policy generation.
5. Verify Caffeine pods received invalidations/replays.
6. Verify outdated Redis entries are rejected under lower policy generations.
7. If the CDN cached anything erroneously, purge affected representations.
8. Check browser/service worker behavior; sensitive responses must use `no-store`.
9. Test both fresh requests and conditional requests carrying old ETags.
10. Verify in-flight responses and background jobs cannot write back old projections.
11. Monitor authorization rejections, stale generation rejections, and source load.
12. Record audit evidence and security incident resolution.

**Permission revocation is a correctness/security event**, not merely a cache invalidation task.

## 61. Metrics Needed at Every Layer

| Layer | Metrics |
| --- | --- |
| Browser/client | Private cache behavior via synthetic tests; never collect private bodies |
| CDN/edge | HIT/MISS/BYPASS, Age, origin fetches, purge propagation, error caching |
| Gateway | Authenticated requests, route classification, cache bypass decisions |
| Spring API | Response `Cache-Control` class, 200/304/401/403/404/5xx, latency |
| Authorization | Allow/deny/unknown, policy generation, latency/errors |
| Caffeine L1 | Conditional hit ratio, evictions, entry age, memory |
| Redis L2 | Conditional hit ratio, errors, latency, memory, key cardinality |
| Source | DB QPS, pool wait, replica lag, slow queries |
| Invalidation | Outbox lag, consumer lag, generation mismatches, failed purges |
| Security | Cross-tenant guard rejects, unexpected shared HITs, stale-policy rejects |

Never put raw subject IDs, tenant IDs, emails, cookies, or tokens in metric labels. Keep cardinality low and store opaque references in access-controlled traces.

## 62. Alerts and SLIs for Personalized HTTP Caching

Actionable alerts:

- Shared-cache HIT on a personalized route: security/correctness alert.
- Response with private body emitting `Cache-Control: public`/`s-maxage`: high severity.
- Synthetic user A/B probes receive matching private representations: incident.
- `304` returned to the wrong principal representation scope: incident.
- Stale policy-generation HIT after revocation: incident.
- CDN purge pending past freshness/security deadline: alert.
- Origin QPS exceeding budget during CDN bypass: capacity alert.
- Abnormal growth in Caffeine/Redis private key cardinality: capacity alert.
- Service worker test detects Cache Storage entry for private route: regression.

Suggested SLI:

> 100% of synthetic requests on personalized routes must yield shared-cache decision `BYPASS` and must never return another principal's representation.

In production telemetry, you cannot inspect private response bodies on every request. Combine edge status, route classification, response headers, trace decisions, and synthetic probes. Never treat absent metrics as healthy.

## 63. Security Regression Testing per Release

CI/staging gates:

- Unit tests for policy resolvers and `Cache-Control` mapping.
- Spring MockMvc tests for headers/statuses.
- Integration tests against real Caffeine/Redis or test providers.
- Two-user/two-tenant tests on identical URIs.
- `ETag`/`If-None-Match` tests after role/tenant changes.
- Authorization revocation/logout tests.
- Negative caching tests for 404/403/429/503.
- Staging CDN/reverse proxy tests verifying edge status.
- Service worker/browser tests for Cache Storage.
- Cache poisoning/normalization tests.
- Load tests for bypass rollout/source budgets.
- Config diff checks flagging new public route wildcards.

Controller unit tests alone cannot prove the production CDN bypasses caching. CDN tests alone cannot prove internal Redis keys isolate tenants. Multiple layers of evidence are essential.

## 64. Integrated Practice: Multi-Tenant Dashboard

A SaaS application has:

- 100,000 active users.
- 2,000 tenants.
- A dashboard combining public product cards and private account/order widgets.
- 20 Spring Boot pods.
- Caffeine L1 per pod, shared Redis L2.
- A CDN in front of the gateway.
- Users authenticated via session cookies.
- Some users belonging to multiple tenants with different roles.
- Public product cards updating every 2 minutes.
- Account/order data mutable at any time.
- Permission revocations required to take effect within 2 seconds.
- CDN serving 30,000 requests/s for the dashboard shell.
- Prior to redesign, CDN dashboard shell hit ratio was 90%.
- Private widget API receiving 6,000 requests/s.
- Caffeine hit ratio 65% on private widget traffic.
- Redis hit ratio 92% on Caffeine misses.
- DB/background baseline 300 reads/s.
- DB total safe capacity 1,200 reads/s.
- A legacy CDN rule caching all GETs under `/dashboard/*` for 60 seconds.
- A service worker currently runtime-caching all JSON GETs.
- Origin computing ETags solely from account row revision without policy generation.
- Redis internal keys keyed solely by account ID without tenant/user.

### Requirements

Design policies and a rollout such that:

1. Public dashboard shells remain CDN-cacheable.
2. Private account/order widgets are never shared-cached.
3. Browsers/service workers do not retain sensitive data against policy.
4. Internal Caffeine/Redis caches never mix users/tenants.
5. Permission revocations take effect within 2 seconds.
6. `ETag`/`304` never reuses mismatched representations.
7. DB stays inside safe capacity when bypassing CDN on private routes.
8. Invalidation events replay cleanly and old loaders cannot write backward.
9. Tests prove cross-user/cross-tenant isolation.
10. Metrics, alerts, and incident runbooks are complete.

## 65. Design Solution for the Multi-Tenant Dashboard

### Separate Representations

Define dedicated routes:

- `/dashboard/shell`: HTML layout containing zero user names, tenant-specific navigation, account/order data, or personalized recommendations.
- `/catalog/public`: public product cards with allowlisted locale/currency variants.
- `/api/account/summary`: private account projection.
- `/api/orders`: private order list.
- `/api/auth/session`: session/identity state, `no-store`.

The CDN caches only shells/assets/public catalogs. Narrow the legacy `/dashboard/*` rule: `/dashboard/shell` is cacheable; `/dashboard/private` and all authenticated APIs must bypass.

### HTTP Headers

Shell:

```http
Cache-Control: public, max-age=30, s-maxage=120, must-revalidate
Vary: Accept-Language, Accept-Encoding
```

Private account/order:

```http
Cache-Control: private, no-store
Pragma: no-cache
Expires: 0
```

30/120s are initial values for public data tolerating up to 2 minutes of staleness; tighten TTLs or revalidate if stricter freshness applies. Private responses never carry `public`/`s-maxage`. Error/redirect responses obey private policies too.

### Browsers and Service Workers

- Restrict the service worker allowlist to explicitly identified static versioned assets and public shells/catalogs.
- Exclude `/api/account/*`, `/api/orders/*`, `/api/auth/*` from runtime JSON caching.
- Clear app-managed private caches on logout/account switch.
- Send `no-store` on sensitive HTTP responses.
- Verify via browser tests that back/forward navigation cannot restore old private responses after logout/revocation.

### Authorization

Every private request must:

1. Authenticate session/token.
2. Resolve trusted subject and active tenant.
3. Verify current permissions for action/resource.
4. Resolve current policy generation.
5. Build scoped internal key.
6. Read Caffeine/Redis.
7. Reject entries carrying older policy generations/revisions.
8. Return only the authorized projection.

The 2-second permission revocation deadline requires policy updates plus propagation/read-time enforcement within 2 seconds. Whenever that cannot be guaranteed, fail closed or verify authoritative permissions on every request rather than trusting long TTLs.

## 66. Internal Cache Keys and Values for Account/Order Projections

Keys must never be bare account IDs. Logical key:

```text
accountSummary:
  tenantRef
  subjectRef
  projectionVersion
  policyGeneration
  accountRevision
```

Serialized example:

```text
cache:account-summary:v3:t=tenant-opaque-17:s=subject-opaque-42:policy=91
```

You do not necessarily need `accountRevision` inside the key if values carry revisions and read paths enforce a revision floor; choose by strategy. Policy generation must advance whenever permissions/tenant memberships change permitted fields.

Values include only the projection required by the endpoint:

```json
{
  "projectionVersion": 3,
  "tenantRef": "tenant-opaque-17",
  "subjectRef": "subject-opaque-42",
  "policyGeneration": 91,
  "sourceRevision": 205,
  "producedAt": "2026-12-05T04:00:00Z",
  "payload": {
    "displayName": "An",
    "openOrders": 2
  }
}
```

Never store raw session tokens, authorization headers, full JPA entities, or unneeded private fields. Before using values, the service checks tenant, subject, projection, policy generation, source revision, and age. Key partitioning provides isolation; current authorization governs access.

## 67. TTLs and Invalidation for the Integrated Design

Initial settings:

| Cache | TTL / Hard Age | Invalidation |
| --- | --- | --- |
| Public shell | Browser 30s, CDN 120s | Deploy/content version, purge tag |
| Public catalog | Per freshness target; max 120s assumed | Product update/tag/revision |
| Account summary L1 | 5s | Policy/profile/order event + generation |
| Account summary Redis | 10s | Durable event + policy generation |
| Orders projection | Per business status freshness; e.g., 5–10s if tolerated | Order state event/revision |
| Authorization decision | Never cache ALLOW long; revoke ≤2s | Current authz check/policy generation |

Account/order TTLs are illustrative values requiring domain-owner sign-off. If order states need near-real-time updates, avoid 10s TTLs merely for convenience. To satisfy the 2-second revocation rule, current authz/generation guards must enforce the deadline independently of positive-data TTLs.

### Invalidation Flow

1. DB commits profile/order/role/tenant updates.
2. Transactional outbox writes event with entity revision and policy generation.
3. Consumers invalidate/advance generation in Redis.
4. Caffeine pods receive durable events/replays or validate generation on reads.
5. Old loaders cannot publish lower revisions/generations.
6. Probes verify accurate per-user/tenant representations.
7. CDN purges only affected public projections; private routes always bypass.

Never rely solely on fire-and-forget Pub/Sub if dropped events can preserve stale permissions past 2 seconds.

## 68. Capacity Calculations for the Scenario

### Public Dashboard Shell

30,000 requests/s at 90% CDN hit:

\[
Q_{shell,origin}=30.000(1-0{,}90)=3.000/s
\]

These are shell origin requests, separate from the private widget API. The CDN still offloads substantial public traffic.

### Private Widget with Caffeine and Redis

6,000 requests/s at 65% Caffeine L1 hit:

\[
Q_{L1miss}=6.000(1-0{,}65)=2.100/s
\]

92% Redis L2 hit on L1 misses:

\[
Q_{DB,widget}=2.100(1-0{,}92)=168/s
\]

Plus 300/s DB/background baseline:

\[
Q_{DB,total}=300+168=468/s
\]

Given 1,200/s safe DB total capacity, modeled headroom is:

\[
1.200-468=732/s
\]

### Cold Cache After a Policy Generation Change

If both L1 and Redis go cold together, desired widget source demand approaches 6,000/s plus 300/s baseline:

\[
Q_{DB,cold}=6.300/s
\]

That far exceeds the 1,200/s safe capacity. Maximum assumed source fallback budget is:

\[
1.200-300=900/s
\]

Excess demand must coalesce/queue within deadlines or reject/degrade per contract; pods must never bypass limiters. Rollouts changing policy generations require canaries, quota-limited warmups, and global source budgets.

### Model Limitations

Calculations assume steady hit ratios and Redis hits computed over L1 misses. They omit auth service QPS, key skew, replica lag, invalidation bursts, query batching, writes, network/CPU, and evictions. Measure real admitted/denied source reads, not just DB QPS.

## 69. Acceptance Tests for the Multi-Tenant Dashboard

Tests must verify both security and performance contracts.

| Test | Setup | Expected Outcome |
| --- | --- | --- |
| Same URI, user A then B | Two distinct principals | Separate bodies A/B, edge `BYPASS` |
| Same user, two tenants | Different memberships | Tenant scopes never collide |
| Same account, role changes | Policy generation bumped | Old projection rejected |
| Revoke permission | Revocation committed | New requests denied within 2s |
| ETag from A sent by B | `If-None-Match` A | Never reuse body A / wrong `304` |
| Logout then account switch | Browser/service worker state | Old account body never shown |
| Legacy CDN wildcard rule | `/dashboard/*` | Private routes `BYPASS`, shell `HIT` |
| Service worker JSON rule | Account/orders APIs | No private Cache Storage entry |
| Stale Redis policy value | Older policy generation | Rejected with bounded source fallback |
| Caffeine pod misses event | Old L1 value | Read-time generation check/fail closed |
| Late old loader | Old rev/policy | Conditional publish rejects |
| Public locale variants | vi/en requests | Exact `Vary`/cache-key variants |
| CORS origins | Allowed/disallowed `Origin` | Allowlist + `Vary: Origin`, zero leakage |
| 404/403 responses | Different permissions | Never shared-cached |
| Cold cache post-rollout | All internal keys absent | Source QPS stays inside 900/s budget |
| Pending CDN purge | Old public content | Stays verifying until edge probes confirm |

### Example Header Assertions

- Account/order responses always emit `private, no-store`.
- Public shells emit approved `public` directives.
- Auth/session responses never emit `public`.
- Personalized responses never emit `s-maxage`/`public`.
- `Vary` includes only valid representation dimensions.
- Error/redirect/304 paths enforce consistent policies.

### Example Internal Key Assertions

- Keys contain opaque tenant and subject refs.
- Changing policy generations produces distinct keys/guards.
- Raw tokens/cookies never appear in Redis keys.
- Identical user IDs across two tenants never collide.
- Projection version bumps never deserialize incompatible older values.

## 70. Controlled Rollout and Rollback

### Pre-Rollout

1. Put route classifications and response headers in code.
2. Replace CDN wildcards with public path allowlists and authenticated bypasses.
3. Fix service worker runtime cache allowlists.
4. Add internal keys with tenant/subject/policy generation.
5. Enforce current authorization checks before cache HITs.
6. Add source budgets, single-flight, and stale-generation rejections.
7. Run unit, MockMvc, Redis/Caffeine integration, and staging CDN tests.
8. Prepare targeted purge plans for mis-cached objects.
9. Confirm dashboards/alerts and on-call ownership.

### Canary

1. Enable bypass on one cohort/route first.
2. Verify `BYPASS` CDN status on private routes.
3. Verify public shells still `HIT`.
4. Watch origin/authz/Redis/DB QPS.
5. Verify the 2-second revocation SLI.
6. Verify source budgets and API p95/p99.
7. Pause immediately on cache-key leaks, stale policies, or source pressure.

### Rollback

Code rollbacks must never restore known-bad wildcard CDN rules. Keep security bypasses intact. Internal cache optimizations or new features may roll back while keeping authorization and private headers. When older Redis key schemas remain, handle namespace versioning/read compatibility cleanly rather than wiping Redis to roll back.

## 71. Anti-Patterns When Caching Personalized HTTP Responses

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Cache every GET by URL | Cross-user leakage | Route classification and private bypasses |
| Use `public`/`s-maxage` on account APIs | Shared caches store private bodies | `private, no-store` |
| Assume `private` blocks browser storage | Shared-device exposure | `no-store` for sensitive data |
| Confuse `no-cache` with `no-store` | Data stored yet revalidated | Pick exact directive |
| Use `Vary: Cookie` instead of authz | High cardinality, wrong policy | Bypass shared caches |
| Treat `Vary: Authorization` as security | Provider configs still fail | Edge bypass + origin authz |
| Key solely on account ID | Cross-tenant collisions | Tenant + subject + policy scope |
| Use raw bearer tokens as keys | Secret exposure/cardinality/rotation | Opaque stable refs |
| Cache HIT before authorization | Private data bypasses checks | Authenticate/authorize first |
| Return `304` before authz | Browser reuses stale body | Authorize before validator checks |
| Base ETag solely on DB row version | Role-tailored bodies share validators | Hash projection/policy version |
| Rely on `Set-Cookie` for `no-cache` | Providers behave inconsistently | Explicit headers/provider rules |
| Let CDN override `Cache-Control` | Private responses get stored | Allowlist config + edge tests |
| Server-render private data into public shell | Personalized HTML gets shared-cached | Split shell/API or mark private |
| Cache all JSON in service worker | Private data lingers post-logout | Allowlist public routes |
| Cache 403/404 by shared URI | Denial/absence leakage | Private error policies |
| `stale-while-revalidate` on authz data | Reuses revoked permissions | Current authz/fail closed |
| Cache public price with member discount | Private fields leak | Split projections |
| DEL Redis while forgetting Caffeine | Pods retain stale data | Durable L1 invalidation/revision guards |
| Test with MockMvc only | CDN misconfigurations slip through | Staging provider tests |
| Test CDN only | Internal Redis keys lack scope | Application integration tests |
| Bypass CDN globally without capacity plan | Origin overload | Canary/source budgets |
| Vary on all headers/cookies | Cardinality/memory surge | Allowlist dimensions |
| Treat CORS as authorization | Non-browser clients bypass | Server-side authz |
| Skip purging legacy objects after fixes | Edge keeps serving old objects | Targeted purge + edge verification |

## 72. Design Acceptance Checklist

### Data Classification and Architecture

- [ ] Every endpoint has an explicit representation/data classification.
- [ ] Public shells contain zero private fields.
- [ ] Personalized HTML/APIs carry private policies.
- [ ] Shared caches cover only verified public representations.
- [ ] CDN/gateway rules use allowlists rather than authenticated GET wildcards.
- [ ] Service workers exclude sensitive API routes from caching.

### HTTP Semantics

- [ ] `Cache-Control` accurately separates `public`/`private`/`no-store`/`no-cache`.
- [ ] `max-age`/`s-maxage` match freshness contracts.
- [ ] `Vary` lists only headers altering representation.
- [ ] `Cookie`/`Authorization` are never assumed to act as cache keys automatically.
- [ ] `Set-Cookie`/error/redirect/`304` paths enforce valid policies.
- [ ] `ETag`/`Last-Modified` reflect authorized representations.
- [ ] Authorization runs prior to `304`.
- [ ] CORS `Origin` allowlists and `Vary: Origin` are accurate.
- [ ] CDN providers never override `private`/`no-store`.

### Internal Caffeine/Redis/Spring Cache

- [ ] Authorization executes before private cache HITs.
- [ ] Keys include tenant/subject/projection/policy dimensions.
- [ ] Raw tokens/cookies/PII stay out of keys/logs/metrics.
- [ ] Values are immutable allowlisted projections.
- [ ] Policy generation/source revision/hard age are verified.
- [ ] CREATE/update/role/revoke events invalidate properly.
- [ ] Durable replay/generation guards protect multi-pod L1s.
- [ ] Old loaders cannot overwrite newer data/policies.
- [ ] TTLs and memory/cardinality budgets measured.

### Verification and Operations

- [ ] Two-user/two-tenant tests run on identical URIs.
- [ ] Logout/revoke/account-switching tests pass.
- [ ] Cross-principal `ETag`/`304` tests pass.
- [ ] Staging CDN/reverse proxy tests check edge status.
- [ ] Service worker Cache Storage tests pass.
- [ ] Error-caching tests cover 404/403/429/5xx.
- [ ] Source QPS/headroom and cold-cache rollouts calculated.
- [ ] Metrics/alerts monitor private shared HITs, stale policies, and revoke SLIs.
- [ ] Incident, targeted purge, and rollback runbooks exist.
- [ ] Purge completion verified across origin/edge/client tiers as applicable.

+

## 73. Self-Check Questions Before Design Sign-Off

1. Why must `/api/account/summary` never be cached on a CDN solely by URL?
2. When do you pick `private, no-store` vs. `private, no-cache`?
3. Is `Vary: Authorization` enough to protect personalized responses?
4. Why can an ETag derived purely from account row revision fail when roles change?
5. Why must authorization execute before returning `304`?
6. Which dimensions belong in the internal cache key for account summaries?
7. How do you meet a 2-second permission revocation window if a Caffeine pod misses an invalidation event?
8. Calculate Redis L2 lookups/s and DB misses/s for 6,000 requests/s, 65% L1 hit, and 92% conditional L2 hit on L1 misses.
9. If both L1 and L2 go cold, what is the maximum DB fallback budget given 1,200/s DB capacity and 300/s baseline?
10. Why can a service worker still save a private response even when the origin sends `no-store`?
11. If a private widget is server-rendered inside an HTML shell, what `Cache-Control` must the HTML carry?
12. When a CDN returns `202` to a purge request, can you conclude the edge dropped all variants?
13. Why must raw bearer tokens never be used as Redis keys?
14. When user B sends user A's ETag, what must the origin do?
15. Why doesn't a high cache HIT ratio prove data is accurate or permissions remain valid?

## 74. Answers and Reasoning

**1.** Identical URLs yield user/tenant-dependent bodies. URL-based shared caching risks serving A's body to B. Bypass shared caches on personalized routes.

**2.** Sensitive data or data unsafe on shared devices requires `no-store`. `private, no-cache` allows local storage while forcing revalidation every time—use only if browser/device storage is acceptable.

**3.** No. `Vary` selects representations, not access control. CDNs may ignore/alter configurations, and tokens do not capture instant policy revocations. Bypass shared caches and enforce origin authz.

**4.** Roles/policies can alter bodies without changing account row revisions. Validators must reflect authorized projections/policy generations or be omitted for sensitive data.

**5.** `304` instructs clients to reuse stored bodies. Skipping authz allows a new principal's request to reuse an older representation.

**6.** At minimum tenant, subject, projection/schema version, and policy generation; add locale/currency or query dimensions whenever they alter bodies.

**7.** Read paths must verify current policy generations or current authorization—failing closed if unverifiable within deadline. Durable invalidation/replay reinforces rather than replaces this check.

**8.** L1 misses = 6,000 × 35% = 2,100/s. At 92% Redis hit, DB misses = 2,100 × 8% = 168/s.

**9.** DB fallback budget = 1,200 − 300 = 900 reads/s. Cold demand can approach 6,000/s; limiters must block/queue/degrade the excess rather than flooding the source.

**10.** Service worker JavaScript can explicitly invoke `CacheStorage.put`; audit runtime caching rules and route allowlists.

**11.** The entire HTML now contains private data, so it must carry a private policy (typically `no-store`) or move the widget to a separate endpoint.

**12.** No. `202` usually means the purge job was accepted. Check provider job status and edge probes across variants/POPs.

**13.** Tokens are secrets, rotate frequently, explode cardinality, risk leaking via keys/logs, and do not track real-time authorization state.

**14.** Authenticate/authorize B, determine B's representation, and return `304` only if the validator matches B's representation. Otherwise return `200` with B's body and ETag B.

**15.** Caches can swiftly return stale bodies, wrong tenants, or revoked permissions. Track correctness probes, source revisions, policy checks, and user-visible SLOs.

## 75. Conclusion

**Safe HTTP caching for personalized responses starts by distinguishing truly public representations from those tied to principals, tenants, or policies.** Neither a URL nor a GET request is public by default. Whenever responses carry personal data, permissions, or private state, shared caches must bypass by default; browser policies must likewise reflect data sensitivity and device sharing risks.

In DATA_CACHING, you can preserve CDN gains by caching public shells/assets/catalogs separately while backing private projections with Caffeine/Redis using tenant/subject/policy-scoped keys, current authorization checks, revision fencing, and bounded TTLs. `Cache-Control`, `Vary`, and `ETag` express HTTP semantics cleanly without replacing authentication, authorization, or provider config audits. Conditional `304` responses still demand authorization.

A design passes sign-off only when all three hold: **users never receive another user's representation; permission changes take effect within the freshness contract; and source/API capacity budgets hold during bypasses, invalidations, and cold caches**.
