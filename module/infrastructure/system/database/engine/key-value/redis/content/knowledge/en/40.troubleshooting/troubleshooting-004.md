# Timeouts, Blocking Commands, Big Keys, and Hot Keys

A timed-out Redis request may have waited too long in a connection pool, queued behind a blocking command on the same connection, transferred a massive payload, or contended for resources with a heavily accessed key. The Redis server may also have executed the command while the response failed to reach the client on time.

Therefore, a timeout is a symptom of an exceeded deadline, not a root-cause diagnosis. Measure each segment of the path, distinguish commands waiting for data from slow-executing commands, and check which keys drive load by size or frequency.

This lesson uses Redis 7.2 as the baseline for concepts and observation commands, with Java application examples using Lettuce or Jedis. Specific timeout, pooling, and error-decoding options must still be cross-checked against the deployed client.

## 1. A Request Can Wait in Many Places

```text
Request enters application
    -> waits for executor or concurrency limit
    -> waits to borrow a connection when pooling
    -> connects/TLS/authenticates if needed
    -> waits to send and transmit command
    -> Redis waits or executes
    -> transmits and decodes response
    -> runs callbacks or maps DTO
    -> returns result to caller
```

Measuring around the entire Java call reflects more parts than Redis command execution time. Conversely, Redis's slow log does not measure pool wait, network, response processing, and Java-side callbacks.

Timeout types to distinguish:

| Type | What to check |
|---|---|
| Connect timeout | DNS, route, endpoint, handshake, and connection setup load per API |
| Pool wait timeout | Borrowed resources, lease hold times, and waiters |
| Command/read timeout | Command and response path per client semantics |
| Business deadline | Total workflow time, including retries and downstream calls |
| Redis blocking command timeout | Data wait time intentionally requested by the application |

Do not treat these timeouts as one single value. Nor should you assume the library's command timeout covers every step before the command is sent.

## 2. Four Phenomena Commonly Lumped Together as "Redis Is Blocked"

| Phenomenon | What is actually held | Example |
|---|---|---|
| Synchronous Java API | Calling thread must wait for result | `jedis.get(key)` |
| Redis blocking command | Connection waits for data condition | BLPOP, XREADGROUP BLOCK |
| Long-running Redis work | Node/shard processing resources are busy | Long script, huge HGETALL, freeing large structure |
| Client-side I/O thread held | Other callbacks or work on that thread slow down too | Synchronous JDBC call inside a Lettuce callback |

A waiting BLPOP does not automatically stop Redis from serving other connections. However, commands sharing an improperly isolated connection path may have to wait behind it.

Redis uses a processing model where many command execution tasks still contend for the node's main processing resource. I/O threading features do not mean adding sockets makes every heavy command run in parallel independently.

Separating connections solves one group of causes. Optimizing heavy commands and bounding load solves other groups.

## 3. Initial Evidence Collection

Record within the error time window:

- Timeout type and underlying exception cause.
- Command, workload type, and namespace, avoiding logging sensitive payloads.
- Pool wait time, lease hold duration, and in-flight command count.
- Java-side CPU, network, memory, GC, and event-loop delay when metrics exist.
- Redis-side CPU, network, memory, persistence, and replication.
- Which partition/node is slow, and whether failover or slot movement occurred.
- Request/response sizes and prominent key patterns within authorized scope.

Useful Redis observation commands:

```redis
INFO clients
INFO commandstats
INFO stats
INFO memory
INFO persistence
INFO replication
SLOWLOG GET 20
LATENCY LATEST
```

The latency monitor must be appropriately configured for data to exist. An empty result does not prove there is no latency.

Slow logs can contain arguments or sensitive data details. Fetch only the needed scope, handle output under proper permissions, and do not dump everything into CI logs or public dashboards.

## 4. Read Metrics Within Their True Scope

### 4.1. Slow Log

Slow log helps find commands that took long to execute inside Redis. It is not the total latency perceived by users.

If slow log is low while Java-side command latency is high, inspect the pool, network path, payload, decoding, callbacks, and client load. If many small commands slow down together during one heavy command, that command may have held node resources and forced other commands to wait before execution.

### 4.2. Commandstats

Per-command counters reveal frequency and aggregate cost. Compute windowed deltas. Averages since server startup can mask a spike over the last few minutes.

Commandstats does not automatically reveal which key is a hot key. Many GET commands could be spread across millions of keys or concentrated on a single key.

### 4.3. Blocked Clients

Rising `blocked_clients` can be normal if the system has many waiting BLPOP or Streams readers. It does not mean all Redis connections are stuck.

