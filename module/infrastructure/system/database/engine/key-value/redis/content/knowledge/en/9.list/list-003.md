# LRANGE, LINDEX, LLEN, and LSET in Redis List

A Redis **List** is a data structure that stores an **ordered** sequence of elements, allows duplicate values, and supports inserting, retrieving, or removing elements at both ends. In systems using Redis for caching, simple queues, task lists, or event buffers, applications frequently need to **view a slice**, **read a single position**, **count elements**, or **update an existing element**. The four corresponding commands are **`LRANGE`, `LINDEX`, `LLEN`, and `LSET`**.

In the **List** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, this lesson places these commands in the context of data design, TTL, Java clients, and performance diagnostics. Each Redis command executes atomically at the command level, but **reading length and then reading/modifying by index in separate commands** is still subject to concurrent writers.

**After this lesson, you will be able to:**

1. Distinguish `LRANGE` (read a range), `LINDEX` (read one position), `LLEN` (count), and `LSET` (replace an element).
2. Calculate 0-based indices, handle negative indices, and understand that `stop` in `LRANGE` is **inclusive**.
3. Predict results when a List is empty, a key does not exist, an index is out of bounds, or a key has the wrong data type.
4. Choose commands suitable for large Lists and avoid unsafe index-based pagination/writes when multiple clients modify the List.
5. Practice with `redis-cli` and use the corresponding APIs in Spring Data Redis.

## 1. How Does Redis List Order Elements?

A List looks like this:

```text
Key: lab:list:colors
Index from start:   0        1         2        3        4
Element:          "red"   "green"   "blue"   "yellow"  "black"
Index from end:    -5       -4        -3       -2       -1
```

The **head of the List** is at index `0`; the **tail of the List** is at index `-1`. This ordering matters when using commands:

- `LPUSH key a b`: inserts elements at the **head** of the List, so later arguments end up closer to the head.
- `RPUSH key a b`: appends elements at the **tail** of the List, preserving argument order when appending to the end.
- `LPOP` and `RPOP`: retrieve and **remove** elements from either end.
- `LRANGE` and `LINDEX`: **read-only**, do not consume elements.
- `LSET`: replaces the value at a position, **does not insert** and **does not delete** elements.

Create a fixed List for the examples in this lesson:

```bash
redis-cli DEL lab:list:colors
redis-cli RPUSH lab:list:colors red green blue yellow black
redis-cli LRANGE lab:list:colors 0 -1
```

The List now contains exactly five elements in the order `red`, `green`, `blue`, `yellow`, `black`. `RPUSH` returns the element count after insertion, here `5`; the preceding `DEL` keeps the result reproducible on a lab instance.

### 1.1. Distinguishing LPUSH and RPUSH

```bash
redis-cli DEL lab:list:push
redis-cli LPUSH lab:list:push A B C
redis-cli LRANGE lab:list:push 0 -1
```

The head-to-tail order is `C, B, A`, **not** `A, B, C`. If replaced with `RPUSH lab:list:push A B C`, the head-to-tail order is `A, B, C`.

All elements in a Redis List are stored as byte strings. An element can be an empty string, a text-encoded number, JSON, or binary data depending on the client serializer; Redis does not automatically turn a List into a Java object array.

## 2. Index Rules: 0, Negative Numbers, and Bounds

The commands in this lesson use signed integer indices:

| Index | Meaning for a five-element List |
| --- | --- |
| `0` | First element: `red` |
| `1` | Second element: `green` |
| `4` | Last element: `black` |
| `-1` | Last element: `black` |
| `-2` | Second-to-last element: `yellow` |
| `-5` | First element: `red` |
| `5` or `-6` | Out of bounds for this List |

For length `n > 0`, negative index `-k` maps to position `n-k` when within valid bounds. However, **out-of-bounds index** handling depends on the command:

