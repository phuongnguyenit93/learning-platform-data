# Building the Matrix of Keys, TTL, Invalidation, and Fallbacks

## 1. A Cache Policy Is a Business Decision, Not Just Library Configuration

In the **Domain Design** section of the **DATA_CACHING** module, an application built with Spring Boot, Caffeine, and Redis may cache dozens of data types. The core challenge is not simply choosing `expireAfterWrite(30s)` or `@Cacheable`, but answering four questions together:

1. **Key:** Which two requests are permitted to receive **the exact same cached value**?
2. **TTL / Freshness:** How stale is a cached copy allowed to be relative to the business source of truth?
3. **Invalidation:** Which state changes render a cached value or result set wrong, and how do change notifications reach each cache tier?
4. **Fallback:** On a cache miss, slow source, Redis outage, lost notification, or expired entry, what should be served, where should execution stop, and how is the source protected?

A product price displayed on a catalog listing may tolerate brief staleness; the price used to **confirm checkout** must be verified within the appropriate transactional flow. A product description might use a bounded stale snapshot during a Redis failure; **revoking access permissions** must never treat a stale cached grant as authorization to proceed. Even records from the same PostgreSQL table can require completely different caching policies depending on the **use case**.

A **cache policy matrix** is an owner-backed decision table organized by data type or endpoint, specifying columns for source of truth, keys, freshness, invalidation, fallbacks, consistency, capacity, and operational observability. It aligns application, database, security, and SRE teams around a single contract instead of letting every service pick arbitrary TTLs.

### 1.1. Scenario Used Throughout This Lesson

An e-commerce platform runs 8 Spring Boot pods:

- PostgreSQL stores catalog items, pricing rules, inventory, and permissions; a search index serves search queries.
- Each pod embeds Caffeine L1; Redis acts as a shared L2 cache.
- Public pages use HTTP caching/CDNs for eligible responses.
- Users search, browse products, add items to carts, and complete checkout.
- Writers update prices, stock levels, visibility flags, category assignments, and access roles.

The design must lower p95/p99 latency, Redis/DB QPS, and origin costs **without breaking business correctness**. All TTLs and numbers in these examples are **illustrative learning figures**, not default thresholds for production deployments.

### 1.2. Four Required Outputs of a Design

~~~text
Business contract
    |
    +-- Cache-key contract: who/which conditions share a value?
    +-- Freshness contract: maximum staleness allowed, measured from when?
    +-- Invalidation contract: event -> which keys/regions/tiers?
    +-- Fallback contract: miss/unavailable/stale -> what behavior?
    |
    v
Policy matrix -> implementation -> fault tests -> telemetry -> review
~~~

A matrix cannot stop at "Redis TTL = 60 seconds." Each complete row must verify the claim: **After any specific business mutation or infrastructure fault, the system serves accurate data within its promised bounds without overloading the source.**

## 2. From Business Contracts to Cache Policies: Classify Before Writing Keys

Before filling in the table, enumerate **each distinct usage of data**, not merely each database table. A single `Product` entity may appear on listing pages, detail views, checkout, and internal dashboards—each with a different projection, sharing scope, and freshness constraint.

| Attribute to Decide | Guiding Question | Example |
| --- | --- | --- |
| **Use case** | Who calls it and what decision depends on it? | Displaying catalog price vs. locking checkout price |
| **Source of truth** | Which source determines correctness? | PostgreSQL price version; inventory transaction |
| **Projection** | Which fields are returned? | Public card excludes internal cost |
| **Sharing scope** | Who is allowed to reuse the exact value? | Tenant, locale, currency, price tier |
| **Consistency** | Bounded staleness or read-your-writes / transactional validation? | Browse vs. checkout |
| **Freshness origin** | Is age measured from cache write, source read, or commit? | `sourceReadAt`/`freshUntil` |
| **Write events** | Which mutations invalidate value, membership, or order? | `PriceChanged`, `ProductHidden` |
| **Failure semantics** | On missing or uncertain data, is stale serving allowed? | Description: bounded; permissions: no |
| **Cost** | On cache miss, how many loads can the source handle? | Bounded DB batch queries, search index QPS |
| **Ownership** | Who approves TTL, key scope, and incident recovery? | Catalog owner / Security / SRE |

### 2.1. Never Apply One Policy to Every Field of an Entity

Consider `ProductView`:

~~~json
{
  "productId": "P123",
  "name": "1 TB SSD Drive",
  "description": "Public information",
  "displayPriceMinor": 1250000,
  "availabilityHint": "IN_STOCK",
  "checkoutEligible": true
}
~~~

- `name`, `description`: may tolerate bounded staleness per business rules.
- `displayPriceMinor`: typically needs tighter freshness than descriptions.
- `availabilityHint`: a UI hint only, **never a stock reservation**.
- `checkoutEligible`: must not rely on a stale cached boolean when eligibility depends on live stock, quotas, permissions, or transactional rules.

Bundling everything into one cached payload and TTL forces **the strictest field to dictate freshness for the entire representation**. An alternative is splitting `ProductDescription`, `DisplayPrice`, and `ReserveStock` into explicit flows.

### 2.2. Classifying Consistency Levels

| Level | Viable Contract | Example |
| --- | --- | --- |
| **Best-effort hint** | May skip cache or serve older hints; never authoritative for transactions | "Popular items" |
| **Bounded staleness** | Copy age never exceeds `freshUntil` or approved source limits | Product summary, category label |
| **Session read-your-writes** | User who edited state sees at least their written version | Profile page right after update |
| **Conditional decision** | Must verify version/invariant at source upon write or access | Checkout price lock, stock reserve, permission revocation |
| **Coherent snapshot** | Response fragments align with a single source snapshot/version | Financial reports, consistent paginated tables |

A 1-second TTL does not turn eventual consistency into an atomic transaction. Where **staleness is unacceptable**, specify how to read from or confirm against the authoritative source at the exact decision point.

### 2.3. Explicitly Document What Must Never Be Cached

A matrix is especially valuable when it marks **BYPASS** for data that is unsafe or counterproductive to cache. Available balance at transfer time or real-time permission enforcement may require source transactions/authorization, even while UI pages use non-authoritative cached hints. "Do not cache" is an intentional architectural choice.

## 3. Sample Reference Matrix: Keys, TTL, Invalidation, and Fallbacks

This matrix is a **starting baseline** for review with domain owners. Its TTLs and stale budgets are not production recommendations; replace every row with measurements and contracts from your real system.

| Use Case / Source | Key and Scope | Illustrative TTL / Freshness | Invalidation | Cache / Source Failure Behavior |
| --- | --- | --- | --- | --- |
| **Public product description** / DB | `desc:v3:{tenant}:{locale}:{productId}` | L1 20s, L2 60s; hard `freshUntil` 60s from source read | `ProductDescriptionChanged`, hide/delete | L1/L2 fresh -> serve; Redis failure -> bounded DB load; DB failure -> stale *only with explicit grace policy* |
| **Display price** / price source | `displayPrice:v5:{tenant}:{currency}:{priceTier}:{productId}` | L1 2s, L2 5s; hard deadline 5s | `PriceRuleChanged`, `PromotionChanged`, tier version | Source when expired; never serve price outside budget; checkout ignores UI cache |
| **Category label** / DB | `categoryName:v2:{tenant}:{locale}:{categoryId}` | L1 5m, L2 15m; source deadline 15m | `CategoryRenamed`/`Deleted` | Fresh cache; source outage may use bounded stale grace if UI permits |
| **Search ID page** / search index | Hash of canonical tenant/scope/filter/sort/page/cursor | L1 5s, L2 20s; membership deadline 20s | Category, visibility, price filter/sort changes, index generation | Bounded batch requery; partial/error only if API permits; never treat timeout as empty results |
| **Public ProductCard** / DB | `card:v4:{tenant}:{locale}:{currency}:{tier}:{id}` | L1 10s, L2 30s, source deadline 30s | Relevant `ProductChanged`; visibility | Revalidate scope; bounded batch DB fallback; never serve newly hidden items |
| **Availability hint** / inventory read model | `stockHint:v2:{tenant}:{warehouse}:{sku}` | L1 1s, L2 3s; *hint only* | `StockChanged`/`ReservationChanged` | Return "unknown" if source fails; ordering still verifies live stock |
| **Reserve/checkout stock** / transactional DB | **BYPASS authoritative cache** | Never rely on TTL for decisions | Source update transaction, emits hint events | If source cannot confirm, reject/wait with idempotent retry; never auto-approve |
| **Authorization decision** / policy service | Policy-dependent; usually **BYPASS** at sensitive guards | Short TTL is no revocation barrier | `RoleRevoked`, token/policy version if caching allowed | Fail closed; never grant access merely from cached allow |
| **Public recommendations** / read model | `rec:v3:{tenant}:{segment}:{locale}:{modelVersion}` | L1 30s, L2 3m; UX-bounded staleness | New model build, product hidden, policy change | May serve shorter list or prior list *safely filtered* |
| **Negative product lookup** / DB | `notfound:v2:{tenant}:{visibility}:{productId}` | 2–5s if contract permits | `ProductCreated`/`VisibilityChanged` | Redis/DB timeout does **not** mean `NOT_FOUND`; never cache failures |

**How to read this:** "L1 20s / L2 60s" states only the **two provider TTLs**—it does not mean responses stay accurate for 60s after a DB commit. Every row must specify the source origin timestamp, hard deadline, invalidation flow, and fallback behavior. For money, permissions, and inventory, **the transactional source** governs final decisions.

### 3.1. Extending the Matrix in Real Design Docs

In practice, include columns for: `owner`, `cacheName`, `schemaVersion`, `keyCanonicalization`, `valueProjection`, `nullPolicy`, `capacityBudget`, `expectedQPS`, `sourceTimeout`, `singleFlight`, `fallbackTTL`, `eventLagSLO`, `revisionSource`, `loadTestLink`, and `reviewDate`. Never cram all technical guarantees into an untestable "Key/TTL" summary cell.

### 3.2. The Matrix Is a Contract, Not a Single Config File

A good matrix row maps cleanly to Java `CachePolicy` objects, Redis TTL settings, Spring `CacheManager`, Caffeine builders, event consumers, runbooks, and automated tests. Never reduce it to **a list of seconds applied blindly**. Business contracts must be signed off first, then matched to provider mechanics capable of upholding them.

## 4. Designing the Key Column: Identical Keys Must Permit Sharing the Same Value

A cache key is more than a lookup address—it is an **isolation and identity boundary**. Omitting a single dimension can leak cross-tenant records, wrong currencies, mismatched pricing tiers, or incompatible schema versions.

### 4.1. Defining Identity and Representation

Public description:

~~~text
desc:v3:t:42:loc:vi:product:P123
~~~

Pricing tier entry:

~~~text
displayPrice:v5:t:42:cur:VND:tier:retail:product:P123
~~~

For search results, the key must cover **every predicate and ordering parameter**:

~~~json
{
  "tenant": "42",
  "scope": "public",
  "locale": "vi",
  "currency": "VND",
  "category": "ssd",
  "filters": {
    "brands": ["acme", "northstar"],
    "minPriceMinor": 500000
  },
  "sort": ["priceMinor:asc", "id:asc"],
  "page": 1,
  "size": 20,
  "querySchema": 4
}
~~~

