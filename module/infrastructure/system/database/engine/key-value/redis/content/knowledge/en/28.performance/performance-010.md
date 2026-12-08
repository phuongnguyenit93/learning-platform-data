# Connection Limits, Output Buffers, and Slow-Consuming Clients in Redis

Redis usually executes commands very quickly, yet that **does not guarantee every client receives replies quickly**. A Java service might open too many connections, a Pub/Sub subscriber might read slower than messages arrive, a replica might fall behind the replication stream, or an API might trigger commands returning hundreds of MiB without draining replies fast enough. All of these stress **file descriptors, sockets, input/query buffers, and output buffers** even while Redis command CPU stays low.

Redis provides **maxclients** and **client-output-buffer-limit** to prevent unbounded resource consumption. Supporting versions also provide **maxmemory-clients** to cap aggregate client memory. When limits are breached, connections can be rejected or closed—directly impacting Pub/Sub, replication, cache invalidation, response times, and writes whose server execution status becomes unknown.

This lesson belongs to the **Performance** chapter of the Redis module. The goal is understanding how Redis operates over TCP, distinguishing **slow commands** from **slow-consuming clients**, measuring via **INFO clients/stats/memory, CLIENT LIST, SLOWLOG, and LATENCY**, and designing safe connection lifecycles, pipelining, and message consumption in Java/Lettuce/Spring Data Redis. All configuration changes or resource-stress examples are strictly for **isolated local/staging Redis**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **client connection counts**, **file descriptors**, and Java **connection pools**.
2. Explain what Redis caps with **maxclients**, and why OS limits can sit below configuration.
3. Separate TCP listen backlog, connection establishment, query buffers, and output buffers.
4. Describe when Redis builds replies fast while clients still receive them slowly.
5. Read the three output buffer classes: **normal**, **replica**, and **pubsub**.
6. Explain **hard limits** and **soft limits + continuous duration**.
7. Recognize the difference between **client-output-buffer-limit** and **maxmemory-clients**.
8. Use **CLIENT LIST**, **CLIENT INFO**, and **INFO clients/stats/memory** to diagnose issues.
9. Understand why slow Pub/Sub subscribers get disconnected and **lose messages**.
10. Understand how slow replicas trigger backpressure, disconnects, and **partial/full resynchronization** loops.
11. Design Java clients that avoid per-request connections and unbounded reply accumulation.
12. Pick appropriate pipeline/batch sizes, bounded concurrency, timeouts, and streaming.
13. Separate SLOWLOG/LATENCY from network and application-side waits.
14. Plan resources as client counts, bandwidth, and reply sizes grow.
15. Build runbooks and labs proving root cause without harming production Redis.

## 2. Path of a Command and Reply

~~~mermaid
flowchart LR
    A["Java Redis client"] -->|"TCP request bytes"| B["Kernel receive buffer"]
    B --> C["Redis query/input buffer"]
    C --> D["Redis executes command"]
    D --> E["Redis output/reply buffers"]
    E -->|"TCP send buffer / network"| F["Client reads reply"]
    F --> G["Application processes data"]
~~~

This spans several independent stages:

- **Connection:** Client opens a TCP connection, consuming one server file descriptor.
- **Request intake:** Redis reads and parses request bytes; huge commands/payloads grow the query buffer.
- **Execution:** Redis executes command logic against data.
- **Reply preparation:** Redis stages pending reply bytes in output buffers.
- **Network send:** TCP applies flow control; transfer rate depends on receive windows, bandwidth, and kernel/network state.
- **Client consumption:** Java driver/app must drain sockets and process replies fast enough.

**Redis command execution time** is only part of **end-to-end latency**. If Redis finishes `HGETALL` in milliseconds yet a 50 MiB response hits a slow link or stalled Java reader, the client still times out.

### 2.1. A Slow Client Does Not Mean a Slow Command

A client might send a tiny `GET`, Redis executes immediately, yet the client fails to read the reply because its event-loop thread is blocked, the network is congested, or the reply is huge. Redis absorbs the unsent reply backlog.

Conversely, a CPU-heavy command like a massive Sorted Set operation blocks Redis even if the client reads replies instantaneously.

### 2.2. RAM Buffers vs. TCP Socket Buffers

Some pending bytes sit in **Redis-managed output buffers**, and others sit in **kernel TCP send buffers**. Metrics like **omem** in `CLIENT LIST` reflect Redis's buffer accounting, **not every byte sitting in transit or the kernel**.

Never see `omem=0` and conclude the client received replies with zero latency.

### 2.3. Pipelining Can Swell Both Directions

If Java sends many commands before draining replies, Redis buffers/parses huge input and stages many replies. If the app retains hundreds of thousands of unread futures, Java also faces memory pressure.

Cutting RTT via pipelining still demands **bounding in-flight commands and total returned bytes**.

## 3. maxclients: Limiting Redis Connections

Inspect configuration and state:

~~~bash
redis-cli CONFIG GET maxclients
redis-cli INFO clients
~~~

In configuration:

~~~conf
maxclients 10000
~~~

This is a **common example value**, not a guarantee that every deployment supports exactly 10,000 connections.

### 3.1. What Counts as a Client Connection?

A TCP connection to Redis typically uses one server process file descriptor plus per-connection metadata, buffers, and state.

Connection sources include:

- Java service connections for normal commands.
- Pub/Sub subscriber connections.
- Redis replicas and role-specific replication links.
- Admin/monitoring connections.
- Blocking commands like `BLPOP` or `XREAD BLOCK` when using dedicated connections.
- Connections opened by proxies, health checkers, or service meshes.

**maxclients is not the limit on online HTTP users.** One Java service can serve tens of thousands of HTTP users over a tiny number of Redis connections using proper clients/pools.

### 3.2. When maxclients Is Reached

Redis rejects or closes incoming connections. Applications may see connection errors, Redis errors indicating max clients reached, or connection resets depending on timing and client.

Never classify every **connection refused**, **reset by peer**, or **timeout** as a maxclients issue without checking Redis and the OS.

### 3.3. maxclients and OS File Descriptor Limits

Even with a high `maxclients` setting, Redis needs file descriptors for persistence, internal sockets, and other tasks. The OS enforces **RLIMIT_NOFILE**; on many Redis builds, the server reserves descriptors for internal use.

Rough estimate:

\[
C_{\mathrm{effective}}\lesssim
\min(C_{\mathrm{configured}},FD_{\mathrm{limit}}-FD_{\mathrm{reserved}})
\]

This is a conceptual model, **not an exact formula for every Redis release**. Inspect startup logs and effective post-startup config.

Example: if the service is granted only a few thousand FDs while `maxclients` is set to 50,000, the server lowers its effective cap or fails to satisfy the desired config.

### 3.4. Raising maxclients Does Not Automatically Boost Throughput

Adding 10,000 connections does not add CPU cores to execute Redis commands. Instead, per-connection memory, socket management, TLS, network stack, and monitoring overhead rise.

Before raising it, check for client leaks, pool sizing, connection reuse, and p99 latency.

## 4. Too Many Connections Created: The Java and Infra Problem

Suppose a system has:

~~~text
40 JVM instances
Each JVM creates up to 250 Redis connections
Potential total: 10,000 connections
~~~

Adding replicas, health checks, admin tools, or deployment overlap can breach the configured Redis limit.

### 4.1. Calculate Total Connections Across the Deployment

Estimate:

\[
C_{\mathrm{peak}}\approx
N_{\mathrm{instances}}\times C_{\mathrm{perInstance}}
+C_{\mathrm{replication}}
+C_{\mathrm{admin}}
+C_{\mathrm{headroom}}
\]

If autoscaling doubles JVM count, total connections nearly double even if per-instance traffic stays flat.

**Never count only one connection per JVM** when Spring, Pub/Sub listeners, blocking consumers, and operator clients open separate connections.

### 4.2. Connection Leaks

Signs:

- **connected_clients** climbs while QPS stays flat.
- Many clients have high age and long idle times.
- Every deploy/reconnect adds permanent connections.
- JVMs fail to close `StatefulRedisConnection`/`RedisClient` or shut down pools.
- Health checkers instantiate a new `RedisClient` on every probe.

### 4.3. Connection Reuse

Lettuce supports sharing connections safely across commands per its thread-safe model; most workloads never need a fresh connection per request.

