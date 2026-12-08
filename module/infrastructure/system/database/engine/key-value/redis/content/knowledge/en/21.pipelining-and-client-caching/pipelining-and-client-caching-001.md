# Network Latency and Why to Use Pipelining in Redis

Redis typically executes small commands such as GET, SET, HGET, or INCR very quickly. However, a Java service that sends thousands of Redis commands in a **send one command, wait for the reply, then send the next command** pattern can still be slow. The root cause is not necessarily Redis CPU, but often **round-trip time (RTT)** and the waiting time between the client and the server.

**Redis pipelining** allows sending multiple commands over a single connection **without waiting to receive the reply for each individual command**. The server still processes the commands and returns the corresponding results, while the client must read and inspect the replies. Pipelining typically improves **throughput**, especially when there are many small operations and significant RTT, but it does not automatically provide atomicity, does not make heavy commands run faster, and does not eliminate the need for error handling.

This lesson belongs to the **Pipelining and Client-Side Caching** chapter of the Redis module, connecting with key design, caching, transactions, Redis Cluster, Java clients, performance diagnostics, and write reliability.

## 1. Concepts to Distinguish

| Term | Meaning | What to Watch Out For |
| --- | --- | --- |
| **RTT** | Time for one request/response round trip over the network | Includes both directions, not just the time the server runs the command |
| **Network latency** | Delay across the transmission path | Can fluctuate due to proxies, TLS, congestion, or cross-zone networks |
| **Bandwidth** | Amount of data that can be transmitted per second | High bandwidth does not eliminate RTT |
| **Server execution time** | Time Redis takes to execute a command | Differs from the time observed by Java |
| **End-to-end latency** | Request processing time observed at the application | Includes queueing, network, Redis, parsing, and business logic |
| **Throughput** | Number of operations completed per unit of time | Usually measured in operations/second |
| **Concurrency** | Number of tasks waiting or being processed simultaneously | Not identical to the number of Redis commands running on CPU in parallel |
| **Pipeline depth** | Number of commands allowed to be awaiting replies | Must be bounded to avoid overload |
| **Batch size** | Number of commands grouped into a single flush/await batch | Does not necessarily equal the number of TCP packets |

**Pipelining is an optimization of network and I/O usage**, not an algorithm that speeds up a single command itself.

## 2. What Components Does a Redis Request Pass Through?

~~~mermaid
flowchart LR
    A["Java Service"] --> B["Serialize RESP, send TCP"]
    B --> C["Network, proxy, TLS"]
    C --> D["Redis reads and parses"]
    D --> E["Redis executes command"]
    E --> F["Encode response"]
    F --> G["Network returns reply"]
    G --> H["Java decodes and processes"]
~~~

The time for a single request can be modeled simply:

\[
T_{\mathrm{request}}\approx T_{\mathrm{clientQueue}}+RTT+T_{\mathrm{server}}+T_{\mathrm{serialization}}
\]

This model is for visualizing the causes, not an exact formula for every driver and operating system. In practice, there are also kernel buffers, packet loss, congestion control, schedulers, GC, socket pools, and overlapping operations.

Suppose the numbers **for illustration only**:

| Component | Time |
| --- | ---: |
| RTT between Java pod and Redis | 2 ms |
| One small GET processed by server | 0.04 ms |
| Other overhead | Ignored for now |
| Total per synchronous call | About 2.04 ms |

Redis executing GET takes only a tiny fraction of the total time. Therefore, optimizing a few more microseconds inside the command can be less effective than reducing the number of times **Java has to wait for a full RTT**.

### 2.1. RTT and Bandwidth Are Not the Same

A 10 Gbit/s network can still have an RTT of several milliseconds when traversing multiple infrastructure layers. If the client only sends **one command in flight**, the connection may fail to utilize the available bandwidth.

Conversely, pipelining may have eliminated most waiting time yet still not go faster if the replies are very large and network bandwidth is already saturated.

### 2.2. Redis Server Time and Java Time Are Not the Same

Redis SLOWLOG and server-side latency metrics do not measure the full network time and client-side queueing. If SLOWLOG shows few slow commands while the API takes many milliseconds, inspect **the number of round trips, connections, and the Java side** before concluding Redis needs more CPU.

## 3. Synchronous Loops and Repeated RTT Cost

For example, Java wants to read 1,000 keys:

~~~java
for (String key : keys) {
    String value = redis.opsForValue().get(key);
    handle(key, value);
}
~~~

With this synchronous API style, Java typically **waits for the reply to GET key1** before calling GET key2.

