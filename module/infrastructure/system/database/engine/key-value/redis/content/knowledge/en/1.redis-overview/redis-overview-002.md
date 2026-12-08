# The Key–Value Model and Data Structure Server in Redis

Redis is commonly introduced as a **key–value** database. That description is accurate but incomplete: Redis is also a **data structure server**, where applications send commands for the server to operate directly on String, Hash, List, Set, Sorted Set, Stream, and other data types.

The essential point to grasp is that each key identifies a typed value; that type determines the operations Redis can execute **directly on the server**. As a result, the application does not necessarily have to read the entire value, modify it in its own memory, and write it back.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain Redis's `key → value` model and distinguish **key name**, **value type**, and **value content**.
- Describe why Redis is a data structure server rather than just a store for strings by key.
- Choose String, Hash, List, Set, Sorted Set, or Stream for a common requirement.
- Read and practice basic Redis commands, and recognize data-type mismatch errors (`WRONGTYPE`).
- State how TTL, atomic command handling, memory, persistence, and key design affect real-world applications.

## 2. How Does Redis Store Data?

You can picture Redis as managing a set of mappings:

```text
key                            value (has one data type)
---------------------------------------------------------------
session:token_A7              String  "user:42"
user:42                       Hash    {name: "Linh", level: "gold"}
users:online                  Set     {"42", "81"}
leaderboard:weekly            Sorted Set {("user:42", 150), ...}
queue:emails                  List    ["msg-1", "msg-2"]
stream:orders                 Stream  records with ordered IDs
```

A **key** is a unique name within a logical Redis database. A key is a sequence of bytes; in practice, human-readable characters and the `:` separator are commonly used for grouping, such as `user:42` or `session:token_A7`. The `:` character is only a naming convention; Redis does not automatically create relationships or directories from it.

The **value** attached to each key has **one specific Redis type** at a given time. A Hash value can contain many field–value pairs and a Set can contain many elements, yet everything still belongs to *one key*. Two different keys can hold two different data types; Redis does not require every key to follow the same schema.

**Example:** `user:42` is a key of type Hash. `name` and `level` are *fields inside the Hash*, not automatically independent keys. The command `HGET user:42 name` reads a single field; the command `GET user:42` is invalid because `GET` only works with String values.

> Terminology note: A String in Redis is a **byte sequence**, which can hold text, numbers in string representation, or binary data. String should not be understood as being used solely for storing text.

## 3. Why Is Redis Called a "Data Structure Server"?

Applications connect to Redis over its protocol (typically TCP, using the Redis Serialization Protocol — RESP). The application sends **commands** such as `HSET`, `SADD`, `ZADD`, or `INCR`; Redis checks the data type, executes the command on the server-managed data, and returns the result.

```mermaid
flowchart LR
    A["Application / redis-cli"] -->|"Redis commands over network"| R["Redis server"]
    R --> K1["session:token_A7<br/>String"]
    R --> K2["user:42<br/>Hash"]
    R --> K3["users:online<br/>Set"]
    R --> K4["leaderboard:weekly<br/>Sorted Set"]
    R --> K5["stream:orders<br/>Stream"]
    R -->|"Response"| A
```

Compare two ways of incrementing a counter:

- With a key–value store that only supports reading/writing whole values, the application typically has to `GET`, compute `+1`, and then `SET`. Two applications doing this concurrently can overwrite each other's results.
- With Redis, the application uses `INCR page:views`. The server increments the number in **a single atomic command** and returns the new value. There is no need to transfer the entire value back to compute and rewrite it.

The difference is also evident in `SISMEMBER` (checking membership in a Set), `HINCRBY` (incrementing a numeric field in a Hash), or `ZRANGE` (retrieving members by rank in a Sorted Set). Operations are defined by **data structure** rather than just `GET` and `SET`.

Redis processes most commands via an event loop, and the execution of individual regular commands is atomic on the server. This does **not** mean a sequence of multiple independent commands automatically becomes a transaction, nor that every command has the same processing cost.

## 4. Core Data Types and How to Choose

