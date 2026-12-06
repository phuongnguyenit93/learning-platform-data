# Batching Commands with Pipelining and Recognizing Atomicity Limits

> **Chapter:** Redis for Caching  
> **Module:** `DATA_CACHING`

## 1. Why does batching speed things up without turning multiple commands into one operation?

A service needs to warm up 2,000 product records into Redis ahead of a sales campaign. The naive approach runs sequentially:

```text
SET cache:product:P1 ... EX 120 → await OK reply
SET cache:product:P2 ... EX 120 → await OK reply
...
SET cache:product:P2000 ... EX 120 → await OK reply
```

If each network send–receive takes roughly 1 ms, **waiting for each round trip alone** can add roughly 2,000 ms for 2,000 operations, before counting Redis execution, serialization, payload transfer, and queuing. With **Redis pipelining**, the client sends multiple commands consecutively **without waiting for each command's reply before sending the next**, then receives all replies together. This saves most of the sequential network RTT wait across the command chain.

However, a colleague suggests:

```redis
GET cache:stock:P42
SET cache:stock:P42 9
```

and says: "Putting these two commands in a pipeline stops any thread from interleaving between them." **This conclusion is false.** A pipeline is purely an **efficient send/receive transport mechanism** and does not automatically make multiple commands atomic. Redis can process operations from other clients between pipelined commands; additionally, single-command errors, disconnects, or failovers can yield **partial execution results**.

This lesson separates three very different goals:

1. **Reducing round-trip costs:** use pipelining.
2. **Ensuring a change applies atomically:** prefer a single Redis command with suitable semantics, or use transactions/scripts when needed.
3. **Ensuring business data correctness across DB–Redis–multiple JVMs:** requires application-level consistency, versioning, invalidation, and fallback protocols; pipelining **does not solve this**.

In the **DATA_CACHING** module, the goal is reducing latency and source load while controlling correctness, freshness, and capacity. Cache keys, TTLs, eviction, invalidation, stampede prevention, distributed caches, and **Caffeine, Redis, Spring Cache** integration must all be designed within those limits.

### Learning Objectives

After this lesson, you can:

- Explain Redis pipelining at the request, response, and round-trip levels.
- Estimate batch-size gains while recognizing latency, memory, and backpressure impacts.
- Distinguish **pipelining**, **atomic single commands**, **`MULTI/EXEC`**, **`WATCH`**, **Lua scripts**, and bulk commands like `MGET`/`MSET`.
- Identify races in `GET → SET`, `SET → EXPIRE`, and lock-deletion sequences.
- Implement pipelining with Spring Data Redis or async clients using actual APIs.
- Analyze Redis Cluster, hash slots, cross-slot behavior, and ordering when splitting pipelines across nodes.
- Handle partial results, uncertain timeouts, retries, and idempotency.
- Measure p95/p99, origin QPS, memory, Redis CPU/network, and correctness while optimizing caches.

## 2. What is pipelining really?

Redis uses a request–response protocol. In sequential synchronous calls, a client typically does:

```text
Client                         Redis
  | -- SET A ... -------------> |
  | <------------------ OK ---- |
  | -- SET B ... -------------> |
  | <------------------ OK ---- |
  | -- GET C -----------------> |
  | <---------------- value --- |
```

With a pipeline:

```text
Client                         Redis
  | -- SET A ... -------------> |
  | -- SET B ... -------------> |
  | -- GET C -----------------> |
  | <------------------ OK ---- |
  | <------------------ OK ---- |
  | <---------------- value --- |
```

The client can send multiple commands before previous replies arrive; Redis executes them and returns **one result per command** in corresponding order on the same connection. The three commands do not merge into one single Redis command.

### 2.1. What a pipeline **does** and **does not** provide

| Property | When pipelining |
| --- | --- |
| Reduces client network RTT wait turns | **Yes**, when multiple commands are sent without awaiting each reply |
| Still executes every Redis command individually | **Yes** |
| Still produces a result / error per command | **Yes**, client must inspect |
| Preserves send/receive order on **one connection** | Yes, per protocol semantics; does not imply cluster-wide order |
| Combines all commands into one atomic operation | **No** |
| Prevents other clients' commands from interleaving | **Not guaranteed** |
| Auto-rolls back the whole batch if one command errors | **No** |
| Guarantees all commands succeeded on connection timeout | **No** |
| Auto-balances cross-slot commands in Redis Cluster | Depends on **cluster-aware client** and topology |
| Drops per-command CPU cost to 0 | **No** |

Specifically, "Redis processes commands sequentially on a connection" **does not mean** "commands on that connection cannot be interleaved with commands from other connections." Local ordering creates no transactional isolation boundary.

### 2.2. Pipelining differs from running many concurrent connections

A pipeline operates over **one connection**, reducing idle gaps between commands. Firing 1,000 concurrent requests across 1,000 connections is a different model that can cause:

- Increased socket setup, TLS handshakes, and file descriptor usage.
- Higher memory for input/output buffers and connection pool pressure.
- Higher contention on both client and Redis.
- Hitting Redis CPU, bandwidth, or network queue limits.

**Never equate "high in-flight commands" with "optimal pipeline".** Cap pending replies, connection counts, and batch sizes.

## 3. Estimating RTT gains with a simple model

Let:

- `N`: total Redis commands to run.
- `R`: average round-trip time to Redis.
- `c`: average server-side command processing cost, including relevant encode/transfer in the simple model.
- `B`: commands per pipeline batch.

For **sequential synchronous calls**:

```text
T_sequential ≈ N × R + N × c
```

For **batched pipelining**, assuming fast enough transmission, no request/response congestion, and awaiting each batch's replies before sending the next:

```text
T_pipeline ≈ ceil(N / B) × R + N × c + overhead_batch
```

This is purely an **idealized model**, not a guaranteed Redis latency bound. Depending on payload size, TCP buffers, TLS, CPU, cluster routing, deserialization, slow commands, event loops, and server load, costs do not necessarily add linearly as written.