~~~text
Client                           Redis
GET key1 ------------------------>
        <------------------------ value1
GET key2 ------------------------>
        <------------------------ value2
GET key3 ------------------------>
        <------------------------ value3
...
GET key1000 --------------------->
        <------------------------ value1000
~~~

With N commands, a nearly constant RTT, and server execution time per command S:

\[
T_{\mathrm{seq}}\approx N(RTT+S)
\]

With **N = 1,000**, **RTT = 2 ms**, **S = 0.04 ms**:

\[
T_{\mathrm{seq}}\approx1000(2+0.04)=2040\text{ ms}
\]

That means it takes about **2.04 seconds** in the model, even though the server only spends **40 ms** executing the commands.

This is not a fixed prediction for real Redis: clients may open multiple connections, have caching, varying responses, changing load, or their own business logic processing steps.

## 4. How Does Pipelining Change the Communication Flow?

Pipelining allows the client to **send multiple commands before waiting for replies**:

~~~text
Client                           Redis
GET key1 ------------------------>
GET key2 ------------------------>
GET key3 ------------------------>
GET key4 ------------------------>
...
GET key100 ---------------------->
        <------------------------ value1
        <------------------------ value2
        <------------------------ value3
...
        <------------------------ value100
~~~

The diagram above illustrates the concept; it does not mean Redis must wait until all 100 commands arrive before starting to process. Replies can arrive while the client is still sending additional commands.

Key characteristics:

1. The client can have multiple **in-flight commands** on a single connection.
2. Redis still processes commands according to the connection's protocol and produces corresponding replies.
3. The client must read the replies correctly and match them to the commands sent.
4. Pipelining reduces the number of times it **waits an RTT before sending the next command**.
5. The total number of commands the server must process essentially **does not decrease** from pipelining alone.

### 4.1. Pipelining Does Not Guarantee a Single TCP Packet

TCP is a byte stream; commands may be split across multiple packets or coalesced into one packet. Pipelining is a decision **not to block the application after each command**, not a rule that a batch always fits into one packet.

Reducing the number of syscalls or packets in some clients is a benefit that may appear, but it is not a protocol guarantee.

### 4.2. One GET Still Has One Reply

Pipelining 100 GETs typically produces **100 replies**. This differs from **MGET**, which is a single multi-key command returning a list of results in one reply.

## 5. Estimating Gains by Batch Depth

If N commands are split into batches of B commands and the application waits to receive each batch's results before sending the next batch:

\[
T_{\mathrm{pipe}}\approx
\left\lceil\frac{N}{B}\right\rceil RTT+
N S+
T_{\mathrm{transfer}}+
T_{\mathrm{client}}
\]

Where:

- \(B\): number of commands per batch.
- \(S\): server execution time per command.
- \(T_{\mathrm{transfer}}\): actual byte transfer time.
- \(T_{\mathrm{client}}\): serialization, decoding, queueing, and matching results.

The formula only shows **the reduced RTT waiting portion**; Redis processing and network transfer can partially overlap, so do not treat it as an exact measurement.

Suppose:

~~~text
N = 1000
B = 100
RTT = 2 ms
S = 0.04 ms
~~~

Estimate ignoring overhead:

\[
T_{\mathrm{pipe}}\approx10\times2+1000\times0.04=60\text{ ms}
\]

Compared to 2,040 ms sequentially, the difference mainly comes from not waiting for **1,000 round trips**.

**Do not conclude that every pipeline is 34x faster.** Once Redis CPU, bandwidth, client parsing, or output buffering becomes the new bottleneck, speed can be significantly lower.

## 6. Throughput Does Not Mean Per-Request Latency

A large batch can help complete more operations per second, yet a command arriving at the start of a batch may wait a long time **before the client decides to flush**.

For example, a system only receives 20 commands/second, but the code waits to accumulate 500 commands. Without a flush timeout, the first request may have to wait a very long time even though Redis is idle.

A batching mechanism needs **two flush conditions**:

- Reaching the maximum number of commands, e.g., 64.
- Or reaching the maximum wait time, e.g., 2 ms.

These values are **illustrative numbers** and must be tuned according to SLA and workload.

### 6.1. Watch p99 Latency as Well

| Metric | Purpose |
| --- | --- |
| Operations/second | Throughput of Redis commands |
| End-to-end p50/p95/p99 | Actual API experience |
| Queue delay before flush | Time a request sits in the batch queue |
| In-flight commands | Load currently awaiting replies |
| Batch size / bytes | Workload size per flush |
| Redis CPU/memory | Capacity to absorb load |
| Connection pool wait | Time waiting for a connection |

