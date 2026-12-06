# Planning a Rollback When Keys or Serializers Change

> **Course Module:** DATA_CACHING · **Chapter:** Operations

A Spring Boot service looks up course details through Caffeine L1 and Redis L2. The old release uses Redis key `course-detail:v4:t17:id735:vi` and a JSON value representing `CourseViewV4`. The new release changes the key to `course-detail:v5:tenant17:course735:locale=vi:projection=public`, renames `priceCents` to `priceMinorUnits`, and switches the serializer to an envelope carrying `schemaVersion`, `sourceRevision`, and load timestamp. Canary looks good, so the team ramps rollout to 60%. However, a wrong serializer option makes 25% of new keys undecodable. The team rolls back the application to the old build, only to discover Redis holds values the old build cannot understand, L1 in some JVMs still holds stale data, and invalidation events only handle the v5 namespace. What seemed like a cache hit ratio issue turns into a freshness, source load, and data safety incident.

**Rolling back code does not mean rolling back cache state.** Cache keys, serialized values, TTLs, generations, Caffeine local state, and invalidation events have lifecycles independent of the deployment artifact. When a build is downgraded, existing data versions in Redis **do not revert automatically**; database data must also never be altered by a cache-only rollback action.

This lesson belongs to the **DATA_CACHING** module: designing caches to reduce latency and source load while controlling correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede protection, distributed caching, and applying Caffeine, Redis, and Spring Cache. The focus here is building a **deployment, fault-detection, decision, and safe rollback plan** when *key schema* or *value serializer* changes, including while multiple application versions run concurrently.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish changing **cache key identity**, **cache namespace**, **value schema**, **serialization format**, **codec configuration**, and **business source schema**.
2. Build a **reader/writer compatibility matrix** across application builds and cached data to choose cutover, dual-read, dual-write, or versioned namespaces.
3. Define rollback target, rollback window, abort criteria, RTO/RPO in appropriate terms, freshness budgets, and source capacity.
4. Design keys with **namespace/schema version, tenant, locale, projection, filters, and generation** without collisions or PII leaks.
5. Use envelopes with `formatVersion`, `sourceRevision`, `loadedAt`, and `hardExpiresAt` to select valid values without resetting data age on migration.
6. Organize gradual rollouts and rollbacks via feature flags/an independent control plane, ensuring old/new code runs concurrently without misreading formats.
7. Coordinate Caffeine L1, Redis L2, Spring Cache, invalidation outboxes, and Redis Cluster when two namespaces coexist temporarily.
8. Prevent stale-fill, out-of-order invalidation, replica lag, and cache stampedes during cutover/rollback.
9. Build verifiable dashboards, canaries, rollback gates, contract tests, and fault-injection cases.
10. Author a runbook covering *who decides, when to roll back, what to roll back, how to protect the source, and how to verify recovery*.

## 2. Risk Model: There Is More State Than the Application Artifact

~~~mermaid
flowchart LR
    Client["HTTP request"] --> A["App version A or B"]
    A --> L1["Caffeine L1: local entries"]
    L1 --> L2["Redis L2: v4/v5 namespaces"]
    L2 --> DB["DB: source of truth"]
    W["Writer + transaction"] --> DB
    W --> O["Outbox / invalidation"]
    O --> L1
    O --> L2
    Flags["Release flags / config"] --> A
~~~

State axes to manage:

| Axis | Example | When rolling back code |
| --- | --- | --- |
| Application version | Spring Boot builds A and B | Can revert to A |
| Key format/namespace | `course:v4` and `course:v5` | Both may remain |
| Value codec | Old generic JSON and new typed JSON envelope | Does not auto-convert |
| Schema compatibility | `CourseViewV4`, `CourseViewV5` | Reader A may not read V5 |
| Cache TTL/hard freshness | Old v4 has 3m left, new v5 has 15m | Do not expire together |
| Caffeine L1 | Deserialized values per JVM | Old/new pods hold different copies |
| Invalidation generation | `category:g31`, `category:g32` | Events/pointers do not roll back |
| Source revision | DB v43 after commit | **Must not revert to v42** just because app rolls back |
| Release flags | Read-v5, write-v5, fallback-v4 | Can flip if control plane works |
| Shared traffic/topology | Redis shards, clients, HPA replicas | Not tied to single-pod state |

**Safe rollback** means shifting *read/write paths* to a compatible combination that preserves permissions, data, and freshness. If the old build cannot read new values or does not know new generations, simply "redeploying the old build" is insufficient.

### 2.1. Goals to Preserve

1. **Correctness:** never return values for the wrong tenant, locale, permission scope, or filter.
2. **Freshness:** never serve a source revision older than the request requires or past the hard deadline.
3. **Availability:** keep the app serving where possible, without bypassing authorization or sending unbounded load to DB.
4. **Consistency:** never let a new or old slow loader overwrite a newer snapshot revision.
5. **Resource safety:** keep Redis memory, DB QPS, cache refills, serializer CPU, and retries bounded.
6. **Recoverability:** be able to halt canary, isolate broken namespaces, and continue reading the source under control.

### 2.2. Do Not Equate Cache Rollback with Database Rollback

If deployment B also **migrated the DB schema**, reverting app to A is only valid if A remains compatible with the current DB. This lesson covers rolling back **cache keys/serializers**, not claiming the system can undo committed transactions or reverse database schemas by wiping Redis. All DB changes need separate expand/contract and backward-compatibility plans.

## 3. Classifying Changes: Different Changes Carry Different Risks

| Change | Example | Main risk | Typical strategy |
| --- | --- | --- | --- |
| Key prefix | `course:v4` → `course:v5` | Cold misses, orphaned old keys | Namespace cutover |
| Key identity | Adding `locale`, `tenantId`, `projection` | Collision/wrong scope if omitted | V5 key factory, tests |
| Key canonicalization | Sorting tags, normalizing query params | Higher misses or query mismatch | Versioned namespace, contract tests |
| Key hash/alias | HMAC secret rotation | Cache misses, shifted distribution | New namespace + bounded transition |
| JSON field rename | `priceCents` → `priceMinorUnits` | Old reader missing field | DTO compatibility/mapping |
| JSON data type | ISO date string → epoch millis | Deserialization failure/wrong meaning | New `formatVersion` + codec |
| Polymorphic serialization | Java typing metadata → explicit type | Type safety/RCE if misconfigured | Bounded allowlist, separate codec |
| Binary serialization | JSON → CBOR/Protobuf | Cannot read old bytes | Versioned key + migration |
| Compression | Plain JSON → compressed payload | Old decoder misreads | Envelope codec marker / namespace |
| Encryption at rest | Plain → encrypted value | Key management, wrong decoder | Separate namespace, key rotation |
| TTL/freshness | 60 s → 600 s | Old data retained too long | Hard deadline policy |
| Event/pointer generation | g42 → g43 | L1 misses events, stale fill | Monotonic revision/fencing |

**Changing default serializer behavior does not always alter the DTO**; a serializer can change how nulls, type metadata, or numbers encode while Java fields stay identical. Conversely, changing a DTO while keeping the codec can break readability. Tests must verify **actual bytes from each version**, not merely compare source-code classes.

## 4. Defining "Successful Rollback" Before Release

A rollback plan cannot just say "if it fails, redeploy A." It needs a *rollback contract*:

~~~text
Rollback target:
  App build A still deploys on current DB schema
  A reads v4 namespace and old codec stably

Correctness:
  tenant/locale/projection never mixed
  hard freshness deadline never exceeded
  no stale permission decisions served after revoke

Resource:
  Redis L2 GET/PUT stay within budget
  DB source read/s increase stays bounded
  new v5 keys have TTL and do not consume unbounded memory

Operations:
  feature flags controlled via reliable control plane
  rollback stops only v5 writers/readers without wiping all Redis
  clear alerts and audit trail for cutover/rollback
~~~

### 4.1. RTO and RPO in a Cache Context

- **RTO (Recovery Time Objective):** target time for the API to return to acceptable service levels after deciding to roll back. Do not claim all cache keys are "restored" within RTO.
- **RPO (Recovery Point Objective):** typically applies to durable storage; since caches rebuild from the source, define **loss of cache warmness**, source load surge, and freshness tolerance instead. Never call cache TTL a database RPO.
- **Freshness budget:** maximum allowed data age per API; distinct from rollback duration.
- **Abort threshold:** concrete p99/error/DB headroom/freshness violation values that require halting the release.

Do not apply one arbitrary threshold to all cache families. Public catalogs tolerating brief staleness have different policies from permissions/sessions/quotas.

### 4.2. Rollback Preconditions

Before deploying B, verify:

~~~text
Can app A still run against the new DB and message schemas?
Is cache namespace v4 still valid and refillable from source?
Do events during the rollback window update/invalidate v4?
Is source capacity sufficient if most v4 keys expired?
Is there a kill switch stopping v5 reads/writes without breaking auth?
Is codec A isolated from encountering unisolated new data?
Is L1 versioned/named distinctly or safely invalidated?
~~~

If any answer is "unknown," rollback may be unviable during an incident; prepare **rollforward/hotfix**, bounded source read-through, or compatibility support prior to cutover.

## 5. Reader/Writer Compatibility Matrix: Deciding Strategy

Notation:

- **A:** old app, producing/reading `K4` + `ValueV4`.
- **B:** new app, with `K5` + `ValueV5`.
- **A+:** release A augmented to safely ignore/read new formats when needed.
- **Readers:** actual pods/workers reading, including crons/prewarmers/event consumers.
- **Writers:** code capable of PUT, refresh, invalidate, or bumping generation.

### 5.1. If Reusing the Same Redis Key While Changing Format

| Reader \ Value | V4 bytes | V5 bytes | Behavior |
| --- | --- | --- | --- |
| A | Readable | Usually uncertain | Can fail deserialization or misinterpret |
| B | Depends on converter | Readable | Cold/error if V4 unsupported |
| A+ | Readable or typed reject | Readable if compatibility implemented | Requires real-byte testing |

Consider reusing the same physical key only when **both A and B can read every value that can appear**; otherwise split namespaces/codec markers. B ignoring unknown JSON fields does not guarantee A understands renamed fields or type changes.

### 5.2. If Splitting Namespaces

| Reader | K4 + ValueV4 | K5 + ValueV5 | Options |
| --- | --- | --- | --- |
| A | Reads/writes | Unused | Rollback can target K4 |
| B | Conditionally readable | Reads/writes | Canary, safe dual-read if needed |
| A+ | Readable | Can understand V5 if supported | Optional bridge release |

Splitting namespaces prevents **reader A from accidentally reading V5 bytes and decoding with codec V4**. Still, it does not automatically solve TTL, invalidation, `sourceVersion`, DB load, Redis memory, or in-flight events.

### 5.3. Other Components Are Also Readers/Writers

Do not inspect only the HTTP service. A system may also include:

~~~text
Spring @Cacheable reader
Prewarm worker / async refresh scheduler
Kafka event consumer invalidating cache
Batch report job and admin task
Redis Lua/Function publish
Caffeine L1 invalidation subscriber
CDN/HTTP cache if response policy depends on backend
Shadow reader / migration verifier
~~~

Every component belongs in the **compatibility matrix** and deployment order. An old worker continuing to publish K4 after B cutover can reintroduce stale entries unless version-fenced.

## 6. Choosing a Strategy: New Namespace, Dual-Read, or Dual-Write?

### 6.1. Safe Default: Versioned Namespace + Lazy Fill

~~~text
Before:
  A reads/writes course:v4:...

Canary:
  B reads/writes course:v5:... (new format)
  A continues course:v4:...

Rollback:
  Route traffic back to A, stop K5 writes/reads
  A reads/fills K4 from authoritative source
