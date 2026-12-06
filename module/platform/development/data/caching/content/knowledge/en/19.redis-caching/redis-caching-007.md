# Connection Usage, Connection Pooling, and Timeout Limits

> **Chapter:** Redis for Caching  
> **Module:** DATA_CACHING  
> **Focus:** Designing the connection path from application to Redis to reuse resources, control latency, and bound data source load; distinguishing Lettuce/Jedis usage, connection pooling, multiplexing, and timeout types across Caffeine–Redis–Spring Cache.

## Learning Objectives

After this lesson, you can:

1. Explain the lifecycle of a TCP connection to Redis, setup costs, and benefits of connection reuse.
2. Distinguish **shared multiplexed connections** from **borrowing dedicated connections from a pool**, especially between Lettuce and Jedis.
3. Understand pool limits like `maxTotal`, `maxIdle`, `minIdle`, `maxWait`, as well as actual connection limits on the Redis server.
4. Distinguish **connect timeout**, **pool acquisition timeout**, **command/response timeout**, **request deadline**, and source fallback timeouts.
5. Estimate connection pressure and in-flight commands from traffic, latency, and replica counts without confusing concurrent commands with required open TCP sockets.
6. Design retries/backoff/circuit breakers, overload shedding, and handling for the **"unknown whether Redis executed the command"** state after a timeout.
7. Apply these principles with Spring Data Redis, Lettuce, Jedis, Redis Cluster, Sentinel, and Caffeine L1.
8. Measure and test pool exhaustion, slow Redis, reconnect storms, timeouts, failovers, and impacts on DB QPS, p95/p99, and cache correctness.

## 1. Why are Redis connections part of cache design?

Caching reduces read latency by avoiding expensive source queries. However, Redis does not live in the application heap: every `GET`/`SET` traverses the client, connection, network, and Redis server.

A Redis cache hit can still be slow when:

- The client is waiting to borrow a connection from a pool.
- A connection is not yet established and needs a TCP/TLS handshake.
- The Redis server is busy and must queue commands.
- Requests/responses suffer network latency or packet loss.
- An oversized value increases transmission time, decoding, and buffer retention.
- Redis is failing over, resharding, or the client has stale topology.
- Application threads block too long and exhaust the HTTP deadline.

Therefore, **a high cache hit rate does not automatically mean low p99**. The Redis access path must be engineered as part of the latency, memory, and source-load budget.

### Read-path diagram

```mermaid
flowchart TD
    A["HTTP request"] --> B{"Caffeine L1 hit?"}
    B -- "Yes" --> C["Return valid snapshot"]
    B -- "No" --> D["Redis client/connection"]
    D --> E{"Connection/command succeeded?"}
    E -- "Yes, Redis hit" --> F["Check revision/TTL, populate L1"]
    F --> C
    E -- "Yes, Redis miss" --> G["DB load within source budget"]
    E -- "Timeout / connection error" --> H["Bounded fallback / fail fast"]
    G --> I["Version-aware cache fill"]
    I --> C
    H --> J["Do not turn Redis errors into mass cache misses"]
```

A client pool does not solve everything. It manages one resource — connections — while you still must bound **in-flight command counts**, **queue depths**, **deadlines**, and **DB queries triggered when Redis fails**.

## 2. TCP connections have a lifecycle and cost

A connection to Redis typically goes through:

1. Host/DNS resolution if needed.
2. Opening a TCP connection; establishing TLS if enabled.
3. Authenticating via ACL/credentials and selecting protocol options.
4. Exchanging many commands and responses over the live connection.
5. Detecting idle/stale connections, I/O errors, or server-initiated closes.
6. Reconnecting/reauthenticating per policy; closing connections on shutdown.

```text
Application                 Redis server
     |                            |
     |--- TCP/TLS establish ----->|
     |--- AUTH / handshake ------>|
     |--- GET K1 ---------------->|
     |<------------- response ----|
     |--- GET K2 ---------------->|
     |<------------- response ----|
     |--- SET K3 ---------------->|
     |<------------- response ----|
     |--- close / reconnect ----->|
```

If code creates a new connection per request, the application repeatedly pays setup costs; sockets/TLS sessions multiply, Redis sees extra client connections, and the system risks reconnect storms.

**Connection reuse** cuts setup overhead, yet concurrency must be bounded and you must know whether your client library allows sharing a connection across threads.

## 3. How can a single connection handle multiple commands?

The Redis protocol allows sending multiple commands over one connection. However, clients handle concurrency differently:

- **Synchronous request/response:** code sends a command and awaits the response, usually blocking the calling thread.
- **Asynchronous API:** returns a future/promise; the application thread can continue other work.
- **Pipelining:** sends multiple commands without waiting for each individual response; the server still executes each command.
- **Multiplexing:** the client manages multiple in-flight commands over one native connection and correlates responses back to callers, depending on driver support.

```text
One shared native connection with multiple in-flight operations:

Thread A -- GET K1 --\
Thread B -- GET K2 ---+--> Client I/O --> TCP socket --> Redis
Thread C -- SET K3 --/         |             |
                              +-- response correlation
```

**Do not equate multiplexing with Redis running all commands in parallel on one socket.** Redis still processes commands per its execution model; a heavy command or huge response can increase queueing/head-of-line latency for other commands.

Nor should you assume **1 TCP connection = at most 1 in-flight command**. That assumption is false for async clients like Lettuce that support multiplexing.

## 4. Lettuce and Jedis: differences shaping pool design

Two popular Java clients follow different usage models in their standard APIs.

| Aspect | Lettuce | Jedis |
| --- | --- | --- |
| Common I/O model | Netty-based, supports synchronous, asynchronous, reactive | Synchronous command API per connection; library also adds other APIs by version |
| Sharing native connection | Can share a connection across threads for suitable commands | A `Jedis` instance representing a connection is not thread-safe by default |
| Multiplexing commands | Yes, with appropriate connections/APIs | Typically uses pooling so threads get isolated resources for sync operations |
| Pool for simple GET/SET | Not mandatory by default | Usually the standard thread-safe approach |
| Blocking/transaction/pubsub | Special state/semantics; normally dedicate appropriate connections | Dedicated/pool-borrowed connection per contract |
| Topology | Cluster/Sentinel-aware APIs | Cluster/Sentinel-aware APIs |
| Key limitation | A shared connection does not automatically cap queues/in-flight ops | Too small a pool causes waiting; too large creates socket/Redis overhead |

**Key point:** never size a pool based on slogans like "Redis is single-threaded" or "every HTTP thread needs one connection" without examining the **driver** and **API call pattern**.

### Lettuce