Check whether they are expected readers, whether they exhaust a shared pool, and whether clean stop/recovery paths remain.

### 4.4. Aggregate Metrics Do Not Replace Partition Metrics

A Cluster with low overall CPU can still have one overloaded shard. A key always belongs to one slot, so its concentrated load can be hidden by cluster-wide averages.

## 5. Diagnose Blocking Commands and Connection Pools

Consider two commands:

```redis
BLPOP jobs:email 2
XREADGROUP GROUP invoice-v1 invoice-worker-1 BLOCK 2000 COUNT 20 STREAMS orders:stream >
```

BLPOP uses a wait time in seconds, whereas XREADGROUP BLOCK uses milliseconds. A value of 0 means wait indefinitely per command.

If the client timeout is shorter than the time Redis was asked to wait, workers may time out repeatedly even though the server behaves correctly. Configure budgets appropriate to blocking duration plus margin, rather than applying the same short cache-request deadline to every workload.

A common scenario:

```text
pool has 16 connections
16 workers hold connections for long BLPOP waits
new GET request waits on pool
GET times out before ever reaching Redis
```

Redis itself may be very idle. Increasing server CPU or optimizing GET will not fix all leases being held.

Remediation may involve dedicated connections/pools for blocking readers, capping reader counts, short leases for interactive commands, and bounded pool wait times.

With Lettuce, a shared connection for independent commands should not arbitrarily carry both blocking readers and latency-sensitive requests. With Jedis, a pool can be shared, yet a borrowed Jedis instance must remain scoped and never shared across threads.

## 6. Measure Pool Wait Separately in Java

An illustrative snippet with Jedis:

```java
long borrowStarted = System.nanoTime();
Jedis borrowed;
try {
    borrowed = pool.getResource();
    metrics.borrowSucceeded(System.nanoTime() - borrowStarted);
} catch (RuntimeException borrowFailure) {
    metrics.borrowFailed(System.nanoTime() - borrowStarted);
    throw borrowFailure;
}

try (Jedis jedis = borrowed) {
    long commandStarted = System.nanoTime();
    try {
        return jedis.get(key);
    } finally {
        metrics.commandFinished(System.nanoTime() - commandStarted);
    }
}
```

`metrics` is an application abstraction and must record both outcomes and error types per contract. Time around `get` still includes network and client processing, not solely Redis CPU.

Do not place full individual keys into metric labels. Use bounded workload/pool/command labels, then use sampled logs or traces to correlate specific requests.

If pool wait dominates the deadline, inspect lease hold times and connection leaks before increasing pool size. If a lease is held while calling an external API that does not need Redis, narrowing the borrow scope addresses the real cause better.

## 7. Big Keys Are a Byte or Element-Count Problem

A key can be large in multiple ways:

| Type | Large shape to watch |
|---|---|
| String | One value with very many bytes |
| Hash | Many fields or very large field values |
| List | Many elements or large elements |
| Set | Many members and corresponding overhead |
| Sorted Set | Many members, scores, and management structures |
| Stream | Many entries, large payloads, and related group/pending state |

There is no single byte threshold valid for every system. A few MiB payload may already be too large for a low-latency API, whereas a large collection accessed boundedly on a background path might be acceptable.

A large key does not make every command on it equally expensive. Fetching element count or accessing one element via an appropriate structure can be lighter than reading the whole key. Examine the exact command, result size, and how Java code uses it.

For example, a GET has a fast key lookup yet still transmits and decodes the entire large value. A small server execution time does not prove that payload is cheap end-to-end.

## 8. Commands That Easily Turn Big Keys into Timeouts

| Operation | Risk with large data | Direction to review |
|---|---|---|
| GET very large value | Bandwidth, buffers, decoding, and GC | Shrink payload, split data by read needs |
| HGETALL | Returns all fields/values | Read only needed fields or scan with control |
| SMEMBERS | Returns all members | Bounded queries or model change |
| Very wide LRANGE/ZRANGE | Large result set and work scaling with elements | Limit range to actual need |
| Unbounded XRANGE | Fetches many entries/payloads | Batch with COUNT and clear read workflow |
| DEL large structure | Freeing work can cause latency | Consider UNLINK and appropriate cleanup rate |
| Script looping over many elements | Holds node resources while script runs | Bound data and work per invocation |

HSCAN, SSCAN, and ZSCAN help process by cursor, yet COUNT is only a hint and some encodings may return more elements than callers expect. Scanning while data changes also does not provide a snapshot or strictly stable business pagination.

Do not merely replace HGETALL with a scan loop running to completion inside the same request and conclude total work dropped. Limit the elements actually processed to the goal.

