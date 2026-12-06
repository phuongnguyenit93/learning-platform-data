# Why Caching Always Introduces a Data Synchronization Problem

## Learning Objectives

After this lesson, you can:

- Explain why storing a copy in a cache introduces data consistency issues, even when the cache is only used to speed up reads.
- Identify the intervals during which cached data diverges from the data source, especially with concurrent requests and multiple running instances.
- Distinguish the roles of TTL, eviction, invalidation, versioning, and write strategies; choose consistency levels according to business requirements.
- Design a cache update workflow accounting for transactions, connection loss, out-of-order updates, and cache stampedes.
- Propose ways to observe and test data freshness and evaluate the cost of synchronization mechanisms.

## 1. Caching Gives the System an Additional Copy of the Data

Suppose a service reads product prices from a database. Without a cache, all reads query the database. When a cache is added, the service usually reads from the cache first; only when the data is missing (*cache miss*) does it read the database and store the result in the cache.

```mermaid
flowchart LR
    C[Client] --> A[API]
    A -->|Read first| K[(Cache)]
    K -->|Hit: return copy| A
    A -->|Miss: read origin data| D[(Database)]
    D -->|Result| A
    A -->|Store result for later reads| K
```

The immediate benefits are lower latency on repeated reads and reduced database load. Yet from this point on, the system has **at least two states to coordinate**: the authoritative data in the database and the copy in the cache. When the database changes, the cache does not automatically know about the change unless there is a mechanism to update, delete, or verify the copy.

In this lesson, the **source of truth** is the authoritative location that defines valid values for the business, such as the product table in the database. The cache is merely a copy serving fast reads. This rule clarifies where to verify values when the two sides differ.

Consider product `product:42`:

| Timestamp | Database | Cache | What Happens |
| --- | --- | --- | --- |
| T0 | Price 100,000 VND | Price 100,000 VND | Both sides match |
| T1 | Price 120,000 VND | Price 100,000 VND | Database update transaction committed |
| T2 | Price 120,000 VND | Price 100,000 VND | Read request hits cache and gets old price |
| T3 | Price 120,000 VND | Key absent | Key is deleted; next read must reload |
| T4 | Price 120,000 VND | Price 120,000 VND | Cache is repopulated from database |

The **T1–T3** interval is the **staleness window**. During this window, the cache still responds fast, yet the answer can be wrong compared to the origin. If the business tolerates a stale price for a few seconds, this may be an acceptable trade-off. If the data is an account balance, inventory needed for reservation, or just-revoked access permissions, the consequences can be severe.

**Core point:** caching turns one problem—"where to read data?"—into two simultaneous problems: "how to read fast?" and "how to know whether the copy is still valid?". Optimizing the first often makes the second harder.

## 2. Why Synchronization Is Not Simply "Update Database Then Delete Cache"

### 2.1. Database and Cache Typically Do Not Share a Transaction

A database transaction can ensure that changes inside the database commit or roll back together. However, `DEL product:42` on Redis or `evict(42)` in Caffeine normally sits outside that transaction.

If you **delete the cache before the database commits**, another request can see a cache miss, read the old price from the database, and repopulate the cache. If you **delete the cache after commit**, there is a brief window where the cache still serves the old price. If the database commits successfully but the cache delete fails due to a timeout or network drop, the old copy can continue lingering.

Neither ordering of the two operations alone guarantees absolute simultaneous updates across both systems. Stronger guarantees require designing additional mechanisms for transactions, event logging, update ordering, versioning, and recovery.

### 2.2. Read and Write Requests Can Interleave

Even when every change deletes the cache **after commit**, a race condition can still happen with the *cache-aside* pattern:

| Timestamp | Read Request R | Write Request W |
| --- | --- | --- |
| T0 | Cache miss; reads `version=1`, price 100,000 VND from DB | — |
| T1 | Processing, has not written to cache yet | Updates DB to `version=2`, price 120,000 VND and commits |
| T2 | — | Successfully deletes `product:42` in cache |
| T3 | Writes stale result `version=1` into cache | — |
| T4 | Another request reads cache and sees price 100,000 VND | — |

Here, the invalidation command **was not lost**, yet it still failed to prevent stale data from reappearing. This is a classic example showing that the observed ordering across requests can differ from the intended business ordering.

