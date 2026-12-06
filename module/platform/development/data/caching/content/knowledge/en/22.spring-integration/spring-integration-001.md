# Environment-Specific Cache Configuration in Spring Boot

> **Chapter:** Spring Integration  
> **Module:** DATA_CACHING  
> **Focus:** Properly configuring caches across local, test, staging, and production environments using Spring Boot profiles, Spring Cache, Caffeine, and Redis; preserving performance, correctness, freshness, capacity, and operability across every environment.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish provider configuration (Caffeine, Redis, NoOp), policy configuration (TTL, eviction, refresh, serializer), and the data contract (cache key, revision, invalidation).
2. Organize `application.yml` and `application-{profile}.yml` files to properly configure local, unit test, integration test, staging, and production environments.
3. Understand the scope of `@EnableCaching`, `@Cacheable`, `CacheManager`, and Spring Boot auto-configuration; avoid custom beans accidentally disabling `spring.cache.type`.
4. Separate connection timeout, Redis command timeout, request deadline, source fallback, and security/secret management.
5. Configure TTL, cache names, key prefix, serializer, Caffeine memory budget, and region-specific policies according to the requirements of each data group.
6. Test proxy caching, cache hit/miss, Redis serialization, after-DB-commit invalidation, loader races, and cross-JVM consistency.
7. Evaluate using Caffeine L1 combined with Redis L2 without treating `CompositeCacheManager` as an automatic two-tier cache.
8. Plan canary/rollback, metrics, and failure testing when changing providers or changing cache policies.

## 1. Why Must Cache Configuration Differ by Environment?

A Spring Boot service reads a product catalog through a method:

```java
@Cacheable(
    cacheNames = "productSummary",
    key = "#tenantId + ':' + #productId + ':' + #locale"
)
public ProductSummary read(
        String tenantId,
        String productId,
        String locale) {
    return repository.load(tenantId, productId, locale);
}
```

This same method can go through very different processing paths:

- **Local:** Caffeine in a single JVM; hits incur no Redis network hop.
- **Unit test:** NoOp CacheManager; every method call executes the source logic.
- **Integration test:** Isolated Redis to verify key prefix, TTL, serializer, and exception paths.
- **Staging:** Redis topology closely matching production, used to run benchmarks and fault tests.
- **Production:** multiple JVMs, Redis HA/Cluster or Caffeine L1 + Redis L2, with load limits and explicit staleness requirements.

The differences do not only affect latency. For example:

1. A local key missing tenant may not expose a bug because the developer only uses a single tenant.
2. Production serves multiple tenants; the same key causes wrong data to be returned.
3. Unit tests using NoOp may always read the DB and fail to detect an incorrect key.
4. Staging using a different serializer from production may cause value deserialization failures during a rolling upgrade.
5. Production uses a 15-minute TTL while the DB commits every 30 seconds, leading to stale data.
6. A Redis timeout is interpreted as a cache miss, sending all requests straight to the DB during an outage.

**The goal is to change the caching storage mechanism per environment without changing the correctness and security constraints of the business logic.**

## 2. Three Layers of Configuration Decisions

| Layer | Questions to Answer | Can It Differ Across Environments? |
| --- | --- | --- |
| **Data contract** | What does the key contain? Does the value have a revision? Who is the authoritative source? When is invalidation needed? | Not arbitrarily; any change requires migration |
| **Cache policy** | TTL, maximumSize/Weight, refresh, negative cache, stale fallback, timeout | Yes, but mandatory SLOs must be preserved |
| **Deployment** | Caffeine/Redis, endpoint, cluster nodes, TLS/ACL, pool, client options | Yes, based on infrastructure and operational capacity |

An important rule: `spring.cache.redis.time-to-live=2m` only sets the Redis cache entry lifetime at the provider level; it does not determine source revision or guarantee against returning a result older than a DB commit that just occurred.

```mermaid
flowchart TD
    A["API request"] --> B["Spring caching proxy / Read coordinator"]
    B --> C{"Environment provider/config"}
    C --> D["Caffeine local"]
    C --> E["Redis remote"]
    C --> F["NoOp test"]
    D --> G["DB/upstream on miss"]
    E --> G
    F --> G
    H["Cache key, revision, and source contract"] --> B
    I["Profiles, typed properties, TLS/timeout"] --> C
```

## 3. Environment Selection Matrix

| Environment | Starting Choice | Rationale | Must Verify |
| --- | --- | --- | --- |
| Local | Small Caffeine | Fast, minimal dependencies | Key scope, TTL, mutable objects |
| Unit test | NoOp/fake | Deterministic business logic | Does not replace real cache tests |
| Integration test | Redis container | Real network/serialization/TTL | Isolation and proxy testing |
| Staging | Prod-like Redis/Cluster | Test load, failover, rollout | Separate namespace and credentials |
| Production | Measured Caffeine/Redis/HA/Cluster/hybrid | Meets SLOs and capacity | Source freshness, cost, p99, outage |

This matrix is only a starting point for discussion. If a production service runs on a single JVM with a small hotset, local-only Caffeine may be optimal. If local development needs to verify Redis Lua scripts or hash slots, a local Redis container is necessary.

**Do not turn pod count into the sole criterion for choosing Redis Cluster.** Sharding is needed when the memory or throughput of a single primary becomes a real bottleneck and key distribution allows scaling.

## 4. Spring Cache Abstraction: Who Handles What?

Spring Cache provides annotations and interfaces, such as:

- `@Cacheable`: checks the cache first; on a valid hit, the source method may not run.
- `@CachePut`: runs the method and then puts the result via advice.
- `@CacheEvict`: removes mappings by key or by the declared scope.
- `CacheManager`: looks up and provides caches by name.
- `Cache`: abstraction for lookup, put, evict, and get-with-loader.

The actual provider decides:

- Storage location and network transport.
- TTL/expiry, eviction/admission, capacity.
- Serialization and schema.
- Concurrency/sync semantics.
- Handling of nulls, errors, and refresh.
- Scope: single local JVM or multiple JVMs.

**Spring Cache does not automatically create a shared transaction with the DB, does not automatically send invalidations to every pod, and does not automatically guarantee read-your-writes.**

### @EnableCaching

```java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CacheFeatureConfiguration {
}
```

This annotation enables caching advice. When using the common Spring AOP proxy mode, the method must be called through the proxy; self-invocation such as `this.read(...)` can bypass caching advice.

## 5. Spring Boot Auto-Configuration and spring.cache.type

In systems using Spring Boot cache auto-configuration, common properties include:

```yaml
spring:
  cache:
    type: caffeine
```

or:

```yaml
spring:
  cache:
    type: redis
```

or:

```yaml
spring:
  cache:
    type: none
```

| Type | Intended Behavior | Pitfall |
| --- | --- | --- |
| `caffeine` | Cache in the JVM heap | Not shared across pods |
| `redis` | Cache using Redis ConnectionFactory | Redis network, serializer/TTL, outage |
| `none` | NoOp CacheManager | Unit tests miss cache key/invalidation bugs |

**Important:** if the application already declares a custom `CacheManager` bean, Spring Boot auto-configuration may back off, and changing `spring.cache.type` will not automatically replace that custom bean. Similarly, having the Redis dependency on the classpath is not enough to assert that all cache annotations definitely use Redis.

### Choose a Single Source of Truth

There are two valid strategies:

1. **Pure auto-config:** use `spring.cache.type` and provider properties when requirements are simple.
2. **Custom CacheManager:** manage beans with `@Profile` or `@ConditionalOnProperty` when complex per-region policies or serialization are needed.

Do not mix both ambiguously and guess which manager gets selected by classpath order.

