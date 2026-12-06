# Consistency When a Request Traverses Multiple Cache Versions

## 1. The Problem: One Request, Multiple Data Versions

In a **multilevel caching** system, a request can traverse the in-JVM local cache (**L1 Caffeine**), the shared distributed cache (**L2 Redis**), and then the database. With multiple replicas, the same user's next request may also land on a different JVM whose L1 still holds an older value.

Suppose a product was just updated from data revision `41` to `42`:

```text
Database (source of truth)     product:42 -> revision 42
Redis L2                       product:42 -> revision 42
App A / Caffeine L1            product:42 -> revision 41
App B / Caffeine L1            product:42 -> revision 42
```

If the first request is served by App B and sees `revision 42`, while the next request hits App A and receives `revision 41`, the user has experienced a **read regression**. If a single request calls multiple services or loads several page sections, it can even combine values from incompatible versions into one response.

The issue goes beyond TTL: App A's L1 may not have expired yet, Redis is newer, an invalidation event arrived late, or a slow loader wrote `revision 41` back after the new value was published.

This lesson belongs to the **Multilevel Caching** chapter of the **DATA_CACHING** module. Its goal is reducing latency and source load while controlling correctness, freshness, and capacity using Caffeine, Redis, and Spring Cache. The focus is the **consistency contract when a request traverses tiers, replicas, and cache generations whose versions are out of sync**.

After this lesson, you should be able to:

1. Distinguish **data** revision, **format/schema** version, and cache **generation/epoch**.
2. Describe accurately when L1 returns older data than L2, replica A returns older data than replica B, and multi-key results mix versions.
3. Design **version envelopes**, minimum revision thresholds, and precedence rules to prevent read regressions within the committed scope.
4. Identify stale fills, out-of-order events, and the limits of cache deletion, TTLs, and versioned keys.
5. Implement the concepts using Caffeine, Redis, and Spring Cache, then measure and test real consistency behavior.

## 2. Which Kinds of "Cache Version" Exist?

Before talking about versions, specify **version of what**. These three concepts frequently appear together yet **do not replace each other**.

| Type | Example | Meaning | Does Not Guarantee |
| --- | --- | --- | --- |
| **Data revision** | `product:42 revision=42` | Which update iteration of a specific record the authoritative source produced | Whether values with the same revision but different schemas can be decoded |
| **Schema/format version** | `product-view:v2` | Format contract and interpretation rules for the cached payload | That a v2 entry holds the latest business data |
| **Cache generation/epoch** | `product-view:g17` | Key/region generation allowed to be read after a cutover or invalidation | Whether the loader actually read the latest database version |

**Data revision** typically increments inside the same source write transaction per record or business aggregate. Seeing `revision=42` on two products does not imply they form a **database-wide snapshot at point 42** unless the system truly issues global commit positions.

**Schema version** stops older app builds from misdecoding data written by newer builds. For instance, `ProductViewV1` and `ProductViewV2` might change field names or pricing structures.

**Generation** typically advances when invalidating an entire region, publishing a new derived dataset, or switching namespaces. An entry can belong to `generation 17` and still hold stale source data if the loader read a lagging database replica. Conversely, incrementing `dataRevision` does not automatically advance generation across all instances.

### Example Cache Envelope

```json
{
  "schemaVersion": 2,
  "generation": 17,
  "dataRevision": 42,
  "loadedAt": "2026-12-05T09:00:00Z",
  "payload": {
    "sku": "SKU-42",
    "priceVnd": 1690000
  }
}
```

This structure is **illustrative**. Required fields depend on the system. `loadedAt` helps observe entry age, yet **timestamps from different host clocks should never be treated as a reliable data revision**. For update ordering, use versions issued by an authoritative source.

## 3. An L1 → L2 → Data Source Read Path

In a two-tier architecture:

```mermaid
flowchart LR
    U["User"] --> LB["Load balancer"]
    LB --> A["App A"]
    LB --> B["App B"]
    A --> L1A["L1 A: Caffeine"]
    B --> L1B["L1 B: Caffeine"]
    L1A --> R["L2: Redis"]
    L1B --> R
    R --> DB["Database / data source"]
    W["Writer"] --> DB
    W -. "Invalidation / revision event" .-> R
    W -. "Notify replicas" .-> A
    W -. "Notify replicas" .-> B
```

Standard read order:

1. **Valid L1 hit:** return fast without hitting Redis.
2. **L1 miss or version check failed:** query Redis L2.
3. **Valid L2 hit:** promote to L1 (if policy permits) and return.
4. **Neither tier satisfies requirements:** read the source, then publish appropriately.

