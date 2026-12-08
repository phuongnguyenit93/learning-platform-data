# Scanning the Keyspace with SCAN and the Limits of KEYS in Redis

In Redis, applications typically access a known key directly, such as `user:42` or `cache:product:9`. However, administration, inventorying, data migration, and cache cleanup tasks sometimes need to locate **multiple keys by name pattern**. Redis provides the `KEYS` command to return matching keys immediately and the `SCAN` command family to iterate incrementally via a cursor.

The key point in **key design** is that `KEYS` is easy to use but can occupy the main command-execution thread for a long time on a large keyspace; `SCAN` breaks the work into small chunks so Redis can continue serving other clients. In return, `SCAN` **does not produce a consistent snapshot** of the keyspace, may return duplicate keys, may return empty pages, and does not guarantee that an in-progress scan will reflect all concurrent modifications.

This lesson sits within the Redis module covering String, Hash, Set, Sorted Set, Streams, TTL, and persistence, laying the groundwork for cache design, multi-key operations, replication, clustering, Java clients, and performance diagnostics.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the keyspace and distinguish direct key access from pattern-based key discovery.
2. Explain why `KEYS` has O(N) complexity and poses latency risks on live instances under load.
3. Implement a `SCAN` loop properly: start with cursor `0`, pass the returned cursor to the next call, and stop when the cursor returns to `0`.
4. Use `MATCH`, `COUNT`, and `TYPE` options while understanding each option's limitations.
5. Design scanning jobs that tolerate deleted/added/modified keys, empty pages, and duplicate results.
6. Distinguish `SCAN` from `HSCAN`, `SSCAN`, and `ZSCAN`.
7. Understand scan scope on standalone Redis, Redis Cluster, and when using a Java client.
8. Choose suitable alternatives when business needs require an exact, ordered, or snapshot-consistent key list.

## 2. The Keyspace and Key Naming

The **keyspace** is the set of keys belonging to a logical Redis database on a given instance. Each key points to a value of a type such as String, Hash, List, Set, Sorted Set, or Stream. In standalone Redis, multiple logical databases can exist; in Redis OSS Cluster, normally only database `0` is used and each primary owns a subset of hash slots.

Example e-commerce system:

```text
user:42                     -> Hash
user:81                     -> Hash
session:token-A7            -> String, TTL
cache:product:9             -> String, TTL
cache:product:10            -> String, TTL
cart:{42}:items             -> Hash
leaderboard:weekly          -> Sorted Set
stream:orders               -> Stream
```

Colons `:` in names are **an application-layer naming convention**; they do not automatically create directories or secondary indexes. Likewise, `GET user:42` cannot replace `HGETALL user:42` if `user:42` is a Hash.

Online queries normally do not need to scan the keyspace. For example, to retrieve user `42`'s cart, the application should derive `cart:{42}:items` directly from the ID and issue the command directly. Having to "find all keys with similar names" on the request path is usually a sign to revisit the data design.

## 3. `KEYS`: Simple but Severely Limited

Syntax:

```text
KEYS pattern
```

Example in a practice environment:

```bash
redis-cli KEYS 'cache:product:*'
```

Redis returns a list of keys on **the queried instance/database** whose names match the glob pattern. Common symbols:

| Symbol | Meaning | Example |
| --- | --- | --- |
| `*` | Matches any string, including empty | `user:*` |
| `?` | Matches a single character | `cart:?` |
| `[abc]` | Matches one character from the set | `item:[ab]` |
| `[0-9]` | Matches one character in the range | `product:[0-9]` |

This is a **glob pattern**, not a regular expression (regex), and it has no awareness that `:` separates hierarchy levels. `KEYS 'user:*'` matches both `user:42` and `user:42:settings`.

### 3.1. Why Is `KEYS` Dangerous on a Large Keyspace?

