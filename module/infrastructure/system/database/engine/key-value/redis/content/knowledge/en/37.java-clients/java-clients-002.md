# Connection Management, Client Lifecycle, and Resources

In a Java application, a Redis command is often only a few lines long, but the resources behind it live much longer: TCP sockets, TLS sessions, authentication state, I/O threads, buffers, timers, and connection pools. If you recreate those resources on every request, share the wrong objects, or close them at the wrong time, the application can exhaust connections and increase latency even while Redis still has plenty of capacity.

Lifecycle design must answer three questions: which objects are shared, which objects are borrowed exclusively for an operation, and which component is responsible for closing them. The answers depend on the client model. This lesson compares how to use Lettuce, Jedis, and Spring-managed resources, and then connects them to timeouts, load limits, reconnects, and shutdown.

## 1. Distinguishing Client, Connection, and Command Facade

Do not call every object in the library a "connection." They have different roles:

| Component | Role | Typical Lifecycle |
|---|---|---|
| High-level client | Configures, creates connections, manages resources and topology | Lives with the application or a Redis configuration |
| Physical connection | Channel to a Redis endpoint, with its own state | Long-lived or managed by a pool |
| Logical/cluster connection | Abstraction that can route to multiple nodes | Lives with the component using it |
| Command facade | Synchronous, asynchronous, or reactive API over a connection | Depends on the underlying connection object |
| Connection pool | Manages a set of connections that can be borrowed and returned | Lives with the application |
| Pool lease | Permission to use a borrowed resource | Covers only the necessary operation |
| Shared I/O resources | Event loops, executors, timers, name resolvers | Managed by their designated owner |

An asynchronous facade does not mean a new socket. A Cluster client also does not necessarily have only a single socket: there may be connections to multiple nodes and channels serving topology or other functions.

The goal is not to always use exactly one connection or always use a pool. The goal is to use the sharing model supported by the client, keep connection-scoped state in a private scope, and set appropriate resource limits.

## 2. Two Common Models: Shared and Exclusively Borrowed

### 2.1. Lettuce and Multiplexed Connections

Lettuce supports stateful connections that can be used from multiple threads for operations permitted to be shared. Many regular commands can be dispatched over the same connection, instead of each thread holding a separate socket.

For independent commands such as `GET`, `SET`, `HGET`, or `ZADD`, a shared connection can be a suitable choice. This does not mean every sequence of operations on that connection is safe when interleaved between requests.

Cases that must be separated include:

- Blocking commands such as `BLPOP` or `XREADGROUP BLOCK`.
- Workflows using `WATCH`, `MULTI`, `EXEC`, or `DISCARD` state.
- Operations changing the connection's database with `SELECT`.
- Batch modes with manual flush control.
- Subscriptions with their own lifecycle and traffic.

A blocking command can hold the connection's processing pipeline, forcing unrelated commands to wait. Transaction state also belongs to the connection, not to a specific Java thread calling the API.

### 2.2. Jedis and Pooled Leases

A direct `Jedis` object typically represents a single connection and should not be shared concurrently by multiple threads. The common pattern is to keep a long-lived `JedisPool`, borrow a `Jedis` for an operation, and return it via `close()` in try-with-resources.

High-level classes such as `JedisPooled` or `JedisCluster` have their own connection management models and can be shared according to their contracts. Do not infer that because a pool-managing object can be shared, every `Jedis` obtained from a pool can also be shared.

| Model | Shared Object | Dedicated/Exclusive Object |
|---|---|---|
| Regular Lettuce | Client and connection suitable for independent commands | Connection for special state or blocking operations |
| JedisPool | Pool | Borrowed `Jedis` |
| JedisPooled | Pooled client manager object | Internal resources per API contract |
| Spring Data Redis | Beans configured for sharing | Connection/callback per framework mechanism |

You must read the contract of the library version in use before applying an assumption to every class named Redis. The examples below focus on lifecycle and do not replace security and timeout configurations for your deployment environment.

## 3. Creating Resources at Application Lifecycle Boundaries

A typical design has these stages:

