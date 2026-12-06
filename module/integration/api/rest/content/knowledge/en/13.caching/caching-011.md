# Cache Invalidation After Writes and Consistency Bounds

## 1. The Problem: Data Updated, Yet API Still Returns Old Version

An e-commerce REST API lets customers browse products, admins change prices, and apps check stock. To ease database load, the system caches **GET /api/products/42** results for 5 minutes. Later, an admin sends **PATCH /api/products/42** to change the price from 120,000 VND to 99,000 VND. The database confirms the update, yet many users continue seeing the old price.

In this situation, the HTTP API may return **200 OK** for PATCH while **read-after-write behavior** misses expectations. Potential causes:

- Application cache was not invalidated after the transaction.
- The API evicted cache on one instance while another instance kept the old copy.
- **CDN/reverse proxy** held the old GET and never saw the PATCH request.
- Cache was invalidated right on time, yet a concurrent GET **populated stale data back into the cache**.
- Reads hit a **read replica** lagging behind the primary, causing the cache refill to store the old copy.
- Clients/browsers kept using responses still **fresh** under Cache-Control without sending a new request.

Hence, "add Redis", "use a short TTL", or "call evict after save" **cannot solve the entire problem on their own**.

The lesson **"Cache Invalidation After Writes and Consistency Bounds"** belongs to the **Caching** chapter of the **INTEGRATION_API_REST** module. Learners apply knowledge of **resources, URIs, HTTP methods and statuses, response contracts, ETags, conditional requests, authentication/authorization, OpenAPI, and Java/Spring testing** to design caching with sound semantics.

After this lesson, you will be able to:

1. Distinguish **cache invalidation** from **cache refresh**, TTL, and HTTP conditional requests.
2. Explain when HTTP caches must invalidate representations after unsafe methods per **RFC 9111**, and why that is insufficient for all layers.
3. Align invalidation timing with **database commits**, analyze races between GETs and writes, and choose mitigations.
4. Design **read-your-writes, eventual consistency, and bounded staleness** matching business needs.
5. Apply **ETag/If-None-Match/If-Match**, Cache-Control, and user/tenant-scoped cache keys properly.
6. Describe implementations with Spring Cache, after-commit events, outbox for multi-node deployments, and failure test plans.

> **Principle:** A cache is a **copy permitted within a defined consistency bound**. To guarantee observing updated data, specify **which cache**, **when it is invalidated**, **who sees the new data**, and **when other copies are allowed to expire**.

## 2. Where Caches Sit and the "Source of Truth"

A GET request can pass through multiple caches, not just one Redis instance:

~~~mermaid
flowchart LR
    B["Browser / mobile client cache"] --> C["CDN / edge cache"]
    C --> P["Reverse proxy / API gateway cache"]
    P --> A["REST API"]
    A --> L["Local in-memory cache"]
    L --> D["Distributed cache"]
    D --> DB[("Primary database / source of truth")]
    DB --> RR[("Read replica")]
    A -. "may read" .-> RR
~~~

This diagram is a **conceptual model**, not implying an application must deploy every tier. In real systems, misses in local/distributed caches can hit primary or replica depending on architecture; each tier has its own keys, TTL, invalidation mechanism, and sharing scope.

| Tier | Who Manages It? | Common Invalidation Mechanisms | Risks |
|---|---|---|---|
| **Browser / HTTP client** | Browser, SDK | HTTP cache semantics, revalidation, local cleanup | Continues using fresh copies after server updates |
| **CDN / edge** | CDN or organization | TTL, URI/tag purge, key rotation, revalidation | Edge regions purge non-simultaneously |
| **Reverse proxy** | Gateway/proxy | HTTP invalidation, proxy policies, purge | Write requests bypass that cache |
| **Local in-memory** | Each API instance | Per-instance eviction, broadcast, TTL | One node evicts while peers hold old data |
| **Distributed cache** | Redis/managed cache/app | DEL, tags/versions, TTL, events | Delete/set out of sync with DB commits |
| **Read replica/materialized view** | Database/consumers | Replication or view refresh | Lag persists even after cache miss |

The **source of truth** is usually the transactional database or domain-authoritative store. Yet **reading directly from the DB can still fall short** if queries hit an eventual-consistent replica or a lagging materialized view.

### "Write Succeeded" Must Be Defined

For **PATCH /products/42**, at least three distinct moments exist:

1. **Write received**: server received the request; transaction may not have committed yet.
2. **Write committed**: change is durably committed per database guarantees.
3. **Write visible**: all relevant read paths observe the new version per consistency commitments.

An HTTP **200 OK/204 No Content** after a mutation must make clear which moment was reached. If the API only **accepted asynchronous work**, **202 Accepted** with a status-tracking resource fits better—never advertise it as a completed commit.

## 3. Cache Invalidation, Expiration, Refresh, and Revalidation Differ

| Mechanism | Interpretation | When Suitable | What It Does Not Guarantee |
|---|---|---|---|
| **TTL expiration** | Copies turn stale after a preset time | Data tolerates bounded lag | Does not show updates right upon write |
| **Explicit invalidation / eviction** | Marks copies unusable or deletes entries | Shrinks post-write stale window | Does not automatically sync all cache tiers |
| **Refresh** | Fetches new representation and replaces entry | Hot data expecting heavy cache misses | Refresh reading a lagging replica can re-populate stale data |
| **Revalidation** | HTTP cache asks origin if stored copy is still valid, usually via validators | Saves bandwidth when stale | Does not force origin check while fresh and allowed |
| **Versioned cache key** | Cache key embeds content version; version bump switches to a new key | Prevents stale reads overwriting newer entries | Requires reading fresh version and cleaning old keys |
| **Bypass cache** | Reads a path with stronger consistency guarantees | Read-after-write, financial/stock decisions | Higher cost and load; replicas may still lag |

### What Is a "Stale" Cache Entry?

A **stale** representation in HTTP caching is one whose freshness lifetime expired; from a business view, however, a copy **still TTL-fresh yet differing from the updated database** is also **content-stale**.

For instance, `Cache-Control: max-age=300`: at t=0 cache stores price 120,000. At t=20 price updates to 99,000. At t=30, absent invalidation, the HTTP cache still treats the stored copy as **fresh** for the remaining TTL, even though the price changed. **HTTP freshness and business freshness are not the same concept.**

