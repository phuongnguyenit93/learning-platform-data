# Multi-Key Command, Transaction, and Script Constraints in Redis Cluster

Redis Cluster distributes data across multiple **primaries** instead of placing the entire keyspace on one Redis server. This supports capacity and throughput scaling while imposing an important boundary: **a command, transaction, or Lua script accessing multiple Redis keys is normally only allowed to operate on keys belonging to the same hash slot**. Ignoring that boundary causes applications that ran smoothly on standalone Redis to fail with `CROSSSLOT` immediately upon moving to Cluster.

For example, a Java inventory system manages two keys: remaining quantity and a per-request reservation marker. On standalone Redis, a Lua script easily checks stock, decrements it, and writes the reservation. On Cluster, if those two keys sit in different slots, Redis cannot simply "run the script on any node" and guarantee the whole logic stays atomic. The fix is not retrying on another node until it succeeds, but **designing data boundaries, key names, transactions, and access controls properly from the start**.

This lesson belongs to the **Redis Cluster** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`, where learners study Redis as a key–value system with Strings, Hashes, Sets, Sorted Sets, and Streams while practicing TTLs, transactions, replication, clustering, Java clients, and performance diagnostics.

**Learning objectives:**

1. Understand `16,384` hash slots, slot-owning primaries, the hash tag algorithm, and `CROSSSLOT`.
2. Classify single-key commands, multi-key commands, and commands taking arguments that are not Redis keys.
3. Design key names so `MGET`, `MSET`, `DEL`, `RENAME`, `BITOP`, and similar operations share a slot when genuinely needed.
4. Execute `MULTI`/`EXEC`/`WATCH` properly on **one node and the same connection**, understanding error limits and optimistic concurrency.
5. Call `EVAL`/`EVALSHA`/`FCALL` with accurate `numkeys`, declaring every key via `KEYS`/`keys` without dynamically building key names inside scripts.
6. Explain `MOVED`, `ASK`, and `TRYAGAIN` during topology changes or resharding and the Java client's responsibilities.
7. Design alternatives for multi-slot business workflows: sensible aggregate grouping, multi-step flows, outbox/inbox, sagas, idempotency, or authoritative transactional stores.

## 1. Along Which Boundary Does Redis Cluster Partition Data?

Redis Cluster splits the keyspace into **16,384 hash slots** numbered `0` through `16383`. Each slot is owned by one primary at a given time; that primary's replicas receive changes via replication.

```mermaid
flowchart TD
    K["Redis key"] --> H["CRC16 / hash tag -> hash slot 0..16383"]
    H --> R{"Current slot allocation table"}
    R --> A["Primary A: a set of slots"]
    R --> B["Primary B: a set of slots"]
    R --> C["Primary C: a set of slots"]
    A --> RA["Replica A"]
    B --> RB["Replica B"]
    C --> RC["Replica C"]