A Lettuce `StatefulRedisConnection` can ordinarily be shared across threads for regular commands; the driver coordinates concurrency and responses. For transactions, blocking commands, Pub/Sub, or connection-stateful operations, check exact version docs and typically use dedicated/pooled connections.

### Jedis

With traditional synchronous Jedis APIs, a connection is borrowed by one caller and **returned to the pool**. Using the same `Jedis` object across multiple threads can corrupt command/response correlation or violate the client contract.

**Do not reduce every version of both libraries to one rigid rule**; APIs evolve across releases. Verify your exact pinned dependencies, especially for cluster-aware clients and async features.

## 5. When is a connection pool genuinely needed?

A pool reuses multiple managed connections:

```text
                 +---------------------------+
Thread 1 ------> | borrow connection A       |
Thread 2 ------> | borrow connection B       | --> Redis
Thread 3 --wait->| pool: total max = 2       |
                 +---------------------------+
                     return A/B after use
```

Pooling fits when:

- Client APIs/operations are unsafe for concurrent multi-thread use on one connection object.
- Certain tasks need isolated connections during transactions, Pub/Sub, or blocking reads.
- You want an explicit cap on physical connections concurrently borrowed by a caller group.
- Idle connections, validation, and lifecycles must be managed under uniform policy.

Pooling is **not automatically needed** for shared multiplexed connections doing ordinary GET/SET. Pooling does not create extra Redis shards or give a server more CPU. More connections can increase server overhead and memory buffers.

### Three models to distinguish

1. **One shared multiplexed Lettuce connection:** many callers, one or few TCP sockets; in-flight command count can be high.
2. **JedisPool:** callers borrow connections, each borrowed connection has clear ownership/lifecycle.
3. **Pool of Lettuce connections:** useful for operations requiring isolated connection state; should not be blindly enabled for all reads if a shared connection already meets SLOs.

**Common mistake:** enabling pooling assuming "more connections = faster", while ignoring queue wait, Redis server CPU, and command timeouts.

## 6. Understanding pool parameters

Java pools commonly expose concepts such as:

| Parameter | Meaning | Pitfall |
| --- | --- | --- |
| `maxTotal` / `max-active` | Max connections lendable simultaneously / total active per pool | Multiplies across pools and replicas |
| `maxIdle` | Max idle connections retained | Holds too many sockets/TLS sessions at low traffic |
| `minIdle` | Minimum idle connections pool tries to maintain per policy | Can cause prewarm/reconnect load spikes |
| `maxWait` / `max-wait` | How long a caller may wait when pool has no free connections | Does not replace Redis command timeout |
| `blockWhenExhausted` | Wait or fail immediately when pool capacity is exhausted | Waiting too long causes queues and request timeouts |
| Validation | Checks connections on borrow/return or in background | Can add commands/latency if run too frequently |
| Eviction/idle maintenance | Drops idle/stale connections | Misconfiguration causes churn/reconnect storms |

Exact names and semantics depend on pool implementation, library, and version. **A pool with `maxTotal=50` does not mean Redis sees at most 50 in-flight commands** if other shared connections/pools exist or connections support multiplexing.

### Realistic pool counts

Suppose there are:

- 12 API replicas.
- Each replica has a Jedis pool `maxTotal=40`.
- Each replica has another pool for background jobs `maxTotal=10`.

Connections the application can open across these pools when all are active:

\[
12\times(40+10)=600\ \text{connections}
\]

Plus connections from monitoring, admin tools, replicas, failover clients, cluster topology, and other apps. Redis servers have `maxclients` and file-descriptor limits; never treat `maxclients` as the sole budget because CPU, RAM, and network can saturate far sooner.

## 7. Pool exhaustion: what happens when connections run out?

A scenario:

```text
Pool maxTotal = 20
20 threads have borrowed connections
Threads 21...200 arrive concurrently
      |
      +-- block waiting for a connection up to maxWait
      +-- exceed maxWait => acquire failure
      +-- caller can return 503 or fall back per policy
```

Pool exhaustion does not necessarily prove Redis is slow. Causes can include:

- Callers holding connections too long.
- Code forgetting to return connections.
- Callers borrowing a Redis connection and calling DB/HTTP before returning it.
- Transactions or blocking operations holding connections.
- Pool sized too small for actual concurrency.
- Slow Redis commands increasing borrow duration.
- Retry logic repeatedly holding/borrowing connections.
- All replicas surging simultaneously after deploy or a cache miss storm.

### Practical rule

**Hold a connection only for the required Redis operation.** Never hold a connection while waiting on a DB query, downstream HTTP call, or heavy CPU work without a real transaction/connection-state requirement.

Release resources cleanly using constructs like `try-with-resources` in Jedis.

## 8. Jedis: safe borrowing and returning example

Illustrative example of a common Jedis pool API; constructors/configs vary across major versions, so check actual dependencies:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.JedisPoolConfig;
import java.time.Duration;

JedisPoolConfig config = new JedisPoolConfig();
config.setMaxTotal(40);
config.setMaxIdle(12);
config.setMinIdle(4);
config.setBlockWhenExhausted(true);
config.setMaxWait(Duration.ofMillis(80));

try (JedisPool pool = new JedisPool(
        config, "redis.example.internal", 6379, 500)) {

    // Each caller borrows one Jedis connection.
    try (Jedis jedis = pool.getResource()) {
        String value = jedis.get("product:t42:p17");
        handle(value);
    } // closes Jedis resource to return it to the pool per contract.

} // Close pool on service shutdown, not per HTTP request.
```

**Critical warning:** the pool creation/close block in the example only illustrates full lifecycle. **In real services, the pool must be a lifecycle-managed singleton and reused**, never creating a new pool per request. Inside each request, run only `pool.getResource()` and `try-with-resources`.

Production also needs:

- TLS, ACL/secrets from secure config, never hardcoded.
- Client/network timeouts and retry policies per Jedis version.
- Pool metrics and leak detection.
- Cluster/Sentinel-aware factories when topology requires them.
- Handling `JedisConnectionException`/pool acquisition errors at the proper layer instead of turning every error into a cache miss.

### Lifecycle-safer service code

```java
public final class ProductRedisReader {
    private final JedisPool jedisPool;

    public ProductRedisReader(JedisPool jedisPool) {
        this.jedisPool = jedisPool; // application-managed singleton bean
    }

    public String find(String redisKey) {
        try (Jedis jedis = jedisPool.getResource()) {
            return jedis.get(redisKey);
        }
    }
}
```

Never store a borrowed `Jedis` object in a singleton field and share it across HTTP threads. The pool is the shared object; **a borrowed connection has clear scoped ownership**.

## 9. Lettuce: one shared connection for regular commands

Basic Lettuce API example with lifecycle-managed client:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

// During application startup, not per request.
RedisClient client =
    RedisClient.create("redis://redis.example.internal:6379");

StatefulRedisConnection<String, String> connection =
    client.connect();

// Regular RedisCommands can use the shared connection
// per client semantics; service must enforce deadlines and load budgets.
RedisCommands<String, String> commands = connection.sync();

String value = commands.get("product:t42:p17");

// In shutdown hook / bean destroy, not at the end of each GET:
connection.close();
client.shutdown();
```