### Invalidation Is Not Always Physical Deletion

A cache can delete an entry, mark it invalid, rotate versions, or keep a stale entry for policy-allowed fallback. What must be verified is that **caches stop serving wrong copies outside agreed bounds**, not necessarily that a specific `DEL` command executed.

## 4. HTTP Rules: Do Write Operations Automatically Invalidate Caches?

Under **RFC 9111, Section 4.4 (Invalidating Stored Responses)**, when an HTTP cache **receives a non-error response** to a request using an **unsafe** method or a method whose safety is unknown, the cache **must invalidate the target URI** of the request.

### Safe vs. Unsafe Methods

- **GET** and **HEAD** are safe under HTTP semantics; they are not meant to trigger client-requested business mutations.
- **POST, PUT, PATCH, DELETE** handle interactions that may mutate state, so caches observing them must apply invalidation rules.
- **OPTIONS** is also safe under HTTP semantics and not used for writes.

Suppose an intermediate cache stored the response to:

~~~http
GET /api/products/42 HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Cache-Control: public, max-age=300
ETag: "product-42-v5"

{"id":42,"price":120000}
~~~

Later, **that exact same cache** receives a successful response to:

~~~http
PATCH /api/products/42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
If-Match: "product-42-v5"

{"price":99000}
~~~

~~~http
HTTP/1.1 204 No Content
ETag: "product-42-v6"

~~~

Under these conditions, the HTTP cache observing the mutation response must **invalidate stored responses for the target URI `/api/products/42`**. This does not mean it automatically locates every other representation of the product or every collection page.

### Crucial Limitations of Automatic HTTP Invalidation

1. **Only caches that actually witness the unsafe operation's response apply this rule.** If a browser sends PATCH via another route while a GET-serving CDN never sees the PATCH, the CDN will not know to purge.
2. **Target URI** is the destination of the write request. `PATCH /api/products/42` does not automatically update caches for `/api/products?category=BOOK`, `/api/search?q=...`, or `/api/categories/7/count`.
3. An HTTP cache **may** additionally invalidate related URIs—notably URIs in **Location** and **Content-Location** headers of the response—yet this is **not universally guaranteed behavior**.
4. An HTTP cache **must not** let URIs from a **different origin** in those header fields trigger invalidation outside the target URI's origin under standard rules.
5. **Error** responses do not trigger this write invalidation rule like non-error write responses. Never assume a PATCH returning 409/412 updated data.
6. **Application/Redis** caches do not obey HTTP invalidation just because the server used PATCH; application logic must implement its own invalidation.

### POST to a Collection Scenario

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"cartId":"cart-9"}
~~~

~~~http
HTTP/1.1 201 Created
Location: /api/orders/913
Content-Type: application/json

{"id":913,"status":"CREATED"}
~~~

A cache witnessing the successful POST must invalidate **target `/api/orders`**. The URI in **Location** is a candidate for extra invalidation, though you should not rely on every proxy doing the same. Order creation may also alter `/api/orders?status=CREATED&sort=...`, dashboard counters, and search caches: APIs must design invalidation around **data dependencies**, not just the request target.

### Beware of Cache Key Variants

Many HTTP caches partition responses by **URI + Vary headers**. Target invalidation must prevent stored responses matching the target URI from being reused improperly, including all matching variants. Never delete one app-chosen JSON key and claim all HTTP variants were invalidated.

## 5. Dependency Graph: Which Representations Does a Mutation Dirty?

View cacheable responses as **projections** of data:

~~~mermaid
flowchart LR
    W["PATCH /api/products/42"] --> DB[("Products DB")]
    DB --> P["GET /api/products/42"]
    DB --> C["GET /api/products?category=BOOK"]
    DB --> S["GET /api/search?q=java"]
    DB --> T["GET /api/categories/BOOK/summary"]
    DB --> R["GET /api/recommendations?user=..."]
    P -. "explicit target invalidation" .-> I["Invalidation strategy"]
    C -. "dependency" .-> I
    S -. "dependency" .-> I
    T -. "dependency" .-> I
    R -. "may tolerate staleness" .-> I
~~~

A **price** change can affect the item, price-displaying list pages, search results, totals, or recommendations. A **name** change affects lists/sorts/search differently; a **stock** change may affect an "in stock" badge without needing to invalidate static product descriptions.

### Mapping Dependencies by Write Type

| Write Command | Target URI | Potentially Affected Representations | Suggested Solution |
|---|---|---|---|
| PATCH product price | `/products/{id}` | Item, category lists, search, prices in recommendations | Evict by product ID + category tag/TTL strategy for search |
| POST new product | `/products` | Collection and related filters/counts | Evict collection/tag, update index asynchronously with separate SLO |
| DELETE product | `/products/{id}` | Item, collection, search, carts holding copies | Evict + remove/tombstone properly; prevent resurrecting old copy |
| PATCH order status | `/orders/{id}` | Item, status-filtered lists, stats, timeline | Event by order ID; invalidate pages/summaries or use TTL |
| POST payment | `/payments` | Payment, order balance, history, limits | Never rely on stale caches for charging decisions; read-after-write per guarantees |

**Key point:** you do not always have to evict every query key on a single record write if cost is prohibitive. Alternatives include:

- Tag/cache dependencies to purge groups of representations.
- Versioning **collection generations** so old keys are no longer queried.
- Short TTLs for large views with documented eventual consistency.
- Skipping caching for queries requiring instant update visibility.
- Separating read projections/indexes with explicit update-lag SLOs.

## 6. Choosing Caching and Invalidation Strategies

