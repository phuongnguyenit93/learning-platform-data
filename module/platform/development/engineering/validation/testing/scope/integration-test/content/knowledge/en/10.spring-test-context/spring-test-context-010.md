# Keeping Singleton State from Contaminating Tests Sharing a Context

## 1. Why Does a Test Pass Alone Yet Fail in a Full Suite Run?

Suppose a learning platform's test suite contains two scenarios:

- Scenario A: a course is open, and a learner enrolls successfully.
- Scenario B: a course is closed, and the enrollment request must be rejected.

Both tests create their own PostgreSQL fixtures. When run per class, both pass. Yet running the entire suite occasionally causes B to observe "course still open" from a cache or mutable field inside a singleton mutated by A. The database may have rolled back or been cleaned up, while **in-memory state inside a Spring bean persisted**.

This is **cross-test state contamination**. It destroys test independence, introduces order-dependent failures, and often surfaces only during parallel CI execution or when Spring reuses an `ApplicationContext`.

In the **Spring TestContext** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we learn how to safeguard test independence for integration tests spanning API, service, database, messaging, and external dependencies. This lesson focuses on **singletons with mutable state**, how Spring TestContext caches and reuses contexts, and fixture, transaction, and Testcontainers strategies that keep CI suites stable.

> Core principle: **Never rely on recreating test instances or rolling back the database as a substitute for controlling shared singleton state.** First design singletons with as little mutable state as possible; where state must exist, clearly define its owner, lifecycle, isolation strategy, and reinitialization checks.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish the lifecycles of **JUnit test instances**, **Spring singleton beans**, the **`ApplicationContext` cache**, **database containers**, and **business data**.
2. Spot state leaks via mutable fields, Spring Cache, in-memory idempotency stores, fake beans, static variables, schedulers, and async callbacks.
3. Choose among **stateless design**, uniquely keyed fixtures, deliberate resets, and `@DirtiesContext` based on state type.
4. Write JUnit/Spring TestContext integration tests with PostgreSQL Testcontainers that verify cache invalidation and DB state without order dependence.
5. Isolate side effects from Kafka, HTTP stubs, transactions, and parallel execution.
6. Diagnose tests that pass individually yet fail when run as a suite in CI.

## 2. Singletons Are Scoped to the Context, Not Forever Across the Application

Under Spring's default scope, a singleton bean typically has **one instance per bean definition within an `ApplicationContext`**. It is not necessarily a JVM-wide singleton: two separate application contexts can hold two distinct instances of the same bean class.

Conversely, Spring TestContext can **reuse the same application context across multiple test methods and classes** sharing equivalent configuration. In that case, singleton beans inside are also reused; their fields are not automatically reset after each method.

```mermaid
flowchart TD
    A["JUnit test class A<br/>test instances A1 / A2"] --> C["Spring TestContext cache"]
    B["JUnit test class B<br/>test instance B1"] --> C
    C --> D["Reused ApplicationContext"]
    D --> S["Singleton EnrollmentService"]
    D --> K["Singleton CacheManager"]
    D --> R["Singleton Repository / DataSource"]
    R --> PG[("PostgreSQL Testcontainer")]
    S --> K
    E["JUnit test class C<br/>different config"] --> F["Separate ApplicationContext"]
    F --> S2["Different singleton instance"]
```

This diagram is conceptual: two classes share a context only when **Spring TestContext cache keys truly match**, including all cache-relevant configuration elements. Merely sharing `@SpringBootTest` does not guarantee context reuse.

### Five Lifecycles to Keep Separate

| Entity | Typical lifecycle | What persists across tests? |
| --- | --- | --- |
| **JUnit Jupiter test instance** | Fresh per test method by default (`PER_METHOD`) | Fields on the **test instance** normally do not persist across methods |
| **Spring `ApplicationContext`** | Loaded on demand; cached and reusable across classes | Bean definitions, singleton instances, context-managed components |
| **Singleton bean** | Single instance in the context until context closes | Any mutable fields, internal caches, counters, queues, references |
| **PostgreSQL/Kafka Testcontainers** | Per class, group, or JVM depending on config | DB/topic data can persist if containers are shared |
| **Test data** | Governed by setup/cleanup/transactions | Can remain in DB, caches, brokers, or external systems |

A common misconception: JUnit's `@TestInstance(PER_CLASS)` changes only the **test instance** lifecycle. It is not a toggle for Spring singletons and does not clean state inside `ApplicationContext`.

## 3. State Contamination Mechanics: An Easy-to-Miss Propagation Path

Suppose `CourseOpenService` caches lookups to reduce database queries:

1. Test A prepares course `course-123` with status `OPEN`.
2. Calling `isOpen(course-123)` caches `true` in the singleton cache.
3. Test A finishes and rolls back or deletes the database row.
4. Test B inserts a course with **the same ID** but status `CLOSED`.
5. Test B calls `isOpen(course-123)` and receives stale `true` from cache instead of querying the database.

```mermaid
sequenceDiagram
    participant A as Test A
    participant Cache as Singleton cache
    participant DB as PostgreSQL
    participant B as Test B
    A->>DB: Seed course-123 = OPEN
    A->>Cache: isOpen(course-123)
    Cache->>DB: SELECT status
    DB-->>Cache: OPEN
    Cache-->>A: true (cached)
    A->>DB: Cleanup / rollback
    B->>DB: Seed course-123 = CLOSED
    B->>Cache: isOpen(course-123)
    Cache-->>B: true (stale value)
    Note over B,DB: No new SELECT; test B is contaminated
```

Notably: **database rollbacks do not roll back the Java heap or caches**. A transaction undoes `INSERT`/`UPDATE`, yet does not undo:

- A `HashMap` or `ConcurrentHashMap` inside a singleton;
- Spring Cache/Redis without dedicated rollback coordination;
- Mutated static fields or environment variables;
- Messages already sent to Kafka;
- HTTP requests already sent to partners or stubs;
- Asynchronous tasks already scheduled.

Thus, an isolation strategy cannot consist solely of putting `@Transactional` on every test.

## 4. Classifying State Before Picking a Fix

Not all retained state is a bug. Some singletons **legitimately** hold caches, pools, or metrics; the question is whether they are allowed to retain information from a previous test.

| State source | Example | Lifetime | Typical failure | Preferred remedy |
| --- | --- | --- | --- | --- |
| Mutable service field | `lastCourseId`, `currentLearner`, `lastError` | One singleton per context | One request/test overwrites another's state | Remove fields; use local variables or immutable commands |
| In-memory counter | `Map<learnerId, attempts>` | Context or JVM | Later tests hit false limits; races under parallel runs | Extract store with explicit lifecycle and test keys/namespaces |
| Spring Cache | Course availability cache | Context; or out-of-process by provider | Returns stale data; order-dependent tests | Unique fixture IDs, business eviction, controlled clear in setup |
| Mutable static field | `static Set<String> seenIds` | Classloader/JVM | Survives even when context closes | Avoid global mutable state; explicit cleanup if unavoidable |
| In-memory idempotency | `ConcurrentHashMap<eventId, Boolean>` | Consumer singleton | Later test's message treated as already processed | Persist idempotency durably or isolate namespaces; test replays |
| Clock/test overrides | `MutableClock` bean or static time holder | Context/JVM | Subsequent tests run in "yesterday" | Use fixed/immutable Clocks per scenario or reset explicitly |
| HTTP stub mappings | WireMock mappings, request journal | Stub instance/container | Test receives response stubbed by another test | Reset stub state per test, isolate mappings/IDs |
| Kafka consumer/probe | Record queues, consumer offsets, group IDs | Broker/listener/consumer | Reads wrong events, misses messages | Unique `eventId`/groups/topics; await processing completion |
| Async tasks/schedulers | Tasks still running after test ends | Context-managed executor | Writes DB/cache post-cleanup | Synchronize on completion, disable out-of-scope schedulers |
| DB/Testcontainers | Leftover enrollment/outbox rows | Container/data volume | Queries match old records | Unique UUIDs, proper transactions, cleanup or dedicated schemas |

Use this table as a **state inventory** whenever a test becomes order-dependent. It prevents picking the wrong tool: wiping PostgreSQL does not clear a static map; `@DirtiesContext` does not clear a Kafka topic outside Spring.

## 5. Anti-Pattern: Singleton Holding Request Data in Fields

An unsafe design:

```java
@Service
class EnrollmentDecisionService {
    private UUID lastLearnerId;       // Mutable, shared
    private boolean lastWasEligible;  // Mutable, shared

    boolean canEnroll(UUID learnerId, UUID courseId) {
        lastLearnerId = learnerId;
        lastWasEligible = validateBusinessRules(learnerId, courseId);
        return lastWasEligible;
    }

    // Illustrates anti-pattern; business dependencies omitted.
    private boolean validateBusinessRules(UUID learnerId, UUID courseId) {
        return true;
    }
}
```

Two concurrent requests can overwrite `lastLearnerId` and `lastWasEligible`. Even with `volatile` or `AtomicReference`, the field remains **shared state with broken semantics**: atomicity on one operation does not turn "last user" into per-request data.

Preferred design:

```java
@Service
class EnrollmentDecisionService {
    private final CourseRepository courseRepository;

    EnrollmentDecisionService(CourseRepository courseRepository) {
        this.courseRepository = courseRepository;
    }

    boolean canEnroll(UUID learnerId, UUID courseId) {
        // All call state resides in local variables.
        Course course = courseRepository.findRequired(courseId);
        boolean eligible = course.isOpenForEnrollment();
        return eligible;
    }
}
```

`CourseRepository` and `Course` are illustrative application types. The key point is that **singleton services hold immutable (`final`) dependencies without storing per-request state in fields**. A stateless singleton bean is easier to reuse, parallelize, and test.

### What If Business Logic Genuinely Needs State?

Separate the concerns:

- **Per-request state:** keep in parameters, local variables, or immutable commands/results.
- **Long-lived business state:** persist in a repository/database protected by transactions and constraints.
- **Rebuildable cached state:** use a cache with accurate keys, invalidation policies, and clear TTLs.
- **Session/workflow state:** use dedicated structures with clear ownership and lifecycles rather than stuffing state into singleton services.

Never switch a bean to `prototype` or `request` scope merely to hide a bug. Changing scopes complicates lifecycle management when the root problem is misplaced mutable data.

## 6. Recognizing a Test with State Leakage

This example **intentionally fails** to demonstrate the bug; never place order-dependent tests like this in a real regression suite.

```java
@Component
class LastEnrollmentTracker {
    private UUID lastCourseId;

    void record(UUID courseId) {
        lastCourseId = courseId;
    }

    UUID lastCourseId() {
        return lastCourseId;
    }
}

@SpringBootTest
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class SingletonLeakDemonstrationTest {
    @Autowired LastEnrollmentTracker tracker;

    @Test
    @Order(1)
    void firstScenarioRecordsCourse() {
        tracker.record(UUID.randomUUID());
        assertThat(tracker.lastCourseId()).isNotNull();
    }

    @Test
    @Order(2)
    void secondScenarioAssumesCleanBean() {
        // Intentionally fails: shared context keeps prior test's singleton.
        assertThat(tracker.lastCourseId()).isNull();
    }
}
```

Why does `@TestInstance(PER_METHOD)` not save this? Because JUnit creates two separate `SingletonLeakDemonstrationTest` objects, yet both inject **the exact same `LastEnrollmentTracker` bean**. If another test class matches the cache key, the leak can spread across classes too.

**Do not "fix" the demo using `@Order` to force a "cleanup test" to run beforehand.** In production suites, each scenario must establish its own preconditions and remain responsible for its own state.

## 7. Prioritized Prevention Strategies

Rather than jumping straight to `@DirtiesContext`, move from the lowest-cost, most root-cause-aligned fix upward:

1. **Stateless design:** remove request or business mutable fields from singletons.
2. **Key-based partitioning:** use unique UUIDs, correlation IDs, or tenant/test namespaces instead of shared fixed keys.
3. **Make invalidation production behavior:** updating a course must evict/update the cache per contract, not only during tests.
4. **Reset at controlled setup/teardown boundaries:** only for resources with clean reset APIs and clear lifecycles, such as Spring Cache or test HTTP stubs.
5. **Isolate real resources:** separate databases/schemas/containers, Kafka topics/groups, or HTTP stub instances when side effects cannot simply roll back.
6. **Use `@DirtiesContext` when the context itself is unsafe to reuse:** bean graphs or singleton state cannot be cleanly reset.

| Strategy | Pros | Cons | When to use |
| --- | --- | --- | --- |
| Stateless singleton | Lowest risk, concurrency-safe | May require service refactoring | Request state currently lives in fields |
| Unique fixture keys | Simple, isolates parallel runs | Does not fix broken global cache keys or static state | State is partitioned by ID |
| Explicit cache eviction/reset | Fast, preserves context cache | Risks hiding invalidation bugs if misused | Independent test setup on managed caches |
| Dedicated beans/adapters with clear lifecycles | Easy to test, separates business and infra | Adds interfaces/configuration | Buffers, idempotency stores, or stateful fakes |
| Separate containers/schemas | Strong DB/broker isolation | Heavy startup, higher resource usage | Out-of-context state cannot be safely shared |
| `@DirtiesContext` | Fresh context when genuinely needed | Slow; does not clean out-of-context state | Test breaks singleton/wiring with no safe reset |

A test must never be "fixed to green" by wiping the very evidence under verification. For instance, when testing that updating a course evicts a stale cache entry, **never clear the cache manually between the update and the assertion**, as that masks the exact bug you are testing for.

## 8. Spring Cache: Keeping Fixtures Clean While Verifying Real Invalidation

Spring Cache is a classic contamination vector because `CacheManager` is typically a context-shared bean. Caches can live in memory (e.g., `ConcurrentMapCache`), Redis, or an external provider. **The cache backing determines where resets must apply.**

