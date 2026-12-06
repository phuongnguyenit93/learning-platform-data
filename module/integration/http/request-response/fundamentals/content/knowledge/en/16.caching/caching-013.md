# Cache Invalidation After Data Mutation Operations

An HTTP cache makes applications faster by reusing responses from previous requests. When data on the server changes, a stored response can become **stale**. Without a well-designed **invalidation** mechanism, users may successfully edit a product yet still see the old price on page reload, delete an item yet still see it in the list, or log out yet continue seeing information from the previous session.

In the HTTP request–response journey, several concepts must be clearly distinguished:

- **Invalidation:** marking or removing a cached entry so it is not reused as a valid response without revalidation.
- **Expiration:** a stored entry exceeding the time it is permitted to be considered *fresh* under `Cache-Control` and HTTP rules. A stale entry can still exist to be revalidated.
- **Revalidation:** the cache uses conditions such as `If-None-Match`/`ETag` or `If-Modified-Since`/`Last-Modified` to ask the server whether the old copy can continue to be used.
- **Purge/eviction:** actively removing one or more entries from a CDN, proxy, application cache, or client-side cache.
- **Refresh:** fetching a new version to replace stale data; this can happen after invalidation or when the old entry expires.

No single "clear cache" operation applies automatically to every browser, CDN, service worker, Redis, and database simultaneously. You must identify **which entries are stored, where they live, what their keys are, which components witness the update, and how quickly users need to see the new data**.

## 1. A Confusing Scenario: Update Succeeds Yet GET Still Returns Stale Data

Suppose a product API allows reading and editing prices:

```http
GET /api/products/42 HTTP/1.1
Host: shop.example.com
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=180
ETag: "product-42-v3"

{"id":42,"name":"Thermos bottle","price":250000}
```

A cache can store this response; the browser is allowed to use the *fresh* copy for 60 seconds per `max-age`, while a shared cache such as a CDN can apply 180 seconds per `s-maxage` if other caching conditions are met.

An administrator changes the price from 250,000 to 260,000. The database writes the new price, yet two places may still hold the old response:

```text
User A's browser:    GET /api/products/42 -> response v3
CDN region X:        GET /api/products/42 -> response v3

Origin database:     product 42         -> data v4
```

At this point, two different questions must be asked:

1. **Is there a way to force caches that witnessed the edit operation to discard v3?** HTTP defines rules to invalidate certain URIs when a cache observes a request using an unsafe data-modifying method and a non-error response.
2. **How do other caches, which never witnessed the edit, learn about data v4?** Through TTLs, revalidation, purging, versioned URLs, or dedicated update mechanisms.

This is the core of invalidation: **a mutation at the origin does not automatically broadcast a signal to clear every cache across the Internet**.

## 2. What Does HTTP Automatically Invalidate After Unsafe Methods?

In HTTP, methods are categorized by semantics:

| Method | Safe? | Data Change Expectation | Direct Impact on Invalidation |
|---|---|---|---|
| `GET` | Yes | Read-only; not used to perform a requested state change. | Does not automatically trigger invalidation rules because it is a safe method. |
| `HEAD` | Yes | Retrieves representation metadata without a body. | Has specific rules for updating/evaluating cached responses, but is not a mutation. |
| `POST` | No | Performs an action, creates a resource, or processes data. | A cache seeing a non-error response to this request must perform HTTP invalidation. |
| `PUT` | No | Creates/replaces target resource state per PUT semantics. | Same as POST. |
| `PATCH` | No | Partially modifies a resource. | Same if the cache processes that method and response. |
| `DELETE` | No | Removes the association between the target resource and its current functionality. | Same if the cache processes that method and response. |

**Safe** does not mean **idempotent**. For example, `PUT` and `DELETE` are unsafe methods that carry idempotent semantics; `POST` and `PATCH` must not be assumed to be idempotent by default. That distinction matters when clients retry mutations, though all of them require consideration with caches after data changes.

### Standard HTTP Cache Invalidation Rules

Under HTTP caching semantics, **a cache receiving a non-error status response (2xx or 3xx) to a request using an unsafe method** must invalidate stored entries matching:

