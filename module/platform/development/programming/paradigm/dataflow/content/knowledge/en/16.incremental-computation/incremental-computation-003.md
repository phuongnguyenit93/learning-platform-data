# Cache Invalidation When Data Changes

In **dataflow programming**, a value is often computed from one or more inputs and forwarded to subsequent steps. To avoid recomputing the same result, the system can store intermediate results in a **cache**. However, when source data changes, stored results may no longer be correct. If the pipeline continues using stale values, downstream steps compute on outdated data and may emit wrong results.

**Cache invalidation** is the process of marking or removing cached values that are no longer valid when dependent data changes. In incremental computation, invalidation must follow dependency relationships: when an input changes, results derived from that input must be identified, invalidated, and recomputed when needed.

This lesson explains how to model cache dependencies, compares TTL with event-driven invalidation, distinguishes cache-aside/write-through/write-behind, handles race conditions, versioning, distributed caches, and explains how to avoid losing the benefits of incremental computation when data changes.

## 1. Why Does a Cache Need Invalidation?

Suppose a system computes a customer profile from account data and transaction history:

```mermaid
flowchart TD
    A["Account data"] --> P["Customer profile"]
    T["Transactions"] --> S["Spending summary"]
    P --> R["Risk score"]
    S --> R
    S --> D["Dashboard"]
    R --> D
```

If an account changes its address, the cached customer profile and dashboard may become stale. If a new transaction is recorded, the spending summary and risk score may need recomputation. Clearing unrelated caches is wasteful; keeping caches that depend on old data produces incorrect results.

Cache invalidation must answer three questions:

1. **Which values are affected?** Identify the cache keys or set of results depending on the changed data.
2. **When is a value no longer valid?** Immediately after commit, upon receiving an event, when a version changes, or when TTL expires?
3. **What happens after invalidation?** Delete and recompute on demand (lazy), recompute immediately (eager), update via delta, or serve stale values within an allowed window.

A cache is not the authoritative data source. In common cache-aside setups, the database or source system remains the primary store; the cache only holds copies or derived results for faster reads.

## 2. Cache Keys and Dependency Relationships

A cache entry typically has the form:

\[
\text{CacheEntry}=(\text{key},\text{value},\text{metadata})
\]

Metadata may include version, creation timestamp, TTL, tags, a dependency list, or schema information.

For example:

| Cache key | Value | Dependencies |
| --- | --- | --- |
| `account:42` | Account details | Account 42 record |
| `profile:42` | Customer profile | Account 42, preferences 42 |
| `spending:42:2026-12` | Monthly spending total | Account 42 transactions in that month |
| `risk:42` | Risk score | Profile 42, spending summary |
| `dashboard:42` | Dashboard data | Profile 42, spending 42, risk 42 |

When `account:42` changes, the `profile:42` cache and downstream derived results may be affected. However, `spending:42:2026-12` only needs invalidation if the change relates to data used by the spending calculation.

### 2.1. Dependency Graph

Dependency relationships can be represented as a directed graph:

```mermaid
flowchart TD
    A["account:42"] --> P["profile:42"]
    F["preferences:42"] --> P
    T["transactions:42"] --> S["spending:42"]
    P --> R["risk:42"]
    S --> R
    P --> D["dashboard:42"]
    R --> D
    S --> D
```

When a source node changes, the system follows edges from that node to derived nodes to find the set of caches requiring invalidation. This is **dependency-based invalidation**.

### 2.2. Invalidation by Key, Tag, and Dependency

| Strategy | How it works | Suitable when |
| --- | --- | --- |
| Exact-key invalidation | Delete a specific cache key | Dependencies are simple, exact keys are known |
| Tag/group invalidation | Delete every entry attached to a tag | One record affects many cache variants |
| Dependency graph | Traverse derived results from the changed source | Pipelines have multiple computation layers |
| Version/generation | Change the version so old keys are no longer read | Avoiding synchronous bulk deletions |
| TTL expiration | Entries expire automatically after a duration | Bounded staleness is acceptable |

