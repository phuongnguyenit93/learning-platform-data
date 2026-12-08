# Partial Updates, Entity Revisions, and Schema Evolution

## 1. The Problem: Partially Updating an Entity While Preserving Consistency

Redis stores data under keys using structures such as String, Hash, Set, Sorted Set, and Streams. **Hash** fits well when an entity has multiple small attributes that need independent reads or updates: user profiles, order states, per-object counters, or cache metadata. Each Hash is **one Redis key** holding **field → value** pairs; fields and values are essentially raw byte data, not typed columns or Java fields validated automatically by Redis.

User profile example:

~~~text
Key: app:user:42
  _schema       -> "1"
  _rev          -> "7"
  display_name  -> "An"
  city          -> "Ha Noi"
  visits        -> "12"
~~~

The application can modify only **city** without touching **display_name**. However, when multiple workers update concurrently, when field layouts change across releases, or when keys have TTLs, writing to a Hash can cause lost updates, misread versions, and compatibility bugs.

Three separate issues need to be addressed cleanly:

1. **Partial updates:** modify only the requested fields without accidentally deleting remaining fields.
2. **Entity revision:** detect when a worker is writing over state already changed by another worker.
3. **Schema version:** know which data layout the fields follow and migrate safely from old layouts to new ones.

This lesson covers Hash data modeling and application-level update protocols. Redis provides atomic single-key commands, yet **it does not natively understand schemas, versions, or business rules**. Those invariants must be defined and enforced consistently by the application.

### Learning Objectives

After this lesson, you will be able to:

- Use **HSET, HGET, HMGET, HDEL, HEXISTS, HSETNX, HINCRBY** accurately with proper update semantics.
- Distinguish **omitted fields**, **fields receiving an empty string**, and **explicit field deletions** in a patch.
- Explain why an **atomic HSET** can still cause **lost updates** at the business level.
- Design separate **_rev** and **_schema** fields, using **WATCH/MULTI/EXEC** or Lua to enforce revision checks on write.
- Plan field renames, additions/removals, and schema upgrades in multi-version deployments.
- Handle TTL, Redis Cluster, Java Lettuce, Hash sizing, and operational error observability.

## 2. Hashes and Partial-Update Commands

### 2.1. Fields Differ from Redis Keys

~~~mermaid
flowchart LR
    A["Redis key: app:user:42"] --> H["Hash"]
    H --> F1["display_name = An"]
    H --> F2["city = Ha Noi"]
    H --> F3["visits = 12"]
    H --> F4["_rev = 7"]
    H --> F5["_schema = 1"]
~~~

This is **one** Redis key, not five separate keys. Traditional Redis TTL applies to that Hash **key**; fields do not have individual TTLs in the classic model. Some newer Redis versions provide per-field expiration, which is distinguished in the TTL section.

Common commands:

| Command | Role | Key reply semantics to remember |
| --- | --- | --- |
| **HSET key field value [field value ...]** | Create or update one/many fields | Integer: **number of newly added fields**, not total modified fields |
| **HGET key field** | Read one field | String or null if field/key does not exist |
| **HMGET key field ...** | Read specified fields | List of values in field order; missing items are null |
| **HGETALL key** | Read all fields/values | Collection of field/value pairs; absent key returns empty |
| **HEXISTS key field** | Check field existence | Integer 1 or 0 |
| **HSETNX key field value** | Add field only if absent | Integer 1 if added, 0 if field already exists |
| **HDEL key field [field ...]** | Delete fields | Integer: number of fields removed |
| **HINCRBY key field n** | Increment integer field | Integer: new value |
| **HINCRBYFLOAT key field n** | Increment floating-point field | New numeric value formatted per protocol/client |
| **HLEN key** | Count fields | Integer |
| **HSTRLEN key field** | Count bytes in field's value | Integer; absent field returns 0 |
| **HSCAN key cursor ...** | Incrementally iterate fields | Next cursor and batch of field/value pairs |

Redis Hash does not enforce that **visits** is always numeric or **city** is always text. **HINCRBY** only succeeds when the current value is a Redis-accepted integer representation. A field containing **"twelve"** causes an error instead of converting to 12.

### 2.2. A Single HSET Modifies Only the Listed Fields

~~~bash
redis-cli -p 6379 HSET lab:hash:user:42 display_name An city "Ha Noi" visits 12
redis-cli -p 6379 HSET lab:hash:user:42 city "Da Nang"
redis-cli -p 6379 HGETALL lab:hash:user:42
~~~

After the second command, **city** changes to **Da Nang**, while **display_name** and **visits** remain untouched. Because **city** already existed, HSET normally returns **0** since no new field was added, even though the value changed. **0 is not an error.**

A single HSET taking multiple field/value pairs applies those updates within **one Redis command**; other commands cannot interleave between field updates inside that command. However, two separate HSET commands can execute in any order under concurrent clients.

### 2.3. HDEL Deletes a Field; It Does Not Set Null

~~~bash
redis-cli -p 6379 HDEL lab:hash:user:42 city
redis-cli -p 6379 HEXISTS lab:hash:user:42 city
redis-cli -p 6379 HGET lab:hash:user:42 city
~~~

HDEL actually removes the field from the Hash; afterward HEXISTS returns **0** and HGET returns null. Conversely:

~~~bash
redis-cli -p 6379 HSET lab:hash:user:42 city ""
~~~

stores a **city field with an empty string value**, so HEXISTS returns **1**. Redis has no SQL-style null value inside an ordinary Hash field. Storing literal text **"null"** saves a four-character string, not an absent field.

**HDEL key** deletes one or more specified fields. When the last field is deleted, the empty Hash is not retained as a normally queryable empty Hash key; the key disappears. If an empty entity must remain present, an explicit metadata convention or another store is needed.

## 3. Designing a Semantically Sound Partial-Update API

Suppose an API receives:

~~~json
{
  "displayName": "Binh",
  "city": ""
}
~~~

A sound patch handler must distinguish three cases:

| State in patch | Intended effect | Redis Hash |
| --- | --- | --- |
| Field **omitted** | Keep old value | Send no operation for that field |
| Field present with empty string **""** | Store valid empty value | **HSET key field ""** |
| Field marked **delete** per API contract | Field must disappear | **HDEL key field** |

Never guess whether JSON **null** means delete or ignore if the API contract has not defined it. One PATCH API may define null as delete; another treats null as forbidden. At the service layer, translate inputs into explicit **setFields** and **deleteFields** sets, validating permissions and schemas before issuing commands.

Example of a patch that updates and deletes simultaneously:

~~~text
SET city = "Hue"
DELETE nickname
~~~

If code executes **HSET city** and **HDEL nickname** as two separate commands, another client can observe an intermediate state and interleave mutations. If both changes must be observed as **one atomic unit**, wrap them in a **MULTI/EXEC** transaction or an appropriate Lua script. However, Redis transactions **do not roll back** earlier successful commands if a later command errors at runtime; validate and prepare inputs thoroughly beforehand.

### 3.1. HSETNX for Defaulting Missing Fields

~~~bash
redis-cli -p 6379 HSETNX lab:hash:user:42 locale vi-VN
redis-cli -p 6379 HSETNX lab:hash:user:42 locale en-US
redis-cli -p 6379 HGET lab:hash:user:42 locale
~~~

The first call adds **locale** if absent; the second does not overwrite. **HSETNX**'s condition applies **to the field**, not the whole Redis key. If the Hash key does not exist yet, HSETNX can create the Hash and the new field. Do not use HSETNX to guarantee whole-entity once-only initialization or multi-field compare-and-swap.

### 3.2. Counters Inside a Hash

~~~bash
redis-cli -p 6379 HINCRBY lab:hash:stats:42 views 1
redis-cli -p 6379 HINCRBY lab:hash:stats:42 views 5
redis-cli -p 6379 HGET lab:hash:stats:42 views
~~~

HINCRBY atomically increments an integer field, safer than **HGET → compute in Java → HSET**. If the Hash or field does not exist, Redis initializes the counter from 0. Out-of-range numbers or non-integer values trigger errors.

When a counter field belongs to an entity guarded by **_rev**, a standalone HINCRBY on the counter **does not increment _rev**. If revisions must reflect **every** entity mutation, increment both the counter and revision in one atomic operation, or move counters to a separate key with independent consistency rules.

## 4. HSET Atomicity and Its Limits Under Multiple Writers

Redis processes command logic sequentially on an instance's main thread. Therefore, **a single HSET updating multiple fields is atomic with respect to other Redis commands on that instance**. Yet a Java-side read–modify–write flow is **not** atomic merely because its parts call Redis.

### 4.1. Two Writers Modifying Different Fields

~~~text
Initial: {display_name: "An", city: "Ha Noi"}

Service A: HSET key display_name "Binh"
Service B: HSET key city "Hue"

Result: {display_name: "Binh", city: "Hue"}
~~~

Both HSET commands write to separate fields, so they normally do not overwrite each other. This is an advantage of partial updates over storing a JSON object in **one String**, where two writers reading and rewriting the whole JSON often lose updates.

However, if a business rule requires **city and display_name to change together**, two independent HSET calls can still let applications observe invalid states. Separating fields does not replace transaction rules.

### 4.2. Two Writers Modifying the Same Field: Lost Update

~~~text
T0: key.city = "Ha Noi"
T1: A reads city -> "Ha Noi"
T2: B reads city -> "Ha Noi"
T3: A HSET key city "Da Nang"
T4: B HSET key city "Hue"
T5: key.city = "Hue"
~~~

Both HSET calls succeed. If B based its decision on stale data from T2, B's update may be invalid, yet Redis does not detect it automatically. This is **last writer wins** for that field.

### 4.3. HGETALL Followed by Full-Field HSET Loses Updates Even More Easily

A dangerous pattern:

~~~text
Service A reads entire Hash
Service B updates city = "Hue"
Service A changes display_name in its stale copy,
          then HSETs all old fields back, including city = "Ha Noi"
~~~

Service A unintentionally overwrote B's `city` update. To avoid this:

- Send only fields that actually changed when no whole-entity invariant exists.
- Use **revision/compare-and-set** when update decisions depend on a whole-entity snapshot.
- Use a single command/script/transaction for field groups sharing business invariants.

Distinguishing between **updating only changed fields** and **writing back a full stale snapshot** is a critical API design decision.

## 5. Distinguishing Entity `_rev` from Schema `_schema`

Define two separate metadata fields with distinct purposes:

| Field | Represents | When does it change? |
| --- | --- | --- |
| **_rev** | Revision of a *specific entity*, used to detect writer conflicts | Every time state inside the revision-protected scope changes |
| **_schema** | Version of **data shape**: field set, field names, value encoding, read rules | When data transitions to a new representation |

Example:

~~~text
app:user:42: _schema=1, _rev=7
app:user:43: _schema=1, _rev=15
~~~

Both users follow schema version 1 yet have different revision numbers because they have different edit histories. After migrating only user 42 to schema 2, data may look like:

~~~text
app:user:42: _schema=2, _rev=8
app:user:43: _schema=1, _rev=15
~~~

**Schema version is not entity revision.** Reusing a single **version** field for both purposes easily confuses "schema is at v2" with "record has been edited twice." Use clear names such as **_schema**, **_rev**, or an equivalent convention agreed across the application.

### 5.1. Revisions Require a Unified Writer Contract

If the rule states "every entity content change increments _rev," every write path must comply: APIs, background jobs, maintenance scripts, migrations, imports, and Stream consumers. A direct HSET updating `city` **without incrementing _rev** breaks conflict detection for CAS writers.

Client wall-clock timestamps are not reliable revisions compared to an atomic counter: machines suffer clock skew or generate multiple updates in the same millisecond. A monotonically increasing per-key revision updated alongside the data is easier to verify.

For keys with TTLs, after a key expires and is recreated, _rev may restart at 1. If you must distinguish **a new entity from a prior generation**, add a **generation/creation-id** or a durable record ID from an authoritative data source. Reusing revision numbers after key deletion **does not** prevent the ABA problem (disappearing and reappearing with the same version).

