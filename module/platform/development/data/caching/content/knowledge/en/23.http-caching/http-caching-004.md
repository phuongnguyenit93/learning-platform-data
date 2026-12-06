# Distinguishing no-cache, no-store, private, and public

## Learning Objectives

In the **HTTP Caching** chapter of the **DATA_CACHING** module, this lesson clarifies four easily confused `Cache-Control` directives: `no-cache`, `no-store`, `private`, and `public`. This is not merely an HTTP syntax matter. One wrong header can cause a CDN to serve User A's data to User B, make browsers serve overly stale data, or send every request to origin even when the application thinks caching is enabled.

The **DATA_CACHING** module aims to reduce latency and source load while controlling **correctness, freshness, and capacity**; the HTTP cache is another tier alongside in-JVM Caffeine, shared Redis, and Spring Cache. To coordinate those tiers, you must first understand **which caches are allowed to store**, **when copies may be reused**, and **who must confirm values remain valid**.

After this lesson, you will be able to:

- Explain accurately: **`no-cache` allows storage yet requires revalidation before reuse**, whereas **`no-store` forbids storage**.
- Distinguish **`private`, which forbids shared caches from storing the response**, from **`public`, which permits shared caches to store the response** when other conditions hold.
- Identify **browser/private caches**, **proxy/CDN/shared caches**, **reverse proxies**, **origin**, and **application caches**, without conflating their scopes.
- Choose headers for **public resources, authenticated profiles, invoices, tokens, personal data, search results, fingerprinted static files**, and rapidly changing results.
- Combine directives with `max-age`, `s-maxage`, `must-revalidate`, `ETag`, `Last-Modified`, `Vary`, `Age`, and conditional requests.
- Describe the **GET → cached response → revalidation → 304 Not Modified or 200 OK** path and understand source-load reduction limits.
- Configure HTTP cache policies in Spring MVC/`ResponseEntity`, inspect headers after middleware/security filters, and understand that `@Cacheable` **does not emit** HTTP cache headers automatically.
- Test with `curl`, MockMvc, and through CDN/browsers, measuring hit/miss, 304 ratio, origin QPS, p95/p99, bytes saved, and data leak incidents.
- Determine when **purge/invalidation/versioning** is needed instead of relying solely on TTL, especially for resources needing immediate permission revocation or updates.

## 1. Three Places Caches Can Appear on an HTTP Path

A `GET /catalog/products/SKU-123` request may pass through several tiers:

```mermaid
flowchart LR
    A[Browser / private cache] --> B[CDN or proxy / shared cache]
    B --> C[Origin: Spring Boot API]
    C --> D[Caffeine L1]
    D --> E[Redis L2]
    E --> F[(Database / origin API)]
```

Each tier has **its own keys, lifetimes, and storage permissions**.

| Tier | Who shares the data? | Common mechanism | Scope of `Cache-Control` |
| --- | --- | --- | --- |
| Browser HTTP cache | Typically tied to one browser/user | HTTP caching, disk/memory | **Governed** by response/request HTTP cache directives |
| CDN/shared proxy | Multiple clients or users | Reverse proxy, edge caching | **Governed** by HTTP directives and CDN configuration |
| Spring application | Server calls within a JVM or cluster | Spring Cache abstraction | **Not directly controlled** by HTTP response headers |
| Caffeine L1 | One JVM/pod | Native Java cache | Caffeine's own TTL/eviction |
| Redis L2 | Multiple pods/services | Redis keys, EXPIRE, maxmemory | Redis's own TTL/eviction |
| Database | Authoritative source | Transactions, versions | Not an HTTP cache |

If a response emits `Cache-Control: no-store`, browsers and shared HTTP caches must obey HTTP semantics. However, a `@Cacheable` entry in Spring or a Redis key **does not vanish** just because the controller returned that header.

**HTTP Cache-Control is an HTTP cache-tier contract, not a command purging all caches inside the backend.**

### 1.1. Two Axes to Separate

A response raises two independent questions:

1. **May it be stored?** And if so, in browser/private caches only or also in CDN/shared caches?
2. **May it be reused immediately?** Or must origin be contacted to validate before use?

The `private`/`public` directives primarily address **storage scope**; `no-cache` addresses **reuse conditions**; `no-store` **prohibits storage**.

## 2. Quick Comparison Table of the Four Directives

| Response directive | May browser/private cache store? | May CDN/shared cache store? | Reuse without validation? | Primary meaning |
| --- | --- | --- | --- | --- |
| `no-cache` | **May** | **May**, if no other rule forbids | **No**; must revalidate successfully | Storable, yet every reuse must check |
| `no-store` | **Must not** per HTTP cache semantics | **Must not** | No valid stored response to reuse | Do not store request/response as cache |
| `private` | **May** | **Must not** | May, if fresh and no other restriction applies | Private caching only |
| `public` | **May** | **May** per other rules | May if fresh and no other restriction applies | Allows response sharing via shared caches |

**Easiest to remember:**

- `no-cache` **does not mean** "do not cache."
- `no-store` **does not mean** "store only in browser."
- `private` **does not mean** "data is encrypted" or "stored nowhere."
- `public` **does not mean** "everyone is authorized to read it" or "CDN is guaranteed to store it."

When a response carries multiple directives, evaluate **all of them**: `public, no-cache` allows shared caches to store yet forces revalidation before reuse; `private, max-age=60` allows browsers to store and use for 60 seconds yet prohibits shared cache storage.

## 3. `no-cache`: Storable, Yet Unusable Without Revalidation

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-cache
ETag: "product-v42"

{"sku":"SKU-123","sourceVersion":42}
```

An HTTP cache **may store** the response and body. However, when a subsequent request wants to use that stored response, the cache **must not reuse it without successful validation with origin** per `no-cache` semantics.

If validators such as `ETag` or `Last-Modified` exist, it can send a **conditional request** to avoid re-downloading the body when unchanged.

### 3.1. Timeline When Content Does Not Change

```text
T0   Browser GET /products/SKU-123
     Origin -> 200 OK, ETag "product-v42", Cache-Control: no-cache
     Browser may store body v42 and ETag.

T1   Browser GETs /products/SKU-123 again
     Browser -> If-None-Match: "product-v42"
     Origin -> 304 Not Modified
     Browser reuses stored body after successful validation.

T2   Browser GETs again, source is now v43
     Browser -> If-None-Match: "product-v42"
     Origin -> 200 OK, ETag "product-v43", new body
     Browser updates stored response per HTTP caching rules.
```

If **no suitable validator** is present, the cache cannot assume the body is still valid; it must generally fetch a new response from origin rather than reusing the entry under `no-cache`.

### 3.2. What `no-cache` Helps With and What It Does Not

**Can help:**

- Avoids retransmitting large bodies when content is unchanged: requests still hit origin, yet `304` responses carry no representation body.
- Reuses stored payloads once validators are verified.
- Prevents serving stale data purely by TTL without contacting origin.

**Does not automatically help:**

- Completely eliminating requests to origin.
- Making origin revalidation cheap; if the server still queries expensive DB tables to compute the ETag, source cost remains high.
- Guaranteeing fresh source data if origin reads stale Caffeine/Redis without checking versions.
- Keeping sensitive data off disk caches; **`no-cache` still permits storage**.
- Guaranteeing read-after-write if origin/replicas have not seen the new commit yet.

### 3.3. When to Choose `no-cache`?

Suitable for representations that **are permitted to be stored** yet must be verified on use, such as configuration documents or HTML outputs with stable validators needing version checks on every reuse.

If content contains **tokens, highly sensitive data, or must not reside on the device**, choose `no-store` instead of hoping `no-cache` prevents storage.

## 4. `no-store`: Must Not Be Stored as an HTTP Cache Entry

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"oneTimeCode":"[REDACTED]"}
```