This illustrates the lifecycle model. It omits TLS/password/timeouts because those must be explicitly configured per environment as shown later.

### Why does a shared connection not eliminate contention?

- Each command still creates pending work for Redis to process.
- A Redis node can saturate CPU/network even if the app opens only a few sockets.
- Large responses or heavy commands can affect other commands.
- Async queues and memory buffers can grow when callers send faster than the server replies.
- A connection error can impact many in-flight commands simultaneously.

**Important:** low TCP connection counts do not mean low concurrent operations. To prevent overload with Lettuce, track/bound **in-flight requests, pending queues, per-tenant demand**, and retries, not just pool `maxTotal`.

## 10. Operations that deserve dedicated connections

Certain commands or modes have special semantics:

| Operation type | Why consider a dedicated connection? |
| --- | --- |
| Blocking Redis commands like `BLPOP`, `XREAD BLOCK` | Can hold the connection waiting, unsuitable for regular GET/SET traffic |
| Redis transactions `MULTI/EXEC` | Holds connection-scoped state and ordered command sequences requiring isolation |
| Pub/Sub | Puts connection into subscription mode/workflow, incompatible with normal GET/SET |
| Long-running scripts/commands | Can raise Redis node latency, though separate connections do not remove server-side contention |
| Certain stateful/pipelined flows | Requires strict command ordering, response correlation, and ownership |

**Conclusion:** share connections when the client/provider permits it and operations are session-stateless; reserve dedicated/pooled connections when semantics demand it. Never apply a blanket "multiple threads means pool everything" rule.

### Why are transactions a special case?

If two threads share one connection in `MULTI` state, one thread's commands can mix into the other's transaction or sequence without proper isolation management.

Stateful Redis operations require **exclusive ownership** for the duration; also remember Redis transactions do not turn DB transactions into atomic distributed transactions.

## 11. Five timeout types that must be named properly

A cache read request can hit several distinct wait bounds:

| Timeout / deadline | When measurement begins | What it prevents |
| --- | --- | --- |
| **DNS/connect timeout** | When a new connection to a Redis node is needed | Infinite wait to establish TCP |
| **TLS/handshake timeout** | During protocol/security negotiation | Hung or incomplete handshakes |
| **Pool acquire timeout** | When caller tries to borrow a connection | Waiting too long on an exhausted pool |
| **Command/response timeout** | After command is sent or response wait begins per driver | Extended Redis/network/queue stalls |
| **End-to-end request deadline** | When the API receives the request or inherits a deadline | Cumulative steps exceeding caller SLA |

Additionally, there are:

- Timeout of **DB fallback** or another downstream API.
- Timeout of **background refreshes** separate from caller deadlines.
- Timeout of **circuit breaker/rate-limit queues**.
- Idle timeouts enforced by the **Redis server**, network, or load balancer.
- Timeouts on transactions/blocking commands with specific semantics.

**A single `redis.timeout=2s` setting does not describe all of these.** Each library has distinct properties and scopes; verify your exact version.

## 12. Connect timeout only acts when actually connecting

A reused connection does not perform a TCP handshake per GET. Thus:

- **Connect timeout** mainly applies during initial connection/reconnection.
- **Command timeout** governs waiting for a command result once connected per client semantics.
- **Pool acquire timeout** happens before the caller even gets a borrowed connection.
- **Request deadline** caps total elapsed time.

A slow Redis command **is not automatically a connect timeout**, and an exhausted pool **does not mean the server stopped answering GETs**.

### Misconfigured timeout example

```text
API deadline: 300 ms
Pool acquire maxWait: 500 ms
Redis command timeout: 2,000 ms
DB fallback timeout: 1,000 ms
```

Even before fallback, the application can keep waiting several times longer than the caller was willing to wait. Under heavy load, expired tasks continue holding threads/connections, creating self-amplifying queues.

**Proper design:** allocate budgets out of the total deadline rather than picking per-tier timeouts independently whose sum exceeds the SLO.

## 13. Building a deadline budget for a request

Suppose an HTTP API sets a **400 ms hard deadline** to return valid data or an intentional error.

Illustrative budget breakdown:

| Stage | Max budget if traversed | Notes |
| --- | ---: | --- |
| Parse/auth/key/freshness check | 20 ms | Includes scope checks |
| Pool acquire | 30 ms | May be unused with shared Lettuce |
| Redis command | 100 ms | Includes client command/response wait |
| DB fallback | 180 ms | Only if source still has budget and is permitted |
| Serialize response + margin | 70 ms | Headroom for queues and tail network |

Example total:

\[
20 + 30 + 100 + 180 + 70 = 400\ \mathrm{ms}
\]

**Do not read this table as five independent timeout settings.** It is a cap for *one hypothetical execution path*; each step should derive from **remaining shared deadline time**. If Redis already took 120 ms or the source lacks capacity, the application cannot still grant 180 ms and expect a sub-400 ms response.

One control pattern:

```text
deadline = requestStart + 400ms

before borrow:
  if remaining <= guard: fail/fallback

before redis:
  redisBudget = min(redisTimeoutPolicy, remaining - responseMargin)

after redis timeout:
  if remaining < fallbackRequiredBudget: fail fast

before DB fallback:
  acquire source permit
  query with deadline inherited from remaining
```

In multi-library services, ensure client-layer timeouts propagate down to network/DB operations. Timing out a `Future` solely in the HTTP controller may **fail to cancel** underlying blocking work.

## 14. Formula for estimating in-flight commands

Little's Law for a stable system:

\[
L \approx \lambda W
\]

Where:

- `L`: average number of commands/requests processing or waiting inside the measured boundary.
- `λ`: command throughput crossing that boundary per second.
- `W`: total time a command spends inside that boundary.

Suppose 8,000 Redis operations/s, spending an average of 12 ms across client/server/network:

\[
L \approx 8.000\times0{,}012=96
\]

On average, roughly **96 operations are in-flight** under these assumptions.

**Do not conclude 96 TCP connections are needed.** With multiplexing, many operations can ride on a single native connection. With a synchronous Jedis pool, borrowed connections are held for the command duration, so borrowed concurrency stays close to concurrent operations plus any extra time callers hold connections.

### When latency rises

If Redis/network slowdown raises duration from 12 ms to 90 ms while throughput stays at 8,000/s briefly:

\[
L \approx 8.000\times0{,}09=720
\]