## 6. Checking Revision Before Writing: Compare-and-Set

**Compare-and-set (CAS)** means applying a patch only if current state still matches a known condition, typically the revision returned by a prior read. On mismatch, return a **conflict** result so the application can re-read and decide how to proceed instead of silently overwriting.

~~~mermaid
sequenceDiagram
    participant A as Service A
    participant B as Service B
    participant R as Redis
    A->>R: Read _rev = 7
    B->>R: Read _rev = 7
    A->>R: CAS(expected=7, city=Hue)
    Note over R: Compare 7, update city and _rev=8
    R-->>A: SUCCESS
    B->>R: CAS(expected=7, city=Da Nang)
    Note over R: _rev is now 8
    R-->>B: CONFLICT
~~~

With a proper revision contract, only one of two patches based on **the same stale revision** succeeds. Redis must execute **comparison and update in a single atomic operation**; running HGET then HSET in two calls still suffers race conditions.

### 6.1. Option 1: WATCH / MULTI / EXEC

Applications can use Redis's built-in optimistic locking:

1. **WATCH key** on a connection so Redis tracks changes to that key.
2. **HGET/HMGET** to read revision and needed data on the same connection; the application verifies expected revision and business conditions.
3. If valid, issue **MULTI** and queue commands updating data and _rev.
4. **EXEC**: if the key changed while watched, the transaction aborts and returns null; otherwise queued commands execute in order.
5. On conflict, call **UNWATCH** if needed to clear watch state, re-read, or return a conflict error to the caller.

Interactive example inside **one redis-cli session**, assuming the key already has **_rev=7**:

~~~bash
redis-cli -p 6379
~~~

~~~text
WATCH lab:hash:entity:42
HMGET lab:hash:entity:42 _rev city
MULTI
HSET lab:hash:entity:42 _rev 8 city Hue
EXEC
~~~

**Important:** before typing MULTI, manually verify the HMGET output and proceed only if _rev matches expectations; if not, run UNWATCH. This illustrates the sequence, not an automatic server-side conditional check.

**Reading replies accurately:** HSET inside MULTI returns **QUEUED** when queued, not write success. **EXEC** determines whether the transaction executed or was aborted by WATCH. If EXEC returns an array of replies, check each command for errors; Redis transactions do not provide SQL-style rollbacks for runtime errors. WATCH is bound to a **connection**, so never read on one connection and arbitrarily send MULTI/EXEC on another.

In Redis Cluster, keys in a transaction must obey the **same hash slot** restriction. WATCHing a Redis Hash watches the whole key, not an individual field. Modifying any field in the Hash can abort the transaction even if two writers actually modified independent fields.

### 6.2. Option 2: Lua Script Checking and Updating in One Trip

To avoid multiple round trips with WATCH and reduce client coordination logic, Lua can be used. The example below assumes entities follow **schema 2**, have positive integer **_rev** within a controlled range, and atomically update **display_name** and **city**:

~~~lua
-- KEYS[1]: Redis Hash name, e.g., lab:hash:entity:42
-- ARGV[1]: revision read by client (string)
-- ARGV[2]: new display_name
-- ARGV[3]: new city
local key = KEYS[1]
local schema = redis.call('HGET', key, '_schema')
if not schema then
    return -1  -- missing entity or schema metadata
end
if schema ~= '2' then
    return -3  -- incompatible schema
end

local current = redis.call('HGET', key, '_rev')
if not current then
    return -2  -- missing revision
end
if current ~= ARGV[1] then
    return 0   -- revision conflict, do not write
end

local n = tonumber(current)
if not n or n < 1 or n >= 1000000000000 then
    return -2  -- corrupted revision or outside agreed bounds
end

-- Single HSET updates all fields and revision.
redis.call('HSET', key,
    'display_name', ARGV[2],
    'city', ARGV[3],
    '_rev', tostring(n + 1))
return 1
~~~

Sample script return-code contract:

| Return | Business-layer meaning |
| --- | --- |
| **1** | Patch applied; revision incremented by 1 |
| **0** | Conflict: current revision does not match expected |
| **-1** | Entity/schema metadata not present |
| **-2** | Revision missing or invalid |
| **-3** | Entity uses another schema; compatibility/migration handling needed |
| Redis Error reply | Real error, such as wrong key type or out-of-memory |

The script runs validation and a single HSET as one atomic execution on the Redis server; for other keys on the same server, no command interleaves between check and write. This demonstrates **whole-entity CAS**: even though only two fields changed, the record's overall revision increments.

**Important note on Lua:** sequential execution atomicity does not mean automatic rollback. If a script runs multiple write operations and hits a runtime error on a later one, Redis may keep mutations applied prior to the error. Hence, the sample script performs all checks **before** executing **one HSET** for all updated fields. In more complex scripts, validate types, bounds, arguments, and error risks before any writes.

Scripts must stay short with bounded work: a long-running Lua script blocks the Redis command execution path, increasing latency for other clients. In Redis Cluster, pass key names via **KEYS** and obey hash slot constraints for multi-key scripts.

### 6.3. When Is Revision Unnecessary?

Not every field needs CAS:

- Independent view counters can use **HINCRBY** instead of CAS over a full snapshot.
- Cache fields where "last write wins" is an acceptable policy can use **HSET** directly.
- Idempotent updates depending only on new inputs rather than an old snapshot may not need optimistic locking.

However, if two fields form an invariant like **amount** and **currency**, or an update is valid only while the entity is in **draft** state, enforce revision, expected state, or appropriate transaction control consistently across all writers.

## 7. Hash Schema Changes: Adding, Renaming, Deleting, and Re-Encoding Fields

A Redis Hash is schemaless: a single entity can hold old and new fields simultaneously. That makes rollouts flexible yet makes multi-version applications prone to misreads without an explicit format contract.

Suppose:

~~~text
Schema 1 (older app):
  _schema = "1"
  _rev    = "7"
  name    = "Nguyen Van An"
  city    = "Ha Noi"