For compliant HTTP caches, `no-store` instructs them **not to store any part of the associated request/response** for cache serving. This suits data that poses risks if persisted on browser disk or in shared caches.

### 4.1. Content That Typically Requires no-store

- Refresh tokens / one-time tokens, verification codes, password reset info.
- Payment details or personal data with non-storage requirements.
- Financial/medical records under strict security policies.
- Responses containing secrets or credentials.
- Access-controlled results that must be checked and never retained on the device per contract.

**Not every authenticated endpoint strictly requires `no-store`.** A non-sensitive profile might be privately cached per product policy. For sensitive data, however, `no-store` is the conservative choice to **minimize HTTP cache persistence**.

### 4.2. Limitations of no-store

`no-store` is not an absolute security mechanism:

- It does not mean browsers won't hold data in runtime memory, the active tab, devtools, history, or non-HTTP-cache mechanisms.
- It does not delete copies cached **before** the server started sending `no-store`.
- It does not guarantee deletion from logs, analytics, disk swap, misconfigured proxies, or Service Workers manually persisting data outside HTTP caches.
- It does not replace authentication/authorization, TLS, data minimization, or data deletion policies.
- It does not clear data already cached in server-side Caffeine/Redis/DB.

If a CDN previously cached a sensitive response due to a wrong header, **merely changing the header at origin is not enough**. You must **purge/invalidate stored objects, audit cache keys and access controls**, and treat it as a security incident.

### 4.3. Should You Send `no-cache, no-store` Together?

In most cases, `no-store` already conveys the intent **not to store**. Adding `no-cache` provides no extra storage protection in terms of core semantics; it appears in some compatibility/security configs yet often confuses readers.

If the sole requirement is **do not store**, `Cache-Control: no-store` is clearer. If complex legacy browser/client compatibility is required, verify actual behavior instead of combining headers out of habit.

## 5. `private`: Only Browser/Private Caches May Store

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60

{"displayName":"User A","unreadCount":12}
```

Under HTTP caching semantics:

- **Shared caches** like CDNs/reverse proxies shared across users **must not store** the response because of `private`.
- **Private caches** like browser caches **may store** and reuse it while fresh under other directives.
- With `max-age=60`, the browser may reuse it within that freshness window without contacting origin, absent other constraints.

### 5.1. Private Does Not Mean "Always Fresh"

```text
T0     User A reads /me/notifications, unreadCount=12
       Cache-Control: private, max-age=60

T+10s  Server updates unreadCount=13

T+20s  Browser may still serve stale 12 from private cache
       because the entry is still fresh per cache policy.
```

If business logic needs immediate updates, configure proper TTLs, validators/revalidation, client refreshes, or invalidation. `private` only dictates **who may store**, not forcing fresh server requests.

### 5.2. Private Does Not Mean "Strictly Confidential"

Browsers may still write to disk/cache depending on configuration. Other users on shared devices, browser profiles, or cache-inspection tools may be able to read data depending on the environment.

If contracts forbid local HTTP cache storage, use **`no-store`**, not just `private`.

### 5.3. Does `private, no-cache` Make Sense?

Yes. Example:

```http
Cache-Control: private, no-cache
ETag: "profile-v27"
```

Meaning:

- Shared CDNs must not store.
- Browsers may store the representation.
- Browsers must revalidate before reusing.

Appropriate when data may reside locally on the device yet needs version verification with origin on every reuse.

### 5.4. When Is private Insufficient?

If User B shares the **same browser profile** with User A after A logs out, private caching does not automatically partition by account across all apps. Never rely on `private` in place of logout cleanup, authentication, and proper URL/cache-key design. High-risk data should use `no-store` and proper revocation protocols.

## 6. `public`: Permits Shared Cache Storage, Not Universal Read Access

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
ETag: "catalog-page-v23"

{"category":"keyboards","products":[...]}
```

Meaning:

- The response is **permitted to be stored in shared caches** if no other HTTP conditions forbid it.
- While fresh, shared caches may serve multiple equivalent requests without calling origin.
- Browsers may also store it if appropriate.
- CDNs can save bandwidth, latency, and origin QPS for **genuinely public data**.

### 6.1. Public Is Not an Order Forcing the CDN to Cache

A CDN may still decline to store due to:

- Cache key/route/provider rules.
- Oversized responses or ineligible statuses/methods.
- Other headers forbidding storage or forcing revalidation.
- `Vary` mismatches.
- Too-short TTLs or limited cache capacity.
- Cookies/auth/configs triggering provider-specific cache bypasses.

Therefore, **having `public` does not guarantee seeing `X-Cache: HIT`**. Verify actual provider behavior.

### 6.2. Public Can Leak Data If Misapplied

Dangerous:

```http
GET /me/orders
Authorization: Bearer <user-token>

HTTP/1.1 200 OK
Cache-Control: public, max-age=600

{"orders":[... User A's private data ...]}
```

`public` can **permit shared caches to store a response that must not be shared**, even in some `Authorization` contexts. If the CDN uses a cache key lacking the right security scope, User B may receive A's response.

**Never attach `public` just to "raise hit rate" on authenticated endpoints.** First prove the payload is identical for every caller sharing the cache key and holds zero private data; design safe authorization and cache keys.

### 6.3. Suitable Resources

- Static files with content hashes in URLs.
- Non-personalized public catalogs.
- Public documentation and public product images.
- Public API responses with clear freshness/variants.
- Anonymous endpoints whose output is truly identical per language/encoding.

## 7. Viewing the Four Directives Along Two Independent Axes

```text
                           MAY IT BE STORED?
                                  |
            +---------------------+---------------------+
            |                                           |
      DO NOT STORE                                   STORABLE
        no-store                                        |
                                        +---------------+---------------+
                                        |                               |
                                PRIVATE BROWSER                    SHARED CDN
                                    private                          public
                                        |                               |
                             +----------+----------+        +-----------+---------+
                             |                     |        |                     |
                        Reusable             Must revalidate Reusable       Must revalidate
                       when fresh               no-cache    when fresh         no-cache
```

This diagram is a **mental model**, not a replacement for full HTTP caching rules: directives can combine, a response lacking `private`/`public` may still be cached by default depending on method/status/headers/auth, and other directives alter storage/reuse conditions.

### 7.1. Which Pairs Belong to the Same Category?

- `no-store` opposes **storage**.
- `no-cache` governs **reuse** via validation.
- `private` prohibits **shared storage**.
- `public` enables **shared storage**.

Hence you cannot call `no-cache` a "lighter" version of `private`: they answer **two different questions**.

### 7.2. Valid Combinations

| Header | Browser | Shared cache | Reuse |
| --- | --- | --- | --- |
| `Cache-Control: no-cache` | May store | May store if other rules allow | Must revalidate |
| `Cache-Control: no-store` | Must not store per HTTP cache | Must not store | Do not reuse stored objects |
| `Cache-Control: private, max-age=60` | May store | Prohibited from storing | Browser may reuse for 60s while fresh |
| `Cache-Control: public, max-age=300` | May store | May store | Reuse while fresh |
| `Cache-Control: public, no-cache` | May store | May store | Both shared/private must revalidate |
| `Cache-Control: private, no-cache` | May store | Prohibited from storing | Browser must revalidate |
| `Cache-Control: private, no-store` | Must not store | Must not store | `no-store` precludes storage |

**Note:** combining `public, private` sends contradictory signals about shared storage and should be **avoided**. A cache policy should state clear intent with minimal redundant or conflicting directives.

## 8. Same Name, Yet Request Cache-Control and Response Cache-Control Differ