If throughput increases 3x while p99 exceeds the deadline, the pipeline configuration may **fail product goals**.

## 7. Pipeline Is Not MULTI/EXEC

| Characteristic | **Pipeline** | **MULTI/EXEC** |
| --- | --- | --- |
| Goal | Avoid repeated RTT, increase throughput | Execute a transaction of QUEUED commands |
| Atomicity | None just from pipelining | EXEC executes commands sequentially per Redis semantics |
| Can other clients interleave commands? | Yes, between commands | No interleaving during the command sequence executed by EXEC |
| Error in one command | Other commands can still run | Runtime errors do not roll back successful commands either |
| Requires same connection | To preserve reply mapping and client state | To preserve transaction state |
| Retry after lost reply | May leave multiple commands uncertain | May not know whether EXEC already executed |

Example sent in a pipeline:

~~~redis
SET lab:p:counter 0
INCR lab:p:counter
GET lab:p:counter
~~~

Redis receives and processes them in order on that connection, but **another client can write to lab:p:counter between commands**. Pipelining does not create an atomic snapshot.

If optimistic locking logic is needed, use **WATCH/MULTI/EXEC**, a script, or an appropriate data model. Do not choose pipelining as a safeguard against lost updates.

### 7.1. Pipelining Can Be Combined with Transactions

You can send MULTI, the QUEUED commands, and EXEC without waiting for each individual reply. In that case:

- **MULTI/EXEC** provides transaction semantics.
- **Pipelining** reduces network overhead when sending the command sequence.

Combining them does not eliminate the risks of EXEC: if the connection drops after attempting to send EXEC and the client receives no reply, the execution state may be **unknown**.

## 8. Pipeline Differs from MGET, MSET, and Dedicated Batch Commands

If Redis already has an appropriate multi-key/multi-field command, consider it before building a pipeline of hundreds of separate commands.

### 8.1. MGET vs. Pipelining Multiple GETs

~~~redis
MGET profile:1:name profile:2:name profile:3:name
~~~

Comparison:

~~~text
Pipeline:
  GET profile:1:name
  GET profile:2:name
  GET profile:3:name

Single command:
  MGET profile:1:name profile:2:name profile:3:name
~~~

MGET has only one command dispatch and one combined result, reducing protocol overhead compared to multiple GETs. However, MGET suits **String keys**, not accessing arbitrary fields across different Hashes.

On Redis Cluster, **multi-key commands** usually carry a same-hash-slot constraint. Pipelining single-key GETs can span multiple slots if a **cluster-aware client** routes them to the right nodes.

### 8.2. MSET Differs from Pipelining SETs

~~~redis
MSET cache:user:1 Alice cache:user:2 Bob
~~~

MSET has the multi-key write semantics of a single Redis command. Pipelining multiple SETs **does not automatically carry the same atomicity** as MSET.

If each SET needs its own TTL, separate NX/XX conditions, or distributed keys, pipelining can be more flexible; key design and consistency must be weighed properly.

### 8.3. HMGET Across Multiple Hashes

If each user is a Hash, the application can pipeline:

~~~redis
HMGET user:1 name plan status
HMGET user:2 name plan status
HMGET user:3 name plan status
~~~

These are **three commands** sent consecutively without waiting for each reply. One HMGET applies to **one Hash**, so it fits when each record lives in a separate key.

Do not choose HGETALL if you only need 3 out of 40 fields and the excess payload increases network bytes.

## 9. RESP, Reply Ordering, and Per-Command Errors

Redis uses **RESP (Redis Serialization Protocol)**. On a normal connection, commands are received in order and replies correspond to those commands in that same order.

~~~text
Command 1: SET lab:p:counter 0
Command 2: INCR lab:p:counter
Command 3: GET lab:p:counter

Reply 1: OK
Reply 2: 1
Reply 3: "1"
~~~

This description assumes no concurrent operations by other clients on the key. With pipelining, command order on a single connection is preserved, but it does not stop other clients from interleaving commands.

### 9.1. WRONGTYPE Does Not Roll Back a Pipeline

Suppose:

~~~bash
redis-cli SET lab:p:counter 0
redis-cli LPUSH lab:p:list item
~~~

A pipeline sends:

~~~text
INCR lab:p:counter    -> 1
INCR lab:p:list       -> WRONGTYPE
GET lab:p:counter     -> "1"
~~~

Even though INCR on the List fails, the preceding INCR on the counter already executed and the subsequent GET can still return a result.

