# Data Freshness, Time to Live, and Cache Invalidation Strategies

## 1. Caching Makes APIs Faster, Yet Fast and Wrong Can Cost More Than Slow

An e-commerce app uses APIs to display prices, inventory, and order status. To cut latency, responses are cached for several minutes. When many shoppers view the same item, the API serves from memory instead of hitting the database or partner services every time.

Trouble starts when an admin **changes a price from 120,000 VND to 150,000 VND**, yet a client keeps receiving the old cached price. If that price is merely a screen preview, a bounded update lag may be acceptable per contract. If the system uses that stale cached price to **settle checkout payment**, it charges the wrong amount.

Likewise:

- Caching a product catalog for 60 seconds reduces load, yet removed products briefly linger.
- Caching inventory for 30 seconds speeds up product pages, yet **cannot reserve stock** safely during fast bursts.
- Caching shipping status speeds up dashboards, yet `DELIVERED` may lag behind webhook arrival.
- Caching user permissions can cause revocations to **take effect late**.
- A CDN keeps serving stale entries after origin updates because **invalidation only cleared internal service caches**.

In the **Performance, Caching, and Resource Utilization** chapter of `INTEGRATION_API_FUNDAMENTALS`, this lesson focuses on three questions:

1. **Data freshness:** How current must data be for clients to make valid decisions?
2. **Time to Live (TTL):** How long may a cached copy remain usable, and when must it be revalidated?
3. **Cache invalidation:** When source data changes, how do we stop caches from serving outdated copies?

Because the module frames APIs as **communication contracts between systems**, caching strategy is never purely an internal optimization. It directly shapes **HTTP headers, consistency, security, performance, reliability, and consumer expectations**.

> **Principle:** A cache is safe only when served values still satisfy the API's **business guarantees**. "TTL has not expired" is a technical condition—**it never proves data is fresh enough to settle payments, grant permissions, or reserve inventory**.

## 2. Distinguish Freshness, Correctness, Consistency, and Availability

### 2.1. Freshness Depends on Intended Use

**Freshness** describes how closely data reflects source state near the time of use. It must be evaluated alongside **business purpose**, not just a TTL number.

Examples:

| Data | Purpose | Acceptable Staleness | Risk If Misused |
| --- | --- | --- | --- |
| Product description | Catalog display | Often minutes if documented in contract | Outdated descriptive copy |
| Display price | Pre-checkout browsing | Bounded lag acceptable | Displayed price differs from final checkout price |
| Final checkout price | Billing and creating payments | Must reflect active price/rules at decision point | Charging wrong amount |
| Delivery estimate | Reference display | Stale copy acceptable with `asOf` and `STALE` label per contract | Unreliable delivery promise |
| Display stock | In-stock/out-of-stock hint | Small lag acceptable | User thinks item is still available |
| Stock reservation | Creating order reservations | Needs atomic conditions on authoritative source | Overselling stock |
| Access permissions | Performing sensitive actions | Per published revocation policy; may require fresh reads | Allowing actions after access revoked |
| News or static docs | Reading rarely changing content | Longer windows acceptable | Showing older revision |

**No single TTL fits all APIs.** Even the same `price` field can tolerate caching on product browsing while never serving as payment authority at checkout.

### 2.2. Four Related Yet Distinct Concepts

| Concept | Question to Answer |
| --- | --- |
| **Freshness** | How recent is this data known to be, and is it fresh enough for the use case? |
| **Correctness** | Does the data have the right semantics, entity, units, and business state? |
| **Consistency** | Do replicas, caches, and fields uphold visibility promises and invariants? |
| **Availability** | When primary sources fail, can the API still return a contract-compliant response? |

A value fetched one second ago can still belong to the **wrong tenant** or use the wrong currency—fresh yet incorrect. Conversely, an accurate historical record at a recorded `asOf` may be invalid for live state decisions.

### 2.3. When Fresh Data Is Missing, Never Fabricate a Business Conclusion

Suppose the Inventory API times out and the cache is unusable. These two responses are not equivalent:

```json
{"stock": 0}
```

```json
{
  "stock": {
    "availability": "UNAVAILABLE",
    "value": null,
    "reasonCode": "INVENTORY_TEMPORARILY_UNAVAILABLE"
  }
}
```

The first asserts stock is **0**. The second reports **stock cannot be verified**. If confirming stock is the endpoint's core purpose, **returning a transient error** may be better than a degraded success. Names like `UNAVAILABLE` and `reasonCode` are illustrative conventions, not HTTP standards.

## 3. Caching Spans Layers, Creating Multiple Copies of One Resource

### 3.1. Illustrative Architecture

```mermaid
flowchart LR
    C["Client/browser cache"] --> E["CDN/edge cache"]
    E --> G["API Gateway/reverse proxy"]
    G --> A["Products API"]
    A --> L["In-process cache"]
    A --> R[("Redis/distributed cache")]
    A --> D[("Authoritative database")]
    D --> W["Data updates from admin/orders"]
```

Data copies can live in:

- **Browser/app cache:** client retains responses or parsed objects.
- **CDN/edge cache:** edge POPs serve shared public resources across clients.
- **Gateway/reverse proxy:** caches HTTP responses per configuration.
- **In-process memory cache:** per-instance copy; instances can diverge.
- **Distributed cache (e.g., Redis):** shared across instances, yet separate from the database.
- **Database cache/buffers:** engine internal memory without app-cache TTL semantics.

**Never assume a Redis `DELETE cache key` updates browsers, CDNs, and in-process memories.** Each tier has independent ownership, TTLs, and invalidation paths.

### 3.2. Cache Keys Are Part of the Data Model

Examples:

```text
products:list:category=shoes:sort=price:page=1:locale=vi-VN
products:detail:SKU-5831:currency=VND
tenant:TENANT-A:orders:ORD-5831:role=customer
```

Cache keys must capture **every input that alters outputs**: resource ID, filters, sorts, pagination, locale, currency, API version, tenant, plus principal/field projection when responses depend on permissions.

If an API returns VND prices while the cache key omits `currency`, USD callers get VND numbers. If keys omit tenant, **private data leaks across tenants**. Even with tiny TTLs, missing key scope remains a contract and security bug.

### 3.3. HTTP Caches and Application Caches Serve Different Roles

**HTTP caching** uses standard headers (`Cache-Control`, `ETag`, `Age`, `Vary`) to tell browsers, proxies, and CDNs when a **response** may be stored, reused, or revalidated.

**Application caching** stores DTOs or normalized data in Redis under custom keys like `products:SKU-5831`. Redis TTLs **do not automatically validate `Cache-Control`**, and HTTP ETags **do not delete Redis keys**.

Maintain a **per-tier cache ownership matrix** showing which tier handles freshness and which requires invalidation.

## 4. TTL: A Usage Bound, Not Proof That Data Is Current

### 4.1. What Is TTL?

**Time To Live (TTL)** generally bounds how long a cached entry may persist or be treated as fresh under that tier's rules. In Redis, TTL typically triggers **key expiration**. In HTTP `max-age`, seconds specify **how long a response counts as fresh**—without forcing physical deletion upon expiry.

Distinguish:

| Property | Meaning |
| --- | --- |
| **Storage TTL / expiration** | When a cache key/object expires or becomes evictable? |
| **Freshness lifetime** | How long a response may be reused without revalidation under HTTP rules? |
| **Max staleness** | If allowed, under what conditions may an expired response still be served? |
| **Business freshness requirement** | Maximum acceptable age for a given business decision? |

Never equate **"key still exists"** with **"data is fresh enough."**

### 4.2. Lifecycle Timeline of a Cached Entry

Suppose Products API writes `SKU-5831` at 09:00 with a 60-second TTL:

```text
09:00:00  Cache writes price=120000, TTL 60s
09:00:20  Database updates price=150000
09:00:25  Un-invalidated cache still returns 120000 if allowed by policy
09:01:00  Cache expires; next read must fetch/verify source
09:01:01  Cache refills with price=150000
```

Without invalidation, there is a **40-second** gap from DB commit until cache expiry. That is the **ideal upper-bound lag for this single cache tier** in a simple case, not a system-wide SLA: CDNs, replication lag, reading stale replicas, or stale fallbacks can extend staleness further.

### 4.3. Core Formula: Data Age and Observation Lag

In a system with trustworthy timestamps:

\[
\text{Age of business observation} = t_{\text{now}} - t_{\text{observedAt}}
\]

If data was observed at the source at 09:00 and served at 09:03, the observation age is ~**180 seconds**, even if a cache entry was **copied** into another cache at 09:02.

