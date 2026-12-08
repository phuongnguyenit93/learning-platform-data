# Optimizing Network Round Trips with Batch Commands and Pipelining

## 1. Why Can One Fast Redis Command Still Leave an API Slow?

Redis processes many in-memory commands at very low cost, but a Java application does not run inside the Redis process. Every call from Java to Redis passes through the client, OS, TCP/TLS connection, network, Redis server, and return path. When an app sends hundreds of commands **sequentially, waiting for each response** before sending the next, total duration is usually dominated by **round-trip time (RTT)** rather than command execution time on Redis.

For example, an endpoint needs to read 100 profile fields:

~~~text
Java                         Redis
  | -- HGET user:1 name --->   |
  | <------- "An" ----------  |
  | -- HGET user:1 city --->   |
  | <------- "Hue" ---------  |
  | -- HGET user:1 role --->   |
  | <------- "viewer" ------  |
  ... repeated 100 times
~~~

If RTT is around 8 ms and every command waits sequentially for a reply, 100 round trips alone can burn ~**800 ms**, before counting serialization, server load, GC, and business logic. Better approaches are:

- **Batch (multi-item) commands**: query multiple fields/keys in one command when semantics fit.
- **Pipelining**: send multiple commands over the same connection without waiting for each reply; then read replies in order.
- **Data and API design**: cut the number of commands needed upfront, rather than only optimizing command transport.

This lesson belongs to the **Performance** chapter of the Redis module, focusing on reducing network round trips across String, Hash, Set, Sorted Set, Streams, TTL, and Java client operations. The goal is not pushing as many commands as possible at all costs, but lowering latency and raising throughput **within RAM, network, correctness, and operational limits**.

### Learning Objectives

After this lesson you can:

1. Distinguish **Redis command count**, **round-trip count**, and **bytes transferred**.
2. Use `MGET`, `MSET`, `HMGET`, `HSET`, `SADD`, `ZADD`, `DEL`, `UNLINK`, and other multi-item commands properly.
3. Explain pipelining, its limits, and how it differs from `MULTI/EXEC` and Lua/Functions.
4. Estimate gains when RTT is high and spot when bandwidth/CPU—rather than RTT—becomes the bottleneck.
5. Design pipelines bounded by **command count, request/reply bytes, and in-flight memory**.
6. Handle ordered replies/errors, timeouts, retries, and idempotency.
7. Use Java Lettuce/Jedis pipelining mechanisms safely without creating unbounded queues.
8. Benchmark and monitor end-to-end improvements, especially in Redis Cluster.

## 2. Three Quantities to Measure: Command Count, RTT, and Bytes

For one business request:

| Quantity | Unit | Why does it matter? |
|---|---|---|
| Command count | Redis commands | Drives server CPU and reply count |
| Waited request-response rounds | RTT | Dominates latency when the client executes sequentially |
| Request bytes | Bytes | Serialization, TLS, upload, and Redis parsing costs |
| Response bytes | Bytes | Network download, output buffers, and decode costs |
| Connection count | TCP/TLS sessions | Affects handshakes, pooling, and server/client memory |
| Pending commands | In-flight | Affects queues, futures, timeouts, and backpressure |

Batch commands can reduce **both command count and round trips**. Pipelining mainly eliminates **waiting for RTT between commands**; the logical command count and reply count remain. Hence pipelining does not inherently save as much server CPU as a batch command with equivalent semantics.

## 3. Latency Model When Sending Commands Sequentially

Let:

- `N`: number of commands.
- `R`: average RTT of one exchange.
- `S_i`: Redis server processing time for command `i`.
- `C`: encode/decode overhead and application work.

Approximate model when the client sends sequentially and awaits each reply:

\[
T_{\mathrm{sequential}}
\approx N R+\sum_{i=1}^{N}S_i+C.
\]

If `N=200`, `R=4\,ms`, and Redis execution per command is tiny, network wait alone is roughly:

\[
200\times4\text{ ms}=800\text{ ms}.
\]

This is a **design estimate**, not an exact formula for every app: TCP coalescing, bandwidth, scheduling, TLS, connection pools, topology, and server load all matter. What counts is **RTT multiplied by how many times the app actually waits for a result before sending the next command**.

## 4. Pipeline Model: Send a Group Without Waiting for Each Reply

When commands are independent, the app can send them back-to-back:

~~~text
Java                                       Redis
 | -- GET key:1 -------------------------> |
 | -- GET key:2 -------------------------> |
 | -- GET key:3 -------------------------> |
 | -- GET key:4 -------------------------> |
 | <---------------------------- reply 1  |
 | <---------------------------- reply 2  |
 | <---------------------------- reply 3  |
 | <---------------------------- reply 4  |
~~~

Simple model for a small batch, on **the same connection**, assuming bandwidth is not saturated:

\[
T_{\mathrm{pipeline\ batch}}
\approx R+\sum_{i=1}^{N}S_i+T_{\mathrm{transfer}}+C.
\]

Pipelining does not turn four commands into **one command** for Redis. It avoids forcing the client to wait through four consecutive RTTs. When `N` grows large, `T_transfer`, socket flushes, parsing CPU, GC, reply size, and queueing become significant.

### A Batch Is Not a Single TCP Packet

One pipeline can produce **many TCP packets** due to MTU, TCP buffers, TLS records, and client flush behavior. Saying "one network round trip" here refers to **cutting response waits at the application layer**, not guaranteeing 100 commands fit inside a single packet.

## 5. Illustrative Comparison by RTT

Suppose `N=100` independent GETs, Redis execution time is 0.05 ms per GET, and encode/transfer are omitted to highlight the principle:

| RTT | Sequential: `N×RTT + N×0.05ms` | Ideal pipeline: `RTT + N×0.05ms` |
|---:|---:|---:|
| 0.2 ms | 25 ms | 5.2 ms |
| 2 ms | 205 ms | 7 ms |
| 10 ms | 1,005 ms | 15 ms |
| 40 ms | 4,005 ms | 45 ms |

These values are **idealized model figures**, not Redis or Lettuce benchmarks. With large payloads, network bandwidth and client decoding can dominate. On the same host with tiny RTT, the absolute gain of pipelining may matter less than fixing the data model.

### What to Measure

Do not just claim "pipelining is 100x faster". Measure **API p50/p95/p99 latency**, commands/sec, network bytes, Redis CPU, Java heap, and error rate. A huge batch can raise aggregate throughput while forcing individual requests to wait longer and hurting tail latency.

## 6. How Do Batch Commands Differ from Pipelining?

| Approach | Redis commands executed | RTT waits | Characteristics |
|---|---:|---:|---|
| 100 sequential `GET`s | 100 | ~100 | Simple, yet sensitive to RTT |
| 1 `MGET` of 100 keys | 1 | ~1 | Groups same-type keys, returns 100 elements |
| Pipeline 100 `GET`s | 100 | Fewer waits | Keeps each command and reply independent |
| Pipeline 10 `MGET`s of 10 keys each | 10 | Fewer waits | Combines batching and pipelining when appropriate |

There is no universal "always better" winner. `MGET` has specific semantics (takes multiple String keys, missing keys return nil); pipelined `GET`s offer more flexibility in handling individual commands. In Redis Cluster, multi-key commands face hash-slot constraints, whereas a cluster-aware client may **scatter/gather** some operations automatically—which is no longer a single server-side atomic command.

## 7. MGET for Reading Multiple String Keys

Instead of:

~~~redis
GET cache:product:1
GET cache:product:2
GET cache:product:3
~~~

you can use:

~~~redis
MGET cache:product:1 cache:product:2 cache:product:3
~~~

The result is an array in **the exact order of passed keys**. Non-existent keys or non-String keys follow `MGET` semantics (nil for those positions), so the app must map array indexes to input keys rather than assuming every slot has a value.

### When Is MGET Unsuitable?

- Reading Hash fields: use `HMGET` or Hash commands.
- Fetching slices of Sorted Sets/Lists: use type-specific commands.
- Total key count/payload creates a huge response, risking memory bursts.
- Redis Cluster keys span **different hash slots** where the server cannot run a single MGET.
- Independent per-result logic cannot fit into uniform semantics.

