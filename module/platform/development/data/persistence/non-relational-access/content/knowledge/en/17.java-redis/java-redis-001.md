# Choosing Lettuce or Jedis Client and Lifecycle Integration in Spring

## 1. Context: Why Is Choosing a Redis Client Not Just Choosing a Library Name?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications explore NoSQL access patterns: MongoDB for document, Redis for key-value, Cassandra for wide-column, and Neo4j for graph. In the **Java and Redis** chapter, the first step is knowing how to **choose Lettuce or Jedis and organize the connection lifecycle properly in Spring**.

Suppose an order system has MongoDB as its authoritative data source, while Redis holds fast-read copies:

- An API fetches product information from Redis first, and on cache miss loads it from MongoDB.
- An API counts visits over a time window.
- A background task writes to the cache upon a <code>ProductUpdated</code> event.
- A Spring Boot system handles multiple concurrent HTTP requests across multiple instances.

In a small application, both Lettuce and Jedis can handle a simple command like <code>GET</code> or <code>SET</code>. However, the client choice directly affects **thread safety, connection reuse, blocking, pipelining, pool sizing, failover, shutdown, and observability**. Bugs such as closing the client after every request, sharing a raw Jedis connection across multiple threads, or blocking the event loop may only surface under increased load.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish the responsibilities of the **Redis server**, **client library**, **Spring Data Redis**, and **Spring Boot auto-configuration**.
2. Compare Lettuce and Jedis across sync/async/reactive APIs, threading, connection pooling, standalone, Sentinel, and Cluster.
3. Create a client directly in Java, execute <code>SET</code>/<code>GET</code>, and release resources in the right order.
4. Understand why a regular Lettuce <code>StatefulRedisConnection</code> can be shared across multiple threads while a <code>Jedis</code> instance borrowed from a pool must not be used concurrently by multiple threads.
5. Use <code>StringRedisTemplate</code>, <code>RedisTemplate</code>, and <code>RedisConnectionFactory</code> as Spring-managed beans.
6. Configure Redis URI, TLS, ACL, serializers, timeouts, pooling, and cache TTL suited to the use case.
7. Distinguish timeouts, failover, retries, and **indeterminate** write outcomes to prevent duplicate business effects.
8. Write integration tests with a real Redis and Testcontainers, checking for resource leaks, concurrency, and cache semantics.
9. Choose an appropriate consistency contract between Redis and MongoDB/Cassandra/Neo4j without assuming cross-store transactions.

## 2. Architecture: Which Layers Are Responsible for What?

~~~mermaid
flowchart TD
    A["HTTP / Scheduled job / Event consumer"] --> B["Service"]
    B --> C["Repository or cache adapter"]
    C --> T["StringRedisTemplate / RedisTemplate"]
    T --> F["RedisConnectionFactory"]
    F --> L["Lettuce or Jedis"]
    L --> P["Connection / pool / topology"]
    P --> R[("Redis standalone / Sentinel / Cluster")]
~~~

There are two primary usage paths:

**Direct path:** The application creates a Lettuce <code>RedisClient</code> or a Jedis <code>JedisPool</code>/<code>JedisPooled</code> and orchestrates the lifecycle itself. This makes sense when a client-specific API, custom pipeline/stream handling, or avoiding Spring Data Redis is needed.

**Spring Data Redis path:** The application writes code against <code>RedisTemplate</code>, <code>StringRedisTemplate</code>, Spring Cache, or repository abstractions; Spring holds a <code>RedisConnectionFactory</code> backed by Lettuce or Jedis. Most business code does not need to know which client driver sits beneath the template.

| Layer | Key Decisions | Not Automatically Guaranteed |
|---|---|---|
| Redis server | Key-value data, TTL, persistence, replication, cluster | ACID transactions with MongoDB |
| Lettuce/Jedis | Connections, protocol, sync/async APIs, pooling | Data cannot be lost after every failure |
| Spring Data Redis | Templates, serialization, Redis transaction support, cache integration | A single Redis connection for every business transaction |
| Spring Boot | Bean configuration and lifecycle based on dependencies/settings | Self-tuning pool/timeouts for every workload |
| Application | Data ownership, key schema, TTL, idempotency, retries | Correctness just because <code>SET</code> succeeded |

Always distinguish between a **thread-safe client**, a **thread-safe connection**, and a **thread-safe business operation**. A connection can be used concurrently to send commands, yet a “GET → Java check → SET” sequence is still prone to races without an appropriate Redis primitive.

## 3. Lettuce and Jedis: A Conditional Comparison

| Criterion | Lettuce | Jedis |
|---|---|---|
| Primary API style | Sync, async, and Reactive Streams | Sync/blocking is common; expanded APIs/capabilities vary by version |
| I/O foundation | Netty-based architecture and asynchronous I/O | Straightforward synchronous client; pooling for concurrent calls |
| Connections for regular commands | <code>StatefulRedisConnection</code> is designed to be shareable across threads under proper usage | Do not share a raw <code>Jedis</code> connection object concurrently across threads |
| Resource reuse | <code>RedisClient</code>, connections, and <code>ClientResources</code> (if configured) | <code>JedisPool</code> or <code>JedisPooled</code> owns pool management |
| Is a pool required? | Not required for all regular commands; use a pool when dedicated connections are needed | Pooling is the standard choice when multiple threads need to borrow Jedis connections |
| Special commands | Requires dedicated connections or separate management for transaction state, Pub/Sub, or blocking commands depending on use case | Borrowing a dedicated connection suits transactions/Pub/Sub/blocking |
| Spring Data Redis | <code>LettuceConnectionFactory</code> | <code>JedisConnectionFactory</code> |
| Spring Boot auto-configuration | Usually the default choice when using the appropriate starter | Typically requires adding the Jedis dependency and explicitly selecting the client-type |
| Standalone, Sentinel, Cluster | Has dedicated APIs/configuration | Has dedicated APIs/configuration |
| Final decision | When async/reactive, shared regular connections, or Netty integration is needed | When the app is sync and the team prefers Jedis APIs/pooling or already has an established setup |

The table above reflects typical integration patterns and **does not claim that features across all versions are always identical**. When choosing a library, verify driver version, Redis server compatibility, TLS/auth, Sentinel/Cluster support, metrics, timeouts, and the exact commands required.

### 3.1. Do Not Choose Based on Claims That “Lettuce Is Always Faster Than Jedis”

Performance varies by value size, round trips, network, serialization, concurrency, pipelining, Redis server CPU, pool sizing, and workload. A single-threaded benchmark with small keys does not prove the p99 of a multi-instance HTTP service.

Start from the **application execution model**:

- Synchronous Spring MVC/Servlet: either client can fit.
- Reactor/WebFlux/end-to-end reactive: Lettuce's reactive API typically integrates more smoothly; never call blocking sync Redis on the event loop.
- Job workers needing many independent connections: evaluate pooling, connection ownership, and command-type capabilities.
- Already using Spring Data Redis: prefer declaring the backend in configuration and writing domain adapters against <code>RedisOperations</code>/<code>StringRedisTemplate</code> unless there is a technical reason to use the direct driver.

### 3.2. Commonly Misunderstood Thread-Safety Scope

**Lettuce:** A regular <code>StatefulRedisConnection</code> is designed to be used by multiple threads for standard commands; however, <code>MULTI/EXEC</code> transactions, <code>WATCH</code>, connection-scoped operations, blocking commands, or Pub/Sub require separate connection-ownership analysis. Do not let two threads interleave transaction state on a shared connection.

**Jedis:** A <code>Jedis</code> connection object borrowed from a pool must be held exclusively for the duration of a single thread/operation and then returned to the pool. The pool itself can be shared by multiple threads. In newer Jedis versions, the <code>JedisPooled</code> abstraction provides a pool-backed API; do not equate it with letting multiple threads call on **the same raw Jedis connection**.

**Spring Data Redis:** <code>RedisTemplate</code> can be shared once configured, but a <code>RedisConnection</code> obtained from the factory should not be stored in a singleton and passed concurrently across multiple threads. The template manages borrowing, binding, and releasing connections per operation or transaction.

## 4. Preparing Java Dependencies

