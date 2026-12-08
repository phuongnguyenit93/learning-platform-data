# Choosing Redis Commands by Time Complexity and Data Size

Redis is famous for speed because most data lives in memory and many operations have low complexity. However, a Redis command can still run very slowly if **input or output data size grows too large**, even for familiar commands like `GET`, `HGETALL`, `SMEMBERS`, `LRANGE`, or `ZRANGE`. Many latency incidents stem from choosing a command that is functionally right yet **wrong for the data scale**: fetching an entire Hash just to read one field, returning millions of Set members to an API, or running `KEYS *` across a massive keyspace.

In a Java backend, optimizing Redis requires answering three questions together: **(1) how many elements must the command process, (2) how many bytes must be transferred/decoded, and (3) does the operation tie up Redis's shared execution time?** This lesson belongs to the **Performance** chapter of the Redis module, connecting String, Hash, Set, Sorted Set, Streams, TTL, clustering, Java clients, and real latency measurement.

**Core message:** choose commands based on complexity *and* actual data scale; bound element counts and bytes per trip; use pagination, cursors, and fitting data structures; and finally measure with representative data and workloads instead of trusting Big-O alone.

## 1. Learning Objectives

After this lesson, you can:

1. Read `O(1)`, `O(log N)`, `O(N)`, `O(N+M)` notation and distinguish worst-case, amortized, and average costs.
2. Identify **what N means** in each command reference: keys, fields, elements, bytes, or scanned items.
3. Analyze a command across three layers: Redis CPU, network payload, and client deserialization/memory.
4. Choose `HGET`/`HMGET` over `HGETALL` when only a few fields from a large Hash are needed.
5. Use bounded `SSCAN`, `HSCAN`, `ZSCAN`, `SCAN` instead of full-collection dumps in online paths.
6. Design `LRANGE`, `ZRANGE`, `XRANGE`, `XREAD` with bounded result counts and avoid unnecessary deep offsets.
7. Spot hot keys, big keys, multi-element set operations, large key deletions, and long-loop scripts.
8. Understand that pipelining cuts **network round-trips** without automatically reducing server complexity.
9. Understand that `MULTI/EXEC`, Lua/Redis Functions do not make expensive commands non-blocking.
10. Separate slow command execution from total request latency using `SLOWLOG`, `INFO commandstats`, and latency monitoring.
11. Write Java/Jedis APIs that fetch only required data, enforce page-size caps, and control memory.
12. Structure benchmarks, isolate root causes, and prioritize correctness before optimizing.

## 2. Big-O in Redis: Identify the Right Variable

Big-O describes how cost grows as input size grows; it **does not** state exact microseconds a command will take in every system.

| Notation | Intuitive example | Cost growth as data scales |
| --- | --- | --- |
| `O(1)` | Look up one Hash field via `HGET` | Average cost does not grow with field count |
| `O(log N)` | Find rank in a Sorted Set | Grows slowly as N increases |
| `O(M)` | Return M elements | Depends on elements actually processed/returned |
| `O(N)` | `HGETALL` on an N-field Hash | Grows with the entire collection |
| `O(N+M)` | Seek to position and return M values | Depends on both position and result count |
| `O(N×M)` | Certain multi-Set intersections | Very expensive when both inputs are large |

### 2.1. N Is Not Always Total Keys in Redis

Same letter `N`, different meanings:

- For `KEYS`: N is generally the number of keys in the scanned database.
- For `HGETALL user:42`: N is the number of fields in **that Hash**, not total Hashes on the server.
- For `SMEMBERS tags:popular`: N is the member count of **that Set**.
- For `GET huge:json`: docs may state lookup is `O(1)`, yet bytes transferred depend on **string length**.
- For `MGET k1 ... kN`: N is the requested key count, alongside the sizes of all returned values.
- For `ZRANGE`: N is the Sorted Set cardinality, and M is the number of returned results.

Therefore, never read `O(N)` while ignoring how N is defined in each command's documentation.

### 2.2. Illustrative Scale Numbers

Suppose an operation does work proportional to element count:

| Collection size | Relative work |
| ---: | ---: |
| 100 | 1× baseline |
| 10,000 | 100× baseline |
| 1,000,000 | 10,000× baseline |

This is a **linear model ratio**, not a Redis benchmark; CPU caches, encodings, network, allocator, and element sizes can shift actual timings widely.

For `O(log₂ N)` algorithms:

```text
log2(1,024) ≈ 10
log2(1,048,576) ≈ 20
```

N grows ~1,024× while the log factor only doubles. Even so, if M=500,000 members are requested, the **O(M)** cost of building/sending the output remains substantial.

### 2.3. Worst-Case, Average-Case, and Amortized

Redis command docs may use `O(1)` to describe average dictionary/hash lookup cost, while:

- Hash tables have worst-case spikes from collisions/rehashing.
- Dynamic memory allocation occasionally spikes.
- Compact Redis encodings behave differently on very small collections.
- Writes can trigger rehashing, expiration, or fragmentation cleanup.
- "O(1) amortized" means **average cost over a sequence of operations**, not a constant microsecond guarantee on every single call.

In design, use Big-O to avoid dangerous choices **upfront**; then measure P95/P99 latency and throughput **afterward**.

## 3. One Command Has Three Cost Layers

Do not model latency as:

```text
Latency = Big-O complexity of the command
```

A more practical model:

\[
T_{\text{request}}\approx
T_{\text{queue}}+
T_{\text{network,send}}+
T_{\text{server}}+
T_{\text{network,receive}}+
T_{\text{deserialize}}+
T_{\text{application}}
\]

Components can overlap depending on pipelining and measurement setup; this is a **mental model**, not an absolute synchronized clock formula.

### 3.1. Server Cost

Redis executes most command/data-structure operations using **serialized execution** on the main execution thread. One long-running command forces other commands to wait. Depending on version, Redis has I/O threads and background jobs, so claiming "Redis is strictly single-threaded" is inaccurate; what matters is **never assuming CPU-heavy data commands automatically parallelize across all cores**.

### 3.2. Network Cost

Redis can look up a dictionary entry very fast yet have to transmit 5 MiB of JSON to the client. Sending 5 MiB over the network cannot be called "O(1) network time" just because lookup is ~`O(1)`. Key factors:

- Total request/response bytes.
- Bandwidth and network RTT.
- Number of round-trips.
- TLS encryption/decryption.
- Client output buffers and slow-reading clients.

### 3.3. Java Client Cost

An `HGETALL` returning 200,000 fields allocates huge numbers of objects/Strings/Maps and can trigger JVM GC pauses. Even if Redis finishes quickly, the Java endpoint may time out during deserialization or HTTP JSON serialization.

### 3.4. Always Measure What You Need to Optimize

| Symptom | What to measure |
| --- | --- |
| `SLOWLOG` rises | Redis command execution time |
| API P99 rises, low SLOWLOG | RTT, pool wait, TLS, payload, JVM GC, application |
| One Redis CPU core high | Command types, call rate, Lua/Functions, big keys |
| Client memory spikes | Return sizes, object counts, buffering/pipelining |
| Redis output buffer grows | Slow-reading clients or oversized replies |
| Replica lag | Command/write throughput, network, background tasks |

## 4. Categorizing Commands by Risk

A quick screening table:

| Group | Examples | Primary risk |
| --- | --- | --- |
| Single lookup | `HGET`, `HEXISTS`, `SISMEMBER`, `ZSCORE` | Usually low if payload is bounded |
| Large string lookup | `GET` | Response of B bytes, Java GC/network |
| Multi-key/multi-field | `MGET`, `HMGET` | Cost scales with item count and total payload |
| Full collection fetch | `HGETALL`, `SMEMBERS`, `LRANGE 0 -1`, `ZRANGE 0 -1` | O(N), huge response, blocks requests |
| Single page fetch | `LRANGE 0 99`, `ZRANGE 0 99`, `XRANGE ... COUNT 100` | Generally easier to bound |
| Cursor iteration | `SCAN`, `HSCAN`, `SSCAN`, `ZSCAN` | Cost split per batch; full pass remains O(N) |
| Set algebra | `SINTER`, `SUNION`, `SDIFF` | Scales with cardinality and set count |
| Sort/group/aggregate | `SORT`, Lua loops, Functions | May process entire dataset before returning |
| Large deletion | `DEL giant:key`, wide `*REM*` | Freeing/traversing many elements |
| Blocking commands | `BLPOP`, `XREAD BLOCK` | Blocks client waiting for data, not the main thread |

**Command name alone is not enough**: `ZRANGE key 0 9` and `ZRANGE key 0 -1` use the same `ZRANGE` command yet produce vastly different outputs. Inspect full arguments and real data sizes.

## 5. Redis String: Fast Lookup, Yet Large Values Remain Expensive

### 5.1. GET/SET

```redis
SET demo:perf:profile "{\"id\":42,\"name\":\"An\"}"
GET demo:perf:profile
STRLEN demo:perf:profile
```