The key word is **"valid"**: an entry that **has not expired** may still be too stale for a request that already saw a higher revision; an entry with the **right key** may belong to an old generation; a **successfully loaded** value may still be schema-incompatible.

### When Must You Proceed Past an L1 Hit?

Suppose a request carries `minRequiredRevision=42`:

| L1 | L2 | Proper Handling |
| --- | --- | --- |
| `revision 42` | No check needed | Use L1 if schema/generation match |
| `revision 41` | `revision 42` | Skip L1, fetch from L2 and optionally repair L1 |
| `revision 41` | `revision 41` | Do not serve from cache if minimum 42 promised; read suitable source |
| Missing | `revision 43` | Use 43 if schema/generation match and business rules allow |
| `revision 42` schema v1 | `revision 42` schema v2 | v2 app must never misdecode v1; read proper v2 region/namespace |
| `revision 42` generation 16 | `revision 42` generation 17 | If active generation is 17, never treat generation 16 as valid |

An L1 hit only means **an entry was found**, not that it satisfies the consistency contract.

## 4. Consistency Models to Distinguish

Not every service needs the same guarantee level.

| Contract | Expectation | Controls Typically Needed |
| --- | --- | --- |
| **Eventual consistency** | Tiers may temporarily diverge, eventually converging | TTLs, retried invalidation events, staleness monitoring |
| **Bounded staleness** | Data never older than a defined limit | Reliable timestamps/versions checked before returning |
| **Read-your-writes** | A user who just wrote version 42 never reads 41 within promised scope | Pass minimum version or read from sufficiently fresh source |
| **Monotonic reads** | Once a client saw 42, subsequent reads never regress to 41 | Session/request version watermarks enforced across tiers |
| **Snapshot / coherent multi-key read** | A set of values belongs to one logically consistent state | Snapshot IDs, global revisions, versioned bundles, or source transactions |
| **Strong / linearizable read** | Once an update completes, all later reads observe the strict order | Authoritative read/write protocols; cache-aside + TTL usually insufficient |

**Monotonic reads do not mean always reading the latest version.** If a client saw revision 42, returning 42 when the source already has 43 still satisfies **no regression**. When the business requires seeing revision 43 immediately after commit, a client-supplied watermark alone may not know about 43 yet.

**Read-your-writes** also requires scoping: same request, same user session, after a transaction, or across devices? If the server only stores `lastSeenRevision` in App A's RAM and the user routes to App B, that guarantee disappears.

## 5. Scenario 1: User Experiences Read Regression Across Replicas

```mermaid
sequenceDiagram
    participant U as User
    participant B as App B / L1 B
    participant A as App A / L1 A
    participant R as Redis L2
    U->>B: GET product:42
    B-->>U: revision 42
    Note over U: User observed revision 42
    U->>A: GET product:42 (next request)
    Note over A: L1 A holds revision 41
    A-->>U: revision 41 without version guard
    Note over U: Read regression!
    U->>A: GET with minRevision=42
    A->>R: L1=41, query L2
    R-->>A: revision 42
    A-->>U: revision 42
```

To preserve **monotonic reads** here, the client, gateway, or session layer can forward **`lastSeenRevision=42`** on the next request. App A must reject values below 42 at both L1 and L2.

Without passing version thresholds, App A only sees L1 holding revision 41; it has no way to know the user already received revision 42 from App B. Event propagation to update A's cache **reduces failure probability** yet does not guarantee immediate read-your-writes when events lag.

### Per-Key Watermarks—Do Not Mix Arbitrarily

If revisions increment **per product**, track:

```text
lastSeenRevision["product:SKU-42"] = 42
lastSeenRevision["product:SKU-99"] = 7
```

Never take `max(42, 7)` as one global threshold across all products. A global watermark only works if the source explicitly defines a **global commit position** or snapshot order.

Across chained requests, watermarks can travel in a controlled session token, request context, or shared session store—accounting for token size, sensitivity, tampering prevention, and bounded key tracking.

## 6. Scenario 2: One Request Reads Multiple Keys at Different Versions

Suppose a checkout page needs:

- Product price `price:SKU-42`.
- Promotion `promotion:CAMPAIGN-7`.
- Tax rate `tax:VN`.

A single request might read price from stale L1, promotion from fresh Redis, and tax from the database. Even if **each value individually holds its highest `dataRevision`**, there is no guarantee they **belong to one coherent business snapshot**.

Example:

```text
Business Snapshot S100:
  price = 1,590,000
  discount = 10%
  taxRule = A

Business Snapshot S101:
  price = 1,690,000
  discount = 15%
  taxRule = B

One request mixes:
  price from S100
  discount from S101
  taxRule from S100

=> Cannot claim the combined output matches any published snapshot.
```

