# Evidence-Based Optimization of Context, Fixtures, and Startup Time

## Learning Objectives

A Spring Boot project has 420 integration tests. When run class by class, most finish in seconds; running the full suite takes over 12 minutes. The team adds `@DirtiesContext` after every class out of fear of state contamination, spawns a fresh PostgreSQL Testcontainer per method, and re-seeds the same large dataset in every test. Pipeline time grows to 25 minutes. Someone then drops real migrations, switches to H2, and shares one global database to "speed things up"; the suite runs fast yet no longer verifies production semantics.

The lesson **Evidence-Based Optimization of Context, Fixtures, and Startup Time** belongs to the **Diagnostics and Maintenance** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module teaches integration test design verifying real interactions across API, service, database, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to create stable CI suites.

The goal is not optimizing by deleting needed dependencies, but identifying **where time is actually spent**, sharing resources with safe lifecycles, building small deterministic fixtures, and re-measuring to prove improvement.

After this lesson, you can:

1. Separate build, JVM fork, container startup, Spring context refresh, migration, fixture setup, test body, and teardown durations.
2. Understand the Spring TestContext cache, context keys, and causes of cache misses.
3. Choose `@SpringBootTest`, test slices, and minimal context configurations matching the boundary.
4. Manage lifecycle relationships between Spring `ApplicationContext` and PostgreSQL/Kafka Testcontainers.
5. Use `@DirtiesContext` only when justified instead of turning it into default cleanup.
6. Design concise, readable fixtures that commit when needed and clean up accurately.
7. Pick appropriate builders, factories, or SQL fixtures without building an overly complex fixture framework.
8. Distinguish test transaction rollback from real HTTP/async worker transactions.
9. Isolate mutable singletons, schedulers, clocks, executors, database rows, and broker topics.
10. Measure cold start/warm start, context cache hits/misses, and startup phases.
11. Use Spring `ApplicationStartup`, JFR, logs, and build reports to locate bottlenecks.
12. Tune Gradle test forks, context reuse, and container lifecycles while preserving authenticity.
13. Establish CI baselines to detect gradual suite slowdowns, flakiness, and resource leaks.
14. Propose data-backed changes verified on the same before/after workload.

## 1. Startup Time Is Not a Single Number

When an integration test runs, "startup time" spans multiple phases:

~~~mermaid
flowchart TD
    A["CI checkout + dependency resolution"] --> B["Gradle configuration and compilation"]
    B --> C["Fork test JVM"]
    C --> D["Start Testcontainers"]
    D --> E["Wait for dependency readiness"]
    E --> F["Create Spring ApplicationContext"]
    F --> G["Run migrations and initialize pools"]
    G --> H["Create fixture"]
    H --> I["Execute test"]
    I --> J["Await async work and cleanup"]
    J --> K["Generate reports and stop resources"]
~~~

| Phase | Typical Cost | Diagnostic Question |
| --- | --- | --- |
| Dependency resolution | Downloads, metadata, transforms | Cache hit or re-downloading? |
| Gradle configuration/compile | Plugins, compilation, annotation processing | Which task dominates runtime? |
| Test JVM fork | JVM startup, class loading | Are there too many forks? |
| Container startup | Image pull, create/start, readiness | Cold image or unready service? |
| Spring context refresh | Bean creation, scanning, proxies | Which context is heavy? |
| Migration/schema setup | Flyway/Liquibase, indexes, seeds | Are migrations/fixtures repeating? |
| Connection/client initialization | Hikari, HTTP clients, Kafka producers | Cold connections or timeouts? |
| Fixture setup | Inserting graphs, files, messages | Are fixtures overly broad? |
| Test body | Business operations/assertions | How long does real business logic take? |
| Teardown | Draining workers, resetting fixtures, closing | Are workers/connections lingering? |
| Reporting | XML, HTML, coverage, artifact compression | Does reporting add heavy overhead? |

**Do not naively sum measurements:** containers and Gradle tasks may run concurrently; context refresh may initialize clients simultaneously; a connection may open lazily during the first test. Measure the actual timeline and distinguish job wall-clock elapsed time from total CPU time across processes.

### Cold Start vs Warm Start

- **Cold start:** JVM, contexts, containers, images, or caches are not yet initialized or cached.
- **Warm start:** dependency artifacts, Docker images, JVM classes, or Spring contexts are already reused.
- **Steady-state test:** the test body executing after startup and fixtures complete.

Never compare one cold run against one warm run and claim an optimization. Reports must record run type, runner, JDK, Docker/image versions, fork counts, and cache state.

## 2. Measure a Baseline Before Changing Anything

Pick a representative workload and run it multiple times under comparable conditions. Collect minimum metrics:

| Metric | Definition | Purpose |
| --- | --- | --- |
| Build duration | Checkout/configuration/compile/tasks | Total pipeline overhead |
| Test JVM startup | Process start to test engine ready | Fork/classloading cost |
| Container startup | Start call to readiness | Docker/image/service cost |
| Context refresh duration | Spring context creation to refresh complete | Context cost |
| Context cache hit/miss | Context reuse within the same JVM | Configuration reuse efficiency |
| Migration duration | Schema creation/update | DB initialization cost |
| Fixture duration | Seed/cleanup per test or class | Data setup cost |
| Test body duration | Execution excluding setup/teardown where measurable | Business/test cost |
| Teardown duration | Drain workers, cleanup, context/container close | Cleanup cost |
| Failure/flaky rate | First-attempt failures and retry outcomes | Did speed cost reliability? |

### Baselines Require Metadata

Record:

- Git revision and test suite selector.
- JDK, Gradle, Spring Boot, and Testcontainers versions.
- Runner CPU/RAM, Docker version, and image cache state.
- Parallel forks, Gradle workers, and CI job concurrency.
- Number of Spring contexts created, cache hits/misses.
- Number of containers started, image pull/start durations.
- Test count, skipped count, failures, and retries.
- Environment variables affecting profiles/feature flags, **without logging secret values**.

### Measure the Same Thing Before and After

For example, if the goal is cutting Spring context refresh time, compare context refresh durations and number of contexts created. Looking only at total pipeline time lets a slow Docker image pull hide real context improvements.

**Never take a single run as a baseline.** Run multiple trials and inspect medians/percentiles or ranges; on shared CI runners, keep enough metadata to recognize environmental noise.

## 3. How Does the Spring TestContext Cache Work?

The Spring TestContext Framework can reuse an `ApplicationContext` across test classes when their context configurations match. The cache lives inside the test JVM process; when the next test class asks for the same cache key and the context remains valid, Spring returns the existing context.

A context cache key is shaped by configuration elements typically including:

- `@ContextConfiguration` locations/classes and context loader.
- `@SpringBootTest` properties, web environment, and application configuration.
- Active profiles.
- `@TestPropertySource` locations/properties.
- Context initializers and parent contexts.
- Context customizers, including test-specific bean overrides/mocks and dynamic property customizers.
- Other configuration elements included in the cache key by the TestContext framework.

**Consequence:** two classes with the same base `@SpringBootTest` yet differing by one profile, property, or mock configuration create two contexts. Changing one property solely for one test can fragment cache reuse.

### Cache Sharing Scope Is Per Process

- Two classes running in the **same test JVM process** can reuse contexts with matching keys.
- Two separate Gradle forks do not share an in-memory static TestContext cache.
- Two CI jobs or shards do not share an in-memory cache.
- When a context is marked dirty, closed, or evicted from cache, the next use recreates it.
- The cache is a runtime optimization; it is not storage for database fixtures or business state.

