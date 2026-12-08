# Using Redis or Tair with Spring Data Redis on Alibaba Cloud

## 1. Context: Integrating a Redis-Compatible Cache into a Java Application

An online learning platform running Spring Boot on Alibaba Cloud has APIs for reading courses, shopping carts, leaderboards, session tokens, and learning progress. Authoritative data is stored in **RDS/PolarDB**; repeated read requests increase API p95/p99 latency and I/O pressure on the database. A caching layer using Redis or **Tair (Redis OSS-Compatible)** can reduce response times and help the system handle higher load.

However, Redis/Tair is not simply an out-of-process `Map<String,Object>`. Every design must answer: how long should a key's TTL be, who updates the cache when RDS changes, what happens when Tair fails over or massive cache misses occur, how to prevent user data from being accessed across tenants, and when **not to cache** because correctness matters more than a few milliseconds.

In the **Service Integration in Java** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson uses **Spring Boot 3.5, Spring Data Redis, Lettuce**, along with **Tair Redis-compatible** architectures on Alibaba Cloud. Examples target a Spring Boot application running on **ECS/ACK**, connecting over a **VPC** to a Tair managed instance, using **RAM/ACL, TLS, CloudMonitor, CloudDBA**, and cost controls. For new systems, always verify the product name, edition, engine version, and connection method in the Console; Alibaba Cloud documentation naming has evolved over time from **ApsaraDB for Redis** to **Tair (Redis OSS-Compatible)**.

### 1.1. What Will You Be Able to Do After This Lesson?

1. Distinguish **Redis OSS**, **Tair Redis-compatible managed service**, **Redis Open-Source Edition**, and **Tair Enterprise Edition** by compatibility, operations, and cost.
2. Choose an appropriate architecture: **standard/master–replica, cluster, read/write splitting**, and **proxy/direct connection mode**.
3. Configure **Spring Boot + Spring Data Redis + Lettuce** to connect to a VPC endpoint with properly configured account/ACL/TLS, timeouts, and pools.
4. Use `StringRedisTemplate` and `RedisTemplate` with **safe String/JSON serializers**; avoid Java native deserialization for untrusted data.
5. Use **Spring Cache** `@Cacheable`, `@CachePut`, `@CacheEvict`, and `RedisCacheManager` with per-data-type TTLs.
6. Understand **cache-aside, invalidation, TTL jitter, negative caching, single-flight, stale reads, and stampede/penetration/avalanche**.
7. Use `SET NX PX/EX` or `setIfAbsent(key, value, Duration)` and Lua compare-delete to build bounded **leases**; understand why a distributed lock alone does not guarantee business exactly-once semantics.
8. Distinguish Pub/Sub from Redis Streams and **ApsaraMQ** based on reliability requirements.
9. Inspect **Redis Cluster hash slots, CROSSSLOT, hot keys, big keys, memory eviction, failover**, and the differences between proxy and direct modes.
10. Build integration tests, load tests, dashboards/alerts, security procedures, disaster recovery, and FinOps practices.

**Key takeaway:** A cache needs a **consistency and failure contract**, while RDS/PolarDB is typically the authoritative business data source. Redis/Tair accelerates reads, but does not by default turn a cache into a transactional database safe for every kind of data.

## 2. Redis, Tair, and Spring Data Redis: Three Different Roles

| Component | Role | What You Need to Know |
| --- | --- | --- |
| **Redis OSS** | Redis engine and protocol (RESP), key–value, TTL, strings/hashes/lists/sets/zsets/streams | Features/commands depend on engine version |
| **Tair (Redis OSS-Compatible)** | Redis-compatible managed service by Alibaba Cloud, multi-architecture, monitoring, failover, and backup | Different editions/instance modes have different commands and limits |
| **Redis Open-Source Edition on Alibaba Cloud** | Managed instance running the Redis OSS engine | Many applications use standard Redis commands |
| **Tair Enterprise Edition** | Engine optimized for certain performance/capacity/feature workloads | TairHash/TairString/extended commands are not available out of the box in `RedisTemplate` |
| **Spring Data Redis** | Java abstraction for `RedisConnectionFactory`, `RedisTemplate`, cache/repositories/pubsub/streams | Not a database or managed Redis server |
| **Lettuce** | Redis Java client, synchronous/async/reactive, cluster topology awareness | Spring Boot 3.5 defaults to Lettuce in `spring-boot-starter-data-redis` |
| **Jedis** | Alternative Redis Java client | Requires pool/client configuration; has some differences from Lettuce in cluster mode |

### 2.1. Common Commands Are Compatible; Extensions Must Be Checked Separately

Applications using `GET`, `SET`, `EXPIRE`, `HSET`, `INCR`, and `ZADD` can often migrate from Redis OSS to Tair Redis-compatible by updating the appropriate endpoint and credentials. However, do **not** assume every command or feature works solely from the "Redis-compatible" name: `SELECT`, `EVAL`, multi-key operations, `SCAN`, transactions, pipelines, Streams, and Tair-specific modules have varying support depending on **architecture, proxy/direct, Redis version, and instance edition**.

For example, **TairHash**, which provides field-level TTL, is an extension in certain Tair versions, **not** standard behavior of `RedisTemplate.opsForHash()` on Redis OSS. If field-level TTL is required, check the instance's edition and API/command support before choosing it.

### 2.2. Why Use a Managed Service?

- Alibaba Cloud manages provisioning, replacement/failover within the scope of the instance architecture, monitoring, backups, and capacity changes.
- The Java application remains responsible for **network whitelists, authentication, serialization, TTL, source-of-truth, retries, circuit breakers, and business fallbacks**.
- Managed failover **does not mean zero errors or zero lost writes**; clients can experience reconnects, transient exceptions, or replication lag.

### 2.3. A Cache Is Different from an Authoritative Store

```text
RDS/PolarDB (authoritative source)
        |
        | read on cache miss; write business transaction
        v
Spring Boot Orders / Catalog
        |
        | GET/SET/DEL with TTL and key version
        v
Tair Redis-compatible (derived cache)
```

A `GET` cache miss must not be treated as "course does not exist" until the source has been queried (unless it is a marked negative-cache entry still within its TTL). When RDS data is updated, the cache must be **invalidated** or updated; if you only update Redis without committing to RDS, a cache eviction can make business data "disappear."

## 3. Choosing a Tair Architecture: Standard, Cluster, Read/Write Splitting

| Tair Architecture | Best Fit | Scalability | Java Requirements to Note |
| --- | --- | --- | --- |
| **Standard master–replica** | Small-to-medium workloads, single keyspace, simple requirements | Instance scale-up; master/replica failover | Connects to endpoint like standalone Redis |
| **Cluster + proxy mode** | High load and large datasets, letting proxy route shards automatically | Shards; proxy routing, HA per topology | App typically uses `RedisStandaloneConfiguration` with the **proxy endpoint** |
| **Cluster + direct connection mode** | Need to eliminate proxy hop, want client to understand Redis Cluster natively | Sharded data, per-node connections | App needs **RedisClusterConfiguration**, cluster-aware Lettuce/Jedis; MOVED/ASK/slot topology |
| **Read/write splitting** | Read-heavy workloads where read replicas help | Read throughput scales with replicas and edition | **Replication lag**; do not use replica reads for decisions requiring read-your-writes |

The Tair Console displays the mode corresponding to the architecture. Some **cloud-native clusters** only allow selecting **proxy or direct** at creation/clone time and **cannot switch modes directly while running**; classic clusters have separate procedures and conditions for enabling/disabling direct endpoints. **Do not assume you can click to switch modes without migration/cutover**.

### 3.1. What Is Proxy Mode?

The app connects to a single **proxy endpoint**. The proxy routes commands to the appropriate shard and can support features such as hotkey caching and failover. Its advantage is simpler client operations without needing a Redis Cluster client for many applications. The trade-off is proxy processing/network hop and different limits/costs compared to direct mode. **A proxy endpoint does not mean all multi-key cross-shard transactions become atomic**; you must check supported commands.

### 3.2. What Is Direct Connection Mode?

The client handles hash slots and redirects directly, bypassing the proxy hop. According to Tair documentation updated on 2026-02-27, **Lettuce 6.3.0.RELEASE+** is listed as a tested client for direct cluster connections; TCP keepalive and topology refresh require tuning. If the client does not support Redis Cluster, `MOVED`, `CROSSSLOT`, or shard-resolution errors can occur.

### 3.3. Read Replicas and Consistency

In read/write splitting, **replicas have replication lag**; a request right after a `SET` on the master may read a stale value from a replica. Do not rely on stale reads for **stock reservation, payment state, or login revocation** if the business requires immediate consistency. Catalog or analytics caches can tolerate lag when the contract explicitly documents `stale/checkedAt`.

### 3.4. How to Choose for Three Use Cases

- **Small product catalog cache:** standard or cluster proxy is sufficient, prioritizing simplicity and appropriate HA.
- **Flash sale with 1 million SKUs and heavy reads:** cluster proxy/direct based on measured p99, hot keys, shards, and client support; include an admission control layer.
- **Session/token revocation:** first define security consistency and the token model; do not rely on eventually consistent replicas for sensitive revocation decisions.

## 4. Preparing a Tair Managed Instance on Alibaba Cloud

### 4.1. Parameters to Retrieve from the Console

| Parameter | Source | Notes |
| --- | --- | --- |
| `instanceId`, Region, VPC/vSwitch, Zone | Tair instance details | Same VPC as ECS/ACK or approved VPC connectivity |
| **Connection endpoint** | Connection Information | Use the **DNS endpoint**; never hardcode a VIP/IP that can change during maintenance |
| **Port** | Connection Information | Typically 6379, but verify the actual port |
| Connection mode | Standard/Proxy/Direct | Determines `host/port` vs. Redis cluster topology |
| Account/ACL | Tair account management | Create a **custom account** scoped to application permissions |
| Password | Secret manager/secure configuration | Never write in plaintext inside Git/Kubernetes manifests |
| TLS enabled / CA chain | TLS settings | TLS is disabled by default on some instances; verify edition/mode support |
| Client IP whitelist | Tair security/whitelist | Actual source IPs/CIDRs from ECS/ACK; being in a VPC does not bypass the whitelist |
| Engine version/edition | Instance specifications | Confirm commands/RESP, Redis 5/6/7, extensions |
| CloudMonitor/CloudDBA | Monitoring/observability | QPS, hit rate, evictions, latency, big/hot keys |

### 4.2. Recommended Network Path

```mermaid
flowchart LR
    C["Browser / Mobile"] --> APIG["APIG / ALB TLS + auth"]
    APIG --> APP["Spring Boot Pods on ACK / ECS"]
    APP -->|"VPC endpoint:6379, ACL + TLS if enabled"| TAIR["Tair managed instance"]
    APP -->|"DB transaction"| DB[("RDS / PolarDB")]
    SEC["Secrets / RAM / Nacos Config"] -.-> APP
    MET["CloudMonitor / CloudDBA / SLS"] -.-> TAIR
```

Keep Tair on a VPC endpoint. **Do not** open a public endpoint or whitelist `0.0.0.0/0` as a quick fix. If the app is in another VPC, configure VPC connectivity/routing/PrivateLink/CEN according to the design while still configuring an appropriate IP allowlist.

### 4.3. Authentication and Username/Password

Tair Redis-compatible supports password-only, **username + password**, and certain password-free modes inside a VPC. **A dedicated username/password is the right choice for Production** for permissions and traceability. Older tool guides sometimes put `username:password` into the password field; with **Spring Boot/Spring Data Redis**, configure **two separate fields** `spring.data.redis.username` and `spring.data.redis.password` when the server/account actually supports ACL usernames. Do not mix them into the password field if the client issues a two-argument Redis `AUTH` command.

### 4.4. TLS and Certificates

According to Tair TLS documentation updated 07/2026, TLS must be enabled on the instance and **has restrictions by edition/architecture/mode**; some classic direct endpoints do not work with TLS. When TLS is enabled, download the CA chain provided by Alibaba Cloud, install it into a **truststore/SSL bundle** per policy, and verify both hostname and certificate chain. Do not use `disablePeerVerification` or `trustAll` in Production.

### 4.5. Step-by-Step Deployment Plan

1. Choose a Region close to the application and match multi-zone HA, topology/memory/quota needs.
2. Create the Tair or managed Redis instance in a **VPC** under an approved billing/account.
3. Create an application account with least-privilege permissions and store the secret in a secrets manager/vault.
4. Configure the client IP whitelist/SG/routing and test TCP reachability over the private network.
5. If TLS is needed and supported by the instance, enable it and configure the CA; verify any impact on direct/proxy endpoints.
6. Put the DNS endpoint/port/mode into application configuration; never commit secrets.
7. Test `PING`/GET/SET on a **dedicated lab key**; never run `FLUSHALL`/`KEYS *` on Production.
8. Enable CloudMonitor, a backup policy if storing data beyond pure cache, and alerts for memory/latency/connections.

## 5. Maven and Spring Boot 3.5: Connecting via Lettuce