Roughly 720 operations may be in-flight or queued. Without backpressure, pending operations grow rapidly, degrading heap, queues, and p99.

**Formula assumptions:** steady state within the measurement window, throughput and latency measured at the same boundary. Under bursts or overload, never treat this mean as an absolute peak bound.

## 15. Size pools without relying solely on HTTP thread counts

Suppose a Jedis instance has:

- Peak 1,500 Redis GET/s.
- p95 borrow duration: 15 ms.
- Each request may run multiple GETs, already normalized into Redis GET/s.
- Pool serves regular GETs only, no long-held job connections.
- 10 instances hit one Redis shard.

Rough calculation using that duration:

\[
1.500 \times 0{,}015 = 22{,}5
\]

This uses **p95 borrow duration**, so it is not an exact mathematical estimate of mean concurrency; it is just a rough scale check. Use **mean borrow duration** for Little's Law and measure actual peak active/queued connections when selecting `maxTotal`.

You might start with a moderate cap like 32–48 per instance and benchmark. Yet:

\[
10 \times 48=480
\]

before counting other clients, per-node cluster connections, and replicas. Opening larger pools does not guarantee lower Redis queue latency; it may simply push more work onto the server.

### Evidence-based sizing method

1. Measure peak command rate **per node and per instance**.
2. Measure mean/p95/p99 borrow duration and active connection counts.
3. Estimate average concurrency, and measure peaks under bursts.
4. Pick `maxTotal` with moderate headroom; set `maxWait` within the request deadline.
5. Cap in-flight Redis requests/source fallbacks independently.
6. Load test; monitor pool wait, Redis p99, connected clients, app threads/GC.
7. Tune by measurement rather than applying one fixed multiplier across all deployments.

## 16. Pool acquire timeout and overload shedding

A pool configured as:

```text
maxTotal = 32
maxWait = 40ms
blockWhenExhausted = true
```

When all 32 connections are borrowed:

- New callers wait up to 40 ms to borrow a resource.
- On timeout, raise a **pool acquisition failure** instead of assuming the Redis key does not exist.
- The handler can fail fast, use valid L1 data, or fall back boundedly depending on business rules.
- Never retry borrowing unboundedly, which turns a short queue into a deep queue.

### Distinguishing overload from network errors

| Symptom | Possible Cause | Investigation Action |
| --- | --- | --- |
| Pool wait rises, Redis command latency normal | Pool too small, leak, caller holds connection long | Active/idle/waiters, borrow duration, leaks |
| Pool wait rises alongside Redis p99 | Slow Redis/network keeps connections held longer | Command/queue/network and server CPU |
| Connect timeouts rise | DNS/firewall/TLS/new connections/reconnects | Connectivity, handshake, topology |
| Redis GET times out without pool wait | Server/network/large response/queue | Command latency, packet loss, bandwidth |
| 503s rise during Redis outage | Circuit breaker/load shedding active | Verify source DB is protected |
| DB QPS spikes on Redis timeout | App bypasses cache | Global fallback budget and stale policy |

**Pool exhaustion is a diagnostic signal, not a reason to automatically double pool size.** Expanding a pool when Redis is already congested usually drives more work into an overloaded node.

## 17. Lettuce: configuring connect and command timeouts

Illustrative Java example for standalone Redis using Lettuce:

```java
import io.lettuce.core.ClientOptions;
import io.lettuce.core.RedisClient;
import io.lettuce.core.SocketOptions;
import io.lettuce.core.api.StatefulRedisConnection;
import java.time.Duration;

RedisClient client =
    RedisClient.create("redis://redis.example.internal:6379");

// Bound time to establish a new TCP connection.
SocketOptions socketOptions = SocketOptions.builder()
    .connectTimeout(Duration.ofSeconds(1))
    .build();

client.setOptions(ClientOptions.builder()
    .socketOptions(socketOptions)
    .build());

// Default command timeout for compatible client APIs.
client.setDefaultTimeout(Duration.ofMillis(250));

// Initialize connection once per application lifecycle.
StatefulRedisConnection<String, String> connection = client.connect();

try {
    String value = connection.sync().get("product:t42:p17");
    handle(value);
} finally {
    // Only execute on bean/service shutdown.
    connection.close();
    client.shutdown();
}
```

**Note:** verify these APIs/options against your pinned Lettuce version. Production should configure `TimeoutOptions`, TLS/ACL, reconnect, adaptive topology refresh, and per-command deadlines via framework config rather than inline initialization code.

### Command timeout does not guarantee undoing an operation

If Redis receives `SET` yet the response takes over 250 ms to return, the caller sees a timeout **even though Redis wrote successfully**. Never assume from a timeout that a command did not execute.

In particular, for `INCR`, list pushes, or side-effecting updates, retrying an already executed command can mutate state a second time.

## 18. Spring Boot: example Redis and Lettuce pool config

In Spring Boot versions using the `spring.data.redis` namespace, configuration may look like:

```yaml
spring:
  data:
    redis:
      host: redis.example.internal
      port: 6379
      client-type: lettuce
      connect-timeout: 1s
      timeout: 250ms
      lettuce:
        pool:
          enabled: true
          max-active: 32
          max-idle: 12
          min-idle: 2
          max-wait: 40ms
```

This is an **illustrative configuration to verify against metadata for your exact Spring Boot version**, not a mandatory template for all projects.

Key points:

1. Some Spring Boot releases use `spring.redis`, others `spring.data.redis`. Never copy properties without checking version.
2. Lettuce pooling may require a corresponding pool dependency and apply differently depending on config/provider.
3. When Spring Data Redis shares native connections for regular commands, enabling pooling **does not automatically turn every GET into a pool borrow**.
4. `connect-timeout` and `timeout` are two different things; verify their actual client mappings.
5. In Redis Cluster, seed nodes, topology refresh, timeouts, TLS, and auth differ from standalone host/port.
6. Secrets must come from a secret manager/env/secure config, never source code or logs.
7. Each Spring application context/replica may maintain its own connection factory; multiply limits by instance count.

### Do not treat pooling as a "free" feature

Enabling Lettuce pooling solely because a benchmark used Jedis may add no value for regular GET/SET and even consume extra resources. Measure active/waiting borrowers and physical connections to verify real pool usage.

## 19. Spring Data Redis: understanding shared native connections

In many Spring Data Redis setups with Lettuce, `LettuceConnectionFactory` can share a native connection for non-blocking commands while using separate connections for blocking/transactional operations.

This explains why:

- 200 HTTP threads using `RedisTemplate` do not necessarily open 200 TCP sockets.
- `RedisTemplate` can be thread-safe to share at the service level when configured properly, yet you must not hold a low-level stateful `RedisConnection` across incorrect lifecycles.
- Some operations may use a pool while others use a shared connection.
- Counting total Redis clients does not always mirror pool `max-active`.
- Check `LettuceConnectionFactory` implementation, provider flags, and instrumentation on your actual version.

