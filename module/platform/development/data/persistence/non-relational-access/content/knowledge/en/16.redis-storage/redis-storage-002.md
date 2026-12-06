# String, Hash, List, Set, and Sorted Set by Operation Type

## Learning Objectives

After this lesson, you will be able to:

- Choose **Redis String, Hash, List, Set, or Sorted Set** based on read/write patterns, ordering, uniqueness, and update scope rather than only looking at JSON shape.
- Use key Redis commands, understand their return values, relative complexity, and limitations at large data sizes.
- Distinguish **fetching a key**, **fetching a field**, **checking membership**, **fetching by List position**, **fetching by score/rank**, and **searching by arbitrary attributes**.
- Design multi-tenant-safe key namespaces, TTLs, invalidation strategies, and concurrent updates across multiple structures.
- Write Java using **Lettuce** or **Spring Data Redis** to work with the five data types; handle connection errors, timeouts, and non-idempotent commands.
- Evaluate trade-offs when using Redis as a cache, counter, read index, queue, or source store, while recognizing persistence and replication limits.
- Build tests covering ordering, duplicates, expiration, retries, concurrency, and data drift across structures.

## 1. Choosing a Data Structure from the Business Operation

The **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module studies how Java applications access NoSQL data: documents with MongoDB, key-value with Redis, wide-column with Cassandra, and graphs with Neo4j. In the **Redis Storage** chapter, the key question is:

> What does the application want to **do with the data**, and what direct Redis operation supports that need?

Consider a device monitoring system in a factory:

- Count the total number of heartbeats sent by a device.
- Store the current device configuration and update only the `status` field.
- Sequentially process a list of tasks to execute.
- Know which devices belong to the `critical` group, with no duplicate IDs.
- List the 20 devices that sent heartbeats most recently.

You should not store everything as one big JSON string and then `GET` the whole value, edit it in Java, and `SET` it back for every operation. Doing so both increases network payload and risks losing updates when multiple requests read the same stale version simultaneously.

### 1.1. Quick Selection Matrix

| Redis Type | Prominent Operation Pattern | Typical Commands | Poor Fit |
| --- | --- | --- | --- |
| **String** | Read/write whole value, payload cache, atomic counters, single-key claim | `GET`, `SET`, `INCRBY`, `MGET` | Updating a single field inside a JSON string directly |
| **Hash** | Read/update multiple named fields within one object | `HGET`, `HSET`, `HMGET`, `HINCRBY`, `HDEL` | Automatically finding all objects with `status=ACTIVE` |
| **List** | Push/pop at both ends, FIFO/LIFO, ordered buffer | `LPUSH`, `RPUSH`, `LPOP`, `BRPOP`, `LRANGE` | Unique membership, arbitrary element lookup, queues needing durable ACK |
| **Set** | Deduplicated collection, membership test, intersection/union/difference | `SADD`, `SISMEMBER`, `SREM`, `SINTER` | Stable ordering, ranking, fetching most recent |
| **Sorted Set (ZSet)** | Ranking, top N, ordering by time/score, score range queries | `ZADD`, `ZRANGE`, `ZREVRANGE`, `ZSCORE`, `ZREM` | Ad-hoc multi-attribute queries; scores have floating-point limits |

~~~text
Need a single value or counter?                -> String
Need to update individual fields of an entity? -> Hash
Need to push/pop at the head or tail in order? -> List
Need unique IDs and set operations?            -> Set
Need IDs ordered by score/time?                -> Sorted Set
Need ad-hoc queries across multiple fields?    -> Consider Search/query engine
Need a message queue with consumer group/ACK?  -> Consider Redis Streams
~~~

**Note:** the last two lines mention alternative choices when requirements exceed the five basic types, not implying that Search or Streams are one of the five types in this lesson.

### 1.2. Redis Is a Typed Key → Value Store

Each Redis key has one value type at any given time. A key holding a Hash cannot be read with `GET` like a String:

~~~redis
HSET device:factory-a:pump-07 status ACTIVE
GET device:factory-a:pump-07
~~~

The second command will be rejected with a data type error such as `WRONGTYPE`. To inspect the type on the read side:

~~~redis
TYPE device:factory-a:pump-07
~~~

**The key namespace is part of the schema.** A clear convention such as `device:<tenant>:<id>` or `device-status:<tenant>:<id>` reduces confusion between keys holding Hashes and Strings. Never change an active key from String to Hash without a migration plan and client coordination.

### 1.3. Do Not Mistake Redis Core for a Query Database

Redis supports direct operations by **key**, Hash field, Set member, and Sorted Set score. Redis core **does not automatically create secondary indexes over arbitrary attributes** inside JSON Strings or Hashes.

For example, storing one million `device:*` hashes does not make the query "all `ACTIVE` devices at site-2, sorted by heartbeat" appear automatically. You need to:

1. Maintain **secondary Sets/Sorted Sets** matching that read pattern.
2. Use an appropriate Redis Search/Query Engine feature, if your deployment supports it.
3. Or read from a source database/another read model with appropriate indexes.

Never use `KEYS device:*` as an implementation for an endpoint that must run reliably on large datasets.

## 2. String: Single Values, Monolithic Payloads, and Counters

### 2.1. Storing and Reading a Single Value

~~~redis
SET device:factory-a:pump-07:last-status ACTIVE
GET device:factory-a:pump-07:last-status
~~~

Strings support binary values and are not required to be UTF-8 text. Java clients typically configure a codec/serializer to read them as `String`, bytes, JSON, or other types.

A cache payload:

~~~redis
SET order:shop-a:o-117:summary "{\"status\":\"PAID\",\"version\":8}" EX 300
GET order:shop-a:o-117:summary
TTL order:shop-a:o-117:summary
~~~

`EX 300` sets a 300-second TTL from the moment of `SET`. After the deadline, `GET` may return nil. However, **a cache nil does not prove the entity does not exist in MongoDB/Cassandra/Neo4j**.

### 2.2. Plain `SET` Replaces the Value and Can Erase the Old TTL

~~~redis
SET session:shop-a:s-17 "payload-v1" EX 600
SET session:shop-a:s-17 "payload-v2"
TTL session:shop-a:s-17
~~~

Under standard `SET` semantics, the second command **clears the prior expiration time** if no TTL option or supported `KEEPTTL` flag is passed. This can turn a 10-minute session into an immortal key.

To keep the current key's TTL:

~~~redis
SET session:shop-a:s-17 "payload-v3" KEEPTTL
~~~

If you want to extend the TTL on every write, explicitly specify `EX`/`PX`. **Pick one consistent policy**: fixed TTL from creation or sliding TTL on access/update, and test that policy.

### 2.3. Atomic Commands for Counters

Read–modify–write anti-pattern:

~~~text
A: GET heartbeat-count = 100
B: GET heartbeat-count = 100
A: SET heartbeat-count = 101
B: SET heartbeat-count = 101

Expected 102, actual 101.
~~~

Replace with:

~~~redis
SET heartbeat:factory-a:pump-07:count 100
INCR heartbeat:factory-a:pump-07:count
INCRBY heartbeat:factory-a:pump-07:count 10
DECRBY heartbeat:factory-a:pump-07:count 2
~~~

`INCR`, `INCRBY`, and `DECRBY` perform atomic server-side updates on the current value, preventing lost updates where two clients both compute from 100. The value must be a valid integer within the range supported by Redis.

