# Shared Connections, Connection Pools, and Blocking Commands

A Java application may simultaneously read cache with `GET`, update Hashes, and wait for work with `BLPOP` or `XREADGROUP BLOCK`. These operations all use Redis, yet they do not share the same connection-usage characteristics. If they are combined onto an unsuitable connection path, a data-waiting command can slow down cache requests even though `GET` itself is very fast.

Choosing between a shared connection and a pool must be based on the client's thread-safety contract, connection-level state, resource hold duration, and isolation requirements between workloads. This lesson focuses on those decisions in Java with Lettuce and Jedis, along with bounding load, choosing timeouts, and handling shutdown for blocking commands.

## 1. Four Different Meanings of Being Blocked

Distinguish these phenomena before picking a solution:

| Phenomenon | Component Forced to Wait | Example |
|---|---|---|
| Synchronous Java API call | Calling thread waits for the response | `sync.get(key)` |
| Redis command waiting for data | A client connection is put into a waiting state | `BLPOP jobs 2`, `XREADGROUP BLOCK 2000` |
| Redis command executing too long | Redis node/shard busy executing | A script or overly heavy data operation |
| Callback stalling I/O | Java-side I/O completion thread is held | Synchronous HTTP API call inside a callback |

`GET` is a command that does not wait for data to appear, yet calling `GET` via a synchronous API still makes the Java thread wait for the network result. Conversely, `BLPOP` can wait for work without halting the entire Redis server from serving other connections.

A blocking command waiting on connection A does not mean every command on connection B must also wait for the same event. However, if Redis is busy executing a very CPU-heavy command, opening another connection does not create extra processing capacity for that same node.

The fix must match the cause: separating connections for blocking commands, reducing work on I/O threads, bounding load, or optimizing heavy commands are different actions.

## 2. How Can a Shared Connection Be Used?

Lettuce supports connections that can be used by multiple threads for regular commands according to the client's contract. It multiplexes commands and responses over the connection, sparing many tasks from keeping a separate socket per thread.

A suitable sharing pattern is many independent requests sending:

```text
GET product:815
HGET user:42 locale
SET session:abc ...
ZADD ranking ...
```

The application must limit in-flight commands and ensure codecs, callbacks, and input data are safe for concurrent use. Shareability does not mean unbounded memory or no need for deadlines.

For direct `Jedis` objects, multiple threads should not concurrently use a single instance. The common pattern is sharing a `JedisPool`, with each task borrowing a `Jedis` for a short scope. High-level manager classes such as `JedisPooled` or `JedisCluster` have their own sharing contracts; distinguish them from a single borrowed connection.

| Object | Typical Sharing |
|---|---|
| Lettuce client | Shared per application configuration and lifecycle |
| Lettuce connection for independent commands | Can be shared per API contract |
| JedisPool | Shared as a resource manager |
| `Jedis` borrowed from a pool | Single owner for the borrow duration |
| Dedicated blocking connection | Belongs to a designated read loop or component |

Thread safety only means the library handles concurrent calls safely at the object level. It does not turn a sequence of multiple business commands into a transaction.

## 3. Why Blocking Commands Need Separation

Suppose one connection is used for both cache and queues:

```text
t = 0 ms:    send BLPOP jobs:email 2
t = 5 ms:    send GET product:815 on the same connection
t = 2000 ms: BLPOP times out because there is no job
afterward:   GET finally gets a chance to complete through that path
```

Exact timing depends on the client and dispatch mechanics, but the issue is that unrelated commands are bound onto a waiting connection. Increasing Java thread counts does not turn that single connection into multiple independent connections.

You can allocate:

```text
connection or pool serving fast requests
connection or pool serving blocking read loops
dedicated connection when transactions or special state are needed
```

Separating connections isolates waiting and response streams. It does not create complete Redis resource isolation: workloads can still contend for CPU, memory, and network on the same server.

### 3.1. Not Every Consumer Needs Two Connections

If a worker runs sequentially:

```text
blocking read
receive data, read command finishes
process and acknowledge
start next read
```

