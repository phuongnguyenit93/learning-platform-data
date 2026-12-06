# Testing Dual-Version Deployment with Differing Cache Schemas

## 1. The Lab: Upgrading Cache Schemas While Two Application Versions Coexist

A catalog service runs in production with **Spring Boot, Spring Cache, Caffeine L1, and Redis L2**. Application version V1 stores `ProductPrice` under a simple key and legacy JSON serializer. The engineering team prepares V2 to support multiple currencies, source revisions, epochs, and freshness deadlines. During rolling deployment, V1 and V2 serve requests simultaneously for a transition window.

If V2 writes the new payload into the key V1 still reads, V1 may fail to parse or silently ignore new fields and return prices under old semantics. If V2 switches key namespaces, V2's cache starts cold; if both versions write independently without coordinated invalidation, readers can return outdated revisions. Clearing only Redis L2 still leaves stale entries in Caffeine across pods.

This lab simulates a controlled schema migration from **V1 → V1.1 compatibility bridge → V2**. You will design keys/values, implement cache adapters, run two versions side-by-side, observe invalidation, test mixed readers/writers, run a canary, and rehearse rollback.

The **DATA_CACHING** module aims to cut latency and data source load while controlling correctness, freshness, and capacity—practicing cache keys, TTL, eviction, invalidation, cache stampedes, distributed caching, Caffeine, Redis, and Spring Cache. Hence the lab's goal goes beyond deserializing V2 payloads: the system must keep tenant/currency/revision accurate, maintain clear freshness contracts, and protect the DB from overload when the new namespace starts cold.

### 1.1. Desired Outcomes

After this lab, you will be able to:

1. Define V1/V2 schemas and pinpoint fields that alter semantics.
2. Choose between versioned namespaces and backward-compatible schemas based on old-reader capabilities.
3. Build a V1/V1.1/V2 producer-reader matrix and test every required coexistence path.
4. Implement L1/L2 caching, serializers, TTLs, and revision-based invalidation.
5. Use outboxes/floors to aid propagation without confusing them for authoritative freshness.
6. Orchestrate rolling deployments, canaries, warm-ups, rollbacks, and closing the compatibility window.
7. Measure hit/miss, schema mismatches, stale rejections, source QPS, p95/p99, memory, and event lag.
8. Know when to bypass caches to read authoritative sources or verify at commit boundaries.

### 1.2. Lab Conventions

Classes, versions, TTLs, traffic, and thresholds below are a **lab model**. Substitute verified dependency versions, topologies, SLOs, and domain rules from your real environment. Do not treat this example as a blanket Redis/Spring upgrade guide for all versions.

We use a synthetic catalog with:

| Property | Lab Value |
| --- | --- |
| Tenants | `tenant-A`, `tenant-B` |
| SKU | `SKU-42` |
| V1 currency | `VND` only |
| V2 currencies | `VND`, `USD` |
| Source revision | Increments per logical price record |
| Source epoch | Increments when source generation is replaced/reset |
| L1 | Caffeine, local per JVM |
| L2 | Redis, shared |
| Event | `ProductPriceChanged` from transactional outbox |
| V1 TTL | 60 seconds |
| V2 soft freshness | 15 seconds |
| V2 hard stale bound | 60 seconds, preview only when policy permits |

TTLs alone never guarantee strict latest reads. Checkout/commits in this lab must verify authoritative quotes/revisions at the transaction boundary.

## 2. Data Context: How Do V1 and V2 Differ?

### 2.1. V1 Schema

V1 supports only a default currency per tenant. Legacy JSON payload:

```json
{
  "productId": "SKU-42",
  "tenantId": "tenant-A",
  "name": "Wireless Keyboard",
  "priceMinor": 120000,
  "currency": "VND",
  "revision": 41
}
```

V1 Redis key:

```text
catalog:product:v1:tenant-A:SKU-42
V1 knows tenant, SKU, default currency, and revision, yet lacks source epoch, source commit timestamp, soft/hard freshness deadlines, or multi-currency rules.

```

### 2.2. V2 Schema

V2 adds schema version, source epoch, currency in the key, source commit timestamp, and freshness metadata:

```json
{
  "schemaVersion": 2,
  "tenantId": "tenant-A",
  "productId": "SKU-42",
  "name": "Wireless Keyboard",
  "currency": "VND",
  "priceMinor": 100000,
  "sourceEpoch": 3,
  "sourceRevision": 42,
  "sourceCommittedAt": "2026-12-05T04:00:00Z",
  "loadedAt": "2026-12-05T04:00:00.120Z",
  "freshUntil": "2026-12-05T04:00:15Z",
  "staleUntil": "2026-12-05T04:01:00Z"
}
```

V2 Redis keys:

```text
catalog:product:v2:tenant-A:SKU-42:VND
catalog:product:v2:tenant-A:SKU-42:USD
```

### 2.3. Which Fields Cannot Be Inferred Automatically?

| V2 Field | Derivable from V1? | Condition |
| --- | --- | --- |
| `tenantId` | Yes | Must match key and authenticated scope |
| `productId` | Yes | Must match logical key |
| `name` | Yes | Field semantics unchanged |
| `priceMinor` | Yes | Must know exact currency/scale |
| `currency` | Possibly | Only if V1 payload/key proves currency is VND |
| `sourceRevision` | Yes | V1 carries `revision`; must share revision domain |
| `sourceEpoch` | No | Must come from source or an authoritative migration mapping |
| `sourceCommittedAt` | No | Cannot substitute `loadedAt` |
| `freshUntil` | No | Computed from policy and trusted source timestamp |
| `staleUntil` | No | Computed from domain policy without stretching hard age |

**Rule:** if a required field cannot be verified, V2 must never fill in arbitrary defaults and treat old payloads as compatible. For strict V2 reads, a V1 payload lacking epoch/metadata requires authoritative reload or a verified migration mapping. V1 may serve preview under a separate bounded-stale policy, never blindly promoted to V2.

## 3. Freshness Contracts and Lab Scope

Before coding, agree on contracts:

| Operation | Contract | Behavior |
| --- | --- | --- |
| Catalog preview | Bounded staleness | Can use V2 snapshots inside soft/hard budgets |
| Admin read after update | Read-your-writes | Never return revision lower than the admin's write token |
| Checkout commit | Authoritative quote/revision | Validate at source transaction / conditional commit |
| Permission check | Current authorization | Enforced at request boundary |
| Migration fallback | Never guess epoch | Reload authoritatively when V1 lacks evidence |

### 3.1. Distinguish "Parseable" from "Usable"

V1 JSON might deserialize into a V2 object via default fields. That only proves the parser instantiated an object. It does not prove source epoch, currency, or revision validity.

### 3.2. Two Schema Strategies

| Strategy | Approach | When Suitable |
| --- | --- | --- |
| Backward-compatible same namespace | Add optional fields; old readers ignore new fields; new readers understand old payloads | New fields are genuinely additive and old semantics stay unchanged |
| Versioned namespace | V1/V2 use separate keyspaces; migration defines read/write rules | Serializers or semantics break, or rollback isolation is needed |

This lab chooses **versioned namespaces** because V2 introduces currency, epoch, and freshness semantics. This isolates bytes and key formats while creating a cold cache and requiring coordinated invalidation.

## 4. Three-Phase Deployment Architecture

```mermaid
flowchart TD
    A["Production V1"] --> B["Deploy V1.1 compatibility bridge"]
    B --> C["All pods understand revision/event guard"]
    C --> D["Deploy V2 canary with V2 namespace"]
    D --> E["V1.1 and V2 coexist"]
    E --> F["Observe correctness + source capacity"]
    F --> G{"Canary gates pass?"}
    G -->|No| H["Pause / rollback app using tested path"]
    G -->|Yes| I["Expand V2 traffic gradually"]
    I --> J["Retire V1 readers after rollback window"]
```

### 4.1. Why Deploy a Compatibility Bridge?

If legacy V1 lacks revision guards or misses new invalidations, V2 cannot guarantee strict semantics while both versions serve and write the same domain. The V1.1 bridge deploys first to:

- Understand required revision/epoch policies;
- Distinguish cache candidates from authoritative results;
- Consume events and update local floors;
- Never treat V1 payloads lacking evidence as strict-fresh;
- Continue reading the V1 namespace while V2 canaries run.

If V1.1 cannot protect strict paths yet, drain/disable old readers or hold the write/cutover gate until replaced. Never enable V2 writes while an unguarded old reader can still commit stale data.

### 4.2. Distinguish App Rollout from Cache Schema Rollout