Schema 2 (newer app):
  _schema       = "2"
  _rev          = "8"
  display_name  = "Nguyen Van An"
  city          = "Ha Noi"
  locale        = "vi-VN"    (optional)
~~~

Renaming **name → display_name** affects read/write code. Adding **locale** can be backward compatible if older readers ignore unknown fields; conversely, changing **city** from a plain string to JSON or deleting an old field can break older application versions.

### 7.1. Common Types of Changes

| Change type | Example | Suggested handling |
| --- | --- | --- |
| **Add optional field** | Add locale | New readers support defaults; do not assume every entity already has it |
| **Add required field** | Add country_code | Needs backfill or valid derivation rule; validate before marking new schema |
| **Rename field** | name → display_name | Compatibility phase reading both; migrate, then drop old field safely |
| **Change value type/format** | visits from arbitrary text to integer | Validate/convert values; handle invalid legacy data |
| **Split one field into many** | full_address → street, district | Check for data loss or need for supplemental source data |
| **Delete field** | drop legacy_flag | Stop reading/writing in app first, then controlled HDEL |
| **Change business invariant** | status no longer freely editable | Enforce across all writers, not merely by bumping _schema |

Because Redis stores Strings/bytes in fields, a "type change" usually means **changing how the application decodes values**. A Java reader assuming `visits` is always a `Long` can fail parsing even though Redis `HGET` succeeds.

### 7.2. Compatibility Practices During Multi-Version Deployments

A safe migration rollout may look like:

1. **Compatible readers:** new app reads **display_name** if present, falling back to **name**, while recognizing _schema=1/2.
2. **Stabilize writers:** account for services and jobs still writing **name**; if legacy writers remain, coordinate dual-writes or gate schema upgrades.
3. **Migrate data:** migration converts entities to schema 2, updating _rev, _schema, and transformed fields in a controlled manner.
4. **Monitor:** track remaining schema-1 entities, parse errors, revision conflicts, and reader fallback rates.
5. **Narrow compatibility:** remove fallback read branches and HDEL legacy fields only after confirming no readers or writers depend on them.

**Never bump _schema to 2 first and write v2 fields in separate subsequent commands**: in the gap, new readers may see **_schema=2** while required schema-2 data is still missing. Bundle the conversion in one single-key transaction/script and inspect the result.

New readers should also not assume that seeing `display_name` means the entire entity is migrated. During dual-write periods, both fields can coexist; **_schema** is the authoritative declaration of the data contract and must be maintained faithfully.

### 7.3. Lazy Migration vs. Batch Migration

| Strategy | When appropriate | Trade-offs |
| --- | --- | --- |
| **Lazy migration (read-repair)** | Many infrequently accessed entities, spreading cost | Adds read-path latency; concurrent readers can collide migrating |
| **Batch backfill** | Need progress visibility and completion before cutover | Scan/write load; must rate-limit and handle concurrent writers |
| **Temporary dual-read / dual-write** | Overlapping multi-version deployments | Higher complexity; divergence risk if both writes are not atomic |
| **Upgrade schema on write** | Each entity edit upgrades legacy layout as needed | More complex CAS logic; must validate input version |

For backfills over large Hash keyspaces, avoid **KEYS \*** in production; use **SCAN** in batches to find keys, then inspect **_schema** per key. SCAN does not provide a consistent snapshot, can return duplicate keys, and may miss or reflect concurrent edits; migrations must be **idempotent**, checkpointed, and instrumented.

### 7.4. Example Migration Checking Schema and Revision

The example below migrates an entity from schema 1 with field **name** to schema 2 with **display_name**. The script:

1. Reads **_schema**, **_rev**, **name** and validates completeness before writing.
2. Runs only when current schema is 1 and revision matches the client's expected value.
3. In **one HSET**, sets `display_name`, updates **_schema=2**, and increments **_rev**.
4. Keeps **name** during the compatibility period so older readers still work; clean up that field in a separate pass once nothing depends on it.

~~~lua
-- KEYS[1]: Redis Hash currently on schema 1
-- ARGV[1]: expected revision, as a string
local key = KEYS[1]
local schema = redis.call('HGET', key, '_schema')
if not schema then return -1 end     -- missing metadata
if schema == '2' then return 0 end   -- already on new schema
if schema ~= '1' then return -2 end  -- unsupported

local revision = redis.call('HGET', key, '_rev')
local oldName = redis.call('HGET', key, 'name')
if not revision or not oldName then return -3 end
if revision ~= ARGV[1] then return -4 end

local n = tonumber(revision)
if not n or n < 1 or n >= 1000000000000 then return -3 end
redis.call('HSET', key,
    'display_name', oldName,
    '_schema', '2',
    '_rev', tostring(n + 1))
return 1
~~~

Codes **0, -1, -2, -3, -4** must be interpreted by the application per script contract, not treated as Redis Error replies. If two migration workers both read schema 1 and revision 7, the first writes schema 2/revision 8 while the second sees schema 2 and returns **0**, avoiding duplicate conversion.

Preserving **name** during schema transition is intentional for compatibility. **It does not make old writers automatically safe**: if a legacy writer keeps updating **name** after schema 2 was written, **name** and **display_name** can diverge. Before permitting schema-2 writes, ensure legacy writers are upgraded, stopped, or executing atomic dual-writes under a shared contract.

Once all readers and writers stop depending on **name**, a cleanup job can re-verify schema/revision and remove the legacy field with HDEL. If revisions track **every field mutation**, cleanup must increment revision in the same operation. Avoid blind bulk HDEL merely because a record was previously observed on schema 2.

### 7.5. When Should Migration Be Treated as Failed?

Halt or route to a manual inspection queue when:

- Required legacy fields are missing or contents cannot be converted safely.
- Revision is invalid, the key is a String/List instead of a Hash, or multiple apps wrote non-conforming data.
- An un-upgraded writer keeps writing legacy fields or skipping **_rev** updates.
- TTL/eviction causes keys to vanish mid-migration, especially when Redis is a cache over a source database.
- Migration risks deleting a field still used by running application versions.