TTL will eventually expire that copy over time, but does not immediately solve the stale read bug. For data requiring high consistency, you can use **monotonically increasing versions**, conditional writes that only populate the cache if the version is still valid, or lock/serialize updates per key. Checking versions and writing to the cache must be coordinated safely under contention; a separate `GET` followed by `SET` is insufficient to form an atomic guarantee.

### 2.3. Cache Copies Can Exist in Multiple Places

In a system with three API instances, if each instance uses **local Caffeine**, three different copies of `product:42` may exist. Deleting the key on instance A does not delete the copies on B and C. You need a mechanism to broadcast invalidations to all instances, or accept that each instance only updates when its TTL expires.

With **shared Redis**, instances look at a common cache space, making delete coordination easier. Even so, Redis and the database remain two separate systems, so transaction issues, race conditions, and lost invalidations still apply. If you add a local cache in front of Redis to cut latency, you introduce yet another layer of copies to synchronize.

### 2.4. Change Events Can Arrive Late, Duplicate, or Out of Order

Many applications do not update data through a single API alone. Data can change via batch jobs, other services, administrators, or CDC (*Change Data Capture*) streams. If cache deletion only lives in one application write path, other paths can miss it.

Even when using a message broker, a consumer can lag, receive duplicate events after retries, or receive an older update event after a newer one. If events carry data payloads and overwrite the cache directly, a delayed old event can overwrite a newer value. One way to mitigate risk is to include the data's `version` in the event and apply only newer versions via an appropriate conditional operation. With invalidation, duplicate deletes are usually harmless; what requires attention is a reload or stale write executing after a delete.

### 2.5. Eviction and Expiration Keep Cache State Constantly Shifting

**TTL** sets the lifetime of an entry; **eviction** can remove an entry earlier when space runs low or under policies like LRU. They bound copy lifetime and memory consumption, yet do not verify whether a copy still matches the database. Even a freshly loaded entry can already be stale if it just hit a race condition or read from a lagging database replica.

When many keys expire simultaneously, many requests can miss together and query the database, causing a **cache stampede**. Stampede protections (such as coalescing per-key loads, single-flight, time-bounded load locks, or TTL jitter) protect the data source, but do not by themselves solve consistency. Reusing an old value during a refresh remains a data-freshness decision that must be explicitly accepted.

## 3. How "Correct" Data Must Be Is a Business Requirement

Not all data requires immediate consistency. Before selecting technologies, write down a clear contract for freshness and out-of-sync cache behavior.

| Data Type | Examples | Typical Requirement | Design Direction |
| --- | --- | --- | --- |
| Rarely changing, low risk | Province lists, static informational pages | Tolerates staleness of minutes or hours | Relatively long TTL, invalidation on change |
| Frequently changing | Display prices, user profiles | Tolerates a small lag window, must delete on update | Cache-aside with post-commit invalidation; fallback TTL |
| Sensitive to permissions or transactions | Access rights, stock for reservation, available balance | Must verify valid data at decision time | Read/check at origin with required guarantees; cache only supports reference display |

For example, a product page may tolerate a display price being stale for 30 seconds, whereas checkout must verify the valid price according to order-finalization rules. Likewise, a cached inventory count for showing "in stock" cannot replace an atomic reservation statement at the data source.

Three concepts must be distinguished:

- **Correctness at decision time:** which state does the business operation decide upon; is a stale copy allowed?
- **Freshness:** how far behind the source of truth the data seen by readers lags. This is a property to measure or constrain via SLA/SLO.
- **Consistency:** how readers observe the order of changes—for instance, never regressing to an older version, or always reading changes you just wrote yourself.

A 30-second TTL **does not mean** every read lags behind the origin by at most 30 seconds in every architecture. That assumption only holds approximately when TTL counts from load time, reloads pull from an up-to-date source promptly, no unbounded TTL extensions exist, and the read path does not reintroduce stale data. *Sliding expiration*, stale-while-revalidate, or reading from a lagging database replica all alter this guarantee.

## 4. Synchronization Strategies and Their Limitations