Strategies can be combined. For example, a dependency graph identifies the affected group, versioning ensures readers do not use old entries, and TTL acts as a safety net when invalidation events are lost.

## 3. Invalidation and Recomputation Are Two Distinct Steps

When data changes, derived results can be handled in several ways:

- **Invalidate:** mark an entry unusable or delete it.
- **Recompute:** recalculate from current data.
- **Incremental update:** update the old result using the change (delta) if the computation supports it.
- **Refresh:** recompute before the next request to avoid a cache miss on the read path.

For example, monthly spending is cached. A new transaction of 200,000 VND is added:

\[
\text{newTotal}=\text{oldTotal}+200.000
\]

If the new transaction only increases the total and no other rules apply, a delta update can be used instead of deleting and rescanning all transactions. However, if an old transaction is modified, canceled, or changes month, both old and new values are needed to compute the exact delta:

\[
\Delta=\text{newAmount}-\text{oldAmount}
\]

If sufficient information is unavailable or the computation cannot be safely updated incrementally, invalidation followed by recomputation is usually simpler and more accurate.

### Lazy and Eager Recomputation

| Approach | Behavior | Advantages | Trade-offs |
| --- | --- | --- | --- |
| Lazy | Delete/mark stale; recompute when a reader arrives | Avoids recomputing rarely accessed data | First request after invalidation may be slow |
| Eager | Recompute immediately when source changes | Subsequent readers get fresh values early | Wastes resources if there are no readers |
| Refresh-ahead | Refresh before TTL expires or before predicted access | Reduces cache misses | May recompute unnecessarily |
| Incremental update | Apply delta to current state/cache | Avoids full recomputation | Requires correct update logic and duplicate/ordering handling |

## 4. TTL Does Not Fully Replace Data-Driven Invalidation

**TTL (time-to-live)** limits how long an entry is considered valid since creation or refresh. For example, a profile cache has a 5-minute TTL; after 5 minutes, the entry is considered expired.

TTL is useful when:

- Data changes infrequently and brief staleness is acceptable.
- No reliable event exists to notify of changes.
- Bounding the lifetime of orphaned entries.
- Acting as a safeguard when invalidation events are lost.

However, TTL does not guarantee entries are always fresh. If data changes immediately after the cache is populated and TTL is 5 minutes, readers can still receive stale values for nearly 5 minutes.

### Comparing TTL and Event-Driven Invalidation

| Criterion | TTL | Event-driven invalidation |
| --- | --- | --- |
| When entry is removed | On expiration | Upon receiving data-change notification |
| Freshness | Bounded staleness by TTL, if clocks/refreshes are right | Can be faster, but depends on delivery |
| Complexity | Low | Must emit, deliver, and process invalidation events |
| Lost events | Irrelevant to TTL; entry still expires | Cache may stay stale until next edit or TTL |
| Recompute load | Many entries may expire simultaneously | May spike after a large change |
| Suitable for | Data tolerating bounded staleness | Data needing fast reflection of changes |

### Combining Both Mechanisms

A practical design often uses event-driven invalidation for fast reaction and TTL as an upper bound on entry lifetime. TTL should be treated as a safety net, not an excuse to skip dependency tracking when data needs prompt updates.

## 5. Write Strategies and Their Impact on Caches

The write strategy determines when the cache and the primary data store are updated.

### 5.1. Cache-Aside (Lazy Loading)

Read flow:

1. Check the cache.
2. If a valid entry exists, return it.
3. On cache miss, read from the data source.
4. Write the result into the cache and return it.

Typical write flow:

1. Write to the database successfully.
2. Invalidate related cache keys.
3. The next reader reads from the database and populates the cache with the new value.

```mermaid
sequenceDiagram
    participant App
    participant DB
    participant Cache
    App->>Cache: GET key
    Cache-->>App: MISS
    App->>DB: SELECT current value
    DB-->>App: value
    App->>Cache: SET key = value
    App-->>App: Return value
    Note over App,DB: On data write
    App->>DB: UPDATE and COMMIT
    App->>Cache: DELETE key
```