Seeing V2 pods running does not mean the system uses only V2 schema. During mixed windows, track pod counts per version, active written keyspaces, event consumers, and rollback paths. Traffic routing, feature flags, and data schemas are three distinct, coupled states.

## 5. Step 0 — Inventory and Environment Setup

Before starting the lab, document:

```text
Application versions currently serving
Redis topology and server version
Spring Boot / Spring Data Redis / Lettuce or Jedis versions
Caffeine version and L1 policy
Current key prefix and serializer
TTL per cache region
Outbox event schema and consumer lag
Source revision/epoch semantics
DB safe load and connection pool budget
Current p95/p99 and cache hit/miss baseline
Rollback image/config and old key retention window
```

### 5.1. Minimum Environment

- Java/Spring Boot project with test profiles.
- Dedicated lab Redis (local container or Testcontainers).
- Test database with pricing and revision tables.
- Two app configs `v1` and `v2`, or two processes from the same codebase with distinct profiles.
- Metrics registry/endpoint to observe cache and source.

Never point the lab at production Redis. Never run `FLUSHALL` on shared environments. Use dedicated prefixes like `lab:integrated:...` and synthetic data.

### 5.2. Sample Local Lab Redis Container

```yaml
services:
  redis-lab:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    ports:
      - "6389:6379"
    volumes:
      - redis-lab-data:/data
volumes:
  redis-lab-data:
```

Image tag is an illustrative lab fixture; real environments should pin approved digests/versions. Use custom port `6389` to avoid colliding with default local Redis.

Start and verify:

```bash
docker compose -f compose.redis-lab.yml up -d
redis-cli -p 6389 PING
```

Expected output is `PONG` from lab Redis. `PING` only checks basic connectivity—not serializers, TTLs, key schemas, or correctness.

## 6. Step 1 — Define Schemas and Key Factory

### 6.1. Java Records for Both Schemas

```java
import java.time.Instant;

record ProductPriceV1(
    String tenantId,
    String productId,
    String name,
    long priceMinor,
    String currency,
    long revision
) {}

record ProductPriceV2(
    int schemaVersion,
    String tenantId,
    String productId,
    String name,
    String currency,
    long priceMinor,
    long sourceEpoch,
    long sourceRevision,
    Instant sourceCommittedAt,
    Instant loadedAt,
    Instant freshUntil,
    Instant staleUntil
) {}
```

V1 has `revision` without `epoch` or freshness timestamps. V2 keeps minor currency units explicit per currency; never convert currencies merely by renaming fields.

### 6.2. Build Keys by Tenant, Product, and Variant

```java
record PriceKey(String tenantId, String productId, String currency) {}

final class PriceKeys {
    static String v1(PriceKey key) {
        if (!"VND".equals(key.currency())) {
            throw new IllegalArgumentException("V1 only supports VND");
        }
        return "catalog:product:v1:"
            + key.tenantId() + ":" + key.productId();
    }

    static String v2(PriceKey key) {
        return "catalog:product:v2:"
            + key.tenantId() + ":" + key.productId()
            + ":" + key.currency();
    }

    static String floor(PriceKey key) {
        return "catalog:product:floor:"
            + key.tenantId() + ":" + key.productId()
            + ":" + key.currency();
    }
}
```

### 6.3. Key Properties to Test

- Different tenants never share keys.
- Different currencies never share V2 keys.
- V1 rejects currencies it does not support.
- Product IDs containing delimiters must be canonicalized/encoded, never naively concatenated.
- Prefixes include environment/service/region when Redis is shared across apps.
- Key schema versions stay decoupled from Java DTO class names so package/class refactors do not silently shift keys.

Under Redis Cluster, if Lua/transactions access both cache key and floor key atomically, co-locate them in one hash slot—for example `catalog:{tenant-A|SKU-42|VND}:v2` and `catalog:{tenant-A|SKU-42|VND}:floor`. Verify slot distribution to avoid packing too many keys onto a hot slot.

## 7. Step 2 — Serializers and Cache Adapters

### 7.1. Never Let Serializers Guess Schemas

V1 and V2 use explicit DTOs/readers. When payloads carry `schemaVersion`, V2 validates exact version before use:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

final class PriceJsonCodec {
    private final ObjectMapper mapper;

