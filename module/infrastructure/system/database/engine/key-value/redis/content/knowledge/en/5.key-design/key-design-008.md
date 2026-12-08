# Hash Tags in Key Names and Their Impact on Data Distribution

## 1. Why Does Key Naming Design Affect Redis Architecture?

Redis is an in-memory key–value data store commonly used for caching, login sessions, counters, queues, leaderboards, and low-latency data. Strings, Hashes, Sets, Sorted Sets, and Streams are all accessed via **keys**. In a standalone Redis instance, key names mainly help applications distinguish data categories and organize TTL lifecycles. In **Redis Cluster**, however, part of the key name also determines **which master owns the data and executes commands**.

Suppose an application managing users has two keys:

~~~text
shop:user:42:profile
shop:user:42:cart
~~~

They share a nearly identical prefix, yet Redis Cluster **does not** automatically place them on the same node. Hashing can map these two keys to two different **hash slots**. If the application needs **MGET**, **MULTI/EXEC**, or a Lua script to operate on multiple keys simultaneously, having keys in two different slots can cause commands to fail with a **CROSSSLOT** error.

To control placement of related keys, Redis Cluster provides **hash tag** syntax: a non-empty substring enclosed in curly braces **{...}** within the key name.

~~~text
shop:user:{42}:profile
shop:user:{42}:cart
           ^^
       Same hash tag 42
~~~

Both keys share the same hash tag and are therefore assigned to the **same hash slot**. This allows valid multi-key operations to execute on the same master. In return, **every key sharing a tag concentrates into one slot**; if a tag is applied too broadly or receives heavy traffic, it can cause data and load imbalance across masters.

### Learning Objectives

After this lesson, you will be able to:

1. Explain how Redis Cluster computes hash slots and the practical effect of hash tags.
2. Identify the **exact** substring Redis selects as a hash tag, including empty and nested brace edge cases.
3. Design keys for transactions, Lua, caches, counters, and Streams without causing unintended CROSSSLOT errors.
4. Distinguish **data co-location** from **even load distribution**; avoid hot slots, hot keys, and shard imbalance.
5. Verify designs with **CLUSTER KEYSLOT**, monitor masters, and choose hash tag granularity by business domain.

## 2. From Key Name to Hash Slot: Core Rules

### 2.1. Redis Cluster Has 16,384 Hash Slots

Redis Cluster partitions the keyspace into **16,384 logical slots**, numbered **0 through 16383**. Each slot is assigned to one master at any stable point in time; replicas mirror that master rather than forming independent partitions.

~~~mermaid
flowchart TD
    A["Key: shop:user:{42}:cart"] --> B["Find valid hash tag: 42"]
    B --> C["CRC16 over tag bytes"]
    C --> D["Modulo 16384"]
    D --> E["Hash slot"]
    E --> F{"Slot allocation table"}
    F --> M1["Master A"]
    F --> M2["Master B"]
    F --> M3["Master C"]
~~~

Conceptually, the algorithm is:

~~~text
If key name has a valid hash tag:
    bytes_to_hash = bytes inside the hash tag
Else:
    bytes_to_hash = entire key name bytes

hash_slot = CRC16(bytes_to_hash) mod 16384
~~~

In Redis Cluster, CRC16 is the specific variant defined by Redis for slot calculation. Redis Cluster libraries implement the same rule so they can compute a key's slot consistently. Let a **cluster-aware client** perform this computation rather than reimplementing byte parsing, brace rules, and topology redirection in application code.

An illustrative slot allocation:

| Master | Owned Slots (Illustrative) | Which Data Is Held? |
| --- | --- | --- |
| Master A | 0–5460 | Keys hashing into this range |
| Master B | 5461–10922 | Keys hashing into this range |
| Master C | 10923–16383 | Keys hashing into this range |

In practice, each master may own multiple non-contiguous slot ranges, and slots can move during **resharding**. Roughly equal slot counts **do not guarantee** equal key counts, RAM bytes, commands per second, or CPU cost per master: those also depend on key distribution, data types, value sizes, and access frequency.

### 2.2. Where Does Redis Look for a Hash Tag?

The exact rule commonly used in Redis Cluster syntax:

1. Find the first **{** character in the key's byte string.
2. Find the first **}** character appearing **after** that opening brace.
3. If a closing brace exists and there is **at least one byte** between them, hash only the substring inside.
4. If no valid pair matches these rules, Redis hashes **the entire key name**.

Redis does not parse braces hierarchically; nested braces do not behave like programming syntax. If the first pair is empty, Redis does not skip it to look for a later hash tag pair.