### 5.1. Spring Boot Starter

With Spring Boot **3.5.x**, `spring-boot-starter-data-redis` brings in Spring Data Redis and **Lettuce**; there is no need to add both Jedis and Lettuce unless required. Let Spring Boot dependency management control versions, then pin organization-approved security patches.

```xml
<!-- Snippet from a Spring Boot project pom.xml, not a standalone POM -->
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-cache</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<!-- Only needed if you want Lettuce pooling -->
<dependency>
  <groupId>org.apache.commons</groupId>
  <artifactId>commons-pool2</artifactId>
</dependency>
<!-- Test example -->
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-test</artifactId>
  <scope>test</scope>
</dependency>
```

In production code, **do not mix Spring Boot 3.5 with starters meant for Boot 4** without checking compatibility. Spring Data Redis 3.5 corresponds to Boot 3.5; serializer and cache configuration APIs can change in a new major version.

### 5.2. Application YAML for Standard or Cluster **Proxy Endpoint**

```yaml
spring:
  application:
    name: catalog-api
  data:
    redis:
      client-type: lettuce
      host: ${TAIR_HOST:127.0.0.1}
      port: ${TAIR_PORT:6379}
      username: ${TAIR_USERNAME:}
      password: ${TAIR_PASSWORD:}
      database: 0
      connect-timeout: 2s
      timeout: 1s
      ssl:
        enabled: ${TAIR_TLS_ENABLED:false}
      lettuce:
        pool:
          enabled: true
          max-active: 16
          max-idle: 8
          min-idle: 1
          max-wait: 200ms
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

This is a **configuration example** for a local environment or Tair standard/proxy; `TAIR_HOST` and credentials must be injected from authorized secrets/config. Without a Micrometer Prometheus registry dependency, the `prometheus` endpoint may not appear; **do not** expose detailed `/actuator/health` or metrics publicly if they contain internal information.

**Timeouts:** `connect-timeout` governs connection establishment, while `timeout` governs response reads/commands according to client semantics. Keep them aligned with the overall API deadline; do not set `timeout=60s` when the frontend timeout is 2s. Pooling only takes effect when the application configuration actually uses pooled connections; Lettuce shares connections for many commands, so do not assume `max-active=16` means every HTTP request holds an exclusive connection.

### 5.3. Connecting in Cluster **Direct Mode**

When a Tair cluster is created in **direct connection mode**, use a Redis Cluster client/topology configuration:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      username: ${TAIR_USERNAME:}
      password: ${TAIR_PASSWORD:}
      connect-timeout: 2s
      timeout: 1s
      cluster:
        nodes:
          - ${TAIR_CLUSTER_SEED:redis-direct.example.invalid:6379}
        max-redirects: 5
      lettuce:
        cluster:
          refresh:
            adaptive: true
            period: 30s
```

This is an **alternative profile**, not used alongside the proxy profile's `spring.data.redis.host` in the same deployment. `TAIR_CLUSTER_SEED` is the real direct cluster DNS address provided by the Console; `example.invalid` is a placeholder. Boot configures **RedisClusterConfiguration** from `cluster.nodes`; when the client receives `MOVED/ASK`, Lettuce manages topology updates. All discovered node endpoints must be **reachable** from the VPC Pods; reachability to the seed endpoint alone is not enough.

**Do not set `spring.data.redis.database: 3`** to isolate tenants in Redis Cluster: the cluster protocol typically supports only DB 0 and does not allow `SELECT` like standalone mode. Some Tair proxies/editions have specific behaviors; choose **key prefixes + ACLs + cluster/instance isolation** instead of relying on logical databases as a security boundary.

### 5.4. TLS in Spring Boot

When the Tair instance supports and has TLS enabled:

```yaml
spring:
  data:
    redis:
      ssl:
        enabled: true
        # bundle: "tair-bundle"  # if a Spring Boot SSL bundle is configured
```

Spring Boot 3.5 supports `spring.data.redis.ssl.bundle` to load **custom trust material**. Deployment steps: retrieve the CA chain from the Console, manage the truststore as a protected secret, configure the SSL bundle in Boot 3.5 format (JKS/PEM), enable server TLS, and test handshake/hostname verification. **Never add `trustAll` or disable hostname verification** to bypass an invalid certificate. For classic direct clusters, verify TLS compatibility before making changes because some modes do not support TLS at the same time.

### 5.5. When Should You Write a Custom `RedisConnectionFactory`?

Prefer **Spring Boot auto-configuration** for 90% of use cases. Create a custom `LettuceConnectionFactory` when you need multiple Redis instances, custom routing, advanced topology/Netty options, special certificate handling, or client naming; if you define your own bean, **Boot auto-configuration may back off**, so ensure serializers, health/metrics, and the cache manager all share the intended factory.

## 6. `StringRedisTemplate` and `RedisTemplate`: Choosing the Right Abstraction

| Abstraction | When to Use | Notes |
| --- | --- | --- |
| `StringRedisTemplate` | Caching strings/JSON, counters, flags, lock tokens | Keys and values are Strings; easy to inspect via `redis-cli` |
| `RedisTemplate<K,V>` | Java-typed values, hashes, sets/zsets, typed operations | Must explicitly configure key/value/hash serializers |
| `ReactiveStringRedisTemplate` / `ReactiveRedisTemplate` | Reactive WebFlux pipelines | Do not block the event loop; proper connection adaptation |
| `RedisCacheManager` + Spring Cache | `@Cacheable` declarative result caching | Cache names, TTL, null policy, transaction awareness |
| Spring Data Redis Repository | `@RedisHash`, `@TimeToLive` Redis entities | Not a replacement for JPA/RDS; index/expiry events have specific semantics |
| `RedisMessageListenerContainer` | Pub/Sub notifications | No durable backlog |
| `StreamOperations` | Redis Streams, consumer groups, ACK | PEL/recovery/stream retention require operational management |

### 6.1. String CRUD with TTL

```java
package example.catalog;

import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

@Component
public class CatalogFlagStore {
    private final StringRedisTemplate redis;

    public CatalogFlagStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void putFeatureFlag(String tenantId, String flag, String value) {
        String key = "lab:flag:v1:" + tenantId + ":" + flag;
        redis.opsForValue().set(key, value, Duration.ofMinutes(10));
    }

    public String getFeatureFlag(String tenantId, String flag) {
        return redis.opsForValue().get(
            "lab:flag:v1:" + tenantId + ":" + flag);
    }

    public boolean removeFeatureFlag(String tenantId, String flag) {
        Boolean deleted = redis.delete(
            "lab:flag:v1:" + tenantId + ":" + flag);
        return Boolean.TRUE.equals(deleted);
    }
}
```

This snippet illustrates TTL operations and **does not yet include authentication, validation, or key-component encoding**; never put an unvalidated `tenantId` or flag directly from an untrusted client into a multi-tenant key. Production code should use a `KeyBuilder` that checks normalized identifiers, takes `tenantId` from a trusted security context, caps length to prevent key explosion, and enforces service-level authorization.

### 6.2. Common Operations with `RedisTemplate`

```java
// Assume StringRedisTemplate redis is injected by Spring.
redis.opsForValue().set("lab:product:v1:1001", "{\"name\":\"Java\"}",
    java.time.Duration.ofMinutes(5));

Long views = redis.opsForValue().increment("lab:course:views:1001");
redis.opsForHash().put("lab:user:summary:123", "level", "BEGINNER");
redis.opsForSet().add("lab:course:tags:1001", "JAVA", "CLOUD");
redis.opsForZSet().add("lab:leaderboard:daily", "user-123", 105.0);
Long ttlSeconds = redis.getExpire("lab:product:v1:1001",
    java.util.concurrent.TimeUnit.SECONDS);
```

`increment` **does not automatically set a TTL**, so daily/time-bounded counters must have an **expiry creation contract**; calling `EXPIRE` after `INCR` as two separate commands has a race condition if the process crashes in between. When atomic increment+expire is needed, use a Lua script or create-if-absent `SET` with TTL under a clear policy. Sorted sets work well for scores, but a **leaderboard** is not the authoritative source for reward points or money; use an authoritative DB ledger and rebuild when the cache is evicted.

### 6.3. Pipelines and Transactions Are Different

- **Pipeline:** batches multiple commands to reduce network round trips; **does not guarantee atomicity** like a transaction.
- **MULTI/EXEC:** groups commands with Redis protocol semantics, but is not a distributed ACID transaction alongside RDS; you must account for cluster hash slots.
- **Lua EVAL:** executes atomically on a single Redis server/shard where supported; slow scripts block the shard, and cluster multi-key scripts must target the same slot.
- **Spring `@Transactional`:** a DB transaction does not automatically fold Redis writes into the same RDS transaction; integrating Redis transaction support is a separate choice and does not create a 2PC distributed transaction across the two systems.

## 7. Serialization: Avoid Java Native Serialization for Untrusted Data

The Spring Data Redis 3.5 reference warns that **`RedisTemplate`/RedisCache can default to `JdkSerializationRedisSerializer`** for values; Java native deserialization of tampered payloads can lead to severe vulnerabilities when gadgets exist on the classpath. **Never pass untrusted Redis data into default Java object deserialization**. In real applications, prefer **String/JSON with an explicit schema and concrete target type**, or a versioned/allowlisted binary protocol.

### 7.1. String/JSON with `ObjectMapper` and a Concrete DTO

```java
package example.catalog;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Repository;

public record CourseView(String id, String title, long version) {}

@Repository
public class CourseCacheRepository {
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;

    public CourseCacheRepository(
        StringRedisTemplate redis, ObjectMapper mapper) {
        this.redis = redis;
        this.mapper = mapper;
    }

    public void save(CourseView course) throws JsonProcessingException {
        redis.opsForValue().set("lab:course:v1:" + course.id(),
            mapper.writeValueAsString(course), Duration.ofMinutes(5));
    }

    public CourseView find(String id) throws JsonProcessingException {
        String json = redis.opsForValue().get("lab:course:v1:" + id);
        return json == null ? null : mapper.readValue(json, CourseView.class);
    }
}
```

The goal is to deserialize strictly into `CourseView.class`, **without enabling Jackson default typing for type names read from Redis**. Top-level public types should live in their own Java files per Java compiler rules. For DTOs whose schema evolves, version the key namespace (`v1/v2`) or JSON `schemaVersion` and verify compatibility before rollout; if a corrupt payload is detected, evict **only that specific key** and reload from the source—never run `FLUSHALL`.

### 7.2. `RedisTemplate<String,CourseView>` with an Explicitly Typed Serializer

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration
class TypedRedisConfig {
    @Bean
    RedisTemplate<String, CourseView> courseRedisTemplate(
            RedisConnectionFactory factory, ObjectMapper mapper) {
        RedisTemplate<String, CourseView> template = new RedisTemplate<>();
        template.setConnectionFactory(factory);
        template.setKeySerializer(new StringRedisSerializer());
        template.setHashKeySerializer(new StringRedisSerializer());
        template.setValueSerializer(
            new Jackson2JsonRedisSerializer<>(mapper, CourseView.class));
        template.setHashValueSerializer(
            new Jackson2JsonRedisSerializer<>(mapper, CourseView.class));
        template.afterPropertiesSet();
        return template;
    }
}
```

The `new Jackson2JsonRedisSerializer<>(ObjectMapper, Class<T>)` API belongs to **Spring Data Redis 3.5.x**. When you have multiple DTO types or cache methods returning different classes, **a serializer typed to one DTO cannot deserialize all types**; create per-type templates/cache configs or use a JSON envelope codec with a schema/allowlisted type mapping, avoiding polymorphic class names from untrusted data.

### 7.3. Key Patterns and Namespaces

```text
app:env:tenant:domain:version:entity-id

catalog:prod:t-045:course:v2:1001
orders:stg:t-001:operation:v1:op-1007
analytics:prod:daily:leaderboard:v3:2026-11-29
```

Never put PII, email addresses, phone numbers, or full bearer tokens inside Redis keys because keys show up in logs, metrics, and key analysis tools. Namespaces help with versioning and prefix-based cleanup, but **do not replace isolation**; multi-tenant shared instances still require application-level authn/authz and Redis account/key-pattern ACLs as supported by the edition.

## 8. Spring Cache: `@Cacheable`, `@CacheEvict`, and `RedisCacheManager`

Spring Cache fits **cacheable RDS read methods**: the first call queries the source, and subsequent calls return from Tair within the TTL. It is an abstraction at the **Spring service boundary**, not a feature that automatically provides source-of-truth guarantees or consistency.

### 8.1. Configuring TTL, Typed JSON, and SCAN

```java
package example.catalog;

import java.time.Duration;
import java.util.Map;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.BatchStrategies;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.cache.RedisCacheWriter;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializationContext;
import org.springframework.data.redis.serializer.RedisSerializer;

