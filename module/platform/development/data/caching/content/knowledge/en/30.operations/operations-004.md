# Coordinating Old and New Versions During Deployment

## Learning Objectives

In the **Operations** chapter of the **DATA_CACHING** module, a cache change is not merely editing code and deploying a new version. During rolling deployments, canaries, blue–green cutovers, or rollbacks, **old and new versions may read/write the same Redis keyspace concurrently**, while each pod maintains a Caffeine L1 with its own lifecycle. If value formats, key algorithms, permission scopes, TTLs, or invalidation rules change without a transition protocol, HITs can return wrong data, throw deserialization errors, extend stale data, or overload the database when all caches turn cold at once.

The DATA_CACHING module focuses on reducing latency and source load while controlling correctness, freshness, and capacity using cache keys, TTLs, eviction, invalidation, stampede protection, distributed caching, Caffeine, Redis, Spring Cache, and operational measurement. This lesson applies those principles to **periods when multiple software versions coexist**.

After this lesson, you will be able to:

- Distinguish **application release**, **key schema version**, **serialized value schema**, **projection semantics**, **permission policy version**, **sourceVersion**, and **query generation**.
- Build compatibility matrices for **old reader ↔ new writer** and **new reader ↔ old writer**, including during rollbacks.
- Choose among **verified shared caching**, **v2 key namespaces**, **dual-read**, **dual-write**, **invalidate-and-rebuild**, **shadow warming**, and **separate Redis/CacheManagers**.
- Explain why dual-reading from old caches is forbidden when old keys lack tenant/permissions or old values hold data now prohibited from sharing.
- Organize **expand → migrate → contract**, deploy readers before writers when protocols allow, and define milestones to remove compatibility code.
- Design versioned keys, safe DTOs, envelopes with `schemaVersion`/`sourceVersion`/`validUntil`, and stable key canonicalization.
- Protect **hard TTLs across Caffeine L1 ↔ Redis L2 transfers**, never resetting source age and preventing old writers from overwriting newer snapshots.
- Build idempotent invalidation/event protocols and control races during mixed-version periods, outages, and cache stampedes.
- Establish dashboards/alerts by **pod version, namespace, cache tier, miss, decode error, origin LOAD, stale reject, and rollback readiness**.
- Prepare deployment checklists, compatibility tests, canary/rollback runbooks, and scenario exercises.

## 1. The Problem: Rolling Deployments Have No "Moment Where All Pods Are New"

A system has six Spring Boot pods, Caffeine L1 per pod, shared Redis L2, and PostgreSQL:

```mermaid
flowchart LR
    LB[Load balancer] --> O1[Old pod v1 + Caffeine]
    LB --> O2[Old pod v1 + Caffeine]
    LB --> N1[New pod v2 + Caffeine]
    LB --> N2[New pod v2 + Caffeine]
    O1 --> R[(Shared Redis)]
    O2 --> R
    N1 --> R
    N2 --> R
    R -. miss .-> DB[(Database/source)]
    O1 -. load .-> DB
    N1 -. load .-> DB
```

For several minutes or longer:

- Old pods continue **GET/SET** on keys using v1 code.
- New pods may read/write using v2 code.
- Newly started pods have **cold Caffeine L1**; old pods still have warm L1.
- Shared Redis may hold values written by both versions.
- Invalidation events from v2 may reach v1 consumers that do not understand the new event type.
- Rollbacks, re-deploys, autoscaling, slow terminations, or old-version batch jobs can occur.
- Database migrations may proceed independently of application deploys.

**Never assume** "once v2 deploys, all v1 copies have vanished."

### 1.1. Places Where Old Versions Outlive a Deploy

- Redis 30-minute TTLs.
- Caffeine L1 10-minute TTLs on un-restarted pods.
- CDN `s-maxage`, browser caches, or service workers.
- Queues/event buses holding delayed or retried messages.
- Scheduled jobs/batch workers running older builds.
- Read replica/cross-region lag.
- Redis AOF/RDB/snapshots when persistence is enabled.
- Blue–green environments still receiving partial traffic.

A deployment routing 100% of requests to v2 **does not guarantee** all producers/consumers and cached objects are v2.

## 2. Seven Types of "Version" That Must Never Be Merged into One

| Version | Represents | Example | Should it be in the cache key? |
| --- | --- | --- | --- |
| Application release | Deployed binary/build | `app-2026.12.05-2` | Not required; used to correlate telemetry |
| **Key schema version** | Key identity structure | `product-card:k2` | Usually yes to separate namespaces |
| **Value schema version** | Serialized payload structure | `schemaVersion=4` | Lives in value envelope; key can split if incompatible |
| Projection semantics | Fields/meaning readers observe | `publicPrice` vs. `discountedPrice` | Must reflect in key/scope/namespace if changed |
| Permission/policy epoch | Permission/visibility changes | `policyEpoch=19` | Can be part of scope or authority gate |
| Source/content version | Entity version from source | `Product v42` | Usually in envelope to prevent stale writes |
| Query/index generation | Result membership/order/count | `searchRevision=83` | Used to invalidate/version query caches |

**`appVersion=2` does not mean `sourceVersion=2`.** Never use release IDs to order source records.

### 2.1. Serialization Version Differs from Semantic Version

Two releases both emit valid JSON:

```json
{"sku":"A","price":1200000}
```

yet v1 interprets `price` as **list price**, while v2 interprets it as **post-promotion price**. Identical schema fields can still have **different business semantics**. In that case, a compatible serializer does not prove two readers should share values.

### 2.2. Key and Value Versions Can Evolve Independently

Example:

```text
Redis key:
  shop:prod:product-card:k3:t1:SKU123

Envelope:
  schemaVersion = 5
  sourceVersion = 124
  validUntil    = T+60s
```

Adding an optional field can keep `k3` if all readers accept it and semantics stay intact. Changing tenant scope from global to tenant-specific **must change key identity** even if the JSON value does not change.

## 3. Damage When Old and New Unsafely Share Keys

Suppose v1:

```text
Key: product:SKU123
Value: {"sku":"SKU123","price":100}
```

v2 needs per-tenant pricing:

```text
Desired key: product:t1:SKU123
Value: {"sku":"SKU123","tenant":"t1","price":95}
```

If v2 still reads `product:SKU123` to "boost HIT rate":

- It can return another tenant's price.
- Rollout masks bugs while old caches remain warm.
- v2 writers might write tenant-scoped values into v1 keys; v1 readers misinterpret tenants.
- Revocations/permission changes go unreflected when old keys lack scope.
- v1 rollback may read incompatible v2 values and fail/mis-deserialize.

**When security scope or data meaning changes, prefer an accurate cache MISS over a wrong HIT.**

## 4. Invariants for Multi-Version Periods

A safe rollout preserves these invariants:

1. **No cross-scope reuse:** never return data belonging to another tenant/user/visibility while old/new coexist.
2. **Reader compatibility:** readers only consume serialized schemas they actually understand, never silently mapping missing critical fields.
3. **No version regression:** once source v42 is effective per policy, a late v41 loader must never let caches serve v41 as valid.
4. **Bounded freshness:** never exceed hard `validUntil` or revocation deadlines.
5. **Safe fallback:** Redis ERROR/decode error differs from cache MISS; never cache errors as EMPTY.
6. **Old binary rollback-safe:** rolling back never forces old readers to read dangerous v2 payloads or old schemas dropped by the database.
7. **Origin load budget:** cold new cache namespaces must not stampede and overload the source.
8. **Observable coexistence:** know which pods/namespaces emit GET/SET/eviction/errors.
9. **Retention:** do not keep old sensitive copies via TTLs/backups/logs outside policy.
10. **Removable compatibility:** schedule a clear milestone to remove dual-read/dual-write code and re-evaluate capacity.

### 4.1. "Correctness" Must Be Stated Behaviorally

Testing only:

```text
GET key returns 200
```

is not enough. You must test:

```text
v1 reader reads v1 value within allowed scope;
v2 reader reads v2 value with valid schema/scope/validUntil;
v2 never reads privileged v1 value when identity lacks tenant;
v1 rollback never reads v2 private payload;
invalidation hits old/new namespaces per plan;
sourceVersion never regresses; origin QPS stays within budget.
```

## 5. Evaluating a Change: Compatible or Needs Splitting?

| Change | Risk | Usually suitable approach |
| --- | --- | --- |
| Code refactor without changing key/value/semantics | Low | Share cache, still test |
| Add optional JSON field safely ignored by old readers | Medium | Share only after proving backward compatibility |
| Change required field name/type | High | Readers support both schemas, or split key/version |
| Change list price to post-discount price | High | New namespace/projection version |
| Add tenant to previously global key | Very high | v2 key, **forbid v1 fallback** if old data unisolated |
| Add per-user discount | Very high | Separate authorized user/visibility key or skip cache |
| Switch serializer from Java native to JSON | High | Separate namespace or explicit codecs |
| Lower TTL from 5 minutes to 30 seconds | Medium–high | Hard deadline/legacy entry handling, not just new config |
| Change query sort/filter/cursor semantics | High | New query key/generation |
| Change encryption key/algorithm | High | Envelope `cryptoKeyVersion` and controlled migration |
| Change permission policy epoch | Very high | Authoritative auth, epoch/revoke gate |
| Change Redis cluster/endpoint | Medium–high | Traffic shift/capacity/replication tests |

This table is a guide. Decisions must rest on **read compatibility, write compatibility, scope, freshness, and rollback path**, not merely a DTO diff.

## 6. Reader/Writer Compatibility Matrix

Notation:

- `R1`: old app reader.
- `R2`: new app reader.
- `W1`: writer producing old value/key.
- `W2`: writer producing new value/key.

Example matrix:

| Reader \ Writer | W1 produces schema v1 | W2 produces schema v2 |
| --- | --- | --- |
| R1 | Supported | May fail if unknown field/type |
| R2 | Safe only with explicit legacy decoder + scope check | Supported |

**Never assume "new decoder parses old JSON ⇒ business value is right."** R2 must verify the old value has adequate tenant/visibility/source age/field semantics to convert into the new representation.

### 6.1. Two Compatibility Directions