### Per-Key Versions Do Not Create a Global Snapshot

Two keys at `revision 42` and `revision 17` do not automatically describe the same point in time. For **coherent multi-key reads**, choose one of:

1. Build a **single composite value** computed/committed coherently for the business, caching the bundle under one shared revision.
2. Use a **region-wide snapshot ID / generation**: tag every component with a completed snapshot and publish the new generation only once all components are ready.
3. Read the source in an appropriate transaction/snapshot when consistency rules are too strict to assemble safely from caches.
4. For critical transactions, use caches only for display/hints, then **re-verify against the authoritative source** before committing.

**Never stamp matching version numbers onto separate keys and assume atomic snapshot consistency.** Snapshot coherence must originate in the data publication pipeline.

## 7. Scenario 3: Rolling Deployment Leaves Two Schema Versions Active

During a rolling deploy, App A may still run the old build (*reader v1*) while App B runs the new build (*reader v2*). Sharing one Redis key like `productDetails::SKU-42` lets one build write payloads incompatible with the other's deserializer.

| App v1 | App v2 | Risk When Sharing Namespace |
| --- | --- | --- |
| Expects `price` field | Writes `priceVnd` field | v1 fails decoding or sees missing fields |
| Integer price | Structured currency object | Type mismatch / unit corruption |
| Computed under old rules | Computed under new rules | Decodes cleanly yet means the wrong thing |

A straightforward fix is **versioned namespaces**:

```text
productDetails:schema-v1:SKU-42
productDetails:schema-v2:SKU-42
```

Then:

- App v1 reads/writes only `schema-v1`.
- App v2 reads/writes only `schema-v2`.
- TTLs and cleanup expire v1 entries once old consumers drain.
- For backward-compatible schema changes, more memory-efficient migrations are possible; verify via serializer contracts and real tests.

**Schema version is not data revision.** App v2 freshly loading a `schema-v2` object can still get `dataRevision 41` if it read a lagging read replica behind 42.

### Reference Rolling Deployment Workflow

1. **Prepare the new format** and compatible serializer/deserializer.
2. **Partition namespaces** when formats are incompatible; stop v1 from overwriting v2.
3. **Canary the new build** reading/writing its namespace, confirming source and invalidation event scope.
4. **Roll out in waves**, monitoring misses, Redis CPU, DB QPS, and deserialization errors.
5. **Confirm zero v1 readers remain** before cleaning up old keys/schemas.
6. **Clean up safely** via TTL, batched cleanup, or namespace drop—never run `FLUSHALL` just for one schema bump.

When rolling back from v2 to v1, the v1 namespace must remain compatible or reload cleanly. Never assume v2-written entries are readable by v1.

## 8. Generations: Switching an Entire Region Without Immediate Key Deletes

When changing derived computation rules across an entire cache region, you can switch **generation**:

```text
activeGeneration("productViews") = g17

Existing keys:
  productViews:g17:SKU-42
  productViews:g17:SKU-99

After preparing/marking the new dataset:
activeGeneration("productViews") = g18

Readers use:
  productViews:g18:SKU-42
  productViews:g18:SKU-99
```

Advantage: requests aware of `g18` never read `g17` entries even while g17 keys still exist, avoiding deleting millions of keys at once.

Important caveats apply:

- **The source of `activeGeneration` must converge fast enough and be reliable** for your SLA. App A holding g17 in RAM while App B uses g18 still diverges.
- If a client observed g18 and requires monotonic reads, later reads must not drop back to g17 by hitting a stale replica.
- **A new generation does not guarantee fresh loaders.** An app may query `g18` while loading stale records from a lagging DB read replica.
- **Memory rises while two generations coexist.** Ensure TTLs or cleanup clear g17.
- Retrying clear/invalidate calls must not blindly bump generations again and wipe freshly populated valid entries. Use explicit change IDs / idempotency.

### Schema Version and Generation May Both Be Needed

```text
productView:schema-v2:g18:SKU-42
                  ^     ^
                  |     +-- data/cache generation
                  +-------- format contract
```

A **schema migration** increments `schema-v3`, whereas a **pricing rule update** increments `g19` while staying on `schema-v2`. Separating axes avoids bumping every version identifier on every change.

## 9. Read Algorithm with Minimum Version Requirements

Suppose each cached entry is a `CacheEnvelope` carrying `schemaVersion`, `generation`, and `dataRevision`. The request carries a known **minimum revision** and active generation:

```text
readProduct(K, requiredSchema, requiredGeneration, minRevision):
    candidate = L1.get(K, requiredSchema, requiredGeneration)
    if candidate exists
       and candidate.schema == requiredSchema
       and candidate.generation == requiredGeneration
       and candidate.revision >= minRevision:
        return candidate.value

    candidate = L2.get(K, requiredSchema, requiredGeneration)
    if candidate exists and candidate meets same requirements:
        updateL1IfNotDowngradingVersion(candidate)
        return candidate.value

    loaded = source.readVersioned(K, minRevision)
    if loaded cannot satisfy minRevision:
        return RETRY_WITH_BUDGET_OR_CONSISTENCY_ERROR

    if generationStillCurrentAndDataVersionAllowed(loaded):
        publishToL2AndL1WithCorrectFencing(loaded)
    else:
        discardCacheFillOrRetry()

    return onlyIfResponseContractSatisfied(loaded)
```

This is **architectural pseudocode**. Not every database supports `readVersioned(K, minRevision)` natively: you may need primary reads, replica catch-up waits within deadlines, or consistency errors. If the source lacks trustworthy versions, the app cannot manufacture monotonic guarantees just by comparing two cache timestamps.

**Never check versions at L1 only.** When L1 misses the bar and L2 is also below `minRevision`, returning L2 violates the contract. Conversely, hitting Redis on every L1 hit is unnecessary if the app accepts bounded consistency via local watermarks and TTL/events—trading latency for freshness.

### A Simple Guard for Request-Scoped Context

```text
requiredRevision[K] = max(
    revisionAlreadyObservedForKInThisRequest,
    sessionMinRevisionForK,
    revisionGuaranteedBySuccessfulWriteForK
)

When reading a value with revision R:
    if R < requiredRevision[K]:
        do not accept as valid cache hit
    else:
        requiredRevision[K] = max(requiredRevision[K], R)
```

When a request fans out across services, forward thresholds in a dedicated metadata/tracing context with size limits and validation. Never treat client-supplied revision headers as **authorization to bypass access checks**; versions express data ordering, not read permissions.

## 10. Race: Old Loader Refills Cache After Invalidation

Suppose L1 and L2 start empty while the database holds revision 41. A slow loader fetches `V41` while a writer commits `V42`:

```mermaid
sequenceDiagram
    participant R as Reader / Loader
    participant L1 as L1 Caffeine
    participant L2 as L2 Redis
    participant DB as Database
    participant W as Writer
    R->>L1: GET K
    L1-->>R: MISS
    R->>L2: GET K
    L2-->>R: MISS
    R->>DB: SELECT K
    DB-->>R: V41
    Note over R: Pause before publish
    W->>DB: UPDATE V42, COMMIT
    W->>L2: INVALIDATE K
    W->>L1: EVENT INVALIDATE K
    R->>L2: Late SET K = V41
    R->>L1: Late PUT K = V41
    Note over L1,L2: Stale value reappears
```

This is a **stale fill**. Invalidation succeeded, yet could not stop the previously fetched `V41` from landing in caches **after** invalidation.

### Three Complementary Defenses

1. **Post-commit:** emit invalidation only after source updates commit; avoid pre-commit deletes letting readers reload old data.
2. **Reliable event delivery:** events can drop or lag; an outbox or replayable channel preserves invalidation intent.
3. **Write fencing (*fencing*):** check version/generation at the **PUT boundary**, blocking stale loaders from overwriting newer values or writing into retired generations.

None of these alone solves all three issues. An outbox does not stop slow loaders. Bumping generation post-commit without reaching App A lets App A keep serving g17. TTLs bound age, yet stale repopulation starts a fresh TTL.

## 11. Caffeine L1: Storing Versions Alongside Values

In Java, wrap cached values in a metadata record:

```java
record VersionedValue<V>(
    V value,
    long dataRevision,
    int schemaVersion,
    long generation
) {}
```

A JVM Caffeine cache region:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, VersionedValue<ProductDto>> local =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(3))
        .recordStats()
        .build();

String key = "SKU-42";
VersionedValue<ProductDto> stored = local.getIfPresent(key);

long requiredRevision = 42L;
int requiredSchema = 2;
long requiredGeneration = 18L;

boolean usable = stored != null
    && stored.dataRevision() >= requiredRevision
    && stored.schemaVersion() == requiredSchema
    && stored.generation() == requiredGeneration;

if (!usable) {
    // Skip L1; fall through to L2 or source under the same version contract.
}
```

This is an **entry-check example**, assuming `ProductDto` and the rest of the read path exist in the application. It **does not by itself synchronize multiple replicas** or block a stale reload arriving late.

### Preventing Regressive Overwrites Inside the Same L1

Caffeine supports atomic map operations to curb *version regression*:

```java
// Hypothetical method returning loaded and schema/version-checked data.
VersionedValue<ProductDto> incoming = loadAndValidateProduct(key);