`KEYS` typically traverses **the entire keyspace** to test the pattern, giving it **O(N)** complexity where N is the number of keys in the database. Redis executes most data commands on its main thread; when `KEYS` scans a massive keyset, other commands may have to wait in line.

The cost is not just pattern matching. If the pattern matches hundreds of thousands of keys, Redis must also build and return a massive response, spiking temporary memory and network bandwidth.

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis (command execution path)
    participant B as Client B
    A->>R: KEYS *
    Note over R: Scanning keyspace and building response<br/>can take long when N is large
    B->>R: GET session:abc
    Note over B,R: Client B's request may suffer latency spikes
    R-->>A: Full list of keys
    R-->>B: Session value
```

**Never run `KEYS *` for scheduled inventorying or cache lookup on the request path in production instances with many keys.** It can be useful when debugging a tiny practice database, an isolated environment, or under tightly controlled conditions; even if a pattern matches only a few keys, Redis may still have to inspect a huge number of keys.

### 3.2. Does `KEYS` Solve Consistency?

`KEYS` returns its list in a single command execution, so other commands do not interleave during that command's execution in the standard Redis OSS architecture. However, the output of `KEYS` does not become an immutable snapshot: immediately after it returns, keys may be deleted, expire, or change type.

Even if you accept the cost of `KEYS`, a "list keys then process each key" workflow must still handle changes occurring **after** the listing command.

## 4. `SCAN`: Incremental Cursor-Based Traversal

General syntax:

```text
SCAN cursor [MATCH pattern] [COUNT count] [TYPE type]
```

`SCAN` returns **two elements**:

1. **The new cursor** to continue iterating on the next call.
2. **A list of keys** discovered in this step, which may be empty.

Loop rule:

```text
cursor = "0"
do:
    (cursor, keys) = SCAN cursor ...
    process_each_key(keys)
while cursor != "0"
```

Treat the cursor as an **opaque token**: pass back the exact value returned by Redis, never add 1 to it, and never infer position or completion percentage from the cursor number.

```mermaid
flowchart TD
    Start["cursor = 0"] --> Call["SCAN cursor MATCH ... COUNT ..."]
    Call --> Page["Receive nextCursor and keys list"]
    Page --> Work["Process each key, allowing empty list"]
    Work --> Decision{"nextCursor = 0?"}
    Decision -->|"No"| Next["cursor = nextCursor"]
    Next --> Call
    Decision -->|"Yes"| End["End scan pass"]
```

**A returned cursor of `0` signals that the scan pass is complete**, even if that final step also returned keys. Always process the final page before stopping.

### 4.1. Example Using `redis-cli`

Create a small dataset in practice Redis:

```bash
redis-cli SET demo:scan:cache:1 "A"
redis-cli SET demo:scan:cache:2 "B"
redis-cli SET demo:scan:cache:3 "C"
redis-cli HSET demo:scan:user:42 name "Linh"
redis-cli HSET demo:scan:user:81 name "An"
redis-cli SET other:note "outside"
```

Start scanning:

```bash
redis-cli SCAN 0 MATCH 'demo:scan:*' COUNT 2
```

Actual output may resemble (for illustration only):

```text
1) "5"
2) 1) "demo:scan:cache:1"
   2) "demo:scan:user:42"
```

Then pass **the cursor returned by Redis**, e.g., `5`:

```bash
redis-cli SCAN 5 MATCH 'demo:scan:*' COUNT 2
```

Continue looping until the cursor part of the output is `"0"`. The returned list, cursor values, and ordering in examples are **not fixed**; they depend on other keys present, hash table layout, scan timing, and Redis version. Never hardcode `5` in real programs.

### 4.2. An Empty Page Does Not Mean No Keys Remain

Suppose the output is:

```text
1) "14"
2) (empty array)
```

Cursor `14` **is not 0 yet**, so you must still call `SCAN 14 ...`. This happens frequently when Redis inspects a batch of slots/buckets where none match `MATCH`, or when filtering by `TYPE`.

Typical mistake:

```text
If keys.length == 0:
    break  # WRONG: may skip remaining pages!