- `LINDEX`: returns a Null Reply when the position does not exist.
- `LSET`: returns an error when the position does not exist.
- `LRANGE`: applies boundary-clamping rules to return a valid slice or an empty array.

Do not assume these commands automatically extend the List if an index exceeds its length.

## 3. LRANGE: Reading a Slice of a List

Syntax:

```text
LRANGE key start stop
```

`LRANGE` returns elements from position `start` through position `stop`, **inclusive of stop**; the result is a sequence in List order and **does not** delete elements. This differs from many Java APIs that use half-open intervals `[start, end)`.

### 3.1. Basic examples

With `lab:list:colors` containing five elements:

```bash
redis-cli LRANGE lab:list:colors 0 2
redis-cli LRANGE lab:list:colors 1 3
redis-cli LRANGE lab:list:colors 0 -1
redis-cli LRANGE lab:list:colors -3 -1
redis-cli LRANGE lab:list:colors -2 -2
```

| Command | Ordered result | Explanation |
| --- | --- | --- |
| `LRANGE k 0 2` | `red, green, blue` | Three elements, because stop=2 is **inclusive** |
| `LRANGE k 1 3` | `green, blue, yellow` | Starts from the second element |
| `LRANGE k 0 -1` | All five elements | From start to end |
| `LRANGE k -3 -1` | `blue, yellow, black` | Last three elements |
| `LRANGE k -2 -2` | `yellow` | Single position using negative indices |

In the table, `k` stands for the key `lab:list:colors`. For example, to fetch exactly `n` elements starting from index `start`, use:

```text
LRANGE key start (start + n - 1)
```

For instance, `LRANGE key 10 19` retrieves at most **10 elements**, not 9. When translating application page parameters, compute `stop = start + pageSize - 1`.

### 3.2. Out-of-bounds start/stop

Redis clamps `LRANGE` boundaries according to the command rules: out-of-range positions do not raise an error simply for exceeding List bounds.

```bash
redis-cli LRANGE lab:list:colors 2 99
redis-cli LRANGE lab:list:colors 9 15
redis-cli LRANGE lab:list:colors 3 2
redis-cli LRANGE lab:list:colors -100 100
```

For a five-element List:

- `2 99` → `blue, yellow, black`; a stop past the end is clamped to the end.
- `9 15` → empty array; start is beyond the end.
- `3 2` → empty array; start is after stop.
- `-100 100` → the entire List; overly negative starts can be clamped to the beginning.

An empty result from `LRANGE` **does not necessarily mean the key does not exist**. The key may exist while the requested range contains no elements.

### 3.3. Be careful with LRANGE 0 -1

`LRANGE key 0 -1` is handy when debugging a small List, but **should not be used by default on every List in production**:

- If the List contains hundreds of thousands of elements, Redis must read and return all of them.
- If each element is a large JSON document, the response can spike bandwidth, client memory, and latency.
- While returning a huge response, Redis and the client also spend time encoding/decoding, slowing down other requests.

Therefore, in data-display APIs, enforce a **limit on the number of elements** returned and measure p95/p99 latency. For very large datasets or deep pagination queries, consider another design instead of reading the entire List and slicing in Java.

## 4. LINDEX: Reading Exactly One Element

Syntax:

```text
LINDEX key index
```

Example:

```bash
redis-cli LINDEX lab:list:colors 0
redis-cli LINDEX lab:list:colors 2
redis-cli LINDEX lab:list:colors -1
redis-cli LINDEX lab:list:colors -2
redis-cli LINDEX lab:list:colors 99
redis-cli LINDEX lab:list:colors -99
```

Result:

| Index | Result |
| --- | --- |
| `0` | `red` |
| `2` | `blue` |
| `-1` | `black` |
| `-2` | `yellow` |
| `99` | Null Reply, not an error |
| `-99` | Null Reply, not an error |

`LINDEX` **does not delete the element**. It differs from `LPOP` or `RPOP`, which consume and remove the element from the List.

