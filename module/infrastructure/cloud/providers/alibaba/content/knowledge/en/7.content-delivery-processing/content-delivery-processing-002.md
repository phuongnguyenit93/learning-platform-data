# Designing Cache Keys, TTLs, and Cache Bypass Rules

> **Chapter:** Content Delivery and Processing  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** A Java/Spring Boot application running on Alibaba Cloud, storing content in OSS or serving APIs via ECS/SAE/ACK and load balancers. The system must deliver content quickly and absorb traffic spikes while protecting user data, serving accurate versions, and controlling costs.

## 1. Problem Statement and Learning Outcomes

Suppose an e-commerce platform serves three types of paths:

- `/assets/app.7f29c1.js`: a version-hashed JavaScript file that can be shared across all users.
- `/images/products/sku-001.jpg?width=400&format=webp`: a public product image with multiple variants.
- `/api/orders/123`: private order details belonging to a specific customer, requiring authentication and changing with business actions.

Applying the same cache policy to all three might make the first page load look fast, but it causes severe failures: static files fail to leverage edge caching, image variants return the wrong dimensions, or one customer's order data leaks into another customer's response.

Three design decisions are tightly coupled:

1. **Cache key:** Which requests should be treated as the same cache object?
2. **TTL (Time To Live):** How long is a copy considered fresh?
3. **Bypass cache:** Which requests/responses must go to the origin and never be reused from a shared cache?

After this lesson, you will be able to explain cache keys composed of hostname, path, and necessary parameters/variants; choose TTLs based on mutability and consistency requirements; build bypass rules for APIs involving identity, transactions, cookies, and sensitive data; apply `Cache-Control`/`ETag`; and test cache hit/miss behavior, stale data bugs, data leaks, and origin costs.

The target audience is Java developers and system designers using Alibaba Cloud CDN or an appropriate content delivery/edge caching layer. **Feature names, default behaviors, rule syntax, precedence order, min/max TTLs, pricing, and regional availability vary by product**—such as CDN, DCDN, or other edge solutions. Rule tables in this lesson are **design specifications** that must be mapped to actual product capabilities before deployment.

## 2. Where Does Caching Live Along the Request Path?

Multiple cache layers can coexist:

| Layer | Storage Location | Typical Data | Primary Control |
| --- | --- | --- | --- |
| Browser cache | User's browser | CSS, JS, images, downloaded files | HTTP headers + browser behavior |
| Edge/CDN cache | POPs near clients | Public content reused across many clients | CDN rules, cache key, TTL, origin policies |
| Reverse proxy/API gateway cache | In front of backends in VPC | Certain public APIs or conditional responses | Gateway/proxy configuration |
| Application cache | Inside Java processes or Redis/Tair | Catalogs, configs, computed data | Spring Cache and business code |
| Database/query cache | Data services or engines | Data pages/indexes/buffers | Database and access settings |

```mermaid
flowchart LR
    Client["Browser / mobile"] --> B["Browser cache"]
    B --> EDGE["Alibaba Cloud CDN / edge cache"]
    EDGE --> ORIGIN["Origin: OSS / ALB"]
    ORIGIN --> APP["Spring Boot"]
    APP --> DB[("RDS / Tair")]
    EDGE -. "HIT: return content from edge" .-> Client
    ORIGIN -. "MISS: fetch from origin" .-> EDGE
```

The diagram illustrates two common origin types: an OSS bucket for static files and an ALB endpoint for content from Spring Boot. The `OSS / ALB` path is an architectural choice and does not imply every request traverses both origins. If `/assets/*` routes to OSS while `/api/*` routes to ALB, the corresponding origin/routing rules must be supported by the product and tested.

**CDN caching differs from Spring Cache.** A CDN primarily reuses HTTP responses at the edge. Spring Cache (for example, a `@Cacheable` method) stores data inside the application or Tair/Redis; it does not automatically set HTTP `Cache-Control` response headers. An API using `@Cacheable` may still require `Cache-Control: private, no-store` for clients and the edge.

## 3. Cache Keys Define the Identity of a Cache Object

A **cache key** is the key a CDN uses to look up a stored response copy. A conceptual model is:

```text
cache_key =
    normalize(host)
  + normalize(path)
  + canonicalize(relevant_query_parameters)
  + selected_request_dimensions
```

Additional dimensions may include specific headers, cookies, image formats, device types, or variant policies supported by the edge product. **This is a design model, not the default formula of every Alibaba Cloud product.** Products differ in default handling of query strings, protocol/host, file extensions, or `Vary`. Always verify against the exact service in use.

The goal is to satisfy two properties:

- **Correctness:** Two requests that can return different content must never accidentally share the same key in a shared cache.
- **Efficiency:** Two requests that produce identical content should share a key when normalization is safe, reducing duplicate entries and raising cache hit ratios.

Examples:

| Request | Expected Content | Share Same Key? |
| --- | --- | --- |
| `/assets/app.7f29c1.js` from two users | Identical bytes of the build | Yes, provided other dimensions do not alter content |
| `/images/p1.jpg?width=200` and `?width=800` | Two different image sizes | No |
| `/images/p1.jpg?width=200&utm_source=a` and `?width=200&utm_source=b` | Same image if `utm_source` does not affect response | Possibly, after verification |
| `/api/orders/123` with user A's and user B's tokens | User-specific response by permission | Do not store in shared cache; bypass |
| `/api/products?locale=vi` and `?locale=en` | Different languages | No |
| `/api/products?page=1` and `?page=2` | Different data pages | No |

### 3.1. Hostname Must Be Considered

`static.example.com/logo.svg` and `staging-static.example.com/logo.svg` may point to different content sources despite having identical paths. Merging keys across hostnames when content differs can cause the CDN to serve files across environments. Most edge systems isolate domains/hosts by configuration; if you define custom normalization or rewrites, preserve environment boundaries.

Do not use spoofed HTTP `Host` headers or unverified origin host rewrite rules, as they can break routing and cache isolation.

### 3.2. Paths, Trailing Slashes, and Case Sensitivity