Never reset `observedAt` to `now` just because **an already-aged record was copied into a fresh cache**. That disguises stale data as fresh in metadata.

### 4.4. Expired Entries Can Remain Stored Physically

In many cache engines, expired keys are cleaned lazily or in background sweeps. HTTP caches also **retain stale entries** for revalidation or policy-permitted stale serving. Hence "expired" governs **eligibility to serve**, not instant memory reclamation.

### 4.5. Short vs. Long TTL Trade-offs

| TTL | Potential Benefit | Cost/Risk |
| --- | --- | --- |
| **Short** | Stale data clears sooner; updates appear faster | Higher cache misses and origin load; clustered expiries |
| **Long** | Higher hit rate, lower latency and origin load | Slow update visibility; wrong outputs without invalidation |
| **No TTL** | Suits immutable data or strict version/invalidation flows | Stale data lingers forever if invalidation fails |
| **Per-data-type TTL** | Matches each endpoint's business needs | Requires clear docs, configuration, and tests |

**TTLs aren't the only tool.** For fast-changing, read-heavy data, combine moderate TTLs with **write-time invalidation**, versioned keys, or conditional requests. For security/money/inventory decisions, **bypass caches or validate against authoritative sources**.

## 5. HTTP `Cache-Control`: Declaring Response Freshness

### 5.1. Directives to Distinguish

| Directive | Core Meaning | Common Misreading |
| --- | --- | --- |
| `max-age=60` | 60-second freshness lifetime per HTTP age rules | "Source won't change for 60 seconds" |
| `s-maxage=120` | For **shared caches**, overrides freshness lifetime and affects shared revalidation rules | "Browsers must also use 120 seconds" |
| `private` | Single-user response; shared caches must not store per standard rules | "Browser cannot cache at all" |
| `no-store` | Caches must not store request/response per semantics | "Previously stored copies are wiped immediately" |
| `no-cache` | May store, yet **must not reuse without successful origin revalidation** | "Cannot store a single byte" |
| `must-revalidate` | Once stale, must not reuse without HTTP revalidation | "Cache deletes immediately on expiry" |
| `public` | Allows shared storage in eligible cases, signaling public shareability | "All contents are automatically safe to share" |
| `immutable` | While fresh, hints to skip unnecessary revalidations | "Content can mutate without invalidation" |
| `stale-while-revalidate=30` | Allows serving stale briefly during background refresh, where supported | "Stale data works for every business flow" |
| `stale-if-error=60` | Under eligible errors, allows bounded stale fallback where supported | "On errors, serve stale forever" |

**Not all clients, gateways, or CDNs support every extension identically.** Actual behavior depends on cacheability rules, permissions, interacting directives, CDN configs, and origin failures.

### 5.2. Time-Bounded Public Caching

Example public catalog `GET` storable by browsers and edges:

```http
GET /v1/public/categories HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=300
ETag: "categories-v17"
Vary: Accept

{
  "categories": [
    {"id": "shoes", "name": "Giày"},
    {"id": "bags", "name": "Túi"}
  ]
}
```

Here browser freshness is **60 seconds**, while shared cache freshness is **300 seconds** via `s-maxage`. Never claim data is always ≤60 seconds fresh everywhere. If updates must appear across all edges within 30 seconds, this config **falls short** without reliable invalidation or tighter bounds.

### 5.3. User-Private Responses

For responses containing shipping addresses:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "orderId": "ORD-5831",
  "recipient": {
    "name": "Nguyễn An",
    "phone": "+84901111111"
  },
  "deliveryAddress": "12 Nguyễn Trãi"
}
```

This conservative policy **bars HTTP caches from storing sensitive responses**. Not every private endpoint requires the exact same header, yet caching personal data demands evaluating permissions, retention, revocation, and shared-cache leaks.

**`private` is not an authentication mechanism.** APIs must still validate tokens, order ownership, field-level permissions, and tenant isolation.

### 5.4. `no-cache` Differs from `no-store`

Example:

```http
Cache-Control: private, no-cache
ETag: "user-preferences-v9"
```

Browsers may store the representation, yet must **revalidate successfully** before reusing it. With a valid `304 Not Modified`, they reuse the stored body. When storage itself must be prevented due to sensitivity, `no-store` fits better.

Never call `no-cache` "disabling cache completely" in integration docs; the name misleads readers.

### 5.5. `Expires`, `Date`, `Age`, and Clocks

HTTP computes **response age** from `Date`, `Age`, and residence time. `Expires` specifies an expiry timestamp when `Cache-Control` freshness directives do not override it. Intermediate caches add/increment `Age` to report estimated HTTP age.

Example:

```http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=120
Age: 80
Content-Type: application/json

{"id":"SKU-5831","title":"Giày chạy bộ"}
```

Roughly speaking, the response has used **80 seconds** of its 120-second budget, leaving ~40 seconds absent other delays/rules. **Never treat `max-age - Age` as the full specification**: real HTTP caches execute the protocol's age calculation covering `Date`, resident time, network delay, and revalidation rules.

**`Age` measures HTTP response age**, not internal business observation age. If origin builds a new response from a 10-minute-lagged read replica, `Age: 0` still accompanies stale business data.

## 6. Conditional Requests: Revalidating Without Redownloading Everything

### 6.1. ETags Check Whether a Representation Changed

APIs can emit an entity tag (**ETag**) for the **selected representation**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30
ETag: "product-SKU-5831-v12"

{
  "id": "SKU-5831",
  "name": "Giày chạy bộ",
  "displayPriceMinor": 120000,
  "currency": "VND"
}
```

When expired or checking freshness, the client sends:

```http
GET /v1/public/products/SKU-5831 HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "product-SKU-5831-v12"
```

If unchanged per HTTP semantics, the server replies:

```http
HTTP/1.1 304 Not Modified
Date: Fri, 27 Nov 2026 09:03:00 GMT
Cache-Control: public, max-age=30
ETag: "product-SKU-5831-v12"
```

Client/cache reuses its **valid stored body** and updates metadata. `304` carries no representation body and never implies "skip auth." Verify permissions and selected variant on every request.

If price changed, return `200` with the new body and ETag:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30
ETag: "product-SKU-5831-v13"

{
  "id": "SKU-5831",
  "name": "Giày chạy bộ",
  "displayPriceMinor": 150000,
  "currency": "VND"
}
```

### 6.2. Strong and Weak ETags

```http
ETag: "product-v13"
```

is syntactically a **strong ETag**, while:

```http
ETag: W/"product-v13"
```

is a **weak ETag**. On GET revalidation, `If-None-Match` uses weak comparison and accepts semantic equivalence. On **`If-Match` guarding writes against lost updates**, HTTP requires strong comparison; weak ETags do not satisfy strong matches.

**Never assume an ETag equals a database row ID or version number.** It is opaque to clients; servers govern how it maps to selected representations.

### 6.3. `Last-Modified` and `If-Modified-Since`

With reliable edit timestamps:

```http
HTTP/1.1 200 OK
Last-Modified: Fri, 27 Nov 2026 08:00:00 GMT
Cache-Control: public, max-age=60
```

Client sends:

```http
GET /v1/public/products/SKU-5831 HTTP/1.1
Host: api.example.test
If-Modified-Since: Fri, 27 Nov 2026 08:00:00 GMT
```

Timestamps have lower resolution and suffer clock skew or rapid-write collisions. When reliable ETags exist, `If-None-Match` is more precise. When both headers arrive, follow HTTP precedence rather than combining them with an arbitrary OR.

### 6.4. Do Not Confuse `If-None-Match` with `If-Match`

| Header | Common Purpose | Relevant Response |
| --- | --- | --- |
| `If-None-Match` on GET | Revalidate cached copy | `304` if unchanged per condition |
| `If-Match` on PUT/PATCH/DELETE | Write only if current validator strongly matches | `412 Precondition Failed` if stale |
| `If-None-Match: *` on creation | Proceed only if no representation currently exists | `412` if precondition fails |

**Conditional GET serves freshness**, while **conditional writes serve concurrency control**. Both use ETags yet are not interchangeable.

### 6.5. `Vary`: Multiple Representations Need Aligned Cache Keys

Example API supporting Vietnamese and English:

```http
Vary: Accept-Language
```

Shared HTTP caches must separate responses by `Accept-Language`. Yet `Vary` **does not automatically isolate tenants/roles** across all setups; personalized responses need explicit cacheability, key scopes, and authorization. Never add `Vary: Authorization` and assume CDNs safely cache personal responses.

## 7. Controlled Stale Serving: `stale-while-revalidate` and `stale-if-error`

### 7.1. "Stale" Does Not Mean Always Wrong or Always Safe

Responses past freshness lifetime are **stale under HTTP rules**. Stale does not prove origin mutated; it signals caches can **no longer assume freshness**.

In some cases, serving stale briefly while refreshing lowers latency. In others—balances, permissions, final checkout pricing—stale data breaks business contracts.

### 7.2. `stale-while-revalidate`

Public response example:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
ETag: "homepage-v21"
```