Cache-aside is easy to implement and loads only accessed data. However, a race condition exists if an older read runs concurrently with a write and invalidation; see Section 9.

### 5.2. Write-Through

The application writes through a cache layer; the cache layer updates the primary data store and the cache under one protocol:

```text
Application -> Cache layer -> Database
                    |
                    +-> update cached value
```

Write-through updates the cache along the write path, reducing the gap between database and cache when implemented coordinately. However, the database and cache are usually not in the same ACID transaction; a failure between the two steps can still leave them out of sync. Write ordering, retries, and failure recovery must be defined.

### 5.3. Write-Behind (Write-Back)

The application updates the cache first, then writes to the database asynchronously later:

```text
Application -> Cache
                 |
                 +-> asynchronous write queue -> Database
```

Write-behind can accelerate the write path and batch multiple updates, but carries higher risk:

- The cache may contain data not yet committed to the database.
- A process crash can lose the write queue if the queue is not durable.
- Other readers may see new values before the primary store updates.
- Write ordering and retries can cause old writes to overwrite new ones without versioning.

Use only when that consistency model is acceptable and clear durable queues, retries, idempotency, ordering, and recovery mechanisms are in place.

### 5.4. Comparison

| Strategy | Write path | Advantages | Main risks |
| --- | --- | --- | --- |
| Cache-aside | DB first, invalidate cache | Simple, loads on demand | Read/write race and cache misses |
| Write-through | Cache layer coordinates DB and cache writes | Cache updated on the write path | Two systems do not inherently share a transaction |
| Write-behind | Cache first, DB asynchronously | Fast write path, can batch | Data loss/sync lag if queue is not durable |

Exact names and ordering can vary across libraries/frameworks. What must be defined are the authoritative source, commit timing, cache update timing, and failure behavior.

## 6. Invalidation Propagating Through a Computation Graph

In incremental computation, a result may depend indirectly on many inputs. If a source node changes, all derived nodes may require invalidation in dependency order.

For example:

```mermaid
flowchart TD
    A["Raw sales"] --> B["Daily totals"]
    B --> C["Monthly totals"]
    C --> D["Sales dashboard"]
    A --> E["Product ranking"]
    E --> D
    F["Product catalog"] --> E
```

If a sales record changes:

- `Daily totals` for the relevant day is affected.
- `Monthly totals` containing that day may be affected.
- `Sales dashboard` needs an update.
- `Product ranking` is affected only if the revenue change participates in the ranking calculation.

If the catalog changes a product name without changing sales figures, the ranking order may remain valid, while name display requires refreshing. The dependency graph should reflect **inputs actually used**, avoiding overly broad invalidation.

### 6.1. Downstream Invalidation

With an edge \(A\rightarrow B\) meaning B depends on A. When A changes, traverse outgoing edges to find all derived nodes:

\[
\text{Affected}(A)=\{A\}\cup\text{Descendants}(A)
\]

Affected nodes can have their caches deleted or marked dirty. During recomputation, the scheduler only needs to recalculate the required nodes according to the dependency graph.

### 6.2. Recomputation Order

For eager recomputation, respect topological order: compute input nodes before derived nodes. If a node has multiple dependencies, recompute only when valid versions of all required dependencies are available.

With lazy recomputation, nodes are marked dirty; when a reader requests a value, the runtime recomputes in dependency order. Each node can be memoized so multiple readers share the new result.

### 6.3. Dependency Cycles

The dependency graph of derived values should be a DAG or have dedicated cycle-handling semantics. If there is a cycle where A depends on B and B depends on A, invalidation can use a `visited` set to avoid infinite loops, but recomputation cannot simply use topological sort. A fixed-point model, iteration, or dependency redesign is required.

## 7. Tag Invalidation and Versioned Cache Keys

### 7.1. Tag/Group Invalidation