The examples above are **response directives** sent by origin. Clients can also send **request directives**:

```http
GET /catalog/products/SKU-123 HTTP/1.1
Host: api.example.test
Cache-Control: no-cache
```

When a client sends `no-cache` in a request, it instructs caches **not to use a stored response to satisfy the request without successful validation with origin**. That does not automatically delete the cache entry.

### 8.1. Request `no-store`

```http
Cache-Control: no-store
```

On a request, `no-store` instructs caches **not to store the request or corresponding response**. It **is not a command to purge previously stored responses**, and satisfying a request from an existing entry follows specific standard semantics.

If the server does not want responses stored, it must emit **response `Cache-Control: no-store`**; do not expect browsers to send `no-store` requests on their own.

### 8.2. Request `max-age=0`

```http
Cache-Control: max-age=0
```

The client asks for a response whose age does not exceed 0 seconds under freshness constraints. This commonly triggers revalidation/refetching, yet is **not identical** to request `no-cache` in all cases, particularly around timing boundaries and other cache conditions.

Do not equate "user clicked reload" with "cleared the cache" or "bypassed every server cache tier."

### 8.3. Pragma: no-cache

```http
Pragma: no-cache
```

A historical HTTP/1.0 compatibility mechanism often seen on requests. For new designs, use **`Cache-Control`** as the primary source of semantics; `Pragma` does not replace `Cache-Control: no-store` on secure responses.

## 9. Freshness: `max-age` and `Age` Answer Another Question

A response may be permitted to be stored, raising the next question: **how long does it stay fresh?**

```http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 03:00:00 GMT
Cache-Control: public, max-age=120
Age: 40
```

Simplified model:

```text
freshness_lifetime = 120 seconds
current_age        ≈ 40 seconds (per Age and valid age estimate)
remaining          ≈ 80 seconds
```

In real HTTP caching, response age calculation considers `Date`, `Age`, transmission delay, and receipt time; **`120 - Age`** is merely quick intuition when data is consistent.

### 9.1. A Fresh Response Does Not Mean the Source Has Not Changed

```text
T0     CDN caches Product v41, max-age=120s.
T+20s  Database commits Product v42.
T+30s  CDN can keep returning v41 since response is still fresh.
```

HTTP freshness does not track database commits automatically. If the SLO demands seeing v42 within 2 seconds, `max-age=120` without invalidation/revalidation will fail.

### 9.2. Expired Freshness Does Not Necessarily Delete the Entry

A **stale** response can remain stored in cache. The cache can revalidate; `304` allows reusing the stored body after appropriate validation.

Do not conflate:

- **Storage retention:** bytes still in cache.
- **Freshness:** reusable without revalidating.
- **Eviction:** entry dropped due to capacity.
- **Invalidation:** cache/edge actively purged or version-switched.

### 9.3. What If max-age Is Absent?

`public`/`private` do not specify a TTL by themselves. Caches may use `Expires` or heuristic freshness for eligible responses per HTTP rules and provider policy.

If a system needs strict staleness bounds, **configure explicit freshness** and test it. Never assume a response lacking `max-age` will never cache—or will cache forever.

## 10. Conditional GET: ETag, If-None-Match, and 304

With `no-cache`, validation is the centerpiece. Sequence example:

```mermaid
sequenceDiagram
    participant B as Browser HTTP cache
    participant C as CDN/shared cache
    participant O as Spring origin
    B->>C: GET /catalog/SKU-123
    C->>O: GET /catalog/SKU-123
    O-->>C: 200 OK, ETag "v42", no-cache, body v42
    C-->>B: 200 OK, ETag "v42", body v42
    Note over B,C: May store body, yet must revalidate before reuse
    B->>C: GET with If-None-Match "v42"
    C->>O: Conditional GET / If-None-Match "v42"
    O-->>C: 304 Not Modified
    C-->>B: 304 or metadata-updated response per cache behavior
    Note over B: After successful validation may use stored body v42
```

Exact traversal across browser and CDN may be optimized/adjusted per request and cache state, yet the core principle holds: **validators** let you confirm whether a representation changed without necessarily re-downloading the body.

### 10.1. ETag Validates Representations, Not "Having ETag Means Cache Is Correct"

```http
ETag: "product-v42-vi-VN-json"
```

An ETag can tie to:

- Source version.
- Representation/projection version.
- Locale/content encoding.
- Response schema/version.
- A byte hash when appropriate.

**Never use `sourceVersion` alone as ETag** if the body depends on other data (translations, currency pricing, feature flags) that can change while the product's `sourceVersion` has not.

Strong and weak ETags have different comparison semantics. For example, `W/"v42"` is a weak entity tag; servers/frameworks must follow HTTP validator rules rather than arbitrary string equality.

### 10.2. 304 Returns No Representation Body

If the validator matches under HTTP conditions:

```http
HTTP/1.1 304 Not Modified
ETag: "product-v42"
Cache-Control: no-cache
```

The `304` response **carries no representation body**. The cache updates the stored response's metadata per rules and reuses the existing body. `304` **does not mean** the database was not read; the server may still have queried an authoritative version to verify whether the ETag still matches.

### 10.3. Last-Modified and If-Modified-Since

```http
Last-Modified: Sat, 05 Dec 2026 03:00:00 GMT
```

Client can send:

```http
If-Modified-Since: Sat, 05 Dec 2026 03:00:00 GMT
```

Timestamps have limits in resolution, clock accuracy, and multiple changes within the same interval. For versioned responses with reliable ETags, `If-None-Match` is generally a clearer validator of representation version.

**When a request contains both `If-None-Match` and `If-Modified-Since`, HTTP defines precedence rules**; never combine them with ad-hoc "both must pass" logic.

## 11. `Vary`: Two Requests to the Same URL May Not Share a Response

A public response may differ by:

- `Accept-Language`.
- `Accept-Encoding`.
- Media type via `Accept`.
- A controlled variant-selecting header.

