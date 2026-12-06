# Caching in Browsers, Intermediaries, and Applications

In an HTTP request–response journey, not every `GET` reaches the origin server, and not every time the server needs data does it have to query the database. **Caching** retains existing data to serve subsequent requests faster, reduce bandwidth, and lower load on downstream layers.

However, "cache" is not a single component. The same request can pass through the **browser's private HTTP cache**, a **shared cache at a CDN/reverse proxy**, and then the **application's internal or distributed cache**. These three layers differ in who manages them, how data freshness is determined, and security risks. Understanding the boundary of each layer is essential for using URLs, methods, status codes, headers, bodies, redirects, and content negotiation properly in HTTP communication.

## 1. Three Places Where Temporary Data Can Be Stored

| Cache layer | Where is it stored? | Typical unit of stored data | Who controls it? | Examples |
| --- | --- | --- | --- | --- |
| **Browser HTTP cache** (*private cache*) | On the client device, possibly in RAM or on disk | HTTP responses or representations plus required metadata | Browser, HTTP policies, and request/response config | CSS, images, public JSON |
| **Intermediary/shared HTTP cache** | CDN edge, caching reverse proxy, caching gateway | HTTP responses shareable across multiple clients per cache rules | Intermediaries, origin via HTTP headers and infra config | Product images, public pages, catalog APIs |
| **Application/data cache** | Process memory, Redis, or cache system used by the app | Objects, query results, or computed values | Application logic; TTL, invalidation, and access are app-designed | `product:42`, aggregate results, lookup metadata |

**Browser HTTP caches and shared HTTP caches** operate on HTTP caching semantics, particularly `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, and `Age`. **Application caches** typically store *business data* and do not automatically honor those HTTP headers; the application must manage TTL, consistency, and access control itself.

Key concepts to grasp:

- **Cache HIT:** the cache layer finds usable data for the current request.
- **Cache MISS:** no suitable copy exists, typically requiring forwarding to the next layer.
- **Fresh:** the stored entry is still permitted for use without asking the origin, per active rules.
- **Stale:** the stored entry is no longer fresh. It may need *revalidation*, or only be served stale in policy-permitted scenarios.
- **Revalidation:** checking with the server whether the stored representation is still valid or has changed.
- **Eviction:** removing entries to free space or per policy, even before freshness expires.
- **Invalidation:** marking a cached entry so it is no longer served as accurate after source data changes.

> **Distinction:** "Still in RAM" does not equal "still valid"; "past freshness lifetime" does not automatically mean the entire body must be re-downloaded immediately. HTTP provides revalidation mechanisms to avoid transferring unnecessary data.

## 2. Viewing the Whole Journey Across Three Layers

Suppose a user opens a product listing at `https://shop.example.test`. JavaScript sends `GET https://api.example.test/v1/products/42`:

```mermaid
flowchart LR
    C["Browser HTTP cache\nprivate"] -->|"MISS or needs revalidation"| E["CDN / Reverse proxy\nshared HTTP cache"]
    E -->|"MISS or needs revalidation"| O["Product API\norigin server"]
    O --> A["Application cache\nin-memory / Redis"]
    A -->|"MISS"| D[("Database")]
    D --> A
    A --> O
    O --> E
    E --> C
```

The arrows show *possible journeys*; not every request has to traverse every layer:

1. **Fresh browser cache HIT:** the browser returns stored data to the app without making a network request to the CDN.
2. **Browser hits the network, CDN cache HIT:** the CDN returns an HTTP response from cache; the origin receives no new request.
3. **CDN cache MISS, application cache HIT:** the origin receives the HTTP request, yet fetches data from the app cache without querying the database.
4. **All MISS:** the origin queries the database, builds the representation, and responds. Each layer may retain a copy under its **own rules**.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant E as CDN / Reverse proxy
    participant O as Origin API
    participant A as Application cache
    participant D as Database
    B->>E: GET /v1/products/42 (browser MISS)
    E->>O: GET /v1/products/42 (CDN MISS)
    O->>A: lookup product:42
    alt Application cache HIT
        A-->>O: Cached Product object
    else Application cache MISS
        A->>D: SELECT product data
        D-->>A: Product object
        Note over A: Store object with TTL
        A-->>O: Product object
    end
    O-->>E: 200 OK + JSON + Cache-Control
    E-->>B: 200 OK + JSON
    Note over B,E: Subsequent requests may HIT before origin