**Limitation:** if `INCRBY` is applied by Redis but the response back to Java is lost, retrying the same operation can add **a second time**. Atomicity of a command does not equal idempotency of a request.

### 2.4. Conditional Write Based on Key Existence

~~~redis
SET lock:factory-a:pump-07 worker-17 NX PX 30000
~~~

- `NX`: only set the value if the key **does not yet exist**.
- `PX 30000`: 30,000-millisecond TTL.
- Whether setting succeeded or failed must be distinguished from a connection error.

This pattern can assist with short-term claims/leases, but **it is not an unconditionally safe distributed lock across every failover**. A worker may hang past the lease, the lock expires, and the old worker keeps running. For operations on external systems, you need an ownership token, atomic token-checking deletion, and potentially a **fencing token** on the protected system.

Never rely on a short-TTL Redis lease alone as the sole safeguard for money transfers or exact inventory.

### 2.5. `GET` and `MGET`

~~~redis
MGET device:factory-a:pump-01:last-status device:factory-a:pump-02:last-status
~~~

`MGET` is useful when the exact list of keys is already known. The result preserves the order of the requested keys; missing keys return nil at their respective positions.

In **Redis Cluster**, multi-key commands follow hash slot rules; if keys do not share the same slot, commands like `MGET` can be rejected with `CROSSSLOT`. Never assume all keys for the same tenant live on one node, or bundle an entire tenant's keys under one hash tag without evaluating hot-slot risk.

### 2.6. When Not to Use String?

- When only updating `status` inside a very large JSON payload with high write concurrency: `GET` → deserialize → `SET` of the full payload is costly and risks lost updates. Consider Hash or controlled CAS/scripting.
- When you need to find all devices with `siteId=site-2`: `GET` by key does not answer this inverted lookup.
- When you need top 20 by timestamp: Strings have no collection ordering; use a Sorted Set.
- When you must guarantee an event is processed exactly once: a simple counter or String flag is insufficient.

## 3. Hash: Updating Individual Attributes of an Entity

### 3.1. Creating and Reading a Hash

A Hash key:

~~~redis
HSET device:factory-a:pump-07 siteId site-2 status ACTIVE firmware 2.4.1 version 7
HGET device:factory-a:pump-07 status
HMGET device:factory-a:pump-07 status firmware version
HGETALL device:factory-a:pump-07
~~~

A Hash is a **field → value** map inside a single key. With a string-codec client, every field and value is read as a string; the application must parse integers, enums, timestamps, and validate schema itself.

`HGET` on a missing field returns nil. **Nil can mean either the field is missing or the entire key is missing**; if you need to distinguish them accurately, use `EXISTS`/`HEXISTS` per contract and watch for races between separate commands.

### 3.2. Updating One Field Without Replacing the Whole Object

~~~redis
HSET device:factory-a:pump-07 status MAINTENANCE
HSET device:factory-a:pump-07 firmware 2.4.2
HDEL device:factory-a:pump-07 firmware
~~~

`HSET` modifies only the specified field rather than rewriting the entire Hash. `HDEL` deletes one field; it **does not** delete the entire device unless no fields remain in the key.

When two independent requests change `firmware` and `siteId`, they avoid overwriting each other's fields compared to overwriting a single JSON String. However, if two requests simultaneously change `status`, a standalone `HSET` is still "last write wins" and can break state machines.

### 3.3. Numeric Fields and Atomic Operators

~~~redis
HSET device:factory-a:pump-07 heartbeatCount 100
HINCRBY device:factory-a:pump-07 heartbeatCount 1
HINCRBY device:factory-a:pump-07 heartbeatCount 5
~~~

`HINCRBY` updates an integer field inside a Hash atomically. If the field does not exist yet, Redis starts from 0 per command semantics. If the field holds text that cannot be parsed as a valid integer, the command returns an error; **do not catch the error and overwrite with 0**, as that destroys anomalous data.

`HINCRBYFLOAT` can serve certain measurements, but financial/capital calculations requiring exact precision should use integer minor units or an appropriate numeric model rather than treating binary floating-point numbers as exact accounting.

### 3.4. Hash Does Not Automatically Create Field-Level Secondary Indexes

Creating one million keys:

~~~text
device:factory-a:pump-001 -> Hash(status=ACTIVE,...)
device:factory-a:pump-002 -> Hash(status=MAINTENANCE,...)
...
~~~

does not enable Redis core to execute a query like:

~~~sql
SELECT * FROM devices WHERE status = 'ACTIVE';
~~~

One approach is maintaining a **secondary Set**:

~~~redis
SADD devices:factory-a:status:ACTIVE pump-001
SADD devices:factory-a:status:MAINTENANCE pump-002
~~~

When the status changes, you must **update both the source Hash and the index Sets** under a consistent policy. A later section covers how to use transactions/scripts and handle data drift.

### 3.5. Hash and TTL

`EXPIRE` applies to **the entire Hash key**, and does not automatically create independent TTLs per field in the traditional design:

~~~redis
EXPIRE device:factory-a:pump-07 3600
TTL device:factory-a:pump-07
~~~

Newer Redis versions offer Hash field-level expiration commands; **availability and semantics depend on the version**. Do not assume field TTL exists on every Redis deployment. When fields must expire at different times and the system lacks field TTL, you can use separate keys, expiry metadata, or controlled cleanup jobs.

`HSET` on an existing key normally **does not reset the key's TTL**. However, when a key is newly created via `HSET`, it has no TTL automatically; if the application runs `HSET` and `EXPIRE` separately and the process dies in between, the key may persist unintentionally. For mandatory TTL invariants, use a transaction/script where supported and test failure between steps.

### 3.6. The Cost of `HGETALL`

`HGETALL` returns **every field** in the Hash. For very large Hashes or thousands of attributes, network payload and conversion time grow with field count.

If you only need `status` and `version`, use `HMGET` or two `HGET` calls as needed. For Hashes with many fields that must be iterated gradually, `HSCAN` supports cursor-based traversal, though it does not create a fixed snapshot and may return duplicates when data changes.

Hashes usually fit **entities with a bounded number of fields and a clear schema**; do not turn one Hash into a collection of millions of fields without evaluating big-key and hot-key risks.

## 4. List: Pushing/Popping at Both Ends and Processing Order

### 4.1. Lists Preserve Order and Allow Duplicates

A Redis List is an ordered sequence. Elements can repeat:

~~~redis
RPUSH device:factory-a:pump-07:events STARTED HEARTBEAT HEARTBEAT STOPPED
LRANGE device:factory-a:pump-07:events 0 -1
LLEN device:factory-a:pump-07:events
~~~

`RPUSH` appends to the **right**; `LPUSH` prepends to the **left**. `LRANGE key 0 -1` reads the entire List (only appropriate when size is bounded).

Do not use a List just to "store many IDs" if the primary need is unique membership or intersecting two ID sets; a Set is usually better suited.

### 4.2. FIFO Has Two Symmetric Patterns

If the producer pushes on the left and the consumer pops from the right:

~~~redis
LPUSH jobs:factory-a job-001
LPUSH jobs:factory-a job-002
RPOP jobs:factory-a
RPOP jobs:factory-a
~~~

Pop order is `job-001`, then `job-002` (**FIFO**), barring other interference.

The symmetric pattern:

~~~redis
RPUSH jobs:factory-a job-003 job-004
LPOP jobs:factory-a
~~~

`RPUSH` + `LPOP` is also FIFO. If producer and consumer mistakenly use the same end (`LPUSH` + `LPOP`), behavior turns into **LIFO/stack**.