- **Backward read compatibility:** new reader understands old value.
- **Forward read compatibility:** old reader understands new value.

Both must be tested. In rolling deployments sharing keys, **both directions** usually matter since writers run concurrently. With separate v1/v2 key namespaces, old readers never see v2 payloads by design, easing forward read compatibility at the cost of double caching/cold misses.

### 6.2. Compatibility Is a Scoped Contract

`JSON unknown fields ignored` is only one condition. Also check:

- Nullable/missing fields.
- Numeric units, precision, enum values.
- List ordering and pagination.
- Security scope/tenant.
- TTL and timestamps.
- Value enrichment.
- Permission revocation.
- Version monotonicity.

## 7. Common Transition Strategies

| Strategy | When suitable | Risks/cost |
| --- | --- | --- |
| **Shared key, compatible value** | Truly compatible changes only | Old readers can misinterpret values if superficially evaluated |
| **Versioned key namespace** | Key/value/semantics differ | Cold cache, extra memory/loads |
| **Dual-read (new→old)** | Old value converts safely | Stale fallback, permission leaks if v1 lacks scope |
| **Dual-write (new+old)** | Old clients need old shape during transition | Double writes, races, partial failures |
| **Invalidate-and-rebuild** | Legacy entries untrustworthy | MISS storm, origin capacity |
| **Shadow prewarm v2** | Reduce cold-start before traffic switch | Background source load; permissions/schema must match |
| **Blue–green cache isolation** | Blast radius/security requires separation | Double infrastructure, complex migration |
| **Temporary cache bypass** | Correctness risk too high, volume manageable | Higher latency/origin load, needs bulkhead |

No single strategy is optimal for every cache. You may use v2 keys for sensitive user profiles while keeping a shared key for a public catalog adding an optional field after compatibility tests.

### 7.1. Mandatory Criteria Before Dual-Read

Only fall back to v1 when all hold simultaneously:

1. Old keys carry **complete identity** (tenant/visibility/canonical params).
2. Old values have **compatible representations and complete fields** to construct v2 DTOs.
3. `sourceVersion`/`validUntil` are verifiable.
4. Independent authorization always runs.
5. Decoders use no unsafe deserialization.
6. A plan exists to turn off fallback.
7. Metrics track legacy HIT frequency.

If v1 lacks any security-critical identity, **do not read legacy just to boost HITs**.

## 8. Versioned Key Namespaces: Conventions and Examples

A namespace:

```text
app:env:domain:projection:keySchema:tenant:resource
```

Examples:

```text
shop:prod:product:card:k1:SKU123
shop:prod:product:card:k2:t1:SKU123
shop:prod:product-search:page:k4:t1:scope-17:<digest>
```

Components:

- `app/env`: avoid dev/staging/prod collisions.
- `domain/projection`: distinguish entity identity, search pages, and private views.
- `keySchema`: prevent mixing old/new interpretations.
- `tenant/visibility`: must come from verified scopes.
- `resource/query digest`: canonical, no raw PII/tokens.

### 8.1. Does App Release Belong in Every Key?

Not every release should change keys. Putting `appVersion` in the key on every UI bugfix colds the whole cache and destroys reuse. Change **`keySchemaVersion` only when the contract changes**, not automatically per CI build number.

### 8.2. Avoiding Unbounded Namespace Proliferation

Coexisting `k1, k2, k3` increases memory and Redis evictions. Set policies for:

- Business-bounded finite TTLs.
- Cut-off dates for old writers/readers.
- Cleaning up legacy keys once consumers vanish.
- Memory/quota bounds.
- Never run `FLUSHDB` or mass `KEYS/DEL` on shared Redis.

### 8.3. Typed Keys in JVM, Deterministic Bytes in Redis

Caffeine L1 can use immutable Java `record`s; Redis needs a stable encoder. Never use `record.toString()` or Java native serialization as a cross-release contract. When canonical keys have query parameters, sort/dedup SET filters while preserving sort-priority order.

## 9. Value Envelopes: Schema, Scope, and Source Age

An envelope payload:

```json
{
  "schemaVersion": 2,
  "projection": "ProductCard",
  "tenantId": "t1",
  "sku": "SKU123",
  "sourceVersion": 42,
  "generatedAtEpochMillis": 1796439600000,
  "validUntilEpochMillis": 1796439660000,
  "payload": {
    "name": "Keyboard",
    "priceMinor": 1250000,
    "currency": "VND"
  }
}
```

Timestamps are **illustrative data**, not default deadline settings. `validUntil` must be derived from authoritative snapshots/business SLAs.

### 9.1. Reader Validation

Before counting a Redis GET as a **logical HIT**:

```text
schemaVersion supported?
tenant/resource identity matches requested?
projection semantics accepted?
caller authorized for visibility scope?
now < validUntil?
sourceVersion >= required watermark?
payload fields present and meaning valid?
```

If any check fails, **reject as `STALE`/`INCOMPATIBLE`/`SCOPE_ERROR`**, never returning the value silently.

### 9.2. Envelopes Do Not Replace Authorization

Having `tenantId=t1` in the payload only verifies consistency; it does not authorize the caller. Auth must run at the use case/gateway **before cached values are returned**, including on Spring `@Cacheable` HITs.

### 9.3. Never Drop Hard Deadlines During Migration

Suppose an old entry has 5 seconds remaining and the v2 decoder converts it into a new DTO. **Do not put it with the full 60-second v2 TTL** if that extends source age. Use:

```text
remainingHardTtl = max(0, originalValidUntil - now)
newTtl = min(v2ConfiguredTtl, remainingHardTtl)
```

If the old entry **lacks a trustworthy `validUntil`**, consider skipping fallback and loading from source instead of guessing source age from Redis `PTTL`.

## 10. Old TTL, New TTL, and Rollback

Suppose v1 used a 30-minute TTL and v2 changes it to 60 seconds because pricing data needs higher freshness.

### 10.1. Common Mistakes

- Updating only v2's TTL config and expecting existing v1 Redis entries to shorten immediately.
- Reading v1 and copying to v2, resetting 60 seconds from migration time even though source data is already 29 minutes old.
- Old pod Caffeine still holds v1 snapshots even after Redis v2 updates.
- Rolling back to the old app 10 minutes later, causing the old app to read v1 30-minute TTLs violating the new freshness policy.

### 10.2. Resolution Approach

- When freshness policy changes, **separate namespaces or actively invalidate old entries** per SLA.
- Use hard `validUntil`/sourceVersion gates when metadata suffices.
- If old timestamps are untrustworthy, **reload the authoritative source**.
- On rollback, verify the old version **still meets active policy**; sometimes rolling back the app binary is unsafe even if old code still runs.
- Redis key TTLs differ from Caffeine L1, CDN/browser, and backup lifecycles.

### 10.3. Expiration Is Not Immediate Deletion

A key with a TTL can physically linger in Redis until lazy/active expiration; RDB/AOF/backups have separate retention. Never treat TTL as proof sensitive data has been purged from every copy.

## 11. Caffeine L1 in Mixed Deployments

Caffeine lives inside each JVM:

```text
Pod v1 L1: value schema v1, TTL 30m
Pod v2 L1: value schema v2, TTL 60s
Redis L2: holds both k1/k2
```

Characteristics:

- L1 does not auto-sync on Redis PUT/DEL.
- New v2 pods start with cold caches while v1 pods stay warm.
- Terminating v1 pods does not guarantee stopping old-version background jobs/event consumers.
- Bouncing traffic between v1 and v2 can expose users to differing representations during a window.
- Track hit rates **by release/pod age**, not just fleet averages.
- L1 values must be immutable/read DTOs, never mutable managed JPA entities or unnecessary secrets.

### 11.1. When Must Old L1 Be Cleared?

If permission/security policies or source semantics change, old L1 entries can become unsafe **even before TTL expires**. Options include:

- Stop routing/terminate old pods per procedure.
- Generation/epoch checks at an always-executed boundary.
- Invalidation events fanned out to every pod.
- Cache bypass for sensitive reads.
- Authoritative revalidation.

Do not expect `Redis DEL` to cause Caffeine on Pod B to MISS.

## 12. Redis L2, Cache Names, and Versioned Clients

Shared Redis across versions requires:

- Separate namespaces per key contract.
- Keys with TTLs and bounded memory policies.
- Appropriate ACLs/permissions per service account.
- Serializer codecs per schema/namespace.
- Metrics tagged by `namespace version` and endpoint/node.
- Never use `SCAN`/`KEYS` in production as an instant invalidation mechanism.
- Never use `FLUSHALL` or `FLUSHDB` to "clear v1 caches" when Redis shares sessions/control state.

### 12.1. Redis Evictions Create Additional Rollout Scenarios

Coexisting v1/v2 namespaces raise memory pressure, potentially raising `evicted_keys` and origin load. If control state (permission epochs, fencing watermarks) gets evicted uncontrolled, readers may re-accept stale values. **Correctness-critical data must never be treated like arbitrarily evictable cache keys.**

### 12.2. Redis Cluster and Topology Changes

If a Redis cluster rebalances during deployment, changing key distribution/latency simultaneously makes hit-rate attribution difficult. Monitor per-node/shard metrics, client timeouts, and origin QPS, and avoid bundling schema migrations with topology migrations in the same release whenever possible.

## 13. When Can Value Schemas Be Shared?

If v2 only adds an optional field:

```json
{"sku":"A","name":"Keyboard","priceMinor":1200000}
```

to:

```json
{
  "sku":"A",
  "name":"Keyboard",
  "priceMinor":1200000,
  "badge":null
}
```

you can keep the same key **only if**:

- Old JSON readers ignore unknown fields or are configured compatibly.
- New readers handle missing optional fields with safe defaults/validation.
- New fields do not alter old fields' meanings.
- Old writers do not erase/overwrite fields needed by new readers.
- Authorization and key identity are unchanged.
- Old/new codecs, null handling, and backward/forward tests all PASS.

### 13.1. JSON Changes That Are Not Obviously Safe

