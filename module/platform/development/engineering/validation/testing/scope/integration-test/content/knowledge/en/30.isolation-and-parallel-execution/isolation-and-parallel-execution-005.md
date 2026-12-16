# Static State, Singletons, and the Risk of Test Contamination

An integration test sends `POST /api/v1/orders` and expects the service to persist one order, emit exactly one `OrderCreated` event, and return `201 Created`. When run alone, the test always passes. When run after another test, it occasionally returns `409 Conflict`; when CI runs four parallel workers, missing-event errors surface. PostgreSQL is properly seeded in each test, yet a `static Map` cache or a Spring `@Service` singleton still retains data from the previous run. The author raises timeouts or adds `Thread.sleep`, but the failure persists: **this is cross-test state contamination (test contamination), not simple slowness.**

**Static State, Singletons, and the Risk of Test Contamination** belongs to the **Isolation and Parallel Execution** chapter in the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module's goal is learning how to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies—practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to maintain stable CI suites. This lesson focuses on **states whose lifetime outlasts a single test invocation**, making today's test depend on another test's data or execution schedule.

A truly isolated test does not mean every method must spin up a new JVM or container. Isolation means **reading and writing only resources explicitly scoped to that test**, or knowing how to restore shared state to a consistent baseline before the next test observes it. Static state and singletons are sometimes completely valid in production; what needs checking is whether **they are designed safely for concurrent requests and multiple test scenarios**.

**After this lesson, learners can:**

- Distinguish `static` fields, `static final`, singleton objects, Spring singleton beans, `PER_CLASS` test instances, and out-of-JVM storage.
- Explain why state in static maps, global clocks, singleton caches, mock invocation histories, or mutable beans persists across tests.
- Identify tests that pass alone yet fail across the full suite, in reversed order, or in parallel.
- Evaluate three independent dimensions: **test isolation**, **thread safety**, and **production singleton correctness**.
- Provision fixtures scoped by test invocation, tenant, and scenario/run ID, verifying cleanup even after exceptions/timeouts.
- Use JUnit 5, Spring TestContext, and PostgreSQL Testcontainers to reproduce and test state contamination.
- Use `@DirtiesContext`, `@ResourceLock`, reset hooks, context boundaries, and external resource ownership for their intended purposes—not to mask bad design.
- Prevent leaks from `ThreadLocal`, MDC, Spring Security context, static mocking, schedulers, listeners, Kafka groups, Redis keys, and Testcontainers lifecycles.
- Write assertions that catch cross-test/cross-tenant contamination and keep suites stable under CI parallel execution.

## 1. Identifying Test Contamination from Symptoms

A test can depend on another test's state without directly referencing that method:

```text
Test A:
  creates orderId = "order-001"
  touches singleton cache
  test passes

Test B:
  also uses orderId = "order-001"
  database is cleaned up
  yet singleton cache still records "processed"
  service skips request B
  test fails when run after A

Running B alone:
  singleton cache is still empty
  B passes
```

To diagnose, compare three modes:

| Execution mode | Example outcome | Clue |
|---|---|---|
| Run `TestB` alone | PASS | State starts clean |
| Run `TestA` then `TestB` | FAIL | Order dependency; state outlives a method |
| Run `TestB` then `TestA` | PASS | Ordering matters |
| Run A/B in parallel | Unstable | Race and/or shared state |
| Run in separate JVM forks | PASS | State likely lives in JVM/classloader |
| Separate JVM forks, shared Redis | Still FAIL | State lives outside the JVM |
| Run on CI with 4 shards | Random FAIL | Shared database, cache, broker, artifact, or time |

These are **symptoms**, not final conclusions. Suite-only failures can also stem from shared database rows, open transactions, asynchronous callbacks, leaked system properties, context cache issues, resource limits, or event ordering. Always trace **the path of the state** before blaming `static`.

### 1.1. Three Questions to Separate

1. **Does state persist across multiple test methods?** This is lifecycle/isolation.
2. **Is concurrent access by multiple threads safe?** This is thread-safety/concurrency.
3. **Does shared state have the right business scope?** This is ownership and multi-tenant correctness.

A `ConcurrentHashMap` solves certain data-structure races, **not** tenant A and tenant B colliding on a cache key. Conversely, a map recreated per test isolates tests, yet concurrent workers inside one test still require thread safety.

## 2. Static State Lives per Classloader, Not per Test Method

In Java, a `static` field belongs to a class loaded by a classloader. When a `JUnit test method` finishes, the JVM **does not automatically clear** static fields. When the test class runs again in the same test JVM/classloader, the old value typically remains.

```java
final class ProcessedRequests {
    static final Set<String> IDS =
        ConcurrentHashMap.newKeySet();

    static boolean markFirst(String requestId) {
        return IDS.add(requestId);
    }
}
```

`static final` only prevents **reassigning the `IDS` reference**; it does not make the `Set` immutable. `IDS.add(...)` mutates state shared across all callers to that class within the same classloader.

### 2.1. Approximate Lifecycle

```mermaid
flowchart TD
    F["Gradle/JUnit test JVM"] --> CL["Classloader"]
    CL --> S["Static fields"]
    CL --> C["Spring ApplicationContext cache"]
    C --> B["Singleton beans"]
    F --> T1["Test A invocation"]
    F --> T2["Test B invocation"]
    T1 --> S
    T2 --> S
    T1 --> B
    T2 --> B
    S --> L["State may survive test method"]
    B --> L
```

Real Java classloading, forks, and test engines are more nuanced than this diagram: the same class name loaded by **two classloaders** can hold two distinct static states; separate JVM forks/processes have separate memory. Test frameworks can also vary context caching/reuse by configuration. Never make absolute claims like "every static field is shared across all CI workers"—scope depends on process/classloader boundaries.

### 2.2. Static Variants to Watch Out For

| Declaration | Can cause state contamination? | Why |
|---|---|---|
| `static int counter` | Yes | Counter survives across invocations |
| `static final Map<K,V>` | Yes | Reference is final, contents are mutable |
| Mutable `static final List<?>` | Yes | Elements can be added/removed |
| `static final String CONST` | Usually no | Immutable constant |
| `static Clock CLOCK` | Yes | Tests may swap the global clock |
| `static Locale currentLocale` | Yes | Alters behavior in other tests |
| `static Mockito MockedStatic<?>` | Yes if lifecycle is wrong | Mocking scope/cleanup |
| `static ThreadLocal<T>` | Yes | Values stick to long-lived threads |
| `static final AtomicInteger` | Yes | Atomic, yet not reset per test |
| `static` cache with TTL | Yes | TTL/time is not test cleanup |
| `static` scheduled executor | Yes | Tasks run post-test and retain resources |

Not all static state is bad. Immutable lookup tables, immutable regex patterns, constants, and stateless utility methods are usually fine. The danger lies in **mutable, externally visible state lacking clear scope and lifecycle**, not the keyword itself.

## 3. How Does a Spring Singleton Differ from a Java Static Singleton?

In Spring, a `@Component`, `@Service`, or `@Repository` bean defaults to **singleton scope per ApplicationContext**: one bean instance per bean definition in that context. It is not necessarily a single instance across the entire JVM or cluster.

```java
@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public Order create(CreateOrderCommand command) {
        return repository.save(mapToOrder(command));
    }
}
```

This singleton is generally **much safer** if it holds only dependencies and no mutable per-request data. By contrast:

```java
@Service
public class UnsafeOrderService {
    private UUID currentTenantId;

    public Order create(
            UUID tenantId, CreateOrderCommand command) {

        currentTenantId = tenantId;
        return persistForTenant(currentTenantId, command);
    }
}
```

Two HTTP requests can interleave between setting and reading `currentTenantId`, causing cross-tenant writes. This is both a production concurrency bug and a source of data contamination across integration tests sharing the same Spring context.

### 3.1. Comparing Scopes

| State | Typical scope | Auto-resets after `@Test`? |
|---|---|---|
| Local variable in a method | One invocation | Yes, when method returns |
| Test instance field with JUnit `PER_METHOD` | One test instance | Fresh test instance by default |
| Test instance field with `PER_CLASS` | One test class | No, persists across methods |
| `static` field | Classloader/JVM | No |
| Spring singleton bean | One `ApplicationContext` | No, if context is cached/reused |
| Spring prototype bean | One bean lookup | Not safe if retained by a singleton |
| Spring request-scoped bean | Request scope when properly used | Ends with request per framework |
| `ThreadLocal` | One thread | No, if thread stays alive/reused |
| PostgreSQL rows | Database/schema | No |
| Redis cache | Redis server/namespace | No |
| Kafka topic/consumer group | Broker/group offsets | No |
| Object storage key | Bucket/prefix | No |

`@DirtiesContext` closes the context so its beans are recreated next time. It **does not** clear static fields on classes, PostgreSQL rows, Redis keys, Kafka messages, or global system properties.

## 4. Business Scenario: Static Idempotency Cache Breaks Test B

A broken idempotency implementation:

```java
final class InMemoryIdempotency {
    static final Set<String> SEEN =
        ConcurrentHashMap.newKeySet();

    boolean firstTime(String operationKey) {
        return SEEN.add(operationKey);
    }
}
```

Test A calls `firstTime("charge-17")` → `true`. Test B gets a fresh database seed yet also calls `firstTime("charge-17")` → `false`; the service assumes B is a duplicate and skips processing. Worse, if two tenants use the same operation key, production could wrongly skip a valid transaction for another tenant.

### 4.1. Why Is `ConcurrentHashMap` Still Wrong Here?

`ConcurrentHashMap.newKeySet()` makes `add` atomic on the shared set, yet **the key lacks tenant/business scope** and **the lifetime is unsuitable for durable idempotency**. On JVM restart, the map is lost; under high transaction volume, it lacks bounded retention. For payments/messaging, you typically need a **durable idempotency ledger** with a unique constraint and outcome state in the database, or an explicitly designed alternative.

```sql
CREATE TABLE processed_operations (
    tenant_id UUID NOT NULL,
    operation_key TEXT NOT NULL,
    outcome VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation_key)
);
```

Example schema. Transactions, retention, payload conflict checks, and operation outcome policies still must be defined. A DB unique key alone does not guarantee exactly-once side effects against an external HTTP provider.

### 4.2. What Should Tests Assert?

- Retrying the same `tenantId+operationKey` → single logical effect.
- Two distinct tenants with the same `operationKey` → independent per domain contract.
- JVM/Spring context restart → durable idempotency still holds.
- Clearing a static map between tests must not mask a missing DB ledger.
- Tests A and B running in reverse order, in parallel, on separate DB fixtures → zero contamination.
- If the business contract enforces payload digests, same key + different payload must fail explicitly rather than reusing the wrong response.

**Never "fix" contamination by calling `SEEN.clear()` on all production requests.** That could drop in-flight idempotency for other requests; tests may only reset test-owned state at test boundaries or fix the architecture.

