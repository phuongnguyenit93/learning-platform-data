# Choosing Test Boundaries Between Application, Cache, and Data Source

## 1. The problem: returning the right result does not mean the cache works properly

A learning platform often needs to answer quickly: "Is this course still open for enrollment?". The source-of-truth state lives in PostgreSQL, but reading the database on every request can create heavy load. A Spring Boot application uses Redis to temporarily store the result of `CourseAvailabilityService.isOpen(courseId)`.

Imagine three tests:

1. A test calls the service once, receives `true`, and passes. However, it **does not prove that Redis was used**: the service could be querying PostgreSQL every time.
2. A test calls the service twice and receives `true` both times, and passes. However, it **does not prove a cache hit**: two DB queries also return the same result.
3. A test closes the course, then calls the service and receives `false`. However, if the test always clears Redis before every read, it **does not prove the application's invalidation mechanism**.

Conversely, a test that only asserts `redisTemplate.hasKey(key)` does not prove business correctness either: Redis might hold the value for a different course, use the wrong TTL, or fail to be evicted when the database update transaction commits.

Therefore, when writing cache integration tests, the first question is not "which annotation should we use?", but rather:

> **Which boundary contract needs to be proven: application ↔ cache, application ↔ database, or the full chain application ↔ Redis ↔ PostgreSQL?**

This lesson belongs to the **Cache and Redis** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module focuses on designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **source of truth**, cache, cache abstraction, and the application beans that use them.
2. Choose an appropriate test scope for cache keys, hit/miss, invalidation, TTL, serializers, transactions, and failures.
3. Write integration tests using **Spring Cache + Redis Testcontainers + PostgreSQL Testcontainers** with independent assertions across both systems.
4. Detect bugs where the DB updates while Redis retains stale data, including races between commit and invalidation.
5. Design cache-aside, data partitioning, cleanup, and parallel tests without using arbitrary `FLUSHALL`.
6. Understand the limitations of single-instance tests when the system is deployed across multiple instances, Kafka listeners, or external HTTP adapters.
7. Diagnose "false green" tests and integrate appropriate tests into CI.

## 2. Three distinct roles: application, cache, and data source

A cache should not be treated as a "second database" when its architectural role is only to speed up queries. For example:

| Component | Role | Stored data | Aspects worth testing |
| --- | --- | --- | --- |
| **Spring application/service** | Executes business logic, decides when to read/write/invalidate | DTOs, commands, domain objects | Correct key, correct timing of cache/DB calls, transactions |
| **Spring Cache abstraction** | `CacheManager`/`Cache` interfaces and `@Cacheable`, `@CacheEvict` interceptors | Cache name configuration, keys, and semantics | Proxy/AOP, SpEL keys, nulls, eviction |
| **Redis** | Out-of-process cache store with TTL and serializers | Key–value, expiry, metadata | Physical keys, actual values, TTL, connectivity |
| **PostgreSQL** | Original data source (*source of truth*) | Courses, enrollments, and business relations | Schema, constraints, commit/rollback, queries |

```mermaid
flowchart LR
    Client["HTTP client"] --> MVC["Controller"]
    MVC --> Service["CourseAvailabilityService<br/>Spring bean"]
    Service --> Interceptor["Spring Cache interceptor"]
    Interceptor -->|HIT| Redis[("Redis Testcontainer")]
    Interceptor -->|MISS| Query["JDBC/Repository"]
    Query --> PG[("PostgreSQL Testcontainer")]
    PG --> Query
    Query --> Interceptor
    Interceptor -->|Cache put| Redis
    Interceptor --> Service
    Service --> MVC
    MVC --> Client
```

The diagram illustrates the **cache-aside/read-through pattern via Spring Cache abstraction**: the method call is handled by an interceptor before reaching the DB query logic. Redis stores a temporary copy. PostgreSQL determines the durable value.

Not every system uses this pattern. Some applications use write-through, write-behind, cache as the primary datastore, or Redis for distributed locks/sessions. This lesson takes **PostgreSQL as the source of truth and Redis as a read cache**, then shows how to extend the scope if the contract differs.

### A correct cache must protect two types of contracts

- **Functional contract:** returns the right course status, user permissions, prices, or content; does not return wrong/revoked data while a cache entry exists.
- **Caching contract:** reduces DB reads on hits; selects the right key; updates/evicts at the right time; expires within bounds; handles Redis unavailability according to policy.

A test can verify one or both. Explicitly state what is being verified instead of assuming "the service returned the right value" means "the cache works properly".

## 3. Choosing boundaries based on the risks to detect

| Test boundary | Entry point and dependencies | Good at detecting | Not enough to prove |
| --- | --- | --- | --- |
| **Key-generation logic unit test** | Direct pure function call, fake repository/cache | Key has correct tenant/course/version, no swapped IDs | Redis serializer, Spring proxy, PostgreSQL |
| **Spring Cache component test** | Service bean via Spring context + in-memory cache + fake DB | `@Cacheable`, SpEL key, basic eviction | Redis wire protocol, Redis TTL, provider serialization |
| **Application ↔ Redis** | Real service + Redis Testcontainers + controlled fake data source | Keys, serializer, TTL, cache hit/miss in Redis | PostgreSQL SQL/transactions/migrations |
| **Application ↔ PostgreSQL** | Real repository/service + PostgreSQL Testcontainers, cache off | Queries, commits, constraints, source-of-truth updates | Cache invalidation or TTL |
| **Application ↔ Redis ↔ PostgreSQL** | Real service, two real containers, real Spring Cache | Hit/miss, DB updates, invalidation, readback, transaction interactions | HTTP/security if bypassing the controller |
| **HTTP → application → Redis/DB** | `MockMvc` or real HTTP server, two real containers | API contract and cache/DB state after request | TCP/TLS transport if using only `MockMvc` |
| **Multiple instances ↔ shared Redis** | Two contexts/processes using shared Redis/PostgreSQL | Shared keys, cross-instance invalidation, cache coherence | Cannot be inferred from a single `ApplicationContext` |
| **Redis outage/recovery** | Stopped Redis container or fault proxy, DB still running | Fail-open/fail-closed/retry/circuit breaker per policy | Cannot be inferred from a mock always returning cache miss |

**Selection rule:** use the cheapest test that accurately catches the target bug, while adding a few real integration tests at boundaries that unit/slice tests intentionally skip. Do not pull Kafka, PostgreSQL, and Redis into a test that only checks key construction; conversely, do not use a fake cache to claim real Redis TTL has been tested.

## 4. Defining the cache contract before writing tests

Suppose we have endpoints:

```text
GET /api/courses/{courseId}/availability
  200 {"courseId":"...","open":true|false}
  404 when the course does not exist

PATCH /api/courses/{courseId}/close
  204 No Content on successful close
  403 if the caller lacks sufficient permissions
```

PostgreSQL has a table `courses(id, code, status)`, where `status` is `OPEN` or `CLOSED`. The `isOpen` service reads the Redis cache `course-open` keyed by the course UUID. On a miss, it queries PostgreSQL; on a hit, it uses the Redis value. When an admin closes a course successfully, the cache must be invalidated according to policy. The cache TTL is **5 minutes** in this example.