### Enabling Cache Statistics

Increase the cache logger level:

~~~properties
logging.level.org.springframework.test.context.cache=DEBUG
~~~

Logs typically show cache hits/misses, context counts, and eviction statistics. Configure logging per your Spring TestContext version and inspect counts per **individual test JVM**. When running multiple forks, distinguish log streams across processes.

Spring's TestContext cache has a default size limit (commonly 32 contexts in modern versions), configurable via `spring.test.context.cache.maxSize`. Raise the limit only when evidence shows active eviction and sufficient RAM exists; oversized caches retain more contexts, containers, and pools longer.

## 4. Context Cache Misses: Find Causes Instead of Guessing

Small differences produce distinct cache keys:

~~~java
@SpringBootTest
@ActiveProfiles("integration")
class OrderRepositoryIT { }

@SpringBootTest
@ActiveProfiles({"integration", "wiremock"})
class OrderApiIT { }
~~~

These two classes have different profiles and should not be expected to share a cache entry.

Common causes:

| Cause | Effect | Remedy |
| --- | --- | --- |
| Different properties declared per class | Fragmented cache keys | Standardize shared test properties |
| Different active profiles | Multiple contexts | Use distinct profiles only for real differences |
| Varying `@MockBean`/bean overrides | Distinct context customizers | Reduce unnecessary context-level overrides |
| Inconsistent test config classes | Different context keys | Use shared `@TestConfiguration` |
| Frequent `@DirtiesContext` | Context evicted from cache | Identify which state is actually dirty |
| Different `@DynamicPropertySource` methods/configs | Distinct customizers/keys | Centralize container property wiring |
| Different parent contexts/initializers | Cache misses | Standardize configuration |
| Too many JVM forks | Cache lives per fork | Reduce forks when context startup is the bottleneck |

### Do Not Merge Contexts by Dropping Needed Configuration

Suppose two tests use different profiles because one needs the scheduler enabled and the other needs it disabled. Merging them purely to raise cache hits can let background schedulers interfere unexpectedly. Keep separate contexts for genuinely distinct behaviors and maintain strict state isolation.

### Investigation Steps

1. Set cache logging to `DEBUG`.
2. Run a representative set of classes in the same process.
3. Count context creations, cache hits, and misses.
4. Diff configuration annotations and properties across classes.
5. Identify which contexts are expensive and why their keys differ.
6. Standardize configuration only where behavior and lifecycle genuinely align.
7. Rerun the exact same selection and compare context counts, refresh durations, and memory.

## 5. Do Not Use `@DirtiesContext` as Default Cleanup

`@DirtiesContext` marks the Spring `ApplicationContext` as modified/unfit for reuse; Spring closes and removes the context per lifecycle mode and creates a fresh one when next needed.

Use it when:

- A test mutates singleton bean state that cannot be reset safely.
- A bean/context was closed or mutated irreversibly.
- A test intentionally alters runtime context configuration.
- An integration scenario tests lifecycle/shutdown and leaves the context unusable.

Do not use it merely because:

- A test inserts a few rows in PostgreSQL.
- A test adds a WireMock stub that can be reset after quiescence.
- A test changes a property inside a test-owned object.
- A test uses a clock or fault gate that can be reset.
- You want to be "sure every test is clean" without proving a state leak.

### Cost of `@DirtiesContext`

Every evicted context can tear down beans, close connection pools, stop embedded servers, and trigger container/client shutdowns—forcing the next class to rebuild everything. If a context refresh takes 8–20 seconds and classes apply `@DirtiesContext`, the suite pays that cost repeatedly.

### Replace with Owner-Scoped Cleanup

- Delete exact fixture rows by unique IDs.
- Reset mock servers after requests/workers finish.
- Release barriers and await worker quiescence.
- Reset mutable clocks or test probes.
- Clean up dedicated topic/bucket namespaces.
- Let Spring manage singleton bean and connection pool lifecycles.
- Dirty the context only when the context itself cannot be restored.

`@DirtiesContext` does not roll back committed database writes, stop external out-of-process workers, or automatically clear message brokers or object storage.

## 6. Choose Test Slices Instead of Full `@SpringBootTest` for Narrow Boundaries

`@SpringBootTest` builds a broad `ApplicationContext`, scanning and loading many auto-configurations and beans. When a test verifies only MVC binding or a JPA repository, a slice cuts startup time and improves fault localization.

| Annotation/Pattern | Scope | Use When |
| --- | --- | --- |
| Plain JUnit | No Spring | Pure logic/policies |
| `@WebMvcTest` | MVC slice | Controllers, validation, converters, imported filters |
| `@JsonTest` | JSON mapping slice | Serialization/deserialization |
| `@DataJpaTest` | JPA/repository slice | Entity mapping, queries, persistence |
| `@JdbcTest` | JDBC slice | SQL/`JdbcTemplate` |
| `@RestClientTest` | HTTP client slice | Client request/response mapping |
| `@SpringBootTest` | Broad/full app context | Multi-layer wiring, real HTTP server, async integration |

### MVC Slice Example

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerTest {
    @Autowired MockMvc mvc;

    @MockitoBean
    OrderApplicationService service;

    // Verify HTTP mapping, validation, and error responses.
}
~~~

`@MockitoBean` depends on your Spring Framework version; older projects may use `@MockBean` from Spring Boot Test. Test slices do not automatically test SQL or Kafka; external boundaries are typically mocked or configured per slice.

### JPA Slice Example with PostgreSQL

~~~java
@DataJpaTest
@Testcontainers
class OrderRepositoryIT {
    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrderRepository repository;

    // Verify queries and mappings against real PostgreSQL.
}
~~~

`@DataJpaTest` usually creates a test-managed transaction that rolls back after each method. That works well for synchronous queries/repositories, yet fails when another thread's worker needs committed fixtures. When real migrations are required, verify test configuration so Flyway/Liquibase runs rather than being bypassed by slice auto-config.

### Slices Are Not Shortcuts to Skip Important Behavior

If a bug lives in filter ordering, security chains, custom Jackson modules, or bean wiring, import/configure those pieces in the slice or keep a small `RANDOM_PORT`/`@SpringBootTest` test. Choose slices based on **the real contract**, not solely startup speed.

## 7. Standardize Test Configuration So Caching Helps

You can compose an annotation for tests sharing an identical baseline:

~~~java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@SpringBootTest
@ActiveProfiles("integration")
@TestPropertySource(properties = {
    "app.jobs.scheduler.enabled=false",
    "spring.task.scheduling.enabled=false"
})
public @interface IntegrationTestContext {
}
~~~

This is an example; imports, profiles, and properties must match your application. Never stuff settings into a shared annotation if only a subset of tests need them.

### Organizing Configuration

- One shared integration profile for common beans/configs.
- Stable test properties; avoid random values per class.
- Use `@TestConfiguration` for sensibly shared test-specific beans.
- Separate contexts for scheduler/async/real-HTTP tests with different lifecycles.
- Avoid adding distinct mock beans per class unless the test requires mocking that boundary.
- Do not bundle every Testcontainers service into the default context when most tests need only PostgreSQL.

### Dynamic Properties and Caching

`@DynamicPropertySource` registers values from containers/ports. When containers differ per class, contexts may need to stay separate; when sharing a single container owner, align container lifetime with context cache lifetime. Never force context reuse when a dynamic endpoint changed or the backing service stopped.

## 8. Measure Spring Startup Instead of Only Total Test Time

