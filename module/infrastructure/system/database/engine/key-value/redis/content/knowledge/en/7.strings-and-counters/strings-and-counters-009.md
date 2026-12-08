# Size Limits, Copying Costs, and Choosing Data Structures

## 1. Why Can a Small Number of Redis Keys Still Be Expensive?

Redis is a key–value database that typically keeps its working dataset in RAM. Even though Redis offers String, Hash, List, Set, Sorted Set, and Streams, many applications start with the simplest option: serializing an entire object into JSON and storing it in a single **String**. This works nicely when payloads are small and read as a whole; however, as objects grow or only a small part changes, costs escalate quickly.

For example, a shopping-cart service stores the whole cart as a JSON String:

~~~redis
SET cart:user:42 "{\"items\":[{\"sku\":\"A\",\"quantity\":1},{\"sku\":\"B\",\"quantity\":2}]}" EX 1800
~~~

To increment the quantity of product A, the app must read the entire JSON, deserialize it, update one field, serialize it back, and overwrite the entire string. With multiple concurrent Java instances, `GET` followed by `SET` also risks **lost updates**. As the cart grows, unchanged bytes are repeatedly transmitted over the network and reprocessed.

For the same business requirement, you can use a Hash:

~~~redis
HSET cart:user:42:items A 1 B 2
HINCRBY cart:user:42:items A 1
HGET cart:user:42:items A
~~~

`HINCRBY` expresses a single-field update directly inside Redis. The app no longer reads and resends the entire cart, and that single-command increment executes atomically on the Redis server.

This is the focus of this lesson in the **Strings and Counters** chapter: understanding **size limits**, **copying/transfer/rewrite costs**, and **choosing storage structures around actual business operations**. The same Redis can serve as cache, database, counter, or event buffer, yet key design dictates performance and operability.

After this lesson, learners should be able to:

1. Distinguish the size of **one String value** from the total RAM consumed by Redis.
2. Recognize the impact of large Strings on client connections, CPU, memory, snapshots, AOF, and replication.
3. Choose among String, Hash, List, Set, Sorted Set, and Streams based on actual access patterns.
4. Use inspection commands for size, type, and memory to diagnose big keys.
5. Design counters and partitioned data cleanly, avoiding full-object read–modify–write cycles.

## 2. Redis Strings Are Byte Sequences, Not Just Text

A Redis String is a **binary-safe** byte sequence. It can hold:

- UTF-8 text, identifiers, tokens, or short messages.
- Integers or numeric representations operated on by counter commands.
- JSON, CSV, Protobuf, MessagePack, or raw binary payloads.
- Compressed content, bitmaps, or application-defined serialized data.

Example:

~~~redis
SET lab:string:text "hello"
SET lab:string:number "120"
SET lab:string:json "{\"name\":\"An\",\"active\":true}"

TYPE lab:string:text
# string

TYPE lab:string:number
# string

TYPE lab:string:json
# string
~~~

Seeing `string` does not mean Redis understands JSON schemas or treats numbers as floats everywhere. The application owns encoding and interpretation.

### Size Limit of a Single String

Under standard Redis defaults, a single String value has a maximum size of about **512 MiB (536,870,912 bytes)**. This is the limit **for one String value**, not the total dataset limit of a Redis instance. When using a custom build or managed Redis service with different settings/limits, verify its documentation and live configuration.

Never treat the maximum ceiling as a design target. Even a few MiB can act as a **big key** if accessed on a hot path, transferred thousands of times per second, or repeatedly serialized/deserialized. Conversely, millions of tiny keys can also consume substantial RAM due to metadata, allocator overhead, and object counts.

| Scope | What to Account For | Common Mistake |
|---|---|---|
| One String value | Payload byte count, whole-value read/write cost | Assuming anything under 512 MiB is automatically safe |
| One Redis key | Key name, type, metadata, value, and optional expiry | Looking only at payload size |
| One large collection | Field/member/entry count, element sizes, internal structure | Treating a Hash/Set with 1M entries as "just one key" |
| Whole instance | Data, overhead, client buffers, fragmentation, replication/persistence | Summing `STRLEN` and assuming that equals actual RAM |
| Multi-node system | Per-shard, per-replica, and per-key load distribution | Checking cluster-wide RAM while ignoring one hot shard |

**A String is not automatically cheaper than a Hash just because "String" sounds simpler**, nor should every multi-attribute object automatically become a Hash. Evaluate operations and mutation patterns.

## 3. STRLEN Measures Bytes; MEMORY USAGE Estimates RAM

Redis exposes distinct views of size:

~~~redis
STRLEN lab:string:text
MEMORY USAGE lab:string:text
TYPE lab:string:text
OBJECT ENCODING lab:string:text
~~~

