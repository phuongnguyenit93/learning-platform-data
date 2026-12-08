# Connection Configuration in Spring Boot

Spring Boot can create Redis connection components from dependencies and application configuration. Spring Data Redis provides the connection factory, templates, and data-access APIs; the underlying Redis client is responsible for network communication, authentication, and connection routing.

Proper configuration requires more than a host and port. The application must choose the right topology, credentials, TLS, timeouts, resource scope, and readiness checks. This lesson moves from a local connection to a managed deployment configuration, while explaining when to keep auto-configuration and which signals help diagnose connection failures.

The property examples below use Spring Boot 3.2 as a concrete baseline, with the `spring.data.redis` namespace. When using a different Boot line, consult that line's configuration metadata and APIs; do not assume every example on the Internet uses the same prefix or property names.

## 1. Layers Involved in a Redis Command

A call to `StringRedisTemplate.opsForValue().get(key)` typically passes through:

```mermaid
flowchart LR
    S[Business Service] --> T[StringRedisTemplate or RedisTemplate]
    T --> F[RedisConnectionFactory]
    F --> C[Lettuce or Jedis]
    C --> N[Network, TLS, Authentication]
    N --> R[Redis Standalone, Sentinel, or Cluster]
```

Each layer has a distinct responsibility:

| Component | Responsibility |
|---|---|
| Spring Boot | Reads configuration and creates beans according to auto-configuration conditions |
| Spring Data Redis | Provides connection abstractions, templates, and data operations |
| RedisConnectionFactory | Supplies connections according to the client model and topology |
| Lettuce/Jedis | Sends commands, manages connections, and provides corresponding client behavior |
| Redis | Executes commands according to permissions, data types, and server topology |

Having the Spring Data Redis dependency does not mean Spring Boot automatically starts a Redis server. The endpoint must exist and be reachable from the application's runtime environment.

## 2. Adding Dependencies via Boot's Dependency Management

With Gradle in a project already using Spring Boot dependency management:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
}
```

With Maven in a project already using a suitable parent or BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
```

This starter typically brings Lettuce onto the dependency path of the corresponding default configuration. Do not manually pin different versions of Spring Data, Lettuce, and Netty without a reason and compatibility verification; Boot's BOM manages a compatible set of versions.

If Jedis is needed, a compatible Jedis dependency must be present and the appropriate client selected. Simply setting `client-type: jedis` when the required library is absent does not magically produce a Jedis client through configuration alone.

An application using reactive APIs also requires the corresponding components and execution model. Connecting to Redis successfully does not automatically make a synchronous call non-blocking.

## 3. Minimal Local Configuration with Explicit Timeouts

Example `application.yml`:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      host: 127.0.0.1
      port: 6379
      database: 0
      connect-timeout: 1s
      timeout: 500ms
```

Meaning:

- `client-type` selects the client implementation under supported conditions.
- `host` and `port` specify the Redis endpoint the application connects to.
- `database` selects the logical database on supported topologies; Redis Cluster uses database 0.
- `connect-timeout` bounds the connection establishment phase according to the client.
- `timeout` configures the deadline related to waiting on commands according to the corresponding mechanism.

The timeouts above are examples to illustrate intent, not values suitable for every workload. They do not automatically cover the entire HTTP deadline, executor wait time, or all pool wait times.

In Boot 2.x, many examples use the `spring.redis` namespace. With the Boot 3.2 baseline in this lesson, use `spring.data.redis`. A property placed in the wrong namespace may fail to configure the bean as intended, causing the application to silently fall back to different values without the deployer realizing it.

### 3.1. The Host Must Be Reachable from Where the Application Runs

`127.0.0.1` refers to the machine or network namespace of the Java process. Inside a container, that is usually the application container itself, not the host machine and not a separate Redis container.

In a containerized environment, use a service DNS name or hostname reachable from the application, such as the Redis service name configured in the deployment network. Do not use a server bind address like `0.0.0.0` as a normal client endpoint.

Connecting successfully from a terminal on a developer laptop does not prove the application pod shares the same DNS, routing, certificates, and access permissions.

## 4. Using StringRedisTemplate to Verify the Data Path

When auto-configuration matches and is not overridden by custom beans, Spring Boot can provide template beans for the application.

Example of a small service using String data:

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class DemoCache {
    private final StringRedisTemplate redis;

    public DemoCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void put(String id, String value) {
        redis.opsForValue().set(
                "demo:cache:" + id,
                value,
                Duration.ofMinutes(5));
    }

    public String get(String id) {
        return redis.opsForValue().get("demo:cache:" + id);
    }
}
```