### 4.1. Using Lettuce Directly

Illustrative Maven dependency:

~~~xml
<dependency>
  <groupId>io.lettuce</groupId>
  <artifactId>lettuce-core</artifactId>
  <version>6.5.0.RELEASE</version>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation("io.lettuce:lettuce-core:6.5.0.RELEASE")
}
~~~

The version is only an **example from the Lettuce 6.x line**, not a claim that it is the latest release. Choose a version compatible with Java, Netty, and your Redis server; follow dependency management/BOM if using Spring Boot.

### 4.2. Using Jedis Directly

~~~xml
<dependency>
  <groupId>redis.clients</groupId>
  <artifactId>jedis</artifactId>
  <version>5.2.0</version>
</dependency>
~~~

~~~groovy
dependencies {
    implementation("redis.clients:jedis:5.2.0")
}
~~~

This is also only an example version; there are API differences between older Jedis, JedisPooled, and UnifiedJedis across release lines. Do not copy APIs from an older version into a newer one without checking the dependency and Javadoc of the version in use.

### 4.3. Using Spring Data Redis in Spring Boot

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
~~~

The starter typically pulls in Lettuce and Spring Data Redis with managed versions. If you want Jedis, add the Jedis dependency and select the corresponding backend; do not include both drivers in a service if one is unused.

### 4.4. Keep Each Piece of Code on One Integration Path

If the code uses <code>RedisClient</code> and <code>RedisCommands</code>, that is direct Lettuce. If it uses <code>JedisPool</code>, that is direct Jedis. If it uses <code>StringRedisTemplate</code>, Spring Data determines the backend via the factory. Do not mix operation types from both clients into one repository and assume they can be cast back and forth.

## 5. URI, TLS, Redis ACL, and Access Configuration

Illustrative endpoint formats:

~~~text
redis://localhost:6379
redis://app_user:REDACTED@redis.internal:6379/0
rediss://app_user:REDACTED@redis.internal:6380/0
~~~

<code>redis://</code> typically denotes a plain TCP connection without TLS; <code>rediss://</code> indicates a TLS connection in clients supporting this syntax. Verify ciphers, CA trust, hostname verification, and network policies. Never disable certificate verification to work around production errors.

Redis versions supporting ACLs have username/password credentials. To manage secrets safely:

- Use a secret manager or controlled environment variables.
- Never print full URIs containing passwords in logs.
- If a secret contains special characters in a URI, encode it properly according to URI rules.
- Grant appropriate command permissions and key patterns per service.
- Separate dev/staging/prod environments so test containers cannot accidentally hit production Redis.
- Choose a database index compatible with the deployment; Redis Cluster has limitations and logical database organization different from standalone, so do not assume <code>/1</code> works in every cluster.

Do not assume successful Redis authentication means every command or key is allowed. <code>AUTH</code>/<code>HELLO</code> and permissions to run <code>SET</code>, <code>SCAN</code>, or <code>FLUSHDB</code> are separate concerns. Normal application accounts should not have permissions to run commands that wipe the entire database.

## 6. Direct Lettuce: Client, Connection, and Commands

Lettuce has three important layers:

~~~text
RedisClient
  -> StatefulRedisConnection<K,V>
       -> RedisCommands<K,V>     sync()
       -> RedisAsyncCommands<K,V> async()
       -> RedisReactiveCommands<K,V> reactive()
~~~

Example of a synchronous Java program:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class LettuceHello {
    public static void main(String[] args) {
        RedisClient client =
                RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {

            RedisCommands<String, String> redis =
                    connection.sync();

            redis.set("demo:welcome", "hello");
            String value = redis.get("demo:welcome");

            System.out.println(value);
        } finally {
            client.shutdown();
        }
    }
}
~~~

Here <code>RedisClient</code> manages configuration and resources, <code>StatefulRedisConnection</code> is the open connection to Redis, and <code>sync()</code> provides the synchronous command facade. Calling <code>connection.close()</code> (via try-with-resources) before <code>client.shutdown()</code> prevents resource leaks.

### 6.1. Why Not Create a RedisClient per HTTP Request?

Each new RedisClient can allocate new Netty resources, timers, connections, handshakes, and reconnect mechanisms. Under thousands of requests, this causes overload, higher latency, and unsafe shutdown behavior. Typically, create one client per application lifecycle and manage the required connections according to the use case.

### 6.2. A StatefulRedisConnection Can Usually Be Shared

For standard GET/SET commands, a Lettuce connection is designed to be used concurrently by multiple threads; synchronous calls await their own individual results. However:

- Do not use a shared connection for operations with **per-connection state** such as <code>MULTI</code>/<code>EXEC</code>/<code>WATCH</code> when multiple threads may interleave.
- Do not let blocking commands hold a shared connection and stall other operations.
- Do not share Pub/Sub/transaction/long-running stream listener connections under the assumption that every API behaves like GET.
- Do not turn connection thread-safety into an atomicity guarantee for a Java-side GET-then-SET sequence.

### 6.3. Sync, Async, and Reactive

Synchronous:

~~~java
String value = connection.sync().get("cache:product:P-101");
~~~

Asynchronous:

~~~java
import io.lettuce.core.RedisFuture;
import java.util.concurrent.TimeUnit;

RedisFuture<String> result =
        connection.async().get("cache:product:P-101");

// Illustrates bounded waiting. In real async code,
// compose callbacks/futures rather than blocking on the event loop.
String value = result.get(2, TimeUnit.SECONDS);
~~~

Reactive:

~~~java
import reactor.core.publisher.Mono;

Mono<String> value =
        connection.reactive().get("cache:product:P-101");
~~~

The reactive snippet assumes the appropriate Reactor dependency and that the connection stays alive until the subscription completes. A reactive API does not automatically handle external backpressure or make a business flow correct if upstream/downstream components are blocking.

**Important warning:** Calling <code>future.get()</code> or <code>sync().get()</code> blocks the current thread. Do not call it on the Netty event-loop thread or a Reactor event-loop thread and expect the service to remain non-blocking.

## 7. Direct Jedis: Borrowing Connections from a Pool

In traditional Jedis, a <code>Jedis</code> connection object should not be shared concurrently across threads. Use <code>JedisPool</code> for multiple workers:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public class JedisHello {
    public static void main(String[] args) {
        try (JedisPool pool = new JedisPool(
                "localhost", 6379)) {

            try (Jedis jedis = pool.getResource()) {
                jedis.set("demo:welcome", "hello");
                String value = jedis.get("demo:welcome");
                System.out.println(value);
            } // Return resource to the pool.
        } // Close the pool when the program exits.
    }
}
~~~

In a web service, <code>JedisPool</code> lives for the entire application lifetime, while each operation uses <code>try-with-resources</code> to borrow and return a connection. A single request must never call <code>pool.close()</code> while other requests still need the pool.

### 7.1. JedisPooled

Newer Jedis releases provide abstractions such as <code>JedisPooled</code> to operate through a pool:

~~~java
import redis.clients.jedis.JedisPooled;

public class JedisPooledHello {
    public static void main(String[] args) {
        try (JedisPooled redis =
                     new JedisPooled("localhost", 6379)) {
            redis.set("demo:welcome", "hello");
            System.out.println(redis.get("demo:welcome"));
        }
    }
}
~~~

Verify constructors, URI/auth/TLS, timeouts, and closing behavior for your **specific Jedis version**. Do not confuse a shareable <code>JedisPooled</code> with a shareable raw <code>Jedis</code> connection: the pool abstraction itself is responsible for allocating a separate connection per operation.

### 7.2. Pitfall: Holding a Jedis Resource in a Singleton

~~~java
// ANTI-PATTERN: multiple requests share a raw Jedis instance.
class UnsafeCache {
    private final Jedis jedis;

    UnsafeCache(JedisPool pool) {
        this.jedis = pool.getResource();
    }

    String get(String key) {
        return jedis.get(key);
    }
}
~~~

This class holds onto a Jedis resource indefinitely, never returns it to the pool, and risks concurrent access from multiple threads. Instead, inject the pool and borrow the resource inside each method:

~~~java
class JedisCache {
    private final JedisPool pool;

    JedisCache(JedisPool pool) {
        this.pool = pool;
    }

