# Command Complexity and Input Data Size in Redis

> **Chapter:** Processing Architecture  
> **Scope:** Redis as a key-value system with String, Hash, Set, Sorted Set, List, and Streams; impact of element count, value size, and returned payload size on latency.

Redis is often chosen because common read/write operations have very low processing time. Yet the statement "Redis is very fast" holds true only when we understand **which command is called, how many elements it must traverse, how large each element is, and how much data must be sent back to the client**. A `GET` reading a tiny value behaves very differently from a `GET` on a multi-dozen-megabyte string; an `HGET` on one field is very different from an `HGETALL` on a Hash with hundreds of thousands of fields.

After this lesson, learners will be able to:

- Read Big-O notation in Redis command documentation and identify the exact input variables.
- Estimate the impact of **key count**, **elements per key**, **returned element count**, and **bytes transferred**.
- Distinguish processing cost inside Redis from latency observed by a Java application.
- Spot commands that can delay other requests and select bounded data-access patterns.
- Use empirical measurements to validate assumptions before putting a data structure under production load.

## 1. What Question Does Big-O Answer?

Big-O describes the **growth rate of cost** as input size increases. The notation does not directly tell you how many microseconds or milliseconds a command takes.

| Notation | Practical Meaning | Examples in Redis |
| --- | --- | --- |
| `O(1)` | Theoretical cost does not grow with the number of elements examined | `GET` key lookup; `HLEN`; `LLEN` |
| `O(log N)` | Cost grows slowly as the collection grows | Adding one member to a Sorted Set with `ZADD` |
| `O(N)` | Cost grows proportionally with the elements processed | `HGETALL`, `SMEMBERS`, `KEYS` |
| `O(log N + M)` | Locate starting position, then output `M` results | `ZRANGE` |
| `O(S + M)` | Walk to starting offset, then read `M` elements | `LRANGE`, where `S` is distance to the start offset |

**Always read the exact definition of `N` for each command.** In `KEYS`, `N` is the number of keys scanned in the keyspace; in `HGETALL`, it is the number of fields in one Hash; in `ZRANGE`, it is the number of members in one Sorted Set. You cannot compare the cost of two commands solely by looking at `O(N)` without knowing what `N` represents and its actual size.

This lesson uses the following symbols:

| Symbol | Quantity |
| --- | --- |
| `K` | Number of keys passed to a multi-key command (`MGET`, `DEL`, etc.) |
| `N` | Total number of elements in the collection or keyspace examined, depending on command |
| `M` | Number of output elements or elements requested for processing |
| `S` | Distance to the starting position of a List slice |
| `B` | Number of bytes in input data and/or reply payload |
| `R` | Number of command round trips from client to server |

### 1.1. `O(1)` Does Not Mean "Free"

For example, `GET product:17` is commonly described as `O(1)` because Redis looks up one key in a hash table; however, the value might be 200 bytes or 20 MB. The lookup has the same complexity class, while building/transmitting/decoding the reply and allocating memory on the client are heavily affected by `B`.

Similarly, `HGETALL` is described as `O(N)` in the number of Hash fields, yet each field could hold a very long value. You must account for both field count **and** total bytes processed. Big-O in command documentation generally summarizes the core algorithm; it does not represent the entire wall-clock time of an application request.

### 1.2. From Command Time to Application Time

A useful qualitative model:

```text
T_response ≈ T_network_round_trip
           + T_queue_on_server
           + T_execute_command(N, M, B)
           + T_transfer_reply(B)
           + T_decode_and_process_on_client(B)
```

This is a model for analyzing causes, **not a strictly independent additive formula** because phases can overlap. With sequential calls, network round-trip cost repeats `R` times. `Pipelining` reduces network round trips, but **does not alter the Big-O complexity of each command**; sending an oversized batch can also create processing and memory pressure on both server and client.

Redis executes the logic of most commands on its main execution thread, even though Redis versions include separate I/O and background mechanisms. Consequently, an operation traversing or freeing too much data can force other requests on the same node to wait. Watch not only average duration, but also **p95/p99 latency** when unusual commands occur.

## 2. Complexity Tables by Data Type

