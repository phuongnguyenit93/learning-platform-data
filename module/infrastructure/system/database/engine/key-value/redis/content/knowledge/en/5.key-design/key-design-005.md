# RENAME, RENAMENX, and COPY in Redis Key Design

Redis stores data as key–value pairs. When deploying a new version, migrating key names, creating copies for comparison, or reorganizing namespaces, choosing the right operation prevents accidental data deletion, corrupted TTLs, or unintended side effects for Java clients.

This lesson belongs to the **Key Design** chapter of the Redis module and focuses on **RENAME**, **RENAMENX**, and **COPY**. These three commands work across multiple Redis data types such as String, Hash, List, Set, Sorted Set, and Streams; they operate on **key names and stored objects**, without converting data types or value formats.

## 1. Quick Comparison of the Three Commands

| Feature | RENAME | RENAMENX | COPY |
| --- | --- | --- | --- |
| Syntax | **RENAME source destination** | **RENAMENX source destination** | **COPY source destination [DB db] [REPLACE]** |
| Purpose | Move to a new name | Move if the new name does not yet exist | Duplicate to a new name |
| Source after success | Disappears | Disappears | Remains intact |
| If destination already exists | Overwrites | Returns 0, no change | Returns 0; add REPLACE to overwrite |
| If source does not exist | Error **ERR no such key** | Error **ERR no such key** | Returns 0 |
| Return value on success | **OK** | **1** | **1** |
| New destination TTL | Inherited from source | Inherited from source | Copies source's expiration time |
| Database scope | Within current DB | Within current DB | Can specify destination DB on standalone |
| Version | From very early Redis versions | From very early Redis versions | Redis 6.2 and later |

In the table, **source** and **destination** are two **key names**. Calling **RENAME cart:42 cart:42:old** renames the key without changing the fields inside the Hash.

~~~mermaid
flowchart TD
    A["Need a key operation?"] --> B{"Keep the source key?"}
    B -->|Yes| C["COPY"]
    C --> D{"Destination exists?"}
    D -->|Yes, overwrite allowed| E["COPY ... REPLACE"]
    D -->|Do not overwrite| F["Default COPY"]
    B -->|No| G{"Allow overwriting destination?"}
    G -->|Yes| H["RENAME"]
    G -->|No| I["RENAMENX"]
~~~

**Note:** these commands run on the Redis server and do not automatically synchronize different key versions across the application. After renaming, any component still writing to the old name can recreate the old key.

## 2. RENAME: Rename and Replace the Destination Key

### 2.1. Syntax and Example

~~~redis
RENAME source destination
~~~

When the source exists, Redis renames it and returns **OK**. If the destination already holds data, Redis replaces **the entire** destination object with the source object. The source key no longer exists under its original name.

~~~bash
redis-cli SET lab:rename:from "version-2"
redis-cli SET lab:rename:to "version-1"

redis-cli RENAME lab:rename:from lab:rename:to
# "OK"

redis-cli GET lab:rename:to
# "version-2"

redis-cli EXISTS lab:rename:from
# (integer) 0
~~~

There is no merge step between source and destination. If source is a Hash and destination is a String, after RENAME the destination is a Hash. If source is a Sorted Set, destination becomes that Sorted Set with all members and scores preserved.

### 2.2. When Source Does Not Exist

~~~bash
redis-cli DEL lab:rename:missing
redis-cli RENAME lab:rename:missing lab:rename:other
# (error) ERR no such key
~~~

The source key may not exist because it was never created, was deleted, or its TTL expired. Before investigating further, verify the key name, the currently SELECTed database, and whether another worker already moved the key.

If source and destination are identical, the operation is useless for schema/key changes. Do not rely on this edge case; very old Redis versions handled it differently.

### 2.3. Overwrite Risk

Suppose:

~~~text
orders:42:current -> Current order Hash
orders:42:backup  -> Backup Hash kept for reconciliation
~~~

The command:

~~~redis
RENAME orders:42:current orders:42:backup
~~~