| Data Type | Data and Properties | Typical Commands | Use When |
| --- | --- | --- | --- |
| **String** | A sequence of bytes; can represent numbers | `SET`, `GET`, `INCR`, `MGET` | Simple cache, session token, configuration, counters |
| **Hash** | Collection of field–value pairs inside one key | `HSET`, `HGET`, `HMGET`, `HINCRBY` | User profile, attributes of a single object |
| **List** | Ordered sequence, allows duplicate elements; operations at both ends | `LPUSH`, `RPUSH`, `LPOP`, `LRANGE` | Simple queue, task list, recent history |
| **Set** | Collection of **unique** elements, order not guaranteed | `SADD`, `SISMEMBER`, `SREM`, `SINTER` | Member groups, permissions, tags, set relationships |
| **Sorted Set (ZSet)** | Each unique member has a **score**; sorted by score | `ZADD`, `ZSCORE`, `ZRANGE`, `ZINCRBY` | Leaderboards, priority queues, scored data |
| **Stream** | Sequence of records with ordered IDs; supports continuous reading and consumer groups | `XADD`, `XRANGE`, `XREAD`, `XREADGROUP` | Event streams, business logs, asynchronous processing |

Commonly confused points:

- **List vs. Set:** List has positional order and allows duplicates; Set guarantees each element appears only once, but display order is not fixed.
- **Set vs. Sorted Set:** Set fits questions like "is it in the set?"; Sorted Set adds a score to ask "what rank is it?" or "who has the highest scores?".
- **Stream vs. List:** List is convenient for simple queues; Stream has record IDs and consumer group reading mechanisms. Stream does not automatically guarantee exactly-once processing; applications must design appropriate acknowledgment and duplicate-handling logic.
- **Hash vs. JSON as a String:** Hash lets you read/edit individual fields with `HGET`/`HSET`. If you store whole JSON as a regular String, `GET`/`SET` operates on the entire JSON string; dedicated commands for JSON documents require the corresponding feature or module.

Redis also supports specialized representations and commands for bitmaps, HyperLogLog, geospatial data, and other structures. You should understand the six types above first because they clearly demonstrate the mindset of selecting a data structure based on the operations required.

## 5. Practice with `redis-cli`

Suppose we are building an e-commerce application. The following examples use `redis-cli` connected to a running Redis instance configured for a practice environment. Each command can be run individually; key names are only examples.

### 5.1. String: Expiring Login Session and Counter

```bash
redis-cli SET session:token_A7 "user:42" EX 900
redis-cli GET session:token_A7
redis-cli TTL session:token_A7

redis-cli SET stats:product:9:views 0
redis-cli INCR stats:product:9:views
redis-cli INCRBY stats:product:9:views 5
redis-cli GET stats:product:9:views
```

`SET ... EX 900` writes the value and sets a time to live of **900 seconds in the same command**. `TTL` returns the remaining seconds (changing over time); `-1` means the key exists without an expiration, and `-2` means the key does not exist. An expired session string can no longer be read as a valid key.

The counter starts at `0`, increases by `1` and then `5`, so the final `GET` returns `"6"`. `INCR` and `INCRBY` operate atomically on integers represented as Strings; if the value is not a valid integer, the command returns an error.

### 5.2. Hash: Storing an Object by Attribute

```bash
redis-cli HSET user:42 name "Linh" level "gold" login_count 4
redis-cli HGET user:42 name
redis-cli HMGET user:42 name level
redis-cli HINCRBY user:42 login_count 1
redis-cli HGETALL user:42
```

`user:42` is **one Hash key**, with three fields `name`, `level`, and `login_count`. `HINCRBY` increments only the numeric field without needing to read and rewrite the entire object. `HGETALL` retrieves all fields and values; for very large Hashes, consider the cost of returning large amounts of data.

### 5.3. Set: Storing a Unique Collection of Members

```bash
redis-cli SADD users:online "42" "81" "42"
redis-cli SISMEMBER users:online "42"
redis-cli SCARD users:online
redis-cli SMEMBERS users:online
```

Even though `"42"` is added twice, the Set still contains only two distinct members; `SCARD` returns `2`. `SISMEMBER` returns `1` if the element exists and `0` if not. The result of `SMEMBERS` has no guaranteed order; do not rely on the returned order for pagination or ranking.

### 5.4. List: Simple Queue

