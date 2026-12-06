# Consistency vs. Availability Trade-offs During Network Partitions

## 1. Why does distributed caching face harder problems than local caching?

In a single-process application, a Caffeine cache lives inside the same JVM as most data-reading logic. Moving to a **distributed cache**, multiple processes or services share a cache layer like Redis—potentially with Redis replicas, per-JVM L1 caches, and an origin datastore in another cluster. Connectivity among these components is not always reliable.

Suppose an e-commerce system has two application instances:

```text
App A / Caffeine L1 ----+
                       +---- Redis L2 ---- Database
App B / Caffeine L1 ----+
```

Product `SKU-42`'s price was just updated from `V41` to `V42` in the database. Just then, the network between App B and Redis breaks while App B still holds `V41` in L1. If App B keeps returning `V41`, the system can serve requests, but with stale data. If App B must verify the new version via Redis or the authoritative source before responding, requests can fail without an eligible network path.

This is the **consistency vs. availability trade-off during network partitions**. This lesson belongs to the **Distributed Caching** chapter of the **DATA_CACHING** module, whose goal is reducing latency and origin load while controlling correctness, freshness, and capacity. We will analyze business-driven choices and how to observe them when using Redis, Caffeine, and Spring Cache.

After this lesson, you should be able to:

1. Accurately explain **Consistency, Availability, and Partition tolerance** in the CAP theorem without confusing them with TTL or ACID.
2. Identify which components lose communication during a **network partition** and which cached values remain accessible.
3. Choose **fail-open, fail-closed, stale fallback, or bounded origin reads** according to staleness tolerance.
4. Understand limits of Redis replication/failover, local L1 caches, and cross-instance invalidation messages.
5. Use versions/generations, reliable invalidation, fencing, and fault testing to express and verify consistency guarantees.

## 2. Defining CAP within a distributed data system

The **CAP** theorem states that when a **network partition** occurs between components of a distributed system, it is impossible to simultaneously guarantee both **CAP consistency** and **CAP availability** for all operations across the partitioned boundary.

| Property | Meaning to get right |
| --- | --- |
| **C — Consistency** | Usually interpreted as **linearizability**: reads/writes observe the system as a single copy of data with real-time ordering; a read following a completed write cannot return a value contradicting that guarantee |
| **A — Availability** | Every request reaching a **non-failing** node receives a contract-compliant response in finite time; rejecting with an error cannot be called CAP availability |
| **P — Partition tolerance** | The system must still operate in some defined way when nodes lose or suffer interrupted network communication, even though the nodes themselves remain alive |

**CAP does not mean every system picks two letters once forever.** Under healthy network conditions, a deployment can offer both consistent reads/writes and high availability. **When a partition actually happens**, it must decide which operations proceed and which must wait or fail if strong consistency guarantees are to be preserved.

### 2.1. C in CAP is not synonymous with every kind of "consistency"

In caching practice, *consistency* is also used for several distinct goals:

- **Cache coherence:** whether L1/L2 and the database converge on the same value.
- **Freshness:** whether returned data is within business-allowed staleness bounds.
- **Read-your-writes:** after a user writes version `42`, their next read does not see `41`.
- **Monotonic reads:** once `42` has been seen, reads do not regress to `41`.
- **Snapshot consistency:** reading a multi-key set belonging to the same logical snapshot.
- **ACID consistency:** database invariants maintained across transactions.

These properties **are not identical** to linearizability in CAP. For instance, an eventually consistent system can achieve session monotonic reads by passing version watermarks without becoming globally linearizable. Conversely, a cache with a 30-second TTL is not thereby guaranteed "30-second consistency" if loaders can write back stale data or read origins suffer replica lag.

### 2.2. Do not equate "returning HTTP 200" with true availability

If an app returns HTTP 200 with a stale value, it may be **available under a contract that permits staleness**. If the contract demands the exact price at checkout, returning an old price with HTTP 200 is not a valid success. Availability must be defined **alongside the operation's correctness contract**.

## 3. Where can network partitions happen?

An entire data center does not have to go dark to produce a network partition. A few broken links suffice to create divergent states.

```mermaid
flowchart LR
    U["Client"] --> A["App A / L1"]
    U --> B["App B / L1"]
    A --> R1["Redis primary"]
    B -. "Connection lost" .-> R1
    R1 -. "Replication interrupted" .-> R2["Redis replica"]
    A --> DB["Database"]
    B --> DB
    W["Writer"] --> DB
    W -. "Invalidation event may lag" .-> B
```

Fault classes to distinguish:

| Link failure | What can still operate | Risks |
| --- | --- | --- |
| App B cannot reach Redis | B may still have L1 or its own DB connection | Stale L1, misses surge to DB, divergent cache reads/writes |
| Redis primary and replica lose contact | One side holds older data; failover depends on cluster rules | Replication lag, version divergence, loss of some ACKed writes on failover |
| Invalidation event channel partitioned | Redis may have deleted entry while some L1s still hit | Not all replicas receive updates |
| A geographic region cannot reach authoritative origin | Regional service may return locally cached content | Data may exceed staleness limits; new writes cannot confirm |
| Slow link / packet loss instead of hard cut | Operations may still finish, just slowly | Timeouts, retries, duplicate load; unknown whether previous command applied |

**Slow networks and partitioned networks can be hard to distinguish via timeouts.** At the moment a request times out, the client usually knows only that it **did not receive a reply**; it cannot be sure whether the server executed the operation. Retrying writes or invalidations requires appropriate idempotency/version rules.

## 4. Two fundamental choices when freshness cannot be verified

Suppose the database committed `V42`, yet App B is isolated and holds only `V41`.

```mermaid
flowchart TD
    A["Request GET product K on App B"] --> B{"Does L1 hold proven-fresh copy?"}
    B -->|Yes| C["Return valid copy"]
    B -->|No or unknown| D{"Reachable authoritative source?"}
    D -->|Yes| E["Read origin within deadline and budget"]
    D -->|No| F{"Does business allow bounded stale?"}
    F -->|Yes, within limit| G["Return stale fallback with metrics"]
    F -->|No| H["Reject / availability error per contract"]
    E --> I{"Origin returns valid version?"}
    I -->|Yes| C
    I -->|No| F
```

### 4.1. Prioritize availability: controlled serving of stale copies

For low-sensitivity content like public avatars, news catalogs, or product recommendations, stale copies may be allowed within a published **age limit**:

- Prefer L1 while the cached copy is young enough under fallback policy.
- If Redis L2 loses connectivity, avoid forcing every request onto the DB.
- You can enable **stale-while-revalidate**, though background refreshes must also have deadlines and load caps.
- When connectivity recovers, use invalidation/versions so caches converge back to the origin.

This increases serving availability **at the risk of returning stale data**. The prerequisite is that the business genuinely tolerates stale values and limits are measured/monitored.

### 4.2. Prioritize consistency: reject or wait without confirmation

For permissions, credit limits, checkout prices, or critical transactions, an unverified cache entry may not be trustworthy enough:

- If the authoritative source or minimum version cannot be verified, **never return an old value as if confirmed valid**.
- Wait within a short deadline or use a stronger-consistency read path if a network route remains available.
- Once the deadline expires or required quorum/verification is absent, return an explicit error instead of producing wrong business outcomes.
- Record availability errors and design appropriate retry UX.

This is **fail-closed for correctness**: users may temporarily be unable to proceed, yet unverified decisions are never published.

### 4.3. Choices belong per operation, not as a system-wide label

An e-commerce system may:

- Allow the catalog page to show product descriptions stale by at most a short window.
- Require verifying inventory and price at checkout.
- Reject permission changes if the primary source cannot be verified.

Those are three different policies inside **the same application**, not a single blind "AP or CP" choice applied to every route.

## 5. Policy table by data criticality

| Data / operation | Can return stale during partition? | Reference policy |
| --- | --- | --- |
| Public news, reading recommendations | Possibly, within disclosed age limit | L1 stale fallback, bounded refresh, record staleness metrics |
| Product catalog or descriptions | Depends on business | Serve labeled stale copy if non-transactional |
| Product price on browsing page | Depends on constraints | May be stale for display, but checkout price must re-verify |
| Checkout price, reserved inventory | Typically no when accuracy is required | Verify authoritative source; if unavailable, indicate cannot complete |
| Access permissions, revocation state | High risk | Do not trust stale cache by default; verify per security policy |
| Low-risk feature flags | Depends on flag and fail-safe mode | Approved default/fallback per flag |
| Sessions or security tokens | Depends on auth model | Distinguish validated tokens, revocations, and expiry policy; never fail-open casually |

**Never substitute this table for real business analysis.** For example, a "feature flag" might only tweak UI, or it might toggle access controls. Security requirements and tolerable error bounds determine fail-open vs. fail-closed.

## 6. A timeline illustrating the trade-off

Suppose App A and App B each have L1, sharing Redis and a database:

| Time | Event | App A | App B |
| --- | --- | --- | --- |
| `t0` | Database and L1/L2 hold `revision 41` | Reads 41 | Reads 41 |
| `t1` | Network B → Redis/events partitioned | Connected normally | Left with only L1 41 |
| `t2` | Writer commits `revision 42`, invalidation reaches A/L2 | Can fetch 42 | Unaware 42 exists |
| `t3` | Requests hit A and B | Returns 42 per contract | **Returns 41** if prioritizing stale availability, or **errors** if requiring verified 42 |
| `t4` | B reconnects | A continues 42 | B must catch up or check version, drop 41 |

