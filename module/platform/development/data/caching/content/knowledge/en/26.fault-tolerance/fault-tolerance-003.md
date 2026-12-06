# Setting Wait Timeouts for Connections and Operations

## 1. Why Does a Cache Also Need Timeouts?

In **DATA_CACHING**, we design caches to **reduce latency and data-source load** while still controlling **correctness, freshness, and capacity**. Caffeine, Redis, and Spring Cache accelerate normal operations; however, when a cache becomes slow or loses connectivity, it can also become a bottleneck that renders the entire application unavailable.

Suppose an API uses cache-aside:

~~~text
GET /api/products/42
  -> Spring Cache / Redis GET product:42
      HIT  -> return product
      MISS -> SELECT database -> write cache -> return product
~~~

If a Redis GET takes 2 ms, the benefit is clear. But when Redis disconnects and the client just waits:

- Request threads/async pending commands pile up, driving HTTP p95/p99 up.
- Connection pools or queues hit their limits, affecting unrelated requests.
- Requests timing out together can simultaneously fall back to the database, causing a **cache stampede**.
- Unbudgeted retries create a **retry storm**, amplifying load on both Redis and the database.
- A write command executed by Redis where the client times out before receiving the ACK creates an **uncertain outcome**; blind retries can corrupt data.

**Setting timeouts is not just assigning a number.** You must determine where the timeout starts, which phase it covers, who stops in-flight work, when retries/fallbacks are permitted, and how much time remains in the **request deadline**.

> **Invariant:** Cache MISS, cache ERROR, and source not-found are three distinct states. Timeouts must help the application fail under control, not turn connection errors into cached `NOT_FOUND` results.

## 2. Timeout Types to Distinguish

| Limit Type | Phase Applied | What It Does Not Guarantee by Itself |
| --- | --- | --- |
| DNS/topology-discovery | Resolving hostnames/master addresses or cluster topology | Does not cover the entire command |
| **Connection timeout** | TCP connect to a Redis node | Does not bound GET/SET on an existing connection |
| TLS/handshake timeout | TLS and secure channel setup | Does not always share the same TCP limit |
| **Pool acquisition timeout** | Waiting for a free connection in the pool | Does not bound Redis execution time |
| **Command/response timeout** | Waiting for Redis GET/SET/DEL/EVAL results | Does not prove the server has not processed it on client timeout |
| **Socket read timeout** | A socket read operation, driver-dependent | Does not necessarily include command queues and decoding |
| **Cache-operation deadline** | Total lookup/fill/invalidation inside the application | Does not auto-cancel I/O without cancellation support |
| **HTTP request deadline** | Entire request processing from gateway/server | Does not auto-propagate down to Redis/DB clients |
| **Source/database timeout** | SQL/search query on cache MISS/ERROR | Does not bound the number of concurrent fallback requests |
| **Retry budget** | Total duration/attempts of an operation | Does not replace per-attempt timeouts |

Names like `timeout`, `commandTimeout`, `socketTimeout`, `readTimeout`, and `connectTimeout` differ in semantics across **Lettuce, Jedis, Spring Data Redis, Spring Boot, Sentinel, and Cluster**, and even across versions. Verify them against your exact application stack.

## 3. A Request Passes Through Multiple Wait Points

~~~mermaid
sequenceDiagram
    participant U as HTTP client
    participant S as Spring service
    participant P as Connection pool/client
    participant R as Redis
    participant DB as Database
    U->>S: GET /products/42
    S->>P: Borrow or create connection
    Note over S,P: pool/connect/TLS budget
    P-->>S: Connection ready
    S->>R: GET product:42
    Note over S,R: command/response budget
    alt HIT
        R-->>S: Cached value
        S-->>U: 200
    else MISS
        R-->>S: nil
        S->>DB: SELECT authoritative product
        DB-->>S: Product
        S-->>U: 200
    else Timeout/Error
        Note over S: Distinct from MISS and NOT_FOUND
        S->>DB: Bounded fallback if policy allows
        DB-->>S: Product or error
        S-->>U: 200 or 503 per contract
    end
~~~

DNS, TCP, TLS, authentication, discovery, queue waits, Redis execution, network transfer, and deserialization can fall into different intervals. A timeout on one stage is not a deadline covering all remaining stages.

**Measure from when the application begins the cache operation until a result is ready**, not merely server-side Redis command duration.

## 4. Dividing Budgets from HTTP SLO and Total Deadline

Suppose an endpoint has a **300 ms** deadline. An **illustrative** breakdown, not production parameters:

| Work | Budget |
| --- | ---: |
| Auth, routing, validation | 25 ms |
| Cache lookup, including connect/queue/response if any | Max 40 ms |
| Database fallback | Max 170 ms |
| Serialization/response | 25 ms |
| Scheduler/network/queue reserve | 40 ms |
| **Total** | **300 ms** |

A caller must not grant every dependency another full 300 ms. Propagate an **absolute deadline** across layers.

\[
T_{\mathrm{remaining}}(t)=\max(0,D_{\mathrm{absolute}}-t)
\]

When starting an attempt:

\[
T_{\mathrm{attempt}}=
\min(T_{\mathrm{configured}},T_{\mathrm{remaining}}-\text{response reserve})
\]

Use a **monotonic clock** to measure elapsed/remaining time within a process; wall-clock time can jump. Once the budget is exhausted, do not spawn useless retries or commands.

Example:

~~~text
Total deadline: 300 ms
Auth/router:     25 ms
Redis attempt:   38 ms
Remaining:      237 ms
Response reserve:40 ms
DB budget:      <=197 ms and not exceeding separate DB timeout
~~~

On a cache HIT, the DB is unneeded. On MISS/ERROR, the DB must use the **remaining deadline**, not reset the clock by default.

## 5. Connection Timeout: Bounds TCP Open, Not Commands

**Connection timeout** limits stalling when a client opens a TCP connection to a Redis host/port whose network path is unresponsive. It helps when:

- A Redis node dies while the client still uses its old IP.
- A firewall silently drops packets or a network partition occurs.
- Redis Cluster/Sentinel failover requires reconnecting.
- Many Spring Boot replicas cold-start and open connections together.
- The application shifts regions/availability zones, changing RTT.

~~~mermaid
flowchart LR
    A["Redis client"] --> B["DNS/topology"]
    B --> C["TCP connect"]
    C --> D["TLS/HELLO/AUTH"]
    D --> E["GET/SET/DEL"]
    E --> F["Receive/decode"]
    C -. "connect timeout" .-> X["Connect failure"]
    E -. "command timeout" .-> Y["Operation failure"]
~~~

A connection may open in 5 ms, yet busy Redis CPU or network delays make GET wait another 500 ms. Conversely, DNS or TLS can wait outside TCP bounds if the client only sets connect timeout. An outer **application deadline** is needed.