The following URLs are not necessarily equivalent:

```text
/img/logo.png
/img/Logo.png
/img/logo.png/
/img//logo.png
```

OSS object keys are strictly case- and slash-sensitive; application backends can also treat paths differently. Only normalize case, slashes, or URL encoding after confirming the origin returns identical content. If the edge normalizes differently from the origin, attackers can exploit **cache key confusion** to fetch unintended content or cause cache poisoning.

### 3.3. URL Encoding, Parameter Order, and Duplicate Values

Three URLs:

```text
/images/p1.jpg?width=400&format=webp
/images/p1.jpg?format=webp&width=400
/images/p1.jpg?width=400&width=800
```

The first two URLs may yield the same image if both parameters are independent and handled identically by the origin. The last URL repeats the `width` parameter: frameworks/backends may pick the first, last, or a list depending on code. **Do not automatically merge or drop duplicate parameters** at the edge if the origin handles them differently.

Proper canonicalization requires a contract between edge and origin: parameter ordering, decoding rules, casing, default values, width bounds, and duplicate-parameter handling. When uncertain, preserve the raw query or bypass unusual cases to avoid returning wrong content.

## 4. Query Strings: Include, Ignore, or Whitelist?

Query strings are a common source of cache fragmentation. An image tagged with `?utm_campaign=...`, `?fbclid=...`, or changing tracking parameters can generate thousands of keys for identical image bytes.

Three approaches:

| Policy | Example | When Appropriate | Risk |
| --- | --- | --- | --- |
| Keep all query parameters in key | `?width=400&utm=x` | Origin genuinely depends on all query parameters | Many redundant keys, lower hit ratio |
| Ignore all query parameters in key | `?width=400` and `?width=800` merged | Only when query parameters never change content or authorization | Wrong variants, cache poisoning |
| Allowlist specific parameters only | `width`, `format`, `locale` | Clear contract on which parameters affect content | Omitting a meaningful parameter returns wrong data |

**Product image design example:**

```text
Source URL: /images/p1.jpg?format=webp&width=400&utm_source=ads
Meaning:
  format      -> determines image format
  width       -> determines image width
  utm_source  -> analytics only

Proposed cache key:
  host + path + normalized(format, width)

Conditions:
  width belongs to supported size set
  format belongs to allowed formats
  origin does not alter content based on utm_source
  request has no private data or auth
```

If the edge provides *ignore query parameters* or *query parameter whitelist* features, verify whether the setting affects **only the cache key** or also **the URL forwarded to the origin**. Stripping a parameter from the key while still forwarding it to the origin is safe only if that parameter does not change the response.

**Beware of URL-signing parameters:** `signature`, `expires`, temporary tokens, and user IDs may enforce authorization. Never strip them from the cache key and serve a shared cached response unless authentication executes **before the cache hit** via a supported, verified mechanism. The safe default is to bypass private content and use dedicated edge authentication policies as designed.

## 5. Headers and Cookies That Can Change Responses

Not all variants live in the query string. An origin may return:

- Vietnamese or English content based on `Accept-Language`.
- Different HTML based on an A/B testing cookie.
- WebP/AVIF images based on client capabilities inferred from headers.
- Personalized responses based on `Authorization` or session cookies.
- Different CORS headers based on the request's `Origin`.

If a shared cache fails to distinguish required variants, returned data or headers can be wrong.

### 5.1. Role of `Vary`