### 3.1. Example: 2,000 commands and 1 ms RTT

Assume `N=2,000`, `R=1 ms`, temporarily ignoring server command time just to **compare RTT wait**:

| Batch size `B` | Batches | Approximate RTT wait | Observation |
| --- | ---: | ---: | --- |
| 1 | 2,000 | 2,000 ms | Waits for reply on every command |
| 10 | 200 | 200 ms | Major improvement, small batches |
| 50 | 40 | 40 ms | Often enough to cut most RTT |
| 200 | 10 | 10 ms | Fewer batches; more in-flight replies |
| 2,000 | 1 | 1 ms | Does not mean this batch runs fastest in practice |

Never conclude "2,000 commands finish in 1 ms": Redis still must **execute 2,000 commands**, transfer data, allocate replies, and may hit network/server CPU limits. When `B` grows large, RTT no longer dominates; memory, queuing, and serialization costs rise.

### 3.2. Why can an oversized pipeline be slower?

- The client holds many command buffers, futures, and reply objects in RAM.
- Redis must retain **output buffers** for unread replies; slow-reading clients create memory pressure.
- A tens-of-MB batch can hog the wire, spiking p99 for other requests.
- The server must process commands even if the client cannot consume replies fast enough.
- On mid-batch timeouts, determining which commands already ran becomes harder.
- Redis Cluster may split a batch across nodes, complicating ordering and result handling.

Measure both **command count and total bytes per batch**; there is no universal "standard 1,000" batch size for every workload.

## 4. Non-atomic pipeline: faulty stock-decrement example

Suppose `cache:stock:P42 = 10` and two requests each try to decrement by one. Each runs two commands:

```redis
GET cache:stock:P42
SET cache:stock:P42 9
```

Suppose clients A and B both read 10 before updating:

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: GET stock → 10
    B->>R: GET stock → 10
    A->>R: SET stock 9
    B->>R: SET stock 9
    Note over R: Final result 9 instead of 8
```

Putting `GET` and `SET` into a pipeline **does not fix the race**; moreover, a client usually learns `GET`'s result only after receiving its reply, so computing the write from `GET` still forces another communication phase.

**If the operation is purely an unconditional counter increment/decrement**, Redis provides single commands:

```redis
DECR cache:stock:P42
INCR cache:views:P42
INCRBY cache:views:P42 10
```

Each `DECR`/`INCR`/`INCRBY` applies **atomically at the single-command level on the node owning the key**, avoiding lost updates from manual `GET → SET`.

**Business warning:** simple inventory counters in Redis do not guarantee order correctness in the database, do not prevent negative numbers, and do not guarantee durability across failovers. Never rely on `DECR` being atomic to replace source transactions when validating payments/inventory.

### 4.1. Another example: delete then write

```redis
DEL cache:product:P42
SET cache:product:P42 "{\"version\":8}"
```

In a pipeline, `DEL` and `SET` **do not create an unobservable atomic swap**; another client can read a missing-key state between them. To replace a value, a single `SET` matching TTL/version policy usually suffices. When version checks and conditional changes are needed, use a checking script/transaction.

**Rule:** whenever a batch requires "no client sees an intermediate state", that is an **atomicity problem**, no longer purely latency optimization.

## 5. A single command is often safer than two pipelined commands

### 5.1. Setting value and TTL: avoid `SET` then `EXPIRE`

Easy way to create keys without TTL:

```redis
SET cache:product:P42 "v8"
EXPIRE cache:product:P42 120
```

If the connection drops or client crashes **after SET yet before EXPIRE**, the key can live **without an expiration**, consuming memory and serving stale data too long. Pipelining **does not** guarantee both run together.

To write a value with TTL in the same operation:

```redis
SET cache:product:P42 "v8" EX 120
```

This is **one Redis command**: setting value and expiration happen atomically within the command. In supporting APIs, `SETEX` can also set value and TTL, though `SET ... EX` surfaces related options more clearly.

**Note:** a `SET` without expiry options typically clears any prior TTL; when preserving TTL is desired, use policy and appropriate options like `KEEPTTL`. Never assume overwrites retain TTL automatically.

### 5.2. Leases/locks: do not use `SETNX` then `EXPIRE`

Risky pattern:

```redis
SETNX lock:product:P42 "owner-A"
EXPIRE lock:product:P42 10
```

The client can crash after `SETNX` and before `EXPIRE`, leaving an immortal lock. Also, never call `EXPIRE` if `SETNX` failed to win the lock, as that can extend someone else's lock.

A better single command for **lock acquisition**:

```redis
SET lock:product:P42 "owner-A-unique-token" NX PX 10000
```

`NX` allows writing only if absent; `PX` sets millisecond expiration. Use a **distinct token per acquisition attempt**, not just a service name.

However, **`SET NX PX` does not create a "universally safe distributed lock"**. Leases can expire while an old worker is still running; that old worker can write late to DB/cache. If the target resource must reject late writes, add versioning/fencing or appropriate atomic checks.

### 5.3. Releasing locks: avoid `GET` then `DEL`

```text
Client A GET lock → receives owner-A
Lease expires, client B acquires lock owner-B
Client A DEL lock → accidentally deletes B's lock
```

Moving `GET + DEL` into a pipeline does not cure this race. Combine token check and deletion **inside one atomic operation** (such as a Lua script/Redis Function or equivalent environment-supported command), noting that atomic release still **does not solve late writes after lease expiry**.

## 6. Distinguishing pipelines, bulk commands, transactions, and Lua

| Technique | Primary Purpose | Atomic across multiple steps? | Example |
| --- | --- | --- | --- |
| **Pipelining** | Reduce RTT across many commands | **No** | Sending 100 consecutive `SET EX`s |
| **Single command** | One Redis op, atomic on node | **Yes within command semantics** | `INCR`, `SET ... NX EX`, `MSET` |
| **`MGET`/`MSET`** | Handle multiple keys in **one command** | Command-level atomicity on a matching node/slot | `MGET k1 k2` |
| **`MULTI/EXEC`** | Queued group executes consecutively without interleaving during EXEC | **Isolated execution**, **no SQL-style rollback** | `MULTI; SET a 1; INCR b; EXEC` |
| **`WATCH` + `MULTI/EXEC`** | Optimistic concurrency control on watched keys | Detects changes to abort conflicting transactions | Watch version then update |
| **Lua `EVAL` / Redis Functions** | Server-side read–check–write logic in one execution | **Atomic to observers** on that Redis server; errors do not auto-rollback prior writes | Versioned compare-and-set |
| **DB transaction** | Business consistency in DB | Per DB guarantees; excludes Redis automatically | Commit order + outbox |

**The word "atomic" does not span the same scope at every layer.** A Redis script ensures steps aren't interleaved on that Redis server, yet does not create a **joint transaction with PostgreSQL**, turn async replicas synchronous, or make multi-shard ops a cross-cluster transaction.

### 6.1. Can `MGET` replace every `GET` pipeline?

On one Redis server, `MGET k1 k2 k3` reads multiple keys in **one command**:

```redis
MGET cache:product:P42 cache:product:P43 cache:product:P44
```

It can save command overhead compared to pipelined `GET`s and executes as a single server command. However:

- Mixed key types/schemas ⇒ each item must be decoded/checked individually.
- With **Redis Cluster**, keys across different hash slots trigger `CROSSSLOT` if executed directly as one multi-key command. Some libraries split by node/slot at the client; **never assume any arbitrary `MGET` runs cross-slot as one atomic command**.
- One Redis `MGET` does not prove keys came from the same DB transaction snapshot.
- Large payloads produce huge replies; budget bytes and memory rather than counting commands alone.

In Redis Cluster, consider slot grouping, targeted hash tags only when multi-key same-slot atomicity is genuinely needed, and weigh hot-slot risks.

## 7. `MULTI/EXEC`: consecutive group execution, not DB rollback

When a group of Redis commands must execute **without commands from other connections interleaving inside EXEC**, use a Redis transaction. The example below assumes **a single standalone Redis server**; in Redis Cluster, keys in the transaction must share the **same hash slot**:

```redis
MULTI
SET cache:product:P42 "v8" EX 120
INCR metrics:product-updates
EXEC
```

Redis queues commands between `MULTI` and `EXEC`, executing the group upon receiving `EXEC`. Other clients see no interleaving **mid-EXEC** on that Redis server.

Distinguish clearly:

- Redis transactions **are not like SQL transactions with general rollback**. Syntax/queueing errors can abort the transaction before EXEC; **runtime execution errors** on one command do not roll back previously executed commands.
- `EXEC` returns per-command replies; **inspect every inner reply for errors**, rather than assuming "no connection timeout = all succeeded".
- `MULTI/EXEC` provides no `SELECT ... FOR UPDATE` and does not manage consistency with business databases.
- `MULTI/EXEC` does not enable cross-slot transactions in Redis Cluster; keys must obey same-slot rules and client/provider limits.
- If the client disconnects before receiving EXEC's reply, it may **not know whether the server executed the transaction**; retries need idempotency.

### 7.1. Visual comparison with pipelining

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    Note over A,R: Normal pipeline has no shared atomic zone
    A->>R: SET k1 v1
    B->>R: GET k2
    A->>R: SET k2 v2
    Note over R: Client B can observe intermediate state
```

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: MULTI
    A->>R: SET k1 v1 (queued)
    A->>R: SET k2 v2 (queued)
    A->>R: EXEC
    Note over R: A's two commands run consecutively during EXEC
    B->>R: GET k2 (runs strictly before or after EXEC group)