This is an illustrative contract, not a pre-built configuration for any specific project. A system might choose a shorter TTL, event-driven invalidation, or a cache key containing a tenant ID; tests must follow the actual contract.

### Given–When–Then Matrix

| Scenario | Given | When | Then |
| --- | --- | --- | --- |
| **Cold read** | Redis lacks the key, DB = `OPEN` | Call `isOpen(id)` | Returns true, cache holds the value for that ID |
| **Cache hit** | Redis already has the right value | Call `isOpen(id)` again | Returns the right value from cache; does not re-read DB per policy |
| **No key mixing** | Course A OPEN, B CLOSED | Call both A and B | Independent results; each ID has its own cache entry |
| **Update + eviction** | A is already cached as OPEN | Close A via real service | DB CLOSED, old cache entry evicted, subsequent read returns false |
| **Transaction rollback** | A cached OPEN | Closing A rolls back | DB stays OPEN; cache does not move to a state contradicting DB |
| **TTL** | Key cached with lifetime | Wait for TTL expiration per policy | Misses again and queries data source |
| **Redis outage** | DB still healthy, Redis disconnected | Perform read | Fail-open/fail-closed behavior per contract |
| **Unknown course** | DB lacks the ID | Perform read | Error per contract; explicit negative caching policy |
| **Multi-tenant** | Tenant A/B share the same business ID | Call per tenant | No cross-tenant data leakage |
| **Parallel execution** | Multiple tests share Redis/DB | Read/write distinct keys | No mutual interference, no global `FLUSHDB` |

### Choosing independent oracles

For each scenario, identify **signals independent of the logic under test**:

- Redis key/value and TTL: observed via a real Redis client or `CacheManager`.
- DB state: real `JdbcTemplate`/repository querying PostgreSQL by ID.
- DB query count: scoped SQL instrumentation/metrics, or direct DB mutation **only in a cache-hit diagnostic test**.
- HTTP: `MockMvc`/real client checking status and JSON.
- Async invalidation: event processing signals, timeouts, and observing the final state.

Checking only `assertThat(isOpen(id)).isTrue()` is insufficient to claim whether it was a hit or a miss.

## 5. Architecture pattern: Spring Cache reading Redis, PostgreSQL as source of truth

### 5.1. Illustrative Spring Cache configuration

In an application using Spring Boot with `spring-boot-starter-cache` and `spring-boot-starter-data-redis`:

```java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class CacheConfiguration {
    // Spring Boot auto-configures CacheManager when appropriate
    // dependencies and properties are provided.
}
```

When Redis cache is needed with Spring Boot 3.x, an illustrative configuration:

```yaml
spring:
  cache:
    type: redis
    cache-names: course-open
    redis:
      time-to-live: 5m
      cache-null-values: false
  data:
    redis:
      host: localhost
      port: 6379
```

This configuration explains the **property keys**, not a file to create in this lesson. In integration tests, `host`/`port` must be overridden with the dynamic port of the Redis Testcontainer—**never hardcode localhost:6379**. With Spring Boot 2.x, the Redis property prefix may differ (e.g., `spring.redis.*`); verify against your project's version.

**Note:** `@EnableCaching` enables Spring Cache interception; configuring the cache provider and `RedisCacheManager` depends on dependencies/autoconfiguration. If tests accidentally use `ConcurrentMapCacheManager`, hit/miss results from that run **are not evidence of Redis integration**.

### 5.2. Data-reading service

```java
import java.util.UUID;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
class CourseAvailabilityService {
    private final JdbcTemplate jdbc;

    CourseAvailabilityService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Cacheable(cacheNames = "course-open", key = "#p0")
    public boolean isOpen(UUID courseId) {
        String status = jdbc.queryForObject(
            "SELECT status FROM courses WHERE id = ?",
            String.class, courseId
        );
        return "OPEN".equals(status);
    }
}
```

`#p0` accesses the first method parameter, which is useful when parameter-name metadata is not retained in bytecode. The method takes a UUID and returns a boolean. If no row is found, `JdbcTemplate.queryForObject` may throw `EmptyResultDataAccessException`; this example assumes controller advice translates it into `404`. Spring Cache normally does not store a successful result when the method throws an exception.

**What to verify:** the interceptor only runs when the call goes through a **Spring-managed proxy**. Tests doing `new CourseAvailabilityService(jdbc)` or a service calling `this.isOpen(...)` can bypass `@Cacheable` under standard Spring AOP proxy mode.

### 5.3. Admin updating DB and publishing an event after the change

```java
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record CourseClosed(UUID courseId) {}

@Service
class CourseAdministrationService {
    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    CourseAdministrationService(
            JdbcTemplate jdbc,
            ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public void closeCourse(UUID courseId) {
        int updated = jdbc.update(
            "UPDATE courses SET status = 'CLOSED' WHERE id = ?",
            courseId
        );
        if (updated != 1) {
            throw new IllegalArgumentException("Unknown course");
        }
        events.publishEvent(new CourseClosed(courseId));
    }
}
```

Publishing the event here creates an **in-process Spring application event**, not a Kafka record. The event listener in the next section runs after commit so data is not evicted if the transaction rolls back.

### 5.4. Invalidation after commit

```java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class CourseCacheInvalidator {
    private final CacheManager cacheManager;

    CourseCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCourseClosed(CourseClosed event) {
        Cache cache = cacheManager.getCache("course-open");
        if (cache == null) {
            throw new IllegalStateException("course-open cache missing");
        }
        cache.evict(event.courseId());
    }
}
```

When `closeCourse` is called through a Spring proxy, the listener can be triggered at the **AFTER_COMMIT** phase of the corresponding transaction. This avoids evicting the cache **for a transaction that ultimately rolls back**. However, Redis and PostgreSQL **do not commit atomically**: there is a window after DB commit and before/during invalidation in which another request may read stale cache data. If Redis disconnects during eviction, the database has already committed and a retry/reconciliation mechanism is needed according to the required consistency level.

In particular, when a test is annotated with `@Transactional` and rolls back by default, the `AFTER_COMMIT` event may **not run**. Therefore, to verify the production behavior "close course → invalidation", **do not wrap the entire test in a test-managed transaction**.

## 6. Why must keys and namespaces be tested properly?

A cache key bug can be more dangerous than a cache miss. Suppose a course ID is identical across two tenants; if the key is only `courseId`, tenant A could read values belonging to tenant B. For authorization or user-specific pricing data, that becomes a security issue.

### Designing keys based on data affecting the output

| Query | Insufficient key | Meaningful key |
| --- | --- | --- |
| Global course status | No ID or fixed key | `courseId` |
| Tenant-scoped course status | `courseId` | `tenantId + courseId` |
| Per-user learning permission | `courseId` | `tenantId + userId + courseId + policyVersion` per contract |
| Price by currency | `productId` | `productId + currency + priceListVersion` |
| Filtered search | `searchText` | All filters/sorts/pages that affect the result |

