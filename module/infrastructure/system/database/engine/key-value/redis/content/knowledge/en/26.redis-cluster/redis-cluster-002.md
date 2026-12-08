# CRC16, Hash Tags, and Co-Located Key Design in Redis Cluster

**Redis Cluster** distributes data across multiple primaries by dividing the keyspace into **16,384 hash slots**, numbered from **0 to 16,383**. Every key belongs to exactly one slot, and each primary is assigned a set of slots to manage. Redis uses **CRC16/XMODEM** to compute the slot from a key; **hash tags** inside curly braces **{...}** can be used to force differently named keys into the same slot.

The mechanism sounds simple, yet it governs a great deal: **MGET/MSET**, **WATCH/MULTI/EXEC**, **Lua/Redis Functions**, multi-key queries, Java client routing, resharding, hot keys, and scaling costs. An application can run fine on standalone Redis yet hit **CROSSSLOT** immediately upon moving to Cluster if keys that must be operated on together were placed in different slots.

This lesson belongs to the **Redis Cluster** chapter of the Redis module, focusing on slot-allocation math, hash tag syntax, designing key groups around consistency boundaries, testing with **CLUSTER KEYSLOT**, and Java/Lettuce practices. There is no single optimal hash tag formula for every system: you must balance **multi-key operation correctness** against **load distribution capability**.

## 1. Learning Objectives

After this lesson, learners can:

1. State why Redis Cluster uses **16,384 hash slots** instead of mapping each key directly to each server.
2. Explain the formula **CRC16(XMODEM) % 16384** and how Redis processes **key bytes**.
3. Describe how Redis finds the **first valid hash tag** in a key.
4. Predict behavior for empty tags, missing braces, multiple brace pairs, or nested braces.
5. Use **CLUSTER KEYSLOT** to verify whether keys share the same slot.
6. Explain why **same primary does not imply same slot**.
7. Distinguish **CROSSSLOT** from **MOVED**, **ASK**, and **TRYAGAIN**.
8. Design keys for the same user, cart, order, or aggregate requiring multi-key operations.
9. Recognize hot slots, hot shards, and the risk of collapsing an entire tenant into one tag.
10. Write a Java utility to compute slots or check slots through a Cluster client.
11. Design transactions/scripts with declared keys placed in the right slot.
12. Plan key renaming, resharding, backups, and key distribution observation without disrupting live traffic.

## 2. What Problem Do Hash Slots Solve?

With three primaries and millions of keys, Redis needs a mechanism to decide which key belongs to which node. Hash slots provide an intermediate layer:

~~~mermaid
flowchart TD
    K["Redis key"] --> H["CRC16 or CRC16 of hash tag"]
    H --> S["slot = CRC16 mod 16384"]
    S --> M["Slot → primary mapping table"]
    M --> A["Primary A"]
    M --> B["Primary B"]
    M --> C["Primary C"]
~~~

Illustrative assignment table (**for demonstration only**):

| Primary | Managed slots |
| --- | --- |
| Node A | 0–5460 |
| Node B | 5461–10922 |
| Node C | 10923–16383 |

Redis Cluster can assign slots **non-contiguously**; the example above merely helps visualize it. When adding or removing primaries, Cluster can transfer ownership of a subset of slots instead of changing the hash formula for all keys.

### 2.1. Slot Is the Unit of Routing and Migration

A Cluster-aware client knows a key's slot and finds the primary responsible for that slot. During resharding, Redis moves the keys of the relevant slot to another node and updates the slot ownership map.

**A key does not change its slot number when nodes change.** The CRC16 formula and hash tag stay the same; only the node managing the slot may change.

### 2.2. A Slot Is Not an Independent Database

A slot has no separate schema, separate TTL, or separate transaction log. It is a routing label. One slot can hold many keys across many namespaces; one key, large or small, always belongs to one slot.

### 2.3. Redis Cluster Typically Supports Only Database 0

Do not rely on SELECT 1, SELECT 2 like standalone Redis's multiple logical databases. Use **key namespaces** to separate applications, tenants, and data types.

## 3. The CRC16/XMODEM Algorithm

If a key **has no valid hash tag**, Redis computes:

\[
\operatorname{slot}(key)=\operatorname{CRC16\_XMODEM}(\operatorname{bytes}(key)) \bmod 16384
\]

Core parameters of CRC16/XMODEM:

| Property | Value |
| --- | --- |
| CRC width | 16 bits |
| Polynomial | **0x1021** |
| Initial value | **0x0000** |
| Input reflected | No |
| Output reflected | No |
| XOR output | **0x0000** |
| Slot range | **0–16383** |

This is the specific CRC16 algorithm used by Redis Cluster; **CRC16/IBM, MODBUS, CCITT-FALSE, or CRC32** cannot substitute for it just because their names look similar.

### 3.1. A Familiar CRC Test Vector

For the ASCII bytes of the string **123456789**, CRC16/XMODEM is **0x31C3**, equal to 12739 in decimal. Since 12739 is less than 16384, a brace-free key with exact content **123456789** maps to slot **12739**.

You can verify this on a Redis Cluster:

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 123456789
~~~

Expected output:

~~~text
(integer) 12739
~~~

This is a computational check, not a promise that the primary at port 7000 owns slot 12739; **CLUSTER KEYSLOT** computes the slot and does not require the key to exist.

### 3.2. Redis Hashes Bytes, Not Normalized Display Text

For instance, two Unicode representations can look identical yet consist of **different UTF-8 byte sequences**. Without normalizing under a shared application contract, they can land in different slots.

In Java, CRC must be computed over the exact bytes the serializer sends to Redis, usually **UTF-8** for String keys. Do not use Java's hashCode, locale-sensitive transforms, or Unicode code point numbers instead of CRC.

### 3.3. Modulo 16,384 Does Not Replace Redis Node Lookup

Slot 12739 is not node 12739. To route requests, the client must hold the **slot ownership map** from the Cluster and handle topology changes. The slot result is stable per key, while **the primary address can change during resharding/failover**.

## 4. Hash Tags: Syntax and Effect

A hash tag is the portion between the first valid **{** and **}** according to Redis's rules. When a valid tag is present, Redis computes CRC16 solely on those bytes, **not on the entire key name**.

Example:

~~~text
user:{42}:profile
user:{42}:sessions
audit:{42}:recent
~~~

All three share tag **42**, hence:

\[
slot(user:\{42\}:profile)=
slot(user:\{42\}:sessions)=
slot(audit:\{42\}:recent)
\]

The text before and after the braces remains different, so **they do not overwrite the same key**. Hash tags change slot placement only, not key identity.

### 4.1. How Redis Finds the Tag

Redis locates the first **{**. Then it searches for the first **}** to the right of that opening brace.

- Closing brace exists with **at least one byte in between** → hash that exact inner substring.
- No closing brace → hash the entire key.
- Closing brace immediately follows opening brace, forming empty **{}** → hash the entire key.
- Does not continue searching subsequent brace pairs if the first pair is invalid.

This is a rule worth remembering; do not write a greedy regex parser looking for the "nicest" pair.

### 4.2. Edge Cases