~~~

Pros: low risk of mis-decoding, easy isolation of broken namespaces, no in-place modification of old bytes. Cons: **cold-start**, temporary double memory, invalidation across both paths, and sufficient source capacity required.

### 6.2. Dual-Read: Only When Compatibility Is Proven

Pattern:

~~~text
Try K5 -> if valid, serve.
If K5 MISS:
  optionally read K4 -> decode V4 -> validate scope/version/age
  convert semantic DTO -> V5
  publish K5 only if sourceVersion/generation remain valid
If neither valid:
  bounded load authoritative source
~~~

**Never fall back to K4 merely because K5 hit a decode error without alerting/quarantining.** For serializer errors, fallback can cushion user impact, yet you must **distinguish ERROR from MISS**; never mask defects so release B keeps advancing. Use K4 only if the business tolerates its freshness and old keys contain the full request context.

### 6.3. Dual-Write: Costly and Race-Prone

~~~text
source load / domain event
  -> write K4 with serializer V4
  -> write K5 with serializer V5
~~~

Benefit: rollback to A can keep K4 warm. Risks: doubled bytes/network, non-atomic PUT pairs, partial PUT failures, lossy format mappings, post-invalidation stale writes, TTL skew, secret exposure, and races between old and new writers. Do not choose dual-write just because it sounds like "zero downtime"; factor in write amplification and reconciliation.

**For purely derived cache data, accepting a cold cache or budgeted prewarm is usually better than maintaining complex dual-writes.** If business demands instant warm rollback, dual-write can fit with strict policies and full tests.

### 6.4. Shadow-Read

B can read K5/shadow-decode for verification while **never serving** shadow results unverified. Avoid double-loading the source on every request and avoid shadow instrumentation overloading Redis/DB. Record mismatches via **PII-stripped aggregates**, never logging raw V4/V5 payloads.

### 6.5. Do Not Rewrite Keys In-Place by Default

A `RENAME` from K4 to K5 does not convert V4 JSON into V5 JSON; Redis `DUMP/RESTORE` does not upgrade business schemas either. Multi-key or cross-slot Redis Cluster commands also carry constraints; rather than "renaming all of Redis" in production, prefer lazy refill/versioned namespaces by lifecycle.

## 7. Key Schemas Must Be Distinct While Preserving Identity

Key factory example:

~~~text
course-detail:v5:
  tenantAlias=<opaque>
  courseId=<canonical>
  locale=vi-VN
  projection=public
  generation=43
~~~

A physical key can encode into a single-line string like `course-detail:v5:tX:c735:vi-VN:public:g43`. Notice using an alias instead of raw emails or tenant names. Cache key components must reflect **all dimensions that change the result** while avoiding raw sensitive data.

### 7.1. Check Identity Before Performance

| Dimension | If omitted | Test |
| --- | --- | --- |
| Tenant | Cross-tenant data leak | Two tenants, same `courseId` |
| User/audience | Private results shared across permissions | Two principals, different roles |
| Locale/currency | Wrong language/units returned | `vi`/`en`, `VND`/`USD` |
| Projection | Public/private DTOs mixed | Summary/detail |
| Filter/sort/page | Query cache collisions | Deep pages, sort variants |
| Schema version | Reader picks wrong codec | A/B mixed traffic |
| Source revision/generation | Stale fill | Commit v43 after loading v42 |

**Never boost hit ratios by dropping required dimensions.** A wrong key can generate high "hits" while returning wrong data.

### 7.2. Canonicalization Must Be Versioned

~~~text
tags=[2,5] and tags=[5,2] -> same query if tags are a set
sort=popular and default sort=popular -> same query if semantics match
locale=vi and locale=vi-VN -> NOT identical representation by default
different tenantIds -> NEVER merged
~~~

Changing canonicalization changes effective key identity. Never let A and B share a namespace with subtly diverging key functions; use contract tests, versioned namespaces, and measure cold misses.

### 7.3. Redis Cluster Hash Tags

~~~text
course:{tenant17}:v5:c735
course:{tenant17}:v5:c736
~~~

Both keys with `{tenant17}` map to the same Redis hash slot. This may be needed for atomic multi-key protocols, yet creates hot slots for large tenants. When changing prefixes/hash tags in a migration, monitor per-primary skew, not just hit ratios. Never assume renaming keys leaves Redis Cluster distribution unaffected.

### 7.4. Never Use Key Versions as Auth

Knowing K5 or using an HMAC alias does not authorize a client to access a resource. The app must still verify tenant/permissions on every cache hit. Rollbacks must preserve this guard even if v4 code holds older logic.

## 8. Versioned Value Format and Provenance

Distinguish three versions:

1. **Format/codec version:** how bytes are encoded (JSON/CBOR/Protobuf, compression/encryption)?
2. **Business projection schema version:** what fields in the course DTO mean?
3. **Source revision/generation:** which source data version and invalidation scope are current?

These three numbers can advance **independently**. Switching from JSON to CBOR does not make a business record newer; DB revision v43 does not prove the codec is at version 5.

### 8.1. Illustrative Envelope

~~~json
{
  "formatVersion": 2,
  "projectionSchema": "CoursePublicV5",
  "tenantAlias": "t_opaque_17",
  "sourceRevision": 43,
  "generation": 8,
  "loadedAt": "2026-12-05T03:00:00Z",
  "softExpiresAt": "2026-12-05T03:01:00Z",
  "hardExpiresAt": "2026-12-05T03:02:00Z",
  "value": {
    "id": 735,
    "title": "Redis cơ bản",
    "priceMinorUnits": 199000
  }
}
~~~

This is an **example schema**, not a fixed Redis payload. If `formatVersion` sits inside JSON yet the new serializer moves to binary, decoders must know **enough to pick the codec before parsing JSON**: via key namespace, magic bytes, or trusted content-type metadata. You cannot inspect a JSON field inside a blob the reader cannot decode yet.

### 8.2. Envelope Invariants

~~~text
entry.tenantScope == request.authenticatedTenantScope
entry.projection == requestedProjection
entry.schema supported by reader
entry.sourceRevision >= request.requiredMinRevision (if specified)
entry.generation == currentSelectedGeneration
now < entry.hardExpiresAt
entry.loadedAt <= now (+ deliberate clock skew tolerance)
entry.value passes semantic validation
~~~

Never use `hardExpiresAt` alone to ignore permission revocations; an authorization cache may need authoritative epochs/short freshness distinct from public catalogs. If `sourceVersion` is missing or untrustworthy, never mark data "fresh" merely because JSON parsed.

### 8.3. Never Reset Age on V4 → V5

~~~text
T0      V4 source-loadedAt, hardExpiresAt=T0+120s.
T0+90s  B reads K4 and converts V4→V5.
T0+90s  B must NOT set hardExpiresAt=T0+210s.
T0+120s Entry reaches hard age; both B and A must stop serving it.
~~~

Refilling cache from a **converted entry** is not reading the source anew. Keep original `loadedAt`/`sourceRevision` and cap K5's Redis TTL by **remaining lifetime**; if a longer TTL is needed, load/verify the authoritative source per contract.

### 8.4. Physical TTL vs. Logical Hard Deadline

Redis `EXPIRE 120` starts when K5 is PUT. If the value is already 90s old, a fresh 120s TTL keeps Redis holding it past the hard deadline. Apply:

~~~text
physicalTtl = min(configuredCacheTtl, hardExpiresAt - now)
if physicalTtl <= 0 -> do not cache/serve
~~~

Clients must still inspect the envelope or satisfy version/epoch contracts on hits. JVM clocks can drift; check time synchronization and policy tolerances rather than silently relaxing business limits.

### 8.5. Never Trust Client-Supplied Envelopes

Metadata like `sourceRevision` and `tenantAlias` must be produced/verified by the source/application, never taking client JSON payloads as cache envelopes. If an attacker alters a revision field to "promote" freshness, readers could accept invalid data. Validation and authorization remain mandatory even for serialized payloads.

## 9. JSON Backward Compatibility: "Readable" Does Not Mean "Right Meaning"

Example:

V4 semantic shape:

~~~json
{
  "id": 735,
  "priceCents": 19900,
  "currency": "USD"
}
~~~

~~~json
{
  "id": 735,
  "priceMinorUnits": 19900,
  "currency": "USD",
  "displayPrice": "$199.00"
}
~~~

A JSON reader with `ignoreUnknown=true` can ignore `priceMinorUnits` and leave `priceCents=0`, letting code keep running while **computing wrong prices**. Deserialization success **does not imply** semantic compatibility. Enforce explicit mappings and required-field validation.

### 9.1. Forward/Backward Compatibility

- **Backward reader compatibility:** B reads bytes written by A and interprets meaning accurately.
- **Forward reader compatibility:** A reads bytes written by B and interprets meaning accurately.
- **Full mixed-version compatibility:** every running reader can decode data published by every running writer during the transition.

JSON ignores unknown fields, yet does not automatically handle renamed fields, required defaults, enum variants, numeric precision, null-vs-absent, or changed timezones. Binary schema registries likewise check syntax only partially, never guaranteeing semantic compatibility.

### 9.2. Test Boundary Values

~~~text
0 vs missing price vs null
large integers exceeding Java int
double/BigDecimal precision & rounding
timestamp time zones and daylight saving
empty list vs null list
unknown new enum
polymorphic DTO with new subtype
non-ASCII title, escaped characters
serialization compression/cipher metadata mismatch
payload from actual old app build
~~~

Do not treat one clean JSON sample with every field populated as your whole contract test. Tests must use **golden bytes produced by codecs A and B** (verifying provenance/stability), not just calling build B's serializer and deserializer and claiming A support.

### 9.3. Never Use Java Native Deserialization on Arbitrary Data

Never use `ObjectInputStream` or wide Jackson polymorphic default typing to "read any old type." That opens gadget/deserialization vulnerabilities when values are controlled or tampered with. Prefer typed DTOs, allowed schema IDs, payload size/depth limits, and data provenance checks. A rollback plan **must never weaken security** just to rescue decoding.

## 10. Bounded Java Codec Registry

Example interface:

~~~java
public interface CacheValueCodec {
    byte[] encode(CacheEnvelope<?> envelope);
    DecodedEnvelope decode(byte[] bytes) throws CacheDecodeException;
}

public record DecodedEnvelope(
    int formatVersion,
    String projectionSchema,
    long sourceRevision,
    long generation,
    Instant hardExpiresAt,
    Object value
) {}
~~~

This is an **illustrative interface**, not production-ready: implementations should use typed sealed variants or per-projection validated mappers instead of returning arbitrary `Object` to the business layer.

### 10.1. Selecting Codecs by Namespace or Magic Bytes

~~~text
if keyNamespace == course:v4:
    bytes -> V4JsonCodec -> CourseViewV4 -> validate

if keyNamespace == course:v5:
    bytes -> V5EnvelopeCodec -> CourseViewV5 -> validate

unknown namespace/format:
    return UNSUPPORTED_FORMAT
    do not fall back to Java arbitrary-object deserialization
~~~

Never attempt V5 decoding and then brute-force every codec on failure (guessing) over untrusted bytes. Allow only a known codec set with CPU/payload budgets to prevent resource exhaustion.

### 10.2. Standardizing Cache Read Outcomes

~~~java
sealed interface CacheLookupResult<T>
    permits CacheHit, CacheMiss, CacheUnavailable,
            CacheUnsupportedFormat, CacheInvalidEnvelope {}

record CacheHit<T>(T value) implements CacheLookupResult<T> {}
record CacheMiss<T>() implements CacheLookupResult<T> {}
record CacheUnavailable<T>(String errorClass)
    implements CacheLookupResult<T> {}