If the key includes tenant/user, you must create **two fixtures with the same course ID in two different tenants** and assert independent results. Creating only one tenant is insufficient to catch a key missing its partition.

### Naming and key prefixes in Redis

With a common default Spring Data Redis `RedisCacheManager` configuration, a cache named `course-open` might use keys formatted as:

```text
course-open::11111111-1111-4111-8111-111111111111
```

**This is an illustrative default convention**, which can change due to `RedisCacheConfiguration.computePrefixWith(...)`, converters, serializers, or custom key generators. Tests relying on raw Redis keys must know the exact production configuration; do not hardcode a key convention when a different prefix is enabled.

**Do not** use `KEYS *` or `FLUSHALL` on a shared Redis to "inspect or clean the cache": those commands can affect the entire system. A dedicated Redis Testcontainer or test-owned namespaces/keys are safer options.

## 7. Building integration infrastructure: two real containers

To test both the Redis cache and PostgreSQL source of truth simultaneously, the test runs:

- PostgreSQL Testcontainers: the `courses` schema created by the application's Flyway/Liquibase migrations.
- Redis Testcontainers: e.g., `redis:7.4-alpine` with port 6379 dynamically mapped.
- Spring Boot `ApplicationContext`: real service beans, `CacheManager`, `JdbcTemplate`, and transaction manager.
- JUnit Jupiter: each method uses its own UUID, with no test-order dependencies.

### 7.1. Assumed schema contract

```sql
-- Illustrative structure owned by application migrations.
CREATE TABLE courses (
    id UUID PRIMARY KEY,
    code VARCHAR(100) NOT NULL UNIQUE,
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('OPEN', 'CLOSED'))
);
```

Do not let the test execute its own DDL from a different version than production and then conclude the real migration is correct. In projects using Flyway, the test should initialize a clean DB, run the application migrations after the container is ready, and then seed fixtures.

### 7.2. Configuring Spring Boot + Testcontainers in JUnit

```java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Tag("integration")
@Tag("cache")
@Testcontainers
@SpringBootTest(properties = {
    "spring.cache.type=redis",
    "spring.cache.cache-names=course-open",
    "spring.cache.redis.time-to-live=PT5M",
    "spring.cache.redis.cache-null-values=false"
})
@ActiveProfiles("test")
class CourseCacheRedisPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void containerProperties(DynamicPropertyRegistry properties) {
        properties.add(
            "spring.datasource.url", postgres::getJdbcUrl);
        properties.add(
            "spring.datasource.username", postgres::getUsername);
        properties.add(
            "spring.datasource.password", postgres::getPassword);

        properties.add("spring.data.redis.host", redis::getHost);
        properties.add(
            "spring.data.redis.port", redis::getFirstMappedPort);
    }
}
```

The example assumes Spring Boot 3.x, Java/JUnit Jupiter, Spring Cache, Spring Data Redis (e.g., Lettuce), Spring JDBC, PostgreSQL driver, Testcontainers JUnit/PostgreSQL, and an appropriate Docker runtime. If Redis password/TLS/cluster is used, the test must configure it according to the risks under test. `GenericContainer` only starts Redis; it does not select a Redis `CacheManager` if Spring cache auto-configuration is overridden by another bean.

### 7.3. Verifying the test uses Redis rather than an in-memory cache

```java
@Autowired CacheManager cacheManager;

@Test
void usesRedisCacheManager() {
    assertThat(cacheManager)
        .isInstanceOf(RedisCacheManager.class);
}
```

Import `CacheManager`, `RedisCacheManager`, `Autowired`, JUnit, and AssertJ as needed. This assertion helps catch accidental `ConcurrentMapCacheManager` or `NoOpCacheManager` usage, though it is **not enough** to prove Redis actually stores entries, TTL works, or the DB is queried. Later sections add evidence at each boundary.

## 8. Integration test: observable cache miss and cache hit

A test that "calls twice and gets the same result" does not prove a hit. We need both to verify Redis stores the key and to observe that the service **does not re-fetch from PostgreSQL while the key remains present**.

### 8.1. Preparing an independent fixture

Add fields and setup to `CourseCacheRedisPostgresIT`:

```java
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.AfterEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.cache.CacheManager;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.jdbc.core.JdbcTemplate;

@Autowired JdbcTemplate jdbc;
@Autowired StringRedisTemplate redisTemplate;
@Autowired CacheManager cacheManager;
@Autowired CourseAvailabilityService availability;
@Autowired CourseAdministrationService administration;

private UUID courseId;

@BeforeEach
void prepareCourse() {
    courseId = UUID.randomUUID();
    jdbc.update(
        "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
        courseId, "course-" + courseId, "OPEN"
    );
}

@AfterEach
void cleanupOwnData() {
    if (courseId != null) {
        Cache cache = cacheManager.getCache("course-open");
        if (cache != null) {
            cache.evict(courseId);
        }
        jdbc.update("DELETE FROM courses WHERE id = ?", courseId);
    }
}

private String redisKey() {
    // Valid only with default Spring Data Redis prefix/serialization
    // as assumed in this example.
    return "course-open::" + courseId;
}
```

These are **members added to the same test class**, not a standalone top-level Java snippet. Import `Cache` and corresponding classes. If the project has tables referencing `courses`, cleanup must delete in foreign-key order or use a dedicated schema. When tests run in parallel, each method has its own UUID; avoid `redisTemplate.getConnectionFactory().getConnection().serverCommands().flushDb()` because it deletes keys belonging to other tests.

### 8.2. Verifying a cold miss warms Redis

```java
@Test
void coldReadLoadsDatabaseValueIntoRedis() {
    assertThat(redisTemplate.hasKey(redisKey())).isFalse();

    boolean open = availability.isOpen(courseId);

    assertThat(open).isTrue();
    assertThat(redisTemplate.hasKey(redisKey())).isTrue();

    Cache cache = cacheManager.getCache("course-open");
    assertThat(cache).isNotNull();
    assertThat(cache.get(courseId, Boolean.class)).isTrue();
}
```

**Evidence:** before the call, Redis does not hold the fixture's key; after the call, the key exists and the value for `courseId` is `true`. For additional proof that the data came from PostgreSQL, query `SELECT status FROM courses WHERE id=?` directly and assert `OPEN`.

**Do not infer:** that Redis reduced SQL query counts simply because a key exists. That requires measuring SQL calls/query counts or running a cache-hit verification scenario.

### 8.3. Detecting a hit by mutating the data source outside the cache

In **a separate test dedicated to cache hits**, you can intentionally update PostgreSQL via `JdbcTemplate`, **bypassing the application's invalidation flow**, and observe the cache continuing to serve the cached copy:

```java
@Test
void warmKeyIsReadFromRedisRatherThanDatabase() {
    assertThat(availability.isOpen(courseId)).isTrue();

    // Hit test only: mutate the source of truth directly,
    // intentionally NOT calling the business service to keep the old cache.
    jdbc.update(
        "UPDATE courses SET status = 'CLOSED' WHERE id = ?",
        courseId
    );

    assertThat(jdbc.queryForObject(
        "SELECT status FROM courses WHERE id = ?",
        String.class, courseId
    )).isEqualTo("CLOSED");

    // Evidence of a cache hit, NOT desired consistency behavior
    // after an application-initiated update.
    assertThat(availability.isOpen(courseId)).isTrue();
}
```

This is a **diagnostic technique** to distinguish a cache hit from a DB read, not a successful business update scenario. In production, updating the repository/database outside the invalidation flow without CDC/events/policy will make the cache stale. The test proves exactly that.

Another option is to instrument SQL query counts or use a spy at the data-access boundary **while keeping cache/Redis real**, while avoiding mocking the repository instead of hitting a real DB when the goal includes verifying PostgreSQL.

## 9. Verifying invalidation: do not let fixtures clear production bugs for free

### Scenario to prove

1. The database contains an `OPEN` course.
2. The service reads it; Redis stores `true`.
3. An admin calls `closeCourse` through the Spring bean; PostgreSQL commits `CLOSED`.
4. The application listener deletes the cached value after commit.
5. The next call to `isOpen` reads the new source of truth and returns `false`.

```mermaid
sequenceDiagram
    participant Test as JUnit test
    participant Av as Availability proxy
    participant Redis as Redis
    participant Admin as Admin service proxy
    participant PG as PostgreSQL
    participant Listener as AFTER_COMMIT invalidator

    Test->>Av: isOpen(courseId)
    Av->>Redis: GET key → MISS
    Av->>PG: SELECT status → OPEN
    Av->>Redis: SET key=true, TTL
    Av-->>Test: true
    Test->>Admin: closeCourse(courseId)
    Admin->>PG: BEGIN; UPDATE CLOSED; COMMIT
    Admin->>Listener: CourseClosed AFTER_COMMIT
    Listener->>Redis: Evict key
    Admin-->>Test: completed
    Test->>Av: isOpen(courseId)
    Av->>Redis: GET → MISS
    Av->>PG: SELECT status → CLOSED
    Av->>Redis: SET key=false
    Av-->>Test: false
```

### Integration test

```java
@Test
void closingCourseEvictsStaleValueAfterDatabaseCommit() {
    // Arrange: warm Redis with OPEN.
    assertThat(availability.isOpen(courseId)).isTrue();
    assertThat(redisTemplate.hasKey(redisKey())).isTrue();

    // Act: production path, transaction + AFTER_COMMIT listener.
    administration.closeCourse(courseId);

    // Assert 1: PostgreSQL committed the change.
    assertThat(jdbc.queryForObject(
        "SELECT status FROM courses WHERE id = ?",
        String.class, courseId
    )).isEqualTo("CLOSED");

    // Assert 2: Old key was deleted by the application, NOT cleared by the test.
    assertThat(redisTemplate.hasKey(redisKey())).isFalse();

    // Assert 3: Subsequent read returns fresh data and warms the cache.
    assertThat(availability.isOpen(courseId)).isFalse();
    assertThat(cacheManager.getCache("course-open")
        .get(courseId, Boolean.class)).isFalse();
}
```

**Important:** `@BeforeEach` must not clear keys between **Act** and **Assert**; if the test calls `cache.clear()` itself before re-reading, it can pass even when production forgets to invalidate. This is the difference between **fixture isolation** and **business assertion**.

The test above assumes the listener runs synchronously when the transaction completes and the Redis connection is healthy; if invalidation goes through Kafka or a background job, wait for a completion signal with Awaitility instead of asserting eviction immediately when `closeCourse` returns.

## 10. Transactions and the inconsistency window between PostgreSQL and Redis

Redis and PostgreSQL do not normally participate in the same ACID transaction. Thus, "DB has committed" and "Redis has evicted" are **two separate events**.

### 10.1. Evicting before commit: stale cache can return

A race scenario:

```text
T1: BEGIN → UPDATE courses SET status=CLOSED (not yet committed)
T1: DEL cache key
T2: GET cache MISS
T2: SELECT PostgreSQL → sees OPEN (T1 not yet committed)
T2: SET cache key = OPEN
T1: COMMIT
Result: DB=CLOSED, Redis=OPEN until next TTL/invalidation.
```

This is why you should not assume `@CacheEvict` on the same method as `@Transactional` will **always evict after commit**. The ordering of transaction/cache advice and transaction-aware cache manager configuration matter. Solutions may include after-commit invalidation, a transaction-aware cache, outbox/event versioning, or controlled read policies.

### 10.2. Evicting after commit: a window and failure possibility still exist

`AFTER_COMMIT` reduces the risk of evicting before commit, yet the following can still happen:

- DB commit succeeds, Redis temporarily disconnects, so eviction fails.
- Another request reads stale Redis data in the window between commit and eviction.
- The listener process crashes after commit before evicting if the event lives only in process.
- Multiple instances process updates for the same key and write back to the cache out of order.

**An in-process listener is not durable delivery.** For high consistency requirements or multi-instance deployments, you may need outbox/CDC, key versioning, event retry/reconciliation, shorter TTLs, or avoiding caching highly sensitive data.

### 10.3. Rollback case

Tests must verify that a rolled-back update does not leave the cache in a wrong state:

```text
Given: PostgreSQL OPEN, Redis cached OPEN.
When:
  - Course-closing transaction starts.
  - After UPDATE but before COMMIT, a controlled failure occurs.
  - Transaction ROLLBACKs.
Then:
  - PostgreSQL remains OPEN.
  - Cache does not hold CLOSED.
  - Subsequent reads return OPEN.
```

Do not put `@Transactional` on a **test method** to simulate a **service** rollback: a `REQUIRED` service method can join the test transaction, preventing `AFTER_COMMIT` callbacks from running and making the test diverge from production. Trigger the error inside an application-managed transaction with **no outer test transaction**, then check both DB and cache.

### 10.4. Dedicated test for eviction failure

When Redis fails right after DB commit, the application must have a clear policy: return success because DB has changed and schedule a retry, or return an error while preserving idempotency so the client does not create duplicate side effects? Whichever policy is chosen, tests must:

1. Inject the failure at the **Redis eviction boundary**, keeping DB real.
2. Verify the DB transaction actually committed.
3. Verify the response against the API contract, rather than assuming `500` means DB rolled back.
4. Verify retry/reconciliation or TTL guarantees staleness is not unbounded.

This is not simply `Mockito.when(cache.evict(...)).thenThrow(...)` followed by claiming Redis outage is tested. Mocks are suitable for unit-testing application policy; separate failure integration tests are needed to verify Redis client/network behavior.

## 11. TTL: testing time-to-live without creating flaky tests

TTL (*time to live*) determines how long a cache entry remains valid. Redis can automatically expire keys by timestamp; a read after the expiry timestamp may observe that the key is gone.

### 11.1. Reading real TTL from Redis