### 4.3. Waiting for Work with Blocking Commands

~~~redis
BLPOP jobs:factory-a 5
~~~

Redis can wait up to 5 seconds for an element at the left head; if none arrives, it times out per command semantics. Timeout is in **seconds**, and `0` means wait indefinitely in many traditional blocking commands.

Blocking commands require a dedicated connection and timeout configuration in the application. Do not let a Java thread block indefinitely on a connection shared with other commands; distinguish **queue timeout (no job)** from **Redis connection failure**.

### 4.4. `LPOP`/`RPOP` Have No Post-Processing ACK Mechanism

A single `LPOP` removes the element from the List. If a worker crashes **after popping but before finishing the job**, the job may be lost from the queue:

~~~text
Queue contains job-007
Worker LPOP -> receives job-007, job removed from List
Worker crashes
No trace of job-007 remains in the queue
~~~

If the requirement is simply a buffer that can tolerate losing some notifications, a plain List may suffice. If you need **at-least-once delivery, ACK, retries, consumer groups, and pending entries**, Redis **Streams** are usually a better choice than a raw List.

### 4.5. Processing List with `BLMOVE`: Better, Still Not a Full Message Broker

A more advanced pattern uses a command to **atomically** move an element from a waiting List to an in-progress List:

~~~redis
BLMOVE jobs:{factory-a}:ready jobs:{factory-a}:processing LEFT RIGHT 5
~~~

Meaning: when an element is available, Redis pops from the left of `ready` and pushes to the right of `processing` in a single operation. After processing succeeds, the application can remove the job ID from the processing List:

~~~redis
LREM jobs:{factory-a}:processing 1 job-007
~~~

However, this design still leaves much to build yourself: leases, job timeouts, worker ownership, retries, dead-letter handling, duplicate payloads, reclaiming stuck jobs, and side-effect idempotency. `LREM` by value can also delete the wrong entry unless every job ID is guaranteed unique.

In Redis Cluster, both keys in `BLMOVE` must satisfy hash slot rules; the `{factory-a}` hash tag in the example puts them in the same slot, at the risk of concentrating the entire tenant into a hot slot.

### 4.6. Lists as Bounded History

~~~redis
RPUSH device:factory-a:pump-07:recent-events e101 e102 e103
LTRIM device:factory-a:pump-07:recent-events -100 -1
LRANGE device:factory-a:pump-07:recent-events -10 -1
~~~

`LTRIM -100 -1` keeps the **last 100 elements** of the List at execution time; suitable for a recent-history buffer if the business accepts the cap and loss of older items.

When `RPUSH` + `LTRIM` must execute together without interleaving from other clients, consider `MULTI/EXEC` or an appropriate Lua script. **A List is not a durable event log replacing Kafka or a source database** simply because it can store an event sequence.

## 5. Set: Unique Membership and Set Algebra

### 5.1. Maintaining a Unique Set of IDs

~~~redis
SADD devices:factory-a:critical pump-07 pump-11 pump-07
SISMEMBER devices:factory-a:critical pump-07
SCARD devices:factory-a:critical
SREM devices:factory-a:critical pump-11
~~~

A Set contains **no duplicate members within the same key**. `SADD` returns the number of **new members actually added**, not the total argument count. `SISMEMBER` checks whether a member currently belongs to the set.

Avoid doing:

~~~text
SMEMBERS -> download entire Set to Java -> contains(id)
~~~

just to check a single ID. Use `SISMEMBER` directly to avoid transferring the whole set over the network.

### 5.2. Sets Support Intersection, Union, and Difference Reads

~~~redis
SADD devices:factory-a:critical pump-07 pump-11 pump-15
SADD devices:factory-a:site-2 pump-02 pump-07 pump-15

SINTER devices:factory-a:critical devices:factory-a:site-2
SUNION devices:factory-a:critical devices:factory-a:site-2
SDIFF devices:factory-a:critical devices:factory-a:site-2
~~~

- **Intersection (`SINTER`)**: devices that are both critical and at site-2.
- **Union (`SUNION`)**: devices belonging to at least one of the two sets.
- **Difference (`SDIFF`)**: devices that are critical but not at site-2.

Set operations incur costs proportional to Set sizes and the number of members processed. For very large sets, do not assume multi-set `SINTER` is free. When a query pattern only needs the **count**, evaluate whether a suitable counting command or a separately updated read model can be used.

### 5.3. Sets Do Not Guarantee Ordering

~~~redis
SMEMBERS devices:factory-a:critical
~~~

Returned member order **is not a stable business ordering**. Do not treat the first element of `SMEMBERS` as "the most critical device" or "the newest."

If the application needs "critical devices sorted by lastSeen," a Set is only suited for **membership filtering**; you will need an additional Sorted Set or a dedicated query model.

### 5.4. `SSCAN` Instead of Fetching an Entire Large Set

~~~redis
SSCAN devices:factory-a:critical 0 COUNT 100
~~~

`SSCAN` returns a **new cursor** and a batch of members; the application continues until the cursor returns `0`. The `COUNT` parameter is only a **work-size hint**, not a strict limit on members returned per call.

`SCAN`-family commands do not provide a stable snapshot while the set mutates; elements may be returned more than once or be affected by additions/deletions during iteration. If you need an exactly-once report export over an immutable set, you need a snapshot/versioning strategy or another data source.

### 5.5. Set Membership Is Not Global Business Uniqueness

`SADD users:email:registered normalized@example.com` only guarantees a member does not repeat **within that Set**. It does not protect the invariant "each email has only one user document" when there is a separate MongoDB write step with two concurrent requests, or if the Set gets evicted.

For business keys requiring durable uniqueness, use a **unique constraint/index at the authoritative source**; a Redis Set can serve as an accelerating projection, not the sole line of defense.

## 6. Sorted Set: Scores, Ranks, and Time Windows

### 6.1. Each Member Has a Score

A Sorted Set holds **unique members within a key** and a floating-point score for each member. Ordering is primarily by score:

~~~redis
ZADD devices:factory-a:last-seen 1795939200000 pump-07
ZADD devices:factory-a:last-seen 1795939260000 pump-11
ZADD devices:factory-a:last-seen 1795939320000 pump-15

ZREVRANGE devices:factory-a:last-seen 0 1 WITHSCORES
ZSCORE devices:factory-a:last-seen pump-07
ZCARD devices:factory-a:last-seen
~~~

In the example, scores represent **Unix epoch milliseconds** and the numbers are illustrative. `ZREVRANGE 0 1` retrieves the two highest-scoring members first.

If you add the same member again with a new score:

~~~redis
ZADD devices:factory-a:last-seen 1795939500000 pump-07
~~~

the **score is updated** rather than creating two `pump-07` members. This fits "last seen" or live scoreboards.

### 6.2. Scores Do Not Have to Be Timestamps

Other uses:

| Need | Member | Score |
| --- | --- | --- |
| Game score leaderboard | `playerId` | Total score |
| Most recently heartbeating devices | `deviceId` | Heartbeat timestamp |
| Jobs due for processing | `jobId` | `dueAt` |
| Top best-selling products | `productId` | Ranking score / total sales |
| Alert priority | `alertId` | Rule-defined priority score |

Choose the score based on **query ordering**, not just picking a random available number. If true ordering depends on three distinct criteria, a single score may not represent it adequately; design a tie-breaker or use another model.

### 6.3. Fetching by Rank and by Score Range

