# Private Caches, Shared Caches, and Where Responses Can Be Stored

## 1. Where Can a REST API Response Be Stored?

Suppose an e-commerce store's REST API has two endpoints:

- **GET /catalog/products/P-100**: a public product description that is identical for all customers.
- **GET /me/orders**: a private list of orders belonging to the logged-in user.

To reduce latency and server load, the development team enables caching on the CDN. One day, customer A opens their order history; immediately afterward, customer B also calls **GET /me/orders** and mistakenly receives A's data. The cause may be that the CDN stored the personalized response and shared that copy for requests with the same URI.

**Caching is not just a performance optimization. Caching is a decision about where to keep copies of data, who can reuse a copy, and what conditions keep that copy valid.** For APIs containing private data, it is also a security decision.

In the **INTEGRATION_API_REST** module, this topic builds on designing resources, URIs, HTTP methods, status codes, response contracts, authentication/authorization, pagination, and testing with Java/Spring. API designers need to understand **HTTP caching** at the client, proxy, CDN, and application layers, and choose policies based on privacy level, freshness, and data consistency.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **private caches** and **shared caches** according to HTTP semantics.
2. Diagram the request/response path and identify where a representation can be stored.
3. Correctly explain **Cache-Control: private, public, no-store, no-cache, max-age, s-maxage, must-revalidate** along with **ETag/Last-Modified** validators.
4. Distinguish between **store**, **reuse**, **freshness**, and **revalidation**.
5. Design caching for public content, personal data, endpoints with Authorization, and multi-tenant applications.
6. Understand the role of **Vary**, cache keys, invalidation, and conditions when data changes.
7. Configure examples in Spring MVC, document them in OpenAPI, and test across browser/gateway/CDN.

## 2. Private Cache, Shared Cache, and Origin Server

### 2.1. What Is a Private Cache?

According to HTTP semantics, a **private cache** is a cache dedicated to a single specific user or user agent, typically a **browser cache**. It can store and reuse representations according to the response's cache directives. A private cache **is not encrypted private storage by default**: someone with access to the same browser profile, device, or user session may be able to access stored data.

Some places that can act as a private cache:

- A browser's HTTP disk/memory cache within a browser profile.
- An HTTP client cache dedicated to a single user, when the library supports storing responses according to HTTP semantics.
- A cache designed to be isolated per user identity and compliant with HTTP policies.

The term **private** here refers to the **usage scope of the cache**; it does not promise that every copy on disk is completely protected from the operating system, extensions, device backups, or users sharing the same machine account.

### 2.2. What Is a Shared Cache?

A **shared cache** is a cache that can be shared to serve requests from **multiple users or user agents**. For example:

- An organization's forward proxy cache.
- A reverse proxy/HTTP accelerator in front of an application.
- A CDN edge cache in front of the origin.
- A gateway with an **HTTP response caching** mechanism shared across multiple callers.

The key difference is that **a single copy may be served to multiple clients**. Therefore, a shared cache must enforce strict constraints regarding private data, the Authorization header, Vary, cacheability conditions, and system policies.

The **origin server** is the server responsible for generating the resource's representation. The origin can sit behind multiple cache layers, and not every request reaches the origin if a cached copy qualifies for reuse.

### 2.3. Response Path Diagram

~~~mermaid
flowchart LR
    B["Browser / HTTP Client"] <-->|"HTTP"| P["Forward Proxy (if any)"]
    P <-->|"HTTP"| CDN["CDN / Reverse Proxy"]
    CDN <-->|"HTTP"| GW["API Gateway"]
    GW <-->|"HTTP"| APP["REST API / Origin"]
    APP --> DB[("Database")]
    APP --> REDIS[("Application Data Cache")]
    B -. "Private HTTP cache" .-> BC[("Browser cache")]
    P -. "Shared HTTP cache" .-> PC[("Proxy cache")]
    CDN -. "Shared HTTP cache" .-> CC[("Edge cache")]
~~~

In practice, the path may **have no forward proxy**, or the gateway may also act as the reverse proxy/CDN. The purpose of the diagram is to identify **boundaries for storing/reusing responses**; it does not imply a request must pass through every box.

### 2.4. Distinguishing HTTP Response Cache from Application Data Cache

| Cache Type | Typically Stored Objects | Automatically Obeys HTTP Cache-Control? | Examples |
|---|---|---|---|
| Browser HTTP cache | Received responses | When operating as an HTTP cache, yes | Caching GET /products |
| Forward/reverse HTTP proxy | HTTP responses | Must follow HTTP semantics, unless specific configuration overrides are understood | Proxy, CDN, gateway response cache |
| Application memory cache | DTOs, entities, computation results | **Not automatically** | Caffeine, ConcurrentHashMap |
| Distributed application cache | Business key-value data | **Not automatically** | Redis storing product summary |
| Database buffer/page cache | Data pages and internal DB results | **No** | DB buffer cache |
| Service Worker/Cache API | Script-controlled Requests/Responses | Has its **own application model and policy**; do not assume all storage is governed by HTTP cache | Offline-first PWA |

**Cache-Control: no-store** is a directive for **HTTP-compliant caches**; it is not a command that automatically deletes every copy in Redis, logs, analytics, or storage. If an application intentionally copies sensitive payloads into a separate business cache, the application must still enforce its own permissions, TTL, deletion, and appropriate data policies.

## 3. Four Distinct Decisions: Store, Reuse, Revalidate, Invalidate

A response passing through a cache can go through four steps:

1. **Store:** is the cache allowed to write a copy of this response?
2. **Reuse:** is the stored copy allowed to be used for the current request?
3. **Revalidate:** when the copy is stale or has a revalidation directive, does the cache need to ask the origin to confirm?
4. **Invalidate:** after the resource changes, how are old copies marked invalid or removed?

This distinction is critical:

- **no-store** restricts **storing** a copy in an HTTP cache.
- **no-cache** does not mean "do not store"; it requires **checking with the origin before reuse** according to the directive's conditions.
- **max-age=60** specifies the freshness lifetime; it is not a promise that the copy is deleted from disk after 60 seconds.
- **ETag/If-None-Match** allows checking a copy without re-downloading the entire content if it has not changed.
- **Invalidation** handles stale copies when the origin changes state, which can occur through expiration, revalidation, or proactive purging mechanisms.

~~~mermaid
flowchart TD
    REQ["GET request"] --> FOUND{"Matching response in cache?"}
    FOUND -->|No| ORIGIN["Forward request to origin"]
    FOUND -->|Yes| STORE{"Allowed to reuse?"}
    STORE -->|"Yes and still fresh"| HIT["Serve from cache"]
    STORE -->|"Needs revalidation"| COND["Conditional request to origin"]
    STORE -->|"No"| ORIGIN
    COND --> RES{"What does origin return?"}
    RES -->|"304 Not Modified"| REFRESH["Update metadata, use stored body"]
    RES -->|"200 with new representation"| REPLACE["Use new representation; store if eligible"]
    ORIGIN --> RESP["Receive response"]
    RESP --> MAYSTORE{"Allowed to store response?"}
    MAYSTORE -->|Yes| SAVE["Store according to policy"]
    MAYSTORE -->|No| RETURN["Forward response, do not store"]
    SAVE --> RETURN
    HIT --> RETURN
    REFRESH --> RETURN
    REPLACE --> RETURN