| Pattern | Read | Write | Pros | Risks/Trade-offs |
|---|---|---|---|---|
| **Cache-aside / lazy loading** | Cache miss → DB → cache | Commit DB then evict related cache | Simple, common | GET race fills stale; double miss; mis-timed eviction |
| **Read-through** | Cache layer loads from DB | Must attach invalidation/update mechanism | Simplifies caller | Cache layer must understand data source, permissions, and consistency |
| **Write-through** | Read from cache/DB per design | Write through cache then DB synchronously | Keeps cache aligned with writes | Must handle atomicity/errors across two systems; ordering and latency |
| **Write-around** | Read via cache-aside | Write DB and invalidate/skip cache update | Cuts cache pollution on write-heavy workloads | Post-write reads miss and must hit fresh source |
| **Write-behind / write-back** | Cache may hold newer state before DB | Sync asynchronously to source later | Cuts write latency | Data loss and conflict risks; needs durable logs, replay, ordering |
| **TTL-only** | Use copy until TTL expires | No invalidation messages | Low coupling, simple | Staleness up to allowed TTL, or longer with stale policies |
| **Versioned key** | Key includes version/generation | Bump version after commit | Stops stale reads overwriting newer keys | Must fetch latest version and clean old keys |

**Write-through** lacks automatic atomic transactions across an independent cache and database. **Write-behind** should never be used for financial transactions or inventory without robust durability and recovery guarantees.

### Choosing by Business Risk

| Data Type | Typical Consistency Requirement | Starting Strategy |
|---|---|---|
| Rarely changing catalog descriptions | Brief staleness tolerated | CDN/HTTP max-age + purge on edit or bounded TTL |
| Promotional pricing | Lag must be transparent, governed by legal/business rules | Evict on price + bounded TTL + authoritative price check at checkout |
| Content-hashed images, CSS, static files | Immutable per version | Content-hashed URLs and `immutable` |
| Order state for the user who just updated it | Often needs read-your-writes | Bypass/read primary or version-aware cache |
| Balances, payment decisions, reservations | Requires accuracy and concurrency control | Transact at source of truth, never decide from eventual-consistent caches |
| Aggregated analytics reports | Can be eventual-consistent | Async-updated projections showing `asOf` timestamp and lag SLO |

Never apply a single fixed TTL to all endpoints. Payloads sharing the exact same JSON schema can have **vastly different consistency requirements**.

## 7. Write and Invalidation Ordering: Why Commits Matter

In cache-aside, a commonly chosen sequence is:

1. Authenticate, authorize, and validate update preconditions.
2. Start transaction and mutate data in the source of truth.
3. **Commit successfully**.
4. Invalidate affected entries or emit a reliable invalidation mechanism.
5. Return response per published contract.

### Deleting Cache Before Commit Can Cause Stale Refills

~~~text
Time       | Writer A                              | Reader B
-----------+---------------------------------------+--------------------------
t0         | DB currently has price=120000         |
t1         | BEGIN; UPDATE price=99000             |
t2         | DELETE cache key product:42           |
t3         |                                       | Cache MISS
t4         |                                       | DB uncommitted: reads 120000
t5         |                                       | SET cache=120000
t6         | COMMIT price=99000                    |
t7         |                                       | Another GET reads cache=120000
~~~

**Deleting before commit** opens a window for cache misses to read uncommitted old data. Unless another invalidation runs after commit, the stale value survives until TTL expiration or the next eviction.

### Commit-First Then Delete Is Still Not Race-Free

Another race sequence:

~~~text
Time       | Reader A                              | Writer B
-----------+---------------------------------------+--------------------------
t0         | Cache MISS                            |
t1         | SELECT DB -> price=120000             |
t2         |                                       | UPDATE + COMMIT 99000
t3         |                                       | DELETE cache product:42
t4         | SET cache=120000                      |
t5         | Next request reads cache=120000       |
~~~

At t4, Reader A writes stale data back **after Writer B already evicted**. This is the **stale cache fill** race—not a syntax bug or a failed evict call.

### Race Mitigation Strategies

- **Versioned keys:** switch to key `product:42:v6` after commit; an old read can only populate `product:42:v5`, leaving the new key clean. Callers must obtain the new version from a reliable source.
- **Conditional cache writes/CAS:** write to cache only if the fetched data version is not older than the currently known version/generation.
- **Coordinated invalidation** with in-flight reads: per-key serialization, read/write locks, or fencing tokens when stronger guarantees are required.
- **Bypass cache for post-write reads** to primary/consistent read paths, optionally carrying a session's minimum version.
- **Short TTL as a last-resort safety net**, never treating TTL as proof of strong SLO compliance.
- **Delayed double deletion** can lower race probability yet never proves full elimination; weigh operational debt, latency, and new failure modes.

When **linearizable reads** are required, ordinary cache-aside with asynchronous eviction **cannot guarantee** them. Use coordinated protocols/consistent sources or omit caching on critical decision paths.

## 8. Consistency Bounds Must Be Documented as Contracts

The word "consistent" is often used too vaguely. When evaluating caches, choose a **testable model**.

| Model | What Clients Are Promised | Example |
|---|---|---|
| **Eventual consistency** | Without new updates and while healthy, replicas eventually converge | Recommendations or statistics |
| **Bounded staleness** | Data lags by at most a stated time/version bound under described conditions | "Displayed prices update within 30 seconds under normal conditions" |
| **Read-your-writes** | A caller who succeeded in writing sees at least their own written version on subsequent reads | User editing account profile sees updated data |
| **Monotonic reads** | Within a session, reads never regress to an older version than already observed | Status never reverts to PENDING after showing PAID |
| **Strong/linearizable read** | Reads after a completed write reflect real-time order per source guarantees | Quota/inventory checks in sensitive transactions |

These are **different guarantee levels**, never automatically implied simply by using Redis, a CDN, or a managed database.

### Bounded Staleness Requires Specific Conditions

A claim like "caches update within 30 seconds" is meaningful only when specifying:

- Start timestamp: **after DB commit** or after user receives 200?
- Scope: all tenants, regions, edge POPs, local caches, or just one instance?
- Data: item, lists, search, recommendations, dashboards?
- Conditions: while event bus/CDN operate normally; what happens when purges fail?
- Metric: p95/p99 or **hard bound**; is there alerting on breaches?

A `max-age=30` TTL on one tier **does not guarantee 30-second end-to-end consistency**, because of read replica lag, invalidation queues, stale-while-revalidate, and other cache layers.

### Read-Your-Writes via API

After PATCH, the server can return the new representation with version/ETag:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-42-v6"
Cache-Control: no-store

{"id":42,"price":99000,"version":6}
~~~

Clients can **update UI directly from the committed response**; on subsequent GETs needing read-your-writes, client or server enforces **version >= 6**, primary reads, or guaranteed-fresh cache paths. Returning an ETag alone does not force other caches to serve version 6.