### 4.1. Why can mid-List indices be slower than head/tail indices?

Redis Lists are optimized for operations at **both ends**. Looking up an arbitrary index may require traversing internal elements/structures. The complexity of `LINDEX` is **O(N)** in the number of elements traversed to reach the position, whereas positions near the head or tail can be cheaper.

If an application repeatedly accesses the 500,000th element in a List, `LINDEX` is not an optimal random-access lookup like an array in JVM RAM. When lookups by identifier are needed, consider a Redis Hash or per-key String; if ordering by score/time is required, evaluate a Sorted Set or Streams accordingly.

### 4.2. When you only need one value, use LINDEX

```redis
LINDEX lab:list:colors 2
```

This command directly expresses the intent "read the element at index 2", rather than calling `LRANGE lab:list:colors 2 2` and taking the first element from a one-element array. Both can return the same data when the index is valid, but their response types differ:

- `LINDEX` returns **a Bulk String or Null**.
- `LRANGE` returns **an Array**, which may have one element or be empty.

When using RESP and Java clients, this difference in response type affects decoding.

## 5. LLEN: Getting List Length

Syntax:

```text
LLEN key
```

Example:

```bash
redis-cli LLEN lab:list:colors
redis-cli RPUSH lab:list:colors white
redis-cli LLEN lab:list:colors
redis-cli LINDEX lab:list:colors -1
```

If the List initially had five elements, `LLEN` before `RPUSH` returns **5**; after appending `white`, `LLEN` returns **6**, and `LINDEX -1` returns `white`.

**Complexity:** `LLEN` is **O(1)**, requiring no element-by-element scan to count. This is the right command to check current List size, monitor simple backlogs, or check load thresholds.

However:

- `LLEN` reports the count **at the instant the command executes**; another client may change the List immediately afterward.
- `LLEN` **does not** tell you how fast the List is being consumed; you also need producer/consumer, latency, and throughput metrics.
- A long List does not necessarily consume many bytes if each element is small; conversely, a short List can still occupy substantial RAM if elements are large.
- Do not rely on `LLEN` → check → `LPUSH`/`LSET` as a transaction if the condition must hold under concurrency.

### Using LLEN to find the last element

A common pattern:

```redis
LLEN lab:list:colors
LINDEX lab:list:colors -1
```

**There is no need** to compute `lastIndex = LLEN - 1` to read the last element; `LINDEX key -1` is shorter and avoids the race window if the List is pushed/popped between the two commands.

## 6. LSET: Replacing an Element at an Existing Index

Syntax:

```text
LSET key index element
```

`LSET` replaces the **value at an existing position** in the List. It does not add a new element, remove an element, or shift positions.

```bash
redis-cli LSET lab:list:colors 1 emerald
redis-cli LRANGE lab:list:colors 0 -1
redis-cli LSET lab:list:colors -1 silver
redis-cli LINDEX lab:list:colors -1
redis-cli LLEN lab:list:colors
```

With the list that had `white` appended in the `LLEN` example, these operations change `green` to `emerald` and the last element `white` to `silver`; the length remains **6**.

### 6.1. What does LSET return on success or invalid index?

If the write succeeds, `LSET` returns **`OK`**. If the index is outside the List, it returns an **error** instead of padding the List with empty elements:

```bash
redis-cli LSET lab:list:colors 999 "too-far"
redis-cli LSET lab:list:colors -999 "too-far"
```

With a six-element List, both examples produce an error like `ERR index out of range` (exact message may vary by version). No elements are auto-generated to fill gaps.

**Important comparison:** `LINDEX key 999` → Null Reply; `LSET key 999 value` → Error Reply.

### 6.2. LSET is not "insert at index"

```text
Before: [A, B, C]
LSET k 1 X
After:  [A, X, C]   (length still = 3)
```