### 8.1. Illustrative Business Caching Mechanism

Assume a PostgreSQL table `courses(id, code, status)` and Spring caching enabled. Two services:

```java
@Service
class CourseAvailabilityService {
    private final JdbcTemplate jdbc;

    CourseAvailabilityService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Cacheable(cacheNames = "course-open", key = "#courseId")
    public boolean isOpen(UUID courseId) {
        String status = jdbc.queryForObject(
            "SELECT status FROM courses WHERE id = ?",
            String.class,
            courseId
        );
        return "OPEN".equals(status);
    }
}

@Service
class CourseAdministrationService {
    private final JdbcTemplate jdbc;

    CourseAdministrationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    @CacheEvict(cacheNames = "course-open", key = "#courseId")
    public void closeCourse(UUID courseId) {
        jdbc.update(
            "UPDATE courses SET status = 'CLOSED' WHERE id = ?",
            courseId
        );
    }
}
```

This assumes `@EnableCaching` is active and methods are invoked via Spring-managed proxies. Standard proxy-based Spring AOP does not apply `@Cacheable` to self-invocations. Systems requiring eviction **strictly after transaction commit** must configure commit-aware invalidation (e.g., `AFTER_COMMIT` events or transaction-aware caches) rather than assuming cache and transaction advice order guarantees it automatically.

### 8.2. Two Distinct Test Goals

**Test A — fixture isolation:** every test starts with a clean cache; call `CacheManager.getCache("course-open").clear()` in `@BeforeEach`. This is environment setup.

**Test B — business invalidation:** call `availability.isOpen(...)` to warm the cache; call `administration.closeCourse(...)` through the Spring bean; **do not clear the cache** between the two calls; assert that the next read reflects `CLOSED`. This verifies production cache invalidation logic.

Separating these two tests prevents accidentally masking production bugs with test helpers.

## 9. Illustrative Integration Test: JUnit + Spring TestContext + PostgreSQL Testcontainers

The example below verifies a shared singleton cache without cross-test fixture leakage, while keeping a dedicated test for eviction.

Assumptions:

- Spring Boot, `JdbcTemplate`, Spring caching with `@EnableCaching`, and the two services from section 8.
- PostgreSQL migrations create `courses(id UUID PRIMARY KEY, code TEXT UNIQUE, status TEXT)`.
- Spring Boot Test, PostgreSQL JDBC driver, Testcontainers JUnit Jupiter/PostgreSQL.
- Profile `test` connects to Testcontainers and disables out-of-scope background jobs that might alter data.

This is illustrative code based on an assumed contract; supply matching imports and dependencies in real projects.

```java
import java.util.Objects;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Tag("integration")
@Tag("database")
@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
class CourseCacheIsolationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired CacheManager cacheManager;
    @Autowired CourseAvailabilityService availability;
    @Autowired CourseAdministrationService administration;

    private UUID courseId;

    @BeforeEach
    void prepareIndependentFixture() {
        // Isolation setup: independent of prior tests or cached values.
        Cache cache = Objects.requireNonNull(
            cacheManager.getCache("course-open"),
            "Expected application cache: course-open"
        );
        cache.clear();

        courseId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
            courseId,
            "COURSE-" + courseId,
            "OPEN"
        );
    }

    @Test
    void cacheReadsOpenCourseFromRealDatabase() {
        assertThat(availability.isOpen(courseId)).isTrue();
        assertThat(availability.isOpen(courseId)).isTrue();
        // Two calls verify output; proving an actual cache hit
        // requires measuring query counts/metrics separately rather than inferring from these two assertions.
    }

    @Test
    void closingCourseEvictsCachedValueThroughBusinessOperation() {
        // Warm cache using the real service bean.
        assertThat(availability.isOpen(courseId)).isTrue();

        // Act: production must handle invalidation; NO cache.clear() here.
        administration.closeCourse(courseId);

        String storedStatus = jdbc.queryForObject(
            "SELECT status FROM courses WHERE id = ?",
            String.class,
            courseId
        );
        assertThat(storedStatus).isEqualTo("CLOSED");
        assertThat(availability.isOpen(courseId)).isFalse();
    }
}
```

### What This Test Actually Proves

1. `ApplicationContext` builds the services, cache manager, repository/JDBC adapters, and transaction infrastructure per Spring configuration.
2. `PostgreSQLContainer` provides a real database. `@DynamicPropertySource` injects the dynamic URL into the datasource rather than hardcoding `localhost:5432`.
3. `@BeforeEach` protects initial state: the cache is cleared before each scenario, and the course fixture uses a unique UUID.
4. In `closingCourse...`, the state transition passes through Spring beans and production invalidation; the test does not manually clear the cache afterward.
5. The JDBC query confirms the database persisted `CLOSED`; the subsequent service call confirms the observed cached value updated.