| Strategy | How It Works | Pros | Limits to Understand |
| --- | --- | --- | --- |
| **TTL-only** | Keeps entry until expiration, then reloads | Easy to implement, self-heals when notifications are missed | Serves stale data throughout validity window; can cause stampedes |
| **Cache-aside + invalidate** | Read: fetch from DB on miss; write: update DB and delete key | Common, caches only data actually used | Has an async window and read-fill vs. write-invalidate race |
| **Write-through** | Write path updates origin and cache in a unified workflow | Cuts stale duration if all writes pass through this path | Two systems can still fail midway; requires commit/retry rules |
| **Write-behind/write-back** | Writes cache first, pushes to origin later | Lowers write latency, can batch writes | Risk of data loss/delayed writes, wrong ordering; unsuitable when cache is a volatile copy |
| **Event/CDC invalidation** | Emits data change events to delete or refresh cache | Covers writes outside a single API, works multi-instance | Delivery lag, duplicates, drops; needs retries, ordering, and reconciliation |
| **Versioning/conditional update** | Attaches version to data; rejects older cache writes | Prevents version regression if check mechanism is atomic | Adds metadata, contention logic, and version management overhead |

No single strategy fits everywhere. A practical design typically **combines proactive invalidation with TTL as a safety net**, while using origin verification for operations that cannot rely on stale copies.

### Implementation Example with Spring Cache, Caffeine, and Redis

Spring Cache provides a convenient interface for reading and deleting cache entries. A cache-aside read method can be written as:

```java
@Cacheable(cacheNames = "productById", key = "#id")
public ProductView getProduct(long id) {
    return productRepository.findViewById(id)
        .orElseThrow(() -> new ProductNotFoundException(id));
}
```

On a cache hit, the method body normally does not execute; on a cache miss, the result is computed and cached. TTL and capacity are not configured by `@Cacheable` in this snippet; they must be defined on the cache provider. If "not found" results are also cached, design **negative caching** with an appropriate expiration, otherwise a newly created object may keep returning as non-existent.

On the write path, bind invalidation to the transaction's **commit outcome**, rather than deleting before confirming the database accepted the change. Example illustrating how to register a post-commit callback:

```java
@Transactional
public void changePrice(long id, BigDecimal newPrice) {
    productRepository.updatePrice(id, newPrice);

    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                Cache cache = cacheManager.getCache("productById");
                if (cache != null) {
                    cache.evict(id);
                }
            }
        }
    );
}
```

This code only addresses **deletion timing** when the transaction commits successfully; it does not yet solve lost connections, `evict` failures, the race in section 2.2, or syncing Caffeine across multiple instances. When recovery from failed invalidations is required, you can write an event into a **transactional outbox** inside the same database transaction, then run a worker to send and retry notifications post-commit, paired with TTL and monitoring for lagging events. This improves delivery reliability, though lag and concurrent updates still need handling.

Note: `@CacheEvict` is also commonly used to delete cache entries, but you must understand the execution order between cache advice and transaction advice in your specific Spring setup. Placing `@Transactional` and `@CacheEvict` on the same method does not by itself create a distributed transaction across database and cache. Proxy-based Spring annotations also have limits, such as internal calls from one method to another inside the same object bypassing proxy interception.

If the provider is **Caffeine**, `evict` on one instance affects only that instance's local cache. If the provider is shared **Redis**, instances see the key deleted in Redis; still, that does not mean Redis and the database commit together. Choosing local vs. distributed cache dictates the invalidation broadcast scope, network failure handling, and operational cost.

## 5. Designing a Viable Synchronization Workflow

For an API viewing products and updating prices, you can follow this sequence:

1. **Identify origin and write paths:** the database is the price source; list APIs, batch jobs, and services that can alter prices. Omitting a write path lets the cache go silently stale.
2. **Define the freshness contract:** how late display prices may be under stated operating conditions; where checkout must confirm the price. Specify behavior when cache or database fails.
3. **Design cache keys:** use `productById:{id}` or keys containing tenant when data is tenant-isolated. Do not share keys across values with different access permissions or contexts. Define serialization and entry schema evolution.
4. **Choose TTL and capacity limits:** derive from staleness tolerance, change rate, and database load. With many keys, add TTL jitter to avoid simultaneous expiration; monitor eviction efficiency and memory.
5. **Sync on commit:** after the database update succeeds, delete or refresh related keys. If multiple write paths exist, consider CDC/outbox events; design retries and duplicate handling.
6. **Resolve races and ordering:** for high-risk keys, include a version incremented on every update. When repopulating cache, prevent an older request from overwriting a newer version. If strong consistency is required, move the business decision to a guaranteed origin operation or use stronger coordination.
7. **Prevent stampedes without hiding stale data:** coalesce loads per key, consider pre-expiration refresh or controlled stale serving; never enable stale-while-revalidate for data that cannot be stale.
8. **Inject faults deliberately:** disconnect Redis temporarily, slow down database reads, break consumers, run concurrent writes and reads. Verify the system converges to the right version and has telemetry to catch divergence.