```

**Pipelining and transactions can be combined**: clients can pipeline queueing commands inside a transaction to save RTT, yet `MULTI/EXEC` is what provides transaction semantics, not the pipelined delivery.

### 7.2. Why still prefer a single command when sufficient?

To simply write a value with TTL, `SET k v EX 120` is shorter and cleaner semantically than `MULTI; SET k v; EXPIRE k 120; EXEC`. Every extra mechanism adds failure, reply-parsing, and cluster-routing complexity.

## 8. `WATCH`: conditional read-then-update while data stays unchanged

For **read–modify–write** cases depending on prior values where no single built-in command fits, Redis offers optimistic concurrency via `WATCH`.

Example conditional counter **capped at 100** on a single Redis server:

```text
WATCH counter
old = GET counter
if old < 100:
    MULTI
    SET counter (old + 1)
    EXEC
else:
    UNWATCH
```

This is **client-flow pseudocode**, not a literal snippet to paste into Redis CLI (since `old + 1` is computed client-side).

If `counter` mutates between `WATCH` and `EXEC`, `EXEC` returns a result indicating the transaction **aborted due to conflict**; the client must handle/retry within bounds.

### 8.1. Important considerations

- `WATCH` is bound to a **connection**; never let a connection pool dispatch `WATCH` and `EXEC` on two different connections.
- Never hold a watched connection open while awaiting slow network I/O or lengthy business logic.
- Never retry infinitely under high contention; enforce deadlines/backoff.
- On Redis Cluster, keys in the transaction must share one slot; never assume cross-cluster WATCH.
- A successful Redis transaction does not guarantee the cache value holds the **latest `sourceVersion`** if an external DB changes concurrently.

**Pipelining `WATCH + GET` does not automatically solve** logic needing `GET`'s value before computing the write. Phase properly: send watch/read, await reply, then submit transaction — or move the logic server-side.

## 9. Lua `EVAL`: atomic check-and-set in one script

When Redis commands require **read–check–write** under a condition, a Lua script executes in one server call. Example hash cache value rejecting older versions:

```lua
-- KEYS[1] = cache key (a Redis Hash)
-- ARGV[1] = incoming version (monotonically increasing integer)
-- ARGV[2] = serialized payload
-- ARGV[3] = TTL seconds (positive integer)

