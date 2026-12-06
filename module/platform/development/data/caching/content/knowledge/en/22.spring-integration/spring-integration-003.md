# Integrating RedisCacheManager for Shared Caching

## 1. Why Is RedisCacheManager Needed in Multi-Instance Spring Applications?

In the **Spring Integration** chapter of the **DATA_CACHING** module, the goal is not merely adding annotations to boost cache hits. We want to **reduce latency and origin data reads** while maintaining control over **correctness, freshness, and capacity**. When a Spring Boot application is deployed across multiple JVMs, Redis is an option for an out-of-process shared cache tier.

Suppose an e-commerce system runs three API instances:

~~~text
                      Load balancer
                        /    |    \
                   API A   API B   API C
                      \      |      /
                        Redis cache
                             |
                   DB as authoritative source
~~~

If each JVM uses only local Caffeine, the first read of a product on A, B, and C can trigger three DB queries. Each JVM also holds its own copy, so A evicting a key does not automatically evict it on B and C.

With **Spring Data Redis**, a `RedisCacheManager` bean implements the Spring Cache abstraction using Redis. Instances sharing the same namespace, credentials, and Redis deployment access a shared keyspace, allowing results loaded by A to be reused by B and C.

~~~mermaid
sequenceDiagram
    participant A as Spring Boot A
    participant R as Redis
    participant D as Database
    participant B as Spring Boot B
    A->>R: GET productCard::t17:42:VND
    R-->>A: MISS
    A->>D: Load ProductCard rev10
    D-->>A: DTO rev10
    A->>R: SET key serialized DTO + TTL
    R-->>A: OK
    B->>R: GET same key
    R-->>B: HIT rev10
    Note over B: No need to query DB again
~~~

**`RedisCacheManager` is not a database repository.** It only manages cached values. A Redis `GET` miss **does not automatically run SQL**; the Spring Cache interceptor decides to invoke the method body and then stores the result if eligible.

### After This Lesson, You Will Be Able To

1. Set up Spring Boot with Spring Cache and Spring Data Redis.
2. Create a `RedisCacheManager` with cache names, prefixes/schema versions, TTLs, and explicit JSON serializers.
3. Use `@Cacheable`, `@CacheEvict`, and the Cache API with **consistent logical keys** across multiple instances.
4. Distinguish the limits of `transactionAware()`, `AFTER_COMMIT` events, invalidation, and stale-fill.
5. Handle cache misses, Redis errors, stampedes, TTLs, and Redis memory policies safely.
6. Test cache sharing across two Spring contexts/JVMs, and observe latency, DB load, and freshness.

## 2. Where Does RedisCacheManager Sit in the Spring Cache Stack?

Spring Cache provides an **abstraction** for the application to say "store the result under this cache name and key". `RedisCacheManager` is a **provider implementation** translating those operations into Redis reads and writes.

| Component | Role | Does Not Automatically Solve |
| --- | --- | --- |
| `@EnableCaching` | Enables cache annotation processing | Does not provision a Redis server |
| `@Cacheable` | Checks the cache before running the method | Does not know the latest DB revision |
| `@CacheEvict` | Requests removing an entry or cache group | Does not guarantee running after DB commit |
| `@CachePut` | Runs the method and updates the cache from the result | Does not verify the result is sufficiently fresh |
| `CacheManager` | Provides caches by name | Not necessarily a distributed cache |
| `RedisCacheManager` | Creates Redis-backed `Cache` objects | Does not coordinate distributed loaders cluster-wide |
| `RedisCacheConfiguration` | TTL, prefix, serializer, null policy per cache | Does not set business freshness rules for the app |
| `RedisConnectionFactory` | Creates Redis connections/clients | Does not turn the cache into a DB transaction |
| `RedisCacheWriter` | Executes Redis read/write and clear commands | Does not make SQL/Redis operations atomic by default |
| `CacheErrorHandler` | Exception-handling policy for annotation cache operations | Does not protect DB fallback by default |

### 2.1. Read and Write Paths

~~~mermaid
flowchart TD
    REQ[Service method called via Spring proxy] --> K[Compute key from SpEL or KeyGenerator]
    K --> GET{RedisCache GET}
    GET -- HIT --> VAL[Deserialize and return DTO]
    GET -- MISS --> SRC[Run method body: DB/origin]
    SRC --> U{Result cacheable?}
    U -- Yes --> PUT[RedisCache PUT with TTL]
    U -- No --> RESP[Return result, skip put]
    PUT --> RESP
    GET -- Redis error --> ERR[Apply CacheErrorHandler or propagate error]
~~~

With the same `cacheNames`, key generator, serialization, and Redis namespace, Spring instances can share entries. **Sharing does not equal strong consistency**: if the DB changes and old keys have not been invalidated, all JVMs may still read the same stale value.

### 2.2. Single-Tier Redis and Two-Tier Caffeine + Redis Are Distinct Architectures

- **Single-tier Redis:** `@Cacheable` points directly to `RedisCacheManager`. Every instance queries Redis on each cache lookup.
- **Local Caffeine:** `@Cacheable` points to `CaffeineCacheManager`. Entries belong only to the current JVM.
- **Two-tier L1 + L2:** a service/adapter explicitly coordinates Caffeine→Redis→DB, population, and invalidation. Merely declaring both CacheManagers or wrapping them in `CompositeCacheManager` **does not create a consistent near-cache**.

Before writing code, decide whether an endpoint needs a shared Redis cache directly or truly gains enough from an L1 tier to justify cross-JVM coherence complexity.

## 3. Preparing the Spring Boot Project

Examples use configuration patterns familiar from **Spring Boot 3.x / compatible Spring Data Redis**. Constructors/methods for some serializers, cache writers, and properties may differ in newer versions; verify against exact dependency/JDK versions in real implementations. Code snippets here do not assume they have been benchmarked or run on an unspecified version.

### 3.1. Dependencies

With Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-cache'
    implementation 'org.springframework.boot:spring-boot-starter-data-redis'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

- `spring-boot-starter-cache` provides the Spring caching abstraction and integration.
- `spring-boot-starter-data-redis` provides `RedisConnectionFactory`, `RedisTemplate`, and `RedisCacheManager`; Lettuce is typically the default client with the starter.
- `spring-boot-starter-actuator` is useful for health/metrics, though not required for `RedisCacheManager` reads/writes.
- If Prometheus is needed, add the corresponding registry in the build config.
- Caffeine is unnecessary when using **Redis-only**, though it can be added if the design includes L1.

Do not arbitrarily pin individual dependency versions when the Spring Boot BOM/dependency management manages them. Compatibility across Redis server, client, and JDK belongs in integration testing.

### 3.2. Local Development Redis vs. Production Redis

A standalone Redis on a developer machine may run at `127.0.0.1:6379`. In production:

- Use private networks, ACLs, authentication, and TLS per infrastructure policy.
- Never embed passwords in source code or Git.
- Configure reasonable timeouts; clients can time out or reconnect during Redis failover.
- Leave RAM headroom for Redis, persistence/replication buffers, and allocator overhead; do not set `maxmemory` equal to the full container memory limit.
- Separate evictable caches from locks, idempotency keys, or queues that must not be evicted, when possible.

Redis can run as a single node, primary/replica + Sentinel, or Redis Cluster. Connection factory/topology configuration must match the deployment type; **simply pointing a host property at one cluster node does not make every client cluster-aware**.

### 3.3. Configuration Properties

An example `application.yml` for a **local/staging environment with external Redis**:

~~~yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME:default}
      password: ${REDIS_PASSWORD:}
      timeout: 300ms

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
~~~

`${...}` uses Spring property placeholder syntax. Never hardcode credentials. Environments requiring TLS must configure SSL/TLS with proper verification; the example above **does not yet** prove a secure connection. For Redis Cluster or Sentinel, use topology-appropriate properties rather than a single host/port.

**Never expose public Actuator endpoints or leak sensitive secrets/metrics** just for convenience. Enforce access controls and network boundaries in production.