### When Should You Use Versioning?

Suppose a record has a `version` incrementing from 1 to 2 on each write. Storing `{value, version}` in the cache lets you detect an attempt to write back an older version. However, a version 1 entry can still be loaded **when the cache is empty** if the read path does not know the database has already moved to version 2. Preventing that requires a reliable version watermark or conditional writes coordinated atomically with invalidation signals. Versioning is a building block for guarantees, not an automatic guarantee just from adding a `version` field.

When the requirement is only **read-your-writes** (a user who just updated data must see their own change), one option is reading directly from the origin right after a write or tracking a per-session minimum version. Be sure to check how reads behave when routed to a lagging database replica.

## 6. What Should You Measure to Know Synchronization Is Good Enough?

A high **cache hit ratio** does not prove the data is accurate. A cache holding very stale data can even boast an impressive hit ratio. Observe at least two groups of metrics:

| Group | Metrics | Meaning |
| --- | --- | --- |
| Performance | Hit/miss ratio, p95/p99 latency, origin queries per second | Is the cache truly cutting latency and origin load? |
| Capacity | Entry count, memory usage, eviction rate | Is the cache keeping useful data within resource limits? |
| Synchronization | Lag from commit to invalidation completion | How long does the invalidation mechanism's staleness window last? |
| Freshness | Mismatch rate vs. origin in reconciliation samples, version age at read time | Are readers receiving still-valid data? |
| Reliability | Invalidation failures/retries, age of unprocessed outbox events | Is there a risk of dropped updates? |
| Load stability | Concurrent reloads per key, timeout rate when many keys expire | Are cache stampedes occurring? |

Distinguish **entry age** (`now - cache_load_time`) from **actual staleness age** (`now - origin_change_time` while the cache has not reflected the update). Entry age is measurable from the cache, yet does not directly confirm freshness. Measuring divergence requires sampled reconciliation against the origin, version tracking, or correlating commit timestamps with invalidation timestamps; account for the overhead of measuring.

An important concurrency test scenario:

1. Have request R miss the cache, read `version=1`, and deliberately pause right before writing to the cache.
2. Have request W commit `version=2` and finish invalidation.
3. Let R resume and write the stale value; send a new read request.
4. Verify behavior against the contract: can the system briefly read stale data, or must it block version regression? After the designed recovery window, the cache must converge to the valid value.

This test catches bugs that sequential "update → evict → get" flows usually miss.

## 7. Misconceptions to Avoid

- **"TTL solves synchronization."** TTL caps copy lifetime by expiration policy; data can become stale before expiration, and reloads can also fetch already-stale data.
- **"Deleting the cache after commit is completely safe."** There is still a lag window, possible key-delete failures, and races between cache misses and invalidation.
- **"Using distributed Redis makes all data consistent."** Redis provides a shared keyspace; it does not merge database writes and cache writes/deletes into a single transaction.
- **"Higher cache hits are always better."** High hits are meaningless if stale data causes bad decisions or requires excessive memory.
- **"Spring Cache decides freshness automatically."** Spring Cache is an abstraction over cache operations; TTL, eviction, cross-instance sync, and transactions must be designed alongside the provider and business workflow.

## 8. Self-Check

**Question 1.** Why can `UPDATE database` followed by `DEL cache` still leave the cache holding an old value?

*Suggested answer:* A cache-miss request may read the old version before the update commits, yet write that old version to the cache only after `DEL` finishes. Additionally, `DEL` can fail after the database commits.

**Question 2.** When is a 60-second TTL an appropriate choice?

*Suggested answer:* When business logic accepts the corresponding staleness window under explicit assumptions, the origin can handle miss load, and the system has recovery behavior for load failures. TTL must be evaluated together with loading, renewal, and read-source lag.

**Question 3.** When migrating from Caffeine to shared Redis, which synchronization problems shrink and which remain?

*Suggested answer:* Reduces the need to delete the same key separately across multiple API instances. Separate transactions between database and Redis, read/write races, lost invalidations, event ordering, and freshness of loaded data still remain.

## Conclusion

Caching speeds things up by keeping a copy closer to readers; every copy raises the question: **when the origin changes, who updates the copy, in what order, and what happens if a step fails?** That is the data synchronization problem. Good design starts from the staleness limit accepted by the business, selects appropriate mechanisms (TTL, invalidation, versioning, events), controls concurrency, and measures both performance and accuracy of returned data.