**Limitations:** this test does not cover HTTP endpoints, Kafka, or Redis if the real cache provider is Redis. Nor does it prove post-commit ordering across failure cases; that requires dedicated transaction-failure tests. `@SpringBootTest` simply runs the bean graph; exact coverage depends on the calls and assertions made.

### Risks Under Parallel Test Execution

`cache.clear()` mutates a **shared cache**, which is unsafe if another test accesses that same cache concurrently. Even with unique UUIDs, clearing the entire cache can distort cache-hit measurements in concurrent tests.

For parallel suites, prefer isolated caches/keys/test contexts or coordinate via resource isolation. When forced to share a cache, serialize tests touching that resource; note that **JUnit `@ResourceLock` coordinates only within a single Jupiter execution JVM**, offering no protection across separate JVMs or CI runners.

## 10. Why Does DB Rollback Not Solve Singleton State?

Two independent mechanisms manage completely different kinds of state:

```text
Spring JDBC transaction:
  INSERT learner
  INSERT enrollment
  INSERT outbox event
  COMMIT or ROLLBACK

Singleton / cache / external state:
  tracker.put(learnerId, ...)
  cache.put(courseId, open)
  producer.send(Kafka record)
  httpClient.post(...)
  DO NOT roll back with the JDBC transaction
```

In `@DataJpaTest`, a test-managed transaction rolls back after each method, isolating persistence data **within that scope**. Yet it neither clears a singleton's `ConcurrentHashMap` nor retracts messages that already left the process.

With same-thread `MockMvc`, `@Transactional` on a test can wrap the entire request handling; DB assertions may read **uncommitted** data. When proving application services commit enrollments/outbox rows, decouple test transactions from business flows and observe post-request. With real HTTP running on another thread, test transactions do not roll back server-thread commits anyway.

### A Common Mistake

```java
@SpringBootTest
@Transactional  // Rolls back DB at test end, yet singleton keeps its map.
class EnrollmentIT {
    @Autowired EnrollmentAttemptTracker tracker;
    // ...
}
```

Never assume "everything reset" just because `@Transactional` is present. Inventory all state that survives outside transactions, especially caches, brokers, and background threads.

## 11. When to Reset State in Setup or Teardown?

Place resets on **the actual owner of the state** instead of sweeping the entire system:

| State | Proper reset / isolation | Notes |
| --- | --- | --- |
| JDBC test fixtures | Unique IDs; delete test-owned rows or use dedicated DBs/schemas | Never depend on another class's data |
| Spring Cache | Clear specific cache or evict key; never between Act and Assert during invalidation tests | Account for local vs. distributed providers |
| HTTP stub mappings and requests | Reset stub or use dedicated instances/mappings | Prevent leftover responses from prior tests |
| Mockito test beans | Framework/test lifecycle resets mocks and per-test stubbing | Resetting mocks does not reset other production singletons |
| Stateful in-memory test doubles | Expose intentional reset in test fixture or recreate context/bean | Avoid polluting production beans with test-only APIs |
| Scheduled/async workers | Await completion; disable intentionally when out of scope | Never clean up DB while workers are still writing |
| Kafka | Dedicated topics, groups, `eventId`s; manage consumer offsets per scope | Closing the context does not delete topics or records |
| Static/global variables | Avoid; if unavoidable, clean up per JVM ownership | `@DirtiesContext` generally leaves static state intact |

### Reset in `@BeforeEach` or `@AfterEach`?

- **`@BeforeEach`** establishes clean preconditions right before Act so tests never depend on prior test outcomes. Suited for clearing small caches/test doubles whose **prior history is not under test**.
- **`@AfterEach`** releases test-created resources, such as closing consumer probes or clearing stub journals; must run even if assertions fail.
- **Both** may be needed for shared resources, while avoiding global resets that break concurrent tests.

Any reset must be framed strictly as **fixture isolation**, not application behavior. If a test verifies "transitioning course OPEN → CLOSED evicts cache," calling reset right before asserting destroys the test's bug-finding power.

## 12. `@DirtiesContext`: Powerful Tool, Not the Default Answer

`@DirtiesContext` informs Spring TestContext that the context is "dirty" and should not be reused under the configured mode. The framework closes/evicts it from cache and reloads when needed.

```java
@SpringBootTest
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class ApplicationContextMutationIT {
    // Use only when tests genuinely leave context/bean state
    // unsafe to reuse after the class.
}
```

### Use When

- A test intentionally alters global bean/context state with **no safe reset API**.
- A scenario verifies initialization/shutdown or configuration where the current context cannot legitimately be reused.
- Test setup swaps components or breaks shared context invariants irreversibly.