However, **blocking** operations, **Pub/Sub**, certain transactions, and stateful connection modes must be isolated to avoid mixing states and tying up shared connections.

### 4.4. Bigger Connection Pools Are Not Always Better

A 500-connection pool can hide an app pushing excessive concurrent commands, overloading Redis and spiking p99. Size pools balancing workload, multiplexing, command behavior, and server capacity.

## 5. TCP Backlog, Timeouts, and TCP Keepalive

Related connection setup/lifecycle configs:

~~~bash
redis-cli CONFIG GET tcp-backlog
redis-cli CONFIG GET tcp-keepalive
redis-cli CONFIG GET timeout
redis-cli INFO clients
~~~

### 5.1. tcp-backlog Is Not maxclients

**tcp-backlog** governs the queue of pending connections waiting to be accepted per TCP/OS semantics. **maxclients** caps active connected clients Redis allows.

When thousands of JVMs reconnect together after a network blip:

- Listen backlogs/kernel queues can overflow.
- Connection establishment slows or fails.
- Connect latency spikes even when `connected_clients` sits well below `maxclients`.

On Linux, effective listen backlog is also bounded by **net.core.somaxconn**. Raising `tcp-backlog` will not remove memory pressure from already-connected clients.

### 5.2. tcp-keepalive

Keepalive helps detect dead TCP connections after idle periods, yet does not replace command timeouts, app heartbeats, or proper reconnect handling.

Optimal values depend on load balancers, NAT, firewalls, and topology; weigh against connection churn.

### 5.3. timeout

Some Redis versions support **timeout** to close idle clients after a period. It should not be treated as a blanket cleanup tool, especially for Pub/Sub, blocking commands, or active yet slow-consuming connections.

Never enable short idle timeouts just to mask pool leaks; that triggers reconnect churn and extra load on Redis.

### 5.4. Connect Timeout vs. Command Timeout

Distinguish:

- **Connection timeout**: failed to complete TCP/TLS/Redis handshake in time.
- **Command timeout**: connected, yet reply did not arrive before deadline.
- **Pool acquisition timeout**: failed to borrow a connection from the pool.
- **Read idle timeout**: elapsed silence while waiting on a specific stream/read.

Never blame every timeout on slow Redis command execution. Log context and correlate metrics.

## 6. Query Buffers and Output Buffers

Redis must receive/parse requests and buffer replies before transmission.

~~~text
Java client
  | request  -> Redis query/input memory
  |            Redis command execution
  | reply    <- Redis output memory
  |
Java app reads/parses reply
~~~

### 6.1. When Do Query Buffers Swell?

- Client sends commands with huge payloads.
- Client pipelines faster than Redis reads/parses.
- Malformed bulk strings or framing errors.
- Client pauses mid-command, forcing Redis to buffer partial bytes.

Query buffers have their own limits/controls per Redis version. Do not adjust **client-output-buffer-limit** expecting it to control oversized input requests.

### 6.2. When Do Output Buffers Swell?

- Client stops reading replies.
- Client reads replies slower than Redis produces them.
- `MGET`/`HGETALL`/`LRANGE`/`SMEMBERS` return massive datasets.
- Pipelining generates massive backlogs of unsent replies.
- Pub/Sub subscribers fall behind incoming messages.
- Replicas lag consuming the replication stream.

### 6.3. What Is Backpressure?

If reply generation rate \(P\) exceeds client read rate \(R\), pending bytes grow at:

\[
\Delta Q\approx\max(0,P-R)
\]

No finite buffer saves a system when \(P>R\) **persistently**. Buffers absorb brief bursts; sustainable operation requires throttling production, accelerating consumption/network links, or changing the architecture.

## 7. client-output-buffer-limit: Three Main Client Classes

Redis enforces output buffer limits per client class. Inspect:

~~~bash
redis-cli CONFIG GET client-output-buffer-limit
~~~

Common `redis.conf` example:

~~~conf
client-output-buffer-limit normal 0 0 0
client-output-buffer-limit replica 256mb 64mb 60
client-output-buffer-limit pubsub 32mb 8mb 60
~~~

These are **illustrative values**, not guaranteed defaults on every server. Older versions may label the **replica** class as **slave**.

| Class | Scenario | Watch out for |
| --- | --- | --- |
| **normal** | GET, SET, MGET, pipelining, app reads | Oversized replies or stalled readers |
| **replica** | Redis replica consuming replication stream | Buffer growth disconnects replica and triggers resync |
| **pubsub** | Pub/Sub subscriber receiving push messages | Slow subscribers get disconnected and lose messages |

### 7.1. normal 0 0 0 Does Not Mean Infinite Safety

Zero limits disable **per-client hard/soft output-buffer disconnects for that class**. That **does not mean** normal clients cannot OOM the server.

Redis still faces host RAM/cgroup caps and, in supporting versions, global **maxmemory-clients**. A normal client failing to drain replies can accumulate dangerous memory if left uncapped.

### 7.2. Replica and Pub/Sub Require Tailored Policies

Replicas must receive streams to stay in sync, while Pub/Sub pushes continuously. If either stalls persistently, Redis needs a circuit breaker to keep one connection from exhausting RAM.

Limits set too tight cause constant disconnects; limits set too loose risk OOM pressure. Tune using message rates, reply sizes, bandwidth, and consumer capacity.

## 8. Hard Limits and Soft Limits

A configuration line:

~~~conf
client-output-buffer-limit pubsub 32mb 8mb 60
~~~

reads in order:

1. **pubsub**: client class.
2. **32mb**: **hard limit**; crossing it lets Redis disconnect the client immediately.
3. **8mb**: **soft limit**.
4. **60**: duration in seconds the output buffer must stay **continuously** above the soft limit before disconnection.

### 8.1. Hard Limit

Once a client's output buffer crosses the hard limit, Redis disconnects without waiting out the soft-limit window.

For instance, a stalled subscriber exceeding 32 MiB gets dropped right away without waiting 60 seconds.

### 8.2. Soft Limit

If the buffer hits 8 MiB for 5 seconds and drains below 8 MiB, the timer resets per Redis's algorithm. If it remains above 8 MiB **continuously** for 60 seconds, Redis disconnects even if it never hit 32 MiB.

### 8.3. Value 0

In class buffer config, `0` disables that corresponding limit. A soft-limit duration has no standalone effect if the soft byte limit is `0`.

Never confuse these settings with socket timeouts or max connection counts.

### 8.4. Clients Can Disconnect for Other Reasons Too

Even below buffer limits, connections drop from network faults, failovers, TLS errors, keepalives, or restarts. Never label every disconnect a "slow consumer eviction" without matching logs and metrics.

## 9. CLIENT LIST: Identifying Which Client Holds Output Buffers

A key command:

~~~bash
redis-cli CLIENT LIST
~~~

To cut output and inspect one class (on supporting versions):

~~~bash
redis-cli CLIENT LIST TYPE NORMAL
redis-cli CLIENT LIST TYPE PUBSUB
redis-cli CLIENT LIST TYPE REPLICA
~~~

Simulated line:

~~~text
id=42 addr=10.0.1.25:49152 name=orders-api
age=1800 idle=2 flags=N db=0
sub=0 psub=0 ssub=0
qbuf=0 qbuf-free=0 obl=0 oll=12 omem=10485760
tot-mem=10550000 cmd=mget
~~~

**This is an example**, not live server output. Fields vary by Redis version and client class.

| Field | Meaning |
| --- | --- |
| **id** | Connection ID in Redis |
| **addr / laddr** | Remote/local address when available |
| **name** | Client-assigned name helping identify the service |
| **age** | Total connection lifetime |
| **idle** | Idle duration per Redis accounting |
| **flags** | Connection state/type (normal, Pub/Sub, blocked, replica, etc.) |
| **qbuf** | Active query buffer usage |
| **qbuf-free** | Allocated unused query buffer space |
| **obl** | Fixed output buffer usage as reported by Redis |
| **oll** | Number of items in the output reply list |
| **omem** | Output buffer memory accounted to the client |
| **tot-mem** | Total client memory reported by Redis (if supported) |
| **sub / psub / ssub** | Subscription counts by type (`ssub` on sharded Pub/Sub builds) |
| **cmd** | Most recent or currently running command |
| **events** | Event loop states the connection awaits |
| **lib-name / lib-ver** | Client library metadata if set |

### 9.1. qbuf vs. omem

