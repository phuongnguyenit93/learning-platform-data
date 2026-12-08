# Multi-Key Limitations and Hash Slots in Redis Cluster

## 1. Lesson Objectives

In a Java application using Redis, reading a single key with `GET` is usually straightforward. However, when the application migrates from **standalone Redis** to **Redis Cluster**, code that used to run fine can suddenly fail with:

```text
CROSSSLOT Keys in request don't hash to the same slot
```

For example, a service wants to update an order status and a reserved balance in **one transaction**, or read multiple keys at once with `MGET`. In standard Redis Cluster, keys are distributed by **hash slot**; a multi-key operation can only execute according to the distribution rules supported by Cluster.

This lesson belongs to the **Transactions and Concurrency** chapter of the Redis module, focusing on multi-key limitations in **Redis Open Source Cluster following the standard cluster specification**. Some Redis Cloud/Enterprise products provide different coordination mechanisms or exceptions for certain commands; do not assume those exceptions apply to Redis Cluster OSS.

After this lesson, you can:

1. Explain why Redis divides the keyspace into **16,384 hash slots** and how slots are computed with CRC16.
2. Use `CLUSTER KEYSLOT` to determine each key's slot and understand how `CROSSSLOT` differs from `MOVED`, `ASK`, and `TRYAGAIN`.
3. Design **hash tags** in key names so keys that truly require joint operations share the same slot.
4. Identify limits of `MGET`, `MSET`, multi-key `DEL`, set operations, `RENAME`, `MULTI/EXEC`, `WATCH`, and Lua scripts.
5. Distinguish atomicity within **one slot** from combining multiple operations across **multiple slots** at the application layer.
6. Structure safe Java/Jedis Cluster code, handling redirects, retries, same-slot testing, and hot-key risks.

> **Main takeaway:** Redis Cluster is not a distributed transaction coordinator over the entire keyspace. **Same hash slot** is the foundational requirement for most multi-key operations with atomic semantics in Cluster OSS. **Being on the same node in different slots is still not enough.**

## 2. Review of the Redis Cluster Model

Redis Cluster distributes keys across multiple primary nodes. Instead of picking a node directly from the key name, Redis first maps the key to an **integer slot from 0 to 16,383**, and each primary serves a subset of slots.

```text
                   Redis Cluster
               16,384 hash slots

          0                           16383
          +-------------------------------+
          |       Entire keyspace         |
          +-------------------------------+
                |           |          |
                v           v          v
           Primary A    Primary B  Primary C
           slots ...    slots ...  slots ...
                |           |          |
             Replica     Replica    Replica

  Key -> hash algorithm -> hash slot -> primary owning the slot
```

When a cluster is stable, **each slot** has one primary responsible for it. Multiple slots can reside on the same primary, yet Redis still keeps them distinct under multi-key execution rules.

Hypothetical example:

| Key | Slot | Serving Node |
| --- | ---: | --- |
| `cart:42` | 3000 | Primary A |
| `profile:42` | 7100 | Primary A |
| `inventory:sku-9` | 12000 | Primary C |

The first two keys are **on the same Primary A, yet in different slots**. An `MGET cart:42 profile:42` command does not automatically become valid just because both currently happen to be served by the same Redis process.

Slot numbers in the table are **illustrative only**. Run `CLUSTER KEYSLOT` to find the actual slot for a specific key.

### 2.1. Standalone Redis vs. Redis Cluster

| Feature | Standalone | Standard Redis Cluster |
| --- | --- | --- |
| Key distribution | One instance serves keyspace | Keys distributed across 16,384 slots |
| Single-key `GET` | Works on instance | Client must reach node owning the slot |
| Multi-key `MGET` | Reads multiple keys in one command | Generally all keys must share the same slot |
| Multi-key `MULTI/EXEC` | Transacts across keys in instance | Transaction keys must share the same slot |
| Multi-key Lua | Accesses multiple keys in instance | Accessed keys must share the same slot and be declared |
| Cross-node coordination | Not applicable in single instance | No default cluster-wide transactions |
| Redis database index | Multiple DBs configurable | Redis Cluster uses database 0; `SELECT` multiple DBs not supported as in standalone |

Redis Cluster improves scalability and data distribution, at the trade-off of **data locality** constraints and multi-key handling rules.

## 3. How Are Hash Slots Calculated?

When a key **has no valid hash tag**, the base formula is:

\[
\operatorname{slot}(key)=\operatorname{CRC16}_{\mathrm{XMODEM}}(key)\bmod 16384
\]

The CRC16 variant used here is **XMODEM** with polynomial `0x1021`, initial value `0x0000`, and no input/output bit reflection. It operates on the **bytes of the key name**, not on the key's data type or value.

For instance, storing a key as a String, Hash, or Sorted Set does not affect its slot if the **key name is identical**; data type does not enter the distribution hash function.

### 3.1. Properties to Remember

- The slot count is fixed at **16,384**, numbered `0` through `16383`.
- Two different keys **can happen to land in the same slot** by hash collision; a hash tag is not strictly required for coincidence.
- Two keys with very similar names **are not guaranteed** to share a slot.
- One slot can hold **many keys** of various data structures.
- One primary typically serves **many slots**; node count is not slot count.
- Migrating a slot between nodes **does not change a key's hash output**.

### 3.2. Check Slots Instead of Guessing

Connect to a Redis Cluster and run:

```redis
CLUSTER KEYSLOT user:1
CLUSTER KEYSLOT user:2
CLUSTER KEYSLOT order:42:state
CLUSTER KEYSLOT order:42:total
```

`CLUSTER KEYSLOT key` returns an integer in `0..16383`. Never assume two keys for the same tenant or prefix share a slot; measure them or design hash tags.

In the Redis CLI, use Cluster-aware mode if redirects between nodes are needed:

```bash
redis-cli -c -h 127.0.0.1 -p 7000
```

The host/port above is a **practice environment example**. Replace it with the endpoint of a Cluster you are authorized to access; this command does not create a new Cluster.

### 3.3. Key Names and Byte-Level Results

Redis does not normalize Unicode in key names before hashing. Two visually similar strings encoded with different UTF-8 byte sequences can land in **different slots**. In Java systems, standardize ID/key construction using stable conventions—such as ASCII for internal identifiers—and never change key serialization arbitrarily across services.

## 4. Hash Tags: Forcing Related Keys into the Same Slot

