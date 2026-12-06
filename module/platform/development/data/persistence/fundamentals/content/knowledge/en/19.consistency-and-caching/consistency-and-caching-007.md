# The Role of TTL and Its Limits in Guaranteeing Correctness

An e-commerce site displays product prices from a cache to reduce database load. The cache is configured to expire after 30 seconds, so the team concludes: “Prices are always accurate, at most 30 seconds behind.” That conclusion **is not automatically true**. A value might have been loaded from a lagging replica, written back to the cache after an invalidation, or renewed on every access. In another scenario, even if a value is only a few milliseconds old, using it to finalize payment amounts can still violate business rules.

**TTL — Time To Live** — is the duration a cache entry is still considered valid under **the cache's time-based policy**. TTL helps control entry age, memory usage, and reload frequency. TTL **is not** a transaction, an integrity constraint, a sync protocol with the *source of truth*, or a promise against reading stale data in every scenario.

This lesson belongs to the **Consistency and Caching** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**. The goal is designing caches in Java applications grounded in data durability, transactions, isolation, and concurrency control: when cached data may serve reads, when the database must verify it, how to pick TTL by risk, how to prevent overwriting cache with stale data, and how to test actual guarantees.

## 1. What Does TTL Actually Define?

An entry can be described as:

~~~text
key          = product:42:price
value        = 250000 VND
cached_at    = 10:00:00
ttl          = 30 seconds
expires_at   = 10:00:30
~~~

Under an **expire-after-write** policy, without refresh/renewal operations, the cache considers the entry expired 30 seconds after write. On a read past expiration, the cache normally treats it as a **cache miss** and the application must reload from another source.

This speaks only to **the cache's clock**. It does not answer:

- Did `250000 VND` match the database right when it was loaded?
- Did the database change at `10:00:05`?
- After expiration, does the next reload read from an up-to-date replica?
- While one request was loading data, did another request commit a change and delete the cache?
- Is the cache serving stale data under a *stale-while-revalidate* policy?

Therefore, **“unexpired TTL” does not equal “accurate to current data”**; “expired TTL” does not equal an error either. It is simply a signal for how the system treats the entry.

### Distinguishing Related Concepts

| Concept | Meaning | Does It Replace TTL? |
| --- | --- | --- |
| **Cache hit/miss** | Whether a usable entry was found per cache policy | No; a hit can hold stale data |
| **Expiration** | Policy treating an entry as no longer valid by time | Where TTL is typically applied |
| **Eviction** | Dropping entries to free memory or satisfy capacity rules | No; entries can be evicted **before** TTL expires |
| **Invalidation** | Actively removing/marking entries invalid when data changes | Complements TTL, yet has race conditions |
| **Refresh** | Reloading an entry, synchronously or in background | May reset entry age; not guaranteed to read fresh data |
| **Version/revision** | Marker of data changes at the source | Detects version order; does not replace expiration policies |
| **Consistency** | Relationship between observed values and update history | Requires guarantees across the whole read/write path, not TTL alone |

## 2. Timeline: TTL Does Not Keep Data Updated Automatically

Suppose a cache-aside application reads from the primary database with a 30-second TTL:

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Cache
    participant DB as Primary Database
    U->>C: 10:00:00 GET price:42
    C-->>U: Miss
    U->>DB: SELECT price
    DB-->>U: 250000, version=7
    U->>C: SET 250000, TTL=30s
    Note over DB: 10:00:05: price changed to 270000, version=8
    U->>C: 10:00:20 GET price:42
    C-->>U: Hit 250000 (stale yet unexpired TTL)
    U->>C: 10:00:31 GET price:42
    C-->>U: Miss after expiration
    U->>DB: SELECT price
    DB-->>U: 270000, version=8
~~~

The cached value became **stale** when the database committed the change at `10:00:05`, not when TTL expired. Without invalidation/refresh, the cache keeps returning `250000` for requests arriving before expiration.

In this simple model, the gap between **a DB change** and **an existing entry** can approach the TTL if the DB changes right after loading. Still, saying “30-second TTL means never stale past 30 seconds” is only a **conditional bound**: the cache must strictly reject expired entries, avoid erroneous renewals, all refills must read from a sufficiently fresh source, no race writes old data back, and no other cache layer has its own policy.