The `Vary` header declares which request fields influence the response representation, for example:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Language
```

A cache honoring `Vary` must select the matching variant on reuse. **Do not assume a specific CDN automatically supports every `Vary` value or keys on headers as expected.** Check actual product behavior, header-based cache key features, and rule precedence. `Vary: *` signals that a shared cache must not reuse the response under normal caching rules.

Internationalized product example:

| Request | Response | Cache Requirement |
| --- | --- | --- |
| `Accept-Language: vi` | Vietnamese content | Separate `vi` variant |
| `Accept-Language: en` | English content | Separate `en` variant |
| `Accept-Language: vi-VN,vi;q=0.9,en;q=0.5` | Possibly still Vietnamese | Normalize to supported app locale if origin logic matches |

Putting the entire raw `Accept-Language` string into the key can explode into countless variants due to header length and ordering differences. It is usually better for applications to use **explicit locales in the path or query**, such as `/vi/products` and `/en/products`, and key the CDN on that locale.

### 5.2. Cookies: Not All Cookies Are Equal

Analytics cookies do not necessarily change content, whereas session cookies can determine identity. Stripping **all** cookies from the cache key and caching private responses creates data leakage risks; including all cookies in the cache key fragments the cache and lowers the hit ratio.

For **personalized HTML/JSON**, choose the default: **bypass the shared cache**. Only cache multiple cookie-based variants when you have a clear, controlled architecture for privacy, invalidation, and supported edge features. For public content carrying analytics cookies, you can strip or normalize cookies that do not affect the response after verifying origin code.

### 5.3. `Authorization` and `Set-Cookie`

Under a safe approach:

- Requests carrying `Authorization` should normally pass through to the origin/authorization layer unless a strictly designed and verified edge-auth and cache setup is in place.
- Responses containing `Set-Cookie` should generally not be stored in a shared cache, as they risk issuing one user's session cookie to another user.
- `Cache-Control: private` restricts reuse to a **private cache**, forbidding shared caches from storing per HTTP semantics; `no-store` instructs caches not to store the response at all.
- For especially sensitive data, send `Cache-Control: no-store` and configure corresponding CDN bypass/no-cache rules to avoid single-layer reliance.

Note: not every Cookie or Authorization header carries the same semantics across every system; implementation rules must align with product features and policies. For business applications, favor conservative decisions until data is proven safe to share.

## 6. TTL: When Does a Copy Become Stale?

In a CDN, TTL is the interval during which a cached object remains **fresh** before needing a refresh/revalidation per policy. TTL is not a guaranteed memory eviction timestamp; stale copies may be retained or served depending on service mechanisms and conditions.

Factors to weigh:

1. **Change frequency:** versioned images rarely change; product prices may change hourly.
2. **Staleness tolerance:** a public avatar delayed by a few minutes may be acceptable; inventory or transactions usually require fresher data.
3. **Origin cost:** short TTLs cause more MISSes, increasing requests to OSS/ALB/Java/RDS.
4. **Popularity:** rarely accessed content may never be reused even with a long TTL.
5. **Purge and versioning mechanisms:** immutable files can keep long TTLs because URLs change whenever content changes.
6. **Invalidation capability:** if immediate cache removal is required, design a purge process and verify propagation latency.
7. **CDN support level:** precedence among CDN rules, origin response headers, default TTLs, and negative caching must be verified.

### 6.1. Common HTTP Cache Directives

| Header/Directive | General Meaning | Notes |
| --- | --- | --- |
| `Cache-Control: public` | Response may be stored in shared caches if other conditions allow | Do not use by default for per-user data |
| `max-age=60` | Response stays fresh for 60 seconds per HTTP caching | Applies to caches without a more specific directive |
| `s-maxage=300` | Freshness for shared caches per HTTP caching | Can differ from browser `max-age` |
| `private` | Only private caches may store per HTTP semantics | Sensitive data often also needs `no-store` |
| `no-store` | Do not store request/response per cache semantics | Preferred for personal info, tokens, orders |
| `no-cache` | May store, but must revalidate before reuse | **Does not mean** "do not store" |
| `must-revalidate` | Once stale, must revalidate before use per directive semantics | Does not guarantee failover when origin errors |
| `immutable` | Hints resource will not change during its fresh lifetime | Use for fingerprinted URLs |
| `ETag` / `Last-Modified` | Validators for conditional requests | Enables `304 Not Modified` when content is unchanged |

Example of a fingerprinted static asset response:

```http
HTTP/1.1 200 OK
Content-Type: application/javascript
Cache-Control: public, max-age=31536000, immutable
ETag: "build-7f29c1"
```

A one-year TTL is only valid when the URL changes with content bytes: `app.7f29c1.js` must become a different URL like `app.81d3f9.js` when the file changes. If a fixed path `/assets/app.js` is used and replaced in place at the origin, a long TTL can leave clients loading the stale version.

### 6.2. Browser and Edge TTLs Can Differ

Example public catalog response:

```http
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v18"
```

Under standard HTTP semantics, the browser treats the response as fresh for 60 seconds, while a shared cache treats it as fresh for 300 seconds. In practice, a CDN may apply **cache TTL overrides** or specific constraints. Check whether the edge honors origin headers or prioritizes configured rules, and inspect headers actually returned to clients.

### 6.3. Suggested TTLs by Content Type

| Content | Starting TTL to Consider | Safe for Shared Cache? | Update Mechanism |
| --- | --- | --- | --- |
| Hashed JS/CSS filenames | Long, e.g., 1 year | Yes | Change URL per build |
| Public product images with object key/version | Long, e.g., 1 day to several months | Yes | Versioned key or purge |
| Unversioned product images | Medium, e.g., a few hours | Yes if no private data | Purge after update |
| Infrequently changing public catalog | Short/medium, e.g., 60–300 seconds | Yes if identical for everyone | Revalidation/purge |
| Frequently changing public prices/inventory | Very short or bypass per SLA | Only if staleness is explicitly acceptable | Short TTL + verification |
| Login, cart, order pages | No shared cache | No | `private, no-store` and bypass |
| Payment, token, OTP APIs | Do not store | No | `no-store` and bypass |
| SSE/WebSocket/real-time transactions | Bypass | No under standard HTTP response caching | Forward directly to runtime |

The TTLs in this table are **not official Alibaba Cloud recommendations**. They are starting assumptions for lab measurement. Production choices must reflect SLAs, data characteristics, budgets, and real purge/refresh capabilities.

### 6.4. Validators and 304

When a cached response loses freshness, the cache or client may send:

```http
GET /api/public/catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v18"
```

If the origin determines the content has not changed, it can reply:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v18"
Cache-Control: public, max-age=60, s-maxage=300
```

`304` avoids transferring the body, but querying the origin still incurs request cost and latency. To reduce origin queries too, choose appropriate TTLs, use immutable files where suitable, and monitor hit ratios. `ETag` is only effective if the validator accurately reflects the representation version; for image variants or locale-dependent data, ensure each variant validates independently.

## 7. Designing Cache Bypass Rules

**Bypass** is the decision not to use shared cache copies for a request or response flow. A complete definition has two parts: **do not read from the edge cache** and **do not write the response into the edge cache**. Some products distinguish lookup bypass, status/header-based no-cache, or pass-through; confirm both directions.

### 7.1. Paths That Usually Must Bypass

| Request/Response Group | Examples | Why |
| --- | --- | --- |
| Login, logout, token refresh | `/auth/login`, `/auth/refresh` | Response tied to session/credentials |
| Personal information | `/api/me`, `/api/orders/*` | Private data depending on Authorization |
| Cart, checkout/payments | `/api/cart`, `/api/payments` | Transactional correctness and sensitive data |
| State-mutating APIs | `POST/PUT/PATCH/DELETE` | HTTP mutations must not be served from GET cache |
| Admin and configuration | `/admin/*`, `/internal/*` | Risk of data exposure or session mismatch |
| Callbacks/webhooks | `/webhooks/*` | Signatures/request bodies and side effects must reach origin |
| Streaming/real-time | `/events`, `/ws/*` | Long-lived streams or protocols outside normal caching |
| Responses with `Set-Cookie` | Session-setting responses | Risk of storing/issuing cookies to wrong users |
| Content carrying tokens/OTPs | URL or body containing credentials | Unsuitable for shared cache |

Enforce both **edge storage-prevention rules** and **origin HTTP headers**. Never rely solely on a single path regex: new APIs may be added later, or a previously public endpoint might start returning cookie-personalized data.

### 7.2. HTTP Method Is Not the Only Factor

