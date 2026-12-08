# Integrating Spring Boot with Cache, Metrics, and Redis Testing

This hands-on exercise builds a Spring Boot service that reads products through Spring Cache, using Redis to store entries and Micrometer for observability. Integration tests must go through the Spring proxy and a real Redis server, while verifying data, TTL, source load counts, and meaningful metrics.

A system with cache hits that cannot tell how many times the source is called remains hard to diagnose. A test that mocks Redis and verifies an annotation is present also does not prove the serializer, namespace, and TTL work. The lesson connects these pieces in an end-to-end verifiable flow.

Examples take Java 17, Spring Boot 3.2.5, Spring Data Redis 3.2, and Redis 7.2.4 as concrete baselines. These are a baseline set for explaining APIs, not a requirement to use those exact versions in every project. If using another release line, cross-check the corresponding dependency management and APIs.

## 1. Exercise Objectives and Scope

The application must:

1. Read a product by ID through a Spring-managed service.
2. Cache both product-present and not-found results using an explicit JSON envelope.
3. Use different TTLs for the two result types.
4. Have an invalidation operation that passes through the proxy.
5. Measure lookup count at the service facade, latency, and source load count.
6. Use Testcontainers to run real Redis for integration tests.
7. Verify cache hit, negative hit, expiration, eviction, and source errors.

The product source in the exercise is a simple adapter or controllable mock. Redis is a real server. This separation allows testing cache integration without bringing every database detail into the same exercise; it does not prove database transactions or failover have been tested.

## 2. Component Flow

```mermaid
flowchart LR
    C[Controller or test caller] --> F[ProductQueryFacade and metrics]
    F --> P[Spring cache proxy]
    P --> S[ProductCacheService on miss]
    S --> D[ProductSource]
    P --> M[RedisCacheManager]
    M --> R[Real Redis]
    F --> G[MeterRegistry]
    S --> G
```

The facade is always called so it measures every lookup along this path. The cache method body runs only when loading from the source is needed, so the counter placed there has a different meaning.

Do not call `@Cacheable` methods via `new` or self-invocation inside the same bean and expect the proxy to participate under default mode.

## 3. Dependencies and Environment Configuration

For a project already using the corresponding Boot dependency management:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-cache")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
}

tasks.test {
    useJUnitPlatform()
}
```

Versionless dependencies rely on the project's configured version management mechanism. Do not mix an incompatible combination of Spring Data, Lettuce, and Jackson.

Illustrative local configuration:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      host: ${REDIS_HOST:127.0.0.1}
      port: ${REDIS_PORT:6379}
      connect-timeout: 2s
      timeout: 1s

management:
  endpoints:
    web:
      exposure:
        include: health,metrics
  endpoint:
    health:
      show-details: never
```

If the environment requires ACL/TLS, add corresponding configuration and supply credentials through an appropriate source. Do not hardcode passwords in source code or log full URIs.

Actuator endpoints need environment-appropriate access scoping. The local exercise uses them for observation; do not assume all metrics/health details should be exposed publicly in real deployments.

## 4. Model and Product Source

Example classes are placed in a package scanned by the application.

```java
public record ProductView(String id, String displayName, long version) {
}

public record ProductLookup(boolean found, ProductView product) {
    public ProductLookup {
        if (found && product == null) {
            throw new IllegalArgumentException("FOUND requires a product");
        }
        if (!found && product != null) {
            throw new IllegalArgumentException("ABSENT cannot contain a product");
        }
    }

    public static ProductLookup found(ProductView product) {
        return new ProductLookup(true, product);
    }

    public static ProductLookup absent() {
        return new ProductLookup(false, null);
    }
}
```

Source:

```java
import java.util.Optional;

public interface ProductSource {
    Optional<ProductView> findById(String id);
}
```

A local adapter can use a ConcurrentHashMap holding sample data. In cache integration tests, we will replace ProductSource with a mock having controllable results and call counts.

Do not use null or exceptions to represent non-existence ambiguously. `Optional.empty()` is a valid absent outcome; an exception is an error and must not be turned into a negative cache entry.

