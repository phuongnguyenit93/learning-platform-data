# Bounded-Size Lists and Recent History in Redis List

In many systems, the UI only needs to display **a small number of the latest records**: a user's 20 recent activities, the 50 latest notifications, the 100 most recent debug operations, or the 200 most recently processed orders. If data is continuously appended without a cap, the list grows forever, wasting RAM and causing read commands to return far too many elements.

**Redis List** solves this problem using the **bounded/capped list** model: each time a new element is added, the application keeps at most the `N` most recent elements and discards older elements at the opposite end. The standard command pair is `LPUSH` + `LTRIM`, combined with `LRANGE` to read the history.

This lesson belongs to the **List** chapter of the Redis module. This knowledge connects directly to key design, String/Hash/Set/Sorted Set/Streams, TTL, caching, transactions, replication, clustering, Java clients, and performance diagnostics. The primary purpose is building **short display histories bounded in memory by element count**; do not treat this by default as durable event storage or an audit log.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the element ordering of a Redis List, distinguishing the **left end** and the **right end**.
2. Use `LPUSH`, `LTRIM`, `LRANGE`, and `LLEN` to maintain at most the `N` newest events.
3. Distinguish **count-based** limits, **time-based** limits, and **byte-size** limits.
4. Make the **insert element + trim list** operation atomic when multiple clients write concurrently.
5. Handle whole-**List key** TTL, duplicate data, ordering accuracy, and paginated access.
6. Write Redis CLI, Lua, and Java Lettuce examples; know how to inspect performance, memory, and errors.
7. Decide when to use a List, and when to switch to a Stream, Sorted Set, or another history store.

## 2. How Does Redis List Fit Recent History?

Redis List stores an **ordered sequence of elements**, allowing elements to be added, retrieved, or removed at either end. A List element is a byte string; applications can store IDs, text strings, or serialized JSON.

Consider key `recent:orders:shop:42`, used as follows:

- The **left** element is the most recently added order.
- The **right** element is the oldest order still retained.
- The list cap is `N = 3`.

```text
Key: recent:orders:shop:42

Before new order arrives:
  [o-1003, o-1002, o-1001]
    new              old

When o-1004 arrives:
  LPUSH -> [o-1004, o-1003, o-1002, o-1001]
  LTRIM -> [o-1004, o-1003, o-1002]
             keep at most 3 elements
```

Each new order is added at the **left end** via `LPUSH`; `LTRIM key 0 2` keeps only positions 0 through 2 (inclusive), thereby dropping the oldest record on the right.

This list reflects **the order in which Redis received successful writes**. If an event occurred at 10:00 but reached Redis after a 10:01 event, it sits closer to the newer end even though its business timestamp is older. To sort by event time rather than arrival time, another design is needed, such as a Sorted Set scored by timestamp.

### 2.1. Left end, right end, and indices

| Term | Visualization in `[A, B, C]` | Related action |
| --- | --- | --- |
| **Left end (head)** | `A`, index `0` | `LPUSH` adds on left; `LPOP` pops and removes from left |
| **Right end (tail)** | `C`, index `-1` | `RPUSH` adds on right; `RPOP` pops and removes from right |
| **Positive index** | `0`, `1`, `2` | Counts from left to right |
| **Negative index** | `-1` is C, `-2` is B | Counts from right to left |
| **Read without deleting** | `LRANGE` | Used to display history |
| **Keep a slice** | `LTRIM` | Drops elements outside the kept slice |

Lists differ from Sets: **they are ordered and allow duplicate elements**. Two `LPUSH ... "o-1004"` calls put ID `o-1004` in the list twice. Redis does not automatically enforce uniqueness simply because elements share the same value.

## 3. Four Foundational Commands for Bounded Lists

| Command | Syntax | Role in recent history |
| --- | --- | --- |
| `LPUSH` | `LPUSH key element [element ...]` | Insert new elements at the left head |
| `LTRIM` | `LTRIM key start stop` | Keep only index range `start..stop`; delete elements outside |
| `LRANGE` | `LRANGE key start stop` | Read a slice **without deleting** elements |
| `LLEN` | `LLEN key` | Count current elements |

