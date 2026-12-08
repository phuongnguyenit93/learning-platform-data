# Persistent Connections, Pipelining, and Resource Management in Redis

> **Chapter:** Protocols and Connections  
> **Scope:** Redis Open Source, the RESP protocol over TCP/TLS, how Java applications manage Redis connections using Jedis or Lettuce, pipelining techniques, and client/server resource limits.

Redis frequently sits on high-frequency hot paths: reading cache keys, looking up Hashes, updating Sorted Sets, popping from Lists/Streams, or handling TTLs. When a command takes very little processing time in Redis itself, **repeatedly creating new connections**, **waiting per network round trip**, **piling too many commands into queues**, or **holding connections improperly** can become the primary driver of higher latency. Connection design is therefore part of performance and reliability engineering alongside data structure selection and command complexity.

After this lesson, you will be able to:

- Explain why applications should reuse TCP/TLS connections to Redis and when dedicated connections are required.
- Distinguish **persistent connections**, **pipelining**, **multiplexing**, **batch commands**, **transactions**, and **pooling**.
- Use request queues and reply sizes to explain why oversized pipelines can cause overload.
- Choose Jedis or Lettuce usage patterns appropriate for high concurrency, blocking commands, and session-stateful operations.
- Identify Redis/client metrics to monitor and troubleshoot timeouts, excessive connections, or buffer congestion.

## 1. Model of a Redis request traveling across the network

Over a standard TCP connection, the client encodes a command into a **RESP** (Redis Serialization Protocol) frame, sends it to Redis, and reads the reply frame. A single query can be visualized as:

```mermaid
sequenceDiagram
    participant App as Java Application
    participant Net as TCP/TLS
    participant Redis as Redis server
    App->>Net: Send RESP request (GET key)
    Net->>Redis: Command bytes
    Redis->>Redis: Process GET
    Redis-->>Net: RESP reply
    Net-->>App: Decode value / error
```

Along this path there are at least three costs:

1. **Connection and session initialization:** establishing TCP, TLS handshake if enabled, initializing codecs, and running authentication/client setup (`AUTH`, `HELLO`, `SELECT` if needed). These costs occur when opening a connection, making them unsuitable to repeat per command.
2. **Request round trip:** the time for a command to travel to the server and the reply to return, including queuing and handling on both sides.
3. **Data volume and work:** command count, command complexity, payload size, and how quickly the client reads/decodes replies.

A qualitative model:

```text
T_total ≈ T_connect
        + T_network_wait
        + T_queue_and_execution
        + T_transfer_and_reply_decode
```

This is not a strict predictive formula, because phases can overlap when pipelining and asynchronous I/O are active. Still, it shows that optimizing `GET` down from tens of microseconds may barely improve an endpoint spending hundreds of milliseconds opening connections or waiting on hundreds of sequential round trips.

Redis executes the logic of most commands on a main processing thread, although I/O and certain background tasks can use additional threads depending on version. Therefore, **more connections or pipelining do not turn Redis into an infinitely parallel command executor**; they mainly help utilize the network efficiently and coordinate work.

## 2. Persistent connection: open once, reuse across many commands

A **persistent connection** is a connection kept open after receiving a reply so it can be reused for subsequent commands. A single TCP socket can carry thousands or millions of commands over an application's lifetime as long as both sides and network infrastructure keep the connection alive.

Comparing the two approaches:

| Opening/closing TCP per operation | Reusing a connection |
| --- | --- |
| `connect → AUTH → GET → close`, repeated every time | `connect → AUTH → GET → SET → HGET → ... → close` |
| Pays TCP/TLS handshakes and auth every time | Pays initialization cost far less frequently |
| Increases short-lived connections and OS socket churn | Less churn; requires monitoring health and lifecycle |
| Easily hides design flaws under light load testing | Can achieve better throughput with proper concurrency handling |

Keeping a connection alive does not mean forcing **every** kind of operation onto the same socket. Some operations need dedicated connections: blocking commands (`BLPOP`, `XREAD BLOCK`), Pub/Sub, transactions or `WATCH` carrying session state, and certain client-tracking mechanisms; exact organization depends on the Redis client library.

### 2.1. Why not create a Redis connection on every HTTP request?

Suppose an API serves 1,000 requests/second and each request creates a Redis connection. Beyond the Redis commands themselves, you generate 1,000 TCP/TLS setups, authentications, resource allocations, and socket teardowns every second. Increasing connection count also shifts file-descriptor and memory management burdens onto Redis and the OS.