```java
@Test
void cachedEntryHasFiniteTtl() {
    assertThat(availability.isOpen(courseId)).isTrue();

    Long seconds = redisTemplate.getExpire(
        redisKey(), java.util.concurrent.TimeUnit.SECONDS
    );
    assertThat(seconds).isNotNull();
    assertThat(seconds).isPositive();
    assertThat(seconds).isLessThanOrEqualTo(300L);
}
```

With a 5-minute configured TTL, `getExpire` returns remaining seconds. Redis can return special values `-1` when a key has no expiry or `-2` when the key does not exist; checking `>0` helps catch a missing TTL on new entries. **Do not assert exact equality to 300 seconds**, because scheduler delay, rounding/truncation, and CI speed make exact equality unstable.

### 11.2. Testing expiration and reload

To run fast, create **a separate TTL test class** configured with a short TTL such as `PT1S`, with a context/cache key isolated from the 5-minute class. After warming the cache:

```java
// Awaitility template for a test class configured with TTL = PT1S.
assertThat(availability.isOpen(courseId)).isTrue();
assertThat(redisTemplate.hasKey(redisKey())).isTrue();

await()
    .atMost(Duration.ofSeconds(8))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertThat(redisTemplate.hasKey(redisKey())).isFalse()
    );

// If the data source was mutated in a controlled manner,
// the next call must re-query PostgreSQL and return the new value.
```

This is a skeleton requiring Awaitility/Duration imports and a dedicated test class configured with its own TTL. Avoid `Thread.sleep(1000)` due to unstable timing. To prove **reload from DB**, after warming the cache you can update the DB directly in the TTL test (documented as simulating an external change), wait for the key to expire, and assert the new read receives the DB value.

### 11.3. Policies to distinguish

| Policy | Impact | What the test must verify |
| --- | --- | --- |
| Fixed TTL from write time | Key expires after configured duration | Expiry and reload |
| Time-to-idle (TTI) if supported | Reads may extend expiry | TTL before/after hits per provider/client |
| Do not cache null values | No key for empty results | Unknown course/negative caching |
| Negative cache with short TTL | Reduces load on missing data | Newly created data is not stuck as "not found" too long |
| TTL jitter | Spreads simultaneous expirations | Allowed TTL range, not exact seconds |

Redis/Spring Data Redis versions and configurations vary; do not assume every `RedisCacheManager` supports time-to-idle or jitter identically. Write tests matching the **actual policy**.

## 12. Serialization: do Java cache values round-trip with the right meaning?

Cache integration tests need more than key existence; values must encode and decode properly. `RedisCacheManager` may use the default serializer or a custom JSON serializer. Across multi-version application deployments, an object in Redis may be written by an old version and read by a new version.

### Common risks

- Values stored using JDK serialization where class/package or `serialVersionUID` changes prevent new code from reading them.
- JSON serializer losing type metadata or constructor/record mapping.
- Renaming enum names, field names, timezones, or changing `BigDecimal` precision.
- Two application versions sharing a key prefix with differing value schemas.
- Caching mutable objects assuming identical reference identity across calls, whereas Redis always serializes/deserializes over the network.

### Choosing tests based on real data

If the cache only stores `Boolean`, `cache.get(courseId, Boolean.class)` suffices to verify readback type within this example's scope. If storing `CourseSummary`, do:

```java
record CourseSummary(
    UUID id, String title, String status, Instant updatedAt
) {}

// Integration test idea:
// 1. Call service first; cache stores real object.
// 2. Read raw/typed Redis value with production serializer configuration.
// 3. Use a compatible Spring context/client to read it back.
// 4. Assert each field, enum/date, and contract version.
```

**A round-trip using the exact same serializer** can pass even when both sides violate the consumer contract. If the Redis value schema must remain compatible across versions, you need **golden payloads from older versions** and cross-version deserialization tests. Do not claim "all serializers are compatible" just because one JVM at one version can write and read itself.

### Key serialization is also a contract

A key built from a `UUID` may be converted to a string by Spring's conversion service inside `RedisCacheManager`, whereas `StringRedisTemplate` uses a String serializer. If a project customizes key serializers/SpEL, raw keys may differ from the `course-open::<uuid>` example. When asserting raw Redis keys, use the same prefix/conversion policy or inspect via `CacheManager` at the abstraction layer if the raw wire format is not part of the contract.

## 13. Nulls, missing values, and error results

A repository may fail to find a course. The application then needs an explicit policy:

- **Do not cache exceptions:** subsequent misses still hit the DB; sensible when not-found is abnormal.
- **Negative caching:** cache a "does not exist" representation with a short TTL to avoid repeated DB queries.
- **Cache null values:** may use a special placeholder depending on the provider.
- **Return 404 at the HTTP boundary:** callers receive consistent errors rather than turning missing into `false` ("course closed").

`spring.cache.redis.cache-null-values=false` does not guarantee every `Optional.empty()` or error behaves as you intend; exact behavior depends on return types and Spring Cache interception. Write a test:

```text
Given: courseId does not exist in PostgreSQL, Redis has no key.
When: call GET availability.
Then: HTTP 404 per contract, not a misleading false.
And: Redis key/negative-cache behavior matches policy.
```

Then create a new course with the same ID **in a separate controlled test** to verify that negative caching does not block the application from seeing new data for too long. Appropriate invalidation or TTL must be considered.

## 14. Cache stampede and concurrent reads

When a hot key expires, many concurrent requests may miss and query PostgreSQL simultaneously (*cache stampede*).

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant Redis as Redis
    participant PG as PostgreSQL
    A->>Redis: GET hot-key → MISS
    B->>Redis: GET hot-key → MISS
    A->>PG: SELECT course
    B->>PG: SELECT course
    PG-->>A: OPEN
    PG-->>B: OPEN
    A->>Redis: SET hot-key
    B->>Redis: SET hot-key
```

`@Cacheable(sync = true)` can ask the cache provider to synchronize loads for the same key where supported, yet it **does not guarantee single-flight across multiple application instances/Redis clients/processes**. Redis distributed locks, stale-while-revalidate, TTL jitter, or request coalescing carry different trade-offs.

### Choosing appropriate concurrency tests

1. **Unit/component test:** measure that the loader is invoked once under controlled simulation, if supported by config/provider.
2. **Single-JVM Redis integration test:** multiple threads miss concurrently, measuring SQL query counts and final state. Do not assert a fixed thread execution order.
3. **Multi-instance test:** two separate processes/contexts sharing Redis, using SQL telemetry and synchronization points to verify cross-instance coordination.

Do not use `Thread.sleep` to try to induce a race; use `CountDownLatch`/`CyclicBarrier` with timeouts, properly shut-down executors, and independent fixtures.

## 15. Even a true cache hit can be functionally wrong due to under-scoped keys

Especially on a multi-tenant learning platform, caching access permissions or subscription states risks data leakage.

Anti-pattern example:

```java
@Cacheable(cacheNames = "access-permission", key = "#p1")
public boolean canAccess(UUID tenantId, UUID courseId, UUID userId) {
    // Queries by tenantId, courseId, and userId
}
```

`#p1` is only `courseId`, omitting tenant and user. If course IDs are shared or permissions vary per user, a cache hit can return another user's data.