If you want to **insert** an element relative to an existing element, Redis provides `LINSERT` by pivot value; if you want to prepend/append, use `LPUSH`/`RPUSH`. `LSET` only **replaces** an element.

### 6.3. LSET and TTL

TTL on a Redis List is attached to the **List key**, not individual elements. If `lab:list:colors` has a TTL before `LSET`, the replacement command **does not clear or extend the key's TTL**.

```bash
redis-cli EXPIRE lab:list:colors 120
redis-cli TTL lab:list:colors
redis-cli LSET lab:list:colors 0 crimson
redis-cli TTL lab:list:colors
```

The TTL after `LSET` continues counting down toward the existing deadline. This differs from String `SET`, where an overwrite without a keep-TTL option normally removes the old TTL.

## 7. Comparison Table of the Four Commands

| Command | Effect | Modifies content? | Primary response | Complexity |
| --- | --- | --- | --- | --- |
| `LRANGE key start stop` | Read multiple elements by range | No | Array of elements (possibly empty) | O(S+N), S is cost to reach start, N is elements returned |
| `LINDEX key index` | Read one element | No | Single value or Null | O(N) by distance traversed |
| `LLEN key` | Count current elements | No | Integer | O(1) |
| `LSET key index value` | Replace existing element | Yes | `OK` or error | O(N) by distance traversed |

The complexity of `LRANGE` is commonly expressed as **O(S+N)**: the cost to locate start `S` plus the cost to read `N` elements in the slice. Redis can optimize traversal direction depending on position and List encoding; do not treat this as an absolute execution-time guarantee.

All four commands operate on **a single List key**. If the key exists with type String, Hash, Set, etc., these List commands return `WRONGTYPE`.

## 8. Missing Keys, Expired Lists, and Wrong Types

A normal Redis List is not kept as a standalone "empty List" key after removing its last element: when empty, the key disappears. This means a List that was never created and a List that was completely popped behave identically for read commands.

```bash
redis-cli DEL lab:list:missing
redis-cli LRANGE lab:list:missing 0 -1
redis-cli LINDEX lab:list:missing 0
redis-cli LLEN lab:list:missing
redis-cli LSET lab:list:missing 0 anything
```

| Command on non-existent key | Result |
| --- | --- |
| `LRANGE missing 0 -1` | Empty array |
| `LINDEX missing 0` | Null Reply |
| `LLEN missing` | Integer `0` |
| `LSET missing 0 value` | Error because key has no List to update |

Wrong-type key example:

```bash
redis-cli SET lab:list:not-a-list hello
redis-cli TYPE lab:list:not-a-list
redis-cli LLEN lab:list:not-a-list
redis-cli LRANGE lab:list:not-a-list 0 -1
redis-cli LINDEX lab:list:not-a-list 0
redis-cli LSET lab:list:not-a-list 0 world
```

After `SET`, `TYPE` returns `string` and the List commands above all return `WRONGTYPE`. Do not convert types by automatically running `DEL` and recreating the List in production if the key belongs to another workflow; inspect namespaces and data producers first.

### Distinguishing an empty List from an empty-string element

```bash
redis-cli DEL lab:list:empty-string
redis-cli RPUSH lab:list:empty-string ""
redis-cli LLEN lab:list:empty-string
redis-cli LINDEX lab:list:empty-string 0
redis-cli LRANGE lab:list:empty-string 0 -1
```

This is a **List with one element whose value is the empty string**, so `LLEN` returns **1**. `LINDEX 0` returns an empty string, not Null. When reading through Java APIs, distinguish an empty string from a missing value.

## 9. Paginating with LRANGE: Limits and Pitfalls

Suppose you want to display up to 20 elements per page:

```text
pageSize = 20
start = pageNumber * pageSize
stop = start + pageSize - 1
LRANGE key start stop
```

With 0-based page numbering:

| Page | Start | Stop | Max elements |
| --- | --- | --- | --- |
| 0 | 0 | 19 | 20 |
| 1 | 20 | 39 | 20 |
| 2 | 40 | 59 | 20 |