| Key Name | Substring Redis Hashes | Explanation |
| --- | --- | --- |
| **user:42:profile** | Entire **user:42:profile** | No opening brace |
| **user:{42}:profile** | **42** | Brace pair with non-empty content |
| **cart:{42}** | **42** | Same tag as the example above |
| **{42}:cart:{other}** | **42** | First valid pair is used |
| **obj{a}{b}** | **a** | Does not combine `a` and `b` |
| **obj{}:{a}** | Entire **obj{}:{a}** | First pair is empty; does not fall through to `a` |
| **obj{a** | Entire **obj{a** | Missing closing brace |
| **obj}a{** | Entire **obj}a{** | No closing brace after the opening brace |
| **obj{{a}}:x** | **{a** | Second opening brace is treated as part of the tag bytes |
| **obj{a}tail** | **a** | Prefix/suffix outside tag does not alter the slot |

Two properties follow from this:

**Invariance to parts outside the tag:** if two keys contain the same valid hash tag content, they map to the same slot regardless of differing prefixes or suffixes.

**No prefix-based inference:** if two keys share only a prefix or ID **without** a valid tag, Redis still hashes the full string, so they are **not guaranteed** to share a slot.

### 2.3. How Do Same Tag and Same Slot Differ?

- **Same tag ⇒ same slot.** Two keys with tag **{42}** both hash the exact bytes **42**, regardless of differing names.
- **Same slot ⇏ same tag.** Because infinitely many key/tag strings map onto only 16,384 slots, distinct strings can accidentally collide onto the same slot. Never rely on coincidence in data design.
- **Same slot ⇒ same master in a steady state.** When Redis Cluster migrates a slot, all keys in that slot move to the new master; during migration, clients must handle MOVED/ASK redirections and multi-key constraints.
- **Sharing a tag does not merge keys into one Redis key.** Redis still manages each key, TTL, data type, value, and memory independently.

Hash tags are a **slot routing** mechanism, not an index, foreign-key constraint, security feature, or automatic transaction grouping.

## 3. How Do Hash Tags Behave Across Deployment Modes?

| Architecture | Does Tag Affect Key Placement? | Consequence |
| --- | --- | --- |
| **Standalone** | **No** | One instance holds the whole keyspace; braces in keys are just ordinary characters |
| **Primary + replica with Sentinel** | **No** | Sentinel discovers the primary and coordinates failover; it does not shard the keyspace into slots |
| **Redis Cluster** | **Yes** | Tags determine slot computation; the slot table decides which master owns the key |

Redis still allows naming keys **user:{42}:profile** on standalone, though without sharding benefits. If you anticipate migrating to Cluster later, consistent key design early on reduces future key renames, transaction rewrites, and Java code changes.

With replication enabled, replicas copy data from their corresponding primary/shard. Redis does not gain capacity for **distinct data** merely by adding replicas. In Cluster, splitting slots across multiple masters increases total capacity and throughput *when the workload is appropriately distributed*.

## 4. Co-location: When Should Keys Be Grouped in the Same Slot?

**Co-location** means placing business-related keys on the same master so certain multi-key operations can run in one place.

### 4.1. Per-User Shopping Cart and Checkout Data

~~~text
shop:user:{u42}:profile        -> Hash
shop:user:{u42}:cart           -> Hash
shop:user:{u42}:coupon         -> String
shop:user:{u42}:checkout       -> Hash
~~~

All these keys share tag **u42**. When a feature reads multiple keys in one command or uses a script to check and update related state, they satisfy the same-slot requirement. Other users' keys carry different tags, enabling distribution across masters.

Conversely, these names have **no** same-slot guarantee:

~~~text
shop:user:u42:profile
shop:user:u42:cart
~~~

A shared prefix is a helpful human naming convention, but Redis Cluster does not shard by prefix.

### 4.2. An Order with Multiple Sub-Keys

~~~text
order:{ord-901}:state
order:{ord-901}:items
order:{ord-901}:inventory-reservation
~~~

Grouping by **order ID** can fit if order-processing steps read/write multiple keys scoped to that single order. However, if a workflow requires atomically updating **order A and order B** in two different slots, per-order tags cannot provide cross-shard atomicity; you must change data boundaries or design a different coordination mechanism.

### 4.3. Redis Streams

~~~text
queue:{email}:pending
queue:{email}:retry
queue:{email}:dead-letter
~~~

Streams sharing tag **email** map to the same slot, useful when an operation references multiple Streams together. Yet an extremely busy queue can create a **hot slot** even while other Streams remain well-distributed. When high throughput is the goal, you may need to shard queues into multiple partitions and parallelize on the consumer side; that alters how multiple Streams are read in one command and how ordering is preserved.

### 4.4. Multi-Key Commands, Transactions, and Lua

In Redis Cluster, many commands operating on **multiple keys** require those keys to reside in **the same hash slot**, for example:

| Command/Mechanism | Scenario | Role of Hash Tag |
| --- | --- | --- |
| **MGET, MSET** | Read/write multiple Strings in one command | Ensures keys share a slot so the server can execute the multi-key command |
| **DEL** with multiple keys | Delete multiple keys in one command | Avoids referencing keys across different shards |
| **RENAME** | Rename source key to destination name | Both key names must comply with Cluster same-slot rules |
| **SUNION, SINTER, ZUNION, ZINTER** | Combine multiple Sets/Sorted Sets | Participating keys must respect slot boundaries |
| **XREAD / XREADGROUP** across Streams | Read multiple sources in one command | Involved Streams must satisfy cluster slot rules |
| **MULTI/EXEC** | Multiple commands processed as a single transaction | Design transacted keys in the same slot, using a Cluster-capable client |
| **EVAL/EVALSHA, Redis Functions** | Scripts/functions referencing multiple keys | Comply with Cluster key/slot restrictions |

Some Cluster-aware libraries can **automatically split** operations like MGET into multiple requests across nodes and merge results. That is a **client-side** convenience, not an atomic distributed transaction across Redis shards. Read your driver's documentation and distinguish true single-server commands from multi-request fan-out handled by the driver.

**MULTI/EXEC and Lua do not bypass slot boundaries.** Redis does not provide distributed atomic transactions across multiple masters merely by writing a script. Keys accessed by scripts/functions must also be passed and declared properly per Redis rules.

### 4.5. One Key with Many Fields Is Not Multiple Keys

~~~text
HSET shop:user:42:profile name An email an@example.test
~~~

This command operates on **a single Redis key** (a Hash), even though it writes two fields. There is no CROSSSLOT issue between `name` and `email`. Distinguish:

- **Redis key name**: the unit used to compute the slot.
- **Hash field**: internal data within one key; has no separate hash slot.
- **Set or Sorted Set member**: similarly, an element within one key.
- **Stream entry/field**: belongs to a single Stream key.

If an object's fields are always read/written together and share a lifecycle, modeling them inside one Hash is sometimes simpler than creating many sub-keys. On the flip side, a huge Hash or hot entity still lives in a single slot; base data-type choices on access patterns, TTLs, mutability, and memory overhead.

## 5. How Can Hash Tags Skew Data Distribution?

### 5.1. Funneling All Keys into One Tag

Suppose a system stores one million cache keys:

~~~text
cache:{global}:product:1
cache:{global}:product:2
cache:{global}:product:3
...
cache:{global}:product:1000000
~~~

**Every key shares the `global` tag**, so all of them land in one slot and thus on a single master. Whether the Cluster has three, six, or more masters, the remaining masters cannot share the load of **a single slot**. Consequences include:

- One master consumes most of the RAM and CPU.
- Connections, network bandwidth, and latency spike on that master while others sit idle.
- Multi-key commands across these keys are easy on the same slot, but **write throughput cannot scale out**.
- Moving that hot slot to another master merely relocates the bottleneck.

Never apply a global tag across the whole system just to eliminate CROSSSLOT errors. That trades horizontal scale-out away for overly broad co-location.

### 5.2. One Large Tenant vs. Many Small Tenants

~~~text
tenant:{acme}:user:1
tenant:{acme}:user:2
tenant:{acme}:user:3
tenant:{beta}:user:1
tenant:{gamma}:user:1
~~~

Per-tenant tags place a tenant's keys in one slot, but if tenant **acme** accounts for 80% of traffic or data, the master owning that slot bears disproportionate load. Per-tenant tagging only works when **each tenant is the unit requiring co-location** and every tenant stays small relative to single-shard capacity.

An alternative is tagging by user:

~~~text
tenant:acme:user:{u1}:profile
tenant:acme:user:{u2}:profile
tenant:acme:user:{u3}:profile
~~~

Now multiple users can spread across different slots, though **tenant-wide** atomic operations can no longer run as a single multi-key Redis command. This is the core trade-off between **atomicity scope** and **load distribution**.

### 5.3. Hot Key vs. Hot Slot

A **hot key** is a single specific key receiving high request rates or heavy operations—such as a global counter or a continuously updated Sorted Set. A **hot slot** is a slot accumulating heavy total workload from one or more keys hashing into it.

- Changing the tag on a **single hot key** only moves it to another slot; it does not split work on that key.
- Splitting multiple keys out of a **hot slot** onto distinct tags can relieve load if business logic allows it.
- A key with a massive value (like a giant Hash) still lives on **one master**; adding braces never shards one key's contents across nodes.
- Replica reads can help workloads tolerant of stale data, but do not increase write throughput on the owning master and do not eliminate replication lag risks.

Thus, the goal of hash tags is neither "as few tags as possible" nor "as many tags as possible," but choosing the **smallest co-location scope that satisfies business operations strictly requiring atomicity or same-node execution**.

## 6. Choosing Hash Tag Scope by Business Boundary

### 6.1. Common Approaches

| Tag Scope | Example | Advantage | Risk / Trade-off |
| --- | --- | --- | --- |
| **Application-wide** | **app:{all}:user:42** | All keys share one slot; rare CROSSSLOT | Most load hits one shard; loses scale-out |
| **Per tenant** | **tenant:{acme}:user:42** | Easy multi-key work within one tenant | Large tenant can create a severe hot slot |
| **Per user** | **tenant:acme:user:{u42}:cart** | Distributes across users while grouping each user's data | No single-command atomicity across users in different slots |
| **Per order** | **order:{ord-901}:state** | Keys of one order live on the same shard | Multi-order aggregation/processing needs app coordination |
| **Per partition/queue** | **queue:{email-p03}:pending** | Spreads load across partitions while keeping each partition's keys together | Requires managing producer/consumer assignment and per-partition ordering |
| **No tag** | **cache:product:901** | Full key name is hashed; spreads well at scale | Cannot control whether related keys land in the same slot |

Example per-user design:

~~~text
# Four keys for the same user reside in the same slot.
app:prod:user:{u42}:profile
app:prod:user:{u42}:cart
app:prod:user:{u42}:session
app:prod:user:{u42}:last-seen

# Other users' data have different tags and can reside on other masters.
app:prod:user:{u43}:profile
app:prod:user:{u44}:cart
~~~

**Separate the business identifier from the data kind:** `profile`, `cart`, and `session` sit outside the tag because they are distinct data facets of the same user. `u42` sits inside the tag because that is the unit needing same-slot placement. If a key type is completely independent and never participates in multi-key commands, omit tags so Redis hashes the entire key.

### 6.2. When Do You Need to Change the Data Model Rather Than Just the Key Name?

A common scenario:

~~~text
wallet:{user-A}:balance
wallet:{user-B}:balance
~~~

These likely map to two different slots. You cannot assume a Redis Cluster MULTI/EXEC transaction will atomically transfer funds between these two wallets. Changing both tags to **{wallet}** just to force same-slot placement funnels every wallet in the application onto one shard and still may not satisfy durability, auditing, or double-spend protection requirements.

When financial transactions require durable consistency guarantees, Redis Cluster does not provide distributed ACID transactions across masters. Identify the authoritative storage system and appropriate transaction protocol. Redis can act as a cache, temporary lock/signal, or derived data store depending on business design.

### 6.3. Group by Read Group or Write Group?

If keys are always **read together**, a shared tag enables certain multi-key commands, though it does not necessarily raise total throughput. If keys must always be **updated in one transaction**, co-location may be a hard requirement. If keys merely share a prefix while remaining independent in operations and TTLs, forcing them into one slot adds no value.

Identify actual operations before selecting tags:

1. Which keys must be updated in **the same command/script/transaction**?
2. Which keys are read independently and can be distributed?
3. How many keys, bytes, and ops/sec does the largest co-located group reach?
4. Can an **extremely hot or huge object** arise inside a group?
5. After scaling out masters, would migrating that group's entire slot create excessive strain?

If a group grows too large, you may need to split by bucket, user, queue, or time window and aggregate at the application layer—explicitly accepting that cross-bucket operations will no longer be atomic in Redis.

## 7. Consistent Key Naming and Avoiding Hash Tag Bugs

### 7.1. An Applicable Convention

~~~text
<application>:<environment>:<entity-type>:{<routing-id>}:<data-kind>[:<detail>]
~~~

Examples:

~~~text
shop:prod:user:{u42}:profile
shop:prod:user:{u42}:cart
shop:prod:order:{ord-901}:state
shop:prod:order:{ord-901}:items
shop:prod:rate-limit:{client-812}:requests
~~~

This is merely a naming convention template, not mandatory Redis syntax. Redis does not treat `:` as a special namespace structure during slot calculation; only **{** and **}** trigger Cluster hash tag rules.

If you need to separate load between environments sharing a Cluster, put the environment identifier inside the **tag content**:

~~~text
shop:prod:user:{prod:u42}:cart
shop:staging:user:{staging:u42}:cart
~~~

Having different tags removes any constraint forcing them into the same slot. Still, distinct tags carry a small probability of colliding onto the same slot out of 16,384; if strict resource or security isolation is needed, use separate clusters/instances and access controls. Hash tags are not a tenant-isolation mechanism.

### 7.2. Braces in Input Data

If you take a user-supplied identifier and interpolate it straight into braces—such as **user:{ID}:cart**—an ID containing **}** or **{** can cause Redis to parse the wrong hash tag:

~~~text
# Suppose the business ID is a}b.
user:{a}b}:cart
      ^
      Redis extracts tag "a", not "a}b".
~~~

Therefore:

- Prefer **controlled technical IDs** with restricted character sets (UUIDs, integers, normalized IDs) over free-form display names.
- If a routing ID can contain braces, establish an **unambiguous, reversible encoding/normalization** or map it to a stable brace-free token. Never merely strip characters if doing so could collapse two distinct IDs into one.
- Verify consistent **byte encoding** across clients, especially with Unicode and normalization forms. Redis computes slots over raw bytes, not visual string appearance.
- When tenant/user access control is needed, enforce **ACLs, environment separation, authentication, and application authorization**; tags do not prevent clients from accessing keys with other tags.
- Cap key and value lengths appropriately; overly long key names waste RAM on every key and bloat logs/traffic. Avoid placing emails, tokens, or sensitive info in key names where operational tools could expose them.

### 7.3. The First-Brace-Pair Trap

~~~text
session:{}:{u42}
session:{{u42}}:cart
session:{u42}:cart
~~~

These three keys are **not** guaranteed to share a slot:

- **session:{}:{u42}**: the first pair is empty; Redis hashes the entire key name.
- **session:{{u42}}:cart**: the extracted valid tag is **{u42** (including the second opening brace).
- **session:{u42}:cart**: the valid tag is **u42**.

This is why Java modules should use a **centralized key-builder function** and unit-test hash slots for key pairs requiring co-location. Never let every service concatenate strings independently.

### 7.4. Changing a Tag Changes Routing

Renaming a key from:

~~~text
shop:user:{u42}:cart
~~~

to:

~~~text
shop:user:{tenant-a:u42}:cart
~~~

can change its hash slot. Redis does not automatically rename existing data when an application changes conventions. In Cluster, **RENAME** across keys in different slots generally fails. A migration plan may require:

1. Identifying old/new key lists, TTLs, types, serializer versions, and data volume.
2. Choosing batched cutover, dual-reads, or an appropriate sync mechanism; handling concurrent writes and consistency.
3. Copying data via a cluster-aware application or tool, preserving TTLs where needed, and verifying before deleting old keys.
4. Monitoring latency, shard load, error rates, drift/duplicates, and preparing a rollback plan.

Never treat changing a tag like editing a cosmetic prefix. It can affect **multi-key access patterns, routing, and resource distribution**.

## 8. Measuring Data Distribution and Detecting Hot Slots

### 8.1. Inspecting Slots and Placement

On a lab Redis Cluster, run:

~~~bash
# Find a key's slot. Output is identical regardless of which cluster node receives it,
# provided the node supports the command and uses the same algorithm.
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER KEYSLOT "shop:user:{u42}:profile"
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER KEYSLOT "shop:user:{u42}:cart"
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER KEYSLOT "shop:user:{u43}:cart"

# Inspect topology and which masters own which slot ranges.
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER NODES
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER SLOTS
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER INFO
~~~

The first two KEYSLOT calls must return **the same slot number**. The third uses a different tag and typically returns a different slot, though that is not mathematically guaranteed. On supported Redis versions, **CLUSTER SHARDS** shows more detailed shard models and endpoints.

To count keys in a slot, connect to the node **owning that slot** and call:

~~~bash
# Replace 1234 with the actual slot and host/port with its owning master.
redis-cli -h 127.0.0.1 -p 7000 CLUSTER COUNTKEYSINSLOT 1234
~~~

This command reports **key count** in the slot on the queried node, not RAM bytes or access frequency. If run against a node that does not own the slot, the result may not reflect the slot's actual data. To evaluate capacity, inspect memory and key sizes on the corresponding master.

### 8.2. Which Metrics Actually Prove Balance?

| Metric | Can Answer | Cannot Infer from This Metric Alone |
| --- | --- | --- |
| **Slots per master** | How logical slots are distributed | Whether masters use equal RAM/CPU/ops |
| **Keys per master** | Whether key counts are skewed | Whether key sizes are similar |
| **Used memory per master** | Which shard uses more RAM | Which key drives the skew or traffic |
| **Commands/ops/CPU per master** | Which master bears heavy compute load | Whether a hash tag or an expensive key/script caused it |
| **Bandwidth and output buffers** | Whether large responses or slow clients exist | Whether hash slots have balanced key counts |
| **Latency p95/p99, SLOWLOG** | Whether latency spikes or slow commands occur | All network, client pool, and application causes |
| **Top hot keys / key sizes** | Which keys get heavy traffic or occupy lots of RAM | Full slot distribution from a small sample |

Helpful observation commands (run against **each relevant master**, substituting actual addresses):

~~~bash
redis-cli -h 127.0.0.1 -p 7000 INFO memory
redis-cli -h 127.0.0.1 -p 7000 INFO stats
redis-cli -h 127.0.0.1 -p 7000 INFO cpu
redis-cli -h 127.0.0.1 -p 7000 INFO commandstats
redis-cli -h 127.0.0.1 -p 7000 SLOWLOG GET 10
redis-cli -c -h 127.0.0.1 -p 7000 MEMORY USAGE "shop:user:{u42}:cart"
~~~

**MEMORY USAGE** estimates Redis memory for **one key**, not the sum across all keys sharing a tag. Likewise, **INFO commandstats** aggregates by command type on a node, not directly by slot. Identifying per-slot load requires combining application/client telemetry, hot-key stats, and key-to-slot mappings.

### 8.3. Investigation Workflow When One Master Is Overloaded

1. **Confirm the symptom:** which master exceeds others in CPU, RAM, ops/sec, or p99? Compare within the same time window and workload.
2. **Check topology:** are slots balanced yet keys/bytes/traffic skewed? Equal slot counts do not imply equal workload.
3. **Find hot keys/hot groups:** rank high-frequency commands/keys on the app side; inspect value sizes, TTLs, and structures (String/Hash/Set/ZSet/Stream).
4. **Compute slots of hot keys:** use CLUSTER KEYSLOT to see whether they share a tag or slot; compare against the current owning master.
5. **Choose remediation:** if many keys share an overly broad tag, split tag granularity to an appropriate business unit; if a single key is hot, consider data-model/bucketed counter changes, client-side caching, or specialized patterns.
6. **Re-measure:** compare throughput, p95/p99, memory, CPU, CROSSSLOT errors, and multi-key costs afterward.

Never move a hot slot to another master and assume optimization is done: **the exact same workload remains concentrated on one node**, merely on a different node. Nor should you alter hash tags in production without a data migration and consistency verification plan.

## 9. Resharding, Failover, and Hash Tag Impact

Redis Cluster separates two decisions:

1. **Which slot a key belongs to:** computed from key bytes or hash tag via CRC16 modulo 16384.
2. **Which master currently owns a slot:** defined by the cluster's slot map; can change during resharding or failover.

Example:

~~~text
Before resharding:
  shop:user:{u42}:cart     -> slot S -> Master A
  shop:user:{u42}:profile  -> slot S -> Master A

After transferring ownership of slot S:
  shop:user:{u42}:cart     -> slot S -> Master B
  shop:user:{u42}:profile  -> slot S -> Master B
~~~

**The key's slot number S does not change**, because the tag is unchanged. Only the slot-to-master mapping changes. During slot migration, individual keys may be in transit and Redis can return **MOVED** or **ASK**; multi-key operations on same-slot keys must also be evaluated during active slot transitions. Cluster-aware clients must handle topology updates and redirections properly.

When a master fails and a replica is promoted, the master owning those slots changes even though key names do not. Hash tags do not provide failover or durability: availability relies on replication, election, connectivity, cluster configuration, and replica state.

**Durability warning:** Redis replication is typically asynchronous. A write acknowledged by a primary might not reach a replica before failover. Having keys share a tag/slot does not turn Redis into a consensus-backed ACID transaction engine or guarantee zero write loss.

## 10. Applying in Java: Consistent Key Construction with Lettuce

A Java application using Redis Cluster needs a cluster-aware driver to compute slots, learn topology, and handle MOVED/ASK. **Hash tags are an input-data convention**; the driver cannot guess that two keys belong in the same slot if the application names them inconsistently.

The example below demonstrates Lettuce, assuming a lab Redis Cluster running on port 7000 with reachable nodes and a compatible Lettuce dependency.

~~~java
import io.lettuce.core.KeyValue;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;
import java.util.List;

public class RedisHashTagExample {
    // Allow only controlled or normalized technical IDs.
    static String userKey(String userId, String kind) {
        if (!userId.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid user ID");
        }
        if (!kind.matches("(profile|cart|session)")) {
            throw new IllegalArgumentException("Invalid key kind");
        }
        return "shop:prod:user:{" + userId + "}:" + kind;
    }

    public static void main(String[] args) {
        RedisClusterClient client =
            RedisClusterClient.create("redis://127.0.0.1:7000");

        try (StatefulRedisClusterConnection<String, String> conn = client.connect()) {
            RedisAdvancedClusterCommands<String, String> redis = conn.sync();

            String profile = userKey("u42", "profile");
            String cart = userKey("u42", "cart");

            redis.set(profile, "An");
            redis.set(cart, "2 items");

            // Both keys share tag u42, so they map to the same hash slot.
            List<KeyValue<String, String>> values = redis.mget(profile, cart);
            for (KeyValue<String, String> item : values) {
                System.out.println(item.getKey() + " = "
                    + (item.hasValue() ? item.getValue() : "<missing>"));
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

In production systems, initialize the driver with multiple seed endpoints and appropriate topology refresh options; configure timeouts, TLS, ACLs, and retries for your environment. Note:

- **userKey** serves as a centralized key-construction point so all services/modules follow the same rule and sanitize braces.
- The example's validation restricts **kind** to an allowlist. When adding a new data kind, update the centralized schema and tests instead of ad-hoc string concatenation.
- **RedisClusterClient** supports Cluster routing. Do not substitute a standalone RedisClient merely because you know one node's IP in the cluster.
- **MGET** illustrates a multi-key operation; results include each key/value and missing-key states. Certain client versions may offer cross-slot MGET splitting, but applications must never infer cross-shard atomicity from it.
- Do not log full key names if identifiers could leak personal data; log slots or appropriately redacted identifiers per security policy.

### 10.1. A Common Multi-Service Mistake

Service A defines:

~~~text
shop:prod:user:{u42}:cart
~~~

Service B defines:

~~~text
shop:prod:user:{shop:u42}:profile
~~~

Both appear to use ID `u42`, yet tags **u42** and **shop:u42** differ. They are not guaranteed to share a slot. If both services participate in a shared transaction, they must agree on the tag schema in **one technical contract**, with slot tests and versioned change management.

## 11. Hands-On Lab: Verifying Hash Tags and CROSSSLOT

This exercise requires a **deployed Redis Cluster in a learning environment**, e.g., on localhost port 7000. On standalone Redis, **CLUSTER KEYSLOT** may report cluster support disabled; a Cluster environment is needed to observe actual routing.

### Step 1 — Inspect Topology

~~~bash
redis-cli -c -h 127.0.0.1 -p 7000 PING
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER INFO
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER SLOTS
~~~

Verify the cluster is healthy and identify which nodes own which slot ranges. **-c** enables `redis-cli` to follow standard redirections when commands route to other masters.

### Step 2 — Compare Same-Tag and Different-Tag Keys

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:user:{42}:profile"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:user:{42}:cart"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:user:{43}:profile"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:user:42:profile"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:user:42:cart"
~~~

Observations to record:

1. The two keys tagged **{42}** definitely return the same slot.
2. The key tagged **{43}** does not strictly have to differ from **{42}**, though it usually does.
3. **lab:user:42:profile** and **lab:user:42:cart** share a prefix yet have **no guarantee** of sharing a slot.
4. If an untagged pair happens to share a slot by coincidence, that does not prove untagged syntax guarantees co-location.

### Step 3 — Test Brace Edge Cases

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:x:{42}:a"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:y:{42}:b"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:x:{}:{42}"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:x:{{42}}:a"
~~~

The first two return the same slot. The latter two hash **the full key** or a different tag per the first-brace-pair rule. This exercise helps catch automated key-assembly bugs.

### Step 4 — Try MGET on Same-Slot Keys

~~~bash
redis-cli -c -p 7000 SET "lab:user:{42}:profile" "An"
redis-cli -c -p 7000 SET "lab:user:{42}:cart" "2 items"
redis-cli -c -p 7000 MGET "lab:user:{42}:profile" "lab:user:{42}:cart"
~~~

MGET reads both same-slot keys and returns both values in requested order. The two keys remain separate Redis objects: they can carry different TTLs and exist independently.

### Step 5 — Observe CROSSSLOT Verified

Before trying a multi-key command across two users, compare:

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:user:{42}:profile"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:user:{43}:profile"
~~~

If the two slot numbers **differ**, run:

~~~bash
redis-cli -c -p 7000 MGET "lab:user:{42}:profile" "lab:user:{43}:profile"
~~~

Redis Server may respond with **CROSSSLOT Keys in request don't hash to the same slot** because the two keys belong to different slots. This is a multi-key boundary design error, **not a network error**; retrying the same command cannot fix it. If both tags happen to land in the same slot by chance, pick another tag verified via CLUSTER KEYSLOT to reside in a different slot and retry.

**MOVED/ASK** responses are fundamentally different: they instruct the client to redirect to the slot-owning node or temporary migration node, not an error from two keys spanning different slots.

### Step 6 — Check Key Count in a Slot

Look up the slot number returned for tag **42** in Step 2, then find the master owning that slot via CLUSTER SLOTS. On **the master owning that slot**, run:

~~~bash
# Replace 1234 and port 7000 with the actual slot/master in your lab.
redis-cli -p 7000 CLUSTER COUNTKEYSINSLOT 1234
~~~

This command reports only the **number of keys** currently in the slot on that node; it does not directly measure CPU, latency, or total RAM bytes. Compare with `INFO memory`, `INFO stats`, and `INFO cpu` when analyzing actual workload.

### Step 7 — Clean Up Keys Created in the Lab

~~~bash
redis-cli -c -p 7000 DEL "lab:user:{42}:profile" "lab:user:{42}:cart"
~~~

Touch only keys prefixed with **lab:** on a learning Cluster under your control. If you created extra keys to test tag **43**, delete those individually as well. Avoid running **FLUSHALL** just to clean up a lab exercise.

## 12. Real-World Project Design Decisions

### 12.1. Product Cache

Independent per-product caches:

~~~text
catalog:product:901
catalog:product:902
catalog:product:903
~~~

No tag is required. When reading multiple products, the application can issue multiple GETs or rely on driver cross-slot MGET support if available, understanding that it may involve multiple requests and is non-atomic. Avoid **catalog:{all}:product:...** just to keep MGET in one slot when product counts and traffic are large.

### 12.2. Per-User State Cache

~~~text
user:{u42}:profile
user:{u42}:settings
user:{u42}:permissions-cache
~~~

Tagging by user is useful when these states are often processed together. **Permissions-cache** still requires proper invalidation and TTLs; sharing a slot does not automatically keep cached data synchronized with the source database.

### 12.3. Rate-Limit Counters

~~~text
ratelimit:{client-812}:minute
ratelimit:{client-812}:burst
~~~

Two keys for one client can share a slot for scripted updates if needed. If a single client generates extraordinary request volume, its slot can run hot; pair with gateway/application throttling or alter the partitioning model rather than merely renaming the tag.

### 12.4. Leaderboards

~~~text
leaderboard:global
leaderboard:region:vn
leaderboard:region:sg
~~~

A single global Sorted Set is **one Redis key**, so it always lives in one slot whether or not you add a hash tag. If a leaderboard grows too big or too hot, split by region/group and aggregate in the application. Adding **{global}** never splits a single Sorted Set across shards.

### 12.5. Partitioned Streams and Queues

~~~text
jobs:{p00}:events
jobs:{p01}:events
jobs:{p02}:events
~~~

Each partition gets its own tag so partitions can spread across different shards. Producers must compute partition keys deterministically; consumers must subscribe to the assigned partitions. Global ordering of messages across partitions is not guaranteed by Redis, even though each Stream preserves its own entry ID order.

## 13. Hash Tag Design Review Checklist

Before deploying or modifying key naming rules, verify:

| Question | Sign of a Sound Design |
| --- | --- |
| Which keys must operate in the same command/transaction? | Clear co-location boundary justified by business rules |
| How narrow is the tag unit? | Independent entities are not needlessly forced into a global tag |
| What data builds the tag? | Stable IDs, consistent encoding, no ambiguous braces |
| How big/hot can each tag grow? | Estimated RAM, key count, peak ops, and value sizes |
| How is actual distribution observed? | Monitors slots, memory, CPU, network, p95/p99, and hot keys |
| Are multi-key operations tested? | Verified via CLUSTER KEYSLOT; tested for CROSSSLOT and resharding |
| Do multiple microservices construct keys? | Shared key schema/convention or consistent builder library |
| Does changing a tag need migration? | Copy, verification, TTL preservation, and concurrent write plan |
| Does the app use a cluster-aware client? | Refreshes topology, follows MOVED/ASK, and retries appropriately |
| Are assumptions made that same-slot prevents data loss? | Replication, AOF/RDB, backups, and RPO/RTO evaluated separately |

### Self-Check

1. Why are **shop:user:42:cart** and **shop:user:42:profile** not guaranteed to share a hash slot despite having a common prefix?
2. In **x{}:{42}**, does Redis hash **42** or the entire key name to compute the slot? Why?
3. Are two keys tagged **{42}** and **{0042}** guaranteed to share the same slot?
4. If a million application keys carry **{all}**, will adding more masters automatically spread load for those keys?
5. Why does **HSET profile field value** never trigger CROSSSLOT across fields of the same Hash?
6. What business or storage design changes are needed for a transaction updating two users in different slots?
7. When a slot moves from master A to master B, does the hash slot of a key with an unchanged tag change?
8. Why is measuring only slot counts per master insufficient to conclude data and load are balanced?

### Brief Suggested Answers

1. Because Redis Cluster hashes **the entire key name** when no valid hash tag is present.
2. It hashes **the entire key name** because the first brace pair is empty.
3. **No.** The two tag strings differ; they might collide onto the same slot by chance, but there is no guarantee.
4. **No.** One slot always belongs to one master at a steady state; you must change the grouping or data architecture to split load inside a hot slot.
5. Fields reside **inside a single Redis key** and do not have separate slots.
6. Choose a different co-location boundary or use coordination/distributed mechanisms outside single-node Redis transactions as required.
7. **No.** The key's hash yields the same slot; only the master owning that slot changes.
8. Because key counts, value sizes, and access frequencies can vary wildly even with equal slot counts.

Hash tags are a simple routing tool with major consequences for Redis Cluster design. **Wider tags** make it easier to co-locate keys for multi-key commands, at the risk of concentrating data and traffic into one slot. **Narrower tags** give load more opportunity to spread, while multi-key transactions/commands may cross shard boundaries. Scope tags to **the exact business unit that must be processed together**, verify slots with Redis, and measure load per master when building caches, transactions, Streams, and Java systems on Redis Cluster.