In a Java service, **initialize the client at application startup**, then reuse thread-safe connections or use a connection pool depending on the driver and feature. Close resources cleanly on application shutdown rather than mechanically closing active connections after each command.

### 2.2. Long-lived connections are not guaranteed to stay healthy forever

A TCP connection can drop due to a Redis restart, failover, firewall/NAT state expiration, network glitches, idle timeout, proxies, or load balancers. An old socket sitting in a pool is not guaranteed to remain usable.

Related parameters and safeguards:

| Mechanism | Effect | What to understand |
| --- | --- | --- |
| TCP keepalive (`tcp-keepalive`) | Uses OS keepalive probes to detect dead peers and help keep network paths alive | Differs from a Redis command timeout |
| Redis idle timeout (`timeout`) | May close idle normal clients exceeding the configured duration; `0` typically disables this timeout policy | Not a timeout for a slow command |
| Connect timeout | Caps socket establishment time on the client side | Does not govern command execution time after connecting |
| Command timeout | Caps how long the application waits for a reply | Timeout does not prove Redis did not execute the command |
| Auto-reconnect | Establishes a new connection after disruption | Does not automatically resolve exact-execution semantics of in-flight commands |
| Pool validation / idle eviction | Discards broken or stale connections from the pool | Incurs validation overhead; tune based on real workload |

For cached keys with TTL, **key TTL** (`EXPIRE`, `SET ... EX`) is completely independent of TCP connection lifetime. Keeping a connection open does not extend data TTL; key expiration does not close the connection either.

## 3. Pipelining: sending multiple commands without waiting for each reply

In sequential request–response mode, a client does:

```text
SET user:17:name An  ── send → wait for OK
GET user:17:name     ── send → wait for An
TTL user:17:name     ── send → wait for TTL value
```

Each wait can cost nearly one full network round trip. With **pipelining**, the client sends multiple requests back-to-back on a connection without waiting for the previous request's reply:

```mermaid
sequenceDiagram
    participant App as Client
    participant Redis as Redis
    Note over App,Redis: Sequential send-and-wait
    App->>Redis: SET a 1
    Redis-->>App: OK
    App->>Redis: GET a
    Redis-->>App: "1"
    App->>Redis: INCR count
    Redis-->>App: 1
    Note over App,Redis: Pipelining on a single connection
    App->>Redis: SET a 1
    App->>Redis: GET a
    App->>Redis: INCR count
    Redis-->>App: OK
    Redis-->>App: "1"
    Redis-->>App: 2
```

In the pipeline example, Redis still executes each command and returns **one corresponding reply per command**. For normal request–response commands, replies appear in the exact order commands were sent on that connection. The client must preserve command-to-reply matching; Redis client libraries normally handle this.

### 3.1. Why is pipelining beneficial?

Suppose you have `100` independent operations with an average network round trip of `2 ms`. Waiting sequentially for each reply costs **in network waiting alone** roughly `100 × 2 = 200 ms` in a simplified model. If sent in `10` batches of `10` commands each before waiting for replies, the number of network wait cycles drops to around `10`, giving roughly `20 ms` of wait time.

This is an **idealized illustration**, not a benchmark: execution time for 100 commands, send/receive speeds, server load, TCP/TLS, reply sizes, driver flush behavior, and concurrency all change actual numbers. Pipelining reduces round-trip overhead across multiple commands; it **does not change Big-O complexity or make an individual slow command fast**.

### 3.2. A pipeline is not a transaction

Very important distinctions:

| Invocation style | Primary goal | Properties to remember |
| --- | --- | --- |
| Sequential | Simple programming, step-by-step data dependencies | May pay one round trip per command |
| **Pipeline** | Reduce wait time and protocol overhead | Does not guarantee atomicity; commands from other clients can interleave |
| `MGET`, `MSET`, multi-argument single commands | Group work via specialized Redis commands | Single command, though limited by data type and use case |
| `MULTI` / `EXEC` | Execute a group of commands inside a Redis transaction | Commands execute sequentially without interleaving from other clients at `EXEC`; Redis does not provide general rollback on runtime errors |
| Lua script / Redis Function | Execute cohesive server-side logic | Must generally be kept short to avoid blocking other clients |

For example, `HSET cache:17 value x` followed by `EXPIRE cache:17 60` sent in a pipeline still carries a window of risk where one command succeeds while the rest fail due to a network or process crash. If the goal is merely setting TTL on a String, the single command `SET cache:17 x EX 60` expresses the intent clearly and avoids split operations. When multiple operations require atomicity, evaluate transactions or scripts along with their failure models.

### 3.3. Is a bigger pipeline always better?