    String get(String key) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.get(key);
        }
    }
}
~~~

When the pool saturates, threads may wait to check out a connection or fail according to the timeout/pool policy. A larger pool is not automatically better: the Redis server has connection limits, CPU limits, and a finite concurrency budget.

## 8. Resource Ownership and Shutdown Order

Before creating beans, answer **who creates the resource, who closes it, and when**.

| Integration Style | Long-Lived Owned Resource | What Happens per Request? | On Shutdown |
|---|---|---|---|
| Direct Lettuce, shared regular connection | One RedisClient and lifecycle-managed connection | Call the appropriate sync/async/reactive facade | Close connection, then shut down client |
| Lettuce with dedicated connection pool | RedisClient + pool/connection provider | Borrow and return dedicated connection | Stop accepting traffic, close connections/pool, shut down client |
| Direct JedisPool | One JedisPool | Borrow Jedis in try-with-resources and return it | Close pool after all workers have stopped |
| JedisPooled | One JedisPooled bean | Call API via the pool-backed abstraction | Close abstraction/pool at application shutdown |
| Spring Data Redis | RedisConnectionFactory + templates and driver backend | Inject StringRedisTemplate/RedisTemplate; template manages connections | Spring closes container-owned beans |

One rule: **resources with different ownership must not close one another**. A repository does not close <code>RedisConnectionFactory</code>; a single request does not shut down a singleton RedisClient; a Jedis worker does not keep a raw Jedis resource after the method returns.

### 8.1. Startup Lifecycle

~~~mermaid
sequenceDiagram
    participant Spring as Spring application
    participant Client as Client / factory
    participant Pool as Connection or pool
    participant Redis as Redis server

    Spring->>Client: Initialize bean
    Client->>Pool: Create or prepare resources
    Spring->>Client: Inject into adapter
    Spring->>Client: Execute command / health check
    Client->>Redis: PING or GET
    Redis-->>Client: Result or error
    Spring->>Spring: Accept traffic once readiness is met
~~~

Simply **creating a bean** does not prove Redis is reachable over the network. A PING command or actual read/write tests connectivity and the corresponding ACLs. Even a successful PING does not prove key write permissions, TTL handling, or expected failover behavior.

### 8.2. Shutdown Lifecycle

~~~text
1. Mark the service as no longer accepting new traffic
2. Wait for in-flight requests/consumers to drain within a deadline
3. Close special connections/workers such as Pub/Sub, stream readers
4. Return borrowed Jedis connections to the pool
5. Close the pool / Lettuce connections according to ownership
6. Shut down RedisClient and any custom owned ClientResources
7. Terminate the process
~~~

If you manually create Lettuce <code>ClientResources</code> and pass it to multiple RedisClients, clearly track ownership so you do not shut down the shared resource while another client is still using it. Spring-managed resources are typically closed via bean destruction callbacks, without requiring manual calls from repositories.

## 9. Integrating Direct Lettuce via Spring Beans

This example is for applications wanting to use the Lettuce API **directly**, instead of only via RedisTemplate. With Spring Boot 3.x, you can declare configuration properties for the URI (e.g. <code>app.redis.uri</code> supplied from secure configuration):

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.redis")
public record RedisAccessProperties(String uri) {}
~~~

In production code, add validation and an appropriate secrets management mechanism. Bean setup:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(RedisAccessProperties.class)
public class NativeLettuceConfig {

    @Bean(destroyMethod = "shutdown")
    RedisClient nativeRedisClient(RedisAccessProperties props) {
        return RedisClient.create(props.uri());
    }

    @Bean(destroyMethod = "close")
    StatefulRedisConnection<String, String> nativeRedisConnection(
            RedisClient nativeRedisClient) {
        return nativeRedisClient.connect();
    }
}
~~~

This creates one <code>RedisClient</code> and one connection managed by the Spring lifecycle; when the context closes, Spring invokes destruction callbacks in standard bean dependency order. Never call <code>nativeRedisClient.shutdown()</code> inside individual requests.

If Spring Boot also creates a <code>LettuceConnectionFactory</code> for RedisTemplate at the same time, **two sets of client/connection resources** may exist. Consider reusing Spring Data or intentionally separating direct access to avoid wasting connections unknowingly.

### 9.1. Adapter Using the Connection Bean

~~~java
import io.lettuce.core.api.StatefulRedisConnection;
import org.springframework.stereotype.Repository;

@Repository
public final class LettuceCounterAdapter {
    private final StatefulRedisConnection<String, String> connection;

    public LettuceCounterAdapter(
            StatefulRedisConnection<String, String> connection) {
        this.connection = connection;
    }

    public long increment(String key) {
        return connection.sync().incr(key);
    }
}
~~~

This command is atomic on **a single Redis key** under Redis semantics, yet it is not idempotent under retries after a timeout. Since the application may receive an error after the server has already incremented, an event could be counted twice if the caller retries without an operation ID/deduplication.

Do not use a shared connection for <code>MULTI/EXEC</code> transaction state across threads; allocate a separately owned connection when connection-scoped sequences are needed.

### 9.2. Manual JedisPool Bean Configuration

If choosing **direct Jedis**, Spring can own the pool:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import redis.clients.jedis.JedisPool;

@Configuration
public class NativeJedisConfig {

    @Bean(destroyMethod = "close")
    JedisPool nativeJedisPool() {
        return new JedisPool("localhost", 6379);
    }
}
~~~

The host/port here are **for a local demo**; production must read from configuration/secrets, with appropriate TLS/ACL/timeouts/pool tuning and topology. The repository injects the pool, borrows Jedis per method, and returns it via try-with-resources.

Do not create both native Lettuce and native Jedis beans just as a “backup” without a real use case; that creates redundant connection pools and divergent security configurations.

## 10. Spring Data Redis: Prefer the Abstraction When Business Logic Needs No Driver-Specific API

In a Spring Boot application using <code>spring-boot-starter-data-redis</code>, Spring typically configures a <code>RedisConnectionFactory</code> and templates when matching dependencies are present.

Key interfaces and classes:

| Spring Data Redis | Role |
|---|---|
| <code>RedisConnectionFactory</code> | Supplies connections for the driver backend |
| <code>LettuceConnectionFactory</code> | Lettuce backend |
| <code>JedisConnectionFactory</code> | Jedis backend |
| <code>StringRedisTemplate</code> | RedisTemplate specialized for String keys/values |
| <code>RedisTemplate&lt;K,V&gt;</code> | Redis operations with application-chosen serializers |
| <code>ValueOperations</code> | GET/SET, increment, compare-and-set via the appropriate API |
| <code>HashOperations</code> | Access to Redis hashes |
| <code>ListOperations</code> | List push/pop |
| <code>SetOperations</code> | Redis set membership |
| <code>ZSetOperations</code> | Redis sorted sets |
| <code>RedisCacheManager</code> | Spring Cache abstraction with Redis backend |

### 10.1. StringRedisTemplate: An Easy-to-Control Choice

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Repository;

import java.time.Duration;

@Repository
public final class ProductCacheAdapter {
    private final StringRedisTemplate redis;

    public ProductCacheAdapter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void put(String id, String json) {
        redis.opsForValue().set(
                "catalog:v1:product:" + id,
                json,
                Duration.ofMinutes(5));
    }

    public String findJson(String id) {
        return redis.opsForValue().get(
                "catalog:v1:product:" + id);
    }

    public void evict(String id) {
        redis.delete("catalog:v1:product:" + id);
    }
}
~~~

This example stores a **JSON string already serialized in another layer**. StringRedisTemplate uses string serializers, making keys/values much easier to inspect via Redis CLI than the Java native serialization default of some RedisTemplate configurations.

On a cache miss, <code>get()</code> returns null. However, timeouts, authentication errors, or network failures should not be blindly caught and turned into null if the business needs to distinguish a **normal cache miss** from **Redis unavailable**.

### 10.2. Spring Data Templates Can Be Shared Across Threads

<code>StringRedisTemplate</code> and <code>RedisTemplate</code> can be shared once configured; they coordinate connections through the factory. However, **never store a low-level <code>RedisConnection</code> in a singleton** and share it across multiple threads.

