# Internal Encodings and Structure Conversion Thresholds

## 1. Problem: Same Redis Data Type Yet Very Different RAM Usage

Redis is an in-memory key–value data system supporting Strings, Hashes, Sets, Sorted Sets, Lists, Streams, and many specialized data types. Through the exact same APIs such as **HSET**, **SADD**, or **ZADD**, Redis can pick different **internal representations (internal encodings)** depending on element count, element size, and Redis version.

For example, two Hashes both read via HGET and written via HSET:

~~~text
profile:42
  name = "An"
  city = "Hue"

profile:43
  field-1 ... field-2000
~~~

The first Hash is tiny and can be held as a RAM-saving **listpack**. The second Hash usually uses **hashtable** to operate across many fields efficiently. **The TYPE of both remains `hash`**; only **`OBJECT ENCODING`** and memory footprint differ.

~~~mermaid
flowchart TD
    A["HSET / SADD / ZADD command"] --> B["Redis logical type"]
    B --> C{"Do element count / size / traits fit compact encoding?"}
    C -- "Yes" --> D["Listpack, intset, embstr ..."]
    C -- "No" --> E["Hashtable, skiplist, raw ..."]
    D --> F["Further reads/writes or crossing threshold"]
    F --> G["Redis can convert encoding"]
    G --> E
    E --> H["MEMORY USAGE and latency may change"]
~~~

Choosing small encodings saves substantial RAM when holding millions of tiny objects. Yet compact structures are not always better: scanning/finding elements in a sequential structure can cost CPU; when crossing thresholds, Redis must **convert structures**, occasionally causing a jump in RAM or latency.

**Key takeaway:** encoding thresholds are conditions for optimizing internal structures, **not** eviction thresholds, TTLs, key size limits, or performance SLAs.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **TYPE**, **OBJECT ENCODING**, **MEMORY USAGE**, **INFO memory**, and **maxmemory-policy**.
2. Explain common encodings: **int**, **embstr**, **raw**, **listpack**, **intset**, **hashtable**, **quicklist**, **skiplist**, and **stream**.
3. Identify thresholds **hash-max-listpack-entries/value**, **zset-max-listpack-entries/value**, **set-max-intset-entries**, **set-max-listpack-entries/value**, **list-max-listpack-size**, **list-compress-depth**, and **stream-node-max-bytes/entries**.
4. Design an experiment to observe encoding conversion without affecting production.
5. Understand trade-offs between RAM savings, CPU cost, conversion-boundary latency, fragmentation, and eviction.
6. Apply findings to key design, Java Lettuce, cache/replication/Cluster, and Redis monitoring.

## 2. Distinguishing Logical Type, Internal Encoding, and RAM Allocator

### 2.1. Logical Type Is the API Contract

~~~text
TYPE user:42              -> hash
HGET user:42 name         -> value of field name
HSET user:42 city Hue     -> writes field
~~~

**TYPE** describes the logical data type in use. It determines the valid command set: `HSET` applies only to Hash, `ZADD` applies to Sorted Set, etc.

### 2.2. Internal Encoding Is How Redis Organizes Data

~~~text
OBJECT ENCODING user:42 -> listpack
OBJECT ENCODING user:99 -> hashtable
~~~

Both keys can still return `TYPE=hash`. Redis selects representations automatically to balance costs.

Common underlying structures:

| Term | Role |
| --- | --- |
| **Redis object** | Metadata layer recording the type and encoding of a value |
| **SDS** | Internal dynamic string, used for strings across many structures |
| **int** | Stores an integer in a compact representation |
| **embstr** | Short string, object and string data inside a compact allocation |
| **raw** | Standard string with dynamic representation |
| **listpack** | Contiguously encoded sequence of elements, saving pointers and metadata |
| **intset** | Small integer set stored in a compact representation |
| **hashtable** | Hash table for Hashes or Sets of other scales/characteristics |
| **quicklist** | List structure holding listpack nodes, supporting both-end operations |
| **skiplist** | Ordered structure paired with a dictionary index for large Sorted Sets |
| **radix tree / listpack** | Node-based representation of multiple Stream entries |

These are implementation encoding names/concepts, **not new data types Java must pick before `SET`/`HSET`**.

### 2.3. Compact Encoding Differs from Application Data Compression

A listpack saves overhead by placing multiple fields/values in contiguous memory without allocating each node/field separately. That **differs** from application-level gzip compression of an entire JSON payload.

For example, application-level compressing JSON to `SET`:

~~~text
SET profile:42 <gzip bytes>
~~~

is still a **String** in Redis, possibly carrying `raw` encoding; whereas `HSET` with several small fields can use a Hash listpack. Both approaches differ in reading/updating fields, CPU/network cost, TTL, and debugging. Never infer from "listpack" that Redis data is gzip-compressed.

### 2.4. Total RAM Does Not Equal Sum of Values Alone

One key also consumes:

- Key name and entry in the database dictionary.
- Object metadata, TTL, and allocator overhead.
- Node structures, pointers, hash buckets, or indexes.
- Client buffers, replication buffers, scripts, module metadata, and memory not tied to a single key.
- Fragmentation and allocator regions not yet returned to the OS.

Therefore, 1 million Strings holding 1 byte each **do not** cost only 1 MB of RAM. Use **MEMORY USAGE** to estimate each key, and **INFO memory/MEMORY STATS** to understand the whole process; numbers vary by Redis version, allocator, 32/64-bit architecture, and environment.

### 2.5. Encodings Are Versioned Implementation Details

**OBJECT ENCODING** is a very useful observation tool, yet encoding names and how Redis picks them can change across version upgrades. Do not write conditional application business logic based on strings like `"listpack"` or `"hashtable"`; use it strictly for profiling, benchmarking, operations, and performance testing in a known environment.

## 3. Encoding Map by Data Type and Version

### 3.1. Overview Table

| Logical type | Common encodings | Conversion triggers/characteristics |
| --- | --- | --- |
| **String** | **int**, **embstr**, **raw** | Integer-shaped value, short string, or long/mutated string |
| **Hash** | **listpack**, **hashtable** | Field count or field/value bytes cross threshold; Redis 8.10 adds optional compact hash |
| **Set** | **intset**, **listpack** (7.2+), **hashtable** | Integer integrity, member count, member size |
| **Sorted Set** | **listpack**, **skiplist** | Member count or member length crosses threshold |
| **List** | **quicklist** | Listpack nodes, bytes/elements per node, and optional compression |
| **Stream** | **stream** | Radix tree holding listpack nodes; thresholds govern node splitting |
| **HyperLogLog** | Internal sparse/dense representation | Length/complexity of HLL data, with dedicated threshold |
| **Bitmap/Bitfield** | Fundamentally a String | Byte-level operations, not a separate Redis `TYPE` bitmap |
| **Geospatial** | Built on Sorted Set | Shows ZSet-corresponding encodings |

Not every Redis version or Redis-compatible service uses identical encodings. Especially with modules (JSON, Search, Vector, TimeSeries) and newer Redis Open Source releases, specialized representations outside this basic table may exist.

### 3.2. Transition from ziplist → listpack and the 7.2 Milestone

| Version | Small Hash | Small Sorted Set | Small Set not purely integers | List |
| --- | --- | --- | --- | --- |
| **Redis ≤ 6.2** | Usually **ziplist** | Usually **ziplist** | Usually **hashtable** | **quicklist** with ziplist nodes |
| **Redis 7.0–7.1** | **listpack** | **listpack** | Usually **hashtable** | **quicklist** with listpack nodes |
| **Redis ≥ 7.2** | **listpack** | **listpack** | Can use **listpack** when small enough | **quicklist** with listpack nodes |
| **Redis ≥ 8.10** | Adds **compact hash/template** for shared field schemas when enabled/eligible | Basic representations remain, internal optimizations continue evolving | Version/config dependent | Version and config dependent |

Do not copy a Redis 5 example using **hash-max-ziplist-entries** onto Redis 7/8 and assume it is the main listpack parameter. Old parameters may linger in compatibility outputs, yet **config names must be verified by version**.

### 3.3. Common Reference Values for Redis 7.2/7.4

| Configuration | Reference value | Meaning |
| --- | ---: | --- |
| **hash-max-listpack-entries** | 512 | Maximum fields in a Hash listpack |
| **hash-max-listpack-value** | 64 | Maximum bytes per field name/value in a Hash listpack |
| **zset-max-listpack-entries** | 128 | Maximum members in a ZSet listpack |
| **zset-max-listpack-value** | 64 | Maximum member length (bytes) for a ZSet listpack |
| **set-max-intset-entries** | 512 | Maximum members for an integer-only Set in intset |
| **set-max-listpack-entries** (≥7.2) | 128 | Maximum members in a Set listpack |
| **set-max-listpack-value** (≥7.2) | 64 | Maximum member length (bytes) in a Set listpack |
| **list-max-listpack-size** | -2 | Listpack node size limit in quicklist; -2 is roughly 8 KiB |
| **list-compress-depth** | 0 | Do not compress quicklist nodes by depth |

**These are common reference values from Redis 7.x docs, not immutable contracts for Redis 8.x/managed Redis.** Run `CONFIG GET` on the target server, and test changes only in a lab. The **≤** conditions indicate when compact encoding remains eligible, not that longer values are rejected by Redis; they normally convert to a general-purpose structure.

~~~bash
redis-cli -p 6379 INFO server
redis-cli -p 6379 CONFIG GET 'hash-max-listpack-*'
redis-cli -p 6379 CONFIG GET 'zset-max-listpack-*'
redis-cli -p 6379 CONFIG GET 'set-max-*'
redis-cli -p 6379 CONFIG GET 'list-*'
~~~

Some managed/ACL environments disallow `CONFIG GET`; in that case cross-check version and permitted dashboards/configs. Never escalate privileges in production just to inspect internals.

## 4. String: int, embstr, and raw

### 4.1. String Is a Byte Sequence, Not Necessarily a Unicode String

Redis String holds bytes. It can be a username, JSON, token, counter, bitmap, or binary data. In Redis `TYPE`, all of these are **string**.

Depending on content and operations, `OBJECT ENCODING` of a String can be:

~~~text
int     -> integer representation when eligible
embstr  -> short string, object and SDS in a compact allocation
raw     -> standard string, potentially large or needing mutation
~~~

### 4.2. The 44-Byte embstr Boundary

In many modern Redis Open Source builds, Strings created from short values **up to 44 bytes** can typically use **embstr**; longer values usually use **raw**. The value **44 is bytes**, not 44 Unicode characters, and is an implementation detail rather than a configuration knob like `hash-max-listpack-value`.