Spring provides the `ApplicationStartup` abstraction to record `ApplicationContext` startup steps. In Spring Boot, `BufferingApplicationStartup` captures the startup timeline.

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class Application {
    public static void main(String[] args) {
        SpringApplication app =
            new SpringApplication(Application.class);

        app.setApplicationStartup(
            new BufferingApplicationStartup(2048));

        app.run(args);
    }
}
~~~

This example attaches the recorder at the **application entry point**. For tests creating contexts directly, configure the appropriate `SpringApplication`/context customizer rather than assuming `main()` is always invoked. Buffers have bounded capacity; steps exceeding capacity may be dropped.

### Startup Endpoint

Spring Boot Actuator exposes a `startup` endpoint to inspect buffered steps when enabled/exposed with an appropriate `ApplicationStartup`. Expose this endpoint only in controlled test/diagnostic profiles; never expose sensitive endpoints publicly in production without security policies.

### Reading the Timeline

Look for expensive steps such as:

- Component scanning and bean instantiation.
- Auto-configuration condition evaluation.
- Hibernate/JPA metadata and entity manager initialization.
- Flyway/Liquibase migrations.
- Kafka producer/consumer factories.
- HTTP client/TLS/connection initialization.
- Embedded web server startup.
- Custom bean initializers performing synchronous network or file I/O.

A slow startup step is a **clue**, not automatically the root cause; combine with logs/JFR to trace the exact bean or code path.

## 9. Using JFR to Find JVM and Bean Initialization Costs

Java Flight Recorder (JFR) captures JVM events such as class loading, allocations, GC, thread scheduling, locks, and runtime behavior. It helps when context startup is slow and Spring logs show only which beans were created without revealing where the JVM spent CPU or blocked.

Enable recording for a test JVM with a JVM argument:

~~~text
-XX:StartFlightRecording=filename=build/diagnostics/test-startup.jfr,settings=profile,dumponexit=true
~~~

In Gradle, configure it temporarily on the integration test task:

~~~kotlin
tasks.named<Test>("integrationTest") {
    jvmArgs(
        "-XX:StartFlightRecording=" +
        "filename=build/diagnostics/integration-test.jfr," +
        "settings=profile,dumponexit=true"
    )
}
~~~

This example applies to a single test JVM. With multiple forks, each process may write its own file or overwrite the shared path; generate unique paths per worker/process and clean up after analysis. Do not leave heavy profiling enabled on every PR without measuring overhead.

| Event/Group | Symptom | Investigation Direction |
| --- | --- | --- |
| Class loading | Heavy classloading during context refresh | Trim unneeded auto-configs/component scans |
| Allocation | Large object allocations during fixture seeding | Shrink fixtures, avoid repeated graph building |
| GC pauses | Pauses during startup/tests | Inspect heap/retained objects and parallelism |
| Thread park/block | Threads waiting on locks/network/queues | Inspect bean init and external I/O |
| Socket I/O | Startup making network calls | Avoid external calls inside bean constructors |
| File I/O | Reading many resources/configs | Inspect schema/fixture/resource scanning |
| Monitor/locks | Thread contention | Inspect static singletons/initialization locks |

JFR is **runtime evidence**; it does not point a finger saying "bean X is wrong." Combine it with Spring startup steps, thread dumps, and logs to isolate the path.

### Avoid Network I/O in Bean Constructors

A bean calling a remote HTTP health endpoint inside its constructor makes every context startup depend on network latency and timeouts. Prefer lazy/explicit initialization or lifecycle-bound health checks with finite timeouts and contract fallbacks. In integration tests, use WireMock/local dependencies when verifying that behavior.

## 10. Testcontainers Lifecycles Must Match Spring Context Lifecycles

A frequent failure mode:

1. Test class A declares a static `@Container` PostgreSQL.
2. Spring `ApplicationContext` is created with a datasource pointing to container A.
3. Testcontainers' JUnit extension stops the container after class A.
4. Spring TestContext cache retains the `ApplicationContext`.
5. Test class B matches A's cache key and reuses the cached context, whose datasource now points to a stopped container.

Class B fails with `connection refused` even though the test method itself is sound.

~~~java
@Testcontainers
class OrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

Static container fields are normally scoped to class lifecycle; instance fields to method lifecycle. Yet **the Spring context cache has its own lifecycle**. Never assume containers stop in lockstep with Spring context eviction.

Safe options:

- Keep container and context scoped to the same class without reusing contexts after container stop.
- Use a suite-scoped container with an explicit owner outliving all contexts using it.
- Let Spring manage the container bean where Spring Boot/Testcontainers integration supports it.
- Use `@DirtiesContext` deliberately if a class stops a container whose cached context must be evicted.
- Never call `stop()` on a shared container inside `@AfterEach`.

**Do not optimize by stopping early:** keeping a container alive longer saves startup overhead, provided data, schemas, and namespaces stay isolated across tests. Reusing a process/container never means reusing fixtures.

## 11. Spring-Managed Testcontainers: Aligning Ownership with the Context

Spring Boot supports service connections for Testcontainers. In supported versions, declare the container as a bean in test configuration so its lifecycle binds to the `ApplicationContext`:

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class DatabaseContainerConfiguration {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>(
            "postgres:16-alpine");
    }
}
~~~

Test classes import the configuration:

~~~java
@SpringBootTest
@Import(DatabaseContainerConfiguration.class)
class OrderWorkflowIT {
    // Inject repositories/services.
}
~~~

When the container bean belongs to the context, Spring manages its lifecycle alongside the context. This prevents reusing a context after a JUnit class extension stopped its container out-of-band. Verify your Spring Boot/Testcontainers versions, packages, and APIs, and never mix two owners for the same container.

Trade-offs:

- Lifecycle matches context, easing context cache reuse.
- Connection details are supplied automatically via `@ServiceConnection`.
- Context shutdown closes the container cleanly with the bean lifecycle.
- Different context keys spin up separate containers, increasing container count.
- Cache eviction shuts down the associated container too.
- Monitor runner resources if many contexts create dedicated containers.

Not every suite needs one container per context. Choose scope based on data isolation and measured startup costs.

## 12. `@ServiceConnection` or `@DynamicPropertySource`?

Both wire container connection details, suited to different cases.

### `@ServiceConnection`

Use when Spring Boot provides a `ConnectionDetailsFactory` for that container/service type, such as PostgreSQL:

~~~java
@Container
@ServiceConnection
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");
~~~

Advantages include minimal boilerplate as Spring Boot recognizes the service type and populates connection details for auto-configuration.

### `@DynamicPropertySource`

Use for custom property mappings, multiple endpoints, or framework versions without service connection support:

~~~java
@Testcontainers
@SpringBootTest
class OrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username",
            postgres::getUsername);
        registry.add(
            "spring.datasource.password",
            postgres::getPassword);
    }
}
~~~

### Choose for Readability and Lifecycle Safety

- Use `@ServiceConnection` when the service type is supported and conventions fit.
- Use `@DynamicPropertySource` for custom property keys, multiple endpoints, or special configurations.
- Keep methods/properties consistent so contexts can reuse caches when sharing the same container.
- Never register a stopped container's endpoint into a cached context.
- Never hardcode mapped ports; Testcontainers allocates dynamic ports.

## 13. Migrations and Schema Startup: Measure Separately, Do Not Skip Real Migrations

Migrations can dominate DB test startup time. Yet if production uses PostgreSQL with schemas managed by Flyway/Liquibase, skipping migrations in integration tests degrades verification fidelity.