A key such as `query:v4:sha256(canonicalDescriptor)` avoids excessive key lengths. Yet **hashing never fixes an incomplete descriptor**, and every serializer/normalization version needs clear versioning.

### 4.2. Canonicalization Rules

- Sort and deduplicate `brandIds` **only when order has no semantic meaning**; preserve order for ranked filters or sort clauses.
- Normalize defaults (`page=1`, `size=20`), currency/locale formatting, whitespace, case, and Unicode per domain rules.
- Encode delimited segments unambiguously; never concatenate raw `tenant + ":" + id` without escaping if inputs can contain `:`.
- Bump the key schema version whenever fields, sort logic, or serialization formats change.
- Never rely on default Java `toString()`, mutable request objects, or unstable hash codes for durable cache keys.
- Avoid putting raw PII or tokens into Redis physical keys and metrics; hashing alone does not guarantee privacy or anonymity.

### 4.3. Mandatory Isolation Test: Distinct Requests Must Never Share Keys

~~~text
Request A:
  tenant=42, currency=VND, tier=retail, product=P123
Request B:
  tenant=42, currency=USD, tier=retail, product=P123
Request C:
  tenant=99, currency=VND, tier=retail, product=P123
Request D:
  tenant=42, currency=VND, tier=partner, product=P123

Expected:
  key(A) != key(B)
  key(A) != key(C)
  key(A) != key(D)
~~~

Whenever these fields alter representation, key sharing becomes a correctness defect and potentially a data leak. Record the **key invariant** and corresponding tests in the matrix, not merely a prefix string.

### 4.4. Keys for Queries vs. Entities Have Different Dependency Domains

~~~text
query:v4:{tenant}:{filterHash}:{sortHash}:{page}
productCard:v5:{tenant}:{locale}:{currency}:{tier}:{productId}
~~~

If a single `ProductCard` appears in hundreds of queries, entity caching allows reuse. However, a price update can change **ordering or membership** of a query ID page: updating the entity cache alone does not invalidate affected queries. Mark **invalidation types: value, membership, order, count**.

### 4.5. Versioned Namespaces Aid Rollouts Without Freeing Memory

Switching from `v4` to `v5` ensures new readers ignore old entries. Yet `v4` keys can persist until TTL expiration or eviction, consuming memory. Always assign bounded TTLs and cleanup plans rather than assuming namespace versioning solves capacity budgets.

## 5. Designing the TTL Column: Age Origin, Hard Deadlines, and Stale Grace

### 5.1. Provider TTL Differs from Business Freshness

Three timestamps matter:

~~~text
T0 = sourceReadAt        (DB/search returns snapshot)
T1 = Redis L2 SET        (snapshot stored in shared tier)
T2 = Caffeine L1 PUT     (after Redis GET)
~~~

If Redis TTL is 60s from T1 and Caffeine TTL is 20s from T2, a Caffeine write at `T1 + 59s` could retain the snapshot until `T1 + 79s`. **If the business freshness budget is 60s from T0**, L1 violates the budget despite "shorter L1 TTL than L2."

Carry explicit metadata instead:

~~~java
record VersionedSnapshot<T>(
    T data,
    long sourceRevision,
    java.time.Instant sourceReadAt,
    java.time.Instant freshUntil
) {}
~~~

Before serving a cached entry, validate `now < freshUntil` against a consistent clock policy. When configuring per-entry expiration, compute the new entry's effective TTL as:

\[
TTL_{\text{effective}}
=\min(TTL_{\text{region}},\,freshUntil-now)
\]

If remaining lifetime ≤ 0, **neither publish nor serve it as fresh**. Provider TTLs can still expire earlier due to capacity eviction; that affects only hit rates and source load.

### 5.2. Distinguishing TTL Models

| Policy | Meaning | Risks to Evaluate |
| --- | --- | --- |
| `expireAfterWrite` (Caffeine) | Expires relative to last write/update | Loading from L2 can rejuvenate aging snapshots |
| `expireAfterAccess` (Caffeine) | Expires after idle interval without access | Hot keys can linger indefinitely without a hard deadline |
| Redis key TTL | `EX/PX` or manager entry TTL | Ordinary Redis `GET` does not reset TTL |
| Per-entry expiry | Variable duration tied to value/source deadline | Depends on provider API; test clock and duration bounds |
| Hard `freshUntil` | Business deadline stored inside snapshot | Must be checked at serve time, not only on put |
| Stale grace | Permits serving past fresh deadline under **approved conditions** | Forbidden for correctness-critical decisions |
| Negative TTL | Briefly caches confirmed absence | Newly created entities stay hidden until TTL or invalidation |

### 5.3. Selecting TTLs from Contracts and Metrics

Establish a business `freshnessBudget`, then measure:

1. Mutation frequency and which updates invalidate responses.
2. P95/p99 **event propagation lag** from commit to readers.
3. Cache reload latency and origin headroom when many keys expire.
4. Session duration, read/write ratios, and hot-key skew.
5. Memory costs and pre-TTL eviction likelihood.
6. Authority requirements: UI hints tolerate staleness; checkout permissions/stock do not.

Never choose a TTL simply because "Redis GET is fast"; a high Redis hit rate never proves prices or permissions are accurate.

### 5.4. Randomized TTL (Jitter) Against Synchronized Expiration

If hundreds of thousands of products warm up at deploy with an exact 60s TTL, they can expire simultaneously and cause a **cache stampede**. Where bounded staleness allows, pick a base TTL below the hard budget and add jitter:

~~~text
region TTL ceiling: 60s
actual TTL per key: 45s + random(0..10s)
max actual 55s <= hard deadline budget 60s
~~~

Jitter must never extend past `freshUntil`; always **cap by remaining source freshness**. Never use random TTL extensions to soften permission revocation or transactional guarantees.

### 5.5. Specify Exact Semantics When Remaining TTL ≤ 0

Zero or negative expirations behave differently across Redis commands and drivers, as well as Caffeine `Expiry` implementations. Define explicitly in the matrix: **remaining ≤ 0 -> do not cache and do not serve as fresh**, rather than passing a "0 TTL" hoping the provider interprets it favorably.

## 6. Designing Invalidation: From Business Mutations to Every Dependent Key

Source mutations do not notify caches automatically. **Invalidation** must state **which events**, **which dependent entries**, **which subscribers**, **when**, and **how missed events recover**.

### 6.1. Change Event to Cache Region Matrix

| Post-Commit Domain Event | Entity/Value Cache | Query/Page/Derived Cache | Risk if Omitted |
| --- | --- | --- | --- |
| `ProductDescriptionChanged` | `desc(product,locale)` | Public full-page cards containing description | Stale copy persists on pages |
| `PriceChanged` | `displayPrice(product,currency,tier)` | Price-filtered/sorted pages; promotion outputs | New price paired with old rank/eligibility |
| `CategoryChanged` | `categoryName`, `productCard` | Old and new category queries | Product remains under stale category |
| `ProductCreated` | Negative `notFound(product)` | Queries where new item qualifies | Cached empty/top lists omit new item |
| `ProductHidden` / `Deleted` | Product/entity + hint caches | Search/category/recommendation views | Disallowed or deleted item remains visible |
| `StockChanged` | Availability hints | Public lists filtered by availability | Stale UI hint; checkout must still validate |
| `RoleRevoked` | Cached authZ state if permitted | Scope-dependent projections/queries | Risk of unauthorized access |
| `PromotionChanged` | Price tier/discount outputs | Pricing cards, sorting/filtering | Conflicting displayed prices |
| `RecommendationModelPublished` | Model/segment caches | Versioned recommendation lists | Outdated recommendations keep serving |

### 6.2. Tracking Only IDs Present in a Cached Page Is Insufficient

Suppose a cached top-20-by-price page stores `[P101..P120]`. Product `P999` is absent from the page, yet a writer cuts `P999`'s price to the lowest in the catalog. **The top-20 page is now stale**, even though a reverse index of IDs inside that page does not contain `P999`.

Query invalidation therefore needs tenant/category buckets or tags, search index generations, conditional requerying, or short TTLs. Relying solely on `evict(productId)` fails to maintain accurate page membership and sort order.

### 6.3. Events Must Originate After Commit

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as Database
    participant O as Outbox relay
    participant I as Cache invalidator
    participant R as Redis L2
    participant L as Caffeine L1 pods
    W->>D: UPDATE product + INSERT outbox event
    D-->>W: COMMIT both
    O->>D: Read committed event
    D-->>O: PriceChanged(P123, revision=22)
    O->>I: Publish event (retry/idempotent)
    I->>R: DEL affected cache keys/regions
    I-->>L: Fanout invalidate/bump generation
    Note over I,L: Bounded delay acceptable, backed by reconciliation
~~~

An in-process `@TransactionalEventListener(AFTER_COMMIT)` helps avoid pre-commit leaks, yet remains **non-durable if the process crashes right after DB commit before publishing**. Transactional outbox or CDC closes that window when written inside the source transaction; consumers must still handle duplicates, reordering, lag, and Redis outages.

### 6.4. Late, Lost, or Duplicate Events

~~~text
T0: Source commits product revision 22.
T1: Source commits product revision 23.
T2: Consumer receives rev23 before rev22.
T3: Consumer processes rev22 late.
~~~

If a consumer **rebuilds and writes** cache payloads from event rev22, the cache regresses. Enforce revision watermarks, source reread guards, idempotent handlers, and out-of-order tests. Even unconditional `DEL` amplifies cache misses on duplicates—making source protection crucial under load.

### 6.5. Evicting Redis L2 Does Not Clear Caffeine L1 Across Pods

Each pod maintains independent Caffeine maps. A Redis L2 `DEL` or TTL expiration **does not automatically propagate** to pod-local memory. Options include:

- Fanning out domain events to every pod under a bounded propagation window.
- Redis client-side tracking if driver, topology, and reconnect semantics are thoroughly engineered.
- Short L1 TTLs capped by absolute `freshUntil`.
- Reading a trusted generation/revision marker where tighter bounds are needed.

Pub/Sub drops messages for offline pods, and a shared Redis Streams consumer group **load-balances messages across consumers** rather than broadcasting to every pod. Your matrix must specify **missed-event recovery**.

### 6.6. Evicting Before Commit Can Reload Stale Data

~~~text
Writer: UPDATE P123 v23 (uncommitted)
Writer: Cache DEL P123
Reader: MISS, SELECT reads committed v22, PUT v22
Writer: COMMIT v23
~~~

Analyze **invalidation timing relative to commit** alongside concurrent loader races. Post-commit invalidation reduces the window, though propagation lag remains; critical flows still require versioning/fencing or direct source checks at decision time.

### 6.7. Read–Invalidate–Put Can Still Resurrect Stale Data

~~~mermaid
sequenceDiagram
    participant A as Reader loader
    participant D as Database
    participant W as Writer
    participant C as Cache
    A->>D: SELECT P123
    D-->>A: v22
    Note over A: Pauses before cache.put
    W->>D: COMMIT P123 v23
    W->>C: Invalidate P123
    A->>C: Put v22 late
    Note over C: v22 reappears after invalidation