### `asOf` Metadata for Eventual-Consistent Data

~~~json
{
  "data": {"soldToday": 1042},
  "metadata": {
    "asOf": "2026-11-18T10:00:00Z",
    "consistency": "eventual"
  }
}
~~~

`asOf` here indicates when an async projection was updated; it is **not a lag SLA** without monitoring and contracts. Transparency beats falsely claiming every number is real-time.

## 9. TTL, Cache-Control, and Conditions Permitting Stale Serving

In HTTP, **Cache-Control** governs how caches store, reuse, and revalidate representations:

| Directive | Practical Meaning | Warning |
|---|---|---|
| **max-age=N** | Allows serving response as fresh for up to N seconds per response age | Blind to mutations that the cache never witnesses |
| **s-maxage=N** | Dedicated freshness for shared caches where applicable | Does not purge across other CDNs |
| **private** | Response restricted to a single user agent's private cache per HTTP semantics | Never use as an authorization mechanism |
| **no-store** | Must not store request/response within directive scope | Does not delete previously stored copies |
| **no-cache** | May store, must validate before reuse | Misleading name: not "forbid cache" |
| **must-revalidate** | Once stale, must not reuse without successful validation per rules | Does not prevent stale content while response is still fresh |
| **stale-while-revalidate=N** | Allows serving stale during an extended window while revalidating asynchronously per policy | Increases lag before updates are visible |
| **stale-if-error=N** | Allows serving stale during certain errors where eligible | Never use for data requiring immediate accuracy |

**stale-while-revalidate** and **stale-if-error** are specified in **RFC 5861** and supported by CDNs/proxies per configuration. Verify actual behavior of each cache and never assume every HTTP client behaves identically.

### Catalog Example Tolerating Brief Staleness

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120, stale-while-revalidate=30
ETag: "catalog-v17"
Vary: Accept

{"items":[{"id":42,"name":"Sách Java"}]}
~~~

Here browsers and shared caches apply different freshness lifetimes. With `stale-while-revalidate`, **old copies may still be served inside the allowed stale window**. For marketing catalogs that may be fine; for **final checkout prices**, avoid setting this carelessly.

### Private Data

An order history response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"orders":[{"id":913,"status":"PAID"}]}
~~~

Never add `public` just to raise cache hits for user/tenant-scoped resources. Requests with Authorization also trigger dedicated shared-cache rules; even when directives allow shared caching, assess **cache keys, Vary, access permissions, CORS, and sensitive data**.

### Request `Cache-Control: no-cache` Is Not Omnipotent

A client can send **Cache-Control: no-cache** asking caches to revalidate before answering, yet caches must honor it properly, and **the revalidation source might be a stale replica/projection**. For business states requiring strict freshness, implement server-side freshness/version guards instead of relying on client request headers.

## 10. ETag, Conditional GET, and Conditional Write

**ETag** is a representation **validator**. It helps HTTP caches/clients validate stored copies and, used properly, prevents concurrent writes from overwriting each other.

### Conditional GET with If-None-Match

~~~http
GET /api/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-v5"

~~~

If the current representation **still matches the validator**, the server can return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-42-v5"
Cache-Control: private, max-age=30
Vary: Accept

~~~

If updated to v6, the server returns **200 OK** with the new body and ETag. **304 has no message content** and must never be treated as a new data body. Proper conditional GETs save bandwidth, yet take effect **only when revalidation actually happens**; fresh caches serve stored copies without hitting origin.

### Conditional PATCH with If-Match

~~~http
PATCH /api/products/42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
If-Match: "product-42-v5"

{"price":99000}
~~~

If the **target resource's** ETag no longer matches, the server can return **412 Precondition Failed** and **skip executing the guarded update**:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/version-conflict",
  "title": "Precondition Failed",
  "status": 412,
  "detail": "Phiên bản sản phẩm đã thay đổi; hãy đọc lại trước khi cập nhật."
}
~~~

**Distinguish the two roles:**

- **If-None-Match on GET**: checks whether a stored read copy is still valid.
- **If-Match on mutations**: stops a stale-version write from overwriting a newer version.

**ETag/If-Match does not replace invalidation.** An edge cache may still hold v5 within its TTL after the database commits v6; write preconditions guard the DB, they do not automatically purge edge reads.

### Strong vs. Weak Validators

ETags can be strong (`"v6"`) or weak (`W/"v6"`). For **If-Match**, HTTP uses **strong comparison**; never use a weak ETag to enforce a write precondition requiring strong matching. When serving multiple representation variants (JSON/HTML, different languages), generate validators reflecting exact representation semantics; avoid reusing a single **strong ETag** across distinct byte representations.

### Never Use ETag as an Access Key

ETag is representation metadata, **not a credential**. Even if a client sends the exact right If-Match, the server must still authenticate, authorize, and validate business rules on every request.

## 11. Cache Keys: Scope, Query Parameters, and Sensitive Data

Correct invalidation depends on **knowing what data is cached under which key**.

### A Safer Application Cache Key

Example for a tenant-scoped product:

~~~text
product-view:v1:tenant-27:product-42:locale-vi
~~~

Whenever a response depends on the following factors, the key (or partition/cache policy) must reflect them:

- **tenant/user/role/scope** when visible data differs by permission;
- **URI, query filters, sort, pagination/cursor**;
- **language, representation media type, currency, feature flags** when content alters;
- **data version or generation** when using versioned keys.

### Never Use Tokens as Cache Keys

Never write raw bearer tokens/API keys into Redis key names, logs, or metric labels. Use **verified identities, non-sensitive internal identifiers**, and proper partitioning. If content differs by per-user permissions within the same tenant, **tenant ID alone is insufficient**.

### Vary and HTTP Cache Keys

HTTP caches use URI info and **Vary** to pick the right representation. For example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept, Accept-Language
Cache-Control: private, max-age=60

{"name":"Sản phẩm ví dụ"}
~~~

`Vary` helps caches distinguish variants by request headers, yet does not replace evaluating **authorization and cache partitioning**. Never assume an arbitrary shared proxy keys by user simply because requests carry an Authorization header.

### Collection and Filter Query Invalidation

