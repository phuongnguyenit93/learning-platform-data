# Key Versioning Design and Data Schema Migration in Redis

## 1. The Problem: Redis Data Also Has a "Schema"

Redis is a key–value data store supporting String, Hash, List, Set, Sorted Set, and Streams. Even though Redis does not require table definitions like a relational database, the application still enforces a **data contract**: how keys are named, which Redis type they hold, which fields exist in the value, how values are encoded, what TTL applies, and who is permitted to update them.

For example, the first version of a user profile service might write a String containing JSON:

~~~redis
SET app:prod:profile:{user:42}:v1 '{"fullName":"An","country":"VN","rev":12}' EX 3600
~~~

A new version wants to read individual fields separately using a Hash:

~~~redis
HSET app:prod:profile:{user:42}:v2 display_name "An" country_code "VN" revision "12" schema_version "2"
~~~

These two keys have **different Redis types**, different structures, and may be accessed concurrently by different application versions. Without a migration plan, common failures include:

- Legacy clients calling `GET` on a Hash and hitting `WRONGTYPE`.
- New clients failing to find keys because names changed or data was not yet migrated.
- Records overwritten by stale data during backfill.
- TTLs lost, unintentionally extended, or deleted records reappearing.
- Both v1 and v2 copies existing while only one gets updated, making API responses inconsistent.
- Higher memory consumption, replication traffic, and latency from holding two versions at once.

This lesson covers **key versioning design and schema migration** for Redis in a way that can be rolled out incrementally, verified, and rolled back safely. Examples connect to caching, session data, Java applications, Redis Cluster, and real operational needs.

After this lesson, you will be able to distinguish schema versions from entity revisions; choose key naming strategies; plan zero-downtime migrations; handle concurrent reads/writes, TTLs, races, and deletions; and evaluate rollback readiness with concrete metrics.

## 2. Three Easily Confused Types of Versions

| Concept | Example | When Does It Change? | What Is It For? |
|---|---|---|---|
| **Key structure version** | `profile:{user:42}:v1` → `...:v2` | When key conventions, Redis type, or data layout change | Allows two representations to coexist side by side |
| **Value schema version** | `schema_version=2` or `"schemaVersion":2` | When fields, data types, or payload semantics change | Tells readers how to parse/validate properly |
| **Entity revision** | `revision=12` → `revision=13` | When business data is updated | Detects newer/older versions and resolves write races |

**`v2` does not automatically mean newer data than `v1`.** A v1 profile carrying revision 20 can be newer than a v2 record carrying revision 18 if writers are out of sync. Deciding which record wins requires rules based on **revision or an authoritative write source**, never the key name suffix alone.

Another example: renaming `fullName` to `display_name` while staying in JSON may only require bumping the payload schema version. Switching from a JSON String to a Redis Hash changes **the Redis data type itself**, making a separate new key generally safer.

## 3. Define the Data Contract Before Changing Keys

A minimal data contract should specify:

1. **Namespace:** application, environment, entity type, and identifier: `app:prod:profile:{user:42}:v2`.
2. **Redis type:** String, Hash, Sorted Set, Streams, etc.; which commands readers are allowed to issue.
3. **Schema:** field names, value types, required/optional fields, encoding, defaults, and validation.
4. **Stable identifier:** whether entity IDs are normalized; whether keys may contain personal data.
5. **TTL and lifecycle:** persistent, fixed TTL, sliding expiration, or business-driven TTL.
6. **Update/delete rules:** who the primary writer is; whether revisions/tombstones prevent overwriting newer data or resurrecting deleted data.
7. **Compatibility:** which Java client versions are active, expected coexistence window, and criteria to retire v1.
8. **Operational policy:** size limits, error monitoring, rollback window, retention, and access control.

For caches, the **source of truth** is normally a database or another business system; Redis can be wiped and rebuilt when necessary. When Redis serves as a primary store for critical data (such as queues or business state), migration must account for durability, write ordering, recovery, and potential event loss. Never assume every key can simply be deleted and regenerated.