## 5. Mutable Singleton Cache: Different Name, Same Problem

```java
@Service
public class ProductPriceCache {

    private final Map<String, BigDecimal> prices =
        new ConcurrentHashMap<>();

    public BigDecimal getPrice(String sku) {
        return prices.computeIfAbsent(
            sku, this::loadPriceFromDatabase
        );
    }
}
```

If price actually depends on `tenantId`, `currency`, `priceListRevision`, and `effectiveDate`, keying solely by `sku` is insufficient. When TestA seeds a VND price and TestB seeds a USD price, the cache carries the stale price into TestB despite DB updates.

### 5.1. Cache Keys and Lifecycle Are a Contract

| Defect | Example | Fix |
|---|---|---|
| Key missing tenant | `sku=ABC` collides across tenants | Key includes tenant + SKU |
| Key missing version | Price updates while cache serves stale | Versioned key/invalidation |
| Singleton cache outlives tests | DB cleaned, cache not reset | Per-test context/explicit test-owned invalidation |
| Non-thread-safe cache | `HashMap` concurrent mutation | Thread-safe implementation |
| Cache without TTL | Unbounded memory growth | Capacity/expiry policy |
| Wall-clock TTL | Tests depend on real elapsed time | Injectable ticker/`Clock` when appropriate |
| Storing mutable DTOs | Caller mutates cached object | Immutable snapshot/defensive copy |
| Async invalidation | Test reads before event arrives | Await observable completion/invalidation marker |

If the cache is a production component, an integration test must verify **business cache invalidation**; merely clearing the cache in `@BeforeEach` isolates tests but can mask invalidation bugs. Dedicate a test to cache behavior itself, while other business tests use key/tenant isolation.

## 6. Shared Mutable State in Spring Singletons and Request Concurrency

A singleton does not need `static` to be broken:

```java
@Service
final class UnsafeReportService {
    private final ArrayList<String> currentRows =
        new ArrayList<>();

    String export(UUID tenantId) {
        currentRows.clear();
        currentRows.addAll(loadRowsForTenant(tenantId));
        return String.join(",", currentRows);
    }
}
```

Request A is building a report for tenant A; request B calls `clear()` and adds tenant B's rows. A's output can contain B's data or miss rows. Putting `synchronized` on the whole service may mask the race while hurting concurrency and leaving the wrong scope intact; the proper fix is a request-local variable:

```java
@Service
final class SaferReportService {

    String export(UUID tenantId) {
        List<String> rows =
            List.copyOf(loadRowsForTenant(tenantId));

        return String.join(",", rows);
    }
}
```

### 6.1. Stateless Singletons Are a Strong Default

Beans can be safely shared when they hold immutable configuration and thread-safe collaborators; request-specific data such as tenant ID, result buffers, locale, current user, retry count, or last error should travel via arguments, local variables, properly scoped request contexts, or durable domain state. Never stash them in mutable singleton fields just for "convenient access across methods."

### 6.2. An Atomic Field Can Still Contaminate Tests

`AtomicInteger totalProcessed` in a singleton counts accurately under concurrent increments, yet if TestB asserts `totalProcessed == 1` after TestA incremented it 8 times, it still fails. Atomicity is not reset/ownership. If it is an intentionally cumulative monitoring metric, tests should assert scenario-scoped deltas rather than global absolute values, or use a test-owned registry.

## 7. Do Not Rely on JUnit Test Order to Build Fixtures

An anti-pattern:

```java
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class OrderFlowIT {

    static UUID orderId;

    @Test
    @Order(1)
    void createsOrder() {
        orderId = createOrder();
    }

    @Test
    @Order(2)
    void cancelsOrder() {
        cancelOrder(orderId);
    }
}
```

Running `cancelsOrder` alone fails with `orderId = null`; parallel test execution or single-method retries trigger erratic behavior. This is a **stateful scenario split across tests**, destroying test independence.

### 7.1. Distinguish One Workflow Test from Two Independent Tests

If you truly need to test create → cancel, combine them into **one test scenario** with complete setup/action/assertions/cleanup:

```java
@Test
void createThenCancelKeepsAuditInvariant() {
    UUID orderId = createOwnedOrder();

    cancelOrder(orderId);

    assertThat(readCommittedStatus(orderId))
        .isEqualTo("CANCELLED");
    assertThat(readOutboxTypes(orderId))
        .contains("OrderCreated", "OrderCancelled");
}
```

Another test can verify cancelling an already-created order, provided it creates its own `ACTIVE` fixture rather than leaning on a prior test. `@TestMethodOrder` has valid niche uses for stateful acceptance sequences, yet must not be the default way to pass fixtures between integration tests.

## 8. JUnit 5 Test Instance Lifecycle: `PER_METHOD` vs. `PER_CLASS`

JUnit Jupiter creates a **new test class instance per test method** by default (`PER_METHOD`), though `static` fields remain shared and the Spring `ApplicationContext` may still be cached. If configured with `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, **instance fields** are also reused across methods.

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedFixtureIT {
    final List<String> seen = new ArrayList<>();

    @Test
    void first() {
        seen.add("A");
    }

    @Test
    void second() {
        assertThat(seen).isEmpty(); // No longer guaranteed.
    }
}
```

Test outcomes should not depend on method order. `PER_CLASS` is often used when non-static `@BeforeAll` or expensive fixtures are needed, but it raises responsibility for mutable instance fields—especially if JUnit parallel mode is enabled.

### 8.1. `@BeforeEach` Does Not Reset Everything

A test method's `@BeforeEach` can reset **test instance fields**, yet it does not automatically wipe Spring singletons, static caches, DB rows, Kafka offsets, HTTP stub journals, or async tasks. If cleanup/reset fails in `@AfterEach`, JUnit may still run subsequent tests with corrupted state. Design explicit fixture ownership and report cleanup failures clearly.

### 8.2. `@Nested`, Parameterized Tests, and Extensions

`@Nested` classes can share outer test instances; `@ParameterizedTest` runs multiple invocations sharing the same test class/extension/configuration depending on lifecycle. `@RegisterExtension static` and static counters are latent shared-state traps. Under parallel invocations, an extension collector should key by `ExtensionContext.getUniqueId()` or a logical scenario ID rather than keeping a single global list across tests.

## 9. Spring TestContext Cache: Beans Can Outlive Many Test Classes

Spring TestContext Framework caches `ApplicationContext` instances by configuration metadata (classes, profiles, properties, initializers/customizers, parent, web context, etc.). Two classes with **compatible cache keys** reuse the same context to cut boot time. That saves startup cost, yet singleton beans, `CacheManager`, schedulers, and client pools can carry state from TestA to TestB.

```text
Test A (@SpringBootTest, profile=it)
        |
        +-- ApplicationContext #1
             +-- PriceCache singleton
             +-- OrderService singleton
             +-- DataSource
             +-- background executor

Test B (compatible context cache key)
        |
        +-- ApplicationContext #1 REUSED
             +-- SAME PriceCache and OrderService instances
```

**Never assume** all `@SpringBootTest` classes always share one context or always get separate contexts; cache keys, context hierarchies, dynamic properties, bean overrides, and runtime settings decide that.

### 9.1. What Does `@DirtiesContext` Do?

`@DirtiesContext` marks the context so TestContext closes and evicts it from the cache according to the specified mode, giving later tests a fresh context when needed:

```java
@SpringBootTest
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS
)
class ChangesContextScopedConfigurationIT {
    // Intentionally changes state of context-scoped components.
}
```

Use it when a test deliberately dirties context-level state that cannot be safely restored. However, it **does not** clear Java static fields outside beans, committed PostgreSQL rows, Redis keys, Kafka messages, object storage, or JVM system properties. Nor does it guarantee manually spawned `new Thread` threads stop if beans do not manage their lifecycle.

Context refreshes are expensive and can mask real bugs in production singletons. Prefer **proper keys/ownership/cleanup** or scoped fixtures over sprinkling `@DirtiesContext` across the suite.

### 9.2. Context Cache and Testcontainers Must Share Compatible Lifecycles

A static JUnit `@Container` typically lives for the duration of its class. If the container stops while the Spring context remains cached, TestB reusing the `DataSource` hits the old mapped port → `Connection refused`. Keep containers alive at least as long as cached contexts, or close/avoid reusing contexts once backends stop. Spring Boot `@ServiceConnection` helps wiring in compatible versions, yet does not absolve you from managing lifetimes. Never hard-code mapped ports shared across CI workers.

### 9.3. Context Caches Can Still Retain Memory Leaks

A singleton bean holding `List<UUID> seenOrders`, test listeners, or a `ScheduledExecutorService` can grow steadily across classes. `@DirtiesContext` releases beans if lifecycle destroy methods execute cleanly; static registries or unmanaged executors can still pin references to the classloader/context. Inspect live references and tasks directly.

## 10. Resetting Caches vs. Testing Invalidation

A `CacheManager`, local cache, or Redis cache is both infrastructure to test and a source of state contamination. Distinguish:

1. **Testing cache correctness:** verifying hits, misses, invalidation, TTL, tenant keys, and concurrent updates.
2. **Testing another feature:** needing a clean baseline free from stale cache interference.

```java
@Test
void changingPriceInvalidatesCachedValue() {
    UUID tenant = createOwnedTenant();
    String sku = createOwnedProduct(tenant);

    BigDecimal before = service.priceOf(tenant, sku);
    service.changePrice(
        tenant, sku, new BigDecimal("29.90")
    );
    BigDecimal after = service.priceOf(tenant, sku);

    assertThat(after)
        .isEqualByComparingTo("29.90");
}
```

Never call `cache.clear()` between `changePrice` and `priceOf`, as that masks invalidation bugs. Cleaning up test-owned cache entries **after assertions** and after workers stop is a separate concern.

### 10.1. Test-Only Reset Hooks Must Be Scenario-Scoped

```java
interface TestStateResetter {
    void resetScenario(UUID scenarioId);
}
```

`clearAll()` can delete TestB's cache entries when TestA cleans up, especially under JUnit parallelism. Prefer keying by tenant/scenario/version and resetting only owned keys, or using isolated cache instances/namespaces. If a production cache is global and lacks key scoping, serialize/fork that suite to prevent contamination or fix the design.

### 10.2. Atomic, Thread-Safe Caches Still Risk Wrong Business Scope

`ConcurrentHashMap` prevents certain data races, yet fails to stop tenant A's price from being served to tenant B when keyed only by `sku`. TTLs will not save you during the window the entry remains valid. Tests must verify all key dimensions required by the business contract.

## 11. Global Configuration: Locale, TimeZone, System Properties, and Clock

Tests may call `System.setProperty`, `Locale.setDefault`, `TimeZone.setDefault`, `System.setOut`, or swap a `static Clock`. These mutations can affect the **entire JVM**, persisting after the method finishes.