A PATCH can move product 42 from category A to B. If list cache keys look like:

~~~text
products:tenant-27:category-A:page-1
products:tenant-27:category-B:page-1
~~~

not only does the item cache need updating—**both collection queries** are affected. When filter/sort/cursor combinations proliferate, enumerating every key manually is impossible. Use dependency tags, generation counters, or documented TTLs.

## 12. Distributed Invalidation, Events, and Transactional Outbox

With **multiple instances, regions, or independent caches**, an in-memory eviction on one node does nothing on peer nodes. Emit invalidation events instead:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Orders API
    participant DB as Database + Outbox
    participant P as Outbox Relay
    participant B as Broker
    participant W as Cache Invalidator
    participant K as Redis / CDN
    C->>A: PATCH /api/orders/913
    A->>DB: Transaction: update order + insert outbox event
    DB-->>A: Commit
    A-->>C: 200/204 per consistency contract
    P->>DB: Poll unpublished outbox
    P->>B: Publish OrderChanged(id=913,version=8)
    B-->>P: ACK
    P->>DB: Mark outbox delivered
    B->>W: Deliver event (possible duplicates)
    W->>K: Evict keys / bump generation / purge tags
    W-->>B: ACK after safe operation
~~~

**Transactional outbox** records the event inside the business data transaction, closing the "DB committed yet process crashed before publishing" gap. However:

- Relays can emit **duplicates** if the broker received the message before the outbox marked it delivered.
- Invalidation must be **idempotent**: repeated key deletions are generally safe, whereas **overwriting with stale values** is not.
- Events can arrive **out of order**, requiring versions/generations so stale events never downgrade current state.
- Cache/CDN purges can fail or lag; add retries, DLQs, alerts, and **TTL as a fallback** aligned with SLOs.
- Right after the API returns 200, publishing/purging may **still be in flight**. Thus this provides **eventual invalidation**—never advertise it as strong consistency without extra safeguards.

### Versioning Against Late-Arriving Events

Suppose an event:

~~~json
{
  "eventId": "order-913-updated-v8",
  "eventType": "OrderChanged",
  "orderId": "913",
  "tenantId": "tenant-27",
  "version": 8,
  "occurredAt": "2026-11-18T10:30:00Z"
}
~~~

If the invalidator already knows version v9, a late v8 event **must never write v8 into the cache**. With **evict-only**, consider races from concurrent reads refilling the cache, while avoiding writing stale payloads. When bumping generations by event, update **monotonically** (e.g., atomic `max(current, event.version)`), never regressing to a lower value.

### CDN Purging and Edge Consistency

A CDN may support purging by **URL**, **cache tag/surrogate key**, or **prefix** depending on provider. Never assume every CDN supports the same header names or purge propagation times. Assess:

1. Scope of edge locations (POPs) needing purging.
2. Actual p95/p99 purge latency and failure rates.
3. How ACKs and post-purge verification work.
4. Impact on cache hit ratios and origin load during bulk purges.
5. Edge disconnect or policy-based stale-serving behavior.

A CDN entry can stay fresh under `s-maxage` even after Redis was evicted; solutions must span **every relevant tier**.

## 13. Spring Boot 3: Cache-Aside and After-Commit Eviction Example

The example below illustrates **application-level caching** with **Spring Framework 6 / Spring Boot 3**. It does not control browser/CDN caches. Real apps must configure `@EnableCaching`, a CacheManager, and a cache provider (in-memory/Redis/etc.).

### 13.1. Reading Through Cache

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

record ProductView(long id, String name, long price, long version) {}

@Service
class ProductQueryService {
    private final ProductRepository repository;

    ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productViews",
            key = "#tenantId + ':' + #id")
    public ProductView getById(String tenantId, long id) {
        Product product = repository.findByTenantIdAndId(tenantId, id)
                .orElseThrow(() -> new ProductNotFoundException(id));
        return new ProductView(product.id(), product.name(),
                product.price(), product.version());
    }
}
~~~

`ProductRepository`, `Product`, and `ProductNotFoundException` are **application-supplied domain types**; the snippet is not a standalone compilable project.

**Security note:** with `@Cacheable`, on a cache hit the **method body does not run**. Putting permission checks **inside a cached method** allows cache hits to bypass them. Ensure authentication and authorization execute **before reaching the cache**, and include required scope dimensions in the key. Never blindly trust a client-passed `tenantId`.

### 13.2. Mutation Emitting an Event Inside the Transaction

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ProductChanged(String tenantId, long productId, long version) {}

@Service
class ProductMutationService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    ProductMutationService(ProductRepository repository,
                           ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public ProductView changePrice(
            String tenantId, long id, long newPrice) {
        Product product = repository.findByTenantIdAndId(tenantId, id)
                .orElseThrow(() -> new ProductNotFoundException(id));

        // Check permissions, expected version, and valid price at the right layer.
        product.setPrice(newPrice);
        Product saved = repository.save(product);
        // Assumes entity version is already accurately updated here.
        publisher.publishEvent(
                new ProductChanged(tenantId, id, saved.version()));

        return new ProductView(saved.id(), saved.name(),
                saved.price(), saved.version());
    }
}
~~~

This service publishes only an **in-process transaction-bound application event**. `saved.version()` in an ORM may not yet reflect the final DB version before flush/commit; production code must ensure version accuracy (flush, locking, or fetching post-commit version per chosen strategy). Never rely on this assumption for CAS/version keys without verifying.

### 13.3. Invalidation After Commit

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        Cache cache = cacheManager.getCache("productViews");
        if (cache != null) {
            cache.evict(event.tenantId() + ":" + event.productId());
        }
        // Collection/search caches also need dedicated invalidation strategies.
    }
}
~~~

`@TransactionalEventListener(AFTER_COMMIT)` avoids running eviction if the transaction **rolls back**. However:

- In-memory events are **not durable across process crashes** after commit; a failure window exists between DB commit and listener execution.
- Eviction touches only the **cache provider managed by CacheManager**, never purging CDNs/browsers automatically.
- Post-commit eviction **does not eliminate stale-fill races** from GETs that already read old DB state.
- With per-node local caches, only the node running the listener evicts. Use a distributed cache or broadcast.
- If listener/purge fails, add retries/observability and appropriate staleness bounds.

