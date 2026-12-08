# Slow Commands, Blocking Commands, and Their Impact on Other Connections in Redis

## 1. The Problem to Understand

Redis typically processes commands very quickly because data resides primarily in memory and the command execution path is heavily optimized. However, **one long-running command can increase latency across many other connections**, even connections merely sending `GET` or `PING`. Conversely, a connection waiting via `BLPOP` or `XREAD BLOCK` does not mean all of Redis stops serving requests.

In Redis architecture, three concepts must be kept separate:

1. **Slow command:** Redis is actively executing a CPU-intensive operation, scanning many elements, or processing a large payload. During that time, other commands must wait their turn to execute.
2. **Intentional waiting command (blocking command):** Redis records that a client is waiting for data, an acknowledgment, or a timeout, and continues processing other clients. The waiting connection does not receive a reply yet, but the command execution loop is not stalled solely by that wait.
3. **Application-side waiting:** A request has not yet obtained a connection from the pool, the network is slow, or an application thread is blocked on a synchronous call. This can happen even when Redis has zero slow commands.

**Learning outcome:** After this lesson, you will be able to explain *head-of-line blocking* in Redis, distinguish server-wide slowness from per-connection blocking, read diagnostic metrics, and design safe mitigations in Java applications.

## 2. Why Can One Command Affect Many Connections?

### 2.1. Command Execution Path and Queuing

In a standard Redis configuration, executing commands against data structures occurs primarily sequentially on the main thread. Redis uses an event loop to monitor sockets and dispatch work. Some versions support I/O threads for network reads/writes and several background tasks such as persistence or memory reclamation; that **does not turn ordinary command operations into parallel computations across multiple cores**.

```mermaid
flowchart TD
    A[Client A: 120 ms command] --> Q[Event loop / command execution thread]
    B[Client B: GET] --> Q
    C[Client C: PING] --> Q
    D[Client D: SET] --> Q
    Q --> E[Execute sequentially]
    E --> F[Return result to each client]
```

Suppose Client A starts a command taking **120 ms**. If Client B's `GET` arrives right after A begins, B may have to wait nearly 120 ms before executing, even though `GET` itself takes only a tiny amount of time. If many connections submit commands while A is running, latency rises across the board. This is **head-of-line blocking** on the command execution thread.

Note: 120 ms is an illustrative number, not a fixed threshold. Actual latency also depends on request arrival timing, CPU load, queued command count, and network paths.

### 2.2. Execution Time Differs from Response Time

Latency observed by an application can consist of:

```text
Application-side time
  = waiting to borrow a connection from the pool
  + sending data over the network
  + waiting for prior commands to finish on Redis
  + command execution time
  + transferring the reply over the network
  + processing the result on the client
```

Therefore, a request taking 300 ms does not prove Redis spent 300 ms **executing that specific command**. It may have waited behind another client's command, waited for a pool connection, or received a huge reply. Separating these components is essential for interpreting `SLOWLOG` accurately.

## 3. Identifying Slow-Executing Commands

### 3.1. Complexity and Data Size

Redis offers `O(1)` and `O(log N)` commands, but also many commands that traverse the entire keyspace or every element of a key. As data grows, processing time can increase substantially.

| Command or Usage | Potential Slowdown Cause | Generally Better Approach |
|---|---|---|
| `KEYS pattern` | Scans the entire keyspace; O(N) in key count | `SCAN` in batches when enumeration is needed |
| `HGETALL big-hash` | Iterates and returns all fields/values | `HGET` specific fields or `HSCAN` |
| `SMEMBERS big-set` | Returns every member of a set | `SISMEMBER` for membership checks; `SSCAN` for iteration |
| `LRANGE list 0 -1` | Builds and returns every element in a list | Split into small `LRANGE start stop` slices |
| `ZRANGE big-zset 0 -1` | Returns all selected elements | Paginate with explicit bounds; design bounded query ranges |
| `SUNION`, `SINTER` on large sets | Traverses many members and computes set operations | Re-examine data sizes, query model, or batch processing |
| `SORT` on large data | Sorts many elements, potentially allocating temporary memory | Consider a sorted set or maintain desired order at write time |
| `DEL` on a very large key | Can spend time freeing many sub-allocations | Consider `UNLINK` to offload eligible memory reclamation to the background |
| `EVAL`, `EVALSHA`, Redis Functions | Looping logic or accessing too many elements in one call | Shorten logic; split into batches when end-to-end atomicity is not required |