@Configuration
@EnableCaching
public class CatalogCacheConfig {
    @Bean
    RedisCacheManager cacheManager(
            RedisConnectionFactory factory, ObjectMapper mapper) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(2))
                .disableCachingNullValues()
                .computePrefixWith(name -> "catalog:prod:v1:" + name + "::")
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair.fromSerializer(
                        RedisSerializer.string()));

        RedisCacheConfiguration courseViews = defaults
            .entryTtl(Duration.ofMinutes(5))
            .serializeValuesWith(
                RedisSerializationContext.SerializationPair.fromSerializer(
                    new Jackson2JsonRedisSerializer<>(
                        mapper, CourseView.class)));

        return RedisCacheManager.builder(
                RedisCacheWriter.nonLockingRedisCacheWriter(
                    factory, BatchStrategies.scan(1000)))
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(
                Map.of("courseViews", courseViews))
            .transactionAware()
            .enableStatistics()
            .build();
    }
}
```

This pattern uses Spring Data Redis 3.5. The `courseViews` cache stores **CourseView** typed JSON, whereas the default configuration above is only for String values. **Do not** use a single typed serializer for dozens of different DTOs; verify the name/type/schema of each cache. `BatchStrategies.scan(1000)` avoids the default `KEYS` command when clearing large caches, though Tair proxy/cluster modes have command restrictions; test on the actual edition. `@CacheEvict(allEntries=true)` remains an expensive operation with millions of keys: prefer evicting specific keys.

### 8.2. Service with Read Caching and Write Invalidation

```java
package example.catalog;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseService {
    private final CourseRepository source;

    public CourseService(CourseRepository source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "courseViews",
        key = "#tenantId + ':' + #courseId",
        unless = "#result == null"
    )
    public CourseView getCourse(String tenantId, String courseId) {
        // source queries RDS and always filters by the authenticated tenant.
        return source.loadView(tenantId, courseId);
    }

    @Transactional
    @CacheEvict(
        cacheNames = "courseViews",
        key = "#tenantId + ':' + #courseId"
    )
    public void rename(String tenantId, String courseId, String newTitle) {
        source.renameCourse(tenantId, courseId, newTitle);
        // CacheManager.transactionAware() defers eviction until after-commit
        // when a Spring transaction is active; this is not a distributed transaction.
    }
}
```

`CourseRepository` must be implemented and `CourseView` was defined in Section 7; this example is an **application fragment** and does not compile standalone. Because of Spring AOP, calling `this.getCourse(...)` within the same class can bypass `@Cacheable`. `transactionAware()` only coordinates cache operations relative to the Spring transaction; **it does not provide ACID across RDS and Redis**—a crash after DB commit and before eviction still leaves stale cache data until the TTL expires.

### 8.3. `@CachePut`, `sync=true`, and Null Policy

| Mechanism | Usage | Caveats |
| --- | --- | --- |
| `@Cacheable` | Read on miss; return cache on hit | Stale values between invalidations |
| `@CachePut` | Always invoke method and write result to cache | DB write and cache put do not share an atomic transaction |
| `@CacheEvict` | Delete entry after update | Commit ordering, key expressions, cross-Pod local cache |
| `sync=true` | Provider may synchronize loads per key | Not a distributed lock across ACK Pods by default |
| `unless="#result == null"` | Avoid storing null | May not combine validly with `sync=true` in some providers |

Spring Data Redis `RedisCacheManager` defaults to **non-locking `RedisCacheWriter`**, so multi-command operations such as `putIfAbsent` or clear can overlap. A locking writer exists, but locking can happen at the **cache level** rather than per entry, reducing throughput. For cross-Pod anti-stampede protection, design an explicit single-flight/lease mechanism when truly needed (Sections 12–13).

## 9. TTL, Cache Invalidation, and Data Freshness

### 9.1. TTL Does Not Automatically Synchronize Data with RDS

`SET key value EX 300` bounds how long an entry lives from the time it was written. If RDS changes one second later, the old entry can still be served for nearly 299 seconds unless evicted. Redis distinguishes `TTL key=-1` (exists with no expiry) from `TTL key=-2` (does not exist). Tair can also **evict keys earlier than their TTL** under memory pressure according to `maxmemory-policy`.

| Data | Reference Lab TTL | Invalidation / Staleness Policy |
| --- | --- | --- |
| Course metadata | 5 minutes | Evict after author edits |
| Displayed price/promotions | 30–60 seconds | Version/cache invalidation; checkout verifies source |
| Search recommendations | 5–15 minutes | Background refresh, eventual consistency |
| Negative-cache not-found | 10–30 seconds | Evict when entity is created |
| Session revocation | Per security policy | Do not allow stale authorization silently |
| Stock reservation | Do not treat cache as source of truth | RDS atomic transaction/stock ledger |
| Distributed lock lease | A few seconds with TTL | Fencing/idempotency, not a business transaction |

These are **illustrative values**, not Alibaba Cloud defaults. Choose them based on data volatility, business impact, cache memory, RDS cost, and p99 latency.

### 9.2. TTL Jitter to Avoid Cache Avalanche

If millions of keys are loaded around the same time and all expire after 300 seconds, RDS can suffer a massive wave of cache misses. Spread out the TTL:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

Duration base = Duration.ofMinutes(4);
int extra = ThreadLocalRandom.current().nextInt(0, 61);
Duration ttl = base.plusSeconds(extra); // 240..300 seconds
redis.opsForValue().set(key, json, ttl);
```

In this example, the **max TTL never exceeds 300 seconds**. If the business requires a minimum TTL of 300 seconds, choose `300..360s`, accepting a longer maximum staleness window. TTL jitter spreads out expirations, but **does not prevent every hot-key breakdown**.

### 9.3. TTL and TTI

Spring Data Redis supports TTI-like behavior (`enableTimeToIdle()`) when TTL is present, relying on appropriate access patterns and Redis command support; **plain `GET` reads may not reset the TTL**. Do not enable TTI if both `@Cacheable` and `RedisTemplate` code paths access the same key without aligned semantics. Check Tair command support for your edition/mode first.

### 9.4. Cache-Aside: Recommended Pattern for Read Models

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Course API
    participant C as Tair
    participant D as RDS
    U->>A: GET /courses/1001
    A->>C: GET catalog:...:1001
    alt Cache hit
        C-->>A: CourseView JSON
    else Cache miss
        C-->>A: nil
        A->>D: SELECT course
        D-->>A: CourseView
        A->>C: SET key JSON EX 300
    end
    A-->>U: DTO
```

**Write:** update RDS first, then evict the specific key after commit; the next read repopulates it. **Read:** query RDS only on cache miss, set TTL, and never turn a cache miss into `not found` without checking the source. A `null` result can be negative-cached with an explicit marker and short TTL once you confirm the entity does not exist.

### 9.5. Common Caching Patterns

| Pattern | Best Fit | Risks |
| --- | --- | --- |
| Cache-aside | Service explicitly coordinates reads and evictions | Stale window during DB updates |
| Read-through | Cache tier/proxy provides a loader | Not a built-in feature of a raw Tair endpoint |
| Write-through | Writes DB and cache in a controlled flow | Does not automatically provide distributed ACID |
| Write-behind | Deferred write to source | Lost writes if queue is not durable; never use for payments |
| Refresh-ahead | Hot data refreshed on schedule | Extra load and coordination |
| Stale-while-revalidate | Read-only data with an explicit stale SLA | Must expose timestamp/`max-stale` |

### 9.6. Post-Commit Eviction and Outbox

If you **invalidate before DB commit**, a concurrent reader can cache the old value and keep it until the TTL expires. If you **invalidate after commit**, the process can crash between the two steps. For stricter requirements, use a **transactional outbox** within the RDS write, emit `CourseUpdated(version=8)` through a broker (RocketMQ/SMQ), and have a consumer evict the exact keys—with retry/DLQ and version checks. **Even an outbox does not create an atomic RDS–Redis transaction**; reconciliation and TTLs are still required.

## 10. Cache Stampede, Penetration, and Avalanche

### 10.1. Three Distinct Failure Modes

| Failure Mode | Symptom | Example |
| --- | --- | --- |
| **Cache penetration** | Repeated requests for nonexistent keys always miss the cache and hit the DB | Bots querying many invalid course IDs |
| **Cache breakdown/stampede** | A hot key expires and many concurrent threads hit the DB simultaneously | Course `1001` during a livestream |
| **Cache avalanche** | Many keys expire or failover simultaneously, hitting the DB with a burst | 1 million keys all sharing a 300s TTL |

### 10.2. Mitigations

- **Negative caching:** cache a `NOT_FOUND` marker with a 10–30 second TTL after RDS confirms absence; never treat a DB timeout `null` as not-found. Evict immediately when a new entity is created.
- **Single-flight per key:** only one loader queries the DB on a miss while other callers wait briefly with a bounded queue/timeout; local single-flight only deduplicates within a single Pod.
- **Distributed lease:** a cache loader acquires a `SET key token NX PX` lease, loads from RDS, populates the cache, and releases with an ownership check; does not guarantee strict correctness if the lease expires mid-flight.
- **TTL jitter:** spread out expirations; combine with refresh-ahead for hot catalog entries.
- **Admission control:** rate-limit cache-miss QPS and apply a DB bulkhead so a Redis outage cannot exhaust RDS connections.
- **Stale-while-revalidate:** use only for data allowed to be stale, paired with `lastUpdatedAt/maxStale`.
- **Bloom filter:** can reduce invalid lookups over a relatively stable key set; must handle false positives and updates on entity additions/deletions.

### 10.3. Capacity Math When Cache Is Lost

```text
Read requests             = 10,000/s
Normal cache hit ratio    = 95%
Normal RDS reads          ≈ 500/s
Cache outage hit ratio    ≈ 0%
Potential RDS reads       ≈ 10,000/s (20x)
```

There is no reason to expect RDS to absorb **20x** load simply because the cache failed. When falling back to the DB, enforce a **DB limiter/circuit breaker** or return degraded `503` responses for excess requests; do not infinitely retry Redis and then blindly hammer RDS.

## 11. Race Conditions and Stale Data Control

### 11.1. Race: Stale Cache Value Written After Invalidation

```mermaid
sequenceDiagram
    participant R as Reader A
    participant C as Tair
    participant D as RDS
    participant W as Writer B
    R->>C: GET course:1001 (miss)
    C-->>R: nil
    R->>D: SELECT course (version 7)
    D-->>R: version 7
    W->>D: UPDATE course to version 8; COMMIT
    W->>C: DEL course:1001
    R->>C: SET course:1001 version 7, EX 300
    Note over C: Stale version 7 lives until TTL
```

This is **stale reinsertion**: even though eviction ran after commit, the reader read before the commit and wrote the cache **after eviction**. A TTL bounds the error window but does not eliminate the race. "Write DB then DEL cache" cannot be claimed to guarantee strong consistency.

### 11.2. Three Levels of Mitigation

1. **Eventual consistency with TTL:** tolerate a few seconds/minutes of staleness for catalog data, bounded by `maxStale`.
2. **Versioned keys:** store `course:v8:id` and reference the version in RDS or metadata; readers only accept the validated version and ignore stale entries. Requires extra lookup/version sync design.
3. **Conditional cache write/CAS:** after reading the DB, only write the cache if the current cached version is not newer than the candidate version; implement via Lua/transaction or shard-compatible synchronization. Source versions must be monotonic with clear concurrency rules.

**Never let Redis cache version numbers become the authoritative business ordering** when RDS is the source of truth. Versions must originate from the DB transaction/aggregate, as invalidation events can arrive out of order.

### 11.3. Read-Your-Writes and Payments/Stock

A user who just renamed a course expects to see the new title immediately; you can bypass the cache for the first request after a write or perform a DB read. For **payments, stock reservation, or session revocation**, staleness risks outweigh caching benefits: prefer the authoritative database or a proven security/consistency protocol; **never treat a cache hit as proof of a completed financial/inventory transaction**.

### 11.4. TTL and Keyspace Notifications Are Not an Event Journal

Redis `expired` notifications are not guaranteed to reach offline subscribers and are not a durable stream. Spring Data Redis Repositories may create **phantom copies** to support `RedisKeyExpiredEvent`, increasing storage and requiring notification configuration; events are lost if the app is down. Never rely on key expiration events as the **sole trigger** for refunds, order cancellations, or SLA-critical notifications.

## 12. Redis Cluster Hash Slots, CROSSSLOT, and Multi-Key Operations

### 12.1. How Keys Map to Shards

Redis Cluster partitions the keyspace into **16,384 hash slots**. Each key is mapped to a slot using CRC16 or the **hash tag** inside `{...}`. Keys in different slots can reside on different shards; multi-key commands or Lua scripts that need atomicity generally must target **the same slot**.

```text
orders:{order-1001}:status
orders:{order-1001}:items
orders:{order-1001}:lock
                  ^^^^^
                  shared hash tag -> same slot

orders:order-1001:status
orders:order-1002:status
  may live in different slots