A `GET` lookup on one key is typically documented as `O(1)` at the command level, but the result includes **every byte of the String value**. A 10 MiB value still must be copied into buffers, sent over the network, decoded, and potentially instantiated into Java objects.

**Never equate O(1) key lookup with O(1) byte reading/writing.** In workloads with unbounded values, total request latency/cost scales with B (bytes).

### 5.2. Avoid "Storing an Unbounded List Inside One JSON String"

Anti-pattern:

```redis
SET demo:perf:user:42:all-events "[...hundreds of thousands of events...]"
GET demo:perf:user:42:all-events
```

Every update may rewrite a massive value; every read—even if only the newest event is needed—fetches the entire JSON. Instead:

- Use Hash for independent fields.
- Use List/Sorted Set/Stream for multi-item collections read by range.
- Split keys into sensible objects or store heavy payloads outside Redis and cache metadata/IDs.
- Enforce retention and size limits.

### 5.3. MGET and Batching

```redis
MGET demo:perf:a demo:perf:b demo:perf:c
```

`MGET` has `O(N)` complexity in the number of keys, and reply size also depends on each value's bytes. It saves round-trips compared to three separate `GET`s, **but does not shrink the returned data**.

In Redis Cluster, multi-key commands generally require keys to share the **same hash slot** or rely on client routing features. Do not design cross-shard `MGET`s assuming Redis automatically merges everything server-side.

### 5.4. Partial String Reads Do Not Fix Poor Data Modeling

`GETRANGE key start end` reads a byte range of a String; useful for binary/byte-oriented data, yet:

- Offsets are bytes, not UTF-8 Unicode code points.
- Structured JSON should not be sliced at arbitrary byte offsets and parsed.
- To fetch fields inside JSON efficiently, consider a different data model or appropriate module.

Do not use `GETRANGE` as a default pagination mechanism for JSON arrays.

## 6. Hash: HGET/HMGET Instead of HGETALL

Suppose Redis Hash `user:42` holds 100,000 fields. The API only wants `name`, `email`, and `status`.

Anti-pattern:

```redis
HGETALL user:42
```

This command is **O(N)** in field count and returns keys + values of **the entire Hash**. With 100,000 fields, Redis builds a massive reply even though the Java endpoint uses only three fields.

Better choice:

```redis
HMGET user:42 name email status
```

Or:

```redis
HGET user:42 email
HEXISTS user:42 status
HLEN user:42
```

### 6.1. Common Cost Table

| Command | Reference complexity | When to use |
| --- | --- | --- |
| `HGET key field` | `O(1)` average | Read one field |
| `HEXISTS key field` | `O(1)` average | Check field existence |
| `HLEN key` | `O(1)` | Get field count |
| `HMGET key field...` | `O(M)` in requested fields | Read a small subset of fields |
| `HSET key f v ...` | `O(M)` for M field/value pairs | Write one or a group of fields |
| `HGETALL key` | `O(N)` where N is total fields | Only when Hash is small or all fields are truly needed |
| `HKEYS key` / `HVALS key` | `O(N)` | Avoid in request path if Hash is large |
| `HSCAN key cursor ...` | Small per-call, full pass `O(N)` | Controlled iteration |

### 6.2. HSCAN Is Not "Infinitely Fast HGETALL"

```redis
HSCAN user:42 0 COUNT 100
```

`HSCAN` splits iteration across multiple calls, often better for full-Hash scans that do not need a point-in-time snapshot. However:

- Total steps to finish remain **O(N)**.
- `COUNT 100` is only a hint, not a guarantee of returning exactly 100 fields.
- Compact encodings may return the entire small collection in a single call.
- Mutated fields may appear duplicated or be skipped per iteration guarantees.
- Never use `HSCAN` to fake a consistent transactional snapshot.

On Redis versions supporting `HSCAN NOVALUES` (Redis 7.4+), you can avoid sending values when only field names are needed; verify server and client library versions.

### 6.3. One Giant Hash Still Carries Hot-Key Risk

Even when each `HGET` is cheap, one key accessed thousands of times/sec creates a hotspot on the shard owning it. Optimizing Hashes cannot look only at per-field Big-O; measure per-key throughput, sharding, and value size bounds.

## 7. List: Two-End Operations and the Cost of Going Deep

Redis Lists fit workloads adding/removing near either end:

```redis
LPUSH demo:perf:queue task-3 task-2 task-1
LLEN demo:perf:queue
LPOP demo:perf:queue
```

### 7.1. Command Selection Table

| Command | Reference complexity | Scope / recommendation |
| --- | --- | --- |
| `LPUSH`/`RPUSH` | `O(1)` per element | Push at head/tail; M elements is `O(M)` |
| `LPOP`/`RPOP` | `O(1)` for one element | Pop one element from head/tail |
| `LPOP key count` | `O(M)` in M popped elements | Bound count |
| `LLEN` | `O(1)` | Get length |
| `LRANGE key start stop` | `O(S+M)` where S is distance from nearest end to start, M is returned count | Fetch small pages, avoid full-List ranges |
| `LINDEX key index` | `O(N)` deep inside, faster near ends | Do not use for large random access |
| `LREM key count element` | `O(N+M)` per docs reference | Can scan the List |
| `LTRIM` | Depends on deleted element count | Evaluate when trimming a large List |

Redis Lists use quicklist/listpack encodings so exact costs depend on node distribution; the table conveys algorithmic scaling for API selection rather than promising exact microseconds.

### 7.2. LRANGE 0 -1 on a Large List

Anti-pattern:

```redis
LRANGE demo:perf:queue 0 -1
```

If the List holds 500,000 jobs, the response contains all of them; the Java request thread must deserialize hundreds of thousands of strings. Even though the List resides in RAM, the network and JVM bear the full dataset.

Replace with:

```redis
LRANGE demo:perf:queue 0 49
```

Or if it is a job queue, use `BLPOP`/`BRPOP` or Redis Streams consumer groups when ACK/retry semantics are required, instead of polling the entire List.

### 7.3. Deep Offsets Also Have Cost

`LRANGE key 400000 400049` is not as fast as `LRANGE key 0 49`, because Redis may traverse deep into the List. If UI requires very deep pagination, consider a structure with better indexing/seek support.

### 7.4. Large List Trims and Deletes

An `LTRIM` removing hundreds of thousands of elements incurs significant deallocation cost. Best practices:

- Design retention upfront.
- Bound the number of elements removed per call.
- Avoid running mass-trims simultaneously across thousands of hot lists during peak traffic.
- Consider `UNLINK` when removing an entire large key to avoid synchronous bulk freeing.

## 8. Set: O(1) Membership, O(N) Full Retrieval

Redis Sets are useful for storing unique items and testing membership:

```redis
SADD demo:perf:feature-users u1 u2 u3
SISMEMBER demo:perf:feature-users u2
SCARD demo:perf:feature-users
```

### 8.1. Commands and Complexity

| Command | Reference complexity | Impact |
| --- | --- | --- |
| `SISMEMBER key member` | `O(1)` average | Check one member |
| `SMISMEMBER key member...` | `O(M)` in queried members | Check multiple members |
| `SCARD key` | `O(1)` | Count members |
| `SADD key m...` | `O(M)` for M members | Add multiple elements |
| `SMEMBERS key` | `O(N)` full Set | Return all members |
| `SSCAN key cursor ...` | Small per-call, full scan `O(N)` | Batch iteration |
| `SPOP key count` | Depends on count/encoding, can be large | Cap returned elements |
| `SINTER`/`SUNION`/`SDIFF` | Scales with cardinality and set count | Measure before online use |

### 8.2. Replace SMEMBERS with SSCAN When Appropriate

Do not run:

```redis
SMEMBERS demo:perf:feature-users
```

just to build a page showing 20 users if the Set has a million members. `SSCAN` returns chunks for batch processing, but **does not provide stable ordering or consistent UI pagination**. If UI needs sorting/ranking/stable cursors, use a Sorted Set or a dedicated index.

### 8.3. Set Intersections Are Not Free

```redis
SINTER feature:premium feature:active feature:region:vn
```

Risks:

- Input sets may be huge.
- Redis must check membership across many elements.
- The intersection result itself may hold hundreds of thousands of members.

If you only need the **count**, consider `SINTERCARD` (Redis 7.0+) with an appropriate `LIMIT` instead of fetching the whole list and calling `size()` in Java:

```redis
SINTERCARD 3 feature:premium feature:active feature:region:vn LIMIT 100
```

**Meaning of LIMIT 100:** Redis stops counting once the limit is reached, so a result of `100` **does not necessarily mean the exact intersection cardinality is 100 if the true intersection is larger**. It is a counting cap, not "return the first 100 users". Use another API/algorithm if you must list members.

### 8.4. Storing Intermediate Results Does Not Make Queries Free

`SINTERSTORE dst a b` avoids transmitting full results to the client when stored inside Redis, yet Redis still computes the intersection and allocates memory for the new key. Do not assume the `STORE` suffix is an automatic CPU optimization; evaluate TTL and cleanup of result keys.

## 9. Sorted Set: Fast Search, Still Slow If Returning Too Much