## 6. Organizing application.yml and Profile-Specific Files

A common layout:

```text
src/main/resources/
    application.yml
    application-local.yml
    application-staging.yml
    application-prod.yml

src/test/resources/
    application-test.yml
    application-redis-it.yml
```

- The shared file keeps non-risky defaults.
- Profile-specific files override only values appropriate to that environment.
- Deployment selects the profile via environment/CLI/external config.
- Unit and integration tests explicitly select their own profile.
- Multiple profiles active at the same time can cause conflicting properties or bean conditions; validate this.

Local run example:

```bash
java -jar product-service.jar --spring.profiles.active=local
```

Deployment example:

```text
SPRING_PROFILES_ACTIVE=prod
```

Do not put `spring.profiles.active=prod` inside `application-prod.yml` itself to self-activate it. In modern Spring Boot, activation and profile-specific config must be declared in valid syntax and locations.

## 7. Safe Shared Configuration in application.yml

```yaml
spring:
  application:
    name: product-service
  cache:
    cache-names:
      - productSummary
      - tenantConfig

app:
  cache:
    schema-version: v3
    product-max-staleness: 30s
    config-max-staleness: 10m
```

These `app.cache.*` properties are **custom application properties**; Spring Boot does not automatically interpret them as TTL or revision rules. A bean must read these properties and enforce the policy.

For example:

- `schema-version` affects the key/value format.
- `product-max-staleness` is the business limit from source commit if the system actually measures/enforces it.
- `config-max-staleness` is not necessarily a Redis TTL.

**Do not claim a 30-second staleness bound merely because a property with that name exists.** There must be source revision checks, invalidation, expiry, and fault handling ensuring the read path complies.

## 8. application-local.yml: Bounded Caffeine

```yaml
spring:
  cache:
    type: caffeine
    cache-names:
      - productSummary
      - tenantConfig
    caffeine:
      spec: maximumSize=2000,expireAfterWrite=30s,recordStats
```

Explanation:

- `maximumSize` limits the number of entries per Caffeine's policy, not exact bytes on the heap.
- `expireAfterWrite` is the lifetime from a successful cache write; it is not a staleness bound measured from DB commit.
- `recordStats` enables statistics on properly configured caches.
- One shared spec can be applied to both cache regions.

If `productSummary` needs a 30-second TTL while `tenantConfig` needs 15 minutes, **a single shared Caffeine spec is not enough**. You must register separate cache regions or an appropriate custom CacheManager.

### Do Not Create Caches Per Request

```java
// Do not use this to share a cache across requests:
public ProductSummary read(ProductKey key) {
    var cache = Caffeine.newBuilder().maximumSize(1000).build();
    return cache.get(key, repository::load);
}
```

The snippet above creates a new cache on every call; the cache may be thread-safe but provides virtually no data reuse. Use a singleton bean/CacheManager with a clear lifecycle.

## 9. application-test.yml: NoOp Is Useful but Easily Hides Bugs

```yaml
spring:
  cache:
    type: none
```

NoOp helps test business methods without being masked by cached results from a previous call. However, it does not verify:

- Missing tenant or locale in key name/format.
- Accurate hit/miss behavior.
- TTL/eviction.
- Redis serialization/deserialization.
- `@CacheEvict` or `@CachePut`.
- Concurrent loads/single-flight.
- Cross-instance invalidation.

**Separate unit tests using NoOp from integration tests using a real cache.** If a custom CacheManager bean is still created in tests, `spring.cache.type=none` may fail to switch the provider. Assert the actual manager in the Spring context rather than only reading the property.

## 10. application-staging.yml: Isolated Redis

```yaml
spring:
  cache:
    type: redis
    redis:
      time-to-live: 2m
      cache-null-values: false
      use-key-prefix: true
      key-prefix: "staging:product-service:v3:"
  data:
    redis:
      host: ${STAGING_REDIS_HOST}
      port: ${STAGING_REDIS_PORT:6379}
      connect-timeout: 1s
      timeout: 250ms
```

The example uses the `spring.data.redis` namespace of corresponding Spring Boot versions. **Always check the configuration metadata against the exact version in use**; some older versions use a different namespace, and TLS/client options may also differ.

Staging should have:

1. A dedicated Redis or infrastructure isolated by network/ACL/credentials.
2. A key prefix containing environment, service, and schema version.
3. Serializers matching production.
4. TTL/timeouts close to production if testing performance/freshness.
5. Monitoring for Redis commands, timeouts, source fallback, and stale age.
6. Controlled fault injection without affecting production.

Merely placing a `staging:` prefix on the same production Redis **is not a sufficiently strong security isolation measure**.

## 11. application-prod.yml: Redis with Deadlines and Security

```yaml
spring:
  cache:
    type: redis
    redis:
      time-to-live: 2m
      cache-null-values: false
      use-key-prefix: true
      key-prefix: "prod:product-service:v3:"
  data:
    redis:
      host: ${PROD_REDIS_HOST}
      port: ${PROD_REDIS_PORT}
      username: ${PROD_REDIS_USERNAME}
      password: ${PROD_REDIS_PASSWORD}
      connect-timeout: 1s
      timeout: 250ms
      ssl:
        enabled: true
```

Variables are injected at deployment time; credentials **must never be committed to the repository**. TLS/ACL/certs/endpoints must match the managed provider, and property keys must be verified against the Spring Boot version.

This is a **simple Redis provider** configuration example and does not yet include:

- Different per-region TTLs.
- Revision fencing and after-DB-commit invalidation.
- A Caffeine L1 in front of Redis.
- Retry/circuit breaker/source load budget.
- Assurance that Redis Cluster/Sentinel is properly configured.
- Value serializers safe for rolling deployments.
- Staleness SLOs from the database.

**Do not treat a valid YAML file as proof that the cache architecture is correct.**

## 12. Cluster, HA, and Standalone Must Be Distinguished

| Redis Topology | Primary Need | What to Verify |
| --- | --- | --- |
| Standalone | Shared cache on one primary | Capacity, endpoint, restart policy |
| Primary–replica + Sentinel | HA/discovery/failover | Sentinel-aware client, async replication |
| Managed Redis HA | Managed-service HA | Provider failover/endpoint/TLS policy |
| Redis Cluster | Sharded across 16,384 hash slots | Slot routing, MOVED/ASK, multi-key constraints |

Example Cluster configuration in Spring Boot format:

```yaml
spring:
  cache:
    type: redis
  data:
    redis:
      cluster:
        nodes:
          - ${REDIS_NODE_1}
          - ${REDIS_NODE_2}
          - ${REDIS_NODE_3}
      connect-timeout: 1s
      timeout: 250ms
```

The env vars hold `host:port` of seed nodes. The Redis server **must actually be running in Cluster mode** with proper slot ownership and network addressing; merely declaring seed nodes on the client does not turn standalone into Cluster.

A replica only replicates the primary's dataset; it does not increase the logical keyspace. If the application only needs HA for a dataset that fits on one primary, Redis HA may be a better fit than Cluster. **Sharding does not cure a single hot key** and does not make DB + cache transactions atomic.


## 13. Secrets, TLS, and Environment Access Control

Do not store real passwords in source files:

```yaml
# Anti-pattern: do not commit credentials to YAML.
spring:
  data:
    redis:
      password: "production-password-here"
```

Use a secret manager/Kubernetes Secret/Vault and proper rotation procedures. Secrets can be exposed via environment variables or mounted files, while still restricting read permissions and avoiding logging.

Required measures:

1. Local/test environments do not use production Redis.
2. Staging and production have distinct ACL credentials.
3. Connections must use TLS as required, verifying certificates and hostnames; do not disable verification to bypass test errors.
4. Network policies/security groups allow only authorized workloads to reach Redis.
5. Do not log Redis URIs containing passwords, or raw keys/values containing sensitive info or tokens.
6. Secret rotation must account for connection pooling/reconnect and rolling restarts.
7. Key prefixes are only namespaces, **not a security boundary** if ACLs still permit reading other keys.
8. Verify whether cached data requires encryption at rest, retention limits, or persistence rules under organizational policy.

Do not set fallbacks like `${PROD_REDIS_HOST:localhost}` in production if that hides configuration errors; missing host configuration should fail fast when the service requires Redis.

## 14. Property Precedence: Files Can Be Overridden

Spring Boot reads configuration from many sources, such as packaged YAML, external config, environment variables, command-line arguments, and test property sources. Higher-precedence sources can override settings in `application-prod.yml`.

Example:

```text
application-prod.yml:
  spring.data.redis.timeout = 250ms

Environment:
  SPRING_DATA_REDIS_TIMEOUT = 100ms

CLI:
  --spring.data.redis.timeout=80ms
```

In many common Boot setups, CLI overrides environment, and environment overrides packaged files; however, the exact order also depends on Config Data imports and deployment mechanisms. **Measure/verify the effective configuration at startup**, rather than only reviewing YAML in Git.

Some anti-patterns:

- Activating `local,prod` simultaneously and ending up with two CacheManager beans.
- Using one property name for multiple purposes (e.g., `timeout` mistaken for TTL).
- Placing `spring.profiles.active` inside a profile-specific document.
- Overriding schema version without changing the key namespace.
- Using dynamic external config while the cache instance still holds the old TTL from startup.
- Copying staging credentials or endpoints into production via deployment templates.

**Startup validation:** check active profiles, CacheManager type, cache region names, valid TTLs, namespace, and Redis mode. Never log secrets.

## 15. Typed Application Policy with @ConfigurationProperties

Instead of scattering hardcoded TTLs across many beans, use a configuration object:

```java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.cache")
public record CachePolicyProperties(
    Duration productTtl,
    Duration tenantConfigTtl,
    long localMaximumEntries,
    Duration maximumAllowedStaleness
) {}
```

Register with Spring:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(CachePolicyProperties.class)
public class CachePolicyRegistration {}
```

And configuration data:

```yaml
app:
  cache:
    product-ttl: 30s
    tenant-config-ttl: 15m
    local-maximum-entries: 20000
    maximum-allowed-staleness: 30s
```

**Mandatory note:** `app.cache.*` are custom properties. They **do not automatically control** Caffeine or Redis unless a configuration bean consumes these values.

Validate at startup or using Bean Validation:

- TTL is greater than 0 and does not exceed approved bounds.
- Max entries/weight is bounded.
- Production namespace is non-empty.
- No two conflicting environments are active together.
- Critical regions are registered and have a source policy.
- Profiles requiring Redis have appropriate endpoints and credentials.

A typed bean makes the system easier to test, but does not change providers automatically without explicit selection logic.

## 16. Auto-Config or Custom CacheManager?

**Auto-configuration** makes sense if:

- Each environment uses one provider.
- All cache regions can share the same TTL/eviction config.
- No special value serializer or per-region policy is needed.
- No two-tier cache is needed.

**Custom CacheManager** is usually needed if:

- `productSummary` has a 30-second TTL while `tenantConfig` has 15 minutes.
- Cached values use different serializers/schemas.
- Key prefixes include environment/service/version.
- Undeclared cache names should be rejected.
- Caffeine regions have different sizes/weights/refresh rules.
- A multi-level coordinator or special read guard is needed.

**Principle:** there must be a single primary mechanism selecting the cache provider. If a `RedisCacheManager` bean is created unconditionally in code, adding `spring.cache.type=caffeine` to local YAML may not make local use Caffeine.

Custom beans can be made conditional:

```java
@Configuration
@EnableCaching
public class CacheSelectionConfiguration {

    @Bean
    @Profile("local")
    CacheManager localCacheManager() {
        return buildCaffeineManager();
    }

    @Bean
    @Profile({"staging", "prod"})
    CacheManager remoteCacheManager(
            RedisConnectionFactory connectionFactory) {
        return buildRedisManager(connectionFactory);
    }
}
```

This is an **architectural code skeleton**: the two builder methods are implemented by the application. Full imports are needed for real use, and behavior must be verified when no profile or multiple profiles are active. If you want NoOp testing via `spring.cache.type=none`, tests must ensure custom beans do not override that choice.

You can use `@ConditionalOnProperty(prefix="app.cache", name="provider", havingValue="redis")` instead of profiles, while still validating that two providers cannot be enabled simultaneously.

## 17. RedisCacheManager: TTL and Prefix Per Cache Region

A global property:

```yaml
spring:
  cache:
    redis:
      time-to-live: 5m
```

is insufficient if each region needs a different TTL. Example configuring `RedisCacheManager` directly:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Bean
public CacheManager cacheManager(RedisConnectionFactory factory) {
    RedisCacheConfiguration base =
        RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofMinutes(5))
            .disableCachingNullValues()
            .computePrefixWith(name ->
                "prod:product-service:v3:" + name + "::");

    Map<String, RedisCacheConfiguration> regions = Map.of(
        "productSummary",
        base.entryTtl(Duration.ofSeconds(30)),
        "tenantConfig",
        base.entryTtl(Duration.ofMinutes(15))
    );

    return RedisCacheManager.builder(factory)
        .cacheDefaults(base)
        .withInitialCacheConfigurations(regions)
        .disableCreateOnMissingCache()
        .build();
}
```

This code illustrates how to **attach different policies per region**, not a complete production configuration. It does not yet configure a value serializer or inject the prefix via properties.

**Production must add:** a typed serializer with an appropriate schema/version; do not rely on default Java native serialization when untrusted data is possible. Check builder APIs against your project's Spring Data Redis version.

Common mistakes:

- Hardcoding `prod` and letting this bean run in staging.
- A typo in a region name causes the manager to auto-create a cache with an unintended default TTL.
- Two `@Cacheable` methods write different value types into the same region.
- Setting TTL too long for frequently updated source data.
- Using a value serializer that supports dynamic polymorphic types without an allowlist.
- Forgetting to check the Redis key prefix during a rolling schema upgrade.

### TTL Is Not a Freshness SLO

A Redis cache value written with a 5-minute TTL can still serve stale data if the DB commits a new revision 1 second later and invalidation is delayed. Redis TTL only bounds age from cache write **under assumptions about the load path**; it does not prove the source has not changed.

## 18. Caffeine: Each Cache Region May Need Different Policies

If local or prod L1 holds multiple data types, a single shared Caffeine spec is not always appropriate.

Example with custom caches:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;

@Bean
CacheManager caffeineManager() {
    CaffeineCacheManager manager = new CaffeineCacheManager();
    manager.setAllowNullValues(false);

    manager.registerCustomCache(
        "productSummary",
        Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build()
    );

    manager.registerCustomCache(
        "tenantConfig",
        Caffeine.newBuilder()
            .maximumSize(500)
            .expireAfterWrite(Duration.ofMinutes(15))
            .recordStats()
            .build()
    );
    return manager;
}
```

This snippet requires a Spring Framework version supporting `registerCustomCache`. If the API differs in your project version, use the corresponding verified registration method.

Remember:

- `maximumSize` is an entry count, not exact RAM bytes.
- `maximumWeight`/`weigher` helps when values vary greatly in size, though weights are estimates.
- `refreshAfterWrite` requires a suitable loading cache/loader; it is not a cron job that refreshes automatically.
- Caffeine in one JVM is not shared across 12 pods.
- A mutable cached object can be modified by multiple threads even though the map container is thread-safe.

Once a custom `CaffeineCacheManager` bean is declared, do not expect Spring Boot's `spring.cache.caffeine.spec` to automatically override every custom cache you manually register.

## 19. Key Prefix and Tenant Scope: Correctness Over Brevity

A logical format should represent the inputs that change the result:

```text
{environment}:{service}:{keySchema}:{cacheRegion}:{tenant}:{id}:{locale}