By descending rank:

~~~redis
ZREVRANGE devices:factory-a:last-seen 0 19 WITHSCORES
~~~

By score/time range, using the appropriate Redis syntax:

~~~redis
ZRANGE devices:factory-a:last-seen 1795939200000 1795939800000 BYSCORE WITHSCORES
~~~

Descending by score and limited to 20 elements, on versions supporting this syntax:

~~~redis
ZRANGE devices:factory-a:last-seen +inf -inf BYSCORE REV LIMIT 0 20 WITHSCORES
~~~

`ZRANGE ... BYSCORE` differs from rank-based `ZRANGE key start stop`. With score ranges, check inclusive/exclusive bounds and version-specific syntax. Newer Redis versions offer unified `ZRANGE` syntax; older commands like `ZRANGEBYSCORE`/`ZREVRANGEBYSCORE` still appear commonly in legacy code.

### 6.4. Score Increments and Removal

~~~redis
ZINCRBY leaderboard:shop-a:orders 5 salesperson-17
ZRANK leaderboard:shop-a:orders salesperson-17
ZREVRANK leaderboard:shop-a:orders salesperson-17
ZREM leaderboard:shop-a:orders salesperson-17
~~~

`ZINCRBY` increments the score in one Redis command. **Not automatically idempotent on retries**: if the prior increment applied but the response was lost, resending may add again.

`ZRANK` ranks ascending by score, `ZREVRANK` ranks descending; rank is **zero-based**. Rank results can shift whenever other members change score or are added/removed.

### 6.5. Traps with Duplicate Scores and Floating-Point Precision

Sorted Set scores use **double-precision** floating-point numbers. Integers can be represented exactly within a finite range (typically up to magnitude \(2^{53}\)); current Unix milliseconds fit within this range, whereas nanoseconds can exceed exact integer precision.

When multiple members share the same score, Redis uses **lexicographical order of the members** as the tie-breaker per ZSet semantics. In reverse order, tie-break order reverses too.

Consequently:

- `ZREVRANGE` does not automatically sort events with identical timestamps by `id ASC` as a MongoDB API might require.
- If the API promises fixed ordering by `(time DESC, id ASC)`, you must design a compatible ordering criterion or store another index.
- Do not use rank offsets like `ZREVRANGE 20000 20019` as a **keyset snapshot**: member ranks can shift on updates.
- Do not pack multiple large numbers into one double score without calculating precision limits and collisions.

Keyset pagination on a Sorted Set with **duplicate scores** requires carefully retaining `(score, member)` and handling both directions; filtering only on `score < lastScore` will skip remaining members that share the same score.

### 6.6. Sorted Set as a Delayed/Scheduled Job Queue?

A ZSet can store `dueAt` as score; workers find due jobs:

~~~redis
ZRANGE jobs:factory-a:due -inf 1795939800000 BYSCORE LIMIT 0 20
~~~

However, `ZRANGE` only **reads**, it does not claim jobs. Two workers can read the same job and process it twice. Safe claiming requires a command or script that atomically checks due time and removes/moves the member, plus leases, idempotency, and retries. Pop commands like `ZPOPMIN` are atomic, yet if a worker pops and then crashes, jobs can still be lost.

If the problem is reliable message delivery, evaluate **Redis Streams or a message broker** instead of turning a standalone ZSet into a complex ACK system.

## 7. Operation Complexity and Big Keys

| Operation | Reference Complexity | What Gets Expensive in Practice |
| --- | --- | --- |
| String `GET`/`SET` | Typically O(1) by key count; payload handling depends on length | Large values cause network/serialization/memory costs |
| String `INCRBY` | O(1) | Hot keys with very high update frequency |
| Hash `HGET`/`HSET` single field | Average O(1) | Hashes with too many fields, large value sizes |
| Hash `HGETALL` | O(N) by field count | Loading an entire huge Hash |
| List `LPUSH`/`RPUSH`/`LPOP`/`RPOP` | Typically O(1) per element | Commands handling many elements; very long lists |
| List `LRANGE` | O(S+M) for start offset and returned count | Reading/copying large portions of a List |
| List `LINDEX` | O(N) depending on distance from head/tail | Deep random access |
| Set `SADD`/`SISMEMBER`/`SREM` | Average O(1) per member | Many members, hash rehashing, and memory |
| Set `SMEMBERS` | O(N) | Full-set responses causing load spikes |
| Set `SINTER` | Depends on member/Set sizes | Many large sets and large outputs |
| ZSet `ZADD`, `ZREM` | Typically O(log N) per member | Continuous score updates and big ZSets |
| ZSet `ZRANGE` | Typically O(log N + M) for a range | Returning many members or very deep ranks |

`N` is the size of the corresponding structure, `M` is the number of returned/processed elements, and `S` is the cost to reach the start offset in certain List operations. These notations are a **mental model**, not a substitute for command docs of your deployed Redis version or load benchmarks.

### 7.1. One Big Key Is More Dangerous Than It Looks

A Hash with 10 million fields, a Set with 5 million members, or an unbounded List can make a single `HGETALL`, `SMEMBERS`, or `LRANGE 0 -1` extremely heavy. Even if other individual operations are O(1), a **hot key** can also concentrate load onto a single Redis shard.

Monitor sizes and costs:

~~~redis
TYPE devices:factory-a:critical
SCARD devices:factory-a:critical
MEMORY USAGE devices:factory-a:critical
SLOWLOG GET 10
~~~

`MEMORY USAGE` is a diagnostic tool; it should not be called on every API request. `SLOWLOG` measures command execution time inside Redis per its mechanics, **not including total network overhead to the client**.

### 7.2. `SCAN` Is Not a Query Engine

~~~redis
SCAN 0 MATCH device:factory-a:* COUNT 100
~~~

`SCAN` suits controlled operational/batch tasks, not serving as an index for "all ACTIVE devices." It does not guarantee a snapshot when keys mutate; it can return duplicates, and `COUNT` is not a hard limit. Avoid `KEYS device:*` on Redis instances with large datasets because it can degrade latency for the entire server.

## 8. Choosing Multiple Structures for One Use Case

### 8.1. One Entity Can Have Multiple Access Paths

Consider device `pump-07`:

| Need | Suggested Structure | Illustrative Key |
| --- | --- | --- |
| Read/edit configuration by ID | **Hash** | `device:factory-a:pump-07` |
| Count heartbeats in a session | **String** or Hash field | `heartbeat:factory-a:pump-07:count` |
| Pending commands to process | **List** | `jobs:factory-a` |
| Devices in critical group | **Set** | `devices:factory-a:critical` |
| Devices by most recent heartbeat | **Sorted Set** | `devices:factory-a:last-seen` |

These are **not five independent copies with equal responsibility**. The Hash may be a profile cache, the Sorted Set a secondary index, the Set membership, the List a short queue, and the counter telemetry. You must decide which is the **authoritative source** and which can be rebuilt.

### 8.2. Secondary Indexes Must Be Maintained When Data Changes

For example, a device changes `status` from `ACTIVE` to `MAINTENANCE`:

~~~redis
HSET device:factory-a:pump-07 status MAINTENANCE
SREM devices:factory-a:status:ACTIVE pump-07
SADD devices:factory-a:status:MAINTENANCE pump-07
~~~

If the three commands run separately and the process stops after `HSET`, the Hash and the Sets can **drift out of sync**. Set queries return stale membership even though the Hash is updated.