Sorted Sets maintain scored members and support rank/score queries. Many lookups cost `O(log N)`, yet range commands carry an `O(M)` cost to return **M members**.

```redis
ZADD demo:perf:leaderboard 100 u1 95 u2 150 u3
ZSCORE demo:perf:leaderboard u1
ZRANK demo:perf:leaderboard u1
ZREVRANGE demo:perf:leaderboard 0 1 WITHSCORES
```

### 9.1. Comparison Table

| Command | Reference complexity | Explanation |
| --- | --- | --- |
| `ZADD key score member` | `O(log N)` for one member | Insert/update in ordered index |
| `ZSCORE key member` | `O(1)` average | Get one member's score |
| `ZRANK` / `ZREVRANK` | `O(log N)` | Get rank |
| `ZCARD` | `O(1)` | Count members |
| `ZCOUNT key min max` | `O(log N)` | Count within score range |
| `ZRANGE key start stop` | `O(log N + M)` | M is returned members |
| `ZRANGE ... BYSCORE LIMIT offset count` | Can incur extra traversal to skip large offsets | Use deep offset pagination carefully |
| `ZREM key member...` | `O(M log N)` | M deleted members |
| `ZREMRANGEBYRANK key start stop` | `O(log N + M)` | M removed members |
| `ZSCAN` | Small per-call, full pass `O(N)` | Does not provide sorted rank order |

### 9.2. Leaderboard: Return Top 20

Prefer:

```redis
ZRANGE demo:perf:leaderboard 0 19 REV WITHSCORES
```

Instead of:

```redis
ZRANGE demo:perf:leaderboard 0 -1 REV WITHSCORES
```

The second command can return an entire leaderboard of millions of members. `REV` only reverses read direction; it does not cap element count.

### 9.3. Offset Pagination and Score Cursors

When using:

```redis
ZRANGE demo:perf:leaderboard -inf +inf BYSCORE LIMIT 100000 20
```

Redis may have to skip many elements before returning 20 results. Redis documentation warns that **large offsets make queries slow** even with a small count; cost can approach a linear scan.

An alternative is **seek pagination** by score/member (rather than offset) when business rules permit:

```redis
ZRANGE demo:perf:leaderboard (100 +inf BYSCORE LIMIT 0 20
```

This fetches members with scores **strictly greater than 100** in ascending order. If multi-page pagination involves members with **identical scores**, remembering only the last score is **insufficient** to avoid skipping or duplicating items; pair with member as a tie-breaker and design an appropriate index/cursor. Especially with constantly changing leaderboards, a DIY cursor gives no consistent snapshot guarantee.

### 9.4. Top-K Must Be Clearly Defined

Suppose a "top 100" request must exclude banned members. Two options exist:

1. Redis returns `ZRANGE ... 0 99 REV`, Java filters → may yield fewer than 100 results.
2. Redis returns extra batches, Java filters until reaching 100, with a cap on query attempts.

The second increases network and CPU; if filtering is common, consider maintaining a **pre-filtered** ZSet index or suitable query model. Never write an unbounded loop "keep fetching until 100" if the filter eliminates nearly all members.

## 10. Streams: Read Complexity and Unbounded Return Risk

Redis Streams fit ID-ordered event storage, supporting range reads and consumer groups.

```redis
XADD demo:perf:events * type order.created id 101
XADD demo:perf:events * type order.paid id 101
XLEN demo:perf:events
XRANGE demo:perf:events - + COUNT 20
```

### 10.1. Cost Scales with Returned Entries

| Command | Commonly described cost | Practice |
| --- | --- | --- |
| `XADD` | `O(1)` for standard append; trimming adds cost | Enforce controlled retention |
| `XLEN` | `O(1)` | Get current entry count |
| `XRANGE key start end COUNT M` | `O(M)` in returned entries per docs | Always cap COUNT in APIs |
| `XREVRANGE key end start COUNT M` | `O(M)` in returned entries | Fetch newest events |
| `XREAD COUNT M STREAMS ...` | Typically proportional to returned entries | Use cursor ID, never load full history |
| `XREADGROUP` | By group/returned entries, plus consumer group/PENDING overhead | Use ACK and bound batch size |
| `XTRIM` | Depends on entries actually trimmed/strategy | Watch retention impact |

### 10.2. COUNT Turns a Query into a Bounded Batch

Avoid:

```redis
XRANGE demo:perf:events - +
```

in an API if the stream can hold millions of entries. Replace with:

```redis
XRANGE demo:perf:events - + COUNT 100
```

To fetch the next page, use the **last received ID** as an *exclusive* lower bound:

```redis
XRANGE demo:perf:events (1700000000000-0 + COUNT 100
```

`1700000000000-0` merely illustrates a valid ID; code must use **the real ID from the response**, never hardcode it. The `(ID` syntax skips the entry already returned on the previous page.

### 10.3. XREAD by Cursor ID

```redis
XREAD COUNT 50 STREAMS demo:perf:events 0-0
```

The app persists the highest processed entry ID and reads subsequent IDs. In multi-consumer systems needing work distribution, `XREADGROUP`/`XACK` have dedicated semantics that cannot be replaced simply by raising COUNT.

### 10.4. Blocking Commands Do Not Necessarily Block the Main Event Loop

```redis
XREAD BLOCK 5000 COUNT 50 STREAMS demo:perf:events $
```

The command can wait up to 5,000 ms on the **client connection** if no new events exist. This **does not** mean the Redis main thread is busy executing that command for 5 seconds. Redis tracks blocked clients and continues serving other requests.

Still, too many blocked clients consume connections/memory. Redis documentation also notes that with many clients blocked on the same Stream, an `XADD` may do extra work waking up **N waiting clients**. Consider fan-out/consumer topology rather than assuming `XADD` is always constant time in every workload.

### 10.5. Retention and Data-Loss Semantics

`XADD ... MAXLEN ~ 100000` performs approximate trimming to cut storage overhead; it does not guarantee the Stream has **strictly at most 100,000 entries after every write**, because `~` permits approximate trimming.

```redis
XADD demo:perf:bounded MAXLEN ~ 100000 * type event id 1
```

If the application needs durable auditing or has pending unacknowledged consumer group entries, retention design must account for trimming entries consumers still need. Optimizing performance by shrinking retention can drop business-critical data.

## 11. Bitmap, Bitfield, HyperLogLog, and Data-Size Problems

Not every bit-oriented command behaves like `GET`.

### 11.1. Counting Bits on a Large String

```redis
BITCOUNT demo:perf:bitmap
```

`BITCOUNT` examines bitmap bytes within the requested range, so **cost depends on scanned byte count**; it can be expensive if the bitmap spans many megabytes.

Restrict the range when appropriate:

```redis
BITCOUNT demo:perf:bitmap 0 1023 BYTE
```

In supporting Redis versions, `BYTE` specifies byte-based ranges. Choosing `BIT` gives different range semantics; verify your version and never mix up byte vs. bit offsets. Counting fewer bytes reduces cost, but is only valid if business logic wants that range.

### 11.2. SETBIT Can Cause Sudden RAM Growth

```redis
SETBIT demo:perf:bitmap 8000000 1
```

A bit offset of 8,000,000 requires roughly one million bytes to hold that distant bit. Redis may allocate and zero-fill intermediate bytes, spiking memory even though only one bit changed.

Never call `SETBIT` with offsets from untrusted user input. In production, enforce upper bounds and check memory budgets.

### 11.3. BITFIELD with Many Subcommands

`BITFIELD` can operate on multiple fields within **one Redis command**. That cuts round-trips, yet total work still scales with subcommand count and accessed bytes/bits. Do not cram tens of thousands of subcommands in hoping it is "automatically atomic and fast", especially with large field offsets.

### 11.4. HyperLogLog

HyperLogLog is useful for **cardinality estimation** with a tiny footprint, trading off **estimation error**. `PFCOUNT` is not equivalent to `SCARD` on the same data: the former is approximate, while the latter gives exact Set cardinality.

If business logic needs approximate unique users across millions of IDs, HyperLogLog saves memory; if exact membership or user listing is needed, it **cannot** replace a Set.

## 12. KEYS and SCAN: The Entire Keyspace Is a Large Input

### 12.1. KEYS Is O(N)

```redis
KEYS demo:perf:session:*
```

`KEYS` scans the database keyspace. With millions of keys, it can run for a long time on the execution thread and return a massive payload; it is an anti-pattern in online requests or frequent production cron jobs.

`MATCH demo:perf:session:*` does not turn `KEYS` into an indexed prefix query. Redis still checks vast numbers of keys to find matches.

### 12.2. SCAN Splits Work Up

```redis
SCAN 0 MATCH demo:perf:session:* COUNT 100
```

Redis returns the next cursor and a batch of keys. The client loops with the returned cursor until `cursor=0`.

Redis documentation complexity:

- A single `SCAN` call is generally documented as `O(1)`.
- **A complete full-scan pass is `O(N)`** over the collection.
- `COUNT` is a hint, not a hard limit on key count.
- Compact encodings may return **an entire small collection** in one call.

### 12.3. Limitations of SCAN