record CacheUnsupportedFormat<T>(int formatCode)
    implements CacheLookupResult<T> {}
record CacheInvalidEnvelope<T>(String reasonCode)
    implements CacheLookupResult<T> {}
~~~

Java 17+ illustrative records/code, omitting packages/imports and real adapters. **MISS differs from ERROR/UNSUPPORTED_FORMAT/INVALID_ENVELOPE**. An invalid envelope may need eviction/quarantine or bounded source bypass, never turning into `404 Not Found` or caching `null`.

### 10.3. Deserialization Errors Can Trigger a Stampede

If all K5 entries are corrupt, every GET hits a decode error and falls through to DB, spiking DB load. Cache adapters need:

~~~text
bounded Redis timeout/error classifier
per-key single-flight (same scope & revision)
global source bulkhead
short circuit / negative diagnostic cache for known corrupt bytes
safe bypass / reject when source budget exhausted
~~~

Instead of logging raw payloads, log verified `formatVersion`, error taxonomy, family, size bucket, and `traceId`. Never wipe all Redis keys on corruption, since Redis may hold critical session/limiter/lock namespaces.

## 11. Spring Cache: Cache Names and Keys/Codecs Are Part of the Contract

In Spring Cache:

~~~java
@Cacheable(
    cacheNames = "courseDetailV4",
    key = "@courseKeyFactory.v4(#tenantId, #courseId, #locale)"
)
public CourseViewV4 getCourseV4(
        long tenantId, long courseId, String locale) {
    return repository.loadV4(tenantId, courseId, locale);
}
~~~

When switching to B:

~~~java
@Cacheable(
    cacheNames = "courseDetailV5",
    key = "@courseKeyFactory.v5(#tenantId, #courseId, #locale)"
)
public CourseViewV5 getCourseV5(
        long tenantId, long courseId, String locale) {
    return repository.loadV5(tenantId, courseId, locale);
}
~~~

`CourseViewV4/V5` and `repository` are illustrative types. **Different cache names** route to separate codecs/namespaces inside the `CacheManager` when configured properly. Do not change only the annotation name and forget Redis key prefixes, serializers, L1 cache names, TTLs, and invalidation consumers. Also never let both methods serve the same public API by arbitrarily picking between versions without a routing/validation policy.

### 11.1. A Key Factory with a Testable Contract

~~~java
public final class CourseKeyFactory {
    public String v4(long tenantId, long courseId, String locale) {
        return "course-detail:v4:t" + tenantId
             + ":id" + courseId + ":" + normalizeLocale(locale);
    }

    public String v5(long tenantId, long courseId, String locale) {
        return "course-detail:v5:tenant=" + tenantId
             + ":course=" + courseId
             + ":locale=" + normalizeLocale(locale)
             + ":projection=public";
    }

    private String normalizeLocale(String value) {
        return Locale.forLanguageTag(value).toLanguageTag();
    }
}
~~~

This is educational code: validate input `locale`, decide valid defaults, handle tenant aliases/PII, and add source generations and all dimensions affecting the DTO. `tenant=17` may require a keyed alias if tenant IDs are sensitive. For private data, **never** reuse the public key factory assuming auth will separate users.

### 11.2. `RedisCacheManager`/`RedisCacheConfiguration`

Separate serializers/TTLs/prefixes can be configured per cache name. Conceptual example:

~~~java
RedisCacheConfiguration v5Config =
    RedisCacheConfiguration.defaultCacheConfig()
        .computePrefixWith(name -> "lp:" + name + "::")
        .entryTtl(Duration.ofMinutes(2))
        .serializeValuesWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(v5RedisSerializer));

Map<String, RedisCacheConfiguration> byName = Map.of(
    "courseDetailV5", v5Config);

RedisCacheManager manager = RedisCacheManager.builder(connectionFactory)
    .withInitialCacheConfigurations(byName)
    .build();
~~~

This is an **illustrative configuration skeleton** per Spring Data Redis APIs, assuming `v5RedisSerializer`/`connectionFactory` are initialized with full imports. V4 can live in another `CacheManager` or a registry with its own prefix/codec. If `computePrefixWith` includes `name`, the physical key includes both `courseDetailV5::` and the key expression; verify **physical key output** to avoid duplicate version prefixes or accidental namespace collisions.

### 11.3. Caffeine L1 and Redis L2 Do Not Auto-Compose into a Pipeline

`CompositeCacheManager` normally looks up a cache by name across a list of managers; it does not implement `Caffeine → Redis → DB` read-through. For multi-level caching, build an **explicit Cache port/decorator** controlling hits/misses/errors/codecs, invalidation, and rollback. If code uses `@Cacheable` on a `RedisCacheManager`, Caffeine L1 must be integrated deliberately, never assumed to exist automatically.

### 11.4. Self-Invocation Can Mask Regressions

A `this.getCourseV5(...)` call within the same bean in proxy mode bypasses `@Cacheable`. When testing migrations, invoke through the Spring bean/proxy from the application context; instantiating the service via `new` does not prove cache names/serializers took effect. Integration tests must exercise real Spring wiring.

### 11.5. `CacheErrorHandler` and Rollback Policy

`CacheErrorHandler` can distinguish GET/PUT/EVICT/CLEAR; never swallow all errors without metrics/fallbacks. In particular, **EVICT failing after DB commit** does not mean the DB transaction rolled back. If the writer committed and v4/v5 invalidation failed, rely on outboxes/durable intents and freshness fences rather than returning HTTP 503 and causing clients to retry an already-committed write.

## 12. Explicit Cache Port for Conditional Dual-Read

For complex rollouts, explicit service logic is easier to review than annotations:

~~~java
public record CacheReadRequest(
    long tenantId,
    long courseId,
    Locale locale,
    Long requiredMinRevision
) {}

public interface VersionedCourseCache {
    CacheLookupResult<CourseViewV5> readV5(CacheReadRequest req);
    CacheLookupResult<CourseViewV4> readV4(CacheReadRequest req);
    void putV5IfCurrent(CacheReadRequest req,
                        CourseViewV5 value, long sourceRevision);
}

public interface AuthoritativeCourseSource {
    CourseSnapshot loadAtLeast(CacheReadRequest req);
}
~~~

`CacheLookupResult` is the typed outcome from Section 10; `CourseSnapshot`/`CourseViewV4/V5` are application DTOs. A service can run a state machine:

~~~text
authenticate + authorize request
read current generation/revision requirement
if readV5 enabled:
    outcomeV5 = cache.readV5(req)
    if valid HIT: return
    if ERROR/UNSUPPORTED_FORMAT: record and follow approved policy
if legacyReadFallback enabled:
    outcomeV4 = cache.readV4(req)
    if valid HIT and mapping is semantically lossless
       and sourceRevision/generation satisfy request:
         map to V5, optionally PUT V5 conditional
         return
if source budget available:
    load authoritative source, validate minRevision
    put current namespace conditionally
    return
else:
    eligible stale / controlled rejection according to business policy
~~~

**This is pseudocode**; it does not provide distributed CAS, authorization, or rate limiting by itself. `legacyReadFallback` must be time-bounded and enabled only when V4 data remains **in scope/sufficiently fresh**, never turning the legacy cache into a source of truth.

### 12.1. The Source of Truth Protects Correctness

If mapping V4 → V5 lacks information to build an accurate value (e.g., V5 adds `availabilityPolicy` available only from the new release), **do not** invent defaults that alter semantics. Read the source to construct V5 DTOs, accepting bounded cold misses.

### 12.2. Never Let Legacy Fallback Bypass Auth

An old V4 key lacking tenant/permission dimensions cannot serve as fallback for private results even if TTL remains. "Read old to roll back fast" is valid only when **V4's key identity** already includes all required dimensions and snapshots pass current auth/version checks. Otherwise disable fallback.

### 12.3. Cache Errors and Decode Errors Must Be Visible

~~~text
V5 MISS  -> normal source/legacy fallback
V5 ERROR -> operational problem, alert, fallback only if permitted
V5 INVALID_ENVELOPE -> quarantine/invalidate scoped key, do not serve
V5 UNSUPPORTED_FORMAT -> likely version mismatch; rollback/disable path
V4 HIT + expired hard age -> not eligible for serving
~~~

If all errors are swallowed as misses, dashboards report **low cache hit ratio** instead of **serializer incompatibility**; continuing the deploy spreads the outage.

### 12.4. Synchronization Across Both Cache Tiers

If L1 v5 loads values from Redis v4 via an adapter, never just copy the object and reset local TTL. The L1 entry must carry the source's `sourceRevision` and hard deadline; both old and new pods must receive invalidations for the right family/generation. Check `sourceVersion`/hardAge on cache hits whenever business rules demand it.

## 13. Deployment State Machine: Design Rollback In from Day One

~~~mermaid
stateDiagram-v2
    [*] --> PREPARE
    PREPARE --> SHADOW: Contract tests PASS
    SHADOW --> CANARY: Decode/semantic checks PASS
    CANARY --> EXPAND: SLO + correctness PASS
    EXPAND --> STABILIZE: Gradual rollout PASS
    STABILIZE --> RETIRE: Rollback window closed
    SHADOW --> ROLLBACK: Error threshold
    CANARY --> ROLLBACK: Error threshold
    EXPAND --> ROLLBACK: Error threshold
    STABILIZE --> ROLLBACK: Before retirement, if supported
    ROLLBACK --> RECOVER: Freeze new path
    RECOVER --> PREPARE: New corrective release
~~~

These states are a logical workflow; **not** a state machine provided automatically by Spring/Redis. Store runbooks/owners, release markers, and audited flags; if the control plane depends on a failing Redis instance, keep an independent control path or code deploy option to shut off broken paths.

### 13.1. PREPARE — Expand Compatibility Without Shifting Traffic Yet

- Review all A/B key/serializer contracts and golden bytes.
- Define cache families, TTLs, source revisions, event ownership.
- Add format-aware error taxonomy and metrics if absent.
- Verify A still runs against current DB/message schemas.
- Ensure the old namespace remains invalidated throughout the rollback window.
- Benchmark Redis memory/DB source capacity for K4/K5 coexistence.
- Prepare feature flags, canary cohorts, rollback artifacts, and owners.

### 13.2. SHADOW — Real-World Verification Without Serving New Results

On a bounded sample, B builds/reads V5 and compares against authoritative domain projections or verified V4. Record **mismatch class/count**, never logging PII/values. Never duplicate all source queries, since shadow mode itself can create overload.

### 13.3. CANARY — Small Traffic Percentage

For example, 1% public catalog traffic reads/writes V5 while 99% remains on A/K4. Where needed, isolate canary using stable routing over a controlled cohort; do not rely on sticky sessions if pods churn during rollout. Monitor:

~~~text
decode_success_rate_v5
unsupported_format_rate
semantic_mismatch_count
correctness/freshness violations
API p95/p99, 5xx, Redis GET/PUT timeouts
source QPS, pool wait, cache fill rate
Redis memory/eviction/slot skew
outbox/invalidation lag v4 and v5
~~~

### 13.4. EXPAND — Controlled Ramp

~~~text
1% -> 5% -> 20% -> 50% -> 100%
~~~

Percentages are examples, not default policy. Allow sufficient observation samples between steps, verifying source headroom and key/serializer compatibility; never advance on correctness errors even when p99 looks good. Separate **write-v5** and **read-v5** flags if needed to avoid routing new traffic to an unwarmed namespace; exact sequencing depends on strategy and requires rollback gates.

### 13.5. STABILIZE — Wait Out the Rollback Window