At `t3`, you cannot simultaneously require B to **immediately return guaranteed-latest data** and let B operate independently while **lacking the communication path needed to learn about version 42**. To boost availability, you can relax the contract to "allow staleness up to X" or pre-issue B a bounded verified snapshot—but that is a **different contract**.

### Never assume emitting an event means the whole system updated

If Writer emits "invalidate K", App A receives it, and App B misses it due to a partition, emission succeeding **does not** mean every L1 was cleared. Systems requiring bounded staleness must give B ways to detect missed events, check current revision/generation upon reconnect, or revalidate after a timeout.

## 7. Redis replication and failover: what can happen?

Redis supports deployment modes such as standalone, primary–replica replication, Sentinel, and Redis Cluster. **Never stamp an absolute CP/AP label onto every Redis setup**: behavior depends on architecture, client routing, failover rules, replica counts, and network state.

### 7.1. Asynchronous replication and losing ACKed writes

In standard Redis replication, data replicates **asynchronously** from primary to replicas. Example:

```text
t0  Primary writes K = V42, returns ACK to client.
t1  Replica still holds K = V41.
t2  Network between primary and replica breaks.
t3  Failover promotes the replica lacking V42 to new primary.
t4  Client reads K on new primary and may see V41.
```

This is a **possible failure scenario**, not a claim that every failover loses writes. If clients may read replicas before failover, they can also observe replication lag. Test the real architecture rather than inferring "instant sync" just because Redis has replicas.

### 7.2. What does `WAIT` help with, and what does it not?

Redis has `WAIT` so a client can wait for a number of replicas to confirm prior writes on **the same connection**, within a timeout.

```redis
# Illustrative example, not a transaction with the origin database:
SET product:SKU-42 "{\"revision\":42,\"priceVnd\":1690000}" EX 120
WAIT 1 200
```

`WAIT 1 200` waits up to ~200 ms for one replica to confirm replication progress for those writes; it returns **the number of confirming replicas**, which can be fewer than requested. Applications must **check the returned count** if relying on it in a contract.

However, `WAIT` **does not automatically turn Redis into a linearizable or crash-proof store across failovers**. Replication ACKs do not replace consensus commit protocols, are not origin database commits, and do not eliminate all data-loss cases during failures. Never treat a `WAIT` call as a guarantee against ever serving stale data.

### 7.3. Redis Cluster under partition

Redis Cluster partitions hash slots and runs failure detection/failover. When nodes or slots become unavailable, operations may error, time out, or be rejected depending on cluster state and configuration. That differs from "whenever the network drops, every replica freely accepts independent writes."

Specifically:

- Never assume a replica automatically accepts business writes while disconnected from its primary.
- Never assume all clients have the same path to the primary or observe failover at the exact same moment.
- If reading from replicas, understand returned data **can lag behind the primary**.
- Redis keys spanning multiple shards do not automatically join a cluster-wide atomic transaction.

When Redis is used as a **rebuildable cache**, many systems favor recovering via misses and reloading from the database rather than turning Redis into the source of truth. If Redis is the sole store of critical data, eviction/TTL/failover and durability guarantees must be treated as a separate engineering problem.

## 8. Caffeine L1 when Redis L2 is unreachable

A common topology:

```mermaid
flowchart LR
    U["Request"] --> L1["Caffeine L1"]
    L1 --> L2["Redis L2"]
    L2 --> DB["Database"]
    L1 -. "L2 network failure" .-> X["Stale fallback or authoritative read"]
```

When L2 disconnects, L1 can continue serving data **already in RAM**. That helps availability, but note key distinctions:

1. **L1 hit still within TTL:** insufficient to prove data is latest; invalidations may have been missed.
2. **L1 past TTL:** Caffeine may stop returning the entry as a valid hit; stale fallback requires storing the old copy and enforcing an explicit hard-stale limit rather than expecting `getIfPresent` to serve expired entries automatically.
3. **L1 miss:** if every request bypasses Redis straight to the database, you can trigger a cache stampede and take down the origin.
4. **App A and App B hold different L1s:** each process has local state; raising availability with L1 does not automatically provide cross-process consistency.

### 8.1. Soft TTL and hard stale limit

If business rules permit:

```text
softExpiry: time when data should be refreshed
hardStaleUntil: final cutoff allowed for serving stale cache

If now <= softExpiry:
    return entry if schema/version and permissions pass
If softExpiry < now <= hardStaleUntil:
    may return stale fallback on origin failure per contract
    and trigger background refresh within quota/deadline
If now > hardStaleUntil:
    MUST NOT return stale copy as valid data
```

This is an **application-designed policy**; not all Redis/Caffeine setups natively provide dual TTL cutoffs. If Caffeine/Redis already physically evicted the value at soft expiry, nothing remains to fall back to; pick physical retention and metadata appropriately.

**Never use expire-after-access to extend staleness indefinitely** if the business promises a hard stale limit. Absolute cutoffs must anchor to a meaningful timestamp (such as a verified version/`loadedAt`), not reset on every read.

