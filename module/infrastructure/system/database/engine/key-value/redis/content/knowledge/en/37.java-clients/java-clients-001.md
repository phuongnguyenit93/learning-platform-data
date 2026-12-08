# Choosing Lettuce or Jedis Based on Application Model

## 1. Starting from How the Application Waits on I/O

Lettuce and Jedis are both Java libraries used to communicate with Redis. Both can serve common needs such as Strings, Hashes, Sets, Sorted Sets, Streams, TTL, scripting, and connecting to Redis deployment models. The deciding factor usually lies not in which library has a `get()` method, but in how the application manages threads, connections, pending work, and errors.

An initial guideline:

- Applications needing built-in asynchronous or reactive APIs: evaluate Lettuce first.
- Applications written with synchronous flows, wanting sequential calls and pool-based connection management: Jedis is a suitable option to evaluate.
- Applications already using synchronous Lettuce stably: there is no need to switch to Jedis just because the business code is synchronous.
- Applications that already have a framework and managed version set: check the connector, versions, and features the framework actually supports first.

Redis documentation describes Jedis as a synchronous client and Lettuce as having synchronous, asynchronous, and reactive APIs. This is a difference in API model, not a speed ranking for every scenario. Refer to the [Jedis guide](https://redis.io/docs/latest/develop/clients/jedis/) and [Lettuce guide](https://redis.io/docs/latest/develop/clients/lettuce/).

After this lesson, learners can choose a client according to their application's execution style, distinguish a client from a connection, recognize operations that require a dedicated connection, and build measurements to validate the choice.

## 2. Distinguishing Four Objects Commonly Called a "Redis Connection"

| Object | Meaning | Typical Lifecycle |
| --- | --- | --- |
| High-level client | Manages configuration, resources, and how to connect to Redis | Lives with the application or a major component |
| Physical connection | A TCP/TLS channel to a Redis endpoint | Reused; may be disconnected and recreated |
| Pool | Holds a set of connections for tasks to borrow | Lives with the component using the pool |
| Command interface/context | API for sending commands or holding pipeline/transaction state | May be a long-lived facade or a short-scoped context |

A thread-safe client does not mean every object obtained from the client can be shared arbitrarily. A logical connection in Cluster also does not mean only a single socket exists for the entire cluster.

The exact questions to ask are:

1. Which object is called concurrently by multiple threads?
2. Which command makes the caller wait?
3. Which command causes the **connection on the Redis side** to be held?
4. Is there sequential state that must stay on the same connection?
5. When resources are exhausted, where do new requests wait and for how long at most?

Without distinguishing these layers, it is very easy to open an overly large pool for Lettuce or share a raw Jedis connection across all requests.

## 3. Lettuce: Asynchronous I/O, Multiple Programming Facades

Lettuce is built on Netty and provides synchronous, asynchronous, and reactive facades. For regular commands, multiple threads can share a `StatefulRedisConnection` and send multiple in-flight commands over that connection. Results are matched with their corresponding commands; callers using the synchronous facade still wait for the result of the call. See [Lettuce Async API model](https://redis.github.io/lettuce/user-guide/async-api/).

```text
Request thread A ─┐
Request thread B ─┼→ shared connection → Redis
Request C thread ─┘         ↓
                  results return to each call/future
```

This sharing is well suited for short, independent commands that do not hold special connection state. It helps avoid the need for "one socket per thread" in those cases.

However, multiplexing does not create unlimited processing capacity. If futures are sent without bounds, the application can accumulate too many pending commands and queued data. A large response or a slow command can also cause latency for other commands sharing the same processing path.

### 3.1. The Synchronous Facade Is Still Valid

Using Lettuce does not force you to write reactive code. For an MVC application or administrative task, the `sync()` facade can be suitable and easy to read.

```java
String value = connection.sync().get("profile:{42}:display-name");
```

The call waits on the current thread. The library's asynchronous I/O foundation does not turn this line of code into non-blocking for the caller.

### 3.2. When Async or Reactive Is Needed

The asynchronous API returns a result handle so the application can continue processing and compose the next step. The reactive API supports composing with `Mono`/`Flux` streams and the Reactive Streams demand protocol.

This is useful when the HTTP processing flow or application pipeline already operates in a non-blocking model. It reduces the need to hold a separate waiting thread for each I/O operation, but requires the developer to explicitly handle timeouts, errors, cancellation, and concurrency limits.

## 4. Jedis: Synchronous Calls with a Suitable Pooling Mechanism

With Jedis, the typical reading pattern is to invoke a command and receive the result before proceeding. This model fits sequential processing code, synchronous services, workers, and batches with controlled parallelism.

You need to read the documentation matching your exact version. Starting in Jedis 7.2, the new API includes `redis.clients.jedis.RedisClient` with an integrated connection pool. Older examples using `JedisPool`, `JedisPooled`, or instantiating `UnifiedJedis` should not be copied mechanically to newer versions; Jedis 8.0 removed some older APIs. The changes are documented in the [Jedis API guide](https://redis.io/docs/latest/develop/clients/jedis/).

```text
Request A → borrow connection 1 → call Redis → return connection
Request B → borrow connection 2 → call Redis → return connection
Request C → bounded wait if the pool is full
```

Distinguish two cases:

| Jedis Object | Usage |
| --- | --- |
| Pooled client such as `RedisClient` in the new API | Can serve as a shared component to handle calls according to the pool's design |
| A raw `Jedis` connection object | Do not share concurrently across multiple threads; must manage exclusive ownership of the connection |

The raw `Jedis` class uses a single unpooled connection; the source code documentation instructs using a pooled client for concurrent access. See the [Jedis class description](https://github.com/redis/jedis/blob/master/src/main/java/redis/clients/jedis/Jedis.java).

A pool creates an observable resource boundary: active connection count, borrow wait time, idle connection count, and pool exhaustion errors. However, an overly large pool can also push too much work down to Redis, while an overly small pool adds wait time.

## 5. Scenario-Based Selection Table

| Application Model | Priority | Evaluation Direction |
| --- | --- | --- |
| Reactive HTTP running on an event loop | Avoid blocking I/O threads, compose publishers | Lettuce reactive |
| Request-per-thread MVC service | Synchronous code, easy-to-control timeouts and resources | Pooled Jedis or Lettuce sync |
| Application using `CompletionStage` for multiple I/O operations | Composing asynchronous steps | Lettuce async |
| Batch reads/writes | Batch limits, pipelining, response size | Both; measure with the same workload |
| Worker reading `BLPOP` or `XREAD ... BLOCK` | Some connections held for a long time | Both; separate connection/pool for blocking loops |
| Multiple `WATCH`/`MULTI`/`EXEC` transactions | Same connection, not interleaved by other calls | Both; use a dedicated context/connection |
| System already standardized on one client | Switching cost, operations, support | Keep current choice if measured requirements are met |
| Spring Data Redis reactive | Framework connector capabilities | Lettuce as supported by Spring Data |

These are starting points, not rules like "MVC must use Jedis" or "high request volume must use Lettuce." Both can work well in a synchronous application if the resource model is right.

For example, 300 concurrent requests where only a small fraction call Redis have different needs from 300 requests simultaneously waiting on a large Redis response. The HTTP thread count alone is not enough to decide the number of connections or client type.

## 6. String and TTL Operation Examples with Both Clients

The examples below are for Java 17 and standalone Redis. They illustrate the API, not a complete deployment configuration. You must add the right dependency and choose a version compatible with your JDK, framework, and Redis version.

| Client | Dependency |
| --- | --- |
| Lettuce | `io.lettuce:lettuce-core` |
| Jedis | `redis.clients:jedis` |

If your framework manages dependencies via a BOM, use the compatible version from that BOM unless there is a verified reason to upgrade. Do not mix a new API snippet with an old dependency just because the library name is the same.

Both libraries have a class named `RedisClient` in different packages. The examples are two separate programs; do not import both using the same simple name in one Java file.

### 6.1. Synchronous Lettuce

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class LettuceStringDemo {
    public static void main(String[] args) {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("REDIS_URI is required");
        }

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> commands = connection.sync();
            commands.set("demo:client:lettuce", "ready", SetArgs.Builder.ex(30));
            String value = commands.get("demo:client:lettuce");
            System.out.println(value);
        } finally {
            client.shutdown();
        }
    }
}
```

The key lives for 30 seconds unless modified by another command. The connection and client are closed because the demo program exits. In a long-running service, you typically create the client at startup and reuse assigned connections, rather than creating and closing them per request.

### 6.2. Jedis with the Pooled Client in the New API

```java
import redis.clients.jedis.RedisClient;
import redis.clients.jedis.params.SetParams;

public final class JedisStringDemo {
    public static void main(String[] args) {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("REDIS_URI is required");
        }

        try (RedisClient client = RedisClient.create(uri)) {
            client.set("demo:client:jedis", "ready", SetParams.setParams().ex(30));
            String value = client.get("demo:client:jedis");
            System.out.println(value);
        }
    }
}
```

The Jedis example uses the `RedisClient` class available from 7.2 onward. The pool belongs to the client; closing the client when the application shuts down is different from returning a separately borrowed connection to the pool. Creating a client via URL and managing pools is described in the [Jedis connection documentation](https://redis.io/docs/latest/develop/clients/jedis/connect/).

A URI may contain credentials; do not log the raw URI. For TLS, configure endpoints, certificates, and hostname verification according to your environment. Do not disable TLS verification just to make a demo snippet connect.

## 7. Composing Commands with Async or Reactive Must Preserve Ordering

With Lettuce async, if you need to read after writing, chain on the result of the write step:

```java
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.concurrent.CompletionStage;

// connection is an application-scoped connection that remains open.
RedisAsyncCommands<String, String> commands = connection.async();
String key = "demo:async:status";

CompletionStage<String> flow = commands
    .set(key, "ready", SetArgs.Builder.ex(30))
    .thenCompose(reply -> commands.get(key));

flow.whenComplete((value, error) -> {
    if (error != null) {
        System.err.println("Redis operation failed");
    } else {
        System.out.println(value);
    }
});
```

Do not close the connection immediately after creating a future if the work is not yet complete. Do not call `join()` or `get()` on an event loop and then treat the whole flow as non-blocking. Heavy callbacks or blocking I/O must be offloaded to an appropriately bounded executor.

With reactive, a method can return a publisher for the calling layer to compose further:

```java
import reactor.core.publisher.Mono;

Mono<String> readStatus(String key) {
    return connection.reactive()
        .get(key)
        .defaultIfEmpty("missing");
}
```

`missing` is an illustrative value for a cache miss, not a way to turn network errors into a cache miss. Lettuce's regular command publishers only perform I/O when subscribed to; creating a `Mono` and discarding it does not execute the command. Missing value representation also differs: a synchronous String call may return `null`, whereas a reactive `GET` on a missing key completes empty. See [Lettuce Reactive API](https://redis.github.io/lettuce/user-guide/reactive-api/).

Reactive does not automatically bound all load sources. When using `flatMap` or spawning many publishers, you must choose appropriate concurrency and buffer sizes. A million pending publishers do not become free just because there are not a million threads.

## 8. Thread-Safe Does Not Mean All Operations Can Be Mixed

### 8.1. Transactions Are Connection-Level State

`WATCH`, `MULTI`, `EXEC`, and `DISCARD` are tied to connection state. If multiple threads share one connection and one thread enters a transaction, commands from other threads can fall into an unintended scope.

```text
Thread A: MULTI
Thread B: SET unrelated:key value
Thread A: EXEC
```

A thread-safe connection can still send each command in the example above properly, while the business meaning of the command sequence is already broken. For transactions, you need a dedicated connection/context or an appropriate serialization mechanism. Lettuce does not automatically synchronize an entire transaction block against regular commands. See [Transactions/Multi](https://redis.github.io/lettuce/user-guide/transactions-multi/).

With a pooled client, do not assume independent calls borrowed randomly from the pool will automatically use the same socket from `WATCH` to `EXEC`. You must use the transaction API/context provided by your library version and maintain proper connection ownership scope.

### 8.2. Blocking Commands on Redis Need a Separate Path

`BLPOP` or `XREAD BLOCK` holds the connection on the Redis side while waiting. If sent on a Lettuce connection shared with `GET`/`SET` serving HTTP, subsequent commands on that connection may have to wait.

Switching from `sync()` to `async()` does not stop a blocking Redis command from holding the connection. It only changes how the caller waits for the result. Separate connections for blocking consumers and set timeouts matching the wait cycle.

With pooled Jedis, a long-waiting worker occupies a connection in the pool. If many workers exhaust the HTTP pool, HTTP requests have no connections left to borrow. You can separate pools by role or allocate explicit connection budgets.

### 8.3. Pipelines and Connection Configuration Also Have Scope

A pipeline batches commands to reduce round-trip overhead, not to form a business transaction. Jedis has a pipeline context that must be closed and released after synchronizing results; guidance is available at [Jedis pipelines and transactions](https://redis.io/docs/latest/develop/clients/jedis/transpipe/).

With Lettuce, disabling auto-flush to batch commands affects the connection level. Do not arbitrarily toggle that flag on a connection shared by multiple threads. `SELECT`, subscriptions, and other connection states must also be managed according to their scope.

## 9. Pooling and Multiplexing Are Two Ways of Distributing Resources

### 9.1. Pool Size Is Not a Constant Chosen by CPU Count

Suppose a service performs 5,000 Redis operations per second. If each operation exclusively occupies a connection for an average of 4 milliseconds, the average concurrent connection usage is approximately:

```text
5,000 × 0.004 = 20 connections
```

This number is only a reference point for the assumed model. Tail latency, bursts, long transactions, time holding the connection outside commands, and blocking operations can alter demand. Do not take 20 as the final configuration without measuring.

Limits to pay attention to include max connections, idle count, borrow wait time, and pool-exhaustion policy. Infinite borrow waits turn resource exhaustion errors into hung requests. Conversely, opening too many connections can increase pressure on Redis and worsen p99.

### 9.2. One Lettuce Connection Is Not a Work Quota

A shared connection can accept many concurrent commands, but you must limit in-flight commands, buffer bytes, and application requests. When Redis is slow or disconnected, these queues become especially critical.

Lettuce does not need a pool for many regular command cases; pooling is useful when dedicated connections are needed for transactions or blocking operations. The official documentation explains this distinction at [Connection Pooling](https://redis.github.io/lettuce/advanced-usage/connection-pooling/).

Increasing the number of connections can help separate certain types of work, but it does not make a CPU-heavy command on Redis any cheaper. Separating connections for bulk and fast requests also does not create complete CPU/RAM isolation on the same Redis server.

### 9.3. Budget Across All Instances

A pool of at most 50 connections across 100 instances already creates a potential 5,000 connections, not counting workers, Pub/Sub, monitoring connections, and Cluster nodes. You should budget across the entire system, not just look at a single test JVM.

With Redis Cluster, the client may manage multiple connections or pools per node. The number of seed endpoints is not the final total connection count. You need to observe actual connection counts and behavior during topology changes.

## 10. Choosing a Client in Spring Applications

Spring Data Redis provides connection abstractions and templates so applications do not have to call native APIs directly. However, this abstraction does not give every connector the same capabilities or the same operational model.

You need to check:

- The Spring Data version and dependencies managed by the framework.
- Whether imperative or reactive APIs are used.
- How transactions, pipelines, replica reads, Cluster, and Sentinel behave through the connector.
- Which beans have their lifecycle managed by the framework, and which are created by the application itself.

Spring Data Redis clearly distinguishes between a native Lettuce connection, which can be thread-safe, and Spring's `RedisConnection` wrapper, which must not be shared arbitrarily across threads. `RedisTemplate` manages operations/connections according to its design; do not infer thread safety of a wrapper from the native driver. Reactive support and connector differences are listed in the [Spring Data Redis drivers documentation](https://docs.spring.io/spring-data/redis/reference/redis/drivers.html).

Switching drivers may not require changing every template call, but you still need to check serialization, timeouts, transactions, null/empty handling, ordering, metrics, and connection recovery. Having the same method names at the abstraction layer does not guarantee that all operational settings are preserved.

## 11. Timeouts, Reconnects, and Retries Are the Real Selection Criteria

A request can spend time in multiple places:

```text
waiting for client/pool resource
    + connecting or TLS handshake
    + waiting for command/response
    + retries and application coordination
```

You need to budget each part to fit the request deadline. Connection open timeout is different from command timeout and different from pool borrow wait time. A worker using `BLOCK 5000` also needs a compatible I/O timeout; a timeout that is too short can cause the read loop to error continuously.

Jedis provides connection/socket timeout settings and has a production readiness guide at [Jedis production usage](https://redis.io/docs/latest/develop/clients/jedis/produsage/). For each client, read the exact API version configuration rather than copying property names directly from the other library's examples.

Lettuce has configurable reconnect and queue/replay mechanisms. A command may have already been executed by Redis before the response was lost; resending that command can cause side effects a second time. Default reconnect is not an "exactly-once per business command" guarantee. The limitations are presented in [Command execution reliability](https://github.com/redis/lettuce/blob/main/docs/advanced-usage/command-execution-reliability.md).

For example:

- Retrying a `GET` read usually causes no extra side effects, though it may read a newer value.
- Resending `INCR` can increment twice if the first attempt already ran.
- Resending `SET` with a relative TTL can extend the lifetime compared to the first write.
- Retrying an operation with side effects needs to rely on business identifiers and reconciliation mechanisms.

You need to check retries across the client, framework, and application code. Multiple layers retrying together can multiply send attempts and exceed deadlines. A client with convenient reconnect still requires proper idempotency design.

## 12. Serialization and Topology Can Decide Before the I/O Model Does

### 12.1. Treat Codec/Serializer Choice as a Data Contract

Redis stores data as bytes; the fact that both libraries have a String API does not prove they can read all data written by a previous framework. You must align on key encoding, value format, schema, and missing data handling.

When switching clients, inspect actual bytes and sample data: a UTF-8 String key differs from a key passed through a binary serializer. TTLs and key names must also preserve their meaning. Do not let a client change accidentally create a parallel keyspace that the old application cannot read.

### 12.2. Cluster and Sentinel Must Use the Right Client Type

A standalone client does not automatically become a Cluster client just because the URL points to a node in the cluster. You must use the corresponding configuration/topology, handle redirects, and verify the endpoints the application can actually reach.

Both libraries support common topologies, but API details and framework support vary by version. Before choosing, identify TLS, ACL, topology refresh, replica reads, DNS, and failover requirements of the deployment.

A multi-key script or transaction is still subject to Redis Cluster slot constraints. Switching from Lettuce to Jedis or vice versa does not remove that constraint. Replica reads also do not automatically have the same freshness as the primary; this is an application data-consistency decision.

## 13. Virtual Threads Do Not Remove Connection Limits

With Java virtual threads, synchronous code can suit large numbers of tasks waiting on I/O without needing a platform thread per task. This makes Jedis's synchronous model or Lettuce sync worth evaluating in many applications.

However, virtual threads do not create free sockets, do not increase Redis capacity, and do not replace quotas. When a pool runs out of connections, many virtual threads can still wait; when too many async commands are sent, many futures can still wait. Both cases require deadlines and limits on in-flight work.

Do not conclude from the thread model alone that one client is definitely faster. You must measure on the actual JDK, library version, TLS setup, workload, and resource-limiting mechanisms to be deployed.

## 14. Validating with the Application's Workload

A benchmark consisting only of `PING` or `GET` on a tiny key does not represent every application. A useful comparison should keep the following consistent:

| Component | What to Fix or Report |
| --- | --- |
| Data | Size, encoding, key distribution, cache miss rate |
| Commands | Ratio of GET/SET/Hash/Sorted Set/Streams and response sizes |
| Deployment | Standalone/Cluster, RTT, TLS, server resources |
| Application | JDK, warm-up, serializer, GC, deadlines |
| Load | Arrival rate and concurrency, bursts, batch size |
| Client | Version, pool/connections, in-flight limits, retries, caching |
| Failures | Disconnects, failover, slow Redis, full pool or queue |

Measure the time from when the application first needs Redis until it has a usable result, including borrow waiting and queueing. Track p50, p95, p99, completion throughput, CPU, heap, GC, connection count, and errors/timeouts. A configuration achieving high throughput by accumulating huge queues may fail to meet SLOs.

If the load generator always waits for a response before sending the next request, the arrival rate drops automatically when the system slows down. Understand that limitation when evaluating overload, or use a controlled arrival-rate model to observe true queue lengths and rejection rates.

Specific scenarios to include in tests:

1. Regular short commands with reused connections.
2. Large responses running alongside small requests.
3. A blocking consumer operating alongside HTTP.
4. Multiple concurrent transactions.
5. Redis becoming unresponsive briefly and then recovering.
6. Shutdown while futures, publishers, or transactions are still running.

The goal is to verify that resource and error management are appropriate, not just to pick the column with the highest ops/sec number.

## 15. Three Sample Decisions with Rationale

### 15.1. MVC API Reading Cache and Returning Data

The application handles synchronous requests, runs few commands, and the team already operates Jedis well. You can use pooled `RedisClient`, bound pool wait and command timeouts, and measure p99. If the application is already using Lettuce sync stably, that model is also reasonable; having a reactive API available does not force converting the processing flow to reactive.

### 15.2. Reactive API Combining Multiple I/O Sources

The application returns `Mono`/`Flux` and runs handlers on an event loop. Lettuce reactive lets you compose Redis inside the processing pipeline. Avoid calling synchronous Jedis directly inside handlers. If you must wrap a blocking library, use a bounded scheduler and account for the bridge layer's resources; a wrapper does not turn a blocking socket into native non-blocking I/O.

### 15.3. Streams Worker with Long-Waiting Read Commands

The worker runs `XREADGROUP ... BLOCK` loops. Both clients can handle this, but you must separate blocking read resources from HTTP/result-writing commands. Bound the number of workers and in-flight messages, set appropriate timeouts, and test recovery. Do not pick a client just because you see an async method and then share one connection across every role.

## 16. Lifecycle and Decisions to Document

A clear lifecycle:

```text
Startup   → create client and shared resources
          → open connections/pools by role
Serving   → reuse, limit load, observe errors
Shutdown  → stop accepting new work
          → complete/cancel in-flight work in a controlled way
          → close connections/contexts
          → close the client and owned resources
```

If Netty resources or executors are shared across multiple clients, only the owning component should close the shared resources. Do not let a single request or a secondary bean close a client that other components still use.

You can document the selection decision concisely using this template:

```text
Execution model: sync / async / reactive
JDK, framework, and client version: ...
Redis topology: ...
Blocking/transaction operations needing dedicated resources: ...
Connection or in-flight limits: ...
Timeout budget and retry policy: ...
Codec/serializer: ...
Measurement results and verified failure scenarios: ...
Rationale and conditions for re-evaluation: ...
```

## 17. Self-Check Questions

1. Why can a synchronous application still use Lettuce appropriately?
2. How does Jedis's pooled `RedisClient` differ from a raw `Jedis` object when multiple threads are present?
3. Does a thread-safe `StatefulRedisConnection` guarantee two threads can freely mix `MULTI` and regular commands?
4. Does calling `BLPOP` via the async API prevent the Redis connection from being held while waiting?
5. Why might a `Mono` that is created and discarded never execute a Redis command?
6. If you switch clients while keeping the `get()` method name, what data contracts still need to be checked?
7. Why does retrying `INCR` after a timeout require more caution than retrying a read?
8. Why do virtual threads or a multiplexed connection still need concurrency limits?

A good choice is one that matches how the application executes, keeps resources bounded, and handles errors meaningfully. Lettuce offers multiple API models; Jedis offers synchronous calls with a pooling mechanism in its modern client. Both require proper connection scoping, compatible version configuration, and evidence from real workloads.