```bash
redis-cli RPUSH queue:emails "msg-1" "msg-2"
redis-cli LRANGE queue:emails 0 -1
redis-cli LPOP queue:emails
```

`RPUSH` appends to the tail and `LPOP` pops from the head, so the first element popped is `msg-1`. If you need multiple workers, retries, completion acknowledgment, or event history storage, you must design additional reliability mechanisms; consider Stream for processing flows with consumer groups.

### 5.5. Sorted Set: Leaderboard

```bash
redis-cli ZADD leaderboard:weekly 150 "user:42" 170 "user:81"
redis-cli ZINCRBY leaderboard:weekly 30 "user:42"
redis-cli ZRANGE leaderboard:weekly 0 9 REV WITHSCORES
```

Each member has **one score**. After incrementing, `user:42` reaches `180`, ranking above `user:81` at `170`. `REV` retrieves in descending score order; `WITHSCORES` displays the scores as well. When scores are tied, Redis applies an additional sorting rule by member; applications need to understand this when handling ties.

### 5.6. Stream: Logging Events with IDs

```bash
redis-cli XADD stream:orders '*' order_id "o1001" event "created"
redis-cli XADD stream:orders '*' order_id "o1001" event "paid"
redis-cli XRANGE stream:orders - +
```

`XADD` with `*` asks Redis to generate the record ID. `XRANGE ... - +` reads records in the ID range from start to end. Stream is appropriate when you need to track a sequence of events rather than only the final state of an object. For long-running applications, you must proactively manage Stream size and consumer group acknowledgment/replay strategies.

### 5.7. Type Checking and Common Errors

```bash
redis-cli TYPE user:42
redis-cli HGET user:42 name
redis-cli GET user:42
redis-cli EXISTS user:42
```

`TYPE user:42` returns `hash`; `HGET` is valid, while `GET user:42` returns a `WRONGTYPE` error because `GET` requires a String. `EXISTS` returns `1` if the key exists. This demonstrates that a key name **does not carry its own schema**: the application must use the right command for the stored data type.

## 6. Data Modeling: Choose Operations Before Choosing Keys

Redis does not operate like relational tables with columns, foreign keys, and general `JOIN` commands. When designing, ask: **how does the application need to query or update the data?** Then choose the appropriate structure and key names.

| Requirement | Suggested Key Organization | Why |
| --- | --- | --- |
| Retrieve user name and level by ID | `user:42` → Hash | Read/edit individual fields with `HGET`/`HSET` |
| Look up login session and auto-expire | `session:token_A7` → String + TTL | Fast `GET`, `SET ... EX` sets expiration on creation |
| Check online members | `users:online` → Set | Prevents duplicates and supports `SISMEMBER` |
| Get top 10 weekly scorers | `leaderboard:weekly` → Sorted Set | Queries ordered by score |
| Read order events by ID | `stream:orders` → Stream | Has record ordering and resume point |
| Increment page views | `stats:page:home:views` → String | Uses atomic `INCR` |

A manageable naming pattern is `<entity-type>:<identifier>:<purpose>`, such as `product:9:stock` or `user:42:notifications`. This is an application-side convention; Redis does not enforce this naming structure. Keys should be short enough to save memory yet clear enough for operations and avoiding collisions across features.

You should distinguish between **one Hash holding multiple fields** and **multiple independent String keys**. For example, a Hash `user:42` can group attributes frequently read together, whereas `user:42:login_attempts` can be a String counter with its own TTL policy. Which approach to choose depends on operations, data lifecycle, concurrent access, and how the system scales.

You must also consider **size and element count**. Fetching an entire huge Hash, Set, or List in one command can cause slowdowns and consume bandwidth; the ability to operate directly on data structures does not mean every command has constant cost.

## 7. Characteristics Affecting the Key–Value Model

### 7.1. TTL Tied to Data Lifecycle

Redis keys can have an expiration, such as login sessions or cached results. The command `EXPIRE session:token_A7 900` sets a timeout on an existing key; `PERSIST` removes the timeout. Basic examples apply TTL at the **key level**, so when splitting data across multiple keys, you must define the lifecycle for each corresponding key. Some Redis versions also provide per-field expiration for Hashes; this capability depends on the version in use.