Some configurations allow disabling native connection sharing, which changes pooling needs. Do not flip a property "just to be safe" without first measuring an actual issue.

### Appropriate singleton bean

```java
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;
import java.time.Duration;

@Service
public class RedisProductCache {
    private final StringRedisTemplate redis;

    public RedisProductCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public String find(String key) {
        return redis.opsForValue().get(key);
    }

    public void put(String key, String payload) {
        redis.opsForValue().set(key, payload, Duration.ofMinutes(5));
    }
}
```

`StringRedisTemplate` can be injected and reused; GET/SET operations are coordinated by the connection factory. **This is not yet a complete production architecture**: add key scopes, serializers, versioned envelopes, timeouts/circuit breakers, and appropriate invalidation.

**Never call `new RedisClient()`/`new JedisPool()` per request** when Spring already manages shared factory/bean lifecycles.

## 20. Redis server timeouts differ from client timeouts

Redis can configure client lifecycle settings such as:

- `maxclients`: maximum client connections accepted by the server per config/resources.
- Redis server `timeout`: idle client timeout per server semantics, **not** the maximum duration a `GET` may take.
- `tcp-keepalive`: TCP liveness probing mechanism per config.
- Network/file-descriptor and resource/container limits.
- Client output buffer limits per client class.

Do not confuse:

```text
Spring app: redis command timeout = 250ms
Redis server: timeout = 0 / idle policy
Redis server: maxclients = ...
```

**Server idle timeouts cannot replace client deadlines.** Even if Redis never closes idle connections, the app still needs response wait bounds and reconnect handling when networks break.

### TLS and heartbeats

TLS adds handshake CPU/latency when opening connections, making reuse even more valuable. Keepalives and heartbeats help detect dead links under certain conditions yet **do not guarantee instant detection** of every partial network failure. Command timeouts, retry budgets, and health checks remain necessary.

## 21. Redis Cluster: one pool does not necessarily map to one node

Redis Cluster partitions the keyspace into 16,384 hash slots across multiple primaries. A cluster-aware client tracks the slot map and can maintain connections to **multiple Redis nodes**.

On read:

```text
GET product:t42:p17
      |
cluster-aware client -> owner(slot(key))
                            |
                            +--> Redis primary A/B/C
```

When topology changes:

- `MOVED` indicates another owner; the driver may refresh its slot map.
- `ASK` indicates temporary slot migration requiring corresponding protocol handling.
- Nodes can change after failovers/resharding.
- Clients may open connections to new nodes and close old ones.
- Commands may need retries/redirects, exceeding one RTT in latency.

**Never partition Redis Cluster clients using `hash(key)%nodeCount` in business code** and wrap manual pools when the driver already handles slot routing.

### Pool settings and node counts

Suppose a cluster has 6 primary/replica nodes and the app has 20 API replicas. Physical socket count depends on driver behavior, topology refresh, read routing, dedicated connections, and per-node pools. You cannot multiply "`max-active=32`" by 20 and assert the cluster holds at most 640 sockets when multiple underlying pools/nodes exist.

Measure `connected_clients` per Redis node alongside client-side connection metrics instead of guessing from one property.

## 22. Sentinel/failover: reconnect storms and recovery

When a Redis primary fails:

1. Connected clients can encounter I/O errors or timeouts.
2. Sentinel/Cluster updates topology or elects a new primary per deployment mechanics.
3. Clients discover the new endpoint/slot owner.
4. Many application instances attempt to reconnect nearly simultaneously.
5. Connection pools and background refreshes can generate traffic bursts together.
6. Cache misses/fallbacks can shift load onto the DB.

```mermaid
sequenceDiagram
    participant API as 20 API replicas
    participant Redis as Redis primary
    participant Coord as Sentinel/Cluster
    participant DB as Database
    Redis--xAPI: Connection error/timeout
    Coord->>Coord: Detect failure and promote role
    API->>Coord: Discover new topology
    Coord-->>API: New primary/slot map
    API->>Redis: Reconnect and resume GET
    Note over API,DB: Fallback must stay bounded, never send full load to DB
```

### Safeguards to prepare

- Genuine Cluster/Sentinel-aware client, not a single hardcoded IP.
- Clear connect/command timeouts.
- Reconnect backoff + jitter appropriate to the library.
- Capped retries/redirects to avoid retry storms.
- Bounded pools/executors/command queues.
- Circuit breakers and a global DB fallback budget.
- Graceful degradation for permitted data groups.
- Metrics for reconnects, topology refreshes, command errors, and DB QPS.

**Redis failover does not make DB transactions and cache transactions atomic.** Redis replication can be asynchronous; the business source remains what protects consistency.

## 23. Timeouts and the "unknown whether written" state

An important example:

```text
Client ---- SET K v12 ----> Redis
Client <--- (response lost / arrived too late)
Client reports TIMEOUT
Redis may already have stored K=v12
```

Two things are true simultaneously:

- The caller **has no proof** the operation succeeded.
- Redis may **already have executed** the command.

### GET path

GET timeouts can generally be retried within bounds when key reads are safe, though retries add load to Redis. For read-after-write, carry a minimum revision so fallback paths do not return stale values.

### Cache value SET path

A PUT of an **immutable versioned snapshot** can be retried under idempotent/version-aware policy if it cannot regress versions. However, retrying `SET K oldPayload` after a newer writer updated K can break consistency.

### INCR/LPUSH or side-effecting paths

Blindly retrying a command that already ran can increment a counter or push an item **twice**. Use unique operation IDs/idempotency keys or controlled protocols if the system genuinely uses Redis for such mutations.

### Redis command timeouts do not auto-rollback

Never assume every timeout means "operation failed with no effect", especially for writes. If cache update status is uncertain, conditionally invalidate/reconcile by source revision rather than overwriting with data of unknown recency.

## 24. Retries: set a budget, do not multiply traffic

A poor retry policy can turn brief Redis slowness into a widespread outage.

Example:

- 10,000 requests/s.
- Each request retries twice on timeout.
- All timeouts occur inside a short window.

Attempted command load can surge to:

\[
10.000 \times (1+2)=30.000\ \mathrm{attempts/s}
\]

before even counting reconnects, refresh jobs, or DB fallbacks. When a server is already congested, this extra traffic prolongs the incident.

### Helpful retry rules