- **High qbuf**: Server buffers incoming request bytes.
- **High omem or oll**: Server buffers outgoing reply bytes.
- **High tot-mem**: Connection consumes heavy total memory; break down by source.

Never tweak `client-output-buffer-limit` when the culprit is **query buffer** bloat from giant request payloads.

### 9.2. Watch Trends, Not One Line Snapshot

A single `omem=10 MiB` snapshot can be a normal burst. Watching the same connection climb 10 → 30 → 80 MiB over seconds while client reads stall confirms insufficient drain throughput.

Sample repeatedly, tracking **id + node + timestamp**. If a client reconnects, its ID changes.

### 9.3. CLIENT INFO

~~~bash
redis-cli CLIENT INFO
~~~

`CLIENT INFO` describes the current connection sending the command, handy for inspecting your own admin session. To inspect other clients, use `CLIENT LIST` with ID/type filters per version syntax.

### 9.4. CLIENT SETNAME Speeds Up Investigations

In test environments:

~~~bash
redis-cli CLIENT SETNAME perf-lab
redis-cli CLIENT GETNAME
~~~

In applications, assign **non-sensitive** service/role/instance names to distinguish listeners, workers, and APIs. Never embed tokens, emails, secrets, or user PII in client names.

### 9.5. Never Dump Full Client Lists Continuously

With tens of thousands of connections, `CLIENT LIST` builds huge replies and burns CPU/memory. Use controlled sampling, aggregate `INFO` fields, and proper monitoring.

## 10. INFO clients, stats, and memory: Three Views Together

~~~bash
redis-cli INFO clients
redis-cli INFO stats
redis-cli INFO memory
~~~

Common fields:

| Group | Field | Purpose |
| --- | --- | --- |
| Clients | **connected_clients** | Current connected clients |
| Clients | **maxclients** | Configured/effective connection cap |
| Clients | **blocked_clients** | Clients waiting on blocking commands |
| Clients | **client_recent_max_input_buffer** | Recent high-water input buffer size |
| Clients | **client_recent_max_output_buffer** | Recent high-water output buffer size |
| Stats | **rejected_connections** | Total rejected connections |
| Stats | **total_connections_received** | Total accepted connections |
| Stats | **total_net_output_bytes** | Cumulative outbound bytes |
| Stats | **instantaneous_output_kbps** | Recent outbound network rate |
| Stats | **evicted_clients** | Clients evicted by client-memory limits (if supported) |
| Memory | **mem_clients_normal** | Memory used by normal clients |
| Memory | **mem_clients_slaves** | Replica client memory on certain versions |
| Memory | **mem_total_replication_buffers** | Aggregate replication buffers (if supported) |
| Memory | **used_memory_rss** | Process resident memory |
| Memory | **mem_not_counted_for_evict** | Buffers excluded from key eviction math |
| Memory | **maxmemory** | Redis data/memory cap per config |

**Never assume every field exists everywhere.** Redis versions and managed services add, rename, or omit fields.

### 10.1. Rising connected_clients ≠ Guaranteed Leak

Connection growth can stem from autoscaling, extra Pub/Sub listeners, or rolling deploys. Confirm leaks by checking stability over time, source services, client ages, reconnect rates, and live JVM counts.

### 10.2. When Did rejected_connections Increase?

**rejected_connections** is cumulative, so measure windowed deltas and track restarts/resets. Rising rejections alongside `connected_clients` near `maxclients` points directly to connection limits.

If `connected_clients` is low, investigate micro-bursts, OS file descriptors, networking, restarts, or other failure modes.

### 10.3. total_net_output_bytes Is Aggregate Traffic, Not One Client

Outbound spikes can reflect Pub/Sub fanout, replication full syncs, or huge `MGET`s. Cross-check **`CLIENT LIST`, `INFO replication`, `INFO commandstats`**, and app traffic to locate which class drives load.

### 10.4. blocked_clients Is Not Slow Consumers

A `BLPOP` or `XREADGROUP BLOCK` waiting for work counts as a blocked client while holding zero pending messages. That differs completely from a Pub/Sub subscriber piling up output buffers because it fails to drain pushes.

Never cite **`blocked_clients=100`** as proof that 100 clients are reading sockets slowly.

## 11. maxmemory-clients: Capping Aggregate Client Memory

Modern supporting Redis versions offer:

~~~bash
redis-cli CONFIG GET maxmemory-clients
~~~

Concept: Redis caps aggregate client memory and evicts/closes clients to protect memory when exceeded.

### 11.1. Difference from client-output-buffer-limit

| Mechanism | Scope | Scenario |
| --- | --- | --- |
| **client-output-buffer-limit** | Output memory **per connection** by class | One slow subscriber piles up replies |
| **maxmemory-clients** | **Aggregate** client memory within scope | Many connections each holding modest memory |
| **maxclients** | Connection **count** | Too many open sockets |
| **maxmemory** | Redis budget for data and configured memory | Dataset exceeds cap → key eviction/OOM |
| **OS cgroup/RLIMIT_NOFILE** | OS-level RAM/FD limits | Process fails even if Redis configs look fine |

### 11.2. High Aggregate Memory Even When No Single Client Hits Its Limit

Example:

~~~text
1,000 normal clients
Each holds ~2 MiB query/output/metadata
Total ≈ 2,000 MiB
~~~

With normal `client-output-buffer-limit 0 0 0`, zero clients cross per-connection limits, yet all clients combined burn massive RAM.

Aggregate limits mitigate this risk on supporting versions, though **not every connection class shares identical eviction rules**; check exact version docs/configs.

### 11.3. Do Not Rely on maxmemory-clients to Solve Everything

When Redis evicts clients under memory pressure, Java sees connection resets, unknown-outcome in-flight commands, lost Pub/Sub messages, and reconnect storms. It is a **safety fuse**, not a substitute for application backpressure.

### 11.4. Verify Feature Support

If `CONFIG GET` omits this parameter on your Redis version, never assume it exists. Rely on output limits, pooling, and version-appropriate capacity planning.

## 12. Pub/Sub: The Most Sensitive Slow-Consumer Pattern

Pub/Sub delivers messages via **push**. Publishers do not wait for subscribers to confirm processing. One slow subscriber causes Redis output buffers to swell until the connection disconnects.

~~~mermaid
flowchart LR
    P["Publisher 1000 msg/s"] --> R["Redis Pub/Sub"]
    R --> A["Subscriber A reads fast enough"]
    R --> B["Subscriber B reads slowly"]
    B --> Q["Output buffer B grows"]
    Q --> X["Exceeds limit → disconnect"]
~~~

### 12.1. Estimating Fanout Load

Suppose:

~~~text
Average message size:   8 KiB
Publish rate:           2,000 msg/s
Subscriber count:       5
~~~

Rough aggregate payload rate:

\[
8\text{ KiB}\times2000\times5
=80000\text{ KiB/s}\approx78.1\text{ MiB/s}
\]

Before protocol framing, network overhead, other subscriptions, or Redis internals.

**Fanout multiplies traffic**: one publisher sending 16 MiB/s to 5 subscribers drives nearly 80 MiB/s outbound.

### 12.2. Slow Subscribers Get Disconnected

If one subscriber only drains/processes 2 MiB/s while Redis pushes 16 MiB/s:

\[
\text{approximate backlog growth}\approx16-2=14\text{ MiB/s}
\]

With a 32 MiB hard limit, the backlog crosses danger quickly, though exact disconnect timing depends on kernel buffers, scheduling, and Redis output accounting.

### 12.3. Pub/Sub Loses Messages on Subscriber Disconnect

Standard Redis Pub/Sub provides **at-most-once** delivery: disconnected subscribers do not receive replays of messages published during the outage. Never build payment, order, or audit workflows solely on Pub/Sub if message loss is unacceptable.

When consumer groups, pending entries, ACKs, and replay are needed, use **Redis Streams** or a suitable message broker.

### 12.4. Sharded Pub/Sub Still Requires Slow-Consumer Management

In Redis Cluster, **sharded Pub/Sub** distributes channels across hash slots to avoid cluster-wide fanout in certain workloads. Still, a slow subscriber accumulates output buffers and gets disconnected. Sharded Pub/Sub does not provide durable replay either.

### 12.5. Never Raise Output Limits to Compensate for a Blocked Event Loop