The complexities below follow Redis documentation for common usage; some hash-table operations represent average/expected complexity, and internal encodings can change constant factors and execution paths.

### 2.1. String, Hash, and Set

| Command | Primary Complexity | Watch Out For |
| --- | --- | --- |
| `GET key` | `O(1)` lookup | `B`: large values produce large replies |
| `SET key value` | `O(1)` per command docs | `value` size, allocation/deallocation, and persistence |
| `MGET key1 ... keyK` | `O(K)` | Total reply bytes across `K` keys |
| `HGET key field` | Typically `O(1)` | Hash internal encoding and field/value sizes |
| `HSET key field value` | Typically `O(1)` for one field | Number of fields in command, allocation, and encoding |
| `HLEN key` | `O(1)` | Returns field count only; does not read values |
| `HGETALL key` | `O(N)` where `N` is field count | Returns **all** fields and values |
| `HKEYS key`, `HVALS key` | `O(N)` | Outputs all field names or all values |
| `SISMEMBER key member` | Typically `O(1)` | Single-member lookup |
| `SADD key member...` | Typically `O(1)` per member | Cost scales with number of members passed |
| `SCARD key` | `O(1)` | Returns member count without listing members |
| `SMEMBERS key` | `O(N)` | Returns the entire Set, which may be very large |

Business example: if you only need a user's name, `HGET profile:17 name` has a much narrower work scope than `HGETALL profile:17`. Even if the Hash currently has 10 fields, calling `HGETALL` on every read path becomes a problem if future features add thousands of fields to the same key.

### 2.2. List, Sorted Set, and Streams

| Command | Primary Complexity | Watch Out For |
| --- | --- | --- |
| `LPUSH` / `RPUSH` | `O(M)` for `M` pushed elements | A single bulk push still does work proportional to element count |
| `LPOP` / `RPOP` (single element) | `O(1)` | Popping multiple elements scales with elements popped |
| `LLEN key` | `O(1)` | Does not read elements |
| `LRANGE key start stop` | `O(S + M)` | Starting offset and **number of returned elements** |
| `ZADD key score member` | `O(log N)` per member | Inserting/updating many members accumulates cost |
| `ZCARD key` | `O(1)` | Counts members only |
| `ZCOUNT key min max` | `O(log N)` | Counts within a score range without outputting all members |
| `ZRANGE key start stop` | `O(log N + M)` | `M` is returned members; `REV` and `WITHSCORES` increase reply size |
| `XADD` | Typically `O(1)` when appending one entry | Entry payload size, storage, and trimming if used |
| `XRANGE` | `O(log N + M)` | Bound with `COUNT` to avoid fetching too many entries |

**Note on `LRANGE`:** Redis documents `S` as the distance from `start` to the head of small Lists, or to the nearer end (`HEAD`/`TAIL`) for large Lists. Thus checking `stop - start` alone is insufficient. Likewise, `LRANGE feed 0 -1` can return *every* element; a range starting at index 0 is still slow if `M` is huge.

**Note on `ZRANGE`:** `ZRANGE leaderboard 0 19 REV WITHSCORES` uses a Sorted Set to fetch up to the top 20 members; cost scales with `log N + 20`. `ZRANGE leaderboard 0 -1` returns all `N` members instead, where serializing output can dominate lookup cost. Complexities of range variants, including `LIMIT` and deep offsets, should be checked in the documentation for your exact command and Redis version.

With Streams, having a fast `XADD` alone does not guarantee the whole pipeline is fast: entry size, entry batch counts pulled via `XREAD`/`XRANGE`, consumer backlog, and trimming policies also determine real load.

### 2.3. Keyspace-Related Operations

| Command | Primary Complexity | Risk |
| --- | --- | --- |
| `EXISTS key1 ... keyK` | `O(K)` | Checking many keys still scales linearly in `K` |
| `TTL key`, `EXPIRE key seconds` | `O(1)` | TTL does not automatically break up freeing a massive value |
| `KEYS pattern` | `O(N)` with `N` keys in scanned scope | Scans the keyspace in one command and can return a massive key list |
| `SCAN cursor ...` | `O(1)` per call per docs, `O(N)` for a full pass | `COUNT` is a hint; returned count per call is not fixed |
| `DEL key1 ... keyK` | Scales with keys; deleting each collection can take `O(N)` in element count | Freeing a large structure can occupy the command execution thread |
| `UNLINK key1 ... keyK` | Roughly `O(1)` per key to unlink from keyspace | Memory reclamation moves to background; still consumes resources |