```

Correct rule: the termination condition is **the returned cursor equals `0`**, not the key count of an individual page.

## 5. Guarantees and Limitations of a Scan Pass

### 5.1. `SCAN` Is Not a Snapshot

While a scan job runs, other clients may add, delete, rename keys, or set TTLs. Redis does not "freeze" the keyspace across an entire `SCAN` traversal.

For **a complete scan pass**, the key guarantees are:

- Keys that exist **continuously from the start through the end of the pass** are expected to be returned at least once.
- Keys that **did not exist at any point during the pass** will not be returned.
- Keys **created or deleted mid-scan** may or may not appear.
- A key **may be returned multiple times**; the application must tolerate duplicates.

Continuous-existence guarantees apply to iterating over an unchanged set during the pass; when combining `MATCH` or `TYPE`, also consider whether filter attributes remain stable.

For example, `cache:product:9` may be scanned in the first step, expire afterward, and no longer exist when a worker tries `GET` during processing. That is normal; check key existence/type before operating and handle missing keys gracefully.

### 5.2. `SCAN` Does Not Deduplicate, Sort, or Provide Stable Pagination

`SCAN` does not promise:

- Output sorted by key name.
- Each key appearing strictly once.
- Each call returning exactly `COUNT` keys.
- Receiving a cursor and calling back much later yielding the exact next page of an earlier snapshot.
- Reading an exact snapshot while other clients update data.

If a business task requires iterating **exactly once over a fixed key set**, maintain a separately managed collection or use an appropriate snapshot/coordination mechanism instead of relying solely on `SCAN`.

### 5.3. Very Large Pages Can Still Occur

`SCAN` is designed for incremental scanning, yet exact behavior depends on internal data structures. `COUNT` is only a hint; in some situations Redis may return far more elements than requested by `COUNT`, especially with compact internal encodings or small collections.

**Right mindset:** tune `COUNT` to adjust per-step cost; do not treat `COUNT` as a hard cap on returned keys or response size.

## 6. The `MATCH`, `COUNT`, and `TYPE` Options

### 6.1. `MATCH`: Filtering by Key Name

```bash
redis-cli SCAN 0 MATCH 'user:*' COUNT 100
redis-cli SCAN 0 MATCH 'cache:product:*' COUNT 100
```

`MATCH` uses glob syntax just like `KEYS`. Redis scans internal positions and picks keys matching the pattern per implementation; **do not assume `MATCH` restricts the scan to inspect only keys with that prefix**. Redis Cluster has specific optimizations for hash tags in supported versions, but the safe general rule is to treat `SCAN` as traversing the queried node's keyspace.

Because filtering occurs during traversal, a page might return only 0–3 matching keys even with `COUNT 100`; this does not mean Redis inspected 100 matching keys.

### 6.2. `COUNT`: Hinting Work Per Call

```bash
redis-cli SCAN 0 COUNT 10
redis-cli SCAN 0 COUNT 200
redis-cli SCAN 0 MATCH 'cache:*' COUNT 1000
```

A larger `COUNT` can reduce network round-trips but increases per-call work and response size. A smaller `COUNT` increases call count, network latency overhead, and total job duration, while generally smoothing load distribution.

Start from a moderate value, such as `COUNT 100` or `COUNT 500`, then measure against real workload. These are **starting points for testing**, not optimal parameters for every dataset. A full scan pass still has total cost proportional to the key count.

### 6.3. `TYPE`: Filtering by Redis Value Type

In Redis versions supporting the `TYPE` option on `SCAN` (such as Redis 6 and later), you can request only keys of a specific type:

```bash
redis-cli SCAN 0 MATCH 'demo:scan:*' COUNT 100 TYPE hash
redis-cli SCAN 0 MATCH 'cache:*' COUNT 100 TYPE string
```

Common type names:

| `TYPE` Value | Redis Value Type |
| --- | --- |
| `string` | String |
| `hash` | Hash |
| `list` | List |
| `set` | Set |
| `zset` | Sorted Set |
| `stream` | Stream |

`TYPE hash` filters **keys holding a Hash**, not fields inside a Hash. To scan fields within a known Hash, use `HSCAN`, covered later.

`MATCH` and `TYPE` reduce **returned data**, but do not imply Redis maintains secondary search indexes by type or prefix. If you need to search by business attribute—such as all products where `category=keyboard`—design an appropriate application index instead of scanning the entire keyspace and reading every Hash.

## 7. Using `redis-cli --scan` for Manual Work

When you just need to inspect keys on a single instance, the CLI tool can drive the cursor loop for you:

```bash
redis-cli --scan
redis-cli --scan --pattern 'demo:scan:*'
redis-cli -h 127.0.0.1 -p 6379 --scan --pattern 'cache:product:*'
```

`redis-cli --scan` can be used for incremental inventorying or exploration. However:

- It does not turn scan output into a consistent snapshot.
- If the keyspace is huge, printing all keys to a terminal or writing a massive file still consumes heavy I/O and time.
- Scanning across a Redis Cluster requires knowing which nodes, slots, and ranges are covered; `--scan` from a single connection does not automatically aggregate the whole Cluster.
- When using a terminal with access to sensitive keys, avoid dumping key lists containing identifiers or secrets into uncontrolled logs.

In Docker Compose with a `redis` service:

```bash
docker compose exec -T redis redis-cli --scan --pattern 'demo:scan:*'
```

`-T` disables pseudo-TTY allocation in `docker compose exec`, which is convenient when capturing output from outside the container. If Redis enables ACLs or TLS, add the appropriate authentication/connection flags.

## 8. Performance Cost: What `SCAN` Solves and What It Does Not

### 8.1. Qualitative Comparison

| Aspect | `KEYS pattern` | `SCAN cursor ...` |
| --- | --- | --- |
| How results return | Returns all matching keys in one command | Returns in batches; requires cursor loop |
| Complexity | O(N) for a single command, where N is keys traversed | O(1) on average per call, O(N) for a full scan pass; with single-step exceptions |
| Impact on main command thread | Can block for long durations on large datasets | Breaks work into chunks so other commands interleave |
| Response size | Can be huge | Usually smaller chunks, though `COUNT` is not a hard cap |
| Keys changing mid-operation | Changes afterward can affect subsequent processing steps | Changes during the loop can cause additions, omissions, or duplicates |
| Suitability | Small-keyspace debugging, controlled operations | Incremental traversal, inventorying, cleanup |
| Stable ordering | No ordering guarantee | No ordering guarantee |

`SCAN` **reduces how long the main thread is occupied per step**, but it is not free. If dozens of concurrent `SCAN` jobs hit millions of keys every second, total CPU, network, and memory bandwidth still add up significantly.

### 8.2. Throttling Scan Rate

A long-running inventory job should operate within a **resource budget**:

1. Pick a moderate initial `COUNT`.
2. Cap `SCAN` iterations or keys processed per time window.
3. Leave room for business traffic; if needed, add controlled pauses between batches on the client side.
4. Process keys in small batches rather than holding the entire list in application RAM.
5. Monitor command duration, round-trip time, CPU, network, memory, and p95/p99 latency while scanning.
6. With multiple nodes, throttle **per node** to avoid piling jobs onto a single primary.

Useful observation commands:

```bash
redis-cli INFO commandstats
redis-cli INFO cpu
redis-cli INFO clients
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