Redis Cluster supports **hash tags**: when a key name contains a valid brace pair with non-empty content, Redis hashes only the substring between the first `{` and the first valid `}` per Cluster rules.

Example:

```text
shop:order:{42}:state
shop:order:{42}:total
shop:order:{42}:events
             ^^
   Same hash tag = "42"
```

These three keys share **the same slot**, even though their prefixes and suffixes differ.

### 4.1. Verifying with CLUSTER KEYSLOT

```redis
CLUSTER KEYSLOT demo:cluster:{order42}:state
CLUSTER KEYSLOT demo:cluster:{order42}:total
CLUSTER KEYSLOT demo:cluster:{order42}:audit
```

All three return the same slot number, because the hashed substring is `order42`.

Changing the tag:

```redis
CLUSTER KEYSLOT demo:cluster:{order43}:state
```

Tag `order43` **is not guaranteed** to share a slot with `order42`. They might collide by CRC16 coincidence, but designs must never rely on coincidence.

### 4.2. Hash Tag Parsing Rules: Not Just "Any Braces"

Redis scans from the first `{` and the first `}` appearing after it:

| Key Name | Hashed Substring |
| --- | --- |
| `foo{user42}bar` | `user42` |
| `a{cart42}:items` | `cart42` |
| `b{cart42}:total` | `cart42` |
| `foo{}{bar}` | **Entire key name**, because the first pair is empty |
| `foo{{bar}}zap` | `{bar`, because that lies between the first `{` and first `}` |
| `foo{a}{b}` | `a`, the first valid pair is chosen |
| `foo{unclosed` | **Entire key name**, because no closing `}` follows |

Therefore, do not put arbitrary braces in key names and assume Redis picks the pair "intended by business logic." Use a simple template in key-building code and test it with `CLUSTER KEYSLOT`.

### 4.3. "Same Slot" Differs from "Same Prefix"

Two keys:

```text
shop:order:42:state
shop:order:42:total
```

share the prefix `shop:order:42:`, yet Redis hashes **the full key name** when there is no tag, so they can sit in different slots.

Conversely:

```text
shop:order:{42}:state
shop:order:{42}:total
```

have the same hashed part `42`, so they are **guaranteed to share a slot**.

**Hash tags are not the only way two keys can land in the same slot**; however, they are the explicit and reliable way to colocate related keys.

## 5. CROSSSLOT: Why Is a Multi-Key Command Rejected?

Typical error message:

```text
(error) CROSSSLOT Keys in request don't hash to the same slot
```

It means a command asked Redis to operate on **multiple keys belonging to different slots**, whereas that command requires a single slot in standard Redis Cluster. This is a **key-distribution violation**, not merely "sent to the wrong node."

Example of independent keys:

```redis
CLUSTER KEYSLOT user:1
CLUSTER KEYSLOT user:2
MGET user:1 user:2
```

In Redis Cluster, `user:1` and `user:2` belong to different slots, so a standard `MGET` is rejected with `CROSSSLOT`.

### 5.1. A Valid Multi-Key Command

```redis
MSET demo:cluster:{u42}:name "An" demo:cluster:{u42}:city "Da Nang"
MGET demo:cluster:{u42}:name demo:cluster:{u42}:city
```

Both keys share tag `u42` and thus share a slot. `MSET` can write both and `MGET` can read both **in a single server command**.

With the same pattern using different tags:

```redis
MGET demo:cluster:{u42}:name demo:cluster:{u43}:name
```

Do not assume this will succeed, because `u42` and `u43` usually sit in different slots. Before trying in production, verify slots and permitted data scopes.

### 5.2. Why Doesn't a Cluster-Aware Client "Fix" CROSSSLOT?

Jedis Cluster, Lettuce Cluster, and `redis-cli -c` can route commands to the appropriate node. However:

- A multi-key command like `MGET` remains **one logical command** subject to Redis rules.
- If the keys belong to different slots, routing the command to Node A or Node B **cannot turn it into a cross-slot transaction**.
- Some clients expose APIs that **split** reads/writes into per-key or per-slot commands. While the output may "look like a multi-slot MGET," **it no longer provides atomicity or a point-in-time snapshot**.

Never equate **client-side batch splitting** with **server support for an atomic multi-slot command**.

## 6. Multi-Key Commands Commonly Restricted to the Same Slot

| Command Group | Examples | Condition in Standard Redis Cluster |
| --- | --- | --- |
| Multi-key read/write | `MGET`, `MSET`, `MSETNX` | Keys in one command must share a slot |
| Multi-key delete | `DEL k1 k2`, `UNLINK k1 k2` | When run as one multi-key command, keys must share a slot |
| Rename/copy | `RENAME source dest`, `RENAMENX`, `COPY` | Source and destination must share a slot |
| Set operations | `SUNION`, `SINTER`, `SDIFF`, `SINTERSTORE` | All involved keys must share a slot |
| Sorted Set operations | `ZUNION`, `ZINTER`, `ZDIFF` and `STORE` variants | All involved keys must share a slot |
| List transfers | `LMOVE source dest ...`, `BLMOVE` | Involved keys must share a slot |
| Bitwise | `BITOP operation dest key [key ...]` | Destination and source keys must share a slot |
| Multi-Stream read | `XREAD STREAMS k1 k2 id1 id2` | Stream keys must share a slot |
| Transactions | `WATCH` / `MULTI` / `EXEC` | Watched and used keys must share a slot |
| Lua/Redis Functions | Multi-key `EVAL`/`EVALSHA`/`FCALL` | Accessed keys must be declared and share a slot |

**Important:** commands like `HGETALL`, `HMGET key field1 field2`, and `MSET` use "multi" in different senses. `HMGET` reads **multiple fields of a single Hash key**, so it is **single-key** and needs no hash tags between fields. Likewise, `ZADD key score member ...` takes multiple members while touching only **one key**.

### 6.1. Hash Example: One Key Holding Multiple Fields

Instead of storing two keys:

```text
shop:order:42:status
shop:order:42:amount
```

you can store them in **one Redis Hash**:

```redis
HSET demo:cluster:order42 status "CREATED" amountVnd "250000"
HMGET demo:cluster:order42 status amountVnd
```

Here `HMGET` is a **single-key** operation, avoiding cross-slot issues. Keep in mind that fields in the same Hash share one key TTL, memory quota, and key-level access policy; weigh this when choosing your model.

