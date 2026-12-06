# Determining Owner, Authoritative Source, and Sync Responsibility

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **business data owner**, **authoritative data source**, and **cache owner**.
- Identify where changes originate, read paths, write paths, and which party owns synchronization for each dataset.
- Define a contract for cache keys: data scope, invalidation triggers, acceptable staleness window, and recovery mechanisms.
- Divide responsibilities when a response combines data from multiple services, or when using Caffeine, Redis, and Spring Cache across multiple instances.
- Establish tests and metrics covering speed, origin load, correctness, freshness, and capacity.

## 1. Before Caching, Know Who Decides What Is Correct

In a **DATA_CACHING** system, caching cuts access latency and load on the data source. Yet every cached value is a **copy**. When the original changes, the copy updates only if a deletion, refresh, or reconciliation mechanism exists. Therefore, cache design needs three clear answers:

1. **Who is the data owner?** Which team or service defines the meaning, create/update/delete rules, read boundaries, and validity of the value?
2. **Where is the source of truth?** When two places return different values, which one holds business authority to arbitrate?
3. **Who owns synchronization?** Who emits change notifications, who consumes them, who deletes/refreshes the cache, and who detects and resolves failed notifications?

These roles need not belong to the same team. For instance, the Pricing service owns selling prices and commits pricing records; Product API owns the display-price cache; Redis merely stores the copy. Product API may read quickly, but cannot unilaterally decide what constitutes a valid price.

| Concept | Question | Example |
| --- | --- | --- |
| Business owner | Who defines valid values? | Pricing team managing pricing rules |
| Authorized write path | Which component may commit changes? | Pricing service |
| Source of truth | When copies disagree, which state wins? | Committed price in Pricing's authoritative store |
| Cache owner | Who defines keys, TTL, eviction, and reload logic? | Product API |
| Notification owner | Who ensures changes are broadcast to consumers? | Pricing plus outbox/CDC pipeline |
| Target sync owner | Who processes events, invalidation, and retries? | Product API / cache consumer |
| Operational owner | Who receives alerts and recovers stale data? | Product API in coordination with Pricing |

**Crucial distinction:** Permission to store a copy for fast reads does not grant permission to modify the source of truth. If two services independently edit the same field without conflict-resolution rules, that is a data-ownership bug; a short TTL will not fix it.

## 2. Mapping Data by Field, Origin, and Consuming Action

Do not start with "which table should we cache?", because a user-facing response often stitches together multiple sources. Instead, identify the **cacheable data unit**: a field, an entity, an aggregation, a list, or a search result.

### Example: Product Detail Page

A product page displays name, price, stock, and ratings:

| Field or Value | Owner | Source of Truth | Caching Rule |
| --- | --- | --- | --- |
| Name and description | Catalog | Data committed by Catalog | Can cache relatively long; invalidate when Catalog changes |
| Display price | Pricing | Effective price by product, market, and time | Bounded cache; update when price or pricing rules change |
| Available quantity | Inventory | Stock and reservations inside Inventory | May cache for display; verify authoritatively at checkout |
| Rating score | Reviews | Reviews and aggregations managed by Reviews | Controlled lag acceptable |

If you cache the whole response under key **productPage:42**, any change to price or inventory makes the entire response stale. Product API would have to subscribe to events from all sources and find every affected key. Splitting caches by data domain is often easier to synchronize, at the cost of extra reads and assembly overhead.

Before defining a key, answer:

- **Identity:** Does the value depend on productId, userId, tenantId, market, currency, locale, price tier, or permissions?
- **Blast radius:** Does editing one product affect one key, all search pages, or many carts?
- **Validity window:** How far may data drift from the source of truth under normal operation and during origin outages?
- **Purpose:** Display-only reference, or part of payment, reservation, or authorization decisions?
- **Deletion policy:** When an object is deleted, permissions are revoked, or a user requests erasure, are all related copies purged?

For example, a key with only productId is wrong if the same product has different prices per tenant or market. For permissioned data, even a detailed key **never replaces** verifying that the caller is authorized to read the data.

## 3. Source of Truth Is Not Just Any Place Holding a Copy

The same value may exist in a primary database, read replica, materialized view, search index, Redis, and local Caffeine memory. Not every location holding data has authority to decide what is true.