### Do Not Use Merely Because

- An enrollment row remains in PostgreSQL and can be cleaned up by ID.
- A cache already has an explicit `evict`/`clear` API, yet fixtures weren't isolated.
- Trying to "quick-fix" flakiness without locating the state source.
- A static variable or Kafka topic outside the context persists after context close.

| What `@DirtiesContext` can do | What it does **not** guarantee |
| --- | --- |
| Evicts and closes the Spring context from cache per mode | Deleting databases, Kafka topics, or HTTP stubs in other processes |
| Rebuilds Spring singletons when a new context loads | Resetting `static` fields in the same classloader |
| Re-runs bean lifecycle/startup hooks | Removing old producer events already in the broker |
| Prevents reusing a bean dirtied by another test | Fixing production bugs caused by shared mutable state |

Restarting contexts can re-run migrations, reconnect brokers, and spawn background jobs, slowing CI and introducing new failures. Scope `@DirtiesContext` as narrowly as possible and measure its cost before applying broadly.

## 13. Spring Bean Overrides and Mockito Are Not a Universal Singleton Reset

In controller tests, replacing a service with a Mockito bean can be clean isolation:

```java
@WebMvcTest(EnrollmentController.class)
class EnrollmentWebTest {
    @Autowired MockMvc mvc;

    @MockitoBean EnrollmentUseCase useCase;

    @Test
    void invalidInputDoesNotReachUseCase() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"learnerId\":\"bad-uuid\"}"))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase);
    }
}
```

This example uses `@MockitoBean` from Spring Framework 6.2+ (typically Spring Boot 3.4+); older releases use `@MockBean`. Import matching Spring MVC/Mockito/JUnit types, UUID DTOs, and configure security so requests reach MVC. If security rejects with `401/403`, validation has not been proven.

Spring test tooling resets **Mockito mocks/spies** according to configured lifecycles, yet that **does not reset other production beans** like `CacheManager` or a singleton tracker. A mock can revert to unstubbed state while production caches still hold data from an earlier test.

Meanwhile, bean override combinations form part of Spring TestContext's cache key. Two classes with different mock sets get different contexts. While that may isolate some state **by accident**, it is not a reliable strategy; once refactoring aligns cache keys, hidden state bugs resurface.

## 14. Kafka, Consumers, and HTTP Stubs: State Does Not Stop at the Heap

Many singleton bugs surface when integration tests involve asynchronous messaging:

1. Test A publishes `EnrollmentCreated(eventId=E1)`.
2. A singleton listener receives it and records `E1` in `seenEventIds` (an in-memory set).
3. Test A ends, yet the listener and `seenEventIds` survive in the reused context.
4. Test B accidentally sends the same `E1`; the consumer drops it as a duplicate.

If B tests idempotency, that might be expected; if B expects fresh processing, the test is contaminated. In multi-instance production or across restarts, an in-memory set also fails to guarantee cross-process idempotency.

### Better Design

- Use fresh `eventId` and `correlationId` values per scenario, except in tests **intentionally replaying the same event**.
- Persist idempotency durably in a database or suitable store when it must survive restarts; test unique constraints/atomicity.
- Keep real Kafka listeners/serializers/brokers when verifying messaging; never just call `consumer.handle(event)` directly.
- Wait for completion signals (DB effects, acks/offsets, DLQ, or state) with bounded timeouts before cleanup.
- Use isolated consumer groups/topics or namespaces so parallel tests do not consume each other's records.

### HTTP Stubs Have State Too

WireMock/MockWebServer retain mappings, scenario states, request journals, and response sequences. If Test A configures the first call to return `503` and the next `200`, Test B sharing that stub without a reset may immediately receive the second response.

Tests must isolate mappings, reset server state at method boundaries if sharing an instance, and match requests by correlation headers or paths. Never mock the HTTP client under verification; keep the real adapter and stub at **the far end of the wire**.

## 15. Concurrency: Shared Singletons Can Contaminate Within a Single Test

Contamination does not happen only **between tests**; it also strikes concurrent requests **within a single test**. A mutable singleton field suffers race conditions across threads:

```java
@Service
class UnsafeEnrollmentCounter {
    private int attempts;

    int recordAttempt() {
        return ++attempts; // Non-atomic.
    }
}
```

For business counters genuinely needing sharing, `AtomicInteger` makes increments atomic within **one process**, yet gives no consistency across multiple instances or restarts. When counters represent business quotas, define storage, transactions, TTLs, and invariants rather than merely adding `synchronized`.

### JUnit Parallel Execution