### 6.2. In Standard Cluster: Same Node Still Requires Same Slot

A common interview question asks: "If two keys in different slots currently sit on the same primary, does `MGET` work?"

**Do not rely on node placement.** Redis Cluster enforces the single-slot rule for those commands; slot reassignment via resharding can occur at any time. Transaction data locality relies on **slots**, not "happening to share an IP address."

### 6.3. Product-Specific Exceptions Do Not Break General Design Rules

Redis Cloud/Enterprise or Active-Active deployments may offer special cross-slot handling for **certain read commands or configurations**. Always verify your exact deployment before applying the rule table above. In this lesson, all commands target **Redis Open Source Cluster** per the cluster specification.

## 7. Designing Hash Tags Around Transaction Boundaries

Not every key in an application needs to share a slot. Hash tags should reflect **the smallest boundary of operations needing atomicity**—such as an order, a cart, an account, or a job.

### 7.1. One Order Spanning Multiple Related Keys

Example:

```text
prod:shop:order:{order42}:status
prod:shop:order:{order42}:total
prod:shop:order:{order42}:audit

prod:shop:order:{order43}:status
prod:shop:order:{order43}:total
```

The `order42` group shares a slot; the `order43` group can sit in another slot. Operations touching only a single order can run inside one Redis transaction.

### 7.2. A Tenant with Many Keys: Do Not Lump Everything Together

Risky example:

```text
prod:shop:{tenantA}:order:1
prod:shop:{tenantA}:order:2
prod:shop:{tenantA}:order:3
...
prod:shop:{tenantA}:order:1000000
```

All keys for Tenant A are forced into **one slot**, effectively **one primary** at a time. If a tenant is large, this creates a hot slot, hot shard, throughput ceiling, and skewed data distribution.

**Rule:** a hash tag should contain only **the unit requiring joint operations**, not necessarily the broadest organizational unit.

### 7.3. Partitioning by Order, Not by Entire Tenant

Example:

```text
prod:shop:{tenantA:order42}:status
prod:shop:{tenantA:order42}:total
prod:shop:{tenantA:order43}:status
prod:shop:{tenantA:order43}:total
```

Each order's related keys share a slot, while multiple orders for Tenant A are not all forced into the same slot. If business logic **requires** a transaction spanning two orders, revisit the data model because two orders with different tags can live in different slots.

### 7.4. Never Let Users Supply Unchecked Tags

Sanitize tag characters and ensure IDs cannot contain arbitrary `{`/`}`. A user-supplied ID with braces can alter how Redis extracts the hash tag.

Application key naming conventions address **correctness**, not security. You must still configure Redis ACLs and proper business authorization.

## 8. MULTI/EXEC in Cluster: Atomicity Scope

Redis transactions use `MULTI`, `EXEC`, and `DISCARD`. Commands are queued after `MULTI`; when `EXEC` runs, Redis executes them **consecutively without other clients interleaving**.

In standard Redis Cluster, this transaction must use keys belonging to **the same hash slot**.

### 8.1. Successful Same-Slot Example

```redis
MULTI
SET demo:cluster:{order42}:status "PAID"
INCRBY demo:cluster:{order42}:payments 1
EXEC
```

Result:

```text
MULTI  -> OK
SET    -> QUEUED
INCRBY -> QUEUED
EXEC   -> per-command results, executed consecutively
```

`demo:cluster:{order42}:status` and `demo:cluster:{order42}:payments` share a slot via tag `order42`. In a clean test environment, this is valid.

**Note:** if `payments` previously held a non-numeric string, `INCRBY` fails at execution time; Redis transactions **do not automatically roll back** earlier commands like relational databases.

### 8.2. Invalid Cross-Slot Transaction Example

```redis
MULTI
SET demo:cluster:{order42}:status "PAID"
SET demo:cluster:{order43}:status "PAID"
EXEC
```

In Redis Cluster, keys for two orders are not guaranteed to share a slot; if their slots differ, the transaction is rejected per Cluster rules. The exact error may appear when queuing the command or when the transaction is evaluated, depending on version and client.

**Never use this example in production**: test on demo keys, and after any queue error call `DISCARD` or let the client manage/close the transaction context cleanly.

### 8.3. MULTI/EXEC Does Not Roll Back Runtime Errors

Unlike many ACID databases, Redis performs no automatic rollback if a command inside `EXEC` errors at runtime. Logical example:

```redis
MULTI
SET demo:cluster:{order42}:status "PAID"
LPUSH demo:cluster:{order42}:status "wrong-type"
EXEC
```

`SET` turns the key into a String; the following `LPUSH` touches the same key expecting a List and reports `WRONGTYPE` in the transaction reply. The earlier `SET` **is not undone**. Validate data types/inputs before transacting and design error compensation for side effects.

### 8.4. Do Not Try to "Work Around" Rules with Multiple Separate MULTIs

If an application executes:

```text
Transaction A: write slot 1000 -> succeeds
Transaction B: write slot 7000 -> fails
```

there is no default Redis Cluster mechanism that automatically undoes Transaction A. Two separate transactions **do not equal one atomic cross-slot transaction**.

## 9. WATCH and Concurrency Within a Single Slot

`WATCH` provides check-and-set (CAS) **optimistic locking**: if a watched key is modified before `EXEC`, the transaction **aborts** instead of running queued commands.

In standard Redis Cluster, all watched keys and all keys used inside the transaction must belong to the same slot.

### 9.1. Reserving Stock Example

Suppose two keys share a tag:

```text
demo:cluster:{sku42}:available
demo:cluster:{sku42}:reserved
```

Seed data:

```redis
SET demo:cluster:{sku42}:available 5
SET demo:cluster:{sku42}:reserved 0
```

A client wants to reserve 2 units:

```redis
WATCH demo:cluster:{sku42}:available demo:cluster:{sku42}:reserved
GET demo:cluster:{sku42}:available
GET demo:cluster:{sku42}:reserved
MULTI
DECRBY demo:cluster:{sku42}:available 2
INCRBY demo:cluster:{sku42}:reserved 2
EXEC
```

This CLI snippet **is only business-safe if the application layer checked** that `available` was at least 2 and validly typed **before MULTI**. If insufficient, call `UNWATCH` and do not run the deduction commands.

If another client edits a watched key between `WATCH` and `EXEC`, `EXEC` returns **nil/null**: re-read and retry within a retry limit; never treat nil as "reservation succeeded."

