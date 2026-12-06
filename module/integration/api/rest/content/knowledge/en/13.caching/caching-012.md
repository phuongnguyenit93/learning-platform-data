# CDNs, Reverse Proxies, and Verifying Actual Headers

## 1. Why Can a Cache Config That Looks Right on Paper Fail in Practice?

A REST API may serve widely read data, such as product catalogs, public docs, or rarely changing configurations. When every request hits the application and database, identical content is recomputed and transferred thousands of times. **CDNs (Content Delivery Networks)** and **reverse proxy caches** serve eligible responses from locations closer to users or intermediate tiers, cutting load and latency.

Yet adding a single line `Cache-Control: public, max-age=600` does not guarantee the system behaves as intended. The CDN might still return `MISS` due to route rules, proxies might bypass caching because of cookies, or a response containing user-private data could be saved in a shared cache.

A sound cache design must prove four things:

1. **Which data may be stored, at which tier, and for how long?**
2. **Which requests share the same cache key?**
3. **When data changes, how do caches revalidate, expire, or purge?**
4. **What headers and content does the client actually receive over HTTP?**

This topic belongs to the **Caching** chapter of the **INTEGRATION_API_REST** module, connecting resource/URI design, HTTP methods and statuses, pagination, authorization, idempotency, OpenAPI, error handling, and API testing with Java/Spring or equivalent stacks.

### Learning Objectives

After this lesson, you should be able to:

- Distinguish **browser caches**, **reverse proxies**, **CDN edges**, and origin/application caches.
- Read and apply `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, `Age`, and statuses like `200`, `304`, and `206`.
- Design cache keys across URIs, query strings, content negotiation, and permission scopes.
- Verify **HIT, MISS, revalidation, and bypass** using real HTTP requests.
- Emit safely cacheable responses in Spring Boot with illustrative reverse proxy configs.
- Spot risks of **cache poisoning**, **cache deception**, multi-tenant data leaks, and invalidation bugs.
- Build tests, metrics, and rollout/purge plans for both public and private data.

## 2. Map of Cache Tiers Along a Request Path

```mermaid
flowchart LR
  U[Browser / Mobile / HTTP client] --> B[Browser or client cache]
  B --> E[CDN edge / PoP]
  E --> P[Reverse proxy / API gateway cache]
  P --> O[Java/Spring REST API]
  O --> D[(Database / Storage)]
  E -. Revalidate or MISS .-> P
  P -. Revalidate or MISS .-> O
```

Not every system has all tiers in this diagram. You may have just browser and origin, a CDN calling Spring directly, or multiple reverse proxies and service meshes.

| Tier | Location and Control | Typical Optimization | Main Risks |
|---|---|---|---|
| **Client/browser cache** | User's device; private HTTP cache | Cuts network requests/bytes | Stale data on clients, hard to wipe stored entries |
| **CDN edge** | Many PoPs near users; usually a shared cache | Global latency, bandwidth, and origin load | Wrong keys, personal data shared-cached, unsynchronized PoPs |
| **Reverse proxy cache** | In front of origin, usually in one region/org infra | Offloads application, cuts upstream load | Bad bypasses, route/header config, multi-tier cache coordination |
| **Application cache** | Inside app or distributed data cache | Computation/query results | Domain invalidation, tenant/user keys, consistency |
| **Database buffer cache** | Inside database engine | Cuts disk I/O | Does not replace HTTP response caching |

**HTTP caches** store response representations and enforce HTTP rules; **application caches** store domain objects or data and do not automatically obey `Cache-Control`. They are distinct mechanisms that can be combined while measuring impact independently.

### How Does a CDN Differ from a Reverse Proxy?

- A **reverse proxy** is a component sitting in front of servers that can proxy, load-balance, terminate TLS, rate-limit, or cache. Not every reverse proxy enables caching.
- A **CDN** is a geographically distributed content-delivery service/system, typically offering edge caching, cache key policies, and purging. Technically, a CDN also acts as a reverse proxy at the edge.
- The **origin** is the final content source when upstream tiers lack a usable representation, such as a Java/Spring API or object storage.

A component's label **does not guarantee caching is enabled**. Verify actual request paths and runtime behavior.

## 3. When Can an HTTP Cache Reuse a Response?

A cache must determine:

1. **May the response be stored?** Depends on method, status, `Cache-Control`, auth, and tier policies.
2. **Does the new request match the cache key and `Vary` headers?**
3. **Is the representation fresh or stale?** Based on lifetime and age per HTTP rules.
4. **If stale, can it revalidate or serve stale per policy?**
5. **Do any permission, cookie, tenant, or private-content constraints forbid reuse?**

```mermaid
flowchart TD
  R[GET resource] --> M{Cache has matching response?}
  M -->|No| O[Fetch origin / upstream]
  M -->|Yes| F{Response fresh?}
  F -->|Yes| H[Serve from cache]
  F -->|No| V{Validator present?}
  V -->|Yes| C[Conditional request: If-None-Match / If-Modified-Since]
  C --> N{Origin changed?}
  N -->|No - 304| U[Update cache metadata, use stored representation]
  N -->|Yes - 200| O
  V -->|No or policy requires| O
  O --> S{Permitted to store?}
  S -->|Yes| W[Store representation + metadata]
  S -->|No| X[Forward, do not store]
```

*Simplified study diagram; many CDNs support stale serving, request collapsing, and varied policies. Never infer caching works solely from diagrams or Spring annotations.*

### Method and Status Properties

`GET` and `HEAD` are the typical cacheable response methods. `POST` is cacheable under specific HTTP conditions, though common infrastructure rarely caches POST responses by default. `PUT` and `DELETE` carry resource-mutating semantics and have rules invalidating related cached responses—never use them to "cache write results" like ordinary GETs.

Certain GET statuses can be cached under HTTP rules, including **200** and, under eligible conditions, **404/410**. This shows **200 is not the only response that can be stored**. APIs need explicit cache policies for errors and sensitive data rather than leaving them to CDN defaults.

## 4. Cache-Control: The Most Important Directives

`Cache-Control` lets origin and client express storage/reuse rules. Distinguish **shared caches** from **private caches**.

| Response Directive | Design Meaning | Practical Note |
|---|---|---|
| `public` | Response may be stored in shared caches if remaining HTTP conditions permit | Use only when data is truly shareable |
| `private` | Shared caches must not store response; private caches may store if not barred by other directives | Suits many per-user responses |
| `no-store` | Caches must not store request/response within directive scope | Use for sensitive information per requirements |
| `no-cache` | Cache may store yet **must revalidate** before reusing to answer a request | Not synonymous with "forbid storage" |
| `max-age=60` | Freshness lifetime of at most 60 seconds per rules | Both private and shared caches apply unless overridden |
| `s-maxage=600` | Freshness lifetime for **shared caches**, taking precedence over `max-age`/Expires per rules | Useful when CDN needs a different TTL than browsers |
| `must-revalidate` | Once stale, must not arbitrarily reuse without successful revalidation per rules | Useful when stale data is unacceptable |
| `proxy-revalidate` | Similar revalidation requirement specifically for shared caches | Narrower scope than must-revalidate |
| `stale-while-revalidate=30` | Allows serving stale during window while revalidating in background when supported | Trades freshness for latency/availability |
| `stale-if-error=120` | Allows bounded stale reuse upon eligible errors per rules | Weigh stale-data risks |

### Four Examples to Understand Correctly

**Example A — Public content, storable in browsers and CDN:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=600
```