## 9. Find Big Keys Under Control

Within a narrowed namespace:

```redis
SCAN 0 MATCH cache:* COUNT 100
TYPE cache:product:815
MEMORY USAGE cache:product:815 SAMPLES 5
```

Per-type measurements:

```redis
STRLEN string:key
HLEN hash:key
LLEN list:key
SCARD set:key
ZCARD sorted-set:key
XLEN stream:key
```

Element count and byte count answer different questions. A Hash with few fields where one field holds a huge document can still be a big key.

`MEMORY USAGE` with sampling measures according to Redis's memory accounting, not exact network payload size. Avoid fully measuring every giant structure simultaneously when the system is already overloaded.

Big-key scanning tools must also be understood properly: some tools prioritize element counts rather than measuring bytes. Do not use a report without knowing its criteria to decide deletions or data splitting.

## 10. Hot Keys Are a Frequency and Concentrated-Cost Problem

A hot key can be tiny yet accessed excessively. A 64-byte key receiving most traffic can heat up a shard, while a rarely accessed large key creates no comparable load.

Evaluate key load by:

```text
access count
× cost per operation
× request/response size
```

There is also contention when many writers update the same state, conflict retries, and sequential command execution.

Common hot key examples:

- Global configuration read by every request.
- System-wide counters.
- A continuously updated leaderboard.
- Product details during a major campaign.
- A Hash aggregating sessions for very many users.

A key that is both large and hot combines high per-read cost with high frequency, straining network as well as CPU/client buffers.

## 11. Find Hot Keys with Appropriate Evidence

Observation sources can include:

- Sampling at the application adapter by logical key or namespace.
- Tracing a fraction of requests along with size and command.
- Frequency counters designed with a bounded number of tracked keys.
- Metrics from the Redis service or supported tools per configuration.
- LFU frequency info if the system uses an appropriate policy.

The `redis-cli --hotkeys` tool relies on LFU info and requires the corresponding policy condition. It is not a universal hot-key meter for every Redis setup. Do not switch the eviction policy of critical data solely so the tool can collect stats.

MONITOR incurs overhead and exposes arguments/payloads. If used in a controlled investigation, it must have tight scope and short duration; never treat it as a default continuous metric source.

INFO commandstats and keyspace hits/misses do not break down by key. They guide direction, yet require additional sources to pinpoint a specific key.

## 12. Handle Big Keys According to Access Path

Options to consider:

- Split a large object into parts read independently by real need.
- Partition a huge collection into size-bounded buckets.
- Keep small IDs or summaries on the request path, moving full content to a suitable path.
- Cap ranges, batches, and total response bytes.
- Prune old data via retention instead of letting it grow unboundedly.
- Use UNLINK when deleting large keys if that mechanism fits latency goals.

UNLINK unlinks keys and frees data in the background via Redis's mechanism, not a guarantee that all RAM returns immediately. Monitor lazy free, background CPU, and memory when cleaning up many keys.

Compression reduces transfer and storage bytes yet adds encode/decode CPU, contract complexity, and full-payload read costs. Measure end-to-end; do not compress every value blindly just because timeouts appeared.

Splitting keys also adds overhead, read round trips, and consistency requirements. Design must reflect how the application reads/writes, not merely achieve smaller key sizes on a report.

## 13. Read Hot Keys and Write Hot Keys Differ

### 13.1. Read Hot Keys

Several options:

- Local L1 cache with appropriate TTL or invalidation.
- Coalesce concurrent loads for the same key within a designed scope.
- Read from replicas if replication lag is acceptable.
- Store summary copies or distribute read replicas when update rules are clear.

L1 can introduce stale data and different instances holding different results. Replica reads may violate read-after-write. Those trade-offs must sit inside the contract, never hidden behind QPS-reduction goals.

### 13.2. Write Hot Keys

Adding read caches does not reduce updates to a global counter. You may need batched updates, sharded counters, or domain partitioning.

However, summing multiple sub-counters does not automatically yield a globally atomic snapshot. A rate limiter requiring strict limits may not tolerate approximate algorithms or delayed updates. Pick a model based on the invariants to preserve.

One key belongs to only one slot. Adding Cluster nodes or moving slots can shift a hot spot to another node, yet cannot split that key's work across multiple shards. To distribute load, change the key model and clearly maintain aggregation/update semantics.

If you create multiple buckets yet use the same hash tag for all of them, they can still land in the same slot and fail to distribute load as intended.

## 14. Cache Stampede Is a Burst Form of Hot Path