ASCII examples:

~~~text
SET lab:enc:s:short abc
OBJECT ENCODING lab:enc:s:short
-> usually embstr

SET lab:enc:s:long "một nội dung dài quá ngưỡng"
OBJECT ENCODING lab:enc:s:long
-> depends on actual byte length and version
~~~

In a lab, use controlled ASCII strings of exactly 44/45 bytes to demonstrate the boundary rather than guessing byte lengths of accented Vietnamese text.

### 4.3. Integer Strings and int Encoding

~~~text
SET lab:enc:s:counter 123
OBJECT ENCODING lab:enc:s:counter
-> usually int
~~~

Redis can optimize Strings representing **signed 64-bit integers** into **int**. However, numeric-looking strings do not always receive the same encoding; leading zeros, spaces, plus signs, or out-of-range integers can keep Redis in regular String form.

Do not rely on `int` encoding to determine business types: Redis's type is still **String**, and `INCR` is valid only when content parses as an integer within valid range.

### 4.4. Write Operations Can Change Encoding

~~~text
SET lab:enc:s:mutate abc
OBJECT ENCODING lab:enc:s:mutate
-> usually embstr

APPEND lab:enc:s:mutate def
OBJECT ENCODING lab:enc:s:mutate
-> may become raw
~~~

Reason: **embstr** is optimized for short strings, yet mutation operations may need a more flexible SDS and convert to `raw`. **Do not assume that because the string remains short after `APPEND`, it automatically reverts to `embstr`.**

If using `SET` to replace the entire value, Redis can allocate a fresh object and re-select the encoding; that differs from mutating an existing object in place.

### 4.5. Pitfalls When Optimizing Strings

- Do not force every value into a "number" just to get `int` encoding; preserve proper data type contracts.
- Do not optimize by splitting one JSON String into many small Strings if key metadata/TTL overhead exceeds the savings.
- A multi-MB String is not auto-sharded across Redis Cluster nodes; one key belongs to one slot.
- With **Bitfield/Bitmap**, running `SETBIT` at a very high offset can drastically lengthen the String.
- When updating a few independent fields on small profiles, a Hash listpack can save memory, at the trade-off of per-field TTL and API semantics.

## 5. Hash: listpack → hashtable and Field/Byte Thresholds

### 5.1. Why Can Small Hashes Be Cheaper Than Multiple String Keys?

Suppose an account has five attributes:

~~~text
user:42:name   = "An"
user:42:city   = "Hue"
user:42:tier   = "gold"
user:42:visits = "18"
user:42:lang   = "vi"
~~~

Storing five Redis keys incurs five keyspace entries, separate TTL/metadata, and separate allocations. If the data model allows, you can use **one Hash**:

~~~bash
redis-cli -p 6379 HSET lab:enc:user:42 \
  name An city Hue tier gold visits 18 lang vi
~~~

With small fields and values, the Hash can reside in a **listpack**, avoiding per-field pointers and overhead.

**Trade-off:** one Hash shares one key-level TTL in older versions; Redis 7.4+ adds hash field expiration capabilities with related commands/policies. Do not assume grouping fields keeps identical TTL semantics, field-level ACLs, or migration behavior. Check version and data contracts before altering schemas.

### 5.2. Listpack Conditions in Redis 7.x

Two key thresholds:

~~~conf
hash-max-listpack-entries 512
hash-max-listpack-value 64
~~~

A new Hash can typically use listpack when:

1. **The number of field-value pairs does not exceed the entries threshold**.
2. **The byte length of every field name or value does not exceed the value threshold**.

Even **one field name or value exceeding the byte limit** can cause Redis to convert the entire Hash to `hashtable`, regardless of how few fields exist.

~~~mermaid
flowchart TD
    A["HSET on new or listpack Hash"] --> B{"Field count exceeds limit?"}
    B -- "Yes" --> H["Convert to hashtable"]
    B -- "No" --> C{"Any field/value exceeds byte limit?"}
    C -- "Yes" --> H
    C -- "No" --> L["Stay listpack"]
    H --> D["Subsequent HSET/HGET keep using Hash API as usual"]
    L --> D
~~~

There is no `HSET ... ENCODING listpack` command forcing Redis to keep listpack when data disqualifies it. Never tamper with RDB/AOF internals or treat implementation details as a public API format.

### 5.3. Exceeding the Entries Threshold

Example lab Redis configured with **hash-max-listpack-entries=4**:

~~~text
HSET lab:enc:h:count f1 v1 f2 v2 f3 v3 f4 v4
OBJECT ENCODING lab:enc:h:count
-> listpack (when fields/values are short)

HSET lab:enc:h:count f5 v5
OBJECT ENCODING lab:enc:h:count
-> hashtable
~~~

**Five** is the count of distinct fields, not the number of `HSET` calls. Calling `HSET` again on existing field `f1` does not create a sixth field.

### 5.4. Exceeding Value or Field Byte Length

With lab config **hash-max-listpack-value=8**:

~~~text
HSET lab:enc:h:bytes id abc
OBJECT ENCODING lab:enc:h:bytes
-> listpack

HSET lab:enc:h:bytes description abcdefghi
OBJECT ENCODING lab:enc:h:bytes
-> hashtable (value is 9 ASCII bytes)
~~~

The field name **description** is also longer than 8 bytes, so the example above has **two reasons** triggering conversion. To isolate conversion caused strictly by **value**, use a short field name like **note**:

~~~text
HSET lab:enc:h:only-value id abc
HSET lab:enc:h:only-value note abcdefghi
-> hashtable because 9-byte value > 8
~~~

To test **field name**:

~~~text
HSET lab:enc:h:only-field verylongf v
-> hashtable because field name > 8 bytes
~~~

Separating experiments prevents misattributing the cause of conversion.

### 5.5. After Reducing Field Count, Does It Revert to listpack?

In the standard Redis 7.x Hash listpack/hashtable model:

~~~text
HSET ... f1..f5   -> converted to hashtable
HDEL ... f5       -> 4 fields left
OBJECT ENCODING ... -> usually stays hashtable
~~~

**Do not expect Redis to auto-revert `hashtable` back to `listpack` right when field count drops below the threshold**. Redis normally converts in the expansion direction once compact representation no longer fits; shrinking does not promise re-compaction back to compact form.

Changing parameters with `CONFIG SET` also does not immediately re-encode all existing Hashes to the new encoding. To re-measure on the same server, create **new lab keys** after changing config and compare.

### 5.6. Memory/CPU Trade-Off

**Listpack** saves memory for small data and has good locality; however, finding a field can require scanning the sequence of entries. When a Hash grows very large or fields/values are long, **hashtable** suits large-scale field lookups better despite higher pointer/bucket overhead.

Do not raise **hash-max-listpack-entries** from 512 to hundreds of thousands just to keep every Hash from converting. Converting an oversized structure and linear scanning can spike p99 latency. Benchmark across field count, field length, `HGET`/`HSET`/`HDEL`/`HGETALL`, and realistic concurrency.

### 5.7. Redis 8.10: Compact Hash/Template as a New Option

Starting in **Redis Open Source 8.10**, a **compact hashes** mechanism allows multiple Hashes sharing **the same set of field names** to share a field-name template, cutting repeated overhead across thousands or millions of Hashes with identical schemas.

Example:

~~~text
user:100  fields: name, country, tier, last_login
user:101  fields: name, country, tier, last_login
user:102  fields: name, country, tier, last_login
~~~

Many repeated field names offer optimization opportunities; Hashes with totally random/distinct field names may **gain nothing** and even incur template overhead.

The feature can be triggered via **HIMPORT** or opt-in auto-conversion policies:

~~~conf
# Redis 8.10+; auto-conversion parameters default to 0 (disabled).
hash-min-template-entries 3
hash-max-template-entries 20
~~~

These parameters **are illustrative only when many Hashes share a schema and Redis 8.10+ is deployed**. Never run them on Redis 7.x or blindly push to production. Under this mechanism:

- **hash-min-template-entries** sets minimum fields to consider auto-conversion on the write path.
- **hash-max-template-entries** caps maximum fields considered; 0 means no upper bound per docs.
- **hash-rdb-load-min-template-entries**, **hash-rdb-load-max-template-entries**, and **hash-rdb-load-template-disassembly-threshold** relate to conversions when loading old RDBs, distinct from `HSET` operations.
- Hashes using hash field expiration may **not be eligible for auto-conversion** per published constraints.
- A Hash converted to compact hash has **different** lifecycle/conversion conditions than a regular listpack Hash; do not assume automatic fallback to plain Hash when fields mutate.

Monitor **`INFO STATS hash_templates/hash_template_keys`**, **`INFO MEMORY used_memory_hash_templates`**, and `MEMORY USAGE` depending on version. This is an **advanced feature**, neither invalidating classic listpack thresholds nor turning Hashes into multi-key transactions.

## 6. Set: intset, listpack, and hashtable

### 6.1. Integer-Only Sets Usually Start as intset

~~~text
SADD lab:enc:set:nums 1 2 3 4
OBJECT ENCODING lab:enc:set:nums
-> usually intset
~~~

**intset** stores signed integers in a compact representation; no per-member dict entry is needed when the Set is small. Redis can use different integer widths internally inside `intset` and upgrade representation when adding an integer requiring a wider range.

Not every numeric-looking string qualifies as an integer member: e.g., **"001"** does not equal canonical **"1"**. Redis Set distinguishes members by byte/serialization semantics; never alter business IDs just to force `intset`.

### 6.2. The intset Threshold

~~~conf
set-max-intset-entries 512
~~~

For a Set of eligible integer values, once member count crosses the threshold, Redis must switch to a structure suited for larger Sets, typically **hashtable**.

Lab setting threshold to 4:

~~~text
SADD lab:enc:set:many-nums 1 2 3 4
-> intset

SADD lab:enc:set:many-nums 5
-> hashtable (exceeds lab intset limit)
~~~

Do not confuse the 512 **member** limit with maximum bytes per integer. A numeric member can need 64 bits yet still stay in `intset` if within supported range and member count stays small enough.

### 6.3. Sets with Non-Integer Strings: listpack in Redis 7.2+

Starting in **Redis 7.2**, small Sets containing string members can be stored using **listpack** when satisfying:

~~~conf
set-max-listpack-entries 128
set-max-listpack-value 64
~~~

Example:

~~~text
SADD lab:enc:set:tags red green blue
OBJECT ENCODING lab:enc:set:tags
-> listpack on Redis 7.2+ with matching thresholds
~~~

In Redis ≤7.1, Sets that are not strictly integers typically convert to **hashtable**; **do not** use Redis 7.4 results to claim Redis 6.2 supports Set listpacks.

### 6.4. From intset When Adding a Non-Integer Member

~~~text
SADD lab:enc:set:mixed 1 2
-> intset

SADD lab:enc:set:mixed admin
-> listpack or hashtable depending on Redis version/thresholds/member length
~~~

On Redis 7.2+, if the Set is small and members fit listpack limits, it can convert to **listpack**. If crossing those limits or lacking Set listpack in that version, **hashtable** is the common choice.

In Java apps, a single `SADD` adding a string role/code can convert a previously `intset` Set. That is why you should observe **actual value distributions** rather than estimating member counts alone.

### 6.5. Thresholds for Set listpack

Lab setup:

~~~conf
set-max-listpack-entries 4
set-max-listpack-value 8
~~~

When the Set reaches five distinct short strings or one member exceeds 8 bytes, Redis can convert to `hashtable`:

~~~text
SADD lab:enc:set:tags a b c d
-> listpack

SADD lab:enc:set:tags e
-> hashtable
~~~

For Sets, **duplicate members do not increase cardinality**, so re-adding `a` via `SADD` does not create a fifth element.

### 6.6. Do Not Rely on Thresholds as Business Constraints

**set-max-intset-entries** and **set-max-listpack-entries/value** do not forbid adding new members. Redis converts encodings to support larger sets. When approaching **maxmemory** or hitting allocation failures, commands can be rejected/evicted per policy, which is a separate concern.

A Set with millions of members can consume heavy RAM and make `SMEMBERS` return huge replies even after converting to `hashtable`. Use `SSCAN` for controlled iteration and monitor cardinality/processing time.

### 6.7. Do Not Treat Encoding as Proof of Element Ordering

Sets **do not guarantee iteration order** in the API contract. Listpacks store elements sequentially, yet after converting to `hashtable`, observed order can shift; applications must never depend on `SMEMBERS` order for ranking or pagination.

## 7. Sorted Set: listpack → skiplist and Hash Index

### 7.1. Why Does Sorted Set Need a Different Representation?

Sorted Set stores each **unique member** with a **score**; commands like `ZRANGE`, `ZRANK`, `ZADD`, `ZREM`, `ZSCORE`, and `ZRANGEBYSCORE` rely on maintaining order.

For small sets, Redis can use **listpack** for low metadata cost; for large sets, Redis uses a representation reported by `OBJECT ENCODING` as **skiplist**. Internally it organizes hash/index structures for member lookup alongside score/member ordering, not just a simple linked list.

### 7.2. Sorted Set listpack Thresholds

~~~conf
zset-max-listpack-entries 128
zset-max-listpack-value 64
~~~

Conditions apply to member count and member byte length. **Do not confuse the value parameter with the string length of the score representation**; score is a numeric value per Sorted Set API semantics.

Lab example setting entries=4:

~~~text
ZADD lab:enc:zset:rank 10 alice 20 bob 30 carol 40 dave
OBJECT ENCODING lab:enc:zset:rank
-> listpack

ZADD lab:enc:zset:rank 50 erin
OBJECT ENCODING lab:enc:zset:rank
-> skiplist
~~~

### 7.3. Exceeding Member Byte Limit

With **zset-max-listpack-value=8**:

~~~text
ZADD lab:enc:zset:bigmember 1 alice
-> listpack

ZADD lab:enc:zset:bigmember 2 longusername
-> skiplist
~~~

Just **one sufficiently long member** disqualifies `listpack`. Watch out for members containing emojis, Vietnamese diacritics, or UUIDs: size is measured in **bytes**, not displayed characters.

### 7.4. ZADD Updating Score Does Not Increase Cardinality

~~~text
ZADD rank 10 alice
ZADD rank 99 alice
ZCARD rank -> 1
~~~

Two `ZADD` calls on the same member only update its score without creating a new member. Conversion by entries threshold depends on **actual `ZCARD`**, not total `ZADD` events from the application.

### 7.5. Conversion Does Not Alter Ordering Contracts

After converting `listpack` → `skiplist`, Redis preserves Sorted Set score/member ordering semantics. However:

- Latency **on the command triggering conversion** can exceed normal `ZADD`s.
- RAM size can grow due to index/metadata.
- Reading many large elements still incurs scan/response/network costs.
- Do not rely on `ZREM` shrinking element count to make Redis auto-revert to `listpack`.

When a leaderboard quickly crosses thresholds and always holds tens of thousands of members, trying to keep `listpack` overly huge is usually mis-optimization. Benchmark **`ZADD`, `ZRANK`, `ZRANGE`, `ZREM`**, memory, and latency under realistic load.

## 8. List: quicklist of listpack Nodes, Not One Giant listpack

### 8.1. What Problem Does quicklist Solve?

Redis List supports `LPUSH`, `RPUSH`, `LPOP`, `RPOP`, `LRANGE`, `LTRIM`, and queue operations. Storing a List millions of elements long in **one contiguous sequence** would make mid-list inserts/deletes or reallocations expensive.

Modern Redis organizes List using **quicklist**: a linked list of nodes, each containing **a listpack** (Redis 7+; older versions may use ziplist). Thus Redis keeps nearby elements packed to save overhead while supporting fast operations at both ends.

~~~mermaid
flowchart LR
    H["Quicklist head"] --> N1["Node 1: listpack"]
    N1 --> N2["Node 2: listpack"]
    N2 --> N3["Node 3: listpack"]
    N3 --> T["Quicklist tail"]
    N1 -.-> V1["a, b, c"]
    N2 -.-> V2["d, e, f, g"]
    N3 -.-> V3["h, i"]
~~~

**OBJECT ENCODING list-key** typically returns **quicklist**, not `"listpack"`, even when the List has only a few elements. Do not expect Redis 7.4 to report top-level `listpack` on small Lists.

### 8.2. list-max-listpack-size Controls Each Node's Size

~~~conf
list-max-listpack-size -2
~~~

Parameter values fall into two groups:

| Value | Common meaning in Redis 7.x |
| --- | --- |
| **-1** | Max listpack node roughly **4 KiB** |
| **-2** | Max listpack node roughly **8 KiB** |
| **-3** | Max listpack node roughly **16 KiB** |
| **-4** | Max listpack node roughly **32 KiB** |
| **-5** | Max listpack node roughly **64 KiB** |
| **Positive value** | Limits **number of elements per node**, not bytes |

Byte sizes are practical node-sizing conventions, not promises every node strictly fits that exact byte count regardless of element length. **-2 is a common reference choice**, yet must be measured on your workload.

A List with 1,000 elements does not "convert to hashtable" above 512 like a Hash. Instead, Redis simply uses **more quicklist nodes**.

### 8.3. list-compress-depth: Compressing Middle Nodes

~~~conf
list-compress-depth 0
~~~

A value of **0** usually means **no quicklist node compression**. With positive depth, Redis can **leave that many nodes at each end uncompressed**, while middle nodes are eligible for internal compression.

Conceptual example with `depth=1`:

~~~text
[head node: uncompressed]
[middle node: compressible]
[middle node: compressible]
[tail node: uncompressed]
~~~

This can save RAM for long Lists at the cost of CPU decompression/compression when accessing middle elements. Do not set `list-compress-depth` high thinking it compresses more nodes; raising depth actually **keeps more head/tail nodes uncompressed**.

### 8.4. Trade-Offs by List Access Pattern

| Workload | Config/consideration |
| --- | --- |
| Queues mainly using `LPUSH`/`RPOP` or `RPUSH`/`LPOP` | Quicklist keeps ends efficient |
| `LRANGE` fetching entire long Lists | Returns lots of data, high CPU/network |
| `LINDEX` hitting mid-List very frequently | List depth and node compression impact latency |
| Lists with huge elements | Nodes cannot pack many elements; measure RAM/fragmentation |
| Lists holding jobs needing per-job TTL | Key-level List TTL does not give per-element TTL |
| Reliable queues needing ACK/reclaim | Consider Stream consumer groups or stateful queue designs |

Do not tune **list-max-listpack-size** while ignoring **List length, average payload, trimming, pop frequency, and p99 latency**.

## 9. Streams: Radix Tree and Internal Listpack Nodes

### 9.1. A Stream Is Not a Plain List

Redis Streams store entries by ordered IDs, supporting `XADD`, `XRANGE`, `XREAD`, `XREADGROUP`, `XACK`, `XTRIM`, and consumer groups. Redis uses a **radix tree** with **listpack**-holding nodes to organize entries by ID and manage data.

~~~text
Stream key: events:payments
  radix tree / index
     |- listpack node A: contiguous entry IDs
     |- listpack node B: contiguous entry IDs
     |- listpack node C: contiguous entry IDs
  consumer groups / PEL / related metadata
~~~

`OBJECT ENCODING` for a Stream usually returns **stream**. Having node data stored in listpacks **does not mean** `OBJECT ENCODING` returns `listpack` or uses `hash-max-listpack-entries`.

### 9.2. Stream Thresholds

~~~conf
stream-node-max-bytes 4096
stream-node-max-entries 100
~~~

These are common reference values in Redis configs; verify your actual version/config. They govern when Redis allocates a new node rather than packing more entries into the same node:

- **stream-node-max-bytes**: target/limit node size in bytes.
- **stream-node-max-entries**: target maximum entries per node.

**Not a cap on total entries in the Stream.** A Stream can hold millions of entries across many nodes; there is no "Redis stores at most 100 messages in a Stream".

A very large entry can still produce an unusually sized node; do not assume 4096 bytes is strictly the physical size of every node.

### 9.3. XTRIM and XADD MAXLEN Affect Memory Lifecycle

~~~text
XADD lab:enc:stream MAXLEN ~ 1000 * type click user u42
~~~

**MAXLEN ~** permits approximate trimming, potentially keeping slightly more than the target to efficiently drop whole nodes; trim operations can also be governed by command/version behavior.

Do not assume `XLEN` is always strictly 1000 right after this command. If an exact cap is needed, examine exact trimming semantics and CPU trade-offs. An unboundedly growing Stream keeps consuming RAM even if entries inside are packed compactly.

### 9.4. Consumer Groups Carry Their Own Overhead

When `XREADGROUP` delivers entries, Redis tracks metadata in the **Pending Entries List (PEL)** until `XACK`. Thus:

~~~text
XLEN stream = 1000
XPENDING stream group = 200
~~~

These two numbers express **retained entries** and **pending entries**; you cannot simply add/subtract them to find actual Stream RAM. PEL and group/consumer metadata require dedicated memory, often unrelated to message payload size.

If the application trims/deletes entries that are still pending, reprocessing capability can suffer. Design retention and recovery properly—do not trim merely to force `MEMORY USAGE` lower.

### 9.5. When Should stream-node-max-* Be Adjusted?

Consider only when:

- You have measured entries/node, payload size, `XADD`/`XREADGROUP` rates, and trimming.
- Data shows node overhead/CPU is the bottleneck.
- You have before/after benchmarks on a production-like dataset.
- You have rollback and monitoring for load/replication/latency.

Never set nodes to multiple MBs to "save overhead" while ignoring that trimming, replication, fork/CoW, and latency can become unpredictable.

## 10. Special Data Types Outside the Hash/ZSet Threshold Table

### 10.1. HyperLogLog: Sparse and Dense

HyperLogLog estimates cardinality within statistical error bounds. Redis uses a RAM-saving sparse representation when small enough and converts to dense representation as complexity grows. The **hll-sparse-max-bytes** parameter relates to the sparse threshold depending on version.

~~~bash
redis-cli -p 6379 PFADD lab:enc:hll user42 user43 user44
redis-cli -p 6379 PFCOUNT lab:enc:hll
redis-cli -p 6379 MEMORY USAGE lab:enc:hll
~~~

Do not substitute HLL for a Set if business logic needs exact member retrieval: `PFCOUNT` returns an estimate and HLL is not an enumerable collection of exact members.

### 10.2. Bitmap/Bitfield and String

~~~bash
redis-cli -p 6379 SETBIT lab:enc:bitmap 1024 1
redis-cli -p 6379 BITCOUNT lab:enc:bitmap
redis-cli -p 6379 TYPE lab:enc:bitmap
~~~

`TYPE` remains **string**. The String value expands to store bits at the specified offset; setting a bit at an extremely high offset in production can trigger a huge memory allocation.

### 10.3. Geospatial and Sorted Set

Redis GEO commands typically use a **Sorted Set** representation to encode coordinates. Inspecting `OBJECT ENCODING` shows ZSet encodings, not an independent `"geo"` encoding layer across versions.

### 10.4. Modules/Redis 8.x and Newer Data Types

Redis JSON, Search, Vector Sets, TimeSeries, or specialized modules use different representations and different `MEMORY USAGE` reporting. Never apply Hash/Set/ZSet threshold tables to estimate memory of a JSON index or vector index. In Redis 8.10+, compact hashes also add shared template metadata; **`MEMORY USAGE` of a key can include its allocated share of template cost per that version's accounting**.

**Section takeaway:** an internal node using listpack **does not mean Redis `TYPE` is List**; each logical type has its own encodings, thresholds, and overheads.

## 11. Conversion Thresholds: Why Is Expansion Usually "One-Way"?

### 11.1. A Single Operation Can Convert the Entire Object

Consider a Hash with `entries=4`:

~~~text
HSET key f1 v1 f2 v2 f3 v3 f4 v4
OBJECT ENCODING key -> listpack

HSET key f5 v5
OBJECT ENCODING key -> hashtable
~~~

Redis must build the new representation, migrate existing elements, and update the object. That fifth `HSET` can cost extra CPU/memory **at the instant the threshold is crossed**. This is a **latency cliff** observable when apps repeatedly grow objects near the boundary.

### 11.2. Conversion Does Not Auto-Rollback When Deleting Elements

~~~text
HDEL key f5
HLEN key -> 4
OBJECT ENCODING key -> usually stays hashtable
~~~

Redis does not necessarily convert back to `listpack` when size drops below the threshold. This avoids thrashing structures when objects oscillate around boundaries, yet means **why two keys with the same `HLEN` consume different RAM** also depends on mutation history.

Never assume a rule like "`HLEN ≤ 512` guarantees `listpack` encoding" for **all existing Hashes**; treat it solely as the condition for initially selecting/maintaining compact encoding.

### 11.3. Changing CONFIG SET Does Not Immediately Re-Encode the Whole Database

Example:

~~~text
CONFIG SET hash-max-listpack-entries 1000
~~~

On servers supporting runtime config, changes affect Redis decisions for **subsequent operations**, not instantly shrinking every large `hashtable` Hash down to `listpack`. Avoid running `CONFIG SET` directly on production to "force RAM savings" without measuring.

To compare encodings under two configs, use **an isolated test instance** or create fresh keys after changing configs with identical data and write order.

### 11.4. Not Every Encoding Has One Pair of Thresholds

| Type | Typical conditions/policies | Notes |
| --- | --- | --- |
| String | `int`/`embstr`/`raw`, byte boundary for `embstr` | No `"string-max-listpack-entries"` |
| Hash | `entries` and field/value byte lengths | One large field/value can force conversion |
| Set | Integer member count; string entries/value in 7.2+ | Cardinality differs from `SADD` call count |
| ZSet | Member count and member bytes | Score updates do not increase cardinality |
| List | Size **per quicklist node** and compression depth | Long Lists do not convert to `hashtable` |
| Stream | Splitting thresholds for **radix/listpack nodes** | Does not limit total `XLEN` |
| Compact Hash 8.10 | Field-set template and opt-in parameters | Dedicated conversion rules and memory accounting |

### 11.5. Notes on Binary, Unicode, and Versions

The `"64"` in **hash-max-listpack-value** or **zset-max-listpack-value** means **64 bytes** of a member/field/value, not 64 Unicode characters. If Java uses UTF-8, accented Vietnamese characters can take more than one byte; emojis take even more.

Different serializers can emit binary payloads longer than the logical string, crossing thresholds earlier. To explain unexpected conversions, inspect **actual wire bytes sent by the client**, not just logged Java strings.

## 12. Practical Observation: TYPE, OBJECT ENCODING, and MEMORY USAGE

### 12.1. Three Questions Require Three Command Groups

| Question | Command | Example result |
| --- | --- | --- |
| What logical type is the key? | **TYPE key** | hash, list, string |
| How is Redis encoding the value? | **OBJECT ENCODING key** | listpack, hashtable, quicklist |
| How many bytes do key & value cost per Redis estimate? | **MEMORY USAGE key** | an integer byte count |
| How many members/fields exist? | **HLEN, SCARD, ZCARD, LLEN, XLEN** | element count |
| How much TTL remains? | **TTL/PTTL key** | time or sentinel |
| How is whole Redis using memory? | **INFO memory**, **MEMORY STATS** | allocator/RSS/overhead |

Example:

~~~bash
redis-cli -p 6379 TYPE lab:enc:user:42
redis-cli -p 6379 OBJECT ENCODING lab:enc:user:42
redis-cli -p 6379 MEMORY USAGE lab:enc:user:42
redis-cli -p 6379 HLEN lab:enc:user:42
redis-cli -p 6379 TTL lab:enc:user:42
~~~

**OBJECT ENCODING** returns null/nil if the key does not exist. Do not treat null as a special encoding or conclude Redis optimized `hashtable` to null; the key may have expired, been `DEL`'d, or been evicted.

### 12.2. MEMORY USAGE Includes Overhead, Not Just Payload

`MEMORY USAGE` estimates memory for key/value plus associated administrative costs as measured by your Redis version. Two Strings with identical payload lengths yet different encodings/allocators can report different `MEMORY USAGE`.

Do not mechanically multiply one lab key's result by one million and claim it is exact production RAM:

- Hashtable costs as size grows may not be strictly linear at every point.
- Allocators bucket size classes and exhibit fragmentation.
- TTLs, Redis key names, encodings, modules, tracking, and replica buffers alter totals.
- Redis versions/architectures and allocation strategies differ.

Gather a **MEMORY USAGE distribution from representative samples**, measure whole-node stats, and reserve headroom.

### 12.3. MEMORY USAGE SAMPLES for Container Types

~~~bash
# Sample 5 nested elements (default).
redis-cli -p 6379 MEMORY USAGE lab:enc:user:42

# For sampling-supported types, SAMPLES 0 traverses all nested values.
redis-cli -p 6379 MEMORY USAGE lab:enc:user:42 SAMPLES 0
~~~

For aggregate types, Redis can sample internal elements and extrapolate totals. **SAMPLES 0** inspects all nested values for a more accurate Redis estimate, yet can consume heavy CPU on huge keys. **Do not scan all keys with `SAMPLES 0` during production peak hours**.

### 12.4. INFO memory and the Difference Between used_memory and RSS

~~~bash
redis-cli -p 6379 INFO memory
redis-cli -p 6379 MEMORY STATS
redis-cli -p 6379 MEMORY DOCTOR
~~~

Commonly seen metrics:

| Metric name | Meaning |
| --- | --- |
| **used_memory** | Memory allocated by Redis via allocator |
| **used_memory_rss** | Resident memory recorded by OS for the process |
| **used_memory_peak** | Highest allocation recorded |
| **used_memory_overhead** | Metadata/overhead costs per Redis |
| **used_memory_dataset** | Dataset portion as classified by Redis |
| **mem_fragmentation_ratio** | Ratio reflecting RSS vs. memory gap; interpret carefully |
| **allocator_frag_ratio/bytes** | Fragmentation signals inside allocator |
| **allocator_rss_ratio/bytes** | Gap related to allocator active/resident |

For instance, if a server once held 8 GiB of data and deleted down to 3 GiB, **used_memory** can drop while **used_memory_rss** stays high because the allocator holds pages for reuse. Therefore:

~~~text
High RSS after DEL
    != Redis definitely still holds 8 GiB of live keys
    != definitely a memory leak
    != proof that encoding is hashtable
~~~

Inspect peak memory, allocator stats, memory churn, fork children, page cache, and OS allocation. Do not restart Redis just to "reclaim RAM" without weighing persistence, failover, cache warm-up, and availability.

### 12.5. Using redis-cli --bigkeys and --memkeys Properly

Some `redis-cli` versions support modes:

~~~bash
redis-cli -p 6379 --bigkeys
redis-cli -p 6379 --memkeys
~~~

They can use **SCAN** to hunt for large/memory-heavy keys, yet still issue **many requests** and consume resources on large datasets. Syntax/support depends on CLI version. Never use **KEYS \*** in production just to sample encodings, as it loads the main thread.

Safer observation plan:

1. Sample a few keys from known schemas, avoiding exposing sensitive data.
2. Record **TYPE, HLEN/SCARD/ZCARD/LLEN/XLEN, MEMORY USAGE, OBJECT ENCODING**.
3. Group by version/TTL/bytes and compare p50/p95/p99 sizes.
4. Expand sampling only after assessing CPU and network impact.
5. Never run `CONFIG SET`/`FLUSHALL`/`DEBUG OBJECT` in production to debug encodings.

### 12.6. Metrics Must Be Tracked Over Time, Not Once

`OBJECT ENCODING` of a key can change between two observations if:

- A writer adds a field/member crossing a threshold.
- The old key expired/evicted and was recreated fresh.
- `RESTORE`/RDB import created an object under active version/settings.
- The application changed serialization or stored longer payloads.

A single `MEMORY USAGE` snapshot does not prove memory stability. Combine key creation/deletion rates over time, average sizes, DB keyspace, cache hit ratio, evictions, fragmentation, and latency.

## 13. Encoding Differs from maxmemory, Eviction, and Expiration

### 13.1. Three Different Questions

**Encoding:** How does Redis represent **an existing value**?

**Eviction:** Which keys is Redis allowed to **remove** under `maxmemory` pressure?

**Expiration:** When a key has a **TTL**, how does Redis handle its deadline?

~~~mermaid
flowchart TD
    A["Redis holds key/value in RAM"] --> B["Encoding: listpack, hashtable, raw ..."]
    A --> C["TTL: is key expired or still valid?"]
    A --> D["maxmemory-policy: evict keys when short on memory?"]
    B --> E["Changes footprint and CPU"]
    C --> F["Key can disappear via expiration"]
    D --> G["Key can be evicted or write rejected"]
~~~

A Hash converting `listpack` → `hashtable` **is not an eviction event**; it remains the same key if the operation succeeds. A key being evicted/expired **is not an encoding conversion** — the key ceases to exist.

### 13.2. maxmemory Is an Instance/Node-Level Limit

~~~conf
maxmemory 512mb
maxmemory-policy allkeys-lru
~~~

This is strictly an **illustrative config for a cache lab**, not a default recommendation. When exceeding the `maxmemory` budget, Redis can evict or reject memory-increasing commands per policy.

**`maxmemory` is not an absolute cap on whole-machine RSS**. There are also client/replication buffers, allocator fragmentation, fork/CoW, modules, and OS overhead. A node with `maxmemory=512 MB` in a 512 MB RAM-limited container can still hit OOM without headroom.

### 13.3. Several Common maxmemory-policy Options

| Policy | General behavior | Points to remember |
| --- | --- | --- |
| **noeviction** | Does not evict keys to free memory; writes may be rejected when out of budget | Fits self-managed capacity, yet can cause write errors |
| **allkeys-lru** | Picks least recently used keys (approximate LRU) across entire keyspace | Commonly suits caches |
| **allkeys-lfu** | Picks by access frequency (approximate LFU) | Requires evaluating workload and LFU params |
| **allkeys-random** | Picks randomly across entire keyspace | Does not optimize locality |
| **volatile-lru** | Evaluates only keys with expiration | May lack candidates if TTLs aren't set |
| **volatile-ttl** | Prioritizes soonest-expiring TTL among keys with TTL | Does not replace business TTL strategy |

Redis also has other variants, and newer versions may add eviction policies. Check **CONFIG GET maxmemory-policy** on your Redis version/managed provider; do not treat this table as an immutable exhaustive list.

### 13.4. Compact Encoding Delays Memory Pressure, Without Eliminating Eviction Needs

If one million small Hashes switch to `listpack` saving significant RAM, `used_memory`/`maxmemory` drops and Redis may need to evict fewer keys. However:

- As Hashes grow and convert to `hashtable`, footprint can climb fast.
- Cache hit ratio, TTLs, and which keys are evicted determine cache effectiveness.
- If one hot key is huge, compact encoding will not make Redis split it across Cluster primaries.
- Saving RAM can trade off for higher CPU, hurting latency even if evictions fall.

Evaluate **`mem_saved`, throughput, p95/p99, CPU, eviction rate, cache hit ratio, and recovery time** instead of looking at `used_memory` alone.

### 13.5. When Redis Returns OOM, Do Not "Just Raise Listpack Thresholds"

Errors like:

~~~text
OOM command not allowed when used memory > 'maxmemory'
~~~

can happen because the node exhausted its budget or lacked eviction-eligible keys, not necessarily because Hashes use `hashtable`. Analysis steps:

1. Confirm `maxmemory`/policy, memory metrics, and `evicted_keys`.
2. Identify large key types, key creation rates, and TTLs.
3. Check for workloads growing structures unboundedly (`SMEMBERS`/Stream/`XADD`/many-field Hashes).
4. Evaluate memory fragmentation, buffers, and Redis version.
5. Only afterward consider schema/encoding tuning or capacity increases.

Do not switch **noeviction** to `allkeys-lru` on a Redis holding critical business data just to silence errors temporarily; that policy can delete keys the application expects to persist.

### 13.6. Replication/Persistence Also Consume RAM

RDB `BGSAVE` and AOF rewrite can fork children, causing **copy-on-write** during heavy Redis writes. Replica lag can swell replication buffers. Raising thresholds to keep very large listpacks can alter CPU/CoW during snapshots/replication.

Each Redis Cluster primary has its own `maxmemory`, key distribution, and workload. Do not divide total Cluster RAM by node count and assume keys sharing hash tags balance themselves.

### 13.7. TTL Does Not Apply Per Hash Field Unless Supported by Dedicated Features

In the classic Hash model, **EXPIRE key** sets TTL for the entire Redis key, not per field; Redis 7.4+ adds hash-field expiration commands in supported cases. If leveraging Hash listpacks to pack multiple independent sessions/cache objects into one key, redesign expiration/eviction policies:

- Evicting one key deletes **all packed fields** inside.
- Key-level outer TTL may not match individual object lifetimes.
- Newer-version field expiration has its own constraints; do not assume identical API behavior across all Redis services.

Do not cut overhead by bundling unrelated objects into one Hash at the cost of losing independent per-object eviction/expiration.

## 14. Practice: Reproducing Encoding Conversions on a Lab Redis

### 14.1. Preparing an Isolated Environment and Matching Version

The lab uses **Redis Open Source 7.4** in Docker to have `listpack` for Hash/ZSet/Set and stable threshold parameters for examples. Another Redis version may differ in encoding names/defaults. Commands run in **Bash, WSL, or a compatible shell**; in PowerShell, quoting/escaping or line continuations differ.

Use only **`lab:enc:`** keys and a dedicated container; never run **CONFIG SET**, **FLUSHALL**, **KEYS \***, or bulk-write scripts in production.

Goals:

1. Lower thresholds strictly inside the lab container so crossing them takes just 5 fields/members.
2. Read `TYPE`, `OBJECT ENCODING`, and `MEMORY USAGE` **before and after** operations.
3. Verify Redis preserves API/values after conversion.
4. Distinguish conversions by entries, byte length, and numeric integrity.
5. Never extrapolate a tiny experiment's numbers into production SLAs.

### 14.2. Start a Dedicated Redis at localhost:6386

~~~bash
# Only execute if container name and port 6386 are unused.
docker run -d --name lab-redis-enc \
  -p 127.0.0.1:6386:6379 \
  redis:7.4 redis-server \
  --save "" --appendonly no \
  --hash-max-listpack-entries 4 \
  --hash-max-listpack-value 8 \
  --zset-max-listpack-entries 4 \
  --zset-max-listpack-value 8 \
  --set-max-intset-entries 4 \
  --set-max-listpack-entries 4 \
  --set-max-listpack-value 8 \
  --list-max-listpack-size -2 \
  --list-compress-depth 0 \
  --stream-node-max-bytes 4096 \
  --stream-node-max-entries 100
~~~

The container mounts no persistent volume; it is a disposable test instance removable after the lesson. **Do not launch on a shared host and accidentally collide with real Redis**. Ports 6386/6379 are examples, not fixed Redis requirements.

Check version/config:

~~~bash
docker exec lab-redis-enc redis-cli PING
docker exec lab-redis-enc redis-cli INFO server
docker exec lab-redis-enc redis-cli CONFIG GET hash-max-listpack-entries
docker exec lab-redis-enc redis-cli CONFIG GET hash-max-listpack-value
docker exec lab-redis-enc redis-cli CONFIG GET zset-max-listpack-entries
docker exec lab-redis-enc redis-cli CONFIG GET set-max-listpack-entries
docker exec lab-redis-enc redis-cli CONFIG GET set-max-intset-entries
~~~

Expect `PING` to return `PONG`, Redis 7.4 version, and lab thresholds at 4/8. Otherwise inspect container logs and actual image rather than continuing with output from another endpoint.

### 14.3. String: int, embstr, raw

~~~bash
docker exec lab-redis-enc redis-cli SET lab:enc:string:int 123
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:string:int

docker exec lab-redis-enc redis-cli SET lab:enc:string:small abc
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:string:small

docker exec lab-redis-enc redis-cli SET lab:enc:string:large abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:string:large
~~~

Expected on a standard Redis 7.4 lab:

| Key | Commonly seen encoding | Cause |
| --- | --- | --- |
| **lab:enc:string:int** | int | Value `123` uses integer representation |
| **lab:enc:string:small** | embstr | Short ASCII string |
| **lab:enc:string:large** | raw | ASCII string longer than `embstr` threshold |

Observe changes on `APPEND`:

~~~bash
docker exec lab-redis-enc redis-cli APPEND lab:enc:string:small def
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:string:small
docker exec lab-redis-enc redis-cli GET lab:enc:string:small
~~~

Encoding may switch to **raw**, while the value must remain **`abcdef`**. Do not assume the data type changed just because encoding changed.

### 14.4. Hash Exceeding Entries Threshold

~~~bash
docker exec lab-redis-enc redis-cli HSET lab:enc:hash:count f1 v1 f2 v2 f3 v3 f4 v4
docker exec lab-redis-enc redis-cli TYPE lab:enc:hash:count
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:hash:count
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:hash:count

docker exec lab-redis-enc redis-cli HSET lab:enc:hash:count f5 v5
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:hash:count
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:hash:count
docker exec lab-redis-enc redis-cli HLEN lab:enc:hash:count
docker exec lab-redis-enc redis-cli HGET lab:enc:hash:count f1
~~~

Expected:

~~~text
Before f5: TYPE hash, encoding listpack, HLEN 4.
After f5:  TYPE hash, encoding hashtable, HLEN 5.
HGET f1:   v1, contents preserved accurately.
~~~

**MEMORY USAGE** may rise after conversion, yet do not assert a fixed byte number because allocator, version, and key length affect results.

Try deleting the fifth field:

~~~bash
docker exec lab-redis-enc redis-cli HDEL lab:enc:hash:count f5
docker exec lab-redis-enc redis-cli HLEN lab:enc:hash:count
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:hash:count
~~~

Observe that Redis normally **does not auto-convert back** to `listpack` after `HDEL`. This directly proves the same `HLEN` does not imply the same encoding.

### 14.5. Hash Exceeding Value Byte Length Threshold

~~~bash
docker exec lab-redis-enc redis-cli HSET lab:enc:hash:bytes id abc
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:hash:bytes

docker exec lab-redis-enc redis-cli HSET lab:enc:hash:bytes note abcdefghi
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:hash:bytes
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:hash:bytes
~~~

Here **note** is under 8 bytes while **abcdefghi** is 9 ASCII bytes, isolating the conversion cause as **`value > hash-max-listpack-value=8`**.

### 14.6. Integer-Only Set: intset → hashtable

~~~bash
docker exec lab-redis-enc redis-cli SADD lab:enc:set:int 1 2 3 4
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:set:int
docker exec lab-redis-enc redis-cli SCARD lab:enc:set:int

docker exec lab-redis-enc redis-cli SADD lab:enc:set:int 5
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:set:int
docker exec lab-redis-enc redis-cli SCARD lab:enc:set:int
~~~

Because **set-max-intset-entries=4**, adding the fifth integer member normally converts the Set from `intset` to `hashtable`.

### 14.7. String Set: listpack → hashtable

~~~bash
docker exec lab-redis-enc redis-cli SADD lab:enc:set:strings red blue green gold
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:set:strings
docker exec lab-redis-enc redis-cli SCARD lab:enc:set:strings

docker exec lab-redis-enc redis-cli SADD lab:enc:set:strings black
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:set:strings
~~~

Initial members are under 8 bytes and count is 4, so on Redis 7.4 lab it normally uses `listpack`; the fifth member exceeds the allowed `listpack` count and converts to `hashtable`.

Try a mixed Set:

~~~bash
docker exec lab-redis-enc redis-cli SADD lab:enc:set:mixed 1 2
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:set:mixed
docker exec lab-redis-enc redis-cli SADD lab:enc:set:mixed admin
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:set:mixed
~~~

Expect to observe **`intset` → `listpack`** as the Set becomes mixed yet stays small enough on Redis 7.4.

### 14.8. Sorted Set: listpack → skiplist

~~~bash
docker exec lab-redis-enc redis-cli ZADD lab:enc:zset 10 alice 20 bob 30 carol 40 dave
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:zset
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:zset

docker exec lab-redis-enc redis-cli ZADD lab:enc:zset 50 erin
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:zset
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:zset
docker exec lab-redis-enc redis-cli ZRANGE lab:enc:zset 0 -1 WITHSCORES
~~~

Expect **listpack → skiplist** at `ZCARD=5`. `ZRANGE` order must remain sorted by score, unaffected by encoding conversion.

### 14.9. List and Stream Keep Dedicated Top-Level Encodings

~~~bash
docker exec lab-redis-enc redis-cli RPUSH lab:enc:list a b c d e f g h
docker exec lab-redis-enc redis-cli TYPE lab:enc:list
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:list
docker exec lab-redis-enc redis-cli LLEN lab:enc:list

docker exec lab-redis-enc redis-cli XADD lab:enc:stream '*' eventId e1 type created
docker exec lab-redis-enc redis-cli XADD lab:enc:stream '*' eventId e2 type updated
docker exec lab-redis-enc redis-cli TYPE lab:enc:stream
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:stream
docker exec lab-redis-enc redis-cli XLEN lab:enc:stream
~~~

Expect **List → quicklist**, **Stream → stream**, even though internal nodes use `listpack`. These commands do not illustrate a List converting from top-level `listpack` to `quicklist`; `quicklist` is already the normal top-level representation.

### 14.10. Measuring Lab Memory Metrics

~~~bash
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:hash:count
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:set:strings
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:zset SAMPLES 0
docker exec lab-redis-enc redis-cli INFO memory
docker exec lab-redis-enc redis-cli MEMORY STATS
~~~

Record results in the table:

| Key | TYPE | ENCODING before | ENCODING after | Cardinality | MEMORY before/after |
| --- | --- | --- | --- | ---: | --- |
| lab:enc:hash:count | hash | listpack | hashtable | 4 → 5 → 4 | Measure in practice |
| lab:enc:set:int | set | intset | hashtable | 4 → 5 | Measure in practice |
| lab:enc:set:strings | set | listpack | hashtable | 4 → 5 | Measure in practice |
| lab:enc:zset | zset | listpack | skiplist | 4 → 5 | Measure in practice |
| lab:enc:list | list | quicklist | quicklist | 8 | Measure in practice |
| lab:enc:stream | stream | stream | stream | 2 | Measure in practice |

Do not compare **just one run with a few keys** and conclude `listpack` is always 10x cheaper; key name costs, allocator size classes, and per-instance overhead dominate tiny datasets.

### 14.11. Clean Up Only the Lab Container

~~~bash
# Only delete the container created by this lesson, once no data needs to be kept.
docker rm -f lab-redis-enc
~~~

Do not run this if **`lab-redis-enc`** is owned by someone else. Never run `FLUSHALL` on a shared Redis or delete any production volumes.

### 14.12. What Do Lab Results Prove?

| Observation | Valid conclusion | Cannot be inferred |
| --- | --- | --- |
| Fifth `HSET` produces `hashtable` | Entries threshold works under lab config | Production also has threshold 4 |
| One long value forces Hash conversion | Byte size matters | Every Vietnamese value has 1 byte per char |
| Mixed Set becomes `listpack` | Redis 7.2+ has this encoding | Redis 6.2 supports Set `listpack` |
| `HDEL` does not revert to `listpack` | Encoding cannot be inferred from `HLEN` alone | Redis never re-encodes in any context |
| `MEMORY USAGE` increases | Key footprint rose under test conditions | Whole-process RAM RSS rose by the exact same bytes |
| List stays `quicklist` | `listpack` nodes sit inside `quicklist` | List has only one node or memory stays tiny forever |
| Stream stays `stream` | Top-level encoding unchanged | Stream has no node overhead/PEL |

## 15. Java Lettuce: Inspecting Encodings Without Interfering with Implementation

### 15.1. Java Apps Use Redis APIs, Not Manual Encoding Selection

In Java with Lettuce, sync and async APIs send Hash/Set/ZSet commands as normal. Redis selects the encoding automatically when creating or updating objects:

~~~text
Java RedisCommands.hset("profile:42", field, value)
    -> Redis HSET processes data
    -> Redis selects listpack/hashtable per state and config
~~~

**There is no `RedisObjectEncoding` attribute on Java entities** forcing Redis to use `listpack` in every case. If business code behaves differently once a Hash becomes `hashtable`, that design relies on an unstable implementation detail.

### 15.2. Java Lettuce Example Measuring Hash Conversion

This snippet runs against the lab Redis container at **127.0.0.1:6386** created in Section 14, using Lettuce supporting Redis key/server commands. It touches only one lab key:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisEncodingObservation {
    private static final String KEY = "lab:enc:java:hash";

    private RedisEncodingObservation() {}

    private static void report(RedisCommands<String, String> redis,
                               String phase) {
        String encoding = redis.objectEncoding(KEY);
        Long memoryBytes = redis.memoryUsage(KEY);
        Long fields = redis.hlen(KEY);

        System.out.printf(
                "%s: fields=%s encoding=%s memory=%s bytes%n",
                phase, fields, encoding, memoryBytes);
    }

    public static void main(String[] args) {
        RedisClient client = RedisClient.create(
                "redis://127.0.0.1:6386");
        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            redis.del(KEY); // Delete only this demo's dedicated key.
            redis.hset(KEY, "f1", "v1");
            redis.hset(KEY, "f2", "v2");
            redis.hset(KEY, "f3", "v3");
            redis.hset(KEY, "f4", "v4");
            report(redis, "before");

            // lab redis.conf: hash-max-listpack-entries = 4
            redis.hset(KEY, "f5", "v5");
            report(redis, "after adding f5");

            redis.hdel(KEY, "f5");
            report(redis, "after removing f5");

            System.out.println("f1=" + redis.hget(KEY, "f1"));
            redis.del(KEY);
        } finally {
            client.shutdown();
        }
    }
}
~~~

In a properly configured lab, phases typically output:

~~~text
before:            4 fields, listpack
after adding f5:   5 fields, hashtable
after removing f5: 4 fields, hashtable (usually does not auto-revert)
~~~

Actual **memory bytes** must be read from a live Redis, never hardcoded. The example uses `objectEncoding` and `memoryUsage` available in modern Lettuce lines; check your version's APIs before applying to older versions/drivers. **Do not run Gradle or alter project dependencies just to execute a knowledge snippet**.

### 15.3. Serialization Can Change Outcomes

In code:

~~~java
redis.hset("lab:enc:java:hash", "f1", "v1");
~~~

when the connection uses a String codec, Redis receives bytes of those field/value names. Yet if a framework wraps a JSON, JDK serialization, or custom binary serializer:

~~~text
Logical value: "An"
Actual bytes: may exceed plain UTF-8 "An"
~~~

It can cross **hash-max-listpack-value** sooner than expected. When optimizing memory, check actual wire formats and serialized byte sizes.

Do not inspect Redis encodings to fix a Java **`ClassCastException`**: Redis encoding is server-internal, while deserialization errors belong to application codecs and schemas.

### 15.4. Sampling in Instrumentation Apps

A staging instrumentation tool might record:

~~~text
sampledKeySchema = "profile:*"
logicalType      = hash
fields           = HLEN(key)
encoding         = OBJECT ENCODING(key)
memoryBytes      = MEMORY USAGE(key)
redisVersion     = INFO server
node             = cluster primary/shard
~~~

Notes:

- Never scan entire databases with `KEYS` inside user requests.
- Never call `MEMORY USAGE SAMPLES 0` across millions of keys on the p99 path.
- Never expose key names holding emails/tokens or sensitive values in metric labels.
- In Redis Cluster, queries must route to the node **actually owning the key**.
- Collect percentiles/distributions across a schema, not just one sample key.