    PriceJsonCodec(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    ProductPriceV1 decodeV1(String json) throws Exception {
        ProductPriceV1 value =
            mapper.readValue(json, ProductPriceV1.class);
        if (value.tenantId() == null || value.productId() == null) {
            throw new IllegalArgumentException("Invalid V1 scope");
        }
        return value;
    }

    ProductPriceV2 decodeV2(String json) throws Exception {
        ProductPriceV2 value =
            mapper.readValue(json, ProductPriceV2.class);
        if (value.schemaVersion() != 2) {
            throw new IllegalArgumentException("Unsupported cache schema");
        }
        if (value.sourceEpoch() <= 0 || value.sourceRevision() < 0) {
            throw new IllegalArgumentException("Missing source version");
        }
        return value;
    }
}
```

Skeleton codec; production codecs must handle unknown fields, required fields, date/times, numeric precision, nulls, error classification, and payload size caps per schema contract.

### 7.2. Using `StringRedisTemplate` for Byte Control

For this lab, serialize DTOs into JSON strings before writing to Redis:

```java
import java.time.Duration;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisPriceStore {
    private final StringRedisTemplate redis;
    private final PriceJsonCodec codec;
    private final ObjectMapper mapper;

    RedisPriceStore(
            StringRedisTemplate redis,
            PriceJsonCodec codec,
            ObjectMapper mapper) {
        this.redis = redis;
        this.codec = codec;
        this.mapper = mapper;
    }

    ProductPriceV1 getV1(PriceKey key) {
        String json = redis.opsForValue().get(PriceKeys.v1(key));
        if (json == null) return null;
        try {
            return codec.decodeV1(json);
        } catch (Exception ex) {
            throw new CacheSchemaException("Cannot decode V1", ex);
        }
    }

    ProductPriceV2 getV2(PriceKey key) {
        String json = redis.opsForValue().get(PriceKeys.v2(key));
        if (json == null) return null;
        try {
            return codec.decodeV2(json);
        } catch (Exception ex) {
            throw new CacheSchemaException("Cannot decode V2", ex);
        }
    }

    void putV1(PriceKey key, ProductPriceV1 value) {
        try {
            String json = mapper.writeValueAsString(value);
            redis.opsForValue().set(
                PriceKeys.v1(key), json, Duration.ofSeconds(60));
        } catch (Exception ex) {
            throw new IllegalStateException("Cannot encode V1", ex);
        }
    }

    void putV2UnconditionallyForPreviewOnly(
            PriceKey key, ProductPriceV2 value) {
        try {
            String json = mapper.writeValueAsString(value);
            redis.opsForValue().set(
                PriceKeys.v2(key), json, Duration.ofSeconds(60));
        } catch (Exception ex) {
            throw new IllegalStateException("Cannot encode V2", ex);
        }
    }
}
```

`CacheSchemaException` is an illustrative domain exception. `putV2UnconditionallyForPreviewOnly` exists solely for preview/test setup; strict production writers must use fenced conditional publishing as shown later.

### 7.3. Never Silently Map Decode Errors to Cache Misses

When a codec fails:

1. Classify as `SCHEMA_MISMATCH`, `CORRUPT_PAYLOAD`, or `UNSUPPORTED_VERSION`.
2. Never cache the error as `NOT_FOUND`.
3. Increment decode error metrics by schema/tier.
4. Invalidate only the specific key if policy allows.
5. Fall back to the source under bounded concurrency.
6. Write the new payload only after source/version verification.

## 8. Step 3 — Adding Caffeine L1 and Redis L2

### 8.1. L1 Is Local State, L2 Is Shared State

```mermaid
flowchart LR
    P1["Pod V1.1"] --> L11["Caffeine L1"]
    P2["Pod V2"] --> L12["Caffeine L1"]
    L11 --> R["Redis L2"]
    L12 --> R
    R --> DB["Authoritative DB"]
    W["Writer + outbox"] --> DB
    W --> E["Invalidation/floor events"]
    E --> P1
    E --> P2
```

Each pod holds an independent L1. Redis `DEL` never clears Caffeine entries across pods automatically. L1 invalidation events can lag or drop; strict reads still require version/reference guards.

### 8.2. Caffeine Local Cache Example

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

final class LocalPriceCache {
    private final Cache<PriceKey, ProductPriceV2> entries =
        Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(5))
            .recordStats()
            .build();

    ProductPriceV2 get(PriceKey key) {
        return entries.getIfPresent(key);
    }

    void put(PriceKey key, ProductPriceV2 value) {
        entries.put(key, value);
    }

    void invalidate(PriceKey key) {
        entries.invalidate(key);
    }

    void invalidateAll() {
        entries.invalidateAll();
    }
}
```

Illustrative V2 local cache. A 5-second TTL trims L1 retention without proving freshness; an L1 miss can still read stale Redis L2.

### 8.3. L1 → L2 → Source Read Flow

```text
1. Check L1 candidate.
2. Validate tenant/key/currency/schema/epoch/revision/hard deadline.
3. If valid under requested contract, return.
4. Otherwise check L2 and validate with the same policy.
5. If no candidate is provable, load authoritative source.
6. Publish only if the candidate cannot regress the current floor.
7. Fill L1 from the validated result.
```

Never check L1 and return blindly; never check L2 and return blindly. Enforce guards at the read boundary across every tier.

## 9. Step 4 — Building the V1.1 Compatibility Bridge

V1.1 prepares the fleet before V2 rolls out. It still reads/writes the V1 schema while adding:

- Revision-aware responses and `minRevision` for read-your-writes;
- Event consumer for `ProductPriceChanged`;
- Local floor/epoch state and catch-up/reconciliation;
- Refusing V1 payloads on strict paths if lacking evidence;
- Invalidating both V1 and V2 namespaces when sources change;
- Metrics tagged by app version and cache schema.

### 9.1. Why Not Let Legacy V1 Coexist Unchanged?

Legacy V1 returns cache hits without checking revisions. While a V2 writer updates the source, a V1 pod that missed an event can serve stale prices. Therefore, before permitting V2 writes:

1. Deploy V1.1 bridge across all pods.
2. Verify zero unguarded V1 pods remain in routing or background workers.
3. Verify legacy-compatible readers read V1 keys while honoring strict/`minRevision` policies.
4. Verify the bridge processes events and reconciles when pods come back from offline.
5. Open V2 writes only after compatibility gates pass.

If the bridge cannot be deployed, drain legacy readers or pause writes during the cutover window. Plain asynchronous invalidation cannot protect an unguarded reader.

### 9.2. V1.1 Does Not Need to Parse V2 Payloads

V1.1 and V2 use separate key namespaces. V1.1 continues reading V1 DTOs, while strict decisions rely on revision/source references per contract. It never reads V2 bytes from V1 keys or casts V2 DTOs into V1.

### 9.3. Bridge Can Use V1 for Preview, Not Strict Commands

If a V1 payload matches tenant/currency/revision within bounded age, the bridge can serve previews per policy. On strict reads needing epochs/authoritative freshness that V1 lacks, the bridge validates against the source or reloads. Never fabricate `sourceEpoch=1` without migration evidence.

## 10. Step 5 — Implementing Revision Floors and Invalidation Events

### 10.1. Events Must Carry Full Scope and Version

```json
{
  "eventType": "ProductPriceChanged",
  "eventSchemaVersion": 1,
  "tenantId": "tenant-A",
  "productId": "SKU-42",
  "currency": "VND",
  "sourceEpoch": 3,
  "sourceRevision": 42,
  "committedAt": "2026-12-05T04:00:00Z"
}
```

Outbox rows commit in the same transaction as price updates. Dispatchers may redeliver; consumers must be idempotent and never lower revision floors on late old events.

### 10.2. Invalidate Both V1 and V2 Namespaces

```text
On ProductPriceChanged(tenant, product, currency, epoch, revision):
  invalidate matching Caffeine L1 entries on each pod
  delete V1 key if this event affects V1's supported VND variant
  delete V2 key for the exact currency
  advance the scoped revision floor monotonically
```

V1 keys omit currency, so delete V1 only if the event applies to V1's represented currency (`VND` in this lab). Never delete the V1 key for a `USD` event assuming all variants are cleared.

### 10.3. Event Floors Are Only Known Lower Bounds

If the DB committed revision 43 while event 43 is still pending, the floor stays at 42. Candidate revision 42 meets floor 42 yet is not the authoritative latest. Thus:

- Bounded-stale preview may use floors plus hard age if policy allows.
- Read-your-writes relies on the `minRevision` token returned by the writer.
- Strict checkout validates against authority at the transaction boundary.

Never label a floor check metric as "authoritative latest."

### 10.4. Outbox Does Not Replace Read Guards

Outbox keeps events from getting lost between DB commit and publish, yet delivery remains asynchronous. Strict paths must never depend solely on whether consumers executed Redis `DEL` in time.

## 11. Step 6 — Conditional Publish to Block Stale Loaders

A race to test: a loader reads revision 41, a writer commits revision 42 and raises the floor, then the old loader tries to write revision 41. Without fenced writes, old data revives even after invalidation ran.

```mermaid
sequenceDiagram
    participant L as Old loader
    participant DB as Primary
    participant W as Writer
    participant R as Redis
    L->>DB: Read revision 41
    DB-->>L: Snapshot 41
    W->>DB: Commit revision 42
    W->>R: Advance floor to 42
    L->>R: Try publish revision 41
    R-->>L: Reject older candidate
```

### 11.1. Illustrative Lua Script

This script requires an existing floor matching the epoch; if missing, it returns an unknown status telling callers to reconcile from authority:

```lua
-- KEYS[1] = revision floor hash
-- KEYS[2] = V2 cache key
-- ARGV[1] = candidate epoch
-- ARGV[2] = candidate revision
-- ARGV[3] = serialized V2 payload
-- ARGV[4] = TTL milliseconds

local floorEpoch = redis.call("HGET", KEYS[1], "epoch")
local floorRevision = redis.call("HGET", KEYS[1], "revision")

if not floorEpoch or not floorRevision then
  return -1 -- unknown floor; do not publish
end

if tonumber(ARGV[1]) ~= tonumber(floorEpoch) then
  return -2 -- epoch mismatch; reconcile
end

if tonumber(ARGV[2]) < tonumber(floorRevision) then
  return 0 -- stale candidate
end

redis.call("SET", KEYS[2], ARGV[3], "PX", ARGV[4])
return 1 -- published
```

| Return | Meaning | Caller |
| --- | --- | --- |
| `1` | Candidate published | Continue per response contract |
| `0` | Candidate below floor | Re-read current candidate or source |
| `-1` | Floor missing / insufficient evidence | Reconcile / load authoritatively |
| `-2` | Epoch mismatch | Verify generation transition |

### 11.2. Operational Requirements

- Cache key and floor key must share a hash slot when running multi-key scripts on Redis Cluster.
- Update floors under the exact logical key/tenant/currency/epoch.
- Never initialize a floor from an untrusted cached payload.
- A floor lost to Redis eviction/failover is `unknown`; strict paths must reconcile.
- The script rejects candidates below the **known** floor; when event floors lag, strict latest still needs an authoritative check.

### 11.3. Invoking the Script from Spring Data Redis

```java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

final class V2ConditionalPublisher {
    private static final String LUA = """
        local e = redis.call('HGET', KEYS[1], 'epoch')
        local r = redis.call('HGET', KEYS[1], 'revision')
        if not e or not r then return -1 end
        if tonumber(ARGV[1]) ~= tonumber(e) then return -2 end
        if tonumber(ARGV[2]) < tonumber(r) then return 0 end
        redis.call('SET', KEYS[2], ARGV[3], 'PX', ARGV[4])
        return 1
        """;

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> script;

    V2ConditionalPublisher(StringRedisTemplate redis) {
        this.redis = redis;
        this.script = new DefaultRedisScript<>(LUA, Long.class);
    }

    Long publish(
            String floorKey,
            String cacheKey,
            long epoch,
            long revision,
            String json,
            long ttlMillis) {
        return redis.execute(
            script,
            List.of(floorKey, cacheKey),
            Long.toString(epoch),
            Long.toString(revision),
            json,
            Long.toString(ttlMillis)
        );
    }
}
```

Example using Spring Data Redis and Java text blocks; verify against your project's API/client versions. Redis Cluster requires both keys in `List.of` to share a hash slot. Test scripts against real Redis rather than mocking `StringRedisTemplate`.

## 12. Step 7 — V2 Reader Validates Candidates Before Returning

### 12.1. Authority and Cache Interfaces

```java
record SourceVersion(long epoch, long revision) {}

record PriceSourceSnapshot(
    SourceVersion version,
    String name,
    String currency,
    long priceMinor,
    java.time.Instant committedAt
) {}

interface PriceAuthority {
    SourceVersion currentVersion(PriceKey key);
    PriceSourceSnapshot loadSnapshot(PriceKey key);
}

interface V2PriceCache {
    ProductPriceV2 getL1(PriceKey key);
    ProductPriceV2 getL2(PriceKey key);
    void putL1(PriceKey key, ProductPriceV2 value);
    boolean publishL2IfNotOlder(PriceKey key, ProductPriceV2 value);
    void invalidate(PriceKey key);
}
```

### 12.2. Strict Reader Skeleton

```java
import java.time.Clock;

final class V2PriceReader {
    private final V2PriceCache cache;
    private final PriceAuthority authority;
    private final Clock clock;

    V2PriceReader(
            V2PriceCache cache,
            PriceAuthority authority,
            Clock clock) {
        this.cache = cache;
        this.authority = authority;
        this.clock = clock;
    }

    ProductPriceV2 readStrict(PriceKey key) {
        SourceVersion current = authority.currentVersion(key);

        ProductPriceV2 candidate = cache.getL1(key);
        if (usableAtCheck(key, candidate, current)) return candidate;

        candidate = cache.getL2(key);
        if (usableAtCheck(key, candidate, current)) {
            cache.putL1(key, candidate);
            return candidate;
        }

        PriceSourceSnapshot source = authority.loadSnapshot(key);
        ProductPriceV2 fresh = toV2(key, source);
        boolean published = cache.publishL2IfNotOlder(key, fresh);
        if (published) cache.putL1(key, fresh);
        return fresh;
    }

    private boolean usableAtCheck(
            PriceKey key,
            ProductPriceV2 value,
            SourceVersion current) {
        if (value == null || value.schemaVersion() != 2) return false;
        if (!value.tenantId().equals(key.tenantId())
                || !value.productId().equals(key.productId())
                || !value.currency().equals(key.currency())) {
            return false;
        }
        if (value.sourceEpoch() != current.epoch()
                || value.sourceRevision() != current.revision()) {
            return false;
        }
        return clock.instant().isBefore(value.freshUntil());
    }

    private ProductPriceV2 toV2(
            PriceKey key, PriceSourceSnapshot source) {
        if (!source.currency().equals(key.currency())) {
            throw new IllegalStateException("Source variant mismatch");
        }
        var now = clock.instant();
        return new ProductPriceV2(
            2,
            key.tenantId(),
            key.productId(),
            source.name(),
            source.currency(),
            source.priceMinor(),
            source.version().epoch(),
            source.version().revision(),
            source.committedAt(),
            now,
            source.committedAt().plusSeconds(15),
            source.committedAt().plusSeconds(60)
        );
    }
}
```

### 12.3. Assumptions to Make Explicit

1. `currentVersion` must come from an authority with suitable consistency guarantees; reading a lagging replica is not authoritative latest.
2. `loadSnapshot` must return payload and version from the exact same snapshot/transaction boundary.
3. This skeleton is simplified; production must check nulls, epoch transitions, and business expiry.
4. `publishL2IfNotOlder` must execute atomic compare-and-publish like the script above.
5. Populate L1 only after L2 publish succeeds; if rejected for a newer floor, do not keep the older candidate in local cache.
6. Compute `freshUntil`/`staleUntil` from source commit time rather than resetting full data age at migration time.
7. Checking `currentVersion` on every cache hit sacrifices latency gains. Consider `minRevision` tokens/leases/floors for bounded contracts; never drop checks while claiming strict latest.

### 12.4. Read-Your-Writes vs. Authoritative Latest

If an admin receives token revision 42, readers only need to verify candidates reach at least 42. That satisfies read-your-writes without proving revision 43 hasn't appeared elsewhere. Document the exact contract in APIs and metrics.

## 13. Step 8 — Read Rules for V1/V1.1/V2 During Coexistence

### 13.1. Rules for V1.1

| Request | V1 Candidate | Behavior |
| --- | --- | --- |
| VND preview | Matching tenant/SKU, valid revision, within bounded age | Can return preview |
| VND read-your-writes | Revision below `minRevision` | Reject and load/validate source |
| VND strict latest | V1 lacks epoch/freshness evidence | Authoritative reload or reject |
| USD request | No V1 representation | Do not read V1 key |
| Decode error | Corrupt/invalid schema bytes | Emit metric, invalidate exact key, source fallback |

V1.1 must never fake an epoch from a constant just to compare revisions. When V1 epoch cannot be determined, strict paths treat it as unknown.

### 13.2. Rules for V2

| Request | V2 Candidate | Behavior |
| --- | --- | --- |
| Preview | Valid scope, before `staleUntil` | Serve per soft/hard stale policy |
| Strict latest | Matches authority epoch/revision at check time | Servable at check point |
| Read-your-writes | Revision >= token and valid epoch | Servable per token contract |
| Currency mismatch | VND candidate for USD request | Reject |
| Epoch mismatch | Candidate from old generation | Reject and reconcile |
| Unknown floor | No trusted reference | Reconcile / authoritative load |

### 13.3. Should V2 Fall Back to Reading V1?

Only when V2 can prove the V1 payload matches on scope, units, semantics, epoch, and freshness. Here V1 lacks source epoch and freshness timestamps, so V2 strict paths **never promote V1 payloads to V2**. Instead, load a fresh snapshot from the source and write to the V2 namespace.

If using V1 for previews, enforce a dedicated policy:

- Currency/tenant verified from payload/key/controlled config;
- Age within preview bounds;
- UI/API shows `data-as-of` if needed;
- Never use previews for commit decisions;
- Never reset source timestamps on copy.

### 13.4. Writer–Reader Compatibility Table

| Writer | Reader V1.1 | Reader V2 | Outcome |
| --- | --- | --- | --- |
| V1 schema → V1 key | Readable | Disallowed for strict if lacking epoch | Legacy/preview path |
| V2 schema → V2 key | Does not read V2 keyspace | Readable | V2 path |
| V2 schema → V1 key | Disallowed | N/A | Prevents writing wrong schema into old keys |
| V1 schema → V2 key | Disallowed | Disallowed | Prevents key/value schema mismatches |
| Source update + event | Invalidates V1, updates guard | Invalidates V2, updates guard | Must process idempotently |

## 14. Step 9 — Running Two Versions in the Lab

### 14.1. Starting Both Processes

Launch instances on separate profiles/ports:

```text
V1.1 bridge:
  APP_VERSION=v1.1
  SERVER_PORT=8081
  CACHE_READ_SCHEMA=v1
  CACHE_WRITE_SCHEMA=v1

V2 canary:
  APP_VERSION=v2
  SERVER_PORT=8082
  CACHE_READ_SCHEMA=v2
  CACHE_WRITE_SCHEMA=v2

Both:
  Redis host/port = localhost:6389
  Same authoritative test database
  Same outbox/event stream
  Distinct Caffeine L1 instances
```

In the lab, use two terminals/processes or two Spring profiles. In production, deployment controllers and traffic routers manage rollouts; never simulate mixed pods with a shared L1 cache.

### 14.2. Seed V1 Data

```bash
redis-cli -p 6389 SET \
  "catalog:product:v1:tenant-A:SKU-42" \
  '{"tenantId":"tenant-A","productId":"SKU-42","name":"Wireless Keyboard","priceMinor":120000,"currency":"VND","revision":41}' \
  EX 60
```

Read back:

```bash
redis-cli -p 6389 GET "catalog:product:v1:tenant-A:SKU-42"
redis-cli -p 6389 TTL "catalog:product:v1:tenant-A:SKU-42"
```

### 14.3. Seed V2 from a Source Snapshot

V2 entries must originate from an authoritative source or a verified migration process. Never take raw V1 JSON and invent default epochs/revisions.

```json
{
  "schemaVersion": 2,
  "tenantId": "tenant-A",
  "productId": "SKU-42",
  "name": "Wireless Keyboard",
  "currency": "VND",
  "priceMinor": 100000,
  "sourceEpoch": 3,
  "sourceRevision": 42,
  "sourceCommittedAt": "2026-12-05T04:00:00Z",
  "loadedAt": "2026-12-05T04:00:00.120Z",
  "freshUntil": "2026-12-05T04:00:15Z",
  "staleUntil": "2026-12-05T04:01:00Z"
}
```

In the lab, seed via a V2 writer or documented fixture. Production must take metadata from real transactions/snapshots.

### 14.4. Confirm Keyspaces Stay Isolated

```bash
redis-cli -p 6389 SCAN 0 MATCH "catalog:product:v1:*" COUNT 100
redis-cli -p 6389 SCAN 0 MATCH "catalog:product:v2:*" COUNT 100
```

Never run `KEYS` on large production Redis. `SCAN` iterates incrementally, yet still requires limits and never belongs on hot request paths.

## 15. Step 10 — Staged Rollout and Traffic Gates

### 15.1. Deployment Sequence

| Stage | App Versions | Read/Write Schema | Gate |
| --- | --- | --- | --- |
| A. Baseline | V1 | V1/V1 | Metrics and rollback recorded |
| B. Bridge | V1 + V1.1 | V1/V1 | All strict readers guarded |
| C. Bridge complete | V1.1 | V1/V1 | Zero unguarded V1 left |
| D. V2 canary | V1.1 + V2 | V1.1 writes V1; V2 writes V2 | V2 correctness/capacity pass |
| E. Expand | V1.1 + V2 | Mixed keyspaces, shared invalidation | Canary gates pass per step |
| F. Cutover | V2 | V2/V2 | Rollback window determined |
| G. Retire | V2 | V2 only | Old keys cleaned within budget |

Never jump straight from A to D if V1 lacks guards. When domains forbid staleness during coexistence, complete the bridge/drain legacy readers before letting V2 writers mutate the source.

### 15.2. Feature Flags

Split flags independently:

```text
cache.v2.read.enabled
cache.v2.write.enabled
cache.v1.preview.fallback.enabled
cache.dual.invalidate.enabled
cache.strict.revision.check.enabled
cache.v2.canary.percentage
```

Never allow kill switches to turn off authorization or strict revision invariants just to restore latency. Flags only steer approved routing/schema behavior.

### 15.3. Cohort Canary by Domain and Tenant

Do not route a random 1% slice if most traffic concentrates in one tenant or hot SKU. Pick a representative cohort spanning:

- Multiple tenants with differing traffic patterns;
- Both `VND` and `USD` currencies;
- Hot keys and long-tail keys;
- Read-heavy and write-heavy periods;
- Both preview endpoints and strict commands.

Hold the canary steady long enough to observe TTL cycles, refreshes, invalidations, and peak traffic. Percentages and hold times depend on real SLOs and capacity.

### 15.4. Gates Before Expanding

| Category | Example Gate |
| --- | --- |
| Correctness | Cross-tenant/currency mismatches = 0; known-bad commits = 0 |
| Schema | Decode errors and unsupported schemas within approved bounds |
| Freshness | Strict responses honor revision/quote contracts |
| Invalidation | Event lag, floor propagation, and pod coverage within budget |
| Performance | API p95/p99 stay within SLO |
| Capacity | Source QPS, DB pool wait, and Redis memory keep headroom |
| Resilience | Retries/reconnects cause no amplification |
| Observability | Metrics emitted and scraped across both versions |

If a strict checkout commits on a known-bad revision or any cross-tenant leak occurs, abort rollout immediately and handle as an incident rather than waiting for statistical sample sizes.

## 16. Step 11 — Bounded Warm-Up and Stampede Protection

A new V2 namespace starts cold. Switching traffic onto V2 drops L1/L2 misses onto the DB.

### 16.1. Estimating Source Load

Assume:

```text
Total API RPS                 = 10,000
L1 hit ratio                  = 40%
L2 hit ratio on L1 misses     = 90%
Normal source QPS             = 10,000 x 0.60 x 0.10
                              = 600 loads/s

V2 namespace cold:
L2 hit ratio                  = 0%
Source QPS                    = 10,000 x 0.60
                              = 6,000 loads/s

Amplification                 = 10x
```

Simplified model; real workloads involve hot-key skew, single-flight, retries, tenant mix, and background jobs. Measure aggregate DB load, not only QPS from V2 pods.

### 16.2. Quota-Bounded Warm-Up

- Pull hot-key samples from data-protected metrics/logs.
- Warm in small batches with strict concurrency and rate caps.
- Prioritize actively requested keys rather than preloading the entire catalog.
- Jitter warm-up schedules and TTLs to prevent synchronized expirations.
- Pause immediately when DB p99, pool wait, or Redis latency hits gates.
- Warm only from authoritative snapshots; never blindly copy V1 values.

### 16.3. Single-Flight and Global Bulkheads

Single-flight merges concurrent same-key requests into one source load. It does not bound total load when thousands of distinct keys miss together. Combine:

```text
per-key single-flight
global source concurrency limit
per-dependency rate limit
bounded queue and queue timeout
request deadline propagation
load shedding for non-critical preview
```

Strict requests must never fall back to stale values just because a bulkhead is full; follow the domain's fail/degraded policy.

### 16.4. TTL Jitter Must Not Extend Hard Validity

Physical Redis TTLs can jitter across a range to flatten expiration spikes. Yet payload hard deadlines are checked independently; jitter must never push `freshUntil`/`staleUntil` past business contracts.

## 17. Step 12 — Testing Rollback After V2 Has Written Data

Rollback is safe only when the older reader understands any state left behind by the newer writer, or namespaces are isolated and older readers never touch the newer namespace.

### 17.1. Rollback Matrix

| Situation | Rollback Behavior |
| --- | --- |
| V2 writes only V2 keyspace; V1.1 reads/writes V1 | Safe to route back to V1.1 if invalidation/freshness state stays valid |
| V2 wrote new payload into V1 keys | Cannot route back to V1 if V1 parser/semantics break |
| V2 switched prefixes yet events/floors stopped updating V1 | Old namespace may be stale; reconcile before routing back |
| Redis floor lost/regressed | Strict readers must revalidate; never assume floor 0 |
| V2 changed DB schema semantics | App rollback does not undo DB migrations; need forward fix/compatibility |
| V2 L1 still holds entries | Drain/stop V2 pods or invalidate local caches; never expect Redis DEL alone |

### 17.2. Lab Rollback Procedure

1. Halt V2 traffic expansion and turn off V2 writes via verified flags/paths.
2. Verify V1.1 bridge remains guarded and reads V1 namespace cleanly.
3. Reconcile outbox/floors from the durable source.
4. Route traffic back to V1.1, never to unguarded V1.
5. Keep the V2 namespace intact during investigation; do not wipe broadly.
6. Monitor source QPS as V1.1 L1/L2 caches warm or re-populate.
7. Verify response revisions, tenant/currency scopes, and commit outcomes.
8. Retire V2 keys only once the rollback window ends and namespace ownership is confirmed.

### 17.3. Never Roll Back via `FLUSHALL`

Redis may host sessions, idempotency records, locks, or non-cache state. `FLUSHALL` destroys non-regenerable data and sparks DB stampedes. Clean up strictly by owned namespace/key under quotas and verification.

### 17.4. App Rollback Differs from Source Schema Rollback

If V2 altered DB schemas or business semantics, reverting container images to V1 does not roll back the DB migration. Use expand-contract for DB schemas, maintain compatibility windows, and separate app rollbacks from schema rollbacks.

## 18. Step 13 — Testing Mixed Versions and Schema Compatibility

### 18.1. Mandatory Test Matrix

| Writer | Reader | Test | Expected Outcome |
| --- | --- | --- | --- |
| V1 | V1.1 | V1 JSON, V1 key | Decodes and scopes cleanly |
| V1 | V2 strict | V1 payload lacking epoch | Rejects / authoritative reload |
| V1.1 | V1.1 | V1 write/read | Revision guard works |
| V2 | V2 | V2 JSON, V2 key | Decodes `schemaVersion=2` |
| V2 | V1.1 | V2 keyspace | V1.1 never misreads it |
| V2 | Legacy V1 | Mixed deploy | Disallowed while unguarded old readers exist |
| V1.1 writer | V2 reader | Source revision/event | V2 validation rejects stale V2 cache |
| V2 writer | V1.1 reader | Event/floor + V1 namespace | V1.1 rejects candidates below contract |
| Corrupt bytes | V1.1/V2 | Decode error | Never treated as `NOT_FOUND` |
| Wrong tenant/currency | V1.1/V2 | Key/value mismatch | Rejects |
| Old epoch | V2 | Epoch transition | Reconciles rather than comparing raw revisions |
| Late loader | V2 | Writes older candidate past floor | Atomic publish rejects |

### 18.2. Unit Tests for Keys and Codec

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PriceKeysTest {
    @Test
    void v1RejectsUnsupportedCurrency() {
        PriceKey usd = new PriceKey("tenant-A", "SKU-42", "USD");
        assertThrows(
            IllegalArgumentException.class,
            () -> PriceKeys.v1(usd)
        );
    }

    @Test
    void v2SeparatesCurrencyVariants() {
        PriceKey vnd = new PriceKey("tenant-A", "SKU-42", "VND");
        PriceKey usd = new PriceKey("tenant-A", "SKU-42", "USD");
        assertNotEquals(PriceKeys.v2(vnd), PriceKeys.v2(usd));
    }

    @Test
    void v2SeparatesTenants() {
        PriceKey a = new PriceKey("tenant-A", "SKU-42", "VND");
        PriceKey b = new PriceKey("tenant-B", "SKU-42", "VND");
        assertNotEquals(PriceKeys.v2(a), PriceKeys.v2(b));
    }
}
```

These test key isolation. Add codec tests for legacy JSON, V2 JSON, unknown schema versions, missing required fields, malformed JSON, numeric precision, and timestamp parsing.

### 18.3. Testcontainers Redis Integration Skeleton

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class CacheSchemaMigrationIT {
    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add("spring.data.redis.port",
            () -> REDIS.getMappedPort(6379));
    }

    @Autowired StringRedisTemplate redis;

    @Test
    void keepsV1AndV2NamespacesSeparate() {
        PriceKey key = new PriceKey(
            "tenant-A", "SKU-42", "VND");
        String suffix = UUID.randomUUID().toString();
        String v1Key = PriceKeys.v1(key) + ":" + suffix;
        String v2Key = PriceKeys.v2(key) + ":" + suffix;

        try {
            redis.opsForValue().set(
                v1Key, "{\"revision\":41}", Duration.ofSeconds(30));
            redis.opsForValue().set(
                v2Key, "{\"schemaVersion\":2,\"sourceRevision\":42}",
                Duration.ofSeconds(30));

            assertEquals("{\"revision\":41}",
                redis.opsForValue().get(v1Key));
            assertEquals(
                "{\"schemaVersion\":2,\"sourceRevision\":42}",
                redis.opsForValue().get(v2Key));
            assertNotEquals(v1Key, v2Key);
        } finally {
            redis.delete(v1Key);
            redis.delete(v2Key);
        }
    }
}
```

Standalone Redis integration skeleton proving keyspace isolation and basic Redis connectivity. It **does not** prove mixed app-version behavior, Redis Cluster hash slots, Sentinel failover, or production security. Tests require a Docker/container runtime and real Spring test wiring; pin/approve container images in CI.

### 18.4. Two-Instance Compatibility Test

An integration harness starts V1.1 and V2 on separate ports sharing test Redis and test DB while keeping independent Caffeine L1s. Test:

1. V1.1 writes V1 revision 41.
2. V2 reads V2 namespace: misses and loads source, refusing to promote epoch-less V1 payloads.
3. Writer commits revision 42 and inserts outbox row.
4. Dispatcher emits event 42.
5. V1.1 invalidates V1/local L1; V2 invalidates V2/local L1 and advances floor.
6. Both V1.1 strict reads and V2 strict reads meet contract.
7. Stop V2 canary; V1.1 continues serving without reading V2 bytes.

### 18.5. Delayed Events and Missed-Event Pod Tests

Hold the outbox consumer, commit revision 42, and read while caches hold revision 41. Strict paths must reject/validate source; previews stay stale only if policy permits. Next stop one pod while events emit, restart it, and confirm catch-up/reconciliation runs before serving local cache.

### 18.6. Commit-Boundary TOCTOU Test

```text
Checkout reads quote revision=41.
Writer commits revision=42.
Checkout attempts order commit with expected revision=41.
Expected: conditional write rejects, or transaction detects conflict.
Order must be requoted/retried or fail safely.
```

Never stop testing at "GET cache returned the right revision"; what matters is whether order commits reject outdated quotes.

## 19. Step 14 — Measuring the Migration Instead of Watching Green Deploy Status

### 19.1. Minimum Metrics

```text
cache_requests_total{app_version,region,tier,outcome}
cache_schema_decode_failures_total{app_version,schema}
cache_schema_mismatch_total{reader_version,writer_schema}
cache_version_mismatch_detected_total{app_version,region}
cache_version_mismatch_rejected_total{app_version,region}
cache_version_mismatch_served_total{domain}
cache_verification_unknown_total{domain,reason}
cache_snapshot_age_seconds{app_version,region}
cache_invalidation_lag_seconds{event_type}
cache_oldest_pending_event_age_seconds
cache_l1_size{app_version}
cache_l1_evictions_total{app_version}
redis_command_duration_seconds{app_version,command}
source_load_total{app_version,dependency}
source_load_duration_seconds{app_version,dependency}
```

Illustrative custom metrics. Clearly state whether counters increment per candidate or per request; keep SKU, tenant ID, and full keys out of labels for cardinality and privacy.

### 19.2. Comparing V1.1 and V2 on Equal Traffic Cohorts

| Metric | V1.1 | V2 | How to Read |
| --- | --- | --- | --- |
| L1 hit ratio | Measure separately | Measure separately | L1 states differ across pods |
| Redis hit ratio | Measure separately | Measure separately | V2 namespace may start cold |
| Decode errors | By V1 schema | By V2 schema | Separate mismatches from corruption |
| Source QPS | By app version | By app version | Aggregate DB remains the gate |
| p95/p99 | By endpoint/cohort | By endpoint/cohort | Never compare mismatched traffic mixes |
| Version rejects | Rejected candidates | Rejected candidates | Not the same as stale responses served |
| Verification unknown | Missing reference | Missing reference | Dropping coverage must alert |
| Event lag | Shared event stream | Shared event stream | Watch oldest pending age |

### 19.3. Illustrative PromQL Queries

Decode error rate per response attempt:

```promql
sum(rate(cache_schema_decode_failures_total{
  app_version="v2"
}[5m]))
/
clamp_min(
  sum(rate(cache_requests_total{
    app_version="v2"
  }[5m])),
  1e-9
)
```

Source load by app version:

```promql
sum by (app_version) (
  rate(source_load_total{dependency="pricing-db"}[5m])
)
```

Oldest pending outbox event age:

```promql
max(cache_oldest_pending_event_age_seconds)
```

Queries must match real exporter metric/label names. Decode failures per lookup can exceed request failure rates if one request checks multiple tiers; track request-level outcome metrics for true user impact.

### 19.4. Never Declare "V2 Is Better" on Hit Ratio Alone

V2 might hit 99% while serving wrong revisions; V1.1 might hit lower while validating authoritatively. Evaluate correctness, freshness coverage, latency, source load, and error budgets together.

### 19.5. Verify Metrics Do Not Vanish Across App Versions

Confirm scrape targets, metric names, labels, and alert selectors match both V1.1 and V2. Missing metrics do not mean zero errors. When exporter/label schemas change, prepare bridged dashboards or verified new panels before starting the canary.

## 20. Step 15 — Fault Injection and Expected Behavior

| Fault | Injected Error | Expected Outcome |
| --- | --- | --- |
| Corrupt V1 JSON | Write malformed bytes into V1 key | Separate decode error; bounded source fallback |
| Unknown V2 schemaVersion | Write `schemaVersion=3` | V2 rejects; refuses to parse as V2 |
| V1 key missing tenant | Seed payload lacking scope | Rejects; never assumes default tenant |
| Currency mismatch | V2 USD key holding VND payload | Rejects |
| Missing V2 floor | Delete floor key in lab Redis | Unknown/reconcile; never blind-publish strict |
| Duplicate event | Emit revision 42 twice | Idempotent |
| Out-of-order event | Emit 43 then 42 | Floor does not regress |
| Delayed event | Hold consumer after DB commit | Strict path never serves known-bad |
| Offline pod | Stop one bridge pod during event | Catches up/reconciles before strict use |
| Late loader | Pause rev 41 loader, commit 42, resume | Conditional publish rejects |
| Redis timeout | Drop connection or proxy timeout | Unknown/error; never negative-cached |
| Slow DB | Delay authoritative reads | Deadlines/bulkheads; strict path never fakes fresh |
| Redis failover | Test matching topology | Bounded reconnect, floor reconciled |
| L1 cold start | Restart multiple test pods | Source load stays inside budget |
| Rollback | Stop V2 after V2 writes | V1.1 reads V1 namespace, never parses V2 bytes |

### 20.1. Faults Must Stay Contained

Use only lab/test Redis namespaces. Never execute `FLUSHALL` on shared Redis. Bound keyspaces and containers when testing evictions. With Testcontainers, clean up test-created keys rather than assuming context shutdown wipes Redis data.

### 20.2. Standalone Redis Does Not Replace Cluster/Sentinel Tests

Standalone lab Redis verifies serializers, TTLs, namespaces, and single-slot scripts. If production uses Cluster, test hash slots, `MOVED`/`ASK`, topology refresh, and multi-key slot co-location. If Sentinel, test primary failover/discovery. Never extrapolate topology readiness from `PING`.

## 21. Step 16 — Handling Real Migration Failures

### 21.1. Decode Failures Climb While HTTP 200 Stays Green

V2 may be catching decode errors and falling back to the DB—avoiding wrong payloads while driving up source QPS. Separate decode failures, fallbacks, source load, and final responses; pause canary expansion if capacity headroom shrinks.

### 21.2. Persistently Low V2 Hit Ratio

Inspect key cardinality, prefix mismatches, TTLs, key builders, tenant/currency variants, overly broad invalidation, and warmup quotas. Never weaken freshness TTLs or strip key dimensions just to push hit ratios up.

### 21.3. V1.1 Still Serves Old Revisions After Events

Check which pod missed events, local floors, consumer offsets, V1 payload revisions, `minRevision` tokens, and source authority. Strict paths must reject/reload—never close the incident just by calling Redis `DEL`.

### 21.4. V2 Caches Newer Values While Floor Lags

If a V2 candidate comes from an authoritative snapshot while floor events lag, the cached value may outpace the known floor. Still, a lagging floor never proves a value is the absolute latest. Strict readers check authority; bounded previews follow approved policies.

### 21.5. Rollback Causes V1.1 to Return Old Data

The older namespace may have missed invalidations while V2 handled traffic. Reconcile from outbox/source and verify revisions before returning. Never equate "V1.1 decoded cleanly" with "fresh."

### 21.6. DB Overload After Namespace Switch

Pause traffic expansion, engage admission control, cap distinct-key loads, prioritize strict commands per business policy, and throttle/defer preview warm-ups. Never turn on stale-if-error for strict endpoints as an emergency patch.

## 22. Complete Lab Script: Checkpoint by Checkpoint

### Checkpoint A — V1 Baseline

1. Start lab Redis and test database.
2. Run V1 instance, seed a `VND` price for `tenant-A`/`SKU-42`, revision 41.
3. Call preview API repeatedly to observe L1/L2 hits.
4. Record baseline p95/p99, L1 hit, Redis hit, source QPS, and Redis memory.
5. Verify V1 key has TTL and accurate tenant/currency payload.

**Pass when:** V1 returns accurate data, keys isolate properly, and metrics emit. Do not claim strict freshness if V1 lacks guards.

### Checkpoint B — Deploy V1.1 Bridge

1. Deploy V1.1 to a fraction of traffic.
2. Confirm V1.1 still reads V1 payloads.
3. Enable revision guards and read-your-writes tokens.
4. Emit revision 42 event and verify V1.1 invalidates L1/L2 properly.
5. Stop one V1.1 pod while events emit, restart it, and verify catch-up.
6. Drain unguarded legacy V1.

**Pass when:** zero unguarded strict readers remain; bridge distinguishes V1 preview from strict reads without inventing epochs.

### Checkpoint C — Deploy V2 Canary

1. Launch V2 using its dedicated V2 keyspace.
2. On V2 miss, refuse to promote epoch-less V1 payloads; load authoritative snapshots.
3. Seed/test V2 `schemaVersion=2` verifying currency/revision/epoch.
4. Test Lua conditional publish with an active floor.
5. Inject a stale loader and verify candidates below floor are rejected.
6. Route a small canary cohort and inspect metrics.

**Pass when:** V2 never misparses V1 bytes, source QPS fits budget, zero scope/version leaks occur, and rollback to V1.1 remains viable.

### Checkpoint D — Mixed-Version Writes

1. V1.1 writer commits source revision 43 and writes V1 key.
2. Outbox emits event 43; V2 invalidates V2 key / updates floor.
3. V2 writer commits revision 44 and writes V2 key.
4. Outbox emits event 44; V1.1 invalidates V1 key / updates local guard.
5. Send duplicate and out-of-order events.
6. Verify each reader parses only its own schema and strict paths satisfy contracts.

**Pass when:** floors never regress, namespaces stay schema-clean, and neither reader returns known-bad data.

### Checkpoint E — Rollback Rehearsal

1. Drive V2 traffic and populate V2 entries.
2. Halt canary expansion and disable V2 writes.
3. Route back to V1.1 bridge.
4. Confirm V1.1 ignores V2 keyspace and still validates V1 candidates.
5. Reconcile events/floors and monitor DB source load.
6. Retain V2 namespace for investigation; clean up only after the rollback window closes.

**Pass when:** app rollback triggers zero schema decode errors, serves no contract-violating stale data, and keeps DB inside capacity.

## 23. Extended Exercises and Deliverables

### Exercise 1 — Additive Schema

Create V2.1 adding optional `displayLabel` without altering V1 semantics. Test shared namespace with old and new readers.

Requirements:

- Prove V1 ignores the new field safely;
- V2.1 parses V1 payloads when the optional field is absent;
- Default values never alter business meaning;
- Include byte fixtures from the V1 serializer.

### Exercise 2 — Breaking Schema

Change currency/amount semantics and source epoch. Use versioned namespaces. Prove V2 never promotes V1 values lacking evidence.

### Exercise 3 — Event Lag

Hold the outbox consumer for 10 seconds during tests. Send strict reads with `minRevision` newer than the cache. Measure rejections, source fallbacks, and response outcomes.

### Exercise 4 — Late Loader

Latch an older-revision loader before publish. Commit a newer revision, advance the floor, and release the loader. Prove Lua/CAS blocks regression.

### Exercise 5 — Cold Cache Capacity

Create hot keys plus long-tail keys. Measure source QPS with an empty V2 namespace, then apply single-flight + global bulkheads + warmup quotas. Compare p99 and DB pool waits.

### Exercise 6 — Rollback After Writes

Let V2 write V2 payloads, then route traffic back to V1. Prove V1.1 bridge reads only the V1 namespace, strict paths still enforce evidence, and V2 data remains preserved for forward-fixes.

### Deliverables

| Artifact | Contents |
| --- | --- |
| Schema contract | V1/V2 fields, semantics, required/optional |
| Key map | V1/V2/floor keys, tenant/currency scopes |
| Compatibility matrix | Producer–reader combinations |
| Rollout plan | Bridge, canary, expansion, retirement |
| Test report | Unit, Redis integration, mixed-version, race/fault |
| Metrics snapshot | Hit/miss, decode, mismatch, source QPS, p95/p99 |
| Rollback record | Rehearsal results and non-rollbackable conditions |

Never include production payloads/PII in lab deliverables; use synthetic fixtures.

## 24. Short Runbook for V1 → V2 Migration

### 24.1. When V2 Decode Errors Rise

```text
Check:
  schemaVersion and actual bytes
  writer app version and cache key namespace
  serializer configuration and DTO field changes
  unknown/missing fields and timestamp/number formats
  whether errors are silently mapped to misses

Action:
  pause canary expansion
  keep V2 strict path from using invalid candidate
  bound source fallback
  retain old namespace for rollback/analysis
```

### 24.2. When Stale Mismatches Rise

```text
Check:
  source epoch/revision
  outbox oldest pending age and consumer lag
  floor state and persistence after failover
  Caffeine local state per pod
  late loader / conditional publish results
  replica lag and authoritative reference

Action:
  reject known-bad candidates
  reconcile floor/events from durable source
  do not reset loadedAt/freshUntil
  verify final response and commit outcome
```

### 24.3. When DB Source QPS Spikes

```text
Check:
  L1/L2 hit ratios by app version
  namespace coldness and key cardinality
  retry amplification and distinct-key misses
  pool wait, active queries and DB p99
  warm-up concurrency and single-flight effectiveness

Action:
  stop rollout/warm-up increase
  enforce global bulkhead and rate limits
  shed non-critical preview work if approved
  keep strict contract; do not silently serve known-bad
```

### 24.4. During Rollback

```text
1. Pause V2 traffic increase and stop V2 writes.
2. Route to V1.1 bridge, never to unguarded V1.
3. Reconcile outbox/floor and verify V1 revision.
4. Keep V2 keyspace; do not FLUSHALL.
5. Watch source load while L1/L2 refill.
6. Confirm tenant/currency/version correctness before closing.
```

## 25. Acceptance Checklist

### 25.1. Schemas and Keys

- [ ] V1/V2 DTOs and `schemaVersion` defined.
- [ ] Required/optional fields and migration semantics reviewed.
- [ ] Tenant, product, currency, environment, and region scopes collision-free.
- [ ] V1 payloads lacking epoch never auto-promote to strict V2.
- [ ] V1/V2 keyspaces separated when schemas/semantics break compatibility.
- [ ] Serializer errors classified distinctly, never mapped to `NOT_FOUND`.

### 25.2. Compatibility and Rollout

- [ ] V1.1 bridge deployed before enabling V2 writes.
- [ ] Zero unguarded legacy readers on strict traffic.
- [ ] Producer–reader matrix tested across all coexisting/rollback combinations.
- [ ] Feature flags have owners, safe defaults, and rollback semantics.
- [ ] Canaries cover representative tenant/currency/hot-key cohorts.
- [ ] Gates check correctness, freshness, capacity, performance, and telemetry.
- [ ] Compatibility window remains open until rollback decisions finish.

### 25.3. Cache Correctness

- [ ] Both Caffeine L1 and Redis L2 validated on every read path.
- [ ] Outbox events invalidate exact V1/V2 variants.
- [ ] Floors advance monotonically within epoch; duplicate/out-of-order events handled.
- [ ] Missing/lost floors treated as unknown.
- [ ] Conditional publishing blocks stale loaders from overwriting backward.
- [ ] TTLs/`loadedAt` never reset hard freshness.
- [ ] Strict checkout verifies at authoritative commit boundaries.

### 25.4. Performance and Operations

- [ ] Cold-namespace source QPS estimated and load-tested.
- [ ] Single-flight, global bulkheads, rate limits, and warm-up quotas bounded.
- [ ] Redis memory/evictions, DB pool wait, and p95/p99 monitored.
- [ ] Metrics separate decode failures and mismatch detected/rejected/served/unknown.
- [ ] Tested against real Redis; Cluster/Sentinel tested separately when topology requires.
- [ ] Rollback rehearsed after V2 writes data.
- [ ] Namespace cleanup scoped and source-load budgeted.

## 26. Self-Check Questions

**Q1.** Why shouldn't V2 payloads be written under V1 keys while old readers still run?

**Q2.** When is sharing the same namespace with an additive schema viable?

**Q3.** Why must V2 never assign a default `sourceEpoch` when reading V1 payloads?

**Q4.** What problem does the V1.1 compatibility bridge solve?

**Q5.** Why must unguarded V1 readers drain before enabling V2 writes?

**Q6.** Does Redis `DEL` remove Caffeine entries across all pods?

**Q7.** Why don't outbox events replace strict read guards?

**Q8.** Is a revision floor the authoritative latest, or a known lower bound?

**Q9.** Why does Lua conditional publish require floor and cache keys in the same Redis Cluster hash slot?

**Q10.** What does return `-1` mean in the illustrative script?

**Q11.** Why does the script reject candidates when the floor is absent?

**Q12.** When can V2 fall back to reading V1?

**Q13.** Why do V1 payloads carry revisions yet still lack sufficient evidence for strict V2 use?

**Q14.** Why must V2 cache keys include currency?

**Q15.** Can `loadedAt` replace `sourceCommittedAt`?

**Q16.** From what timestamp should V2 `freshUntil` be computed in this lab?

**Q17.** Why doesn't a high cache hit ratio prove migration success?

**Q18.** When the V2 namespace starts cold, how does source QPS change?

**Q19.** Is single-flight enough to cap thousands of distinct-key misses?

**Q20.** Why must warm-ups obey quotas?

**Q21.** Why can't rolling back V2 to V1 consist solely of swapping container images?

**Q22.** Should the V2 keyspace be deleted immediately upon rollback?

**Q23.** Why don't standalone Redis tests prove Redis Cluster script behavior?

**Q24.** How do you test old-reader/new-writer compatibility?

**Q25.** If V1.1 misses events while offline, what must happen before reusing local caches?

**Q26.** Event revision 43 arrives before 42. What must the floor hold?

**Q27.** Why must checkout validate quote revisions at commit time?

**Q28.** Decode failures climb while HTTP 200 stays flat. Is it safe to expand the canary?

**Q29.** Why track oldest pending event age alongside event lag histograms?

**Q30.** Which conditions allow closing the rollback window and cleaning up the V1 namespace?

### Suggested Answers

1. V1 parsers/semantics may break on V2 bytes or silently ignore critical new fields.
2. When new fields are genuinely optional/additive, old readers ignore them safely, and old semantics hold—still verified by byte-level compatibility tests.
3. Epoch identifies source generation; fabricating defaults breaks revision comparisons across generations.
4. Adds revision/event guards and catch-up before V2 writes run alongside older readers.
5. Legacy V1 returns cache hits unchecked, so asynchronous events cannot protect strict paths.
6. No; Caffeine is independent per-JVM local state.
7. Outbox delivery is asynchronous; requests can arrive before consumers apply invalidations.
8. A known lower bound, not authoritative latest.
9. Redis Cluster executes multi-key scripts only when all keys map to the exact same slot.
10. Floor missing/insufficient evidence; caller must reconcile instead of publishing strict candidates.
11. Because you cannot prove the candidate isn't older than an already-committed revision whose floor was lost.
12. When scope, units, semantics, epoch, and freshness are all verified; lacking evidence, strict paths reload from the source.
13. Revisions lack epoch and freshness timestamps; they could belong to another generation or be expired.
14. One SKU can carry distinct prices per currency; omitting currency mixes variants.
15. No; `loadedAt` marks read time, whereas `sourceCommittedAt` marks when the source committed the snapshot.
16. From `sourceCommittedAt` per policy—never reset from migration time.
17. Hit ratio never verifies tenant/currency correctness, revisions, freshness, or authorization.
18. L2 hit drops to 0, sending L1 misses down to the source and multiplying QPS severalfold.
19. No; single-flight coalesces same-key calls; distinct keys need global bulkheads/rate limits.
20. So warmups never consume all DB headroom and trigger overloads.
21. V1 cannot read V2 schemas/keys; the old namespace may be stale, and L1s carry independent state.
2. No; keep it during the rollback window/investigation, cleaning up only after ownership and source budgets are confirmed.
23. Standalone lacks Cluster hash-slot routing, redirects, and topology failover behaviors.
24. Run real V1.1/V2 instances or contract fixtures testing old-writer/new-reader and new-writer/old-reader across supported coexistence paths.
25. Replay/reconcile events/floors and verify strict paths before trusting local candidates.
26. Hold floor at 43; never drop it to 42.
27. Another writer may commit updates after cache reads; commits must reject stale quotes/revisions.
28. No. DB fallback can mask decode errors while overloading the source; pause and inspect capacity/compatibility.
29. Histograms reflect only applied events; pending backlogs can stall silently without adding histogram samples.
30. V2 holds steady past the rollback window, zero legacy readers remain, correctness/metrics pass, rollback is no longer needed, and cleanup runs under budgets.

## 27. Expected Outcomes and Criteria to Close Migration

A migration is complete when:

1. V2 schema and key namespace serve consistently across 100% of cutover traffic.
2. Zero unguarded V1 readers or legacy writers remain able to pollute V2 keyspaces.
3. The V1.1 compatibility window is formally closed by an owner; rollbacks no longer rely on the V1 namespace.
4. Outbox/floors/invalidations are reconciled with backlogs inside budget.
5. V2 readers enforce scope, schema, epoch, revision, and hard freshness across all appropriate read paths.
6. Checkout/critical commands verify quotes/revisions at transaction boundaries.
7. Source QPS, Redis memory, L1/L2 hits, p95/p99, and error rates remain stable across real workload/TTL cycles.
8. Legacy keys clean up under quotas once confirmed unused by any reader.

```mermaid
flowchart TD
    A["V1 baseline"] --> B["V1.1 bridge everywhere"]
    B --> C["Drain unguarded V1"]
    C --> D["V2 canary: separate schema/keyspace"]
    D --> E{"Correctness + freshness + capacity pass?"}
    E -->|No| F["Pause and rollback to V1.1"]
    E -->|Yes| G["Progressive V2 rollout"]
    G --> H["Observe through rollback window"]
    H --> I{"All readers/writers V2 and gates stable?"}
    I -->|No| F
    I -->|Yes| J["Retire V1.1 compatibility"]
    J --> K["Selective old-key cleanup"]
```

Never close a migration solely because all V2 pods report Ready. Confirm keyspaces, event delivery, source capacity, and response semantics after caches cycle through real traffic.

**Core principle:** when two versions coexist with differing cache schemas, separate breaking schemas/keyspaces, deploy a compatibility bridge first to guard older readers, coordinate invalidation across all namespaces, and verify revisions wherever business rules demand. Rolling deployments stay safe only when every producer–reader pair is explicitly supported or blocked; rollbacks succeed only when legacy readers never have to parse newer bytes and older data is re-verified before serving.