~~~

Simplified diagram: HTTP also has rules for methods, status codes, the Authorization header, Vary, Age, validators, RFC freshness rules, and specific cache implementations. A **cache hit** does not depend solely on the URI: it must match the method, cache key, Vary fields, and security conditions.

## 4. What Does the Cache-Control Header Decide?

**Cache-Control** is an HTTP header carrying cache directives. The same header name can appear in a **request** or a **response**, but the meaning of each directive depends on its position.

### 4.1. Response Directives to Remember

| Response Directive | Primary Effect | Important Notes |
|---|---|---|
| **private** | Allows only private caches to store the response; shared caches **must not store** responses containing an unqualified private directive | Does not instruct the browser to clear cache, does not encrypt data |
| **public** | Allows shared caches to store a response if remaining HTTP conditions permit | Dangerous if payload is personalized; also affects rules when the request has Authorization |
| **no-store** | HTTP-compliant caches **must not store** the request/response within the applicable scope | Should be used when content is highly sensitive or HTTP copies must be avoided |
| **no-cache** | Allows storing, but must **revalidate with the origin before each reuse** per directive rules | **Not synonymous with no-store** |
| **max-age=N** | Response is considered fresh for at most N seconds from the HTTP-calculated origin time | Applies to both private and shared caches unless overridden by other rules |
| **s-maxage=N** | For **shared caches** only; takes precedence over max-age and Expires for shared caches | Do not use indiscriminately for private responses |
| **must-revalidate** | Once the response is stale, caches must not reuse it without successful revalidation | Not a "do not store" directive; has special impact on shared caches when Authorization is present |
| **proxy-revalidate** | Similar to must-revalidate, but primarily applies to shared caches | Does not replace private/no-store |
| **immutable** | Hints that the response is unlikely to change during its freshness lifetime | Useful for immutable resources with a version in the URL |

Additionally, **Expires**, **Date**, **Age**, **ETag**, **Last-Modified**, **Vary**, and other headers affect caching decisions. Depending on the case, a server may combine multiple directives, but conflicting ones should be avoided.

### 4.2. no-store vs. no-cache: Where Do They Differ?

Two responses:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"accountBalance": 1000000}
~~~

~~~http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "balance-v17"
Content-Type: application/json

{"accountBalance": 1000000}
~~~

**no-store**: compliant HTTP caches do not store a copy. **no-cache**: a copy may be stored, but before serving it again it must be validated at the origin; if the origin returns **304 Not Modified**, the cache may reuse the stored body according to the rules.

For a sensitive account balance, **no-store** is usually the conservative choice. For a representation that can be stored but must always be checked before use, **no-cache** with an ETag may be appropriate. Do not use no-cache expecting that no data exists on the device.

### 4.3. private Does Not Mean Always Fresh

~~~http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
Content-Type: application/json

{"displayName": "Lan"}
~~~

This response allows a **private cache** to store it and, if other HTTP conditions are satisfied, reuse it while fresh within the calculated freshness lifetime. Shared caches **must not store** it due to the **private** directive. Once stale, the browser can revalidate or re-fetch it.

If data such as payment history or medical records requires restricting storage, private **is not enough**: consider **no-store** and dedicated application cache policies.

### 4.4. public and s-maxage for Truly Shared Resources

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=600
ETag: "catalog-v5"
Content-Type: application/json

{"id":"P-100","name":"Bút bi","price":12000}
~~~

A valid design choice for public content: the browser treats the freshness lifetime as at most 60 seconds; a shared cache such as a CDN can treat it as fresh for up to 600 seconds per **s-maxage**, subject to Age and other conditions. **The price/product must truly be identical for every client sharing the same cache key**; if the price depends on the user or contract, do not expose a shared cache key just because the URI is the same.

Note that **public**, **s-maxage**, and in some cases **must-revalidate** can allow a shared cache to store/reuse responses to requests containing **Authorization** under RFC 9111 rules. Therefore, **"an endpoint requires a token" does not automatically guarantee the response will not be shared-cached**. Choose an explicit policy based on content, not a false sense of security from having an Authorization header.

### 4.5. max-age=0 Does Not Mean Delete the Copy

~~~http
Cache-Control: max-age=0, must-revalidate
~~~

The response may be stored, but it usually becomes stale immediately and requires revalidation before reuse when applicable rules demand it. This differs from **no-store**. Similarly, a **no-cache** response can be stored and used after successful validation.

### 4.6. Request Directives vs. Response Directives

A client can send:

~~~http
GET /catalog/products/P-100 HTTP/1.1
Cache-Control: no-cache
~~~

This is a **request directive** asking caches along the path to revalidate before using a stored response. It **does not modify the Cache-Control policy the origin returns for subsequent requests**, nor does it make the server delete all copies.

A client sending **Cache-Control: no-store** in a request and the origin sending no-store in a response are two directives from opposite sides, each with its HTTP scope of impact. In an API, **the server must take responsibility for emitting proper response directives** for private data; you cannot rely on every client remembering to send no-cache/no-store to protect data.

## 5. Cache Key, Vary, and Conditions for Serving the Right Representation

### 5.1. Same URI Does Not Necessarily Mean Same Response

An HTTP cache typically looks up a copy by **request method and target URI**, then applies additional matching conditions, including headers listed in **Vary**. When an application actively configures a CDN key across multiple attributes, that policy must also protect the corresponding variants.

For example:

~~~http
GET /articles/intro HTTP/1.1
Accept-Language: vi
~~~

and:

~~~http
GET /articles/intro HTTP/1.1
Accept-Language: en
~~~

If content differs by language, the origin can return:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Vary: Accept-Language
Content-Type: application/json

{"title": "Giới thiệu"}
~~~

**Vary: Accept-Language** tells the cache to consider the value of the corresponding request field when selecting a stored representation. Omitting Vary may cause the cache to return Vietnamese to a client requesting English, or vice versa.

Common dimensions of variation:

| Response Difference | What to Consider |
|---|---|
| Language | Vary: Accept-Language if actually negotiated via header |
| Format | Vary: Accept if media type differs by Accept |
| Content-Encoding | Vary: Accept-Encoding when distinguishing compressed representations |
| Version/feature flag | Design appropriate versioning or cache keys, control rollouts |
| Tenant or user group | Avoid shared caches by default if payload is private; only shared-cache with verified isolation design |
| Query filter/page/sort | URI/query is part of request identification; custom CDN normalization must not strip influential parameters |
| Access permissions | Authorization is required on every path; do not treat Vary as a replacement for permission policies |

**Vary** describes which request headers affect the representation, but **is not an authentication or authorization mechanism**. Do not try to make a personal endpoint safe merely by adding **Vary: Authorization** and dropping **private/no-store**. A flaw in the cache key, gateway rule, or permission change can still cause data to be served incorrectly.

### 5.2. Query Parameters Are Also Part of the Request

For example:

~~~text
GET /products?category=books&page=0
GET /products?category=books&page=1
GET /products?category=toys&page=0
~~~

These are different URI queries and typically require distinct cache entries. CDNs may allow configuring **ignoring, selecting, or sorting query parameters** when building cache keys. This configuration is only safe if the ignored parameters **have no effect** on the response and do not participate in authorization checks.

A dangerous configuration:

~~~text
Origin:
  GET /invoices?tenantId=A  -> A's invoices
  GET /invoices?tenantId=B  -> B's invoices

Wrong CDN cache key:
  uses only path /invoices, ignoring tenantId
~~~

In that case, even with proper authorization at the origin, the CDN could serve A's entry to B if the response is cached in the shared layer. The priority fix is **do not shared-cache invoice data**, enforce authorization at the origin, and audit cache keys across all layers.

### 5.3. Cookie and Set-Cookie Do Not Automatically Protect Copies

Do not assume that:

- Requests with **Cookie** will automatically not be stored by a shared cache.
- Responses with **Set-Cookie** will automatically be treated as private by all caches and not stored.
- Endpoints using HTTPS cannot be cached.
- URLs callable only by logged-in users will by default not have their payloads cached at the CDN.

These assumptions **are not sufficient protection under HTTP**. If a response contains user-identifying data or user privileges, use **appropriate Cache-Control**, proper CDN/gateway configuration, and test on authenticated paths. Do not put secrets or session tokens in public bodies relying on caching to prevent leaks.

### 5.4. Cache Poisoning, Cache Deception, and Untrusted Inputs

Two common classes of risk:

1. **Cache poisoning:** an attacker crafts a request that causes the origin to generate an abnormal response, which the cache stores under a key shared with legitimate requests, causing other users to receive unwanted data/redirects/headers.
2. **Cache deception:** a path that looks like a static asset or matches a CDN rule actually returns private content from the application; the cache may store/allow unauthorized access.

To mitigate risk:

- Standardize and document which headers/queries/paths actually affect the response.
- Do not configure a CDN to "cache all GETs" if the application has user, session, or tenant endpoints.
- Do not let hostname/path extensions alone decide that content is always public.
- Test responses with different cookies/Authorizations and parameters ignored by the CDN.
- Do not reflect client-controlled values into shared-cacheable responses without validation.

## 6. Authorization, Sessions, and Personalized Content

### 6.1. How Are Requests with Authorization Cached?

HTTP applies special rules to **shared caches** when a request contains an **Authorization** field. Per RFC 9111, a shared cache must not use a cached response for a request with Authorization **unless the response includes specific directives allowing it**, such as **public**, **s-maxage**, or **must-revalidate** under the relevant conditions.

Therefore:

- Do not assume a request with a bearer token can "never be cached".
- Do not attach **public** or **s-maxage** to private data just to increase cache hits.
- Do not use **must-revalidate** as an isolation boundary: it handles revalidation when stale and **does not replace private/no-store**.
- Personal data should generally have **private** if browser caching is allowed, or **no-store** if HTTP cache storage is unwanted.
- For public resources where the endpoint still accepts a token, ensure the representation is genuinely **non-personalized** before allowing shared caching.

### 6.2. Example Policies by Endpoint Type

| Endpoint | Data Nature | Reference Starting Policy | Reason |
|---|---|---|---|
| **GET /catalog/products/P-100** | Public, identical for everyone | **public, max-age=60, s-maxage=300** | Allows browser/CDN caching with different lifetimes |
| **GET /me/profile** | Personalized, assumed moderately sensitive | **private, max-age=30** or **no-store** per policy | Disallows shared cache storage, balances performance and privacy |
| **GET /me/payment-methods** | Sensitive financial/personal data | **no-store** | Avoids storing copies in compliant HTTP caches |
| **GET /accounts/{id}/balance** | Balance governed by access rights | **no-store** or strict restrictive policy | Sensitive data requiring high freshness |
| **GET /reports/public-monthly** | Public, versioned report | **public, max-age=300** and ETag | Reduces origin load with many concurrent readers |
| **GET /tenants/{tenantId}/invoices** | Private tenant data | **private** or **no-store** | Prevents cross-tenant leaks |
| **POST /orders** | Order creation action, session-scoped response | Typically **no-store** | Avoids storing sensitive responses; distinct from idempotency |
| **GET /assets/app.7f3a9.js** | Immutable asset with hash in filename | **public, max-age=31536000, immutable** when versioning process is sound | Safe to cache long-term because the URL changes when content changes |

These are **starting suggestions**, not mandatory standards for every system. Sensitivity, contracts, data volatility, logout flows, shared devices, compliance requirements, and purge capabilities can all alter the policy.

### 6.3. Logout, Permission Changes, and Private Caches

Suppose user A logs in on a shared machine, opens **GET /me/profile** with **private, max-age=300**, and then logs out. The **private** directive prevents shared caches from storing it, but the browser profile may still retain the response in the private HTTP cache until reuse/invalidation policies take effect.

Mitigations:

- For highly sensitive information, choose **no-store** from the start.
- Avoid sharing browser profiles or unisolated sessions on multi-user devices.
- Applications can implement client-side cleanup of data, application caches, and IndexedDB/Service Worker on logout; do not treat HTTP directives as a universal wipe mechanism.
- Permission/tenant changes must take immediate effect on authorization and data access. Do not rely on un-revalidated stale copies to authorize new actions.

Systems may use **Clear-Site-Data** in supporting browsers, but you must understand its scope, side effects, and actual support; do not treat it as a substitute for no-store design and local storage policies.

### 6.4. A Shared Response Must Truly Be Equivalent for Everyone Using It

For example, **GET /catalog/products/P-100** might seem public, yet its content may depend on:

- Enterprise customer pricing for the logged-in user.
- Promotions by region, currency, or group.
- Stock levels by delivery warehouse.
- A `"favorite: true"` field unique to user A.

In that case, the full response cannot be cached under a single shared URI key. Design approaches include:

1. **Separate public and personalized data**: GET /catalog/products/P-100 for shared attributes, GET /me/favorites/P-100 for user state.
2. Use **Cache-Control: private/no-store** for combined personalized responses.
3. If segment-based sharing is needed, design explicit cache keys and permission boundaries with leak testing and permission/segment-change workflows; avoid arbitrary per-user segmentation.

Separating resources by **data sharing level** usually makes caching both more effective and easier to verify than constructing massive cache keys containing every personal attribute.

## 7. Freshness, Age, Expires, and Time Values

### 7.1. What Is Freshness?

A **fresh** copy can be reused without querying the origin under permissible HTTP conditions. A **stale** copy generally requires revalidation or cannot be reused, except where protocol rules or directives allow serving stale content.

For example:

~~~http
HTTP/1.1 200 OK
Date: Wed, 18 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=120
ETag: "catalog-v12"
Content-Type: application/json

{"id":"P-100","price":12000}
~~~

If a cache receives the response and 30 seconds of its effective age have elapsed, it can reuse the copy while still fresh and without other conditions requiring revalidation. Once expired, it can send a conditional request to fetch updated content or confirm the existing copy.

**Do not simply subtract the arrival time from the current time and treat that as the exact response age.** HTTP has a mechanism to calculate **current_age** from Date, Age, transmission delay, and resident time. A response passing through multiple caches already has an age before reaching the browser.

### 7.2. Age and Date in Shared Caches

A response passing through a CDN might include:

~~~http
HTTP/1.1 200 OK
Date: Wed, 18 Nov 2026 10:00:00 GMT
Age: 75
Cache-Control: public, max-age=120
Content-Type: application/json
~~~

**Age: 75** indicates the estimated number of seconds since the response was generated/revalidated by the origin per HTTP rules. Downstream caches must account for that age when deciding how long it remains fresh; they must not treat the copy as newly minted.

