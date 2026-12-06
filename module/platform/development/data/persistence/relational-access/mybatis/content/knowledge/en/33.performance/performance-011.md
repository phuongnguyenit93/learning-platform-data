# Choosing Caching Based on Freshness Requirements and Update Paths

A slow read query is not enough to conclude that caching should be enabled. Caching is only appropriate when the application can answer two questions: **how stale may results be** and **which operations can cause those results to change**.

In MyBatis, session local cache and namespace second-level cache differ in scope, lifecycle, and invalidation behavior. A configuration that increases hit ratio while serving overly stale data is still a configuration that fails requirements.

This lesson belongs to the **Performance** chapter of **MYBATIS**, showing how to choose caching based on freshness contracts, update sources, and deployment scope. Examples connect mappers, `SqlSession`, transactions, and Spring Boot to avoid confusing “the database was updated” with “every reader already sees the new data”.

## 1. Define Freshness Before Choosing a Mechanism

Common requirements:

| Requirement | Question to Clarify |
|---|---|
| After a successful write, reads must see the newly written value | Same request, same user, or every reader? |
| May be stale for a time window | Is the window measured from update time or cache creation time? |
| Reference data changes infrequently | Who updates it and how do we know a change happened? |
| Results must be consistent within one operation | Is the scope one statement, one transaction, or a long job? |
| Display may be stale, yet actions must re-verify | Where does the final authoritative check execute? |

“Data changes infrequently” does not mean “stale data causes no harm”. An access-permission setting may update rarely yet demand rapid revocation. Conversely, a display statistic may change continuously while tolerating a defined delay.

Write the contract explicitly, for example:

```text
Display label list: tolerates update lag per product policy.
Detail read right after edit: the actor must see the saved change.
Write precondition check: decisions rely on authoritative data at the database.
```

This illustrates how to express requirements, not a universal rule across all systems.

## 2. Two Cache Layers in MyBatis

```mermaid
flowchart LR
    A[Mapper call] --> B[Second-level cache if statement and namespace permit]
    B --> C[Executor and session local cache]
    C --> D[JDBC and database]
```

The diagram simplifies the read path to highlight the two cache scopes. The exact path also depends on configuration, statement type, transactions, and plugins.

| Property | Local Cache (First-Level) | Second-Level Cache |
|---|---|---|
| Typical scope | One `SqlSession` | Namespace cache within one `Configuration` |
| Default state | Enabled, with `SESSION` scope | Requires cache configured on namespace and allowed by statement |
| Shared across sessions | No | Possibly |
| Shared across JVMs by default | No | Default in-memory cache does not auto-share across JVMs either |
| Common controls | `localCacheScope`, session lifecycle, `clearCache()` | `<cache>`, `<cache-ref>`, `useCache`, `flushCache` |
| Detects updates outside MyBatis | Not automatically | Not automatically |

`cacheEnabled` is a setting related to second-level cache; turning it off does not eliminate session local cache.

## 3. Local Cache and Freshness Within One Session

With `localCacheScope=SESSION`, matching queries within the same session can reuse previously read results. This saves work when one operation needs the same data multiple times, yet long sessions also extend the reuse window.

For example:

```text
Session A reads user 42: old name.
Session B updates user 42 and commits.
Session A runs the same query again in local cache: may still receive old name.
```

Do not conclude the driver failed to read fresh data before confirming whether the second read actually went to the database.

### 3.1 Operations Affecting Local Cache

Operations such as updates via the executor, commit, rollback, closing the session, or calling `clearCache()` affect local cache lifecycle per MyBatis mechanics. If a requirement needs to reduce reuse across statements, you can configure:

```xml
<settings>
    <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

`STATEMENT` limits local cache reuse scope to a single statement. It is not a promise that MyBatis uses no internal caching structures while processing a single statement or nested mapping.

Also note:

```java
sqlSession.clearCache();
```

clears only that session's local cache; it is not an API that wipes second-level caches across every namespace or application instance.

### 3.2 Objects From Local Cache May Be Reused

Within session scope, repeated reads may return the exact same cached object instances. If calling code mutates that object directly, subsequent reads may observe the mutated Java state even though no corresponding change exists in the database.

Do not use a fetched object as request scratch space while expecting local cache to always supply an independent copy. Clear-contract DTOs or consistent object mutation discipline help avoid this surprise.

### 3.3 In Spring Boot

`SqlSessionTemplate` participates in Spring-managed session and transaction mechanisms. Inside a transaction, mapper calls can share the session bound to that transaction; outside a transaction, session lifecycle may be shorter per operation.

Thus, the same mapper can exhibit different local cache reuse between a transactional service and multiple independent calls.

Never hold a plain `SqlSession` in a singleton or share it across threads to boost hit ratio. That session is not a safe shared application cache; `SqlSessionTemplate` and raw `SqlSession` have different lifecycle contracts.

## 4. Second-Level Cache: Scope Is Namespace, Not Table

A namespace can configure a cache:

```xml
<mapper namespace="example.persistence.CatalogMapper">
    <cache eviction="LRU"
           flushInterval="30000"
           size="256"
           readOnly="false"/>

    <!-- Namespace statements. -->