**Cap batches by byte size** even when `MGET` cuts RTT.

## 8. MSET: Batching Multiple String Writes

Instead of three commands:

~~~redis
SET lab:pipeline:profile:42 "active"
SET lab:pipeline:profile:43 "active"
SET lab:pipeline:profile:44 "inactive"
~~~

use:

~~~redis
MSET lab:pipeline:profile:42 active lab:pipeline:profile:43 active lab:pipeline:profile:44 inactive
~~~

On a non-Cluster Redis server, `MSET` is a single batch command that is **atomic across its keys**, turning three round trips into one. However:

- `MSET` can **wipe existing TTLs on those keys** per String overwrite semantics; do not expect old deadlines to survive unless the contract specifies it.
- There is no per-key TTL option like individual `SET ... EX` calls.
- In Redis Cluster, keys must obey the **same hash slot** constraint for server execution.
- If each key needs `NX`, different expirations, or version checks, keep separate commands or use suitable atomic logic.

### MSETNX

`MSETNX` batches multiple key-value pairs and sets them only if none of the keys exist per command semantics. It is **not** "MSET where each key checks NX independently"; if a single key already exists, the whole command fails. Verify Redis Cluster slots and business rules before using it.

## 9. Hash: HGETALL, HMGET, and Multi-Field HSET

If a profile is stored in a Hash:

~~~redis
HSET user:{42}:profile name "An" city "Hue" role "viewer"
~~~

The app needs two fields:

~~~redis
HMGET user:{42}:profile name city
~~~

Instead of:

~~~redis
HGET user:{42}:profile name
HGET user:{42}:profile city
~~~

`HMGET` reduces command count and waits, returning only requested fields. `HGETALL` is also one command:

~~~redis
HGETALL user:{42}:profile
~~~

yet it returns **all fields and values**, so if a Hash holds 100,000 fields while the API needs 2, `HGETALL` **explodes** network bytes and client memory. One command does not equal a small response.

### Batching Writes in a Hash

~~~redis
HSET user:{42}:profile name "Binh" city "Da Nang" role "editor"
~~~

One `HSET` can set multiple field-value pairs instead of multiple separate `HSET` or `HSETNX` calls. Conditional semantics, key-level TTLs, and concurrency must be evaluated when multiple clients mutate the same data.

## 10. Set and Sorted Set Multi-Element Commands

For Sets:

~~~redis
SADD lab:tag:article:42 redis java performance pipelining
SREM lab:tag:article:42 old-tag unused-tag
~~~

Instead of one command per member. For Sorted Sets:

~~~redis
ZADD lab:ranking:scores 100 user:42 120 user:43 85 user:44
ZREM lab:ranking:scores user:old1 user:old2
~~~

These batch commands cut command count and RTT, yet still require checking:

- Data lives in **one key** or within what the command supports.
- Large element sets enlarge request/reply sizes and single-command execution time.
- When multiple clients edit the same key, atomicity applies only within the **command's contract**, not across other commands.
- `ZADD` with `NX`/`XX`/`GT`/`LT` has conditional logic to verify when updating multiple members.

Do not cram hundreds of thousands of members into one command just to save RTT if it creates a heavy command that stalls the event loop or causes network bursts.

## 11. DEL, UNLINK, and EXISTS with Multiple Keys

Redis accepts multiple keys in certain commands:

~~~redis
EXISTS lab:cart:{42}:meta lab:cart:{42}:items
DEL lab:cart:{42}:tmp1 lab:cart:{42}:tmp2
UNLINK lab:cart:{42}:cache1 lab:cart:{42}:cache2
~~~

`EXISTS` returns the count of matching keys per command semantics; if the same key appears twice in the argument list, it may be counted twice. `DEL` deletes keys synchronously and can stall if values/structures are huge; `UNLINK` decouples object memory reclamation onto a background thread where supported, often useful for deleting big keys.

**Do not confuse UNLINK with an acknowledged async business job**: the key is unlinked from the keyspace during command execution while memory freeing runs in the background; it is not an assurance of completing business side effects.

In Redis Cluster, multi-key operations executed by a single node may require the **same hash slot**. For cleanup across slots, use a cluster-aware client and group by slot rather than firing a cross-slot `DEL` and retrying `CROSSSLOT` forever.

## 12. Not Every Data Type Has a Fitting Batch Command

Redis Streams:

~~~redis
XADD lab:events * type order-paid id 42
XADD lab:events * type order-shipped id 43
~~~

Each `XADD` creates one **entry** in the Stream; there is no way to merge two independent events into one entry while keeping event-per-entry semantics solely to save network traffic. Pipelining multiple `XADD`s makes more sense, provided per-entry reply IDs and idempotency are managed.

With Redis Lists, `RPUSH` accepts multiple values for one key:

~~~redis
RPUSH lab:queue:notifications msg1 msg2 msg3
~~~

However, if a transaction must update multiple queues, evaluate Cluster constraints, atomicity, and event processing—never treat a batch command as a distributed transaction.

## 13. Is a Pipeline Atomic?

**No.** Pipelining is a technique for sending multiple commands without waiting for each reply. Redis still processes **each command** per its individual semantics. Between commands in a pipeline, Redis may execute commands from other clients depending on scheduling and threading.

~~~text
Client A pipeline:
  GET counter
  INCR counter

Client B:
  SET counter 100
~~~

A pipeline **does not guarantee** Client A's commands run as a transaction isolated from B. If you need atomicity for read-modify-write logic, use **atomic commands** (`INCR`, `HINCRBY`), `MULTI/EXEC`, Lua/Functions, or a suitable concurrency-control mechanism.

### Pipelines Have No Rollback

If the third command in a batch returns `WRONGTYPE`, earlier commands that succeeded **are not automatically undone**. The app must inspect each reply and design appropriate recovery.

## 14. Pipelining and MULTI/EXEC Solve Different Problems

| Criterion | Pipeline | `MULTI/EXEC` |
|---|---|---|
| Goal | Cut network RTT waits between commands | Queue commands into a transaction and execute per Redis semantics |
| Reduces logical commands | No | Not necessarily |
| Group atomicity | **No** | Commands inside EXEC execute sequentially without other clients interleaving |
| Rollback on runtime error | No | **No SQL-style rollback** |
| Can combine with pipelining? | Yes | Can send MULTI, commands, and EXEC without awaiting individual replies |
| Redis Cluster | Independent commands can hit different slots via cluster-aware client | Multi-key transactions must obey slot/node constraints |

Example:

~~~redis
MULTI
INCR lab:order:{42}:count
EXPIRE lab:order:{42}:count 300
EXEC
~~~

This is a two-command transaction; sending it pipelined does not make the transaction "more atomic". Conversely, sending `MULTI`, `INCR`, `EXPIRE`, `EXEC` across **different connections** breaks semantics, so the client must preserve connection affinity and order.

## 15. Lua/Functions: Server-Side Grouping Without Overuse

When business logic must read and mutate multiple keys in one slot, a Lua script can cut round trips and keep the logic atomic on the Redis server.

Example increment-with-TTL when the key is newly created:

~~~lua
local count = redis.call("INCR", KEYS[1])
if count == 1 then
  redis.call("EXPIRE", KEYS[1], tonumber(ARGV[1]))
end
return count
~~~

Invoke properly on one key:

~~~text
EVAL <script> 1 lab:rate:{user42}:count 60
~~~

Here `<script>` is a placeholder for the full Lua body. In Redis Cluster, every accessed key must be declared/routed according to slot constraints. Never construct dynamic key names secretly inside Lua from `ARGV` to bypass key routing.

### Tradeoffs of Moving Logic to Redis

- Long-running scripts increase latency for other clients.
- Unsuitable for external network I/O or lengthy business workflows.
- Risks timeouts/unknown outcomes and non-idempotent script retries.
- Requires script versioning, Redis Functions management, or SHA/EVALSHA caching per environment.
- Saving RTT may not offset server CPU cost if the script processes vast numbers of elements.