Example:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Vary: Accept-Language
Content-Language: vi
```

A shared cache must inspect the `Accept-Language` request header per `Vary` when deciding whether a stored response fits a subsequent request.

### 11.1. If Vary Is Missing

```text
User A: Accept-Language: vi -> Vietnamese body
CDN cache key uses URL only
User B: Accept-Language: en -> risks receiving Vietnamese body
```

For responses with variants, design cache keys/`Vary` properly, or use explicit distinct URLs like `/vi/products/...`.

### 11.2. Vary Is Not an Authorization System

`Vary: Cookie` or `Vary: Authorization` can generate many cache variants and some CDNs have special handling, yet **it is not an automatic guarantee against data leaks**. Cookies/tokens change often and explode cardinality; a misconfigured cache key or bypass can still leak data.

If a response holds profile/order/user-specific fields, **`private` or `no-store`** is far clearer and safer than marking it `public` and trying to turn every cookie into a cache key.

### 11.3. Vary and ETag Must Align

If one URL serves Vietnamese JSON and English JSON, ETags should represent each representation's version accurately. Never return `304` for one variant when the cache holds the body of another variant.

Tests must cover **locale, encoding, scope, and key matching**.

## 12. Authorization: Shared Caches Have Special Rules, Never Assume Safe

A request:

```http
GET /api/catalog HTTP/1.1
Authorization: Bearer <token>
```

Having an `Authorization` header restricts shared caching under **HTTP caching rules**; however, response directives such as `public`, `s-maxage`, or `must-revalidate` can create exceptions allowing shared caches to process the response if standard conditions hold.

### 12.1. Trap: "Authorization Is Present, So the CDN Definitely Won't Cache"

False. Never rely solely on a bearer token being in the request to claim a CDN will never store it. A server accidentally emitting:

```http
Cache-Control: public, max-age=300
```

on a private response can open the door to dangerous shared caching.

**Application rule:** if a response depends on user identity/permissions, maintain an explicit security scope and cache policy; for sensitive data, **`Cache-Control: no-store`** is generally the safe choice, while less sensitive data may use `private` per policy.

### 12.2. Public Authenticated Content Can Be a Valid Exception

For instance, an API requiring an API key for quota while returning the **exact same public document** to every caller. Public caching can be designed if:

- The payload is genuinely identical within the cache key and contains no caller information.
- Authentication/authorization/quota runs at the proper boundary or edge before serving.
- Caching does not bypass audit/entitlement requirements.
- Headers/cookies/user-specific metadata do not make the response private.
- CDN cache key, invalidation, and provider behavior are verified.

**Do not assume that because content is public, bypassing authentication requirements along the delivery path is acceptable.** You may need private responses or edge auth before cache hits.

### 12.3. Cache-Control Does Not Replace Authorization

`private`/`no-store` only govern HTTP caching; neither **authenticates users**. An origin returning a private document to an unauthorized user is still broken even if it sends `no-store`.

## 13. Set-Cookie, Cookie, and Personalized Responses

A response containing:

```http
Set-Cookie: sessionId=...; Secure; HttpOnly; SameSite=Lax
```

requires extreme care if shared caching is considered. `Set-Cookie` **is not always a standard HTTP directive automatically forbidding caching everywhere**, though many CDNs/proxies apply dedicated bypass rules; cookies can signal a private or user-varying response.

### 13.1. Dangerous Scenario

```text
GET /home
User A receives greeting "Hello A" and a personal Set-Cookie.
Origin sends Cache-Control: public, max-age=600.
CDN caches response without differentiating users.
User B risks receiving A's greeting/metadata.
```

Required actions:

- Separate public and personalized content into distinct endpoints/components.
- Never shared-cache responses containing private cookies/sessions/tokens.
- Use `private` or `no-store` for user-dependent responses.
- Verify how the CDN strips/avoids storing `Set-Cookie` under real rules, rather than assuming "the CDN surely knows."
- Audit which request headers/variants enter the cache key and which headers travel with cached responses.

### 13.2. Public Shell and Private Data Endpoints

A safer pattern:

```text
GET /assets/app.4f7c.js        -> public, very long max-age, immutable
GET /catalog/categories       -> public, moderate max-age
GET /me/profile               -> private or no-store
GET /me/orders                -> no-store if data is sensitive
```

Browsers fetch static/public content from the CDN, while private data is served per session/token along the proper path.

## 14. Putting `max-age`, `s-maxage`, and `must-revalidate` in Their Proper Roles

The four core directives frequently appear alongside freshness directives.

| Directive | Primary meaning | Key note |
| --- | --- | --- |
| `max-age=N` | Freshness lifetime by response age | Applies to eligible caches under HTTP rules |
| `s-maxage=N` | Freshness lifetime for **shared caches** | Can enable shared-cache conditions on authenticated responses; use caution |
| `must-revalidate` | Once stale, must not be reused without successful validation | Does not block use while response is still fresh |
| `no-cache` | Must not reuse stored response without successful validation | Even while the author might assume "TTL remains" |
| `stale-while-revalidate=N` | Supporting caches may serve stale within window during revalidation per extension policy | Does not replace auth and should not override `no-cache` |
| `immutable` | Hints representation does not change during freshness lifetime | Ideal for content-hashed URLs |

### 14.1. Example Where Browser and CDN Have Different TTLs

```http
Cache-Control: public, max-age=60, s-maxage=600
```

- Browser/private caches can treat the response as fresh for roughly **60 seconds**.
- Shared caches can treat it as fresh for roughly **600 seconds** per `s-maxage` when other conditions hold.

Use for public data where longer CDN freshness is safe. **Do not use for data needing near-real-time visibility** without purge/versioning contracts.

### 14.2. `max-age=0` Is Not `no-store`

```http
Cache-Control: max-age=0
```

It makes the response stale immediately by freshness lifetime, yet **does not prohibit storage**. Caches can still keep the body to revalidate.

`no-store` prevents storage; `max-age=0` merely sets low freshness. These are two different mechanisms.

### 14.3. How Does `max-age=0, must-revalidate` Differ from `no-cache`?

Both give the impression of "needs checking," yet their semantics are not strictly identical. `max-age=0` makes the response stale almost immediately; `must-revalidate` governs reuse once stale. `no-cache` directly forces validation before reusing a stored response.

If the goal is "every reuse of a stored response must validate," use **`no-cache`** to express that clearly. If the goal is "fresh for N seconds, then mandatory validation," choose `max-age=N, must-revalidate`.

### 14.4. Stale-while-revalidate Is Not Safe by Default

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

In supporting caches, a stale response may be served for an extra window while background revalidation runs. Good for latency, yet **can widen the stale data window**.

Never use it for authorization, payments, or decision-time pricing when business prohibits staleness; never assume this extension behaves uniformly across all browsers/CDNs.

## 15. Choosing Policies by Endpoint Type

| Endpoint/resource | Suggested starting header to evaluate | Why |
| --- | --- | --- |
| Content-hashed JS/CSS files | `public, max-age=31536000, immutable` | URL changes when content changes; high reuse |
| Public product images with versioned URLs | `public, max-age=86400` or longer if fingerprinted | CDN saves bandwidth |
| Periodically updated public catalog | `public, max-age=60, s-maxage=300` | Shared cache absorbs requests; verify stale SLA |
| Public documents checked every time | `public, no-cache` + `ETag` | Stores body yet revalidates |
| Non-sensitive user profile | `private, max-age=30` if policy allows | Browser-only storage, short stale window |
| Profile always needing validation | `private, no-cache` + validator if storage allowed | Browser stores yet revalidates |
| Sensitive invoices/billing | `no-store` | Never stored in HTTP caches |
| OTPs, reset tokens, credentials | `no-store` | Reduces risk of retaining secrets |
| Rapidly changing public search results | `public, max-age=10` + proper `Vary`/keys | Short TTL balancing freshness and QPS |
| User/role-personalized responses | `private` or `no-store` per risk | Prevents mis-sharing through CDN |
| Internal health/status with sensitive details | `no-store` where appropriate | Avoids caching sensitive status output |
| Stable public redirects | Set freshness per contract | Redirects can also be cached; test them |

**These are starting points by risk profile, not fixed headers for every project.** Actual TTLs depend on change frequency, acceptable staleness, purge mechanisms, permissions, cache keys, and measurements across origin/CDN/browser.

### 15.1. Status Codes Also Affect Cacheability

Do not look only at `Cache-Control`. HTTP also applies rules based on:

- Method (`GET`/`HEAD` being typical).
- Response status and cacheability under default/explicit policies.
- Authorization, validators, and metadata.
- Cache provider behavior.

Responses like `404` or redirects can be cached under specific conditions, making "not found" or old redirects persist longer than expected. For rapidly changing endpoints, set explicit policies for **both error and success responses**.

### 15.2. Write APIs

`POST/PATCH/DELETE` should not be treated like normal read-caching paths. Writes must execute with authentication/authorization, transactions, and invalidation. Never treat caching a write response as a "substitute" for updating the source.

If a write response contains sensitive details, apply an appropriate HTTP policy to that response; yet **cache-control does not create transactions**.

## 16. Spring MVC: Emitting Cache-Control via ResponseEntity

Spring Boot/Java example returning a **truly public** category list without cookies or user-specific content:

```java
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PublicCatalogController {
    private final PublicCatalogService catalogService;

    public PublicCatalogController(
            PublicCatalogService catalogService) {
        this.catalogService = catalogService;
    }

    @GetMapping("/catalog/categories")
    public ResponseEntity<CategoryListView> categories() {
        CategoryListView body = catalogService.listPublicCategories();

        return ResponseEntity.ok()
                .cacheControl(
                    CacheControl.maxAge(Duration.ofSeconds(60))
                            .cachePublic())
                .body(body);
    }
}
```

`PublicCatalogService`/`CategoryListView` are illustrative application types. This method expresses the equivalent intent of:

```http
Cache-Control: max-age=60, public
```

Token order may vary because directive order in the header does not alter core business semantics.

### 16.1. A Sensitive Endpoint with no-store

```java
@GetMapping("/me/billing")
public ResponseEntity<BillingView> billing(
        java.security.Principal principal) {

    BillingView body = billingService.readFor(
            principal.getName());

    return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(body);
}
```

Intended header:

```http
Cache-Control: no-store
```

The controller layer must still be protected by proper authentication/authorization. The `no-store` header **does not replace** `billingService` checking whether the caller is authorized to view the data.

### 16.2. Private with Short Freshness

```java
@GetMapping("/me/preferences")
public ResponseEntity<PreferencesView> preferences(
        java.security.Principal principal) {

    PreferencesView view = preferencesService.readFor(
            principal.getName());

    return ResponseEntity.ok()
            .cacheControl(
                CacheControl.maxAge(Duration.ofSeconds(30))
                        .cachePrivate())
            .body(view);
}
```

Intent: browsers may store for up to ~30 seconds of freshness; CDNs/shared caches must not store. If logout/revocation demands tighter security than that stale window, consider `no-store` or altering the contract.

### 16.3. No-cache in Spring

```java
@GetMapping("/public/config")
public ResponseEntity<PublicConfigView> config() {
    PublicConfigView view = configService.currentPublicConfig();

    return ResponseEntity.ok()
            .cacheControl(CacheControl.noCache())
            .body(view);
}
```

To get bandwidth savings when unchanged, you also need a **validator** like `ETag`/`Last-Modified` properly generated for the representation.

**Merely calling `CacheControl.noCache()` does not make Spring compute ETags and return `304`.** Conditional request handling must be implemented/registered with the appropriate framework facility.

## 17. Spring: Generating ETags and Handling Conditional GET per Contract

A response can use an ETag based on the **representation version**. Conceptual example:

```text
GET /catalog/products/SKU-123
  -> load or cheaply determine sourceVersion + projectionVersion
  -> generate ETag "product-SKU-123-v42-vi"
  -> If-None-Match matches?
       yes -> 304 Not Modified (no body)
       no  -> 200 OK + body + ETag