## 9. Fail-open and fail-closed must be explicit in the API contract

A design might declare:

```text
Endpoint: GET /catalog/products/{sku}
  When Redis/DB errors, accept verified cached copy
  no older than 120 seconds.
  If none exists, return 503 rather than fabricated data.

Endpoint: POST /orders/confirm
  Never accept stale cache-only price/inventory.
  When authoritative source cannot be verified, return retryable error.
```

The 120-second limit is only an **example** requiring business approval. There is no universal default across all data types.

### A policy-explicit read function (pseudocode)

```text
read(K, context):
    local = L1.getStoredEnvelopeIfAvailable(K)

    if local != null and local.meetsVersionAndHardRules(context):
        if local.isFresh():
            return local.value

    try:
        shared = L2.get(K, within = requestRemainingBudget)
        if shared != null and shared.meetsRequiredRevision(context):
            promoteToL1IfVersionAllows(shared)
            return shared.value
    catch NetworkError:
        recordCacheConnectivityFailure()

    if canReadAuthoritativeSourceWithinBudget(context):
        source = readSourceWithDeadlineAndConcurrencyLimit(K)
        if source.meetsContract(context):
            publishOnlyIfVersionAndGenerationStillValid(source)
            return source.value

    if context.policy.allowsStale
       and local != null
       and local.withinApprovedHardStaleWindow()
       and local.meetsPermissionAndMinRevision(context):
        recordStaleFallback()
        return local.value

    return UNAVAILABLE_OR_CONSISTENCY_ERROR
```

This is pseudocode. Real implementations must handle origin errors, cancellations, authorization, timeouts, and late cache writes; there is no single `catch NetworkError` covering every client/driver. **Crucially:** if the request's `minRevision` exceeds L1's revision, the stale-fallback branch must also reject L1, even inside the hard-stale window.

If logic falls back to the origin on Redis errors, enforce **circuit breakers, semaphores, bounded queues, and rate limits** on the fallback path so requests do not stampede the database.

## 10. Preserving read-your-writes and monotonic reads across partitions

Suppose a customer just updated their shipping address to `revision 42`. The update API returns that version. Next, a read routes to App B, whose L1 holds `revision 41`.

If business rules require **read-your-writes**, read requests must carry or look up the minimum threshold:

```text
minRequiredRevision["shipping-address:user-7"] = 42

L1 revision 41     => INVALID
L2 revision 41     => INVALID
Origin revision 42 => VALID

If sufficiently fresh origin is unreachable:
  return an explicit error; never return revision 41 as success
```

**Versions must share a comparable scope.** If each record maintains its own revision, never compare an address revision with a product revision to decide which is newer. When a snapshot across multiple keys is required, use an origin-defined snapshot ID/commit position.

### Should version watermarks live in a partition-vulnerable cache?

If `lastSeenRevision` lives only in Redis, when Redis loses connectivity the app may **not know** which revision the user saw previously. Some designs carry watermarks in trusted tokens/request contexts or accessible session stores. Still:

- Never let clients self-assert versions as authorization grants.
- Never assume an auto-incrementing counter on one machine equals global system commit order.
- If session state itself is partitioned, read-your-writes promises may need to fail explicitly rather than pretend to hold.

## 11. Writing during partitions: cache is not the source of truth

In cache-aside, **the database is typically the authoritative source**. When writing data:

```text
1. Validate business rules and UPDATE database in a transaction.
2. COMMIT succeeds.
3. Emit cache invalidation / version increment.
4. Subsequent reads reload valid values.
```

If Redis is unreachable after step 2, the database already committed even though the cache wasn't cleared. Therefore, never:

- Claim "the database rolled back" just because post-commit cache invalidation failed.
- Write critical business state only into an isolated cache assuming it will merge cleanly once connectivity returns.
- Assume a timed-out `DEL` never executed; Redis may have processed it while the response was lost.

### 11.1. Outbox prevents missed invalidations

A pattern using a **transactional outbox**:

```mermaid
flowchart LR
    A["DB Transaction"] --> B["UPDATE K = revision 42"]
    A --> C["INSERT outbox: K, revision 42"]
    B --> D["COMMIT same transaction"]
    C --> D
    D --> E["Publisher sends events with retries"]
    E --> F["L2 and L1s apply invalidation/version"]
```

If the transaction rolls back, the outbox row rolls back too. If the DB commits and the event publisher loses network, the intent to update the cache **is persisted** for later processing. Consumers must be idempotent; revision-42 events arriving after revision-43 events **must never lower the watermark**.

Outbox solves **event-emission reliability**, not instant application across all replicas at commit time. Propagation lag and reads before events arrive must still be governed by contract.

### 11.2. What if the system intentionally allows offline writes?