Both `start` and `stop` indices in `LRANGE`/`LTRIM` are **inclusive**. Therefore, to keep at most the 100 newest elements with the `LPUSH` pattern, use `LTRIM key 0 99`, not `0 100`.

Notable special values:

- `LRANGE key 0 -1` reads the entire List from left to right.
- `LRANGE key 0 19` reads up to 20 elements from the left head.
- `LLEN key` returns `0` if the key does not exist.
- `LTRIM key 0 0` keeps at most one element on the left.
- `LTRIM key 0 -1` **keeps the entire List unchanged**; it does not delete all elements.

**Safety check:** always validate `N >= 1` before computing `stop = N - 1`. If `N = 0` slips through unchecked, `LTRIM key 0 -1` accidentally **does not bound the list at all**.

## 4. Practice: Keeping at Most Three Newest Records

Examples assume a local standalone Redis instance accessed with `redis-cli`. Only use keys prefixed with `demo:`; never delete shared application data.

### 4.1. Initializing and observing order

To reset and re-run the entire example from scratch, delete **only the lab key**:

```bash
redis-cli UNLINK demo:list:recent:orders
```

Create three orders in sequence:

```bash
redis-cli LPUSH demo:list:recent:orders "o-1001"
redis-cli LPUSH demo:list:recent:orders "o-1002"
redis-cli LPUSH demo:list:recent:orders "o-1003"

redis-cli LRANGE demo:list:recent:orders 0 -1
redis-cli LLEN demo:list:recent:orders
```

Expected `LRANGE` output:

```text
1) "o-1003"
2) "o-1002"
3) "o-1001"
```

`LLEN` returns `3`. Each successful `LPUSH` returns **the List length after insertion**, not the number of newly added items as `HSET` does.

### 4.2. Adding a fourth element and trimming to three

```bash
redis-cli LPUSH demo:list:recent:orders "o-1004"
redis-cli LLEN demo:list:recent:orders
redis-cli LTRIM demo:list:recent:orders 0 2
redis-cli LRANGE demo:list:recent:orders 0 -1
redis-cli LLEN demo:list:recent:orders
```

Before `LTRIM`, `LLEN` is `4`. Afterward, `LRANGE` returns:

```text
1) "o-1004"
2) "o-1003"
3) "o-1002"
```

`LLEN` is `3`. `LTRIM` returns `OK` on success; it does not return the list of trimmed elements.

### 4.3. Reading the 2 latest activities

```bash
redis-cli LRANGE demo:list:recent:orders 0 1
```

Result:

```text
1) "o-1004"
2) "o-1003"
```

`LRANGE` only reads and does not alter the List. This is a critical difference from `LPOP` or `RPOP`: pop commands are for **consuming/dispatching work**, not re-displaying history.

## 5. The `LPUSH` + `LTRIM` Pair and Concurrency

If a client executes:

```text
LPUSH recent:key new-event
LTRIM recent:key 0 99
```

then **after both commands succeed**, the list has at most 100 elements. However, they are still **two independent commands**. Another client can read or write the List between the two calls.

```mermaid
sequenceDiagram
    participant A as Writer A
    participant R as Redis
    participant B as Reader B
    A->>R: LPUSH recent:key event-101
    R-->>A: LLEN = 101
    B->>R: LRANGE recent:key 0 -1
    R-->>B: May observe 101 elements
    A->>R: LTRIM recent:key 0 99
    R-->>A: OK
```

If Writer A fails after `LPUSH` and before `LTRIM`, the list can temporarily exceed the cap or remain oversized until the next trim runs. Therefore, when **the cap must hold after every logical write**, combine both commands into an atomic unit.

### 5.1. `MULTI` / `EXEC`

In an interactive `redis-cli` session:

```redis
MULTI
LPUSH demo:list:recent:orders "o-1005"
LTRIM demo:list:recent:orders 0 2
EXEC
LRANGE demo:list:recent:orders 0 -1
```

`MULTI` starts a transaction, queuing subsequent commands; `EXEC` runs them consecutively **without allowing other clients' commands to interleave**. `LRANGE` after `EXEC` is expected to read three elements:

```text
"o-1005", "o-1004", "o-1003"
```