CDNs typically focus on caching `GET`/`HEAD` requests by feature design. That does not make every `GET` safe: `GET /api/me` is still user-specific. Conversely, some applications use POST to retrieve data with different caching requirements; this lesson adopts **default bypass for all non-GET/HEAD requests** unless there is an explicit design and verified edge product support.

### 7.3. Precedence Rules

A **recommended logical order** matrix for policies:

1. If the request or response contains personal/sensitive data → bypass/no-store.
2. If the URL/method belongs to mutations or private APIs → bypass.
3. If the object has a versioned, public URL → cache long.
4. If a public response varies by query/header → cache with a key covering the proper variants.
5. If a public response changes continuously → short TTL or bypass.
6. For unclassified URLs → default to bypass or short TTL; measure and approve before extending.

**This is a logical design order**, not a claim that Alibaba Cloud evaluates rules in this exact numbering. Inside the console, match order, priority, rule inheritance, and policy conflicts depend on the product. Always test with a request matching multiple rules.

```mermaid
flowchart TD
    R["HTTP request"] --> S{"Private data / auth / session cookie?"}
    S -->|Yes| B["BYPASS: no read/write shared cache"]
    S -->|No| M{"GET/HEAD and public resource?"}
    M -->|No| B
    M -->|Yes| V{"Versioned, immutable URL?"}
    V -->|Yes| LONG["Cache long + versioned key"]
    V -->|No| K{"Variants properly defined?"}
    K -->|No| B
    K -->|Yes| T["Cache TTL per freshness SLA"]
    LONG --> OBS["Test correctness, HIT, cost"]
    T --> OBS
    B --> OBS
```

## 8. Sample Policy for Spring Boot + OSS on Alibaba Cloud

Suppose `shop.example.com` is fronted by a content delivery layer. The solution's origins are:

- A private OSS bucket storing `/assets/*`, `/images/products/*` (accessed via appropriate origin access; no need to make the bucket public just for CDN reads).
- An ALB forwarding to Spring Boot `order-service` for `/api/*`, `/auth/*`, and `/admin/*`.
- Spring Boot reads RDS for orders and accesses OSS via an appropriately scoped RAM role.

Cache specification table:

| Pattern | Content Type | Cache Key | TTL / Directive | Bypass |
| --- | --- | --- | --- | --- |
| `/assets/*.{hash}.js`, `*.css` | Immutable public | Host + path | Long, e.g., 1 year | No |
| `/images/products/*` | Public with variants | Host + path + `width` + `format` | Per object lifecycle | No, when unauthenticated |
| `/api/public/catalog` | Public API | Host + path + `locale` + `page` | E.g., 300s shared | No if response is identical |
| `/api/public/prices` | Public pricing | Host + path + business params | Very short or bypass | Per business requirements |
| `/api/me` | Personal data | No shared cache | `private, no-store` | Yes |
| `/api/orders/*` | Orders | No shared cache | `private, no-store` | Yes |
| `/auth/*`, `/admin/*` | Auth/admin | No shared cache | `no-store` | Yes |
| `/webhooks/*` | Callbacks | No shared cache | `no-store` | Yes |
| `/events`, `/ws/*` | Streaming | Normal response cache not applicable | Do not cache | Yes |

**Two caveats:** (a) the expression `*.{hash}.js` is only pattern notation, not official Alibaba Cloud glob syntax; (b) if any `/images/products/*` resource returns different content per token/user/cookie, it must be redesigned as private or protected by edge-level access control rather than using this public policy.

### 8.1. Public and Private Request Sequence Diagram

```mermaid
sequenceDiagram
    actor Client
    participant Edge as CDN/Edge
    participant OSS as OSS Origin
    participant APP as Spring Boot via ALB
    Client->>Edge: GET /assets/app.7f29c1.js
    alt Edge has fresh copy
        Edge-->>Client: 200 from cache (HIT)
    else Missing/expired
        Edge->>OSS: GET object
        OSS-->>Edge: Body + HTTP cache headers
        Edge-->>Client: 200 and store if policy allows
    end
    Client->>Edge: GET /api/orders/123 + Authorization
    Edge->>APP: Bypass cache, forward request
    APP->>APP: Authenticate and check order ownership
    APP-->>Edge: 200 private/no-store or 403
    Edge-->>Client: Response not stored in shared cache
```

Separating public and private traffic via edge routing/origin policies simplifies verification. For OSS, protect the origin, verify CDN read access via supported mechanisms, and prevent clients from bypassing to the origin when access restrictions apply.

## 9. Implementing HTTP Cache Headers in Spring Boot

The backend must explicitly express data semantics even if the CDN defines its own rules. Setting `Cache-Control` at the origin communicates application intent to browsers, proxies, and delivery systems.

### 9.1. Public Catalog with Distinct Browser and Shared Cache TTLs

Spring Web example with Spring Boot (with corresponding Java imports provided):

```java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/public")
class PublicCatalogController {

    private final CatalogService catalogService;

    PublicCatalogController(CatalogService catalogService) {
        this.catalogService = catalogService;
    }

    @GetMapping("/catalog")
    ResponseEntity<CatalogResponse> catalog(
            @RequestParam(defaultValue = "vi") String locale,
            @RequestParam(defaultValue = "1") int page) {

        CatalogResponse result = catalogService.findPage(locale, page);

        return ResponseEntity.ok()
                .header(HttpHeaders.CACHE_CONTROL,
                        "public, max-age=60, s-maxage=300")
                .contentType(MediaType.APPLICATION_JSON)
                .body(result);
    }
}
```

`CatalogService` and `CatalogResponse` are business types to define in your project; this example demonstrates **how to emit HTTP headers**. Before applying a cache policy to this controller, ensure the response truly **does not vary by user**, that `locale` and `page` inputs are validated, and that the CDN cache key includes all parameters affecting the content.

If the catalog must reflect instant promotions or inventory changes, a 300-second TTL may be unsuitable; measure maximum acceptable staleness and tune TTL or bypass per endpoint.

