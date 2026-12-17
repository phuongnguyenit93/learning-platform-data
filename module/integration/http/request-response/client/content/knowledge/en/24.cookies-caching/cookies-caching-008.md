# Vary, Authorization, and Avoiding Wrongly Shared Cache Entries

An integration API returns order details based on a Bearer token. A service calls `GET /v1/orders/42` with tenant A's token; the response contains the buyer's info, shipping address, and an `ETag`. A reverse proxy/CDN or application cache stores that response. Later, tenant B's request hits the same URL, and the cache serves tenant A's stored copy. The HTTP status is still `200 OK`, the JSON is still valid, and latency is even faster—yet data just crossed an authorization boundary.

This bug commonly occurs when systems use only the URL as the cache key, omitting `Authorization`, `Cookie`, tenant, locale, media type, or request headers that alter the representation. The `Vary` header is designed so HTTP caches distinguish representations by request headers; however, **`Vary` does not by itself authorize sharing authenticated responses**. Shared caches must also obey `Cache-Control` rules for requests carrying `Authorization`.

This lesson belongs to the **Cookies and Caching** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The module focuses on designing reliable HTTP clients from URIs, headers, methods, and responses to authentication, timeouts, retries, connection pooling, observability, and testing abnormal network scenarios. This lesson distinguishes HTTP caches from application caches, explains `Vary` and `Authorization`, and shows how to cache representations within proper security contexts using Java/Spring.

## 1. Two requests to the same URL may not share the same representation

Suppose an API supports:

- `Accept: application/json` or `Accept: application/xml`.
- `Accept-Language: vi` or `Accept-Language: en`.
- `Accept-Encoding: gzip` or `identity`.
- `Origin: https://portal.partner.example` producing distinct CORS responses.
- `Authorization: Bearer ...` identifying the user, tenant, and permissions.
- `Cookie: session=...` identifying a session.

Two requests with identical method and URL differing in any of these inputs may receive **different content, statuses, headers, or access rights**.

```http
GET /v1/catalog/42 HTTP/1.1
Host: api.partner.example
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip
Authorization: Bearer <token-A>
```

Another request:

```http
GET /v1/catalog/42 HTTP/1.1
Host: api.partner.example
Accept: application/json
Accept-Language: en
Accept-Encoding: gzip
Authorization: Bearer <token-B>
```

The URL matches, yet representations may differ by language, tenant, permissions, or personal data. If the cache key is only `GET + URL`, responses can be reused in the wrong context.

### 1.1. Model of an HTTP cache

An HTTP cache performs response lookup across two layers:

1. **Primary cache key:** minimally bound to request method and target URI per HTTP cache rules.
2. **Secondary key / variant selection:** request fields named in the response's `Vary` header used to pick the matching stored representation.

```mermaid
flowchart TD
    A["Incoming request"] --> B["Primary key<br/>method + target URI"]
    B --> C{"Stored response exists?"}
    C -->|No| M["Forward to origin"]
    C -->|Yes| D{"Fresh or permitted to reuse?"}
    D -->|No| V["Revalidate / fetch origin"]
    D -->|Yes| E["Read Vary from stored response"]
    E --> F{"Request fields match<br/>stored variant?"}
    F -->|No| M
    F -->|Yes| G{"Authorization/shared-cache<br/>rules allow?"}
    G -->|No| V
    G -->|Yes| H["Reuse representation"]
    M --> I["Store response if policy permits"]
    V --> J["Origin response / 304"]
    J --> I
```

This diagram is a conceptual model. Real HTTP caches also check cacheable methods, freshness, validators, request/response directives, `Age`, `Date`, `Warning`, and stored-response update rules. **Matching a key alone does not mean a response is allowed to be served.**

### 1.2. HTTP caches and application caches are not the same thing

| Cache type | Example | Applicable rules |
| --- | --- | --- |
| Browser/private HTTP cache | Dedicated cache for one user agent | HTTP caching semantics, user's cookie/auth context |
| Shared HTTP cache | CDN, reverse proxy, forward proxy | RFC 9111 shared-cache rules, especially for `Authorization` |
| Client-library HTTP cache | Transport/cache module implementing HTTP semantics | Library-dependent; verify RFC behavior and configuration |
| Application cache | Caffeine, Redis, Spring Cache | Application designs keys, isolation, TTL, invalidation |
| Data/query cache | Caches DTOs/entities or business results | Must partition by tenant/principal/authorization context when data depends on permissions |

A `@Cacheable` method or `Map<URI, DTO>` does not automatically understand `Vary`, `Cache-Control`, `ETag`, or `Authorization`. Conversely, a CDN following HTTP cache semantics knows nothing about internal tenant/role rules unless the origin expresses them properly.

**Never cite "the cache key matched Vary" to excuse an application cache lacking authorization partitioning.** Both layers must be designed and tested independently.

## 2. Vary: selecting representations by request headers

`Vary` is a response header specifying which request header fields can affect the representation. Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=60

{"message":"Hello"}
```

The cache stores the response as a variant paired with the `Accept-Language` and `Accept-Encoding` values from the request that produced it. Later requests wishing to reuse that variant must match under the listed fields' semantics.

### 2.1. Common Vary fields

| Response header | Request field used for variant selection | Example reason |
| --- | --- | --- |
| `Vary: Accept` | `Accept` | JSON vs. XML |
| `Vary: Accept-Language` | `Accept-Language` | `vi`/`en` content |
| `Vary: Accept-Encoding` | `Accept-Encoding` | `gzip`/`br`/`identity` |
| `Vary: Origin` | `Origin` | CORS `Access-Control-Allow-Origin` reflects request origin |
| `Vary: X-Api-Version` | `X-Api-Version` | Different contract/API versions |
| `Vary: X-Region` | `X-Region` | Region-specific representations if contract permits |
| `Vary: Cookie` | `Cookie` | Representation genuinely depends on cookies |
| `Vary: Authorization` | `Authorization` | Representation depends on credentials; usually warrants rethinking cache design |

### 2.2. Vary does not mean "cache every header"

Example response:

```http
HTTP/1.1 200 OK
Vary: Accept-Language
Cache-Control: public, max-age=120
```

The cache must separate `Accept-Language: vi` and `Accept-Language: en`. It does not automatically separate any other request headers unless listed in `Vary` or covered by the primary key/other cache policies.

If the representation also depends on `X-Tenant-Id` while the response only emits `Vary: Accept-Language`, a shared HTTP cache can reuse responses across tenants whenever other cache conditions hold. That is a contract bug in origin/cache configuration.

**Enumerate every request input that truly affects the response**: authorization, cookies, tenant, role, locale, content negotiation, API version, region, feature flags, and custom headers. Then decide whether the response should be shared-cached at all or restricted to `private`/`no-store`.

### 2.3. Variant matching rules

- `Vary` names are header field names; field name comparison is case-insensitive.
- Caches must compare request field values per HTTP and field-specific matching rules; never normalize headers arbitrarily.
- A request omitting a `Vary`-listed field is not equivalent to a request sending that field with an empty value.
- A response with multiple `Vary` fields must match **all** listed fields.
- If a response has `Vary: *`, the cache cannot match it against another request as an ordinary variant; that response must not be reused via normal variant matching.
- If a representation begins varying on a new request field, the origin must update `Vary` consistently across related responses; stale metadata in caches can break variant selection.

### 2.4. Vary: Origin example for CORS

An API reflecting allowed origins:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://portal-a.example
Vary: Origin
Cache-Control: public, max-age=60
```

