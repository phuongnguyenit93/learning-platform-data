# Must-Revalidate and Stale-Data Serving Policies in REST APIs

## 1. Context: Faster via Caching, Yet Stale Data Can Be Dangerous

A REST API serving product catalogs, selling prices, stock availability, or personal profiles must balance **latency**, **throughput**, and **data freshness**. Caching in browsers, reverse proxies, CDNs, or gateways avoids hitting the origin on every request, yet a copy kept too long can become inaccurate.

Suppose a client reads:

```http
GET /api/catalog/products/p-17 HTTP/1.1
Host: api.example.test
```

and the origin returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-p17-v42"

{"id":"p-17","name":"Bình giữ nhiệt","displayPrice":250000}
```

For 60 seconds per the **copy age** computed by the cache, a qualifying cache can reuse the response without calling the origin. Once the copy turns **stale** (no longer fresh), the cache must decide:

- **Revalidate** with the origin before using it again?
- **Serve the stale data immediately** while refreshing asynchronously in the background?
- **Serve stale data when the origin errors**, within a bounded window?
- Or **never serve stale data**, even when the origin is unreachable?

This decision is guided by HTTP caching directives such as `must-revalidate`, `proxy-revalidate`, `stale-while-revalidate`, `stale-if-error`, `max-age`, `s-maxage`, `no-cache`, `no-store`, and the application's security policies.

This lesson belongs to the **Caching** chapter of the **INTEGRATION_API_REST** module: designing REST APIs built on resources, URIs, HTTP methods, status codes, and data contracts while integrating caching, idempotency, OpenAPI, authentication, authorization, error handling, and Java/Spring testing.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **fresh**, **stale**, **validation**, and **revalidation** in HTTP caches.
2. Explain precisely when `must-revalidate` forbids reusing a stale response.
3. Compare **must revalidate** against **serve stale while refreshing** and **serve stale on origin error**.
4. Design cache headers suited to public data, private data, and business data requiring freshness.
5. Integrate `ETag`/`If-None-Match`/`304 Not Modified`, CDNs/gateways, and Java/Spring.
6. Test fresh/stale states, origin outages, resource updates, and security constraints.

## 2. HTTP Cache Model: Freshness Differs from Revalidation

### 2.1. Terms to Use Accurately

| Term | Interpretation | Example |
|---|---|---|
| **Origin server** | Authoritative server generating representations for a resource | Order API or Catalog API |
| **Cache** | Component storing responses for reuse | Browser, CDN, gateway, reverse proxy |
| **Fresh response** | Stored copy still within its applicable freshness lifetime | `max-age=60`, current cache age is 25s |
| **Stale response** | Stored copy no longer fresh | `max-age=60`, current cache age is 75s |
| **Validator** | Information for checking whether a representation changed | `ETag`, `Last-Modified` |
| **Revalidation** | Cache querying origin via conditional request to confirm or fetch new content | `If-None-Match` leading to `304` or `200` |
| **Shared cache** | Cache capable of serving multiple users | CDN, shared reverse proxy |
| **Private cache** | Cache dedicated to a specific user agent/user | Typical browser cache |
| **Stale serving** | Using a response past freshness lifetime without prior successful validation at serving time | CDN serving an old copy while refreshing |

**Freshness** answers "can the copy be used without contacting origin?". **Revalidation** answers "when asking origin, is the stored copy still valid?". A response may be storable yet barred from immediate reuse if policy demands validation.

### 2.2. Calculating Copy Age

Under HTTP caching, caches rely on fields like `Date`, `Age`, receipt time, and storage duration to determine **current age**. The standard formula accounts for network delay and time since response generation. For simple study examples, `Age` approximates current age:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Age: 25
```

Assuming no other constraints, this copy remains **fresh** for about 35 seconds. Once age reaches or exceeds 60 seconds, it becomes **stale**.

```text
freshness_lifetime = 60 seconds
current_age = 25 seconds   -> still fresh
current_age = 60 seconds   -> stale
current_age = 75 seconds   -> stale by 15 seconds
```

Note: `Age` may be created/updated by intermediate caches; it is not simply the seconds elapsed since the client sent GET. Exact analysis applies HTTP's current-age calculation rather than comparing system clocks to `Date` alone.

### 2.3. Request, Response, and Cache Policy Are Separate Layers

A response with `Cache-Control: max-age=60` sets freshness lifetime. Clients can send request directives like `Cache-Control: no-cache` to request validation, or `max-age=0` to cap accepted age. Yet **requests cannot arbitrarily relax mandatory response restrictions**.

For example, a response marked `must-revalidate` must not serve stale merely because a client requested `max-stale`. Likewise, CDN or application cache configs must be assessed alongside HTTP header semantics—never assume every cache shares the same policy.

### 2.4. Cache Path in a REST API

```mermaid
flowchart LR
    U[Client / Browser] --> BC[(Private browser cache)]
    BC --> CDN[(Shared CDN / Gateway cache)]
    CDN --> O[Origin REST API]
    O --> DB[(Database)]
```

A request can pass through **multiple cache layers**. Each layer has its own stored age, key, validator, storage permission, and error handling. A CDN might serve a copy fresh to itself while a browser holds a different copy; or the gateway revalidates with origin while the browser never sends a request.

Therefore, conclusions about staleness must state clearly **which cache**, **which resource**, and **which policy** apply.

## 3. `must-revalidate`: Mandatory Validation Before Using Stale Copies

### 3.1. Exact Meaning

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, must-revalidate
ETag: "catalog-v42"

