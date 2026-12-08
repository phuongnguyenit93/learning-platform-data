# Batching by Command Count, Size, and Client Memory

## 1. The Problem: Pipelining Speeds Things Up, but Overly Large Batches Cause Overload

In Redis, many operations such as `GET`, `SET`, `HGET`, `HSET`, `INCR`, and `EXPIRE` have very short execution times. However, a Java application connecting to Redis over TCP still pays the cost of sending requests, receiving replies, thread scheduling, and network latency. If every HTTP request has to send hundreds of Redis commands sequentially and wait for each reply, total duration can be dominated by **round-trip time (RTT)**, even when Redis executes each command rapidly.

**Pipelining** lets the application emit multiple commands consecutively on a connection **without waiting for the reply to each command before sending the next**. Redis reads, executes, and returns replies per protocol, while the client pairs each reply with its corresponding call.

Imagine a service needing to read the status of 200 cache keys:

~~~text
Without pipeline:
    GET k1 -> wait -> GET k2 -> wait -> ... -> GET k200 -> wait

With pipeline:
    send GET k1, GET k2, ..., GET k200
    receive and process 200 results
~~~

A batch that is too small fails to capture the benefit of fewer round trips. An overly large batch can:

- Increase the request/response memory held by the **Java client**.
- Increase connection **output buffer** memory on the Redis side, especially when the client reads replies slowly.
- Create network traffic spikes, p95/p99 latency spikes, and garbage collector pressure.
- Lengthen the time from when a command is enqueued until the application processes the result.
- Build an unbounded queue when the producer is faster than Redis or faster than the reply consumer.
- On timeout, leave the completion status of many commands uncertain.

Therefore, this lesson in the *Pipelining and Client-Side Caching* chapter focuses on **how to size batches using budgets for command count, total bytes, and active memory**, rather than applying a fixed rule like "always pipeline 1,000 commands".

### Learning Objectives

After studying this lesson, you will be able to:

1. Explain pipelining and distinguish it from `MULTI/EXEC`, `MGET`, and Lua.
2. Estimate Redis request/response sizes, including protocol overhead.
3. Enforce three independent thresholds: **command count**, **estimated bytes**, and **in-flight batches**.
4. Budget Java heap/direct memory and Redis-side output buffers.
5. Design a producer–consumer pipeline with **backpressure** and bounded concurrency.
6. Use Lettuce to send batches safely and handle individual results and errors.
7. Benchmark, locate the throughput–latency–memory sweet spot, and handle Redis Cluster.

## 2. Pipelining Is a Way of Sending Commands, Not a Redis Data Type

There is no special Redis command named `PIPELINE`. A client performs pipelining simply by **not waiting for the previous command's response before sending the next command** on a supporting connection.

~~~mermaid
sequenceDiagram
    participant J as Java client
    participant R as Redis
    J->>R: GET key:A
    J->>R: GET key:B
    J->>R: HGET user:7 name
    J->>R: INCR counter:reads
    Note over R: Processes received commands in order
    R-->>J: reply for GET A
    R-->>J: reply for GET B
    R-->>J: reply for HGET
    R-->>J: reply for INCR
~~~

### What Is Guaranteed and What Is Not

- On **a single Redis connection to the same server**, replies follow command order on that connection; the client correlates results by order or corresponding future.
- Redis still executes commands with the normal semantics of each command.
- Pipelining **does not create a transaction** and does not guarantee a group of commands won't be interleaved by commands from other clients.
- Pipelining **does not safely auto-retry** if the connection drops midway.
- Pipelining does not shrink `GET` result byte counts, compress JSON, or add TTLs.
- Some clients already support async sending and coalescing writes to the socket, so distinguish **async scheduling** from **explicit batch/flush size control**.

Pipelining fits when commands are **independent** or when the application already knows how to handle dependencies. If the second command needs the value returned by the first command to determine its arguments, you cannot send both concurrently without restructuring the logic.

## 3. Why Does Reducing RTT Increase Throughput?

Suppose a connection to Redis has an RTT of about `2 ms`. If the application runs 100 commands sequentially and waits each time:

\[
T_{\mathrm{sequential}} \gtrsim 100\times 2\text{ ms}=200\text{ ms}.
\]

This is only an **illustrative lower bound** ignoring processing, encoding, queueing, and payload transfer times. Sending 100 commands in a pipeline merges many reply waits, so total wall-clock time **can be substantially lower**.

However, it is false to claim:

\[
T_{\mathrm{pipeline}}=RTT
\]

for every workload. Redis still has to execute the commands, serialize results, send bytes over the network, and Java must consume them. With 100 reads each returning several MiB, bandwidth and memory can be a bigger bottleneck than RTT.

### Three Stages in a Batch

~~~text
Total batch time =
    time to queue/send requests
  + time for Redis to receive/process/write responses
  + time for client to receive/decode/consume responses
~~~

Stages can overlap thanks to TCP and event loops; do not mechanically sum three numbers and treat them as an exact benchmark formula.

The optimization goal is to **cut unnecessary wait overhead** while leaving enough headroom for Redis, the network, and the JVM to serve other requests.

## 4. Three Budget Dimensions of a Batch

A reliable design enforces three constraints simultaneously:

\[
B_{\mathrm{commands}}\le C_{\max},
\]

\[
B_{\mathrm{requestBytes}}+B_{\mathrm{replyBytes,estimated}}
\le S_{\max},
\]

\[
M_{\mathrm{inflight}}\le M_{\mathrm{budget}}.
\]

Where:

- `Cmax`: maximum commands in one batch.
- `Smax`: batch byte budget, or separate budgets for requests and replies.
- `Mbudget`: maximum RAM the application allows in-flight pipelines and responses to hold.

**No single fixed number fits every application.** Fifty `GET`s returning 1 byte, fifty `GET`s returning 2 MiB, and fifty `SET`s with 1 KiB payloads are three very different workloads, even though all three are a "50-command batch".

### Comparing Different Workload Shapes

| Batch | Client Request | Redis Reply | Main Risk |
|---|---|---|---|
| 100 `INCR` on short keys | Small | 100 small integer replies | RTT, frequency, and ordering |
| 100 `SET` with 8 KiB values | ~800 KiB write payload | 100 small status replies | Request buffer, network uplink |
| 100 `GET` with 8 KiB values | Fairly small | ~800 KiB read payload | Server output buffer, client heap/inbound |
| 100 `GET` with 2 MiB values | Fairly small | ~200 MiB read payload | OOM, GC, network, client timeout |
| 100 `HGETALL` on unbounded Hashes | Small | Potentially huge and hard to predict | Unpredictable response bloat |

A command-count budget is **necessary**, yet usually **insufficient** when value sizes vary widely.

## 5. Limiting by Command Count: Easy to Implement, Easy to Misunderstand

A simple count-based batch:

~~~text
for each key:
    enqueue GET key
    if 64 commands reached:
        flush
        receive results, release memory
~~~

Pros:

- Easy to implement and easy to observe commands per batch.
- Works well for operations with relatively uniform request/reply sizes.
- Easy to create test milestones like 1, 8, 32, 64, 128, 256.

Cons:

- A single `GET` can return a massive String.
- A single `MGET` can read many keys in **one command**.
- A single `HGETALL` or `LRANGE 0 -1` can return thousands of fields/members.
- If payloads are user-controlled, fixed command counts do not bound reply bytes.
- Multiple concurrent batches can still blow the RAM budget even when each batch is small.

Redis documentation often cites batches of thousands of commands when **replies are small and the workload is measured** as effective examples; that is not a universal safe RAM threshold to apply by default to every `GET`.

### Design Principle

A **commands count** cap should serve as a hard guardrail, paired with **estimated bytes** and **in-flight batches**.

## 6. Limiting by Bytes: Account for Both Requests and Replies

Redis uses the RESP protocol. In RESP2, an example command:

~~~redis
GET lab:cache:item:42
~~~

is essentially represented as an array of bulk strings, with length headers and CRLF characters:

~~~text
*2\r\n
$3\r\n
GET\r\n
$17\r\n
lab:cache:item:42\r\n
~~~

The number `17` here is just an example matching the UTF-8 byte length of the key used; when inspecting requests yourself, **compute the actual byte length**. The `\r\n` notation illustrates two CR and LF bytes, not four literal characters on the TCP stream.

### Why Must You Count UTF-8 Bytes?

~~~text
key="user:1"                  -> ASCII characters, one char is typically one byte
key="sản-phẩm:điện-thoại"     -> Unicode characters take multiple UTF-8 bytes
~~~

Java String length (`String.length()`) is not necessarily the number of bytes sent over the socket. If using Unicode keys and values, measure bytes with `getBytes(StandardCharsets.UTF_8).length` or via the actual serializer/codec.

### Request and Response Have Independent Sizes

`SET key <value-large>`: large request, typically small reply.

`GET key`: small request, potentially very large reply.

`HGETALL key`: tiny request, while returned fields/values can grow dramatically.

Hence two budgets are needed:

\[
S_{\mathrm{req}}\le S_{\mathrm{req,max}},
\qquad
S_{\mathrm{reply,est}}\le S_{\mathrm{reply,max}}.
\]

Do not cap only **outbound request bytes** and assume the inbound direction is safe.

## 7. Approximating RESP Size for Budgeting

For a bulk string `v` of `L` bytes in RESP2, the protocol framing has the form:

~~~text
$<L>\r\n
<L bytes of payload>\r\n
~~~

Total bytes are approximately:

\[
L+\operatorname{digits}(L)+5.
\]

For array responses, an array header is also needed; for integers, statuses, or errors, sizes differ from bulk strings.

Example:

~~~text
GET k -> 4096-byte value
Approximate bulk string reply:
  4096 bytes payload
 +   4 digits of 4096
 +   5 bytes for "$", CRLF, and CRLF
 = 4105 bytes
~~~

If a batch has 100 values each 4 KiB, reply payload and framing already exceed **400 KiB**—before counting Netty/Java objects or decoded Strings.

### RESP2 and RESP3

Redis has RESP2 and RESP3 with different reply types and framing. Values may use Null, Array, Map, Set, or other forms, and clients decode them into Java objects. **The formula above only approximates a single RESP2 bulk string**, not every RESP3 response type.

Systems may choose RESP2/RESP3 depending on client and features such as client-side caching/tracking. Measure **actual wire bytes** or response sizes in benchmarks to calibrate estimates.

## 8. How Responses Can Grow Larger Than Data Inside Redis

A 1 KiB value in Redis does not mean Java holds exactly 1 KiB:

- RESP adds headers/framing.
- The networking library may hold `ByteBuf` instances or temporary receive buffers.
- Decoders may allocate `String` and Java objects.
- Response futures/promises hold references to results until consumed and released.
- The application may allocate extra copies during JSON parsing, logging, or DTO mapping.
- GC does not necessarily reclaim `byte[]`/`String` immediately after business logic finishes.

For example, `GET` on 100 values of 1 MiB each can simultaneously allocate:

~~~text
100 MiB response data on the wire
+ socket / Netty buffers
+ Java Strings or byte arrays
+ parsed JSON objects
+ references from futures / collections
~~~

**Do not treat multiplying payload by a constant "2x overhead" as a law.** Overhead depends on codec, JDK, library, workload, and object retention. Get numbers from real profiling.

### Avoid Holding All Results in a List

If Java code does:

~~~text
List<Future<String>> all = enqueue 1_000_000 GET
await all
process all result Strings
~~~

then even if the network sends commands fast, the JVM must retain huge numbers of futures, metadata, and potentially all results until processing runs. That is **unbounded fan-out**, not controlled batching.

## 9. Both Sides Have Buffers: Java Client and Redis Server

Pipelining is a **two-way** data flow:

~~~mermaid
flowchart LR
    A["Java producer"] --> B["Pending requests / futures"]
    B --> C["TCP send buffers"]
    C --> D["Redis input buffer"]
    D --> E["Redis execute commands"]
    E --> F["Redis output buffer"]
    F --> G["TCP receive buffers"]
    G --> H["Java decode/results"]
    H --> I["Business processing"]
~~~

If the producer outpaces Redis execution, commands pile up at the client or input buffer. If Redis returns data faster than Java consumes it, data accumulates in the output buffer, sockets, and client.

### Queues That Must Be Bounded

1. Number of unflushed or incomplete requests.
2. Total outbound request bytes not yet sent.
3. Total estimated inbound response bytes not yet consumed.
4. Number of concurrent batches, including across different connections.
5. Number of result objects retained for parsing, logging, or forwarding.

Setting `MAX_COMMANDS_PER_BATCH = 100` while allowing 10,000 concurrent batches still leaves the application with **one million in-flight commands**.

## 10. Redis Output Buffer: The Hazard of Slow-Reading Clients

When Redis processes a GET batch and builds replies, the server may have to **queue replies in memory** if the client isn't reading fast enough. Redis maintains per-connection output buffers and client output buffer limit policies.

Scenario:

~~~text
Java sends a pipeline of 1000 GETs (100 KiB value each).
Redis processes and prepares ~100 MiB total reply.
Java is busy with GC or JSON parsing and reads slowly.
=> part of the replies can accumulate on the Redis/output and network sides.
~~~

Having enough `maxmemory` on Redis does not automatically make all buffers safe; output buffers, fork/copy-on-write, and system memory categories can create pressure beyond summing cache value sizes. On some Redis configurations, replication/AOF/client buffers have separate accounting and limits.

### Observing in Authorized Environments

~~~redis
CLIENT LIST
INFO clients
INFO memory
CONFIG GET client-output-buffer-limit
~~~

Fields in `CLIENT LIST` may include:

- `omem`: client output buffer memory usage.
- `obl` and `oll`: output buffer length / output list length indicators.
- `qbuf`: query/input buffer memory.
- `cmd`: last command; `age` and `idle` give connection context.