If a post-expiration reload reads a **lagging replica**, the cache can store the old value with a **fresh 30-second TTL**. Hence staleness measured from the DB price change can exceed 30 seconds. TTL limits **entry age since written to cache**, not **lag behind source mutations**.

## 3. Four Measurements Not to Conflate

When evaluating “is the cache fresh?”, distinguish:

1. **Entry age**: time elapsed since the cache wrote the entry currently served.
2. **Source change age**: time elapsed since source data changed without the cache reflecting it.
3. **Replication/indexing lag**: time for a committed source change to become readable via replica/search/read model.
4. **User-visible staleness**: duration during which users actually observe values violating product expectations.

Example:

~~~text
09:59:40  Primary database updates to v8.
10:00:00  Cache miss; app reads replica still at v7.
10:00:01  Cache stores v7 with 30-second TTL.
10:00:29  User reads v7 from cache.
~~~

The entry is under 30 seconds old, yet the value is **nearly 49 seconds** behind primary at `10:00:29`. If the replica continues lagging and serves the next refill, divergence stretches further.

Never lump these measurements under one label “TTL lag.” To commit to updating data within a timeframe, specify **where measurement starts** (primary commit, CDC update, event publish, or cache write) and **where it ends** (cache updated or request observes new copy).

## 4. Cache-Aside: Simple Yet No Free Coherence

In **cache-aside** (lazy loading), the application proactively checks cache first, reading the database and writing cache on miss:

~~~mermaid
flowchart TD
    A[Receive read request] --> B[GET key in cache]
    B --> C{Valid entry per cache?}
    C -- Yes --> D[Return cached value]
    C -- No --> E[Read source of truth]
    E --> F[Store result with TTL]
    F --> G[Return read result]
~~~

Steps:

1. Build a stable cache key, including tenant/locale/currency and result-affecting factors as needed.
2. Read cache; on hit, return value **if** the use case allows caching at that consistency level.
3. On miss, query the selected data source and map to a cache DTO with a clear schema.
4. Store result with TTL, then return data.

Benefits: readable code, infrequently accessed data need not stay in cache, cache can be lost and rebuilt. Limitation: **between DB read and cache write, the data source may have changed**. TTL does not stop this race.

### Cache Keys Are Also Part of Correctness

Suppose the cache key is just `product:42:price`, while the API returns different prices per tenant, promotion, or currency. Even with a 1-second TTL, a user can receive **a price from another context**. Keys must encode all parameters altering values; authorization-gated data must never be fetched solely by client-provided keys skipping permission checks.

Never use TTL as a Band-Aid for poorly designed cache keys or cross-tenant data mixing.

## 5. Race Between Cache Miss, DB Commit, and Invalidation

Suppose two requests run concurrently:

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant DB as DB
    participant W as Writer B
    participant C as Cache
    A->>C: GET price:42 -> miss
    A->>DB: SELECT price
    DB-->>A: v7 (250000)
    W->>DB: UPDATE price=v8; COMMIT
    W->>C: DEL price:42
    C-->>W: Deleted / key absent
    A->>C: SET price=v7, TTL=30s
    Note over C: Stale data reinserted after invalidation
~~~

This is **stale repopulation**: deleting cache after commit **right on time for each writer** still fails to eliminate races with readers loading older data. Without additional guards, `v7` can survive until TTL expires even though the DB is at `v8`.

Consequences:

- **Delete cache after DB commit** is a widespread strategy, yet does not imply linearizability between DB and cache.
- **Delete cache before DB commit** is even riskier: a reader can miss, read `v7` while the transaction is uncommitted, and refill `v7`; then DB commits `v8` and nobody deletes the newly populated entry.
- “Delete a second time after a delay” (*delayed double delete*) can shrink some race windows, yet without proven synchronization/time bounds **is not a strict correctness guarantee**.

TTL in this example acts as **an upper bound on how long the mistakenly populated `v7` entry lives**, assuming expiration works properly; it does not prevent the mis-fill.