### 9.2. WATCH Does Not Perform Business Validation Itself

`WATCH` only detects **modifications on keys**. It does not verify sufficient stock, account transfer permissions, or order confirmation status. Those checks belong in application/script logic paired with concurrency control.

### 9.3. WATCH and TTL

If a watched key is modified, deleted, or expired/evicted during the watch window, modern Redis versions can abort `EXEC`. Historical details differed in Redis **prior to 6.0.9**; avoid relying on legacy behavior when testing.

Keys sharing a tag still have **independent per-key TTLs**. Hash tags determine slot placement only; they do not synchronize expirations or lifecycles.

## 10. Lua Scripts and Redis Functions: Slot Limits

Lua allows reading/writing multiple keys in a single `EVAL` call and runs atomically with respect to **command interleaving**. However, in standard Redis Cluster, scripts must obey:

1. **All key names accessed by the script must be explicitly declared** in `KEYS[]` when invoking the script.
2. Keys accessed by the script must share the same hash slot.
3. Never construct new key names inside the script from data, `ARGV`, or values read from Redis and access them arbitrarily.
4. Non-key arguments must go in `ARGV[]`.

### 10.1. Atomic Reservation Script Within the Same Slot

Lua example:

```lua
-- KEYS[1] = available inventory
-- KEYS[2] = reserved inventory
-- ARGV[1] = quantity (integer > 0), validated by the application

local qty = tonumber(ARGV[1])
if not qty or qty <= 0 or qty % 1 ~= 0 then
    return redis.error_reply("invalid quantity")
end

local available = tonumber(redis.call("GET", KEYS[1]) or "0")
if not available then
    return redis.error_reply("invalid available stock")
end

if available < qty then
    return 0
end

redis.call("DECRBY", KEYS[1], qty)
redis.call("INCRBY", KEYS[2], qty)
return 1
```

In a lab environment, the invocation syntax can be:

```redis
EVAL "local q=tonumber(ARGV[1]); if not q or q<=0 or q%1~=0 then return redis.error_reply('invalid qty') end; local a=tonumber(redis.call('GET',KEYS[1]) or '0'); if not a then return redis.error_reply('bad stock') end; if a<q then return 0 end; redis.call('DECRBY',KEYS[1],q); redis.call('INCRBY',KEYS[2],q); return 1" 2 demo:cluster:{sku42}:available demo:cluster:{sku42}:reserved 2
```

Both keys share tag `sku42`, meeting Cluster requirements. The script returns `1` when reserved and `0` when out of stock; the application must still handle errors such as wrong key type on `reserved`.

**Important:** Redis scripts execute without interleaving from other commands, yet **have no automatic rollback** if a script writes one key and hits a runtime error on the next key. For stronger data guarantees, validate fail-prone conditions before any writes and maintain explicit key types/states.

### 10.2. Anti-Pattern: Passing a Key in ARGV

```redis
EVAL "return redis.call('GET', ARGV[1])" 0 demo:cluster:{sku42}:available
```

In Redis Cluster, passing a key as a regular `ARGV` parameter and letting the script access it breaks key-declaration rules; never use this pattern in production.

Correct syntax:

```redis
EVAL "return redis.call('GET', KEYS[1])" 1 demo:cluster:{sku42}:available
```

Never try using `EVAL` or Redis Functions to "bypass" multi-slot limits. Functions must also obey Cluster key-access rules.

### 10.3. Long Flows or External Side Effects

A slow script ties up server processing time and raises latency. Scripts also cannot undo emails sent, payments processed, or external databases updated. Redis atomicity does not equal cross-system business atomicity.

## 11. RENAME, COPY, LMOVE, and Data-Movement Operations

Two-key commands are also subject to slot restrictions.

Valid example:

```redis
SET demo:cluster:{order42}:draft "CREATED"
RENAME demo:cluster:{order42}:draft demo:cluster:{order42}:status
GET demo:cluster:{order42}:status
```

Source and destination share a slot via tag `order42`. Conversely:

```redis
RENAME demo:cluster:{order42}:status demo:cluster:{order43}:status
```

typically fails with `CROSSSLOT` because the two tags map to different slots.

### 11.1. Do Not Treat GET + SET + DEL as an Atomic RENAME

A homemade workaround:

```text
GET oldKey
SET newKey value
DEL oldKey
```

can move data **step-by-step**, yet:

- Other clients can read intermediate states.
- The client can disconnect after `SET` before `DEL`.
- TTL, data types, and metadata are not automatically preserved if you only copy a string value.
- Duplicate and conflict handling must be explicitly defined.

Hence, when moving data across slots, design a **migration/saga** with acceptable consistency rather than assuming three commands equal `RENAME`.

### 11.2. Collection Commands Also Require Careful Key Layout

Example transferring work between two Lists:

```redis
LPUSH demo:cluster:{queue42}:waiting jobA jobB
LMOVE demo:cluster:{queue42}:waiting demo:cluster:{queue42}:processing RIGHT LEFT
```

Both Lists here share a slot. Changing the destination to a key with a different tag makes `LMOVE` invalid in standard Redis Cluster. That is why reliable queue designs with multiple Lists should **tag by queue** rather than by arbitrary worker.

## 12. How Do MOVED, ASK, and TRYAGAIN Differ from CROSSSLOT?

In Cluster operations, these errors have distinct meanings:

| Message | Meaning | Typical Response |
| --- | --- | --- |
| `CROSSSLOT` | One command touches keys in **different slots** | Redesign keys/hash tags or split operation; do not retry unchanged |
| `MOVED slot host:port` | Slot belongs to **another node** than the one contacted | Cluster-aware client updates slot map and re-routes |
| `ASK slot host:port` | Slot is **currently migrating**; operation must temporarily route to target node | Cluster-aware client performs temporary redirect with `ASKING`, without updating permanent ownership |
| `TRYAGAIN` | Operation cannot temporarily complete, e.g., multi-key during slot migration | Bounded retry with backoff after confirming safety |
| `CLUSTERDOWN` | Cluster cannot serve requests due to cluster health | Check cluster health, slot coverage, failover |

### 12.1. MOVED Is Not CROSSSLOT

Suppose:

```text
Client sends GET cart:{42}:status to Primary A
The key's slot now belongs to Primary B
Primary A replies MOVED slot B
```

This is **one valid key** sent to the wrong node; the client redirects to the slot owner.