</mapper>
```

In this example:

- `LRU` is the least-recently-used eviction policy.
- `size` bounds entry count, not SQL row count or byte count.
- `flushInterval` configures the clearing interval of the corresponding cache decorator.
- `readOnly="false"` uses serialization-based copying in the default cache decorated under this configuration.

One entry can hold a very large list. `size="256"` does not mean memory equals 256 entities.

### 4.1 Results Must Fit the Copying Mechanism

With the default read-write cache (`readOnly=false`), result objects must support Java serialization, including objects nested inside the cached graph.

If `readOnly=true` is set, readers can share object references straight from the cache. That mode fits only when the application genuinely treats results as immutable and never mutates them.

Switching to `readOnly=true` just to dodge serialization errors while callers still mutate objects lets concurrent requests corrupt each other's state.

If using a custom cache provider, verify its copying, storage, and lifecycle behavior; do not assume every provider behaves like the default in-memory cache.

### 4.2 MyBatis Does Not Track Table Dependencies Automatically

Suppose:

```text
CatalogReadMapper.findProductSummary
    reads product and category.

CategoryWriteMapper.renameCategory
    updates category.
```

Two distinct namespaces are not automatically linked merely because their SQL references the `category` table. The read query's cache may not be invalidated when the write statement in the other namespace executes.

This is a common reason why database data is already correct while a query still returns an old category name.

## 5. Write Invalidation Must Have the Right Scope

Under typical defaults, insert, update, and delete statements request cache flushing; select statements do not request flushing and may use second-level cache when the namespace configures one.

You can declare explicitly:

```xml
<select id="findSummary"
        resultType="example.api.ProductSnapshot"
        useCache="true"
        flushCache="false">
    SELECT id, display_name, category_id
    FROM product
    WHERE id = #{productId,jdbcType=BIGINT}
</select>

<update id="rename" flushCache="true">
    UPDATE product
    SET display_name = #{displayName,jdbcType=VARCHAR}
    WHERE id = #{productId,jdbcType=BIGINT}
</update>
```

When both statements share the appropriate namespace cache, writes request cache invalidation per MyBatis's transaction mechanics. This is not based on analyzing “which row in which table changed”; typically the scope is the namespace-associated cache.

Never set `flushCache=false` on a write solely to raise hit ratio without a proven alternative invalidation design.

### 5.1 Sharing One Cache With cache-ref

If related namespaces need the same invalidation scope, you can use:

```xml
<mapper namespace="example.persistence.CategoryWriteMapper">
    <cache-ref namespace="example.persistence.CatalogReadMapper"/>

    <!-- Write statements with appropriate flushCache. -->
