# Container Reuse, Startup Speed, and Residual State Risks

## 1. The Problem: Faster Runs, but Are Results Still Trustworthy?

An integration test suite can use **Testcontainers** to launch real PostgreSQL, Kafka, Redis, or HTTP dependencies in containers. That lets tests verify SQL, transactions, message delivery, serialization, and connection settings instead of only checking mocks. However, if every test method recreates the entire stack, startup time can exceed assertion execution time many times over.

To run faster, teams naturally want **container reuse**. That makes sense, yet introduces a hazard: data rows, topics, consumer offsets, files, caches, connection pools, or retry tasks left over from an earlier test may persist. When that happens, a test suite can pass because it leans on leftover data, fail depending on execution order, or break exclusively in CI.

In the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, we learn integration test design to verify real interactions across APIs, services, databases, messaging, and external dependencies. Hands-on tools include **JUnit 5**, **Spring TestContext**, **Testcontainers**, fixtures, transactions, and data isolation to build stable CI suites. This lesson in the **Testcontainers** chapter addresses three questions:

1. At **which lifecycle** are containers started and stopped, and what kind of reuse does that represent?
2. Where is time actually spent, and can it be reduced without altering test semantics?
3. When sharing infrastructure, how do you prove **each test observes only its own data and side effects**?

After this lesson, you will be able to design suitable container lifecycle tiers, read and write matching JUnit/Spring configurations, measure cold/warm startup times, choose isolation strategies for databases/Kafka/HTTP stubs, and decide when to use or avoid reusable containers in development and CI.

**Guiding principle:** **reusing infrastructure does not mean reusing business data**. Reuse is valuable only when every test case remains independent, repeatable, and able to catch real bugs.

## 2. Running Example: From HTTP to PostgreSQL and Kafka

Suppose an Order application handles this flow:

1. Client sends `POST /orders`.
2. Order Service writes a `PENDING` order and an outbox event in the same PostgreSQL transaction.
3. Outbox publisher sends `order.created` to Kafka.
4. Consumer receives the event and calls Inventory HTTP API to reserve stock.
5. Outcome is persisted in the database; the order ultimately transitions to `CONFIRMED` or `REJECTED`.

```mermaid
flowchart LR
    J["JUnit 5 + Spring TestContext"] --> APP["Order API / Service"]
    APP --> DB[("PostgreSQL Testcontainer")]
    APP --> PUB["Outbox publisher"]
    PUB --> K[("Kafka Testcontainer")]
    K --> CON["Reservation consumer"]
    CON --> INV["Inventory HTTP stub"]
    CON --> DB
```

A suite might consist of:

- `OrderRepositoryIT`: tests JPA mappings and unique constraints on PostgreSQL.
- `OrderTransactionIT`: tests order and outbox committing or rolling back together.
- `CreateOrderHttpIT`: sends real HTTP to Spring Boot and reads committed state.
- `OrderCreatedConsumerIT`: tests Kafka listener, retries, and duplicate event handling.
- `OrderReservationFlowIT`: tests the flow API → database/outbox → Kafka → Inventory stub.

Not every class needs to start Kafka or the entire Spring application. Nor should you reuse a database just to shave off a few seconds when a test is meant to prove migrations run cleanly on a brand-new database.

## 3. Five Speedup Mechanisms Often Mistakenly Labeled “Reuse”

| Mechanism | What is actually kept alive? | Common scope | Primary risk |
| --- | --- | --- | --- |
| **Docker image cache** | Downloaded image layers | Multiple containers, multiple runs while Docker daemon retains cache | Tag mutates; different runner lacks cache |
| **Per-class container** | One container serving multiple methods | One JUnit test class | DB/topics/queues retain state between methods |
| **Per-JVM singleton container** | One container serving multiple classes | One test JVM/worker process | Cross-class data sharing; Spring context keeps dead URL if lifecycle mismatches |
| **Spring TestContext cache** | Spring ApplicationContext and singleton beans | Multiple classes with equivalent context config | Beans/caches/proxies/connection pools hold state between tests |
| **Cross-run reusable container** | Live container retained from a prior test JVM | Developer workstation with experimental reuse enabled | Yesterday's state, stale migrations, orphaned data, hard to guarantee clean CI |

These mechanisms **do not replace one another**. For example, image caching only cuts image pull time; it does not keep a database running. Conversely, Spring context caching can cut JVM/Spring startup even when classes use separate containers, yet can also cause failures if cached beans still point to a stopped container.

A simple decision rule:

> Share a resource only when you clearly know its **ownership lifecycle**, **data boundaries**, and **termination condition**.