Too short a timeout creates false failures/reconnect storms during RTT/TLS fluctuations; too long holds requests needlessly. Choose by percentiles, geography, and SLO rather than copying a value from the internet.

## 6. Command Timeout: Bounded Wait for GET/SET/DEL or Lua

**Command timeout** prevents the application from waiting forever when Redis is busy, the network drops, or the pending command queue grows large.

~~~text
t=0ms    App calls Redis SET K=V
t=4ms    Driver sends command
t=8ms    Redis executes SET successfully
t=12ms   ACK packet lost on network
t=80ms   Client command timeout
~~~

**A client timeout does not prove Redis did not process SET.** A server-side write can succeed even though the client receives a timeout error. Never equate a timeout with a rollback or successful cancellation.

- GET timeout: may consider bounded source fallback; do not cache timeouts as NOT_FOUND.
- SET snapshot timeout: write state **unknown**; retry only if version/idempotency is guaranteed.
- DEL timeout: may also have deleted already, though client does not know; track/reconcile invalidation.
- INCR/LPUSH/XADD/EVAL with side effects: blind retries can apply the operation twice.
- Client-side MULTI/EXEC or script timeouts do not necessarily stop transactions/scripts that reached Redis.

Retry based on **command semantics**, not by resending whenever `TimeoutException` appears.

## 7. Socket Timeout Is Not Always a Command Completion Deadline

Some synchronous Redis drivers have a **socket read timeout**, usually limiting I/O data waits. That may be an **inactivity timeout**, distinct from an absolute deadline from method invocation until full result deserialization.

- Jedis and synchronous-socket clients configure socket/read timeouts.
- Lettuce uses Netty and an asynchronous command execution model; `commandTimeout` is not directly equivalent to `Socket.setSoTimeout()`.
- Waiting in a client queue or borrowing a connection may fall outside the socket read interval.
- TLS, DNS, authentication, reconnect, and topology discovery must be checked separately.
- Redis server `timeout` for **idle client connections** does not replace client-side GET/SET deadlines.

**Test against your exact driver version**: block Redis responses, exhaust the pool, simulate a network blackhole, and measure the wall-clock duration of the cache operation.

## 8. Pool-Acquisition Timeout: Stalling Before the Redis Command

If the application uses pooling, running out of idle connections forces callers to wait on borrow.

~~~text
Pool active connections: 32/32
Waiting requests:        200
Redis command timeout:   100 ms
Pool borrow timeout:     unconfigured or very long
~~~

A method can **wait 3 seconds in the pool before even starting a 100 ms command**. Thus a small command timeout does not guarantee fast HTTP requests.

Design guidelines:

1. Bound max connections and **max-wait/pool acquisition timeout**.
2. Track active/idle/waiters, borrow latency, and connection leaks.
3. Place an application bulkhead to bound requests competing for connections.
4. Avoid creating a new connection per request if the Redis client supports sharing/multiplexing.
5. Lettuce by default can share a connection across many operations; do not assume every application needs pooling.
6. If the pool is full, fail fast under control; do not let all callers flood the database together.

## 9. Client Command Queue, Backpressure, and Load Limiting

Suppose the application pushes 12,000 commands/s into Redis while the node sustainably handles roughly 8,000 commands/s:

~~~text
Incoming Redis commands:  12,000 / s
Sustainable throughput:    8,000 / s
Excess queued:             4,000 / s
Five seconds of overload: ~20,000 extra queued commands
~~~

This is a simplified model excluding rejections/cancellations. Raising command timeout from 100 ms to several seconds only keeps more pending commands in the queue; **it does not increase Redis throughput**.

Needed:

- Bounded concurrency and pending commands, with explicit backpressure.
- Do not let heavy `SCAN`/scripts or bulk cache clears compete unboundedly with hot GETs.
- Track caller-side latency including queueing/serialization/network/server.
- Reduce large values and round trips; pipelining/batching cuts RTT but **does not create atomicity**.
- Use circuit breakers, rate limits, and fallback budgets instead of just increasing timeouts.
- Observe Redis CPU, memory/evictions, network, client pending queues, and app thread waits.

A timeout is a **wait limit**; capacity, backpressure, and admission are the tools that prevent overload.

## 10. Three Important Bounds for a Redis Request

For a Redis cache lookup path, set at least three independent budgets:

~~~text
HTTP request deadline
└── Cache-operation budget (total)
    ├── Connection acquisition/connect/handshake budget
    ├── Redis command/response budget
    └── Deserialization/return-to-caller budget
~~~

Some operations already have a connection and skip connect; others must wait on a pool or topology discovery. If `commandTimeout=100ms` and connect timeout is `200ms`, a single attempt can exceed 100 ms if command timeout **applies only once the command executes**.

**Do not treat summing config numbers as an absolute guarantee.** Depending on the driver, stages may overlap or extra work may sit outside timeout scopes. Safer is **setting a call-level deadline** and measuring total wall-clock time.

When Redis is only an acceleration layer, a strategy can be:

- Cache lookups have small deadlines and fail fast to preserve time for the source.
- Connection/pool waits must be bounded separately, because waiting for connections adds zero business value.
- DB/source fallbacks have a deadline **from the request's remaining time**, never reusing the full initial SLO.
- Expired requests must not spawn extra retries or useless prewarming.
- Sustained network failures trip a circuit breaker to cut resource contention; however, a circuit breaker does not replace timeouts.

## 11. Spring Boot: Configuring Redis Timeouts via application.yml

In some **Spring Boot 3.x lines using Spring Data Redis**, you can declare:

~~~yaml
spring:
  data:
    redis:
      host: redis.internal.example
      port: 6379
      connect-timeout: 150ms
      timeout: 250ms
      client-type: lettuce
~~~

In corresponding configurations, `connect-timeout` generally bounds connection establishment while `timeout` is the Redis operation/read timeout Spring Boot passes to the client. **Exact names, binding, and semantics must be verified against your exact Spring Boot and driver versions**; do not copy from another project assuming it covers pooling, DNS, TLS, and total HTTP deadlines.

The example above uses **hypothetical values**. `host` is an illustrative name; passwords/credentials/TLS must be managed separately via environment-appropriate secret/connection configuration. Never put passwords in documentation or logs.

If using Redis Sentinel or Cluster, topology configuration also differs. Do not set a standalone `host` and assume the client auto-discovers every node. Verify the driver supports topology-aware reconnect and timeout enforcement during failover.

### If Lettuce Pooling Is Enabled

When pooling is actually turned on, an illustrative config:

~~~yaml
spring:
  data:
    redis:
      lettuce:
        pool:
          max-active: 32
          max-idle: 16
          min-idle: 2
          max-wait: 60ms
~~~

Pool properties take effect only when dependencies/configuration **actually enable pooling**, and Lettuce's connection allocation/multiplexing can differ from Jedis. Confirm which pool runs at runtime and measure pool wait; do not assume `max-active=32` always means only 32 concurrent Redis commands.