Specifically, <code>LettuceConnectionFactory</code> has a policy for sharing native Lettuce connections for regular non-blocking operations depending on configuration; for blocking/transaction commands or pooling, Spring Data takes different code paths. Do not infer from Lettuce's shareable native connection that every Spring RedisConnection is safe for concurrent use.

### 10.3. RedisTemplate and Serializers

If using <code>RedisTemplate&lt;String, Object&gt;</code>, you must select serializers for **key, value, hash key, and hash value**. Java native serialization can have compatibility issues, is hard to inspect in redis-cli, carries risks during schema changes, and must not be used for untrusted data without proper security policies.

A simple pattern is to use <code>StringRedisTemplate</code> and an **explicitly configured** <code>ObjectMapper</code> in the adapter:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.data.redis.core.StringRedisTemplate;
import java.time.Duration;

record ProductView(String id, String name, long priceCents) {}

final class JsonProductCache {
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;

    JsonProductCache(StringRedisTemplate redis, ObjectMapper mapper) {
        this.redis = redis;
        this.mapper = mapper;
    }

    void put(ProductView value) throws Exception {
        String json = mapper.writeValueAsString(value);
        redis.opsForValue().set(
                "catalog:v1:product:" + value.id(),
                json,
                Duration.ofMinutes(5));
    }

    ProductView find(String id) throws Exception {
        String json = redis.opsForValue().get(
                "catalog:v1:product:" + id);
        if (json == null) {
            return null;
        }
        return mapper.readValue(json, ProductView.class);
    }
}
~~~

In production, separate Redis exceptions from JSON parsing errors and handle each appropriately. Put schema versions in the key or payload; never let clients supply class names for Jackson to deserialize into arbitrary types. Avoid enabling unrestricted polymorphic default typing on data from untrusted sources.

## 11. Selecting Lettuce or Jedis in Spring Boot

Example Spring Boot 3.x configuration using Lettuce:

~~~yaml
spring:
  data:
    redis:
      client-type: lettuce
      host: localhost
      port: 6379
      connect-timeout: 2s
      timeout: 2s
~~~

Example switching the backend to Jedis once the corresponding dependency is added:

~~~yaml
spring:
  data:
    redis:
      client-type: jedis
      host: localhost
      port: 6379
      connect-timeout: 2s
      timeout: 2s
~~~

These keys are examples for Spring Boot 3.x; when using another Boot major version, verify property names, precedence between URI and host/port, and Sentinel/Cluster and TLS configurations. **Switching client-type does not change Redis server semantics**, though it can change pooling, timeouts, metrics, and connection behavior.

### 11.1. Why You Usually Do Not Need to Declare LettuceConnectionFactory Manually

If Spring Boot already auto-configures the right factory, declaring an unintended extra factory can cause auto-configuration to back off, create two factories, break template injection, or drop settings from application configuration. Before manually creating a factory, check whether the use case truly requires customizers, pooling, or special SSL settings.

When declaring Spring beans manually:

- Spring manages the lifecycle and init/destroy callbacks.
- Only one factory should be selected for templates unless multiple Redis connections with explicit qualifiers are required.
- Tests must use the test environment's factory, never accidentally connecting to prod.
- Never invoke <code>destroy()</code> or <code>shutdown()</code> on the factory inside a business method.

### 11.2. When an Application Needs Multiple Redis Endpoints

For example, one Redis for caching and another Redis for business counters. You can configure **two connection factories and two templates with distinct names/qualifiers**, along with separate key namespaces, serializers, TTLs, and health checks. Do not let <code>@Primary</code> accidentally route a repository to the wrong endpoint.

If there is only one Redis deployment, avoid unnecessary complexity with multiple factories. Multiple endpoints do not automatically create shared transactions or guarantee cross-Redis consistency.

## 12. Connection Pooling and Workload-Appropriate Configuration

### 12.1. Why Does Jedis Typically Need a Pool?

A raw Jedis connection must not be used concurrently by multiple threads. When a service has multiple HTTP workers, a pool lets each operation borrow its own connection and return it afterward. The pool manages the concurrent connection limit and wait time.

Pool parameters:

| Parameter | Meaning | Risk If Misconfigured |
|---|---|---|
| maxTotal / max-active | Maximum connections allocated simultaneously | Too low causes waiting; too high overloads Redis |
| maxIdle | Number of idle connections retained | Too large wastes resources |
| minIdle | Minimum idle connections maintained per policy | Too high holds unused connections open |
| maxWait / max-wait | Time spent waiting to acquire a connection | Too long inflates request p99; too short fails on bursts |
| Test on borrow / validation | Checks connection health before use where applicable | Heavy validation increases latency |
| Close resource | Returns the Jedis connection to the pool | Leaks lead to pool exhaustion |

A pool is a resource management mechanism, not a substitute for Redis retries, server capacity, or data guarantees.

### 12.2. Does Lettuce Need a Pool?

Not always. For standard GET/SET commands, a single Lettuce StatefulRedisConnection can handle commands from multiple threads over non-blocking I/O underneath. However, pooling may be justified if:

- Using transactions/WATCH with per-connection state.
- Having blocking commands or dedicated subscriber/stream consumer threads.
- Needing concurrency limits or connections with different configs/ACLs.
- Spring Data Redis requires pooling for a specific need.

Do not enable Lettuce pooling simply because “Jedis has a pool” and assume performance will inevitably improve. Pooling adds resource overhead and checkout wait time; measure throughput, p95/p99 latency, and connection usage.

### 12.3. Illustrative Spring Boot Pool Configuration

If using Lettuce pooling with the appropriate Commons Pool 2 dependency:

~~~yaml
spring:
  data:
    redis:
      client-type: lettuce
      lettuce:
        pool:
          enabled: true
          max-active: 16
          max-idle: 8
          min-idle: 0
          max-wait: 2s
~~~

These values are for discussion only. Calculating max-active must account for **pod count, worker count, command types, and Redis node count**. 20 pods × 16 connections does not automatically mean the system opens exactly 320 sockets in every topology, because there are also management/failover/cluster connections and per-node-type pools.

### 12.4. Pool Saturation and Backpressure

If Redis slows down, each request holds a connection longer, pool checkout wait grows, more requests queue up, and p99 degrades. Increasing pool size too aggressively can push more concurrent commands into Redis and slow the server down even further.

Often better measures are:

- Reducing query/command time or combining round trips.
- Using sensible caching and TTLs.
- Setting bounded concurrency, bulkheads/circuit breakers, or failing fast when the cache is optional.
- Optimizing Redis workload, key sizes, pipelining, and server capacity.
- Measuring pool wait and Redis latency rather than just raising maxTotal.

## 13. Timeouts: Not Every Timeout Is the Same

| Timeout / Limit | Phase | What Must Be Understood |
|---|---|---|
| TCP connect timeout | Establishing connection | Does not cover commands already sent |
| Redis command timeout | Waiting for command response | Can time out even after the server executed it |
| Pool max-wait | Waiting to check out a connection | Not a server command timeout |
| Sentinel/Cluster topology timeout | Node discovery/failover/redirects | Not a transaction deadline |
| HTTP request deadline | Total remaining client time budget | Budget must be split across Redis + source DB |
| Application retry budget | Attempt count and backoff | Multi-layer retries can multiply total duration |

For example: a Redis command timeout after 2 seconds does not prove <code>INCR</code> did not happen. If the command reached Redis and the response was lost, the client cannot be sure of the outcome. Automatically retrying <code>INCR</code> can increment twice.

### 13.1. Redis GET and Optional Cache

When Redis is used purely as a cache, read errors may allow **fallback** to MongoDB under the contract, provided that:

- Fallback load is bounded to prevent a cache stampede.
- Errors are not swallowed and reported as “cache miss” in observability.
- Metrics distinguish normal cache misses from Redis unavailable.
- For critical APIs, the overall deadline and MongoDB load are protected.

### 13.2. Redis Holding Authoritative Data

If Redis is the sole source of data for a feature, falling back to “no value found” can lose business data. That requires durability strategies, backups, replication, idempotency, and error handling different from a regenerable cache. Decisions must stem from the **role of the data**, not the name of the technology.