will **destroy the previous backup data** if both keys exist. Run RENAME only when business rules genuinely permit replacing the destination. Atomic execution of a command does not mean the operation can be automatically undone.

## 3. RENAMENX: Conditional Rename

### 3.1. Syntax and Response

~~~redis
RENAMENX source destination
~~~

**NX** means "if destination does not exist." If source exists and destination is absent, Redis renames it and returns **1**. If destination exists, Redis leaves both keys untouched and returns **0**. If source does not exist, Redis returns an error.

~~~bash
redis-cli SET lab:nx:draft draft-content
redis-cli SET lab:nx:final published-content

redis-cli RENAMENX lab:nx:draft lab:nx:final
# (integer) 0

redis-cli GET lab:nx:draft
# "draft-content"
redis-cli GET lab:nx:final
# "published-content"
~~~

After explicitly deleting the destination in a **test environment**:

~~~bash
redis-cli DEL lab:nx:final
redis-cli RENAMENX lab:nx:draft lab:nx:final
# (integer) 1

redis-cli EXISTS lab:nx:draft
# (integer) 0
redis-cli GET lab:nx:final
# "draft-content"
~~~

### 3.2. Why Not Check EXISTS and Then RENAME?

~~~text
Client A: EXISTS article:final -> 0
Client B: SET article:final "Published by B"
Client A: RENAME article:draft article:final
          -> B's data is overwritten
~~~

There is a gap between **EXISTS** and **RENAME** during which another client can create the destination key. **RENAMENX** combines the existence check and rename into one atomic Redis command, eliminating this gap.

It is a suitable choice for **promoting a draft to published**, **moving a cache key only if no fresh result exists yet**, or **claiming a unique destination name**. Still, when destination already exists, returning 0 only signals a conflict; the application must still decide whether to keep the destination, check versions, perform a controlled retry, or report an error.

### 3.3. Do Not Confuse with SET NX

**SET key value NX** only sets a String value when the key does not exist. **RENAMENX** moves **an entire existing key**, including Hash, List, or Sorted Set types, provided the destination does not exist. They share similar conditional semantics but perform different actions.

## 4. COPY: Duplicate While Preserving the Source

### 4.1. Syntax

~~~redis
COPY source destination [DB destination-db] [REPLACE]
~~~

Available since Redis 6.2, **COPY** creates a new key holding a duplicate of the source value. On success it returns **1**, and the source remains intact. If copying cannot proceed—for example, destination already exists without **REPLACE**, or source does not exist—it returns **0**.

~~~bash
redis-cli SET lab:copy:original "active"
redis-cli DEL lab:copy:snapshot

redis-cli COPY lab:copy:original lab:copy:snapshot
# (integer) 1

redis-cli MGET lab:copy:original lab:copy:snapshot
# 1) "active"
# 2) "active"

redis-cli SET lab:copy:snapshot "archived"
redis-cli GET lab:copy:original
# "active"
~~~

Source and destination are **independent keys after copying**. COPY does not create an alias and does not automatically update the destination when the source changes.

### 4.2. COPY with Hash and Compound Data Types

~~~bash
redis-cli HSET lab:copy:product name "Keyboard" stock 8
redis-cli DEL lab:copy:product:snapshot

redis-cli COPY lab:copy:product lab:copy:product:snapshot
# (integer) 1

redis-cli HINCRBY lab:copy:product:snapshot stock -1
# (integer) 7

redis-cli HGET lab:copy:product stock
# "8"
~~~

Modifying `stock` in the copied Hash does not affect the source Hash. The same rule applies to changing Set members or Sorted Set scores after copying. A copy reflects data only at **the moment COPY executed**.

### 4.3. REPLACE Allows Overwriting

~~~bash
redis-cli SET lab:copy:source "new"
redis-cli SET lab:copy:destination "old"

redis-cli COPY lab:copy:source lab:copy:destination
# (integer) 0; source and destination unchanged