`get` can return `null` when the key does not exist or has expired; that is not automatically a connection error. The application must distinguish a cache miss from a Redis access exception.

Using Strings during verification makes keys and values easier to inspect. A `RedisTemplate<String, SomeObject>` does not automatically choose JSON format just because it has the generic type `SomeObject`. The serializer is a separate configuration that must be explicitly defined and agreed upon.

Do not create a new `LettuceConnectionFactory`, pool, or `RedisClient` on every `get` or `put` call. Spring-managed templates and factories should have an application-level lifecycle.

## 5. Separating Environment Configuration and Secrets

A deployment configuration might live in `application-prod.yml`:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      host: ${REDIS_HOST}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      database: 0
      connect-timeout: 2s
      timeout: 1s
      ssl:
        enabled: true
```

This configuration assumes the endpoint requires ACL username/password and TLS. If the environment does not use one of those mechanisms, configure according to the actual contract rather than leaving required placeholders without values.

Here `REDIS_HOST` and `REDIS_PASSWORD` are variables explicitly referenced via placeholders. They can be supplied through process environment variables, platform secret mechanisms, or a project-managed configuration source.

Spring Boot also supports binding directly from environment variables following its naming rules, such as `SPRING_DATA_REDIS_HOST`. Distinguish between automatically mapped environment variables and variables you reference yourself in YAML.

A `.env` file does not automatically become a configuration source for every Spring Boot application. An IDE, container runtime, or custom loader might read it; verify the actual variable injection path rather than merely checking that the file exists.

### 5.1. Profiles and Effective Values

Activate the profile according to the chosen deployment method, such as the `SPRING_PROFILES_ACTIVE=prod` environment variable. Do not assume `application-prod.yml` is active just because it resides in the configuration directory.

Configuration sources have a precedence order. Environment variables or command-line arguments can override values in files. When diagnosing issues, determine the effective host, port, topology, and non-sensitive options; do not print the entire configuration containing passwords to logs.

Also avoid configuring a URL alongside individual host/port/credential fields without understanding the precedence rules of the active auto-configuration. A URI can contain multiple pieces of connection information and easily becomes a source of conflicts or leaks secrets if logged as a raw string.

## 6. ACLs and TLS Address Two Different Layers

Username/password authenticates an identity; ACLs restrict which commands and keys that identity is allowed to use. TLS protects the transport channel and verifies endpoints according to trust configuration.

A connection may:

- Complete the TCP handshake but fail authentication.
- Authenticate successfully but be rejected on a specific command or key pattern.
- Have valid credentials but fail the TLS handshake.
- Reach the right server but fail to trust the certificate or hostname.

Therefore, `WRONGPASS`, `NOPERM`, and handshake errors require different investigation paths. Do not "fix" TLS errors by disabling verification, and do not "fix" `NOPERM` by granting admin privileges to every application.

For TLS, the trust store, certificate chain, and hostname must match the Java environment. If special certificate mechanisms or client certificates are required, configure them according to the APIs and capabilities of the Boot and client versions in use.

Passwords must not appear in source code, custom exceptions, or metric labels. Also avoid logging URIs containing credentials. When rotating secrets, check how existing connections are re-authenticated or recreated; updating a configuration source does not guarantee every already-open socket immediately adopts the new credentials.

## 7. Choosing the Right Topology Before Tuning Pools

There are three common topologies:

| Topology | What the Application Needs to Know | Client Role |
|---|---|---|
| Standalone | The Redis endpoint serving data | Connects directly as configured |
| Sentinel | The master name and Sentinels for discovery | Discovers data endpoints and tracks failover |
| Cluster | A set of seed nodes and topology rules | Routes keys by slot and handles redirects |

Standalone host/port settings do not replace Sentinel or Cluster configuration. Likewise, pointing a standalone client at one Cluster endpoint does not give it full Cluster routing capabilities.

Use separate configurations or profiles per topology. Do not leave all three configuration styles active simultaneously and rely on assumptions about which one takes precedence.

### 7.1. Sentinel Example

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      database: 0
      connect-timeout: 2s
      timeout: 1s
      sentinel:
        master: commerce-master
        nodes:
          - sentinel-a.internal:26379
          - sentinel-b.internal:26379
          - sentinel-c.internal:26379
        username: ${REDIS_SENTINEL_USERNAME}
        password: ${REDIS_SENTINEL_PASSWORD}
```

The master name must match the name managed by Sentinel. Sentinel credentials and Redis data node credentials are two separate scopes; do not assume they are identical or that only one side needs authentication.