**Do not only check the number of enqueued commands.** The application must inspect **each command's reply or Future**, including Redis errors and timeouts.

### 9.2. RESP3 Push Notifications

Certain capabilities such as client-side caching/tracking or subscriptions can produce **push messages**. Drivers supporting RESP3 must separate push messages from normal command replies.

Do not write a custom parser for a connection with tracking and assume every incoming message is always the reply to the next command.

## 10. Head-of-Line Blocking

A pipeline might contain a very slow command:

~~~text
GET fast:1
EVAL script-costly ...
GET fast:2
GET fast:3
~~~

Subsequent commands may have to wait in the processing/reply-receiving order on the connection; therefore, GET p99 can degrade even though GET is lightweight.

### 10.1. Avoid Mixing Blocking Commands into Fast Pipelines

Commands such as:

~~~redis
BLPOP queue:jobs 0
XREAD BLOCK 5000 STREAMS stream:events $
~~~

can keep the connection in a blocked/waiting state. **Do not mix them with low-deadline GET/SET pipelines** on the same connection.

Use separate connections or pools for blocking workers, avoiding having a consumer hold a socket that serves HTTP APIs.

### 10.2. More Connections Do Not Create Unlimited CPU

Concurrency and pipelining can help hide RTT, but Redis is still constrained by CPU, memory bandwidth, the event loop, shards, and the network. Spinning up thousands of connections is no substitute for sensible batch design.

## 11. Batch Size, Client Buffers, and Backpressure

A client can send a huge number of commands before reading replies. Redis may have to hold data in the **output buffer**, while Java holds futures and results. If enqueuing is unbounded, RAM can grow and the network can saturate.

Symptoms:

- Redis memory or output buffer grows.
- Java heap/GC increases.
- Tail latency worsens despite high throughput.
- More socket timeouts or disconnects occur.
- A single failure leaves thousands of writes in an UNKNOWN state.

### 11.1. Multi-Dimensional Limits

| Threshold | Trial Example |
| --- | --- |
| Max commands/batch | 64–256 |
| Max bytes/batch | Determined by payload and RAM |
| Batch accumulation time | A few milliseconds per SLA |
| In-flight commands | A ceiling with backpressure |
| Concurrent batch workers | Sized to Redis CPU/connections |
| Timeout | Covers network, server, and reply handling |

These are **policy examples**, not limits recommended by Redis for every system.

### 11.2. Bounded Pipeline Flow

~~~text
repeat for each chunk (size <= maxBatch):
    acquire in-flight budget
    send commands without awaiting individually
    flush pending commands
    await and validate each reply
    release in-flight budget
~~~

When a producer pushes work faster than Redis can process it, you must **apply backpressure or rate limiting**, never letting queues grow without bound.

### 11.3. Larger Batches Are Not Always Better

Smaller batches can reduce tail latency, memory usage, and the blast radius of a single reconnect affecting too many commands. Benchmark multiple batch depths instead of copying a fixed number from an example.

## 12. When Should You Use Pipelining?

| Workload | Is Pipelining Suitable? | Reason |
| --- | --- | --- |
| Writing hundreds of independent cache keys | Often suitable | Reduces RTT waits |
| Reading multiple Hashes with HMGET | Often suitable | Each Hash needs its own command |
| Reading a few String keys in the same slot | Consider MGET first | A single command can be cheaper |
| One request reading only one key | Little benefit | No chain of RTT waits to eliminate |
| Updating multiple interdependent balances | Do not use pipelining for correctness | Needs transactions/idempotency |
| One heavy Lua script | Does not solve the bottleneck | Server execution still consumes CPU |
| Continuous XREADGROUP BLOCK | Dedicated connection | Command can block |
| Multiple keys across Redis Cluster | Conditional | Driver must route by hash slot |
| Hot data cacheable at the client | Consider client-side caching | Cache hits can skip Redis requests |

**The best-fit scenario** is many small, independent commands—or commands whose replies can each be checked individually—over a network path with noticeable RTT.

## 13. Benchmarking with redis-benchmark -P

Redis provides the **redis-benchmark** tool to test pipeline depth.

On a local/staging environment:

~~~bash
redis-benchmark -h 127.0.0.1 -p 6379 \
  -n 100000 -c 1 -P 1 -t set,get -q

redis-benchmark -h 127.0.0.1 -p 6379 \
  -n 100000 -c 1 -P 16 -t set,get -q

