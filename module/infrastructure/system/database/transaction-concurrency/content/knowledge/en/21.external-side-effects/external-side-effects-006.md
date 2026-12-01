# Caching and When to Update or Invalidate After COMMIT

A cache helps an application read data faster by keeping a copy close to the execution layer, such as in application memory or Redis. However, when a transaction modifies data in the database, the cached copy must also be handled. If the cache is updated too early, other requests may read uncommitted data. If the cache is overlooked after commit, users may keep seeing stale values.

Therefore, the critical question is not just "update the cache or delete the cache?", but also **when to perform that action relative to COMMIT**. With cache-aside, a common principle is to update or invalidate the cache only after the database commit succeeds. Even so, post-commit operations can fail or be lost if a process stops abruptly, and concurrent reads can introduce race conditions. This lesson explains those scenarios and how to design an appropriate synchronization mechanism.

## 1. Databases and Caches Have Different Roles

In a typical application, the database is the authoritative source of truth. The cache holds a copy to reduce read latency and database load. A cache may live in-process, in a Redis cluster, or across multiple tiers.

For example, a product priced at 500,000 VND:

```text
Database: product_id = 10, price = 500000, version = 7
Cache:    product:10 -> { price: 500000, version: 7 }
```

A transaction changes the price to 450,000 VND. After commit, the desired state is:

```text
Database: product_id = 10, price = 450000, version = 8
Cache:    product:10 -> deleted or contains price = 450000, version = 8
```

If the cache still holds version 7, cache-hit read requests continue receiving the old price. If the application writes the new price to the cache before the database commits, another request may see the new price even if the transaction later rolls back.

The cache should not be treated as confirmation that a transaction succeeded. Writing to the cache and committing the database are two separate operations, unless the system uses a distributed transaction mechanism with matching guarantees. Most web applications do not need to couple the database and cache into a distributed transaction; they need a consistent, recoverable workflow.

## 2. Cache-Aside: Read Cache, Fall Back to Database on Miss

Cache-aside (lazy loading) is a widespread pattern: the application checks the cache itself; if the data is absent, it reads from the database and stores the result in the cache.

```text
Client
  |
  v
Application
  |
  +---- GET cache key --------------------+
  |                                       |
  |                                   Cache hit?
  |                                       |
  |                         Yes ----------+----> return data
  |                         No
  |                          |
  |                          v
  |                     SELECT database
  |                          |
  |                          v
  |                     SET cache key
  |                          |
  +--------------------------+-----------> return data
```

Example:

```java
public ProductView getProduct(long id) {
    String key = "product:" + id;

    ProductView cached = cache.get(key);
    if (cached != null) {
        return cached;
    }

    ProductView loaded = repository.findById(id)
        .orElseThrow(ProductNotFoundException::new);

    cache.put(key, loaded);
    return loaded;
}
```

This pattern is easy to implement, and the cache is populated only on reads. However, when data changes, the application must decide whether to update the cached value or delete the key so the next read reloads it. The timing of this operation must be tied to the outcome of the database transaction.

## 3. Why Should You Not Update the Cache Before COMMIT?

Suppose the database currently has price 500,000 VND and the cache also stores that price. T1 wants to change the price to 450,000 VND.

If T1 writes to the cache first and then commits the database:

```text
T1: UPDATE product in database, not yet COMMITted
T1: SET cache product:10 = 450000
T2: GET cache product:10 -> receives 450000
T1: ROLLBACK due to validation or another error
```

Final result:

```text
Database: 500000
Cache:    450000
```

The cache now holds a value that was never committed. T2 may return the wrong price to users even though the database never changed.

Another case is when the cache write succeeds but the database commit fails due to a constraint, deadlock, or connection drop. The cache retains the new value, creating an inconsistent state.

Therefore, with standard cache-aside, wait until the database transaction commits successfully before updating or invalidating the cache. If the transaction rolls back, do not publish cache changes as though the data was saved.

## 4. Why Do Post-COMMIT Operations Still Carry Risk?

Performing cache operations only after commit is necessary, yet insufficient on its own to guarantee the cache stays synchronized. The database and cache do not share a single local transaction.

Example:

```text
T1: UPDATE product price = 450000
T1: COMMIT succeeds
Process: stops abruptly before deleting cache

Database: 450000
Cache:    500000
```