When supported per extension rules, after 60s fresh a cache **may** serve stale for up to 30 extra seconds while refreshing asynchronously. It neither forces stale serving, makes old data current, nor overrides stricter directives.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge Cache
    participant O as Origin API
    C->>E: GET catalog, still fresh
    E-->>C: Return stored copy
    Note over E: max-age expires
    C->>E: GET within stale-while-revalidate window
    E-->>C: May serve stale copy per policy
    E->>O: Revalidate If-None-Match
    O-->>E: 200 new body or 304
    Note over E: Update cache entry and metadata
```

Never assume **all CDNs execute background revalidation identically**. Some block synchronously without background workers; others have connection limits or custom rules. Where business rules require immediate visibility after updates, this extension **extends the staleness window**.

### 7.3. `stale-if-error`

A public response can publish:

```http
Cache-Control: public, max-age=120, stale-if-error=300
```

When origin fails with qualifying errors per policy, supporting caches can serve stale **within the allowed window** rather than exposing every origin hiccup—useful for **public articles or reference catalogs**.

However:

- Stale copies can hold outdated prices/stock.
- Stored copies **no longer valid under active permissions** must never bypass authorization.
- `stale-if-error` does not turn every error into `200`; obey HTTP semantics and product policy.
- When workflows require live confirmation, **reject** rather than serving stale out of contract.

### 7.4. HTTP Cache Staleness Differs from Business `STALE` Flags

An API might return:

```json
{
  "shippingEstimate": {
    "availability": "STALE",
    "estimatedDeliveryAt": "2026-11-29T09:00:00+07:00",
    "asOf": "2026-11-27T09:00:00Z"
  }
}
```

`availability=STALE` reports **business observation freshness**. Its HTTP envelope might be brand new (`Age: 0`) while the inner estimate is old. Conversely, an HTTP-stale response can hold unchanged current source data.

**Never substitute HTTP response freshness for business data freshness**, especially when JSON aggregates multiple sources with differing `asOf` timestamps.

### 7.5. When Is Synchronous Revalidation Needed?

To ensure the API checked representation currency on read, clients can force HTTP revalidation (e.g., request `Cache-Control: no-cache` where fitting) or call an endpoint with tighter freshness guarantees.

**Caution:** HTTP revalidation with origin **neither turns DB read replicas into primaries** nor guarantees authoritative reads unless the backend enforces them. Consumers must know what freshness "origin HTTP" actually guarantees.

## 8. Common Cache Invalidation Strategies

Cache **invalidation** marks, deletes, or replaces cached entries when source data changes or serving rules expire. It is a **consistency** design choice, not merely clearing RAM.

### 8.1. Comparison Table

| Strategy | How It Works | Best Fit | Watch Out For |
| --- | --- | --- | --- |
| **TTL expiration** | Entries auto-expire by age | Rarely changing data tolerating bounded lag | Does not catch updates immediately |
| **Invalidate on write** | Delete related keys right after source updates | APIs controlling the write path | DB write and cache delete aren't one transaction |
| **Update cache on write** | Write new value into cache during writes | Read-heavy data needing fast updates | Races between old/new writes; multi-tier caches |
| **Event-driven invalidation** | Emit change events; consumers evict/version | Multiple interested services/instances | Late, duplicate, dropped, or out-of-order events |
| **Versioned/immutable keys** | Key/URL rotates when content changes | Static assets, snapshots, versioned data | Must update pointers/references to new versions |
| **Surrogate-key/tag purge** | CDN purges tagged groups of responses | Lists/pages sharing the same resource | Provider-dependent; purges aren't always instant |
| **Revalidation** | Cache asks origin via ETag/`Last-Modified` | GETs with clean validators avoiding body transfers | Origin must stay healthy and read accurate source |
| **Bypass/`no-store`** | Skip caching high-risk responses | Payments, sensitive auth, non-storable state | Higher origin load and latency |

**You don't have to pick only one.** APIs commonly combine **event invalidation + safety-net TTLs + conditional GETs**. Every layer adds complexity; define bounds and acceptable lag clearly.

### 8.2. TTL-Only: Simple, Yet Leaves a Stale Window

For `GET /v1/public/products/{id}`, a 60s TTL means responses can reflect old prices for up to 60 seconds post-update. If the contract permits **bounded update lag**, TTL-only may suffice.

If the contract promises "list price updates immediately when sellers edit," TTL-only **fails**. Even a 1-second TTL cannot satisfy transactional decisions needing real-time consistency.

### 8.3. Invalidate on Write

A basic flow:

```text
PUT /v1/products/SKU-5831
  -> authenticate, authorize, validate
  -> write new price to database
  -> commit
  -> invalidate related cache keys
  -> return response per contract
```

Post-commit, consider not only `products:detail:SKU-5831`, but also:

- Category product lists.
- Search results and price-sorted/filtered views.
- Promotional landing aggregates embedding prices.
- CDN and browser caches for published URLs.
- Downstream services caching catalog copies.

**Deleting only the detail key while forgetting lists** makes `GET /products/{id}` accurate while `GET /products?sort=price` stays stale.

### 8.4. Event-Driven Invalidation Across Services

Catalog service emits `product.updated` after a price change:

```json
{
  "eventId": "evt-product-220",
  "type": "product.updated",
  "productId": "SKU-5831",
  "version": 13,
  "changedFields": ["displayPriceMinor"],
  "occurredAt": "2026-11-27T09:00:00Z"
}
```

Subscribers invalidate their caches. Require:

- Event IDs and **deduplication** for at-least-once broker delivery.
- Explicit versions/sources so older events never overwrite newer state.
- Guaranteed post-commit publishing—**transactional outbox** prevents lost publish intents on crashes.
- Reconciliation paths when events drop, consumers go down, or cache deletes fail.
- Safety-net TTLs/validators when invalidation misses.

A `product.updated` event does not inherently define **which cache keys** depend on it; maintain a dependency model mapping sources to derived views.

### 8.5. Versioned Keys and Content-Addressed URLs

For static assets, embedding hashes/versions in URLs works exceptionally well:

```text
/assets/catalog/banners/banner.v17.4ca8ef.png
/assets/catalog/banners/banner.v18.9a71b2.png
```

Once published, content at a URL is **immutable**, permitting long caching:

```http
Cache-Control: public, max-age=31536000, immutable
```

On edits, publish a **new URL** and refresh referencing HTML/APIs with appropriate freshness policies. Mutating bytes at an old URL marked `immutable` traps clients on stale assets for ages.

**The "pointer problem" remains:** HTML/API payloads returning active asset URLs must refresh promptly. Versioned asset keys do not automatically push new pointers to clients.

### 8.6. Purging by URL vs. Tag

CDNs often support purging by URL or **surrogate key / cache tag**. Tagging multiple responses with `product-SKU-5831` lets one purge clear every view displaying that product.

Tag header syntax, purge APIs, edge scope, latency, and global propagation **depend on the CDN provider**. Never treat a `2xx` purge API response as proof that every edge, browser, and app cache refreshed instantaneously—measure lag and keep fallback TTLs/validators.

## 9. Cache-Aside, Write-Through, Write-Around, and Write-Behind

### 9.1. Cache-Aside (Lazy Loading)

Common at application layer:

```mermaid
flowchart TD
    A["GET product"] --> B{"Cache hit?"}
    B -->|"Yes, valid"| C["Return cached data"]
    B -->|"No / expired"| D["Read authoritative source"]
    D --> E{"Read succeeded & cacheable?"}
    E -->|"Yes"| F["Store in cache with TTL/metadata"]
    F --> G["Return fresh data"]
    E -->|"No"| H["Return error/state per contract"]
```

Basic pseudocode:

```text
function getProduct(productId, principal):
    authorizeRead(principal, productId)
    key = scopedKey(productId, requestVariant)

    cached = cache.get(key)
    if cached exists and cached.meetsFreshnessPolicy:
        return cached.value

    fresh = database.readAuthorizedProduct(productId, principal)
    if fresh is not found:
        return notFoundAccordingToContract()

    if fresh is cacheable:
        cache.put(key, fresh, ttl = configuredTTL)

    return fresh