### 9.2. Private Orders Must Use `no-store`

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderResponse> get(@PathVariable String id) {
        OrderResponse order = orderService.readForCurrentUser(id);
        return ResponseEntity.ok()
                .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
                .body(order);
    }
}
```

`OrderService#readForCurrentUser` must authenticate identity and verify order ownership; `OrderService` and `OrderResponse` are illustrative types. `private, no-store` only governs cache policy—it is **not an authorization mechanism**. At the edge, configure bypass for `/api/orders/*` and verify responses are never stored even across repeated GET requests.

### 9.3. Immutable Files and ETag

If Spring Boot serves version-named static assets, it can emit:

```http
Cache-Control: public, max-age=31536000, immutable
ETag: "asset-hash"
```

For objects in OSS, set corresponding HTTP metadata upon upload or at the origin/CDN via supported mechanisms. Never attach `immutable` to paths that may be overwritten without changing the URL. Ensure `Content-Type`, `Content-Encoding`, and `Vary` are accurate when compressed/format variants exist; avoid storing secrets/tokens in object metadata.

## 10. CDN Configuration vs. Origin HTTP Headers: Who Decides the TTL?

Multiple configuration sources affect the same response:

- CDN rules by domain, directory/file extension, path, or request type.
- `Cache-Control`, `Expires`, `ETag`, and `Last-Modified` returned by OSS/ALB/Spring Boot.
- CDN cache overrides, bypass rules, cache key/parameter normalization, and status code TTLs.
- HTTP request headers such as `Cache-Control: no-cache` from clients (handled per CDN and policy).
- Browser cache control after the edge returns the response.

**Final precedence rules depend on the Alibaba Cloud product and configuration.** A CDN might honor origin headers in one mode and override them in another. Do not assume updating `Cache-Control` in Spring Boot will take effect at the edge if a CDN rule forces a different TTL.

A sample configuration workflow:

1. Classify URLs as public immutable / public variable / private.
2. Decide which response headers the origin will emit.
3. Configure cache keys for the **exact variants**.
4. Define bypass rules with appropriate priority for private APIs.
5. Define TTLs for the remaining public groups.
6. Verify how the service handles `Vary`, `Set-Cookie`, `Authorization`, query strings, and status codes.
7. Test requests directly at both the edge and origin; compare evidence to spot conflicts.
8. Version your rules and keep a rollback path if wrong data is served.

## 11. Cache Poisoning, Cache Deception, and Data Leakage

### 11.1. Cache Poisoning Due to Incomplete Keys

Suppose an origin uses `X-Theme: dark` to return a different CSS file, while the CDN cache key only includes host and path. If client A causes the origin to return the `dark` version and the CDN stores it under the shared key, client B can mistakenly receive that CSS.

More severely, if a query parameter or header excluded from the key is reflected unescaped into an HTML response by the origin, an attacker can poison the cached copy so subsequent users receive malicious content.

**Mitigations:** include every dimension that alters representation in the cache key, restrict variants, validate inputs, escape outputs, distrust arbitrary client-supplied headers, and test caching behavior across requests with differing inputs.

### 11.2. Web Cache Deception

An application might serve personal data at a URL resembling a static file, for example:

```text
/api/me/avatar.css
/account/statement.pdf
```

If a CDN has a rule "publicly cache all `*.css` or `*.pdf`", private data may be stored erroneously. **Never rely solely on file extensions** to classify content as public; verify route, authentication, response headers, and content type.

### 11.3. Signed URLs and Cache Keys

OSS or upload/download workflows may use time-limited signed URLs. Two requests with different signatures pointing to the same object create distinct cache keys, lowering the hit ratio. However, **stripping the signature from the cache key** without enforcing access checks before a cache hit can turn a private document into a public resource.

Safe default patterns:

- Private downloads: bypass shared cache and verify permissions in the API or via a supported edge authentication mechanism.
- Public resources with version/hash URLs: use stable cache keys without embedding credentials in URLs.
- If signed content must be cached, the architecture must prove that every request is authenticated at a layer **not bypassed by the cache**, and that the served content is valid for each principal.

### 11.4. Cross-Origin and CORS

If the edge caches `Access-Control-Allow-Origin` dynamically generated by the origin from the `Origin` header, ensure the cache separates variants or uses origin-independent CORS responses per allowed design. A mismatched CORS response can cause browsers to block requests or expose wrong policies. CORS does not protect resources against non-browser requests and does not replace authorization.

### 11.5. Shared Cache Security Checklist

- [ ] Include only public data in shared-cacheable groups.
- [ ] Bypass all per-user, payment, token, and admin APIs.
- [ ] Enforce policies for `Authorization`, `Cookie`, `Set-Cookie`, and `Cache-Control: private/no-store`.
- [ ] Never omit parameters/headers from the cache key if they alter content or permissions.
- [ ] Never use `*` extension rules to cache private APIs.
- [ ] Constrain image/query inputs to prevent variant explosions.
- [ ] Never disable permission checks on signed URLs just to raise the hit ratio.
- [ ] Test rules and origin headers using multiple distinct principals.
- [ ] Enable HTTPS, protect origins, apply least-privilege RAM permissions, and monitor config changes.

## 12. Cache Hit, Miss, Stale, and Invalidation

A request passing through the edge falls into one of these states:

| Logical State | What Happens | What to Observe |
| --- | --- | --- |
| **MISS** | No matching copy exists; must fetch from origin | Origin latency, request count |
| **HIT** | Copy is fresh, key matches, edge serves it | Speed, hit ratio |
| **STALE/EXPIRED** | Copy is no longer fresh; handled per revalidation/refresh policy | Behavior and stale-serving capability |
| **BYPASS** | Request/response is not cached per rule | Path to origin, correctness |
| **PURGE/INVALIDATION** | Cached object is deleted/marked for refresh per service capability | Propagation delay, subsequent MISSes |
| **PREFETCH/PREHEAT** | Proactively warms specific objects if supported by service | Origin load, bandwidth, and limits |