The transaction committed, but the cache was not invalidated. If the process does not rerun this operation, the cache may retain the old price until TTL expires or another event deletes the key.

A similar failure occurs if Redis becomes temporarily unreachable after commit. Do not roll back or resend the database transaction just because cache deletion failed: the database has already committed. The system should record that cache synchronization is incomplete and provide an independent retry mechanism.

## 5. Invalidate or Update the Cache After COMMIT?

There are two common ways to refresh the cache after a database commit.

### Invalidate: Delete the Key So the Next Read Reloads

```text
Database COMMIT succeeds
        |
        v
DEL product:10 in cache
        |
        v
Next read gets a cache miss
        |
        v
SELECT fresh data from database
        |
        v
SET cache with new version
```

Advantages of invalidation:

- No need to reconstruct the full cached object on the write path.
- Reduces the risk of accidentally writing an uncommitted new value.
- Can handle many types of changes by deleting related keys.
- Fits well when cached data is derived or assembled from multiple tables.

The downside is that the next read must query the database to reload. If many keys are deleted at once, the database may experience a surge of cache misses (cache stampede). Additionally, race conditions between cache misses and invalidations still need handling.

### Update: Write the New Value into the Cache

```text
Database COMMIT succeeds
        |
        v
SET product:10 = new value
```

Updating the cache lets subsequent requests continue hitting the cache. It fits when the new object is already fully constructed and the final value is known with certainty. However, this approach has a major race condition: two transactions can commit in a different order than the order in which they write to the cache.

Example:

```text
T1: commit price = 450000
T2: commit price = 420000
T2: SET cache = 420000
T1: SET cache = 450000 (late callback)
```

The final database value is 420,000 VND, yet the cache is overwritten backward to 450,000 VND. This is a stale overwrite: an older callback overwrites a newer result.

If you must update the cache instead of invalidating, store a monotonically increasing version and allow cache writes only when the incoming version is newer than the existing one. You can use atomic compare-and-set or a Lua script in Redis to compare versions and swap values in one atomic operation. Without fencing/versioning, invalidation is usually easier to reason about.

## 6. Timing Rule: Emit Cache Changes Only After Successful Commit

For application-managed transactions, bind cache operations to the transaction lifecycle. Desired sequence:

```text
BEGIN
  read and write database
  prepare invalidation/update details
COMMIT succeeds
  execute cache operation
```

On rollback:

```text
BEGIN
  read and write database
ROLLBACK
  do not publish rolled-back changes to the cache
```

Do not invoke a cache operation mid-transaction simply because the `UPDATE` statement executed. SQL may have flushed to the database without committing yet; the transaction can still roll back.

If the cache operation is called right after a service method returns, you must still verify whether returning from the method implies the transaction has committed. With proxy-based transaction frameworks, the method body can finish before the transaction interceptor commits. Post-commit callbacks or transaction events bound to the right phase are safer than putting a cache delete immediately after `repository.save()`.

## 7. Spring: Executing Cache Operations in AFTER_COMMIT

Spring provides `TransactionSynchronization` to register callbacks tied to the transaction lifecycle. You can use `afterCommit()` to run after the transaction commits successfully.

Example:

```java
@Service
public class ProductService {
    private final ProductRepository repository;
    private final CacheManager cacheManager;

    @Transactional
    public void changePrice(long id, BigDecimal newPrice) {
        Product product = repository.findById(id)
            .orElseThrow(ProductNotFoundException::new);

        product.setPrice(newPrice);

        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    Cache cache = cacheManager.getCache("products");
                    if (cache != null) {
                        cache.evict(id);
                    }
                }
            }
        );
    }
}
```

The `afterCommit()` callback runs only after the transaction commits successfully. If the transaction rolls back, this callback does not execute. This snippet illustrates registering a callback inside a transaction; in real projects, check that synchronization/transaction is active and ensure cache operations have proper error handling, logging, and retries.

### Transactional Event Listeners

Another approach is publishing a domain event inside the transaction and handling it in the `AFTER_COMMIT` phase:

```java
public record ProductPriceChanged(long productId) {}
```