Browsers treat the representation as fresh for ~60 seconds; shared caches get a lifetime per `s-maxage=600` (subject to response age and other conditions). This is an **intentional policy**, never suited to private user profiles.

**Example B — Storable, yet must re-check on every use:**

```http
Cache-Control: private, no-cache
ETag: "profile-user42-v9"
```

Private caches may store, yet must revalidate before reuse. `private` blocks shared caches from storing profile content. Conditional GET saves body transfer if origin returns `304`.

**Example C — Do not store sensitive info:**

```http
Cache-Control: no-store
```

Fits when security forbids HTTP cache storage. Note that it **does not delete previously stored copies** in older caches and does not replace logging, client storage, or access control policies.

**Example D — Allow brief stale serving:**

```http
Cache-Control: public, max-age=30, s-maxage=300, stale-while-revalidate=30
```

Fits public data tolerating brief staleness. Never apply mechanically to per-user checkout pricing, real-time inventory, access-control info, or security data.

### Common Confusions

- **`no-cache` does not mean `no-store`**.
- **`max-age=0` does not forbid storage**; the representation can turn immediately stale and require revalidation.
- **`public` is not for every GET API**; responses with sessions/cookies/authorization still need policy and data review.
- **`s-maxage` does not guarantee CDN caching** if routes bypass, statuses disallow, bodies exceed limits, or other configs intervene.
- **Cache-Control headers can be altered at proxies/CDNs**. Inspect headers **actually received by clients**.

## 5. Distinguishing Browser TTL from Shared-Cache TTL

A catalog page might update every few minutes. We want:

- Browsers to revalidate after 30 seconds so users do not see old content for long.
- CDN edge to serve the same public representation for 5 minutes to reduce origin load.

Illustrative response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=300
ETag: "catalog-v27"
Vary: Accept-Encoding
Content-Type: application/json
```

Assuming a fresh response with no other constraints, private caches apply `max-age=30` and shared caches apply `s-maxage=300`. **Response Age** reduces remaining freshness.

Never explain `s-maxage=300` as "CDN definitely stores for exactly 5 minutes": providers have cache policy rules, Edge TTLs, bypasses, custom cache keys, and proprietary optimizations. Verify along the actual request path.

### What About CDN-Cache-Control or Surrogate-Control?

Some CDNs support **dedicated headers or configs** controlling edge caches, such as `CDN-Cache-Control` or `Surrogate-Control` in supporting setups. Support levels and precedence differ by product/version.

Never assume every reverse proxy understands those headers. If used, document a **provider-specific policy matrix**, test the real delivery path, and verify whether those headers leak forward to browsers. Absent special requirements, prioritize standard HTTP `Cache-Control` first.

## 6. ETag, Last-Modified, and Conditional GET

TTL avoids requests while fresh. Once stale, **revalidation** cuts bandwidth by skipping body transfers when content has not changed.

### ETag

Origin returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "catalog-v27"
Cache-Control: public, max-age=30, s-maxage=300

{"version":27,"items":[{"id":"p-1","name":"USB-C Hub"}]}
```

Client/cache sends:

```http
GET /public/catalog HTTP/1.1
If-None-Match: "catalog-v27"
```

If the validator still matches under conditional GET semantics:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v27"
Cache-Control: public, max-age=30, s-maxage=300
```

**304 has no response body**. The cache reuses its stored representation and updates metadata per rules. After revalidating, a CDN can return **200 with cached body** downstream even though upstream returned 304; never assume clients always see 304.

### Strong vs. Weak ETags

- **Strong ETag**, e.g., `"catalog-v27"`: strong validators must reflect appropriate byte-level equivalence of the representation.
- **Weak ETag**, e.g., `W/"catalog-v27"`: expresses semantic equivalence without promising byte-for-byte identity.

For conditional `GET` with `If-None-Match`, weak ETag comparison can match. For concurrent updates `PUT/PATCH + If-Match`, HTTP uses **strong comparison**, so never use weak ETags to prevent lost updates. A hand-rolled version string is not a valid strong validator if payloads change without bumping the version.

### Last-Modified and If-Modified-Since

```http
HTTP/1.1 200 OK
Last-Modified: Tue, 17 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60
```

Subsequent request:

```http
GET /public/catalog HTTP/1.1
If-Modified-Since: Tue, 17 Nov 2026 09:00:00 GMT
```

If the representation is not newer than the applicable time, the server can return 304. However, one-second resolution, multiple edits within one second, and clock skew can make timestamps unreliable. ETags usually fit better when reliable versions/hashes exist.

When both `If-None-Match` and `If-Modified-Since` appear, HTTP prioritizes **`If-None-Match`** where applicable; never write controllers checking both independently and returning inconsistent 304s.

## 7. Vary: Do Different Requests Truly Share One Representation?

`Vary` lists **request headers** affecting representation selection. A cache holding a prior response may reuse it only when matching conditions hold.

Example with the same URI and different languages:

```http
GET /public/help HTTP/1.1
Accept-Language: vi
```

```http
HTTP/1.1 200 OK
Content-Language: vi
Vary: Accept-Language
Cache-Control: public, max-age=300
```

When another client sends `Accept-Language: en`, the cache must pick the appropriate representation rather than serving Vietnamese content from a mismatched variant.

| Header in Vary | When to Consider | Trade-off |
|---|---|---|
| `Accept-Encoding` | Content compressed via gzip/br or uncompressed | Separate compressed variants |
| `Accept-Language` | Content localized per request language | Increases variants and lowers hit ratio |
| `Accept` | JSON, HAL, XML, or supported media types | Avoids serving wrong representation type |
| `Origin` | CORS responses vary by Origin | Prevents serving stale Access-Control-Allow-Origin |
| `Cookie` | Representation depends on cookie | Bloat-prone keys; better avoid shared-caching personal data |
| `Authorization` | Data changes by credential | **Never treat Vary as sufficient safety to cache private data on CDNs** |

Specifically, **`Vary: Authorization` does not by itself allow responses with Authorization to be stored in shared caches**. HTTP has dedicated rules for requests carrying Authorization, and cache vendors differ. For private data, use `private`/`no-store` or explicit bypasses rather than merely adding Vary.

`Vary: *` signals the representation depends on factors caches cannot match via standard headers, restricting reuse; never use it as a "disable caching" shortcut instead of `no-store`.

### Query Strings Do Not Belong in Vary

`Vary` pertains to **request headers**, not query parameters. URIs including query strings normally belong to the default cache key, yet CDNs can be configured to ignore, sort, or allowlist specific query parameters. Hence `GET /products?currency=VND` and `?currency=USD` risk serving wrong data if the edge **drops `currency` from the key**, even if `Vary` is spotless.

## 8. Cache Key: Defining What Counts as "The Same Request"

Cache keys typically derive from method and effective URI (scheme/host/path/query), paired with `Vary`-based representation selection. Yet CDNs/reverse proxies offer **custom cache keys**, so never guess.

Factors that can alter results:

- Hostname: `api.example.test` vs. `static.example.test`.
- Path and trailing slash: `/catalog` vs. `/catalog/`.
- Query filter/sort/page/currency/locale: `?category=books`, `?page=2`.
- `Accept`, `Accept-Language`, `Accept-Encoding` headers.
- Versioning conventions: file URIs with hashes or versions in paths.
- Cookies/Authorization: typically must bypass for user-private responses.
- Custom headers like `X-Tenant-ID` if actually used to pick data; enforce trust boundaries and never trust unverified client headers.

**Severely broken** example:

```text
Request A:
GET /orders?tenant=A
Authorization: Bearer token-A

