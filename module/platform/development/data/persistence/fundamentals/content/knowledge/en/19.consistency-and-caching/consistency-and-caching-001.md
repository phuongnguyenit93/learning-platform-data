# Distinguishing Authoritative Data Sources from Cached Data

A Java application reads product information from Redis much faster than querying PostgreSQL. But if the product price was just updated in the database while Redis still holds the old price, which side should the application trust? If the inventory count in the cache is 5 while the database only has 1 left, is it allowed to confirm selling 5 items?

The answer depends on the **authoritative data source** (*source of truth*, or *system of record*) and the **consistency contract** of each business operation. A cache is a copy maintained to reduce latency and load; it can be accurate, stale, missing, or evicted. The convenience of a cache does not automatically make it the authority that decides the final state.

This lesson belongs to the **Consistency and Caching** chapter in the **DATA_PERSISTENCE_FUNDAMENTALS** module. The content connects thinking about data models, transactions, indexes, connection failures, and Java application persistence boundaries with organizing authoritative data, caches, read copies, and post-update guarantees.

> **Principle:** Before choosing Redis, Caffeine, or Spring cache annotations, answer: *which data is authoritative, who is allowed to write, how is stale data detected, and how does the system behave when replicas are inconsistent?*

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish between an authoritative data source, cache, read replica, read model, and data derived from the authoritative source.
- Identify the party responsible for validating and writing business state.
- Explain cache hit, cache miss, TTL, invalidation, stale read, and cache stampede.
- Compare cache-aside, read-through, write-through, write-behind/write-back, and intentional refresh mechanisms.
- Identify race conditions when reading from cache then writing to DB, or committing to DB then deleting from cache.
- Design cache keys scoped by tenant and object, attach versions, and protect against older writes overwriting newer ones.
- Use Spring/Java appropriately without treating **@Cacheable** or **@CacheEvict** as a distributed transaction.
- Choose different consistency policies for inventory, payments, permission configuration, and display-only data.
- Set up metrics, tests, and recovery mechanisms when the cache or invalidation channel fails.

## 2. Definitions: Authoritative Source, Cache, and Replicas

An **authoritative data source** is the place or system recognized by the business as having the authority to decide the correct state at a given point in time and within a given scope. It typically enforces constraints, controls concurrency, and provides an auditable write process.

Examples:

- For orders in the Order Service, the `orders` table on the primary database may be the authoritative source for order status.
- For captured funds, the authorized payment system or ledger may be the authoritative source; a payment-status cache table in the Order Service cannot replace it on its own.
- For authorization configuration, the database or identity management service may be the authoritative source; an access-permission cache must clearly specify the acceptable staleness window.
- For a product listing page, a cache may be good enough for display; however, the price applied at checkout must follow the price confirmation rules at order finalization.

A **cache** is data that can be reconstructed or reconciled from the authoritative source; it can normally be deleted, expired, or reinitialized. However, if the system intentionally uses a cache to accept writes or hold the sole state, it is no longer merely an expendable copy: durability and ownership must be designed for that write path.

### 2.1. Roles Cannot Be Inferred from Technology Names

| Component | Possible Role | Question to Confirm |
|---|---|---|
| PostgreSQL primary | Authoritative source for orders, inventory, or ledger | Is this truly where all writers commit and invariants are enforced? |
| Redis | Price cache, session, or temporary data; sometimes a primary data store by specific design | Is data loss and reconstruction acceptable? Where do writes happen? |
| Caffeine/local memory | In-JVM cache, scoped to a single instance | When another instance updates the DB, how does this instance find out? |
| Read replica | DB copy to scale out reads | Replicas can lag; do business decisions require the latest update? |
| Elasticsearch/search index | Read model serving search and ranking | Which source creates/modifies the original documents? Can the index be rebuilt if lost? |
| Materialized view | Precomputed/aggregated results | When does it refresh, and which point in time does the snapshot reflect? |
| Browser/CDN cache | Copy far from the server | When a user updates data, how do we know the device/CDN still has an old version? |

The same technology can play multiple roles. For example, Redis can be used as a primary data store for a specific problem if the designer accepts and configures appropriate durability. **Do not define the source of truth solely by the name PostgreSQL or Redis.**

### 2.2. One Authoritative Source per Data Type, Not Necessarily One DB for the Whole System

A distributed system can have different data owners:

~~~mermaid
flowchart LR
    O["Order Service"] --> OD[("Orders DB / order authoritative source")]
    P["Payment Service"] --> PD[("Payment Ledger / payment authoritative source")]
    I["Inventory Service"] --> ID[("Inventory DB / inventory authoritative source")]
    OD --> C[("Redis: order read copy")]
    ID --> IC[("Redis: display inventory cache")]
    OD --> R[("Search / read model")]
~~~

Each service can be the decision-making authority for the data it owns. Another service keeping a copy for fast queries does not have the authority to confirm on its own that the information is the final state. When a business workflow needs to combine multiple authoritative sources, it must have an appropriate coordination protocol, intermediate states, and reconciliation.

## 3. Two Different Questions: “What Is Currently Seen?” vs. “What Can Be Decided?”

Suppose:

~~~text
PostgreSQL (authoritative):
  product_id = P1
  price      = 120000
  version    = 8

Redis (cached):
  product_id = P1
  price      = 100000
  version    = 7
~~~

The same request context can be handled differently:

- **Product showcase page:** may accept showing an old price briefly if the UI/contract allows it and the price is re-verified at checkout.
- **Checkout / billing:** must not default to using the stale version 7 price as the final decision when rules require the currently effective price.
- **Non-real-time summary report:** may accept a delay of a few minutes if the update timestamp is clearly disclosed.
- **Access control:** stale data after permission revocation can create a vulnerability; requires strict freshness policy and fail-closed behavior when needed.