An alternative design must reflect **every variable affecting output**:

```java
@Cacheable(
    cacheNames = "access-permission",
    key = "{#p0, #p1, #p2}"
)
public boolean canAccess(
        UUID tenantId, UUID courseId, UUID userId) {
    // ...
}
```

With Spring Cache SpEL, a composite key needs stable serialization/conversion for Redis, especially across app versions. In some systems, a custom `KeyGenerator` producing a clearly partitioned/versioned string is preferable to relying on list-key representation. Tests must include **at least two contrasting users/tenants** and verify hits independently.

**Do not cache security decisions for too long** if policies change rapidly; consider versioned keys, event invalidation, short TTLs, or bypassing cache at high-risk boundaries.

## 16. Redis failures: fail-open or fail-closed?

An application using Redis cache to speed up PostgreSQL queries must define behavior when Redis is unavailable. **Spring Cache does not automatically "ignore all Redis errors and go to the DB"** in all configurations: Redis client exceptions can propagate to the request. Going fail-open requires an explicit and tested `CacheErrorHandler`/fallback policy.

| Strategy | When appropriate | Risks and tests |
| --- | --- | --- |
| **Fail-open to DB** | Cache only optimizes performance; DB is source of truth | Redis down → still returns right data from DB, monitor DB load, never swallow persistence errors |
| **Fail-closed** | Cache is part of an invariant/security/coordination boundary with no safe fallback | Redis down → clearly reject/503, disallow unsafe behavior |
| **Bounded stale cache** | Availability/read-heavy, tolerates update delay | Test staleness bounds and data permissions |
| **Circuit breaker/backoff** | Avoid overloading Redis/DB during incidents | Test recovery, metrics, and retries |

### Two-level test design

**Policy test:** replace the cache boundary with a test double configured to throw errors to verify application handling. Valid for unit-testing fail-open logic, but does not prove Lettuce/Redis TCP/disconnect behavior.

**Failure integration test:** run Redis Testcontainers, simulate disconnection by stopping/pausing Redis or injecting a network fault while keeping PostgreSQL healthy; verify HTTP/service outcomes and logs/metrics per policy. Then restore Redis and verify the cache resumes functioning. This test must manage its own container/context lifecycle to avoid crashing a shared Redis used by parallel tests.

**Specifically:** if Redis holds distributed locks, idempotency markers, or auth/session state, fail-open can cause business errors or security vulnerabilities. Do not choose fail-open merely to make requests always return 200.

## 17. Multiple instances: a single context cannot prove coherence

When deployed across multiple Spring Boot instances, each instance has its own `ApplicationContext` and singleton beans while sharing Redis and PostgreSQL. If instance A mutates the DB, B must observe the new result according to the contract.

### Appropriate test pattern

```text
Given:
  Instances A and B have separate contexts/processes.
  Both point to the same test Redis and PostgreSQL.
  Course X in DB = OPEN.

When:
  B reads X and warms Redis.
  A closes X via business operation, DB commits.
  System invalidation is propagated to cache consumers.

Then:
  B reads X and receives CLOSED within the defined consistency bound.
  Old local in-memory cache is not used if sync is required by policy.
```

A unit test with two Java objects sharing a fake cache is not equivalent to **two Spring application instances**. If production layers local Caffeine + Redis L2, you must test invalidating **both local cache and Redis**; deleting a Redis key does not automatically clear Caffeine on each instance.

### State consistency boundaries explicitly

- **Strong-ish/read-after-write:** the caller that just updated must see new data; requires an explicit mechanism.
- **Bounded staleness:** allows stale cache up to a maximum time/version bound.
- **Eventual consistency:** after invalidation events, nodes converge without guaranteeing immediacy.

Tests must wait and assert according to that policy rather than demanding "all nodes see it immediately" if the system only promises eventual consistency.

## 18. Kafka/outbox for distributing invalidation: additional boundaries

When course changes pass through the service, a distributed design might do:

1. Inside the PostgreSQL transaction, update the course and insert a `CourseStatusChanged` outbox record.
2. After commit, a publisher sends the Kafka event.
3. Consumers on each instance handle the event and evict local/Redis cache by key.
4. On retry/replay, eviction must be idempotent; consumers track event ID/version.

```mermaid
flowchart TD
    Admin["Admin API"] --> Tx["PostgreSQL transaction"]
    Tx --> PG[("courses")]
    Tx --> Outbox[("outbox_events")]
    Outbox --> Pub["Outbox publisher"]
    Pub --> Kafka[("Kafka Testcontainer")]
    Kafka --> A["Instance A listener"]
    Kafka --> B["Instance B listener"]
    A --> Redis[("Shared Redis")]
    B --> Redis
    A --> LocalA["Local cache A if any"]
    B --> LocalB["Local cache B if any"]
```

### Two valuable independent tests

| Test | Real boundary | Oracle |
| --- | --- | --- |
| API → DB/outbox | Real controller/service, PostgreSQL | Course committed, outbox holds right event/version |
| Outbox → Kafka → invalidator | Real publisher/consumer, Kafka + Redis | Broker received event, listener processed, key evicted |

Merely querying the outbox does not prove Kafka received the record. Merely calling `listener.handle(event)` does not prove topics, deserializers, and consumer groups are configured properly. When testing a full async chain, use a dedicated `eventId`/`correlationId` and await bounded completion with Awaitility.

For negative assertions like "the event did not alter the cache", wait for a signal that the event was processed/acked or reached a terminal state; do not query Redis immediately after `kafkaTemplate.send(...)` and draw conclusions.

## 19. HTTP boundary: when do you need MockMvc vs. a real server?

Choose the test level based on the contract you want to prove:

### 19.1. Service–Redis–DB

When the goal is cache keys, hit/miss, and transactional invalidation, testing the Spring-managed service bean directly against two real containers can be fast and focused.

### 19.2. HTTP → Service → Redis → DB

If bugs might live in ID mapping, security, or response rendering:

```java
@SpringBootTest
@AutoConfigureMockMvc
class CourseAvailabilityHttpIT {
    @Autowired MockMvc mvc;

    @Test
    void getAvailabilityReflectsClosedCourse() throws Exception {
        // Given: test seeded the course and closed it via real service.
        mvc.perform(get("/api/courses/{id}/availability", courseId))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.open").value(false));
    }
}
```

This is a skeleton: it requires both containers and corresponding beans/configs, `get`/`jsonPath` imports, and suitable authentication. `MockMvc` runs in-process and does not prove TCP/TLS/gateway behavior. If a security filter blocks the request due to a missing principal, the test never reaches the cache boundary.

### 19.3. HTTP via `RANDOM_PORT`