- New enum value `PREORDER` throws in old enum parsers.
- Number changing from integer to string.
- Price changing from integer VND to decimal USD under the same field name.
- `nullable` field becoming required.
- `List` changing from sorted IDs to an unordered set.
- Overly broad polymorphic deserialization whitelists.
- Old serializer omitting fields causing new readers to apply wrong defaults.

**Syntactic compatibility does not equal semantic compatibility.**

## 14. Expand → Migrate → Contract Mindset

For major changes, roll out in phases:

```mermaid
flowchart TD
    A[Expand: add safe reader/codec support] --> B[Deploy mixed versions, keep old contract]
    B --> C[Migrate: enable v2 keys/writers, budgeted prewarm]
    C --> D[Observe: v2 hits/loads/decodes, staleness, permissions]
    D --> E{Stable and rollback-ready?}
    E -->|No| F[Stop rollout / safe bypass / policy rollback]
    E -->|Yes| G[Contract: stop old writers/readers]
    G --> H[Await drain/TTL and safely clean old namespace]
```

This is a practical framework, not "change the key in one commit and call it done."

### 14.1. Expand — Make Readers Tolerant of the Transition

Deploy explicit decoders supporting old/new schemas before writers emit new values **only if read compatibility is safe**. Alternatively, deploy v2 key support dark before enabling v2 writes. Never open legacy fallback for keys lacking tenant/permissions.

### 14.2. Migrate — Introduce v2 Within Traffic/Capacity Budgets

- Enable v2 keys on canary pods.
- Warm v2 via live traffic or bounded prewarm.
- Monitor L2 MISSes, origin QPS, DB waits, payload bytes.
- If dual-writing, watch partial failures and ordering.
- Ensure v1 writes/events are still processed properly during coexistence.

### 14.3. Contract — Delete Legacy Only After Confirming Zero Consumers

- Confirm zero old web pods, scheduled jobs, or consumers/CLI tools remain.
- Confirm rollback window closed or old releases no longer need legacy data.
- Stop v1 writes; disable dual-read.
- Clean up v1 keys after TTL/drain with rate/capacity limits.
- Remove compatibility code and old-namespace metrics.
- Record migration history and lessons in runbooks.

## 15. Building the Compatibility Matrix Before Rollout

A plan upgrading v1 to v2 must answer **specifically across read and write paths**:

| Scenario | Old app v1 | New app v2 | PASS condition |
| --- | --- | --- | --- |
| v1 reads entry written by W1 | Yes | N/A | Baseline backward correctness |
| v1 reads entry written by W2 on same key | Possible | N/A | Enable only if truly forward-compatible |
| v2 reads entry written by W1 | N/A | Possible | Legacy adapter meets schema/scope/freshness |
| v2 reads entry written by W2 | N/A | Yes | v2 baseline correctness |
| W1 and W2 write same key | Yes | Yes | No version regression, no mixed representations |
| W1/W2 write separate namespaces | Yes | Yes | Each reader reads only valid namespace |
| Old invalidates key | Yes | Possible | v2 observes corresponding event/invalidation |
| New invalidates key | Possible | Yes | Old L1/L2 do not serve stale past SLA |
| Rollback to v1 | Yes | Stopped/reduced | v1 still reads data/DB and obeys policy |
| v2 hotfix changes key schema again | Possible | Possible | Consumers never confuse namespaces |

### 15.1. Key Decision Point

If both releases can write the same key, prove:

- Old and new values share **exact meaning**, not just parseability.
- Old/new writers never produce invalid JSON for each other.
- Write ordering never regresses `sourceVersion` in cache.
- Invalidation events reach every version needing them.
- TTL/permission changes cannot be improperly extended by old writers.

If unprovable, **split key namespaces** and control cold-start load—usually far safer.

### 15.2. Auxiliary Services Are Also Producers

Not only API servers: schedulers, batch syncs, message consumers, index builders, admin CLIs, and migration jobs may still run v1 code. Inventory all real producers/consumers before declaring v1 retired.

## 16. Dual-Read from v2 to v1: Only When Legacy Values Are Safe

Ordered dual-read:

```mermaid
flowchart TD
    A[Request authorized for tenant/view] --> B[GET k2]
    B --> C{v2 value valid?}
    C -->|Yes| D[Return v2]
    C -->|No/MISS| E{Legacy fallback security-reviewed?}
    E -->|No| F[Load authoritative source]
    E -->|Yes| G[GET k1]
    G --> H{Complete tenant, scope, schema, validUntil?}
    H -->|No| F
    H -->|Yes| I[Convert to safe v2 projection]
    I --> J[Bounded promote k2 with remaining TTL]
    J --> D
    F --> K[Validate, publish k2, return]
```

**Ordering matters:** authorization runs before any HIT. If Redis times out, do not treat it as a key MISS and silently fall back to legacy; that is `CACHE_ERROR`, needing its own fallback protocol with an origin budget.

### 16.1. Conditions Requiring Immediate Stop of Dual-Read

- Legacy key uses only resource ID while v2 requires tenant/visibility.
- Old value contains fields forbidden in the new projection.
- Old timestamps are untrustworthy, unable to prove hard freshness.
- Old `ALLOW` permissions may linger after revocation.
- Old JSON has ambiguous currency/price units.
- Old `sourceVersion` cannot compare against new watermarks.
- Legacy decoding carries unsafe deserialization risks.

One v1 HIT is insufficient proof of suitability. For private profiles, a temporary MISS is **far cheaper** than a data leak.

### 16.2. Counting Distinct Outcomes

```text
v2_cache_lookup_total{result=hit|miss|stale|error}
legacy_fallback_total{result=safe_hit|reject|miss|error}
legacy_promotion_total{result=success|rejected|error}
origin_load_total{reason=both_miss|stale|error}
```

These metric names are illustrative conventions; they do not appear automatically in Spring/Micrometer.

### 16.3. Stop Conditions

Set an explicit deadline in the rollout plan:

```text
T0 + release window:
  all old writers stopped
  legacy reads near 0 and no old scheduled consumers
  rollback window closed
  v1 TTL/retention reviewed
  disable legacy fallback via flag
```

"Temporary" dual-read without a sunset date quickly becomes long-term debt and complicates data deletion guarantees.

## 17. Dual-Write: Why Writing Both k1 and k2 Is Not Simple

A v2 writer wanting to keep old readers working:

```text
Database source v42
   ├── convert to old ProductCardV1 -> SET k1
   └── convert to new ProductCardV2 -> SET k2
```

**Dual-write should only be used when:**

- The old projection can be accurately built from the **new** source.
- It does not leak new data to the old audience.
- Old writers cannot later overwrite k1 with stale source snapshots.
- Partial failure (one SET succeeds, one fails) is handled.
- TTL/`validUntil` are accurate for both without extending stale ages.
- Invalidation works when 1 or 2 namespaces exist.
- Old apps remain safe enough to roll back to.

### 17.1. Dual-Write Is Not Atomic by Default

```text
SET k2(v42) -> SUCCESS
SET k1(v42 legacy projection) -> TIMEOUT
```

The system is now unsynchronized. This is typically **best-effort caching**, needing no ACID transaction across two SETs if the authoritative source can reload; however, clear metrics/TTL/fallbacks are needed, and security-critical reads must never use wrong old data.

Redis `MULTI`/Lua can be atomic **within compatible transactions/nodes/hash slots**, yet cannot make DB + Redis a single transaction or auto-invalidate Caffeine or CDNs.

### 17.2. Never Dual-Write Dangerous Permission Semantics

If v1 keys by global product ID while v2 adds tenant, writing a tenant-specific value into k1 makes old readers for other tenants see wrong data. **Never dual-write legacy representations if old semantics cannot be safely preserved.**

### 17.3. Alternative: Source-of-Truth Refill

When source budget allows, let v1 keep loading k1 and v2 keep loading k2 without dual-writing. It costs more source reads during overlap, yet reduces coupling and is safer when contracts diverge sharply.

## 18. Shared-Key Rollout: Only After Proving Backward/Forward Compatibility

Keeping `product:t1:SKU123` with two serializers can make sense when:

- v1 JSON readers ignore unknown optional fields.
- v2 readers handle missing optional fields.
- Business meaning/value types stay identical.
- TTL/freshness policies are unchanged or strictly compatible per contract.
- v1 writers can update values and v2 still reads them accurately.
- Serialization produces no new enums/types breaking old code.
- Security scope is unchanged.

### 18.1. Deploy Order When Value Format Changes

A pattern when backward/forward compatibility is designed:

1. Deploy **readers supporting both v1 and v2** while writers still write v1.
2. Verify the entire fleet runs compatible readers.
3. Enable v2 writers.
4. Monitor decodes/errors/TTL/versions.
5. Close the rollback window.
6. Drop the v1 codec once zero v1 producers remain and legacy entries drain.

However, if `R1` cannot decode `W2`, never enable v2 writers while R1 still receives traffic **on the same key**. When compatibility cannot be sequenced, split namespaces.

### 18.2. "Adding an Optional Field" Still Requires Testing

Old Jackson readers may be configured to fail on unknown properties; enum handling may be strict. Never deduce parser behavior from general JSON traits without testing the actual running library/configuration.

## 19. Spring Cache: Separating Cache Names Across Contracts

A clear strategy lets old readers use `productCardV1` and new readers use `productCardV2`:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductReaderV2 {
    private final ProductRepository repository;

    public ProductReaderV2(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCardV2",
        key = "#p0",
        unless = "#result == null"
    )
    public ProductCardV2 load(ProductKeyV2 key) {
        return repository.readV2(key.tenantId(), key.sku());
    }
}
```

`ProductRepository`, `ProductCardV2`, and `ProductKeyV2` are illustrative application types. `ProductKeyV2` needs immutable keys, use-case-verified tenant/visibility, and consistent canonical representation.

### 19.1. Different Cache Names Are Not Always Enough

If the Redis serializer uses a common prefix omitting the cache name:

```text
productCardV1 + key=SKU123 -> Redis SKU123
productCardV2 + key=SKU123 -> Redis SKU123
```

collisions still occur. Verify **actual Redis key prefixes on the cache manager**, not just the annotation `cacheName`.

### 19.2. Two Cache Names in One `CacheManager` Do Not Automatically Get Distinct TTLs

`CaffeineCacheManager("productCardV1","productCardV2")` with a single builder applies the same expiry/maxSize to both caches. If v1 and v2 need different TTLs, configure specific `CaffeineCache`s, custom cache-specific managers, or separate cache adapters; **test actual config** rather than inferring from cache names.

### 19.3. Auth Lives Outside Cached Methods

```text
Controller
  -> ProductUseCase.get(actor, tenant, sku)
        -> authorization.assertCanRead(actor, tenant, sku)
        -> ProductReaderV2.load(verified ProductKeyV2)