No. Redis reads commands and generates replies; while the client has not yet consumed them, replies accumulate in the client's **output buffer** on the server. Meanwhile, the application holds command queues, callbacks, futures, and unprocessed reply data. A batch containing hundreds of thousands of `HGETALL` or `LRANGE` calls on large collections can generate massive data volume even though it reduces round trips.

Design **bounded batches**, such as tens to hundreds of commands, and measure; suitable numbers depend on payload size, p99, CPU, network, and memory. For batches with large replies, shrink batch sizes or use pagination/bounded read commands. If processing millions of keys, combine controlled `SCAN`/`HSCAN`/`SSCAN`/`ZSCAN` iterations with streaming batch processing; `COUNT` on scan commands is a hint, not a guaranteed reply size.

## 4. Multiplexing and concurrency on a single connection

**Multiplexing** in asynchronous Redis clients usually means **multiple concurrent logical operations share a single TCP connection**, rather than opening a separate socket per operation. The client writes requests onto the shared connection and matches replies back to the right `Future`/callback.

```text
Thread A: GET user:17 ─┐
Thread B: HGET cart:9 ─┼─► single TCP connection ─► Redis
Thread C: INCR hits  ─┘           │
                                  └─► Match responses → Future A/B/C
```

On one connection, the order in which commands are written onto the wire is the order Redis observes. Calling thread A before thread B in source code **does not guarantee** command A precedes B if two threads submit concurrently: actual order depends on library scheduling/writing mechanics.

### 4.1. RESP, reply ordering, and exceptions to the rule

- RESP2 is a widely used request–response protocol; Redis clients can send multiple command frames back-to-back and match replies in order.
- RESP3 expands data types and adds **push messages** for certain features. Push notifications must not be confused with normal replies; compliant RESP3 clients must handle this frame type properly.
- Pub/Sub is a server-push model delivering messages to subscribers. How subscribed connections behave and which commands are permitted depend on the RESP version and library; **use a dedicated connection for Pub/Sub** unless you have verified the driver's multiplexing behavior.
- When issuing asynchronous commands, individual request futures may complete at different times on the application side due to scheduling and callbacks, even though Redis replies on the same connection arrive in order for regular commands.

**Head-of-line blocking (HOL)** occurs when a slow operation or huge reply sits ahead of other operations on the same channel, forcing subsequent operations to wait. Pipelining and multiplexing do not eliminate this. Redis can also stall other connections while executing a long synchronous command on its main command thread. Hence **p95/p99 latency** matters more than average throughput alone.

### 4.2. Does an async connection completely replace pooling?

There is no single answer for every Redis client:

- **Lettuce** provides shareable connections capable of thread-safe execution for normal commands in many cases; the library uses async I/O and allows multiple concurrent requests over one connection.
- **Jedis** traditionally uses a single `Jedis` instance exclusively by one thread at a time; multithreaded applications borrow instances from **`JedisPool`**. Do not arbitrarily share a non-thread-safe `Jedis` instance across threads.
- Features like blocking operations, transactions, `WATCH`, Pub/Sub, and session-state changes often require **dedicated connections or specialized driver mechanisms**, even when the driver supports multiplexing for normal commands.
- When using Redis Cluster, a cluster-aware library must manage connections to **multiple nodes**, routing via hash slots and `MOVED`/`ASK` replies.

Check the exact API version of your project's driver. Do not assume every class named `Connection`, `Pool`, or `ClusterClient` shares identical sharing or pipelining behavior.

## 5. Connection pool: bounding and reusing resources

A **connection pool** manages a set of Redis connections that can be borrowed and returned instead of letting every request create and tear down TCP connections. Pools are most useful when APIs require exclusive ownership of a connection for the duration of an operation.

```mermaid
flowchart LR
    A[Request A] --> P[Pool: max K connections]
    B[Request B] --> P
    C[Request C] --> Q[Wait for free connection]
    Q --> P
    P --> S[(Redis)]
```

Typical pool parameters (exact names depend on the library):

| Parameter | Meaning | Risk if misconfigured |
| --- | --- | --- |
| `maxTotal` / pool size | Maximum connections the pool allocates | Too high: excess sockets, CPU, memory; too low: pool waits |
| `minIdle` / `maxIdle` | Idle connections retained | Too many idle connections; too few can cause churn on traffic spikes |
| Max wait / acquire timeout | How long a request may wait to borrow a connection | Unbounded wait hangs requests; too short causes needless rejections |
| Validation | Checks connections on borrow/return or periodically | Checking every call adds round trips; skipping checks risks borrowing dead sockets |
| Idle eviction | Cleans up unused connections | Excess reconnects if infrastructure drops idle connections |

