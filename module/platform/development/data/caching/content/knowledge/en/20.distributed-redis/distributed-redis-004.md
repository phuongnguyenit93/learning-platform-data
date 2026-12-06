# Hash Tags and Operations Requiring Same-Slot Keys

> **Chapter:** Distributed Redis  
> **Module:** `DATA_CACHING`

## 1. Two Keys in the Same Redis Cluster May Still Fail to Operate Together

An e-commerce service stores shopping cart cache values:

```text
cart:tenantA:cart42:items
cart:tenantA:cart42:total
```

The application wants to read both keys in one `MGET` command, or update them together via a Lua script. When running on standalone Redis, this works. After moving to **Redis Cluster**, some requests fail with:

```text
CROSSSLOT Keys in request don't hash to the same slot
```

The cause is not that Redis Cluster "lacks `MGET`." Redis Cluster distributes keys across **16,384 hash slots**; commands coordinating multiple keys on the same server generally require all participating keys to belong to the **same hash slot**. Two keys sharing the `cart:tenantA:cart42` prefix are not guaranteed to hash to the same slot.

The standard solution is a **hash tag**: an identifier substring enclosed in curly braces `{...}`, used by Redis Cluster instead of the full key name when computing the hash slot:

```text
cart:{tenantA:cart42}:items
cart:{tenantA:cart42}:total
```

Because both keys carry the **exact same hash tag**, they always map to the **same slot** per Redis Cluster's hash tag rules. Consequently, the application can use multi-key commands requiring same-slot placement, subject to all other rules of those commands.

**However, same-slot is not atomic.** Sending two separate `SET` commands — even pipelined — does not make them a transaction. Hash tags solve **key placement**; `MULTI/EXEC`, Lua, or a single multi-key command with suitable semantics solve **server-side atomicity**.

In the **DATA_CACHING** module, this lesson connects cache key design, TTL, eviction, invalidation, stampede prevention, distributed caching, and implementation with **Caffeine, Redis, and Spring Cache**. The objective is reducing latency and origin load while controlling **correctness, freshness, and capacity**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain hash slots, hash tags, how Redis Cluster routes keys, and recognize `CROSSSLOT` errors.
2. Design cache keys for **one aggregate** to share a slot without collapsing an entire tenant into a hot slot.
3. Distinguish multi-key commands like `MGET/MSET/DEL` from `MULTI/EXEC`, `WATCH`, Lua/Redis Functions, and pipelining.
4. Explain why **same-slot is a placement condition**, not a sufficient condition for atomicity, durability, or strong consistency across DB–cache.
5. Evaluate trade-offs between co-location, load balancing, capacity, cross-slot routing, and tail latency.
6. Write Java/Spring Data Redis examples and test against a real Redis Cluster.
7. Handle resharding, `MOVED/ASK`, replication lag, timeouts, and non-idempotent retries.
8. Build a checklist for choosing aggregate/slot boundaries for production caches.

## 2. Where Does Redis Cluster Place a Key?

Redis Cluster divides the keyspace into **16,384 hash slots**, numbered `0` through `16383`. Each slot is owned by one **primary** during normal operation; replicas follow their shard's primary to support recovery/failover per configuration.

```text
Cache key
   ↓
Extract valid hash tag (if present)
   ↓
Compute hash slot in range 0..16383
   ↓
Find primary currently owning the slot
   ↓
Read/write on primary or alternate read route per policy
```

Illustrative diagram:

```mermaid
flowchart TD
    APP[Application / cluster-aware client] --> HASH[Extract hash tag, compute hash slot]
    HASH --> A[Primary A: subset of slots]
    HASH --> B[Primary B: subset of slots]
    HASH --> C[Primary C: subset of slots]
    A --> RA[Replica A]
    B --> RB[Replica B]
    C --> RC[Replica C]
```

**A hash slot is not a Redis node.** The slot count is fixed in Redis Cluster; adding a primary normally **migrates some slots** to the new primary rather than changing `16,384` to another number. Two keys sharing a slot also do not imply they belong to the same "application" or "tenant"; they merely share placement by slot ownership.

### 2.1. Slot Selection Formula

For a key without a valid hash tag, Redis Cluster mapping is normally expressed as:

```text
slot = CRC16(fullKeyBytes) mod 16384
```

For a key with a valid hash tag, Redis hashes the bytes **inside the selected brace pair**:

```text
cart:{tenantA:cart42}:items
      └────────────┘
        hash input = "tenantA:cart42"

slot = CRC16("tenantA:cart42") mod 16384
```

Redis Cluster uses a CRC16 variant conforming to its slot specification; clients should rely on **the cluster-aware library's routing function**, not reimplement it and guess destinations during resharding.

### 2.2. Verify via Redis CLI

In a test Redis Cluster or authorized observation environment:

```redis
CLUSTER KEYSLOT cart:{tenantA:cart42}:items
CLUSTER KEYSLOT cart:{tenantA:cart42}:total
CLUSTER KEYSLOT cart:{tenantA:cart99}:items
```

The first two commands return the **same slot number**. The key for `cart99` has a different hash tag, so it is not guaranteed to share a slot with `cart42` (hash collisions are still possible since only 16,384 values exist).

There is no need to calculate exact slot numbers mentally from key names. Run `CLUSTER KEYSLOT` in test environments to verify both key construction and the active serializer.

### 2.3. Why Looking Only at Prefixes Is Insufficient

```text
cart:tenantA:cart42:items
cart:tenantA:cart42:total
```

Without a hash tag, Redis hashes the **entire key**. Different suffixes produce different hash inputs; the two keys can map to different slots. Sharing a "long common prefix" **is not a co-location mechanism**.

## 3. Hash Tag Rules: Curly Braces That Easily Mislead

Redis Cluster only uses the **substring inside a valid `{` and `}` pair** with non-empty content between them as the slot-hashing bytes. Not every string containing curly braces forms the hash tag the author intended.

### 3.1. Valid Examples

| Key | Portion Used for Hashing | Notes |
| --- | --- | --- |
| `cart:{tenantA:cart42}:items` | `tenantA:cart42` | Tagged per shopping cart |
| `cart:{tenantA:cart42}:total` | `tenantA:cart42` | Same slot as items |
| `payment:{tenantA:cart42}:summary` | `tenantA:cart42` | Different prefix, still same slot |
| `product:P42` | Full `product:P42` | No hash tag |
| `orders:{tenantB:order7}:status` | `tenantB:order7` | Tagged per order |

**As long as the tag matches, the rest of the keys can differ completely.** This helps group keys of one aggregate, and is also why overly broad tags must be avoided.

### 3.2. Cases to Avoid

```text
cart:{}:items
cart:{}:total
```