### 13.3. Retries Must Not Be Unbounded

Retries can help with transient connection errors, but require backoff, jitter, deadlines, and a budget. Do not let Spring Retry, the Redis driver, the HTTP client, and an event consumer all retry without bounds, because layered retries multiply executions and worsen overload.

Distinguish between **read-only/idempotent** commands like GET, or SET with the same value (accounting for TTL/conditional side effects), and **non-idempotent** commands like INCR, LPUSH, or XADD (if IDs are not stable). When outcomes are indeterminate, operation IDs or reconciliation design is needed.

## 14. Redis Topology: Standalone, Sentinel, and Cluster

### 14.1. Standalone

Single-node Redis fits development or services where that risk profile is accepted. A single node is a single point of failure without replication/backup/recovery plans. Simple Spring Boot host/port configurations usually target this mode.

### 14.2. Sentinel

Sentinel monitors primary/replicas and supports discovery/failover in properly configured deployments. The client must know the Sentinel endpoints, master name, and master-endpoint refresh mechanism instead of clinging to an old primary IP after failover.

Illustrative Boot configuration for a Sentinel environment:

~~~yaml
spring:
  data:
    redis:
      client-type: lettuce
      sentinel:
        master: mymaster
        nodes: sentinel-a:26379,sentinel-b:26379,sentinel-c:26379
~~~

In real environments, Redis and Sentinel authentication may differ. Do not assume a single Redis password suffices for every endpoint; TLS/firewalls and Sentinel node placement must also be verified.

### 14.3. Redis Cluster

Redis Cluster partitions keys across hash slots, enabling scaling/sharding, but places constraints on multi-key commands, transactions, and scripts. The client must understand cluster topology, <code>MOVED</code>/<code>ASK</code> redirects, and node address updates.

Illustrative Boot configuration:

~~~yaml
spring:
  data:
    redis:
      client-type: lettuce
      cluster:
        nodes: redis-a:6379,redis-b:6379,redis-c:6379
        max-redirects: 5
~~~

Use only one of standalone/Sentinel/Cluster configurations matching the real topology. Do not conflate Sentinel and Cluster under identical failover assumptions.

### 14.4. Hash Tags in Redis Cluster

Keys with the same hash tag, for example:

~~~text
cart:{cust-01}:items
cart:{cust-01}:version
cart:{cust-01}:updatedAt
~~~

can be placed in the same hash slot to support certain valid multi-key operations. However, this does not automatically create a distributed transaction, and packing too many keys into one slot can cause hotspots. Using hash tags mechanically on every key is discouraged.

### 14.5. Failover and In-Flight Writes

Redis replication is typically asynchronous; even when a client receives an ACK from the primary, a failover can cause writes that had not yet reached the newly promoted replica to be lost under the failure model. Do not infer from “the client reconnects automatically” that every acknowledged write will survive failover.

Lettuce/Jedis handle connections and topology according to their respective modes; you must still test network partitions, failover, retries, and indeterminate outcomes against realistic Redis configurations.

## 15. Key Schema, TTL, and Serialization Are an Application Contract

A Redis key has no server-enforced schema, yet the application still needs a **stable, versioned** schema:

~~~text
catalog:v1:product:P-101
order-view:v2:tenant-a:ord-1001
rate-limit:v1:tenant-a:login:hashed-client
session:v1:opaque-session-id
~~~

Never put raw emails/passwords/access tokens in keys; keys can appear in logs, dashboards, and operational tools. When accepting IDs from input, validate format and bound length.

### 15.1. Key Naming and Tenant Isolation

A key like <code>order-view:ord-1001</code> lacking a tenant can collide or leak data if IDs are not globally unique. Derive the tenant namespace from a **trusted identity**, not from user-supplied parameters. Including a tenant in the key does not replace endpoint authorization.

### 15.2. TTL Must Be Chosen Based on Staleness Tolerance

~~~java
redis.opsForValue().set(
        "catalog:v1:product:P-101",
        json,
        Duration.ofMinutes(5));
~~~

TTL allows keys to disappear under Redis mechanisms. It **does not prove** the source data was deleted; it is strictly a cache policy. If the TTL expires right as a request arrives, a cache miss occurs and fallback is needed. If Redis applies an eviction policy near memory limits, keys can be removed **before their TTL expires**.

If the business requires exact token expiration, the API must check <code>expiresAt</code> itself rather than relying solely on Redis TTL/eviction as proof for security scenarios.

### 15.3. Do Not Trade Away Schema Versioning Just to “Read Java Objects”

Versioned keys like <code>catalog:v1</code> let you roll out new schemas alongside old keys, reducing incompatible payload parsing failures. With JSON, maintain contracts for fields, monetary types, timestamps, and null/missing values. With JDK serialization, class evolution/serialVersionUID and untrusted deserialization risks make operations harder.

### 15.4. Serializers Must Be Consistent Across Services

If Service A writes keys with <code>StringRedisTemplate</code> and Service B uses RedisTemplate with the default JDK serializer, B may fail to read A even though both call <code>GET</code>. Likewise, hash field serializers and key serializers must be compatible. Do not just test command success; test **round-trip reads and writes across the exact adapters that will consume the data**.

## 16. Spring Cache Abstraction and Cache Lifecycle

For simple caching, Spring Cache lets the application avoid writing every Redis GET/SET directly.

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CatalogService {
    private final ProductSource source;

    public CatalogService(ProductSource source) {
        this.source = source;
    }

    @Cacheable(cacheNames = "catalog-v1", key = "#productId")
    public ProductView find(String productId) {
        return source.fetchProduct(productId);
    }
}
~~~

For the annotation to work, caching must be enabled, an appropriate CacheManager configured, and Spring AOP proxies must apply to bean calls (self-invocation can bypass the proxy).

~~~java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class CacheConfiguration {}
~~~

TTL can be configured via <code>RedisCacheManager</code>:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import java.time.Duration;

@Configuration
class RedisCacheManagerConfig {

    @Bean
    RedisCacheManager cacheManager(
            RedisConnectionFactory factory) {

        RedisCacheConfiguration defaults =
                RedisCacheConfiguration.defaultCacheConfig()
                    .entryTtl(Duration.ofMinutes(5))
                    .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
                .cacheDefaults(defaults)
                .build();
    }
}
~~~

This is a minimal configuration; cache value serializers, key prefixes, null caching, per-cache TTLs, transaction awareness, and failover must be explicitly chosen for production.

### 16.1. @Cacheable Behavior Is Not Automatically Consistent with MongoDB

If MongoDB is the product source and a service updates a product, the cache can stay stale until TTL expiry or explicit invalidation. <code>@CacheEvict</code> in the same service can help, but **does not completely eliminate** the failure window where “MongoDB commits, Redis eviction fails”.

For important data, consider outbox events from MongoDB, consumers deleting/updating the cache, version guards, and reconciliation. Do not expect cache annotations to create a transaction between MongoDB and Redis.

### 16.2. Cache Stampede

When a hot key's TTL expires, many concurrent requests may hit the source database simultaneously and overload MongoDB. Consider TTL jitter, local request coalescing, concurrency limits, conditional stale-while-revalidate, or cache warm-up. Do not slap on naive distributed locks lacking timeouts, ownership/fencing tokens, and failover awareness.

## 17. Redis Failure Handling Paths: Optional Cache or Authoritative Data?

Suppose an application reads from cache:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["GET Redis"]
    B -->|Hit| C["Use cached value"]
    B -->|Miss| D["Read authoritative MongoDB"]
    B -->|Timeout / unavailable| E{"Is cache optional?"}
    E -->|Yes| F["Bounded fallback"]
    E -->|No| G["Return error / run recovery"]
    D --> H["SET cache with TTL"]
    F --> H
    H --> I["Return data"]
    C --> I
~~~

A system using Redis purely as a cache can fall back on error, but must **distinguish misses from infrastructure failures** in logs and metrics. Limit fallback concurrency and enforce deadlines so MongoDB is not overwhelmed when Redis has an outage.

If Redis holds the sole authoritative data, falling back to “treat as absent” can cause business corruption. In that case, evaluate AOF/RDB, replication/failover, backups, restoration, and idempotency specifically—do not just add a try/catch.