- `STRLEN` returns the **String value length in bytes**, typically in O(1) time. It excludes the key name's bytes, Redis metadata, and allocator overhead.
- `MEMORY USAGE` reports Redis's estimated RAM usage for storing that key and value including overhead; the figure depends on encoding, version, allocator, and sampling for certain collection types.
- `TYPE` reports the logical Redis data type of the key.
- `OBJECT ENCODING` reveals internal representation for diagnostics, not an application schema or contract to depend upon.

Example with Unicode characters:

~~~redis
SET lab:string:unicode "Việt"
STRLEN lab:string:unicode
# (integer) 6 in UTF-8: V(1) + i(1) + ệ(3) + t(1) = 6 bytes
~~~

**Note:** `"Việt"` has four visible characters yet occupies **6 bytes** in UTF-8. In practice, your terminal or client must actually send UTF-8 to observe the expected count.

`STRLEN` applies only to Strings. Check Hash field count with `HLEN`, List length with `LLEN`, Set cardinality with `SCARD`, Sorted Set cardinality with `ZCARD`, and Stream entry count with `XLEN`. Element counts do not directly tell you **RAM bytes**.

### Why Doesn't `MEMORY USAGE` Match `STRLEN`?

A key carries its key name, optional expiry, pointers, structural metadata, and allocator overhead. For numerous tiny keys, this overhead can dwarf the payload itself. For Hashes, Sets, and Sorted Sets, Redis also uses memory-efficient compact encodings below version/config thresholds. `OBJECT ENCODING` helps during investigation, yet **Java business logic must never depend on it**.

Example:

~~~redis
MEMORY USAGE lab:string:json
MEMORY USAGE lab:string:missing
# nil if the key does not exist
~~~

When inspecting large collections, check your server version's documentation for `MEMORY USAGE ... SAMPLES` to understand accuracy and CPU cost. Never continuously run full-collection scans on huge live structures merely for a dashboard.

## 4. What Does a Large GET Cost?

Suppose an application stores a 4 MiB JSON document at `cache:report:daily` while a request only needs one small field, `totalOrders`. With a standard Redis String:

~~~text
Java client              Redis server
     |                        |
     |-- GET report --------->|
     |                        | Prepare response
     |<-- 4 MiB of data ------|
     | Decode JSON            |
     | Extract totalOrders    |
~~~

This incurs costs across multiple layers:

| Where Cost Occurs | Cost |
|---|---|
| Redis | Processing command and serializing response buffers for a large payload |
| Network | Transmitting the entire value even though the app uses only a fraction |
| Java client | Receiving bytes, UTF-8 decoding, JSON parsing, allocating heap objects |
| JVM | Memory allocations and GC pressure under frequent large-payload reads |
| Latency | Transmission and decoding delays; can stall other requests on the same connection |

If a `B`-byte response is served `R` times in an observation interval, response payload bytes alone are roughly `B × R`, before headers, requests, TLS, and replication. Reducing network round-trips via pipelining **does not eliminate** the bytes transferred.

Redis executes commands very quickly on small values, yet path throughput remains bound by bandwidth, CPU, connections, serialization, and memory. Never cite a generic benchmark to claim multi-MiB `GET` calls have low latency.

### GETRANGE Helps Only When Data Is Truly a Byte-Addressable Sequence

Redis supports reading a String slice:

~~~redis
SET lab:range "abcdefghij"
GETRANGE lab:range 0 3
# "abcd"

GETRANGE lab:range 4 7
# "efgh"
~~~

Start and end are **0-based byte offsets, and the end position is inclusive**. On UTF-8 text, slicing bytes can split inside a multi-byte character so the client cannot decode valid text. On JSON, slicing bytes rarely yields valid standalone JSON.

`GETRANGE` fits binary formats or payloads explicitly structured around byte offsets, not replacing Hash field access when an application needs business attributes.

## 5. Overwriting Large Strings: Unchanged Bytes Are Still Reprocessed

When a single String holds an entire object, updating a small field typically follows:

~~~text
GET key
deserialize entire JSON
update small field
serialize entire JSON
SET key newJson
~~~

Consequences:

1. The application receives **the entire String** and sends back **the entire String**.
2. Java may temporarily hold the old string, intermediate objects, and the new string simultaneously.
3. Redis must allocate/store the new value; during replacement, temporary extra memory may be needed.
4. `GET` and `SET` are separate commands; another client can overwrite in between, causing lost updates.
5. `SET` **clears the key's existing TTL** by default unless an expiry option or `KEEPTTL` is supplied.

For counters, this pattern breaks easily:

~~~text
value = GET counter:orders
SET counter:orders (value + 1)
~~~

Prefer:

~~~redis
SET counter:orders 0
INCR counter:orders
INCRBY counter:orders 10
GET counter:orders
# "11"
~~~

`INCR`/`INCRBY` read and update the value in **one atomic command on the Redis server**, avoiding lost updates across app instances. The key's type remains `string`.

### Is `SETRANGE` the Solution for All Large Strings?

`SETRANGE` writes bytes at a byte offset inside a String:

~~~redis
SET lab:range:write "abcdefgh"
SETRANGE lab:range:write 2 "XY"
GET lab:range:write
# "abXYefgh"
~~~