prod:product-service:v3:productSummary:t42:p17:vi-VN
```

Spring Redis cache has a prefix mechanism per cache name; custom prefix configuration should avoid duplicating the region name or creating incompatible keys between releases.

| Component | Role |
| --- | --- |
| Environment | Operational namespace; does not replace network isolation |
| Service | Separates keys across systems |
| Key schema version | Transitions key/input format |
| Cache region | Policy and value type |
| Tenant | Prevents returning another tenant's data |
| Locale/currency | Separates content variants |
| Permission scope | Required if the result depends on access rights |
| Source revision | Metadata about the source record; does not replace key schema |

SpEL example:

```java
@Cacheable(
    cacheNames = "productSummary",
    key = "#tenantId + ':' + #productId + ':' + #locale"
)
public ProductSummary find(String tenantId, String productId,
                           String locale) {
    return repository.load(tenantId, productId, locale);
}
```

**A bug omitting tenant from the key can cause cross-tenant data leakage.** A short TTL or Redis Cluster does not fix this identity bug. Do not cache tokens/PII in raw keys or logs unless necessary.

## 20. Serializer: Caffeine Objects Differ from Redis Bytes

In Caffeine, the app can hold a reference to a Java DTO. With Redis, data crosses the network and must be serialized, requiring a clear policy:

- Payload schema/version.
- Java record/class compatibility.
- Added/removed/renamed fields.
- Decimal precision, timestamp/timezone, null/missing handling.
- Type metadata and deserialization security.
- Data read by multiple application versions during a rolling deploy.
- Memory/network size and encode/decode CPU cost.

**Do not rely on a default serializer without knowing what it is.** In Spring Data Redis, native Java serialization may be the default in some configurations, which is unsuitable for untrusted payloads, inflexible for cross-version migration, and poses security risks.

One option is schema-specific JSON/binary with a DTO allowlist, a `schemaVersion` in the envelope, and a version in the key namespace. Avoid enabling unrestricted polymorphic deserialization.

### Migration History

```text
Code A reads key v2, value DTO v2
Code B reads key v3, value DTO v3

During rolling deploy:
  A and B may coexist.
After rollback:
  A must still have a valid read path.
```

If the same key `productSummary:t42:p17` holds an incompatible new value type, old pods can fail deserialization. Use versioned key schemas, backward-compatible serializers, or controlled migrations.

**A deserialization error is not `NOT_FOUND`.** Never cache an exception as a negative lookup.

## 21. @Cacheable, @CachePut, @CacheEvict, and Correctness

```java
@Cacheable(cacheNames = "productSummary", key = "#tenantId + ':' + #id")
public ProductSummary read(String tenantId, String id) { ... }

@CachePut(cacheNames = "productSummary",
          key = "#result.tenantId + ':' + #result.id")
public ProductSummary updateAndReturn(...) { ... }

@CacheEvict(cacheNames = "productSummary",
            key = "#tenantId + ':' + #id")
public void invalidate(String tenantId, String id) { ... }
```

This example only illustrates annotation semantics, not a complete transactional implementation.

- `@Cacheable` may skip invoking the method on a hit.
- `@CachePut` runs the method and puts the result into the cache.
- `@CacheEvict` removes mappings by key/cache.
- For update methods, keys across read/update/delete must share the same format.
- With DB transactions, cache updates can run out of commit order if advisor/transaction boundaries are not designed clearly.
- A failed Redis evict after DB commit can leave stale entries behind.
- An in-flight loader can still put an old revision after invalidation.

**Do not treat @CachePut/@CacheEvict as proof that DB + Redis form an ACID transaction.**

## 22. After-Commit Invalidation: Durability Must Be Considered

One way to express intent to invalidate after DB commit:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ProductCacheInvalidator {
    private final ProductCachePort cache;

    public ProductCacheInvalidator(ProductCachePort cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        cache.invalidate(event.tenantId(), event.productId());
    }
}
```

This assumes the event is properly published within the transaction, and `ProductCachePort` and `ProductChanged` are defined by the application.

**Limitations:**

- JVM crash between DB commit and listener execution → the event/invalidation can be lost.
- A local listener does not automatically notify all other JVMs.
- Consumers can receive duplicate or out-of-order events.
- An old loader that already read rev10 can still complete after rev11 commits.
- Redis cache and the DB remain two separate state systems.

For business cases that must not lose events, use a transactional outbox with idempotent consumers, retries, source revision/generation, and reconciliation. An outbox does not solve every race if cache population still performs blind `SET`s.

## 23. sync=true Is Not Automatic Distributed Single-Flight

```java
@Cacheable(
    cacheNames = "productSummary",
    key = "#tenantId + ':' + #productId",
    sync = true
)
public ProductSummary read(String tenantId, String productId) {
    return repository.load(tenantId, productId);
}
```

`sync=true` asks the cache provider to coordinate concurrent misses per key according to API capabilities. Caffeine can coalesce same-key loaders within **one cache instance**.

It does not automatically:

- Coalesce cold misses for the same key across 10 pods.
- Limit 10,000 **distinct keys** missing simultaneously.
- Protect the source during a Redis outage.
- Prevent an old loader from putting data older than the source revision.
- Create a distributed lock for Redis-backed CacheManagers in all configurations.

**Separate per-key coalescing from the global source-load budget.** One mechanism reduces duplicate loads for the same key; the other prevents the DB from being overwhelmed by many keys or many instances.

## 24. L1 Caffeine + L2 Redis Does Not Happen Automatically via CompositeCacheManager

A multi-manager configuration:

```java
new CompositeCacheManager(caffeineManager, redisManager);
```

does not automatically create the read pipeline:

```text
Caffeine MISS -> Redis HIT -> populate Caffeine -> return
```

`CompositeCacheManager` basically selects/delegates to a cache by name and provider order. Achieving true L1→L2 requires a tested read coordinator or custom cache adapter.

A sensible read path:

```mermaid
flowchart TD
    A["Read(key, minRevision)"] --> B{"L1 Caffeine valid?"}
    B -- "Yes" --> Z["Return"]
    B -- "No" --> C{"Redis L2 valid?"}
    C -- "Yes" --> D["Populate L1 with appropriate deadline/version"]
    D --> Z
    C -- "MISS" --> E["DB load within source budget"]
    C -- "ERROR" --> F["Bounded fallback or fail fast"]
    E --> G["Version-aware publish"]
    G --> Z
    F --> H["Do not turn ERROR into NOT_FOUND"]
```

Points to resolve before deployment:

1. L1 and L2 have different TTLs and do not automatically propagate remaining TTL.
2. Caffeine across multiple JVMs does not automatically receive Redis invalidations.
3. Redis replicas can lag even if L1 refill succeeds.
4. DB publication delay can leave both tiers stale.
5. Cache errors must distinguish MISS/STALE/ERROR.
6. All publish paths must guard against revision regression.
7. When L2 is unavailable, full traffic must not fall through to the DB unbounded.


## 25. Multi-Tier TTL: Do Not Re-Mint Stale Data's Lifetime Improperly

A scenario:

```text
t=0s   DB rev10, Redis L2 stores rev10 with 30s TTL
t=1s   DB COMMIT rev11, but invalidation arrives late
t=28s  JVM A Caffeine L1 misses, GETs Redis rev10 with 2s TTL left
t=28s  App accidentally grants L1 a fresh 60s TTL for rev10
t=30s  Redis rev10 expires
t=70s  Caffeine A can still hit rev10 if unguarded
```

This is the problem of **extending a stale copy's lifetime across tiers**. Distinguish:

- `cacheWrittenAt`: timestamp of the put operation at the current tier.
- `remainingTtl`: remaining lifetime at the tier read from.
- `sourceRevision`: version from DB/upstream.
- `sourceUpdatedAt`: source update timestamp if clocks are reliable enough.
- `minimumRevision`: constraint requested by the caller.
- `maxStaleness`: business policy limit after source update.

If lifetime from L2 must be bounded, do not reset a full L1 TTL when reading an almost-expired Redis entry. However, **remaining Redis TTL does not prove the DB has not changed**; read-your-writes and source freshness require separate versioning/invalidation.

A short TTL can reduce *mapping lifetime*, but if a loader keeps fetching stale data from a DB replica/Redis and refreshing TTL, source age can still exceed expectations.

## 26. Caffeine Expiration and Refresh Are Not Configured Like Redis

A Caffeine loading cache might use:

```java
LoadingCache<ProductKey, ProductSummary> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofMinutes(2))
        .expireAfterWrite(Duration.ofMinutes(10))
        .build(repository::load);
```

Distinguish:

- `refreshAfterWrite`: an entry old enough becomes eligible for refresh when accessed or triggered via API; **it is not a scheduled job refreshing every key**.
- `expireAfterWrite`: after the threshold, the entry is no longer valid as a cache hit per policy.
- `expireAfterAccess`: idle expiry; a continuously read hot key will not reload new source data via access expiry alone.
- Refresh may serve the old value while loading from source, if that old value is still policy-compliant.
- A failed refresh must not endlessly extend the old copy's TTL.
- The refresh path needs an executor/source budget and version guard.

The Spring Cache annotation `@Cacheable` **does not automatically create a `LoadingCache`** just because `spring.cache.caffeine.spec=refreshAfterWrite=...` is set. Proper loader/provider integration and testing on actual Spring/Caffeine versions are required.

**Do not apply refresh identically to display data and transactional decisions.** Serving stale during refresh improves p99 but violates the freshness contract of critical data.

## 27. Redis Connection Timeout Is Not Command Timeout

A request can spend time on:

1. DNS/TCP/TLS connection establishment.
2. Pool acquisition (if using borrowed connections).
3. Redis command request/response.
4. Serialization/deserialization.
5. App queue/executor.
6. Source fallback.
7. Response mapping.

```text
HTTP deadline: 350ms
  Parse + auth:          25ms
  Pool wait (if any):    25ms
  Redis GET:             90ms
  DB fallback:          150ms
  Response + margin:     60ms
  ---------------------------
  Illustrative total:   350ms
```

This is a **single pipeline processing budget**, not five independent timeouts. Each step must use the **remaining deadline time**. Do not start a 150 ms DB fallback when the caller only has 20 ms left.

### Lettuce vs. Jedis

- Lettuce typically multiplexes regular commands over a shared native connection; pooling one connection per HTTP thread is not necessarily required.
- Common Jedis synchronous APIs borrow connections from a pool and must return them via try-with-resources.
- Pool acquire timeout differs from Redis command timeout.
- Redis server idle-client timeout differs from client GET timeout.
- Redis Cluster involves topology/redirects; a GET may have to switch nodes.
- TLS and reconnect storms need dedicated budgets and monitoring.

**Do not blindly increase pool size or timeouts when p99 rises.** If Redis is CPU- or network-saturated, increasing concurrent work can worsen failures.

## 28. Redis Errors Differ from Cache Misses: Protect DB Fallback

A Redis GET can yield:

| Result | Meaning | Handling |
| --- | --- | --- |
| Valid hit | Value exists, matches schema/revision | Return or populate L1 |
| Miss | Key is genuinely absent/expired | Allow source load within budget |
| Stale | Value exists, revision too low | Fallback to primary/source per minRevision |
| Timeout | Unknown whether GET returned valid state | Error path/circuit breaker; do not fake 404 |
| Deserialize error | Incompatible/corrupted payload | Bounded bypass/repair, alert |
| Connection failure | Redis unavailable | Valid L1, bounded source fallback, or fail fast |
| Valid negative hit | Source confirmed non-existence | Return 404 within appropriate scope/TTL |

Suppose:

- 20,000 API lookups/s.
- Caffeine L1 hit rate 75%.
- Redis L2 hit rate 92% of L1 misses.

Normally:

\[
Q_{\mathrm{L2}}=20{,}000(1-0.75)=5{,}000/s
\]

\[
Q_{\mathrm{DB}}=5{,}000(1-0.92)=400/s
\]

If Redis suffers an outage and all 5,000 L1 misses/s fall straight through to the DB, source load increases **12.5x**. With a DB able to tolerate only 800 extra reads/s, the entire pipeline can collapse before Redis recovers.

### Protections

- Valid L1 hits can still be served.
- Bounded circuit breaker and retry budget.
- Global/per-JVM/per-tenant source QPS budget.
- Per-key single-flight within the JVM, plus distributed coordination when needed.
- Never retry Redis timeouts endlessly.
- Bounded queues and load shedding when permits are exhausted.
- Only serve stale if business rules permit.
- Sensitive data must read an authoritative source or fail closed.

**Do not switch profiles from Redis to NoOp as an automatic production fallback** without calculating DB capacity.

## 29. Health, Readiness, and Liveness: Redis Failure Rarely Warrants JVM Restart

In production, during a Redis outage:

- APIs not dependent on cache can keep running.
- Caffeine L1 can continue serving partial hits.
- Endpoints requiring current revisions may need to return errors.
- The source DB may have a small fallback budget.
- Mass-restarting pods wipes warm L1 caches and creates additional cold misses.

Distinguish:

| Signal | Question |
| --- | --- |
| **Liveness** | Is the process/JVM alive and able to operate? |
| **Readiness** | Is the instance eligible to receive routed traffic? |
| **Redis health** | Are Redis connections/commands operating properly? |
| **App degraded mode** | Which functions remain safe when Redis fails? |
| **Source health** | Does the DB/upstream still have headroom for fallback? |

Spring Boot Actuator health indicators are useful, but **a green Redis health check does not prove cached data is fresh**, and a red check does not necessarily mean the JVM must be killed.

Design liveness/readiness around the service contract rather than tying liveness to every Redis PING.

## 30. Metrics: Observe Every Layer and Effective Config

| Group | Metric or Data | Purpose |
| --- | --- | --- |
| Effective config | Active profiles, CacheManager type, cache regions | Confirm runtime provider/policy |
| Caffeine | Hits/misses/load time/evictions | Measure local effectiveness and memory pressure |
| Redis | GET/SET p95/p99, timeouts, reconnects | Measure network/server costs |
| Pool | Active/idle/waiters/borrow time | Distinguish pool exhaustion from slow server |
| Cluster | MOVED/ASK, slot owner, replication lag | Detect topology changes |
| L1/L2 | Conditional hit rates | Know how many requests actually hit Redis/DB |
| Source | DB QPS, query p99, connection pool | Keep fallback within budget |
| Consistency | Stale-served, revision rejected, event lag | Measure correctness |
| JVM | Heap/GC pause, allocation rate | L1 impact |
| API | Requests/s, p50/p95/p99, errors | Final SLO |

Do not put Redis keys, raw user IDs, product IDs, or tokens into metric labels due to high cardinality and PII risks.

### Example Trace