```

### 17.1. Example Using WebRequest.checkNotModified

```java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.context.request.WebRequest;
import java.time.Duration;

@GetMapping("/catalog/products/{sku}")
public ResponseEntity<ProductView> getPublicProduct(
        @PathVariable String sku, WebRequest request) {

    ProductView snapshot = productService.getPublicSnapshot(sku);
    String etag = "\"product-" + sku
            + "-v" + snapshot.sourceVersion() + "\"";

    CacheControl policy = CacheControl.maxAge(
            Duration.ofSeconds(30)).cachePublic();

    if (request.checkNotModified(etag)) {
        return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                .cacheControl(policy)
                .eTag(etag)
                .build();
    }

    return ResponseEntity.ok()
            .cacheControl(policy)
            .eTag(etag)
            .body(snapshot);
}
```

**This is a conceptual example for synchronous Spring MVC.** Verify how your actual Spring version handles conditional requests and response headers in controllers/filters (avoiding accidentally adding a body to `304` or emitting inconsistent metadata).

Important limitations:

- `productService.getPublicSnapshot` in this example still runs before deciding `304`. Thus **you cannot claim all database queries were avoided**.
- If the representation also depends on `locale`, `currency`, `schemaVersion`, categories, or other pricing indices, the ETag must reflect those dependencies.
- If the body contains per-request fields like `requestId`, an ETag based only on product version is insufficient.
- Test ETags together with `Vary`, multiple validators, and weak ETags.
- If HTTP security filters/middleware exist, inspect the **final wire response**, not just controller code.

### 17.2. ShallowEtagHeaderFilter Does Not Automatically Make Origin Cheap

Spring provides an ETag filter over response bodies under some configurations. If the filter lets the controller/repository **build the entire body first and then hashes it**, it saves network transfer on `304` yet **does not avoid body construction cost**.

If the goal is cutting database load during revalidation, use a **cheap version lookup** or an origin cache with proper `sourceVersion`/freshness to decide quickly without rebuilding the whole snapshot.

## 18. Spring @Cacheable and HTTP Cache-Control Are Two Independent Mechanisms

Example:

```java
@Cacheable(cacheNames = "publicCatalog", key = "#p0")
public CategoryListView listPublicCategories(String locale) {
    return repository.loadLocalizedCategories(locale);
}
```

This is a **Spring method cache**. Using `CaffeineCacheManager` or `RedisCacheManager`, it caches results inside the backend server. It does not automatically:

- Attach `Cache-Control: public` to the HTTP response.
- Know whether the response contains PII or `Set-Cookie`.
- Handle ETag/304.
- Purge the CDN when Spring evicts a cache entry.
- Synchronize TTLs across browsers, CDN, Caffeine, and Redis.

Conversely, a controller can send `Cache-Control: no-store` while its body still comes from a Caffeine method cache if the application chooses.

### 18.1. An Illustrative Multi-Tier Policy

```text
Public catalog:
  Browser HTTP: max-age=30
  CDN shared:  s-maxage=120
  Caffeine L1: expireAfterWrite(20s)
  Redis L2:    SET EX 60
  Source SLA:  never stale > 120s or event-purged
```

**These TTLs are purely hypothetical for discussion** and do not prove the freshness SLO on their own: the CDN could hold a snapshot fetched from an already-stale Caffeine/Redis entry.

### 18.2. "Each Tier's TTL Shorter Than the Freshness SLA" May Not Be Enough

Suppose Redis L2 holds v41 from T0, the CDN fetches v41 at T+50s and assigns a fresh `s-maxage=120`. If the source hard deadline for v41 is T+120s, the CDN may serve v41 until T+170s, violating the contract.

Required:

- Propagate **remaining hard freshness TTL** when promoting snapshots to upstream tiers.
- Purge/invalidate the CDN on source changes when required by SLAs.
- Use versioned URLs/keys or suitable validators.
- Verify end-to-end stale windows rather than checking each configured TTL in isolation.

### 18.3. HTTP no-store Does Not Reduce Server Invalidation Needs

A user may receive HTTP `no-store` while `@Cacheable` still reads from a shared Redis L2 to obtain snapshots. If Redis is stale, the response is still wrong. HTTP cache security and server data freshness must be managed **simultaneously yet independently**.

## 19. CDN and Proxies: Never Configure "public" by Guesswork

A CDN can add/alter cache behaviors depending on the provider. Typical factors:

- Cache keys: path/query/selected headers/cookies.
- Cache policies by route, status code, and content type.
- Header precedence between origin and CDN rules.
- Handling of `Authorization`/`Set-Cookie`.
- `Vary` and content negotiation.
- Purge APIs, tag-based invalidation, URL versioning.
- Stale serving when origin is unavailable.
- Cache status/diagnostic headers (provider-specific).

### 19.1. Rules to Prevent Leaks

Before allowing shared caching on a response, verify:

1. Is the **payload truly identical** for every request sharing the same cache key?
2. Are there any cookies, tokens, user IDs, or PII in the body/headers?
3. Where must authentication/authorization run before a shared cache serves a HIT?
4. Are headers affecting representation cleanly separated via URL/key/`Vary`?
5. Does the CDN override origin `Cache-Control`?
6. Do TTLs and purges satisfy freshness/permission revocation?
7. Could 401/403/404/500 errors be mistakenly cached?
8. Have you tested with **two different accounts** once the cache is warm?

**If isolation cannot be proven, never enable shared caching just to raise hit rates.** Choose `private`/`no-store` or refactor into shared public parts plus separate private parts.

### 19.2. Cache Status Headers Are Diagnostic Aids, Not Fixed Standards

Some CDNs emit `X-Cache`, `CF-Cache-Status`, `Age`, or custom headers to report HIT/MISS/BYPASS. There is no universal provider-specific header across all CDNs.

Know your real provider, how routers/edges set cache policies, and what each header means. Never assume every response with `Age` is serving the latest database body.

## 20. Testing with curl: Reading Headers and Conditional Requests

In the examples below, `https://api.example.test` is a placeholder; when testing for real, use an endpoint in an **authorized test environment**. Never put real tokens into shared shell histories or logs.