## 4. Choosing How to Version

### 4.1. Versioning Directly in the Key Name

A manageable convention:

~~~text
<app>:<env>:<entity>:{<stable-id>}:v<schema-version>

app:prod:profile:{user:42}:v1
app:prod:profile:{user:42}:v2
app:staging:profile:{user:42}:v2
~~~

Advantages:

- v1 and v2 coexist so readers and writers can migrate incrementally.
- Eliminates `WRONGTYPE` conflicts when v1 is a String and v2 is a Hash.
- Enables counting, inspecting, and reclaiming per version via prefixes and patterns.
- Provides a clear rollback path if v1 continues receiving updates during the rollback window.

Costs:

- Requires extra RAM to hold two copies during migration.
- Every writer, reader, and invalidation path must target the right version.
- Requires explicit rules when only v1 exists, only v2 exists, or both carry different revisions.

**Do not embed application release numbers into keys on every deploy.** Only bump `v1` → `v2` when **the data contract intentionally changes**. While the schema stays unchanged, multiple Java releases can share v2.

### 4.2. Storing the Version Inside the Value

If the Redis type stays unchanged and readers can interpret multiple schemas, you can keep the key name and store a metadata field:

~~~json
{
  "schemaVersion": 2,
  "revision": 13,
  "displayName": "An",
  "countryCode": "VN"
}
~~~

This works well for JSON or protobuf payloads carrying a schema version. However, legacy readers must know how to **ignore new fields or safely reject unknown schemas**. If old readers assume strictly v1 formatting, overwriting the same key with v2 data can immediately break them.

### 4.3. When to Choose Which Approach?

| Type of Change | Approach to Consider | Rationale |
|---|---|---|
| Adding optional fields that old readers can ignore | Keep key, bump schema inside value | Two separate keyspaces are not strictly required |
| Changing JSON String to Redis Hash | Use a separate v2 key | Prevents type collisions and supports parallel migration |
| Changing currency units (e.g., dollars to cents) or field semantics | Require explicit schema/version contract | Same Redis type yet different semantics; prone to silent bugs |
| Changing prefix to match organizational standards | Consider new keys and a transition phase | Old clients will not automatically find the new prefix |
| Switching serializer from Java native to JSON/protobuf | Consider payload versioning or a new key | Old readers cannot decode the new byte format |
| Changing Redis Cluster layout | Design hash tags, migration path, and slot checks | Multi-key operations are bound by hash slots |

## 5. End-to-End Example: From JSON String v1 to Hash v2

Suppose `ProfileService` (Java) uses Redis as a profile cache whose source data can be rebuilt from a database. Legacy contract:

~~~text
Key: app:prod:profile:{user:42}:v1
Redis type: String
Value (UTF-8 JSON):
{"fullName":"An","country":"VN","rev":12}
TTL: 3,600 seconds from caching
~~~

New contract:

~~~text
Key: app:prod:profile:{user:42}:v2
Redis type: Hash
Fields:
  display_name  = "An"
  country_code  = "VN"
  revision      = "12"
  schema_version = "2"
TTL: must not exceed v1's remaining lifetime when backfilling
~~~

~~~mermaid
flowchart LR
  A["Legacy app"] -->|"GET / SET"| V1[("...:v1<br/>String JSON")]
  B["New app"] -->|"HGET / HSET"| V2[("...:v2<br/>Hash")]
  V1 -->|"transform schema + preserve TTL + check revision"| V2
  C["Source of truth (database)"] -->|"updates with revision"| A
  C -->|"updates with revision"| B
~~~

Key design points:

- v1 and v2 share the `{user:42}` identifier, giving a one-to-one mapping.
- `revision` tracks profile mutations independently of `schema_version`.
- Do not depend on Hash field order: `HGETALL` returns a field/value map, not a deterministically ordered Java object.
- When renaming fields, define the exact mapping: `fullName` → `display_name`, `country` → `country_code`.
- v2 uses a Hash to read individual fields with `HGET` or `HMGET`; that pays off only when partial-field reads genuinely occur. Hashes still carry overhead; never assume a Hash automatically uses less RAM than JSON.