When transport, serialization, and server filters are part of the contract, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` with a real HTTP client. Requests run on a separate server thread, so **SQL fixtures created inside an uncommitted test-managed transaction may be invisible**. Seed committed fixtures and do not rely on test `@Transactional` rollback to clean up data committed by the server.

### Do not mock the exact boundary under proof

`@WebMvcTest` with `@MockitoBean CourseAvailabilityService` is suitable for testing controller status/JSON, but **does not** prove Redis hit/miss. Conversely, you do not need to spin up MVC to prove Redis TTL if the API contract is out of scope.

## 20. Fixtures and data isolation across tests sharing Redis

A common source of flakiness: tests share a Redis container/database, and each `@BeforeEach` runs `FLUSHDB` to start clean. When the suite runs in parallel, test A can wipe keys that test B just warmed.

### Isolation strategies in priority order

1. **Unique keys per test** using UUIDs and appropriate namespaces.
2. **Exact-key cleanup** owned by the test, avoiding full Redis scans.
3. **Separate database fixtures** per course/learner ID and tenant.
4. **Do not use a test transaction to simulate commit** when testing `AFTER_COMMIT` invalidation.
5. **Dedicated container or logical Redis namespace** if the test is destructive/infrastructure-level or modifies global config.
6. **Deliberate resource locks/serial execution** for tests forced to share keys or reset global state.

### Be careful with Redis operations

| Operation | Use in tests? | Reason |
| --- | --- | --- |
| `GET`/`TTL`/`EXISTS` on fixture key | Yes | Direct oracle, minimal side effects |
| `DEL` on exact fixture key | Yes, when cleanup applies | Does not touch other tests |
| `SCAN` with dedicated prefix | Usable under controlled conditions | Avoids `KEYS *` on shared Redis |
| `FLUSHDB` | Only on a Redis instance dedicated to destructive tests | Wipes all keys in the logical DB |
| `FLUSHALL` | Avoid in shared environments | Wipes all logical DBs in the Redis instance |
| Using different `SELECT` DB indices per test | Not strong isolation | Redis Cluster/managed Redis has limits; same server still shares resources |

Some Redis deployments do not support multiple logical DBs like standalone Redis. Prefix-based namespacing or dedicated instances/containers are easier to control and map to production topologies.

### Context cache and Testcontainers lifecycle

Spring TestContext can cache `ApplicationContext` across multiple test classes, whereas Testcontainers `@Container static` fields are typically scoped per test class. If a cached context retains a Redis connection to a stopped container from class A, class B can hit `connection refused`.

Keep container lifecycles **compatible** with Spring context caching, or isolate contexts for different connection configurations. `@DirtiesContext` can force a fresh context when truly needed, but does not delete external Redis/PostgreSQL data. Do not use it as a default cache-cleaning mechanism.

## 21. Identifying "false green" tests

| Code/test symptom | Why it can be false green? | How to strengthen evidence |
| --- | --- | --- |
| `assertThat(service.isOpen(id)).isTrue()` | Might just query DB without caching | Assert Redis key/value or SQL query count |
| Calling `isOpen` twice returns true | Two DB queries also return true | Observe hit via instrumentation or controlled DB-bypass mutation in diagnostic hit test |
| `@SpringBootTest` with in-memory cache provider | Redis is never exercised | Assert `RedisCacheManager` and real Redis keys |
| Calling `cache.clear()` before asserting post-update | Test masks missing eviction | Clear only in Given; after Act, let production evict |
| `@Transactional` on `AFTER_COMMIT` invalidation test | Test rolls back, listener never runs | Use real application transactions without wrapping test tx |
| `verify(mockRedisTemplate).opsForValue()...` | Only tests mock interaction, no Redis protocol | Real Redis Testcontainers |
| `@Cacheable` on object created via `new` | Bypasses Spring proxy | Inject service bean from context |
| Querying PostgreSQL inside the same test transaction | May read uncommitted data | Observe from independent oracle after service/request commit |
| TTL test asserting exactly 300 seconds | Flaky due to elapsed time and rounding | Assert range, use Awaitility |
| Redis outage test only mocking exceptions | Does not test driver network/reconnect behavior | Fault integration with container |
| Single tenant, single user | Key missing tenant/user still passes | Contrasting fixtures for two tenants/users |
| One context, one JVM | Misses cross-instance coherence bugs | Test two contexts/processes sharing Redis |
| Querying Redis right after publishing to Kafka | Listener may not have processed yet | Wait for event/job terminal state |
| Using `FLUSHDB` in every `@BeforeEach` | Wipes keys of concurrent tests | Unique UUID/prefix, selective cleanup |

## 22. Triage workflow when cached results are wrong

```mermaid
flowchart TD
    A["API/service returns wrong or stale data"] --> B{"Does PostgreSQL have the right value?"}
    B -->|No| C["Check transactions, SQL, migrations, fixtures"]
    B -->|Yes| D{"Does Redis have a stale key/value?"}
    D -->|No| E["Check mapping, queries, security, cache miss path"]
    D -->|Yes| F{"Are key and namespace right?"}
    F -->|No| G["Fix SpEL/key converter/tenant scope"]
    F -->|Yes| H{"Did eviction run after commit?"}
    H -->|No| I["Check proxy/AOP, listener, event, tx boundary"]
    H -->|Yes| J["Check races, Redis failures, TTL, multi-instance"]
    C --> K["Re-run with isolated fixture"]
    E --> K
    G --> K
    I --> K
    J --> K