redis-benchmark -h 127.0.0.1 -p 6379 \
  -n 100000 -c 1 -P 64 -t set,get -q
~~~

Explanation:

- **-n 100000**: number of benchmark requests per tool semantics.
- **-c 1**: one concurrent client, making the effect of pipeline depth easy to see.
- **-P 1**: close to sequential request/reply behavior.
- **-P 16**, **-P 64**: test deeper pipelines.
- **-t set,get**: run only the SET and GET benchmarks.
- **-q**: quiet summary output.

Syntax/metrics can vary across redis-benchmark versions; run **redis-benchmark --help** if your installation differs.

**Do not run heavy load benchmarks against production.** The tests can create/overwrite keys and consume Redis resources.

### 13.1. Measure from the Right Network Path

On the application machine or a host with a production-like network path:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 PING
redis-cli -h 127.0.0.1 -p 6379 --latency
~~~

These commands illustrate local Redis. For real deployments, replace host/port and use appropriate authentication/TLS. **--latency** measures certain response characteristics and does not replace Java end-to-end metrics. Stop the continuous measurement with Ctrl+C.

### 13.2. Fair Comparisons

Keep constant:

1. Redis server, dataset, and value size.
2. Number of clients `-c`.
3. Total requests `-n`.
4. Network path and background load.
5. Command/reply sizes.
6. Warmup timing.
7. Timeout budget and iteration count.

Measure throughput alongside p95/p99 if the tool provides them. If throughput plateaus while p99 climbs, stop increasing pipeline depth.

### 13.3. Illustrative Table, Not Real Measurements

| Pipeline Depth | Assumed RTT | Assumed Throughput | Observation |
| ---: | ---: | ---: | --- |
| 1 | 2 ms | 450 ops/s | RTT dominates |
| 16 | 2 ms | 4,800 ops/s | Fewer RTT waits |
| 64 | 2 ms | 11,500 ops/s | CPU/network begin to matter |
| 512 | 2 ms | 12,000 ops/s | More RAM/latency for little extra throughput |

These figures are only for practicing trend analysis. Real measurements must be recorded from your actual environment; do not copy this table as a production benchmark.

## 14. Spring Data Redis: executePipelined

**StringRedisTemplate** can execute multiple commands in a pipeline callback. Example reading multiple String keys:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class BatchProfileReader {
    private final StringRedisTemplate redis;

    public BatchProfileReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public List<String> getNames(List<String> keys) {
        if (keys == null || keys.isEmpty()) {
            return List.of();
        }
        if (keys.size() > 100) {
            throw new IllegalArgumentException("Batch too large");
        }

        List<Object> replies = redis.executePipelined(
            (RedisCallback<Object>) connection -> {
                for (String key : keys) {
                    byte[] encoded =
                        redis.getStringSerializer().serialize(key);
                    connection.stringCommands().get(encoded);
                }
                return null;
            }
        );

        if (replies.size() != keys.size()) {
            throw new IllegalStateException("Unexpected result count");
        }

        List<String> values = new ArrayList<>(replies.size());
        for (Object value : replies) {
            values.add(value == null ? null : (String) value);
        }
        return values;
    }
}
~~~

**What the code means:**

- The callback sends the GETs without waiting for a normal synchronous result after each command.
- **executePipelined** collects replies after running the callback, per Spring Data Redis mechanics.
- The callback must return **null**; the pipeline results are in the returned list.
- StringRedisTemplate uses an appropriate String serializer. With a differently configured RedisTemplate, the reply type must be checked.
- GET on a non-existent key can return null; map results by **input key position**.
- The threshold of 100 is an illustrative application limit, not a Redis limit.

### 14.1. Do Not Write Logic Depending on GET Inside the Callback

Do not assume code like:

~~~text
pipeline:
    value = GET key
    if value == "ready":
        SET key next
~~~

has the synchronous GET value available immediately. When the next command must be computed from the previous command's reply, split into a read-then-decide phase, or use an appropriate script/transaction.

### 14.2. Batching Multiple HMGETs

You can send multiple HMGETs inside a pipeline callback to read selected fields from multiple Hashes. Each reply corresponds to the command sent and contains the fields in the requested order; on errors/nulls, do not shift the positions of the remaining replies.

## 15. Lettuce Async API and flushCommands

Lettuce supports async Redis commands. **Sending multiple async commands before awaiting the Futures** can already produce pipelining effects depending on how the driver handles I/O; disabling auto-flush is not strictly required for it to count as pipelining.

To illustrate a controlled batch:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

public final class LettuceBatchReader {