`SLOWLOG` measures server-side command execution time and excludes full network round-trips; if `SLOWLOG` has few entries while clients see slowness, still inspect round-trip time and overall system load. Latency monitoring must be enabled to yield useful data.

## 9. Designing a Safe Scan Job Under Changing Data

Suppose you want to clean up legacy cache keys matching `cache:temporary:*`. Never write a loop assuming each key appears once and still exists when the worker reaches it.

Conceptual pattern:

```text
cursor = "0"
do:
    (nextCursor, keys) = SCAN cursor MATCH "cache:temporary:*" COUNT 200

    for key in keys:
        # Processing must tolerate repetition
        # and keys that expired or changed state.
        if matches_business_rule(key):
            handle_idempotently(key)

    cursor = nextCursor
while cursor != "0"
```

Key principles:

- **Idempotency:** processing the same key twice must not corrupt outcomes. For instance, record metadata under a stable identifier or call `UNLINK` on confirmed targets; if the key is already gone, a second delete can still be treated as complete.
- **Re-verify conditions:** a matching key name does not guarantee its current value still qualifies for cleanup, as the key may have been overwritten, expired, or changed type.
- **Do not rely on scan order:** keys can appear early or late; never back UI pagination with `SCAN` cursors when stable ordering is required.
- **Limit keys processed per batch:** if each key triggers multiple expensive commands, total duration can exceed operational budgets.
- **Track business progress separately:** a cursor does not mean "exactly N keys processed"; restarting a failed job may require rescanning and deduplicating via separate state.