By contrast, if `MGET k1 k2` spans two different slots, **no single redirect node** can turn that same command into a single-slot transaction.

### 12.2. ASK During Resharding

While a slot is migrating between nodes, Redis may return `ASK` pointing to the destination node. Unlike `MOVED`, `ASK` **does not mean slot ownership has permanently switched**; the client must issue a temporary redirect and send `ASKING` per protocol rules.

Never catch all errors and replace them with infinite retries. A cluster-aware client that handles redirects with retry caps is far more reliable than ad-hoc node-address parsing in application code.

### 12.3. TRYAGAIN Even When All Keys Share a Slot

An easily overlooked detail: even when two keys share a tag, during **resharding** one key may already reside on the destination node while the other remains on the source node. Multi-key commands can temporarily return `TRYAGAIN` until the slot migration finishes.

This **does not invalidate** the same-slot requirement; it shows same-slot is necessary for multi-key operations, yet not an absolute guarantee of uninterrupted availability mid-migration.

## 13. Retries and Correctness When Network Errors Occur

Commands like `INCRBY` or `ZINCRBY` are **non-idempotent** if sent repeatedly. Example:

```text
Client sends INCRBY key 1
Redis adds 1 successfully
Reply is lost on the network
Client retries the same command
Redis adds 1 a second time
```

From a timeout alone, the application **cannot tell** whether the first command ran.

### 13.1. Classify Errors Before Retrying

- **CROSSSLOT:** broken key model in one command; retrying unchanged keeps failing.
- **MOVED/ASK:** retry after proper routing via a cluster-aware client.
- **TRYAGAIN:** may be transient; bounded retry with backoff and monitoring.
- **Timeout/connection reset:** execution state uncertain; requires **idempotency** before resending side-effecting commands.
- **WRONGTYPE/validation error:** fix data or logic; never retry unconditionally.

### 13.2. Designing Business Idempotency

In an order system, use a unique `requestId`/`eventId` to track processed operations. If multiple keys in one slot must update together, a script can check an idempotency marker and update data in **one operation** (the marker must share the tag). Still design TTLs, check ordering, and consequences of script runtime errors.

If the workflow has side effects in a database or payment service, Redis does not provide a cross-system distributed transaction. Consider transactional outbox, Saga, or other suitable consistency patterns.

## 14. When Keys Live in Multiple Slots: Three Design Approaches

### 14.1. Approach A — Group Keys That Truly Need a Transaction into One Slot

Use hash tags:

```text
prod:shop:{order42}:status
prod:shop:{order42}:total
prod:shop:{order42}:retryCount
```

Works well when a business operation acts mainly on **one order**, not all orders system-wide.

Pros: enables `MGET`, `MSET`, `WATCH`/`MULTI`, and multi-key scripts within that slot. Cons: overly large groups become hot slots.

### 14.2. Approach B — Store Attributes Needing Atomicity in a Single Key

For example, using a Hash:

```redis
HSET prod:shop:order42 status "CREATED" amountVnd "250000" retryCount "0"
HINCRBY prod:shop:order42 retryCount 1
HMGET prod:shop:order42 status amountVnd retryCount
```

This operates on **one Redis key**. For complex state transitions, you still need race-condition controls or scripts on that key, while avoiding multi-key limits.

Pros: simple slot and namespace layout. Cons: all fields share one TTL and lifecycle; structure may not fit if data grows huge or requires independent storage.

### 14.3. Approach C — Split into Multiple Operations and Accept Eventual Consistency

Example reading states of two users in different slots:

```text
GET user:{42}:profile    -> slot X
GET user:{43}:profile    -> slot Y
Java application aggregates both results
```

Reasonable for dashboards or aggregate read APIs, **if reading values from two slightly different instants is acceptable**.

If multi-slot writes require strong business guarantees:

- Design an **orchestrator/Saga** with intermediate states.
- Use event logs/outboxes to synchronize steps.
- Define retries, idempotency, *compensating* steps, and failure recovery.
- Never advertise this as an atomic cross-slot Redis transaction.

### 14.4. Client-Side Cross-Slot Reads Are Not a Cluster-Wide Snapshot

A client can group keys by slot and dispatch multiple `GET`s, per-slot `MGET`s, or pipelines. This cuts round trips, yet:

```text
T1: GET keyA (slot A) -> valueA_old
T2: writer updates keyA and keyB
T3: GET keyB (slot B) -> valueB_new
```

The application can observe a mix of **old and new values**. If a consistent business snapshot is required, use versioning/timestamps or another data store with suitable guarantees.

## 15. Java and Jedis Cluster: Tag-Based Key Generation

Jedis offers cluster-aware APIs. In recent Jedis lines, Redis recommends `RedisClusterClient`; older Jedis projects may use `JedisCluster`. The example below illustrates Jedis with `RedisClusterClient` and should run only on a **test Redis Cluster**.

### 15.1. Deterministic Hash-Tag Key Builder

```java
public final class OrderRedisKeys {
    private OrderRedisKeys() {}

    private static String tag(String orderId) {
        if (orderId == null || !orderId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        return "{order:" + orderId + "}";
    }

    public static String status(String orderId) {
        return "prod:shop:" + tag(orderId) + ":status";
    }

    public static String total(String orderId) {
        return "prod:shop:" + tag(orderId) + ":total";
    }

    public static String retries(String orderId) {
        return "prod:shop:" + tag(orderId) + ":retries";
    }
}
```

With `orderId = "42"`, all three keys contain `{order:42}`. Regex validation prevents arbitrary braces from entering the tag and keeps naming consistent across services.

### 15.2. Reading Same-Slot Multi-Keys with Jedis

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.RedisClusterClient;