1. Retry only errors classified as recoverable.
2. Cap attempt counts and total deadlines, not just per-attempt timeouts.
3. Use exponential backoff with jitter when appropriate; never sleep on shared I/O event loops.
4. Maintain a **global retry budget** so all callers do not retry simultaneously.
5. Never retry non-idempotent writes on unknown outcomes without idempotency.
6. Separate cache GET failures from DB source failures.
7. When a circuit breaker opens, stop probing uniformly from every thread.
8. Track retry attempt rates, eventual success counts, and load amplification.

**Never grant 3 × 200 ms timeouts to a request with only a 300 ms deadline.** Retries continuing after the caller gave up mostly just deepen queues.

## 25. Circuit breakers, bulkheads, and business-safe fallbacks

In DATA_CACHING, Redis mainly accelerates performance. When Redis cannot serve, the app has several options:

| Data kind | On Redis timeout | Condition |
| --- | --- | --- |
| Display catalog | Use valid Caffeine L1, or bounded fallback | Within allowed staleness age |
| Product recommendations | Return default recommendations or omit temporarily | Do not fabricate critical results like checkout price |
| Checkout pricing | Read authoritative transactional source or reject | Never rely on stale cached prices for final decisions |
| Access permissions | Fail closed or verify trustworthy source | Never allow access because "cache unreachable" |
| Rarely changing config | Use validated snapshot if still valid | With generation/min revision if needed |

### Bulkheads for DB fallback

Suppose Redis previously had a 95% hit rate on 20,000 RPS. Normally the DB serves roughly:

\[
20.000\times0{,}05=1.000\ \mathrm{reads/s}
\]

If Redis suffers an outage and the app routes every request to DB, demand nears 20,000/s — 20x baseline. Neither Redis connection pools nor retry settings shield the DB from that fallback choice.

Enforce source fallback limits, load shedding, clear error responses, and stale serving strictly where allowed; leverage Caffeine L1 to absorb impact while local entries remain valid.

## 26. Never block Netty event-loops with heavy work

Lettuce uses Netty-based I/O. If an application receives callbacks on the event loop and runs blocking or heavy CPU tasks:

- Responses for other commands get delayed.
- Command timeouts spike even while the Redis server is healthy.
- Pending queues and heap buffers grow.
- p95/p99 degrades across multiple endpoints simultaneously.

### Conceptual anti-pattern

```java
redisAsync.get(key).thenApply(value -> {
    // Never block JDBC / Thread.sleep / heavy CPU parsing
    // on an execution context without knowing where it runs.
    return repository.loadExpensiveDetail(value);
});
```

Completion stages do not automatically run lambdas on a blocking-work thread pool. For blocking logic, dispatch to a bounded dedicated executor or use truly non-blocking APIs:

```java
redisAsync.get(key).thenApplyAsync(
    value -> repository.loadExpensiveDetail(value),
    boundedBlockingExecutor
);
```

This is a conceptual example; `redisAsync`/`boundedBlockingExecutor` are app dependencies. Async wrappers offload blocking work to an executor; they do not make the DB non-blocking.

**Never call `join()` inside the same pool a child Future needs to execute**, as that can cause pool-exhaustion deadlocks.

## 27. Pool leaks and long-held connections

A pool with `maxTotal=40` initially suffices, then after a few hours the API starts timing out on acquire. A likely culprit is a **connection leak**.

Faulty example:

```java
Jedis jedis = pool.getResource();
String value = jedis.get(key);
if (value == null) {
    return null; // forgot to close / return connection
}
jedis.close();
return value;
```

If any return or exception branch skips returning the connection, active borrowed counts climb until the pool drains.

Correct way:

```java
try (Jedis jedis = pool.getResource()) {
    return jedis.get(key);
}
```

### Investigating leaks

- Measure active/idle/waiting pool metrics.
- Track p95/p99 borrow durations and connection creation timestamps.
- Audit paths holding connections while calling external DB/RPCs.
- Inspect exception paths, cancellations, and long-running tasks.
- Enable pool leak diagnostics when available with acceptable overhead.
- Never raise `maxTotal` to mask a leak; that only delays the crash.

For shared Lettuce, the analogous issue is a **pending command/Future leak** rather than a borrowed connection leak: connections remain open while queues and retained references grow.

## 28. Redis server metrics to correlate with the client

Useful operational commands:

```redis
INFO clients
INFO stats
INFO commandstats
INFO memory
CLIENT LIST
SLOWLOG GET 10
LATENCY LATEST
```

Do not run all commands at high frequency or print sensitive data in production; `CLIENT LIST` in particular contains client addresses/metadata and incurs overhead with many connections.

| Metric/Data | Interpretation |
| --- | --- |
| `connected_clients` | Clients currently connected to the Redis node; includes various client types |
| `blocked_clients` | Clients blocked on blocking commands; not all pending app requests |
| `rejected_connections` | Rejected connections; inspect `maxclients`/file descriptors/resources |
| Commandstats by command | Per-command call counts and server CPU; excludes network RTT |
| `instantaneous_ops_per_sec` | Point-in-time estimated ops/s, does not replace peak histograms |
| Used memory/RSS | Capacity/allocator, buffer, and dataset pressure |
| SLOWLOG | **Server command execution time**, excluding network, pool wait, deserialization |
| LATENCY metrics | Helps uncover certain server-side stalls/latency spikes |
| Client-side connect/reconnect counts | Distinguishes reconnect storms from slow Redis servers |
| Client pool active/idle/waiting | Identifies pool exhaustion, leaks, or unused pools |
| Command queue/in-flight | Shows whether multiplexed connections have backlogs |
| API p95/p99 and DB QPS | Evaluates end-to-end impact and fallbacks |

**Never treat an empty `SLOWLOG` as proof client-side Redis timeouts are "imaginary".** Commands can lose time in pools, networks, queues, TLS, DNS, or app event-loops — segments invisible to SLOWLOG.

## 29. Observability: measure both client and server

A practical metric suite for Spring Boot and Redis:

| Application metric | Operational question |
| --- | --- |
| `redis_connect_attempts_total` | Is there a reconnect storm? |
| `redis_connect_failures_total` | How many connect/TLS/auth failures occur? |
| `redis_pool_active / idle / waiting` | Is the pool actually used and exhausting? |
| `redis_pool_acquire_seconds` | How long does borrowing take? |
| `redis_commands_inflight` | How many operations are in flight via Lettuce? |
| `redis_command_latency_seconds` | p50/p95/p99 by command/cache group |
| `redis_command_timeouts_total` | Timeouts by GET/SET type, cluster node |
| `redis_redirects_total` | Are MOVED/ASK spiking after reshard/failover? |
| `redis_retry_attempts_total` | Are retries amplifying load? |
| `redis_bulkhead_rejected_total` | How many requests were shed before Redis? |
| `cache_l1_hits / l2_hits / misses` | How many requests truly reach Redis? |
| `cache_stale_served_total` | Are fallbacks serving old copies? |
| `db_fallback_attempts_total` | On Redis errors, is DB receiving sudden load shifts? |
| `db_pool_active / query_latency` | Does the DB still have headroom? |
| `api_latency_p95_p99 / error_rate` | End-user outcome |