**Rule:** prefer an existing atomic Redis command before writing Lua; move logic server-side only when semantics require it and benchmarks confirm it.

## 16. Use the Same Connection and Guarantee Reply Ordering

The Redis protocol sends replies in the exact order commands arrive on a connection. When pipelining:

~~~text
Command 1 -> reply 1
Command 2 -> reply 2
Command 3 -> reply 3
~~~

The app must map results accurately, especially when commands have differing reply types:

~~~redis
SET lab:a 10
INCR lab:a
GET lab:a
~~~

Replies might be `OK`, integer `11`, String `"11"`. If command 2 errors, reply 3 must still be read and matched if already sent. Lettuce/Jedis handle response mapping, yet your code must still check **every future/Response**.

### Multiple Connections Complicate Ordering

Splitting commands across multiple connections or Redis Cluster nodes eliminates global cross-connection execution order. On a single connection, sending dependent commands without awaiting replies may work if the server processes them in order; however, when **the result of an earlier command determines arguments to a later command**, you must await or move logic into an appropriate script/transaction.

## 17. Never Pipeline Unboundedly: Buffer and Reply Burst Risks

If a client fires 100,000 `GET`s without reading replies fast enough, Redis accumulates huge output buffers. Java retains unconsumed futures and results; with large values, both JVM and server risk OOM.

A pipeline needs **finite bounds** on at least three axes:

~~~text
MAX_COMMANDS_PER_BATCH
MAX_REQUEST_BYTES_PER_BATCH
MAX_EXPECTED_REPLY_BYTES_PER_BATCH
~~~

Along with:

~~~text
MAX_INFLIGHT_BATCHES
MAX_BATCH_AGE
~~~

No universal optimum exists for every deployment. Tune based on RTT, payload size, memory headroom, acceptable p99 latency, Redis client output buffer limits, and dataset scale.

## 18. Estimating Memory for a Pipeline

A rough model:

\[
M_{\mathrm{inflight}}\approx
M_{\mathrm{request\ buffers}}
+M_{\mathrm{reply\ buffers}}
+M_{\mathrm{futures\ and\ objects}}
+M_{\mathrm{TLS/Netty}}.
\]

Suppose 2,000 `GET`s with 32 KiB average replies:

\[
2\,000\times 32\ \mathrm{KiB}
=62.5\ \mathrm{MiB}.
\]

That is only **reply payload**, before Redis output buffer metadata, JVM object overhead, String decoding, GC, network buffers, or multiple concurrent batches. Running two such batches in flight rapidly multiplies memory demand.

### Sample Budget

~~~text
MAX_COMMANDS      = 200
MAX_REQUEST_BYTES = 1 MiB
MAX_REPLY_BYTES   = 4 MiB
MAX_INFLIGHT      = 2 batches / connection
MAX_BATCH_AGE     = 10 ms
~~~

These parameters are **benchmark starting points**, not Redis defaults. With a single `GET` returning 8 MiB, the 4 MiB reply cap is broken by **one command**; combine with object/schema size caps and reject/split oversized workloads before sending.

## 19. Flush Policy by Command Count, Bytes, and Age

A sound batcher flushes when **whichever condition triggers first**:

1. Reaches `MAX_COMMANDS`.
2. Estimated request bytes reach `MAX_REQUEST_BYTES`.
3. Estimated reply bytes reach `MAX_REPLY_BYTES`.
4. Oldest command waited longer than `MAX_BATCH_AGE`.
5. API/transaction boundary needs the result immediately.

Pseudocode:

~~~text
for each command:
    estimate request and expected reply sizes

    if adding it would exceed any budget:
        flush current non-empty batch
        wait for bounded in-flight capacity

    enqueue(command)

    if batch hits a threshold:
        flush batch

    if batch is old and non-empty:
        flush batch
~~~

Never delay flushing indefinitely during low traffic: waiting for 500 commands at 1 command/sec gives single requests terrible latency.

### How to Choose Wait Duration?

For p99-sensitive APIs, `MAX_BATCH_AGE` must fit inside the **entire request's** latency budget, not Redis's alone. Flushing smaller batches early can yield much better tail latency despite slightly lower throughput.

## 20. Backpressure: Throttle Producers Before Redis/Java OOM

If an HTTP producer generates 100,000 Redis commands/s while Redis and the network only sustain 40,000 commands/s steadily, an unbounded queue grows:

\[
Q(t)\approx(100000-40000)t.
\]

After 60 seconds, the backlog reaches roughly 3,600,000 commands under this simple model. No pipelining or batching grants infinite processing capacity to a server.

Required mechanisms:

- **Bounded queues** with explicit limits.
- **Semaphores/in-flight limits** per connection or worker.
- Rate limits or concurrency limits at API ingress.
- End-to-end timeouts and deadline propagation.
- Circuit breakers when Redis overloads, avoiding retry storms.
- Overload strategies: return 429/503, serve fallback cache, or offload work to a durable queue if business rules allow.

**Do not wait for Redis output buffer limits to sever connections before applying backpressure.** Once dropped, unreceived replies are lost and in-flight writes have unknown outcomes.

## 21. Bandwidth Becomes the New Bottleneck Once Sequential RTT Is Removed

Pipelining eliminates idle waits between commands, but does not shrink value bytes transferred. If 500 MiB must cross a link with 100 MiB/s effective throughput, **ideal transfer time alone is ~5 seconds**, even when pipelined.

\[
T_{\mathrm{transfer}}\gtrsim
\frac{\mathrm{BytesTransferred}}{\mathrm{EffectiveBandwidth}}.
\]

Raising batch size from 500 to 50,000 commands will not turn 500 MiB into 5 MiB. Solutions include:

- Fetch only needed fields instead of `HGETALL`.
- Use pagination/range queries or result limits.
- Design smaller values and appropriate encodings.
- Compress payloads at the application layer only when **net CPU + bytes cost** truly improves.
- Use local/client-side caching where consistency contracts permit.
- Move computation closer to data if built-in Redis commands or Lua fit.

Measure gains by end-to-end duration and bytes transferred, not merely fewer RTTs.

## 22. Oversized Batch Commands Can Increase Server Blocking

Redis processes many commands on an event loop; despite I/O threads and multi-process/Cluster deployments, **one command processing huge data** still monopolizes substantial CPU/server time.

Examples:

~~~redis
HGETALL lab:giant:hash
SMEMBERS lab:giant:set
LRANGE lab:giant:list 0 -1
ZRANGE lab:giant:zset 0 -1
~~~

On large keys, these commands can build replies of tens or hundreds of MiB or perform work proportional to element count. Then:

- One batch command degrades p99 latency for all other clients.
- Output buffers swell and Java decoding burns RAM.
- Network/TLS serialization saturates.
- Batching does not help when the server is stalled by one heavy command.

**Do not force command count down to one at all costs.** Bounding return ranges and splitting work into moderately sized batches often optimizes overall behavior better.

## 23. Range Commands and Pagination to Avoid Unbounded Replies

With Sorted Sets:

~~~redis
ZRANGE lab:ranking 0 49 WITHSCORES
ZRANGE lab:ranking 50 99 WITHSCORES
~~~

instead of:

~~~redis
ZRANGE lab:ranking 0 -1 WITHSCORES
~~~

on very large Sorted Sets.

For huge Hashes, consider `HSCAN` for traversal that does not require an atomic snapshot. For keyspaces, use `SCAN` instead of `KEYS *` in appropriate maintenance tasks.

### SCAN Is Not a Stable Snapshot

`SCAN`/`HSCAN` return cursors and may yield duplicates or miss changes while data mutates; apps need idempotency/deduplication and clear understanding of semantics. You can pipeline read batches over keys collected from earlier cursors, **but you must await each cursor reply to know the next iteration cursor**.

## 24. Ordering and Dependencies Between Commands

Independent commands fit pipelining well:

~~~redis
GET lab:product:1
GET lab:product:2
GET lab:product:3
~~~

For dependent operations, distinguish:

**Execution-order dependency without needing the earlier reply to construct the next command:**

~~~redis
SET lab:pipeline:tmp "hello"
EXPIRE lab:pipeline:tmp 30
~~~