```text
Startup
    -> read configuration and secrets
    -> create client or pool
    -> create long-lived connections
    -> verify required readiness
    -> accept requests

Serving
    -> share application-level resources
    -> borrow short-lived resources when needed
    -> bound the number of in-flight tasks

Shutdown
    -> stop accepting new work
    -> complete or hand off running work
    -> close connections/pools
    -> close the client and owned I/O resources
```

Do not create a client or pool inside each controller request. Doing so triggers TCP, TLS, and authentication setup and can create additional threads and buffers. If only part of the resources are closed, the application can also leak sockets or prevent the JVM from exiting.

Do not use an arbitrary static variable as the sole way to handle lifecycle. Dependency injection or an infrastructure component with a clear owner gives better control over configuration, testing, and shutdown order.

### 3.1. Lettuce Example with Clear Ownership Scope

This snippet uses basic Lettuce APIs to illustrate who closes the connection and who closes the client:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import java.time.Duration;

public final class LettuceLifecycleExample {
    public static void main(String[] args) {
        RedisURI uri = RedisURI.Builder
                .redis("127.0.0.1", 6379)
                .withTimeout(Duration.ofSeconds(2))
                .build();

        RedisClient client = RedisClient.create(uri);
        try {
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                connection.sync().setex("demo:lifecycle", 60, "ready");
                String value = connection.sync().get("demo:lifecycle");
                System.out.println(value);
            }
        } finally {
            client.shutdown();
        }
    }
}
```

The small program closes resources when finished. In a server, the `try` scope corresponds to the entire serving lifetime, not each HTTP request. If `connect()` fails, the outer `finally` block still closes the created client.

`connection.sync()` is a facade over the connection, not a new connection resource that must be closed after each command. Closing a shared connection right after a `GET` will deprive other requests of access.

### 3.2. JedisPool Example and Short-Term Lease

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class ProductCache {
    private final JedisPool pool;

    public ProductCache(JedisPool pool) {
        this.pool = pool;
    }

    public String find(String productId) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.get("product:" + productId);
        }
    }
}
```

`ProductCache` receives the pool from outside, so it does not close the pool inside `find()`. The pool's owner closes it when the application stops.

For a resource obtained from `JedisPool`, `jedis.close()` normally returns the resource to the pool according to the library's mechanism. It does not have the same lifecycle meaning as closing a directly created, non-pooled `Jedis`.

Try-with-resources ensures the resource-return path even if `GET` throws an error. Do not retain a `Jedis` reference and continue using it after exiting the borrow scope; by then the pool may have handed the resource to another task.

## 4. Safe Sharing Differs from State Isolation

A shared connection can be safe when sending individual independent commands, yet not guarantee that a sequence of commands from request A will not be interleaved by request B.

Transaction state example:

```text
Request A: MULTI
Request B: SET unrelated:key value
Request A: SET account:1 value
Request A: EXEC
```

If commands enter the same connection without a workflow isolation mechanism, B's command can be unintentionally included in the transaction. The fact that Redis executes commands sequentially does not solve command-sequence ownership on the Java side.

With `WATCH` and transactions, keep an exclusive connection or lease throughout the entire workflow: set the watch, read conditions, create the transaction, execute, or discard. Do not return the connection to the pool in the middle.

Also do not change `SELECT` per tenant on a shared connection. The database is connection state; other requests could access the wrong database. Redis Cluster only supports database 0, so a design relying on multiple databases also cannot be migrated as-is to Cluster.

Manual flush mode in Lettuce also needs a dedicated scope. Disabling auto-flush on a connection shared by many tasks can leave other requests' commands sitting in the buffer. With the synchronous API, waiting for a result before flushing can even create a self-deadlock.

If a connection enters an unknown state after a workflow error, do not return it as a clean resource just because the application caught the exception. Use the client's discard, reset, or eviction mechanism according to the contract of your version.

## 5. Dedicating Resources to Long-Lived Work

### 5.1. Blocking and Streams

A read loop:

```redis
XREADGROUP GROUP invoice-v1 invoice-worker-1 BLOCK 2000 COUNT 20 STREAMS orders:stream >
```