**A cache is not wrong simply because it is stale** if the contract explicitly permits staleness. Caching becomes dangerous when a use case requires high correctness yet treats a stale value as the final authority.

### 3.1. Explicitly Document Consistency Requirements by Use Case

| Use Case | Suggested Requirement | Authoritative Decision Source |
|---|---|---|
| Displaying profile avatar | Accepts staleness within TTL bounds | Origin profile service/DB |
| Displaying view count | Accepts lag, converges eventually | Counter or pipeline with clear contract |
| Reading just-updated order status | Requires read-your-writes or verification lookup mechanism | Authoritative Order DB/source |
| Confirming stock deduction | Must not oversell inventory | Inventory transaction/constraint |
| Money transfer | Must not double-post ledger entries, must be reconcilable | Ledger + durable idempotency |
| Checking revoked permissions | Minimize staleness or fail-closed depending on sensitivity | Authoritative identity/authorization source |
| Product search | Accepts asynchronously updated index | Origin product catalog |

Do not pick a single consistency level for every screen. Decide based on the risk of stale data and the latency/staleness users can tolerate.

## 4. States of a Cache Entry

A cache key can be in different states:

- **Hit, fresh:** an entry exists and is still within the defined freshness window.
- **Hit, stale:** an entry exists, but its version is older than the authoritative source, even though TTL may not have expired yet.
- **Miss:** no entry exists; must fetch from another source or wait for refresh.
- **Expired:** entry expired via TTL; the next read is usually a miss or triggers a refresh depending on the cache.
- **Negative cache:** stores a “does not exist” result or an absence state for a short period.
- **Poisoned/wrong-scope:** key/value belongs to another tenant, has the wrong schema, or contains data that should not be cached.

### 4.1. TTL Is a Retention Limit, Not Proof That Data Is Fresh

A 60-second TTL does not say that the database did not change during those 60 seconds. If someone updates at second 1 and there is no invalidation, the application may read stale data for nearly a minute.

An entry cached at 10:00:00 can become stale at 10:00:01. TTL indicates **when the cache considers the entry expired on its own**, not a confirmation of the authoritative source's state.

If using stale-while-revalidate, an entry can be served **after** its freshness deadline to reduce latency; how long staleness is tolerated must be an intentional decision.

### 4.2. A Cache Miss Does Not Prove an Entity Does Not Exist

Missing key `P1` in the cache could be due to a cold start, eviction, TTL expiration, or a cache connection error. If an API uses a miss to conclude “order does not exist” without checking the authoritative source, it confuses cache state with business state.

Negative caching should only be created after reading the appropriate data source and must have an expiration policy; the risk of a new record being created while the negative entry is still alive must be considered.

## 5. Cache-Aside: A Common Pattern in Java

In cache-aside, the application checks the cache first. On a miss, it reads from the database and then populates the cache.

~~~mermaid
flowchart TD
    A["Request GET product P1"] --> B{"Cache has P1?"}
    B -->|Hit| C["Return cached DTO per freshness policy"]
    B -->|Miss| D["Read Product DB"]
    D --> E["Map DTO / version"]
    E --> F["Cache SET with TTL"]
    F --> G["Return DTO"]
    D -->|DB error| H["Apply error policy, do not treat miss as not found"]
~~~

Pseudocode:

~~~java
public ProductView getProduct(long tenantId, UUID productId) {
    String key = "product:v1:" + tenantId + ":" + productId;

    ProductView cached = cache.get(key);
    if (cached != null) {
        return cached;
    }

    ProductView fresh = productRepository.findView(tenantId, productId)
        .orElseThrow(() -> new NoSuchElementException("Product not found"));

    cache.put(key, fresh, Duration.ofSeconds(60));
    return fresh;
}
~~~

This is only a flow illustration; real code must distinguish misses from cache unavailability, handle serialization/versioning, non-existent data, and concurrency across requests. When strong freshness is required, immediately returning a cached value without verification is **insufficient**.

### 5.1. Pros and Limitations

Pros:

- Simple; caches only requested data.
- Cache failure can allow fallback to the database for appropriate use cases.
- TTL/eviction can bound growth.
- Data can be reconstructed from the authoritative source.

Limitations:

- The first read after a miss hits the database and can be slow.
- Many concurrent requests missing together can overload the database (*cache stampede*).
- The cache can be stale until TTL expires or it is invalidated.
- Between reading the database and calling cache SET, another writer might commit, causing **an older copy to be written back into the cache**.

## 6. Common Cache Patterns and Who Has Write Authority

| Pattern | Basic Flow | Correctness Notes |
|---|---|---|
| Cache-aside | App reads cache; on miss, reads DB and SETs | App must handle staleness/invalidation and races |
| Read-through | Cache/library loads from source automatically on miss | Freshness still depends on loader, TTL, and update timing |
| Write-through | Writes go through the cache layer to the authoritative source synchronously as provided by the system | Must check order and write results on both sides; no automatic shared transaction |
| Write-behind/write-back | Accepts writes in cache/queue, writes to DB later | If the cache holds the only unpersisted copy, this introduces a separate durability boundary; unsuitable when losing effects is unacceptable |
| Refresh-ahead | Refreshes entries nearing expiration | Can increase background load; staleness can still occur |
| Invalidation + cache-aside | After DB commit, deletes entry so next read reloads | Lost invalidations and SET races must be solved |
| Versioned cache | Values carry a monotonically increasing version or generation | Helps prevent an older version from overwriting a newer one when all writers comply |

Do not pick write-behind for inventory/ledger merely for low write latency: if the database does not yet have a committed transaction and the cache or process crashes, the risk of losing effects must be treated as a formal durability decision.

### 6.1. “Write-Through” Is Not Atomic Across Two Systems by Default