```java
@Service
public class ProductService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    @Transactional
    public void changePrice(long id, BigDecimal newPrice) {
        Product product = repository.findById(id)
            .orElseThrow(ProductNotFoundException::new);

        product.setPrice(newPrice);
        events.publishEvent(new ProductPriceChanged(id));
    }
}
```

```java
@Component
public class ProductCacheListener {
    private final CacheManager cacheManager;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onPriceChanged(ProductPriceChanged event) {
        Cache cache = cacheManager.getCache("products");
        if (cache != null) {
            cache.evict(event.productId());
        }
    }
}
```

The event is published during the transaction, but the listener processes it only in the `AFTER_COMMIT` phase. If the transaction rolls back, the listener does not run. `@TransactionalEventListener` requires an active transaction by default; `fallbackExecution` can alter behavior when no transaction exists, so do not enable it carelessly if logic must run strictly after commit.

### AFTER_COMMIT Does Not Make Cache and Database One Transaction

The callback runs after commit, so if Redis fails, the database remains committed. An exception from the callback cannot turn a committed transaction into a rollback. Catch errors at an appropriate boundary, log/record metrics, and use retries or an outbox if invalidations must not be missed.

If the callback needs to write additional data to the database, remember the original transaction has already committed. New database writes need a new transaction, typically `REQUIRES_NEW`; do not rely on the already-ended transaction to persist durable data.

## 8. Notes on `@CacheEvict` and `@CachePut`

Spring Cache provides convenient annotations:

```java
@CacheEvict(cacheNames = "products", key = "#id")
public void changePrice(long id, BigDecimal newPrice) {
    // update product
}
```

`@CacheEvict` with `beforeInvocation = false` (the default) clears the cache after the target method returns successfully. However, "after the target method returns" does not automatically mean "after the transaction has committed." Execution order between the cache interceptor and transaction interceptor depends on advisor/proxy ordering configuration.

If cache eviction must happen strictly after commit, use transaction synchronization or `@TransactionalEventListener(AFTER_COMMIT)`, or explicitly configure and test interceptor ordering to verify cache advice runs after transaction completion. Do not infer the transaction phase merely from the name `afterInvocation`.

`@CachePut` has the same caveat: it updates the cache with the method's return value, so you must ensure the transaction committed successfully before the cache receives the new value. If the cache updates before commit and the transaction rolls back, the cache will hold uncommitted data.

## 9. Race Condition: Cache Miss Starts Before Commit, Populates After Invalidation

Even when invalidating after commit, cache-aside still has a subtle race condition.

Suppose cache key `product:10` is empty or just experienced a miss:

```text
Reader R                         Writer W
--------                         --------
1. GET cache -> miss
2. SELECT DB -> reads old price 500000
                                 3. UPDATE DB = 450000
                                 4. COMMIT
                                 5. DEL cache key
6. SET cache = 500000
```

Final result: the database has 450,000 VND, yet the cache is populated with the old price of 500,000 VND. The reader read old data before commit, but wrote it into the cache only after the writer deleted the key.

This is why "delete cache after commit" is not enough to prove the cache is always fresh. The system needs a safeguard on concurrent cache population.

### Handling with Versions or Generations

Each record has a monotonically increasing version. The cache stores the version alongside the value. When a reader loads data, it may write to the cache only if the data's version is not older than the current generation/version.

General example:

```text
Reader reads DB: value=500000, version=7
Writer commits: value=450000, version=8
Writer bumps cache generation to 8 or writes version-8 tombstone
Reader tries SET version 7
Cache rejects because 7 < 8
```

Comparing the version and writing the cache must be an atomic operation. If the reader performs a `GET` generation and a `SET` cache in two independent commands, a writer can still change the generation between the two commands. A Redis Lua script or equivalent atomic primitive can check and write in one operation.

Another approach is using a per-key cache-loading lock, though that lock must be coordinated carefully with invalidations and have a timeout/lease. A loading lock primarily reduces duplicate loads; it does not automatically solve every race with writers unless release and invalidation ordering are designed carefully.

### Delayed Double Delete

Some systems delete the cache immediately after commit and delete it again after a short delay to catch readers that loaded stale data before the first delete. This technique can reduce stale repopulation probability in certain workloads, but it is not an absolute guarantee: a reader can be slower than the delay, the scheduler can lag, and multiple writers can interleave. When stronger consistency is needed, use versions/generations or serialize cache population.