Even at 100% B, **do not delete compatibility bridges** while reverting to A remains a requirement. Keep TTL/invalidation protocols running for v4 through the committed window, measuring Redis memory and old consumers. Prepare conditional migration cleanup rather than a concentrated delete.

### 13.6. RETIRE — End Compatibility by Explicit Decision

Remove V4 codecs, old key readers/writers, and dual invalidation only when:

1. Zero A or A+ pods/jobs/consumers need V4.
2. Rollback to A is no longer promised, or a new bridge exists.
3. Old V4 keys expired or were handled per retention and permissions.
4. Old read/write metrics sit at expected thresholds over sufficient observation.
5. Security/privacy and operational owners approve removal.

After `RETIRE`, **rolling back to A may no longer be safe**; runbooks must explicitly note this instead of always listing "redeploy old version."

## 14. How Should Flags Be Separated and Combined?

A logical config:

~~~yaml
cacheMigration:
  courseDetail:
    primaryReadNamespace: v4
    writeNamespace: v4
    legacyReadFallback: false
    shadowDecodeV5Sample: 0.00
    v5TrafficPercent: 0
    allowV4WritesDuringRollbackWindow: true
    enableVersionFence: true
~~~

This is **not** standard Spring Boot config; the fields illustrate a release control mechanism. Never use an ambiguous `cache.enabled=false` flag if disabling cache overloads the source. Validate flag combinations to forbid "reading K4 while writing K5 with no fallback" or "reading V5 with V4 serializer."

### 14.1. Recommended State Table

| Mode | Read path | Write path | Purpose |
| --- | --- | --- | --- |
| `OLD_STABLE` | K4 | K4 | Baseline/rollback |
| `SHADOW` | K4 returns response; V5 verified only | K4; bounded shadow V5 if needed | Verify codecs/mappings |
| `CANARY_V5` | K5, fallback K4 only when allowed | K5; K4 per rollback warmness | Bounded rollout |
| `NEW_STABLE` | K5 | K5 | Serve B |
| `ROLLBACK_OLD` | K4 or bounded source fallback | K4 only with version fence | Restore A |
| `SOURCE_PROTECTED` | Valid cache hits, bounded fallback | Best-effort per policy | Protect source during cold miss storm |

**State does not replace application version compatibility.** If A pods ignore new flags, feature flags only affect B; code rollback must retain a tested A path. In multi-region rollouts, prevent two controllers from writing conflicting flags.

### 14.2. Configurations Also Have Versions/Ownership

A control decision can be recorded:

~~~text
cacheMigrationDecision:
  changeId: CHG-2026-075
  approvedBy: platform-oncall
  rolloutEpoch: 8
  mode: ROLLBACK_OLD
  effectiveAt: 2026-12-05T04:10:00Z
~~~

This is an illustrative audit/logical record containing no secrets or personal data. `rolloutEpoch` catches stale decisions arriving late; the control plane store needs reliable ordered updates. Never use an optional Redis cache as the sole authority for emergency rollback switches while Redis itself is in outage.

## 15. Rollback Is Not One Single Step: Decide by Error Class

| Symptom | Possible cause | First action | Follow-up |
| --- | --- | --- | --- |
| V5 deserialize fails | Format/codec mismatch | Halt ramp, controlled K5 bypass | Roll back read path, fix serializer |
| V5 maps wrong price | Wrong semantic contract | Stop serving V5 immediately | Quarantine namespace, fix source mapping |
| V5 keys create hot Redis slot | Changed hash tag | Halt rollout in affected region | Optimize slot/key policy |
| Source QPS spikes | Cold K5, missing prewarm | Protect DB/bulkhead | Lower V5 traffic, staged warm |
| Redis memory full | K4+K5 coexisting | Evaluate `maxmemory`/eviction | Cut double writes, TTL cleanup |
| Invalidation hits only V5 | Stale V4 on rollback | Stop serving V4 if unverifiable | Restore old invalidation/version gates |
| L1 stale after flag flip | Caffeine local state | Versioned cache names/epoch gates | Safe rolling recycle |
| Redis timeout/failover | Provider outage, not necessarily codec | Circuit breaker/bounded fallback | Never mass-wipe cache |
| Stale permissions | Revocation unpropagated | Fail-safe/authoritative gate | Correctness incident, not simple rollback |

**Rollback triggers must prioritize correctness.** For public data tolerating 60s staleness, higher p99 may allow throttling traffic and re-canarying. For wrong permission decisions, never wait for 1,000 samples before shutting off the unsafe path.

### 15.1. Distinguish Rollback from Rollforward

Rolling back to A is valid when A works with current DB/event schemas, K4 can be refilled/verified, old invalidation works, and source headroom suffices. If A lacks a critical security fix or cannot read the current DB schema, **do not** redeploy A just because it used to be stable. You may need a **rollforward hotfix B'**, disabling K5, bounded authoritative reads, or a temporary bridge reader.

## 16. Invalidation During Two-Version Windows

A successful DB write can change results cached in both K4 **and** K5. If B's event consumer invalidates only K5, A pods after rollback can serve stale K4 even while Redis is healthy. Rollback plans must treat the **write/invalidation protocol** as a first-class contract, not a post-deploy afterthought.

### 16.1. Wrong Timeline

~~~mermaid
sequenceDiagram
    participant W as Writer B
    participant DB as PostgreSQL
    participant E as Event consumer B
    participant R as Redis
    participant A as App A (rollback)
    W->>DB: UPDATE course v43
    DB-->>W: COMMIT
    W->>E: CourseChanged(rev43)
    E->>R: DEL K5 only
    Note over R: K4 still contains v42
    A->>R: GET K4
    R-->>A: v42 HIT
    Note over A: stale read after rollback
~~~

During the rollback window, consumers must invalidate/advance generations for **all namespaces still eligible to serve**, or K4 readers must verify authoritative revisions/epochs on every hit when strong freshness is required. An unscoped global DEL is not a solution.

### 16.2. Outbox Preserves Invalidation Intent

~~~text
BEGIN DB TRANSACTION
  UPDATE course SET source_revision = 43 WHERE id = 735
  INSERT outbox(eventId, tenant, entityId, revision=43,
                affectedDependencyGroups)
COMMIT

Consumer(s):
  dedup event by stable eventId
  apply generation/revision monotonically
  evict or logically invalidate K4 and K5 (where still served)
  notify Caffeine L1 in app A and B
  record pending/retry/lag
~~~

This is pseudocode. Outbox ensures **mutation intent is persisted atomically with the DB transaction**, not that every cache entry deletes instantaneously; monitor lag and freshness contracts. Test duplicate/out-of-order events and consumer restarts.

### 16.3. Prevent Stale Loaders from Filling After Invalidation

~~~text
T0 Loader A read DB revision42, paused.
T1 Writer B commits revision43.
T2 Consumer invalidates K4 and K5 / advances gen8.
T3 Loader A resumes, attempts PUT K4 revision42.
T4 App A (rollback) reads K4.
~~~

If T3 succeeds, T4 can return v42 even though invalidation at T2 succeeded. **Deleting keys alone** does not stop stale fills. Use version/generation fencing on publish paths, immutable versioned keys with a reliable active pointer, or authoritative version checks per SLO. Test races with barriers, never lucky sleeps.

### 16.4. Old Code Does Not Understand New Events

If B renamed event fields, consumer A may fail parsing events upon rollback. Ensure:

- Backward-compatible event schemas during the rollback window.
- A bridge consumer capable of handling both event forms.
- Expand/contract: add optional fields first; remove old ones only after old readers retire.
- Golden event payload tests across both A and B.

Do not test only Redis key/value serializers while ignoring **invalidation message** serializers.

### 16.5. Choosing a New Namespace Does Not Mean Dropping Old Invalidation Immediately

Under **K5 primary, K4 rollback-ready**, even if A carries little traffic, K4 may be read moments after a rollback click. If K4 went un-invalidated for 2 days with a 7-day entry TTL, K4 will be badly stale. Either keep K4 updated/invalidated per policy, or specify that rollback **bypasses K4 and loads the authoritative source**, never trusting old caches for recovery.

## 17. Fencing: Data Versions Never Regress with Code

### 17.1. Comparing Versions on Publish

~~~text
Candidate: sourceRevision=42, generation=7
Current:   sourceRevision=43, generation=8

Candidate must be rejected in the active namespace.
~~~

If rolled-back code A does not recognize new `sourceRevision`s, use an adapter/bridge or isolate K4 completely while preventing A from publishing stale values violating current generation. Never claim `SET NX` saves you: once a key is deleted, `NX` allows **stale fills**.

### 17.2. Redis Atomic Compare Does Not Replace DB Transactions

A Lua script or Redis Function can inspect current generation/values and publish atomically **within one Redis shard/slot** when related keys share a slot. Yet it creates no transaction with PostgreSQL. If the source reads from a lagging replica, a v42 snapshot could receive a current `loadedAt`; checking new TTL alone does not prove freshness.

### 17.3. Monotonic Generations and Rollback

**Application rollback must never decrease business generations.** If a pointer moved from g7 to g8 after a DB commit, rolled-back A must keep using at least g8 or bypass caches A cannot understand. "Setting the generation flag back to g7 to match code A" can resurrect stale keys.

### 17.4. Owner Tokens Are Not Fencing Tokens

A Redis lease with a random owner token supports compare-and-delete on release, yet an old holder can still write after its lease expires. Fencing requires trustworthy monotonic ordering (epoch/revision) at the write target; never treat a random UUID as monotonic. If sequence generators are non-durable across failovers/restores, design recovery never to accept regressed sequences.

## 18. Caffeine L1 and Multi-Version Applications

Caffeine keeps deserialized objects inside **each JVM's** heap. While A and B pods coexist:

~~~text
Pod A1: Caffeine courseDetailV4 -> CourseViewV4 rev42
Pod B1: Caffeine courseDetailV5 -> CourseViewV5 rev43
Pod A2: cold L1; Redis K4 -> may contain v42
Pod B2: cold L1; Redis K5 -> v43
~~~

Rollback does not clear L1 on surviving JVMs. In particular, if a **feature flag switches codecs/namespaces within the same process** while keeping the same cache name, L1 can retain objects from the previous mode and throw `ClassCastException` or semantic mismatches.

### 18.1. Separate Versions for L1 Cache Names

~~~text
courseDetailV4 (Caffeine A)
courseDetailV5 (Caffeine B)
~~~

Separate L1 names or typed cache instances prevent mixing object representations; additionally:

- Configure the right manager/adapter.
- Bound heap and manage old-cache cleanup lifecycles.
- Invalidation subscribers still know both v4/v5 during transition.
- Never retain old L1 data past `hardExpiresAt`.

### 18.2. Rolling Deployments and Traffic Routing

HTTP requests may land on A or B depending on the load balancer. API response schemas must remain client-compatible; never polish Redis codecs while letting A and B return incompatible HTTP payloads. With cohort canary routing, verify retries/failovers that switch cohorts across pods; reads from shared Redis namespaces must remain compatible.

### 18.3. Pod HPA Can Spike Source Load Suddenly

During B rollout, every new pod starts with cold L1. 20 new pods loading hot keys from Redis simultaneously—or hitting DB if K5 is cold—spikes demand. Size source budgets **fleet-wide**, not just per-instance semaphores. On rollback, stopping B pods and launching many A pods creates an identical cold wave.

### 18.4. Never Clear All Caffeine L1s to "Synchronize"

Calling `invalidateAll()` across 100 pods simultaneously sends a massive burst to Redis/DB. When correctness requires it, run family-scoped invalidation by epoch/generation, staged restarts/prewarms, and source load limits. Never treat local eviction as proof all clients observe the current revision.

### 18.5. Heap Dumps When Debugging Serializers