| Storage Location | Typical Role | Limitations |
| --- | --- | --- |
| Domain write database | Source of truth if designed as such | Guarantees apply only within the transaction model and scope defined by the system |
| Read replica | Scales read capacity | May lag behind primary; loading cache from a replica can load stale data |
| Materialized view / search index | Serves aggregations or search queries | Updates usually lag behind the source of truth |
| Redis cache | Distributed copy to reduce latency | Does not automatically detect DB commits, even when shared across instances |
| Local Caffeine | In-process copy | Each instance has independent state; deleting on A leaves B untouched |
| Event log | Change log or itself the source of truth | Must be explicitly architected; not every event stream is authoritative |

For composite data, a response may **lack a single source of truth**. For instance, an order total combines Pricing's base price, Promotion's discount, and regional tax. Each input has an owner; the calculation rule also needs a designated owner. When either the formula or any input changes, derived results may need invalidation.

If multiple writers are allowed to modify the same field, the contract needs explicit reconciliation rules: field-level write separation, a coordinator, versioning, or conflict arbitration. Never let accidental cache-update ordering decide "truth."

## 4. Inventorying All Paths That Mutate Data

An invalidation strategy works only if it covers **every mutation path**. Deleting the cache after an update API call is not enough if batch imports, admin tools, direct SQL fixes, or upstream service events also change data.

| Mutation Path | Example | Who Ensures Notification? |
| --- | --- | --- |
| Business API | Price updated via Pricing API | Pricing emits a signal for the committed change |
| Batch/import | Nightly price-sheet import | Job goes through controlled write path or standard change emitter |
| Admin/backoffice | Hiding a product | Catalog emits status change |
| Dependent rules | Promotion campaign expires | Owner of computed price identifies keys to refresh |
| Migration/manual SQL | Direct bulk record edits | Backfill/invalidation runbook or CDC covers the change |
| Permission revocation/deletion | User blocked, data erased | Owner emits delete event; cache owner enforces deletion and access checks |

Three common ways to close these gaps:

1. **Centralize writes** through the owning service so every mutation flows through the same publishing policy.
2. **Transactional outbox or CDC** to capture committed changes reliably, even if the publisher momentarily loses connectivity.
3. **TTL and periodic reconciliation** to bound copy lifetime and catch missed notifications.

These approaches can be combined. TTL only expires keys by policy; it never verifies whether a copy has drifted from the origin.

## 5. Dividing Sync Responsibility Across the Data Lifecycle

Instead of vague statements like "backend handles caching," assign ownership at every boundary:

| Stage | Lead Party | Specific Obligations |
| --- | --- | --- |
| Data definition | Domain owner | Field semantics, validity, permissions, and allowed staleness window |
| Authoritative write | Authorized writer | Transactions, write preconditions, ordering, and versioning |
| Change publication | Source owner / publisher | Publish committed changes only; ensure traceability and retries |
| Event application | Cache owner / consumer | Resolve affected keys, evict/refresh, handle duplicates and errors |
| Cache reload | Read-path owner | Read proper source, enforce timeouts, prevent cache stampedes |
| Quality monitoring | Cache owner + source owner | Track lag, detect staleness, handle missing or out-of-order events |
| Schema/key changes | Joint agreement | Version payloads, support rolling deploys, retire old keys |

Final accountability for each task must be unambiguous. When users see a wrong price, three statements—"Pricing committed," "Redis is healthy," and "Product didn't receive the event"—can all be true, yet the system still breaks its freshness contract.

### Caffeine, Redis, and Multi-Tier Caches

Suppose Product API runs three instances:

- With **local Caffeine**, each instance holds its own copy. Invalidating on instance A does not affect B or C. The cache owner must broadcast to all instances, use an acceptable TTL, or apply another mechanism to bound staleness.
- With **shared Redis**, instances share a single keyspace. Still, committing to Pricing's database and deleting from Redis belong to separate systems.
- With **Caffeine in front of Redis**, deleting from Redis leaves stale values in local caches. The contract must specify how and when both tiers are cleared.

Technology changes synchronization scope, not the requirement to assign clear ownership.