A hot key expiring can cause many requests to miss simultaneously and hit the database. Redis may not be the slowest point afterward; the source of truth and application executors become the bottleneck.

Mechanisms can include:

- Concurrency limiting when loading from the source.
- Per-key single-flight within an instance or appropriate cross-instance coordination.
- Pre-expiration refresh or serving stale data within an allowed window.
- Jittered TTLs across keys to reduce synchronized expiration.

Jitter across multiple keys does not solve many requests waiting on a single key at the moment it misses. Inspect the exact traffic shape.

If using a distributed lock to coordinate, it requires an owner token, expiration, and handling old workers still running after lease expiry by design. A short lock alone does not keep all loads and cache updates strictly ordered.

## 15. Timeouts and Retries Can Amplify Load in a Loop

A slowing system can receive extra load from retries:

```text
latency increases
    -> client times out
    -> many requests retry
    -> in-flight commands increase
    -> latency increases further
```

You need total deadlines, maximum retry counts, error-aware backoff/jitter, and concurrency limits. Do not merely expand the pool or future count to "push harder" against an overloaded server.

A timeout does not prove a write command did not run. Retrying INCR, LPUSH, or write scripts can duplicate side effects. Canceling a future or HTTP request also does not roll back commands that already reached Redis.

For non-idempotent operations, use operation IDs and detection of prior application, or reconcile uncertain outcomes. Even for retryable reads, account for load amplification and remaining deadline.

Increasing timeout can be reasonable if the old budget did not fit an accepted workload, yet it must rely on measurements and SLOs. It does not shrink payloads, add shard capacity, or free indefinitely held connections.

## 16. Three Evidence-Based Diagnostic Examples

### Case A: GET Times Out While Server Is Lightly Loaded

```text
Request latency: nearly one second
Pool wait time: accounts for most of it
GET slow log: low
All leases are held by BLPOP readers
```

An appropriate cause is unisolated pool resources. The fix is dedicating a separate path for readers, limiting read loops, and auditing leases, rather than optimizing GET or adding Redis RAM by guesswork.

### Case B: GET Executes Fast Yet Egress Is Huge

```text
One value roughly 2 MiB
Roughly 500 reads per second
Payload excluding overhead is nearly 1,000 MiB per second
```

Lookup may be fast while network transfer, client buffers, and decoding incur massive costs. Review the need to read the entire value, payload size, L1 cache, or summaries, while measuring Java-side CPU/GC.

### Case C: One Hot Shard, Other Shards Idle

```text
Sampling shows one key takes most accesses
Small key yet concentrated QPS
Node owning the slot has higher CPU/latency than the rest
```

Distinguish read load from write load to choose L1, replicas, batched updates, or data model sharding. Adding shards without changing the key access path does not distribute the hot spot.

Each example requires verification with real metrics. They link symptoms to hypotheses, not single-metric diagnostic rules.

## 17. A Repeatable Troubleshooting Workflow

1. Identify the timeout type and which deadline was exceeded.
2. Narrow down workload, node, partition, and time window.
3. Separate pool/executor wait from client-side command duration.
4. Compare with slow log, commandstats, network, and Redis resources.
5. Inspect blocking readers and connection sharing.
6. Sample payload/key sizes and access frequency within scope.
7. Pick the mitigation matching the identified big key, hot key, or wait point.
8. Cap retries and load while relieving pressure.
9. Verify p95/p99, error rates, data, and downstream load after the change.

Do not subtract processing p99 from total p99 to deduce pool wait p99; percentiles do not add or subtract that way. Measure each segment across appropriate observations.

One fast PING over a separate connection does not rule out issues inside the application's pool. A sequential single-request test also fails to reflect thousands of concurrent requests hitting a hot key.

## 18. Verification After Changes

Criteria should include:

| Criterion | What must be observed |
|---|---|
| End-to-end latency | Improves under stated load and payload distribution |
| Pool and in-flight | No unbounded queue growth or improperly scoped leases |
| Redis nodes | CPU, network, and latency not merely shifted to another node |
| Data | Ordering, idempotency, TTL, and staleness remain per contract |
| Downstream | Database/APIs not hit with unmanageable extra load |
| Recovery | Blocking readers stop/reconnect and handle pending items cleanly on errors |

Tests can include the largest valid payload, a key taking a high load share, readers waiting with no data, and network drops losing responses. Test scenarios must keep clear which operations succeeded, failed, or remain uncertain.

Timeouts are handled well when you know where requests waited and what workload shape created that wait. Distinguishing blocking commands, big keys, and hot keys guides proper isolation, load limits, and data modeling while avoiding turning retries or higher timeouts into new pressure sources.