## 5. Enabling Caching on the Application

```java
@SpringBootApplication
@EnableCaching
public class RedisExerciseApplication {
    public static void main(String[] args) {
        SpringApplication.run(RedisExerciseApplication.class, args);
    }
}
```

The annotations belong to Spring Boot and Spring Cache. Enabling caching sets up interception; you still need a suitable cache manager, connection, and serializer.

In the exercise there is only one public product view type and one defined tenant scope. If expanding to multiple tenants, locales, or differing permissions, keys must include inputs that alter results and access checks must sit at the right boundary.

## 6. Configuring RedisCacheManager, JSON, and Result-Based TTL

In Spring Data Redis 3.2, a TTL function can choose expiration per entry:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.BatchStrategies;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.cache.RedisCacheWriter;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializationContext;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration(proxyBeanMethods = false)
public class ProductCacheConfiguration {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory factory) {
        var keys = RedisSerializationContext.SerializationPair
                .fromSerializer(new StringRedisSerializer());
        var values = RedisSerializationContext.SerializationPair
                .fromSerializer(
                        new Jackson2JsonRedisSerializer<>(ProductLookup.class));

        RedisCacheWriter.TtlFunction ttl = (key, value) -> {
            if (!(value instanceof ProductLookup lookup)) {
                throw new IllegalArgumentException("Unexpected cache value");
            }
            return lookup.found()
                    ? Duration.ofSeconds(60)
                    : Duration.ofSeconds(5);
        };

        RedisCacheConfiguration config =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(ttl)
                        .disableCachingNullValues()
                        .computePrefixWith(name -> "exercise:v1:" + name + "::")
                        .serializeKeysWith(keys)
                        .serializeValuesWith(values);

        RedisCacheWriter writer = RedisCacheWriter
                .nonLockingRedisCacheWriter(factory, BatchStrategies.scan(1000));

        return RedisCacheManager.builder(writer)
                .cacheDefaults(config)
                .withInitialCacheConfigurations(Map.of("productLookup", config))
                .disableCreateOnMissingCache()
                .enableStatistics()
                .build();
    }
}
```

Configuration decisions:

| Component | Contract |
|---|---|
| Cache name | productLookup |
| Prefix | exercise:v1:productLookup:: |
| Key | UTF-8 String |
| Value | ProductLookup JSON |
| FOUND | 60-second TTL |
| ABSENT | 5-second TTL |
| Null | Not cached |
| Undeclared cache | Not auto-created to mask misspelled names |

Null is disallowed, yet `ProductLookup.absent()` is still a valid object. Thus, negative caching does not rely on a Java null marker.

The cache manager's serializer is independent of another RedisTemplate in the application. If building the manager explicitly like above, do not assume every cache property in YAML automatically applies on top of this object.

Short TTLs let the exercise observe expiration quickly. Real values should be based on acceptable staleness, invalidation, and source load.

## 7. Cache Service and Source-Call Counter

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductCacheService {
    private final ProductSource source;
    private final Counter sourceLookups;

    public ProductCacheService(ProductSource source, MeterRegistry registry) {
        this.source = source;
        this.sourceLookups = registry.counter("product.source.lookups");
    }

    @Cacheable(cacheNames = "productLookup", key = "#p0")
    public ProductLookup findById(String id) {
        sourceLookups.increment();
        return source.findById(id)
                .map(ProductLookup::found)
                .orElseGet(ProductLookup::absent);
    }

    @CacheEvict(cacheNames = "productLookup", key = "#p0")
    public void invalidate(String id) {
        // Invalidation is the side effect performed by the proxy.
    }
}
```

The `sourceLookups` counter counts source load attempts passing through the method body, including attempts that subsequently fail. It is not total requests and must not be interpreted as successful read count.

When `ProductSource` throws an error, the method does not return `ProductLookup.absent()`; therefore, source errors are not stored as negative entries through this path.

`invalidate` must be called through the Spring bean, not self-invoked within the same object bypassing the proxy under standard mode.