Fields can vary by Redis version. `INFO clients` and `INFO memory` give an overview of client load, buffers, and RAM. `CONFIG GET` or `CLIENT LIST` may be restricted by ACLs or managed services; never alter production settings just to experiment.

### A Client Connection Can Be Closed

Redis can configure hard/soft output buffer limits per client class; when corresponding thresholds are exceeded, the server can **disconnect slow clients** to protect memory. Do not rely on the server holding unlimited replies for a non-reading client; nor use output buffer limits as a substitute for backpressure in Java.

## 11. Java Memory: Heap, Direct Memory, and GC Impact

A Java application typically incurs at least three layers of memory cost:

**Heap:** futures, Strings, Maps, DTOs, and application objects holding results.

**Direct/off-heap buffers:** regions used by networking libraries like Netty to send/receive bytes.

**Application queues:** queues of batches waiting to be sent, parsed, or written downstream.

Measuring memory via `Runtime.totalMemory() - freeMemory()` alone can miss direct memory, TCP buffers, or process RSS.

### Signs a Batch Exceeds Client Capacity

- JVM old-gen climbs rapidly, GC pauses lengthen.
- Direct memory climbs or buffer allocation errors occur.
- Pending futures keep growing even when Redis CPU is low.
- HTTP requests time out waiting on an oversized batch.
- Process RSS exceeds container limits before heap OOM triggers.
- Results stay retained in Lists/Maps long after processing.

If the failure originates in Java, raising Redis `maxmemory` will not help. Reduce in-flight replies, consume batch-by-batch in a streaming fashion, and inspect serializers/codecs.

## 12. In-Flight Memory Budget Formula

Let:

- `B`: commands per batch.
- `R`: **expected average or bounded** response size per command.
- `Q`: expected request bytes per command.
- `W`: max concurrent batches.
- `O`: measured overhead for futures, decoding, objects, sockets, and buffers.

A rough approximation:

\[
M_{\mathrm{inflight}}\approx W\times B\times (Q+R)+O.
\]

If `R` is only an **average value**, the formula cannot enforce a memory cap against unusually large replies. To set a **hard budget**, use schema-enforced value/response limits or sufficiently conservative upper bounds.

### Quantitative Example

Suppose a workload:

~~~text
64 GETs/batch
Each GET returns at most 8 KiB value per schema
4 batches in-flight
Metadata/overhead not yet included
~~~

Worst-case reply payload under the assumption:

\[
64\times8\text{ KiB}\times4=2048\text{ KiB}=2\text{ MiB}.
\]

This is only **estimated reply payload**, not total application memory footprint. Reserve RAM for protocol framing, keys, futures, decoders, direct/heap buffers, response copies, retries, and other work.

If the value limit jumps from 8 KiB to 2 MiB with the same batch size and concurrency:

\[
64\times2\text{ MiB}\times4=512\text{ MiB}.
\]

A **256x** jump in reply payload even though command count and batch count never changed. This is the single strongest reason to add byte limits.

## 13. Dynamic Batch Sizing Across Multiple Conditions

Instead of only:

~~~text
flush when commandCount == 100
~~~

track:

~~~text
batchCommands
batchRequestBytes
batchExpectedReplyBytes
batchAge
inFlightBudget
~~~

One policy:

~~~text
enqueue(command):
    if command is too large for single-request limit:
        reject or route to dedicated path

    if adding command would exceed:
         MAX_COMMANDS
      or MAX_REQUEST_BYTES
      or MAX_ESTIMATED_REPLY_BYTES:
        flushBatch()

    add(command)

    if batch is full or flush deadline reached:
        flushBatch()
~~~

After flushing, do not send onward indefinitely: if `MAX_INFLIGHT_BATCHES` or `MAX_INFLIGHT_REPLY_BYTES` is reached, the producer must **wait, enqueue in a bounded queue, return an error, or shed load**.

### An Illustrative Starter Set (Not a Redis Standard)

~~~text
MAX_COMMANDS_PER_BATCH         = 64
MAX_REQUEST_BYTES_PER_BATCH   = 256 KiB
MAX_EXPECTED_REPLY_BYTES      = 1 MiB
MAX_INFLIGHT_BATCHES          = 4
MAX_BATCH_AGE                 = 5 ms
~~~

These values are only **a starting point for benchmarking on a specific workload**, not recommendations to apply verbatim in every production system. For large-payload `SET`s, the request-byte budget may trip before command count. For large `GET`s, the reply-byte budget may trip before count.

## 14. Time-Based Flushing: Preventing Small Batches from Waiting Forever

A 5,000 commands/second workload quickly fills a 64-command batch. A 3 commands/second workload would wait ages if it only flushed at 64 commands.

Hence add conditions:

~~~text
Flush when:
    MAX_COMMANDS reached
  or MAX_BYTES reached
  or batch age exceeds MAX_AGE
  or request needs an early response
  or shutting down (with defined drain behavior)
~~~

### Latency Trade-Offs

- Flushing too often: many small batches, higher RTT overhead.
- Flushing too late: the first command in the batch waits too long before being sent.
- Timer-based flushing without bounding total pending work: can spawn many in-flight batches and spike RAM.
- Flushing on a blocked thread/event loop: timers and response processing slow down precisely because the queue is overloaded.

When optimizing low-SLA APIs, `MAX_BATCH_AGE` is often just as important as `MAX_COMMANDS`.

## 15. In-Flight Limits Matter More Than Per-Batch Count Alone

Suppose each batch has 64 commands. If Java pushes 200 batches onto the network without awaiting replies or releasing futures:

~~~text
64 × 200 = 12,800 in-flight commands
~~~

With 32 KiB per reply, reply payload alone is roughly:

\[
12\,800\times32\text{ KiB}=400\text{ MiB}.
\]

Before counting Java objects, Redis output buffers, and other concurrent batches in the same process.

Place a semaphore or limiter on:

~~~text
maximum in-flight batch count
maximum in-flight commands
maximum estimated in-flight bytes
~~~

You can bound via a semaphore issuing **permits by estimated bytes**, or via bounded counters/queues; some reactive frameworks offer suitable concurrency-limiting operators.

### Guaranteeing Permit Release

Permits must be returned when responses are **processed/released per contract**, including errors and timeouts. However, on an uncertain timeout where it is unknown whether the server executed the command, returning the permit and retrying **does not mean** Redis cancelled the old command. A separate policy is needed for unknown-outcome requests.

## 16. Backpressure: The System Must Know When to Say "Enough"

Backpressure means the work producer slows down or waits when downstream layers cannot keep up. An unbounded pipeline often looks fast in the first few seconds while quietly accumulating memory debt:

~~~text
HTTP producer at 30k req/s
          |
   unbounded queue
          |
Redis/Java processes 20k req/s

=> queue grows by ~10k req/s
~~~

After one minute, the queue can accumulate hundreds of thousands of commands. Therefore:

1. Define **maximum capacity** at every tier: queue, in-flight, memory.
2. When full, enforce a clear policy: **bounded wait with timeout**, return 429/503, drop best-effort work, or write to a durable queue.
3. Do not push everything down to Redis hoping the server will balance itself.
4. Do not block the Netty event loop by calling `Future.get` inside an event-loop callback.
5. If every event must be processed reliably, do not rely on an unbounded in-memory RAM queue as durable storage.

### Backpressure Is Not Just a Bigger Queue

A 1-million-element queue only **postpones running out of RAM**. A proper solution requires rate limits, bounded processing, and an overload policy.

## 17. Pipelining, MGET, and MULTI/EXEC Are Not Equivalent

| Mechanism | Goal | Whole-Group Atomicity? | Characteristics |
|---|---|---|---|
| 100 sequential `GET`s | Read each key | No | 100 round-trip waits if sync |
| Pipeline 100 `GET`s | Reduce number of response waits | **No** | 100 commands, 100 responses |
| `MGET key1 ... key100` | Read multiple String keys in one command | One Redis command | One response containing multiple elements |
| `MULTI` + commands + `EXEC` | Group Redis transaction execution | No interleaving during EXEC; no runtime error rollback | Has transaction semantics |
| Lua/Redis Function | Check-then-update logic close to data | Single execution without command interleaving | Can run if/else on the server |

Example:

~~~redis
MGET lab:cache:item:1 lab:cache:item:2 lab:cache:item:3
~~~

`MGET` fits well when all keys are Strings and the server/client supports multi-key operations in the active topology. Yet it can still return a huge total payload. **A single MGET is not "a small reply unit" just because it counts as one command.**

### Pipelining Does Not Guarantee Read-Modify-Write

~~~text
Pipeline:
   GET stock
   DECR stock
~~~

You cannot guarantee `DECR` runs only when `GET` returns positive if both were sent before receiving the reply. If the problem is **check-then-act**, use an appropriate atomic command, `WATCH/MULTI`, or Lua/Functions instead of expecting pipelining to solve the race.

## 18. Single MGET vs. Pipelined GETs: How to Choose?

**MGET**:

- Fewer commands, one array reply with each slot matching a key.
- Suits reading multiple Strings in **a single command**.
- Does not directly suit mixing different command types.
- On Redis Cluster, multi-key commands require the same hash slot or a client supporting a specific distribution strategy.
- Even with one command, you must still bound **key count and total reply bytes**.

**Pipelined GETs**:

- Can mix `GET`, `HGET`, `TTL`, and independent command types.
- Commands can be split/routed per key by a cluster-aware client.
- Allows fine-grained control over batch count, bytes, and in-flight limits.
- Each command still produces its own reply; you must correlate and handle per-command errors.

**Choice:** use the simplest mechanism satisfying the right semantics and topology. Benchmark both on real data; do not treat "MGET is always faster than pipelining" or "pipelining always saves more RAM than MGET" as universal laws.

## 19. Redis Cluster: Splitting by Node/Slot and Keeping Semantics Right

Redis Cluster distributes keys across hash slots and shards. When pipelining:

- A **cluster-aware** client can route independent single-key commands to the right node.
- Batches targeting nodes may travel over **multiple connections**, no longer forming a single command stream processed by one central server.
- Global execution order across nodes **is not guaranteed**.
- Multi-key commands such as `MGET`, `MSET`, or transactions still carry same-slot constraints; use hash tags when design requires them.
- During resharding/failover, `MOVED`, `ASK`, timeouts, and topology changes can occur; the client needs appropriate handling.

### Schema Example

~~~text
order:{tenant42}:101
order:{tenant42}:102
~~~

Keys sharing hash tag `{tenant42}` land in the same slot; useful if multi-key operations are mandatory. However, packing all data of a large tenant into one slot can create a **hot shard**. If you only need independent `GET`s, there is no reason to force every key into the same slot.

### Budgets Must Be Both Per-Node and Application-Wide

Suppose Java opens four connections to four shards, each sending a 64-command batch. Total in-flight is **256 commands**, not 64. Bound total memory across the **JVM/process**, while monitoring output buffers on each individual node.

## 20. Error Semantics When a Batch Has Multiple Commands

Pipelining is not a group-wide transaction. For example:

~~~text
SET key:A value
INCR key:B
HSET key:C f value
~~~

If `key:B` holds a non-numeric String, `INCR` can return an error while `SET key:A` succeeded and `HSET key:C` still executes. The client must inspect **each command's result**, never treating a batch as having a single collective pass/fail status.

### Timeouts Are Even Harder

~~~text
Client sends 100 SETs.
Redis processes the first 70 SETs.
Connection fails before Java receives all replies.
~~~

From Java's perspective, it may be **impossible to know exactly** which commands executed. If the whole batch is retried, non-idempotent commands like `INCR`, `LPUSH`, `ZINCRBY` can be applied twice.

**Retry design**:

- For `SET key fixedValue`, retry is usually value-idempotent, though it can still alter write timestamps, TTLs, or ordering.
- For `INCR`/append operations, require an idempotency key or reconciliation; never retry blindly.
- For interdependent multi-step operations, use a transaction/script or an authoritative transactional store.
- Log correlation IDs per batch and per command without leaking sensitive data.
- On timeout, mark status as **unknown** when there is insufficient evidence of completion or failure.

## 21. When Client Caching Is On, Batching Can Increase Invalidation Pressure

Redis supports **client-side caching** and **client tracking** on supported versions. When the application keeps read results in a local cache, Redis can send invalidation messages so the client knows keys changed.

Relationship to pipelining:

- Batching reads across many distinct keys can expand the set of keys a client tracks, depending on tracking mode.
- Batching writes updating many keys can generate bursts of invalidations for caching clients.
- If the client delays or drops invalidation processing due to overload, local cache data risks falling out of its consistency expectations.
- If the Redis connection/protocol used for tracking drops, the client must handle **missed cache invalidations**, typically by clearing/marking the local cache stale per policy.

Do not merge all cache tracking, invalidation, and pipeline concerns into one unbounded queue. Measure **pipeline reply bytes**, **invalidation throughput**, and **local cache memory** separately.

### Do Not Treat Local Cache TTL as a Replacement for Tracking

A short TTL can shrink the window of stale data, but does not guarantee every just-committed write is immediately visible on all clients. Redis tracking requires the proper client and connection type, tested across reconnect/failover. This is a related topic, while the focus of this lesson remains **batch budgeting and client memory**.

## 22. Implementation Mindset with Lettuce: Async, Flush, and Futures

Lettuce is a Java Redis client supporting sync, async, and reactive APIs. When issuing async commands on the same connection, the client can send multiple unawaited requests, leveraging pipelining.

Key concepts:

- `StatefulRedisConnection`: stateful connection managing codecs and the link to Redis.
- `RedisAsyncCommands`: executes commands asynchronously, returning `RedisFuture<T>`.
- `setAutoFlushCommands(false)`: disables automatic flushing on the **connection** to manually control when a batch is sent.
- `flushCommands()`: flushes commands queued on the connection.
- `RedisFuture.get(...)` or callbacks: consume returned results; must handle success, error, and timeout.

### Auto-Flush Off Is Not a Memory Bound

Disabling auto-flush **does not** make the pending queue bounded. Enqueuing millions of commands without flushing still grows client memory. Conversely, leaving auto-flush on while firing 100,000 async commands in a tight loop also builds a huge pile of **in-flight futures**.

Therefore, you must enforce a **batch boundary** and a total pending limit regardless of whether flushing is automatic or manual.

### Why Use a Dedicated Connection When Manually Controlling Flush?

Calling `setAutoFlushCommands(false)` on a connection **shared** with other HTTP requests can trap those other requests' commands waiting, or flush them at unexpected moments. Therefore:

1. Use a dedicated connection for pipeline batches managed by a single worker.
2. Do not share the same connection concurrently for latency-sensitive synchronous commands.
3. Maintain a clean lifecycle: enqueue → flush → consume responses → restore auto-flush/close connection.
4. Do not call `get()` on a future **before the batch is flushed** when auto-flush is disabled.
5. Never block the Netty I/O/event-loop waiting on a future.

## 23. Java Lettuce: Pipelined GET Bounded by Command Count and Bytes

Example using Java 17+ and Lettuce connecting to a local lab Redis. Each key is assumed to return a String of at most **4 KiB** under the **application's data contract**. Code limits:

- Max 64 `GET`s/batch.
- 64 KiB expected request budget/batch.
- 512 KiB expected response budget/batch.
- **Only one active batch** at a time on a dedicated connection.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;

public class BoundedLettucePipelineDemo {
    private static final int MAX_COMMANDS = 64;
    private static final long MAX_REQUEST_BYTES = 64L * 1024;
    private static final long MAX_REPLY_BYTES = 512L * 1024;
    private static final long MAX_VALUE_BYTES = 4L * 1024; // Schema contract

    // RESP cost is only a conservative estimate for the lab.
    private static long requestEstimate(String key) {
        return 64L + key.getBytes(StandardCharsets.UTF_8).length;
    }

    private static long replyEstimate() {
        return MAX_VALUE_BYTES + 64L;
    }

    private static void flushAndConsume(
            StatefulRedisConnection<String, String> connection,
            List<RedisFuture<String>> futures) throws Exception {
        if (futures.isEmpty()) {
            return;
        }

        connection.flushCommands();
        int found = 0;
        for (RedisFuture<String> future : futures) {
            // Wait only on a worker thread, never on the Netty event-loop.
            String value = future.get(10, TimeUnit.SECONDS);
            if (value != null) {
                found++;
                // Process without retaining values in a giant result List.
            }
        }
        System.out.println("batch completed; found=" + found);
        futures.clear();
    }