Request B:
GET /orders?tenant=B
Authorization: Bearer token-B

CDN cache key configured as "/orders" only
=> Tenant A's response can be served to Tenant B.
```

This is a security bug caused by cache key/scope, **not merely a performance bug**.

### Safety Rules

1. Reserve CDN caching for **public, identity-independent resources**.
2. For user/tenant responses, **never store in shared caches** by default unless a reviewed isolation and permission design exists.
3. Never trust a `tenantId` query parameter for authorization; the server must derive permissions from verified identity.
4. If responses vary by header, verify `Vary` and per-tier cache key configs.
5. Never embed tokens, passwords, or secrets in URLs/queries to make caching "easier".
6. Test URL encoding, casing, query ordering, and CDN-canonicalized variants.
7. Whenever changing cache keys, assess stale data and purge plans to prevent wrong reuse.

## 9. Authorization and Cookies: Cache Security Boundaries

Authenticated responses to `GET /me` or `GET /orders` may carry personal data. **Never enable shared caching by default** merely because the method is GET.

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept

{"id":"u-42","email":"person@example.test"}
```

`private, no-store` expresses a cautious policy here. `no-store` already prevents compliant cache storage; `private` underscores that shared caches are forbidden. For lower-sensitivity data, `private, no-cache` allows private-cache revalidation; choose according to security needs.

### Can Shared Caches Store Responses to Requests with Authorization?

Under HTTP caching, responses to requests carrying `Authorization` **must not normally be reused by shared caches** unless explicit permitting response directives appear—such as `public`, `s-maxage`, or `must-revalidate` under specified rules. This is a **protocol capability**, not an invitation to put user-private data onto CDNs.

Safe approach for typical REST APIs:

- **Truly public data:** expose dedicated public endpoints requiring no tokens/cookies where possible.
- **Personal or tenant-specific data:** emit `private`/`no-store` or configure explicit CDN bypasses.
- **If shared caching per tenant is mandatory:** design trusted-edge tenant resolution, cache keys and policies, permission revocation, key rotation, purging, and auditing; run cross-tenant tests before production.

### Set-Cookie

Some proxies/CDNs **skip caching** responses carrying `Set-Cookie` by default, or apply custom rules. Never assume every vendor behaves identically. Turning on "cache everything" for session-cookie HTML/API responses can leak data even when the app returns valid `200`s.

**Never rely on `Vary: Cookie` as a generic fix**: cookies vary wildly, exploding variants and retaining risk if the CDN strips/normalizes them wrongly. For user-private responses, prefer bypassing.

## 10. CDN: Edge PoPs, Origin, and Cache States

A CDN typically operates in steps:

1. Client connects via DNS/TLS to an edge near or routed per policy.
2. Edge evaluates route rules: is this request eligible for caching?
3. Builds cache key from URL, headers, and rules.
4. On **HIT**, returns fresh representation (or stale if policy permits).
5. On **MISS**, fetches origin/upper tier, checks cacheability, and stores if valid.
6. When stale, CDN can revalidate via ETag/Last-Modified or re-fetch.
7. On **BYPASS**, forwards request without reading/storing cache per policy rules.

### Diagnostic Terms

| Term | Common Meaning | Further Checks Needed |
|---|---|---|
| **HIT** | A cache tier served a stored response | Which tier? Do permissions/filters/freshness match? |
| **MISS** | No usable entry found at the reporting tier | An upper tier may still HIT; did query keys match? |
| **BYPASS** | Rule intentionally skipped cache | Triggered by cookie, auth, path, request header, or policy? |
| **EXPIRED** | Entry exceeded freshness; needs fetch/revalidation | Was stale served? |
| **REVALIDATED** | Cache re-verified with upstream/origin | Origin may return 304; client does not necessarily see 304 |
| **STALE** | Stored old data served under permitted mechanism | Valid per freshness/safety rules? |
| **DYNAMIC** or similar | Provider treats response as uncacheable per rules | Not a standard HTTP status name |

**HIT/MISS/... labels typically appear in provider-defined headers**, not a universal standard value set enforced across all CDNs.

### Distinguishing PoPs and Multi-Tier Caching

The first request at edge A may MISS while an upper cache tier HITs; requests from another region hitting edge B may MISS. Never judge system-wide cache hit ratios from two requests on one machine. Collect metrics broken down by PoP, cache tier, URL class, status, and time, alongside routing knowledge.

## 11. Reverse Proxy Caching: NGINX Example

A reverse proxy can sit before a Java/Spring origin to offload public read APIs. This **illustrative** NGINX snippet applies strictly to a path **proven to be public**:

```nginx
http {
    proxy_cache_path /var/cache/nginx/public-api
        levels=1:2
        keys_zone=public_api:10m
        max_size=1g
        inactive=10m
        use_temp_path=off;

    upstream catalog_origin {
        server catalog-app:8080;
    }

    server {
        listen 8080;

        location = /public/catalog {
            proxy_pass http://catalog_origin;

            proxy_cache public_api;
            proxy_cache_methods GET HEAD;
            proxy_cache_key "$scheme$request_method$host$request_uri";

            # Skip cache when request carries credentials/cookies.
            proxy_cache_bypass $http_authorization $http_cookie;
            proxy_no_cache     $http_authorization $http_cookie;

            # Helps coalesce concurrent requests for the same cache key.
            proxy_cache_lock on;

            # Diagnostic header for this NGINX layer only.
            add_header X-Proxy-Cache $upstream_cache_status always;
        }
    }
}
```

**Understand the limits of this config:**

- This is not production-ready configuration. Production needs TLS, trusted proxies, Host validation, logging, upstream health checks, route rules, access controls, and data governance.
- `location = /public/catalog` matches only this exact URI path (query strings do not alter location matching); subresources must be reviewed and configured individually rather than caching whole prefixes.
- Never use `proxy_ignore_headers Cache-Control` to force caching regardless of `private`/`no-store`. NGINX normally evaluates response headers like `Set-Cookie` and other rules too.
- The snippet omits forced TTLs via `proxy_cache_valid`: origin must return proper caching headers. Proxy TTL policies must be explicit, consistent with origin, and aligned with data needs.
- `proxy_cache_key` and `proxy_cache_bypass`/`proxy_no_cache` must be tested across differing queries/filters. Never treat config alone as proof of safety.
- `X-Proxy-Cache` reflects **this NGINX tier**, not an upstream CDN; clients may not see it if downstream proxies/CDNs strip headers.
- Never enable prefix caching if private resources live under the same namespace.

### `proxy_cache_bypass` and `proxy_no_cache` Differ

In NGINX:

- `proxy_cache_bypass` controls **not serving an existing cached entry** under stated conditions.
- `proxy_no_cache` controls **not storing the response** in cache under stated conditions.

When bypassing caches for credential/cookie-bearing requests, configure **both directions** (read and write) and verify response policies. Bypassing reads while still storing responses can cause unintended side effects in some setups.

## 12. Spring Boot: Returning Contract-Compliant Headers from Controllers

A public catalog endpoint emitting cache metadata in Spring:

```java
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

@RestController
@RequestMapping("/public/catalog")
public class PublicCatalogController {

    private final CatalogService catalog;

    public PublicCatalogController(CatalogService catalog) {
        this.catalog = catalog;
    }

    @GetMapping
    public ResponseEntity<CatalogView> getCatalog(WebRequest request) {
        CatalogView view = catalog.currentPublicView();

        // Must change whenever the public representation changes.
        String etag = "\"" + view.representationVersion() + "\"";

        CacheControl policy = CacheControl
                .maxAge(Duration.ofSeconds(60))
                .sMaxAge(Duration.ofMinutes(5))
                .cachePublic();

        if (request.checkNotModified(etag)) {
            return ResponseEntity.status(304)
                    .eTag(etag)
                    .cacheControl(policy)
                    .build();
        }

        return ResponseEntity.ok()
                .cacheControl(policy)
                .eTag(etag)
                .body(view);
    }
}
```

**Technical notes:**

1. `CatalogService` and `CatalogView` are illustrative application types to define separately.
2. `view.representationVersion()` must reflect the **exact representation** at that URI: data, projections, public prices/attributes, locale variants, and anything altering the body.
3. `WebRequest.checkNotModified(etag)` evaluates conditional requests. Verify behavior on your running Spring version; avoid raw ETag string comparisons when framework helpers handle preconditions accurately.
4. Building `CatalogView` before checking ETag still incurs DB/CPU work. An optimization fetches lightweight version/metadata first and loads full bodies only when needed, preserving version consistency.
5. `sMaxAge`/`cachePublic` are Spring `CacheControl` APIs; verify dependency versions and actual generated HTTP headers rather than guessing from code.
6. Never apply this policy to user- or tenant-scoped data. If requests carry Authorization while the representation is public, review shared-cache/edge rules to avoid wrong delivery.
7. Security/filters, gateways, reverse proxies, and CDNs may still append or overwrite cache headers.

### Avoid Under-Scoped ETags

If a representation contains `name` and `price`, bumping ETag only when `name` changes causes clients to receive false 304s after `price` updates. For multi-item catalogs, version must cover all response-affecting data, or use controlled representation fingerprinting/hashing.

If responses vary by `Accept-Language` or `Accept`, provide matching variant validators and `Vary`, or split into explicit resource URIs.

### Spring Security Can Inject Cache-Control

Spring Security configurations may add anti-caching headers by default on certain responses, or filters/proxies may alter headers. **Always verify actual HTTP responses** after security filters, servlet container, gateway, and CDN. Never assert `CacheControl` objects in unit tests and assume the CDN sees the exact directives.

## 13. Spring Boot: User-Private Data Must Differ from Public Catalogs

A `/me` resource containing personal data:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping("/me")
public ResponseEntity<ProfileView> getMyProfile(
        AuthenticatedPrincipal principal) {

    ProfileView profile = profileService.visibleProfile(principal);

    return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(profile);
}
```

`AuthenticatedPrincipal`, `ProfileView`, and `profileService` are illustrative; wire your application's actual authentication and authorization.

**The goal of `no-store`** is preventing HTTP caches from storing sensitive content. This rule does not replace log redaction, browser storage protection, and transport security. Another API might select `private, no-cache` if private browser caching is permitted by business rules; decide intentionally instead of copying one header everywhere.

### Recommended Endpoint Classification

| Resource | Suggested Policy | Reason |
|---|---|---|
| `GET /public/catalog` | `public, max-age=60, s-maxage=300` | Public content, shareable |
| `GET /public/docs/{version}` | Long TTL if URI is versioned/immutable | URL changes whenever content changes |
| `GET /me` | `no-store` or private per policy | User data |
| `GET /orders` | `private`/`no-store`, CDN bypass on auth | Permission/tenant-scoped data |
| `GET /public/search?query=...` | Short TTL, query-scoped key; bound cardinality | High query variance and freshness |
| `GET /public/products/{id}` | Reasonable TTL + ETag + purge on update | Products change over time |
| `POST /payments` | Never cache response like public GET | Side effects/idempotency dominate |

TTL values are examples; measure freshness needs, update frequency, and purge capabilities per system.

## 14. Verifying Real Headers with curl.exe

**The source of truth is the actual HTTP response along the client path**, not annotations, CDN UI settings, or documentation claims.

On **Windows PowerShell 5.1**, `curl` can be an alias for `Invoke-WebRequest`. To use standard curl syntax, invoke **`curl.exe`** explicitly. Commands below use illustrative domain `api.example.test`, not a live service; substitute an authorized test URL.

### Step 1 — Call the Same URL Twice Without Forcing Revalidation

```powershell
curl.exe -sS -D - -o NUL -H "Accept: application/json" "https://api.example.test/public/catalog?category=books"

curl.exe -sS -D - -o NUL -H "Accept: application/json" "https://api.example.test/public/catalog?category=books"
```

- `-D -`: prints response headers to stdout.
- `-o NUL`: on Windows discards body to inspect headers cleanly; **method remains GET**, not HEAD.
- `-sS`: suppresses progress bars while still showing connection errors.
- Keep **identical scheme, host, path, query, and relevant headers** across both calls. Changing `Accept` or hitting a different edge/location can alter results.

This beats running `curl.exe -I` when checking GET caching: `-I` sends **HEAD**, which may trigger different cache rules and upstream behavior.

### Step 2 — Inspect Key Headers

Illustrative first output:

```http
HTTP/1.1 200 OK
Date: Wed, 18 Nov 2026 11:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v27"
Vary: Accept-Encoding
Age: 0
X-Cache: MISS
Content-Type: application/json
```

Second call, same edge path and cache key:

```http
HTTP/1.1 200 OK
Date: Wed, 18 Nov 2026 11:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v27"
Vary: Accept-Encoding
Age: 4
X-Cache: HIT
Content-Type: application/json
```

**These are hypothetical outputs for explanation**, not live command results. `X-Cache` is proxy/CDN-defined, not a standard header across all platforms. `Age` generally shows estimated response age when served through shared caches.

HITs do not always increment `Age` linearly second by second: differing PoPs/tiers, revalidation, clocks, vendor internals, and regenerated responses all cause variations.

### Step 3 — Record All Relevant Fields

| Header/Observation | What Does It Help Verify? | Inference Limits |
|---|---|---|
| `Cache-Control` | Which store/revalidation policy origin/intermediaries advertise | Does not prove the cache obeyed it |
| `Age` | Estimated response age through shared caches | Missing or 0 does not prove MISS |
| `ETag` | Representation validator | Does not prove ETag covers all content |
| `Last-Modified` | Time validator when used | Precision/accuracy limits |
| `Vary` | Request headers affecting cache matching | Does not expose all custom CDN keys |
| `Date` | HTTP response generation time | Cannot infer TTL alone |
| `Via` | May reveal intermediate hops | Many infrastructures hide/strip or customize |
| `X-Cache`/`CF-Cache-Status` | Tier/vendor-specific status if emitted | Non-standard; may reflect only one tier |
| `Server`/`X-Served-By` | Path hints when exposed | Often hidden for security; insufficient to confirm cache |
| Before/after body hash/`ETag` | Whether data actually updated | Must compare same URI/headers and permissions |
| Latency | HITs generally cut time depending on network | Low latency **does not prove** HIT |

### Step 4 — Read Bodies When Needed

When checking data leaks, variants, or freshness, **do not inspect headers alone**:

```powershell
curl.exe -sS -i -H "Accept: application/json" "https://api.example.test/public/catalog?category=books"
```

`-i` prints headers with body. For sensitive data, test only in authorized accounts/environments and keep tokens/bodies out of shared logs.

## 15. Testing Revalidation with If-None-Match

If the initial GET returned:

```http
ETag: "catalog-v27"
Cache-Control: public, max-age=60
```

Send a conditional GET:

```powershell
curl.exe -sS -D - -o NUL -H 'If-None-Match: "catalog-v27"' "https://api.example.test/public/catalog"
```

When ETag still matches, the client may see:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v27"
Cache-Control: public, max-age=60
```