| Key | String fed into CRC16 | Explanation |
| --- | --- | --- |
| **user:42:profile** | Entire key | No tag |
| **user:{42}:profile** | **42** | Valid tag |
| **cart:{42}:items** | **42** | Same tag as profile |
| **foo{bar}baz** | **bar** | Prefix/suffix do not affect slot |
| **{bar}** | **bar** | Tag spans entire key |
| **foo{bar}{zap}** | **bar** | Takes first valid pair |
| **foo{}{bar}** | Entire key | First pair empty; does not skip to bar |
| **foo{bar** | Entire key | Missing closing brace |
| **foo{{bar}}zap** | **{bar** | First opening brace, first closing brace |
| **foo}bar{zap}** | **zap** | Preceding `}` does not prevent finding `{` |

When generating real keys, avoid nested braces or empty brace pairs. They are valid key names but easily cause mismatches between **intended slot** and **actual slot**.

### 4.3. Tags Are Byte-Exact

Tags **user:42** and **42** are not equal; **User:42** and **user:42** also differ. Redis does not automatically normalize case or trim whitespace.

~~~text
profile:{user:42}
settings:{user:42}
profile:{42}
profile:{User:42}
~~~

Only the first two keys are **guaranteed** to share a slot due to identical tags. Other tags may coincidentally yield the same slot via CRC collision, but that does not form a reliable design contract.

## 5. Verifying with CLUSTER KEYSLOT

On a test Redis Cluster, run:

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'user:{42}:profile'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'session:{42}:token'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'user:{99}:profile'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'user:42:profile'
~~~

The first two outputs **must match** because they share tag 42. The remaining two **must not be assumed identical or distinct** since CRC16 can collide across different inputs.

### 5.1. Key Need Not Exist

CLUSTER KEYSLOT calculates solely from the key name. It can be called for keys not yet created; this is how you validate a design **before writing real data**.

### 5.2. Do Not Confuse Slot Number with Node Number

After computing the slot, you can inspect the topology:

~~~bash
redis-cli -c -p 7000 CLUSTER SHARDS
redis-cli -c -p 7000 CLUSTER SLOTS
redis-cli -c -p 7000 CLUSTER INFO
~~~

**CLUSTER SHARDS** is supported in newer Redis versions (Redis 7.0+); **CLUSTER SLOTS** is available in older versions. On managed Redis, topology inspection permissions and capabilities depend on the provider.

### 5.3. Do Not Use KEYS in Production to Find Slots

To check the slot of **one key**, call CLUSTER KEYSLOT. To observe key distribution across slots, use telemetry/metadata or controlled per-slot operations—never scan the entire cluster with KEYS * during peak hours.

## 6. How Same Slot, Same Primary, and Same Key Differ

| Relationship | Guaranteed same slot? | Eligible for a server-side multi-key command? |
| --- | --- | --- |
| Two identical key names | Yes | Yes for slot, though semantics depend on command |
| Two differently named keys with identical tags | Yes | Usually satisfies slot constraint |
| Two keys with different tags, accidental CRC collision | Possibly | If actually same slot, server treats them as same slot |
| Two keys on the same primary but different slots | **No** | **No** for multi-key commands requiring same slot |
| Two keys on two different primaries | Cannot share a slot in steady ownership state | No for server-side multi-key atomic operations |
| A key in a migrating slot | Slot stays the old number | Must account for migration/redirection state |

### 6.1. One Primary Holds Multiple Slots

For instance, Node A holds slots 100 and 101. Two keys in slots 100 and 101 **cannot automatically be MGET/MSET in a single Cluster command** simply because both sit on Node A.

Redis Cluster enforces **slot equality**, not just who currently manages the node.

### 6.2. Hash Collisions Differ from Hash Tag Design

Because there are only 16,384 slots, many keys can share a slot without matching tags. Yet a designer should rely on **explicit tags**, not on today's accidental CRC result, to group aggregates.

### 6.3. One Slot Is Not an Implicit Transaction

Keys in the same slot are merely eligible to be processed by primitives supporting multi-key execution. Two separate SET calls are still not atomic; you need MSET, MULTI/EXEC, Lua/Redis Functions, or an appropriate transaction mechanism.

## 7. CROSSSLOT: Common Error When Migrating from Standalone to Cluster

Try:

~~~redis
MGET user:42:profile user:42:settings
~~~

On standalone, Redis can execute the command because there is no slot partitioning constraint. On Cluster, two similarly named keys **do not imply the same slot**. If slots differ, the server may return:

~~~text
(error) CROSSSLOT Keys in request don't hash to the same slot
~~~

Fix the design:

~~~redis
MGET user:{42}:profile user:{42}:settings
~~~

Both keys share the hash tag, avoiding a CROSSSLOT error caused by different slots. However, the command still must be sent to the right node and the data must have the right types.

### 7.1. redis-cli -c Does Not Fix CROSSSLOT

The **-c** flag of redis-cli helps follow appropriate Cluster redirections. It **does not rename keys**, combine different slots into a transaction, or make a cross-slot MGET valid.

### 7.2. Some Libraries May Emulate Scatter–Gather

Cluster-aware clients may automatically split a logical operation into multiple commands across different nodes and merge results, depending on the API and version. In that case, those are **multiple server commands**, without necessarily providing the atomicity or consistent snapshot of a single multi-key Redis command.

Do not rely on driver emulation when business logic requires a real transaction; check documentation and run integration tests on the driver in use.

## 8. Operations Where Same-Slot Must Be Considered

| Command / feature | Which keys' slots must be checked? | Notes |
| --- | --- | --- |
| **MGET, MSET** | All keys in one command | Same slot in Cluster |
| **RENAME, RENAMENX** | Source and destination | Cross-slot rename is disallowed |
| **COPY** | Source and destination | Multi-key/routing constraints |
| **SUNION, SINTER, SDIFF** | Source Sets | Same slot |
| **SUNIONSTORE, SINTERSTORE** | Sources and destination | Same slot |
| **ZUNION, ZINTER, ZDIFF** | Involved Sorted Sets | Same slot |
| **ZUNIONSTORE, ZINTERSTORE** | Inputs and destination | Same slot |
| **LMOVE** | Source/destination Lists | Same slot |
| **BLMOVE** | Source/destination Lists | Same slot |
| **BLPOP / BRPOP** | Keys in the same command | Choose keys in the same slot |
| **XREAD / XREADGROUP** | Streams read in the same command | Same slot if multiple Streams |
| **WATCH + MULTI/EXEC** | Transactional keys | Design in same slot |
| **EVAL / EVALSHA / FCALL** | All keys accessed by script/function | Declare KEYS and keep same slot |

This table describes common constraints; newer commands and client support may vary by version. Check command metadata and verify with **CLUSTER KEYSLOT** before using multi-key transactions in production.

### 8.1. Independent Reads/Writes Can Scatter Across Slots

~~~redis
GET user:42:profile
GET user:99:profile
~~~

These are **two single-key commands** and can be sent by a Cluster-aware client to different primaries. There is no need to force two users' keys into one slot just so Java can GET them sequentially.

### 8.2. Same Slot Is Necessary, Not Sufficient

Even when keys share a slot, a transaction/script can be rejected or fail due to:

- Wrong data type.
- Slot currently being migrated (resharding).
- Script accessing undeclared keys.
- ACL denying command/key.
- Redis node being read-only, loading, or not owning the slot.
- Misconfigured driver and timeouts.

Do not treat a single matching CLUSTER KEYSLOT output as proof that every operation is guaranteed to succeed.

## 9. Name Keys by Aggregate, Not Merely by Data Type

A solid key design often has three parts:

~~~text
<app-prefix>:<data-type>:{<aggregate-id>}:<component>
~~~

Example:

~~~text
shop:cart:{cart:1001}:items
shop:cart:{cart:1001}:coupon
shop:cart:{cart:1001}:version
shop:cart:{cart:1001}:lock
~~~

Different components can be processed by multiple commands in the same slot. Different carts have different tags, enabling load distribution.

### 9.1. Choose an Aggregate ID with the Right Semantics

An **aggregate** is a group of data needing to uphold invariants within one consistency boundary. Common choices:

| Business domain | Suggested tag | Why |
| --- | --- | --- |
| A shopping cart | **{cart:1001}** | Cart-related keys need joint updates |
| A user | **{user:42}** | Profile, session index, cache version |
| An order | **{order:9281}** | Status, small index, idempotency trace |
| A product | **{sku:AB12}** | Stock or metadata for one SKU |
| A small tenant | **{tenant:alpha}** if clearly justified | Same-tenant transactions, but evaluate hot shard risk |
| A logical partition | **{event:bucket-07}** | Intentional load splitting, trading off cross-bucket multi-key |

There is no reason for every key in Redis to share a tag just to make MGET easy.

### 9.2. Keep Tags Consistent Across All Services

If OrderService uses tag **{order:9281}** while BillingService uses **{9281}**, the two keys are **not guaranteed** to share a slot even though both represent order 9281.

Define a shared key-building contract across services: format, namespace, ID normalization, brace escaping, and version migration.

### 9.3. Namespaces Outside the Hash Tag

~~~text
shop:prod:cart:{cart:1001}:items
shop:test:cart:{cart:1001}:items
~~~

These two keys have **different names yet share a slot** because the tag is identical. If you need environment isolation, use separate Clusters/instances at the infrastructure level. If forced to share a Cluster, consider placing the environment name **inside the tag** to avoid forcing both environments into the same slot:

~~~text
shop:prod:cart:{prod:cart:1001}:items
shop:test:cart:{test:cart:1001}:items
~~~

Do not change key naming conventions arbitrarily because changing the tag also **changes the slot**.

## 10. Example: Cart Key Group in the Same Slot

Suppose an API updates a shopping cart and coupon:

~~~text
cart:{cart:1001}:items     (Hash)
cart:{cart:1001}:coupon    (String)
cart:{cart:1001}:version   (String integer)
~~~

Check:

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{cart:1001}:items'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{cart:1001}:coupon'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{cart:1001}:version'
~~~

All three share hash tag **cart:1001**.

### 10.1. Updating Multiple Keys in One Transaction

In a Redis CLI connected to the right primary owning that slot, for illustration:

~~~redis
MULTI
HSET cart:{cart:1001}:items sku-7 2
SET cart:{cart:1001}:coupon SPRING10
INCR cart:{cart:1001}:version
EXEC
~~~

This command set can execute within a Redis Cluster transaction because all keys share the same slot. Note:

- Commands inside MULTI return **QUEUED** until EXEC.
- A runtime error during EXEC **does not roll back** other successful commands.
- Losing the EXEC reply still creates an **uncertain outcome**; do not blindly retry non-idempotent operations.
- Hash tags do not replace business invariant checks, access control, or idempotency.

### 10.2. A Single Hash Can Be Even Simpler

Instead of three keys, if the data can be represented cleanly, the application can use one Hash:

~~~text
cart:{cart:1001}:state
  coupon  -> SPRING10
  version -> 5
  item:sku-7 -> 2
~~~

One key naturally resides in one slot, reducing multi-key issues, though you must consider:

- TTL applies to the whole key or per-field TTL capabilities of the Redis version.
- Field count / Hash size.
- Degree of independent updates needed.
- Permissions and business logic when modifying certain fields.
- Reply size when calling HGETALL.
- Hot key risk if one cart receives heavy writes.

**Hash tags are a tool**, not a mandatory reason to split data into multiple keys.

## 11. Example: Per-User Session, Profile, and Cache Version

A Java service may manage:

~~~text
account:{user:42}:profile
account:{user:42}:session-list
account:{user:42}:cache-version
account:{user:99}:profile
account:{user:99}:session-list
account:{user:99}:cache-version
~~~

User 42's three keys share a slot, and user 99's three keys share another slot **by design intent**. However, slot collisions between user 42 and user 99 can still occur by chance; Redis only has 16,384 slots, so you cannot demand a dedicated slot per user.

### 11.1. Cases Requiring Co-Location

- When needing WATCH over profile and cache-version.
- When a transaction updates both session index and session metadata.
- When a script checks version and then mutates multiple keys.
- When performing MGET/MSET over multiple String keys of one user.

### 11.2. Cases Not Requiring Co-Location

If the profile is a single String key and sessions are handled independently, many single-key GET/SET operations can use different slots and remain completely correct.

**Do not group too broadly** just because keys belong to the same user if a large user creates a hot slot or datasets have distinct lifecycles.

### 11.3. TTL and Data Lifecycle

Redis TTL is attached per key. Same slot **does not imply shared TTL**. When deleting an entire account, the application needs a proper procedure for the list of related keys—do not assume DEL on one key deletes sibling keys sharing the tag.

## 12. Example: Inventory and Reservation for an SKU

Suppose we must check SKU inventory and write a reservation idempotency marker:

~~~text
stock:{sku:AB12}:available
stock:{sku:AB12}:reservations
stock:{sku:AB12}:request-ids
~~~

The keys share a slot, allowing a script or transaction to manipulate them on the same primary.

### 12.1. Preserving the Invariant for a Product

When a request wants to reserve 2 units of inventory, the logic must check available >= 2, then decrement available and record the reservation within one controlled synchronous operation.

An appropriate Lua script or Redis Function can perform the check/update across **declared KEYS in the same slot**.

### 12.2. Trade-Off When an SKU Is Extremely Hot

If an SKU receives tens of thousands of writes/sec, all operations for that SKU must route to the same slot/primary to preserve atomic consistency.

Using **{sku:AB12}** is semantically sound yet can create a hot key/hot slot. Splitting an SKU into multiple buckets increases throughput at the expense of the global inventory invariant: this requires segmented reservation architectures, quota allocation, database transactions, or reconciliation.

### 12.3. Do Not Pull the Entire Catalog into One Tag

Mistake:

~~~text
stock:{all-skus}:AB12
stock:{all-skus}:XY98
stock:{all-skus}:MN77
~~~

Every SKU is forced into a single slot; adding primaries cannot split that slot. Better to partition **by SKU or by an intentional partition**.

## 13. Cross-Aggregate Transactions: Boundaries Must Be Explicit

Example of transferring 10 points between two accounts:

~~~text
wallet:{user:42}:balance
wallet:{user:99}:balance
~~~

These are two different aggregates. There is no guarantee both keys share a slot, so a MULTI/EXEC across both accounts cannot be treated as a valid Redis Cluster transaction.

### 13.1. Wrong Approach: Forcing the Entire System into One Tag

~~~text
wallet:{global}:user42
wallet:{global}:user99
wallet:{global}:user100
~~~

It lets some multi-key commands share a slot, but **all wallets** sit in a single slot. As account counts grow, it severely degrades horizontal scalability and creates a single hotspot.

### 13.2. The Right Approach Depends on Requirements

- Use a transactional/ledger database with unique operation IDs when financial invariants and recovery are required.
- Use outbox, saga, or compensation when workflows span multiple aggregates.
- Break the operation into idempotent, stateful steps with reconciliation.
- Use Redis Cluster purely as a cache/projection if the source of truth requires stronger transactions.

**Same slot does not give Redis ACID transactions equivalent to SQL or across shards.** Redis MULTI/EXEC does not even roll back runtime errors like an SQL transaction with rollback.

### 13.3. Pick Aggregate Boundaries Before Picking Tags

An effective question: "Which keys strictly must be processed together in **a single Redis command/transaction**?" Only then choose the minimal hash tag encompassing those keys.

## 14. Designing Hash Tags to Avoid Hot Slots and Hot Shards

A **hot key** is a key with load exceeding desired capacity. A **hot slot** is a slot with excessive aggregate load or data volume. A **hot shard** is a primary bearing too much load from one or more slots.

Not every hot shard is caused by hash tags; uneven slot assignment, oversized keys, or a single expensive command can also be culprits.

### 14.1. Patterns That Concentrate Load

~~~text
cache:{shared}:user:1
cache:{shared}:user:2
cache:{shared}:user:3
...
cache:{shared}:user:1000000
~~~

Because of the shared tag **shared**, one million keys land in one slot. Adding primaries or resharding **cannot split the `shared` slot across multiple primaries**. Moving the whole slot to another node just relocates the hotspot.

A similar case:

~~~text
tenant:{tenant:largest-customer}:order:1001
tenant:{tenant:largest-customer}:order:1002
...
~~~

Tagging by tenant may work fine for small tenants but causes a bottleneck when one large tenant dominates traffic.

### 14.2. Tag by the Smallest Entity Sufficient for Consistency

~~~text
order:{tenantA:order1001}:state
order:{tenantA:order1001}:items

order:{tenantA:order1002}:state
order:{tenantA:order1002}:items
~~~

Keys of each order share a slot; multiple orders can spread across the Cluster.

### 14.3. Controlled Bucketing

If a workload can be processed independently by bucket:

~~~text
analytics:{campaign42:b00}:counters
analytics:{campaign42:b01}:counters
analytics:{campaign42:b02}:counters
...
~~~

Each bucket can land in a different slot; the application aggregates results from multiple keys across multiple commands.

**Trade-off:** you cannot run a standard Redis Cluster transaction to atomically update all buckets when they reside in different slots. Cross-bucket aggregation must accept eventual consistency or use another source of truth/design.

### 14.4. Do Not Assume Different Tags Always Yield Different Slots

There can be vastly more than 16,384 tags, so collisions are normal. Different hash tags **generally help scatter keys**, rather than providing a one-to-one mapping between entities and slots.

## 15. Checking Data Distribution Before Production

An application can follow the formula correctly yet still design keys that concentrate load onto a single primary.

### 15.1. Three Capacity Questions

1. **Key count**: How many keys exist per slot and per primary?
2. **Memory size**: Do key sizes vary drastically?
3. **Operations/sec**: Which slots concentrate writes or heavy commands?

Even key counts **do not guarantee** even throughput and memory: one key holding a Sorted Set with millions of members outweighs thousands of small Strings.

### 15.2. Inspecting Slots in a Cluster

Useful administrative/inspection commands:

~~~bash
redis-cli -c -p 7000 CLUSTER SHARDS
redis-cli -c -p 7000 CLUSTER INFO
redis-cli -c -p 7000 CLUSTER COUNTKEYSINSLOT 12000
~~~

**CLUSTER COUNTKEYSINSLOT** returns the number of keys in a specific slot on the queried node, per Cluster semantics. Do not infer overall load from a single number. Query the appropriate node, and during migration account for slot state.

### 15.3. Measuring Hotspots via Application and Monitoring Systems

Collect:

- Request counts by prefix/aggregate type.
- Command rate and latency per primary.
- Redis CPU, network egress, used memory.
- Hot key analysis using safe/appropriate tools.
- Rate of CROSSSLOT/MOVED/ASK/TRYAGAIN.
- Reshard/failover duration and retries.
- Sizes of Hash/Set/ZSet/Stream across key groups.

Never use **KEYS \*** on a heavily loaded Cluster to scan the entire dataset just to count keys per slot.

## 16. Hash Tags Are Not an Authorization Mechanism

Redis inspects hash tags to **route keys**, not to authenticate users or authorize tenants.

### 16.1. Key Names Can Leak Information

If a tag contains an email, phone number, token, or sensitive identifier, key names may appear in logs, metrics, traces, diagnostic commands, or backup tools.

Use internal opaque IDs or non-sensitive IDs; secrets belong in dedicated storage and authorization layers.

### 16.2. Guarding Against Key Injection and Unintended Tag Collisions

If unsanitized userId input is concatenated directly:

~~~text
prefix:{userId}:profile
~~~

an input containing **}**, **{**, or delimiters can make Redis parse a tag different from what was intended.

Validate/encode userId against an allowed character set, build keys through a consistent key builder, and never let clients freely pick key names that could access another tenant's data.

### 16.3. Business Correctness Lies Outside Hash Slots

Two keys sharing a slot does not mean an API is allowed to read both. Redis ACLs support key pattern permissions, yet the application must still enforce subject, tenant ownership, and per-request access limits.

## 17. Resharding: Hash Tags Do Not Pin Keys to a Primary Forever

When scaling primaries up or down, the Cluster can move a slot to another node.

~~~mermaid
flowchart LR
    A["Key cart:{cart:1001}:items"] --> S["Slot 9000 (example)"]
    S -->|"Before reshard"| P1["Primary A"]
    S -->|"After reshard"| P2["Primary B"]
~~~

Do not hardcode node hostnames based on hash tags or slot numbers. Cluster-aware clients must update topology when receiving redirections.

### 17.1. Two Same-Tag Keys Still Move Within One Slot

Because they share a slot, those keys move under the same slot ownership. However, **physical key movement is neither instantaneous nor atomic across the entire slot**: during migration, keys may temporarily sit across source and destination.

Multi-key operations can encounter transient errors when Redis cannot satisfy temporary distribution conditions, leading to **ASK** or **TRYAGAIN**.

### 17.2. Do Not Treat a Migrating Slot as Steady State

Before running a critical transaction, the client must enforce retries/bounded backoff and recognize uncertain outcomes. On write timeouts, never unconditionally retry non-idempotent commands.

### 17.3. Do Not Rename a Tag to "Auto-Migrate" Data

Changing **{cart:1001}** to **{cart:1001:v2}** changes **the key name and potentially the slot**, not a Cluster resharding command.

If a schema migration is needed, migrate data, TTLs, pointers/indexes, and read/write traffic according to plan; do not just swap the key builder and hope Redis reads old keys automatically.

## 18. MOVED, ASK, TRYAGAIN, and CROSSSLOT: Four Distinct Error Categories

All of these responses can appear around Redis Cluster, yet **they must not be handled as a single generic error**.

| Response | Typical meaning | Action |
| --- | --- | --- |
| **CROSSSLOT** | A command uses keys belonging to different slots | Fix key design or split command; do not retry verbatim forever |
| **MOVED** | Slot belongs to another node under current topology | Update routing table, send command to new owner |
| **ASK** | Slot/key is mid-migration and needs temporary redirect | Send ASKING to destination then send command; do not treat as permanent ownership |
| **TRYAGAIN** | Transient condition, often related to migration/multi-key | Bounded retry with backoff, respecting idempotency |
| **CLUSTERDOWN** | Cluster cannot serve some requests per state/config | Diagnose cluster health, slot coverage, and node availability |

### 18.1. MOVED: Update Routing

Illustrative error:

~~~text
-MOVED 3999 127.0.0.1:7001
~~~

The client should look up the node owning slot 3999. A Cluster-aware driver can handle this automatically, though the application still needs to understand retries and timeouts.

### 18.2. ASK: Temporary Redirection

Example response:

~~~text
-ASK 3999 127.0.0.1:7002
~~~

A Cluster-supporting client executes logic equivalent to:

~~~text
1. Receive ASK.
2. Open or use connection to destination.
3. Send ASKING on that connection.
4. Send the redirected command to destination.
5. Do not update full slot ownership as with MOVED.
~~~

Do not send ASKING to an arbitrary node outside an ASK context.

### 18.3. TRYAGAIN When Multi-Key Hits a Migrating Slot

Even when two keys share a tag, during a reshard Redis may ask to retry if the keys needed by the command are temporarily split in a way that cannot be safely processed. Retries require **bounded backoff**; do not promise uninterrupted completion of transactions across the entire resharding window.

### 18.4. CROSSSLOT Is a Different Kind of Design Error

If two keys map to different slots, **waiting 10 seconds or increasing timeouts will not put them in the same slot**. You must fix the operation or key namespace, unless the client offers an explicit scatter-gather API that does not require atomicity.

### 18.5. Retrying Non-Idempotent Writes Requires an Operation ID

If the client sent EXEC/EVAL/INCRBY and lost the reply, do not conclude the server never executed it. MOVED/ASK are routing signals with explicit responses; a timeout after sending a command can produce an **indeterminate outcome**.

Critical workflows require operation IDs, idempotent deduplication, transaction logs, or reconciliation. Driver retries must not replace business policies.

## 19. Java: Computing CRC16/XMODEM and Parsing Hash Tags Yourself

Applications usually rely on Cluster-aware drivers instead of implementing topology manually. Still, a **pure slot-calculation** utility is very helpful for verifying key-building contracts in unit tests.

The Java 17+ example below computes CRC16/XMODEM over **UTF-8 bytes**, selecting the tag per the exact rule of **first `{` and first following `}`**.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Objects;

public final class RedisClusterSlot {
    private static final int SLOT_COUNT = 16384;

    private RedisClusterSlot() { }

    public static int keySlot(String key) {
        Objects.requireNonNull(key, "key");
        byte[] keyBytes = key.getBytes(StandardCharsets.UTF_8);
        byte[] hashInput = selectHashInput(keyBytes);
        int crc = crc16Xmodem(hashInput);
        return crc % SLOT_COUNT;
    }

    private static byte[] selectHashInput(byte[] key) {
        int open = -1;

        for (int i = 0; i < key.length; i++) {
            if (key[i] == (byte) '{') {
                open = i;
                break;
            }
        }

        if (open == -1) {
            return key;
        }

        for (int close = open + 1; close < key.length; close++) {
            if (key[close] == (byte) '}') {
                // Empty {} means hash the entire key.
                if (close == open + 1) {
                    return key;
                }
                return Arrays.copyOfRange(key, open + 1, close);
            }
        }

        // Missing closing brace -> hash the entire key.
        return key;
    }

    public static int crc16Xmodem(byte[] bytes) {
        int crc = 0x0000;

        for (byte value : bytes) {
            crc ^= (value & 0xFF) << 8;

            for (int i = 0; i < 8; i++) {
                if ((crc & 0x8000) != 0) {
                    crc = ((crc << 1) ^ 0x1021) & 0xFFFF;
                } else {
                    crc = (crc << 1) & 0xFFFF;
                }
            }
        }

        return crc;
    }

    public static void main(String[] args) {
        String a = "cart:{cart:1001}:items";
        String b = "cart:{cart:1001}:version";
        String c = "cart:{cart:1002}:items";

        System.out.println(keySlot(a));
        System.out.println(keySlot(b));
        System.out.println(keySlot(c));

        if (keySlot(a) != keySlot(b)) {
            throw new AssertionError("Hash tags must share a slot");
        }

        int testVector = crc16Xmodem(
            "123456789".getBytes(StandardCharsets.US_ASCII)
        );
        if (testVector != 0x31C3) {
            throw new AssertionError("CRC16/XMODEM mismatch");
        }
    }
}
~~~

### 19.1. Why Use Bytes Instead of String.hashCode?

Redis hashes **the bytes received as the key name**. Java String.hashCode uses a different algorithm. In particular, Unicode characters can encode into multiple UTF-8 bytes; the utility above must use the exact serializer the application uses in order to match server slots.

### 19.2. The Utility Does Not Replace a Cluster-Aware Client

The keySlot function computes **the slot number**; it does not know which primary currently owns the slot, whether a node failed over, or whether migration is underway. Production applications need drivers that refresh topology and handle MOVED/ASK.

### 19.3. Testing Common Pitfalls

You can write unit tests:

~~~java
assert RedisClusterSlot.keySlot("cart:{x}:items")
    == RedisClusterSlot.keySlot("cart:{x}:version");

assert RedisClusterSlot.keySlot("foo{bar}baz")
    == RedisClusterSlot.keySlot("{bar}");

assert RedisClusterSlot.keySlot("foo{bar}{zap}")
    == RedisClusterSlot.keySlot("{bar}");

assert RedisClusterSlot.keySlot("123456789") == 12739;
~~~

**Never assert that two different tags definitely have different slots.** Because CRC16 modulo 16,384 has collisions, that is not a Redis invariant.

### 19.4. Do Not Use This Utility to Check Key Existence

keySlot only computes from the name. It does not call Redis to check existence, TTL, or data type.

## 20. Java: Safe and Consistent Key Builders

When multiple services access Redis Cluster, a shared key builder prevents each place from assembling prefixes/tags differently.

Java example:

~~~java
import java.util.Objects;

public final class CartKeys {

    private CartKeys() { }

    private static String checkedId(String cartId) {
        Objects.requireNonNull(cartId, "cartId");

        // Only allow simple IDs, avoiding braces and delimiters.
        if (!cartId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid cartId");
        }
        return cartId;
    }

    private static String tag(String cartId) {
        return "{cart:" + checkedId(cartId) + "}";
    }

    public static String items(String cartId) {
        return "shop:cart:" + tag(cartId) + ":items";
    }

    public static String coupon(String cartId) {
        return "shop:cart:" + tag(cartId) + ":coupon";
    }

    public static String version(String cartId) {
        return "shop:cart:" + tag(cartId) + ":version";
    }
}
~~~

Usage:

~~~java
String a = CartKeys.items("1001");
String b = CartKeys.coupon("1001");
String c = CartKeys.version("1001");

if (RedisClusterSlot.keySlot(a) != RedisClusterSlot.keySlot(b)
        || RedisClusterSlot.keySlot(b) != RedisClusterSlot.keySlot(c)) {
    throw new IllegalStateException("Cart keys are not colocated");
}
~~~

### 20.1. Validate IDs, Don't Just Escape Braces

This example only allows simple ASCII cartIds. Real systems may use UUIDs, ULIDs, or opaque IDs with a defined valid character set. Never take raw client-submitted input containing curly braces to form a hash tag and trust Redis to protect data permissions.

### 20.2. Tags Should Clearly Carry Domain and ID

A tag like **{cart:1001}** is generally easier to maintain than **{1001}**, because ID 1001 might exist for orders, users, invoices, or campaigns.

Keeping namespaces distinct prevents unrelated domains from accidentally being forced into the same slot.

### 20.3. Key Versioning and Schema Migration

If key formats are versioned:

~~~text
shop:v1:cart:{cart:1001}:items
shop:v2:cart:{cart:1001}:items
~~~

Both keys remain in the same slot because the tag stays unchanged. This can facilitate per-aggregate migration when a script/transaction needs to operate on both keys.

If you change **the tag** along with the schema, you must also plan for **cross-slot data migration**.

## 21. Lettuce RedisClusterClient: Picking the Right Node by Slot

With Redis Cluster, do not connect directly to an arbitrary node and assume it owns all keys. A cluster-aware client learns topology and routes by slot.

Java Lettuce example (verify exact API against your version):

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;

public final class ClusterCartReader {

    public void readExample() {
        RedisURI seed =
            RedisURI.create("redis://127.0.0.1:7000");

        RedisClusterClient client =
            RedisClusterClient.create(seed);

        try (StatefulRedisClusterConnection<String, String> connection =
                 client.connect()) {

            RedisAdvancedClusterCommands<String, String> cmd =
                connection.sync();

            String items = CartKeys.items("1001");
            String coupon = CartKeys.coupon("1001");

            System.out.println("items: " + cmd.hgetall(items));
            System.out.println("coupon: " + cmd.get(coupon));
        } finally {
            client.shutdown();
        }
    }
}
~~~

### 21.1. The Seed Endpoint Need Not Be the Final Node

The Cluster client can start from a seed endpoint and discover topology. After resharding/failover, the node holding a slot may change. Never manually cache key → hostname mappings indefinitely.

### 21.2. Do Not Treat Separate GETs as a Snapshot

The example calls **HGETALL** and then **GET** as two separate commands; they can observe two different points in time, and another client might update the coupon between the two reads.

To guarantee a snapshot/invariant, design an appropriate same-slot operation, such as a properly coordinated script or transaction.

### 21.3. Production Security

The code uses localhost for illustration and lacks TLS, ACLs, timeouts, and seed redundancy. Production requires authentication/authorization, connection lifecycle management, metrics, retries, and appropriate driver versions.

Never hardcode passwords in RedisURIs that get logged or committed to git.

## 22. Spring Data Redis: What Must Be Checked

Spring Data Redis works with Redis Cluster via drivers like Lettuce. However, **having the same RedisTemplate API does not mean every multi-key operation behaves identically to standalone Redis**.

### 22.1. Situations Prone to CROSSSLOT

~~~java
String key1 = "user:42:profile";
String key2 = "user:42:settings";

// In Cluster, two untagged keys may reside in different slots.
// A server-side MGET may be rejected if slots differ.
~~~

Whether Spring/Lettuce splits commands, routes, or emulates multi-key operations depends on the API and driver. Integration tests against a real Redis Cluster are mandatory—do not just mock RedisTemplate or test only on standalone Redis.

### 22.2. Use a Key Builder for All Multi-Key Workflows

~~~java
String profile = "user:{user:42}:profile";
String settings = "user:{user:42}:settings";
~~~

Construct keys using a shared library/contract. When using a RedisTemplate with a non-String serializer, ensure the byte sequence Redis actually receives contains the intended hash tag.

### 22.3. SessionCallback and Transactions

WATCH/MULTI/EXEC must bind to the exact Redis connection. SessionCallback is a Spring Data Redis mechanism supporting connection binding within a block, yet Cluster routing and key slots must still be valid.

**Do not assume SessionCallback can create transactions across multiple hash slots.** It only organizes commands on the client/connection; it does not remove server constraints.

### 22.4. Readiness and Cluster Topology Refresh

The application should handle:

- MOVED/ASK from resharding.
- Primary failover and reconnects.
- Separate timeouts for reads, writes, and long operations.
- Slots temporarily without an owner during Cluster failures.
- Bounded retries and idempotency.
- Readiness health checks reflecting actual servability, not just a TCP socket PING.

## 23. Lua and Redis Functions: KEYS Must Share a Slot

Suppose we need to increment a cart version only when a coupon is valid and update the coupon at the same time. Redis Lua can validate data and execute multiple operations in one pass on the slot-owning primary.

Test example:

~~~lua
-- KEYS[1] = cart:{cart:1001}:coupon
-- KEYS[2] = cart:{cart:1001}:version
-- ARGV[1] = new coupon

local versionType = redis.call('TYPE', KEYS[2]).ok
if versionType ~= 'none' and versionType ~= 'string' then
    return redis.error_reply('version must be a string integer')
end

local versionValue = redis.call('GET', KEYS[2])
if versionValue and not string.match(versionValue, '^%d+$') then
    return redis.error_reply('version must be nonnegative integer')
end

redis.call('SET', KEYS[1], ARGV[1])
local nextVersion = redis.call('INCR', KEYS[2])
return nextVersion
~~~

This example is illustrative; before production deployment, validate inputs, integer overflow, memory, permissions, and error semantics when the script has already performed partial writes.

### 23.1. Declaring KEYS for Scripts

In Cluster, scripts/functions must declare keys properly via the keys argument of EVAL/FCALL, and **every key accessed by the script must reside in a single slot**. Never construct key names inside the script from ARGV and hope the server automatically routes to another primary.

### 23.2. Lua Atomicity Does Not Mean Rollback

Redis does not automatically roll back writes that succeeded before a subsequent script command throws a runtime error. To protect invariants, validate all foreseeable conditions before writing and design recovery for remaining errors.

### 23.3. Scripts on a Hot Slot Also Cause Bottlenecks

A slow-running script on a hot slot increases latency for the entire primary, not just keys with that tag. If a workload truly needs multi-shard computation, consider redesigning data boundaries or using an appropriate system instead of oversized scripts.

## 24. Pipelining in Redis Cluster: Same Slot Is Not Required for Every GET

Pipelining reduces RTT waits by sending multiple commands before awaiting each reply. In Cluster:

~~~text
GET user:{user:42}:profile
GET user:{user:99}:profile
GET user:{user:123}:profile
~~~

These are three **single-key commands** and may belong to different slots. A cluster-aware driver can dispatch them to the respective nodes.

### 24.1. Pipelining Does Not Create Cross-Slot Transactions

A pipeline of 100 SETs does not become an atomic MSET. If commands on shard A succeed while shard B fails, the batch outcome may be partial success.

### 24.2. Single-Command MGET vs. 100-GET Pipeline

If 100 keys share a tag, a server-side MGET can use a single command. If keys span multiple slots, a driver might use scatter–gather, yet replies do not share an atomic snapshot.

Do not choose between pipeline and MGET on speed alone; consider atomicity, p99 latency, payload size, and failover.

### 24.3. Bound Pending Commands and Bytes

A cluster-wide pipeline can build up per-node queues/groups. Cap batch size, in-flight commands, memory, and timeouts; do not fire millions of commands before reading replies due to output buffer pressure and ambiguous timeout states.

## 25. WATCH, MULTI/EXEC, and Idempotency in Cluster

A transaction involving multiple keys in the same slot can be executed by Redis on the slot-owning node. Example:

~~~redis
WATCH cart:{cart:1001}:version
GET cart:{cart:1001}:version
MULTI
SET cart:{cart:1001}:coupon SPRING10
INCR cart:{cart:1001}:version
EXEC
~~~

In real applications:

1. Maintain the same physical connection and right node/slot across WATCH, MULTI, EXEC.
2. Read the version and evaluate conditions before MULTI.
3. On WATCH conflict, re-read and re-evaluate.
4. When EXEC returns full results, inspect every element.
5. If EXEC was sent but the reply was lost, mark **UNKNOWN** and reconcile via operation ID before retrying non-idempotent work.
6. During resharding/failover, never assume a WATCH on an old connection remains valid.

### 25.1. What Is Not Solved by Sharing a Slot?

- Transactions spanning SQL and Redis.
- Exactly-once retries when a connection loses a reply.
- Absolute durability across asynchronous failover.
- Consistency across aggregates living in different slots.
- Guaranteeing no runtime errors in commands.

Slot placement **only satisfies key distribution prerequisites**; correctness still demands dedicated transaction, recovery, idempotency, and source-of-truth design.

## 26. Changing Live Key Structures: Migration Is Not Just String Replacement

Suppose a system initially used:

~~~text
cart:1001:items
cart:1001:coupon
~~~

After moving to Cluster, the team wants to use:

~~~text
cart:{cart:1001}:items
cart:{cart:1001}:coupon
~~~

Slot calculation for the new keys may differ from the old ones. **Redis does not automatically rename, move, or merge old keys just because the application changed its key builder.**

### 26.1. RENAME/COPY Can Hit CROSSSLOT

A naive idea:

~~~redis
RENAME cart:1001:items cart:{cart:1001}:items
~~~

In Cluster, source and destination may belong to **two different slots**, making server-side RENAME invalid. COPY does not automatically solve slot changes either.

Operations like DUMP/RESTORE or migration tooling can move contents, but they must respect routing, permissions, TTL, atomicity, and races with concurrent writes.

### 26.2. Phased Migration Plan

1. **Inventory current key formats** and multi-key operations needing support.
2. **Define the new key builder** with aggregate hash tags and add unit tests.
3. **Run slot verification** for keys belonging to the same workflow.
4. **Choose a backfill strategy** from old keys to new keys.
5. **Preserve TTLs, data types, counters, Stream IDs, and metadata** as needed.
6. **Plan for concurrent writes**, such as pausing writes per aggregate or idempotent dual-writes with reconciliation.
7. **Perform canary reads** from new keys, comparing against the source of truth.
8. **Shift read traffic** by tenant/aggregate cohort with rollback capability.
9. **Stop writing old keys** once sufficient verification criteria are met.
10. **Clean up old keys per policy**, with backups and retention.

### 26.3. TTL Is Part of the Data

If an old key had 30 seconds of TTL left yet the new key is RESTOREd/SET without a TTL, the migration altered business behavior. Conversely, setting a fixed TTL can extend lifespans and inflate active session counts.

Account for all states: missing key, key without TTL, positive TTL, and nearly expired key. Do not copy expirations while forgetting elapsed time between read and write.

### 26.4. Do Not Treat Cross-Slot Dual-Write as Atomic

Writing the old key on node A and the new key on node B are two separate operations that can succeed or fail independently. On network errors, reconcile using version/operation IDs or the source of truth.

Avoid code like "SET old, SET new; if either fails, retry both endlessly" when commands are non-idempotent like INCR/XADD.

### 26.5. Controlled Cleanup of Old Keys

Never run KEYS * and mass DEL on heavily loaded production clusters. Scan by bounded namespace, verify key ownership, and include circuit breakers if data differs from expectations.

## 27. Runbook for Diagnosing CROSSSLOT and Load Distribution

### Step 1 — Confirm the Exact Error

Capture the exact message and command:

~~~text
CROSSSLOT Keys in request don't hash to the same slot
~~~

Do not conflate this error with MOVED, ASK, TRYAGAIN, or timeouts.

### Step 2 — List All Key Arguments

A command like ZUNIONSTORE has both **destination and sources**. For scripts, inspect all KEYS, not just the first key.

Example:

~~~redis
ZUNIONSTORE analytics:{campaign:42}:combined 2 analytics:{campaign:42}:a analytics:{campaign:99}:b
~~~

The second source has a different tag. Fixing only the destination tag will not satisfy the same-slot requirement.

### Step 3 — Check Each Key's Slot

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'analytics:{campaign:42}:combined'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'analytics:{campaign:42}:a'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'analytics:{campaign:99}:b'
~~~

If slots differ, decide whether to adjust tags by aggregate, split into independent operations, or use another data source for cross-aggregate invariants.

### Step 4 — Inspect Serializers and Actual Wire Bytes

A Java RedisTemplate may use a JDK serializer or transform keys before sending. Checking CLUSTER KEYSLOT on the text string a developer sees is insufficient if wire bytes differ.

Inspect serializers, normalization, framework prefixes, and how the driver computes slots on actual bytes.

### Step 5 — Check Routing if Slots Already Match

~~~bash
redis-cli -c -p 7000 CLUSTER INFO
redis-cli -c -p 7000 CLUSTER SHARDS
~~~

Check slot states, migrating/importing flags with authorized tools, MOVED/ASK/TRYAGAIN logs, and failover events.

### Step 6 — Investigate Hot Slots

If there is no CROSSSLOT yet a primary is overloaded, measure memory/key count per slot, request rates, p95/p99, commandstats, and overly broad tags. Distinguish hot slots from slow commands or single hot keys.

### Step 7 — Verify After Changes

- Multi-key commands requiring same-slot execution are tested.
- Design-related CROSSSLOT errors are absent in integration tests.
- Driver handles MOVED/ASK.
- No lost TTLs or cross-tenant leaks during migration.
- Operations/sec, memory, and p99 on primaries meet targets.
- Multiple aggregates were not collapsed into a new hot slot.

## 28. Case Study: From Standalone Redis to Cluster

An e-commerce app currently uses:

~~~text
cart:<cartId>:items
cart:<cartId>:coupon
cart:<cartId>:version

stock:<sku>:available
stock:<sku>:reservations

user:<userId>:profile
user:<userId>:sessions
~~~

Several workflows invoke MGET or Lua across multiple keys; upon moving to Redis Cluster, CROSSSLOT errors appear.

### 28.1. Define Atomic Boundaries

| Workflow | Keys operated on together | Reasonable aggregate |
| --- | --- | --- |
| Update coupon and cart version | items/coupon/version | Cart ID |
| Reserve SKU stock | available/reservations/request marker | SKU |
| Update session index | session index and metadata | User ID |
| Multi-SKU order placement | Multiple stock aggregates | Not a single slot |
| Point transfer between two users | Two wallet aggregates | Not a single slot |

### 28.2. Update Key Formats

~~~text
cart:{cart:1001}:items
cart:{cart:1001}:coupon
cart:{cart:1001}:version

stock:{sku:AB12}:available
stock:{sku:AB12}:reservations

user:{user:42}:profile
user:{user:42}:sessions
~~~

Each same-aggregate group can use multi-key primitives. Different aggregates can scatter across slots.

### 28.3. Multi-SKU Orders Need a Different Architecture

Reserving inventory across three SKUs in three slots cannot be covered by a single Redis MULTI/EXEC. You can reserve per SKU using operation IDs and compensation, or use database transactions for invariants needing strong guarantees.

**Do not force every SKU into tag {inventory}** if it will bottleneck scalability.

### 28.4. Hot SKUs Can Still Cause Bottlenecks

A best-selling SKU can create a hot slot even while other SKUs distribute evenly. Consider quota pre-allocation, reconciled reservation buckets, or an authoritative database.

### 28.5. Migration Testing

Canaries should compare: cart item counts/quantities, coupons/versions/TTLs, non-negative stock, non-duplicate request IDs, old/new key data parity, retries after MOVED/ASK/TRYAGAIN, and Java API p99 latency.

## 29. Redis Cluster Hands-On Exercises

Use only a prepared **local or staging Redis Cluster**, with the prefix **lab:cluster:**. Never trigger reshard/failover or change production Cluster configuration for exercises. Port **7000** is only a lab example.

### Exercise 1 — Standard CRC16/XMODEM Check

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 123456789
~~~

Expect slot **12739**. Compare with CRC16/XMODEM **0x31C3** to distinguish CRC16 from modulo.

### Exercise 2 — Same Tag, Different Keys

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'lab:cluster:cart:{1001}:items'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'lab:cluster:cart:{1001}:coupon'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'lab:cluster:cart:{1002}:items'
~~~

Verify the first two keys share a slot. Do not demand that the third key **must** differ, as CRC collisions can happen.

### Exercise 3 — Special Brace Cases

Predict the hash input, then verify:

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'foo{bar}baz'
redis-cli -c -p 7000 CLUSTER KEYSLOT '{bar}'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'foo{}{bar}'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'foo{{bar}}zap'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'foo{bar}{zap}'
~~~

Explain why empty **{}** forces Redis to hash the full key and why nested braces yield hash input **{bar**.

### Exercise 4 — Same-Slot MGET

~~~bash
redis-cli -c -p 7000 MSET \
  'lab:cluster:{cart:1001}:coupon' SPRING10 \
  'lab:cluster:{cart:1001}:version' 1

redis-cli -c -p 7000 MGET \
  'lab:cluster:{cart:1001}:coupon' \
  'lab:cluster:{cart:1001}:version'
~~~

MGET succeeds when both String keys share a tag.

### Exercise 5 — Verified CROSSSLOT

Pick two keys, confirm via CLUSTER KEYSLOT that they **actually map to different slots**, then call a server-side MGET on them. Observe CROSSSLOT.

Try adding redis-cli -c; explain why it neither alters the hash nor makes cross-slot commands atomic.

### Exercise 6 — Same Primary, Different Slots

Using CLUSTER SHARDS or CLUSTER SLOTS, pick two different slots owned by the same primary. Find two keys mapping to those slots using the keySlot utility or CLUSTER KEYSLOT.

Explain why **server-side MGET still requires the same slot**, even when both slots belong to the same node.

### Exercise 7 — Cart with MULTI/EXEC

Use:

~~~text
lab:cluster:cart:{cart:1001}:items
lab:cluster:cart:{cart:1001}:coupon
lab:cluster:cart:{cart:1001}:version
~~~

Run MULTI/HSET/SET/INCR/EXEC on a connection to the right primary. Record QUEUED and EXEC replies, distinguishing atomic execution from rollback on runtime errors.

### Exercise 8 — One Hash Instead of Multiple Keys

~~~redis
HSET lab:cluster:cart:{cart:1001}:state coupon SPRING10 version 1 item:sku7 2
HGETALL lab:cluster:cart:{cart:1001}:state
~~~

Compare memory, TTL, update granularity, command count, and required logic against the three keys in Exercise 7.

### Exercise 9 — Java CRC16

Implement the utility from section 19 in Java 17+. Write unit tests for test vector **123456789**, two same-tag keys, missing closing brace, empty tag, nested braces, and possible CRC collisions.

Compare the utility against CLUSTER KEYSLOT on a test Cluster.

### Exercise 10 — Java Key Builder

Using CartKeys from section 20, try passing an ID containing **}** or **{**. Verify the builder rejects it before constructing a key. Explain why all microservices should share one contract.

### Exercise 11 — Cluster Routing

~~~bash
redis-cli -c -p 7000 CLUSTER SHARDS
redis-cli -c -p 7000 CLUSTER INFO
~~~

From a sample key, compute its slot and find the owner node. Explain why after failover/resharding, the owner can change while the key's slot remains constant.

### Exercise 12 — Hash Tags for User, Stock, Order

Given three workflows:

1. A user with profile, session index, cache version.
2. An SKU with available count and reservation markers.
3. An order needing to reserve stock for three different SKUs.

Propose appropriate tags and Redis primitives; identify which workflow **cannot** be guaranteed full atomicity via a standard Redis Cluster transaction.

### Exercise 13 — Hot Slot Estimation

One tenant accounts for 70% of write traffic. Compare tag **{tenant:largest}** for all keys vs. tag **{tenant:largest:order:orderId}** per order.

Analyze throughput, usable slot count, invariants to protect, and querying across orders.

### Exercise 14 — Migrating from Legacy Keys

Propose a plan to migrate:

~~~text
lab:cluster:old:cart:1001:items
~~~

to:

~~~text
lab:cluster:cart:{cart:1001}:items
~~~

Detail backfill steps, TTL preservation, concurrent write handling, cutover, rollback, and cleanup. Why can't you just use RENAME if slots differ?

### Exercise 15 — Fault Injection on Staging

If a supported lab is available, perform a managed reshard and observe MOVED/ASK/TRYAGAIN. Never do this in production.

For non-idempotent writes, describe operation IDs and post-timeout reconciliation instead of unconditional retries.

## 30. Self-Assessment Questions

1. How many hash slots does Redis Cluster have, and how are they numbered?
2. Why does Cluster place slots between keys and primaries?
3. What does CRC16/XMODEM modulo 16,384 mean?
4. How does CRC16/XMODEM differ from String.hashCode or CRC32?
5. Does Redis CRC16 hash raw bytes or Unicode code points?
6. When does Redis hash the entire key?
7. When does Redis hash only the substring inside curly braces?
8. How does Redis process key foo{}{bar}?
9. How does Redis process key foo{{bar}}zap?
10. When there are two hash tag pairs, which pair does Redis pick?
11. Do two keys with identical tags share a slot?
12. Do two different tags always yield two different slots?
13. Does same slot mean same key name?
14. Is sharing a primary enough for MGET on keys in different slots?
15. Does CLUSTER KEYSLOT require the key to exist?
16. What information is CLUSTER SHARDS used to inspect?
17. How does CROSSSLOT differ from MOVED/ASK?
18. Does redis-cli -c make cross-slot MGET valid?
19. Does driver-level scatter–gather preserve the atomicity of a server-side MGET?
20. Which keys in ZUNIONSTORE must share the same slot?
21. What does WATCH/MULTI/EXEC require in Cluster?
22. May a Lua script dynamically build keys from ARGV and access another node?
23. Does a Redis script automatically roll back all writes if a later command errors?
24. Why should hash tags be chosen by aggregate?
25. In what scenario can tenant-based tagging create a hot slot?
26. Does resharding change a key's slot number?
27. During resharding, why can a same-slot command still hit TRYAGAIN?
28. How does ASK differ from MOVED in how the client updates topology?
29. Why should hostnames never be hardcoded based on hash tags?
30. Changing a tag in a key builder can require migrating what data?
31. Does RENAME support source/destination in different slots?
32. How do you preserve TTL when changing key formats?
33. When is a single Hash simpler than multiple same-tag keys?
34. How can an ultra-hot SKU bottleneck a primary?
35. Why shouldn't all wallets be forced into one global tag?
36. Why must key builders guard against brace injection?
37. If a serializer does not use UTF-8 Strings, what does client-side slot calculation need?
38. Why must a Cluster-aware client still handle failovers and timeouts?
39. Which metrics detect hot shards beyond key counts?
40. When are databases/outboxes/reconciliation needed instead of cross-aggregate Redis transactions?

## 31. Summary and Design Checklist

A verifiable Redis Cluster design approach:

1. **Define atomic boundaries:** group only keys requiring multi-key commands, WATCH/MULTI/EXEC, or scripts.
2. **Use clear hash tags:** employ stable domain/aggregate IDs, validate inputs, and avoid malformed braces.
3. **Verify slots:** use CLUSTER KEYSLOT and unit/integration tests; matching prefixes alone are insufficient.
4. **Avoid load concentration:** avoid global tags or oversized tenant tags; bucket when business logic allows.
5. **Distinguish routing from semantics:** CROSSSLOT requires design fixes, MOVED/ASK require routing, TRYAGAIN requires bounded retries.
6. **Plan migrations:** changing tags can change slots; preserve TTLs, key types, and handle concurrency.
7. **Protect correctness:** same-slot does not guarantee rollback, exactly-once execution, or cross-shard/SQL transactions.

**Key takeaways:** Redis Cluster picks hash slots via **CRC16/XMODEM modulo 16,384**. When a key has a **valid {...} hash tag**, Redis hashes the tag content instead of the entire key name. Keys requiring a server-side multi-key operation must **share a slot**, yet tagging everything together creates a **hot slot that cannot be split merely by adding primaries**. Choose tags by aggregate, verify with CLUSTER KEYSLOT, use Java key builders and Cluster-aware clients, and design migrations, retries, and idempotency to protect correctness as you scale.

Official references: [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/), [Redis Cluster tutorial](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/), [CLUSTER KEYSLOT](https://redis.io/docs/latest/commands/cluster-keyslot/), and [Redis scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/).