## 6. Writing a Contract for Each Cache Key Group

A short contract readable in code reviews and runbooks keeps everyone aligned on what "correct" means. The snippet below is an **illustrative design document**, not a YAML file ready to drop into Spring:

    cacheContract:
      name: product-display-price
      purpose: "Reference display price on product pages"
      domainOwner: Pricing
      sourceOfTruth: "Pricing committed price records"
      allowedWriters: ["Pricing service"]
      cacheOwner: "Product API"
      keyPattern: "displayPrice:v2:{tenantId}:{market}:{currency}:{productId}"
      valueSchema: "DisplayPriceV2 { amount, currency, sourceVersion }"
      acceptableStaleness: "30 seconds under defined operating conditions"
      sourceChangeEvent: "PriceChanged { eventId, productId, tenantId, market, sourceVersion }"
      onSourceChange: "Invalidate affected keys post-commit"
      missedEventRecovery: "TTL and version-based reconciliation"
      ttlSeconds: 30
      onCacheFailure: "Read Pricing with timeout and bounded retries"
      criticalDecision: "Checkout verifies valid price directly with Pricing"
      onCall: "Product API in coordination with Pricing"

Distinguish **freshness requirements** from **TTL mechanisms**: setting a 30-second TTL does not guarantee all responses stay within 30 seconds of the origin, especially with sliding expiry, lagging-replica reads, reload races, or intentional stale-on-error serving.

For list/search caches, modifying one product can affect many query/sort/page keys. The contract must pick a strategy: split out volatile fields, namespace by version, maintain a reverse index from product to affected lists, or use an appropriate TTL. "Delete key `productId`" cannot invalidate a list unless affected list keys are identifiable.

## 7. Synchronization Flow After Authoritative Changes

An illustrative flow for a price update:

    1. Admin submits price update to Pricing.
    2. Pricing updates price and increments sourceVersion in the database.
    3. In the same transaction, Pricing writes a PriceChanged outbox record.
    4. Transaction commits; publisher relays outbox to event bus.
    5. Product cache consumer receives event, resolves keys, and evicts Redis.
    6. Next request misses cache; Product reads Pricing and caches the new price.
    7. Monitoring tracks lag, retries, and reconciles unprocessed events.

An outbox prevents losing emission intent if the publisher fails right after commit, though messages can still be delayed or duplicated. Consumers must be idempotent. Deleting the same key repeatedly is generally safe, whereas **refreshing cache from event payloads** must avoid overwriting a newer version with an older version when events arrive out of order.

### Race Between Read Load and Invalidation

| Time | Read Request R | Write Request W |
| --- | --- | --- |
| T1 | Cache miss, reads price version 7 | — |
| T2 | Has not written cache yet | Commits price version 8 |
| T3 | Still processing old price | Consumer deletes cache per version-8 event |
| T4 | R writes price version 7 into cache | — |

The cache was deleted on time, yet still ends up holding the stale price. One mitigation uses monotonically increasing versions with **atomic** conditional writes, or reads the source of truth directly for high-consistency operations. However, merely adding a `sourceVersion` field does not automatically prevent races—especially when the cache is empty and a slow read populates it; you need reliable version watermarks or ordering coordination.

### Spring Cache Illustration

Product API might use Spring Cache around reads from Pricing:

    @Cacheable(
        cacheNames = "displayPrice",
        key = "#tenantId + ':' + #market + ':' + #productId"
    )
    public DisplayPrice getDisplayPrice(
            String tenantId, String market, long productId) {
        return pricingClient.getCurrentDisplayPrice(tenantId, market, productId);
    }

Here currency is assumed uniquely determined by market. If a market supports multiple currencies or price tiers, add those parameters to the key. TTL, eviction, serialization, and fault tolerance are configured on the cache provider, not generated by the annotation.

When the consumer receives a committed event:

    public void onPriceChanged(PriceChanged event) {
        Cache cache = cacheManager.getCache("displayPrice");
        if (cache == null) {
            throw new IllegalStateException("Missing displayPrice cache");
        }
        String key = event.tenantId() + ":"
                   + event.market() + ":"
                   + event.productId();
        cache.evict(key);
    }