Test on a learning Redis instance using isolated keys:

~~~redis
SET app:lab:profile:{user:42}:v1 '{"fullName":"An","country":"VN","rev":12}' EX 3600
TYPE app:lab:profile:{user:42}:v1
GET app:lab:profile:{user:42}:v1
PTTL app:lab:profile:{user:42}:v1

HSET app:lab:profile:{user:42}:v2 display_name "An" country_code "VN" revision "12" schema_version "2"
TYPE app:lab:profile:{user:42}:v2
HGETALL app:lab:profile:{user:42}:v2
PTTL app:lab:profile:{user:42}:v2
~~~

The `HSET` above **did not** set a TTL on v2. Running the final command returns `-1` for v2's `PTTL` because the Hash exists with no expiration. This is a very common migration bug: v1 expires while v2 lives forever. In production, apply the policy-mandated TTL, ideally inside the same atomic migration step.

## 6. Zero-Downtime Rollout Roadmap

Schema changes require **coordination across code, data, and operations**. With multiple Java instances and rolling deployments, old and new versions run side by side; never assume all clients upgrade simultaneously.

### 6.1. Rollout Phases

| Phase | Readers | Writers | Work to Complete |
|---|---|---|---|
| 0. Prepare | v1 | v1 | Inventory keys, TTLs, sizes, malformed data; finalize v2 schema |
| 1. Deploy compatible readers | Capable of reading v1/v2, config still prefers v1 | v1 | Behavior unchanged; gather telemetry for the new release |
| 2. Synchronize writes | May still read v1 | All writers upgraded to update both v1/v2 or go through one authoritative write layer | Eliminate legacy v1-only writers; monitor out-of-sync write errors |
| 3. Backfill | Read per current config | Continue maintaining consistency | Iterate v1 in batches, populate missing v2, preserve TTL/revision |
| 4. Shift reads | Ramp up v2 read traffic with controlled fallback | Maintain chosen update strategy | Compare outputs, count fallbacks, confirm freshest data |
| 5. Close rollback window | v2 | v2 | Stop updating v1 only once zero readers depend on v1 and the rollback window has elapsed |
| 6. Reclaim | v2 | v2 | Let v1 expire via TTL or remove via controlled cleanup |

Actual rollout steps depend on the source of truth and architecture. If all cached entries can be reloaded from a database, a simpler option can be **cache miss on v2 rebuilding v2 from the database** rather than backfilling from v1. However, if data exists solely in Redis, never use that shortcut without preserving data first.

### 6.2. When to Apply Dual-Read and Fallback?

After switching reads, new readers can:

1. Read the v2 key.
2. If v2 exists and is valid, use v2.
3. If v2 is missing, read v1 and convert to the new model **in application memory**.
4. Depending on policy, write v2 back via an idempotent version-checked operation.
5. If neither exists, load from the source of truth or return a cache miss.

While un-upgraded legacy writers still exist, **you cannot assume v2 is always newer than v1**. If v1 has a higher revision than v2, readers must consult the authoritative write source or revision-comparison rules; ideally, do not switch reads to v2 while v1-only writers are still active.

**Never fall back unconditionally for deleted records.** If a record is deleted in v2 while v1 lingers, readers can "resurrect" stale data. Deletions need an explicit strategy: delete both versions during transition, or write a tombstone with an appropriate revision and TTL respected by readers.

### 6.3. Compatible Read Pattern in Java

Jedis-like pseudocode focusing on version decisions. `parseV1Json` and `parseV2Fields` represent application parsers/validators (to be implemented per actual model):