### 17.1. Retries After Timeout: Why Is INCR Different from GET?

~~~text
T0 client sends INCR counter
T1 Redis applies INCR
T2 network drops response
T3 Java sees timeout
T4 Java retries INCR
=> counter may increment twice
~~~

<code>GET</code> can usually be retried without changing state, whereas <code>INCR</code> mutates state on every execution. Commands with TTLs or NX conditions also require specific semantic/idempotency analysis. Indeterminate outcomes must be tracked; if the business requires exactness, use an operation ID and single recording mechanism or redesign ownership.

### 17.2. Reconnect Is Not Safe Replay

Lettuce has automatic reconnection in appropriate modes; Jedis/pools also have logic to create/borrow connections per config. Still, reconnecting **does not prove** whether an earlier command succeeded or failed. Never turn on blind retries/replays for all writes in a service just because the Redis connection recovered.

## 18. Atomic Commands, Pipelining, and Transactions: Do Not Confuse Thread Safety with Business Atomicity

Whether using Lettuce or Jedis, two separate Redis commands can have other commands interleaved between them:

~~~text
Worker A: GET counter = 5
Worker B: GET counter = 5
Worker A: SET counter = 6
Worker B: SET counter = 6
Expected 7, actual 6.
~~~

**Do not fix this by adding a connection pool.** A pool gives two workers two separate connections, but the race inside Redis still remains. To increment a counter, use Redis's atomic command:

~~~java
long value = connection.sync().incr("stats:v1:page-views");
~~~

or with Spring Data:

~~~java
Long value = redis.opsForValue()
        .increment("stats:v1:page-views");
~~~

Note that the returned <code>Long</code> can be null in some Spring Data Redis transaction/pipeline modes; do not unbox unconditionally if logic runs in such contexts.

### 18.1. SET with TTL in the Same Command

If a key needs an expiration, it is better to ask Redis to set the key and TTL in one supported command rather than:

~~~text
SET token value
EXPIRE token 60
~~~

where a failure between the two commands can leave the key without its intended TTL.

With Lettuce:

~~~java
import io.lettuce.core.SetArgs;

String response = connection.sync().set(
        "auth:v1:attempt:opaque-id",
        "1",
        SetArgs.Builder.ex(60).nx());
~~~

<code>NX</code> sets only when the key does not exist, and <code>EX</code> sets the time-to-live per SET command semantics. Still, a business lock, rate-limiter, or token requires full logical design; do not treat <code>SET NX EX</code> as a flawless distributed lock algorithm under failover/partition.

With Spring Data:

~~~java
Boolean created = redis.opsForValue().setIfAbsent(
        "auth:v1:attempt:opaque-id",
        "1",
        Duration.ofSeconds(60));
~~~

The <code>Boolean</code> result must be handled per Spring Data context; if the command passes through a pipeline/transaction, some APIs may return null until execution/flushing completes.

### 18.2. Pipelining Reduces Round Trips, Not a Transaction

Pipelining sends multiple commands with fewer round trips, improving throughput for independent operations. However, pipelining **does not mean atomicity**: it does not stop other commands from observing intermediate states, and it does not roll back everything if one command fails.

Additionally, pushing millions of commands into a pipeline can bloat client/server memory and response queues. Batch operations, bound backpressure, and measure byte sizes when using it.

### 18.3. MULTI/EXEC, WATCH, and Lua Scripts

Redis supports <code>MULTI/EXEC</code> to batch commands under Redis transaction semantics; <code>WATCH</code> supports optimistic concurrency on keys. These tools operate within Redis scope, require proper connection ownership, and **do not roll back all already-executed commands when an individual command hits a runtime error during EXEC** like an RDBMS ACID transaction.

A shared Lettuce connection is unsuitable for interleaving transactions across multiple threads because transaction state is bound to the connection. Jedis likewise requires borrowing a dedicated resource for the sequence. Spring Data Redis provides transaction support, but it must be configured and thread-bound connections understood; do not assume every <code>RedisTemplate</code> call automatically joins the same transaction.

A Lua script can execute steps atomically under Redis mechanisms within supported scope, yet a script cannot make MongoDB or an HTTP payment service join the transaction. In Redis Cluster, keys in a script/transaction are also subject to hash-slot constraints.

### 18.4. Redis Cluster and Multi-Key Operations

Do not assume any two keys across two slots can be updated atomically together in one command. If a multi-key operation needs to target one slot, hash tags can co-locate related keys in the same slot, though this can create hotspots. If an invariant spans multiple independent data stores, consider moving ownership to a store with appropriate transactions or designing an idempotent/eventual workflow.

## 19. Monitoring, Health Checks, and Resource Tracking

A healthy Redis integration is more than a successful <code>PING</code>. You must monitor latency, errors, load, pool saturation, and data synchronization.

| Layer | Metrics / Signals | Questions to Ask |
|---|---|---|
| Application | Cache hit, miss, fallback, stale read, data mismatch | Is Redis being used in its proper role? |
| Java client | Redis command latency p50/p95/p99, timeouts, reconnects, in-flight | Is the driver bottlenecking or dropping connections? |
| Jedis pool | Active, idle, waiters, borrow wait, exhausted count | Are there resource leaks or is the pool too small? |
| Lettuce | Command completion/reconnects, event-loop load, connection count | Is the event loop blocked or the queue too large? |
| Spring Data | RedisConnectionFactory failures, serializer errors, cache operation failures | Does the template have the right backend/config? |
| Redis server | Connected clients, blocked clients, latency, memory, evictions, CPU | Is the server overloaded or hitting a hot key? |
| Sentinel/Cluster | Failovers, topology changes, slot migrations, redirects | Is the client updating topology properly? |
| Data durability | RDB/AOF persistence errors, replication lag, backups/restores | Can data survive/recover within RPO? |

### 19.1. Actuator Health and Readiness

Spring Boot Actuator can expose a Redis health indicator when appropriately configured. Health checks based on basic Redis commands are useful for catching connection/auth problems, yet **do not prove** all key patterns, write permissions, TTLs, HA, or business invariants are working.

For a service where Redis is **purely an optional cache**—meaning if Redis is unavailable, the service can still serve from the primary source—consider whether readiness should mark the entire service down. If Redis is a mandatory dependency, a different policy makes sense. Avoid letting health checks trigger pointless restart loops during transient Redis incidents.

### 19.2. Resource Lifecycle Metrics

A JedisPool bug commonly shows up as active connections rising steadily without returning to idle after requests finish. With Lettuce, creating a RedisClient per request causes thread counts, event-loop resources, or connection counts to climb over time. Monitor both server <code>connected_clients</code> and JVM/Netty resources.

### 19.3. Safe Logging

You may log command category, operation type, duration bucket, outcome, and correlation ID; **never** log passwords, raw Redis URIs, session tokens, PII, or sensitive key values. Avoid using individual user IDs or order IDs as metric labels due to high cardinality; use access-controlled traces/logs when investigating specifics.

## 20. Testing Against Real Redis with Testcontainers

Unit tests mocking <code>StringRedisTemplate</code> can verify that keys are constructed properly, but cannot prove that TTLs, serializers, type mismatches, Jedis pools, or real Lettuce connections work.

### 20.1. JUnit 5 + Spring Boot + Testcontainers

Spring Boot 3.x example with Testcontainers:

~~~java
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest(classes = RedisIntegrationTest.TestApp.class)
class RedisIntegrationTest {

    @SpringBootConfiguration
    @EnableAutoConfiguration
    static class TestApp {}

    @Container
    static final GenericContainer<?> REDIS =
            new GenericContainer<>(
                DockerImageName.parse("redis:7.2-alpine"))
                .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry r) {
        r.add("spring.data.redis.host", REDIS::getHost);
        r.add("spring.data.redis.port",
              REDIS::getFirstMappedPort);
    }

    @Autowired
    StringRedisTemplate template;

    @Test
    void canReadWriteAndExpireKey() {
        String key = "it:v1:product:P-101";

        template.opsForValue().set(
                key, "sample", Duration.ofMinutes(1));

        assertEquals(
                "sample",
                template.opsForValue().get(key));

        Long ttl = template.getExpire(
                key, TimeUnit.SECONDS);

        assertNotNull(ttl);
        assertTrue(ttl >= 0);

        template.delete(key);
    }
}
~~~