1. **The request's Target URI**: the URI targeted by the POST/PUT/PATCH/DELETE request.
2. **The URI in the `Location` header**, if present.
3. **The URI in the `Content-Location` header**, if present.

For URIs taken from `Location` or `Content-Location`, the cache **must not** invalidate URIs whose origin differs from the target URI's origin; this restriction prevents one response from arbitrarily affecting another website's cache.

Understand the boundaries accurately:

- The rule applies to **caches that actually observe and process the unsafe request's response**. A CDN that only receives GET requests while PATCH goes directly to the origin over another path cannot know about that mutation via this HTTP rule.
- Invalidating the target URI **does not generalize to clearing all URIs containing related data**. Editing `/products/42` does not automatically invalidate `/products?page=1`, `/search?q=bottle`, or `/recommendations`.
- **4xx/5xx** responses do not trigger this rule; you cannot infer that data changed merely because the server received an unsafe request.
- Systems with custom cache keys, proxy routing, or edge policies still need actual deployment verification; do not assume every CDN observes/follows the same request path.
- `Location` is commonly used in resource creation or redirect responses. It is not an arbitrary list of cache keys for purging multiple resources.

Do not replace `POST`/`PATCH` with `GET` just to make "calling the API easier": performing a data-mutating action via GET can cause browsers, crawlers, or proxies to treat it as a safe read, creating unwanted side effects and losing proper invalidation semantics.

## 3. Tracing a Specific GET → PATCH → GET Sequence

### Step A: Read and Cache the Product

```http
GET /api/products/42 HTTP/1.1
Host: shop.example.com
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=180
ETag: "product-42-v3"

{"id":42,"name":"Thermos bottle","price":250000}
```

Browsers or CDNs can store representation v3 according to HTTP policy.

### Step B: Update Using an Unsafe Method

The client sends a state-changing request to the same target URI:

```http
PATCH /api/products/42 HTTP/1.1
Host: shop.example.com
Content-Type: application/merge-patch+json
If-Match: "product-42-v3"

{"price":260000}
```

The server processes the update, writes the data successfully, and responds:

```http
HTTP/1.1 204 No Content
ETag: "product-42-v4"
Cache-Control: no-store
```

`204 No Content` is a successful response **with no body**. The `If-Match` header on the PATCH request protects against updates based on a stale version: if the current validator no longer matches, the server can return `412 Precondition Failed` instead of accepting an overwrite. This is **write-time concurrency control**, distinct from a cache using `If-None-Match` to revalidate on read.

When the browser's HTTP cache processes this PATCH/204 pair, it must invalidate stored representations for the target URI `/api/products/42` per HTTP rules. A shared cache behaves the same way **if it itself sees that PATCH request/response**. However, a different CDN or another user's browser that knows nothing of this event may still keep v3.

### Step C: Read Again

The client sends:

```http
GET /api/products/42 HTTP/1.1
Host: shop.example.com
```

If the cache has been invalidated or no longer has an eligible entry to use, the request must be fetched from a fresher source along the system's request path. The origin can respond:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=180
ETag: "product-42-v4"

{"id":42,"name":"Thermos bottle","price":260000}
```

This is the desired outcome **if the data source read by the origin is also fresh**. If the backend layer still holds a stale application cache, GET can still return v3 even though the HTTP cache invalidated properly.

```mermaid
sequenceDiagram
    participant A as Client A
    participant C as HTTP cache seeing PATCH
    participant S as Origin
    participant D as Data
    A->>C: GET /products/42
    C->>S: GET (miss)
    S->>D: Read v3
    D-->>S: v3
    S-->>C: 200 + ETag v3
    C-->>A: 200 v3 (stored in cache)
    A->>C: PATCH /products/42 (If-Match v3)
    C->>S: Forward PATCH
    S->>D: Write v4
    D-->>S: Success
    S-->>C: 204 No Content
    Note over C: Invalidate stored entry for target URI
    C-->>A: 204
    A->>C: GET /products/42
    C->>S: GET (miss / must fetch fresh)
    S->>D: Read v4
    D-->>S: v4
    S-->>C: 200 + ETag v4
    C-->>A: 200 v4