~~~

One defense uses a **revision floor or epoch token**: the loader captures the current generation prior to reading and publishes only if the generation remains unchanged. The check-and-put must be atomic with respect to invalidation updates; an unsynchronized `if (version == oldVersion) cache.put` still races. JVM-local guards also cannot defend against events that **haven't arrived yet or were dropped**.

### 6.8. Defining Invalidation Ownership

Include `eventOwner` and `cacheOwner` fields in the matrix. Catalog owns emitting `ProductChanged`; Pricing tracks price-rule dependencies; Search understands predicate and index generations; Platform operates Redis and CDN infrastructure. Never delegate "clear the cache" to a service unaware of all key variants—that creates elusive staleness bugs.

## 7. Designing Fallbacks: Cache Misses Differ from Untrusted Sources

Fallback logic is never a blanket `try Redis; catch Exception -> query DB`. During a Redis outage, routing thousands of concurrent requests straight to PostgreSQL **turns a cache outage into a database outage**. On strict paths, serving stale data can violate critical invariants.

### 7.1. Classify States Before Acting

~~~text
CACHE_HIT_FRESH       Scoped/schema-valid entry before freshUntil.
CACHE_HIT_STALE       Older entry present, business deadline passed.
CACHE_MISS            No valid entry exists in queried tier.
CACHE_UNAVAILABLE     Redis timeout, network, codec, or connection failure.
SOURCE_NOT_FOUND      Source confirmed entity absence within scope.
SOURCE_UNAVAILABLE    Source cannot respond reliably.
SOURCE_CONFLICT       Write/conditional update conflicted; handle per domain.
INVALIDATION_UNTRUSTED Pod lost fanout/reconnect tracking; L1 untrusted.
~~~

A Redis timeout is **not** a normal cache miss; a database timeout is **not** `NotFound`. Conflating these states leads systems to cache false "not found" results during outages or serve forbidden stale prices.

### 7.2. Failure Mode to Action Matrix

| Condition | Bounded-Stale Public Data | Checkout Price / Stock / Authorization |
| --- | --- | --- |
| L1 fresh hit, valid scope | Serve immediately | Advisory hint only; re-verify at source |
| L1 miss, L2 fresh hit | Serve; populate L1 with remaining TTL | Not valid commit authority |
| L2 miss | Single-flight / bounded batch load; cache if valid | Verify at transactional source |
| Redis timeout, source healthy | Bounded fallback with bulkhead/deadline | Bypass cache; query source per protocol with deadline |
| Source timeout, cache fresh | Serve within freshness contract | Never auto-confirm transaction |
| Source timeout, cache stale | Stale grace only if owner-approved | Fail closed / retryable error; idempotent writes |
| Pod loses fanout or reconnects | Clear/revalidate local cache; bounded refill | Never trust local allow/price/stock |
| Redis failover / replica lag | Check source revision if required; cap age | Authoritative DB transaction or reliable CAS |
| Entity genuinely missing | Short negative cache TTL if permitted | Return 404/deny per scope; distinguish from outages |
| Both cache and DB unavailable | Safe error or owner-approved stale grace | Never "succeed" using stale state |

The fallback column must state **exact response semantics** (e.g., HTTP 503/timeout, "price updating," cart shows advisory hint) plus concurrency and retry caps—not simply "fall back to DB."

### 7.3. Stale Grace Differs from Fresh TTL

~~~text
freshUntil = 10:00:30
staleGraceUntil = 10:01:00

10:00:20  -> fresh, normal serving allowed.
10:00:40  -> stale, allowed only on qualifying upstream failure
             when endpoint permits stale grace.
10:01:01  -> forbidden under this contract.
~~~

If an entry was **revoked for access**, **hidden by policy**, or poses unacceptable financial/legal harm if wrong, stale grace never applies even during outages. Grace does not assert accuracy—it is an explicit **owner-approved trade-off favoring availability over bounded staleness**.

### 7.4. Controlled Error Responses Are Valid Fallbacks

For `ReserveStock(sku, qty)`, if the database cannot verify and update stock, returning a retryable error per contract is vastly better than falsely confirming an order from a cached hint. Write commands require idempotency keys and status lookups so retries after timeouts never double-reserve.

### 7.5. Retry Budgets and Source Protection

~~~text
Cache miss -> DB query
  timeout=150ms
  max in-flight per domain=40
  single-flight per hot key
  retry=bounded (only if idempotent)
  circuit breaker / backoff / jitter
  source overload -> shed load or safe error
~~~

Numbers here are illustrative. Timeouts and retries must fit within a shared **end-to-end request deadline**; three layers each retrying 3 times can multiply source traffic drastically. Never apply blind retries to non-idempotent side effects.

## 8. Seven-Pass Workflow: From Use Cases to a Verifiable Cache Policy

Policy matrices fail when structured around database tables instead of **business flows**. Use seven structured passes:

### Pass 1 — Identify the Actual User or System Decision

Instead of one generic "Product cache" row, split by use case:

~~~text
U1: Browse catalog (public)
U2: View display price (by tenant/currency/tier)
U3: Checkout price validation
U4: Availability badge
U5: Reserve inventory
U6: Browse search/category results
U7: Evaluate role/permission
~~~

Product owners assign risk severity and acceptable **response staleness**. One entity can legitimately appear in multiple rows.

### Pass 2 — Locate the Source of Truth and Read/Write Patterns

For each use case, clarify:

- PostgreSQL primary, read replica, search index, external API, or derived read model?
- Which write commands drive meaningful mutations?
- Is there a reliable `sourceRevision`, `updatedAt`, or version ID?
- Do readers require a consistent snapshot across multiple tables or requests?
- What concurrency, throughput, timeout, and cost limits bind the source?

If reading from a lagging replica, a freshly cached item can be **new by cache write time yet stale relative to DB commits**. Measure age against true source recency, not merely when `repository.find(...)` returned.

### Pass 3 — Specify the Key Contract and Security Invariant

Define a canonical function mapping request/identity inputs -> cache key. Share keys **only** when callers are entitled to identical output. Test pairs differing in tenant, locale, currency, role, price tier, feature flags, and query predicates.

### Pass 4 — Set Freshness Budgets and Layer TTLs

Determine the business staleness budget first, then derive:

~~~text
source read/version metadata
  -> hard freshUntil
  -> optional staleGraceUntil
  -> L2 Redis max TTL (bounded by remaining freshness)
  -> L1 Caffeine max TTL (bounded by remaining freshness)
  -> HTTP browser/CDN TTL for public responses
~~~

HTTP `max-age`/`s-maxage` enables browsers and CDNs to serve responses **without reaching your application to check `freshUntil`**. Ensure HTTP freshness never exceeds business limits—or use versioned URLs and revalidation. Edge purges do not evict fresh browser copies.

### Pass 5 — Map Events That Invalidate Values or Result Sets

Trace write commands -> domain events -> entity keys -> query pages -> L1 pods/CDN. Records **absent from a cached page** can still alter its membership or order (e.g., a new item entering top-20). Where delivery is non-durable, combine TTL bounds with version reconciliation.

### Pass 6 — Define Fallbacks Across Every Failure State

Explicitly cover:

~~~text
cache miss
cache unavailable
fresh cache with source unavailable
stale cache with/without approved grace
source not-found
source timeout
invalidation stream untrusted
schema/key version mismatch
~~~

For each state, record the action, deadline, retry cap, client response, and **permitted payload**. Never write simply "fallback to DB."

### Pass 7 — Estimate Cost, Write Tests, Obtain Owner Sign-Off

A policy lacking tests for **cross-tenant key isolation**, **L2->L1 deadline preservation**, **DB rollbacks**, **dropped invalidations**, and **Redis outages** is not production-ready. Owners must formally accept stale windows, source surge budgets, and fail-closed conditions.

## 9. Split Large Matrices into Three Focused Tables

For larger systems, keep one **core policy summary** supported by two specialized sub-tables:

### 9.1. Canonical Cache Key Matrix

| Cache Name | Key Identity | Canonicalization | Projection / Scope | Version |
| --- | --- | --- | --- | --- |
| `productDescription` | tenant, locale, productId | Length-encode segments, normalize locale | Public description | v3 |
| `displayPrice` | tenant, currency, priceTier, productId | Uppercase currency; canonical tier ID | Display price, not checkout authority | v5 |
| `queryIdPages` | tenant, scope, filters, sort, page/cursor | Sort set filters, fill defaults, hash canonical descriptor | Ordered IDs + count, uniform visibility | v4 |
| `availabilityHint` | tenant, warehouse, sku | Canonical SKU and warehouse | Advisory UI hint | v2 |
| `negativeProductLookup` | tenant, visibility, productId | Same domain key encoder | Source-confirmed `NotFound` | v2 |

### 9.2. Event Dependency Matrix

| Mutation | Direct Keys | Derived Keys / Query Regions | Delivery Requirement |
| --- | --- | --- | --- |
| Product name | Description/card by ID | Full-page cards/search if name-sorted/filtered | Outbox + bounded lag |
| Price change | Price/card by tier/currency | Price-filtered/top-price pages | Outbox + revision floor |
| Product hidden | Product representation/negative | Category/search/recommendations | Fast propagation, fail closed at sensitive guards |
| New product | Invalidate negative cache | Query buckets including pages without prior ID | Query generation/region invalidation |
| Revoke role | Auth state | Scope-dependent projections | Authorization never relies on events alone |

### 9.3. Fallback & Operations Matrix

| Failure | Detection | Decision | Guard | Metric |
| --- | --- | --- | --- | --- |
| Redis timeout | Client exception/timeout | Bounded source load; not a MISS | Bulkhead/deadline | `cache_unavailable_total` |
| DB timeout, UI hint stale | Source timeout | Optional stale grace | Max age + endpoint allowlist | `stale_grace_served_total` |
| DB timeout, checkout | Source/transaction unavailable | Fail closed / retry later | Idempotency/transaction | `checkout_source_error_total` |
| Lost event listener | Connection/liveness state | Mark L1 untrusted; clear/revalidate | Generation token | `l1_untrusted_seconds` |
| Key/payload schema mismatch | Decoder/version check | Evict/reload safely | No false `NotFound`; retry budget | `cache_decode_error_total` |
| Mass eviction | Redis/Caffeine eviction telemetry | Rate-limit refills | Per-key single-flight | `db_load_after_eviction` |

### 9.4. Unified Registries Must Preserve Verifiable Semantics

Whether stored in a spreadsheet or policy registry, each cell must stay **machine- or test-verifiable**:

~~~text
Policy ID: CATALOG_DISPLAY_PRICE_V5
Owner: Pricing
Key: tenant + currency + priceTier + productId + schema V5
Fresh: sourceReadAt + 5s
L1: <= 2s; L2: <= 5s; both capped by freshUntil
Invalidate: PriceChanged, PromotionChanged, TierPolicyChanged
Fallback: source with 100ms deadline and bulkhead;
          if unavailable -> error/unknown price; no stale at checkout
Correctness test: tier isolation + version monotonic + outage
~~~

Explicit policy IDs and owners link requirements directly to code and dashboards, keeping **display pricing** distinct from **checkout pricing** even when amounts happen to match.