## 4. Choose Cache Names, Key Namespaces, and TTLs Before Configuring

Suppose a system has two projection types:

| Cache | Value | Logical Key | Illustrative TTL | Freshness Level |
| --- | --- | --- | --- | --- |
| `productCard` | `ProductCard` | tenant:productId:locale | 2 minutes | Invalidated after product updates |
| `categoryIds` | `CategoryProductIds` | tenant:categoryId:sort | 30 seconds | Must invalidate on category moves |

These TTLs are **educational examples**, not default policies. For revoked permissions, checkout prices, or order-reserving inventory, strong consistency contracts are needed and caching may need to be bypassed.

### 4.1. Prefixes Must Be Meaningful and Stable

A physical key may look like:

~~~text
shop:cache:v3:productCard::t17:42:vi-VN
shop:cache:v3:categoryIds::t17:7:newest
~~~

Where:

- `shop:cache:v3:`: application and schema-version namespace.
- `productCard::` / `categoryIds::`: cache name separating value types.
- `t17`: authenticated tenant.
- `42` / `7`: resource ID.
- `vi-VN` or `newest`: variant affecting the output.

Never share a cache name/key between two incompatible DTO types. When schemas evolve, versioned prefixes prevent decoding stale formats, though they also cause cold-cache misses during rollout: bound warmup and loader concurrency.

### 4.2. Keep Sensitive Data Out of Keys

Never put JWTs, session secrets, emails, card numbers, or unnecessary private data into keys. Redis keys appear in metrics, dumps, debug logs, and command traces; even without `GET` values, keys can leak data.

Keys must distinguish tenant/authorization context **whenever values truly depend on them**. Never omit tenant to raise hit rates at the cost of cross-customer leakage.

### 4.3. Policy Design Order

Before writing `RedisCacheManager`, agree on:

1. Which database/service is the source of truth?
2. Which keys allow caching method results?
3. What are the maximum TTL and data freshness SLO?
4. When the DB commits, who invalidates the cache and dependent keys?
5. If Redis fails, should requests fall back with limits or fail closed?
6. What is the maximum byte size per value and total RAM required?
7. How will Redis HIT/MISS/ERROR, API p99, and stale reads be measured?

These are **business and architectural** questions that `RedisCacheManager` cannot answer through a builder alone.

## 5. Creating RedisCacheManager with Per-Cache Configurations

Production setups often need **different TTLs per cache name**, type-safe serializers per DTO, and collision-free prefixes. Below is an illustrative Java setup for Spring Boot 3.x / compatible Spring Data Redis.

### 5.1. Two Immutable DTOs

~~~java
public record ProductCard(
    String tenantId,
    long productId,
    String locale,
    String name,
    long revision
) {}

public record CategoryProductIds(
    String tenantId,
    long categoryId,
    String sort,
    List<Long> productIds,
    long revision
) {}
~~~

Immutable DTOs reduce risks of shared mutable references. `revision` supports version-control explanations; Redis does not automatically compare revisions during Spring Cache reads/writes.

### 5.2. Per-Cache-Name Configuration

~~~java
@Configuration(proxyBeanMethods = false)
@EnableCaching
public class SharedRedisCacheConfig {

    @Bean("redisCacheManager")
    public RedisCacheManager redisCacheManager(
            RedisConnectionFactory connectionFactory) {

        RedisCacheConfiguration common =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .computePrefixWith(
                    name -> "shop:cache:v3:" + name + "::");

        RedisCacheConfiguration productConfig =
            common.entryTtl(Duration.ofMinutes(2))
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(
                            new Jackson2JsonRedisSerializer<>(
                                ProductCard.class)));

        RedisCacheConfiguration categoryConfig =
            common.entryTtl(Duration.ofSeconds(30))
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(
                            new Jackson2JsonRedisSerializer<>(
                                CategoryProductIds.class)));

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(common.entryTtl(Duration.ofSeconds(30)))
            .withInitialCacheConfigurations(
                Map.of(
                    "productCard", productConfig,
                    "categoryIds", categoryConfig))
            .disableCreateOnMissingCache()
            .build();
    }
}
~~~

**Add appropriate imports and serializer/mapper setup per library version.** When DTOs have special fields (time types, polymorphic types, generics), verify modules, deserialization, and real compatibility. Never enable **unrestricted default typing** or native Java deserialization on untrusted payloads just to work around type errors.

Configuration meanings:

| Setting | Effect | Common Mistake |
| --- | --- | --- |
| `@EnableCaching` | Activates Spring Cache proxy/advice | Configuring Redis while forgetting to enable cache annotations |
| `computePrefixWith` | Namespaces cache names and keys cleanly | Sharing Redis with key collisions |
| `entryTtl` | Caps entry lifetime per cache | Treating TTL as a guarantee data is not stale |
| `disableCachingNullValues` | Disables null caching via this manager | Confusing null with a `NOT_FOUND` marker |
| `serializeValuesWith` | Converts typed DTOs to bytes | Using one serializer for incompatible types |
| `withInitialCacheConfigurations` | Pre-creates declared caches | Misspelling cache names in annotations |
| `disableCreateOnMissingCache` | Disallows auto-creating unknown cache names | Assuming typos silently work |
| `cacheDefaults` | Defaults for other caches if created | Forgetting explicit per-cache configs |

With `disableCreateOnMissingCache()`, only pre-declared caches can be looked up. This catches typos early, though it must be tested if dynamically named caches are needed. With multiple DTO types and cache names, **each cache gets its own matching value serializer**—never reuse `Jackson2JsonRedisSerializer<ProductCard>` for `CategoryProductIds`.

### 5.3. Why Not Use Default Properties Alone?

Spring Boot can auto-configure `RedisCacheManager` when dependencies/connections are present and no user-defined bean replaces it. Properties can set a shared TTL, but when you need **two TTLs, two serializers, and versioned prefixes**, programmatic configuration is usually clearer.

If defining a custom `RedisCacheManager` bean, **understand it can replace auto-configuration** for the default `CacheManager`. Do not configure both paths expecting properties to apply automatically to the right bean; verify the injected bean, cache names, physical keys, and TTLs in Redis.

### 5.4. Using the Redis Cache API to Inspect Logical Keys

~~~java
Cache cache = redisCacheManager.getCache("productCard");
if (cache == null) {
    throw new IllegalStateException("Missing productCard cache");
}

String logicalKey = "t17:42:vi-VN";
Cache.ValueWrapper hit = cache.get(logicalKey);
~~~

`Cache.get(logicalKey)` applies the configured prefix and serializer. If deleting directly with `StringRedisTemplate.delete(...)`, you must match the exact **physical key** generated by `RedisCacheManager`. Safer where possible: use `cache.evict(logicalKey)` to avoid prefix or key-serializer mismatches.

### 5.5. Entry TTL Does Not Mean Per-Hash-Field TTL

Spring Data Redis Cache normally stores each cache entry as a **Redis key**. TTL is the expiration of that **written Redis key**, not automatic per-field TTL inside a Redis Hash. If business fields require independent TTLs, select appropriate Redis representations and features; do not infer per-field lifetimes from `entryTtl`.

## 6. Using @Cacheable to Share Method Results Across Instances

### 6.1. Query Service in Spring

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "redisCacheManager",
        cacheNames = "productCard",
        key = "#p0 + ':' + #p1 + ':' + #p2",
        unless = "#result == null"
    )
    public ProductCard findCard(
            String trustedTenantId,
            long productId,
            String locale) {

        return repository.loadCard(
            trustedTenantId, productId, locale);
    }
}
~~~

`ProductRepository` is an application dependency; `loadCard` is illustrative. When `findCard("t17", 42, "vi-VN")` is called through the Spring proxy:

~~~text
Logical key = t17:42:vi-VN
Cache name  = productCard
Redis key   = shop:cache:v3:productCard::t17:42:vi-VN
TTL         = 120 seconds (per illustrative config)
~~~