can wait for data for up to two seconds. It needs a suitable connection and timeout, along with a way to stop the read loop during shutdown. Do not let `GET` commands serving HTTP queue behind an unrelated blocking read command on the same connection path.

`BLOCK 0` waits indefinitely on the Redis side. When choosing this approach, you must have a mechanism to cancel or close the exclusively owned connection; do not expect a Java flag to wake up a blocked command on its own.

Closing the connection does not replace business processing. With consumer groups, messages delivered but not yet `XACK`ed still need to be recovered via pending entries and claiming when a process dies.

### 5.2. Pub/Sub

Subscriptions have their own lifecycle and traffic pattern. Using a dedicated object or connection for Pub/Sub keeps subscribing, reconnecting, callbacks, and shutdown clear. The ability to mix commands on one connection depends on the protocol and client; do not use it as an excuse to cram every task onto one shared resource.

Message-receiving callbacks should not perform long blocking work on I/O threads. Offload heavy work to a bounded executor with a queue-full policy.

## 6. A Pool Is a Load Limit, Not Just a Socket Buffer

Parameters to determine include:

| Conceptual Parameter | Role |
|---|---|
| Max resources | Limits pool connections and concurrent leases |
| Max idle | Limits connections kept unused after return |
| Min idle | Target number kept ready depending on initialization and maintenance mechanisms |
| Borrow wait time | Limits how long requests wait when the pool is exhausted |
| Resource validation | Detects connections that are no longer valid |
| Idle maintenance | Evicts or tests resources unused for a long time |

Configuration API names and types depend on the library, version, and framework. Do not copy a property name from another pool and assume it has the same meaning.

`minIdle` does not necessarily cause all connections to be created immediately at startup. Pre-creation also depends on configuration and maintenance mechanisms. Similarly, an empty pool does not necessarily mean Redis is out of capacity; the application may be holding leases for too long.

### 6.1. Estimating Connection Count

An estimate using Little's Law is:

```text
average active leases
    ≈ borrows per second × average lease hold time
```

For example, 4,000 borrows/second, each held for 4 ms, gives an average of about 16 concurrent leases. This is a starting point for load testing, not a conclusion that a pool of 16 is always enough. You must account for variance, tail latency, timeouts, and headroom for errors.

If a lease contains multiple commands, hold time must include the whole workflow. If the application borrows a connection and then waits 500 ms on an external API, that time occupies the pool even though Redis only worked for 1 ms.

Limit the borrow scope to the part that actually needs Redis. Do not hold a connection across a database call or CPU processing unless there is a reason to maintain state on that same connection.

### 6.2. An Overly Large Pool Also Has Costs

Increasing pool size can shift queuing from Java to Redis, increasing connections, buffers, network pressure, and reconnect overhead. It does not automatically increase the execution capacity of a shard beyond that shard's limit.

For Lettuce, you do not need one connection per thread by default to achieve throughput. You can start with an appropriate shared connection, measure latency, and only add a pool or connections when an isolation need or identified bottleneck exists.

## 7. Setting Timeouts as a Consistent Budget

A request can experience multiple wait times:

```text
executor wait
    + pool borrow wait
    + DNS/TCP/TLS/auth when creating a connection
    + command send and response wait
    + retry or reconnect
    + result processing
```

If the HTTP deadline is 800 ms but the pool wait alone is 2 seconds, the configuration does not fit the deadline. Set limits for each part and control total actual elapsed time, including retries.

Different timeouts address different points:

- Connection timeout bounds the connection establishment phase per the corresponding API.
- Pool wait timeout bounds waiting for permission to borrow a resource.
- Command or socket read timeout bounds part of the execution path and waiting for a response per client behavior.
- Business timeout bounds the entire application operation.

Do not assume a single timeout covers every stage. For blocking commands, client-side timeouts must account for the BLOCK duration plus appropriate headroom; a shorter setting can cause the read loop to time out continuously even when Redis is working properly.

A timeout does not prove a command was not executed. If `INCR` or a payment step in a workflow loses its response, blind retries can create duplicate side effects. Reconnect and retry must rely on idempotency and the ability to determine outcomes, not solely on exception types.

## 8. Async Still Needs Task Limits