## 6. Writing DB and Invalidating Cache: Order Matters

With an RDBMS source of truth, an update usually needs a logical order:

~~~text
1. BEGIN DB transaction.
2. Check business invariants, execute UPDATE/INSERT.
3. COMMIT transaction.
4. Invalidate or update related cache entries.
~~~

Doing step 4 **before commit** can let readers populate unupdated data into cache. However, simply calling `DEL` at step 4 **after commit** leaves a failure gap: the process can crash right after commit **before invalidating**.

If staleness within TTL is tolerable, the app can pick the simpler model and document that limit. If invalidation recovery is required, you can:

- Write an **outbox event in the same transaction** as the primary data change.
- After commit, a worker reads the outbox and dispatches invalidation or cache-update events.
- Use event IDs/idempotency so consumers tolerate redelivery.
- Monitor backlog, retry with backoff, and run reconciliation when pipelines fail.

~~~mermaid
flowchart LR
    A[DB transaction: UPDATE + INSERT outbox] --> B[COMMIT]
    B --> C[Outbox worker]
    C --> D[Cache DEL or update]
    C --> E[Retry / observe errors]
    E --> D
~~~

**Outbox does not create an atomic transaction between DB and cache.** It makes invalidation events crash-recoverable, yet between commit and worker processing a stale window remains; events can also arrive late or out of order. Add version checks or authoritative read paths if the business cannot tolerate that gap.

### Caution with Spring Post-Commit Callbacks

`@TransactionalEventListener(phase = AFTER_COMMIT)` or `TransactionSynchronization.afterCommit()` helps prevent pre-commit invalidation. They are useful, yet if the process dies after DB commit and before the callback succeeds, in-memory-only events can be lost. **Post-commit callbacks do not replace a durable transactional outbox.**

## 7. TTL Does Not Protect Business Invariants

An **invariant** is a condition that must hold for business state, such as:

- Inventory quantity must never be negative.
- Two people must not book the same confirmed seat.
- Balance must not exceed the granted limit.
- An account whose permissions were revoked must not continue performing sensitive actions.
- One idempotency key must not produce two payments/orders.

To protect invariants, **write decisions must be checked at the authoritative source** via database constraints, conditional updates, transactions, locking, or storage-appropriate coordination. You cannot do:

~~~text
GET cache:stock:p42 -> 1
If stock > 0: accept order
UPDATE DB stock = stock - 1
~~~

and call it safe merely because `TTL = 500 ms`. Two requests can both read `1` within those `500 ms`, both confirm orders, and corrupt inventory.

PostgreSQL example:

~~~sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE product_id = :productId
  AND available >= :quantity;
~~~

The application must check the updated row count. If `1` row: the request satisfied the stock condition **at the moment of update**. If `0` rows: do not confirm stock reservation; further classify whether out of stock or ID non-existent. When reservations/orders must also be written, all related steps need an appropriate transaction.

Cache can **display** “about 1 item left,” yet at **confirmation** the source must be checked and committed properly. A small TTL does not turn a cache into a transaction lock.

## 8. Choosing TTL by Data Risk Level

There is no single right TTL for everything. The first question is not “30 seconds or 5 minutes?” but: **if the cache is stale, what is the consequence, and can it be corrected by checking at decision time?**

| Data | Staleness Sensitivity | Suggested Strategy |
| --- | --- | --- |
| Avatars or rarely changed product descriptions | Usually low | Moderate/long TTL, invalidate on edit if needed |
| Featured product lists | Low to medium | TTL and background refresh; tolerate disclosed lag |
| Display price | Medium to high | Short TTL + invalidation/version; **recompute price at checkout** |
| Display stock | Medium | Cache for reference; reservation must check DB |
| Balance or quota for authorizing transactions | Very high | Authoritative source/transaction for decisions; cache only as projection if allowed |
| Recently revoked access permission | High security impact | Never rely solely on TTL to enforce immediate revocation |
| Non-critical feature flags | Usually moderate | TTL/refresh with explicit drift policy |
| Idempotency response records | High | Persist durably across retry window and business key; cleanup TTL must follow rules |