{"items":[{"id":"p-17","name":"Bình giữ nhiệt"}]}
```

`must-revalidate` is a **response directive**. Once the response becomes stale, caches **must not reuse the copy** for subsequent requests until it has been **successfully validated** with the origin per HTTP semantics. This is the core requirement in HTTP caching (RFC 9111).

It **does not** mean "skip caching" or "always hit the origin". While the response remains fresh and no other rule requires validation, caches can reuse it normally.

| Hypothetical Time | State | Behavior with `max-age=60, must-revalidate` |
|---|---|---|
| T + 20 seconds | Fresh | May return copy from cache |
| T + 59 seconds | Fresh | May return copy from cache |
| T + 60 seconds | Stale | Must validate successfully before reuse |
| T + 80 seconds, origin returns `304` | Stale before check | Update cache metadata, then reuse stored body |
| T + 80 seconds, origin returns `200` new | Stale before check | Use new representation and update cache |
| T + 80 seconds, origin unreachable | Stale and cannot validate | **Must not serve stale copy** just to return HTTP 200 |

When a cache cannot use a stale copy under this directive and cannot reach the origin, it must return an error instead of pretending data is still valid; a shared cache may return `504 Gateway Timeout` when the origin is unreachable.

### 3.2. Request Flow with ETag

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant K as HTTP Cache
    participant O as Origin
    C->>K: GET /api/catalog/products/p-17
    K->>O: Initial GET
    O-->>K: 200, max-age=60, must-revalidate, ETag v42
    K-->>C: 200, body v42
    Note over K: Within 60 seconds: fresh
    C->>K: GET before expiration
    K-->>C: 200, body v42 from cache
    Note over K: After max-age: stale
    C->>K: GET after expiration
    K->>O: GET + If-None-Match v42
    O-->>K: 304 Not Modified
    K-->>C: 200, validated body v42
```

In this diagram, the cache gets `304` from the origin while **normal clients may receive `200`** with the stored body because the cache revalidated the representation. If the client itself sent a conditional request, it may see `304`; do not conflate the two cases.

### 3.3. When Origin Fails: Do Not Serve Stale Copies

```mermaid
flowchart TD
    R[GET to HTTP cache] --> F{Response still fresh?}
    F -->|Yes| H[Return cached response if other conditions allow]
    F -->|No| V[Send validation or fetch new representation]
    V --> S{Origin yields valid result?}
    S -->|304| M[Update cache metadata, return stored body]
    S -->|New 200| N[Return new representation]
    S -->|Error or unreachable| E[Do not serve stale; return appropriate error]
```

`must-revalidate` is particularly meaningful for data where **timely accuracy outweighs always getting a response**. Still, APIs needing strict freshness or high security may require `no-store`, `no-cache`, or disabling caching depending on the data; `must-revalidate` cannot replace business controls.

### 3.4. `must-revalidate` Does Not Automatically Protect Private Data

An important misconception: `must-revalidate` does not mean "only this user's browser may store it". In HTTP caching, certain directives—including `must-revalidate`—can also affect conditions permitting **shared caches** to reuse responses to requests with `Authorization` under standard rules, when other conditions are satisfied.

Hence, **never rely on `must-revalidate` alone as a security control** for user info. For personal orders, balances, auth tokens, or sensitive payloads, classify them to pick `private` or `no-store` and enforce authorization at the origin.

## 4. Distinguishing from Commonly Confused Directives

| Response Directive | Primary Meaning | When Response Is Stale |
|---|---|---|
| `max-age=60` | Freshness lifetime in seconds | Check cache rules and stale-serving allowance; does not guarantee mandatory revalidation in all cases |
| `must-revalidate` | Must not reuse stale without successful validation | **Must validate**; origin errors do not allow serving stale |
| `proxy-revalidate` | Like `must-revalidate` but specifically for **shared caches** | Shared caches must validate; private caches are not bound by this directive |
| `s-maxage=30` | Dedicated freshness lifetime for **shared caches**, overriding `max-age` at shared caches | Shared caches must follow corresponding revalidation rules; also implies a `proxy-revalidate`-like constraint |
| `no-cache` | May store response, but **must validate before every reuse** | Never reuse without validating, even if age is still fresh |
| `no-store` | Must not store response/request in caches per directive | No valid copy held in compliant caches to reuse |
| `private` | Shared caches must not store private response; private caches may store if not otherwise forbidden | Private caches evaluate remaining freshness/revalidation rules |
| `stale-while-revalidate=30` | Permits serving stale within a window while revalidating in background | May return stale during allowed window unless another directive forbids |
| `stale-if-error=300` | Permits bounded stale reuse upon eligible origin/connection errors | Strictly within error window and eligible errors; not unlimited stale reuse |

**Note:** `no-cache` sounds like "do not store", yet actually means **storable, must validate before reuse**. Meanwhile, `no-store` is the directive forbidding cache storage per protocol. Never treat `no-store` as guaranteeing data cannot exist in browser history, logs, or systems outside HTTP caches.

### 4.1. `must-revalidate` vs. `no-cache`

```http
Cache-Control: public, max-age=60, must-revalidate
```

Allows caches to return the copy while **fresh**. Forces revalidation only once the copy turns **stale**.

```http
Cache-Control: private, no-cache
```

When stored in a private cache, requires validation before **every reuse**, even immediately after caching. `no-cache` can still save bandwidth when the origin returns `304` instead of a full body.

### 4.2. `proxy-revalidate` and `s-maxage`

Suppose:

```http
Cache-Control: public, max-age=120, s-maxage=30
```

Shared caches calculate freshness via `s-maxage=30`, while private caches can use `max-age=120` unless other constraints apply. Under HTTP semantics, `s-maxage` also binds shared caches not to use stale entries after expiry without successful validation.

When guarding **only at CDNs/gateways**, understand the difference between shared and private caches. When forbidding all caches from serving stale, `must-revalidate` is the broader directive. When forbidding shared caches from storing personal data, `private` or `no-store` is the right tool.

### 4.3. Request `max-stale` Cannot Override `must-revalidate`