Suppose writing to the DB succeeds and then updating Redis fails. Without a transaction coordinator, the two systems can diverge. If Redis is updated before the DB, a DB commit failure can leave the cache containing state that was never committed.

You must determine which system is authoritative and what happens when the second operation fails. Simply using the name “write-through” does not prove both commit atomically.

## 7. Reading the Source of Truth for Critical Decisions

Inventory problem:

~~~sql
CREATE TABLE inventory (
    tenant_id bigint NOT NULL,
    sku text NOT NULL,
    available integer NOT NULL CHECK (available >= 0),
    version bigint NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, sku)
);
~~~

A Redis cache can store `available` for display. But a purchase request must execute a conditional write against the authoritative source:

~~~sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND available >= :quantity
RETURNING available, version;
~~~

The condition check and subtraction are executed atomically on a single row at the database within an appropriate transaction. When no row is returned, the request cannot assume it reserved stock. Missing SKUs or insufficient inventory must be handled according to contract.

**Do not make final decisions from cache:**

~~~java
// Wrong: checking cached available and assuming stock exists.
int available = redis.getAvailable(sku);
if (available >= requested) {
    orderRepository.markConfirmed(orderId);
}
~~~

Two requests could both see `available=1` in cache and both mark orders confirmed even though the DB only had one unit. An inventory cache should be treated as **indicative** information for display; sales invariants must be protected by transactions and constraints at the authoritative source or an intentionally authoritative reservation system.

If the authoritative source is unavailable, an API requiring high correctness typically must reject, transition to `PENDING`, or ask the user to retry, rather than promoting a stale cache copy into the decision-maker.

## 8. Why Deleting Cache After UPDATE Can Still Serve Stale Data?

A common pattern is “write to database first, then delete cache”. This is more sensible than updating cache before commit, but **it does not automatically guarantee every read sees the latest data**.

### 8.1. Failure Window: DB Commits, Then Process Crashes Before Deleting Cache

~~~text
Writer                           PostgreSQL                 Redis
   |                                |                        |
   |-- UPDATE price=120000 -------->|                        |
   |-- COMMIT --------------------->|                        |
   |<-- COMMIT OK ------------------|                        |
   X  JVM crash                                             |
                                                       price=100000
~~~

If invalidation is only scheduled in RAM after commit, the JVM can crash before the `DEL` command reaches Redis. The stale price entry remains until TTL expires or another mechanism repairs it.

An `afterCommit` callback has a similar failure window: the transaction has committed, but the process can crash before the callback runs or before Redis finishes processing.

### 8.2. Race Between Cache Miss and Invalidation

Suppose price is at version 7; T1 is populating the cache while T2 updates to version 8:

~~~text
T1: GET cache -> MISS
T1: SELECT from DB -> price=100000, version=7
                                          T2: UPDATE DB -> version=8
                                          T2: COMMIT
                                          T2: DEL cache key
T1: SET cache(price=100000, version=7)
T3: GET cache -> HIT version=7 even though DB is at version=8
~~~

This is a common race: T2 deleted the cache, yet **T1 reloaded stale data after the deletion**. Even without network errors or process crashes, “DB commit then DEL cache” does not automatically guarantee linearizability for all reads.

### 8.3. Why Deleting Before Writing to DB Also Fails to Solve It?

~~~text
T2: DEL cache
T1: cache MISS
T1: read DB -> version=7
T1: SET cache version=7
T2: UPDATE DB version=8 then COMMIT
~~~

The cache again holds the old version. If the cache is updated directly before commit, a transaction rollback can leave the cache holding data that was never committed. One should not simply reorder writes/deletes and claim atomicity between PostgreSQL and Redis.

**Conclusion:** Invalidation is a staleness-reduction strategy, not a distributed transaction. The acceptable staleness window and recovery mechanism must be explicitly defined.

## 9. Strategies to Reduce Staleness and Handle Races

No single measure fits every workload. Layers of protection can be combined.

### 9.1. Finite TTL as an Upper Bound on Stale Entries

TTL ensures stale data eventually disappears if no other mechanism fixes it. For example, a product listing might be cached for 30–60 seconds when delayed updates are acceptable.

Limitations:

- TTL does not guarantee data remains fresh before expiration.
- TTL on one cache layer is insufficient if a CDN or in-JVM cache has a different TTL.
- Long TTL prolongs staleness; very short TTL increases cache misses and database load.
- TTL does not solve requirements to verify the latest permissions or balance immediately.

### 9.2. Active Invalidation After Commit

When the DB commits a change, emit a signal to delete or refresh related keys. You must know the **set of dependent keys**: changing the price of `P1` can affect product detail, category listings, search results, aggregate counts, and CDN caches.

If only the detail key is deleted, a materialized list view may still display the old price. This is a **data dependency graph** problem, not just a single `DEL` call.

### 9.3. Attaching Monotonic Versions

Each entity has a version that increments on update:

~~~sql
CREATE TABLE products (
    tenant_id bigint NOT NULL,
    id uuid NOT NULL,
    name text NOT NULL,
    price numeric(18, 2) NOT NULL CHECK (price >= 0),
    version bigint NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, id)
);

UPDATE products
SET price = :price,
    version = version + 1
WHERE tenant_id = :tenantId
  AND id = :id
  AND version = :expectedVersion
RETURNING price, version;
~~~

The cached value also carries the version:

~~~json
{
  "tenantId": 42,
  "productId": "a24c6f09-0c40-4a39-8895-447296f61018",
  "price": 120000,
  "version": 8
}
~~~

If the cache already has `version=8`, a slow loader request carrying `version=7` **must not overwrite** the newer entry. The comparison and `SET` must be atomic at the cache tier (e.g., a Redis script or appropriate CAS primitive), not a separate `GET` followed by `SET` since another writer could interleave between the two steps.

