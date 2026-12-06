# Designing Compatibility When Changing Cache Value Structures

Caches typically store copies of data or computed results reproducible from an authoritative source. However, **a cached value is still a data contract** between writers and readers. When an application renames fields, changes data types, alters JSON structure, or shifts how a number is interpreted, instances running an older version may no longer decode data written by newer instances. During *rolling deployments*, both versions usually coexist, making this risk especially common.

This lesson belongs to the **Keys and Values** chapter of the **DATA_CACHING** module. We will cover classifying compatible changes, versioning keys and values, designing safe read paths, rolling out, and rolling back with **Caffeine, Redis, and Spring Cache**. The module's goal remains cutting latency and source load while preserving **correctness, freshness, and capacity**. TTL, eviction, invalidation, and stampede prevention must all be accounted for during format transitions.

## 1. Core Problem: One Key, Two Data Interpretations

Suppose v1 of an e-commerce app caches product prices:

```json
{
  "productId": "p-42",
  "name": "Balo",
  "priceVnd": 250000
}
```

The next release adds multi-currency support, turns price into an object, and adds a purchasability flag:

```json
{
  "productId": "p-42",
  "name": "Balo",
  "price": {
    "amountMinor": 250000,
    "currency": "VND"
  },
  "purchasable": true
}
```

If both releases share key `product:p-42`, failure unfolds like this:

```mermaid
sequenceDiagram
    participant O as App v1
    participant N as App v2
    participant C as Redis cache
    N->>C: SET product:p-42 (JSON v2)
    O->>C: GET product:p-42
    C-->>O: JSON v2
    Note over O: Lacks priceVnd; may fail decoding or use wrong default price
```

A format change can cause **deserialization errors**, unexpected `null`s, or worse: the program keeps running while **misreading business meaning**. For instance, if `250000` once meant Vietnamese dong and in a new format an `amount` field means minor units of another currency, arithmetic still succeeds while displayed amounts are wrong.

**First principle:** when multiple app versions coexist, never let older readers accidentally receive a format they do not understand. Whenever bidirectional compatibility cannot be guaranteed, **separate namespaces/cache names/keys by value structure version** or use a clearly designed and tested multi-version protocol.

## 2. Three Types of Changes to Evaluate Separately

Not every change to a cached value is a schema change. Separate three concepts:

| Change Type | Example | How to Handle |
| --- | --- | --- |
| **Structural change (schema/representation)** | `priceVnd` becomes `price.amountMinor` and `price.currency` | Evaluate reader compatibility, serializer, cache name/key, and data migration |
| **Business content change** | Product price changes from 250,000đ to 240,000đ | Invalidate, update, or expire via TTL; no need to bump schema version |
| **Key construction or scope change** | From `productId` to `tenantId + productId + locale` | Change key contract, keep lookup and invalidation aligned; prevent data mixing |

For example, `productView:v2:t:tenant-A:id:p-42` carries two independent facts: `v2` describes **how the value is represented**, while `tenant-A:id:p-42` describes **the scope of the cached object**. When a product's price changes, do not bump `v2` to `v3`; invalidate or reload the entry. Bump the structural version only when the data contract changes.

Data with a valid schema is not automatically **fresh**. Conversely, a cache entry holding the latest source data can still be **undecodable** if the reader does not understand its schema. Protect both properties independently.

## 3. Compatibility Matrix: Who Writes, Who Reads?

Let `R1`, `R2` denote readers of app v1/v2, and `W1`, `W2` denote writers. For a shared key/namespace, check at least these pairs:

| Reader | Value Written by W1 | Value Written by W2 |
| --- | --- | --- |
| **R1 (old app)** | Usually compatible | **High risk** if W2 renames fields, changes types, or alters interpretation |
| **R2 (new app)** | Compatible only if R2 still understands V1 or reloads from source | Usually compatible |

**Backward read compatibility** means R2 still understands values written by W1. **Forward read compatibility** (compatibility with older readers in this context) means R1 still understands values written by W2. Both directions differ and matter equally during rolling deployments.