```

### Symptom and investigation matrix

| Symptom | Possible cause | Evidence to gather |
| --- | --- | --- |
| Redis lacks key after method call | Missing `@EnableCaching`, self-invocation, wrong cache name | `CacheManager` type, proxy, key/TTL |
| Cache always misses | TTL too short, unstable key, custom serializer mismatch | Generated key across requests, Redis TTL |
| Two courses return the same value | Wrong SpEL key or missing ID | Raw keys per fixture, data source values |
| Tenant A sees B's data | Key missing tenant/user or shared local cache | Two-tenant fixture, key policy |
| DB CLOSED, cache OPEN after close | Eviction didn't run, ran before commit, or Redis failed | SQL commit, after-commit listener, Redis key |
| Update rolled back but cache changed | Eviction/put ran before rollback | Transaction boundary and cache writes |
| `ClassCastException` on cache read | Incompatible serializer/value schema | Redis value, application versions |
| Test passes locally, fails in CI | Containers/ports, timing, context cache, shared Redis state | Docker logs, test IDs, cache prefix |
| Cache test passes but HTTP returns `401/403` | Security filter blocks before service | Principal/token/CSRF |
| Redis outage causes `500` | Missing fail-open policy or client timeout | Error handler, timeout, DB fallback |
| Frequent DB reads despite cache hits | Calls bypass proxy, cache misses, unstable keys | SQL metrics and Spring bean call path |
| Cache still stale after Kafka event | Listener stopped/lagging, wrong topic/key | Broker probe, consumer group, ack, correlation ID |

### Layer-by-layer diagnostic checklist

1. Verify PostgreSQL **source of truth** with SQL scoped by ID/tenant.
2. Verify the actual **Spring CacheManager**, cache name, SpEL key, and proxy invocation.
3. Check **Redis** for the right key, value, and TTL; do not use global keys as an oracle.
4. Inspect application transactions and **invalidation timing** relative to commit.
5. Verify whether the service runs through a Spring proxy or self-invocation.
6. Check Redis client errors, timeouts, connection pools, and fallback policies.
7. Check event/Kafka/async completion and consistency windows if applicable.
8. Compare isolated vs. full-suite runs: fixtures, parallelism, context cache, container lifecycle.

When logging diagnostics, include test UUID/correlation ID, cache name, key hash/namespace, and timestamps; do not log credentials, bearer tokens, real user data, or Redis secrets.

## 23. Exercise: choose the right test layer for each bug

The engineering team logged five bugs:

**Bug A:** `CourseAvailabilityService` always queries the DB despite `@Cacheable`.

**Bug B:** `closeCourse` commits `CLOSED` in PostgreSQL, yet users still occasionally receive `OPEN`.

**Bug C:** Two tenants share a course ID, and tenant B erroneously reads tenant A's permission.

**Bug D:** Redis downtime causes all `GET availability` requests to return `500`, whereas the product requires falling back to PostgreSQL.

**Bug E:** After Kafka `CourseStatusChanged`, instance B's local cache is not evicted even though the Redis key was deleted.

### Tasks

For each bug, select the **minimal boundary sufficient to catch the bug** and an additional integration test if needed.

| Bug | Primary boundary | Test action | Oracle |
| --- | --- | --- | --- |
| A | Spring service ↔ Redis, optionally with real DB | Warm the same key, test hit | Redis key/value, query count, or deliberate stale read when bypassing DB update |
| B | Application ↔ Redis ↔ PostgreSQL | Warm OPEN → close via service tx → read again | DB CLOSED, key evicted, service returns false; separate race test if needed |
| C | Key generator/service + Redis | Two tenants/users with same course ID | Independent key partitions, no permission leak |
| D | Redis fault integration + PostgreSQL | Disconnect Redis, call service/API | DB fallback per policy, error metrics recorded |
| E | Multi-instance + Kafka/Redis/local cache | A updates, B warms and consumes event | Broker receives event, B evicts local, subsequent read is accurate |

### Deep practice: prove the invalidation test is not "cleared for free"

1. Seed PostgreSQL course X = OPEN with no Redis key present.
2. Call `availability.isOpen(X)` to warm the cache.
3. Call `administration.closeCourse(X)` via the real bean, **without** calling `cache.clear()`.
4. Assert DB = CLOSED, Redis key gone, re-read = false.
5. Temporarily remove `cache.evict`/listener code on an experimental branch; verify the test **fails**.
6. Restore the code; inject a fault rolling back the transaction before commit; DB must remain OPEN and cache must not hold CLOSED.
7. Repeat with Redis temporarily disconnected during eviction; document the policy behavior and reconciliation approach.

Deliberately introducing a bug to confirm tests turn red when an invariant breaks is **detection-power checking** (*mutation-style reasoning*), rather than optimizing solely for passing test counts.

### Self-assessment questions

1. When PostgreSQL is the source of truth, under what circumstances can a Redis cache hit be wrong?
2. Why don't two service calls returning the same value prove a cache hit?
3. Does `@Cacheable` work automatically when a test instantiates the service with `new`?
4. When should you use a simulated cache test vs. real Redis Testcontainers?
5. Why might a test with default `@Transactional` rollback fail to trigger an `AFTER_COMMIT` invalidator?
6. Through what execution sequence does evicting before DB commit cause stale cache?
7. Does `@TransactionalEventListener(AFTER_COMMIT)` guarantee atomic commits across Redis and PostgreSQL?
8. To prove Redis TTL, should you assert exactly 300 seconds? Why or why not?
9. What security flaw can arise if a key lacks `tenantId`?
10. Why does `FLUSHDB` in `@BeforeEach` cause flakiness under parallel execution?
11. What error can a cached Spring context pointing to stopped Redis container A cause in a subsequent test class?
12. If a cache previously stored only Booleans, what extra concerns arise when switching to complex objects?
13. When Redis is unreachable, is fail-open always safe?
14. Does an outbox row prove a Kafka consumer has evicted cache on instance B?
15. How do you test cache coherence between two application instances?

## 24. Checklist for reviewing application–cache–database integration tests

- [ ] **Source of truth**, cached data, and consistency/TTL policies are clearly documented.
- [ ] Boundary is explicitly chosen: key logic, Spring Cache, real Redis, real PostgreSQL, HTTP, or multi-instance.
- [ ] Dependencies **within scope** are real beans/infrastructure; mocks are placed only outside scope.
- [ ] `CacheManager` is verified to be a Redis implementation when claiming Redis testing.
- [ ] Tests invoke the service through a Spring-managed proxy; self-invocation/AOP caveats are addressed.
- [ ] Keys include all tenant/user/ID/filter/version dimensions affecting output.
- [ ] Fixtures use isolated IDs; no `FLUSHALL`/`FLUSHDB` on shared resources.
- [ ] Redis host/port come dynamically from Testcontainers; PostgreSQL uses Testcontainers and real migrations.
- [ ] Cold miss asserts key/value existence and accurate data from DB.
- [ ] Hits have corroborating evidence, not just two calls returning the same value.
- [ ] Invalidation tests warm the cache **before Act** and do not manually clear cache **after Act**.
- [ ] Transaction commit/rollback and eviction timing are examined; test transactions do not mask behavior.
- [ ] TTL tests use appropriate timeouts/ranges, avoiding brittle `Thread.sleep`.
- [ ] Unknown/null/negative-cache scenarios are tested per policy.
- [ ] Serializers and key formats are tested when caching complex DTOs or requiring cross-version compatibility.
- [ ] Redis outage behavior is defined and tested appropriately; fail-open is not assumed blindly.
- [ ] With Kafka/async flows, tests await completion and verify real broker/consumers when in scope.
- [ ] With multiple instances, cache coherence and local cache invalidation are tested separately if required.
- [ ] Context caching and Redis/PostgreSQL container lifecycles are compatible across test classes.
- [ ] CI actually discovers and executes the cache integration group; verify test counts, container logs, and metrics on failure.

## 25. Summary

**Choosing test boundaries between application, cache, and data source** is a decision about **what evidence is needed**, not how many annotations to add. Key-logic tests can run fast with fake objects; Spring Cache tests must traverse proxies; Redis TTL/serializer tests need real Redis; post-update consistency tests need both Redis and PostgreSQL with real application transactions. HTTP, Kafka, and multiple instances should be pulled in only when those exact boundaries contain the risks to be proven.

Build tests with isolated fixtures and keys, inspect **both the source-of-truth state and cache state**, verify commit/invalidation timing, distinguish genuine cache hits from coincidentally matching results, and never let test cleanup mask bugs. With JUnit, Spring TestContext, Redis/PostgreSQL Testcontainers, and independent oracles, your integration test suite will reflect true application behavior, catch stale data or key leaks, and stay reliable in CI.