However, note: **comparing against the version of the currently present value is not enough** if invalidation just deleted the key! After `DEL`, an older version could be `SET` again because the cache no longer holds information about the newer version. If this race must be prevented, you need to maintain a **generation/version floor** or a sufficiently long-lived tombstone with atomic updates and comparisons, or design the read path not to trust the cache when strong freshness is needed.

This is why one should not claim “adding a version guarantees linearizability” without examining the ordering of DB read, commit, invalidate, `SET`, and missing keys.

### 9.4. Single Writer per Key, Where Appropriate

Some systems use an event processing stream partitioned by `entityId` so cache updates for a given entity are applied in order. This reduces out-of-order updates, though you still must handle retries, duplicates, replays, consumer restarts, and other event sources.

If multiple writers across services can update the same entity, you must establish **who assigns the version number** and how versions are compared consistently. Per-machine timestamps are not reliable monotonic versions when clocks skew or events arrive out of order.

### 9.5. Reading the Authoritative Source for High-Consistency Needs

If staleness cannot be tolerated in a decision flow, **do not choose the cache as the final decision-maker**. Use conditional atomic SQL, locking/transactions, or query the authoritative source with appropriate consistency. The cache can serve the UI beforehand, but the final commit action must re-verify.

## 10. Outbox: Not Losing Invalidation Intent After Commit

To mitigate the “DB commits then process crashes before sending signal” window, business data and an **outbox event** can be written in the same DB transaction.

~~~sql
CREATE TABLE cache_outbox (
    event_id uuid PRIMARY KEY,
    aggregate_type text NOT NULL,
    aggregate_id uuid NOT NULL,
    tenant_id bigint NOT NULL,
    event_type text NOT NULL,
    aggregate_version bigint NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz
);
~~~

Flow example:

~~~mermaid
sequenceDiagram
    participant API as Product Service
    participant DB as PostgreSQL
    participant O as Outbox Dispatcher
    participant M as Event Bus
    participant C as Cache Invalidator
    participant R as Redis
    API->>DB: BEGIN
    API->>DB: UPDATE product version=8
    API->>DB: INSERT outbox(ProductPriceChanged, v8)
    API->>DB: COMMIT
    O->>DB: Read unpublished events
    O->>M: Publish eventId + version
    M->>C: Deliver event
    C->>R: Invalidate / advance version floor
    C-->>M: ACK processing
~~~

The change record and the intent to emit an event coexist or roll back together. If the worker crashes, the outbox remains for retry. However, this mechanism **does not make invalidation instantaneous**: the dispatcher and consumer introduce latency, and events can arrive duplicated or out of order. Merely deleting entries via events without managing the cache-miss race can still allow old entries to be reloaded.

### 10.1. At-Least-Once Delivery and Idempotent Invalidation

An event with a stable `eventId`, `aggregateId`, and `version` lets the invalidator detect duplicates or late arrivals. Calling `DEL` on the same key multiple times usually has no dangerous business impact, but if using logic that “sets the cache to the value inside the event,” **an older event can overwrite a newer event**. Atomic version checks are required.

A system with complex read models must also manage event schemas/versions, consumer state, and replay capability. One must not assume a broker guarantees end-to-end exactly-once across DB + Redis simply because events carry IDs.

### 10.2. Which Guarantees Should Be Provided?

| Desired Guarantee | Does Outbox Help? | What Else Is Needed? |
|---|---|---|
| Do not lose invalidation intent on DB commit | Yes, if outbox shares the local transaction and is processed durably | Recoverable dispatcher, retries, backlog monitoring |
| Invalidation is visible immediately when COMMIT returns | Not guaranteed automatically | Different synchronization or reading authoritative source for strong use cases |
| Do not apply an older event after a newer event | Not guaranteed automatically | Versions and atomic comparison/ordering |
| Do not reload an older version after DEL | Not guaranteed automatically | Generation/tombstone, cache load protocol, or different freshness requirement |
| Cache failure does not lose source data | Achievable if DB is the authoritative source | Fallback, backpressure, and use-case classification |
| Cache can be rebuilt | Achievable if source and required data remain | Rebuild procedure, load control, versioning/schema |

## 11. Spring Cache Within Transaction Boundaries

Spring provides annotations to invoke caches via an abstraction, such as `@Cacheable` and `@CacheEvict`. They reduce boilerplate but **do not make Redis or Caffeine a participant in a database transaction**.

Example cache for a read-only DTO:

~~~java
@Service
public class ProductReadService {
    private final ProductQueryRepository products;

    public ProductReadService(ProductQueryRepository products) {
        this.products = products;
    }

    @Cacheable(
        cacheNames = "productViews",
        key = "#tenantId + ':' + #productId",
        unless = "#result == null"
    )
    public ProductView getProduct(long tenantId, UUID productId) {
        return products.findView(tenantId, productId)
            .orElse(null);
    }
}
~~~

This example uses SpEL to build a key containing `tenantId` and `productId`, preventing collisions across tenants sharing the same UUID. In production, you must check key normalization, schema versions, serializers, TTL, and cache-failure behavior. For data containing user-specific sensitive information, the key may need an authorization scope as well, not just `tenantId`.

### 11.1. `@Cacheable` Does Not Promise the Latest Result

A method called through a proxy can immediately return a `ProductView` from the cache without running the query. If the DB updates between two reads, the cached value can still be stale.

- Do not use `@Cacheable` on a method whose contract requires fresh data after every commit unless a corresponding synchronization mechanism is designed.
- Self-invocation (calling `this.getProduct()`) under standard proxy mechanisms may bypass the cache interceptor.
- Understand null caching, exceptions, TTL, and the serializer of the actual cache provider.
- If a method returns lazy types tied to a persistence context, cached objects may contain proxies or unmaterialized data; prefer caching immutable DTOs or completely mapped data.