An empty tag **does not co-locate via an empty substring**; hashing uses the full key per Redis's hash tag rules. Never use `{}` as a "default hash tag."

```text
cart:{tenantA}:cart42:items
cart:{tenantA}:cart99:items
```

These two keys **share a slot** because both have tag `tenantA`. Yet they belong to **two different carts**. If a tenant has millions of carts, forcing the entire tenant into one slot destroys load distribution.

```text
cart:{tenantA:cart42}:items
cart:{tenantA:cart42:v2}:total
```

These two tags **do not match**; accidentally adding `v2` inside one tag breaks their same-slot guarantee. Include inside the tag only what defines the **multi-key operation boundary**; payload schema versions can stay outside the tag or inside the value if policy allows.

### 3.3. Multiple Curly Braces

Avoid constructing keys like:

```text
x:{tenantA}:y:{cart42}
x:{}:{tenantA:cart42}
x:{tenantA:{cart42}}:total
```

and guessing Redis will pick the braces "you meant." The parser picks a specific brace pair and behaves specially when the first pair is empty. **The safest convention** is **one single `{...}` pair** with a non-empty tag and normalized/escaped components. Write unit tests for key strings and integration tests with `CLUSTER KEYSLOT`.

### 3.4. Hash Tags Are Not a Security Mechanism

Do not place raw session tokens, personal data, secret keys, or user emails in hash tags if keys can appear in logs, metrics, or debugging output. Tags are **not ACLs** either; having tag `tenantA` does not ensure callers only access tenantA's data. Access checks must still happen in the application, and keys must be validated/encoded so brace/delimiter characters in inputs cannot alter key structure.

## 4. Which Commands Actually Require Same-Slot Keys?

Basic distinction:

- **One command on one key:** client routes to the shard owning that key's slot; no multi-slot coordination needed.
- **One command on multiple keys:** many Redis commands require participating keys to share the **same hash slot** on Redis Cluster.
- **Multiple commands in a transaction/script:** for atomic boundaries on Redis Cluster, accessed keys must stay within single-shard execution scope and obey command key rules.

### 4.1. Reference Table

| Operation | Example | Same-Slot Requirement on Redis Cluster |
| --- | --- | --- |
| `GET` / `SET ... EX` | `GET cart:{tag}:total` | Single key, routed by its slot |
| `HGETALL` / `HSET` on **one Redis Hash** | `HGETALL cart:{tag}:state` | Single hash key, no cross-key issue |
| Multi-key `MGET` | `MGET cart:{tag}:items cart:{tag}:total` | Keys in the command must share a slot |
| Multi-key `MSET` | `MSET cart:{tag}:items v1 cart:{tag}:total v2` | Keys in the command must share a slot |
| Multi-key `DEL` / `UNLINK` | `DEL cart:{tag}:items cart:{tag}:total` | Keys in the same command must satisfy slot rules |
| `RENAME` | Rename source key to destination key | Source and destination must share a slot in Cluster |
| Multi-key `MULTI/EXEC` | `SET items` + `SET total` | Involved keys must share a slot |
| `WATCH` + `MULTI/EXEC` | Watch and update multiple keys | Transaction/watch scope must fit one slot |
| Lua `EVAL` / Redis Functions | Read two keys, update two keys | Accessed keys must be declared and share a slot |
| Pipeline two independent `SET`s | `SET k1`, `SET k2` | Cluster-aware client can route each command, **no joint atomicity** |

**Client-level bulk APIs** sometimes split multi-key `GET`s into per-shard commands and merge results. That is a **client library feature**, not the server performing an atomic cross-slot `MGET`. Verify exact behavior on your Lettuce/Redisson/Spring Data Redis version.

### 4.2. Example of `MGET` and `CROSSSLOT`

Same-tag keys:

```redis
SET cart:{tenantA:cart42}:items "[P42,P99]" EX 120
SET cart:{tenantA:cart42}:total "250000" EX 120
MGET cart:{tenantA:cart42}:items cart:{tenantA:cart42}:total
```

In Cluster, `MGET` over two keys with the same tag **satisfies the same-slot requirement**. The two earlier `SET`s are still **two separate commands**, not a transaction; there is a window between them where another client could observe mismatched generations.

If you change the second key to:

```redis
MGET cart:{tenantA:cart42}:items cart:{tenantA:cart99}:total
```

the two different hash tags **do not guarantee the same slot**, typically returning `CROSSSLOT` when they map to different slots. Accidental hash collisions are not reliable design; use `CLUSTER KEYSLOT` to verify before running exercises.

## 5. Same Slot ≠ Consistent Version ≠ Atomic

This is the single most important takeaway when designing multi-key operations.

### 5.1. Same Slot Only Specifies Execution Location

Two keys:

```text
cart:{tenantA:cart42}:items
cart:{tenantA:cart42}:total
```

share a slot, yet if the application sends:

```redis
SET cart:{tenantA:cart42}:items "[P42,P99]" EX 120
SET cart:{tenantA:cart42}:total "250000" EX 120
```

they are **two commands**. Another client can read between them, especially under concurrency, pipelining, timeouts, or failover.

### 5.2. Pipelining Does Not Turn Multiple Commands into a Transaction

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis primary for slot
    participant B as Client B
    A->>R: SET items version v8
    B->>R: MGET items,total
    R-->>B: items v8, total v7
    A->>R: SET total version v8
    Note over R: Both keys share a slot, yet B can still see an intermediate state
