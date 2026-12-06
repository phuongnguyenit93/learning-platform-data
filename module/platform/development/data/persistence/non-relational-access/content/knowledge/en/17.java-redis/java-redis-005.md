# Pipelining to Reduce Network Round Trips and Its Atomicity Limits

Suppose a Java API needs to fetch the progress of 100 lessons from Redis. If the code sends `GET` for the first key, **waits for the response**, and only then sends `GET` for the second key, network wait time repeats up to 100 times. **Redis pipelining** lets the client send multiple commands back-to-back without waiting for each individual command's reply before dispatching the next. The server still processes each command and returns **one reply per command**, while the client collects the responses afterward. By overlapping network transmission and reception, pipelining typically improves throughput and *overall batch* latency.

However, a pipeline containing `INCR score:u42` followed by `EXPIRE score:u42 3600` **is not a transaction**. Another client can have commands interleaved between pipeline commands; one command in the batch can succeed while a subsequent one fails; and a dropped connection can leave Java uncertain how many commands the server executed.

This lesson belongs to the **Java and Redis** chapter of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, covering Java applications accessing NoSQL models: MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph). We will distinguish **pipelining to cut network wait time**, **single atomic Redis commands**, **`MULTI/EXEC` for grouped execution**, and **Lua/Redis Functions for server-side atomic logic**. Primary examples use **Lettuce** and **Spring Data Redis**, along with batch sizing, memory limits, Redis Cluster, error handling, and exercises.

## 1. What Is Pipelining in the Client–Server Protocol?

Redis processes commands over a request–response protocol. Under **sequential** calls, the client sends the next command only after receiving the previous command's reply. Under pipelining, the client sends multiple commands without awaiting each reply individually; Redis receives, processes, and returns the corresponding replies.

```mermaid
sequenceDiagram
    participant J as Java client
    participant R as Redis server
    Note over J,R: Sequential calls
    J->>R: GET progress:u42:l01
    R-->>J: COMPLETED
    J->>R: GET progress:u42:l02
    R-->>J: IN_PROGRESS
    J->>R: GET progress:u42:l03
    R-->>J: COMPLETED
    Note over J,R: Pipelined calls
    J->>R: GET progress:u42:l01
    J->>R: GET progress:u42:l02
    J->>R: GET progress:u42:l03
    R-->>J: COMPLETED
    R-->>J: IN_PROGRESS
    R-->>J: COMPLETED
```

In a pipeline, all three replies still exist, and the application must **correlate them back to the three sent commands**. Pipelining does not collapse three `GET` calls into a single result, nor does it guarantee they observe the same snapshot of data.

### 1.1. Fewer RTT Waits, Not Necessarily Fewer Bytes Transmitted

Suppose the Java ↔ Redis network path has an average round-trip time (RTT) of `8 ms`, 100 commands are tiny, and Redis executes each quickly:

- **Sequential send-and-wait:** network latency alone approaches `100 × 8 ms = 800 ms`, plus execution and serialization.
- **Pipeline 100 commands:** the client dispatches the whole batch before waiting, avoiding 100 **serial** RTT stalls; total duration still includes RTT, transmitting all bytes, executing 100 commands, queuing, and responses.
- **There is no guarantee that “pipelining 100 commands takes only 8 ms”.** The server still executes all 100 commands; large batches incur buffer, network, and scheduler costs.

Pipelining optimizes the **request–response exchange pattern**; it does not guarantee fitting into a single TCP packet, shrinking payload size, or making Redis algorithms faster. Measure batch latency, per-request latency, and actual throughput.

### 1.2. Why Is Pipelining Not a Redis Cluster-Only Feature?

Standalone Redis also supports pipelining. All it requires is a client connection and operations that do not block waiting for each reply before issuing the next command. Redis Cluster complicates routing because keys belong to different hash slots/primaries, yet does not change the core principle of pipelining.

## 2. How Do Pipelining, Batching, MGET, and Transactions Differ?

| Mechanism | Primary Goal | Behavior on Redis Side | Atomic Guarantee for the Whole Group? |
| --- | --- | --- | --- |
| Sequential `GET`, `GET` | Simple, immediate use of each result | Separate commands and separate wait cycles | No |
| **Pipelining** `GET`, `GET` | Overlap I/O, reduce RTT stalls | Multiple independent commands, multiple replies | **No** |
| `MGET key1 key2` | Fetch multiple values in **one** command | One command across supported keys | Processed as a single operation on the relevant server/slot |
| `MSET key1 val1 key2 val2` | Set multiple keys in **one** command | One command, subject to key/slot limits | Atomic `MSET` semantics within supported scope |
| `MULTI ... EXEC` | Group commands for contiguous execution, optionally with `WATCH` | Commands queued then executed at `EXEC` | **Atomic execution as a group per Redis semantics**, yet **no full rollback** on runtime errors |
| Lua script / Redis Function | Conditional logic server-side | Single script/function invocation | Atomic execution against other Redis commands in scope; errors after side effects do not auto-rollback |

**Batch** is an application term describing “a group of work”, not a database guarantee. Batching via pipelining is completely different from batching via a single `MGET` command; pipelining `SET` and `EXPIRE` also differs fundamentally from a single `SET key value EX 600` command.

### 2.1. Prefer Single Commands When They Truly Express Intent

If fetching 20 keys on the **same Redis instance**, `MGET` can be simpler and more efficient than 20 pipelined `GET`s:

```redis
MGET progress:u42:l01 progress:u42:l02 progress:u42:l03
```

Note `MGET` returns an array that may contain nil values for missing keys; preserve the mapping between keys and indices. In **Redis Cluster**, multi-key commands generally require keys in the **same hash slot**, depending on command and client routing. Multiple pipelined `GET`s can be routed by a cluster client to multiple primaries, yet **do not provide cross-slot atomic execution**.