A client might send:

```http
GET /api/catalog/products/p-17 HTTP/1.1
Cache-Control: max-stale=120
```

This request directive expresses willingness to accept a stale response within bounds. When the **origin response** has `must-revalidate`, caches must honor the response restriction: never reuse stale without successful validation.

Similarly, enabling a CDN UI toggle like "serve stale on error" can behave outside standard HTTP if it ignores response restrictions. When deliberately prioritizing availability, **design compatible response policies** and test your specific cache product's behavior.

## 5. Policies That Explicitly Permit Serving Stale Data

HTTP cache extensions `stale-while-revalidate` and `stale-if-error` are specified in **RFC 5861**. They address two distinct cases:

- **Stale-while-revalidate (SWR):** speeds up requests during an allowed stale window by **returning the stored copy immediately and refreshing asynchronously in the background**.
- **Stale-if-error (SIE):** prioritizes availability during origin errors by **serving a bounded stale copy** instead of returning an error.

These mechanisms must not be viewed as ways to "override" strict stale-prohibiting directives like `must-revalidate`. **Avoid combining them in the same response when intents conflict.** A cache honoring `must-revalidate` will not arbitrarily serve stale just because a stale extension appears; if a CDN applies vendor-specific behavior, verify it explicitly rather than assuming a protocol guarantee.

### 5.1. `stale-while-revalidate`: Serve Immediately, Refresh in Background

Example for a catalog tolerating brief staleness:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, stale-while-revalidate=30
ETag: "catalog-v42"

{"items":[{"id":"p-17","name":"Bình giữ nhiệt"}]}
```

Assuming the cache supports the extension and no conflicting restriction exists:

| Hypothetical Cache Age | State | Can Serve to Client? |
|---|---|---|
| 20 seconds | Fresh | Serve cached copy immediately |
| 75 seconds | Stale 15 seconds | May serve v42 immediately while triggering background revalidation |
| 89 seconds | Stale 29 seconds | Still within SWR window |
| 95 seconds | Stale 35 seconds | **Outside SWR window**; must follow remaining rules |

SWR **does not promise every cache will serve stale**: it permits that behavior, subject to extension support, concurrency/traffic, and implementation policies. When no request hits the cache during the stale window, background refresh might not trigger.

```mermaid
sequenceDiagram
    participant U as Client
    participant K as Cache
    participant O as Origin
    Note over K: max-age expired, inside SWR window
    U->>K: GET /api/catalog
    K-->>U: 200 stale v42 immediately
    K->>O: Conditional GET (If-None-Match v42)
    O-->>K: 200 v43 or 304
    Note over K: Update response/metadata
    U->>K: Next GET
    K-->>U: 200 valid updated copy
```

SWR works well for catalogs or read-heavy content where low latency matters and business rules accept bounded staleness. Never use SWR to decide **spendable balance**, **current access rights**, or **final stock confirmation**.

### 5.2. `stale-if-error`: Fallback During Origin Errors

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, stale-if-error=300
ETag: "catalog-v42"

{"items":[{"id":"p-17","name":"Bình giữ nhiệt"}]}
```

Once the copy becomes stale, the cache tries reaching the origin. Upon eligible errors such as connection failures or 500/502/503/504 statuses, the cache **may** serve the stale copy within the allowed bound. Here, the illustrative total age limit is roughly **60 + 300 = 360 seconds**, not "cache indefinitely for 300 seconds after every error".

**Do not** read `stale-if-error=300` as:

- Allowing caches to return stale if the origin returned `200` with new content.
- Allowing stale reuse beyond all configured bounds.
- Overriding `must-revalidate`, `no-cache`, or active security policies.
- Guaranteeing caches always hold a fallback copy (a cold cache has nothing to fall back to).
- Proving stale results remain safe for side-effecting business actions.

Timeline example:

```text
T0:   200 from origin, cache holds v42, max-age=60
T40:  GET -> fresh v42
T80:  GET -> origin 503 error, cache may serve stale v42 (if SIE supported)
T200: GET -> origin still erroring, still inside SIE window
T400: GET -> outside allowed window; do not serve v42 via SIE
```

Some caches flag stale responses using appropriate headers or metrics; check real implementation behavior. Never rely on `Warning: 110` as guaranteed across modern HTTP stacks; to detect stale serving, rely on cache/CDN observability, `Age`, and platform-supported metadata.

### 5.3. Combining SWR and SIE When Business Permits