### 9.1. Do Not Assume Scan-Then-Delete Is Atomic

For example, if a worker runs:

```text
SCAN ... -> receives cache:temporary:42
GET cache:temporary:42 -> old value
# another client writes a new value to cache:temporary:42
UNLINK cache:temporary:42
```

`UNLINK` will delete **the new value**, even though the worker verified the old value moments earlier. This is a *time-of-check to time-of-use* race condition. When deletion depends conditionally on content, version, or timestamp, use an atomic check-and-delete operation such as a script/Redis Function or `WATCH`/transaction mechanism.

Hands-on exercises should use the `demo:*` prefix on a dedicated lab Redis instance. Broad deletion commands like `FLUSHDB`, `FLUSHALL`, or pattern-based `UNLINK` loops must only run once **the exact target instance and data are verified**.

### 9.2. `UNLINK` and `DEL` in Cleanup Jobs

- `DEL key` deletes the key and reclaims memory on the command execution path; cost grows if the value holds many elements.
- `UNLINK key` detaches the key from the keyspace and can offload memory reclamation of complex objects to background lazy-free threads, reducing blocking in many cases.

Avoid issuing thousands of `UNLINK` calls inside an online request; use small batches, throttle, and monitor latency. If the only goal is **auto-expiring cache entries**, setting proper TTLs is usually simpler and less risky than a periodic scan-and-delete job.

## 10. Redis Cluster: `SCAN` Runs at Node Scope

In Redis OSS Cluster, keys are distributed across **primaries** by 16,384 hash slots. `SCAN` traverses the keyspace on **the node receiving the command** and does not automatically aggregate keys across all primaries.

```mermaid
flowchart TB
    App["Inventory tool / Java app"] --> A["Primary A<br/>slot range A"]
    App --> B["Primary B<br/>slot range B"]
    App --> C["Primary C<br/>slot range C"]
    A --> RA["Replica A"]
    B --> RB["Replica B"]
    C --> RC["Replica C"]
    A --- Label["To inventory the whole Cluster:<br/>scan keyspace on each primary"]
```

Consequences:

1. To scan the entire **logical keyset** of a Cluster, discover the topology and **iterate each primary holding slots**.
2. Each node maintains **its own SCAN cursor**; a cursor obtained from node A must not be used to continue scanning node B.
3. Do not assume `redis-cli -c --scan` from one endpoint automatically scans the whole Cluster. The `-c` flag mainly follows key-based redirections, whereas `SCAN` does not carry a single specific key to route across shards.
4. Avoid scanning both primaries and replicas when counting logical keys: doing so can **double-count copies**, and replicas may lag behind primaries.
5. During **resharding, failover**, or topology changes mid-scan, keys can migrate between primaries. Scanning each node once does not form an atomic cluster-wide snapshot; handle uncertainty or coordinate jobs according to accuracy requirements.
6. Keys sharing a hash tag reside in the same hash slot. This helps design multi-key operations, but does not automatically turn cluster-wide listing into a single global query.