If setting both a value and a TTL together, replace:

```redis
SET cache:profile:u42 "payload"
EXPIRE cache:profile:u42 600
```

with the single command:

```redis
SET cache:profile:u42 "payload" EX 600
```

`SET ... EX` sets the value and expiration in **one operation**; two separate commands in a pipeline can leave a key written without its TTL if the second command fails.

## 3. Execution Reality: Redis Still Processes Individual Commands

A pipeline may send three commands:

```redis
INCR counter:views
GET counter:views
EXPIRE counter:views 3600
```

Redis does not turn these three commands into a transaction. Consider two concurrent connections:

```text
Connection A (pipeline):    INCR counter:views
Connection B:                                GET counter:views
Connection A (pipeline):    EXPIRE counter:views 3600

Server-observed order:
A: INCR -> B: GET -> A: EXPIRE
```

While commands sent on one connection execute in the order submitted on that stream, **commands from other connections can interleave** between them. To achieve atomicity for multi-step logic, use a single command, `MULTI/EXEC`, or Lua/Functions under appropriate constraints.

**Important:** Redis generally executes main command processing single-threaded, yet that **does not merge multiple independent commands into one atomic command**. Never infer from “Redis is single-threaded” that pipelines provide transactional isolation.

### 3.1. Can You Use One Command's Output to Build the Next Command Inside the Same Pipeline?

When logic requires **read → decide → write**, pure pipelining cannot finish the entire workflow in one round trip:

```text
GET balance:u42          -> must inspect balance first
if balance >= 40
   SET balance:u42 ...    -> depends on GET reply
```

You cannot simultaneously skip waiting for `GET` and compute in Java from an unreceived value. Splitting into two round trips opens a window for another client to alter the balance in between. When write conditions must hold, use an appropriate conditional command, `WATCH/MULTI/EXEC`, or server-side Lua/Function; never rely on pipelining to fix race conditions.

## 4. Deciding When Pipelining Is Worth Using

Pipelining is typically beneficial when:

- Java reads dozens or hundreds of independent cache keys whose key list is already known.
- Multiple cache keys need to be written **without depending on prior results**.
- Sending a group of Redis commands where sequential waiting incurs significant RTT overhead.
- Reducing request–response overhead when Redis commands are fast relative to network latency.

Pipelining is unhelpful or harmful when:

- Only a couple of commands are sent over ultra-low RTT; extra complexity may not pay off.
- A specialized command like `MGET`, `MSET`, `HMGET`, or `SET EX` expresses the problem directly.
- Multi-step logic must be **atomic**, needing conditional updates/CAS or consistent snapshots.
- Batches are huge, client/server buffers are tight, or callers demand minimal single-item latency.
- Commands span separate stores like MongoDB + Redis + Cassandra + Neo4j: **there is no cross-database Redis pipeline**.
- Writes hit multiple Redis Cluster keys/slots and business logic expects a cross-key transaction; pipelining does not provide one.

## 5. Java Lettuce: Dispatch Multiple Async Commands Before Waiting

**Lettuce** provides synchronous (`RedisCommands`), asynchronous (`RedisAsyncCommands`), and reactive APIs. With the sync API, calling `get()` and waiting for each result creates sequential request–response cycles. With the async API, you can **issue multiple commands before awaiting their `RedisFuture`s**, naturally pipelining over the connection.

Example reading three lesson progress keys on a Redis **standalone primary**:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class ProgressCacheReader {
    public static Map<String, String> readBatch(
            RedisClient client,
            List<String> keys) throws Exception {

        // client is long-lived in the application;
        // connection in this example is scoped to one task and closed.
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisAsyncCommands<String, String> async =
                connection.async();

            Map<String, RedisFuture<String>> pending =
                new LinkedHashMap<>();

            // Do not await responses inside the dispatch loop.
            for (String key : keys) {
                pending.put(key, async.get(key));
            }

            // Read results only after all commands are dispatched.
            Map<String, String> values = new LinkedHashMap<>();
            for (var entry : pending.entrySet()) {
                String value =
                    entry.getValue().get(500, TimeUnit.MILLISECONDS);
                values.put(entry.getKey(), value);
            }

            return values;
        }
    }
}
```

This snippet illustrates **dispatch–await sequencing**, not a complete production adapter:

- `RedisFuture` lets the next command dispatch **before waiting** for earlier responses.
- `LinkedHashMap` preserves key order; Redis returns nil for missing keys, which Lettuce maps to `null`. Never treat a cache miss as a Redis error.
- Calling `get(500, ...)` inside the wait loop **does not enforce a 500 ms total batch deadline**: each entry can wait up to 500 ms individually. Production code needs an overall deadline measured from batch start and proper cancellation/resource release per policy.
- Because a map is used, duplicate keys in the input list keep only **one entry** per key. If callers need positional duplicates preserved, use an indexed `List` or deduplicate first.
- Opening and closing the connection per call is purely for readability. Real systems must reuse lifecycle-managed `RedisClient` and connections/pools rather than repeating TCP/TLS handshakes per batch.
- For very large batches, bound in-flight command counts and release future references as they complete; never accumulate millions of futures in RAM.

### 5.1. Mistake: Using Async APIs Yet Awaiting Inside the Loop

```java
// Fails to achieve pipelining:
for (String key : keys) {
    String value = async.get(key).get(500, TimeUnit.MILLISECONDS);
    consume(key, value);
}
```

Because the next `GET` is dispatched only **after** the previous one returns, this remains sequential despite using the `async` API. To pipeline, dispatch first and await afterward, or compose completion handlers while preserving key mapping.

### 5.2. Result Ordering and Errors

Futures correlate replies back to each dispatched command. However:

- If `future1` fails, **do not assume** `future2` and `future3` were not executed.
- If a future times out client-side, Redis may still have executed the command and returned a late reply.
- If a connection drops mid-batch, some commands may have reached the server while others remained in the client queue.
- Never keep a faulted connection in an indeterminate queue state and replay increments/queue pushes without an idempotency policy.

For cache `GET`s, you can fall back or read the authoritative source within rate limits. For `INCR`, `LPUSH`, or `XADD`, the same retry policy can duplicate data.

## 6. Lettuce: Controlling Flushing Manually When Truly Needed

Lettuce flushes commands automatically depending on connection configuration. For certain workloads, you can **temporarily disable auto-flush**, enqueue a batch of commands, and flush them together. The goal is reducing flush/syscall overhead; it **does not create a transaction**.

Example reading keys on an **isolated connection not shared with any other thread**:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public static List<String> readWithManualFlush(
        RedisClient client, List<String> keys) throws Exception {

    try (StatefulRedisConnection<String, String> connection =
             client.connect()) {

        // Dedicated connection: autoFlush is connection-wide state.
        connection.setAutoFlushCommands(false);
        try {
            RedisAsyncCommands<String, String> async =
                connection.async();

            List<RedisFuture<String>> results = new ArrayList<>();
            for (String key : keys) {
                results.add(async.get(key));
            }

            // Must flush before awaiting futures!
            connection.flushCommands();

            List<String> values = new ArrayList<>();
            for (RedisFuture<String> future : results) {
                values.add(future.get(500, TimeUnit.MILLISECONDS));
            }
            return values;
        } finally {
            connection.setAutoFlushCommands(true);
        }
    }
}
```