It works well when data is a byte buffer with stable offsets. However, writing past the current length extends the value with `0` bytes; a distant offset creates an unexpectedly huge String. Never use `SETRANGE` to patch "the Nth UTF-8 character" or a JSON field: byte offsets shift whenever content is re-serialized.

## 6. APPEND and Unbounded Growth

Redis allows appending bytes to the end of a String:

~~~redis
SET lab:append:log "event-1\n"
APPEND lab:append:log "event-2\n"
STRLEN lab:append:log
~~~

`APPEND` is convenient for short Strings, yet appending every event onto one key causes unbounded growth:

~~~text
event-1
event-2
event-3
...
event-1000000
~~~

Problems with storing a log inside one String:

- A single `GET` downloads the entire history.
- Trimming old events from the front is not a clean queue operation.
- No built-in event IDs or ack/retry tracking.
- The value grows into a big key with escalating memory and replication costs.

For **queues**, consider Lists with `RPUSH`/`LPOP` or an appropriate queue protocol. For **events needing IDs, consumer groups, acks, and retention**, consider Redis Streams (`XADD`, `XREADGROUP`, `XACK`, and trimming rules). For **long-term log storage**, use a dedicated logging store.

`APPEND` itself is not wrong; using it for unbounded histories without growth caps, read patterns, and cleanup rules is.

## 7. Counters: Strings Fit Because Every Update Is Small and Atomic

Redis Strings are well suited for counters:

~~~redis
SET lab:counter:views 0
INCR lab:counter:views
INCRBY lab:counter:views 5
DECR lab:counter:views
DECRBY lab:counter:views 2
GET lab:counter:views
# "3"
~~~

Integer increment/decrement commands act on Strings containing valid integer representations. When the key does not exist, `INCR` starts from `0` and increments. When the key holds non-integer text, the command returns an error instead of coercing JSON or arbitrary text to a number.

~~~redis
SET lab:counter:bad "not-a-number"
INCR lab:counter:bad
# Error: value is not an integer or out of range
~~~

### Integer Bounds and Overflow

Integer commands such as `INCR`/`INCRBY` operate on **64-bit signed integers**, spanning:

~~~text
-9,223,372,036,854,775,808
to
 9,223,372,036,854,775,807
~~~

If an update exceeds this range, Redis returns an error rather than silently wrapping to negative values. Even though this limit is huge, multi-year cumulative counters or aggregated counts should verify bounds upfront.

`INCRBYFLOAT` supports floating-point updates on Strings, yet floating-point precision is unsuitable for monetary/ledger math requiring strict rounding rules. For financial values, prefer **integers in the smallest currency unit** with controlled business/transactional safeguards.

### Counters Do Not Enforce All Business Rules

~~~redis
DECR stock:sku-42
~~~

This command is atomic, yet it can drive stock below zero. If business rules demand "decrement only while in stock," combine the condition check and update in a Lua script / Redis Function or use an appropriate transactional store. Never confuse **atomic increment/decrement** with Redis enforcing arbitrary business invariants.

## 8. When to Replace a JSON String with a Hash?

Suppose a user profile is stored as:

~~~redis
SET profile:user:42 "{\"name\":\"An\",\"city\":\"Da Nang\",\"visits\":10}"
~~~

Incrementing `visits` or updating `city` alone forces reprocessing the whole JSON. With a Hash:

~~~redis
HSET profile:user:42 name "An" city "Da Nang" visits 10
HINCRBY profile:user:42 visits 1
HSET profile:user:42 city "Ha Noi"
HGET profile:user:42 city
HMGET profile:user:42 name visits
~~~

Advantages of Hashes when updating individual fields:

- `HGET`/`HSET` access specific fields directly.
- `HINCRBY` increments an integer field in one command.
- Can reduce network bandwidth compared to reading/writing whole JSON payloads.
- Small Hashes with short fields/values can benefit from compact internal encodings, depending on Redis version and configuration.

Trade-offs to evaluate:

- A Hash with **huge numbers of fields or massive field values** is still a big key.
- `HGETALL` returns every field, risking huge replies; fetch only required fields or iterate in batches with `HSCAN`.
- Core Redis does not enforce application schemas on `city` or `visits`.
- Key-level TTL on a Hash applies to the whole Hash. Newer Redis versions support Hash field-level expiration; confirm server/client support before relying on it.
- Multi-field updates with complex preconditions may still require a transaction or script; Hashes do not automatically solve cross-field consistency.

### Hash vs. String: Choose by Access Pattern

| Characteristic | JSON String | Hash |
|---|---|---|
| Reading an entire small object | Simple, single `GET` | `HGETALL` or listing fields |
| Reading only 1–2 attributes | Usually transfers and parses full JSON | `HGET`/`HMGET` exact fields |
| Updating a single attribute | Often requires full read–modify–write | `HSET` on that field |
| Incrementing an integer field | Requires external logic and concurrency control | Atomic `HINCRBY` |
| Deeply nested structures | Easy to preserve when serialized | Requires flattening conventions or separate Hashes |
| Specialized JSON querying | Requires an appropriate module | Hashes do not replace full JSON queries |
| Oversized data | Big String still costly to transfer/copy | Big Hash still costly in RAM/iteration |