If this response is cached and returned to `Origin: https://portal-b.example` without variant checks, browsers may receive wrong CORS headers. `Vary: Origin` lets caches isolate variants; CORS allowlisting must still run on the origin/gateway.

If the server always returns `Access-Control-Allow-Origin: *` for uncredentialed public resources, the response may not need to vary by Origin. `Vary` choices must reflect **how the server generates responses**, rather than adding headers blindly to "feel more secure."

## 3. Authorization and shared caches per RFC 9111

HTTP caching enforces special rules for requests carrying `Authorization`. Under RFC 9111 §3.2, a **shared cache MUST NOT reuse a response to a request containing `Authorization` unless the response explicitly permits shared caching** via one of these response directives:

- `public`
- `s-maxage`
- `must-revalidate`

This rule prevents an authenticated request's response from leaking to other callers via a shared cache. However, adding a shared-caching directive is an **origin decision** and is safe only if the representation is genuinely safe to share.

### 3.1. Vary: Authorization does not override the Authorization rule

Example:

```http
HTTP/1.1 200 OK
Vary: Authorization
Cache-Control: max-age=60
```

`Vary: Authorization` declares that the representation depends on request `Authorization`. Yet the response lacks a directive permitting shared reuse for requests containing `Authorization`; shared caches must still obey the restriction above. **`Vary` does not override authorization restrictions.**

Even when `public` or `s-maxage` is present, keying secondary cache entries by raw tokens can:

- Explode variant counts because tokens rotate frequently.
- Leak credentials into cache indexes/metadata, backups, debug dumps, or observability.
- Complicate invalidation upon logout/revocation/role changes.
- Create false isolation if a cache implementation/config ignores `Vary`.

Never choose `Vary: Authorization` as the default for personalized APIs. For per-user data, prefer `Cache-Control: private` or `no-store` per sensitivity; if an application cache is required, partition by stable principal/tenant/authorization version with short TTLs.

### 3.2. Shared caches vs. private caches

| Type | Can store authenticated representations? | Conditions |
| --- | --- | --- |
| Private HTTP cache (e.g., user agent's own cache) | Yes, potentially | Subject to freshness, request/response directives, and dedicated credential context |
| Shared HTTP cache/CDN | Restricted | Requests with `Authorization` can be reused only if response carries an explicit shared-caching directive |
| Application cache shared across users | Application-controlled, yet carries shared-cache-like risks | Keys must partition by authorization/tenant; never inferred from HTTP `Vary` |
| Public catalog cache | Usually yes | Response truly identical for all callers with matching directives/variants |

`private` only forbids **shared HTTP caches** from storing the response; private caches may still store it if other conditions permit. In server-side application caches, a `private` header is not automatically enforced—code must honor it explicitly.

## 4. Cache-Control: picking the right sharing policy

| Directive | Meaning | When to use |
| --- | --- | --- |
| `no-store` | Caches must not store the response/request per applicable rules | Sensitive data, secrets, responses that must not persist |
| `private` | Shared caches must not store; private caches may | User-specific data safe for private client caching |
| `no-cache` | May store, yet must validate before reuse | Want caches to keep old copies for origin revalidation |
| `public` | Explicitly permits shared caching in restricted cases, including `Authorization` requests | Authenticated response confirmed safe to share by origin |
| `max-age=N` | Cache freshness lifetime | General response TTL |
| `s-maxage=N` | Shared cache freshness lifetime; overrides `max-age` on shared caches and acts like `proxy-revalidate` | CDN/reverse proxies needing a separate TTL |
| `must-revalidate` | When stale, must validate before reuse; no ordinary stale fallback | Freshness-strict data |
| `proxy-revalidate` | Revalidation rule for shared caches | Controlling staleness in shared caches |
| `immutable` | Signals representation won't change during freshness lifetime | Static versioned assets; cache-support dependent |

### 4.1. no-cache is not no-store

```http
Cache-Control: no-cache
```

The response may be stored, yet must be validated before reuse. Conversely:

```http
Cache-Control: no-store
```

The response must not be stored per HTTP cache rules. If a response holds access tokens, financial data, health records, session secrets, or sensitive content that must not persist, `no-store` is generally the right choice over `no-cache`.

`no-store` directs HTTP-compliant caches; it does not stop a malicious intermediary or an app explicitly persisting data elsewhere. You must still govern logging, tracing, crash dumps, telemetry, and application storage.

### 4.2. private and no-store for personal responses

User profile response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"account":"user-specific-data"}
```

`private` blocks shared caches; `no-store` blocks storage even in private HTTP caches per directive semantics. Never add `public`, `s-maxage`, or `Vary: Authorization` to "make it more secure."

If a client maintains a per-user application cache, that is a separate decision; `no-store` should signal application layers not to store when required by contract. Never override this directive merely to boost cache hit rates.

### 4.3. Public responses to requests carrying Authorization

An API might accept a Bearer token only for quota/entitlement checks while returning an identical public representation to everyone. When origin genuinely allows shared reuse, the response can explicitly state:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, s-maxage=30
Vary: Accept-Encoding
```

This requires **strict review**: body, status, and security-relevant headers must be independent of user/tenant/role; a response does not become public just because someone added the directive. Shared caches may serve responses without contacting origin per user. Never apply this pattern to APIs returning private data.