## 4. Container Lifecycles in JUnit 5

Testcontainers includes a JUnit Jupiter extension. Combining `@Testcontainers` with `@Container` lets the extension manage container lifecycles tied to tests.

### 4.1. Container per Method

```java
@Testcontainers
class PerMethodContainerIT {

    @Container
    PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void firstCase() {
        // Container belongs strictly to this method's lifecycle.
    }

    @Test
    void secondCase() {
        // Extension prepares a container for this method.
    }
}
```

With an **instance** field, the container usually starts/stops for every test method. This gives strong isolation at the container level, though repeated startups cost time. It may also clash with `@SpringBootTest` if Spring caches contexts across methods while endpoints/containers change per method: beans initialized with an old URL may not reconfigure automatically.

If a test strictly demands clean state per method or alters infrastructure config, this is worth considering. For typical Spring tests, try per-class containers first.

### 4.2. Container Shared Within One Class

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderRepository orders;
    @Autowired EntityManager entityManager;

    @Test
    void givenNewOrder_whenSavingAndReloading_thenFieldsRemainIntact() {
        String key = "it-" + UUID.randomUUID();
        orders.saveAndFlush(OrderFixtures.pendingOrder(key));
        entityManager.clear();

        Order actual = orders.findByExternalOrderId(key).orElseThrow();
        assertThat(actual.getStatus())
            .isEqualTo(OrderStatus.PENDING);
    }
}
```

A **static** field with `@Container` is started once for the class by the JUnit extension and stopped when the class finishes. `@DataJpaTest` runs tests by default inside a transaction rolled back after each method, making this efficient for repository tests. The code illustrates domain usage; project imports/fixtures/migrations must be provided.

**Boundary to understand correctly:** `saveAndFlush()` executes SQL and helps test mappings/constraints, yet does not prove a transaction committed. `@DataJpaTest` rolls back data in the test transaction; never assume every test sharing a container is automatically isolated, especially when HTTP server threads or Kafka listeners commit in separate transactions.

### 4.3. Singleton Container Across Multiple Classes in One JVM

For suites where many classes share PostgreSQL, you can explicitly launch a singleton container in an infrastructure base class:

```java
public abstract class SharedPostgresITSupport {

    protected static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    static {
        POSTGRES.start();
    }

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }
}

@SpringBootTest
class OrderTransactionIT extends SharedPostgresITSupport {
    // Shares PostgreSQL within the same test JVM.
}
```

This is the **per-JVM singleton container pattern**. The container calls `start()` inside a static initializer and is intentionally not marked `@Container`, preventing the JUnit extension from stopping it after the first class. `@DynamicPropertySource` can be inherited by subclasses in Spring TestContext. Standard containers are normally cleaned up by Testcontainers/JVM lifecycle when the test process exits.

Advantage: avoids repeating PostgreSQL startup across classes in the same JVM. Trade-off: every class must isolate its own data. If the build splits tests across **multiple JVM forks**, each fork gets its own static singleton and can spin up a separate container. This pattern is **not cross-run reusable containers**.

Avoid creating one global singleton for every dependency and forcing all tests onto it. When some tests need only JPA while others need Kafka, separate `PostgresIntegrationSupport` and `KafkaIntegrationSupport`, or tailor suites by need.

### 4.4. Cross-JVM / Cross-Run Reuse

Testcontainers provides a **reusable containers** mechanism intended for local development and described as experimental in many versions. When enabled, eligible containers stay running after one test JVM exits and get reused by subsequent runs. This form of reuse carries the greatest residual-state risk.

It differs from `static @Container` and static singletons. Suite documentation must clearly state which kind is used; the bare word “reuse” easily causes confusion.

## 5. Configuring Reusable Containers: Use Only Deliberately

To test cross-run reuse on a developer workstation, Testcontainers Java supports:

**Step 1 — opt in within developer Testcontainers config** (e.g., `~/.testcontainers.properties`):

```properties
testcontainers.reuse.enable=true
```

**Step 2 — opt in on the container itself:**

```java
PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine")
        .withReuse(true);