Not all products emit literal `HIT`/`MISS` strings in HTTP headers; status may appear in response headers, console metrics, real-time logs, or analytics. HTTP `Age` can indicate copy age when provided, but do not assume an unverified header always exists.

### 12.1. Purging Does Not Replace Versioning

Even if you replace `/assets/app.js` and purge the CDN cache, browsers or proxies may still hold the old copy depending on `Cache-Control` and timing. For JS/CSS, putting a **hash in the URL** is a stronger strategy:

```text
/assets/app.7f29c1.js    -> old version
/assets/app.81d3f9.js    -> new version
```

The HTML entrypoint usually gets a short TTL or revalidation so it points clients to the new versioned file, while hashed assets can be cached long-term. Retain old files long enough for cached HTML pages to continue loading their dependencies.

### 12.2. Invalidating a Public Catalog

When updating product prices or descriptions:

1. Commit the database transaction.
2. Identify affected URLs and query variants.
3. Trigger purge/invalidation via API or Console if supported.
4. Monitor propagation time and subsequent cache MISSes.
5. Ensure stale display window remains acceptable even if purge is delayed.
6. If strong per-request consistency is required, bypass cache or read directly from origin per design.

Do not assume purging a base URL automatically clears all query, header, or custom cache-key variants; verify the service's invalidation behavior.

## 13. Negative Caching and Error Scenarios

A CDN may be configured to cache status codes such as `404`, redirects, or other responses depending on features. This reduces origin load for non-existent paths, but can prolong errors after a resource is created.

Example:

- A client requests `/images/products/new-sku.jpg` before upload finishes → receives 404.
- If 404 is cached for 10 minutes, a successful upload immediately afterward may still not appear to clients right away.
- If 500/503 responses are cached too long, a transient Java error can be amplified into an extended outage.

**Guidance:** configure error TTLs specifically by response type and business tolerance. Avoid caching identity-bound 401/403 responses in a shared cache, especially when users/roles can change. Inspect HTTP status rules, origin response headers, and rule precedence on your specific Alibaba Cloud CDN setup.

HTTP mechanisms like `stale-while-revalidate` and `stale-if-error` govern serving stale data; verify CDN support and behavior rather than assuming they can be enabled for every URL. For pricing, inventory, or transactions, serving stale responses during origin errors may be unacceptable from a business perspective.

## 14. Measuring Cache Effectiveness and Cost

Never boost hit ratios by caching private data or serving incorrect content. Measure both **performance and correctness**.

### 14.1. Core Metrics

- **Request hit ratio** = requests served from cache / total eligible requests in the measurement sample. Clarify the denominator and how the product classifies requests.
- **Byte hit ratio** = bytes served from cache / total bytes served in the sample.
- **Origin request rate** = requests reaching OSS/ALB/Java, measuring real backend load.
- **Origin bandwidth / egress** = bytes transferred from origin to edge, affecting costs.
- **Latency p50/p95/p99** = user-experienced latency across HIT, MISS, and bypass.
- **4xx/5xx rate** = errors grouped by endpoint and cache status.
- **Cache key cardinality** = number of variants/keys generated from a single logical resource; abnormal growth signals cache fragmentation.

**Numerical example:** Out of 10,000 public image requests, 8,000 HIT and 2,000 MISS: request hit ratio = 80% if all count in the denominator. This does not mean exactly 80% cost savings, because CDN fees, byte transfer, request sizes, and origin pricing follow different models.

### 14.2. Costs to Account For

| Cost Source | Relationship with Cache |
| --- | --- |
| CDN outbound traffic | HITs still consume edge-to-client bandwidth and can incur fees |
| CDN requests/features | Request counts and specialized features may generate charges |
| OSS origin traffic/requests | MISSes and revalidations increase requests/traffic to OSS |
| ALB/ECS/SAE/ACK | MISSes and bypasses increase backend load |
| RDS/Tair | Uncached public APIs can increase downstream queries |
| Logs/analytics | Detailed logging, retention duration, and volume incur costs |
| Purge/prefetch | May have quotas or separate pricing models; generates origin load |

Verify pricing tables and billing models for the **exact product/Region/plan** at deployment time. A CDN with a high hit ratio can still cost more than expected if outbound Internet traffic and log retention are large.

### 14.3. Optimization Goal Matrix

| Goal | Action | Caution |
| --- | --- | --- |
| Reduce origin load | Cache public immutable assets and safe public APIs | Never cache private responses |
| Reduce staleness | Short TTL, versioning, proper invalidation | Increases MISSes; balance load |
| Reduce key count | Whitelist meaningful queries, normalize variants | Never omit parameters that alter the response |
| Reduce latency | Edge HITs, compression, image size optimization | Caching cannot fix authentication bottlenecks |
| Reduce cost | Measure byte hit ratio and origin egress; avoid excess variants | CDN itself has distinct charges |
| Improve security | Bypass auth, Set-Cookie, admin; test across principals | Never chase HITs by relaxing permissions |

## 15. Lab: Designing and Testing a Cache Policy

### 15.1. Test Environment

Prepare **a dedicated lab environment** with an authorized domain, an appropriate Alibaba Cloud content delivery layer, and two origins (OSS for public files and Spring Boot behind ALB for APIs) or an equivalent simplified setup. Enable budget/cost alerts, minimal necessary logging, and a scoped RAM identity for configuration.

Sample paths:

```text
/assets/app.a1b2c3.js
/images/products/p1.jpg
/api/public/catalog?locale=vi&page=1
/api/public/catalog?locale=en&page=1
/api/orders/1001
/auth/login
```

Use test accounts A and B with distinct dummy orders. Never use real customer data to test cache leakage.

### 15.2. Test Policy Setup

| Desired Rule | Design Details |
| --- | --- |
| `/assets/*` | Long public cache, hashed URLs, cookie-independent |
| `/images/products/*` | Cache by `width` and `format`; exclude `utm_*` from key if unused by origin |
| `/api/public/catalog` | Public cache by `locale` and `page`, TTL ~60–300s for testing |
| `/api/orders/*` | Bypass shared cache; origin returns `private, no-store` |
| `/auth/*` | Bypass; origin returns `no-store` |
| Unclassified paths | Bypass initially to verify behavior |