### 4.4. Set-Cookie does not automatically prevent caching

Never rely on `Set-Cookie` alone to assume shared caches won't store a response. HTTP caching rules do not treat `Set-Cookie` as a storage prohibition replacing `Cache-Control`. A response carrying `Set-Cookie` still needs explicit directives, typically `private` or `no-store` when paired with sessions/personalized data.

## 5. Vary and Cookies: be cautious with session-specific representations

Request cookies can alter representations:

```http
GET /dashboard HTTP/1.1
Host: app.example
Cookie: session=<session-A>
```

The server returns user A's dashboard. If the response merely has:

```http
Cache-Control: public, max-age=120
```

shared caches may store and reuse it under the current cache key lacking prohibitions. Cookies are not automatically included in every CDN/proxy's cache key. That risks data leakage.

### 5.1. Is Vary: Cookie the solution?

```http
HTTP/1.1 200 OK
Vary: Cookie
Cache-Control: public, max-age=60
```

For variant selection, caches are asked to vary by the Cookie field. However, `Vary: Cookie`:

- Can create a distinct variant per session/cookie combination, tanking cache hit rates.
- Risks exposing cookie values or sensitive identifiers in cache metadata.
- Does not handle authorization revocation, logout, or tenant permission updates.
- Provides zero protection if any cache layer is misconfigured, ignores `Vary`, or uses a custom cache key.

For dashboards, profiles, accounts, and personal content, prefer `private`/`no-store`. Use `Vary: Cookie` only for explicitly cacheable representations under strict policy control.

### 5.2. Cookies and Authorization can appear together

A request can carry all three:

- `Authorization: Bearer ...` — API credential.
- `Cookie: session=...` — browser/session state.
- `X-Tenant-Id: ...` — tenant context.

Never assume a single header is the sole source of truth. If the response depends on any of these inputs, the cache must respect that context; for shared HTTP caches, requests with `Authorization` remain subject to RFC 9111's independent restrictions. For application caches, keys must include the matching security partition or skip caching altogether.

## 6. Vary does not replace authorization and tenant isolation

A multi-tenant system can serve the same URL with varying content depending on:

- Tenant ID extracted from JWT claims, sessions, or routing context.
- Roles/permissions, feature entitlements, or authorization policy version.
- User ownership of the resource.
- Region/data residency or locale.
- API version, `Accept`, and content encoding.

If tenant context comes from an Authorization claim and responses require shared caching, adding `Vary: Authorization` **is not a good default**. Consider `private`/`no-store`, or design a truly user-independent public representation. When caching in the application layer, partition keys by **tenant + principal/security context + representation dimensions**.

### 6.1. Never take request X-Tenant-Id as proof of authorization

Putting `tenantId` in a cache key does not prove the caller is allowed to access that tenant. Proper sequence:

1. Authenticate the principal/token.
2. Verify the principal is authorized to access the tenant/resource.
3. Determine the authorization context/version.
4. Build the cache key from server-verified context, never trusting arbitrary user headers as authority.
5. Perform cache lookup inside that partition.

If cache lookup runs before authorization checks, attackers can probe keys/resource IDs and pull another tenant's data.

## 7. Cache keys for application caches

An application cache key for remote GETs may include:

| Component | Reason |
| --- | --- |
| Partner/service ID | Separates upstreams sharing URI paths |
| HTTP method | Never mix GET with HEAD or other operations |
| Canonical resource URI/path/query | Identifies resource and query parameters |
| Verified Tenant ID | Separates tenant datasets |
| Principal/user partition if user-specific | Separates private content |
| Authorization/permission version | Invalidates when roles/scopes change |
| `Accept`/API version | Distinguishes representation formats |
| Locale/region | Distinguishes locale/region-personalized content |
| Feature/config version if affecting body | Prevents serving representations built under old configs |

**Never use raw Bearer tokens or Cookies as cache keys.** Tokens rotate even while user/permissions remain unchanged; hit rates plummet and secrets leak into cache indexes, dumps, or logs. Hashing tokens is also not a sound default: it remains a credential-derived identifier, hard to audit, and fails to invalidate when permissions change. Prefer verified stable principal/tenant IDs plus permission versions; for highly sensitive data, skip caching.

### 7.1. Immutable cache key example

```java
import java.util.Locale;
import java.util.Objects;

public record RepresentationKey(
        String partnerId,
        String method,
        String resourceKey,
        String tenantId,
        String principalPartition,
        long authorizationVersion,
        String accept,
        String language,
        String apiVersion) {

    public RepresentationKey {
        Objects.requireNonNull(partnerId);
        Objects.requireNonNull(method);
        Objects.requireNonNull(resourceKey);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(principalPartition);
        method = method.toUpperCase(Locale.ROOT);
        accept = accept == null ? "" : accept;
        language = language == null ? "" : language;
        apiVersion = apiVersion == null ? "" : apiVersion;
    }
}
```

`principalPartition` should be a stable internal ID or opaque partition ID, never a raw access token, email, or secret. `resourceKey` must derive from a validated, canonicalized URI per API contract; if the query holds signed URLs/tokens, keep raw queries out of keys and logs. `authorizationVersion` increments whenever permissions or memberships change, cleanly separating entries cached under older policies.

### 7.2. Building keys and looking up after authorization

```java
public OrderDto getOrder(
        AuthenticatedPrincipal principal,
        String tenantId,
        String orderId,
        Locale locale) {

    authorization.requireCanReadOrder(
        principal, tenantId, orderId);

    long authzVersion = authorization.versionFor(
        principal, tenantId);

    RepresentationKey key = new RepresentationKey(
        "orders-partner",
        "GET",
        "/v1/orders/" + validateOrderId(orderId),
        tenantId,
        principal.cachePartitionId(),
        authzVersion,
        "application/json",
        locale.toLanguageTag(),
        "v1");

    return orderCache.get(key, ignored ->
        partnerGateway.fetchOrder(
            tenantId, orderId, locale));
}
```

`AuthenticatedPrincipal`, `authorization`, `orderCache`, `partnerGateway`, and `validateOrderId` are application abstractions. The example places **authorization checks before cache lookup**; never pull tenant ID blindly from headers. If a resource is tenant-wide, partition by tenant instead of principal; if it varies by user, include principal partition or avoid caching.

### 7.3. Methods and bodies

Standard HTTP caches focus mainly on GET/HEAD; caching POST responses demands method/body-specific rules and keys, and a GET cache must never simply be widened to cache all operations.