However, a CDN may serve from its own cache and respond differently depending on revalidation paths, and middleware may adjust headers. Never use a single request to prove whole-system policy.

### Should You Send `Cache-Control: no-cache` When Testing HITs?

A request with:

```powershell
curl.exe -sS -D - -o NUL -H "Cache-Control: no-cache" "https://api.example.test/public/catalog"
```

can **force caches to revalidate** or take a different handling path depending on tier. Therefore, when measuring **normal HITs**, omit the request `no-cache` header initially. Use it intentionally in **revalidation test steps**, noting that results depend on CDN/proxy implementation.

Likewise, appending random queries like `?cacheBust=123` changes cache keys on many setups, turning the test into a MISS check for a new key; avoid random queries in HIT tests unless testing cache misses specifically.

## 16. Testing Vary and Cache Keys Across Two Variants

### Multilingual Content

```powershell
curl.exe -sS -i -H "Accept-Language: vi" "https://api.example.test/public/help"
curl.exe -sS -i -H "Accept-Language: en" "https://api.example.test/public/help"
```

Verify:

- `Vary: Accept-Language` when representation depends on the header.
- Matching `Content-Language` where used.
- Vietnamese body never served to English requests.
- No wrong cache hits when alternating vi/en/vi requests.

### Multiple Representation Types

```powershell
curl.exe -sS -i -H "Accept: application/json" "https://api.example.test/public/catalog"
curl.exe -sS -i -H "Accept: application/hal+json" "https://api.example.test/public/catalog"
```

If the endpoint supports both representations, require proper `Content-Type` and `Vary: Accept` or equivalent key rules. Never emit plain JSON tagged `application/hal+json` because the CDN retained an old variant.

### Query Parameters

```powershell
curl.exe -sS -i "https://api.example.test/public/products?currency=VND"
curl.exe -sS -i "https://api.example.test/public/products?currency=USD"
```

Compare prices/currency fields, not just `HIT/MISS`. If the edge cache key omits `currency`, a HIT response can be **fast yet wrong**.

## 17. Verifying Private Data Is Not Shared

Cache testing is only truly safe when testing **two users/tenants with distinct permissions and data**.

### A/B Test Scenario

1. Create two test accounts `userA` and `userB` in an authorized environment with distinct profile/order data.
2. User A calls `GET /me` or `GET /orders` through the real CDN/gateway path, recording status, headers, and A's data.
3. User B calls the **same URI** with different credentials; must never receive A's data or privileged fields.
4. Repeat calls to uncover behavior once a response is populated in cache.
5. Cycle across queries/filters/Accept/locales, and after permission changes to verify cache invalidation.
6. Check CDN rules/bypass or privacy headers; inspect both body and `_links` if using hypermedia.

Example two requests with test tokens:

```powershell
curl.exe -sS -i -H "Authorization: Bearer TOKEN_TEST_USER_A" "https://api.example.test/me"
curl.exe -sS -i -H "Authorization: Bearer TOKEN_TEST_USER_B" "https://api.example.test/me"
```

**Never put real tokens in examples, screenshots, chat logs, or shared scripts.** In real workflows, avoid exposing credentials in shell history if policy forbids; use environment variables or secure test harnesses.

### Acceptance Criteria

- B never receives A's private data, even when A's response is cached at any tier.
- `Cache-Control` for private resources matches policy, and the CDN genuinely bypasses/avoids storing.
- State is never shared improperly even when A and B send identical `Accept`/query paths.
- When permissions are revoked, cached responses do not keep exposing data past the accepted window.
- Never trust a single `X-Cache: MISS` as proof of safety: test repeatedly, inspect bodies, and audit cache keys.

## 18. Cache Poisoning, Cache Deception, and Self-Inflicted Mistakes

### Cache Poisoning

An attacker tricks a shared cache into storing a malicious or wrong response and serving it to other users.

For example, an origin uses an untrusted `X-Forwarded-Host` header to construct absolute URLs in the body while the CDN excludes that header from the key. An attacker makes the origin emit bad links, and the cache stores that representation under a shared key.

**Prevention:** trust forwarded headers only from configured proxies, canonicalize hosts, control response-affecting request headers, align `Vary`/cache keys, and never cache responses built from untrusted unvalidated inputs.

### Cache Deception

A route carrying user-private data such as `/account/statement.pdf` gets treated as static/public by the CDN merely due to its `.pdf` extension or overly broad path rules. If stored under a shared key, others may retrieve private data mistakenly.

**Prevention:** cache by reviewed resource lists rather than file extensions; enforce response policies on private content, bypass CDN by route/credential, and run cross-user tests.

### Vary and Encoding Mismatches

One layer serves `Content-Encoding: br` to a client lacking Brotli support, or `Content-Type: application/json` for a HAL body. This is a key/representation negotiation bug that breaks clients even with status 200.

### URL and Query Canonicalization

Two logically equivalent URLs may cache separately, cutting HITs; worse, two **semantically different** URLs normalized to one key serve wrong data. Check how the CDN handles:

- Query parameter ordering and duplicate keys.
- URL-encoded paths/queries.
- Path case sensitivity when origin is case-sensitive.
- Query filters, currency, locale, pagination.
- Representation-selecting headers.

**Cache performance can never be traded for correctness and security.**

## 19. Cache Invalidation: TTL, Purge, and Versioned URLs

When source data changes, cached entries may remain fresh. Three broad strategies exist:

| Approach | Idea | Trade-off |
|---|---|---|
| **TTL** | Wait for representation to expire and re-fetch/revalidate | Simple, yet data stays stale during TTL window |
| **Purge/invalidate** | Proactively delete/mark cache entries upon changes | Requires key/URL/tag mapping and propagation lag |
| **Versioned/immutable URL** | Content change changes URI, e.g., `/assets/app.9b61.js` | Suits immutable assets; requires managing references/versions |

### Hashed Assets