To inspect topology from a Cluster node:

```bash
redis-cli -c -p 7000 CLUSTER NODES
redis-cli -c -p 7000 CLUSTER SLOTS
```

These commands apply only when Redis is running **in Cluster mode**. Port `7000` is merely an example lab node.

### 10.1. Can `SCAN` Produce an Exact Cluster-Wide Inventory?

If data keeps changing, scanning primaries sequentially provides no exact snapshot guarantee. For strict point-in-time reconciliation reports, consider dedicated designs such as:

- Maintaining an **entity index** updated synchronously with business operations, paired with verification checks.
- Taking **snapshots** or coordinating reduced write activity at the data source per operational rules.
- Recording event streams in an appropriate system to build clearly versioned/stateful reports.

The choice depends on application cost and consistency needs; no single `SCAN` command replaces that architecture.

## 11. `HSCAN`, `SSCAN`, and `ZSCAN`: Scanning Elements Within a Data Structure

`SCAN` operates on **database key names**. Once you know a compound key and want to iterate elements inside it, use the type-specific scan commands:

| Command | Scope | Returned Content |
| --- | --- | --- |
| `SCAN` | Keyspace of a Redis database/node | Key names |
| `HSCAN key cursor` | A single Hash | Field and value pairs |
| `SSCAN key cursor` | A single Set | Members |
| `ZSCAN key cursor` | A single Sorted Set | Member and score pairs |

Lab example:

```bash
redis-cli HSET demo:hash f1 a f2 b f3 c
redis-cli SADD demo:set red green blue
redis-cli ZADD demo:zset 100 alice 150 bob 120 linh

redis-cli HSCAN demo:hash 0 MATCH 'f*' COUNT 2
redis-cli SSCAN demo:set 0 MATCH '*e*' COUNT 2
redis-cli ZSCAN demo:zset 0 MATCH 'a*' COUNT 2
```

Each command returns a cursor and elements to continue scanning. For a Hash, scanned items are **fields** inside the Hash; for a Set, **members**; for a Sorted Set, **members/scores**. Do not confuse `HSCAN user:42 0` with finding all **keys** starting with `user:42`.

These commands follow cursor rules similar to `SCAN`: they may return duplicates or return all elements at once under compact encodings; `COUNT` is not a hard limit. For rapidly changing structures, handle results according to business semantics rather than assuming a snapshot.

### 11.1. When Are `*SCAN` Commands Unnecessary?

If a structure is small and fetching the whole value is reasonable, commands like `HGETALL`, `SMEMBERS`, or `ZRANGE` may be simpler. For large structures, however, they can return huge responses or stall the command thread. Incremental traversal with `HSCAN`/`SSCAN`/`ZSCAN` is generally more appropriate there.

Also, if you know the specific Hash field you need, still prefer `HGET key field` over `HSCAN`ing the whole Hash. Just like at the keyspace level, **direct access should always be preferred when the identifier is known**.

## 12. Java Example with Lettuce: Paging Through the Keyspace

Below is an example for standalone Redis using Lettuce. It assumes a compatible `lettuce-core` dependency and a local Redis instance reachable on `127.0.0.1:6379`.

```java
import io.lettuce.core.KeyScanCursor;
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScanArgs;
import io.lettuce.core.ScanCursor;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisScanExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> commands = connection.sync();

            ScanArgs scanArgs = ScanArgs.Builder
                    .matches("demo:scan:*")
                    .limit(100);

            ScanCursor cursor = ScanCursor.INITIAL;

            do {
                KeyScanCursor<String> page =
                        commands.scan(cursor, scanArgs);

                for (String key : page.getKeys()) {
                    // Production tasks must tolerate duplicates
                    // and keys that just expired or changed state.
                    System.out.println(key);
                }

                cursor = page;
            } while (!cursor.isFinished());
        } finally {
            client.shutdown();
        }
    }
}
```