This handler illustrates eviction only; it omits retry/ACK handling, duplicate events, race protection, event validation, and fan-out to Caffeine instances. With shared Redis, deleting a key takes effect for all clients sharing that cache; with local Caffeine, evicting on one instance is insufficient.

## 8. Assigning Responsibility When Sync Breaks

| Incident | Symptoms | Primary Owner |
| --- | --- | --- |
| Pricing committed, no event emitted | Outbox backlog, publisher/broker lag | Source owner and publisher operator |
| Event arrived, eviction failed | Consumer retries spike, cache key stays stale | Cache owner restores connectivity and retries |
| A few instances still return stale data | Local cache retains old price after Redis delete | Cache owner fixes fan-out / local TTL |
| Price reverts to an older version | Cached source version regresses | Source and cache owners investigate read-fill races |
| Batch edit emitted no events | Cache only fixes itself after TTL | Source owner adds publishing path or CDC |
| Checkout used stale display price | Order confirmed at wrong price per policy | Checkout verifies against authoritative pricing source |
| Mass key expirations together | Cache misses and origin p99 spike | Cache owner mitigates stampede via TTL jitter / coalescing |

Evaluating cache effectiveness must cover both **performance** and **sync reliability**:

- **Hit/miss ratio, p95/p99 latency, and origin QPS:** Is the cache actually reducing load?
- **Capacity, entry count, and eviction rate:** Is the cache operating within resource bounds?
- **Propagation lag:** How long from authoritative commit until invalidation completes?
- **Version mismatch or stale-response rate:** Are copies drifting from truth, measured via sampled origin comparison?
- **Retries, dead-letter queues, and unprocessed event age:** When notifications fail, does the system recover cleanly?

A cache holding stale values for a long time can still boast a high hit ratio. Hit ratio alone never proves data correctness. Also distinguish **entry age** (since cache load) from **staleness duration** (since the authoritative source changed).

## 9. Case Study Exercise: Shopping Cart Cache

Cart API stores a cart response containing product names, prices, customer-selected quantities, and stock-availability status in Redis. Cart does not own every field: Catalog owns names, Pricing owns prices, Inventory owns reservation capability; Cart only owns cart items and display totals.

Resolve the following questions:

1. **Who is the source of truth for each field?** Build a table with owner, commit point, and action on change.
2. **Which events make the cart cache stale?** Consider changes to price, name, inventory, selected quantity, and total calculation rules.
3. **What if one inventory change affects millions of carts?** Consider separating stock status from the cart snapshot or reloading on demand rather than deleting millions of keys unnecessarily.
4. **Who decides final price and stock when Checkout places an order?** Price is confirmed by Pricing rules, and reservation goes through a consistent Inventory operation; Cart's cached response mainly serves UX.
5. **What if invalidation events fail for 10 minutes?** Describe alerts, origin-read fallback, retry/reconciliation, and who owns each step.

**Deliverables:** A data-owner/source-of-truth map per field; an update–event–cache flow diagram; a list of affected keys; a staleness/TTL contract; a recovery runbook; and verification metrics.

## 10. Pre-Production Checklist

- [ ] Every cached field has a designated business owner and source of truth.
- [ ] All write paths (API, batch, admin, migrations, related events) are identified.
- [ ] Designated who publishes post-commit changes, who consumes, who evicts/refreshes, and who gets alerted.
- [ ] Cache keys include tenant, region, price tier, and permission context where needed.
- [ ] Separated display-only data that may tolerate lag from decisions requiring authoritative verification.
- [ ] Defined TTL, eviction, timeouts, retries, reconciliation, and recovery for missed events.
- [ ] Accounted for multiple instances, multi-tier caches, read replicas, and read/write races.
- [ ] Metrics exist for lag, stale mismatches, hit/miss, latency, and capacity.
- [ ] Tested delayed/duplicate events, cache failures, concurrent read/writes, and schema rollouts.

## Conclusion

A cache is trustworthy only when **who defines truth, who owns the copy, and who owns synchronization** are crystal clear. Before tuning TTLs or picking Caffeine, Redis, and Spring Cache, define data scope, map every mutation path, agree on sync contracts, and assign recovery owners. Only then do latency and origin-load reductions align with production requirements for correctness, freshness, and capacity.