This is **index-based pagination**. It is simple for small or rarely changing Lists, but it does not provide a stable snapshot when multiple clients call `LPUSH`/`LPOP` while users browse pages.

### 9.1. Why can pagination duplicate or skip elements?

Suppose the first page reads:

```text
List:   [A, B, C, D, E]
Page 1: LRANGE k 0 2 -> [A, B, C]
```

Immediately afterward, a client executes `LPUSH k X`:

```text
New List: [X, A, B, C, D, E]
Page 2:   LRANGE k 3 5 -> [C, D, E]
```

Element `C` appears on both pages. Conversely, if an element is removed via `LPOP` between two requests, an element may be skipped. **Each individual `LRANGE` command is consistent with the state at execution time, but multiple commands do not share a snapshot.**

If you need a data stream with stable IDs and continuous pagination, consider:

- **Redis Streams** with monotonically increasing event IDs when data is an event/log requiring tracking, retention, and consumers.
- **Sorted Set** when ordering by score/timestamp and querying by sort value is needed.
- A database with snapshot/transaction support if reporting requires strongly consistent lists.

### 9.2. Deep pagination can consume CPU

When `start` is very large, Redis still has to locate the beginning of the slice. If an application loops through many pages from start to end using `LRANGE` with ever-increasing starts, total traversal cost can become large. `LRANGE` is not a cursor scan like `SCAN` or `XREAD` and does not provide stable ID-based query keys.

For analyzing large Lists, cap the fetched range, measure server cost, and consider another data structure to avoid repeated deep scans.

## 10. LSET and Contention When Multiple Clients Modify a List

`LSET` writes at a **position**, not by **element identifier**. This is risky when producers/consumers add or remove data at the ends of the List.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis List
    participant B as Worker B
    A->>R: LINDEX k 1
    R-->>A: B
    B->>R: LPUSH k X
    Note over R: List changes from [A,B,C] to [X,A,B,C]
    A->>R: LSET k 1 edited-B
    R-->>A: OK
    Note over R: Index 1 is now A, no longer B
```

Worker A intended to update `B` but actually updated `A`. Although `LINDEX` and `LSET` **are each atomic individually**, the pair **does not form a transaction**.

### 10.1. When indices can shift

Operations such as `LPUSH`, `LPOP`, `LTRIM`, `LINSERT`, or some deletions can shift element positions. `RPUSH` does not shift existing positions at the front of the List, though it still changes the length and can affect counting/boundary logic.

If the actual requirement is "update the status of task ID 123", storing task objects directly in a `List` and calling `LSET` at a previously found index is unstable under concurrency. Better options usually are:

- Store **task IDs** in the List, and store task content/status in a `Hash`/`String` under its own key.
- Use Redis **Streams** if consumer groups, redelivery, and processing acknowledgements are required.
- Use a primary database when strong transactional constraints and high business durability are required.

### 10.2. WATCH and Lua for check-and-update

If you want to replace a position **only when the current value matches what is expected**, you can use `WATCH`/`MULTI`/`EXEC` with retry handling, or a Lua script that checks and replaces in one execution.

Illustrative Lua example, operating on a single List key:

```lua
-- KEYS[1] = List name
-- ARGV[1] = index (can be negative)
-- ARGV[2] = expected old value
-- ARGV[3] = new value
local current = redis.call('LINDEX', KEYS[1], tonumber(ARGV[1]))
if current == false or current ~= ARGV[2] then
    return 0