```

This is intentionally **simplified**. Real systems must ensure cache hits never serve **stale permissions**, guard authorization order, and handle concurrency races across misses, writes, and fills.

### 9.2. Write-Through

Writes update both the authoritative store and cache synchronously in a defined flow. If the database is authoritative, updating cache and reporting success before DB commit exposes uncommitted data. Define write order and partial-failure recovery explicitly.

**"Writing to DB and Redis together" does not give an atomic distributed transaction.** Define the source of truth and exact commit rules for returning success.

### 9.3. Write-Around

Writes update the source directly without populating the cache; future reads load on miss. Prevents cold-write cache pollution, yet must **invalidate stale entries** or protect against old values lingering throughout TTL.

### 9.4. Write-Behind / Write-Back

Writes hit cache/buffers first and flush to the authoritative store **asynchronously later**. Cuts write latency and coalesces writes, yet introduces major risks:

- Data loss if cache/worker crashes before flushing.
- Concurrent readers querying the DB see pre-write state.
- Version/ordering conflicts during flush.
- Payments/inventory reporting success before durable persistence.

For critical write APIs, **never adopt write-behind casually** just for speed. If used, explicitly document durability guarantees, failure semantics, operation states, and replay/recovery.

### 9.5. Pattern Selection Table

| Pattern | Read Path | Write Path | Key Risks to Control |
| --- | --- | --- | --- |
| Cache-aside | Miss → origin → fill | Write DB; invalidate cache | Stale-fill races, stampedes, key dependencies |
| Write-through | Read cache or origin | Update source/cache per write rule | Ordering/atomicity and cross-store failures |
| Write-around | Miss loads source | Write source, skip filling cache | Old entry must be invalidated |
| Write-behind | Read cache first | Cache takes write, flushes origin later | Durability, ordering, and consistency |

**Cache placement alone never determines consistency.** Correctness depends on invariants, transactions, write paths, consumers, and race defenses.

## 10. Race Conditions When Writing DB and Updating Cache

### 10.1. Deleting Cache Before Commit: A Dangerous Order

Suppose a service updates a product price:

```text
Writer: DELETE cache key product:SKU-5831
Reader: cache MISS, reads old price 120000 from DB
Reader: SET cache old price 120000, TTL 60s
Writer: COMMIT new price 150000 to DB
```

The cache just **refilled with pre-commit stale data**, and the writer won't delete again—leaving stale state until TTL expiry. "Delete cache around the write" is no consistency guarantee.

**Good practice:** When DB is authoritative, invalidate **after commit** rather than before. Yet as shown next, even that **does not eliminate all races**.

### 10.2. Commit Then Delete: Stale Fills Can Still Happen

An execution interleaving:

```mermaid
sequenceDiagram
    autonumber
    participant R as Reader A
    participant C as Cache
    participant D as Database
    participant W as Writer B
    R->>C: GET product key
    C-->>R: MISS
    R->>D: SELECT price,version
    D-->>R: price=120000, v12
    W->>D: UPDATE price=150000, version=v13
    D-->>W: COMMIT v13
    W->>C: DELETE product key
    C-->>W: Deleted
    R->>C: SET price=120000, v12
    Note over C: Stale price written after invalidation
```

Reader A missed before the update, read the old snapshot, and **wrote it back after Writer B's delete**. With TTL alone, `v12` lingers until expiry—known as **stale cache resurrection**.

Never stop at "commit then delete." Choose explicit defenses matching your consistency requirements.

### 10.3. Race Protection Mechanisms

| Mechanism | Idea | Limitations |
| --- | --- | --- |
| **Finite TTL** | Bad entries expire eventually | Doesn't eliminate stale window; resets if refilled from stale source |
| **Version-aware cache write** | Only write cache if version ≥ stored/known version | Needs CAS and version tracking; deleted keys lose prior version |
| **Generation / fencing token** | Each invalidation bumps generation; fills succeed only on current generation | Generation must persist safely with atomic compare-and-set |
| **Post-commit invalidation + outbox** | Prevents lost notifications on crashes | Delivery lag; still needs stale-fill and ordering protection |
| **Authoritative reads when critical** | Bypass cache or check version at source for key decisions | Higher latency/load on authoritative store |
| **Versioned namespaces/keys** | New versions use new keys so old values never overwrite new keys | Requires consistent resolution of current version/pointer |
| **Delayed second invalidation** | Re-delete after an estimated delay to shrink stale risk | Best-effort mitigation only, **no strict guarantee** |

Version-aware algorithms must handle **missing deleted keys**: checking only the cached entry allows an old reader to resurrect `v12` into an empty slot. Store a persistent **generation/watermark** or authoritative version check rather than plain `SETNX`.

### 10.4. Pseudocode Using Generation Tokens

Conceptual model:

```text
function readProductWithGeneration(productId):
    generationBefore = cache.readGeneration(productId)
    hit = cache.get(productKey(productId, generationBefore))
    if hit valid:
        return hit

    record = database.readAuthoritative(productId)
    generationAfter = cache.readGeneration(productId)

    if generationAfter == generationBefore:
        cache.setIfGenerationStillEquals(
            productId, generationBefore, record, ttl
        )

    return record

function updateProduct(productId, change):
    database.transaction:
        applyChangeAndIncrementSourceVersion(productId, change)
        recordOutboxInvalidation(productId, newSourceVersion)
    commit

    publishAndApplyInvalidationWithRetry(productId)
```

This is a **conceptual model**—do not copy-paste assuming linearizability. `setIfGenerationStillEquals` must be an **atomic check-and-set**; generation increments must coordinate with commits/versions and guard against stale out-of-order events. If invalidations lag post-commit, old values still appear briefly. For **read-your-writes or strong consistency**, add version/session barriers or authoritative reads rather than relying purely on async events.

### 10.5. Multiple Concurrent Writers

Writer A commits `v13`; writer B commits `v14`. Invalidation events can arrive out of order:

```text
DB commit v13 -> event E13
DB commit v14 -> event E14
Consumer receives E14 before E13
```

If the consumer only **`DELETE`s** keys, late `E13` causes an extra miss without restoring stale data. If the consumer **`SET`s cache from event payloads**, applying `E13` after `E14` rolls the cache back to `v13`! Enforce monotonic versions/CAS and ignore out-of-order stale events.

**Event arrival time does not prove data recency.** Order by scoped source versions/sequences—never rely on wall clocks across services subject to clock skew.

## 11. Invalidation Depends on Resource-to-Derived-View Relationships

### 11.1. One Source Edit Affects Many Queries

Suppose a seller updates:

```json
{
  "productId": "SKU-5831",
  "category": "shoes",
  "displayPriceMinor": 150000,
  "currency": "VND",
  "inStock": false
}
```

Affected responses can include:

- `GET /v1/public/products/SKU-5831`.
- `GET /v1/public/products?category=shoes`.
- `GET /v1/public/products?sort=price&direction=asc`.
- `GET /v1/public/products?inStock=true`.
- `GET /v1/public/products?search=running`.
- Dashboard stats counting active products.
- CDN homepage featuring "Trending Products."

Clearing only the detail key leaves lists **still showing an out-of-stock item** or sorted by stale price. Model a **dependency graph** from source mutations to materialized views.

### 11.2. Scoping Invalidation Strategies

| Approach | When Useful | Cost/Risk |
| --- | --- | --- |
| Delete specific resource keys | Detail views with known keys | Misses lists and derived queries |
| Tag-based group purge | CDNs/queries tagged by resource | Tag management overhead; provider purge limits |
| Bump collection namespace version | Many queries depend on one collection | Mass cache misses on version bump; stale-key cleanup |
| Short TTL on dynamic queries | Too many filter/sort permutations to track | Higher origin load; brief staleness remains |
| Maintain dependency index | High-value derived views needing precise purge | Indexing and transaction overhead |
| Skip caching critical queries | Avoids staleness on sensitive paths | Higher latency/source load |

Paginated APIs also face **membership and ordering shifts**. Adding/removing an item shifts page 1 and page 2 even if items on page 2 stayed untouched. Cursor pagination can bind to snapshot/versions with clear semantics when underlying collections change.

### 11.3. Purging Lists Can Trigger Concurrent Misses

If one price edit invalidates **the whole catalog** across all edges, hundreds of thousands of callers can stampede origin. Combine:

- Minimal sufficient purge scope.
- `stale-while-revalidate` where use cases allow.
- Per-key request coalescing / single-flight.
- Concurrency caps and queueing.
- Pre-warming ultra-hot keys when warranted.

**Logically accurate invalidation that crashes origin** is still an unreliable design.

## 12. Multi-Layer Consistency and Client Expectations

### 12.1. Eventual Consistency: Changes Appear After a Lag

With TTLs and async invalidation, consumers can temporarily see old data. If the API **promises only eventual consistency**, document expected lag, freshness signals, and which endpoints read authoritative sources.

"Eventually" is not a promise of **"updates within N seconds"** unless mechanisms and SLAs back up N. You may publish measurable targets—e.g., 99% of catalog updates reflect at edges within 10 seconds—backed by telemetry and alerts when breached.

### 12.2. Read-Your-Writes: Users See Their Own Edits Immediately

User flow:

```text
PUT /v1/profile -> 200 OK, name = "Nguyễn An"
GET /v1/profile -> cached response still shows name = "An"
```

If the contract promises **read-your-writes**, stale reads right after edits break it. Mitigations:

- Invalidate/bypass cache for the principal after successful writes.
- Return a **source version** from the write and require subsequent GETs to read ≥ that version.
- Use session stickiness or primary reads for a brief post-write window where architecture allows.
- Synchronize caches before confirming writes, with clear failure semantics.

Each option involves trade-offs and rarely holds globally without effort: a `200 OK` from `PUT` will not clear browser HTTP caches on another device without explicit invalidation/revalidation rules.

### 12.3. Monotonic Reads: Versions Never Go Backward

A user reads `product v14` from one instance, then reads `v13` from a lagging replica. If **monotonic reads** are needed, enforce session/version barriers, source pinning, or version-floor checks. Cache hit ratios never reveal version regressions.

### 12.4. Strong Consistency for Side-Effecting Decisions

For:

```http
POST /v1/reservations HTTP/1.1
Content-Type: application/json