```

Pipelining lets A send two commands quickly; it **does not block B from interleaving**. If business logic requires a consistent snapshot across both keys, choose a **single multi-key command** with matching semantics, a **transaction**, or a **script** on the same shard.

### 5.3. `MSET` Is One Command, but TTL Needs Separate Attention

```redis
MSET cart:{tenantA:cart42}:items "[P42,P99]" cart:{tenantA:cart42}:total "250000"
```

Because both keys share a slot, `MSET` can update them under **single-command server semantics**, eliminating the gap between two separate `SET`s. However, `MSET` lacks per-key `EX 120` options like `SET`; running `EXPIRE` separately afterward **no longer sets TTL atomically with values**.

If cached data needs both **synchronized values and TTLs** in one observable boundary, consider an appropriate script/transaction or **a single Redis Hash** for the aggregate, and test expiration semantics.

## 6. `MULTI/EXEC`: Sequential Execution Within One Slot

To update two same-slot keys with TTLs:

```redis
MULTI
SET cart:{tenantA:cart42}:items "[P42,P99]" EX 120
SET cart:{tenantA:cart42}:total "250000" EX 120
EXEC
```

When `EXEC` runs successfully on the shard owning the slot, Redis executes the transaction's commands **sequentially** without allowing other commands to interleave inside the EXEC block on that server.

### 6.1. What Transactions Guarantee and Do Not Guarantee

| Property | Guaranteed Solely by `MULTI/EXEC`? |
| --- | --- |
| Commands in EXEC are not interleaved with other commands on that server | Yes per Redis transaction semantics |
| Keys in Cluster can span multiple slots | **No** |
| All commands roll back if one fails at runtime | **No** |
| Redis transaction automatically joins a PostgreSQL transaction | **No** |
| An ACKed write on primary is durably saved on replicas | **Not automatically guaranteed** |
| Individual replies inside EXEC should be checked for errors | **Must be done** |

Redis transactions **do not provide general SQL-style rollback** for runtime command execution errors. If one command fails with a type error (`WRONGTYPE`), other commands can still run. Applications must inspect each reply inside `EXEC`, not just confirm no connection exception was thrown.

### 6.2. Why Same-Slot Matters in Redis Cluster

Commands in a transaction must execute semantically on **one shard**. Redis Cluster does not automatically run distributed two-phase commit across multiple primaries when you write `MULTI ... EXEC`. If two keys reside in different slots, **change key design**, narrow the aggregate boundary, or split the workflow with application-level consistency mechanisms.

Do not slap one shared tag across the whole system just to "fix all CROSSSLOT errors": that choice can funnel the entire workload into a single hot slot.

### 6.3. `WATCH`: Optimistic Concurrency on Same-Slot Keys

If you need to read first and update only if unchanged, use `WATCH` with `MULTI/EXEC`.

```text
WATCH cart:{tenantA:cart42}:total
oldTotal = GET cart:{tenantA:cart42}:total
newTotal = compute(oldTotal)
MULTI
SET cart:{tenantA:cart42}:total newTotal EX 120
EXEC
```

This is **client-flow pseudocode**; `compute(oldTotal)` runs on the client, not as a command typed into Redis CLI. `WATCH` and `EXEC` must use the **same connection/session**. If a watched key changes before EXEC, the transaction may be aborted; the client performs bounded retries or returns conflict.

Keys touched by the transaction in Redis Cluster must satisfy the same-slot requirement; `WATCH` does not create a global cross-shard lock. If logic requires reading/writing keys in different slots, redesign scope or coordination.

## 7. Lua/Redis Functions: Checking and Mutating Multiple Same-Slot Keys

Some scenarios need to **read old values, check conditions, and write multiple keys**. A pipelined `GET → SET` easily suffers lost updates; `WATCH` can work but adds round-trips and retries on contention. Lua scripts move small logic onto the Redis server to execute atomically per script semantics.

### 7.1. Educational Example: Maintaining an Invariant Across Two Same-Slot Keys

Suppose two cache keys illustrate available and reserved quantities:

```text
inventory:{tenantA:P42}:available
inventory:{tenantA:P42}:reserved
```

Both carry tag `tenantA:P42`. A request wants to move `quantity` units from `available` to `reserved` if sufficient stock exists.

If two commands are sent separately:

```redis
DECRBY inventory:{tenantA:P42}:available 2
INCRBY inventory:{tenantA:P42}:reserved 2
```

each command is individually atomic on Redis, yet **the pair is not automatically atomic**; another client may see an altered sum mid-update, or an error could occur after the first command.

Script:

```lua
-- KEYS[1] = inventory:{tenantA:P42}:available
-- KEYS[2] = inventory:{tenantA:P42}:reserved
-- ARGV[1] = quantity (positive integer)
-- ARGV[2] = TTL seconds (positive integer)

local qty = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])

if not qty or qty < 1 or qty % 1 ~= 0 then
    return redis.error_reply('invalid quantity')
end
if not ttl or ttl < 1 or ttl % 1 ~= 0 then
    return redis.error_reply('invalid ttl')
end

local availableRaw = redis.call('GET', KEYS[1])
local reservedRaw = redis.call('GET', KEYS[2]) or '0'
local available = tonumber(availableRaw)
local reserved = tonumber(reservedRaw)

if not available or not reserved then
    return redis.error_reply('inventory not initialized')
end
if available < qty then
    return 0 -- insufficient available stock in illustrative cache
end

redis.call('DECRBY', KEYS[1], qty)
redis.call('INCRBY', KEYS[2], qty)
redis.call('EXPIRE', KEYS[1], ttl)
redis.call('EXPIRE', KEYS[2], ttl)
return 1
```

This script shows **both keys must be passed in `KEYS[]` and placed in the same slot** so Redis Cluster can route/execute it. It prevents other Redis commands from interleaving during **read–check–write**, though only on one Redis primary and assuming valid schema.

**Important warning:** this example is purely for learning atomic operations in **Redis cache**, **not a design for order approval or real inventory deduction**. The inventory source of truth likely resides in a DB with transactions, oversell prevention, idempotency, and dedicated recovery procedures. Never treat Redis cache as the final authority merely because a script is atomic. If a script performs the first write and hits a runtime error later, Redis does not roll back automatically. Production must check data types, integer limits, error outcomes, and recovery models; use a single aggregate key or DB transactions where appropriate.

### 7.2. Calling `EVAL` and Key Boundaries

In clients/CLI, general syntax:

```text
EVAL "<lua-script>" 2
  inventory:{tenantA:P42}:available
  inventory:{tenantA:P42}:reserved
  2 120
```

This is a **line-wrapped syntax illustration for readability**, not a literal multi-line command to paste into CLI. The `2` after the script is the Redis key count. The two keys populate `KEYS[1]`, `KEYS[2]`; the final `2` and `120` are `ARGV[1]`, `ARGV[2]`.

Redis scripts/Functions must follow the rule of declaring keys they access. Do not dynamically construct arbitrary Redis keys inside Lua from random data and expect Cluster routing to still hold.

### 7.3. Atomicity Is Not Durability or Rollback

- Lua on a standard Redis server executes without interleaving other commands.
- **No automatic rollback** exists for Redis writes already applied if the script later hits a runtime error.
- Long scripts block the Redis event loop and increase p99 for **all other keys on that node**, not just the same hash slot.
- A script succeeding on the primary does not guarantee async replicas received or durably stored it prior to failover.
- If the source-of-truth DB already updated earlier, a cache script does not turn DB+Redis into a distributed transaction.

Keep Lua logic **small with predictable runtime**. Validate errors, timeouts, integer overflow, schema migrations, and idempotent retries.

## 8. Choosing Hash Tag Boundaries: Neither Too Narrow Nor Too Broad

Hash tags should represent the **set of keys that must participate together in multi-key operations**, typically a business aggregate. This is a **data modeling** decision, not mere string syntax.

### 8.1. Comparing Tag Scopes

| Tag Design | Example | Pros | Risks |
| --- | --- | --- | --- |
| Per cart | `{tenantA:cart42}` | Cart keys share one slot | Requires non-colliding scoped cart IDs |
| Per order | `{tenantA:order7}` | Scripts scoped to order aggregate | Multi-order queries require fan-out |
| Per product within tenant | `{tenantA:P42}` | Product price/metadata/inventory cache | Hot product can heat up one slot |
| Entire tenant | `{tenantA}` | All tenant keys share one slot | **Hot slot** for large tenants, loses distribution |
| Entire service | `{all-products}` | All keys share a slot, easy to avoid CROSSSLOT | **Defeats sharding**, creates bottleneck |
| No tag | Full key hashed | Generally more uniform key distribution | Multi-key atomicity on aggregates not guaranteed |

**Rule:** co-locate **only what strictly must operate together**, not everything potentially related in a query.

### 8.2. Hash Tags as a "Mini Partition Key"

```mermaid
flowchart TD
    REQ[Business operation] --> Q{Needs atomicity across multiple Redis keys?}
    Q -- No --> A[Prefer independently distributed keys]
    Q -- Yes --> B[Identify smallest aggregate]
    B --> C[Tag jointly by aggregate and tenant scope]
    C --> D[Verify with CLUSTER KEYSLOT]
    D --> E[Pick single command / MULTI / Lua]
    E --> F[Measure slot skew, memory, p99, and errors]