    public List<String> read(List<String> keys) throws Exception {
        if (keys == null || keys.isEmpty()) {
            return List.of();
        }
        if (keys.size() > 100) {
            throw new IllegalArgumentException("Batch too large");
        }

        RedisClient client =
            RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisAsyncCommands<String, String> cmd = connection.async();
            List<RedisFuture<String>> futures = new ArrayList<>();

            // Dedicated connection, not shared with other workflows.
            connection.setAutoFlushCommands(false);
            try {
                for (String key : keys) {
                    futures.add(cmd.get(key));
                }

                connection.flushCommands();

                List<String> values = new ArrayList<>();
                for (RedisFuture<String> future : futures) {
                    values.add(future.get(3, TimeUnit.SECONDS));
                }
                return values;
            } finally {
                connection.setAutoFlushCommands(true);
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

### 15.1. Important Constraints

- When **auto-flush = false**, commands may be held until **flushCommands()**.
- If you forget to flush, the Future can time out even when Redis is healthy.
- **Do not share a connection with auto-flush disabled across threads**; another task's commands may be held back unintentionally.
- If a batch times out or the connection errors, do not return a connection with an unclean state to the pool.
- The example code closes the connection after the batch for clarity; production should manage **RedisClient** and connection lifecycles efficiently, not create a new RedisClient per HTTP request.
- Do not treat an earlier command's Future completing as proof that all later commands have run.

### 15.2. Why Is a Synchronous Loop Not Like an Async Pipeline?

~~~java
for (String key : keys) {
    String value = connection.sync().get(key);
}
~~~

Synchronous calls in a loop typically wait for each command's reply. With async, if you enqueue all commands and then await them, multiple commands can be awaiting processing/responses concurrently.

## 16. Pipelining Writes: Network Errors and Retries

Write pipelines carry different risks from read-only pipelines.

~~~text
SET cache:1 value1
INCRBY metrics:orders 1
LPUSH queue:events event42
SET cache:2 value2
~~~

If the connection drops mid-batch:

- Some commands may have executed.
- Some commands may not have reached Redis yet.
- Some replies may have reached the client while the rest were lost.
- Pipelining does not roll back earlier commands.
- A command without a received reply **did not necessarily fail**.

### 16.1. Classifying Each Command's Reply

~~~text
CONFIRMED_SUCCESS
CONFIRMED_ERROR
UNKNOWN
~~~

**UNKNOWN** means there is not enough evidence to confirm whether the command ran or not.

| Command | Consequence If Resent |
| --- | --- |
| GET | Causes no write, though data may have changed |
| SET same key and value | Final state is usually the same; TTL and workflows need checking |
| SADD same member | Set does not gain duplicate members |
| INCRBY | Can increment again |
| LPUSH/RPUSH | Can insert duplicate elements |
| XADD key * | Can create a new entry |
| ZINCRBY | Can add score again |

### 16.2. Idempotency by Operation ID

If a batch contains non-idempotent operations, the application should carry an **operation ID** and have a dedup/idempotency handler or source of truth for reconciliation. Do not merely read a separate marker and retry scattered commands, as races and failures can occur between the marker and the effect.

If an HTTP request times out while Redis is still executing, retries at the gateway, service, and driver can cause the operation to be sent multiple times. Retries must be based on **business semantics**, not just exceptions.

## 17. Redis Cluster and Multi-Hash-Slot Pipelines

In Redis Cluster, each key belongs to a **hash slot**. A pipeline with multiple single-key commands targeting different slots:

~~~redis
GET user:1:name
GET user:2:name
GET user:3:name
~~~

may need to be sent to different primaries. A single connection to one node does not automatically execute all commands in other slots.

### 17.1. What Must a Cluster-Aware Client Do?

1. Determine the hash slot of each key.
2. Assign the command to the connection for the right node.
3. Pipeline per connection/node.
4. Handle MOVED/ASK, topology refresh, and reconnect.
5. Reassemble results into the logical list expected by the application.
6. Tolerate scenarios where one node errors while another node has already executed its commands.

Exact capabilities depend on Lettuce/Spring Data Redis or the Cluster driver in use. Do not assume every driver automatically reroutes a pipeline successfully across failovers.

### 17.2. Multi-Key Commands Differ from Single-Key Pipelines

Multi-key MGET/MSET and multi-key transactions on Cluster normally carry a **same hash slot** constraint. Pipelining multiple single-key GETs can span across nodes if the client is designed for it, but it **does not become a cross-slot transaction**.

Hash tag example:

~~~text
user:{tenant42}:1
user:{tenant42}:2
~~~

The same tag places both keys in the same slot, which can cause a hot shard. Do not force all data into a single slot just for pipeline convenience.

## 18. Client-Side Caching Differs from Pipelining

Within the same chapter, **pipelining** and **client-side caching** solve two different problems.

| Mechanism | Goal | Does Redis Receive Commands? |
| --- | --- | --- |
| Pipelining | Avoid waiting per RTT | **Yes**, every command is still sent |
| MGET/MSET | Reduce command count, group data | Yes, but fewer commands |
| Client-side caching | Answer immediately from a cache near Java | **No** if a cache hit is used |
| Connection pooling | Avoid recreating connections repeatedly | Commands are still sent |

Redis provides **CLIENT TRACKING** in supported versions to deliver invalidation notifications for client-side caching. Client caching must handle invalidation, lifetimes, reconnects, and the consistency contract.

A pipeline of 100 GETs still sends 100 GETs to Redis. A client cache with a 100% cache hit rate can avoid those GETs entirely, but carries the risk of stale data if invalidations are missed or misdesigned.

### 18.1. Both Can Be Combined

An API can:

1. Look up the local cache.
2. Collect cache misses.
3. Batch misses with MGET or pipelined GETs.
4. Receive replies and update the local cache.
5. Handle invalidation/tracking so data does not go stale beyond acceptable bounds.

Do not use client-side caching for security data or highly sensitive balances solely because benchmarks show fewer RTTs. Define **read-your-writes** and freshness requirements first.

## 19. Runbook When a Pipeline Is Not as Fast as Expected

### 19.1. Measure from the Application Side

- Is Redis in the same zone/region as Java?
- What is the actual RTT from the exact pod/VM?
- Are there TLS proxies, packet loss, NAT, or network congestion?
- Is the code waiting for each sync GET/SET in a loop?
- Are appropriate bulk commands being used?
- Are batch queue delay and flush timeout too high?

### 19.2. Measure Redis

~~~bash
redis-cli INFO clients
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
~~~

**SLOWLOG does not measure full network latency**, so having few entries in SLOWLOG does not prove the application isn't slow due to round trips or the connection pool.

### 19.3. Observe Output Buffers and Memory

For deep pipelines, inspect connection counts, pending requests, Java-side memory, output buffers, and network replies. The server may have to hold many replies while the client has not read them yet; do not treat rising RAM as harmless just because Redis is processing commands quickly.

### 19.4. Do Not Blindly Increase Batch Size

If increasing depth 64 → 256 → 1024 barely increases throughput while p99, heap, and timeouts jump sharply, choose a smaller depth. Benchmark on a production-like workload rather than only tiny SET/GET keys on localhost.

## 20. Case Study: Reading 1,000 User Profiles

An API needs to return name, plan, and status for 1,000 user IDs. Each user is stored as a Redis Hash.

### 20.1. Sequential Calling Approach

~~~text
for each user:
    HMGET user:<id> name plan status
    wait response
~~~

With a 2 ms RTT, 1,000 network waits can dominate the total time.

### 20.2. Chunked Pipeline Design

~~~text
validate 1000 user IDs
split into chunks of at most 100

for each chunk:
    enqueue HMGET for each user
    flush commands
    await and check all replies
    map replies by original user ID

return DTO list
~~~

Cases to handle:

- Non-existent key: null fields per contract.
- Hash missing plan/status: return null/default intentionally.
- One command errors: do not mix up another user's reply.
- A GET batch times out: reads can be retried if changing data is acceptable.
- Multi-slot Redis Cluster: cluster-aware routing.
- HTTP deadline: bound total latency and in-flight commands.
- Invalid user ID: validate namespace so unauthorized keys are not read.

### 20.3. Optimize for Real Data

If only one String field is needed across many keys in the same slot, **MGET** can be more effective. If most user profiles are read frequently and rarely change, you can test client-side caching. If the data is highly sensitive and constantly changing, a local cache may not be appropriate.

A good solution balances **throughput, latency, correctness, memory, and security**.

## 21. Lab Exercises

Use local/staging Redis with the prefix **lab:p:**. Do not run heavy redis-benchmark loads or fault injection on production.

### Exercise 1 — Calculate RTT Time

Suppose 500 GETs, RTT 3 ms, each GET takes 0.05 ms on Redis:

\[
T_{\mathrm{seq}}\approx500(3+0.05)=1525\text{ ms}
\]

If split into batches of 50:

\[
T_{\mathrm{pipe}}\approx10(3)+500(0.05)=55\text{ ms}
\]

List the costs omitted in the second calculation.

### Exercise 2 — Benchmark -P

~~~bash
redis-benchmark -n 100000 -c 1 -P 1 -t set,get -q
redis-benchmark -n 100000 -c 1 -P 16 -t set,get -q
redis-benchmark -n 100000 -c 1 -P 64 -t set,get -q
~~~

Record throughput and, if the tool supports it, latency distribution. Run repeatedly on the same environment, avoiding treating illustrative figures from the lesson as real results.

### Exercise 3 — executePipelined

Create 100 String keys `lab:p:name:1` to `lab:p:name:100`, using Spring Data Redis `executePipelined`. Delete one key as a test and verify the null position in the result list.

### Exercise 4 — One Error Mid-Batch

~~~bash
redis-cli SET lab:p:counter 0
redis-cli LPUSH lab:p:list value
~~~

In a pipeline, try INCR counter, INCR list, GET counter. Observe the WRONGTYPE error and verify that counter incremented.

### Exercise 5 — Compare MGET with Pipelined GETs

Create 100 String keys in the same slot on Redis Cluster or on standalone Redis. Compare synchronous GET, pipelined GET, and MGET on throughput, latency, reply size, and memory.

### Exercise 6 — Test Multiple Batch Depths

Vary depth 1, 16, 64, 256. Measure p50/p95/p99, Java heap, and Redis CPU/output buffers. Find the point where increasing depth no longer meaningfully increases throughput.

### Exercise 7 — Lettuce Auto-Flush

Use the Java example in section 15 in a test environment. Try omitting `flushCommands` and letting the Future time out, then fix it. Explain why a connection with auto-flush disabled must not be shared.

### Exercise 8 — Pipelined Writes and Timeouts

Simulate a lost reply after a batch containing INCRBY and LPUSH. Explain why retrying the whole batch is dangerous and propose an operation ID/idempotency scheme.

### Exercise 9 — Redis Cluster

Use 100 keys across multiple slots and send GETs through a cluster-aware client. Observe how results are reassembled; describe expected behavior if a node reports MOVED/ASK or fails over.

### Exercise 10 — Cache Service Design

Suppose 50 Java pods, each serving 2,000 GET/second, average RTT 2 ms, and the API requires p99 under 30 ms. Propose batch size, flush deadline, max in-flight, per-node connections, client cache for hot keys, monitoring, and retry policy. Present how to verify before rollout.

### Self-Assessment Questions

1. How does RTT differ from bandwidth?
2. Why can Redis executing a GET fast still make a Java request slow?
3. How many replies does a synchronous loop of 1,000 GETs normally wait for?
4. Does pipelining reduce the number of commands the server processes or the number of waits?
5. Must pipelining pack all commands into a single TCP packet?
6. Does Redis send one reply for each pipelined GET?
7. Why is a pipeline not a transaction?
8. Does a WRONGTYPE error on one command roll back preceding commands in a pipeline?
9. How does MGET differ from pipelined GETs?
10. Why can an overly large batch worsen p99?
11. What problem do size-based and deadline-based flush conditions solve?
12. When is backpressure needed?
13. Why shouldn't you share a connection between BLPOP and pipelined GETs?
14. Where does Spring `executePipelined` return replies?
15. Can Lettuce async pipeline without disabling auto-flush?
16. When auto-flush is disabled, why is `flushCommands` needed?
17. What state can losing a connection after sending INCRBY create?
18. Why does retrying pipelined writes differ from retrying GETs?
19. How does Redis Cluster affect pipeline routing?
20. How does client-side caching differ from pipelining?
21. Can you rely on ops/sec alone to conclude p99 is good?
22. Which metrics help distinguish high RTT from saturated Redis CPU?
23. When should you choose HMGET + pipeline instead of sequential HGETALL?
24. Why is pipelining unsuitable on its own for ensuring correctness when transferring balances?
25. If MGET returns a very large payload, where can smaller pipelines have an advantage?

**Key Takeaway:** **Redis pipelining** reduces **repeated RTT** waiting time by allowing multiple commands to be sent before the client waits for replies. It **does not reduce command count, does not provide atomicity, and does not make heavy commands faster**. To apply it well, choose suitable workloads, benchmark batch depth, limit pending commands, inspect every reply, design safe retries, and distinguish pipelining from MGET, MULTI/EXEC, and client-side caching. On Java/Redis Cluster, network optimization is only valuable when correctness, RAM limits, and application p99 latency remain protected.