### 20.1. Inspect Response Headers

```bash
curl -sS -D - -o /dev/null \
  "https://api.example.test/catalog/products/SKU-123"
```

Observe:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30
ETag: "product-v42"
Vary: Accept-Language
```

If the response body varies by `Accept-Language`, test at least two languages.

### 20.2. Send a Manual Conditional GET

```bash
curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "product-v42"' \
  "https://api.example.test/catalog/products/SKU-123"
```

Expected on an unchanged representation:

```http
HTTP/1.1 304 Not Modified
ETag: "product-v42"
```

If origin returns `200`, that is **not automatically a bug**: the ETag may no longer match, the route may not support conditional requests, or a cache/proxy may be transforming the representation. Inspect the content and server behavior.

### 20.3. Request Cache Revalidation

```bash
curl -sS -D - -o /dev/null \
  -H 'Cache-Control: no-cache' \
  "https://api.example.test/catalog/products/SKU-123"
```

The request directive asks caches to follow revalidation semantics. However, **a standalone `curl` command** does not reproduce browser disk caching, as plain `curl` does not maintain a shared/browser cache across invocations.

To verify browser caching, use browser DevTools. To verify CDN caching, target the edge route and inspect cache status/`Age` across multiple calls per provider.

### 20.4. Compare Two Accounts in a Test Environment

```text
1. Call /me/profile using test account A; verify no-store/private.
2. Call again via the same CDN route; observe cache status.
3. Call /me/profile using test account B.
4. Confirm body and headers contain none of A's data.
5. Log out A and test private browser cache behavior per contract.
```

**Never use real personal data** in leak tests. When a leak is detected, handle it as a security incident rather than merely lowering `max-age`.

## 21. MockMvc: Testing Cache-Control Policies in Controllers

With Spring MVC, controller tests can verify headers. The JUnit 5/MockMvc example below assumes a controller and service test fixture exist.

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

class HttpCachePolicyTest {
    private MockMvc mockMvc; // Inject or create via MockMvcBuilders.

    @Test
    void billingMustNotBeStored() throws Exception {
        mockMvc.perform(get("/me/billing")
                .principal(() -> "user-test"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("no-store")));
    }

    @Test
    void publicCatalogHasSharedCachePolicy() throws Exception {
        mockMvc.perform(get("/catalog/categories"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("public")))
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("max-age=60")));
    }
}
```

This is intentionally a **test skeleton**: instantiate/inject `MockMvc`, mock services, and wire the security context to match your real stack. Do not treat this class as runnable until `mockMvc` is initialized.

### 21.1. Test Through Security Middleware

Applications using Spring Security/filter chains may add or modify headers. Standalone controller tests may skip the production filter chain.

Therefore, include at least:

- A controller logic test (MockMvc).
- An integration test with production-like filter/security configs.
- A smoke test inspecting **actual wire responses** through the reverse proxy/CDN on deployment.

**Always verify the final headers reaching the client**, especially when frameworks apply default cache-control headers or CDNs override them.

### 21.2. Semantic Assertions Matter More Than Header Token Order

In HTTP, `public, max-age=60` and `max-age=60, public` have identical meaning. Tests should assert tokens/policy semantics rather than brittle full-string order comparisons, unless a specific format is required.

## 22. Testing ETag, 304, Age, and Vary

A test suite can construct a matrix:

| Scenario | Expectation |
| --- | --- |
| Initial request to public product | `200`, accurate body and cache policy |
| Conditional GET with matching ETag | `304` with no representation body |
| Conditional GET with stale ETag | `200` with new version/body |
| `no-cache` response with ETag | Client cache may store yet must revalidate |
| `no-store` response | Must not be stored per HTTP cache semantics |
| `private, max-age=30` | Browser may cache; shared CDN must not store |
| `public, max-age=300` | CDN may cache if other rules allow |
| `vi`/`en` locales | Never mixes representations; `Vary`/keys accurate |
| Request with `Authorization` | Shared cache never breaches security boundary |
| Response with `Set-Cookie` | CDN never mis-caches private content |
| Increasing `Age` at edge cache | Freshness computed/interpreted accurately |
| Source commit v43 | Purged/revalidated within freshness SLA |
| Logout/permission revocation | Unauthorized profile/order never served from cache |
| CDN cannot reach origin | Stale/error behavior follows contract |
| 404 for non-existent SKU | Negative HTTP cache TTL/invalidation appropriate |
| Cache purge | Old key not reused from stale edge object |
| Multiple cache tiers | Browser/CDN/Caffeine/Redis never extend source TTL improperly |
| Header overwritten by security filter | Wire response meets security policy |
| Compression/gzip variants | Appropriate `Vary: Accept-Encoding`/ETag |
| `no-cache` response lacking validator | Cache never silently reuses body |
| `no-store` added after previously `public` | Previously stored objects handled separately |

### 22.1. Testing Revalidation Beats Testing a Single GET

Seeing `Cache-Control: no-cache` on the first response **does not prove** browsers will handle conditional GETs properly. Test at least:

1. First GET returns body/ETag.
2. Second GET sends `If-None-Match`.
3. Unchanged data → `304`.
4. Changed data → `200` + new ETag/body.
5. Check stale/tenant/locale/authorization scopes.

### 22.2. Fake Clocks vs. Real CDN Testing

In unit tests, a fake `Clock` can test application version/deadline logic. However, browser/CDN cache freshness follows the HTTP cache's own implementation; you cannot validate the whole edge path using only a fake `Clock` in Spring.

Run integration/load tests in real time or against a faithful HTTP cache proxy in staging.

## 23. Protecting Data: Cache Poisoning, Cache Key Confusion, and Leaks

An HTTP cache introduces a shared storage layer accessible across users. Dangerous failure modes include:

- Private responses marked `public`.
- Cache keys omitting user/tenant when the body depends on identity.
- Omitting `Vary` for a header that alters the representation.
- CDN stripping `Authorization`, `Host`, or critical query params.
- Attacker-controlled query parameters used by origin to build the body while omitted from the CDN cache key.
- Redirects/404s/500s cached under unintended policies.
- `Set-Cookie`/`Access-Control-Allow-Origin` headers reused across wrong scopes.
- Origin sending `no-store` while a CDN rule forces caching.
- Old stored responses remaining unpurged after logout or account deletion.

### 23.1. Cache Key Confusion Example

```text
GET /products/SKU-123?currency=USD -> USD price body
GET /products/SKU-123?currency=VND -> VND price body

If the CDN key uses only path and drops query currency:
  One body can be served to the other request.
```