These commands are run inside **one interactive `redis-cli` session**. Running `redis-cli MULTI`, `redis-cli LPUSH`, and `redis-cli EXEC` as three separate CLI processes does not form a single transaction, because `MULTI` state is bound to the **client connection**.

Note: Redis transactions do not roll back like many relational databases if a command running inside `EXEC` raises a runtime error. With the right List key type and `N >= 1`, the simple `LPUSH`/`LTRIM` pair is usually straightforward. Validate key type, cap, and data beforehand.

### 5.2. Multi-writer scenario

Suppose A inserts `event-A` and B inserts `event-B` into the same List.

- If both writers send separate commands, `LPUSH` and `LTRIM` can interleave, temporarily exceeding the cap.
- If each writer wraps both commands in `MULTI`/`EXEC`, each insert-and-trim update executes consecutively.
- **Final ordering** reflects the order in which Redis processed the transactions, not external event creation timestamps outside Redis.

A transaction does not deduplicate when a client retries the same event after a timeout; for **idempotency**, the application must identify events and implement appropriate duplicate-write prevention.

## 6. Lua: Wrapping the Update in One Atomic Operation

Another approach is a Redis Lua script. The script executes on Redis as an atomic operation: other clients cannot see the List between `LPUSH` and `LTRIM`.

The following script takes:

- `KEYS[1]`: List key name.
- `ARGV[1]`: serialized event payload string.
- `ARGV[2]`: element count limit `N`, must be >= 1.
- `ARGV[3]`: TTL in seconds for the **List key**, pass `0` to skip setting/renewing TTL in the script.

```lua
local key = KEYS[1]
local payload = ARGV[1]
local limit = tonumber(ARGV[2])
local idleTtl = tonumber(ARGV[3])

if limit == nil or limit < 1 or limit ~= math.floor(limit) then
    return redis.error_reply("limit must be a positive integer")
end

if idleTtl == nil or idleTtl < 0 or idleTtl ~= math.floor(idleTtl) then
    return redis.error_reply("idleTtl must be a non-negative integer")
end

redis.call("LPUSH", key, payload)
redis.call("LTRIM", key, 0, limit - 1)

if idleTtl > 0 then
    redis.call("EXPIRE", key, idleTtl)
end

return redis.call("LLEN", key)
```

The script **validates arguments before mutating data**, avoiding a case where `LPUSH` succeeds and trimming fails because `N` was invalid. If the key is not a List, Redis still returns `WRONGTYPE`; the system must enforce key naming and type conventions.

### 6.1. Testing the script with `EVAL`

With a lab key and simple events, you can run a compact one-line version:

```bash
redis-cli EVAL 'local n=tonumber(ARGV[2]); if not n or n<1 or n~=math.floor(n) then return redis.error_reply("invalid limit") end; redis.call("LPUSH",KEYS[1],ARGV[1]); redis.call("LTRIM",KEYS[1],0,n-1); return redis.call("LLEN",KEYS[1])' 1 demo:list:lua:recent "e-101" 3
redis-cli EVAL 'local n=tonumber(ARGV[2]); if not n or n<1 or n~=math.floor(n) then return redis.error_reply("invalid limit") end; redis.call("LPUSH",KEYS[1],ARGV[1]); redis.call("LTRIM",KEYS[1],0,n-1); return redis.call("LLEN",KEYS[1])' 1 demo:list:lua:recent "e-102" 3
redis-cli LRANGE demo:list:lua:recent 0 -1
```

The argument `1` right after the script string is the **number of keys**; `demo:list:lua:recent` is `KEYS[1]`, and `"e-101"` and `3` go into `ARGV`. The one-line EVAL demonstrates **LPUSH + LTRIM** only, while the longer script above adds the optional TTL.

On PowerShell or other shells, quoting rules may differ; when integrating into Java, pass the script via the client API instead of concatenating a long shell string.

### 6.2. Why not put all logic into Lua?

Redis executes scripts on the command execution path. A script guarantees atomicity, but **a long-running script blocks all other clients**, just like a heavy Redis command. For capped lists, keep script work short: validate input, insert, trim, and return a small result.