~~~java
Profile readProfile(Jedis jedis, String trustedUserId) {
    // trustedUserId is already validated; never interpolate untrusted raw input.
    String base = "app:prod:profile:{user:" + trustedUserId + "}";
    String v2Key = base + ":v2";
    String v1Key = base + ":v1";

    // Profile data is small; avoid unbounded HGETALL on very large Hashes.
    Map<String, String> v2 = jedis.hgetAll(v2Key);
    if (!v2.isEmpty()) {
        return parseV2Fields(v2);  // Validate schema_version, revision, fields.
    }

    String legacyJson = jedis.get(v1Key);
    if (legacyJson == null) {
        return null;               // Cache miss; can reload from database.
    }
    return parseV1Json(legacyJson);
}
~~~

This **illustrates the read flow** and omits timeouts, Redis Cluster, tombstones, invalid schemas, and revision skew. In real applications, readers must distinguish: v2 absent, v2 holding the wrong type (`WRONGTYPE`), missing required fields, and Redis timeouts. Never silently swallow decoding errors as cache misses, or corrupt data will go unnoticed.

With Spring Data Redis, verify serializers configured per data type; with Lettuce, check the corresponding codecs. Never pass v2 payloads to a v1 JSON parser or assume `GET` works on a Hash.

## 7. Safe Backfill: SCAN, Idempotency, and Load Throttling

Backfilling gradually converts existing v1 keys to v2. A sound backfill must be safe to resume after a worker crash or dropped connection, must not overwrite newer updates, and must not stall Redis with huge commands.

### 7.1. Listing Keys in Batches

Never use `KEYS app:prod:profile:*:v1` on a large keyspace serving live traffic, because `KEYS` traverses the entire keyspace in one shot. Use `SCAN`:

~~~redis
SCAN 0 MATCH app:prod:profile:*:v1 COUNT 200
~~~

Redis returns a **cursor** and this step's list of keys. Keep calling `SCAN` with the returned cursor and stop when the cursor returns to `0`. `COUNT 200` is only a work hint, **not a guarantee of returning exactly 200 keys**.

Keep in mind:

- `SCAN` can return **duplicate** keys; the migration step must be idempotent.
- Data added or deleted mid-scan does not form a consistent snapshot; multiple passes or a final reconciliation may be required.
- `SCAN` on one Redis Cluster node only inspects keys on that node; migration tools must iterate **each primary node** per topology.
- Keys can expire or be evicted while queued for conversion; this is normal and not necessarily an error.
- Avoid buffering millions of keys into one Java array; process streaming/batched chunks and checkpoint cursors where suitable.

At large scale, cap batch size, rate, and concurrent connections; run during off-peak hours when possible and monitor p95/p99 latency for applications using Redis.

### 7.2. Conversion Must Be Idempotent

States a worker can encounter when processing a key:

| State | Sensible Action |
|---|---|
| Only v1 exists, valid schema | Create v2 with revision and policy-compliant TTL |
| v1 missing or expired | Skip; do not create an immortal v2 |
| v2 already exists with same revision | Safely skip; verify contents if needed |
| v2 already exists with **newer** revision | Keep v2; never overwrite with v1 |
| v1 has **newer** revision | Investigate write path; sync from authoritative data source |
| v1 fails schema validation | Route to error log/quarantine; avoid writing malformed v2 |
| v2 has wrong Redis type/schema | Log conflict; do not blindly delete or overwrite |

Never use a "read v1 → `DEL` v2 → write v2" sequence on a system with active writers. Between commands, another writer can update v2 and the backfill would wipe out the newer version.

### 7.3. Lua Example for Migrating One Key When Target Is Absent

When v1 is a JSON String and v2 is a Hash, a short script can combine **reading v1, checking v2, transforming fields, and setting TTL** into a single atomic step relative to other Redis commands. This example handles profiles matching the sample fields and **does not overwrite an existing v2**:

~~~lua
-- KEYS[1] = "app:prod:profile:{user:42}:v1" (String JSON)
-- KEYS[2] = "app:prod:profile:{user:42}:v2" (Hash)
-- Both keys must share the same hash slot in Redis Cluster.

local raw = redis.call('GET', KEYS[1])
if not raw then
  return 'SOURCE_MISSING'
end