```text
HTTP GET /products/17    152ms
  Caffeine L1 lookup       0.2ms
  Redis pool wait          8ms
  Redis GET               90ms
  Decode/validation        7ms
  Source load              0ms (Redis hit)
  Map response            12ms
  Other/queue             34.8ms
```

If Redis p99 rises, the cause may be pooling, network, serialization, server CPU, or cluster redirects. **Do not increase TTL just because GET is slow** if the cause is connection setup or large payloads.

## 31. Unit Tests Using NoOp: What Should They Verify?

In business logic tests that do not depend on caching, you can enable:

```java
@SpringBootTest
@ActiveProfiles("test")
class ProductBusinessTest {
    // The test profile configures spring.cache.type=none
    // when no custom CacheManager intervenes.

    @Test
    void businessLogicRunsIndependentlyOfCache() {
        // Assert business results from repository fixtures.
    }
}
```

Assert:

1. The actual `CacheManager` is of the expected type in the test context.
2. Business methods return correct results without hits.
3. Validation/authorization still execute along the cached method path.
4. No side effects depend on assuming the method runs only once.
5. Tests do not connect to production infrastructure.

**Limitation:** NoOp does not test cache hits, key scope, eviction, or serialization. Do not use it as proof that caching behavior is correct.

## 32. Redis Integration Tests with Testcontainers

A JUnit 5 + Testcontainers skeleton:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
@ActiveProfiles("redis-it")
class RedisCacheIntegrationTest {
    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>("redis:7-alpine")
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                     () -> redis.getMappedPort(6379));
        registry.add("spring.cache.type", () -> "redis");
    }

    @Test
    void cacheRoundTripEvictionAndRevision() {
        // Call via Spring proxy, source spy, CacheManager.
        // 1st call -> source, 2nd -> Redis hit.
        // UPDATE -> invalidate, then read correct revision.
    }
}
```

This is a **test skeleton**, without fixtures/service assertions. Ensure:

- Pin the Redis image version/digest per project standards rather than letting it drift.
- Compatible Testcontainers/JUnit/Spring Boot dependencies.
- `CacheManager`/serializer/key prefix configured in the `redis-it` profile.
- Redis container is isolated; clean up keys by namespace.
- Actually test hit/miss and invalidation through the Spring proxy.
- Test TTL via PTTL with margin, avoiding flaky sleeps/races.
- If production uses Redis Cluster, add cluster/reshard/failover suites; a standalone Redis container does not test MOVED/ASK.

**Never use a production Redis endpoint in CI**, even just to read test keys.

## 33. Testing Spring Proxy and Self-Invocation

A very common mistake:

```java
@Service
class ProductService {
    @Cacheable(cacheNames = "productSummary", key = "#id")
    ProductSummary read(String id) {
        return repository.load(id);
    }

    ProductSummary readInternally(String id) {
        return this.read(id); // May bypass the caching proxy.
    }
}
```

In common Spring proxy mode, calls via `this` inside the same bean do not go through the proxy, so caching advice may not execute. Tests calling a POJO directly also fail to exercise advice.

Integration tests should:

1. Inject the service from the Spring context.
2. Call the method through the proxy from another bean.
3. Count repository loads on the first and second calls.
4. Update/invalidate keys via real proxy/event paths.
5. Verify the returned revision after writes.
6. Test with keys from two different tenants to ensure no cross-tenant leakage.

Do not assert only that a response succeeded once; cache key bugs often surface only on the second call with different inputs.

## 34. Testing TTL: Caffeine Fake Ticker Does Not Apply to Redis

With Caffeine, time can be controlled in unit tests:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Cache;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong now = new AtomicLong();
Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(now::get)
    .expireAfterWrite(Duration.ofSeconds(10))
    .build();

cache.put("K", "V");
now.set(Duration.ofSeconds(9).toNanos());
// getIfPresent(K) is a hit.
now.set(Duration.ofSeconds(10).toNanos());
// getIfPresent(K) is no longer a valid hit.
```

Redis TTL is managed by the Redis server, so a Caffeine `ticker` cannot advance Redis time. For Redis integration tests:

- Read `PTTL` right after set and assert a reasonable range.
- Use short TTLs with realistic margins rather than arbitrary sleeps near a 1 ms boundary.
- Verify expiry for each cache region.
- Verify `NOT_FOUND`/negative cache if present.
- Test slow loaders after invalidation, not only expiration.
- Test source revisions to prove read-your-writes.

**A passing TTL test does not prove after-commit invalidation or data freshness.**

## 35. Testing Concurrency, Stampedes, and Source Load Budgets

There are at least three scenarios:

**A. Same key within one JVM**

```text
100 threads -> get(K) simultaneously
            -> expect only one load per API/provider capability
            -> callers may wait on the same computation
```

**B. Many different keys**

```text
1000 threads -> get(K1...K1000), all cold
             -> 1000 source loads may be triggered
             -> requires a global budget/queue bound
```

**C. Multiple JVMs**

```text
10 pods miss K simultaneously
 -> Each local Caffeine has its own single-flight
 -> Multiple loads to Redis/DB can still occur
```

Use `CountDownLatch`/controlled Futures to orchestrate races instead of relying on `Thread.sleep`. Test:

- Loader A reads rev10, writer commits rev11 and invalidates, A completes late.
- Invalidation event arrives after a cache refresh.
- DELETE followed by CREATE of the same ID while a negative cache entry remains in L2.
- 10,000 unique keys expiring together.
- Redis outage threatening to send all L1 misses straight to the DB.
- Source semaphore out of permits: requests must fail/shed per policy.

A thread-safe cache does not automatically guarantee source consistency or bounded DB QPS.

## 36. Staging Failure Injection Must Mirror Production

| Failure | What Must Be Observed |
| --- | --- |
| Slow or unresponsive Redis | Client timeout and HTTP deadline |
| Redis primary failover | Reconnect, cache miss, source fallback |
| Redis Cluster reshard | MOVED/ASK, multi-key, p99 |
| Redis replica lag | Minimum revision/read-your-writes |
| Lost invalidation event | Repair/reconcile and stale SLO |
| Serialization mismatch between releases | Schema compatibility/rollback |
| Cold Caffeine L1 after restart | Redis/DB refill budget |
| Hot key eviction | Stampede/single-flight |
| Bulk simultaneous key expiry | Global source QPS |
| Staging secret rotation | Connection lifecycle, no leaked secrets |
| Slow source DB during Redis failure | Load shedding/fail-fast |
| Pool exhausted | Do not wait past API deadline |

**Never run destructive/availability-breaking fault injection in production to prove configuration correctness.** Use staging or test environments with bounded impact and clear rollback.

## 37. Hot-Reloading Config: Startup Beans Do Not Auto-Mutate

Changing YAML/ConfigMap/environment variables while the JVM is running **does not automatically** alter a Caffeine cache built at startup:

- TTL/`maximumSize` may already be baked into the builder/cache.
- `RedisCacheManager` may already have created cache regions with old config.
- `ConnectionFactory` may still hold old hosts/credentials.
- Rolling deployments may have pods running simultaneously with two policies.
- Spring Cloud Config refresh/custom dynamic config has specific semantics and does not automatically update every cache object.

Categorize accordingly:

| Configuration | What to Check on Change |
| --- | --- |
| Redis endpoint/TLS | ConnectionFactory reconnect/restart |
| Cache type | Bean selection/restart |
| Serializer | Schema compatibility and key namespace |
| TTL/expiry | Effective cache instance policy |
| Cache regions | Manager registration |
| Source revision rule | Compatibility across readers/writers |
| Key prefix | Coexisting namespaces, memory cleanup |