## 8. Facade Measuring Every Lookup

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryFacade {
    private final ProductCacheService cache;
    private final MeterRegistry registry;

    public ProductQueryFacade(
            ProductCacheService cache, MeterRegistry registry) {
        this.cache = cache;
        this.registry = registry;
    }

    public ProductLookup find(String id) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";
        try {
            if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
                throw new IllegalArgumentException("Invalid product ID");
            }
            ProductLookup result = cache.findById(id);
            outcome = result.found() ? "found" : "absent";
            return result;
        } finally {
            sample.stop(registry.timer("product.lookup", "outcome", outcome));
        }
    }
}
```

The Timer counts and measures duration for every call passing through the facade, including cache hits. The `outcome` label has only a finite set of values.

Do not put product IDs, full keys, or arbitrary exception messages into metric labels. Those values can create huge numbers of time series and increase observability cost.

`product.lookup` is not automatically an HTTP metric. If a controller calls the facade, an HTTP request also has its own web-layer metric and timing. Tests calling the facade directly should not assert that an HTTP request was created.

## 9. Observing via Actuator

After running the application locally and issuing some calls, inspect the list of registered metrics via the metrics endpoint, then open the specific metric by its actual name.

The two custom metrics in the exercise are named in `MeterRegistry`:

```text
product.lookup
product.source.lookups
```

The Timer also exposes multiple measurements such as count and total time depending on registry/exporter. Do not add or subtract percentiles from different metrics to derive a new percentile.

`enableStatistics()` enables local cache statistics on `RedisCacheManager`. Actuator/Micrometer can bind cache metrics according to auto-configuration and actual components. Verify the cache is bound and check real names/tags rather than guessing a metric name and treating missing data as a zero hit rate.

Pre-initializing caches in configuration makes registration clearer. Caches created dynamically later may need to be registered via an appropriate mechanism.

Local statistics from one manager are not automatically aggregate statistics across all application instances. If aggregation is needed, design scraping and summing within the proper scope.

## 10. Spinning Up Real Redis for Integration Tests

Tests require a compatible container runtime, image availability, and reachable host/port. Example:

```java
@Testcontainers
@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ProductCacheIntegrationTest {
    @Container
    static final GenericContainer<?> REDIS = new GenericContainer<>(
            DockerImageName.parse("redis:7.2.4"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add("spring.data.redis.port",
                () -> REDIS.getMappedPort(6379));
        registry.add("spring.data.redis.client-type", () -> "lettuce");
    }

    @Autowired ProductQueryFacade queries;
    @Autowired ProductCacheService cache;
    @Autowired StringRedisTemplate strings;
    @Autowired MeterRegistry metrics;

    @MockBean ProductSource source;
}
```

The annotations and classes belong to Spring Boot Test, Spring Test, Testcontainers, and Spring Data Redis respectively. Tests can import JUnit, AssertJ, Mockito, and Awaitility from the project's matching test dependencies.

Mocking `ProductSource` is intentional to control outcomes and call counts. Redis, the cache manager, the proxy, and the serializer remain real in the test path.

Container and application context lifecycles must be compatible. Do not let a context be reused with a stopped or changed container port. Do not hardcode host port 6379 when the container maps a random port.

## 11. Testing Cache Hit and Metrics Using Deltas

A test that can be added to the class above:

```java
@Test
void positiveHitAvoidsAnotherSourceLookup() {
    String id = "test-" + UUID.randomUUID();
    String physicalKey = "exercise:v1:productLookup::" + id;
    ProductView view = new ProductView(id, "Keyboard", 1);
    when(source.findById(id)).thenReturn(Optional.of(view));

    Counter sourceCounter = metrics.counter("product.source.lookups");
    Timer foundTimer = metrics.timer("product.lookup", "outcome", "found");
    double beforeSource = sourceCounter.count();
    long beforeQueries = foundTimer.count();

    try {
        ProductLookup first = queries.find(id);
        ProductLookup second = queries.find(id);

        assertThat(first.product()).isEqualTo(view);
        assertThat(second.product()).isEqualTo(view);
        verify(source, times(1)).findById(id);
        assertThat(sourceCounter.count()).isEqualTo(beforeSource + 1);
        assertThat(foundTimer.count()).isEqualTo(beforeQueries + 2);

        assertThat(strings.type(physicalKey)).isEqualTo(DataType.STRING);
        assertThat(strings.getExpire(physicalKey, TimeUnit.MILLISECONDS))
                .isPositive()
                .isLessThanOrEqualTo(60_000L);
    } finally {
        strings.delete(physicalKey);
    }
}
```

Measuring deltas avoids depending on accumulated counters from earlier tests or operations in the same context. Random IDs prevent tests from accidentally hitting stale data.

Tests still have an environment time budget: if a process pauses longer than the TTL, data can expire before assertions run. Appropriate CI timeouts and clear logging are needed instead of using overly short TTLs for every case.

Cleanup via `StringRedisTemplate` uses the exact determined UTF-8 key. Do not use a broad deletion pattern or `FLUSHDB` on a potentially shared Redis.

## 12. Testing Negative Cache and Expiration

With a new ID and the source returning `Optional.empty()`:

1. Call the facade twice within the TTL.
2. Both return `ProductLookup` with `found=false`.
3. Source is called only once.
4. JSON exists in Redis and PTTL lies in the negative-entry window.
5. Poll with a deadline until the key expires.
6. Call again; the source is loaded once more.

Waiting snippet example:

```java
await().atMost(Duration.ofSeconds(15))
        .until(() -> !Boolean.TRUE.equals(strings.hasKey(physicalKey)));

ProductLookup afterExpiry = queries.find(id);
assertThat(afterExpiry.found()).isFalse();
verify(source, times(2)).findById(id);
```

`await` is a static method from Awaitility. Setup and cleanup follow the same per-test unique ID pattern as the previous test.

Do not merely sleep an exact five seconds and assert a notification was received. What is being verified is that the entry expires and the subsequent read reloads from the source, not keyspace event delivery timing.

Negative entries must hold an explicit object; they must not arise from source errors or undecodable JSON.

## 13. Testing Invalidation Through the Proxy

Configure the source to return version 1 on the first load and version 2 on the next:

```java
when(source.findById(id)).thenReturn(
        Optional.of(new ProductView(id, "Old name", 1)),
        Optional.of(new ProductView(id, "New name", 2)));
```

Sequence:

```text
queries.find(id) -> version 1, source load
queries.find(id) -> version 1, cache hit
cache.invalidate(id) via Spring bean
queries.find(id) -> version 2, second source load
```

Verify the source was called twice and the new cached data has the expected type/TTL.

This example tests eviction on a proxy call. It does not prove invalidation is executed properly after a database commit. If adding real update operations, you must design transactions and durable invalidation paths as required.

Also note the cache-aside race: a loader that read stale data can publish after an update/evict. A sequential test suite does not eliminate that race. If stricter consistency is needed, add versioning/coordination mechanisms and corresponding concurrency tests.

## 14. Testing Source Errors Do Not Become Negative Data

With a new ID:

```java
when(source.findById(id))
        .thenThrow(new IllegalStateException("fixture source unavailable"));
```

Expectations:

- The facade propagates the appropriate error rather than returning `found=false`.
- Redis does not contain a negative entry from that error.
- The `outcome=error` metric increments.
- The source attempt counter increments.
- A subsequent call can query the source again; the error is not cached as a business result.

The fixture exception only creates a controlled failure. In production, classify timeouts, connection failures, business errors, and permission errors per the real source adapter.

Do not write `catch (Exception) { return ProductLookup.absent(); }` to make API tests look successful. That turns an outage into incorrect data with a TTL.

## 15. Inspecting JSON Bytes and Effective Configuration

Use `StringRedisTemplate` or an authorized tool to read a fixture key, then parse the JSON with a suitable test mapper. Check `found` and `ProductView` fields against the schema rather than arbitrarily searching substrings in a format whose whitespace or field order can vary.

Verify:

```text
key matches prefix and ID
TYPE is String
JSON is a ProductLookup object, not a double-encoded JSON String
FOUND has ProductView
ABSENT has found=false and product=null
TTL matches the entry type
```

If another template was configured with JSON while the cache manager still uses another serializer, this byte inspection will expose the inconsistency.

If a test profile accidentally points at local Redis, fix the binding and lifecycle before concluding the serializer is broken. Record non-sensitive endpoints/config when investigating; do not print secrets.

## 16. HTTP Testing Is a Separate Layer

You can add a GET product controller calling the facade and returning 200 or 404 depending on the result. In that case, use a real HTTP test, such as a random-port server with a test client, to verify status, body, and web-layer metrics.

Do not infer from a test calling the facade that routing, HTTP validation, or `http.server.requests` have been verified.

Conversely, an HTTP 200 response does not prove a cache hit occurred. You must look at source call counts, Redis state, and cache-path metrics together.

If different users have permission to see different data, testing authorization and key scoping is mandatory per contract. A cache hit can bypass the cache method body; do not place all permission checks solely inside that bypassed body.

## 17. Concurrency and Redis Errors Are Intentional Extensions

Spring Cache in the baseline configuration is not treated as a distributed single-flight. Multiple requests missing concurrently can all load from the source.

An extension exercise can:

- Issue many requests across two instances sharing Redis.
- Measure source calls and latency when keys are cold/expired.
- Add load coordination mechanisms as required.
- Bound total source load during Redis disruptions.
- Test indeterminate timeouts and cache errors after the source has already returned data.

`sync=true` should also not be assumed to act as a default distributed lock across all cache providers and writers. To promise a bounded loader count, verify the actual scope.

When Redis fails, fallback policy must match the cache's role and source capacity. Swallowing every cache error can shift all traffic to the database without bounds while hiding a misconfigured serializer.

## 18. Observing Metrics with Their Exact Meaning

A simple run can yield:

```text
10 facade calls for the same existing ID before TTL
product.lookup count increases by 10 with outcome=found
product.source.lookups increases by 1 in the non-error sequential case
```

This is evidence that the cache path reduced source attempts in that case. It is not automatically the system-wide hit rate under all conditions, because negative entries, errors, concurrency, and other call paths also exist.

Also observe:

- Positive/negative results and errors by scope.
- Facade latency and source latency on misses.
- Cache hits/misses from actual bindings if properly registered.
- Get/put/evict/deserialize errors.
- Source load spikes after clear, expiration, or Redis outages.

Do not sum Timer counts across multiple layers as unique request counts. One request can traverse multiple meters, and a source attempt can occur multiple times on retries.

## 19. Acceptance Checklist

| Criterion | Required Evidence |
|---|---|
| Connection configuration | Tests obtain host/mapped port from Redis container |
| Proxy participation | Spring bean called via facade, service not instantiated with `new` |
| Proper serializer | JSON readback and Redis type per defined namespace |
| Positive cache | Two sequential reads, one source load |
| Negative cache | Non-existence temporarily cached, no repeated source load each time |
| Result-based TTL | Positive/negative have distinct expirations, expiration polled with deadline |
| Invalidation | Evict through proxy makes subsequent read load fresh data |
| Source errors | Do not create ABSENT and increment error metric |
| Metrics | Compare total facade delta with source attempts meaningfully |
| Isolation | Dedicated keys, narrow cleanup, clear context/container lifecycle |
| Limitations | Explicitly state transactions, cluster-wide stampede, and failover are not proven |

There is no need to add repetitive tests covering the exact same path just to inflate test count. Each test should guard a contract that other tests do not yet prove, especially at the boundaries of Spring, bytes, and real Redis.

A trustworthy cache integration can explain what data is stored, when it expires, how many times the source is called, and which errors remain visible. When caching, metrics, and tests all reflect such a contract, a Spring Boot application becomes easier to operate and avoids false conclusions from a single cache hit or a merely green test suite.