```

If auth sits inside the `@Cacheable` body, HITs can bypass it. Versioned keys do not replace security boundaries.

### 19.4. Spring Proxy / Self-Invocation

In standard proxy mode, calling `this.load(...)` from within the same bean bypasses the caching interceptor. During rollout, this can make canary metrics appear "different by version" even with matching keys. Integration tests must invoke via the Spring-managed proxy and verify source loads.

## 20. Java Example: Typed Key and Immutable v2 DTO

```java
public record ProductKeyV2(
        String tenantId,
        String sku,
        String visibilityScopeId) {}

public record ProductCardV2(
        String sku,
        String displayName,
        long priceMinor,
        String currency,
        long sourceVersion) {}
```

Keys must carry verified scopes; if `ProductCard` is truly tenant-public, `visibilityScopeId` can be an approved public-tenant scope. Never put client-controlled roles or tokens into keys.

### 20.1. Contract-Based Factory

```java
import java.util.Objects;
import java.util.regex.Pattern;

public final class ProductKeyFactory {
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,80}");

    public ProductKeyV2 create(
            VerifiedProductAccess access, String sku) {
        return new ProductKeyV2(
                safe(access.tenantId()),
                safe(sku),
                safe(access.visibilityScopeId()));
    }

    private static String safe(String value) {
        Objects.requireNonNull(value);
        if (!ID.matcher(value).matches()) {
            throw new IllegalArgumentException("invalid ID");
        }
        return value;
    }
}
```

`VerifiedProductAccess` is an illustrative type issued by the authorization layer. Never construct it directly from an `X-Tenant-Id` header. If `permissionEpoch`/ACLs change and representations depend on permissions, include the epoch in the key or use a corresponding authoritative gate.

### 20.2. Never Use `toString` as a Redis Key

`ProductKeyV2.toString()` or Java native serialization can change across refactors. Build a versioned canonical serializer, for example:

```text
shop:prod:product:card:k2:t1:scope-public:SKU123
```

Use `:` directly only when components are validated not to contain `:`. If IDs are free-form, use length-prefixing, canonical binary encoding, or normalized digests.

## 21. Redis Adapter: Read Validation Before Counting a HIT

An adapter using `StringRedisTemplate`, fixed-schema codec, and envelope:

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public record ProductEnvelopeV2(
        int schemaVersion,
        String tenantId,
        String sku,
        String visibilityScopeId,
        long sourceVersion,
        long validUntilEpochMillis,
        ProductCardV2 value) {}

public interface ProductV2Codec {
    ProductEnvelopeV2 decode(String serialized);
    String encode(ProductEnvelopeV2 envelope);
}

public final class ProductV2Cache {
    private final StringRedisTemplate redis;
    private final ProductV2Codec codec;
    private final ProductKeyFactory keys;

    public ProductV2Cache(
            StringRedisTemplate redis,
            ProductV2Codec codec,
            ProductKeyFactory keys) {
        this.redis = redis;
        this.codec = codec;
        this.keys = keys;
    }

    public ProductCardV2 find(
            VerifiedProductAccess access, String sku,
            long nowMillis, long minSourceVersion) {

        ProductKeyV2 identity = keys.create(access, sku);
        String key = v2Key(identity);
        String serialized = redis.opsForValue().get(key);

        if (serialized == null) {
            return null;  // True MISS; not Redis ERROR.
        }

        ProductEnvelopeV2 env = codec.decode(serialized);

        if (env.schemaVersion() != 2
                || !identity.tenantId().equals(env.tenantId())
                || !identity.sku().equals(env.sku())
                || !identity.visibilityScopeId().equals(
                        env.visibilityScopeId())
                || env.sourceVersion() < minSourceVersion
                || nowMillis >= env.validUntilEpochMillis()) {
            // Report schema/scope/stale rejection; do not serve.
            return null;
        }
        return env.value();
    }

    public void put(
            VerifiedProductAccess access, String sku,
            ProductEnvelopeV2 env,
            Duration boundedTtl, long nowMillis) {

        ProductKeyV2 identity = keys.create(access, sku);
        if (env.schemaVersion() != 2
                || !identity.tenantId().equals(env.tenantId())
                || !identity.sku().equals(env.sku())
                || !identity.visibilityScopeId().equals(
                        env.visibilityScopeId())
                || nowMillis >= env.validUntilEpochMillis()
                || boundedTtl.isNegative()
                || boundedTtl.isZero()) {
            throw new IllegalArgumentException("invalid snapshot");
        }

        long remainingMillis =
                env.validUntilEpochMillis() - nowMillis;
        long ttlMillis = Math.min(
                remainingMillis, boundedTtl.toMillis());

        if (ttlMillis <= 0) {
            return; // Do not publish expired data.
        }

        redis.opsForValue().set(
                v2Key(identity), codec.encode(env),
                Duration.ofMillis(ttlMillis));
    }

    private String v2Key(ProductKeyV2 id) {
        return "shop:prod:product:card:k2:"
                + id.tenantId() + ":"
                + id.visibilityScopeId() + ":"
                + id.sku();
    }
}
```

**Intentionally scoped example:**

- `VerifiedProductAccess` is a verified authority object. Authorization outside `find` must always precede cache use.
- `ProductV2Codec` must be a **fixed-schema safe serializer**, without broad polymorphic deserialization or uncontrolled Java native serialization.
- `find` returns `null` for rejected values only to illustrate the read path; production must distinguish MISS, STALE, SCHEMA_ERROR, and SCOPE_REJECT in metrics/logs/typed outcomes.
- Redis GET timeout/decoder exceptions **are not MISSes** and must never be silently swallowed.
- `put` enforces hard deadlines yet **does not stop an older writer from overwriting v42 with v41** if multiple writers share k2; production needs compare-and-publish when consistency contracts require it.
- L1 invalidation, CDC/outbox, capacity policies, and encryption are omitted here and must be integrated as needed.
- `Math.min` with milliseconds can suffer clock skew; use server/authoritative time and suitable budgets.
- A `schemaVersion=2` value does not automatically prove semantic correctness; tests must verify business contracts.

### 21.1. Never `put` from Legacy Merely Because It Decoded

The v2 cache adapter above **does not read k1**. If adding a legacy bridge, validate identity/visibility, `sourceVersion`, `validUntil`, and provenance; if old keys lack tenant, **you cannot bolt a client tenant onto an old value to make it safe**.

## 22. Blue–Green and Canary with Two Keyspaces

A decoupling strategy:

```text
Blue old:
  read/write product:card:k1:...

Green new:
  read/write product:card:k2:...

Database/source:
  authoritative for both
```

Strengths:

- Old readers are never broken by v2 serializers.
- Rollback simply shifts traffic back to the old app.
- Memory/hit/miss are observable per namespace.

Limitations:

- Two namespaces cause **double memory** during overlap.
- Versions can display differing data if freshness/policies diverge.
- Source backends can experience double loads.
- Rolling back the old app still requires compatibility with current source schemas and security policies; key splitting does not rescue this.
- Shared Redis resources contend for memory/CPU; blue/green apps do not isolate cache infrastructure by themselves.

### 22.1. Canaries Should Ramp Slowly by SLO

Ramps like **1% → 5% → 20% → 50% → 100%** are illustrative, not universal thresholds. Each step needs sufficient traffic/reuse observation and freshness checks while watching error budgets and rollback readiness.

### 22.2. Bounded Shadow Prewarming

New readers may run in the background to populate k2 without serving user responses, provided:

- Valid **authorization/policy and data minimization** apply.
- Production requests are never used to write raw credentials/PII out of scope.
- Bounded origin QPS/concurrency so the source never overloads.
- Old shadow writers cannot write invalid v2.
- Quick kill switch, telemetry, and expiration are present.
- Shadow outputs are not assumed accurate merely because they deserialized.

## 23. Races Between Old and New Writers

Shared-key case:

```mermaid
sequenceDiagram
    participant O as Old Loader v1
    participant DB as Source
    participant N as New Writer v2
    participant C as Cache
    O->>DB: Read sourceVersion=41
    DB-->>O: v41
    Note over O: O delayed
    N->>DB: Commit v42
    N->>C: Put v42 / invalidate
    O->>C: Late SET v41
    Note over C: Unconditional SET regresses cache to v41
```

### 23.1. What Does a Separate Namespace Help?

If v1 writes only `k1` and v2 writes only `k2`, old v41 cannot directly overwrite v2's `k2`. However:

- v2 **dual-reading k1** can still pick up v41 if fallback skips validation.
- v1 requests can still serve v41 while old pods take traffic.
- Invalidation events missing an old pod's L1 can leave stale data.
- On rollback, the old app can serve v41.

Splitting namespaces **reduces coupling**, rather than solving every consistency requirement.

### 23.2. Conditional Publish and Watermarks

When multiple writers share a namespace and need monotonic `sourceVersion`, publish only if the new version is not lower than the effective version. Redis Lua/transactions/CAS can compare versions inside entries, yet:

- If key v42 was DELeted/evicted, the entry's version vanishes; v41 can re-publish.
- If the source supports tombstones/revocations, keep watermarks/generations from a trusted authority immune to arbitrary eviction.
- Cross-region/replica lag needs dedicated policies.
- Wall-clocks do not replace monotonic `sourceVersion`/fencing tokens.

### 23.3. Never Rely on "Last Write Wins" for Correctness

"Whichever request reaches Redis last wins" reflects timing, **not source freshness**. A slow old loader must not be treated as a fresher snapshot merely because its PUT arrived later.

## 24. Event Invalidation During Coexistence Windows

A product change event:

```json
{
  "eventType": "ProductChanged",
  "eventSchemaVersion": 2,
  "tenantId": "t1",
  "sku": "SKU123",
  "sourceVersion": 42,
  "committedAt": "2026-12-05T03:00:00Z"
}
```

v1/v2 event consumers may differ:

- v1 understands `ProductChanged` v1, not new fields.
- v2 also understands query generations and role-related invalidations.
- Some old pods listen on Redis Pub/Sub while new pods listen on a message broker.
- Events arrive duplicate/out-of-order.
- Consumers are down when events fire.
- Stale caches linger in Caffeine L1 on pods that missed events.

### 24.1. Event Contracts Must Be Versioned and Backward-Compatible

- Version event schemas with clear required/optional fields.
- Test old consumers against new events before publishing.
- If incompatible, use separate topics/event bridges during mixed phases.
- Make events idempotent, carrying proper tenant/projection identity.
- Exclude raw PII/tokens from events unless necessary.
- Use `sourceVersion` to reject stale events.
- Include retries and dead-letter/lag monitoring when delivery must be durable.

### 24.2. Redis Pub/Sub Is Not a Durable Invalidation Guarantee

Redis Pub/Sub drops messages for disconnected subscribers; keyspace notifications are likewise not durable logs. If invalidations after DB commit must not be lost, consider transactional outbox/event logs + reconciliation/TTL fallbacks. `@TransactionalEventListener(AFTER_COMMIT)` provides in-process after-commit callbacks, not durability across crashes.

### 24.3. How Are Two Namespaces Invalidated Together?

Options:

- v1 event consumers invalidate `k1`; v2 invalidates `k2`.
- One compatibility consumer understands both formats and clears both within valid scope.
- Rely on short TTLs only when business freshness contracts allow.
- Generation keys prevent reusing old queries after source revisions advance.

Never run `DEL product:SKU123` assuming it cleared `product:card:k1...`, `product:card:k2...`, Caffeine across all pods, and cached search result pages.

## 25. Cache Stampede When Starting Namespace v2

When v2 switches to `k2`, all `k2` keys may be absent:

```text
Before deploy:
  L1 v1 HIT = 90%
  Redis k1 HIT = 85% of v1 L1 misses

Immediately after switch:
  L1 v2 cold
  Redis k2 cold
  many requests -> origin
```

Risks:

- DB CPU/IO, connection pool waits, and p99 climb.
- Hot keys hit concurrently by multiple pods.
- Cache SET v2 raises Redis CPU/network/memory load.
- Retry amplification turns a failure into a storm.
- Temporary dual-write adds extra write pressure.

### 25.1. Stampede Protection and Source Limits

- L1 per-key single-flight inside each JVM.
- When needed, Redis/distributed coordination with proper fencing/TTL/owner semantics; never assume a simple lock guarantees correctness.
- Origin bulkhead/rate limiter **after coalescing** so waiting followers do not hold permits idly.
- Bounded queues, timeouts/deadlines, retry budgets/circuit breakers.
- Bounded prewarm for known hot keys after security validation.
- Traffic rollout ramps to limit simultaneous cold traffic.
- Capacity headroom and tests across 100 hot keys and 100,000 unique keys.

### 25.2. Do Not Prewarm Every Query

Query caches with many filter/sort/page combinations have very high cardinality; prewarming all of them adds load with little reuse. Measure the hot set and apply selective admission, warming only keys with expected reuse.

## 26. Redis Capacity While Holding v1 and v2 Simultaneously

A simple estimate:

```text
Old namespace:
  1,000,000 entries × 2 KiB ≈ 1.91 GiB payload

New namespace:
  1,000,000 entries × 3 KiB ≈ 2.86 GiB payload

Combined payload ≈ 4.77 GiB
```

This is **payload bytes only**, excluding Redis key/metadata/allocator overhead, fragmentation, replicas, AOF/replication buffers, and memory pressure. Real numbers must be measured per Redis deployment.

### 26.1. Eviction During Overlap

- `maxmemory` can evict both k1 and k2 before TTL.
- A cold, larger v2 namespace can depress k1 hit rates, impacting old traffic.
- `noeviction` can fail v2 cache PUTs even while `evicted_keys` stays flat.
- One hot shard can fill memory before the cluster aggregate.
- Per-pod Caffeine L1 also needs headroom; rolling pods can raise aggregate heap footprint.

### 26.2. Mitigations

- Cap TTLs, capacities, and per-namespace quotas/placement where feasible.
- Measure real payload sizes and key cardinality.
- Load-test peak mixed-version scenarios.
- Consider separate Redis instances if blast radius/security requires it.
- Schedule budgeted legacy cleanup instead of scanning/deleting the whole keyspace indiscriminately.
- Ensure control state like generations/watermarks cannot be evicted into correctness failures.

## 27. Metrics and Dashboards for Mixed-Version Deployments

Do not rely on one fleet-wide "95% cache hit rate." At minimum, track:

| Group | Metric/dimensions |
| --- | --- |
| Deployment | App release, pod age, active old/new instances |
| Lookup | HIT/MISS/STALE/ERROR/BYPASS by `cacheName`, tier, namespace version |
| Legacy migration | Legacy fallback accepted/rejected, promotion success/failure |
| Serialization | Decode errors, unsupported schemas, type/field validation rejects |
| Data correctness | `sourceVersion` regressions, hard deadline rejects, stale served |
| Security | Cross-tenant/scope rejects, auth-on-HIT tests, permission epoch mismatches |
| Source | Actual origin LOAD QPS, success/failure, p95/p99 latency |
| Stampede | Coalesced waiters, loader concurrency, bulkhead rejections |
| Invalidation | Commit-to-invalidation lag, duplicates/failures, pod propagation |
| Capacity | Redis used memory/RSS/`evicted_keys`, namespace keys/bytes, L1 heap/GC |
| API | Request p95/p99, 5xx/503, canary vs. stable traffic split |
| Rollback | Old reader DB compatibility, legacy namespace retention/readiness |

### 27.1. Low-Cardinality Tag Examples

```text
cache="productCard"
tier="redis_l2"
key_schema="k2"
app_release="v2"
result="stale"
```

Never use raw cache keys, tenant/user IDs, emails, bearer tokens, or arbitrary query strings as metric labels due to cardinality and privacy risks.

### 27.2. Distinguish Storage HIT from Valid HIT

Redis holds a v1 key, yet the v2 reader rejects it for old schema or `sourceVersion`. Never count a Redis GET returning bytes as a successful business HIT; separate `storage_hit` from `validation_rejected{reason}` or use typed outcomes.

### 27.3. Compute Hit Rate Using the Right Denominator

If L1 HIT is 80% and L2 HIT is 75% **of L1 MISSes**, overall cache-served fraction is:

\[
H = 0.80 + (1-0.80)\times0.75 = 0.95
\]

However, mixed deployments introduce errors, bypasses, legacy fallbacks, and stale rejects; this formula holds only under sequential read-path assumptions. Never add 80% + 75%.

## 28. Example Cold-Start Sizing and Source Budget

Suppose an app workload sees:

```text
10,000 requests/s
Old valid overall hit = 95%
Old origin logical miss = 5%  -> 500/s

New k2 completely cold at switch:
  10,000 requests/s -> can generate many logical misses

DB safe budget:
  1,200 actual loads/s
```

If every cold request hits the source, demand reaches 10,000/s, exceeding the budget by **8.3×**. Single-flight cuts duplicate loads per key, yet is insufficient for high-cardinality traffic.

### 28.1. Pre-Rollout Safeguards

- Keep initial canary traffic within budget.
- Prewarm cache-eligible hot keys with concurrency/rate caps.
- Configure origin bulkheads, timeouts, and retry budgets.
- Monitor `actual_source_loads/s`, never inferring purely from MISSes.
- Maintain a rollback/bypass policy: rollback can reuse warm k1 **only if k1 remains secure and fresh**.
- For fast cutovers, scale source capacity deliberately or extend the warming window.

## 29. Step-by-Step Rollout Runbook with Checkpoints

A rollout plan should state **who decides**, **what is measured**, **when to stop**, and **how to roll back**.

### 29.1. Pre-Deploy: Inventory and Compatibility Review

- [ ] Inventory old/new web pods, jobs, event consumers, admin scripts.
- [ ] Classify changing cache names/namespaces.
- [ ] Verify key identities include tenant/visibility/canonical params.
- [ ] Build `R1/W1`, `R1/W2`, `R2/W1`, `R2/W2` matrix.
- [ ] Verify rollback binary/database schema compatibility.
- [ ] Document value envelopes, `sourceVersion`, `validUntil`, `queryRevision`.
- [ ] Lock strategy: shared key, k2, dual-read, dual-write, or no-cache.
- [ ] Define stop conditions for API p99, error budget, origin QPS, stale/permission violations.
- [ ] Confirm sufficient Redis/Caffeine headroom during overlap.
- [ ] Pass security scope, old reader/new writer, partial writes, and event ordering tests.
- [ ] Assign owners for deployment, database, Redis, and security response.

### 29.2. Expand

1. Deploy migration-capable code/codecs **with v2 writer off** if sharing formats.
2. Enable namespace/schema/version metrics alongside redacted tracing.
3. Verify old readers do not fail.
4. If DB schema needs expansion, sequence changes so both releases stay compatible.
5. Keep feature flags explicit and rollback-safe.

### 29.3. Migrate

1. Enable v2 for a controlled traffic slice.
2. Monitor valid HITs, decode errors, rejects, origin LOADs, capacity, p99.
3. Enable prewarm/dual-read/dual-write **only if reviewed**.
4. Verify events from both old and new writers reach all consumers.
5. Retain old readers/writers while live traffic needs them; do not delete k1 early.
6. Ramp canary within error budget and actual warm progress.

### 29.4. Contract

1. Confirm zero old producers or rollback paths require legacy.
2. Disable dual-write and legacy fallback via flags.
3. Observe legacy lookup/publish metrics at zero for a sufficient window.
4. Wait out TTL/drain per retention policy.
5. Clean up legacy namespaces via bounded mechanisms without disrupting shared Redis.
6. Remove temporary compatibility code in a separate release.
7. Update runbooks and regression tests for future migrations.