then the worker's dedicated connection can be used for the acknowledgment command between two reads, per the client's contract.

If the reader receives data and immediately starts a new blocking command while parallel processing tasks need to send `XACK`, sharing the blocked path can force acknowledgments to wait. In that case, have a separate connection path for acknowledgments and short commands.

The number of blocking connections should be sized by the number of concurrent read loops, not necessarily the number of business tasks. One reader can feed an executor of 16 workers without needing 16 simultaneous blocking read commands.

## 4. Time Units of Blocking Commands

The two commands have different syntax:

```redis
BLPOP jobs:email 2
XREADGROUP GROUP invoice-v1 invoice-worker-1 BLOCK 2000 COUNT 20 STREAMS orders:stream >
```

In the example, `BLPOP` takes a timeout in seconds, whereas `XREADGROUP`'s `BLOCK` takes milliseconds. Both illustrate a wait time of roughly two seconds when matching data is not yet available.

A value of `0` corresponds to waiting indefinitely in the blocking command. If used, you need a mechanism to cancel or close the exclusively owned connection when stopping the application.

Redis-side timeout and client-side timeout are not the same thing. An illustrative setup might wait two seconds for data while the client-side command deadline is longer than that to leave headroom for network and processing. The right values also depend on the client, topology, and SLOs.

When the client times out, do not deduce that Redis has not processed the command. For job-fetching commands, a lost response can leave state that requires recovery.

### 4.1. `BLPOP` and Streams Have Different Guarantees

`BLPOP` removes the element from the List when popping it. If the consumer crashes afterward, Redis has no built-in group acknowledgment ledger to redeliver that element.

If you need to atomically move from a source List to a processing List, consider `BLMOVE` on supported Redis versions. Still, the application must design tracking, completion, and recovery for the processing list.

With `XREADGROUP` without `NOACK`, Redis records pending entries so they can be claimed later. A new read loop using `>` does not automatically reclaim pending entries from dead consumers; a separate recovery mechanism is needed.

Therefore, separating connections solves waiting and resource issues. It does not by itself give a queue model durability or deduplication.

## 5. Connection Pools Act as a Concurrency Limit

With a pool, a task must borrow a resource before sending commands. When all connections are held, new tasks wait or are rejected according to configuration.

```mermaid
flowchart LR
    R[Java Request] --> A[Admission limit]
    A --> P[Fast-command pool]
    P --> C1[Short-lived connection]
    C1 --> D[Redis]
    W[Work read loop] --> B[Separate blocking pool or connection]
    B --> C2[Data-waiting connection]
    C2 --> D
```

Key parameters are max resources, idle counts, borrow wait time, resource validation, and maintenance mechanisms. Configuration API names vary by library; map the concepts accurately rather than treating every property containing `timeout` as equivalent.

A pool both enables socket reuse and caps concurrent leases. However, if thousands of requests are allowed to wait on the pool without limit, the application can still exhaust threads or memory. Bound both waiters and total deadlines.

### 5.1. When Blocking Commands Exhaust the Pool

Suppose a pool has at most 8 connections. Eight readers call `BLPOP ... 0` and hold all 8 leases. `GET` requests sharing the pool have no resources left to borrow.

In this situation, Redis may have very little CPU load. Speeding up Redis does not solve the fact that every connection in the pool is held indefinitely by another workload.

Two separate pools with explicit budgets protect fast commands:

```text
interactivePool: for short requests
blockingPool: for a bounded number of readers
```

Setting `minIdle` on a shared pool does not create a portion of connections reserved exclusively for fast requests. If all resources belong to the same pool, blocking workloads can still borrow them up to the configured cap.

## 6. Jedis Pattern: Share the Pool, Scope Leases Properly