if redis.call('EXISTS', KEYS[2]) == 1 then
  return 'TARGET_EXISTS'
end

local ttlMs = redis.call('PTTL', KEYS[1])
if ttlMs == -2 or ttlMs == 0 then
  return 'SOURCE_EXPIRED'
end

local ok, doc = pcall(cjson.decode, raw)
if not ok or type(doc) ~= 'table'
   or type(doc.fullName) ~= 'string'
   or type(doc.country) ~= 'string'
   or type(doc.rev) ~= 'number' then
  return 'INVALID_SCHEMA'
end

redis.call('HSET', KEYS[2],
  'display_name', doc.fullName,
  'country_code', doc.country,
  'revision', tostring(doc.rev),
  'schema_version', '2')

-- PTTL = -1 means source has no expiration.
-- PTTL > 0 preserves source's remaining lifetime.
if ttlMs > 0 then
  redis.call('PEXPIRE', KEYS[2], ttlMs)
end

return 'MIGRATED'
~~~

Purpose of this example:

- `EXISTS` protects an already populated v2 so backfill never overwrites fresh writes.
- `PTTL` reads remaining lifetime in **milliseconds**; `PEXPIRE` applies that remaining lifetime to v2.
- If v1 has no TTL (`PTTL = -1`), v2 also gets no TTL. If business policy mandates every cache expire, add explicit handling for that case.
- Uses `cjson.decode` to map explicit schema fields rather than dumping raw JSON into a Hash and expecting Redis to parse it.
- Leaves v1 intact so legacy read paths keep working during transition.

**Limitations:** this script is only suitable for **initializing v2 when absent**, not for synchronizing ongoing updates. If v1 continues changing after v2 is created, you need dual-writes or revision-aware reconciliation. When v2 exists with a lower revision, `TARGET_EXISTS` must be logged and resolved rather than treated as synced. Also bound JSON sizes and script execution cost; long Lua scripts block Redis's command thread and increase latency for other clients.

Never pass key names via `ARGV` when a script accesses them: Redis Cluster relies on the `KEYS` array to validate hash slots. This is a design example; production use requires testing against your target Redis version, real payloads, and error paths.

## 8. TTL, Eviction, and Lifecycle During Schema Migration

TTL is an integral part of the cache contract. Having v1 expire in 15 minutes while v2 lives forever is a serious behavioral discrepancy.

### 8.1. `PTTL` and Special Return Values

| `PTTL key` Result | Meaning |
|---:|---|
| Positive integer | Remaining lifetime in milliseconds |
| `-1` | Key exists with no expiration |
| `-2` | Key does not exist (or already expired) |
| `0` | Key may be right on the verge of expiring; never treat as creating an immortal key |

When creating a new key at time T, preserve the original expiration by using **the remaining TTL at conversion time** or an absolute expiration timestamp (where supported). Never default to `EXPIRE v2 3600` when v1 only had 120 seconds left, or v2 will outlive the original data.

### 8.2. Write Commands That Can Alter TTL

- `SET key value` on a String key normally **clears any prior expiration**, unless an option like `KEEPTTL` (in supported Redis versions) or an explicit `EX`/`PX` is specified.
- `HSET` adding or updating fields on an **existing** Hash does not clear the Hash key's TTL; however, a **newly created** Hash has no TTL unless `EXPIRE`/`PEXPIRE` is set.
- `RENAME` moves a key along with its expiration metadata when valid, yet **can overwrite the target key** and does not convert a String into a Hash; thus it usually does not fit parallel schema migrations.
- `DEL`/`UNLINK` removes keys; if readers still fall back to the legacy version, deleting only v2 can cause v1 data to resurface.

In Redis Cluster, multi-key transactions/scripts work only when participating keys share a hash slot. Design per-entity TTL and read/write flows so they never require cross-slot transactions.

### 8.3. Do Not Rely on TTL Alone for Synchronization

TTL and eviction are separate mechanisms: Redis can remove keys due to expiration or memory policy (`maxmemory-policy`). Thus `v2` may vanish while `v1` stays, or vice versa. Readers must handle cache misses and rebuild from the **source of truth**; never assume a surviving key is the newest just because it has a longer TTL.