### 11.2. Combining `@CacheEvict` with `@Transactional` Still Requires Verifying Ordering

A seemingly convenient example:

~~~java
@Transactional
@CacheEvict(cacheNames = "productViews", key = "#tenantId + ':' + #productId")
public void updatePrice(long tenantId, UUID productId, BigDecimal newPrice) {
    productRepository.updatePrice(tenantId, productId, newPrice);
}
~~~

Do not assume eviction **definitely runs after durable DB commit** just because the two annotations appear side by side. Interceptor/advice ordering, transaction propagation, and cache manager configuration affect execution timing. If `updatePrice` joins an outer transaction, method return is not necessarily when the outer transaction commits.

If the DB rolls back after the cache is evicted, the cache may miss and reload stale data. If the cache is updated before `COMMIT`, it might even hold uncommitted state. If the process crashes after `COMMIT` but before eviction, in-memory signals can be lost.

For critical updates, keep the DB write and outbox in the same transaction; **have a dispatcher perform invalidation after commit** with recovery. When an application needs strong read-your-writes, the write API can return the authoritative transaction result directly instead of immediately going through the shared cache.

### 11.3. Example Write Flow Without Treating Cache as a Transaction Member

~~~java
@Service
public class ChangeProductPriceService {
    private final ProductWriteRepository products;
    private final OutboxRepository outbox;

    public ChangeProductPriceService(
            ProductWriteRepository products,
            OutboxRepository outbox) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public long changePrice(
            long tenantId,
            UUID productId,
            BigDecimal newPrice,
            long expectedVersion) {
        long nextVersion = products.updatePriceIfVersionMatches(
            tenantId, productId, newPrice, expectedVersion
        );

        // Assumes the method above throws when UPDATE affects zero rows.
        outbox.appendPriceChanged(
            tenantId, productId, nextVersion
        );

        return nextVersion;
    }
}
~~~

The example assumes both repositories share the same `DataSource`/transaction manager and the method is invoked via the `@Transactional` proxy. `ProductWriteRepository` executes a conditional `UPDATE` and returns the new version; the outbox is committed atomically with the price change. Cache deletion/refresh happens in another worker; this accepts **eventual consistency** of the cache during the propagation window.

Do not use an in-memory-only `afterCommit` callback as a substitute for an outbox when crash recovery is mandatory.

## 12. Read Replicas Differ from Caches Yet Can Still Be Stale

A read replica stores a copy of the database to scale query throughput or support failover. Depending on replication mechanics, a replica may hold transactionally structured data and indexes close to the primary, but it does not necessarily catch up with every new transaction immediately.

~~~text
T1: UPDATE orders SET status='CONFIRMED' ... on primary
T1: COMMIT -> client receives success
T2: SELECT order from lagging replica -> PENDING
~~~

A request seeing `PENDING` **does not prove the COMMIT on primary failed**. If the application requires read-your-writes, it can route reads to primary for a window after writes or use replica consistency/read-position mechanisms supported by the infrastructure.

### 12.1. Replica Lag and Cache TTL Are Different Issues

- A cache can be stale because the entry has not been invalidated or TTL has not expired.
- A replica can be stale because WAL/logs have not yet been shipped or applied.
- A search index can be stale because a consumer has not yet processed an event.
- A CDN can be stale because invalidation propagation is delayed.

Calling all of these “stale cache” can obscure operational root causes. Measure **replication lag**, **event backlog**, and **cache entry age** using separate metrics.

### 12.2. Replication Is Not Backup

Primary and replica can both replicate an accidental delete or corrupted state. Point-in-time backups and restore testing protect against a different class of risk. To rebuild a cache after losing Redis, you must ensure the authoritative data source and reconstruction tooling remain accessible.

## 13. Two Cache Layers and Propagating Invalidation

A Java system may use simultaneously:

- **L1:** local in-JVM cache, e.g., Caffeine.
- **L2:** distributed cache in Redis.
- **DB:** authoritative source.
- **CDN/browser:** remote copies for publicly distributable data.

~~~text
HTTP -> JVM L1 -> Redis L2 -> PostgreSQL authoritative
             \
              -> each application instance has its own L1
~~~

If an update only runs `DEL` on Redis L2, L1 on other instances may still hold the old copy. An invalidation event sent to Redis is not guaranteed to be processed by every instance if the notification channel is not durable or an instance is offline.

You can use short L1 TTLs, invalidation events broadcast to all instances, versioned entries, or strategies to bypass L1 in sensitive use cases. You must clarify the **maximum staleness window per layer** and behavior when a listener is disconnected.

Do not cache responses containing user-private data in a CDN/public cache without user-distinguishing keys and appropriate HTTP `Cache-Control` policies.

## 14. Cache Keys, Identity, Schema Version, and Access Rights

A good cache key must include all factors that determine the returned data.

Examples:

~~~text
product-view:v2:tenant=42:product=P1:currency=VND
order-summary:v3:tenant=42:order=O7:locale=vi-VN
permissions:v4:tenant=42:user=U9:scope=admin
~~~

Do not use only `productId` if data depends on tenant. Do not use only URL if the response varies by actor, role, or language.

### 14.1. Factors to Consider

| Factor | Why It Matters |
|---|---|
| Tenant/organization | Prevents serving another tenant's data |
| Identity or authorization scope | Viewing permissions can change content |
| Locale/currency | Same entity, different representation |
| Filters, pagination, sorting | Different criteria produce different lists |
| Schema/cache format version | Prevents new code from misreading old payloads |
| Business version | Helps detect stale entries relative to authoritative source |
| TTL and data classification | Protects memory and bounds staleness |
| No secrets in keys | Keys can appear in logs/metrics; encrypt or hash in a controlled manner when needed |