If an application caches POST search results, keys must incorporate a canonical representation of validated request bodies/filters, method, tenant, principal/permission context, and version—keeping raw PII or secrets out of keys. Never cache POST mutations/payments the way you cache query results.

## 8. Cache-Control by data category

| Response category | Typical suitable policy | Notes |
| --- | --- | --- |
| Content-hashed static assets | `public, max-age=31536000, immutable` | URL changes when content changes |
| Public catalog identical for all callers | `public, s-maxage=60, max-age=30` | Add `Vary` for Accept/Language/Encoding if actually varied |
| Public endpoint yet request carries Authorization | `public`/`s-maxage` only when origin confirms user-independence | Shared-cache reuse must be explicitly allowed |
| User profile/account | `private, no-store` or `private, no-cache` per policy | Never shared across users |
| Session dashboard | Usually `private, no-store` | Never rely on `Vary: Cookie` as a substitute |
| API response carrying secrets/one-time tokens | `no-store` | Never persist in HTTP caches |
| Personalized response needing private cache validation | `private, no-cache` | Private cache must validate before reuse |
| Public response with validators | `public, max-age=0, must-revalidate` | Revalidates via ETag/Last-Modified |

These are design guidelines, not universal rules for every API. Origin must decide whether content is shareable, and verify whether CDNs/reverse proxies honor the headers. CDNs may apply custom overrides; test effective edge policies.

## 9. ETag, Last-Modified, and revalidation do not remove authorization

Caches can keep a stale response and ask the origin if the representation changed:

```http
GET /v1/catalog/42 HTTP/1.1
If-None-Match: "catalog-42-v7"
Accept-Language: vi
```

If unchanged:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-42-v7"
Cache-Control: public, max-age=60
Vary: Accept-Language
```

`304` contains no new representation body; the cache reuses the stored body and updates metadata per HTTP caching rules. `ETag` is a representation validator, **not a credential and not an authorization decision**.

### 9.1. Authenticated requests must revalidate in the right security context

A private cache holds tenant A's response and sends a conditional request with `If-None-Match`. Origin must still authenticate the caller and verify permissions before returning `304`. Never treat `304` as permission to keep serving a stored body if the principal logged out, lost a role, or left the tenant.

If an application cache lacks HTTP semantics, never treat `304` as an empty DTO or ordinary cache miss. The adapter must retain stored bodies, check status/validators, update metadata, and ensure revalidation sends the right credentials.

### 9.2. ETags must not hash secrets

An ETag can be an opaque validator or a hash of the representation. Never embed raw tokens, user emails, tenant secrets, or sensitive data into ETags. If validators vary by user/tenant, prevent improper shared reuse via `private`/`no-store` or proper variant/public designs.

## 10. CDNs and reverse proxies: cache keys must match origin contracts

CDNs can maintain custom cache key configurations:

- Using only host/path, dropping queries or keeping only specific query params.
- Ignoring certain request headers to maximize cache hit rates.
- Caching or bypassing when requests carry Cookie/Authorization based on rules.
- Overriding `Cache-Control`/TTLs per route.
- Normalizing `Accept-Encoding` or locales by rule.

Hence, emitting `Vary` on responses **does not guarantee** custom CDN configs actually include those dimensions in their keys. Verify effective cache keys, bypass rules, and origin response headers at the edge.

### 10.1. Two safe patterns

**Public catalog:**

```http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=60, max-age=30
Vary: Accept-Encoding, Accept-Language
Content-Type: application/json
```

Origin guarantees the body does not depend on user/tenant; CDN keys by URI + declared variants. Requests carrying Authorization, if any, are shared-reused only when explicitly permitted and representation-independent.

**Private account:**

```http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json
```

CDN never stores user-specific responses; the app never writes to shared Redis/Caffeine caches. If private client caching is allowed, define its policy explicitly.

### 10.2. Purging/invalidation is part of the design

When a catalog updates, purging by surrogate key/resource ID helps. When a user loses permissions, purging or bumping partition versions must happen per the authorization model. Short TTLs **do not replace** emergency invalidation when access is revoked. Never use tokens as surrogate keys; use controlled, non-sensitive resource/tenant identifiers.

## 11. Spring Cache/Caffeine: application caches must partition themselves

Spring `RestClient` and `WebClient` are HTTP client APIs; using them **does not automatically provide a shared HTTP cache fully compliant with RFC 9111**. Spring Cache also does not infer `Vary` or Authorization semantics from HTTP headers. When caching partner DTOs with `@Cacheable`, Caffeine, or Redis, the application owns key design, authorization ordering, TTLs, invalidation, and error handling.

### 11.1. Configuring a bounded Caffeine cache

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration(proxyBeanMethods = false)
public class PartnerCacheConfiguration {
    @Bean
    Cache<RepresentationKey, OrderDto> partnerOrderCache() {
        return Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build();
    }
}
```

`maximumSize` bounds entry count rather than exact heap bytes; large DTOs need size/weight policies. `expireAfterWrite` is a fixed write-time TTL, not the HTTP freshness algorithm. If you need `Cache-Control`, `Age`, `ETag`, `Vary`, or `304` semantics, store and evaluate those metadata fields or adopt a verified HTTP cache implementation.

### 11.2. Post-authorization lookup with context-aware keys

```java
import com.github.benmanes.caffeine.cache.Cache;
import java.util.Locale;

public record FetchedOrder(
        OrderDto body,
        boolean applicationStorageAllowed) {}

public final class CachedOrderService {
    private final Cache<RepresentationKey, OrderDto> cache;
    private final OrderAuthorization authorization;
    private final PartnerOrderGateway gateway;

    public CachedOrderService(
            Cache<RepresentationKey, OrderDto> cache,
            OrderAuthorization authorization,
            PartnerOrderGateway gateway) {
        this.cache = cache;
        this.authorization = authorization;
        this.gateway = gateway;
    }

    public OrderDto find(
            AuthenticatedPrincipal principal,
            String tenantId, String orderId, Locale locale) {
        authorization.requireRead(
            principal, tenantId, orderId);

        long policyVersion =
            authorization.versionFor(principal, tenantId);
        RepresentationKey key = new RepresentationKey(
            "orders-partner", "GET",
            "/v1/orders/" + validateOrderId(orderId),
            tenantId, principal.cachePartitionId(),
            policyVersion, "application/json",
            locale.toLanguageTag(), "v1");

        OrderDto cached = cache.getIfPresent(key);
        if (cached != null) {
            return cached;
        }

        FetchedOrder fetched =
            gateway.fetch(tenantId, orderId, locale);
        // Gateway/policy evaluator must return false if response has
        // Cache-Control: no-store or application storage is forbidden.
        if (fetched.applicationStorageAllowed()) {
            cache.put(key, fetched.body());
        }
        return fetched.body();
    }
}
```

