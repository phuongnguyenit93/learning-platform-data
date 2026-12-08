# Data Sharding and the Hash Slot Model

## 1. The Problem: Why Doesn't Redis Cluster Partition Keys Directly by Machine Count?

In the Redis standalone model, a single Redis primary holds all keys of a logical database. When the number of keys, RAM capacity, network bandwidth, or commands per second exceeds the limits of one node, vertical scaling only helps up to a point. **Redis Cluster** addresses horizontal scaling needs by **sharding data** across multiple primaries and using replicas to increase service continuity when a node fails.

Imagine a Java system managing products, shopping carts, and view counts:

~~~text
product:1001  -> product details
product:1002  -> product details
cart:user42   -> shopping cart
cart:user43   -> shopping cart
views:1001    -> counter
~~~

If the application partitions keys itself using **hash(key) % 3** across three machines A/B/C, then when a fourth machine is added, many keys change destinations because the modulo divisor changes. A live system would have to migrate data and coordinate routing simultaneously, which is very error-prone.

Redis Cluster places **a stable intermediate layer** between keys and nodes:

~~~text
Key -> Deterministic hash function -> Hash slot (0..16383) -> Primary owning the slot
~~~

Instead of taking the modulo of the machine count, Redis Cluster has **16,384 fixed hash slots**. A slot is the unit of routing and data migration, while the number of primaries can change over time. When adding or removing a primary, the cluster typically only needs to **transfer ownership of some slots**, rather than changing the routing algorithm for all keys.

~~~mermaid
flowchart LR
    A["Redis Key"] --> B["CRC16(key or hash tag)"]
    B --> C["Hash slot 0..16383"]
    C --> D["Slot → primary map"]
    D --> E["Primary A"]
    D --> F["Primary B"]
    D --> G["Primary C"]
    E --> H["Replica of A"]
    F --> I["Replica of B"]
    G --> J["Replica of C"]
~~~

**A hash slot is not a Redis key, not a logical database, and not a physical machine.** One primary can own thousands of slots; one slot can contain many keys; a Redis key always belongs to exactly **one slot at a time** according to the hash algorithm.

### Learning Objectives

After studying this lesson, you can:

1. Explain the **key → hash slot → primary/replica** mapping layer and its benefits during resharding.
2. Calculate the principle of **CRC16/XMODEM modulo 16384** and identify keys with a **hash tag**.
3. Use **CLUSTER KEYSLOT, CLUSTER SHARDS, CLUSTER SLOTS, CLUSTER NODES** to observe topology.
4. Design key names so that **a multi-key business operation** can reside in the same slot without causing excessive hot slots.
5. Distinguish **distributed single-key commands** from **multi-key commands requiring the same slot**, MULTI/EXEC, and Lua.
6. Understand the flow of **MOVED, ASK**, slot migration, failover, and their impact on pipelines and Java clients.
7. Set up a six-node Redis Cluster in a lab, test redirects, and inspect slot structure.
8. Identify limitations: **Cluster does not split a single large key across multiple primaries, does not automatically create cross-slot transactions, and does not replace persistence/backups**.

## 2. Components of Redis Cluster

### 2.1. Primary, Replica, and Slot

A Redis Cluster typically has multiple **primaries** (older documentation/tool output sometimes calls them *masters*). Each primary manages a set of hash slots. **Replicas** replicate the state of a primary to serve availability/failover; a replica does not independently receive a separate portion of slots while acting as a replica of that primary.

Example of a cluster with three primaries, each with one replica:

| Node | Role | Owned hash slots (example) |
| --- | --- | --- |
| A | Primary | **0–5460** |
| B | Primary | **5461–10922** |
| C | Primary | **10923–16383** |
| A1 | Replica of A | Follows A's state |
| B1 | Replica of B | Follows B's state |
| C1 | Replica of C | Follows C's state |

The ranges above are **a common illustrative split** when creating a new cluster. Redis Cluster does not require three primaries to keep those exact three ranges forever; after rebalancing, a primary can own multiple non-contiguous slot ranges.

~~~mermaid
flowchart TB
    subgraph S["16,384 hash slots — one logical space"]
       A["Slots 0–5460"] 
       B["Slots 5461–10922"]
       C["Slots 10923–16383"]
    end
    A --> P1["Primary A"]
    B --> P2["Primary B"]
    C --> P3["Primary C"]
    P1 --> R1["Replica A1"]
    P2 --> R2["Replica B1"]
    P3 --> R3["Replica C1"]
~~~

Redis Cluster does not automatically replicate every key to **all primaries**. Keys in slots owned by A are stored on A and typically replicated to A's replicas, **not** to primaries B/C as shared data.

### 2.2. Stable Slot ID, Changing Owner

A key like **cart:{user42}:items** always maps to the same slot as long as the key name does not change and Redis Cluster's hash algorithm does not change. If that slot moves from A to C during resharding, **the slot ID does not change**, but **the node the client routes to will change**.

That is the major difference compared to sharding by directly dividing by the number of primaries:

~~~text
Before reshard:
cart:{user42}:items -> slot 7854 -> Primary B

After reshard:
cart:{user42}:items -> slot 7854 -> Primary C
~~~

**7854 is only an illustrative slot number**, not the actual CRC16 result for the key above. To find the real number, use **CLUSTER KEYSLOT** in a cluster lab.

### 2.3. The Slot Map Is Not a Per-Key DNS System

Applications do not need to ask a node "where is key X?" for every GET. A Redis Cluster client can maintain a **slot map** (a slot → node mapping table). For each command:

1. The client computes the slot from **the bytes of the key name**.
2. Looks up the primary currently managing the slot in the topology table.
3. Sends the command to the right node/connection.
4. When the topology changes, receives a redirect or proactively refreshes the table.

This reduces round trips compared to querying a central metadata server before every operation.

### 2.4. Cluster Bus and Client Port

Redis Cluster nodes exchange cluster structure information, node status, and failover coordination over the **cluster bus**, separate from the port applications use to send RESP commands. In traditional deployments, the cluster bus port is usually **client port + 10000**, though it can be explicitly configured.

For example, if a node uses client port **7000**, the cluster bus is typically at **17000**. Firewalls/container networking must allow both client traffic and the corresponding cluster bus communication. If you open the Redis client port but block the cluster bus, nodes may fail to form a cluster or maintain state awareness as expected.

### 2.5. Cluster Availability Does Not Equal Absolute Durability

Replicas allow the Cluster to handle certain situations where a primary loses connectivity. However, replication is usually **asynchronous**, so writes that have not yet reached the promoted replica can be lost. Redis Cluster does not automatically persist every command that returned OK across multiple disks just because replicas exist.

You must still design **RDB/AOF, backups, retry/idempotency, reconciliation mechanisms**, and RPO/RTO policies. If Redis holds financial data or critical transactions, evaluate an authoritative source of truth/transaction outside Redis rather than treating slot replication as a zero-data-loss guarantee.

## 3. The Formula for Mapping Keys to 16,384 Hash Slots

### 3.1. Standard Algorithm

Redis Cluster uses the **CRC16/XMODEM** function modulo **16384**:

\[
\operatorname{slot}(key)=\operatorname{CRC16}_{XMODEM}(key)\bmod 16384
\]

Since \(16384=2^{14}\), this can be equivalently expressed as:

\[
\operatorname{slot}(key)=\operatorname{CRC16}_{XMODEM}(key)\mathbin{\&}0x3FFF
\]

CRC16/XMODEM uses polynomial **0x1021** and initial value **0x0000**. The input is **the byte sequence of the key name**, not Java **String.hashCode()**, not CRC32, and not a Java object hash.

~~~text
UTF-8 bytes or bytes sent by the codec to Redis
    -> CRC16/XMODEM
    -> modulo 16384
    -> integer slot ID 0..16383
~~~

The specific number of nodes **does not appear in the formula**. Whether there are 3 or 30 primaries, the same slot space 0..16383 is used. Which primary owns a slot is determined by cluster metadata, not inferred via **slot % primary count**.

### 3.2. Computed by Bytes, Not Character Count

A key name in Redis is essentially byte data. Two pieces of software seeing the same displayed string "người-dùng" but using different **codecs**, Unicode normalization, or encodings can produce different byte sequences and therefore **different keys/slots**.

In Java:

- Standardize the key codec (usually **UTF-8**) across all clients.
- Do not accidentally introduce sharding bugs by hashing an unstable **Object.toString()** format.
- Avoid using an incompatible CRC16 implementation (e.g., CRC-CCITT with a different initial value) and computing the wrong slot.
- Pay attention to Spring Data Redis/Lettuce serializers when working with keys containing curly braces in hash tags.

### 3.3. Direct Verification on Redis Cluster

~~~bash
# Run on a node with cluster mode enabled.
redis-cli -p 7000 CLUSTER KEYSLOT "user:42"
redis-cli -p 7000 CLUSTER KEYSLOT "cart:{user42}:items"
redis-cli -p 7000 CLUSTER KEYSLOT "cart:{user42}:version"
~~~

The two keys with **{user42}** will yield **the same slot**. The key **user:42** may yield a different slot. Exact results must be read from the command; do not assign numeric values before actually computing or measuring them.

On a standalone Redis instance without Cluster enabled, **CLUSTER KEYSLOT** may report **ERR This instance has cluster support disabled**. That indicates you are not connected to the right lab environment, not that the slot algorithm is broken.

### 3.4. Hash Slot Distribution Does Not Guarantee Even RAM/CPU Distribution

CRC16 helps scatter sufficiently diverse **key names** across the slot space, but slots can differ drastically in:

- Number of existing keys.
- Value size (a 2 MB String differs from a few-byte counter).
- Requests/second hitting that key.
- Command cost: a small GET differs from a large ZRANGE, a long Lua script, or a module query.
- Proportion of keys with TTL, hot keys, and replication traffic.

Distributing **nearly equal slot counts** does not guarantee nearly equal **CPU/RAM/QPS**. In operations, you must measure actual load per node and per key group.

## 4. Hash Tags: Intentionally Placing Multiple Keys in the Same Slot

### 4.1. The Curly Braces Rule

Redis Cluster has an important exception: if a key name contains a **non-empty hash tag** enclosed by **{...}** according to Redis's parser rules, Redis computes CRC16 only on the portion **inside the braces**, not the entire key.