If all keys reside on the **same Redis instance/slot**, an appropriate Lua script or transaction can execute the multi-key update without other commands interleaving:

~~~redis
MULTI
HSET device:{factory-a}:pump-07 status MAINTENANCE
SREM devices:{factory-a}:status:ACTIVE pump-07
SADD devices:{factory-a}:status:MAINTENANCE pump-07
EXEC
~~~

The keys in the example use the `{factory-a}` hash tag to share a slot in Redis Cluster. This is **not** a multi-database or multi-slot transaction. `MULTI/EXEC` **does not provide full rollback for runtime errors of Redis commands**, so key types/schemas, results, and repairability must be verified.

Specifically, `MULTI` over those three commands **does not automatically verify the old status**. If two concurrent requests update the same device, both transactions can execute sequentially and leave the index sets inconsistent with the Hash. To perform a conditional update by status/version, use `WATCH` with controlled retries or a Lua CAS script.

### 8.3. Lua Script for Conditional Status and Secondary Index Update

A script using **a version** to reject requests acting on stale snapshots, then updating the Hash and Sets accordingly:

~~~lua
-- KEYS[1]: Device Hash.
-- KEYS[2]: Membership Set for old status.
-- KEYS[3]: Membership Set for new status.
-- ARGV[1]: expectedVersion (integer string).
-- ARGV[2]: expectedStatus.
-- ARGV[3]: nextStatus.
-- ARGV[4]: deviceId.

local version = redis.call('HGET', KEYS[1], 'version')
local status = redis.call('HGET', KEYS[1], 'status')

if version == false or status == false then
    return -1  -- Missing source data.
end

if version ~= ARGV[1] or status ~= ARGV[2] then
    return 0   -- Version or status already changed.
end

-- Requires valid schema before running script.
local nextVersion = redis.call('HINCRBY', KEYS[1], 'version', 1)
redis.call('HSET', KEYS[1], 'status', ARGV[3])
redis.call('SREM', KEYS[2], ARGV[4])
redis.call('SADD', KEYS[3], ARGV[4])
return nextVersion
~~~

Run with **all three keys in the same slot** and pass expected version/status to prevent writes based on stale snapshots. This is an **illustrative pattern**, not sufficient on its own for a complete system:

- Redis scripts run sequentially per server mechanics, but **lack full rollback** if an inner command hits a runtime error. You must ensure valid key types, integer versions, and inputs before mutating.
- If old and new status match, specify whether the version should increment.
- Never let clients blindly retry when a response is lost. A version-conditioned script may return conflict on retry; you must reconcile whether the original operation succeeded.
- In Redis Cluster, keys must share a hash slot; a hash tag grouping too many keys of one tenant can cause a **hot slot**.
- The script only provides guarantees within the Redis being called, not automatic synchronization with MongoDB/Cassandra/Neo4j.

When Redis is only a secondary read model, a simpler architecture is to **write to the source first**, then synchronize Hashes/Sets/ZSets via versioned events and reconciliation, accepting documented lag.

### 8.4. Which Type to Use for a Given Operation?

~~~mermaid
flowchart TD
    Need[What operation is needed?] --> T{Single value or counter?}
    T -->|Yes| Str[String: GET, SET, INCRBY]
    T -->|No| F{Individual fields of an object?}
    F -->|Yes| Hash[Hash: HGET, HSET, HINCRBY]
    F -->|No| Q{Push/pop at ends?}
    Q -->|Yes| List[List: LPUSH, RPOP, BLPOP]
    Q -->|No| M{Unique membership?}
    M -->|Yes, no order needed| Set[Set: SISMEMBER, SINTER]
    M -->|Yes, score ordering needed| Z[Sorted Set: ZADD, ZRANGE]
    M -->|No| Other[Consider Search, Stream, or another store]
~~~

## 9. Java Lettuce: Using the Right Commands for the Right Types

### 9.1. Connections and Codecs

Example using **Lettuce** with standalone Redis or a managed Redis endpoint, synchronous command API:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScoredValue;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Instant;
import java.util.List;
import java.util.Map;

public final class RedisTypeDemo {
    public static void main(String[] args) {
        String redisUri = System.getenv("REDIS_URI");
        if (redisUri == null || redisUri.isBlank()) {
            throw new IllegalStateException("REDIS_URI is required");
        }
        RedisClient client = RedisClient.create(redisUri);
        try (StatefulRedisConnection<String, String> conn =
                client.connect()) {
            RedisCommands<String, String> redis = conn.sync();

            // String: atomic counter.
            long count = redis.incrby(
                    "heartbeat:factory-a:pump-07:count", 1);

            // Hash: update individual fields inside an object.
            String deviceKey = "device:factory-a:pump-07";
            redis.hset(deviceKey, Map.of(
                    "siteId", "site-2",
                    "status", "ACTIVE",
                    "version", "7"));
            String status = redis.hget(deviceKey, "status");

            // List: enqueue job in queue order.
            redis.rpush("jobs:factory-a", "job-001");

            // Set: unique membership.
            redis.sadd("devices:factory-a:critical", "pump-07");
            boolean critical = redis.sismember(
                    "devices:factory-a:critical", "pump-07");

            // Sorted Set: heartbeat timestamp as epoch ms.
            double score = Instant.now().toEpochMilli();
            redis.zadd("devices:factory-a:last-seen",
                    score, "pump-07");
            List<ScoredValue<String>> newest =
                    redis.zrevrangeWithScores(
                        "devices:factory-a:last-seen", 0, 19);

            System.out.println(
                    "count=" + count
                    + ", status=" + status
                    + ", critical=" + critical
                    + ", newest=" + newest.size());
        } finally {
            client.shutdown();
        }
    }
}
~~~

This example uses Lettuce with a **String codec**. It assumes Redis is running, the account has permission to call these commands, and the keys hold the expected types; if a key already exists with a different type, commands may return `WRONGTYPE`.

**Never create a new `RedisClient` per HTTP request.** In real applications, manage the Redis client/connection via dependency injection lifecycle, configure pooling when actually needed, and set timeouts and TLS/ACL according to topology. Blocking commands such as `BLPOP` require dedicated connections so they do not hold up shared connections needed by low-latency operations.

### 9.2. Purpose-Built Interfaces Instead of One Giant "RedisDAO"

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.Set;

record DeviceId(String value) {}
record DeviceStatus(String value) {}

interface DeviceRuntimeCache {
    Optional<DeviceStatus> getStatus(
            String tenantId, DeviceId id);
    void putStatus(
            String tenantId, DeviceId id,
            DeviceStatus status, long ttlSeconds);
}

interface DeviceMembershipIndex {
    boolean isCritical(String tenantId, DeviceId id);
    void addCritical(String tenantId, DeviceId id);
    void removeCritical(String tenantId, DeviceId id);
}

interface DeviceActivityIndex {
    void recordHeartbeat(
            String tenantId, DeviceId id,
            Instant observedAt);
    List<DeviceId> latest(String tenantId, int limit);
}
~~~

These interfaces describe **business access paths**. Adapters may use String for status caching, Set for membership, and Sorted Set for latest activity. Application services do not need to know Redis command names inside use cases.

Do not let APIs accept an arbitrary raw Redis key from users. Adapters must construct namespaces from authenticated tenants and validated IDs to avoid key collisions, cross-tenant data access, or out-of-scope operations.

### 9.3. Redis Clients Return Different Results by Command