The data endpoints returned by Sentinel must be reachable from the application. Being able to reach Sentinel does not prove the application can reach the master. TLS configuration for Sentinel infrastructure and data nodes must also align with the deployment model and client capabilities.

### 7.2. Cluster Example

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      database: 0
      connect-timeout: 2s
      timeout: 1s
      cluster:
        nodes:
          - redis-a.internal:6379
          - redis-b.internal:6379
          - redis-c.internal:6379
        max-redirects: 5
      lettuce:
        cluster:
          refresh:
            adaptive: true
            period: 30s
```

Seed nodes are only entry points for topology discovery. The node addresses advertised within the Cluster must have valid DNS, routing, ports, and certificates from where Java runs.

Periodic and adaptive topology refreshes help the client pick up changes, but they also generate additional management activity. Example values should be evaluated against cluster size and failover requirements.

Cluster uses database 0. Multi-key commands must still obey hash-slot constraints; auto-configuration does not turn a `CROSSSLOT` operation into a valid distributed transaction.

## 8. Matching Timeouts to the Workload

The two basic configuration timeouts do not account for all waiting time:

```text
thread or executor wait
    + connection pool wait (when applicable)
    + connection establishment
    + command transmission and response wait
    + retry or reconnect
    + result processing
```

A request with an 800 ms deadline should not be allowed to wait two seconds on a pool before the command timeout even starts. The entire budget must be evaluated at the application level.

Workload characteristics also matter. Short cache commands may use a different deadline than an `XREADGROUP BLOCK` loop. If Redis is told to block waiting for data for two seconds while the client only allows 500 ms, the read loop can time out repeatedly even though the server is operating normally.

Reconnecting does not mean every in-flight command can be safely retried. A timeout after a write command can leave an unknown outcome; for `INCR`, job enqueueing, or business side effects, use idempotency or reconciliation rather than unconditional automatic retries.

## 9. Pooling Depends on the Client Model

Lettuce can share a single native connection across many normal commands. Pooling is useful on code paths that require dedicated resources, but it should not be enabled simply because the application is multithreaded.

Example Lettuce pool configuration when the required pool dependency is present:

```yaml
spring:
  data:
    redis:
      lettuce:
        pool:
          enabled: true
          max-active: 16
          max-idle: 8
          min-idle: 2
          max-wait: 100ms
```

For the corresponding model, include the Commons Pool 2 dependency via the project's dependency management:

```kotlin
implementation("org.apache.commons:commons-pool2")
```

The values above are illustrative only. Pool `max-active` is not automatically a global ceiling across every type of connection in the application. With a `LettuceConnectionFactory` using a shared native connection, normal commands and paths requiring dedicated connections consume resources differently.

Do not assume enabling pooling causes every `GET` to borrow its own socket. Understand the factory configuration and the Spring Data Redis execution path being used.

For blocking workloads or transactions, isolate resources and connection ownership appropriately. Set finite borrow timeouts, monitor waiter counts, and do not hold a connection across downstream calls that do not need Redis.

## 10. When to Declare a Custom Connection Factory?

Auto-configuration is appropriate when standard properties fully describe topology, credentials, TLS, and timeouts. Declaring a custom `RedisConnectionFactory` is an option when you genuinely need different control, such as multiple independent Redis instances or specialized client settings.

When you declare your own bean, auto-configuration conditions may back off and stop creating default beans. Properties under `spring.data.redis` will also not be applied automatically to Java objects you instantiate manually.

Before adding manual configuration, verify:

- Which beans are injected into the application and which ones auto-configuration skips.
- Where host, port, credentials, TLS, database, and timeouts are read from.
- Which topology the custom factory supports.
- Who closes the client and I/O resources on application shutdown.
- If multiple factories/templates exist, which bean is the default and where qualifiers are needed.

A common mistake is updating YAML properly while a manual `@Bean` still hard-codes `localhost:6379`. In that case, changing environment variables has no effect on the actual connection.

If only a small tweak is needed and the Boot version provides an appropriate customizer, using that mechanism can preserve the rest of auto-configuration. However, also check whether the customizer overrides other settings.

## 11. Verifying Connectivity and Defining Startup Policy

Creating the beans does not always prove Redis is ready for all operations. Some resources or connection paths may be established lazily, and a single successful `PING` does not verify all business permissions.

If Redis is a hard dependency and the application must not accept work before connecting, you can add an intentional startup check:

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

@Configuration(proxyBeanMethods = false)
public class RedisStartupCheck {
    @Bean
    ApplicationRunner verifyRedisConnection(StringRedisTemplate redis) {
        return args -> {
            String reply = redis.execute(
                    (RedisCallback<String>) connection -> connection.ping());
            if (!"PONG".equals(reply)) {
                throw new IllegalStateException("Redis connection is not ready");
            }
        };
    }
}
```