```java
@Test
void formatsAmountWithVietnameseLocale() {
    Locale previous = Locale.getDefault();

    try {
        Locale.setDefault(
            Locale.forLanguageTag("vi-VN")
        );
        assertThat(formatAmount(1234L))
            .isNotBlank();
    } finally {
        Locale.setDefault(previous);
    }
}
```

`try/finally` restores the pre-test value, yet **does not protect parallel tests**: TestB can observe the temporary default Locale while TestA holds it. Wherever possible, inject `Locale`, `ZoneId`, `Clock`, and configuration through bean/method parameters. For irreplaceable JVM-wide APIs, use `@ResourceLock` or isolate the JVM—never add `Thread.sleep`.

### 11.1. Never Assume Restoring a System Property Undoes All Side Effects

If TestA changes `api.baseUrl`, a singleton HTTP client may have read and cached that endpoint at initialization. Restoring the `System.property` will not reconfigure the already-built client object. Resets must account for component initialization/lifecycles. Likewise, `TimeZone.setDefault` does not alter the timezone of another datasource or server JVM.

### 11.2. Capturing an Initial State Snapshot Correctly

For system properties, distinguish an initially **absent** property from an empty-string property; in `finally`, call `System.clearProperty` when the initial value was `null`, or `System.setProperty` otherwise. Still, if tests mutate the property in parallel, save/restore is insufficient; serialization is required.

## 12. `ThreadLocal`, MDC, and Spring Security Context Leaks via Thread Pools

`ThreadLocal` does not share values directly across threads, yet worker threads are routinely **reused** across tasks. If task A sets a tenant and forgets cleanup, task B running on the same worker can read tenant A:

```java
static final ThreadLocal<UUID> TENANT =
    new ThreadLocal<>();

void runAs(UUID tenantId, Runnable action) {
    UUID previous = TENANT.get();

    try {
        TENANT.set(tenantId);
        action.run();
    } finally {
        if (previous == null) {
            TENANT.remove();
        } else {
            TENANT.set(previous);
        }
    }
}
```

Restoring `previous` supports nested scopes; `remove()` is right when there was no previous value. Real identity/authorization must still be validated at boundaries rather than trusting arbitrary callers to set tenants.

### 12.1. MDC (Mapped Diagnostic Context)

`MDC.put("tenant", ...)` and `MDC.put("traceId", ...)` can leave tags from old requests on pooled threads. With `@Async`, a `TaskDecorator` typically copies MDC across threads; it must snapshot, set, and restore/clear in `finally`. Write a test executing two sequential tasks on **the same worker thread** to prove no MDC leaks, and test parallel threads to confirm correlation IDs do not mix.

### 12.2. Spring `SecurityContextHolder`

`SecurityContextHolder` typically binds context per thread. `@WithMockUser` on a JUnit test thread does not automatically propagate identity to an arbitrary `ExecutorService` task; real HTTP tests also require auth headers on each request. If custom context propagation omits cleanup after a task, request B can inherit principal A. Use explicit authenticated identities or version-appropriate Spring Security helpers, and verify authorization at the service boundary.

### 12.3. Avoid Hand-Rolled Static `ThreadLocal<Connection>`

Spring transaction management already handles connection/session binding per transaction context. A custom static `ThreadLocal` holding JDBC `Connection` objects risks leaks, using closed connections, wrong tenants, or breaking transaction boundaries. If code must use `ThreadLocal` for tracing, store only lightweight metadata and clean up strictly.

## 13. Async Workers and Scheduled Tasks Writing After the Test Ends

A test that merely triggers `@Async`/a scheduler and asserts immediately can finish while the task is still running. After TestA cleans up its DB fixture, worker A commits a late row and breaks TestB:

```text
Test A: seed order-A
Test A: submit async notification
Test A: assert HTTP 202
Test A: cleanup rows/return
Test B: seed order-B
Worker A: delayed INSERT from order-A
Test B: count(outbox) unexpectedly = 2
```

**Never use sleep** to "wait a bit just to be safe." Signal by **business completion**: `CompletableFuture`, an outbox processed ledger, terminal `JobExecution`, callbacks/hooks, or Awaitility with bounded timeouts.

### 13.1. Ownership and Cleanup Order

1. Tag tasks with a test-owned `scenarioId`/job ID.
2. Await terminal success/failure per contract; collect exceptions from futures.
3. Cancel/stop test-owned tasks/consumers/relays if still active.
4. `shutdown`/`awaitTermination` on executors within a bounded deadline.
5. Clean up DB/cache/broker rows by owner once no writers remain.
6. Close clients/containers/test contexts per lifecycle.
7. Never allow background callbacks to write into a closed test collector.

`shutdownNow()` and `Future.cancel(true)` only attempt to interrupt tasks; blocking JDBC/network I/O may ignore interrupts. Add driver/query/socket timeouts and verify quiescence.

### 13.2. `static ScheduledExecutorService` Is Especially Hazardous

If a static scheduler outlives context shutdown, it can retain references to beans from the closed context and keep running tasks. Manage schedulers under Spring lifecycles or test fixture scopes rather than creating static daemon threads with no shutdown hook.

## 14. Mockito Mocks, Spies, Bean Replacements, and Static Mocking

Mocks retain invocation history and stubbing. Sharing a mock across tests corrupts `verifyNoInteractions`/`verify(mock, times(1))` with prior calls:

```java
class SharedMockIT {
    static final NotificationClient CLIENT =
        Mockito.mock(NotificationClient.class);

    @Test
    void first() {
        CLIENT.send("order-a");
        verify(CLIENT).send("order-a");
    }

    @Test
    void second() {
        verifyNoInteractions(CLIENT); // FAILS after first.
    }
}
```

### 14.1. Mock Resets Have Caveats

`Mockito.reset(mock)` clears stubbing and interactions, yet breaks another parallel test calling the same bean. `Mockito.clearInvocations(mock)` keeps stubbing while clearing history—still broken if two tests genuinely share the mock at runtime. Prefer test-owned mocks; when overriding Spring beans in a cached context, check reset policies for your Spring/Boot version.

`@MockBean` exists across many Spring Boot versions; `@MockitoBean` appears in newer Spring Framework releases. Never assume identical reset behavior across major versions. Bean overrides also alter the Spring context cache key; review wiring and lifecycles carefully.

### 14.2. Static Mocks Must Be Closed

```java
@Test
void legacyStaticClockIsScoped() {
    try (MockedStatic<LegacyClock> mocked =
            Mockito.mockStatic(LegacyClock.class)) {

        mocked.when(LegacyClock::now)
            .thenReturn(Instant.EPOCH);

        assertThat(service.currentTime())
            .isEqualTo(Instant.EPOCH);
    }
}
```

Never store a static `MockedStatic` handle for reuse. Instrumentation/static mocks have scope/thread nuances; if async code runs on another thread, do not assume the static mock applies to every worker. Whenever possible, inject `Clock` instead of mocking a static clock.

## 15. Parameterized Tests and `PER_CLASS`: Intra-Class Contamination

`@TestInstance(PER_CLASS)` keeps instance fields alive across test methods, including parameterized invocations:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class InvoiceCasesIT {
    private final List<UUID> invoices =
        new ArrayList<>();

    @ParameterizedTest
    @ValueSource(ints = {1, 2, 3})
    void createsInvoice(int quantity) {
        invoices.add(createInvoice(quantity));
        assertThat(invoices).hasSize(1);
    }
}
```

Assuming the list starts empty on every invocation is wrong, even sequentially. Use a local `UUID invoiceId` and per-invocation fixtures. If a scenario deliberately accumulates state across steps, wrap it into a single method/`DynamicTest` scenario with an explicit lifecycle rather than calling those invocations independent tests.

### 15.1. Immutable Instance Fields Are Generally Safe

`private final PricingPolicy policy`, when stateless/immutable, causes no leaks even under `PER_CLASS`. The problem is mutable state combined with assumptions about identity/ordering, not the annotation itself.

## 16. Static Reset Hooks: When to Use Them and When Not To

`@AfterEach void cleanup() { LegacyRegistry.clear(); }` can serve as a temporary aid for a legacy static registry owned strictly by sequential tests with no lingering callbacks. Yet a global `clear()` between two parallel tests wipes TestB's state. Calling it before assertions can also mask real bugs.

### 16.1. Proper Reset Order When Unavoidable

1. Complete business assertions and read committed outcomes.
2. Stop/join all test-owned workers so no async writers remain alive.
3. Remove **only** the test's records/keys from the registry if the API supports it.
4. Restore initial system properties/locale/clock/mock scopes.
5. Release connections, schedulers, message consumers, and executor handles.
6. Verify no active test-owned tasks/callbacks remain.
7. Only when state cannot be scoped, serialize or fork a separate JVM and document why.

A test unable to safely reset global state in a parallel suite should be isolated via resource locks or a separate fork; never disable parallelism repository-wide for one problematic test.

### 16.2. Reset at the Right Layer

- `cache.clear` does not roll back committed PostgreSQL rows.
- Test-thread rollback does not clear static caches.
- `@DirtiesContext` does not reset Java's global locale.
- A new JUnit test instance does not reset Spring singletons.
- A new JVM process does not wipe Redis/Kafka state.
- Restarting a Testcontainers DB does not clear JUnit class/static mocks.

Each type of state needs ownership/cleanup at **its true lifetime boundary**.

## 17. Choosing Isolation Boundaries by Resource Type

Isolation does not mean "recreate everything from scratch"—it means an explicit **lifetime + owner + reset contract** for every piece of state:

| State/resource | Sensible owner | Isolation approach | Remaining risk |
|---|---|---|---|
| Local variables | Single method call | No shared reference | Escaping mutable objects |
| JUnit fixture object | Test invocation | `PER_METHOD`, per-case factory | Static collaborators |
| Spring request data | HTTP request | Request scope/local arguments | Singleton fields/`ThreadLocal` leaks |
| Spring singleton state | `ApplicationContext`/business cache | Key by tenant/version or context isolation | Cache invalidation |
| Java static registry | Classloader/JVM | Avoid mutable request data; scoped reset/fork | Process-wide mutable globals |
| `ThreadLocal`/MDC | Thread/request execution | Restore/clear in `finally` | Thread reuse/context propagation |
| In-memory test mock | Test/consumer scenario | Fresh mock, reset at owned boundary | Shared cached mock bean |
| PostgreSQL rows | Tenant/run/schema | Unique IDs, committed cleanup | Async writers after cleanup |
| Redis keys | Scenario namespace | Scoped prefix/TTL | Another test's `FLUSHDB` |
| Kafka records | Topic/partition/group | Test-owned topic/group/event IDs | Shared broker/rebalances |
| HTTP stub journal | Stub instance/scenario | Reset recorded calls by owner | Concurrent test hitting stub |
| Object storage | Test run prefix/version | Scoped key, delete owned objects | Stale events/clients |
| Scheduler/worker | Logical job/run ID | Cancel/join per job | Concurrent worker still committing |
| Testcontainers | Test class/context/suite | Matching container lifetime | Cached context holding stale endpoint |
| CI artifact | Test invocation | Unique name + restricted path | Late background writer overwrites |

Never rely on a blanket `resetAll()` assuming it cleans every kind of state; durable data and external side effects especially must be verified at business boundaries.

### 17.1. Two Distinct Meanings of "Shared"

**Infrastructure can be shared** (one PostgreSQL container for 50 tests) while **data is not shared** (each test uses distinct tenant/run/operation keys). Conversely, booting 50 separate Spring contexts inside the same JVM **still shares Java static fields**, environment/system properties, and possibly the same Redis broker. Design isolation by ownership at every layer, not superficially by counting contexts/containers.

### 17.2. A Short Rule

If TestA can change something TestB observes **outside the contract of the system under test**, you have a test contamination risk. Eliminate it either by not sharing that state between A and B, by enforcing clear scoping/restoration, or by turning the interaction into an intentional contention scenario with assertions.

## 18. JUnit 5 Parallel Execution: Thread Safety Is Not Isolation

JUnit Jupiter provides parallel execution for methods/classes, though defaults and activation depend on engine/configuration; never assume every project enables parallelism out of the box. Sample `junit-platform.properties` (reference only—no need to edit unrelated files):

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
```