### 15.5. Do Not Unconditionally Switch Data Types to Optimize

A three-field Java entity could be stored as:

~~~text
1) JSON String:
   SET profile:42 '{"name":"An","city":"Hue","visits":18}'

2) Hash:
   HSET profile:42 name An city Hue visits 18
~~~

Hash listpack can use RAM more efficiently and `HSET` updates one field conveniently. Yet JSON String can simplify cache-aside/serialization, whole-object reads, and schema migrations. Choose based on workload:

- Are whole objects read often, or individual fields mutated frequently?
- Are per-field TTLs/ACLs needed, or must specific fields expire separately?
- What are the average/p95 field/value lengths?
- How do network/serializer CPU/latency compare?
- Does it fit database consistency, transactions, and cluster hash slots?

**Encoding is one factor in data design, not the sole factor.**

### 15.6. Beware Hash Tags When Using Redis Cluster

Redis Cluster maps **each key** to a hash slot by key name. A large Hash with thousands of fields is still **one Redis key** in **one slot/one primary**, whether fields are encoded as `listpack` or `hashtable`.

If an ultra-hot tenant is packed into one Hash:

~~~text
tenant:{huge}:users  -> millions of fields and hundreds of thousands of HGET/s
~~~

changing `hash-max-listpack-entries` **will not** distribute that key across multiple primaries. You need key partitioning, hot-key handling, or a different data store to scale out.

## 16. Tuning Strategy: Measure Before Changing Thresholds

### 16.1. Tuning Goals Must Be Defined

Suppose the business wants:

~~~text
Reduce used_memory_dataset by 20%
Keep HGET/HSET p99 within SLO
Do not raise timeout rate
Avoid primary/replica OOM during BGSAVE
Maintain RPO/RTO and successful backups
~~~

These are **hypothetical goals**, not outcomes promised by raising listpack thresholds. A good change must pass these criteria under realistic workload testing.

### 16.2. Analyze Data First

Collect a representative sample:

| Characteristic | How to measure | Why needed |
| --- | --- | --- |
| `HLEN`/`SCARD`/`ZCARD` p50/p95/p99 | Cardinality per key schema | Know how many keys sit near thresholds |
| Max byte length of field/value/member | Producer instrumentation or data sampling | Spot a single long field forcing conversion |
| `MEMORY USAGE`/key | Sample matching workload | Estimate potential savings |
| `OBJECT ENCODING` distribution | Sample per schema | Know how many keys use `listpack`/`hashtable` |
| `HGET`/`HSET`/`ZADD` p95/p99 latency | App metrics and benchmarks | Detect latency cliffs |
| Server CPU and eviction rate | `INFO`/metrics | Measure indirect impact |
| `used_memory_rss`, `allocator_frag_bytes` | `INFO memory`/`MEMORY STATS` | Separate dataset from fragmentation |
| Fork/CoW and AOF rewrite | `INFO persistence` / OS | Verify durability headroom |

If 95% of Hashes have only 10 short fields, raising `hash-max-listpack-entries` from 512 to 1024 **may change almost nothing**. If 60% of Hashes sit around 600 fields, raising the threshold can cut RAM yet raise CPU on `HGET`/`HSET`.

### 16.3. Meaningful A/B Testing

A disciplined workflow:

1. Hold **Redis version/allocator/CPU/RAM/OS** identical for A and B.
2. Load identical data and replay **identical write order**.
3. A uses current thresholds; B uses one new threshold level.
4. Measure `used_memory`/RSS, encoding distribution, throughput, CPU, and p50/p95/p99 latency.
5. Test both **write paths at conversion boundaries** and read paths at steady size.
6. Run long enough to trigger TTL expiration, eviction, AOF/RDB persistence, and expected traffic peaks.
7. Verify value correctness post-conversion, not just RAM levels.
8. Deploy canary with approved rollback; monitor keys created after applying.

Never compare a Redis 6.2 instance using `ziplist` against a Redis 8.10 instance using compact hashes and attribute the entire difference to a single parameter.

### 16.4. Basic Trade-Off Model

Let:

- \(M_c\): average memory per key using compact encoding.
- \(M_g\): average memory using general-purpose encoding.
- \(K\): number of similar keys retained.
- \(C\): additional CPU/latency cost incurred by compact encoding.

Estimated memory benefit:

\[
\Delta M \approx K(M_g-M_c).
\]

Hypothetical example:

~~~text
K = 2,000,000 Hashes
M_g = 400 bytes/key
M_c = 240 bytes/key
=> saves roughly 320,000,000 bytes (~305 MiB)
~~~

**This is an illustration**, not benchmark results from your Redis. If \(C\) doubles p99 or saturates Redis CPU, saving 305 MiB may be worse than adding RAM.

### 16.5. Tuning Moves That Often Backfire

| Intention | Risk |
| --- | --- |
| Raising `hash-max-listpack-entries` very high | `HGET`/`HSET` on linear structure eats CPU, conversion spikes |
| Raising `zset-max-listpack-entries` very high | `ZADD`/`ZRANGE` on large ZSets can slow down before conversion |
| Raising `set-max-listpack-entries/value` unchecked | `SADD`/`SISMEMBER` on huge listpacks incurs scan cost |
| Making list nodes 64 KiB | Mid-List ops, reallocation/compression, and latency can climb |
| Compressing too many quicklist nodes | Increases decompression CPU on the read path |
| Making `stream-node-max-bytes` huge | Trimming and handling giant nodes can destabilize latency |
| Packing millions of independent entities into one Hash | Loses per-entity eviction/TTL, creates a hot key |
| Disabling `maxmemory` eviction just to retain cache | App may hit OOM once budget runs out |
| Enabling Redis 8.10 compact Hash on dynamic schemas | Template overhead, churn, misses RAM targets |

### 16.6. Tuning One Redis Node Does Not Apply Cluster-Wide Automatically

In Cluster, each primary (and its replicas) has its own config/version depending on deployment. You must:

- Check **the right node**, role, and config.
- Plan rolling changes/upgrades and verify replication/persistence compatibility.
- Monitor memory/CPU per shard, avoiding hot nodes.
- Avoid auto-resizing/resharding mid-benchmark when needing controlled comparisons.
- Keep rollback and backup/restore plans ready.

Never take one `MEMORY USAGE` reading on primary A to conclude effectiveness on primary B if versions, data distributions, or hot-key profiles differ.

## 17. Troubleshooting, Checklist, and Self-Assessment Exercises

### 17.1. Common Operational Scenarios Table

| Symptom | Hypothesis | Check before acting |
| --- | --- | --- |
| Small Hash shows `OBJECT ENCODING=hashtable` | Once crossed threshold, had long field, or created under older version/config | `HLEN`, field/value lengths, mutation history, and Redis version |
| 500-field Hash still uses `listpack` | Entries threshold ≥500; all fields/values are short | `CONFIG GET hash-max-listpack-*`, measure p99 `HGET` |
| 2-field Hash uses `hashtable` | One field name/value exceeds byte limit | Check actual serialized bytes |
| Hash after `HDEL` stays `hashtable` | Does not auto-downconvert when shrinking | Do not treat as a memory leak |
| Non-int string Set shows `encoding=listpack` | Redis ≥7.2 supports Set `listpack` | `INFO server` and `CONFIG GET set-max-listpack-*` |
| Integer-only Set shows `encoding=hashtable` | Exceeded `set-max-intset-entries` or previously changed representation | `SCARD`, `SADD` history, config |
| ZSet switches to `skiplist` after `ZADD` | Exceeded member count or member byte length | `ZCARD`, max member bytes, config |
| Short List reports `quicklist` instead of `listpack` | `quicklist` is the top-level container | Check `TYPE`, `LLEN`; not a bug |
| Stream reports `stream` instead of `listpack` | `listpack` nodes live inside the radix tree | Check `XLEN`, `INFO memory`, retention |
| `used_memory` drops after `DEL` yet RSS stays high | Allocator retains pages, fragmentation/peak footprint | `INFO memory`, allocator stats, `used_memory_peak` |
| p99 `HSET` spikes when 513th field arrives | Hash crossed conversion threshold on write path | Benchmark 512→513 in version-matched lab |
| p99 `HGET` climbs after raising threshold | Kept oversized `listpack`, linear scanning | Measure `HGET` vs. `HLEN` p95/p99, compare against `hashtable` |
| One primary OOMs while Cluster still has spare RAM | Hot key/slot or skewed key distribution | Per-node memory/QPS, hash slots, `maxmemory` |
| Many keys vanish near `maxmemory` | Eviction/expiration, not encoding auto-deleting keys | `INFO stats evicted_keys`, TTL, policy |
| `MEMORY USAGE` in Redis 8.10 differs from expectation | Compact hash shares field-name templates or allocator differs | `INFO STATS/MEMORY`, version, template metrics |
| `HGET` returns `WRONGTYPE` | Key overwritten with another type | `TYPE`, writer apps, race/overwrite |
| `OBJECT ENCODING` returns null | Key did not exist at read time | `EXISTS`/`TTL`, key migration, eviction, verify endpoint |
| Cluster client cannot read encoding | Routed to wrong node, `MOVED`/`ASK`/ACL | Cluster-aware client, slot map, permissions |
| `CONFIG GET` rejected | ACL/managed restrictions | Observe via authorized permissions/configs |

### 17.2. Distinguishing "Saving RAM" from "Increasing Capacity"

An encoding optimization meets its goal when:

- **Measured RAM truly drops** for the same useful data volume.
- **CPU and p95/p99** do not breach service limits.
- Timeout rates or unintended Redis OOM/eviction rates do not rise.
- Configurations persist properly across restarts/deployments.
- Replication/persistence/backups stay within resource headroom.
- TTL, idempotency, tenant isolation, and hot-slot behavior remain intact.

Avoid declaring "optimization succeeded" merely because one Hash's `OBJECT ENCODING` flipped from `hashtable` to `listpack` in a lab. You may have accidentally dropped fields, altered payloads, or stripped TTL keys needed by the real workload.

