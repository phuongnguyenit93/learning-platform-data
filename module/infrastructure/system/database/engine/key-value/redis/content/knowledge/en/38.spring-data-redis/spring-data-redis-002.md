# RedisConnectionFactory, Lettuce, and Jedis

## Objectives and Scope

Within the **Spring Data Redis** chapter, this lesson explains the role of `RedisConnectionFactory` and how Spring Data Redis uses Lettuce or Jedis to communicate with Redis. The focus is on distinguishing Spring's abstractions, the underlying Java client, connections allocated per operation, and actual network resources.

After this lesson, you will be able to:

- Describe the path from a service through templates, the factory, and the driver to Redis.
- Choose Lettuce or Jedis based on the application model and adapter capabilities.
- Configure via Spring Boot or manual beans without accidentally using the wrong factory.
- Properly manage lifecycles, connection sharing, pooling, and thread-safety boundaries.
- Diagnose configuration errors before blindly increasing pool sizes or timeouts.

Examples use **Spring Boot 3.5.x, Spring Data Redis 3.5.x, and Java 17 or later** as the illustrative baseline. This defines the API scope of the lesson, not a claim that it is the latest version. Projects using another generation should consult documentation for that exact version, especially regarding dependencies, auto-configuration, and lifecycle.

## 1. Four Layers to Distinguish

```mermaid
flowchart TD
    A[Business Service] --> B[RedisTemplate or StringRedisTemplate]
    B --> C[RedisConnectionFactory]
    C --> D1[LettuceConnectionFactory]
    C --> D2[JedisConnectionFactory]
    D1 --> E1[Lettuce client and native connections]
    D2 --> E2[Jedis client and native pool/connections]
    E1 --> F[Redis]
    E2 --> F
```

In a reactive flow, the template and factory layers have corresponding interfaces such as `ReactiveRedisTemplate` and `ReactiveRedisConnectionFactory`.

| Component | Primary Responsibility |
|---|---|
| Service | Business rules, keys, TTLs, and result/error handling |
| Template | Data conversion, operation execution, and connection management via Spring mechanisms |
| Connection factory | Provides connection abstractions and driver integration configuration |
| Java driver | Protocol, I/O, native connections, reconnects, and driver-specific capabilities |
| Redis server | Executes commands and manages data structures/persistence as configured |

Not every bean with "Redis" in its name shares the same responsibility. `RedisCacheManager` serves the cache abstraction; `RedisConnectionFactory` does not decide whether a method is cached.

### What Does RedisConnectionFactory Provide?

`RedisConnectionFactory` is Spring's thread-safe factory providing methods to obtain appropriate connections and implementing `PersistenceExceptionTranslator`. Key methods include `getConnection()`, `getClusterConnection()`, and `getSentinelConnection()`. See [RedisConnectionFactory API 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/RedisConnectionFactory.html).

The factory lets upper layers work against Spring interfaces instead of depending directly on all Lettuce/Jedis APIs. However, a shared abstraction does not mean every driver supports every feature identically or consumes resources in the same way.

### A Factory Is Not a Serializer

Java keys and Java objects must be converted into bytes according to a contract. Templates and serializers handle that part. If the same key string is serialized differently by two templates, they may access two completely different byte keys even while sharing the same factory.

Switching from Lettuce to Jedis will not fix a serializer mismatch. Conversely, changing serializers while switching drivers can make it harder to pinpoint why data "disappeared."

## 2. Lettuce and Jedis via Spring Data Redis

### 2.1. Comparison Table for This Lesson's Baseline

| Aspect | LettuceConnectionFactory | JedisConnectionFactory |
|---|---|---|
| Underlying driver | Lettuce | Jedis |
| Spring imperative API | Yes | Yes |
| Spring Data Redis 3.5 `ReactiveRedisConnectionFactory` | Yes | No |
| Typical resource usage | Multiplex-capable native connection; sharing/pooling mechanism depends on operation | Connection per operation/context, typically managed via a pool |
| Standalone/Sentinel/Cluster | Corresponding configuration available | Corresponding configuration available |
| When driver-specific features are needed | Check the adapter and Lettuce version | Check the adapter and Jedis version |