| Command | How to interpret the result |
| --- | --- |
| `GET` | String value or null/nil when key is absent |
| `HGET` | Field value or nil; does not distinguish absent key from absent field |
| `SADD` | Number of newly added members |
| `SISMEMBER` | Whether the member belongs to the Set |
| `ZADD` | Typically returns newly added member count; score updates do not increment new-member count |
| `ZRANGE` | Ordered list of members within range |
| `BLPOP` | Key/value pair when popped, or timeout of the blocking command |
| `EXEC` with `WATCH` | Transaction may be aborted because a watched key changed |

Do not map every `0`, `false`, or `nil` result to "Redis unavailable." They can be **valid operation outcomes**. Conversely, timeout/connection exceptions must not be silently turned into cache misses without an explicit fallback policy.

## 10. Spring Data Redis: Mapping Five Structures to Java APIs

If the application uses Spring, `StringRedisTemplate` provides the corresponding operations:

~~~java
import java.time.Duration;
import java.util.Set;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisOperationsAdapter {
    private final StringRedisTemplate redis;

    RedisOperationsAdapter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void cacheStatus(String key, String status) {
        redis.opsForValue().set(key, status, Duration.ofMinutes(5));
    }

    void patchHashStatus(String key, String status) {
        redis.opsForHash().put(key, "status", status);
    }

    void enqueueJob(String queueKey, String jobId) {
        redis.opsForList().rightPush(queueKey, jobId);
    }

    void addTagMember(String setKey, String deviceId) {
        redis.opsForSet().add(setKey, deviceId);
    }

    void updateLastSeen(
            String sortedSetKey,
            String deviceId,
            long epochMillis) {
        redis.opsForZSet().add(
                sortedSetKey, deviceId, (double) epochMillis);
    }

    boolean isTagged(String setKey, String deviceId) {
        Boolean present = redis.opsForSet()
                .isMember(setKey, deviceId);
        return Boolean.TRUE.equals(present);
    }
}
~~~

`StringRedisTemplate` uses String serializers for keys/values; with a generic `RedisTemplate<K,V>`, **the serializer is part of the schema**. If one client writes JSON strings to a key while another expects Java object serialization, errors or unreadable data can occur.

Some Spring Data Redis operations can return `null` inside pipelines/transactions; never assume `null` has the same meaning as a missing key. Always verify the API and execution mode.

### 10.1. Do Not Mix Redis String and Redis Hash on the Same Key

~~~text
opsForValue().set("device:factory-a:pump-07", json)
opsForHash().put("device:factory-a:pump-07", "status", "ACTIVE")
~~~

This is a **type conflict**: the key is a String and then used as a Hash. Design consistent key namespaces and designate one schema owner per prefix.

### 10.2. Transaction Callbacks and Pipelines Do Not Mean the Same Thing

**Pipelining** batches multiple commands to reduce round-trips; it **does not create atomicity** for a group of commands. `MULTI/EXEC` lets Redis execute queued commands within a transaction per its semantics, yet **does not roll back the entire group when one command raises a runtime error**.

Spring Data provides distinct transaction/pipeline APIs. Check connection binding and result mapping rather than treating `executePipelined` as a "transaction."

## 11. TTL, Eviction, Persistence, and Replication

### 11.1. TTL Applies to Key Lifecycles

~~~redis
EXPIRE cache:shop-a:o-117 300
TTL cache:shop-a:o-117
PTTL cache:shop-a:o-117
PERSIST cache:shop-a:o-117
~~~

- `EXPIRE` attaches a time-to-live to a **key**.
- `TTL` measures remaining seconds; `PTTL` measures milliseconds.
- `TTL = -2` means the key does not exist at observation time.
- `TTL = -1` means the key exists without expiration.
- `PERSIST` removes the expiration, allowing the key to remain until deleted/evicted or otherwise handled.

**TTL is not millisecond-exact physical deletion.** When security tokens expire, the application must verify business expiration timestamps rather than relying solely on key cleanup workers.

### 11.2. Eviction Differs from Expiration

Redis can **evict keys under memory pressure** if `maxmemory` and the eviction policy permit. Once evicted, `GET` can return nil even if the prior TTL had not elapsed.

If Redis is a cache, eviction is an expected event. If Redis is the sole source for a critical business capability, you must review memory/persistence policies and avoid eviction configurations that cause unacceptable data loss.

Never conclude **cache miss = entity not found**. MongoDB or another authoritative store may still hold the data.

### 11.3. AOF, RDB, and Replication Have Different Scopes

| Mechanism | Serves | Does Not Automatically Guarantee |
| --- | --- | --- |
| **RDB snapshots** | Restoring state as of snapshot times | Every write after the snapshot survives a crash |
| **AOF** | Logging operations per persistence policy | Every replica is synced or writes are never lost |
| **Replication** | Keeping copies for reads/failover | Primary ACK means every replica has caught up |
| **`WAIT`** | Waiting for a number of replicas to acknowledge replication progress of prior commands on the connection | Durable fsync on every node or unconditionally safe failover |
| **Off-cluster backup** | Disaster recovery per RPO/RTO | Instantaneous recovery with zero lost records |

Example:

~~~redis
SET cache:shop-a:o-117 "PAID"
WAIT 1 1000
~~~

`WAIT 1 1000` waits for one replica to report processing up to the relevant replication offset, for at most around 1000 ms. The returned count may be less than one replica on timeout. It **does not turn Redis into a strongly consistent consensus transaction engine** and does not ensure other projections (MongoDB/Cassandra/Neo4j) have updated.

## 12. Redis Cluster, Key Namespaces, and Access Control

### 12.1. Intentional Key Design

A convention:

~~~text
<domain>:<tenant>:<entity-id>:<purpose>

device:factory-a:pump-07:profile
heartbeat:factory-a:pump-07:count
devices:factory-a:critical
devices:factory-a:last-seen
jobs:factory-a:ready
~~~

Things to decide:

- Delimiters and escaping for user-supplied IDs (never let IDs cause key collisions).
- Tenant identity drawn from security context, never trusting unverified user-supplied claims.
- Prefixes that separate **type** and **purpose**, preventing the same key from being used as both Hash and String.
- Whether a schema version is needed in keys during migration.
- TTL and owner for each prefix.
- Key size, cardinality bounds, and Redis ACL permissions.

### 12.2. Hash Tags in Redis Cluster

A group of keys:

~~~text
device:{factory-a}:pump-07:profile
devices:{factory-a}:critical
devices:{factory-a}:last-seen
~~~

hashes by the `{factory-a}` substring in Redis Cluster, allowing them to land in the same slot for certain multi-key/Lua operations. However, placing every key of a large tenant in one slot can create a bottleneck.

Never treat a hash tag as an **authorization boundary**. Redis Cluster still requires TLS, ACLs, role isolation, application-level tenant scoping, and proper operations.

For heavy workloads, you may need to shard by buckets or more granular hash tags to distribute load; in exchange, atomic cross-bucket operations become non-trivial. This is the **trade-off between locality and scalability**.

### 12.3. Do Not Use One Hot Key as a Global Serialization Point

An `all-devices` Set with millions of members updated from all regions is a **hot key**. A global leaderboard Sorted Set can also become a bottleneck.

Measure:

- Command frequency per key group.
- p95/p99 latency and timeout rates.
- Memory usage and big-key distribution.
- Load per Redis shard/slot.
- Cost of scans/ranges and returned member counts.
- Replication lag and projection update delay.

Only then decide whether to shard the index, split by tenant/time bucket, or move the workload to a more suitable data store.