When multiple rules in the Console can overlap, verify explicitly which rule wins. **Test objectives matter more than rule names**: do not force-fit menus or settings from another CDN version.

### 15.3. Client-Side Test Commands

```bash
# Inspect headers for a public asset. Replace hostname with your actual lab domain.
curl -sSI https://cdn.example.com/assets/app.a1b2c3.js

# Call twice to compare HIT/MISS/cache age via available headers/logs.
curl -sS -D - -o /dev/null https://cdn.example.com/images/products/p1.jpg?width=400

# Verify variants used in the cache key.
curl -sS -D - -o /dev/null 'https://cdn.example.com/images/products/p1.jpg?width=800'
curl -sS -D - -o /dev/null 'https://cdn.example.com/images/products/p1.jpg?width=400&utm_source=test'

# Public catalog by locale
curl -sS -D - 'https://cdn.example.com/api/public/catalog?locale=vi&page=1'
curl -sS -D - 'https://cdn.example.com/api/public/catalog?locale=en&page=1'
```

`curl -I` sends a HEAD request; some edges/origins handle HEAD differently from GET. Use `-D - -o /dev/null` with GET to view headers without printing the body, then compare **body hash/Content-Type/Content-Length** when verifying variants to ensure wrong content is not served. Do not assume an `X-Cache` header always exists; use the product's official logs/analytics if no header is emitted.

### 15.4. Privacy Test with Two Principals

Use **valid dummy lab tokens**, and do not print tokens into logs or screenshots:

1. Principal A calls `GET /api/orders/1001`, receiving A's order details.
2. Principal B calls the same URL with B's credentials; must be denied or receive only B's authorized response.
3. Repeat via the same CDN POP if possible; confirm A's response is never reused for B.
4. Check `Cache-Control: private, no-store` and edge bypass/log status.
5. Revoke a lab token/permission and retry to prove no cached copy bypasses authorization.
6. Test `GET /api/me` or admin pages and confirm `private/no-store` behavior.

**Mandatory outcome:** no private response ever enters the shared cache. Seeing only 200/403 status codes without inspecting body contents and cache status is insufficient evidence.

### 15.5. TTL and Invalidation Test

1. Create a versioned public file, request it several times, and observe hit/miss behavior.
2. Create a mock public catalog with a body version field like `catalogVersion: 1`.
3. Update the origin to version 2 and record the timestamp.
4. Observe responses while TTL is fresh and after TTL expires.
5. Execute supported purge/invalidation and measure when the edge begins returning version 2.
6. Test caching from at least two locations/networks if possible; note that different POPs and resolvers may diverge in timing.
7. For hashed files, publish a new URL instead of overwriting, proving the new build loads without purging the old URL.

### 15.6. Acceptance Matrix

| Test | Expected Behavior |
| --- | --- |
| Asset at same URL, unchanged bytes | Cache hit after warm-up when policy permits |
| Two images `width=400` and `width=800` | Distinct responses, no key collision |
| Tracking parameter not affecting image | Can share key if origin confirms independence |
| `locale=vi` and `locale=en` | Never serves wrong language |
| Tokens A and B for private order | Never shares response |
| POST/PUT/DELETE | Forwarded to origin per design, never served from GET cache |
| `Set-Cookie`/`no-store` responses | Never stored for shared reuse |
| TTL expiration | Revalidation or fresh fetch per policy |
| Purge | New data appears after verified invalidation propagation |
| Status 404 and 5xx | Not retained unexpectedly longer than required |
| Increased origin load under simulated traffic | Logs/metrics clearly explain HIT/MISS and request rates |
| Policy change followed by rollback | Before/after configs retained and functionality verified |

## 16. Diagnosing Cache Bugs in Practice

| Symptom | Common Cause | Investigation Path |
| --- | --- | --- |
| Every request is MISS | TTL = 0, bypass rule, high-cardinality query/cookies, `no-store` origin header | Inspect effective policy, key, HTTP headers, and edge logs |
| Image returns wrong size | Key drops `width`/`format` or origin normalization mismatch | Compare key logic, response bytes, and queries |
| Public API returns wrong language | `locale` omitted or `Vary` variants ignored | Check both cache key and origin behavior |
| User B sees User A's data | Private endpoint cached or key ignores identity | Stop serving immediately, bypass/purge, trigger security incident response |
| Object updated but client sees old | Long TTL, browser cache, edge cache, unchanged version URL | Compare origin, edge, browser, and `Age`/headers |
| Purge does not refresh everything | Query/host variants or un-invalidated POPs | Check purge scope and logs for each variant URL |
| 404 cached after upload | Negative caching / error TTL | Check status-code rules, purge the specific object |
| Origin sends `Cache-Control: no-store` yet edge HITs | CDN rule override, stale cache, or modified headers | Check effective rules, purge, and response headers at edge |
| Hit ratio drops during marketing campaign | Tracking query included in key | Whitelist meaningful parameters after checking origin |
| CDN is fast yet RDS is overloaded | Public API bypassed or uncacheable by design | Analyze routes/endpoints, queries, and origin metrics |
| Product prices appear delayed | TTL longer than data SLA | Lower TTL, version/invalidate, or bypass |
| HTTP 403 from OSS origin | RAM/bucket policy, origin auth, signed URL, or endpoint | Check request ID and origin read permissions; never open bucket indiscriminately |
| CORS error on one domain only | `Origin`/`Vary` cached under wrong variant | Check CORS rules and cache key |

### 16.1. Layer-by-Layer Tracing

When incorrect content is returned, check sequentially:

1. Actual request: **URL, method, Host, query, request headers**, login state.
2. Applied cache rule: domain/path, priority, bypass, TTL, cache key.
3. Edge response: HTTP status, headers, cache age/hit metadata per supported features.
4. Origin response: same URL/headers called directly over a permitted channel, body hash/ETag/Cache-Control.
5. Java backend: request logs and trace IDs confirming whether the origin received the request.
6. OSS/RDS: object version, fresh data, permissions, region/endpoint.
7. Browser/client: DNS, local cache, HTTP keep-alive, and header handling.
8. After fixing: purge affected objects, retest two principals/variants, inspect metrics, and record evidence.