For low-sensitivity public content, you might choose:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=300
```

Meaning:

1. For 60 seconds: the copy can be served as fresh.
2. For the next 30 seconds: if the cache supports SWR, it can serve stale while refreshing asynchronously.
3. Within the SIE window: if the origin encounters eligible errors, the cache can serve stale rather than returning an error.
4. Beyond those windows, or when conditions fail, stale serving cannot be assumed.

**Prerequisite:** the API must tolerate lag; `max-age + stale-window` must stay within the business's maximum staleness budget. Never apply this policy to personal data just to cut 503 counts.

## 6. Revalidation with ETag, If-None-Match, and 304

### 6.1. Validators Save Bandwidth

`must-revalidate` specifies only the **obligation to validate before reusing stale copies**; it does not require downloading full bodies on every check. HTTP validators support fast checks:

| Component | Role |
|---|---|
| `ETag` | Representation validator; can be strong or weak |
| `If-None-Match` | Client/cache asks "does the representation still match this ETag?" |
| `304 Not Modified` | Server confirms conditional GET/HEAD precondition without sending representation body |
| `Last-Modified` | Last-modification timestamp with limited resolution |
| `If-Modified-Since` | Conditional GET/HEAD by modification timestamp where applicable |
| `Date`, `Cache-Control`, `Expires`, `Vary` | Metadata that must be interpreted/updated accurately on cache refresh |

A request to origin:

```http
GET /api/catalog/products/p-17 HTTP/1.1
Host: api.example.test
If-None-Match: "product-p17-v42"
```

If the representation still matches:

```http
HTTP/1.1 304 Not Modified
Date: Wed, 18 Nov 2026 10:00:00 GMT
ETag: "product-p17-v42"
Cache-Control: public, max-age=60, must-revalidate
```

**304 carries no response body.** The cache combines applicable metadata from 304 with its stored 200 representation, then fulfills normal requests using the validated body. When the validator mismatches, the origin returns `200` with the new body/ETag.

### 6.2. Precedence and Risk of Inaccurate Validators

When a request carries both `If-None-Match` and `If-Modified-Since`, HTTP specifies `If-None-Match` takes precedence where applicable. Never build custom millisecond-date matching logic because `Last-Modified` may lack resolution to distinguish rapid updates.

**Strong ETags** fit when strict byte-for-byte representation changes matter; **weak ETags** suit cache validation when minor representation differences are insignificant. However, `If-Match` guarding writes uses **strong comparison**; never use weak validators as reliable optimistic locking keys for critical updates.

ETag must change whenever the representation changes meaningfully per the advertised validator semantics. For example, if a catalog depends on prices and promotion states, deriving ETag solely from the product name table causes caches to receive false `304`s even after prices change. Audit every dependency influencing the representation.

### 6.3. When No Validator Exists

When a response turns stale without `ETag` or `Last-Modified`, the cache can still contact the origin with a **normal GET** and get a fresh `200`. `must-revalidate` does not require an ETag, though lacking validators generally increases bandwidth and CPU cost during refreshes.

For rapidly changing data, weigh validator generation cost too: querying everything and hashing giant JSON payloads just to emit an ETag may yield little gain. Use a reliable authoritative version/`updatedAt` if it faithfully represents the cached content.

## 7. Selecting Policies by Data Type and Business Impact

No single Cache-Control header is optimal for every resource. Before choosing, determine:

1. **Who may read the content?** Public, per-tenant, or per-individual?
2. **How long is stale data still meaningful?** 5 seconds, 5 minutes, or never stale?
3. **Impact of serving wrong data?** Stale display text vs. wrong financial or access-control decisions?
4. **Can the origin experience downtime?** On error, prefer returning an error or a stale copy with awareness?
5. **Do cache tiers support the policy?** Browser, CDN, proxy, app cache?
6. **Invalidation capability?** Can you purge proactively after price/policy changes?

### 7.1. Example Matrix

| Data or API | Starting HTTP Policy to Evaluate | Trade-offs to Confirm |
|---|---|---|
| Images, static content with versioned/hashed URLs | `public, max-age=31536000, immutable` | Safe only when URLs change with content; needs versioning strategy |
| Public catalog, product descriptions | `public, max-age=60, stale-while-revalidate=30, stale-if-error=300` | Accepts bounded price/content lag; verify authoritative data where needed |
| Public configuration table that must validate when stale | `public, max-age=60, must-revalidate` | Expiry during origin outage → returns error instead of stale copy |
| User-private data needing conditional browser cache | `private, no-cache` | Storable in private cache; revalidates on each reuse; assess PII |
| Highly sensitive data: tokens, OTPs, high-protection balances | `no-store` | Never stored in compliant HTTP caches; still protect logs/clients |
| Session-bound search results | Usually `private, no-store` or strictly partitioned policy | Prevent cross-user leaks through shared caches |
| HTTP 401/403 carrying session/permission context | Usually `no-store` | Avoid caching permission errors or leaking sensitive info |
| Public news content not needing real-time accuracy | `public, max-age=30, stale-while-revalidate=60` | Trades freshness for lower latency |

These are **decision examples**, not mandatory headers. For example, product prices can be cached for display, yet **final checkout pricing must be verified from the authoritative source**. Never use public caches to finalize payment or inventory decisions.

### 7.2. When to Choose `must-revalidate`?

Suitable when:

- Data may be stored and served while fresh, yet **once TTL expires, unvalidated information is unacceptable**.
- An error response after TTL expiration is safer than stale information.
- Origin has efficient validators or cheap representation generation.
- SLOs account for caches not masking origin failures.

For instance, a public tax rule config usable for 30 seconds that **must check back afterward** because policy changes affect invoicing:

```http
Cache-Control: public, max-age=30, must-revalidate
ETag: "tax-rules-v9"
```

If content depends on identity or must avoid shared caches, add `private` or `no-store` appropriately. `must-revalidate` does not handle that itself.

### 7.3. When to Allow Stale Serving?

Suitable when:

- Public, read-heavy content, never used to verify permissions or trigger side effects.
- Business agrees on a **maximum staleness** limit.
- Caches support SWR/SIE, with observability for cache age, hit rate, and origin errors.
- Operations has a purge plan for urgent corrections.

For example, keeping a catalog browsable during a 5-minute origin outage without letting those cached prices finalize transactions:

```http
Cache-Control: public, max-age=60, stale-if-error=240
```

If the origin errors after TTL, the cache **may** keep serving catalog views within bounds. At checkout, the server still recalculates prices and stock inside the appropriate business transaction.

### 7.4. Should You Use `max-age=0, must-revalidate`?

This pattern makes responses virtually immediately stale, forcing caches to revalidate before reuse. It resembles requiring validation on every use, yet **is not strictly identical to all `no-cache` semantics** and can behave differently across caches. When the clear intent is "storable, but must validate before every reuse", `no-cache` is usually more direct.

Never choose `max-age=0` thinking it forbids cache storage. To forbid storage, use `no-store`.

## 8. Personal Data Safety and Shared Caches

### 8.1. Responses Depending on Authorization and Cookies

Suppose:

```http
GET /api/orders/ord-123 HTTP/1.1
Authorization: Bearer <synthetic-token>
```

The origin returns totals, shipping address, and customer name. If a shared cache keys solely by URL while ignoring identity/authorization, it risks serving one person's data to another.

**Never treat `must-revalidate` as an off-switch for shared caching.** HTTP has special rules for responses to requests carrying `Authorization`; `public`, `s-maxage`, or `must-revalidate` can affect whether a shared cache may reuse responses under standard conditions. Review the entire caching contract and CDN setup.

For private data, safer options are usually:

```http
Cache-Control: private, no-store
```

or:

```http
Cache-Control: no-store
```

Combining `private` and `no-store` mostly clarifies intent; `no-store` is the directive that forbids compliant cache storage. If browser caching of certain personal data is desired, assess risks and consider `private, no-cache` instead of blocking all storage.

### 8.2. `Vary` Does Not Solve Authorization by Itself

`Vary` declares which request headers influence the representation:

```http
Vary: Accept-Language, Accept-Encoding
```

Caches must match selected variants on reuse. However, never treat `Vary: Authorization` as a standalone solution for personal data security: shared cache storage rules, CDN behavior, token management, cache keys, tenant isolation, and access controls must all still be designed and tested.

When representations vary by cookie, role, or tenant, a flawed cache key can leak data even while the response is **fresh**. `must-revalidate` only governs stale reuse, not user isolation.

### 8.3. HTTP Errors Can Also Be Cached

Not only `200` can be cached. Certain statuses like `404`, `405`, and `410` are cacheable under HTTP semantics and conditions; others can be cached under explicit directives. A `404` cached too long after resource creation prevents clients from seeing the new resource.

For errors carrying sensitive details or identity-dependent signals, consider:

```http
Cache-Control: no-store
Content-Type: application/problem+json
```

Never apply "stale on error" indiscriminately to authentication/authorization errors; permission bugs outweigh serving stale views.

## 9. CDNs, Reverse Proxies, and Real Cache Layers

### 9.1. Origin Cache Policy May Not Be the Final Policy

Standards-compliant HTTP caching is a baseline, yet CDNs and reverse proxies may feature:

- Custom cache rules by URL, status, cookie, hostname, method, or path.
- TTL overrides, forced caching, origin shielding, request coalescing.
- Custom settings for serving stale on origin errors, disconnects, or deployments.
- Purge/invalidation APIs, surrogate keys, and distributed cache policies.
- Ignoring unsupported `Cache-Control` extensions.

This means **you cannot inspect origin responses alone and claim stale data will or will not be served by the CDN**. Check CDN settings, edge-observed headers, and test when origin goes down.

### 9.2. Investigating a Cache Hit

Example from an intermediate cache:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, must-revalidate
Age: 17
ETag: "catalog-v42"
```