## 10. Outbox: Guaranteeing Cache Invalidations Are Not Missed

An `AFTER_COMMIT` callback still leaves a small gap: the process can crash right after the database commits and before calling Redis. If invalidation must eventually execute, persist the invalidation intent durably in the same database transaction.

Transactional Outbox is a suitable pattern:

1. In the same transaction, update business data.
2. In the same transaction, insert an outbox event such as `ProductChanged`.
3. Commit both data and event atomically.
4. A worker reads unprocessed events and deletes the corresponding cache keys.
5. After the cache operation succeeds, the worker marks the event processed.
6. If the worker errors or the process crashes, the event stays in the outbox and can be retried.

Example:

```sql
BEGIN;

UPDATE product
SET price = 450000,
    version = version + 1
WHERE product_id = 10;

INSERT INTO outbox_event(event_id, event_type, aggregate_id, created_at)
VALUES (:event_id, 'ProductChanged', 10, CURRENT_TIMESTAMP);

COMMIT;
```

Worker processing:

```text
read unprocessed outbox event
        |
        v
DEL cache key product:10
        |
        v
mark event processed
```

If the worker deletes the cache key successfully and then loses connectivity before marking the event, the event may be processed again. Therefore, cache invalidation should be idempotent: deleting the same key multiple times remains safe. Workers also need a claim/lease mechanism so multiple workers do not excessively duplicate work, plus a retry/backoff policy for transient errors.

An outbox prevents losing invalidation intent on process crashes, though it does not guarantee instantaneous cache updates. Between commit and when the worker processes the event, the cache can still be stale. This is eventual consistency; if the business requires immediate read-your-writes, add a read-your-writes mechanism or bypass the cache.

## 11. Multi-Tier and Multi-Node Caches

An application may use multiple cache tiers:

```text
Request
  |
  v
L1: local cache inside each application instance
  |
  v
L2: Redis/shared cache
  |
  v
Database
```

Deleting a key in Redis does not automatically remove copies sitting in the local caches of other instances. When data changes, the system must propagate invalidations to all tiers that need updating.

Common approaches include:

- Using Redis pub/sub or a message broker to notify nodes to evict local keys.
- Using a short TTL on L1 as an upper bound on staleness.
- Using shared versions/generations so each node detects when a local entry is stale.
- Dropping L1 for data requiring stronger consistency and using only the shared cache.

Pub/sub usually does not persist messages for offline subscribers. If a node disconnects while an invalidation is sent, its local cache can keep stale data. You can flush the local cache on node reconnect, use a durable stream/log, or use versions/generations to detect missed events.

When multiple derived keys depend on the same entity—such as `product:10`, `category:5:products`, and `search:keyboard`—identify all keys or tags requiring invalidation. Deleting only the detail key does not refresh precomputed list caches or search results.

## 12. Read Replicas and Cache Misses

Another risk appears when a database has asynchronous read replicas:

```text
Writer: commits price 450000 on primary
Writer: invalidates cache
Reader: cache miss
Reader: SELECT from replica still showing price 500000
Reader: SET cache = 500000
```

The cache was deleted at the right time, yet the reload read from a lagging replica, repopulating the cache with stale data.

Ways to handle this depending on requirements:

- Read from the primary on cache miss if fresh post-write data is required.
- Use read-your-writes or sticky-to-primary routing for requests that recently updated data.
- Track replication position/LSN and read from a replica only once it has caught up to the required commit position, if supported by the DBMS.
- Store versions in the cache and reject populating a version lower than a known minimum version.
- Accept eventual consistency if the business permits, setting appropriate TTLs and convergence bounds.

Do not conclude a write transaction failed just because a replica read returned old data. The primary commit may have succeeded while the replica is simply lagging.

## 13. TTL: A Safety Net, Not a Replacement for Invalidation

TTL (time to live) limits how long a cache entry exists. When TTL expires, the entry is considered stale and the next read reloads it.

TTL is useful for:

- Bounding staleness duration if an invalidation is missed.
- Automatically evicting unused cache keys.
- Reducing the risk of data lingering indefinitely due to bugs or nodes missing events.

However, TTL does not ensure fresh data appears right after commit. With a 30-minute TTL, users might see stale data for nearly 30 minutes if invalidation fails. For prices, balances, or access permissions, such staleness can be unacceptable.