```

**Where is the response created?** If the CDN serves from cache, the HTTP response reaching the client can be emitted by the CDN from its stored representation. If the origin returns `200`, it still may have fetched the data from Redis instead of the database. You cannot guess cache HIT levels from the JSON body or `200 OK` status alone.

## 3. How Does an HTTP Cache Decide Whether to Store and Reuse?

An HTTP cache must determine at least three things: **whether the request and response qualify for storage, whether a stored entry matches the new request, and whether the stored entry is fresh enough to use**.

### 3.1. Basic Storage Conditions

Common examples: a successful `GET` response, headers allowing storage, an identifiable cache key, and no violation of shared/private cache restrictions. Some responses can be cached by default under HTTP rules even without an explicit `Cache-Control` header if all HTTP caching conditions are met; therefore, do not assume "no header means no caching."

An ordinary cache **does not arbitrarily store and replay every `POST` response**. `GET` and `HEAD` have common caching semantics; `POST` is cacheable only in narrow cases meeting specific standard and metadata requirements, and should not be treated as a default for data-creation APIs.

### 3.2. Cache Keys

A cache receiving a new request must locate the right stored entry. Key components typically involve **method and target URI**, and may further distinguish variants via `Vary` or cache policy.

Example:

| Request | Why might it be a different cache entry? |
| --- | --- |
| `GET /v1/products/42` | Product resource `42` |
| `GET /v1/products/43` | Different URI; must not use product `42`'s body |
| `GET /v1/products/42?locale=vi` | Query is part of the target URI |
| `GET /v1/products/42?locale=en` | Different URI/query from the Vietnamese version |
| Same URL, `Accept-Language: vi` vs. `Accept-Language: en` | If the response has `Vary: Accept-Language`, entries must be distinguished |
| Same URL, two different logged-in users | Only shareable with proper partitioning and policy; never leak user A's private response to B |

Cache implementations can use custom keys—for instance, a CDN customizing cache keys. **You must understand that policy** to avoid accidentally ignoring query strings or headers that actually alter the representation.

### 3.3. Freshness and Current Age

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
ETag: "product-42-v7"

{"id":42,"name":"Bình giữ nhiệt","priceVnd":250000}
```

`max-age=60` allows the representation to be considered **fresh for up to 60 seconds** under HTTP age calculation rules, not that the server keeps the connection open for 60 seconds. A cache computes *current age* from several inputs such as when the response was generated/received, the `Date` header, and `Age` if present.

Simple example: if a shared cache forwards a response with `Age: 20`, a downstream cache **must not reset the clock to a brand-new 60 seconds**; time already spent at the previous layer must be accounted for. Actual age can exceed `Age` due to transmission/resident delays; do not treat `60 - Age` as a complete production algorithm.

**Freshness is permission to reuse per policy, not a guarantee that database data has not changed.** If near-instant updates are needed, design lifetimes and invalidation accordingly.

## 4. Important Cache-Control Directives

`Cache-Control` can appear in both **requests** and **responses**, expressing different intent on each side. The table below mainly covers **response directives**:

| Response header | Practical meaning |
| --- | --- |
| `Cache-Control: public` | Indicates the response may be stored in a shared cache if remaining conditions allow; **does not** mean "the data is definitely harmless" |
| `Cache-Control: private` | Shared caches must not store the response; a user's private cache may store it per rules |
| `Cache-Control: no-store` | Compliant caches must not store the corresponding request/response; **not** a mechanism to purge previously stored data or guarantee no other layer persists data |
| `Cache-Control: no-cache` | **May be stored**, yet before reuse must **revalidate** with the origin/authoritative endpoint; the name often misleads |
| `Cache-Control: max-age=60` | Maximum freshness lifetime of 60 seconds relative to the response's current age |
| `Cache-Control: s-maxage=120` | Specifies freshness for **shared caches**; overrides `max-age`/`Expires` in shared caches and permits reuse under additional standard-defined conditions |
| `Cache-Control: must-revalidate` | Once stale, caches must not arbitrarily reuse without successful revalidation, even in some disconnected scenarios |
| `Cache-Control: immutable` | Declares the representation will not change during its fresh lifetime; useful for fingerprinted assets with long lifetimes |
| `Cache-Control: stale-while-revalidate=30` | Within permitted limits, cache can serve a stale copy briefly while revalidating asynchronously |
| `Cache-Control: stale-if-error=60` | Within permitted limits, cache can serve a stale copy upon qualifying errors |
| `Expires` | Specifies freshness expiration as a date; typically yields priority to `max-age`/`s-maxage` when present |