When storing serializable objects in Redis, establish rules to bump payload versions on deploy. Cached data can outlive the code version that created it; deserialization errors should be handled as a **controlled cache miss** where appropriate, without corrupting authoritative DB state.

### 14.2. Be Careful with Revoked Permissions

Suppose a write-permission cache returns `true` for 10 minutes. An administrator revokes the permission, yet the API still trusts the old cache. This is not merely a slow UI refresh—it can be a **security vulnerability**.

For sensitive permissions, design policies that prevent revoked tokens/permissions from remaining usable past an acceptable window. You can use short-lived tokens, permission version checks, or query the authoritative source for critical actions. When the authorization source is unreachable, it is usually best to **fail-closed** on sensitive actions rather than allow them based on unverified stale copies.

There is no single “safe” TTL for all authorization checks; it depends on risk and the system contract.

## 15. Cache Stampede, Hot Keys, and Negative Caching

### 15.1. Stampede When Many Requests Miss Together

A popular product receives 2,000 concurrent requests right as its TTL expires. If every request runs `SELECT` against the database, the cache stops offloading traffic and can create a query spike.

Mitigations:

- **Request coalescing/single-flight** for the same key within an instance.
- **Distributed lock or lease** so one worker reloads; others wait briefly or serve bounded stale data if permitted.
- **TTL jitter** so keys do not expire all at once.
- **Refresh-ahead** for hot keys, with bounded background work.
- **Rate limiting/bulkhead** so cache failures do not take down the DB.

If using locks/leases, account for worker crashes, lease expiration, slow loads, and concurrent loaders. A lock does not replace version checking; a slow loader can still `SET` stale data after a newer price has committed.

### 15.2. Negative Caching

Caching a “not found” result can prevent repeated queries for a non-existent ID:

~~~text
get product P9 -> DB has no P9
cache "NOT_FOUND" for 10 seconds
another request for P9 -> return not found from cache
~~~

If `P9` is created immediately afterward, the negative cache can hide `P9` until expiration. Use a shorter TTL, delete the negative key when creating the entity, or avoid negative caching for workflows that must see newly created records right away.

Distinguish **confirmed DB not-found** from **DB timeout**. Never store `"NOT_FOUND"` in the cache when the authoritative query actually failed.

### 15.3. Hot Keys and Load Distribution

A single key with excessive reads can saturate one Redis node, serialization CPU, or network bandwidth. L1 caches and replica reads can help, though more layers make invalidation harder. Choose based on access patterns, and observe hit rates, latency, and staleness windows rather than adding cache layers endlessly.

## 16. Choosing Policies When Cache or Database Fails

Not every use case should fall back the same way.

### 16.1. Cache Is Unreachable

If Redis times out while the authoritative DB is still healthy, many read use cases can:

1. Measure cache errors separately and avoid excessive Redis retries.
2. Bypass Redis and read the DB directly within an appropriate concurrency limit.
3. Return authoritative data or a controlled error if the DB cannot absorb the extra load.
4. Apply circuit breakers and bulkheads to protect the DB from a cache stampede.
5. When the cache recovers, warm it gradually on demand rather than scanning and preloading everything unboundedly.

**Do not default to:** “If cache breaks, send 100% of requests straight to DB immediately.” A shared cache often absorbs massive read volume; fallback must regulate load.

### 16.2. Authoritative Database Is Unreachable

At this point, classify business operations:

| Business Operation | Can Cached Data Be Returned? | Recommendation |
|---|---|---|
| Public article list | Possibly, if staleness is disclosed | Show stale data with an appropriate label |
| Product recommendations | Possibly, if only for discovery | Do not finalize inventory using recommendation values |
| Purchase confirmation | Should not confirm using cached inventory | `PENDING`, `503`, or appropriate workflow |
| Money transfer | Must not decide ledger posting from cache | Reject/defer; reconcile once source recovers |
| Critical authorization | Usually must not allow based on unverified stale state | Fail-closed or dedicated guaranteed auth mechanism |
| Historical report figures | Possibly, if requirements permit an older cutoff | Disclose data refresh timestamp |

Fail-open vs. fail-closed is a **business and security decision**, not just a cache library setting.

### 16.3. Data Can Be Wrong Without Ever Expiring

If a cache key omits `tenantId`, a cache hit technically “succeeds” yet returns someone else's data. If a serializer changes schema between application versions, a cached payload can be misinterpreted. If a permission update was not invalidated, an unexpired TTL does not make the old permission valid.

Do not treat a high cache hit rate as the sole quality metric. Check **key correctness, data age, version mismatches, and divergence detection**.

## 17. Observability: Measuring Both Performance and Consistency

A good caching system reduces load while meeting its freshness contract. Track both metric groups.

| Metric | Explanation | Signal Worth Investigating |
|---|---|---|
| Cache hit/miss ratio | Percentage of requests served from cache | Sudden miss spike, cold start, key churn |
| Cache get/set latency | Redis/Caffeine and network latency | Cache slower than DB for simple queries |
| Cache error/timeout | Number of unresponsive cache calls | Fallback causing increased DB load |
| Entry age and remaining TTL | Age of cached data when served | Entries older than contract allows |
| Version mismatch | Sampled comparison against authoritative source | Stale cache entries persisting too long |
| Invalidation lag | From DB commit to cache processing signal | Outbox/broker/consumer backlog |
| Outbox backlog oldest age | Oldest unpublished invalidation intent | Stopped worker or prolonged retry failures |
| DB QPS/CPU/lock wait | Load on authoritative source | Stampede or unbounded fallback |
| p50/p95/p99 API latency | User experience | Misses or prolonged distributed lock waits |
| Load failure/duplicate loader | Multiple workers loading the same key | Single-flight/lease needs review |
| Security-sensitive stale count | Revoked permissions still used from cache | Critical security issue |