local.asMap().compute(key, (k, existing) -> {
    // Assumes cache region is already scoped by schema.
    if (existing != null) {
        if (existing.generation() > incoming.generation()) {
            return existing;  // Never downgrade known cache generation.
        }
        if (existing.generation() == incoming.generation()
            && existing.dataRevision() > incoming.dataRevision()) {
            return existing;  // Never downgrade revision within same generation.
        }
    }
    return incoming;
});
```

**This guarantee covers only the L1 map when comparing against an existing entry.** It does not check Redis, the database, or a **fence surviving after deletion**. If invalidation cleared the slot, `existing == null` and a stale loader can still `PUT` stale data. Blocking *stale fills* requires storing and checking a persistent generation/watermark synchronized with invalidation.

Across multiple JVMs, `compute` on App A does **not** coordinate with `compute` on App B. Use propagation or a shared version authority for stronger guarantees.

## 12. Redis L2: Versioned Keys and Conditional Updates

Redis usually hosts the shared L2 cache. A clean key format:

```text
productView:s2:g18:SKU-42
productView:s2:g18:SKU-99
```

Values can be stored as JSON with revisions or as Redis hashes:

```redis
HSET productView:s2:g18:SKU-42 revision 42 data "{\"sku\":\"SKU-42\",\"priceVnd\":1690000}"
PEXPIRE productView:s2:g18:SKU-42 300000

HGETALL productView:s2:g18:SKU-42
```

Calling `HSET` and `PEXPIRE` separately here is **not an atomic version-guarded publish**. Production needs TTL, payload, and version checks bundled atomically whenever interleavings could break correctness.

### Conceptual Lua Compare-and-Put

For keys in the **same Redis hash slot** under Redis Cluster (e.g., via SKU hash tags):

```text
KEYS[1] = "entry:product:{SKU-42}"
KEYS[2] = "floor:product:{SKU-42}"
ARGV[1] = incomingRevision
ARGV[2] = payload
ARGV[3] = positiveTtlMs
```

An illustrative script writes only if the incoming revision meets or exceeds both the published watermark and any existing entry revision:

```lua
local incoming = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])
if not incoming or not ttl or ttl <= 0 then
    return redis.error_reply("invalid revision or TTL")
end

local floor = tonumber(redis.call("GET", KEYS[2]) or "0")
local current = tonumber(redis.call("HGET", KEYS[1], "revision") or "0")

if incoming < floor or incoming < current then
    return 0  -- reject lower version
end

redis.call("HSET", KEYS[1], "revision", ARGV[1], "data", ARGV[2])
redis.call("PEXPIRE", KEYS[1], ttl)
return 1
```

The crux is checking and writing **atomically inside Redis**. However, **this is not a complete system**:

- `floor:product:{SKU-42}` must stay synced with invalidations and live long enough to outlast any slow loaders.
- If the watermark is deleted, expires, or gets evicted, the script defaults `floor=0` and accepts stale data. Never enable `allkeys-*` policies that can evict critical fences while expecting strong guarantees.
- If `entry` holds a non-hash type, `HGET` fails; namespaces and migrations must keep types consistent.
- Revisions need well-defined ranges and ordering. Lua `tonumber` has integer precision limits; huge source versions need different comparison logic.
- Scripts do **not form an atomic transaction with the source database**. They only guard keys within that Redis operation.
- In Redis Cluster, multi-key scripts must obey same-slot constraints. Hash tags co-locate related keys, yet careless tagging causes shard skew.

### Advancing the Fence During Invalidation

A logical workflow:

```text
After database COMMITs revision 43:
  atomically in the relevant Redis scope:
      floor[K] = max(floor[K], 43)
      invalidate entry[K] if entry.revision < 43

Slow loader with incomingRevision=42:
  compare-and-put sees floor=43 => rejected.