- `SCAN` is not a consistent snapshot.
- A key may appear multiple times.
- Keys added/deleted between calls may be seen or missed.
- A call may return **0 keys even when cursor is non-zero**.
- One scan on Redis Cluster **does not automatically cover the entire cluster**; use a cluster-aware client or scan each relevant primary.
- `MATCH` filters by glob on names; it does not provide a secondary index for fast prefix lookups.

Thus, use `SCAN` for background maintenance, inventory, diagnostics, or idempotent batch jobs; do not turn it into a **stable pagination mechanism for business lists**.

### 12.4. Making SCAN Problematic with Huge COUNT

```redis
SCAN 0 COUNT 1000000
```

Using `SCAN` syntax does not make this a "safe version" of `KEYS *`. With a massive COUNT, each call consumes heavy CPU and returns a giant payload. Set practical budgets:

- Moderate `COUNT`, e.g., 100–500 as a benchmark starting point.
- Rate-limit iterations/second.
- Cap runtime / max keys processed.
- Handle duplicates and expired keys.
- Avoid dumping sensitive key names into logs.

### 12.5. Do Not Use SCAN When You Already Know the Key

If you already know `user:42`, use `GET user:42` instead of `SCAN MATCH user:42` to extract the key from results. `SCAN` performs keyspace traversal work and is not a key lookup method.

## 13. Element Count Differs from Byte Count: Bound Both

A page of 100 records can be tiny or huge depending on each record:

```text
100 users × 100 bytes   = 10 KB
100 users × 500 KB      = 50 MB
```

In the second case, page size=100 **is not enough** to prevent oversized responses. Add a **byte** budget alongside element count limits.

### 13.1. Response Size Policy

A practical API policy might define:

- `maxItemsPerPage=100`.
- `maxEstimatedBytesPerPage=1 MiB`.
- Timeouts for Redis reads and HTTP serialization.
- Return continuation cursors or payload-too-large errors when appropriate.
- Cap individual value sizes and enforce suitable TTL/retention.

These thresholds are **application examples**, not Redis default limits. If a single element can exceed 1 MiB, COUNT alone fails; validate on the write path or store large objects outside Redis.

### 13.2. SLOWLOG Misses Much of Response Cost

Redis documentation confirms SLOWLOG measures **command execution time inside Redis**, excluding client I/O communication. Thus an API receiving a 100 MiB response can be terribly slow in practice even when slowlog entries omit network transfer and deserialization time.

Measure concurrently:

- Server execution latency.
- Outbound bytes per request/connection.
- Client RTT/connection pool wait.
- JVM allocations and GC.
- HTTP response size.

### 13.3. Output Buffers and Slow Clients

If a client reads slower than Redis sends data, output buffers grow; Redis enforces output buffer limits per client class and may disconnect clients exceeding them. This not only errors the client but also consumes Redis memory.

Do not "fix" this by raising `client-output-buffer-limit` indefinitely. Prioritize shrinking responses, speeding up client reads/streaming, and tuning limits based on real measurements.

## 14. Batching and Pipelining: Cut RTT, Keep O(N) Unchanged

Suppose you need to read 100 keys:

**Approach A — 100 sequential round-trips:**

```text
GET key:1  -> network RTT
GET key:2  -> network RTT
...
GET key:100 -> network RTT
```

**Approach B — MGET or pipelining:**

```redis
MGET key:1 key:2 key:3
```

Or send multiple `GET`s in a pipeline without waiting for each response before sending the next command.

### 14.1. Simple Timing Model

For 100 commands, 1 ms network RTT per trip, and low total server command cost:

```text
100 sequential GETs: ~100 RTT ≈ 100 ms from network alone
Pipeline 100 GETs:   can drastically cut waiting trips
```

This is a **conceptual estimate**, not an official benchmark. Real costs still include CPU, network throughput, TLS, queueing, and response size.

### 14.2. Pipelining Does Not Fix Poor Command Choice

If a pipeline contains 10,000 calls to `HGETALL giant:hash`, Redis still processes every `HGETALL` and emits all fields/values. Pushing them in one batch can place even heavier pressure on output buffers and memory.

Bound pipelines by:

- Commands per batch.
- Estimated response bytes.
- Redis/client timeout budgets.
- Total client buffer memory.
- Number of concurrently pipelining clients.

### 14.3. Bounded Batches vs. Giant Batches

```text
Recommended: 100-500 small operations / batch (benchmark to tune)
Risky:       100,000 operations / batch with no byte budget
```

These numbers are **initial benchmark suggestions**, not mandatory Redis limits. With large payloads, even 10 operations may be too heavy; with tiny integer counters, larger batches may work if CPU/memory allow.

### 14.4. Pipelining Is Not Atomic

Plain pipelining **does not** turn a command sequence into a transaction. If multi-key atomic updates within Redis are required, inspect `MULTI/EXEC`, Lua, or Functions with clear awareness of atomicity and command cost. Never substitute pipelining for transactions to enforce business invariants.

## 15. MULTI/EXEC, Lua, and Redis Functions: Atomicity Does Not Erase Cost

When an operation requires multiple steps, Redis offers:

- `MULTI`/`EXEC` to execute queued commands as a transaction.
- `EVAL`/`EVALSHA` for Lua scripts.
- `FCALL`/`FCALL_RO` for Redis Functions.

They help prevent race conditions and cut round-trips, yet **do not turn an `O(N²)` algorithm into `O(1)`**.

### 15.1. MULTI/EXEC

```redis
MULTI
HSET demo:perf:user:42 status active
INCR demo:perf:stats:active
EXEC
```

`EXEC` executes queued commands sequentially as a unit without interleaving commands from other clients. If `HGETALL giant:hash` sits inside, its CPU work and huge reply remain.

**Redis transactions do not automatically roll back writes executed prior to a runtime error of another command in the same `EXEC`.** Check each response in the returned list.

### 15.2. Lua Loops Over Too Many Elements

**Illustrative anti-pattern, do not deploy**:

```lua
-- Suppose KEYS[1] points to a Set with millions of members.
local members = redis.call('SMEMBERS', KEYS[1])
local total = 0
for _, member in ipairs(members) do
    total = total + #member
end
return total
```

`SMEMBERS` still dumps the whole Set; the Lua loop remains `O(N)`. Because scripts execute atomically on the Redis server, other clients can be blocked for the entire script runtime.

**Never run this script in production** to sum string lengths; offload heavy scans/aggregations to workers, maintain incrementally updated aggregates, or design suitable indexes.

### 15.3. Functions Face the Same Problem

`FCALL libraryFunction ...` improves server-side code management in many scenarios, yet if a function loops over a million elements, Redis still does that work.

Never label a code path "fast" simply because it runs close to the data. Inspect:

- Number of Redis commands invoked inside.
- Sizes of keys/collections accessed by the script.
- Loop iteration counts.
- Returned data volume.
- Contention with other clients sharing Redis.

### 15.4. Splitting Batches May Conflict with Atomicity Requirements

If business rules require updating **all 100,000 records atomically**, you cannot arbitrarily split into 100 batches and claim the original semantics hold. This is a **correctness vs. blocking duration** tradeoff; sometimes invariants must be redesigned or moved to a more suitable datastore.

## 16. Blocking Commands Differ from "CPU-Heavy" Commands

Names like `BLPOP`, `BRPOP`, `XREAD BLOCK` contain "block", yet Redis's mechanism is **blocking the client connection to wait for data**, not busy-looping the main thread during that time.

Example:

```redis
BLPOP demo:perf:jobs 5
```

The client may wait up to 5 seconds while Redis continues serving other commands. **Do not confuse** a 5-second `BLPOP` latency measurement with the Redis main thread being stalled for 5 seconds.

### 16.1. Risk of Too Many Blocked Clients

100,000 waiting `BLPOP` or `XREAD BLOCK` clients still consume:

- Connections and per-client metadata.
- Network sockets/file descriptors.
- Client buffers.
- Work to wake and serve them when data arrives.

Use proper connection pooling/worker counts and size consumers to throughput needs rather than letting every HTTP request hold a long-lived blocking connection.

### 16.2. Why Busy Polling Is Also Bad

Anti-pattern:

```text
while (true):
    LPOP demo:perf:jobs
    if null: retry immediately
```

Continuous polling wastes QPS when the queue is empty. Appropriate blocking list commands or Streams consumer groups save network/CPU and cut polling delay. However, match **retry/ACK, durability, and consumer group** semantics to business needs.

## 17. DEL, UNLINK, EXPIRE, and Deallocation Cost

Deleting a key looks like a "simple" operation, yet its cost depends on **value type and internal allocations**.

### 17.1. DEL on Large Aggregates

```redis
DEL demo:perf:giant-hash
```

Redis documentation explains:

- `DEL` cost depends on the number of specified keys.
- For a String key, deletion cost is command-level `O(1)`.
- For large List/Set/Sorted Set/Hash keys, **freeing each element** incurs work proportional to element count.

A single `DEL giant:hash` can cause latency spikes. Measure key size and allocations rather than counting just "one key".