Never mark **_schema=2** just to get a reader past a version check if schema-2 invariants are not satisfied.

## 8. TTL, Field Deletion, and Entity Lifecycle

### 8.1. Hash Key TTL

In key-level TTL models, Redis expires **the entire Hash**, including **_schema**, **_rev**, and all fields. Example:

~~~bash
redis-cli -p 6379 HSET lab:hash:session:42 _schema 2 _rev 1 state active
redis-cli -p 6379 EXPIRE lab:hash:session:42 300
redis-cli -p 6379 TTL lab:hash:session:42
~~~

**HSET on an existing Hash key normally preserves the key's TTL**, unlike `SET` replacing a String key which drops old TTL unless specified otherwise. However, **HSET creating a new Hash from an absent key does not set a TTL automatically**. If the application crashes between initial HSET and EXPIRE, a key may persist without expiration.

When creating a Hash with a TTL must be atomic with respect to other clients, combine them in **MULTI/EXEC** or Lua with proper checks. Example inside **an interactive redis-cli connection**:

~~~text
MULTI
HSET lab:hash:session:43 _schema 2 _rev 1 state active
EXPIRE lab:hash:session:43 300
EXEC
~~~

This transaction sets the TTL at the end; no other commands interleave between the queued commands during `EXEC`. Still, it is **not** a create-if-absent operation: if the key already existed, HSET overwrites the listed fields and EXPIRE resets the lifetime. If one-time initialization is needed, add an existence guard via WATCH/transaction or script.

### 8.2. HDEL on the Last Field and Entity Recreation Risks

When a Hash loses all fields, Redis does not keep an empty Hash as a queryable key. A subsequent HSET on the same key name can recreate an entity **lacking _schema, _rev, or TTL** unless the writer initializes full metadata.

Define lifecycles explicitly:

- **Soft delete:** write a **deleted**/tombstone state and revision per contract, optionally with a TTL.
- **Hard delete:** `DEL` the whole key, removing all fields and metadata.
- **Recreation:** add a generation ID / creation ID when distinguishing a new object reusing an old key name.

A record deleted and recreated with **_rev=1** can trick a long-running writer into confusing entity generations. Revision-only CAS needs a generation identifier if this scenario matters to business correctness.

### 8.3. Per-Field TTL in Newer Redis Versions

Redis **7.4 and later** added commands for **hash field expiration**, such as **HEXPIRE**, **HPEXPIRE**, **HTTL**, and **HPTTL**. They set or query expiration at the field level, distinct from key-level EXPIRE/TTL. Availability depends on the **Redis version and managed service** in use; do not assume every cluster or Java library supports them.

Syntax example on supported versions:

~~~text
HEXPIRE user:42 120 FIELDS 1 verification_code
HTTL user:42 FIELDS 1 verification_code
~~~

If your design uses per-field TTL, verify field-edit behavior, migration interaction, and how clients represent expired fields. Never infer per-field TTL from **key** TTL. Metadata fields **_schema** and **_rev** generally need lifecycles tied to the whole entity; letting them expire while business fields survive can break the CAS contract.

## 9. Redis Cluster: One Hash Is One Key, Not Multiple Shards

Every Redis Hash, even with hundreds of fields, remains **a single Redis key** belonging to **one hash slot** in Redis Cluster. Redis does not automatically spread fields of a Hash across multiple masters.

~~~text
app:user:{42}:profile       -> one Redis Hash -> one slot
app:user:{42}:permissions   -> one Redis Hash -> same slot via tag {42}
app:user:{43}:profile       -> may live on another slot/master
~~~

A script/transaction touching only **one Hash key** never hits CROSSSLOT across different fields. If code must update **profile** and **permissions** in one transaction, those two **keys** must share a slot under Redis Cluster rules. Hash tags co-locate related keys in one slot; fields within the same Hash do not need separate tags.

Design trade-offs:

| Decision | Benefit | Trade-off |
| --- | --- | --- |
| One Hash per user | Independent field updates, simple key lookups | Entire Hash and its CPU processing sit on one master |
| Multiple Hashes by concern | Distinct TTLs/lifecycles, independent schema evolution | Multi-key transactions need same slot or app coordination |
| One massive Hash for an entire tenant | Single-key lookup convenient in narrow cases | Hot key, huge HGETALL replies, hard to scale/bound memory |
| User-scoped hash tags | Co-locates one user's keys | No atomic transactions across different users in different slots |

For an entity whose fields share a lifecycle, a Hash saves overhead compared to creating one Redis key per attribute. Still, never turn a Hash into a table of millions of independent entities just to have "a single key": a massive key resists load balancing and increases traversal/scan costs.

Redis replication and failover are typically asynchronous: even after CAS returns success on the primary, a newly acknowledged write may not have reached a promoted replica when a primary fails. Revisions detect **writer conflicts**, yet they do **not** guarantee RPO=0 or durability across crashes. For critical records, configure an authoritative data store, persistence, backups, and recovery workflows.

## 10. Java Lettuce Example: Reading a Hash and Updating with CAS

In Java applications, Redis clients such as Lettuce provide Hash operations. This example uses Java 17, a compatible Lettuce version, and a local learning Redis instance. For production, add dependencies, authentication, TLS, timeouts, monitoring, and environment-appropriate error handling.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.Map;

public final class RedisHashRevisionDemo {
    private RedisHashRevisionDemo() {}

    // Short script: update fields only when entity is on schema 2
    // and revision has not changed since the caller read it.
    static final String CAS_SCRIPT = """
        local schema = redis.call('HGET', KEYS[1], '_schema')
        if schema ~= '2' then return -3 end
        local oldRev = redis.call('HGET', KEYS[1], '_rev')
        if not oldRev then return -2 end
        if oldRev ~= ARGV[1] then return 0 end
        local n = tonumber(oldRev)
        if not n or n < 1 or n >= 1000000000000 then return -2 end
        redis.call('HSET', KEYS[1],
            'display_name', ARGV[2],
            'city', ARGV[3],
            '_rev', tostring(n + 1))
        return 1
        """;

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        String key = "lab:java:hash:user:42";

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            // Delete keys only in lab environments; never use this
            // to initialize a live user-facing entity.
            redis.del(key);
            redis.hset(key, Map.of(
                "_schema", "2",
                "_rev", "1",
                "display_name", "An",
                "city", "Ha Noi"
            ));