## 10. Storage Tiers and Read Paths: One Matrix Governing Multiple Layers

~~~mermaid
flowchart TD
    U["API request per use case"] --> C{"Caffeine L1 fresh and trusted?"}
    C -->|Yes| A["Return scoped projection"]
    C -->|No| R{"Redis L2 has fresh snapshot?"}
    R -->|Yes| P["Check source deadline/revision, populate L1"]
    P --> A
    R -->|MISS| S["Single-flight + bounded source loader"]
    R -->|UNAVAILABLE| F["Fallback decision per matrix"]
    S --> D{"Source response reliable?"}
    D -->|Yes| V["Validate scope/schema/deadline"]
    V --> W["Guarded publish to L2/L1"]
    W --> A
    D -->|No| F
    F --> G["Approved stale grace / safe error / bypass"]
~~~

This conceptual diagram shows the protocol; attaching `@Cacheable` to two independent `CacheManager` beans does not automatically create multi-level coordination or version guards. Every branch requires concrete provider code and runtime tests.

### 10.1. Caffeine L1

- Eliminates network hops for hot JVM-local reads.
- `maximumSize`/`maximumWeight` and `expireAfterWrite`/`expireAfterAccess` govern **Caffeine**.
- Pod A's L1 does not observe invalidations on Pod B without fan-out messaging.
- Heap size, GC behavior, mutable values, and per-key single-flight all influence p99.

### 10.2. Redis L2

- Shared across pods; key TTLs come from `EX/PX` or Spring Data Redis `RedisCacheConfiguration`.
- Server `maxmemory-policy` can evict keys before TTL; `noeviction` fails writes when full.
- Asynchronous replication/failover does not ensure monotonic revisions relative to PostgreSQL.
- Account for `GET`/`MGET` round trips, serialization, key prefixes, connection pools, and Cluster hash slots.

### 10.3. HTTP / CDN (Public Responses Only)

- Browser `max-age` and shared `s-maxage` operate independently of Caffeine and Redis TTLs.
- CDN purges cannot delete fresh responses cached inside browsers.
- `private`/`no-store` protects personalized payloads; never emit `public` on user/session-dependent output.
- ETag/304 saves bandwidth, not necessarily DB load if the origin builds the entity to validate ETag.

### 10.4. Source Layer

Sources include PostgreSQL primaries, read replicas, search indexes, and external APIs. Cache-miss paths must **propagate distinct outcomes**: found, not found, unavailable, forbidden, and conflict. Lagging replicas can make newly loaded values stale from the outset; include `sourceReadPolicy` (primary/replica/snapshot, revision floor, deadline) in your matrix.

### 10.5. Multi-Tier Caching Must Never Extend Source Lifetimes

Example:

~~~text
10:00:00  Source read v20, freshUntil 10:00:30.
10:00:25  Redis L2 GET v20; 5 seconds left.
10:00:26  Caffeine L1 puts v20 with expireAfterWrite=20s.
10:00:45  L1 TTL has not expired, yet sourceFreshUntil passed.
~~~

Readers must verify `freshUntil` at serve time, or providers must apply per-entry expiry ≤ 4 seconds. This is a core **freshness matrix rule** that setting `L1 TTL < L2 TTL` alone never enforces.

## 11. Encoding the Matrix as a Testable Java Policy Model

Instead of scattering hardcoded TTLs across service methods, define a **typed policy registry** for code review and automated validation:

~~~java
import java.time.Duration;
import java.util.Set;

enum CacheRegion {
    PRODUCT_DESCRIPTION,
    DISPLAY_PRICE,
    CATEGORY_LABEL,
    QUERY_ID_PAGE,
    AVAILABILITY_HINT
}

enum FailurePolicy {
    BOUNDED_SOURCE_LOAD,
    ALLOW_APPROVED_STALE_GRACE,
    FAIL_CLOSED
}

record DomainCachePolicy(
    CacheRegion region,
    String owner,
    Duration l1MaxTtl,
    Duration l2MaxTtl,
    Duration freshnessBudget,
    Duration staleGrace,
    int maxLocalEntries,
    Set<String> invalidationEvents,
    FailurePolicy failurePolicy
) {
    DomainCachePolicy {
        if (l1MaxTtl.isNegative() || l2MaxTtl.isNegative()
                || freshnessBudget.isNegative()
                || staleGrace.isNegative()) {
            throw new IllegalArgumentException("Negative duration");
        }
        if (maxLocalEntries < 0) {
            throw new IllegalArgumentException("Negative capacity");
        }
    }
}
~~~

These types are **application design patterns**, not built-in Spring Cache APIs. Production registries commonly add `keyStrategy`, `valueSchema`, `sourceConsistency`, retry budgets, `allowNegative`, `httpCachePolicy`, and `policyVersion`.

### 11.1. Sample Registry Keeping Use Cases Separate

~~~java
import java.util.Map;

Map<CacheRegion, DomainCachePolicy> policies = Map.of(
    CacheRegion.PRODUCT_DESCRIPTION,
    new DomainCachePolicy(
        CacheRegion.PRODUCT_DESCRIPTION, "Catalog",
        Duration.ofSeconds(20), Duration.ofSeconds(60),
        Duration.ofSeconds(60), Duration.ofSeconds(15),
        20_000, Set.of("ProductDescriptionChanged", "ProductHidden"),
        FailurePolicy.ALLOW_APPROVED_STALE_GRACE
    ),
    CacheRegion.DISPLAY_PRICE,
    new DomainCachePolicy(
        CacheRegion.DISPLAY_PRICE, "Pricing",
        Duration.ofSeconds(2), Duration.ofSeconds(5),
        Duration.ofSeconds(5), Duration.ZERO,
        30_000, Set.of("PriceChanged", "PromotionChanged"),
        FailurePolicy.BOUNDED_SOURCE_LOAD
    )
);
~~~

These are **illustrative configurations**; checkout pricing must never derive from `DISPLAY_PRICE`. Add unit tests ensuring every deployed region defines an owner, key contract, metric labels, failure policy, and event mappings.

### 11.2. Never Reduce a Policy Registry to a Mere TTL Enum

If a registry only tracks `Duration ttl`, teams still invent divergent error handling and invalidation behavior. Crucial fields include:

~~~text
policyId, owner, sourceOfTruth, useCase,
key schema & canonicalization, value projection & scope,
source freshness and staleness contract,
L1/L2/cache-manager configuration,
invalidation event and fanout/replay,
source fallback & timeout & retry budget,
metrics and fault-test requirements.
~~~

Whether maintained in Java, project YAML, ADRs, or internal config stores, its essence is a **verifiable contract**.

## 12. Java Key Builder Example: Scoped and Collision-Free

Illustrative key types:

~~~java
record PriceKey(
    String tenantId,
    String currency,
    String priceTier,
    String productId
) {}

final class PriceCacheKeys {
    static String physicalKey(PriceKey input) {
        return "displayPrice:v5:"
            + segment("tenant", input.tenantId())
            + segment("currency",
                      input.currency().toUpperCase(java.util.Locale.ROOT))
            + segment("tier", input.priceTier())
            + segment("product", input.productId());
    }

    private static String segment(String label, String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Missing " + label);
        }
        // Length-prefixed segments: unambiguous within one codec.
        return label + ":" + raw.length() + ":" + raw + "|";
    }
}
~~~

Length prefixing avoids segment ambiguity **within a single encoding and normalization rule**; note `String.length()` counts UTF-16 code units rather than Redis UTF-8 byte lengths. Across polyglot clients, standardize **UTF-8 byte length prefixing** or canonical binary hashing. What matters is a **cross-client contract**, not one specific string format.

### 12.1. Minimum Key Tests

~~~text
tenant "a:b" / ID "c" != tenant "a" / ID "b:c"
currency VND != USD when prices differ
tier retail != partner when prices differ
tenant 42 != 99
price key schema v5 != v4
same normalized input -> same key across pods/releases
~~~

Never treat a hashed key as a substitute for authorization. When payloads vary per user, explicitly evaluate whether per-user caching is safe or whether **avoiding shared caches** is cleaner.

## 13. Java Reader Skeleton: Distinguishing FRESH, MISS, UNAVAILABLE, and STALE

A major benefit of the matrix is forcing applications to **stop treating Redis errors as cache misses**. The sketch below isolates state classification from Redis drivers and Caffeine internals.

### 13.1. Snapshot and Lookup Result Types

~~~java
import java.time.Clock;
import java.time.Instant;

record CacheEnvelope<T>(
    T value,
    String scopeFingerprint,
    long sourceRevision,
    Instant sourceReadAt,
    Instant freshUntil,
    Instant staleGraceUntil
) {
    boolean isFresh(Instant now) {
        return now.isBefore(freshUntil);
    }

    boolean withinGrace(Instant now) {
        return now.isBefore(staleGraceUntil);
    }
}

sealed interface CacheLookup<T> {
    record Hit<T>(CacheEnvelope<T> snapshot) implements CacheLookup<T> {}
    record Miss<T>() implements CacheLookup<T> {}
    record Unavailable<T>(Throwable reason) implements CacheLookup<T> {}
}

interface DomainCachePort<T> {
    CacheLookup<T> read(String canonicalKey);
    void put(String canonicalKey, CacheEnvelope<T> value);
    void invalidate(String canonicalKey);
}

interface SourcePort<T> {
    // Returns snapshot with trustworthy source revision/timestamp on success.
    CacheEnvelope<T> load(String canonicalKey);
}
~~~

These interfaces express **application contracts**, not built-in Spring abstractions. `Miss` means no entry existed; `Unavailable` means **cache lookup could not be trusted**. Concrete `SourcePort` implementations must separate confirmed not-found from timeouts/errors rather than returning `null` indiscriminately.

### 13.2. Policy-Driven Read Flow Pseudocode

~~~text
read(useCase, key, requestDeadline):
    policy = policyRegistry.require(useCase)
    validate key scope and request authorization
    snapshot = L1.getIfPresent(key)

    if L1 is trusted AND snapshot fresh AND scope matches:
        return snapshot.value

    try L2 GET(key), within cache timeout:
        if L2 snapshot fresh + matching scope/schema:
            publish L1 with remaining source TTL (guarded)
            return snapshot.value
        if L2 missing:
            continue to source
        if L2 unavailable:
            apply policy-defined fallback path

    singleFlight(key) with deadline and source bulkhead:
        sourceResult = source.load(key)
        if authoritative not-found:
            optionally cache negative value only if policy allows
        if source unavailable:
            serve approved stale grace ONLY if retained copy
            is still within grace and request allows stale;
            otherwise safe error
        validate snapshot scope/schema/revision/freshUntil
        conditionalPublish to L2 and L1 (no stale fill)
        return snapshot.value

    if cache/schema/source state uncertain:
        do not silently convert to empty/not-found/success
~~~

**Stale grace copies must still exist to be served.** If a provider evicts the key right at `freshUntil`, nothing remains to return during grace; retain entries until `staleGraceUntil` (or keep a bounded stale store) while **checking `freshUntil` on every normal read**. Grace cannot exist on paper alone.

### 13.3. Illustrative Java Orchestration

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