`AuthenticatedPrincipal`, `OrderAuthorization`, `PartnerOrderGateway`, and `validateOrderId` are application types. `FetchedOrder` pairs the DTO with an `applicationStorageAllowed` flag computed from response directives and internal policies; the gateway returns this record rather than raw `OrderDto`. Writes occur only when permitted; `no-store` responses return directly without calling `cache.put`. This get-then-fetch-then-put flow can issue duplicate fetches when threads miss concurrently; to coalesce, add per-key single-flight while preserving refusal to store ineligible responses. Ensure authorization checks run **on every call**, including cache hits; caching never replaces access checks. When policy version increments, new keys isolate old entries; eviction still remains necessary to free memory and purge urgently revoked data.

### 11.3. When to use @Cacheable?

```java
@Cacheable(
    cacheNames = "publicCatalog",
    key = "#tenantPartition + ':' + #catalogId + ':' + #locale",
    unless = "#result == null")
public CatalogItem loadPublicCatalog(
        String tenantPartition, String catalogId, Locale locale) {
    return partnerGateway.fetchCatalog(catalogId, locale);
}
```

This illustrates Spring Cache syntax, not a recommendation to concatenate SpEL string keys everywhere. `tenantPartition` must come from verified context; prefer immutable composite key types or custom `KeyGenerators` where possible to avoid string collisions. If data is genuinely public and tenant-independent, omit tenant from the key to maximize reuse. If responses vary by role/user, include security partition/version or skip caching.

Never put `Authentication`, raw JWTs, cookies, API keys, or whole `HttpServletRequest` objects into SpEL keys. Those objects may hold secrets, lack stability, and resist serialization/distribution.

## 12. Building an HTTP-aware cache: honoring Vary and freshness

If an app implements its own HTTP cache, it must minimally manage:

1. Primary key by method + target URI.
2. Stored response headers/body/status and receipt timestamp.
3. `Vary` fields and their corresponding request values at storage time.
4. Freshness calculations from `Date`, `Age`, `Cache-Control`, `Expires`, and resident time.
5. Request directives like `no-cache`, `no-store`, `max-age`, `min-fresh`, `max-stale` within supported scope.
6. Response directives like `private`, `no-store`, `no-cache`, `public`, `s-maxage`, `must-revalidate`.
7. `ETag`, `Last-Modified` validators, and `304` metadata merging.
8. Shared-cache `Authorization` restrictions.
9. Invalidation/purging and capacity limits.
10. Redaction of credential-bearing headers/keys/metrics.

This protocol has many edge cases. If you only need to cache a few partner GETs, prefer an **application cache with explicit keys and business TTLs**, or an established HTTP cache implementation, instead of writing a half-baked RFC cache.

### 12.1. Vary metadata must stay bound to stored responses

Suppose a cache receives:

```http
GET /catalog/42
Accept-Language: vi
Accept-Encoding: gzip
```

Response:

```http
HTTP/1.1 200 OK
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=60
```

The cache must preserve the original request's variant context. Storing only body and TTL while dropping `Vary` lets `Accept-Language: en` receive the Vietnamese body.

A simple implementation might persist metadata like:

```text
primaryKey:
  method: GET
  uri: https://catalog.example/v1/items/42
variant:
  varyNames:
    - accept-language
    - accept-encoding
  requestValues:
    accept-language: vi
    accept-encoding: gzip
response:
  status: 200
  cacheControl: public, max-age=60
  etag: "item-42-v7"
  storedAt: <timestamp>
  bodyRef: <opaque-body-reference>
```

This is an illustrative schema, not a storage standard. Keep raw `Authorization` or `Cookie` out of metadata whenever unnecessary; if representations depend on them, choose private partitions or avoid caching.

### 12.2. Never oversimplify Vary into a string map

A custom cache must handle:

- Multiple field names in one `Vary`.
- Case-insensitive header names.
- Multi-line header fields whose merging/matching rules depend on field definitions.
- Distinguishing an absent request field from a present empty value.
- `Vary: *` never matching new requests.
- Newer responses updating `Vary`; stored metadata must update accordingly.
- `Accept-Encoding` potentially injected or normalized by the transport; caches must inspect the wire request actually sent.

If you cannot implement and thoroughly test all of these, do not deploy a `Map<String,String>` `VaryMatcher` into a shared production cache.

## 13. Cache-Control and request directives: easily confused cases

### 13.1. Request Cache-Control: no-cache

Callers can demand origin revalidation before reuse:

```http
GET /v1/catalog/42 HTTP/1.1
Cache-Control: no-cache
```

This does not mean origin must disable caching across every layer; it instructs caches not to serve stored responses without HTTP validation. Custom application caches must explicitly inspect this request directive if they wish to support it.

### 13.2. max-age=0 and conditional validation

```http
GET /v1/catalog/42 HTTP/1.1
Cache-Control: max-age=0
If-None-Match: "catalog-42-v7"
```

The request can force immediate revalidation, while `If-None-Match` lets origin return `304` if the validator matches. Never confuse `max-age=0` with `no-store`: the response may still be stored, yet is not fresh enough to reuse without validation.

### 13.3. Stale responses and stale-while-revalidate

Some caches support extension directives:

```http
Cache-Control: public, max-age=30, stale-while-revalidate=60
```

Within the permitted stale window, caches may serve the stale copy while revalidating asynchronously per extension semantics. Never enable this blindly for account, inventory, authorization-sensitive, or revocable data. Support varies by cache/CDN; verify actual configuration.

### 13.4. s-maxage is not an authorization bypass

```http
Cache-Control: public, max-age=10, s-maxage=60
```

`s-maxage` controls shared-cache freshness and explicitly allows shared reuse of `Authorization`-bearing responses under the RFC. It does **not** mean skipping `Vary`, tenant isolation, or access permissions. Applying this to personal responses causes cross-user data disclosure throughout the TTL.

## 14. Handling cache errors and invalidation