Some applications deliberately let clients/edges write offline and reconcile later. That is a **dedicated data-synchronization model** needing version vectors, conflict-resolution rules, CRDTs, or business-specific logic—not something you get for free from Redis cache. For payments or inventory, never apply wall-clock last-write-wins assuming zero lost updates.

## 12. Preventing stale fills and overwrites after partitions heal

Failures can persist **right after** the network recovers: an old loader started before the partition can finish late and write stale data back into the cache.

```mermaid
sequenceDiagram
    participant A as Old loader A
    participant DB as Database
    participant W as Writer
    participant R as Redis L2
    A->>DB: SELECT K, receives V41
    Note over A: Network pause / slow task
    W->>DB: COMMIT V42
    W->>R: Invalidate and publish floorRevision=42
    Note over A: Network heals
    A->>R: Attempts PUT K=V41
    Note over R: Must reject version 41 when floor=42
```

**Cache misses, single-flight, locks, or individual retries do not stop this bug on their own.** You need version or generation checks at **cache write time**, with an appropriate atomic boundary.

### 12.1. Version fence

A design pattern:

```text
cacheEntry(K) = {value, dataRevision}
floorRevision(K) = minimum revision known valid

afterCommittedUpdate(K, newRevision):
    atomically:
        floorRevision(K) = max(floorRevision(K), newRevision)
        invalidate old entry if entry.revision < newRevision

loaderPublish(K, incoming):
    atomically:
        if incoming.revision >= floorRevision(K)
           and incoming.revision >= cachedRevision(K):
            cacheEntry(K) = incoming
        else:
            discard incoming
```

This is **pseudocode** and does not explain how to establish a trustworthy floor if events are partitioned. If `floorRevision` lives only in an isolated L1, it knows nothing of updates on the other side; while the origin is unreachable, local fences cannot provide global linearizability.

If a fence has a TTL and expires **before the old loader stops**, stale copies can return. If Redis evicts entries, protect fence lifetimes or keep a durable version source. When using multi-key scripts in Redis Cluster, keys must obey atomic hash-slot constraints.

### 12.2. Leases are insufficient without fencing

A TTL-based distributed lock can prevent pods from loading the same key concurrently, yet under network delays:

```text
t0  Owner A acquires 3-second lease.
t3  A's lease expires while A is paused/disconnected.
t4  Owner B acquires new lease, updates K to V42.
t5  A resumes, still holding V41 in memory.
```

If A is allowed to write without version/fencing checks, it can **overwrite B's result**. Random tokens verifying unlock ownership do not form a monotonically increasing order. When strong guarantees are required, use fencing tokens or data revisions checked at the write target to reject stale actors.

## 13. Spring Cache: choosing failure policies by provider and business rules

Spring Cache provides `@Cacheable`, `@CachePut`, `@CacheEvict`, and `CacheManager`. Annotations **do not automatically decide** CAP policy, max staleness, fail-open/fail-closed, or cache quorums.

Example:

```java
@Cacheable(cacheNames = "publicCatalog", key = "#sku")
public ProductDto getPublicProduct(String sku) {
    return repository.findBySku(sku);
}
```

If the backend is Redis and Redis fails, behavior depends on the provider and how the app configures **cache error handling**. Never assume annotations automatically fall back to the repository on every Redis error. Spring exposes `CacheErrorHandler` for certain cache operations, yet a handler that swallows all errors can send every request straight to the origin, creating a stampede.

### 13.1. A clear design boundary

You can separate:

- **Public data reader:** has a defined stale-fallback policy.
- **Mutation/permission checker:** uses authoritative sources and errors when unverifiable.
- **Cache service adapter:** knows which L1/L2 tiers apply, soft/hard TTLs, required versions, and which source resolves inconsistencies.

For read-your-writes via revision watermarks, you likely need a **dedicated wrapper/service** around the cache rather than `@Cacheable` alone, since annotations do not check revisions on every cache hit by default.

### 13.2. Caffeine L1 and Redis L2 in Spring

Spring Cache with a single `CacheManager` does not automatically implement a full two-tier algorithm. When combining two providers yourself, specify:

1. When to read L1, L2, and DB.
2. Ensuring Redis timeouts are not mistaken for normal cache misses.
3. When L1 stale may be returned and its maximum age.
4. Post-commit invalidations to every replica's L1 and L2.
5. How replicas catch up on generation/revision after reconnecting.
6. Whether origin fallbacks stay within load budgets if both tiers fail.

## 14. Do not let a cache outage become a database outage

When Redis L2 fails, an app can accidentally shift all misses onto the database. With 10,000 requests/s at a previously high hit rate, the data source may lack capacity to absorb that sudden miss load.

### Load calculation example

Suppose:

```text
API traffic:                  1,000 requests/second
Hit rate when cache healthy:  95%
Miss rate when Redis fails:   80% (hypothetical)
Each miss:                    1 DB query

Normal DB load:               1,000 x 5%  = 50 QPS
Incident DB load:             1,000 x 80% = 800 QPS
Increase:                     800 / 50 = 16x
```