Do not put loops over hundreds of thousands of elements or external network/DB calls inside Lua. Keep heavy computation and upstream calls in Java, using scripts only for updates requiring atomicity on Redis.

## 7. Java Lettuce Example: Recording Recent History with One Script

This example targets Java 17+, using Lettuce (`lettuce-core`) connected to standalone Redis at `127.0.0.1:6379`. In other environments, configure the URL, authentication, or TLS accordingly.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.List;

public class BoundedHistoryExample {
    private static final String APPEND_AND_TRIM = """
        local limit = tonumber(ARGV[2])
        if not limit or limit < 1 or limit ~= math.floor(limit) then
            return redis.error_reply("invalid limit")
        end

        redis.call("LPUSH", KEYS[1], ARGV[1])
        redis.call("LTRIM", KEYS[1], 0, limit - 1)
        return redis.call("LLEN", KEYS[1])
        """;

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "demo:list:java:recent:42";
            int maxItems = 100;
            String eventJson =
                    "{\"eventId\":\"e-1004\",\"type\":\"ORDER_UPDATED\"}";

            Long length = redis.eval(
                    APPEND_AND_TRIM,
                    ScriptOutputType.INTEGER,
                    new String[] { key },
                    eventJson,
                    Integer.toString(maxItems)
            );

            // 20 newest records, without removing data.
            List<String> latest20 = redis.lrange(key, 0, 19);

            System.out.println("List length = " + length);
            System.out.println("Latest = " + latest20);
        } finally {
            client.shutdown();
        }
    }
}
```

**Explanation:**

- `RedisCommands.eval` sends the script with **one explicit key** and two arguments: payload and cap.
- `LPUSH` inserts the JSON string as a **List element**; Redis does not interpret JSON contents or validate schemas.
- `LTRIM 0 99` keeps at most the 100 newest elements.
- `LLEN` in the script returns the updated size, an integer mapped by Lettuce to `Long`.
- `LRANGE 0 19` reads up to the 20 newest elements.

The example uses `EVAL` for clarity; high-traffic applications can cache scripts (`SCRIPT LOAD`/`EVALSHA`), use Redis Functions, or use appropriate library APIs after evaluating version support and ACL permissions. Clients must handle reconnects and timeouts; a lost reply **does not prove** the command failed to run. Retrying an event can insert duplicate elements.

To avoid unintended TTL fluctuations, the Java example sets no TTL on the key; if expiration after inactivity is desired, use the script from section 6 and clarify the policy in the next section.

## 8. List TTL: Expires the Whole Key, Not Individual Elements

`EXPIRE` sets an expiration on the **List key**:

```bash
redis-cli LPUSH demo:list:alerts:42 "alert-1"
redis-cli EXPIRE demo:list:alerts:42 86400
redis-cli TTL demo:list:alerts:42
```

After roughly 86,400 seconds (24 hours), unless the deadline changes, **the entire List key** expires. Individual elements in the List do not receive their own separate TTL just from being added with `LPUSH`.

### 8.1. Does updating a List refresh its TTL automatically?

`LPUSH`, `RPUSH`, and `LTRIM` normally **preserve the existing key's TTL**. For example:

```bash
redis-cli LPUSH demo:list:alerts:42 "alert-2"
redis-cli TTL demo:list:alerts:42
```

The TTL continues counting down toward the existing deadline. If you want "the list disappears after 24 hours **without receiving new events**", you must **reset `EXPIRE 86400` on every insertion**, bundling the TTL update inside the transaction/script to avoid partial updates.

In the script in section 6, when `idleTtl > 0`, every write calls `EXPIRE`; this is a **sliding idle expiration** policy. Use it only when you want the entire history deleted after a period of inactivity.

### 8.2. Count limits differ from age limits

Suppose a List holds the last 100 events. If a user stays inactive for months, those 100 events can remain **indefinitely** if the key has no TTL. If you set a 30-day TTL on the key, Redis deletes the **entire List** when the deadline arrives, rather than selectively deleting only items older than 30 days.

| Requirement | Can a bounded-N Redis List fulfill it directly? |
| --- | --- |
| Keep the **100 most recently written events** | **Yes**, using `LPUSH + LTRIM 0 99` |
| History disappears after **7 days of inactivity** | **Possible**, by resetting `EXPIRE` on every insertion |
| Keep **all events from the last 7 days**, regardless of count | **Not directly**; List has no per-element TTL |
| Keep at most **100 elements and at most 1 MiB total** | **Not directly**; must cap per-element size and monitor |
| Query by event timestamp | Inconvenient; consider Sorted Set or Stream |

If deletion by **per-element age** is needed, you can embed timestamps in element data and prune via application logic, though Redis Lists do not trim directly by timestamp value. For frequent time-based queries or cleanup, a Sorted Set scored by time or a Stream with an appropriate retention policy is usually a more natural fit.

## 9. Two Ways to Keep Newest Elements: Left-Push or Right-Push

You are not forced to pick the left end. What matters is **keeping list direction consistent** between writers and readers.

### 9.1. Newest on the left (fits reverse-chronological UI display)

```text
LPUSH key new-event
LTRIM key 0 N-1
LRANGE key 0 N-1
```

- Newly written elements sit at index `0`.
- The UI reads `LRANGE key 0 19` to get the 20 latest records.
- Trimming removes old elements on the right.

### 9.2. Newest on the right (fits tail-append workflows)

```text
RPUSH key new-event
LTRIM key -N -1
LRANGE key -N -1
```

With `N = 3`, suppose `RPUSH` receives `e1`, `e2`, `e3`, `e4` in order:

```text
Before trim: [e1, e2, e3, e4]
LTRIM -3 -1
After trim:  [e2, e3, e4]
                     newest on the right