Two particularly easy-to-confuse examples:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
Content-Type: application/json

{"greeting":"Xin chào"}
```

The response above **can be kept by a private cache** but must revalidate before reuse; `private` prevents shared caches from storing it. For highly sensitive data, a more suitable policy is usually:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"accountBalanceVnd":1500000}
```

**Never slap `public` onto private data.** `public` is only a caching signal; it performs no access-control check on the content.

### How Do Request Directives Differ?

A client can send:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Cache-Control: no-cache

```

`Cache-Control: no-cache` in a **request** instructs caches not to return a stored copy without revalidating per rules. It does not automatically tell the origin to bypass Redis/application caches. Similarly, a request's `Cache-Control: no-store` instructs caches handling that request not to store per the directive; **it cannot be treated as a command to wipe all prior cached entries**.

Additionally, `Pragma: no-cache` exists for compatibility with some HTTP/1.0 environments; in modern systems, prefer explicit design using `Cache-Control`.

## 5. HTTP Revalidation Using ETag and 304 Not Modified

A stale response does not necessarily require re-downloading the entire body. A cache can **ask the server whether the representation has changed** using a *conditional request*.

### 5.1. First Pass: Storing an Entry with an ETag

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "p42-v7"

{"id":42,"name":"Bình giữ nhiệt"}
```

`ETag` is an **entity tag** provided by the server to identify a representation version. The cache retains the body and validator; the ETag value in the example is an illustrative string, not necessarily a checksum.

### 5.2. Subsequent Pass: Sending a Condition

When revalidation is needed, a cache or client can send:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v7"

```

If the representation serving `GET` still satisfies the condition, the origin can return:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Cache-Control: public, max-age=60

```

`304` **has no response body**. The cache updates appropriate metadata and uses the stored body. When the cache serves a normal response to a client that did not make a conditional request, the client can receive **`200 OK` with a body**, even though a `304` just occurred on the cache ↔ origin hop.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as HTTP cache
    participant O as Origin
    C->>K: GET /v1/products/42
    Note over K: Has stored body but stale
    K->>O: GET + If-None-Match: "p42-v7"
    O-->>K: 304 Not Modified, no body
    Note over K: Update metadata; keep stored body
    K-->>C: 200 OK + body from cache
```

If the representation **has changed**, the origin usually returns `200 OK` with the new body and validator. With a direct conditional `GET` from the client, the client itself can receive `304`; the application must hold a corresponding stored copy if it wants to reuse the data.

### 5.3. Strong ETags, Weak ETags, and Last-Modified

- **Strong ETag** (e.g., `"p42-v7"`): suitable for requirements demanding strict byte-for-byte representation comparison.
- **Weak ETag** (e.g., `W/"p42-v7"`): indicates weaker equivalence, which may suffice for cache revalidation when changes do not affect representation semantics.
- **`Last-Modified`** and **`If-Modified-Since`** provide another timestamp-based validation mechanism, typically with resolution limits.
- If a GET request carries both `If-None-Match` and `If-Modified-Since`, `If-None-Match` takes precedence under HTTP rules; do not apply both independently as two mandatory checks.

`If-Match` or other preconditions address **preventing concurrent overwrites** when updating resources; that is a different problem from `If-None-Match` in GET revalidation. Even though both involve ETags, do not confuse their usage.

## 6. Browser Caches: Private, Yet Not Just One Type

Browsers manage an HTTP cache for eligible responses, typically combining a **memory cache** and **disk cache** depending on browser, size, policy, and environment. For web pages, caching accelerates HTML, CSS, JavaScript, images, fonts, and some GET APIs.

### 6.1. Example: Loading Versioned CSS

```http
GET /assets/app.4f82b1.css HTTP/1.1
Host: static.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=31536000, immutable

/* styles from build 4f82b1 */
```

Naming assets by **content hash/fingerprint** prevents excessive staleness: when CSS changes, the build generates a new name, such as `app.a91c2d.css`. The browser fetches the new URL, while the old asset can stay cached for a long time without breaking the new UI. Ensure HTML/manifests reference the updated name on deployment.

Avoid applying `max-age=31536000, immutable` to resources that keep the same URL while **their content changes frequently**, as users could keep seeing outdated versions for a long time.

### 6.2. Example: User Profile API

For `GET /v1/me`, the response contains account-specific details. A straightforward policy when **you do not want the HTTP cache to store the response**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"u123","displayName":"User A"}
```