These are **illustrative figures**, not Redis forecasts. In practice, some requests may coalesce via single-flight or stale fallback; other read paths may trigger multiple queries per miss.

### Combining origin protections

| Technique | What it protects | What it leaves unsolved |
| --- | --- | --- |
| **Single-flight** | Coalesces misses on the **same key** | Different keys still spawn separate loaders |
| **Semaphore/concurrency limit** | Bounds concurrently executing loaders | Does not cap ops/sec if loaders finish very fast |
| **Rate limiter** | Caps origin call rate | Does not cap concurrent loaders if origin turns very slow |
| **Bounded queues and deadlines** | Prevents unbounded waiting/RAM growth | Some requests must reject or fall back |
| **Circuit breaker** | Cuts calls to continuously failing origin/Redis | Needs bounded recovery probing |
| **Approved stale fallback** | Preserves partial read availability | Cannot serve data requiring real-time verification |
| **Retries with backoff + jitter** | Prevents immediate synchronized retries | Does not guarantee the origin recovers within deadline |

Specifically: if the application **caps loaders on the cache path** yet lets rejected requests **bypass the cache for unrestricted DB reads**, origin protection is completely defeated.

## 15. Partitions and timing contracts

During an incident, time is part of the trade-off:

- **Request deadline:** how long does the user wait before receiving a result or error?
- **L2 timeout:** how long to wait for Redis before falling back?
- **DB timeout:** how much remaining budget does the origin read path have?
- **Maximum stale age:** how old may verified data be at most?
- **Event propagation lag:** how long do L1/L2 take to catch up to an update?
- **Reconciliation deadline:** once networks heal, how soon must the system converge?

Example contract:

```text
publicCatalog:
  - target p99 latency: 250 ms
  - Redis failure: L1 allowed if age <= 120 s
  - past hard-stale limit: must not serve stale copy
  - background refresh: max 8 loaders/pod, with DB quota

checkout:
  - never confirm price/inventory from stale cache
  - authoritative source unreachable within deadline: return error
```

These are **business configuration examples**, not standard numbers. If Redis timeout is 200 ms while whole-endpoint p99 must be 250 ms, almost zero budget remains for database work and serialization; allocate deadlines coherently.

**Machine clocks are not perfectly synchronized.** When measuring cache age via timestamps across nodes, account for clock skew. Data revisions/generations should come from a consistent source; measuring elapsed intervals within one process should normally use monotonic clocks for deadlines.

## 16. Reconciliation when connectivity recovers

Another mistake is treating **network restored** as **cache consistent**. Right after reconnecting, you may still have:

- App B's L1 holding stale entries from before the partition.
- Missed invalidation events while App B was offline.
- A logically timed-out loader whose old query is still running and about to `PUT`.
- A Redis replica/failover holding a lower revision than before.
- Old namespaces/generations still occupying RAM.

### Reference recovery workflow

1. **Mark connectivity restored**, without immediately declaring data synchronized.
2. **Fetch current versions/generations** from a trusted source for required regions or keys.
3. **Reconcile** revision metadata in L1/L2; invalidate or refresh under-versioned entries.
4. **Replay/reconcile missing events** if using replay-capable outboxes/logs.
5. **Reject stale loaders** writing into new generations via versions/fences.
6. **Cap catch-up load** so all pods do not warm caches simultaneously when Redis returns.
7. **Confirm convergence** via version mismatches, age, and read checks across replicas before leaving degraded mode if required by contract.

If the origin lacks revisions or logs, reconciliation may rely on **clearing the region and reloading**. This lowers stale-data risk at the cost of a potential thundering herd, and still requires blocking late stale fills. Therefore, cleanups or rebuilds also need quotas and crisp cutover boundaries.

## 17. Observing the right trade-offs

Looking only at cache hit/miss ratios hides how often the system **serves stale values** or **rejects unverified requests**.

| Suggested metric | Why it is needed |
| --- | --- |
| `redis_connectivity_failures_total` | Are there Redis connection errors or timeouts? |
| `cache_l1_hit_total` / `cache_l2_hit_total` | Which tier serves data during partial network failures? |
| `cache_stale_fallback_total` | How many requests were served with permitted stale data? |
| `cache_stale_age_ms` | Does cache age at response time exceed thresholds? |
| `cache_consistency_reject_total` | How many requests were rejected to protect consistency contracts? |
| `cache_revision_regression_total` | Were any observed versions ever seen going backward? |
| `cache_invalidation_lag_ms` | Lag from origin commit until tiers receive invalidation |
| `cache_event_replay_backlog` | Are events still awaiting replay post-partition? |
| `redis_replication_lag` | Are replicas keeping up with primary within measurable bounds? |
| `cache_late_fill_rejected_total` | How many late loaders were blocked by fences? |
| `db_fallback_qps` and `db_connections_active` | Are fallbacks overloading the origin? |
| `api_latency_p95_p99` / `error_rate` | What impact do users actually experience? |
| `degraded_mode_duration_seconds` | How long did the system stay in degraded mode? |