For sessions, tokens, or security-sensitive data, enforce explicit expiration rules and ensure migration never accidentally extends validity windows.

## 9. Concurrent Writes, Stale Data, and Record "Resurrection"

### 9.1. Why Naive Dual-Write Causes Drift

Suppose Java updates v1, then v2 in two separate requests:

~~~text
T0: writer A updates v1 to revision 13
T1: writer B updates v1/v2 to revision 14
T2: writer A updates v2 to revision 13
~~~

The result can be v1 at revision 14 yet v2 at revision 13: writer A landed last on v2 even though A's update was **older**. Merely "writing both versions" does not solve write ordering.

Options to consider:

1. **Single authoritative write path:** serialize mutations in the business layer or rely on a database with revisions.
2. **Monotonically increasing revision per entity:** lets readers/backfill distinguish older and newer versions.
3. **Compare-and-set (CAS):** accept writes only when the revision matches expectations, using `WATCH`/`MULTI`/`EXEC` or a short Lua script when keys share a hash slot.
4. **Idempotency and retries:** retries after timeouts must be safe; client timeouts do not prove Redis never executed the command.
5. **Reconciliation:** measure and repair v1/v2 revision discrepancies after backfill and during dual-write.

When upgraded writers update both keys in **one Redis transaction** on the same hash slot, the transaction prevents other clients from seeing intermediate states between commands. Yet a plain transaction **does not stop an older writer from arriving later**; you still need revisions/CAS or an authoritative mutation order.

### 9.2. Deletion, Invalidation, and Tombstones

Cache-aside normally deletes cache keys when source data changes. While v1 remains supported, invalidate **both keys properly**; deleting only v2 lets v1 fallbacks serve business-stale data.

For entity deletions, a tombstone storing `deleted=true` with the highest revision and a TTL spanning the transition window can prevent backfill from recreating deleted records. Readers must prioritize tombstones over v1 data. The tombstone TTL must exceed the window during which stale writers/backfill jobs could replay old data, per system policy.

When Redis is strictly a cache backed by a database source of truth, the simplest and safest path is usually invalidating both v1 and v2 and reloading from the database on misses. When Redis stores non-reconstructible data, design explicit soft-delete/revision markers in the primary store itself.

## 10. Redis Cluster and Hash Tags in Key Names

Redis Cluster distributes keys across **hash slots**. If migration requires atomic operations across both v1 and v2, name them so they share a slot:

~~~text
app:prod:profile:{user:42}:v1
app:prod:profile:{user:42}:v2
                 ^-------^
               same hash tag
~~~

Both keys carry hash tag `user:42`, so Redis Cluster maps them to the same slot. Without hash tags, simply changing suffix `:v1` to `:v2` usually yields different hash slots.

You can verify with:

~~~redis
CLUSTER KEYSLOT app:prod:profile:{user:42}:v1
CLUSTER KEYSLOT app:prod:profile:{user:42}:v2
~~~

On an authorized Redis Cluster, both return **the exact same slot number**. On standalone Redis, `CLUSTER KEYSLOT` may be unavailable because cluster mode is disabled.

Be careful when designing hash tags:

- Tags must match across both versions and must not embed unsanitized user-input IDs.
- **Do not put every user's keys under one shared hash tag** like `{profile}`, which concentrates load onto one slot/node.
- Group keys of the same user together when scripts/transactions touch them together; do not force unrelated entities onto the same slot.
- When using `SCAN` in Cluster, backfill jobs must scan every primary; never run one scan on a single node and treat it as a full cluster scan.

If migration introduces checkpoint, lock, or tombstone keys for the same entity, decide whether they also belong in the same slot and document the relationships clearly.

## 11. Controlling Rollout, Observability, and Rollback

A solid rollout plan defines **phase-gate criteria**, rather than merely checking whether backfill hit cursor 0.

### 11.1. Metrics to Monitor