JUnit Jupiter supports parallel execution when enabled. A safe starting point for tests sharing contexts/caches/containers without full isolation is disabling parallelism for that group:

```properties
junit.jupiter.execution.parallel.enabled=false
```

When parallelism is required, use resource locks to coordinate Jupiter tests sharing a resource within a JVM:

```java
@ResourceLock(
    value = "course-open-cache",
    mode = ResourceAccessMode.READ_WRITE
)
class CourseCacheIsolationIT {
    // Tests accessing a shared cache within this JVM.
}
```

Important limitation: resource locks coordinate compatible tests within JUnit's JVM scheduler—they are **not** distributed locks across Gradle/Maven forks or CI runners. For databases, Redis, and Kafka shared across jobs, use separate namespaces/schemas/topics or proper isolation mechanisms.

Disabling parallel runs only **lowers the probability of surfacing races** without fixing shared mutable state in production code.

## 16. Testing to Expose Order Dependencies Rather Than Masking Them

A truly independent test passes under all three conditions:

1. Running alone in a clean environment.
2. Running after other tests sharing the same context.
3. Running repeatedly and, where scope permits, in shuffled order with independent tests.

Diagnostic workflow:

```mermaid
flowchart TD
    A["Test fails in suite,<br/>passes alone"] --> B{"Where does the state live?"}
    B -->|Fields / Spring cache| C["Check singleton beans + context cache"]
    B -->|Statics / system props| D["Check mutable global state"]
    B -->|PostgreSQL| E["Check fixtures, transactions, cleanup"]
    B -->|Kafka / HTTP stubs| F["Check eventIds, topics/groups, stub mappings"]
    C --> G["Isolate fixtures or reset the right resource"]
    D --> G
    E --> G
    F --> G
    G --> H["Run alone → run suite → repeat"]
    H --> I{"Stable?"}
    I -->|No| B
    I -->|Yes| J["Keep regression test and document scope"]
```

### What Evidence Should Be Collected?

| Observation | Helps distinguish |
| --- | --- |
| `System.identityHashCode(bean)` with context ID in test logs | Whether the same singleton was reused (diagnostic logging only) |
| Cache keys and entry counts before `@BeforeEach` | Whether entries survived from an earlier test |
| Fixture UUIDs/correlation IDs | Whether the test is reading its own records |
| Datasource metadata and container endpoints | Whether pointing to the wrong PostgreSQL or a stopped container |
| Post-commit DB row counts by ID | Whether changes actually persisted or rolled back |
| Kafka topic/key/`eventId` and consumer group | Whether wrong records or replays were consumed |
| WireMock scenario/request logs | Whether stubs inherited state from a prior test |
| Thread/task completion | Whether background jobs are still running after test return |

You do not need secrets or personal payloads for diagnosis. Test UUIDs, cache names, and row counts usually suffice; always avoid logging passwords, tokens, and secrets.

### Distinguishing Context Reuse from Config Drift

If two classes share beans while Test A runs PostgreSQL container A and Test B runs container B, the Spring TestContext cache causes trouble if the cached context retains A's datasource after A stops. Then failures look like `connection refused`, not stale caches.

The fix is not just "clearing a map": align **container lifecycles with context caching**. Use containers living long enough for context-sharing classes, or build separate contexts when dynamic connection sources genuinely differ. `@DirtiesContext` helps prevent reusing contexts pointing to shifted dependencies, while DB data still requires independent management.

## 17. Strategy Matrix by Integration Boundary

| Test goal | Error-prone singletons | Isolation strategy | Evidence to assert |
| --- | --- | --- | --- |
| API validation with `@WebMvcTest` | Mock use case, MVC config, security context | Reset mocks per lifecycle; independent requests/principals | HTTP status/JSON and zero use-case calls on invalid input |
| Service → PostgreSQL | Service caches, rule trackers | Stateless services, unique UUIDs; evict cache when in scope | Post-transaction state and constraints |
| API → service → outbox | Service singletons, publishers/schedulers | Disable out-of-scope background jobs deliberately; unique fixtures | HTTP result, committed enrollment and outbox row |
| Cache invalidation | Spring Cache, cache providers | Clear in Given, **never** clear after Act | DB changed and service reads new data |
| Kafka consumer | Listeners, dedup sets, group offsets | Unique `eventId`s/groups, durable idempotency | Record handled accurately, no duplicate side effects |
| HTTP client → stub | WireMock scenarios, request journals | Reset stubs/dedicated mappings, correlation IDs | Requests and error/retry handling match contract |
| Parallel execution | Shared caches, static state, shared DB/topics | Resource locks within JVM; dedicated isolation across runners | Consistent results across repeated runs |

**Never stop at checking "the test passed."** Confirm that the target boundary actually executed and that assertions inspect observations unaffected by prior fixtures.