```

Never `DEL entry` and simultaneously delete `floor`: once the cache is empty, a slow loader can put version 42 right back. If event 42 arrives after event 43, consumers must never lower `floor` from 43 to 42.

## 13. Spring Cache: Annotations Do Not Automatically Create Version Contracts

Spring Cache is an abstraction built around `CacheManager`, `@Cacheable`, `@CacheEvict`, and `@CachePut`. It **does not natively understand** data revisions, session watermarks, or business snapshots.

Example partitioning namespaces by **schema/generation**:

```java
@Cacheable(
    cacheNames = "productViewSchemaV2",
    key = "#generation + ':' + #sku"
)
public ProductViewV2 getProductView(String sku, long generation) {
    return repository.loadProductViewV2(sku);
}
```

If callers pass `generation=18` and the cache holds `g18:SKU-42`, reads avoid g17 entries. Still, this only illustrates **generation partitioning**, **not `dataRevision` checking**. If the loader hits a lagging source, `g18` still stores stale data.

Implementation notes:

1. If `@Cacheable` loads from a lagging read replica, cached results are stale despite the new generation key.
2. `@CacheEvict` clears keys/regions in the targeted provider, not both Caffeine L1 across all JVMs and Redis L2 unless explicitly wired.
3. `@Cacheable(sync = true)` mainly coalesces loads for the same key where supported; it does not enforce data-revision consistency across tiers.
4. Enforcing `minRequiredRevision` on cache hits typically requires a **cache wrapper service** managing envelopes and read logic rather than a single annotation.
5. Self-invocation (`this.getProductView(...)`) inside the same bean bypasses standard Spring proxies, breaking caching/invalidation expectations.
6. `@Transactional` and cache annotations do not form an atomic transaction across the database, Redis, and Caffeine.

In an **L1 Caffeine + L2 Redis** setup, a standard `CacheManager` does not automatically express the entire multilevel algorithm. Verify which adapter/wrapper touches which tier, hit/miss routing, and invalidation propagation.

## 14. Cross-Tier Invalidation and Event Ordering

An update flow:

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant E as Event / Outbox
    participant R as Redis L2
    participant A as App A L1
    participant B as App B L1
    W->>DB: UPDATE K, COMMIT revision 43
    W->>E: Publish event K revision 43
    E->>R: Raise watermark, invalidate K
    E->>A: Invalidate K / raise known revision
    Note over B: B disconnected, event delayed
    B-->>B: L1 still holds revision 42
    E-->>B: On reconnect: catch up revision 43
```

**Propagation lag can occur.** If App B is offline when the event fires, it can keep revision 42. Design decisions needed:

- **Are events persisted and replayable?** Pub/Sub channels delivering only to active listeners may fail catch-up needs.
- **Do events carry versions and IDs for idempotency?** Receiving 43 then 42 must never regress counters back to 42.
- **On reconnect/restart, where does an instance read active state?** Never assume all historical events were received.
- **In what order are L1 and L2 cleared?** For strong consistency, sequential deletes without fencing still leave gaps.
- **Which database serves cache loads?** A DB replica may lag behind revision 43, reloading 42 post-invalidation unless checked.

### Redis Pub/Sub vs. Durable Channels

Redis Pub/Sub works well for fast invalidation hints between live instances, yet should never be treated as a **durable replay log** for disconnected nodes. For crash/disconnect recovery, use durable mechanisms (e.g., an event log/outbox or checking active generation from a shared source on reconnect).

**Never equate** "event was sent" with "every instance applied the event." Convergence guarantees need metrics and handling for lagging or failed consumers.

## 15. TTL and Eviction Do Not Replace Version Guards

Common flawed assumptions:

| Assumption | Why It Is Insufficient |
| --- | --- |
| "Making L1 TTL shorter than L2 guarantees consistency." | L1 still serves stale data within its TTL; L2 can also lag behind the DB. |
| "When L1 expires, it reads fresh data." | L2 may still be stale or a DB read replica may lag. |
| "L2 evicted the old copy so L1 is clean." | L1 stores entries independently; Redis eviction never notifies Caffeine automatically. |
| "An unexpired entry is valid." | TTL does not prove the revision meets `minRevision` or the right generation. |
| "Flushing all caches makes everything fresh." | Slow loaders can put late; nodes/tiers apply clears at different times. |

Under eventual consistency, relatively short TTLs bound staleness under normal operation. Yet if stale data gets rewritten after invalidation, the new TTL restarts the stale window. With `expireAfterAccess`, reads keep extending lifetime.

When strict freshness is required, **version watermarks and source control** matter far more than tweaking TTLs.

### Eviction and Old Generations

Switching to a new namespace makes old entries unreachable, **not immediately freed**. Rolling deployments may hold two schemas/generations concurrently. Size cache capacity for the overlap; under Redis `maxmemory` pressure, poorly configured policies can evict active entries or critical fencing metadata.

## 16. Designing a Testable Consistency Contract

An explicit contract should answer:

| Contract Clause | Question to Answer |
| --- | --- |
| **Target** | Single product key, a data region, or a multi-key bundle? |
| **Scope** | Within one request, one session, all pods in one region, or multi-region? |
| **Version** | Per-key revision, schema version, generation, or global snapshot ID? |
| **Visibility point** | After DB commit, after event application, or after quorum/cutover? |
| **Read path** | If L1 misses `minRevision`, read L2/primary, retry, or fail? |
| **Write/fill path** | Are slow loaders blocked from PUTting after invalidation or regressing versions? |
| **Network faults** | When Redis/event bus fails, fail-open or fail-closed per domain? |
| **Max staleness** | Is eventual consistency acceptable, and what exact time limit applies? |
| **Versioned deploys** | Do app v1/v2 schemas use isolated namespaces? How do rollbacks work? |
| **Observability** | Can you measure read regressions, stale fills, event lag, and version mismatches? |

If the business does not require strong consistency, choose **eventual consistency with TTLs and post-commit invalidation**—just state the accepted staleness window explicitly instead of claiming "always instantly accurate."

### Example Read-Your-Writes Contract

```text
After POST /product/SKU-42 finishes and returns dataRevision=43:
  subsequent GETs in the same session for SKU-42
  must return revision >= 43 or a retriable consistency error;
  never return revision 42 as a valid hit.

If both L1 and L2 hold revision 42:
  read primary or a source guaranteed >= 43 within deadline.

If no source can satisfy >= 43:
  never substitute revision 42 and pretend success.
```

This is an **example contract**; not every app needs read-your-writes. What matters is making the design **explicitly expressible and verifiable**.

## 17. Measuring Multi-Version Consistency

Beyond hits/misses and latency, measure version health:

| Suggested Metric | Meaning |
| --- | --- |
| `cache_l1_hit_total` / `cache_l2_hit_total` | Which tier actually served the data? |
| `cache_revision_rejected_total` | Hits rejected for falling below `minRevision` |
| `cache_schema_mismatch_total` | Format-incompatible entries encountered |
| `cache_generation_mismatch_total` | Lookups hitting obsolete generations |
| `cache_read_regression_total` | Clients/requests observing version regressions |
| `cache_l1_l2_revision_gap` | Controlled sampling of revision skew across tiers |
| `cache_stale_fill_blocked_total` | Late loaders blocked from publishing |
| `cache_invalidation_propagation_lag_ms` | Time for events to apply across replicas |
| `cache_unknown_revision_total` | Entries lacking trustworthy revisions |
| `cache_namespace_memory_bytes` | Resource footprint of old schemas/generations |
| `db_source_qps` / `api_latency_p95_p99` | Does improved correctness raise source load or latency? |

These names are **suggestions**, not default metrics exported by Redis, Caffeine, or Spring Cache. Never attach individual cache keys or user IDs as high-cardinality labels; group by cache region, app version, tier, and outcome.

### High Hit Rates Can Still Return Wrong Data

Hypothetical example:

```text
App A L1 hit rate = 96%
App B L1 hit rate = 94%
Redis L2 hit rate = 90%

Yet 5% of requests switching between A and B observe version regressions after updates.
```

A high hit rate **does not** prove consistency. Measure **which versions are served**, not only how many DB queries were avoided.

## 18. Must-Have Test Scenarios

### 18.1. Switching Replicas Must Not Regress Reads

```text
L1 A: K revision 41
L1 B: K revision 42
L2:   K revision 42

Request 1 hits B: returns revision 42, records session watermark 42.
Request 2 in same session hits A: minRevision=42.

Assert:
  App A does not return revision 41;
  App A retrieves revision 42 from L2 or source;
  response never regresses version.
```

### 18.2. L1 Newer Than L2

```text
L1 A: K revision 43
L2:   K revision 42
Request minRevision=43.

Assert:
  Valid L1 can serve revision 43;
  L2 warm/repair jobs never overwrite L1 with version 42;
  if L1 evicts, subsequent reads do not serve 42
  while session still requires >= 43.
```

### 18.3. Rolling Deploy Schema v1/v2

```text
App A runs schema v1, App B runs schema v2.
Both share Redis using distinct namespaces.

Assert:
  App B never misdecodes v1 keys/schemas;
  App A never overwrites v2 entries;
  rolling App B back to v1 has valid reads or reloads cleanly;
  v1 cleanup runs only after zero v1 consumers remain.
```

### 18.4. Old Loader Completes After Invalidation

```text
R loads V41 from DB, pauses before PUT.
W COMMITs V42, advances fence/generation and invalidates.
R resumes and attempts to PUT V41.

Assert:
  L1/L2 never let V41 become valid in the new generation;
  R's response honors the published freshness contract.
```

### 18.5. Out-of-Order Events, Disconnects, and Restarts

```text
App A receives invalidation revision 43 before event revision 42.
App B is disconnected when event 43 fires.
App B reconnects or restarts.

Assert:
  A never lowers watermark back to 42;
  B catches up or checks active generation;
  if version cannot be verified, B refuses stale data
  on paths promising strong consistency.
```