### 7.3. Expires and Precedence Rules

The origin may use **Expires** to specify a freshness expiration time using an HTTP-date. When **Cache-Control: max-age** is present, that directive takes precedence over Expires; for **shared caches**, **s-maxage** can take precedence over general lifetime directives. Using Cache-Control with explicit lifetimes is generally easier to manage than relying on synchronized clocks across components.

### 7.4. What If There Is No Cache-Control?

**The absence of Cache-Control does not mean "not cacheable".** For eligible methods/status codes, an HTTP cache may apply **heuristic freshness** per RFC 9111 rules, often based on Last-Modified or other information. Certain status codes like **200**, **301**, and **404** can be cached under applicable rules.

A common surprise: a **404 for a non-existent resource** can be cached; once the resource is created, users may still see 404 for a period if the cache has not revalidated. Caching for 404s and invalidation must be designed according to business requirements rather than configuring only 200 responses.

## 8. Revalidation: ETag, Last-Modified, and 304

### 8.1. Why Are Validators Needed?

A cache often holds an outdated body. When freshness expires, instead of re-downloading the entire JSON or file, the cache can send a **conditional request** to the origin using a validator.

For example:

~~~http
GET /catalog/products/P-100 HTTP/1.1
If-None-Match: "product-v7"
~~~

If the selected representation **has not changed**, the origin can return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-v7"
Cache-Control: public, max-age=60, s-maxage=300
~~~

**304 does not contain the representation's response content.** The cache updates the relevant metadata, then reuses the stored body if eligible. If the representation changed, the origin returns **200 OK** with the new body and new ETag.

### 8.2. ETag and Last-Modified

| Validator | Meaning | Key Notes |
|---|---|---|
| **ETag** | Opaque entity tag issued by the server for a representation | Can be strong or weak; does not require the client to understand how it is computed |
| **Last-Modified** | Timestamp of when the representation was last modified | Time resolution may miss rapid changes |
| **If-None-Match** | Validator check by ETag | Generally takes precedence when the client sends both If-None-Match and If-Modified-Since |
| **If-Modified-Since** | Change check by timestamp | Suitable when reliable Last-Modified is available |

Example response:

~~~http
HTTP/1.1 200 OK
ETag: W/"catalog-list-v7"
Last-Modified: Wed, 18 Nov 2026 09:30:00 GMT
Cache-Control: public, max-age=0, must-revalidate
~~~