</mapper>
```

The example assumes `CatalogReadMapper` defines the target cache and configuration has loaded all mappers completely.

`cache-ref` lets namespaces share the same cache within that configuration. It does not auto-detect all table dependencies, broadcast events to other JVMs, or make writers outside MyBatis tracked.

Broadening cache scope also has a cost: one small update can wipe many unrelated read results. For frequently changing data, coarse invalidation can leave very little caching benefit.

## 6. Transactions Determine When Cache Entries Are Published or Cleared

MyBatis second-level caching coordinates with session/transaction lifecycles. Newly read results and clear requests go through a transactional cache rather than unconditionally writing/clearing immediately at every mapper call line.

Typically, consider boundaries like commit or non-rollback session close. A read-only session upon closing can also publish cached entries per MyBatis management mechanics; do not assume only a physical SQL `COMMIT` can affect the cache.

Important consequences:

- An uncommitted writer must not be treated as having published new data to other readers.
- Rollbacks must be considered when checking pending entries or clear requests.
- Reading immediately in another session does not necessarily see the same cache state as the writing session.
- Integration framework session and transaction boundaries are part of actual cache behavior.

### 6.1 Invalidation at Commit Does Not Guarantee Absolute Freshness

A concurrency scenario to test:

```text
Reader R reads old data and has not yet finished its cache lifecycle.
Writer W updates data, commits, and triggers clearing of the related cache.
Reader R finishes afterward and may publish the older result it read earlier.
```

This race shows that “writes clear the cache” alone is insufficient to guarantee stale results can never be written back into the cache. Consider execution schedules, data snapshots, and stale-write prevention if the contract demands strong consistency.

Default second-level caching should not be assumed to provide read-your-latest-write guarantees across all concurrent schedules.

## 7. flushInterval Is Not an Absolute Freshness Promise

In the example `flushInterval="30000"`, 30,000 ms is a clearing-interval setting for the corresponding MyBatis cache decorator. It does not mean:

- Each entry has an exact individual 30-second TTL from when the database changed.
- A background worker proactively re-queries the database every 30 seconds.
- Every local cache in every session is cleared at the same time.
- Data read from an older snapshot cannot be inserted back into the cache.

The interval check happens when the cache is interacted with; it is not a background data-sync service.

If the product requires “never return values staler than a defined bound”, design and verify a complete freshness policy covering update sources, data creation timestamps, concurrency, and all cache layers. Putting a similar number into `flushInterval` alone does not prove that requirement is met.

## 8. Where Writers Live Determines Cacheability

List all update sources for the queried data:

| Update Source | Does Default MyBatis Second-Level Cache Know Automatically? |
|---|---|
| Write mapper sharing cache with proper flush | Has corresponding invalidation in managed lifecycle |
| Mapper in another namespace not sharing cache | Does not infer dependency automatically |
| Direct JDBC or another ORM | Does not detect automatically |
| ETL job or another application | Does not detect automatically |
| Operational script run against the database | Does not detect automatically |
| Trigger updating additional data another cache depends on | Does not build a dependency graph to clear that cache |
| Another application instance with its own in-memory cache | Does not receive events just from using MyBatis |

If writers fall outside invalidation scope, options may include:

- Not using second-level cache for that query.
- Using expiration aligned with an acceptable freshness bound.
- Designing an application cache or provider with cross-instance invalidation.
- Using versioning or a freshness validation check on read.

These are distinct strategies; choose according to the contract rather than applying all by default.

### 8.1 If Using Events for Invalidation

Events should reflect a committed update. Emitting a clear before the transaction completes can allow a reader to reload the old value, after which the writer commits with no matching invalidation left.

An event-driven design must also handle latency, retries, duplicates, and lost events. A transactional outbox can help coordinate database writes with event emission by design, though end-to-end latency still needs handling and measurement.

Between commit and when invalidation takes effect, stale data can still be read. Thus asynchronous invalidation usually must be described by an appropriate freshness contract rather than automatically promising “immediate fresh reads”.

## 9. Cache Keys Must Reflect Everything the Query Depends On

MyBatis cache keys derive from factors such as statement ID, SQL, pagination, parameter values passed to the statement, and relevant configuration context. They do not automatically include arbitrary application state.

Check specifically:

- Is the tenant expressed in SQL and parameters?
- Does the result depend on roles or context stored in `ThreadLocal`?
- Does a routing datasource make identical SQL and parameters read different data sources?
- Do plugins alter SQL or results based on context not yet reflected in the cache key?

For example, two tenants both call `findByCode("A01")`, yet tenant selection happens implicitly via routing context. If they share cache scope and keys do not distinguish tenants, a cache hit may come from the wrong data source.

Do not assume cache keys automatically understand every authorization or routing context. Keep cache scopes and key components aligned with the data contract.

## 10. Policies Suited to Different Data Patterns

| Workload Pattern | Direction to Consider | Conditions to Verify |
|---|---|---|
| Read-heavy reference data, rare updates, one clear writer | Second-level cache may fit | Invalidation covers the writer, results are small, clear immutability/copy contract |
| Data with many writers outside MyBatis | Avoid default L2 or design different invalidation | Tolerable staleness, update propagation, and event failures |
| Detail requiring immediate read-after-write | Authoritative read path and cache control | L1, L2, transactions, replicas, and “read-your-writes” scope |
| Highly variable search results, low repetition | May not be worth caching | Hit ratio, entry size, and miss cost |
| Statistics tolerating lag by contract | Cache or pre-aggregated data under dedicated policy | Actual lag from update to display |
| Write-gating preconditions like remaining stock | Decide at the database with proper concurrency control | Never rely solely on a possibly stale cached value |

For inventory as an example, a UI may display reference stock per policy, yet reserving stock must check conditions against authoritative data. A conditional update is one way to enforce the rule in the database:

```sql
UPDATE stock
SET available = available - ?
WHERE sku = ?
  AND available >= ?;
```

Calling code must check affected row counts and handle transactions as designed. A prior cached stock reading does not replace this write guard.

## 11. When a Read Path Must Bypass Cache

Declaration:

```xml
<select id="findForDecision"
        resultType="example.api.StockSnapshot"
        useCache="false">
    SELECT sku, available
    FROM stock
    WHERE sku = #{sku,jdbcType=VARCHAR}