final class PolicyAwareReader<T> {
    private final DomainCachePort<T> cache;
    private final SourcePort<T> source;
    private final Clock clock;

    PolicyAwareReader(
        DomainCachePort<T> cache,
        SourcePort<T> source,
        Clock clock
    ) {
        this.cache = Objects.requireNonNull(cache);
        this.source = Objects.requireNonNull(source);
        this.clock = Objects.requireNonNull(clock);
    }

    T readFresh(String key, String expectedScope) {
        Instant now = clock.instant();
        CacheLookup<T> result = cache.read(key);

        if (result instanceof CacheLookup.Hit<T> hit) {
            CacheEnvelope<T> item = hit.snapshot();
            if (!expectedScope.equals(item.scopeFingerprint())) {
                throw new SecurityException("Invalid cache scope");
            }
            if (item.isFresh(now)) {
                return item.value();
            }
        }

        if (result instanceof CacheLookup.Unavailable<T> unavailable) {
            // Do not misclassify Redis error as a cache miss.
            throw new CacheProviderUnavailableException(
                unavailable.reason()
            );
        }

        // Minimal load path; production requires single-flight,
        // bulkhead, request timeout, and retry budget.
        CacheEnvelope<T> loaded = source.load(key);
        if (!expectedScope.equals(loaded.scopeFingerprint())) {
            throw new SecurityException("Invalid source scope");
        }
        if (!loaded.isFresh(clock.instant())) {
            throw new ExpiredSourceSnapshotException();
        }

        // Production: put-if-version-current and cap TTL by remaining
        // freshUntil to avoid stale refills across interleaved events.
        cache.put(key, loaded);
        return loaded.value();
    }
}
~~~

`CacheProviderUnavailableException` and `ExpiredSourceSnapshotException` are **custom domain exceptions**. This skeleton covers **fresh-only** semantics and deliberately avoids swallowing exceptions or simulating complete multi-tier grace handling. Do not deploy it verbatim assuming atomic version guards already exist—the `put-if-version-current` note marks **functionality you must implement and test**.

### 13.4. Why Never Write `catch (Exception) { return stale; }`?

Exceptions span distinct root causes:

- Redis timeouts, serialization corruption, or TLS/auth failures.
- Key scope mismatches or schema incompatibilities.
- Source permission denials or data integrity errors.
- Business conflicts during checkout.

Only an **explicitly allowlisted set of origin/infrastructure errors** may activate stale grace, and only on eligible use cases. Blanket catches mask security and integrity faults. Use typed failures, deadlines, categorized telemetry, and bounded retries.

### 13.5. Atomic Publication Must Respect Domain Versioning

An invalidation event delivered mid-load can be overwritten by a delayed `cache.put`. Prevent that race:

~~~text
On loader start:
    capture generation G for key K.

On invalidation(K):
    atomically increment generation(K), evict K.

On load complete:
    atomically check generation(K)==G
    and sourceRevision >= known floor(K)
    before publishing snapshot.
~~~

With Redis L2, check-and-put typically needs a transaction or Lua script touching **colocated hash-slot keys**, keeping version floors independent of the evicted entry. In-JVM gates must manage lifecycle cleanly to prevent leaks or ABA bugs. Blocking stale fills **after observed invalidations** still does not confer strict read-your-writes if events arrive late or drop.

## 14. Configuring Spring Cache, Caffeine, and Redis to Match the Matrix

Spring `@Cacheable` declares **when caching wraps a call**, whereas TTL, eviction, and serialization depend on **provider capabilities**. Identical annotations do not give Caffeine, Redis, and `ConcurrentMapCache` identical runtime semantics.

### 14.1. Two Caffeine Regions with Different TTLs

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.List;
import org.springframework.cache.Cache;
import org.springframework.cache.caffeine.CaffeineCache;
import org.springframework.cache.support.SimpleCacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class LocalCachePolicyConfiguration {
    @Bean("localCacheManager")
    SimpleCacheManager localCacheManager() {
        Cache descriptions = new CaffeineCache(
            "productDescription",
            Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(20))
                .recordStats()
                .build()
        );

        Cache prices = new CaffeineCache(
            "displayPrice",
            Caffeine.newBuilder()
                .maximumSize(30_000)
                .expireAfterWrite(Duration.ofSeconds(2))
                .recordStats()
                .build()
        );

        SimpleCacheManager manager = new SimpleCacheManager();
        manager.setCaches(List.of(descriptions, prices));
        return manager;
    }
}
~~~

This is **pod-local L1**: every pod holds independent caches. Caffeine enforces TTL locally; `@CacheEvict` on pod A leaves pod B untouched, and `maximumSize` caps entries per cache instance rather than cluster-wide.

### 14.2. Per-Region Redis TTL via `RedisCacheManager`

~~~java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Bean("sharedRedisCacheManager")
RedisCacheManager sharedRedisCacheManager(RedisConnectionFactory factory) {
    RedisCacheConfiguration defaults =
        RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofSeconds(30))
            .disableCachingNullValues();

    return RedisCacheManager.builder(factory)
        .cacheDefaults(defaults)
        .withInitialCacheConfigurations(Map.of(
            "productDescription",
            defaults.entryTtl(Duration.ofSeconds(60)),
            "displayPrice",
            defaults.entryTtl(Duration.ofSeconds(5))
        ))
        .build();
}
~~~

This demonstrates standard APIs; align **Spring Data Redis versions, serializers, key prefixes, null handling, and Redis Cluster topology** with your actual project. Server `maxmemory-policy` lives in Redis configuration, not `entryTtl`, and direct `StringRedisTemplate#set` calls do not automatically inherit `RedisCacheManager` TTLs.

### 14.3. Having Two Managers Does Not Create L1->L2 Tiering

~~~java
@Cacheable(
    cacheManager = "localCacheManager",
    cacheNames = "productDescription",
    key = "@domainCacheKeys.description(#tenant, #locale, #id)"
)
public ProductDescription description(
    String tenant, String locale, String id
) {
    return repository.loadDescription(tenant, locale, id);
}
~~~

`@domainCacheKeys` here references an application bean. This annotation queries **`localCacheManager` only**—it does not fall through to `sharedRedisCacheManager`, broadcast invalidations across pods, or inspect `sourceRevision`. True L1+L2 requires an explicit `Cache` coordinator/adapter or service-level orchestration; multiple managers also invite misconfiguration if an annotation omits `cacheManager` and picks the wrong one.

### 14.4. `@CacheEvict` Is Application-Driven Invalidation

~~~java
@CacheEvict(
    cacheManager = "localCacheManager",
    cacheNames = "productDescription",
    key = "@domainCacheKeys.description(#tenant, #locale, #id)"
)
public void invalidateDescription(
    String tenant, String locale, String id
) {
    // Spring proxy executes eviction per default policy.
}
~~~

`@CacheEvict` performs **active invalidation**, unlike Caffeine `maximumSize` or Redis maxmemory evictions. It does not fire when another service updates the database; callers must route through the proxy or event listener. Its default `beforeInvocation=false` evicts after normal method return per interceptor order—which **does not guarantee execution after DB `COMMIT`**.

### 14.5. Per-Entry TTL and Cacheable Nulls

When business `freshUntil` varies per record, fixed region TTLs fall short: implement **variable provider expiry** or validate deadlines at read time. Standard Spring `@Cacheable` exposes no universal per-entry TTL attribute across providers. Null caching semantics also differ; keep source-confirmed `NotFound` distinct from Redis/DB timeouts so outages never write negative entries.

### 14.6. Self-Invocation and `sync=true`

Calling `this.description(...)` inside the same Spring bean in proxy mode bypasses caching advice altogether. `@Cacheable(sync=true)` coalesces concurrent single-key loads within supported providers, yet **never acts as a distributed lock across 8 pods**. Source fallback paths still require bulkheads, timeouts, and cross-pod coalescing where needed.

## 15. Event-Driven Invalidation, Transactions, and Failure Windows in the Matrix

A matrix cannot end at "invalidate on `ProductChanged`." Document **when `ProductChanged` is emitted**, whether events can drop, which tiers get cleared, and how late loaders are prevented from overwriting invalidations.

### 15.1. Commit -> Event -> Cache Sequence

~~~text
BEGIN DB TRANSACTION
    UPDATE product SET price_minor = :newPrice,
                       revision = revision + 1
    INSERT INTO outbox(event_id, aggregate_id, revision, payload)
COMMIT (both product update and outbox row succeed or roll back together)

Asynchronous relay:
    reads committed outbox rows
    publishes event with retry/backoff

Invalidator:
    validates event version/tenant
    invalidates displayPrice and affected query caches
    fans out to all local L1 consumers or bumps generation
    records metrics and reconciliation status
~~~

Never update Redis before DB commit and treat it as durable state; an early `@CachePut` before a rollback leaks **uncommitted values**. Where read-your-writes is required, carry a writer revision token or bypass caches briefly post-write.

### 15.2. Event Ordering and Invalidation Scope

Include enough metadata to determine affected scopes without embedding unnecessary PII:

~~~json
{
  "eventId": "evt-123",
  "type": "ProductPriceChanged",
  "tenantId": "42",
  "productId": "P123",
  "sourceRevision": 23,
  "changedFields": ["priceMinor", "promotionGroup"],
  "before": {"categoryId": "ssd"},
  "after": {"categoryId": "ssd"}
}
~~~

When mutations change tier pricing, currencies, or category assignments, the invalidator must clear all impacted variants or advance a shared policy generation. Events carrying only `productId` cannot identify which category query cache lost that item.

### 15.3. Event Delivery Is At-Least-Once or Best-Effort, Not a Shared Transaction

Outbox relays deliver **at-least-once** across retries, making duplicates normal. Pub/Sub drops events for offline pods, and Streams consumer groups partition messages unless configured per pod. There is no default atomic transaction uniting PostgreSQL commits, Redis `DEL`, and Caffeine evictions fleet-wide.

Policies must therefore include:

- `maxEventLag` thresholds and alerts.
- Bounded residual staleness when events lag or drop.
- Monotonic revision/generation checks where ordering matters.
- Reconnect reconciliation (clearing or revalidating L1).
- Retries, dead-letter handling, and operator runbooks when invalidators stall.

### 15.4. TTL Is a Safety Net, Not Post-Commit Proof

If an event is lost, L1 TTL plus hard `freshUntil` bounds how long a **cached snapshot** stays valid. Yet TTL measured from source read **cannot cap staleness relative to writes** if the loader read a lagging replica or ignored `sourceRevision`. Strict contracts require revision checks and appropriate read routing.

### 15.5. Region-Wide Clearing and Version Generations

Invalidating millions of keys on a catalog-wide repricing causes a miss storm. Including `pricePolicyGeneration` in keys avoids mass `DEL`:

~~~text
displayPrice:v5:t42:gen83:curVND:tierRetail:P123
~~~

Readers obtain the current generation under contract. Advancing the generation immediately orphans **stale keys from new lookups**, though expired entries still occupy RAM until TTL/eviction. If the generation marker lives solely in an evictable or async-replicated Redis key, monotonicity can regress—store critical watermarks durably.

## 16. Negative Caches, Empty Results, and Hidden Records

A subtle bug is collapsing `not found` into `source error`.