postgres.start();
// Use postgres.getJdbcUrl()/getUsername()/getPassword().
// Do not call stop() when keeping the container for re-runs.
```

With this style of reuse, **do not use JUnit's `@Container` lifecycle to auto-stop the container**: the extension stops containers after the test class, contradicting the goal of keeping it alive. Reuse configuration also has conditions/limits depending on Testcontainers version and container module; confirm it actually works rather than assuming `withReuse(true)` in code suffices.

**Do not treat this as a default for CI.** Reusable containers are ill-suited to CI requiring clean data, explicit job lifecycles, and reproducibility on fresh runners; in many versions, this feature is not guaranteed for CI support. Containers kept across runs may bypass standard resource cleanup, leaving developer machines cluttered with processes, ports, and stale data.

A sensible policy:

- **Default:** all CI jobs use lifecycle-managed containers cleaned up after the job; cross-run reuse stays off.
- **Allow local opt-in:** developers understand containers persist and actively reset data or remove containers when schemas/binaries change.
- **Never force teammates to use reuse:** test code must pass on clean machines and clean CI runners.

**Security/operational note:** if reuse keeps a database holding real/sensitive data or long-lived credentials, risks outweigh saved seconds. Use synthetic test data only, restrict access, and manage container stop/removal per machine policy.

## 6. Where Does Startup Time Come From?

One way to break down execution time:

```text
Total suite duration ≈
  runtime prep / image pull
  + container creation and startup
  + waiting for service readiness
  + running migrations, data seeding
  + Spring context initialization
  + test execution / outcome polling
  + cleanup and teardown
```

This is a measurement model, not a fixed additive formula across every CI system. Some steps run in parallel or get amortized across tests; real timings must be measured from pipeline logs.

| Time component | Cold run | Warm run | Optimization direction |
| --- | --- | --- | --- |
| Image pull | Can be large if runner lacks image | Usually smaller if cache hits | Pin versions, cache images/layers appropriately |
| Container start | Boots PostgreSQL/Kafka/process | Skippable with running singleton | Use class/JVM-scoped lifecycles where sensible |
| Readiness | Waits for port/health checks | Still needed for newly started containers | Condition-based wait strategies, avoid fixed sleeps |
| Schema migrations | Creates schema, runs Flyway/Liquibase | Minimal work if DB already migrated | Separate clean-migration tests from functional tests |
| Spring context | Bean wiring, datasource, listeners, server | Can be cached within one JVM | Keep context config consistent |
| Test body | Fixtures, API, Kafka, assertions | Usually unchanged if correct | Reduce wasteful polling; tighten test scope |
| Cleanup | Rollback, data deletes, container stop | Can add overhead | Scoped cleanup, avoid full-DB scans |

### 6.1. Comparable Measurement Practices

Before adopting reuse, record at least:

1. **Cold** run time on an empty or freshly provisioned runner/image cache.
2. **Warm** run time in the same environment with images cached.
3. Container startup counts **by type and by class**.
4. Migration/Spring context initialization time relative to test execution time.
5. Pass/fail results across re-runs and shuffled test ordering.

Avoid imposing an arbitrary universal target like “suite must run under 2 minutes”: apps, CI runners, and dependency counts vary. Establish a baseline for your own suite to find real bottlenecks. If most time goes to Spring context initialization, enabling cross-run reusable containers may deliver far less benefit than the risk it adds.

### 6.2. Benchmarking Pitfalls

- Do not compare a first run that pulled images against a warm run as if reuse were the only variable changed.
- Keep CI config, CPU/RAM, worker count, and image versions identical when comparing.
- Run multiple trials to spot system load noise.
- Track **flaky rate** alongside duration; a faster suite that frequently needs reruns can take more total time.
- Distinguish **single-test** latency from throughput under **parallel execution**.

## 7. Safe Startup-Reduction Techniques Before Cross-Run Reuse

A typically lower-risk optimization order:

| Consideration order | Technique | Benefit | Trade-off |
| --- | --- | --- | --- |
| 1 | Start only dependencies required by each test group | Sharp drop in resources and time | Requires splitting suites along boundaries |
| 2 | Move eligible containers from per-method to per-class | Avoids repeated startups within a class | Requires rollback/cleanup between methods |
| 3 | Use a per-JVM static singleton when many classes share infrastructure | Cuts startups across classes | Stricter class-level isolation needed |
| 4 | Leverage Spring TestContext caching with stable configs | Cuts bean/server initialization | Risk of leaking singleton state |
| 5 | Cache/pin Docker images and tune readiness properly | Cuts pull and wasted wait time | Cache depends on runner |
| 6 | Optimize genuinely slow fixtures/migrations | Trims test setup | Never skip critical migrations |
| 7 | Cross-run reusable containers on dev machines | Can save repeated startups | Harder-to-reproduce state; avoid in CI |

For instance, `OrderRepositoryIT` only needs PostgreSQL and a JPA context. Never launch Kafka, Inventory, and a full web server just because an “everything-included” abstract base class drags them all in.

### 7.1. Never Optimize by Dropping Essential Checks

Do not swap PostgreSQL for H2 just to go faster when the goal is verifying PostgreSQL's SQL dialect, JSONB, constraints, migrations, or real transactions. Do not remove real Kafka brokers from tests checking serialization/topics/consumer groups just because mocks run faster. You can **separate fast unit tests** from **real integration tests**, without blurring boundaries through naming.

Never skip Flyway/Liquibase migrations across all tests thinking auto-generated schemas are enough; at least one integration group must verify the real schema. Likewise, never use `Thread.sleep(5000)` instead of readiness: on slow CI, 5 seconds may not suffice; on fast machines, it wastes 5 seconds.

## 8. Residual State: What Actually Remains When Containers Live Longer?

When a PostgreSQL container outlives a single test, data and configuration inside it persist until cleaned or until the container/volume is removed. With Kafka, topics/offsets/messages can linger and affect later tests; with Spring, connection pools and async tasks hold state outside the container.

| State category | Residual examples | Failure symptoms |
| --- | --- | --- |
| PostgreSQL rows | `orders`, `outbox_events`, `idempotency_keys` | Duplicate keys, wrong row counts, tests reading wrong orders |
| PostgreSQL schema | Migration versions, indexes, triggers, extensions | Tests pass only because yesterday's schema was already there |
| Database sessions | Locks, open transactions, session temp tables | Subsequent tests time out/lock, hard-to-reproduce errors |
| Kafka topics/messages | Unconsumed events, DLQs, retry topics | New consumers process leftover messages |
| Kafka consumer groups | Committed offsets, memberships | Missed expected events, reading from wrong offsets |
| HTTP stubs | Stubs, request journals, scenario state | 503→200 test starts already in “recovered” state |
| Redis/cache | Keys, TTLs, distributed locks | Service skips code paths due to cache hits |
| Files/volumes | Uploaded files, batch outputs, checkpoints | Test succeeds thanks to leftover files |
| Time/job state | Scheduled retries, `next_retry_at`, clock-dependent rows | Cleanup finishes yet background worker recreates rows |
| Spring beans | In-memory maps, circuit breakers, static caches, pools | Order-dependent tests despite a clean DB |

**Critical boundary:** “the database is clean” does not prove Kafka, HTTP stubs, and the application are clean. Isolation must cover **every stateful component** involved in the scenario.

### 8.1. A Common Flaky Example

```text
Test A:
  creates order with externalOrderId = "ORDER-001"
  emits event to Kafka
  waits for HTTP 202 and finishes