An application may allow displaying a cached balance on a dashboard while **forbidding** its use to approve money transfers. The same data can have two **read contracts**: fast informational reads and strongly consistent decision reads.

## 9. Expire-After-Write, Expire-After-Access, and Refresh

Expiration mechanisms carry different semantics:

| Policy | Clock Starts From | Important Detail |
| --- | --- | --- |
| **Expire after write** | Creation/latest write of entry | Repeated reads do not extend that copy's absolute age |
| **Expire after access** | Last read/write counted as access | Hot entries can stay alive indefinitely under steady traffic |
| **Refresh after write** | Last write triggers refresh opportunity | May keep serving old copy during refresh depending on cache |
| **Fixed absolute expiration** | Predetermined wall-clock time | Fits events/values expiring at a specific hour |
| **TTL + stale-while-revalidate** | Fresh lifetime and permitted stale window | Requires a separate max stale budget |

For example, `expireAfterAccess(30s)` on a cache receiving millions of reads per minute **does not** guarantee every entry refreshes at least every 30 seconds. Each access pushes expiration forward, keeping old copies around very long.

`refreshAfterWrite(30s)` in a refresh-capable cache can start reloading on the next read while returning **the old value** until refresh finishes. Never call that a freshness deadline if the library permits stale responses.

Caches supporting multiple policies together must be tested for exact semantics; `expire` and `refresh` do not share one identical cross-product contract.

## 10. Redis TTL: Expiration vs. Eviction and Durability

Redis supports setting expiration when writing keys:

~~~redis
SET product:42:price "250000:v7" EX 30
TTL product:42:price
~~~

`SET ... EX 30` writes both value and 30-second expiration in one command. `TTL` usually returns remaining seconds, with special values for missing keys or keys without expiration. Redis also offers millisecond precision such as `PTTL`.

Design mistakes to avoid:

- Calling `SET key value` **then** `EXPIRE key 30` as two separate commands: if the app crashes in between, the key can persist **without a TTL**. Prefer combined commands or suitable atomic operations.
- Calling plain `SET` on an expiring key without intentionally preserving/resetting TTL: this behavior can **wipe the old expiration**; check options for your Redis version.
- Treating post-commit `DEL` as atomic with the DB transaction: Redis does not join the DB transaction merely by sitting in the same Java method.
- Treating `maxmemory` eviction like TTL: Redis may evict keys early due to memory pressure per policy, or keep unexpired keys. TTL is an expiration policy; eviction is a resource policy.

Redis handles expiration actively and lazily on access; physical memory reclamation might not occur at the exact millisecond of expiry, though expired keys are normally no longer returned via standard reads. Do not assume key listings or replicas reflect physical deletion instantaneously.

**Redis cache is not a database backup.** Depending on persistence, replication, and failover settings, Redis data can be lost when processes/hosts fail. Services using caches must be able to recover from the source of truth and handle misses.

## 11. Java/Caffeine: In-Process Cache with Expire-After-Write

A local cache suits frequently read, reloadable data. Example using **Caffeine** (a Java caching library) to store display pricing:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.math.BigDecimal;
import java.time.Duration;
import java.util.Objects;

public final class ProductPriceReader {
    public record PriceView(
            String productId, BigDecimal amount, long revision) {}

    public interface PriceRepository {
        // Read from authoritative data source for display operations.
        // Never return null; missing products must be reported per contract.
        PriceView load(String productId);
    }

    private final PriceRepository repository;
    private final Cache<String, PriceView> cache =
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(Duration.ofSeconds(30))
                    .build();