A **Weak ETag** with prefix **W/** can serve GET revalidation when representations are considered semantically equivalent even if not byte-identical. For concurrent update operations requiring strong matching (**If-Match**), a weak ETag cannot substitute for a strong validator.

### 8.3. ETag Must Match the Exact Representation

A response can vary by:

- Product or data version.
- Query filters, sort, page, and size.
- Language or Content-Encoding.
- Permission scope, tenant, or user.

If the origin returns the same ETag for **two different bodies**, caches may revalidate incorrectly. When designing ETags for collection queries, factors that alter the **selected body** must be accounted for. Validator computation must be accurate and not inadvertently create DB query pressure greater than the benefit of caching.

### 8.4. 304 Does Not Mean the Resource Is Empty

A **304 Not Modified** means the cache can continue using the stored representation when protocol conditions are met. It is **not** a way to represent an empty collection. If a collection is empty, the origin can return **200** with **[]** and a validator; subsequent conditional GETs may return 304 if the representation has not changed.

### 8.5. Caching and Updates via POST/PUT/PATCH/DELETE

When the origin accepts state-changing requests such as PUT/PATCH/DELETE, HTTP caches along the path have invalidation rules for related URIs under defined conditions; however, **you cannot rely on that to guarantee every CDN, browser, Redis, and client app has its entries cleared**. Application data layers need dedicated invalidation upon business changes.

For caching the collection **GET /products** and member **GET /products/P-100**, updating one product may affect both **the member and multiple filtered lists**, yet caches do not automatically understand business relationships across all URIs. Reasonable TTLs, versioning, invalidation events, or supported CDN purging mechanisms are needed.

## 9. Where Caching Actually Operates on an API Path

### 9.1. Browser HTTP Cache

A browser can store GET responses according to cache semantics and reuse them if conditions permit. It generally supports directives and conditional requests, though exact behavior can be affected by profiles, browsing modes, DevTools, service workers, and browser policies.

For an SPA:

~~~text
Web UI
  -> fetch("/catalog/products/P-100")
  -> Browser HTTP cache (if valid entry exists)
  -> Network / CDN / Origin as needed
~~~

**Frontend library state caches** such as TanStack Query or SWR are a separate layer. A response with **Cache-Control: no-store** does not automatically prevent the application from keeping parsed data in JavaScript memory. The frontend team must manage data lifecycles upon logout, tenant switch, account switch, or authorization changes.

### 9.2. CDN Edge Cache

CDNs are commonly used to store public content close to users:

- **Benefits:** reduces round-trips to the origin, bandwidth, CPU, and DB load.
- **Responsibilities:** respects cacheability policies, Authorization, cache keys, Vary, purging, and TTL.
- **Risks:** "cache everything" rules or origin Cache-Control overrides incompatible with personal data; keys missing query/cookie/representation traits; caches across locations updating at different times.

A CDN may have **multiple edge POPs and multiple cache tiers**. Purging/invalidation may not be strictly simultaneous; you need to know the provider's actual guarantees, observability, and the application's freshness requirements.

### 9.3. Reverse Proxy or API Gateway

A gateway can:

- **Not cache responses** and only handle auth, rate limiting, and routing.
- Have a **response caching** module storing by route/query/key.
- Cache only when upstream returns proper directives.
- Be configured to **override** Cache-Control from the origin.

Thus, you cannot assume "having an API gateway means responses are cached". Nor can you assume an origin returning **private** will always be respected if the gateway is configured as an **application-specific cache** that ignores HTTP policies. Product versions, rules, and end-to-end tests must be reviewed.

### 9.4. Enterprise Forward Proxy

Some networks have proxies shared among multiple users. HTTP-compliant proxies must respect **private/no-store**, Authorization restrictions, and related conditions. However, corporate networks also have inspection/capture appliances outside the HTTP cache role; this further emphasizes that **Cache-Control is an HTTP cache policy**, not a replacement for encryption and organizational data governance.

### 9.5. Backend Redis / Caffeine / Database Caching

Example:

~~~java
@Cacheable(cacheNames = "productSummary", key = "#productId")
public ProductSummary loadProduct(String productId) {
    return repository.getSummary(productId);
}
~~~

Spring Cache **@Cacheable** here is **application method result caching**, not the HTTP Cache-Control header. To use Redis/Caffeine for product summaries, you must define TTL, invalidation, stale-data prevention, and proper key names.

If data depends on the tenant—for example, the same productId exists in different tenants—a key like **#productId** is unsafe; you must include the **verified tenant ID** or isolate caches per tenant. Do not expect an HTTP response returning **Cache-Control: private** to fix Redis cache keys.

A repository cache can serve the origin to build a **no-store** response; the two separate decisions do not necessarily conflict if internal data is governed with proper permissions and lifecycle.

## 10. HTTP Methods and Response Storability

### 10.1. GET/HEAD Are the Common Cases

HTTP caching primarily applies to representations retrieved via **GET** and sometimes **HEAD**. However, **not every GET response is allowed to be stored**, and **GET is not the only method with caching rules**.

A stored response must satisfy the **set of conditions in RFC 9111**, such as: appropriate method/status, no no-store or storage restrictions, Authorization compliance, a mechanism to determine cacheability/freshness, and matching cache conditions.

For **POST**, HTTP defines specific conditions under which some responses can be reused (cases described with freshness information and an appropriate Content-Location), yet many real-world caches **do not commonly implement POST caching**. Do not assume POST is always cacheable simply because it returns 200 or has max-age; and do not conflate **idempotency keys** with response caching.

### 10.2. Status Codes That Can Be Stored Under HTTP

Some responses with status codes such as **200 OK**, **301 Moved Permanently**, and **404 Not Found** can be stored and potentially given heuristic freshness under HTTP conditions. Other status codes also have their own cacheability rules; do not treat the example list as exhaustive.

In particular:

- **404** can be cached: if a client asks for a product that does not exist yet and the product is later created, a cached 404 may still be served until expiration or revalidation.
- **304** is the result of revalidation and carries no new representation body.
- **204 No Content** is a successful response with no content; do not treat it as the default way to represent an empty array.
- **206 Partial Content** serves byte ranges; supporting caches must handle range conditions, validators, and segment combining rather than arbitrarily stitching bytes.
- **401/403** and errors containing sensitive data need explicit policies; do not assume a 4xx status means it cannot be stored anywhere.

### 10.3. Do Not Turn GET into a Write Command

If an endpoint **GET /orders/123/approve** mutates an order, caches, crawlers, or prefetchers could send unintended GETs and trigger side effects. Using the right REST HTTP methods is a foundational requirement for safe caching. Use POST/PATCH/PUT/DELETE according to business semantics, combined with idempotency when retries are needed, instead of using GET for state-changing operations.

## 11. Designing Cache Policies by Resource Type

An API team can build a **cache policy matrix** before putting endpoints behind a CDN:

| Question | If Answer Is "Yes" | Design Direction |
|---|---|---|
| Is the representation identical for everyone served by the same cache key? | Yes | Can evaluate shared caching |
| Does the response contain user/tenant/role data or contract-specific pricing? | Yes | Prefer **private/no-store**, or split public and private resources |
| Does the data change rapidly with strict freshness requirements? | Yes | Low TTL, revalidation, or no-store |
| Is there an accurate validator? | Yes | Consider ETag/If-None-Match |
| Does the URL contain query parameters affecting the representation? | Yes | Must include those parameters in the cache key or avoid shared caching |
| Are cookies/sessions/Authorization present? | Yes | Analyze identity impact on the body and shared cache rules |
| Must the application work offline? | Yes | Design dedicated client/Service Worker cache with security and synchronization |
| Can all related variants be purged upon update? | Yes | Longer TTLs may be used if the purge mechanism is verified |

**Example decision for /catalog:**

~~~http
GET /catalog/categories HTTP/1.1

HTTP/1.1 200 OK
Cache-Control: public, max-age=120, s-maxage=600
ETag: "categories-v9"
Vary: Accept-Language
Content-Type: application/json

{"items":[{"id":"stationery","name":"Văn phòng phẩm"}]}
~~~

If the representation is translated by language, Vary is appropriate. When categories are updated, the backend needs a strategy for rotating validators, TTL expiration, or edge purging.

**Example decision for /me:**

~~~http
GET /me/orders HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"items":[{"id":"O-1001","total":250000}]}
~~~

In real systems, replace illustrative token strings with valid values and never place tokens in logs or documentation. **no-store** does not replace origin authorization: the server must still validate the principal/tenant and data permissions.

### 11.1. Cases Where Splitting Endpoints Makes Sense

If GET /products/{id} returns both shared data and personal fields, it can be split:

~~~text
GET /products/P-100               -> public, CDN-enabled
GET /me/products/P-100/preferences -> private, not shared-cached
~~~

The frontend merges both responses in the UI. When using this approach, weigh round-trip count, per-branch error handling, consistency between public/private parts, and access permissions; do not split every field at all costs. This is a design tool for when shared caching benefits are substantial and data boundaries are clear.

## 12. Configuring Cache Headers in Java/Spring

### 12.1. Public Endpoint with Browser and CDN Caching

Spring MVC example:

~~~java
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/catalog/products")
class PublicCatalogController {
    private final CatalogService catalogService;

    PublicCatalogController(CatalogService catalogService) {
        this.catalogService = catalogService;
    }

    @GetMapping(path = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<ProductView> getProduct(@PathVariable String id) {
        ProductView product = catalogService.findPublicProductOrThrow(id);

        // Version must change when the public representation changes.
        String etag = "\"product-v" + product.version() + "\"";

        return ResponseEntity.ok()
            .cacheControl(CacheControl
                .maxAge(Duration.ofSeconds(60))
                .sMaxAge(Duration.ofMinutes(5))
                .cachePublic())
            .eTag(etag)
            .body(product);
    }
}

// CatalogService and ProductView are hypothetical application types.
// ProductView must exclude any personalized/sensitive fields.
~~~

The intended result is a response containing directives equivalent to **public, max-age=60, s-maxage=300** and a version-accurate strong ETag.

**Important:** this example only emits an ETag; it **does not yet implement full If-None-Match handling to return 304**. To support conditional GET, combine validator-checking logic (such as Spring WebRequest/Servlet response helpers) or an appropriate filter/middleware while ensuring accurate representation and version timing.

### 12.2. Private Data Endpoint Allowing Private Cache

~~~java
@GetMapping("/me/preferences")
ResponseEntity<PreferenceView> preferences(Authentication principal) {
    PreferenceView view = preferenceService.loadFor(principal);
    return ResponseEntity.ok()
        .cacheControl(CacheControl
            .maxAge(Duration.ofSeconds(30))
            .cachePrivate())
        .body(view);
}
~~~

Hypothetical components include **Authentication, PreferenceService, PreferenceView**, and related imports. Use only when policy permits browsers to retain private data; do not use for data that must avoid storage in all HTTP caches.

### 12.3. Sensitive Endpoint Disallowing HTTP Cache

~~~java
@GetMapping("/me/payment-methods")
ResponseEntity<PaymentMethodCollection> paymentMethods(
        Authentication principal) {

    PaymentMethodCollection view =
        paymentService.listAuthorizedMethods(principal);

    return ResponseEntity.ok()
        .cacheControl(CacheControl.noStore())
        .body(view);
}
~~~

In these examples:

- **Principal and permissions** are still enforced in security/services; Cache-Control does not authenticate users.
- If a gateway generates an error response before reaching the controller, controller cache headers do not apply to that error.
- There should be an **explicit default** policy for routes with private data, covering both errors and redirects.
- Do not let filters or reverse proxies unintentionally override private/no-store with a public policy.

### 12.4. HTTP Caching Is Completely Separate from Spring's @Cacheable

Putting **@Cacheable** on a service does not emit Cache-Control on the response. Conversely, **ResponseEntity.cacheControl(...)** does not evict Redis or Caffeine entries when DB data changes.

When using both caches together, document:

1. Application data keys (including tenant/user where needed).
2. TTL and invalidation of Redis/Caffeine.
3. HTTP headers and cache keys at browser/CDN.
4. Authorization conditions and business state transitions.
5. Freshness SLOs and incident procedures for stale data.

### 12.5. Safely Handling Error Responses

A business error whose body contains private information can return **application/problem+json** with **Cache-Control: no-store** if policy requires:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Forbidden","status":403}
~~~

Do not rely on status 403 caching rules to protect all error information. Avoid including tokens, stack traces, session data, or internal system addresses in responses. If you want to cache public 404s to reduce load for non-existent resources, set an appropriate TTL and account for the resource potentially being created later.

## 13. OpenAPI and Cache-Aware Data Contracts

Server source code, CDN configuration, and public documentation must consistently describe:

- Which responses are **public** and which are **private**.
- Which headers responses return: **Cache-Control, ETag, Vary** as applicable.
- Which query parameters/headers alter the representation.
- How long resources may be stale and how staleness is handled.
- Status codes **200, 304, 404**, or related errors when a resource does not yet exist.

OpenAPI describes headers, **it does not configure CDNs/gateways or browsers**. Real network tests are still required.

### 13.1. OpenAPI 3.x Contract Example

~~~yaml
openapi: 3.0.3
info:
  title: Catalog API
  version: 1.0.0
paths:
  /catalog/products/{id}:
    get:
      summary: Get public product information
      description: >
        Same URI, language, and selected representation
        return identical data for all clients.
        CDN is permitted to cache per Cache-Control.
      parameters:
        - in: path
          name: id
          required: true
          schema:
            type: string
        - in: header
          name: If-None-Match
          required: false
          schema:
            type: string
      responses:
        "200":
          description: Product representation
          headers:
            Cache-Control:
              schema:
                type: string
              description: "Example: public, max-age=60, s-maxage=300"
            ETag:
              schema:
                type: string
              description: Validator of the current representation
            Vary:
              schema:
                type: string
              description: Request headers used to select content variants
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Product"
        "304":
          description: Representation not modified for conditional GET
          headers:
            ETag:
              schema:
                type: string
            Cache-Control:
              schema:
                type: string
        "404":
          description: Public product not found

  /me/profile:
    get:
      summary: Current user's profile
      description: >
        Personalized response. Must not be stored in shared caches.
        When minimizing local storage, the API may use no-store.
      responses:
        "200":
          description: Personal profile
          headers:
            Cache-Control:
              schema:
                type: string
              description: "Example: private, max-age=30"
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Profile"
        "401":
          description: Valid authentication missing
components:
  schemas:
    Product:
      type: object
      properties:
        id:
          type: string
        name:
          type: string
        price:
          type: integer
      required: [id, name, price]
    Profile:
      type: object
      properties:
        displayName:
          type: string
      required: [displayName]
~~~

This example illustrates only caching policies, without complete security schemes or all 4xx/5xx errors. For `/me/profile`, add **bearer authentication** in a production OpenAPI specification and align with gateway policies.

### 13.2. Do Not Mistake Documentation for Enforcement

An OpenAPI line saying "private response" while the server returns **Cache-Control: public** will not protect data. Conversely, a server returning private while the CDN is configured to **force cache** still creates risk. Contracts must be backed by **integration tests**, configuration reviews, and real-path observability.

## 14. Testing Caching from Unit Tests to Browser and CDN

### 14.1. Header Test Matrix

| Scenario | Test | Expected Outcome |
|---|---|---|
| GET public product | Call through Spring/controller | Has public and correct max-age/s-maxage |
| GET private profile | Call with principal A | Has private or no-store per policy |
| GET sensitive financial data | Call with principal A | Has no-store; public/s-maxage not enabled |
| Revalidation | Send matching If-None-Match | 304 without body, valid metadata |
| Representation change | Modify data then conditional GET | Different validator; 200 with new body or equivalent standard behavior |
| Different language | Send different Accept-Language | Appropriate Vary, no wrong representation returned |
| Different query | Send different page/filter | CDN does not share wrong copy |
| User A/B same /me/orders | Call with two different credentials through shared layer | B does not receive A's data |
| Tenant A/B same route | Switch authenticated tenant context | No leak of other tenant's data/metadata |
| Cookie or Set-Cookie | Test personal response with cookie | Cache policy remains safe, does not rely on cookie auto-blocking cache |
| 404 then resource created | Cache 404 then create product | Update delay matches TTL/purge policy |
| CDN override | Enable path-based cache rule | Does not override private/no-store contrary to contract |
| Logout/user switch | Use same browser profile in controlled test | Does not display stale data contrary to policy |
| Parallel app cache | Data resides in Redis/Caffeine | Application keys still isolate tenant, unaffected erroneously by HTTP headers |
| Origin outage | Origin unavailable | Cache follows stale/revalidation policy, does not serve private data improperly |

### 14.2. MockMvc Checking Cache-Control

Example testing the endpoints configured in Section 12:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Public product is allowed to be stored in shared caches.
mockMvc.perform(get("/catalog/products/{id}", "P-100"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cache-Control", containsString("public")))
    .andExpect(header().string(
        "Cache-Control", containsString("s-maxage=300")))
    .andExpect(header().exists("ETag"));

// Private profile must not be stored in shared caches.
mockMvc.perform(get("/me/preferences"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cache-Control", containsString("private")));

// Payment information must not be stored by HTTP caches.
mockMvc.perform(get("/me/payment-methods"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cache-Control", containsString("no-store")));
~~~

These tests assume **fixture P-100 exists**, routes are registered, and a principal with valid permissions exists for `/me` endpoints. In projects with Spring Security, add appropriate **mock users/tokens or test authentication**. Checking headers at the controller is insufficient; verify the **final response after the gateway** to detect modifications/overrides.

### 14.3. Real CDN/Gateway Testing

A safe test for a staging environment:

1. Create two users **A** and **B**, each with different synthetic orders, authenticated with test credentials.
2. Call the same **GET /me/orders** through the CDN/gateway path with A's credential; record status, Cache-Control, Age, and any cache diagnostic signals.
3. Call with B's credential, verifying **none of A's content or metadata is present**.
4. Test requests with different queries/headers, then test logout/user switch per policy.
5. Update a public product, observe how long the edge cache takes to reflect the change, and verify ETag behavior.
6. Check logs/hit ratios at each layer, especially route override rules.

Do not put real data or real access tokens into shared test files. Do not treat CDN-emitted headers like **X-Cache: HIT** as sole proof: names and meanings may be non-standard. Some systems support **Cache-Status** or **Age**, though availability depends on configuration; **observing the returned data and user isolation is what decides**.

### 14.4. Browser Testing

Browser DevTools can show whether a response came from memory cache, disk cache, or the network, though enabling "Disable cache" while DevTools is open alters real-user behavior. Test:

- Regular sessions and private windows where appropriate.
- User A logging out and user B logging in within the same profile per test plan.
- Clients using service workers or client query caches.
- Offline conditions followed by reconnection.
- Role/tenant changes to verify stale data is no longer displayed improperly.

The goal is not "zero caching anywhere", but **right data, right user, right time, and right storage rules**.

## 15. Observability, Performance, and Cost of Caching

Caching can substantially reduce load, but maximizing hit ratio at all costs is wrong for private data or data requiring strict real-time accuracy.

| Metric | What Is It Used For? | Notes |
|---|---|---|
| **Cache hit ratio** | Share of requests served from cache | Must separate public/private and routes, do not lump all endpoints together |
| **Origin request rate** | Actual traffic reaching the origin | Drops properly when caching works without dangerous staleness |
| **p50/p95/p99 latency** | User-perceived latency | Can be measured from client and gateway |
| **Age distribution** | Age of served copies | Evaluates real-world freshness and TTL |
| **Revalidation rate** | Rate of conditional requests and 304s | Shows how much body transfer caching saves |
| **Stale content incident** | Cases where customers received stale data beyond acceptable bounds | Requires per-data-type investigation |
| **Cross-user/tenant leak tests** | Safety control for shared caching | Cannot be traded off for hit ratio |
| **CDN egress and cache storage cost** | Cost of transferring/storing responses | Balance variant count and lifetimes |
| **Origin CPU/DB load** | Backend work reduction effectiveness | Per-user cache entries may yield low hit rates |

**Cache key cardinality** must also be controlled. If every request includes a random query parameter, timestamp, or per-user header in the key, entry counts explode and hit ratios drop. However, **dropping an attribute just to boost hit ratio** can mix data or serve wrong representations. Optimize cache keys based on semantics, not hit numbers alone.

### 15.1. Data Freshness SLOs

For mutable resources, define a business **staleness budget**:

- Public catalog: can displayed prices lag by 30–60 seconds per policy?
- Delivery status: how much lag do users tolerate?
- Balances or access permissions: are stale copies ever permitted?
- Legal/subscription policies: is the latest state strictly required?

**max-age=60** is an HTTP freshness setting; it does not prove end-to-end data lags at most 60 seconds if the origin reads stale Redis data, an event pipeline lags, or the CDN applies separate policies. Freshness must be evaluated across **every layer**.

### 15.2. When to Use stale-while-revalidate or stale-if-error?

Some systems support extensions like **stale-while-revalidate** or **stale-if-error** under appropriate HTTP/CDN policies. They can reduce latency or improve availability during origin issues, meaning some clients may receive stale copies.

Do not apply these mechanisms indiscriminately to **personal data requiring urgent deletion, permission changes, balances, transactions, or compliance states**. First decide whether **serving a stale copy** is more appropriate than **freshness and exact access control** in each business flow.

## 16. Case Study: Order Data Leak Caused by CDN Configuration

### 16.1. Background

A hypothetical e-commerce platform called **StoreHub** has:

~~~text
GET /products/P-100 -> public product data
GET /me/orders      -> current user's order history
GET /me/profile     -> user profile
~~~

The team deployed a CDN rule: "Cache all GET responses with status 200 for 10 minutes to reduce load." The origin implemented proper authorization, but the CDN excluded user identity from the cache key and ignored route privacy policies. Some `/me/orders` responses lacked an explicit Cache-Control header.

### 16.2. Incident Timeline

~~~mermaid
sequenceDiagram
    participant A as User A
    participant CDN as CDN shared cache
    participant API as REST API
    participant B as User B
    A->>CDN: GET /me/orders (token A)
    CDN->>API: Cache miss, forward request
    API-->>CDN: 200, A's orders
    Note over CDN: Misconfiguration: stored under key /me/orders
    CDN-->>A: 200, A's data
    B->>CDN: GET /me/orders (token B)
    Note over CDN: Wrong cache hit, no user differentiation
    CDN-->>B: 200, A's data
~~~

**The problem was not missing authorization for B at the origin**: B's request never even reached the origin. The flaw was that **a shared cache stored and served a personalized response**.

### 16.3. Incident Response

1. **Stop further leaks:** disable shared caching on private routes, add appropriate no-store/private headers, and verify CDN rules truly honor the policy.
2. **Handle stored copies:** purge/expire affected entries using provider tools and check relevant edge tiers; do not assume changing origin headers clears old entries.
3. **Assess scope:** audit access logs, cache key configurations, response headers, and affected tenants/users under security procedures.
4. **Fix the design:** separate public and private content, default to no shared caching for `/me`, and review routes carrying Cookie/Authorization.
5. **Prevent recurrence:** add tests with two principals having distinct data going through the real CDN, plus policy drift alerts.

Note that data leaks may require security, notification, and legal/contractual handling; this technical document does not replace assessment by the responsible team.

### 16.4. Post-Fix Architecture

| Endpoint | HTTP Cache | Decision |
|---|---|---|
| /products/P-100 | Browser and CDN when eligible | public, short max-age, larger s-maxage, ETag |
| /me/orders | Not stored in HTTP caches per new policy | no-store |
| /me/profile | Private cache or no-store per sensitivity | Do not use shared cache |
| /assets/* with version hash | Browser and CDN long-term | public, long max-age, immutable |

After remediation, the CDN still greatly reduces load for catalog and assets without attempting to shared-cache private data. **Good design is not turning caching on or off globally, but choosing the right scope for each representation.**

## 17. Exercise: Choosing Storage Location and Cache Headers

### 17.1. Scenario

You are designing a REST API for a ticketing platform with the following resources:

~~~text
GET  /events/{eventId}            -> public event information
GET  /events/{eventId}/seats      -> remaining seats, changing constantly
GET  /me/tickets                  -> logged-in user's ticket list
GET  /me/profile                  -> user profile
GET  /assets/poster.abc123.webp   -> image with version hash
POST /bookings                    -> create a booking
GET  /reports/public-summary      -> public report updated hourly
~~~

Clients include browsers and mobile apps; the application sits behind a CDN and an API gateway. Multiple event organizer tenants exist, though **/events/{id}** returns only public attributes while booking/ticket data depends on permissions.