This permits JUnit to schedule tests concurrently; **it does not guarantee** all run simultaneously or that four DB connections are free. `@TestInstance(PER_CLASS)` and certain configurations/lifecycle annotations can alter default execution modes; declare `@Execution(CONCURRENT)`/`@Execution(SAME_THREAD)` intentionally when needed.

### 18.1. JUnit Parallelism Exposes New Interleavings

```text
Test A  /  Test B
---------------------------
A: clear static cache
           B: put key B
A: put key A
           B: assert B exists -> pass
A: assert key count == 1 -> FAIL
---------------------------
Different run:
A: put key A
           B: clear static cache
A: assert key A exists -> FAIL
```

A `ConcurrentHashMap` suffers no data race or crash, yet two tests break each other's assumptions via global clears. Thread safety alone is not enough.

### 18.2. Random Test Ordering Helps Uncover Dependencies

You can run suites with randomized method/class ordering across multiple repeat seeds to expose hidden dependencies; changing order, however, does not prove a fix. Save the test order/seed on failure. When stress-testing in parallel, verify fixture isolation and terminal states rather than inflating `Thread.sleep`.

### 18.3. Never Disable Parallelism Suite-Wide to Hide One Test

If one test mutates a shared global `Locale` or unisolatable static registry, put a resource lock on **that resource**; do not force unrelated tests to run sequentially needlessly. Meanwhile, preserve a dedicated test exercising production singletons under concurrent requests, since test locking can mask production races.

## 19. JUnit `@ResourceLock` and `@Isolated`: Tools, Not Fixes for Business State

JUnit Jupiter provides `@ResourceLock` to coordinate tests contending on a named resource; `ResourceAccessMode.READ` permits multiple readers, while `READ_WRITE` enforces exclusive access among tests honoring that lock name.

```java
@ResourceLock(
    value = "jvm-default-locale",
    mode = ResourceAccessMode.READ_WRITE
)
@Test
void modifiesDefaultLocale() {
    Locale original = Locale.getDefault();

    try {
        Locale.setDefault(
            Locale.forLanguageTag("vi-VN")
        );
        verifyLocaleDependentOutput();
    } finally {
        Locale.setDefault(original);
    }
}
```

Any other test **reading** the default locale should declare `@ResourceLock(value="jvm-default-locale", mode=READ)` if it must not overlap with the mutation. Resource locks coordinate **within the same JUnit execution engine/launcher scope** per framework semantics—they **do not** lock external processes, independent Gradle forks, or different CI runners. All tests touching the resource must agree on the lock name; if TestB opts out, A's lock does not protect B.

### 19.1. `@Isolated` When a Test Cannot Coexist with Other Tests

JUnit Jupiter's `@Isolated` marks a test class to run independently from other test classes within the same engine run (per framework/version semantics). It can temporarily quarantine legacy code mutating JVM globals, yet it does not replace a separate JVM process or reset Redis/PostgreSQL. Reserve it for analyzed risks rather than turning every `@SpringBootTest` into `@Isolated`.

### 19.2. Locks and Cleanup Work Together

`@ResourceLock` prevents interleaving with cooperating tests, yet after TestA releases the lock, static/cache/global state may still retain altered values. You must restore/clean up. Conversely, spotless cleanup executed **while another test is running** still races; you need both scoped lifecycles and serialization whenever shared state is unavoidable.

## 20. PostgreSQL Testcontainers: Real Environment, Never Assume Clean State

Gradle Kotlin DSL dependency example:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.awaitility:awaitility")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Dependency coordinates may vary across Spring Boot/Testcontainers major versions; pin compatible versions via a BOM and check your project's Java/JUnit versions. Examples do not replace real project build/test tasks.

### 20.1. Spring Boot Integration Test Class

```java
@Testcontainers
@SpringBootTest(
    classes = OrdersApplication.class,
    properties = "spring.main.lazy-initialization=false"
)
class OrderIsolationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void postgresProperties(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired OrderService service;
    @Autowired JdbcTemplate jdbc;
}
```

`OrdersApplication`, `OrderService`, and schema migrations are prerequisites. Testcontainers boots a real PostgreSQL engine to verify unique constraints, transaction isolation, and rollback semantics. Yet **a static container field only shares the container within the class**; it neither resets the DB between methods nor empties singleton beans.

### 20.2. Migrations and Cleanup

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    external_id TEXT NOT NULL,
    status VARCHAR(24) NOT NULL,
    UNIQUE (tenant_id, external_id)
);

CREATE TABLE order_outbox (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL
        REFERENCES orders(id),
    event_type TEXT NOT NULL
);
```

Enable application/test migrations properly; never use `ddl-auto=create-drop` unconditionally on a shared CI database. Use fresh tenant IDs and delete `order_outbox` before `orders` per FK; if an async relay exists, stop/join the relay before cleanup.

## 21. Reproducing a Singleton Cache Bug with Two Scenarios in One JVM

Suppose the application has a buggy cache:

```java
@Service
final class UnsafeTenantOrderCache {

    private final Map<String, Boolean> processed =
        new ConcurrentHashMap<>();

    boolean markFirst(UUID tenantId, String externalId) {
        return processed.putIfAbsent(
            externalId, Boolean.TRUE
        ) == null;
    }
}
```

`tenantId` is passed in yet **omitted from the key**. Two distinct tenants sharing an external ID should never collide. Write a test exercising **two tenants against the same service bean** instead of testing one tenant and clearing the cache:

```java
@Test
void identicalExternalIdsFromDifferentTenantsAreIndependent() {
    UUID tenantA = UUID.randomUUID();
    UUID tenantB = UUID.randomUUID();
    String externalId = "same-logical-order";

    assertThat(orderCache.markFirst(tenantA, externalId))
        .isTrue();

    assertThat(orderCache.markFirst(tenantB, externalId))
        .isTrue();
}
```

This test **fails** against the buggy implementation and should keep failing until the key is fixed. Using two distinct tenant IDs avoids dependence on TestA/TestB ordering. A proper local cache fix when appropriate:

```java
record OperationKey(UUID tenantId, String externalId) {}

@Service
final class ScopedOrderCache {

    private final Set<OperationKey> processed =
        ConcurrentHashMap.newKeySet();

    boolean markFirst(UUID tenantId, String externalId) {
        return processed.add(
            new OperationKey(tenantId, externalId)
        );
    }
}
```

This fixes the **key scope**, though it is still insufficient for durable idempotency across process restarts; production designs may still require a PostgreSQL ledger or Redis with TTL/outcome policies.

### 21.1. Tests Must Not Use `@DirtiesContext` to Make Broken Code Pass

Putting `@DirtiesContext` between two tenants or calling `processed.clear()` before tenant B prevents the test from catching cross-tenant leaks. **Keeping the same singleton in one test** is the right design to catch the bug. After checking the business contract, clean up scoped state by owner.

### 21.2. Testing Two Concurrent Requests

A more advanced test uses `CountDownLatch ready=2`/`start=1` so two worker service/API calls contend on the same logical key; outcomes must obey the idempotency domain. A simultaneous start latch **does not** prove both reached the same DB read together; reproducing a read–write race requires a controlled probe at that exact boundary. Await both futures/exceptions, check committed rows, and clean up worker resources.

## 22. `@Transactional` Test Methods Do Not Isolate Worker Commits

A Spring TestContext test-managed transaction typically binds to the **JUnit test thread's** `ThreadLocal`. When a test uses `@Transactional`, seeded fixtures sit inside an uncommitted transaction invisible to `ExecutorService` workers; or the test queries uncommitted state assuming production commit finished.

```java
@Test
@Transactional
void misleadingAsyncTest() throws Exception {
    jdbc.update(
        "INSERT INTO orders (...) VALUES (...)"
    );

    // Worker runs in a different thread/transaction.
    Future<?> f = executor.submit(
        () -> service.processOrder(testOrderId)
    );

    f.get(5, TimeUnit.SECONDS);
}
```

This is an **illustrative anti-pattern** (`...` SQL is not runnable). When testing worker transactions:

1. Seed/commit data before submitting tasks.
2. Do not wrap the whole JUnit method in `@Transactional` when committed visibility is required.
3. Inject the Spring-managed service bean through its proxy.
4. Let the worker open/commit/roll back its own transaction per framework rules.
5. Await the `Future`/completion marker post-commit.
6. Query committed state via a fresh connection/transaction.
7. Clean up committed data by tenant/run owner.

Test method rollback **does not** automatically roll back DB writes from async workers, nor clear static/singleton caches.

## 23. Fixture Lifecycles Must Cover Asynchronous Effects

A test scenario can own:

```text
scenarioId    = UUID per test invocation
tenantId      = UUID per test invocation
orderIds      = generated/per-scenario
eventIds      = stable within retry
outboxRows    = per-scenario
kafkaGroupId  = test-owned if broker shared
redisPrefix   = it/<ci-run>/<scenario>
uploadPrefix  = it/<ci-run>/<scenario>
executor      = test-owned or application-owned monitored
```

Rules:

- **Within one scenario:** reuse keys where contention/idempotency is under test.
- **Across scenarios:** use distinct namespaces, never deleting each other's state.
- **After assertions:** stop/join workers, then delete rows/objects/messages by ownership.
- **After failures:** `finally` still cleans up, with bounded cancellation and diagnostics.
- **After process crashes:** container/test namespace teardown serves as fallback, reporting state before wiping if needed.
- **For replays:** log synthetic seeds, logical IDs, and schema versions; never hard-code database-generated sequence IDs.

### 23.1. `@BeforeEach`/`@AfterEach` Must Not Break Parallelism

```java
@BeforeEach
void prepare() {
    databaseCleaner.deleteAllOrders(); // BAD on shared DB.
}
```

TestA can delete rows TestB just seeded. Replace with `createTestTenant()`/scoped fixtures cleaned up by `tenantId`/`scenarioId`; even better, use per-test schemas/databases or containers when scoping is truly impossible.

### 23.2. Verifying Cleanup Without Shared Destructive Queries

Once test-owned workers are quiescent, assert `COUNT(*) WHERE tenant_id = :ownedTenant` equals 0 after cleanup. Never assert the whole table is empty on a shared DB. Never `TRUNCATE`/`DROP SCHEMA` outside the test-owned namespace.

## 24. Kafka/RabbitMQ, Redis, and Out-of-JVM Test State

Static caches do not explain every failure. Integration pipelines contain abundant **out-of-process global state**:

| Dependency | Contamination-prone state | Isolation strategy |
|---|---|---|
| Kafka | Topic records, consumer group offsets, committed transactions | Unique group/topic/test event IDs |
| RabbitMQ | Queue messages, bindings, DLQ contents | Test-owned queue/exchange keys |
| Redis | Cache keys, distributed locks, rate-limit counters | Namespaced keys/DBs/containers |
| PostgreSQL | Committed rows, sequences, advisory locks | Tenant/schema IDs, transaction cleanup |
| HTTP stub | Recorded request history, stateful scenarios | Per-scenario stub resets/instances |
| Object storage | Uploaded objects, versions, presigned URLs | Unique prefixes, owner cleanup |
| Scheduler | Registered cron triggers, job instance metadata | Test-owned job IDs and shutdown |

### 24.1. Kafka Consumer Groups Hold Durable State

If TestA and TestB share `group.id` on a shared topic, offsets/rebalances can make TestB miss expected records. A fresh JVM does not reset Kafka group offsets. A test must explicitly choose whether it is testing **group offset replay** or the consumer handler contract. If testing only the handler, use test-owned group IDs/consumer instances; if testing replay, keep the group ID intentionally within **one scenario** and clean up per policy.

### 24.2. Redis `FLUSHDB` Is Not Safe Cleanup

On a shared Redis Testcontainer/environment, `FLUSHDB` wipes data for every test on that database. Use test-owned prefixes and `SCAN`/tracked keys to delete strictly owner keys, or dedicated containers/Redis DBs where appropriate. In Redis Cluster, logical DB separation has limitations; do not rely solely on DB index numbers for isolation.

### 24.3. HTTP Stub Request Journals Are Also Mutable Singletons

A WireMock instance records requests; if TestA and TestB share it, `verify(exactly(1))` can count calls from both. Reset the journal only when the stub is strictly test-owned or use correlation-specific matching; never reset a global stub while TestB is calling the provider. With MockWebServer, requests queue until consumed; tests must avoid popping requests belonging to other scenarios.

## 25. Snapshots and Forms of False Positives

A test can pass because leftover state from another test satisfies an expected count:

```java
@Test
void receivesOneOrderEvent() {
    await().untilAsserted(() ->
        assertThat(readEventCount("OrderCreated"))
            .isEqualTo(1)
    );
}
```

If TestA left behind an event, TestB can pass **before the new request is even processed**. Filter by `scenarioId`/`eventId`, await completion of the **current** action, and assert the exact set:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        assertThat(readProcessedEventIds(scenarioId))
            .containsExactlyInAnyOrder(expectedEventId);
    });
```