A cache service can use:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class ProductCache {
    private final JedisPool interactivePool;

    public ProductCache(JedisPool interactivePool) {
        this.interactivePool = interactivePool;
    }

    public String get(String productId) {
        try (Jedis jedis = interactivePool.getResource()) {
            return jedis.get("product:" + productId);
        }
    }
}
```

The pool is created at the application lifecycle level. `close()` on the borrowed resource returns usage rights to the pool via the library's mechanism. The service does not close the entire pool after each request.

A blocking worker receives a different pool:

```java
import java.util.List;
import java.util.Optional;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class EmailJobReader {
    private final JedisPool blockingPool;

    public EmailJobReader(JedisPool blockingPool) {
        this.blockingPool = blockingPool;
    }

    public Optional<String> takeOnce() {
        try (Jedis jedis = blockingPool.getResource()) {
            List<String> item = jedis.blpop(2, "jobs:email");
            if (item == null || item.isEmpty()) {
                return Optional.empty();
            }
            return Optional.of(item.get(1));
        }
    }
}
```

This is a resource-scoping example, not a complete email queue with acknowledgments. `BLPOP` already popped the job off the List; an application needing recovery guarantees must add the corresponding design.

After each finite wait, the worker loop can check for a stop signal before calling again. The number of reading workers must align with the blocking pool cap and system-wide limits.

### 6.1. Do Not Return a Lease Before an Async Task Finishes Using It

The following way of writing has a lifecycle bug:

```java
try (Jedis jedis = pool.getResource()) {
    return CompletableFuture.supplyAsync(() -> jedis.get(key), executor);
}
```

The `try` block exits right after creating the future, while the lambda may not have run yet. The connection has already been returned to the pool and may now belong to another task.

If intentionally wrapping a synchronous API with an executor, place the borrow scope inside the task:

```java
return CompletableFuture.supplyAsync(() -> {
    try (Jedis jedis = pool.getResource()) {
        return jedis.get(key);
    }
}, executor);
```

The executor still needs queue bounds and task rejection handling. This approach does not turn Jedis into a multiplexed client; it only moves the waiting thread to the chosen executor.

## 7. Lettuce Pattern: Share Regular Commands, Separate Blocking Paths

With Lettuce, the same application-level `RedisClient` can create connections with different roles:

```java
RedisClient client = RedisClient.create(redisUri);
try {
    try (StatefulRedisConnection<String, String> interactive = client.connect();
         StatefulRedisConnection<String, String> blocking = client.connect()) {

        // interactive: passed to services sending independent commands.
        // blocking: dedicated exclusively to the job-waiting read loop.
        // Both connections are kept open for their respective serving lifetimes.
    }
} finally {
    client.shutdown();
}
```

This snippet is a lifecycle skeleton; Lettuce imports and service execution code are omitted. Do not place this skeleton inside each request.

Calling `interactive.sync()` or `interactive.async()` does not create independent connections. Both facades still belong to the corresponding connection. If a workflow needs isolation, isolate the connection resource, not just by obtaining another facade.

More connections may be needed as read loops grow, but they must be measured and managed. Do not pool every Lettuce command just because the application has many threads: appropriate multiplexing can handle many independent commands over a smaller number of connections.

## 8. Connection-Scoped State Requires Exclusive Ownership

Some operations change how a connection processes subsequent commands:

| State | Risk When Mixing Requests |
|---|---|
| `WATCH` | Watch conditions of one workflow affect another workflow |
| `MULTI` | Unrelated commands can be pulled into the transaction |
| `SELECT` | Requests may access the wrong database |
| Manual flush mode | Other requests' commands may remain unsent |
| Subscription | Lifecycle and callbacks hard to coordinate if mixed arbitrarily |

A `WATCH`/`MULTI`/`EXEC` workflow needs to hold the same connection across all inspection and execution steps. Do not borrow a connection for `WATCH`, return it, and then borrow another connection for `EXEC`.

When a workflow errors, abort or clean up state per the client contract before reusing. If you cannot tell whether the connection is still clean, use the pool's resource eviction mechanism rather than returning it as a normal connection.

Even when each request has its own connection, a `GET` followed by `SET` sequence can still suffer lost updates from another request interleaving on the server. A dedicated connection solves state ownership, not atomic requirements that call for `INCR`, conditional transactions, or Lua.

## 9. Limiting Commands on Multiplexed Connections

A pool caps leases, while a multiplexed connection can accept many commands without individual borrowing per task. Therefore, the application needs a different limit for in-flight commands.

One mechanism can use a semaphore or concurrency limiter:

```text
before sending a command:
    acquire a permit within deadline or reject in a controlled way