`Age` indicates HTTP-calculated age, not precisely which cache emitted the response. Some CDNs add custom diagnostic headers or logs for HIT/MISS/BYPASS/STALE; these headers **are not a single standardized set**.

During audits, record:

1. URL, method, response `Cache-Control`, `ETag`, `Date`, `Age`, `Vary`.
2. Request auth method and cookies (log presence yes/no, **never log token values**).
3. Caches present along the delivery path.
4. Hit/miss/stale/revalidation counts in cache dashboards and access logs.
5. Behavior when origin returns 304, new 200, 503, or drops connections.

### 9.3. Invalidation and Urgent Content Updates

A long `max-age` reduces origin load yet can keep urgent price, legal, or content corrections visible too long. When immediate updates are needed, consider:

- Versioned/hashed URLs for immutable assets.
- URL or surrogate-key purges when supported by the CDN.
- Shorter TTLs for critical data.
- Accurate validators and conditional requests.
- Using caches only for display, confirming business rules at commit time.

**Purging is not an atomic transaction across every edge.** Measure invalidation propagation times, offline clients, and browser caches holding copies. If maximum staleness is a legal/business mandate, never rely solely on "purging is usually fast".

### 9.4. Preventing Cache Stampedes on TTL Expiry

If thousands of concurrent requests encounter a stale `must-revalidate` response, caches can overload the origin unless revalidations are coalesced. Mitigation techniques:

- Request collapsing / single-flight at the cache if supported.
- Staggered TTLs so keys do not all expire simultaneously.
- Efficient ETag revalidation returning 304.
- Capacity and origin tuning for revalidation bursts.
- For stale-tolerant data, SWR to cut latency and origin pressure.

Never switch to SWR just to hide overload bugs if business invariants forbid stale data. Fix cache keys, coalescing, capacity, and revalidation efficiency instead of breaking consistency requirements.

## 10. Java/Spring MVC: Emitting Accurate Cache-Control and ETag

This example uses **Java 17+, Spring Boot 3 / Spring MVC 6** to serve a public catalog product. The goal is illustrating **`must-revalidate` + ETag + 304**, not building a full standalone runnable project.

### 10.1. Controller with Conditional GET

```java
package example.catalog.api;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

@RestController
@RequestMapping("/api/catalog/products")
public class CatalogController {

    private static final String CACHE_POLICY =
        "public, max-age=60, must-revalidate";

    private final CatalogQueryService service;

    public CatalogController(CatalogQueryService service) {
        this.service = service;
    }

    public record ProductView(
        String id, String name, long displayPrice, long version
    ) {}

    @GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<ProductView> get(
            @PathVariable("id") String id,
            WebRequest request) {

        ProductView product = service.findPublicProduct(id);

        // Version must come from an authoritative source and change whenever
        // representation-affecting data actually changes.
        String etag = "\"product-" + product.id()
                + "-v" + product.version() + "\"";

        if (request.checkNotModified(etag)) {
            return ResponseEntity
                    .status(HttpStatus.NOT_MODIFIED)
                    .header(HttpHeaders.CACHE_CONTROL, CACHE_POLICY)
                    .eTag(etag)
                    .build();
        }

        return ResponseEntity.ok()
                .header(HttpHeaders.CACHE_CONTROL, CACHE_POLICY)
                .eTag(etag)
                .body(product);
    }
}

interface CatalogQueryService {
    CatalogController.ProductView findPublicProduct(String id);
}
```