Do not automatically convert every tiny JSON into a Hash. If data is mostly immutable and every request reads the entire object, a serialized String can be simpler and more efficient.

## 9. One Huge String vs. Multiple Smaller Keys

There is no blanket "smaller is always better" rule. Consider three layouts for a large entity:

~~~text
Option A:
  product:42 -> JSON String containing all details

Option B:
  product:42:summary -> Small JSON String
  product:42:price   -> String
  product:42:stock   -> String

Option C:
  product:42 -> Hash {name, price, stock, ...}
~~~

**Option A** fits when everything is small, usually read together, and rarely updated. **Option B** allows independent TTLs/lifecycles, at the expense of more keys, metadata overhead, and potential consistency gaps across multi-key updates. **Option C** fits when fields share a lifecycle and require per-field reads/writes.

Questions to ask before splitting data:

1. Are fields **always read together**, or are only a few fields hot?
2. Do different data categories require **separate TTLs**?
3. Which fields require **atomic updates** together?
4. Could a single key grow to millions of fields or members?
5. In Redis Cluster, do multi-key operations require keys to share a **hash slot**?
6. Will the added key count inflate metadata, RDB/AOF size, or operational overhead beyond the savings?

Often the cleanest solution is putting **hot summary data** in Redis while leaving **large/rarely read descriptions** in the database or object storage.

## 10. Choosing Data Structures by Access Pattern

Redis offers specialized structures so applications express access patterns more cleanly than stuffing everything into a generic String.

| Primary Need | Typically Suitable Structure | Example Commands | Risks at Large Scale |
|---|---|---|---|
| Single value, small JSON, token, counter | **String** | `GET`, `SET`, `INCR` | Large `GET`/`SET` payloads, read–modify–write |
| Record with independent fields | **Hash** | `HGET`, `HSET`, `HINCRBY` | Huge `HGETALL`; too many fields in one Hash |
| Queue or position-ordered items | **List** | `LPUSH`, `RPUSH`, `LPOP`, `LRANGE` | Unbounded Lists; overly wide range reads |
| Unique membership set | **Set** | `SADD`, `SISMEMBER`, `SCARD` | `SMEMBERS` returning huge sets |
| Rankings / scored items | **Sorted Set** | `ZADD`, `ZINCRBY`, `ZRANGE` | Huge member counts; wide range queries |
| Event stream with IDs / consumer groups | **Stream** | `XADD`, `XREADGROUP`, `XACK` | Unbounded growth without retention trimming |

Updating one Hash field does not read the whole Hash; updating one score via `ZINCRBY` avoids fetching the entire leaderboard. Still, **no structure enforces a memory cap automatically**. Every design requires explicit deletion/trimming, TTLs, or capacity planning.

### Examples Replacing Large Strings

Group membership:

~~~redis
SADD group:42:members user:1 user:2 user:3
SISMEMBER group:42:members user:2
SCARD group:42:members
~~~

Leaderboard scores:

~~~redis
ZADD leaderboard:weekly 120 user:1 90 user:2
ZINCRBY leaderboard:weekly 5 user:2
ZREVRANGE leaderboard:weekly 0 9 WITHSCORES
~~~

Order events:

~~~redis
XADD events:orders MAXLEN ~ 10000 * type created orderId 1001
~~~

In the Streams example, `MAXLEN ~ 10000` requests **approximate trimming by entry count**, not an exact RAM byte cap. For reliable delivery, still design retention, consumer groups, pending/ack handling, and lagging-consumer strategies.

## 11. Command Cost Depends on Actual Data Processed

Nominal complexity is only a starting point; **response size and memory allocation** often dominate real latency.

| Command | Cost Characteristics to Watch |
|---|---|
| `STRLEN key` | Usually O(1); fetches String length without transferring the value |
| `GET key` | Returns full value; transfer/copy scales with payload size |
| `GETRANGE key start end` | Returns selected slice; cost scales with slice length |
| `SET key value` | Writes full payload; can replace huge values |
| `APPEND key value` | Appends bytes; cumulative value can keep growing |
| `HGET key field` | Returns one field; avoids `HGETALL` when unnecessary |
| `HGETALL key` | Returns all fields/values; cost scales with Hash size |
| `SMEMBERS key` | Returns entire Set; easily creates huge responses |
| `LRANGE` / `ZRANGE` | Request bounded slices rather than the whole collection |
| `XRANGE` / `XREAD` | Bound entry counts and manage stream positions |
| `DEL big-key` | Freeing huge structures synchronously can stall command execution |
| `UNLINK big-key` | Unlinks key from keyspace and reclaims memory asynchronously when appropriate |