```

A hash tag is a **locality tool**, not an isolation/security boundary. Putting **every key** under the same hash tag `{global}` forces the entire workload onto a single shard—creating a hot shard and defeating clustering. Only co-locate keys that genuinely belong in the same logical operation, such as a single order aggregate.

### 12.2. Handling `CROSSSLOT`

If `MGET keyA keyB`, `MULTI/EXEC`, or a script touches keys in different slots and the mode does not support special routing, you may get `CROSSSLOT Keys in request don't hash to the same slot`. Mitigations:

- Design shared hash tags **only when keys belong to one logical transaction**.
- For batch reads across slots, split into **per-key/per-slot reads** and aggregate in the application; **do not promise an atomic snapshot**.
- Do not switch to proxy mode just to "make CROSSSLOT disappear" without reading Tair command limitations; a proxy may route certain commands, but it does not provide cross-shard ACID.
- Check `SELECT` and database index support by mode: Redis Cluster generally uses DB 0 only.

### 12.3. Pipelining, SCAN, and Key Deletion

Pipelining reduces round trips for independent commands but does not make multi-shard execution atomic. `SCAN` iterates in batches, is **not a consistent snapshot**, and may return duplicates or skip entries while the keyspace mutates; avoid using it for business reconciliation. Avoid `KEYS *`, `FLUSHALL`, and `FLUSHDB` on production instances; they may be restricted or cause downtime. For version cleanup, rely on TTLs, key namespace rotation, or bounded background `SCAN` + `UNLINK` during approved windows.

### 12.4. Client Topology and Failover

For Lettuce direct cluster:

- Enable **adaptive/periodic topology refresh** and verify client version support.
- Monitor **MOVED/ASK redirects**, connection/reconnect failures, DNS TTLs, TCP keepalive, and node IP reachability.
- When Tair changes shards/master/endpoints, the client must refresh topology; never hardcode old VIPs.
- Do not blindly retry non-idempotent mutating commands after a network timeout: `INCR` may already have executed even though the response was lost.

## 13. Distributed Leases and Limits of Redis Locks

Some workloads want **a single worker to refresh** each hot key in the background or limit concurrent export jobs. Redis can provide a **TTL-bounded lease**, not a distributed transaction. Use `SET lockKey ownerToken NX PX expiry` or Spring `setIfAbsent(key, token, Duration)`; **never issue `SETNX` followed by `EXPIRE` as two separate commands** because a crash between them creates a lock that never expires.

### 13.1. Acquiring a Lease with Spring Data Redis

```java
package example.catalog;

import java.time.Duration;
import java.util.UUID;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisLease {
    private final StringRedisTemplate redis;
    public RedisLease(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public String tryAcquire(String key, Duration ttl) {
        if (ttl == null || ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        String token = UUID.randomUUID().toString();
        Boolean ok = redis.opsForValue().setIfAbsent(key, token, ttl);
        return Boolean.TRUE.equals(ok) ? token : null;
    }
}
```

`key` must be constructed by the application from trusted tenant/workload identifiers; never allow public clients to pick global lock keys. If Redis times out **after `SET NX` succeeded** but before the client receives the reply, the outcome is **UNKNOWN**; do not generate a new token and assume you acquired it. A local token can also be lost on exception paths; the lease expires on its own, so workflows must tolerate ownership loss.

### 13.2. Releasing Only Your Own Lease via Lua

```lua
-- KEYS[1] = lock key; ARGV[1] = owner token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
```

Never call `DEL lockKey` unconditionally: worker A could stall past the TTL, worker B acquires a new lease, and then A wakes up and deletes B's lock. Using Spring Data Redis:

```java
import java.util.List;
import org.springframework.data.redis.core.script.DefaultRedisScript;

private static final String RELEASE_LUA =
    "if redis.call('GET', KEYS[1]) == ARGV[1] " +
    "then return redis.call('DEL', KEYS[1]) else return 0 end";

DefaultRedisScript<Long> script = new DefaultRedisScript<>();
script.setScriptText(RELEASE_LUA);
script.setResultType(Long.class);
Long removed = redis.execute(script, List.of(lockKey), ownerToken);
// 1 = removed own lease; 0 = not owner/already expired.
```

This snippet assumes `redis`, `lockKey`, and `ownerToken` exist inside an authorized service, not a standalone Java file. Single-key scripts are safer than cross-slot scripts; multi-key scripts must map to the same Redis Cluster slot and be supported by the Tair edition. Redis Lua executes atomically on the shard, **not atomically across RDS or external APIs**.

### 13.3. Lease Expiry While Running: Duplicate Writes Can Still Happen

```text
A acquired lease (ttl 5s), started writing RDS, and hit an 8s GC pause.
A's lease expired; B acquired the same key and started processing.
A resumed after GC and still wrote to RDS despite no longer holding the lease.
```

A **fencing token** is a monotonically increasing number from a trusted source, checked by the target resource: e.g., `UPDATE ... WHERE version < incoming_fence` (or an equivalent rule), rejecting stale worker A. A random UUID owner token in a Redis lease **is not a fencing counter**; when business exactly-once matters, rely on **RDS unique constraints/idempotency ledgers**, version checks, and a transactional outbox. Never claim "a Redis lock prevents double-charging."

### 13.4. Do Not Overuse Locks

If you only want to prevent 20 Pods from redundantly loading one catalog item, local single-flight + TTL jitter/cache refresh may suffice; a distributed lock adds round trips, contention, and failover complexity. When coordination spans regions or affects financial state, evaluate stronger mechanisms (DB lease with fencing, single-consumer-per-key queues) rather than a simple Redis `SETNX`.

## 14. Redis Data Structures, Pub/Sub, Streams, and Choosing ApsaraMQ

### 14.1. Choosing a Data Structure

| Data Structure | Spring Data Redis API | Use Case |
| --- | --- | --- |
| String | `opsForValue()` | JSON cache, counters, flags, leases |
| Hash | `opsForHash()` | Small object properties, per-field updates |
| Set | `opsForSet()` | Tag membership, distinct active IDs |
| Sorted Set | `opsForZSet()` | Leaderboards, score-based scheduling |
| List | `opsForList()` | Simple single-key queue when justified |
| Stream | `opsForStream()` | Append log with consumer groups / Pending Entries List |
| Bitmaps/HyperLogLog | `opsForValue()`/specialized operations | Compact counters/membership, with distinct error/semantics |

Avoid creating **big hashes/zsets** containing millions of members under one key; shard CPU and network will skew heavily. Tair documentation specifies limits and optimizations per data type; use paging, per-entity partitioning, and size budgets.

### 14.2. Pub/Sub Has No Backlog

```java
// StringRedisTemplate redis
redis.convertAndSend("lab:catalog:changed", "course:1001:v8");
```

Subscribers can use `RedisMessageListenerContainer`. Redis Pub/Sub pushes events only to **currently connected subscribers** and keeps no backlog for offline consumers; during a disconnect, messages are **lost** for that subscriber. Use it for **cache invalidation hints** or ephemeral notifications that can be reconciled, **never as the sole event journal** for payments or orders.

### 14.3. Redis Streams Have Consumer Groups and a Pending List

Redis Streams retain records up to configured trimming/retention limits. `XREADGROUP` serves consumer groups, and unacknowledged records sit in the **Pending Entries List (PEL)**; recovering from a consumer crash requires claiming/reprocessing pending entries rather than only reading `>`. `XACK` should normally happen after business commit; duplicate processing is still possible.

Spring Data Redis example:

```java
// redis: StringRedisTemplate or RedisTemplate with appropriate String codecs.
import java.util.Map;
import org.springframework.data.redis.connection.stream.MapRecord;

MapRecord<String, String, String> record =
    org.springframework.data.redis.connection.stream.StreamRecords
        .newRecord()
        .in("lab:course:events")
        .ofMap(Map.of("eventId", "evt-1001-v8",
                     "type", "CourseUpdated"));
redis.opsForStream().add(record);
```

This is a producer fragment; consumers must initialize the group cleanly, use `ReadOffset.lastConsumed()`, enforce idempotent effects, ACK, and monitor PEL/lag. Verify Tair cluster/command support for Streams and your integration mode per instance. If an event flow involves **multiple services, retries/DLQ, and retention governance**, ApsaraMQ for RocketMQ/Kafka/SMQ is usually a better fit than building full stream governance on Redis.

## 15. Handling Timeouts, Failover, and Safe Fallbacks

Redis is a **remote dependency**, not an in-JVM collection. An application on ACK can hit `RedisConnectionFailureException`, command timeouts, `MOVED`/topology changes, `WRONGPASS`, `NOPERM`, `OOM command not allowed`, or `CROSSSLOT`.

| Symptom | Common Causes | Response |
| --- | --- | --- |
| Connection refused/timeout | VPC, whitelist, SG, endpoint, maintenance | Check network, bounded reconnect/retry |
| DNS lookup failed | Wrong endpoint or resolver | Check DNS/VPC; use Console hostname instead of VIP |
| `WRONGPASS`/`NOAUTH` | Wrong username/password or secret rotation mismatch | Stop infinite retries; fix credentials |
| `NOPERM` | ACL missing key/command permission | Grant least privilege for the account's use case |
| TLS handshake error | Incompatible CA/hostname/mode | Fix truststore/certificate; never `trustAll` |
| `MOVED`/`ASK` | Direct cluster topology changed | Cluster-aware Lettuce, topology refresh |
| `CROSSSLOT` | Multi-key command across hash slots | Proper aggregate hash tags or split commands |
| `READONLY` | Writing to replica / master switchover | Refresh topology; retry only when safe |
| `OOM`/evictions | Memory limit, eviction policy, big keys | Measure usage/policy; tune capacity/TTL/key design |
| Slow command | Big key, hot shard, Lua, network | Slow log/CloudDBA, optimize workload |
| `SerializationException` | Mismatched JSON schema/DTO | Handle validation / evict exact key if safe and reload source |

### 15.1. Fail-Open or Fail-Closed?

- **Catalog metadata:** on Tair failure, read from RDS **through a rate limiter** or return a stale result with a timestamp if allowed by the business.
- **Recommendations:** return a limited or empty list with `degraded=true`.
- **Session/token revocation:** failing open can be a **security bypass**; fall back to authoritative checks per policy.
- **Stock reservation/payment:** never interpret a Redis cache miss or timeout as stock availability or payment success; verify the RDS ledger.
- **Distributed lease:** if acquisition fails, **do not run the job** that requires exclusivity.

### 15.2. Never Blindly Retry `INCR` or `LPUSH`

After a timeout, the Redis server may already have executed `INCR` or `ZINCRBY` while the response was lost. Retrying creates a **second side effect**. `GET` can usually use bounded retries; `SET sameValue` is idempotent on value but **resets TTL**; retrying `PUBLISH` can send duplicate notifications. For money/points workflows, use an **event ID + RDS unique ledger/conditional writes** instead of treating Redis atomic increments as end-to-end exactly-once guarantees.

### 15.3. Circuit Breakers and Fallbacks Must Protect RDS

During a Redis outage, letting 20 Pods fall back to the DB without limits triggers a cache avalanche straight into RDS. Apply a DB bulkhead/concurrency cap, bounded timeouts, a circuit breaker, and graceful response degradation. Do not stack `Lettuce reconnect`, Spring Retry, Resilience4j, and client retries into infinite loops. Returning `503` for noncritical workloads when RDS is near overload is safer than faking success on Redis timeouts.

## 16. CloudMonitor/CloudDBA and Application Metrics

| Metric | Layer | When Abnormal |
| --- | --- | --- |
| Cache hit/miss ratio | Spring Cache/app | High miss rate drives up RDS QPS |
| Redis/Tair QPS per instance/shard | Managed Tair metrics | Hot traffic, quota/capacity saturation |
| Redis GET/SET p95/p99 | Lettuce/ARMS | Network/slow commands/GC |
| Used memory/utilization | Tair node/shard | Evictions/OOM, uneven shards |
| `evicted_keys`, `expired_keys` | Tair | Premature evictions before TTL or avalanche |
| Active connections/denied connections | Client/Tair | Connection storms, pool/limit saturation |
| Command error/timeout/redirect count | App/Lettuce | ACL/CROSSSLOT/failover |
| In/out bandwidth | Managed instance | Large payloads/network bottleneck |
| Hot keys, big keys | CloudDBA | Shard skew, blocking `HGETALL` |
| Replica replication lag | Tair read splitting | Stale reads / read-your-writes violations |
| Slow logs/CPU/IO | Tair | Heavy scripts/commands or memory churn |
| RDS CPU/IO/connections | Authoritative DB | Stampede during cache misses |
| Business stale data | Application audit | Missed invalidation/version bug |
| Instance cost/backup/storage | Billing | Overprovisioning/expensive tier |

Metric names in this table are **conceptual**, not necessarily verbatim CloudMonitor/Micrometer names. Spring Data Redis `RedisCacheManager.enableStatistics()` reports local hits/misses when enabled, not cluster-wide hit rates across all ACK Pods. In SLS/ARMS/OpenTelemetry, use **low-cardinality** labels (`service,command,cacheName,region,result`), never raw customer IDs, Redis keys, or payloads.

### 16.1. Using CloudDBA to Find Big/Hot Keys