```

The diagram shows one illustrative cache on the path. In real systems, there can be many independent caches; one cache seeing PATCH does not mean all other caches see it.

## 4. A Single Write Operation Often Affects Multiple URLs

When editing the price of product 42, the change may appear in many responses:

```text
GET /api/products/42                  -> product 42 details
GET /api/products?page=1             -> product listing
GET /api/products?category=drinkware  -> related category
GET /api/search?q=bottle              -> search results
GET /api/home                        -> featured products
GET /api/cart                         -> user-specific cart
```

Target-URI invalidation on PATCH solves only the direct piece. It **does not automatically infer the business dependency graph** across URLs. For the remaining responses, the application must implement one of these mechanisms:

- **Short TTL:** accept stale data for a bounded window using a reasonable freshness lifetime.
- **Revalidation:** use `ETag`/`Last-Modified` so caches check back on expiration or when required.
- **CDN purge by URL/cache key/tag:** actively remove related stored entries upon an update event.
- **Versioned URLs:** change the URL when content is immutable per version, typically suited for prebuilt CSS/JS/images rather than dynamic listing APIs.
- **Client-side cache updates:** delete or refresh application state after mutation; still must handle other users or tabs holding stale data.

For example, a business event `ProductUpdated(id=42)` could correspond to:

| Changed Data | Affected HTTP Response | Suggested Strategy |
|---|---|---|
| Product details | `/products/42` | Target URI invalidated if cache sees mutation; can purge CDN or revalidate. |
| Listing page containing the product | `/products?page=1` and other variants | Short TTL, purge by cache tag/URL list, or resource versioning. |
| Search results | `/search?q=...` | Acceptable TTL or index/tag-based invalidation if fast updates are required. |
| Personal cart | `/cart`, `/api/me/cart` | Avoid shared caching; update user-specific state and configure private cache policy. |
| Inventory data for order checkout | Inventory check endpoint | Do not rely on stale caches for transaction decisions; verify at a sufficiently fresh source. |

A listing with many query parameters (`page`, `sort`, `filter`) can generate hundreds of variants in a CDN. Deleting only `/products?page=1` does not necessarily delete `/products?page=2`. Provider purge APIs may also operate by full URL, prefix, surrogate key/tag, or special rules; check the actual contract and configuration.

## 5. TTL Does Not Mean Immediate Invalidation

Suppose at 10:00, the `GET /products/42` response is stored with:

```http
Cache-Control: public, max-age=60, s-maxage=300
ETag: "product-42-v3"
```

At 10:01, the data changes to v4. Without a purge or visible invalidation, a CDN holding v3 still *fresh* under `s-maxage=300` can continue returning v3 during its lifetime. Having `max-age=60` in the browser does not force the CDN to refresh every 60 seconds when the shared cache has a longer `s-maxage`.

Distinguish these two statements:

- **"The stored entry will stop being fresh after X seconds."** This is a freshness policy driven by cache lifetime.
- **"Users will see new data immediately after a mutation."** This is a consistency requirement requiring cross-layer invalidation/refresh mechanisms.

A long TTL boosts cache hits but widens the window of displaying stale data without purging. Too short a TTL causes extra requests to the origin and can reduce cache benefit. TTLs should be chosen per resource based on staleness tolerance, not a single blanket number for every endpoint.

### Do Not Confuse Cache-Control Directives

| Mechanism / Header | What Does It Do? | What Does It NOT Guarantee? |
|---|---|---|
| `Cache-Control: no-store` (response) | Tells compliant caches not to store that response/request. | Does not retroactively erase older entries already cached before the new header appeared. |
| `Cache-Control: no-cache` (response) | Allows storage, but requires revalidation before reusing the stored copy. | Does not guarantee the backend skips its application cache. |
| `Cache-Control: max-age=0` | Sets the response freshness lifetime to 0. | Does not mean deleting the stored entry; revalidation may still occur. |
| `Cache-Control: private` | Forbids shared caches from storing the response; private caches may store if other conditions allow. | Does not forbid caching in the browser. |
| `Cache-Control: must-revalidate` | Restricts reusing a stale response without revalidation per the rules. | Does not cause a still-fresh entry to self-update after a mutation elsewhere. |
| `ETag` + `If-None-Match` | Enables revalidating stored representations and potentially receiving `304`. | Does not automatically detect changes if the origin compares against stale application data. |
| CDN purge | Removes/marks stale entries within the applicable scope per CDN API/policy. | Does not automatically clear browser caches, Redis, all other CDNs, or JavaScript state. |

A request:

```http
GET /api/products/42 HTTP/1.1
Host: shop.example.com
Cache-Control: no-cache
```

asks HTTP caches not to reuse stored copies without successful revalidation. This is a **freshness checking** tool, not a command to flush Redis or purge an entire CDN.

## 6. Revalidating with ETag After Data Changes

When a response is stale or the client requires revalidation, a cache can send:

```http
GET /api/products/42 HTTP/1.1
Host: shop.example.com
If-None-Match: "product-42-v3"
```

If the current representation is still v3, the origin can return:

```http
HTTP/1.1 304 Not Modified
ETag: "product-42-v3"
Cache-Control: public, max-age=60
```

`304` contains no new resource body; the cache updates metadata for the matching stored entry. If the representation is now v4, the origin must return the new content:

```http
HTTP/1.1 200 OK
ETag: "product-42-v4"
Content-Type: application/json
Cache-Control: public, max-age=60