TTL is a **data expiration policy**, not a replacement for authentication or session revocation at the application layer. Setting an appropriate TTL also helps prevent temporary data from remaining in memory indefinitely.

### 7.2. Command-Level Atomicity and Multi-Step Updates

A single command such as `INCR`, `HINCRBY`, or `SADD` is executed atomically by Redis; other clients do not observe partially modified state inside that command. However, a sequence of `GET` followed by `SET` in two separate commands can suffer race conditions when multiple clients update concurrently.

When business logic requires **multiple related operations**, evaluate `MULTI`/`EXEC`, `WATCH`, Lua scripts, or Redis Functions depending on requirements. Atomicity of an operation does not mean the data has been durably written to disk.

### 7.3. Memory, Persistence, and Replication

Redis typically keeps the active dataset in **RAM**, providing low latency while requiring control over capacity and query patterns. Redis can use RDB snapshots and/or AOF to recover data, depending on configuration. Replication copies data to other nodes, and Cluster distributes keys across shards.

Three concepts must be kept distinct: **fast in-memory operations**, **ability to recover after a crash**, and **availability to serve when a node fails**. You must not infer that a command returning success is always durably stored on disk or that every replica has already received the data.

In Redis Cluster, multi-key operations are also subject to hash-slot placement constraints. Designing a set of keys to be used together requires considering data distribution from the outset.

## 8. Common Design Mistakes

1. **Using one large JSON String for every use case.** Updating a single attribute requires reading/rewriting the entire value, increasing transfer volume and overwrite risk. Consider Hash when fields are frequently modified individually; JSON as a String remains reasonable if the application mostly reads/writes the whole document.
2. **Assuming Set has order or duplicate elements.** When positional order is needed, choose List; when score-based ranking is needed, choose Sorted Set.
3. **Mixing data types on the same key name.** Two places both using `user:42`, one calling `SET` and another calling `HSET`, will cause `WRONGTYPE` errors or break application assumptions. Standardize naming conventions and key types.
4. **Using `GET` + `SET` to increment counters.** Under concurrent access, updates are easily lost. Use `INCR`, `INCRBY`, or an appropriate atomic operation.
5. **Forgetting TTL or failing to bound structure size.** Sessions, caches, queues, and Streams can grow memory usage continuously. Design expirations, element limits, deletion rules, and monitor actual usage.
6. **Listing all keys with `KEYS *` on large systems.** `KEYS` can scan the entire keyspace and impact latency. When needing to iterate in batches operationally, consider `SCAN`, while understanding that it does not provide a consistent snapshot of changing data.

## 9. Self-Check Scenarios

**Scenario A.** Need to check whether a user has "liked" a post, disallowing duplicate user IDs. Choose `Set` (e.g., `post:9:likes`), add with `SADD`, and check with `SISMEMBER`. To count, use `SCARD`.

**Scenario B.** Need to rank players by continuously changing scores. Choose `Sorted Set`; members are player IDs and scores are points. Use `ZINCRBY` to update and `ZRANGE ... REV` to read the top group.

**Scenario C.** Need to store three user attributes and update only `login_count`. Choose `Hash`, store at `user:42`, and increment with `HINCRBY`. Calling `GET user:42` would trigger a type error.

**Scenario D.** Two clients both read a counter at `10`, then each adds `1` locally and writes `SET`. The result may end up as `11` because one update overwrites the other. Two consecutive `INCR` commands will bring the counter to `12` if both succeed and no other operation intervenes to change the value.

## 10. Key Takeaways

- Redis maps **key → typed value**. The key identifies the data; the value's type defines the available set of commands.
- Values can be **server-managed composite structures**, allowing many operations to run directly on Redis and avoiding full read–modify–write cycles.
- Choose types based on **the queries and updates needed**: String for values/counters, Hash for attributes, List for sequences, Set for uniqueness, Sorted Set for scores/rankings, and Stream for events with IDs.
- To use Redis properly in production systems, data structure design must go hand in hand with **TTL, atomicity, memory capacity, persistence capabilities, and key distribution**.

Mastering this model lays the foundation for learning cache design, Redis transactions, replication, clustering, Java clients, and performance diagnostics.