    public static void main(String[] args) throws Exception {
        List<String> keys = IntStream.range(0, 250)
            .mapToObj(i -> "lab:pipeline:lesson:item:" + i)
            .toList();

        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisAsyncCommands<String, String> async = connection.async();
            List<RedisFuture<String>> pending = new ArrayList<>();
            long pendingRequestBytes = 0;
            long pendingReplyBytes = 0;

            // Enable manual flush mode only on a dedicated connection.
            connection.setAutoFlushCommands(false);
            try {
                for (String key : keys) {
                    long req = requestEstimate(key);
                    long reply = replyEstimate();

                    if (req > MAX_REQUEST_BYTES || reply > MAX_REPLY_BYTES) {
                        throw new IllegalArgumentException("One command exceeds budget");
                    }

                    boolean wouldExceed =
                        pending.size() + 1 > MAX_COMMANDS
                        || pendingRequestBytes + req > MAX_REQUEST_BYTES
                        || pendingReplyBytes + reply > MAX_REPLY_BYTES;

                    if (wouldExceed) {
                        flushAndConsume(connection, pending);
                        pendingRequestBytes = 0;
                        pendingReplyBytes = 0;
                    }

                    pending.add(async.get(key));
                    pendingRequestBytes += req;
                    pendingReplyBytes += reply;
                }

                flushAndConsume(connection, pending); // Final batch
            } finally {
                // Restore connection state before closing or returning to pool.
                connection.setAutoFlushCommands(true);
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

### What the Example Actually Proves

The code enforces clear **batch boundaries** and does not create 250 futures simultaneously: once a batch finishes, list entries are cleared before enqueuing the next batch. Under the schema assumption of max 4 KiB per value, a 64-GET batch has a max reply payload around 256 KiB, within the 512 KiB budget.

However, this is a **lab exercise**:

- `MAX_VALUE_BYTES` must actually be enforced by the schema or write path; if a key unexpectedly holds 50 MiB, the response estimate will be wrong.
- `64L` is an estimated overhead, not an exact calculation for every RESP/codec.
- Retries, reconnects, dynamic batch-age timers, or non-String results are not handled yet.
- A timeout can leave execution outcome uncertain; because the example only issues `GET`, it doesn't directly cause duplicate writes, yet the connection still must be closed/reset in a controlled way.
- Redis Cluster requires a cluster-aware client and an appropriate per-node connection strategy; this code targets standalone.
- Verify Lettuce API signatures against your dependency version.

**Do not use this code as a hard memory limit** until you enforce real value caps; it is a budget model built on assumptions.

## 24. For Large SETs, Request Budgets Must Differ from GETs

Example writing 10,000 values, each 16 KiB:

~~~text
10,000 SET × 16 KiB ≈ 156.25 MiB request payload
~~~

A 10,000-command batch easily piles up memory at the **producer**, socket, and Redis input buffer. If you set:

~~~text
MAX_REQUEST_BYTES = 256 KiB
MAX_COMMANDS = 100
~~~

then each batch can fit only about **15 16-KiB SET commands** (after subtracting key/protocol overhead). The **byte limit triggers before** the command-count limit.

### Large PUTs Should Have a Dedicated Path

If a single command carries a 20 MiB payload while the batch budget is 1 MiB, do not "split the value into 20 chunks and SET each chunk" if the business logic requires **one atomic value**. Instead:

- Use a separate write path with its own quota and low concurrency.
- Store large blobs outside Redis when appropriate.
- Change the schema to avoid reading/writing the entire object for small updates.
- Reject payloads exceeding business limits.

A single request exceeding the budget needs **explicit rules**, not silent splitting into multiple commands with different semantics.

## 25. For Large GET/HGETALL, Enforce Result Limits

The opposite risk:

~~~redis
GET lab:large:value
HGETALL lab:large:hash
LRANGE lab:large:list 0 -1
SMEMBERS lab:large:set
~~~

All can produce massive results if the key is large. When pipelining read commands:

1. Determine maximum data sizes from schema or actual statistics.
2. Choose targeted reads instead of full-key reads when business logic does not need everything.
3. For Lists, consider paged `LRANGE start stop`; for Hashes, `HSCAN` can iterate in chunks (non-snapshot).
4. For large Sets/Sorted Sets, use appropriate paging/scanning APIs while accounting for caveats when keys mutate.
5. Never bundle 100 full reads of large keys into a batch merely because command count is under the cap.

### A Single Huge Response Cannot Be "Capped" by Pipelining

If `GET key` returns 10 MiB, the client cannot make Redis return 1 MiB via a `COUNT=10` pipeline setting. Pipelining only changes how **multiple commands are sent**, not the schema or query behavior of a single command.

If you need slices of a Redis String, `GETRANGE` supports byte ranges where appropriate; for complex data objects, consider field/member read APIs and schema limits.

## 26. Backpressure in Java: Byte-Weighted Permit Pseudocode

When multiple workers build batches concurrently, per-batch limits are not enough. You need a **JVM-instance-wide global budget**:

~~~text
globalInflightEstimatedBytes = 0
GLOBAL_BUDGET = 32 MiB

submit(batch):
    cost = estimatedRequestBytes(batch)
         + estimatedReplyBytes(batch)
         + overheadAllowance(batch)

    if cost > GLOBAL_BUDGET:
        reject / handleSeparately

    acquirePermits(cost, timeout)
    try:
        send(batch)
        await/process all responses
    finally:
        releasePermits(cost)
~~~

This is pseudocode. An implementation can use a weighted semaphore or custom limiter with byte counts quantized into permits. Simply using `Semaphore(4)` for four concurrent batches is **not enough** when batch sizes swing from 100 KiB to 100 MiB.

### Three Tiers of Limits

| Tier | Example | Goal |
|---|---|---|
| Per command | Reject if expected value exceeds 4 MiB | Prevent a single command from blowing the budget |
| Per batch | Max 64 commands or 1 MiB expected reply | Cap spikes in a single flush |
| JVM-wide | Max 32 MiB estimated in-flight | Prevent accumulating hundreds of concurrent batches |

In multi-tenant environments, you can add **per-tenant quotas** so one tenant issuing large requests cannot starve other tenants' budgets.

## 27. Jedis Pipeline: Reading Results and Bounding Batches

If the application uses Jedis, it has a `Pipeline` API. Illustrative snippet:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.Pipeline;
import redis.clients.jedis.Response;
import java.util.ArrayList;
import java.util.List;

public class JedisSmallPipelineDemo {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            List<Response<String>> pending = new ArrayList<>();
            Pipeline pipeline = jedis.pipelined();

            try {
                for (int i = 0; i < 32; i++) {
                    pending.add(
                        pipeline.get("lab:pipeline:lesson:item:" + i)
                    );
                }

                pipeline.sync(); // Flush and read batch results

                for (Response<String> response : pending) {
                    String value = response.get();
                    if (value != null) {
                        System.out.println("value length=" + value.length());
                    }
                }
            } finally {
                pipeline.close();
            }
        }
    }
}
```

Jedis APIs and `Pipeline` lifecycle differ across versions; verify against your specific dependency. The example uses only **32 GETs** and does not allow unbounded futures/Responses in memory.

### Do Not Call response.get Before sync When the Client Requires Flushing

In synchronous pipelines like Jedis, `Response<T>` handles usually do not hold data until `sync()` completes or the client finishes reading the batch. Avoid accessing results prematurely. For small batches, `syncAndReturnAll()` can be convenient, but it allocates a collection containing every result in the batch; avoid it on huge pipelines.

## 28. A Controlled Benchmarking Process

Do not choose a batch size from a single trial. On a dedicated lab, use the same workload and sweep:

~~~text
Batch count:   1, 4, 16, 32, 64, 128, 256
Value bytes:   64, 512, 4096, 16384
Connections:   1, 4, 16 (within lab capacity)
In-flight cap: 1, 2, 4, 8
~~~

For example, `redis-benchmark` has `-P` to control pipelining depth. These commands are **for lab instances only**:

~~~bash
redis-benchmark -h 127.0.0.1 -p 6379 -t set,get -n 100000 -c 20 -P 1 -d 256
redis-benchmark -h 127.0.0.1 -p 6379 -t set,get -n 100000 -c 20 -P 16 -d 256
redis-benchmark -h 127.0.0.1 -p 6379 -t set,get -n 100000 -c 20 -P 64 -d 256
~~~

**Caution:** `redis-benchmark` writes keys to Redis; never run against production. Numbers from the benchmark tool also do not fully simulate Java heap, future/DTO allocation, or application cache hit rates. It is an initial step to observe RTT/pipelining effects, not the final word for production.

### Reliable Measurement Procedure

1. Define a dedicated lab keyspace and data with a realistic size distribution.
2. Warm up properly and run multiple iterations per configuration.
3. Hold other variables constant when changing batch size.
4. Measure **throughput**, p50/p95/p99 end-to-end latency, Redis/Java CPU, and RSS/heap/direct memory.
5. Measure network bytes, client queue depth, and Redis output buffers.
6. Test **read**, **write**, and **mixed** workloads; also test unusually large replies.
7. Test slow Redis or network jitter to verify backpressure and timeouts.
8. Pick a batch level with headroom; do not simply pick the highest-QPS configuration.

### Do Not Confuse Command Latency with Batch Latency

A benchmark might report higher throughput while users wait longer because the first command in a batch must wait for the flush threshold. Measure from the moment the business request creates work until it receives its result, not just network batch-send time.

## 29. Batch Selection Guide by Workload Type

| Workload | Priority Limit | Primary Concern |
|---|---|---|
| `INCR` on many independent keys | Count + in-flight | Ordering, retries causing duplicate increments |
| `SET` with small values | Count + request bytes | Outbound payload and consistency |
| `SET` with large JSON | Request bytes + max item bytes | Java encoding, network, Redis write amplification |
| `GET` with small values | Count + estimated reply bytes | RTT and per-future overhead |
| `GET` with large values | Reply bytes + in-flight memory | Java heap/direct memory, Redis `omem` |
| `HGETALL`/`SMEMBERS` | Max reply size + schema/API | Hard to bound a single command |
| `MGET` on many keys | Total reply bytes + key count | One command can return a huge array |
| Async across multiple shards | Per-node + JVM global budget | Multiple connections generating load simultaneously |
| With client-side caching enabled | Reply bytes + local cache + invalidations | Cache memory and stale data handling |

With workloads that shift over time, a static batch size may still need **dynamic guardrails**. Under traffic spikes, prioritize stability and controlled rejection over unbounded queueing.

## 30. Capacity Analysis: Batch Size and Connection Count

Suppose each client connection keeps at most two batches in-flight, each batch has 64 GETs, and each result is estimated at up to 8 KiB/key:

~~~text
1 connection:
    2 × 64 × 8 KiB = 1 MiB reply payload

20 connections:
    20 × 1 MiB = 20 MiB reply payload

100 connections:
    100 × 1 MiB = 100 MiB reply payload
~~~

This is not total RAM yet, since each connection also has send/receive buffers, pending promises, Netty objects, and application data. The server also maintains output buffers across **many clients**, not just one.

If Redis holds 100,000 cached values while the application opens only a few connections, increasing **concurrent connections** usually does not scale Redis indefinitely; beyond a point, CPU/network/serialization become the bottleneck. Benchmark both connection count and batch depth, not batch size alone.

### Capacity by Bandwidth

Suppose a GET batch must return 10 MiB over a network achieving 100 MiB/s; then **ideal payload transmission time alone** is already ~100 ms, before RTT, server execution, and client decoding. You cannot expect that batch to finish in 1 ms just because pipelining is used.

For workloads with many large replies, it can be far more effective to **reduce bytes read** via better schema/APIs than to keep deepening the pipeline.

## 31. Scenario: A Few Big Keys Unbalance the Batch

Suppose typical GETs return 1 KiB, yet one particular key returns 30 MiB. If the batch only knows "100 GETs", an anomalous request can spike JVM RAM dramatically.

Solutions:

- Enforce value size limits at the **write layer** and schema.
- Classify keys by size tier or data type.
- Route big keys to a dedicated path with low concurrency.
- When size cannot be known beforehand, use conservative upper bounds or partial-read APIs.
- Monitor `MEMORY USAGE key` and big-key diagnostic tools in lab/maintenance within granted permissions.
- Do not call `MEMORY USAGE` before every GET just to measure bytes: adding an extra read and network round trip defeats the benefit, and a key's RAM footprint **is not identical to** its wire reply bytes.

**A good batch does not merely stay within the average; it withstands outlier values allowed by the data contract.**

## 32. Metrics to Attach to Every Batch

A pipeline worker should export at least:

~~~text
pipeline_batches_total
pipeline_commands_per_batch
pipeline_request_bytes_estimated
pipeline_reply_bytes_estimated
pipeline_batch_age_ms
pipeline_flush_duration_ms
pipeline_end_to_end_latency_ms
pipeline_inflight_batches
pipeline_inflight_bytes_estimated
pipeline_timeouts_total
pipeline_failed_commands_total
pipeline_retries_total
~~~

Metric names are suggestions only. Avoid unbounded-cardinality labels like raw keys, user IDs, or request IDs on time series.

### Server Observation

~~~redis
INFO stats
INFO clients
INFO memory
INFO commandstats
CLIENT LIST
SLOWLOG GET 10
~~~

Redis `SLOWLOG` focuses on server command execution time, **not total RTT or time waiting to fill a batch in Java**. If application p99 rises while Redis SLOWLOG shows no slow commands, inspect queues, JVM GC, network, decoders, and flush times.

## 33. Exercise A — Command Count Does Not Mean Size

Given three batches:

~~~text
Batch A: 100 GETs, each reply 128 bytes
Batch B: 100 GETs, each reply 16 KiB
Batch C: 100 SETs, each request 16 KiB, small reply
~~~

**Question:** Which batch poses the highest inbound memory risk? Which poses the highest outbound memory risk?

**Answer:** B has a reply payload of about 1.5625 MiB, while A is only about 12.5 KiB. C has a request payload of about 1.5625 MiB, much larger than its response. All have 100 commands, yet their memory budgets differ sharply.

## 34. Exercise B — Computing Batch Size by Reply Bytes

An application configures:

~~~text
MAX_COMMANDS = 128
MAX_ESTIMATED_REPLY_BYTES = 512 KiB
One GET returns up to 16 KiB per schema
~~~

How many GETs at most can fit in a batch counting **reply payload** alone?

\[
\left\lfloor\frac{512\text{ KiB}}{16\text{ KiB}}\right\rfloor=32.
\]

**Answer:** 32 commands before counting RESP and overhead; in real applications reserve headroom, so pick fewer than 32.

If each GET returns at most 1 KiB, the 128-command cap triggers before the 512 KiB limit.

## 35. Exercise C — Total In-Flight Across Multiple Connections

Given:

~~~text
8 connections
3 batches/connection
50 GETs/batch
4 KiB reply payload/GET
~~~

Compute total command count:

\[
8\times3\times50=1200\text{ GETs}.
\]

Max reply payload:

\[
1200\times4\text{ KiB}=4800\text{ KiB}\approx4.69\text{ MiB}.
\]

**Question:** Is 4.69 MiB the JVM's actual RAM usage? **No**: you must include decoders, futures, heap objects, direct memory, buffers, and whatever the application retains.

## 36. Exercise D — Designing Flush Conditions

Build a batcher enforcing:

~~~text
MAX_COMMANDS=64
MAX_REQUEST_BYTES=256 KiB
MAX_REPLY_BYTES=1 MiB
MAX_BATCH_AGE=5 ms
~~~

Requirements:

1. Check whether a single command exceeds its individual budget.
2. Flush the batch before adding a command that would breach any of the three thresholds.
3. Flush when wait time exceeds 5 ms even if fewer than 64 commands have arrived.
4. After flushing, accept no more in-flight batches if the JVM-wide budget is exhausted.

**Suggested answer:** track count/requestBytes/replyBytes counters and a timer; enforce bounded permits across all incomplete batches. Do not use an unbounded List just because each new batch holds 64 items.

## 37. Exercise E — Pipeline Is Not a Transaction

Suppose:

~~~text
GET stock
DECR stock
~~~

are sent in the same pipeline when `stock` starts at 0.

**Question:** Does using a pipeline ensure `stock` never becomes -1?

**Answer:** No. The two commands are two normal Redis operations; pipelining does not check conditions. Use a check-and-decrement Lua/Function, `WATCH/MULTI`, or a different business design.

## 38. Exercise F — Simulating a Timeout After Part of a Batch

A batch contains:

~~~text
INCR order:count
SET order:last 42
INCR order:count
~~~

The client times out after sending the entire batch.

**Question:** Is retrying the whole batch safe?

**Answer:** No; both `INCR` commands may have already executed, so retrying would double-increment. `SET order:last 42` alone might be value-idempotent, but the whole batch is not. You need the outcome or idempotency/reconciliation.

## 39. Exercise G — Comparing Pipelining with MGET on Cluster

There are four keys:

~~~text
cache:product:1
cache:product:2
cache:product:3
cache:product:4
~~~

**Task:** Read them in Redis Cluster.

**Question:** Will a direct `MGET` on the four keys always work? Is a pipeline of four `GET`s a cross-shard transaction?

**Answer:** `MGET` requires the same hash slot (depending on client mechanics, some clients split commands separately); it does not work out-of-the-box across arbitrary four slots. A pipeline of independent `GET`s can be routed per node by a cluster-aware client, but it creates neither a transaction nor global ordering.

## 40. Exercise H — Benchmarking P1 and P64

On an isolated test Redis instance:

~~~bash
redis-benchmark -t set,get -n 50000 -c 20 -P 1 -d 256
redis-benchmark -t set,get -n 50000 -c 20 -P 64 -d 256
~~~

Record throughput, latency percentiles, RSS/heap/direct memory, and Redis `CLIENT LIST`/`INFO memory` during an application benchmark run if available.

**Question:** If QPS rises while HTTP request p99 and GC pauses also rise, should you keep raising `-P` to 256?

**Hint:** Not yet. Measure queues, in-flight counts, CPU, and memory headroom. A configuration with the highest average QPS can produce worse tail-latency SLAs.

## 41. Exercise I — Large GET Mixed Into a Batch

Given 63 small GETs returning at most 1 KiB and one large GET returning 32 MiB:

~~~text
Total commands: 64
Approximate reply payload: 63 KiB + 32 MiB
~~~

**Question:** If only `MAX_COMMANDS=64` is set, is this batch prevented?

**Answer:** No. You need value/response caps, big-key isolation, or command reduction whenever estimated total bytes exceed the budget. Do not call `MEMORY USAGE` for every key as the default fix; design a proper data contract.

## 42. Exercise J — Client-Side Caching and Invalidation Replies

A Java service enables local caching and Redis client tracking. The service runs a pipeline reading 1,000 keys, after which another service updates many keys.

**Questions:**

1. Does pipelining automatically make the local cache strictly consistent?
2. If the tracking connection drops during updates, what must be done?
3. What risk does an unbounded invalidation queue carry?

**Suggested answers:** No; tracking/invalidation and reconnect handling are required. When invalidation signals may have been missed, the cache may need to be cleared or marked stale per policy. An unbounded queue increases memory usage and delays invalidation processing.

## 43. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "PIPELINE is a Redis command." | Pipelining is a client technique of sending multiple commands without awaiting each response. |
| "Pipelining 100 commands finishes in exactly one RTT." | Redis still executes them, transmits responses, and Java must decode them. |
| "A pipeline equals MULTI/EXEC." | Pipelining creates no transaction or group atomicity. |
| "A 100-command batch is always safe." | You must inspect request/reply bytes, memory, and concurrency. |
| "100 GETs and 100 SETs use the same RAM." | GETs can return large payloads; SETs send large payloads. |
| "Only outbound bytes need measuring." | Inbound response bytes must also be measured. |
| "One MGET counts as one command so it must be lightweight." | MGET can return a massive combined array. |
| "If Redis maxmemory is large enough, output buffers are fine." | Client buffers and memory overhead have separate limits and risks. |
| "64 commands/batch means the JVM holds at most 64 commands." | Multiple in-flight batches multiply total pending work. |
| "Disabling auto-flush gives Lettuce automatic backpressure." | Pending commands can still grow without bound. |
| "Waiting on Future.get before flushing is fine." | The Future may never complete because the command hasn't been sent. |
| "Lettuce async doesn't need future limits." | Async queues and results still consume memory. |
| "Timeout means Redis didn't execute." | Some or all commands may have already been processed. |
| "Retrying INCR after a timeout is always safe." | Can double-increment if the first attempt ran. |
| "MGET across any Cluster keys has no slot constraint." | Multi-key commands must obey topology and slot rules. |
| "Multi-shard pipelines have a global total order." | Ordering across different servers is not guaranteed. |
| "Batch LIMIT solves a huge GET value." | You need item/response caps or a different schema. |
| "Increasing batch size always lowers p99." | Overly large batches can increase queueing wait, GC, and tail latency. |
| "Flushing only at 64 items fits low traffic." | You need time-based flushing or latency-driven flushing. |
| "Tracking invalidations can sit in an unbounded RAM queue." | Queues need backpressure and a disconnect-handling strategy. |

## 44. Safe Pipeline Deployment Checklist

- [ ] Proven the workload benefits from pipelining via RTT/throughput measurements?
- [ ] Commands are independent, with no check-then-act requiring atomicity?
- [ ] Compared built-in `MGET`/`MSET` against pipelining where appropriate?
- [ ] Configured `MAX_COMMANDS_PER_BATCH` and `MAX_REQUEST_BYTES` caps?
- [ ] Configured `MAX_EXPECTED_REPLY_BYTES` and schema value/size limits?
- [ ] Handled **a single command** exceeding the budget?
- [ ] Configured `MAX_BATCH_AGE` or low-traffic flush policy?
- [ ] Enforced a **global in-flight budget** by batch count/bytes in the JVM?
- [ ] Summed budgets accurately across multiple connections/Cluster nodes?
- [ ] Implemented backpressure, bounded queues, timeouts, and an overload policy?
- [ ] Accounted for heap, direct memory, future count, and GC on large GETs?
- [ ] Monitored Redis output buffers with `CLIENT LIST`/`INFO clients`?
- [ ] Used a dedicated Lettuce connection if calling `setAutoFlushCommands(false)`?
- [ ] Consumed each result incrementally without retaining giant response lists?
- [ ] Distinguished uncertain-outcome timeouts from per-command Redis error replies?
- [ ] Built idempotency/reconciliation for increments, appends, or side effects?
- [ ] Verified Redis Cluster routing and hash slots?
- [ ] Measured application p95/p99 rather than QPS or SLOWLOG alone?
- [ ] Tested realistic value size distributions, big keys, and network jitter?
- [ ] Monitored tracking/invalidation/reconnect if using client-side caching?
- [ ] Planned clean shutdown, draining, and safe permit release?
- [ ] Kept lab benchmarks strictly separated from production Redis?

## 45. Summary

**Pipelining** boosts Redis efficiency when many commands traverse the network by reducing how often the application waits for individual replies. However, sizing batches solely by **command count** can backfire severely: a 64-GET batch returning a few bytes is worlds apart from a 64-GET batch returning tens of MiB per command.

A solid batcher simultaneously bounds **command count**, **request bytes**, **estimated reply bytes**, **flush wait age**, and **in-flight batches/bytes**. Buffers on both Java and Redis must be observed; if the producer outpaces Redis or outpaces reply consumption, backpressure and bounded queues are mandatory.

In Java applications, Lettuce and Jedis expose async/pipeline APIs, yet **do not provide atomicity or exactly-once semantics**. Redis Cluster adds hash-slot constraints and cross-shard ordering limits; timeouts can leave states unknown, making retries of non-idempotent commands dangerous. The right way to size batches is to **start small, measure against real data and traffic, scale up under control, budget memory with headroom, and guard tail latency**, instead of chasing the largest batch number.

## References

- [Redis — Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/) — sending multiple commands, round trips, and reply buffers.
- [Redis — Client handling](https://redis.io/docs/latest/develop/reference/clients/) — client connection behavior, buffers, and memory limits.
- [Redis — CLIENT LIST](https://redis.io/docs/latest/commands/client-list/) — client metadata, query/output buffers.
- [Redis — INFO](https://redis.io/docs/latest/commands/info/) — memory, clients, and commandstats metrics.
- [Redis — Redis benchmark](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/) — Redis benchmarking, protocol, and pipelining options.
- [Redis — Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — distinguishing transactions from pipelining.