{"id":42,"name":"Thermos bottle","price":260000}
```

The validator must reflect the **representation** sent by HTTP to the client. If responses depend on language, format, or other variants, ETag and `Vary` design must stay aligned so a validator is never misapplied across different representations.

**Data source warning:** if the origin uses a Redis cache holding v3 to answer `If-None-Match: "v3"`, the server may return `304` even though the database already holds v4. The HTTP cache did its revalidation job properly, yet the backend supplied a stale validator. Therefore, app-cache invalidation and HTTP validators must both rely on an authoritative source/version.

### If-Match and If-None-Match Solve Two Different Problems

| Conditional Header | Common Case | Purpose |
|---|---|---|
| `If-None-Match: "v3"` with `GET` | Cache/client holds v3 and wants to read again. | Avoid downloading the body if unchanged; may receive `304`. |
| `If-Match: "v3"` with `PATCH` or `PUT` | Client wants to edit based on version v3. | Prevent overwriting someone else's changes; may receive `412` on version mismatch. |

An API should design its conditional read mechanism and conditional update mechanism separately. `304` does not confirm a write succeeded; `412` does not automatically handle purging cached copies of related URLs.

## 7. CDN Purging: When Is It Needed and What Is Its Scope?

When the business requirement is "after an edit, new content must appear soon across all CDN regions," waiting solely for TTL expiration may be insufficient. The application can call the CDN's invalidation API after data changes.

Common options:

| Invalidation Method | Typical Scope | Trade-offs |
|---|---|---|
| **Exact URL purge** | One resource/path and its variants per CDN contract. | Easy to understand, but requires knowing which query/headers belong to the cache key. |
| **Prefix/path purge** | A group of paths, if supported by the CDN. | Convenient for catalogs, but can clear overly broadly. |
| **Tag / surrogate key purge** | Every response tagged with e.g. `product-42`. | Precise for dependency graphs, but requires consistent tagging at response generation time. |
| **Purge entire zone** | Most/all cache in a broad scope. | Risk of traffic spikes hitting the origin; rarely suitable for routine updates. |
| **Soft purge** | Marks stored entries stale, possibly keeping them for revalidation or policy-governed serving. | May still expose stale content under some conditions; CDN-dependent. |

Exact names and semantics vary by provider. There is no universal HTTP `PURGE` method automatically supported by all browsers/proxies/CDNs like GET/POST. Many CDNs provide authenticated, rate-limited management APIs.

### Using Cache Tags for One-to-Many Relationships

For example, these responses all contain product 42:

```text
GET /products/42
  Cache tag: product-42

GET /products?category=drinkware&page=1
  Cache tag: product-42, category-drinkware

