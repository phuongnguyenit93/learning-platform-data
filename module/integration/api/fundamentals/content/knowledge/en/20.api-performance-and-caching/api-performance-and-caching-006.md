# Distinguishing Client, Proxy, CDN, and Service Caching

## 1. Why Must You Know Where Data Is Cached?

In `INTEGRATION_API_FUNDAMENTALS`, an API is treated as a **communication contract between systems**, spanning request–response, exchanged data, and HTTP through errors, security, reliability, performance, and compatibility. A `GET` response can pass through several components before reaching the calling app. Each component may store a copy of the data and return that copy on subsequent requests.

Suppose a browser calls:

~~~http
GET /v1/products/BOOK-42 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

The response may be served from:

- **Client cache**: browser or mobile app memory/disk.
- **Proxy cache**: an intermediate HTTP proxy, either an organization's forward proxy or a provider's reverse proxy / API gateway.
- **CDN cache**: edge servers at points of presence close to users.
- **Service cache**: in-process memory, Redis, or a query cache layer behind the API.
- **Origin/data store**: the business service and database when no cache holds a usable entry.

~~~mermaid
flowchart LR
    U["App / browser"] --> C["Client cache"]
    C --> P["Intermediate proxy<br/>if any"]
    P --> E["CDN edge cache"]
    E --> R["Reverse proxy / Gateway"]
    R --> S["API Service<br/>L1/L2 cache"]
    S --> D["Database / authoritative source"]
~~~

This is a **conceptual diagram**, not a mandatory path for every request. A deployment might have no forward proxy, use a CDN as its reverse proxy, or have multiple internal cache tiers. On a cache hit, a request **never reaches layers behind the hit**.

Two calls to the same URI can return different data if:

- Browser cache expired while the CDN still holds an older copy.
- The CDN was purged yet the client still holds a fresh response.
- The reverse proxy caches by `Accept-Language` while the service caches by ID alone.
- Two CDN regions hold copies refreshed at different times.
- The service invalidated Redis while one replica still keeps a stale in-memory copy.

**Core principle:** Never evaluate "does the API have caching?" as a single setting. You must know **where caches sit, who manages them, what makes up the lookup key, who may share entries, how long entries stay valid, and how data changes propagate to each layer**.

### Learning Objectives

After this lesson, you can:

1. Distinguish the roles and trust boundaries of **client caches, forward/reverse proxies, CDN caches, and service caches**.
2. Explain **cache hit, miss, freshness, revalidation, staleness, invalidation**, and cache keys.
3. Correctly use HTTP headers including `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, and `Age`.
4. Design caching for **public data, personal data, multi-tenant data**, and **frequently changing data**.
5. Distinguish **HTTP caches** from **application caches** deep inside services, even when both use Redis.
6. Choose strategies for TTLs, purges, cache-busting, revalidation, and cache-stampede protection.
7. Write API contracts and tests preventing **data leaks, mismatched variants, or consumer confusion over freshness**.

## 2. Six Foundational Concepts Before Comparing Layers

| Concept | Meaning | Example |
| --- | --- | --- |
| **Cache entry** | Stored copy of a response or computed value | JSON representation of `BOOK-42` |
| **Cache key** | Identifier used to look up an entry | Method + URI + defined variant factors |
| **Cache hit** | Cache layer finds a matching entry usable under policy | CDN returns product without calling origin |
| **Cache miss** | No matching entry exists, or entry cannot be used and must be fetched/verified | CDN calls reverse proxy/origin |
| **Freshness** | Entry remains usable without revalidating per cache rules | `max-age=60` and response age is under 60 seconds |
| **Invalidation** | Mechanism rendering an entry no longer usable as valid | Purging CDN after price change, deleting Redis key |

### 2.1. "Cache Hit" Does Not Mean "Guaranteed Latest Data"

An entry can be **fresh under HTTP policy** even though origin data changed 2 seconds ago. The cache can still serve the older copy if the designer permitted reuse within `max-age`.

Conversely, a **stale** entry is not necessarily useless: the cache can **revalidate** via ETag/Last-Modified or apply a policy allowing bounded stale responses.

**Acceptable freshness is a contract decision.** Never infer from "cache hit" that state is instantaneously synchronized.

### 2.2. Cacheability Differs from Freshness

A response can be **storable** yet **require revalidation before reuse**:

~~~http
Cache-Control: private, no-cache
ETag: "profile-v8"
~~~

Here `no-cache` **does not mean "do not store."** It requires caches not to reuse the stored response for subsequent requests without successful origin revalidation under applicable rules.

To **forbid storing the response** in directive-compliant HTTP caches, use:

~~~http
Cache-Control: no-store
~~~

Separate **storing**, **reusing while fresh**, and **reusing after revalidation**.

### 2.3. Cache Correctness Precedes Performance

Caching improves performance only when serving the right representation to the right caller. A fast response that has:

- the wrong tenant,
- the wrong currency,
- the wrong scope,
- an outdated critical resource state,
- or revoked access rights

is a **contract/security failure**, not a performance win.

### 2.4. Different Caches Store Different "Units"

HTTP caches typically store **response representations along with HTTP metadata**.

Service caches can store:

- A database entity.
- A query result.
- Decoded business configuration.
- Data aggregated across multiple systems.
- A short-lived authorization decision per policy.

Therefore, never assume `Cache-Control: max-age=60` on an HTTP response automatically sets a 60-second TTL on an object in Redis.

## 3. Comparing the Four Main Cache Locations

| Criterion | **Client** | **Proxy** | **CDN** | **Service** |
| --- | --- | --- | --- | --- |
| Location | On caller's device or runtime | Network intermediary near caller or origin | Distributed edge server network | Inside or beside business-logic service |
| Who it serves | One client/profile/app within storage boundaries | Multiple callers or services, per config | Many users across one or more POPs | Requests handled by the service |
| Stored data | HTTP responses; app may cache objects | HTTP responses | Typically HTTP responses/objects/files | Objects, queries, computed values, occasionally HTTP responses |
| Standard mechanism | HTTP caching and app logic | HTTP cache if proxy enables caching | HTTP caching + vendor/CDN rules | Usually custom app logic, TTLs, and invalidation |
| Managed by | User, browser, or app developer | Proxy operator | CDN config owner and vendor | Service dev/ops team |
| Distribution | Per device/profile/app instance | Per proxy cluster | Per POP/region/shield | Per process/node/Redis cluster |
| Primary security risk | Leaking across users/profiles on device | Improperly sharing private data | Leaking data across cookies/tenants/auth | Cache keys/auth per tenant/principal, invalidation |
| Invalidation | Expiry, revalidation, client-side clear | Proxy purge or expiration | URL/tag purge, versioned URLs; propagation may lag | Delete/update keys, versions/events, TTLs |
| Typical savings | Caller network round trips | Calls from proxy to upstream | Cross-region / origin traffic | DB queries, compute, and downstream calls |

**CDNs are not an unrelated caching species under HTTP principles:** most operate as **distributed reverse proxy caches**. Separating CDNs into their own column helps because CDNs feature **edge POPs, global purges, shields, and vendor-specific policies**.

## 4. Client Cache: Closest to Users, Not Fully Controlled by Origin

### 4.1. Browser HTTP Cache

Browsers can store GET responses in memory/disk caches per HTTP semantics and browser policies. While fresh, subsequent calls can be served **without issuing a new network request**.

~~~mermaid
sequenceDiagram
    participant U as Browser App
    participant C as Browser HTTP Cache
    participant N as Network / Origin
    U->>C: GET /products/BOOK-42
    C->>N: Cache miss -> GET
    N-->>C: 200 + Cache-Control:max-age=60
    C-->>U: JSON BOOK-42
    U->>C: GET same representation 10s later
    C-->>U: Fresh cache hit, no network needed
~~~

This example assumes the browser is permitted to store the response and nothing forces revalidation. Real behavior also depends on headers, cache partitioning, request modes, navigation types, and browser specifics.

### 4.2. Private Cache Does Not Mean Encrypted Data

`Cache-Control: private` lets **private caches** store and reuse a response per remaining rules while barring **shared caches** from storing it.

It **does not encrypt data on disk**, password-protect copies, or guarantee deletion when the user logs out.

For sensitive personal records, consider:

~~~http
Cache-Control: no-store
~~~

paired with application-level controls: do not persist objects in localStorage, IndexedDB, files, or memory caches longer than necessary.

### 4.3. HTTP Cache Differs from Application-Side Caching

A mobile app can simultaneously contain:

1. Networking library **HTTP response cache**.
2. Data-fetching/query library **in-memory state cache**.
3. App-managed **offline database**.
4. Web app **Service Worker Cache API**.

Layers 2–4 **do not automatically obey `Cache-Control`**. Storing a `no-store` HTTP response body into IndexedDB via app code is application behavior, not an HTTP cache hit—audit it separately.

### 4.4. Strengths and Limitations

Pros:

- Cuts round trips and perceived latency; can support offline experiences when intentionally designed.
- Saves mobile data and device battery.
- Smooths UI transitions across pages.

Limitations:

- Origin cannot **directly purge every browser cache** simply by flushing Redis or purging the CDN.
- Clients can hold fresh copies after origin mutates.
- On shared devices, apps must manage **logout, account switching, multi-profiles, and private data**.
- SPA state caches can retain stale data even when HTTP caching is disabled.

**When genuinely fresh data is mandatory**, clients must apply explicit revalidation/refresh flows and APIs must expose authoritative state checks rather than treating device caches as ground truth.

## 5. Proxy Cache: Forward Proxy vs. Reverse Proxy

"Proxy" denotes an intermediary **sitting between caller and server**; not all proxies cache.

### 5.1. Forward Proxy: Represents the Caller Side

A forward proxy typically sits in an organization's network or egress environment, serving multiple clients accessing the internet:

~~~text
Client A ----\
              Forward Proxy ---- Internet ---- Origin API
Client B ----/
~~~

If configured for HTTP caching, it may share permitted responses across clients. However:

- Over **standard HTTPS**, if the proxy only creates a TLS tunnel, it **cannot see plaintext HTTP responses to cache representations**.
- If an organization performs TLS interception, that is a **distinct trust boundary and security policy**, not a universal property of proxies.
- Caching private or authenticated responses must follow shared-cache rules; sharing a network never justifies sharing private data.

### 5.2. Reverse Proxy: Represents the Origin Side

A reverse proxy sits in front of API servers:

~~~text
Client A ----\
              Reverse Proxy / Gateway ---- API Service
Client B ----/
~~~

A reverse proxy can handle:

- TLS termination.
- Routing and load balancing.
- Authentication or rate limiting.
- Header rewriting.
- **HTTP response caching if configured**.

Never assume **an API gateway caches** just because it is a reverse proxy. A gateway may purely forward requests and responses.

### 5.3. Proxy Trust Boundaries

When a reverse proxy terminates TLS and sees `Authorization` headers, it must:

- Never share personal responses as public content.
- Include all representation-determining inputs in cache keys.
- Never let cache hits **skip required authorization** when representations depend on permissions.
- Apply `Vary`, `Cache-Control`, and custom rules consistently.
- Never write raw tokens or cookies into cache logs.

If a reverse proxy keys solely by URI while the origin varies bodies by tenant, **that cache key is inadequate**.

### 5.4. Where Proxy Caches Sit in the Chain

A system might stack:

~~~text
Browser -> CDN -> Gateway/Reverse Proxy -> API Service
~~~

CDN and reverse proxy can **both cache the same URL**, holding different TTLs and entry states. Purging one layer **does not automatically purge** the other.

## 6. CDN Cache: Distributed Reverse Proxy Near Users

A **Content Delivery Network (CDN)** places POPs (Points of Presence) near users to lower latency and offload origin servers.

~~~mermaid
flowchart TD
    A["User in Hanoi"] --> B["CDN POP near Hanoi"]
    C["User in Singapore"] --> D["CDN POP near Singapore"]
    B --> E["CDN shield / regional cache<br/>if configured"]
    D --> E
    E --> F["Origin Reverse Proxy"]
    F --> G["API Service"]
~~~

Not every CDN uses a shield tier or single routing path. Request routing, regions, tiered caching, and purges depend on deployment configuration.

### 6.1. What Content Fits a CDN Best?

- Images, CSS, JavaScript, and static assets with versioned URLs.
- Public product catalogs, published articles, rarely changing data.
- **Publicly shareable** API responses once cache keys and freshness are verified.
- Regional or localized content when variants are cleanly defined.

CDNs do not automatically fit:

- Personal account balances.
- Login sessions, tokens, sensitive health/financial records.
- Responses varying per user or tenant permissions without proven key partitioning.
- Business outcomes needing strict read-after-write consistency.

### 6.2. One POP Hit Does Not Mean All POPs Agree

Suppose SKU `BOOK-42` changes price:

~~~text
Origin:         price = 120000
CDN POP A:      price = 100000  (entry still fresh)
CDN POP B:      price = 120000  (just missed/fetched)
Client browser: price = 100000  (local cache)
~~~

Copies across CDN edges and browsers can **differ at the same moment**. Even when operators trigger a CDN purge, propagation across edges can **arrive asynchronously**, and client caches obey their own policies.

### 6.3. CDN Cache Keys and Variants

A CDN might construct cache keys from:

~~~text
scheme + host + path + normalized query + selected headers
~~~

Exact components depend on provider and rules. Never:

- Drop data-affecting query parameters like `currency=VND` or `region=VN`.
- Merge distinct hosts/tenants if representations must stay isolated.
- Misuse cookies or `Authorization` inside shared keys.
- Let untrusted caller headers dictate internal cache keys arbitrarily.

**CDNs can key on cookies/headers, yet over-varying destroys hit rates and risks mis-partitioning.** Prefer stable, well-scoped public representations.

### 6.4. CDN TTLs Can Differ from Browser TTLs

Example:

~~~http
Cache-Control: public, max-age=30, s-maxage=300
ETag: "catalog-book-42-v8"
~~~

Per HTTP caching semantics, `max-age=30` guides freshness for caches generally, while `s-maxage=300` applies to **shared caches**, overriding `max-age` there. Here, browsers keep entries fresh for 30 seconds, while shared CDN caches keep them fresh for 300 seconds if other rules allow.

Never assume **every CDN definitely caches for 300 seconds**: edge configs, cache keys, response status, cookies, origin overrides, and provider limits all determine actual storage.

## 7. Service Cache: Optimizing Data and Computation Inside the API

**Service caches** sit under application control and are usually not standalone HTTP caches. They store **computed values, entities, query results, or DTOs** to save database and downstream calls.

~~~mermaid
flowchart TD
    A["API Handler"] --> B{"In-process L1 hit?"}
    B -- "Yes" --> C["Use cached object"]
    B -- "No" --> D{"Redis L2 hit?"}
    D -- "Yes" --> E["Populate L1 and use object"]
    D -- "No" --> F["Query database / downstream"]
    F --> G["Cache per policy"]
    G --> C
    E --> C
    C --> H["Apply authz/representation logic"]
    H --> I["HTTP response"]
~~~

This diagram illustrates L1/L2 coordination. Where **authorization** runs depends on semantics and stored data: many systems must **authenticate/authorize before even touching the cache**, or partition keys by permissions. Never assume post-cache authz is automatically safe.

### 7.1. L1 In-Process

Cached inside a service instance's process memory:

- Fast, zero network hops.
- Each instance can hold different values.
- Lost on restarts/deploys.
- Cluster-wide invalidation needs broadcasts/versioning/TTLs.
- Can serve **stale data after another instance writes**.

Good fit: rarely changing province/city code tables or environment-scoped reference configs.

### 7.2. L2 Distributed

Caches like Redis/Memcached shared across service instances:

- Cuts duplicate database fetches across instances.
- Offers TTLs and atomic operations depending on backend.
- Becomes a dependency itself with latency, outages, and capacity bounds.
- Demands deliberate key design, serializers, versioning, quotas, and eviction handling.
- Multi-region caches still face cross-region consistency issues.

**A shared Redis does not automatically isolate tenants**: a key `product:BOOK-42` may miss tenant, locale, or visibility; keys must mirror data semantics, not just Redis naming conventions.

### 7.3. Application Data Differs from HTTP Responses

Suppose origin uses Redis:

~~~text
Redis key:
  catalog:tenant-81:product:BOOK-42:locale-vi:version-v8

Cached value:
  { sku: "BOOK-42", title: "...", basePrice: 120000 }

Redis TTL: 120 seconds
~~~

The API then constructs an HTTP response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=20, s-maxage=60

{"sku":"BOOK-42","title":"...","price":120000}
~~~

The 120-second **Redis** TTL and the 20/60-second HTTP freshness **are separate policies**. They can be coordinated around overall freshness budgets, yet **HTTP headers never delete Redis keys**.

### 7.4. Cache Raw Entities or Final Responses?

Two key choices:

| What to Cache | Pros | Risks |
| --- | --- | --- |
| Raw entities/queries | Reusable across endpoints, applies authz/formatting afterward | Can hold stale entities; must control queries/filters |
| Final API representation | Very fast return, skips serialization/computation | Easy to mix users/tenants/locales; rigid across schema/header changes |

If an admin representation includes privileged fields, caching the final response by generic URL **without per-caller authorization** leaks data. Caching neutral entities and **computing an authorized projection per caller** is usually safer, though field-level security must still be verified.

## 8. "Who May Share This Entry?" Is the First Security Question

### 8.1. Shared Cache vs. Private Cache

Under HTTP caching:

- **Private caches** belong to a single user/client context within cache-enforced boundaries.
- **Shared caches** can serve multiple users/callers.

CDNs, forward proxies, and shared reverse proxies are **shared** when caching is active. Standard browser caches are **private** within browser-defined profile/site partitions.

An in-process service cache can serve many requests and tenants inside one process—**"service cache" does not mean private**.

### 8.2. Never Cache Personal Responses as Public Data

Wrong:

~~~http
GET /v1/me/profile HTTP/1.1
Authorization: Bearer <redacted>

HTTP/1.1 200 OK
Cache-Control: public, max-age=600
Content-Type: application/json

{"userId":"USER-81","email":"private@example.com"}
~~~

If a shared cache stores this and serves it to another caller due to miskeying/scoping, it is a **data breach**.

Safer direction for sensitive personal info:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"userId":"USER-81","email":"private@example.com"}
~~~

`no-store` directs compliant HTTP caches, yet servers must still guard **application logs, traces, browser app state, local storage, and backups**. It does not erase custom client copies.

### 8.3. `private` Does Not Mean "Uncacheable"

~~~http
Cache-Control: private, max-age=60
~~~

This allows **private caches** to reuse the representation within the window while barring shared caches per semantics. Use it only when device retention is acceptable and logout/account-switching cleanup is handled.

### 8.4. Authenticated Responses and Shared Caches

In HTTP caching, shared caches face special restrictions on requests carrying `Authorization`. They cannot reuse stored responses for such requests unless explicit directives allow it under standard rules (e.g., `public`, `s-maxage`, or `must-revalidate` in defined contexts).

**Never slap `public` onto a private endpoint just to "enable CDN caching."** Emit `public` only when the representation is genuinely shareable across all callers covered by the cache key and policy.

### 8.5. `Set-Cookie` Is Not an Automatic Cache Shield

A response with `Set-Cookie` **is not guaranteed to be barred from storage by every HTTP cache**. Use explicit cache policies for personal data instead of relying on cookie presence.

~~~http
HTTP/1.1 200 OK
Set-Cookie: session=...; HttpOnly; Secure
Cache-Control: no-store
~~~

Here `session=...` is merely illustrative; never copy real cookies into logs or docs.

## 9. Cache Keys: Same URL Does Not Guarantee Same Representation

### 9.1. What HTTP Cache Keys Depend On

HTTP caches usually distinguish **request method** and **target URI**, plus **secondary cache keys** driven by `Vary`. Custom CDN/proxy rules can normalize queries, pick headers, or add partitions.

Example:

~~~http
GET /v1/catalog?category=books&currency=VND HTTP/1.1
Host: api.example.com
Accept-Language: vi-VN
~~~

versus:

~~~http
GET /v1/catalog?category=books&currency=USD HTTP/1.1
Host: api.example.com
Accept-Language: en-US
~~~

Never return the same prices/currencies just because the `/v1/catalog` path matches.

### 9.2. `Vary` Declares Which Request Headers Affect the Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
Vary: Accept-Language

{"title":"Sách lập trình"}
~~~

In HTTP, `Vary: Accept-Language` instructs caches to inspect that header when selecting stored entries. An English request must not receive the Vietnamese body cached for `vi-VN`.

Note: `Vary` covers **request headers**, not **query parameters** in the URI. When `currency` sits in the query, cache keys must retain it per URI/normalization rules.

### 9.3. Do Not Treat `Vary: Authorization` as a Cure-All

Varying by `Authorization` explodes variant counts, creates operational/leakage risk, and does not replace shared-cache restrictions or resource authorization.

For private data, usually **disallow CDN/shared caching** rather than caching every bearer token as a public variant. Intentional per-user edge caching requires proven identity binding, permission/version-aware invalidation, and rigorous testing.

### 9.4. Headers, Queries, Tenants, and Users

| Factor | Can Affect Representation? | How to Handle |
| --- | --- | --- |
| `Host` / scheme | Yes | Never mix distinct origins or virtual hosts |
| `category`, `currency` queries | Yes | Never strip from cache key if output changes |
| `Accept-Language` | Yes | Use `Vary` when response varies by language |
| `Accept-Encoding` | Yes | Caches manage encoding variants per appropriate rules |
| Tenant ID | Very likely | Bind tenant from trusted auth source; never trust unverified client input |
| Caller role/scope | Possibly | Avoid shared-caching permissioned projections without verified partitioning |
| Feature flag / experiment | Possibly | Vary/version explicitly or skip shared cache if hard to manage |
| `Authorization` / session | Very likely | Prefer `private`/`no-store` for personal responses |
| API version | Yes | Never mix entries across versions/schemas |

### 9.5. Faulty Canonicalization Causes Cache Poisoning

Suppose origin distinguishes:

~~~text
/v1/catalog?currency=VND
/v1/catalog?currency=USD
~~~

yet the CDN cache key is configured to **strip all query parameters**. The first USD request populates the shared entry, and subsequent VND callers receive USD prices.

Worse, if origin reads a tenant header or auth context to choose a body yet the CDN drops it from the key, one caller can cause **a private response** to be served to others.

Never alter query inclusion, normalization, or `Vary` rules merely to boost hit rates without proving merged requests **truly share identical permitted representations**.

## 10. HTTP `Cache-Control`: Commonly Confused Directives

| Directive | Key Meaning | Common Mistake |
| --- | --- | --- |
| `no-store` | HTTP caches must not store request/response per constraint | Thinking it clears copies in Redis or local DBs |
| `no-cache` | May store, yet must revalidate before reuse | Assuming it means "do not store" |
| `private` | For private caches only; shared caches must not store | Thinking it means encrypted or uncached |
| `public` | Allows shared caching in eligible cases | Putting it on personal profiles to raise hit rate |
| `max-age=N` | Freshness lifetime in seconds per cache semantics | Assuming the server invalidates everywhere after N seconds |
| `s-maxage=N` | Freshness lifetime for shared caches, overriding `max-age` there | Thinking browsers must use this value |
| `must-revalidate` | Once stale, caches must revalidate per rules before reuse | Thinking data auto-refreshes whenever origin changes |
| `immutable` | While fresh, representation is expected not to change; skips revalidation | Using on mutable URI content |
| `stale-while-revalidate=N` | Allows serving stale within N seconds while revalidating, if supported | Assuming all browsers/CDNs behave identically |
| `stale-if-error=N` | Allows serving stale within N seconds on eligible errors | Allowing stale data for transactions requiring strict freshness |

`stale-while-revalidate` and `stale-if-error` are standardized extensions in the HTTP caching ecosystem, yet **actual support and interactions with other directives must be verified per cache implementation**.

### 10.1. Public Content Example Allowing Bounded Staleness

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120, stale-while-revalidate=30
ETag: "catalog-v18"
Vary: Accept-Language

{"category":"books","items":[{"sku":"BOOK-42"}]}
~~~

The contract lets browsers treat entries as fresh for 30 seconds and shared caches for 120 seconds; supporting caches can serve stale within the published window while revalidating.

Never conclude **every request sees data at most 120 seconds old**: transit time, `Age`, stacked caches, custom rules, errors, and revalidation all contribute. To bound total staleness, calculate and test **the entire chain**.

### 10.2. Sensitive Account Data Example

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"accountId":"ACC-81","availableBalanceMinor":125000}
~~~

Here the priority is **preventing HTTP caches from storing the response**. The service must still check internal caches if any exist, ensuring Redis never serves stale balances beyond business consistency guarantees.

### 10.3. `Expires` and `Age`

Legacy responses may use `Expires` to specify when freshness ends. When `Cache-Control: max-age` applies, it takes precedence per HTTP semantics; never add the two durations together as separate windows.

`Age` in an HTTP response reports the **estimated response age** across the cache chain per standard rules. For example:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Age: 45
~~~

Downstream caches interpret the response as already ~45 seconds old—not "fresh for another 120 seconds from arrival."

**Never reset `Age` to 0 at proxy hops** to make old data appear brand new. Across multi-hop proxies/CDNs, `Age` and freshness must adhere to HTTP semantics.

## 11. Revalidation: Using ETag Instead of Redownloading Full Representations

**Revalidation** lets an HTTP cache ask the origin whether a stored entry remains valid. It differs from a **full cache miss** because the cache already holds the older body and metadata/validators.

### 11.1. ETag Is a Representation Validator

Origin can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30
ETag: "product-BOOK-42-v8"

{"sku":"BOOK-42","title":"API Fundamentals","priceMinor":120000}
~~~

Once stale, the cache sends a conditional request:

~~~http
GET /v1/products/BOOK-42 HTTP/1.1
Host: api.example.com
If-None-Match: "product-BOOK-42-v8"
~~~

If the current representation still matches per conditional rules:

~~~http
HTTP/1.1 304 Not Modified
Cache-Control: public, max-age=30
ETag: "product-BOOK-42-v8"
~~~

**`304` carries no response body** for the representation. The cache updates metadata on its stored entry and can then serve the cached body to the caller. Distinguish:

- Direct clients sending conditional GETs can **receive `304`**.
- Proxy caches revalidating upstream may then serve callers **`200` with the cached body**, depending on request and implementation.

Never treat `304` as a new empty JSON response.

### 11.2. Strong and Weak ETags

Strong validator example:

~~~http
ETag: "product-v8-bytes-a1"
~~~

Weak validator example:

~~~http
ETag: W/"product-v8"
~~~

Weak ETags express semantic equivalence for some caching purposes without guaranteeing byte-for-byte identity. On GET `If-None-Match`, HTTP uses **weak comparison**; on `If-Match` for optimistic concurrency, HTTP requires **strong comparison**.

**Never pass a weak ETag to `If-Match` expecting concurrent-update protection.** Cache validation and concurrency preconditions are distinct use cases even though both use `ETag`.

### 11.3. `Last-Modified` and `If-Modified-Since`

Without an ETag, APIs can provide:

~~~http
HTTP/1.1 200 OK
Last-Modified: Fri, 27 Nov 2026 08:00:00 GMT
Cache-Control: public, max-age=30
~~~

Clients/caches send:

~~~http
If-Modified-Since: Fri, 27 Nov 2026 08:00:00 GMT
~~~

Timestamps have coarser resolution (seconds) and clock/concurrency risks compared to ETags in fast-changing systems. When `If-None-Match` is present, it takes precedence over `If-Modified-Since` per conditional request rules.

### 11.4. `304` Saves Bandwidth, Not All Upstream Cost

If a CDN calls origin for a `304`, the response is smaller than a full `200` body yet still incurs:

- A network round trip.
- HTTP request handling at the server.
- Possibly a DB read/lookup to determine the current validator.

Separate **fresh cache hits avoiding origin** from **304 revalidations hitting origin**. Both help, yet save different resources.

## 12. Representation-Aware Cache Keys and Data Variants

A cached entry may be reused only when a new request asks for **the exact same storable representation**.

### 12.1. Bilingual Catalog Example

~~~http
GET /v1/catalog/BOOK-42 HTTP/1.1
Accept-Language: vi-VN

HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Vary: Accept-Language

{"sku":"BOOK-42","title":"Sách nền tảng API"}
~~~

English response:

~~~http
GET /v1/catalog/BOOK-42 HTTP/1.1
Accept-Language: en-US

HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Vary: Accept-Language

{"sku":"BOOK-42","title":"API Fundamentals Book"}
~~~

An HTTP cache honoring `Vary` must not serve the Vietnamese entry to a mismatched `Accept-Language` request.

### 12.2. Language Can Be Selected via Query or Path

Alternative design:

~~~http
GET /v1/catalog/BOOK-42?locale=vi-VN HTTP/1.1
~~~

When `locale` sits in the URI, it is part of the target URI/cache key; `Vary: Accept-Language` is unnecessary if the response does not actually depend on that header.

**Minimizing unnecessary variants** raises hit rates and simplifies keys. You can normalize locales onto a small canonical set rather than varying on arbitrary browser header strings—while preserving business meaning.

### 12.3. Currency and Prices Can Be Context-Sensitive

`currency=VND` and `currency=USD` differ in more than formatting. Pricing can depend on:

- Regional policy.
- Taxes and fees.
- Customer tier.
- Contract rates or private discounts.
- Quote timestamp.

If discounted prices depend on the account, never push personalized responses into public caches merely because the SKU is public. Split:

- **Public catalog** with descriptions and list prices, cached on CDN.
- **Personalized quotes** per caller/tenant, excluded from shared caches unless proven safe.

### 12.4. API Version and Schema

If `/v1/products/BOOK-42` and `/v2/products/BOOK-42` differ in representation, cache keys must never collapse by SKU alone.

Even on the same endpoint, varying responses by `Accept` or feature flags needs matching variant policies. Adding sensitive fields to a previously public cached representation breaks privacy if the old cache policy stays active.

## 13. Coordinating Multi-Layer TTLs: Origin TTL Is Not Final Data Age

Suppose product data is cached across tiers:

~~~text
Database (source of truth)
    |
    v
Service Redis: 5-minute TTL
    |
    v
CDN: s-maxage=2 minutes
    |
    v
Browser: max-age=30 seconds
~~~

When every layer relies **solely on TTLs** without invalidation, and a nearly expired Redis entry populates a brand-new HTTP response, the CDN starts counting freshness from the **newly generated** response even though the underlying data was cached minutes ago.

### 13.1. Illustrative Timeline

~~~text
T+00:00  Redis caches product price = 100000, TTL 5 min
T+00:01  Database updates price = 120000
T+04:59  Redis still returns price 100000
T+04:59  Origin builds fresh HTTP response from Redis
T+04:59  CDN caches that response up to 2 more minutes
T+06:59  CDN can still serve price 100000 within its window
~~~

If a browser receives a nearly stale response right before CDN expiry, it may keep its own freshness window per HTTP metadata. Accurate analysis must track **`Age` and generation time**, leading to the core architectural rule:

**Service cache TTLs and HTTP freshness at CDN/clients do not combine into a simple bound if the origin repackages stale cached data as a fresh HTTP response.**

### 13.2. Reducing "Age Stacking"

- Derive end-to-end policies from **maximum acceptable data age**, not arbitrary independent TTLs.
- Invalidate service caches on writes if consistency demands faster updates than TTLs.
- Attach a trusted **`data version` / `updatedAt`** to cached entries.
- Clamp HTTP freshness headers if underlying data is already aged.
- Derive ETags/versions from real underlying data, not merely response generation timestamps.
- For business-critical prices/stock, **re-read the authoritative source at transaction time** even when catalogs are cached.

For example, **catalog display data** can tolerate brief lag, whereas checkout prices must be confirmed at payment per contract rules.

### 13.3. Do Not Confuse HTTP `Age` with Redis Object Age

HTTP `Age` reflects response age under HTTP caching. It knows nothing about:

~~~text
Redis object loaded from DB 4 minutes ago.
~~~

If origin builds a new HTTP 200 from stale Redis data, external HTTP caches see a fresh response. To bound **business data age**, the application must track that metadata explicitly.

## 14. Cache Invalidation: Updating Origin Does Not Clear All Copies

### 14.1. Data Updates Across Cache Tiers

Suppose an admin edits a product title:

~~~http
PATCH /v1/products/BOOK-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <admin-token-redacted>
Content-Type: application/merge-patch+json

{"title":"New Edition API Book"}
~~~

After the database commits, stale copies may still exist in:

1. Multiple service instances' L1 caches.
2. L2 Redis.
3. Reverse proxy cache.
4. CDN edge POPs.
5. Users' browser/app caches.

**A `PATCH 200 OK` does not guarantee every cache immediately reflects the new data.**

### 14.2. Invalidating the Right Layer

| Cache | Typical Invalidation | What to Check |
| --- | --- | --- |
| Client HTTP | Expiry/revalidation, versioned URLs, active refresh | Server cannot directly purge every user device |
| Client application state | Query-key invalidation, clear on logout/account switch | HTTP headers do not automatically update framework state caches |
| Proxy | Purge/invalidate by URI/key, TTL | May have multiple reverse proxy instances |
| CDN | Purge URL/tag/prefix, versioned URLs, TTL | Propagation lag and shield tiers; rarely instant |
| Service L1 | Local eviction, pub/sub, version checks, TTL | Replicas can miss invalidation events |
| Service L2 | Delete/update keys, TTL, generation keys | Races between fill and invalidation |

### 14.3. HTTP Caches Have Specific Rules for Unsafe Methods

HTTP caches have rules to invalidate certain stored responses upon receiving non-error responses to **unsafe request methods** targeting those URIs. However:

- Not every cache sees the `PATCH`/`PUT`; many updates flow through separate admin channels.
- HTTP caches do not automatically know related URLs like `/products?category=books` or `/home/featured`.
- This does not touch application-managed Redis objects.
- It does not automatically purge all CDN POPs unless updates flow through the same cache/purge pipeline.

Build a **domain invalidation plan** covering dependent representations instead of expecting HTTP to infer every relationship.

### 14.4. Invalidating Along the Dependency Graph

When `BOOK-42` changes:

~~~text
Product entity BOOK-42
  |
  +--> /v1/products/BOOK-42
  +--> /v1/catalog?category=books
  +--> /v1/search?q=api
  +--> /v1/home/featured
  +--> recommendation summary / cached count
~~~

Deleting only `product:BOOK-42` may **not suffice** if aggregate views remain stale. Consider:

- **Purge by tag / surrogate key** where supported and accurately tagged.
- **Versioned generation** for dataset collections (catalog version).
- **Short TTLs** for queries hard to invalidate precisely.
- **Event-driven invalidation** for dependent services.
- **Materialized view refreshes** with version verification.

Avoid sweeping wildcard purges without understanding the resulting origin load spike.

## 15. Versioned URLs for Static Assets vs. Purging Dynamic Data

### 15.1. Static Assets: Change the URL When Content Changes

Example:

~~~text
/assets/app.2c6f8b.js
/assets/app.a91d03.js
~~~

When filenames carry content hashes and contents at a given URL never mutate, you can use:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

A one-year TTL is a **common example for fingerprinted assets**; never use it for mutable content at the same URI.

On deploy, HTML/manifests reference the new URL; older cached files remain untouched without blocking new assets.

### 15.2. Dynamic APIs Separate Cache Freshness from Transaction Correctness

Example public catalog:

~~~http
GET /v1/catalog/BOOK-42
Cache-Control: public, max-age=30, s-maxage=120
~~~

This suits **reference display data**. Yet transaction-confirming endpoints must:

- Re-verify price, stock, and quotas against authoritative sources.
- Never blindly trust cached display prices.
- Handle conflicts if underlying terms changed.
- Never treat a CDN purge as a transaction barrier.

### 15.3. Purging the CDN Does Not Recall Browser Copies

If a browser cached `/v1/catalog/BOOK-42` with `max-age=30`, purging the CDN at second 5 **does not force the browser to fetch immediately**. The browser can keep using its fresh local copy.

When changes must appear quickly, consider:

- Shorter client TTLs.
- Mandatory revalidation when entering critical workflows.
- App-level refresh triggers.
- Versioned resources/config references or subscriptions.

Never claim "purge succeeded so every user sees the new price."

## 16. Cache-Aside, Read-Through, Write-Through, and Write-Behind at Service Layer

These patterns apply primarily to **application caches**, not HTTP caching directives.

### 16.1. Cache-Aside (Lazy Loading)

~~~text
GET entity:
    value = cache.get(key)
    if value exists:
        return value
    value = database.read(id)
    cache.set(key, value, ttl)
    return value

UPDATE entity:
    database.update(entity)
    cache.invalidate(key)
~~~

Pros: simple, caches only read items. Risks: races between **read misses, database updates, and cache fills**, plus staleness if eviction events drop.

### 16.2. Read-Through

~~~text
Service reads key
    -> caching layer automatically loads from source on miss
~~~

The caching layer handles fills, TTLs, and part of consistency policy. This simplifies application code yet does not eliminate tenant keys or invalidation bugs.

### 16.3. Write-Through

~~~text
Write operation
    -> updates durable source and cache in a defined sequence
~~~

Reduces staleness in normal cases, yet **updating DB and Redis is not automatically one atomic transaction**. Handle partial failures, ordering, and versioning. "Write-through" names a pattern, not proof that both stores stay strictly synchronized.

### 16.4. Write-Behind / Write-Back

~~~text
Write operation
    -> cache accepts update
    -> durable source written asynchronously later
~~~

Boosts write throughput for suitable workloads, yet introduces risks:

- Data loss if cache crashes before persisting.
- Ordering conflicts across writes.
- Readers hitting the DB see pre-write state.
- Breaking durability commitments on critical business commands.

For payments or permission changes, **never adopt write-behind casually** as though `200` meant durable database commit.

### 16.5. Choosing Patterns by Authoritative Source

| Workload | Common Pattern | Crucial Constraint |
| --- | --- | --- |
| Product catalog | Cache-aside/read-through + invalidation | Bounded staleness acceptable |
| Rarely changing feature flags | L1 + version/TTL | Watch security-sensitive permission changes |
| Aggregate dashboards | Materialized/computed cache | Display data timestamp (`asOf`) |
| Sessions/access control | Dedicated store + expiry/revocation | Never retain revoked permissions past policy |
| Payments/balances | Authoritative source & transactions | Never charge/decide based on stale cache |

## 17. Race Conditions When Invalidating Service Caches

### 17.1. Reader-Writer Race

Cache-aside can encounter:

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Redis Cache
    participant D as Database
    participant W as Writer
    R->>C: GET product (miss)
    R->>D: SELECT product (old price)
    W->>D: UPDATE product (new price) + COMMIT
    W->>C: DEL product cache key
    R->>C: SET product (just-read old price)
    Note over C: Old value repopulated after invalidation
~~~

Without versioning or coordination, the stale entry persists until TTL expiry even though the writer **deleted the key after committing**.

### 17.2. Mitigating Races

- Attach **resource versions** and only cache/serve entries satisfying version policy.
- Use generation/versioned keys so writers advance past older keys.
- Order updates and invalidations using sequenced events.
- Use version-checked/CAS cache updates where applicable.
- Keep finite TTLs as a safety bound if events drop.
- For strong consistency needs, **read the authoritative source** or use coherent caching architectures.

No fixed-sleep "double delete" trick prevents every race across all systems. Test against your storage semantics and business invariants.

### 17.3. Cache Updates and Event-Driven Invalidation

When a service updates the DB and publishes `ProductUpdated`, consumers delete their cached entries. If the process crashes after DB commit before publishing, invalidations are lost. **Transactional outbox** plus publisher retries and idempotent consumers help prevent lost events.

Even with reliable delivery, **propagation takes time**. Eventual consistency applies across layers rather than instant global coherence.

## 18. Cache Stampede, Thundering Herd, and Hot Keys

### 18.1. What Is a Cache Stampede?

Suppose 10,000 requests simultaneously want a popular catalog entry whose TTL just expired:

~~~text
T+0: cache key BOOK-42 expires
T+1: 10,000 requests miss same key
T+2: 10,000 queries slam the database
~~~

The cache meant to reduce load causes a **traffic spike right at expiry**.

### 18.2. Anti-Stampede Strategies

| Mechanism | Effect | Watch Out For |
| --- | --- | --- |
| **Request coalescing / single-flight** | One worker loads; waiting requests share the result | Bound wait deadlines and handle loader crashes |
| **TTL jitter** | Spreads expirations out | Does not protect a **single hot key** |
| **Stale-while-revalidate** | Serves stale within window while refreshing in background | Only where staleness is permitted |
| **Background pre-warm** | Refreshes before TTL expires | Avoid preloading cold keys wastefully |
| **Semaphore/bulkhead** | Caps concurrent DB misses | Excess requests need queueing or fast failure |
| **Negative caching** | Cuts repeat queries for missing resources | Keep TTL short/scoped so new resources appear promptly |
| **Tiered cache / shield** | Stops many edges from hitting origin simultaneously | Adds freshness and invalidation complexity |

### 18.3. HTTP `stale-while-revalidate` vs. App-Level SWR

CDNs may honor `stale-while-revalidate` where supported. A service cache can implement similar logic:

~~~text
if entry.fresh:
    return entry.value

if entry.staleWithinAllowedWindow:
    triggerOneBackgroundRefresh()
    return entry.value

return awaitLoadFreshValueWithinDeadline()
~~~

This is an **application pattern** and does not automatically sync with HTTP headers. Limit background refreshes and never serve stale data when freshness is mandatory.

### 18.4. Negative Caching Is Not Always Safe

An API returns 404 because a resource didn't exist today; seconds later it is created. Caching `NOT_FOUND` too long keeps returning 404 for a live resource.

Moreover, 404 is often used to **hide unauthorized resources**. Never globally cache a 404 that depends on caller identity, tenant, or policy.

## 19. Permissioned Data and Multi-Tenancy: Wrong Keys Are Security Bugs

### 19.1. BOLA via Cache

Consider:

~~~http
GET /v1/projects/PRJ-81/billing HTTP/1.1
Authorization: Bearer <redacted>
~~~

In tenant A, the response contains billing amounts. If the Redis key is merely:

~~~text
billing:PRJ-81
~~~

and `PRJ-81` isn't globally unique or views differ by permission, tenant B can receive tenant A's response if lookups happen before authorization or store A's permissioned projection.

A key may need:

~~~text
billing:tenant-A:project-PRJ-81:permission-view-v3
~~~

This is **illustrative only**, not a universal key format. Embedding permissions requires invalidation when roles/policies change; for sensitive data, the safest design may be **never caching final personalized responses in shared layers**.

### 19.2. Where to Check Authorization?

A safe flow:

~~~text
1. Authenticate caller
2. Resolve tenant and resource from trusted sources
3. Authorize GET operation
4. Look up cached underlying entity using scoped key
5. Project only fields permitted to caller
6. Return HTTP response with suitable private/no-store policy
~~~

Never treat the presence of an object in cache as proof the caller may read it.

### 19.3. Revocation and Stale Permissions

If a user's access is revoked at 10:00 while a service caches authorization decisions for 10 minutes, the user keeps accessing resources until cache expiry **unless invalidation or policy versioning runs**.

Design revocation latency by risk:

- Short permission cache TTLs or confirmed invalidation.
- Resource/role policy version checks.
- Denylists / session revocation where needed.
- Auditing and monitoring permission changes.
- Fail-closed policy when authorization sources are unavailable.

Never apply public-catalog TTLs to critical authorization decisions.

### 19.4. Cache Poisoning and Cache Deception

Bugs arise when proxies/CDNs and origins disagree on **URLs/paths, queries, headers, public/private content, or canonicalization**. Prevent this by:

- Aligning route and cache-key rules across layers.
- Caching only explicitly classified responses.
- Never merging untrusted hosts/tenants.
- Auditing `Vary` and custom headers affecting responses.
- Verifying shared-cached responses never carry `Set-Cookie` or personal tokens.
- Rejecting invalid inputs and bounding caller-controlled variants.

Never default to "cache all 200 responses" on APIs carrying permissioned data.

## 20. Freshness, Consistency, and Cache Hits in Transactions

### 20.1. Display Data vs. Business Decisions

Example:

- Catalog returns `stockAvailable=4` cached for 30 seconds.
- Client places an order 20 seconds later.
- Meanwhile someone else bought out the stock.

Checkout **must not treat `stockAvailable=4` as a lock**. It must check and reserve stock via an operation enforcing proper consistency/concurrency rules.

~~~mermaid
flowchart TD
    A["GET catalog via CDN/cache"] --> B["Display reference price & stock"]
    B --> C["POST checkout operation"]
    C --> D["Authenticate + verify versions/rules"]
    D --> E["Reserve against authoritative source"]
    E --> F["Business outcome"]
~~~

### 20.2. Read-Your-Writes Across Cache Tiers

A user edits their profile and immediately GETs it:

~~~text
PATCH /v1/profile -> 200 OK, DB committed
GET   /v1/profile -> stale body from cache
~~~

If the contract guarantees **read-your-writes**, this stale read is a bug. Solutions include:

- Disallowing shared caching on private profile GETs.
- Invalidating client state and service caches on write.
- Returning a new resource version/ETag and using version-aware conditional GETs.
- Routing reads through a consistency-compliant path.
- If strong guarantees aren't provided, **document convergence lag** instead of implying instant updates.

### 20.3. `ETag` for Caching vs. `If-Match` for Concurrent Updates

| Header | Typical Usage | Purpose |
| --- | --- | --- |
| `If-None-Match` | Conditional GET/HEAD | Revalidate cache; receive `304` if unchanged |
| `If-Match` | Conditional PUT/PATCH/DELETE | Prevent overwriting resource when validator no longer matches |
| `ETag` | Response | Provide representation-bound validator |

When a `PATCH` using `If-Match` fails with `412`, it is **not a cache miss**—it reports a failed update precondition.

### 20.4. Never Use CDN Caches as "Source of Truth"

Never trust a CDN/cache as ground truth for:

- Charging money.
- Verifying update permissions.
- Issuing/managing secrets.
- Deciding account balances.
- Closing or finalizing critical invariant transactions.

Caches serve **reference data**; writes must validate and authorize against authoritative sources within proper consistency boundaries.

## 21. Cache Observability: Which Layer Served the Response?

When clients report "stale data," the first question isn't "is Redis broken?"—it is **"which layer served this response, with which entry, and why was it considered valid?"**

### 21.1. Useful HTTP Signals

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=120
ETag: "product-v18"
Age: 37
Cache-Status: "edge"; hit; ttl=83
Content-Type: application/json

{"sku":"BOOK-42","priceMinor":120000}
~~~

`Cache-Status` is a standardized HTTP response field reporting participating cache details; this example **illustrates** a cache named `edge` reporting a hit with 83s remaining TTL. Not every CDN/proxy emits it, and details may be redacted for security.

Many CDNs emit proprietary headers like:

~~~http
X-Cache: HIT
~~~

`X-Cache` **has no cross-vendor standard semantics**. Consult your provider's documentation and never build API business contracts depending on it.

### 21.2. Operational States to Separate

| Operational State | Question | Signals to Check |
| --- | --- | --- |
| **Fresh hit** | Cache replied immediately without upstream? | Cache-status hit, `Age`, drop in origin requests |
| **Revalidated hit** | Cache kept body and re-verified? | Upstream conditional GET/`304` |
| **Miss/fill** | Entry absent, fetched from origin? | Origin request, cache fill latency |
| **Bypass** | Rule prevented caching/reuse? | `no-store`, auth rules, query/cookie policies |
| **Stale served** | Why was an expired entry served? | `stale-while-revalidate`/`stale-if-error` or custom rule |
| **Eviction** | Entry dropped due to capacity/memory? | Cache capacity, eviction counters |
| **Purged/invalidated** | Explicit purge deleted entry? | Purge audit, invalidation events |

Never conflate an origin HTTP 200 after a CDN miss with an HTTP 200 served from CDN cache: same status code, **totally different path and system load**.

### 21.3. Metrics Needed per Layer

- Client: zero-network request ratio, revalidation count, perceived latency.
- CDN/proxy: hit ratio, byte hit ratio, origin offload, cache fill rate, 304 rate.
- Service: L1/L2 hit ratio, DB query reduction, cache lookup latency.
- Cache correctness: stale served rate, business data age, purge/invalidation count.
- Reliability: stampede rate, load coalescing, Redis errors, origin saturation, timeouts.
- Security: cache policy violations, blocked cross-tenant attempts, zero secrets in logs.

**High hit ratio does not guarantee good performance.** A cache hitting 99% of tiny requests while missing 1% of massive queries still crushes the backend. Analyze **byte offload, origin load, p95/p99 latency, and fill costs**.

### 21.4. Never Put Raw Keys in Metric Labels

Keys containing user IDs, tenant IDs, query strings, tokens, or resource IDs cause **cardinality explosions** and leak data. Use bounded labels like cache layer, endpoint group, outcome, policy, and tenant tier; keep granular details inside authorized, retention-bounded traces and logs.

## 22. Quantifying Performance Gains: Hit Count Is Not the Whole Picture

A simple example:

~~~text
80% requests: cache hit 10 ms
20% requests: cache miss 200 ms

Average latency (illustrative):
  0.8 * 10 + 0.2 * 200 = 48 ms
~~~

Compared to 200 ms uncached, the average drops sharply. Still:

- This is a **hypothetical weighted average**, not a p95/p99 prediction.
- Misses can cluster when keys expire together.
- Cache lookups have latency and can fail.
- Stale content can drive business errors or remediation traffic.
- A CDN hit saves network traffic to origin; a Redis hit **still hits the origin API** and only saves DB/compute.

### 22.1. Gains Vary by Cache Location

| Cache Layer Hit | What Gets Skipped | Typical Benefit |
| --- | --- | --- |
| **Client HTTP** | Network, CDN/proxy/origin | Very low latency; saves user data |
| **Forward proxy** | Network from proxy to origin | Cuts traffic from org/caller cluster |
| **CDN edge** | Origin path, gateway, API service, DB | Cuts geographic latency and origin load |
| **Reverse proxy** | API handler/service and DB | Cuts service request processing |
| **Service L1** | Redis/network + DB/downstream in some flows | Drastically cuts internal latency |
| **Service L2** | Database/downstream/expensive queries | Cuts load on authoritative store |

An L1 hit does not save the client a network round trip to the API; it only cuts **in-service** processing time.

### 22.2. Picking the Right Target Metrics

When tuning CDN:

- Measure origin request count / byte offload.
- Measure latency by region and POP.
- Measure purge propagation and stale served.

When tuning service caches:

- Measure DB QPS, query latency, and CPU.
- Measure Redis hits/misses, memory, evictions, and network.
- Measure post-write inconsistency.

When tuning client caches:

- Measure time-to-data and offline experience.
- Measure network-free GETs and revalidations.
- Verify zero leaks on logout/account switches.

## 23. Case Study: Designing Caching for an E-Commerce Platform

### 23.1. Four Endpoints with Different Profiles

Suppose the system exposes:

| Endpoint | Data | Sensitivity | Freshness Needed |
| --- | --- | --- | --- |
| `GET /v1/products/BOOK-42` | Public catalog description | Low | Can tolerate tens of seconds of lag |
| `GET /v1/products/BOOK-42/availability` | Display stock status | Medium | Needs reasonable freshness; not final authority |
| `GET /v1/me/orders` | Personal orders | High | Must authorize; updates quickly |
| `POST /v1/checkout-operations` | Business write command | High | Not served as GET cache; needs idempotency & consistency |

**Never share one cache policy** merely because endpoints share an API gateway/CDN.

### 23.2. Public Catalog

Request:

~~~http
GET /v1/products/BOOK-42?locale=vi-VN HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120
ETag: "product-BOOK-42-v18"

{
  "sku":"BOOK-42",
  "locale":"vi-VN",
  "title":"Sách nền tảng API",
  "listPriceMinor":120000,
  "currency":"VND"
}
~~~

Strategy:

1. Client HTTP caches may hold fresh up to 30 seconds.
2. Shared CDN caches may hold fresh per `s-maxage=120` when caching rules allow.
3. Reverse proxies may add caching, avoiding stacked uncoordinated TTLs.
4. Product Service Redis caches entities/catalog versions and invalidates on updates.
5. On catalog updates, publish events and purge affected representations per workflow.
6. Consumers are told catalog prices are **indicative**; checkout validates official prices.

### 23.3. Availability Needs Extra Care

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=5, s-maxage=10

{"sku":"BOOK-42","displayAvailability":"limited"}
~~~

TTLs of **5/10 seconds are illustrative only**, not universal recommendations. More importantly:

- Never advertise `displayAvailability` as a reservation.
- On order creation, Inventory API verifies and reserves stock per consistency rules.
- Right after adding to cart or paying, the UI uses the operation result rather than waiting for catalog caches to expire.

### 23.4. Personal Orders

~~~http
GET /v1/me/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>

HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"items":[{"id":"ORD-81","status":"paid"}]}
~~~

Design choices:

- CDN/gateway must never shared-cache this content.
- AuthN/AuthZ verify user and tenant before replying.
- Omit tokens and full bodies from logs.
- Any in-memory app state cache clears/partitions by user and refreshes after mutations.
- Any service Redis uses scoped keys and strict consistency rules.

### 23.5. Checkout Does Not Use Response Caches for Deduplication

~~~http
POST /v1/checkout-operations HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: checkout-ORD-81-01

{"orderId":"ORD-81"}
~~~

**`Idempotency-Key` is not a CDN cache key for POSTs.** The server manages operation records and business effects explicitly rather than relying on HTTP response caching to avoid double charges.

If a request times out after commit, the client queries the operation or retries **the same intent** per contract. **Cache hits** and **idempotency** are distinct mechanisms.

### 23.6. When an Admin Updates the Catalog

~~~mermaid
sequenceDiagram
    participant A as Admin
    participant O as Product API
    participant D as DB
    participant R as Redis
    participant E as CDN
    participant C as Browser
    A->>O: PATCH product
    O->>D: Commit v19
    D-->>O: Success
    O->>R: Invalidate/version old entry
    O->>E: Purge product + dependent URLs
    O-->>A: Updated resource v19
    Note over E,C: Purge/TTL is not necessarily instant across all tiers
    C->>C: Browser may still hold fresh v18
    C->>E: Revalidate/refresh when policy requires
    E-->>C: Representation v19 when ready
~~~

In production, invalidation typically uses **outboxes, events, and retries** rather than synchronous calls inside the `PATCH` handler. If the update commits yet purges fail, monitoring and a **recovery path** are required.

## 24. A Diagnostic Playbook for "Stale Responses"

When users report "I just updated it yet GET returns the old value," do not wipe all caches blindly. Trace the path:

### 24.1. Investigation Questions

1. Did the response come from **client HTTP cache**, client state cache, CDN, proxy, or origin?
2. Did the request actually reach the gateway/origin?
3. What are `Cache-Control`, `Age`, `ETag`, `Vary`, and cache diagnostics?
4. Which layer cached the entry under which key? Were queries, headers, or tenants dropped?
5. Does origin use Redis or DB? Has data **at the authoritative source** actually changed?
6. Do caches have valid TTLs and invalidation events?
7. Is there **replica lag**, delayed outbox, or multi-region propagation delay?
8. Does the client hold stale application state despite fresh HTTP fetches?
9. Is this **contractually permitted staleness** or a breach of read-after-write guarantees?
10. Is there any **cross-user/cross-tenant leak**? If yes, prioritize security immediately.

### 24.2. Illustrative Investigation Flow

~~~text
Browser GET -> stale price, zero network request
    => check client cache/app state, TTLs, and logout/refresh

Browser GET -> CDN HIT, high Age
    => check CDN key, freshness, purge propagation

CDN MISS -> Origin 200 yet stale body
    => check reverse proxy / service L1 / Redis / read replica

Origin bypasses cache -> DB still stale
    => check write transaction, update source, and consistency
~~~

Never adopt "append a random query string to every request to bypass CDN" as a permanent fix: it destroys hit ratios, floods origin, and masks key/invalidation bugs. Intentional cache-busting fits **versioned assets** or debugging, not broken contracts.

### 24.3. Forcing a Source Check

Clients can send:

~~~http
GET /v1/products/BOOK-42 HTTP/1.1
Cache-Control: no-cache
~~~

In HTTP, request `no-cache` tells caches not to reuse stored responses without successful origin validation. However:

- API clients or app state caches may handle request directives differently.
- It does not automatically bypass service-side Redis.
- It does not force backends onto the primary DB over read replicas.
- It is neither authorization nor concurrency control.

In testing, keep a reliable diagnostic/authoritative check to confirm **authoritative state** rather than inspecting HTTP bodies alone.

## 25. How Much Cache Behavior Should an API Contract Publish?

Good API documentation covers:

| Rule | Example Answer |
| --- | --- |
| What is cacheable | Public catalog GETs; profile GETs not cached |
| Cache scope | Public shared, private, or `no-store` |
| Freshness | Browser 30s, shared cache 120s where supported |
| Revalidation | `ETag`, `If-None-Match`, `304` |
| Variants | Query `locale`/`currency`, `Accept-Language` header if used |
| Invalidation | Purge/events/versions on product update; propagation lag possible |
| Consistency | Catalog is reference data; checkout reads authoritative state |
| Error caching | Whether 404/5xx are cached, TTLs, and scopes |
| Access control | No shared caching of user/tenant-scoped responses |
| Privacy | `no-store` for PII/secrets |
| Monitoring | Diagnostic headers if provided, never required as vendor lock-in |

Never promise "GET always returns the absolute latest data" when designing CDNs with `s-maxage=300` and no read-after-write mechanism.

### 25.1. OpenAPI Can Document Response Headers

Abbreviated example:

~~~yaml
paths:
  /v1/products/{sku}:
    get:
      summary: Read public product catalog entry
      parameters:
        - name: sku
          in: path
          required: true
          schema: {type: string}
      responses:
        '200':
          description: >
            Public catalog response. May be served from HTTP caches.
            Prices shown here are not a guaranteed checkout quote.
          headers:
            Cache-Control:
              description: HTTP cache policy for this response
              schema: {type: string}
            ETag:
              description: Validator for conditional requests
              schema: {type: string}
            Vary:
              description: Headers affecting representation selection
              schema: {type: string}
          content:
            application/json:
              schema:
                type: object
                properties:
                  sku: {type: string}
                  title: {type: string}
                  listPriceMinor: {type: integer}
        '304':
          description: Representation not modified for conditional GET
~~~

This is an **abbreviated OpenAPI sample**; it omits error responses, security, and full schema validation. Note that cache policy documents **the headers and representation semantics origin emits**, not a guarantee that every proxy/CDN caches responses.

### 25.2. Does Changing Cache Policy Require Versioning?

Not every TTL tweak requires a new API version, yet it can impact consumer behavior:

- Increasing price TTLs keeps stale prices visible longer than expected.
- Changing `private` to `public` introduces severe security risk.
- Dropping `Vary` mixes localized responses.
- Altering ETag semantics affects conditional GETs and `If-Match` writes.
- Adding personalized fields to a formerly public endpoint renders the old policy unsafe.

Evaluate changes by **semantics, privacy, consistency, and backward compatibility**—not merely whether JSON still parses.

## 26. Per-Layer Cache Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Browser first GET, repeat GET within `max-age` | Client hits entry without hitting network when permitted |
| Switch account inside same app session | Never serves previous account's personal data |
| Browser receives `no-store` response | HTTP cache does not retain response per policy |
| App state cache after logout | Private data cleared/partitioned independently of HTTP cache |
| Forward proxy over HTTPS tunnel | Never assume proxy sees plaintext responses to cache |
| Reverse proxy with caching disabled | Never assume cache hits merely because it fronts origin |
| CDN across two POPs | Account for propagation lag; never promise simultaneous global updates |
| CDN receives `s-maxage` differing from `max-age` | Shared and private freshness behave per rules |
| `Vary: Accept-Language` cache | Never returns Vietnamese body for `en-US` |
| `currency=VND` and `currency=USD` queries | Distinct semantics never merged into one entry |
| Request carrying `Authorization` | Private responses never reused from shared cache against policy |
| Response with `Set-Cookie` | Cookie not treated as cache shield replacing explicit policy |
| `private` response | Only private caches permitted to store per semantics |
| `no-cache` response | Can store, yet must revalidate before reuse |
| Matching ETag | Conditional GET gets `304` without body |
| Changed ETag | Returns `200` with new representation and validator |
| Weak ETag with `If-Match` | Weak validator rejected by strong comparison |
| `Age` across multiple shared caches | Age never illegally reset to extend freshness |
| After CDN purge, browser still fresh | Reflects real limits of remote purging |
| Redis L2 hit on CDN miss | Origin still runs service logic while skipping DB |
| Service L1 across multiple replicas | Invalidation or TTL bounds staleness cleanly |
| Reader-fill vs. writer-evict race | Staleness never breaches freshness/consistency contract |
| 10,000 requests miss hot key simultaneously | Coalescing/bulkhead shields DB from stampede |
| Temporary Redis outage | Fallback/degraded mode never breaks authz or crushes DB |
| `404` negative caching | Doesn't hide new resources too long; never shares permission-dependent 404s |
| User permissions revoked | Cached auth never grants access past policy window |
| Stale catalog vs. live checkout | Checkout verifies price/stock against authoritative business source |
| API schema version changes | Cache keys never mix v1 and v2 |
| CDN error caching | 5xx/404 cached only when allowed with short TTL |
| `Cache-Status` and `X-Cache` | Helpful diagnostics without coupling contracts to vendor metadata |
| Tenant-scoped cache keys | Never serves cross-tenant data when IDs collide |

### 26.1. Cross-Tenant Data Leak Test

~~~text
Given tenant A and tenant B
and a resource identifier which may be similar across tenants

When tenant A requests a protected response
and the shared cache has a stored entry
and tenant B requests the same endpoint path

Then:
    tenant B is authorized independently
    tenant B never receives tenant A private response
    cache policy prevents unsafe shared storage/reuse
    request logs do not contain raw access tokens
~~~

This is criterion pseudocode using **test tokens and synthetic data**. Never test by attempting to access real data of another tenant.

### 26.2. Post-Update Consistency Test

~~~text
Given product BOOK-42 with version v18
and CDN + Redis + browser caches populated

When an authorized update commits version v19

Then:
    authoritative database shows v19
    invalidation events/purge operations are emitted correctly
    each cache behaves within its documented freshness bounds
    client refresh flow obtains v19 when required
    checkout does not trust stale v18 data for final decision
~~~

If the contract promises only eventual consistency, tests should assert **convergence bounds and error detection**, not instant global coherence unless promised.

## 27. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Caching means CDN." | Ignores browser, proxy, Redis, and app state caches | Map all actual tiers |
| "Proxies cache HTTPS by default." | Misunderstands TLS tunnels and proxy setups | Verify proxy role and TLS boundaries |
| "CDNs are completely unlike reverse proxies." | Misunderstands shared HTTP caching semantics | Treat CDNs as distributed reverse proxies with vendor features |
| "Redis automatically obeys `Cache-Control`." | Service TTLs and HTTP freshness diverge | Design both policies explicitly |
| "`no-cache` means do not store." | Sends wrong headers for security requirements | Use `no-store` to forbid storage |
| "`private` means encrypted." | Sensitive data persists in client caches | Use `no-store` and app-storage policies where required |
| "`Set-Cookie` prevents CDNs from caching." | May still store/serve wrong responses | Use explicit `Cache-Control` and shared-cache rules |
| "High hit rate means data is right." | Wrong prices, wrong tenants, stale permissions | Verify correctness, freshness, and authorization |
| Dropping representation-changing queries | Prices or locales get mixed | Keep all meaningful query variants in cache keys |
| Omitting `Vary` on header-dependent output | Serves wrong language/encoding | Declare and implement `Vary` |
| Shared-caching profile JSON by URL | Leaks personal info | Use `no-store` or safe `private` controls |
| Purging CDN and assuming browsers updated | Clients keep using fresh local entries | Align client TTLs, refresh, and revalidation |
| Invalidating Redis and thinking all L1s cleared | Some instances stay stale | Use cluster invalidation, versioning, or TTLs |
| Setting each layer's TTL independently | Actual staleness exceeds expectations | Budget freshness end-to-end |
| Cache-aside key deletion without race protection | Stale values refill cache | Use versions, CAS, generations, or verification |
| Hot-key TTLs expiring simultaneously | Cache stampede, DB overload | Coalescing, jitter, stale windows, bulkheads |
| Caching permission-based 404s publicly | Hides or leaks resources wrongly | Scope negative caching properly |
| Using cached catalog prices at payment | Charging wrong prices after updates | Authoritative validation at checkout |
| Thinking `304` has zero cost | Still sends network calls to origin | Separate fresh hits from revalidations |
| Treating `X-Cache` as an API contract | Vendor header changes break clients | Use for diagnostics only, never business logic |

## 28. Self-Check Exercises

### Exercise 1 — Which Cache Is Closest to the User?

The browser's first product GET triggers a network request; the second shows JSON immediately with zero network capture activity. Which layer likely served it?

**Hint:** Browser/client cache or app state cache. Inspect DevTools and framework state; do not assume the request reached the CDN.

### Exercise 2 — CDN vs. Reverse Proxy

A CDN serves content from global POPs. How does it relate to a reverse proxy cache?

**Hint:** CDNs generally act as distributed reverse proxy caches; operational differences lie in POPs, routing, shields, purges, and vendor policies.

### Exercise 3 — Forward Proxy and HTTPS

A forward proxy only tunnels TLS from client to origin. Can it inspect plaintext JSON to cache as an HTTP response?

**Hint:** No, unless explicit TLS interception/termination is configured. Never assume HTTPS tunnel proxies hold plaintext responses.

### Exercise 4 — `no-cache` vs. `no-store`

A profile endpoint contains PII and policy forbids HTTP response storage. Should you use `no-cache` or `no-store`?

**Hint:** `no-store` forbids HTTP caches from storing. `no-cache` allows storage yet demands revalidation before reuse.

### Exercise 5 — `private`

A response carries `Cache-Control: private, max-age=60`. May a shared CDN cache store it under standard semantics?

**Hint:** No; `private` restricts responses to private caches. Browsers may store it if other conditions allow.

### Exercise 6 — Languages

An API returns Vietnamese for `Accept-Language: vi-VN` and English for `en-US`, yet omits `Vary`. What can go wrong?

**Hint:** Caches can serve one language's response to another language's request. Add `Vary: Accept-Language` or move locale into the URI with aligned cache keys.

### Exercise 7 — Two-Tier TTLs

Redis holds a catalog for 5 minutes; the CDN holds new responses for 2 minutes. Redis serves stale data right before expiry. Can users keep seeing stale data past minute 5?

**Hint:** Yes. The CDN may receive a newly generated HTTP response built from a nearly 5-minute-old Redis object. Budget freshness across the entire chain.

### Exercise 8 — Cache Purge

You just purged the CDN, yet browsers keep serving a fresh entry for 30 seconds. Did the purge fail?

**Hint:** Not necessarily. Browsers run independent caches; purging the CDN does not directly clear browser entries.

### Exercise 9 — ETag/`304`

A browser sends `If-None-Match` and origin returns `304`. Is origin returning a new JSON body?

**Hint:** No. `304` carries no representation body; the cache reuses its stored body and updates metadata.

### Exercise 10 — Weak ETag

A client sends `If-Match: W/"v8"` to update a resource. Does this perform a strong comparison guarding against lost updates?

**Hint:** No. `If-Match` requires strong comparison; weak validators lack equivalent semantics.

### Exercise 11 — Cache Stampede

10,000 requests miss the same hot key at once and each queries the DB. What is a sensible first defense?

**Hint:** Request coalescing/single-flight, bounded concurrency, and TTL/invalidation policies; `stale-while-revalidate` only when staleness is allowed.

### Exercise 12 — Revoked Permissions

An admin revokes `USER-81`'s permissions, yet Redis caches `allow` for 10 more minutes. What bug occurs?

**Hint:** The user continues unauthorized access during that window. Use revocation-aware caching or permission-aligned TTLs/consistency.

### Exercise 13 — Data Cache vs. Payment

Catalog cache shows 2 items left, yet at checkout the database has 0. Which source wins?

**Hint:** Checkout must verify/reserve stock against the authoritative source per business invariants, not rely on catalog cache.

### Exercise 14 — Dropping `currency` to Boost Hit Ratio

A CDN is configured to strip the `currency` query parameter from keys to raise hit rates. Why is this dangerous?

**Hint:** VND and USD requests do not share representations; merging entries serves wrong prices. Correctness beats hit ratio.

### Exercise 15 — `Set-Cookie`

A response carries `Set-Cookie` without `Cache-Control`. Can you assume all shared caches automatically refuse to store it?

**Hint:** No. Set explicit policies and test the actual shared cache behavior.

### Exercise 16 — One API, Two Cache Metrics

CDN reports `MISS` while Redis reports `HIT`. Is that a contradiction?

**Hint:** No. The CDN called origin, and Product Service read the entity from Redis instead of hitting the DB. Each tier has its own keys and hits/misses.

## 29. API Caching Design and Operations Checklist

- [ ] Mapped the **actual request path** across client, proxy, CDN, gateway, service cache, and data store.
- [ ] Distinguished **forward proxies, reverse proxies, and CDNs**; never assumed every proxy caches.
- [ ] Identified which caches are **private** vs. **shared**, who manages them, and who shares entries.
- [ ] Classified every endpoint: **public, personalized, sensitive, or transactional**.
- [ ] Sensitive/secret data uses `no-store` or an appropriate strict policy, never mistaking `private` for encryption.
- [ ] Never placed `public` on user/tenant-dependent representations unless sharing is explicitly permitted.
- [ ] HTTP `Cache-Control`, `Vary`, `ETag`, `Age`, and `Last-Modified` follow proper semantics.
- [ ] Team knows `no-cache` allows storing with mandatory revalidation, whereas `no-store` forbids HTTP caching.
- [ ] Cache keys include meaningful **scheme/host/path/query/header variants**.
- [ ] Never collapsed distinct tenants, users, scopes, API versions, currencies, or locales.
- [ ] Client app caches and service caches managed **distinctly** from HTTP caches.
- [ ] TTLs across browser, proxy, CDN, and Redis budgeted around **maximum acceptable data age**.
- [ ] Redis data age never inferred from HTTP `Age` of newly built responses.
- [ ] **Purge/invalidation** rules cover both direct resources and dependent collections/search views.
- [ ] Team knows CDN purges do not directly clear browser HTTP caches or SPA state caches.
- [ ] **Versioned asset URLs** used for immutable static files; `immutable` avoided on dynamic data.
- [ ] Service caches define keys, TTLs, serializers, versions, and **stale-fill race** protections.
- [ ] Cache stampedes mitigated via **single-flight/concurrency caps**, retries, and fallbacks.
- [ ] Negative and error caching tightly scoped and TTL-bounded so cross-tenant leaks never occur.
- [ ] Permissions verified on cache hits; cached authorization tracks revocation policies.
- [ ] Catalog caches **never substituted** for authoritative checks during checkout/payment.
- [ ] API contracts document **freshness, variants, invalidation, consistency, and revalidation**.
- [ ] Metrics/traces separate hits/misses/bypasses/revalidations/stale across **every layer**, not one global hit ratio.
- [ ] Measured origin offload, backend QPS, end-to-end p95/p99, evictions, stampedes, and invalidation lag.
- [ ] Tested **multi-tenant leaks, query/`Vary` mismatches, logout, POP regions, 304s, purges, concurrent updates, and stale policies**.

---

**Key takeaway:** **Client caches** cut network trips and accelerate single-user UX; **proxy caches** offload upstream within a network or before origin; **CDNs** act as distributed reverse proxies close to users; **service caches** offload databases and internal compute. Each layer differs in **keys, sharing scope, TTLs, invalidation, and security boundaries**. `Cache-Control`, `ETag`, `Vary`, and `Age` govern HTTP caching, yet **never automatically control Redis objects or SPA state caches**. Reliable API design ensures **the right data goes to the right caller at the promised freshness without leaks, while verifying authoritative state for business mutations**—only then optimizing hit ratios and latency.