Ensure the **cache key contains every parameter affecting the response**, or use canonical URLs/normalization eliminating ambiguity.

### 23.2. Vary Cannot Rescue an Improperly Public Response

If a body contains private orders/entitlements, merely adding `Vary: Authorization` still leaves risks from CDN config, credential exposure, or missing edge auth checks. For sensitive documents, choose `no-store` instead of ad-hoc user-keyed shared caching.

### 23.3. Do Not Turn HTTP Response Caches into Authorization Stores

HTTP caching works well for representations, yet **access decisions** must generally be enforced by security architecture on every valid path. `Cache-Control` never replaces source-of-truth permissions, revocation, or auditing.

## 24. Relationship Between HTTP Caching and Multi-Tier Invalidation

Suppose product v41 resides in:

```text
Browser cache       -> v41
CDN edge            -> v41
Caffeine L1 Pod A   -> v41
Redis L2            -> v41
Database            -> v42 after update
```

An `@CacheEvict` on Caffeine Pod A **does not delete**:

- Device browser caches.
- CDN edges across PoPs.
- Redis L2.
- Caffeine L1 on Pods B/C/D.

Achieving post-update freshness requires an **end-to-end invalidation plan**:

1. Domain command commits v42 in the source.
2. Emit trackable/retriable events/versions as required.
3. Invalidate/conditionally update Redis/L1 within scope.
4. Purge CDN keys/tags or switch to new URLs/generations where needed.
5. For browsers, use versioned URLs, `no-cache` revalidation, or bounded freshness budgets.
6. Measure **stale served** counts and invalidation lag from source events across tiers.

### 24.1. Purge Is Not a System-Wide ACID Transaction

A CDN purge succeeding at PoP A while PoP B lags, or browsers still holding fresh copies, creates an eventual-consistency window. If business requires seeing new prices immediately, add authoritative validation at the decision point.

### 24.2. When to Use Versioned URLs?

For immutable assets:

```text
/app.css         -> hard to cache long-term if content at this URL changes
/app.2c4a.css    -> new URL when content changes; can be cached very long
```

For fingerprinted public assets, `public, max-age=31536000, immutable` is typically effective. However, the **HTML entry point** referencing new assets needs a short TTL/revalidation, otherwise browsers keep pointing to old asset versions.

### 24.3. Last-Mile Freshness

Users may view slightly stale display prices from a CDN, yet upon checkout confirmation the backend must compute prices per the authoritative source/consistency contract. Never treat an HTTP cache HIT as proof of confirmed transactional state.

## 25. Performance Optimization: Measure Bandwidth, Origin QPS, and Freshness Together

A `no-cache` response with an ETag reduces transferred bytes yet still hits origin on every reuse. A `public, max-age=300` response avoids many origin requests yet introduces a stale window.

### 25.1. Illustrative Model

Suppose a public endpoint sees 10,000 requests/minute with a 50 KiB body:

- No shared caching: origin may receive close to 10,000 requests/minute (excluding other tiers).
- `public, max-age=60`: shared caching can drop origin traffic significantly for hot URLs, depending on distinct key count, PoPs, and request distribution.
- `no-cache` + ETag: validations still run often, yet unchanged responses return `304` instead of 50 KiB bodies.
- `no-store`: no HTTP cache storage gains, yet server-side Caffeine/Redis can still optimize source access if designed properly.

**Do not calculate exact hit rates or origin QPS from TTL alone**: request distributions, cache capacity, CDN topology, request headers, and invalidation policies all matter.

### 25.2. Metrics to Track

| Metric | Operational question |
| --- | --- |
| Browser/CDN HIT/MISS/BYPASS | Is the shared policy actually taking effect? |
| `304` / conditional request rate | How much body transfer is revalidation saving? |
| Origin requests/s | Is `no-cache` keeping request load high? |
| Origin compute/database QPS | Do ETag lookups actually lower source cost? |
| Response bytes transferred | Are CDN/304 reducing network/bandwidth? |
| API p50/p95/p99 | Are clients seeing lower latency? |
| `Age` / freshness remaining | Is the cache serving within permitted limits? |
| Stale served/version lag | Are stale values violating contracts? |
| Cache key cardinality/variants | Are `Vary`/queries fragmenting the cache? |
| Edge purge/invalidation lag | Do updates reach all PoPs fast enough? |
| Redis/Caffeine L1/L2 hit rates | Are server-side tiers still effective? |
| Security/leak tests | Do cache HITs ever cross tenant/user scopes? |

### 25.3. Policy Selection Examples Based on SLOs

| Scenario | Requirement | Design direction |
| --- | --- | --- |
| Public static images | URL changes when file changes | `public` + long TTL + fingerprint |
| Public catalog | Can be stale up to 2 minutes | `public` + matching max freshness + purge if needed |
| Large public documents | Want small transfers, must check updates every time | `public, no-cache` + ETag |
| Profile page | Browser-only storage, stale ≤30s | `private, max-age=30` if policy permits |
| Responses with OTPs | Never store | `no-store` |
| Checkout pricing | Must confirm source/transaction | Never use cache HIT as final decision |
| Authorization results | Revocation must take effect fast | Do not rely on browser/shared cache; auth check at boundary |

**HTTP cache optimization must always come after data correctness and non-leakage verification.**

## 26. Common Misconceptions

| Misconception | Truth |
| --- | --- |
| "`no-cache` prohibits storing the body" | Caches may store yet must revalidate before reuse |
| "`no-store` deletes all previously stored copies" | No retroactive deletion; separate purge/cleanup needed |
| "`private` means do not cache" | Browser/private caches may store |
| "`private` means encrypted data" | No; requires TLS/security/storage policies separately |
| "`public` means everyone has read permission" | No; only permits shared caching when other rules allow |
| "`public` forces the CDN to cache" | Providers still enforce policy, capacity, header, and method constraints |
| "`Authorization` header guarantees no shared caching" | Response directives create exceptions; design carefully |
| "`Set-Cookie` prevents caching on every CDN" | Never rely on it as a universal guarantee |
| "`max-age=0` equals `no-store`" | First sets low freshness; second forbids storage |
| "`no-cache` eliminates all origin QPS" | Revalidation still sends requests to origin |
| "ETags always eliminate DB reads" | Depends on how the ETag is computed |
| "304 contains a new JSON body" | 304 carries no representation body |
| "`Vary` is an authorization mechanism" | Only matches representation variants |
| "No `max-age` means uncacheable" | Heuristic freshness applies in some cases |
| "Browser private cache safely isolates two users sharing a profile" | Never assume so |
| "`@Cacheable` automatically sets `Cache-Control`" | Spring method caches and HTTP caches are independent |
| "`Cache-Control: no-store` clears Redis" | Has no such effect on server-side caches |
| "CDN purge immediately clears browser caches" | Browser caches follow their own policies/TTLs |
| "CDN TTL < SLA guarantees source freshness" | Data may already be stale when CDN populates |
| "Testing controller headers alone suffices" | Security filters/CDNs can alter headers |
| "Just add `public` to boost hit rate" | Risks data leaks and cache poisoning |
| "Low `Age` proves origin DB is fresh" | `Age` measures HTTP response age, unaware of newer DB commits |

## 27. Safe Deployment Checklist

Before enabling HTTP caching for a response, answer:

1. **Is the representation genuinely public?** Any tokens, cookies, user-specific fields, or PII?
2. **Who is allowed to store it?** Browsers, CDNs/shared caches, or no HTTP caching at all?
3. **May it be reused without validation?** If not, choose `no-cache` and a suitable validator.
4. **If storage is prohibited, does the final response send `no-store`?**
5. **If browser-only storage is allowed, are `private` and freshness budgets set properly?**
6. **If CDNs may store it, is `public` safe alongside `Authorization`/`Set-Cookie`?**
7. **Which URL/query/headers alter the body?** Are `Vary` and CDN cache keys complete?
8. **Is there a representation-accurate `ETag`/`Last-Modified`?** Is `304` actually handled?
9. **Do status codes, methods, redirects, and error responses have explicit policies?**
10. **Do `max-age`/`s-maxage` match source freshness and stale risk?**
11. **Are database commits and edge purges ordered clearly?** If CDN misses events, is there a TTL fallback?
12. **Do HTTP caches and Caffeine/Redis share the same hard freshness contract?**
13. **Could any user receive another user's data on a cache HIT?** Tested with two accounts?
14. **Do security filters/CDNs modify headers?** Inspected the wire response?
15. **Are browser logout/revocation handled outside HTTP caching?**
16. **Are metrics tracking 304, HIT, MISS, BYPASS, origin QPS, bytes, p99, and stale served?**
17. **Is there a purge/rollback plan if a private response is accidentally public-cached?**
18. **Have error paths (401/403/404/500), validators, and multi-variant cases been tested?**
19. **Do assets use fingerprinted URLs before enabling `immutable`/very long TTLs?**
20. **If all HTTP caching is turned off, is the app still correct and secure?** If not, revisit data boundaries and auth checks.

## 28. Comprehensive Case Exercise

A Spring Boot app uses **Caffeine L1** in each pod, shared **Redis L2**, and serves APIs through a CDN and browsers. The company wants to cut origin QPS yet observes three issues:

1. Some users occasionally receive another account's profile JSON.
2. The team set `no-cache` on public categories, yet origin still sees high request volume even though network bytes dropped.
3. Public prices update in the DB, yet the CDN serves old copies until TTL expires.

Current endpoints and headers:

```text
GET /assets/app.45ac.js
  Cache-Control: no-store

GET /catalog/products/SKU-123
  Cache-Control: public, max-age=600
  ETag: "product-v41"

GET /me/profile
  Cache-Control: public, max-age=300
  Authorization: Bearer <token>

GET /me/billing
  Cache-Control: private, max-age=3600

GET /public/config
  Cache-Control: no-cache
  ETag: "config-v12"

GET /catalog/search?sort=price&currency=USD
  Cache-Control: public, max-age=120
  CDN cache key currently uses URL path only, ignoring query parameters.
```

### 28.1. Questions

1. Among `no-cache`, `no-store`, `private`, and `public`, which directive **permits storage yet forces revalidation before reuse**?
2. Which directive **forbids HTTP caches from storing responses**, and does it auto-delete previously stored entries?
3. If `/me/profile` uses `public, max-age=300`, what is the main risk? Why isn't `Authorization` enough to assume safety?
4. If browsers may store profiles up to 30 seconds while CDNs must not, which header should be used? Must logout/revocation still be considered?
5. If `/me/billing` is truly sensitive and must not be stored on devices, is `private, max-age=3600` suitable? Which header is safer?
6. Why can `/assets/app.45ac.js` consider `public, max-age=31536000, immutable` if the URL changes whenever bytes change?
7. With `/public/config` and an unchanged ETag, which conditional header do browsers typically send? Which status does origin return?
8. If origin returns `304`, does it reduce HTTP requests to origin or primarily representation bytes? What else determines whether DB queries drop?
9. Does `public, max-age=600` on product pricing guarantee new prices appear right after DB commit?
10. With a 60-second hard freshness SLA, what problem can `max-age=600` cause without purges?
11. Why can a path-only CDN cache key return USD prices for VND requests?
12. Name at least three variables/headers to consider for keys/`Vary` on localized product responses.
13. Can `Vary: Cookie` turn every personalized response into a safe shared cache? Why or why not?
14. Is `Cache-Control: max-age=0` identical to `no-store`?
15. Does `Cache-Control: private, no-cache` let browsers store bodies? May the CDN store them?
16. If a server switches `/me/profile` from `public` to `no-store`, what must happen to copies already in the CDN?
17. If Caffeine/Redis holds price snapshot v41 and the controller emits `no-cache` with an ETag built from v41, is the response guaranteed fresh?
18. Why doesn't Spring's `@Cacheable` emit `Cache-Control: private` on HTTP responses?
19. When a request includes `Cache-Control: no-cache`, must caches delete the entry?
20. Name eight metrics/tests verifying the new solution cuts origin load, leaks zero data, and stays within stale SLOs.

### 28.2. Reference Answers

1. **`no-cache`**; storable yet requires successful validation before reuse.
2. **`no-store`**; not retroactive, so purges/cleanup and incident handling are required on leaks.
3. Shared caches can retain and serve User A's private data to User B; `public` creates shared-caching exceptions even with `Authorization`.
4. **`private, max-age=30`** if policy permits browser storage; analyze logout/revocation. For higher risk, pick `no-store`.
5. No, if policy forbids storage; pick **`no-store`**.
6. Content-addressed URLs make resources immutable at that URL; long TTLs raise CDN/browser hits while the HTML entry point still needs refreshing.
7. `If-None-Match: "config-v12"`; if unchanged, origin returns **`304 Not Modified`**.
8. Revalidation requests still reach origin; saves body/network bytes. Reducing DB queries depends on having a cheap validator check.
9. No. Shared caches may hold fresh old entries until expiry; purges/revalidation/versioning are required.
10. Can serve stale versions up to 600 seconds, breaching the 60-second hard freshness SLA without invalidation.
11. USD and VND share the same path yet produce different representations; CDN key lacks `currency`, causing cache key confusion.
12. Tenant (if applicable), locale/`Accept-Language`, currency, `Accept-Encoding`, media type, visibility scope, or body-affecting URL params.
13. Not by default. Cardinality, credential semantics, CDN config, and security boundaries can still fail; separate public/private endpoints.
14. No. `max-age=0` makes entries stale nearly immediately; bodies can still be stored for revalidation.
15. Browsers may store and must revalidate; CDN is forbidden from storing by `private`.
16. **Purge/invalidate CDN stored objects**, assess leak impact, and audit edge headers and cache keys.
17. No. HTTP revalidation against a stale origin snapshot still confirms stale source data; maintain `sourceVersion`/freshness in the backend.
18. `@Cacheable` governs application-level caching; `ResponseEntity`/HTTP filters/security/CDNs govern response headers.
19. No. It demands revalidation before reuse, not automatic deletion.
20. Examples: CDN HIT/MISS/BYPASS, origin QPS, 304 rate, bytes transferred, API p95/p99, stale/version lag, edge purge delay, cross-account leak tests, `Vary`/key correctness, Redis/Caffeine age/TTL, and wire header tests.

## Key Takeaways

**`no-cache`, `no-store`, `private`, and `public` are not four levels of "cache strength."** They answer different questions: **`no-cache` allows storage yet forces revalidation before reuse; `no-store` forbids storage; `private` permits private caches like browsers while forbidding shared caches; `public` permits shared caches when other conditions hold.** `max-age`/`s-maxage` govern freshness, `ETag`/`Last-Modified` enable conditional requests and 304, and `Vary`/cache keys prevent representation mix-ups. **Never apply `public` to user-specific data without proven security scopes**, never confuse `private` with `no-store`, and never treat `ETag`/304 as proof the database is fresh. In systems spanning **browser → CDN → Spring → Caffeine → Redis → source**, every tier has its own TTL/invalidation; combine `sourceVersion`, hard freshness, post-change purges/events, and metrics covering **origin QPS, bytes, p95/p99, stale served, and privacy leaks**. Put correctness and security ahead of hit rates so caching truly cuts latency **without compromising user data**.