GET /home
  Cache tag: product-42, home-featured
```

When the product changes, a single purge command by tag `product-42` can invalidate those tagged stored entries, **if the CDN supports and ingests this tag from the response**. In design, avoid exposing sensitive metadata through cache-management tags/headers; implementation details depend on the platform.

### Safe Order of Operations

An illustrative sequence for updating a product:

```text
1. Authenticate and authorize the PATCH/PUT request.
2. Check write preconditions (e.g., If-Match) and validate the payload.
3. Write to the primary data source and commit the transaction.
4. Invalidate or update affected application caches.
5. Emit a ProductUpdated event and purge/mark stale related CDN responses.
6. Refresh state in the active frontend; reflect the result or synchronization wait policy.
7. Monitor purge results and verify affected GET paths.
```

In practice, steps 4–5 may require post-commit events, a transactional outbox, or retry mechanisms to avoid a situation where **the database committed yet the purge notification was lost**. Some systems perform synchronous invalidation before reporting success to meet read-after-write requirements; others accept bounded eventual consistency and communicate it clearly to clients.

Do not assume sending a purge command means it has **completed across every edge**. Check the result, propagation state, and latency according to your CDN's contract.

## 8. Two Race Conditions That Easily Bring Stale Cache Back

### Race 1: Repopulating Stale Data After Cache Deletion

```text
T0  Read request A misses cache, starts loading product v3 from slow source.
T1  Write request B updates product to v4.
T2  B deletes key product:42 in application cache.
T3  A finishes with v3 data and writes v3 back into cache.
T4  Read request C hits v3 -> stale data reappears.
```

In this example, invalidation ran, yet a slow fetch **overwrote newer state with old state**. This can be addressed using versioned keys, compare-and-set by version, avoiding caching excessively old fetches, or controlled per-key synchronization. Required consistency determines the engineering choice.

### Race 2: Purge Runs Before the New Data Source Is Ready

```text
T0  Update request begins.
T1  CDN purges /products/42.
T2  A new GET arrives at CDN, misses, and calls origin.
T3  Origin still reads v3 because DB hasn't committed or replica/app cache isn't updated yet.
T4  CDN stores response v3 with a fresh TTL.
T5  v4 update transaction finally commits.
```

The result is a v3 copy whose TTL was just "refreshed." The order of commit, application cache invalidation, replica sync, and CDN purge must align with read-after-write needs; with multiple replicas, reading from a more consistent source during transition windows may be necessary.

This is also why "clearing the cache once" cannot be treated as sufficient when multiple caches or asynchronously updated data sources exist.

### Avoiding Cache Stampede After a Purge

If a resource accessed millions of times is purged, many requests may miss simultaneously and flood the origin. Depending on staleness tolerance, you can use:

- Request coalescing/single-flight at the CDN or application to merge concurrent loads for the same key.
- Jittered TTLs and proactive refresh mechanisms.
- `stale-while-revalidate` or controlled stale serving when business rules allow; do not use for data that must be immediately fresh.
- Warming up key URLs and rate limiting to prevent overloading the source.

Prefer narrow-scope purging by key/tag over clearing the entire cache when only one product changes.

## 9. Browser Cache, Service Workers, and Frontend Caches

Even when the CDN purges successfully, users may still see old versions because:

- The browser HTTP cache holds a still-fresh response.
- A service worker stores responses in Cache Storage according to its own strategy.
- A frontend data library keeps objects in memory (query cache/client state).
- Another tab loaded the data before the change and has not synced state.
- The application displays client-rendered content without resending a request.

The HTTP cache and the **service worker's Cache Storage API** are two separate mechanisms. A response in Cache Storage can be served by service worker code even after the CDN's HTTP TTL expires; service worker logic must be considered to update/delete stored items.

### After a Mutation, What Should the Frontend Do?

Example of an SPA editing a product:

```javascript
async function updateProduct(id, patch, etag) {
  const response = await fetch("/api/products/" + id, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/merge-patch+json",
      "If-Match": etag
    },
    body: JSON.stringify(patch)
  });

  if (response.status === 412) {
    throw new Error("Product has changed, please reload before editing");
  }
  if (!response.ok) {
    throw new Error("Unable to update product");
  }

  // After a successful update, refresh the data sources used by the UI.
  // Example: queryClient.invalidateQueries({ queryKey: ["product", id] });
}
```

The final comment highlights application responsibility: after PATCH succeeds, **invalidate/refetch the client query cache** for the product and related lists. Calling `fetch` again with `cache: "no-store"` tells the browser to bypass reading/writing the HTTP cache for that Fetch request according to supported modes; this is **not equivalent to a CDN purge or clearing application caches**.

For other users to see updates immediately, a server/CDN strategy is needed, potentially augmented by polling, WebSockets, Server-Sent Events, or appropriate change notifications. Refetching in Alice's tab does not automatically refresh Bob's tab.

## 10. Do Not Trade Away Privacy to Get Fresh Data

Invalidation can fail on both **freshness** and **access control**. Pay special attention to endpoints relying on `Cookie` or `Authorization`:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: __Host-session=opaque
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"u123","displayName":"An"}
```