redis-cli COPY lab:copy:source lab:copy:destination REPLACE
# (integer) 1

redis-cli GET lab:copy:source
# "new"
redis-cli GET lab:copy:destination
# "new"
~~~

**REPLACE** causes COPY to replace both the destination's value and its TTL. The source stays intact, unlike RENAME.

### 4.4. COPY to Another Logical Database

In standalone Redis with multiple logical databases:

~~~bash
redis-cli -n 0 SET lab:config:source ready
redis-cli -n 0 COPY lab:config:source lab:config:backup DB 1
# (integer) 1

redis-cli -n 1 GET lab:config:backup
# "ready"
~~~

**DB 1** refers only to logical database 1 **on the same Redis server**. This parameter does not target a remote server and does not move data across Redis clusters. Redis Cluster uses only database 0, so the DB 1 example does not apply in Cluster.

## 5. How Is TTL Handled?

**TTL** defines the remaining time before Redis expires a key. A common mistake when renaming cache keys is unintentionally altering the destination's TTL.

| Scenario | TTL After Operation |
| --- | --- |
| **RENAME** succeeds | Source's TTL moves with the key to destination; destination's old TTL is discarded. |
| **RENAMENX** returns 1 | Source's TTL moves with the key to destination. |
| **RENAMENX** returns 0 | Both keys retain their existing TTLs. |
| **COPY** returns 1 | Destination receives source's expiration time as of the copy. |
| **COPY ... REPLACE** returns 1 | Destination's old TTL is replaced by source's expiration time. |

### 5.1. RENAME Does Not Restart TTL

~~~bash
redis-cli SET lab:ttl:from token-value EX 300
redis-cli SET lab:ttl:to old-value EX 10
redis-cli RENAME lab:ttl:from lab:ttl:to

redis-cli TTL lab:ttl:to
# approximately 300 seconds, counting down over time
~~~

Because source had a 300-second TTL, destination inherits source's expiration; destination's old 10-second TTL is gone. If source had no TTL, destination after RENAME also has no TTL, even if destination previously had one.

### 5.2. COPY Copies the Expiration Timestamp

~~~bash
redis-cli SET lab:ttl:otp 123456 EX 120
redis-cli COPY lab:ttl:otp lab:ttl:otp-copy

redis-cli PTTL lab:ttl:otp
redis-cli PTTL lab:ttl:otp-copy
# Two close values; slight difference due to when each command was called.
~~~

COPY **does not grant a fresh 120-second window** if the source already existed for some time before copying. Both keys inherit the same expiration timestamp as of the operation.

**TTL key** returns remaining seconds; **PTTL key** returns milliseconds. A result of **-1** means the key exists without a TTL, and **-2** means the key does not exist.

### 5.3. Setting a Separate TTL for the Copy

If the copy needs a longer or shorter lifetime than the source, you can call **EXPIRE** after COPY:

~~~bash
redis-cli COPY lab:ttl:otp lab:ttl:archive REPLACE
redis-cli EXPIRE lab:ttl:archive 3600
~~~

These are **two separate commands**. If another client can read or modify the destination key between them, design an appropriate transaction or script. Do not arbitrarily extend the TTL of sessions, OTPs, or sensitive data merely to keep an archive: retention durations must follow business policy.

## 6. Atomicity and Concurrency Scenarios

Each **RENAME**, **RENAMENX**, or **COPY** command is a single atomic operation on a Redis node. Another client cannot observe a half-completed RENAME or a partially copied Hash.

However, **a sequence of multiple commands does not automatically become a transaction**.

~~~text
T0: Worker A checks that old-key exists.
T1: Worker B writes to old-key again.
T2: Worker A renames old-key -> new-key.
T3: Worker B keeps writing to old-key.
T4: Redis now has both a newly written old-key and the migrated new-key.
~~~

The rename itself is atomic, but **application instances still using the old name can recreate it**. This is a cutover issue requiring reader/writer coordination across application versions.

### 6.1. What Is and Is Not Guaranteed