If a Java callback blocks for seconds per message, raising the Redis pubsub hard limit merely delays disconnection and wastes RAM. Decouple socket reading from heavy processing using bounded queues and explicit overflow policies.

## 13. Slow-Consuming Replicas and Resynchronization Loops

Replica connections receive the primary's replication stream. If a replica or network link lags, the primary holds unsent bytes in replication buffers.

### 13.1. Signs of a Slow Replica

On the primary:

~~~bash
redis-cli INFO replication
redis-cli CLIENT LIST TYPE REPLICA
redis-cli INFO memory
~~~

On the replica:

~~~bash
redis-cli INFO replication
redis-cli INFO stats
~~~

Inspect:

- Replica link up/down and offset gap.
- Full/partial synchronization status.
- Replica connection output buffers.
- Primary egress / replica ingress network bandwidth.
- Replica disk/CPU while loading RDB.
- Primary replication backlog coverage.

### 13.2. Backlog vs. Output Buffer

The **replication backlog** retains recent stream history so reconnecting replicas can use **partial resynchronization (PSYNC)**.

The **replica output buffer** holds unsent stream data for a currently connected yet slow-reading replica.

Growing the backlog helps survive **brief disconnects**; growing output buffers absorbs **short output bursts**. Neither solves chronic insufficient bandwidth.

### 13.3. Self-Amplifying Resync Cycle

~~~text
Replica reads slowly
  -> output memory climbs
  -> Redis closes connection on limit
  -> replica reconnects
  -> missing history already evicted from backlog
  -> triggers huge RDB full sync
  -> network/disk/RAM saturate further
  -> replica falls behind again
~~~

Never respond to this cycle solely by raising the hard limit. Fix the root cause: network capacity, replica CPU/load, write rate, backlog size, full-sync scheduling, and topology.

### 13.4. Newer Redis Versions Share Replication Buffer Memory

Modern Redis releases can share memory between the replication backlog and replication buffers, so **`mem_clients_slaves`** may appear tiny while replication holds substantial RAM.

Inspect **`mem_total_replication_buffers`** and version semantics; never blindly sum potentially overlapping metrics.

## 14. Slow Normal Clients: Giant Replies and Stalled Readers

This does not happen only to Pub/Sub or replicas. An API calling **`HGETALL`** on a huge Hash or **`LRANGE 0 -1`** on a massive List forces Redis to build giant replies.

### 14.1. Queries Prone to Oversized Replies

~~~redis
HGETALL large:hash
SMEMBERS large:set
LRANGE long:list 0 -1
ZRANGE huge:zset 0 -1 WITHSCORES
MGET key1 key2 key3
XRANGE long:stream - +
~~~

**Never run these against huge production keys just to test.** The danger comes from return size, not just command name. `MGET` of a few small Strings is harmless, whereas `MGET` of thousands of huge values is dangerous.

### 14.2. Replace with Bounded Queries

Practical alternatives:

- **`HSCAN`/`SSCAN`/`ZSCAN`** with cursors and bounded consumption.
- **`LRANGE`** over small slices with fitting pagination semantics.
- **`ZRANGE`** bounded by rank/score and result limits.
- **`XRANGE`/`XREVRANGE COUNT`** for Streams.
- **`HMGET`** for needed fields only instead of `HGETALL`.
- Shrink payloads via projections/compact serialization.
- Cap API results—never dump an entire dataset into one HTTP response.

**`SCAN` is not a strictly consistent snapshot**: keys mutate mid-scan; handle cursors accurately, tolerate duplicates, and match business needs.

### 14.3. Normal Output Limits Can Be Configured

On dedicated staging/production setups, operators sometimes set nonzero normal `client-output-buffer-limit` to guard RAM. Set too low, it disconnects valid clients receiving legitimate large replies.

Benchmark valid reply sizes, define failure semantics, and plan controlled rollouts/rollbacks.

## 15. Pipelining, Async Commands, and Unconsumed Data

Pipelining cuts round trips, yet allows many replies to stack concurrently.

Suppose Java sends 20,000 `GET`s with 10 KiB average replies:

\[
20{,}000\times10\text{ KiB}\approx195.3\text{ MiB}
\]

That is **potential reply payload** before framing, overhead, and interleaving. If the client drains slowly, both Redis buffer pressure and Java heap pressure surge.

### 15.1. Small Batches, Measure p99, Cap In-Flight

No single batch size fits all workloads. Start with small batches, measure throughput and p95/p99, and scale up gradually while keeping output bytes bounded.

Enforce bounds on:

- Concurrent commands.
- Estimated total response bytes.
- Wait durations.
- JVM queue depth.
- Retry rates.
- Source DB refill capacity on cache misses.

### 15.2. Async Does Not Automatically Create Backpressure

An API returning `CompletionStage`/`RedisFuture` does not stop a tight loop from flooding Redis/Lettuce with hundreds of thousands of calls.

Enforce semaphores, bounded executors, or true reactive backpressure—never switch sync to async expecting memory to regulate itself.

### 15.3. Post-Write Timeouts Leave Unknown Outcomes

If Java sends `INCRBY`/`LPUSH`/`XADD` and the connection times out, you cannot assume the command failed to run. Blind retries risk duplicate side effects.

Use operation IDs, idempotency, or reconciliation. Redis disconnecting a client for output buffer violations can likewise lose replies for already-executed writes.

## 16. Do Blocking Commands, Streams, and Pub/Sub Work the Same Way?

No. All three can involve connections waiting for data, yet buffering and reliability differ fundamentally.

| Model | What Redis does when empty | When consumer is slow | Recovery capability |
| --- | --- | --- | --- |
| **BLPOP/BRPOP** | Blocks connection waiting for List item | Post-pop handling depends on app; item already popped | Requires separate reliable queue pattern |
| **XREAD BLOCK** | Blocks waiting for Stream entries | Consumer proactively reads next entries | Entries remain in Stream until trimmed/deleted |
| **XREADGROUP BLOCK** | Waits for new group entries | Pending Entries List tracks delivered un-ACKed items | Supports reclaim/reprocessing when designed right |
| **Pub/Sub SUBSCRIBE** | Client receives push messages whenever published | Output buffer can climb continuously | No durable replay |
| **Normal GET** | Client sends and receives one reply | Large/complex replies stall draining | Depends on data and retry logic |

### 16.1. blocked_clients Does Not Mean High Output Buffers

A waiting `XREAD BLOCK` receives zero messages until data arrives; a socket does not hold megabytes of pending replies simply because it counts toward `blocked_clients`.

### 16.2. Streams Have PEL Yet Still Have Limits

With consumer groups, un-ACKed entries build the Pending Entries List; if consumers read faster than they process, **PEL, lag, and business backlogs** grow even while Redis output buffers look clean.

Streams still require designing retention (`XTRIM`), pending recovery (`XAUTOCLAIM`/`XCLAIM`), idempotency, and capacity.

### 16.3. Choose Based on Data-Loss Tolerance

If losing messages on subscriber disconnect is unacceptable, Pub/Sub is insufficient. A message broker or Streams with retention/ACK fits better.

If messages are purely cache-invalidation hints that reconnect logic can safely resync, Pub/Sub can fit—provided a fallback exists when notifications drop.

## 17. Capacity Planning: Connections and Pending Memory

Plan **connection count**, **memory**, **bandwidth**, and **consumption throughput** together. An instance well below `maxclients` can OOM if each connection holds huge output; an instance with spare RAM can still disconnect subscribers over slow network links.

### 17.1. Estimating Connection Count

Suppose:

~~~text
Application instances:                    60
Normal Redis connections per instance:     8
Pub/Sub connections per instance:          2
Blocking consumer connections/instance:    2
Admin/metrics connections:                30
Replicas and internal connections:        10
~~~

Steady connection count:

\[
60\times(8+2+2)+30+10=760
\]

760 excludes deploy bursts, parallel reconnects, unclosed old clients, or topology shifts.

Account for **peak overlap** during rolling deployments. When old and new JVMs coexist for several minutes, total connections jump above steady state.

### 17.2. Estimating Client Memory

Suppose 500 connections hold an average of 2 MiB pending memory each:

\[
500\times2\text{ MiB}=1000\text{ MiB}
\]

That is only one component; Redis also needs RAM for dataset, allocator, replication buffers, AOF, RDB COW, kernel sockets, TLS, and fragmentation.