Suppose a service has 50 worker threads, each holding a Redis connection for 2–5 ms per request. You cannot deduce "we must have 50 connections" purely from thread count. Measure **connection hold time**, actual concurrency, borrow/return rates, and wait percentages. If requests hold connections while calling external APIs or doing non-Redis processing, the pool can exhaust even while Redis executes commands rapidly.

### 5.1. Borrow quickly, return early, and close properly

With Jedis, a pattern may look like this (assuming the pool was initialized once at application startup):

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public class UserCacheReader {
    private final JedisPool pool;

    public UserCacheReader(JedisPool pool) {
        this.pool = pool;
    }

    public String readDisplayName(long userId) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.hget("user:" + userId, "displayName");
        } // Closing the resource here returns the connection to the pool.
    }
}
```

`JedisPool` is typically shared across requests, while each borrowed `Jedis` instance is used only within the operation scope and returned via `close()`. The pool must be closed on application shutdown. This example focuses on connection lifecycle and omits ACL/TLS setup, timeouts, and version-specific pool configuration.

### 5.2. A shared async connection is not an infinite pool

With Lettuce, a shared connection reduces the number of sockets needed for normal commands, yet you must still bound **in-flight commands**, concurrent writes, and Redis processing capacity. If 20,000 requests pile onto one connection simultaneously, they cannot all complete at once. When an async client allows unbounded queuing, a traffic burst can accumulate `Future`s, callbacks, and pending payloads, causing heap pressure or widespread timeouts.

Enforce concurrency limits at the application layer using semaphores, bounded queues, or reactive backpressure. Reject overload explicitly when capacity is full rather than silently growing queues until RAM runs out.

## 6. Java example: pipelining with Lettuce

Lettuce provides an asynchronous API; one connection can dispatch multiple commands before waiting for replies. The example below uses a **dedicated connection** to explicitly disable auto-flush, enqueue a batch of commands, flush once, and wait on the `RedisFuture`s.

You need the `io.lettuce:lettuce-core` dependency at a version managed for your project. The test Redis listens at `127.0.0.1:6379` with no ACL/TLS required in this local example.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.concurrent.TimeUnit;

public class RedisPipelineExample {
    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        StatefulRedisConnection<String, String> connection = null;

        try {
            connection = client.connect();
            RedisAsyncCommands<String, String> redis = connection.async();

            // Do this only on an exclusive connection: changing auto-flush
            // while multiple threads share a connection can disrupt command dispatch.
            connection.setAutoFlushCommands(false);

            RedisFuture<String> write = redis.set("lab:pipeline:flag", "ready");
            RedisFuture<String> read = redis.get("lab:pipeline:flag");
            RedisFuture<Long> cleanup = redis.del("lab:pipeline:flag");

            // Flush the queued batch of commands across the connection.
            connection.flushCommands();

            System.out.println("SET  = " + write.get(2, TimeUnit.SECONDS));
            System.out.println("GET  = " + read.get(2, TimeUnit.SECONDS));
            System.out.println("DEL  = " + cleanup.get(2, TimeUnit.SECONDS));
        } finally {
            if (connection != null) {
                connection.setAutoFlushCommands(true);
                connection.close();
            }
            client.shutdown();
        }
    }
}
```

Expected output against a healthy Redis instance:

```text
SET  = OK
GET  = ready
DEL  = 1
```

The example relies on **command ordering over a single connection**: `SET` is processed by Redis before `GET`, and then `DEL`. Pipelining does not guarantee the three operations form a transaction; another client could still modify the key in between. Never call `setAutoFlushCommands(false)` on a connection freely shared across multiple threads; toggling flush affects other threads' commands. In real applications, normal async connections typically keep auto-flush enabled or use batching mechanisms as documented by the driver.

If `get()` on a future times out, raising the timeout or retrying does not guarantee Redis state: inspect connection state, whether commands were sent/received, and operation idempotency. Timeouts can happen after Redis has already processed the command.

## 7. Choosing a connection model by workload type