```

`LRANGE key -3 -1` returns items in **oldest → newest** order; it does not reverse them to newest → oldest. If the UI wants newest first, the application must reverse the list or use the left-push model.

**Never mix both directions** on the same key without a very explicit design. Having one worker call `LPUSH` while another calls `RPUSH` breaks chronological consistency.

## 10. Memory Limits and Complexity

A count-bounded Redis List prevents RAM from growing with an **unbounded number of historical events**, but it does not guarantee strictly fixed RAM. Individual element payloads can be large, the number of List keys can grow, and Redis also incurs memory overhead for structures, connections, replication, and persistence.

| Command | Typical time complexity | Design implication |
| --- | --- | --- |
| `LPUSH key element` | O(1) for one element; O(M) for M elements | Well suited for adding one new event |
| `LTRIM key start stop` | O(K), K is the number of removed elements | Trimming on every write drops just 1 item and is usually cheap; trimming huge backlogs can be heavy |
| `LRANGE key start stop` | O(S+M), S is distance from nearest end, M is returned elements | Prefer slices near the ends; avoid returning massive Lists |
| `LLEN key` | O(1) | Check current size |
| `LPOP` / `RPOP` | O(1) for one element | Consuming operation, **unsuitable** when history must remain readable |

### 10.1. Memory estimation example

Suppose you have:

- `20,000` users, one List key per user.
- Cap of `100` events/user.
- Average payload size around `300 bytes`.

Payloads alone can reach:

\[
20{,}000 \times 100 \times 300
= 600{,}000{,}000\ \text{bytes}
\approx 600\ \text{MB}
\]

This is a **raw payload estimate**, excluding Redis structural overhead, key names, allocator fragmentation, buffers, replication, and other costs. If each element is a 3 KiB JSON document instead of 300 bytes, payload memory increases roughly tenfold.

Therefore, enforce caps on **payload length**, **N**, and total **key** count, and consider storing only IDs so details are fetched from another store when the UI opens a record.

### 10.2. Inspecting Lists and the instance

```bash
redis-cli LLEN demo:list:recent:orders
redis-cli TYPE demo:list:recent:orders
redis-cli MEMORY USAGE demo:list:recent:orders
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

- `LLEN` reports **element count**, not byte count.
- `MEMORY USAGE` estimates memory Redis attributes to the key; exact output varies by version and internal encoding.
- `INFO memory` provides visibility into the instance's RAM load.
- `INFO commandstats` and `SLOWLOG` help analyze command mix and execution time. `SLOWLOG` excludes full network transfer time.
- When TTL is used, `TTL key` verifies whether the key's deadline was unintentionally reset.

## 11. History Pagination and Issues When the List Changes