### 17.3. Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| "`TYPE hash` means Redis always uses `hashtable`." | Small Hashes can use `listpack`/other encodings depending on version. |
| "`OBJECT ENCODING` is a permanently stable public data type." | It is an implementation detail that can change across releases. |
| "`listpack` always means gzip compression." | Listpack saves overhead via contiguous encoding, distinct from payload compression. |
| "44 Unicode characters are always `embstr`." | String thresholds depend on **bytes** and implementation. |
| "A Hash under 512 fields is definitely `listpack`." | One long field/value or conversion history can still leave it `hashtable`. |
| "`HDEL` below the threshold shrinks a Hash back to `listpack`." | No such automatic downconversion guarantee exists. |
| "String Sets cannot use compact encoding." | Redis 7.2+ supports Set `listpack` when eligible. |
| "Adding the same member via `SADD` multiple times raises `SCARD`." | Sets hold distinct members only. |
| "Updating a score with `ZADD` raises `ZCARD`." | Only adding new members raises cardinality. |
| "Small Lists have `OBJECT ENCODING listpack`." | `quicklist` is the standard top-level representation in modern Redis. |
| "Streams cap at 100 entries because `stream-node-max-entries=100`." | That is a per-node threshold, not total `XLEN`. |
| "Raising `listpack` thresholds always lowers p99." | Oversized compact structures can slow lookups and conversions. |
| "Increasing `maxmemory` changes a Hash's encoding." | `maxmemory` governs keyspace budget, not encoding thresholds. |
| "Converting to `hashtable` is eviction." | The key remains present; eviction removes keys under memory pressure. |
| "`SAMPLES 0` is free." | Can be slow when traversing large aggregates. |
| "`used_memory_rss` must drop immediately after `DEL`." | The allocator may retain pages for reuse. |
| "One large Hash in Redis Cluster splits fields across shards." | One key belongs to one slot/one primary owner. |
| "Java String length and Redis bytes always match." | Codecs/Unicode can produce more bytes than character count. |
| "Redis 8.10 Compact Hash auto-enables and fits every schema." | Requires eligibility; auto-convert defaults to off and incurs template overhead. |
| "Changing thresholds at runtime re-encodes all old keys." | Changes take effect per operation/version, not instant whole-DB rewrites. |

### 17.4. Pre-Encoding-Optimization Checklist

| Question | What to verify |
| --- | --- |
| Which Redis version? | `INFO server`, especially milestones 7.0, 7.2, 8.10 |
| Does logical type differ from encoding? | `TYPE` and `OBJECT ENCODING` |
| What is the node's actual config? | `CONFIG GET` for corresponding thresholds |
| What is actual field/member count? | `HLEN`, `SCARD`, `ZCARD`, `LLEN`, `XLEN` |
| Are any fields/values/members abnormally long? | Byte length distribution, serialized payloads |
| How many keys already use `hashtable`/`skiplist`? | Sample encodings by schema |
| Does a key have threshold-crossing history? | Event logs or lab reproduction |
| Can data be safely grouped into a Hash? | TTL, field expiry, ACL, transactions, key schema |
| Does changing schema create hot keys/hot slots? | QPS, `used_memory`/slot, Cluster routing |
| How is `MEMORY USAGE` sampled? | `SAMPLES` and keys actually measured |
| Is RSS truly data memory? | `used_memory`, RSS, peak, allocator fragmentation |
| Is eviction happening? | `maxmemory`, policy, `evicted_keys` |
| Is there fork/replication memory pressure? | Persistence, CoW, buffers, and headroom |
| Does the workload require low p99? | Benchmark right at conversion boundaries |
| Must production data be scanned? | Sampling, rate limits, ACLs, key-name privacy |
| Do newer Redis versions offer different templates/encodings? | Version docs, opt-in features |
| Does the change have a rollback? | Staging/canary, backups, deployment config |
| Does the Java app use a stable codec? | Serializer, bytes, field names, versioning |

### 17.5. Self-Check Questions

1. What is the difference between **TYPE** and **OBJECT ENCODING**?
2. Why can a 10-field Hash consume more RAM than a 100-field Hash?
3. What are the common encodings for Redis String?
4. Up to how many bytes does **embstr** typically apply in modern Redis? Why are 44 Vietnamese characters not equal to 44 bytes?
5. Why can an initially `embstr` String become `raw` after `APPEND`?
6. What are the two main conditions for a Hash to use `listpack` in Redis 7.x?
7. Why can just one long Hash value convert the entire Hash's encoding?
8. Does Redis guarantee `HDEL` converts `hashtable` back to `listpack`?
9. How does **set-max-intset-entries** apply to Sets?
10. What notable feature did Redis 7.2 add for Sets with String members?
11. Why does calling `SADD` with a duplicate member not cross the entries threshold?
12. Does **zset-max-listpack-value** measure member bytes or score bytes?
13. Why does a ZSet crossing thresholds usually switch to `skiplist`?
14. What does **list-max-listpack-size=-2** usually mean?
15. Which nodes does **list-compress-depth=1** leave uncompressed?
16. Why is a List's `OBJECT ENCODING` usually `quicklist` even though it uses `listpack` internally?
17. Does **stream-node-max-entries=100** mean a Stream holds at most 100 entries?
18. What are the pros/cons of **MEMORY USAGE key SAMPLES 0**?
19. How do **used_memory** and **used_memory_rss** differ?
20. Are `maxmemory-policy` and internal encoding the same mechanism?
21. Why can setting Hash `listpack` thresholds too high hurt p99?
22. Does Redis Cluster split fields of a giant Hash across multiple primaries?
23. Under what conditions are Redis 8.10 compact hashes suitable?
24. When a Redis node reports OOM, what should you investigate before raising `listpack` thresholds?
25. In a Redis 7.4 lab, if `HSET f5` converts the Hash to `hashtable`, which commands verify the data remains intact?

### 17.6. Suggested Answers

1. `TYPE` is the logical/API type; `OBJECT ENCODING` is the internal representation Redis uses to store the value.
2. Value/field length, encoding, metadata, conversion history, and allocator all affect memory.
3. **int, embstr, raw**.
4. Usually up to **44 bytes**; UTF-8 can use multiple bytes per character.
5. `APPEND` requires an updatable SDS representation, so Redis may convert to `raw`.
6. Field count and byte size of each field/value do not exceed thresholds.
7. `listpack` imposes length constraints; a single ineligible element forces general representation.
8. No, it usually stays `hashtable` after reducing field count.
9. Limits cardinality of `intset` holding eligible integer members.
10. **Set listpack** for small Sets with string members.
11. Cardinality does not change when the member already exists.
12. Byte length of the **member**.
13. `skiplist`/index suits large sets and ordered operations.
14. Quicklist's listpack nodes are normally capped around **8 KiB**.
15. The head node and tail node remain uncompressed; middle nodes can be compressed per config.
16. `quicklist` is the top-level List structure; `listpack` sits inside each node.
17. No, it is a node-splitting threshold, not a total `XLEN` limit.
18. Inspects more nested values for accuracy yet can burn CPU on large aggregates.
19. `used_memory` is allocator allocation; RSS is OS-reported resident size.
20. No; `maxmemory-policy` picks evictions/errors under memory pressure.
21. Scanning large compact structures and boundary conversions can burn CPU.
22. No, one Redis key belongs to one slot/primary.
23. Many Hashes sharing a stable field-name schema, running Redis 8.10+ with eligible configs.
24. `maxmemory`/policy, key count/size, TTLs, evictions, fragmentation, buffers, and capacity.
25. `TYPE`, `OBJECT ENCODING`, `MEMORY USAGE`, `HLEN`, `HGET`, or `HGETALL` in a lab environment.

### 17.7. Scenario Exercise

A Java platform has:

~~~text
2,000,000 user profiles stored in Redis Hashes
60% of profiles have 8 short fields
30% of profiles have 300 short fields
10% of profiles have 600 fields, with some values being long JSON
Redis 7.4 with hash-max-listpack-entries=512, value=64
Requirement: p99 HGET < 5 ms, no OOM during BGSAVE
Each user has an independent TTL; profiles are read-heavy
~~~

Propose an optimization plan:

1. Classify which profiles can stay `listpack` and which will become `hashtable` due to **entries** or **byte length**.
2. Explain why you **cannot guarantee** all 8-field profiles are `listpack` without checking `OBJECT ENCODING`.
3. Identify Redis/Java metrics to capture before altering configs.
4. Compare `entries=512` vs. `entries=1024` on staging using identical data and operation order.
5. Measure conversion boundaries, RAM/RSS, sample key memory, and `HGET`/`HSET` p99.
6. Propose how to handle long JSON profiles without forcing every profile into `hashtable`.
7. Evaluate **Redis 8.10 compact hash** if many profiles share a field-name schema; explain opt-in conditions and risks when field names are highly dynamic.
8. Design rollout/canary/rollback and backup/restore appropriately.
9. If profiles move to Cluster, explain choosing per-user tags and avoiding hot tenants.

**Completion criterion:** prove with data that RAM savings outweigh CPU/latency cost without breaking TTLs, idempotency, correctness, or recoverability. Answers claiming "raising listpack entries is definitely faster" without benchmarks are unacceptable.

### 17.8. Technical References

Consult official documentation matching your **deployed Redis version**:

- [Redis OBJECT ENCODING — internal encoding types](https://redis.io/docs/latest/commands/object-encoding/)
- [Redis Memory optimization — Hash/Set/ZSet thresholds](https://redis.io/docs/latest/management/optimization/memory-optimization/)
- [Redis MEMORY USAGE — key memory and SAMPLES](https://redis.io/docs/latest/commands/memory-usage/)
- [Redis INFO — memory/allocator metrics](https://redis.io/docs/latest/commands/info/)
- [Redis CONFIG GET — reading active configuration](https://redis.io/docs/latest/commands/config-get/)
- [Redis hashes — compact hash/template from Redis 8.10](https://redis.io/docs/latest/develop/data-types/hashes/)
- [Redis 8.10 — encoding changes and new features](https://redis.io/docs/latest/develop/whats-new/8-10/)
- [Lettuce JavaDoc — Redis key/server commands](https://javadoc.io/doc/io.lettuce/lettuce-core)

**Conclusion:** Redis picks **internal encodings** to balance RAM against CPU cost for each data type. String has `int`/`embstr`/`raw`; Hash, Set, and Sorted Set have thresholds for compact encodings like `listpack`/`intset` before converting to `hashtable`/`skiplist`; List uses `quicklist` with `listpack` nodes; Streams use radix trees and `listpack` nodes. **Conversions and encoding thresholds differ from eviction and TTL**, neither auto-rolling back nor imposing business element limits. For production Java/Redis systems, inspect `TYPE`, `OBJECT ENCODING`, `MEMORY USAGE`, `INFO memory`, verify serialized bytes and Redis version, and measure p99 at conversion boundaries before tuning configs; ensure correctness and recoverability are never traded away just to lower a single RAM metric.