The callback lets Spring manage the connection through the template mechanism. Do not close the injected connection factory after the check.

This is a fail-startup policy, not a requirement for every application. If Redis is purely a cache with a designed fallback, refusing to start when the cache is temporarily unavailable may be inappropriate. Conversely, a service that depends on Redis to hold work items or coordinate state might reasonably refuse traffic when Redis is not ready.

`PING` verifies the basic command path. To verify key permissions and serializers, perform a read/write in an authorized test namespace with a clear lifecycle rather than touching arbitrary business data.

## 12. Health, Readiness, and Liveness

With Actuator and suitable configuration, the Redis health contributor can provide dependency signals. Distinguish between:

| Signal | Question |
|---|---|
| Liveness | Does the process need to be restarted to recover itself? |
| Readiness | Should this instance receive new work? |
| Redis Health | Is the Redis check path responding as tested? |

Do not blindly tie every Redis error to liveness. Mass-restarting pods cannot fix a Redis outage and may trigger a connection storm.

If Redis is a hard dependency, consider including Redis in the readiness group according to your Boot version's configuration. If it is an optional cache, readiness should accurately reflect the ability to serve with fallback.

Health checks do not replace per-command error handling. Between a successful check and the next request, the network or topology can still change. Monitor command timeouts, authentication errors, reconnects, pool wait times, and business latency.

## 13. Diagnosing by Error Category

| Symptom | What to Check |
|---|---|
| Connection refused | Endpoint, port, whether the server is listening, and route from the Java environment |
| Hostname resolution failure | DNS, service name, namespace, and network configuration |
| Connect timeout | Routing, firewall, wrong endpoint, or connection setup overload |
| TLS handshake failure | TLS mode, certificate chain, trust store, and hostname |
| WRONGPASS or NOAUTH | Scope-appropriate credentials, username, and effective secret source |
| NOPERM | ACL rules for required commands and key patterns |
| Command timeout | Deadlines, server load, network, client-side queuing, or blocking commands |
| Unexpected MOVED/ASK errors | Whether a Cluster-aware client is used and topology nodes are reachable |
| CROSSSLOT | Keys in a multi-key operation do not map to the same slot |
| Always connects to localhost despite YAML changes | Active profile, prefix, override sources, and manual beans |
| Connected properly but data looks binary | Key/value serializers, not just network configuration |

When comparing with command-line tools, run them from an environment with the same network reachability and authentication mechanism. A `redis-cli` on a developer laptop does not share the same conditions as a Java container in another network.

Avoid logging passwords during investigation. Instead, log the profile name, topology type, non-sensitive hostname, port, and error type. Only enable verbose client logging within the scope and duration necessary for diagnosis.

## 14. Lifecycle and Shutdown

Spring-managed factories, templates, and clients typically follow the container lifecycle. Services using them should not close the factory after each operation.

When the application manually creates extra clients, pools, or shared I/O resources, it must register proper cleanup and shutdown ordering. Resources created outside the container are not automatically known to Spring for disposal.

When stopping a service, stop accepting new work, halt task-submission loops, wait for in-flight tasks within a bounded timeout, and then close the required connection paths. With Streams, do not acknowledge unfinished work just for a "clean" shutdown; leave it in pending for the recovery path to handle.

During a rollout, both old and new pods may hold connections simultaneously. Total Redis connection capacity must accommodate that overlap, including blocking paths, subscriptions, topology checks, and per-node pools.

## 15. Configuration Verification Scenarios

A connection configuration should be verified through observable behavior:

1. The right profile is active and effective host/port match the target environment.
2. The application can read and write in an allowed namespace, not just `PING`.
3. A wrong password produces a clear authentication error rather than being swallowed and returned as a cache miss.
4. ACL permission failures are distinguished from network errors.
5. TLS validates a trusted certificate chain and valid hostname.
6. Temporary Redis downtime does not cause client counts and threads to grow unboundedly.
7. Timeouts fit within business deadlines and do not conflict with blocking commands.
8. Sentinel failover or Cluster topology shifts are handled by the client as expected.
9. A manually configured bean does not silently ignore deployment configuration.
10. Shutdown releases resources under their proper owners and preserves recovery paths for in-flight work.

Good connection configuration accurately describes the endpoint, topology, identity, transport, and wait bounds while keeping resource ownership clear. With that foundation in place, lessons on data structures, caching, transactions, and Streams can focus on business logic rather than being derailed by hard-to-trace connection failures.