`WebRequest.checkNotModified(etag)` lets Spring handle validator-based GET/HEAD preconditions. When unchanged, the controller returns `304` **with no body**; when changed, it returns `200` with current data.

**Example limitations:**

- The service must ensure only **public** data is served; user-dependent responses must never be mechanically tagged `public`.
- `product.id()` and `version` must be trustworthy for building safe ETags; if IDs contain unusual characters or variants (`Accept-Language`, formats) exist, adapt the validator strategy accordingly.
- 404, validation, and security error responses need their own policies, never blindly inheriting `public` cache policies.
- `checkNotModified` does not turn DB reads into consistent snapshots; ensure atomicity between version and representation.
- Code covers only the HTTP origin; whether a CDN actually caches or serves stale must be tested at the cache tier.

### 10.2. Policies Permitting Stale Use Are Different Contracts

For a public catalog endpoint **whose business rules explicitly tolerate staleness**, you can use:

```java
private static final String CATALOG_STALE_POLICY =
    "public, max-age=60, stale-while-revalidate=30, stale-if-error=300";
```

Attach this string to `Cache-Control` on **that specific endpoint**; never swap it into `CACHE_POLICY` with `must-revalidate` when requirements forbid stale use. Extensions must be supported and tested on target CDNs/browsers/proxies.

If your Spring version's builder supports these directives natively, use the builder per version docs. When expressing cache extensions not exposed by builder methods, explicit standard headers are clear, provided strings are centrally reviewed and managed rather than duplicated differently per controller.

### 10.3. Policy for Private Endpoints

For personal order-read APIs:

```java
return ResponseEntity.ok()
    .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
    .body(orderView);
```

This **does not replace authentication/authorization**. For endpoints needing ETags and private caching, consider `private, no-cache` with thorough privacy review—never copy the `public` catalog policy.

## 11. Practice with curl: Verifying Conditional GET

Suppose an origin or test environment runs the catalog API at `http://localhost:8080`. The controller from Section 10 returns version 42.

### 11.1. First Request

```bash
curl -i http://localhost:8080/api/catalog/products/p-17
```

Expected:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, must-revalidate
ETag: "product-p-17-v42"
Content-Type: application/json

{"id":"p-17","name":"Bình giữ nhiệt","displayPrice":250000,"version":42}
```

Sample responses may vary in header order, charset naming, or JSON formatting depending on runtime. What must be verified is **HTTP status, Cache-Control, and validator** matching the contract.

### 11.2. Revalidating with If-None-Match

```bash
curl -i http://localhost:8080/api/catalog/products/p-17 \
  -H 'If-None-Match: "product-p-17-v42"'
```

If unchanged, the origin should return `304 Not Modified` with no body. Once version bumps to 43, the same request receives `200` and the new ETag:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, must-revalidate
ETag: "product-p-17-v43"
Content-Type: application/json

{"id":"p-17","name":"Bình giữ nhiệt","displayPrice":260000,"version":43}
```

**Important:** calling the origin directly with `curl` **does not prove caching is active**, let alone measure SWR/SIE. Test separately through a CDN/gateway with real caching, inspecting `Age`/cache metrics and controlling clocks/origin failures.

### 11.3. Request Forcing Revalidation

```bash
curl -i http://localhost:8080/api/catalog/products/p-17 \
  -H 'Cache-Control: no-cache'
```

This is how a client asks intermediate caches to validate instead of using a stale/cached copy directly. Calling the origin directly with this request header does not exercise shared-cache behavior.

### 11.4. Checking Headers Across Tiers

```bash
curl -i https://api.example.test/api/catalog/products/p-17
```

`api.example.test` is an example only; substitute an authorized test environment URL. Compare responses **through the CDN** against the origin: `Cache-Control`, `ETag`, `Age`, `Vary`, status, and platform-published cache diagnostic headers. Never send real credentials to example hosts or unowned services.

## 12. Spring Testing and Time-Based Cache Testing

### 12.1. Origin Unit/Integration Tests

JUnit 5 and Spring MVC Test example with a mocked `CatalogQueryService`, using the controller from Section 10:

```java
package example.catalog.api;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class CatalogCacheContractTest {

    private final CatalogQueryService fake = id ->
        new CatalogController.ProductView(
                "p-17", "Bình giữ nhiệt", 250000, 42);

    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new CatalogController(fake))
        .build();

    @Test
    void freshRepresentationHasCachePolicyAndValidator() throws Exception {
        mvc.perform(get("/api/catalog/products/p-17"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                "public, max-age=60, must-revalidate"))
            .andExpect(header().string(
                HttpHeaders.ETAG,
                "\"product-p-17-v42\""));
    }

    @Test
    void matchingETagReturns304WithoutBody() throws Exception {
        mvc.perform(get("/api/catalog/products/p-17")
                .header(HttpHeaders.IF_NONE_MATCH, "\"product-p-17-v42\""))
            .andExpect(status().isNotModified())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                "public, max-age=60, must-revalidate"))
            .andExpect(content().string(""));
    }
}
```

This verifies the **origin contract**: the controller emits accurate validators, headers, and 304 status. It **does not prove** the CDN stored the response, respected `must-revalidate` during origin outage, or implemented SWR/SIE properly. Those belong to cache integration testing.

### 12.2. Test Matrix for Clock-Controlled Cache Testing