Sending both in order over **the same connection** lets Redis run them sequentially. Still, if the connection drops or one command fails, the TTL might not be applied as expected. Using one command:

~~~redis
SET lab:pipeline:tmp "hello" EX 30
~~~

is simpler and safer.

**Return-value dependency:**

~~~text
GET balance
if balance >= amount:
    DECRBY balance amount
~~~

You cannot safely pipeline the `DECRBY` branch without knowing the balance and protecting against concurrency. Use atomic logic like Lua/Functions or a transactional model on an authoritative datastore.

## 25. TTLs When Batching: Avoid Changing Business Semantics

Some optimizations cut round trips while silently altering semantics:

| Before optimization | Wrong "optimization" | Risk |
|---|---|---|
| `SET key value EX 60` | `MSET key value ...` | Drops TTL on keys |
| `SET key value NX EX 300` | `MSET key value ...` | Drops NX condition |
| `HSETNX key field value` | `HSET key field value` | Overwrites existing fields |
| `INCR key` | `GET + SET` pipeline | Breaks atomicity, creates race condition |
| `XADD stream * fields` | Merge multiple events into one entry | Alters event cardinality |
| `ZADD ... GT` | Plain `ZADD` | Drops score-increase-only condition |

This is a dangerous performance trap: command count drops while correctness breaks. Document the **contract of existing commands** before swapping in batch alternatives.

## 26. Command Errors Inside a Pipeline: Read All Replies and Identify What Succeeded

Example batch:

~~~redis
SET lab:pipe:ok 1
LPUSH lab:pipe:ok x
INCR lab:pipe:ok
GET lab:pipe:ok
~~~

`LPUSH` on a String returns `WRONGTYPE`; the other commands still run in order and return their own replies. Do not assume that one failing future rolled back the entire pipeline.

The application must:

- Track **which command** succeeded and which failed.
- Handle every future/response individually.
- Never report "batch succeeded" solely because `flush`/`sync` returned.
- Reconcile when connections drop before all replies arrive.
- Keep operation IDs for critical writes.

### When the Server or Connection Dies Mid-Batch

From the client's perspective, you cannot tell whether the `k`-th command executed if its reply was lost. Retrying the whole batch can duplicate `INCR`, `LPUSH`, or `XADD *`. For non-idempotent writes, use deduplication or an authoritative state store to determine outcomes.

## 27. Redis Cluster Complicates Pipelining

In Redis Cluster, each key maps to one of **16,384 hash slots**:

\[
\operatorname{slot}(key)=\operatorname{CRC16}(key)\bmod16384
\]

unless the key contains a valid `{...}` hash tag, in which case Redis hashes the tag content. Each slot belongs to one primary.

### Example

~~~text
cache:product:1 -> slot S1 -> Primary A
cache:product:2 -> slot S2 -> Primary B
cache:product:3 -> slot S3 -> Primary C
~~~

A pipeline of three `GET`s must be distributed by a **cluster-aware client** to the right nodes. You cannot assume a single TCP connection to A executes all three without redirects.

### Lessons

- Pipelining truly happens per **connection/node**.
- A cross-slot batch splits across nodes; there is no global server-wide reply ordering across nodes.
- Lettuce/Jedis Cluster maintain slot maps, though queueing/flushing behavior differs by API.
- Resharding/failover mid-batch can cause `MOVED`, `ASK`, timeouts, or in-flight failures.
- Co-locating keys with a hash tag enables batching, yet overly broad tags create hot slots.

## 28. CROSSSLOT and Multi-Key Batch Commands

In Redis Cluster, a command:

~~~redis
MGET cart:{user42}:meta cart:{user99}:meta
~~~

can return:

~~~text
CROSSSLOT Keys in request don't hash to the same slot
~~~

if the keys map to different slots. For a server to execute a single multi-key `MGET`, keys generally must share one slot:

~~~redis
MGET cart:{user42}:meta cart:{user42}:prefs
~~~

**Never put the same `{all}` tag on all data just to eliminate CROSSSLOT.** That funnels the entire workload into one slot/primary, destroying horizontal scaling.

### Scatter/Gather Is a Client Strategy

A cluster-aware client can split operations like MGET into per-slot commands and merge results. That executes **multiple network operations**, not an atomic server-side Cluster command. During races or failovers, reads across different primaries reflect slightly different points in time.

## 29. MOVED, ASK, and Pipelining During Resharding

When slot ownership changes:

- `MOVED` tells the client to send requests to the new owner and refresh topology.
- `ASK` handles temporary redirects while a key/slot is migrating; the client must follow `ASKING` semantics.

In a long pipeline, some commands may have already gone to the old owner. Client libraries can handle retries/redirects, yet you should never **assume** non-idempotent writes are delivered exactly once.

Client checklist:

1. Use cluster-aware connections/APIs.
2. Enable event-driven and/or periodic topology refresh.
3. Bound batches, command timeouts, and retry budgets.
4. Never blindly retry `INCR`/`XADD` with unknown outcomes without deduplication.
5. Track redirect errors in metrics rather than swallowing exceptions.
6. Route writes to primaries and reads per your consistency policy.

## 30. More Connections or Fewer: RTT and Connection Pools

Pipelining needs a ready connection able to carry multiple commands, not one TCP connection per HTTP request. Opening new TCP/TLS connections per command adds handshake CPU, RTT, and socket churn.

However, **forcing all traffic onto a single connection** can build long queues, hurt p99, or cause head-of-line blocking behind heavy commands. The right setup depends on client library and workload:

- Lettuce often shares a few stateful connections safely across threads via its async model, with caveats for transactions or manual flushing.
- `MULTI`, `WATCH`, Pub/Sub, blocking commands, and manual flushes need isolated connections.
- Jedis and synchronous pipeline APIs follow different thread-safety/pooling rules.
- Cluster maintains connections to multiple nodes; pool/connection caps remain vital.

**Do not assume more connections are always faster.** Measure contention, connected clients on the server, p99, memory, and in-flight command counts.

## 31. RESP and Encode/Decode Overhead

Redis uses RESP to frame requests and replies. Every command and reply includes framing for length, data type, and byte payload.

`GET key` still incurs protocol framing; pipelining many GETs cuts waiting intervals, **not the per-command framing itself**.

With large payloads, the path:

~~~text
Java serialize -> TLS encrypt -> TCP send -> Redis parse/process
      -> Redis serialize reply -> TCP -> TLS decrypt -> Java decode
~~~

can exceed RTT. A network optimization might shift the bottleneck from RTT to:

- UTF-8/JSON encoding CPU.
- TLS overhead.
- JVM allocation/GC.
- Bandwidth.
- Redis CPU or output buffers.

Do not compare commands/sec while ignoring CPU and memory on both client and server.

## 32. Pipelining Is a Transport Technique, Not Redis Pub/Sub or Streams

Keep concepts distinct:

| Concept | Purpose |
|---|---|
| **Pipelining** | Send multiple Redis commands without waiting for each reply |
| **Redis Streams** | Append-only log data type with consumer groups/ACK |
| **Redis Pub/Sub** | Real-time message broadcast to connected subscribers |
| **MULTI/EXEC** | Redis transaction per server semantics |
| **Lua/Functions** | Server-side logic execution with appropriate atomic scope |
| **CLIENT TRACKING** | Invalidation support for client-side caching |

You can pipeline multiple `XADD`, `SADD`, or `GET` commands. Yet pipelining **does not** provide durable queues, ACKs, consumer groups, or message replay like Streams.

## 33. Client-Side Caching: Another Way to Cut Network Round Trips

If a Java service repeatedly reads the same key, a local cache avoids sending subsequent GETs to Redis. Supporting Redis versions offer client-side caching/tracking that pushes invalidation notifications.

Tradeoffs:

- Local caching cuts round trips even with only one GET per request.
- Must handle **stale data**, local TTLs, tracking disconnects/lost invalidations, and JVM memory.
- Pipelining optimizes cases where multiple commands must still be sent.
- A local cache can break business logic without a well-defined consistency contract.

This complements rather than replaces pipelining. For highly sensitive access-control, financial, or transaction-state data, rely on an authoritative datastore and strict consistency rules.