Key takeaways from the example:

- `ScanCursor.INITIAL` marks the starting point; the client passes back the cursor returned by the previous call.
- `limit(100)` is merely the `COUNT` hint, not a guarantee of 100 keys per page.
- `page.getKeys()` can be empty even when `page.isFinished()` is not yet true.
- Printing each key is illustrative; real tasks need idempotent processing, load throttling, and checks for whether the key still exists.
- This snippet **does not automatically scan across a Redis Cluster**. For Cluster, use a Cluster-aware client and a per-node scanning strategy matching your library API and version.

With Jedis or Spring Data Redis, cursor APIs differ slightly, while Redis's underlying `SCAN` guarantees remain identical.

## 13. Design Example: Inventorying Caches by Prefix

**Requirement:** a system holds millions of product cache keys formatted as `cache:product:<id>` with individual TTLs. The operations team wants to estimate how many cache keys currently remain to observe trends, without hurting request p99 latency.

### 13.1. Error-Prone Approach

```bash
redis-cli KEYS 'cache:product:*'
```

This returns only after scanning the entire keyspace and assembling the response. On a high-key-count instance, it can introduce latency spikes and transfer massive payloads. Piping the output to line counting does not eliminate the server-side enumeration cost.

### 13.2. Incremental Traversal Approach

- Use `SCAN cursor MATCH 'cache:product:*' COUNT 200`.
- Read page by page, process key names, and iterate until cursor `0`.
- Avoid loading the entire key list into application RAM.
- Throttle batches to bound load on Redis.
- On Cluster, scan each primary, aggregate over the observation window, and note variance from changing keys.
- If you only need the **total key count of the database** without prefix filtering, check `DBSIZE` (per database/node) or `INFO keyspace` instead of listing names.

**Accuracy note:** counts gathered via `SCAN` represent **observations over a time window**; if keys are expiring or being created, they may be double-counted or skipped. If an approximate trend metric suffices, label it an "inventory estimate" and track trends. If an exact point-in-time count is required, design a separate tracking or synchronization mechanism.

### 13.3. When the Goal Is Searching Cache by Attribute

Suppose the business wants to find "all cached products in the keyboard category." The key name `cache:product:<id>` carries no category information. Scanning the whole keyspace, reading every JSON value, and filtering is an inefficient design.

One option is to maintain a Set `cache:category:keyboard:productIds` or another business index with matching update/TTL handling. When retrieving IDs for a category, read the index directly instead of inspecting key names. Handle cases where the index and cached items expire at different times, because Redis does not automatically synchronize application-managed indexes.

## 14. Common Errors and Fixes

| Symptom or Error | Cause | How to Fix |
| --- | --- | --- |
| Looping `SCAN 0` keeps returning the same keys | Restarting a fresh scan pass every call | Pass back the **returned cursor**, never keep sending `0` |
| Stopping when seeing an empty page | Confusing "empty page" with "end of scan" | Stop only when the returned cursor equals `0` |
| Using `COUNT 100` yields 0 or 100+ keys | `COUNT` is a hint, not a fixed page size | Process batches using actual returned list sizes |
| Counting duplicate keys | `SCAN` can return the same key more than once | Use idempotent processing or bounded deduplication |
| `GET` returns nil right after seeing the key | Key expired or was deleted after the scan page | Treat disappeared keys as a normal case |
| `WRONGTYPE` when reading a discovered key | Unexpected value type or key overwritten | Use `TYPE`/`SCAN ... TYPE` and re-check before acting |
| `MATCH 'user:*'` returns few items on a huge DB | Filtering occurs after bucket traversal; pattern matches a subset | Do not equate returned count per page with keys scanned |
| `KEYS '*'` slows down Redis | Traverses the whole keyspace in one command | Avoid `KEYS` on large workloads; use throttled `SCAN` |
| `redis-cli --scan` misses keys on other shards | Scanning only one Cluster node | Iterate every primary per Cluster topology |
| Restarted job processes some keys twice | Cursor is not a strict business checkpoint | Build separate idempotency/progress tracking |
| Long scan drives up CPU | Too many scan loops, overly high `COUNT`, or competing jobs | Throttle, cap batch sizes, and monitor p95/p99 |
| `SCAN` fails with `NOPERM` | Client lacks ACL permission | Grant least-privilege permissions per admin policy |