**Hypothetical requirements** (for design practice, not mandatory defaults):

- Posters are immutable assets as long as the URL remains the same.
- Public event details can lag by at most 60 seconds when updated.
- Remaining seats must reflect the latest state before confirming a booking; the UI can display an indicative value and the server must still check inventory inside a transaction.
- Tickets and profiles require privacy policies; ticket data must never be stored in shared caches.
- The public report changes at most once per hour, though it can be updated manually.

### 17.2. Tasks

1. For each endpoint, choose **private cache, shared cache, no HTTP cache storage**, or an appropriate combination.
2. Propose **Cache-Control**, ETag/Vary if needed. Explain trade-offs among latency, freshness, and privacy.
3. Suppose event info varies by **Accept-Language**: what condition must be added so caches do not return the wrong language?
4. Suppose the application adds **isFavorite** to the **GET /events/{id}** response, varying per user: is the old shared cache policy still safe? Propose two fixes.
5. One customer logs out and another logs in on the same browser. Where might **/me/tickets** data remain, and how do you reduce the risk of misreading it?
6. When a poster URL has a version hash but the file is overwritten at the same URL, what happens with **immutable, long max-age**?
7. Design three security tests and three data freshness tests over a real CDN path.
8. Distinguish **Spring @Cacheable** in services from **Cache-Control** in controllers, especially when the same eventId has different data across tenants.