**Do not treat updating a ConfigMap as proof that the application adopted the new TTL.** Test the effective configuration and measure behavior.

## 38. Safe Canary Rollout and Rollback

A plan to migrate from Caffeine local-only to Redis L2:

1. Baseline L1 hit rate, DB QPS, API p95/p99, and stale-served rate.
2. Provision isolated Redis L2 with security, timeouts, and metrics.
3. Define cache keys, serializers, and source revisions.
4. Canary a traffic slice using the same key schema.
5. On L1 miss, check Redis before falling back to DB (within budget).
6. Populate Redis/L1 with version guards.
7. Ramp traffic gradually while monitoring Redis CPU/memory/network and DB QPS.
8. Test Redis outage and failover in staging.
9. Keep a rollback path to source/L1 reads if correctness SLOs are violated.
10. Clean up old-generation keys via TTL or controlled cleanup; never `FLUSHALL`.

### Rollback Is More Than Changing an Image Tag

If v3 code writes JSON schema v3 values to the same Redis key that v2 code still reads as Java object v2, rollback can fail deserialization. Maintain:

- Versioned key namespaces or backward-compatible serializers.
- Safe coexistence of two schemas during rollout.
- Backward compatibility of events/invalidations.
- Memory headroom for two generations.
- Valid fallback on schema mismatch.
- Tests verifying v2 reads data written by v3 if such rollback is required.

**Switching profiles without planning data migration or cold caches can trigger a DB avalanche.**

## 39. Case Study: Three Environments of a Catalog System

Suppose a service has:

- Local: 1 JVM, Caffeine 2,000 entries, 30-second TTL.
- Staging: 3 JVMs, isolated standalone Redis, 60-second TTL.
- Production: 12 JVMs, Redis HA L2; hot endpoints also have dedicated Caffeine L1.
- DB commits produce a source revision.
- Product updates peak at 100/s.
- GET immediately after PUT must return at least the newly committed revision.
- DB can tolerate only 1,000 extra fallback reads/s.
- API p95 target is under 50 ms under the declared workload.

### Local

Configure Caffeine so developers observe cache effects. Test tenant/locale keys, mutable values, local expiry, and single-flight. Use a Redis container when testing serialization.

### Staging

Run Redis with production-like TLS, key prefixes, and serializers; test failover if topology supports it. Verify invalidation events, revision floor, and late-completing loaders.

### Production

Use shared HA Redis; measure Redis p99, DB QPS, and source commit→API freshness. With Caffeine L1, the read path must check revision and lifetime without extending staleness. Redis errors trigger circuit breakers/source bulkheads per policy.

**Do not conclude a 120-second production TTL is safe simply because a 60-second staging TTL passed tests.** The freshness contract must hold even when events are delayed or caches are refilled from stale replicas.


## 40. Quantitative Exercise: Cache Types, QPS, and Memory

A production Spring Boot application has:

- 10 pods, each with Caffeine L1.
- 30,000 logical cache lookups/s at peak.
- L1 hit rate: 80%.
- Redis L2 hit rate: 95% **of L1 misses**.
- Average Redis value payload on hit: 4 KiB.
- Each JVM's Caffeine holds 25,000 entries, assumed footprint 1.5 KiB/entry.
- A Redis outage lasts 120 seconds.
- DB can absorb only 1,000 extra reads/s while still meeting its SLO.
- A user just PUT product rev56; the subsequent GET must return at least rev56.
- A test suite uses `spring.cache.type=none`.

### Questions

1. How many Redis L2 lookups/s occur when both tiers operate normally?
2. How many DB source loads/s occur under the ideal cache-miss model?
3. How many MiB/s of Redis→app payload flow if only L2 hits return 4 KiB values?
4. What is the estimated Caffeine heap payload per JVM and across 10 JVMs?
5. During a Redis outage, if all L1 misses hit the DB, how high does load rise? Does it exceed budget?
6. Does `spring.cache.type=none` in unit tests verify tenant-scoped cache keys?
7. If a custom `RedisCacheManager` bean is declared unconditionally, will `spring.cache.type=caffeine` in local reliably switch managers?
8. If Redis has rev56 while Caffeine L1 still holds rev55 with 30 seconds of TTL left, can GET after PUT return rev55?
9. Does `spring.cache.redis.time-to-live=2m` affect the TTL of an active Caffeine provider?
10. If app v3 changes the serializer and rolls back to v2, what must be checked?
11. Does Redis replication automatically fix source consistency if a DB commit event is lost?
12. List the metrics and tests required before ramping canary to 100%.

### Answer Key

**1. L2 lookups:**

\[
Q_{\mathrm{L2}}=30{,}000(1-0.80)=6{,}000/s
\]

**2. Source loads in the model:**

\[
Q_{\mathrm{source}}=6{,}000(1-0.95)=300/s
\]

Excludes refresh, prefetch, duplicate loaders, and negative caching.

**3. Redis payload bytes:**

\[
Q_{\mathrm{L2-hit}}=6{,}000\times0.95=5{,}700/s
\]

\[
B=5{,}700\times4\ \mathrm{KiB}
=22{,}800\ \mathrm{KiB/s}
\approx22.27\ \mathrm{MiB/s}
\]

Excludes Redis protocol overhead, request bytes, TLS, retries, or replication.

**4. Assumed L1 footprint:**

\[
M_{\mathrm{pod}}=25{,}000\times1.5\ \mathrm{KiB}
=37{,}500\ \mathrm{KiB}\approx36.62\ \mathrm{MiB}
\]

Ten pods ≈ 366.21 MiB under assumptions; not exact measured heap due to object layout, metadata, and GC.

**5. Outage:** 6,000 L1 misses/s would attempt to hit the source, exceeding the 1,000/s extra DB budget by 6x. Requires source bulkheads, circuit breakers, valid stale fallback, or fail-fast.

**6. NoOp:** no; keys are not used to store mappings, so multi-tenant tests simply call the source twice and return valid results, masking cache bugs.

**7. Custom bean:** no. When an application creates a `CacheManager` bean, Spring Boot auto-selection may not override that bean.

**8. Read-your-writes:** yes, rev55 risks being served if only TTL is checked; requires `minimumRevision`, invalidation, or version-sufficient authoritative reads.

**9. TTL:** Redis TTL properties do not automatically apply to Caffeine caches; you must configure the active provider.

**10. Rollback:** schema/versioned key/serializer compatibility, event compatibility, negative caches, source revisions, and headroom for two cache generations.

**11. Replication:** no; Redis replicas only replicate primary state and do not know the DB committed a new revision without publication/invalidation.

**12. Observability:** `CacheManager` type/profile, conditional L1/L2 hits, DB QPS, Redis command p99/errors, stale-served/revision rejects, heap/GC; test Redis outage, after-commit invalidation, loader races, multi-tenant keys, rolling serializer upgrades, and real Redis integration.

## 41. Hands-On Exercise: Designing Policies Per Cache Region

You are given four data types:

1. `productSummary`: read-heavy, frequently updated, tenant + locale scoped.
2. `catalogPage`: list of IDs with filter/sort, prone to wide invalidation.
3. `tenantConfig`: changes rarely, published as an atomic snapshot/version.
4. `checkoutPrice`: used to determine payment amount.

Create a table for each data type covering:

- Full cache key and namespace version.
- Whether values carry a revision/generation.
- Local TTL/`maximumSize` or admission criteria.
- Redis TTL/freshness policy and serializer.
- Whether to use Caffeine L1/Redis L2 or bypass cache at decision points.
- Invalidation path after DB commit.
- Whether negative caching is safe.
- Redis outage response policy.
- Metrics and tests proving correctness.

### Suggested Solution Approach