Suppose you want to display 20 records per page:

```bash
redis-cli LRANGE demo:list:recent:orders 0 19
redis-cli LRANGE demo:list:recent:orders 20 39
redis-cli LRANGE demo:list:recent:orders 40 59
```

This is straightforward when the list **changes infrequently** and N is small. However, if a new event is pushed with `LPUSH` at the head between two page loads, indices of older elements **shift right**.

Example:

```text
Initial: [E5, E4, E3, E2, E1]
Page 1, size=2: LRANGE 0 1 -> [E5, E4]

New event E6 arrives:
[E6, E5, E4, E3, E2, E1]

Page 2, size=2: LRANGE 2 3 -> [E4, E3]
                                ^^ E4 duplicated
```

If the list is trimmed at the same time, records can also be skipped between pages. Therefore:

- `LRANGE 0 19` works well for a **recent activity view** refreshed as a whole when needed.
- Do not treat `LRANGE` offsets as a stable snapshot cursor over a continuously written history.
- If the UI must paginate long histories with a stable cursor, consider **Redis Streams** (ordered IDs), a **Sorted Set** with scores and unique members, or an appropriate database.

Lists do not have "Redis-generated per-element IDs" like Streams; if synchronization or deduplication is needed, include event IDs in element payloads by application convention.

## 12. Should You Choose List, Stream, or Sorted Set?

| Use case | Bounded-N List | Redis Stream | Sorted Set |
| --- | --- | --- | --- |
| Display a few **most recently written** events | **Very suitable** with `LPUSH + LTRIM` | Usable | Usable |
| Need **consumer groups**, ACKs, and stream reads | Not the default choice | **Better suited** | Must build manually |
| Need reading by **ordered record ID** | No auto-generated IDs | **Has Stream IDs** | Application manages members/scores |
| Need to keep the **N newest events** | `LTRIM` | `XADD MAXLEN`/`XTRIM` per policy | `ZREMRANGEBYRANK` with appropriate score |
| Need queries/deletes by **timestamp** | Inconvenient | Has ID/time strategies and trimming | **Suitable** when score is timestamp |
| Need elements **unique by event ID** | Allows duplicates | Unique Stream IDs; business still needs retry dedup | Unique members within a Sorted Set |
| Need long-term history / formal auditing | Should not be used alone | Must design persistence/retention and backups | Must design persistence/retention and backups |

**Bounded-N Redis List suits a "recent view" or history cache**; it does not inherently provide retries, ACKs, consumer groups, stable snapshots, or unconditional durability.

### 12.1. Using a Stream to keep approximately N events

In Redis Streams, you can append an event and cap length in the same add command:

```text
XADD recent:events MAXLEN ~ 1000 * type order_updated order_id 1004
```

The `~` allows **approximate** trimming for better performance; do not assume the length is always exactly 1,000. For exact limits, choose the appropriate trimming mode/strategy and check performance impact. Streams also offer IDs, ID-based reads, and consumer groups, at the cost of a more complex data model than List.

### 12.2. Using a Sorted Set for timestamp ordering

For example, each event has a unique member ID:

```text
ZADD recent:activity 1730000000000 "event-1001"
ZADD recent:activity 1730000001000 "event-1002"
```

You can retrieve elements by score order and trim old items by rank or timestamp. Account for events sharing the same timestamp and late-arriving events; a Sorted Set orders by **score**, not by when Redis received `ZADD` if scores come from application timestamps.

## 13. Key Design, Data Modeling, and Load Partitioning

Some example key names:

```text
recent:activities:user:42
recent:orders:shop:42
recent:alerts:tenant:acme
recent:errors:service:checkout
```

Conventions to standardize:

- **History scope**: per user, shop, tenant, service, or business entity.
- **Per-group limit N**: e.g., 20 latest notifications, 100 latest activities; not every key needs the same N.
- **Ordering direction**: `LPUSH` for newest on the left, or `RPUSH` for newest on the right.
- **Element format**: event ID or JSON; define schema/versioning so clients can read after changes.
- **TTL policy**: keep until updated, delete after inactivity, or clean up with user lifecycle.
- **When data exceeds the cap**: trimmed old records **cannot be queried back from the List**; the primary history store must live elsewhere if needed.