```

Conceptually, a slot is computed as:

```text
slot(key) = CRC16(key-or-selected-hash-tag) mod 16384
```

Redis does not pick a primary simply from prefixes like `user:` or `order:`. Without a hash tag, **the entire key string** participates in hashing. With a valid hash tag, Redis uses the substring inside curly braces to compute the slot.

### 1.1. Slot Differs from Node: Do Not Confuse the Two

Two keys in **two different slots** sometimes still reside on the **same primary**. Nevertheless, many multi-key commands require the **same slot**, not merely "being on the same machine."

| Concept | Meaning | Impact |
| --- | --- | --- |
| **Key** | Identifier for String/Hash/Set/... | Unit the application operates on |
| **Hash slot** | Logical partition among 16,384 slots | Consistency boundary for many Cluster commands |
| **Primary** | Node owning a set of slots | Write execution point for those slots |
| **Replica** | Node replicating a primary | Availability protection; has replication lag |
| **Hash tag** | Substring inside valid `{...}` | Allows intentionally co-locating keys in one slot |

**Never infer:** because two keys currently sit on the same primary, cross-slot transactions are allowed. On the next resharding, one of those two slots may move to another primary.

## 2. Distinguishing Single-Key from Multi-Key Commands

A command like `GET k` or `HSET k field value` accesses one Redis key; a Cluster-aware client computes its slot and routes to the right node.

```redis
GET catalog:product:42
HSET user:42:profile displayName An
INCR rate-limit:user42
```

These three keys can sit in three different slots; each independent command routes separately.

Conversely, `MGET a b` requires **one Redis command** reading two keys:

```redis
MGET cart:42:items cart:42:coupon
```

If the two keys land in two different slots, Redis Cluster cannot process that command as a standard multi-key operation and typically returns:

```text
CROSSSLOT Keys in request don't hash to the same slot
```

**Cluster-aware clients do not remove atomicity/semantic requirements of multi-key commands.** A library may offer helpers splitting certain operations, yet doing so alters atomicity, round trips, and result handling. Never equate a client helper with an atomic cross-slot Redis command.

### 2.1. A Request with Many Arguments Is Not Necessarily Multi-Key

Examples:

```redis
HSET user:{tenant42}:profile name An locale vi
ZADD ranking:{season26} 100 user42 80 user43
XADD events:{tenant42} * type CREATED id 42
```

They take multiple arguments, yet **each command accesses only one Redis key**. `name` is a Hash field, `user42` is a Sorted Set member, `type` is a Stream field; these components are not separate keys needing the same hash slot.

Do not classify commands by token count; understand the **key specifications** of each Redis command.

## 3. Hash Tags: Controlling Multiple Keys in the Same Slot

Redis Cluster supports the hash tag rule: if a key name contains a valid brace pair with **non-empty content**, Redis uses the inner substring as the hash input.

Example:

```text
cart:{tenant42:user17}:items
cart:{tenant42:user17}:coupon
cart:{tenant42:user17}:total
```

These keys share hash tag `tenant42:user17`, so they share a hash slot. This allows a multi-key operation to process all data of **one shopping cart**, within Cluster limits.

### 3.1. Verifying with CLUSTER KEYSLOT

On an accessible test Redis Cluster:

```bash
redis-cli -p 7000 CLUSTER KEYSLOT 'cart:{tenant42:user17}:items'
redis-cli -p 7000 CLUSTER KEYSLOT 'cart:{tenant42:user17}:coupon'
redis-cli -p 7000 CLUSTER KEYSLOT 'cart:{tenant42:user18}:items'
```

The first two lines must return **the same slot number**; the user18 key has a different tag and should not be assumed to share a slot. You do not need to memorize CRC16 to program: run `CLUSTER KEYSLOT` and test real key names.

### 3.2. Naming Patterns That Commonly Mislead

| Key A | Key B | Guaranteed same slot? | Reason |
| --- | --- | --- | --- |
| `order:{42}:state` | `order:{42}:history` | **Yes** | Shared tag `42` |
| `order:42:state` | `order:42:history` | **No** | No tag; full name hashed |
| `order:{42}:state` | `order:{43}:state` | **No** | Different tags |
| `order:{tenant42:42}:state` | `order:{tenant42:42}:items` | **Yes** | Tagged by tenant + aggregate |
| `order:{}:state` | `order:{}:items` | **No guarantee from empty tag** | `{}` pair is not a useful hash tag |
| `cart:{42}:x` | `stock:{42}:y` | **Yes** | Shared tag despite different namespaces |

**Syntax note:** Redis parses hash tags based on valid brace positions per its slot algorithm. Never invent nested brace strings or empty tags by intuition; keep naming conventions simple and test with `CLUSTER KEYSLOT`.

### 3.3. Hash Tags Are an Architectural Decision

Hash tags do more than dodge `CROSSSLOT`. They determine which key groups **move together** during slot migration and can create **hotspots** when traffic is skewed.

A single tag `{all-customers}` for every order can inadvertently funnel the entire write load onto **one slot/primary**. Normally, tag by the **business unit requiring atomic operations**, such as one cart, one order, one SKU, or one tenant-partition.

## 4. Common Multi-Key Commands in Redis Cluster

| Group | Examples | Requirement when used as a multi-key command |
| --- | --- | --- |
| String | `MGET k1 k2`, `MSET k1 v1 k2 v2` | Keys must share a slot |
| Conditional write | `MSETNX k1 v1 k2 v2` | Same slot |
| Delete/check | `DEL k1 k2`, `UNLINK k1 k2`, `EXISTS k1 k2` | Same slot |
| Move/rename | `RENAME old new`, `RENAMENX old new` | Source and destination keys in same slot |
| Set | `SUNION k1 k2`, `SINTERSTORE dest k1 k2` | All participating keys, including destination, in same slot |
| Sorted Set | `ZUNIONSTORE dest n k1 k2` | All source and destination keys in same slot |
| Bitmap | `BITOP OR dest src1 src2` | Destination and source keys in same slot |
| List | `LMOVE source destination LEFT RIGHT` | Source and destination in same slot |
| Streams | `XREAD STREAMS s1 s2 ...` | Accessed Stream keys must share a slot |
| Script/Functions | `EVAL`, `EVALSHA`, `FCALL` with multiple keys | All keys declared and validly accessed in same slot |

Exact scope depends on **Redis version, command key specifications, and client APIs**. For new commands/modules, never assume cross-slot permission solely because a command name differs from the table above.

### 4.1. Destination Keys Are Redis Keys Too

```redis
SINTERSTORE intersect:{tenant42:group9} a:{tenant42:group9} b:{tenant42:group9}
```

All three keys share the tag and thus the slot. If both sources share a tag yet the destination sits in another slot, the operation still fails with `CROSSSLOT`.

### 4.2. Multi-Key Operations Are Not Automatically Transactions

A single `MSET` command has command-level atomicity within node/slot boundaries; two separate `SET` commands do not become atomic simply because they are pipelined.

```text
MSET k1 v1 k2 v2              -> one multi-key Redis command
SET k1 v1; SET k2 v2          -> two separate Redis commands
Pipeline(SET k1, SET k2)      -> optimizes RTT, does not create a transaction
```

This distinction matters when picking mechanisms for balance updates, inventory, reservations, or order state transitions.

## 5. CROSSSLOT Is a Data Contract Error, Not Just a Routing Error

Test two different tags:

```bash
redis-cli -c -p 7000 MGET 'lab:cluster:{alpha}:a' 'lab:cluster:{beta}:b'
```

In Cluster, when two key names hash to different slots, a multi-key command like this is rejected with `CROSSSLOT`. Depending on data/command, Redis may return the error before even checking whether the keys exist.

**Do not try fixing it by changing hostnames or resending from another primary.** Even if both slots currently sit on the same primary, the multi-key contract is still invalid. Fix the **key design**, or split the workflow into steps with clear consistency policies.

### 5.1. CROSSSLOT Differs from MOVED, ASK, and TRYAGAIN

| Response | General meaning | How to think about it |
| --- | --- | --- |
| `CROSSSLOT` | One command operates on keys not sharing a slot | **Fix key set/contract**, do not retry on another node |
| `MOVED slot host:port` | Queried node no longer owns the slot | Refresh topology/route to owner |
| `ASK slot host:port` | Temporary redirect during migration | Client handles ASK and `ASKING` on target connection per protocol |
| `TRYAGAIN` | Transient condition, often tied to slot migration/multi-key | Bounded retry after checking topology and operation semantics |
| `READONLY` | Write sent to a read-only/replica node | Pick right primary and handle failover |

Never lump all error codes into one `retryForever()` branch. A key-design `CROSSSLOT` **never disappears** when the network recovers.

### 5.2. What Does redis-cli -c Do?

`redis-cli -c` enables redirect following for Cluster commands. It helps **single-key** commands reach the slot's primary. It **does not** turn a cross-slot `MGET` into an atomic command, create multi-primary transactions, or guarantee commits across nodes.

## 6. Same Slot: Valid MGET, MSET, and DEL Examples

Suppose a cart stores total amount and coupon code:

```bash
redis-cli -c -p 7000 MSET \
  'lab:cluster:{tenant42:cart7}:total' '170000' \
  'lab:cluster:{tenant42:cart7}:coupon' 'WELCOME'

redis-cli -c -p 7000 MGET \
  'lab:cluster:{tenant42:cart7}:total' \
  'lab:cluster:{tenant42:cart7}:coupon'
```

Both keys share tag `tenant42:cart7` and thus the same slot. On a properly configured, healthy Redis Cluster, `MSET` writes both keys in **one command** on that slot's primary.

To clean up only these lab keys:

```bash
redis-cli -c -p 7000 DEL \
  'lab:cluster:{tenant42:cart7}:total' \
  'lab:cluster:{tenant42:cart7}:coupon'