Another case that permits a **private cache** without sharing across users would use `Cache-Control: private` along with an appropriate lifetime/revalidation policy. The choice depends on sensitivity, freshness requirements, and how the system manages login/logout. **`private` does not mean disk encryption; it only specifies which kind of cache is allowed to store per HTTP.**

### 6.3. Fetch API and Browser Cache Modes

JavaScript can partially control how the browser uses the **HTTP cache**:

```javascript
const url = "/v1/products/42";

// Follow browser default cache policy and HTTP headers:
const a = await fetch(url, { cache: "default" });

// Do not use a cached copy before proper revalidation:
const b = await fetch(url, { cache: "no-cache" });

// Bypass browser HTTP cache for this request; do not store response there:
const c = await fetch(url, { cache: "no-store" });

for (const response of [a, b, c]) {
  if (!response.ok) {
    console.error("HTTP status:", response.status);
    continue;
  }
  console.log(await response.json());
}
```

In this example, `fetch()` can resolve to a `Response` even on `404`/`500`; the application must check the status. DNS/TLS/network errors can reject the promise with **no HTTP response** to inspect.

Distinguish that `fetch(..., {cache: "no-store"})` configures the **browser HTTP cache mode**; it is not a way to guarantee that all CDNs/proxies along the path will not cache. Server response policies and shared cache configurations remain critical.

### 6.4. Service Workers and Cache Storage

Modern browsers also have **Service Workers** that can intercept requests in their managed scope and use the **Cache Storage API** (e.g., `caches.open(...)`). This store is **distinct from the browser's automatic HTTP cache**: the app explicitly codes rules like *cache first*, *network first*, invalidation, and access control.

For example, a PWA might proactively cache certain images for offline use. You must ensure user-specific responses are not retained too long, clear them on account switch/logout if needed, and handle version updates. Do not assume `Cache-Control: no-store` automatically clears entries that application code explicitly wrote into Cache Storage.

## 7. Shared Caching at CDNs and Reverse Proxies

A shared cache can serve **many different clients**, making it great for optimizing public data while carrying greater risk if misconfigured.

### 7.1. A CDN Cache HIT in Practice

```mermaid
sequenceDiagram
    autonumber
    participant A as Browser A
    participant E as CDN edge
    participant O as Product origin
    participant B as Browser B

    A->>E: GET /v1/products/42
    E->>O: GET /v1/products/42 (MISS)
    O-->>E: 200 + JSON + Cache-Control: public
    E-->>A: 200 + JSON

    B->>E: GET /v1/products/42
    Note over E: Fresh HIT
    E-->>B: 200 + JSON from cache
    Note over O: Does not receive GET from Browser B
```

User B gets data faster and the origin avoids processing a new request. However, if the server accidentally caches `GET /v1/me` as **public** under the same cache key for all users, B could receive A's data. Therefore, shared caches must verify **cacheability, cache keys, variants, and data scope** accurately.

### 7.2. Authorization and Cookies

A shared HTTP cache **must not by default reuse** responses to requests carrying `Authorization`; the HTTP standard defines specific conditions/directives allowing shared reuse, such as certain explicit response directives. For per-user APIs, the safest and clearest practice is usually **disallowing shared cache reuse**, or designing dedicated cache keys/partitioning with strict controls.

`Cookie` does not automatically forbid **every** response from being cached under all HTTP rules, yet content varying by session/cookie poses a serious real-world risk if a shared cache does not separate sessions. Do not rely on `Vary: Cookie` as a catch-all solution for sensitive data; it can cause cache explosion and still requires proper security policies, access control, and cache keys.

### 7.3. s-maxage and Lifetimes Across Layers

An origin can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120
ETag: "catalog-v12"

{"items":[{"id":42,"name":"Bình giữ nhiệt"}]}
```

Assuming the response is cacheable, **private caches** typically use `max-age=30`, while **shared caches** use `s-maxage=120` for freshness. That does not mean every cache is forced to hold data for that full duration: it can **evict** early due to memory limits or operational policy.

When multiple CDNs/reverse proxies are chained, each layer must calculate response age and reuse conditions properly; caching at a layer closer to the client **does not imply** downstream layers will see a new request.

### 7.4. Cache Keys, Vary, and Content Negotiation

Suppose the origin returns Vietnamese or English content based on a request header:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=120
Vary: Accept-Language

{"message":"Xin chào"}
```