```

With 100,000 carts of 3 keys each, tagging by **cart ID** still distributes carts across many slots. Tagging by tenant forces all 100,000 carts of that tenant into one slot regardless of how many Redis primaries exist.

### 8.3. Do Not Forget Scope and Input Normalization

If two tenants both have `cart42`, tag `{cart42}` forces both key groups into the same slot. Sharing a slot does not mix data if full keys differ, yet it **unnecessarily hurts load balance** and invites missing-tenant key bugs.

Prefer:

```text
cart:{tenantA:cart42}:items
cart:{tenantA:cart42}:total

cart:{tenantB:cart42}:items
cart:{tenantB:cart42}:total
```

Tenant IDs and cart IDs must be validated/encoded before insertion into keys. If external inputs contain `{`, `}`, or arbitrary delimiters, hash parsing or key structure can break. For sensitive user IDs, use non-PII internal identifiers or policy-compliant stable hashes.

### 8.4. Where Should Versions Go?

If keys of the same aggregate still need to share a slot across a schema upgrade:

```text
cart:v2:{tenantA:cart42}:items
cart:v2:{tenantA:cart42}:total
```

Placing version `v2` **outside** the tag keeps them in the same slot. Putting the version inside **one tag while forgetting another key** triggers `CROSSSLOT`. Note that versioned keys also require cleanup/retention and handling races between old/new version pointers; hash tags do not automatically delete old versions.

## 9. Multi-Key Reads: Same-Slot Is Not Always Optimal

Suppose a homepage needs prices for 50 distinct products. Two strategies exist:

1. Attach `{homepage}` to all 50 products to run one `MGET`.
2. Leave each product in its natural slot and use a cluster-aware client for parallel `GET`s/slot batches.

Strategy 1 simplifies into one `MGET`, yet **funnels homepage traffic into one slot**. If the homepage is very hot on a multi-primary Redis cluster, this can turn one node into a bottleneck.

Strategy 2 incurs more fan-out/round-trips, yet distributes load and capacity better. In some clients, cross-slot bulk reads execute as **multiple commands across multiple nodes** without a cluster-wide atomic snapshot.

### 9.1. When Should You Co-locate?

Co-location makes sense when:

- Keys truly belong to **one small aggregate**.
- An operation needs to read/update **multiple keys with consistency constraints**.
- Key set size and traffic fit comfortably inside one slot.
- Overhead of scattering across nodes outweighs the benefits.

Do not co-locate merely because a UI batch finds it convenient to read together. A query can fetch from multiple aggregates **without requiring them in the same slot**.

### 9.2. One Redis Hash Instead of Multiple Keys?

Instead of:

```text
cart:{tenantA:cart42}:items
cart:{tenantA:cart42}:total
cart:{tenantA:cart42}:currency
```

you can use a single Redis Hash:

```redis
HSET cart:{tenantA:cart42}:state items "[P42,P99]" total "250000" currency "VND"
HGETALL cart:{tenantA:cart42}:state
EXPIRE cart:{tenantA:cart42}:state 120
```

Pros: multiple fields reside in one Redis key without cross-slot distribution, and one multi-field `HSET` updates them under single-command semantics. Cons:

- **Key-level** TTL may clash with per-field expiration needs; field-level expiration features depend on Redis/API version and must be verified before relying on them.
- An overly large Hash can cause hot keys or high serialization/mutation costs.
- `HGETALL` on a large Hash transfers unnecessary data; pick needed fields with `HMGET` where appropriate.
- Calling `HSET` followed by separate `EXPIRE` does not keep TTL atomic; use a script/transaction or suitable design.

**One aggregate key** is sometimes simpler than multiple tagged keys, trading off schema flexibility, partial updates, TTLs, and memory. No single layout fits every working set.

## 10. Redis Cluster Topology Changes: Same Slot Can Move Between Nodes

Hash tags keep keys in the **same slot**, not pinned to one Redis host forever. When Redis Cluster adds/removes primaries or reshards, **slots can migrate to another primary**.

```mermaid
sequenceDiagram
    participant C as Cluster-aware client
    participant A as Old primary
    participant B as New primary
    C->>A: MGET same-tag keys
    A-->>C: MOVED/ASK when slot changes owner or migrates
    C->>B: Retry/reroute per protocol
    B-->>C: Result or error to handle