With 2,000 connections averaging just 1 MiB each, client memory alone approaches **2 GiB**.

### 17.3. Estimating Backlog for a Slow Client

Suppose Redis sends replies to a subscriber at 20 MiB/s while the client drains 12 MiB/s:

\[
Q(t)\approx(20-12)\times t=8t\text{ MiB}
\]

After 10 seconds, logical backlog reaches ~80 MiB. **That does not guarantee `omem` reads exactly 80 MiB**, as Redis buffers, kernel buffers, and network layers hold bytes across stages.

### 17.4. Estimating Backlog Drain Time

If a burst leaves a 100 MiB backlog, new reply generation drops to 2 MiB/s, and the client drains 12 MiB/s:

\[
T_{\mathrm{drain}}\approx
\frac{100}{12-2}=10\text{ seconds}
\]

Assuming sustained 12 MiB/s drain throughput, sufficient bandwidth, and no downstream app processing bottlenecks.

### 17.5. Connection Count Is Not CPU Thread Count

One event-driven client can multiplex many commands over a few TCP connections; conversely, blocking commands, Pub/Sub, and transaction isolation need dedicated connections.

**Never set pool size equal to HTTP request threads** without understanding how your driver handles I/O and command semantics.

## 18. Java/Lettuce: Managing RedisClient and Connection Lifecycle

Lettuce supports sharing one `RedisClient` rather than creating new clients/sockets per request.

Simple service example for standalone Redis:

~~~java
import java.time.Duration;
import java.util.Objects;

import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisConnectionService implements AutoCloseable {

    private final RedisClient client;
    private final StatefulRedisConnection<String, String> connection;

    public RedisConnectionService(RedisURI uri) {
        Objects.requireNonNull(uri, "uri");

        this.client = RedisClient.create(uri);
        this.connection = client.connect();
    }

    public String get(String key) {
        RedisCommands<String, String> commands = connection.sync();
        return commands.get(key);
    }

    public void set(String key, String value, Duration ttl) {
        connection.sync().setex(key, ttl.toSeconds(), value);
    }

    @Override
    public void close() {
        try {
            connection.close();
        } finally {
            client.shutdown();
        }
    }
}
~~~

This snippet only illustrates resource lifecycle. Production requires positive-TTL checks, Duration rounding, error handling, TLS, ACLs, timeouts, readiness checks, and Cluster/Sentinel support.

### 18.1. One RedisClient Per Request Is an Anti-Pattern

Bad design:

~~~java
public String getPerRequest(String key) {
    RedisClient client =
        RedisClient.create("redis://localhost:6379");

    try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
        return connection.sync().get(key);
    } finally {
        client.shutdown();
    }
}
~~~

This closes resources cleanly in one isolated call, yet calling it on every HTTP request creates massive connection handshakes, sockets, and thread/event-loop churn.

### 18.2. Separate Connections by Usage Pattern

- **Fast independent commands**: share Lettuce's thread-safe connection model where appropriate.
- **Pub/Sub**: dedicated `StatefulRedisPubSubConnection` for subscriber lifecycle.
- **Blocking List/Streams commands**: dedicated connections so other traffic never stalls.
- **Transactions**: keep context on a dedicated connection without interleaving workflows.
- **Redis Cluster**: use `RedisClusterClient` or Spring Data Redis Cluster connection factories for slot routing.

Never create hundreds of pooled connections chasing "one connection per thread" without measuring actual bottlenecks.

### 18.3. Shared Connections Still Need In-Flight Caps

Even when a connection is thread-safe at the driver level, one million HTTP requests concurrently creating Redis futures will blow up queues, heap, and Redis output buffers. Enforce concurrency caps in the application.

### 18.4. Shutdown and Deployment

During rolling deploys, stop accepting new traffic, drain bounded in-flight commands, close subscriptions/consumers, and release connections cleanly. Ungraceful JVM kills leave dead sockets lingering on the server depending on TCP/network timeouts.

## 19. Java Pub/Sub: Never Block the Event Loop and Enforce Overflow Strategy

A Java subscriber receiving invalidation messages runs a callback per message. If that callback performs heavy work or blocks for hundreds of milliseconds, drain throughput collapses.

Illustrative **bounded queue** example with Lettuce:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.atomic.AtomicBoolean;

import io.lettuce.core.RedisClient;
import io.lettuce.core.pubsub.RedisPubSubAdapter;
import io.lettuce.core.pubsub.StatefulRedisPubSubConnection;

public final class BoundedInvalidationSubscriber
        implements AutoCloseable {

    private final RedisClient client;
    private final StatefulRedisPubSubConnection<String, String> connection;

    private final BlockingQueue<String> pending =
        new ArrayBlockingQueue<>(1000);

    private final AtomicBoolean resyncRequired =
        new AtomicBoolean(false);

    public BoundedInvalidationSubscriber(String uri) {
        this.client = RedisClient.create(uri);
        this.connection = client.connectPubSub();

        connection.addListener(new RedisPubSubAdapter<String, String>() {
            @Override
            public void message(String channel, String message) {
                // Never block the callback waiting for queue space.
                if (!pending.offer(message)) {
                    // Missed invalidation -> local cache can no longer be trusted.
                    resyncRequired.set(true);
                }
            }
        });

        connection.sync().subscribe("cache:invalidations");
    }

    public String pollForProcessing() {
        return pending.poll();
    }

    public boolean needsFullCacheRefresh() {
        return resyncRequired.get();
    }

    public void markRefreshCompleted() {
        resyncRequired.set(false);
    }

    @Override
    public void close() {
        try {
            connection.close();
        } finally {
            client.shutdown();
        }
    }
}
~~~

### 19.1. Why Use offer Instead of put?

**offer** never blocks the callback when the queue is full. Using **put** blocks the message-receiving thread indefinitely, stalling socket reads and causing server-side output backlogs.

This pattern **drops invalidation messages on queue overflow** yet refuses to leave the cache silently stale: it sets a mandatory refresh flag.

### 19.2. A Resync Flag Alone Is Not a Complete Implementation

Production apps also need:

- Worker threads draining the queue at high enough throughput.
- Race handling between refresh execution, new arrivals, and clearing the flag.
- Reconnect handling: **dropped connections also miss messages**.
- Policies to clear the entire local cache or reload from the source of truth.
- Generation/version synchronization so stale clears never mark the cache healthy prematurely.
- Metrics for queue depth, overflow counts, and resubscribe events.
- Safe parsing/validation of message payloads.

Never treat this pattern as an exactly-once business protocol; Pub/Sub offers no durable replay.

### 19.3. Blocking Callbacks Do Not Throttle Publishers

If a publisher emits 5,000 messages/sec while callbacks handle 100/sec, stalling callbacks does not provide reliable business backpressure. Redis disconnects the subscriber on buffer limits, and missed messages are gone forever.

Solutions: lower publish rate/fanout, process faster, coalesce invalidations, or move to Streams/a broker with durable backlogs.

## 20. Client-Side Caching and Invalidation Pushes

Supporting Redis versions offer client-side caching/tracking that pushes invalidation notifications so clients know local caches are stale.

### 20.1. Invalidations Are Also Data That Must Be Drained

If Java receives invalidation pushes while callbacks stall or connections drop, local caches become stale. Output buffer management and reconnect semantics apply equally to client-side caching.

### 20.2. Never Treat Pub/Sub or Tracking Hints as a Durable Change Log

Notifications are not replayable event histories. On disconnect or client overflow, **reset local cache to a safe state**—invalidating key groups or bumping cache generations.

### 20.3. RESP2/RESP3 and Driver Behavior

Redis versions and RESP modes deliver push messages differently. Use a driver supporting the right protocol rather than writing a fragile custom RESP parser for production.

Push/invalidation traffic affects memory and queues; check exact Redis and Lettuce/Spring docs for your versions.

## 21. SLOWLOG, LATENCY, and Network Latency: Avoid Misdiagnosis

Common tools:

~~~bash
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
redis-cli INFO commandstats
redis-cli INFO stats
redis-cli CLIENT LIST
~~~

### 21.1. What Does SLOWLOG Measure?

SLOWLOG captures **server-side command execution time** above the configured threshold, excluding full network transfer and Java processing.

A Java request timing out after 5 seconds with an empty SLOWLOG can be caused by:

- Client waiting to borrow a connection.
- Slow network connect/TLS handshake.
- Giant reply still transferring over the network.
- Blocked client event loop.
- Proxy-side timeout.
- Redis busy with work outside slowlog command entries.
- Request never reached Redis.

**Never use an empty SLOWLOG to claim Redis and the network are healthy.**

### 21.2. LATENCY Reflects Server Events

`LATENCY LATEST`/`DOCTOR` expose internal Redis latency events when monitoring is enabled and supported.

~~~bash
redis-cli LATENCY LATEST
redis-cli LATENCY DOCTOR
~~~

Never rely solely on `LATENCY LATEST` to deduce RTT, packet loss, or Java response parsing time.

### 21.3. INFO commandstats

`INFO commandstats` shows command counts and relative execution costs; useful for spotting heavy `HGETALL`/`SMEMBERS`/`LRANGE`.

Still, it **does not measure per-client reply sizes**; pair with workload telemetry and network metrics.

### 21.4. End-to-End Time Decomposition

~~~text
Total Redis call latency =
  connection/pool wait
  + client-side queueing
  + network request
  + server wait/execute
  + network response
  + client-side decode/processing
~~~

This is a logical breakdown; stages can overlap under pipelining/async execution. Instrument phases or use tracing instead of blindly bumping command timeouts.

## 22. Redis Cluster/Sentinel: Per-Node Connections and Failover Behavior

In Redis Cluster, apps connect to multiple nodes to route by hash slot. Size connections across **JVM count, node count, primary/replica roles, pools, and background monitoring**.

### 22.1. maxclients Is a Per-Redis-Process Limit

Each Redis node enforces its own connections and `maxclients`. One primary can hit connection exhaustion while siblings have plenty of headroom.

A dashboard showing **cluster-wide average `connected_clients`** hides single-node saturation.

### 22.2. Resharding and Failover Cause Connection Churn

When topology shifts, Cluster-aware clients refresh topology and reconnect. If hundreds of JVMs do this simultaneously, connection setup/backlog bursts spike.

Use jittered reconnection, bounded retries, and spare headroom—not just raising `tcp-backlog`.

### 22.3. Sentinel Also Uses Management Connections

With Redis Sentinel, apps maintain connections to Sentinels for primary discovery and to Redis nodes for commands. During failover, close/transition old pools cleanly so stale connections don't linger.

### 22.4. Slow-Reading Replicas Impact Primary Memory

A slow replica on another node swells replication buffers on the primary. Inspect both primary and replica nodes, not just Java clients issuing requests when primary RAM rises.

### 22.5. Managed Redis

Managed Redis services may hide `CONFIG SET`, `CLIENT KILL`, or certain memory fields and enforce connection limits at a proxy/service layer. Follow provider quotas, dashboards, and runbooks instead of inferring `maxclients` solely from Redis version.

## 23. Security and Dangerous Operational Actions

Never expose Redis ports publicly. Malicious connections can exhaust descriptors, bloat query buffers, or leave output replies unread—causing DoS before executing any mutating command.

### 23.1. ACL, TLS, and Network Isolation

- Restrict network access to Redis.
- Enforce Redis ACLs and TLS per threat model.
- Restrict dangerous commands like `CONFIG` and `CLIENT KILL`.
- Keep credentials and sensitive client addresses out of unapproved logs.
- Alert on connection floods, auth failures, and bandwidth anomalies.

### 23.2. CLIENT KILL Can Interrupt In-Flight Operations

Redis has an admin command:

~~~redis
CLIENT KILL ID 42
~~~

**Never test this in production.** A connection may hold writes already executed whose replies have not reached the client. Killing it leaves Java with errors/timeouts and unknown outcomes for non-idempotent operations.

### 23.3. CLIENT PAUSE Is Not a Harmless Check

`CLIENT PAUSE` stalls command processing across clients and is unsafe for testing incidents in production. Run fault injection only in dedicated test Redis instances.

### 23.4. Raising Buffers Does Not Stop Attacks

If a client intentionally triggers huge replies and refuses to read them, raising hard limits hands the attacker more server RAM. Enforce auth, limits, workload isolation, monitoring, and strict eviction/disconnect policies.

## 24. Runbook: Too Many Connections or Growing Output Buffers

When apps report Redis timeouts/connection resets, **gather evidence and classify the cause before editing configs**. Multiple causes can fire together—e.g., failover triggering a reconnect storm while the server nears `maxclients` and a replica runs full resync.

### Step 1 — Identify Node, Version, and Impact Scope

~~~bash
redis-cli INFO server
redis-cli INFO replication
redis-cli INFO clients
~~~

Record:

- Standalone, Sentinel, or Cluster.
- Primary/replica role and node address.
- Redis version and uptime.
- Incident start time vs. deploys/failovers/network events.
- Whether errors affect all Java instances or one AZ/service.

Never apply one node's assumptions cluster-wide when only one shard is affected.

### Step 2 — Did We Hit Connection Limits?

~~~bash
redis-cli CONFIG GET maxclients
redis-cli INFO clients
redis-cli INFO stats
~~~

Check `connected_clients` and `delta(rejected_connections)`. On the host, inspect open FDs, ulimit/service limits, TCP listen queue overflows, and connect errors.

If `connected_clients` hits the cap, audit JVM count and connections per JVM rather than raising `maxclients` over a leak.

### Step 3 — Are Client Output Buffers Growing?

~~~bash
redis-cli CLIENT LIST TYPE NORMAL
redis-cli CLIENT LIST TYPE PUBSUB
redis-cli CLIENT LIST TYPE REPLICA
redis-cli INFO memory
~~~

Look for rising `omem`, `oll`, `obl`, and `tot-mem` and identify affected client classes:

- NORMAL: huge replies, backed-up pipelines, app failing to read.
- PUBSUB: fanout rate exceeding subscriber drain speed.
- REPLICA: slow network/replica I/O risking resync loops.

Never treat `omem=0` at one instant as proof no buffer spike occurred.

### Step 4 — Are Query/Input Buffers Too Large?

If `qbuf`/`qbuf-free` are high, inspect payload sizes, request framing, pipeline command counts, and version-specific input buffer limits.

One client sending giant payloads causes memory spikes with zero pending output. Changing output buffer limits has zero effect here.

### Step 5 — Is Redis Running Slow Commands?

~~~bash
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
redis-cli INFO commandstats
~~~

Compare server-side execution against end-to-end call latency. If SLOWLOG is clean while Java times out and `omem` climbs, investigate network/client processing before optimizing Redis algorithms.

### Step 6 — Is the Network or Application Event Loop Slow?

Gather:

- Redis outbound / Java & replica inbound network throughput.
- RTT, packet loss, TCP retransmissions.
- Java event-loop latency and thread dumps.
- Long callbacks, GC pauses, and queue depths.
- Individual response/message sizes.
- Pipelined in-flight commands and pool wait times.

If Java decoders or Pub/Sub callbacks block, the Redis server may have zero slow commands.

### Step 7 — Check Memory Headroom and Limits

~~~bash
redis-cli CONFIG GET client-output-buffer-limit
redis-cli CONFIG GET maxmemory-clients
redis-cli INFO memory
~~~

If `maxmemory-clients` is unsupported on your version, note its absence rather than assuming `0`. Estimate worst-case `clients × pending bytes`, RSS, and AOF/replication headroom.

### Step 8 — Prioritize Root-Cause Fixes

| Diagnosis | Priority action |
|---|---|
| Too many connections from leak | Reuse, close cleanly on lifecycle end, cut churn |
| Autoscaling connection bursts | Lower per-JVM peak, jitter reconnects, add controlled headroom |
| Slow Pub/Sub callback | Bounded queue, non-blocking callback, fast/coalesced processing, fallback on lost hints |
| Oversized normal replies | Pagination, field projections, payload caps |
| Unbounded pipelining | Batch size caps, semaphores/in-flight limits, backpressure |
| Slow replica | Network, replica CPU/disk, backlog, and full-sync planning |
| TCP accept backlog overflow | Check listen backlog/kernel network and accept rates |
| Genuinely slow Redis command | Optimize command/data structure, verify SLOWLOG/LATENCY |
| High aggregate client memory | Trim connections/queues, evaluate `maxmemory-clients` where supported |
| Redis memory near cgroup limit | Capacity planning, split workloads, don't just raise buffers |

### Step 9 — Controlled Rollout and Verification