Tair provides **Top Key Statistics**, **Real-time Key Statistics**, and **Offline Full Key Analysis** with availability depending on edition/instance. A single hot key receiving 100,000 requests/s can overload one shard even when the cluster has ample free RAM. Big hashes/zsets can spike CPU on `HGETALL`/deletion or saturate bandwidth. Inspect command footprints, member counts/sizes, shard skew, and slow logs rather than blindly adding RAM.

### 16.2. Actionable Alerts

- Warning when memory stays >70–80% or grows rapidly; tune thresholds per edition and eviction policy.
- Critical when `evicted_keys` rises alongside falling cache hit ratio and rising RDS QPS.
- Redis GET p99 exceeds SLO budget, or persistent connection/reconnect failures for 5 minutes.
- `WRONGPASS`/`NOPERM`/`CROSSSLOT` appears after a rollout; investigate config immediately.
- Session/tenant isolation errors or stale stock/payment state → **correctness incident**, not just a "cache miss."

Thresholds are **examples**, not Alibaba Cloud defaults. Record the incident UTC timeline, masked Tair instance ID, endpoint mode, relevant Request IDs/traces, key prefix/category, and release versions; never log raw Redis URIs containing passwords.

## 17. VPC Security, TLS, ACLs, and Multi-Tenancy

| Layer | Do | Do Not |
| --- | --- | --- |
| VPC/SG/Whitelist | Allow only exact private ECS/ACK source CIDRs | Open public endpoints or `0.0.0.0/0` |
| TLS | CA bundle and hostname verification when supported by edition | `trustAll`/disable peer checks |
| Authentication | Custom Redis account/password with rotation | Hardcode root passwords in Git |
| Authorization | Redis ACL/key patterns or separate instances | Share one admin account across all services |
| Control plane | Least-privilege RAM for Tair Console/OpenAPI | Allow app runtime to edit whitelists/whole instance |
| Secrets | Secret Manager/K8s encrypted secrets/approved injection | Print `redis://user:pass@host` in logs |
| Multi-tenant | Tenant key prefix from trusted security context | Trust raw unauthenticated `tenantId` from clients |
| Serialization | Typed DTO/JSON validation and size limits | Untrusted Java native deserialization |
| Observability | Mask PII, set appropriate TTL/retention | Log raw emails/tokens/session payloads |
| Backup | Tight download/restore permissions and encryption | Expose public backups or freely copy prod snapshots to lab |

**RAM** governs who manages the managed Tair instance (control plane); **Redis ACLs/accounts** govern which commands and keys an application connection can touch (data plane). A well-scoped RAM role does not replace Redis authentication. When using password-free VPC access, network isolation and application-layer identity controls become even more critical.

### 17.1. TLS Must Also Be Enabled on the Server

Enable TLS in the Tair Console **when supported by the architecture/edition**, download the proper CA, configure the SSL bundle in Spring Boot, and verify certificate hostnames. Some classic direct modes are incompatible with TLS; check your mode before enabling to avoid outages. Reuse connections to amortize TLS handshake overhead; never create a `RedisClient` per HTTP request.

### 17.2. Secret Rotation

Check whether your account type and policy support overlapping credentials. During password rotation, apps may keep existing connections alive and fail only on reconnect; perform a staged/canary rollout with a rollback plan. Never log old/new secrets or hardcode Redis URIs in public ConfigMaps.

### 17.3. Sensitive Data and Deletion

Do not cache full access tokens, OTP secrets, or unnecessary PII. For sessions, enforce TTLs, revocation policies, and proper encryption/access controls; cache eviction of a session key is **not** an auditable security revocation event. When deleting personal data, inspect cache keys, replicas, backup/archive retention, and restore procedures so deleted user data is not resurrected.

## 18. Failover, Backup, and Disaster Recovery

### 18.1. HA Does Not Mean Zero Lost Writes

Tair master–replica, cluster, and multi-zone options handle failover according to topology, yet clients can still experience timeouts/reconnects, replication lag, or **unknown write outcomes**. For pure caches, RDS/PolarDB is the source for rebuilding. When Tair holds near-authoritative data, define explicit **RPO/RTO and persistence requirements** rather than assuming managed Redis is infinitely durable.

### 18.2. RDB, AOF, and PITR

According to 2026 Tair documentation, **RDB snapshots** provide periodic backups (instance-dependent, default policies often daily); **AOF** logs writes to narrow the data loss window compared to snapshot-only backups, though not zero-loss by default; **PITR/Tair-Binlog** exists in certain Tair Enterprise editions/modes rather than universally. Retention, restore targets, and key-level recovery vary by edition; verify instance class and Console capabilities before relying on them.

### 18.3. For Pure Caches, Rebuilding Is Often Safer Than Restoring

Restoring an old snapshot can reintroduce **expired prices, permissions, or revoked sessions**. For derived catalog caches, teams typically prefer **key namespace rotation + gradual warmup from RDS** over restoring outdated cache snapshots. If data such as Streams or leases must be preserved, design dedicated source journals and test restore compatibility.

### 18.4. Recovery Drill

1. Confirm RPO/RTO and data classification (derived cache / authoritative / ephemeral queue).
2. Verify backup policy/retention/edition/TLS/ACL and cutover plan.
3. Restore into a **lab/new instance**; never overwrite Production casually.
4. Inspect keys, TTLs, serializer versions, instance endpoints, and permissions.
5. Canary application reconnects and measure hit ratio, p99, and RDS fallback QPS.
6. Enable gradual warmup/rollout while retaining rollback and cleanup per policy.

**Multi-zone is not multi-region**: if an entire Region becomes unavailable, you need a DR plan covering the authoritative data source, routing, replication, and conflict resolution; never assume `RedisTemplate` replicates across Regions automatically.

## 19. Performance Tuning: Pools, Payloads, Key Distribution

### 19.1. Connection Budget

```text
Connections to Tair ≈
   (per-Pod effective connections × Pods)
 + other service connections
 + operator/monitoring clients
```

For example, 40 Pods × 16 connections = **640** from one Deployment alone. With **direct cluster**, clients open connections to multiple shards, so totals can be higher. Monitor server-side connection limits, `max-wait`, and pool utilization. Lettuce shares connections for many non-blocking operations; `max-active` is not the maximum concurrent HTTP requests an app can serve.

### 19.2. Big Keys and Payloads

Avoid caching raw images/videos; store the **OSS object key** and metadata in Redis. Split large hashes/zsets by page, entity, or time window. Commands such as `HGETALL`, `SMEMBERS`, and `LRANGE 0 -1` on huge keys spike latency and network traffic; prefer paging or bounded ranges. When deleting large keys, `UNLINK` can be safer than `DEL` if supported by the engine/mode; check docs and quotas.

### 19.3. Pipelining and Topology

Pipelining cuts network round trips for independent commands but **is not a transaction**. In Redis Cluster direct mode, group commands by slot/shard or issue individual calls; never promise an atomic snapshot across shards. Keep Lua scripts short; a long script blocks the shard. Restrict `KEYS` and full-instance `SCAN` in Production.

### 19.4. Measure Before Scaling Up

When Redis p99 rises, examine: (1) client pool wait/timeouts/TLS; (2) hot/big keys, skew, CPU/memory/evictions; (3) RDS latency on misses; (4) serialization payload size/network; (5) shard count/topology. Only then decide whether to scale up Tair or switch between cluster/direct based on benchmarks and operational cost; never extrapolate raw local Redis benchmark numbers directly onto Tair over VPC+proxy+TLS.

## 20. FinOps: Choosing Edition, TTL, and Sizing for Your Workload

### 20.1. Managed Tair/Redis Editions Differ Beyond RAM

Tair Redis-compatible includes options such as **Redis Open-Source Edition**, **Tair DRAM**, **persistent memory-optimized**, and **ESSD/SSD-based**, varying by Region, edition, and product lineup. DRAM offers lower latency and higher performance for certain workloads; persistent memory/disk tiers target different **capacity/cost/durability** trade-offs. Never assume every instance shares the same `maxmemory-policy`: Tair documentation (03/2026) notes:

- Redis Open-Source Edition and some **Tair DRAM** instances default to `volatile-lru`.
- **Tair persistent memory-optimized** may default to `noeviction`.
- Some **ESSD/SSD-based** tiers do not support data eviction the way DRAM does.

This directly impacts application behavior: pure caches can tolerate eviction when full, whereas preserved data must **fail writes gracefully** or scale capacity. **Do not assume** `volatile-lru` everywhere and **never treat eviction as a guaranteed deletion mechanism**. Check `maxmemory-policy`, supported commands, and service limits on your actual instance.

### 20.2. Estimating Memory Footprint

Suppose an application caches **2 million course summaries**, averaging **1 KiB** JSON payloads and ~**80-byte** keys:

```text
Raw JSON payload ≈ 2,000,000 × 1 KiB ≈ 1.91 GiB
Key bytes        ≈ 2,000,000 × 80 B  ≈ 0.15 GiB
Raw total        ≈ 2.06 GiB (excluding Redis object/hash/allocator overhead)
```

**2.06 GiB is not the recommended instance size.** Account for Redis metadata, allocator fragmentation, replication/snapshot buffers, connection memory, hot/cold skew, TTL/expiry behavior, growth, and failover headroom. In cluster sharding, key skew can fill one shard before overall memory looks full. Measure `MEMORY USAGE` on sample keys in lab (if permitted) and extrapolate with a safety factor and active monitoring.

### 20.3. Cache Hit Ratio and DB Cost Savings

```text
Inbound reads:         20,000/s
Hit ratio:             95%
Expected source reads: 20,000 × 5% = 1,000/s

If hit ratio drops to 70%:
Source reads:          20,000 × 30% = 6,000/s
```

DB reads jump **6x** even while user traffic stays flat. That is why alerts must watch **miss rate and RDS QPS**, not only Tair memory. Hit ratio can drop when reducing TTLs, changing prefixes/schemas, deploying new versions, or during Tair failovers/evictions.

### 20.4. Billing Line Items to Separate

| Line Item | Impact | Optimization |
| --- | --- | --- |
| Instance/spec/edition | Memory, throughput, proxy/shard, HA | Size for p99, eviction rate, and growth |
| Cluster shards/replicas | Capacity and failover | Do not add shards if one hot key stays on one slot |
| Persistence/backup/PITR | Storage and recovery | Protect data that requires it; avoid redundant backups |
| VPC/public/cross-region traffic | Networking/egress | Co-locate in same Region/VPC per data residency |
| Application ACK/ECS instances | Connection pools/CPU/serialization | Shared Lettuce client, bounded pools |
| RDS/PolarDB fallback traffic | Cache miss/incident cost | TTLs, warmup, and DB admission control |
| CloudMonitor/SLS/ARMS | Metrics/traces/log retention | Low-cardinality tags, sampling/redaction |
| App engineering/operations | Rule tuning, failover, rebuilds | Runbooks, tests, change control |

Pricing depends on **Region, edition, features, replica/backup counts, and billing model**; do not hardcode fixed USD assumptions. For pay-as-you-go labs, set **budget alerts** and maintain a cleanup checklist. Measure representative workloads and headroom before committing to reserved instances or long-term subscriptions.

### 20.5. Cost per Successful Business Operation

A cheap Redis cluster where 5% of cache writes hit OOM can overload RDS and lose revenue. Conversely, a massive DRAM cluster cannot fix an **application key leak** or missing TTLs. Evaluate **total cost per successfully completed business operation**, alongside p95/p99 latency, failure recovery, and operational effort—not just cost per GiB.

## 21. Troubleshooting and Practical Runbooks

### 21.1. Decision Tree

```mermaid
flowchart TD
    START["Java application Redis failure"] --> A{"Can reach VPC endpoint?"}
    A -->|No| NET["Check VPC, SG, whitelist, DNS, TLS, port"]
    A -->|Yes| B{"Authentication/ACL OK?"}
    B -->|No| AUTH["Check username/password/account ACL, secret rotation"]
    B -->|Yes| C{"Correct cluster mode?"}
    C -->|No| MODE["Proxy=standalone, Direct=cluster; topology/slot"]
    C -->|Yes| D{"Latency or wrong data?"}
    D -->|Latency| PERF["Hot/big keys, pool, memory, slow logs"]
    D -->|Wrong data| DATA["TTL, stale race, serializers, source vs cache versions"]
    PERF --> FIX["Canary fix + load test + metrics"]
    DATA --> FIX
    FIX --> AUDIT["Document incident, rollback, cleanup"]
```

### 21.2. Quick Reference Table