```

### 10.1. `MOVED` and `ASK`

- `MOVED` typically requires clients to update slot routing to the new owner.
- `ASK` can occur while a slot is migrating and requires a targeted temporary redirect.
- Cluster-aware clients such as Lettuce/Jedis/Redisson (depending on version/config) handle these according to their capabilities.
- **Do not assume** a single-node Redis client works properly when cluster topology shifts.

Note: during resharding, commands can encounter transient errors or redirects; never assume "identical hash tags mean migration has no impact."

### 10.2. Transactions/Scripts Mid-Migration

If an operation must maintain atomicity:

1. Route all keys to the same slot and current owning shard.
2. Use a client supporting cluster routing, redirects, and transactions/scripts properly.
3. If a transaction/script fails during topology transfer, determine its outcome before retrying; never blindly repeat operations with side effects.
4. For non-idempotent operations, attach operation IDs or reconciliation at the proper consistency scope.
5. After topology changes, re-run integration tests for critical multi-key operations.

Do not assume retrying `INCRBY`, transferring quantities, or writing events is safe just because keys share a slot. **Atomic does not mean idempotent.**

## 11. Replication Lag and Authoritative Data Sources

Redis Cluster typically pairs primaries with replicas. Standard replication is **asynchronous**: a primary can ACK a write before replicas finish applying it. If the primary fails right then, the promoted replica can miss recent updates.

**Hash tags do not alter replication semantics.** Two same-slot keys:

- Can update atomically in one script on the primary.
- Are not guaranteed to appear on every replica immediately.
- Are not committed jointly with PostgreSQL.
- Do not automatically invalidate Caffeine L1 across JVMs at the same time.

### 11.1. Cache Value Race Example

```text
T1  Loader reads P42 v7 from slow origin/replica
T2  Writer commits P42 v8 to main database
T3  Cache invalidation runs
T4  Old loader completes and writes v7 to Redis
T5  Request gets cache hit v7
```

Same-slot tagged Redis keys **do not block stale loaders**. If business values need freshness, use sourceVersion, generation, compare-and-set/tombstones, or authoritative reads per contract.

For finances, access control, order confirmation, or inventory deduction, final decisions should use origin transactions. Cache is an **acceleration layer**, not a system of record made reliable solely by atomic Redis Lua.

### 11.2. Multi-Key Invalidation

When a DB commit alters multiple cache keys:

```text
product:{tenantA:P42}:view
product:{tenantA:P42}:price
product:{tenantA:P42}:summary
```

If they share a slot, you can use a single multi-key `DEL` or a script/transaction with proper atomic boundaries. However:

- DB commit and Redis DEL remain **two separate systems**.
- Invalidation events can be lost if published outside the DB transaction (consider transactional outbox).
- Caffeine L1 does not auto-delete upon Redis DEL.
- Lagging replicas may serve stale values if read policy allows it.
- Stale loaders can re-write old values without version guards.

Correctness must be evaluated across the **entire data path**, not just the Redis command.

## 12. Java Design: Building Tagged Cache Keys While Rejecting Arbitrary Input

An illustrative key builder scoped to **one cart within one tenant**:

```java
import java.util.Objects;

record CartRef(String tenantId, String cartId) {}

final class CartRedisKeys {
    private CartRedisKeys() {}

    private static String safePart(String part) {
        Objects.requireNonNull(part, "key component");
        if (!part.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid key component");
        }
        return part;
    }

    static String tag(CartRef ref) {
        return "{" + safePart(ref.tenantId()) + ":"
                   + safePart(ref.cartId()) + "}";
    }

    static String items(CartRef ref) {
        return "cart:" + tag(ref) + ":items";
    }

    static String total(CartRef ref) {
        return "cart:" + tag(ref) + ":total";
    }
}
```

This illustrates **safe ASCII-only IDs**, not a universal rule for arbitrary Unicode identifiers. If using UUIDs, delimiters, or other characters, enforce a consistent **canonical encoder** across all services rather than stripping characters ad hoc and causing collisions.

### 12.1. Testing Strings and Slots

```java
CartRef ref = new CartRef("tenantA", "cart42");

assertEquals("cart:{tenantA:cart42}:items",
             CartRedisKeys.items(ref));
assertEquals("cart:{tenantA:cart42}:total",
             CartRedisKeys.total(ref));
```

**String unit tests** only verify the key builder. **Redis Cluster integration tests** must call `CLUSTER KEYSLOT` on both keys and assert equality, because key builders or serializers may change.

### 12.2. Cache Keys Must Include Business Scope

If a value varies by tenant, currency, locale, user permission, or schema, never omit those factors from the **full cache key** just to share a hash tag. Put the co-location partition inside the tag and the value-differentiating parts outside the tag:

```text
price:v3:{tenantA:P42}:VND
price:v3:{tenantA:P42}:USD
```

Both keys share a slot while keeping cache values distinct by currency. Yet if all currencies of a hot product generate massive traffic, that slot can still run hot. **Correctness and distribution must be balanced together.**

## 13. Spring Data Redis: Reading Multiple Same-Slot Keys

An example using `StringRedisTemplate` for JSON/application-formatted string data:

```java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class CartCacheReader {
    private final StringRedisTemplate redis;

    public CartCacheReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public List<String> readCartParts(CartRef ref) {
        String items = CartRedisKeys.items(ref);
        String total = CartRedisKeys.total(ref);

        // Must ensure both keys map to the same hash slot.
        return redis.opsForValue().multiGet(List.of(items, total));
    }
}
```

Here `multiGet` can translate to a single Redis `MGET` if client/backend support it and keys share a slot. The returned list aligns with the key order per API; missing entries usually yield `null` at their index, though serialization and exact provider/version behavior must be verified.

**Never infer from `null` that the entity does not exist in the database**: it could be a cache miss, TTL, eviction, invalidation, Redis error, or payload parse failure. Negative caching policy must be defined separately.

### 13.1. Why Not Build an Arbitrary `multiGet` API for Any IDs?

If `multiGet` receives product keys with **different tags**, Redis Cluster behavior depends on the client:

- Redis server rejects cross-slot multi-key commands per command rules.
- Some cluster-aware clients split the call into multiple per-slot GET/MGETs and assemble results.
- Merged results from multiple nodes **are not an atomically consistent snapshot**.

State contracts clearly in API names: `readSameCartParts(ref)` requires same-slot; `readProducts(ids)` may fan out and accept eventual consistency. Never silently change a contract via hidden optimizations.

### 13.2. `Spring Cache` and Prefixes

With `@Cacheable` and `RedisCacheManager`, actual Redis key names may include **cacheName prefixes**, e.g.:

```text
cartItems::cart:{tenantA:cart42}:items
cartTotals::cart:{tenantA:cart42}:total
```

If both full keys genuinely contain the **exact same valid hash tag**, differing prefixes outside the curly braces do not alter hash input. Only assume this after **verifying key serializers and prefixes against real Redis**.

Spring Cache annotations do not create multi-key transactions; two independent `@Cacheable` method calls do not merge into one `MGET`/`MULTI`. For multi-key operations, use an explicit `RedisTemplate`/script/adapter instead of expecting interceptors to create atomicity.

### 13.3. Calling Lua via Spring Data Redis

Abbreviated example invoking the earlier script:

```java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

DefaultRedisScript<Long> script = new DefaultRedisScript<>();
script.setScriptText(luaTextFromTrustedApplicationSource);
script.setResultType(Long.class);