    public ProductPriceReader(PriceRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public PriceView readForDisplay(String productId) {
        Objects.requireNonNull(productId);
        PriceView cached = cache.getIfPresent(productId);
        if (cached != null) {
            return cached;
        }

        PriceView loaded = repository.load(productId);
        cache.put(productId, loaded);
        return loaded;
    }

    public void invalidateAfterCommittedChange(String productId) {
        cache.invalidate(productId);
    }
}
~~~

This example is **for display reads**, not checkout price guarantees. Add authorization/tenant into keys if prices depend on tenant or user. `readForDisplay()` uses `getIfPresent` then a separate `put`, so it has the **stale repopulation race** from Section 5. Switching to an atomic per-key loader (such as Caffeine's `cache.get(key, mappingFunction)`) helps limit duplicate loads within **one instance** per API behavior, yet **does not create atomicity with DB commits and cache invalidations**, nor synchronize across JVMs.

In Spring apps, `@Cacheable` and `@CacheEvict` can be used, yet **eviction timing relative to DB commit**, timeouts, serialization, and TTL semantics depend on the cache manager/provider and transaction boundaries. Annotations do not automatically create distributed transactions across DB and cache.

### Local Caffeine and Multiple Instances

With three API instances, each instance holds its own cache:

~~~text
API-A cache: price v7
API-B cache: price v8
API-C cache: cache miss
Database:    price v8
~~~

Calling `invalidate()` in API-B does not delete API-A's entry. If nodes must update nearly simultaneously, you need distributed invalidation, a shared cache, or acceptance of per-node staleness windows. For strict write-time accuracy, authoritative reads/writes must still apply.

## 12. Cache Stampede and TTL Jitter

When thousands of popular keys expire together, many requests can miss simultaneously and hit the DB. This **cache stampede/thundering herd** overloads the source right when caching was meant to offload it.

Example: 10,000 keys loaded at 12:00 with a 60-second TTL:

~~~text
12:00:00 — 10,000 keys placed in cache.
12:01:00 — most keys expire at the same instant.
12:01:00 — thousands of requests miss and hit DB.
~~~

Ways to mitigate:

1. **TTL jitter:** spread expirations, e.g., each key's TTL falls between 45–75 seconds if the use case allows.
2. **Request coalescing/single-flight:** one loader per key per instance; other requests wait or receive controlled stale copies.
3. **Distributed coordination** for hot keys if needed, though locks must have TTL/owner/fencing and handle owner crashes; never turn cache locks into business sources of truth.
4. **Stale-while-revalidate** with disclosed staleness budgets for non-critical data.
5. **Bounded pre-warming** for hot keys and caps on concurrent loaders.
6. **Rate limits, circuit breakers, and backpressure** so retries do not amplify DB load.

Jitter **helps performance**, not correctness by itself. If a use case mandates “never stale over 30 seconds,” picking jitter that stretches actual TTL to 75 seconds violates the contract. With jitter, budgets must be sized against the **maximum TTL** and related lags.

## 13. Negative Caching: Absence of Data Can Also Become Stale

**Negative caching** briefly caches “not found,” “no results,” or empty responses. It helps prevent repeated DB queries for non-existent IDs, but carries a risk:

~~~text
10:00:00 GET /users/u-99 -> DB not found -> cache NOT_FOUND TTL=5 minutes
10:00:10 User u-99 created successfully in DB
10:00:20 GET /users/u-99 -> cache NOT_FOUND -> false 404
~~~

If caching negative results, you must:

- Distinguish **truly non-existent** from **timeouts/permission errors/DB unavailable**. Never cache infrastructure failures as `NOT_FOUND`.
- Pick a negative TTL matching how quickly new resources appear.
- Invalidate negative entries upon entity creation or use version/generation markers when freshness matters.
- Never cache a `403`/`404` from one authorization context and serve it to another user unless keys and policies properly protect principals.
- Check access permissions at the authoritative source for sensitive actions instead of trusting old negative caches.

Negative TTL is not just a performance tweak: it governs how long the app can **fail to recognize a newly created entity**.

## 14. Using Versions to Prevent Old Copies from Overwriting New Ones

Attaching a monotonically increasing `revision` when data changes at the source of truth lets applications compare out-of-order cache update messages:

~~~text
DB: product 42 at revision=11
Event A: revision=10, price=250000 (arrives late)
Event B: revision=11, price=270000 (arrives first)
~~~

If the cache already holds `v11`, event `v10` **must not** overwrite it with `v10`. Use an **atomic compare-and-set in the cache**:

~~~text
proposed = {key, revision: 10, value: 250000}
existing = cache.get(key) // v11
if proposed.revision > existing.revision:
    cache.set(proposed)
else:
    ignore
~~~

**The pseudocode above must be implemented using proper atomic operations**—do not split read and write into two independent commands and claim safety. With Redis, use Lua scripts/transactions or versioned payloads with atomic check-and-write; with local caches, use atomic update primitives.

Still, **comparing versions inside cache alone does not solve every race**:

- If invalidation deleted `v11` completely, an older reader can write `v10` into an empty cache; there is no `v11` left to compare.
- You need **tombstone/generation markers**, fencing tokens, versioned source barriers, or proper coordination protocols when stale entries must never return.
- If versions reset or get reused when deleting and recreating an entity under the same ID, simple version comparisons fail; use namespace/generation IDs or avoid reusing IDs.
- A cache only protects its own entries. Multi-table/multi-aggregate transactions must still enforce invariants at the source.

**Revision is a building block for consistency protocols**, not a TTL setting that replaces transactions.

## 15. Multi-Layer Caches, Replicas, and End-to-End Bounds

A request can traverse multiple layers:

~~~mermaid
flowchart LR
    A[Browser/CDN cache] --> B[Local Caffeine]
    B --> C[Redis shared cache]
    C --> D[Read replica]
    D --> E[(Primary DB)]
~~~

The diagram shows sources that may participate in the read path, not that every read sequentially hits all of them. When each layer has its own TTL and policy, making an **end-to-end freshness claim** requires checking:

- Do browsers/CDNs hold stale copies after API caches updated?
- Does node A's local cache receive node B's invalidations?
- Did Redis expire while an app still holds results in private memory?
- Does the replica lag or read from an old snapshot?
- Do clients use stale-while-revalidate or offline caches?
- Do updates and invalidations arrive in consistent observable order across nodes?

Do not simply sum TTLs into one number and treat it as a freshness guarantee, because layers can **reload from stale layers** and start a brand-new TTL. Conversely, when layers are designed with clear invariants and deadlines, you can construct conditional lag budgets, measure each hop, and test under failure modes.

When **read-your-writes** is required, the app may need to read primary after writes, carry version tokens to wait on replicas, or bypass caches for specific operations. Merely setting a short TTL does not prove the writer's next request sees the just-committed copy.

## 16. Choosing TTL by Real Budgets and Costs

TTL should come from **business classification and measurement**, not an arbitrary constant.

Suppose values change infrequently and the business allows displaying stale data for **at most ~60 seconds under normal conditions**. A team might set a 20–30 second TTL to leave headroom for load latency, invalidation lag, and secondary layers; yet this number **is not proof** of a 60-second SLO without bounds on replicas, races, and failures.

Steps to pick a TTL:

1. **Define stale impact:** merely a few seconds of UI difference, or could it approve wrong transactions?
2. **Define freshness measurement points:** from primary commit until the API observes the corresponding value.
3. **Determine max acceptable staleness:** hard deadline or statistical target like p99.
4. **Map read/write paths:** local cache, Redis, replicas, CDNs, invalidation events.
5. **Measure change rates and read load:** hot vs. cold keys, churn, payload sizes, DB miss capacity.
6. **Choose matching policies:** expire-after-write, event invalidation, refresh, negative TTL, and jitter.
7. **Place guards at decision points:** never use weak caches to enforce invariants.
8. **Test failure modes:** replica lag, dead workers, dropped/reordered events, cache restarts, retries.

A simple cost model (purely directional): shorter TTLs raise cache misses and source load, while longer TTLs cut load yet extend stale-entry exposure. The optimum is a balance **fitting the use case**, not blindly maximizing hit ratio.

### When Should You Drop the Cache Instead of Tuning TTL?

If the dataset is small, source queries are well-indexed, and consistency demands are high, adding a cache can cost more in staleness complexity than it saves in latency. A solid DB query can be **simpler and more accurate** than multi-layer caches with tiny TTLs.

## 17. Testing TTL Must Include Races and Infrastructure Failures

Unit tests asserting an entry expires after N seconds are not enough to prove correctness. Multiple test types are needed:

| Scenario | What to Verify |
| --- | --- |
| Cache hit before TTL | Value returned per policy without unnecessary source reads |
| Cache miss after TTL | Reloads from source; never returns expired entry without a stale policy |
| DB changes between two reads | Observe allowed stale window and invalidation mechanics |
| Reader loading while writer commits and invalidates | Never claim stale repopulation is blocked without guards; tests must reproduce the race |
| Two events with different revisions arrive out of order | Older event never overwrites newer revision |
| Cache cleared or Redis restarted | App still reads from source without losing core business data |
| Cache connection failures | App fails open or closed per defined business category |
| Negative entry then entity created | Invalidation or expiration returns accurate results per contract |
| Replica lags past TTL | Never falsely treat refilled copy as guaranteed latest |
| Tenant/currency-dependent keys | Never returns data from another context |
| 1,000 keys expire simultaneously | Loader limits, jitter, or DB stampede protection hold |
| Permission revoked while cache holds old entry | Sensitive decisions never rely on revoked permissions |

### Deterministic Time Testing with Caffeine

Caffeine supports a controllable **ticker** in tests, simulating time instead of calling `Thread.sleep()` for seconds. Idea:

~~~text
clock = testTicker
cache = expireAfterWrite(30 seconds), using clock
clock = 0s: PUT (value=v7)
clock = 29s: GET -> v7
clock = 31s: GET -> miss
~~~

This verifies **entry expiration**, not business freshness. In integration tests, use two threads and barriers/latches to enforce ordering:

~~~text
A: cache miss, reads DB -> v7, pauses before PUT
B: updates DB -> v8, COMMIT, DEL cache
A: resumes PUT v7
assert: system observes designed outcome; if zero staleness is required,
        version/tombstone/fencing must block v7
~~~

Do not rely solely on `Thread.sleep()` hoping a race appears. Test failover and crash recovery in isolated environments; never break production data.

## 18. Monitoring: Measure Freshness Instead of Only Cache Hit Ratio

High hit ratio is a performance metric; **it does not directly measure correctness**. A cache serving 99% hits can still serve old prices to 99% of users if invalidation broke.

| Metric | Question It Helps Answer |
| --- | --- |
| Cache hit/miss/eviction rate | Is the cache reducing source load as expected? |
| Entry age when served | How old are the cached values users receive? |
| Revision mismatch between cache and source in sampling | What percentage of results lag behind the latest copy? |
| Commit-to-invalidation latency | How long do source changes take to clear old cache entries? |
| Outbox backlog/retries/errors | Are invalidations delayed or stuck? |
| Replica lag | Can misses still reload stale copies? |
| Cache load latency, concurrent loaders | Are misses triggering stampedes? |
| Number of stale reads after critical writes | Are critical read paths being violated? |
| Negative-cache hits after creation | Are false not-founds being served? |
| Redis memory/eviction/expiration metrics | Is the cache memory-starved or expiring as configured? |

For critical data, **sample** comparisons between cached revisions and authoritative DB, limiting measurement overhead. Metric labels must not include raw user IDs, product IDs, or high-cardinality cache keys; never log sensitive data. Alerts should align with **business freshness budgets**, not just CPU or cache hits.

## 19. Common Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| “TTL = 30s means data is at most 30s wrong” | Refills from old replicas, races, and other cache layers extend staleness | Specify guarantee conditions, measure commit-to-visible, and test |
| Using cached inventory to confirm orders | Two requests can see the same old count | Conditional DB updates inside transactions |
| Invalidating cache before DB commit | Readers can reload old data before commit | Invalidate after commit; add guards when needed |
| Assuming after-commit callbacks are never lost | Crashes can happen between commit and callback | Transactional outbox and reconciliation if needed |
| Thinking `DEL` after commit stops all races | Old readers can `PUT` again after `DEL` | Version/generation/fencing or another consistency model |
| Using expire-after-access to cap absolute age | Hot keys renew continuously | Use expire-after-write or suitable deadlines |
| `SET` then `EXPIRE` as two uncoordinated Redis commands | Crash between commands leaves keys with no TTL | Use `SET` with `EX`/`PX` or atomic ops |
| Treating cache miss as a business error | Misses are normal operation | Load from source or fail per explicit policy |
| Caching negative results too long | Newly created entities keep getting `NOT_FOUND` | Short negative TTL and invalidate on creation |
| Picking TTL solely by hit ratio | Ignores freshness and business risk | Measure staleness, sources, and user impact |
| Keys missing tenant/locale/currency | Mixes results across contexts | Design complete cache keys and enforce auth |
| Assuming single-JVM invalidation updates all nodes | Other nodes retain stale copies | Distributed invalidation/shared cache or accept staleness |
| Blindly overwriting with slow change events | Old events overwrite newer ones | Atomic revision checks |
| Using TTL to “revoke permissions” immediately | Revoked permissions stay usable | Authoritative auth/revocation policies |

## 20. Practice Exercise: Pricing and Inventory

A Java application has this design:

~~~text
Database primary:
  products(id=42, price=250000, available=2, revision=5)

Redis:
  price:42 = 250000     TTL=60s
  stock:42 = 2          TTL=10s

API:
  GET /products/42       -> reads Redis
  POST /checkout         -> reads Redis stock/price; confirms if sufficient
  Admin update price     -> UPDATE DB, then DEL Redis price:42
~~~

Answer:

1. The admin changes price to `270000` at `10:00:05`, yet a reader read `v5` before commit and `PUT`s `v5` into Redis after `DEL`. Why is the result still stale despite invalidation?
2. If the stock cache has a 10-second TTL, can two concurrent checkouts both seeing `stock=2` sell 4 units total?
3. If the Redis price key expires and the service reads `v5` from a lagging replica then sets a new 60-second TTL, can it claim data is off by “at most 60 seconds from commit”?
4. Should display pricing and checkout pricing share the same read contract?
5. What mechanism must be added so invalidation is not lost if the app crashes right after DB commit?
6. Propose a measurement to detect when the cache frequently serves stale versions despite a high hit ratio.

**Suggested Solutions:**

- (1) This is stale repopulation: the reader loaded old data before commit and wrote cache after invalidation. Preventing it requires versioning/generation, fencing, or another coordination protocol—not just `DEL`.
- (2) **Yes**, if checking cache alone. Checkout must use conditional inventory updates at the authoritative DB/source, committing alongside reservations/orders within proper transaction boundaries.
- (3) **No**. A refill from a lagging replica creates a fresh entry with a fresh TTL even though the DB changed earlier.
- (4) Display prices can be cached within tolerable staleness; final prices must be calculated/verified from an authoritative decision source and recorded in the transaction.
- (5) Save an outbox event in the same transaction as the price change, let a worker invalidate after commit with retries on error; ordering/versioning must still be handled if stale races must be bounded.
- (6) Sample comparisons of cached `revision` against primary, while tracking commit-to-invalidation completion latency.

## 21. Pre-Production TTL Checklist

1. **Source of truth:** know which data is authoritative and which version projections cached entries represent.
2. **Correctness:** classify which decisions tolerate stale caches and which must read/write authoritatively.
3. **Cache keys:** include tenant, permissions, locale, currency, and result-affecting parameters as needed.
4. **Expiration:** choose expire-after-write/access, refresh, and permitted stale windows accurately.
5. **Boundaries:** never treat TTL as a freshness SLO without proving conditions for refills, replicas, races, and other cache layers.
6. **Write path:** commit DB first; invalidate reliably per requirements with a crash-recovery strategy.
7. **Concurrency:** test stale repopulation, out-of-order events, multi-node, conditional updates, and versions/tombstones.
8. **Resilience:** cache misses, Redis outages, stampedes, negative caching, and retries must have defined behaviors.
9. **Observability:** measure hit ratio **alongside** entry age, revision mismatches, outbox lag, and commit-to-visible latency.
10. **Operations:** document TTLs, consistency targets, runbooks for cache/invalidation failures, and recovery tests.

**Conclusion:** TTL is a mechanism managing **the retention lifetime of cached data**, useful for cutting load and bounding certain forms of staleness under specific conditions. TTL does not by itself protect business invariants or promise “every read sees the latest version.” For sound Java persistence, establish the **authoritative source**, enforce transactions and conditional updates at decision points, and use TTL, invalidation, versioning, and measurement as supporting tools for your defined consistency contract.