when the command actually finishes per client mechanism:
    release the permit
```

Distinguish the future returned to the caller from the command state inside the client. Caller timeout or cancellation does not necessarily stop the command from running on Redis. If you release the permit right when the caller stops waiting while commands still accumulate in the client, that limit no longer reflects actual in-flight load.

Specify how unknown-outcome commands, internal client queue bounds, and total deadlines are managed. Do not rely on a list of futures growing unboundedly during a disconnect.

For callbacks, keep work running on I/O threads brief. If a callback must call a synchronous database or do heavy CPU work, offload it to a bounded executor. Blocking I/O completion threads can slow down many unrelated commands even after Redis has replied.

## 10. Estimating Pool Size from Resource Hold Time

For a short-command pool, you can start from:

```text
average concurrent leases
    ≈ borrows per second × average lease hold time
```

For example, 6,000 borrows/second, each held for 2 ms, yields an average of about 12 leases. Measure tail latency, variance, and errors before choosing the actual size.

If hold time rises to 20 ms due to downstream calls or Java logic inside the borrow scope, that same arrival rate can require an average of 120 leases. Instead of immediately raising the pool to a huge size, investigate why the resource is held so long.

Factors to consider:

- How many commands and how much non-Redis wait time a lease contains.
- Whether there are long pipelines or transactions.
- Whether dedicated connections exist for blocking or subscriptions.
- Application instance count, including overlapping rollout phases.
- Whether pooling applies globally or per node in Cluster clients.
- Connection and memory ceilings on the Redis side.

Growing the pool can push queues to Redis and worsen tail latency. It only helps when the real bottleneck is client-side concurrency being too low while the server still has capacity.

## 11. Pool Wait and Timeouts Must Fit Within the Deadline

A request can become slow before Redis even receives the command:

```text
executor wait
    -> pool wait
    -> connect if needed
    -> send command
    -> wait for response
    -> process result