**Matching logical keys, prefixes, and serializers** on JVM A and B allow both JVMs to share the entry. If one instance uses `shop:cache:v2` and another `v3` during a rolling deploy, they **intentionally miss each other's entries** to preserve schema isolation.

### 6.2. HIT and MISS Paths

~~~text
First GET on JVM A:
  Redis GET -> nil
  repository.loadCard() -> ProductCard rev10
  Redis SET serialized value with TTL
  return ProductCard

Subsequent GET on JVM B:
  Redis GET -> ProductCard rev10
  Spring Cache returns DTO
  repository.loadCard() DOES NOT run on JVM B
~~~

However, **GET nil** could mean never existed, TTL expired, maxmemory eviction, or just invalidated by a writer. `@Cacheable` does not report why a key was absent. Redis **GET ERROR** is entirely different from MISS.

### 6.3. Keys Must Include All Result-Affecting Dimensions

| Input | Include in Key When? | Risk If Omitted |
| --- | --- | --- |
| `tenantId` | Results are tenant-isolated | Cross-tenant data leak |
| `productId` | Caching multiple products | Returning wrong product |
| `locale` | Names/descriptions vary by language | Wrong-locale content |
| `currency` | Prices/display vary by currency | Wrong monetary unit |
| Permission scope | Projections differ by role/permissions | Exposing unauthorized info |
| Schema version | DTO/serializer changes incompatibly | Decoding stale payload incorrectly |

Never include `requestId` or `traceId` in keys when they do not alter output, as every request would create a new entry. Never store raw JWTs/tokens in Redis keys.

### 6.4. Watch Out for Spring Proxy / Self-Invocation

~~~java
@Service
public class ProductQueryService {

    public ProductCard fromAnotherMethod(String tenant, long id) {
        return findCard(tenant, id, "vi-VN"); // self-invocation
    }

    @Cacheable(cacheNames = "productCard")
    public ProductCard findCard(String tenant, long id, String locale) {
        // ...
    }
}
~~~

In common Spring proxy mode, `this.findCard(...)` **bypasses the cache proxy**, so caching can be skipped. Simply extract the cacheable query into another bean and invoke it via dependency injection. Objects created manually with `new` also bypass Spring advice.

Also, on a cache HIT, **the method body does not run**: never put authorization checks **only inside the body** when caching shared values. Authentication and authorization must run on the hit path as well—for instance at the controller/security layer—alongside properly scoped keys.

### 6.5. condition, unless, and Negative Caching

~~~java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productCard",
    key = "#p0 + ':' + #p1 + ':' + #p2",
    condition = "#p1 > 0",
    unless = "#result == null"
)
public ProductCard findCard(
        String tenantId, long id, String locale) { ... }
~~~

- `condition` is evaluated before the method runs to decide whether to use caching.
- `unless` is evaluated after the method on a MISS and can veto putting the result.
- `unless = "#result == null"` does not create **negative caching**. When a product is missing, subsequent requests still query the DB.
- Negative caching is only appropriate with explicit markers, TTLs, and scopes; **never cache timeouts, 5xx errors, or FORBIDDEN as `NOT_FOUND`**.

## 7. Physical Cache Keys, Serialization, and Schema Migration

### 7.1. Do Not Confuse Cache Name with Redis Database Index

`productCard` is a logical cache name in Spring. The prefix `shop:cache:v3:productCard::` is a Redis key namespace. Redis database index, Redis Cluster hash slot, and key namespace are **separate concepts**.

Two apps sharing a Redis instance with different key prefixes are isolated by namespace, yet still share **memory limits, CPU, eviction policies, and failure domains**. Namespaces do not replace hard quotas or instance isolation.

### 7.2. Serialized Bytes Are Not Java Object References

Spring Redis Cache serializes `ProductCard` into bytes for Redis storage and deserializes it back into a DTO on reads. This differs from local Caffeine, where values are typically held by Java reference:

- Values in Redis do not mutate if a caller modifies the returned object after GET.
- Serializable DTOs must maintain schema/serializer compatibility across JVMs.
- Large payloads increase network bytes, codec CPU, and API p99.
- Type metadata or Jackson configuration differences can arise across app versions.
- DTOs should be immutable; avoid caching ORM/proxy entities or sprawling object graphs.

### 7.3. Changing DTO Versions Without Production Errors

Suppose a new release alters `priceMinorUnits` representation or adds a required field. If using the same key/prefix and the new serializer cannot read old bytes, requests fail deserialization on cache HITs.

One approach:

~~~text
Old namespace: shop:cache:v2:productCard::...
New namespace: shop:cache:v3:productCard::...
~~~

- Each app version uses its own namespace/codec.
- During rolling deploys, both versions coexist with temporarily lower hit rates.
- Let old keys expire by TTL or clean up safely; never run `KEYS *` to wipe all of Redis.
- If updates affect both old and new versions during rollout, invalidate across **all active serving namespaces** or enforce a reliable minimum revision check.
- Any prewarming must obey rate/concurrency budgets to avoid DB stampedes.

### 7.4. Key Name Collisions and Key Length

Two methods caching different business semantics under the same `cacheNames="productCard"` and identical keys can corrupt each other's values. Use separate cache names for distinct projections and test inputs sharing IDs across different tenants/locales/permissions. Overly long keys also consume Redis memory; optimize prefixes carefully **without dropping required context dimensions**.

## 8. After-DB-Commit Invalidation: RedisCacheManager Does Not Watch SQL

### 8.1. A Cache HIT Can Already Be Stale

~~~text
T0: Redis holds Product 42 revision 10, 100s TTL remaining
T1: Writer UPDATEs DB and COMMITs revision 11
T2: JVM B Redis GET productCard -> HIT revision 10
~~~

Redis does not automatically detect DB changes. If `findCard` depends on modified name, price, or category, the writer must **evict, update, or version** affected keys. For list caches, invalidate **both old and new groups** when a product changes category.

### 8.2. @CacheEvict Uses the Same Logical Key and CacheManager

~~~java
@CacheEvict(
    cacheManager = "redisCacheManager",
    cacheNames = "productCard",
    key = "#p0 + ':' + #p1 + ':' + #p2"
)
public void invalidateCard(
        String tenantId, long productId, String locale) {
    // Illustrates evicting a single entry.
}
~~~

`@CacheEvict` deletes the logical key through the `CacheManager`. `beforeInvocation` defaults to `false`, meaning eviction runs after the interceptor sees the method succeed. However, **method return does not guarantee DB COMMIT**; the ordering of transaction advice vs. cache advice must be verified.

Avoid manually constructing physical keys and calling Redis `DEL` when `Cache.evict(logicalKey)` already matches prefix/serializer config, unless justified and verified against real keys.

### 8.3. Evicting Before Commit Can Resurrect Old Data

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant C as Redis Cache
    participant R as Reader
    participant DB as Database
    W->>DB: BEGIN; uncommitted UPDATE
    W->>C: EVICT key
    R->>C: GET -> MISS
    R->>DB: SELECT -> sees rev10
    DB-->>R: Product rev10
    R->>C: SET rev10 TTL
    W->>DB: COMMIT rev11
    Note over C: Cache holds rev10 after commit
~~~

Evicting after a successful commit is usually the right starting point for cache-aside. Still, a reader that loaded rev10 **before** commit can put rev10 **after** eviction: that race requires separate protection.

### 8.4. transactionAware() — Helps Ordering, Not DB+Redis ACID

For Spring-managed transactions, compatible Spring Data Redis versions offer the builder option:

~~~java
RedisCacheManager manager =
    RedisCacheManager.builder(connectionFactory)
        .cacheDefaults(config)
        .transactionAware()
        .build();
~~~

`transactionAware()` synchronizes supported `Cache` `put`, `evict`, and `clear` operations with the Spring transaction, typically deferring them until **after-commit** when an active transaction exists.

**Limitations:**