When testing manually, wrap glob patterns in shell-appropriate quotes so `*`, `?`, or brackets are not expanded by the shell before reaching Redis.

## 15. Applied Questions with Answers

**Question 1.** `SCAN 0 MATCH 'session:*' COUNT 100` returns cursor `37` and an empty list. Should you stop scanning?

**Answer:** No. You must call `SCAN 37 ...` on the next step. Only when Redis returns cursor `0` is the scan pass complete.

**Question 2.** `SCAN` returns the same key twice in one pass. Is this a Redis bug?

**Answer:** No. Redis permits duplicate results. Workers need idempotent logic or deduplication when the task strictly requires it.

**Question 3.** Running `KEYS 'cache:product:*'` returns only 12 keys even though the database has 3 million keys. Why is it still dangerous?

**Answer:** Even if very few keys match, Redis still must check the large keyspace for the pattern; the primary cost lies in traversal and can stall the command execution thread.

**Question 4.** Will `SCAN 0 TYPE hash MATCH 'user:*'` return the `name` and `email` fields of Hash `user:42`?

**Answer:** No. It returns **key names** holding Hash values. To iterate fields inside `user:42`, use `HSCAN user:42 0`.

**Question 5.** You need to inventory keys on a Redis Cluster with three primaries. Is calling `redis-cli -c --scan` once sufficient?

**Answer:** You cannot assume it is sufficient. `SCAN` traverses the keyspace of the queried node. You must scan each primary appropriately and account for limitations if topology or data is changing.

**Question 6.** A job runs `SCAN` and then `GET` to inspect a cache entry before `UNLINK`. Why is there still a risk of deleting a newly written value?

**Answer:** Another client can overwrite the value between `GET` and `UNLINK`. Checking and deleting are two separate commands, so an atomic operation is needed if deletion depends on value content or version.

**Question 7.** Can `SCAN` replace a product-category search index?

**Answer:** No. `SCAN` iterates key names with optional glob matching; it does not search business attributes inside values. Frequent queries by category require designing an appropriate index or data structure.

## 16. Key Takeaways

- **`KEYS` runs as a single O(N) command** and can slow Redis down on large keyspaces; use it only when data scope and impact are tightly controlled.
- **`SCAN` is a cursor-based loop:** start at `0`, continue with the cursor returned by Redis, handle empty pages, and stop when the cursor returns to `0`.
- **`COUNT` is a hint**, `MATCH` filters key names by glob, and `TYPE` filters by value type; none of them turn `SCAN` into a general-purpose indexed query engine.
- **Scanning is not a snapshot:** changing data may or may not appear, results may duplicate, and order is unstable. Tasks must tolerate mutations and often need idempotency.
- **Redis Cluster requires node/shard awareness.** `SCAN` on one primary does not automatically list all Cluster keys.
- When you already know the target key or structure, prefer direct-access commands like `GET`, `HGET`, `SISMEMBER`, and `ZRANGE`. Use `HSCAN`/`SSCAN`/`ZSCAN` when iterating elements inside a large structure.

Good key design enables most queries to **compute the exact key name directly from business identifiers**. `SCAN` should be reserved for controlled incremental traversal; frequent lookups, consistent reporting, or attribute-based grouping belong in your application's data model.