Test B:
  looks up order "ORDER-001"
  expects exactly one record

B alone on clean DB: FAIL
B after A on old DB: PASS
Running in parallel: timing-dependent outcome
```

Test B accidentally piggybacks on Test A's fixture; Test A also ended before ensuring the consumer finished processing the event. Reuse simply exposes the flaw sooner; the root cause is that **tests do not own their data and do not wait for contract outcomes**.

## 9. Isolating PostgreSQL When Sharing a Container

No single cleanup strategy suits every test type. Choose based on **transaction boundaries** and **parallelism**:

| Test type | Suitable isolation | What to avoid |
| --- | --- | --- |
| `@DataJpaTest` repository | Default test transaction rollback | Thinking flush equals commit |
| Service transaction test | Service-managed transactions; key/schema cleanup or dedicated DB | Outer test transaction masking real rollback/commit |
| `@SpringBootTest(RANDOM_PORT)` HTTP | Unique IDs; dedicated DB/schema or explicit cleanup | Expecting `@Transactional` on test to roll back HTTP requests |
| Kafka consumer → DB | Unique IDs; clean up once consumer/scheduler is idle | Deleting rows while consumer is still processing |
| Migration test | DB/schema initialized from known prior state | Running against already-migrated DB, producing false-green upgrades |
| Parallel test suites | Per-job or per-suite DB/schema/container | Shared `TRUNCATE` while other classes run |

### 9.1. Rollback for Same-Transaction Tests

`@DataJpaTest` runs inside a test transaction rolled back at method end, allowing PostgreSQL reuse across repository tests. However, `@Transactional` on a JUnit method does not automatically wrap HTTP requests handled on server threads or Kafka consumers on separate threads.

```java
@Test
void givenSavedOrder_whenReloaded_thenStatusIsPending() {
    String key = "it-" + UUID.randomUUID();

    orders.saveAndFlush(OrderFixtures.pendingOrder(key));
    entityManager.clear();

    assertThat(orders.findByExternalOrderId(key))
        .get()
        .extracting(Order::getStatus)
        .isEqualTo(OrderStatus.PENDING);
}
```

This example suits `@DataJpaTest` or a rolled-back test transaction. Calling `clear()` prevents accidentally reading entities from the first-level cache; it does not replace a commit. HTTP tests must query via an independent connection **after the request transaction commits**.

### 9.2. Unique IDs and Scoped Cleanup

```java
String externalId = "it-order-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
String operationKey = "reserve:" + externalId;
```

In real applications, determine **cleanup order** and related foreign keys. For instance, delete retry logs/outbox rows by `orderId`, then delete that test's order—only after publishers/consumers are no longer active. Check real FKs/cascades; never blindly run `TRUNCATE ... CASCADE` on a database shared concurrently.

When multiple suites or threads share one database, **unique data keys only partition queries**. They do not protect against a test executing unconditional `DELETE FROM orders`, whole-table `TRUNCATE`, schema mutations, or background workers scanning all pending rows. Those cases call for separate schemas/databases/containers or disabling parallelism for that test group.

### 9.3. Separate Databases/Schemas Inside the Same PostgreSQL Container

A compromise between startup speed and isolation is running **one PostgreSQL process** while creating **separate databases or schemas** per suite. Depending on the app:

- Separate databases give independent namespaces and migration histories, fitting apps configured via per-suite connection strings.
- Separate schemas require setting `search_path`/default schema consistently across ORMs, migrations, and all connections.
- Shared components outside the database (Kafka, Redis, HTTP stubs) must still be isolated separately.

Do not claim absolute isolation via separate schemas if the app uses shared database roles, global extensions, tables outside the schema, or background workers scanning across namespaces. Verify which resources are actually touched.

## 10. Isolating Kafka and Messaging When Brokers Are Shared

Kafka is a classic case where broker reuse and test data reuse are easily conflated:

- **Topics** retain events that may not disappear when a test method ends.
- **Consumer groups** store offsets; reusing `group.id` can cause new tests to skip events.
- If a new consumer uses `auto.offset.reset=latest`, it may miss events published before partition assignment completed.
- If it uses `earliest`, it may reprocess stale events from earlier tests.
- Retry topics and dead-letter topics also carry state, not only the main topic.

### 10.1. Designing Keys and Namespaces

Common approaches:

| Test level | Isolation method | Limitations |
| --- | --- | --- |
| Producer test | Dedicated test topic or unique message keys/event IDs; dedicated consumer | Must observe subscription/assignment and offsets |
| Consumer test | Dedicated consumer group, unique event IDs, dedicated/cleaned DB | New groups may read old messages on a shared topic |
| Parallel full-flow | Dedicated topic/consumer group/database per suite where config allows | Topic/admin overhead and cleanup |
| Replay/idempotency test | Intentionally emit duplicate event ID, verify business effect | Never rely on “broker never redelivers” |

Example topic or group names embedding a suite/run key:

```java
String suiteId = UUID.randomUUID().toString().replace("-", "");
String topic = "orders-it-" + suiteId;
String groupId = "reservation-it-" + suiteId;
```

This code **only generates names**. The application must actually use the injected topic and group; producers/consumers must bind to them, create topics before publishing, and wait for consumer assignment. Kafka has topic/partition limits and overhead; do not create a brand-new topic per method in huge suites without a cleanup strategy.

When sharing a topic, ensure test consumers process only relevant records rather than a production listener automatically absorbing all events. For listeners with side effects, some tests are simpler to isolate in a dedicated broker/container.

### 10.2. Do Not Assert Only “Message Sent”

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(loadCommittedOrderStatus(orderId))
            .isEqualTo(OrderStatus.CONFIRMED)
    );
```