```

**Never change these tags to one shared tag across all carts** just to delete all lab keys in one command. One-aggregate-per-slot balances workloads much better.

## 7. Changing the Data Model to Reduce Redis Key Count

Hash tags are not the only way to handle related components. Sometimes **a single Redis Hash** fits better than two to five String keys:

```redis
HSET cart:{tenant42:cart7} total 170000 coupon WELCOME currency VND
HGETALL cart:{tenant42:cart7}
```

Benefits:

- One Redis key and one hash slot.
- `HSET` writes multiple fields of one Hash in a single command.
- Easy TTL management for the entire cart via one key expiration.
- Fewer metadata keys, potentially fewer operations.

Trade-offs:

- No independent per-field TTL on Redis versions lacking field-level expiration; if field TTL is needed, verify actual software/feature support.
- An oversized or overly hot Hash can turn that data structure into a bottleneck.
- Multi-step/conditional operations still need appropriate commands, `WATCH`, or Lua.

### 7.1. Pick Aggregate Boundaries Before Picking Tags

An order, cart, or account may be the natural unit requiring local guarantees. There is no need to lump the whole billing system into `{billing}`. Ask: **"Which keys strictly must change atomically together?"** and choose structures and tags around that set.

## 8. MULTI and EXEC in Redis Cluster

Redis `MULTI`/`EXEC` transactions queue commands and execute them sequentially on a Redis server without other clients' commands interleaving during **transaction execution**.

```redis
MULTI
SET order:{tenant42:order7}:status PAID
HSET order:{tenant42:order7}:meta updatedBy checkout
EXEC
```

When involved keys share a slot and the client sends the transaction to the **right primary node** over the **same connection**, this is a valid Redis Cluster transaction pattern.

### 8.1. Two Independent Conditions

1. **Same-slot:** all Redis keys accessed by the transaction must satisfy slot constraints.
2. **Same-connection and right node:** `MULTI`, queued commands, and `EXEC` must run in the same session on the right primary.

Satisfying (1) alone fails if a Java library borrows three different connections for `MULTI`, `SET`, and `EXEC`. Conversely, sharing a connection does not make two cross-slot keys a valid transaction.

### 8.2. EXEC Has No SQL-Style Rollback

In a Redis transaction:

- Syntax errors or queuing errors may cause `EXEC` to abort the transaction.
- A **runtime error** during `EXEC` execution returns an error reply at that command's position.
- Other valid commands inside `EXEC` may still be applied.

Wrong-type scenario example:

```redis
MULTI
SET cart:{tenant42:cart7}:state active
LPUSH cart:{tenant42:cart7}:state item
SET cart:{tenant42:cart7}:updated yes
EXEC
```

The first `SET` creates a String, `LPUSH` on that String hits `WRONGTYPE`, while the final `SET` can still succeed. **Never assume a transaction undoes all writes because one reply errored**.

### 8.3. MULTI Across Multiple Slots Is Inappropriate

```redis
MULTI
SET cart:{tenant42:cart7}:status paid
SET inventory:{tenant42:sku9}:reserved 1
EXEC
```

The two tags differ and are not guaranteed to share a slot. Even if they coincidentally sit on the same primary, Cluster does not permit relying on that for a standard multi-slot transaction. The right approach is adjusting boundaries or designing a multi-step workflow.

## 9. WATCH: Optimistic Locking Within One Slot Scope

`WATCH` gives Redis **optimistic concurrency control**: the client watches keys, reads state, queues commands in `MULTI`, and calls `EXEC`. If a watched key changes before `EXEC`, the transaction aborts (null/abort result) instead of writing based on stale data.

Conceptual reservation example when stock is sufficient:

```text
WATCH stock:{tenant42:sku9} reservation:{tenant42:sku9}:req1
GET stock:{tenant42:sku9}
EXISTS reservation:{tenant42:sku9}:req1

if stock >= quantity and reservation does not exist:
    MULTI
    DECRBY stock:{tenant42:sku9} quantity
    SET reservation:{tenant42:sku9}:req1 accepted EX 600
    EXEC
else:
    UNWATCH
```

This is **workflow pseudocode**, not a verbatim Redis CLI block. The application checks `stock` before `MULTI` and enqueues commands only when conditions hold. All keys share tag `tenant42:sku9`.

### 9.1. Requirements When Using WATCH

1. `WATCH`, reads, `MULTI`, and `EXEC` run on **the same client connection**.
2. All involved keys belong to **the same slot** and go to the slot-owning primary.
3. Check the `EXEC` response: an abort due to concurrent modification **is not** equivalent to a network error.
4. Set retry limits and backoff/jitter when multiple workers contend.
5. If the transaction ran yet the reply was lost, retries require **idempotency**, not just WATCH.

### 9.2. WATCH Does Not Lock Resources Indefinitely

WATCH does not place a distributed mutex blocking other workers. It tracks changes to decide whether `EXEC` may apply. Under high-contention workloads, many attempts may abort, raising CPU/RTT and latency.

### 9.3. Expiration and Eviction Also Affect Watching

Keys can change due to other clients, expiration, or eviction. WATCH behavior on key expiration has version-specific details; in modern Redis, expiration/eviction can abort transactions. Never assume "only another client's SET" can invalidate WATCH.

## 10. WATCH vs. Lua: Choosing by Round Trips and Contention

| Criterion | `WATCH` + `MULTI/EXEC` | Lua `EVAL`/`FCALL` |
| --- | --- | --- |
| Decision logic | Primarily on client | Runs on Redis server |
| Reading to decide | Client awaits reply before queuing | Logic lives inside script |
| Contention | `EXEC` may abort and retry | Redis commands inside script run uninterrupted |
| Round trips | Usually multiple trips | Usually one script/function request |
| Same-slot | Mandatory for multi-key in Cluster | Mandatory for accessed keys |
| Runtime errors | No general rollback | No general rollback |
| Code management | Logic in Java | Versioned Lua/Redis Functions logic |
| Best when | Simple flows, low contention | Short check-and-update, high frequency, atomic handling needed |

Never choose Lua just to "bypass CROSSSLOT." Lua is likewise constrained to a single node/slot in Redis Cluster; it **does not** create an atomic RPC spanning three primaries.

## 11. Lua EVAL: Distinguishing KEYS, ARGV, and numkeys

Syntax:

```text
EVAL script numkeys key [key ...] arg [arg ...]
EVALSHA sha1 numkeys key [key ...] arg [arg ...]
```

Redis places declared key names into the Lua `KEYS` table and regular arguments into `ARGV`. Lua arrays are **1-indexed**.

Example:

```bash
redis-cli -c -p 7000 EVAL \
  "return {KEYS[1], KEYS[2], ARGV[1], #KEYS, #ARGV}" \
  2 \
  'stock:{tenant42:sku9}' \
  'reservation:{tenant42:sku9}:req1' \
  3
```

Inside Lua:

```text
KEYS[1] = "stock:{tenant42:sku9}"
KEYS[2] = "reservation:{tenant42:sku9}:req1"
ARGV[1] = "3"
#KEYS = 2
#ARGV = 1
```

`numkeys` is `2`, because only two Redis keys are declared. `3` is the **quantity value**, not a key name. Passing the wrong `numkeys` causes Redis to treat a key name as `ARGV`, losing routing metadata.

### 11.1. Every Accessed Redis Key Must Be Explicitly Declared

Per Redis scripting contract, every key name a Lua script/Function accesses must be supplied in the **key arguments** before execution. Never dynamically assemble Redis key names inside Lua from IDs, other keys, or read values.

**Right:**

```lua
local stockKey = KEYS[1]
local reservationKey = KEYS[2]
local amount = tonumber(ARGV[1])

if not amount or amount <= 0 then
    return redis.error_reply('ERR amount invalid')