A cache entry can carry multiple tags:

```text
cache:product:42:summary
  tags = [product:42, category:books, tenant:7]
```

When product 42 changes, the system invalidates tag `product:42` and deletes entries bearing that tag. When the books category changes, every entry tagged `category:books` can be invalidated.

Tag invalidation is useful when one record affects many query/filter/sort variants that are hard to enumerate as exact keys. In return, a reverse index from tags to entries must be managed, updated, and recovered consistently.

### 7.2. Version/Generation Keys

Instead of deleting every entry, a version can be embedded into the cache key:

```text
profile:42:v17
profile:42:v18
```

When data changes, increment the generation from 17 to 18. Readers only query the key with the current version; the version 17 entry becomes unreachable and is cleaned up later by TTL/eviction.

Advantages:

- Avoids deleting large numbers of related keys synchronously at once.
- Readers can detect stale entries by version.
- Reduces the risk of an older read overwriting a newer value if publish operations only accept the current version.

Trade-offs:

- Needs an authoritative place to store the version.
- Old entries occupy memory until eviction/TTL.
- Requires coordinating versions across instances and dependencies.

### 7.3. Dependency Version Vectors

A result depending on multiple sources can record the version of each source:

\[
V_{\text{result}}=(v_A,v_B,v_C)
\]

On read, compare current dependency versions against the versions captured when the result was computed. If any component differs, the result is stale. This is useful when a result depends on multiple independently changing sources, though version checks may cost extra reads or require a consistent snapshot.

## 8. Distributed Caches and Invalidation Events

In multi-instance systems, each process may have its own local cache or share a distributed cache. When data changes on instance A, instances B and C also need to know which entries are no longer valid.

```mermaid
flowchart TD
    W["Writer / Service A"] --> DB["Primary database"]
    DB --> O["Outbox / change event"]
    O --> B["Event broker"]
    B --> A["Instance A cache"]
    B --> C["Instance B cache"]
    B --> D["Instance C cache"]
```

An invalidation event may contain:

```json
{
  "eventId": "evt-901",
  "entityType": "account",
  "entityId": "42",
  "version": 18,
  "changedFields": ["address"],
  "occurredAt": "2026-12-06T10:00:00Z"
}
```

Consumers use the entity ID or tag to locate related caches, then delete the entries or update the generation.

### 8.1. Why Emit Events After Commit?

If an invalidation event is emitted before the database commits, a consumer may clear the cache and a reader may reload old data from the database before the transaction commits. Later, the database changes without a second event; the newly loaded cache becomes stale.

A safer order is:

1. Write data and commit the transaction.
2. Emit an invalidation event corresponding to the committed version.
3. Consumers apply the invalidation/version update.

However, if the process crashes after commit but before publishing the event, the event can be lost. A **transactional outbox** closes this gap by writing the business update and outbox record in the same transaction; a separate publisher reads the outbox and sends the event.

### 8.2. Event Delivery May Duplicate or Arrive Out of Order

Brokers can redeliver messages, and consumers can receive duplicate events or older events after newer ones. Therefore, consumers should:

- Be idempotent: invalidating the same key multiple times remains safe.
- Compare versions: never downgrade generation from 18 back to 17.
- Record applied event IDs or versions if deduplication is required.
- Never assume event arrival order equals commit order.

### 8.3. Lost Invalidation Events

If an event is lost, the cache can hold stale values until TTL or the next invalidation. Mitigations include:

- Durable brokers and consumer retries.
- Transactional outbox or CDC.
- TTL as a maximum staleness bound.
- Periodic reconciliation between cache generation and source version.
- Read-through version checks for critical data.

TTL provides a useful staleness bound only if reloads read from a sufficiently fresh source rather than continuously refreshing the same stale value from a lagging replica. For caches populated from read replicas, account for replication lag or check an authoritative version; otherwise, an expired entry can be reloaded with old data and live for another full TTL.

For data requiring strong consistency, do not rely solely on best-effort pub/sub.