| Change | Compatibility | Conditions to Verify |
| --- | --- | --- |
| Add optional field | Potentially compatible | Old reader must ignore unknown fields; new reader must handle missing values |
| Add required field | Usually breaks compatibility with old data | New reader needs a valid default or must reload from source |
| Rename/remove field | Usually breaks compatibility | Reader expecting old name may read `null` or error |
| Change `String` to object or `int` to array | Usually breaks compatibility | Serializer/deserializer and business logic may fail |
| Change currency unit, timezone, or rounding | **Can break semantic compatibility** even when JSON parses | Requires versioning and explicit unit definitions |
| Add new enum value | Can break older readers | Does old reader handle `UNKNOWN` or throw? |
| Rename Java class/package under native object serialization | Can break deserialization | Depends on format, class metadata, `serialVersionUID`, and serializer config |
| Change nested structure while keeping outer field names | Still risky | Audit entire object graph, including collections and subtypes |

Never assume JSON is "flexible" so every change is safe. Some libraries ignore unknown properties depending on configuration while others fail; `null` or defaults accepted at parse time can break business logic downstream. Compatibility must be established against **actual serializer settings and application behavior**, not JSON syntax alone.

## 4. Simple and Safe Strategy: Version the Cache Namespace

When data can be regenerated from source, the easiest operational strategy for incompatible changes is usually **creating a new key region for the new schema**.

```text
App v1 reads/writes: catalog:prod:productView:v1:t:tenant-A:id:p-42
App v2 reads/writes: catalog:prod:productView:v2:t:tenant-A:id:p-42
```

Or use **separate cache names** in Spring Cache:

```text
productViewV1::<logical-key>   # old version
productViewV2::<logical-key>   # new version
```

This notation is illustrative; physical Redis prefixes and key formats depend on `CacheManager`, `KeyGenerator`, and configured serializers.

### Why Separating Versions Works Well

1. **No format collisions:** R1 reads V1, R2 reads V2; the two versions never overwrite each other's slot.
2. **V2 cache misses reload from source:** avoids complex converters when data is cheap to recompute.
3. **Easier rollback:** v1 apps return to V1; expired entries reload naturally from source.
4. **Clear observability for the new version:** hit rate, decode errors, and footprint per region are tracked separately.

The drawback is a **temporary rise in entry count and cache misses**. While v1 and v2 both serve traffic, the same product may live in both regions. Budget extra memory and origin headroom, especially if many instances upgrade simultaneously.

**Versioning rule:** version by **cache data contract version**, not build number or deploy date. Changing `v1` → `v2` → `v3` on every deploy when the DTO did not change needlessly cools caches and bloats memory. Conversely, an incompatible change demands a new version even for a hotfix.

### Version in Cache Name or in Key?

| Placement | Best When | Things to Remember |
| --- | --- | --- |
| `productViewV2` as **cache name** | Spring Cache manages regions, TTL, and serializers per value type | Every `@Cacheable`, `@CachePut`, `@CacheEvict` must target the right region |
| `productView:v2:<id>` in **key** | Multiple value types share one store needing logical namespaces | If cache name stays fixed, verify all key-building, read, and evict paths include `v2` |
| **Both** | Clear observability/deployment boundaries are required | Avoid versioning in two places by two conflicting rules; skip unnecessary complexity |

Versioning does not replace `tenantId`, `userId`, `locale`, filters, or other result-changing dimensions. A correctly schema-versioned key lacking tenant scope can still leak customer data.

## 5. Alternative Strategy: Envelope Carrying `schemaVersion` Inside the Value

When multiple versions must share one object store or perform controlled conversions, wrap payloads in an **envelope**:

```json
{
  "schemaVersion": 2,
  "sourceRevision": 187,
  "cachedAt": "2026-11-20T08:45:00Z",
  "payload": {
    "productId": "p-42",
    "name": "Balo",
    "price": {"amountMinor": 250000, "currency": "VND"},
    "purchasable": true
  }
}
```

Each field has a distinct job:

- **`schemaVersion`:** tells how to parse and interpret `payload` fields.
- **`sourceRevision`:** business version of the source record; detects out-of-order updates or stale copies. Never treat it as a guarantee that all readers know the latest version.
- **`cachedAt`:** when the cache entry was written. Not synonymous with `sourceUpdatedAt` and not proof data is still valid; account for clock skew across hosts.
- **`payload`:** actual value; validate before returning to callers.

**Envelopes help only if readers already handle versions.** If R1 was never deployed with `schemaVersion=2` awareness, writing `schemaVersion:2` into the same key does not magically make R1 understand the new payload. You may need a reader-upgrade phase before upgrading writers, or combine envelopes with versioned namespaces.

### Controlled Read Rules

A new reader should distinguish:

```text
schemaVersion = 2  -> decode V2, validate required fields
schemaVersion = 1  -> convert V1 -> V2 ONLY IF guaranteed sufficient data
unknown version    -> treat as cache miss, record metric, reload source
corrupted payload  -> treat as cache miss, record metric, reload source
```

In the pricing example, **V1 cannot always convert safely to V2**: `priceVnd` can map to `{amountMinor, currency: "VND"}` if V1 strictly used dong; yet the new `purchasable` field may depend on live stock or selling state absent from V1. Never guess `purchasable=true`; query the source when data is missing.

Sketch of a read algorithm:

```text
function getProduct(tenantId, productId):
    assertAuthorized(tenantId, productId)
    key = keyForSchemaV2(tenantId, productId)
    bytes = cache.get(key)

    if bytes != null:
        try:
            envelope = parseKnownEnvelope(bytes)
            if envelope.schemaVersion == 2:
                value = parseAndValidateV2(envelope.payload)
                if freshnessPolicyAllows(envelope, value):
                    return value
            # Unknown version, parse error, or exceeded freshness budget:
            recordCacheMissReason()
        catch CacheDecodeException:
            recordCacheDecodeError()

    value = authoritativeSource.readWithinTenant(tenantId, productId)
    cache.set(key, encodeEnvelopeV2(value), ttlForProduct)
    return value
```

This is **contract pseudocode**. Real implementations need timeouts, fallbacks, single-flight to stop stampedes, source version checks, bounded retries, and error observability. Cache parse failures must never silently degrade into arbitrary business defaults like `price=0`, `purchasable=true`, or `role=ADMIN`. If the source is unreachable, follow the business-approved stale or fail-closed policy.

## 6. Controlled Transitions: Dual-Read, Dual-Write, and Backfill

When a cache is huge or cold misses overload the origin, flushing everything after a schema change may be unviable. Three extra techniques exist, each with strict prerequisites:

| Technique | Approach | Safety Conditions |
| --- | --- | --- |
| **Dual-read** | Reader V2 tries V2 first; on miss, reads V1 and converts to V2 if data suffices | Converter has exact semantics; never promote V1 entries past freshness deadline |
| **Dual-write** | After fetching source data, writer writes both V1 and V2 representations to **two separate keys/namespaces** | Same source/revision; never write V2 into V1 key; keep invalidation on both |
| **Backfill / warmup** | Pre-populate V2 entries from source or trusted intermediate store | Rate limits, cost caps, versioning, and concurrent-update controls |

### Transition Example with Two Namespaces

```mermaid
flowchart TD
    A[Reader v2 needs product] --> B{V2 key exists and valid?}
    B -->|Yes| C[Return DTO v2]
    B -->|No| D{Safe to convert from v1?}
    D -->|Yes, fresh enough| E[Convert v1 -> v2, write v2 key]
    E --> C
    D -->|No| F[Read authoritative source]
    F --> G[Build DTO v2 and write v2 key]
    G --> C
```

**Common pitfall:** during transition, one request may read V1 while another transaction updates the product and invalidates V2. If the converter writes stale V1 into V2 after invalidation, stale data **resurrects**. When freshness guarantees matter, use checked `sourceRevision`/versions, CAS, suitable synchronization, or simply **skip dual-read and reload from source**. Similar races affect warmup and backfill jobs.

Dual-write raises operational complexity: if V1 succeeds and V2 fails, versions observe different values; for reproducible cache data, miss-and-reload may be preferable. Never treat dual-write caching as an authoritative persistence mechanism without full durability and transaction design.

**Pick the simplest strategy that meets the goal:** most cache-aside caches do fine with a V2 namespace and controlled misses without V1 conversion. Add dual-read/dual-write/backfill only after measuring cold-cache cost and proving net benefit.

## 7. Phased Rolling Deployment and Rollback

Suppose a service runs 10 instances and 3 upgrade to V2 first. The rest still read V1. A sample rollout:

| Phase | Running Versions | Cache State and Actions |
| --- | --- | --- |
| **0. Before change** | 100% v1 | V1 healthy; TTL, serializer, source, and dependent keys documented |
| **1. Prepare V2** | Mostly v1 | Design V2 DTO/serializer/key and converter if truly needed; never overwrite V1 space with V2 |
| **2. Canary** | Few v2, mostly v1 | V2 reads/writes V2; v1 keeps reading/writing V1; watch decode errors, misses, and origin load |
| **3. Rolling rollout** | v1 and v2 coexist | Business-change invalidation covers both V1 and V2; watch staleness and capacity |
| **4. Complete switchover** | 100% v2 | Keep V1 cleanup/TTL rules active during defined rollback window |
| **5. Retire V1** | Only v2, no v1 rollback planned | Clean V1 keys safely and remove V1 read/write/invalidation paths once zero v1 readers remain |