### 17.1. Shadow Reads to Measure Divergence

For a small percentage of read requests where query budget allows, you can fetch the cached value and then **query the DB for comparison** without affecting the current API decision, comparing versions or data hashes:

~~~text
Request sample
   |
   +-- cache.get(P1) -> v7
   |
   +-- DB authoritative -> v8
   |
   +-- metric cache_version_lag = 1
   +-- log correlationId and non-sensitive metadata
~~~

Only perform shadow reads at a controlled rate so measurement does not become heavy DB load. For continuously updated data, remember cache and DB may be read at two different instants; a mismatch is not necessarily a contract violation if the application tolerates staleness.

### 17.2. “Freshness” Metrics Must Be Defined

Statements like “cache updates almost instantaneously” are hard to verify. Measurable targets are better:

- 99% of invalidation signals are applied within a defined duration.
- Public catalog entries are not served past the disclosed freshness age.
- Checkout flows always verify price and inventory at the authoritative source before finalizing.
- Authorization APIs do not use copies exceeding the permission revocation policy.

Do not promise “every read sees new data immediately after commit” when the design uses cache-aside and asynchronous invalidation. If the contract requires **linearizable read-after-write**, use an appropriate protocol and read source rather than merely shrinking TTL.

## 18. Designing Tests Specifically for Race Windows

### 18.1. Stale Re-Population Test

Create two threads or two processes coordinated with a barrier:

~~~text
Initial state: DB version=7, cache MISS.

Thread T1: cache get -> MISS
Thread T1: DB select -> version=7
            [pause before cache SET]
Thread T2: DB update -> version=8 and COMMIT
Thread T2: DEL cache
Thread T1: SET cache version=7
Thread T3: GET cache -> version=7 (stale)
~~~

**Goal:** prove simple invalidation does not provide strong consistency. Then test version/generation solutions or verify a TTL policy whose staleness bound matches expectations.

### 18.2. Crash-After-Commit Test

~~~text
Writer:
  DB UPDATE + INSERT outbox
  COMMIT
  [process crash before publish]

Dispatcher after restart:
  Read unpublished outbox
  Publish event
  Invalidation consumer
~~~

Verify that intent is not lost, events can be retried, duplicates do not corrupt state, and backlogs are drained. **Do not use this test as proof that the cache already has new data right at commit:** that is a different goal.

### 18.3. Out-of-Order Event Test

Send change events for the same `productId`:

~~~text
PriceChanged version=10
PriceChanged version=9 (arrives late)
PriceChanged version=10 (duplicate)
~~~

If the consumer uses events to `SET` the cache, version 9 must not overwrite v10. If the consumer only runs `DEL`, you must still test loader races and the version floor rather than only checking that `DEL` can be called repeatedly.

### 18.4. Key Isolation and Dependent Invalidation Tests

- Two tenants with the same `productId` but different prices must have two independent keys.
- Two users with different permissions must not receive the same sensitive cached response if the contract differs.
- When price changes, do detail, listing, search, and CDN caches expose old prices beyond the allowed window?
- When payload schema is updated, can new code decode old entries or fall back safely?
- When Redis disconnects, does the DB suffer a stampede from all instances?
- When Caffeine L1 on one node misses an event, do TTL or versioning recover it?
- When a read replica lags, does a commit-verification request accidentally read stale data?

### 18.5. Integration Tests and Real Environments

Fake-cache unit tests help verify hit/miss flow, but cannot simulate TTL, eviction, networking, cache failover, Redis atomic operations, or DB transactions. Integration tests with real PostgreSQL/Redis are needed when outcomes depend on specific semantics, along with controlled concurrent request and fault-injection tests.

Do not use random `Thread.sleep` as a primary race-testing strategy; use latches/barriers to pause at deterministic points. Verify business invariants, not just cache call counts.

## 19. Case Study: Price Updates in an E-Commerce System

### 19.1. Requirements

A product has:

- Authoritative price stored in the Product DB.
- Display price in Redis and CDN allowed to be briefly stale.
- Checkout price **must be confirmed at order placement time**.
- When an administrator changes the price, reads must converge to the new price.
- If the cache system is disconnected, the administrator must still know whether the DB update committed.

### 19.2. Design

~~~mermaid
flowchart TD
    A["Admin updates price"] --> B["Product Service transaction"]
    B --> C[("Products DB: price + version")]
    B --> D[("Outbox: PriceChanged")]
    D --> E["Dispatcher + Broker"]
    E --> F["Invalidate Redis/CDN/L1"]
    G["Product page GET"] --> H{"Cached view fresh enough per policy?"}
    H -->|Yes| I["Display cached price"]
    H -->|No| J["Read DB and cache with staleness bound"]
    K["Checkout"] --> L["Verify price and inventory at authoritative source"]
    L --> M["Commit order per business rules"]
~~~

Main flow:

1. Admin submits the new price with `expectedVersion`.
2. Product Service uses a version-conditional `UPDATE` and writes to the outbox in the same transaction.
3. After commit, the dispatcher publishes the event; cache layers invalidate or refresh by version.
4. `GET` product page may serve cached values within the disclosed staleness bound.
5. Checkout **does not trust cached price/inventory as the final decision**; it validates the effective price and reserves quantity via conditional transaction per policy.
6. If checkout detects the price changed, the API returns a response asking the user to confirm the new price rather than silently charging the cached price.
7. All events/workers have lag metrics and crash recovery paths.

### 19.3. Failures to Question