            Map<String, String> snapshot = redis.hgetall(key);
            String expectedRev = snapshot.get("_rev");

            Long result = redis.eval(
                CAS_SCRIPT,
                ScriptOutputType.INTEGER,
                new String[] { key },
                expectedRev, "Binh", "Hue"
            );

            if (result == 1L) {
                System.out.println("Updated: " + redis.hgetall(key));
            } else if (result == 0L) {
                System.out.println("Conflict: reload before retry");
            } else {
                System.out.println("Invalid entity/schema: " + result);
            }

            redis.del(key); // clean up lab data
        } finally {
            client.shutdown();
        }
    }
}
~~~

In the code above, **HGETALL** takes only a read snapshot. That snapshot can go stale at any instant; the CAS script checks the revision before writing. Return value **1** means update succeeded, **0** means conflict, and negative values are script-defined business signals. A Redis Error reply or timeout makes Lettuce throw an exception and must not be misinterpreted as a conflict.

If another write path calls **HSET** directly without updating **_rev**, CAS elsewhere will miss that mutation. Centralize writes through a repository/service or script enforcing the same revision contract. When reading from HGETALL, validate required fields, schema version, and value types before constructing domain objects.

### 10.1. Data Encoding and Nulls in Java

Lettuce Hash methods typically return:

| Call | Possible return value |
| --- | --- |
| **hget(key, field)** | String or null if field does not exist |
| **hgetall(key)** | Map of fields/values; may be empty |
| **hset(key, Map)** | Number of **newly added** fields, not modified count |
| **hsetnx(key, field, value)** | Boolean indicating whether the field was added (depends on library API) |
| **hincrby(key, field, amount)** | Long holding the new value |
| **hdel(key, fields...)** | Long holding count of deleted fields |

Do not treat `0` from HSET as "nothing changed": HSET returns 0 when overwriting existing fields. Do not treat `null` from HGET as proof of a Redis failure; the field may simply be absent. When a field holds JSON or numeric strings, failing to decode into a Java object is an **application schema/serializer error**, not necessarily a Redis server error.

### 10.2. Retrying When Connection Drops Mid-Write

If the application sends CAS and hits a timeout, the script may have succeeded while the reply was lost. Retrying with the same expected revision typically returns a conflict because the revision already incremented; that **does not prove another writer modified the data**. The application must re-read to verify intended state, check request IDs, or apply an idempotency strategy.

Patches with side effects outside Redis (such as sending emails or charging payments) need deduplication beyond CAS. Revision controls only a Redis entity at the instant the server processes the command.

## 11. Hands-On Redis Hash: Partial Update, CAS, and Migration

Practice on a **lab** Redis instance on port **6379**. Commands create/delete keys prefixed with **lab:hash:**; never run against production data. Adjust host/port, TLS, and auth per real environment.

### Step 1 — Initialize and Read an Entity on Schema 2

~~~bash
redis-cli -p 6379 DEL lab:hash:entity:42
redis-cli -p 6379 HSET lab:hash:entity:42 _schema 2 _rev 1 display_name An city "Ha Noi"
redis-cli -p 6379 HGETALL lab:hash:entity:42
redis-cli -p 6379 HMGET lab:hash:entity:42 _schema _rev display_name city
~~~

Expect the Hash to hold **_schema=2**, **_rev=1**, **display_name=An**, **city=Ha Noi**. Pair ordering from HGETALL is not an application contract, so do not rely on it; HMGET returns values in requested field order.

### Step 2 — Partial Update on a Non-Versioned Hash

Use a separate Hash to demonstrate plain updates without violating the CAS contract of Step 1's entity:

~~~bash
redis-cli -p 6379 HSET lab:hash:partial:42 name An city "Ha Noi"
redis-cli -p 6379 HSET lab:hash:partial:42 city Hue
redis-cli -p 6379 HGET lab:hash:partial:42 name
redis-cli -p 6379 HGET lab:hash:partial:42 city
redis-cli -p 6379 HSETNX lab:hash:partial:42 locale vi-VN
redis-cli -p 6379 HSETNX lab:hash:partial:42 locale en-US
redis-cli -p 6379 HDEL lab:hash:partial:42 city
redis-cli -p 6379 HEXISTS lab:hash:partial:42 city
~~~

HSET updates **city** while preserving **name**. HSETNX adds `locale` only the first time; the second call returns 0. HDEL removes `city` and HEXISTS returns 0. Replacing HDEL with `HSET ... city ""` would leave HEXISTS returning 1 because the field still exists.

### Step 3 — Update Entity with CAS

Run a one-line Lua script in the terminal combining revision check and write **in a single Redis call**:

~~~bash
redis-cli -p 6379 EVAL "local s=redis.call('HGET',KEYS[1],'_schema'); if s~='2' then return -3 end; local v=redis.call('HGET',KEYS[1],'_rev'); if not v then return -2 end; if v~=ARGV[1] then return 0 end; local n=tonumber(v); if not n or n<1 or n>=1000000000000 then return -2 end; redis.call('HSET',KEYS[1],'display_name',ARGV[2],'city',ARGV[3],'_rev',tostring(n+1)); return 1" 1 lab:hash:entity:42 1 Binh Hue
redis-cli -p 6379 HMGET lab:hash:entity:42 _rev display_name city
~~~

The first run is expected to return **1**, and HMGET returns **2, Binh, Hue**. Re-running **the exact same EVAL with expected revision 1** returns **0** and skips writing because **_rev** is now 2. To update further, the application must reload the new revision and re-evaluate business rules before passing expected revision 2.

### Step 4 — Migrate a Legacy Hash