Lettuce provides an asynchronous API that avoids holding an application thread for every I/O wait. However, if futures are created without bounds, the application still consumes memory for commands, payloads, callbacks, and pending results.

Limit the number of in-flight commands, batch sizes, and work queues. When downstream is slow, the system must slow intake, reject in a controlled way, or use a durable path suited to the business logic.

Callbacks can run on I/O completion threads. Do not make synchronous database calls, hold long locks, or call `.join()` on an incomplete dependent chain from those threads.

Conceptual example of offloading heavy work to an application-managed executor:

```java
var result = connection.async()
        .get("product:815")
        .thenApplyAsync(this::decodeAndEnrich, businessExecutor);
```

The executor must have bounds and a task rejection policy. Calling `thenApplyAsync` does not magically give downstream unlimited capacity.

Virtual threads can reduce thread-holding overhead when using blocking APIs in some Java models, but they do not create more sockets, Redis memory, or downstream capacity. Pools and in-flight task counts still need limits.

## 9. Reconnect and Health Checks

A client having a reconnect mechanism does not mean the application does not need failure handling. During network disconnects or Redis failover, you may see:

- The connection has not yet been re-established.
- In-flight commands have an unclear outcome.
- Commands are rejected or queued depending on configuration.
- Part of the Cluster topology changes.
- Subscription or workflow state needs recovery.

Reconnect, disconnect queuing, and retry options differ by client and version. Determine the behavior in use and factor it into deadlines, memory limits, and idempotency policies.

Do not create a new client inside every catch block just to "reconnect." Many requests failing at once can trigger a connection storm, leave old clients unclosed, and worsen the incident. If an application-level client needs replacing, coordinate it and close the old resource after proper handoff.

Checking `isOpen()` or `PING` does not guarantee the very next command will succeed; the connection can fail between the two points. Health checks are useful for observability and readiness, while individual operations must still handle errors.

`testOnBorrow` can detect some broken connections before use, but also adds overhead and does not eliminate mid-operation failures. Choose borrow, idle, or on-use checks based on network characteristics and SLOs; do not send a `PING` before every `GET` by default.

Socket keepalive and idle policies of proxies, load balancers, or firewalls must also be compatible. A connection sitting idle for a long time may already be closed by intermediate infrastructure without the application noticing.

## 10. Resources in Redis Cluster and Multiple Instances

A pool limit may apply per pool or per node, depending on the client. Total system connections should account for:

```text
application instances
    × clients or pools per instance
    × connected endpoints/nodes
    × connections per client model
```

This is an inventory framework, not an exact formula for every client. You must add subscriptions, blocking read loops, Sentinel or topology channels, read replicas, and operational tools.

For example, each pod creating multiple pools to the same Redis just because service classes initialize their own will multiply total sockets by the number of classes, not just the number of pods. Reusing clients or pools per configuration keeps this under control.

During rolling deployments, old and new pods can coexist. Redis connection limits and server resources must suffice for the overlap window, not just for the post-rollout pod count.

Cluster clients must understand topology, redirects, and slot migrations. A standalone client connecting to one node does not automatically acquire full Cluster client behavior just because that endpoint belongs to a Cluster.

## 11. Security and Configuration Are Part of Lifecycle

Host, port, username, password, TLS, and timeout details should come from managed configuration. Do not hardcode credentials in source code or log raw URIs containing secrets.

When using TLS, verify certificates and hostnames according to deployment configuration. Extra connection setup cost is a reason to retain resources properly, not a reason to disable verification.

Credential rotation or endpoint changes may require reconnecting or replacing the client depending on library capabilities. Use a coordinated update process so an instance does not keep using old resources forever and individual requests do not spawn separate resources.

Connection names are helpful for identifying applications and instances during diagnostics. They belong to the physical connection, so set them per connection owner; do not change the name per request on a connection shared by many requests.

## 12. When Spring Owns the Resources

With Spring Data Redis, `RedisConnectionFactory`, clients, and templates are typically managed as beans. Once properly configured, templates can be shared according to the framework contract.

Do not close a Spring-managed connection factory or client at the end of a service method. Doing so can cut off Redis for every other bean. If using callbacks or low-level APIs, follow how the framework allocates and releases connections rather than manually mixing two ownership models.