Image tags and dependencies should be pinned per security/CI policies; the example does not assert Redis 7.2 is the latest version. Testcontainers requires a Docker runtime, JUnit Jupiter artifacts, and matching dependencies. If the application defines additional <code>@Configuration</code> classes or custom connection factories, ensure tests use the container-configured factory rather than hitting production Redis.

### 20.2. Why Not Use Exact Sleeps to Test TTL?

Redis expiration follows server semantics and may be detected on key reads or via background cleanup. Tests should:

1. Write a key with a short TTL.
2. Verify the TTL exists and the value matches.
3. Poll within a reasonable deadline to verify the key is no longer returned.
4. Never assert that the key must be physically purged at the exact millisecond of expiry.

For security sessions, also test that the API rejects tokens past <code>expiresAt</code>, regardless of whether the key briefly remains on the server.

### 20.3. Testing Jedis Pooling

Create a <code>JedisPool</code> for the test, run multiple concurrent workers where each borrows <code>Jedis</code> inside try-with-resources and returns it. Verify:

- One Jedis resource is never used by two threads.
- Active connections return to baseline after the test.
- With a small pool, bounded wait/failures follow policy.
- Aborting a request midway does not leak connections.
- The test closes the pool after all workers stop, never while resources are still in use.

### 20.4. Testing Shared Lettuce Connections

Create a test <code>RedisClient</code> and connection, then run concurrent standard GET/SET/INCR operations. Distinguish:

- Redis <code>INCR</code> does not lose updates on a single key under concurrent increments.
- A Java-side GET-then-SET sequence **can** lose updates—that is not a Lettuce thread-safety bug.
- Do not run multi-threaded <code>MULTI/EXEC</code> on a shared connection as a test for “safe transactions”.
- Close the connection/client after all futures/workers have completed.

## 21. Fault Injection: Connections, Failover, and Timeouts

A test checking “PING succeeds” is insufficient. Design a matrix:

| Fault | Expected Client/Application Behavior | Evidence |
|---|---|---|
| Redis down at startup | Factory/client fails on command or readiness per policy | Connection exception, server selection/connect timeout |
| Redis stops mid-GET | Optional cache falls back within bounds | Request deadline, separate miss/error metrics |
| Redis stops after INCR, before ACK | Outcome indeterminate; no blind retry | Operation ID, counter readback, and logs |
| Jedis pool exhausted | Checkout timeout or backpressure | Active/idle/wait stats |
| Lettuce async event loop blocked | Tail latency spikes or stalled I/O | Thread dumps, event-loop/command metrics |
| Sentinel failover | Client refreshes primary and recovers within deadline | Failover logs, reconnects, readback data |
| Redis Cluster MOVED/ASK | Cluster-aware client reroutes per topology | Redirect metrics, slot map |
| Replica lag or data loss on failover | Do not blindly claim writes are durable | ACKed operation IDs and recovered data |
| Redis cache flushed in test | Rebuilds from MongoDB source | Fallback latency and source load |
| Key serializer mismatch across services | Unable to read old values | Cross-service round-trip test |
| Spring app shutdown | No resource leaks, does not close mid-valid-request | Logs, pool/client close metrics |

Fault injection must run in isolated environments—**never** intentionally shut down production Redis to test. If testing network partitions/cluster migrations, set up a test topology reflecting production.

### 21.1. Testing Latency and Deadline Budgets

Suppose the total HTTP deadline is 1.5 seconds while the Redis command timeout is 3 seconds; the application could hold requests past the caller's deadline. Allocate the budget explicitly:

~~~text
HTTP total deadline = 1500 ms
  + Redis lookup = 150 ms max for optional cache
  + Source DB fallback = 900 ms
  + Transform/network margin = 450 ms
~~~

This is an illustrative design example, not a universal threshold recommendation. When Redis is unavailable, circuit breakers/bulkheads prevent every request from waiting out the entire timeout before falling back. Always verify the source DB can sustain fallback load.

### 21.2. Unknown Outcomes During Failover

A <code>SET</code> or <code>INCR</code> may be applied by the primary before the client receives the result, followed immediately by failover. After failover, the state on the new replica may differ depending on replication/durability and the failure model. Never infer from an exception or a successful retry that the command was applied exactly once system-wide.

For data with strict invariants, choose a source of truth with appropriate transactions and a sync/reconciliation mechanism rather than trusting Redis client reconnects.

## 22. Decision Matrix: Choosing Lettuce, Jedis, or Spring Data Abstractions?

| Requirement | Option to Consider | What to Verify |
|---|---|---|
| Simple Spring MVC with String GET/SET | <code>StringRedisTemplate</code>, default Lettuce or Jedis backend as appropriate | TTL, serializer, error policy |
| End-to-end reactive application | Lettuce reactive / ReactiveRedisTemplate | Do not block event loop; subscription/lifecycle |
| Direct async commands and future composition | Lettuce async | Future completion, backpressure, timeouts, reconnect |
| Legacy sync code using Jedis with working pooling | Keep Jedis/JedisPooled if appropriate | Version, pool leaks, failover, support |
| Many HTTP threads, explicit sync Jedis API desired | JedisPool or JedisPooled | Borrow/return resources, maxTotal, maxWait |
| Mostly standard cache annotations needed | Spring Cache + RedisCacheManager | TTL, key prefix, invalidation, AOP proxy |
| Multi-slot Redis Cluster | Cluster-aware driver via Spring Data or directly | MOVED/ASK, hash slots, multi-key limits |
| Sentinel failover | Sentinel-aware client/connection factory | Master name, ACL/TLS, failover timing |
| Redis transaction state or blocking commands | Dedicated connection/pool per use case | Do not share stateful connections across threads |
| Atomic data across MongoDB and Redis | Do not pick by client name; use outbox/saga/ownership | Atomicity boundaries, idempotency, reconciliation |

### 22.1. An Illustrative ADR

> **Context:** The Spring Boot Order Service runs on Spring MVC; Redis only caches products and order summaries while MongoDB holds authoritative data. The service handles thousands of concurrent requests, few special commands, a 5-minute TTL, and bounded fallback.
>
> **Decision:** Use <code>spring-boot-starter-data-redis</code> with the managed Lettuce backend, injecting singleton <code>StringRedisTemplate</code>; keys have namespaces/versions and explicit string/JSON serializers. Spring manages the factory, client, and shutdown. Do not create a RedisClient per request.
>
> **Non-guarantees:** Redis cache does not hold authoritative data; there are no transactions between Redis and MongoDB; a SET timeout does not prove the command was not applied.
>
> **Risks & Mitigations:** Redis outage → bounded fallback + metrics; stale cache → TTL, outbox event invalidation; reconnect/failover → bounded timeouts, categorized retries; serializer drift → versioned keys and integration tests.
>
> **When to Revisit:** If blocking commands, transactions/WATCH, or reactive pipelines become necessary, evaluate dedicated connections, native Lettuce APIs, or Jedis against actual workloads.

An alternative decision choosing Jedis is equally valid if the ecosystem, driver version, pool operations, and synchronous requirements favor it. This lesson is not meant to declare a universal winner for every context.

## 23. Implementation and Operations Checklist

### 23.1. Client and Lifecycle

- [ ] Choose a backend and version compatible with Redis server/JDK/Spring Boot.
- [ ] Establish clear ownership for the client/factory and connection pool.
- [ ] Never create a new client per HTTP request.
- [ ] Jedis resources borrowed from a pool are always returned via try-with-resources.
- [ ] Lettuce shared connections are only used for suitable operations.
- [ ] Use dedicated connections for transaction state, blocking commands, or Pub/Sub when needed.
- [ ] Spring singleton templates/factories are container-managed and closed on shutdown.
- [ ] Do not instantiate extra native clients unknowingly when auto-configuration already creates a factory.

### 23.2. Connectivity and Performance