Caffeine can hold personal DTOs/credentials depending on cache family. Heap dumps, logs, and exception traces must be protected as data copies; never paste raw values into shared dashboards/tickets to diagnose serializer bugs.

## 19. Redis Cluster and Memory While Two Namespaces Coexist

### 19.1. Calculating Memory Cost

Suppose pre-migration:

~~~text
K4: 6 million entries × average 1.5 KiB ≈ 8.6 GiB payload
K5: 6 million entries × average 2.2 KiB ≈ 12.6 GiB payload
Combined payload ≈ 21.2 GiB
~~~

Numbers cover **approximate payload only** (6M × KiB), excluding Redis key overhead, allocator fragmentation, replicas, AOF/RDB, network, client buffers, and Caffeine copies. Peak memory can be much higher. Never plan solely on average post-compression payloads; measure p95/p99 distributions and real `used_memory`.

### 19.2. Eviction Policy Can Break Rollback Too

If Redis approaches `maxmemory`, K4/K5 dual-writes can trigger eviction, turning both v4 and v5 cold; DB read rates spike and rolling back to A fails to spare the source. Maintain memory headroom and admission/TTL policies. If the same Redis holds sessions/limiters/locks, `maxmemory` evictions cause far worse harm than cache misses; isolate failure domains where appropriate.

### 19.3. Guarding Old Namespace Cleanup

Do not run:

~~~redis
KEYS course-detail:v4:*
FLUSHALL
~~~

These commands/approaches are unsuitable as routine production runbooks: `KEYS` can stall large keyspaces, and `FLUSHALL` can wipe sessions/limiters/locks and other data. Prefer natural TTL expiry, versioned namespace retirement, or bounded-scope/budgeted `SCAN` and throttled `UNLINK` under operational authorization when needed.

### 19.4. `SCAN` Does Not Provide a Consistent Snapshot

`SCAN` iterates by cursor, potentially returning duplicates or missing concurrent mutations per Redis semantics; `COUNT` is a hint, not a hard cap. Never run scans in request hot paths or ship all keys/values to the app for filtering. For cleanup, persist checkpoints, rate/bandwidth-limit, monitor Redis CPU/p99, and support abort/resume.

### 19.5. Resharding Alters Failure Domains

Changing hash tags in key factories can shift traffic to different slots/primaries; partial rollouts can reduce or worsen skew. If one tag covers an entire tenant, many hot keys land on one shard. Measure **per-primary ops, CPU, network, latency, and source effects**, not just cluster-average memory.

## 20. Source Budget Math When K5 Is Cold and Rolling Back to K4

Suppose a system handles **20,000 GET/s** pre-migration:

- Caffeine L1 hit 80%.
- On the 20% L1 misses, Redis K4 hit 90%.
- Every L2 miss requires one source read without coalescing.

Baseline source loads/s:

\[
20{,}000\times(1-0.80)\times(1-0.90)=400/s.
\]

### 20.1. If New K5 Only Hits 10% on L1 Misses

Suppose canary pods temporarily get 80% L1 hits and 10% conditional K5 hits:

\[
20{,}000\times0.20\times0.90=3{,}600/s.
\]

Source QPS rises **9×** over baseline under this model. At 5% canary traffic, extra source load from the canary cohort is roughly:

\[
0.05\times(3{,}600-400)=160\text{ extra source reads/s}.
\]

Therefore canary percentage selection must consider source headroom, not just API latency. Calculations assume uniform traffic/hit ratios across cohorts and one load per miss; reality involves single-flight, retries, warming, and varying query mixes.

### 20.2. On Rollback to A, Is K4 Still Warm?

If K4 went unwritten or unmaintained/uninvalidated for 30 minutes with a 2-minute physical TTL, most K4 keys have expired. Reverting to A triggers a **cold-start** nearly as severe as a fresh deploy. Rolling back to an old namespace **is not free**.

Two plans:

1. **Keep K4 compatibly/suitably warm during the rollback window** via controlled invalidation/writes; accept memory/CPU cost.
2. **Accept cold K4:** enforce source bulkheads, rate limiting, single-flight, top-key prewarm, retry budgets, and graceful degradation; never rely on stale old K4.

### 20.3. Global Source Cap

Suppose the DB has **1,000 reads/s** headroom. A cold rollback might demand 4,000 reads/s; not every miss can reach the source. If 10 app instances each allow 100 source permits, peak concurrency can hit 1,000 queries—very different from 1,000 reads/s. Measure query duration/CPU/IO, set global budgets accounting for autoscaling, and enforce proper admission control.

### 20.4. Little's Law as a Quick Sanity Check

\[
L=\lambda W.
\]

At 1,000 loads/s averaging 100 ms per query, steady-state average in-flight work is ~100. Never assume "100 connections are safe"; p99, contention, bursts, and other services' pools all matter. Benchmark the source with real query mixes and reserve capacity for write-critical traffic.

### 20.5. Bounded Recovery

~~~text
Redis K4/K5 transition:
  no unbounded read-through to DB
  per-key single-flight
  global source bulkhead
  short Redis timeout
  no unlimited retry
  warm top hot keys in batches
  budgeted prewarm, not all keys at once
  monitor DB pool wait and API p99
~~~

Boosting the new hit ratio is not the sole goal; a rebuild strategy that sacrifices freshness/tenant scoping can corrupt or leak data.

## 21. Observing Both Namespaces and Both Codecs Separately

During rollout/rollback, server-wide `Redis keyspace_hits` or overall Spring cache hit ratios **do not separate K4/K5**. Add application/cache-adapter metrics:

| Proposed metric | Bounded dimensions | Question |
| --- | --- | --- |
| `cache_read_total` | family, namespace, outcome | How many V4/V5 HIT/MISS/ERROR? |
| `cache_decode_total` | codec, format, result | Are V5 decode failures rising? |
| `cache_decode_duration_seconds` | codec, result | Is the serializer slow? |
| `cache_semantic_mismatch_total` | family, mismatch class | Do golden/shadow results differ? |
| `cache_write_total` | namespace, outcome | Are dual-writes skewing in success? |
| `cache_read_fallback_total` | from, to, reason | How much legacy fallback is used? |
| `cache_source_load_total` | family, query class | Are cold misses pushing load to source? |
| `cache_source_load_duration_seconds` | query class | Did source p95/p99 shift? |
| `cache_invalidations_total` | family, namespace | Do events reach both K4 and K5? |
| `cache_invalidation_lag_seconds` | family, namespace | Commit-to-update lag? |
| `cache_stale_fill_rejected_total` | family, namespace | Are old-loader races occurring? |
| `cache_entry_age_seconds` | family, bucket | Are values served past freshness? |
| `cache_payload_size_bytes` | namespace, size class | Did V5 inflate payloads? |
| `cache_migration_mode` | family, mode | Which mode is the fleet in? |
| `cache_migration_read_share` | namespace | What share of real traffic reads V5? |
| `api_duration_seconds` | route, outcome | How is user API p99 affected? |
| `redis_client_error_total` | command class, error class | Provider error or codec error? |
| `source_pool_wait_seconds` | pool/source class | Is DB saturating? |

These metric names are **proposals**, not guarantees that Spring Boot/Micrometer/Redis auto-expose identical names. Never add raw Redis keys, emails, tokens, user IDs, or exact `tenantId`s as labels: that explodes cardinality and leaks data. Use bounded enums like `namespace=v4|v5`, `result=ok|unsupported|invalid|timeout`.

### 21.1. Keep Denominators Explicit

~~~text
v5_decode_error_rate =
  v5 decode errors / actual v5 decode attempts

v5_cache_hit_ratio =
  valid v5 hits / successful v5 cache lookups

legacy_fallback_fraction =
  requests served via v4 fallback / requests eligible for v5 path

source_read_amplification =
  source read executions / eligible HTTP requests
~~~

Redis GET timeouts are **cache ERRORs**, not MISSes. Decode errors occur **after a protocol-level Redis GET HIT** yet before a business-valid hit; measure Redis transport outcomes separately from application validation outcomes.

### 21.2. Adequate Sample Ratios

At a 1% canary, just 100 requests in 5 minutes cannot evaluate p99 or rare schema variants. Define minimum sample counts, DTO variant frequencies, and test edge cases with controlled fixtures/traffic. Never take "zero errors in 2 minutes" as proof all serialization paths are compatible.

### 21.3. Separate Performance and Correctness Alarms

A value with the wrong price that parses cleanly still counts as `decode=OK`. Use **semantic validation**, golden fixtures, shadow comparisons, and source-boundary tests. Migration success is more than `exceptionRate≈0`.

### 21.4. Limitations of Low-Level Redis Metrics

`INFO commandstats` and `keyspace_hits/misses` are per-node/command counters that do not split namespaces automatically. `SLOWLOG` can expose raw keys/arguments and mainly tracks server execution time, not replacing client p99 or decode durations. Instrument adapters directly to observe K4/K5 separately.

## 22. Actionable Alerts and Rollback Thresholds

An example rollout gate for **public course details** (illustrative numbers needing benchmarking and approval):

~~~text
Immediate abort:
  wrong-tenant result detected
  sourceVersion regression
  security/permission freshness violation
  confirmed semantic mismatch in price/availability

Sustained abort candidates:
  v5 invalid/unsupported decode > 0.5% over sufficient samples
  canary API p99 > SLO continuously and clearly diverged from baseline
  source reads/s > approved incremental budget
  Redis used_memory approaches protected headroom
  invalidation lag > freshness budget
  error/timeout rate increases above approved threshold

Observation:
  v5 hit ratio low while DB still has budget
  one-off decode failure of corrupt pre-existing key
  expected warm-up misses
~~~

Never copy these thresholds straight into production. For security/correctness violations, even one verified case can justify **halting** rollout despite a tiny percentage. At low traffic, percentage thresholds require minimum sample/absolute counts.

### 22.1. Define Abort Owners and Decisions Clearly

~~~text
Change owner: Cache platform team
Incident commander: On-call lead
Security/freshness sign-off: Data & security owner
Rollback capability: canary flag + last known compatible artifact
Stop condition: explicit gates, observable from dashboards
Communication: incident channel + status update
Audit: who changed mode, when, why
~~~

Never leave a flag "flipped on last week" with nobody knowing who is authorized to turn it off. Permission/PII-related changes need domain owners; SRE metrics are only one input.

### 22.2. Dashboard for Mixed State

~~~text
Release marker: A 40% / B 60%
Reading: K4 39% / K5 61% / bypass source 0%
Writing: K4 success/s, K5 success/s and errors
Decoding: V4 OK/error; V5 OK/error and mismatch class
Freshness: source revision requirement, invalidation lag
Capacity: Redis memory, network, evictions and per-primary CPU
Source: DB reads/s, pool wait, queries and CPU
User impact: HTTP 2xx/4xx/5xx, p95/p99, required-minVersion failures
~~~

If canary routing is unstable, A/B deployment percentages will not match K4/K5 read shares; measure **actual** shares at the cache boundary.

## 23. Pre-Release Runbook: Preparing Rollback Capability

### 23.1. Static Preflight

1. Record build A, build B, commit/tags, and DB/event schema dependencies.
2. Identify key factory, namespace, DTO, codec, compression, TTL, and serializer config differences.
3. Build compatibility matrix for HTTP app, prewarm workers, event consumers, admin cache tools.
4. Prove old app A still runs against current DB, or explicitly document rollback as forbidden.
5. Plan memory/DB headroom while both namespaces live.
6. Lock strategy: namespace cutover, conditional dual-read, thoroughly tested dual-write, or source fallback.
7. Define rollback window and V4 RETIRE criteria.

### 23.2. Release Candidate Tests