Never put raw Redis keys, user IDs, personal tenant info, or payloads into metric labels — cardinality explodes and leaks data. Use cache group, command type, endpoint class, and failure category.

### Layer trace spans

A trace can look like:

```text
HTTP GET /products/17               145 ms
  cache L1 lookup                      0.2 ms
  redis pool wait                      8 ms
  redis GET                            95 ms
  source fallback (not attempted)
  response mapping                    12 ms
```

With such measurements, you can target pool contention or Redis command latency instead of blindly tweaking TTLs or serializers.

## 30. Network, pool, and TLS costs across many replicas

A "one connection per thread" design costs:

- Sockets/file descriptors on Redis and applications.
- TLS handshakes and session state.
- Kernel buffers, Netty/client buffers, Redis per-client memory.
- Background heartbeats/health checks.
- Reconnect traffic during rolling deploys or Redis failovers.

Suppose 20 API replicas × 100 TCP sockets/replica = **2,000 connections** before monitoring and other apps. If each Redis node has connection caps or modest CPU, opening 2,000 sockets does not automatically yield higher throughput than 200 sockets.

Also distinguish:

- **Physical socket count**.
- **Active borrowed pool connections**.
- **In-flight Redis commands**.
- **Source DB connections on fallback**.

These four numbers are not equal. Optimizing one can shift the bottleneck to another.

## 31. Practical Exercise: Connection and Deadline Sizing

Suppose a service has:

- 12 Spring Boot replicas.
- Caffeine L1 hits 80% of requests.
- Peak total API traffic: 18,000 RPS.
- Redis L2 serves L1 misses.
- Redis command response averages 10 ms, p99 80 ms.
- A Jedis pool option allows 24 connections/replica.
- HTTP request deadline: 350 ms.
- DB fallback path when Redis is unavailable averages 120 ms; DB safely handles at most **2,000 fallback reads/s**.
- Redis may fail over and raise command timeouts for 20–60 seconds.

### Questions

1. Roughly how many requests/s reach Redis L2 assuming no other bypass?
2. By Little's Law, how many Redis operations are in flight on average across the application if 10 ms is the mean for the same boundary?
3. Twelve pools with `maxTotal=24` allow how many total borrowed connections at most? Is this the max in-flight Redis operations in a shared Lettuce architecture?
4. With a 350 ms deadline, why are a 500 ms Redis command timeout and 500 ms pool acquire timeout wrong?
5. If Redis suffers an outage and all L1 misses route straight to DB, what is the DB demand? Does it exceed the 2,000/s safe budget?
6. With Jedis, what symptoms appear after thousands of requests if a method omits `try-with-resources`?
7. If `SET K rev42` times out, can we be sure Redis has not stored rev42?
8. If each API replica opens 50 connections simultaneously right as Redis failover finishes, what burst can the cluster face?
9. Why can one shared Lettuce connection serve multiple threads without every HTTP worker borrowing a socket?
10. Which metrics distinguish pool exhaustion from Redis server-side latency?

### Reference Solutions

**1. L2 demand:**

\[
Q_{\text{L2}}=18.000\times(1-0{,}80)=3.600/s
\]

**2. Average in-flight:**

\[
L\approx3.600\times0{,}010=36\ \text{operations}
\]

This is the mean assuming one L2 hit/miss corresponds to one operation; reality may add commands for TTLs, locks, or metrics.

**3. Total pool capacity:**

\[
12\times24=288\ \text{borrowed connections}
\]

Do not equate 288 with Lettuce multiplexing's in-flight commands. Nor does it guarantee Redis can process 288 concurrent operations within target SLOs.

**4. Deadline:** waiting on a single tier alone could exceed 350 ms. Allocate pool wait/command/fallback budgets inside the overall deadline with response margin.

**5. DB fallback:** roughly 3,600/s initially, **1.8×** the 2,000/s safe budget. Source bulkheads, valid stale serving, or fail-fast are needed; once L1 entries expire, hit rates can drop even further.

**6. Pool leak:** active borrowed rises, idle drops, waiters/acquire timeouts spike; eventually nearly all requests fail even while Redis is healthy.

**7. SET timeout:** no. Redis may have processed the command while only the response was lost/delayed. Retries need proper versioning/idempotency.

**8. Reconnect storm:** 12 × 50 = 600 connection attempts arriving together, causing TCP/TLS/auth overhead, server/client queuing, and command retries.

**9. Lettuce:** the library manages multiple in-flight commands over one native connection for regular ops; that does not mean commands have zero contention.

**10. Metrics:** pool active/idle/waiting/acquire latency, borrow duration, connect/reconnect counts, Redis command latency and server CPU/ops/SLOWLOG/clients, API p99, and DB QPS.

## 32. Mandatory Pre-Deployment Tests

| Scenario | How to Stage in Test/Staging | Expectation |
| --- | --- | --- |
| Healthy connections | Warm up connections, normal GET/SET | p50/p95/p99 within SLO |
| Pool exhausted | Hold all Jedis borrows in bounded test | New callers fail/wait per `maxWait`, never hang indefinitely |
| Leak | Intentionally omit return in isolated test | Metrics show rising active count; test catches failure |
| Redis unreachable | Block TCP endpoint | Connect timeout and circuit breaker engage properly |
| Slow Redis responses | Network fault injection/latency proxy | Command timeout triggers without breaching HTTP deadline |
| Redis timeout after SET | Delay/drop response after server writes | Do not assume write failed to execute |
| Reconnect storm | Restart/fail over test Redis cluster | Backoff, bounded connections, DB load within budget |
| MOVED/ASK during reshard | Change slot owner in test cluster | Driver updates routing with bounded retries |
| Multi-threaded Jedis borrows | Concurrent pooled test | Each caller owns resource; never shares Jedis objects |
| Lettuce shared async GET | High concurrent requests | In-flight commands measured; queue bounded |
| Blocking commands | Dedicated connection in test | Does not block regular GET/SET on shared path |
| Saturated executor | Add blocking callbacks | Event loop unblocked; fails per policy |
| TLS/auth failure | Bad credentials or invalid cert | Clear failure without logging secrets |
| Redis key miss | Real Redis nil reply | Bounded DB read; distinct from transport timeout |
| Redis error + slow DB | Disable Redis, add DB latency | No full bypass; valid shedding/fallback |
| Caffeine L1 near expiry | Many requests miss L1 together | No unbounded stampede on Redis/DB |
| Multi-JVM load | 12 replicas at peak traffic | Total connections and DB fallback stay within budget |
| Request cancellation | Caller hits deadline mid-command | No leaked pool resources/Futures/connections |
| Source update race | Redis SET timeout or late old loader | Revision/generation never regresses |