**Tuning:** `connect-timeout=150ms`, `timeout=250ms`, `max-wait=60ms` here **cannot be assumed to mean a cache operation takes at most 250ms**, as several waits can chain serially. An outer upper deadline is required.

## 12. Java/Spring Data Redis: Explicit Lettuce Configuration

If fine-grained Java control is needed, you can build `LettuceConnectionFactory`:

~~~java
@Configuration
public class RedisClientConfiguration {
    @Bean
    public RedisConnectionFactory redisConnectionFactory() {
        RedisStandaloneConfiguration server =
                new RedisStandaloneConfiguration(
                        "redis.internal.example", 6379);

        SocketOptions sockets = SocketOptions.builder()
                .connectTimeout(Duration.ofMillis(150))
                .build();

        ClientOptions options = ClientOptions.builder()
                .socketOptions(sockets)
                .build();

        LettuceClientConfiguration client =
                LettuceClientConfiguration.builder()
                        .commandTimeout(Duration.ofMillis(250))
                        .clientOptions(options)
                        .build();

        return new LettuceConnectionFactory(server, client);
    }
}
~~~

Corresponding classes live in Spring Data Redis and Lettuce, such as `RedisStandaloneConfiguration`, `LettuceConnectionFactory`, `LettuceClientConfiguration`, `io.lettuce.core.ClientOptions`, `io.lettuce.core.SocketOptions`, and `java.time.Duration`; imports are omitted to focus on timeouts.

- `SocketOptions.connectTimeout`: TCP connection.
- `commandTimeout`: wait limit for Redis command completion per client configuration.
- Do not create multiple `RedisConnectionFactory` beans simultaneously assuming every `RedisTemplate` and `CacheManager` picks the right bean. Verify wiring and `@Qualifier` when multiple backends exist.
- The code only describes **standalone** Redis. For Sentinel or Cluster, replace the topology portion; do not treat this factory as supporting distributed failover just because it has timeouts.
- If Redis uses TLS, AUTH/ACL, special DNS, or custom reconnects, extra configuration is mandatory; these steps can affect total operation latency.
- `commandTimeout` is not a server CPU execution limit and does not auto-cancel commands Redis already received.

**When Spring Boot auto-configuration is available, simpler property configuration is usually preferred if sufficient.** Defining your own factory can alter how Boot configures Redis; verify connection/serializer/transaction/pooling behavior just like production.

## 13. Jedis: Separating Connection Timeout and Socket Timeout

Some applications choose **Jedis** as a synchronous Redis driver. Configuration names are generally understood as:

~~~text
connectionTimeoutMillis: TCP connect limit
socketTimeoutMillis:     socket read/write wait limit per client API
pool.maxWait:            connection pool borrow limit (if used)
~~~

Conceptual Java example:

~~~java
DefaultJedisClientConfig jedisConfig =
        DefaultJedisClientConfig.builder()
                .connectionTimeoutMillis(150)
                .socketTimeoutMillis(250)
                .build();
~~~

Builder APIs depend on the **Jedis version**; when connecting to Spring Data Redis, use version-compatible `JedisConnectionFactory` and `JedisClientConfiguration` rather than passing `DefaultJedisClientConfig` into a non-existent Spring overload.

**Point to verify via fault injection:** a command may suffer pool wait first and TCP/socket waits afterward. Measure total time of `RedisTemplate.opsForValue().get(...)` when connections are unavailable, Redis returns no response, and the network is blackholed.

Do not force a tiny timeout on every command: a 1 KiB hot `GET` and a multi-MB `MGET` have different latency profiles. Better is keeping cached values bounded, tailoring timeouts per workload class, and optimizing payloads/commands.

## 14. Redis Sentinel and Cluster: Failover Timeouts Differ from Normal Timeouts

In Redis Sentinel or Cluster, the stages are:

1. Client detects the connection to the primary failed.
2. Driver discovers the new primary/master or refreshes cluster topology.
3. DNS/network/TLS to the new node, authenticating if needed.
4. Command is retried, failed fast, or errored depending on the client.
5. Application cache loader/fallback reacts to timeout/miss/error.

~~~mermaid
sequenceDiagram
    participant S as Spring application
    participant L as Lettuce/Jedis
    participant O as Old Redis primary
    participant T as Sentinel/Cluster topology
    participant N as New primary
    S->>L: GET key
    L->>O: Command
    O--xL: Connection lost
    L->>T: Discover topology
    T-->>L: New primary/route
    L->>N: Connect + retry if policy allows
    N-->>L: Value or error
    L-->>S: Result within budget or timeout
~~~

**TCP connecting to the new node** needs a connect timeout; **discovery/failover** needs a total upper deadline; **waiting for command results** needs a command timeout. Redis Cluster `MOVED`/`ASK` and Redis Sentinel failover have dedicated driver mechanisms; do not replace them with random fallback loops across Redis nodes.

Redis replication is typically **asynchronous**: after failover, the new primary may lack a cached write already ACKed by the old primary. Short timeouts do not fix lost writes or stale data; for data requiring correctness, the authoritative database/source remains the source of truth.

During primary transitions, a write sent mistakenly to a **read-only** replica can receive a Redis **`READONLY`** error. This is a routing/topology or write-permission error, **not a cache MISS**. Clients must refresh topology/reconnect per driver, retry only within remaining deadline, and not send infinitely to the old node.

**Do not let 100 concurrent requests perform unbounded topology refreshes/reconnects.** Monitor reconnect attempts, driver event loops, topology refresh latency, READONLY/MOVED errors, pending command counts, and request p99 during failover.

## 15. Distinguishing Cache MISS, TIMEOUT, and NOT_FOUND

Three outcomes with very different semantics:

~~~text
Redis HIT(product:v8)    -> Cached value exists; still subject to freshness policy.
Redis MISS(nil)          -> No entry; can load source and cache-fill.
Redis ERROR/TIMEOUT      -> Unknown whether entry exists; cache backend failed.
DB NOT_FOUND             -> Authoritative source confirms entity absent.
~~~

**Do not write:**

~~~java
try {
    return redisGet(key);
} catch (Exception e) {
    return null; // Wrong if null is interpreted as NOT_FOUND.
}
~~~

If `null` from a cache error enters a negative cache or HTTP `404`, users may receive "does not exist" while the source still has the data.

A meaningful classification model:

~~~java
sealed interface CacheLookup<T> {
    record Hit<T>(T value) implements CacheLookup<T> {}
    record Miss<T>() implements CacheLookup<T> {}
    record Failure<T>(Throwable cause) implements CacheLookup<T> {}
}
~~~

A `Failure` can lead the service to **bypass cache and read the source within budget**, or return `503 Service Unavailable` if the source cannot be protected or staleness is disallowed. `Miss` can trigger the loader, while `NOT_FOUND` is only concluded after a successful source lookup adhering to access control.

### Negative Caching Must Have Its Own Policy