## 13. Java Error Handling, Retries, and Consistency

### 13.1. Distinguishing Normal Results from Errors

| Situation | Semantics |
| --- | --- |
| `GET` nil | Key absent at read target; a cache miss for caches |
| `HGET` nil | Hash field absent or key absent |
| `SADD` returns 0 | Member already exists, not a server error |
| `SISMEMBER` returns 0 | Member is not in the Set |
| `ZADD` returns 0 | No new member added; score may still have been updated |
| `BLPOP` command timeout | No element popped during wait window |
| `WRONGTYPE` | Incorrect schema/key usage or key overwritten with wrong type |
| Redis connection timeout | Unclear whether read/write succeeded, depending on phase |
| `INCRBY` timeout after sending | Write outcome unknown; do not blindly retry |

Note: `0` from `ZADD` does not prove the score did not change; `ZADD` has `CH`, `NX`, `XX`, `GT`, and `LT` options that alter update behavior and returned counts. Read the exact semantics of the command invoked.

### 13.2. A Write Timeout Does Not Prove the Command Did Not Execute

~~~mermaid
sequenceDiagram
    participant Java as Java service
    participant Redis as Redis
    Java->>Redis: INCRBY counter 1
    Redis->>Redis: Counter incremented
    Redis--xJava: Response lost
    Note over Java: Timeout, outcome unknown
    Java->>Redis: Retry INCRBY 1
    Redis->>Redis: Counter may increment again
~~~

If the business requires **each operation to count only once**, design operation IDs/idempotency at the source or an atomic script/transaction checking whether the operation has already been processed. Dedup key TTLs must span the retry window and history requirements. Atomic `INCRBY` **does not solve this automatically**.

### 13.3. Data Across Multiple Structures Can Drift

An API listing critical devices might:

1. Fetch IDs from the `devices:factory-a:critical` Set.
2. For each ID, read the `device:...` Hash.
3. Return devices that still exist, belong to the tenant, and have the right status.

If a Hash expires/is evicted while the Set has not been cleaned up, the ID becomes a **dangling reference**. If the Set has not yet received an update, results omit new IDs. The application needs policies for:

- Bounded batch reads to avoid excessive N+1 round-trips.
- Validating returned data and never letting stale IDs bypass authorization.
- Controlled secondary index repair or reconciliation events.
- Appropriate TTLs/invalidation if this is a cache/projection.
- Reading from the authoritative source for security, payment, or provisioning decisions.

When the source emits `DeviceDeleted(version=12)` while an older `DeviceUpdated(version=11)` arrives late, a consumer without version checks can **re-insert the deleted ID into the Set/ZSet**. The read model may need a minimal **logical tombstone** storing entity ID, generation, and deletion version, applying updates conditionally only if newer. Do not purge this marker before the replay window closes; meanwhile respect retention and privacy rules because Redis cache is not an indefinite audit log.

### 13.4. Adapters Should Surface Structured Errors

Application classification example:

~~~java
sealed interface CacheLookup<T>
        permits CacheHit, CacheMiss, CacheUnavailable {}

record CacheHit<T>(T value) implements CacheLookup<T> {}
record CacheMiss<T>() implements CacheLookup<T> {}
record CacheUnavailable<T>(String reason)
        implements CacheLookup<T> {}
~~~

`CacheMiss` means **absent in cache**, not entity not found. `CacheUnavailable` lets the service fall back to MongoDB when Redis is only a cache; if Redis is the sole source for a claim/queue, the service may need to fail closed.

In the adapter, never do this:

~~~java
// Anti-pattern: disguising an exception as a cache miss.
try {
    return java.util.Optional.ofNullable(redis.get(key));
} catch (Exception ignored) {
    return java.util.Optional.empty();
}
~~~

Timeouts and mapping errors need metrics/logs and contract-driven handling rather than being hidden behind empty results.

## 14. Testing the Five Data Types

### 14.1. Minimum Test Matrix

| Situation | Operation | Expected Result |
| --- | --- | --- |
| Counter at 100, two clients both +1 | `INCRBY` | Final result 102 |
| Resending **the same operation** +1 twice | `INCRBY` without dedup | Can increment twice; verify risk and design dedup |
| New JSON cache `SET` without TTL option | `SET` | Old TTL may be erased |
| Hash with 3 fields, update status only | `HSET` | Other fields are not overwritten |
| Hash missing a field | `HGET` | Nil, without concluding the entire entity is missing |
| `HINCRBY` on a field holding text | `HINCRBY` | Type/value error, not auto-reset |
| List with `LPUSH` + `RPOP` | FIFO List | Older element popped first |
| Worker crash after `LPOP` | List queue | Job can be lost; requires ACK/recovery policy |
| Set adding duplicate member | `SADD` | No duplicate element created |
| Set intersection of two groups | `SINTER` | Exact members belonging to both sets |
| `SMEMBERS` on a very large set | Set | Identify unbounded response risk |
| ZSet updating score of same member | `ZADD` | New score, no duplicate member |
| ZSet two members with same timestamp | `ZREVRANGE` | Tie order follows member lexicographically, not custom assumptions |
| Key type changed improperly | `GET` on a Hash | `WRONGTYPE` error |
| Hash and Set updated separately then mid-flight failure | Multi-structure | Index may drift; reconcilable |
| Redis cache expires | `GET` nil | Fall back to source when needed |
| Redis Cluster multi-key across slots | Multi-key Lua/MULTI | Must verify slots, do not bypass error |
| Redis timeout after write | Increment/update | No blind retries |
| MongoDB source changes status, Redis projection lags | Read model | Do not use stale cache to decide invariants |

### 14.2. Integration Tests Instead of Only Mocks

A mock can return `1` for `SADD`, yet it cannot prove how real Redis handles duplicate members, TTL, `WRONGTYPE`, List ordering, or Sorted Set tie-breakers.

For integration tests:

1. Use an isolated test Redis instance or Testcontainers and a **dedicated key prefix per test**.
2. Seed deterministic data and execute real commands via Lettuce or Spring Data Redis.
3. Verify results and structures after operations.
4. Test TTL with appropriate deadlines/buffers rather than relying on tiny `sleep` calls.
5. Use multiple connections/threads to test `INCRBY` atomicity.
6. Simulate controlled worker crashes/timeouts to verify recovery flows.
7. If using Redis Cluster, include **same-slot** and cross-slot tests.
8. Test consumers receiving duplicate/out-of-order events when Redis is a projection.

Never run `FLUSHALL`/`FLUSHDB` in shared or production tests. Clean up only the keys created within the test namespace.

### 14.3. JUnit Example Testing Structure Behavior

This is a **contract test** meant to be implemented with a real test Redis fixture:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Set;
import org.junit.jupiter.api.Test;

interface RedisStructureFixture {
    long addToSet(String key, String member);
    boolean contains(String key, String member);
    long increment(String key);
    void clearOwnKeys();
}

abstract class RedisStructureContractTest {
    protected abstract RedisStructureFixture fixture();

    @Test
    void setDoesNotDuplicateMembers() {
        var f = fixture();
        String key = "test:redis-structure:critical";
        try {
            assertEquals(1L, f.addToSet(key, "pump-07"));
            assertEquals(0L, f.addToSet(key, "pump-07"));
            assertTrue(f.contains(key, "pump-07"));
        } finally {
            f.clearOwnKeys();
        }
    }