**productSummary:** can use a small L1 + Redis L2, keyed by tenant/ID/locale/schema. Immutable value with source revision. DB updates invalidate dependent keys; GET after PUT checks minimum revision.

**catalogPage:** key by canonicalized filter/sort/page/locale/tenant and search index version when needed. When dependency invalidation is complex, a short TTL reduces risk but is not a strong guarantee.

**tenantConfig:** immutable snapshot keyed by `rulesVersion`/generation, suitable for Caffeine L1; readers must obtain the active version from a reliable source rather than waiting solely on TTL.

**checkoutPrice:** caching aids display, but final decision points must verify price, limits, and discounts against the authoritative source or transaction. Stale fallback must never alter checkout totals.

**Exercise takeaway:** a single global `spring.cache.redis.time-to-live` is not a valid policy for all data. Use multiple regions, multiple providers, or omit caching when consistency outweighs latency.

## 42. Common Anti-Patterns

| Anti-Pattern | Why It Is Dangerous | Alternative |
| --- | --- | --- |
| Local pointing to prod Redis | Data leaks / mutating live keys | Secrets/network isolation |
| Tests always use NoOp | Misses key, serializer, invalidation bugs | Caffeine/Redis integration tests |
| Unconditional custom CacheManager while expecting `spring.cache.type` to switch providers | Wrong effective provider | Single selection mechanism |
| One global TTL for all cache regions | Data changes at different cadences | Per-region policies |
| Assuming `@Cacheable` always runs including self-invocation | Proxy can be bypassed | Test calls through Spring bean |
| Using `CompositeCacheManager` for L1→L2 | Has no automatic cascading semantics | Read coordinator/custom Cache |
| Key missing tenant/locale | Cross-tenant leak and wrong variants | Canonical key |
| Key prefix replacing ACLs | Prefix is not a security boundary | ACLs + network policies |
| Unassessed default serialization | Migration/security issues | Typed/versioned serializer |
| 30s TTL = 30s max source staleness | DB event lag and loader races | Revision/invalidation |
| Treating `@CachePut` as DB+Redis atomic | Rollback/crash windows | After-commit/outbox/version |
| Treating `sync=true` as distributed lock | Multiple pods still load | Source budget/distributed design |
| Treating Redis errors as MISS | DB avalanche | Classify errors/timeouts |
| Retrying every Redis command on timeout | Unknown write outcome, amplified load | Bounded/idempotent retries |
| Enabling two conflicting profiles | Wrong bean or property override | Profile validation |
| Changing ConfigMap and assuming runtime TTL changed | Beans keep startup config | Controlled restart/reconfigure |
| Using staging key prefix on prod Redis as "isolation" | Credentials still grant broad access | Separate Redis/ACL/network isolation |
| Rolling back while forgetting v3 cache schema | Deserialization errors/staleness | Versioned namespace/migration |
| Raising TTL to cut DB load regardless of freshness | Serves stale data | Budgets and revision-aware policies |
| Restarting the entire fleet on Redis failure | Loses warm Caffeine hotset, spikes DB QPS | Appropriate readiness/fallback |

## 43. Runbook When Caching Breaks After Deployment

When production sees p99 spikes, abnormal cache hits, or users report stale data:

1. **Verify active profiles:** are only authorized profiles active?
2. **Verify actual CacheManager:** is the provider Caffeine/Redis/NoOp as intended? Did a custom bean override it?
3. **Verify keys/regions:** do tenant, locale, schema version, prefixes, and all methods use the same format?
4. **Verify source revision:** what revision is in the DB? What revision do Redis/L1 return?
5. **Check invalidation:** are after-commit events emitted, received, retried, and processed in order?
6. **Check TTL:** Caffeine vs. Redis—is stale data being extended from L2 into L1?
7. **Check serializers:** are v2/v3 pods reading shared incompatible values?
8. **Check Redis:** timeouts, TLS, pooling, network, cluster MOVED/ASK, replica lag.
9. **Measure heap/GC/source QPS:** are cache evictions or outages overloading the DB?
10. **Throttle fallback:** stop retry storms and DB avalanches before scaling blindly.
11. **Consider rollback:** roll back only if old readers can still read compatible key generations.
12. **Add regression tests:** proxy, profile selection, loader race, after-commit, or schema migration.

**Do not `FLUSHALL` the entire Redis instance because one cache region is broken** without assessing blast radius, warm-up, and source capacity. Controlled invalidation by namespace/version is generally safer.

## 44. Acceptance Checklist for Environment-Specific Cache Configuration

- [ ] A local/test/staging/prod matrix exists with per-environment requirements.
- [ ] `application.yml` holds only well-scoped defaults.
- [ ] Profile-specific configs do not misplace `spring.profiles.active`.
- [ ] Effective `CacheManager` is verified via Spring context and redacted startup logs.
- [ ] No conflicting manager beans occur when multiple profiles are active.
- [ ] `spring.cache.type` is not disabled by an unconditional custom `CacheManager`.
- [ ] Both NoOp unit tests and real-cache integration tests exist.
- [ ] Integration tests cover Spring proxy/self-invocation and `@CacheEvict`.
- [ ] Local Caffeine obeys `maximumSize`/Weight, TTL, stats, and heap budget.
- [ ] Redis regions enforce policy-compliant TTLs, serializers, and prefixes.
- [ ] Keys include tenant/locale/schema/version and avoid unnecessary secrets.
- [ ] Values are immutable or defensively copied; mutable managed JPA entities are never cached.
- [ ] Serializers are tested for compatibility across rolling releases and rollbacks.
- [ ] Staging and prod use separate Redis instances or strong security isolation.
- [ ] TLS, ACLs, DNS/hosts, certificates, and secret rotation are verified.
- [ ] Redis standalone/Sentinel/Cluster topology matches deployment.
- [ ] Cluster-aware clients handle MOVED/ASK and same-slot constraints where needed.
- [ ] Redis client timeouts and pool acquisition respect request deadlines.
- [ ] Retries, circuit breakers, and source fallbacks share a global budget.
- [ ] Redis timeouts are never converted into MISS/NOT_FOUND.
- [ ] Source revisions, after-commit invalidation, and outboxes are designed per correctness requirements.
- [ ] `minRevision`/read-your-writes is enforced where endpoints require it.
- [ ] `sync=true` is not mistaken for distributed single-flight.
- [ ] L1+L2 is managed by a read coordinator or custom adapter, not by merely stacking CacheManagers.
- [ ] L1 does not extend stale source lifetimes when populated from Redis.
- [ ] Metrics track conditional hit rates, Redis p99, DB QPS, heap/GC, and stale-served counts.
- [ ] Staging tests cover Redis outages, loader races, replica lag, and bulk expiry.
- [ ] Config tests fail fast if prod has the wrong cache type, missing secrets, or region typos.
- [ ] A migration plan exists for serializer, key schema, and provider changes.
- [ ] Canary, rollback, and controlled cleanup have documented runbooks.
- [ ] Post-deployment effectiveness is measured rather than only verifying startup.

## Conclusion

**Environment-specific cache configuration in Spring Boot is far more than changing a single `spring.cache.type` line.** The same business logic may use local Caffeine, NoOp in tests, or Redis in staging/production, yet key identity, source revision, freshness policies, serialization, and invalidation must remain accurate.

A safely operated `DATA_CACHING` system requires **separated profiles, verified effective CacheManagers, per-region policies, budgeted Redis security and timeouts, both NoOp and real-cache tests, source QPS control, revision-aware invalidation, p95/p99 metrics, and rollback-ready deployments**. Only when these layers are tested together does cache optimization reduce latency and origin load without trading away correctness, freshness, or capacity.