If an API needs to cache "product absent" to guard against cache penetration, use an explicit `NotFound` state with a short TTL and invalidation when a new entity appears. Never cache database timeouts, permission denied, or unavailable indexes as NotFound.

## 16. Spring Cache and CacheErrorHandler: Error Policies Must Be Explicit

When a method is annotated `@Cacheable`, cache lookups go through the Spring abstraction. The `CacheErrorHandler` mechanism lets applications control certain errors from `Cache.get/put/evict/clear`.

**The default error handler typically rethrows errors**; if a custom handler chooses to suppress GET errors, the interceptor can continue invoking the source method like a cache miss along the execution path. However, doing so can cause heavy load when Redis fails for every request.

Options by operation:

| Failed Operation | Possible Strategy | What Must Not Be Inferred |
| --- | --- | --- |
| GET | Fail fast or bounded source fallback | GET timeout = key does not exist |
| PUT | May treat cache as secondary optimization and log/retry per contract | PUT definitely did not run on server |
| EVICT | Retry/outbox/reconciliation when freshness matters | Source committed implies all caches cleared |
| CLEAR | Consider separate alerts/coordination | Clearing one manager automatically clears every JVM/CDN |

**`CacheErrorHandler` does not create circuit breakers, deadlines, or backpressure on its own.** Catching and silencing errors can keep the system "running temporarily" while hiding stale reads and lost invalidations. Cache error metrics must distinguish error types and impacts per cache name/backend.

When changing these policies, test against a **real Redis backend or failure-injected Cache decorator**. Do not just unit-test `@Cacheable` on a `ConcurrentMapCache` and conclude production Redis timeouts are handled.

## 17. Bounded Fallbacks: Avoid Saving the Cache by Breaking the Database

When Redis is unavailable, the source fallback path must balance availability and correctness:

~~~mermaid
flowchart TD
    R["Request"] --> C{"Circuit breaker/cache budget"}
    C -->|"Allow try"| G["Redis GET within deadline"]
    C -->|"Open"| F{"Source fallback budget left?"}
    G -->|"HIT"| H["Return value, check freshness"]
    G -->|"MISS"| F
    G -->|"TIMEOUT/ERROR"| F
    F -->|"Remaining, concurrency permits"| D["Query authoritative source"]
    F -->|"None"| E["Fail fast 503/429 per policy"]
    D -->|"Found"| X["Return result; cache fill per recovery policy"]
    D -->|"Not found"| N["404/negative policy"]
    D -->|"Error"| E
~~~

**The fallback path is a distinct load-bearing path.** When Redis has a 95% hit rate, the database may be sized for 5% of requests. During a Redis outage, suddenly shifting 100% of requests to the database can bring down the entire system.

Needed:

- Bounded DB connection pools/source concurrency.
- Bulkheads, rate limits, request shedding, and circuit breakers with proper recovery times.
- A separate DB retry budget; do not retry repeatedly after a cache timeout.
- Load-shedding mechanisms like stale-if-error **only when business accepts staleness**.
- Metrics for fallback QPS, source saturation, and p99 to tell whether policy is protecting or harming the source.

**Example:** 90% cache HIT at 10,000 requests/s corresponds to roughly 1,000 source reads/s in a simple model. A Redis outage can push that to 10,000 source reads/s, a **10× increase**, before counting retries or stampedes. Without a bulkhead, even a small cache timeout can still cause a database outage.

## 18. Timeouts Across HTTP/Gateway, Redis, and DB Must Coordinate

An HTTP gateway with a 500 ms deadline while the Spring service uses a 2-second Redis command timeout has inverted budgets: the gateway closes the response before the Redis client even gives up.

Control at least these boundaries:

~~~text
Client request deadline
  -> API gateway / ingress timeout
  -> Spring HTTP service deadline
  -> Cache lookup/connect/pool/command timeout
  -> Database/search client timeout
  -> HTTP response write budget
~~~

**Do not leave upstream timeouts unbounded** or equal to the exact HTTP deadline without leaving room for serialization/response. However, do not apply a naive formula like "every lower tier must always time out 10 ms earlier than the tier above" ignoring concurrent work and retries; measure and compute the remaining deadline at call time.

Distinguish mechanisms:

- `@Transactional(timeout=...)` or DB statement timeouts limit **transactions/queries**, not Redis connect/command timeouts directly.
- `CompletableFuture.orTimeout(...)` can time out the future, yet **does not guarantee cancelling running Redis I/O**; some implementations keep consuming connections and resources.
- Reactor `.timeout(...)` stops the reactive subscriber path per contract, yet **does not prove the Redis-side command was retracted**.
- Servlet async timeouts/gateway timeouts do not automatically close every downstream command.
- When using request context deadlines, ensure propagation across executors/threads/reactive contexts and update on every retry.

**The testable guarantee** is that requests return errors or fallbacks on time and backend resources do not accumulate unboundedly after callers leave.

## 19. Retries After Timeout: Idempotency Decides Safety

After a Redis operation times out, the state may be:

~~~text
A. Command never reached Redis.
B. Command arrived but not yet executed.
C. Command executed; response did not reach client.
D. Command succeeded but client timed out due to queue/network.
~~~

**Client timeout is not rollback.** Retry behavior depends on semantics:

| Operation | Retry on Timeout | Warning |
| --- | --- | --- |
| `GET` | Possible if deadline remains | Retries add load/latency |
| `DEL K` | Relatively idempotent for key absence | Late DEL may delete a newly filled entry |
| `SET K V EX ttl` | Only if V is still right with suitable version guard | Old snapshot can overwrite new; refreshes TTL |
| `INCR` | **Do not retry blindly** | Can increment twice |
| `LPUSH`, `XADD` | Do not retry blindly | Duplicate events |
| `EVAL` with side effects | Needs request ID/idempotency | Script may already have run |
| `MULTI/EXEC` | Do not treat timeout = rollback | Unknown if client missed EXEC result |

Before retrying, ask: is **deadline** left, is the error transient, is the command **idempotent with respect to source version**, is the backend overloaded, and is the retry worth its cost? For a cache GET, **one short attempt followed by a bounded fallback** is often easier to control than multiple attempts before calling the DB.

### Retry Amplification

If the driver retries three times and the service also retries three times, one request can generate:

\[
N_{\mathrm{attempts}}\le3\times3=9.
\]

If the gateway also retries the whole HTTP request, load amplifies further. Choose one primary layer responsible for retries, set a total elapsed-time budget, bounded backoff + jitter, and measure actual attempt counts. For post-commit invalidation, **outbox/reconciliation** is more reliable than blocking requests to loop DEL until Redis recovers.

## 20. Circuit Breaker: Fail Fast When Redis Repeatedly Fails

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Errors/slow calls exceed threshold
    OPEN --> HALF_OPEN: Recovery wait expires
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails
~~~