end
return redis.call('GET', stockKey)
```

**Violates key declaration rule:**

```lua
-- DO NOT: key name built inside script from ARGV.
local stockKey = 'stock:' .. ARGV[1]
return redis.call('GET', stockKey)
```

**Also wrong:**

```lua
-- DO NOT: read Redis data and use it as an undeclared key name.
local otherKey = redis.call('GET', KEYS[1])
return redis.call('GET', otherKey)
```

On standalone, some patterns may work by accident; on Cluster, they violate the key declaration contract and can fail trying to access non-local/disallowed keys.

### 11.2. Hash Fields, Members, and Quantities Belong in ARGV

```lua
-- KEYS[1] is a Redis Hash key.
-- ARGV[1] is the Hash field, ARGV[2] is the value.
return redis.call('HSET', KEYS[1], ARGV[1], ARGV[2])
```

A Hash field name `status` **is not a standalone Redis key**. Similarly, Set/Sorted Set members, quantities, TTLs, business codes, and payloads generally belong in `ARGV`.

## 12. Lua/Functions Constraints in Redis Cluster

Each script/function must execute on a single specific Redis node, so when multiple keys are involved:

- Keys must be declared and counted accurately.
- Accessed keys must satisfy the **same-slot** constraint.
- Clients must route calls to the primary owning that slot.
- Never expect a script to `GET` from another primary inside Redis.
- During migration, a multi-key script/command may need retries after transient errors **when safe**, or be rejected because keys are not yet co-located on one node.

### 12.1. Scripts Do Not Turn Two Slots into One Transaction

```text
KEYS[1] = stock:{tenant42:sku9}
KEYS[2] = wallet:{tenant42:user7}
```

Two different tags; the application should not pass both into one `EVAL` to simultaneously decrement stock and deduct wallet balance. If slots differ, Cluster rejects the call per multi-key/script rules.

If business logic needs two separate updates, design a **multi-step** workflow with authoritative database transactions, idempotency, and compensation where suitable; see section 18.

### 12.2. EVALSHA Does Not Lift the Constraint

`EVALSHA` references a cached script by SHA digest, yet still accepts `numkeys`, keys, and args just like `EVAL`. If the target node lacks the script, the client gets `NOSCRIPT` and must reload/rerun per library policy.

In Cluster, **script caches can differ across nodes**. Failovers, restarts, or cache evictions may leave a new primary without a SHA. `EVALSHA` offers no special bypass for cross-slot multi-key commands.

## 13. Atomic Lua Example: Reserving Inventory per SKU

Problem: a worker may only reserve `quantity` units when stock suffices; retries with the same `requestId` must not decrement stock again. To keep keys in the same slot, define:

```text
KEYS[1] = stock:{tenant42:sku9}
KEYS[2] = reservation:{tenant42:sku9}:req123
ARGV[1] = quantity
ARGV[2] = requestId
ARGV[3] = reservationTtlSeconds
```

Both keys use distinct namespaces yet share tag `tenant42:sku9`, because atomicity is needed **per SKU**, not across the entire tenant.

### 13.1. Full Illustrative Script

```lua
-- KEYS[1]  stock:{tenant42:sku9}
-- KEYS[2]  reservation:{tenant42:sku9}:req123
-- ARGV[1]  positive quantity as string
-- ARGV[2]  requestId
-- ARGV[3]  TTL seconds
if #KEYS ~= 2 or #ARGV ~= 3 then
    return redis.error_reply('ERR expected 2 keys and 3 args')
end
if KEYS[1] == KEYS[2] then
    return redis.error_reply('ERR key roles must be different')
end

local quantity = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])
local requestId = ARGV[2]

if not quantity or quantity < 1 or
   quantity ~= math.floor(quantity) or quantity > 100000 then
    return redis.error_reply('ERR invalid quantity')
end
if not ttl or ttl < 1 or ttl > 86400 or
   ttl ~= math.floor(ttl) then
    return redis.error_reply('ERR invalid TTL')
end
if requestId == nil or requestId == '' then
    return redis.error_reply('ERR requestId required')
end

local expectedMarker = requestId .. ':' .. ARGV[1]
local existing = redis.call('GET', KEYS[2])
if existing then
    if existing == expectedMarker then
        return 2 -- already applied, do not decrement again
    end
    return redis.error_reply('ERR request key conflicts')
end

local rawStock = redis.call('GET', KEYS[1])
if not rawStock then
    return -1 -- key absent
end

local stock = tonumber(rawStock)
if not stock or stock < 0 or stock ~= math.floor(stock) or
   stock > 9007199254740991 then
    return redis.error_reply('ERR invalid stock')
end
if stock < quantity then
    return 0 -- insufficient inventory
end

redis.call('DECRBY', KEYS[1], quantity)
redis.call('SET', KEYS[2], expectedMarker, 'EX', ttl)
return 1
```

Convention:

| Reply | Meaning |
| ---: | --- |
| `1` | Stock decremented, new marker created |
| `2` | Request marker already existed; did not decrement again |
| `0` | Insufficient stock |
| `-1` | Stock key absent |
| Error reply | Invalid input, conflicting request, wrong type, permission, or Redis error |

### 13.2. Why Does the Script Help?

Redis executes commands inside the script without interleaving other clients, so two concurrent requests for the same reservation key cannot both pass the `GET` check when serialized on the same primary.

However, the script **does not provide SQL rollback**: if `DECRBY` succeeds and `SET` marker fails at runtime (e.g., resource or permission error), the decrement has already applied. Production therefore requires checking ACLs, memory, key types, and designing stricter recovery/idempotency.

### 13.3. Deduplication Limits

- Once the marker's TTL expires, late retries of an old request can decrement stock again.
- Validate `tenant`, `sku`, and `requestId` from backend auth context—never let HTTP clients pick another tenant's keys.
- Storing `requestId:quantity` is illustrative; production may need request hashes, completion states, and prior outputs.
- Large integers should not exceed exact Lua numeric precision; validate types/ranges.
- Redis replication stays asynchronous: an atomic script does not guarantee writes survive every failover.
- When orders also involve external DBs/queues, maintain an authoritative source of truth and external reconciliation.

## 14. Running the Script in the Lab Without Modifying Module Files

On a test Redis Cluster, initialize:

```bash
redis-cli -c -p 7000 DEL \
  'stock:{tenant42:sku9}' \
  'reservation:{tenant42:sku9}:req123'

redis-cli -c -p 7000 SET 'stock:{tenant42:sku9}' 10
```

For the longer script in section 13, save it as `reserve-stock.lua` **in your own lab directory**, then run:

```bash
redis-cli -c -p 7000 --eval reserve-stock.lua \
  'stock:{tenant42:sku9}' \
  'reservation:{tenant42:sku9}:req123' \
  , 3 req123 3600
```

In `redis-cli --eval` syntax, arguments before the comma `,` are **KEYS**, and those after are **ARGV**. The Lua file is created by the learner during practice; **no extra files need to be added to the authoring workspace**.

Try calling again with the **same reservation key**:

```text
Run 1 -> 1, stock 10 -> 7
Run 2 -> 2, stock still 7
If requesting quantity 8 after intentionally deleting the lab marker -> 0
```

This is expected when the lab is clean, Redis is healthy, and the script loads cleanly. Never delete markers to "fix" live production workflows.

### 14.1. CROSSSLOT Control Test

Try replacing the reservation key with:

```text
reservation:{tenant42:sku10}:req123
```

When this slot differs from `stock:{tenant42:sku9}`, Redis Cluster cannot guarantee the multi-key script shares a slot. Verify slots with `CLUSTER KEYSLOT` and observe the Cluster error rather than rewriting Lua to concatenate key names.

## 15. Redis Functions: The Rules Do Not Change

Redis Functions deploy Lua code as server-registered functions (Redis 7.0+). Clients invoke:

```text
FCALL function numkeys [key ...] [arg ...]
FCALL_RO function numkeys [key ...] [arg ...]
```

Inside a Lua handler registered via `redis.register_function`, parameters are typically **`keys`** and **`args`**:

```lua
#!lua name=inventorylib