**Warnings to keep in mind:**

1. `setAutoFlushCommands(false)` affects the **entire connection**. **Never invoke this** on a connection shared across concurrent threads/requests, or other callers' commands will stall in buffers or flush unexpectedly.
2. Always call `flushCommands()` after queuing commands; forgetting to flush before waiting causes requests to time out because commands never left the socket buffer.
3. The snippet uses per-future timeouts; production requires an overall deadline, batch bounds, cancellation handling, metrics, and proper connection lifecycle.
4. On errors or disconnects before flushing, do not assume every command “definitely never reached the server”. Partial flushes or incomplete replies can occur; treat non-idempotent writes as **indeterminate outcomes**.
5. In Redis Cluster, manual flushing on cluster connections has driver- and routing-specific caveats; **do not copy this pattern directly to cluster** without verifying driver version and topology behavior.
6. For small workloads with default auto-flush, async Lettuce already pipelines effectively; manual flush is not mandatory and can even raise latency by holding commands longer.

## 7. Spring Data Redis: `executePipelined` and Serialization

In Spring Data Redis, `RedisTemplate` / `StringRedisTemplate` exposes `executePipelined` to run multiple Redis commands in a pipeline over a template-managed connection.

Example using `StringRedisTemplate` to read three cached entries:

```java
import org.springframework.data.redis.connection.RedisConnection;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class DashboardCacheReader {
    private final StringRedisTemplate redisTemplate;

    public DashboardCacheReader(StringRedisTemplate redisTemplate) {
        this.redisTemplate = redisTemplate;
    }

    public List<Object> readProgress() {
        return redisTemplate.executePipelined(
            (RedisCallback<Object>) (RedisConnection connection) -> {
                byte[] one = "progress:u42:l01".getBytes(StandardCharsets.UTF_8);
                byte[] two = "progress:u42:l02".getBytes(StandardCharsets.UTF_8);
                byte[] three = "progress:u42:l03".getBytes(StandardCharsets.UTF_8);

                connection.stringCommands().get(one);
                connection.stringCommands().get(two);
                connection.stringCommands().get(three);

                // Pipelined callback must return null per API contract.
                return null;
            }
        );
    }
}
```

Here `executePipelined` returns a list of results ordered by command dispatch according to **the template's pipeline processing**. With `StringRedisTemplate`'s default string serializers, GET replies are decoded to `String` (or `null` for missing keys). Keep in mind:

- Know the **serializers** configured for keys and values. If another service stored JSON/binary under a different serializer, reading via `StringRedisTemplate` yields garbled output or misses keys.
- **Never cast every element to String when a pipeline mixes command types.** For instance, `SET` may return Boolean/status, `INCR` returns a number, and `GET` returns a string.
- Never map `results.get(0)` to the wrong key: list positions match **command dispatch order**, not sorted key order.
- Catch exceptions and bound batch sizes externally. A mixed batch does not imply all-or-nothing success or failure.
- Across Spring Data versions, `RedisConnection` APIs and reply materialization differ; verify against your actual version rather than mixing `Lettuce RedisFuture` calls inside `RedisTemplate` callbacks.

### 7.1. Why Must the Callback Return `null`?

With `executePipelined(RedisCallback<?>)`, the **callback's return value** is not how pipelined replies are collected. The template gathers replies from the connection after flushing/closing the pipeline and returns them in `List<Object>`; hence the API contract mandates returning `null`. Trying to call `connection.get` and immediately read its return value inside the callback yields no real value and defeats pipelining.

### 7.2. Single Multi-Key Command vs `executePipelined`?

To read 100 keys on **the same Redis node**, `multiGet`/`MGET` (when API, serializer, cluster slots, and requirements align) can be simpler. `executePipelined` shines when independent commands **cannot be expressed as one multi-key command**, or when mixing non-atomic command groups. Pick by workload and correctness rather than API name.

## 8. Measuring Differences: Throughput, Latency, Memory, and Network