- **CLOSED:** allows Redis calls, measures success/failure/slow calls.
- **OPEN:** stops waiting on Redis per request; invokes bounded source fallback or returns error per policy.
- **HALF_OPEN:** allows only a few bounded probes, avoiding floods right as Redis recovers.

**Circuit breakers do not replace timeouts:** if calls never finish, the breaker may not receive signals in time. Conversely, **timeouts do not replace breakers:** if Redis is down, every caller still wastes tens/hundreds of ms before falling back.

Configuration must distinguish:

- `nil` from Redis GET is a **normal MISS**, not a failure to open the breaker.
- `RedisConnectionFailureException`, timeouts, or network exceptions can be failures.
- Authentication/serialization/config errors usually cannot be cured by repeated retries.
- The Redis GET breaker should not be mixed with a critical DB write breaker.
- Measure OPEN duration, half-open failures, suppressed calls, reconnects, and source fallback traffic.

## 21. Bulkheads Protect the Database When the Cache Dies

Suppose 5,000 requests/s, Redis HIT 90%, and the database normally handles about 500 reads/s in a simple model. During a Redis outage, cache misses/errors can send **5,000 reads/s** flooding to the DB—a 10× jump even when the Redis timeout is only 50 ms.

~~~mermaid
flowchart LR
    A["HTTP requests"] --> R{"Redis cache/circuit"}
    R -->|"HIT"| H["Fast return"]
    R -->|"MISS/ERROR"| B{"Source bulkhead"}
    B -->|"Permitted"| D["Database with deadline"]
    B -->|"No slot/budget"| E["503/429 or stale if allowed"]
    D -->|"Found"| S["Return result"]
~~~

Source protection:

1. Concurrency semaphores and bounded queues for source queries.
2. Bounded DB connection pools/statement timeouts.
3. Rate limits/budgets per endpoint or request class.
4. Do not retry the DB when past deadline or when the pool is saturated.
5. Consider dropping expensive secondary fields like facets/counts during degradation if product allows.
6. Stale fallback **only** for data classes allowed to be old.
7. Clearly distinguish overload, cache MISS, DB NOT_FOUND, and backend errors.

**Timeouts protect each caller's time; bulkheads protect the source's capacity.**

## 22. Cache Stampede When Redis Times Out or TTL Expires

~~~mermaid
sequenceDiagram
    participant A as JVM A
    participant B as JVM B
    participant R as Redis
    participant D as Database
    A->>R: GET hotKey
    B->>R: GET hotKey
    R--xA: Timeout
    R--xB: Timeout
    A->>D: Fallback SELECT hotKey
    B->>D: Fallback SELECT hotKey
    D-->>A: Snapshot
    D-->>B: Snapshot
~~~

When many callers simultaneously hit MISS or Redis ERROR, you need:

- **Local single-flight** per key inside each JVM, e.g., Caffeine atomic `get(key, loader)` or `@Cacheable(sync=true)` with supporting providers.
- **Distributed per-key coordination** only when duplicate source loads are measured to create significant load; leases need TTL, token-safe release, and fencing/version guards if data is sensitive.
- **Bounded source concurrency** so a Redis outage does not become a DB outage, since distributed locks in Redis may also be unavailable when Redis fails.
- **TTL jitter** so many keys do not expire together.
- **Canonical cache keys with full tenant/scope**, so queries with different permissions are never coalesced.
- Never lock globally across all keys because one slow hot key will stall all other queries.

## 23. Local Caffeine Has No TCP Timeout, Yet Loaders Still Need Deadlines

Caffeine stores objects in the JVM, so a basic cache HIT does not wait on Redis TCP. On a MISS, however, the loader may call a DB/HTTP/search index and become slow.

~~~java
LoadingCache<String, ProductSnapshot> cache =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .build(key -> repository.load(key));
~~~

If `repository.load(key)` blocks indefinitely, `cache.get(key)` can also block. Therefore:

- Set DB/query/socket timeouts and absolute operation deadlines on the loader.
- Bound source concurrency and coordinate the same hot key within each JVM.
- Caffeine local single-flight **does not span multiple JVMs**.
- Never cache exceptions/timeouts as `NOT_FOUND`.
- Check `refreshAfterWrite`, async reload, and version semantics if used.
- Set `maximumSize`/`maximumWeight` to avoid heap/GC causing abnormal latency.

A Caffeine L1 holding an old copy can act as a Redis-failure fallback **only when freshness/authorization policies permit**.

## 24. Stale-If-Error Is Its Own Business Contract

When Redis TIMES OUT, the application may want to use `lastKnownGood`:

~~~text
Cache ERROR/TIMEOUT
  -> If business allows stale and staleAge <= approved budget:
       return last-known-good snapshot, emit stale-serve metric
  -> Otherwise:
       bounded authoritative source fallback or return 503
~~~

**An expired Caffeine entry may no longer be retrievable via `getIfPresent`.** Serving stale copies requires a dedicated design retaining the last valid snapshot, or an intentional cache policy; never assume expired entries remain readable.

| Data | Stale Fallback | Risk |
| --- | --- | --- |
| Public product description | Possibly for a short time | Showing old name/image |
| Non-sensitive feature flag | Possibly per version/SLO | Some flags need emergency shutoff |
| Public news/articles | Possibly | Removing violating content must take priority |
| Display inventory | Informational only | Never use to decide stock reservations |
| Checkout price/balance | Never use to decide | Wrong transaction |
| Recently revoked permissions | Usually no | Security risk |

**HTTP `stale-if-error`** is a directive for HTTP caches under permitted protocol conditions, not an automatic Redis/Caffeine configuration. A Spring Cache entry does not automatically read HTTP `Age` or `Cache-Control`.

## 25. Timeouts During Post-Commit Invalidation

After the database commits v8, the application normally has to delete or update caches and notify related layers:

~~~text
Database COMMIT v8
  -> Redis EVICT product:42
  -> Caffeine L1 invalidation on relevant JVMs
  -> CDN purge if HTTP responses are cached
~~~

A Redis DEL timeout **does not tell for sure whether DEL ran**. If deletion failed, old data can keep being served post-commit; if retried too late, it can delete a freshly loaded value.

Needed:

1. Ensure invalidation triggers genuinely after commit, e.g., `AFTER_COMMIT` events or an appropriate transaction-aware cache manager.
2. For businesses that cannot lose events, use a **transactional outbox**, idempotent consumers, retries/reconciliation.
3. Track failures and lag of each cache backend; Redis DEL does not auto-evict other JVMs' Caffeine or CDNs.
4. Guard late loaders with generations or version-aware conditional publishing.
5. Do not let Redis retries extend the whole HTTP deadline once the DB committed; handle asynchronously with reliable mechanisms when needed.

**Late-loader race:**

~~~text
T0 Reader A GET Redis MISS; reads DB v7 then pauses.
T1 Writer B COMMITs DB v8.
T2 Writer B EVICTs Redis key.
T3 Reader A wakes up, SETs key=v7 after eviction.
~~~