`Vary: Accept-Language` requires caches to distinguish requests by that header's value when selecting a stored entry. If the server uses `Accept` to pick JSON/PDF or `Accept-Encoding` to pick compressed variants, policy must ensure variants are separated properly. Never serve Vietnamese JSON to an English request merely because the URL matches when the representation genuinely depends on that header.

A CDN can use a **custom cache key** different from HTTP defaults. A key that strips query parameters `?currency=USD` or `?currency=VND` can serve the wrong price/unit if the query affects the response. Identify **every component that alters the response** before optimizing cache keys.

### 7.5. CDNs Can Serve Redirects and Errors from Cache or Policy

Caching is usually associated with `GET`, yet cacheable responses do not have to carry status `200`: some redirect or error responses can be cached under their corresponding rules and metadata. For instance, a `301` or `308` response can be reused per policy, keeping clients redirecting even after origin paths change.

A gateway/CDN can also return `403` from policy, `429` from quota, or `503` when overloaded. An edge-emitted status **does not prove the origin received the request**. Investigation requires per-hop logs/tracing and distinguishing **cache HIT/MISS** from **policy rejection**.

## 8. Application Cache: Storing Business Data on the Server Side

**Application caches** differ from HTTP caches because the app typically stores *values prior to constructing a response*: product objects, query results, configuration data, or computed results. They can run as:

- **In-memory per instance:** fast and simple, yet each origin replica has its own copy; restarts lose data and synchronization is hard.
- **Distributed cache** like Redis: shared across replicas, making updates easier to share; trades off network latency, connection limits, eviction policies, and separate infrastructure.
- **Library/ORM or data-access-layer caches:** often avoid repeated queries, but require understanding the tool's transactions, identity, TTL, and invalidation.

Do not confuse `Cache-Control: max-age=60` on an HTTP response with a Redis TTL. Both values can be designed to coordinate, yet **they do not synchronize automatically**.

### 8.1. The Cache-Aside Pattern

A common pattern is **cache-aside (lazy loading)**: the app checks the cache first; on MISS it reads the data source, writes to the cache, and returns the result.

```mermaid
flowchart TD
    R["Origin handler receives GET /v1/products/42"] --> L{"App cache has product:42?"}
    L -->|"HIT"| V["Read object from cache"]
    L -->|"MISS"| DB[("Read database")]
    DB --> W["Write object to cache with TTL"]
    W --> V
    V --> HTTP["Create HTTP response + headers"]
```

The pseudocode below illustrates the **logic**, not a specific Java cache library:

```java
// PSEUDOCODE: custom cache/repository interfaces.
Product getProduct(long id) {
    String key = "product:" + id;

    Product cached = productCache.get(key);
    if (cached != null) {
        return cached;
    }

    Product fresh = productRepository.findById(id);
    if (fresh == null) {
        return null; // Controller decides 404
    }

    productCache.put(key, fresh, Duration.ofSeconds(60));
    return fresh;
}

// Upon successful update, the app proactively evicts old cache.
void updateProduct(long id, UpdateProductCommand command) {
    productRepository.update(id, command);
    productCache.evict("product:" + id);
}
```

The pattern above explains the idea, yet **does not solve all race conditions**. For instance, a request reading stale data before an update and writing to cache after another request evicts can **repopulate the cache with stale data**. Production systems need a sound consistency strategy, such as versions in cached values, ordered update/invalidation control, transaction/outbox, or other suitable approaches.

### 8.2. TTL and Invalidation in Application Caches

| Mechanism | Advantage | Trade-off to consider |
| --- | --- | --- |
| Fixed TTL | Easy to implement, data expires automatically | Data can be stale until TTL expires |
| Evict after data write | Shrinks staleness window | Must know every affected cache key; races can occur |
| Write-through | Updates cache during data write | Must handle cache/storage consistency on failures |
| Event-driven invalidation | Multiple services/instances can receive data-change signals | Event delay, ordering, retries, and duplicates must be handled |
| Versioned keys/values | Helps detect or avoid stale entries | Must manage versions, old entries, and key lifecycles |
| Do not cache sensitive business state | Lowers risk of wrong data | Increases database load or compute cost |

If multiple instances maintain RAM caches, a change on one instance **does not automatically** delete data on other instances. Distributed caches or event broadcasts can help, though the system must still define an acceptable level of *eventual consistency*.

### 8.3. Cache Stampede and Fallback

When a hot key expires, many requests MISS simultaneously and hit the database concurrently. This is commonly called a **cache stampede**. Mitigations depending on the situation include **single-flight/request coalescing**, TTL jitter, proactive refresh, load shedding, or bounded stale usage.