`UNLINK` helps avoid blocking command processing when freeing very large keys. However, it **does not guarantee instant RAM release** and still consumes background resources. Only use it on data authorized for deletion, since removing a key remains a business state change.

### `COPY` and `DUMP`/`RESTORE` Have Costs Too

Redis supports `COPY` (on compatible versions) to duplicate a value from source to destination key; copying cost scales with the duplicated data/structure and increases memory usage. Do not mistake `COPY` for a zero-cost alias.

~~~redis
SET lab:copy:source "small-value"
COPY lab:copy:source lab:copy:destination
GET lab:copy:destination
~~~

For large values, `GET` then `SET` via a client additionally drags the payload **off the server and back**, consuming network bandwidth and client memory. `DUMP`/`RESTORE` serialize and reload keys yet also consume CPU and network bytes while requiring attention to TTL, versions, ACLs, and topology; they are not a free substitute for avoiding oversized Strings.

In Redis Cluster, multi-key commands are also subject to slot/routing constraints. Do not assume multi-key copies or transactions automatically run across shards.

## 12. Big Keys Impact More Than Just GET and SET

An oversized key affects multiple subsystems of a Redis deployment:

### Replication

When a primary writes a huge value, the replication stream and sync buffers face higher bandwidth and transfer times. When a replica performs a full resync, dataset snapshots can impose heavy I/O and network load.

Redis replication is normally **asynchronous**. Writing a large String on the primary does not guarantee replicas hold it immediately. Applications reading from replicas must account for stale reads after writes.

### RDB Snapshots and AOF Rewrites

Redis uses RDB and AOF persistence for recovery. Fork-based background saves rely on OS **copy-on-write**: memory pages must be duplicated when modified while the child process runs. Heavy writes—especially touching large structures—can spike RAM usage during snapshots or rewrites.

Never assume "8 GiB of Redis data requires only 8 GiB of RAM" at all times. You must reserve headroom for structural overhead, client buffers, fragmentation, new allocations, persistence/replication overhead, and OS behavior.

### Execution Threading and Latency

A single command processing a huge payload takes longer, queuing behind-it clients. Reading a massive Set with `SMEMBERS` or deleting a big key with `DEL` can trigger latency spikes. Living in RAM does not make every operation constant-time.

### Cluster and Hot Keys

Redis Cluster distributes keys across hash slots. If a giant or ultra-hot key lands on one shard, spare cluster-wide capacity does not protect that shard. Measure per-**key-owning-node** load and adjust data design, multi-tier caching, sharding, or access patterns accordingly.

## 13. Design Options: One Large Value, Multiple Fields, Multiple Keys, or External Storage?

Suppose an item is several MiB in size and only its title, status, and preview are read frequently.

| Option | Read/Write Pattern | When Appropriate |
|---|---|---|
| One String holding full content | `GET` downloads all; `SET` rewrites all | Small, immutable payloads always read in full |
| One Hash with fields | `HGET` small field; `HSET` small field | Attribute-oriented records updated independently with shared lifecycle |
| Multiple namespaced String/Hash keys | Read hot parts separately; independent TTLs | Parts with differing lifecycles and access frequencies |
| Redis holds metadata and object reference | Read small metadata from Redis; fetch blob on demand | Large blobs, infrequently read, durable long-term / RAM-conscious |
| Indexed chunk Strings | Fetch chunks; reassemble/verify version | Binary payloads truly needing block-level access; justifies complexity |

### Separating Hot and Cold Data

~~~text
Redis:
  article:42:summary -> {title, preview, updatedAt}
  article:42:blob-ref -> object://bucket/articles/42/v7

Object storage / database:
  article 42 version 7 -> full content
~~~

The benefit is that normal requests fetch only the summary without pulling the blob. The trade-off is added architectural responsibilities: version management, object access control, cache TTLs, invalidation, and handling cases where Redis holds new metadata before the blob is ready. For critical data, clearly designate the **authoritative source of truth**.

### If Forced to Chunk a Large String

Conceptual layout:

~~~text
doc:42:manifest -> {version: 7, chunkCount: 3}
doc:42:v7:part:0 -> binary block 0
doc:42:v7:part:1 -> binary block 1
doc:42:v7:part:2 -> binary block 2
~~~

Do not naively `SET` chunks and assume the document commits atomically. Write a **new versioned set of chunks**, then update the manifest last once all chunks are written. Readers must verify versions and handle missing chunks cleanly; cleanup of old versions must avoid deleting chunks still read by active readers. In Redis Cluster, evaluate hash slots if multi-key operations are needed.

Chunking should only be adopted when requirements justify the added complexity; for large blobs, object storage is usually a far more natural fit.

## 14. Inspecting Big Keys and Memory in Redis

Useful diagnostic commands:

~~~redis
TYPE cache:report:daily
STRLEN cache:report:daily
MEMORY USAGE cache:report:daily
OBJECT ENCODING cache:report:daily
TTL cache:report:daily
INFO memory
INFO stats
~~~