| Workload | Approach | Notes |
| --- | --- | --- |
| Many small, non-blocking `GET`, `HGET`, `SET` | Persistent async connection, multiplexing, or bounded pipeline | Monitor in-flight count and p99 latency |
| Synchronous Java with Jedis | `JedisPool`, borrow connection per operation | Return connection in `finally`/try-with-resources |
| `BLPOP`, `BRPOP`, `XREAD BLOCK` | Dedicated connection for the wait duration | On a shared connection, blocking commands can stall other requests |
| Pub/Sub (`SUBSCRIBE`) | Dedicated connection/subscription per client API | Lifecycle, reconnect, and resubscribe; note RESP2/RESP3 |
| Transactions (`MULTI`, `EXEC`, `WATCH`) | Same connection for the entire sequence | Transaction/WATCH state is connection-bound; never mix with other requests |
| Long-running Lua scripts / Functions | Review complexity and cap load | Pipelining does not free the server thread while a script runs |
| Redis Cluster | Cluster-aware client, connections per node and slot | `MOVED`/`ASK`, cross-slot multi-key limits, topology refresh |
| TLS-enabled services | Persistent TLS connections with appropriate timeouts | Avoid repeated TLS handshakes; manage certificates and secret lifecycles |

### 7.1. Transactions and `WATCH`: state belongs to the connection

`WATCH key` monitors changes to a key on **the executing connection**; `MULTI` starts a transaction on that connection, and `EXEC` runs it. If you borrow a connection from a pool, send `WATCH`, return it to the pool, and borrow another connection to call `EXEC`, the logic breaks completely. Hold the same connection from start until completion/discard and clear state cleanly before returning it to the pool.

Furthermore, a cancelled request or mid-flight exception can leave a connection in an unexpected transaction or subscription state if the library or application fails to clean up properly. Pools and drivers need safeguards against handing state-polluted connections to other requests.

### 7.2. Blocking commands and starvation

`BLPOP queue 0` can wait indefinitely until an item arrives. During that wait, if the driver improperly uses the same connection to send other commands, those subsequent requests can stall behind it. For stream consumers calling `XREADGROUP ... BLOCK ...`, design dedicated connections/lifecycles for consumers and cap concurrent consumers as needed rather than opening a connection per item.

Do not assume that opening ever more connections makes Redis drain queues faster. Speed depends on data distribution, actual necessary consumer count, downstream processing load, and command types.

## 8. Backpressure: protecting client, server, and network

When the system submits Redis commands faster than responses can be processed/read, backlog builds across multiple layers:

```mermaid
flowchart TD
    A[HTTP / Message consumers] --> B[Application queue]
    B --> C[Redis driver queue / futures]
    C --> D[TCP send buffer]
    D --> E[Redis command processing]
    E --> F[Redis client output buffer]
    F --> G[TCP receive buffer]
    G --> H[Decode + callbacks]
```

For example: each request generates 50 Redis commands, and the system receives 2,000 requests/second, yielding an input rate up to **100,000 commands/second**. If Redis and the network only sustain 60,000 commands/second for that workload, pending requests will grow. Even when each command has good Big-O complexity, pipelining cannot eliminate a supply–demand mismatch.

Control measures:

1. **Cap in-flight commands** per service/connection and reject or wait with a deadline when thresholds are reached.
2. **Bound batch size and reply bytes**, not only command count: 100 `GET`s of 100-byte values differ vastly from 100 `GET`s of 5 MB values.
3. **Isolate workload types**: fast cache operations should not share paths with blocking commands or huge-payload reads.
4. **Separate request timeout, connect timeout, and pool acquisition timeout** so you can tell which layer is congested.
5. **Inspect queues, timeout errors, and p95/p99** before adding connections; if the bottleneck is Redis/server-side, higher concurrency can worsen overload.
6. **Reduce work**: use `MGET`/`HMGET` where appropriate, avoid `HGETALL`/`SMEMBERS` on huge collections, bound `LRANGE`/`ZRANGE`, and cache or batch based on business needs.

### 8.1. Connection memory on Redis

Every client connection consumes a socket, state structs, query/input buffer memory, output buffer memory, and metadata. On Redis, output buffers grow when:

- A client sends huge or continuous pipelines without reading replies fast enough.
- A single command returns an oversized volume of data.
- A Pub/Sub subscriber receives messages faster than it consumes them.

Redis provides **`client-output-buffer-limit`** per client class, with hard/soft limits and soft-limit durations. Defaults and client classes can vary by version; check your running configuration instead of guessing. If a slow client exceeds thresholds, Redis can disconnect it to protect the server.

As connection counts grow, the server is also bounded by **`maxclients`** and OS file-descriptor limits. Hitting the ceiling rejects new connections while existing connections continue consuming resources. That is why infinite connections cannot solve all bottlenecks.

## 9. Timeouts, retries, and command correctness

A common mistake is seeing `command timed out` and automatically resending every command. Yet a Java-side timeout only tells the application **no reply arrived within its wait window**. Any of these could have occurred:

| Scenario | What happened on Redis? | Consequence |
| --- | --- | --- |
| TCP connection failed | Command was normally never sent | Safe to retry per connect/backoff policy |
| Network failed before command reached Redis | May not have executed | Client usually cannot prove state from timeout alone |
| Redis executed, reply lost in transit | Command took effect, yet client timed out | Retrying can produce double side effects |
| Pipelined commands, socket dropped mid-batch | A subset of commands may have executed | Cannot treat the whole pipeline as atomically succeeded or failed |
| Client hit output buffer limit and got dropped | Some commands may have finished | Inspect backlog and load before retrying |

For example, `INCR stock:reserved` is not idempotent: retrying the same operation can increment twice. `SET key fixedValue` typically yields the same final state if no concurrent writes intervened, yet retrying can still corrupt semantics when TTLs, data versions, or concurrent updates are involved. Choose retry policies by **command type and business requirements**, using idempotency keys, versions, or appropriate transaction mechanisms when needed.

When a connection auto-reconnects, the application should verify whether it needs to restore `SUBSCRIBE`s, stream consumer state, `WATCH` logic, database selection, or other metadata. Never assume reconnect restores all state bound to the old socket.

## 10. Observability and resource diagnostics on Redis

The following tools aid inspection without dumping all business data:

| Metric / tool | Observation | Interpretation limits |
| --- | --- | --- |
| `INFO clients` | Connected clients, blocked clients, buffer metrics | Snapshot of a single Redis node; does not aggregate a Cluster |
| `CLIENT LIST` | Connected clients, idle/age, recent command, buffers (version-dependent) | May expose addresses or operational metadata; use proper permissions |
| `CONFIG GET maxclients` | Configured connection cap | Still bounded by actual OS file descriptor limits |
| `CONFIG GET timeout` | Server-side idle timeout | Does not reflect driver command timeout |
| `CONFIG GET tcp-keepalive` | TCP keepalive | Does not guarantee immediate detection of all network drops |
| `CONFIG GET client-output-buffer-limit` | Policy for dropping clients exceeding output buffers | Depends on client class and version |
| `INFO commandstats` | Call counts and execution times per command group | Excludes network latency of Java requests |
| `SLOWLOG GET 10` | Slow-executing commands on Redis | Excludes network send/receive time |
| `LATENCY DOCTOR` | Analysis of tracked latency events | Depends on latency monitor configuration |

Example on local Redis with an authorized operational account:

```bash
redis-cli -h 127.0.0.1 -p 6379 INFO clients
redis-cli -h 127.0.0.1 -p 6379 CLIENT LIST
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET maxclients
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET client-output-buffer-limit
redis-cli -h 127.0.0.1 -p 6379 SLOWLOG GET 10
```

`CLIENT LIST` fields such as `addr`, `age`, `idle`, `cmd`, `qbuf`, `obl`, `oll`, `omem`, and `flags` are often helpful when hunting slow clients or large output buffers; exact field names and semantics can vary across versions. When admin commands are restricted by ACL, do not widen the application account's permissions just to read metrics: use a properly scoped observability/operations account.

### 10.1. Client-side Java metrics to collect

- **Pool:** active/idle/waiting connections, borrow time, exhaustion counts, validation/reconnect errors.
- **Command:** timeout rate, retry frequency, per-command p50/p95/p99 latency, in-flight command count or queue depth.
- **Payload:** bytes sent/received, batch size, element counts in large results.
- **JVM:** heap usage, GC pauses, event-loop saturation, thread blocking, callback backlog.
- **Network:** RTT, disconnect counts, TLS handshakes/reconnects, packet loss, or bandwidth throttling if present.

Never conflate two metrics: `SLOWLOG` reports server-side command execution duration, while Java timers usually encompass queuing, round-trip time, and decoding. If Redis reports fast commands while Java p99 spikes, inspect the network, pool, driver queues, event loop, GC, or payload sizes. If both `SLOWLOG` and Java are high, investigate commands, data shapes, contention, and server load.

## 11. Real-world scenario: cache and leaderboard in one API

A homepage API needs to:

1. `GET cache:home:17` to fetch the cached view.
2. `HGET profile:17 displayName` and `HGET profile:17 avatar` on cache miss.
3. `ZRANGE leaderboard:week 0 19 REV WITHSCORES` to display the top 20.

Waiting sequentially for every command on the miss path costs multiple round trips. An asynchronous connection or pipeline can dispatch `HGET` and `ZRANGE` close together and handle results once complete; `HMGET profile:17 displayName avatar` can combine the two Hash lookups into a single command more cleanly here.