| Event | Required action |
| --- | --- |
| User logout/session revoked | Purge matching private partition or bump session/auth version; prevent stale reuse |
| Role/scope changed | Increment authorization policy version or purge affected entries |
| User switched tenant | Allocate fresh partition; invalidate old partition per policy |
| Partner modified representation | Purge by resource/surrogate key or rely on accurate validators/TTL |
| Locale/API version changed | Cache key or Vary must separate representations |
| `Cache-Control: no-store` observed | Never store in HTTP cache; app cache must honor contract |
| `401`/`403` responses | Never convert auth failures into cached success; avoid broad negative auth caching |
| `304 Not Modified` | Keep matching variant's stored body and update metadata; never treat 304 as a new body |
| Cache backend error | Fail per policy; never bypass authorization to read another entry |
| Redis key leaked | Treat as metadata exposure; keep raw credentials/PII out of keys |

### 14.1. Cache misses must not drop authorization

On a cache miss, the gateway calls the partner. On a cache hit, it skips calling the partner. Yet **both paths must execute the service's authorization check**. If authorization lived solely inside the downstream API call, cache hits bypass it and open a security hole.

### 14.2. Negative caching

Caching `404` or `410` can help if permitted by contract, yet must partition by tenant/authorization context when resource visibility differs. One tenant denied visibility might see `404` while another tenant is allowed; caching negative responses under a shared URL can hide resources or create a side channel.

Never share cached `401`/`403` across principals. Expired tokens, changed permissions, and challenges vary by user/tenant. Honor origin directives and enforce tight TTLs/proper partitioning when justified.

## 15. Observability: measuring cache hits without exposing credentials

Metrics worth tracking:

| Metric | Meaning |
| --- | --- |
| `http_cache_lookup_total{cache, outcome}` | hit, miss, stale, bypass |
| `http_cache_variant_miss_total{reason}` | `Vary` field mismatch |
| `http_cache_authorization_bypass_total` | Authenticated requests barred from shared-cache reuse |
| `http_cache_private_response_total` | `private`/`no-store` responses |
| `http_cache_revalidation_total{outcome}` | 304, modified 200, failure |
| `http_cache_eviction_total{reason}` | TTL, size, purge, auth version |
| `http_cache_partition_count` | Partition count by category; never use raw principal labels |
| `http_cache_entry_age_seconds` | Entry age upon reuse |
| `http_cache_cross_tenant_reject_total` | Detected tenant mismatches on keys/contexts |

These metric names are illustrative, not automatically emitted by Spring/Caffeine/CDNs. Never use access tokens, cookies, emails, raw user IDs, or full URL queries as labels. Use cache names, outcome/reason enums, and bounded partner aliases.

### 15.1. Safe log on variant miss

```text
cache=partner-orders
method=GET
route=/v1/orders/{id}
cache_outcome=miss
variant_dimensions=accept,accept-language,tenant-partition
authorization_partition=opaque
authorization_version=17
response_cache_control=private,no-store
trace_id=<trace-id>
```

Illustrative log only. `authorization_partition=opaque` is a scope label, not a raw principal/token. Never log `Authorization`/`Cookie` header values or full cache keys if keys contain PII/signed queries.

## 16. Testing application caches: same URI across tenants must never mix

Unit tests must prove cache keys genuinely differ when security contexts or representation dimensions change. Do not merely check that a helper returns a string; insert keys into a real cache and verify each partition receives its own value.

### 16.1. JUnit 5 + Caffeine: isolating tenant, principal, and authorization version

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class RepresentationCacheIsolationTest {
    @Test
    void sameUriDoesNotShareAcrossTenantsOrPrincipals() {
        Cache<RepresentationKey, String> cache =
            Caffeine.newBuilder()
                .maximumSize(100)
                .expireAfterWrite(Duration.ofMinutes(1))
                .build();

        RepresentationKey tenantA = new RepresentationKey(
            "orders", "GET", "/v1/orders/42",
            "tenant-A", "principal-A", 7,
            "application/json", "vi", "v1");
        RepresentationKey tenantB = new RepresentationKey(
            "orders", "GET", "/v1/orders/42",
            "tenant-B", "principal-B", 7,
            "application/json", "vi", "v1");

        cache.put(tenantA, "private-A");
        cache.put(tenantB, "private-B");

        assertEquals("private-A", cache.getIfPresent(tenantA));
        assertEquals("private-B", cache.getIfPresent(tenantB));
        assertEquals(2, cache.estimatedSize());
    }

    @Test
    void authorizationVersionSeparatesOldAndNewPermissions() {
        RepresentationKey beforeChange = new RepresentationKey(
            "orders", "GET", "/v1/orders/42",
            "tenant-A", "principal-A", 7,
            "application/json", "vi", "v1");
        RepresentationKey afterChange = new RepresentationKey(
            "orders", "GET", "/v1/orders/42",
            "tenant-A", "principal-A", 8,
            "application/json", "vi", "v1");

        assertNotEquals(beforeChange, afterChange);
    }

    @Test
    void localeAndRepresentationVersionArePartOfTheKey() {
        RepresentationKey vietnamese = new RepresentationKey(
            "catalog", "GET", "/v1/items/42",
            "public", "public", 1,
            "application/json", "vi", "v1");
        RepresentationKey english = new RepresentationKey(
            "catalog", "GET", "/v1/items/42",
            "public", "public", 1,
            "application/json", "en", "v1");

        assertNotEquals(vietnamese, english);
    }
}
```

These tests verify **application cache key design** based on section 7's record. They do not prove a CDN/HTTP cache obeys `Vary`; test edge configurations separately. If public data genuinely does not depend on principals, use a shared public partition rather than duplicating entries per user.

### 16.2. MockWebServer: conditional GET and ETag

Transport test sending validators and receiving `304`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class ConditionalGetTest {
    @Test
    void sendsIfNoneMatchForStoredRepresentation()
            throws Exception {
        MockWebServer origin = new MockWebServer();
        origin.enqueue(new MockResponse()
            .setResponseCode(304)
            .addHeader("ETag", "\"catalog-42-v7\"")
            .addHeader("Cache-Control", "private, no-cache")
            .addHeader("Vary", "Accept-Language"));
        origin.start();

        try {
            HttpClient http = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(Duration.ofSeconds(2))
                .build();
            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(origin.url("/v1/catalog/42").toString()))
                .header("Accept-Language", "vi")
                .header("If-None-Match", "\"catalog-42-v7\"")
                .GET()
                .build();

            HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(304, response.statusCode());
            assertEquals(
                "\"catalog-42-v7\"",
                response.headers().firstValue("ETag").orElseThrow());

            RecordedRequest recorded = origin.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals(
                "\"catalog-42-v7\"",
                recorded.getHeader("If-None-Match"));
            assertEquals("vi",
                recorded.getHeader("Accept-Language"));
        } finally {
            origin.shutdown();
        }
    }
}
```