- Does not turn **DB + Redis** into a distributed ACID transaction.
- Operations like `putIfAbsent` or `evictIfPresent` are not deferred like `put`/`evict` in the transaction-aware decorator.
- Post-commit callbacks can still hit Redis connection errors; the DB will not roll back.
- The JVM can crash **after DB commit and before Redis write/evict**, losing the side effect.
- Does not stop stale loaders from putting after invalidation, nor fix Redis replica lag.
- Behavior differs when no Spring transaction is active.
- Always verify API/semantics for your Spring Framework and Spring Data Redis versions.

Therefore, never claim `@Transactional` + `@CacheEvict` on one method makes everything safe. Test commit, rollback, exceptions, and actual invalidation timing.

### 8.5. Separating Writers and After-Commit Listeners

~~~java
@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    // Constructor omitted.
    @Transactional
    public void rename(String tenant, long id, String newName) {
        ProductChanged event =
            repository.renameAndReturnChange(tenant, id, newName);

        publisher.publishEvent(event);
    }
}
~~~

~~~java
@Component
public class ProductCacheInvalidator {
    private final CacheManager redisCacheManager;

    // Constructor omitted.
    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void afterCommit(ProductChanged event) {
        Cache cache =
            redisCacheManager.getCache("productCard");

        if (cache == null)
            throw new IllegalStateException("Missing productCard cache");

        for (String locale : event.affectedLocales()) {
            String logicalKey = event.tenantId() + ":"
                + event.productId() + ":" + locale;
            cache.evict(logicalKey);
        }
    }
}
~~~

`ProductChanged`, `affectedLocales`, and the repository are application-defined and must carry enough context to invalidate all affected projections. When the listener runs on JVM A, shared Redis L2 is evicted, while Caffeine L1 on JVMs B and C **is not automatically cleared**.

`@TransactionalEventListener(AFTER_COMMIT)` runs after commit **while the process remains alive and an active transaction exists**. It does not guarantee durability across crashes or long-lived retries.

### 8.6. Transactional Outbox When Invalidation Events Must Not Be Lost

~~~text
DB transaction:
  UPDATE Product revision 11
  INSERT outbox(ProductChanged rev11, old/new dependencies)
  COMMIT both product and outbox

Outbox relay/CDC:
  read committed events
  publish to durable stream/broker
  consumer invalidates Redis
  idempotent retries on Redis errors
  checkpoint + monitor lag
~~~

An outbox lowers the risk of **losing events** after DB commit, without making Redis and DB a single transaction. While events are queued, caches may be stale; strong read-after-write requires revision guards/bypasses or sufficiently consistent origin reads. Monitor **commit-to-invalidation lag**, retry backlogs, and stale-read SLOs.

## 9. Stale-Fill: Evicting After Commit Still Does Not Stop Slow Loaders

### 9.1. Two JVMs and One Redis Key Still Race

~~~mermaid
sequenceDiagram
    participant R as Reader JVM A
    participant D as Database
    participant W as Writer JVM B
    participant C as Redis L2
    R->>C: GET Product42
    C-->>R: MISS
    R->>D: SELECT -> rev10
    Note over R: Pause before cache put
    W->>D: UPDATE COMMIT rev11
    W->>C: EVICT Product42
    R->>C: PUT rev10
    Note over C: Rev10 written back after evict
~~~

`RedisCacheManager` does not compare business revisions to block putting older versions. Add explicit logic if your freshness contract forbids this race.

### 9.2. Mitigations to Consider

| Approach | What It Solves | Limitations |
| --- | --- | --- |
| Revision-aware key | Rev10 and rev11 occupy distinct keys | Readers must know the new revision |
| Atomic guarded put | Puts only if cache generation has not changed | Check and `SET` must be atomic in Redis |
| Minimum required revision | Rejects `loadedRevision < requiredRevision` | Watermark must be trustworthy |
| Consistent source reads | Avoids loading from lagging DB replicas | May raise source latency |
| Short bounded TTL | Caps duration of some stale windows | Does not prevent late puts |
| Cache bypass | Authoritative source for critical decisions | Costs DB/service QPS |

Never do separate `GET generation` followed by `SET value`, as a writer can interleave. Design Redis Lua/atomic operations properly; in Redis Cluster, keys in multi-key scripts/operations generally must share a hash slot.

### 9.3. Guarding Cache Put Does Not Automatically Guarantee a Fresh Response

A loader may still fetch rev10, have its guarded put rejected, and return rev10 to the user. For checkout prices or revoked permissions, **revalidate/retry from a sufficiently fresh source** before responding or fail per policy; for projections tolerating a few seconds of staleness, document that bound.

### 9.4. Replica Lag Causes Stale-Fill Even for Fresh Loaders

A loader starting after invalidation that reads a lagging DB replica behind rev11 can still load rev10. Do not check initial generation alone; compare loaded revision against required revision or route reads to a sufficiently consistent source.

## 10. Cache Stampede When Multiple JVMs Miss Redis Simultaneously

### 10.1. One Redis Key Can Still Spawn Multiple Loaders

~~~mermaid
sequenceDiagram
    participant A as JVM A
    participant B as JVM B
    participant C as Redis
    participant D as Database
    A->>C: GET hot-key
    B->>C: GET hot-key
    C-->>A: MISS
    C-->>B: MISS
    A->>D: SELECT hot-key
    B->>D: SELECT hot-key
    D-->>A: ProductCard
    D-->>B: ProductCard
    A->>C: PUT ProductCard
    B->>C: PUT ProductCard
~~~

When a hot key expires, is evicted, or is invalidated by a writer, multiple JVMs miss concurrently and query the DB. This **cache stampede** spikes DB QPS, allocations, and API p99 even when hourly hit rates look healthy.

### 10.2. @Cacheable(sync=true) Does Not Lock Cluster-Wide by Default

~~~java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productCard",
    key = "#p0 + ':' + #p1 + ':' + #p2",
    sync = true
)
public ProductCard findCard(
        String tenantId, long id, String locale) {
    return repository.loadCard(tenantId, id, locale);
}
~~~

`sync=true` asks the provider to coordinate value computation for the same key. **Never assume this annotation creates a reliable distributed lock across multiple JVMs.** Synchronization scope depends on the Spring Cache adapter, `RedisCacheWriter`, and configuration; verify with at least **two independent JVMs/processes**.

Typically `sync=true` requires a single cache, disallows `unless`, and carries restrictions on combining cache operations. A slow loader can stall many waiting requests: enforce deadlines and bounded source loads.

### 10.3. Choose Mechanisms by Root Cause

| Mechanism | Helps With | Limitation |
| --- | --- | --- |
| Local single-flight | Coalesces threads for same JVM and key | Does not cover other JVMs |
| Distributed load coordination | Cuts cluster-wide duplicate loaders | Lease/owner/fencing must be solid; does not prevent stale-fill |
| TTL jitter | Spreads expiry of **many keys** | Does not solve stampedes on a single hot key |
| Early refresh | Reduces cold misses on hot keys | Needs refresh/source QPS bounds |
| Bounded DB fallback | Prevents DB floods on Redis timeout | May need to reject/fail fast |
| Generation/revision guard | Blocks putting stale snapshots | Responses may still be stale without revalidation |

If 1,000 **distinct keys** miss together, per-key single-flight does not reduce total loader count. Bound preload candidates, in-flight source queries, retries, and queues. Never stretch TTL just to raise hit rates when freshness disallows it.

## 11. Distinguishing MISS vs. Redis ERROR in Spring Applications

### 11.1. Four Distinct Read Outcomes

| Outcome | Meaning | Behavior |
| --- | --- | --- |
| Valid Redis HIT | Key has DTO fresh per policy | Return DTO |
| Redis MISS | Key absent, expired, evicted, or invalidated | Load origin within budget |
| Redis GET ERROR/TIMEOUT | No reliable response received | Bounded fallback or fail per policy |
| INVALID/STALE payload | Deserialization error or insufficient revision | Do not return bad value; emit metric and refresh |