### 18.6. Multi-Key Read Requiring a Shared Snapshot

```text
Checkout bundle includes price, promotion, and tax.
Publish snapshot S101 holding all three.
Request accidentally reads price from S100 and promotion from S101.

Assert:
  When contract requires snapshot S101, mixed bundle is rejected;
  re-read at S101 or from a snapshot-consistent source.
```

### 18.7. TTL and Capacity

- Use a fake clock: L1 expires before L2 while L2 remains stale; requests with watermarks must reject L2.
- Run multiple schemas/generations concurrently: verify Redis memory and eviction policies never drop fencing metadata.
- Inject read replica lag: loaders must handle sources returning revisions below `minRevision`.
- Inject Redis timeouts: verify fail-open/fail-closed behavior per consistency contract.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Mixing up data revision, schema, and generation | Comparing unrelated numbers | Define metadata with clear names and scopes |
| Returning L1 hits immediately without checking thresholds | Users read backward when switching replicas | Pass/check session or request watermarks when needed |
| Repairing newer L1 from stale L2 | Overwriting fresh data with stale data | Only publish versions at or above known thresholds |
| Treating per-key versions as a global snapshot | Mixing inconsistent prices/taxes/promos | Use snapshot IDs or coherent business bundles |
| Sharing Redis keys across incompatible schemas | Deserialization failures or corrupted semantics | Namespace by schema/serializer |
| Bumping generation while letting replicas stay stale | Serving old data under new generation keys | Shared generation source + propagation/catch-up |
| Only calling `DEL` post-commit | Slow loaders still `PUT` stale entries | Fence/version checks at publish time |
| Blindly trusting Pub/Sub broadcasts | Offline nodes miss invalidations | Logs/outbox/catch-up or reconnect generation checks |
| Only making L1 TTL shorter than L2 | L2 can still serve stale data | Base freshness on proper versions/sources |
| Tracking only hit rates | Read regressions go unseen | Measure mismatches and rejected revisions |
| Dropping old generations mid-rolling-deploy | Old apps miss or read errors | Controlled cutover and conditional cleanup |

## 20. Self-Check

**Q1.** App A's L1 holds `revision 41`, L2 holds `revision 42`. A request with `minRevision 42` reaches App A. May the app return L1 immediately since its TTL has not expired?

**Q2.** A user saw `revision 42` on App B and routes next to App A whose L1 has `revision 41`. What must be passed to ensure session-level monotonic reads?

**Q3.** Two distinct product keys both carry `dataRevision=42`. Does that prove they came from one global database transaction snapshot? Why?

**Q4.** App v1 and App v2 write schema-incompatible payloads to the same Redis key. How do you mitigate this during rolling deploys?

**Q5.** Writer commits revision 43 and invalidates Redis, yet an old loader read revision 42 earlier and `PUT`s afterward. Why isn't deletion enough? What check belongs at `PUT` time?

**Q6.** Redis uses `schema-v2:g18`, yet a loader reads a lagging replica and gets `dataRevision 41` while primary is at 42. Does the new generation guarantee accurate data?

**Q7.** If a request mixes three values from snapshots S100 and S101, does having the highest individual revision for each value guarantee set coherence?

**Q8.** App A receives invalidation revision 43, then late event revision 42 due to network delay. How should the watermark update?

**Suggested Answers:**

1. **No.** L1 fails `minRevision`; query L2/suitable source or return a consistency error per contract.
2. Carry or store a **minimum `lastSeenRevision` of 42** for that exact key and block tiers from returning lower revisions.
3. **No.** Per-key revisions do not imply a global snapshot; use a global snapshot marker if required.
4. Partition **namespaces by schema version**, test compatibility, and plan cutover/rollback cleanly.
5. Loaders can refill stale copies after `DEL`; enforce **fence/version/generation** atomically alongside cache publication.
6. **No.** Generation defines a valid keyspace, not whether the read source has caught up to the latest revision.
7. **No.** Use a coherent bundle/snapshot ID or read from a snapshot-consistent source.
8. **Never downgrade to 42.** Keep the highest published watermark and handle older events idempotently.

**Conclusion:** In **DATA_CACHING**, a request spanning multiple tiers or replicas cannot rely on "cache hit" alone to validate correctness. Clearly separate data revisions, schemas, and generations; enforce minimum thresholds when monotonic or read-your-writes guarantees apply; protect late publishes; and recognize when multi-key reads demand a shared snapshot. Only then can caches cut latency and source load while controlling freshness, correctness, and capacity across asynchronous tiers.