This tests **conditional requests on the wire**. It is not a full HTTP cache and does not test merging stored bodies/metadata; real adapters must retain the right variant's stored body, authenticate callers, update freshness, and return matching representations on `304`.

### 16.3. Testing shared-cache authorization policies

With a real CDN/reverse proxy, build a test matrix with two credentials hitting the same URL:

1. Request A with Authorization A receives A's distinct response.
2. Request B with Authorization B hits the same edge.
3. Assert the edge never serves A's body to B.
4. Inspect origin response directives and edge cache statuses.
5. Repeat with `Vary: Authorization` **without** explicit shared-reuse directives; the cache must obey RFC 9111.
6. Test `public`/`s-maxage` only in fixtures confirmed to be public representations, asserting variant behavior.
7. Test cookie/session variants and custom cache key rules.

MockWebServer cannot simulate a full shared CDN cache. For real cache appliances/edges, run staging tests with production-identical cache keys, bypass rules, and response-header overrides.

## 17. Test and fault-injection matrix

| Scenario | Expectation |
| --- | --- |
| Same URI, differing `Accept-Language`, response includes matching `Vary` | Picks right variant |
| Same URI, differing `Accept-Encoding` | Never serves incompatible encoding body |
| Response varies by Origin/CORS | `Vary: Origin` or matching cache policy |
| `Vary: *` | Never reused as an ordinary variant |
| Request with Authorization through shared cache without explicit allow | No shared reuse |
| `Vary: Authorization` lacking `public`/`s-maxage`/`must-revalidate` | Vary does not bypass shared-cache restriction |
| Authenticated response with `Cache-Control: private` | Shared cache neither stores nor reuses |
| `no-store` response | HTTP cache does not store; app cache follows policy |
| `no-cache` response | Storable, yet revalidates before reuse |
| Response with `Set-Cookie` and no cache directives | Never assume Set-Cookie blocks caching automatically |
| Two tenants on same URL | Separate cache partitions or uncached |
| Same tenant, role elevated/downgraded | Authorization version/invalidation behaves cleanly |
| User logout/revocation | Private entry no longer served |
| `304 Not Modified` | Right variant's stored body kept; metadata updated |
| 401/403 | Never caches another principal's success |
| Negative 404 | Partitioned by visibility/tenant if needed |
| CDN ignores `Vary` header | Test catches wrong edge key |
| Cache backend outage | Never skips authorization or reads wrong partition |
| Raw token/cookie in cache key | Caught and removed by test/log audit |
| Cache key holding signed query/PII | Redacted or replaced with opaque resource keys |
| HTTP/2/gzip content negotiation | Variant encoding matches actual wire request |

## 18. Incident response runbook: user sees another tenant's data

**Scenario:** after enabling CDN caching on `GET /v1/orders/{id}`, customer A reports occasionally seeing customer B's details.

1. **Contain risk first:** bypass/purge routes serving personal data in the shared cache; switch responses to `private, no-store` until verified.
2. **Preserve safe evidence:** cache status, edge POP, route template, tenant partition alias, trace IDs, and timestamps; never capture raw tokens/cookies for debugging.
3. **Inspect origin responses:** `Cache-Control`, `Vary`, `Set-Cookie`, `ETag`, `Age`, and any headers altering representations.
4. **Inspect effective edge keys:** method, host, path, query, Vary fields, Authorization/Cookie bypass rules, and custom cache policies.
5. **Inspect origin inputs:** does tenant derive from JWT claims, sessions, or request headers? Do roles/ownership affect body/status?
6. **Inspect application caches:** are keys URI/resource-ID-only? Does authorization run before cache lookup?
7. **Inspect staleness/invalidation:** are logout, role changes, tenant switches, partner updates, and purges synchronized across instances?
8. **Reproduce with two principals:** identical URI, two tenants, two roles, two locales, and two cookies; assert body/cache hits stay within partitions.
9. **Fix contract:** apply `private`/`no-store` for personalized data or define a truly public representation; declare accurate Vary dimensions and align edge keys.
10. **Regression + rollout:** test staging edges, purge mis-cached entries, audit credential exposure, and monitor cross-tenant rejections.

If data was delivered to the wrong user, treat it as a **data disclosure incident**: assess recipient scope, duration, exposed fields, logs/audits, and internal incident obligations. Purging caches stops future reuse but does not recall data already received by another caller.

## 19. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Keying every response solely by URL | Mixes locales, tenants, roles, or users | Key by representation/security context |
| Thinking `Vary` protects all Authorization data automatically | Shared caches can still breach auth rules or custom keys | Obey RFC 9111 and explicit directives |
| Using `Vary: Authorization` on every personalized endpoint | Variant explosion, credential exposure, hard invalidation | `private`/`no-store` or app partitioning |
| Thinking shared caches can never reuse Authorization responses in any case | Misses valid explicit shared-cache directives | Understand `public`, `s-maxage`, `must-revalidate`, and review content |
| Using `Vary: Cookie` as an authorization layer | Huge session variants, misconfigs still leak | `private`/`no-store` for personal content |
| Thinking `Set-Cookie` automatically blocks caching | Shared caches may still store responses | Set appropriate `Cache-Control` |
| Confusing `no-cache` with `no-store` | Stores sensitive responses unintentionally | Choose directives matching sensitivity |
| Thinking `private` stops server-side application caches | Headers/annotations do not govern Caffeine/Redis automatically | Enforce policy inside app cache |
| Using raw Bearer tokens as cache keys | Secret exposure, poor hit rates | Principal/tenant + auth version |
| Hashing tokens as keys without permission awareness | Keys still tied to credential rotation, hard invalidation | Stable security context or skip caching |
| Cache lookup before authorization check | Cache hits bypass permission checks | Authorize on every call before lookup |
| Trusting caller-supplied `X-Tenant-Id` as partition authority | Users can access other partitions | Pull tenant from authenticated context |
| Omitting locale/Accept/API version | Wrong language/format representation | Key/Vary on exact dimensions |
| Long TTLs on revocable permissions | Users read data after losing access | Auth version/purge/`no-store` |
| Treating 304 as an empty response body | Lost body or corrupted DTOs | Merge matching variant's stored body and metadata |
| Treating ETag as access permission | Validators do not prove authorization | Reauthorize upon revalidation |
| Sharing cached 401/403 across users | One principal affects another | Partition or avoid caching auth errors |
| Trusting CDNs to honor Vary when custom keys strip headers | Cross-user/locale leaks | Audit effective edge configuration |
| Logging full cache keys/URL queries | Leaks PII/signed URLs | Opaque keys, route templates, redaction |