Add jitter to TTLs to prevent many keys from expiring simultaneously and causing a cache stampede. Choose TTLs based on data characteristics: rarely changing data can be cached longer, while time-sensitive data needs short TTLs or no caching.

## 14. Caching Deleted Data and Negative Caching

A cache may also store "not found" results to avoid repeated database queries. This is negative caching. However, when a new entity is created, the key storing the not-found result must be deleted or updated after commit.

Example:

```text
GET product:99 -> cache stores NOT_FOUND
INSERT product_id=99
COMMIT
```

Without invalidating the negative cache, the application keeps returning not found even though the product now exists. Thus, post-commit events must handle both positive and negative keys.

When deleting an entity:

1. Delete the row in the database and commit.
2. After commit, delete the detail cache and any list caches that might contain that entity.
3. Delete or update negative/positive cache entries per convention.
4. If the cache operation fails, enqueue a retry so deleted data is not served from the cache for too long.

Do not cache `NOT_FOUND` for too long if data can be created shortly thereafter. Use a short TTL for negative caches and still emit invalidations after commit.

## 15. Designing Cache Keys and Invalidation Scope

A cache key must include every factor that changes the result. For example, a product may render differently by tenant, locale, currency, or access permissions.

Examples of key patterns:

```text
product:{tenantId}:{productId}
product-view:{tenantId}:{locale}:{productId}
category-products:{tenantId}:{categoryId}
search:{tenantId}:{normalizedQuery}:{page}
```

If a product's price changes, not only `product:{tenantId}:{productId}` may be affected. View caches, category listings, and search results may also contain the old price.

You can use tags or secondary indexes to group related keys—for instance, `tag:product:10` holding the list of cache keys depending on product 10. When a product change commits, a worker reads the tag and deletes the keys. However, tags/secondary indexes also need safe updates and can become contention points; a simpler design is sometimes using version namespaces or TTLs for aggregate caches.

Do not expose sensitive data or access rights predictably in cache keys if doing so leaks information. For per-user cached responses, ensure keys properly isolate tenant/user/role and invalidate when permissions change.

## 16. Versioned Cache Updates to Avoid Stale Overwrites

If a system chooses to update the cache after commit, store the database version alongside the value:

```json
{
  "productId": 10,
  "price": 420000,
  "version": 9
}
```

When a callback or event arrives, the cache accepts only versions newer than what is currently stored. Pseudocode:

```text
function putIfNewer(key, incoming):
    current = cache.get(key)

    if current does not exist:
        cache.set(key, incoming)
    else if incoming.version > current.version:
        cache.set(key, incoming)
    else:
        ignore incoming
```

This pseudocode is safe only if reading, comparing, and writing execute atomically. If multiple workers run concurrently, separate `GET` and `SET` operations can interleave and overwrite backward. Use an atomic script, compare-and-set, or cache transaction primitives.

Another option is invalidating instead of updating. Invalidation also has the cache-loader race described earlier, so if strong consistency is required, combine tombstones/generation versions with cache-aside.

Versions must increase monotonically and never be reused. If a record is deleted and recreated with the same ID and its version resets to 1, the cache may mistake new data for old or vice versa. Use durable version sequences, separate generations, or new IDs.

## 17. Handling Post-Commit Cache Failures

When the database has committed but the cache operation fails, the application should preserve the database outcome and treat cache synchronization as an incomplete background task.

Options include:

- **Bounded immediate retry:** suitable for brief Redis blips, but never retry indefinitely on the request thread.
- **Enqueue into a durable queue:** suitable when invalidations must not be lost; an outbox is commonly the job source.
- **Mark key/generation as needing refresh:** subsequent reads detect stale cache and reload.
- **TTL as a safety net:** bounds the lifetime of stale entries if an invalidation is missed.
- **Fallback to reading the database:** when the cache is unavailable, continue serving from the database if load and latency budgets allow.

Do not return a "database transaction failed" error when the commit actually succeeded just because Redis failed to delete a key. If the API returns an error and the client retries a non-idempotent operation, the business action could execute twice. Distinguish database write status from cache update status in logging and internal responses.

## 18. Choosing Consistency Level by Business Need