{"productId":"SKU-5831","quantity":1}
```

**Never trust cached stock counts as proof to reserve inventory** if the API guarantees no overselling. Execute reservation checks against the authoritative store inside a transaction or equivalent consistency mechanism.

An atomic write check:

```sql
UPDATE inventory
SET available_units = available_units - :quantity
WHERE product_id = :product_id
  AND available_units >= :quantity;
```

Verify affected row counts (e.g., exactly 1 row updated) and manage transactions/outbox for the reservation. **Atomic updates** enforce stock invariants inside the DB, while **idempotency** prevents double deductions if clients retry after timeouts. Caches assist display—never business-critical decisions.

### 12.5. Why Tuning TTLs Cannot Solve Consistency Guarantees

Long TTLs cut origin queries yet **widen stale windows** without invalidation. Short TTLs shrink average lag yet still fail to guarantee read-your-writes, monotonic reads, or atomic reservations.

**Strong consistency requires identifying the authoritative source and enforcing checks/writes at decision time**, not tweaking TTL numbers.

## 13. Personal Data, Tenant Isolation, and Cache Poisoning

### 13.1. Cached Responses Still Require Access Checks

Suppose:

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

The response carries customer name, phone, and address. If a shared cache keys only by `/v1/orders/ORD-5831`, another caller can receive the first caller's order.

**Minimum safeguards:**

- Authenticate and authorize resources before returning data per API policy.
- Never place private responses into shared caches unless isolation and cacheability are rigorously proven.
- When app caches store private data, keys must include **tenant, resource, principal/role/field projection, and API version** whenever those alter outputs.
- Cache hits must never skip object-level authorization; enforce permission checks on every request.
- Revocation flows must govern TTLs/invalidation for both data and **cached auth decisions**.

Under HTTP caching, shared caches restrict storing responses for `Authorization` requests unless specific directives allow it. Yet **permitted by HTTP** never equals **permitted by business privacy**, and misconfigured CDNs still leak. For sensitive data, prefer `Cache-Control: private, no-store` alongside strict app policies.

### 13.2. Include Every Content-Affecting Dimension in Keys

Dimensions that can alter responses:

| Dimension | Example | Risk If Omitted When Relevant |
| --- | --- | --- |
| Tenant/account | `TENANT-A` vs. `TENANT-B` | Cross-tenant data leak |
| Principal/role | User vs. admin | Exposes admin fields to regular users |
| Locale | `vi-VN` vs. `en-US` | Wrong language or formatting |
| Currency | `VND` vs. `USD` | Wrong prices/units |
| Query/filter/sort | `category=shoes&sort=price` | Wrong list contents |
| API version | `v1` vs. `v2` | Wrong schema/field semantics |
| Representation | `application/json` vs. other formats | Wrong `Content-Type` |
| Region | North vs. South warehouse | Wrong stock/delivery availability |
| Authorization scope | Permission to see sensitive fields | Data leak or policy violation |

**Never shove raw bearer tokens into cache keys or logs.** Use minimal, safe, revocable scope identifiers. Permission-dependent data often belongs **out of shared caches** even with detailed keys.

### 13.3. Cache Poisoning via Keys and Headers

When origin varies output by a header or query omitted from cache keys, one requester can poison the entry for others. Common culprits:

- `Host` and forwarding headers handled inconsistently by proxies/clients.
- Queries stripped or normalized differently between gateway and origin.
- `Accept-Language`, `Accept`, feature flags, or cookies shaping responses yet missing from cache policy.
- Routes with bodies or side effects misconfigured as public cacheable GETs.
- `Set-Cookie` or personal data accidentally stored in shared caches.

Protect via **accurate cache keys, matching `Vary`, aligned CDN/origin configs, input validation, and authorization**—not merely adding entropy to keys.

### 13.4. Signed URLs, Logout, and Permission Revocation

Signed, expiring document URLs can get cached by CDNs. Yet link expiry or token revocation **will not clear cached CDN copies** if files serve directly without re-checking authorization. Verify:

- Can URLs be forwarded/shared?
- Are signatures checked at the edge on **every request**, or only on origin misses?
- Can cache TTL outlive authorized access?
- After logout/revocation, can shared/private caches keep serving content?
- For ultra-sensitive files, should `no-store` or per-read authorization apply?

**A cache hit must never turn temporary access into permanent access.**

### 13.5. Data Deletion and Privacy Compliance

On personal-data deletion requests or retention limits, account for:

- Authoritative data and backups.
- Redis and in-process caches.
- CDNs and browser/device caches.
- Search indexes and derived views.
- Logs and monitoring stores.

A cache TTL alone does not fulfill organizational deletion obligations. Build **per-layer purge procedures and verification** aligned with policy without claiming "instant global deletion" where infeasible.

## 14. Cache Stampedes, Hot Keys, and Expiry Spikes

### 14.1. Thundering Herd on Simultaneous Misses

A popular product receives 20,000 requests/second. When its cache key expires and 1,000 requests miss simultaneously, all 1,000 hit the DB at once.

```mermaid
flowchart TD
    A["1,000 requests for same key"] --> B["Cache entry expires"]
    B --> C["1,000 cache misses"]
    C --> D["1,000 origin queries"]
    D --> E["Connection pool/DB overload"]
```

This is a **cache stampede** (or thundering herd). Short TTLs trigger stampedes more frequently when hot keys expire together.

### 14.2. Request Coalescing / Single-Flight

Let **one loader fetch per key**:

```text
if cache miss:
    if another loader for key already running:
        waitWithinDeadlineForItsResult()
    else:
        becomeLoaderForKey()
        loadFromAuthoritativeSource()
        storeIfStillValid()
        releaseWaiters()