If rolling back during phases 2–4, v1 can resume using the V1 namespace. However, **never assume surviving V1 entries are still fresh**: business data may have changed while only V2 handled traffic. Maintain V1 invalidation throughout the mixed window and rollback period, or let v1 reload from source after miss/TTL.

### Real-World Rollout Failure Scenario

```text
T0  v1 cache: productViewV1 / p-42 = price 250,000đ
T1  v2 deploys, populates productViewV2 / p-42 from source
T2  Product price updates to 240,000đ in database
T3  Update event invalidates V2 yet misses V1
T4  A v1 instance keeps serving 250,000đ until TTL expires
```

To avoid this, price-change handling must enumerate **every active representation**: V1, V2, listing summaries, per-tenant caches, and locale variants. Emit post-commit events so each consumer clears its region, or centralize invalidation. Either way, handle dropped, duplicated, and out-of-order events.

## 8. Spring Cache: Separating Cache Name by DTO Version

The Java snippet below illustrates separating cache names. Assume `tenantId` and `productId` are UUIDs, the service checks actor permissions **before calling** the cached method, and the source query filters by tenant:

```java
// Spring skeleton example: constructors, imports, and domain types omitted.
@Service
public class ProductViewV2Reader {

    private final ProductRepository repository;

    @Cacheable(
        cacheNames = "productViewV2",
        key = "#p0.toString() + ':' + #p1.toString()",
        unless = "#result == null"
    )
    public ProductViewV2 read(UUID tenantId, UUID productId) {
        Product product = repository.findByTenantIdAndId(tenantId, productId)
            .orElse(null);
        return product == null ? null : ProductViewV2.from(product);
    }
}
```

App v1 continues using `productViewV1` with DTO V1 during rollout. The cache name acts as the version boundary; keys carry two canonical UUIDs to avoid tenant and product collisions. Cache names, keys, and TTLs must match across read, write, and invalidation methods.

**Important Spring note:** `@Cacheable` can serve cache hits **without running the body** of `read`. Therefore, if permissions must be checked per request, never place that check solely inside the cached method body. Place it in an API/service layer ahead of the reader and guard all entry points. Calling `@Cacheable` from within the same bean (*self-invocation*) bypasses standard Spring proxies; structure bean boundaries accordingly.

### Multi-Version Invalidation

For `ProductChanged(tenantId, productId, sourceRevision)`, a post-commit handler could run:

```text
on ProductChanged(tenantId, productId):
    key = canonicalKey(tenantId, productId)
    evict(cacheName="productViewV1", key)
    evict(cacheName="productViewV2", key)
    evict(relatedListCachesForTenant(tenantId, productId))
```

Here `canonicalKey` must match the exact key produced by `@Cacheable` for each version; if two versions build keys differently, maintain **dedicated key builders** per version. Never wipe all tenants with `allEntries=true` just because one product price changed. Invalidation must respect transaction boundaries: evicting pre-commit allows concurrent reads to re-cache stale data. When reliable event delivery is needed, consider a transactional outbox or equivalent.

No single annotation automatically guarantees **schema compatibility, authorization, freshness, and cross-instance invalidation**. Configure `CacheManager` explicitly per region and use it consistently system-wide.

## 9. The Serializer Is Also Part of the Contract

The exact same DTO can serialize differently in Redis depending on serializer configuration:

| Value Storage | Advantages | Upgrade Risks |
| --- | --- | --- |
| JSON with explicit schema | Observable; supports optional fields | Renaming/retyping fields, `null` handling, enums, differing ignore-unknown settings |
| JSON with Java type metadata | Convenient dynamic type reconstruction | Package/class renames, subtypes, type-metadata settings; must restrict allowed deserializable types |
| Java native serialization | Convenient in some setups | Coupled to class/metadata, compatibility fragility, untrusted-data security risks |
| Protobuf/Avro or schema-based format | Supports schema evolution when used properly | Must obey field-number, type, default, and business rules; does not prevent semantic shifts |

In Spring Data Redis, verify which serializer `RedisCacheManager` uses, whether it prepends cache names, and whether it injects type metadata into payloads. Never infer from `redis-cli` readability that every Java reader can deserialize a value.