However, do not blindly fire all commands before knowing whether the cache hit or missed. When `GET cache:home:17` hits and already holds the needed data, extra speculative queries create wasted work. Good design accounts for **data dependencies and cache-hit probability**, not merely chasing every pipelining opportunity.

If concurrent requests increment view counts with `INCR stats:views`, the increment in Redis is single-command atomic, yet retrying after a timeout does not guarantee "one request increments exactly once." Add deduplication/idempotency if required by business rules, or accept approximate counts where suitable.

### 11.1. Why not mix blocking consumers onto the connection serving GETs?

A cache API needs low-latency responses, whereas a consumer might call `XREADGROUP ... BLOCK 5000` to await events. One blocking request occupying a connection can force subsequent commands on that connection to wait behind it. Dedicating separate connections/paths to consumers and bounding concurrency protects cache API p99.

## 12. Controlled practice

**Prerequisites:** a test Redis or dedicated instance on the proper port; never use a production host. Practice keys use the `lab:conn:` prefix.

### 12.1. Creating small data and inspecting connections

In a terminal with `redis-cli`:

```bash
redis-cli -h 127.0.0.1 -p 6379 PING
redis-cli -h 127.0.0.1 -p 6379 SET lab:conn:user:17 An EX 120
redis-cli -h 127.0.0.1 -p 6379 GET lab:conn:user:17
redis-cli -h 127.0.0.1 -p 6379 TTL lab:conn:user:17
```

Each `redis-cli` invocation above spawns a CLI process with its own connection. This is an **illustration to observe open/close overhead**, not an example of persistent connections. To keep one connection open for multiple commands, open an interactive session `redis-cli -h 127.0.0.1 -p 6379`, enter commands one by one, and type `QUIT` when finished.

### 12.2. Observing clients while an application holds a connection

Open two terminals:

1. Terminal A: open interactive `redis-cli` and leave the window connected.
2. Terminal B: run `INFO clients` and `CLIENT LIST` to observe connected clients and `idle`/`age` values; note that the inspection command itself temporarily creates another connection.

Then close Terminal A and recheck. Observed client counts may fluctuate due to the inspection itself, other Redis processes, or background tools. Do not expect `connected_clients` to remain fixed at a rigid number.

### 12.3. Comparing sequential vs. pipelined execution in a test environment

Run the Lettuce Java example from Section 6 against a dedicated Redis instance and verify all three commands return results in order. Next, test an async version using **default auto-flush** and wait via futures; compare measured timings as you modestly scale command count—such as 10, 50, and 100 commands over a small keyset.

Record:

| Measurement | Wait sequentially per result | Send multiple commands before waiting |
| --- | --- | --- |
| Network round trips waited along business flow | More | Fewer |
| Batch completion time on test machine | Measure empirically | Measure empirically |
| Redis commands executed | Same for equivalent commands | Same |
| Reply data volume | Depends on command types | Depends on command types; does not shrink automatically |
| Memory / pending futures | Lower when strictly sequential | Grows with in-flight request count |

To measure baseline network latency without generating data, you can run `redis-cli --latency -h 127.0.0.1 -p 6379` against a test Redis and interrupt with `Ctrl+C`. This primarily measures round-trip latency of `PING` probes, not a benchmark for a large `HGETALL` pipeline or heavy Sorted Set query. To test throughput and p99, use a representative workload across multiple runs and comparable baselines.

When done practicing, delete only the test keys you created:

```bash
redis-cli -h 127.0.0.1 -p 6379 DEL lab:conn:user:17
```

Do not use `FLUSHALL` or touch data outside this exercise's scope.

## 13. Common design pitfalls

| Symptom | Cause to investigate | Remediation |
| --- | --- | --- |
| CPU/TLS handshakes scale with request rate | Opening a new connection per command or HTTP request | Maintain a long-lived client and reuse connections |
| Few slow Redis commands yet Java times out | Excessive round trips, pool waits, queues, blocked event loops, network | Measure acquire/connect/command/response separately and p99 |
| Pool frequently exhausts | Holding connections too long or pool too small for useful concurrency | Narrow borrow scope and re-tune pool size |
| `maxclients` or `Too many open files` | Too many sockets or insufficient file descriptors | Cut churn, bound pools and OS limits |
| Redis memory climbs during big pipelines | Client reads replies slowly; large output buffers | Shrink batches and reply bytes, apply backpressure, check `CLIENT LIST` |
| Redis disconnects slow subscribers | Pub/Sub output buffer exceeded limit | Control publish rate, scale subscribers, optimize processing |
| Cache requests stall behind blocking commands | Improper connection sharing | Separate blocking/consumer connections from cache paths |
| Duplicate writes after reconnect | Retrying commands that succeeded before reply was lost | Design idempotency and handle ambiguous outcomes |
| Pipeline against Redis Cluster returns slot errors | Keys span different slots or client is not cluster-aware | Route per node/slot, adjust command/key design |