`scenarioId` is a test-owned key/correlation. With asynchronous delivery involving retries, **one row existing** does not prove a second duplicate was handled properly; when testing deduplication, await terminal status on all expected delivery attempts. Likewise, never use `Thread.sleep` to prove no event occurred: negative assertions require producer/relay quiescence or bounded observation semantics.

### 25.1. Never Compare Only System-Wide Counts

`COUNT(*) = 3` can mask a duplicate ID A alongside a missing ID B if a unique constraint is absent. Assert exact per-scenario ID sets, business values, status transitions, outbox/inbox keys, and tenant ownership. When fixtures use seeded random IDs, log logical test keys for replay rather than guessing from database sequences.

## 26. Reproducing Test Contamination via A → B, B → A, and Parallel Runs

Contamination bugs often appear only with an *execution history*. Use a minimal matrix:

```text
B alone                -> PASS?
A alone                -> PASS?
A then B, same JVM     -> FAIL?
B then A, same JVM     -> PASS?
A/B parallel           -> Non-deterministic?
A/B in separate JVMs   -> PASS?
A/B separate JVMs
  but shared PostgreSQL -> FAIL?
```

If A → B fails while B → A passes, look for state left by A. If separate JVMs eliminate the failure, suspect statics/Spring context/`ThreadLocal`; if a fresh JVM still fails, suspect database, Redis, Kafka, object storage, or lingering side effects.

### 26.1. Static State Demo (Intentionally Broken)

```java
final class CounterGlobal {
    static final AtomicInteger COUNT =
        new AtomicInteger();

    static int increment() {
        return COUNT.incrementAndGet();
    }
}

class CounterIsolationDemo {

    @Test
    void scenarioA() {
        assertThat(CounterGlobal.increment())
            .isEqualTo(1);
    }

    @Test
    void scenarioB() {
        assertThat(CounterGlobal.increment())
            .isEqualTo(1);
    }
}
```

**This demo intentionally fails when both methods run in the same classloader:** the static counter does not reset between methods. `AtomicInteger` makes increments atomic, not isolated per test. A test class like this **must not** be added to a CI regression suite expecting both to pass. To test a production global counter, assert per-scenario deltas per contract or instantiate separate counters per invocation.

### 26.2. Test Order Randomization and Repeatability

Randomize method/class order and re-run with saved seeds/orders on failure; this uncovers dependencies, though it **does not fix** them. Minimize the failing sequence to identify which test leaves state behind. `@RepeatedTest` can also expose caches/leaks across repeated invocations; never assume each repetition gets a fresh JVM/context.

## 27. Canary Keys to Catch Cross-Test State Bleed

Create a **synthetic, test-owned** canary:

```text
Scenario A:
    tenant=A, orderKey=it/A/<uuid>
    traceAlias=trace-A

Scenario B:
    tenant=B, orderKey=it/B/<uuid>
    traceAlias=trace-B

Assertions for B:
    cannot see A's business rows
    does not inherit A's principal/trace
    does not count A's outbox messages
    does not clear A's active work
```

If stale cache entries linger unseen by filtered queries, data isolation assertions may pass while memory leaks persist. Add capacity/retention/owner metrics where needed. Ensure canaries never become real secrets/PII in CI logs.

### 27.1. Avoid Unintended Collisions

Two tests both using `externalOrderId="order-001"` **within a fixed tenant** on a shared DB can validly collide as duplicates under a unique constraint. Each scenario needs tenant/run isolation; reuse business IDs only when intentionally testing idempotency or same-key contention **within one scenario**.

## 28. Testing `ThreadLocal` Leaks on a Reused Worker Thread

```java
@Test
void reusedWorkerDoesNotInheritTenant()
        throws Exception {

    ExecutorService pool =
        Executors.newSingleThreadExecutor();

    UUID tenantA = UUID.randomUUID();

    try {
        Future<?> first = pool.submit(() -> {
            tenantContext.runAs(tenantA, () -> {
                assertThat(tenantContext.current())
                    .isEqualTo(tenantA);
            });
        });

        first.get(5, TimeUnit.SECONDS);

        Future<UUID> second = pool.submit(
            tenantContext::current
        );

        assertThat(second.get(5, TimeUnit.SECONDS))
            .isNull();

    } finally {
        pool.shutdownNow();
        assertThat(pool.awaitTermination(
            5, TimeUnit.SECONDS
        )).isTrue();
    }
}
```

`tenantContext` is an assumed test/application adapter providing `runAs`/`current`. A single-thread executor forces both tasks onto the exact same reused worker thread, catching a missing `remove()`. Add a case where `runAs` throws an unchecked exception, confirming the next task still does not inherit the old tenant. Test MDC or Spring Security principals similarly per contract. For WebFlux/Reactor, keep in mind subscriber context differs from `ThreadLocal`, and never block the event loop with sleep.

## 29. Resource Leaks and Observing Quiescence

A test might clean up rows properly while leaving Hikari connections, Kafka listeners, or scheduled workers alive. Monitor:

| Signal | Suspect | Observation |
|---|---|---|
| Executor thread count climbs across classes | Thread leak | Active/terminated task owners |
| Hikari active fails to return to baseline | Connection/transaction leak | Pool active, pending, timeouts |
| Kafka group members keep growing | Consumer never stopped | Group/client lifecycles |
| Cache size grows unboundedly | Wrong TTL/eviction or scope | Owned keys, capacity |
| Long-lived PostgreSQL locks | Uncommitted transactions | DB locks, waiters |
| Test A's writes appear post-cleanup | Callback still alive | Scenario ID + timestamp |
| Reused context hits stopped port | Testcontainers lifecycle | `DataSource` endpoint |
| JUnit XML contains Test B's evidence inside A | Shared collector | Test invocation ID |

Do not force every global metric to zero when frameworks legitimately keep pools/caches alive; compare **test-owned resources** against baseline after bounded quiescence.

### 29.1. A Safe Diagnostic Payload

```json
{
  "scenarioAlias": "it-order-17",
  "phase": "after-cleanup",
  "ownedPendingTasks": 0,
  "ownedDbRows": 0,
  "ownedOutboxRows": 0,
  "ownedCacheEntries": 0,
  "executorTerminated": true
}
```

Record only actually observed values; never hard-code `executorTerminated=true` if `awaitTermination` timed out. Never log real customer identifiers or credentials.

## 30. CI Process Isolation and JVM Forks

A CI pipeline can run multiple Gradle/Maven test JVM processes and shards. Each JVM/classloader generally gets distinct static fields, **yet PostgreSQL/Redis/Kafka may still be shared**:

```mermaid
flowchart TD
    CI["CI Pipeline"] --> S1["Shard 1 / JVM 1"]
    CI --> S2["Shard 2 / JVM 2"]
    S1 --> ST1["Static map #1"]
    S2 --> ST2["Static map #2"]
    S1 --> DB["Shared PostgreSQL"]
    S2 --> DB
    S1 --> K["Shared Kafka"]
    S2 --> K
    S1 --> R["Shared Redis"]
    S2 --> R
```

Separate JVM forks can mask static contamination, yet they do not prove singletons are safe when two production requests run inside **the same JVM**. If tests fail only across multiple forks/shards, suspect external state/key/cleanup races.

### 30.1. Gradle Example

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    maxParallelForks = 2
    forkEvery = 0
}
```

`maxParallelForks` controls concurrent JVM forks; `forkEvery` controls fork recycling across test classes. This is a different mechanism from JUnit parallel threads **within** one JVM. Never equate fork count with active JDBC connections or Kubernetes/CI workers.

### 30.2. Two-Level CI Namespacing

```text
CI_RUN_ID  = pipeline-20261212
SHARD_ID   = shard-03
SCENARIO   = UUID new per invocation