- **RENAME** guarantees moving the key in one operation, but overwrites the destination if it already exists.
- **RENAMENX** guarantees checking that destination is empty and renaming in one operation.
- **COPY** guarantees creating the duplicate in one operation, but subsequent updates to source do not propagate to destination.
- Redis does not turn **COPY → EXPIRE → DEL** into a transaction just because the three commands are sent back-to-back.
- An atomic operation on a Redis primary does not mean the data is already durable across all replicas or storage.

If you need to evaluate multiple conditions and mutate multiple keys, consider **WATCH with MULTI/EXEC** or **Lua scripting**, respecting hash slot rules in Cluster. Do not replace RENAMENX with those heavier mechanisms if the requirement is simply renaming when destination is absent.

### 6.2. Race Conditions When Cleaning Up Old Keys

After **RENAME old-key new-key**, **old-key** is already gone. There is no need to call **DEL old-key** afterward "just to be safe." If another application instance recreated old-key in the meantime, an unconditional DEL could delete fresh data.

Similarly, **COPY** does not automatically make the source key read-only. During migration, both names may be updated by different flows. Define clearly which source is authoritative and when the dual-running period ends.

## 7. Redis Cluster and Hash Slots

In Redis Cluster, commands operating on two keys simultaneously—such as RENAME, RENAMENX, and COPY—typically require **source and destination to share the same hash slot**. Simply residing on the same Redis node is insufficient if they belong to two different slots.

The following names are **not guaranteed** to share a slot:

~~~redis
RENAME cart:42:v1 cart:42:v2
~~~

To place a group of keys in the same slot, use a Redis hash tag:

~~~redis
RENAME cart:{42}:v1 cart:{42}:v2
RENAMENX draft:{42}:profile final:{42}:profile
COPY cart:{42}:v2 cart:{42}:backup
~~~

Redis computes the slot from the substring inside the curly braces according to hash tag rules. In all three examples above, both keys in each command contain **{42}**, so they map to the same slot.

~~~mermaid
flowchart LR
    A["cart:{42}:v1"] --> S["Hash slot for {42}"]
    B["cart:{42}:v2"] --> S
    C["cart:{42}:backup"] --> S
    D["cart:{43}:v1"] --> T["Hash slot for {43}"]
~~~

**Do not apply a single hash tag like {global} to every key** just to make rename commands work. That can funnel all load onto a single slot/shard and defeat Redis Cluster's ability to distribute data evenly. Group only by truly related entities: order, user, shopping cart, or tenant.

If you need to move data across slots/nodes or between two different clusters, use an appropriate migration workflow. **COPY ... DB 1** is not a way to move data to another cluster, and Redis Cluster does not support logical databases other than 0.

## 8. Performance, Memory, and Operational Risks

**RENAME** and **RENAMENX** typically have O(1) complexity for the rename itself. However, when RENAME **overwrites a very large destination key**, freeing the old destination object can cause significant latency. Test with production-like data sizes.

**COPY** must duplicate the value. Complexity depends on data type and element count: for many nested structures it can be O(N) in the number of elements; for Strings, copying has different complexity characteristics. Both source and destination objects coexist, consuming additional memory. Keep snapshot counts and value sizes within your RAM budget while watching **used_memory**, **maxmemory**, eviction policy, and observed latency.

Risk and mitigation table:

| Operation | Key Risk | How to Control |
| --- | --- | --- |
| RENAME a large key over a destination holding a large structure | Overwrites and loses data; freeing old destination can stall | Confirm overwrite rules; test on staging; monitor latency. |
| RENAMENX across multiple workers | One worker wins; others hit conflicts | Must inspect 1/0 return value and handle or report conflicts. |
| Bulk COPY of large Hashes/Sorted Sets | Spikes RAM and CPU; can trigger cache pressure and evictions | Stage in batches, rate-limit, and measure resources. |
| COPY a key near TTL expiration | The copy also expires soon | Inspect TTL and adjust the copy's TTL per policy if appropriate. |
| RENAME while old pods still write to the old name | Old key is recreated; data diverges | Coordinate reader/writer cutover and monitor the legacy namespace. |