Small timeouts do not prevent this race. Use versioned namespaces or atomic compare-and-set fencing by source version. For query/list caches, a **dataset/index generation** is usually needed rather than a single product version.

## 26. Pipelining, Batching, and Lua: Timeouts Do Not Guarantee Rollback

| Call Style | Advantage | On Timeout |
| --- | --- | --- |
| `MGET` | Fewer round trips for multiple keys with same access profile | Large payloads slow responses |
| Pipeline multiple `SET`s | Reduces RTT | Some commands may have run without replies received |
| `MULTI/EXEC` | Redis transaction within supported scope | Client timeout does not mean EXEC did not happen |
| `EVAL` / Lua | Atomic logic processing on one node | Heavy scripts block server; client timeout does not auto-stop |
| Parallel commands | Reduces elapsed time when independent | Increases pending commands and server load |

Set **batch sizes, payloads, concurrency, and command deadlines** per workload. Redis Cluster constrains hash slots on multi-key operations; `CROSSSLOT` errors are key/routing design bugs, **unfixable by raising timeouts or retrying**.

Do not confuse **batching** with **parallelism** or **atomicity**. A mid-pipeline timeout is never proof that Redis rolled back already-executed SETs.

## 27. Metrics and Alerts: Measuring Where Requests Actually Spend Time

A request can be slow in places where the Redis server itself is not slow at all:

~~~text
DNS/discovery       30 ms
Pool wait           80 ms
Client queue       150 ms
Network transfer    25 ms
Redis CPU execution  2 ms
Decode/scheduling   13 ms
Application work    20 ms
-------------------------
Total              320 ms
~~~

Looking only at Redis `SLOWLOG`, a 2 ms server command execution looks fine. Yet the user waited 320 ms.

| Metric | What to Measure | How to Use |
| --- | --- | --- |
| Cache operation duration | Wall-clock GET/PUT/EVICT | Compare p95/p99 against cache budget |
| Connection establish/errors | DNS, TCP, TLS if instrumented | Detect reconnects/network issues |
| Pool wait/active/idle | Borrow latency/waiters | Detect pool exhaustion |
| Client pending commands | Queue depth/age | Detect overload |
| Redis driver command duration | Client-side command time | Cross-check server CPU/network |
| Timeout by stage | connect, borrow, command, request | Do not lump everything into one error |
| Circuit breaker state | OPEN/HALF_OPEN and probe counts | Track fail-fast/recovery |
| Retry attempts | Redis attempts per logical request | Detect retry amplification |
| Source fallback QPS | DB/search traffic after cache failure | Protect source |
| Source pool saturation | Active/waiters/queue | Detect outages spreading to DB |
| Stale-read/version mismatch | Old data after write | Protect correctness |
| HTTP p95/p99/5xx | End-to-end SLO | Assess real outcomes |

**Do not use raw cache keys, user IDs, or tokens as metric labels**: cardinality explodes and data leaks are possible. Use cache name, endpoint class, Redis node/region, operation, and standard failure classes.

### Why Mean Latency Is Misleading

If 99% of GETs take 2 ms and 1% take 500 ms, the average may be only a few ms while HTTP p99/p99.9 is terrible. Never set timeouts solely from the mean; examine tail percentiles, failure injection, Redis failovers, and how false timeouts impact retries/fallbacks.

## 28. Java: Monotonic-Clock-Based Deadlines

A helper computing **remaining time** inside a single JVM:

~~~java
import java.time.Duration;

public final class OperationDeadline {
    private final long expiresAtNanos;

    private OperationDeadline(long expiresAtNanos) {
        this.expiresAtNanos = expiresAtNanos;
    }

    public static OperationDeadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException(
                    "Budget must be positive");
        }
        return new OperationDeadline(
                System.nanoTime() + budget.toNanos());
    }

    public Duration remaining() {
        long nanos = expiresAtNanos - System.nanoTime();
        return Duration.ofNanos(Math.max(0L, nanos));
    }

    public boolean expired() {
        return remaining().isZero();
    }
}
~~~

`System.nanoTime()` is suited for computing elapsed time within a process, not as a UTC timestamp passed across hosts. When propagating deadlines across HTTP/gRPC, establish clear deadline/remaining-budget conventions accounting for clock skew; never send raw JVM A nanoTime values as timestamps for JVM B.

This helper **does not automatically cancel Redis/DB I/O**. Every client needs proper timeouts/cancellations, and the application must recheck remaining budget **before every retry and source fallback**.

~~~text
requestDeadline = 300ms
reserveResponse = 40ms
redisAttemptBudget = min(40ms, remaining - reserveResponse)
if time left permits:
    Redis GET
    HIT -> return
    MISS -> source query within remaining deadline
    ERROR -> bounded fallback only if source policy permits
else:
    fast failure; don't spawn another attempt
~~~

If remaining is negative or less than the response reserve, avoid performing negative timeout arithmetic that leaves drivers choosing infinite waits.

## 29. Async/Reactive Timeouts Do Not Necessarily Abort Server Commands

In a WebFlux service:

~~~java
Mono<ProductSnapshot> loaded =
        redisRead(key)
                .timeout(Duration.ofMillis(80))
                .onErrorResume(
                        TimeoutException.class,
                        ignored -> boundedSourceRead(key));
~~~

`redisRead` and `boundedSourceRead` are application-provided methods returning `Mono`; import Reactor and `TimeoutException` appropriately. The fallback still needs **circuit/bulkhead/remaining deadline**, not spawning unbounded source queries on every timeout.

`Mono.timeout()` errors and cancels the subscriber per Reactor semantics, yet does not prove the command sent to Redis was rolled back. `CompletableFuture.orTimeout()` can likewise time out the future while underlying I/O keeps running. The gateway returning 504 does not mean all Redis/DB pending calls were freed.

Do not block the event loop with arbitrary synchronous `get()` calls. Choose sync/reactive APIs matching your stack, verify cancellation propagation, and measure resource cleanup under fault injection.

## 30. Deployment Environments Requiring Separate Measurement

| Environment | Risk | What to Check |
| --- | --- | --- |
| Redis standalone same AZ | Pool saturation, server queue, network glitch | GET p99 and borrow wait |
| Redis Sentinel | Primary failover, reconnect, discover master | Recovery time and attempts |
| Redis Cluster | MOVED/ASK, topology refresh, hot slot | Route/slot, pending commands |
| Multi-region Redis | High RTT, TLS, packet loss | Regional percentiles |
| Kubernetes | Pod churn, DNS, cold-start storms | Connection/reconnect rates |
| 8 Spring Boot replicas | Concurrent MISS and source amplification | Source QPS, bulkhead |
| Caffeine L1 | Loader blocking, heap/GC, per-JVM staleness | Loader time, cache size |
| CDN + origin | Edge purge, origin request bursts | HTTP deadline, origin QPS |
| Heavy Lua/batch jobs | Redis event loop blocked | SLOWLOG, server CPU/p99 |