end
redis.call('LSET', KEYS[1], tonumber(ARGV[1]), ARGV[3])
return 1
```

The script returns `1` if the update succeeded, or `0` if the position does not exist or the value differs. It guarantees the check and write **cannot have another command interleaved between them** on the executing instance. Still, this script remains tied to **position**, unaware of business identity; if another element happens to have the same value, identification ambiguity remains unresolved.

Do not run long-running Lua scripts on a Redis instance under heavy load. With Redis Cluster, keys accessed by a script must follow the `KEYS` declaration and hash-slot rules; the illustrative script uses only a single key.

## 11. Lists, Queues, and Choosing the Right Commands

Redis Lists are often used as simple queues:

```redis
RPUSH queue:notifications job-1 job-2 job-3
LRANGE queue:notifications 0 -1
LINDEX queue:notifications 0
LLEN queue:notifications
LPOP queue:notifications
```

In this sequence, `LRANGE` is for **viewing** jobs, `LINDEX 0` views the head job, `LLEN` measures job count, and `LPOP` is the operation that **retrieves and removes** the head job.

**Do not use `LSET` as a job-completion acknowledgement** if consumers/producers are popping or pushing on the List and shifting indices. For more reliable processing mechanisms, evaluate:

- `BLPOP`/`BRPOP` to wait for data instead of continuous polling, noting that standard pops **do not provide built-in ack or redelivery history**.
- Redis Streams and `XREADGROUP`/`XACK` when consumer groups and proper pending/ack tracking are needed; idempotency, retries, and retention must still be designed.
- Kafka/RabbitMQ or dedicated queue systems when throughput, retention, redelivery, or operational requirements exceed what simple Redis Lists can provide.

Redis stores Lists primarily in RAM, so long queues increase memory consumption. RDB/AOF/replication determine durability independently; a successful `RPUSH` does not mean data has been durably synced to disk or replicas.

## 12. Java/Spring Data Redis: Reading, Counting, and Replacing Elements

Java applications commonly use Lettuce, Jedis, or Spring Data Redis. Example with `StringRedisTemplate`:

```java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisListReader {
    private final StringRedisTemplate redis;

    public RedisListReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public List<String> readFirstPage(String key) {
        // LRANGE key 0 19: stop is inclusive.
        return redis.opsForList().range(key, 0, 19);
    }

    public String first(String key) {
        // LINDEX key 0
        return redis.opsForList().index(key, 0);
    }

    public String last(String key) {
        // LINDEX key -1
        return redis.opsForList().index(key, -1);
    }

    public Long length(String key) {
        // LLEN key
        return redis.opsForList().size(key);
    }

    public void replaceSecond(String key, String value) {
        // LSET key 1 value; key must have at least 2 elements.
        redis.opsForList().set(key, 1, value);
    }
}
```

The method names here belong to Spring Data Redis `ListOperations`. Actual return behavior depends on serializer configuration, pipeline/transaction context, and library version. With `StringRedisTemplate`, ordinary text elements are decoded into `String`.

Implementation notes:

- `range(key, 0, -1)` can load the entire List into JVM memory. Only do this when size limits are controlled.
- `index(key, 100000)` does not have O(1) cost just because it resembles Java array indexing.
- `set(key, index, value)` can throw an exception when the List lacks elements, the key has the wrong type, or a connection fails; handle according to business logic.
- `size(key)` gives the count at the moment Redis processes the command; it **does not lock** the List so a subsequent `set`/`range` sees the same snapshot.
- Do not log credentials, personal data, or sensitive payloads when printing an entire List for debugging.

### 12.1. Java pagination with inclusive stop

```java
public List<String> readPage(String key, long page, long pageSize) {
    if (page < 0 || pageSize <= 0 || pageSize > 100) {
        throw new IllegalArgumentException("Invalid pagination");
    }
    long start = Math.multiplyExact(page, pageSize);
    long stop = Math.addExact(start, pageSize - 1);
    return redis.opsForList().range(key, start, stop);
}
```

This illustrative method belongs to the class with the `redis` field from the previous example. `Math.multiplyExact`/`addExact` catch arithmetic overflow when multiplying/adding page parameters; capping `pageSize` reduces the risk of a single request pulling too much data.

However, this pagination approach **does not guarantee a snapshot** when the List changes concurrently. For feeds or event streams, design an appropriate ID/time cursor instead of treating List offsets as stable IDs.

## 13. Performance: Choosing Commands by Access Pattern

| Need | Recommended command | Key reminder |
| --- | --- | --- |
| Count backlog elements | `LLEN key` | O(1), result may become stale immediately after returning |
| Inspect first or last element | `LINDEX key 0` / `LINDEX key -1` | Does not delete element; accesses near ends are usually cheap |
| View first 20 elements | `LRANGE key 0 19` | Limits number of elements read |
| View last 10 elements | `LRANGE key -10 -1` | Not "from 10 to end" |
| Fetch all elements from a tiny List | `LRANGE key 0 -1` | Only when size is strictly bounded |
| Replace existing element | `LSET key idx val` | May error if out of bounds; does not add elements |
| Add elements | `LPUSH` / `RPUSH` | Do not use LSET to append |
| Consume a queue | `LPOP` / `RPOP` or blocking variants | `LRANGE`/`LINDEX` only inspect, never pop |
| Update status by ID | `HSET` or separate key per ID | Avoids shifting List indices |

### 13.1. Factors that increase latency

- **Large responses:** `LRANGE 0 -1` over hundreds of thousands of elements consumes high bandwidth and increases client memory pressure.
- **Deep positional access:** `LINDEX`/`LSET` to deep elements typically consumes more CPU than positions near the ends.
- **Large payloads:** even if few elements are in the range, each element can be several MB long.
- **Hot keys:** many clients operating on one List can make a single key a hotspot on Redis Cluster.
- **Background tasks or host resources:** RAM, network, CPU, and RDB/AOF rewrites can elevate p99 latency.

Diagnostic commands for reference on a lab instance:

```bash
redis-cli LLEN lab:list:colors
redis-cli MEMORY USAGE lab:list:colors
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