If Redis fails, the origin needs a clear policy: bypass cache to read the database, return an error, or enter a suitable degraded mode? **Do not turn the cache into a single point of failure** without load control and fallback. Yet also never serve stale prices or stock if the business requires transaction-time accuracy.

## 9. Two Cache Layers Do Not Automatically Synchronize

Consider an illustrative timeline:

| Time | Origin/database data | App cache | CDN cache | Browser cache |
| --- | --- | --- | --- | --- |
| `t=0` | Price = 250,000 | MISS, then stores 250,000 | MISS, then stores old JSON | MISS, then stores old JSON |
| `t=10s` | Price changes to 260,000 | May have been evicted | 250,000 copy still fresh if not purged/expired | 250,000 copy may still be fresh |
| `t=20s` | 260,000 | Possibly 260,000 | May serve 250,000 | May serve 250,000 without network |
| After freshness expires and revalidates | 260,000 | Possibly 260,000 | Revalidates with origin, gets new representation/validator | Revalidates or receives update via CDN |

This is a **hypothetical scenario** with illustrative TTLs; exact timings depend on `Cache-Control`, `Age`, CDN policies, and browser behavior. The key lesson is: **deleting Redis after an update does not delete CDN/browser caches**. Conversely, purging a CDN does not automatically clear object caches inside every origin replica.

Choose business goals first:

- **Fingerprinted assets:** use long TTLs and new URLs per build.
- **Slowly changing public data:** moderate TTLs, `ETag` for revalidation.
- **Personal information:** restrict shared caches; consider `private`/`no-store` appropriately.
- **Prices, promotions, inventory counts:** separate display data from data used to **confirm transactions**; checkout steps must consult authoritative sources rather than relying solely on recently cached JSON.
- **Payments/access permissions:** prioritize exact checks at business execution time, avoiding security decisions from potentially stale copies.

## 10. Invalidation When Data Changes

### 10.1. Distinguishing Three Actions

1. **Expiration:** wait for freshness/TTL to expire; simple, yet introduces a staleness window.
2. **Revalidation:** keep body and ask origin using a validator; if unchanged, typically receive `304`; if changed, receive `200` with new body.
3. **Purge/invalidation:** proactively mark cached entries unusable via the CDN's or application's API/mechanism.

HTTP defines **invalidation rules for certain successful responses of unsafe methods** such as `POST`/`PUT`/`DELETE` on related URIs within the standard's scope. However, this **does not guarantee all caches of all related endpoints are refreshed**. For example, updating `PUT /v1/products/42` does not automatically clear caches for `GET /v1/catalog`, `GET /v1/search?q=...`, or offline mobile apps.

### 10.2. Product Update Flow

```mermaid
sequenceDiagram
    autonumber
    participant A as Admin client
    participant O as Product origin
    participant D as Database
    participant R as Redis app cache
    participant E as CDN edge

    A->>O: PUT /v1/products/42 (new price)
    O->>D: Write change
    D-->>O: Success
    O->>R: Evict/version product:42
    O-->>A: 200 OK / 204 No Content
    Note over O,E: After commit, can issue purge/invalidation per designed mechanism
    O->>E: Purge related keys/URLs (if supported)
    E-->>O: Confirm purge processing per API
```

This diagram illustrates an implementable flow. In practice, issuing purges and asynchronous handling require error/retry control; a successful response from a purge API **does not necessarily mean every edge node has deleted the entry immediately**. Because browser HTTP caches lack a universal purge channel across all devices, combine versioned URLs, TTLs, and revalidation.

### 10.3. Cache Consistency Does Not Replace Transactions

Orders, payments, or inventory deductions must be confirmed against a data source with proper consistency guarantees. A client may view stale stock levels via cache; the server must still check business conditions when executing `POST`. If a client times out after a write operation, retries must account for **idempotency keys** and possible prior execution; caching does not solve the "no response received yet server committed" problem.

## 11. Caching with Redirects, Content Negotiation, and HTTP Versions

### Redirects

Some redirect responses can be cached under HTTP depending on status and metadata. For instance, `301`/`308` can hold redirect results longer than expected, continuing to send users to old/new URLs even after origin configuration changes. When migrating APIs, account for TTLs and redirect rollback strategies.

`307`/`308` require clients to keep method/body when automatically following redirects; `303` typically switches to `GET` (except `HEAD`). **Caching a redirect response** and **forwarding a request to an upstream by a proxy** are two different mechanisms.