### 16.1. Three Distinct States

~~~text
FOUND(P123)     -> Source holds entity matching caller scope.
NOT_FOUND(P123) -> Source confirms entity absent or invisible
                   under policy and scope; keep reasons distinct if needed.
UNAVAILABLE     -> Cannot conclude due to DB/Redis/search failure.
~~~

If `findById` times out, returns `null`, and `@Cacheable` caches `null` for 5 minutes, users receive `404` long after the database recovers—a severe **semantic fallback defect**.

### 16.2. Short Negative TTLs and Creation Invalidations

~~~text
T0: DB confirms P999 absent in tenant 42.
T1: Cache NOT_FOUND(tenant=42, P999) TTL=3s.
T2: Writer creates P999, DB commits.
T3: ProductCreated invalidates the negative key.
~~~

When events drop or lag, short negative TTLs cap stale absences. Beware caching visibility denials under a shared `public` key—otherwise a newly authorized principal may keep receiving `NOT_FOUND`. Scope negative keys strictly or skip negative caching on permission-sensitive lookups.

### 16.3. Empty Queries Also Carry Dependencies

If `category=ssd, brand=newbrand` returns `[]` at T0 and a matching item is inserted at T1, the cached empty result is stale despite having zero IDs to track. `ProductCreated` must invalidate matching **query predicates/pages**, or empty results need tightly bounded TTLs.

### 16.4. Hidden or Deleted Items Must Never Stay Exposed via Stale Grace

When an item is hidden for policy reasons, an older cached ID list may still reference it. Serving stale entity details to pad a 20-item page exposes forbidden items. Enforce visibility verification and requery or error safely; never allow stale grace to defeat access rules.

### 16.5. Restrict Stale Grace to Eligible Payload Classes

Avoid `staleGrace=30s` on `NOT_FOUND` if newly created records require rapid visibility, and never enable grace universally across all prices. Distinguish **grace-eligible classes** (positive snapshots, public descriptions, UI hints) from **grace-forbidden classes** (cached authZ grants, committed stock, payment outcomes, security revocations).

## 17. Capacity, Eviction, and Stampede Protection Belong in the Matrix

TTL governs staleness ceilings; **capacity and eviction** govern whether entries survive until TTL. Caffeine `maximumSize` and Redis `maxmemory` routinely evict active items early.

### 17.1. Tiered Memory Budgeting

Assume:

- 8 pods running Caffeine, holding up to 30,000 `ProductCard`s each.
- Each immutable `ProductCard` retains roughly **1 KiB in heap measurements**.
- Redis holds 200,000 serialized `ProductCard`s averaging **0.8 KiB** excluding overhead.

Rough payload estimates:

\[
M_{\mathrm{L1,perPod}} \approx 30.000 \times 1\text{ KiB}
\approx 29,3\text{ MiB}
\]

\[
M_{\mathrm{Redis,payload}} \approx 200.000 \times 0,8\text{ KiB}
\approx 156,3\text{ MiB}
\]

**Never size Redis `maxmemory` or JVM heaps from raw payloads alone**: add key bytes, object headers, allocator overhead, fragmentation, Redis metadata, replication buffers, GC headroom, and all other regions. Retaining bloated JPA graphs instead of compact DTOs multiplies heap footprint.

### 17.2. Stagger Expirations to Avoid Waves

Warming 100,000 keys at deploy with an identical 60s TTL triggers synchronized expiration waves. Add jitter **strictly within `freshUntil`**. Use per-JVM `singleFlight` for hot keys, keeping in mind that an L2 miss across 8 pods still emits up to 8 source loads without cross-pod coordination.

### 17.3. Linking Capacity Symptoms to Policy Adjustments

| Symptom | Likely Cause | Policy Adjustment to Evaluate |
| --- | --- | --- |
| Falling L1 hits, rising Redis GETs | Caffeine `maxSize` too small or poor admission | Tune weight/size or shrink DTO projection |
| Rising Redis `evicted_keys` | `maxmemory` pressure or noisy neighbor region | Expand capacity or isolate workloads |
| Periodic DB QPS spikes | Synchronized TTLs, full-region purges, cold starts | Add TTL jitter, targeted invalidation, single-flight |
| Higher JVM GC p99 | Oversized payloads or mutable graphs | Use immutable DTOs, cap weights, bound regions |
| Invalidations exceed reads | Coarse event scope or write-heavy entity | Narrow tags/scope or drop cache region |
| High hit ratio with stale outputs | Broken TTL, freshness origin, or event path | Fix correctness contract; hit ratio is misleading |

### 17.4. Prevent Multi-Layer Retry Storms

~~~text
API retries 3x
  Redis client retries 3x
    DB loader retries 3x
=> severely amplifies failure load
~~~

Enforce a **shared end-to-end retry budget** limited to idempotent reads, backed by jittered backoff, circuit breakers, and bulkheads. Shedding load with clean errors beats collapsing the source.

### 17.5. Stale Grace Requires Explicit Entry Retention

If `freshUntil=10:00:30` and `staleGraceUntil=10:01:00`, serving stale fallbacks after 10:00:30 requires **retaining entries until 10:01:00** within capacity limits. Letting Redis/Caffeine delete the key at 10:00:30 leaves nothing to fall back to; retaining until 10:01:00 demands strict `freshUntil` enforcement on healthy reads.

## 18. Measuring Every Matrix Column: Hit Ratios Tell Only Part of the Story

Effective policies monitor **freshness, correctness, hit/miss breakdowns, origin load, and failure modes** together. Seeing `Redis hit rate = 99%` proves neither accurate values nor good tail latency.

### 18.1. Tiered and Per-Region Dashboards

| Area | Metrics / Traces | Operational Question |
| --- | --- | --- |
| **Key** | Schema version, cache name, scope mismatch count | Are tenant/locale/currency variants isolated? |
| **L1 Caffeine** | Hits/misses, estimated size, evictions, heap/GC | Is local caching cutting network calls safely? |
| **L2 Redis** | GET/MGET QPS, bytes, hits/misses, expired/evicted keys, p99 | Is L2 offloading the DB within memory bounds? |
| **TTL / Freshness** | Served snapshot age, `freshUntil` violations, early evictions | Do any responses breach business deadlines? |
| **Invalidation** | Commit-to-apply event lag, handler lag, fanout errors, version rejects | Are pods converging within SLA? |
| **Fallback** | L1->L2->source transitions, cache unavailable, grace serves, safe errors | Do outage behaviors match the contract? |
| **Source** | DB QPS, batch sizes, active connections, timeouts/retries | Do cache losses trigger source spikes? |
| **Correctness** | Price mismatches, stale authZ incidents, wrong query sorts | Are bugs hiding behind high hit rates? |
| **User Impact** | HTTP p50/p95/p99, error rates, end-to-end freshness | Are users seeing faster, accurate data? |

Stick to low-cardinality metric labels (`cacheRegion`, `tier`, `policyVersion`, `failureCategory`, `deploymentZone`). Never emit raw user IDs, unbounded tenant IDs, PII, full keys, or tokens into metrics; use sampled traces or secured logs for key-level debugging.

### 18.2. Compute Conditional Hit Rates Correctly

Suppose:

- `R = 1,000` catalog reads/s.
- `H_1 = 80%` L1 hit rate across all endpoint requests.
- `H_2 = 90%` Redis L2 hit rate **conditional on L1 misses**.

Assuming one logical key per request and excluding retries, refreshes, and background loads:

\[
\mathrm{SourceLoads/s} \approx
R(1-H_1)(1-H_2)
= 1.000 \times 0,2 \times 0,1
= 20
\]

This is an **analytical estimate**, not an observed invariant: single-flight coalesces concurrent misses, whereas retries or multi-query search pages amplify DB load. Always measure **actual source loader invocations and SQL queries**.

### 18.3. Event Propagation Lag Is Not Response Age

~~~text
sourceCommitAt     = 10:00:00.000
outboxPublishedAt  = 10:00:00.008
L2InvalidatedAt    = 10:00:00.015
L1HandlerAppliedAt = 10:00:00.025
~~~

Even with a 25 ms L1 event lag, reads during those 25 ms still observe the prior value. Meanwhile, `freshUntil` tracks from source read, and HTTP/CDN `Age` measures representation age. Account for clock skew with correlation IDs, synchronized clocks, or versioned synthetic probes instead of trusting raw cross-host millisecond differences.

### 18.4. Automated Circuit Guards for Policy Breaches

Define actionable triggers:

~~~text
if invalidation_listener_missing:
    mark L1 untrusted; clear or version-revalidate

if revision_regression_observed:
    stop publishing lower revision, investigate source/failover

if stale_response_budget_violated:
    bypass risky cache route / shorten allowed freshness
    according to incident runbook

if fallback DB concurrency exceeds budget:
    shed load; do not increase retries
~~~

Source owners and SREs should calibrate thresholds together. Lengthening TTLs solely to cut DB QPS during staleness incidents worsens correctness bugs; prefer batching, coalescing, source scaling, or better read models.

### 18.5. Measure Broad-Invalidation Blast Radius

A single product edit purging 50,000 query keys can generate more Redis writes and DB reloads than the cache ever saved. Track:

- `evictedQueryKeysPerDomainEvent`.
- Coalescing efficiency during fan-out spikes.
- Source loader count per invalidated hot key.
- Post-invalidation p99 and error spikes.
- Residual stale windows on offline or slow pods.

If write/invalidation rates exceed read savings on a region, **remove caching there** or switch to a better read model.

## 19. Policy Verification Suite: Test the Matrix, Not Just Methods

These test cases define **Given -> When -> Expect** scenarios proving every column of the matrix using JUnit 5, Caffeine `FakeTicker` / test `Clock`, isolated Redis/Testcontainers, and simulated event buses—never production.

### 19.1. Test A — Key Isolation Across Tenant, Currency, and Tier

~~~text
Given product P123 has prices varying by tenant/currency/tier.
When  generating keys for tenant42/VND/retail,
      tenant42/USD/retail,
      tenant42/VND/partner,
      tenant99/VND/retail.
Then  all keys representing distinct payloads must differ.
And   equivalent normalized inputs must yield identical keys.
~~~

Include delimiters, Unicode, nulls/defaults, and schema versions to confirm zero collisions. Treat this as a **security boundary test**, not a trivial formatting check.

### 19.2. Test B — Freshness Propagation Across Redis L2 and Caffeine L1

~~~text
T0 source read v20; freshUntil = T0 + 30s.
T+25s Redis serves snapshot v20.
T+26s Caffeine L1 populates v20.
T+31s request reads from Caffeine.

Assert:
  Do not serve v20 as fresh even though Caffeine expireAfterWrite(20s)
  has not elapsed; reload/revalidate or apply fallback policy.
~~~

Verify absolute age from `sourceReadAt` using deterministic test clocks rather than testing only initial put TTLs.

### 19.3. Test C — Capacity Eviction Independent of Expiration

~~~text
Caffeine maximumSize = 100, expireAfterWrite = 60s.
Insert 10,000 distinct keys in lab under capacity pressure.
Assert: cache evicts entries before 60s and memory stays bounded.
Do not assert exact victim ordering unless provider contract says so.
~~~