### 17.3. Reference Solution Guide

| Resource | Reference Policy Direction | Reason |
|---|---|---|
| GET /events/{id} | **public, max-age=30, s-maxage=60** + ETag + Vary if localized | Public with a clear staleness budget |
| GET /events/{id}/seats | **no-store**, or strict private/revalidation if advisory display only | Prevents stale copies from distorting purchase decisions; origin must check inventory on POST |
| GET /me/tickets | **no-store** | Tickets are private and sensitive data |
| GET /me/profile | **private, short max-age** or **no-store** per sensitivity | Shared cache must not store; consider shared devices |
| GET /assets/poster.abc123.webp | **public, long max-age, immutable** | URL changes when content changes; effective long-term caching |
| POST /bookings | Typically **no-store** | Creates a transaction, requires separate idempotency logic |
| GET /reports/public-summary | **public**, policy-aligned TTL, ETag, and purge workflow | Public data, may change manually |

**Explanation of remaining questions:**

- With language negotiated via Accept-Language, consider **Vary: Accept-Language** so caches distinguish representations properly.
- **isFavorite** makes the response personalized. Either split it into a user-specific endpoint, or switch the combined response to **private/no-store**; do not keep a shared cache key.
- Upon logout, account for the browser HTTP cache, app query cache, Service Worker/Cache API, and client-side storage. Choose no-store for ticket data and clear app state according to lifecycle.
- **immutable** is safe only when the versioned URL is genuinely immutable. Overwriting bytes at the same URL causes clients to keep stale content for a long time; the right approach is issuing a new URL/hash.
- Security tests include A/B calls to the same URI with different credentials, tenant/role switches, and checking Set-Cookie/Authorization through the CDN. Freshness tests include updating an event, switching language variants, and ETag revalidation after TTL.
- Internal Redis/Caffeine caches require authenticated keys and invalidation. HTTP Cache-Control neither constructs safe Redis keys nor protects booking transactions.