## 34. Optimization Order: From Data Model to Network Pipeline

Follow this sequence:

1. **Eliminate unnecessary commands:** stop re-GETting data already fetched earlier in the request/response.
2. **Design the data model:** group related fields into Hashes or cohesive objects to eliminate N+1 queries.
3. **Choose batch commands:** MGET/HMGET/multi-field HSET/SADD/ZADD/DEL where semantics match.
4. **Use atomic server-side commands:** INCRBY, SET EX NX, Lua/Functions when needed.
5. **Pipeline independent commands:** bounded by request/reply bytes and in-flight caps.
6. **Use cluster-aware routing** on Redis Cluster.
7. **Benchmark and monitor** where the bottleneck shifts next.

Example API needing `name`, `city`, `status` for one user:

~~~text
3 sequential HGETs
    -> 1 HMGET
    -> 1 network round trip, less framing, exact response.
~~~

Here pipelining three HGETs could help, yet `HMGET` is cleaner and sends fewer commands. Conversely, three different Hashes across same/different slots cannot merge into a single-key HMGET.

## 35. Benchmark: Measure Before and After on the Same Workload

Minimum design:

| Axis | Keep constant |
|---|---|
| Dataset | Key count, data types, cache hit ratio, TTL |
| Payload | Size distribution, not just the mean |
| Network | RTT, jitter, bandwidth, TLS, client/Redis placement |
| Redis | Version, CPU, memory, persistence, topology |
| Client | Library/version, connection pool, concurrency, timeouts |
| Load | Requests/s, read/write mix, warm-up, and measurement duration |
| Output | p50/p95/p99, throughput, failures, bytes, CPU/RSS |

Compare three options:

~~~text
A: 100 sequential GETs
B: MGET 100 keys (if same slot)
C: Bounded pipeline of 100 GETs
~~~

Never compare sequential cold-server runs against pipelined warm-cache runs. Include **warm-up**, run multiple passes, track variance, and hold inputs constant.

### redis-benchmark Is a Helper Tool, Not Representative of Every API

`redis-benchmark` has flags for pipelining, concurrency, request count, data size, and commands. It checks server capacity under controlled conditions, but cannot replace end-to-end Java benchmarks covering JSON decoding, HTTP, GC, and business logic.

Lab-only example:

~~~bash
redis-benchmark -h 127.0.0.1 -p 6379 -t get,set -n 100000 -c 50 -P 1
redis-benchmark -h 127.0.0.1 -p 6379 -t get,set -n 100000 -c 50 -P 16
~~~

`-P 1` and `-P 16` differ only in pipelined command count per benchmark configuration, yet the tool creates/writes keys and imposes substantial load. Never run on production or shared Redis where it distorts latency and consumes resources.

## 36. Why Can Throughput Improve While p99 Gets Worse?

Suppose a service buffers incoming requests for 100 ms to flush one huge batch:

~~~text
Request #1 arrives at 0 ms
Request #2 arrives at 30 ms
...
Batch sent at 100 ms
~~~

Request #1 **waited 100 ms just to be sent to Redis**, even if Redis and the network reply in a couple of milliseconds. Under high load, Redis or the JVM may also experience bursts:

- Large buffers increase memory/GC pressure.
- Redis executes consecutive commands, delaying late-arriving requests.
- One huge reply creates head-of-line waiting.
- If timeouts include batch accumulation time, some requests time out before even being transmitted.

**Optimizing throughput does not mean optimizing latency.** Set windows/limits aligned with API SLAs and report **p99**, not just ops/s.

## 37. Java Lettuce: Async Commands Pipeline Naturally