| Test | Schema Setup | Goal |
| --- | --- | --- |
| Repository mapping test | Exact schema version, real migrations or controlled equivalent schema fixture | Query/entity mapping |
| Migration integration test | Run migration chain from supported states | Upgrade paths, constraints, indexes |
| Fresh database smoke | Empty DB + migrations from start | Deployment bootstrap |
| Data migration test | Legacy data snapshot + migrations | Data preservation and compatibility |
| Migration performance test | Representative dataset, measured environment | Startup/deployment duration |

### Never Replace Migrations with Hand-Rolled Schemas Unverified

A simplified `schema.sql` often omits indexes, constraints, triggers, extensions, or production defaults. If you use a schema snapshot to speed up selected tests, keep a **migration verification suite** running real migrations and comparing schema contracts per policy.

### Measuring Flyway/Liquibase

- Record migration duration per database/container.
- Separate cold databases from already-migrated schemas.
- Identify which migrations build large indexes or backfill data.
- Avoid seeding huge datasets before every test method.
- Use dedicated schemas/databases where strong isolation is needed.
- Never disable validation/checksums just to finish faster.

If migrations run once per container/context initialization, spinning up a new container per method forces migrations to repeat hundreds of times. Measure migration frequency and lifecycles before choosing container scope.

## 14. Good Fixtures: Small, Deterministic, and Expressive

A fixture is the data/objects needed to establish initial test state. A good fixture:

- Contains only data needed by the behavior under test.
- Uses deterministic or per-test unique IDs and timestamps.
- Expresses intent through variable and helper names.
- Has zero dependence on test execution order.
- Holds no global state or hard-to-reproduce random values.
- Commits explicitly when other workers or HTTP server threads must read it.
- Cleans up by owner after all async work settles.

### Oversized Fixtures Slow Tests Down and Obscure Intent

~~~java
// Unclear: helper creates 5 customers, 20 orders,
// 50 line items, and 8 payment methods for every test.
var scenario = hugeDefaultScenario();
~~~

~~~java
// Clearer: creates only the data required by the behavior.
var customer = customerFixture.activeCustomer();
var order = orderFixture.awaitingPayment(customer.id());
~~~

Factories can supply valid defaults, yet each test should override attributes **relevant to its assertions**. Never generate data "just in case" that the test ignores.

### Fixtures Must Satisfy Real Database Constraints

When production enforces foreign keys, unique indexes, check constraints, or enum constraints, fixtures should traverse the same schema/migrations. Invalid test data may pass in H2 yet fail on PostgreSQL.

## 15. Builders, Factories, and Object Mothers: Choose Just Enough Abstraction

Common patterns:

| Pattern | Best For | Risk |
| --- | --- | --- |
| Test Data Builder | Objects with many fields where tests customize a few | Verbose builders duplicating domain logic |
| Factory | Valid entities/aggregates from explicit parameters | Hidden defaults masking test premises |
| Object Mother | Widely reused named scenarios | Too many "magic scenarios" hard to customize |
| SQL fixture script | Seeding complex relational graphs | Raw SQL harder to refactor if unmanaged |
| Fixture repository | Creating committed DB fixtures | Can grow into a mini-framework |

### Builder Example

~~~java
final class OrderBuilder {
    private UUID id = UUID.randomUUID();
    private String status = "PENDING";
    private String currency = "VND";
    private BigDecimal total = new BigDecimal("100000");

    static OrderBuilder anOrder() {
        return new OrderBuilder();
    }

    OrderBuilder withId(UUID id) {
        this.id = id;
        return this;
    }

    OrderBuilder withStatus(String status) {
        this.status = status;
        return this;
    }

    OrderBuilder withTotal(BigDecimal total) {
        this.total = total;
        return this;
    }

    Order build() {
        return new Order(id, status, currency, total);
    }
}
~~~

Usage:

~~~java
Order order = OrderBuilder.anOrder()
    .withId(operationId)
    .withStatus("PENDING")
    .withTotal(new BigDecimal("250000"))
    .build();
~~~

Illustrative example; entity constructors and field types depend on your domain. Builders should provide valid defaults and business-named methods rather than a setter for every column mimicking a constructor.

### Do Not Let Factories Hide Test Preconditions

If a test checks exceeding `creditLimit`, set that value visibly inside the test rather than letting an Object Mother bury it. Fixture helpers cut boilerplate, yet must never hide the premise of the assertion.

## 16. SQL Fixtures and `@Sql`

For relational graphs, SQL scripts can be clearer than dozens of repository save calls:

~~~sql
INSERT INTO customers (
    id, status, created_at
) VALUES (
    '00000000-0000-0000-0000-000000000101',
    'ACTIVE',
    TIMESTAMPTZ '2026-01-01 00:00:00+00'
);

INSERT INTO orders (
    id, customer_id, status, total_amount, created_at
) VALUES (
    '00000000-0000-0000-0000-000000000201',
    '00000000-0000-0000-0000-000000000101',
    'PENDING',
    250000,
    TIMESTAMPTZ '2026-01-01 00:00:00+00'
);
~~~

Spring TestContext supports `@Sql` to run scripts before/after tests:

~~~java
@SpringBootTest
@Sql(
    scripts = "/fixtures/order-pending.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD)
class OrderWorkflowIT {
    // Assertions for the seeded order.
}
~~~

The script path must exist in test resources. `@Sql` transaction semantics depend on the test transaction manager and config; verify whether fixtures commit so other worker threads can see them.

### Best Practices for SQL Fixtures

- Keep scripts small and scoped per scenario or feature.
- Use deterministic timestamps when tests check time.
- Use unique IDs; never reuse global IDs across parallel classes.
- Insert in foreign-key order; clean up in reverse dependency order.
- Never hardcode sequence IDs if the app relies on generated identities without resetting sequences safely.
- Run real migrations before fixtures.
- Avoid one giant `data.sql` loaded for every test context.

## 17. Transactional Fixtures vs Committed Setup

`@DataJpaTest` and Spring test-managed transactions usually roll back after each test. That works smoothly for synchronous repository tests, yet fails to simulate commit boundaries when workers run on other threads or connections.

### When Rollback Fixtures Fit

- Tests call repositories directly on the same transaction/thread.
- No background workers or consumers read the fixture.
- Tests verify queries/validation without testing real commits.
- Test transactions do not mask the transaction manager behavior under test.

### When Committed Fixtures Are Needed

- Tests invoke APIs over `RANDOM_PORT`.
- `@Async` workers, schedulers, or Kafka listeners read the data.
- Testing outbox publishing after commit.
- Testing locks or visibility across two transactions.
- Testing full transaction rollbacks and retries.
- Testing pool/connection release after requests.

### Example Seeding a Committed Row via `JdbcTemplate`

~~~java
UUID jobId = UUID.randomUUID();

jdbcTemplate.update(
    """
    INSERT INTO jobs(job_id, status, next_run_at)
    VALUES (?, 'READY', ?)
    """,
    jobId,
    Timestamp.from(clock.instant())
);

// When no outer test-managed transaction wraps the method,
// JDBC completes the transaction per datasource settings.
// Workers can query the row from a separate transaction.
~~~

Never assume `JdbcTemplate.update` always commits independently if the test method sits inside an active Spring transaction. With `@Transactional` on the test, that statement joins the outer transaction. Seed outside any outer transaction, use a dedicated transaction template/fixture helper, or configure `@Sql`/transaction modes appropriately.

### `@Sql` Transaction Mode

`@SqlConfig(transactionMode = SqlConfig.TransactionMode.ISOLATED)` runs SQL scripts in a separate transaction when supported by the transaction manager, allowing fixtures to commit independently in certain setups. Verify exact transaction manager and lifecycle behavior for your framework version; never treat the annotation as proof that workers already see data if an outer transaction or connection still holds locks.

## 18. Fixture Cleanup: Delete Within Scope After Quiescence

Cleanup should never be a full-database `TRUNCATE` after every method when tests may run in parallel.

Rules:

1. Assign each test a unique `testRunId`/`operationId`.
2. Make all related rows queryable/deletable by fixture ID or namespace.
3. Wait for all workers, futures, and consumer attempts to finish before deleting.
4. Delete in foreign-key dependency order or via designed cascades.
5. Delete external objects/messages by exact key/ID.
6. Close test-owned resources; never close Spring singleton pools.
7. If cleanup fails, fail the test and preserve diagnostics; never swallow exceptions.
8. Keep cleanup idempotent so retries/teardown never damage other tests' data.

### Fixture Scopes

| Scope | Example | Cleanup |
| --- | --- | --- |
| Method | One order/job | After method, after quiescence |
| Class | Dedicated topic/bucket per class | After class, after consumer drain |
| Suite | Shared PostgreSQL container/schema | Suite owner cleans schema or database |
| CI job | Container network/test namespace | Job teardown |
| Process | Spring context cache | Spring context lifecycle |

`TRUNCATE ... CASCADE` may make sense on a dedicated database owned by a sequential test class/suite, yet is dangerous on shared DBs or parallel runs. Never wipe global data merely because the current test wants a clean slate.

## 19. Mutable Singleton Beans Are a Common Source of Test Contamination

A Spring `ApplicationContext` typically holds singleton beans shared across test methods and classes when cached. That saves startup time while turning mutable state into a contamination vector.

Example:

~~~java
@Component
class TestAwareCounter {
    private int count;

    void increment() {
        count++;
    }

    int value() {
        return count;
    }
}
~~~

If this bean is a production singleton, it needs thread safety per app requirements. If created solely in tests to count calls, reset its state per fixture/test scope. Never let values from test A affect assertions in test B.

Commonly forgotten mutable state includes advanced mutable `Clock`s, WireMock stubs, static test probes, singleton fake caches, ticking schedulers, active executors, metrics registries, Kafka offsets, `ThreadLocal` tenant/security contexts, and JVM-wide environment/property mutations.

### How to Handle It

1. Prefer test-owned objects over mutable singletons.
2. When a bean must be a singleton, expose an explicit reset method called safely in the lifecycle.
3. Wait for background tasks to reach quiescence before resetting.
4. Never reset a global collector while other tests are still running.
5. Namespace records and metrics by test ID.
6. When state cannot be reset safely, split contexts or serialize tests; use `@DirtiesContext` only when truly needed.

Resetting a bean while a worker still uses it causes elusive races. Teardown must block new work, await active work, and only then reset state.

## 20. Parallel Execution: Context Reuse Does Not Mean Test Isolation

Parallel execution speeds up suites, yet tests may contend over `ApplicationContext`/singleton beans, Hikari pools, PostgreSQL schemas, Kafka topics/consumer groups, WireMock servers, static containers, and mutable probes.

### Distinguishing Parallelism Levels

| Level | Example | Risk |
| --- | --- | --- |
| Methods within a class | JUnit parallel method execution | Shared test instance/resources |
| Classes within a JVM | JUnit parallel classes | Shared Spring context/cache |
| JVM forks in a Gradle task | `maxParallelForks` | Separate context cache per fork, Docker contention |
| CI jobs/shards | Multiple runners | Shared external services/namespaces |
| Multiple repositories/modules | Monorepo pipeline | Docker/DB/registry capacity |

### Enable Parallelism Only with Proven Isolation

A test with a unique `orderId` can still collide on a singleton `Clock` or reset a shared WireMock server. Unique database IDs eliminate one class of collisions, not all shared state.

Use JUnit resource locks to serialize genuinely global resources when needed:

~~~java
@ResourceLock(
    value = "shared-wiremock",
    mode = ResourceAccessMode.READ_WRITE)
class SharedWireMockIntegrationIT {
    // Mutates one shared server and its request journal.
}
~~~

`@ResourceLock` is JUnit Jupiter's coordination mechanism; every test touching that resource must declare the exact same lock name. A test omitting the lock can still race. Where feasible, give each test its own server/container or namespace to minimize serialization.

### Measuring Parallelism

Run the same test selection with 1, 2, and 4 workers; measure wall-clock duration, CPU saturation, peak memory/GC, contexts/containers count, DB active/waiting connections, failure/flake rate, Docker image pulls/restarts, and resource pressure.

If 4 workers run slower than 2 workers or increase flakiness, higher concurrency is not an optimization.

## 21. Fixture Setup Must Avoid N+1 Writes and Repeated Graph Creation

Fixture setup can exceed test-body time when every test builds a huge relational graph via dozens of repository calls.

### Measure Before Changing Seeding

- Count SQL statements and setup duration.
- Separate ORM flush time from database execution time.
- Check whether every test truly needs the whole graph.
- Inspect transaction/batching behavior; never assume `saveAll` emits a single SQL statement.
- Check whether `@BeforeEach` builds fixtures that some tests never use.

### Ways to Cut Setup Cost

- Create minimal fixtures per scenario.
- Use batch inserts or SQL scripts where appropriate.
- Reuse immutable reference data in an isolated schema when isolation is clear.
- Seed class-level data once when all methods only read and never mutate it.
- Use per-test rows for mutated data.
- Separate expensive reference datasets from transactional entities.
- Never share mutable rows just to save an insert.

A reference table like country/currency codes can be loaded once into a test-owned database and treated as read-only—provided no test updates or deletes those rows. Keep a separate suite starting from an empty DB to test migration and reference-data loading.

## 22. First Requests Can Be Slow Even After Context Refresh Finishes

Spring context refresh does not initialize every component eagerly. Several components initialize lazily or connect on the first request:

- Hikari pool opening physical connections on demand.
- Cold HTTP client DNS/TLS/connection pools.
- Hibernate query plan/metadata/cache warm-up.
- Lazy Jackson serializers/deserializers.
- Kafka producers opening network connections on the first send.
- Ongoing classloading and JIT compilation after context refresh.

Therefore, measure container readiness, Spring context refresh, first request/query, and warm steady-state requests separately.

Do not label first-request latency as "context startup" once refresh completed. Cold-start latency tests should target the cold path explicitly; functional tests generally verify outcomes rather than asserting millisecond budgets.

### Warm-Up Can Mask Defects

A warm-up request primes connection pools, caches, and serializers before assertions run. If the goal is testing first-request behavior or cold-start SLOs, warm-up invalidates the scenario. Warm up only when measuring steady state, and document explicitly what was warmed.

## 23. Lazy Initialization: Cuts Startup While Shifting Failure Timing

`spring.main.lazy-initialization=true` defers creating many beans until first use. This can shrink context refresh time at a trade-off:

- Bean wiring errors appear only on the first request touching that bean.
- Tests that never touch a bean never verify its wiring.
- Startup readiness may report healthy while dependencies remain uninitialized.
- First-request latency rises due to on-demand bean/client initialization.
- Beans with initialization side effects run on the first request thread rather than at startup.

### When to Consider It?

- Huge applications with many beans rarely needed in a test slice.
- Measured startup profiles show bean init is the bottleneck and lazy semantics fit deployment.
- Smoke tests explicitly exercise critical beans to catch wiring errors.
- Health/readiness contracts never declare ready before critical dependencies are ready.

Never enable lazy initialization globally just to speed up `@SpringBootTest` if it hides wiring or initialization failures that production would hit.

## 24. Reducing Context Counts Without Breaking Scope

A suite may spawn many contexts because each class declares custom annotations or properties. Before consolidating:

1. Group classes sharing the same application configuration.
2. Compare profiles, properties, imports, mocks, and dynamic property sources.
3. Identify contexts with differing scheduler, embedded server, or external client lifecycles.
4. Standardize configuration where behavior aligns.
5. Keep separate contexts for genuinely distinct lifecycles/behaviors.
6. Re-measure cache hits/misses and refresh durations after changes.

### Shared Test Configuration

A shared `@TestConfiguration` can group common helpers such as test clock factories, fixture helpers, or mock server configs. Avoid importing a monolithic config into every context when only one test group needs it.

### Raising Context Cache Size Does Not Cure Every Cache Miss

Increasing `spring.test.context.cache.maxSize` helps only when many distinct valid contexts are needed concurrently and face LRU eviction. It does nothing if every class computes a unique key or every Gradle fork keeps its own cache. Larger caches also increase memory usage and keep pools/containers alive longer.

## 25. Gradle Forks vs Context Cache: Finding the Balance

`maxParallelForks` spawns multiple test worker JVMs. Each JVM keeps its own Spring TestContext cache, so adding forks can rebuild the same `ApplicationContext` multiple times.

Example:

- 1 fork: one context reused across 80 compatible classes.
- 4 forks: each process may construct the same context once, or multiple times depending on test distribution.
- 8 forks: lowers queue time while amplifying Docker/DB/heap pressure and duplicate context startups.

### Settings to Measure

~~~kotlin
tasks.named<Test>("integrationTest") {
    maxParallelForks = 1
    forkEvery = 0
}
~~~

This is an illustrative baseline; `forkEvery = 0` keeps worker processes alive per default Gradle semantics. Never hardcode 1 fork for every project. Test 1–2 forks first, measuring total runtime, memory, and flake rates before tuning further.

### `forkEvery`

A small `forkEvery` restarts the JVM after N test classes. That can mitigate uncontrolled memory leaks in test code at the cost of wiping the context cache and repeating startups. Treat it as temporary isolation for a proven process leak while fixing the underlying leak.

### Do Not Confuse Gradle Parallel Tasks with Test Worker Forks

`org.gradle.parallel` runs independent project tasks in parallel; `maxParallelForks` controls test worker processes within a single `Test` task. Both multiply load on the runner. Budget concurrency at the workflow level so modules do not collectively overload Docker and databases.

## 26. Optimize in Order of Highest Proven Cost

A sensible sequence:

1. **Measure phases:** build, fork, container, context, migrations, fixtures, body, teardown.
2. **Eliminate context cache misses:** standardize equivalent configs, inspect profiles/properties/mocks.
3. **Pick the right slice:** replace full contexts with MVC/JPA/JSON slices where boundaries allow.
4. **Fix container lifecycles:** eliminate unintended repeated container start/stop; align owners with contexts.
5. **Shrink fixtures:** seed only required graphs; use committed setup where cross-thread reads occur.
6. **Reduce fixture SQL round trips:** batch or use SQL scripts while preserving real constraints.
7. **Reduce fork duplication:** tune `maxParallelForks`/`forkEvery` against cache reuse and resources.
8. **Optimize migrations:** measure individual migrations without dropping migration verification.
9. **Trim unnecessary lazy/network init:** only after measuring bean startup costs.
10. **Trim reporting/artifact overhead:** retain needed evidence while bounding output size.

### Before/After Comparison

| Metric | Before | After | Retention Criterion |
| --- | --- | --- | --- |
| Context creations | Measured | Re-measured | Reduced when configs genuinely match |
| Context cache hit ratio | Measured | Re-measured | Increased without state leaks |
| Container starts | Measured | Re-measured | Reduced while preserving isolation |
| Fixture setup p95 | Measured | Re-measured | Reduced with valid DB state |
| Suite wall-clock | Multiple runs | Multiple runs | Consistently faster |
| Flaky/failure rate | Baseline | Monitored | Zero increase |
| Peak memory/DB connections | Baseline | Monitored | Within runner capacity |

Reject any optimization that drops critical test coverage, raises flakiness, leaks shared mutable state, or passes against a schema unlike production.

## 27. Measuring Individual Phases Inside a Test Harness Instead of One Stopwatch

A test harness can time phases with a monotonic clock:

~~~java
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.Supplier;

final class PhaseTimer {
    private final Map<String, Duration> durations =
        new LinkedHashMap<>();

    <T> T measure(String phase, Supplier<T> action) {
        long started = System.nanoTime();
        try {
            return action.get();
        } finally {
            durations.put(
                phase,
                Duration.ofNanos(
                    System.nanoTime() - started));
        }
    }

    void measure(String phase, Runnable action) {
        measure(phase, () -> {
            action.run();
            return null;
        });
    }

    Map<String, Duration> snapshot() {
        return Map.copyOf(durations);
    }
}
~~~

Usage:

~~~java
PhaseTimer timer = new PhaseTimer();

var fixture = timer.measure(
    "fixture-seed",
    () -> fixtureFactory.createOrder());

var result = timer.measure(
    "application-operation",
    () -> orderService.place(fixture.orderId()));

timer.measure(
    "assertion",
    () -> assertOrderCommitted(fixture.orderId()));

log.info("test.phase.duration {}", timer.snapshot());
~~~

This is an **illustrative test utility**. For async operations, timing the method call measures submission time rather than worker completion. To measure async duration, place the start mark inside submission/worker and completion after committed state, using the same monotonic source/process for differences. Never use `Instant.now()` to measure elapsed durations.

### Place Markers at Exact Boundaries

- Container: before start → readiness success.
- Context: context creation requested → refresh complete.
- Migration: migration callback start → finish.
- Fixture: seed start → commit complete.
- Async: task accepted → terminal state committed.
- Teardown: stop accepting new work → all workers quiescent and resources released.

A `@BeforeAll` timer cannot separate container startup from context creation if extensions ran both beforehand. Instrument lifecycle owners or read framework logs/`StartupStep`s for finer detail.

## 28. Diagnostic Workflow for a Slow Integration Suite

Follow a repeatable process:

1. **Pick a representative suite:** fixed test selector, runner, JDK, image tags, and fork count.
2. **Capture multi-run baseline:** total wall-clock, p50/p95, failure/flake rates, and resource usage.
3. **Enable cache statistics:** count context creations, hits, misses, and evictions per test JVM.
4. **Isolate container costs:** image pull, startup, and readiness per dependency.
5. **Measure context refresh:** inspect Spring startup steps/JFR for expensive beans and auto-configs.
6. **Measure migrations:** record durations and execution counts; verify migrations do not repeat needlessly.
7. **Measure fixtures:** setup, commit, and cleanup per class and method.
8. **Measure first requests:** separate lazy connection/client init from context refresh.
9. **Measure teardown:** workers, consumers, connection pools, and container stops.
10. **Propose one small change:** e.g., standardize shared properties or trim unused fixture graphs.
11. **Rerun the exact selection:** verify the targeted metric moved.
12. **Run regression suites:** confirm migrations, transactions, async flows, and isolation still hold.

### Change One Root-Cause Group at a Time

Switching to H2, disabling migrations, raising cache size, enabling lazy init, and adding forks simultaneously may slash total time while leaving you blind as to which change helped and where test fidelity broke. Change one group, re-measure, and keep only explainable improvements.

## 29. Using CI Trends to Catch Gradual Suite Slowdowns

Pipelines can track metrics across commits/runs:

| Metric | Trend to Track | Investigation Trigger |
| --- | --- | --- |
| Total integration duration | p50/p95 per branch | Steady climb across runs |
| Context refresh count/time | Context count and durations | Sudden spike in context count |
| Cache hit/miss/eviction | Hit ratio per JVM | Rising misses/evictions |
| Container startup/readiness | By image/service | Jump in pull/start time |
| Migration duration | By schema version | New migration adds startup cost |
| Fixture setup p95 | By suite/scenario | Bloated datasets or round trips |
| Teardown duration | By worker/container | Lingering tasks or connections |
| Peak memory/CPU | By runner | OOM/GC/CPU saturation |
| Flaky/retry rate | By test ID | Rising first-attempt failures |
| Test count/selection | By task/shard | Accidental duplicate or missing execution |

### Do Not Set Thresholds from a Single Run

Shared runners exhibit noise. Alert when p95 climbs meaningfully across a window of runs or breaches an agreed budget, then inspect commit, selection, and runner changes. Thresholds must catch real regressions without paging on minor jitter.

### Store Comparable Baselines

Attach metadata alongside metrics: commit, JDK, Gradle, Spring/Testcontainers versions, Docker image tags, runner class, fork/worker counts, and cache states. Never compare runs using different PostgreSQL images or test counts as equivalent workloads.

## 30. Configuring Shared Testcontainers Lifecycles: Choose by Owner

Common patterns exist, with no universal best choice across all suites.

### Per-Class Container

~~~java
@Testcontainers
@SpringBootTest
class OrderRepositoryIT {
    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

Pros: clear class-level lifecycle isolation, independent tests, easy solo runs. Cons: many classes start/stop many containers and risk context cache/lifecycle mismatches when contexts are reused.

### Spring-Managed Container Bean

~~~java
@TestConfiguration(proxyBeanMethods = false)
class SharedPostgresTestConfiguration {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>(
            "postgres:16-alpine");
    }
}
~~~

When imported into a shared context, the container bean follows the context's lifecycle. This curbs repeated startups, while distinct contexts still create separate containers and data must remain isolated across classes.

### Suite-Level Singleton Container

Some teams start a static singleton container once under a suite owner. This can be fast provided:

- One clear owner starts and stops it.
- The container outlives every Spring context referencing it.
- Individual classes never stop it in `@AfterAll` while other classes reuse contexts.
- Tests use unique schemas/IDs and scoped cleanup.
- Shutdown runs cleanly when the test JVM exits.
- Container state is never treated as a cached result.

Never mix multiple lifecycle owners on one container. Pick a pattern based on context caching, isolation, and measured startup costs.

## 31. Example Fixture Helper with Committed Setup and Precise Cleanup

A small helper can manage fixture IDs and namespace-scoped cleanup:

~~~java
import java.time.Clock;
import java.sql.Timestamp;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderFixtureFactory {
    private final JdbcTemplate jdbc;
    private final Clock clock;

    OrderFixtureFactory(JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    UUID createPendingOrder(UUID customerId) {
        UUID orderId = UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO orders(
                id, customer_id, status, created_at)
            VALUES (?, ?, 'PENDING', ?)
            """,
            orderId,
            customerId,
            Timestamp.from(clock.instant()));

        return orderId;
    }

    void deleteOrder(UUID orderId) {
        jdbc.update(
            "DELETE FROM orders WHERE id = ?",
            orderId);
    }
}
~~~

This is an illustrative fixture helper. If `orders` has child rows, outbox entries, or audit records, delete in dependency order or invoke a schema-aware cleanup operation. Understand its transaction semantics: if called from a test method with an outer transaction, the row remains uncommitted to workers.

### Using It in an Async Test

~~~java
UUID orderId = fixtureFactory.createPendingOrder(customerId);

try {
    Future<?> task = dispatcher.submit(orderId);

    task.get(10, TimeUnit.SECONDS);

    await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
            assertThat(orderRepository.status(orderId))
                .isEqualTo("PROCESSED"));

} finally {
    dispatcher.preventFurtherAttempts(orderId);
    dispatcher.awaitQuiescence(orderId, Duration.ofSeconds(5));
    fixtureFactory.deleteOrder(orderId);
}
~~~

`preventFurtherAttempts` and `awaitQuiescence` are **test/application harness APIs you implement**, not built into the JDK. In practice, teardown must confirm the task reached terminal state with zero pending retries or consumer writes. If quiescence fails, fail the test and retain diagnostics rather than deleting rows underneath a running worker.

## 32. Symptom and Investigation Matrix

| Symptom | Evidence to Inspect | Action |
| --- | --- | --- |
| Every class starts a Spring context | Cache misses/creation count | Compare profiles, properties, imports, mocks |
| High cache hits yet suite remains slow | Fixtures, migrations, test bodies, teardown | Measure phases outside context refresh |
| Fast context yet slow first request | Hikari/HTTP/Kafka lazy init | Measure cold requests separately, check connection setup |
| PostgreSQL restarts per method | Container lifecycle/extension scope | Align class/suite/context owner |
| Class B connection refused after A | Context cache reuse after container stop | Synchronize container/context lifecycles |
| Frequent context evictions | Cache size, heap, key count | Reduce key fragmentation; raise cache size only with spare RAM |
| Heavy `@DirtiesContext` usage | Logs/annotations and refresh counts | Replace with owner cleanup/resets if context is recoverable |
| High fixture setup p95 | SQL counts, batching, row graphs | Shrink fixtures; batch/script where appropriate |
| Worker misses fixture | Transaction visibility/commit | Seed committed rows outside outer test transaction |
| Parallel tests fail randomly | Shared IDs, singletons, topics, mock resets | Namespace, resource locks, or serialize |
| `@Async` tests slow or hanging | Executor queues, Futures, pool waits | Await terminal state, check thread/pool budgets |
| Migrations run repeatedly | Flyway/Liquibase logs, DB counts | Eliminate unneeded container/schema recreations |
| High Docker CPU/RAM | Container count, GC, OOM/exit codes | Cap parallelism and shards |
| Suite faster yet SQL bugs escape | Fake DBs/bypassed schemas | Restore PostgreSQL migration integration |
| Long teardowns | In-flight workers/consumers/connections | Fix lifecycles and bounded draining |
| CI differs from local | Runner class, Docker/caches, fork counts | Standardize env metadata; compare equivalent workloads |

### Diagnose with One Question at a Time

- **Many context creations?** Inspect cache keys and forks.
- **Few context creations yet slow?** Inspect `ApplicationStartup` and JFR.
- **Many container starts?** Inspect lifecycle owners and scopes.
- **Slow setup?** Inspect fixture and migration SQL.
- **Slow body?** Inspect dependency waits, pools, queries, retries.
- **Slow teardown?** Inspect outstanding work and resource owners.

Never start by raising timeouts or cache sizes before identifying which phase holds the bottleneck.

## 33. Optimizations That Look Good Yet Undermine Reliability

| Optimization | Problem | Safe Alternative |
| --- | --- | --- |
| Swap PostgreSQL for H2 | Different SQL, locks, JSONB, indexes, sequences | Use H2 only for DB-agnostic logic; keep PostgreSQL integration |
| Disable Flyway/Liquibase | Skips real migration checks | Keep migration suite; measure and optimize setup |
| One global DB for all tests | Data/transaction contamination | Shared container with isolated namespaces/schemas/IDs |
| `@DirtiesContext` on every class | Repeated context refreshes | Clean up fixtures/bean state by owner |
| Unlimited cache size | Excess memory/context retention | Base on eviction metrics and heap evidence |
| Max out `maxParallelForks` | Exploding JVMs/contexts/containers/connections | Benchmark against runner capacity |
| Global lazy initialization | Delays wiring failures | Keep smoke checks on critical beans/readiness |
| Warm up before every test | Hides cold-start behavior | Warm only when measuring steady state |
| Disable schedulers everywhere | Untested scheduler wiring | Keep scheduler-specific integration tests |
| Rollback transactions for async tests | Workers miss uncommitted fixtures | Seed committed data |
| Reuse mutable fixtures | Order-dependent tests | Immutable reference data + per-test mutable rows |
| Truncate whole schema per method | Breaks parallel tests | Exact ID cleanup or isolated schemas |
| `forkEvery = 1` | Continuous JVM/context restarts | Use only for proven process leaks |
| Cache test results | Skips tests against current runtime deps | Cache build dependencies/compile artifacts |
| Skip container readiness waits | Races against unready services | Use health/wait strategies |
| Swallow cleanup exceptions | Hides worker/resource leaks | Fail test and preserve diagnostics |

**Good optimization preserves test fidelity.** Cutting runtime by dropping checks on migrations, transactions, commit visibility, broker delivery, or external adapters changes test scope rather than optimizing.

## 34. Practice Exercise: Shortening a Spring Integration Suite Without Dropping Boundaries

**Context:** Order & Notification Service has 300 integration tests. PR builds take 14 minutes. Every class creates a `@SpringBootTest` context, PostgreSQL container, migrations, and a fixture graph spanning customer, order, payments, invoices, and notifications. Many tests check only repository queries while still booting Kafka listeners, schedulers, and HTTP clients.

Steps:

1. Run the fixed selection 3–5 times; record wall-clock times, runner/JDK/Docker/image versions, and fork counts.
2. Enable `org.springframework.test.context.cache=DEBUG`; count contexts created, cache hits/misses, and evictions.
3. Group classes by profiles, properties, imports, mock overrides, and dynamic properties; locate key fragmentation.
4. Identify tests needing only MVC/JPA/JSON/HTTP adapter slices; migrate a small batch to slices.
5. Keep PostgreSQL Testcontainers for SQL/migration/transaction tests; never swap in H2 for speed.
6. Measure container startup/readiness and migrations; check whether new containers spawn per method/class unintentionally.
7. Align container ownership with the Spring context cache; test per-class vs Spring-managed containers on a representative slice.
8. Measure fixture setup; strip unused fields/rows and avoid huge graphs inside `@BeforeEach`.
9. Introduce Test Data Builders or SQL fixtures for complex relations while keeping assertion premises visible in tests.
10. Move async tests needing committed fixtures out of outer `@Transactional`; verify workers read rows from separate transactions.
11. Replace whole-table cleanup with exact IDs/namespaces; await worker quiescence before deleting.
12. Run JFR/`StartupStep` on the heaviest context; pinpoint costly bean initializers, classloading, GC, or network I/O.
13. Benchmark `maxParallelForks` at 1, 2, and 4; compare total runtime, peak memory, contexts/containers, and flake rates.
14. Isolate a scheduler-enabled context if needed, disabling schedulers where unrelated.
15. Rerun the exact selection and compare context refreshes, fixture p95, container starts, and total wall-clock.
16. Run full migration, transaction, outbox/Kafka, HTTP adapter, and async regression suites.
17. Run repeated/parallel CI campaigns confirming zero stale fixtures, premature container stops, or mutable singleton leaks.
18. Publish a before/after report with trade-offs: startup time, memory, test counts, boundary coverage, and flake rates.

**Completion criteria:** Faster suite on an equivalent workload, owner-aligned context/container lifecycles, small deterministic fixtures, async workers reading committed data, real migrations/DB semantics still verified, and zero rise in flakiness or dropped critical integration boundaries.

## 35. Pre-Review Checklist for Optimization Changes

| Question | Expected Evidence |
| --- | --- |
| Measured multi-run baseline on comparable workload? | Run metadata + p50/p95 |
| Separated build/fork/container/context/migration/fixture/body/teardown? | Phase timings |
| Know context creations and cache hit/miss counts? | TestContext cache logs |
| Know why cache keys differed? | Profiles/properties/imports/mocks diff |
| `@DirtiesContext` not used as default cleanup? | Context lifecycle review |
| Slices selected to match real boundaries? | MVC/JPA/JSON/HTTP test map |
| Critical wiring still covered by full context tests? | Focused/full integration coverage |
| Container lifecycles compatible with context cache? | Owner/start/stop verification |
| No cached context pointing to a stopped container? | Cross-class execution |
| Real migrations still verified? | PostgreSQL migration suite |
| Fixtures small and hold only necessary premises? | Fixture review |
| Test Data Builders do not hide assertion preconditions? | Readable test setup |
| Workers receive committed data? | Cross-transaction visibility test |
| Outer `@Transactional` does not mask commit boundaries? | Transaction design |
| Cleanup scoped by exact IDs/namespace? | Fixture cleanup code |
| Teardown awaits quiescence before deleting? | Worker/consumer probes |
| Mutable singleton state reset/isolated? | Repeated test order |
| Parallel tests own unique resources/locks? | Parallel CI run |
| Context cache sizing backed by eviction data? | Hit/miss/heap metrics |
| Lazy init backed by smoke coverage? | Critical bean readiness |
| First requests separated from context refresh? | Cold/warm measurements |
| JFR/`StartupStep` used for right bottlenecks? | Profile snapshots |
| Gradle forks not duplicating contexts wastefully? | 1/2/4 worker benchmarks |
| Docker/DB/CPU not overloaded? | Runner metrics |
| Optimization preserves migrations/SQL semantics? | Boundary regression tests |
| CI trends compared across identical environments? | Version/runner metadata |
| Flake rate did not increase? | First-run failure trend |
| Test reports and diagnostics remain complete? | JUnit XML and failure evidence |
| Zero secrets in diagnostics? | Sanitized artifacts |
| Reproducible locally with same task/selector as CI? | Developer run instructions |

## 36. Summary

Optimizing Spring integration tests starts by **measuring the right phases**: build, JVM forks, container readiness, context refresh, migrations, fixture setup, test body, and teardown. The Spring TestContext cache reuses only contexts with matching configurations in the same process; cache misses, evictions, excessive forks, and `@DirtiesContext` repeat startup costs. Testcontainers also require lifecycles aligned with contexts so datasources never point to stopped containers.

Keep fixtures small, deterministic, and explicit about test premises. Use builders, factories, or SQL scripts when they genuinely cut boilerplate; seed committed data for HTTP/async/consumer workers; clean up by IDs after worker quiescence. Use slices for narrow boundaries while retaining PostgreSQL migrations, transactions, messaging, and critical full workflows in the integration suite.

**Remember:** shorter runtime is an improvement only when **tests still prove the same behavior**, isolation stays intact, and flakiness does not rise. Measure the baseline, change one cause at a time, rerun the comparable workload, and keep only evidence-backed optimizations.