Explanation:

- `TYPE` shows the Redis type; call `STRLEN` only if the key is a String.
- `MEMORY USAGE` measures per-key overhead.
- `INFO memory` presents overall memory usage, including `used_memory`, `used_memory_rss`, and fragmentation metrics depending on version.
- `INFO stats` reports key eviction stats such as `evicted_keys`; compare against `maxmemory-policy`.
- `TTL` distinguishes expiring keys from keys that persist until deleted or evicted.

CLI command that scans for large keys:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 --bigkeys
~~~

`--bigkeys` walks the keyspace to highlight notably large keys per data type. It is an **exploratory** tool rather than an exact byte-for-byte RAM audit, and it still executes scan/size commands on the server. Run it at appropriate times with authorization; never scan production continuously or expose sensitive key names in reports.

Redis also provides incremental scanning:

~~~redis
SCAN 0 MATCH cache:* COUNT 100
~~~

`SCAN` iterates incrementally by cursor without creating a consistent point-in-time snapshot across mutations. It may return empty batches before the cursor returns to `0` and may emit duplicate key names; never use `KEYS *` on large datasets instead. In Redis Cluster, scanning one node does not cover all shards automatically.

### `SLOWLOG` and Latency Monitoring

~~~redis
SLOWLOG GET 10
LATENCY DOCTOR
~~~

`SLOWLOG` spots commands taking excessive server execution time, yet **excludes network transfer time and Java client wait time**. Thus, a `GET` returning a massive payload can cause high application latency without standing out in slowlog. Combine client metrics (request latency, bytes received, timeouts, pool wait), node metrics, and value-size checks to draw conclusions.

## 15. Java Lettuce: Avoiding Pulling Whole Blobs into the Heap Unnecessarily

The Java example below shows updating a counter and a Hash without exchanging a large JSON payload back and forth:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.nio.charset.StandardCharsets;

public class RedisStringSizeDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "lab:java:string";
            String value = "Tiếng Việt";
            redis.setex(key, 120, value);

            long utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;
            long redisBytes = redis.strlen(key);
            System.out.println("UTF-8 bytes: " + utf8Bytes);
            System.out.println("Redis STRLEN: " + redisBytes);

            long views = redis.incr("lab:java:views");
            long visits = redis.hincrby("lab:java:user:42", "visits", 1);

            System.out.println("Views = " + views);
            System.out.println("User visits = " + visits);
        } finally {
            client.shutdown();
        }
    }
}
~~~

This example assumes a local lab Redis without auth or Cluster mode. In real environments, supply ACL/TLS/topology settings through client configuration; never hardcode secrets in source code.

### Notes on Java Strings and Binary Data

- Java `String.length()` counts **UTF-16 code units**, not the UTF-8 bytes Redis receives.
- `value.getBytes(StandardCharsets.UTF_8).length` matches the stored byte count when using a UTF-8 codec; actual codecs may differ.
- When Lettuce receives a large blob, it allocates network buffers and then Java allocates Strings/parsed objects. Account for **peak memory** and GC, not just Redis RAM.
- For genuine binary data, use a byte-oriented codec/type rather than forcing arbitrary bytes through `String`.
- When fields are commonly read individually, `HGET` can reduce bytes transferred far more than tuning a full-object `GET`.

**Never rely on `redis.strlen(key)` to gate a huge `SET` across concurrent clients.** Values can change between the two commands; validate payload size limits inside the application before sending, alongside quotas and resource controls.

## 16. Pipelining, MGET, and Batches Do Not Eliminate Large-Payload Costs

Applications can reduce round-trips with pipelining or fetch multiple String keys via `MGET`:

~~~redis
MGET cache:product:1 cache:product:2 cache:product:3
~~~

Reading multiple values together lowers network round-trip overhead, yet **the combined bytes of every response still travel over the wire**. If each key holds a large JSON payload, batching hundreds of keys generates massive replies and client memory pressure.

Batch design must specify:

1. Maximum key count per call.
2. Expected total response size in bytes, not just key count.
3. Timeouts, concurrency caps, connection buffer limits, and backpressure.
4. Handling missing keys or one slow shard.
5. Redis Cluster multi-key rules: `MGET` across different hash slots does not work like standalone Redis; use cluster-aware APIs or co-locate keys in the same slot when required.

Pipelining **does not create an atomic multi-command transaction**. If an app reads a String and sends a `SET` in a pipeline, you still need atomic commands, `WATCH`, or Lua/Redis Functions to prevent lost updates.

## 17. Memory, TTL, and Eviction: Large Keys Can Disappear Early

Redis supports TTLs:

~~~redis
SET cache:report:daily "small-report" EX 300
TTL cache:report:daily
~~~

TTL enforces time-based expiration, whereas **eviction** removes keys under `maxmemory` pressure according to the configured policy. A key with a TTL can still be evicted before expiring; under `allkeys-*` policies, keys without TTLs can be evicted as well.