```

Single-flight inside **one process** does not coordinate across other instances—each instance still launches one loader. Distributed locking/coalescing with leases and fencing helps when truly needed, provided lock failures, timeouts, and crashes are handled cleanly.

### 14.3. TTL Jitter

If 10,000 keys load in one batch with identical 300s TTLs, they expire simultaneously. Add **bounded jitter**:

```text
baseTTL = 300 seconds
jitter = random value in [-30, +30] seconds
effectiveTTL = baseTTL + jitter
```

This is an **illustrative model** to stagger expirations, not a default. If business freshness requires **never exceeding 300 seconds**, positive jitter up to 330s violates it unless invalidation/revalidation covers the gap—so use negative-only jitter `[270, 300]` or decouple storage TTL from business freshness.

### 14.4. Refresh-Ahead

For ultra-hot keys, proactively refresh **before expiry** to prevent misses. However:

- Pre-refreshing must still respect permissions and authoritative sources.
- Never reset `asOf` to `now` if origin returned an older snapshot.
- Guard against concurrent writes/invalidations using versions/generations so refreshes never overwrite newer data.
- Background refreshes consume capacity; enforce concurrency budgets.

### 14.5. Circuit Breakers Do Not Guarantee Stale Data Safety

During origin outages, `stale-if-error` may serve eligible cached content. Yet circuit breakers only shed origin calls—they **never verify** that cached data still matches current permissions, prices, or freshness rules.

When fresh data is mandatory, returning `503` beats serving unauthorized stale data. Failure-mode cache behavior must be explicit in the **API contract** and tested for staleness bounds.

## 15. Negative Caching: Caching "Not Found" Needs Policy Too

### 15.1. Why Cache Negative Outcomes?

APIs often receive repeated lookups for missing IDs:

```http
GET /v1/public/products/SKU-NOT-FOUND HTTP/1.1
Host: api.example.test
```

Querying the DB every time just to return `404` wastes load. **Negative caching** caches "not found" within permitted methods/scopes.

Separate two completely different cases:

1. Source was queried cleanly and confirmed **no product exists**.
2. Database timed out so **existence could not be determined**.

Case 2 **must never** be cached as "not found." Returning fake cached `404`s during outages tricks clients into thinking items were deleted.

### 15.2. Evaluate Negative TTLs Separately

A product might be created seconds after an earlier `404`. Long negative TTLs make newly created products **invisible**. Use shorter negative TTLs than positive TTLs, or invalidate negative entries upon creation.

HTTP caching also permits **heuristic caching** on certain statuses including `404`. To maintain tight control, emit explicit `Cache-Control` headers on important responses rather than assuming `404`s never cache.

### 15.3. `403`, `404` Resource Masking, and Cache Scope

APIs often return `404` to conceal existence of unauthorized resources. If shared caches store that `404` by URI alone, authorized owners later hit false `404`s; conversely, a cached `200` can leak to unauthorized callers.

Therefore, **negative caches also require tenant/principal/authorization scoping** whenever existence depends on permissions—otherwise use `no-store` and skip shared negative caching.

### 15.4. Should `500`/`503` Errors Be Cached?

Generally avoid caching transient errors as business rejections or caching outages indefinitely. Some layers intentionally cache brief error windows (`503`) to shield recovering origins, yet this requires **very short bounds, clear states, and fast recovery**.

If origin recovers while a CDN keeps serving cached `503`s for minutes, users stay locked out. Error caching must be intentional—never use a blanket "cache every response 5 minutes" rule.

## 16. Measuring Performance and Freshness: High Hit Ratio Doesn't Prove Quality

### 16.1. Core Metrics

| Metric | Question Answered |
| --- | --- |
| Cache hit/miss ratio by route/key class | Does caching offload the source? |
| Cache fill latency | How slow are misses, and do they spike? |
| p50/p95/p99 response latency | How long do callers wait, especially in the tail? |
| Origin QPS and CPU/connection usage | Does caching protect backend or just shift load into spikes? |
| HTTP `Age` and business `now - asOf` | Is freshness within contractual bounds? |
| Cache invalidation lag | How long from DB commit until all tiers stop serving old values? |
| Stale response rate | How many requests receive policy-permitted stale copies? |
| Read-your-writes violation rate | Do writers see stale values right after confirmed commits? |
| Stale fill / version regression count | Are entries overwritten by older snapshots? |
| Invalidation errors/retries | How often do purges/events fail or lag? |
| Request coalescing / stampede rate | How much duplicate origin work was prevented? |
| Business correction rate | How many orders/charges failed due to stale prices/stock? |
| Cache eviction/memory pressure | Are memory caps forcing premature evictions? |
| Unauthorized cache exposure checks | Can tenants/principals reach each other's cached data? |

**A 99% cache hit ratio** sounds impressive, yet if the critical 1% settles payments with wrong prices, the system fails. Conversely, an authoritative financial API can validly run low hit ratios while honoring its contract.

### 16.2. Useful Calculations

Let \(H\) be hit ratio, \(L_{\text{hit}}\) hit latency, and \(L_{\text{miss}}\) miss latency (including fetch and processing). Mean latency can be approximated simply as:

\[
E[L] = H L_{\text{hit}} + (1-H)L_{\text{miss}}
\]

For example, `H = 0.9`, `L_hit = 5 ms`, `L_miss = 100 ms`:

\[
E[L] = 0.9\times5 + 0.1\times100 = 14.5\ \mathrm{ms}
\]

This simple average model **cannot predict p95/p99** and omits consistency costs, invalidation overhead, stale reads, and concurrent miss bursts.

### 16.3. Avoid High-Cardinality Metric Labels

Never attach raw `productId`, token-bearing URLs, idempotency keys, emails, phone numbers, or principal-bearing cache keys as arbitrary metric labels. Use bounded label sets such as:

```text
route = "/v1/public/products/{id}"
cache_layer = "edge" | "redis" | "inprocess"
result = "hit" | "miss" | "stale" | "revalidated"
invalidation_reason = "product_updated" | "ttl" | "manual_purge"
```

Use authorized, retention-bounded logs and traces to inspect individual IDs—not exploding time-series metrics.

## 17. What Must an API Contract Publish About Caching?

### 17.1. Choices Consumers Need to Know

| Contract Element | Consumer Question | Illustrative Choice |
| --- | --- | --- |
| Cacheability | Can responses cache publicly or privately? | `public` for catalog; `private, no-store` for orders |
| Freshness | How stale may data be? | Catalog pages may lag updates up to a published bound |
| Revalidation | How to check currency without full redownload? | `ETag`, `If-None-Match`, `304` |
| Business `asOf` | When was the underlying value observed? | Explicit `asOf` on shipping estimates |
| Stale on failure | Does the API serve stale on origin outages? | Only on explicitly permitted reference endpoints |
| Invalidation | On product edit, which keys/lists refresh? | Events + tag purges + fallback TTLs |
| Read-your-writes | After `PUT` succeeds, does `GET` see the edit? | Authoritative read or version barrier |
| Negative results | Are `404`s cached? | Explicit headers, short TTL, properly scoped |
| Authorization | Does caching depend on principal/tenant/role? | No shared caching for personal data |
| Error semantics | How do cache misses/down origins differ from "not found"? | `503` vs. `404` or `UNAVAILABLE` state |
| Retry/fallback | How much staleness is allowed on error? | `stale-if-error` strictly on eligible data |
| Policy changes | Is raising TTL / changing invalidation a behavioral change? | Review compatibility before rollout |

### 17.2. Separate HTTP Statuses from Cache Semantics

| Scenario | Example Response | Caller Interpretation |
| --- | --- | --- |
| Successful fresh origin GET | `200` + body, ETag | Representation storable per policy |
| Conditional GET, unchanged representation | `304` + relevant metadata | Reuse valid stored cached body |
| Resource genuinely absent | `404` per contract | Do not assume server failure |
| Origin down, no valid fallback | `503` | Cannot verify current data right now |
| Invalid permissions | `401`/`403`/`404` per policy | Never use cache to bypass permissions |
| `PUT` with stale `If-Match` | `412` | Refused write against mutated snapshot |
| HTTP-cached stale GET served | `200` from cache (where allowed) | May reflect lag within documented window |

**`304 Not Modified` does not guarantee "nobody edited the database anywhere"**—it applies to the selected representation and request conditions. **`412` on stale writes** is not a cache-miss error.

### 17.3. Changing TTL Is Also a Behavioral Change

Suppose clients expect catalog edits to appear within ~30 seconds. The provider bumps `max-age` from 30 seconds to 15 minutes silently. Even though **the JSON schema stayed unchanged**, altering **observable freshness** can break partner workflows.

Similarly, turning on `stale-if-error` for 1 hour changes response guarantees. Treat material freshness/fallback changes as **consistency/reliability contract changes** requiring documentation, client testing, and coordinated rollouts.

## 18. End-to-End Design Example: Updating a Hot Product's Price

### 18.1. Business Requirements

Suppose the platform has:

- `GET /v1/public/products/SKU-5831`: public catalog display; bounded lag acceptable.
- `GET /v1/public/products?category=shoes`: filtered/sorted collection.
- `PUT /v1/admin/products/SKU-5831`: admin updates price after authn/authz.
- `POST /v1/orders`: places order; price must be **computed and confirmed against authoritative business data at order creation**.

Illustrative policy:

| Target | Proposed Policy for Discussion |
| --- | --- |
| Public catalog detail | Short HTTP freshness, ETag, invalidation on update |
| Category list | Moderate TTL, tag purge / collection version, ETag if feasible |
| Customer's private orders | No shared cache; enforce permissions and field projection |
| Checkout / final price | Read authoritative source and verify version/price inside transaction |
| Delivery estimate | If cached, include `asOf` and availability per contract |

TTLs below are **illustrative design examples**, not universal defaults.

### 18.2. Timeline of a Price Change

```mermaid
sequenceDiagram
    autonumber
    participant A as Admin
    participant P as Products API
    participant D as Database
    participant O as Outbox/Event bus
    participant R as Redis/App Cache
    participant E as CDN
    participant C as Customer
    A->>P: PUT product price=150000, If-Match v12
    P->>D: Transaction: update price, v13 + outbox event
    D-->>P: COMMIT succeeded
    P-->>A: 200 OK, ETag v13
    O->>O: Deliver product.updated v13
    O->>R: Invalidate/version related caches
    O->>E: Purge tag product-SKU-5831 (if supported)
    C->>E: GET detail catalog
    alt Edge holds v13
        E-->>C: 200 body v13 per cache policy
    else Edge un-invalidated or expired
        E->>P: Revalidate/fetch per contract
        P-->>E: v13 when reading accurate source
        E-->>C: 200 body v13
    end