~~~bash
redis-cli -p 6379 HSET lab:hash:legacy:43 _schema 1 _rev 4 name Lan city "Ha Noi"
redis-cli -p 6379 HGETALL lab:hash:legacy:43
~~~

Next, run the compact migration script, retaining the old field during the compatibility phase:

~~~bash
redis-cli -p 6379 EVAL "local s=redis.call('HGET',KEYS[1],'_schema'); if not s then return -1 end; if s=='2' then return 0 end; if s~='1' then return -2 end; local v=redis.call('HGET',KEYS[1],'_rev'); local name=redis.call('HGET',KEYS[1],'name'); if not v or not name then return -3 end; if v~=ARGV[1] then return -4 end; local n=tonumber(v); if not n or n<1 or n>=1000000000000 then return -3 end; redis.call('HSET',KEYS[1],'display_name',name,'_schema','2','_rev',tostring(n+1)); return 1" 1 lab:hash:legacy:43 4
redis-cli -p 6379 HGETALL lab:hash:legacy:43
~~~

Expect the script to return **1**. Afterward, the entity has **_schema=2**, **_rev=5**, **display_name=Lan**, and retains **name=Lan** for compatibility. Running the script again returns **0** because schema is already 2; the migration is idempotent provided no legacy writer continues mutating data.

### Step 5 — Check TTL and Counters

~~~bash
redis-cli -p 6379 EXPIRE lab:hash:partial:42 300
redis-cli -p 6379 TTL lab:hash:partial:42
redis-cli -p 6379 HSET lab:hash:partial:42 city DaNang
redis-cli -p 6379 TTL lab:hash:partial:42
redis-cli -p 6379 HINCRBY lab:hash:stats:42 views 1
redis-cli -p 6379 HINCRBY lab:hash:stats:42 views 5
redis-cli -p 6379 HGET lab:hash:stats:42 views
~~~

HSET updates an existing Hash and **preserves the key's TTL**. HINCRBY on the stats Hash returns **1** then **6** if `views` was absent beforehand. This is a standalone counter; do not infer from this example that HINCRBY automatically increments **_rev** on a versioned entity.

### Step 6 — Clean Up Lab Data

~~~bash
redis-cli -p 6379 DEL lab:hash:entity:42 lab:hash:partial:42 lab:hash:legacy:43 lab:hash:stats:42
~~~

DEL returns the number of keys actually removed. Never run FLUSHDB/FLUSHALL to clean up an exercise, and never run DEL commands on a Redis instance holding real shared data.

## 12. Performance, Monitoring, and Operating Schema Migrations

### 12.1. Read Only Needed Fields Instead of Full Large Hashes

**HGETALL** returns every field/value of a Hash. For small Hashes, this is a simple way to hydrate an entity. For Hashes with tens of thousands of fields or large values, HGETALL incurs cost proportional to total data fetched, encoded, and transferred; one huge command can raise latency for other clients.

If only **_schema**, **_rev**, and **city** are needed to prepare an update, use:

~~~bash
redis-cli -p 6379 HMGET app:user:42 _schema _rev city
~~~

**HMGET** returns only requested fields, cutting response bytes and avoiding unnecessary full-snapshot transfers. To iterate a large Hash, use **HSCAN**:

~~~bash
redis-cli -p 6379 HSCAN app:user:42 0 COUNT 100
~~~

HSCAN returns a cursor and a scan batch. The application must continue passing the new cursor until it returns **0**; **COUNT** is only a work hint, and one batch may return few or zero fields. HSCAN is **not** a consistent snapshot if the Hash changes mid-scan; applications must tolerate duplicate entries and changing state.

Separate two goals cleanly:

- **Reading a small entity for business requests:** HGETALL or HMGET depending on needed fields.
- **Inspecting/backfilling a huge Hash:** incremental HSCAN with rate control and deduplication; avoid HGETALL over the wire merely for convenience.

An oversized Hash key remains a single key on one master; Redis Cluster does not split its fields automatically. If operations on one huge Hash become a bottleneck, split into multiple keys along business boundaries and appropriate hash tags, keeping multi-key transaction limits in mind.

### 12.2. Metrics to Monitor

| Metric / tool | What to know |
| --- | --- |
| **HLEN key** | How many fields the Hash currently contains |
| **MEMORY USAGE key** | Redis memory used by the key, useful for spotting big Hashes |
| **TYPE key** | Whether the key is still a Hash or was overwritten with another type |
| **TTL / PTTL key** | Whether the key is expiring soon, lost TTL, or lacks TTL |
| **INFO commandstats** | Which command groups are frequent or expensive |
| **SLOWLOG GET** | Whether slow commands execute on server, e.g., huge HGETALL or long scripts |
| **INFO memory / INFO cpu** | Overall instance memory and CPU load |
| **App metric: CAS conflicts** | How many requests were rejected due to revision mismatch |
| **App metric: schema distribution** | Share of entities per _schema, count still needing migration |
| **App metric: parse failures** | Wrong-type, missing, or undecodable field values |

Sample observation commands on a lab Redis instance:

~~~bash
redis-cli -p 6379 HLEN lab:hash:entity:42
redis-cli -p 6379 MEMORY USAGE lab:hash:entity:42
redis-cli -p 6379 TYPE lab:hash:entity:42
redis-cli -p 6379 INFO commandstats
redis-cli -p 6379 SLOWLOG GET 10
~~~

SLOWLOG excludes network wait times, client queuing, and Java application processing. When measuring Hash update performance, include Java-side **p50/p95/p99** percentiles, connection-borrow wait time, and retry/timeout counts.

### 12.3. When Conflict Rates Climb

Conflicts are not automatically a system bug: a working CAS revision rejects competing patches when multiple clients edit a hot entity. Still, high conflict rates can signal:

1. Too many workers modifying the same entity concurrently.
2. Overly broad revision scope: independent fields invalidating each other's snapshots.
3. A writer updating more fields than necessary, amplifying conflicts and load.
4. Cache rebuilds/migrations rewriting records unnecessarily, bumping revisions without business changes.
5. Aggressive client retries after timeouts piling pressure onto a hot entity.