`SLOWLOG` reflects command execution time as measured by Redis on the server; it excludes full network RTT, Java decoding, or client pool wait time. Cross-reference application-side latency and response byte sizes as well.

## 14. Step-by-Step Practice on a Redis Lab

Use `lab:list:03:*` keys to avoid colliding with application data. Run on a **test** instance; do not run `DEL` on production keys.

### Exercise A — Verify negative indices and inclusive LRANGE

```bash
redis-cli DEL lab:list:03:items
redis-cli RPUSH lab:list:03:items A B C D E
redis-cli LRANGE lab:list:03:items 0 2
redis-cli LRANGE lab:list:03:items -3 -1
redis-cli LRANGE lab:list:03:items 2 -2
redis-cli LRANGE lab:list:03:items 4 3
redis-cli LINDEX lab:list:03:items -5
redis-cli LINDEX lab:list:03:items -6
```

Predictions:

- `0 2` → `A, B, C`.
- `-3 -1` → `C, D, E`.
- `2 -2` → `C, D`.
- `4 3` → empty array.
- `LINDEX -5` → `A`; `LINDEX -6` → Null Reply.

### Exercise B — LLEN and LSET do not change length

```bash
redis-cli LLEN lab:list:03:items
redis-cli LSET lab:list:03:items 2 X
redis-cli LRANGE lab:list:03:items 0 -1
redis-cli LLEN lab:list:03:items
redis-cli LSET lab:list:03:items -1 Z
redis-cli LRANGE lab:list:03:items 0 -1
```

Result after two `LSET` commands: `A, B, X, D, Z`; `LLEN` remains **5**.

### Exercise C — Testing error boundaries

```bash
redis-cli LINDEX lab:list:03:items 200
redis-cli LSET lab:list:03:items 200 nope
redis-cli DEL lab:list:03:missing
redis-cli LLEN lab:list:03:missing
redis-cli LRANGE lab:list:03:missing 0 -1
redis-cli LSET lab:list:03:missing 0 nope
```