**Never deserialize arbitrary Java types from untrusted data.** When using polymorphic/type-metadata JSON, allowlist only expected DTO classes and enforce strict type restrictions. Avoid altering a global `ObjectMapper` that silently changes wire formats across unrelated caches.

### Avoiding Semantic Compatibility Bugs

Even when both schema and serializer stay unchanged, data can be misread after an upgrade:

```text
V1: ttlSeconds = 60       # in seconds
V2: ttlSeconds = 60       # same name/int type, yet new code treats as milliseconds
```

No parse error occurs, yet behavior breaks completely. The same applies to currency amounts, timezones, decimal precision, rounding rules, status codes, and enums. Document **units and field definitions** in the contract; when those change, versioning may still be needed even if JSON structure looks identical.

## 10. Cache Loss or Decode Failure Must Have a Recovery Path

Proper cache-aside can always reload data. When a V2 reader encounters V1 data, an unknown version, or a corrupted payload, the standard path is **treating it as a cache miss** and querying the authoritative source under agreed failure policies.

```mermaid
flowchart TD
    A[Read cache with v2 key] --> B{Data present?}
    B -->|No| F[Read authoritative source]
    B -->|Yes| C{Decode and validate v2 schema?}
    C -->|Yes| D{Within freshness bounds?}
    D -->|Yes| E[Return result]
    C -->|No| G[Record format-error metric, discard value]
    D -->|No| G
    G --> F
    F --> H[Build v2 value, cache with proper TTL]
    H --> E
```

Decide whether **corrupted entries** get deleted. Deleting the specific bad key stops repeated decode errors, yet if multiple mismatched writers still write to the same key, deleting will not fix the root cause. With versioned namespaces, investigate any unreadable entry in `v2` by serializer/version; avoid calling `clear()` across all of Redis unless explicitly accounting for every other application.

**Mass cache misses create origin-load risk.** Switching from `v1` to `v2` can sharply drop hit rates. Mitigate with canaries, percentage rollouts, bounded prewarming of popular items, rate limiting, single-flight/coalescing, TTL jitter, and concurrency caps toward the database. Never inflate TTLs recklessly to hide misses if doing so violates freshness commitments.

## 11. TTL, Eviction, Old Versions, and Capacity

Versioned namespaces do not auto-purge old entries. Keeping 2 million V1 entries alongside 2 million V2 entries during rollout significantly raises Redis memory. If memory hits its cap, **eviction drops valid entries**, hurting hit rate and increasing origin load.

| Issue | Design Decision |
| --- | --- |
| **V1 lifetime** | Set TTL or deletion schedule once certain zero V1 readers/writers remain and rollback window closed |
| **Temporary 2× capacity** | Forecast payload, metadata, keys, and replication; set memory thresholds and alerts |
| **Cold V2 cache** | Canary and bounded warmup; skip warming cold/long-tail keys |
| **Freshness after rollback** | V1 must receive identical invalidation events or reload from source; never serve stale data past bounds |
| **Distributed and local caches** | Redis shares across instances; Caffeine L1 can hold V1/V2 objects per app version and needs matching invalidation |

In **Caffeine**, entries are in-process objects without Redis wire formats; restarting an instance clears its local cache. Still, rolling upgrades running old and new code side by side require consistent keys, DTO structures, and invalidation. With **Caffeine L1 + Redis L2**, renaming a Redis region while keeping an old L1 region name can still return stale data via L1. Plan across the entire cache chain.

When retiring a large V1 namespace in Redis, avoid `KEYS pattern*` on hot paths as it blocks the server. Let TTLs expire naturally, maintain key lists, use rate-limited `SCAN` with batched deletes, or isolate cache pools by design. `SCAN` is not atomic; confirm **zero V1 writers remain** before purging so old keys do not reappear.

## 12. Observability During Schema Transitions

Never verify solely with "deploy finished and API returns 200". Measure both correctness and operational impact per version:

| Metric | Question It Answers |
| --- | --- |
| `cache_hit_rate{cache="productViewV1/V2"}` | Is V2 warming up; is V1 still receiving traffic? |
| `cache_deserialize_error_total{schema="v2"}` | Are payloads failing due to schema, serializer, or corruption? |
| `cache_unknown_schema_total` | Are unexpected writer/reader versions present? |
| `cache_migration_fallback_total{reason="..."}` | How many requests fell back to source or converted V1 → V2? |
| P95/P99 latency by app version | Is cold cache degrading user latency? |
| Origin QPS and errors | Are miss bursts overloading the primary store? |
| Memory, evictions, key count per cache | Are dual namespaces straining capacity? |
| Invalidation lag, stale read rate | Are both regions reflecting mutations fast enough? |