When adjusting limits, validate in **staging/canary**:

1. Set SLOs: connection errors, p99, max client memory, acceptable message loss.
2. Measure baseline connections, `omem`, network, and API latency.
3. Change one key variable at a time.
4. Run representative load, including slow consumers and reconnect bursts.
5. Verify zero OOM-kills, reconnect storms, or business data loss.
6. Keep rollback and post-rollback verification ready.

### Step 10 — Conclude with Metrics

Evaluate changes by:

- `rejected_connections` delta.
- Peak `connected_clients` and per-node distribution.
- Output buffer growth/drain rates.
- Client disconnect counts and log reasons.
- Pub/Sub overflow / consumer lag.
- Replica full/partial sync frequency.
- Java and Redis heap/RSS.
- Redis p95/p99 and HTTP API p95/p99.
- Database refill load and business correctness.

## 25. Case Study: Slow Pub/Sub Subscribers Triggering Mass Disconnects

An e-commerce system uses Redis Pub/Sub to push cache invalidations across Java services:

~~~text
Redis Pub/Sub message size:        4 KiB average
Publish rate:                      5,000 messages/s
Java subscriber instances:         20
Pub/Sub hard output limit:         32 MiB (illustrative)
Pub/Sub soft limit:                8 MiB / 60 seconds
Some JVMs have callback runtime:   300 ms/message
~~~

### 25.1. Fanout Produces Huge Output

Each subscriber receives logical payload near:

\[
4\text{ KiB}\times5000\approx19.5\text{ MiB/s}
\]

Across all 20 subscribers, aggregate payload approaches:

\[
20\times19.5\approx390.6\text{ MiB/s}
\]

These are **theoretical payload figures**, before protocol/network overhead or implementation details.

### 25.2. 300 ms/Message Callbacks Are Far Too Slow

Processing sequentially at 300 ms/message yields throughput of roughly:

\[
1/0.3\approx3.3\text{ messages/s}
\]

This trails far behind the 5,000 messages/s arriving. Unless Java decouples socket reads from heavy processing, connections lose the ability to drain.

### 25.3. Can Raising Hard Limit from 32 MiB to 512 MiB Save It?

Not at the root cause. As long as subscribers lag behind, backlogs grow relentlessly. A higher limit lets Redis hold more RAM before disconnecting; across 20 stalled subscribers, OOM risk surges.

### 25.4. Fixes in Priority Order

1. Confirm whether **callback threads** block the event loop using tracing/thread dumps.
2. Decouple socket I/O from cache invalidation work; callbacks only enqueue non-blockingly.
3. Bound queues; if an invalidation drops, flag the local cache untrusted and refresh safely.
4. Coalesce duplicate-key messages or emit generation/bucket events where semantics fit.
5. Shrink message sizes, stripping unneeded payload fields.
6. Partition Pub/Sub topology appropriately (sharded Pub/Sub in Cluster where suitable).
7. If replay/ACK is required, migrate to Redis Streams or an appropriate broker.
8. Re-measure p99, overflow counts, Redis `omem`, and reconnect frequency.

### 25.5. Fixes Must Never Leave Caches Silently Stale

If Pub/Sub is the sole signal for data changes, any disconnect leaves local caches **indefinitely stale** without TTLs/fallbacks or resync logic. Fixes must protect correctness, not just keep `connected_clients` steady.

## 26. Alerting, Dashboards, and Operational Capacity Policy

A proper dashboard covers:

| Group | Signals to measure | Question |
| --- | --- | --- |
| Connection count | `connected_clients`/`maxclients` per node | Which node nears limit? |
| Connection churn | `total_connections_received` and `rejected_connections` deltas | Is there a reconnect storm/leak? |
| Client buffers | max/percentile `omem`, `oll`, `qbuf`, `tot-mem` by class | Which client class holds RAM? |
| Aggregate client memory | `mem_clients_normal` and `maxmemory-clients` if supported | Are many clients collectively burning RAM? |
| Redis memory | `used_memory_rss`, `mem_not_counted_for_evict` | Is host/container OOM looming? |
| Network | Outbound/inbound throughput, loss, RTT, retransmits | Are clients slow due to network? |
| Pub/Sub | Message rate, subscription count, queue depth, overflows | Are subscribers keeping up? |
| Replication | Offset gap, buffers, `sync_full`/`partial` | Is a replica stuck in full-resync loops? |
| Commands | `SLOWLOG`, `INFO commandstats`, `LATENCY` | Are commands genuinely slow? |
| Java | Pool waits, in-flight, event-loop delay, heap/GC | Is the app draining fast enough? |
| Availability | Connection errors, API error rate, p99 | How are users impacted? |

### 26.1. Track Peaks, Not Just Averages

One Pub/Sub connection holding 500 MiB alongside 999 connections at 0 MiB averages 0.5 MiB/connection—hiding the slow consumer. Track **max/percentiles and top offenders** over time with controlled sampling.

### 26.2. Annotate Timeline Events

- Java deploys/restarts.
- Redis restarts/failovers.
- Cluster resharding or node autoscaling.
- AOF rewrites / BGSAVE / replication full syncs.
- Batch jobs / marketing campaigns.
- TLS/proxy/firewall changes.
- Connection/buffer limit edits.

Coinciding timestamps do not prove causality alone, yet dramatically narrow investigation scope.

### 26.3. Actionable Alerts

- `connected_clients` approaching effective `maxclients` and climbing.
- `rejected_connections` climbing continuously.
- Any output buffer class staying elevated and rising.
- Aggregate client memory / RSS nearing budget.
- Rising Pub/Sub overflows or resubscribes.
- Repeated replica disconnects and `sync_full` loops.
- Java pool acquisition timeouts or blocked event loops.
- API p99 breaching SLO.

Never alert on "Redis has 1,000 clients" when normal baseline runs 5,000 clients with plenty of headroom.

## 27. Practice Exercises on Local/Staging Redis

Run strictly on **isolated test Redis with synthetic data**, never production. Examples use `localhost:6379`; adjust to your lab. Never open tens of thousands of connections or generate multi-GiB replies just to hit limits; use small tests and scale with formulas.

### Exercise 1 — Inspect Client Limits

~~~bash
redis-cli CONFIG GET maxclients
redis-cli INFO clients
redis-cli INFO stats
~~~

Record `maxclients`, `connected_clients`, and `rejected_connections`. Why can Redis `maxclients` still be capped by OS file descriptors?

### Exercise 2 — Client Name and Connection Info

From `redis-cli` connected to test Redis:

~~~bash
redis-cli CLIENT SETNAME perf-010-lab
redis-cli CLIENT GETNAME
redis-cli CLIENT INFO
~~~

Identify `id`, `age`, `idle`, `addr`, `qbuf`, `omem`, `oll`, and `tot-mem` if supported. Which fields change as the client sends commands?

### Exercise 3 — Group Connections by Class

~~~bash
redis-cli CLIENT LIST TYPE NORMAL
redis-cli CLIENT LIST TYPE PUBSUB
redis-cli CLIENT LIST TYPE REPLICA
~~~

If the lab has no replicas/subscribers, those lists will be empty. Never spin up production replicas just to test.

### Exercise 4 — Interpret Hard and Soft Limits

Given:

~~~conf
client-output-buffer-limit pubsub 32mb 8mb 60
~~~

Analyze: (a) 6 MiB buffer for two minutes; (b) 10 MiB for 5 seconds then dropping to 1 MiB; (c) 10 MiB continuously for 65 seconds; (d) 36 MiB in one second. When does Redis disconnect the client and which limit fires?

### Exercise 5 — Compute Pub/Sub Fanout

One publisher sends 1,000 messages/s, 16 KiB each, to 12 subscribers:

\[
1000\times16\times12=192000\text{ KiB/s}
\]

Convert to MiB/s. Why can the network saturate even when one publisher's message rate looks moderate?

### Exercise 6 — Separate Query Buffers from Output Buffers

Two simulated lines:

~~~text
id=91 qbuf=8388608 obl=0 oll=0 omem=0
id=92 qbuf=0 obl=0 oll=100 omem=52428800
~~~

Which connection holds input/request bytes, and which holds pending replies? Why does raising `client-output-buffer-limit` fail to fix the first case?

### Exercise 7 — Read `rejected_connections` Delta

Run:

~~~bash
redis-cli INFO stats
~~~