Resource prefix:
  it/<CI_RUN_ID>/<SHARD_ID>/<SCENARIO>/

Within scenario:
  duplicate business key when testing idempotency

Across scenarios:
  avoid shared mutable business IDs/cache keys/consumer group
```

Append a retry attempt/UUID when CI reruns the same run ID. JUnit `@ResourceLock` does not lock processes/shards outside the same engine; shared external resources must be namespaced, dedicated, or serialized at the orchestration layer.

## 31. Testing Production Singletons Properly Instead of Resetting for Green Builds

Two distinct categories of tests are needed:

**Isolation tests** verify TestB never observes TestA's state when they are independent. **Concurrency correctness tests** verify that two operations legitimately contending on **the same** business resource yield valid outcomes inside the same singleton/DB transaction.

### 31.1. A Singleton Test Should Keep the Same Bean Instance

```java
@Test
void twoTenantsCannotShareOrderCacheEntry() {
    UUID tenantA = UUID.randomUUID();
    UUID tenantB = UUID.randomUUID();
    String key = "same-business-key";

    boolean firstA = cache.markFirst(tenantA, key);
    boolean firstB = cache.markFirst(tenantB, key);

    assertThat(firstA).isTrue();
    assertThat(firstB).isTrue();
}
```

Inserting `cache.clear()` between A and B or using `@DirtiesContext` to swap beans prevents the test from catching a missing tenant in the cache key. Production idempotency/caching needs the right key scope; if durability is required, test the database ledger across restarts rather than just a `ConcurrentHashMap`.

### 31.2. Concurrent Request Tests Need Synchronization at the Right Point

Two `Future` tasks sharing a start gate begin close together, yet do not necessarily read the same DB snapshot. To reproduce a read–modify–write race, place a test-only barrier **after read, before write**—never after a `SELECT FOR UPDATE` lock on the same row (which creates a synthetic deadlock). Await terminal completion of both futures and check committed DB invariants plus exact outbox/event IDs.

## 32. Fifteen Isolation Questions for Any Resource

1. Who creates the state?
2. Who reads/writes it? Which threads/processes?
3. Is the state's lifetime method, context, JVM, or external system?
4. Do keys include tenant, scenario, business revision, and region?
5. Can two tests collide on the same key unintentionally?
6. Does the cache retain state after DB cleanup?
7. Do async workers keep writing after the test method returns?
8. Does cleanup delete another test's data?
9. Is state split across `ThreadLocal`, static singletons, DI beans, and brokers simultaneously?
10. Who cleans up if a test fails, times out, or the process is killed?
11. Do JUnit locks cover all involved processes?
12. Do assertions check exact per-scenario IDs or global counts?
13. Does error evidence record attempt/owner without leaking PII?
14. Is real production behavior tested on the same singleton under multiple requests?
15. Do isolated runs, reversed runs, full suite runs, and parallel runs uphold the same business invariants?

Answering "the test is wrapped in `@Transactional`" leaves most of these questions unanswered.

## 33. Scenario Helper Owning Resources and Cleaning Up in Order

```java
final class OrderScenario implements AutoCloseable {

    private final UUID tenantId = UUID.randomUUID();
    private final List<Future<?>> workers = new ArrayList<>();
    private final OrderTestRepository repo;
    private final ExecutorService pool;

    OrderScenario(
            OrderTestRepository repo,
            ExecutorService pool) {
        this.repo = repo;
        this.pool = pool;
    }

    UUID tenantId() {
        return tenantId;
    }

    void track(Future<?> task) {
        workers.add(task);
    }

    @Override
    public void close() throws Exception {
        for (Future<?> task : workers) {
            if (!task.isDone()) task.cancel(true);
        }

        pool.shutdownNow();

        if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Test workers still active"
            );
        }

        repo.deleteOutboxForTenant(tenantId);
        repo.deleteOrdersForTenant(tenantId);
    }
}
```

`OrderTestRepository` is an assumed test helper deleting rows by tenant owner and FK order. `pool` here must **belong to the scenario**; never shut down an application-shared executor. If a worker fails to stop within the deadline, do not delete rows while the task could still write; report cleanup failure and let test-owned container teardown handle it. Never swallow cleanup errors.

### 33.1. A Test Must Never Wipe All Rows After a Class

`@AfterAll` calling `TRUNCATE orders CASCADE` on a shared DB can execute while another test class is using the database. Delete by owned tenant/scenario, or tear down an entire database/schema only when no dependents remain and the namespace is test-owned.

## 34. Test Matrix for State Isolation and Parallel Execution

The cases below are layered. Not all need full end-to-end execution: many defects can be caught via JUnit/Spring context-level tests before reaching real PostgreSQL or Kafka.

| ID | Scenario | Evidence/assertion |
|---|---|---|
| I01 | Two tests sharing `static int` | Do not rely on absolute counter values |
| I02 | Mutated `static final Map` | Test confirms map persists across methods |
| I03 | Static registry `clear` in parallel | Never wipes another test's entries |
| I04 | Thread-safe global `AtomicInteger` | Still requires scoping or delta assertions |
| I05 | `@TestInstance(PER_CLASS)` mutable list | Each test invocation stays independent |
| I06 | `PER_METHOD` yet shared static field | Never confuse fresh test instance with static reset |
| I07 | Parameterized invocations sharing fixtures | Per-invocation IDs or intentional lifecycle |
| I08 | `@Nested`/static JUnit extension | Collector keyed by invocation |
| I09 | Spring context cache reuse | Singleton state does not contaminate unrelated tests |
| I10 | Test changes active profile/properties | Cache key and config are explicit |
| I11 | `@DirtiesContext` after class | Fresh context, static/DB still properly scoped |
| I12 | Using `@DirtiesContext` to mask cache bug | Same-bean business test still fails when broken |
| I13 | JUnit `@ResourceLock` for Locale | Mutual exclusion among participating tests |
| I14 | `@Isolated` for legacy global state | Scope/limitations explicitly documented |
| I15 | Two Gradle JVM forks | Static maps separated, DB/Redis remain shared |
| I16 | Two CI shards same tenant | Avoid collisions via scenario namespace |
| I17 | Same external ID in two tenants | No cross-tenant cached response |
| I18 | Two requests same tenant/operation key | Idempotency matches contract |
| I19 | Singleton holding `currentTenantId` | Concurrent requests do not mix tenants |
| I20 | Singleton mutable report buffer | Rows do not mix across requests |
| I21 | `ConcurrentHashMap` key missing tenant | Test catches leakage |
| I22 | Cache key missing currency/revision | No stale/wrong-scope price served |
| I23 | Cache invalidation after price change | Never clear cache between action and assertion |
| I24 | Cache TTL across time boundary | Clock/ticker and retention behave properly |
| I25 | Cache returns mutable DTO | Defensive copy/immutable snapshot |
| I26 | Global `Locale` mutate + restore | Other tests never read intermediate state |
| I27 | `System.setProperty` affecting client config | Bean state/config source is accurate |
| I28 | `TimeZone.setDefault` under parallelism | Resource lock or injected zone |
| I29 | Unclosed static clock mock | Later test observes proper clock |
| I30 | Shared Mockito mock invocations | TestA's calls do not count toward TestB |
| I31 | Mock reset while TestB is calling | Does not wipe stubbing/invocations |
| I32 | `ThreadLocal` tenant after success | Reused worker does not retain tenant |
| I33 | `ThreadLocal` tenant after exception | `finally` restores/removes properly |
| I34 | MDC trace in worker pool | Request B does not retain A's trace |
| I35 | Spring Security principal in async | Never uses wrong identity |
| I36 | Uncommitted `@Transactional` test seed | Workers see committed fixtures |
| I37 | Worker commits after test rollback | Cleanup removes committed rows by owner |
| I38 | PostgreSQL sequence gaps | Never hard-code sequence IDs |
| I39 | TestA `@AfterEach` truncates DB | Does not delete TestB's rows |
| I40 | Unique operation key across CI shards | Key scope/owner is sound |
| I41 | Unreleased DB lock after test | Connection/transaction cleanup |
| I42 | Hikari active count climbs across suite | No connection leaks |
| I43 | `@Scheduled` worker runs post-teardown | Stop/join, zero late writes |
| I44 | `@Async` future completes before business commit | Await proper terminal outcome |
| I45 | Kafka group offsets from another test | Group/topic isolation |
| I46 | Kafka duplicate event/inbox | Await terminal state on both deliveries |
| I47 | Redis `FLUSHDB` on shared container | Clean up scoped keys |
| I48 | Redis distributed lock stale owner | Never rely on JVM static locks |
| I49 | WireMock recorded requests from TestA | TestB counts only its own calls |
| I50 | Object storage prefix reused | No cross-worker overwrite/cleanup |
| I51 | Spring context points to stopped container | Lifetime/cache alignment |
| I52 | Static scheduler retains closed context | Clean shutdown and zero thread leaks |
| I53 | Test passes from stale event `count==1` | Exact event IDs per scenario |
| I54 | Same JVM A→B vs. B→A | Zero order dependency |
| I55 | Parallel tests with executor size 1 | No fake race/await deadlock |
| I56 | Suite/CI-only failures | Resource ownership diagnostics present |
| I57 | Swallowed cleanup timeout | Test reports leaked worker |
| I58 | Unreset global counter metrics | Assert scenario-specific deltas |
| I59 | Report evidence mixes scenarios | Per-invocation collector |
| I60 | Repeated randomized order runs | Stable domain invariants |
| I61 | Connection string/credentials logged | Safe diagnostics only |
| I62 | Same logical case seeded on two shards | Payload replay, independent physical IDs |
| I63 | MockMvc singleton app + two requests | Correct auth/tenant responses |
| I64 | Concurrent static cache invalidation | No cross-scenario clears |
| I65 | Test fails prior to cleanup | `finally`/teardown still runs cleanly |
| I66 | Fork/test process killed | Container/namespace cleanup fallback |
| I67 | Reusing global static `Set` for seen emails | No tenant/business scope bleed |
| I68 | Per-class `Testcontainers @Container` + cached context | Never hits stale mapped port |
| I69 | Test-only global probe latch | Scenario-scoped, no cross-test release |
| I70 | One test's reset makes another false green | Ownership-aware cleanup |

### 34.1. Placing Each Scenario at the Right Layer

- **JUnit unit/integration harness (I01–I08, I13–I15, I26–I35):** check statics, test lifecycles, locks, and `ThreadLocal` with fast runtimes.
- **Spring component/context (I09–I12, I17–I25, I30–I32):** verify same-bean behavior and domain scoping rather than passing merely because a new context started.
- **PostgreSQL/Testcontainers (I36–I44, I51, I63, I68):** verify commits, uniqueness, pools, and container lifecycles.
- **External systems (I45–I50, I62):** use Kafka/Redis/stubs/storage with test-owned resources.
- **CI/property tests (I53–I70):** verify order independence, parallelism, cleanup, diagnostics, and replay.

This matrix guides coverage, not a mandatory list of API tests for every project. Target real system risks and **keep claims bounded** for each test.

## 35. Diagnostic Table and State-Contamination Isolation Workflow

| Symptom | Top hypothesis | Verification |
|---|---|---|
| Test B fails after A, passes alone | Static/singleton/cache | Repeat A→B/B→A, inspect keys |
| B fails after A despite separate Spring context | Static/external state | Context ID vs. JVM/static/DB |
| Fresh JVM fork fixes the failure | In-memory JVM state | Static/MDC/context lifecycle |
| Still fails in fresh JVM fork | Shared DB/Redis/Kafka | Tenant/topic/group and cleanup |
| Passes sequentially, fails in parallel | Cleanup race/thread safety | Trace writes, shared reset hooks |
| Cross-tenant data in response | Singleton field/key missing tenant | Same-bean concurrent requests |
| Whole-DB count too high | Fixtures from other tests | Query per scenario ID |
| Kafka event missing in Test B | Shared consumer group offsets | Group assignment/offsets |
| Kafka duplicate in Test B | TestA pending relay or retries | Event IDs and terminal attempts |
| `Connection refused` in suite | Cached context hits stopped container | `DataSource` mapped port |
| Hikari pool exhaustion | Leaked connections/long transactions | Active/pending, thread dump |
| Wrong MDC trace ID | Uncleaned worker `ThreadLocal` | Same-executor-thread replay |
| Wrong authentication subject | `SecurityContext` propagation leak | Worker principal before/after |
| `@DirtiesContext` slows suite | Heavy context churn | Cache hits/misses and init cost |
| Cache clear breaks Test B | Unscoped global reset | Clean up owner IDs |
| TestB passes before real event arrives | Existing stale event | Correlate exact event ID |
| Global Locale changes mid-test | JVM-wide mutation | Resource lock/DI |
| Mockito verify sees old calls | Shared mock invocation history | Mock lifecycle/reset |
| Thread count rises after suite | Static executor/lifecycle leak | Active tasks and shutdown |
| Same seed collides on CI keys | Physical ID tied to fixed seed | Separate namespace |
| Database rows appear post-cleanup | Async writer still running | Stop/join before delete |

### 35.1. Layer-by-Layer Investigation Workflow

1. **Reproduce:** run B alone, A→B, B→A, then A/B in parallel inside one JVM; log test IDs and failure stages.
2. **Locate scope:** static/classloader, Spring context, `ThreadLocal`, DB, Redis, broker, or object storage.
3. **Log safe business IDs:** tenant, scenario, operation/event aliases, and permitted keys; avoid raw PII.
4. **Observe state:** inspect committed rows, cache keys, active workers, listener offsets, and instance identities.
5. **Check lifetimes:** test method return, context eviction, JVM fork, container stop, and async callback completion.
6. **Find out-of-owner writers:** who inserted, cleared, reset, or scheduled right when TestB failed?
7. **Fix root cause:** stateless singletons, scoped cache keys, per-test mocks, DI/cleanup, or isolated external namespaces.
8. **Add regression tests:** same-bean cross-tenant cases and sequential/parallel tests so the bug stays fixed.
9. **Verify full suite:** run in parallel matching CI sharding/versions; watch for leaks/cleanup errors.
10. **Keep diagnostics proportionate:** never dump credentials, full HTTP payloads, or static maps holding PII.

### 35.2. Watch Out for Timeouts

`Thread.sleep(1000)` and longer timeouts never fix wrong cache keys. For asynchronous effects, use Awaitility/bounded futures keyed to business outcomes, then stop writers and clean up. For pool/lock deadlocks, a timeout is **a signal to investigate**, never something to "ignore and move on."

## 36. Capstone Lab: Two Tenants, One Singleton, Multiple CI Workers

**Context:** an ordering system has a singleton `OrderService`, `@Cacheable` price lookups, PostgreSQL `orders`/`order_outbox`, a Kafka consumer handling `OrderCreated`, and Redis rate limiting. Tenants A and B carry the same SKU at different prices; tests run across four CI shards.

### 36.1. Business Contract

```text
Given:
  Tenant A has product SKU-7, price=1000.
  Tenant B has product SKU-7, price=2000.
  Each tenant has its own rate limit and order keys.
  Same Spring context processes both tenants.