These are **suggested metric names**; not all are exported out of the box by Redis/Caffeine/Spring Cache. Tag serving modes like `fresh_l1`, `fresh_l2`, `stale_fallback`, `source_verified`, `consistency_rejected`; avoid per-key or per-user-ID labels to prevent high cardinality.

### A dashboard can look "all green" while the system is wrong

For example, L1 hit rate climbing to 99% during a Redis outage may lower latency, yet if most responses come from stale entries missing invalidations, hit rate **does not measure correctness**. Track staleness, revision mismatches, and failed-verification rates side by side.

## 18. Testing network partitions and failovers

You cannot adequately test this with sequential cache hit/miss unit tests. Test **disconnections, delayed responses, and asymmetric recoveries**.

### 18.1. App B cannot reach Redis

```text
Setup:
  DB and Redis: revision 42
  App A L1: revision 42
  App B L1: revision 41
  Cut B -> Redis/events connection.

Assert:
  Stale-tolerant endpoints may return 41 only within approved bounds.
  Endpoints requiring minRevision 42 MUST NOT return 41.
  Past hard-stale deadline, B never extends staleness indefinitely.
```

### 18.2. Writer commits while invalidation event is lost

```text
W COMMITs revision 43 and writes outbox.
App B is offline, misses event 43.
App B reconnects after W completes.

Assert:
  B catches up on revision 43 state.
  Replayed events are handled idempotently.
  Stops serving 42 if contract requires >= 43.
```

### 18.3. Redis replica lag and failover

```text
Primary accepts write V43; replica temporarily holds V42.
Simulate disconnection or failover per active topology.

Assert:
  Clients know which read paths can return older copies.
  Contracts requiring revision >=43 do not silently return V42.
  Do not assume write ACK + WAIT created a DB+Redis transaction.
```

### 18.4. Old loader completes after network recovers

```text
F1 loads V41, paused before PUT.
W COMMITs V42, invalidates, and updates fence.
Network heals.
F2 loads and publishes V42.
F1 resumes and attempts PUT V41.

Assert:
  V41 does not overwrite V42 in L1/L2 within committed consistency scope.
  Late fill rejection is recorded.
```

### 18.5. No database stampede during Redis outage

```text
Set DB budget to max 40 concurrent loaders in test.
Break Redis and send 1,000 miss requests across many keys.

Assert:
  Actual loaders never exceed configured cap.
  Queues/timeouts/retries remain bounded.
  Under overload, excess requests fail/fall back per contract.
  No unrestricted origin bypass path exists.
```

### 18.6. Two regions and differing schemas

- Redis L2 uses namespace `schema-v2:g18`; an older pod still reads `schema-v1:g17`. Verify neither mis-decodes nor overwrites the other's values.
- Cut the event bus while Redis stays healthy: measure L1 staleness and propagation lag.
- Cut Redis while DB stays healthy: verify origin read policies and quotas.
- Cut both Redis and DB: verify APIs execute fail-open/fail-closed contracts accurately.
- Reconnect many pods simultaneously: verify catch-up/warm-up does not create a new QPS spike.

### 18.7. Consistency across a multi-key set

If the application needs a consistent snapshot for price, promotion, and tax, per-key revisions alone cannot prove the bundle came from a single state. Test requests reading mixed snapshots and require globally meaningful snapshot/versions from the origin or pre-built atomic bundles.

## 19. Common mistakes

| Misconception | Consequence | Fix |
| --- | --- | --- |
| "CAP means pick two of three properties forever." | Design ignores operation type and network state | Define trade-offs **during partitions** and by contract |
| "C in CAP means short TTL or ACID." | Confuses freshness, transactions, and linearizability | Define the exact consistency guarantee needed |
| "Redis has replicas so reads are always fresh." | Misses replication lag/failovers | Understand topology and read paths |
| "`WAIT` is a consensus commit." | Overstates durability/consistency guarantees | Check ACKs and limits of async replication |
| "Caffeine L1 hit means data is definitely right." | L1 may have missed invalidations | Enforce contract versions, TTLs, and max age |
| "On Redis failure, just read DB for everything." | Cache outage turns into DB outage | Single-flight, origin limits, circuit breakers, controlled fallback |
| "Allowed stale means keep forever." | Data ages beyond business limits | Non-extendable hard stale deadlines |
| "Event published means every pod got it." | Offline replicas keep old copies | Replay/outbox/catch-up and lag metrics |
| "Post-commit `DEL` prevents all staleness." | Old loaders can still `PUT` late | Version/generation fences at publish time |
| "Expired distributed lock means old owner died." | Old owner overwrites new value | Fencing/versions at write targets |
| "Network recovered means caches converged." | Mismatches linger post-reconnect | Reconcile, bounded clear/refresh, measure results |
| "High cache hit rate is good." | Masks serving wrong versions | Measure stale served, version regressions, and origin QPS |