Mitigations include splitting independent subsets into separate Hashes/keys, serializing work per entity, coalescing updates, tightening patch APIs, or adopting last-writer-wins on fields that genuinely do not need CAS. Never disable conflict detection just to shrink a conflict metric when business correctness relies on preserving updates.

### 12.4. Errors to Distinguish

| Scenario | Error category | How to handle |
| --- | --- | --- |
| **HGET** returns null | Normal data reply | Distinguish missing field vs. missing entity via metadata/API rules |
| **HSET** returns 0 | No new fields added | May have updated existing values; not an error |
| CAS script returns 0 | Business conflict | Reload revision, merge patch, or return conflict |
| Migration script returns negative code | Failed schema/revision preconditions | Diagnose and handle entity; avoid infinite retry loops |
| **WRONGTYPE** | Key currently is not a Hash | Trace schema bug, key collision, or wrong write path |
| **NOAUTH / NOPERM** | Missing authentication or permission | Fix ACL/credentials; avoid over-privileged accounts |
| **OOM** | Write rejected due to memory limits/policy | Check maxmemory, eviction, payload size, capacity |
| **MOVED / ASK** | Cluster topology shift | Use a cluster-aware client and refresh routing |
| Timeout during CAS | Indeterminate whether write succeeded | Verify state; use request ID/idempotency before retrying |

Log operation type, error code, schema version, expected revision, outcome, and latency. Avoid logging raw field values holding tokens, user PII, or sensitive data.

## 13. Design Checklist and Common Misconceptions

### 13.1. Quick Selection Table

| Need | Choice | Reminder |
| --- | --- | --- |
| Update one independent field | **HSET** | Does not delete other fields |
| Update multiple fields together | **One HSET with multiple field/value pairs** | Fields update within a single command |
| Delete an attribute | **HDEL** | Not the same as storing an empty string |
| Add default field if absent | **HSETNX** | Condition applies per field |
| Increment a counter in a Hash | **HINCRBY** | Atomic for that integer field alone |
| Update based on a prior snapshot | **WATCH/MULTI/EXEC or Lua CAS** | Compare revision/expected state before writing |
| Identify entity data layout | **_schema** | Do not reuse it as conflict revision |
| Detect competing writers | **_rev** | Increment alongside data on all relevant write paths |
| Transition to a new layout | **Migration checking _schema/_rev** | Support legacy versions and staged rollout |
| Traverse a large Hash | **HSCAN** | Cursor-based, not a snapshot |
| Preserve Hash key TTL | **EXPIRE/TTL and creation rules** | New HSET does not set TTL automatically |
| Multi-Hash transactions in Cluster | **Same-slot hash tags** | No atomic transactions across multiple masters |

### 13.2. Common Misconceptions

| Claim | Accurate understanding |
| --- | --- |
| "HSET returning 0 means nothing changed." | HSET returns newly added field count; overwriting existing fields typically returns 0. |
| "Two writers editing a Hash with HSET are always safe." | Each command is atomic, yet two writers can still overwrite one another or break business invariants. |
| "Updating one field requires HGETALL first." | HSET/HGET/HMGET operate directly on the needed fields. |
| "HGET returning null is identical to an empty string." | Null means field/key absent; empty string is a valid stored value. |
| "Revision and schema version are the same thing." | _rev tracks entity edits; _schema specifies data layout. |
| "WATCH locks the key for one client." | WATCH is optimistic control; it causes EXEC to abort if the key changes. |
| "A failing Lua script rolls back writes before the error." | Redis scripts do not roll back completed writes prior to a runtime error. |
| "Setting _schema to 2 finishes migration." | Actual fields, readers/writers, data conversion, and validation must all match schema 2. |
| "HSET always sets TTL like SET EX." | HSET on a missing key creates a Hash without TTL; define explicit expiration rules. |
| "Hash fields are distributed across Cluster masters." | A Hash is one Redis key, mapped to one hash slot on one master. |
| "Successful CAS guarantees no loss on primary failure." | Asynchronous replication can lose recent writes during failover. |

### 13.3. Self-Check Questions

1. Why does **HSET key city Hue** preserve `display_name`, while **HSET of an entire stale snapshot** can overwrite edits just made by another service?
2. Is a single HSET updating three fields atomic relative to other commands? Does that prevent two independent requests from losing updates?
3. Why should **_schema** and **_rev** be separate rather than one `version` field?
4. Does WATCH monitor a key or individual fields? What happens if another writer changes an unrelated field before EXEC?
5. If CAS returns a conflict after a timeout, can you conclude another worker modified the entity?
6. When renaming **name** to **display_name**, why should you not update **_schema=2** in one command and update the field later?
7. What happens to the key if HDEL deletes the last field? How should revision logic handle entities deleted and recreated?
8. Why should HGETALL be avoided on huge Hashes in low-latency request paths?
9. When a Hash has a 300-second TTL, does HSET updating a field drop the key's TTL like a plain String `SET`?
10. Does Redis Cluster split a Hash with one million fields across multiple slots to speed up updates?

**Hints:** (1) Single-field HSET updates only that field, whereas writing a full snapshot copies back stale values; (2) single command is atomic yet independent requests can still race; (3) schema and edit history vary along independent axes; (4) WATCH tracks the whole key, so unrelated field edits can abort EXEC; (5) no, the initial attempt may have succeeded; (6) readers could observe the new schema before data is migrated; (7) the key vanishes, requiring a generation ID to distinguish generations; (8) high execution time and payload size; (9) HSET usually keeps the key's TTL while the key exists; (10) no, each Hash is a single key/slot.

The core of Redis Hash design is **updating only the right field scope, controlling cross-field dependencies, and separating data changes from data-format changes**. HSET/HDEL/HINCRBY fit simple updates; revisions with CAS prevent stale-snapshot overwrites; schema versions and compatible migrations make multi-version Java rollouts safer. These mechanisms only work when every writer honors the shared data contract, TTL rules, error handling, and real-world verification.