## 20. Scenario exercises

**Scenario 1.** A response has `Vary: Accept-Language` and `Cache-Control: public, max-age=60`. Can Vietnamese and English requests share one variant?

**Answer:** No. The cache must choose variants by `Accept-Language`; identical URLs do not imply identical representations.

**Scenario 2.** A response has `Vary: Authorization` yet only `Cache-Control: max-age=60`. May a shared cache reuse it for requests carrying `Authorization`?

**Answer:** No. `Vary` does not override shared-cache `Authorization` restrictions; an explicit RFC 9111 shared-reuse directive is required.

**Scenario 3.** A response has `Cache-Control: public, s-maxage=30` and the request carries a Bearer token. Can a shared cache reuse it?

**Answer:** Protocol-wise it is explicitly permitted, yet it is safe only if the response truly does not depend on user/tenant/role or follows a verified variant contract. Never attach `public`/`s-maxage` to personalized bodies.

**Scenario 4.** A response includes `Set-Cookie` without `Cache-Control`. Will CDNs definitely skip caching it?

**Answer:** No. `Set-Cookie` does not replace cache directives; set `private`/`no-store` based on sensitivity and verify edge rules.

**Scenario 5.** Does `Cache-Control: no-cache` forbid storing?

**Answer:** No. Responses may be stored yet must revalidate before reuse. `no-store` is the directive forbidding storage under HTTP cache rules.

**Scenario 6.** A service uses Caffeine keyed by `orderId`. Authorization lives inside the partner gateway, so cache hits skip the gateway. What is the flaw?

**Answer:** Cache hits bypass authorization checks. Enforce permission checks on every request prior to cache lookup and partition keys by tenant/principal.

**Scenario 7.** Access tokens rotate every 10 minutes, and a team uses the raw token as the cache key. What goes wrong?

**Answer:** Hit rates drop, cache entries multiply, and tokens risk appearing in metadata/dumps/logs. Use stable principal/tenant partitions plus authorization versions, or skip caching.

**Scenario 8.** Origin returns `304 Not Modified` after a conditional request. Can an empty body be returned to the caller?

**Answer:** No, if the cache holds a valid stored body. `304` merely confirms the representation is unchanged; the cache must serve the matching variant's stored body and update metadata.

**Scenario 9.** Two tenants share a URL with differing permissions. Is `Vary: X-Tenant-Id` sufficient for safe caching?

**Answer:** Not by itself. The tenant header must be authenticated/authorized, and shared-cache auth rules still apply. For personal data, use `private`/`no-store` or application caches partitioned by tenant/principal/authz version.

**Scenario 10.** A CDN caches a public catalog yet drops `Accept-Language` in its custom key even though origin emits `Vary`. Result?

**Answer:** The edge can return the wrong language. Fix the effective cache key or drop the header variation if representations do not genuinely differ.

## 21. Production implementation checklist

### HTTP cache semantics

- [ ] Identified whether the cache is private HTTP, shared HTTP, transport cache, or application cache.
- [ ] Primary keys and secondary variant dimensions properly defined.
- [ ] `Vary` lists every request header affecting representations; `Vary: *` handled accurately.
- [ ] Requests with `Authorization` are never shared-reused unless explicitly allowed by origin per RFC 9111.
- [ ] `Vary: Authorization` never used as a substitute for authorization/shared-cache directives.
- [ ] `public`, `s-maxage`, `must-revalidate`, `private`, `no-cache`, `no-store` selected by sensitivity and contract.
- [ ] Never relied on `Set-Cookie` to prevent caching automatically.
- [ ] `ETag`/`Last-Modified`/`304` handled cleanly; revalidation still authenticates callers.

### Tenant, user, and application caches

- [ ] Authorization runs before cache lookup on every request, including cache hits.
- [ ] Keys include partner/resource/method and required representation dimensions.
- [ ] Tenant/principal partitions derive from verified context, never untrusted headers.
- [ ] Authorization/permission versions or invalidation handle roles/revocation/logout/tenant switches.
- [ ] Never place raw tokens, cookies, API keys, PII, or signed queries into keys/logs/metrics.
- [ ] Cookie stores/caches isolated by session/tenant when needed; cookie domain/path/secure rules understood (including lack of port scoping).
- [ ] `private`/`no-store` responses never written into shared application caches against policy.
- [ ] Negative caching never mixes visibility across principals.

### Edge, testing, and operations

- [ ] CDN/reverse proxy effective cache keys align with origin `Vary` and query/header policies.
- [ ] Tested two `Authorization` principals hitting the same URL on staging edges.
- [ ] Unit-tested Caffeine key partitioning across tenant, principal, authorization version, and locale/API version.
- [ ] Mock HTTP tests cover conditional GET, `If-None-Match`, and 304 handling.
- [ ] Tested `Set-Cookie`, `Vary: Cookie`, `Vary: Origin`, and `Vary: Accept-Encoding`.
- [ ] Tested `no-store`/`no-cache`/`private`/`public`/`s-maxage` per response category.
- [ ] Configured purges/invalidation for updates, logouts, revocations, and permission changes.
- [ ] Metrics distinguish hits/misses/variant misses/revalidations/bypasses without exposing credentials.
- [ ] Maintained playbooks for cross-tenant cache leaks and data disclosure incident response.

**Remember:** `Vary` helps HTTP caches pick the right representation by request headers; it **does not replace authorization**. Shared caches must not reuse responses for requests containing `Authorization` unless explicitly allowed by origin under RFC 9111. User/tenant data should typically use `private` or `no-store`; application caches must partition by verified context, authorize before lookup, and invalidate when permissions change. Never use raw tokens/cookies as keys. Always test **two principals on the same URL against a real cache**, because a fast cache hit belonging to the wrong tenant is a data security breach.