Algorithmic complexity is a **signal to inspect, not a standalone conclusion about latency**. An `HGETALL` on a hash with a few fields can be very fast; the same command on a hash with hundreds of thousands of fields can cause serious problems. Evaluate based on data size, commands per second, and your system's latency targets.

### 3.2. Big Keys and Large Replies

A *big key* does not necessarily mean a key with a long name: it can be a very large string, a hash with too many fields, a long list, a set with very many members, or a large sorted set. Big keys increase read, write, deletion, network transfer, and persistence costs.

A large reply can slow down the client side even when the command execution time recorded by `SLOWLOG` is not very high; `SLOWLOG` does not include network I/O time to send the reply. Constructing the reply payload can still consume CPU inside Redis.

Some read-only commands to inspect a **known key** in a permitted observation environment:

```redis
TYPE order:items
HLEN order:items
MEMORY USAGE order:items

TYPE job:queue
LLEN job:queue
```

Inspection commands also carry cost, especially on large keys or when sampling memory; use them selectively rather than continuously scanning every key on a system under load.

### 3.3. Impact of Transactions, Scripts, and System Tasks

- A block of commands in `MULTI`/`EXEC` runs back-to-back due to transaction atomicity. If the block takes long to process, other clients must wait for that execution.
- Lua scripts (`EVAL`, `EVALSHA`) and Redis Functions run atomically with respect to other commands. Large loops or touching too many elements inside a script can increase latency server-wide. Do not rely on a client-side timeout to assume a script stopped: a client timeout does not cancel an already-running command inside Redis.
- `SAVE` creates a snapshot synchronously and can stall the server while running; in operational practice, background mechanisms such as `BGSAVE` are normally preferred when appropriate.
- Even when persistence runs in the background, events such as `fork`, memory pressure, page faults, AOF/fsync, mass key deletion/expiration, or CPU contention can still cause latency spikes. These causes require system metrics and latency monitoring, because they may not appear as a slow command in `SLOWLOG`.

## 4. A "Blocking Command" Does Not Lock All of Redis

### 4.1. How Does Redis Handle Waiting Connections?

Some commands are designed to wait when data is not yet available. For example:

```redis
BLPOP queue:email 5
XREAD BLOCK 5000 STREAMS stream:events $
```

- `BLPOP queue:email 5` waits up to **5 seconds** to pop an element from the left of the list; if the timeout expires with no data, it returns nil.
- `XREAD BLOCK 5000 ...` waits up to **5,000 milliseconds** for new entries; if none arrive before timeout, it returns nil. The `$` ID should only be used intentionally when starting to read new entries, as it can skip existing entries.

If the condition is not yet met, Redis marks **that specific client** as blocked, places it in a wait structure, and continues executing commands from other clients. When data arrives, Redis wakes the appropriate client to complete the operation. No `BLPOP` command busy-spins the CPU for 5 seconds waiting for data.

```mermaid
sequenceDiagram
    participant W as Client A (worker)
    participant R as Redis
    participant B as Client B (API)
    W->>R: BLPOP queue:email 5
    Note over R,W: A waits for data; Redis still serves other clients
    B->>R: PING
    R-->>B: PONG
    B->>R: LPUSH queue:email job-42
    R-->>B: Current item count
    R-->>W: queue:email, job-42
```

Commands with similar waiting semantics include `BRPOP`, `BLMOVE`, `BZPOPMIN`, `BZPOPMAX`, `BLMPOP`, `BZMPOP`, `XREAD BLOCK`, and `XREADGROUP BLOCK`. `WAIT` and `WAITAOF` (where supported by the Redis version) can also cause the **calling connection** to wait for acknowledgments or timeout while Redis continues serving other connections. Exact behavior and availability depend on the Redis version.