For account information, set a policy preventing shared caching (typically `no-store` or `private` depending on requirements), while controlling user-, tenant-, and permission-scoped state/caches. Logout, session revocation, or permission changes are events requiring deeper handling than TTLs: **never rely on a stale cached entry as proof that a user is still authorized to access data**.

If a system is improperly sharing personalized responses, purging a single key is not enough. Fix the shared-cache storage policy, audit cache keys, and delete mis-cached entries. Previously stored personalized responses may still reside on other edges or browsers, so scope the impact carefully.

For **signed URLs**, a response still fresh at the edge must not bypass authentication/authorization checks required at access time. Signature and expiration validation must be designed to run even on cache hits via supported CDN mechanisms.

## 11. Diagnosing When Post-Update Data Remains Stale

To pinpoint the cause, first **trace a single successful write** followed by the next read. Record URI, status, response headers, commit timestamp, request ID, and data version at each layer.

| Symptom | Possibilities to Check | Useful Evidence |
|---|---|---|
| PATCH returns `204` yet GET to same URI from browser still displays v3. | Browser cache did not see mutation, service worker/client state holds old data, or another layer's HTTP cache is still fresh. | DevTools Network, response source, service worker, `Age`, and CDN logs. |
| GET after edit has `Age: 120` and CDN reports HIT. | Shared cache was not purged or is still fresh. | CDN cache status, `s-maxage`, key, edge region, and purge status. |
| Origin receives GET yet returns `ETag: "v3"` after DB is v4. | Stale application cache/replica or flawed validator logic. | Redis lookup logs, read source, data version, and repository traces. |
| CDN purged yet v3 still gets re-cached. | Purge ran before commit/sync or read/write cache race occurred. | Event timeline, cache store time, version at origin. |
| Detail shows v4 yet listing `/products?page=1` stays v3. | Only target URI invalidated; listing uses different URL/cache key. | List of cache keys/tags and business dependency paths. |
| Some regions show v4, others show v3. | Multi-region CDN or incomplete purge propagation. | Cache status, POP/region, purge time, and request ID. |
| Changed header to `no-store` yet some users still see old copy. | Previously stored cache entries still exist or proxy overrides policy. | Headers of the cached copy, edge configuration, and purge requests. |
| User A sees User B's data after update. | Incorrect cache key/shared-cache policy for personalized data. | `Cache-Control`, `Vary`, Cookie/Authorization, and private keys. |

### Inspecting Requests/Responses with Tools

Example in a test environment you control:

```bash
# Read the resource and inspect Cache-Control, Age, and ETag headers.
curl -i 'https://staging.example.com/api/products/42'

# After performing a valid update, ask HTTP caches to revalidate.
curl -i -H 'Cache-Control: no-cache' \
  'https://staging.example.com/api/products/42'

# Check conditional GET behavior with the observed validator.
curl -i -H 'If-None-Match: "product-42-v3"' \
  'https://staging.example.com/api/products/42'
```