**Do not copy a timeout from local Docker into multi-region production.** Timeouts must match endpoint SLOs, network paths, response sizes, and percentiles. Too small a limit causes false failures and retry storms; too large makes requests hold threads/connections, worsens tail latency, and masks overload.

## 31. Test Matrix for Timeouts, Failovers, and Source Load

**Testing only that Redis GET returns correct data is insufficient.** Construct controlled failure conditions and observe **end-to-end durations, attempts, connection cleanup, source amplification, and correctness**.

| Test Scenario | How to Reproduce | What to Verify |
| --- | --- | --- |
| Redis fast HIT | Warm cache, normal operation | Accurate value/version, low latency |
| Redis MISS | Delete valid key | Calls source and cache-fills per policy |
| TCP connect blackhole | Test proxy/firewall silently drops packets | Connect timeout and request deadline take effect |
| Connection refused | Stop test Redis listener | Fail fast, bounded retries/breaker |
| Redis command no response | Network fault proxy holds/delays response | Command timeout, no infinite pending |
| Pool exhausted | Hold all pool connections in test | Pool borrow wait has max-wait; no long stall |
| DNS/topology delay | Inject delay/error in discovery | Total request still obeys deadline |
| TLS handshake delay | Fault injection on TLS path | Connect/TLS/total deadline verified |
| Sentinel primary failover | Kill/restart primary in test cluster | Topology reconnect bounded, no retry storm |
| Cluster MOVED/ASK | Migrate slots/topology | Driver reroutes; do not treat topology error as NOT_FOUND |
| Redis slow Lua command | Test command with controlled delay | Client timeout does not assume server rollback |
| Network ACK loss after SET | Drop response after server received it | Retry neither writes stale nor duplicates side effects |
| Redis outage + many callers | Same hot key across multiple JVMs | DB fallback QPS is bounded |
| Cache invalidation timeout | Redis DEL fails after DB commit | Outbox/retry/observability, not assumed converged |
| Late loader | Reader v7 pauses, writer v8 commits + evicts | Does not overwrite new namespace/version |
| Recovery half-open | Redis recovers after outage | Only finite probe count then recovers |
| Source timeout on fallback | DB slower than remaining deadline | Stops trying to finish past request deadline |

Use a **network fault proxy**, Redis test containers/clusters, or controlled fault-injection infrastructure. Never send blocking commands to production Redis to simulate timeouts. Concurrency tests should use **barriers/latches/fake clocks** to stabilize ordering instead of random sleeps.

### Order of Timeout Testing Matters

A test that initializes the Redis connection first and blocks the network afterward tests **command timeout**, **not connect timeout**. A pool exhaustion test must create contention **at the pool** rather than slowing down the Redis server. If a failing proxy returns RST immediately, that is connection reset, **not a silent timeout case**.

Thus every test must verify the exact stage being blocked, rather than merely asserting an exception message contains the word "timeout."

## 32. Benchmark Example: Normal Performance vs Fault Tolerance

Suppose a Spring Boot API handles **5,000 requests/s**, Redis HIT 90%, database steady at ~500 reads/s, HTTP deadline **300 ms**. This is an illustrative model for constructing tests, **not recommended parameters for every system**.

### A. Design Budget

| Item | Max Budget on MISS/ERROR Path |
| --- | ---: |
| Auth/validation | 25 ms |
| Total Redis cache operation | 50 ms |
| DB fallback | 160 ms |
| Serialization/HTTP response reserve | 35 ms |
| Scheduling/queue margin | 30 ms |
| **Total** | **300 ms** |

On a cold-connect path, a 50 ms cache operation might budget e.g. pool 8 + TCP 15 + command 22 + decode 5 ms. This is **strictly an experimental breakdown**. Never force a 15 ms connect timeout across multi-region networks with incompatible RTT; if real connects take longer, adjust the architecture, budgets, connection reuse, or SLO.

### B. Fallback Calculation When Redis Fails

Normally:

\[
Q_{\mathrm{DB}}\approx5000(1-0.90)=500\ \mathrm{reads/s}.
\]

During a Redis outage, if all requests fall back unboundedly:

\[
Q_{\mathrm{DB}}\approx5000\ \mathrm{reads/s},
\]

**10×** normal, excluding retries or stampedes. Even if cache command timeout is only 50 ms, the DB can still overload.

A protective strategy:

1. Redis breaker opens after measuring repeated errors (threshold per SLO).
2. Allow a subset of GETs to serve stale within budget; never apply to strict transactions.
3. Bound the source via bulkheads/rate limits sized to real capacity.
4. Requests unable to finish in time are shed/failed fast instead of forming unbounded queues.
5. Admit only a limited number of probes when Redis recovers.
6. When the breaker closes, avoid all instances warming all keys at once.

**Measure both availability and correctness:** do not count 200 responses from stale copies exceeding SLA as success, and do not count false 404s from cache TIMEOUT as valid MISSes.

## 33. Anti-Patterns When Setting Timeouts

| Anti-Pattern | Why Dangerous | Fix |
| --- | --- | --- |
| Setting only `connect-timeout` | Commands on existing connections still wait | Separate command deadline |
| Setting only `commandTimeout` | Pool/DNS/TLS may wait outside bounds | Total operation/request deadline |
| HTTP deadline shorter than Redis timeout | Work continues after caller leaves | Propagate remaining deadline |
| Infinite retries until Redis recovers | Retry storm, exceeds SLO | Bounded attempts/elapsed budget |
| Retrying `INCR` after timeout | May increment twice | Idempotency token/authoritative source |
| Timeout = cache MISS | Masks errors, pushes load and false NOT_FOUND | Classify HIT/MISS/ERROR |
| Unbounded DB fallback | Redis outage becomes DB outage | Bulkhead/circuit breaker |
| Swallowing all cache evict exceptions | Long-lived stale cache, hard to detect | Outbox/retry/lag metrics |
| Treating `sync=true` as distributed lock | Multiple JVMs still duplicate loads | Measure duplicate loads, proper coordination |
| Increasing pool and timeout together on high p99 | Masks saturation, wastes memory/threads | Inspect queues/bottlenecks first |
| Too short timeout for all payloads | False timeouts and reconnect storms | Classify workloads, bound values |
| Overly long timeout "to be safe" | Bad tail latency, resource retention | Fail fast per SLO |
| Async future timeout = server stopped | Side effects may already have occurred | Idempotency/version and cancellation tests |
| Redis failover = guaranteed zero cache write loss | Asynchronous replication | Authoritative source/versioning |
| Relying on stale cache for permissions/stock holds | Violates correctness/security | Read authoritative source |
| Caffeine GET is fast so loader needs no timeout | MISS still blocks on source | Loader deadline/DB timeout |
| Checking only Redis server SLOWLOG | Misses client pool/queue/network | Wall-clock and stage metrics |
| Raising timeouts to fix CROSSSLOT | Key placement bug, not slowness | Fix key/slot/command design |