| Metric Group | Example Metrics | Question Answered |
|---|---|---|
| Progress | v1 keys scanned, v2 created, skipped, errors | Is backfill completing and handling retries cleanly? |
| Compatibility | v1 fallback reads, parse error rate, `WRONGTYPE` count | Are any clients still on the old schema? |
| Consistency | v1/v2 revision skew, conflict count, resurrected records | Are stale overwrites or missed invalidations happening? |
| TTL | v2 keys missing TTL, expiration drift, cache miss rate | Are lifetimes unintentionally extended? |
| Performance | Redis p95/p99, timeouts, `SLOWLOG`, network bytes, keys/sec | Is backfill impacting live traffic? |
| Resources | `used_memory`, `maxmemory`, evictions, replication lag, AOF/RDB | Does holding two schemas breach operational limits? |
| Deployment | Active reader/writer versions, v2 traffic share | Have all v1-dependent clients actually drained? |

Use **feature flags** for v2 reads, read fallbacks, and v1/v2 writes; roll out to small cohorts before expanding. Tag metrics with schema version and migration state, avoiding high-cardinality labels like user IDs or personal data.

### 11.2. Rollback Is Only Viable While Old Data Remains Updated

Rolling back from v2 readers to v1 is unsafe if:

- Writes to v1 stopped while v2 kept receiving updates.
- v1 keys were deleted in bulk.
- The new schema captures information that cannot be mapped back to v1.
- Legacy data was recreated with wrong TTLs or went stale during dual-writes.

Therefore, before halting v1 writes, define the **rollback window**: how long v1 stays synchronized, how legacy writers would be restored, and exit criteria. Once that window closes, recovery may require a **forward fix** or rebuilding from the database rather than flipping a feature flag.

### 11.3. Controlled Retirement of v1

Clean up v1 only after confirming no readers or writers depend on v1, conflicts are resolved, retention windows are met, and rollback no longer relies on v1.

- For caches with appropriate TTLs, you can let v1 keys expire naturally.
- For persistent v1 keys, scan with `SCAN` and delete in small batches using `UNLINK` where suitable, avoiding latency spikes from freeing large keys.
- Never run `FLUSHDB`, `FLUSHALL`, or `KEYS *` to "clean up a migration" in a shared environment.
- Double-check prefix, environment, and permissions before deleting; verify v2 keys cannot match the deletion pattern.

Observation-only pattern example:

~~~redis
SCAN 0 MATCH app:prod:profile:*:v1 COUNT 100
~~~

Counts from `SCAN` must account for duplicates; to confirm v1 is gone, verify after all v1 writers have stopped rather than treating a single SCAN pass as absolute proof.

## 12. Risks Specific to Each Data Type

| Redis Data Type | Migration Considerations |
|---|---|
| **String / Hash cache** | TTL, data type, serializer, cache stampede if v2 misses en masse |
| **Session / token** | Validity lifetimes must never be extended; logout/revoke must act on both schemas |
| **Sorted Set** | Members/scores carry business meaning; preserve ordering and numeric precision; never silently alter units |
| **Set / List** | Preserve membership or ordering; batched element transfer lacks a consistent snapshot |
| **Streams** | Entry IDs, consumer groups, pending entries, acks, and order; creating stream v2 does not copy consumer group state |
| **Counters / rate limits** | Moving keys must not drop counts or reset rate windows unintentionally; requires atomicity |
| **Replicated / clustered data** | Verify hash slots, replication lag, failovers, and retry semantics |

For Streams, changing `stream:orders:v1` to `stream:orders:v2` is far more than copying values: producers, consumer groups, checkpoints, pending messages, and ack logic must all be explicitly designed. For rebuildable caches, requirements are typically much lighter.

## 13. Pre-Cutover Testing Checklist

Use a staging environment with representative data scale and TTLs. At minimum, test:

1. **Compatibility:** v1 reader on v1 keys; v2 reader on v2 keys; new reader falling back to v1; all missing/invalid/wrong-type cases.
2. **Field mapping:** JSON v1 parses cleanly, UTF-8 text stays intact, missing/optional fields follow the contract.
3. **TTL:** v1 keys with short TTL, no TTL, already expired, and pre-existing v2 keys; ensure no accidental immortal keys.
4. **Idempotency:** running backfill twice, duplicate keys from `SCAN`, or worker retries after timeouts never corrupt data.
5. **Concurrency:** writers bumping revisions mid-backfill; newer v2 is never overwritten by older v1.
6. **Deletion and rollback:** deleting a profile before and during rollout; fallback reads never resurrect it; rollback reads valid versions within the allowed window.
7. **Redis Cluster:** v1/v2 share a slot when scripts/transactions require it; scripts never access keys outside `KEYS`.
8. **Load bounds:** keys/sec, batch size, p95/p99 impact, memory, and replication stay within limits.
9. **Observability:** schema errors, conflicts, v2 misses, fallbacks, and remaining v1 keys emit metrics and alerts.

You do not need production PII to test; generate anonymized data preserving realistic size distributions, TTLs, and malformed cases.

## 14. Practice Exercises

### Exercise 1 — Designing a v1/v2 Contract

An API stores a user's favorite products as a JSON String `favorites:{userId}:v1`. The new version uses a Set for faster element additions and removals.

Propose the v2 key name, prefix/hash tag choice, Redis type, ID rules, TTL, deletion policy, and how to check element counts. Explain why `SADD` cannot be called directly on the existing String key v1.

### Exercise 2 — Writing a Rollout Matrix

Given three concurrent Java application versions and a Redis Cluster, build a matrix showing which versions may read/write v1 and v2 in each phase. Specify when backfill may begin, when v2 reads switch on, and when dual-writes can stop.

**Requirement:** ensure no v1-only writer survives past the point where v2 becomes the primary cache source, unless a revision-based synchronization mechanism is in place.

### Exercise 3 — Investigating a Broken TTL Migration

Given two keys for the same user:

~~~text
PTTL app:lab:profile:{user:42}:v1  -> 120000
PTTL app:lab:profile:{user:42}:v2  -> -1
~~~

Assume both keys currently exist. Explain the risk and propose how to repair v2 safely in line with v1's expiration policy, including the case where v1 might expire during processing.

### Exercise 4 — Handling Stale Overwrites

Currently stored:

~~~text
v1: revision=23
v2: revision=21
~~~

Backfill returns `TARGET_EXISTS` because v2 already exists. Analyze why the migration cannot be treated as complete. Propose how to verify which source is newest, synchronize revision 23, and prevent a revision-21 writer from overwriting it later.

### Exercise 5 — Planning Key Cleanup

There are 5 million v1 keys, 95% with TTLs under one day and a small remainder with no TTL. Propose monitoring metrics, the wait window before cleanup, rate-limited `SCAN`/`UNLINK` batching, how to confirm no v1 readers remain, and how to handle errors.

## 15. Self-Check Questions

1. Why can revision 13 of key v1 be newer than revision 12 of key v2?
2. When migrating from JSON String to Hash, why does reusing the same key name trigger `WRONGTYPE`?
3. How does `PTTL = -1` differ from `PTTL = -2`? When can a migration accidentally extend TTL?
4. Can `SCAN` return duplicate keys? Does Redis Cluster require scanning multiple primary nodes?
5. Why is `EXISTS(v2)` a useful guard during backfill, yet insufficient to keep both versions synchronized?
6. Why do Redis transactions help group multiple writes, yet still require revisions/CAS under competing writers?
7. What bug can deleting only v2 cause if new readers still fall back to v1?
8. Which conditions must hold before stopping v1 updates and deleting remaining v1 keys?

**Key takeaway:** Key versioning design is managing **a data contract over time**, not just appending `:v2`. A reliable migration combines compatible reads, revision-aware writes, idempotent backfill, accurate TTLs, deletion/rollback handling, and clear telemetry to know exactly when the legacy version can be retired.