## 14. Decision rules for system design

1. **Keep the Redis client tied to application lifecycle.** Avoid repeated socket/TLS/ACL initialization on every request.
2. **Pick the right driver abstraction.** Use pooling for synchronous `Jedis`; leverage Lettuce's thread-safe async connection for normal commands while still capping in-flight work.
3. **Group independent commands.** Use `MGET`/`HMGET` or sensible pipelining to cut round trips; do not pipeline commands whose subsequent logic depends on earlier results.
4. **Bound bytes and command counts per batch.** Be especially careful with commands returning large collections; watch client memory and server output buffers.
5. **Isolate stateful or blocking sessions.** Pub/Sub, blocking reads, and `WATCH`/`MULTI`/`EXEC` each need a clear, dedicated connection lifecycle.
6. **Set layered timeouts, backpressure, and semantic retries.** A timeout does not mean a command did not run; adding connections does not cure an overloaded server.
7. **Observe from both sides.** Combine `INFO clients`, `CLIENT LIST`, and `SLOWLOG` with Java pool/queue/latency metrics to pinpoint the real bottleneck.
8. **Account for real deployment topology.** Redis Cluster, Sentinel, TLS, firewalls, containers/Kubernetes, and failovers all affect endpoints, reconnect speed, and resource management.

## 15. Self-check questions

**Question 1.** Why does creating a `RedisClient` and TCP connection inside every HTTP request usually cost far more than reusing connections? When is closing a connection mandatory?

**Question 2.** With 200 small commands and a 2 ms network RTT, what happens when the client waits sequentially for 200 replies? Does pipelining change the Big-O complexity of `HGETALL` or `ZRANGE`?

**Question 3.** Does pipelining `HSET key f v` and `EXPIRE key 60` guarantee both execute or neither executes? Which technique must be used when multiple commands must be coupled?

**Question 4.** Why can Lettuce share an async connection for normal commands while synchronous Jedis generally borrows an instance from a pool? What common resource limits apply to both approaches?

**Question 5.** Why should you avoid running `BLPOP ... 0` on a connection serving low-latency GETs? Why must `WATCH`/`MULTI`/`EXEC` stay on the exact same connection?

**Question 6.** An application times out during `INCR` and automatically resends it. Is the value guaranteed to increment only once? If business rules demand once-only semantics, what else must you design?

**Question 7.** Redis `SLOWLOG` shows fast commands yet Java p99 is high. Which pool, driver, JVM, and network metrics should you inspect?

**Answer hints:** (1) Reusing avoids repeated handshakes and allocations; close on shutdown or when a session is broken/no longer needed. (2) Sequential waiting spends roughly 400 ms on RTT alone in an idealized model; pipelining cuts wait cycles without reducing Big-O. (3) No; use transactions/scripts or an appropriate atomic single command. (4) Different thread-safety guarantees and concurrency APIs; both must bound sockets, in-flight requests, memory, and wait time. (5) Blocking commands can stall the command path; transactions/WATCH carry session-scoped state. (6) No; requires idempotency/dedup and semantic retry policy. (7) Pool wait, in-flight queue, reply bytes, RTT, GC, event loop, reconnects, command timeout, and server load.

## References

- [Redis pipelining — sending multiple commands and batch limits](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis client handling — connection lifecycle and buffers](https://redis.io/docs/latest/develop/reference/clients/)
- [Redis `CLIENT LIST` — per-connection state and memory](https://redis.io/docs/latest/commands/client-list/)
- [Redis `INFO` — `clients` and `commandstats` metrics](https://redis.io/docs/latest/commands/info/)
- [Redis transactions — `MULTI`, `EXEC`, `WATCH`](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis Pub/Sub and RESP](https://redis.io/docs/latest/develop/pubsub/)
- [Redis Streams — consumer groups and blocking reads](https://redis.io/docs/latest/develop/data-types/streams/)
- [Lettuce — advanced usage, pipelining, and connection sharing](https://redis.github.io/lettuce/advanced-usage/)
- [Jedis — Java client documentation](https://redis.io/docs/latest/develop/clients/jedis/)

**Version note:** connection properties, default timeout/output buffer limits, RESP types, Jedis/Lettuce APIs, and reconnect behavior can change across Redis and driver releases. Consult the documentation for your exact versions and load-test with a representative workload before choosing pool, batch, or in-flight limits for production.