If the counter climbs from 20 to 35 after five minutes, how many rejected connections occurred in that window? If Redis restarted in between, why can't you subtract normally?

### Exercise 8 — Investigate a Connection Leak

20 JVM services should each hold five connections, yet `connected_clients` grew from 120 to 900 over several hours while QPS stayed flat. Outline an investigation plan using client names, age/idle, `RedisClient` lifecycles, deploys, and TCP telemetry.

### Exercise 9 — SLOWLOG vs. Java Timeouts

~~~bash
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
redis-cli INFO commandstats
~~~

If Java times out after two seconds while Redis spent only two milliseconds executing the command, list at least five other causes and metrics to collect.

### Exercise 10 — Shrink Reply Sizes

On test Redis:

~~~bash
redis-cli HSET lab:perf:profile:1 name Alice city Hanoi version 3
redis-cli HGETALL lab:perf:profile:1
redis-cli HMGET lab:perf:profile:1 name version
~~~

Compare `HGETALL` with fetching only needed fields. For large Lists, Sorted Sets, and Streams, propose pagination/cursors or `COUNT`.

### Exercise 11 — Estimate Pipeline Replies

A Java batch sends 10,000 `GET`s averaging 12 KiB replies. Payload estimates ~**117 MiB**. Propose a smaller batch size and an in-flight byte cap while monitoring both JVM and Redis memory.

### Exercise 12 — Estimate Connections Under Autoscaling

Given:

~~~text
JVM instances:                    80
API connections/JVM:               6
Pub/Sub connections/JVM:           2
Blocking consumer connections/JVM: 1
Admin/replication reserve:       100
~~~

Steady connections: \(80\times(6+2+1)+100=820\). If rolling deployments temporarily run 1.5× JVMs, how many connections should you budget? Why must OS FD limits still be checked?

### Exercise 13 — Bounded Pub/Sub Queue in Java

Test `BoundedInvalidationSubscriber` from Section 19. Push more than 1,000 invalidation messages, verify `resyncRequired` flips true, and design the cache refresh flow on reconnect/overflow.

### Exercise 14 — Pub/Sub vs. Streams

A system emits 5,000 notifications/s requiring consumer ACKs and replay after downtime. Explain why Pub/Sub falls short and outline a Redis Streams design: `XADD`, `XREADGROUP`, `XACK`, pending recovery, and retention.

### Exercise 15 — Slow Replica

A primary writes 18 MiB/s, a replica drains 6 MiB/s, and backlog is 256 MiB. Compute the logical backlog growth of 12 MiB/s; explain why the replication backlog helps **reconnects** whereas output buffers relate to **currently connected slow-reading replicas**.

### Exercise 16 — maxmemory-clients

Suppose 1,500 clients each use ~1 MiB; total memory is ~1.5 GiB without any client hitting output hard limits. Explain the role of aggregate limits on supporting Redis versions, and why evicting clients can cause errors or lost Pub/Sub messages.

### Exercise 17 — Design Production Capacity

A Redis Cluster has four primaries, 80 Java instances, Pub/Sub cache invalidation, and six read replicas. Plan:

- Connection budgets and OS file descriptors per node.
- Normal/replica/pubsub output limits and client memory budgets.
- Metrics for `qbuf`, `omem`, `tot-mem`, RSS, network, and pool waits.
- Fallback when Pub/Sub reconnects lose invalidations.
- Bounded pipelines, queues, and concurrency.
- Idempotency when non-idempotent writes lose replies.
- Canary rollout, rollback, and SLO verification.

## 28. Self-Assessment Questions

1. Does fast Redis command execution guarantee Java receives replies fast?
2. What does `maxclients` cap?
3. Does `maxclients` equal the number of online HTTP users?
4. Why can OS file descriptor limits sit lower than desired `maxclients`?
5. Does raising `maxclients` automatically raise Redis throughput?
6. How does `tcp-backlog` differ from `maxclients`?
7. Does `tcp-keepalive` replace command timeouts?
8. How does connection timeout differ from pool acquisition timeout?
9. What data sits in the query buffer?
10. What data sits in the output buffer?
11. How do `qbuf` and `omem` in `CLIENT LIST` differ?
12. Does `omem` capture the entire kernel TCP send buffer?
13. How do hard limits and soft limits differ?
14. What does `pubsub 32mb 8mb 60` mean?
15. Does `normal 0 0 0` guarantee clients can never cause an OOM?
16. Why do replica and Pub/Sub clients have separate output buffer classes?
17. How does `maxmemory-clients` differ in scope from `client-output-buffer-limit`?
18. Is `maxmemory` a strict RSS ceiling?
19. Is rising `connected_clients` enough proof of a connection leak?
20. How must `rejected_connections` be measured over a window?
21. What does `CLIENT LIST TYPE PUBSUB` help investigate?
22. Why does a single `omem=10 MiB` reading not prove a slow consumer?
23. Does `blocked_clients` count slow-reading Pub/Sub subscribers?
24. Why can `HGETALL` produce an oversized reply?
25. Does `SCAN` produce a consistent snapshot?
26. What issues can pipelining hundreds of thousands of `GET`s cause?
27. Do async clients automatically enforce in-flight caps?
28. Does Pub/Sub replay messages missed while a subscriber was disconnected?
29. How do heavy callbacks stall a subscriber from draining its socket?
30. What strategy does a bounded queue overflow need so caches don't stay silently stale?
31. What recovery mechanism do Streams consumer groups have that Pub/Sub lacks?
32. How does the replication backlog differ from replica output buffers?
33. Why can a replica fall into repeated disconnect and full-sync loops?
34. Does `mem_clients_slaves=0` prove replication uses zero RAM?
35. Does SLOWLOG include network transfer and Java decoding time?
36. Does `LATENCY LATEST` measure TCP RTT?
37. Why can `CLIENT KILL` leave write outcomes uncertain?
38. Does Redis Cluster share one global `maxclients` across the whole cluster?
39. How do rolling deployments and failovers create connection storms?
40. When is raising output buffers reasonable vs. shrinking payloads or speeding up consumers?
41. What is the benefit of naming clients by service, and what data must be kept out?
42. If a subscriber receives 20 MiB/s yet processes only 2 MiB/s, what risks arise?
43. Why must API p99 and Redis memory be monitored together?
44. If a connection drops after `INCRBY`, why must you not retry blindly?
45. Which dashboard metrics separate connection limits, slow consumers, and slow commands?

## 29. Summary and Operational Checklist

To keep Redis performing steadily across many clients, verify:

1. **Connection counts:** track `connected_clients`/`maxclients` per node, OS FDs, and headroom for deploys/reconnects.
2. **Where bytes accumulate:** high `qbuf` points to requests; high `omem`/`oll` points to pending replies; kernel socket bytes are a separate layer.
3. **Class-based policies:** normal, replica, and pubsub carry distinct risks; match hard/soft limits to workloads and memory budgets.
4. **Slow-consumer root cause:** when bytes generate faster than consumers drain long-term, raising buffers merely delays disconnects.
5. **Java lifecycles:** reuse `RedisClient`, isolate Pub/Sub/blocking connections, bound pipelines/batches/queues, and add fallbacks for missed invalidations.
6. **Accurate metrics:** combine `INFO clients/stats/memory`, `CLIENT LIST`, `SLOWLOG`, `LATENCY`, and host/network/client telemetry.
7. **Preserve correctness:** Pub/Sub lacks durable replay; replicas can trigger resyncs; timeouts or disconnects after writes leave uncertain outcomes.

**Key takeaway:** **`maxclients`** caps **connection counts**, **`client-output-buffer-limit`** caps **per-connection reply memory by class**, and **`maxmemory-clients`** (where supported by Redis version) caps **aggregate client memory within its scope**. Slow consumers can swell output buffers even when Redis executes commands instantaneously. Cut payloads/fanout, speed up readers, apply bounded backpressure, and track trends over time—never just raise limits and let RAM grow unchecked.

Official references: [Redis client handling](https://redis.io/docs/latest/develop/reference/clients/), [Redis configuration](https://redis.io/docs/latest/operate/oss_and_stack/management/config/), [CLIENT LIST](https://redis.io/docs/latest/commands/client-list/), [INFO](https://redis.io/docs/latest/commands/info/), [SLOWLOG](https://redis.io/docs/latest/commands/slowlog/), and [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/).