redis.register_function('stock_read', function(keys, args)
    if #keys ~= 1 or #args ~= 0 then
        return redis.error_reply('ERR expected one key')
    end
    return redis.call('GET', keys[1])
end)
```

Once the library is loaded via an appropriate `FUNCTION LOAD` workflow, call:

```text
FCALL stock_read 1 stock:{tenant42:sku9}
```

This function uses regular `FCALL`; never attach `FCALL_RO` unless the function declares read-only flags meeting Redis Functions requirements and client/protocol support.

### 15.1. Functions Do Not Bypass Hash Slots

`FCALL` still requires `numkeys`, compliant key declarations, and still cannot access keys on another primary inside a single function. Persisting functions on the server **does not automatically create distributed transactions**.

### 15.2. Function Availability and Failover

Library/function deployment lifecycles and replication differ from the script cache, yet apps must still test versions, ACLs, failovers, and library load states. If a client receives a missing-function error, never treat it as `CROSSSLOT` or blindly reissue write commands.

## 16. Multi-Key Pipelining in Cluster: Optimizes RTT, Not Atomicity

A Cluster-aware client can split independent commands to multiple primaries:

```text
SET user:{tenant42:user7}:active true  -> Primary A
SET user:{tenant42:user8}:active true  -> Primary B
SET user:{tenant42:user9}:active true  -> Primary C
```

These are three valid single-key commands executed across three nodes per topology. If the client pipelines/multiplexes them:

- Responses can complete at different times.
- One node can succeed while another times out.
- No transaction/rollback wraps all three.
- A command missing a reply **is not guaranteed not to have executed**.

Never replace a cross-slot `MSET` with three `SET`s and claim identical atomic `MSET` semantics. You have changed the problem into an **independent write batch**, requiring a partial-failure policy.

### 16.1. When Is Splitting Reasonable?

For rebuildable caches/precomputations, splitting `MGET` into per-node `GET`s can be acceptable. Yet if multiple keys must reflect **one consistent snapshot**, splitting commands can read different points in time and violate requirements.

### 16.2. Batch Size and Backpressure

Across multiple primaries, overly large batches increase in-flight commands, client/output buffer memory, and the blast radius of UNKNOWN states on disconnects. Cap request counts/bytes per node, measure p95/p99 latency, and classify per-command errors.

## 17. Java Spring Data Redis: Running Scripts with Same-Slot Keys

Spring Data Redis supports scripts via `StringRedisTemplate` and `DefaultRedisScript`. The example below shows a **two-key same-tag** script. Never use `RedisTemplate` to fake multi-slot transactions.

```java
import java.util.List;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class ClusterInventoryService {
    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> reserve;

    public ClusterInventoryService(StringRedisTemplate redis) {
        this.redis = redis;
        this.reserve = new DefaultRedisScript<>();
        this.reserve.setResultType(Long.class);
        this.reserve.setScriptText(
            "if #KEYS ~= 2 or #ARGV ~= 2 then " +
            "return redis.error_reply('ERR bad arguments') end; " +
            "local q = tonumber(ARGV[1]); " +
            "if not q or q < 1 or q ~= math.floor(q) " +
            "or q > 100000 then " +
            "return redis.error_reply('ERR invalid quantity') end; " +
            "if redis.call('EXISTS', KEYS[2]) == 1 then return 2 end; " +
            "local stock = tonumber(redis.call('GET', KEYS[1]) or '0'); " +
            "if not stock or stock < q then return 0 end; " +
            "redis.call('DECRBY', KEYS[1], q); " +
            "redis.call('SET', KEYS[2], ARGV[2], 'EX', 600); " +
            "return 1"
        );
    }

    public long reserve(String tenant, String sku, String requestId,
                        long quantity) {
        if (quantity <= 0 || quantity > 100_000) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        // tenant, sku, requestId must be verified from auth context.
        String tag = tenant + ":" + sku;
        String stockKey = "stock:{" + tag + "}";
        String reservationKey =
            "reservation:{" + tag + "}:" + requestId;

        Long outcome = redis.execute(
            reserve,
            List.of(stockKey, reservationKey), // KEYS[1], KEYS[2]
            Long.toString(quantity),          // ARGV[1]
            requestId                         // ARGV[2]
        );
        if (outcome == null) {
            throw new IllegalStateException("Unknown script result");
        }
        return outcome;
    }
}
```

**Important limitations of the Java sample:**

- This example focuses on `KEYS/ARGV`, not full reservation logic like section 13's script.
- Spring Data Redis/Lettuce must be configured as **Cluster-aware**, routing to slot owners with proper serializers.
- Both keys share a tag by design, yet **never** trust `tenant`/`sku`/`requestId` straight from HTTP; validate characters, lengths, and tenant permissions.
- The script decrements stock then sets the marker; a runtime error after decrementing can leave a partial update. Production must address error guarantees and reconciliation.
- Marker TTL of 600s prevents duplicates only within that window; retries past TTL can re-apply.
- Clients losing a reply face an **UNKNOWN outcome** and must not blindly retry without idempotency.
- Script/connection failover behavior depends on Spring Data Redis/Lettuce versions; integration testing is mandatory.

### 17.1. Why Does List.of(keys) Matter?

`redis.execute(script, List.of(stockKey, reservationKey), args...)` tells the Redis script executor the exact two **Redis keys**. Passing `reservationKey` inside `ARGV` might still allow a dynamic `GET` on that string, yet **violates the key declaration contract**, especially for Cluster routing.

### 17.2. Key Prefixes and Serializers

`StringRedisTemplate` uses string serializers suited for this example. If a system uses `RedisTemplate<Object,Object>` with default JDK serialization, actual key bytes may **not match the expected string**, leading to different hash slots or missing keys.

Verify serializers for **key names** and specify exact formats in the API contract. Hash tags operate on the **byte sequence Redis receives**, not Java objects prior to serialization.

## 18. Java Transactions: Preserving Connections and Routing

With `WATCH`/`MULTI`/`EXEC`, a proper workflow needs:

```text
1. Compute tag so two/all keys share one slot.
2. Identify the primary currently owning the slot.
3. Open or borrow a connection pinned to that primary.
4. WATCH relevant keys (if optimistic locking is needed).
5. GET/read conditions on that same session.
6. MULTI -> queue commands -> EXEC on that exact connection.
7. Check EXEC replies, aborted transactions, and partial runtime errors.
8. Release the connection when the transaction finishes.
```

Spring Data Redis provides abstractions like `SessionCallback` to execute multiple Redis operations on one session. However, **one session does not guarantee all keys share a slot or route to the right Cluster node**. Verify driver/version behavior, connection pooling, node pinning, and Cluster transaction support in practice.

### 18.1. Do Not Call Two Separate Template Methods Expecting One Session

```java
// Pseudocode: INSUFFICIENT FOR TRANSACTION/CONNECTION AFFINITY.
redisTemplate.opsForValue().get(stockKey);
redisTemplate.opsForValue().set(reservationKey, "ok");
```

These two calls may use different connections, lack `WATCH`, and provide no atomicity. For "check-then-act," prefer one atomic Redis command or a short same-slot script instead of stitching independent calls.

### 18.2. WATCH Retries Need Backoff

If `EXEC` aborts because a key changed, the client may re-read and retry the transaction, yet must enforce retry caps and backoff, especially when thousands of requests contend on one hot key. If the `EXEC` reply is lost, state is **UNKNOWN**, distinct from an explicit abort reply; recovery paths must differ.

## 19. No Distributed Cross-Slot Transactions via Redis Commands Alone

Suppose we transfer balance between two accounts with different tags:

```text
wallet:{tenant42:user7}:balance -> slot A
wallet:{tenant42:user8}:balance -> slot B
```

The requirement "debit sender and credit receiver **together or not at all**" cannot be met by one `MULTI`, `MSET`, or Lua script running on one Redis primary if the keys sit in two slots.

### 19.1. Architectural Options

| Approach | When suitable | Limitations |
| --- | --- | --- |
| Place both keys in the same slot | Rare cross-transfers, small reasonable aggregate | Hot slot, reduced distribution |
| Single Redis Hash/aggregate | Fields sharing lifecycle | Hot key, high contention |
| Split into two idempotent steps | Eventual consistency acceptable | Requires compensation/reconciliation |
| **Saga** with operation state | Long workflows spanning shards/resources | Complex, not inherently atomic |
| **Transactional outbox/inbox** | Coordinating Redis with DB/event broker | Requires authoritative DB/broker |
| Transactional DB | Balances/orders needing strong invariants | Different cost/latency profile from Redis |

### 19.2. Transfer Pattern Avoiding Double Debits

**Do not do:**

```text
DECRBY wallet:A 100
INCRBY wallet:B 100
If request 2 fails, retry both from the beginning.
```

If step 1 succeeded, retrying the debit creates a double debit. A stricter workflow needs:

1. Each transfer carries a unique `transferId`.
2. An authoritative transaction store tracks `PENDING`/`COMMITTED`/`COMPENSATING`.
3. Effects on each shard use per-operation idempotency.
4. Bounded retries and tracking for uncertain outcomes.
5. If step B fails, apply compensation policies or route to manual review per business rules.
6. Reconcile total balances and log every step.

This is a **distributed workflow**, not an atomic Redis Cluster transaction.

## 20. During Resharding: Slot Owners Shift While Data May Be Moving

Redis Cluster allows migrating slots between primaries to rebalance. During this phase:

- Clients can receive `MOVED` and must update their slot map.
- Some requests can receive `ASK` and must execute proper temporary redirection.
- A **same-slot** multi-key command can still hit `TRYAGAIN` mid-transfer, especially when involved keys are not yet on the same node.
- Transactions/scripts relying on a key group must retry or fail safely rather than assuming uninterrupted execution across the entire migration window.

```mermaid
flowchart TD
    C["Cluster-aware client sends command"] --> N["Node picked from slot map"]
    N --> D{"Response"}
    D -->|"Normal result"| OK["Handle command success/error"]
    D -->|"MOVED"| M["Refresh topology and route to owner"]
    D -->|"ASK"| A["Temporary route + ASKING on target connection"]
    D -->|"TRYAGAIN"| T["Backoff, evaluate retry safety"]
    D -->|"CROSSSLOT"| X["Fix key design; not transient"]