### 13.1. Redis Cluster and a hot key

Each List key maps to one hash slot and is served by one primary at a time. A single system-wide List can become a **hot key** if every service writes to it.

Partitioning history per entity, such as `recent:activities:user:42`, distributes load better as keys hash across many slots. If an operation must atomically update both a List and another index key inside Lua/transactions on Redis Cluster, those keys must satisfy the **same hash slot** rule for multi-key operations.

Hash tag example when grouping related keys for one user:

```text
recent:activities:{user42}
recent:activities:metadata:{user42}
```

Do not overuse the same hash tag across **all users**, because all those keys will concentrate onto a single slot and create load skew.

### 13.2. Consistency and durability

Redis processes List updates on the primary, while replication to replicas is typically **asynchronous**. Reading immediately from a replica may not reflect a just-written event.

If Redis restarts after a failure, how many events recover depends on **RDB, AOF, fsync settings, and persistence file state**. A successful `LPUSH` does not automatically guarantee all replicas received the data or the write is durably flushed to disk.

For transaction history, auditing, or compliance, maintain a durable primary store and backups. A bounded-N List should be treated as a **recent display/cache layer**, not a replacement for the authoritative database.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling only `LPUSH` without `LTRIM` | List grows unbounded | Add trimming after every write |
| `LTRIM key 0 N` aiming for N elements | Keeps up to N+1 because stop is inclusive | Use `LTRIM key 0 N-1` |
| Setting N=0 and computing `0, N-1` | `LTRIM key 0 -1` **keeps everything** | Validate `N >= 1` before updating |
| Sending two separate commands for an update needing atomicity | Readers may observe > N items; crashes leave untrimmed state | Use `MULTI/EXEC` or a Lua script |
| Mixing `LPUSH` and `RPUSH` on the same key | New/old ordering breaks | Stick to one direction |
| Using `LPOP` to show history | Reading deletes records | Use `LRANGE` for UI |
| Running `LRANGE 0 -1` on a very large List | Huge replies and latency spikes | Cap N and bound read slices |
| Treating List as a unique set | Retries create duplicate events | Design event IDs and idempotency |
| Treating List order as business chronological order | Late arrivals appear ahead of earlier received items | Use time scores/IDs where needed |
| Using key TTL to expire individual aged events | Entire List expires at once | Store timestamps or use a suitable structure |
| Calling `EXPIRE` on every write thinking it caps max item age | TTL keeps extending on activity | Clarify this is **idle TTL**, not per-event TTL |
| Using `LRANGE` offsets as a stable cursor | Duplicates/skips elements as List changes | Design cursor/ID pagination with Stream/Sorted Set |
| Storing huge payloads while capping only N | RAM spikes despite fixed N | Cap bytes/element; store only IDs if appropriate |
| Using List as the sole audit system | Trims, eviction, or restarts can lose history | Persist to a durable primary history store |
| Key already exists as String or Hash | `LPUSH` / `LRANGE` returns `WRONGTYPE` | Standardize prefixes and check `TYPE` |

## 15. Practice Exercises with Answers

### Exercise 1. Determine order after trimming

On an empty List:

```text
LPUSH demo:list:exercise:1 A
LPUSH demo:list:exercise:1 B
LPUSH demo:list:exercise:1 C
LPUSH demo:list:exercise:1 D
LTRIM demo:list:exercise:1 0 2
LRANGE demo:list:exercise:1 0 -1
```

**Answer:** `[D, C, B]`. `A` is the oldest element and is trimmed away. `LLEN` returns `3`.

### Exercise 2. Keep the 100 most recent activities

**Question:** Write two Redis commands to insert `event-42` and keep only the 100 most recent activities, with newest at the left head.

**Answer:**

```text
LPUSH recent:activities:user:42 event-42
LTRIM recent:activities:user:42 0 99
```

If multiple clients write concurrently and atomicity is needed for the pair, wrap them in `MULTI/EXEC` or a Lua script.

### Exercise 3. Read history without consuming

**Question:** Return the 10 newest records to display notifications without deleting data. What should you use?