Note on `DEL` complexity: deleting a String key is documented as `O(1)`; deleting a List/Set/Sorted Set/Hash can take time proportional to the number of elements in that structure. With multiple keys, you must sum the cost across all keys rather than assuming every `DEL` is `O(1)`.

## 3. Input Data Size Has Multiple Dimensions

There are at least four measurements to track, because **one large key** and **many small keys** create very different load profiles.

1. **Key count (`key count`)**: affects keyspace-scanning operations like `KEYS`, a full `SCAN` pass, and metadata management.
2. **Elements per key (`cardinality`)**: how many fields a Hash holds; how many members in a Set/ZSet; how many entries in a List/Stream. This is the input size for collection-scanning commands.
3. **Per-element size and total payload (`B`)**: 1,000 fields at 20 bytes each behave very differently from 1,000 fields at 50 KB each.
4. **Requested result size (`M`) and call frequency (`R`)**: fetching 20 items per second differs sharply from fetching 200,000 items hundreds of times per second.

Hypothetical illustrative examples (not benchmarks):

| Data | Query | Assessment |
| --- | --- | --- |
| 15-field small Hash | `HGETALL` | `O(15)`; may be reasonable if every field is genuinely needed |
| 500,000-field Hash | `HGETALL` | `O(500,000)`; massive reply, reconsider storage model and API |
| 2M-member Sorted Set | `ZRANGE ... 0 19 REV` | `O(log N + 20)`; well suited for a top-20 API |
| 2M-member Sorted Set | `ZRANGE ... 0 -1` | `M = N`; dumping the entire dataset can hurt latency |
| 100-byte String | `GET` | `O(1)` lookup, tiny payload |
| 30 MB String | `GET` | Still `O(1)` lookup by key count, but transferring/reading 30 MB is resource-heavy |

### 3.1. How Internal Storage Representation Affects Cost

Redis picks internal structures by data type and size: for instance, small Hashes may use a compact encoding like `listpack`, switching to a hash table once thresholds are crossed; Lists and Sorted Sets likewise use encodings suited to their functions. Optimizing memory can trade off linear scans on small collections. Therefore, Big-O tables guide command selection, while concrete latency should be measured on your target Redis version and actual data.

In particular, a key with just a few elements that are several megabytes each still strains network and memory; conversely, millions of tiny keys make keyspace scans expensive. Track **bytes** alongside **cardinality**.

## 4. Common Mistakes in Application Code

### 4.1. Fetching Everything and Filtering in Java

```text
HGETALL cart:customer:17
SMEMBERS active:sessions
LRANGE activity:customer:17 0 -1
ZRANGE ranking:season 0 -1
```

These commands force Redis to process and return every element, after which the Java client allocates objects and filters or slices them. Applying `LIMIT 20` in Java **after receiving the reply** does not reduce the data Redis already sent.

Narrow the query inside Redis according to data type:

```text
HGET cart:customer:17 item-count
LRANGE activity:customer:17 0 49
ZRANGE ranking:season 0 19 REV WITHSCORES
SCARD active:sessions
```

`SCARD` replaces `SMEMBERS` only when the use case needs the **count**, not the actual member list. If you must iterate through an entire Set, use `SSCAN` across multiple calls and design duplicate handling.

### 4.2. Using `KEYS` on Request Paths

Suppose endpoint `/sessions/active` executes:

```text
KEYS session:*
```

Redis must scan the keyspace and may return a huge key list; one HTTP request can stall other requests. Use `SCAN` when **administrative/incremental scanning is required**; if the application frequently looks up sessions by user, maintain a dedicated index (for instance, a Set mapping user → session ID) and manage index consistency. `SCAN MATCH session:*` still incurs full keyspace traversal work over the scan and does not turn it into an indexed lookup.