Run corresponding Redis `maxmemory-policy` tests in isolated containers; never run `FLUSHALL` against shared instances.

### 19.4. Test D — Rolled-Back Writes Never Publish New Revisions

~~~text
Given DB revision20, cache revision20.
When  writer starts transaction modifying revision21 then ROLLBACKs.
Then  DB remains revision20 and cache never exposes revision21
      as committed state.
~~~

Pre-commit eviction wastes misses; pre-commit `@CachePut` followed by rollback corrupts correctness.

### 19.5. Test E — Commit, Outbox, and Multi-Pod Fan-Out

~~~text
Given pods A/B/C hold ProductDescription(P123) revision20.
When  writer commits revision21 + outbox event.
Then  relay publishes event; L2 and affected L1s invalidate
      or revalidate within the event-lag contract.
And   requests past the consistency barrier never see revision20.
~~~

Test Pod C **offline during dispatch**: on non-replaying buses, reconnect must mark L1 untrusted, flush/revalidate, or verify version tokens—never measure subscriber connectivity alone.

### 19.6. Test F — Read–Invalidate–Put Race

~~~text
1. Loader A SELECTs P123 revision20; pauses before put.
2. Writer commits revision21; invalidation handler completes.
3. Resume A.
4. Assert A fails to publish revision20 into the new generation/key.
5. Verify bounded retries without infinite spin during rapid updates.
~~~

Use deterministic barriers/latches instead of flaky `Thread.sleep` calls, testing both Redis conditional writes and L1 publishing.

### 19.7. Test G — Redis Unavailable Must Not masquerade as MISS

~~~text
CachePort.read throws/returns UNAVAILABLE on Redis timeout.
Source healthy, policy permits bounded loading:
  fallback enforces source concurrency and deadline caps.

Source also unavailable:
  public description uses stale grace only if retained and allowed;
  checkout/authorization never succeeds on cached grants.
~~~

Assert exact **DB query counts**, not just HTTP status codes. Unbounded `catch -> DB` handlers fail resilience validation.

### 19.8. Test H — Negative Caching and Creation Events

~~~text
T0 DB confirms P999 NOT_FOUND in tenant42.
T1 Cache negative key TTL 3s.
T2 Writer creates P999 and commits.
T3 ProductCreated invalidates negative key.
T4 Reader observes P999 per contract.

Separately:
  DB timeout at T0 -> must NOT cache NOT_FOUND.
~~~

Where access controls hide items, verify negative entries never obscure visibility once permissions are granted.

### 19.9. Test I — Query Membership Beyond Contained IDs

~~~text
Cached top-20-by-price query holds P101..P120.
P999 starts outside top-20; writer drops P999 price into top-20.
Assert:
  Query page invalidates/rebuilds per price predicate.
  Evicting entity P999 alone is INSUFFICIENT.
~~~

This high-value regression test protects both full-page caches and ordered ID lists.

### 19.10. Test J — Replica Lag Masked by Recent Cache Reads

~~~text
DB primary commits revision21.
Replica still serves revision20; reader caches replica snapshot.
Even if cache SET just occurred:
  where contract mandates revision>=21,
  reader must revalidate, bypass, or refuse v20.
~~~

A newly stamped `sourceReadAt=now` from a lagging replica proves nothing about primary state. Encode explicit endpoint consistency contracts into tests.

### 19.11. Test K — Broad Invalidation and Stampede Control

~~~text
Given 8 pods, each holding 2,000 hot keys.
When a pricing policy update invalidates the entire price region.
Then:
  Redis/Caffeine misses spike yet DB max concurrency stays within budget.
  Per-key single-flight, bounded retries, and rate-limited warmup operate.
  Never emit 16,000 simultaneous DB queries.
~~~

Measure origin QPS, p99, Redis bandwidth, and hot-set recovery time rather than merely checking whether invalidation fired.

### 19.12. Test L — Stale Grace Retention and Hard Cutoffs

~~~text
Snapshot public description:
    freshUntil = 10:00:30
    staleGraceUntil = 10:01:00

Source outage at 10:00:40:
    Stale allowed only if snapshot retained
    and endpoint policy permits grace.

At 10:01:05:
    Must NOT serve expired grace snapshot.

For checkout permission:
    Grace must NEVER grant access or approve transactions.
~~~

Confirm retention actually keeps payloads alive until `staleGraceUntil` rather than purging at `freshUntil`.

### 19.13. Test M — Serializer and Key Version Mismatch

~~~text
Redis holds schema v3 payloads.
Upgraded pod expects schema v4 with a new required field.
Decoder hits schema mismatch.

Assert:
    Never return incomplete v3 objects as valid v4.
    Never convert schema errors into NotFound.
    Execute bounded reload/repopulate under namespace v4.
~~~

Essential for mixed-version rolling deployments.

### 19.14. Test N — TTL Never Substitutes for Authorization Revocation

~~~text
T0 User has permission to view P123.
T1 Cached allow/visibility snapshot exists.
T2 Admin revokes permission and commits.
T3 User invokes sensitive endpoint.
Assert:
    Authorization source/role-version check enforces policy.
    Cached allow TTL alone never authorizes access.
~~~

Where authZ caching is permitted, verify revocation barriers and version checks explicitly—tiny TTLs are not a security architecture.

### 19.15. Test O — Tiered Load and Fault Benchmark

Assuming `R=10,000 requests/s` with one key per request, compare **no cache**, Caffeine L1 alone, and Caffeine + Redis L2 under identical workloads:

~~~text
measure:
    L1 hit/miss
    Redis L2 hit conditional on L1 miss
    source loader calls and database SQL QPS
    API p50/p95/p99
    stale budget violations
    heap/GC, Redis memory/evictions

fault injection:
    Redis unavailable
    event consumer disconnected
    source timeout
    mass invalidation
~~~

Declare success only when **both performance and correctness** pass; fallback paths that trigger only during outages must still pass automated checks.

## 20. Hands-On Exercise: Completing a Policy Matrix for an E-Commerce System

### 20.1. Requirements

System profile:

- 8 Spring Boot pods, per-pod Caffeine and shared Redis.
- PostgreSQL primary owns products, prices, and inventory; a search index handles queries.
- 50,000 products; 2,000 hot products receive 75% of reads.
- Browse descriptions accept brief staleness; display prices need tighter freshness.
- Checkout prices and stock must never rely on cached UI hints.
- Tenant isolation and private discount confidentiality are mandatory.
- The DB tolerates a fixed SRE-defined concurrent read budget.
- `ProductChanged` outbox events are written transactionally; relay delivery may lag or duplicate.

These are **lab assumptions**, not commitments of any production system.

### Task A — Choose the Right Matrix Granularity

Create **six distinct rows** covering:

1. Public catalog product description.
2. Display price by currency and tier.
3. Paginated search ID results with filters and sorting.
4. Availability badge/hint.
5. Checkout inventory reservation.
6. Authorization check following role revocation.

If a stakeholder proposes one "Product TTL 60s" row covering all six, identify at least **three business failures** it would cause.

### Task B — Complete the Key Matrix

Fill out:

| Policy ID | Scope | Canonical Key Fields | Projection | Negative Example |
| --- | --- | --- | --- | --- |
| `CATALOG_DESCRIPTION` | Public per tenant/locale | tenant, locale, productId, schema | Public description | Product absent |
| `PRICE_DISPLAY` | Price tier/currency | tenant, tier, currency, productId, schema | Display price | Never cache errors as zero price |
| `SEARCH_PAGE` | Tenant/visibility/filters | tenant, scope, filters, sort, page/cursor | IDs/count/cursor | Empty queries carry distinct TTL |
| `STOCK_HINT` | Tenant/warehouse | tenant, warehouse, SKU | Non-authoritative hint | Unknown ≠ 0 stock |
| `RESERVE_STOCK` | Transactional | BYPASS authoritative cache | Transaction outcome | Ignore cached approvals |
| `AUTH_CHECK` | User/role/resource | BYPASS or validated policy version | Authorization result | Cached allow/deny needs strict contract |

Write **key isolation tests** for tenant, currency, price tier, and visibility.

### Task C — Complete the TTL / Freshness Matrix

Given:

~~~text
Description: 60-second source freshness budget.
Display price: 5-second source freshness budget.
Search membership: 20-second budget.
Availability hint: 3-second display-only budget.
Checkout/auth: source revalidation required per business decision.
~~~

Pick L1/L2 TTLs **never exceeding source limits**, specify `freshUntil` and stale grace, and answer:

- If L1 loads a 60s description snapshot at second 59, may L1 keep it for 20 more seconds?
- If Redis evicts a key at second 10 despite a 60s TTL, how should fallback behave?
- If invalidation events lag 25s while price permits only 5s staleness, can events be your sole freshness guard?
- Does a cached availability hint affect the stock reservation transaction?

### Task D — Map Invalidation Dependencies

Map events:

~~~text
PriceChanged -> displayPrice keys (currency/tier variants)
             -> query pages sorted/filtered by price
             -> CDN/public page responses if applicable

ProductCreated -> negative lookups
               -> search/category pages even when the
                  new product ID was absent from cached pages

ProductHidden -> ProductCard/description
              -> search/category/recommendation views
              -> authorization/visibility guards

RoleRevoked -> policy version/authorization source validation
~~~

Assign event owners, invalidation consumers, outbox/relay handling, fan-out liveness checks, and offline-pod recovery. **Never ignore derived query results** simply because the entity cache cleared.

### Task E — Build the Fallback Decision Table

Specify per use case:

~~~text
Cache hit fresh + scope matches:
Cache hit stale + source healthy:
Cache hit stale + source unavailable:
Cache miss + source healthy:
Cache miss + source unavailable:
Cache provider timeout:
Source returns authoritative NotFound:
Invalidation listener untrusted:
~~~

Record **action, retry budget, response semantics, log/metric, and owner** in every cell. Never return checkout/auth success from stale approvals when the source is unreachable.

### Task F — Implement a Policy-Driven Skeleton

- Implement `DomainCachePolicy` and `PriceCacheKeys` for display prices.
- Configure per-region Caffeine and Redis TTLs in Java/Spring Boot.
- Wrap values in `CacheEnvelope<ProductPrice>` carrying `sourceRevision`, `freshUntil`, and scope.
- Test L2->L1 remaining-TTL capping near deadline expiration.
- Use `CacheLookup.Hit/Miss/Unavailable` (or equivalent) so Redis timeouts are never hidden.
- Implement a `PriceChanged` consumer and stale-fill guard after invalidations.
- Keep checkout source reads and idempotent reservations **completely separate from display caches**.

### Task G — Execute the Fault Matrix

Simulate:

~~~text
1. Redis down, DB healthy.
2. Redis healthy, DB down.
3. Pod A offline when PriceChanged fires.
4. DB rolls back a price update.
5. Stale query loader writes after invalidation.
6. Redis failover serves older revision than DB.
7. Caffeine maximumSize reached; hot keys evicted.
8. 8 pods cold start simultaneously / hot key TTL expires.
9. Product hidden while search ID page still lists its ID.
10. Permission revoked before cached auth hint expires.
~~~

Verify **served revisions and scopes**, DB attempts, p99, heap/GC, event lag, remaining TTLs, error types, and stale-budget compliance.