### 29.5. Illustrative Stop/Go Gates

| Gate | GO when | STOP/ROLLBACK when |
| --- | --- | --- |
| Correctness | Zero cross-tenant/permission violations | Any scope leak or staleness past policy |
| Decode | Unsupported schemas handled safely | Decode errors climb, impacting users |
| API | p95/p99/error budgets within thresholds | Latency/errors exceed budget |
| Source | Actual LOAD within safe QPS/concurrency | DB pool wait/timeouts climb dangerously |
| Memory | Redis/L1 retain headroom | Eviction churn or cache SET failures |
| Event | Invalidation lag within SLA | Duplicate/out-of-order events resurrect stale data |
| Rollback | Old binary still reads DB and obeys auth policy | Old binary has security/freshness defects |

Exact thresholds must come from SLOs/benchmarks; no default numbers fit all systems.

## 30. Rollback: Safe Recovery Differs from Fast Recovery

"Sending traffic back to v1" is merely routing rollback. **Safe rollback** requires v1 to still obey current data schemas and security policies.

### 30.1. Case A: Separate v1/v2 Keyspaces and v1 Still Valid

```text
v1 reads/writes k1
v2 reads/writes k2
DB schema backward-compatible
permissions unchanged
```

Traffic can route back to v1, using k1 if entries remain fresh/valid. Check k1 TTL, invalidations following v2 writes, and any surviving old pods' L1.

**Risk:** k1 holds old snapshots that missed events due to v2 event schema changes. If freshness cannot be proven, purge/bypass k1 and reload from the source.

### 30.2. Case B: v2 Changed Permission Semantics

```text
V1 allowed visibility A
V2 policy revoked A
```

Rolling back the v1 binary may be **forbidden** if it serves data under the old policy. Instead:

- Keep the new security authority/permission gateway.
- Disable the broken cache/feature without rolling back security-critical policies.
- Use a hotfix/forward fix if old releases cannot enforce permissions.
- Purge invalid legacy entries and run incident response if leaked.

**Never prioritize availability by serving revoked cached ALLOWs.**

### 30.3. Case C: v2 Made Incompatible DB Schema Changes

If v2 dropped columns/tables required by v1, app rollback fails even if Redis k1 remains. Use **expand/contract DB migrations** to avoid breaking old schemas during the rollback window, and validate backfill data semantics.

### 30.4. Practical Rollback Steps

1. Scope the incident: cache decode, origin load, wrong values, Redis errors, or permission leak?
2. On a leak, **stop serving unsafe content first**, disabling the affected cache path.
3. Freeze/ramp down v2 traffic/writers as appropriate.
4. Verify the old release remains source- and security-policy-compatible.
5. If old keys are untrustworthy, disable v1 caching or run targeted purges before cutting back.
6. Route traffic under control, monitoring origin QPS and p99 to prevent rollback stampedes.
7. Verify event consumers, jobs, and schema migrations have no remaining conflicts.
8. Preserve metrics, audits, and incident chronologies; never erase controlled evidence rashly.
9. Do not rush to wipe the v2 namespace if a forward-fix/hotfix needs valid data and retention permits.
10. Once stable, analyze key/schema/protocol defects and add regression tests.

## 31. Pre-Release Compatibility Test Matrix

| Test case | Input / Interleaving | Expected |
| --- | --- | --- |
| R1 reads W1 | Legacy key/JSON | Correct baseline |
| R2 reads W2 | V2 key/envelope | Valid HIT |
| R2 reads W1 | Legacy schema | Safe adapter or reject/reload |
| R1 sees W2 | Shared key if any | Never mis-deserialize/return wrong data |
| T1/T2 same SKU | Warm t1, request t2 | Zero cross-tenant leaks |
| ADMIN/MEMBER | Warm privileged, request limited | Never return privileged fields |
| Revoke-on-HIT | Warm ALLOW, revoke | DENY within SLA |
| Missing old `validUntil` | Legacy fallback | Reject unless freshness provable |
| TTL k1→k2 | Legacy 5s left | Never reset to 60s |
| W1/W2 race | Old v41 arrives after v42 | Never serve version regression |
| Key evicted | Watermark absent on entry | Never resurrect v41 violating contract |
| Partial dual-write | SET k2 OK, k1 timeout | Request safe, error measured |
| Redis outage | GET timeout | ERROR separate from MISS, origin bounded |
| Caffeine pod B | B L1 holds v41, Redis v42 | Never serve stale past SLA |
| Source rollback | DB transaction rollback | Never publish uncommitted v42 |
| Event retry | Duplicate `ProductChanged` | Idempotent, no wrong version |
| Event lost/delayed | Consumer disconnect | Recovery/TTL within SLA |
| Query result | Entity changes filter/sort | Accurate page membership/counts |
| Rolling schema | Old/new codecs + null/enum | Fail-safe, matrix-compliant |
| CDN old/new | Headers/ETag/Vary | Never mix personal/public responses |
| Canary cold-start | New k2 MISS burst | Source load within budget |
| Rollback | Old app reads source | Schema/permission compatible |
| Capacity overlap | K1+K2 near `maxmemory` | Never evict control state/overload DB |
| Security logs | Codec error | Zero payload/PII/secrets logged |

### 31.1. Do Not Just Test JSON Parse Success

An old value might parse cleanly yet:

- Price is in a different unit.
- Tenant is missing.
- Sensitive fields that should not be cached are present.
- `sourceVersion` is too old.
- Permission was revoked.
- `validUntil` expired.
- Query page retains old membership.

Tests must verify **semantics** and authorization on HITs.

### 31.2. Test All Four Old/New Combinations

A CI/staging environment can run two reader/writer versions or fixtures:

```text
W1 serialized sample -> R1
W1 serialized sample -> R2
W2 serialized sample -> R1 (if shared)
W2 serialized sample -> R2
```

Golden fixtures must carry distinct values to catch silent type coercion, field defaults, and missing security scopes.

### 31.3. Testcontainers Example: Two Non-Colliding Namespaces