**Distinguish timeout units:** `BLPOP` wait duration uses **seconds**, whereas the `BLOCK` argument of `XREAD`/`XREADGROUP` uses **milliseconds**. Passing `0` to these blocking commands typically means waiting indefinitely; you must explicitly design how workers shut down in production.

### 4.2. Comparison Table of Two Types of "Blocking"

| Scenario | Is the Command Execution Thread Held? | Primary Impact |
|---|---|---|
| `EVAL` iterating over massive data for 400 ms | Yes, for the duration of script execution | Other clients wait their turn; tail latency spikes |
| `KEYS *` scanning a large keyspace | Yes, during the scan | Other operations are delayed |
| `BLPOP queue:email 5` on an empty queue | No, Redis puts the client into a wait state | Only the connection calling `BLPOP` has not returned yet |
| `XREADGROUP ... BLOCK 5000` with no entries | No, client awaits matching entries | Holds one read request on that consumer's connection |
| Java call waiting to borrow a connection from a pool | Not necessarily | Application thread/request waits on pool, may time out |

### 4.3. When Blocking Commands Slow Down the Application Even While Redis Is Healthy

Suppose a Java API and background workers share a single pool of only 8 connections. Eight workers call `BLPOP` with very long timeouts and occupy all eight connections. An API thread needing `GET session:123` cannot obtain a free connection; the request may time out even though Redis responds immediately to any client **with its own connection**.

This is **application-side connection pool exhaustion**, not global Redis blocking.

Commonly used setup patterns:

- Dedicate separate connections or a separate pool for workers using blocking commands; keep another pool for regular API traffic.
- Bound consumer count and size pools accordingly; monitor active borrowed connections and pool wait times.
- Use finite timeouts and clean worker shutdown procedures; pay attention to retry loops and network error handling.
- For workflows needing processing state and completion acknowledgment, consider Redis Streams with consumer groups (`XREADGROUP`, `XACK`) instead of assuming popping from a list guarantees successful processing.

Java example using Jedis with a **dedicated worker pool** (assuming `blockingPool` is pre-configured):

```java
// Runs in a worker, without occupying connections serving HTTP requests.
try (Jedis jedis = blockingPool.getResource()) {
    // Jedis accepts timeout in seconds; returns null if wait times out.
    List<String> item = jedis.blpop(5, "queue:email");
    if (item != null) {
        String queueName = item.get(0);
        String payload = item.get(1);
        processJob(queueName, payload);
    }
}
```

This snippet illustrates pool usage; error handling and job acknowledgment must be added for production systems. With a plain list pop, the element has already left the queue before `processJob` finishes; if the worker crashes, the job can be lost. Depending on requirements, use a reliable queue pattern or Streams with acknowledgments.

## 5. Diagnosing Slow Commands and Latency

### 5.1. Interpreting `SLOWLOG` Accurately

`SLOWLOG` records commands whose **Redis-side execution duration** exceeds a configured threshold. Both the threshold and durations in the slow log are in **microseconds (µs)**; the slow log excludes socket wait time and network reply transmission.

```redis
CONFIG GET slowlog-log-slower-than
CONFIG GET slowlog-max-len
SLOWLOG LEN
SLOWLOG GET 10
```

For example, a threshold of `10000` corresponds to **10 ms**, not 10,000 ms. `SLOWLOG GET` returns entries containing an ID, timestamp, execution duration, command, and (depending on version) client info. Argument contents in the log may be truncated to limit size.

Only modify `slowlog-log-slower-than` or `slowlog-max-len` when authorized and after evaluating load and configuration policies. A value of `0` logs every command, adding observation overhead; `-1` disables slow logging. `SLOWLOG RESET` clears existing history, so avoid running it during an investigation before preserving needed evidence.

**Crucial limitation:** If an application call takes 200 ms yet `SLOWLOG` shows only 1 ms commands, you cannot conclude Redis is uninvolved. The request may have queued **before execution began**, or lost time in networking, pooling, I/O, reply transfer, or the OS.

### 5.2. Combining Server and Client Metrics

```redis
INFO clients
INFO commandstats
INFO stats
INFO persistence
CLIENT LIST
```

Observe metrics across the exact time window when latency spiked:

| Source | Metric / Signal | Question to Answer |
|---|---|---|
| `INFO commandstats` | `calls`, `usec`, `usec_per_call` per `cmdstat_*` | Which command types are consuming total execution time? |
| `INFO clients` | `connected_clients`, `blocked_clients` | How many connections exist; how many clients are intentionally waiting on blocking commands? |
| `CLIENT LIST` | `cmd`, `flags`, connection age, buffers | Which clients are waiting; are any clients reading replies slowly? |
| `INFO stats` | throughput, `evicted_keys`, `expired_keys` | Is there a sudden load spike, eviction, or mass key expiration? |
| `INFO persistence` | RDB/AOF status | Does latency coincide with persistence operations? |
| OS / infrastructure | CPU, memory pressure, I/O, network | Is there an infrastructure bottleneck beneath Redis? |
| Java application | pool wait time, timeouts, p95/p99, busy connections | Is the delay before sending, during command call, or after receiving the reply? |

Note: a high `blocked_clients` count **is not automatically an alarm**. A system with many consumers waiting on `XREADGROUP BLOCK` can be completely healthy. Correlate it with connection purpose, latency of other commands, client limits, and pool health. `CLIENT LIST` can return large output and requires appropriate permissions; avoid polling it frequently when connection counts are very high.

### 5.3. Observing Latency Spikes

Redis provides latency diagnostic tools, for example:

```redis
CONFIG GET latency-monitor-threshold
LATENCY LATEST
LATENCY DOCTOR
```

The traditional latency monitor only captures events when `latency-monitor-threshold` is enabled (unit: **milliseconds**); the default may be `0` (disabled). `LATENCY DOCTOR` is helpful once event data has been collected. You can also run `redis-cli --latency` to measure round-trip latency from a client host and compare it with application metrics. This round trip includes networking and queuing, so it is not equivalent to command execution time.

Do not use `MONITOR` as a continuous monitoring tool in production: it can add substantial overhead and may expose sensitive command data. If needed for targeted investigation, enable it only within a controlled scope, duration, and environment.

## 6. Root-Cause Mitigations

### 6.1. Replace Whole-Collection Operations with Batched Operations

Instead of scanning the entire keyspace in one command:

```redis
# Avoid on a large keyspace serving production:
KEYS cache:product:*

# Returns a cursor and a batch of keys to continue iterating:
SCAN 0 MATCH cache:product:* COUNT 100
```

Repeat `SCAN` with the returned cursor until the cursor becomes `0`. `COUNT 100` is only a **work hint**, not a guarantee of returning exactly 100 keys or a hard runtime cap. `SCAN`/`HSCAN`/`SSCAN`/`ZSCAN` may return duplicates, and concurrent mutations during iteration mean they do not produce a consistent snapshot. Callers must handle duplicates and tolerate incremental traversal semantics.

For large replies, fetch only needed fields/ranges, bound page sizes, and enforce sensible collection limits by design. Total work may still be O(N), but batching gives Redis opportunities to serve other connections between small commands.

### 6.2. Avoid Synchronous Deallocation of Huge Objects When Possible

```redis
# DEL can incur memory-freeing cost directly on the command execution path:
DEL cache:large-object

# UNLINK removes the key from the keyspace and defers eligible memory freeing to background:
UNLINK cache:large-object
```

`UNLINK` typically reduces blocking time caused by freeing large values, though it does not mean everything happens instantaneously or that CPU/memory costs vanish. When deleting many keys, still batch and rate-limit operations; do not run both example commands above on the same key to benchmark performance, because after the first command the key no longer exists.

### 6.3. Shorten Atomic Work

If a Lua script processes hundreds of thousands of elements, inspect which parts genuinely require atomicity. You can redesign the data structure, move heavy processing to the application, or break work into multiple short calls **when relaxed atomicity and concurrency semantics are acceptable**. Similarly, avoid transactions holding excessive commands; pipelining cuts round trips, yet oversized pipelines can also create noticeable load and buffer pressure.

### 6.4. Manage Load and Connection Boundaries

- Separate pools for blocking operations from pools for regular requests; measure connection pool wait time.
- Bound data size and element counts per key through retention/TTL policies and sound key modeling.
- Avoid expiring massive numbers of keys at the exact same instant if TTL jitter/distribution is feasible; monitor evictions and expirations.
- Track both **p95/p99 latency** and throughput; healthy averages can hide prolonged stalls.
- Check background tasks, host resources, and load distribution before prematurely blaming a single command.