Long result = redisTemplate.execute(
    script,
    List.of(
        "inventory:{tenantA:P42}:available",
        "inventory:{tenantA:P42}:reserved"
    ),
    "2", "120"
);
```

This is a **service-internal snippet**, not a complete Java class: `redisTemplate` is an injected `StringRedisTemplate`, `luaTextFromTrustedApplicationSource` is fixed trusted application script text (never accept arbitrary user Lua). `result` per the script is `1` if applied, `0` if insufficient, while exceptions/timeouts require dedicated handling.

This operation **must not** be implemented by calling `@Cacheable` to read available and `@CachePut` to write reserved while assuming they run atomically.

### 13.4. Lettuce/Cluster Client Integration

Lettuce provides Redis Cluster connections/APIs and client libraries capable of slot hashing, routing, and redirect handling. For multi-key operations:

1. Construct **full Redis keys** via the same serializer/key builder.
2. Verify same-slot via `CLUSTER KEYSLOT` in integration tests.
3. Confirm the library dispatches the command/script/transaction to the right owner in your version.
4. Test resharding/redirects and network failures; verify outcomes/retries.
5. Do not split a transaction across multiple calls on different connections via connection pooling.

Never write `hash % nodeCount` as a "Redis Cluster router": Cluster partitions slots and moves owners; node count is not a hash input.

## 14. Caffeine L1 and Redis L2: Hash Tags Do Not Solve Local Invalidation

In a two-tier setup:

```text
Client
   ↓
Caffeine L1 (per JVM)
   ↓ miss
Redis Cluster L2 (routed by hash slot/tag)
   ↓ miss
Database / authoritative source
```

Hash tags only matter when **Redis Cluster chooses key placement**. Requests hitting Caffeine L1 never execute Redis commands, so L2 co-location does not directly speed up L1 hits.

### 14.1. Same Slot, Yet JVMs Can Still Differ on Versions

Suppose P42 changes:

```text
JVM A L1: P42 v7
Redis L2: P42 v8
JVM B L1: P42 v8
DB:       P42 v8
```

An atomic invalidation command on Redis L2 does not force JVM A to drop v7. L1 TTLs, invalidation events, read version checks, or bypasses for strict freshness flows are still needed.

### 14.2. If Co-location Causes a Hot Slot, Can L1 Help?

It can lower Redis QPS for hot keys if Caffeine L1 hit rate is high. However:

- Each JVM consumes extra heap for local copies.
- Invalidation/freshness guards are needed to avoid serving stale data.
- Simultaneous cold starts can overload Redis/DB.
- Each JVM coalesces loads only locally per API/provider.

Thus L1 is a **trade-off**, not a license to cram everything into one Redis hash tag.

## 15. Hot Slot: The Highest Cost of Overly Broad Hash Tags

Suppose Redis Cluster has four primaries serving 8,000 RPS. One large tenant accounts for 5,000 RPS. If every key of that tenant carries tag `{tenantA}`, **all 5,000 RPS map to one slot**, hitting one owning primary.

```text
Total traffic = 8,000 RPS
Tenant A = 5,000 RPS
Remaining tenants = 3,000 RPS

Tenant-wide tag:
  Slot for {tenantA} takes at least 5,000 RPS
  (plus any other keys colliding into that slot)