### 17.2. UNLINK: Fast Key Removal, Background Freeing

```redis
UNLINK demo:perf:giant-hash
```

`UNLINK` removes the key from the keyspace synchronously; freeing allocations can occur on a background thread. Redis docs describe unlinking as `O(1)` per key, while memory reclamation scales with allocation count on the background thread.

Benefit: lowers the risk of stalling the main event loop while freeing huge data. Tradeoffs:

- Freed memory **does not necessarily drop immediately** in `used_memory`/RSS.
- Background freeing still uses CPU and can create pressure if too many large keys are unlinked at once.
- It does not replace proper retention/eviction design.

### 17.3. EXPIRE and Keyspace Notifications

`EXPIRE key seconds` has low cost to set a TTL, yet **actually deleting** a large expired key still incurs deallocation work. Redis supports lazyfree configurations for certain cases, so verify how expiration runs on your version/settings.

Monitor:

```redis
INFO stats
INFO memory
```

Inspect `expired_keys`, `evicted_keys`, `lazyfree_pending_objects`, and latency spikes. Never assume TTL makes freeing a giant value completely free.

### 17.4. Avoid "All-at-Once" Batch Deletes

Anti-pattern:

```text
KEYS cache:*  -> DEL all 2 million keys in one request
```

Design invalidation via versioned key namespaces, TTLs, or rate-limited background jobs. For large keys, `UNLINK` may help; for many keys, iterate with `SCAN` in batches. Still consider consistency and cache-miss surges hitting the source database after deletion.

## 18. Redis Cluster: Each Shard Has Its Own Scale and Bottlenecks

Redis Cluster distributes keys across hash slots. Command complexity applies to the **data structure on the executing node**, not automatically O(N/numShards) for every command.

Example:

```text
Primary P1: 20 million keys, includes a large hot Hash
Primary P2:  5 million keys, evenly distributed
Primary P3:  5 million keys, many small Sets
```

P1 can still run slowly even when cluster-wide CPU looks normal.

### 18.1. A Hot Key Is Not Automatically Split Across Primaries

One Hash/Set/Sorted Set key belongs to one hash slot on the primary owning that slot. If `leaderboard:global` receives 100,000 requests/s, Redis Cluster **does not split members of that single key across multiple primaries**.

Possible mitigations:

- Cache top-K responses with short TTLs if staleness is acceptable.
- Shard at the application level by region/tenant or multiple leaderboards.
- Replica reads when consistency requirements allow and the client supports it.
- Reduce query frequency via coalescing, batching, or event-driven updates.
- Distinguish **hot keys** (high QPS) from **big keys** (large size): a key may be both or only one.

### 18.2. Multi-Key Commands and CROSSSLOT

`MGET`, `SUNION`, `SINTER`, and multi-key Lua/Functions may require keys to sit in the **same hash slot** depending on command and deployment. Otherwise Redis Cluster returns `CROSSSLOT`.

Hash tags co-locate related keys into one slot:

```text
cart:{user42}:items
cart:{user42}:metadata
```

However, putting too many keys under one hash tag creates a **hot slot**, breaking Cluster balance. Use hash tags only when multi-key atomic operations or designed locality require them, and monitor per-slot/per-primary load.

### 18.3. SCAN Per Node

Running `SCAN` against P1 does not scan keys on P2/P3. Full cluster inventory requires an orchestrator/cluster-aware scanner visiting each primary while excluding read replicas to prevent double counting.

Never run `KEYS *` repeatedly across all production nodes "for convenience"; that multiplies latency impact.

### 18.4. Replication and Persistence Affect Tail Latency

In Redis with replication/RDB/AOF, forks, copy-on-write, AOF fsync, replication backlogs, and resyncs affect latency even when per-command complexity never changes.

Measure:

```redis
INFO persistence
INFO replication
INFO memory
INFO stats
```

Do not conclude an `O(log N)` command suddenly suffered an algorithmic bug just because P99 spiked during a background snapshot.

## 19. Redis Key and Data Structure Design Is a Performance Decision

### 19.1. "One JSON String" or "Multiple Hash Fields"?

A User entity with 40 fields:

| Model | Advantages | Risks |
| --- | --- | --- |
| `SET user:42 <JSON>` | Single GET, flexible schema | Reads/writes entire payload even when updating one field |
| `HSET user:42 name ...` | Single-field `HGET`, multi-field `HMGET` | Key/Hash encoding, key-level TTL, different overhead |
| 40 String keys | Per-field TTL/key | More key names, metadata, multiple round-trips unless batched |

No model makes "Hash always faster than JSON" across all workloads. Decide based on **partial-update frequency, payload size, encoding, TTL, network, Java parsing, and atomicity**.

### 19.2. Secondary Indexes Matched to Queries

If the app needs "the user's 20 newest orders", scanning all `orders:*` keys and filtering is an anti-pattern.

One model:

```text
order:{id}                  -> Hash metadata
user:{userId}:order-ids     -> Sorted Set (score: timestamp, member: orderId)
```

Query:

```redis
ZRANGE user:42:order-ids 0 19 REV
```

Then pipeline/`HMGET` to fetch metadata for that small list (in Cluster, mind slots and client routing).

**Extra cost:** every order write must update the index, handle idempotency, and manage eventual inconsistency if partial updates fail. If cross-system transactions are required, design explicitly; do not ignore write complexity just for fast reads.

### 19.3. Offload Complex Queries When Needed

Filter + sort + join queries across millions of entities may not fit DIY `SCAN`/Lua on Redis. Evaluate Redis Search where module/capabilities match, or a database with proper query planners and indexes. Base decisions on latency, memory, consistency, and operations—not just single-command Big-O.

## 20. Java Jedis: APIs That Fetch Needed Fields and Cap Results

Java 17 and synchronous Jedis example with common commands. It illustrates **avoiding full HGETALL, SMEMBERS, and ZRANGE** when an endpoint needs only small slices.

```java
import java.util.List;
import java.util.Map;
import redis.clients.jedis.Jedis;

public final class RedisReadModelExample {

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // 1. Read only needed fields, do not HGETALL a large hash.
            List<String> fields = jedis.hmget(
                "demo:perf:user:42", "name", "email", "status");

            // 2. Read only top 20, not zrange(..., 0, -1).
            var top20 = jedis.zrevrange(
                "demo:perf:leaderboard", 0, 19);

            // 3. Check membership, do not fetch entire Set.
            boolean active = jedis.sismember(
                "demo:perf:active-users", "user42");

            // 4. Fetch a single score.
            Double score = jedis.zscore(
                "demo:perf:leaderboard", "user42");

            System.out.println("fields size=" + fields.size());
            System.out.println("top size=" + top20.size());
            System.out.println("active=" + active);
            System.out.println("score=" + score);
        }
    }
}
```

### 20.1. Bounded-Cost Reads

- `HMGET`: only three fields; values can be null if fields are absent.
- `ZREVRANGE ... 0 19`: capped at 20 members, though you must ensure each member string is bounded.
- `SISMEMBER`: checks membership without materializing a giant Set in the JVM.
- `ZSCORE`: returns one member's score without reading the whole Sorted Set.

Production needs TLS/auth, connection pooling, timeouts, circuit breakers, and P99 monitoring. The snippet assumes an unauthenticated local test Redis to focus on command choice.

### 20.2. Paginated Reads in a Service

A pagination function should **cap** user-requested page sizes:

```java
import java.util.List;
import redis.clients.jedis.Jedis;

public final class RankedPageService {

    public List<String> readPage(
            Jedis jedis, String key, long page, int requestedSize) {
        if (page < 0 || requestedSize < 1) {
            throw new IllegalArgumentException("Invalid page");
        }

        int pageSize = Math.min(requestedSize, 100);
        if (page > Long.MAX_VALUE / pageSize) {
            throw new IllegalArgumentException("Offset overflow");
        }
        long start = page * pageSize;
        if (start > Long.MAX_VALUE - (pageSize - 1)) {
            throw new IllegalArgumentException("Range overflow");
        }
        long end = start + pageSize - 1;

        // Sorted Set rank range. Data changing across pages
        // can cause duplicate/missing items in pagination.
        return jedis.zrevrange(key, start, end);
    }
}
```

This is a *bounded response by count* example; it **does not bound bytes** yet and does not guarantee snapshot pagination while rankings shift. Benchmark deep pages; never let users pass unbounded page numbers directly into queries.

### 20.3. Do Not Collect Unbounded Maps/Lists in the JVM

```java
// Anti-pattern:
// Map<String,String> everything = jedis.hgetAll("huge:hash");
// return objectMapper.writeValueAsString(everything);
```

Even if Redis succeeds quickly, the JVM allocates huge intermediate objects and risks Full GC/OOM. Bound results at the **Redis command**, not by fetching everything and calling `stream().limit(100)` in Java.

## 21. Java Jedis: Budgeted SCAN Without Infinite Loops

When key inventory is genuinely needed, Java code can use `SCAN` cursors. The key is **bounding work on both client and server**, handling cursors accurately, tolerating disappearing keys, and stopping sampling before it turns into a massive job.