## 9. Race Condition: Old Read Writing to Cache After Invalidation

A common bug in cache-aside:

1. Reader A checks the cache and misses.
2. Reader A reads database version 10 but has not written to the cache yet.
3. Writer B updates the database to version 11 and deletes the cache.
4. Reader A finishes and writes the version 10 value into the cache.
5. Subsequent readers read version 10 even though the database is at version 11.

```mermaid
sequenceDiagram
    participant R as Reader
    participant DB as Database
    participant C as Cache
    participant W as Writer
    R->>C: GET key
    C-->>R: MISS
    R->>DB: Read version 10
    W->>DB: Commit version 11
    W->>C: Invalidate key
    DB-->>R: Return version 10
    R->>C: SET stale version 10
```

This is a **stale repopulation race**. Merely deleting the cache after a write is not enough if an old read is in-flight.

### Mitigating the Race

1. **Version check:** publish the cache entry only if the version at load time is still the current version.
2. **Generation key:** readers write to keys tagged with the generation read; after invalidation, new readers query the new generation.
3. **Per-key synchronization:** synchronize loading and invalidation per key; simple, though writers may wait on I/O.
4. **Fencing tokens:** issue monotonically increasing tokens and accept cache writes only with the latest token.
5. **Short TTL + retry:** limits stale duration, though it does not eliminate the race itself.

A read that started before a write committed may still return old data for that specific request. If the contract requires read-your-writes or linearizable reads, stronger transaction/version coordination or synchronization is needed; asynchronous invalidation alone typically provides only eventual consistency.

## 10. Cache Stampede After Invalidation

When a popular cache key is invalidated, many requests may miss simultaneously and query the database or recompute an expensive value together. This phenomenon is called a **cache stampede** or thundering herd.

For example, a dashboard is read simultaneously by 5,000 clients. When the entry expires, all 5,000 requests may run the aggregation query at once.

Mitigations:

- **Single-flight/request coalescing:** only one loader computes the value per key; other requests await the same future.
- **Refresh-ahead:** refresh before expiration.
- **Jittered TTL:** add random jitter so multiple keys do not expire simultaneously.
- **Stale-while-revalidate:** within allowed bounds, return the stale value while one worker refreshes in the background.
- **Rate limit/concurrency limit:** cap concurrent recomputations.
- **Precompute:** recompute critical datasets ahead of traffic bursts.

Stale-while-revalidate is not suitable for all data. Account balances, access permissions, or payment states may not tolerate serving stale values; analytics dashboards may tolerate a few seconds of staleness.

## 11. Caching Negative Results and Tombstones

Caches do not store only present data. Systems can also cache "not found" results (negative caching), such as `user:42 = NOT_FOUND`.

If user 42 is later created without invalidating the negative cache, readers continue seeing `NOT_FOUND` until TTL expires. Therefore, create operations must also emit invalidations for keys that could have been negatively cached.

A **tombstone** is a marker indicating an entity has been deleted. Tombstones distinguish "unknown" from "deleted," especially in distributed systems or when delayed old events arrive. Simply deleting the cache entry allows a delayed update event to accidentally reload a deleted entity. Versions or deletion markers prevent resurrection.

## 12. Java Example: Dependency-Based Invalidation

The Java 17 example below maintains cached values and a `source -> dependent` edge graph. When a source changes, `invalidateFrom` traverses all derived nodes, removes affected cache entries, and returns the set of invalidated keys.