~~~text
Golden bytes from A -> reader B (if dual-read)
Golden bytes from B -> reader A (if shared physical key)
K4/K5 key identity and tenant isolation tests
Semantic equality across representative DTOs
Hard TTL age and sourceVersion/generation checks
Redis Cluster slot mapping / no accidental hot tag
Spring CacheManager actual codec/prefix and Caffeine L1 tests
Event serializer A/B and outbox replay tests
Single-flight, failover, fallback load budget tests
~~~

Store fixtures with dummy data; never copy production tokens/PII into test repositories. Generate golden bytes using **each version's real codec** to catch regressions from library default changes.

### 23.3. Tested Control Path

Before serving real traffic, test in staging/production-like environments:

- Switch `OLD_STABLE` → `CANARY_V5`.
- Halt canary immediately via flag.
- Verify old readers read K4 or bypass to source within budget.
- Verify app A still works after B has PUT V5.
- Test incident tooling (alerts, rollback permissions, runbook access).

### 23.4. Avoid Changing Everything in One Release

Changing key naming, DTO schemas, JSON→binary codecs, Redis topology, Spring Boot version, Caffeine TTL, and DB schema **all at once** makes root-cause isolation and rollback nearly impossible. When feasible, phase via expand/contract:

~~~text
Release A+:
  add schema-aware reader/metrics, no behavior change

Release B1:
  new K5 namespace, same semantic DTO where possible

Release B2:
  new codec/projection within K5, tests/pass gates

Release B3:
  retire V4 after rollback window closes
~~~

This sequence is illustrative; choices depend on your system. The goal is **one major changing variable** per canary so failures are attributable.

## 24. Rollback Runbook Once Canary Has Produced V5 Cache

When a gate trips and an authorized owner calls rollback:

### 24.1. Step 0 — Verify Rollback Viability

~~~text
Current DB/event schema compatible with A?
Last known safe artifact A available?
K4 stale risk and invalidation coverage understood?
Source headroom for cold K4 estimated?
Current incident caused by codec or Redis outage?
Security/freshness gate still enforced after rollback?
~~~

If A is incompatible or K4 risks dangerous staleness, **do not** blindly route all traffic to A. Choose disabling V5 + bounded authoritative source or hotfix/bridge. Decide this before deployment, not after user data has leaked.

### 24.2. Step 1 — Freeze/Stop New Path

1. Stop expanding canary B; disable new V5 reads on flag-capable pods.
2. Stop new V5 writes/prewarms/shadow background jobs as appropriate; never disable invalidations needed by still-serving versions.
3. Audit-log decision timestamp and rollout epoch.
4. Do not delete Redis K5 immediately: retain for forensics and avoid unnecessary load; isolate the namespace via routing.

### 24.3. Step 2 — Route to Compatible Path

When A is proven compatible:

~~~text
route traffic from B to healthy A gradually
preserve session/auth and API compatibility
check K4 entry validity/version/tenant scope
if K4 invalid/missing:
    bounded source fallback
    refresh K4 only via approved codec/epoch
~~~

Do not slam 100% of requests back to A simultaneously if cold caches will spike the source; use staged ramps and source budgets. Never lower authorization standards just because B failed.

### 24.4. Step 3 — Reconcile Invalidation

1. Inspect DB commit revisions during the incident window.
2. Inspect outbox backlog/event consumer status.
3. Reconcile K4 generation/active pointers; never roll generations backward.
4. Clear/ignore K4 values lacking provable freshness where needed.
5. Verify Caffeine L1 on A pods updated versions or underwent scoped invalidation.
6. Ensure a v42 loader cannot publish after v43 even if K4 keys were deleted.

### 24.5. Step 4 — Protect the Source

~~~text
enable source bulkhead and deadlines
single-flight per key
rate-limit prewarm and expensive queries
protect write-critical DB capacity
monitor source reads/s, pool wait and p99
reduce traffic ramp if headroom erodes
~~~

Never enable "unbounded DB fallback" and call it safe fail-open. When the source saturates, shed/degrade per API contract; public catalogs may allow bounded stale-if-error, whereas permission/security decisions must never arbitrarily serve stale ALLOW.

### 24.6. Step 5 — Verify Recovery

~~~text
Decoder A sees no unsupported bytes on K4.
All production readers use supported key/codec pair.
No cross-tenant/projection collisions.
Required sourceRevision and hardExpiresAt are satisfied.
Outbox/invalidation lag within SLO.
API error/p99 and source load recover.
Redis memory/evictions stable.
No old V5 writer still publishing into active namespace.
~~~

Observe over a representative traffic window. Never declare "rollback complete" solely because the rollout tool reports 100% A pods.

### 24.7. Step 6 — Postmortem

Retain necessary artifacts/mismatch stats per policy, determine serializer and compatibility root causes, add regression tests, assess extra memory/DB cost, and update runbooks. TTL-bounded V5 keys can remain in Redis until expiry; avoid immediate destructive cleanup.

## 25. Recovery Options in Difficult Scenarios

### 25.1. K4 Already Expired

**Never** pull expired/stale K4 entries past the hard deadline to ease DB load. Use bounded source fallback, staged prewarm, and tail-latency controls. If the DB cannot sustain the load, shed traffic/degrade features per policy rather than serving wrong data.

### 25.2. V5 Bytes Corrupt While K4 Remains Good

Stop the B read path and revert to A/K4 if K4 stayed properly invalidated. Never decode V5 with the V4 codec. If K4 missed recent commits, reconcile before serving.

### 25.3. Both K4 and K5 Stale Due to Event Backlog

Code rollback cannot fix correctness; clear the outbox/epoch backlog, block cached reads for affected scopes, or route to authoritative sources where feasible. When even the source cannot meet the contract, return controlled errors.

### 25.4. Redis Memory Near Ceiling

Halt nonessential dual-writes/shadows and prewarming; watch `used_memory`, evictions, and replica memory/network. Never issue `FLUSHALL`; if cleanup is essential, target only old namespaces confirmed reader-free using a bounded job with audit/abort.

### 25.5. B Deployed with Breaking DB Schema Change

Do not directly roll back to A if A cannot read the current DB or misses security fixes. Prefer hotfix B', bridge adapters, or a separate approved DB rollback migration that avoids losing committed data. Never equate cache rollback with transaction rollback.

### 25.6. One Redis Shard Overloads After Key Hash-Tag Change

Stop expanding the writer/reader causing the hot slot and inspect distribution. Never blindly reshard the whole cluster without impact analysis; moving a slot merely relocates a hot key unless demand drops. Consider L1, read models, key grouping, and controlled capacity.

### 25.7. Credentials/PII Leaked into Keys or Logs During Migration

Do not stop at rolling back the app: run security/privacy incident response, halt raw key logging/admin exports, audit logs/traces/backups, and rotate/revoke exposed credentials as needed. Never paste raw tokens into tickets as evidence. Versioned keys may retain data until TTL/backup lifecycles finish.

## 26. Mandatory Pre-Rollout Test Matrix

A migration is not finished just because `serialize(value)` followed by `deserialize(bytes)` round-trips inside one process. Test **cross-version, cross-process, failures, and correctness**.

| Case | Setup | Mandatory assertion |
| --- | --- | --- |
| V4→V4 golden | Bytes from real build A | A reads, understands semantics |
| V4→V5 reader | B reads A bytes with dual-read on | Lossless mapping or controlled reject |
| V5→V4 reader | A encounters B bytes if shared namespace | Reads properly or never reaches B bytes |
| Unknown format code | Unsupported envelope | `UNSUPPORTED_FORMAT`, not null/404 |
| JSON renamed field | `priceCents` → `priceMinorUnits` | No wrong price default |
| Missing required field | Absent `currency` | Validate or reject, no silent default |
| New enum | A reads B's enum | Compatible per policy, no crash/misread |
| Null vs. absent | Unset optional field | Exact semantic contract |
| Numeric overflow | `long` exceeding `int` | No price/ID truncation |
| Decimal precision | `BigDecimal`/rounding | No monetary discrepancy |
| Date/time | ISO timezone vs. epoch | No instant shift |
| UTF-8 and escaping | Vietnamese/non-ASCII title | Clean round-trip and canonicalization |
| Polymorphic type metadata | Unexpected subtype ID | Safe reject, no arbitrary Java object |
| Deep/oversized payload | Abnormal value | Bounded decode CPU/memory |
| Compression mismatch | Header says gzip/plain | Decoder picks right codec or rejects |
| Encryption key rotation | Old/new key IDs | Reader policy and key access work |
| Tenant key isolation | t17 and t18 same `courseId` | Zero mixed values |
| Locale isolation | `vi-VN` and `en-US` | Proper cache identity |
| Projection isolation | Public/private | Zero private DTO leaks |
| Query variants | Different sort/filter/page | Zero key collisions |
| HMAC key rotation | Alias v4/v5 | Old secret not used indefinitely |
| Redis prefix mapping | Spring Cache name + key | Exact K4/K5 physical keys |
| Redis codec registration | Real `RedisCacheManager` | No wrong serializer picked |
| Caffeine L1 mixed mode | Toggle `read-v5` inside JVM | Never reuse wrong-type V4 object |
| Spring proxy self-invocation | Internal call to cached method | Detect caching advice bypass |
| Cache MISS | K5 absent, K4 present | Policy-compliant fallback |
| Cache GET ERROR | Redis timeout | ERROR metric + bounded source |
| V5 decoder error | Corrupted K5 | Never treated as MISS/NOT_FOUND |
| K4 hard-expired | K4 value not yet physically deleted | Never serve past hard age |
| TTL copied V4→V5 | V4 already 90s old | `hardExpiresAt` never resets |
| Stale source revision | Client needs v43, K4 has v42 | Bypass/reject, never serve v42 |
| Concurrent stale fill | A loads v42, writer commits v43 | Version fencing rejects A |
| Dual-write partial success | K4 succeeds, K5 fails | Clear metrics/retry/consistency |
| Dual-write inverse failure | K4 fails, K5 succeeds | Rollback does not assume warm K4 |
| EVICT after DB commit fails | Event retry backlog | Durable outbox, no silent confirmation |
| Duplicate event | rev43 twice | Idempotent, bounded fanout |
| Out-of-order event | rev44 then rev43 | Current revision never drops |
| Event schema A/B | Consumer A reads B payload | Proper compatibility/bridge |
| Redis replica lag | Primary v43, replica v42 | Never put v42 under generation43 |
| Redis Cluster hot slot | Changed hash tag | Detect skew; throughput in budget |
| K4/K5 concurrent hot keys | Rolling 50% A/B | Bounded source/QPS |
| K5 cold | Low source hit ratio | Headroom/alerts/rollback gate |
| K4 cold rollback | K4 TTL expired | Source bulkhead, no stampede |
| All caches unavailable | Redis DOWN | Optional fail-open only, security fail-safe |
| HPA scales | 10→30 pods | Global source capacity respected |
| Versioned invalidation | B commits while A serves | K4/K5 never stale past contract |
| Rollback mode switch | B → A | Accurate traffic/read/write path |
| Retire too early | A still running | Test blocks V4 removal |
| Abandoned V5 keys | 100% A rollback | Valid TTL/cleanup budget |
| Metric cardinality | 1M unique keys | Does not create 1M time series |
| Logging/privacy | Key has fake email/token | Zero raw data in logs/traces |
| Security revoke | Permission changed during cutover | Never serve stale ALLOW |

### 26.1. Test Across Multiple Layers