Risks with large values:

- A tiny change rewriting the whole value via `SET` can temporarily spike RAM.
- Oversized cache entries crowd out many small hot keys and degrade cache hit ratio.
- Overwriting a String with plain `SET` **drops the old TTL by default** unless `KEEPTTL` or a new expiry is specified.
- Heavy writes to a primary require replication/persistence buffer headroom, making spare memory margins even more important.

If a key holds primary data that cannot be reconstructed, eviction policies can cause data loss. For caches, ensure cache misses fall back safely with bounded load; for primary state, configure persistence and recovery appropriately.

### Big Keys Do Not Guarantee Durability

`SET` returning `OK` or `INCR` returning the new value means the primary processed the command; it does not mean AOF has fsynced, an RDB snapshot contains it, replicas have synced it, or failover cannot lose it. Large payloads make sync and recovery heavier, while durability depends on explicit persistence and replication settings.

## 18. Case Study: Shopping Cart from JSON String to Hash

Suppose two Java app instances concurrently add items to a cart. Initial design:

~~~text
GET cart:user:42
parse JSON
cart.items["A"] += 1
SET cart:user:42 newJson
~~~

Two concurrent requests both read `A = 1`, each increments to `2`, and both write back. The final value becomes `2` instead of `3`. Issues include:

- **Lost updates** from separate commands.
- **Copying overhead** for the whole JSON just to increment one number.
- **Risk of losing TTL** when `SET` omits an expiration.

Hash-based design:

~~~redis
HSET cart:user:42:items A 1
EXPIRE cart:user:42:items 1800
HINCRBY cart:user:42:items A 1
HINCRBY cart:user:42:items A 1
HGET cart:user:42:items A
# "3"
~~~

`HINCRBY` prevents lost updates on **a single field counter**. However, separate `HINCRBY` and `EXPIRE` calls do not update quantity and reset TTL atomically together. If the cart policy requires "every change extends TTL," use an appropriate Lua script / Redis Function.

Re-evaluate the design if a cart could accumulate hundreds of thousands of items (anomalous or invalid input), unused fields, or if business rules demand cart updates share an atomic database transaction. Hashes make small operations more efficient, **without replacing business caps or cross-system transactions**.

## 19. Case Study: Large Report When the UI Needs Only Totals

Suppose a dashboard frequently requests total views and total orders from a multi-MiB JSON report. Naive design:

~~~text
report:dashboard:today -> multi-MiB JSON String
~~~

Every UI refresh downloads and parses the entire payload. You can split out the hot counters:

~~~redis
HSET metrics:dashboard:today totalViews 1000 totalOrders 25
HMGET metrics:dashboard:today totalViews totalOrders
HINCRBY metrics:dashboard:today totalViews 1
HINCRBY metrics:dashboard:today totalOrders 1
~~~

Only when a user opens detailed charts—rarely—does the app fetch the large report from the database or object storage.

Choosing Hash here is driven by **which fields are frequently read independently**, not by a blanket rule that Strings are always bad or Hashes are always faster everywhere.

## 20. Hands-On Diagnostics and Structure Selection Lab

Run on a lab Redis instance using `lab:`-prefixed keys. Never create multi-hundred-MiB values or scan live production solely to test theoretical limits.

### Exercise A: Distinguishing Character Count and Byte Count

~~~redis
SET lab:size:ascii "abc"
SET lab:size:utf8 "Việt"
STRLEN lab:size:ascii
STRLEN lab:size:utf8
~~~

**Expected:** ASCII takes 3 bytes; `Việt` takes 6 bytes in UTF-8. Explain why Java `String.length()` is insufficient to predict payload size sent to Redis.

### Exercise B: Observing Value and Memory

~~~redis
SET lab:size:value "hello"
STRLEN lab:size:value
MEMORY USAGE lab:size:value
OBJECT ENCODING lab:size:value
~~~

**Question:** Why is `MEMORY USAGE` larger than 5 bytes?

**Hint:** Key name, metadata, and allocator overhead also consume RAM; internal representations vary across versions.

### Exercise C: Reading Only Part of a String

~~~redis
SET lab:size:range "0123456789"
GETRANGE lab:size:range 2 5
~~~

**Expected:** `2345`. Explain why `GETRANGE` is unsuitable for reading a `price` field from a JSON String without fixed byte layouts/indices.

### Exercise D: Comparing String and Hash Counters

~~~redis
SET lab:size:counter 0
INCR lab:size:counter
INCRBY lab:size:counter 2
GET lab:size:counter

HSET lab:size:hash views 0
HINCRBY lab:size:hash views 3
HGET lab:size:hash views
~~~

**Expected:** both return `3`. Analyze when to use a standalone counter key versus grouping related counters for one entity inside a Hash.

### Exercise E: Observing Full-JSON Rewrite Costs