### Content Negotiation

An origin can produce JSON or PDF based on `Accept`, Vietnamese or English based on `Accept-Language`, and compressed responses based on `Accept-Encoding`. Shared caches must ensure the right variant matches the request via `Vary` or a compliant equivalent.

If a gateway transforms a body (compression, language change, media type conversion), metadata such as `Content-Type`, `Content-Encoding`, length, and validators must match. Never reuse an `ETag` describing an old representation inaccurately after body bytes have changed.

### HTTP/1.1, HTTP/2, and HTTP/3

HTTP caching is **HTTP-layer semantics**, not tied to HTTP/1.1's text line format. The browser can speak HTTP/3 to the CDN, the CDN HTTP/2 to a proxy, and the origin HTTP/1.1; fields like `Cache-Control`, `ETag`, and `Vary` retain meaning across relevant hops.

**Connection reuse** is not synonymous with **serving a response from cache**. Keep-alive, connection pools, and HTTP/2 multiplexing save connection overhead; caching saves re-transferring or re-computing representations. These two optimizations are independent though often used together.

## 12. Hands-On Cache Inspection with curl

`*.example.test` URLs are illustrative only; replace them with a live API host in your practice environment.

### 12.1. Inspecting Headers and Status

```bash
# Display status, headers, and body of GET
curl --include \
  --header 'Accept: application/json' \
  https://api.example.test/v1/products/42

# Observe details of the client hop curl communicates with
curl --verbose \
  https://api.example.test/v1/products/42
```

Look for headers such as `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, and `Age`. Some CDNs supply proprietary headers like `X-Cache` or `CF-Cache-Status` hinting at HIT/MISS, though they are **not universal standards**, and public headers do not replace internal logs/cache metrics.

### 12.2. Sending Conditional GET

Suppose the first response provided `ETag: "product-42-v7"`:

```bash
curl --include \
  --header 'If-None-Match: "product-42-v7"' \
  https://api.example.test/v1/products/42
```

If the corresponding representation is unchanged and conditions are met, you can receive `304 Not Modified` with no body. If the content changed or the server does not return a conditional response in that case, you can receive `200 OK` with a body. Check the **actual received status**—do not attempt to parse JSON from a `304` body.

### 12.3. Requesting Revalidation

```bash
curl --include \
  --header 'Cache-Control: no-cache' \
  https://api.example.test/v1/products/42
```

This request header instructs caches to revalidate instead of serving an unvalidated copy. However, it does not prove the origin app bypassed Redis or database caches; that is a separate mechanism.

### 12.4. Observing the Effect of Vary

```bash
curl --include \
  --header 'Accept-Language: vi' \
  https://api.example.test/v1/products/42

curl --include \
  --header 'Accept-Language: en' \
  https://api.example.test/v1/products/42