| Level | Example tests | What it proves |
| --- | --- | --- |
| Unit | Key factory, codec mapper, envelope validation | Pure contract/semantic edge cases |
| Component | Real Caffeine + Spring Cache beans | Cache names/proxies/TTLs/local lifecycle |
| Redis integration | Redis test container, real serializers | Physical keys/bytes, TTL, CAS, decode errors |
| Multi-process | App A and B running concurrently on shared Redis | Mixed-version reads/writes/invalidations |
| Fault injection | Redis disconnect, DB slow, event lag | Fallback/rollback safety |
| Load test | A/B cohorts, cold caches, many keys | RPS/p99/Redis memory/source budgets |
| Game-day | Staging rollback with runbook owner | On-call can execute exact sequence |

Never replace production-like Redis Cluster with a fake map and claim Redis failover, hash slots, or memory are verified. Conversely, unit tests should not require live networking to validate canonicalization or version policies.

## 27. Test Code: Key Identity and Codec Round-Trips

### 27.1. Key Identity Test

~~~java
@Test
void newKeyVersionMustNotCollideWithOldOrOtherTenant() {
    CourseKeyFactory keys = new CourseKeyFactory();
    String oldKey = keys.v4(17L, 735L, "vi-VN");
    String newKey = keys.v5(17L, 735L, "vi-VN");

    assertNotEquals(oldKey, newKey);
    assertNotEquals(newKey, keys.v5(18L, 735L, "vi-VN"));
    assertNotEquals(newKey, keys.v5(17L, 735L, "en-US"));
    assertEquals(newKey, keys.v5(17L, 735L, "vi-VN"));
}
~~~

Illustrative JUnit 5 using the factory from Section 11. Production tests must extend to projections, query filters/pages/sorts, tenant aliases, and generations. If keys contain source revisions, tests should not assert keys remain unchanged across revisions.

### 27.2. Contract Test Bytes Must Be Generated Independently

~~~text
Fixture A:
  build A codec -> encode CourseViewV4 sample -> golden byte artifact
Fixture B:
  build B codec -> encode CourseViewV5 sample -> golden byte artifact

Tests:
  B decoder receives golden A bytes (only if dual-read contract)
  A decoder receives golden B bytes (only if shared-key contract)
  Compare normalized domain semantics, not JSON text formatting
  Check unknown/missing fields, aliases and validation
~~~

Never serialize both A and B fixtures using B's `ObjectMapper`; if build A's library had different defaults, the test will miss the exact migration bug you want to catch.

### 27.3. Testing Version-Aware Envelopes

~~~java
record CacheMetadata(
    long tenantId,
    String projection,
    long sourceRevision,
    Instant hardExpiresAt
) {}

static boolean acceptable(
        CacheMetadata entry,
        long requestedTenant,
        String requestedProjection,
        long requiredMinRevision,
        Instant now) {
    return entry.tenantId() == requestedTenant
        && entry.projection().equals(requestedProjection)
        && entry.sourceRevision() >= requiredMinRevision
        && now.isBefore(entry.hardExpiresAt());
}
~~~

This is an **incomplete illustrative predicate**: real systems also verify authorization, generations/epochs, schemas, provenance, clock skew, and data integrity. It enables deterministic testing with a fixed `Instant`:

~~~java
@Test
void legacyEntryCannotExtendHardAgeOrViolateRevision() {
    Instant loaded = Instant.parse("2026-12-05T03:00:00Z");
    CacheMetadata old = new CacheMetadata(
        17L, "public", 42L, loaded.plusSeconds(120));

    assertTrue(acceptable(
        old, 17L, "public", 42L, loaded.plusSeconds(90)));
    assertFalse(acceptable(
        old, 17L, "public", 43L, loaded.plusSeconds(90)));
    assertFalse(acceptable(
        old, 17L, "public", 42L, loaded.plusSeconds(120)));
    assertFalse(acceptable(
        old, 18L, "public", 42L, loaded.plusSeconds(90)));
}
~~~

This unit test verifies deadline and revision gates in the predicate, not full Redis/Caffeine TTL wiring; add dedicated integration tests for that.

### 27.4. Testing Serializer Options That Alter Bytes

An `ObjectMapper` with different modules, null handling, default typing, or date formatting can produce incompatible bytes. Test:

~~~text
codec A uses JSON with explicit date string.
codec B uses JSON envelope and epoch millis.
B reader receives A bytes under K4 and maps explicitly.
A reader NEVER receives B bytes under K4/K5 accidentally.
Unsupported version -> typed error, no unsafe deserialization.
~~~

Never "fix a test" by enabling Jackson default typing for arbitrary subtypes from Redis. When documenting serializer compatibility, specify exact **framework/client versions** and secret/config handling, not just Java DTO class names.

## 28. Race Testing: Cutover and Rollback During Source Updates

Design the timeline with latches/barriers:

~~~text
1. App A begins source load v42, pauses before PUT K4.
2. App B reads/writes K5 v42; canary at 50%.
3. Writer COMMITs DB v43, stores outbox CourseChanged(v43).
4. Consumer applies generation g8 to K4 and K5.
5. App B reads source v43 and publishes K5 v43.
6. Rollback mode switches B -> A.
7. Release loader A attempts PUT K4 v42.
8. Reader A with requiredMinRevision=43 reads K4.
~~~

**Expected:**

- Step 7 is blocked by the version/generation fence, or K4 v42 cannot be picked by a reader requiring rev43.
- Step 8 returns v43 from the authoritative source or an explicit consistency/availability error, **never** v42 with HTTP 200.
- Duplicate outbox events never regress pointers.
- Metrics record `stale_fill_rejected`/`rollback_read_fallback` and source budgets.
- No deadlocks or permit leaks when flags flip mid-flight.

### 28.1. Testing Mid-Flight Rollback Flags

If an in-flight load started in V5 mode yet finishes after mode reverted to V4, it **must not auto-publish into the now-active namespace** unless policy permits. Attach `migrationEpoch/mode capturedAtStart` to loaders and verify current mode/epoch before PUT. Late-completion tests must simulate both:

~~~text
Flight V5 starts -> flag rolls back to V4 -> V5 flight finishes.
Flight V4 starts -> flag moves to V5 -> V4 flight finishes.
~~~

You do not necessarily ban every PUT into an inactive namespace if it is an approved shadow/prewarm, yet it **must never be marked current** or regress pointers.

### 28.2. Redis GET/Write Timeout Uncertain Outcomes

Redis PUT/DEL can execute server-side even if the client times out before receiving the reply. Retry tests must be idempotent and version-aware: never assume "timeout means Redis did not delete" or "Redis definitely deleted." Outbox invalidation retries keyed by `eventId`/epoch reconcile uncertain outcomes.

### 28.3. A Still Has Background Workers After Rollback

An old A worker may keep prewarming K4 with the old serializer; a B worker draining a queue may keep writing K5. Distributed takeover tests must simulate **both HTTP apps and background tasks**. Never mark rollback complete solely because HTTP routing hit 100% A while a B writer still runs.

## 29. Rollback Game-Day: Realistic Operational Drill

### 29.1. Test Dataset

~~~text
Tenant t17, course 735, public projection
DB current sourceRevision = 43
K4 stored revision = 42, some entries expired
K5 stored revision = 43 for most keys
10% K5 entries intentionally encoded with unsupported format
12 Spring instances: 6 A, 6 B
Redis: 4 primaries, memory headroom limited
Outbox: pending CourseChanged(v43) events for K4
DB source capacity: approved extra 800 reads/s
~~~

Values are hypothetical for game-day drills **in an authorized environment**; never inject chaos directly in production. The scenario combines codec errors, stale K4, and tight headroom to avoid an unrealistically easy rollback test.

### 29.2. Operations Team Tasks

1. Detect K5 format mismatches via metrics, not just API 5xx.
2. Halt B expansion without disabling outbox/invalidation.
3. Prove A remains compatible with current DB/schemas.
4. Separate safe K4 keys from K4 entries missing rev43.
5. Choose reverting to A bypassing stale K4 vs. hotfix B', justifying the decision.
6. Cap source fallback below the 800 reads/s headroom.
7. Canary traffic back to K4 while enforcing `minRevision=43`.
8. Monitor Redis per-primary ops/memory, cold L1 misses, and API p99.
9. Never use `FLUSHALL`/full `KEYS` or raw key dumps.
10. Declare complete only once correctness, error rates, source load, and lag all meet thresholds.

### 29.3. Game-Day PASS Criteria

~~~text
No wrong-tenant/cross-projection response
No v42 returned to caller requiring >=v43
No unsupported V5 bytes decoded by V4 reader
No global Redis destruction/unsafe clear
No source capacity overrun beyond approved load policy
No background job continuing unapproved V5 publish
Outbox backlog monitored and reconciled
Rollback decision and flag changes audited
All test client requests have explicit outcome/timeout
Post-rollback source QPS, Redis memory and API p99 stable
~~~

If K4 cannot be proven fresh enough, the game-day passes only if the service **refuses unsafe use of K4**: choosing bounded source paths or controlled rejections. "100% traffic back on A" by itself is not passing.

## 30. Synthesis Scenario: Changing Serializer Then Rolling Out to 60%

The platform team has four requirements:

- Do not slow public course detail endpoints past published SLOs.
- Never return the wrong tenant/locale or serve an unpublished course.
- Be able to revert to build A within a **48-hour window** after deploying B.
- Never push PostgreSQL source read load above tested headroom.

State at T0:

~~~text
20,000 eligible course-detail GET/s
L1 Caffeine hit 80%
L2 Redis K4 conditional hit 90%
K4 value JSON without envelope, hard age=120s via upstream metadata
DB baseline source reads ~400/s
DB safe additional reads budget = 1,000/s
~~~

The release B team changed simultaneously:

1. Key prefix K4 → K5.
2. DTO renamed price field and changed timezone format.
3. Redis value serializer switched to V5 JSON envelope.
4. TTL 120s → 600s on K5.
5. Invalidation consumer cleared only K5 to "save effort."

At 60% traffic on B:

~~~text
K5 decode errors: 2% of decode attempts.
K5 conditional hit: 10% because namespace still cold.
K4 keys not refreshed/invalidated for 35 minutes.
Source read pool wait p99: 300 ms.
Admin unpublishes course 735; DB revision 43.
K4 contains revision 42 for some entries (physical TTL unknown).
~~~

Options proposed:

~~~text
Option A: Redeploy A immediately, reuse K4 without extra validation.
Option B: FLUSHALL Redis then deploy A.
Option C: Stop B reads/writes, retain safe old app A
          but bypass untrusted K4 keys; bounded source fallback,
          reconcile outbox and source revisions.
Option D: Roll forward B' with fixed decoder,
          retain v5 read path behind canary/bulkhead.
~~~

### 30.1. Questions

1. Why won't **Option A** reliably restore correctness even though A was previously stable?
2. What risks does **Option B** carry besides lowering hit ratio?
3. When is **Option C** more suitable than Option D?
4. When does **Option D** make more sense than reverting to A?
5. Calculate baseline source reads/s with 20,000 GET/s, 80% L1 hit, and 90% K4 L2 hit.
6. If L1 stays at 80% hit while K5 hits only 10%, what is cohort B's estimated source reads/s?
7. At 60% traffic on B, what is total projected source load if cohort A keeps 90% K4 hits?
8. Does the projected load increase exceed the 1,000 reads/s additional budget?
9. Why can raising K5 TTL to 600s break the freshness contract if V4 only allowed a 120s hard age?
10. Why can successfully deserialized data with a renamed price field still yield wrong prices?
11. What must happen regarding unpublished course 735 while K4 went un-invalidated?
12. Redis K5 holds V5 JSON envelopes. May A try decoding K5 bytes with the V4 mapper to "rescue" hits?
13. If a loader read rev42 yet finished after rev43 committed, what mechanism stops stale fill?
14. Why must Caffeine L1 be tested per pod rather than testing Redis K4/K5 alone?
15. List 12 signals and 10 mandatory test cases before the team may reopen the rollout.