Example using standard Jedis APIs, intended strictly for a **test** namespace:

```java
import java.util.ArrayList;
import java.util.List;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.params.ScanParams;
import redis.clients.jedis.resps.ScanResult;

public final class BoundedKeySampler {

    public record KeySample(String key, long estimatedBytes) {}

    public static List<KeySample> sample(Jedis jedis, int maxKeys) {
        if (maxKeys < 1 || maxKeys > 1000) {
            throw new IllegalArgumentException(
                "maxKeys must be in [1, 1000]");
        }

        List<KeySample> samples = new ArrayList<>();
        ScanParams params = new ScanParams()
                .match("demo:perf:*")
                .count(100);

        String cursor = "0";
        int calls = 0;
        final int maxScanCalls = 100;

        do {
            ScanResult<String> page = jedis.scan(cursor, params);
            cursor = page.getCursor();
            calls++;

            // Keys being deleted may no longer exist.
            for (String key : page.getResult()) {
                Long bytes = jedis.memoryUsage(key);
                if (bytes != null) {
                    samples.add(new KeySample(key, bytes));
                }
                if (samples.size() >= maxKeys) {
                    return samples;
                }
            }
        } while (!"0".equals(cursor) && calls < maxScanCalls);

        return samples;
    }
}
```

### 21.1. Why Does the Example Have Two Bounds?

- `maxKeys`: limits samples retained in the JVM.
- `maxScanCalls`: limits SCAN round-trips, because when `MATCH` rarely hits across a huge keyspace, a scan can burn many calls while finding very few keys.

`COUNT 100` is only a hint, so **a single call can return more than 100 keys**. Here the `for` loop caps retained samples, yet Redis might still return a large page, so this does not replace byte/latency limits and real monitoring.

### 21.2. Duplicate Note

`SCAN` can emit the same key multiple times, so this snippet is for **sampling**—never use its output to count **exact unique keys**. When exact unique counts are needed over a scan pass, deduplicate by key and account for deduplication memory cost.

### 21.3. Never Run Samplers Inside User Requests

Inventory/diagnostic jobs should run on schedules or admin triggers, with QPS caps and abort controls. In Redis Cluster, coordinate across individual nodes; this example scans only **one Redis connection**, not the entire cluster.

## 22. SLOWLOG, INFO commandstats, and Latency Monitoring

Complexity is only a design input. When a live system shows high P99 latency, measure with Redis and application tools.

### 22.1. SLOWLOG GET

```redis
CONFIG GET slowlog-log-slower-than
CONFIG GET slowlog-max-len
SLOWLOG LEN
SLOWLOG GET 10
```

`SLOWLOG` logs commands exceeding the execution time threshold configured by `slowlog-log-slower-than`, in **microseconds**.

Example:

```text
slowlog-log-slower-than = 10000
```

means **10,000 microseconds = 10 ms**, not 10 seconds. `slowlog-max-len` limits how many entries Redis retains.

**Important:** SLOWLOG measures only Redis command execution time, **excluding client I/O**. Thus a request taking 500 ms due to network/JVM parsing may never appear in SLOWLOG if Redis execution took only a few milliseconds.

### 22.2. Reading Output Safely

`SLOWLOG GET 10` can contain:

- Entry ID.
- Timestamp.
- Duration (microseconds).
- Command and logged arguments (may be truncated).
- Client address/name depending on version.

Do not share raw slowlogs with unauthorized users: **key names and command arguments can contain sensitive data**. Never run `SLOWLOG RESET` in production just to make a dashboard look "clean"; it erases diagnostic history.

### 22.3. INFO commandstats

```redis
INFO commandstats
```

Example **illustrative** line:

```text
cmdstat_hgetall:calls=2000,usec=800000,usec_per_call=400.00,rejected_calls=0,failed_calls=0
```

Common fields:

| Field | Meaning |
| --- | --- |
| `calls` | Times the command reached execution |
| `usec` | Total microseconds Redis recorded for the command |
| `usec_per_call` | Average cost per call |
| `rejected_calls` | Calls rejected before execution |
| `failed_calls` | Failed executions per Redis definition |

Newer Redis versions add slowlog-related fields. Therefore parsers **must not hardcode a fixed field count**; ignore unknown fields and check versions.

### 22.4. Averages Cannot Hide P99

Suppose 999 `HGETALL` calls run in 0.2 ms and one takes 200 ms. The average is ~0.4 ms; yet another client can suffer a severe spike while that 200 ms command runs.

Combine:

- `usec_per_call` and QPS per command.
- `SLOWLOG GET` to find slow outliers.
- `INFO latencystats` if supported by version/config.
- App P50/P95/P99 histograms and byte sizes.
- Node CPU/core saturation.

### 22.5. LATENCY DOCTOR and Redis CLI

Redis includes a latency monitoring subsystem:

```redis
LATENCY LATEST
LATENCY DOCTOR
```

Output is only meaningful when required events are tracked per Redis config. Never treat an empty report as proof of zero latency. On live systems, check `latency-monitor-threshold` and monitoring policy before changing settings.

`redis-cli` also has observation modes:

```bash
redis-cli --latency
redis-cli --latency-history
redis-cli --bigkeys
redis-cli --memkeys
```

These help investigation but add load and require proper auth/TLS/network access. `--bigkeys`/`--memkeys` scan data; run on test Redis or via rate-limited operational runbooks. Never run uncontrolled scans against a busy production primary.

## 23. A Meaningful Performance Dashboard

A good dashboard pairs **work, outcomes, and resources**:

| Group | Metrics to include | Question answered |
| --- | --- | --- |
| API | P50/P95/P99, errors, timeouts | Are users experiencing slowness? |
| Redis command | Calls/s, usec/call, SLOWLOG | Which commands burn CPU? |
| Payload | Request/response bytes, page size | Are we returning too much data? |
| Keyspace | Key count, largest keys, hot keys | Where is input scale growing? |
| Redis server | CPU usage, connected clients, blocked clients | Is the node congested? |
| Memory | `used_memory`, RSS, buffers, eviction | Are big keys/GC/network driving memory pressure? |
| Persistence | Fork time, AOF fsync, RDB child | Do spikes align with background tasks? |
| Replication | Offset/lag, full resync, buffers | Are replicas keeping up? |
| Cluster | Per-primary CPU/latency, hot slots | Is one shard overloaded? |

### 23.1. Metric Cardinality

Never use **individual Redis key names** as Prometheus labels. With 20 million keys, that causes cardinality explosion in the monitoring backend.

Instead, group by namespace, data type, command, node/role, environment, shard, and cohort. Keep top-N key details only in access-controlled diagnostic reports.

### 23.2. Plot Input Size Against Latency

A helpful chart:

```text
X = HLEN hash
Y = HGETALL execution time / response bytes
group by Redis node and version
```

If latency climbs sharply with HLEN, an O(N) model aligns with the hypothesis. Still rule out confounders like network bandwidth, Redis CPU, data encoding, JVM GC, and field size.

### 23.3. Never Watch Only P50

An API with P50=1 ms and P99=300 ms can badly impact users under load. Redis issues typically show up in **tail latency**, triggered by big commands, forks, AOF I/O, hot keys, or client output buffer pressure.

## 24. Benchmark Design: Keep Measurement Distinct from Guesswork

Command comparisons must use identical datasets and workloads.

### 24.1. Define the Measurement Goal

Example: "The API reads three fields from a 100,000-field Hash; does `HMGET` reduce P99 and network bytes compared to `HGETALL`?"

Do not turn a test into "Redis version A is faster than B" without controlling dataset, CPU, allocator, connections, and client config.

### 24.2. Input Specification

Document:

- Redis version/build, OS, CPU, network, and host/container RAM limit.
- Data structure and encoding (`OBJECT ENCODING`).
- N = fields/elements/keys count.
- B = byte sizes per element and response.
- Uniform data vs. outliers.
- Read/write ratio and key distribution (uniform, Zipf/hot key).
- Concurrency, connection count, pipeline batch size.
- TLS, replica/persistence, Cluster topology.

### 24.3. Warm-Up, Multiple Passes, and Never Mix Tests

Workflow:

1. Initialize dataset on **test** Redis.
2. Warm up client/JVM/network and Redis allocator appropriately.
3. Run workload A and capture throughput/P50/P95/P99/errors.
4. Reset or equalize state before workload B if B mutates data.
5. Run workload B under the same limits/concurrency.
6. Repeat multiple rounds rather than relying on one "fastest" run.
7. Verify correctness of returned data before declaring an optimization win.

### 24.4. Do Not Force Conclusions Strictly from Big-O

For a 3-field Hash, `HGETALL` may be just as fast and simpler than `HMGET` in some contexts. For a 1-million-field Hash, `HGETALL` will likely cause severe issues. The **crossover threshold** depends on workload and environment; determine it via benchmarking rather than rigid dogma.

### 24.5. redis-benchmark and Its Limits

`redis-benchmark` is useful for synthetic load generation:

```bash
redis-benchmark --help
```