Label metrics with **cache name, schema version, and error class**, avoiding high-cardinality `tenantId`, `userId`, or `productId` Prometheus labels. For per-entity investigations, use access-controlled logs/tracing without logging sensitive payloads or tokens.

Zero deserialization errors does not prove data accuracy: silently mapping a missing field to a default throws no exception. Test business outcomes on new fields such as prices, quantities, permissions, and display flags.

## 13. Pre-Deployment Verification Scenario Matrix

| Case | Expected Outcome |
| --- | --- |
| Only app v1, V1 values | Reads/writes properly, TTL/invalidation work |
| Only app v2, empty V2 cache | Reads source, populates V2, returns valid DTO |
| App v1 and v2 coexisting | Neither misreads the other's schema nor overwrites namespaces |
| Reader V2 encounters unknown schema | Cache miss recorded, never uses wrong defaults or corrupts source |
| Reader V2 encounters corrupted payload | Follows fallback policy and alerts |
| Source record updates during rollout | Both V1 and V2 paths invalidate/refresh within staleness bounds |
| An invalidation event lags or drops | TTL, version check, or reconciliation caps staleness per contract |
| Rollback after V2 wrote cache | V1 still reads V1 cleanly and reloads from source as needed |
| Cold V2 cache across many instances | Source does not overload; latency stays within targets or degrades gracefully |
| V1 entry lacks V2 required field | Never fabricates unverifiable business values |
| Two tenants share same `productId` | Keys include tenant; V1 and V2 never mix tenant data |
| All V1 readers stopped | Safe V1 cleanup executed while tracking remaining keys and freed RAM |

When possible, run two app versions against a shared test Redis to catch key collisions and format mismatches. Also test reading cached payloads written by the previous release using the new release's serializer, especially after Jackson or DTO changes. That tests *actual serialized value compatibility*, unlike merely comparing DTO source files.

## 14. Choosing a Strategy in One Minute

| Question | If the Answer Is... | Recommended Action |
| --- | --- | --- |
| Can data be cheaply recomputed from source? | Yes | **Version cache name/key and reload on miss** is usually simplest |
| Can new writers emit incompatible formats while old readers run? | Yes | **Never share keys** unless old readers were upgraded first to support it |
| Only adding one optional field? | Yes | May share schema **if** both readers are verified tolerant and logic holds |
| Will cooling cache overload the origin? | Yes | Canary, warmup, load caps; use dual-read/backfill only when conversion is safe |
| Is fast rollback required? | Yes | Keep V1 active during rollback window and invalidate both V1/V2 |
| Schema looks identical yet field meaning changed? | Yes | Treat as **semantically incompatible**, version it, and verify converters |
| Multi-tier Caffeine + Redis? | Yes | Align versioning and invalidation across **every** tier |

### Applied Exercise

You currently cache `OrderSummary` with V1:

```json
{"orderId":"o-9","total":125000,"status":"NEW"}
```

V2 plans to add currency, split out discount, and change status names:

```json
{
  "orderId": "o-9",
  "money": {"subtotalMinor": 150000, "discountMinor": 25000, "totalMinor": 125000, "currency": "VND"},
  "status": "PENDING_CONFIRMATION"
}
```

Determine: (1) which fields change schema and meaning; (2) can V1 convert to V2 while **knowing with certainty** `subtotalMinor` and `discountMinor`; (3) when an order changes status while v1/v2 run together, which keys must be invalidated; (4) what TTL, rollback behavior, and staleness window are acceptable for an **order view page** vs. **checkout payment confirmation**?

Hint: V1 has only `total`; it lacks enough data to separate subtotal and discount. Guessing `discountMinor=0` can return false data even when total matches. For this V2, a V2 namespace reloading from the authoritative source is safer and easier to reason about than speculative V1 conversion.

## Conclusion

When changing cached value structures, clearly define **which version writes, which version reads, which formats are supported, and what happens on unreadable values**. Separating namespaces/cache names by schema is the pragmatic choice for reproducible data; add envelopes and converters only when genuinely needed. Throughout the deployment lifecycle, keep guarding tenant/user key scopes, TTL and freshness policies, multi-version invalidation, rollback readiness, capacity bounds, and cold-cache origin load. Only then does caching cut read cost without causing application versions to misinterpret each other's data.