## 7. Two Hands-On Scenarios

### Scenario A: `BLPOP` Is Waiting While `PING` Still Runs

Run in a Redis instance **dedicated to learning**, using two `redis-cli` windows and a dedicated queue `lesson:arch005:queue`.

**Window A:**

```redis
BLPOP lesson:arch005:queue 10
```

When the queue is empty, A waits up to 10 seconds. While A is still waiting, run in **Window B**:

```redis
PING
LPUSH lesson:arch005:queue job-42
```

Expected observations:

1. `PING` in B returns `PONG` as soon as Redis can serve it, even though A has not received a result yet.
2. `LPUSH` wakes A; A receives the list name and element `job-42`.
3. If A times out before B runs `LPUSH`, A receives nil. In that case, the newly pushed element remains in the list for the next read.

To view state while A is waiting, run `INFO clients` in B to observe `blocked_clients`. This counter also includes any other blocking clients if the environment is shared.

### Scenario B: Slow `GET` Requests Alongside an Expensive Command

Suppose two graphs correlate at the same time: `SLOWLOG` shows `HGETALL` commands on a huge hash, while the API reports a sharp p99 spike for simple `GET` requests. You can investigate in sequence:

1. Correlate timestamps, durations in `SLOWLOG`, `INFO commandstats`, and API latency distribution. Time correlation alone is not yet proof of causation.
2. Use `HLEN` and reply sizes to assess whether the hash is oversized for query needs; verify whether a client is requesting the entire dataset.
3. Try fetching only required fields with `HGET`, or splitting data and using `HSCAN` when iteration is necessary, in a test environment with comparable data volume.
4. Re-measure p95/p99 and network bytes transferred. Expected outcome: wait stalls caused by `HGETALL` drop, while avoiding oversized replies.

If `SLOWLOG` shows no slow commands yet requests remain slow, pivot the investigation toward connection pools, networking, latency events, persistence activity, or infrastructure. Do not reflexively assume every latency issue is solved with `SCAN`.

## 8. Quick Troubleshooting Flow During Incidents

```mermaid
flowchart TD
    A[API or Redis p99 increases] --> B{Does SLOWLOG show slow commands?}
    B -- Yes --> C[Identify command type, key size, and frequency]
    C --> D[Reduce per-command cost, bound data, batch work]
    B -- Unclear / No --> E{Are clients waiting on pool or blocking commands?}
    E -- Yes --> F[Cross-check INFO clients and pool metrics; isolate pools, tune timeouts]
    E -- No --> G[Inspect latency events, network, I/O, CPU, persistence]
    D --> H[Re-measure p95/p99 and throughput]
    F --> H
    G --> H
```

A useful diagnosis must pinpoint **where the wait occurs**, **which clients are affected**, and **which change reduces latency upon re-measurement**. `KEYS`, long scripts, or deleting big keys can slow down connections collectively; `BLPOP` and `XREAD BLOCK` primarily hold the calling connection in a wait state. Understanding this boundary precisely helps keep Redis and Java connection pools stable as client counts grow.

## 9. Self-Check Questions

1. An API reports `GET` taking 250 ms, yet `SLOWLOG` records no slow `GET`. Name at least three other components that could inflate response time.
2. Why are 100 workers waiting on `XREADGROUP BLOCK` insufficient proof that Redis is overloaded? Which metrics help verify?
3. When replacing `KEYS` with `SCAN`, what improves, and what limitations remain regarding duplicates, consistency, and total work?
4. Why shouldn't a transaction or Lua script be split into batches if business logic requires all mutations to be atomic?
5. If eight `BLPOP` workers are waiting simultaneously and the Redis pool has exactly eight connections, why can an API `GET` time out even though the server is healthy? Propose how to isolate connection pools.

**Takeaway:** Slowness on the **Redis command execution thread**, waiting for **data on a single connection**, and waiting for a **connection in the application** are three distinct problems. Both measurements and fixes must target the exact layer where latency originates.