Before running, verify command selection, keyspace, and environment safety. A default small-value `GET`/`SET` benchmark does not represent 200,000-field `HGETALL` or cross-region networks.

Avoid chasing peak throughput (requests/s) while ignoring P99, error rates, memory growth, or durability requirements.

## 25. Real-World Command Selection Scenarios

### 25.1. User Profile API

**Requirement:** return name and email; Hash has 60 fields.

| Option | Evaluation |
| --- | --- |
| `HGETALL user:42` | Returns all 60 fields, potentially wasteful bytes |
| Two separate `HGET`s | Small lookups, but two RTTs unless pipelined |
| `HMGET user:42 name email` | One command, exact two fields; usually ideal |

Choose `HMGET` when field semantics match and you want minimal output. Handle `null` for missing fields.

### 25.2. Online Members Dashboard

**Requirement:** check if user 42 is online; Set has 500,000 members.

```redis
SISMEMBER online:users user42
```

Do not call `SMEMBERS online:users` followed by `contains("user42")` in Java.

### 25.3. Leaderboard

**Requirement:** top 20 out of 2 million members:

```redis
ZRANGE game:leaderboard 0 19 REV WITHSCORES
```

Do not use `ZRANGE ... 0 -1` followed by `subList(0,20)` in Java.

### 25.4. Event History

**Requirement:** read 100 events after a Stream ID:

```redis
XRANGE game:events (1700000000000-0 + COUNT 100
```

The starting ID is illustrative; use the real ID from the previous page. Never run `XRANGE game:events - +` on an unbounded stream.

### 25.5. Finding Keys in a Namespace

**Requirement:** an SRE inspects `cache:product:*` keys.

```redis
SCAN 0 MATCH cache:product:* COUNT 200
```

Iterate by cursor, rate-limit, and handle duplicates. Never switch to `KEYS cache:product:*` on a primary holding tens of millions of keys.

### 25.6. Deleting a Large Hash

**Requirement:** remove a Hash with millions of fields from the keyspace.

```redis
UNLINK cache:giant-hash
```

Usually worth preferring over `DEL` to avoid prolonged synchronous freeing; still monitor background freeing and check correctness if other clients read concurrently.

### 25.7. Counting Set Intersection

**Requirement:** are at least 100 users in all three groups?

```redis
SINTERCARD 3 members:active members:paid members:region:vn LIMIT 100
```

If it returns `100`, you know cardinality is **at least 100**, not necessarily equal to 100. This caps counting work without returning user lists.

### 25.8. Huge Key Yet Simple Command

**Requirement:** `GET` a 25 MiB JSON on every API request.

Even though `GET` lookup is ~`O(1)`, 25 MiB/response creates bandwidth/GC risk. Consider storing large objects outside Redis, splitting metadata, capping payloads, or caching a compact summary.

## 26. Runbook When Redis Is Slow: From Evidence to Change

### Step 1 — Verify Scope

Determine:

- Only one API or all services?
- Only one Redis node or the entire cluster?
- Did P50 rise or only P99?
- Only reads or writes?
- Did it start alongside a deploy, traffic spike, AOF rewrite, RDB save, or failover?

### Step 2 — Collect Redis Metrics

```redis
INFO commandstats
INFO stats
INFO memory
INFO clients
INFO persistence
INFO replication
SLOWLOG GET 20
LATENCY LATEST
```

Run with an authorized read account and keep sensitive data out of logs.

### Step 3 — Tie Commands to N, M, and Bytes

If `cmdstat_hgetall` rises:

- Which Hash keys are called?
- How large is `HLEN`?
- How many response bytes?
- Can it switch to `HGET`/`HMGET` or `HSCAN`?

If `cmdstat_zrange` rises:

- What are page size and offset?
- Are there `0 -1` or very deep `LIMIT offset` calls?
- Is the same top-K repeated without caching?

If `SCAN` spikes:

- Is an inventory worker running too frequently?
- What are `COUNT`, call count, and QPS?
- Is the entire cluster being scanned simultaneously?

### Step 4 — Rule Out Non-Complexity Causes

Check:

- Redis CPU/core saturation and host noisy neighbors.
- Network RTT/packet loss/TLS.
- Client connection pool wait and JVM GC.
- Fork latency, AOF fsync, persistence child.
- Replica lag, Cluster reshard/failover.
- Container CPU throttling/cgroup memory pressure.

Do not refactor data structures just because P99 rose if the real cause is CPU throttling on the Redis primary or cross-zone networking.

### Step 5 — Test Minimal Changes

Some options:

| Cause | Possible change | Risk to verify |
| --- | --- | --- |
| Large `HGETALL` | `HMGET` exact fields | Does the API need any other fields? |
| Large `SMEMBERS` | `SISMEMBER` or `SSCAN` | Does pagination require ordering? |
| `LRANGE 0 -1` | Bound range | Are we dropping data clients actually need? |
| Unbounded `ZRANGE` | Small top-K/page, seek cursor | Score ties, concurrent updates |
| Frequent `KEYS` | Budgeted `SCAN` | Duplicates/misses during scan |
| Large key `DEL` | `UNLINK` | Async freeing and memory pressure |
| High-RTT multi-GET | Bounded pipeline/MGET | Memory buffers and Cluster slots |
| Lua scanning full Set | Incremental index/aggregate | Atomicity and invariants |
| Hot key | Cache, replica read, app sharding | Staleness/correctness |

### Step 6 — Validate Against SLOs

After changes, compare:

- P50/P95/P99.
- QPS and error/timeout rates.
- Redis `usec_per_call`, slowlog count.
- Response bytes and JVM GC.
- Memory/evictions and replica lag.
- Business correctness (no lost/duplicated/missing data).

**Performance optimization that breaks correctness is not a successful optimization.**

## 27. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Redis is in RAM so every command is O(1)." | Many commands traverse collections, process ranges, or return huge bytes |
| "O(1) means latency is always constant." | Network, value bytes, allocator, and contention still vary |
| "N in Big-O always means total Redis keys." | N depends on the specific command/data structure |
| "HGETALL is as fast as HGET." | HGETALL is O(N) in field count |
| "SMEMBERS is free because Set lookup is O(1)." | O(1) membership differs from returning the whole Set in O(N) |
| "LRANGE 0 -1 and 0 19 are about the same." | Returned element counts can differ massively |
| "ZRANGE is always fast because Sorted Set is O(log N)." | Returning M members costs O(M); deep offsets add traversal cost |
| "XRANGE without COUNT auto-batches." | Can return every entry in range |
| "SCAN 0 COUNT 100 always returns 100 keys." | COUNT is only a hint |
| "SCAN makes total work O(1)." | A full iteration remains O(N) |
| "SCAN provides stable pagination." | No snapshot; can duplicate or miss keys |
| "Pipelining cuts Redis CPU proportionally to commands." | Mainly cuts RTT; total server work still remains |
| "MULTI/EXEC cannot slow Redis down." | Commands inside EXEC still consume CPU and build replies |
| "Lua runs server-side so any loop is fast." | A long script can block all other clients |
| "BLPOP blocking 5s means the main thread stalls 5s." | Client waits; Redis event loop keeps serving other commands |
| "DEL of one key is always O(1)." | Freeing large aggregates scales with nested element count |
| "UNLINK drops OS memory immediately." | Background freeing and allocator retention can delay it |
| "A hot hash slot auto-scales across primaries." | Each slot belongs to one primary at a time |
| "SLOWLOG measures full network RTT." | Mainly measures execution time, excluding client I/O |
| "usec_per_call is P99." | It is an average; use percentiles/slowlog |
| "Small count guarantees small response." | One element can carry a giant payload |
| "A 100-byte GET benchmark represents all workloads." | Must test real input/output sizes and hot-key skew |

## 28. Self-Check Exercises

### Exercise 1 — HGETALL

A Hash has 200,000 fields; the API only needs `name` and `phone`. Which command fits?

**Answer:** `HMGET key name phone`; do not use `HGETALL`.

### Exercise 2 — Set Membership

A Set has one million members. How do you check whether `u123` is in the Set?

**Answer:** `SISMEMBER key u123`, not `SMEMBERS`.

### Exercise 3 — Response Size

Two `GET` requests: one value is 1 KiB and the other is 10 MiB. Lookup Big-O is similar, so will latencies always match?

**Answer:** No. Response bytes, network transfer, and client allocation differ vastly.

### Exercise 4 — SCAN

`SCAN 0 COUNT 100` returns 0 keys and cursor 51. Should you stop?

**Answer:** No; continue `SCAN 51 ...` until cursor 0 or job budget reached.

### Exercise 5 — Full Iteration

Redis holds 10 million keys. Is a full cursor-based `SCAN` O(1) or O(N)?

**Answer:** Scanning everything is `O(N)` total even though each step is small.

### Exercise 6 — ZRANGE

A Sorted Set has 1 million members. Do `ZRANGE key 0 19` and `ZRANGE key 0 -1` have the same output cost?

**Answer:** No. The first returns at most 20; the second can return all one million.

### Exercise 7 — Deep Offset