**Never induce availability-breaking failovers in production just to measure reconnect time.** Use staging or controlled fault injection with traffic limits and stop switches.

## 33. Runbook when Redis timeouts rise

When API p99 climbs and requests report Redis errors:

1. **Identify timeout type:** connect, pool acquire, command, caller deadline, or downstream DB.
2. **Check blast radius:** isolated to one pod, one Redis node/slot, or cluster-wide?
3. **Inspect pool:** active/idle/waiters, borrow time, leaks, actual socket count.
4. **Inspect commands:** p95/p99, in-flight/pending, large payloads, pipelining, retries.
5. **Inspect server:** `INFO clients/stats/commandstats`, CPU/memory, latency, network.
6. **Inspect topology:** failover, Sentinel, MOVED/ASK, node addresses, TLS/auth, DNS.
7. **Inspect app event-loop:** heavy callbacks, thread starvation, pool queues, GC pauses.
8. **Protect the source immediately:** cap DB fallback, trip circuit breakers, shed load.
9. **Cut retry amplification:** lower retry budgets or pause harmful retries per runbook.
10. **Never blindly raise pools/timeouts:** only expand if data proves pool shortage and Redis has capacity.
11. **Recover gradually:** reconnect and warm up with jitter/backpressure; watch p99 and DB QPS.
12. **Postmortem:** identify root cause; add tests, dashboards, and deadline propagation.

**Useful signal:** if Redis server latency is low while app p99 is high, focus on pool wait, network, connection setup, decoding, or executors. If server `SLOWLOG`/CPU also climbs, investigate heavy commands, hotspots, or capacity.

## 34. Common Anti-Patterns

| Anti-pattern | Consequence | Better Practice |
| --- | --- | --- |
| Creating connection or pool per GET | Handshake/TLS churn, socket overhead | Singleton lifecycle + reuse |
| Sharing one Jedis object across threads | Violates ownership/concurrency contract | Borrow from pool, `try-with-resources` |
| Forcing pooling on every Lettuce GET | Unnecessary resource overhead | Understand shared native connections/multiplexing |
| Treating pool `maxTotal` as max in-flight commands | Underestimates real pressure | Measure queue/in-flight separately |
| Raising `maxTotal` when Redis is saturated | Pushes more work at overloaded server | Apply backpressure and root-cause analysis |
| Pool `maxWait` longer than HTTP deadline | Expired requests hold waiting threads | Propagate deadlines |
| Setting only connect timeout | Pre-connected GETs can still hang | Set command/response timeouts |
| Treating Redis server idle timeout as command timeout | Fails to protect requests | Configure client-side timeouts |
| Retrying every command after timeout | Amplifies load, risks duplicate side effects | Retry budget + idempotency |
| Turning Redis timeouts into NOT_FOUND | Caches wrong business data | Separate MISS/ERROR/UNKNOWN |
| Routing all Redis errors to DB queries | Database avalanche during Redis outage | Bounded fallback, circuit breakers |
| Blocking JDBC inside Netty callbacks | Event-loop stalls, p99 spikes | Dedicated bounded blocking executor |
| Holding borrowed Jedis while querying DB | Pool exhaustion even with healthy Redis | Keep borrow scope minimal |
| Huge `minIdle` on every replica | Reconnect storms/TLS overhead | Match capacity and throttle warm-up |
| Using standalone client for Redis Cluster | MOVED/ASK mishandled | Cluster-aware driver |
| Checking only SLOWLOG for timeouts | Misses pool/network/queue stalls | End-to-end metrics |
| Ignoring unknown SET timeout outcomes | Risks stale overwrites or bad retries | Revision-aware/idempotent publishing |
| Logging passwords/Redis payloads on errors | Information leakage | Sanitized logs and secret management |

## 35. Redis Cache Connection Configuration Checklist

- [ ] Know Redis topology: standalone, Sentinel, or Cluster, including primaries/replicas.
- [ ] Pick client/version fitting synchronous/async/reactive workloads.
- [ ] Use Lettuce shared connections and Jedis borrowed connections with proper ownership.
- [ ] Never create `RedisClient`/`JedisPool`/connection factories per request.
- [ ] Enable pooling only when API/connection state or benchmarks justify it.
- [ ] Size `maxTotal`/`maxWait` accounting for replica counts, pool counts, and peak concurrency.
- [ ] Attach pool metrics for active/idle/waiters/borrow duration.
- [ ] Configure independent connect timeout, command timeout, and HTTP deadline under a shared budget.
- [ ] Handle TLS/auth/DNS/idle disconnects and reconnect lifecycles.
- [ ] Enforce backpressure for in-flight commands, not just socket limits.
- [ ] Retry only eligible errors, using backoff/jitter and a global retry budget.
- [ ] Treat write timeouts as unknown outcomes until reconciled.
- [ ] Never convert Redis ERROR into cache MISS or NOT_FOUND.
- [ ] Protect DB fallback with a global budget and circuit breaker/load shedding.
- [ ] Measure Caffeine L1 hit/miss and Redis L2 hit/miss with proper denominators.
- [ ] Use dedicated connections for stateful/blocking/transaction/PubSub commands.
- [ ] Keep Lettuce event-loops free of unbounded blocking/CPU work.
- [ ] Ensure Cluster clients handle MOVED/ASK, failovers, and topology refreshes.
- [ ] Never put raw Redis payloads, passwords, sensitive keys, or user IDs into metrics/logs.
- [ ] Track Redis command p95/p99, reconnects, queues, server client counts, and DB QPS.
- [ ] Test pool exhaustion, connect timeouts, command timeouts, Redis failovers, and retries.
- [ ] Test deadline/cancellation, source update races, and unknown Redis SET timeouts.
- [ ] Maintain a runbook classifying timeouts and protecting sources before raising pools.

## Conclusion

**Redis connections are both a resource and a transport path, not an implementation detail to ignore in cache design.** Pools reuse connections for clients/operations needing exclusive borrows; Lettuce can normally share native connections for regular commands and multiplex concurrently. Thus no single "standard pool size" fits every application.

To keep DATA_CACHING fast, accurate, and resilient, **separate connect/pool-acquire/command timeouts from overall request deadlines; measure both connection counts and in-flight commands; bound retries and source fallbacks; treat write timeouts as uncertain outcomes; and validate via load tests plus fault injection**. When paired properly with Caffeine L1, Redis L2, Spring Cache, and revision/invalidation controls, the system cuts latency and source load while controlling correctness, freshness, and operational cost.