A timeout configuration working smoothly under normal conditions can fail completely under a network partition. **Test adverse conditions too, not just happy paths.**

## 34. Pre-Release Checklist

~~~yaml
# Architectural checklist, not a runnable Spring Boot configuration.
service: DATA_CACHING
chapter: Fault Tolerance
topic: Setting Wait Timeouts for Connections and Operations
request:
  absoluteDeadline: defined-per-endpoint
  remainingBudget: propagated-before-fallback-and-retry
  responseReserve: positive
redis:
  driver: lettuce-or-jedis-explicit
  connectTimeout: measured
  commandTimeout: measured
  poolBorrowTimeout: bounded-if-pooling
  tlsAndDiscovery: included-in-operation-budget
  pendingCommandQueue: bounded
  sentinelOrCluster: topology-aware-if-used
retry:
  totalElapsedTime: bounded
  attempts: bounded
  sideEffectIdempotency: required
  operationUnknownOutcome: handled
cache:
  missVsError: distinct
  invalidation: after-source-commit
  put: version-aware-when-needed
  localCaffeineLoader: bounded
fallback:
  sourceConcurrency: bounded
  sourceTimeout: within-remaining-deadline
  staleResponse: only-if-business-allows
reliability:
  breakerAndBulkhead: configured-where-needed
  outboxForCriticalInvalidation: when-required
  failover: tested
monitoring:
  - connection-and-command-timeouts
  - pool-wait-and-pending-queue
  - api-p95-p99
  - cache-hit-miss-errors
  - retry-amplification
  - source-fallback-qps
  - stale-read-and-invalidation-lag
~~~

Questions you must be able to answer:

1. **What is the endpoint's SLO/deadline?** Does the Redis timeout leave time for DB fallback and HTTP response?
2. **Which timeout controls TCP connect?** Are DNS/TLS/discovery covered by the overall deadline?
3. **Which timeout controls a Redis GET/SET?** Does it start at queueing or when the command is sent?
4. **If the connection pool runs out**, how long do callers wait and what happens when max-wait expires?
5. **Does the driver pool or share connections?** Is a configured pool actually being used?
6. **If Redis TIMES OUT**, are errors, misses, and NOT_FOUND separated in both controllers and metrics?
7. **When Redis ACKs are lost**, are retries of SET/DEL/INCR safe?
8. **How many retry layers exist** (driver, service, gateway)? What is the max total attempts?
9. **Once the breaker opens**, at most how many requests/s and concurrent queries reach the database?
10. **Do Caffeine loaders waiting on the source** have dedicated deadlines? Do they enforce per-JVM single-flight?
11. **Does Redis primary failover** cause requests to wait past HTTP deadlines or lose cache writes?
12. **Where are after-commit invalidation timeouts** retried/reconciled? Are lag logs/metrics present?
13. **Is stale fallback** ever used for permissions, checkout prices, or balances?
14. **Have you tested TCP network blackholes separately from connection refused**?
15. **Have you measured end-to-end p99**, pending command queues, pool waits, and source QPS under outage?
16. **Have you tested late-loaders** and side effects, rather than merely asserting HTTP 200?

## 35. Self-Check Questions

1. How does connection timeout differ from command timeout in terms of the stage bounded?
2. Why is `commandTimeout=100ms` insufficient to guarantee a request waits on Redis for at most 100ms?
3. When does pool acquisition timeout matter?
4. Are `socket read timeout` and absolute operation deadline always equivalent?
5. Why calculate remaining deadline before DB fallback?
6. With a 300ms HTTP deadline, 25ms auth, and 40ms Redis used, how much time remains before subtracting reserve?
7. Does a client Redis SET timeout confirm the server has not written the data? Why?
8. Is `INCR` safe to retry blindly after a timeout?
9. Why can a DEL retry delete a freshly loaded entry?
10. With 3 driver retries and 3 service retries, how many attempts can one logical operation generate?
11. How do cache MISS, CACHE ERROR/TIMEOUT, and DB NOT_FOUND differ?
12. What can the default `CacheErrorHandler` vs custom error policies do when Redis GET fails?
13. What problem does a circuit breaker solve that a standalone timeout does not?
14. How does a bulkhead protect the DB during a Redis outage?
15. Why does `@Cacheable(sync=true)` on Caffeine not automatically guarantee a cluster-wide single loader?
16. Is an expired Caffeine entry guaranteed to still be readable for stale fallback via `getIfPresent`?
17. During Redis Sentinel failover, what stages must be accounted for beyond command timeout?
18. Is Redis Cluster `CROSSSLOT` a transient error retriable with a larger timeout?
19. Why does asynchronous Redis replication affect data freshness after failover?
20. Does a client-side Lua script timeout prove Redis aborted the script?
21. Do `Mono.timeout` and `CompletableFuture.orTimeout` guarantee server commands roll back?
22. At 5,000 requests/s and 90% HIT, what QPS does the source receive before/after a Redis outage under the simple model?
23. Why can Redis `SLOWLOG` be low while client-side Redis GET p99 is high?
24. Design a fault-injection test distinguishing a TCP connect blackhole from pool exhaustion.
25. If DB COMMITs v8 and Redis DEL times out, which mechanism avoids losing invalidation?
26. How do you stop a paused v7 reader from overwriting the cache after a v8 writer?
27. When should you return stale public descriptions vs returning 503 vs reading the authoritative source?
28. Propose cache, source, and response budgets given an HTTP deadline, and explain the measurements needed before deploy.

## 36. Conclusion: Timeouts Are a Budget, Not a Single Number

**Setting wait timeouts for connections and operations** is a foundational part of **fault tolerance** when using Redis, Caffeine, and Spring Cache. **Connect timeout** bounds connection opening; **command/response timeout** bounds waiting on one command; **pool-acquisition timeout** bounds waiting for a connection; and **absolute request deadline** caps the total time the entire execution path may consume.

When Redis fails, the application must distinguish **MISS, ERROR, and NOT_FOUND**, avoid un-idempotent retries, bound fallbacks so the database does not collapse, and track pools/queues/p99. Timeouts **do not prove Redis rolled back**, do not automatically stop late loaders, do not evict Caffeine on other JVMs, and do not solve replication lag; those problems require dedicated versioning/invalidation, outboxes, and consistency policies.

In **DATA_CACHING**, start from **business SLOs**, select timeouts matching your stack and measured load, keep every attempt under the remaining deadline, protect the source with bulkheads/circuit breakers, and test failovers, network blackholes, stale reads, and retry amplification.

**A fault-tolerant cache system is not only fast on HITs: it also knows when to stop on time, keep the source alive, and ensure business decisions never rely on untrusted cache states.**