~~~redis
SET lab:size:profile "{\"name\":\"An\",\"visits\":1}" EX 120
TTL lab:size:profile
SET lab:size:profile "{\"name\":\"An\",\"visits\":2}"
TTL lab:size:profile
~~~

**Expected:** after the second `SET`, the key has no TTL (`-1`) because `SET` clears existing expiration by default. List two fixes: `SET ... EX` for a new TTL, or `SET ... KEEPTTL` when preserving the old deadline on supported servers.

### Exercise F: Spotting a Collection That Could Become a Big Key

~~~redis
HSET lab:size:cart sku:A 2 sku:B 5
HLEN lab:size:cart
MEMORY USAGE lab:size:cart
HGET lab:size:cart sku:A
~~~

Describe what happens if `HGET` is replaced with `HGETALL` on a massive Hash. When iterating thousands of fields without loading everything at once, choose `HSCAN` and handle the cursor properly.

### Exercise G: Picking Structures from Requirements

Choose an appropriate structure and justify it for each requirement:

1. A view counter incremented concurrently by many app instances.
2. A user profile where usually only `lastLogin` and `visits` change.
3. A leaderboard needing the top 10 by score.
4. A set of user IDs needing membership checks.
5. An event stream requiring IDs, consumer groups, and acks.
6. A large image rarely read, needing only its URL and size in Redis.

**Suggested answers:** respectively String + `INCR`; Hash; Sorted Set; Set; Stream; object storage for the image with Redis holding metadata or a cached link. Always account for TTL, data ownership, item counts, and delivery guarantees for each case.

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Strings support up to 512 MiB, so a 200 MiB String is fine." | A technical cap does not mean latency, memory, and network costs are acceptable. |
| "`STRLEN` equals RAM used by the key." | `STRLEN` counts only String payload bytes; use `MEMORY USAGE`/`INFO memory` for RAM. |
| "Strings are text, so `GETRANGE` slices by characters." | Strings are bytes; `GETRANGE` uses byte offsets and can split UTF-8 characters. |
| "One key is always lighter than multiple keys." | One big key can be heavy, yet numerous tiny keys also add overhead; measure for your workload. |
| "Hashes solve every big-key problem." | A Hash can still accumulate huge field counts or large values; `HGETALL` can return massive payloads. |
| "Moving JSON to a Hash provides business transactions automatically." | Single-field command atomicity differs from multi-step or cross-system consistency checks. |
| "Pipelining shrinks large `GET` payloads." | Pipelining reduces round-trips, not total bytes transferred. |
| "`MSET`/`MGET` always work across all keys in Cluster." | Multi-key operations must obey hash slot/topology rules. |
| "`APPEND` is great for unbounded event histories." | The String grows forever; consider Streams/queues with retention. |
| "`DEL` on a big key is always instant and cheap." | Freeing many elements synchronously can block; `UNLINK` helps reduce command-thread impact. |
| "`INCR` guarantees counters never go negative." | `INCR`/`DECR` are atomic, not business-bound guards. |
| "In-memory Redis does not need persistence planning." | Snapshots, AOF rewrites, and replication create extra memory/I/O load, especially on big keys. |

## 22. Design Checklist Before Storing a String or Counter

- [ ] Have you estimated average, p95/p99 value sizes and growth rate?
- [ ] Is the data read **as a whole**, or are only specific fields needed?
- [ ] Are tiny updates forcing full re-serialization and overwrites?
- [ ] Should counters use `INCR`/`INCRBY`/`HINCRBY` instead of `GET` then `SET`?
- [ ] Are payload lengths and field/member/entry counts bounded at the business layer?
- [ ] Have you accounted for wire bytes and Java client/codec peak memory?
- [ ] Is there a TTL, retention limit, or cleanup policy preventing unbounded growth?
- [ ] Could a big key bottleneck a hot shard or bloat snapshot/AOF rewrite overhead?
- [ ] Have you checked `STRLEN`, `MEMORY USAGE`, `INFO memory`, and real latency metrics?
- [ ] Should large blobs live in object storage/databases with only metadata cached in Redis?
- [ ] Are there consistency requirements across multiple fields/keys or external systems?
- [ ] Do Redis Cluster, replication, and persistence affect how data should be partitioned?

## 23. Summary

Redis Strings are well suited for **small values, binary data, counters, and objects normally read in full**. However, storing large JSON blobs and performing whole-object `GET`/`SET` wastes bandwidth, CPU, and RAM while raising risks of lost updates, dropped TTLs, and tail-latency spikes. The maximum byte ceiling of a String is not a safe performance target.

When fields are accessed independently, **Hashes** reduce copying overhead. For queues, unique memberships, leaderboards, and event streams, choose **List, Set, Sorted Set, and Streams** to match access semantics. For large blobs, keep contents in appropriate external storage and hold only caches or metadata in Redis.

Good design balances **payload size, hot operations, TTLs, atomicity, real memory footprint, replication, persistence, and Java client behavior**. Measure against realistic workloads, bound growth, and favor Redis commands that operate directly on the business slice you need to change.