Lettuce provides an asynchronous API. When an application **dispatches multiple commands before awaiting any future**, they are written back-to-back over the connection, eliminating per-command waits. This outperforms issuing synchronous `GET`s or calling `.get()` right after every command.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class LettuceNaturalPipelineDemo {
    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisAsyncCommands<String, String> async = connection.async();
            List<RedisFuture<String>> futures = new ArrayList<>();

            // Dispatch all GETs before awaiting results.
            for (int i = 0; i < 20; i++) {
                futures.add(async.get("lab:product:" + i));
            }

            // Now read replies in matching order.
            for (int i = 0; i < futures.size(); i++) {
                String value = futures.get(i).get(2, TimeUnit.SECONDS);
                System.out.println(i + "=" + value);
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

### What Is Happening?

`async.get(...)` returns a `RedisFuture` immediately without blocking for the Redis reply before sending the next command. Lettuce manages command-to-response correlation on the connection. This code does not form a transaction; if one GET fails, others can still succeed.

**Never keep an unbounded futures list.** The demo uses only 20 commands; production needs semaphores, batch caps, and deadlines. If code calls `futures.get(i).get(...)` inside **the same loop creating the futures**, it reverts to sequential blocking and loses the benefit.

## 38. Java Lettuce: Manual Flush to Control Batch Dispatch Timing

Lettuce allows controlling command flushing on a connection. Use this mode only when the connection is **exclusively owned for the batch**, never shared with concurrent requests/threads.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class LettuceManualFlushDemo {
    private static final int BATCH_COMMANDS = 50;

    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisAsyncCommands<String, String> async = connection.async();

            // This connection is not shared with other tasks.
            connection.setAutoFlushCommands(false);
            try {
                List<RedisFuture<String>> pending = new ArrayList<>();

                for (int i = 0; i < BATCH_COMMANDS; i++) {
                    pending.add(async.get("lab:catalog:" + i));
                }

                // Flush all queued commands on the connection.
                connection.flushCommands();

                // Only await futures after flushing.
                for (int i = 0; i < pending.size(); i++) {
                    String value =
                        pending.get(i).get(2, TimeUnit.SECONDS);
                    System.out.println(i + ": " + value);
                }
            } finally {
                // Never leave the connection with auto-flush disabled.
                connection.setAutoFlushCommands(true);
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

### Common Mistakes with Manual Flush

1. Calling `future.get()` before `flushCommands()` → commands were never sent, causing app timeouts/deadlocks.
2. Forgetting to re-enable auto-flush in `finally` → subsequent requests hang.
3. Sharing the connection with other HTTP requests → one thread stalls or flushes another thread's commands at the wrong boundary.
4. Allowing pending futures to grow without bounds → JVM/Redis output buffers bloat.
5. Assuming `flushCommands` means every command succeeded → **wrong**, check every future.

**Note:** verify exact flushing APIs and behavior for your Lettuce version. Manual flush is a performance option that requires benchmarking; firing async commands consecutively with default auto-flush is often already sufficient.

## 39. Java Jedis: Using Pipeline for a Group of GETs

Jedis offers a pipeline API common across compatible versions:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.Pipeline;
import redis.clients.jedis.Response;

import java.util.ArrayList;
import java.util.List;

public final class JedisPipelineDemo {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379);
             Pipeline pipeline = jedis.pipelined()) {

            List<Response<String>> replies = new ArrayList<>();

            for (int i = 0; i < 50; i++) {
                replies.add(pipeline.get("lab:catalog:" + i));
            }

            // Send batch and receive responses per Jedis mechanics.
            pipeline.sync();

            for (int i = 0; i < replies.size(); i++) {
                System.out.println(i + ": " + replies.get(i).get());
            }
        }
    }
}
~~~

Distinguish:

- `Response<T>` represents the pending result and does not hold a value until `sync()`.
- `pipeline.sync()` completes reading the batch per client API, yet individual commands can return errors; never assume every reply succeeded.
- When using Jedis pools/concurrency, never share a single `Jedis` instance or pipeline across threads unless the API explicitly guarantees thread safety.
- Jedis Cluster and standalone versions differ in pipeline APIs/constraints; do not copy a standalone snippet into Cluster assuming cross-slot batching works out of the box.

## 40. Java: Splitting GETs into Bounded Batches

Simpler than holding futures for one million keys at once is batching in chunks. This demo keeps a small bounded number of commands in flight at any time:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class BoundedLettucePipelineDemo {
    private static final int MAX_COMMANDS = 64;

    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisAsyncCommands<String, String> async = connection.async();

            // In this demo, at most 64 commands are pending per iteration.
            for (int base = 0; base < 256; base += MAX_COMMANDS) {
                List<RedisFuture<String>> batch =
                    new ArrayList<>(MAX_COMMANDS);

                int end = Math.min(base + MAX_COMMANDS, 256);
                for (int i = base; i < end; i++) {
                    batch.add(async.get("lab:catalog:" + i));
                }

                // Default auto-flush. Read every future before starting next batch.
                for (RedisFuture<String> future : batch) {
                    String result = future.get(2, TimeUnit.SECONDS);
                    // Consume/stream result, avoid retaining all values in RAM.
                    if (result != null && result.length() > 100000) {
                        System.err.println("Unexpected large value");
                    }
                }
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

### This Only Bounds Command Count

The code caps `MAX_COMMANDS`, **not reply bytes**. If each key holds several MiB, 64 GETs are still too heavy. In production, bound key/value schemas, estimate reply bytes, or size batches using known payload bounds; also bound concurrent batches. Add `MAX_BATCH_AGE` when aggregating commands across multiple requests.

## 41. Java: One Failed Future Does Not Abort the Whole Batch

For a pipeline containing writes:

~~~java
// Pseudocode: checking individual outcomes
for (int i = 0; i < pending.size(); i++) {
    try {
        Object reply = pending.get(i).get(timeout, unit);
        recordSuccess(i, reply);
    } catch (Exception ex) {
        recordFailureOrUnknown(i, ex);
    }
}
~~~

`recordSuccess` and `recordFailureOrUnknown` are application helpers, not Lettuce APIs. Crucially:

- A received **Redis error reply** differs from a **client timeout** where server execution is unknown.
- A failed future does not roll back other commands.
- Non-idempotent commands like `INCR`, `LPUSH`, `XADD *` cannot be safely retried when the outcome is unknown.
- For critical business state, attach an `operationId` and use deduplication/reconciliation against an authoritative source.

If a 100-write batch loses its connection mid-way, **you cannot rely on completed future counts** to prove all 100 ran on the server. Some commands may have executed while their replies never reached the client.

## 42. Java Redis Cluster: Connecting Properly to Primaries

With Redis Cluster, create a topology-aware client and let the library route commands by slot:

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.async.RedisAdvancedClusterAsyncCommands;

import java.util.List;
import java.util.concurrent.TimeUnit;

public final class LettuceClusterAsyncDemo {
    public static void main(String[] args) throws Exception {
        RedisClusterClient client = RedisClusterClient.create(List.of(
            RedisURI.create("redis://127.0.0.1:7000"),
            RedisURI.create("redis://127.0.0.1:7001"),
            RedisURI.create("redis://127.0.0.1:7002")
        ));

        try (StatefulRedisClusterConnection<String, String> connection =
                 client.connect()) {
            RedisAdvancedClusterAsyncCommands<String, String> async =
                connection.async();

            var a = async.get("lab:product:1");
            var b = async.get("lab:product:2");
            var c = async.get("lab:product:3");

            System.out.println(a.get(2, TimeUnit.SECONDS));
            System.out.println(b.get(2, TimeUnit.SECONDS));
            System.out.println(c.get(2, TimeUnit.SECONDS));
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Example limits:** seed ports only apply if a lab Cluster is running, and production code must configure TLS/ACL, topology refresh, timeouts, and metrics. The three GETs may route to **three different primaries**; do not treat them as one transaction or one pipeline on a single TCP connection. Redis Cluster clients can see redirects during resharding/failover; handle timeouts, retries, and business-layer command semantics.

## 43. Never Use PING, INFO, or MONITOR to Infer Application Throughput

A `PING` benchmark measures minimum client/server RTT for tiny replies; it does not predict real behavior when `MGET` returns 10 MiB or Lua loops over 100,000 elements.

Useful diagnostic commands:

~~~redis
INFO stats
INFO commandstats
INFO clients
INFO memory
SLOWLOG GET 20
LATENCY LATEST
CLIENT LIST
~~~

Meanings:

| Tool | What it shows |
|---|---|
| `INFO stats` | Ops/s and related server-level counters |
| `INFO commandstats` | CPU/statistics per command group, depending on version |
| `INFO clients` | Client count, aggregate buffer/blocked states |
| `INFO memory` | Dataset/buffers/RSS and memory pressure |
| `SLOWLOG GET` | Redis command execution time per configured threshold |
| `LATENCY LATEST` | Latency events captured by Redis |
| `CLIENT LIST` | Per-client output/query buffers, idle time, and attributes |

**SLOWLOG does not capture full network RTT or Java latency**, as it focuses on Redis command execution time and omits client I/O communication. `MONITOR` adds heavy load and risks exposing sensitive data by logging every command; never enable it in production just to measure pipeline throughput.

## 44. A Good Optimization Must Preserve Testable Semantics

Before replacing 100 commands with a pipeline or MGET, verify:

- Are result ordering and data types preserved?
- How will missing keys or `WRONGTYPE` be mapped?
- Are `TTL/NX/XX/GT/LT` semantics preserved?
- Is atomicity or isolation from other clients required?
- In Redis Cluster, do keys obey same-slot contracts?
- How does one command error affect the API response?
- Can commands safely replay after an unknown outcome?
- Could a large reply breach `MAX_REPLY_BYTES` or client memory?

Write regression tests for **results and side effects**, not just timing benchmarks. An optimization that cuts latency by 30% while silently dropping TTLs or double-incrementing counters is a business bug.

## 45. Case Study: 200-Product Listing API

An endpoint fetches 200 product IDs from a database and enriches them with cached prices from Redis.

**Initial design:**

~~~text
for each product:
    redis.GET("cache:price:" + productId)
~~~

Using synchronous commands and awaiting every reply can incur **200 sequential RTT waits**.

**Option A – MGET:**

~~~text
redis.MGET(priceKey1, priceKey2, ..., priceKey200)
~~~

Fits standalone Redis or Cluster keys sharing a slot. Still, the response holds **200 values**, so verify max value size.

**Option B – pipelined GET:**

~~~text
dispatch GET for up to 50 keys
await 50 replies
repeat 4 batches
~~~

Fits when the client supports per-node pipelining, key grouping is needed, or each GET has independent error/result handling. In Redis Cluster, a cluster-aware client distributes GETs by slot.

**Option C – data redesign:** if prices are frequently read together and business rules permit, maintain a category-level aggregate cache or smaller payload, weighing invalidation, value size, and hot-key tradeoffs.

### Metrics to Measure

- Redis commands per API call.
- Total RTT waits per API call.
- Response bytes per API call.
- p95/p99 API latency.
- Cache hit ratio and DB load increase on misses.
- Redis/JVM memory during batches.

Never pick strictly by lowest command count; if one MGET returns 40 MiB when the endpoint only needs 200 small numbers, fix the data model or key/value encoding.

## 46. Case Study: Updating a User Profile Hash

The app wants to update `name`, `city`, `locale`, and `updatedAt` in one Hash:

~~~redis
HSET profile:{42} name "An"
HSET profile:{42} city "Hue"
HSET profile:{42} locale "vi"
HSET profile:{42} updatedAt "2026-11-29T02:00:00Z"
~~~

A cleaner approach:

~~~redis
HSET profile:{42} name "An" city "Hue" locale "vi" updatedAt "2026-11-29T02:00:00Z"
~~~

Here one batch command has clear wins:

- Cuts four commands down to one.
- Reduces RTT and framing.
- Updates all fields atomically within **one HSET**.

However, if you need **conditional writes only when an older version matches**, a plain `HSET` does not provide optimistic concurrency control. Use compare-and-set via Lua/Function or an appropriate transaction instead of merely batching fields.

## 47. Case Study: Ingesting 1,000 Redis Streams Events

A Java producer needs to write 1,000 events into a Stream:

~~~redis
XADD lab:stream:events * kind created id 1
XADD lab:stream:events * kind created id 2
...
~~~

If every event needs its own Stream ID, pipelining multiple `XADD`s cuts RTT waits. Still:

- You must capture **each event's reply ID** for the producer.
- Pipelining does not wrap all 1,000 events in a transaction.
- If the connection drops mid-batch, some events may be written without the client knowing their IDs.
- Retrying `XADD *` can duplicate events; use business event IDs/idempotent producers or a durable outbox when needed.
- For critical queues, design AOF/replication/failover, consumer groups, and retention separately; pipelining adds zero durability.

**Use small batches and backpressure** if producers consistently outpace stream consumers.

## 48. Case Study: Cleaning Up Many Large Cache Keys

An app needs to delete 1,000 keys after a catalog update:

~~~text
for each key: DEL key
~~~

Consider:

~~~redis
UNLINK cache:{tenant42}:a cache:{tenant42}:b cache:{tenant42}:c
~~~

when keys share a slot and Redis supports it. Across hash slots, group by slot and issue `UNLINK` via a cluster-aware client or pipeline separate commands. `UNLINK` offloads object memory freeing asynchronously on the server, yet is not free: Redis still performs lookup/unlinking and subsequent CPU/memory reclamation.

### Warnings

- Do not hold hundreds of thousands of keys in one unbounded request/response.
- Never run `KEYS cache:*` on large production systems and load everything into RAM to build a delete batch.
- If iteration is required, use cursor-based `SCAN` with bounded progress.
- For business cache invalidation, prefer versioned key namespaces or TTLs over full scans/deletes.

## 49. Decision Method: Batch Command, Pipeline, or Do Not Optimize?

If an operation has a multi-field/multi-member command variant with identical semantics, prefer the **batch command**. If many independent commands must go to Redis or across Cluster slots via a cluster-aware client, consider **pipelining**. If logic must be atomic, prefer **existing server-side commands**, then Lua/Functions or transactions. If responses are huge, prioritize **shrinking returned data**. If most requests hit the same keys repeatedly, consider **local caching** with a clear consistency policy.

### Quick Selection Matrix

| Problem | Usually fitting choice | Conditions to verify |
|---|---|---|
| Read 10 fields from one Hash | `HMGET` | Missing fields, reply size |
| Write 6 fields in one Hash | Multi-field `HSET` | Are version checks needed? |
| Read 100 independent String keys | `MGET` or pipelined GET | Cluster slots, reply bytes, nulls |
| Write many Strings + individual TTLs | Pipelined `SET ... EX` | Never use MSET if TTLs would be lost |
| Increment 100 different counters | Pipelined `INCR` | Retries/idempotency |
| Increment counter and set TTL if new | Lua or fitting atomic solution | Cluster slot, execution time |
| Delete many large keys | Batched or pipelined `UNLINK` | Slots, memory reclaim, traffic |
| Iterate one million Hash fields | `HSCAN`/pagination | Cursors, duplicates, time budget |
| Read one hot key very frequently | Local cache/tracking | Invalidation, stale reads |

## 50. Practice A — Find the RTT Bottleneck Before Optimizing

Suppose:

~~~text
N = 150 sequential GETs
RTT = 5 ms
Redis processing = 0.04 ms/GET
~~~

**Question:** roughly how much sequential RTT wait is incurred? If ideally pipelined in one batch, how many RTTs remain?

**Answer:**

\[
150\times5=750\text{ ms sequential RTT}.
\]

An ideal single-batch pipeline cuts wait rounds from 150 to roughly 1, yet the server still processes 150 GETs and transfers all replies. Never claim real latency will drop to strictly 5 ms.

## 51. Practice B — MGET and Null Handling

On a Redis lab:

~~~redis
SET lab:perf:mget:1 "alpha"
SET lab:perf:mget:2 "beta"
DEL lab:perf:mget:3
MGET lab:perf:mget:1 lab:perf:mget:3 lab:perf:mget:2
~~~

**Question:** which key does each result element correspond to?

**Answer:** results match input order: `"alpha"`, nil, `"beta"`. Java must align indexes with the original key list; never filter out nulls before zipping by index or values shift onto wrong keys.

## 52. Practice C — HMGET or HGETALL?

On a Redis lab:

~~~redis
HSET lab:perf:user42 name "An" city "Hue" role "viewer" locale "vi"
HMGET lab:perf:user42 name locale
HGETALL lab:perf:user42
~~~

**Question:** if the Hash grows to 100,000 fields and the API needs only `name` and `locale`, which should you use?

**Answer:** `HMGET` for those exact two fields. `HGETALL` uses one RTT yet returns every field, creating a huge response and JVM memory spike.

## 53. Practice D — MSET Loses TTL Semantics

~~~redis
SET lab:perf:ttl:a old EX 60
TTL lab:perf:ttl:a
MSET lab:perf:ttl:a new lab:perf:ttl:b value
TTL lab:perf:ttl:a
~~~

**Question:** does key `a` keep its 60-second TTL?

**Answer:** do not expect it to survive: `MSET` overwrites Strings per semantics that clear existing TTLs. If expiry is required, pipeline individual `SET ... EX` commands or pick another structure; to preserve TTL on overwrite, look at `SET ... KEEPTTL` depending on Redis version.

## 54. Practice E — Compare Pipelining and Transactions

In the lab:

~~~redis
SET lab:perf:count 0
INCR lab:perf:count
INCR lab:perf:count
GET lab:perf:count
~~~

Suppose all four commands are pipelined. **Question:** is the batch atomic in the sense of `MULTI/EXEC`?

**Answer:** no. Pipelining only reduces network waits. Redis remains atomic per individual command; other clients can interleave between commands. To prevent interleaving per Redis semantics, use a transaction or appropriate script. Redis transactions still lack SQL-style runtime error rollbacks.

## 55. Practice F — One Failing Command Mid-Pipeline

~~~redis
SET lab:perf:wrongtype 42
LPUSH lab:perf:wrongtype x
INCR lab:perf:wrongtype
GET lab:perf:wrongtype
~~~

**Question:** why must you not check only the last reply?

**Answer:** `LPUSH` on a String returns `WRONGTYPE`, while the other commands still succeed. Pipelining does not roll back; the app must inspect every reply/future and define batch-status rules for partial failures.

## 56. Practice G — Sizing Reply Bytes

A batch has:

~~~text
300 GETs
Max value per schema: 24 KiB/value
Proposed reply payload limit: 4 MiB
~~~

Worst-case estimate:

\[
300\times24\ \mathrm{KiB}=7200\ \mathrm{KiB}\approx7.03\ \mathrm{MiB}.
\]

**Question:** does a 300-command batch stay within the 4 MiB reply budget?

**Answer:** no. With a 24 KiB upper bound, max GETs fitting the payload budget is roughly:

\[
\left\lfloor\frac{4096}{24}\right\rfloor=170.
\]

170 **excludes RESP framing, JVM key metadata, and safety margin**, so the operational cap should be even smaller. If the client does not know max value sizes, use another control mechanism to bound responses.

## 57. Practice H — Using redis-benchmark in the Lab

Only on an isolated Redis lab:

~~~bash
redis-benchmark -h 127.0.0.1 -p 6379 -t get,set -n 50000 -c 20 -P 1
redis-benchmark -h 127.0.0.1 -p 6379 -t get,set -n 50000 -c 20 -P 8
redis-benchmark -h 127.0.0.1 -p 6379 -t get,set -n 50000 -c 20 -P 32
~~~

**Exercise:** record throughput and latency statistics reported by the benchmark alongside CPU/RAM and Redis version. Is `-P 32` guaranteed to have the lowest p99?

**Answer:** there is no such guarantee. With large in-flight counts, buffer/queue growth and server/network contention can worsen tail latency. Base conclusions on actual measurements for your workload and infra, never a fixed `-P` value.

## 58. Practice I — Redis Cluster and CROSSSLOT

In a Redis Cluster lab:

~~~redis
CLUSTER KEYSLOT cart:{42}:meta
CLUSTER KEYSLOT cart:{42}:items
CLUSTER KEYSLOT cart:{99}:meta
~~~

Try:

~~~redis
MGET cart:{42}:meta cart:{99}:meta
~~~

**Question:** with two different slots, what does the server return? How do you fix it if atomic multi-key operations are needed?

**Answer:** the server returns `CROSSSLOT`. Design keys with an entity-scoped hash tag, e.g., `cart:{42}:meta` and `cart:{42}:items`, or adjust business architecture. Never put `{all}` on all users just to enable MGET.

## 59. Practice J — Timeout and Double-Increment Risk

~~~text
Java sends a pipeline containing INCR counter:payments.
Redis executes INCR.
Connection drops before reply arrives.
Java blindly retries the whole batch.
~~~

**Question:** can the counter be incremented twice?

**Answer:** yes. Since the first command executed and persisted, retrying increments it again. Use an idempotency key with a conditional update guaranteed atomic within the needed scope, or reconcile against an authoritative datastore before retrying.

## 60. Practice K — Is a Larger Batch Command Always Better?

Two options:

~~~text
A: HGETALL huge:hash -> returns 50 MiB
B: HMGET huge:hash fieldA fieldB -> returns 8 KiB
~~~

**Question:** even though both take one RTT, why can B be far better?

**Answer:** transferred bytes and server/JVM work are drastically smaller. Optimization must measure bytes, CPU, GC, and p99—not just command count.

## 61. Practice L — Choosing Batch Bounds for an API with a Deadline

An API has a 100 ms p99 SLA; Redis gets a 25 ms budget. A batcher waits for 200 commands, and during low traffic the first command waits 80 ms before flushing.

**Question:** does higher throughput excuse violating the latency budget?

**Answer:** no under the given API contract. Set `MAX_BATCH_AGE` smaller than the remaining latency budget alongside command/request/reply byte caps. Under low traffic, flush small batches early so lone requests do not stall waiting for more commands.

## 62. Practice M — Choosing Solutions by Semantics

Pick the fitting approach:

| Task | Approach |
|---|---|
| 4 fields in the same Hash | `HMGET` |
| 10 independent String reads in standalone Redis | `MGET` or pipelined GET |
| 1,000 events requiring 1,000 Stream IDs | Bounded `XADD` pipeline with dedup/recovery |
| Write Strings with distinct per-key TTLs | Pipeline multiple `SET ... EX` |
| Check then decrement balance if sufficient | Lua/Function/fitting transaction, not GET+SET pipeline |
| Delete many large keys in the same slot | Batched or bounded-pipeline `UNLINK` |
| Read 2 fields from a huge Hash | `HMGET`, not `HGETALL` |

**Lesson:** proper performance optimization must **preserve data logic, atomicity, and TTLs**.

## 63. Common Optimization Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `future.get()` after every `async.get()` | Still waits sequential RTTs | Dispatch multiple commands before awaiting |
| Sending unbounded pipelines | Server/client buffer OOM | Bound commands/bytes/in-flight |
| Omitting max batch age | Low-traffic requests stall | Time-based flushing |
| Using `HGETALL` just to read 2 fields | Oversized reply | `HMGET` |
| Using MSET instead of SET EX | Alters TTL semantics | Keep `SET EX` and pipeline |
| Cross-slot MGET on Cluster | `CROSSSLOT` or forced scatter/gather | Proper co-location or cluster-aware commands |
| Tagging every key with `{all}` | Hot slot, breaks sharding | Scope hash tags strictly to entity/atomic groups |
| Treating pipeline as transaction | Races and partial errors | Atomic commands / MULTI/EXEC / Lua |
| Treating flush success as command success | Ignores error replies | Check each future/Response |
| Blindly retrying batch after timeout | Double INCR/XADD/LPUSH | Idempotency/reconciliation |
| Sharing a manual-flush connection freely | Stalls/delays other requests' commands | Clear connection ownership |
| Pipelining blocking commands | Obstructs throughput/ordering | Dedicated connections for blocking workloads |
| Benchmarking `-P` without measuring p99 | Optimizes throughput, hurts latency | Measure end-to-end SLA |
| Checking only Redis CPU | Ignores JVM/TLS/network/GC | Monitor both client and server |
| Expanding connection pool indefinitely | Raises memory and contention | Bounded pool, load test |
| Assuming replicas scale write throughput of one slot | Wrong replication model | Shard/partition per Cluster and constraints |

## 64. Pre-Production Deployment Checklist

- [ ] Have baseline API p50/p95/p99 latency and throughput?
- [ ] Measured RTT, network bytes, Redis CPU, JVM heap, and GC?
- [ ] Eliminated duplicate/unnecessary commands and N+1 queries?
- [ ] Preferred semantically matching batch commands like `MGET`/`HMGET`/`HSET`?
- [ ] Verified TTL, NX/XX, ordering, and atomicity after optimization?
- [ ] Restricted pipelining only to commands that can be sent before needing replies?
- [ ] Bounded commands/request bytes/reply bytes per batch?
- [ ] Bounded in-flight batches, pool size, and max batch age?
- [ ] Handled large values that exceed a single command's byte budget?
- [ ] Implemented backpressure and timeout propagation when Redis overloads?
- [ ] Separated command error replies from unknown-outcome connection timeouts?
- [ ] Ensured retries of non-idempotent writes have deduplication/reconciliation?
- [ ] Verified manual-flush connections are exclusively owned and always re-enable auto-flush?
- [ ] Verified Jedis pipeline/connection thread-safety?
- [ ] Enabled slot routing and topology refresh for Redis Cluster clients?
- [ ] Verified same-slot constraints for multi-key commands?
- [ ] Avoided overly broad hash tags creating hot slots?
- [ ] Tested p99 under both low traffic and burst traffic?
- [ ] Monitored Redis output buffers, memory, and client queues?
- [ ] Tested disconnect/failover scenarios for partial success handling?
- [ ] Benchmarked before/after using identical datasets and payload distributions?
- [ ] Prepared rollback/feature flag if throughput rises while errors/latency worsen?
- [ ] Verified benchmarks only ran on Redis labs or authorized environments?

## 65. Summary

When Java talks to Redis over a network, latency is not just in-memory command execution speed. **RTT waits** can dominate if an application issues hundreds of GET/HGET/SET calls sequentially. The two primary tools are **batch commands** and **pipelining**. Batch commands like `MGET`, `HMGET`, multi-field `HSET`, `SADD`, `ZADD`, or multi-key `UNLINK` reduce both command count and round trips. Pipelining lets independent commands be sent before waiting for replies, cutting network waiting without **turning a batch into a transaction or reducing logical command counts**.

To optimize safely, preserve `TTL/NX/XX` semantics, atomicity, reply ordering, Redis Cluster hash-slot rules, and especially **partial failure handling**. A timed-out pipeline may have executed some writes even if the client never saw replies; never retry `INCR`, `XADD *`, or other side effects without idempotency/reconciliation. Java Lettuce async/manual flush and Jedis Pipeline run efficiently, provided you bound command counts, request/reply bytes, in-flight futures, and batch wait age.

**Practical principle:** fix N+1 queries, pick fitting batch commands, pipeline with bounded batches, shrink returned data, use cluster-aware clients where needed, and benchmark **both throughput and p95/p99, RAM, network, and errors**. True optimization is not "fewest commands", but **delivering correct data and consistency within SLA cost and latency**.

## References

- [Redis — Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/) — cutting RTT, batching, and memory limits.
- [Redis — MGET](https://redis.io/docs/latest/commands/mget/) and [MSET](https://redis.io/docs/latest/commands/mset/) — multi-String key operations.
- [Redis — HMGET](https://redis.io/docs/latest/commands/hmget/) and [HSET](https://redis.io/docs/latest/commands/hset/) — multi-field Hash operations.
- [Redis — MULTI](https://redis.io/docs/latest/commands/multi/) and [EXEC](https://redis.io/docs/latest/commands/exec/) — Redis transactions.
- [Redis — Scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/) — server-side logic and atomicity.
- [Redis — Cluster scaling](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — hash slots, redirects, and multi-key constraints.
- [Redis — redis-benchmark](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/) — throughput/latency testing practices.
- [Lettuce — Pipelining and command flushing](https://redis.github.io/lettuce/advanced-usage/) — version-specific async/manual flush reference.