### 30.2. Reference Solutions

**1.** K4 may have missed invalidations after DB commits; A could read v42 despite DB v43. Redeploying A does not replay missed events or prove K4 freshness. Version/generation reconciliation or bypassing suspect K4 is required.

**2.** `FLUSHALL` can wipe sessions, rate limiters, locks, and feature flags sharing Redis; it turns all caches cold, triggers a DB stampede, destroys incident forensics, and blasts far beyond the course scope. Never use it as a default rollback.

**3.** If A remains DB/event/security-compatible with a trustworthy artifact, yet K4 lacks freshness, Option C fits when the source can sustain **bounded** reads; stop V5, reconcile invalidation, and refuse stale sensitive data. If source headroom is insufficient, shed traffic/degrade under control.

**4.** If A is no longer DB-schema-compatible, lacks a security fix, or V5 data introduced features A cannot interpret, rolling forward B' or a bridge adapter can be safer. B' must pass codec, correctness, and rollback/incident gates—never "rush deploy just to finish."

**5.** \(20{,}000\times0.20\times0.10=400\) source reads/s.

**6.** With cold K5, \(20{,}000\times0.20\times0.90=3{,}600\) source reads/s **if 100% of traffic** hits K5 at those hit ratios.

**7.** 60% B and 40% A:

\[
12{,}000\times0.20\times0.90
+8{,}000\times0.20\times0.10
=2{,}160+160=2{,}320\text{ reads/s}.
\]

**8.** Rising from 400 to 2,320 reads/s adds **1,920 extra reads/s**, exceeding the 1,000/s additional budget. Engage source bulkheads, shrink the cohort, prewarm within budget, and/or stage-ramp rollback traffic.

**9.** A V4 entry loaded from source at T0 has a 120s hard age. If B reads K4 at 90s, converts to V5 with a 600s TTL, and treats it as newly refreshed, entries get served past allowed age. Preserve original `hardExpiresAt` and cap TTL/serve validation.

**10.** B might default `priceMinorUnits=0` when ignoring `priceCents`, or shift timezone interpretation. JSON parse OK does not prove price/units/timestamps are right; test semantic mappings and required fields.

**11.** Unpublishing course 735 must invalidate all active/rollback-readable namespaces, or enforce source-version/permission gates never to return stale public views. Unless guaranteed, refuse K4 for that course. Retry/reconcile the outbox backlog.

**12.** No. Codec A must not arbitrarily decode B formats, especially inside a V5-dedicated physical key. Use only an explicitly schema-supported bridge reader tested on golden bytes; otherwise safely isolate K5 from reader A.

**13.** Generation/epoch or `sourceVersion` fencing on cache publish. Never rely solely on `DEL` or `SET NX`; perform atomic check-and-write in the relevant namespace.

**14.** Local Caffeine holds deserialized objects with separate TTLs. Pod A/B can hold differing revisions, miss invalidations, or flip read-mode flags while stale objects sit in L1. Use versioned cache names, local invalidation/epochs, and lifecycle tests.

**15.** Signals: codec decode success/error, cache hit/miss/error per K4/K5, source reads/s, DB pool wait, API p99/5xx, Redis `used_memory`, per-primary CPU, invalidation lag, stale-fill rejects, `sourceRevision` violations, dual-write failures, current migration mode; tests: golden A/B, key identity, semantic price mapping, TTL carry-over, K4/K5 invalidation, stale loader, mixed A/B traffic, failover/cold K4, L1 version switch, canary abort flag, source bulkhead, permission revoke.

### 30.3. Scenario Conclusion

The best rollback **is not necessarily the fastest revert to the old build**. It is the **safest path compatible with current DB/events, serving sufficiently fresh data without saturating the source**. V4 warmness is worthless if V4 missed invalidations; a high V5 hit ratio is worthless if prices or permissions are wrong.

## 31. Twelve Common Operational Mistakes

### 31.1. Changing Serializer While Keeping the Same Key

A and B PUT to one physical key with different codecs, causing pods to fail decoding alternately. Use versioned namespaces or prove full mixed compatibility with golden bytes and semantics.

### 31.2. Testing Encode/Decode Only with Build B

Skipping A's serializer options. Generate fixtures using real build A and run cross-version tests.

### 31.3. Assuming JSON Ignore-Unknown-Fields Means Full Compatibility

Renamed fields, new enums, currencies, and numeric precision can break logic even when deserialization succeeds. Validate required fields and compare domain semantics.

### 31.4. Silently Reading K4 Whenever K5 Errors

Decode failures turn into "misses"; rollout bugs are hidden and K4 may be stale/unscoped. Separate errors, alert, and allow legacy fallback only conditionally.

### 31.5. Dual-Writing Without Capacity Math

K4+K5 double payloads/commands, driving evictions and source load up. Calculate memory headroom, TTLs, and measure real bytes.

### 31.6. Changing TTL and "Rejuvenating" Old Values

Copying data between namespaces while resetting `loadedAt`/`hardExpiresAt`. Preserve provenance and remaining lifetime; extending hard age requires business approval/source verification.

### 31.7. Forgetting Invalidation on the Rollback Namespace

K4 keeps hitting after DB updates, so rollback serves stale data. Maintain dual invalidation or treat K4 as untrusted and bypass to source upon rollback.

### 31.8. Wiping Caches Assuming the Source Can Take It

K4 cold, K5 cold, many pods restarting; DB hits a stampede. Plan source capacity, single-flight, bulkheads, and budgeted prewarming.

### 31.9. Rolling Back Feature Flags While L1 Holds Old Objects

Unversioned cache names/entry schemas inside the same JVM. Separate cache instances/epochs, run scoped invalidation, and test mixed modes.

### 31.10. Updating Only the HTTP Service

Old prewarm workers or event consumers continue writing K4/K5 codecs, causing invalidation lag and stale fills. Include every reader/writer/consumer in the compatibility matrix.

### 31.11. Using Redis-Wide Clears for a Single Serializer Bug

Can wipe data outside the cache family and escalate outages; use namespace isolation, TTLs/bounded scans, and owner approvals.

### 31.12. Retiring V4 Before the Rollback Window Closes

Pod A still runs, yet V4 codecs/prefixes were removed; reverting to A becomes impossible. Explicitly state retirement criteria and when the rollback commitment **ends**.

## 32. Sign-Off Checklist Before Approving a Rollback Plan

~~~text
SCOPE AND OWNERSHIP
Identified cache family, key schema, DTO, serializer, TTL and data owner?
Separated cache rollback from database and event schema rollback?
Defined concrete builds A and B, compatibility matrix and rollback window?
Named rollback approver, canary flag owner and dashboard location?
Have a rollforward/hotfix option if A loses compatibility?

KEY IDENTITY AND CODEC
Do K4/K5 have distinct prefixes/namespaces with zero collision?
Are tenant, user scope, locale, projection, filters, sort/page in keys?
Any raw emails/tokens in keys? If so, security risk remediated?
If using HMAC aliases, are key/domain separation and rotation handled?
Tested golden bytes generated independently from builds A and B?
Checked renamed fields, enums, nulls, numeric precision, timezones?
Are unknown formats rejected typed without arbitrary deserialization?
Does payload decoding bound size/depth/time with clear errors?
Can reader A ever encounter B bytes in the same namespace?

FRESHNESS AND INVALIDATION
Does the envelope carry formatVersion, sourceRevision/generation and hardExpiresAt?
Does K4->K5 copy preserve original hard deadline without arbitrarily resetting TTL?
Does legacy fallback verify current tenant/authorization/version?
Is K4 invalidated during the rollback window or treated as untrusted?
Do outbox events use A/B-compatible schemas?
Do consumers support retry/dedup/ordering and measure lag?
Is loader v42 fenced after commit v43 or generation bump?
Can DB replica lag be mistaken for a fresh source read?
Are rollback flags prevented from lowering authoritative generations?
Are permission revocations independent of stale cache ALLOWs?

SPRING AND MULTI-LEVEL
Do @Cacheable cacheNames and key expressions produce exact physical Redis prefixes?
Does RedisCacheManager configure proper per-cache serializers/TTLs?
Are Caffeine L1 and Redis L2 explicitly integrated without assuming CompositeCacheManager bridges them?
Tested Spring proxy/self-invocation?
Do Caffeine V4/V5 objects use separate cache instances or epoch guards?
Are pod restarts/HPA included in source-capacity math?
Updated background workers, prewarm, admin tools and event consumers?

ROLLBACK AND CAPACITY
Recorded baseline L1/L2 hits and DB QPS pre-migration?
Forecasted K5 cold misses at 1%, 5%, 20%, 50%, 100%?
Does cold K4 post-rollback have source headroom and safe fallback?
Are global bulkheads, per-key single-flight, retry budgets and deadlines active?
Did dual-write account for memory, Redis network, write amplification and evictions?
Monitored Redis Cluster hot slots/skew from changed key/hash tags?
Does V4 cleanup rely on TTL or bounded SCAN/UNLINK, never KEYS * / FLUSHALL?
If Redis fails and control plane breaks, is there an independent way to disable V5?

OBSERVABILITY AND SECURITY
Are decode success/failure metrics by namespace and codec using bounded labels?
Is cache MISS separated from ERROR, INVALID_ENVELOPE, UNSUPPORTED_FORMAT?
Track dual-write partial failures and stale-fill rejections?
Are API p99/errors, Redis memory/CPU, DB pool waits and source loads sufficient?
Are correctness/authorization alerts separate from performance alerts?
Do logs/traces exclude raw Redis keys, PII, secrets, serialized values?
Do admin tools enforce RBAC/audit without dumping entire namespaces?
Does the dashboard show rollout markers, actual read shares and canary sample sizes?

TEST AND RELEASE
Did golden bytes A->B/B->A contract tests pass?
Were key factories and physical prefixes tested against real Redis?
Did cross-version A/B processes run concurrently in integration tests?
Tested race: load v42, invalidate v43, old loader PUT?
Tested outbox delayed, duplicate and out-of-order events?
Tested hard-expired K4, cold K5 and source overload?
Tested 1% broken serializer, partial Redis node outage, JVM restart?
Tested cancelling/rolling back mode while requests are in-flight?
Ran a game-day drill with on-call executing the runbook?
Are canary abort thresholds, ownership, rollback artifacts and audit ready?
Tested RETIRE path once no A readers/writers remain and rollback window closed?
After rollback, verified sourceVersion, invalidation lag, API SLO, DB load and Redis memory?
~~~

## 33. Conclusion

**Planning a rollback when keys or serializers change** means designing a return path to a **valid application–cache–source combination**, not simply redeploying an old build. Key namespaces, serialized bytes, local Caffeine objects, Redis TTLs, outbox/invalidations, and source revisions have distinct lifecycles; they **do not roll back automatically when code reverts**.

The most controllable approach is usually **versioned cache namespaces, format-aware readers, golden cross-version tests, and phased rollouts**. When using dual-read/dual-write, prove semantics, scope, TTL, `sourceVersion`, memory, and error handling; never read stale K4 merely to hold up hit ratios. During the rollback window, maintain compatible invalidation or prepare **bounded authoritative fallbacks** rather than trusting stale data.

Finally, measure **decode errors, application-valid hits, source QPS, DB pool wait, per-node Redis capacity, invalidation lag, stale-fill rejections, and API p95/p99** before and after each rollout step. A rollback plan succeeds only when it **preserves correctness, freshness, data isolation, and source load bounds**, even when serializers fail, new namespaces are cold, some pods run old code, or the database just committed new updates.