```

This is a hypothetical example, not a real Redis benchmark. Yet it shows **adding shards never splits a hot slot**. Migrating that slot from primary A to B merely shifts the hotspot to another node rather than dispersing it.

### 15.1. How to Measure Slot Skew

| Metric | Analysis |
| --- | --- |
| Redis commands/s per primary | Which node handles disproportionate load? |
| CPU, network, event-loop latency | Is one primary a bottleneck? |
| Memory/evictions per node | Is one node full while the cluster has spare RAM? |
| Hot keys / sampled access patterns | Which key or key group drives traffic? |
| Slot ownership | Which primary currently owns those slots/keys? |
| Hash tag distribution | Are tags too broad or skewed to one aggregate? |
| API p95/p99 and origin QPS | Is a hot slot slowing down or timing out downstream? |

Redis provides monitoring commands/slot info, yet never run `KEYS *` in production to analyze hot/cold keys. Use bounded-cardinality telemetry/cache adapters, sampling, and cluster provider observability.

### 15.2. Tag by Aggregate Instead of Tenant

Replace:

```text
cart:{tenantA}:cart42:items
cart:{tenantA}:cart99:items
```

with:

```text
cart:{tenantA:cart42}:items
cart:{tenantA:cart99}:items
```

Different carts are no longer forced into the same slot, while operations **within each cart** remain co-located. Note that **two different tags can still collide into the same slot** since Redis only has 16,384 slots. The aim is avoiding **forced single-slot collapse**, not guaranteeing each cart gets a private slot.

### 15.3. What About a Single Hot Aggregate?

If cart42 itself is extremely hot and its keys must share a slot for atomic updates, resharding alone cannot spread it. Options to weigh:

- Consolidate cart data into one smaller Redis Hash/aggregate to cut round-trips.
- Offload reads to local caches where freshness allows.
- Separate stale-tolerant read models from write state, keeping analytical queries off the transactional slot.
- Move business invariants to appropriate DB transactions/single writers rather than binding everything in Redis.
- Apply rate limits/bulkheads and optimize scripts so they do not block the node.

**Never split an atomic invariant across multiple slots just for throughput** without an alternative consistency protocol.

## 16. Multiple Keys vs. One Aggregate Key?

### 16.1. Multiple Same-Tag Keys

Fits when:

- Parts have distinct TTLs or access patterns.
- Multi-key operations genuinely require same-slot execution.
- Aggregate stays small enough not to overwhelm a shard.
- Per-key memory and invalidation granularity are useful.

Downsides: more keys/metadata, must keep hash tags aligned across all code paths, and may need transactions/scripts for synchronization.

### 16.2. One Aggregate Key

Fits when:

- Requests normally read/write the whole set together.
- A single `SET ... EX` or multi-field `HSET` suffices.
- Reducing cross-slot complexity and round-trips matters.

Downsides: larger values, small updates force deserializing/rewriting (for String/JSON), key-level TTL only, contention on a single hot key, and hot-shard risk.

### 16.3. Versioned Pointer Model

Another design to prevent clients from reading half-new/half-old state:

```text
aggregate:{tenantA:cart42}:v8:items
aggregate:{tenantA:cart42}:v8:total
aggregate:{tenantA:cart42}:currentVersion
```

The writer creates the v8 keys, confirms readiness, then swaps `currentVersion` **last** with an appropriate operation. Readers fetch the version first, then the versioned data, optionally re-checking version if needed.

This can improve read consistency in specific models, yet:

- Readers must still handle timeouts/missing keys and version shifts between reads.
- Old keys need TTL/GC; pointers must never reference expired data.
- Atomic publish and monotonic version rules are needed so slow writers never revert pointers.
- Same-tag only ensures same-slot; versioned pointers **do not create atomic DB–Redis transactions**.

Do not assume this pattern is a silver bullet; test read paths and failure handling thoroughly.

## 17. Broken Connections, Ambiguous Outcomes, and Retries

Suppose a client runs a Lua script shifting quantities in Redis, and the connection drops **before the reply arrives**. At least two possibilities exist:

1. The script never ran.
2. The script ran, and the reply was lost.

If the client retries unconditionally, the **quantity transfer can apply twice**. Both keys sharing a slot and the script being atomic do not make the operation **idempotent**.

### 17.1. How to Handle It

- For `SET` with identical value/version, retries may be content-safe, yet TTL extensions and overwriting newer versions must still be considered.
- For `INCR/DECR` or transfers of funds/quantities, **operation IDs**, deduplication, or authoritative reconciliation are required.
- For atomic dedup, the `processed:operationId` marker and mutated keys must reside within **one shard/script scope** or be handled at the DB/app tier.
- Retain dedup records long enough for the retry/replay window; never purge them prematurely.
- Handle `MOVED/ASK`, command timeouts, and replica failover outcomes as **known-success, known-failure, unknown**.

### 17.2. Do Not Pick an Arbitrary Operation ID as a Shared Hash Tag

If mutated keys belong to cart42 while `processed:{operation-123}` is tagged by operation ID, it may land in a different slot than the cart. Instead, place the dedup marker **under the same aggregate tag**, e.g.:

```text
cart:{tenantA:cart42}:items
cart:{tenantA:cart42}:total
cart:{tenantA:cart42}:processed:op123
```

Note that dedup keys grow with operations; TTLs, memory caps, or durable DB audit trails are needed. If one operation spans **two aggregates with different tags**, you cannot force both into one Redis shard transaction via an operation ID; use distributed workflows/compensation and an appropriate authoritative store.

## 18. Observing Operations and Testing Redis Cluster

### 18.1. Test Matrix

| Case | How to Test in Test Environment | Expectation |
| --- | --- | --- |
| Two keys with same tag | `CLUSTER KEYSLOT` both keys | Same slot |
| Two keys with same prefix, no tag | `CLUSTER KEYSLOT` each key | No same-slot guarantee |
| Different tags | Create multiple pairs across slots | Cross-slot multi-key rejected or client-split per contract |
| Empty tag | Compare `CLUSTER KEYSLOT` of two full keys with `{}` | Do not infer `{}` forces co-location |
| `MGET` two same-slot keys | Read items+total | Valid command; verify ordering/values |
| `MSET` same slot | Update two keys | Single command with multi-key update semantics |
| Pipeline two `SET`s | Inject client B reading between commands | Intermediate state can be observed |
| `MULTI/EXEC` same slot | Update values/TTLs | No interleaving inside EXEC; verify replies |
| Runtime error in transaction | `WRONGTYPE` on one command | Do not assume other writes roll back |
| Lua script same slot | Reserve demo | No interleaving; clear 0/1/error outcome |
| Lua script different slots | Alter second key's tag | Rejected per cross-slot constraint |
| Spring RedisTemplate | `multiGet` on key builder | Full keys serialized and routed cleanly |
| Spring RedisCacheManager prefix | Inspect full Redis keys | Tag intact, uncorrupted by serializer |
| Hot tenant tag | Load test many carts sharing `{tenantA}` | Single hot slot, p99/node load rises |
| Hot aggregate tag | Concentrate traffic on cart42 | Measure shard ceiling and fallback |
| Reshard | Migrate slot with test keys | Client handles `MOVED/ASK`, routing intact |
| Primary failover | Kill primary in test | Retry/recovery plan and stale version match contract |
| Redis L2 + Caffeine L1 | DB changes v7→v8 | L1 is not auto-invalidated by Redis scripts |
| TTL and expired keys | Key expires between requests | Missing result never treated as absent at origin |
| Unknown outcome | Drop connection after sending script | Non-idempotent script never retried blindly |

Never run `FLUSHALL`, slot moves, primary shutdowns, or fault injection arbitrarily in production. Use authorized test namespaces/clusters with rollback and representative traffic.

### 18.2. Easy-to-Reproduce `CROSSSLOT` Exercise

In a test Redis Cluster:

```redis
SET order:{tenantA:order1}:state "OPEN"
SET order:{tenantA:order1}:total "500000"
CLUSTER KEYSLOT order:{tenantA:order1}:state
CLUSTER KEYSLOT order:{tenantA:order1}:total
MGET order:{tenantA:order1}:state order:{tenantA:order1}:total
```

Then change one key:

```redis
CLUSTER KEYSLOT order:{tenantA:order2}:total
MGET order:{tenantA:order1}:state order:{tenantA:order2}:total
```

**Answer:** the `order1` pair shares a tag so they share a slot; `order1` and `order2` have no same-slot guarantee. Pick two keys that actually hash to different slots on the test cluster to deterministically reproduce `CROSSSLOT` rather than hitting an accidental hash collision.

### 18.3. Measuring Balance Before and After Changing Tags

A comparison experiment:

| Key Version | Tag Distribution | Load Distribution Expectation |
| --- | --- | --- |
| A | `cart:{tenantA}:cartId:items` | All of tenantA in one slot, hotspot risk |
| B | `cart:{tenantA:cartId}:items` | Carts distribute across multiple slots |
| C | No tag | Distributed by full key; one cart's keys may scatter |

Run the same data/traffic workload, measuring throughput, Redis CPU and p95/p99 per primary, network, memory, and errors. Do not conclude B is strictly better in every respect: if business logic required tenant-wide atomic operations, B won't satisfy that; business boundaries or coordination must change.

## 19. Runbook When Receiving `CROSSSLOT` in Production

**Step 1 — Capture exact command and real key list.** Do not stop at logical keys prior to prefixing/serialization; inspect full post-serialization keys safely without logging PII.

**Step 2 — Determine whether multi-key is truly required.** If only independent `GET`s are needed, split by slot and aggregate results; if a transaction is required, you cannot split and keep atomicity.

**Step 3 — Inspect hash tags.** Run `CLUSTER KEYSLOT` on representative test keys; look for empty tags, mismatched versions, missing tenants, casing differences, or delimiter issues.

**Step 4 — Decide between changing key design or API.** Co-locate with a shared tag only for aggregates needing same-slot; or collapse into a single Redis Hash/aggregate key where appropriate.

**Step 5 — Test consistency.** Exercise concurrent clients, transaction runtime errors, stale loaders after invalidation, post-timeout retries, and replica lag; do not simply re-run `MGET`, see no error, and call it done.

**Step 6 — Check load distribution impact.** After changing tags, monitor hot slots, per-primary CPU/RPS, memory/evictions, and p99 latency; never fix CROSSSLOT with a service-wide tag.

**Step 7 — Roll out via versioned keys.** Changing key layout is a schema migration; it can cause widespread cache misses, stale legacy keys, or DB QPS spikes. Use canaries, dual-read/dual-write only with clear version protocols and cleanup, or controlled rollouts.

## 20. Common Mistakes

**Mistake 1: "Keys sharing a prefix share a hash slot."** Without a hash tag, Redis hashes the full key; differing suffixes can map to different slots.

**Mistake 2: "Two same-slot keys mean two update commands are atomic."** Same-slot is only placement; two separate `SET`s can still interleave.

**Mistake 3: "Pipelining multiple commands is like `MULTI/EXEC`."** Pipelining reduces RTT; it does not provide transactions/rollbacks.

**Mistake 4: "Cross-slot `MGET` always works because the client is cluster-aware."** The server enforces same-slot limits; clients may split calls, losing atomic snapshots.

**Mistake 5: "One tenant-wide hash tag is easiest and cost-free."** It can dump an entire tenant into one slot and create a hot primary.

**Mistake 6: "Adding Redis primaries splits a hot hash slot across nodes."** One slot has one primary owner at a time; adding primaries does not split one slot's load.

**Mistake 7: "Different tags definitely land in different slots."** Only 16,384 slots exist; distinct tags can collide. Never design assuming zero collision.

**Mistake 8: "`{}` is a valid shared tag for all keys."** Empty tags provide no co-location like non-empty tags.

**Mistake 9: "`MULTI/EXEC` rolls back all changes if one command errors."** Redis transactions do not roll back earlier succeeded writes on runtime errors.

**Mistake 10: "Lua scripts are atomic, so retrying after timeout is always safe."** Atomic is not idempotent; the script may have run while the reply was lost.

**Mistake 11: "Hash tags solve reading latest data after failover."** Replication lag, primary ACKs, and DB commits can still cause staleness.

**Mistake 12: "Redis DEL of same-slot keys clears all Caffeine L1s."** Caffeine in each JVM is an independent local cache requiring its own version/invalidation policy.

**Mistake 13: "Adding hash tags to live keys doesn't impact traffic."** Changing full keys causes misses, origin reloads, and legacy key cleanup needs.

**Mistake 14: "Tags are just strings; input validation is unnecessary."** Unsanitized braces/identifiers can alter hash inputs and create logic or security flaws.

**Mistake 15: "Same slot implies same tenant, so permissions are safe."** Redis slots are not access-control boundaries; authorization belongs to the application.

**Mistake 16: "One Redis Hash beats multi-key in every case."** Huge hashes, TTL granularity, and hot keys still carry trade-offs.

## 21. Self-Check Questions

**Question 1.** How many hash slots does Redis Cluster have, and why doesn't slot count equal node count?

*Hint:* There are 16,384 slots; nodes own sets of slots, and ownership shifts during resharding.

**Question 2.** Are `cart:{tenantA:cart42}:items` and `cart:{tenantA:cart42}:total` guaranteed to share a slot?

*Hint:* Yes, because the hash inputs inside their tags match identically.

**Question 3.** Are `cart:tenantA:cart42:items` and `cart:tenantA:cart42:total` guaranteed to share a slot?

*Hint:* No. Without a tag, the entire key is hashed.

**Question 4.** Two same-slot keys are updated via two pipelined `SET`s. Can another client read an intermediate state?

*Hint:* Yes. Same-slot and pipelining do not make them an atomic group.

**Question 5.** What is the benefit of `MSET` on two same-slot keys, and what is the TTL risk?

*Hint:* One multi-key command updates both together; lacking per-key EX options like SET, TTL requires additional design.

**Question 6.** When should you pick `MULTI/EXEC` or Lua over pipelining?

*Hint:* When commands must execute sequentially without interleaving, or read–check–write logic must run atomically on Redis.

**Question 7.** Why can tag `{tenantA}` across all of tenantA's carts break horizontal scaling?

*Hint:* All tenant keys map to one slot; a single primary must absorb that slot's traffic.

**Question 8.** Can two different tags still end up in the same slot?

*Hint:* Yes, modulo 16,384 hashing has collisions. Only identical tags guarantee syntactic co-location.

**Question 9.** A Redis script transfers two same-slot counters successfully on the primary—does that mean PostgreSQL committed and replicas received the update?

*Hint:* No. Redis atomicity is neither a distributed DB transaction nor synchronous replication.

**Question 10.** A client times out calling a non-idempotent Lua script. Should it retry unconditionally?

*Hint:* No; the script may have run while the reply was lost; deduplication/reconciliation is needed.

**Question 11.** When adding version `v2` to keys, should it go outside or inside the tag so two keys of an aggregate stay in the same slot?

*Hint:* Keep the same tag, e.g., `cart:v2:{tenantA:cart42}:items` and `...:total`.

**Question 12.** You need to read 50 products not sharing an aggregate. Should you force all keys into `{homepage}` to run one MGET?

*Hint:* Not by default. Consider per-slot scatter/gather and load balance; force same-tag only if atomicity is truly needed.

**Question 13.** Why doesn't Spring `@Cacheable` on two methods ensure they are read atomically in Redis Cluster?

*Hint:* Two independent method lookups; explicit multi-key/transaction/script adapters are required.

**Question 14.** During Redis Cluster resharding, what does sharing a hash tag still guarantee? What does it not guarantee?

*Hint:* Keys remain in the same slot; the owning node can change, triggering MOVED/ASK/timeouts.

**Question 15.** Why doesn't `DEL` of same-slot keys after DB commit stop Caffeine L1 from returning v7?

*Hint:* L1 is a local cache that does not automatically receive Redis invalidations; TTL/event/version policies are needed.

## Key Takeaways

**Hash tags `{...}` let Redis keys of the same aggregate hash by a shared substring and therefore reside in the same hash slot.** It is a **co-location** tool for multi-key operations requiring same-slot placement such as `MGET/MSET`, `MULTI/EXEC`, `WATCH`, and Lua/Redis Functions within Redis Cluster limits. **Same-slot does not mean multiple commands are automatically atomic**: pipelining still allows interleaving; atomicity requires choosing **a single multi-key command, transaction, or script** with matching semantics.

In **DATA_CACHING**, design tags around the **smallest aggregate genuinely needing joint operations**, usually with normalized tenant/entity IDs; avoid tenant-wide or service-wide tags that create **hot slots** and waste sharding capacity. Verify full post-serializer Redis keys, `CLUSTER KEYSLOT`, cross-slot errors, `MOVED/ASK`, p95/p99, memory/evictions, loader QPS, and retries. Hash tags do not create strong consistency with databases, fix replication lag, or invalidate Caffeine L1s. Success means **correct semantics, correct keys, balanced load distribution, and version-accurate responses**—not merely eliminating `CROSSSLOT` errors.