- [ ] TLS, ACLs, host/DNS, and network policies meet requirements.
- [ ] Connect/command/pool timeouts and HTTP deadlines do not conflict.
- [ ] Pool max/idle/wait values are based on pod count and workload, not guesswork.
- [ ] Bounded concurrency and fallback policies exist when Redis is optional.
- [ ] Key namespace/version, serializers, and TTLs have explicit contracts.
- [ ] Test Redis Cluster/Sentinel if production actually uses them.
- [ ] Monitor latency, errors, reconnects, pool wait, server memory, and evictions.

### 23.3. Data Correctness

- [ ] Distinguish cache misses from Redis unavailable.
- [ ] Never use GET-then-SET for concurrent counter updates.
- [ ] Never unconditionally retry INCR, LPUSH, or other side effects after timeouts.
- [ ] Multi-command transactions are never interleaved on a shared connection.
- [ ] TTL/eviction is not treated as proof that authoritative data was deleted.
- [ ] Sync Redis with MongoDB via events/invalidation and reconciliation where needed.
- [ ] Do not claim exactly-once or durability beyond the failure model.
- [ ] Test against real Redis, concurrency, shutdown, and fault injection.

## 24. Lab Exercise: Building ProductCachePort with Two Backends

**Prompt:** A Java service has MongoDB as its catalog source of truth, and Redis caches JSON-serialized products with a 5-minute TTL. Implement a single application contract and two adapters comparing **Lettuce** and **Jedis**, then integrate with Spring Data Redis.

### Part A — Contract

~~~java
import java.time.Duration;
import java.util.Optional;

public interface ProductCachePort {
    Optional<String> getJson(String productId);

    void putJson(
            String productId,
            String json,
            Duration ttl);

    void evict(String productId);
}
~~~

Key convention <code>catalog:v1:product:{id}</code>; validate <code>productId</code> and avoid PII/credentials. Define behavior when Redis is unavailable: optional cache → fallback and metrics; key miss → Optional.empty.

### Part B — Lettuce Adapter

1. Create one RedisClient and an appropriately managed connection tied to Spring's lifecycle.
2. Use <code>connection.sync()</code> for GET/SET with TTL in an MVC demo, or async/reactive if the architecture requires it.
3. Never shut down the client inside a repository method.
4. Test multiple threads performing concurrent GET/SET on a regular connection.
5. If using transactions/WATCH, switch to a dedicated connection and document why.

### Part C — Jedis Adapter

1. Create a single JedisPool and inject it into the adapter.
2. Each method borrows a Jedis resource inside try-with-resources.
3. Configure verified pool sizing and max wait; do not hard-code production hosts.
4. Test concurrent requests and verify active connections do not grow permanently.
5. Simulate pool exhaustion and distinguish checkout timeout from Redis command timeout.

### Part D — Spring Data Redis

1. Use the Spring Boot starter with default Lettuce or an explicit client-type.
2. Inject <code>StringRedisTemplate</code> and re-implement ProductCachePort.
3. Choose a JSON serializer with an explicit schema/version and a use-case-appropriate TTL.
4. If using Spring Cache, add <code>@EnableCaching</code>, <code>@Cacheable</code>, and RedisCacheManager with TTL; test self-invocation proxy behavior.
5. Move Redis host/port, TLS/ACL, and timeouts into external configuration and secret management.

### Part E — Intentional Fault Injection

- Shut down test Redis before a cache GET and observe bounded fallback.
- Drop the Redis connection between INCR and receiving the response; explain the unknown outcome.
- Send concurrent requests exceeding Jedis pool maxTotal and measure pool wait.
- Use a raw Jedis connection across multiple threads in an example **strictly to demonstrate the anti-pattern**; never ship unsafe code to production.
- Run stateful MULTI/EXEC operations on a dedicated connection; explain why a multi-threaded shared Lettuce connection must not be used.
- Change the serializer between two adapters and test reading older keys.
- Simulate a massive cache miss burst and measure load on the MongoDB source.
- Repeatedly start/stop the Spring context in tests and verify clients/pools close cleanly.

### Part F — Result Report

| Criterion | Required Evidence |
|---|---|
| Client selection | ADR comparing sync/async/reactive and thread safety |
| Lifecycle | Who creates and closes RedisClient, connections, JedisPool |
| Connection reuse | Connection count, latency, checkout wait |
| Spring integration | RedisConnectionFactory, StringRedisTemplate, backend configuration |
| Serialization | Key namespace, JSON round-trip, schema version |
| TTL | Redis expiration and cache miss verification |
| Resilience | Timeouts/fallback/reconnect/unknown outcomes |
| Concurrency | GET-then-SET race vs INCR; pool thread safety |
| Topology | Standalone/Sentinel/Cluster matching deployment |
| Testing | Integration tests against real Redis and fault injection |
| Multi-store consistency | MongoDB source-of-truth, invalidation/rebuild |

**Passing Criteria:** The system can swap Lettuce/Jedis backends in the adapter without altering the business contract, manages pool/connection ownership properly, leaks zero resources across requests/shutdowns, handles TTL/serialization safely, and provides measurement evidence rather than picking a client on gut feeling.

## 25. Self-Assessment Questions

1. How do Lettuce and Jedis differ in synchronous, asynchronous, and reactive styles?
2. Why should a Lettuce RedisClient typically live for the application lifecycle?
3. Can a regular StatefulRedisConnection be shared across multiple threads for every kind of command?
4. Why are MULTI/EXEC or WATCH unsuitable on a shared connection with interleaving threads?
5. How does JedisPool differ from a raw Jedis connection regarding thread safety?
6. What does try-with-resources on a Jedis resource borrowed from a pool accomplish?
7. Is JedisPooled the same as sharing a raw Jedis connection?
8. Can RedisTemplate/StringRedisTemplate be shared across requests? What about a low-level RedisConnection?
9. If Spring Boot already auto-configures a RedisConnectionFactory, when should you declare a custom factory?
10. Which layer does Spring Boot's client-type property affect, and what does it leave unchanged on the Redis server?
11. When should you choose Lettuce reactive instead of calling sync() on a WebFlux event loop?
12. How does pool wait differ from command timeout and connect timeout?
13. Does a large pool max-active always lower p99? Why or why not?
14. In Redis Cluster, how do MOVED/ASK and hash slots affect the client?
15. Why does using Redis Sentinel require the proper master name and endpoints?
16. Why does a successful client reconnect not prove a previously sent write command applied exactly once?
17. What problem does SET NX EX solve, and where does it fail to prove a safe distributed lock across all failovers?
18. Can GET-then-SET cause lost updates even though each individual Redis command is atomic?
19. Is atomic INCR idempotent under retries after a timeout?
20. How does pipelining differ from MULTI/EXEC semantically?
21. Why must JSON/key serializers match across services?
22. Does TTL expiration or eviction mean the corresponding data in MongoDB was also deleted?
23. When Redis is an optional cache, why should Redis unavailable not be counted as a normal cache miss?
24. Does Spring Cache @Cacheable automatically solve cache invalidation after a MongoDB commit?
25. Why is storing a Jedis connection in a singleton repository an anti-pattern?
26. Which metrics indicate a JedisPool connection leak?
27. Why can't unit tests mocking StringRedisTemplate prove TLS, serialization, TTL, and pool lifecycle?
28. If Redis cache fails, how can fallback avoid triggering a cache stampede against MongoDB?
29. When Redis is the sole source of data, how must persistence and backup policies change?
30. Why is there no single “optimal Redis client for every Java architecture”?

**Conclusion:** Both Lettuce and Jedis can be strong choices for connecting Java to Redis when used with **the right concurrency model and resource lifecycle**. Lettuce excels when sync/async/reactive on Netty and connection sharing for standard commands are needed; Jedis fits synchronous APIs and the pool borrow-and-return model. In Spring applications, <code>RedisConnectionFactory</code> and <code>StringRedisTemplate</code> decouple business code from the client backend, while the Spring container handles creation and shutdown of resources. The final choice should rest on topology, workload, timeouts, serialization, TTL, failover, and real tests—not just library names. Regardless of the client chosen, Redis never creates cross-store transactions with MongoDB, Cassandra, or Neo4j; cross-store correctness requires explicit consistency contracts, idempotency, and dedicated recovery mechanisms.