</select>
```

`useCache=false` controls second-level cache usage for that statement. It does not automatically disable session local cache.

If the requirement is not reusing results across statements within one session, consider `localCacheScope=STATEMENT` or deliberate session/local-cache management. Do not change factory-wide settings without evaluating other mappers affected.

`flushCache=true` on a select is a different tool: it can clear related caches upon execution per MyBatis mechanics. Putting it on every select to stay “always fresh” can cause broad invalidation and defeat caching while still not solving replica lag or transaction snapshot semantics.

Even when bypassing MyBatis caches, freshness still depends on the database node being read, isolation level, and transactions. “Reached the database” does not always mean “sees every latest commit across all data sources”.

## 12. Test Caching Against Read and Update Schedules

A test that merely calls the same mapper twice and sees the second call run faster does not verify a caching policy.

### 12.1 Distinguish Local Cache and Second-Level Cache

To test local cache, use the same session and observe reuse.

To test second-level cache, use separate sessions with appropriate commit/close lifecycles. Using the same session lets local cache mask whether L2 is actually working.

Observe actual SQL execution counts alongside returned results; raw timings alone are easily noisy from database caches and machine load.

### 12.2 Scenarios That Should Be Covered

| Scenario | What to Verify |
|---|---|
| Read, close read session, then read in a new session | Does L2 work as configured? |
| Write and commit within the same cache scope | Do new readers receive updated values per policy? |
| Write then rollback | Uncommitted data is not published and cache contract holds |
| Write from a related namespace | Does invalidation cover the dependency? |
| Direct write outside MyBatis | Does the system tolerate staleness or handle it? |
| Two application instances | Does invalidation cross process boundaries? |
| Older reader finishes after writer | Can a stale result get written back into cache? |
| Mutate a fetched object | Does it unintentionally affect other reads? |
| Identical parameters across two tenants/contexts | Do cache keys isolate data properly? |
| Across cache clearing intervals | Does actual behavior match product freshness descriptions? |

For freshness tests, use versioned data or clearly changing values to check which version the reader observes. A “not null” assertion will not catch stale reads.

When testing concurrency, use test synchronization primitives to force the read/write schedule under test rather than adding sleep delays and hoping threads interleave properly.

## 13. Measure Benefits and Measure Stale Reads

Metrics to monitor:

- Hits/misses by namespace or meaningful query group.
- Query cost on cache miss and size per entry.
- Invalidation frequency and reload rate after clears.
- Memory or storage footprint, serialization, and allocations.
- Latency from committed update until readers see the new version.
- Rate of freshness-contract violations in controlled checks.

A high hit ratio alone does not prove efficiency. Caching a very cheap query may save less than the cost of copying and retaining data. A cache constantly cleared by writes can produce frequent misses and concurrent reload bursts.

Conversely, a great hit ratio can come from keeping stale data longer than permitted. Evaluate performance together with correctness rather than letting one metric stand for both.

## 14. Process for Selecting Caching for a Query

### Step 1: Write Down the Freshness Contract

Define who must see updates, when, and how much lag is acceptable.

### Step 2: List Dependencies and Writers

Document tables or data sources the result depends on, write namespaces, other applications, jobs, and operational tasks that can update them.

### Step 3: Identify Deployment Scope

Single or multiple instances, single or multiple factories, datasources, and tenants. Verify cache keys reflect data scope.

### Step 4: Pick the Smallest Mechanism Meeting Requirements

This may be short transaction-scoped local cache, L2 on a mapper group with clear dependencies, an application cache with custom invalidation, or no caching for that query.

### Step 5: Test Read/Write Schedules and Measure

Verify commits, rollbacks, external writers, concurrency, and multi-instance behavior. Then measure throughput, latency, memory footprint, and freshness.

### Step 6: Re-Verify Whenever Write Paths Change

Adding an import job, adding a write service, or moving a mapper to another namespace can invalidate an old cache policy. Update dependencies are part of cache design, not side notes.

## 15. Misunderstandings to Avoid

| Misunderstanding | What to Remember |
|---|---|
| `useCache=false` turns off all caches | It does not automatically disable session local cache |
| `clearCache()` clears caches everywhere | It affects only the corresponding session's local cache |
| Writing to a table clears all queries reading that table | MyBatis does not track table dependencies across namespaces |
| cache-ref is a distributed cache | It shares a cache within related configuration scope; it does not sync JVMs |
| flushInterval is an exact TTL from database change | It is an interval-based cleanup mechanism, not an end-to-end freshness guarantee |
| Infrequently changing data makes staleness harmless | Business requirements decide needed freshness |
| readOnly=true is just a way to skip serialization | It also implies a reference-sharing and immutability contract |
| Cache cleared at commit can never be stale | Concurrent readers and out-of-scope writers still matter |

Caching starts from update flows and freshness requirements. Only once you know who can mutate data, when changes are published, and which readers must see them can you tell whether local cache, namespace cache, or another mechanism fits.