    @Test
    void incrementHasExpectedSequentialResult() {
        var f = fixture();
        String key = "test:redis-structure:counter";
        try {
            assertEquals(1L, f.increment(key));
            assertEquals(2L, f.increment(key));
        } finally {
            f.clearOwnKeys();
        }
    }
}
~~~

This is an **abstract contract test**: a subclass must supply a real Redis fixture and fresh keys per run. It checks simple semantics and does not prove concurrency or timeout handling. For multi-worker tests, use a barrier so clients increment counters concurrently and assert the final result equals the number of **distinct** operations.

## 15. Case Exercise: Device Monitoring System

A Java team needs to build a service monitoring 100,000 devices across multiple factories. MongoDB is the source of device profiles, while Redis serves near-real-time read paths. Each heartbeat contains `tenantId`, `deviceId`, `observedAt`, `siteId`, and `temperature`.

Requirements:

1. Store the latest readings of a device and update only `temperature` without rewriting the entire profile.
2. Count heartbeats received per device over 15 minutes.
3. Maintain at most 100 recent events in a buffer for a debug UI.
4. Quickly find devices in a factory's `critical` group, with no duplicate IDs.
5. Display the 20 devices with the most recent heartbeats.
6. Accept a list of jobs to process in FIFO order; no job may be lost simply because a worker crashed.
7. Whenever `status` transitions, update secondary indexes for the status lists.
8. A Redis replica or cache lags; safety-critical control commands must not use revoked permissions.

### 15.1. Proposed Solution

| Requirement | Choice | Explanation |
| --- | --- | --- |
| (1) Update one field | **Hash** | `HSET`/`HMGET`, typed schema in Java |
| (2) Counter | **String + INCRBY** or Hash field `HINCRBY` | Atomic increment; define TTL/window and dedup |
| (3) Ordered buffer | **List + RPUSH/LTRIM** | Capped at 100 elements, not used as a durable log |
| (4) Deduplicated group | **Set** | `SADD`/`SISMEMBER`; tenant-scoped key |
| (5) By timestamp | **Sorted Set** | `ZADD score=epochMillis`, top N descending |
| (6) Jobs with ACK/recovery | **Evaluate Redis Streams**, not raw `LPOP` | Lists lack built-in pending/ACK/consumer groups |
| (7) Status + index | **CAS/script or versioned projection** | Prevents Hash/Set drift under concurrent writes |
| (8) Critical permissions | **Sufficiently fresh auth path** | Lagging Redis cache must not allow revoked permissions |

**Note on requirement (2):** if you want to count strictly over a 15-minute window, a permanent counter is insufficient. You can create time-bucketed keys with TTL or an appropriate window/aggregation, while clarifying "rolling last 15 minutes" versus "15-minute bucket"—the two requirements are not identical.

### 15.2. Suggested Keys

~~~text
device:<tenant>:<deviceId>:last-reading       -> Hash
heartbeat:<tenant>:<deviceId>:bucket:<time>   -> String
device:<tenant>:<deviceId>:recent-events      -> List
devices:<tenant>:critical                     -> Set
devices:<tenant>:last-seen                    -> Sorted Set
jobs:<tenant>:stream                          -> Stream, if ACK/recovery is required
~~~

Keys may need further splitting by tenant/bucket to avoid hot keys, and must have explicit TTL/retention rules. Never reuse the same key for different value types.

### 15.3. Self-Check Questions

1. Why is `GET` of whole JSON followed by `SET` more prone to lost updates than `HSET` per field?
2. How do two `INCRBY` calls for distinct operations differ from two retries of **one** operation?
3. Why is `SMEMBERS` not the right way to check whether an ID belongs to a set?
4. Why can `SADD` not return "the 20 newest devices" even though the Set holds all device IDs?
5. What happens to ZSet ordering when two devices share the same score?
6. Why is `LPOP` insufficient for a queue requiring processing confirmation?
7. Why can running `HSET`, `SREM`, and `SADD` separately produce drifted data?
8. When Redis is a cache, does `GET nil` prove the profile was deleted from MongoDB?
9. Can all keys of a factory be placed in `{factory-a}` to use multi-key Lua? What is the trade-off?
10. Why does `WAIT` not mean data is durably saved on every replica?

### 15.4. Suggested Answers

- **Question 1:** updating whole JSON from a stale snapshot can overwrite fields someone else just changed; `HSET` updates only the target field.
- **Question 2:** two independent operations should increment twice; retrying one operation after a timeout can double-count without dedup.
- **Question 3:** `SISMEMBER` checks directly without transferring the whole Set to the application.
- **Question 4:** Sets are unordered; Sorted Sets store scores for ranking.
- **Question 5:** tie order depends on member lexicographical order per Redis semantics, not automatically ascending ID across all modes.
- **Question 6:** a popped job is removed from the List before the worker finishes; a worker crash can lose the job.
- **Question 7:** failures between commands or concurrency leave the Hash and index Sets out of sync; atomic CAS or projection/reconciliation is needed.
- **Question 8:** no; the key may not be warmed yet, or may be missing due to TTL/eviction or replica lag.
- **Question 9:** it places them in one slot, but concentrates load from large tenants and limits horizontal scaling; measure hot-slot/scalability impact.
- **Question 10:** `WAIT` deals with acknowledging replication progress, not proving fsync/backups or that all reads hit a caught-up replica.

## 16. Redis Storage Design Checklist

1. **Start from the operation pattern**, not from "store JSON for convenience."
2. **String** when reading/writing full values, caching payloads, or incrementing counters via `INCRBY`.
3. **Hash** when updating fields independently, reading specific fields, or using `HINCRBY`.
4. **List** when pushing/popping at ends and ordering suits the flow; do not assume durable ACK.
5. **Set** when unique membership and set operations are needed without ordering.
6. **Sorted Set** when scores/ranks/time ranges are needed; check tie-breaking and precision.
7. **Give keys stable namespaces and types**, with clear tenant scope, TTL, and schema owner.
8. **Do not run `KEYS`/`SMEMBERS`/`HGETALL` indiscriminately** on very large structures.
9. **Distinguish valid nil/0 results from driver errors**, never turning timeouts into not-found.
10. **Use atomic commands** when possible; if multiple keys share an invariant, consider properly scoped Lua/CAS/MULTI.
11. **Watch Redis Cluster hash slots** and hot-key/hot-slot effects when grouping keys.
12. **Set TTL, eviction, and persistence according to role**—whether Redis is a cache or source of truth.
13. **Do not blindly retry increment/pop commands** after timeouts with unknown outcomes.
14. **Synchronize secondary indexes with versioning/reconciliation** when source data changes.
15. **Separate access permissions from stale caches** for security-critical operations.
16. **Measure memory, latency, replication lag, errors, and member counts** before scaling.
17. **Test against real Redis** for duplicates, concurrency, expiration, queue crashes, and ZSet tie ordering.

## Conclusion

Redis provides multiple data types not for arbitrary selection, but to **push the needed operations to the server via the right commands**. **String** fits single values and atomic counters; **Hash** supports per-field updates; **List** preserves order at both ends; **Set** optimizes unique membership; and **Sorted Set** adds scores for ranking and time-range queries. In Java, bind each structure behind a **query/command port**, define keys and TTLs, understand each command's results, and control concurrency and retries. When requirements exceed the five structures—such as multi-field search, ACKed queues, cross-store transactions, or strict business invariants—choose Redis Streams/Search or another appropriate data store instead of stringing together unguaranteed commands and implicitly treating them as a transaction.