## 20. Case studies and self-check questions

**Case A — Product catalog.** Redis is partitioned; App B has only a product description loaded 40 seconds ago. Business allows stale descriptions up to 120 seconds. Design a stale fallback for App B with a hard-stale deadline; past that limit, switch to errors or an eligible origin—never extending per hit.

**Case B — Permission revocation.** Access was just revoked in the database, yet App B is cut off from invalidation events. If stale permissions would authorize sensitive actions, L1 stale cannot be used as the decision source. Require an authoritative check path or reject within the safety contract.

**Case C — Redis failover.** Primary ACKed V43 before the replica caught up, then the replica was promoted. Reads may see V42. Understand real replication/failover behavior and never promise linearizable reads just because Redis is used.

**Case D — Post-partition recovery.** App A holds V41 from an old loader; App B and Redis already have V42. The network heals and A tries to `PUT V41`. Enforce version/fencing checks so values never regress.

### Questions

1. **CAP:** During a network partition, why can't a system guarantee every node immediately returns a linearizable result without exchanging necessary information?
2. **Freshness:** Is an L1 hit with an unexpired TTL enough to prove it holds the latest value?
3. **Availability:** Why isn't returning HTTP 200 with a stale checkout price necessarily a valid availability win?
4. **Redis:** Why doesn't a write ACK or `WAIT` let you promise every failover preserves writes?
5. **Read-your-writes:** A user received revision 42, yet L1 holds only 41 and the origin is unreachable. How should this behave if the contract requires revision at least 42?
6. **Events:** Redis was invalidated while an offline pod missed the event. What must happen after it reconnects?
7. **Origin load:** Why is bypassing Redis to read DB on every miss dangerous when L2 fails?
8. **Fencing:** An old loader recovers after a partition and tries to `PUT` version 41 when the latest value is 42. Are TTL or `DEL` alone sufficient?
9. **Scope:** Should you label "Redis is always AP" or "Redis is always CP" without stating topology, read paths, and failover rules?
10. **Staleness limits:** Distinguish `softExpiry` and `hardStaleUntil`. Why can resetting the hard deadline on every read violate the contract?

### Suggested answers

1. Without a communication channel, one side cannot know the latest commit or request order on the other side. Answering independently risks violating linearizability; waiting/rejecting sacrifices availability.
2. **No.** Invalidations may be lost, DB may have changed, or replicas may be lagging.
3. Because the output fails the operation's correctness rules; availability must be paired with the business contract.
4. Standard Redis replication is asynchronous; replication ACKs are not an absolute consensus commit protocol.
5. Do not return 41 as valid; try an eligible origin within deadline or fail per contract.
6. Catch up missed events or verify current generation/revisions, evict stale entries, and converge smoothly.
7. Concurrent misses can spike QPS and connections, cascading failures to the database. Enforce quotas, coalescing, backpressure, and appropriate fallbacks.
8. **No.** You need version/generation checks and publish conditions strong enough to block late writes.
9. **No.** Guarantees depend on configuration, read/write paths, partition boundaries, and application policies.
10. Soft expiry signals when to refresh; hard stale limit forbids serving old copies. Resetting the hard limit on hits can keep wrong data alive forever.

## 21. Pre-production checklist

- [ ] Every data region has an explicit **freshness and consistency contract**, not just a CP/AP label.
- [ ] Identified authoritative source, revision scope, and where generations/watermarks live.
- [ ] L1/L2 read paths enforce `minRevision`; never mistake hit rate for correctness.
- [ ] Redis outage policies **distinguish** network errors, cache misses, and origin not-found.
- [ ] Configured max staleness, request deadlines, and fail-closed paths for sensitive data.
- [ ] DB fallbacks use semaphores/rate limits/single-flight without bypassing origin budgets.
- [ ] Post-commit invalidations use retries/outboxes when event loss is unacceptable.
- [ ] Offline replicas can catch up on reconnect; out-of-order events never lower versions.
- [ ] Guard against stale fills when old loaders write late.
- [ ] Tested real Redis topology, replica reads, failovers, and failure behaviors.
- [ ] Measured staleness, read regressions, replication/event lag, and degraded durations.
- [ ] Tested network partitions, latency, failovers, and reconnects under controlled load.

**Conclusion:** In **DATA_CACHING**, distributed cache availability is not merely returning a value quickly. During network partitions, applications must know **which stale values can be served, which operations must verify at the origin, and when to reject**. CAP reveals the fundamental boundary; versions, fencing, hard-bounded TTLs, reliable invalidation, and origin load protection turn it into **a measurable, testable consistency/availability contract**, instead of hoping Redis, Caffeine, or Spring Cache resolve every conflict automatically.