**A timeout is not a MISS.** If every Redis GET timeout triggers unbounded DB queries, a Redis outage can take down the DB.

### 11.2. Redis SET OOM Can Happen After a Successful DB Load

~~~text
Redis GET -> MISS
Database SELECT -> ProductCard rev11
Redis SET -> OOM (cache put failed)
~~~

When Redis is purely a **read-acceleration cache**, the app may return the valid DB value, record the cache write failure, and throttle subsequent loads. However, when Redis holds mandatory locks, idempotency records, or queues, never ignore write errors and report business success.

A `maxmemory-policy` like `noeviction` or a policy finding no eviction candidates causes Redis to reject writes. `maxmemory` is not a container RSS hard limit; the process also uses buffers, fragmentation, and allocator overhead.

### 11.3. CacheErrorHandler Needs Explicit Policies

Spring Cache supports `CacheErrorHandler` to handle GET/PUT/EVICT/CLEAR exceptions. To bypass Redis for read-only caches:

- Ensure source fallbacks have concurrency/rate limits and deadlines.
- Track Redis GET errors separately from normal cache misses.
- Do not catch and swallow all `RuntimeException`s, which can mask logic or authorization errors.
- On cache PUT failures, decide whether returning the origin value complies with the contract.
- **Never silently swallow EVICT errors after DB commits**: Redis can keep serving stale copies across all JVMs.
- Test timeouts, OOMs, serialization errors, and Redis failovers on your exact client/version.

Provider errors can propagate to API callers unless explicitly handled; do not assume `@Cacheable` retries or ignores errors by default.

### 11.4. Freshness Governs Fallbacks

~~~text
Descriptive content tolerating up to 30s staleness:
    Redis error -> read source within budget
    Stale-if-error only if data type allows

Revoked permissions or checkout transaction prices:
    Redis error -> authoritative source or fail closed
    Never use stale cache as sole decision source
~~~

Choose error policies based on Redis's role and data sensitivity rather than applying one global "ignore all errors" handler.

## 12. Connecting to Redis Across Multiple Instances and Redis Cluster

### 12.1. RedisConnectionFactory Does Not Replace Topology Configuration

`RedisCacheManager` relies on `RedisConnectionFactory` to send commands through the client. Spring Boot commonly configures Lettuce via its starter, yet **standalone**, **Sentinel**, and **Redis Cluster** each require matching configuration.

| Deployment | Characteristics | What to Check |
| --- | --- | --- |
| Standalone | Single Redis node | Endpoint, timeout, single-point-of-failure risk |
| Primary/replica | Replicas follow primary, usually async | Replica lag, failover, potential lost cache writes |
| Sentinel | Monitoring/failover of primary and replicas | Client discovery and reconnect support |
| Redis Cluster | Keys sharded across hash slots | Cluster-aware client, MOVED/ASK, per-shard memory |

In Cluster mode, all JVMs share **one logical namespace**, but keys distribute across multiple nodes. One shard can hit eviction/OOM while others have free RAM; monitor Redis memory and errors per shard rather than cluster-wide totals alone.

### 12.2. Redis Replica Lag and Failover Affect Cached Data

Replication is typically asynchronous. A cache put or evict on the primary may not reach a replica before failover. Reading from a lagging replica can return old or missing values. For reconstructible caches, losing an entry may behave like a harmless MISS; **resurrecting a stale value** after failover can be more dangerous.

Never treat Redis persistence/replication as synchronous with the origin DB transaction. For strict freshness, use revision/version guards and sufficiently fresh origin reads.

### 12.3. Hash Slots and Atomic Multi-Key Operations

Redis Cluster requires multi-key operations/scripts to target keys in the same hash slot. For guarded puts pairing value and generation:

~~~text
product:{t17:42}:generation
product:{t17:42}:value
~~~

The hash tag `{t17:42}` maps both keys to the same slot. However, putting all keys of a huge tenant under one hash tag creates a **hot slot**. Co-locate only when atomic multi-key operations require it, and verify load distribution.

### 12.4. Network Latency: Redis GET Is Not a Local Caffeine HIT

~~~text
T_redis_client_get =
    queue wait / connection acquisition
  + encode key/command
  + network RTT
  + Redis queue/command execution
  + deserialize payload
~~~

Redis server `SLOWLOG` does not measure client connection waits, TLS/proxy overhead, or network RTT. Depending on Lettuce configuration, Redis connections may be multiplexed; **do not assume every GET borrows a dedicated physical socket**. Use client-side timers/traces, Redis `INFO`, and network metrics to pinpoint bottlenecks.

### 12.5. N GETs in One Request Can Trigger N Round Trips

If an endpoint invokes 50 `@Cacheable` calls to fetch 50 products, it can trigger 50 separate Redis lookups rather than automatically batching into `MGET`. A dedicated cache gateway can batch/pipeline known keys:

~~~text
1. Build logical keys with proper tenant/locale.
2. Use Cluster-compatible MGET/pipelining.
3. Identify MISSes and perform bounded batch origin loads.
4. Perform guarded puts by revision/generation.
5. Return responses in order with authorization enforced.
~~~

`MGET` has slot constraints on Redis Cluster; pipelining does not make multiple commands an atomic transaction. Large batches increase payload size, codec CPU, Redis queuing, and p99. Benchmark realistic requests before replacing `@Cacheable` paths.

## 13. Adding Caffeine L1 Requires Dedicated Coherence Design

### 13.1. Shared RedisCacheManager Differs from Two-Tier Near-Caching

~~~text
Redis-only:
  Controller -> Spring Cache proxy -> RedisCacheManager -> Redis

Intended two-tier:
  Controller -> Cache adapter -> Caffeine L1
                         |MISS
                         v
                      Redis L2
                         |MISS
                         v
                      Database
~~~

The two models are not equivalent. Declaring both `CaffeineCacheManager` and `RedisCacheManager` and wrapping them in `CompositeCacheManager` mainly looks up caches sequentially across managers; it **does not automatically provide L1→L2 read-through, population, or invalidation fan-out**.

### 13.2. Why Can L1 Stay Stale Even After L2 Is Evicted?

~~~text
JVM A L1: Product42 rev10
JVM B L1: Product42 rev10
Redis L2: Product42 rev10

Writer A: DB COMMIT rev11; DEL Redis key
JVM B:    L1 HIT rev10, never checks Redis
~~~

If B misses the L1 deletion event, B keeps serving old values repeatedly. Use invalidation events, sufficiently short L1 TTLs, and revision/coherence gates matching freshness requirements. Redis Pub/Sub notifies online subscribers quickly **but does not replay messages missed while offline**; reconnect handling must clear, replay, or verify revisions when missed events are unacceptable.

### 13.3. Two Tiers Reduce RTT at the Cost of Multiplied RAM

If each JVM holds 100 MiB of hot data in Caffeine, 20 JVMs retain ~2 GiB of local RAM before metadata/GC overhead, alongside serialized copies in Redis L2.

L1 can save thousands of Redis GETs/s, but measure:

- Caffeine hit rate, live retained heap, and GC pause time.
- Remaining Redis GET QPS and RTT.
- Invalidation, refresh, and propagation overhead.
- Stale-read rates and missed events.
- Redis key/value memory, network bytes, and replica count.

Never maximize L1 hit rates by skipping invalidation. When consistency matters more than network RTT, omitting L1 for certain cache names can be the right call.

### 13.4. Group Eviction or Full Cache Clear Requires Extra Care

`@CacheEvict(allEntries=true)` or `Cache.clear()` on a Redis-backed cache can affect many keys. Depending on Spring Data Redis version and cache writer configuration, clearing may scan/fetch matching keys to delete them; some strategies take considerable time or spike Redis load on large keyspaces.

Never assume `clear()` is $O(1)$ or atomic. For large namespaces, consider:

- Invalidating **exact affected keys/groups** instead of clearing everything.
- **Generation-based namespaces** when swapping dataset generations cleanly.
- If bulk clearing is truly necessary, verify `RedisCacheWriter` batching/`SCAN` strategies, Cluster support, and versioned batch limits.
- Bound source rewarming to avoid DB query bursts.
- Measure Redis latency, `evicted_keys`, source QPS, and keyspace size afterward.

Never run `KEYS *` to "quickly wipe" a busy or multi-app production Redis; it can block/overload Redis and delete unintended data.

### 13.5. Keys and Values Must Have Proper Security

- Connect to Redis over private networks with ACLs and TLS per policy.
- Never put tokens, passwords, emails, or unnecessary raw PII in cache keys.
- Enforce authorization on both cache HIT and MISS paths.
- Key prefixes do not replace Redis ACLs or memory isolation.
- Tenant-specific cached prices must never leak to another tenant due to under-scoped keys.
- Never colocate Redis sessions, idempotency keys, or locks under `allkeys-lru` unless losing them to eviction is acceptable.

When Redis is strictly a performance cache, prefer designs where entries can be lost safely and rebuilt from the origin. For mandatory business state, separate its role/deployment and never apply cache-aside "ignore Redis errors" policies.

## 14. Observing RedisCacheManager and Measuring Operational Impact

### 14.1. Hit Rate Alone Does Not Prove a Good Cache

Suppose an endpoint serves 2,000 GET requests/s, previously hitting the DB once per request. With Redis caching, the app reports a 90% hit rate:

~~~text
GET API                     = 2,000 requests/s
Cache HIT                   = 2,000 × 90% = 1,800/s
Cache MISS                  = 2,000 × 10% = 200/s

If each MISS runs 1 DB query without retries:
    Expected DB read QPS ≈ 200/s
    DB reads saved ≈ 1,800/s
~~~

This is an **illustrative example**, not a benchmark. If a MISS runs multiple SQL queries, triggers stampedes/retries, or batches, actual DB QPS differs. Redis GETs also add network RTT, serializer CPU, memory cost, and error handling. Measure **API p95/p99, DB QPS, Redis QPS, and freshness** before claiming improvement.

### 14.2. Metrics Per Layer

| Layer | Metrics | Question |
| --- | --- | --- |
| HTTP API | Request p50/p95/p99, timeouts, error rate | Are users seeing faster responses? |
| Spring Cache | Get HIT/MISS/ERROR by cache name | Which caches are helping? |
| Redis client | GET/SET/EVICT duration, connection wait, retries | How much do RTT/pooling/codecs cost? |
| Redis server | CPU, `used_memory`, `used_memory_rss`, `maxmemory` | Is RAM and server headroom sufficient? |
| Redis keyspace | `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys` | Is Redis expiring or evicting heavily? |
| Origin DB | Query QPS, p99, pool wait | Is the cache reducing origin load? |
| Correctness | Invalidation lag, stale-read violations, revision mismatches | Is data fresh and properly scoped? |
| Stampede | Concurrent loaders, duplicate source loads | Are MISS bursts overloading the DB? |
| Application JVM | Heap, allocations, GC pauses when L1 is used | Is L1 worth its RAM cost? |

Redis `INFO stats` reports **Redis-instance-level** hits/misses, which do not map 1:1 to a single `@Cacheable` method, especially on shared Redis instances. `RedisCacheManager` statistics enabled via API/version may be **local to each app instance**, not cluster-wide; verify aggregation scope before combining.

Never use `productId`, arbitrary tenant IDs, raw cache keys, or `eventId` as **metric labels**: high cardinality explodes series counts and risks leaking data. Use bounded-cardinality labels like cache name, operation, outcome, route template, and environment.

### 14.3. Diagnostic Redis Commands

~~~redis
INFO stats
INFO memory
INFO clients
INFO commandstats
SLOWLOG GET 10
TTL shop:cache:v3:productCard::t17:42:vi-VN
MEMORY USAGE shop:cache:v3:productCard::t17:42:vi-VN
~~~

`TTL` returns remaining seconds (`-1` means key exists with no expiration; `-2` means key does not exist). Redis `expired_keys` increments when keys expire; `evicted_keys` increments when Redis evicts keys due to memory policy. Application `DEL` does not increment either counter by default.

`MEMORY USAGE` estimates bytes for **one key**, useful for investigating large values; never run it per request. `SLOWLOG` measures server-side execution only, excluding network RTT and JVM connection waits. Never run `MONITOR` or `KEYS *` casually on busy production Redis.

### 14.4. Measure Latency Outside the Proxy/Gateway, Not Just Inside the Method Body

On a `@Cacheable` HIT, the method body is skipped. A `Timer` placed **only inside the method body** measures primarily MISS/source loads and misses cache HIT latencies.

Measure outside the Spring proxy or cache adapter, combining HTTP histograms and Redis client metrics. Example PromQL with classic Prometheus histograms if the app exports `http_server_requests_seconds_bucket`:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

Metric names, labels, and histogram styles depend on Micrometer/Prometheus versions and configuration; verify against Actuator/exporter output. Never average per-JVM p99 values and call it cluster p99: aggregate raw observations or compatible histograms before computing percentiles.

### 14.5. Memory Pressure Has Two Main Failure Modes

| Outcome | Redis Response | Signal |
| --- | --- | --- |
| Key evicted | Subsequent GET returns MISS | `evicted_keys/s` rises |
| Redis rejects writes | SET fails with OOM | Error replies / failed cache puts |
| Key TTL expires | GET returns MISS | `expired_keys/s` rises |
| Redis process OOMKilled | Timeouts / reconnects / restarts | Container/host OOM event |
| Key deleted by writer | GET returns MISS | Invalidation events/logs; expired/evicted unchanged |

Never increase TTL to fix eviction churn without studying the working set; longer TTLs **retain cold keys longer**, worsening hot-key evictions. Size `maxmemory` with headroom below RSS/container limits because buffers and fragmentation sit outside key payload usage.

### 14.6. Latency SLO and Freshness SLO Must Coexist

An illustrative contract:

~~~text
Latency SLO:
    >= 99% of GET /products/{id}/card
    complete successfully in <= 150 ms over 30 days.

Freshness SLO:
    At most 30 seconds after DB commit of a ProductCard change,
    measured reads do not serve older revisions beyond the bound.

Security invariant:
    Never return values belonging to another tenant/permission scope.
~~~

Thresholds are educational examples, not defaults. Financial data or revoked permissions may require far stricter guarantees. Always report timeouts/5xx and sample counts alongside percentiles; never strip failed requests to make latency look cleaner.

### 14.7. Alert on Real Impact

- API breaching latency SLO / error budget, or rising timeout rates.
- Redis connection errors, GET timeouts, or SET failures.
- `evicted_keys/s` rising alongside cache MISSes and DB QPS.
- `expired_keys/s` spiking when many keys share the same TTL boundary.
- Growing outbox backlog or commit→invalidation lag.
- Redis shard memory nearing limits, replica lag, or failovers.
- Caffeine L1 missed invalidations and stale reads exceeding policy.

Optimizing `RedisCacheManager` means **cutting origin cost and tail latency within the correctness budget**, not chasing a single Redis server metric.

## 15. Integration Testing RedisCacheManager: One JVM Is Not Enough

### 15.1. Real Redis Is Required for Critical Behaviors

Unit tests mocking `CacheManager` prove a service invokes expected collaborators, but **cannot verify** Redis key prefixes, serializers, TTLs, `maxmemory`, network errors, Redis Cluster behavior, or cross-JVM sharing.

This lesson uses three testing layers:

| Test Layer | Goal | Does Not Prove |
| --- | --- | --- |
| Service/repository unit test | Business logic, key contract, invalidation decisions | Redis TTL/codec/network |
| Spring integration test with real Redis | Proxy + `RedisCacheManager` + serializer + TTL | Cross-process sharing if single context |
| Multi-instance / fault test | Two JVMs, concurrent misses, failover, lost events, DB commit | Production performance if workload is tiny |