| Symptom | Where to Check | Remediation |
| --- | --- | --- |
| Spring Boot startup Redis connection fails | Host/port, Tair allowlist, VPC route | Do not open to Internet; fix source CIDR/endpoint |
| Local Redis works, Tair does not | Private endpoint unreachable from laptop | Bastion/VPN/approved tunnel; no permanent public access |
| `WRONGPASS` with custom account | Separate username/password vs legacy format | Match account type, AUTH format, and client config |
| TLS `certificate_unknown` | CA/truststore, hostname/SNI | Download proper chain, configure SSL bundle |
| Direct cluster returns `MOVED` | App using standalone connection factory | Use `spring.data.redis.cluster.nodes`, topology refresh |
| Proxy endpoint configured as cluster | Client trying to fetch cluster topology from proxy | Switch to standalone profile for proxy |
| `CROSSSLOT` in MGET/script | Keys map to different slots | Use aggregate hash tag or split batch |
| Redis `OOM` despite low total cluster RAM | Hot shard, big keys, maxmemory policy | Per-shard metrics, reshard/key redesign |
| `@Cacheable` always misses | Self-invocation, prefix/key mismatches | Check Spring proxy, SpEL, serializer, cache name |
| `ClassCastException` on cache | Typed serializer mismatched with DTO | Cache schema/version, key-specific evict, migration |
| Stale cache after update | Pre-commit evict/crash/missed invalidation | After-commit, TTL, outbox/reconcile |
| Key disappears before TTL | Memory-pressure eviction | `evicted_keys`, `maxmemory-policy`, capacity |
| Many keys have `TTL=-1` | Missing expiry on SET/INCR/HSET | Enforce TTL/cleanup rules; review data model |
| RDS CPU spikes 10x when Tair is down | Cache stampede, unlimited DB fallback | DB limiter, stale cache policy, gradual warmup |
| Slow after Tair reshard/failover | Stale direct topology, reconnect storm | Topology refresh, connection backoff |
| `INCR` incremented twice after timeout | Blindly retrying mutating command | Idempotent business ledger, conditional write |
| Revoked session still valid | Replica stale read or wrong cache TTL | Authoritative auth check, fail-closed |
| Pub/Sub subscriber missed event | Offline window, no retention | Durable broker/Stream+ACK and reconciliation |
| `SCAN` slow / duplicate keys | Keyspace mutating, cluster fan-out | Bounded background cleanup; never use as snapshot |

### 21.3. Runbook: Application Cannot Connect to Tair

1. Collect **Region/VPC/vSwitch, Console endpoint, port, architecture/mode**, Pod/ECS source IP, and UTC time.
2. Verify endpoint DNS resolution (do not hardcode VIPs), TCP routing/SG/IP whitelist.
3. Verify account type, Redis AUTH username/password, and ACLs; check for rotation/expired secrets.
4. Check TLS mode and CA chain/certificate hostname; **do not disable peer validation**.
5. For direct cluster mode, verify reachability to every data shard from topology discovery (`MOVED/ASK`).
6. Test `PING` and lab-scoped `GET/SET` using an approved client inside the VPC; never run `FLUSHALL` or dump secrets.
7. After fixing, canary one Pod and watch Redis p99, reconnect counts, API errors, and RDS fallback.

### 21.4. Runbook: Massive Cache Misses Pushing RDS Near Overload

1. Check `cache_hit_ratio` and `evicted_keys/expired_keys`, correlating with deploys, TTL changes, or key prefix updates.
2. Check Tair memory/p99/connection errors and RDS CPU/active connections.
3. **Cap DB fallback reads** so the entire cluster does not flood the authoritative store.
4. Serve stale values (if business allows) or degrade noncritical reads with `503`.
5. For prefix migrations, run **gradual warmup**/background preloading instead of `FLUSHALL`.
6. For hot keys, apply single-flight/refresh-ahead, bounded Redis leases, and backoff.
7. After recovery, reconcile version freshness, business correctness, and metrics; record lessons learned.

### 21.5. Runbook: Stale Reads Observed After Failover

1. Identify current primary/replicas, read-splitting mode, and replication lag metrics.
2. Check Lettuce `ReadFrom` settings—is the app reading from replicas where read-your-writes is required?
3. Compare cached version against authoritative RDS; never overwrite newer DB state with stale Redis data.
4. For security/payment/stock paths, fail-closed or read authoritatively; do not try to "fix" this by increasing TTL.
5. Test topology refresh/reconnect and event/invalidation repair with a clear owner and recovery SLA.

## 22. Hands-On Lab: Spring Boot Catalog API with Tair Redis-Compatible

### 22.1. Goals and Scope

Implement a Catalog API with two read paths: **RDS authoritative source** and **Tair cache**. Exercise TTL, `@Cacheable`, `@CacheEvict`, JSON serialization, stale reads, cache miss bursts, direct/proxy differences, and failure fallbacks. Start with local/mock Redis OSS for Spring Data Redis behavior, then connect to an **Alibaba Cloud Tair lab** if authorized.

```text
Environment:           Staging/lab account, approved Region/VPC
Application:           Spring Boot 3.5 + Spring Data Redis + Lettuce
Datasource:            RDS MySQL test or in-memory repository mock
Cache:                 Local Redis OSS or Tair Redis-compatible lab instance
Mode 1:                Standard/proxy endpoint, RedisStandaloneConfiguration
Mode 2 (optional):     Direct cluster endpoint, RedisClusterConfiguration
Credentials:           Least-privilege custom Redis account; never root secrets
Network:               Private VPC, exact client IP whitelist, TLS if supported
Monitoring:            Tair CloudMonitor + CloudDBA + optional Micrometer/ARMS
Data:                  20 course IDs / 2 fake tenants / no real PII
Budget:                Explicit max-QPS/duration and instance cleanup owner
```

If you do not have a lab account or Tair instance, submit the code/configuration and **expected results** marked `NOT EXECUTED`; do not open public endpoints, provision unauthorized cloud resources, or fabricate Console screenshots. The steps below are for learners to run in an authorized environment and were **not executed** during authoring.

### 22.2. Step A — Create Test Data and Source Repository

1. Create a `courses` table in lab RDS or a fake repository with `tenant_id`, `course_id`, `title`, `version`, and `updated_at`.
2. Seed 20 sample courses, including `course_id=1001` across **two tenants** with different titles to test isolation.
3. Expose `GET /v1/courses/{id}`, deriving the tenant from an **authenticated** JWT/lab principal—never trusting a raw query parameter in production.
4. Implement `CourseRepository.loadView(tenant, id)` and a `source_reads_total` counter to track DB calls on cache misses.
5. Cache only the minimal DTO (`id, title, version`); never cache emails or payment details.

### 22.3. Step B — Connect via Standard/Proxy

1. Retrieve the Tair instance's **VPC endpoint/port** from the Console; verify it shares the Region/VPC with ECS/ACK.
2. Add the actual Pod/ECS source IPs/CIDRs to the allowlist per policy; use a custom account with read/write limited to the required key prefixes.
3. If TLS is enabled and supported by the mode, load the CA/SSL bundle and verify the hostname.
4. Use `application.yml` from Section 5 with `TAIR_HOST`, `TAIR_PORT`, `TAIR_USERNAME`, and `TAIR_PASSWORD` injected from secrets.
5. Start local Redis or Tair lab, verify `PING`/GET/SET, Spring Boot startup, and `RedisHealthIndicator` if Actuator is enabled.

**Note when not using a username:** If the instance uses **password-only** mode or local Redis has no ACL username, **omit `spring.data.redis.username` completely** from the profile rather than leaving an empty string if the driver/server interprets two-argument `AUTH username password` differently from `AUTH password`.

### 22.4. Step C — Typed JSON and TTL

1. Use `CourseCacheRepository` from Section 7 to write key `lab:course:v1:1001` with a 5-minute TTL.
2. Verify `GET` from the same Spring instance deserializes cleanly back into `CourseView` typed JSON.
3. From an authorized Redis tool, inspect `TTL` on the **lab key**: confirm remaining seconds decrease after `SET` and return `-2` after expiry.
4. Write a `v2` serializer or another DTO under a new namespace; confirm old payloads are not deserialized into the wrong class.
5. Test payloads containing Vietnamese/Unicode characters and JSON escaped characters.
6. Verify `RedisTemplate<String,CourseView>` typed serializer works alongside `StringRedisSerializer` keys.

**Never** run `KEYS *`, `FLUSHALL`, or dump Production keys to verify the lab. Inspect only keys prefixed with `lab:`.

### 22.5. Step D — Spring Cache Hit/Miss

1. Enable `@EnableCaching` and `CatalogCacheConfig` from Section 8.
2. Call `GET /v1/courses/1001` twice for the same tenant. Expect **DB read on the first call, cache hit on the second**.
3. Call the same ID under the second tenant; verify isolated data is returned without sharing keys.
4. Record `source_reads_total` and local Redis cache hit/miss counters (if enabled).
5. Invoke `rename` with an RDS transaction and `@CacheEvict`, then `GET` again; confirm the new DB version is returned.
6. Test self-invocation inside `CourseService` bypassing the Spring proxy to observe why annotations may not fire; fix via injected bean/architecture.
7. Test `@Cacheable` with a nonexistent `courseId`; ensure null is not cached when `disableCachingNullValues` and `unless` are active.

### 22.6. Step E — TTL Jitter and Avalanche

1. Create **1,000 lab keys** with a fixed 60s TTL (without loading Production) and record the expiration/miss histogram after 60s.
2. Create another 1,000 keys with randomized TTLs in **45–60s**, keeping max staleness under 60s.
3. Compare expirations and RDS reads per 1-second bucket between the two policies.
4. Verify jitter **spreads out** expirations/misses; do not promise a lower peak in every tiny sample.
5. Watch `evicted_keys`: under Tair memory pressure, keys can disappear **before TTL**, affecting test interpretation.

### 22.7. Step F — Cache Penetration and Negative Caching

1. Send 100 requests for `courseId=does-not-exist` against the fake DB.
2. Without a negative cache, every miss hits the DB; measure `source_reads_total`.
3. Add an explicit `NOT_FOUND` marker with a **10-second** TTL, only after the DB **truly confirms nonexistence**—never after a timeout.
4. Repeat the requests; verify DB reads drop while 404 responses stay accurate.
5. Create an entity with that ID; invalidate the negative marker and confirm `GET` returns the new entity.
6. Never cache `RDS_UNAVAILABLE` errors as `NOT_FOUND`; that corrupts business state.

### 22.8. Step G — Cache Stampede on Hot-Key Expiry

1. Warm cache `course:1001` with a short 5s lab TTL.
2. When it expires, send **20 concurrent `GET`s** across 2 Pods/processes.
3. Count source DB reads and Redis `SET` attempts; do not assume `@Cacheable` deduplicates across Pods.
4. Experiment with local single-flight or a `SET NX EX` lease with owner token and bounded wait fallback; compare DB reads.
5. Simulate a loader pausing beyond the lease TTL while another loader acquires it; observe why a lease alone does not guarantee exactly-once.
6. For source-of-truth mutations, rely on RDS conditional versioning/idempotency rather than the lease alone.

### 22.9. Step H — Proxy vs. Direct Cluster (Advanced, Permission-Gated)

1. **Never switch modes** on a Production instance. If two authorized lab/cloned instances exist, set up a proxy profile (`host/port`) and a direct profile (`cluster.nodes`).
2. Test `RedisClusterConfiguration` + Lettuce topology refresh in direct mode, shard endpoint reachability, and `MOVED/ASK`.
3. Create `orders:{order-1001}:status` and `orders:{order-1001}:items`; confirm matching hash slots if the client exposes `CLUSTER KEYSLOT`.
4. Attempt `MGET` across two keys in different slots during the **direct test** and observe `CROSSSLOT` under applicable engine/command rules.
5. Do not set `database=3` to isolate tenants in Redis Cluster; verify DB 0 behavior.
6. Measure small-GET p95/p99 in each mode under identical workload, TLS, and instance specs; do not claim "direct is always faster" from a single measurement.

### 22.10. Step I — Controlled Failover / Redis Outage

1. In **lab**, block one app instance's connection to mock Redis or stop local Redis; never trigger real failover on Production.
2. Send 10 Catalog `GET`s; measure timeouts, circuit breaker behavior, and DB fallback concurrency.
3. If the mock RDS allows only **5 concurrent reads**, verify excess requests are throttled/degraded rather than opening 100 DB connections.
4. Restore Redis; canary reconnect and gradually warm the cache while observing hit rate and p99.
5. Simulate an ambiguous `INCR` timeout response with fake Redis; confirm the app does not blindly retry and double-count.
6. Explicitly note that for session/revocation data, fallbacks must follow security policy rather than faking valid sessions.

### 22.11. Step J — Security, ACL, TLS, and Backups

1. Configure a custom Redis account allowed only needed commands/key patterns; run a disallowed command in lab and verify `NOPERM`.
2. Test wrong password/CA/endpoint and confirm clear root-cause errors without weakening security to "fix it quickly."
3. Confirm secrets never appear in JVM startup logs, Actuator `env`, Helm values, or Git.
4. Confirm traffic flows over the **VPC endpoint** with a tight source IP allowlist, not public exposure.
5. Check Tair backup/restore policies for your edition and RPO/RTO; **test restores only into a new lab instance** with budget approval.
6. Clean up lab accounts, test keys, and temporary instances per approval without touching others' data.

### 22.12. Step K — FinOps and Dashboards