This verifies the consumer's **final business outcome** (illustrative helper). Never use `Thread.sleep(2000)` hoping Kafka finishes in time. On failure, record `eventId`, topic, group, offset if known, DB status, and retry details to tell whether the message stalled or data was wrong.

## 11. HTTP Stubs, Redis, Filesystems, and Schedulers Also Need Resetting

Even when databases/containers are sensibly shared, tests can still flake due to non-DB state:

| Dependency | Leftover state | Mitigation |
| --- | --- | --- |
| WireMock/MockWebServer | Request journal, stub mappings, scenario state | Reset before/after tests, or dedicated server per test group |
| Redis | Sessions, cache keys, locks, rate-limit counters | Test-scoped key prefixes, dedicated DB instance, or conditional cleanup |
| Object storage (e.g., S3 emulator) | Buckets, objects, versions, metadata | Dedicated prefix/bucket, cleanup after async jobs finish |
| Filesystem/volumes | Uploaded files, temp reports, checkpoints | Temporary directories or per-suite mounts |
| In-memory caches | Static maps, Spring singleton caches, local Caffeine | Explicit clear or separate contexts |
| Retry schedulers | Pending jobs, timers, `next_retry_at` | Pause/wait for idle, drain or delete jobs by key |
| HTTP connection pools | Socket/endpoint state, circuit breaker state | Same lifecycle as context and dependency; avoid dead URLs |