There is no single answer for seats and profiles: business requirements, shared devices, privacy, and freshness determine the policy. What must be proven is **staying within the staleness budget and preventing data leaks**.

## 18. Common Misconceptions and Anti-Patterns

| Misconception / Anti-Pattern | Consequence | Fix |
|---|---|---|
| "private means the response is not stored anywhere" | Browsers may still retain a copy per policy | Use **no-store** if HTTP caches must not store |
| "no-cache forbids storing" | A copy still sits in cache, merely requiring revalidation | Distinguish store from reuse |
| "max-age=0 is the same as no-store" | Cache can still keep the body and validator | Use the directive matching your goal |
| "Having Authorization means the CDN cannot cache" | Certain response directives allow shared caching per RFC | Choose **private/no-store** for private data and verify CDN behavior |
| "Set-Cookie automatically blocks caching" | Personalized responses can still be stored improperly | Configure Cache-Control and cache keys |
| "HTTPS automatically disables caching" | Browsers/CDNs can still cache HTTPS content per policy | Rely on cache directives and permissions |
| "Vary: Authorization replaces authorization" | Does not protect data if config or permissions err | Enforce permissions at origin, avoid shared caching for private payloads |
| "CDN using only URL path as key is enough" | Filters/tenants/languages may receive wrong bodies | Account for full URI, Vary, and contract variants |
| "Enable caching for every 200 GET" | Leaks /me/orders, /accounts, and multi-tenant data | Per-resource-type policies, deny-by-default for private routes |
| "Empty results do not need invalidation" | Newly created resources can remain masked by stale 404 or `items []` | TTL/revalidation/invalidation for empty results |
| "Having ETag makes the server return 304 automatically" | Clients still get full 200s if conditional logic is absent | Implement and test If-None-Match properly |
| "Purging the CDN clears browser cache too" | Browsers and app layers have independent lifecycles | Understand each layer, version URLs, and update policies |
| "@Cacheable obeys Cache-Control" | Redis/Caffeine holds stale data or uses unsafe tenant keys | Design application caching independently of HTTP caching |
| "Higher hit ratio is always better" | Boosts hit ratio by sharing wrong data or serving excessive staleness | Put safety and staleness budget first |
| "304 is an empty collection response" | Confuses conditional GET with empty data | 304 pertains to validators, not item count |
| "With no-store, no copy ever exists anywhere" | Logging systems, app state, or storage can still retain data | Govern the entire data lifecycle, not just HTTP caches |

## 19. Pre-Production Checklist for Cached REST APIs

- [ ] Endpoints classified: public, personalized, multi-tenant, sensitive, immutable.
- [ ] Identified which browsers, gateways, forward/reverse proxies/CDNs sit on the request path and which actually cache HTTP.
- [ ] Selected **private, public, no-cache, no-store, max-age, s-maxage** based on content and freshness needs; no blanket default across all routes.
- [ ] Personal/tenant data is not stored in **shared caches** without a verified protection design.
- [ ] Understood shared cache rules for requests with **Authorization**; do not rely on tokens or cookies to automatically block storage.
- [ ] Cache keys and Vary accurately reflect queries, languages, and representations; no influential data/permission parameters omitted.
- [ ] 200/304/404 responses have proper policies, including newly created resources after a cached 404.
- [ ] ETag/Last-Modified update accurately when the representation changes; conditional GET and 304 are tested.
- [ ] TTL, invalidation/purge/versioning exist for both members and related collections when data changes.
- [ ] Verified final headers **after gateway/CDN** are not overridden against the contract.
- [ ] App caches/Redis/Caffeine have proper tenant/user keys and TTL/invalidation independent of HTTP headers.
- [ ] Tested two different users/tenants hitting the same URI and verified no data leak.
- [ ] Tested logout/user switch, CORS/client caches, and offline/Service Worker if applicable.
- [ ] Verified staleness budget and behavior during origin failures or failed revalidation.
- [ ] OpenAPI documents Cache-Control, ETag, Vary, and 200/304/404 status codes where relevant.
- [ ] Monitored hit ratio, Age, latency, origin load, cost, and stale/cross-tenant incidents without excessive metric cardinality.
- [ ] Runbook documents how to purge, inspect cache keys, identify the serving layer, and roll back bad configurations.

## 20. Takeaways and References

**Private caches** are scoped to a single user agent/user; **shared caches** serve multiple users and require strict boundaries to avoid mistakenly reusing private responses. A REST response can be stored in a **browser, proxy, CDN, or application cache layer**, but **only protocol-compliant HTTP caches automatically enforce Cache-Control rules**; Redis, frontend state, and logs have their own mechanisms.

Remember three distinctions:

1. **private allows private caches to store and blocks shared caches; no-store forbids HTTP caches from storing; no-cache allows storing but requires revalidation before reuse.**
2. **max-age/s-maxage** govern freshness, **ETag/304** support revalidation, and **Vary/cache keys** support selecting the right representation; none of them replace authorization.
3. Safe caching means **the right person sees it, the right data is selected, and freshness is acceptable**—not merely a high hit ratio or reduced origin requests.

Standard references:

- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): defines shared/private caches, store/reuse, freshness, Cache-Control, Authorization, Vary, and cache validation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, status codes, conditional requests, ETag, Last-Modified, and representations.
- [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861): stale-while-revalidate and stale-if-error.
- [RFC 9211 — The Cache-Status HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9211): cache diagnostic information along the delivery path.
- [Spring Framework — CacheControl](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/CacheControl.html): API for building Cache-Control headers in Spring.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): documenting HTTP header contracts, responses, and schemas.

**Deciding where to cache is part of REST API design.** Start from data classification and audience scope, and only then choose storage scope, lifetimes, validators, and end-to-end verification across the full path.