| Incident | Consequence of Naive Design | Protection |
|---|---|---|
| DB commits successfully but JVM dies before DEL | Cache keeps old price | Outbox recovery + bounded TTL |
| Loader reads v7 then SETs after v8 invalidation | Old copy comes back | Version/generation or bounded acceptable staleness |
| Redis does not respond | Product page fails even when DB is healthy | Bounded fallback and circuit breaker |
| Redis reports stock=5, DB has only 1 | Overselling if cache is trusted | Atomic UPDATE/constraint at authoritative source |
| Event v8 arrives after v9 | Cache gets overwritten if processed without version check | Monotonic version/CAS |
| CDN caches response by productId without tenant | Price or info leak across tenants | Key scoping and HTTP cache policies |
| Reading lagging replica after admin commit | Admin does not see updated price | Read-your-writes via primary or appropriate replica consistency |

## 20. Self-Check Exercises

### Exercise A — Cache Has Higher Quantity Than DB

Redis has `available=5`, PostgreSQL has `available=1`. Two users each want to buy 1 unit.

**Question:** Which data has authority to decide availability? State a safe update method.

**Hint:** Authoritative inventory or an authoritative reservation system must decide. With a single PostgreSQL row model, use `UPDATE ... SET available = available - 1 WHERE available >= 1` inside a transaction; do not rely on the cached value to confirm both orders.

### Exercise B — Does TTL Guarantee Freshness?

The product detail cache has `TTL=5 minutes`. An admin changes the price after 10 seconds.

**Question:** For the next 4 minutes and 50 seconds, can the cache be stale? What does TTL help with?

**Hint:** Yes. TTL bounds how long an un-invalidated entry lives; it does not guarantee the cache is always accurate before expiration. Use invalidation to reduce staleness, while still designing for races and lost events.

### Exercise C — Evict After Commit Yet Still Wrong

T1 misses cache and reads v7. T2 updates DB to v8, commits, and calls `DEL`. Afterward T1 calls `SET` v7.

**Question:** Why is DB commit before `DEL` insufficient? How do you handle it?

**Hint:** Race reloading stale data after invalidation. You can use a version/generation floor, loader synchronization protocol, or restrict caching to use cases that tolerate staleness. Also check the case where the key was deleted.

### Exercise D — Same Key for Two Tenants

Two tenants share `productId` `P1` with different prices. The cache key is just `product:P1`.

**Question:** What technical and security bugs can occur?

**Hint:** Cache collision leading to serving wrong prices or leaking data between tenants. Keys must include tenant and every factor determining representation/access rights.

### Exercise E — Deleting Redis Before UPDATE

A service `DEL`s the key and then `UPDATE`s the price in the DB, but the DB transaction eventually rolls back.

**Question:** Is source data lost? What is the consistency issue?

**Hint:** Source data is not necessarily lost; Redis suffers a miss and may reload the old price. The main issues are harder ordering coordination, extra load, and cache-fill races; there is no automatic atomicity across the two systems.

### Exercise F — Read Replica After Write

An API commits an order on primary, then a `GET` on a replica returns the old status.

**Question:** Does this prove the `COMMIT` failed?

**Hint:** No. The replica may lag. Read-your-writes requires reading the authoritative source or an agreed replica synchronization mechanism.

### Exercise G — When Permission Is Revoked

A system caches access permissions for 10 minutes; an admin revokes a permission, yet the cache still reports `true`.

**Question:** Why cannot this be equated with caching a product page?

**Hint:** Stale permissions can cause a security incident. Strict freshness policies or fail-closed behavior are required rather than just optimizing hit rate.

### Exercise H — What Does Outbox Guarantee?

The DB commits a new price and an outbox event. The dispatcher crashes, then restarts and emits the event twice.

**Question:** What problem does outbox solve, and what problems remain?

**Hint:** Intent is not lost after commit; the consumer needs idempotency. The cache still has a staleness window, events can arrive duplicated or out of order, and loaders can recreate stale entries after `DEL`. Versioning/TTL/monitoring are needed per contract.

## 21. Pre-Production Caching Checklist

- [ ] Each data type has a clearly identified owner/authoritative source.
- [ ] Cache, read replica, materialized view, and search index are distinguished by update point.
- [ ] Use cases that accept staleness vs. use cases that must check the authoritative source are defined.
- [ ] Cache keys include tenant, identity/scope, schema version, and data variants when needed.
- [ ] Stale inventory/balance/permission values are never used as final business decisions.
- [ ] Appropriate TTL and eviction policies exist, without treating TTL as a freshness guarantee.
- [ ] DB write paths, invalidation order, and cache-miss stale-reload races are addressed.
- [ ] If using version/CAS, deleted-key and out-of-order event cases have been verified.
- [ ] If invalidation must survive crashes, an outbox/worker and backlog monitoring are in place.
- [ ] `@CacheEvict` or `afterCommit` callbacks are not treated as a distributed transaction.
- [ ] Fallback/backpressure exists on cache failure so the source DB does not suffer a stampede.
- [ ] If using L1/L2/CDN, invalidation and TTL are considered at each layer.
- [ ] Negative caches are created only after confirmed not-found results, with reasonable TTLs.
- [ ] All critical business mutations are verified at the authoritative source.
- [ ] Metrics exist for hit/miss, entry age, invalidation lag, version mismatch, and DB load.
- [ ] Tests cover crashes, concurrent loaders, duplicate/out-of-order events, and staleness handling.
- [ ] A path exists to rebuild the cache from the authoritative source if cache is cleared/lost/corrupted.

**Remember:** Caching speeds up **reading data**, but does not make it the authority on **which data is correct**. A Java persistence designer must distinguish an authoritative source commit from replica/copy updates, explicitly specify acceptable staleness, resolve invalidation races, and place critical invariants inside protected transaction boundaries. A cache that can be safely wiped and rebuilt is a strong sign that authoritative and cached roles have been properly separated.