## 18. Practice Exercise: Finding and Fixing State Leaks

A team has three integration tests, all running with `@SpringBootTest` and profile `test`:

```text
Test A:
  - Uses fixed courseId = C1.
  - Seeds C1 = OPEN.
  - Calls availability.isOpen(C1), gets true.
  - Rolls back DB.

Test B:
  - Reuses courseId = C1.
  - Seeds C1 = CLOSED.
  - Calls availability.isOpen(C1), still gets true.

Test C:
  - Sends Kafka eventId = E1.
  - Singleton consumer stores E1 in in-memory seenEventIds.
  - Another test resends E1 and gets treated as duplicate.
```

### Requirements

For A/B/C, determine:

1. Which state persisted after the test?
2. Why did DB rollback or a new JUnit test instance fail to clear it?
3. Which fixes are production solutions vs. merely fixture isolation?
4. Which tests must be added so resets do not mask bugs?

### Answer Hints

| Case | Contamination source | Preferred fixes | Test to keep |
| --- | --- | --- | --- |
| A → B | `course-open` cache in context | Unique UUIDs; production invalidation on course status changes; setup clear if needed | Dedicated test warming cache, mutating via business service, asserting new data **without** clearing after Act |
| C | `seenEventIds` in consumer singleton | Unique event IDs; durable idempotency storage if needed across restarts | Test intentionally publishing **same `eventId`** twice and asserting a single effect |

Merely slapping `@DirtiesContext` onto A and B might temporarily make the suite pass, yet **missing cache invalidation in production remains unfixed**. Replacing all event IDs with random UUIDs stops cross-test leaks, yet **leaves replay idempotency untested**. A complete strategy covers both cross-test isolation and stateful business behavior.

### Self-Assessment Questions

1. Within what scope is a Spring singleton shared? Is it one object per entire JVM by default?
2. Why does `@TestInstance(PER_METHOD)` not give each test a fresh Spring singleton?
3. Does `@Transactional` DB rollback clear fields inside singletons or published Kafka messages?
4. When should `@BeforeEach` clear a cache, and when must it not?
5. Does `@DirtiesContext` clean static fields, Redis caches, and PostgreSQL containers?
6. Why do unique UUIDs isolate tests without replacing real cache invalidation?
7. What goes wrong when the same `ApplicationContext` is cached yet a class-scoped container has stopped?
8. Does resetting `@MockitoBean` automatically reset all other Spring singletons?
9. Can `@ResourceLock` protect two CI runners sharing a Kafka topic?
10. How should a consumer test distinguish a fresh event from an intentional replay?

## 19. Pre-CI Review Checklist

- [ ] Business singletons hold no mutable fields representing current requests, users, or courses.
- [ ] Long-lived state has explicit storage, lifecycles, and invariants instead of process memory if it must survive restarts.
- [ ] Fixtures use unique UUIDs/correlation IDs without reading arbitrary leftover rows from prior tests.
- [ ] State has been inventoried across context beans, statics, caches, DBs, Kafka, HTTP stubs, and async workers.
- [ ] Setup cache clearing is used strictly for isolation, never masking tests verifying invalidation.
- [ ] Test-level `@Transactional` is not used to draw false conclusions about service commits.
- [ ] Tests sharing cached Spring contexts share consistent container lifecycles.
- [ ] `@DirtiesContext` is used only when the context genuinely cannot be reused safely.
- [ ] Test doubles/mocks have explicit reset lifecycles and are not mistaken for resetting production beans.
- [ ] Kafka `eventId`s, consumer groups, and HTTP stub scenarios are isolated or reset per scope.
- [ ] Background tasks/listeners finish before cleanup and before asserting "no side effects."
- [ ] Parallel execution is enabled only when shared state, caches, and containers have matching isolation strategies.
- [ ] Tests produce consistent outcomes when run standalone, in the full suite, and repeatedly.
- [ ] CI records executed test counts, failure causes, and correlation-ID logs without exposing secrets.

## 20. Summary

**Spring TestContext caching speeds up integration suites by reusing `ApplicationContext` instances, which also means singleton beans can carry mutable state from one test to the next.** JUnit creating fresh test instances does not reset Spring singletons; database rollbacks do not reset caches, static state, messages, or HTTP stubs. A sustainable strategy relies on stateless services, key-isolated fixtures, explicit lifecycles and invalidation for genuinely shared state, and reserving `@DirtiesContext` for contexts truly unsafe to reuse. Combine JUnit, Spring TestContext, PostgreSQL/Kafka Testcontainers, transactions, and independent oracles to verify real API–service–database–messaging behavior while keeping CI suites fast, deterministic, and order-independent.