```

### 20.1. Do Not Misplace ASKING

During migration, `ASK` requires the client to send `ASKING` on **the exact connection to the destination node** before that command. Ordinarily, leave this to a tested Redis Cluster-aware client instead of spawning parallel application connections that break ordering.

### 20.2. Redirect Retries Differ from Timeout Retries

When receiving an explicit server redirect, the client knows where to go. If a **connection drops after sending a write** with no reply, the outcome is unknown. Never apply the same retry policy to both situations.

### 20.3. Resharding Is No Reason to Relax Constraints

When same-slot operations temporarily fail due to migration, the fix is **topology management and safe retries**, not dynamically inventing keys or moving some keys to another slot to "dodge" the error.

## 21. Replication, Failover, and Durability Differ from Atomicity

A script or transaction executing atomically on a primary does not mean writes are synced to every replica or fsynced to AOF.

```text
Java -> EVAL/EXEC on Primary A -> reply OK
        Primary A -> Replicas (asynchronous replication)
        [failover can occur before replicas catch up]
```

Separate two questions:

1. **Atomicity:** can other clients interleave between related mutations in one slot?
2. **Durability/availability:** do those mutations survive on the surviving primary after crash/failover?

`WAIT` waits for replica ACK offsets of prior writes on **the same connection/primary**; `WAITAOF` (on supporting versions) waits for AOF fsync milestones. Neither turns Cluster replication into distributed consensus guaranteeing zero data loss in all failures.

### 21.1. WAIT on Another Node Does Not Confirm Earlier Writes

In a multi-primary Redis Cluster, `WAIT` on primary B **does not** confirm a script that ran on primary A. If Java sends `EVAL` to A and `WAIT` on another connection to B, the result proves nothing about A's write.

### 21.2. Replica Reads Can See Stale Data

After an atomic primary write, a read replica may still lag. If the app needs strict read-your-writes, read from the primary or use appropriate consistency mechanisms rather than any arbitrary replica.

## 22. Common Errors and Diagnostic Guidance

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `CROSSSLOT` | Keys in one command/transaction/script do not share a slot | Inspect all keys, design hash tags/aggregates |
| `MOVED` | Slot owner changed or client slot map stale | Refresh topology; route to new primary |
| `ASK` | Temporary redirect during migration | Driver handles ASK/ASKING on same connection |
| `TRYAGAIN` | Transient migration/unsettled slot state | Backoff and conditional retry |
| `READONLY` | Write sent to replica/demoted old primary | Refresh topology, classify outcome |
| `NOSCRIPT` | Script SHA absent on new node | Reload script / safe EVAL fallback |
| `WRONGTYPE` | Key type mismatches command | Inspect schema/namespace; no blind retries |
| `EXECABORT` | Error occurred queuing commands in MULTI | Fix errors/commands; distinguish from runtime errors |
| `EXEC` returns null | WATCH detected key change | Re-read and bounded retry |
| `NOPERM` | ACL denies command/key | Grant least-privilege permissions per auth |
| `ERR attempted to access a non local key` | Lua touched undeclared/non-local key | Audit KEYS/ARGV and hash slots |
| Client lost write reply | Timeout/disconnect/driver replay | Mark **UNKNOWN** and reconcile |
| MSET worked standalone, fails in Cluster | Key names lacked hash tags | Redesign aggregates, plan migration |
| Operations suddenly slow | Hot slot, reshard, network, large Lua | Measure per-node/slot latency, reduce contention |

### 22.1. Quick CROSSSLOT Checklist

1. List **every Redis key** accessed by the command, including destinations of `BITOP`, `SINTERSTORE`, or marker keys inside scripts.
2. Check actual key bytes/serializers sent from Java.
3. Run `CLUSTER KEYSLOT` on each key.
4. If slots differ, decide aggregate boundaries/redesign keys.
5. If slots match yet errors persist, inspect dynamic keys in scripts, wrong node connections, migration, or client API behavior.
6. Only rerun mutating commands after fixing and verifying; never wipe production data to test blindly.

## 23. Performance and Security When Co-Locating Keys

Using hash tags to enable transactions is not free.

### 23.1. Hot Slots and Hot Primaries

If every order uses tag `{tenant42}`, one huge tenant can funnel millions of operations into one slot. Even with ten primaries, that slot is served by **one primary** at a time.

Metrics to monitor:

- Per-primary throughput and latency.
- Top keys/hot keys by workload (via permitted measurement methods).
- Transaction abort counts from WATCH contention.
- Lua/Function execution duration and commands per call.
- `MOVED`/`ASK`/`TRYAGAIN` during migration.
- Replication lag, CPU/network/output buffers.

Never hash all keys into one slot just so "every command can use MGET."

### 23.2. ACLs and Tenant Isolation

Hash tag `{tenant42:order7}` **is not a security mechanism**. A client allowed to construct keys with another tenant's tag can access their data unless ACLs/backend enforce checks.

Practices:

1. Derive tenant from authenticated context; never trust client-supplied strings directly.
2. Normalize and restrict `tenantId`/`aggregateId` characters to prevent namespace confusion.
3. Use appropriate ACL key patterns under least privilege.
4. Avoid putting emails, phone numbers, or tokens directly into key names.
5. Restrict arbitrary user-supplied scripts/functions.
6. Never log raw sensitive payloads when debugging `CROSSSLOT`.

### 23.3. Avoid Long-Running Lua Scripts

Lua runs on the Redis server and blocks the node during execution. Never write scripts running `KEYS *`, huge loops, or dynamic key lookups. Redis Cluster especially requires short scripts because one stalled hot shard impacts every key on that shard.

## 24. Safe Redis Cluster Hands-On Lab

Exercises assume a **test Redis Cluster** with at least two primaries and a client permitted to call `CLUSTER KEYSLOT` and data commands. Port `7000` is illustrative. **Never alter slot allocations or fail over production nodes for exercises.**

### Exercise A — Computing Slots

```bash
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:cluster:{tenant42:cart7}:total'
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:cluster:{tenant42:cart7}:coupon'
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:cluster:{tenant42:cart8}:total'
```

The first two lines must yield the same slot. Explain why the third key belongs to a different aggregate.

### Exercise B — Observing CROSSSLOT

```bash
redis-cli -c -p 7000 MGET \
  'lab:cluster:{alpha}:a' \
  'lab:cluster:{beta}:b'