Never document “pipelining is 10× faster” without benchmarks under concrete conditions.

| Metric | Wait per Command | Moderate Pipeline | Oversized Pipeline |
| --- | --- | --- | --- |
| Serial RTT waits | High | Lower | Lower, though not zero |
| Redis commands executed | Unchanged | Unchanged | Unchanged |
| Total request/response bytes | Roughly unchanged by semantics | Roughly unchanged | Roughly unchanged |
| Memory for commands/replies/futures | Typically low | Scales with batch size | Can become huge |
| Latency of first command | Early reply | May wait for full batch processing | Can spike due to buffering or head-of-line blocking |
| Impact on disconnect | A few in-flight commands | Many outcomes to classify | Hard to reconcile; heavy replay/resource risk |
| Fairness issues | Load-dependent | Batch-dependent | Giant batches can starve other requests |

**Batch latency** is time until all replies arrive; **per-command latency** is time from dispatching a command until its reply arrives. Pipelining can raise throughput while worsening tail latency for concurrent requests if batches are oversized or connections are shared without bounds.

### 8.1. Estimating RTT by Example

Suppose there are 200 `GET`s, Java–Redis RTT is ~4 ms, and server execution per GET is tiny compared to RTT:

```text
Sequential synchronous calls:
  network waiting ~ 200 * 4 ms = 800 ms
  + Redis execution, serialization, queuing

Pipelining:
  network waiting is no longer serialized 200 times
  + execution time of all 200 GETs
  + transferring request/reply bytes, client processing, queuing
```

This is an **intuition model**, not a benchmark result. When Redis runs on localhost with ultra-low RTT and heavy commands, pipelining yields smaller gains. Over higher-latency cross-zone networks, pipelining independent commands helps much more—while demanding careful timeout and failover handling.

## 9. Bounding Batches and Backpressure: Never Queue Unbounded Commands

A common mistake is scanning millions of keys and issuing every `GET` asynchronously before awaiting. The client allocates millions of `RedisFuture`s; command buffers, output queues, and server response buffers balloon. Redis `maxmemory` does not prevent network/response buffers from blowing up memory.

**Empirical starting point:** try batches of roughly **50–500 commands** for small payloads, measure `p95/p99` and memory, and tune from there. This is neither a Redis limit nor a **universal magic number**. Heavy commands (hundreds-of-KB JSON, huge `HGETALL`s, long `LRANGE`s) require much smaller batches.

```mermaid
flowchart TD
    A["List of keys to process"] --> B["Split into bounded batches"]
    B --> C{"In-flight budget and deadline remaining?"}
    C -->|No| D["Bounded wait / reject early"]
    C -->|Yes| E["Dispatch batch async commands"]
    E --> F["Flush if using manual flush"]
    F --> G["Collect responses and errors"]
    G --> H["Release futures/buffers, record metrics"]
    H --> I{"More batches?"}
    I -->|Yes| B
    I -->|No| J["Return result or completion status"]
```

Essential constraints:

1. **Max in-flight commands** per connection/instance, not merely TCP connection limits.
2. **Batch size by bytes and command count**, since a 10-byte `GET` differs drastically from a 1-MB `HGETALL`.
3. **Bounded queues:** if producers outpace Redis, never buffer unbounded work in RAM.
4. **End-to-end request deadline**, covering permit acquisition, dispatch, flush, retries, and reply reading.
5. **Intentional cancel/close:** canceling a Java future does not stop Redis from executing an already-sent command.
6. **Resource lifecycle:** long-lived client, managed connections, and never toggle `setAutoFlushCommands(false)` on shared connections.
7. **Workload isolation:** critical cache GETs should not share all slots/permits with background backfill or reporting batches.

### 9.1. Do Not Treat a Connection Pool as Sufficient Concurrency Limiting

Lettuce can multiplex many commands onto a single connection. Thus even a 10-connection pool can accumulate huge numbers of in-flight requests. An adapter-level semaphore/bulkhead or bounded queue protects Redis and Java heap; driver limits govern different resources and do not replace it.

## 10. Pipelines Are Non-Atomic: Counter and TTL Example

Scenario: “increment view count, but keep the counter for only 1 hour”:

```redis
INCR views:u42:l17
EXPIRE views:u42:l17 3600
```

Running both commands in a pipeline can produce:

| Time | Event | Consequence |
| --- | --- | --- |
| `T1` | `INCR` succeeds | Counter increments |
| `T2` | Another client's command interleaves | Reads/acts before TTL is attached |
| `T3` | Connection drops before `EXPIRE` reaches server | Counter incremented **without** the intended TTL |
| `T4` | Java retries entire pipeline | `INCR` can increment **a second time** |

Alternatives depending on requirements:

- To set a fresh key with TTL, use **`SET key value EX 3600`** as one command.
- To increment and conditionally attach TTL atomically, use a tested **Lua script / Redis Function**.
- To group independent commands where intermediate states are acceptable, pipelining suffices.
- To coordinate updates across MongoDB/Cassandra/Neo4j, Redis Lua still provides no cross-store transactions.

### 10.1. Individual Commands in a Pipeline Can Fail

Consider a batch:

```redis
SET counter:u42 "oops"
INCR counter:u42
GET counter:u42
```

`SET` succeeds. `INCR` on a non-numeric string returns a type error; `GET` still returns `"oops"`. The pipeline does not roll back `SET` because `INCR` failed. Clients must inspect **each command's reply/error** and reconcile business state based on partial effects rather than catching one exception and assuming the entire batch failed.

## 11. `MULTI/EXEC`: Grouped Execution, Not Pipelining

Standard Redis transaction:

```redis
MULTI
INCR counter:u42
EXPIRE counter:u42 3600
EXEC
```