```text
SCAN 0 MATCH session:* COUNT 200
```

The command returns a **new cursor** and a batch of keys that may be empty. The client must keep passing the returned cursor until Redis returns cursor `0`. `COUNT 200` is only a work hint per call, not a guarantee of exactly 200 results. Keys may appear more than once, and concurrent mutations during scanning mean the result set is not a consistent snapshot. Processing should be idempotent or deduplicated per business requirements.

### 4.3. Deleting a Huge Key with `DEL`

Suppose `cache:segments:2026` is a Hash containing millions of fields. `DEL cache:segments:2026` does not merely remove the key name; Redis may have to free many memory allocations belonging to that structure. If the goal is to detach the key from the keyspace quickly and reclaim memory gradually, consider:

```text
UNLINK cache:segments:2026
```

`UNLINK` removes the key from the keyspace so subsequent commands can no longer read it; memory freeing happens asynchronously. That **does not eliminate total cost**: background processing still uses CPU/memory, and freed RAM may not drop immediately. When deleting large numbers of keys, still break work into sensible batches.

### 4.4. Fast Individual Reads Yet Slow Overall Request

For instance, a Java service sequentially executes 300 `HGET` calls, one network round trip each. Each `HGET` may be tiny on the server, yet total network round-trip time dominates. `HMGET` across multiple fields of the same Hash or pipelining independent commands can cut round trips. Decisions still depend on total bytes and batch size; bundling too many fields at once can create a huge reply and spike peak memory.

Likewise, Lua scripts or transactions do not turn an `O(N)` loop over `N` elements into `O(1)`. A long-running script can hold the command execution thread for its entire runtime.

## 5. Design Scenario: Activity Feed and Leaderboard

A product has two features:

- **Activity feed** per user: displays the 50 newest events, with bounded history.
- **Score leaderboard**: displays the top 20 leaders, with continuously updated scores.

### 5.1. Feed: Bound Data at Both Write Time and Read Time

```redis
LPUSH feed:user:17 event:1001 event:1002 event:1003
LTRIM feed:user:17 0 999
LLEN feed:user:17
LRANGE feed:user:17 0 49
```

In this design, `LPUSH` inserts new events at the **head** of the List, `LTRIM` keeps at most 1,000 leading elements, and `LRANGE 0 49` fetches up to the 50 newest events. If writing with `RPUSH` to the tail instead, read and trim directions must be adjusted accordingly.

A consistent write/read pattern keeping at most the 1,000 most recent events:

```redis
LPUSH feed:user:17 event:1004
LTRIM feed:user:17 0 999
LRANGE feed:user:17 0 49
```

`LTRIM` removes elements outside the kept range, so its cost depends on how many elements are evicted. If a List has grown huge or each trim must discard many items, that operation should also be measured. For event histories requiring consumer groups and replay, consider Redis Streams (`XADD`, `XREADGROUP`, bounded `XRANGE`) instead of treating List as a full-featured queue.

### 5.2. Leaderboard: Bound Output Directly in Redis

```redis
ZADD leaderboard:weekly 230 user:17 210 user:42 200 user:8
ZINCRBY leaderboard:weekly 10 user:42
ZCARD leaderboard:weekly
ZRANGE leaderboard:weekly 0 19 REV WITHSCORES
```

`ZADD`/`ZINCRBY` update members in a Sorted Set; querying the top 20 uses the maintained ordering directly without pulling all members into Java to sort. To look up an individual user's result, use `ZSCORE`/`ZRANK` or `ZREVRANK` as required.

**Cost does not lie in the word "sorted" or "list" in the structure name.** It lies in the concrete operation: finding one member, reading a small page, dumping the entire collection, or rebuilding rankings repeatedly.

### 5.3. Java Example with Jedis

```java
import redis.clients.jedis.Jedis;
import java.util.List;

public class RedisPageExample {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // Read only the required field.
            String displayName = jedis.hget("profile:17", "displayName");

            // Bound output in Redis: at most 50 elements.
            List<String> events = jedis.lrange("feed:user:17", 0, 49);

            System.out.printf("name=%s, pageSize=%d%n", displayName, events.size());
        }
    }
}
```