local existing = redis.call('HGET', KEYS[1], 'version')
local incoming = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])

if not incoming or not ttl or ttl <= 0 then
    return redis.error_reply('invalid version/ttl')
end
if existing and tonumber(existing) >= incoming then
    return 0 -- older or duplicate version rejected
end

redis.call('HSET', KEYS[1],
    'version', ARGV[1],
    'payload', ARGV[2])
redis.call('EXPIRE', KEYS[1], ttl)
return 1
```

Invocation (illustrative; use `EVALSHA`/Redis Functions in deployment):

```text
EVAL <script-text> 1 cache:{tenantA:P42}:record 8 <payload> 120
```

This script touches **one key**, avoiding multi-key cross-slot risk in the example. The version check, `HSET`, and `EXPIRE` run consecutively inside the same script with no interleaving Redis commands.

**Conditions to review carefully:**

- Ensure incoming versions are **truly monotonic and comparable** (never reused after delete/recreate). If the key expires and loses its high-water version, an old value could be re-accepted.
- To prevent post-DELETE resurrection, maintain a properly aged tombstone/high-water mark or check the source; **a single-key script alone does not solve this**.
- The script assumes the Redis key is a Hash. If it is currently a String and `HGET` raises `WRONGTYPE`, the script fails. Standardize schemas/migrations.
- Redis scripts block other commands on that server while running; slow/blocking scripts hurt node-wide p99. Avoid big loops, network calls, or heavy computation in Lua.
- Redis scripts **do not roll back everything if a write already ran before a later runtime error**. Validate types/arguments before writing and plan recovery.
- Atomicity applies within one Redis server/shard, not as a cross-system DB transaction.

### 9.1. Does pipelining multiple scripts create one giant transaction?

No. If a client pipelines 100 `EVAL` calls, **each script is individually atomic**, yet **the group of 100 scripts is not a single transaction**. Other clients can observe states between scripts.

When multi-key atomicity is required, group keys into one slot and keep scripts/transactions **small**. If keys span shards, revisit data boundaries or use application-level protocols; you cannot make cross-shard pipelines atomic simply by "wrapping in Lua" without changing the design.

## 10. Spring Data Redis: using `executePipelined` properly

Spring Data Redis supports pipelining via `RedisTemplate`/`StringRedisTemplate`. Minimal Java example for string data:

```java
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductCacheWarmer {
    private final StringRedisTemplate redis;

    public ProductCacheWarmer(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public List<Object> warmBatch(Map<String, String> values) {
        return redis.executePipelined((RedisCallback<Object>) connection -> {
            for (var entry : values.entrySet()) {
                byte[] key = ("cache:product:" + entry.getKey())
                    .getBytes(StandardCharsets.UTF_8);
                byte[] value = entry.getValue()
                    .getBytes(StandardCharsets.UTF_8);

                // One command sets both value + TTL.
                connection.stringCommands().setEx(key, 120L, value);
            }
            return null; // Pipeline callback must return null.
        });
    }
}
```

Here, `values` holds normalized/serialized snapshots; every value already carries proper tenant/version scopes before calling. `120L` is an illustrative TTL. Each `setEx` is **one atomic-TTL command**, yet the `setEx` calls are **not atomic with one another**.

### 10.1. Three checks when using Spring Data Redis

1. **Callback:** `executePipelined` collects replies after the callback finishes; callback code cannot branch on immediate return values of individual Redis commands. The callback must return `null` per API contract.
2. **Results:** the method returns `List<Object>` containing replies converted per template/provider serialization/result handling. These usually correspond 1-to-1 with commands, yet error handling and integration tests are mandatory; never assume "no exception thrown = every item wrote cleanly" across retries/timeouts.
3. **Serialization:** this example uses `StringRedisTemplate`, encoding UTF-8 keys/values. When using `RedisTemplate<K,V>` with JSON/JDK serializers, use consistent serializers across reads and writes; never mix byte formats that break `@Cacheable` or sibling services.

With a `Map` lacking guaranteed iteration order, command send order reflects iteration order at call time. To correlate replies to individual items, convert inputs into a **deterministically ordered list** or indexed mapping; never pair the 3rd reply to an arbitrary ID.

### 10.2. Why not call `@Cacheable` in a loop expecting automatic pipelining?

Spring Cache's `@Cacheable` describes fetching/storing one method result per `CacheManager`, **not automatically turning separate method calls into a Redis pipeline**. Calling:

```java
for (String id : ids) {
    productService.getProduct(id); // @Cacheable
}
```

can execute separate cache lookups per proxy/provider. To cut RTT for **a bulk operation with known keys**, design an explicit bulk adapter API using `MGET`/pipelining; remember bulk lookups, negative caching, and partial failures need dedicated testing.

### 10.3. `SessionCallback`, transactions, and pipelines are distinct concepts

Spring Data Redis offers `SessionCallback` to run multiple operations on one contextual session/connection. However, **merely using `SessionCallback` does not make commands transactional**, and **merely using `executePipelined` does not make them an atomic group**. When `MULTI/EXEC`/`WATCH` are required, use the provider's explicit transaction/optimistic-locking API and test same-slot rules on Redis Cluster rather than guessing semantics from callback types.

## 11. Async client/Lettuce: pipelining and auto-flush limits

In Java, Lettuce provides an async API to issue multiple commands and handle futures. Pipelining can use sequential async dispatches; in certain cases flushing can be batched explicitly:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

try (StatefulRedisConnection<String, String> connection =
         redisClient.connect()) {
    RedisAsyncCommands<String, String> async = connection.async();
    List<RedisFuture<String>> futures = new ArrayList<>();

    connection.setAutoFlushCommands(false);
    try {
        for (int i = 0; i < 50; i++) {
            futures.add(async.setex("cache:product:P" + i, 120,
                                    "payload-" + i));
        }
        connection.flushCommands();
        for (RedisFuture<String> future : futures) {
            String result = future.get(2, TimeUnit.SECONDS);
            if (!"OK".equals(result)) {
                throw new IllegalStateException("Unexpected Redis reply");
            }
        }
    } finally {
        connection.setAutoFlushCommands(true);
    }
}
```

This example is **strictly for a batch-owned connection**, never a recommendation to disable auto-flush on a shared connection serving concurrent requests.

### 11.1. Pitfalls of disabling auto-flush

- `setAutoFlushCommands(false)` buffers commands on that connection until flush; on a shared connection, other requests can stall.
- **Never await a future before `flushCommands()`**: code can deadlock/timeout itself because commands haven't even been sent.
- Always restore auto-flush in `finally` on valid connections; on timeouts, handle remaining futures and connection state.
- Cap command counts, buffered bytes, and total batch duration.
- On timeout, a future cannot prove whether Redis applied the command. Retries must consider idempotency.
- In Redis Cluster, use cluster-aware clients/connections and verify auto-flush/batching support per version; this snippet targets a **single Redis server connection**.

In many apps, the async API with default auto-flush already delivers most pipelining gains. **Never disable auto-flush purely from theoretical benchmarks**; measure actual gains on your deployed client/connection pool.

## 12. Redis Cluster: no global ordering across shards

Redis Cluster partitions keys across **16,384 hash slots**. A cluster-aware client routes commands to each slot's owning primary. Thus a list of 100 `SET`s may be **split into smaller pipelines** targeting multiple nodes.

```mermaid
flowchart TD
    A[Batch 100 cache commands] --> B[Cluster-aware router]
    B --> C[Primary A: slot group A]
    B --> D[Primary B: slot group B]
    B --> E[Primary C: slot group C]
    C --> F[Replies A]
    D --> G[Replies B]
    E --> H[Replies C]
    F --> I[Client aggregates results per request]
    G --> I
    H --> I
```

**Distinguish clearly:**

- On **one connection**, replies match command send order per protocol.
- Across **multiple shards**, there is no "cluster-wide total order" just because the client held an ordered input list; each node executes independently.
- A multi-key command/transaction/script may require keys in the **same hash slot**; otherwise Redis raises `CROSSSLOT`.
- When topology changes, clients can receive `MOVED`/`ASK` and must redirect/retry per contract.
- Some clients/libraries offer auto-routed pipelining/bulk APIs; **do not assume every version or provider handles cross-slot identically**.

### 12.1. Hash tags in the right place

Keys with the same valid hash tag inside `{...}` map to the same slot:

```redis
CLUSTER KEYSLOT cart:{tenantA:cart42}:items
CLUSTER KEYSLOT cart:{tenantA:cart42}:total
```

If multiple keys for one cart genuinely need updating inside a single script/transaction, co-location helps. Yet **never use one global hash tag for all keys** (e.g., `{all-products}`), which dumps the whole workload onto one slot, creating a hot shard and defeating sharding.

### 12.2. Slot migration and result handling in pipelines

During resharding, some commands in a batch may run on the old owner, some get redirected, and some succeed on the new owner. Never treat a single timeout as "the entire batch definitely never ran."

The application must track:

- Which keys/commands received definite replies.
- Which commands hit `MOVED`, `ASK`, `CROSSSLOT`, or connection errors.
- Which commands have **UNKNOWN** outcomes due to timeouts/dropped replies.
- Which operations are safe to retry.

During cache warm-up, missed keys can recover via idempotent retries. When updating counters or inventory decisions, uncontrolled retries can corrupt data.

### 12.3. Replication and consistency

Redis replication is normally asynchronous; write ACKs from a primary do not guarantee replicas received values if failover occurs. Pipelining does not change this. Reading from a lagging replica can return keys at different `sourceVersion`s.

For strict freshness data, enforce authoritative source reads, version checks, and appropriate fail-open/fail-closed policies. **A successful pipeline does not equal "reading consistent with the latest database state."**

## 13. Timeouts in pipelines: the "unknown whether executed" problem

Suppose a client sends:

```redis
SET cache:product:P1 "v8" EX 120
INCR metrics:cache-loads
SET cache:product:P2 "v8" EX 120
```

The connection drops after Redis executed the first two commands yet before the client received all replies:

```text
Command 1: SET P1 → may have run
Command 2: INCR   → may have run
Command 3: SET P2 → unknown whether it ran
Client: lacks enough replies to tell for sure
```

**Retrying the entire batch** can:

- Rewrite `P1` — usually acceptable if value/version stayed unchanged and TTL reset fits policy.
- **INCR metrics again** — double-counts because it is non-idempotent.
- Rewrite `P2` — may or may not be needed.

### 13.1. Distinguishing idempotent vs. non-idempotent

| Operation | Safe to retry? | Condition |
| --- | --- | --- |
| `SET key sameValue EX ttl` | Usually safe on content if same version | TTL reset can shift freshness semantics; verify |
| `DEL key` | Repeating usually doesn't "delete further" | Concurrent writer may recreate key between DELs; check version |
| `INCR counter` | **Non-idempotent** | Retry can increment twice |
| `LPUSH event` | Usually **non-idempotent** | Retry can create duplicates |
| Version-comparing script | Can be idempotent by version | Must strictly reject duplicates and older versions |
| `SET NX PX lock` | Must check ownership/lease | Retry may get a different result since key already exists |

To handle uncertainty:

1. Attach a unique **operation ID** per business action if an operation needs an exactly-once-like effect.
2. Perform **duplicate check + mutation atomically on the same Redis shard** via appropriate script/transaction when needed.
3. Define retention for processed markers and post-failover behavior.
4. Retry only when operations are known safe to repeat or can **reconcile** against the source.
5. Track `unknown_outcome`, `retry_count`, `duplicate_detected` metrics instead of labeling all timeouts as "did not run".

**An operation ID alone does not create exactly-once.** You need durable/shared state tracking executed atomically alongside the mutation, plus TTL/recovery planning.

## 14. Batch sizing, backpressure, and memory

Pipelining saves RTT waits, yet queued commands and replies still consume resources.

### 14.1. Pick `B` by workload, not a "pretty number"

Suppose warming up 100,000 products:

- Average value 2 KiB, before key/command overhead and replies.
- A batch of 100 keys carries ~200 KiB payload.
- A batch of 5,000 keys carries ~10 MiB payload.

Large batches impact:

- **Client heap:** input values, encoded buffers, futures, and replies.
- **Redis:** command parsing/execution, output buffers for slow clients.
- **Network:** I/O bursts, TLS CPU, packetization.
- **Fairness:** interactive user requests wait behind bulk work.
- **Recoverability:** large batches make pinpointing failed keys harder.

Never assume a 10 MiB payload costs only 10 MiB RAM; account for object metadata, serializers, networking, keys, and replies.

### 14.2. Practical bounding mechanisms

```text
Producer (warm-up / bulk job)
     ↓ bounded queue
Batch builder (caps both command count and encoded bytes)
     ↓
Controlled connection(s), properly sharded
     ↓
Send pipeline → gather replies / classify partial errors
     ↓
Idempotent retry or reconcile within budget
```

Parameters to tune by measurement:

- `maxCommandsPerBatch`.
- `maxBytesPerBatch`.
- `maxInFlightBatches`, `maxPendingFutures`.
- Total and per-command timeouts when supported by client/provider.
- Connection pool limits and warm-up rate so bulk jobs never starve user traffic.
- Retry/backoff caps and shutdown cancellation.

### 14.3. When to stop increasing batch size?

Step `B` up gradually and measure:

1. Throughput in commands/s or keys/s.
2. End-to-end batch elapsed time.
3. Redis p95/p99 latency and normal user API p99.
4. Redis CPU, bandwidth, input/output buffers, and memory.
5. Client GC, pending futures, queue wait, and timeouts.
6. Source QPS if pipelining pairs with loads/refreshes.

When throughput plateaus while p99, memory, or timeouts climb, **you have passed the beneficial batch zone**. The goal is not maximum batch size, but **throughput within SLO budgets**.

## 15. Cache-aside and preloading: two very different pipeline uses

### 15.1. Warming up independent keys

A worker reads version-verified products from DB, then pipelines independent `SET ... EX` commands. On mid-batch errors, individual keys can be retried **with idempotency/version guards**, tolerating some un-warmed entries since the live service still has a miss-read path.

Good fit characteristics:

- Independent commands requiring no batch-wide all-or-nothing guarantee.
- Value/TTL written via **one atomic command per key**.
- Manifest/cohort tracking which keys succeeded or failed.
- Rate-limited warm-up avoiding DB/Redis p99 spikes.

### 15.2. Multi-key invalidation after one DB commit

Suppose a product update affects:

```text
cache:product:P42
cache:price:P42
cache:recommendation:tenantA:P42
```

Pipelining three `DEL` commands saves RTT, yet **does not guarantee all three vanish atomically**. Between commands, users can observe a mix of new and old cached values; client timeouts can leave one key behind.

Depending on the contract:

- If eventual consistency is acceptable, pipeline **with controlled retries, idempotent handling, and TTL fallback**.
- If an aggregate needs a single consistent snapshot, consider **storing the aggregate under one cache key** or versioned keys/pointers committed atomically on one shard.
- If multiple keys on the same slot need atomic updates, use `MULTI/EXEC`/Lua appropriately.
- If keys span Redis shards and DB is authoritative, use an **application protocol**: outbox, versions, authoritative checks — never promise cross-shard atomicity.

**Never disguise a pipeline as a "distributed transaction".**

## 16. Do Caffeine L1, Redis L2, and Spring Cache automatically benefit from pipelines?

### 16.1. Caffeine is a local cache

Caffeine `Cache.get` or `LoadingCache.get` runs inside the JVM and **sends zero Redis commands**. When requests hit Caffeine L1, Redis pipelining has no direct effect on that path.

In an L1 → L2 model:

```mermaid
flowchart TD
    A[Request] --> B{Caffeine L1 hit?}
    B -- Yes --> C[Return result]
    B -- No --> D{Redis L2 hit?}
    D -- Yes --> E[Populate L1 if valid]
    D -- No --> F[DB load with single-flight/bulkhead]
    F --> G[Populate Redis, L1 per version/TTL]
    E --> C
    G --> C
```

Pipelining helps when **multiple Redis operations are known upfront and sendable together**, such as bulk preloading or reading a known set of distinct keys. If one request reads one key, there is nothing extra to pipeline.

### 16.2. Pipelining does not invalidate L1 automatically

If DB commits v8 and Redis L2 receives pipelined `DEL`s, JVM B can still hold v7 in Caffeine L1. Nothing in pipelining broadcasts invalidations across JVMs.

You still need:

- L1 TTL/freshness limits.
- Invalidation events/durable outbox if required.
- `sourceVersion`/generation to stop old loaders publishing stale data.
- Bypass or authoritative reads when strong consistency is required.

### 16.3. Spring Cache is an abstraction

`@Cacheable` invokes `CacheManager` for single-method caching, not automatically replacing pipelined/bulk operations. When optimizing multiple keys in one business flow, an explicit **cache adapter** using Spring Data Redis `executePipelined`/bulk APIs is the clear choice.

Another note: proxy-based Spring Cache skips interception on self-invocation. Do not mistake repeated repository calls for a broken Redis pipeline if `@Cacheable` never ran.

## 17. Measuring performance and correctness

### 17.1. Dashboards need more than Redis ops/s

| Group | Metrics | Purpose |
| --- | --- | --- |
| Pipeline | Batch count, commands/batch, bytes/batch, queue wait | Track batching behavior |
| Pipeline | Batch duration p50/p95/p99 | Measure end-to-end batch latency |
| Pipeline | Pending replies/futures, in-flight batches | Detect backlogs and memory pressure |
| Redis | Commands/s, CPU, network, memory/output buffers | Identify server bottlenecks |
| Redis Cluster | MOVED/ASK/CROSSSLOT, slot changes | Spot topology/routing issues |
| Cache | L1/L2 hit/miss, TTL expiry, eviction | Check working set and freshness |
| Loader | Source calls, retry counts, duplicate loads | Verify source load reduction |
| Correctness | Partial batch failures, unknown outcomes, stale version rejects | Avoid ignoring write errors or stale data |
| API | p95/p99 latency, error rate | Check if pipelines slow user traffic |
| Memory | Client heap/GC, Redis `used_memory`/RSS, buffers | Measure hidden costs of big batches |

### 17.2. Do not confuse pipeline benchmarks with cache effectiveness

A pipeline of 10,000 `SET`s may achieve high throughput yet:

- Store keys nobody reads, wasting RAM.
- Use TTLs too short so entries expire before traffic arrives.
- Store stale values or tenant-less keys serving wrong data.
- Saturate Redis CPU, raising user request p99.
- Warm L2 while JVM L1 caches stay cold or stale.

Also measure **warm-up utilization**, avoided origin QPS, valid hit rates, stale response rates, and **end-to-end p99**, not commands/s alone.

### 17.3. Windowed metrics

Because Redis `INFO stats` exposes cumulative `keyspace_hits`/`keyspace_misses`, compute **deltas over a window** and separate roles/shards. Redis server counters do not distinguish pipelined commands from single commands or isolate one API's keyspace.

In application code, instrument `pipeline_commands_total{result}`, `pipeline_batches_total`, `pipeline_unknown_outcomes_total` with bounded-cardinality tags. Never use raw cache keys, user IDs, or operation IDs as Prometheus labels.

## 18. Hands-on: Controlled Benchmarking and Atomicity Checks

### 18.1. Safe environment

Use a test/dev Redis where keys in a **dedicated namespace** can be reset, never touching real data:

```text
cache:lesson:pipeline:P01
cache:lesson:pipeline:P02
cache:lesson:pipeline:P03
...
```

Prepare a Java/Spring Data Redis app or pipeline-capable Redis client; test 1 KiB and 8 KiB payloads to observe byte impact. Ensure a test DB or fake source counts origin calls, and run canary traffic measuring p99 while batches execute.

### 18.2. Four experimental groups

| Group | How to Run | What to Observe |
| --- | --- | --- |
| A — Sequential | 1,000 `SET EX`, await each reply | Total elapsed, RTT, CPU |
| B — Pipeline 20 | 50 batches × 20 commands | Throughput and pending replies |
| C — Pipeline 100 | 10 batches × 100 commands | Throughput and competing request p99 |
| D — Pipeline 500 | 2 batches × 500 commands | Diminishing returns or rising memory/timeouts? |

Repeat under equivalent network/CPU conditions; warm up JVM/JIT for Java benchmarks. Never pick a batch size from one lucky run or mix runs from different network RTTs.

### 18.3. Experiments exposing broken atomicity

**Test 1 — Non-atomic `SET` then `EXPIRE`:**

1. Send `SET key value` via pipeline/client.
2. Intentionally halt/drop connection **before sending `EXPIRE`**.
3. Check `TTL key` in test Redis: the key can exist with `TTL=-1` without expiration.
4. Replace with `SET key value EX 120`; verify value+TTL happen in one command.

**Test 2 — `GET + SET` race:**

1. Two clients read `stock=10`.
2. Coordinate with latches/barriers so both receive 10 before SET.
3. Both SET 9; final result can be 9 instead of 8.
4. Switch to `DECR` for simple counting, or an appropriate script/transaction when conditions apply.

**Test 3 — Transaction does not roll back runtime errors:**

1. Set `cache:lesson:pipeline:wrongtype` as a String.
2. Run `MULTI`; queue an `HSET` on that key and `SET other v1`; `EXEC`.
3. Observe `HSET` errors with `WRONGTYPE` while `SET` still executes.
4. Inspect **every reply** of `EXEC`; never infer success merely because the transaction was sent.

**Test 4 — Timeouts/partial results:**

1. Run a pipeline in test and drop/block the connection midway cleanly.
2. Count definite replies, errors, and unknown-status commands.
3. Retry an idempotent command; observe `INCR` can double-count without deduplication.
4. Never report the entire batch as purely failed or purely succeeded when outcomes are indeterminate.

**Test 5 — Cluster cross-slot:**

1. Create two keys on different slots in test Redis Cluster.
2. Attempt a multi-key command requiring same slot; record the error or client behavior.
3. Pipeline independent `SET EX`s through a cluster-aware client.
4. Observe `MOVED/ASK` during topology shifts; verify retries/idempotency.

### 18.4. Acceptance criteria

- Pipelining delivers measurable **RTT-wait/throughput gains** on the target workload.
- Throughput gains do not breach API p99, memory, or timeout limits.
- Batches bound command count, bytes, and in-flight count.
- Every per-command reply/error is classified rather than swallowing single-item failures.
- Retries have idempotency or reconciliation mechanisms.
- Pipelining is never confused with `MULTI/EXEC` or Lua regarding atomicity.
- Cache create/refresh TTLs apply in one command where required, preventing immortal keys from split `SET` + `EXPIRE`.
- Redis Cluster routing and cross-slot behavior are tested with the real client.
- Cache keys, versioning, invalidation, and data authorization remain intact.
- Data sources do not suffer stampedes during concurrent warm-up/failover.

## 19. Common misconceptions

**Misconception 1: "Pipelining 100 commands means the server receives one big command."** Redis still executes each command and returns its corresponding result.

**Misconception 2: "Ordering on a connection means nothing can interleave."** Pipelines create no multi-command isolation; other clients can observe intermediate state.

**Misconception 3: "Putting `GET + SET` in a pipeline prevents lost updates."** You need atomic commands like `INCR/DECR` or server-side check-and-write via transactions/scripts.

**Misconception 4: "`SET` and `EXPIRE` in one pipeline cannot split."** Failure between the two commands can leave an immortal key; use `SET ... EX`.

**Misconception 5: "`MULTI/EXEC` rolls back everything if one command errors."** Redis transactions have no SQL-style rollback for runtime errors; inspect every reply.

**Misconception 6: "A pipeline is fastest when holding all one million keys."** Memory, bytes, output buffers, CPU, p99, and partial-failure recovery cap batch sizes.

**Misconception 7: "A timeout means the command never ran."** The command may have run while the reply was lost; retries require idempotency.

**Misconception 8: "`INCR` can be retried freely because it is atomic."** Atomic does not mean idempotent; retries can double-increment.

**Misconception 9: "Redis Cluster supports pipelining, so multi-key commands work cross-slot."** Transactions/scripts/multi-key commands still obey same-slot constraints; use a cluster-aware client.

**Misconception 10: "Lua scripts atomically roll back everything on runtime error."** Redis provides no SQL rollback for earlier script writes.

**Misconception 11: "One Redis `SET NX PX` protects against stale workers forever."** Once a lease expires, old workers can write late; add version/fencing at the target when needed.

**Misconception 12: "Spring `@Cacheable` auto-batches loops into pipelines."** Annotations do not convert independent calls into bulk Redis operations.

**Misconception 13: "On Caffeine L1 hits, Redis pipelining makes that request faster."** L1 hits never touch Redis.

**Misconception 14: "Pipelined cache population means data is freshest."** Redis still needs `sourceVersion`, invalidation/TTLs, consistency, and permissions.

**Misconception 15: "Just checking the batch did not throw suffices."** Inspect per-command replies, runtime errors, unknown outcomes, and cluster redirections.

## 20. Self-Check Questions

**Q1.** What cost does pipelining primarily reduce? Does it turn two `SET` commands into one transaction?

*Hint:* Reduces sequential network RTT waits; does not turn command groups into an atomic transaction.

**Q2.** With 2,000 commands, 1 ms RTT, batch size 50, roughly how much ideal RTT wait remains?

*Hint:* `ceil(2,000/50) × 1 ms = 40 ms`, excluding server execution and network serialization.

**Q3.** Why is `GET stock` then `SET stock` unsafe when two clients update concurrently?

*Hint:* Both can read the same old value and overwrite based on stale state, causing lost updates.

**Q4.** How do you set value and TTL in a single atomic operation?

*Hint:* `SET key value EX seconds` or an appropriate atomic-TTL command.

**Q5.** If `SETNX lock` succeeds and the client crashes before `EXPIRE`, what happens?

*Hint:* Immortal lock without TTL; use single-command `SET lock token NX PX ttl`.

**Q6.** How does Redis `MULTI/EXEC` differ from pipelining? Does it roll back on a runtime `WRONGTYPE`?

*Hint:* The EXEC group runs consecutively on the node; it does not roll back earlier writes when a later command hits a runtime error.

**Q7.** Inside a Lua script, why validate before issuing write commands?

*Hint:* Scripts run atomically for isolation, yet do not roll back prior writes if a later error occurs.

**Q8.** Does a Redis Cluster pipeline guarantee global execution order across primaries A and B?

*Hint:* No; each shard executes independently, and the client aggregates results and handles redirects.

**Q9.** A pipeline with `SET EX` and `INCR` times out; should you unconditionally retry all commands?

*Hint:* No; `SET` may be idempotent by version/policy, whereas `INCR` risks double-counting.

**Q10.** Pipelining too many `GET`s pushes user p99 up despite high batch throughput. What do you measure?

*Hint:* Batch bytes/counts, Redis output buffers/network/CPU, client pending futures/GC, and API p99.

**Q11.** Cache keys were `DEL`eted after DB commit via a pipeline, yet one JVM still returns the old value. Why?

*Hint:* Caffeine L1 is an independent local cache; it requires separate invalidation/versioning/TTLs.

**Q12.** In Spring Data Redis `executePipelined`, what must the callback return? Can you inspect each `setEx`'s return value inside the callback to decide the next command?

*Hint:* The callback normally must return `null`; replies arrive after the pipeline executes, not immediately for conditional branching.

**Q13.** When is `MGET` better than pipelined `GET`s, and what is the Redis Cluster constraint?

*Hint:* One command fetching multiple keys on the same node/slot cuts overhead; cross-slot multi-key commands are restricted.

**Q14.** Does pipelining multiple Lua scripts make the entire group of scripts one atomic batch?

*Hint:* No. Each script is a separate execution; pipelined scripts do not form a larger transaction.

## Key Takeaway

**Redis pipelining increases throughput by sending multiple commands before awaiting individual replies**, reducing network RTT impact. It **does not** make commands one atomic operation, prevent interleaving by other clients, roll back batches, or guarantee which commands ran on disconnect.

In **DATA_CACHING**, pick tools by semantics: **single commands** like `SET ... EX` or `INCR` for simple ops; `MULTI/EXEC`/`WATCH` when transactions/optimistic concurrency fit; **Lua/Redis Functions** for server-side atomic check-and-write; **pipelines** for independent operations tolerating partial outcomes. In Redis Cluster, account for hash slots, routing, `MOVED/ASK`, and retry idempotency. Measure batch size, bytes, p95/p99, Redis memory, origin QPS, hit/miss, and consistency — never trade **correctness, freshness, and availability** for a pretty commands/s chart.