Never swap Redis for a fake `Map` and claim remote shared caching has been verified.

### 15.2. Testcontainers with Isolated Redis

Use Testcontainers or a dedicated test Redis instance. Gradle example:

~~~groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
}
~~~

Skeleton test configuring a dynamic Redis endpoint:

~~~java
@Testcontainers
@SpringBootTest
class RedisCacheIntegrationTest {

    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.2-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add(
            "spring.data.redis.port",
            () -> REDIS.getMappedPort(6379));
    }

    @Autowired ProductQueryService query;
    @Autowired CacheManager redisCacheManager;
    @Autowired CountingProductRepository repository;

    @BeforeEach
    void isolateCache() {
        Cache cache = redisCacheManager.getCache("productCard");
        if (cache == null) throw new AssertionError("Missing cache");
        cache.clear(); // Isolated test Redis only.
        repository.resetReads();
    }

    @Test
    void sameKeyUsesCachedResult() {
        ProductCard first =
            query.findCard("t17", 42L, "vi-VN");
        ProductCard second =
            query.findCard("t17", 42L, "vi-VN");

        assertEquals(first, second);
        assertEquals(1, repository.readCount());
    }
}
~~~

**This is a skeleton**: add imports, Testcontainers/Docker runtime, `CountingProductRepository` implementation, Spring test beans, and isolation. The image tag is an **illustrative pinned test version**; pin/upgrade per organizational standards and verify compatibility rather than assuming it is the latest Redis release. Never run `cache.clear()` against a shared or production namespace to reset integration tests.

Testing via `new ProductQueryService(...)` bypasses the Spring proxy and does not exercise `@Cacheable`. Likewise, self-invocation inside the same bean bypasses proxy-mode caching.

### 15.3. Testing Keys, Tenant Isolation, TTL, and Serializers

For `findCard("t17", 42, "vi-VN")`:

1. Call once; verify repository reads once and returns the expected result.
2. Call again with the same key before TTL; verify repository count stays unchanged.
3. Call `t18:42:vi-VN`: must not reuse `t17`'s value.
4. Call `t17:42:en-US`: produces a separate entry if localized output differs.
5. Inspect the physical key in **test Redis** for prefix `shop:cache:v3:productCard::`.
6. Check `TTL` falls within the configured range and is not `-1`.
7. After expiry, verify reloads occur without fragile sleeps; use bounded timeouts and polling in tests.
8. Test serializer round-trips for both `ProductCard` and `CategoryProductIds`.
9. Inject an old-schema or corrupted entry into test Redis; verify decode failures follow policy instead of returning bad DTOs.

Isolate tests because cache entries are **shared state**. Avoid running parallel tests sharing prefixes/keys and drawing false conclusions from cross-test evictions. Use per-suite prefixes or dedicated Redis containers.

### 15.4. Testing Two Spring Boot Instances Sharing Redis

A real verification test:

~~~text
Start JVM A and JVM B:
  same Redis endpoint
  same cache prefix/version
  same serializer/DTO contract
  same cache name "productCard"
  each instance has its own repository counter

1. JVM A: findCard(t17, 42, vi-VN)
   -> MISS, loads source, populates Redis

2. JVM B: findCard(t17, 42, vi-VN)
   -> Redis HIT, JVM B repository counter does not increment

3. JVM A: DB COMMIT updates rev11 + invalidates Redis
   -> key evicted per contract

4. JVM B: findCard(t17, 42, vi-VN)
   -> MISS or version validation, loads rev11

5. Verify callbacks and metrics,
   ensuring no stale reads breach the SLO.
~~~

A single `@SpringBootTest` running two threads in **one context** is not a complete test of sharing across process boundaries. Use two real Spring contexts with independent connections, or two processes/containers to test rollouts, networking, and failover.

### 15.5. Testing Real Transaction Commits and Rollbacks

A Spring test annotated `@Transactional` on the **test method** usually rolls back at the end of the test; `@TransactionalEventListener(AFTER_COMMIT)` listeners may never execute. Use `TransactionTemplate` or a writer API that genuinely commits transactions:

~~~java
transactionTemplate.executeWithoutResult(status -> {
    commandService.rename("t17", 42L, "New Name");
});

// After the transaction has committed:
// assert the Redis cache entry was invalidated per policy.
~~~

This is an illustrative pattern: in real code, verify the transaction manager and that the service participates in the transaction. For async or outbox-based listeners, wait with a bounded timeout and track event lag instead of assuming instantaneous subscriber execution.

Scenarios to cover:

- **Commit success** → invalidates/updates the entry and dependent groups.
- **Rollback** → never publishes uncommitted values; avoids unnecessary evictions.
- **Crash after commit before Redis DEL** → in-process events can be lost; outbox/retry or guards protect per requirements.
- **Duplicate/out-of-order events** → invalidation must be idempotent and never let older versions overwrite newer ones.

### 15.6. Deterministic Stale-Fill Ordering Tests

Use latches/barriers instead of arbitrary `Thread.sleep`:

~~~java
CountDownLatch loadedOld = new CountDownLatch(1);
CountDownLatch resumePut = new CountDownLatch(1);

// Inside the test loader:
long generation =
    cacheCoordinator.currentGeneration("t17", 42L);

ProductCard old =
    repository.loadFromPrimary("t17", 42L, "vi-VN");

loadedOld.countDown();

if (!resumePut.await(5, TimeUnit.SECONDS))
    throw new AssertionError("Loader did not resume");

boolean accepted =
    cacheCoordinator.putIfGenerationMatches(
        "t17", 42L, generation, old);
~~~

The coordinator thread awaits `loadedOld`, lets the writer COMMIT rev11 and bump generation/invalidate, then releases `resumePut`. Expect `accepted == false` and ensure subsequent reads do not serve rev10 beyond allowed staleness.

`cacheCoordinator` is an **application-built abstraction**, not a built-in `RedisCacheManager` API. Generation checking + put must be atomic at the shared cache tier and obey hash-slot rules in Redis Cluster. Protect not only the cache write from rev10, but also the loader's HTTP response if business rules disallow serving stale data.

### 15.7. Fault Injection Only on Dedicated Test Redis

| Failure | How to Simulate | Expectation |
| --- | --- | --- |
| Redis GET timeout | Network drop / fault proxy | Correct error policy, bounded fallback |
| Redis SET OOM | Test Redis `noeviction` + memory pressure | Record cache write failure; never report fake put success |
| Redis key eviction | Test Redis `maxmemory`/allkeys policy | Misses handled safely, DB not flooded |
| Redis restart/failover | Restart test Redis / swap primary | Client reconnects, budgeted timeouts/retries |
| Simultaneous key TTL expiry | Preload many keys with same TTL | Source limiter and jitter/refresh control spikes |
| Multi-JVM MISS on same hot key | Multi-process barrier | Duplicate loader QPS stays within budget |
| L1 subscriber offline | Drop invalidation channel | Reconnect/clear/revision protects freshness |
| DB replica lag | Stub replica returning old snapshot rev | Never populate revisions below required |
| Schema-invalid value | Write incompatible bytes in test Redis | Never return corrupt DTO or swallow errors endlessly |
| Wide cache clear | Clear many keys on test Redis | Bounded rewarm, API stays up |

Never alter `CONFIG SET maxmemory`, run `FLUSHALL`, or inject faults on production/shared Redis just to pass tests. Evaluate **tail latency and error counts**, not just repository call counts.

## 16. Comprehensive Lab Exercise and Deployment Checklist

### 16.1. Context

Build a Spring Boot application with two JVMs sharing one Redis and a source database:

~~~text
Product(id, tenantId, name, categoryId, revision)
GET   /products/{id}/card?locale=vi-VN
GET   /categories/{id}/product-ids?sort=newest
PATCH /products/{id}/name
PATCH /products/{id}/category
~~~

Two caches:

| Cache Name | Value Type | Logical Key | Illustrative TTL |
| --- | --- | --- | --- |
| `productCard` | `ProductCard` | tenantId:productId:locale | 2 minutes |
| `categoryIds` | `CategoryProductIds` | tenantId:categoryId:sort | 30 seconds |

The DB is the authoritative source; Redis is a performance cache that can lose entries without losing business data. TTLs are illustrative: real bounds depend on the freshness SLO. When a product changes category, invalidate **both the old and new category groups**, not just product details.

### 16.2. Practice Tasks

1. **Create project:** add Spring Cache, Spring Data Redis, and Actuator; configure Redis endpoints/credentials via environment variables without committing secrets.
2. **RedisCacheManager bean:** configure `productCard` and `categoryIds` with prefix `shop:cache:v3:`, distinct TTLs, and compatible typed serializers.
3. **Read methods:** annotate both methods with `@Cacheable`, including tenant, ID, and locale/sort in keys.
4. **Spring proxy:** test calls through Spring beans, contrast with self-invocation, and explain why the method body may skip on HITs.
5. **Shared cache:** JVM A MISS→populate, JVM B HITs Redis without querying the DB.
6. **Data isolation:** Tenant A/B sharing IDs and different locales produce properly scoped keys/values; authorization remains enforced.
7. **Expiration:** verify Redis key prefix and real TTL; test reads after expiration and bound origin load.
8. **Writer:** COMMIT DB first, then invalidate product details and affected category lists; rollbacks never publish new data.
9. **Durability:** simulate a crash after commit before eviction; evaluate outbox/retries/revision validation where event loss is unacceptable.
10. **Concurrency:** send 100 requests for one hot key, then 100 distinct keys; measure duplicate DB loads, `sync=true`, and source limiters.
11. **Stale-fill:** force a rev10 loader to put late after writer commits rev11; atomic guards must reject the stale snapshot.
12. **Failures:** simulate Redis GET timeouts, SET OOM, restarts/failovers, and replica lag; handle per data policy.
13. **Monitoring:** measure per-cache HIT/MISS/ERROR, Redis client latency, DB QPS, API p99, outbox lag, and stale-read violations.
14. **Cost analysis:** compare uncached, Redis, and Redis+Caffeine L1 (if used); state RAM, network RTT, DB load, and coherence trade-offs.
15. **Report:** document cache topology, serializers, TTLs, namespaces, key contracts, unresolved risks, and test results.

### 16.3. Effectiveness Report Table

| Metric | Uncached | RedisCacheManager | Redis + Caffeine L1 (if applicable) |
| --- | --- | --- | --- |
| Offered/completed requests/s | Measure | Measure | Measure |
| API p50/p95/p99 | Measure | Measure | Measure |
| Request errors/timeouts | Measure | Measure | Measure |
| DB read QPS / query p99 | Measure | Measure | Measure |
| Cache hit/miss/error per tier | N/A | Measure | Measure |
| Redis GET/SET latency & QPS | N/A | Measure | Measure |
| Redis memory/RSS/evictions | N/A | Measure | Measure |
| JVM heap/GC if L1 used | N/A | Measure JVM | Measure |
| Commit→invalidation lag | N/A | Measure | Measure |
| Stale reads exceeding SLO | Measure | Measure | Measure |
| Estimated RAM/network cost | Measure | Measure | Measure |

"Measure" cells are intentionally blank; do not mistake lesson examples for real benchmarks. Test cold starts, warm steady state, TTL boundaries, multi-JVM deploys, update bursts, Redis timeouts, and failovers separately. **Never exclude failed requests from latency/availability metrics just to improve charts.**

### 16.4. Integration Troubleshooting Table

| Symptom | Possible Cause | Verification Check |
| --- | --- | --- |
| Method always queries DB | Missing `@EnableCaching`, self-invocation, non-proxied object | Test bean calls via Spring context |
| Two JVMs do not share HITs | Different endpoint, prefix, cache name, or key serializer | Compare logical and physical keys |
| Redis key exists yet deserialize fails | Incompatible DTO schema or codec | Test typed JSON serializer and versioned namespace |
| Cache creates unbounded keys | Key contains requestId/timestamp or non-canonical inputs | Check cardinality and key contract |
| Cross-tenant HIT | Key missing tenant/permission scope | Test cross-tenant access and authorization |
| Still serving old rev after DB COMMIT | Delayed/lost event, stale L1, replica lag | Measure commit→invalidation lag and revisions |
| Old value reappears after EVICT | Stale-fill race | Barrier test and atomic guarded put |
| Redis timeouts stall API | Retries without deadlines, client queue, DB fallback flood | Trace/pooling/breaker/source limiter |
| SET OOM while GET still HITs | Redis memory full / no room for writes | `INFO memory`, `maxmemory`, Redis error logs |
| High hit rate yet p99 stays flat | Network RTT, N+1 GETs, codec CPU, or huge payloads | HTTP/Redis traces + histograms |
| Constant eviction/expiration | Capacity, TTL, or admission mismatched to workload | Redis stats, working set, TTL distribution |
| Caffeine L1 serves stale rev | JVM missed invalidation | Fan-out/replay/coherence policy |
| `@CacheEvict` fails to delete key | Wrong logical key, prefix, or advice | Use same `CacheManager` and `Cache.evict` |
| Cache clear triggers DB storm | Clearing whole namespace with unbounded rewarm | Bounded refresh, targeted invalidation |
| `AFTER_COMMIT` listener doesn't fire in test | Test method rolled back | Commit explicitly via `TransactionTemplate` |

### 16.5. Self-Check Questions

- How does the Spring Cache abstraction differ from `RedisCacheManager`?
- How does shared Redis reduce duplicate reads across multiple JVMs?
- Does a Redis GET miss automatically run SQL?
- How does declaring a custom `RedisCacheManager` bean affect auto-configuration?
- Why should two cached value types use separate serializers/schemas?
- How do `entryTtl` and `maxmemory-policy` enforce two distinct constraints?
- Will two instances with the same logical key but different prefixes (`v2` vs. `v3`) hit each other's entries?
- Why can a `@Cacheable` HIT skip the method body and any authorization checks placed inside it?
- What risks arise if a key omits tenant, locale, or permission scope?
- Does `@Transactional` + `@CacheEvict` guarantee Redis eviction happens after DB COMMIT?
- Does `transactionAware()` turn Redis and the database into a single atomic transaction?
- Does an `AFTER_COMMIT` listener protect against losing events on JVM crashes?
- Which gap does a transactional outbox close, and which does it leave open?
- Why does Redis L2 `DEL` not automatically invalidate Caffeine L1 on other JVMs?
- Does `sync=true` guarantee a single cluster-wide loader?
- How can a rev10 loader still put after a writer COMMITs rev11 and evicts?
- Does blocking stale cache puts guarantee responses are never stale?
- How does Redis `GET ERROR` differ from Redis `MISS`, and how should each be handled?
- Does a Redis `SET OOM` after the DB already returned a valid value necessarily have to fail the API?
- Why do multiple `@Cacheable` invocations not automatically become one Redis `MGET`?
- Which metrics prove `RedisCacheManager` **cuts p99 and DB QPS while still meeting freshness SLOs**?

**Conclusion:** Within **Spring Integration**, `RedisCacheManager` extends Spring's Cache abstraction to **shared Redis** so multiple JVMs reuse read results. Proper integration requires configuring `RedisConnectionFactory`, cache names, versioned prefixes, serializers, TTLs, and capacity to fit the workload; using `@Cacheable`/`@CacheEvict` with consistent keys and proper Spring proxies; and controlling commit/invalidation boundaries, cache stampedes, stale-fills, Redis timeouts, and OOMs. Measure **API p95/p99, DB QPS, Redis RTT/memory, cache hit/miss/error rates, and freshness** together so `DATA_CACHING` lowers latency and origin load while protecting **correctness, freshness, and capacity**.