Adapter capabilities are documented in [Spring Data Redis Drivers 3.5](https://docs.spring.io/spring-data/redis/reference/3.5/redis/drivers.html). `LettuceConnectionFactory` implements both imperative and reactive interfaces, whereas `JedisConnectionFactory` in this baseline implements the imperative factory; see [LettuceConnectionFactory](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/lettuce/LettuceConnectionFactory.html) and [JedisConnectionFactory](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/jedis/JedisConnectionFactory.html).

### 2.2. An Async Driver Does Not Automatically Make RedisTemplate Reactive

Lettuce is built on asynchronous I/O, yet calling `StringRedisTemplate.opsForValue().get(...)` remains an imperative call that blocks waiting for the result according to that API.

If you want reactive processing, use the proper `ReactiveRedisConnectionFactory`, reactive template, and a non-blocking pipeline end to end. Do not wrap a blocking call in `Mono.just(...)` and consider it non-blocking I/O.

`ReactiveRedisConnectionFactory` is a distinct interface, not just a flag on `RedisConnectionFactory`. See [ReactiveRedisConnectionFactory 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/ReactiveRedisConnectionFactory.html).

### 2.3. Choose by Requirements Rather Than Speed Myths

Lettuce is often suitable when the application needs reactive support, multiplexing, or specific client features. Jedis can fit imperative applications and teams experienced in operating its pooling model.

Do not conclude one driver is universally faster based on a benchmark with mismatched settings. You must compare workloads, pooling, connection sharing, payloads, pipelining, topology, timeouts, and error handling. If a downstream dependency or the Redis server itself is the bottleneck, switching drivers may not solve it.

## 3. Approach A: Let Spring Boot Auto-Configure

### 3.1. Starting with Lettuce

In a project already using the Spring Boot 3.5.x parent or BOM, add the starter without pinning transitive sub-versions piecemeal:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
```

The starter defaults to Lettuce in this Boot baseline. Boot can supply the factory and appropriate templates based on auto-configuration conditions. See [Spring Boot 3.5 Redis support](https://docs.spring.io/spring-boot/3.5/reference/data/nosql.html#data.nosql.redis).

Example local configuration:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      host: 127.0.0.1
      port: 6379
      database: 0
      connect-timeout: 500ms
      timeout: 800ms
      client-name: learning-redis
```

This is an illustrative configuration for an unauthenticated learning environment. Real environments must source username/password, TLS, and endpoints from appropriate configuration/secrets.

The `ms` units are explicit. Connection establishment time and command/read time are not one combined deadline for the whole request. Property names and semantics should be verified against [Spring Boot 3.5 application properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

### 3.2. Services Use Templates, Never Creating Clients Per Request

```java
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

import java.time.Duration;

@Service
public class GreetingStore {
    private final StringRedisTemplate redis;

    public GreetingStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void save(String userId, String greeting) {
        redis.opsForValue().set(
            "demo:greeting:" + userId,
            greeting,
            Duration.ofMinutes(5)
        );
    }

    public String find(String userId) {
        return redis.opsForValue().get("demo:greeting:" + userId);
    }
}
```

`find` can return `null` when the key does not exist. Connection drops or command errors must be handled separately according to the application contract, rather than silently turned into a cache miss.

The template is injected and reused. The service should never create a `RedisClient`, `Jedis`, or factory per invocation. Setting the TTL alongside the write operation also avoids a failure window between writing the value and setting its expiration in two separate steps.

### 3.3. Explicitly Selecting Jedis

One dependency option for an imperative application is excluding Lettuce from the starter and adding Jedis:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
    <exclusions>
        <exclusion>
            <groupId>io.lettuce</groupId>
            <artifactId>lettuce-core</artifactId>
        </exclusion>
    </exclusions>
</dependency>
<dependency>
    <groupId>redis.clients</groupId>
    <artifactId>jedis</artifactId>
</dependency>
```

Keep versions aligned with Boot's managed dependencies, then select:

```yaml
spring:
  data:
    redis:
      client-type: jedis
      host: 127.0.0.1
      port: 6379
      connect-timeout: 500ms
      timeout: 800ms
      jedis:
        pool:
          enabled: true
          max-active: 16
          max-idle: 8
          min-idle: 0
          max-wait: 200ms
```

Pooling requires a compatible Commons Pool dependency; inspect the actual dependency tree, especially if the project excludes transitive dependencies. `max-wait` bounds waiting to borrow a connection when the pool is exhausted, which differs from the Redis operation timeout. Values like 16/8/200 ms are illustrative, not universal pool sizes for every application.

If both Lettuce and Jedis are intentionally present on the classpath, do not guess which driver is picked. Verify the properties, factory bean, and auto-configuration condition report. A class existing in the dependency tree does not prove the application is using that class to connect.

## 4. Approach B: Manual Factory Bean Configuration

Use this approach when you need explicit control over the Redis environment, client options, or multiple factories. The Lettuce and Jedis examples below are **two alternative options** for configuring a single factory; do not enable both at the same time just to back one default template.

### 4.1. LettuceConnectionFactory

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.RedisStandaloneConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceClientConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;
import org.springframework.data.redis.core.StringRedisTemplate;

import java.time.Duration;

@Configuration(proxyBeanMethods = false)
public class LettuceRedisConfig {
    @Bean
    public LettuceConnectionFactory redisConnectionFactory() {
        RedisStandaloneConfiguration server =
            new RedisStandaloneConfiguration("127.0.0.1", 6379);
        server.setDatabase(0);

        LettuceClientConfiguration client = LettuceClientConfiguration.builder()
            .commandTimeout(Duration.ofMillis(800))
            .shutdownTimeout(Duration.ofMillis(100))
            .build();

        return new LettuceConnectionFactory(server, client);
    }

    @Bean
    public StringRedisTemplate stringRedisTemplate(
            RedisConnectionFactory redisConnectionFactory) {
        return new StringRedisTemplate(redisConnectionFactory);
    }
}
```

Separate the two configuration types:

- `RedisStandaloneConfiguration` describes the Redis environment: host, port, database, authentication.
- `LettuceClientConfiguration` describes client behavior: command timeout, TLS, client resources, read routing, and corresponding options.

API reference: [LettuceClientConfiguration](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/lettuce/LettuceClientConfiguration.html).

The bean returns the concrete type `LettuceConnectionFactory`, while consumers can inject the interface. Exposing the concrete bean type also helps the container recognize interfaces like the reactive factory when related configuration needs it.

### 4.2. JedisConnectionFactory with a Bounded Pool

An alternative example requiring compatible Jedis and Commons Pool 2 dependencies:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisStandaloneConfiguration;
import org.springframework.data.redis.connection.jedis.JedisClientConfiguration;
import org.springframework.data.redis.connection.jedis.JedisConnectionFactory;
import redis.clients.jedis.JedisPoolConfig;

import java.time.Duration;

@Configuration(proxyBeanMethods = false)
public class JedisRedisConfig {
    @Bean
    public JedisConnectionFactory redisConnectionFactory() {
        RedisStandaloneConfiguration server =
            new RedisStandaloneConfiguration("127.0.0.1", 6379);

        JedisPoolConfig pool = new JedisPoolConfig();
        pool.setMaxTotal(16);
        pool.setMaxIdle(8);
        pool.setMinIdle(0);
        pool.setMaxWait(Duration.ofMillis(200));

        JedisClientConfiguration client = JedisClientConfiguration.builder()
            .connectTimeout(Duration.ofMillis(500))
            .readTimeout(Duration.ofMillis(800))
            .usePooling()
            .poolConfig(pool)
            .build();

        return new JedisConnectionFactory(server, client);
    }
}
```

This factory can be passed to a `StringRedisTemplate` just like the Lettuce option. Client configuration APIs are documented in [JedisClientConfiguration](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/jedis/JedisClientConfiguration.html); pool bounds use the [Commons Pool](https://commons.apache.org/proper/commons-pool/apidocs/org/apache/commons/pool2/impl/BaseObjectPoolConfig.html) API.

In Sentinel/Cluster topologies, pools may exist per node or per driver topology mechanism. Do not interpret `maxTotal=16` in one configuration as a system-wide cap of 16 sockets across multiple JVMs and multiple nodes.

### 4.3. Manual Beans Do Not Automatically Read Every Boot Property

If a custom factory hard-codes `127.0.0.1` in Java as in the example, changing `spring.data.redis.host` will not update that host. You must explicitly bind properties or inject managed configuration when constructing the factory.

When you provide your own beans, corresponding auto-configuration conditions may back off. Rules for the factory, template, and other beans do not necessarily share a single condition. For example, Boot has specific rules around the `redisTemplate` bean name. See [Boot Redis customization](https://docs.spring.io/spring-boot/3.5/reference/data/nosql.html).

If you only need minor adjustments while keeping Boot management, evaluate the customizers Boot provides instead of replacing the entire factory. Afterward, verify which bean is actually in use.

## 5. Thread Safety: Factories, Templates, and Connections Are Not the Same

### 5.1. Different Scopes

| Object | Appropriate Usage |
|---|---|
| `RedisConnectionFactory` | Use as a shared bean as designed by Spring |
| Configured `RedisTemplate` | Share across callers; do not mutate configuration while serving traffic |
| Spring `RedisConnection` | Do not share across multiple threads |
| Native connection | Follow the driver's rules; do not infer Spring wrapper safety from it |

Spring Data Redis explicitly states that `RedisConnection`, including `LettuceConnection`, is not thread-safe. It can hold pipeline or transaction state. A shareable native Lettuce connection does not make the Spring wrapper thread-safe. See [Drivers 3.5](https://docs.spring.io/spring-data/redis/reference/3.5/redis/drivers.html).

### 5.2. Anti-Pattern: Holding a Connection in a Singleton Service

```java
// Do not hold as a shared connection across all requests.
private final RedisConnection sharedConnection;
```

If a service acquires a connection once in its constructor and uses it across all threads, it both holds the resource too long and unsafely shares state. Use templates or operation-scoped callbacks instead.

### 5.3. Using RedisCallback for Low-Level Operations

```java
import org.springframework.data.redis.core.RedisCallback;

String reply = redisTemplate.execute(
    (RedisCallback<String>) connection -> connection.ping()
);
```

In this example, `redisTemplate` is an injected template. The template acquires and releases the connection via its own mechanism. The callback must not manually close the received connection or return it outside the callback for later use.

When accessing low-level commands, pay attention to bytes and serialization. `StringRedisTemplate` and `RedisTemplate<String, Object>` do not automatically make every low-level callback agree on the same format.

Template connection management is documented in [RedisTemplate API](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/core/RedisTemplate.html).

### 5.4. If Acquiring a Connection Directly

An isolated operation outside a transaction context can use an explicit closing scope:

```java
try (RedisConnection connection = factory.getConnection()) {
    String pong = connection.ping();
}
```

If you need to participate in a connection bound by Spring to a transaction, use templates or `RedisConnectionUtils` properly. Do not manually acquire/close a separate connection and expect it to participate in the same transaction. See [RedisConnectionUtils](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/core/RedisConnectionUtils.html).

## 6. Lettuce Sharing Differs from Jedis Pooling

### 6.1. A New Wrapper Is Not Necessarily a New Socket

By default in `LettuceConnectionFactory`, each `getConnection()` creates a `LettuceConnection` wrapper, yet many wrappers may share a single native connection for regular operations. Closing the wrapper does not close that shared native connection.

Blocking operations and transactions require dedicated connections according to the provider mechanism so incompatible state is not shared. If `shareNativeConnection` is disabled, connection allocation behavior changes. Details are in the [LettuceConnectionFactory API](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/lettuce/LettuceConnectionFactory.html).

Therefore, counting calls to `getConnection()` does not equal the number of open sockets.

### 6.2. Adding a Lettuce Pool Does Not Mean Every GET Borrows Its Own Socket

Spring provides `LettucePoolingClientConfiguration` to add driver-level pooling. However, when native connection sharing remains enabled, regular operations may continue using the shared native connection by factory design.

Determine which paths the pool actually serves: dedicated connections, transactions, blocking calls, or all operations after disabling sharing. See [LettucePoolingClientConfiguration](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/lettuce/LettucePoolingClientConfiguration.html).

Do not increase pool size solely because there are many Java threads. With multiplexing, many requests can traverse fewer connections, though command queues, server limits, and response overhead still exist.

### 6.3. Jedis Pools Require Proper Borrowing and Returning

Pooling avoids repeatedly opening/closing physical connections and coordinates resources across operations. Templates handle borrowing and returning via Spring integration. If using native Jedis outside templates, follow the native API's lifecycle rules.

When a pool is exhausted, inspect connection hold times, transaction/blocking operations, and leaks before resizing the pool. A larger pool can push more concurrent load onto Redis without fixing a slow command.

### 6.4. Isolating Stateful Workloads

Fast cache-read request threads, blocking workers, long transactions, and Pub/Sub have different resource needs. Do not apply one shared timeout/pool configuration and assume every operation type fits equally well.

Spring provides built-in mechanisms to isolate certain connections by operation type, but the application must still bound worker counts, deadlines, and ownership. A convenient abstraction does not replace resource design.

## 7. Factory and Native Resource Lifecycle

### 7.1. Let the Container Manage Beans

A factory declared as a bean needs to be initialized and started according to the lifecycle before serving connections. The container also needs to stop and destroy resources when the application shuts down. Factories in the 3.5 baseline implement the corresponding lifecycle interfaces.

Do not call `destroy()` after each request. Likewise, do not manually instantiate a factory inside a method and forget to shut down its pool, event loop, or native connections.

| Phase | What Must Be Right |
|---|---|
| Configuration | Endpoints, credentials, topology, client options, and pools are finalized |
| Initialization/Startup | Factory and native resources become ready per lifecycle |
| Serving | Templates use the managed factory |
| Stop accepting work | Stop issuing new requests into resources about to close |
| Destruction | Close connections, pools/clients/resources under their respective ownership |

In `@Bean` examples, Spring invokes the necessary lifecycle callbacks; there is no need to habitually call `afterPropertiesSet()` inside the bean method. If creating objects outside the container, the creator assumes full lifecycle responsibility per that version's API.

### 7.2. Successful Startup Does Not Prove All Paths Are Healthy

Some connections are created or used on demand. A bean existing in the context does not mean every shard, replica, credential, or network path has been verified.

`PING` verifies part of the connectivity path, but does not prove every required command has matching ACLs, every Cluster node is reachable, or every read meets freshness expectations. Establish a verification plan based on the real workload.

## 8. Standalone, Sentinel, and Cluster Are Different Configurations

| Spring Configuration | Purpose |
|---|---|
| `RedisStandaloneConfiguration` | Standalone connection per corresponding settings |
| `RedisSentinelConfiguration` | Discovers primary via Sentinel and monitored master name |
| `RedisClusterConfiguration` | Bootstraps Redis Cluster topology and slot-based routing |
| `RedisStaticMasterReplicaConfiguration` | Describes fixed master/replica endpoints for supported capabilities |

Driver support and limitations are described in [Connection Modes 3.5](https://docs.spring.io/spring-data/redis/reference/3.5/redis/connection-modes.html).

Sentinel example at the environment configuration level:

```java
RedisSentinelConfiguration sentinel = new RedisSentinelConfiguration()
    .master("mymaster")
    .sentinel("127.0.0.1", 26379)
    .sentinel("127.0.0.1", 26380);

LettuceConnectionFactory factory =
    new LettuceConnectionFactory(sentinel, clientConfiguration);
```

This snippet constructs objects for a container-managed bean, not a factory ready for immediate use outside the lifecycle. Redis and Sentinel authentication must also be configured to match the environment.

Do not use `RedisStandaloneConfiguration` pointed arbitrarily at one Cluster node and expect multi-key commands or redirects to have the same semantics as a cluster-aware factory. Do not use logical databases other than 0 to partition data when Cluster topology does not support them.

Replica reads are also a distinct contract: read routing can offload the primary but may return stale data due to asynchronous replication. Do not enable `REPLICA_PREFERRED` globally just to cut latency without checking read-your-writes and business decisions.

## 9. Multiple Factories: Wire the Right Template

An application may use separate Redis instances for sessions and catalog data. In that case, use explicit bean names and qualifiers:

```java
@Bean("sessionRedis")
StringRedisTemplate sessionRedis(
        @Qualifier("sessionFactory") RedisConnectionFactory factory) {
    return new StringRedisTemplate(factory);
}

@Bean("catalogRedis")
StringRedisTemplate catalogRedis(
        @Qualifier("catalogFactory") RedisConnectionFactory factory) {
    return new StringRedisTemplate(factory);
}
```

This snippet assumes two factory beans are already configured and managed. Import the corresponding `Bean`, `Qualifier`, `StringRedisTemplate`, and `RedisConnectionFactory` types.

Consumers must also select the intended template:

```java
public CatalogService(@Qualifier("catalogRedis") StringRedisTemplate redis) {
    this.redis = redis;
}
```

`@Primary` can designate a default choice when appropriate, but it does not replace explicitly distinguishing separate data paths. With multiple factories, also check which factory cache managers, repositories, listeners, and health components use.

A dangerous mistake is configuring two factories correctly while all templates still receive the same default factory. Tests that only verify `GET`/`SET` succeeds may miss that data is going to the wrong cluster.

## 10. Transactions, Pipelining, and Native APIs Still Need Their Own Semantics

### 10.1. One Factory Does Not Make Multiple Operations Share a Session

Calling `multi`, writes, and `exec` across separate template calls without scoping the connection can behave contrary to expectations. Spring Data Redis provides `SessionCallback` when a scope sharing the same connection is needed.

By default, templates do not automatically join every Spring transaction. Enabling transaction support affects connection binding and execution timing, yet it still does not create an atomic distributed transaction between Redis and another database. See [Redis Transactions 3.5](https://docs.spring.io/spring-data/redis/reference/3.5/redis/transactions.html).

### 10.2. Pipelining Is Not a Transaction

Pipelining reduces wait time across multiple commands and collects results through the template/driver mechanism. It does not turn the group of commands into an atomic business operation. Cluster constraints and driver capabilities must be checked; see [Pipelining 3.5](https://docs.spring.io/spring-data/redis/reference/3.5/redis/pipelining.html).

### 10.3. Native APIs Increase Driver Coupling

`getNativeConnection()` is meant for situations requiring driver-specific capabilities. The returned object type and lifecycle can differ across adapters. Do not cast based on assumptions that all Lettuce or Jedis native connections share the same class.

When accessing native APIs, document the driver/version, ownership, and error handling. Do not simultaneously let the template manage resources while manually closing a shared native resource inside a callback.

## 11. Layer-by-Layer Diagnosis

| Symptom | Check First |
|---|---|
| Missing factory bean | Starter, client on classpath, auto-configuration conditions, manual beans |
| Multiple factories cannot be resolved | `@Qualifier`, `@Primary`, and injection points on each template |
| Property changes do not change endpoint | Does a manual factory bind properties? Which profile/environment is active? |
| Cannot inject reactive factory | Does the actual adapter support reactive in the version in use? |
| Pool exhausted | Where connections are held, leaks, blocking calls, or long-running transactions |
| Command timeout | Redis load, network, command queues, payloads, and callbacks—not just pool size |
| Written keys not readable | Right cluster/database? Do key serializers and read routing match? |
| Errors persist after failover | Topology configuration, node addresses, client refresh, and credentials |
| Threads/connections remain at shutdown | Ownership of factory/client/resources, lifecycle, and unstopped workloads |

Translating exceptions into Spring's `DataAccessException` hierarchy helps upper layers handle errors consistently, but preserve the root cause for diagnostics. Do not treat every `DataAccessException` as a transient error safe to retry.

A timeout on a write operation still leaves an indeterminate result: the server may have applied the write while the reply was lost. Spring's exception translation does not roll back the operation or make it idempotent.

## 12. Hands-On Practice and Completion Criteria

Perform the following against a dedicated test Redis environment:

1. Create a Boot application with the default starter. Identify the actual factory created and the template using it.
2. Write a String with a TTL using `StringRedisTemplate`, read it back, and inspect the key using an external tool.
3. Switch to Jedis via dependency/property configuration while keeping the service and serializers unchanged. Verify the data and TTL.
4. Add a manual factory bean and change Boot properties to observe which configuration takes effect. Then explicitly bind the intended configuration.
5. Configure two factories and two qualified templates, writing to two test environments/namespaces to verify proper routing.
6. With a small pool, generate controlled load to observe borrow waiting and rejections. Measure resource hold time before enlarging the pool.
7. Shut down the application and confirm owned resources are closed.
8. Explain why a singleton factory or template can be shared while a `RedisConnection` wrapper should not be shared across threads.

A complete configuration should be able to answer:

```text
Which factory is being created, by Boot or by manual code?
Which driver and version set are in use?
Which topology, endpoints, and permissions are effective?
Which template connects to which factory, and with what serializers?
How are normal, blocking, and transactional connections allocated?
Where are pool/queue/timeout limits enforced?
Who owns initialization, stopping, and destruction of resources?
```

Once these questions are clear, choosing between Lettuce and Jedis becomes a testable engineering decision. The factory is the bridge between Spring and the driver; correctness of data, resources, and execution flow must still be designed at the proper layer.