Unit-testing two different key strings does not prove the real Redis client uses the right namespaces. Run CI tests against isolated Redis using Testcontainers and Jedis (or substitute your project's Lettuce/Spring Data Redis):

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import redis.clients.jedis.Jedis;

@Testcontainers
class MixedVersionRedisIntegrationTest {
    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>("redis:7-alpine")
                    .withExposedPorts(6379);

    @Test
    void legacyAndNewKeysDoNotOverwriteEachOther() {
        String legacy = "shop:prod:product:card:k1:SKU123";
        String newer = "shop:prod:product:card:k2:t1:public:SKU123";

        try (Jedis client = new Jedis(
                redis.getHost(), redis.getMappedPort(6379))) {
            client.set(legacy, "legacy-v1");
            client.set(newer, "new-v2");

            assertEquals("legacy-v1", client.get(legacy));
            assertEquals("new-v2", client.get(newer));

            client.del(legacy);
            assertNull(client.get(legacy));
            assertEquals("new-v2", client.get(newer));
        }
    }
}
```

This test **only** proves isolation at the key/GET/SET/DEL level. A production suite must also use real v1/v2 codecs, TTL/PTTL, tenant/visibility validation, rollback reads, Redis timeouts, stale writes, and multi-pod invalidation. Pin image/driver versions per project, use synthetic values, and never run against production Redis or real data.

## 32. JUnit 5: Compatibility and Schema Boundaries

An example using DTO records from two schemas, intentionally refusing to let v2 "guess" currency when legacy cannot prove it.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ProductCompatibilityTest {
    record LegacyProductV1(
            String sku, long priceMinor) {}

    record ProductCardV2(
            String sku, long priceMinor, String currency,
            long sourceVersion) {}

    @Test
    void legacyPayloadWithoutCurrencyCannotBeAutoPromoted() {
        LegacyProductV1 old =
                new LegacyProductV1("SKU123", 1000000);

        // New representation requires currency + sourceVersion.
        assertFalse(canSafelyPromote(old));
    }

    private boolean canSafelyPromote(LegacyProductV1 old) {
        // A real adapter needs trusted currency/source version
        // metadata, compatible key scope and hard validUntil.
        return false;
    }

    @Test
    void newValueMustKeepRequiredFields() {
        ProductCardV2 v2 = new ProductCardV2(
                "SKU123", 1000000, "VND", 42);
        assertEquals("VND", v2.currency());
        assertTrue(v2.sourceVersion() >= 42);
    }
}
```

**Limitation:** `canSafelyPromote` here is an intentionally conservative stub illustrating the "insufficient metadata ⇒ reject" policy; production adapters must accept real authority contexts and validation. To test JSON, use the project's real Jackson/codec with golden bytes. The test above demonstrates business invariants, not serializer verification.

### 32.1. JUnit: Separating Key Schemas Between Releases

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class VersionedKeyTest {
    @Test
    void newKeyNeverReusesLegacyGlobalKey() {
        String sku = "SKU123";
        String oldKey = "shop:prod:product:card:k1:" + sku;
        String newKey = "shop:prod:product:card:k2:t1:public:" + sku;

        assertNotEquals(oldKey, newKey);
        assertTrue(newKey.contains(":k2:t1:"));
    }

    @Test
    void twoTenantsMustNotShareV2Key() {
        String t1 = "shop:prod:product:card:k2:t1:public:SKU123";
        String t2 = "shop:prod:product:card:k2:t2:public:SKU123";

        assertNotEquals(t1, t2);
    }
}
```

This is a **golden-format illustration**; stronger tests call the **real key factory** with two verified scopes and inspect actual Redis key bytes, rather than hardcoding two literals to prove they differ.

### 32.2. JUnit: Testing Hard TTL on Promotion

```java
import static org.junit.jupiter.api.Assertions.*;

class DeadlineTest {
    @org.junit.jupiter.api.Test
    void promotionNeverExtendsSourceDeadline() {
        long sourceValidUntilMillis = 60_000;
        long nowMillis = 55_000;
        long configuredV2TtlMillis = 60_000;

        long promotedTtlMillis = Math.min(
                configuredV2TtlMillis,
                Math.max(0, sourceValidUntilMillis - nowMillis));

        assertEquals(5_000, promotedTtlMillis);
    }

    @org.junit.jupiter.api.Test
    void expiredValueCannotBePromoted() {
        long remaining = Math.max(0, 60_000 - 61_000);
        assertEquals(0, remaining);
    }
}
```

This uses test-controlled relative timestamps; production also requires checking clock skew, Redis `PTTL`, and source authority deadlines.

### 32.3. Testing Value Compatibility with Real Codecs

Beyond unit tests, generate serialized fixtures from W1/W2 using **the exact code/codec of each version** and feed them to R1/R2. If unknown JSON fields, nulls, enums, or numeric types break, tests catch them. Never hand-craft an idealized fixture unrepresentative of real data.

## 33. Fault Injection: What to Observe?

### 33.1. Redis GET/SET Timeout

```text
GET k2 -> timeout
GET k1 -> optional? per policy, NEVER treat timeout as MISS
Origin load -> within budget only
SET k2 -> timeout
Response -> valid source result or controlled error
Metrics -> cache_error, publish_error, origin_load
```

If Redis times out 100% and 10,000 requests/s fall back to DB simultaneously, bulkheads/rate limiters/circuit breakers are essential. Tests must check not just exceptions, but actual origin concurrency and API responses.

### 33.2. Deserialization Errors from Mixed Writers

- W2 writes a new enum/type to a shared key.
- R1 reads that entry.
- If R1 cannot decode, the service must fail safely per contract; never cache exceptions as empty.
- `unsupported_schema`/`deserialize_error` metrics increment.
- Rollback plans must recognize the shared keyspace is "contaminated" with v2 payloads; consider splitting namespaces or targeted purges.

### 33.3. Delayed Invalidation Events

- W2 commits v42.
- Delay the event reaching Pod v1.
- Pod v1 L1 holds v41.
- Assert behavior conforms to freshness/revocation SLOs.
- When the event finally arrives, consumers are idempotent and do not downgrade epochs.

### 33.4. Pod Termination Mid-Write

- DB commit succeeds, yet the process crashes before cache PUT/DEL.
- Redis retains v41 until event/reconciliation/TTL.
- Verify outbox/retries and stale gating.
- Never claim `@Transactional` + cache annotations are automatically ACID.

### 33.5. Memory Pressure

- K1/K2 both hold hot keys.
- Redis `evicted_keys` rises or `noeviction` fails SETs.
- Canary L2 HITs drop; source LOADs rise.
- Test origin budgets and rollback readiness; never wipe all of Redis just to reset metrics.

## 34. Query Caches, Lists, and Authorization Across Version Changes

`productById` detail caches have different identities from search page caches.

```text
k1 query:
  filter=category:keyboard, sort=price_asc, page=0

k2 query:
  tenant=t1, visibility=members, currency=VND,
  filter=category:keyboard, sort=price_asc, page=0,
  queryRevision=83
```

A query algorithm change can:

- Change sorting tie-breakers.
- Add price conversion/currency.
- Change stock/visibility filters.
- Change count/facet semantics.
- Change cursor encoding or stable pagination.

If v2 falls back to k1 without checking new dimensions, users may get **another audience's membership**, mis-ordered pages, or wrong currencies. Never try to "fix" it by hydrating v2 `ProductCard`s onto IDs from a v1 page: IDs, counts, and rankings can still be wrong.

### 34.1. Testing Source Changes During Overlap

1. K1 holds a result page at revision r18.
2. W2 changes price/visibility; index revision r19.
3. K2 queries must use r19 or be invalidated within SLA.
4. v1 readers may serve r18 only if the old domain contract still permits it.
5. Rollback tests must not elevate stale page r18 to source truth.

### 34.2. Key Cardinality and Memory

Adding version + tenant + principal + filter/sort/page multiplies entries. Never strip visibility scope to save memory; instead consider **caching safe common projections**, selective admission, aggregate TTLs, or not caching high-cardinality results.

## 35. HTTP/CDN and Browsers Also Have Version Migrations

A v2 release changing URL schemas or response headers:

```http
GET /catalog?currency=VND
Vary: Accept-Language
Cache-Control: public, max-age=30, s-maxage=120
```

While both v1 and v2 serve responses:

- Shared CDN caches can HIT before requests ever reach Spring.
- `Vary` and cache keys may omit currency, locale, or user scope.
- `ETag` must not reuse an old validator for a semantically different version.
- Browsers may hold old assets/service workers longer than web pods live.
- Adding `no-store` does not purge objects already cached prior to deployment.

### 35.1. Versioned Static Assets

Public JS/CSS with content hashes in URLs:

```text
/app.7b2f.js
/app.8c3a.js
```

can be cached long-term when a new URL is issued on every byte change. However, HTML entrypoints, APIs, and auth-dependent data require separate policies. Never mark personalized responses `immutable`.

### 35.2. Private API Rollout

For `/me/orders`:

- User-specific responses must carry `private` or `no-store` per policy to prevent unauthorized shared CDN caching.
- Test user A warming the edge and verify user B at the same URL never receives A's body.
- During an incident, disable unsafe shared caching and purge old objects.
- When permission policies change, never use stale edge responses to bypass auth.

## 36. Security/Privacy Checklist for Mixed Deployments

1. Does the v1 key lack tenant/permission dimensions required by v2?
2. Could v2 accidentally read global k1 for a tenant-specific request?
3. Do old values hold raw secrets, password hashes, or unnecessary PII?
4. Do new payloads add sensitive fields that old readers mishandle?
5. Are HMAC/key secret versions rotated and tested only with non-production keys?
6. Do encryption/serializer schema migrations preserve authenticated scopes?
7. Does authorization always run on HITs for both v1 and v2?
8. Do policy revocations propagate across Caffeine L1/CDNs and old pods?
9. Do legacy fallbacks enforce hard `validUntil` and `sourceVersion` gates?
10. Do Redis ACLs/network/TLS work for both old and new service accounts?
11. Do logs/metrics avoid printing raw keys/payloads/user IDs?
12. Could stale ALLOWs or old query membership leak private groups?
13. Do backups/Redis persistence have retention distinct from active TTLs?
14. Does rolling back to v1 reopen a fixed security vulnerability?
15. Does legacy cleanup honor deletion/retention policies without wiping unrelated data?

**Never auto-enable dual-read/dual-write for sensitive data** purely for performance. When old contracts lack security guarantees, dropping old caches is the right call.

## 37. Anti-Patterns and Real-World Outcomes

| Anti-pattern | Why is it wrong? | Right direction |
| --- | --- | --- |
| Putting `appVersion` in keys on every deploy | Cache stays cold | Change `keySchema` only when contract changes |
| v1/v2 writing same key with different serializers | Deserialization breaks | Tested compatible codecs or separate namespaces |
| New reader blindly falls back to all k1 | Missing scope/TTL | Legacy fallback only when policy-verified |
| Dual-writing tenant view into global key | Cross-tenant leak | Never dual-write if semantics differ |
| Resetting TTL after legacy conversion | Extends source age | Preserve `validUntil`/remaining TTL |
| Last-write-wins for source snapshots | Late old loader regresses data | Compare `sourceVersion`/fencing |
| Storing `sourceVersion` only in DELeted key | Cannot stop stale resurrection | Durable watermarks/generations |
| Treating Redis DEL as clearing all L1s | Other pods still hold data | Events/epochs/read barriers |
| Treating Pub/Sub as a durable event log | Subscribers miss events | Outbox/durable brokers/reconciliation |
| Assuming app rollback is always safe | DB/policy may have changed | Test rollback security/schemas |
| Keeping "temporary" dual-write indefinitely | Double memory/cost/races | Explicit sunset gate |
| `FLUSHDB` to delete k1 | Wipes unrelated/shared keys | Targeted budgeted cleanup |
| Raising TTL to rescue canary HITs | Risks breaking freshness | Prewarm/budgets/SLA tuning |
| Treating Redis ERROR as MISS | Hides outages, floods DB | Separate ERROR and bounded fallback |
| Tracking only global HIT rate | Hides decode errors/staleness | Per-version/tier/namespace metrics |
| Testing only v2 reading v2 | Misses mixed/rollback paths | All four read/write combinations |
| Testing only JSON parsing | Misses semantics/permissions | Valid HIT/tenant/version/TTL tests |
| Adding optional field without testing v1 reader | Strict decoders can throw | Real codec fixtures |
| Assuming blue–green apps isolate caches | Shared Redis remains shared | Namespace/instance isolation |
| Assuming hot local Caffeine means healthy Redis | Redis evictions can be masked | L1/L2 and origin QPS panels |
| Prewarming every query | High-cardinality low-reuse keys | Capped hot-set admission |
| Contracting DB before retiring old binaries | Rollback crashes | Expand–contract schemas |
| Leaving old workers running forever | v1 producers keep writing | Inventory/drain jobs/consumers |
| Skipping auth because k2 contains tenant | Keys do not grant permissions | Auth before cached reads |

## 38. Operational Completion Checklist

- [ ] Accountable owner assigned for migration and rollback.
- [ ] Complete inventory of producers/consumers across web/jobs/events.
- [ ] **Readers × writers** compatibility matrix built.
- [ ] Key schema, value schema, projection, policy epoch, `sourceVersion`, and `queryRevision` distinguished.
- [ ] Old/new schema tests use real codecs and golden fixtures.
- [ ] Tenant/role/ACL/revoke security tests PASS on warm caches.
- [ ] Shared keys used only when forward/backward compatibility is proven.
- [ ] Separate v2 keys used when scope/semantics change.
- [ ] Dual-read enabled only with trusted legacy identity/`validUntil`/`sourceVersion`.
- [ ] Dual-write has an owner for partial failures, retries, and metrics.
- [ ] Redis/Caffeine TTLs never extend source age.
- [ ] Stale loader/`sourceVersion` races tested.
- [ ] Invalidation events reach both old/new consumers; after-commit recovery clear.
- [ ] Query pages/counts/facets invalidated properly.
- [ ] Redis/heap capacity covers overlapping namespaces.
- [ ] Cold-start prewarm has QPS/concurrency budgets.
- [ ] Metrics/alerts segmented by release, tier, `keySchema`, staleness, origin load.
- [ ] Canary stop/go gates quantified against SLOs.
- [ ] Rollback tests confirm DB schema and security policy compatibility.
- [ ] Legacy traffic/drain criteria and sunset date documented.
- [ ] Never run `FLUSHALL`/`FLUSHDB` or global `KEYS` to clear legacy.
- [ ] Sensitive data/PII never leaked via keys/logs/metrics.
- [ ] Post-contract, old namespaces and compatibility code removed under control.

## 39. Comprehensive Case Exercise

An e-commerce platform has:

```text
12 Spring Boot pods, 30-minute rolling deployment
Caffeine L1 on each pod
Redis L2 shared across multiple services
PostgreSQL authoritative source
8,000 app requests/s, old overall valid HIT 94%
DB safe origin budget 1,000 loads/s
Caffeine L1 TTL 10m, Redis L2 TTL 30m
Redis maxmemory near 75%
```

V1:

```text
Key: product:SKU123
Value: {"sku":"SKU123","price":100}
No tenant, currency, sourceVersion, validUntil.
Search page cached only by category + page.
```

V2:

```text
Key: shop:prod:product:card:k2:t1:public:SKU123
Value: schemaVersion=2, tenant=t1, currency=VND,
       priceMinor=1000000, sourceVersion=42, validUntil=T+60s
Search key includes tenant, visibility, filters, sort, page,
          currency, queryRevision.
```

Additional events:

- V1 and V2 coexist for 30 minutes.
- V1 jobs keep emitting old-format `ProductChanged` after v1 web pods drain.
- V2 canary proposes dual-reading from global `product:SKU123` into k2.
- A developer wants to dual-write v2 values into the global key so v1 gets HITs.
- V2 source loads `Product` v41 slowly; v2 writer commits v42 meanwhile.
- V2 requires immediate permission revocation; v1 ALLOW TTL is 10 minutes.
- A v1 pod's Caffeine keeps product v41 even after Redis v2 updates.
- V2 Redis keys push memory near `maxmemory` and `evicted_keys` rises.
- Redis GET times out; DB fallback risks exceeding the safe budget.
- V2 product search query changes price-filter semantics.
- A rollback plan reverts v2 to v1 after a DB migration dropped a column used by v1.

### 39.1. Questions

1. List at least six version types to distinguish in this scenario.
2. Why shouldn't the app build version be in every release's keys?
3. Is the global v1 key safe for tenant t1 to dual-read?
4. Why is v2 dual-writing tenant-specific values into the global v1 key dangerous?
5. When can a shared key be kept if v2 only adds an optional field?
6. Build the R1-W1, R1-W2, R2-W1, R2-W2 reader/writer matrix.
7. If R1 cannot decode W2, is enabling W2 on a shared key while R1 still gets traffic allowed?
8. Why doesn't JSON decoding success prove values are compatible?
9. Since v1 lacks `sourceVersion`/`validUntil`, can v1 be promoted to v2 with a 60-second TTL?
10. Does v2 need tenant/visibility in the key if the JSON value already carries `tenantId`?
11. Does authorization inside a `@Cacheable` body run on a HIT?
12. With 5 seconds of hard TTL left, what TTL should v2 promote into Caffeine?
13. If a v1 writer PUTs v41 after a v2 PUT of v42 on the same key, what error occurs?
14. Is a version inside the entry enough against stale writes if the key is DELeted/evicted?
15. Does splitting k1/k2 completely eliminate stale L1 on v1 pods?
16. Why doesn't changing a Redis value invalidate other pods' Caffeine?
17. Do Pub/Sub notifications guarantee every consumer receives invalidations?
18. Why must we know v1 jobs still run even after web v1 pods drain?
19. How do dual-write partial failures occur?
20. Give two examples of data that should not be dual-written for security semantics.
21. If v2's k2 is brand new, how can origin loads exceed the budget?
22. Does per-key single-flight solve 100,000 unique search keys?
23. With shared Redis near `maxmemory`, what impact can k1+k2 cause?
24. With Redis policy `noeviction`, does `evicted_keys=0` prove there are no errors?
25. Why doesn't a 10% traffic rollout always generate exactly 10% source load?
26. Name four key metrics when a canary newly enables k2.
27. Why doesn't a 95% global cache hit rate prove the rollout is correct?
28. V2 search queries added price/currency/ACL; can it fall back to v1 search pages?
29. Does updating a product detail cache automatically update search membership/counts?
30. Is rolling back to v1 safe after the DB drops a column used by v1?
31. If permission policy v2 revokes rights that v1 still ALLOWs, can the v1 binary be rolled back?
32. Give three cases favoring invalidate-and-rebuild over legacy fallback.
33. What consumer behavior do duplicate/out-of-order invalidation events require?
34. What does an outbox help with—and not help with—when updating DB/Redis?
35. When can dual-read be removed and k1 deleted?
36. Why shouldn't `FLUSHDB` be used to clear k1 on shared Redis?
37. Name three security CI gates for mixed versions.
38. Design a stop/go gate combining freshness, p99, and origin load.
39. On Redis timeout, is returning `NOT_FOUND` valid?
40. Write a minimum five-step rollback runbook for deserialization errors in canary.

### 39.2. Reference Answers

1. App release; `keySchema`; value schema; projection semantics; `policyEpoch`; `sourceVersion`; `queryRevision`.
2. Colds the cache on every deploy even when contracts are unchanged.
3. No: lacks tenant/visibility, risking cross-tenant prices/data.
4. v1 readers ignore tenant and may return private info to the wrong audience.
5. Old readers ignore unknown optional fields, new readers handle missing fields, and business semantics stay identical; must test bidirectionally.
6. R1/W1 baseline, R2/W2 baseline, R1/W2 needs forward compatibility if shared, R2/W1 needs backward+scope validation if falling back.
7. No; use a versioned namespace or deploy reader compatibility first.
8. Price meaning, units, permissions, TTL, and `sourceVersion` can differ despite parsing cleanly.
9. Cannot assert safety without metadata; reload from source instead of resetting v1's age.
10. Yes if logical tenant/visibility identity differs; value checks do not replace key scoping.
11. Spring Cache HITs can skip the method body; keep auth outside the cached reader.
12. At most 5 seconds, and reject once the deadline passes.
13. Version regression/stale resurrection caused by unconditional SET.
14. No; when the key disappears, a durable watermark/tombstone/generation or authority check is needed.
15. No; old L1/policies/rollbacks can still serve v41.
16. Caffeine is JVM-local memory and does not observe Redis changes automatically.
17. No; Pub/Sub is not durable across consumer disconnects.
18. Jobs remain v1 producers capable of writing old keys/events and corrupting migration.
19. k2 SET OK while k1 SET TIMEOUT or vice versa; requires metrics/retries/TTLs.
20. Tenant-specific discounts into global keys; revoked `ALLOW` permissions into shared legacy scopes.
21. 8,000/s against a cold cache can exceed safe 1,000/s manyfold depending on reuse/coalescing.
22. No; single-flight mainly coalesces identical keys.
23. Rising evictions, rising L1/L2 misses and origin loads, write failures.
24. No; writes may be rejected once memory fills.
25. Traffic skew/hot sets/query costs do not scale linearly with routing percentages.
26. Valid HIT/MISS/STALE/ERROR for k2; decode errors; origin LOAD; DB pool wait; Redis memory/evictions; API p99.
27. HITs do not measure auth/`sourceVersion`/schema correctness or origin cost.
28. No if v1 lacks currency/visibility/query revisions.
29. No; IDs/ranking/counts/facets need dedicated invalidation/revisions.
30. No; old SQL/DTOs are no longer DB-compatible.
31. No if v1 reopens unauthorized access; use a hotfix/forward fix or bypass.
32. Legacy lacks tenant; lacks hard deadline/`sourceVersion`; price formats/meanings cannot convert reliably.
33. Idempotent, version-aware, never lowers watermarks, retry/reconciliation.
34. Outbox prevents losing domain events between DB commit and publish; it does not merge DB/Redis into a single ACID transaction.
35. Zero old producers/readers remain, rollback window closed, TTL/drain and legacy traffic reach 0, safe cleanup.
36. Deletes all keys in the logical database, potentially hitting sessions/other services.
37. Cross-tenant old/new; revoke-on-HIT; old/new serializers+projections under rollback.
38. GO when stale/permission violations=0, p99 within SLO, source QPS below safe budget; STOP if any critical threshold breaches.
39. No: timeout is ERROR, not source confirmation that a key is absent.
40. Stop/ramp down v2 writers, classify and isolate contaminated keys, verify v1 DB/policy compatibility, purge/bypass unsafe entries, roll back traffic under control, monitor p99/origin/deserialization, record incident timeline.

## Key Takeaways

**Rolling deployments are periods where multiple cache contracts coexist**, not simply "deploy and swap keys." Distinguish **key schema, value schema, projection, permission epoch, `sourceVersion`, and query revision**; use reader/writer matrices to prove both forward and backward compatibility when sharing keys. When keys, permissions, or semantics change, **v2 versioned namespaces** are usually safer than trying to read legacy; **dual-read/dual-write should only be enabled when identity, representation, hard TTL, and `sourceVersion` are verifiable**. Never reset source age on L2→L1 promotion, never let old loaders write backward, and never assume Redis DEL or Pub/Sub invalidates every Caffeine pod. Roll out via **expand → migrate → contract** with canaries, origin budgets, capacity headroom, metrics/stop gates, and sunset plans; rollbacks must verify **DB schema and security policy compatibility**, not just shift traffic back to old binaries. Measure valid HITs, stale/deserialize errors, actual origin loads, memory, invalidation lag, and API p95/p99. **Prefer an accurate MISS and safe fallback over a wrong HIT across versions.**
### 28.2. Do Not Confuse "10% Rollout" with "10% Load Increase"

A 10% canary can receive a different hot-key mix with different reuse/tenant skew; if source query costs are heavier or prewarming is uneven, origin load can grow non-linearly. Measure real metrics rather than relying solely on traffic percentages.