For reliable cross-node invalidation, use **transactional outbox + consumers** or an equivalent durable mechanism. Never treat a standalone annotation as guaranteeing exactly-once delivery or strong consistency.

### 13.4. Why `@CacheEvict` on Write Methods Needs Caution

~~~java
@CacheEvict(cacheNames = "productViews",
            key = "#tenantId + ':' + #id")
@Transactional
public void updateProduct(String tenantId, long id, UpdateCommand command) {
    // mutate repository...
}
~~~

This illustrates **a concept**, not an unconditionally recommended implementation. By default, `@CacheEvict` runs when the method invocation finishes successfully; ordering between **cache advice and transaction advice** depends on configuration. Returning cleanly from a method **does not automatically prove the DB committed before eviction** if advice ordering or transaction boundaries differ. Furthermore, collection/search invalidation is still missing. Verify actual lifecycle order or use after-commit events/transaction-aware caches, plus durable mechanisms when required.

### 13.5. HTTP Responses Are Independent of Spring Cache

A controller may send:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-42-v6"
Cache-Control: private, max-age=30

{"id":42,"price":99000,"version":6}
~~~

That is an **HTTP caching policy** for browsers/proxies. Having `@Cacheable` in a service neither emits `ETag` or `Cache-Control` nor purges CDNs. Both layers must be designed and tested **separately yet consistently**.

## 14. Failed Writes, Retries, and Version Conflicts

### Never Invalidate Based on a Rolled-Back Write

Suppose PATCH updates a product yet the transaction rolls back due to a constraint violation:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/product-conflict",
  "title": "Product Conflict",
  "status": 409,
  "detail": "Cập nhật không thành công vì trạng thái dữ liệu đã thay đổi."
}
~~~

With no data committed, no new version should be broadcast. Even so, **over-evicting** merely causes extra cache misses, while **failing to evict after commit** causes staleness. Choose policies aligned with true transaction semantics.

### Lost Response After Commit

A client sends PATCH, the server commits v6, yet the network drops before the client receives 200. The client must not blindly resend a non-idempotent mutation. Instead:

- Use **If-Match** to guard the intended target version.
- For side-effecting POSTs, use durably stored **Idempotency-Keys** where appropriate.
- Let clients **GET the new state** via a sufficiently fresh read path or result-lookup endpoint.
- Design clear response/retry handling when request outcome is unknown.

### 412 Rejection Is No Reason to Wipe the Whole Cache

A PATCH with `If-Match: "v5"` receives **412** because the resource moved to v6. Correct client behavior is re-reading the representation, resolving the conflict, and deciding whether to write again. Never handle 412s by blindly retrying PATCH forever.

## 15. Practical Scenario: Price Updated Yet Search Page Still Shows Old Price

### Hypothetical Context

An e-commerce API has:

- **GET /api/products/{id}**: app cache 5m TTL and CDN 2m TTL.
- **GET /api/products?category=BOOK**: list cached by filter/sort/limit.
- **GET /api/search?q=java**: results from an asynchronously updated search index.
- **PATCH /api/products/{id}**: admin edits price.
- Checkout checks the **final authoritative price**.

Suppose measurements show **p95 2 seconds**, **p99 8 seconds** for the search index to reflect updates normally; these are illustrative exercise metrics, not technology defaults.

### Proposed Architecture

~~~mermaid
flowchart TD
    A["PATCH product price"] --> DB[("Primary DB: product v6")]
    DB --> OUT["Transactional outbox: ProductPriceChanged(v6)"]
    OUT --> BUS["Durable events"]
    BUS --> I["Invalidate product/item/list cache"]
    BUS --> S["Update search index"]
    I --> R["Distributed cache eviction/version bump"]
    I --> C["CDN purge item + related tags"]
    S --> IDX[("Search index")]
    B["GET product / search"] --> R
    B --> C
    B --> IDX
    CHECKOUT["Checkout"] --> DB
~~~

**Note:** the diagram shows dependencies, not that a single GET passes sequentially through Redis, CDN, and search index. Each endpoint follows its own read path. Checkout still uses **business-verified authoritative prices**, never trusting search-card prices blindly.

### Per-Endpoint Consistency Contract

| Endpoint | Proposed Commitment in Scenario | Mechanism |
|---|---|---|
| PATCH product | 200/204 only after primary commit | Transaction, If-Match, returns new version |
| GET item immediately after PATCH by editor | Read-your-writes if API advertises it | Read primary/bypass cache or version-aware cache |
| GET item for other users | Bounded staleness if verified | Evict + purge + fallback TTL; track p99 |
| GET category list | Eventual/bounded staleness per separate SLO | Tags/generations/TTL, category-scoped invalidation |
| GET search | Eventual consistency, expose `asOf`/lag if needed | Async index updates, lag metrics, reconciliation |
| Checkout | Final price correctness | Read authoritative source inside checkout transaction/flow |

**Never claim** "prices update everywhere instantaneously" just because `ProductPriceChanged` published. Events can lag, CDN purges can stay in flight, and search indexes lag. State exact **scopes and time bounds**.

### Analyzing an Incident

After a successful price update, metrics show:

- Redis item key evicted.
- CDN purge returned a temporary error.
- Search index processed the event 25 seconds late.
- Checkout still charged the correct new price.

The system is **transactionally sound** yet **violated display expectations** if the search SLO is 10 seconds. Remediation includes idempotent purge retries, purge-lag alerts, DLQ/outbox age handling, SLO tuning, and verifying edge copies. Never fix it by pointing every GET straight at the primary DB without assessing load and cost.

## 16. Consistency Testing and Failure Injection Plan

### Test Matrix