**Special WireMock scenario trap:** one test configures `503` for the first two calls and `200` on the third; the next test sharing that WireMock server can start already in the `recovered` state. That second test passes yet never proves retry logic. When reusing HTTP stubs, reset both scenario state **and** request journals per test, and control parallelism.

**Background-task trap:** if a retry worker is still running when teardown begins, it can mutate rows after cleanup or hit a stopped stub. Wait for workflow completion, pause/stop schedulers via test controls, or use disposable environments; never just `DELETE` DB rows and exit the method.

## 12. Spring TestContext Cache and Container Lifecycle: A Subtle Failure

Spring TestContext can cache `ApplicationContext` across test classes with matching configurations. That improves performance, yet Spring beans (such as `DataSource` or HTTP clients) may have been initialized with **the first class's container address**.

```mermaid
sequenceDiagram
    participant A as TestClass A
    participant CTX as Cached Spring Context
    participant DB1 as PostgreSQL A
    participant B as TestClass B
    participant DB2 as PostgreSQL B
    A->>DB1: start (mapped port P1)
    A->>CTX: create DataSource with P1
    A->>DB1: JUnit extension stops after class
    B->>DB2: start (mapped port P2)
    B->>CTX: reuses context/DataSource P1
    CTX--xDB1: Connection refused
```

This happens when `static @Container` belongs to individual classes that share a cached Spring context after the earlier class's container stopped. Dynamic properties do not automatically rebuild beans inside an already cached context.

**Two consistent solutions:**

1. **A singleton container living at least as long as the cached context** shared across classes; isolate data/bean state per test.
2. **Separate containers per class with separate corresponding contexts**, when infrastructure cannot be shared safely. Differentiate context config or use `@DirtiesContext` where genuinely needed, accepting startup cost.

Never try to fix this by raising connection timeouts. A connection pool pointing at a stopped container cannot be cured by waiting longer.

### 12.1. Container Reuse Does Not Imply Spring Context Reuse

Even if PostgreSQL remains alive from a prior run, Spring Boot still loads a fresh context in a new test JVM. Conversely, a cached Spring context within one JVM does not mean the database is clean. These are two independent mechanisms to measure and design separately.

### 12.2. Controlling Singleton Configuration

With `@ServiceConnection` (in supported Spring Boot/Testcontainers versions) or `@DynamicPropertySource`, always resolve endpoints/credentials from the live container instance. Never hardcode mapped ports or persist previous-run URLs into static config files. If a shared singleton changes image, database name, or environment variables, ensure Spring creates a matching context for the updated config.

## 13. Optimizing and Isolating Parallel Test Runs

Increasing parallelism speeds up suites, yet sharing containers is safe only when **cases do not contend for shared state**:

| Shared resource | Safe to run in parallel when | Separate/serialize when |
| --- | --- | --- |
| PostgreSQL process | Each test has unique keys/schema/DB, no global truncates | Tests alter schemas, truncate tables, assume global sequences |
| Kafka broker | Topics/groups or event scopes are properly isolated | Shared whole-topic consumers trigger side effects |
| WireMock server | Stubs/requests clearly scoped and no mid-flight global resets | Tests rely on scenario states/global resets |
| Spring context | Singleton beans thread-safe, config stable | Tests mutate static state, circuit breakers, global proxy/SSL |
| Retry worker | Jobs tagged per test and cleaned up at the right time | Worker scans all pending rows or shared queues |

Do not enable `@Execution(CONCURRENT)` or parallel CI flags merely because the container can handle concurrent connections. Audit data/side effects first. A `givenDuplicateOrderId...` test deliberately triggering a unique key must use its own duplicate ID, never accidentally colliding with another test writing `ORDER-1`.

If a suite has not yet proven isolation, reducing parallelism for groups sharing a broker/database is often more reliable. The distinction between “container handles load” and “tests are independent” should be explicit in code reviews.

## 14. CI Design: Optimizing Within Clean-Runner Boundaries

A pipeline can split tests by cost and objective:

```mermaid
flowchart TD
    A["Unit tests + static checks"] --> B["Repository/service IT with PostgreSQL"]
    B --> C["API + DB / messaging IT"]
    C --> D["Full-flow IT (DB + Kafka + HTTP stub)"]
    D --> E["Test reports + artifacts + quality gate"]
```