Classify each output: **Null**, **Error**, **0**, or **Empty Array**. Do not treat error replies as normal data strings in the client.

### Exercise D — Observing TTL after LSET

```bash
redis-cli EXPIRE lab:list:03:items 90
redis-cli TTL lab:list:03:items
redis-cli LSET lab:list:03:items 0 Y
redis-cli TTL lab:list:03:items
```

After replacement, TTL keeps counting down; it neither turns into `-1` nor resets to 90 seconds. Verify how this differs from the default behavior of String `SET`.

### Exercise E — Observing pagination while the List changes

In one terminal:

```bash
redis-cli DEL lab:list:03:pages
redis-cli RPUSH lab:list:03:pages A B C D E
redis-cli LRANGE lab:list:03:pages 0 2
```

In another terminal, run:

```bash
redis-cli LPUSH lab:list:03:pages X
```

Back in the first terminal:

```bash
redis-cli LRANGE lab:list:03:pages 3 5
```

Observe that `C` can appear on both pages, even though each `LRANGE` worked accurately. This is a concrete example of **inconsistent pagination when a List mutates**.

## 15. Common Misconceptions

| Misconception | What to remember |
| --- | --- |
| "LRANGE 0 2 returns two elements." | `stop` is inclusive → returns up to three elements |
| "Index -1 means invalid." | `-1` denotes the last element |
| "LRANGE 0 -1 is always safe." | Can return an entire huge List and cause heavy responses |
| "Out-of-bounds LRANGE raises an error." | Typically returns a clamped slice or empty array |
| "Out-of-bounds LINDEX is an error." | `LINDEX` returns a Null Reply |
| "Out-of-bounds LSET appends a new element." | `LSET` returns an error; only replaces existing elements |
| "LSET increases LLEN by one." | Replaces one element so length does not change |
| "LSET clears TTL automatically." | Normally preserves the existing List key's TTL |
| "LLEN + LSET is an atomic operation." | Two separate commands can have changes interleaved between them |
| "Multi-page LRANGE is a snapshot." | Offsets can shift when LPUSH/LPOP occur |
| "A List on Cluster auto-splits elements across nodes." | One List is one Redis key, assigned to one hash slot |
| "Reading with LINDEX consumes a job." | Only `LPOP`/`RPOP` or equivalent pop operations remove elements |

## 16. Self-Test and Application Questions

1. A List holds `[A, B, C, D, E]`. What do `LRANGE key 1 3`, `LRANGE key -2 -1`, and `LINDEX key -5` return?
2. Why does `LRANGE key 10 19` fetch at most 10 elements instead of 9?
3. Which command gets the element count without scanning the entire List? What is its complexity?
4. How do `LINDEX key 100` and `LSET key 100 X` differ when the List only has five elements?
5. Does `LSET key -1 X` lengthen the List or clear an existing TTL?
6. A client reads `LINDEX key 2`, another client `LPUSH`es at the head of the List, and then the first client runs `LSET key 2 X`. What is the risk?
7. Why can offset pagination with `LRANGE` duplicate or skip elements when a List is modified?
8. To update a job's status by fixed job ID, why can it be better to store IDs in a List and status in a Redis Hash?
9. When should you move from Redis List to Streams, Sorted Set, or a queue system with ack/retry?
10. A Java application calls `range(key, 0, -1)` on an endlessly growing List. What are the memory and latency risks, and how would you fix the API?

**Key takeaway:** `LRANGE` reads a slice with **inclusive stop**, `LINDEX` reads one element at a possibly negative index, `LLEN` retrieves length in O(1), and `LSET` replaces an **existing** element without changing List length. For large Lists, avoid loading everything or repeatedly accessing deep positions. For concurrently modified Lists, do not confuse per-command atomicity with snapshots or multi-command transactions; choose ID-based storage, queue models, and synchronization mechanisms suited to business requirements.