```

If the API truly negotiates language via this header, the response must include corresponding metadata and caches must select the right copy. If the API uses `?locale=...` instead of headers, the URL/query itself distinguishes data; do not add unnecessary `Vary` headers just because multiple languages exist.

### 12.5. Inspecting Cache in DevTools

In the browser's **Network** tab, inspect method, status, response headers, `Size/Transferred`, timing, and *memory cache/disk cache* indicators if displayed by the browser. Remember:

- Depending on DevTools, enabling **Disable cache** usually applies only while DevTools is open and alters observed behavior; it does not represent typical user behavior.
- `304` can appear on a revalidation request while the UI still displays the representation from cache.
- A request hitting the network to the CDN can be a **CDN cache HIT**, even though the Network tab shows no browser memory cache marker.
- Service Workers can intervene independently; inspect Service Worker/Cache Storage status when data disagrees with expected HTTP headers.

## 13. Diagnosing a "Stale" Response Layer by Layer

Suppose a user just updated a product price yet the page still displays the old price. Do not immediately purge every cache before identifying which layer caused the issue.

| Step | What to inspect | Meaning |
| --- | --- | --- |
| 1. Browser | Was a request sent? Response from memory/disk/service worker? `Cache-Control` and timing? | Determine if the browser served a stale copy itself |
| 2. Edge/CDN | Cache key, `Age`, HIT/MISS, `Vary`, TTL, purge status, edge logs | Identify a stale copy in shared cache |
| 3. Gateway/reverse proxy | Any caching, response transforms, redirects, or different route? | Avoid looking at the wrong service/target |
| 4. Origin | Did the request reach the handler, which body/validator did it return? | Determine original response data |
| 5. App cache | Key, TTL, version, invalidation, which replica handled it? | Find stale object in memory/Redis |
| 6. Database | Did transaction commit, replica/read lag, querying right data? | Verify authoritative business data source |
| 7. Response path | Were `ETag`, `Vary`, `Content-Encoding` altered, or stale fallback used? | Check mismatched variants/metadata |

Looking at **`HTTP 200`** alone cannot distinguish a cache HIT from a MISS. When investigating across systems, attach a **trusted request/trace ID** and compare logs from edge, gateway, origin, and application cache. Avoid logging tokens, cookies, personal data, or full sensitive bodies.

### Common Configuration Mistakes

- **Forgetting `Vary`:** shared cache returns the wrong language/format representation.
- **Cache key drops query:** all currencies or filters share one body.
- **Caching private data as public:** leaks user/tenant info.
- **Only clearing Redis:** CDN/browser still hold old copies.
- **Setting overly long TTLs for mutable-content URLs:** users do not see updates.
- **Using `no-cache` thinking it prevents storage:** responses can still be stored; they only require revalidation before reuse.
- **Using `no-store` thinking it wipes old data everywhere:** it is a directive not to store for that transaction, not a system-wide purge command.
- **Equating `304` with empty JSON:** `304` has no body; reuse the stored representation or fetch fresh data as appropriate.
- **Confusing browser HTTP cache with Service Worker Cache Storage:** two mechanisms with different control and invalidation rules.
- **Confusing caching with connection pooling:** a reused connection can still send new requests to the origin.

## 14. Self-Check Exercises

**Scenario A.** The browser receives `Cache-Control: private, max-age=60` for an order page. Can the CDN store the response in its shared cache? Can the browser reuse the stored copy while still fresh?

**Scenario B.** The origin returns `Cache-Control: no-cache`. Is the cache strictly forbidden from holding the body? When the next request arrives, what must the cache do?

**Scenario C.** A CDN holds a stale copy with `ETag: "p42-v7"`. It sends `If-None-Match: "p42-v7"` and the origin returns `304`. Does the CDN need to re-download the JSON? What status can the end client receive?

**Scenario D.** An app deletes key `product:42` in Redis after a price update, yet the browser still sees the old price. Name at least two other layers that might still hold the data.

**Scenario E.** The `GET /v1/report` response switches between Vietnamese and English depending on `Accept-Language`. Why must a shared cache consider `Vary`?

**Scenario F.** The origin sends `Cache-Control: public, max-age=30, s-maxage=120`. Why might the browser and CDN evaluate freshness differently?

**Scenario G.** A page serves `/assets/app.abc123.js` with a long TTL and `immutable`. When JavaScript changes in the next deployment, how can it be updated safely without clearing caches on every user's machine?

**Scenario H.** A `POST /v1/payments` request times out after sending. Can we rely on caching to decide whether resending is safe? What needs checking on the server side?

### Reference Answers

1. A: `private` forbids shared caches from storing it. The browser's private cache may reuse it while fresh and other cache conditions are met.
2. B: `no-cache` still allows storage, yet requires revalidation before using the stored copy.
3. C: When `304` confirms the representation has not changed, the CDN can use its stored body and send `200` + body to a client making an unconditional request; if the client sent a matching condition itself, the client can receive `304`.
4. D: Browser HTTP cache, Service Worker Cache Storage, or CDN/reverse proxy. Each layer has its own TTL/invalidation mechanism.
5. E: `Vary: Accept-Language` prevents caches from mistakenly serving the Vietnamese version to English requests and vice versa.
6. F: `s-maxage` applies to shared caches; `max-age` governs private caches under applicable conditions. Current age still has to be calculated correctly.
7. G: Publish the asset under a **new fingerprinted filename** and update HTML/manifests to reference the new URL.
8. H: No. The server may already have created the payment even though the client received no response; an **idempotency key**, result lookup, and contract-compliant retry flow are needed.

---

**Remember:** The **browser's HTTP cache** has client-private scope; **CDN/reverse proxy shared HTTP caches** can serve multiple clients; **application caches** store business data before the origin constructs an HTTP response. These layers differ in cache keys, lifetimes, access permissions, and invalidation. To prevent stale data or leaking private data, design `Cache-Control`, `ETag`/`304`, `Vary`, cache keys, TTLs, and refresh policies for **each layer**, and trace request–response paths to know which layer actually served the request.