1. Collect Redis GET/SET p95/p99, hit/miss, `evicted_keys`, per-shard memory, active connections, and RDS reads.
2. Size for 2 million keys × average payload + metadata/safety factor rather than buying based on raw JSON byte counts.
3. Compare Tair standard vs. cluster/DRAM/PMEM across p99, consistency needs, failover, backups, and cost.
4. Create a lab cost alert and shut down load generators once testing goals are met.
5. Summarize the conclusion: **"this design uses cache-aside"**, documenting timeouts/fallbacks, RPO/RTO, and known limitations.

### 22.13. Submission Template

```text
Environment/Region/Tair edition/engine version/architecture:
Spring Boot/Spring Data Redis/Lettuce versions:
Connection mode and endpoint type (never print secrets):
VPC/IP whitelist/TLS/ACL verification:
DTO and serializers/key namespace/cache names:
TTL/jitter/negative cache settings and observed TTL:
Cache hit/miss and authoritative DB read counts:
Write transaction/eviction behavior and stale race finding:
Hot key/stampede metrics and single-flight/lease limits:
Direct-mode slot/CROSSSLOT behavior if tested:
Tair p95/p99, memory, evictions, connections, hot/big key results:
Failover/reconnect/circuit/fallback and RDS concurrency:
Security findings, observability dashboards, cost estimates:
Cleanup: lab instances/keys/accounts and budget status:
Status for each test: EXECUTED / EXPECTED / NOT EXECUTED:
```

## 23. Repeatable Tests: Serialization, TTL, Tenant Isolation, and Failures

### 23.1. Unit Testing `KeyBuilder` Without Redis

A `KeyBuilder` centralizes **key conventions, validation, and namespace versioning**:

```java
package example.catalog;

import java.util.Objects;
import java.util.regex.Pattern;

public final class CacheKeys {
    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private CacheKeys() {}

    private static String safe(String component) {
        Objects.requireNonNull(component, "component");
        if (!SAFE_ID.matcher(component).matches()) {
            throw new IllegalArgumentException("Unsafe cache key component");
        }
        return component;
    }

    public static String course(String environment, String tenantId,
                                String courseId) {
        return "catalog:" + safe(environment) + ":" + safe(tenantId)
            + ":course:v1:" + safe(courseId);
    }
}
```

Test:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CacheKeysTest {
    @Test
    void includesTenantAndVersion() {
        assertEquals("catalog:stg:t001:course:v1:1001",
            CacheKeys.course("stg", "t001", "1001"));
        assertNotEquals(
            CacheKeys.course("stg", "t001", "1001"),
            CacheKeys.course("stg", "t002", "1001"));
    }

    @Test
    void rejectsUnsafeCharacters() {
        assertThrows(IllegalArgumentException.class,
            () -> CacheKeys.course("prod", "../other", "1001"));
    }
}
```

**Note:** Key format `catalog:env:tenant:course:v1:id` is an example convention. For Spring Cache and manual `RedisTemplate` code to share keys, they must **use the same `KeyBuilder`/prefix/serializer**; never assume a `@Cacheable` key expression and `CacheKeys.course` produce identical keys automatically. Tenant ID must come from an authenticated context; key validation **does not replace authorization**.

### 23.2. Integration Testing `StringRedisTemplate` on Lab Redis

```java
package example.catalog;

import static org.assertj.core.api.Assertions.assertThat;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;

@SpringBootTest
class RedisTtlIntegrationTest {
    @Autowired StringRedisTemplate redis;

    @Test
    void setWithTtlAndReadBack() {
        String key = "lab:test:v1:ttl:case001";
        try {
            redis.opsForValue().set(key, "ok", Duration.ofSeconds(30));
            assertThat(redis.opsForValue().get(key)).isEqualTo("ok");
            Long ttl = redis.getExpire(key, TimeUnit.SECONDS);
            assertThat(ttl).isNotNull();
            assertThat(ttl).isBetween(1L, 30L);
        } finally {
            redis.delete(key); // Delete only the dedicated lab key
        }
    }
}
```

This test **requires a real Redis/Tair server** under the test profile and does not provision one automatically. Run it against an approved local/mock Redis or Tair sandbox. Never let CI connect to **Production Tair** simply because `TAIR_HOST` was injected into the runner environment. TTL assertions may need tolerance for slow runners or GC pauses; avoid flaky 1s TTL sleep tests.

### 23.3. Integration Testing Spring Cache

A test should wire a fake `CourseRepository` counting calls:

```text
Given source.loadView(t001,1001) -> version 7, counter starts at 0.
When getCourse(t001,1001) twice:
  expect counter=1; both results version 7.

When source.renameCourse commits version 8 via proxied service:
  expect redis cache key invalidated/updated according to policy.
When getCourse(t001,1001) again:
  expect counter=2, result version 8.

When getCourse(t002,1001):
  expect a different cache key and t002's own data.