```http
GET /assets/app.9b61.js HTTP/1.1
```

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=31536000, immutable
Content-Type: text/javascript
```

Long TTLs work when **content at that URI is truly immutable**. On a new build, generate a new hashed filename instead of overwriting `app.9b61.js`. `immutable` advises clients to skip needless conditional requests while fresh; it never replaces security rules or forces caches to store.

Conversely, an SPA's `index.html` needs an update-friendly policy; never give `index.html` a one-year TTL if it changes on every deploy without a versioned URL.

### Frequently Changing REST Data

For `/public/products/p-1`, pair short TTL + ETag + post-update purge. If a product has multiple cached variants by currency/locale/filter, **purges must cover all affected variants**, not just one base URL.

### Purging Is Not a Global Instantaneous Promise

A CDN has many PoPs, tiers, and propagation mechanisms. After a purge:

- Some locations may update faster than others.
- Browsers may hold fresh copies under `max-age` without listening to CDN purge commands.
- Other intermediate proxies may keep old entries.
- Stale-serving infrastructure may apply separate rules during origin errors.

If business requires instant permission changes, data takedowns, or price corrections, purge + TTL alone is insufficient; build request-time consistency and security checks.

## 20. Cache Stampedes and Stale Strategies

When a popular entry expires simultaneously, thousands of clients can ask the origin to regenerate content at once (cache stampede).

Defenses:

1. **Request collapsing/cache lock**: let one request fetch/revalidate while peers sharing the key wait or receive its result.
2. **TTL jitter**: stagger expiration times across keys to prevent synchronized load spikes.
3. **Stale-while-revalidate**: serve old representations during a permitted window while revalidating in background.
4. **Stale-if-error**: use old copies briefly during eligible origin errors rather than failing all clients.
5. **Prewarming**: pre-populate hot keys after deploys/purges with cost controls.
6. **Rate limiting/circuit breakers**: protect origin rather than letting retries turn into storms.

Example:

```http
Cache-Control: public, max-age=60, s-maxage=300, stale-while-revalidate=30, stale-if-error=120
```

This fits **stale-tolerant public resources**. Never use it for wallet balances, access permissions, private info, or workflows requiring accurate data. Document maximum real staleness and when errors must be returned instead of stale content.

## 21. Negative Caching: Storing Not-Found Responses

A non-existent resource may be polled repeatedly by crawlers or bots. Caching `404` responses briefly reduces load.

```http
HTTP/1.1 404 Not Found
Cache-Control: public, max-age=10
Content-Type: application/problem+json

{"type":"about:blank","title":"Not Found","status":404}
```

Still, check carefully:

- The resource could be created right afterward; caching 404 keeps clients seeing "not found" until expiry or purge.
- `404` is sometimes used to **conceal unauthorized resources**; never shared-cache such responses in ways that leak or deny across users.
- A 404 carrying request IDs or private metadata also does not fit public caching.
- Certain statuses can be cached heuristically; never assume omitting `Cache-Control` keeps 404 uncached.

For dynamic public APIs, define **explicit policies for 404/410/redirects** instead of optimizing only 200s.

## 22. Pagination, Search, and Cache Hit Ratios

A collection API spawns many variants:

```text
GET /public/products?category=books&page=0&size=20
GET /public/products?category=books&page=1&size=20
GET /public/products?category=books&page=0&size=50
GET /public/products?category=books&page=0&size=20&sort=price,asc
GET /public/products?query=usb-c&page=0&size=20
```

When every filter/query/sort/page creates a separate key, per-key hit ratios can drop, cache memory bloats, and purging gets complicated.

### Reducing Variant Count

- Cap `size`, allowlist sort/filter fields.
- Normalize query/URL serialization when origin and CDN share rules preserving semantics.
- Tailor TTLs per endpoint; skip caching dynamic searches with unbounded query space if ineffective.
- Consider caching first pages/popular filters while bypassing rare queries.
- Evict rarely used keys and enforce per-route/tenant quotas.
- Measure hit ratios by **resource class**, not just one CDN-wide aggregate.

**Never strip filters from cache keys just to boost hit ratio.** Doing so returns inaccurate data. For private or tenant-based queries, enforce server-side authorization and bypass/verified-safe caching.

## 23. HTTP Status and Response Body: What Caches Must Understand

| Scenario | Proper Status/Headers | Cache Note |
|---|---|---|
| GET public representation | `200` + `Cache-Control`/`ETag` | Storable and reusable per rules |
| GET unchanged per validator | `304 Not Modified` | No body, reuse valid stored copy |
| Download file chunk | `206 Partial Content` | Dedicated range/validator rules; never mix partial responses |
| GET private profile | `200` + `private` or `no-store` | Never store in shared caches |
| GET empty collection | `200` with empty list | Cacheability follows policy, not "empty means error" |
| GET missing resource | `404` | Cacheable; needs proper TTL/negative caching |
| POST create resource | `201 Created` + `Location` | Plan invalidation of affected GET collections |
| PUT/PATCH update | `200/204` or proper error | Invalidate caches holding prior representation |
| Rate limited | `429` and `Retry-After` if applicable | Never shared-cache per-client/quota responses indiscriminately |
| Origin temporarily unavailable | `503` and `Retry-After` if applicable | Stale-if-error only when permitted |
| Gateway timeout | `504` | Retries must weigh side effects; never blindly repeat POST |

**Returning all errors as HTTP 200** causes intermediaries to cache error bodies as successful representations whenever cache keys/TTLs allow. Return accurate status codes and configure error caching explicitly.

## 24. Environments and Real-World Verification Tools

Multiple places outside application code can alter headers:

1. **Spring application**: `ResponseEntity`, servlet filters, Spring Security.
2. **Ingress/reverse proxy**: appends or overrides `Cache-Control`, ETag, `Vary`.
3. **CDN edge rules**: Cache Everything, Edge TTL, query keys, bypass, origin overrides.
4. **Load balancer/gateway**: path rewrites, content encoding, auth.
5. **Browser/client**: request cache modes, devtools, service workers, and local caches.

Hence, inspect **at least two points** where authorized:

- Directly through an ops-controlled internal/origin path to see what the app actually emits.
- Through the **public user-facing URL** to see what edge/proxy delivers.

With multiple reverse proxies, identify each diagnostic checkpoint. Never bypass firewalls/security to hit origin directly; use only authorized test paths.

### DevTools Is Helpful Yet Has Limits

In browsers, the Network tab indicates `from memory cache`, `from disk cache`, request/response headers, transferred bytes, and status. However:

- Checking **Disable cache** alters real-user behavior.
- Service workers can intercept requests before the network layer.
- Responses served from browser cache never hit the CDN; CDN headers displayed may be stale stored headers.
- The Network tab does not replace edge/CDN and origin telemetry.

To verify **CDN HIT/MISS**, use an HTTP client controlling request cache modes, inspect live headers, and cross-check infrastructure metrics.

## 25. Repeatable End-to-End Verification Process

A practical test plan specifies **preconditions**, **steps**, **expected observations**, and **bounded conclusions**.

### Phase A — Establish Cache Contracts

Pick 3 representative resources:

| Resource | Data Class | Expectation |
|---|---|---|
| `GET /public/catalog` | Public, updates every few minutes | CDN can HIT; short TTL + ETag |
| `GET /me` | User-private | CDN never stores; zero A/B data leaks |
| `GET /public/help` | Public, multilingual | Cached per language variant, never mixed |

Record upfront: expected statuses, `Cache-Control`, `Vary`, ETag, TTL, cookie/auth policies, purge strategy, and measurement plan.

### Phase B — Verify Origin Responses

- Confirm Spring emits exact headers and payloads.
- Check 200, 304, 404, and other error responses.
- Confirm validators change when content changes.
- Confirm private endpoints are never marked public.

### Phase C — Verify Through CDN/Reverse Proxy

- Send two identical GETs; inspect vendor status, `Age`, and body.
- Test query, `Accept`, and `Accept-Language` variants.
- Test requests with cookies/Authorization per policy.
- Use conditional GET and evaluate 304/revalidation.
- For mutable public data, update versions or purge per plan and verify new content appears.

### Phase D — Verify Multi-Tenant Safety

- Use two distinct test users A/B with distinguishable data.
- Hit the same URI across multiple GETs; confirm zero data bleed.
- Check cache keys when filter/sort/tenant/locale differ.
- Confirm the CDN never stores private responses even after a prior cacheable request.

### Phase E — Measure Load and Observability

- Cache hit ratio per route/PoP.
- p50/p95 latency at edge and origin.
- Origin request rate, DB QPS/CPU/IO.
- Bandwidth egress, response bytes, cache storage.
- Revalidation ratio, purge propagation, and stale-serving counts if enabled.
- Error/timeout rates, especially during simultaneous MISS storms post-purge.

### Phase F — Archive Test Evidence

Each test case keeps: environment, timestamp, secret-redacted URL, relevant request headers, status, response headers, body marker (hash or test data), PoP/tier if available, PASS/FAIL verdict, and measurement limits.

Never capture live tokens or personal payloads to prove caching; use test accounts and safe hashes/markers.

## 26. Automated Testing with Spring MockMvc and HTTP Integration

### Unit/MockMvc: Checking Application Header Contracts

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

mockMvc.perform(get("/public/catalog"))
    .andExpect(status().isOk())
    .andExpect(header().exists("Cache-Control"))
    .andExpect(header().exists("ETag"));

mockMvc.perform(get("/me"))
    .andExpect(status().isOk())
    .andExpect(header().string("Cache-Control",
        org.hamcrest.Matchers.containsString("no-store")));
```