Not every cache requires immediate synchronization. Define the staleness bound acceptable to the business.

| Data | Typical requirement | Suggested approach |
| --- | --- | --- |
| Avatars, rarely changing content | Short staleness acceptable | Cache-aside, TTL, invalidate after commit |
| Product listings and descriptions | Brief eventual consistency acceptable | Invalidate key/tag after commit; outbox if reliability required |
| Prices and inventory | Staleness must be limited since it affects purchase decisions | Versioning, invalidate after commit, primary reads for critical flows; database must still validate at order placement |
| Account balances | Should not rely on cache for debit decisions | Database is authoritative; cache is display-only with clear freshness rules |
| Access permissions and revocation status | Staleness can create authorization gaps | Aggressive invalidation, version/generation, or do not cache sensitive checks |
| Aggregate reporting results | Delayed data acceptable per refresh cadence | TTL, materialized views, or timestamped/versioned refresh pipelines |

The cache should never be the final check for critical business invariants such as sufficient balance, available seats, or write permissions. Write decisions must be re-validated inside a database transaction or a system with appropriate consistency guarantees.

## 19. Testing Cache Update and Invalidation Ordering

Simple tests that call a service and check the cache are not enough to uncover race conditions. You need to control interleaving between writers and readers.

### Testing Against Publishing Uncommitted Data

1. T1 starts a transaction and updates the price in the database without committing.
2. T1 attempts the cache operation.
3. T2 reads the cache while T1 has not committed.
4. Verify T2 does not receive the uncommitted price from the cache.
5. Roll back T1 and verify the cache still reflects the previously committed price.

### Testing Post-Commit Invalidation

1. Initialize database and cache at version 7.
2. T1 updates the database to version 8.
3. Commit successfully and run invalidation.
4. Next request misses the cache and loads version 8.
5. Verify no version 7 cache entry remains after the workflow completes.

### Testing the Stale Loader Race

1. Reader R misses the cache and reads version 7 from the database.
2. Pause R right before the cache `SET` command.
3. Writer W commits version 8 and invalidates the cache.
4. Resume R to write version 7.
5. Verify the version/generation guard prevents the cache from accepting version 7, or document the consistency bound if the design tolerates the race.

### Testing Failed Post-Commit Callbacks

1. Let the database transaction commit successfully.
2. Make Redis unavailable before the invalidation callback runs.
3. Verify database data remains committed and the request is not treated as a transaction rollback.
4. Verify the cache error is logged and outbox/retry processes it once Redis recovers.

### Testing Multi-Node and Replica Lag

1. Populate the same key in the local cache of two application instances.
2. Update the data from the first instance.
3. Verify invalidation reaches both nodes, or version/generation lets an offline node detect stale entries on reconnect.
4. If using read replicas, intentionally induce replication lag and verify cache misses do not reload stale versions for read-your-writes flows.

## 20. Key Takeaways

- The database is typically the source of truth; the cache is just a copy to speed up reads.
- Never update the cache with uncommitted data. If the transaction rolls back, the cache must not retain that change.
- With cache-aside, invalidate or update the cache after the database transaction commits successfully.
- `AFTER_COMMIT` avoids running cache operations when a transaction rolls back, yet it does not merge cache and database into one atomic transaction.
- `@CacheEvict` running after method invocation does not automatically prove it ran after transaction commit; verify interceptor ordering or use transaction synchronization/event phases.
- Invalidation is usually easier to reason about than updating, though a cache miss can load stale data if a reader reads before commit and writes to the cache after invalidation.
- Updating the cache can overwrite backward if an older transaction's callback arrives after a newer transaction's; use versions and atomic compare-and-set operations, or invalidate.
- An outbox persists invalidation intent inside the same database transaction so process crashes do not lose the work; workers can retry and deletions must be idempotent.
- Multi-tier caches require invalidation across all nodes; non-durable pub/sub can drop messages when a node is offline.
- Read replica lag can cause cache misses to load stale data; read-your-writes flows need primary reads or replication/version checks.
- TTL only bounds staleness duration; it does not replace reliable invalidation.
- Negative caches, list caches, search caches, and permission caches all need explicit invalidation scopes.
- The cache should never be the final decision-maker for critical operations like debiting funds, booking inventory, or checking write authorization.