After `MULTI`, Redis queues commands; `EXEC` runs them sequentially without other clients' commands interleaving **among the executed group**. However:

- Redis transactions have no general rollback if one command runs and a later command hits a **runtime error**.
- Queue-time or syntax errors follow separate rules causing `EXEC` to abort; distinguish them from execution-time errors.
- A transaction does not let you read `GET` and decide a `SET` in Java *while queuing* and still stay atomic.
- In Redis Cluster, keys in a multi-key transaction must share the **same hash slot** where supported.
- `MULTI/EXEC` does not guarantee changes replicated or fsynced before failover. Atomic execution and durability are independent axes.

**You can pipeline sending `MULTI`, queued commands, and `EXEC`**, yet atomicity comes from the **`EXEC` transaction mechanism**, not from pipelining. Prefer version-appropriate client transaction APIs rather than manually parsing `QUEUED` and `EXEC` replies inside raw pipelines.

### 11.1. `WATCH`: Optimistic Concurrency Protecting Read–Modify–Write

Suppose we deduct 40 points only if the balance suffices:

```redis
WATCH points:u42
GET points:u42
# Java checks GET result before proceeding
MULTI
SET points:u42 60
EXEC
```

If another client mutates the watched key between `WATCH` and `EXEC`, `EXEC` aborts due to conflict per Redis semantics. Retry boundedly or return conflict.

**A round trip is still needed to fetch `GET`**, because Java's decision depends on the reply. Pipelining cannot remove that round trip. For compact conditional logic, Lua/Functions cut both RTT and race windows.

## 12. Lua Scripts: Multi-Step Logic in One Atomic Invocation

Example incrementing a score only when the current version matches while updating state and version on **one Hash**:

```lua
-- KEYS[1] = "progress:{u42}:l17"
-- ARGV[1] = expectedVersion
-- ARGV[2] = newState
local expected = tonumber(ARGV[1])
if not expected then
    return redis.error_reply('invalid version')
end

local current = redis.call('HGET', KEYS[1], 'version')
if not current or tonumber(current) ~= expected then
    return 0 -- conflict or missing key
end

redis.call('HSET', KEYS[1],
           'version', tostring(expected + 1),
           'state', ARGV[2])
return 1
```

The script executes **conditional read and update** in one server-side execution, preventing other clients' commands from interleaving within that Redis scope. Compared to `GET` then `HSET` from Java, it brings two benefits:

1. Fewer RTTs by sending a single supported `EVAL`/`EVALSHA`/Redis Function call.
2. Protects the version condition right at mutation time, removing the read-write race gap.

Keep its limits clear:

- Scripts are **not** distributed transactions across Redis Cluster nodes or MongoDB/Neo4j/Cassandra.
- In Redis Cluster, all keys accessed must be declared/routed properly and share the **same slot** when accessing multiple keys.
- Long/heavy scripts block other Redis operations while running; never loop over millions of elements in one Lua script.
- Redis scripting offers no general rollback if a script performs side effects and hits a runtime error later.
- Success on the primary does not prove replication/AOF fsync durability across every crash.
- `expectedVersion` must be properly typed, and retries must distinguish “I already succeeded before timing out” from “another client updated”. Operation IDs enable business reconciliation.

### 12.1. Quick Goal-to-Mechanism Mapping

| Goal | Typical Appropriate Approach |
| --- | --- |
| Read 100 independent keys | `MGET` if same slot/instance and contract matches, or pipelined GET |
| Write 100 independent cache keys | Pipelined SET in bounded batches, handling per-command errors |
| Write one value with TTL | `SET ... EX` |
| Atomically assign multiple keys in one slot | Evaluate `MSET` or supported transaction/script |
| Check version then update a Hash | Lua/Function or proper CAS design |
| Group commands without runtime-error rollback | `MULTI/EXEC`, respecting Redis transaction limits |
| Persist data durably across failover | Persistence/replication design and authoritative store; pipelines/transactions do not replace them |
| Update Redis and MongoDB together | No cross-datastore Redis pipeline transaction; use authoritative store + outbox/saga/idempotency |

## 13. Redis Cluster: Multi-Node Routing Has No Global Ordering

Redis Cluster maps keys to **hash slots**, where different primaries own different slots. A Cluster client like Lettuce routes independent commands to their respective nodes. If a pipeline contains:

```redis
SET progress:u42:l17 COMPLETED
SET progress:u55:l08 IN_PROGRESS
GET progress:u42:l17
GET progress:u55:l08
```

commands may go to **two different primaries**. Consequently:

- There is no **cluster-wide** execution order across commands hitting different primaries.
- There is no atomic transaction across two hash slots merely because commands share a pipeline.
- Command ordering to a single node/connection must be reasoned about alongside driver routing, retries, and topology changes.
- During failover or slot migration, clients receive `MOVED`/`ASK` and refresh topology/redirect per client API; dropped connections post-dispatch still yield unknown outcomes.
- Widely scattered multi-key batches increase touched nodes and reply aggregation overhead; never equate “one Java pipeline” with “one network round trip to the cluster”.

### 13.1. Hash Tags and Multi-Key Commands

Redis Cluster supports hash tags so keys with identical tags hash to the same slot:

```redis
SET progress:{u42}:l17 COMPLETED
SET progress:{u42}:l18 IN_PROGRESS
MGET progress:{u42}:l17 progress:{u42}:l18
```

Both keys share `{u42}`, permitting `MGET` or multi-key scripts where supported. **Never put every user under one global tag** like `{all-users}` just to simplify transactions: that creates a severe hot slot/node and defeats sharding.