```

**Important disclosure:** events/purges are asynchronous, so a brief window exists where clients still see `v12`. Without strong synchronous barriers, never promise every CDN edge and device instantly shows `v13` the millisecond admin gets `200`.

### 18.3. Checkout Path Needs Stronger Guarantees Than Catalog Path

Clients might view old price `120000` and click Buy. The server must never trust **client-submitted prices** unchecked. The API can:

1. Accept `productId` and quantity, ignoring client-supplied prices.
2. Inside the transaction or consistency boundary, verify active price/version rules and purchase permissions.
3. If price changed since the customer's quoted version, reject with a conflict or re-confirmation flow per contract.
4. Create orders/payments only after guarding price, stock, and idempotency at write time.

Example rejection on stale price:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/price-changed",
  "title": "Product price changed",
  "status": 409,
  "code": "PRICE_CHANGED",
  "detail": "Current price differs from the price you confirmed.",
  "productId": "SKU-5831"
}
```

This is an **illustrative contract**; other APIs return business codes or signed time-limited price quotes. The core rule stays constant: **display caches never override final pricing authority**.

### 18.4. Why Check All Cache Tiers During Investigations?

When admins complain "I edited it yet customers still see the old price," trace methodically:

1. Confirm authoritative DB holds `v13`.
2. Confirm outbox event `v13` was emitted.
3. Confirm invalidation consumers processed it cleanly (check retries/ordering).
4. Inspect Redis/in-process caches: does `v12` remain, under which key/generation?
5. Inspect CDN: which edge POP still holds `v12`, and what are `Age`/ETag/TTL?
6. Inspect browser: served from HTTP cache or local UI state?
7. Verify checkout API: does **final settlement** use the live authoritative price?

Never wipe all caches globally before finding the root cause—blanket purges spike origin QPS and mask races that will recur.

## 19. Test Matrix for TTLs, Invalidation, and Consistency

Use **controllable test clocks**, multi-instance backends, staging Redis/CDN gateways, simulated replica lag, and fault injection. Assert **bodies, versions, permissions, and business side effects**—not just `200` status.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | GET catalog on cold cache | Fetches source accurately, stores entry with valid TTL |
| T02 | Repeat GET while fresh | Serves valid cached copy per policy without unneeded source hit |
| T03 | Past TTL after source edit | Fetches/revalidates and serves new version per contract |
| T04 | Cache entry exists yet exceeds business freshness bound | Not treated as current value |
| T05 | Copy old entry into fresh cache | `asOf` is not faked as current |
| T06 | HTTP `Age` increases across shared caches | HTTP age computed/exposed properly where supported |
| T07 | `max-age=60`, `s-maxage=300` | Browser and shared caches honor distinct freshness windows |
| T08 | `Cache-Control: private` on user response | Shared caches do not store per policy |
| T09 | `Cache-Control: no-store` | Compliant caches store neither request nor response |
| T10 | `Cache-Control: no-cache` | May store yet revalidates before reuse |
| T11 | `If-None-Match` with matching ETag | `304`, cache reuses valid body |
| T12 | `If-None-Match` with stale ETag | `200` new body and ETag |
| T13 | Weak ETag in GET revalidation | Weak comparison matches semantically |
| T14 | Weak ETag in `If-Match` write | Rejected by strong comparison |
| T15 | `Last-Modified` 1s resolution on rapid edits | Weak timestamp never mistaken for lost-update lock |
| T16 | Varying `Accept-Language` bodies | HTTP cache separates variants via `Vary` |
| T17 | Product updated while detail cached in Redis | Key/namespace invalidated per policy |
| T18 | Product changes category or price | Affected list/filter/sort caches invalidated |
| T19 | Product created right after negative-cached `404` | Negative entry invalidated/expires promptly |
| T20 | DB error on cache miss | Never caches a fake `404` |
| T21 | Transient `503` from origin | Error not treated as "missing" or cached indefinitely |
| T22 | Writer deletes key **before commit** while reader loads stale | Test detects race or confirms protection prevents resurrection |
| T23 | Writer commits then deletes; stale reader writes after | Versioning/generation stops stale resurrection or window documented |
| T24 | Event `v14` arrives before `v13` | Cache does not roll back `v13`/`v14` via stale event |
| T25 | Outbox event fails initially then retries | Invalidation eventually executes without dropping |
| T26 | CDN purge succeeds while browser holds fresh copy | Per-tier freshness contract verified |
| T27 | Admin `PUT` followed immediately by `GET` | Satisfies read-your-writes if promised |
| T28 | Client hits `v13` replica after reading `v14` | Satisfies monotonic reads if promised |
| T29 | Checkout after price edit while catalog stale | Checkout settles/validates against authoritative price |
| T30 | Two concurrent reservations read same stock cache | Never oversells; atomic check at write time |
| T31 | Retry reservation after timeout | Idempotency prevents double hold/deduction |
| T32 | Tenant B GETs tenant A's URL | Never receives A's data from shared caches/edges |
| T33 | Caller loses permissions while entry fresh | Cache never bypasses revocation policy |
| T34 | Cache key omits `currency` | Contract test catches wrong currency returned |
| T35 | CDN strips representation-affecting query param | Test catches cache key poisoning/collision |
| T36 | 1,000 requests miss hot key concurrently | Coalescing/limits prevent origin stampede |
| T37 | Slow refresh-ahead overlaps writer update | Refresh never overwrites newer snapshot with older one |
| T38 | Positive TTL jitter | Never breaches committed business freshness bound |
| T39 | Origin fails and `stale-if-error` allowed | Serves stale only on eligible routes/windows |
| T40 | Origin fails on mandatory auth/payment reads | Never falls back to stale past permissions/rules |
| T41 | One CDN POP misses purge briefly | Invalidation lag measured; never falsely promised instant |
| T42 | High hit ratio yet long stale responses | Freshness alerts catch drift independently of hit ratio |
| T43 | API raises TTL from 30s to 15 min | Freshness compatibility reviewed with consumers |
| T44 | New versioned asset URL published | Old immutable bytes untouched; referencing page updates |

### 19.1. Gherkin Scenarios

```gherkin
Feature: Products API data freshness and cache invalidation

  Scenario: Product price changes before TTL expires
    Given product SKU-5831 has price 120000 and version v12 in cache
    And an admin is authorized to update the product
    When the admin commits price 150000 creating version v13
    And the contractual invalidation mechanism processes the change
    Then new GETs do not keep serving cached v12 past allowed windows
    And checkout price settlement never trusts cached catalog v12

  Scenario: Stale reader attempts cache fill after invalidation
    Given reader A misses cache and reads snapshot v12
    And writer B commits snapshot v13 and invalidates cache
    When reader A attempts to write snapshot v12 into cache afterward
    Then versioning or generation tokens block v12 from becoming current
    And cache never serves v12 as latest after v13 is known

  Scenario: Negative cache never turns outage into non-existent
    Given cache holds no entry for SKU-5831
    And the database is temporarily unavailable
    When client GETs product SKU-5831
    Then API does not cache a 404 as if the product does not exist
    And response reports the source outage per contract

  Scenario: Private data never mixes across shared cache
    Given TENANT-A owns order ORD-5831 containing recipient details
    And TENANT-B lacks permission to read that order
    When tenant B requests the same URI through edge cache
    Then cache never returns TENANT-A's private representation
    And authorization is never skipped on cache hits

  Scenario: 1,000 concurrent clients hit expired hot key
    Given a hot product key just expired
    When 1,000 clients request that key concurrently
    Then backend queries are bounded by coalescing and capacity policy
    And requests do not queue unboundedly when origin slows down
```

### 19.2. Postconditions to Verify

After every test, don't just ask "did the API return the right HTTP status?" Check:

1. What is the **authoritative value/version** at the source?
2. Which **version**, age, and key scope does each cache tier hold?
3. Which **invalidation events** emitted and consumed, including failures/retries?
4. Does a writer immediately see **its own written version** where promised?
5. Are there any **cross-tenant or cross-principal** field/object leaks?
6. Did any transaction/reservation execute on **stale cached decisions**?
7. On origin outages, did stale fallback honor **exact routes and windows**?
8. Did latency, hit ratios, DB load, and concurrency stay within budget?

## 20. Practice Exercise: Picking TTLs and Invalidation for Three APIs

A shipping integration platform serves three endpoints:

```http
GET /v1/public/shipping-services HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

```http
POST /v1/shipment-reservations HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"shipmentId":"SHP-9027","slotId":"SLOT-17"}
```

Business assumptions:

- **Public shipping services** change only a few times daily and can be cached within a published window.
- **Shipment status** updates via webhooks and occasional reconciliation workers. Some clients display it; others trigger downstream workflow steps from it.
- **Reserving delivery slots** must prevent double-booking or exceeding capacity; cached slot availability works for UI hints yet cannot confirm reservations.

**Questions:**

1. Which endpoint fits `Cache-Control: public`, and which need `private`/`no-store` or strict scoping? Why?
2. If the public service list caches for 10 minutes, which tiers need invalidation when an admin removes `EXPRESS`?
3. If CDN purge succeeds yet browsers hold old copies, what must the contract clarify?
4. When a shipment moves from `IN_TRANSIT` to `DELIVERED`, how do you update both detail caches and the "in-transit shipments" collection?
5. If a worker receives event v17 after v18, why is "later arrival = newer" wrong?
6. If status queries read a lagging replica, does an ETag ensure seeing latest primary state?
7. During slot reservation, why isn't cached `availableSlots=1` enough to confirm booking?
8. If a reservation request times out and the client retries, what is needed besides caches and atomic decrements?
9. When a cache entry is populated at 09:02 from data observed at 09:00, which timestamp goes into `asOf`?
10. When tenant B sends `GET /shipments/{id}` on the same URI as tenant A, what happens if cache keys contain only shipment ID?
11. When Shipping API fails, when can you return `STALE` status vs. failing rather than faking status?
12. If 500 keys expire together on the hour, how do you stop 500 simultaneous DB loads?
13. If a `404` caches for 5 minutes yet the shipment is created 30 seconds later, what policy fixes this?
14. Raising `max-age` from 30 seconds to 30 minutes breaks behavioral expectations for which consumers?
15. When trying to maximize hit ratio, why must you still measure **freshness violations and bad business decisions**?

### 20.1. Answer Hints

**Q1–3:** Public shipping services suit shared caching if free of private data. Private shipments require tenant/role/field checks and stricter cache policies. Separate Redis/in-process, CDN, and browser invalidation; CDN purges do not wipe user devices.

**Q4–6:** Versioned events + outboxes invalidate both details and derived collections while handling delays, duplicates, and reordering. ETags validate selected representations; if origin reads a lagging replica, revalidation merely validates **the replica's old snapshot**, not primary state.

**Q7–9:** Reservations require authoritative conditional/atomic writes plus idempotency for retries. `asOf` marks when data was **observed/verified**, not when the cache entry was written.

**Q10–12:** Scope caches strictly by permissions and data dimensions; stale fallbacks apply only within permitted use cases/freshness contracts. Coalescing, concurrency caps, refresh-ahead, and bounded TTL jitter prevent stampedes.

**Q13–15:** Negative caching needs tight TTLs and invalidation on creation. Raising TTLs degrades freshness consumers rely on. Always track correctness and freshness alongside hit ratios and latency.

## 21. Misconceptions That Lead to Bugs

| Misconception | Correct Understanding |
| --- | --- |
| "Unexpired TTL means data is current." | TTL is a policy bound; source may have changed earlier |
| "Expired TTL deletes data physically right away." | Expiration/freshness and physical eviction differ |
| "CDN purge cleared every browser." | Each cache tier has independent rules and boundaries |
| "Post-commit Redis delete prevents all races." | Old readers can refill stale snapshots post-delete |
| "Invalidate detail key only; lists auto-update." | Derived lists/filters/sorts need explicit invalidation |
| "GET ETag proves no DB field changed anywhere." | ETag validates only the selected representation |
| "Weak ETag works in `If-Match` against lost updates." | `If-Match` requires strong comparison |
| "`304` returns a fresh JSON payload." | `304` revalidates; caches reuse stored bodies |
| "`no-cache` bars storing responses." | Allows storage while requiring revalidation before reuse |
| "`private` skips authentication." | Still must authenticate/authorize before serving |
| "High hit ratio proves data accuracy." | Measure freshness, permissions, and consistency too |
| "1-second-old stock cache suffices to deduct inventory." | Transactional decisions require write-time guards |
| "HTTP `Age` equals business data age." | `Age` tracks HTTP response age; origin data may predate it |
| "`stale-if-error` allows serving stale endlessly." | Bounded by policy and eligible use cases |
| "A `404` definitely means resource doesn't exist." | Can reflect outages or permission masking; scope negative caches |
| "Raising `s-maxage` affects no consumers." | Extends how long shared caches serve stale copies |
| "Loading only on misses avoids races." | Concurrent refreshes, writes, and invalidations overlap |
| "Public-caching authorized responses by `Authorization` is safe." | Must evaluate HTTP rules, personal data, and tenant isolation |

## 22. Freshness, TTL, and Invalidation Design Checklist

1. **Classify data:** static text, catalogs, display prices, checkout prices, order states, stock, and permissions have distinct freshness needs.
2. **Name authoritative sources:** when two copies differ, which one wins?
3. **Set freshness criteria per use case:** avoid one global TTL purely for convenience.
4. **Separate storage TTL, HTTP freshness, and business freshness:** they mean different things.
5. **Map all cache tiers:** browsers, CDNs, gateways, in-process, distributed caches, and replicas.
6. **Include all key dimensions:** resource, filters, sorts, currency, locale, version, tenant, principal/field scope as needed.
7. **Pick exact `Cache-Control`:** `max-age`, `s-maxage`, `private`, `no-cache`, `no-store`, `must-revalidate`, and stale extensions where valid.
8. **Emit accurate validators:** `ETag`/`If-None-Match`/`304` for revalidation; never confuse with `If-Match` for writes.
9. **Expose `asOf` when relevant:** show business observation time without faking timestamps on cache copies.
10. **Choose write invalidation:** deletes, events, tag purges, versioned keys, or write updates with failure recovery.
11. **Track derived views:** details, lists, searches, sorts, pages, and aggregates share source dependencies.
12. **Audit concurrency races:** pre-commit deletes, stale-after-delete fills, out-of-order events, and overlapping refreshes.
13. **Guard decision points:** payments, reservations, and sensitive auth must never trust reference display caches.
14. **Document consistency contracts:** eventual, read-your-writes, monotonic, or stronger guarantees as needed.
15. **Bound stale fallbacks:** restrict `stale-while-revalidate`/`stale-if-error` to valid routes and windows.
16. **Protect privacy:** never mix tenants/roles; account for caches on revocation and data deletion.
17. **Define negative caching policy:** separate real absence from source failures; cap TTLs and invalidate on creation.
18. **Prevent stampedes:** coalescing, TTL jitter, bounded concurrency, refresh-ahead, and admission control.
19. **Measure quality alongside cost:** hit ratio, p95/p99, invalidation lag, stale age, security violations, and business accuracy.
20. **Fault-injection test:** origin outages, slow purges, cache-fill races, multi-instance setups, replica lag, and hot keys.
21. **Govern contract changes:** raising TTLs, adding stale fallbacks, or shifting cache policy needs compatibility review.
22. **Operational runbooks:** dashboards, lag alerts, bounded manual purges, and reconciliation when invalidation fails.

## 23. Summary

**Data freshness** is not merely the age of an object in Redis or a CDN—it asks whether **values remain current, authentic, authorized, and consistent enough for consumer decisions**. **TTLs** offload backends and schedule expiry/revalidation, yet never prove source data stayed untouched. **Cache invalidation** surfaces changes sooner, yet requires coordinating multiple tiers, derived views, and concurrency races across transactions, events, and refills.

Reliable APIs pair **HTTP `Cache-Control` and conditional requests**, **source-driven versioning/invalidation**, **properly scoped keys/authorization**, and **use-case-aligned consistency**. Reference displays tolerate bounded staleness; payments, reservations, and permission checks demand authoritative validation at execution time.

When freshness, TTLs, and invalidation are designed as **explicit parts of the API contract**, integration systems achieve low latency and lean resource usage **without sacrificing data truth, privacy, or sound decision-making**.