```

Confirm two distinct slots, then observe the response. Never try "fixing" it by picking another random primary.

### Exercise C — Fixing Keys So MSET Works

```bash
redis-cli -c -p 7000 MSET \
  'lab:cluster:{tenant42:cart7}:total' 170000 \
  'lab:cluster:{tenant42:cart7}:coupon' WELCOME

redis-cli -c -p 7000 MGET \
  'lab:cluster:{tenant42:cart7}:total' \
  'lab:cluster:{tenant42:cart7}:coupon'
```

Explain what **one MSET command guarantees**, and what is not guaranteed across replication/failover.

### Exercise D — Source and Destination Keys

Try a Set intersection:

```bash
redis-cli -c -p 7000 SADD 'lab:cluster:{g1}:setA' apple banana
redis-cli -c -p 7000 SADD 'lab:cluster:{g1}:setB' banana cherry
redis-cli -c -p 7000 SINTERSTORE \
  'lab:cluster:{g1}:intersection' \
  'lab:cluster:{g1}:setA' \
  'lab:cluster:{g1}:setB'
```

Change the destination to `lab:cluster:{g2}:intersection` and analyze why the destination key must also share the slot.

### Exercise E — Single-Node Transaction

Determine the slot and primary owning `tenant42:cart7`, open **a redis-cli session directly to that primary**:

```redis
MULTI
SET lab:cluster:{tenant42:cart7}:status ready
HSET lab:cluster:{tenant42:cart7}:meta lastUpdatedBy lab
EXEC
```

Do not start `MULTI` on an arbitrary node expecting `redis-cli -c` to redirect the whole transaction when the first key redirects. Open the right owner primary from the start.

### Exercise F — Contended WATCH

Open two client sessions to the same primary/slot:

```text
Client A:
  WATCH lab:cluster:{tenant42:cart7}:status
  GET lab:cluster:{tenant42:cart7}:status

Client B:
  SET lab:cluster:{tenant42:cart7}:status changed

Client A:
  MULTI
  SET lab:cluster:{tenant42:cart7}:status paid
  EXEC
```

Verify `EXEC` aborts due to WATCH rather than rolling back a succeeded `SET`. Retry from the read step with bounded retries.

### Exercise G — EVAL with KEYS and ARGV

```bash
redis-cli -c -p 7000 EVAL \
  "return {KEYS[1],KEYS[2],ARGV[1],#KEYS,#ARGV}" \
  2 \
  'stock:{tenant42:sku9}' \
  'reservation:{tenant42:sku9}:req123' \
  3
```

Change `numkeys` and observe how Redis splits inputs. Never pass the reservation key name in `ARGV` for dynamic script access.

### Exercise H — Testing the Inventory Reservation Script

Using the script in section 13, set initial stock to `10` and run the same requestId and quantity `3` twice. Expect stock to decrement only once. When the marker's TTL expires or is deleted in the lab, analyze why idempotency is no longer durable.

### Exercise I — Slot Migration Scenario

**Do not actively reshard** if the environment lacks permission and safe conditions. Simulate on paper:

```text
Slot 4512: Primary A -> migrating to Primary B
Client still sends requests to A -> MOVED/ASK/TRYAGAIN depending on state
```

Describe cluster-aware client behavior, why `ASKING` must share the connection, and why `CROSSSLOT` never becomes a transient error.

### Exercise J — Cleaning Only the Lab Namespace

Clean only the keys created in these exercises after confirming it is a lab environment:

```bash
redis-cli -c -p 7000 DEL \
  'lab:cluster:{tenant42:cart7}:total' \
  'lab:cluster:{tenant42:cart7}:coupon' \
  'lab:cluster:{tenant42:cart7}:status' \
  'lab:cluster:{tenant42:cart7}:meta'

redis-cli -c -p 7000 DEL \
  'lab:cluster:{g1}:setA' \
  'lab:cluster:{g1}:setB' \
  'lab:cluster:{g1}:intersection'