When data spans distinct slots yet requires cross-key invariants, redesign the data scope or move the invariant to an authoritative store with matching transactions. A pipeline cannot commit two cluster primaries atomically.

## 14. Pipelined Writes: Handling Partial Success and Lost Replies

Suppose Java dispatches 3 commands in one batch:

```redis
SET cache:progress:u42:l17 COMPLETED
INCR metric:completions
XADD activity:events * userId u42 lessonId l17 type completed
```

Losing the connection after Redis already received some commands is tricky:

```mermaid
sequenceDiagram
    participant J as Java service
    participant R as Redis primary
    J->>R: SET cache...
    J->>R: INCR metric...
    J->>R: XADD activity...
    R-->>J: OK for SET
    Note over J,R: Connection drops before client receives all replies
    Note over R: One or more remaining commands may have run
    Note over J: Batch outcome is not all-or-nothing
```

Java must classify signals carefully:

| Signal | What Can Be Concluded | What Must Not Be Concluded |
| --- | --- | --- |
| A `SET` future completes `OK` | That command succeeded per observed reply | All other commands in the batch succeeded |
| An `INCR` future returns a number | Increment executed and returned a count | Command was fsynced or idempotent across HTTP retries |
| A command returns a type error | That command failed with a semantic error | Server rolled back earlier commands |
| Future timeout | Client missed the result within deadline | Server definitely did not execute the command |
| Connection error during flush | Batch outcome may be partially unknown | Every command was aborted |
| Re-reading cache shows new value | Read path currently holds that value | Causal preconditions, side effects, and durability are sufficient |

### 14.1. Assign Stable Operation IDs to Non-Idempotent Writes

If each lesson-completion event must emit **exactly one activity entry**, attach a stable `eventId` from the authoritative source. Cache updates and metric/read-model updates keyed by version/event ID can be deduplicated. Never let Java lose a connection, generate another `XADD ... *`, and double-increment metrics for one business event.

An architectural layout for a learning platform:

```text
MongoDB (authoritative source):
  progress.version = 8, state = COMPLETED
  outbox eventId = e900, version = 8

Worker:
  apply Redis cache only if event version is newer
  record processed eventId in an appropriate store
  update other read models per policy
```

Pipelining speeds up workers applying **independent cache writes**, yet **does not ensure each event executes once**. If dedup markers and metric increments must be atomic in Redis, consider Lua/Functions or co-locating both in one slot; if business invariants demand source transactions, execute them at the authoritative source first.

## 15. Pipelining and Consistency: Command Ordering Differs from Snapshots / Read-Your-Writes

On a single Redis primary over a stable connection, `SET key v2` followed by `GET key` on the same stream executes in order. Yet this guarantee has boundaries:

- If clients read from a lagging **replica**, `GET` may return `v1` even after the primary ACKed `SET`.
- If Redis fails over to a replica missing recent writes, `v2` may vanish on the new primary.
- Commands dispatched across different connections or primaries have no default global order.
- When Redis caches MongoDB authoritative data, caches can lag due to **consumer lag** even with zero Redis replication lag.
- `WAIT` can await replica ACKs for prior writes on the **same connection** per Redis semantics; it does not make a pipeline transactional or guarantee fsync across all replicas.

An API confirming lesson completion **should not** rely on an unverified pipelined cache batch instead of authoritative state. For reads needing read-your-writes, route reads to the authoritative source/causal session or appropriate datastore mechanism; for dashboards tolerating lag, define a freshness budget and measure lag.

### 15.1. Do Not Confuse a Pipeline with Commands Wrapped in One HTTP Request

One Java HTTP request might pipeline 10 Redis commands, yet **the HTTP request boundary is not a DB transaction boundary**. If the 7th operation fails, what should the controller return? Define a per-command outcome contract or business recovery—never return `200 OK` blindly just because 9 of 10 succeeded.

## 16. Driver Retries, Reconnects, Timeouts, and Cancellation

Lettuce and Spring Data Redis perform reconnects, buffering, and retries depending on configuration. Settings like `autoReconnect`, disconnected request queuing, command timeouts, and topology refresh strongly affect pipelines running during Redis outages.

Manage **three time layers**:

1. **Acquire/queue wait:** waiting for admission permits, semaphores, connections, or dispatch memory.
2. **Command timeout:** client/Redis response wait limit.
3. **Overall deadline:** total API budget covering all commands, retries, result processing, and fallbacks.

A batch of 100 futures awaiting `500 ms` each inside a `for` loop **does not cap total time at 500 ms**. To enforce a 700 ms overall deadline, compute an absolute deadline upfront and pass **remaining time** to each wait, or compose `CompletionStage` with an overall timeout.

### 16.1. Canceling a Future Does Not Guarantee Canceling Server Execution

`future.cancel(true)` or client HTTP disconnects stop Java from waiting, yet already-dispatched commands can still run on Redis. This matters critically for `INCR`, `LPUSH`, `XADD`, scripts, and transactions. Every operation needs explicit retry semantics instead of “if it timed out, retry it”.

### 16.2. When Redis Errors, Should You Enlarge Batches to Catch Up?

No. When the server is slow or sockets back up, pushing more in-flight commands bloats client queues, server reply buffers, and load. Use circuit breakers or bulkheads for non-essential paths, bounded retry budgets, metric-driven adaptive batch sizes, and fallbacks only when alternative stores have spare capacity.

## 17. Designing a Maintainable Java API Around Pipelining

Never leak `RedisFuture`, pipeline connections, and raw per-command reply types into controllers. Define a domain-layer port:

```java
import java.time.Instant;
import java.util.Map;
import java.util.Set;

record ProgressCacheValue(
    String state,
    long version,
    Instant updatedAt
) {}

interface ProgressCache {
    // Reads by key; entries may be missing or expired.
    Map<String, ProgressCacheValue> readMany(Set<String> keys);

    // Best-effort projection: no whole-batch transaction guarantee.
    CacheBatchResult writeMany(Map<String, ProgressCacheValue> values);
}

record CacheBatchResult(
    int acknowledged,
    int failed,
    int unknown,
    Set<String> keysNeedingReconciliation
) {}
```

`CacheBatchResult` here is only an **illustrative contract**, not a Lettuce return type. In real implementations, distinguish:

- **Reads:** nil differs from timeout; cached state may be stale.
- **Writes:** confirmed/failed/unknown tracked **per key/command**; never declare “whole batch succeeded” on partial errors.
- **Fallbacks:** authoritative sources have dedicated bulkheads; mass cache misses must not trigger stampedes.
- **Versioning:** apply only newer revisions so delayed batches cannot overwrite fresher state.
- **Observability:** log bounded correlation/event IDs, never sensitive values.
- **Durability:** wiped caches must be rebuildable; if Redis holds authoritative data, define RPO/replication/persistence independently of pipelining.

### 17.1. Dedicated Bulkheads for Pipeline Batches vs Critical Operations

A cache-warming job sending 500 `SET`s per batch continuously can starve critical session checks if they share the entire in-flight budget, even though each Redis command is fast. Isolate budgets:

| Path | Policy |
| --- | --- |
| Session/permission check | Short deadline, prioritized limiter, reject overly stale caches if policy requires |
| Dashboard read-many | Bounded batches, rate-limited cache-miss fallbacks |
| Cache warm-up/rebuild | Throughput cap, checkpointed background execution, throttle when source is hot |
| Metrics/event projection | Deduplicate by event ID, never blindly retry counter increments |
| Admin/maintenance | Off-peak scheduling, never run unbounded pipelines on production |

## 18. Testing Performance and Correctness

Timing `GET` locally yields very different numbers from production network paths. Test both **RTT savings** and **atomicity limits**.

| Scenario | How to Execute | What Must Be Proven |
| --- | --- | --- |
| 100 sequential GETs vs pipeline | Hold data, key count, serializers, connections, and network RTT constant | Does pipelining cut total latency for real workloads? |
| 100 GETs vs same-slot MGET | Read equivalent keys | Choose simpler/faster option respecting cluster rules |
| Pipelining 10,000 keys | Test batch sizes 50/100/500 and inspect heap/reply buffers | Do not pick giant batches solely for peak throughput |
| Manual flush without calling flush | Test with short deadline | Unflushed commands time out; lifecycle must be right |
| Two concurrent clients | Client B sends GET between Client A's pipelined commands | Pipeline provides no group-wide isolation |
| Second command hits type error | `SET counter "oops"` then `INCR` | First command does not auto-rollback |
| Connection drops mid-write batch | TCP/Redis fault injection | Partial/unknown outcomes occur; adapter classifies and reconciles |
| Retrying `INCR` after timeout | Controlled ACK drop | Counter double-increments without deduplication |
| Multi-slot Redis Cluster | Pipelined GETs across multiple primaries | No cluster-wide ordering or atomicity |
| Redis failover during pipeline | Stop primary in lab | Distinguishes ACK from durability/replica lag |
| Redis cache + authoritative MongoDB | Worker consumes v8 then v7 | Projection does not regress state |
| GET returns nil | Query missing/expired key | Cache miss is not treated as driver exception |
| Mismatched Spring Data serializers | Read with different key/value codec than writer | Avoids garbled reads and false cache misses |

### 18.1. Which Metrics Should Be Measured?

- `batchSizeCommands`, `batchRequestBytes`, `batchResponseBytes`.
- `batchLatency p50/p95/p99`, `commandLatency p95/p99` by command type.
- `inFlightCommands`, pending future counts, queue depth/age, and rejected batch counts.
- `timeouts`, connection resets, reconnect counts, client command queue depth.
- `partialFailures` and `unknownOutcomes` on write batches.
- `redisCpu`, used memory, reply buffer/connection metrics where exposed, latency spikes.
- Cache hit/miss ratio, staleness lag vs authoritative source, fallback counts.
- `MOVED/ASK` or topology refresh events during cluster resharding or primary changes.

Never use `userId` or raw `key` as high-cardinality metric labels. Use controlled sampling/log correlation and scrub secrets and sensitive values from logs.

### 18.2. Benchmarks Must Preserve Units and Workloads

Comparing sequential 10-key reads against 100-key pipelines is invalid. Similarly, pipelining tiny `SET`s cannot compare directly against large `HGETALL`s. Measure **commands/sec**, **batch latency**, **API latency**, and **server CPU/memory** under matched conditions; warm up the JVM/client, reuse connections, and include realistic Java ↔ Redis network latency.

## 19. Lab Exercise: Loading and Updating Learning Progress

A Java platform has two business paths:

1. `GET /users/u42/dashboard` must read 100 Redis keys `progress:{u42}:l01`…`progress:{u42}:l100` to render status. Each value is JSON containing `state` and `version`.
2. A worker consumes `LESSON_COMPLETED(eventId=e900, userId=u42, lessonId=l17, version=8)` from the MongoDB outbox. It updates the cache, increments the completion counter, and appends an event to the read model.

Assume Java–Redis RTT is 6 ms. Some keys are absent due to TTL. Redis may fail over mid-batch. Duplicate events with the same `eventId` can arrive. Redis Cluster is enabled, and keys for one user share hash tag `{u42}`.

**Tasks:**