These tests require valid security fixtures for `/me`, application context, and mock data. Add exact assertions for public TTLs, conditional GET, and content types; checking header existence alone is insufficient.

### Testing Conditional GET

```java
mockMvc.perform(get("/public/catalog")
        .header("If-None-Match", "\"catalog-v27\""))
    .andExpect(status().isNotModified())
    .andExpect(content().string(""));
```

This assumes fixtures return `ETag: "catalog-v27"`; in real tests **read the ETag from the first response** and send it back instead of hardcoding a mutable version.

### Integration Tests: Require a Real Proxy/CDN Path

MockMvc skips CDNs, so **it cannot verify HIT/MISS, Age, purging, or vendor cache keys**. Test in a staging/integration environment over proxied URLs using authorized test accounts and data.

Automated test outline:

```text
1. GET public catalog; save status, body hash, Cache-Control, ETag, Age, vendor cache header.
2. GET same URL and headers; compare body hash, freshness, and cache status.
3. GET differing query/locale; confirm variants are not mixed.
4. Conditional GET with ETag; accept accurate 304 or defined cache-layer behavior.
5. GET private profile for user A, then user B; verify no response sharing.
6. Update staging catalog or perform controlled purge; verify fresh content within freshness SLO.
7. Record origin request rate and cache hit ratio to confirm gains.
```

Never write brittle tests asserting `X-Cache: HIT` on the second request and failing unconditionally: different PoP routing, cache rules, warm-up, or TTLs can alter it. **Correctness and privacy tests are hard requirements**; hit-ratio checks need statistical scope/windows.

## 27. Performance Optimization Must Account for Consistency and Cost

Caching lowers p95 latency yet carries costs:

| Goal | Potential Benefit | Risk/Cost |
|---|---|---|
| Low latency | Edge responds faster than distant origin | Stale content if TTL/purge errs |
| Lower DB QPS | Many GETs skip app | Post-purge MISS spikes can cause surges |
| Lower origin egress | CDN serves popular content | CDN request/storage/egress fees |
| Availability on origin failure | Stale-if-error for public content | Displays outdated content, harder debugging |
| Multi-language/currency | Serves localized variants near users | Key explosion, lower hit ratios |
| Permission-gated data | Can optimize if custom-designed | Severe tenant/user leak risks |
| Immutable assets | Long TTL, minimal origin traffic | Needs versioned URLs and deploy discipline |
| Dynamic search APIs | Caches popular queries | High cardinality and tough invalidation |

An architecture with **high cache hit ratio yet wrong data** is not a successful optimization. KPIs must include correctness/privacy, freshness SLOs, error budgets, and total cost of ownership (TCO).

## 28. Case Study: CDN Serves Wrong Product Price by Currency

### Context

A public API:

```text
GET /public/products/p-1?currency=VND
GET /public/products/p-1?currency=USD
```

The Spring origin returns different bodies per `currency`. To boost hit ratio, the CDN cache key was set to **path only**, ignoring query strings.

### Bug Behavior

```mermaid
sequenceDiagram
  participant A as Client VND
  participant E as CDN Edge
  participant O as Origin
  participant B as Client USD
  A->>E: GET /p-1?currency=VND
  E->>O: MISS: fetch VND
  O-->>E: 200, price=850000 VND
  E-->>A: 200 VND
  B->>E: GET /p-1?currency=USD
  Note over E: Cache key is only /p-1
  E-->>B: 200, cached price=850000 VND
```

The CDN reports `HIT` and low latency, yet serves wrong content because semantically distinct requests collapsed into one cache key.

### Remediation

1. Identify all query parameters affecting representations: `currency`, locale, price lists, query, filter, sort.
2. Configure cache keys to retain those parameters or separate URIs explicitly (e.g., `/public/prices/VND/products/p-1`).
3. Test alternating VND/USD/VND comparing **body + Content-Type + currency**.
4. Purge poisoned entries from the old config and confirm the fix applies across all relevant edges.
5. If prices vary by **customer/personal promo**, never shared-cache by currency alone. Split public pricing from user-specific pricing into separate resources/policies.
6. Add contract/integration tests catching edge configs that strip `currency` on future deploys.

### Lesson

**Cache keys are part of the correctness contract.** Changing cache keys needs the same review rigor as changing data-processing code—not just performance tuning.

## 29. Case Study: Spring Returns Right ETag Yet CDN Keeps MISSing

### Symptom

The team sees:

```http
Cache-Control: public, max-age=60, s-maxage=600
ETag: "catalog-v27"
```

in Spring unit tests. Yet on the public internet, every request reaches origin and diagnostic headers continuously report `BYPASS` or `MISS`.

### Hypotheses to Verify

| Hypothesis | How to Verify |
|---|---|
| CDN caching disabled for `/api/*` routes | Check edge route rules and request classes |
| Requests carry session cookies or Authorization | Read safe request headers, check bypass rules |
| Origin emits `Set-Cookie`, preventing CDN caching | Inspect actual responses via CDN path |
| Status/content-type/body size ineligible for CDN caching | Compare against active CDN policy |
| Cache key varies per request due to dynamic queries/headers | Log key dimensions (redacting sensitive values) |
| Client sends `Cache-Control: no-cache` or cache-busting query | Compare normal requests vs. debug requests |
| Two test calls hit different PoPs/tiers | Compare PoP headers and CDN analytics if available |
| Intermediate proxy rewrites `Cache-Control` to `private` | Compare origin headers against public endpoint |
| TTL overridden to 0 at edge | Check config precedence and runtime results |
| Cache continuously purged/invalidated | Audit purge history and deploy events |

**Never blindly patch origin code before knowing which tier causes MISS.** Instrument per-layer observability to isolate the root cause.

### Definition of Done

- Public-path headers reflect intended policies.
- Identical requests hitting the same cache tier produce HITs when eligible.
- Origin request rate drops as expected under representative workloads.
- Query/locale variants never mix.
- Private data is never stored or served by shared caches.
- TTLs/purges take effect within approved freshness windows.

## 30. Practical Exercise: Designing and Verifying a Caching Strategy

### Problem Statement

A retail system exposes:

```text
GET  /public/products
GET  /public/products/{id}
GET  /public/help?lang=vi
GET  /me
GET  /orders?status=PAID
POST /orders
GET  /public/assets/app.ab12cd.js
```

Requirements:

- 80% of catalog reads target a few popular categories.
- Catalog updates roughly every 5 minutes; main pages tolerate at most 2 minutes of staleness.
- Profiles and orders are identity/tenant-scoped.
- SPA assets carry content hashes and never mutate post-deploy.
- Multi-country deployment with varying languages/currencies.
- Infrastructure has CDN, NGINX reverse proxy, and Spring Boot origin.

Numbers are **hypothetical practice assumptions**, not default TTL recommendations.

### Tasks

1. Classify which endpoints allow shared cache, private cache, or `no-store`.
2. Propose `Cache-Control` per group, explaining freshness and staleness tolerance.
3. Define the cache key for `GET /public/products` across filters, pagination, locale/currency, and `Accept` if needed.
4. Design accurate product `ETag` and conditional GET; explain when `304` occurs.
5. Write `curl.exe` commands testing two identical GETs, two language variants, and user A/B private responses.
6. Propose a purge plan for product price changes, distinguishing browser caches from CDN caches.
7. Configure NGINX/CDN bypass for `/me` and `/orders` without trusting `Vary: Authorization` alone.
8. Write MockMvc tests for `Cache-Control`/`ETag` and integration tests through the edge.
9. Track cache hit ratio, DB QPS, origin bandwidth, p95 latency, and stale data rates.
10. Troubleshoot a CDN HIT returning the wrong currency; state root cause and post-fix PASS criteria.

### Design Hints

| Resource | Sample Policy | Primary Verification |
|---|---|---|
| Public catalog | `public, max-age=30, s-maxage=120` + ETag | HIT after warm-up, max freshness within target |
| Public product detail | Moderate TTL + ETag + purge by ID | Price changes reach clients within accepted window |
| Localized public help | `Vary: Accept-Language` if header-selected; or key by `lang` query | Zero vi/en mixing |
| `/me` profile | `no-store` per policy | Two accounts never see each other's data |
| Tenant orders | CDN bypass; `private`/`no-store` per policy | Queries/lists/counts isolate tenants |
| POST create order | Never cache response like public GET | Accurate status; idempotency handled separately |
| Hashed JS asset | `public, max-age=31536000, immutable` | URIs never overwrite old content |

TTLs in the table are illustrative; evaluate both CDN and browser policies. To guarantee catalog never lags beyond 2 minutes, sum multi-tier cache windows, stale serving, propagation, and invalidation—never look at `s-maxage=120` alone and claim the SLO is guaranteed.

## 31. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Seeing `Cache-Control` in Spring and assuming CDN HITs | Misses edge rules/proxy overrides | Test real HTTP through public URLs |
| Using `no-cache` to forbid storing sensitive data | Responses can still store and revalidate | Use `no-store` when storage is forbidden |
| Setting `public, max-age=3600` on all GETs | Cross-user/tenant leaks or stale data | Classify public/private/no-store |
| Stripping query strings from cache keys to raise HITs | Mixes currencies/filters/pages | Keep all representation-affecting dimensions |
| Relying solely on `Vary: Authorization` | Does not ensure safe shared caching | Bypass/private/no-store and A/B tests |
| Testing HITs via `curl -I` and assuming GET behaves alike | HEAD rules differ from GET | Test GET with `curl.exe -D - -o NUL` |
| Sending `Cache-Control: no-cache` when measuring normal hit ratio | Can force revalidation | Separate HIT tests from revalidation tests |
| Concluding `Age: 0` means MISS | Multiple PoP/tier causes exist | Read vendor diagnostics and telemetry |
| Concluding `X-Cache: HIT` means data is right | Wrong cache keys still HIT | Test bodies/variants/authorization |
| ETag stays unchanged when price changes | Clients get 304 with old data | Tie validators to representations |
| Purging a URL assuming browsers clear cache too | Users keep stale copies | TTLs/browser policies/versioning |
| Caching 404 too long | New resources keep appearing missing | Short negative TTL, purge when needed |
| Caching private pages just for `.pdf` extension | Data leaks | Control routes/auth, prevent cache deception |
| Embedding tokens in URLs and shared-caching | Tokens logged/leaked | Keep credentials in headers/secure mechanisms |
| Skipping DB QPS/count checks after enabling CDN | Hard to verify real gains | Track origin QPS, p95, and cost |
| Using stale-if-error for balances/access rights | Business and safety failures | Allow stale only when requirements permit |
| Ignoring Spring Security/proxy header filters | Effective Cache-Control differs from code | Inspect responses after full middleware chain |

## 32. Production Deployment and Verification Checklist

- [ ] Resources classified by **public, private, sensitive** and shared-cache model.
- [ ] Cache keys capture all needed URL/query/variant dimensions and never trust unverified tenant inputs.
- [ ] `Cache-Control` accurate: `max-age`/`s-maxage`/`no-cache`/`no-store`/`private` properly understood.
- [ ] `Vary` reflects representation-affecting headers; CDN key configs align with origin logic.
- [ ] Responses with Authorization/cookies follow privacy policies, never shared-cached carelessly.
- [ ] `ETag`/`Last-Modified` reflect real content; conditional GET and 304 work properly.
- [ ] No bodies on `304`/`204`; consistent status/body/error policies.
- [ ] Tested two identical GETs across the public path without accidentally forcing revalidation.
- [ ] Tested query/locale/Accept/encoding variants to ensure no mixing.
- [ ] Tested two users/tenants A/B repeatedly with zero leaks of data or private links.
- [ ] Verified response headers at origin, proxy, and CDN where authorized.
- [ ] HIT/MISS/BYPASS interpreted per tier and provider rather than inferred from a single header.
- [ ] TTLs and stale policies align with freshness needs, backed by purge/invalidation plans.
- [ ] Immutable assets use versioned/hashed URLs; mutable resources have update strategies.
- [ ] Errors 404, 429, 503, and redirects carry explicit cache policies without bad caching.
- [ ] Audited host/forwarded headers, cache poisoning, deception, and URL normalization.
- [ ] NGINX/CDN configs tested upon deployment, not only Spring code reviews.
- [ ] Metrics track hit ratio, revalidation, origin QPS, DB load, latency, egress, and stale serving.
- [ ] Rollouts have canaries, config rollbacks, and purges or versioned keys when rules change.
- [ ] Test results archived with status/headers/body markers, scope, and timestamps.

## 33. Core Takeaways

**CDNs and reverse proxies optimize REST APIs by reusing eligible responses, yet stay safe only when cache keys, access control, and freshness policies are accurate.** `Cache-Control` defines storage rules, `ETag`/`Last-Modified` support revalidation, `Vary` declares which request headers influence representations, and `Age` plus vendor headers help diagnose cache behavior.

Most importantly, **verify headers and bodies on the actual HTTP path**: requests traversing browsers, CDNs, reverse proxies, security filters, and Spring origins behave differently across tiers. A HIT status never proves data accuracy; a `public` controller annotation never proves CDN caching; an unchanged ETag never proves unchanged representations.

Start with **genuinely public** resources, defensible TTLs and validators, test queries/locales/auth across every cache key, and observe latency, hit ratio, origin load, and post-update freshness. Expand caching only with proof that the system becomes **faster while staying accurate and leak-free**.