This snippet illustrates query behavior and omits connection pooling, network error handling, timeouts, and payload limits. In real applications, configure connections and timeouts per environment; pagination must also handle ordering and concurrent mutations appropriately for UI requirements.

## 6. Observing Complexity with Redis Tools

Big-O helps **predict which commands will degrade as data grows**. Measurement confirms that behavior under realistic workloads.

| What You Need to Know | Tool / Command | Caveat When Interpreting |
| --- | --- | --- |
| What type is a key? | `TYPE key` | Does not reflect size |
| Cardinality? | `STRLEN`, `HLEN`, `LLEN`, `SCARD`, `ZCARD`, `XLEN` | `STRLEN` counts String bytes; the others count elements |
| Estimated RAM footprint of a key? | `MEMORY USAGE key` | Includes overhead; samples aggregate types by default |
| Executed command statistics? | `INFO commandstats` | Cumulative numbers; compare over time intervals |
| Which commands run slowly on the server? | `SLOWLOG GET 10` | Measures command execution time only, **excluding** network I/O |
| Any unusual latency events? | `LATENCY DOCTOR` | Depends on latency/event monitoring configuration |
| Which keys/collections are abnormally big? | `redis-cli --bigkeys` | Performs keyspace scanning and extra measurement calls; watch load impact |

Example read-only commands to inspect a key:

```redis
TYPE feed:user:17
LLEN feed:user:17
MEMORY USAGE feed:user:17
INFO commandstats
SLOWLOG GET 10
```

Per documentation, `MEMORY USAGE` on collections estimates by sampling; `MEMORY USAGE key SAMPLES 0` inspects all nested elements and can be very slow on large keys. Do not use full-sample inspection unconditionally on frequent request paths.

To verify assumptions, generate test data **in an isolated test environment** at multiple scales (e.g., 100, 10,000, 100,000 elements), run the same command, and record:

1. Key element count and total reply size.
2. Command duration in Redis (if logged in Slow Log) and end-to-end client latency.
3. p50, p95, p99 latency under concurrent client access.
4. CPU, memory, network bandwidth, and memory-reclamation pressure.

Never conclude "command A is always faster than command B" from a single run: data shape, internal encoding, Redis version, network state, host conditions, and measurement methodology all influence outcomes.

## 7. Small Lab Exercise Runnable on a Dedicated Redis Instance

Run on a test instance. All keys use prefix `lab:complexity:` to avoid colliding with other data.

```redis
HSET lab:complexity:profile:17 name An tier gold city Hue
HLEN lab:complexity:profile:17
HGET lab:complexity:profile:17 name
HGETALL lab:complexity:profile:17

LPUSH lab:complexity:feed:17 evt-1 evt-2 evt-3 evt-4
LLEN lab:complexity:feed:17
LRANGE lab:complexity:feed:17 0 1

ZADD lab:complexity:ranking 90 user-1 110 user-2 100 user-3
ZCARD lab:complexity:ranking
ZRANGE lab:complexity:ranking 0 1 REV WITHSCORES

SCAN 0 MATCH lab:complexity:* COUNT 10
MEMORY USAGE lab:complexity:profile:17
```

Questions to explain to yourself:

- How do `HLEN` and `HGETALL` differ in data read and returned?
- If `lab:complexity:ranking` grows to 100,000 members while still fetching only the top 2, which term of `O(log N + M)` changes?
- Why might a single `SCAN` call not return all three keys? When does the scan loop finish?
- If each Hash field grows from a few bytes to several megabytes, what factor besides field count makes `HGETALL` slower?

When finished, clean up only your lab keys:

```redis
UNLINK lab:complexity:profile:17 lab:complexity:feed:17 lab:complexity:ranking
```

Do not use `FLUSHDB`, `FLUSHALL`, or `KEYS *` to clean up labs on shared instances.

## 8. Command-Selection Guidelines for System Design