**Security:** when cache-based data leakage is suspected, prioritize halting cache serving for the affected URL group and follow your organization's incident response process before optimizing HIT rates.

## 17. Change Management, IaC, and Operations

A system with multiple development teams must make cache policies reviewable configuration. Items to manage:

- **Rule owner** and backend team owning each path.
- **Data catalog:** public, public with variants, private, sensitive, streaming.
- **Cache key contract:** hostname, path, query allowlist, header/cookie, and normalization rules.
- **Justified TTLs:** freshness SLA, update frequency, purge/rollout plan.
- **Tested bypasses:** authorization, Set-Cookie, private/no-store, new endpoints.
- **Environment parity:** staging and production share verified rules with rollback versions.
- **Observability:** hit ratio, origin requests, latency, 4xx/5xx, costs, and alerts.
- **Least privilege:** minimal RAM roles/users for editing CDN/OSS/origins and pipelines; never use root account credentials in CI.
- **Origin protection:** ensure private origins cannot be accessed directly outside policy; appropriate SSL/TLS and ACLs.
- **Lab cleanup:** remove test endpoints/CDN domains, log volume, bandwidth, and unused rules.

When writing Terraform or calling Alibaba Cloud CDN APIs, consult the current schema/feature set for the exact product; never copy attribute names from other providers' docs. For production changes, test on staging, assess rule scope (single hostname vs. multiple domains), roll out systematically, monitor, and maintain a restoration path.

### 17.1. Pre-Release Playbook

1. Classify new URLs: personalized? mutating? publicly shareable?
2. Review which queries/headers alter representations.
3. Add/update route rules and corresponding origin headers.
4. Run cache correctness tests, especially **two different users** and **two image/locale variants**.
5. Test TTL, purge, error statuses, and rollback.
6. Measure origin requests, latency, and costs after release.
7. Record the owner and cache policy review schedule.

## 18. Mini-Project and Review Questions

**Prompt:** A team is deploying a Spring Boot `order-service` on Alibaba Cloud. The frontend loads JS/CSS from OSS; product images are resized via an image-processing layer; the public catalog is read from RDS; orders and carts are per-account. Design edge caching for these paths—choosing cache keys, TTLs, and bypass rules to offload traffic without leaking data.

**Deliverables should include:**

1. A URL classification table with owners, public/private status, and queries/headers affecting responses.
2. Conceptual cache key formulas per group, explaining kept vs. dropped parameters.
3. TTLs and HTTP `Cache-Control` headers for immutable assets, images, public catalogs, and private APIs.
4. Bypass rules by path/method/auth/cookie/response header tailored to the service.
5. HIT, MISS, and bypass flow diagrams with OSS and ALB/Spring Boot origins.
6. A test matrix covering two principals, two locales, two image sizes, tracking queries, TTL, and purge.
7. A monitoring plan for hit ratio, origin requests, latency, errors, and costs.
8. A rollback and incident-handling procedure when incorrect cached data is detected.

**Self-check questions:**

1. How does a cache key differ from a TTL? Why can a valid TTL still cause errors if the cache key is wrong?
2. If query parameter `width` determines the image, what happens if it is excluded from the key?
3. Why might `utm_source` be safely dropped from the key in one scenario while `signature` must not be?
4. How does `Cache-Control: no-cache` differ from `no-store`?
5. Why does `private` not mean "do not store in the browser"?
6. When should you use hashed asset URLs instead of repeatedly purging the same URL?
7. Why can `Vary: Accept-Language` reduce the hit ratio, and how can explicit locales fix it?
8. Why is caching responses with `Set-Cookie` at the edge risky?
9. What issue can a cached `404` cause right after an object is uploaded?
10. Why does a high cache hit ratio not automatically prove a system is secure or cheaper?
11. Why should a CDN bypass rule for `/api/orders/*` still be paired with `no-store` in Spring Boot?
12. When a URL serves incorrect data, how do you isolate whether the bug is in the browser, edge, origin, or application cache?

**Passing criteria:** Learners can prove **correctness before performance**: never sharing private responses, never mixing image/locale variants, choosing TTLs per SLA, understanding invalidation, reading HIT/MISS logs, identifying cost drivers, and operating policies with rollback.

## 19. Official Documentation to Cross-Reference

For real Alibaba Cloud configuration, check the **exact product in use** and its corresponding documentation version:

- **Alibaba Cloud CDN / Dynamic Content Delivery Network or chosen edge service:** cache rules, cache keys, URL parameter handling, cache TTLs, bypass/no-cache, and status-code caching.
- **Cache configuration priority:** precedence between rules, origin HTTP headers, and behavior when the origin returns `Cache-Control`, `Expires`, `Vary`, `Set-Cookie`, or `Authorization`.
- **Refresh/Purge/Preheat:** deletion scope, quotas, propagation times, and host/path/query invalidation behavior.
- **OSS origin configuration:** object metadata, private bucket access, signed URLs, CORS, ETag, content types, and origin protection.
- **ALB / ECS / SAE / ACK / Function Compute:** routing requests to backends, health checks, timeouts/streaming.
- **RAM policies and auditing:** permissions for modifying domain/caching configs, origin protection, and change tracking.
- **Monitoring, logs, pricing:** cache hit ratio, origin traffic, HTTP status codes, CDN bandwidth, and billing per plan/Region.
- **Spring Framework / Spring Boot HTTP caching:** `Cache-Control`, conditional GET/ETag, and Java HTTP client caching semantics.

A reliable cache design starts with the question **"Are two requests allowed to receive the exact same response?"**. If yes, define an accurate cache key, choose a TTL matching staleness tolerance, and build invalidation capabilities. If no, route requests to the origin with bypass rules and matching HTTP headers. Only then optimize hit ratios and costs.