Distinguish two situations:

| Situation | Who Owns Lifecycle |
|---|---|
| Injecting beans created and managed by the container | Container according to bean configuration |
| Service creates an extra client or pool itself | The creator must register and perform cleanup |
| I/O resources explicitly shared across multiple clients | Shared owner closes them after all clients have stopped |
| Connection borrowed inside a framework callback | Callback/framework mechanism, unless the contract specifies otherwise |

If declaring beans with close methods yourself, configure destroy methods and dependency order appropriately. Avoid having a resource closed by Spring while also closed early by a non-owning service while the application is still serving.

## 13. Shutting Down in the Right Order

Closing resources is the final step of stopping service, not the first step.

An appropriate sequence:

1. Flip readiness and stop accepting new work.
2. Stop read loops or schedules that generate new tasks.
3. Wait for running work to complete within a bounded timeout.
4. Complete eligible acknowledgments or handoffs.
5. Close dedicated connections and return borrowed resources.
6. Close pools, shared connections, and owned clients.
7. Close shared application-created I/O resources last.

If the wait times out, define the recovery path for remaining work. With Streams, do not `XACK` incomplete messages just to make the process exit cleanly; let the pending and idempotency mechanisms recover as designed.

If you create `ClientResources` yourself and pass it to multiple Lettuce clients, manage the shared resource lifecycle explicitly. Closing one client should not destroy resources still used by other clients; only once all clients have stopped should the shared owner release those resources via the corresponding API.

Errors during close should not completely mask earlier initialization or processing errors. When cleaning up multiple resources, use constructs that ensure remaining steps are still attempted and retain the exception details needed for investigation.

## 14. Observing to Detect Resource Mismanagement

Metrics to track:

- Actual connection count on the Redis side per application and system-wide.
- Pool active, idle, waiter count, borrow time, and wait-timeout count.
- Lease hold duration, not just Redis command duration.
- In-flight command count, client queue size, and executor queue size.
- Reconnects, connect failures, command timeouts, and authentication errors.
- Thread counts, event loops, and direct memory usage where relevant.
- Client-side command latency and server-side execution time observed on Redis.

Some diagnostic patterns:

| Symptom | Possibilities to Check |
|---|---|
| Pool active constantly hitting cap while Redis is light | Leases held too long, resource return leaks, or pool too small |
| Connection count rising after every request | Client/pool created in wrong scope or never closed |
| I/O threads growing over time | Creating multiple clients or leaking event loop resources |
| `GET` slows down when blocking reads start | Improper connection sharing |
| Many timeouts after increasing concurrency | Missing in-flight command limit or downstream/Redis overloaded |
| JVM does not exit after work finishes | Client, pool, executor, or shared resource not closed |
| Error spike during rollout | Overlapping connection totals or shutdown closing resources too early |

Redis metrics do not replace client metrics. Slow log does not reflect total wait time in Java pools, executors, network, or callbacks. You must correlate layers to see which resource is holding up requests.

## 15. Scenarios to Verify

You can test lifecycle handling with concrete scenarios:

1. Connection initialization fails: the already-created client is still cleaned up.
2. A command inside a lease throws an error: the resource is returned or evicted properly by the pool.
3. Pool is exhausted: requests time out within budget, never waiting indefinitely.
4. Multiple threads invoke independent commands: an object that does not support concurrent use is never shared.
5. Transactions run alongside regular traffic: connections are isolated, with no unintended command interleaving.
6. Redis disconnects and reconnects: client and thread counts do not grow unboundedly across failures.
7. Blocking read loop is waiting during shutdown: the application stops within the allotted time.
8. Task is committing during shutdown: acknowledgment paths are not closed before valid processing finishes.
9. Rollout with old and new pods running concurrently: total connections remain within planned capacity.
10. Container closes beans: no other component continues using an already-closed resource.

A good lifecycle design documents ownership, sharing scope, borrow scope, and close order. Combined with budgeted timeouts, task limits, and full observability, the Redis client becomes a stable resource of the Java application rather than a source of leaks and hard-to-explain latency.