**Answer:** `LRANGE recent:alerts:user:42 0 9`. Do not use `LPOP`/`RPOP` because they remove elements from the List.

### Exercise 4. TTL after a new write

**Question:** A List has 15 minutes of TTL left. After `LPUSH` and `LTRIM`, does TTL automatically reset to 24 hours?

**Answer:** No. These commands normally preserve the key's deadline. To "expire after 24 hours of inactivity", you must reset `EXPIRE 86400` in the write policy, ideally atomically.

### Exercise 5. Why does offset pagination produce duplicates?

**Question:** Page 1 reads `LRANGE 0 9`. Then 3 new events are inserted on the left. Page 2 reads `LRANGE 10 19`. Why can records from page 1 reappear?

**Answer:** Inserting on the left shifts indices of older elements to the right. Page 2 uses fixed offsets against **the mutated list**, so it can fetch old elements again. Lists do not provide stable snapshots or cursors.

### Exercise 6. Choosing structures for different requirements

**Question:** A product wants to show the 20 latest actions; an event pipeline needs consumer groups and ACKs; a reporting system needs timestamp-range queries. What do you choose?

**Answer:** Bounded-N List for the recent view; Stream for the pipeline needing consumer groups/ACKs; Sorted Set with time scores (or another database) for time-range queries where appropriate. Real choices also depend on durability, cost, and consistency.

### Exercise 7. Reading newly added items inside a transaction

**Question:** If a writer runs `LPUSH` and `LTRIM` inside `MULTI/EXEC`, can another client read the List between the two commands?

**Answer:** No. While `EXEC` runs, Redis executes the transaction's commands consecutively with no other commands interleaved. However, a script or transaction does not automatically make event write retries idempotent.

### Exercise 8. List is capped at 100 elements—why is RAM still growing?

**Answer:** The number of List keys may be growing, individual element payloads may be getting larger, buffers and overhead may be rising, or the allocator may not have returned RAM to the OS. Monitor `LLEN`, `MEMORY USAGE`, `INFO memory`, key counts, and payload sizes; capping N only bounds **elements per List**.

## 16. Implementation Checklist

Before using a capped List in a Java application or multi-writer service, verify:

1. **Purpose** is displaying/caching recent records, not an audit log or guaranteed-delivery queue.
2. **Key name** clearly scopes history, e.g., per user or shop, with no data-type collisions.
3. **List direction** is standardized: newest on the left if using `LPUSH`.
4. **Limit N** is a positive integer sized for RAM and display needs, with input validation.
5. **Write + trim** is atomic if readers must not observe intermediate states or multiple writers exist.
6. **Payloads** have schema/version/ID and reasonable size; retries do not corrupt history semantics.
7. **TTL** is designed for the List key, not confused with per-element age retention.
8. **Reading history** uses `LRANGE` in small slices; offset pagination is not treated as a snapshot on mutating Lists.
9. **Replication/persistence** matches acceptable data-loss tolerance; authoritative data is stored elsewhere if durability is required.
10. **Operational monitoring** covers `LLEN`, memory, latency, and List key count; tested under concurrent load.

## 17. Key Takeaways

- **Bounded-size lists** with newest items on the left use the pattern `LPUSH key value` followed by `LTRIM key 0 N-1`.
- **`LRANGE` reads history without deleting**, `LLEN` checks length; the stop index is **inclusive**, so keeping 100 elements stops at 99.
- When **one atomic logical update** is required, use `MULTI/EXEC` or Lua so no intermediate state is exposed between insert and trim.
- Lists **can hold duplicate elements**; retries after timeouts can insert the same event again.
- **Capping N is neither age-based retention nor a hard byte cap**. `EXPIRE` applies to the whole key, not individual elements.
- Lists fit small **recent views**. Streams fit event streams with IDs/consumer groups; Sorted Sets help when sorting and deleting by score/timestamp.
- For important data, a bounded-N List should serve as a **recent read layer**, not the sole source of history; account for persistence, replication, backups, and the primary datastore.

By mastering `LPUSH`, `LTRIM`, `LRANGE`, count bounds, and atomicity, you can build recent activity histories with controlled cost that serve UIs and caches well while avoiding misusing Lists where time-range queries or delivery guarantees are required.