When:
  A creates order A-1.
  B creates order B-1.
  A changes product price and creates A-2.

Then:
  A-1 uses price 1000.
  B-1 uses price 2000.
  A-2 uses updated price after invalidation.
  Order rows are isolated by tenant.
  Outbox events reference correct tenant/order.
  No cached tenant/principal/trace leaks.
```

### 36.2. Buggy Design to Catch

```java
@Service
final class UnsafePricingService {

    private final Map<String, BigDecimal> cache =
        new ConcurrentHashMap<>();

    BigDecimal price(UUID tenantId, String sku) {
        return cache.computeIfAbsent(
            sku,
            ignored -> loadFromDb(tenantId, sku)
        );
    }
}
```

`ConcurrentHashMap` is thread-safe, yet the cache key lacks the tenant. Running A before B in the same Spring context catches the bug. If TestB receives a separate context with an empty cache, it can falsely pass.

### 36.3. A Fixed Design

```java
record PriceKey(UUID tenantId, String sku, long revision) {}

@Service
final class ScopedPricingService {

    private final ConcurrentMap<PriceKey, BigDecimal> cache =
        new ConcurrentHashMap<>();

    BigDecimal price(
            UUID tenantId, String sku, long revision) {

        PriceKey key =
            new PriceKey(tenantId, sku, revision);

        return cache.computeIfAbsent(
            key,
            ignored -> loadFromDb(tenantId, sku)
        );
    }
}
```

The exercise asks you to decide how **revision** is assigned, how invalidation happens on price updates, and how retries behave. Revision-keying is one option; never assume unbounded version retention in cache—enforce eviction/TTL/size limits. Since `computeIfAbsent` does not cache `null` if `loadFromDb` returns `null`, define missing-product behavior explicitly.

### 36.4. JUnit Integration Test Checking Both A and B in One Method

```java
@Test
void cachedPricesDoNotLeakBetweenTenants() {
    UUID tenantA = createTenantWithProduct(
        "SKU-7", new BigDecimal("10.00")
    );
    UUID tenantB = createTenantWithProduct(
        "SKU-7", new BigDecimal("20.00")
    );

    BigDecimal a = pricing.price(
        tenantA, "SKU-7", 1L
    );

    BigDecimal b = pricing.price(
        tenantB, "SKU-7", 1L
    );

    assertThat(a).isEqualByComparingTo("10.00");
    assertThat(b).isEqualByComparingTo("20.00");
}
```

`createTenantWithProduct` is an assumed helper inserting/committing rows in PostgreSQL; `pricing` is a Spring-managed bean, **not newly instantiated per call**. The test does not call `cache.clear()` between A and B. On failure, log tenant aliases/versions rather than sensitive tenant/customer details.

### 36.5. Scaling to Two Concurrent HTTP Requests

Under `@SpringBootTest(webEnvironment=RANDOM_PORT)`, two clients send requests to **the same singleton** with separate auth, each carrying its own `tenantId`. Use `CountDownLatch ready/start` to avoid sequential submission, without claiming a same-read race unless instrumented at that boundary.

Assert:
- Each client's response status/error code is right.
- No cross-tenant records exist in committed PostgreSQL rows.
- No event for A carries B's subject/order.
- JWT/auth headers are not reused across requests/threads.
- Price cache keys include tenant/revision.
- Background workers reached terminal state before cleanup.
- A subsequent integration test in the same context maintains its own independent state.

### 36.6. Scaling to Four CI Shards

```text
CI_RUN_ID   = pipeline-17
SHARD_ID    = 0..3
SCENARIO_ID = UUID per invocation

PostgreSQL:
  tenantId per scenario
  order IDs per scenario

Redis:
  it/<run>/<shard>/<scenario>/rate-limit

Kafka:
  group-id per scenario (if consumer isolation needed)
  event ID per logical operation

Object storage:
  it/<run>/<shard>/<scenario>/