| Scenario | Action | What Must Be Proven |
|---|---|---|
| **Successful update** | Warm cache v5, PATCH commits v6, GET | Never serves v5 outside contract; accurate version |
| **Transaction rollback** | Warm v5, PATCH fails, re-read | DB stays v5; no fake v6 broadcast |
| **Evict before commit** | Pause writer pre-commit, GET cache miss | Identifies v5 refill risk; mitigation eliminates or bounds it |
| **Stale fill race** | Reader reads v5, writer commits/evicts, reader SETs v5 | Version/CAS or bounded staleness contract holds |
| **Multiple API nodes** | Warm cache on 2 nodes, write through node A | Node B does not serve stale past bounds |
| **Redis/distributed cache outage** | Block cache for several seconds | Safe fallback, authorization never bypassed |
| **CDN purge error** | Simulate failing purge response | Retry/alert/TTL fallback; measure edge staleness |
| **Outbox relay crash** | Commit DB + outbox, kill relay pre-publish | Event persists, publishes after recovery |
| **Duplicate event** | Deliver `ProductChanged` v6 twice | Eviction/generation handles idempotently |
| **Out-of-order event** | Deliver v7 before v6 | Never restores old data/version |
| **Read replica lag** | Read replica missing v6 after cache miss | Read-your-writes not violated if promised |
| **Conditional GET** | `If-None-Match` v5 after v6 write | Returns v6 representation, no false 304 |
| **Conditional write** | `If-Match` v5 when DB is at v6 | Returns 412, no overwrite |
| **Private response** | Two tenants hit same URI with different rights | Caches never mix data |
| **Vary/representation variant** | Accept JSON and HAL | Validators, cache keys, and invalidation handle each variant |
| **Search projection lag** | Stop search index consumer | Lag metrics/SLOs surface the incident |

### Flow Test with curl

Illustrative example in a **test environment**:

~~~bash
# 1. Read current representation and validator.
curl -i \
  -H 'Authorization: Bearer <test-token>' \
  'https://api.example.test/api/products/42'

# 2. Conditional write using received ETag.
curl -i -X PATCH \
  -H 'Authorization: Bearer <test-token>' \
  -H 'If-Match: "product-42-v5"' \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"price":99000}' \
  'https://api.example.test/api/products/42'

# 3. Revalidate stored v5 copy.
curl -i \
  -H 'Authorization: Bearer <test-token>' \
  -H 'If-None-Match: "product-42-v5"' \
  'https://api.example.test/api/products/42'
~~~

Never test price edits against **production data**. `curl` commands do not simulate full browser/CDN HTTP caches; test across each real layer separately, comparing **ETag, Age, Cache-Control, server/cache hit headers**, and business values.

### Automated Spring Tests

In unit/integration tests:

1. Seed product v5 and read to warm the cache.
2. Execute transactional mutation, asserting after-commit events fire only upon commit.
3. Force a rollback and verify no invalidation publishes as a successful update.
4. Read through the service post-commit and verify version.
5. Run **two threads** with a barrier to reproduce the stale-fill race.
6. Simulate node/cache failures and verify fallback behavior.

**MockMvc tests only the HTTP contract/controller**; it does not simulate global CDNs, replica lag, or outbox relay crashes. Pair with integration tests, gateway tests, and failure injection.

## 17. Monitoring, SLOs, and Runbook for Stale Data

### Useful Metrics

| Metric | Interpretation |
|---|---|
| **Cache hit/miss ratio by endpoint/tier** | Is caching reducing load? |
| **Cache entry age/TTL** | Are served copies validly fresh? |
| **Business version mismatch** | Was v5 read after source reached v6? |
| **Eviction/purge success and latency** | How long does post-commit invalidation take? |
| **Outbox oldest event age** | Are updates stuck unpublished? |
| **Invalidation consumer lag/DLQ** | Which events have not reached caches? |
| **Read replica lag** | Has read-path data caught up to primary? |
| **CDN edge staleness per POP** | Did any edge region miss a purge? |
| **ETag 304/200 rate** | Is revalidation accurate and saving bandwidth? |
| **Origin QPS/DB latency post-purge** | Are cache stampedes overloading the DB? |
| **Read-after-write SLO violations** | Did writers observe their newly committed version? |

**A high cache hit ratio does not mean the API is accurate.** A cache serving stale data forever could boast 100% hits while failing correctness. Track **freshness/version metrics** or run safe sampling checks against authoritative sources.

### Runbook: Users Report Outdated Prices

1. **Identify scope:** product ID, tenant, user, region/POP, edit timestamp, DB version, and client-observed price.
2. **Trace mutation:** did PATCH commit? What were status/version? Any rollbacks, 409/412s, or concurrent overwrites?
3. **Inspect read path:** did response come from browser, CDN, gateway, local cache, Redis, or read replica; check `Age`, `ETag`, cache headers, and traces.
4. **Compare versions:** primary DB at v6 vs. which caches still hold v5; is search index/materialized view lagging?
5. **Check invalidation:** outbox, broker, consumers, CDN purge logs, and retries/DLQs.
6. **Mitigate:** bypass/purge targeted keys/tags, route critical reads to primary, adjust TTLs per plan; never flush all of Redis/CDN without assessing blast radius.
7. **Verify recovery:** read across nodes/regions, tenants/scopes, and client types; confirm price/ETag accuracy and stale window inside SLO.
8. **Prevent recurrence:** add stale-race contract tests, invalidation lag alerts, per-cache ownership, and architectural adjustments.

### Preventing Cache Stampedes After Invalidation

If a very popular product is purged, thousands of requests can **cache miss** simultaneously and hit the DB. Common defenses:

- **Single-flight/request coalescing**: concurrent misses for the same key share one load.
- **Jittered TTLs**: prevent bulk keys from expiring simultaneously.
- **Prewarming** hot keys when justified by measurements.
- **Bounded concurrency** toward databases/downstream services.
- **Conditional stale serving** strictly for business-tolerant data—never for prices, permissions, or finances requiring live accuracy.

The "faster" a purge is without origin protection, the higher the risk of latency spikes and 503s right after purging.

## 18. Practice Exercise and Solution Guide

### Context

A course management REST API has these endpoints:

- **GET /api/courses/{id}**: course details, cached at CDN for 120s and local cache for 60s.
- **GET /api/courses?category=JAVA&sort=popular**: list, cached 90s.
- **GET /api/instructors/{id}/summary**: instructor's total course count, cached 5m.
- **PATCH /api/courses/{id}**: edits title, category, or publication status.
- **POST /api/courses**: creates a new course.

The API runs on **three instances** behind a gateway. Data lives in a primary DB plus a read replica that can lag **3 seconds** under load. An event bus updates a search index, yet no durable cache invalidation exists yet.

### Questions