| When the Requirement Is... | Recommended Approach | What Else to Check |
| --- | --- | --- |
| Fetch one attribute | `HGET`, or `HMGET` for a small set of fields | Payload and requested field count |
| Count elements | `HLEN` / `SCARD` / `LLEN` / `ZCARD` / `XLEN` | Never fetch an entire collection just to count it |
| Fetch first 20 rows | `LRANGE` or `ZRANGE` with explicit bounds | `start` offset, returned element count, per-element size |
| Scan keyspace for operational tasks | Iterate `SCAN` by cursor | Duplicates, concurrent mutations, round count, and total load |
| Scan fields/members of a large collection | `HSCAN` / `SSCAN` / `ZSCAN` in batches | `COUNT` is a hint; compact encodings may return many elements in one step |
| Delete a huge collection | Consider `UNLINK` | Background cleanup cost, RAM pressure, keys per batch |
| Find top N by score | `ZRANGE ... REV` on a Sorted Set | Result size and update frequency |
| Query multiple keys from the app | Batch/pipeline where appropriate | Round trips, batch size, Redis Cluster rules |

A practical decision checklist applicable to most Redis requirements:

1. **Define the minimal result** the API truly needs: one field, a count, 20 members, or the full dataset?
2. **Identify variables `N`, `M`, `K`, `B`** in the proposed command, including projected growth over coming months.
3. **Check the complexity of the exact command and options** in Redis docs; examine cost on large collections.
4. **Enforce limits on the Redis side** when fetching data: ranges, counts, collection caps; avoid loading everything and slicing in the client.
5. **Measure real latency** under concurrent load and production-like payloads, inspecting p95/p99 alongside Slow Log and memory/network metrics.
6. **Account for indirect work**: deleting large keys, trimming, scripts, transactions, large pipelines, persistence, and memory reclamation.

In Redis Cluster, keys can be distributed across hash slots; certain multi-key operations only work when keys belong to compatible slots. Cluster distributes load across nodes, yet does not magically make a command processing one gigantic collection on a single node lightweight. Partition and key design must also account for hot keys and skewed element counts.

## 9. Self-Check

**Question 1.** An `HGETALL` returns 500,000 fields, while `HLEN` merely returns the number 500,000. Why do cost and reply size differ so dramatically even though both touch the same key?

**Question 2.** Can `MGET` across 100 keys be considered `O(1)` simply because a single `GET` is `O(1)`? Distinguish multi-key processing complexity from round-trip count.

**Question 3.** If `ZRANGE` returns 20 members from a Sorted Set of 1 million members, what are `log N` and `M`? What happens when switching to `ZRANGE ... 0 -1`?

**Question 4.** Why is `SCAN` better suited than `KEYS` for incremental traversal, yet a complete `SCAN` pass is still `O(N)`? Why must callers handle duplicate results?

**Question 5.** When Slow Log shows no `GET` commands yet a Java application still sees slow requests, what factors outside Redis command execution time should be investigated?

**Answer hints:** (1) `HLEN` reads metadata only, whereas `HGETALL` must serialize and emit all fields and values; (2) `MGET` is `O(K)` and cuts round trips, without reducing total data transferred; (3) `N` is member count and `M` is returned count—fetching all sets `M = N`; (4) `SCAN` spreads work across multiple calls, a full cycle still traverses the dataset, offers no snapshot guarantee, and can yield duplicates; (5) network, reply size, queuing, client decoding, contention, and background load.

## References

Complexities are cited from the official command reference; consult exact commands and options for your deployed Redis version:

- [Redis command reference](https://redis.io/docs/latest/commands/)
- [SCAN — cursor, COUNT, and traversal guarantees](https://redis.io/docs/latest/commands/scan/)
- [HGETALL — `O(N)` by field count](https://redis.io/docs/latest/commands/hgetall/)
- [LRANGE — `O(S+N)` by offset and slice length](https://redis.io/docs/latest/commands/lrange/)
- [ZRANGE — `O(log(N)+M)`](https://redis.io/docs/latest/commands/zrange/)
- [DEL and UNLINK — differences in memory freeing](https://redis.io/docs/latest/commands/del/) · [UNLINK](https://redis.io/docs/latest/commands/unlink/)
- [SLOWLOG — execution time excluding network I/O](https://redis.io/docs/latest/commands/slowlog/)
- [MEMORY USAGE — sampling and RAM footprint](https://redis.io/docs/latest/commands/memory-usage/)