**COPY is not an independent backup.** It creates a new key within the same Redis deployment and does not fully protect against accidental deletion, node crashes, data loss on failover, or failures of the Redis system itself. Disaster recovery requires tested persistence, snapshots, replication, and restore procedures.

## 9. Using These Commands in Java Applications

In Java systems using Lettuce, Jedis, or Spring Data Redis, rely on command return values to distinguish **success**, **conflict because destination exists**, **missing source**, and **network/timeout errors**.

Example with Lettuce sync API:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RenameIfAbsentExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");

        try {
            try (StatefulRedisConnection<String, String> connection =
                    client.connect()) {
                RedisCommands<String, String> redis = connection.sync();

                String source = "cache:{42}:profile:v1";
                String destination = "cache:{42}:profile:v2";

                // Conditional command: move only if destination does not exist.
                Boolean moved = redis.renamenx(source, destination);

                if (Boolean.TRUE.equals(moved)) {
                    System.out.println("Moved");
                } else {
                    System.out.println("Destination already exists");
                }
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

This example assumes **source** already exists. If source is absent, Redis returns a command error and the client may throw an exception rather than returning `false` to indicate a missing source.

For real Redis Cluster deployments, use an appropriate cluster-aware client; the initialization above targets standalone Redis. When calling COPY from Java, verify Redis version **6.2+** and your client library's API before using the **REPLACE** option.

### Timeouts and Retries

A Java client can send RENAME/RENAMENX/COPY and encounter a **command timeout** due to network slowness. A client-side timeout **does not prove Redis failed to execute the operation**.

If you blindly retry RENAME, the source may already be gone. If you retry COPY, the destination may already exist; default COPY will return 0 on retry, while COPY REPLACE on retry could overwrite newer data written by another client. For critical migrations:

1. Attach an **operation ID** or version to the migration plan.
2. Inspect source/destination state, types, and relevant metadata.
3. Retry only when you understand the side effects of repetition.
4. Design a reconciliation strategy when command outcomes are uncertain.

## 10. Controlled Namespace Migration Workflow

Suppose the system has **cache:v1:product:42** and wants to move to **cache:v2:product:42**:

1. **Define the rules:** can v1 data still be modified? Could v2 already exist? Must TTL be preserved?
2. **Prepare the application:** pick when readers/writers switch to v2; decide whether fallback reads from v1 are needed during compatibility.
3. **Choose the command:** use **COPY** if v1 must stay for verification; use **RENAMENX** if overwriting v2 is forbidden; use **RENAME** once replacing v2 is approved.
4. **Execute in batches:** avoid copying or renaming massive key counts all at once on production Redis.
5. **Monitor:** track EXISTS, TTL, v1/v2 cache read ratios, write errors, and conflicts.
6. **Stop v1 writes before cleanup:** verify old instances cannot recreate v1 keys, then remove leftover keys via your cleanup workflow.

For Redis Cluster, design **hash tags from the beginning** if keys are expected to need RENAME/COPY together. When two namespaces live in different slots, plan a separate data-transfer path rather than relying on direct single-command moves.

## 11. Common Diagnostics

Basic observation commands:

~~~bash
redis-cli EXISTS lab:source
redis-cli EXISTS lab:destination
redis-cli TYPE lab:source
redis-cli TYPE lab:destination
redis-cli PTTL lab:source
redis-cli PTTL lab:destination

redis-cli INFO server
redis-cli INFO memory
redis-cli SLOWLOG GET 10
~~~

**EXISTS key1 key2** returns the total count of existing keys among the arguments, not per-key statuses. Query each key individually to distinguish them accurately.

| Symptom | Interpretation and What to Check |
| --- | --- |
| **ERR no such key** on RENAME/RENAMENX | Source is absent; check TTL, database, namespace, and other writers. |
| **RENAMENX** returns 0 | Destination already exists; both keys are kept and conflict must be handled. |
| **COPY** returns 0 | Either source is missing or destination exists without REPLACE. |
| **ERR unknown command 'COPY'** | Check Redis version, command policies, and whether the command is disabled. |
| **CROSSSLOT** | Source and destination belong to different hash slots in Redis Cluster. |
| COPY succeeds but copy expires quickly | COPY inherits source's expiration timestamp. |
| RAM spikes during COPY | Both source and copy occupy memory simultaneously. |
| Old key name reappears after RENAME | Some application component is still writing to the old name. |
| Client timeout yet data changed | Response was delayed or lost; reconcile state instead of blind retries. |

When finding many keys sharing a prefix for migration, use paginated **SCAN** on large datasets. Do not run **KEYS prefix*** casually in production because listing too many keys can block Redis.

## 12. Comprehensive Practice Lab

Run only on local or staging Redis. Use the **lab:** prefix for all keys.

**Exercise 1 — Observing RENAME and TTL**

~~~bash
redis-cli SET lab:r:old alpha EX 180
redis-cli SET lab:r:new beta EX 10
redis-cli RENAME lab:r:old lab:r:new
redis-cli GET lab:r:new
redis-cli TTL lab:r:new
redis-cli EXISTS lab:r:old
~~~

Expected: old name is gone; destination holds **alpha** and source's expiration (~180 seconds), not the destination's old 10-second TTL.

**Exercise 2 — Observing RENAMENX and Conflicts**

~~~bash
redis-cli SET lab:n:draft draft
redis-cli SET lab:n:final published
redis-cli RENAMENX lab:n:draft lab:n:final
# 0

redis-cli GET lab:n:draft
redis-cli GET lab:n:final
~~~

Expected: both keys remain unchanged. If you delete the destination in your lab environment and rerun the command, the result becomes 1 while source still exists.

**Exercise 3 — Observing COPY REPLACE**

~~~bash
redis-cli SET lab:c:source payload EX 120
redis-cli SET lab:c:target obsolete EX 10

redis-cli COPY lab:c:source lab:c:target
# 0

redis-cli COPY lab:c:source lab:c:target REPLACE
# 1

redis-cli GET lab:c:source
redis-cli GET lab:c:target
redis-cli PTTL lab:c:source
redis-cli PTTL lab:c:target
~~~

Expected: both keys hold **payload**, source still exists, and destination's TTL is close to source's TTL.

**Exercise 4 — Cluster Rules**

Analyze why **RENAMENX draft:{42} live:{42}** uses the same slot, whereas **RENAMENX draft:{42} live:{43}** usually does not. State the risk if every key uses the hash tag **{global}**.

**Exercise 5 — Designing a Migration for 30 Java Pods**

Suppose 30 pods read/write **cache:v1:product:42**; the team wants to move to **cache:v2:product:42**. Write a plan covering reader/writer cutover, command choice when destination exists, TTL policy, timeout handling, when v1 can be deleted, and metrics to monitor.

### Self-Assessment Questions

1. After RENAME, are the destination's old value and TTL preserved?
2. Why is **EXISTS** followed by **RENAME** not equivalent to **RENAMENX**?
3. Does COPY returning 0 always mean the destination already exists?
4. Does copying a key close to expiration reset its full TTL on the new key?
5. Why does a copied Hash not automatically stay in sync with the source Hash?
6. Why might two keys with the same prefix in Cluster still fail to RENAME onto each other?
7. If a Java client times out after sending RENAMENX, can you conclude the operation failed?
8. When should COPY be chosen over RENAME to support two application versions side by side?

**Key takeaway:** **RENAME** moves and allows overwriting; **RENAMENX** moves only if destination does not exist; **COPY** creates a duplicate while keeping the source. All three must fit into your Redis namespace design, TTL policy, data structures, concurrency model, and actual slot distribution before being used to alter live application data.