```java
import java.util.ArrayDeque;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

public class DependencyCacheDemo {
    static final class DependencyCache {
        private final Map<String, Object> values =
                new ConcurrentHashMap<>();
        private final Map<String, Set<String>> dependents =
                new ConcurrentHashMap<>();

        void dependsOn(String source, String derived) {
            dependents.computeIfAbsent(
                    source, ignored -> ConcurrentHashMap.newKeySet())
                    .add(derived);
        }

        void put(String key, Object value) {
            values.put(key, value);
        }

        Object get(String key) {
            return values.get(key);
        }

        Set<String> invalidateFrom(String changedKey) {
            Set<String> invalidated = new LinkedHashSet<>();
            ArrayDeque<String> pending = new ArrayDeque<>();
            pending.add(changedKey);

            while (!pending.isEmpty()) {
                String current = pending.removeFirst();
                if (!invalidated.add(current)) {
                    continue; // Prevent loops when graph has converging edges or cycles.
                }

                values.remove(current);
                for (String dependent :
                        dependents.getOrDefault(current, Set.of())) {
                    pending.addLast(dependent);
                }
            }
            return invalidated;
        }
    }

    public static void main(String[] args) {
        DependencyCache cache = new DependencyCache();

        // account -> profile -> dashboard
        // transactions -> spending -> dashboard
        cache.dependsOn("account:42", "profile:42");
        cache.dependsOn("profile:42", "dashboard:42");
        cache.dependsOn("transactions:42", "spending:42");
        cache.dependsOn("spending:42", "dashboard:42");

        cache.put("account:42", "account-v1");
        cache.put("profile:42", "profile-v1");
        cache.put("transactions:42", "transactions-v1");
        cache.put("spending:42", "spending-v1");
        cache.put("dashboard:42", "dashboard-v1");

        System.out.println("before=" + cache.get("dashboard:42"));

        Set<String> invalidated =
                cache.invalidateFrom("account:42");
        System.out.println("invalidated=" + invalidated);
        System.out.println("after="
                + cache.get("dashboard:42"));
        System.out.println("spending="
                + cache.get("spending:42"));
    }
}
```

Save as `DependencyCacheDemo.java`, compile, and run on JDK 17+:

```text
javac DependencyCacheDemo.java
java DependencyCacheDemo
```

Output:

```text
before=dashboard-v1
invalidated=[account:42, profile:42, dashboard:42]
after=null
spending=spending-v1
```

### Example Analysis

- The edge `source -> derived` indicates the derived value depends on the source.
- When `account:42` changes, traversal removes `account:42`, `profile:42`, and `dashboard:42`.
- `spending:42` does not depend on the account in the sample graph, so it remains cached.
- `LinkedHashSet` both prevents processing a node multiple times and preserves traversal order for clear observation.
- `ConcurrentHashMap` and concurrent sets protect individual operations; they **do not make the entire traversal an atomic transaction**.

This example demonstrates dependency invalidation within a single JVM. Real-world systems must coordinate graph and cache updates with versioning/locking or consistent snapshots to prevent another writer from repopulating a stale value while traversal is running. Dependency edges must also be properly registered when creating derived values and managed when schemas or computation logic change.

## 13. Version Check Example to Prevent Stale Repopulation

A safe rule is attaching versions to cache entries. Readers write results only if the source version has not changed during loading:

```text
load:
  observedVersion = source.currentVersion(key)
  value = source.read(key)
  latestVersion = source.currentVersion(key)

  if latestVersion == observedVersion:
      cache.put(key + ":" + observedVersion, value)
  else:
      discard loaded value and retry

invalidate/update:
  commit source data
  advance source version
```

If the source changes from version 10 to 11 while a reader is loading version 10, the reader must not publish version 10 under generation 11. With versioned keys, new readers only query `key:11`; `key:10` is no longer selected.

Version checks must ensure the read version corresponds to the data snapshot read. Reading value and version from two inconsistent snapshots can still tag an old value with a new version. Database transactions/snapshots or returning the version alongside the row in a single read can prevent this.

## 14. Invalidation and Consistency

No single consistency level fits every cache. Contracts must specify how long readers may see stale data and after which events they must see fresh data.

| Level/property | Behavior |
| --- | --- |
| Eventual consistency | Instances eventually converge after invalidations/updates propagate |
| Bounded staleness | Permits stale data within a time or version bound |
| Read-your-writes | Writers immediately see their own changes on subsequent reads |
| Strong/linearizable behavior | Reads are ordered consistently with writes per contract |