Independent groups can run in parallel when isolated; the diagram shows escalating verification tiers rather than forcing every job to run sequentially.

**Recommended CI policy:**

- Use standard containers whose lifecycles are managed by the test job/Testcontainers; never depend on containers left running by previous jobs.
- Allow Docker image caching where runners support it, while ensuring results remain valid on an empty cache.
- Pin image versions and align library versions; avoid drifting tags.
- Use `getHost()`, `getMappedPort()`, `getJdbcUrl()`, and `getBootstrapServers()` instead of fixed host ports.
- Wait for meaningful readiness (services, migrations, topics/consumers) with bounded timeouts.
- Use real PostgreSQL/Kafka for boundaries needing proof, combined with HTTP stubs for external dependencies where suitable.
- Do not disable Testcontainers' default cleanup just for speed; leftover resources pollute runners and raise risk.
- Preserve reports, container logs, context/connection info, and correlation IDs on failure.

### 14.1. Cold Runners Are Part of Reliability

Running tests on clean runners surfaces hidden dependencies: leftover schemas from prior runs, lingering topics, forgotten local containers, certificates, or environment variables present only on a laptop. If a suite passes only while a developer's reusable PostgreSQL is running, that suite lacks a reproducible environment setup.

### 14.2. Never Treat “Green Rerun” as Proof of Stability

If CI fails on the first run and passes on rerun, check:

- Was service readiness confused with an open port?
- Did a cached context use an old container's port?
- Were leftover events/consumer offsets or retry tasks present from an earlier test?
- Did cleanup delete data actively used by another test?
- Did network, DNS, registry pulls, or resource limits cause a real error?

Whole-suite retries can help track transient incidents, yet never replace fixing flakiness root causes. Measure both **first-run pass rate** and total time including reruns.

## 15. Decision Table: When Should You Reuse?

| Context | Suitable option | Reason |
| --- | --- | --- |
| Single repository class with rolled-back tests | `static @Container` PostgreSQL | Starts once/class, rolls back per method |
| Multiple classes in one JVM, same schema/config | Singleton PostgreSQL + per-class isolation | Saves startups while keeping lifecycle aligned with cached context |
| Migration tests from an empty database | Fresh database/schema, possibly fresh container | Avoids passing against an already-migrated schema |
| Tests mutating global Redis/cache/Kafka topics | Dedicated instance/namespace or strict cleanup | Reuse easily leaks state |
| HTTP timeout/retry tests with stateful stubs | Dedicated stub or isolated reset, avoid reckless parallelism | Scenario/request journals affect other tests |
| Ephemeral CI prioritizing reproducibility | Standard containers; image cache if available | Clean state, explicit teardown |
| Developer iterating repeatedly on one test suite | Local opt-in reusable container with explicit resets | Helpful speed, developer manages state |
| Full-flow suite needing many dependencies | Per-suite shared fixtures with isolated IDs/topics/DBs | Avoids unnecessary restarts while testing real flows |

If **speed gains are smaller than the cost of investigating flakes or cleaning environments**, do not increase reuse. Accepting a few extra startup seconds is worthwhile to verify business changes on clean state.

## 16. Diagnostic Workflow for Reuse-Related Flaky Tests

When tests fail only in combined runs or after reuse, investigate in order:

1. **Identify active reuse forms:** image cache, static `@Container`, per-JVM singleton, Spring context cache, or cross-run `withReuse(true)`.
2. **Compare initial test state:** DB rows/schemas, Kafka topics/groups/offsets, WireMock scenarios, Redis keys, pending jobs.
3. **Cross-check endpoint lifecycles:** which containers started/stopped; which URLs and mapped ports cached contexts/DataSources hold.
4. **Run tests in a clean environment:** compare differences against running on a retained container.
5. **Run with shuffled order** for tests with shared state and test concurrency where policy allows.
6. **Fix isolation or lifecycle**, then re-measure duration and stability rates.

### Scenario A: “Passes Alone, Fails in Suite”

Cause may be an earlier test calling `TRUNCATE` or advancing a WireMock scenario state. Inspect initial data/stubs and cleanup code instead of immediately increasing timeouts.

### Scenario B: “Second Class Reports Connection Refused”

Check whether a cached `DataSource` holds the mapped port of the first class's container already stopped by the JUnit extension. Switch to a singleton outliving the cached context or separate contexts.

### Scenario C: “Passes Locally, Clean CI Fails Missing Tables”

Local reusable PostgreSQL already had migrations applied. Clean CI schemas expose unregistered migrations. Ensure migrations run on empty databases, check migration ordering, and write a dedicated migration integration test.