```

For keys under other tags, delete separately per slot. **Never run `FLUSHDB`, `FLUSHALL`, `CLUSTER SETSLOT`, `MIGRATE`, or `CLUSTER RESET` to clean up labs on a shared Redis instance.**

## 25. Common Misconceptions

| Wrong assumption | Correct understanding |
| --- | --- |
| "Cluster has many nodes so every MGET should auto-gather." | Multi-key Redis commands normally require **same slot** |
| "Two keys on the same primary suffice for transactions." | The constraint is **same hash slot**, not just same node |
| "Matching `cart:` prefixes mean same slot." | Only valid tags intentionally enforce same-slot placement |
| "Putting all keys under `{global}` is best." | Causes **hot slots**, defeating scale-out benefits |
| "CROSSSLOT is just a network blip; retries fix it." | It is a key/contract design error |
| "redis-cli -c guarantees cross-slot atomicity." | Only follows redirects; adds no distributed transactions |
| "Cross-slot MSET can become a SET pipeline with identical semantics." | Pipelining is not a transaction |
| "SINTERSTORE slot checks apply only to source keys." | **Destination must also share the slot** |
| "A Hash field is a Redis key needing the same slot." | Fields live inside a single Hash key |
| "MULTI/EXEC works cross-slot if nodes share a cluster." | No built-in distributed transactions |
| "EXEC rolls back all commands on WRONGTYPE." | Runtime errors do not trigger SQL-like rollback |
| "WATCH locks the key so other workers cannot write." | WATCH is optimistic concurrency |
| "WATCH still watches old keys after client reconnect." | WATCH is bound to the connection/session |
| "One transaction can span three Redis connections." | MULTI/EXEC requires the same connection |
| "Lua fetches keys from other nodes automatically if needed." | Scripts run on the called node/slot |
| "Key names in ARGV work just like KEYS." | Redis key names must be declared via key args |
| "EVALSHA does not need numkeys." | Still requires accurate key lists and args |
| "Functions bypass Cluster constraints." | `FCALL` still enforces same-slot/key declaration |
| "TRYAGAIN always means the operation definitely did nothing." | Must inspect error codes, phase, and real client outcome |
| "MOVED proves all prior writes never executed." | Do not infer status of other requests or timed-out requests |
| "An atomic script means data is fsynced on all replicas." | Atomicity differs from durability/replication |
| "WAIT on one primary confirms all Cluster slots." | WAIT applies only to that primary/connection's offset |
| "Having a hash tag means tenant isolation is secure." | Requires ACLs/auth and namespace checks |
| "A Redis Cluster always provides one DB number per tenant." | Redis Cluster normally uses only logical DB 0 |
| "Cross-slot transfers achieve exactly-once via retries alone." | Requires idempotency, sagas, or an external transaction store |

## 26. Review Questions and Design Exercises

1. How many hash slots does Redis Cluster have? Why are hash slots crucial for multi-key commands?
2. Distinguish Redis key, hash slot, primary, and replica.
3. Can two keys in different slots on the same primary run a standard multi-key `MGET`?
4. How does Redis compute the slot given valid hash tag `{tenant42:cart7}`?
5. Why are `cart:42:items` and `cart:42:coupon` not guaranteed to share a slot?
6. How do you verify with `CLUSTER KEYSLOT` that two keys belong to the same aggregate?
7. List at least six multi-key commands requiring special attention in Cluster.
8. In `SINTERSTORE dest a b`, which parameters are Redis keys that must share a slot?
9. Why does `HSET hash field value` usually need only one slot?
10. How do `CROSSSLOT` and `MOVED` differ in root cause and remediation?
11. What does `ASK` require clients to do with `ASKING` during migration?
12. Can `TRYAGAIN` occur even when all keys share a hash tag? Why?
13. Why doesn't `redis-cli -c` solve multi-slot transactions?
14. When should data be combined into one Hash instead of multiple String keys?
15. What hot-slot risks arise from using tag `{all-tenants}`?
16. What conditions do `MULTI`/`EXEC` require regarding slots, nodes, and connections?
17. If one command inside `EXEC` hits `WRONGTYPE`, are earlier writes rolled back?
18. How does WATCH handle lost updates via optimistic concurrency?
19. How does `EXEC` returning null on WATCH invalidation differ from a reply timeout?
20. Why must Lua scripts declare every Redis key via `KEYS`?
21. Which values belong in `ARGV`? Do Hash field names belong in `KEYS`?
22. Write an `EVAL` invocation using two same-slot keys and two arguments `quantity`/`requestId`.
23. If a script builds key `'reservation:' .. ARGV[1]`, what breaks regarding key declaration and Cluster routing?
24. Do `EVALSHA` and `FCALL` bypass `CROSSSLOT`?
25. A script decrements stock and errors while setting the marker. Does Redis undo the stock decrement?
26. Describe idempotency markers via `requestId` and the risk when TTL expires.
27. In Spring Data Redis, why must `List.of(stockKey, reservationKey)` contain actual Redis key names?
28. How can Java serializer settings prevent hash tags from working as expected?
29. Why must `SessionCallback` still verify routing/connections in Redis Cluster?
30. A pipeline of `SET`s across three primaries fails mid-way. How should the application classify commands missing replies?
31. Design a balance transfer between two accounts in two hash slots using transfer IDs and an authoritative transaction store.
32. Why can outbox/inbox beat a cross-slot Lua script in payment workflows?
33. After a successful `EXEC` followed by Redis failover, what remains unguaranteed about persistence/replication?
34. Why doesn't `WAIT` on primary B confirm writes from a script on primary A?
35. Design an integration test suite covering: same-slot, cross-slot, WRONGTYPE, WATCH conflicts, failover, migration, and Java reconnects.
36. When can consolidating Redis keys into a Hash increase contention or create a hot key?
37. Propose a runbook when an app reports `CROSSSLOT` after migrating from standalone to Cluster, covering key inventory, serializers, data migration, and regression tests.
38. Suggest per-node/slot metrics to detect hot slots and measure the impact of hash tag choices.

**Key takeaway:** Redis Cluster partitions keys across **16,384 hash slots**. Multi-key Redis commands, `MULTI/EXEC`/`WATCH` transactions, and typical Lua/Functions must operate on **same-slot keys**, routed to the right primary and—for transactions—over **the same connection**. `{...}` hash tags co-locate aggregate keys into one slot, yet overly broad grouping creates hot slots. `CROSSSLOT` is a data contract issue; `MOVED`, `ASK`, and `TRYAGAIN` are routing/migration concerns requiring separate handling. `EVAL`/`EVALSHA`/`FCALL` do not bypass cross-slot limits; all keys must be declared via `KEYS`/`keys` rather than built dynamically in scripts. Redis does not provide distributed transactions across multiple primaries: multi-slot workflows must design **idempotency, reconciliation, saga/outbox, or an appropriate transaction store**. Single-slot atomicity also **does not** guarantee fsync, full replication, or zero data loss across every failover.