```

For example, a request with a 300 ms deadline should not be allowed to wait 1 second for the pool and then still have a separate command timeout. Budgeting must evaluate total elapsed time, not only individual layer timeouts.

For blocking commands, data wait time is part of the worker's function. It typically should not share the same short deadline as cache requests. Separating pools also separates wait policies and timeouts by workload.

When a pool is exhausted, there must be observable errors and a clear reaction: reject, fall back per cache contract, or throttle intake. Infinite waiting easily turns a small incident into application thread exhaustion.

Do not retry continuously right after pool borrow failures. Immediate retries can increase contention without creating more available connections.

## 12. Large Commands Can Also Slow Down Small Requests

Even without blocking commands, a shared connection can be impacted by large payloads or batches. Large responses take time to transmit and decode; small responses on the same path may have to wait behind them.

You can separate bulk reads, exports, or large pipelines from latency-sensitive cache traffic. Bounding batch and payload sizes is just as important as connection counts.

However, separating connections only reduces certain forms of contention and head-of-line waiting. If a long script keeps the Redis node busy or huge data saturates server bandwidth, other connections are still affected. When strict resource isolation is required, examine instance/shard layout and workload shape as well.

## 13. Blocking in Redis Cluster

A Cluster client may maintain multiple connections across nodes. One high-level API call does not map simply to a single socket at all times.

Multi-key commands on Cluster must satisfy the same-hash-slot requirement when mandated by the command. For instance, waiting on multiple Lists in one `BLPOP` or reading multiple Streams in one command cannot arbitrarily combine keys across different slots.

Hash tags can place related keys in the same slot, but they also concentrate load on that slot. If the goal is distributing load across partitions, separate read loops per partition are usually needed rather than forcing all keys under one tag just to use a single blocking command.

During failover or slot migration, the client must route and reconnect properly. Do not arbitrarily change consumer identity, group, or key names just to work around a connection error, as that can break pending tracking or create unintended processing streams.

## 14. Stopping Read Loops and Closing Resources

A shutdown plan should be:

1. Stop accepting new requests and stop starting new read tasks.
2. Signal read loops to exit after a finite timeout or use client-supported cancellation.
3. Wait for already-received tasks to complete within bounds.
4. Acknowledge eligible work while preserving recovery paths for the rest.
5. Close dedicated connections, pools, and clients according to ownership.

`Thread.interrupt()` is not a guarantee that every blocking socket call or every client will stop immediately. Rely on client cancellation contracts, finite timeouts, or closing dedicated connections.

Do not close a shared connection to cancel a single task if other requests are still using it. With pooling, also never let one thread close or return a connection while another thread is still reading on that resource.

When a connection is closed to abort a wait, let the pool or client handle the broken state via its own mechanisms. Do not manually return a resource in an unknown protocol state to the ready pool.

## 15. Metrics That Help Pick the Right Architecture

Measure layers separately:

| Metric | Question |
|---|---|
| Pool wait time | Are requests being held before sending commands? |
| Lease hold time | Are resources held across non-Redis work? |
| Pool active, idle, and waiter counts | Is the pool exhausted by real load or by blocking commands occupying everything? |
| In-flight commands and client queue | Is multiplexing hiding an unboundedly growing queue? |
| Blocking read loop count | Are there matching dedicated connections for them? |
| Command latency by workload type | Is cache traffic affected by bulk jobs or workers? |
| Reconnects and command timeouts | Are wait settings compatible and is the network stable? |
| System-wide connections | Is each pod or pool creating too many sockets? |

Redis slow log does not include Java-side pool and executor wait times. A request taking 800 ms while Redis executes `GET` very quickly is a sign to inspect what happens before and after the command, not just optimize the server.

Avoid using every event ID as a metric label. Use logs or traces for per-item identifiers, while metrics use bounded labels such as pool type, workload, consumer group, and partition.

## 16. Initial Selection Matrix

| Workload | Potentially Suitable Starting Design | What to Verify |
|---|---|---|
| Many independent GET/SET with Lettuce | Shared connection, bounded in-flight | Tail latency, callbacks, and payload load |
| Synchronous API with Jedis | Shared pool, short leases | Pool wait, lease duration, and concurrency limit |
| One `BLPOP` read loop | Dedicated connection or pool | Timeouts, shutdown, and job loss/redelivery guarantees |
| Multiple Streams readers | Blocking connection budget per reader | Slots, pending, claiming, and acknowledgment path |
| `WATCH`/`MULTI`/`EXEC` | Isolated connection or lease throughout workflow | State cleanup on error |
| Subscription | Dedicated subscription resources | Callbacks, reconnect, and lifecycle |
| Bulk or large pipelines | Separate path when protecting small-request latency | Batch size, payload, and shared server load |

These are starting points for measurement, not fixed configs for every application. Final decisions must rest on client contracts and actual behavior under load.

## 17. Verification Scenarios

You can use these scenarios to expose design flaws:

- Run enough blocking readers to hit the pool cap, then measure cache requests: are they protected by the chosen architecture?
- Leave Redis with no jobs for several minutes: do worker timeouts and shutdown operate without hot-spinning?
- Make a request throw an error after borrowing a Jedis: is the resource returned or evicted properly?
- Wrap an operation in a future: does the lease stay owned by the task until the operation ends?
- Issue many async commands when Redis is slow: are memory and in-flight command counts bounded?
- Run transactions alongside regular traffic: do unrelated commands leak into the connection state?
- Increase payload or pipeline size: does small-command latency rise on the same path?
- Disconnect the network while fetching jobs: does the system handle unknown outcomes and recover work appropriately?
- Stop the application while blocking: are resources closed without breaking the wrong scopes?

Shared connections fit operations the client allows to multiplex; pools fit when exclusive usage and lease bounds are needed; dedicated connections fit stateful or long-waiting work. Combining these three approaches by workload lets Java applications protect request latency, control resources, and keep recovery paths clear for background work.