~~~text
cart:{user42}:items     -> hashes "user42"
cart:{user42}:version   -> hashes "user42"
cart:{user43}:items     -> hashes "user43"
~~~

Therefore:

\[
\operatorname{slot}(\text{cart:\{user42\}:items})
=\operatorname{slot}(\text{cart:\{user42\}:version})
\]

Hash tags are useful when a Redis operation needs to process **multiple keys simultaneously**. This is a data-placement mechanism, not an automatic atomic transaction.

### 4.2. Which Pair of Braces Does Redis Choose?

Redis's rule uses **the first `{`**, then looks for **the first `}` to the right**. If the two braces enclose **non-empty** content, that content is the hash tag. If there is no valid pair or the tag is empty, Redis hashes **the entire key name**.

| Key | Portion used for hashing | Explanation |
| --- | --- | --- |
| **user:42** | Entire **user:42** | No hash tag |
| **cart:{u42}:items** | **u42** | Non-empty tag |
| **cart:{u42}:version** | **u42** | Same slot as the row above |
| **{u42}** | **u42** | Key name consists only of the hash tag |
| **a{}b** | Entire **a{}b** | First brace pair has empty content |
| **a{u42** | Entire **a{u42** | Missing closing brace |
| **a{u42}x{u43}** | **u42** | First valid pair is used |
| **a{}{u42}** | Entire **a{}{u42}** | First pair is empty; does not search subsequent pairs |

Avoid nested hash tags or strings with complex multiple braces: they easily cause parser misunderstandings and make routing rules hard to maintain. A key name may be accepted by Redis yet no longer land in the same slot as the author assumed.

### 4.3. Same Slot Does Not Necessarily Mean Same Data

~~~text
stock:{concert42}:available
reservation:{concert42}:req901
reservation:{concert42}:req902
~~~

All three keys are co-located in one slot because **{concert42}** is identical. They remain **three independent Redis keys**, with different TTLs/data types/values. Calling **SET** on each key individually still does not make the three changes atomic; an appropriate multi-key command, **MULTI/EXEC**, or Lua/Function must be used if business invariants require it.

### 4.4. Hash Tags Are Not Authorization Keys or Security Namespaces

A tag like **{tenant42}** can be useful for co-locating a tenant's data, but it **does not control access permissions**. ACLs/the application must still verify the tenant and prevent users from requesting keys belonging to another tenant. Do not rely on "two keys have different tags so they cannot be read"—keys in different slots can still be accessed via a cluster-aware client if permissions allow.

## 5. Designing Keys by Business Scope: Selective Co-location

### 5.1. Start from Operations Requiring Atomicity

When designing an application, list the **invariants** that must hold within a single operation:

| Problem | Related keys | Possible tag scope |
| --- | --- | --- |
| Decrement inventory when creating a reservation | Stock + request state/idempotency | **{concert42}** or **{sku42}** depending on invariant |
| A user's shopping cart | Cart items + cart version | **{user42}** |
| Organization quota | Remaining quota + request marker | **{org42}** |
| Processing state of an order | Order status + related outbox/state | **{order901}** |
| Multiple individually read cache keys | Product detail, category, price | Usually **no shared tag needed** |
| All orders across the entire system | All orders + all requests | **Should not force into {all}** |

A practical approach:

1. Identify the **unit of invariant**: user, order, SKU, or tenant?
2. Identify Redis commands that must run in the **same slot** within a transaction/script.
3. Create a stable tag for that unit.
4. Evaluate key count/QPS/bytes of **a single tag** to avoid hot slots.
5. Define lifecycle, TTL, ownership, and consistency with the source database.

Do not pick a tag "for convenience" if no multi-key operation actually requires co-location.

### 5.2. Avoid Using Tenant as a Tag for All Data if a Tenant Is Too Large

Suppose a platform has a tenant **mega-corp** with millions of users:

~~~text
profile:{mega-corp}:user:1
profile:{mega-corp}:user:2
profile:{mega-corp}:user:3
...
profile:{mega-corp}:user:1000000
~~~

All of these keys reside in **a single slot**, managed by **one primary**. Even if the Redis Cluster has 30 primaries, that tenant's data and QPS do not automatically distribute evenly. Unless there are tenant-wide atomic operations, this can be a **hot-slot design**.

Alternative:

~~~text
profile:{user:1}:main
profile:{user:1}:settings
profile:{user:2}:main
profile:{user:2}:settings
~~~

Keys of **one user** are co-located, while different users can land in different slots. If a specific user also becomes a hot key, the model still needs evaluation because co-location cannot exceed one node's capacity.

### 5.3. Hash Tags Do Not Solve Cross-Tenant Operations

A transaction transferring points from account A to B across two tenants:

~~~text
balance:{tenantA}:account42
balance:{tenantB}:account91
~~~

If the two keys are in different slots, Redis Cluster does not provide an **atomic multi-key MULTI/EXEC** across two primaries. You should not switch both to a **{global}** tag just to satisfy a rare case and bottleneck the entire system.

More suitable design approaches include:

- An authoritative transactional database supporting the related transactions.
- A transfer protocol with request IDs, intermediate states, outbox/inbox, and compensation.
- An appropriate business-partition model if the vast majority of transactions actually occur within the same unit.

Hash tags are a tool to **place keys near each other**, not a general solution for distributed transactions.

### 5.4. Standardizing Key Names and Avoiding Empty Tags

A suggested schema:

~~~text
app:environment:domain:{business-partition}:entity:id:field
~~~

Examples:

~~~text
shop:prod:cart:{user42}:items
shop:prod:cart:{user42}:version
shop:prod:inventory:{sku991}:available
shop:prod:inventory:{sku991}:requests
~~~

Guidelines:

- **Stable tag names** normalized before writing.
- **Do not leave tags empty** or derive them from a nullable field.
- If using a composite tag like **{tenant42:user17}**, all producers/consumers must use **the same order and escaping/encoding**.
- Do not include credentials, access tokens, or sensitive personal data in key names or tags unless necessary.
- Do not allow raw **{**/**}** characters in user-supplied tag segments without sanitization rules.

### 5.5. TTL Still Applies Per Key, Not Per Slot

~~~text
cart:{user42}:items    TTL 3600
cart:{user42}:version  TTL 7200
~~~

Two keys in the same slot **do not** automatically expire together. If the version key disappears before/after the cart state unexpectedly, the system may read an inconsistent version. You must design TTL rules and missing-key handling according to invariants, rather than assuming co-location synchronizes lifecycles.

### 5.6. You Cannot Move a Key to Another Slot via Regular Rename

The key name determines the slot. In Redis Cluster, operations like **RENAME** have slot constraints for source/destination; you cannot use renaming a key to another slot as a regular atomic "cross-shard move."

When an application changes its tag schema, that is usually an application-level **data migration**: create the new key, copy value/TTL, handle concurrent writers, and perform a reconciled cutover. Do not change prefixes/hash tags in production and expect Redis to automatically detect and migrate all data.

## 6. Single-Key vs. Multi-Key Commands: The Most Important Boundary

### 6.1. A Single-Key Command Is Routed to That Slot's Primary

Examples:

~~~bash
redis-cli -c -p 7000 SET "lab:cluster:counter:a" 0
redis-cli -c -p 7000 INCR "lab:cluster:counter:a"
redis-cli -c -p 7000 HSET "lab:cluster:user:42" name An
redis-cli -c -p 7000 SADD "lab:cluster:tags:article42" redis java
redis-cli -c -p 7000 ZADD "lab:cluster:rank:daily" 100 user42
~~~

Each line operates on **one key**, so a Redis Cluster client can determine its slot independently and route to the owner. The keys above do not need to share a slot just for single-key commands to work properly.

Redis CLI **-c** enables redirect support for the executed command. However, when a Java application uses Redis Cluster, choose a **cluster-aware driver** to update topology and manage connections rather than opening a socket to a fixed node.

### 6.2. A Multi-Key Command Usually Must Share the Same Hash Slot

Example with two co-located keys:

~~~bash
redis-cli -c -p 7000 SET "lab:cluster:{u42}:name" An
redis-cli -c -p 7000 SET "lab:cluster:{u42}:city" Hue
redis-cli -c -p 7000 MGET "lab:cluster:{u42}:name" "lab:cluster:{u42}:city"
~~~

The **MGET** command processes two keys **in the same slot**, so it is valid on a Redis Cluster server.

Conversely:

~~~bash
redis-cli -c -p 7000 SET "lab:cluster:{u43}:city" HCM
redis-cli -c -p 7000 MGET "lab:cluster:{u42}:name" "lab:cluster:{u43}:city"
~~~

If the two hash tags map to different slots (checked with **CLUSTER KEYSLOT**), Redis Cluster usually returns an error:

~~~text
CROSSSLOT Keys in request don't hash to the same slot
~~~

**Two different tags do not strictly guarantee two different slots**: since there are 16,384 slots, two different strings can still collide modulo CRC16. To build a reliable test, verify that the two keys actually resolve to different slots before running.

### 6.3. Common Commands with Multi-Key Constraints

| Command group | Examples | Multi-key constraint |
| --- | --- | --- |
| Multi-key String | **MGET, MSET, MSETNX** | Participating keys must share the same slot on the server |
| Move/rename | **RENAME, RENAMENX, COPY** (different keys) | Check slot constraints of source/destination |
| Set | **SUNION, SINTER, SDIFF, SUNIONSTORE** | Source/destination keys need the same slot |
| Sorted Set | **ZUNION, ZINTER, ZUNIONSTORE** | Participating keys need the same slot |
| List/queue | **LMOVE, BLMOVE, BLPOP** with multiple keys | Keys in one invocation must satisfy slot rules |
| Stream | **XREAD / XREADGROUP** across multiple streams | Streams in the same slot if server must process in one command |
| Lua/Functions | **EVAL / EVALSHA / FCALL** with multiple keys | Accessed keys need the same slot; declare keys properly |
| Transaction | **MULTI/EXEC** with multiple keys | Valid transaction scope within the same slot |

Some modern clients can **automatically split** an operation that looks like MGET into multiple single-key commands and assemble the results. That is **library behavior**, not the Redis server providing a **cross-slot atomic snapshot**. Before relying on such an API, check the exact version, fallback, and atomicity semantics.

### 6.4. Two Keys on the Same Primary but Different Slots Are Still Different Slots

A common point of confusion:

~~~text
Primary A owns slots 300 and 301.
keyX belongs to slot 300.
keyY belongs to slot 301.
~~~

Even though **the same node A currently owns both slots**, a multi-key MGET/MULTI command can still fail with **CROSSSLOT** because Redis Cluster checks the **slot**, not just the IP/node address.

**Same node is not enough; it must be the same slot** when multi-key constraints apply.

### 6.5. Commands That Look Single-Key Can Touch Multiple Keys Internally

A Lua script:

~~~lua
local item = redis.call("GET", KEYS[1])
local counterKey = "views:" .. item
redis.call("INCR", counterKey)
~~~

This script constructs a new key dynamically from runtime data; it is very difficult to guarantee that the accessed key was declared and is in the same slot. With Redis Cluster, you should:

1. Determine all keys to be accessed from the caller side.
2. Pass them via **KEYS**, without deriving key names internally to bypass routing.
3. Verify each key's slot and arrange hash tags appropriately.
4. If the invariant spans slots, change the architecture instead of hoping the server runs the script across two masters.

Do not use **ARGV** to hide key names and expect Redis Cluster to allow multi-slot transactions.

### 6.6. A Pipeline Batch of Multiple Single-Key Commands Can Still Be Distributed

~~~text
Pipeline:
    GET product:1  -> slot 1122 -> Primary A
    GET product:2  -> slot 9901 -> Primary B
    SET product:3  -> slot 15001 -> Primary C
~~~

The slot numbers are illustrative, **not the actual CRC16** of those keys. A **cluster-aware Java client** can route these single-key commands to each primary and group batches per connection/node.

However, pipelining does not turn three commands into a transaction. If one node times out, commands on other nodes may already have succeeded. Do not retry an entire batch containing **INCR, XADD \*** or non-idempotent operations without reconciliation.

## 7. Transactions and Lua in Redis Cluster

### 7.1. MULTI/EXEC Executes Within a Valid Scope

Example of a ticket reservation:

~~~text
stock:{concert42}:available
reservation:{concert42}:req901
~~~

Both keys share tag **{concert42}**, so they share a slot. When the application needs to execute a group of commands together:

~~~text
MULTI
DECR stock:{concert42}:available
HSET reservation:{concert42}:req901 status accepted
EXEC
~~~

This is an example of **valid slot scope**, **not yet safe ticketing logic**. A DECR command can always drive inventory negative if stock is not checked beforehand using WATCH or Lua; MULTI/EXEC does not provide an IF branch by itself.

For the business rule "only decrement stock when sufficient and the request has not been processed," use:

- **WATCH + read + decide + MULTI/EXEC** on the right connection/slot, retrying when invalidated; or
- **Lua/Redis Function** checking conditions + writing a marker in one Redis turn, with keys in the same slot.

### 7.2. WATCH Does Not Automatically Lock a Slot

**WATCH** is optimistic locking: the client monitors Redis keys, and EXEC aborts if a watched key changed before commit.

~~~text
WATCH stock:{concert42}:available
GET stock:{concert42}:available   -> 1
MULTI
DECR stock:{concert42}:available
EXEC
~~~

If another client updates the key between WATCH and EXEC, the watching client's EXEC can abort. But if stock was already **0** from the start, having no conflict does not stop DECR from going down to **-1**. The application still needs to check invariants before MULTI.

In Cluster, a WATCH/MULTI/EXEC transaction must go to the right primary and maintain state on **the same connection**. Do not split WATCH onto Redis connection A and EXEC onto connection B.

### 7.3. A Short Lua Script Handles Both Conditions and Updates

~~~lua
-- KEYS[1] = stock:{concert42}:available
-- KEYS[2] = reservation:{concert42}:req901
-- ARGV[1] = positive integer quantity

local qty = tonumber(ARGV[1])
if not qty or qty < 1 or qty ~= math.floor(qty) then
    return redis.error_reply("ERR invalid quantity")
end

if redis.call("EXISTS", KEYS[2]) == 1 then
    return 2  -- request already processed
end

local stock = tonumber(redis.call("GET", KEYS[1]))
if not stock or stock < 0 or stock ~= math.floor(stock) then
    return redis.error_reply("ERR invalid stock")
end
if stock < qty then
    return 0  -- insufficient stock
end

redis.call("DECRBY", KEYS[1], qty)
redis.call("HSET", KEYS[2], "status", "accepted")
return 1
~~~

The script makes sense when **both keys belong to the same slot**. It demonstrates safe check-and-update logic against concurrent clients **provided key types and server resources are valid**.

Production notes:

- **Redis Lua does not roll back prior writes if a runtime error occurs mid-script**. Validate key types, inputs, and resources before writing, and have an error reconciliation process.
- For proper retry protection, verify the **request ID bound to the payload**, not just EXISTS; prevent a request ID from being reused with a different quantity.
- A short script still hits one extremely hot stock key if all requests target the same concert, so it is bounded by that primary's throughput.
- Account for persistence, replication lag, and failover to avoid losing the marker after processing; do not claim absolute exactly-once guarantees from a Lua script alone.

### 7.4. When Multiple Slots Truly Need a Shared Invariant

Redis Cluster does not provide a multi-primary transaction to debit slot A and credit slot B with global ACID properties. Common approaches include:

1. Place the invariant in a **database with appropriate transactions**, using Redis as a cache/index.
2. Use **operation ID + state machine**, outbox/inbox, bounded retries, and compensation.
3. Partition the domain so the vast majority of transactions only need a single **business partition**.
4. If strong consistency is required and higher latency is acceptable, choose a system with an **appropriate distributed protocol** rather than trying to simulate it with multiple MULTI/EXEC blocks.

Do not cite "two Lua scripts called sequentially" as proof that **either both shards commit or neither shard commits**.

## 8. Observing the Slot Map and Cluster State

### 8.1. CLUSTER INFO: Is the Cluster Ready to Serve?

~~~bash
redis-cli -p 7000 CLUSTER INFO
~~~

Common fields:

| Field | Meaning |
| --- | --- |
| **cluster_state** | Overall health as observed by the node, e.g., **ok** or **fail** |
| **cluster_slots_assigned** | Number of slots assigned an owner |
| **cluster_slots_ok** | Number of slots in a servable state |
| **cluster_slots_pfail** | Number of slots whose owner node is in suspected failure |
| **cluster_slots_fail** | Number of slots whose owner node is confirmed failed |
| **cluster_known_nodes** | Number of nodes known to the current node |
| **cluster_size** | Number of primaries serving slots (not total primaries + replicas) |

A properly configured new cluster usually has **cluster_slots_assigned:16384**. Just seeing 16384 slots assigned **is not enough** to prove all slots are serving normally: you must check **cluster_state**, slots_ok, node statuses, and replica synchronization.

Redis Cluster has options such as **cluster-require-full-coverage** that affect behavior when some slots are unavailable. Do not assume the cluster always serves normally when only a subset of slots fails; check the actual configuration, version, and state.

### 8.2. CLUSTER SHARDS: Structured Shard Map

On supporting Redis versions:

~~~bash
redis-cli -p 7000 CLUSTER SHARDS
~~~

The command returns information on **shards**, slot ranges, and primary/replica nodes belonging to each shard, suitable for clients retrieving structured topology. Some drivers/versions still use **CLUSTER SLOTS**:

~~~bash
redis-cli -p 7000 CLUSTER SLOTS
~~~

Both commands are sources of ownership and endpoint information, not summaries of live key counts per slot. Reply structure and metadata depend on Redis version, RESP mode, and cluster configuration, so do not hardcode element counts of every reply without considering the version.

### 8.3. CLUSTER NODES: Operational View of the Current Node

~~~bash
redis-cli -p 7000 CLUSTER NODES
~~~

An output line may contain:

~~~text
<node-id> <ip:port@bus-port> <flags> <master-id> <ping> <pong> <epoch> <link-state> <slots...>
~~~

Fields help identify:

- **node ID** stable as the node's identity in the cluster.
- **Client port** and **cluster bus port** addresses.
- Role/flags: **master**, **slave**, **myself**, **fail**, **pfail** depending on state.
- Which primary a replica follows.
- Epoch and inter-node connection state.
- Slot ranges, and slots currently **migrating/importing** if any.

**CLUSTER NODES is the perspective of the queried node**, not an instant globally consistent transaction snapshot of the entire cluster. When the Cluster is changing, two nodes may temporarily see different views. Gather multiple perspectives and client states when investigating anomalies.

### 8.4. CLUSTER KEYSLOT: How to Verify Tags Accurately

~~~bash
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:{u42}:a"
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:{u42}:b"
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:{u43}:a"
~~~

The first two lines must yield the same slot because both hash **u42**. The third line may differ; test in practice rather than guessing from the name. This is a quick way to debug **CROSSSLOT** when Java/CLI builds key names from multiple sources.

### 8.5. CLUSTER COUNTKEYSINSLOT and GETKEYSINSLOT

Administrative commands:

~~~text
CLUSTER COUNTKEYSINSLOT <slot>
CLUSTER GETKEYSINSLOT <slot> <count>
~~~

They can be used to inspect key counts/key names in a slot on **the queried node**, which is especially useful during resharding. However:

- The result is **the node's view**, not a cluster-wide observational transaction.
- Do not scan every slot indiscriminately in production during peak hours to build ad-hoc statistics.
- Key names may contain sensitive data; access permissions and logs must be controlled.
- During migration, keys may be moving between source and destination, so slot state must be understood.

If regular data distribution monitoring is needed, use appropriate telemetry rather than continuously enumerating all production keys.

### 8.6. Understanding Inspection Commands on Primary and Replica

Some topology queries can be run against many Cluster nodes, but normal write commands must route to **the primary owning the slot**. **CLUSTER INFO/SHARDS/NODES** results help identify the environment, whereas **CLUSTER KEYSLOT** only computes the hash—by itself it does not prove the node holds the key's value.

Do not run **GET key** on an arbitrary node and treat null as "the key does not exist anywhere in the cluster," if the request was actually receiving MOVED/ASK/READONLY or hitting the wrong node/endpoint.

## 9. Resharding: Moving Slots Without Changing the Hash Algorithm

### 9.1. Why Move Slots?

An application grows from three primaries to four primaries. The hash algorithm still uses 16,384 slots, but part of the slots can be moved from A/B/C to D:

~~~mermaid
flowchart LR
    subgraph BEFORE["Before reshard"]
      A["A: 6000 slots"]
      B["B: 6000 slots"]
      C["C: 4384 slots"]
    end
    subgraph AFTER["After reshard"]
      A2["A: 4500 slots"]
      B2["B: 4500 slots"]
      C2["C: 4000 slots"]
      D2["D: 3384 slots"]
    end
    A --> A2
    B --> B2
    C --> C2
    A --> D2
    B --> D2
    C --> D2
~~~

The numbers only illustrate total slots before/after, not a specific migration schedule. A key **does not change its slot ID**, but it is moved to the new primary when the slot owner changes.

### 9.2. Two States During Slot Transfer

In the traditional migration workflow, source and destination can be placed into special states:

- **MIGRATING** on the source node: the slot is gradually moving to the destination.
- **IMPORTING** on the destination node: the slot is preparing to receive keys from the source.

When keys in the slot are moved:

1. The destination node is prepared to receive keys.
2. The source node marks the slot as migrating.
3. Keys are moved from source to destination following the supported procedure.
4. During the transition phase, some requests require an **ASK redirect**.
5. Upon completion, slot ownership is updated and clients are notified via **MOVED**/topology refresh.

You do not need to shut down the entire Redis Cluster when resharding if tools/topology are configured properly; however, distributed operations, latency, and connection issues during migration must be managed.

### 9.3. Redis Does Not Move a Slot by "Changing a Single Variable"

A slot is a collection that can contain thousands of keys with varying TTLs and data types. The actual process must transfer data and coordinate routing/ownership. A client might observe:

~~~text
T0: Key k belongs to slot 500, primary A holds k.
T1: Slot 500 moves from A to D; A is migrating, D is importing.
T2: Some keys have moved to D, some are still on A.
T3: A client GETting a moved or unmoved key may receive the appropriate redirect.
T4: Migration completes; D becomes the new owner.
~~~

That is why a Cluster client must understand **ASK** and **MOVED** redirects, instead of permanently caching the first node's address and ignoring server responses.

### 9.4. Moving a Slot Does Not Split a Large Key

If a single Hash **user:global-statistics** weighs several GiB or a very hot Stream belongs to one slot, moving the slot only **moves that key to another node**. Redis Cluster does not automatically split Hash fields or Stream entries of a single key across multiple primaries.

To split an ultra-large/ultra-hot structure, you may need **multiple keys by partition**:

~~~text
events:{p0}:stream
events:{p1}:stream
events:{p2}:stream
...
~~~

At that point, however, the application must know how to route events to partitions, read/aggregate across partitions, and handle ordering/transactions appropriately. No Redis command automatically preserves global ordering or multi-key atomicity if keys sit in different slots.

### 9.5. Use Supported Resharding Tools Instead of Manual Edits

In a lab or approved maintenance window:

~~~bash
redis-cli --cluster check 127.0.0.1:7000
redis-cli --cluster reshard 127.0.0.1:7000
~~~

Depending on the Redis CLI version, the **reshard** command prompts for slot count, target node, and sources; verify node IDs, slot coverage, and load before confirming. Do not run it on production just to try out a lesson.

**Avoid manually running step-by-step CLUSTER SETSLOT/MIGRATE commands on a live cluster without a runbook**. Getting the order wrong can leave keys inaccessible, create conflicting owner maps, or cause prolonged request failures.

### 9.6. Resharding Is an Administrative Operation with Costs

Risks include:

- Added network traffic and disk/memory pressure from transferring keys.
- Latency spikes for large keys during migration.
- Increased MOVED/ASK, retries, and topology refreshes.
- Multi-key commands involving migrating slots may encounter redirect errors or states that cannot execute concurrently as during steady state.
- If a node/network fails mid-way, a runbook is needed to resume/recover the reshard.

You should have **capacity preflight, baseline latency, rate limits/execution window, a rollback/cutover plan**, plus metrics to tell whether migration is progressing or stuck.

## 10. MOVED and ASK: Two Redirect Types to Distinguish

### 10.1. MOVED: Slot Owner Has Changed

Suppose a client sends a command to A while the slot belongs to C:

~~~text
GET cart:{u42}:items
-MOVED <slot> <host>:<port>
~~~

**MOVED** indicates the client is routing incorrectly relative to slot ownership. A Cluster-aware client should:

1. Look up the returned target node.
2. Resend the command if retry policy permits.
3. **Update/refresh the slot map** so subsequent requests go to the right node.
4. Cap redirect counts and handle abnormal failover/topology states.

Addresses and slots in the example are symbolic, not actual responses from a specific cluster.

### 10.2. ASK: Temporary Redirect While Migration Is In Progress

While a slot is moving from A to C, a specific key may already reside on C even though slot ownership is still being updated. The source node may return:

~~~text
-ASK <slot> <host>:<port>
~~~

For this temporary redirect, the Redis client follows this logical sequence:

~~~text
Client sends command to source node A
    -> receives ASK
Client opens/uses connection to target node C
    -> sends ASKING on that same connection
    -> resends the redirected command
    -> continues using current slot map for subsequent requests
~~~

**ASKING must be bound to the exact connection and next command** sent to the importing node; do not send ASKING on socket A and the command on socket B. Do not permanently update slot ownership just because **ASK** was received.

### 10.3. Comparison Table

| Property | **MOVED** | **ASK** |
| --- | --- | --- |
| Nature | Redirect when current ownership/route is wrong | **Temporary** redirect during migration |
| Refresh slot map? | **Yes** | Do not change long-term ownership solely on ASK |
| Send **ASKING**? | Not part of normal MOVED flow | **Yes**, on the target connection before the command |
| Common situations | Stale client topology, failover, completed reshard | Slot currently migrating/importing |
| Guarantees write retry is safe? | **No** | **No** |

### 10.4. Why Redirect Errors Must Never Be Turned into Cache Misses

If GET returns MOVED/ASK and a Java application catches every exception and returns null, the application can mistake an **existing key** for a **non-existent key**. This is dangerous for authorization, inventory, idempotency markers, and counters.

When seeing redirects:

- Use **RedisClusterClient/Jedis Cluster-aware API** to handle routing.
- Create metrics for MOVED/ASK counts and retry budget exhaustion rate.
- Distinguish **key truly does not exist** from **unable to query due to topology/network**.
- Do not ignore **READONLY, TRYAGAIN, CLUSTERDOWN** responses by returning business default values.

### 10.5. Retries Must Account for Command Semantics

A **GET** can be retried relatively safely, though the latest value may change during the retry. With **INCR**, **LPUSH**, or **XADD \***, if the client loses the response after the server executed it but before observing success, blind retries can cause **double processing**.

Explicit MOVED/ASK replies returned by the server for routing differ from a **socket timeout where it is unknown whether the command ran**. When a library auto-retries, evaluate which logic is guaranteed not to have executed, retry limits, and business-level idempotency mechanisms.

### 10.6. A Multi-Node Pipeline Can Partially Succeed

~~~text
Batch sent:
  INCR keyA -> Primary A -> success
  SET keyB  -> Primary B -> success
  XADD keyC -> Primary C -> connection lost before response
~~~

Do not assume **an error on node C** rolls back A/B. When losing the response of an XADD using auto-generated IDs, it is uncertain whether the event was created. The system needs **operation IDs/event IDs, outbox/inbox, and unknown outcome states** before retrying.

**Pipelining in Cluster optimizes network usage; it does not provide cluster-wide transactions.**

## 11. Hot Keys, Hot Slots, and Load Balancing

### 11.1. Having Many Slots Does Not Mean Data Is Automatically Balanced

Suppose three primaries split slot counts nearly evenly:

~~~text
Primary A: 5,461 slots, 2 GiB RAM, 10,000 ops/s
Primary B: 5,462 slots, 4 GiB RAM, 25,000 ops/s
Primary C: 5,461 slots, 12 GiB RAM, 90,000 ops/s
~~~

By slot count the cluster looks balanced; by RAM and QPS, primary C is overloaded. Causes can be a slot holding many large keys, a few frequently accessed keys, or skewed data distribution.

**You must measure slot ownership, key counts, memory, CPU, network, read/write ratio, and latency**, not just count slots.

### 11.2. Hot Key vs. Hot Slot

| Term | Meaning | Example |
| --- | --- | --- |
| **Hot key** | One Redis key receiving excessive operations | **leaderboard:global** receiving tens of thousands of ZADD/ZRANGE/s |
| **Hot slot** | Total load of keys in one slot is too high | All keys tagged with **{huge-tenant}** |
| **Hot node** | One primary overloaded by many slots/keys | Node C owns too many slots holding large data |
| **Large key** | One key with a huge value/data structure | Hash with millions of fields or untrimmed Stream |
| **Skewed tag** | Uneven business partition data | 1 tenant generates 90% of traffic |

A hot node can be relieved by moving independent slots to another primary. However, **one hot key still belongs to one slot and one primary**, so moving its slot only relocates the hotspot to another machine.

### 11.3. Why "Partitioning by Tenant" Can Bottleneck a Cluster

~~~text
cart:{tenant-big}:user1
cart:{tenant-big}:user2
cart:{tenant-big}:user3
...
~~~

Because the hash tag is **tenant-big**, all keys fall into one slot. Individual keys might have low traffic, yet cumulative load is huge. Unless there are tenant-wide transactions, consider **tagging by user/order** to spread load:

~~~text
cart:{tenant-big:user1}:items
cart:{tenant-big:user1}:version
cart:{tenant-big:user2}:items
cart:{tenant-big:user2}:version
~~~

Each user still co-locates necessary keys; multiple users can scatter across different slots.

### 11.4. Partitioning Large Keys Trades Off Semantics

A Sorted Set **leaderboard:global** receiving heavy updates and queries:

~~~text
leaderboard:{region-a}:day-2026-11-29
leaderboard:{region-b}:day-2026-11-29
leaderboard:{region-c}:day-2026-11-29
~~~

Splitting into multiple keys distributes load, but querying the **global top 10** must then aggregate data across partitions, handling tie-breaks, consistency, and update ordering. Redis Cluster does not automatically merge ZRANGE results across shards into an atomic query.

Do not create partitions without redesigning the **read path**. If data is too large/hot for a single Redis key and requires strict global queries, consider a different engine or architecture.

### 11.5. Slot-Based Rebalancing Does Not Replace Capacity Planning

When planning to add a primary:

1. Measure **used_memory, maxmemory, RSS, QPS, replication traffic, latency** on each node.
2. Identify skewed keys/tags (using authorized tools, avoiding indiscriminate listing of sensitive keys).
3. Determine which slots can be moved without overloading the target node.
4. Evaluate network/disk load during migration, especially for large keys.
5. Use proven reshard/rebalance tools.
6. Monitor **MOVED/ASK, cluster_state, p95/p99 latency**, and key correctness afterward.

Do not try to "move as many slots as possible" if only a single hot slot is causing the incident: moving thousands of unrelated slots can be costly without fixing the bottleneck.

### 11.6. Ways to Mitigate Hot Keys

Depending on the business case:

- **Read-heavy cache:** application/client-side caching, stale-aware replica reads, CDN if suitable.
- **Counters needing only eventual totals:** sharded counters across multiple keys then aggregated, accepting read cost and consistency trade-offs.
- **Naturally partitionable data:** split by user, time, region, SKU, or event partition.
- **Ultra-hot Queue/Stream:** multiple Streams with partition routing and appropriate consumer groups.
- **Heavy operations:** reduce script/command cost, improve schema, or shift to alternative batch processing.

Do not read from a replica and make new inventory allocation decisions while ignoring primary synchronization: **replicas can be stale**. Read throughput improvements must not break write invariants.

## 12. Replication, Failover, and Slot Consistency Boundaries

### 12.1. Replicas Follow a Primary, Not Own a Separate Slot Group

In an A/A1, B/B1, C/C1 architecture:

~~~text
A(primary) -- replicates --> A1(replica)
B(primary) -- replicates --> B1(replica)
C(primary) -- replicates --> C1(replica)
~~~

A1 receives writes/changes from primary A; A1 **does not** serve as an extra shard holding additional keys of the Cluster. If A is lost, failover can promote A1 to take ownership of slots previously managed by A under proper election/cluster conditions.

### 12.2. Failover Changes the Slot Owner While Key Slot Remains Unchanged

~~~mermaid
sequenceDiagram
    participant J as Java Cluster client
    participant A as Primary A (slots S)
    participant R as Replica A1
    participant O as Cluster topology
    J->>A: SET k v
    A-->>J: OK
    A->>R: Replicate stream (asynchronous)
    Note over A: Primary A loses connection
    O->>R: Promote A1 to primary if eligible
    J->>A: GET k per old slot map
    O-->>J: MOVED / topology refresh
    J->>R: GET k per new owner
~~~

The hash slot of **k** does not change. However, if a SET write received OK from A but had not replicated to A1 before A was lost, A1 may lack the new value. Redis Cluster does not promise **linearizable writes across all failover scenarios**.

### 12.3. Redis Cluster Needs Quorum at the Coordination Layer, Not Synchronous Write Quorum

Primaries in Redis Cluster exchange status and participate in failover according to cluster rules. That helps prevent many split-brain/conflicting ownership scenarios, yet **does not make ordinary writes wait for majority replica fsync before returning OK**.

Mechanisms like **WAIT** (waiting for replicas to receive data) and **WAITAOF** on supporting versions (waiting for AOF fsync) can provide additional acknowledgment, but **do not turn Redis Cluster into a strong-consensus system or cross-slot ACID transaction engine**.

In Cluster, acknowledgment requests pertain to **the connection/primary handling the write**; there is no single WAITAOF command that automatically confirms all primaries.

### 12.4. Replica Reads and Consistency

Some clients can be configured to read from replicas for read-heavy workloads. In that case:

- **Reduces primary load** for certain GETs.
- But may observe **stale** data due to replication lag.
- Reading from different replicas does not create a consistent cross-slot snapshot.
- Read-your-writes is not guaranteed when writing to a primary and immediately reading from a lagging replica.

For cache/analytics data where staleness is acceptable, replica reads are an option worth benchmarking. For business invariants like stock, quota, locks, or idempotency, use an authoritative consistent source rather than inferring resource allocation rights from a lagging replica.

### 12.5. TTL and Eviction Remain Separate Concerns

A key can disappear due to **expiration**, **eviction**, application DEL, or incomplete replication/persistence. When GET returns nil after failover, do not assume "the key never existed."

For example, an **idempotency:{order42}** marker has a 30-second TTL, yet a client retries after 2 minutes: the marker has expired even though Redis Cluster worked flawlessly. That is a retention design flaw, not a hash slot bug.

### 12.6. Cluster Does Not Replace Backups

If an accidental DEL runs on a primary, the deletion propagates to replicas. If AOF/RDB/backups reside in the same failed failure domain, the Cluster cannot reconstruct the pre-incident state.

You need:

- **RDB/AOF** aligned with RPO/RTO targets.
- Independent **backups** with retention and restore testing.
- **Per-shard restore plans**, avoiding restoring just one node and assuming all keys are recovered.
- Idempotency/outbox when Redis coordinates with external SQL/APIs.
- Monitoring of failover and replication lag, not just cluster_state.

### 12.7. Do Not Confuse Slot Migration with Replica Promotion

| Event | Cause | Main change |
| --- | --- | --- |
| **Resharding** | Scaling/load balancing | Moves some slots/keys to **another primary** |
| **Replica promotion** | Primary failover | Replica becomes primary taking **old primary's slots** |
| **Key expiration** | TTL expires | Key disappears, **slot mapping unchanged** |
| **Key renamed to new name** | Key schema change | Slot may change; must satisfy constraints/migration |
| **New key added** | App creates key | Key hashes to existing slot, goes to current owner |

Distinguishing these activities helps investigate the true cause instead of reflexively running reshard when seeing MOVED or when a key disappears.

## 13. Java Lettuce: Slot-Based Routing and Using Hash Tags

### 13.1. Why Use RedisClusterClient?

In Java applications:

- Lettuce's **RedisClient** is typically used for Redis standalone/Sentinel-aware configurations and APIs.
- **RedisClusterClient** understands Redis Cluster topology and can **route commands by hash slot**, refresh cluster structure, and handle redirects.

A single TCP connection to the first node in the Cluster **does not** turn a standalone driver into one capable of routing 16,384 slots. Redis may return MOVED, and if the application mishandles it, requests will fail or misread fallback cache layers.

### 13.2. Java Example on a Lab Cluster

Example using Lettuce and modern Java, assuming the Cluster has seed node **127.0.0.1:7000**. Unauthenticated/non-TLS config is suitable only for lab environments. Declare the **Lettuce** dependency through your project's build system at a verified version; do not alter this module's build/Gradle files within this lesson.

~~~java
import io.lettuce.core.KeyValue;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;
import java.util.List;

public final class ClusterSlotLettuceDemo {
    private static final String ITEMS = "lab:cluster:{user42}:items";
    private static final String VERSION = "lab:cluster:{user42}:version";
    private static final String OTHER = "lab:cluster:{user43}:items";

    private ClusterSlotLettuceDemo() {}

    public static void main(String[] args) {
        RedisClusterClient client = RedisClusterClient.create(
                "redis://127.0.0.1:7000");
        try (StatefulRedisClusterConnection<String, String> connection =
                     client.connect()) {
            RedisAdvancedClusterCommands<String, String> redis =
                    connection.sync();

            redis.set(ITEMS, "book-101,pen-3");
            redis.set(VERSION, "0");
            redis.set(OTHER, "notebook-1");

            // ITEMS and VERSION share hash tag {user42}.
            // MGET is sent to a valid slot.
            List<KeyValue<String, String>> values =
                    redis.mget(ITEMS, VERSION);
            for (KeyValue<String, String> value : values) {
                String decoded = value.hasValue()
                        ? value.getValue() : "<missing>";
                System.out.println(value.getKey() + " -> " + decoded);
            }

            Long newVersion = redis.incr(VERSION);
            System.out.println("New version: " + newVersion);

            // Single-key command on OTHER is still routed by the client
            // according to user43's hash slot.
            System.out.println("Other user: " + redis.get(OTHER));
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Expectation:** MGET on the two keys with tag **{user42}** reads the written data; GET on **OTHER** also works despite the different tag because it is **a single-key command** routed automatically by the client to its owner.

Do not change the demo to **MGET(ITEMS, OTHER)** and assume the server performs an atomic cross-slot query. Some clients have APIs aggregating multiple single-key commands, which is not equivalent to an atomic MGET on the Redis server. Check semantics for your exact Lettuce/driver version.

### 13.3. Topology Refresh After MOVED/ASK

In Lettuce, periodic or event-driven topology refresh can be configured. Example initialization config:

~~~java
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import io.lettuce.core.cluster.RedisClusterClient;
import java.time.Duration;

public final class ClusterRefreshOptionsExample {
    public static RedisClusterClient createClient() {
        RedisClusterClient client = RedisClusterClient.create(
                "redis://127.0.0.1:7000");

        ClusterTopologyRefreshOptions refresh =
                ClusterTopologyRefreshOptions.builder()
                        .enablePeriodicRefresh(Duration.ofSeconds(30))
                        .enableAllAdaptiveRefreshTriggers()
                        .build();

        client.setOptions(ClusterClientOptions.builder()
                .topologyRefreshOptions(refresh)
                .build());
        return client;
    }
}
~~~

This is an API sample for Lettuce versions supporting these classes/methods; check JavaDoc or configuration docs for other versions. **30 seconds is not a universal setting for every system**: test refresh intervals and measure MOVED/ASK rates, memory, connection counts, discovery overhead, and failover stability.

Do not enable all adaptive triggers and unbounded frequent refreshes across thousands of app instances without accounting for topology discovery load. Tune settings based on client count, slot map churn, and latency requirements.

### 13.4. Do Not Confuse Driver Retries with Business Idempotency

When a node returns MOVED/ASK, the driver can automatically resend the command following the redirect. However, after a **socket timeout**, there is no general guarantee whether the command executed or not. For example:

~~~text
Java sends INCR "lab:cluster:counter"
Primary increments counter, but response is lost
Java retries due to timeout
Counter may be incremented a second time
~~~

Even a properly configured RedisClusterClient does not provide exactly-once semantics for **INCR, LPUSH, XADD \***, or a multi-shard business sequence.

For critical operations, use **request IDs, same-slot markers + scripts/transactions, reconciliation**, or a source database to manage retry states.

### 13.5. Redis Connections and Transactions in Cluster

**WATCH/MULTI/EXEC** rely on **connection** state. In Cluster, those operations must also go to **the same primary owning the slot**. Do not let two independent service methods borrow arbitrary connections and assume WATCH and EXEC remain bound together.

A valid cluster transaction requires:

1. Participating keys belong to the same slot.
2. Related commands route to the primary owning that slot.
3. WATCH/MULTI/EXEC bind to the same connection or a library transaction API guaranteeing that isolation.
4. Handling of aborts/conflicts, runtime errors, and uncertain outcomes after network timeouts.

**High-level Cluster connections may multiplex multiple physical connections to nodes**. Before writing manual transactions on a connection wrapper, use an API explicitly supported by the driver and verify with your exact version.

### 13.6. Serializers and Key Names

If a Java system uses **StringRedisSerializer**, key names usually pass as raw UTF-8 strings; however, switching serializers or adding multi-layer prefixes may alter **{...}** or shift it out of the expected position.

Write unit/integration tests with **CLUSTER KEYSLOT** for key pairs requiring co-location:

~~~text
expected:
    "cart:{user42}:items" and "cart:{user42}:version"
    -> same hash slot.

not required:
    "cart:{user42}:items" and "cart:{user43}:items"
    -> need not share a slot.
~~~

Never use **Java String.hashCode() % 16384** to compute slots; it differs from Redis's CRC16/XMODEM.

### 13.7. Java Client-Side Caching, Pipelining, and Replica Reads

A Redis Cluster client may support pooling, async calls, pipelining, and replica reads. However:

- Pipelining multiple **single-key** commands can fan out to multiple primaries; results are independent futures.
- Client-side caching with tracking/invalidation must be configured per **node/connection** and handle topology changes; do not treat a local cache as a cluster-wide snapshot.
- Replica reads can be stale; understand the API's read consistency.
- When one node is slow, aggregate latency can be dominated by that node; apply per-operation timeouts and backpressure.

Do not share a connection holding blocking state or MULTI/EXEC across concurrent HTTP requests without ensuring isolation.

## 14. Six-Node Lab: Creating a Redis Cluster and Observing Hash Slots

### 14.1. Scope and Safety Requirements

This lab requires **Redis server + redis-cli installed**, using **Bash/Linux/WSL** to start six Redis processes **listening only on 127.0.0.1**, ports 7000–7005 (default cluster bus 17000–17005).

**Do not run on production Redis** and do not use ports or directories owned by another service. Examples use **/tmp/redis-cluster-lab** as a dedicated data directory on a lab machine. Do not copy verbatim into Windows PowerShell 5.1 as Bash syntax differs.

Do not enable persistence in the lab to avoid retaining long-lived data; this is a **routing/slot verification exercise**, not a durability or production failover drill.

### 14.2. Starting Six Independent Redis Processes

~~~bash
# Run in Bash/Linux/WSL when redis-server is on PATH.
# Run once in a lab environment; verify ports are free first.
ROOT="/tmp/redis-cluster-lab"

for port in 7000 7001 7002 7003 7004 7005; do
  NODE_DIR="$ROOT/node-$port"
  mkdir -p "$NODE_DIR"

  redis-server \
    --bind 127.0.0.1 \
    --port "$port" \
    --cluster-enabled yes \
    --cluster-config-file "$NODE_DIR/nodes.conf" \
    --cluster-node-timeout 5000 \
    --dir "$NODE_DIR" \
    --logfile "$NODE_DIR/redis.log" \
    --pidfile "$NODE_DIR/redis.pid" \
    --appendonly no \
    --save "" \
    --daemonize yes
done
~~~

Separate **NODE_DIR** directories hold separate cluster configs/node IDs; do not run six nodes sharing the same **cluster-config-file**, since each Redis process requires independent node state.

Check:

~~~bash
for port in 7000 7001 7002 7003 7004 7005; do
  redis-cli -p "$port" PING
done
~~~

Each node must return **PONG**. If not, inspect the log in **the corresponding NODE_DIR**; do not launch extra processes on the same port without resolving conflicts.

### 14.3. Creating a Cluster with 3 Primaries + 3 Replicas

~~~bash
redis-cli --cluster create \
  127.0.0.1:7000 127.0.0.1:7001 127.0.0.1:7002 \
  127.0.0.1:7003 127.0.0.1:7004 127.0.0.1:7005 \
  --cluster-replicas 1
~~~

Redis CLI normally displays the slot allocation, primary/replica roles, and **asks for confirmation**. Confirm only when sure all six endpoints belong to your empty lab.

Expected result: **3 primaries, 3 replicas**, all **16,384 slots** assigned owners, Cluster state ready once nodes learn the topology. Do not assume which node is a primary purely by port number if the tool chooses roles based on creation topology.

### 14.4. Inspecting the Slot Map and Roles

~~~bash
redis-cli -p 7000 CLUSTER INFO
redis-cli -p 7000 CLUSTER NODES
redis-cli -p 7000 CLUSTER SHARDS
redis-cli -p 7000 CLUSTER SLOTS
redis-cli --cluster check 127.0.0.1:7000
~~~

Things to record:

- **cluster_state:ok**.
- **cluster_slots_assigned:16384**.
- Three primaries own slot ranges; replicas belong to their corresponding primaries.
- No slot is assigned to conflicting owners after convergence.
- Advertised node addresses match 127.0.0.1 in the local lab.

If cluster_state is not ok right after create, wait for nodes to exchange topology in the lab; if errors persist, check networking, cluster bus, and logs instead of forcing slots manually.

### 14.5. Testing CRC16 and Hash Tags

~~~bash
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:user:42"
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:{user42}:cart"
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:{user42}:version"
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:{user43}:cart"
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:x{}y"
~~~

Record each key's slot number in a table. The two keys with tag **{user42}** must have the same slot. Key **{user43}** may differ, while **x{}y** is hashed in full because the tag is empty.

To guarantee a CROSSSLOT test does not suffer from accidental tag collision, pick **two keys verified to have different slots**.

### 14.6. Using redis-cli -c to Observe Redirects

~~~bash
# -c enables redis-cli to follow redirects to the appropriate owner.
redis-cli -c -p 7000 SET "lab:cluster:{user42}:cart" "itemA"
redis-cli -c -p 7000 SET "lab:cluster:{user42}:version" 1
redis-cli -c -p 7000 GET "lab:cluster:{user42}:cart"
redis-cli -c -p 7000 MGET \
  "lab:cluster:{user42}:cart" \
  "lab:cluster:{user42}:version"
~~~

If node 7000 does not own that slot, the cluster-aware CLI follows **MOVED** to the owner node and returns the result. **Same-tag MGET** is valid; results are **itemA** and **1** respectively.

To observe raw redirects, run **redis-cli without -c** against a node not owning the slot with the same GET command. The server will return MOVED instead of auto-following.

### 14.7. Observing Controlled CROSSSLOT

~~~bash
redis-cli -c -p 7000 SET "lab:cluster:{user43}:cart" "itemB"
redis-cli -c -p 7000 MGET \
  "lab:cluster:{user42}:cart" \
  "lab:cluster:{user43}:cart"
~~~

**If the two slots differ**, MGET reports CROSSSLOT. This is expected behavior, not Redis Cluster losing data.

Compare with two single-key commands:

~~~bash
redis-cli -c -p 7000 GET "lab:cluster:{user42}:cart"
redis-cli -c -p 7000 GET "lab:cluster:{user43}:cart"
~~~

Both individual GETs succeed via routing, but **they do not produce an atomic snapshot across two slots**.

### 14.8. Testing MULTI and Lua with Same-Slot Keys

In **an interactive redis-cli session with -c**, use two **{user42}** tagged keys:

~~~bash
redis-cli -c -p 7000
~~~

Inside CLI:

~~~text
MULTI
INCR lab:cluster:{user42}:version
SET lab:cluster:{user42}:flag updated
EXEC
~~~

If the connection was redirected to the slot owner before starting MULTI and commands are accepted, the transaction runs on the primary owning tag **{user42}**. **Merely sharing a slot does not guarantee redis-cli -c routes MULTI/EXEC state in every situation**: if the current CLI node is not the owner, open the CLI directly to the appropriate owner node before testing transactions.

An illustrative two-key Lua script:

~~~bash
redis-cli -c -p 7000 EVAL \
  "redis.call('SET', KEYS[1], ARGV[1]); redis.call('INCR', KEYS[2]); return 1" \
  2 "lab:cluster:{user42}:flag" "lab:cluster:{user42}:version" \
  ready
~~~

When the script routes to the primary owning the slot, both keys are valid in the same slot. This is just a two-key update example demonstrating slot constraints; **a production script must validate schema, data types, and business conditions before writing**.

### 14.9. Finding the Slot Owner and Observing Keys in a Slot

From **CLUSTER KEYSLOT**, obtain the actual slot of **lab:cluster:{user42}:cart**, then:

~~~text
CLUSTER COUNTKEYSINSLOT <slot>
CLUSTER GETKEYSINSLOT <slot> 10
~~~

Run on **the primary owning that slot** while the Cluster is stable. Results may include non-lab keys if using a shared cluster, so **the lab should be a completely isolated cluster**.

Do not type the literal placeholder **<slot>** in the CLI; replace it with the slot number obtained from the actual command. Querying the wrong node yields key counts that do not reflect the Cluster.

### 14.10. (Optional) Observing Resharding, Not Mandatory

Only when you have an isolated lab environment, no data needing retention, and understand node roles:

~~~bash
redis-cli --cluster reshard 127.0.0.1:7000
~~~

The tool asks for slot count and source/target node IDs. If unsure or if nodes hold data you do not own, **stop at observation** and do not confirm migration.

If you tried resharding in the lab:

1. Compare CLUSTER NODES/SHARDS before and after.
2. Call CLUSTER KEYSLOT on the old key: **slot ID does not change**.
3. Run redis-cli -c GET on the old key: it must still be readable once migration completes.
4. Observe MOVED/ASK and slot owner updates.
5. Verify cluster_state and slot coverage remain valid.

### 14.11. Cleaning Lab Data and Shutting Down Exactly Six Processes

Before shutting down, delete only the lab keys:

~~~bash
redis-cli -c -p 7000 DEL "lab:cluster:{user42}:cart"
redis-cli -c -p 7000 DEL "lab:cluster:{user42}:version"
redis-cli -c -p 7000 DEL "lab:cluster:{user42}:flag"
redis-cli -c -p 7000 DEL "lab:cluster:{user43}:cart"
redis-cli -c -p 7000 DEL "lab:cluster:counter:a"
redis-cli -c -p 7000 DEL "lab:cluster:user:42"
redis-cli -c -p 7000 DEL "lab:cluster:tags:article42"
redis-cli -c -p 7000 DEL "lab:cluster:rank:daily"
~~~

Use **DEL only on known lab keys**, never FLUSHALL/FLUSHDB. To stop the processes created for the lab once sure the six ports are exclusively yours:

~~~bash
for port in 7000 7001 7002 7003 7004 7005; do
  redis-cli -p "$port" SHUTDOWN NOSAVE
done
~~~

Since the instances were configured with **appendonly no / save ""**, RAM data is not persisted. In practice, Cluster config/node IDs may still be saved to disk by Redis for cluster administration. After confirming all nodes stopped and no data needs keeping, you may clean up your created lab directories per machine policy; **do not automatically delete paths that might be shared**.

### 14.12. What the Lab Did and Did Not Prove

| Observation | Can conclude | Cannot conclude |
| --- | --- | --- |
| Cluster has 16,384 slots assigned | Slot coverage metadata is complete | Data/RPO is guaranteed safe |
| Two same-tag keys have identical CLUSTER KEYSLOT | Same slot per hash function | Separate commands on the two keys are atomic |
| Same-tag MGET succeeds | Multi-key command valid in that slot | MGET works on any Cluster keys |
| Cross-slot MGET reports CROSSSLOT | Server enforces multi-key constraint | Redis cannot GET keys on other shards |
| redis-cli -c follows MOVED | Basic redirection works | Java driver handles every failover/timeout |
| Key keeps same slot after reshard | Hash slot is stable across migration | Production has no latency spikes |
| A primary is replaced by a replica | Slot ownership can change on failover | Zero ACKed writes were lost |

## 15. Operating and Troubleshooting Data Sharding

### 15.1. Classifying Key Signals

| Symptom | Common cause | Investigation path |
| --- | --- | --- |
| **CROSSSLOT** | Keys in one command/transaction belong to different slots | CLUSTER KEYSLOT per key, check hash tag |
| **MOVED** | Slot owner changed, stale client topology | Cluster-aware routing, refresh slot map |
| **ASK** | Slot is migrating/importing | Support ASKING on target connection, do not persist owner |
| **CLUSTERDOWN** | Cluster cannot serve per config/state | CLUSTER INFO/NODES, slot coverage, primary failure |
| **TRYAGAIN** | Command temporarily cannot execute, often migration-related | Inspect slot/key state, bounded retry |
| **READONLY** | Write command sent to replica | Select slot's primary, update topology |
| **Timeout from one node** | Hot shard, network, failover, heavy command | p99, CPU, memory, client pool, redirects |
| **Key present on old primary missing after failover** | Replication lag/lost write or querying wrong endpoint | Check new primary, backup, request ID |
| **Hot key despite adding nodes** | A single key is not auto-split by Redis | Redesign data structure sharding / read path |
| **Hot slot after adding hash tag** | Too many keys sharing a business tag | Check tag cardinality, QPS per partition |
| **Cluster reports state fail when slots missing** | Unassigned slots or failed owner | CLUSTER INFO/SLOTS, full coverage setting |
| **Java MGET returns odd results** | Client scatter/gather, cross-slot semantics differ from expectations | Check API/driver version and key slots |
| **Redis CLI looks different from Java** | CLI -c, serializers, topology caches differ | Compare raw key bytes/slots and routing |
| **Cluster has nodes but replica lags** | Network or overloaded primary | INFO replication/persistence, lag metrics |

### 15.2. CROSSSLOT Diagnostic Procedure

1. Record the **actual key names sent by the client**, not just Java entity names.
2. Check whether the serializer adds prefixes or alters escaping/encoding.
3. Compute each key's slot with **CLUSTER KEYSLOT** on a cluster node.
4. If slots differ, determine **whether the business logic truly needs atomic multi-key execution**.
5. If needed, revise the key schema/tag to the smallest valid scope and plan a data migration.
6. If not needed, split into single-key commands and handle retries/consistency at the application layer.

**Do not "fix" the error by catching the exception and returning null.** That turns a routing failure into incorrect business data.

### 15.3. Procedure for Investigating Spikes in MOVED/ASK

~~~text
MOVED/ASK spike
    -> Is a reshard currently running?
    -> Did a primary failover / topology refresh occur?
    -> Does the client know enough nodes/ports and does cluster bus work?
    -> Has the driver updated its slot map?
    -> Are too many connections/pools holding stale topology?
    -> Are retries exceeding thresholds and impacting p99 latency?
~~~

When only some clients fail while CLI -c can still GET, check **seed config, advertised endpoints, NAT/container port mappings, DNS, client version**, and refresh policy. Redis may return internal node addresses unreachable from clients outside a VPC/container—not a CRC16 bug.

### 15.4. Cluster Networking and Advertised Addresses

A Redis Cluster node advertises addresses/ports so clients can find other owners. In Docker/Kubernetes/VMs, initial connection to a seed may succeed while MOVED points to **an address unreachable from the client**.

Verify:

- The client can reach the **client port** of **every primary/replica its policy connects to**.
- Cluster nodes can reach each other's **cluster bus**.
- **cluster-announce-ip / cluster-announce-port / cluster-announce-bus-port** match the environment if NAT is present.
- DNS/load balancer rules do not inadvertently obscure the need to reach the specific owner node.
- TLS/ACLs and certificate names (if used) match all redirected endpoints.

Using a single seed hostname does not guarantee every command goes through one proxy; that depends on topology routing or a Redis Cluster-aware proxy.

### 15.5. Recommended Metrics

| Category | Metric/source | Why needed |
| --- | --- | --- |
| Slot coverage | **cluster_slots_assigned/ok/fail**, cluster_state | Whether the cluster serves all slots |
| Node role | **CLUSTER NODES/SHARDS**, INFO replication | Track owners and replicas |
| Data balance | used_memory, key count/estimated bytes per node/slot | Detect capacity skew |
| CPU/QPS | ops/s, CPU per primary | Detect hot shards |
| Hot key | Access rate/key via safe instrumentation | Identify an overly hot key |
| Redirects | MOVED/ASK rate, TRYAGAIN, CROSSSLOT | Detect topology changes and schema errors |
| Latency | p50/p95/p99 per node, command type | Pinpoint bottlenecks |
| Replication | replica lag, sync/reconnect, failover count | Detect write-loss risk |
| Persistence | INFO persistence, disk IO, AOF/RDB errors | Whether data is recoverable |
| Java client | Pool wait, timeouts, in-flight, topology refresh | Separate routing from app pressure |

Do not measure only **cluster-wide average latency**; one hot primary can slow down requests for a specific tenant while the overall average looks healthy.

### 15.6. Memory and Slot Count Principles

A slot does not have a pre-allocated fixed chunk of RAM. Keys in a slot reside in the primary owner's data. Redis does not spawn a separate process/thread per slot; slots are a **routing and data-migration** mechanism.

Therefore:

- **16,384 slots does not mean at most 16,384 keys.**
- **One slot is not limited to one key.**
- **A node does not have to own contiguous slot ranges.**
- **Equal slot counts do not balance used_memory or QPS.**
- **16,384 slots do not spread a single key across 16,384 shards.**

### 15.7. Consistency Checks When Changing Key Schemas

When migrating a schema from:

~~~text
cart:{tenant42}:user17
~~~

to:

~~~text
cart:{tenant42:user17}:items
~~~

do not just update new code and abandon old keys. The two names can map to different slots, and old data does not move automatically. Plan to:

1. Take a baseline/backup per policy.
2. Map old → new names, TTLs, and owners.
3. Migrate data per partition with request IDs/dedup if concurrent writers exist.
4. Cut over readers and writers under a protocol supporting rollback/reconciliation.
5. Monitor cache misses, duplicate writes, and remaining unmigrated keys.
6. Delete old keys only after sufficient evidence of zero remaining readers and data accuracy.

A tag change is a **partitioning contract change**. It can affect every pipeline, transaction, cache freshness, and data recovery path.

## 16. Design Checklist, Self-Check Questions, and Exercises

### 16.1. Sharding Model Selection Matrix

| Need | Typically suitable strategy | Points to verify |
| --- | --- | --- |
| Many product cache keys, accessed independently | Natural hash over **entire key**, no forced shared tag | QPS/RAM distribution across primaries |
| Cart items/version needing joint updates | **Hash tag by user** | Keys share slot, appropriate TTL |
| Stock and request markers sharing an invariant | **Hash tag by SKU/business partition** | Hot SKU, idempotency, durability |
| Huge tenant with many independent users | **Tag by user or small group**, do not lump whole tenant | Hot slot count and cross-user ops |
| Ultra-hot global leaderboard | Evaluate partitioning + query aggregation or another engine | No automatic atomic global top-N |
| Cross-shard transaction | Transactional database, saga/outbox/compensation | Do not rely on MULTI/EXEC across two primaries |
| Scale out by adding a primary | **Reshard/rebalance slots** | Slot/key migration, MOVED/ASK, latency |
| Read-heavy workload tolerating staleness | Replica reads / app-side cache | Replication lag / read consistency |
| Writes retried after timeout | Idempotency key + appropriate atomic scope | No double INCR/XADD |
| Recovery from disk/logic errors | RDB/AOF + independent backups + drills | Cluster replicas are not backups |

### 16.2. Pre-Production Checklist

| Question | Evidence to have |
| --- | --- |
| Are key names and serializers stable? | Slot calculation test between Java and Redis CLI |
| Are **16,384 slots** understood? | CLUSTER INFO/SHARDS/NODES and owner map |
| Which key pairs must share a slot? | List of invariants/multi-key commands/scripts |
| Are any hash tags empty/nested? | Unit tests for edge cases **{}**, missing brace, multiple pairs |
| Could any tag become very hot? | QPS/bytes/key count per business partition |
| Does the cluster client route properly? | RedisClusterClient/Jedis Cluster, MOVED/ASK tests |
| Are multi-key commands permitted? | CLUSTER KEYSLOT and same/cross-slot tests |
| Do transactions use the right connection? | WATCH/MULTI/EXEC on one slot-owning primary |
| Using multi-key Lua/Functions? | KEYS declared, no hidden cross-slot access |
| Do multi-node pipelines handle partial failures? | Per-command futures/operation IDs |
| Are stale replica reads acceptable? | Explicit consistency contract |
| Can failover lose latest writes? | RPO, replication lag, idempotency/reconciliation |
| Are slot coverage and replicas sufficient? | cluster_state, slots_ok, node health |
| Are cluster bus and advertised ports correct? | Connectivity/ACL/TLS/DNS from every client |
| Is there a reshard runbook? | Pre/post checks, migration tracking, rollback |
| Are hot keys/slots monitored? | CPU/RAM/QPS p99 per node/partition |
| Is persistence/backup scoped properly? | Per-shard backup/restore drills |
| Is there a key schema migration plan? | Old/new mapping, dual-write/cutover/TTL/reconciliation |

### 16.3. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Redis Cluster hashes keys directly by primary count." | Hashes into **16,384 slots**, then looks up the slot's primary owner. |
| "One slot holds exactly one key." | One slot can hold many keys. |
| "Adding a primary changes every key's slot." | A key's slot ID stays fixed; **slot ownership** can change. |
| "CRC16 is like Java String.hashCode()." | Redis uses CRC16/XMODEM on bytes; Java hashCode differs. |
| "Two keys on the same node always allow MGET." | The server checks **same slot**, not just same node. |
| "Two keys with different hash tags definitely get different slots." | Modulo 16384 collisions can occur; verify actual slots. |
| "An empty tag {} still uses the next tag." | If the first pair is empty, Redis hashes the entire key. |
| "All keys of a tenant must share one tag." | Lumping a huge tenant into one slot easily causes hot slots. |
| "Hash tags create transactions." | Tags only co-locate keys; atomicity comes from commands/transactions/scripts. |
| "One large Redis key is split across all shards." | One key belongs to **one slot** and one owner primary. |
| "Both MOVED and ASK mean permanent owner changes." | MOVED updates routing; ASK is a temporary redirect during migration. |
| "Cluster-aware GET is a cluster-wide read snapshot." | Each read has its own timing/route; replicas can be stale. |
| "Pipelining makes cross-slot MGET a transaction." | Pipelining does not make cross-slot commands atomic. |
| "Redis Cluster supports SELECT 1 like standalone." | Redis Cluster only uses **database 0**; use prefixes/key schemas. |
| "Since replicas exist, ACKed writes can never be lost." | Replication is usually async; failover can lose writes. |
| "Replicas are backups." | Accidental deletes/corruption propagate to replicas; separate backups are needed. |
| "Changing the tag in code migrates the keys." | Changing tags can change slots and requires data migration. |
| "CROSSSLOT means keys were lost." | It is a command scope error, not evidence of missing data. |

### 16.4. Self-Check Questions

1. Why doesn't Redis Cluster use **hash(key) % primary count**?
2. How many hash slots does Redis Cluster have? What is the slot ID range?
3. Can one key belong to two slots at the same time?
4. Must a primary own a contiguous slot range?
5. How does CRC16/XMODEM differ from Java String.hashCode()?
6. For **cart:{u42}:items** and **cart:{u42}:version**, which portion does Redis hash?
7. Which portion of **x{}{u42}** is hashed, and why?
8. Do two keys with different tags necessarily get different slots?
9. Which command checks the exact slot of a key?
10. Why can a multi-key MGET fail with CROSSSLOT even when all keys reside on the same node?
11. What does **redis-cli -c** do? Does it provide cross-slot atomicity?
12. Can a Lua transaction access two primaries simultaneously to uphold an invariant?
13. Why is tagging millions of keys with **{all}** usually a bad idea?
14. Does adding a primary and resharding change the slot ID of existing keys?
15. When does a client receive **ASK**, and what must it do before the redirected command?
16. How does **MOVED** differ from **ASK** regarding topology refreshes?
17. Why can one very hot key still bottleneck a primary even when Cluster has many nodes?
18. Is a promoted replica guaranteed to retain every write ACKed by the old primary?
19. Why can a GET from a replica be stale right after a SET on the primary?
20. After changing a key from **user:{tenant}:42** to **user:{tenant:42}:main**, what is required besides updating code?
21. In Java Lettuce, which client should be used for Cluster? Why is standalone RedisClient insufficient?
22. When a pipeline writes to three nodes and one node times out, can you retry all of them?
23. Does Redis Cluster use database 1 and SELECT like standalone?
24. Do hash slots automatically enforce tenant access permissions?
25. When seeing CLUSTERDOWN, what do you check before considering changing the key schema?

### 16.5. Suggested Answers

1. Changing the primary count would shift many keys' destinations; Redis uses an intermediate slot layer.
2. **16,384 slots**, IDs from **0 to 16383**.
3. **No**, a specific key maps to one slot based on its key name.
4. **No**, an owner can hold multiple slot ranges.
5. Redis uses CRC16/XMODEM on the bytes of the key name/tag modulo 16384.
6. Only **u42**.
7. Hashes the entire key name because the first brace pair is empty.
8. No; CRC16 modulo values can collide.
9. **CLUSTER KEYSLOT key**.
10. Redis Cluster checks for the same slot, not just the same physical owner.
11. Follows redirects; does not create cluster-wide transactions.
12. No; multi-key scripts require a valid shared slot.
13. Concentrates load and capacity into one slot/one primary.
14. Slot ID stays the same; slot owner can change.
15. During temporary migration; send **ASKING** on the connection to the target node before sending the command.
16. MOVED reports a new route/owner, typically triggering a slot map refresh; ASK does not change long-term ownership.
17. Redis does not automatically split a single key's fields/values across multiple primaries.
18. No, because replication is asynchronous and failover may pick a lagging replica.
19. The replica has not yet received/applied the new write.
20. Migrate data/TTL, manage writers/readers, cut over, reconcile, and plan rollback.
21. **RedisClusterClient**; it routes and manages topology by slot.
22. Do not blindly retry non-idempotent commands; use operation IDs and verify each command's state.
23. No; Cluster only uses **DB 0**—use namespaces in key names.
24. No, access permissions must be enforced with ACLs and application logic.
25. Check slot coverage, owners, node health, cluster bus/network, and failover state.

### 16.6. Implementing the Slot Calculation Function in Java to Understand the Algorithm

The example below applies only to **UTF-8 encoded key names**, including hash tags. It illustrates CRC16/XMODEM rather than replacing Lettuce's built-in routing:

~~~java
import java.nio.charset.StandardCharsets;

public final class RedisHashSlot {
    private RedisHashSlot() {}

    public static int slot(String key) {
        int open = key.indexOf('{');
        if (open >= 0) {
            int close = key.indexOf('}', open + 1);
            if (close > open + 1) {
                key = key.substring(open + 1, close);
            }
        }

        byte[] bytes = key.getBytes(StandardCharsets.UTF_8);
        int crc = 0; // CRC16/XMODEM: init 0x0000, poly 0x1021.
        for (byte data : bytes) {
            crc ^= (data & 0xFF) << 8;
            for (int bit = 0; bit < 8; bit++) {
                if ((crc & 0x8000) != 0) {
                    crc = ((crc << 1) ^ 0x1021) & 0xFFFF;
                } else {
                    crc = (crc << 1) & 0xFFFF;
                }
            }
        }
        return crc & 0x3FFF; // CRC16 modulo 16384.
    }

    public static void main(String[] args) {
        String a = "cart:{user42}:items";
        String b = "cart:{user42}:version";
        String c = "cart:{user43}:items";
        System.out.println(slot(a));
        System.out.println(slot(b)); // Same as slot(a).
        System.out.println(slot(c)); // May differ.
    }
}
~~~

**Cross-check results with CLUSTER KEYSLOT on the same keys.** If using a non-UTF-8 key serializer or different Unicode handling, results may differ because Redis hashes **the actual bytes sent**. In production, rely on a proven Redis client's routing/hash slot mechanism rather than maintaining a parallel custom implementation.

### 16.7. Architecture Design Exercise

Design a Redis Cluster for an e-commerce platform with:

~~~text
2 million users with shopping carts (String/Hash)
200,000 SKUs with stock (String)
10,000 order requests/second
Some SKUs bought heavily during flash sales
Product cache rebuildable from SQL
Payment/order transactions authoritative in PostgreSQL
~~~

Present:

1. Key schema and hash tags for **cart items + cart version**.
2. Key schema for **stock + idempotency marker** per SKU or reservation.
3. Analysis of why all keys should not be tagged with **{shop}**.
4. Single-key commands that can scatter vs. multi-key operations needing the same slot.
5. How to handle a **flash-sale hot SKU** when one slot gets extremely hot.
6. **Reshard** procedure when adding a primary: observing slot owners, MOVED/ASK, and post-checks.
7. Java Lettuce routing, timeouts, and retries after partial pipeline failure.
8. Measures for Redis failover: replication lag, idempotency, outbox/SQL, backup/DR.
9. Metrics to detect **hot nodes**, **hot keys**, **replica lag**, and **CROSSSLOT**.

Critical evaluation criteria: the solution must preserve **non-negative stock, never process the same request ID twice, and never treat Redis cache as a financial transaction authority**. All Redis commands succeeding in a lab does not prove these invariants hold under network/failover failures.

**Conclusion:** Redis Cluster shards data via the model **key → CRC16/XMODEM (or hash tag portion) → one of 16,384 hash slots → primary owning the slot**. This enables horizontal scaling and slot migration during rebalancing without changing key slot IDs. **Hash tags** keep keys needing multi-key transactions in the same slot, though overly broad usage creates hot slots; **MOVED/ASK** help clients keep up with topology during resharding, but do not create cross-shard atomicity. When building Java applications, use a Cluster-aware client, verify real slots, measure load skew/hot keys, handle retries/idempotency, and separate replication/failover from durability/backup requirements.