public class OrderClusterReadDemo {
    public static void main(String[] args) {
        Set<HostAndPort> seeds = new HashSet<>();
        seeds.add(new HostAndPort("127.0.0.1", 7000));
        seeds.add(new HostAndPort("127.0.0.1", 7001));

        String status = OrderRedisKeys.status("42");
        String total = OrderRedisKeys.total("42");

        try (RedisClusterClient redis = RedisClusterClient.create(seeds)) {
            redis.set(status, "CREATED");
            redis.set(total, "250000");

            // Both keys share a hash tag, so they map to the same slot.
            List<String> values = redis.mget(status, total);
            System.out.println(values); // [CREATED, 250000]
        }
    }
}
```

This example assumes a Redis Cluster running on the demo endpoints and a Jedis version providing `RedisClusterClient.create(Set<HostAndPort>)` and `mget`. Verify exact dependency APIs and TLS/security settings before deployment.

**Do not call** `redis.mget(OrderRedisKeys.status("42"), OrderRedisKeys.status("43"))` expecting a single atomic server command: different IDs yield different tags, so slots are not guaranteed to match.

### 15.3. Java Must Respect Transaction Boundaries

Not every Jedis version exposes the same transaction API against Cluster. Even when a client provides `multi`, the application must ensure:

- Keys WATCHed/read/written in the transaction share the same slot.
- Commands inside the transaction run on **a single valid connection context** of the node serving that slot.
- Redirects/resharding are handled cleanly; never switch connections mid-transaction.
- `EXEC` aborts, runtime errors, timeouts, and uncertain retries are properly handled.

**Never use** a standalone `Jedis` connected to an arbitrary node to fake a cluster transaction across nodes. Choose a cluster-aware driver and a transaction API explicitly supported by your version.

### 15.4. Do Not Check Slots by Hand-Slicing Key Strings

Hash tags follow specific parsing rules; never compare two keys by taking a substring from the last `{`. Unusual keys like `foo{}{bar}` would make naive string slicing diverge from Redis.

Verify using `CLUSTER KEYSLOT` in integration tests or the client's official hash-slot utility.

## 16. Standalone Java Example: Computing Slots via CRC16 XMODEM

To understand the mechanics and unit-test key builders offline without a server, you can write a minimal Java helper. This illustrates **extracting the valid hash tag bytes, or the full key name otherwise**, then computing CRC16 XMODEM.

```java
import java.nio.charset.StandardCharsets;

public final class RedisClusterSlot {
    private RedisClusterSlot() {}

    public static int slot(String key) {
        if (key == null) {
            throw new IllegalArgumentException("key is null");
        }
        int left = key.indexOf('{');
        String toHash = key;
        if (left >= 0) {
            int right = key.indexOf('}', left + 1);
            if (right > left + 1) {
                toHash = key.substring(left + 1, right);
            }
        }

        byte[] bytes = toHash.getBytes(StandardCharsets.UTF_8);
        int crc = 0x0000;
        for (byte b : bytes) {
            crc ^= (b & 0xff) << 8;
            for (int bit = 0; bit < 8; bit++) {
                if ((crc & 0x8000) != 0) {
                    crc = ((crc << 1) ^ 0x1021) & 0xffff;
                } else {
                    crc = (crc << 1) & 0xffff;
                }
            }
        }
        return crc & 0x3fff;  // 16384 slots = 2^14
    }

    public static void main(String[] args) {
        String a = "shop:{order42}:status";
        String b = "shop:{order42}:total";
        String c = "shop:{order43}:status";

        System.out.println("slot A=" + slot(a));
        System.out.println("slot B=" + slot(b));
        System.out.println("slot C=" + slot(c));
        System.out.println(slot(a) == slot(b)); // true
    }
}
```

**Helper limitations:** this snippet uses Java `String` and UTF-8 for key names. Redis keys are actually **byte sequences**, and clients may send binary keys; if your application uses binary keys, compute CRC16 directly on the exact bytes sent. Do not replace a Redis library's maintained hash-slot function with custom code in production without a clear reason.

## 17. Resharding and Availability of Multi-Key Operations

Suppose slot 5000 is being migrated from Primary A to Primary B:

```text
Before reshard:
  Primary A -> slot 5000 -> key1, key2

During reshard:
  Primary A -> slot 5000 -> key2
  Primary B -> slot 5000 -> key1

After reshard:
  Primary B -> slot 5000 -> key1, key2
```

**The slot of key1 and key2 does not change**: both remain in slot 5000. Yet mid-migration, an operation referencing both keys cannot execute on a single node, so Redis returns `TRYAGAIN`.

### 17.1. Impact on Applications

- Single-key commands can usually be redirected with `MOVED` or `ASK`.
- Same-slot multi-key commands may temporarily return `TRYAGAIN` during migration.
- Clients must bound retries, refresh the slot map, and report errors if retries fail.
- Request throughput and latency may fluctuate while cluster topology changes.

### 17.2. Do Not Turn TRYAGAIN into Infinite Retries

If a client repeatedly receives `TRYAGAIN`:

1. Check whether a cluster reshard is in progress.
2. Verify the cluster-aware client refreshes slot maps and handles redirects properly.
3. Apply retries with backoff and a cap on attempts.
4. Monitor stuck slot migrations and cluster health.
5. Retry **non-idempotent** operations only once verified safe.

## 18. Performance, Hot Slots, and Data Balancing

Hash tags are not architecturally free. Forcing every "related" key into one slot makes transactions easy to write while destroying horizontal distribution.

### 18.1. Hot Slots from Overly Broad Tags

```text
prod:shop:{all-orders}:order:1
prod:shop:{all-orders}:order:2
...
prod:shop:{all-orders}:order:1000000
```

Every key using `all-orders` as its hash tag maps to **a single slot**. You cannot spread one slot across multiple primaries to scale per-key throughput merely by adding nodes.

### 18.2. Partitioning by Entity or Bucket

Examples:

```text
prod:shop:{order:42}:status
prod:shop:{order:42}:items
prod:shop:{order:43}:status
prod:shop:{order:43}:items

prod:shop:{queue:2026w48:part00}:pending
prod:shop:{queue:2026w48:part00}:processing
prod:shop:{queue:2026w48:part01}:pending
prod:shop:{queue:2026w48:part01}:processing
```

In the queue example, each partition keeps its `pending`/`processing` pair in the same slot to allow `LMOVE`, while different partitions distribute across nodes.

In return, the application must manage partition selection, recovery, and metric aggregation. There is no single universal answer; slot boundaries must serve both **atomicity requirements and real traffic distribution**.

### 18.3. Pipelining Is Not a Transaction

Pipelining sends commands faster by reducing network round trips. With cluster-aware pipelining, the client can route independent commands across multiple nodes. However:

```text
SET keyA valueA
SET keyB valueB
```

sent in the same pipeline **does not** guarantee both run simultaneously or roll back together. Command A can succeed while Command B fails.

Therefore, in Java, **never use pipelining in place of MULTI/EXEC** to claim cross-slot atomicity.

## 19. Redis CLI Practice: Hash Slots and Multi-Key Operations

The exercises below use the prefix `demo:cluster:` and should run on a **test Redis Cluster**. On standalone Redis without cluster mode enabled, `CLUSTER KEYSLOT` and `CROSSSLOT` scenarios lack the same verification environment.

### Exercise 1 — Inspecting the 16,384 Slots

```redis
CLUSTER KEYSLOT user:1
CLUSTER KEYSLOT user:2
```

**Expected:** each command returns a number between 0 and 16383. Under Redis hashing rules, these two keys land in different slots. Note both numbers and explain why sharing prefix `user:` does not put them in the same slot.

### Exercise 2 — Creating a Shared Hash Tag

```redis
CLUSTER KEYSLOT demo:cluster:{u42}:name
CLUSTER KEYSLOT demo:cluster:{u42}:city
CLUSTER KEYSLOT demo:cluster:{u42}:cart
```

**Expected:** all three commands return the exact same slot number because of the shared hash tag.

### Exercise 3 — Valid MSET and MGET

```redis
MSET demo:cluster:{u42}:name "An" demo:cluster:{u42}:city "Da Nang"
MGET demo:cluster:{u42}:name demo:cluster:{u42}:city
```

**Expected:** `MSET` returns `OK`; `MGET` returns the name and city in requested key order.

### Exercise 4 — MGET Across Two Slots

```redis
SET user:1 "one"
SET user:2 "two"
MGET user:1 user:2
```

**Expected:** in Redis Cluster OSS, `MGET` across two different slots returns `CROSSSLOT`, even though the two individual `SET` commands succeed via proper routing.

### Exercise 5 — One Hash with Multiple Fields

```redis
HSET demo:cluster:order42 status "CREATED" amountVnd "250000"
HMGET demo:cluster:order42 status amountVnd
```

**Expected:** `HMGET` succeeds because it accesses a single Redis key; multiple fields are not multiple keys.

### Exercise 6 — Same-Slot Transaction

```redis
MULTI
SET demo:cluster:{order42}:status "PAID"
INCRBY demo:cluster:{order42}:payments 1
EXEC
```

**Expected:** both commands queue and then run consecutively. Running again increments `payments` by another 1; transactions **are not automatically idempotent**.

### Exercise 7 — WATCH on a Group of Keys

```redis
SET demo:cluster:{sku42}:available 5
SET demo:cluster:{sku42}:reserved 0
WATCH demo:cluster:{sku42}:available demo:cluster:{sku42}:reserved
GET demo:cluster:{sku42}:available
MULTI
DECRBY demo:cluster:{sku42}:available 2
INCRBY demo:cluster:{sku42}:reserved 2
EXEC
```

**Expected:** if no other client modified the keys, the transaction succeeds. To observe an abort, use a second terminal to modify `available` after `WATCH` and before `EXEC`; `EXEC` will return nil/null and queued commands will not run.

### Exercise 8 — RENAME Within the Same Slot

```redis
SET demo:cluster:{order42}:draft "CREATED"
RENAME demo:cluster:{order42}:draft demo:cluster:{order42}:status
GET demo:cluster:{order42}:status
```

**Expected:** `RENAME` succeeds. Contrast with `RENAME` between `{order42}` and `{order43}` after confirming they sit in different slots; never alter production data.

### Exercise 9 — Same-Slot Lua

```redis
SET demo:cluster:{sku42}:available 5
SET demo:cluster:{sku42}:reserved 0
EVAL "local n=tonumber(ARGV[1]); local a=tonumber(redis.call('GET',KEYS[1])); if a<n then return 0 end; redis.call('DECRBY',KEYS[1],n); redis.call('INCRBY',KEYS[2],n); return 1" 2 demo:cluster:{sku42}:available demo:cluster:{sku42}:reserved 2
MGET demo:cluster:{sku42}:available demo:cluster:{sku42}:reserved
```

**Expected:** the script returns `1` with valid test data; the two values afterward are `3` and `2` respectively. This illustrative script runs **after seeding properly typed data** and only on demo keys.

### Exercise 10 — Atomicity vs. Batching

Suppose `user:1` and `user:2` reside in different slots. Run two separate `SET` commands and explain:

- Why can they succeed even though `MSET` across both keys is rejected?
- If the application crashes after the first command, what state can be observed?
- Why can't pipelining provide rollback between the two slots?

### Exercise 11 — A Pair of Lists for a Queue

```redis
DEL demo:cluster:{queue42}:waiting demo:cluster:{queue42}:processing
LPUSH demo:cluster:{queue42}:waiting jobA jobB
LMOVE demo:cluster:{queue42}:waiting demo:cluster:{queue42}:processing RIGHT LEFT
LRANGE demo:cluster:{queue42}:processing 0 -1
```

**Expected:** `LMOVE` moves one element from source List to destination List within the same slot, avoiding separate `RPOP` and `LPUSH` commands.

## 20. Design Case: Orders, Inventory, and Wallets

A single order may touch:

```text
order:{order42}:status
stock:{sku42}:available
wallet:{user42}:balance
```

These three groups have **different cardinalities/scopes**: one order, one SKU, and one user. There is no "magic" hash tag that both evenly distributes millions of orders, SKUs, and users while placing every combination of three keys into the same slot for every order.

### 20.1. Option A — Put Everything Under One Order's Tag

Pros: an order's own status keys can update in the same slot. Cons: SKU stock and user wallets are shared across **many orders**. You cannot duplicate authoritative data across order tags and expect global balances to stay consistent automatically.

### 20.2. Option B — Use Each Domain's Own Transaction Boundary

- Inventory service owns SKU quantities and adjusts them atomically **within the SKU's slot**.
- Wallet/payment service owns balances/accounts and transacts atomically **within the user's slot**.
- Order service manages order status **within the order's slot**.
- An orchestrator coordinates via Saga/outbox, idempotent retries, compensation, and intermediate states.

This avoids forcing Redis Cluster into a distributed transactional database role it was not designed for.

### 20.3. When True Cross-Entity Transactions Are Required

If business requirements demand **strong atomicity across multiple accounts or financial records**, evaluate a database management system with guaranteed transaction support or change the partitioning model. Redis Cluster can still serve as cache, index, queue, or local counter, yet does not solve cross-slot distributed transactions itself.

## 21. Common Mistakes Table

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming same prefix means same slot | Unexpected `CROSSSLOT` | Use `CLUSTER KEYSLOT` or hash tags |
| Assuming same node allows multi-key commands | Still fails with `CROSSSLOT` | Requirement is **same slot** |
| Putting all tenant keys under one tag | Hot slot, skewed data distribution | Scope tags to small transaction units |
| Calling `MGET` across slots expecting client magic | Errors or non-atomic results if client splits | Distinguish server commands from client scatter/gather |
| Treating `HMGET` like a multi-key command | Misjudges limits | `HMGET` reads multiple fields of **one key** |
| Running `MULTI/EXEC` across different slots | Transaction rejected | Colocate slots or orchestrate with compensation |
| Thinking `EXEC` rolls back runtime command errors | Partial data updates | Pre-validate and design recovery |
| Using `WATCH` without checking business conditions | Still oversells negative stock if buggy | Read/validate, check nil EXEC, bounded retries |
| Lua generating key names from `ARGV` | Violates Cluster key-access rules | Pass keys via `KEYS[]`, same slot |
| Treating scripts as cross-DB transactions | External side effects never roll back with Redis | Saga/outbox or dedicated transactional DB |
| Confusing `MOVED` with `CROSSSLOT` | Wrong retry/design action | MOVED is routing; CROSSSLOT is command scope |
| Assuming hash tags prevent TRYAGAIN | Failures during resharding | Handle bounded retries and monitor migrations |
| Blindly retrying `INCRBY` on timeout | Potential double increments | Idempotency, request IDs, and state checks |
| Treating pipelining as a transaction | Cross-slot commands succeed/fail independently | Use same-slot transactions or orchestration |
| Assuming shared hash tags share TTLs | Keys expire at different times | Manage TTL per key |
| Allowing arbitrary braces in key names | Unexpected tag extraction | Standardize builders and integration-test slots |

## 22. Self-Assessment Questions

1. How many hash slots does Redis Cluster have, and which algorithm computes slots?
2. Can two keys on the same primary but in different slots be read together in `MGET` on Redis Cluster OSS?
3. Why are `user:42:name` and `user:42:cart` not guaranteed to share a slot, whereas `user:{42}:name` and `user:{42}:cart` are?
4. For key name `foo{}{bar}`, does Redis hash `bar` or the entire key name?
5. Is `HMGET key f1 f2` a multi-key Redis command?
6. How do `CROSSSLOT`, `MOVED`, `ASK`, and `TRYAGAIN` differ?
7. Why doesn't `MULTI/EXEC` create an atomic transaction across slots?
8. Why can a Redis transaction leave partial updates when a command fails at runtime?
9. What race condition does `WATCH` help solve, and which business checks does it not perform?
10. In Redis Cluster, why must script key names be passed via `KEYS[]`?
11. Why can two keys in the same slot still temporarily return `TRYAGAIN` during resharding?
12. Why can forcing every key of a tenant into `{tenant}` undermine scaling benefits?
13. Does a cluster-aware pipeline spanning two nodes guarantee a snapshot or rollback?
14. If `INCRBY` times out after Redis already executed it, what happens if the client retries directly?
15. When should you use a Saga/outbox instead of trying to force a Redis transaction?

## 23. Redis Cluster Deployment Checklist

1. **Identify deployment:** standard Redis Cluster OSS or a product with special multi-key exceptions?
2. **Design data boundaries:** identify key groups needing atomicity; never lump an entire tenant or system together.
3. **Use hash tags intentionally:** simple template, non-empty tags, sanitized brace characters.
4. **Verify slots:** unit/integration tests using `CLUSTER KEYSLOT` or the client's hash-slot utility.
5. **Audit every key in multi-key commands:** sources, targets, auxiliary keys, `STORE` outputs, Stream keys.
6. **Audit WATCH/MULTI/EXEC:** same slot, same connection context, handling aborts and runtime errors.
7. **Audit scripts/functions:** declare keys explicitly; never construct keys from ARGV or external data.
8. **Never confuse same node with same slot:** constraints are governed by slot number.
9. **Use a cluster-aware client:** handle `MOVED`, `ASK`, slot maps, and resharding.
10. **Classify retries:** `CROSSSLOT` is a design bug, `TRYAGAIN` may be transient, timeouts require idempotency.
11. **Do not use pipelines as transactions:** cross-node batches lack rollback guarantees.
12. **Monitor hot slots:** overly broad tags, hot shards, latency, and memory skew.
13. **Manage TTL/persistence:** tags do not share TTLs; replicas/failover do not replace distributed transactions.
14. **Build multi-client tests:** WATCH conflicts, disconnects, mid-flow errors, simulated resharding.
15. **Plan cross-slot data workflows:** authoritative sources of truth, idempotency, compensation, and business observability.

## 24. References

- Redis — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): 16,384 slots, CRC16 XMODEM, hash tags, MOVED, and resharding.
- Redis — [Scale with Redis Cluster](https://redis.io/docs/latest/management/scaling/): Cluster architecture and multi-key limits.
- Redis — [CROSSSLOT error](https://redis.io/docs/latest/develop/reference/errors/common/crossslot/): causes and same-slot solutions.
- Redis — [CLUSTER KEYSLOT](https://redis.io/docs/latest/commands/cluster-keyslot/): inspecting a key's actual slot.
- Redis — [Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/): MULTI, EXEC, WATCH, no automatic rollback on runtime errors.
- Redis — [Scripting with Lua](https://redis.io/docs/latest/develop/interact/programmability/eval-intro/): passing key names via KEYS and script limits.
- Redis — [Jedis: Connect to the server](https://redis.io/docs/latest/develop/clients/jedis/connect/): RedisClusterClient and routing in Java.
- Redis — [MOVED](https://redis.io/docs/latest/develop/reference/errors/common/moved/), [ASK](https://redis.io/docs/latest/develop/reference/errors/common/ask/), [TRYAGAIN](https://redis.io/docs/latest/develop/reference/errors/common/tryagain/): distinguishing Cluster errors.

**Conclusion:** Multi-key limits in Redis Cluster are governed by **hash slots**, not merely by node address or key prefix. Hash tags allow grouping keys that must be operated on together, yet must be scoped to **small-enough transaction boundaries** to prevent hot slots. `MULTI/EXEC`, `WATCH`, and Lua only provide atomicity within the key/slot scope supported by Cluster; when requirements span multiple slots or external systems, design orchestration, idempotency, and compensation policies. Understanding and testing these principles lets Java applications leverage Redis Cluster without inadvertently trading away data correctness.