```

**Do not** test with `new CourseService(repo)` when testing Spring AOP annotations: a manually constructed instance has no caching proxy. Inject the bean from `ApplicationContext`, configure the cache manager under the test profile, and clean up only lab keys.

### 23.4. Mock Fault Injection Without Touching Production

| Test | Simulation | Pass Criterion |
| --- | --- | --- |
| Cache unavailable | Stop local Redis or inject proxy timeout | App keeps RDS fallback **bounded** or returns expected degraded status |
| Bad Redis password | Wrong credentials in test profile | Startup/command reports auth error without infinite retries |
| Deserialization mismatch | Key contains legacy JSON schema | Handles validation / evicts exact key and reloads |
| Hot key expired | 20 concurrent requests miss same key | Measures DB loader count; does not claim local `sync=true` protects across Pods |
| Database unavailable | Cache miss while DB is down | Returns 503/unknown; never negative-caches as `NOT_FOUND` |
| Replica lag | Mock read-from-replica returning stale version | Uses authoritative source check when read-your-writes is required |
| Lease expired | A stalls past TTL, B acquires new lease | Stale writer is blocked by fencing/DB condition |
| Redis timeout after `INCR` | Mock commit followed by lost response | Does not auto-retry and double-increment |
| Cross-slot command | Direct Redis Cluster with cross-slot keys | Fails/redesigns keys rather than disabling guards |

### 23.5. Three Verification Pillars

1. **Correctness:** no cross-tenant cache leakage, no fake stock/payment success, write invalidation works within documented bounds.
2. **Resilience:** a Tair outage does not let RDS spiral out of control; the app distinguishes `not found` from `unavailable`, with bounded timeouts and retries.
3. **Performance:** accepted read p95/p99 meets SLO and hit ratio lowers RDS reads; workload creates no unhandled hot/big keys or over-budget connections.

Capture **timestamped measurements with the exact instance profile**; never submit projected diagrams marked as benchmark results.

## 24. 45-Point Acceptance Matrix

| Code | Focus | Pass Criterion |
| --- | --- | --- |
| T01 | Distinguish Redis/Tair | Understands managed Redis-compatible vs. OSS clients and extensions |
| T02 | Standard mode | Uses Redis standalone connection with managed endpoint |
| T03 | Cluster proxy | App uses proxy endpoint with matching connection model |
| T04 | Cluster direct | App uses Redis Cluster topology-aware client |
| T05 | Mode switching | Knows cloud-native mode cutover/clone constraints |
| T06 | VPC network | Proper endpoint/SG/whitelist; no reckless public exposure |
| T07 | Credentials | Custom account, username/password matching AUTH mode |
| T08 | TLS | SSL bundle/CA/hostname verification when instance supports it |
| T09 | Boot starter | Compatible Boot 3.5 + Spring Data Redis + Lettuce |
| T10 | Timeouts | Connect/read timeouts bounded within API deadline |
| T11 | Pool sizing | Per-Pod × replicas fits within Tair connection budget |
| T12 | `StringRedisTemplate` | Proper GET/SET with TTL |
| T13 | Typed `RedisTemplate` | String keys and accurate `CourseView` JSON values |
| T14 | Serialization security | No native Java deserialization on untrusted payloads |
| T15 | JSON versioning | Clear key namespace/version or schema migration plan |
| T16 | `@Cacheable` | First call reads DB, second hits cache on same key |
| T17 | `@CacheEvict` | After-commit invalidation per transaction policy |
| T18 | Proxy/AOP | Does not confuse self-invocation with proxied calls |
| T19 | Null-cache policy | Does not cache null too long or confuse unknown with not-found |
| T20 | TTL | Expiry matches business freshness; understands `TTL=-1/-2` |
| T21 | TTL jitter | Spreads expirations while staying within max stale policy |
| T22 | Cache-aside | Miss queries RDS; updates authoritative store before invalidating |
| T23 | Stale race | Recognizes old read → DB commit → DEL → stale SET |
| T24 | Multi-tenant keys | Same `courseId` across tenants never shares data |
| T25 | Negative cache | Caches `NOT_FOUND` only after source confirmation, short TTL |
| T26 | Stampede | Hot-key expiry does not overload RDS |
| T27 | Avalanche | Cache outage enforces bounded RDS fallback |
| T28 | Cluster hash slots | Understands hash tags and 16,384 slots |
| T29 | CROSSSLOT | Multi-key ops share a slot or split safely |
| T30 | Scan/keys | Avoids `KEYS *` and `FLUSHALL` in production |
| T31 | Hot/big keys | CloudDBA detects shard skew; data model optimized |
| T32 | Redis lease | `setIfAbsent` with TTL and random owner token |
| T33 | Lua release | Compares token before `DEL`; never deletes another worker's lease |
| T34 | Fencing | Worker stalled past TTL cannot commit stale business updates |
| T35 | Pub/Sub | Knows offline subscribers can miss events |
| T36 | Redis Streams | Understands PEL/ACK/recovery without treating as exactly-once |
| T37 | Eviction policy | Knows `volatile-lru`/`noeviction` vary by edition |
| T38 | HA | Knows failover involves transient errors/replica lag |
| T39 | Backup/PITR | Understands RDB/AOF/PITR by edition/retention; runs restore drills |
| T40 | Security | RAM control plane, Redis ACL data plane, private TLS |
| T41 | Monitoring | Tracks hit/miss, p99, memory/evictions, per-shard metrics |
| T42 | Error runbook | Documented handling for `WRONGPASS`/`NOPERM`/`MOVED`/`OOM`/`CROSSSLOT` |
| T43 | FinOps | Payload+overhead sizing, edition cost comparisons, budget alerts |
| T44 | Lab reliability | Never load-tests or failovers Production; uses mocks/sandboxes |
| T45 | Cleanup | Lab keys/secrets/instances cleaned up per approval |

### 24.1. Typical Anti-Patterns

| Anti-Pattern | Risk | Improvement |
| --- | --- | --- |
| Default JDK serialization on `RedisTemplate` with untrusted bytes | Deserialization attack | Typed JSON / allowlisted schema |
| Single `course:1001` key shared across tenants | Cross-tenant data exposure | Trusted `tenantId` + namespaced keys |
| Using Tair direct cluster with standalone client | `MOVED`/`ASK` failures | Cluster-aware Lettuce config |
| Treating proxy endpoint as native Redis Cluster | Broken topology/discovery | Standalone/proxy config |
| Relying on `database=5` for tenant isolation on Cluster | `SELECT` unsupported / weak isolation | Key prefixes + ACLs / separate instances |
| `KEYS *` or `FLUSHALL` to clean Production | Blocking / mass deletion | Controlled `SCAN`, TTL/version rotation |
| No TTL on cache keys | Memory creep / unexpected evictions | Domain-driven TTL policy |
| Evicting cache before DB commit | Concurrent reader repopulates stale data | After-commit + version/invalidation repair |
| Treating Redis failure as `not found` | Wrong 404s, security/business bugs | Distinguish unavailable/unknown |
| Making Redis cache the sole source for payments/stock | Data loss or overselling | RDS ledger/transaction |
| Treating `@Cacheable(sync=true)` as a distributed lock | Concurrent loads across Pods | Explicit single-flight/lease/bulkhead |
| Calling `DEL lock` without checking owner | Deletes a new worker's lease | Lua compare-and-delete |
| Unlimited DB fallback on cache misses | Cache outage crashes RDS | Bounded fallback/circuit/rate limit |
| Retrying Redis `INCR` after timeout | Double counting | Idempotency ledger / conditional update |
| Using Pub/Sub as a critical transaction queue | Messages lost when subscribers are offline | ApsaraMQ / Streams with durable policy |
| Enabling client TLS when server does not support it | Handshake errors | Verify edition/mode/CA |
| Fixing TLS errors with `trustAll` | MITM / credential leak risk | Proper CA truststore |
| Opening public Tair endpoint for debugging | Security exposure | Private VPC/bastion/approved tunnel |
| Monitoring only total cluster memory, ignoring shards | Hot shard fills up early | Per-shard metrics / CloudDBA |

## 25. Production Checklist: Connecting Spring Data Redis to Tair Safely

### 25.1. Architecture and Performance

- [ ] Selected **Redis OSS / Redis Open-Source Edition / Tair Enterprise Edition** matching command, latency, and cost needs.
- [ ] Selected **standard, cluster proxy, cluster direct, or read/write splitting** based on actual workload and edition support.
- [ ] Clear source of truth: RDS/PolarDB for payments, orders, stock, and mandatory business writes.
- [ ] Baseline metrics documented for capacity/QPS, hit ratio, p95/p99, per-shard memory, shard skew, peak bursts, and projected growth.
- [ ] Tair VPC endpoint matches Region/VPC; app uses **DNS hostname**, never hardcoded VIPs.
- [ ] In **proxy** mode, app uses standalone/proxy connection configuration.
- [ ] In **direct cluster** mode, app uses cluster-aware Lettuce with topology refresh and reachable shard IPs.
- [ ] Verified `SELECT`, `CROSSSLOT`, `SCAN`, transactions/Lua, and mode-specific command restrictions.
- [ ] Redis Cluster hash tags used only for keys needing slot co-location, never funneling all traffic into one tag.
- [ ] Connection pool/shared client/timeouts aligned with ACK HPA replicas and Tair connection limits.
- [ ] Key namespaces/versions, TTLs, and compact payloads defined with no unresolved big/hot keys.
- [ ] Raw media/large payloads kept out of cache; images/videos live in OSS while Redis holds metadata/pointers.
- [ ] Measured p95/p99 over the **real VPC+TLS/proxy topology**, not extrapolated from local Redis benchmarks.

### 25.2. Data Correctness, Caching, and Fallbacks

- [ ] `RedisTemplate`/Spring Cache uses **String/typed JSON serializers**; never native Java deserialization for untrusted payloads.
- [ ] Spring Cache `@EnableCaching`, `@Cacheable`, `@CacheEvict` execute via Spring proxies without self-invocation bypasses.
- [ ] `cacheNames`, DTOs, versions, and SpEL keys reviewed with schema compatibility tests.
- [ ] Keys enforce tenant isolation from a **trusted authorization context**, not just key prefixes.
- [ ] TTLs match allowed staleness; cache updates use after-commit invalidation or repair/reconciliation.
- [ ] Stale reinsertion races addressed via versioning or bounded max-stale contracts on critical data.
- [ ] Negative caches use short TTLs and distinguish `NOT_FOUND` from `REDIS/RDS_UNAVAILABLE`.
- [ ] Hot keys have single-flight/refresh-ahead/capped loading so expiry does not stampede RDS.
- [ ] TTL jitter never exceeds the maximum business freshness window.
- [ ] Redis outages enforce **bounded DB fallbacks**, circuit breakers/retry budgets, and proper degraded contracts.
- [ ] `SET NX` with TTL + owner token and Lua compare-delete used wherever leases are needed.
- [ ] External side effects use RDS idempotency ledgers/versions/fencing; leases are never treated as exactly-once.
- [ ] Pub/Sub reserved for ephemeral notifications; critical events use durable brokers/outboxes or Stream recovery.
- [ ] Non-idempotent commands (`INCR`, `LPUSH`, `ZINCRBY`, etc.) are never auto-retried after unknown outcomes.

### 25.3. Security, Durability, and Recovery

- [ ] IP whitelist/SG/NetworkPolicy tightly scoped to exact ECS/ACK CIDRs; no broad public access.
- [ ] Custom application Redis account, command/key ACLs, and secret rotation plan in place.
- [ ] RAM policies for the Tair **control plane** are not overly granted to the application runtime.
- [ ] TLS/CA/hostname verification enabled where supported by edition/mode; never disabled.
- [ ] Secrets kept out of Git, plaintext Helm values, logs, and public Actuator endpoints.
- [ ] PII/session/auth data covered by retention, encryption/authorization, and deletion/revocation policies.
- [ ] RPO/RTO, HA failover/replica consistency contracts, and edition-appropriate backup/restore drills documented.
- [ ] For derived caches, rebuild procedures from RDS/PolarDB avoid resurrecting stale auth/price keys.
- [ ] If relying on PITR, verified **instance class/Region/edition/retention** support beforehand.
- [ ] Controlled cutover/new-instance procedures ready for cluster mode, Region, or major engine version changes.

### 25.4. Observability, FinOps, and Change Management

- [ ] Tracking cache hit/miss, Redis QPS/latency, evictions/expirations, per-shard memory, connections, and error codes.
- [ ] CloudDBA big/hot key reviews, RDS miss-load alerts, and app-side timeout/circuit metrics active.
- [ ] SLS/ARMS logs include correlation IDs, redact raw secrets/PII, and enforce proper retention.
- [ ] Canary testing performed before changing TTLs, key schemas, serializers, eviction policies, or topology.
- [ ] Capacity budgeted for **payload + metadata + fragmentation + replication buffers + headroom**.
- [ ] Tair/ACK/RDS/monitoring resources tagged for cost allocation with budget alerts and cleanup plans.
- [ ] Runbooks ready for network/auth, cluster topology, cache miss avalanches, stale data, evictions/OOM, and failover.
- [ ] Integration and chaos tests run in lab; never induce outages or benchmarks on Production.
- [ ] Acceptance results and known limits documented alongside exact versions and profiles.

## 26. Official References (Alibaba Cloud and Spring)

References verified against **2026** documentation. Tair offers multiple editions and modes; features and limits vary by Region, kernel minor version, and instance configuration. In deployment, the **specific Console instance and exact-version product API docs** govern actual behavior; examples here do not replace testing.

### 26.1. Alibaba Cloud Tair / Redis-Compatible: Overview and Connectivity

- [What is Tair (Redis OSS-compatible)?](https://www.alibabacloud.com/help/en/redis/product-overview/what-is-apsaradb-for-redis) — editions, standard/cluster/read-write splitting, and mode selection (2026).
- [Tair connection prerequisites](https://www.alibabacloud.com/help/en/redis/user-guide/connection-preparation) — VPC/IP allowlist/SG, ECS/ACK access (05/2026).
- [Connect using client code](https://www.alibabacloud.com/help/en/redis/user-guide/use-a-client-to-connect-to-an-apsaradb-for-redis-instance) — Java clients Jedis/Lettuce/Spring Data Redis, accounts, and ports (08/2026).
- [Authentication methods](https://www.alibabacloud.com/help/en/redis/user-guide/logon-methods) — password-only, username/password, password-free VPC, whitelists (05/2026).
- [View Tair endpoints](https://www.alibabacloud.com/help/en/redis/user-guide/view-endpoints) — hostname/VIP, endpoint/port, public vs. private (08/2026).
- [Manage public endpoints](https://www.alibabacloud.com/help/en/redis/user-guide/apply-for-a-public-endpoint-for-an-apsaradb-for-redis-instance/) — why VPC is recommended (08/2026).
- [Enable TLS encryption](https://www.alibabacloud.com/help/en/redis/user-guide/enable-tls-encryption) — supported architectures, CA, mode-specific restrictions (07/2026).
- [Connect with TLS client code](https://www.alibabacloud.com/help/en/redis/user-guide/use-a-client-to-connect-to-an-apsaradb-for-redis-instance-that-has-ssl-encryption-enabled) — certificates/hostname/client parameters (07/2026).

### 26.2. Tair Cluster, Quotas, and Operations

- [Cluster architecture and proxy/direct modes](https://www.alibabacloud.com/help/en/redis/product-overview/cluster-master-replica-instances) — shard/proxy/direct/HA (08/2026).
- [Direct connection mode for cluster clients](https://www.alibabacloud.com/help/en/redis/user-guide/use-a-private-endpoint-to-connect-to-an-apsaradb-for-redis-instance) — Redis Cluster protocol, client versions, Lettuce compatibility (02/2026).
- [Switching proxy/direct in cloud-native clusters](https://www.alibabacloud.com/help/en/redis/support/why-am-i-unable-to-switch-between-the-proxy-mode-and-the-direct-connection-mode-when-i-use-cloud-disk-based-cluster-instances) — restore/clone/cutover restrictions (03/2026).
- [Command limits for cluster/read-write splitting](https://www.alibabacloud.com/help/en/redis/developer-reference/limits-on-commands-supported-by-cluster-and-read-write-splitting-instances) — SELECT, scripts, multi-key/cross-slot limitations (10/2026).
- [Redis and Tair limits](https://www.alibabacloud.com/help/en/redis/product-overview/limits) — key structures and sizing considerations (03/2026).
- [Identify and handle large/hot keys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys) — CloudDBA statistics and mitigation.
- [Tair observability](https://www.alibabacloud.com/help/en/redis/product-overview/observability) — real-time/offline analysis and monitoring.
- [Default eviction policies](https://www.alibabacloud.com/help/en/redis/support/how-does-apsaradb-for-redis-evict-data-by-default) — DRAM/Redis vs. PMEM/SSD policies (03/2026).
- [Troubleshoot memory usage](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-the-high-memory-usage-of-an-apsaradb-for-redis-instance) — OOM/fragmentation, key management (08/2026).
- [Backup and restoration solutions](https://www.alibabacloud.com/help/en/redis/user-guide/backup-and-restoration-solutions/) — RDB/AOF/Tair-Binlog, PITR by edition (08/2026).
- [Automatic and manual backup](https://www.alibabacloud.com/help/en/redis/user-guide/automatic-or-manual-backup) — policy and retention (06/2026).
- [Restore to a point in time](https://www.alibabacloud.com/help/en/redis/user-guide/use-data-flashback-to-restore-data-by-point-in-time) — edition-specific PITR prerequisites/limits (06/2026).

### 26.3. Spring Boot 3.5 and Spring Data Redis 3.5

- [Spring Boot 3.5 — Working with NoSQL technologies](https://docs.spring.io/spring-boot/3.5/reference/data/nosql.html) — Lettuce default, `spring.data.redis.*`, SSL bundles, auto-configuration.
- [Spring Boot 3.5 — Common application properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/) — cluster.nodes, connect/command timeouts, Lettuce pool/topology refresh.
- [Spring Data Redis 3.5 — RedisTemplate and serialization](https://docs.spring.io/spring-data/data-redis/reference/3.5/redis/template.html) — operations, serializer options, and Java native deserialization warning.
- [Spring Data Redis — Redis Cache](https://docs.spring.io/spring-data/redis/reference/redis/redis-cache.html) — RedisCacheManager, TTL/TTI, SCAN, cache writer, statistics.
- [Spring Data Redis 3.5 — Typed JSON serializer API](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/serializer/Jackson2JsonRedisSerializer.html) — explicit ObjectMapper/DTO constructor.
- [Spring Data Redis 3.5 — Streams](https://docs.spring.io/spring-data/data-redis/reference/3.5/redis/redis-streams.html) — XREADGROUP, PEL, acknowledgment, and recovery.
- [Spring Data Redis 3.5 — Pub/Sub](https://docs.spring.io/spring-data/redis/reference/3.5/redis/pubsub.html) — RedisMessageListenerContainer and delivery semantics.
- [Spring Data Redis 3.5 — Repository TTL](https://docs.spring.io/spring-data/redis/reference/3.5/redis/redis-repositories/expirations.html) — `@TimeToLive`, expiration/keyspace events, phantom copies, and limitations.

## 27. Summary: Selecting and Operating Redis/Tair for a Java Service

| Scenario | Reasonable Choice | Key Checkpoints |
| --- | --- | --- |
| Small app, low-volume catalog cache | Tair standard + Lettuce + Spring Cache | TTL, typed JSON, RDS source |
| Managed cluster wanting simplicity | Tair cluster **proxy** + standalone config | Proxy endpoint, command support |
| Throughput/latency needing client-side routing | Cluster **direct** + Lettuce RedisCluster | Topology, hash slots, MOVED/ASK, TLS/mode |
| Heavy reads from replicas | Read/write splitting when staleness is acceptable | Replication lag / read-your-writes |
| Business-critical updates | RDS/PolarDB transaction, Redis derived cache | Idempotency, versioning, after-commit eviction |
| Hot cache keys / stampede | TTL jitter, single-flight, bounded DB fallback | CloudDBA hot keys, safe lease, no overload |
| Non-critical notifications | Redis Pub/Sub or ephemeral events | Offline consumers can miss events |
| Durable event processing | ApsaraMQ or Streams with owner/recovery design | DLQ, retention, ACK/idempotent effects |
| Cache data needing restoration | Tair persistence/backup per edition | RPO/RTO, stale data on restoration |
| Multi-tenant Production | Trusted tenant keys + ACL/VPC/TLS | No cross-tenant leaks, no leaked PII |

**Conclusion:** With Spring Boot on Alibaba Cloud, `spring-boot-starter-data-redis` and Lettuce let you use **Tair Redis OSS-compatible** with most standard Redis commands. Production designs, however, must get **connection mode (proxy/direct), TTL/serialization, cache consistency, failure semantics, RDS fallback, Redis ACL/TLS, and per-shard metrics** right. Cache entries can be evicted, expire, or become unreachable, so **business source of truth and idempotency** must be protected independently. Successful optimization is not just raising the cache hit ratio—it is keeping **data accurate, p99 stable, recovery reliable, and total cost under control**.