Use a test cache/proxy with controllable clocks or TTLs, a mock origin capable of returning 200/304/503, and a verifying client. Stick to **one resource, one cache key, and synthetic data** to avoid noise:

| Test | Initial Response Policy | Timing and Origin | Outcome to Verify |
|---|---|---|---|
| Fresh hit | `max-age=60, must-revalidate` | Age 20, origin need not be called | Cached body usable, origin request count unchanged |
| Revalidation 304 | `max-age=60, must-revalidate` | Age 70, origin returns 304 | Cache validates then serves stored body; metadata updated |
| Revalidation 200 | `max-age=60, must-revalidate` | Age 70, origin returns 200 v43 | Client gets v43, cache stops serving v42 |
| Origin unavailable | `max-age=60, must-revalidate` | Age 70, origin unreachable | **Never returns stale v42**; emits proper error |
| Active SWR | `max-age=60, stale-while-revalidate=30` | Age 75, origin slow | If SWR supported, may return v42 immediately and trigger refresh |
| Expired SWR | Same policy | Age 95 | Must not use SWR to serve v42 immediately |
| Active SIE | `max-age=60, stale-if-error=300` | Age 200, origin returns 503 | Cache may serve v42 per verified policy |
| Expired SIE | Same policy | Age 400, origin returns 503 | Must not use SIE to serve v42 |
| `no-cache` | `private, no-cache` | Repeat request right after storing | Cache must validate before reuse |
| `no-store` | `no-store` | Repeat request | Compliant cache neither stores nor reuses response |
| No stored copy | `stale-if-error=300` while cache cold | Origin errors | No stale body available for fallback |
| Language-keyed cache | `Vary: Accept-Language` | Two Accept-Language values | Never mixes content across variants |
| Authorization | Per-user private data | Two users hit same URL | Shared cache never leaks user A's response to B |

In rows saying "**may** serve stale", tests must check whether the cache actually supports the extension and has the feature enabled. A cache choosing **not** to serve stale despite permitting headers is not necessarily non-compliant; serving stale **in violation of `must-revalidate`**, however, is a severe bug requiring investigation.

### 12.3. Testing Conflicting Directive Combinations

To catch unintended configurations, add a test for:

```http
Cache-Control: public, max-age=60, must-revalidate, stale-if-error=300
```

Never ship this header set as a production contract. In testing, confirm the cache **never violates `must-revalidate` constraints**; if platform stale policies override it and serve v42 anyway, fix or redesign the cache policy for clarity.

Systems should maintain **one coherent policy per resource type** instead of mixing contradictory extensions hoping every browser/CDN interprets them identically.

## 13. Operations and Cache Effectiveness Observability

### 13.1. Measuring Hit Rate Alongside Data Quality

High cache hit rates alone do not confirm success. Monitor quality too:

| Metric Group | Meaning | Typical Alert |
|---|---|---|
| Cache HIT/MISS/BYPASS | How many requests are served by caches | Hit drop overloads origin |
| Revalidation count/rate | How many conditional requests hit origin | Spikes when TTLs expire in unison |
| 304 ratio | Share of origin checks confirming unchanged representation | Too low may signal misaligned validators/versions |
| Origin latency, p95/p99 | Impact when caches must revalidate | Revalidation raises post-TTL latency |
| Age at response | How old served cached copies are | Age exceeds expected freshness or stale window |
| Stale served count | Requests served stale via SWR/SIE | Becomes frequent, masking origin downtime |
| Origin 5xx/network errors | Actual upstream failures | SIE can hide failures from client-side 5xx metrics |
| Purge propagation | Time to invalidate across all edges | Removed content continues appearing |
| Cross-user cache anomaly | Signs of cache-key collisions across identities | Data leak risk |

**Especially with SIE**, API clients can still see `200` while the origin is failing. Monitoring only client-facing 5xx metrics will **miss origin degradation**. Maintain metrics and alerts at both cache and origin tiers.

### 13.2. SLOs Must Reflect Business Semantics

A catalog API might set targets for:

- p95 latency on cache hits.
- Share of responses with stale age **within approved bounds**.
- Origin recovery time after outages.
- Display-price discrepancy rate if any, while **never using caches to finalize checkout pricing**.

A balance or access-control API carries stricter constraints:

- Never serve unvalidated stale data.
- When the authoritative source is unavailable, return an error/degraded state rather than presenting old values as live.
- All write operations still validate at transaction boundaries.

These are business and architectural decisions, never derivable from directive names alone.

### 13.3. Runbook When Caches Serve Outdated Data

1. Identify URL/resource, cache key, user segment, TTL, data modification time, DB version, and client-observed price.
2. Trace the mutation: did PATCH commit? What were the response status/version? Were there rollbacks, 409/412s, or later writes?
3. Inspect the read path: did the response come from browser, CDN, gateway, local cache, Redis, or read replica; check `Age`, `ETag`, cache headers, and traces.
4. Compare versions: primary DB v6 vs. which caches still hold v5; is a search index/materialized view lagging?
5. Mitigate in controlled steps: disable caching for the route, purge, roll back configs, and verify.
6. Add integration tests reproducing the bug with mocked clocks/origins and update policy documentation.

Never declare caching "buggy" simply upon spotting an old copy. First determine whether the policy **permits staleness** and which window the request fell into.