```

Run scenarios in parallel and inject deliberate failures/timeouts. Never delete shared tables, call Redis `FLUSHDB`, or reset another shard's Kafka groups. Emit diagnostics reporting `ownedDbRows=0` and `ownedTasks=0` **after** cleanup using real observed values. If a test worker refuses to stop, fail cleanup and quarantine the test-owned container/namespace rather than corrupting shared resources.

### 36.7. Lab Completion Criteria

- Test A/B passes sharing the same Spring singleton/context without `@DirtiesContext` between tenants.
- Cache key fix has a test that catches the original bug.
- Committed rows, outbox, and consumer applied effects match the right tenant.
- Threads/contexts/Redis/Kafka groups have explicit owners.
- Zero late writes after teardown.
- Isolated, full-suite, reversed-order, and parallel runs all uphold invariants.
- Deliberately injected state leaks are detected with safe diagnostics sufficient for replay.

## 37. Remediation Decisions: Redesign, Reset, or Isolate?

A failure that surfaces only in parallel runs can be addressed in several ways, each with different costs and bug-masking risks:

| Measure | When appropriate | What it does **not** solve |
|---|---|---|
| Stateless services / immutable data | State inherently belongs to one request | Does not clear old durable data |
| Key caches by tenant/version | Business state has clear scope | Does not fix broken invalidation policies |
| DI for `Clock`/`Locale`/config | Avoids mutating JVM globals | Does not coordinate external brokers |
| Per-invocation fixture ID/tenant | Tests can share a database engine | Does not block workers writing post-cleanup |
| Scenario-scoped cleanup | Data has clear owner | Does not roll back already-sent side effects |
| Test-owned mocks/stubs | API contract tests | Does not replace real provider semantics |
| Await and quiesce async tasks | Cleanup hits delayed work | Does not make business operations idempotent |
| `@ResourceLock` | Single JVM engine uses a global resource | Does not lock other forks/CI shards |
| `@Isolated` | Legacy class needs JUnit-level isolation | Does not alter external resource scope |
| `@DirtiesContext` | Hard-to-restore context-level mutation | Does not clear statics/Redis/Kafka/DB |
| Separate JVM fork | Hard-to-reset classloader/JVM statics | Does not clear shared DB/cache/broker |
| Per-test container | Hard-to-scope dependency state, real engine needed | Startup/CPU cost; does not fix production design |
| Shared container + per-scenario namespace | Parallel CI saving resources | Demands strict cleanup and policies |
| Durable idempotency ledger | Restarts/retries need cross-process state | External effects still need idempotency/reconciliation |
| Disable all parallel execution | Temporary quarantine for legacy suites | Masks races and lengthens CI |

### 37.1. Fix Production Root Causes First

If the bug is a mutable `currentTenantId` field on a singleton, **moving it to a request-local variable** is the proper fix. If TestA left out-of-scope order fixtures behind, fix test ownership. If a cache omits the tenant, fix the key. If thread-pool callbacks outlive tests, fix completion/teardown. `@DirtiesContext` should remain a justified measure when the context itself is irreversibly mutated.

### 37.2. Every Test Must State Its Proof Scope Clearly

- "Within one test method, two tenants hit one singleton bean with zero cross-tenant leaks" differs from "two tests in separate contexts pass."
- "Two executor threads observe the right principal/tenant" differs from "two authenticated HTTP clients traverse the real web server."
- "One PostgreSQL container separates data by tenant" differs from "a brand-new PostgreSQL instance per test."
- "JVM forks have no static contamination" differs from "distributed cache behavior is correct."
- "Worker finished" differs from "outbox event published and consumer applied."

Test claims must stick strictly to actually observed boundaries rather than extrapolating from sequential runs.

## 38. Self-Assessment Questions

1. What is test contamination? Why can it occur even after the database is cleaned up?
2. Does a `static` field live per test method or per classloader/JVM?
3. Is a `static final Map` guaranteed to be immutable?
4. What is the difference between a Spring singleton and a Java static singleton?
5. Does `@TestInstance(PER_METHOD)` recreate Spring singletons on every method?
6. How does `@TestInstance(PER_CLASS)` alter the lifetime of instance fields?
7. How can `@ParameterizedTest` sharing mutable fields cause contamination?
8. Why can `ConcurrentHashMap` be thread-safe yet still leak across tenants?
9. What risk does a singleton holding `currentTenantId` create under two concurrent HTTP requests?
10. Why are local variables safer than mutable singleton fields for request state?
11. What does `AtomicInteger` guarantee, and what does it fail to guarantee?
12. Why is a static idempotency map insufficient across restarts or remote retries?
13. Which dimensions must a cache key carry when price depends on tenant, currency, and revision?
14. Why can clearing a cache before asserting mask invalidation bugs?
15. How does the Spring TestContext cache reuse `ApplicationContext` instances?
16. Do two `@SpringBootTest` classes always share the exact same context?
17. Does `@DirtiesContext` clear Java static maps?
18. Does `@DirtiesContext` reset Kafka group offsets or PostgreSQL rows?
19. Why does a JUnit static `@Container` sometimes clash with a cached Spring context?
20. Why does context cleanup not guarantee manually created threads have stopped?
21. What scope does `@ResourceLock` protect?
22. Does a JUnit resource lock protect across two Gradle forks or CI shards?
23. When should you use `@Isolated` instead of `@ResourceLock`?
24. Why is restoring `Locale.setDefault` in `finally` insufficient under parallel tests?
25. How can `System.setProperty` make a singleton client point at the wrong endpoint?
26. Why can `ThreadLocal` retain an old tenant when a worker thread is reused?
27. When should you call `ThreadLocal.remove()` vs. restoring a previous value?
28. How can MDC trace IDs and Spring `SecurityContext` leak across an executor?
29. Does `@WithMockUser` on a JUnit thread automatically propagate to arbitrary worker threads?
30. Why can a Mockito mock retain invocation history across tests?
31. How can resetting a shared mock in a parallel suite break another test?
32. Which mechanism must clean up `MockedStatic` static mocks?
33. Does `@Transactional` on a test method roll back writes performed by worker threads?
34. Why must fixtures commit before worker threads read them?
35. What error does TestA cleaning up rows while a scheduler still runs cause for TestB?
36. Why does `Future.cancel(true)` not guarantee a JDBC call has stopped?
37. Is `FLUSHDB` on a shared Redis instance in CI safe?
38. How can two Kafka tests sharing a consumer group affect each other?
39. Why can a stale event make a `COUNT(*)==1` test falsely pass?
40. How do you distinguish a JVM static bug from a shared PostgreSQL bug?
41. How do A→B, B→A, and parallel runs aid investigation differently?
42. Why can spawning fresh JVM forks mask a production singleton bug?
43. Do tests sharing a logical business seed need identical physical tenant IDs across all shards?
44. When is a shared container preferable to a per-test container?
45. Can `@AfterAll` truncating the whole DB race with another class?
46. What is the safest cleanup scope for test-owned order/outbox data?
47. Which side effects should a tenant/scenario canary test inspect?
48. Why does suite-wide `@DirtiesContext` slow CI without necessarily improving correctness?
49. If a cache is properly scoped yet memory grows unboundedly, what else must be checked?
50. How do you prove a test neither contaminates peers **nor** misses production concurrency bugs?

## 39. Checklist Before Enabling Parallel Integration Tests in CI

- [ ] Every test has clear business invariants and resource owners.
- [ ] Static fields/registries with mutable state have been audited.
- [ ] `static final` collections are not mistaken for immutable.
- [ ] Stateless Spring singletons are preferred for per-request logic.
- [ ] No tenant, current user, request buffer, or last error is stored in mutable singleton fields.
- [ ] Cache keys include tenant, business identity, and currency/revision whenever required by contract.
- [ ] Cache invalidation has its own test without clearing caches between action and assertion.
- [ ] Intentionally cumulative state (metrics/caches) is asserted by delta/owned keys rather than global absolute counts.
- [ ] `@TestInstance` lifecycle is chosen deliberately whenever mutable instance fields exist.
- [ ] `@ParameterizedTest`/`@Nested`/extensions do not unintentionally share fixtures.
- [ ] Test methods are independent and never pass state via `@Order`.
- [ ] Stateful create→cancel workflows live inside one scenario or have explicit preconditions/cleanup.
- [ ] Spring TestContext cache keys/lifecycles are understood for major test classes.
- [ ] `@DirtiesContext` is used only when needed, not treated as universal cleanup.
- [ ] Testcontainers lifetimes outlast cached Spring contexts using them.
- [ ] Mapped container ports are never hard-coded across CI workers.
- [ ] Global `Locale`, `TimeZone`, `System.properties`, log configs, and static Clocks are minimized.
- [ ] Any unavoidable JVM-global mutations restore in `finally` and serialize participating tests.
- [ ] `@ResourceLock` names and access modes are consistent across all tests sharing a resource.
- [ ] JUnit resource locks are never assumed to protect across Gradle forks or CI shards.
- [ ] `@Isolated` is used only with explicit justification and scope.
- [ ] `ThreadLocal` tenant/context is restored/removed after both success and exceptions.
- [ ] MDC trace/correlation is cleaned up across executor worker reuse.
- [ ] Spring `SecurityContext` never leaks TestA's principal into Task B.
- [ ] Real HTTP client threads never rely on `@WithMockUser` on the test thread.
- [ ] Mutable mock invocation histories and stubbing are test-scoped or have clear reset policies.
- [ ] `MockedStatic` mocks are closed via `try-with-resources`.
- [ ] Shared mock resets never run concurrently with other tests using that mock.
- [ ] Test-owned thread pools have bounded shutdown/await termination.
- [ ] Background `@Async`/`@Scheduled` jobs are awaited to terminal state or stopped before cleanup.
- [ ] Cleanup failures are reported explicitly rather than swallowing timeouts.
- [ ] All HTTP/database/message assertions wait for the proper business completion boundary.
- [ ] `Thread.sleep` is never used as proof of task completion.
- [ ] PostgreSQL fixture rows commit before worker threads read them.
- [ ] Test-thread `@Transactional` is not relied upon to roll back worker commits.
- [ ] DB cleanup filters by tenant/run/scenario predicate rather than `TRUNCATE` on shared tables.
- [ ] FK cleanup ordering is respected, cleaning outbox/inbox rows by owner.
- [ ] Unique constraints and indexes remain active as in production.
- [ ] Sequence-generated IDs are never hard-coded; real IDs are read from DB.
- [ ] Redis cache keys/locks have test-owned namespaces and scoped cleanup.
- [ ] Shared Redis is never wiped with `FLUSHDB`, and other tests' Kafka topics/groups are never deleted.
- [ ] Kafka topics/consumer groups/event IDs have explicit ownership.
- [ ] WireMock/HTTP stub journals never mix records across tests.
- [ ] Object storage keys/versions carry CI run/shard/scenario-owned prefixes.
- [ ] Other tests cannot read or delete the active test's data outside business contracts.
- [ ] Same-singleton tests intentionally verify cross-tenant independence.
- [ ] Concurrent request tests exist whenever production singletons must be thread-safe.
- [ ] JUnit parallel configuration and Gradle parallel forks are recognized as two distinct layers.
- [ ] Same-JVM, reversed A→B/B→A, repeated, and parallel runs uphold invariants.
- [ ] Separate JVM/process tests are used when distinguishing in-JVM vs. out-of-JVM state.
- [ ] Expected/actual assertions verify exact per-scenario IDs, not global `COUNT`.
- [ ] False positives from stale events/caches are ruled out using correlation/terminal markers.
- [ ] Test fixture seeds stay independent of CI worker physical namespaces.
- [ ] Fault-injection hooks/`CountDownLatch`/barriers are scenario-scoped, not static globals.
- [ ] Active workers, connection pools, cache owner keys, and consumer handles are observable on failure.
- [ ] Full HTTP payloads, credentials, and PII are never uploaded to debug contamination.
- [ ] Exceptions/timeouts log owner, failure stage, context ID, and safe config aliases.
- [ ] Flaky tests are never patched by bumping sleep/timeout before finding root causes.
- [ ] Tests verifying test isolation are distinguished from tests verifying production singleton correctness.
- [ ] Readers know both what the test proved and what assumptions remain about JVM/context/broker.

## Conclusion

**Test contamination occurs when a test observes state it does not own or is disrupted by lingering work from an earlier test.** Java `static` fields, Spring singleton beans, global configuration, `ThreadLocal`, Mockito mocks, context caches, and schedulers can all retain state beyond a single test invocation. `ConcurrentHashMap`, `AtomicInteger`, or `@Transactional` each address only one narrow aspect; none provides per-test isolation by itself.

The sustainable fix is **moving request data into local variables/immutable objects, scoping cache and idempotency keys to the business domain, allocating fixtures per scenario, awaiting async worker completion, and cleaning up strictly by resource owner**. JUnit `@ResourceLock` or `@Isolated` help when touching unavoidable shared resources within one test engine; `@DirtiesContext` helps for context-level mutations yet replaces neither static, database, Redis, nor Kafka resets. Multiple CI JVM forks maintain separate static memory while still sharing external state, so parallel execution must be evaluated across both layers.

In **integration tests using JUnit, Spring TestContext, and PostgreSQL Testcontainers**, test the same Spring singleton handling multiple tenants independently and multiple requests concurrently, assert committed database rows/outbox/event IDs per scenario, and re-run tests alone, in reverse order, and in parallel. When every state has an explicit scope, lifetime, and cleanup path, your test suite both catches real concurrency defects in the system and avoids **false positives, false negatives, and flakiness caused by tests contaminating each other**.