Why can `ZRANGE key -inf +inf BYSCORE LIMIT 800000 20` be slow?

**Answer:** Redis may traverse/skip vast numbers of elements before reaching the 20 returned members.

### Exercise 8 — Score Cursor

If seek pagination tracks only the last score, what happens when many members share the same score?

**Answer:** Items can be skipped or duplicated; a member tie-breaker and suitable pagination contract are needed.

### Exercise 9 — Stream

What is the risk of `XRANGE events - +` on a massive Stream?

**Answer:** Returns huge entry counts/bytes. Use `COUNT` and exclusive cursor IDs.

### Exercise 10 — SINTERCARD

`SINTERCARD 2 a b LIMIT 100` returns 100; is the true intersection necessarily exactly 100?

**Answer:** No. It may be larger; counting stops upon hitting the limit.

### Exercise 11 — Pipelining

Does pipelining 1,000 `HGETALL` calls on a huge Hash turn them into 1 `HGETALL`?

**Answer:** No. Redis still executes 1,000 commands and may produce massive output.

### Exercise 12 — Lua

A Lua script calls `SMEMBERS` on a 1-million-member Set and loops over all items. What is the risk?

**Answer:** High CPU/memory on Redis; the script executes atomically and can block other clients.

### Exercise 13 — BLPOP

Does `BLPOP jobs 5` waiting the full 5 seconds prove the Redis main thread was blocked for 5 seconds?

**Answer:** No. The client connection waits; Redis keeps serving other commands.

### Exercise 14 — UNLINK

Does `UNLINK giant:hash` immediately drop host memory usage?

**Answer:** Not necessarily. Redis frees allocations on a background thread, and the allocator may also retain pages.

### Exercise 15 — Cluster

Will a hot key on P1 automatically be shared across P2 and P3 just because Redis Cluster has three primaries?

**Answer:** No. Proper sharding/caching/replica reads are required.

### Exercise 16 — Slowlog

`SLOWLOG GET` shows no slow commands, yet the Java API takes 300 ms. What could cause this?

**Answer:** Network RTT, connection pool, response payload, JVM GC, application code; slowlog excludes client I/O.

### Exercise 17 — SLOWLOG Units

Is `slowlog-log-slower-than=10000` equal to 10 ms or 10 s?

**Answer:** 10 ms because the value is in microseconds.

### Exercise 18 — commandstats

`INFO commandstats` shows `usec_per_call=300`. Does that mean P99 is 300 microseconds?

**Answer:** No. That is average execution time per command.

### Exercise 19 — Big Key vs. Hot Key

A 1 KiB String key receives 50,000 GET/s. Is it a big key or a hot key?

**Answer:** Primarily a **hot key**; small size, high QPS.

### Exercise 20 — Big Key That Is Not Hot

A 5-million-member Set gets only one `SMEMBERS` per day. Can it cause a spike?

**Answer:** Yes. A single call processes/returns the whole Set; low frequency does not eliminate tail-latency spikes.

### Exercise 21 — Page Count and Byte Budget

A page returns only 30 items, each 2 MiB. Roughly what is the minimum response size?

**Answer:** Around 60 MiB payload before protocol/metadata; bound bytes, not just count.

### Exercise 22 — Hash Encoding

If a Hash has 5 fields, is `HGETALL` usually acceptable?

**Answer:** Possibly, if value sizes are small and all fields are needed. Measure rather than banning blindly.

### Exercise 23 — Keyspace Inventory

Why is `SCAN` unsuitable for paginating user lists like SQL `ORDER BY createdAt LIMIT ...`?

**Answer:** SCAN has no stable ordering/snapshot; use a timestamp/rank index for pagination.

### Exercise 24 — Correctness

An optimization splits an atomic transaction into 100 batches, causing partial updates on failure. Is it successful?

**Answer:** No, if the original invariant required atomicity. Redesign or preserve correct semantics.

## 29. Pre-Production Command Selection Checklist

- [ ] Defined **N, M, B** for every command in the application path.
- [ ] Separated lookup complexity, scanned element count, and response bytes.
- [ ] Verified actual max cardinality/bytes for every key/collection.
- [ ] Avoided `HGETALL` when API needs only a few fields from a large Hash.
- [ ] Avoided `SMEMBERS` to test membership; used `SISMEMBER` instead.
- [ ] Avoided `LRANGE 0 -1` or `ZRANGE 0 -1` on unbounded collections.
- [ ] Used business-appropriate ranges/counts with both item limits and byte budgets.
- [ ] Tested deep-offset impact of `LRANGE`/`ZRANGE BYSCORE LIMIT` if exposed by the API.
- [ ] Designed cursor/seek pagination and policies for mutating data.
- [ ] Used `XRANGE/XREAD COUNT` and proper retention instead of scanning entire Streams.
- [ ] Avoided `KEYS *` in production; rate-limited `SCAN` and handled duplicates.
- [ ] Understood full `SCAN` iteration remains O(N) and COUNT is only a hint.
- [ ] Never stuffed million-element set results into one HTTP response.
- [ ] Considered `SINTERCARD LIMIT` when only threshold cardinality is needed.
- [ ] Evaluated Lua/Functions cost across subcommands, loops, and payloads.
- [ ] Kept pipelines bounded to avoid giant batches and output buffer pressure.
- [ ] Understood pipelining is not a transaction, and transactions do not optimize CPU.
- [ ] Distinguished client-blocking commands from execution-thread-blocking commands.
- [ ] Evaluated `UNLINK` and lazyfree over `DEL` when removing large keys.
- [ ] Bounded `SETBIT` offsets/bitmap sizes and `BITCOUNT` ranges on large bitmaps.
- [ ] Verified same-slot constraints for multi-key commands in Cluster.
- [ ] Measured hot keys/hot slots and memory/CPU per primary, not just cluster-wide.
- [ ] Collected `SLOWLOG`, `INFO commandstats`, Redis latency, and app P99.
- [ ] Measured network bytes, client pool wait, and JVM GC on large replies.
- [ ] Benchmarked with representative workloads, warm-up, percentiles, error rates, and pinned versions.
- [ ] Enforced ACL/TLS and sanitized sensitive content from slowlogs/metrics.
- [ ] Tested correctness, idempotency, concurrent updates, and failover after optimization.
- [ ] Maintained a runbook for when data sizes/key counts exceed forecasts.

**Key takeaway:** A Redis command is not "fast" merely because its Big-O is low. Always clarify **how many keys/fields/members are processed**, **how many bytes are transferred**, and **how long the command can occupy the Redis execution thread**. With large data, favor narrow lookups (`HGET`, `SISMEMBER`, `ZSCORE`), bounded range queries (`LRANGE`, `ZRANGE`, `XRANGE`), budgeted background `SCAN`, and avoid full-collection dumps. Finally, measure P99 and verify correctness on real workloads: **Big-O guides the choice, operational measurements confirm it**.

## References

- [Redis — Command reference: complexity and syntax per command](https://redis.io/docs/latest/commands/)
- [Redis — HGETALL: O(N) in Hash field count](https://redis.io/docs/latest/commands/hgetall/)
- [Redis — HSCAN: O(1) per call, O(N) full iteration](https://redis.io/docs/latest/commands/hscan/)
- [Redis — SCAN: cursor, COUNT, MATCH, and iteration guarantees](https://redis.io/docs/latest/commands/scan/)
- [Redis — LRANGE: O(S+N) cost](https://redis.io/docs/latest/commands/lrange/)
- [Redis — Sorted Set: O(log N + M) range performance](https://redis.io/docs/latest/develop/data-types/sorted-sets/)
- [Redis — ZRANGE: range, BYSCORE, REV, and LIMIT](https://redis.io/docs/latest/commands/zrange/)
- [Redis — ZRANGEBYSCORE: large LIMIT offsets increase traversal cost](https://redis.io/docs/latest/commands/zrangebyscore/)
- [Redis — SINTERCARD: LIMIT stops at count threshold](https://redis.io/docs/latest/commands/sintercard/)
- [Redis — XADD: adding entries and trimming](https://redis.io/docs/latest/commands/xadd/)
- [Redis — XRANGE: COUNT and reading by Stream ID](https://redis.io/docs/latest/commands/xrange/)
- [Redis — XREAD: COUNT, BLOCK, and waking clients cost](https://redis.io/docs/latest/commands/xread/)
- [Redis — DEL: aggregate deletion cost depends on nested items](https://redis.io/docs/latest/commands/del/)
- [Redis — UNLINK: background-thread memory freeing](https://redis.io/docs/latest/commands/unlink/)
- [Redis — SLOWLOG: measures execution time only, excludes client I/O](https://redis.io/docs/latest/commands/slowlog/)
- [Redis — INFO commandstats and latency fields](https://redis.io/docs/latest/commands/info/)
- [Redis — LATENCY DOCTOR: detecting latency events](https://redis.io/docs/latest/commands/latency-doctor/)
- [Redis — Pipelining: reducing RTT and memory risks](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis — Lua scripting: atomicity and blocking semantics](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis — Redis Cluster specification and multi-key operations](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