Cache invalidation over pub/sub usually targets eventual consistency. If read-your-writes is required, return the committed value directly to the writer, attach a minimum version to the session, or bypass the cache for reads immediately following writes. If strong consistency across multiple instances is required, use an authoritative version/transaction source; deleting local caches alone is insufficient.

### Invalidation Events Should Carry Versions

Suppose a consumer receives events:

```text
account:42 version=18
account:42 version=17
```

If version 17 arrives late after version 18, the consumer must not downgrade generation to 17. Basic rule:

\[
\text{newGeneration}=\max(\text{currentGeneration},\text{eventVersion})
\]

With multiple dependencies, each source's version can be stored in the derived result's metadata. During recomputation, the runtime verifies every dependency remains at the exact version read.

## 15. Protecting Invalidation During Data Writes

A safe write flow typically includes:

1. Validate the request and identify affected dependencies.
2. Write changes to the primary data store inside a transaction.
3. Write an invalidation/outbox record in the same transaction if event delivery must be guaranteed.
4. Commit the transaction.
5. Publisher emits events from the outbox/broker.
6. Consumers invalidate caches or advance generations idempotently.
7. Subsequent readers load or recompute values under the new version.

### Why Avoid Invalidating Before Commit?

If the cache is deleted first and the database transaction rolls back, a cache miss reads and reloads old data; this may be correct but adds unnecessary load. A more dangerous case occurs when invalidation is sent early, a reader reloads old data before the transaction commits, and then the write commits without emitting another event.

### Transactional Outbox

An outbox stores events in the same database transaction as the business change. Publishers may deliver duplicates; consumers must be idempotent. While this does not automatically guarantee exactly-once delivery, it prevents lost notifications caused by crashes between commit and publish.

### CDC

Change Data Capture reads committed changes from the transaction log or equivalent mechanism and emits them as events. CDC is useful when multiple services must react to changes without requiring every write path to publish independently. Consumers still need to handle duplicates, ordering, schema evolution, and replay.

## 16. Operating Cache Invalidation

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `cache_hit_total` / `cache_miss_total` | Cache hit/miss rate |
| `cache_invalidation_total` | Number of entries/tags invalidated |
| `invalidation_lag` | Latency from commit until cache consumers apply the event |
| `stale_read_total` | Number of times readers are detected using stale versions |
| `recompute_total` | Number of derived-value recomputations |
| `recompute_duration` | Cost of recomputation |
| `dependency_fanout` | Number of nodes affected by one change |
| `cache_entry_age` | Age of entries when read |
| `outbox_backlog` | Number of invalidation events awaiting publish |
| `consumer_lag` | Event processing lag of cache consumers |
| `stampede_waiters` | Number of readers waiting on the same load |

Avoid using cache keys or user IDs as high-cardinality metric labels. Use logs/traces to look up specific keys; group metrics by cache namespace, entity type, or operator.

### Recommended Alerts

- Outbox backlog growing continuously.
- Invalidation lag exceeding the consistency budget.
- High cache hit rate accompanied by rising stale-read or version mismatches.
- A single change causing abnormal invalidation fan-out.
- Simultaneous recomputation spikes after deployments or TTL expirations.
- Growing cache memory while business key count stays flat, suggesting old entries are not evicted.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using TTL only for data needing immediate updates | Readers receive stale data until expiration | Event-driven invalidation or version checks |
| Invalidating only root caches | Derived caches still depend on stale data | Traverse dependency graphs/tags |
| Invalidating before commit | Readers may reload stale data | Commit then emit events, use outbox |
| Stale read repopulating cache after invalidation | Stale repopulation race | Version/generation, fencing, or per-key coordination |
| Non-durable pub/sub | Instances may miss invalidations | Durable events, outbox/CDC, and reconciliation |
| Old event overwriting newer version | Cache generation regresses | Monotonic versions and idempotent consumers |
| Overly broad deletion | Cache hits drop, recomputations rise | Track accurate dependencies and tags |
| Ignoring negative caches | Newly created entities still report NOT_FOUND | Invalidate negative entries too |
| No cache stampede protection | Many requests recompute concurrently | Single-flight, refresh-ahead, jittered TTL |
| Non-durable write-behind | Crashes lose unflushed updates | Durable queue, retry, and recovery |
| Not cleaning up dependency metadata | Reverse index grows without bound | Manage lifecycle of graph edges and entries |