1. Draw the sequence of 100 sequential `GET`s vs 100 pipelined `GET`s; estimate the serial RTT wait of sequential calls.
2. Evaluate whether a single `MGET` across 100 same-slot keys should replace 100 pipelined `GET`s. How does the conclusion change if keys span multiple slots?
3. Implement Java Lettuce using `RedisAsyncCommands` creating `RedisFuture`s before awaiting, bounded by batch size and overall deadline.
4. Implement Spring Data Redis `executePipelined` to read 3 keys, ensuring the callback returns `null` and uses matching serializers.
5. If the worker pipelines `SET cache` → `INCR completedCount` → `XADD stream` and the connection drops, can you assume the entire batch failed to apply?
6. Propose an atomic Redis-scoped solution for “if eventId is unseen, update cache and increment counter”, stating same-slot conditions, marker retention, and idempotency limits.
7. If the Redis primary returned `OK` yet failover wiped the cache, from which source does the worker rebuild? Why does pipelining not create durability?
8. If the worker receives event version 7 after version 8, how do you prevent cache state regression?
9. A batch of 5,000 futures spikes Java heap and p99; how should batch size, concurrency, and queues be adjusted?
10. Design a test proving pipelines have **no** atomicity, whereas `SET EX` and proper CAS scripts enforce stronger atomicity bounds.
11. When `GET` returns nil, how do you distinguish a valid cache miss from a timeout/disconnect?
12. Which metrics confirm pipelining boosts throughput without breaking SLOs of critical APIs?

**Reference Hints:**

- 100 sequential commands at 6 ms RTT incur ~`600 ms` of network wait alone, excluding server execution. Pipelining eliminates 100 serial waits; it does not promise the batch completes in 6 ms.
- Within one hash slot, `MGET` is often simpler and cleaner; across slots, use proper cluster routing without assuming MongoDB-style cross-shard joins or transactions.
- Async Lettuce dispatches all commands **before awaiting**, keeping explicit key mappings. Spring `executePipelined` returns collected results after the callback finishes, never inside the callback return.
- For invariants on writes, use scripts/Functions or atomic single-slot commands; persist `eventId`/`version` and reconcile indeterminate outcomes. Pipelining only optimizes network waits.
- Redis is a projection rebuildable from the authoritative MongoDB/outbox source. Never use caches as sole proof of lesson completion if business freshness/durability requires stronger guarantees.
- Bound batches, monitor `p95/p99`, in-flight commands, unknown outcomes, retries, failovers, and real RTT gains.

## 20. Safe Pipelining Implementation Checklist

1. **Goal:** Are you cutting RTT across independent commands, or misusing pipelining to solve a race condition?
2. **Simpler command:** Could `MGET`, `MSET`, `HMGET`, or `SET EX` replace multiple commands?
3. **Dependencies:** Does a later command depend on an earlier command's output? If so, pure pipelining is insufficient.
4. **Atomicity:** Does business logic need a single command, `MULTI/EXEC`, `WATCH`, or Lua/Functions? Understand there is no general runtime-error rollback.
5. **Ordering:** Are replies mapped cleanly to commands/keys? Are same-connection/node scopes and Redis Cluster constraints respected?
6. **Connections:** Are Lettuce clients/connections reused properly; is manual flush strictly isolated to dedicated connections?
7. **Flushing:** Is `flushCommands()` called when auto-flush is off, before awaiting futures?
8. **Spring serializers:** Do `StringRedisTemplate`/`RedisTemplate` use matching key/value codecs and return `null` from `executePipelined` callbacks?
9. **Batch/backpressure:** Are command counts, byte sizes, futures, queues, in-flight limits, and overall batch deadlines bounded?
10. **Partial failures:** Are per-command replies/errors inspected, separating confirmed/failed/unknown instead of assuming all-or-nothing?
11. **Retries:** Do `INCR`, `XADD`, and `LPUSH` carry operation IDs/idempotency or reconciliation?
12. **Cluster:** Are hash slots, `MOVED/ASK`, multi-key commands, and cross-node ordering handled cleanly?
13. **Consistency:** Can replica/read-model reads be stale? Do you recognize pipelining adds neither replication nor fsync?
14. **System load:** Do bulkheads and fallbacks stop background batches from starving critical requests?
15. **Testing:** Have you benchmarked under realistic RTT and tested mid-batch disconnects, failing commands, failovers, and cluster multi-slot behavior?

## 21. Conclusion

**Pipelining eliminates serial network round-trip waits, yet never turns multiple Redis commands into a transaction.** To use it effectively, Java must dispatch independent commands before waiting, bound batch sizes, map replies accurately, enforce deadlines, and cap queues/futures. Lettuce's async API and Spring Data Redis `executePipelined` support this cleanly, while manual flushing demands strict connection ownership discipline.

For **data correctness**, pick single commands (such as `SET EX` or `MGET` where appropriate), `MULTI/EXEC`, `WATCH`, or Lua/Redis Functions matching your invariant boundaries. Keep atomicity distinct from durability, retries, and replica consistency. Whenever Redis caches MongoDB/Cassandra/Neo4j or authoritative events, pair it with versions/operation IDs and failure recovery. A reliable Java–Redis system is not merely “faster” with pipelining—it also knows **how many commands executed, which outcomes are unknown, and when to fail safely rather than corrupting business state**.

### Implementation References

- Redis Documentation — *Redis pipelining*: https://redis.io/docs/latest/develop/using-commands/pipelining/
- Redis Documentation — *Transactions*: https://redis.io/docs/latest/develop/using-commands/transactions/
- Redis Documentation — *Scripting with Lua*: https://redis.io/docs/latest/develop/programmability/eval-intro/
- Lettuce Reference Guide — https://redis.github.io/lettuce/
- Spring Data Redis Reference — https://docs.spring.io/spring-data/redis/reference/redis/pipelining.html