## 14. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Redesign Approach |
|---|---|---|
| Using `must-revalidate` as a synonym for `no-store` | Data is still stored and served while fresh | Pick `no-store` if storage is truly forbidden |
| Using `no-cache` to guarantee PII is never stored | Caches may retain copies for validation | Evaluate `private`/`no-store` and privacy rules |
| Unconditionally mixing `must-revalidate` with `stale-while-revalidate`/`stale-if-error` | Contradictory policy, cache-dependent behavior | Pick explicit priority: freshness or availability |
| Setting unbounded `stale-if-error` | Serves very old data during long outages | Bound stale windows and monitor `Age` |
| Long `max-age` for checkout prices | Charges customers outdated prices | Cache display prices only; verify prices at commit |
| Serving stale copies for authorization decisions | Honors revoked permissions | Never serve stale on sensitive decisions |
| Publicly caching user-dependent responses | Cross-account data leaks | `private`/`no-store`, proper cache keys, and auth |
| ETag built from a single column that fails to cover the body | Origin emits false 304s | Cover every representation dependency in validator |
| Skipping tests during origin failure | SIE fails to trigger or violates must-revalidate | Fault injection and end-to-end tests |
| Watching only cache hit rates | Origin errors masked by stale 200s | Track cache status, origin 5xx, and stale-served counts |
| Setting conflicting origin and CDN policies without an ADR | Final behavior unknown | Document per-route policy and audit overrides |
| Client assuming POST did not commit after 504 | Retries create duplicate orders/charges | Idempotency keys, operation status lookups, and reconciliation |
| Treating purges as globally instantaneous | Some edges keep serving old copies | Measure propagation and add fallbacks for sensitive flows |

## 15. Practical Exercise: Designing Caching for an E-Commerce API

### 15.1. Problem Statement

A REST API system has four endpoints:

1. `GET /api/catalog/products/{id}`: public descriptions and images; tolerable update lag up to a few minutes.
2. `GET /api/catalog/pricing-rules`: public pricing/tax rules, yet **after 30 seconds must re-verify freshness**.
3. `GET /api/orders/{id}`: buyer's personal data, including shipping address and order details.
4. `POST /api/orders`: creates order and reserves stock; can time out when backend is busy.

A CDN sits in front of the origin. The origin occasionally returns 503 for ~2 minutes. Users should still see slightly stale catalog descriptions within approved bounds, yet pricing/tax rules and inventory availability must never be confirmed from stale copies.

**Tasks:**

1. Select `Cache-Control` for the three GET endpoints and explain each directive.
2. Write the initial pricing-rules request/reply with `ETag`, followed by a conditional GET returning `304`.
3. Describe what happens when pricing rules go stale and origin returns 503. Why must stale copies not be served?
4. Describe what happens when catalog goes stale and origin returns 503, when `stale-if-error` is configured appropriately.
5. State two tests proving private order responses are never mis-served across users by the CDN.
6. Define the preconditions allowing POST retries after 504 without creating duplicate orders.
7. Design a dashboard listing metrics for hit rate, revalidation, stale served, and origin errors.

### 15.2. Solution Guide

**Public catalog** (e.g., tolerable display staleness for a few minutes):

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=180
ETag: "catalog-p17-v42"
```

Illustrative SIE ceiling is roughly 60 + 180 = 240 seconds of cache-computed age. Never use this copy to finalize sales decisions.

**Public pricing rules** requiring mandatory revalidation upon expiry:

```http
Cache-Control: public, max-age=30, must-revalidate
ETag: "pricing-rules-v9"
```

At age 40 seconds, the cache sends `If-None-Match: "pricing-rules-v9"`. If origin returns 304, the cache reuses its stored body and updates metadata; if origin cannot validate due to 503, the cache **must not serve stale** per `must-revalidate` and must return an appropriate error.

**Personal order:**

```http
Cache-Control: private, no-store
```

The endpoint must still authenticate/authorize per caller and enforce tenant/ownership checks; never rely on cache headers to protect data.

**Order creation via POST:** Never use GET caching for transactions. After a timeout/504, clients can retry with **the same `Idempotency-Key` and same payload** per contract or poll status; the origin must persist durable processing records to avoid duplicate charges/reservations.

**Privacy tests:** (a) user A and user B request the same URI through the CDN—B never sees A's body; (b) an unauthorized user calls a URL previously accessed by A—origin still denies and cache never serves the stored body. Also test token rotation, logout, and CDN rule overrides.

### 15.3. Self-Assessment Checklist

- [ ] Accurately distinguish fresh/stale, `Age`, freshness lifetime, and revalidation.
- [ ] `must-revalidate` is never misdescribed as "skip caching".
- [ ] `no-cache`, `no-store`, `private`, `proxy-revalidate`, and `s-maxage` have distinct roles.
- [ ] SWR serves stale only within its allowed window when supported; SIE falls back only on eligible errors.
- [ ] Never design intentionally contradictory policies combining `must-revalidate` with stale-serving directives.
- [ ] ETag/304 have clear contracts; validators update whenever representations change.
- [ ] Personal data and authorization are protected at both HTTP cache and origin.
- [ ] CDN caching tested over real delivery paths, including origin disconnects.
- [ ] Metrics track stale age, cache HIT/MISS, 304, origin 5xx, and purge outcomes.
- [ ] Side-effecting POSTs are protected by idempotency rather than naive retries after 504.

## 16. Conclusion

`must-revalidate` makes a concrete promise: **caches may serve the response while fresh, but must never reuse a stale copy without successful origin revalidation**. Thus, expired data never silently masquerades as valid answers during origin outages. Conversely, `stale-while-revalidate` and `stale-if-error` let systems **prioritize latency or content availability within bounded staleness windows** when business rules allow.

REST API design should start from **maximum tolerable data staleness, access rights, business impact, and cache capabilities**—and only then pick `Cache-Control`, `ETag`, `Vary`, CDN rules, and test strategies. Public content can prioritize availability; permissions, financial data, and transactions must always be verified at the authoritative source. **Caching boosts performance and cuts load, yet must never replace permission checks and business correctness.**

### Further Specifications to Read

- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, Age, Cache-Control, revalidation, and stale handling.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): conditional requests, validators, and 304.
- [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861): `stale-while-revalidate` and `stale-if-error`.