### Task H — Document the Architecture Decision Record (ADR)

~~~text
Decision:
    Policy IDs and owners; use-case-specific cache regions.

Key:
    Canonical representation, tenant/visibility dimensions,
    schema versions, collision tests.

Freshness:
    Source of truth, sourceReadAt/revision,
    hard freshUntil, per-tier TTLs, optional stale grace.

Invalidation:
    Domain events/outbox, dependency index, fanout,
    missed-event recovery, stale-fill guards.

Fallback:
    MISS vs UNAVAILABLE vs NOT_FOUND,
    source deadlines, bulkheads, safe error vs approved stale.

Operations:
    Capacity budgets, per-region metrics, fault tests,
    runbooks, rollback criteria, and remaining risks.
~~~

The deliverable is not a neat diagram alone—every row must correspond to **working read/write paths**, passing correctness tests, and metrics enabling safe tuning.

## 21. Runbook: When Reality Diverges from the Paper Matrix

### 21.1. Stale Data Served Despite "5-Second TTL"

Inspect from the serving edge inward:

1. Do calls pass through the Spring Cache proxy, or is there self-invocation?
2. Which `CacheManager` actually executes—Caffeine, Redis, `ConcurrentMapCache`, or a custom adapter?
3. Does the running bean match the region's configured TTL?
4. Is another writer calling Redis `SET` without TTL or refreshing write timestamps?
5. Is L1 copying nearly expired L2 snapshots and resetting TTL?
6. Is `freshUntil` anchored at source read or merely at cache write?
7. Are source reads hitting a lagging replica or search index?
8. Are invalidation events reaching this pod, or did the listener disconnect?

Never slash TTLs blindly to 1 second when **the root cause is broken keys, stale refills, replica lag, or an active wrong `CacheManager`**.

### 21.2. Redis QPS Dropped While DB QPS Spiked

Common triggers:

- Undersized L1 causing key churn alongside Redis L2 evictions.
- Fallbacks misclassifying **Redis timeouts** as misses and hitting DB unboundedly.
- Synchronized TTL expirations or overly frequent coarse invalidations.
- `@Cacheable(sync=true)` coalescing only per pod across 8 pods.
- Amplified loader retries, SQL N+1s, or serialization errors preventing cache puts.

**Action:** inspect miss reasons, source call counts, queue/timeout stats, and query plans. Enforce single-flight, bulkheads, and jittered TTLs within budget; never boost retries while the DB is overloaded.

### 21.3. Price Updated Yet Top-Price Page Preserves Old Order

Refreshing `ProductPrice(P123)` in entity cache **does not re-sort** cached price-ordered ID lists. Check predicate/sort dependencies, page generations, index lag, empty/negative caches, and **newly qualifying items**. Invalidate/rebuild impacted query regions or adopt versioned read models.

### 21.4. Pod A and Pod B Return Different Responses After a DB Update

~~~text
DB source revision23.
Redis L2 invalidated/repopulated at revision23.
Pod A Caffeine hits revision23.
Pod B Caffeine still hits revision22.
~~~

Verify local TTLs, event fan-out/reconnect handling, Caffeine key schemas, running pod versions, and `sourceRevision`. An updated Redis L2 **never implies all pod L1s have converged**. When events drop, mark L1 untrusted and clear/revalidate per policy.

### 21.5. Redis Failover "Rewinds" Cached Revisions

An old primary ACKed `SET v23` before promoting a replica still at `v22` under asynchronous replication. Clients reconnecting and reading `v22` do not mean PostgreSQL rolled back. Protect strict endpoints with trusted revision floors or direct source checks; keep bounded-stale UIs within age budgets and monitor version regressions. Redis tracking/reconnect is not a DB commit barrier.

### 21.6. Private Data or Tier Pricing Leaked to the Wrong User

This is a scope/security incident. Upon confirming cross-tenant or cross-user leakage:

- Bypass or disable the affected cache route per incident procedures.
- Audit key canonicalization, tier/tenant/locale fields, DTO projections, cache names, and CDN `public/private` headers.
- Purge or namespace-bump impacted entries precisely.
- Verify endpoint authorization and follow internal data-exposure protocols.
- Add multi-account/multi-tenant regression tests before re-enabling caching.

Short TTLs never mitigate cross-user leaks.

### 21.7. Revoked Permissions Still Honored from Cache

Protected routes must **never trust stale cached allows** violating the revocation contract. Inspect role/policy versions, session/token validity, authorization source status, propagation lag, and where cached decisions occur. Fail closed appropriately when the policy store is unavailable; never stretch TTLs or grace windows to hide errors.

### 21.8. "Stale Grace" Fails to Serve Despite Matrix Approval

Confirm snapshots are actually **retained** past `freshUntil`. If Caffeine or Redis expires entries right at `freshUntil`, grace has nothing to read. Retention until `staleGraceUntil` must be paired with freshness guards, endpoint allowlists, origin failure classifiers, and `stale_grace_served_total` metrics.

### 21.9. Cache Updates Triggering Cascading DB Outages

If `purge all` or broad category invalidations cool a large hot set at once, introduce:

- Targeted key/tag/generation invalidations where coverage is reliable.
- Per-key single-flight and bounded source concurrency.
- Rate-limited hot-key prewarming without flooding the source.
- Backoff/jitter and load shedding past origin thresholds.
- Dashboards correlating p99, DB QPS, and post-invalidation refill rates.

Adding RAM until evictions fall does not protect against growing traffic or mass invalidations.

## 22. Matrix Completion Checklist and Self-Check Questions

### 22.1. Criteria for a Production-Ready Policy Row

| Component | PASS Criteria |
| --- | --- |
| **Use case** | Action, endpoint, user impact, and owner clearly defined |
| **Truth** | Source of truth and replica/index lag semantics documented |
| **Scope** | Full tenant, locale, currency, price tier, and visibility/auth dimensions |
| **Key** | Canonical schema version, normalization, and collision/security tests |
| **Value** | Immutable DTO/projection containing no leaked PII or out-of-scope fields |
| **Freshness** | Source-anchored hard deadline + L1/L2 TTLs preventing age resets |
| **Grace** | Present only if owner-approved; snapshot retention and stale cutoffs implemented |
| **Invalidation** | Full mapping of domain events to entities, queries, and derived caches |
| **Commit boundary** | Events post-commit/outbox; rollbacks never publish uncommitted state |
| **Event reliability** | Explicit rules for duplicates, reordering, missed events, and reconnects |
| **Stale-fill** | Slow loaders blocked from overwriting completed invalidations where prohibited |
| **Fallback** | Distinct handling for HIT, MISS, UNAVAILABLE, NOT_FOUND, STALE, and source failures |
| **Risk** | Checkout/stock/auth never delegate transactional decisions to cache hints |
| **Capacity** | Bounded Caffeine heap/Redis memory with admission and eviction metrics |
| **Source protection** | Deadlines, bulkheads, retry budgets, batching, and single-flight |
| **Tests** | Key scope, multi-tier TTL, rollback, outbox, failover, missed events, outages |
| **Observability** | Per-tier hit/miss, p99, DB QPS, stale age, and event lag telemetry |
| **Operations** | Policy owner, review date, rollback steps, and incident runbook |

### 22.2. Common Misconceptions

1. **"Cache keys are just table + ID."** Insufficient whenever values vary by tenant, locale, currency, tier, role, or query filters.
2. **"TTL guarantees data stays accurate."** False; sources mutate independently of cache TTLs.
3. **"Making L1 TTL shorter than L2 is enough."** False if L1 resets lifetime on nearly expired L2 snapshots.
4. **"Invalidating entity keys is sufficient."** False when query membership, sorting, or counts also change.
5. **"Redis DEL clears all Caffeine L1 instances."** False; each pod keeps independent local memory.
6. **"Using an outbox eliminates late or duplicate events."** False; relays and consumers still face lag, duplicates, and reordering.
7. **"After method return means after DB commit."** Not guaranteed by `@CacheEvict(beforeInvocation=false)`.
8. **"A Redis timeout is a cache miss."** False; it is an unavailability error needing guarded fallback.
9. **"A DB timeout can be cached as NOT_FOUND."** False; the source gave no conclusion.
10. **"Stale grace just means raising the TTL."** False; snapshots must be retained and freshness validated at serve time.
11. **"Every error should fall back to DB."** Risks DB collapse and broken security/transaction contracts.
12. **"A 99% hit ratio proves success."** Not if staleness, data leaks, p99, or DB QPS violate SLOs.
13. **"`@Cacheable` automatically pairs Caffeine L1 + Redis L2."** False; an explicit coordinator/provider is required.
14. **"Redis holds latest data because it was just written."** False under replica lag or failover revision regressions.
15. **"Not caching means poor design."** False; balances, permissions, and inventory often demand source verification.
16. **"Empty cached queries depend on no entities."** False once newly inserted/updated records satisfy the predicate.

### 22.3. Self-Check Questions

1. Why might one `Product` entity need multiple policy rows across different use cases?
2. What are the four core matrix columns, and which tests verify each one?
3. Which dimensions belong in display-price and search-page keys?
4. Under what key invariant may two requests share the same cached value?
5. Why version keys and schemas across rolling deployments?
6. Does Caffeine `expireAfterAccess` enforce a maximum age on hot keys?
7. Why does `freshUntil` matter when promoting snapshots from Redis L2 to Caffeine L1?
8. What bounds must constrain TTL jitter?
9. How can a price change invalidate query sort order even after updating the entity card?
10. Why can items absent from a cached top-20 list still render that list stale?
11. How does post-method eviction differ from post-commit domain events?
12. What crash window does an outbox close, and which failures remain?
13. Do Redis Pub/Sub or shared Streams consumer groups automatically broadcast to every L1 pod?
14. How does a read–invalidate–put race unfold, and where must atomicity hold?
15. Why must source timeouts never populate negative caches?
16. What makes a fallback properly guarded, and why is stale grace barred from checkout permissions?
17. When Redis evicts hot keys before TTL, how do you prevent a DB flood?
18. How can a newly populated cache entry from a replica hold a stale revision?
19. Which misconfigurations does a Java policy registry catch, and what does it leave unsolved?
20. When is skipping query caching the optimal architectural choice?
21. Which metrics capture both cache efficiency and semantic correctness simultaneously?
22. During a cross-tenant cache leak incident, what immediate steps come first?

### 22.4. Conclusion

A **matrix of keys, TTLs, invalidation, and fallbacks** transforms caching from scattered library settings into a **verifiable business contract**. Keys govern who may share a representation; TTLs and `freshUntil` govern acceptable copy age; invalidation tracks mutations across entities and derived queries; and fallbacks dictate safe behavior whenever caches, sources, or event pipelines falter.

Within **DATA_CACHING**, use Caffeine to save network hops, Redis to share state across pods, and Spring Cache to keep access clean—without conflating their guarantees. Combine canonical keys, immutable snapshots, explicit versioning, source-anchored freshness, post-commit outboxes, bounded source loaders, race guards, and multi-tier telemetry. Only after reviewing and fault-testing every matrix cell can a system reliably **cut latency and origin load while protecting correctness, freshness, and capacity**.