Standard `curl` does not maintain an automatic browser HTTP cache across calls. If you still get an old response or `Age`, inspect the CDN/proxy/origin. Request `Cache-Control: no-cache` instructs HTTP caches to revalidate before reusing a stored copy; it **does not directly delete Redis**, replace a CDN purge, or prove data has committed to the database.

Do not run experimental PATCH/DELETE commands on production data just to test caching. Use test records on staging and compare versions across the database, app cache, CDN, and browser.

### Questions During an Investigation

1. Did the mutation genuinely succeed? What status, has the transaction committed, and did it update the right record/tenant?
2. Which cache could be serving the current GET: browser, service worker, CDN, proxy, or app cache?
3. Did that cache actually **see** the unsafe method's request/response, or did the mutation take a different path?
4. What was the mutation's target URI? Are related listing/search URIs not automatically invalidated?
5. Is the old response still fresh per `Cache-Control`/`Age`? Are `ETag`/`Last-Modified` and revalidation working properly?
6. If purged, did scope, cache key, query variants, tags, CDN regions, and completion timing match?
7. Did the origin build the response from fresh data or from a stale app cache/replica? Did a race reload stale data?
8. After fixing, did you test across different users, tabs, and edge regions?

## 12. Three Synthesis Exercises

### Exercise 1 — DELETE Succeeds, List Still Shows Deleted Item

A client sends `DELETE /api/tasks/7` and receives `204 No Content`. Immediately afterward, `GET /api/tasks` returns a list still containing task 7. Is the HTTP cache malfunctioning?

**Analysis:** You cannot conclude that. Standard invalidation rules apply to the target URI `/api/tasks/7`, **not automatically `/api/tasks`**. The list cache may still be fresh per TTL and unaware of any purge signal. You need client-side list invalidation, a TTL/revalidation strategy, or CDN purging by related URL/tag. If the origin still returns task 7, also check app caches and transactions.

### Exercise 2 — PUT Returns Error, Should the Cached Entry Be Invalidated?

A client sends `PUT /api/products/42` with `If-Match: "v2"` while the current version is v3. The server returns `412 Precondition Failed`.

**Analysis:** `412` is an error status caused by an unmet precondition, not a successful update signal that triggers standard unsafe-method invalidation. The client needs to fetch the new version and decide whether to retry. Do not assume the database changed merely because a PUT request was sent.

### Exercise 3 — Update Finished, CDN Returns 304 and UI Stays Stale

The browser sends `If-None-Match: "v3"`; the CDN must revalidate with the origin. The origin still holds v3 in its app cache despite DB v4, so it returns `304`. The browser keeps the v3 body.

**Analysis:** HTTP revalidation can be completely valid against the validator the origin returned, yet that validator was computed from a **stale data source**. Fix application cache updates/invalidation and ETag generation before merely increasing revalidation frequency. Repeatedly sending `Cache-Control: no-cache` will not help if the origin keeps asserting v3 is still current.

## 13. Design Principles Worth Remembering

| Requirement | Design Approach to Prioritize |
|---|---|
| Immutable versioned images/CSS/JS | Content-hashed/versioned URLs with long HTTP caching; when content changes, emit a new URL. |
| Public catalog tolerating a few minutes of lag | Reasonable HTTP TTL, revalidation, app cache TTL; selective purge when needed. |
| Product page needing near-immediate edits | Post-commit mutation + app cache invalidation + CDN purge/tag + frontend refetch; measure propagation and races. |
| API modifying one resource affecting many listings | Model dependency relationships, use tags/keys or tailored TTLs per related response. |
| Sensitive account data | Avoid shared caches; proper `private`/`no-store`, authorization, and session invalidation across all required layers. |
| Data used for transaction decisions | Never trust stale responses/caches as final confirmation; enforce consistency at backend and database. |

For every POST/PUT/PATCH/DELETE operation, trace **the target URI**, **dependent URLs**, **which cache observes the successful response**, **which caches need explicit purging**, **which data source is read on refresh**, and **how soon users must see the change**. Separating these responsibilities lets the system leverage HTTP caching while avoiding serving stale data or violating access boundaries after updates.