## 18. Applied Exercises

### Exercise 1 — Identify the Affected Cache Set

A dashboard depends on profile and spending summary. Profile depends on account; spending summary depends on transactions. When account changes its address, which caches need invalidation?

**Hint:** Account and profile are definitely affected; dashboard may be affected if it displays profile details. Spending summary does not depend on account in the stated graph, so it does not need deletion.

### Exercise 2 — TTL or Event Invalidation?

A user permissions cache has a 30-minute TTL. When an administrator revokes permissions, can the system wait for TTL expiration?

**Hint:** Usually no, if revocations must take effect immediately. Event/version-based invalidation is needed, and sensitive operations may bypass the cache or check an authoritative version.

### Exercise 3 — Stale Repopulation

A reader loads version 5. A writer commits version 6 and deletes the cache. Then the reader writes version 5 into the cache. What mechanism prevents the stale entry from being selected?

**Hint:** Versioned keys/generations or compare-and-set/fencing tokens; publish only if the source version still matches the read version.

### Exercise 4 — Lost Invalidation Event

The database commits successfully, but the process crashes before publishing the invalidation. What needs to be added?

**Hint:** Transactional outbox or CDC, durable delivery, consumer retries, and TTL/reconciliation as a safety net.

### Exercise 5 — Updating Derived Value with Delta

Total spending is currently 1,000,000 VND. A 100,000 VND transaction is edited to 70,000 VND. What delta should be applied?

**Hint:** \(\Delta=70.000-100.000=-30.000\). The new total is 970,000 VND, assuming this transaction is the only changed input and no other rules apply.

### Exercise 6 — Cache Stampede

A popular key is invalidated and 2,000 concurrent requests suffer a cache miss. What solution is needed?

**Hint:** Single-flight/request coalescing so only one loader reads the source; combine with concurrency limits and stale-while-revalidate if data permits staleness.

## 19. Cache Invalidation Design Checklist

Before implementing, determine:

1. Which system is the authoritative data source?
2. Does the cache key represent an entity, query, or derived computation?
3. Which nodes does a derived value depend on directly and indirectly?
4. Which changes make an entry stale; can it be updated via delta?
5. Use exact-key, tag, dependency graph, or version/generation?
6. What are the maximum TTL and business staleness budget?
7. How are data writes and invalidation event emissions coordinated?
8. Is there an outbox/CDC or durable delivery to prevent lost events?
9. How are duplicate/out-of-order events handled using versions?
10. Can in-flight reads write stale values after invalidation?
11. Are read-your-writes or strong consistency required?
12. How are cache stampedes, negative caches, and tombstones handled?
13. How are state and dependency metadata cleaned up and recovered?
14. Which metrics measure invalidation lag, stale reads, fan-out, and recomputation?

## 20. Summary

**Cache invalidation** prevents stored values from continuing to be used after dependent data changes. In incremental computation, the dependency graph must be traced to pinpoint affected derived results; then entries are deleted, marked dirty, updated via delta, or recomputed on demand.

TTL bounds entry lifetime but does not react immediately to changes. Event-driven invalidation is faster, yet requires durable delivery, duplicate/ordering handling, and versioning. Cache-aside, write-through, and write-behind have different synchronization points; every strategy must address race conditions between reads, writes, and invalidations.

A reliable design clearly defines the authoritative data source, dependencies, consistency budget, versions, cancellation/recomputation, and recovery when events are lost. Once those rules are defined, caching accelerates pipelines while keeping incremental results accurate against current data.