### Scenario D: “Kafka Test Drops Events Intermittently”

Consumer subscribed after the event was published or used stale group offsets; not always a broker bug. Wait for subscription/assignment, choose proper group/topic/reset policies, and verify outcomes via final state.

### Scenario E: “Using Singleton Yet Suite Is Still Slow”

Count JVM forks to see if each fork spawns a separate container; measure Spring context startup, migrations, and fixtures. The bottleneck may not be container start at all. Disabling cleanup or adding reuse will not solve the real bottleneck.

## 17. Practical Exercises

### 17.1. Experiment with Three Comparable Configurations

For the same group of 10 repository tests and 3 API integration tests, organize:

1. **Option A:** PostgreSQL instance `@Container`, one container per method.
2. **Option B:** PostgreSQL `static @Container`, one container per class.
3. **Option C:** PostgreSQL static singleton started once per test JVM, data isolated per class.

Keep assertions/schemas and PostgreSQL image identical. Measure cold/warm times, container start counts, total duration, and pass rate across re-runs. Explain why A/B/C are not equivalent to cross-run reusable containers.

### 17.2. Exercise: Hunting Residual State

Create two HTTP → Order Service → PostgreSQL/Outbox → Kafka tests:

- Test 1 creates an order with a unique external ID, waits for consumer completion, and verifies final state.
- Test 2 creates a different order, asserting only data belonging to its own ID and unaffected by old events.

Next, deliberately omit cleanup or reuse a shared `externalOrderId` to observe failures. Restore isolation using unique IDs, appropriate topics/groups or databases/schemas, while ensuring no retry workers remain active during teardown.

### 17.3. Exercise: Verifying Context Caching

Create two test classes with identical Spring configurations, each having its own `static @Container`. Examine what happens when a cached `DataSource` retains a stopped container's endpoint; try replacing it with a long-lived PostgreSQL singleton or separating Spring contexts. Observe container IDs and ports per class to explain why some combinations work while others fail.

### Self-Check Questions

1. What are the differences among Docker image cache, `static @Container`, singleton containers, and `withReuse(true)`?
2. Why are reusable containers unsuitable as a default in CI?
3. What data does `@DataJpaTest` roll back, and why does that fail to clean up orders committed by an HTTP request?
4. What state can a single Kafka broker retain even when `orders` in PostgreSQL is clean?
5. Why can a cached Spring context fail to connect even when a new test class starts a fresh PostgreSQL container?
6. If a suite saves 20 seconds yet frequently requires reruns due to data leaks, how would you measure and decide?
7. When should you separate databases/schemas instead of only generating unique `UUID`s?
8. Why must migration tests run against a database that does not yet have the schema under test?

## 18. Checklist Before Accepting Container Reuse

- [ ] Identified exact **reuse scope**: method, class, JVM, Spring context, or cross-run.
- [ ] JUnit lifecycle config does not stop containers before contexts/beans using them finish.
- [ ] `withReuse(true)` is not enabled by default in CI; local workstations have a procedure to clean retained containers.
- [ ] Images/versions are pinned; tests are verified in environments without image/container caches.
- [ ] Measured image pull, start, readiness, migrations, Spring context, test body, and teardown durations.
- [ ] Fixtures have unique business keys; tests never depend on data from earlier runs.
- [ ] Rollback is used only within transaction boundaries it actually controls.
- [ ] HTTP/Kafka listeners, retry workers, and background tasks finish or are isolated before cleanup.
- [ ] PostgreSQL schemas/databases, Kafka topics/groups, HTTP stub scenarios, and caches have clear isolation strategies.
- [ ] Parallelism does not allow one test to delete/reset another test's resources.
- [ ] Spring context cache and dynamic connection properties have compatible lifecycles.
- [ ] Assertions read committed data and use bounded conditional waits for async flows.
- [ ] CI logs identify container ID/port, image, correlation ID, and dependency state on failure.
- [ ] Decisions to increase reuse are backed by **measured timings and stability**, not just a hunch of speed.

## 19. Summary

**Container reuse is a test architecture choice, not merely a speed toggle.** Per-class containers, per-JVM singletons, image caches, Spring context caches, and cross-run reusable containers address different costs while introducing distinct forms of residual state. Measure bottlenecks first, use the smallest container lifecycle that still meets objectives, isolate databases/messages/stubs/schedulers per case, and verify execution on clean CI runners. When you preserve the separation between **reused infrastructure** and **per-test data**, integration suites built with JUnit, Spring TestContext, and Testcontainers can be both fast and reliable.