1. For a PATCH changing `category=JAVA` to `category=CLOUD`, list all item, list, summary, and search caches potentially needing invalidation.
2. Explain why **HTTP cache invalidation of the target URI** is insufficient to update collections and instructor summaries.
3. Draw a **two-thread timeline** proving the stale-fill race even when the writer evicts after commit.
4. Propose a **cache key** for GET item by tenant, locale, and version; explain what data must never enter keys.
5. Define a **read-your-writes** contract for the user who just edited a course; which read path must be used despite replica lag?
6. Design an event/outbox mechanism to invalidate all three instances and the CDN; identify duplicate/out-of-order risks.
7. Write examples of **GET with If-None-Match** and **PATCH with If-Match** with corresponding 304/412 statuses.
8. Propose at least **eight contract/failure tests**, **six metrics**, and a brief runbook when list pages still display the old category.

### Solution Guide

**Q1–Q2:** Consider **GET item**, **JAVA category lists**, **CLOUD category lists**, the instructor's summary if counts/stats changed, and search results or projections holding old data. An HTTP cache observing PATCH is only obligated to invalidate the **target item URI**; it has no knowledge of dependencies across list/summary pages.

**Q3:** Reader fetches old DB value at t1, writer commits new value and evicts at t2, reader writes old value into cache at t3. Requires versioned keys/CAS, fill coordination, or measurable bounded staleness.

**Q4:** Example: `course-view:tenant-27:course-42:locale-vi:v8`. Never put raw bearer tokens or secrets into keys; account for differing permissions within the same tenant when scopes vary.

**Q5:** After PATCH commits v8, the editor's subsequent GET must receive a version **no older than v8** if read-your-writes was promised. Use **primary reads** or a version-aware path; 3-second replica lag must not break that commitment.

**Q6:** Transaction writes the course plus an outbox event carrying `courseId, tenantId, version, changedFields`; relay publishes, idempotent consumers evict Redis/local/bump generation and purge CDN URLs/tags. Add retries, DLQ, and TTL fallback. Stale events must never overwrite newer keys with stale data.

**Q7:** GET sends `If-None-Match: "course-42-v8"` → 304 if current representation matches v8, else 200 with new body/ETag. PATCH sends `If-Match: "course-42-v7"` when source is at v8 → 412, no update.

**Q8:** Tests: commit/rollback, stale-fill race, multi-node, CDN purge failure, replica lag, duplicate/out-of-order events, tenant data isolation, list dependency, ETag/304/412, stampede. Metrics: purge latency, stale version mismatch, outbox lag, cache hit/miss, CDN edge age, replica lag, DB QPS, and read-after-write SLOs.

### Self-Assessment Rubric

| Competency | Points | Mastery Indicators |
|---|---:|---|
| HTTP invalidation and Cache-Control | 25 | Understands target URIs, cache tiers, and freshness |
| Transactions and race conditions | 25 | Draws both timelines accurately and picks consistency-aligned mitigations |
| Consistency contracts and ETags | 20 | Distinguishes read-your-writes, replica lag, If-Match/If-None-Match |
| Distributed systems and security | 15 | Outbox, multi-node, scope/tenant, CDN purge |
| Testing, SLOs, and operations | 15 | Covers failure tests, metrics, runbooks, and cost/risk trade-offs |

## 19. Production Readiness Checklist for Caching Strategies

- [ ] Every endpoint specifies **whether it caches**, cache tier, key, TTL, and owner.
- [ ] Explicit **source of truth** and consistency model defined: eventual, bounded stale, read-your-writes, or stronger.
- [ ] No misconception that **Cache-Control max-age** keeps data accurate after writes.
- [ ] Understands RFC 9111 rules on **HTTP cache invalidation for unsafe methods** and their target-URI/observer limits.
- [ ] Maintains a **mutation → affected representations** map covering items, collections, search, summaries, and variants.
- [ ] Invalidation never runs pre-commit in ways increasing stale-fill risk; rollbacks are never broadcast as updates.
- [ ] Evaluated GET stale-fill races **after eviction**, using versions/CAS or accepted SLO bounds.
- [ ] Multi-node deployments have **shared caches or reliable invalidation broadcasts**, never evicting one node's local cache alone.
- [ ] If using outbox/events, handles duplicates, out-of-order delivery, consumer lag, retries/DLQ, and TTL fallback.
- [ ] CDN purges/tags/versions align with provider capabilities, with measured propagation times and edge verification.
- [ ] Tenant/user/role data is partitioned; credentials never used as cache keys; shared-cache leakage prevented.
- [ ] ETags match representation variants; read **If-None-Match** and write **If-Match** are never confused.
- [ ] Cache-Control `no-store`, `no-cache`, `private`, `s-maxage`, and `stale-while-revalidate` semantics accurately applied.
- [ ] Tested commit/rollback, stale-fill race, multi-node, replica lag, CDN purge error, 304/412, and uncertain side effects.
- [ ] Metrics monitor **actual staleness** alongside hit ratio, alerts, runbooks, and post-purge origin protection.
- [ ] Never uses eventual-consistent cache copies for financial, permission, or inventory decisions requiring strong results.

**Key takeaway:** **Post-write cache invalidation** is not a single `DEL` command. It is a **multi-tier consistency contract**: knowing which representations depend on a mutation, coordinating with commits, preventing races, propagating invalidations reliably, picking TTLs/ETags, and testing staleness bounds. A good API is not merely fast on cache hits—it **never misleads clients about data freshness and correctness**.

### Foundational References

- **RFC 9110 — HTTP Semantics:** safe/unsafe methods, validators, ETag, If-Match, If-None-Match, 304, and 412.
- **RFC 9111 — HTTP Caching:** freshness, Cache-Control, Vary, and invalidating stored responses after unsafe requests.
- **RFC 5861 — HTTP Cache-Control Extensions for Stale Content:** stale-while-revalidate and stale-if-error.
- **Spring Framework Reference — Caching Abstraction:** CacheManager, @Cacheable, @CacheEvict, and limits of cache advice.
- **Spring Framework Reference — Transaction-bound Events:** @TransactionalEventListener and TransactionPhase.AFTER_COMMIT.
- **OpenAPI Specification 3.1:** documenting headers/response schemas and GET/PATCH contracts.
