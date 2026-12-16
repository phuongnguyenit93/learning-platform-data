# Distinguishing Increasing Worker Count from Increasing Actual Parallelism

## 1. Adding Workers Does Not Automatically Make Integration Tests Run Faster

A test pipeline has 400 integration tests. The team raises the worker count from 2 to 8, expecting runtime to drop to a quarter. Instead, it gets slower: the PostgreSQL connection pool queues up, Docker boots many containers simultaneously, Kafka consumers contend for partitions, tests mutate the same table concurrently, and random failures appear.

The reason is that **configured worker count** is only a limit or the number of executors created. It does not prove that work actually runs simultaneously, that resources suffice for that concurrency, or that tests are isolated enough to run safely in parallel.

In the **Isolation and Parallel Execution** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, the goal is to learn how to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep test suites stable in CI. Consequently, increasing throughput must go hand in hand with preserving system semantics and test independence.

This lesson separates three questions that are frequently conflated:

1. **How many workers are configured?** (declared capacity)
2. **How much work actually overlaps or runs simultaneously?** (actual concurrency/parallelism)
3. **How many tests does the system complete per unit of time while remaining stable?** (throughput and quality)

### Learning Objectives

After this lesson, you can:

- Distinguish workers, threads, processes, forks, executors, consumers, and tasks.
- Distinguish concurrency (multiple tasks making progress together) from parallelism (simultaneous execution across multiple cores).
- Measure worker utilization, effective concurrency, throughput, latency, and flaky rate.
- Locate bottlenecks across CPU, memory/GC, Docker, database pools/locks, broker partitions, HTTP providers, and test fixtures.
- Understand the separate parallel layers of Gradle, JUnit Jupiter, Maven Surefire/Failsafe, and Spring applications.
- Configure bounded JUnit/Gradle parallelism, avoiding unintended multiplication of workers across layers.
- Isolate data and resources so concurrent tests do not cross-contaminate.
- Use barriers and instrumentation to prove tests actually overlap instead of guessing from timing.
- Design controlled before/after benchmarks on CI when changing worker counts.
- Know when to add workers, grow pools, optimize fixtures, reduce contention, or keep tests sequential.

## 2. Terminology: Workers Are Not Parallelism

In a pipeline, the word "worker" can refer to many different things:

| Component | Meaning | Example |
|---|---|---|
| Build worker | Gradle unit running tasks/actions | Worker API, task execution |
| Test fork/process | Dedicated JVM running a slice of the test suite | Gradle `maxParallelForks`, Maven `forkCount` |
| JUnit worker thread | Thread executing test methods/classes inside one JVM | Jupiter parallel execution |
| Application worker | Thread processing requests/jobs inside the app | Servlet executor, `@Async`, scheduler |
| Kafka consumer | Consumer instance/thread handling partition assignments | Listener concurrency |
| Database connection | Session executing queries/transactions | HikariCP connection pool |
| Container | Docker-isolated process/service for tests | PostgreSQL, Kafka, WireMock |
| Test task | Unit of work in the build graph | `test`, `integrationTest`, `failsafe` |

A setup might have 4 Gradle test forks, each with a 4-thread JUnit pool, each test firing 8 HTTP requests, and each app instance having a 20-thread pool. The actual count of threads, connections, and containers can be far larger than the "4 workers" figure shown in one place.

### Three Non-Synonymous Concepts

- **Worker count:** number of workers/forks/thread slots allowed to operate by configuration.
- **Concurrency:** number of operations making progress within the same time window; they may take turns on a single CPU core.
- **Parallelism:** number of operations genuinely executing at the exact same instant across multiple CPU cores or execution units.

For example, one thread sends an HTTP request and waits on the DB; another thread can run during that wait. That is useful concurrency even if the CPU is not executing two test instructions at the exact same instant. For CPU-bound tasks, raising threads past core count may merely increase context switching.

## 3. Capacity, Utilization, and Effective Concurrency

Suppose a configuration has:

```text
Gradle Test forks                 F = 2 JVMs
JUnit parallel threads per fork  J = 4
Application HTTP worker threads  A = 8 per app instance
Database connections             P = 10 per datasource
Kafka listener concurrency       K = 3
```

Never conclude that 2×4×8×10×3 = 1,920 tests run in parallel. Those numbers belong to **different layers**, and most represent resource pool capacities rather than test counts.

### 3.1. Effective Concurrency Is Bounded by Each Boundary

An initial mental estimate:

```text
Effective concurrent tests
  <= min(
       runnable test slots,
       CPU/memory capacity,
       DB capacity for active tests,
       provider/stub capacity,
       broker/partition capacity,
       available isolated fixtures
     )
```

This is a mental model, not an exact formula for every architecture: one test might not use Kafka, another might not call a provider; each boundary has its own demand profile. Measure each resource instead of applying a single suite-wide minimum.

### 3.2. Capacity Differs from Utilization

If JUnit has 8 thread slots but the suite has only one test method, at most one method can run. If 8 methods all wait for a single PostgreSQL connection, the worker count is high yet DB operations run one by one.

| Observation | Likely explanation |
|---|---|
| Worker slots = 8, active tests = 2 | Few runnable tests, locks, or scheduler constraints |
| Active tests = 8, active DB connections = 2 | Tests use DB only part of the time or pool limits them |
| Pending DB connections climbing | Connection pool is the bottleneck |
| Low CPU, tests waiting heavily | I/O, locks, external services, or readiness waits |
| CPU near 100%, high run queue | CPU-bound or oversubscription |
| Docker memory near limit, containers restarting | Too many services running simultaneously |
| More Kafka consumers than partitions | Some consumers hold no partitions |
| Workers idle yet test task has not finished | One long test, deadlock, or pending cleanup |

## 4. Concurrency Does Not Automatically Create Throughput

**Throughput** is the number of tests/scenarios completed per unit time. **Latency** is how long one test/scenario takes to complete. Increasing concurrency can raise throughput until a bottleneck is hit; beyond that point, latency and failure rate rise, and throughput may plateau or drop.

```mermaid
flowchart LR
    A["Worker count increases"] --> B["Concurrency increases"]
    B --> C{"Resources available?"}
    C -->|"Yes"| D["Throughput may increase"]
    C -->|"No"| E["Contention / queuing / GC"]
    E --> F["Latency and flaky rate rise"]
    F --> G["Throughput plateaus or drops"]
```

A test suite taking 12 minutes with 2 forks can take 14 minutes after increasing to 8 forks because each fork initializes its own Spring context, PostgreSQL container, Kafka container, and Hikari pool. Total work grows faster than CI machine capacity.

### Metrics to Measure Together

- Wall-clock duration of the entire task.
- Tests completed per second or minute.
- Median and p95 test duration.
- CPU utilization, peak memory, GC pauses, run queue.
- Docker container startup time, CPU/memory, and restart count.
- Hikari active/idle/pending connections and acquisition latency.
- DB lock waits, deadlocks, slow queries.
- Kafka lag, partition assignment, consumer processing time.
- Retries/timeouts/setup failures and flaky rate.
- Cleanup duration, leaked resources, and test retry count.

**Do not optimize a single metric in isolation.** A faster build with rising flakiness or corrupted shared DB state is not an improvement.

## 5. Amdahl's Law: The Sequential Portion Caps Speedup

Part of a suite must run sequentially (e.g., a migration/global schema test or tests locking shared resources). Let $s$ be the sequential fraction of work, $p = 1 - s$ the parallelizable fraction, and $N$ the number of execution units. Ideal speedup:

```math
S(N) = 1 / (s + p/N)
```

For example, with 20% sequential and 80% parallelizable:

| Worker count | Theoretical max speedup |
|---:|---:|
| 1 | 1.00× |
| 2 | 1.67× |
| 4 | 2.50× |
| 8 | 3.33× |
| 16 | 4.00× |
| Infinite | 5.00× |

This is a **theoretical bound** assuming zero overhead, zero resource contention, and perfectly even work distribution. Real integration tests incur startup, queuing, connection limits, serialization, and uneven test durations; actual speedup is lower.

### Why Is There an Optimal Point?

As workers increase:

- CPU scheduling/context switching grows.
- Memory/heap usage and GC overhead grow.
- More Spring contexts/containers start concurrently.
- DB connection pool and lock contention intensify.
- External provider rate limits get hit.
- Test data collisions occur.
- A single long test can become the critical path.

Hence, there is no rule that "doubling workers halves build time."

## 6. Identify the Bottleneck Before Adding Workers

Use a hypothesis-driven measurement loop:

1. Measure the baseline at the current configuration.
2. Break down time into: setup, test body, wait/poll, cleanup.
3. Pick a suspected resource (CPU, DB, Docker, broker, HTTP provider).
4. Increase workers by a small step while keeping code/tests/fixtures identical.
5. Re-measure throughput, p95, utilization, and failures.
6. If the bottleneck shifts to another resource, stop scaling and optimize that boundary.
7. Repeat enough times to separate real gains from CI noise.

### Diagnostic Examples

| Signal | Probable bottleneck | Next experiment |
|---|---|---|
| CPU 25%, Hikari pending 30 | DB pool/locks | Inspect transaction durations and lock waits |
| CPU 95%, high GC pauses | CPU/heap | Reduce forks/threads or upgrade runner resources |
| Slow test start, short body | Container/context startup | Safely reuse contexts/containers |
| Kafka lag not dropping | Partitions/consumers/DB | Compare consumer count, partitions, processing time |
| Rising HTTP 429s | Provider rate limit | Dedicated stub, concurrency limit/backoff |
| Fails only in parallel | Shared mutable state/data | Separate namespaces, lock global resources |
| Workers idle while one class runs long | Long-tail test | Split class/scenarios, locate blocking calls |
| Cleanup takes minutes | Resource teardown contention | Consolidate lifecycle, keep cleanup scopes small and bounded |

Never enlarge a connection pool to fix a transaction holding locks too long; that lets more transactions pile up waiting on locks and consumes even more connections.

## 7. Parallel Layers in Gradle and JUnit

Gradle and JUnit operate two distinct orchestration layers:

- Gradle can spawn multiple test JVM forks.
- Each JVM runs its own JUnit Jupiter scheduler, capable of executing multiple test classes/methods concurrently.

Example:

```text
Gradle Test task
  ├── Fork JVM 1
  │     ├── JUnit thread 1 -> Test A
  │     ├── JUnit thread 2 -> Test B
  │     └── JUnit thread 3 -> Test C
  └── Fork JVM 2
        ├── JUnit thread 1 -> Test D
        ├── JUnit thread 2 -> Test E
        └── JUnit thread 3 -> Test F
```

Maximum potentially runnable test methods in this example is 6, which does not mean 6 DB transactions run simultaneously or 6 containers exist. That still depends on class lifecycles, locks, dependencies, and the scheduler.

### 7.1. JUnit Jupiter Parallel Configuration

Illustrative configuration in `src/test/resources/junit-platform.properties`:

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 4
```

Meaning:

- Enables Jupiter parallel execution.
- By default, test nodes/methods may run concurrently according to mode.
- Class-level execution can also run concurrently.
- Fixed strategy sets a target parallelism of 4.

**Target parallelism is not a guarantee that 4 tests always run simultaneously.** Runnable test counts, locks, lifecycle constraints, executor behavior, and resources determine actual concurrency. Exact property names must be verified against the JUnit Jupiter version in use.

### 7.2. Gradle Test Forks

Illustrative Kotlin DSL:

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    // Maximum two JVM test forks for this task.
    maxParallelForks = 2
}
```

`maxParallelForks` controls the number of JVM processes for a Gradle `Test` task. If each JVM also enables JUnit parallelism of 4, the task can have up to roughly 8 runnable test slots before considering other constraints.

Do not set both `maxParallelForks = 8` and JUnit parallelism 8 without understanding total resources; that can mean 64 potential slots.

### 7.3. `org.gradle.workers.max` Is Not the JUnit Thread Count

Gradle `--max-workers`/`org.gradle.workers.max` controls Gradle worker/task execution capacity. `org.gradle.parallel=true` allows certain project tasks to run in parallel. Neither directly replaces `maxParallelForks` or JUnit Jupiter parallel configuration.

A build may run multiple Gradle tasks concurrently, each spawning test forks. Account for the full build graph, especially when `test` and `integrationTest` can be scheduled together.

## 8. Maven Surefire/Failsafe and Parallelism

Maven has different layers:

- Reactor `-T` builds modules/projects in parallel.
- Surefire runs unit tests.
- Failsafe runs integration tests in the `integration-test`/`verify` lifecycle.
- `forkCount` determines the number of test JVM forks.
- JUnit Jupiter parallel execution is configured in JUnit Platform/Jupiter, and should not be inferred from Maven reactor threads.

Example Surefire/Failsafe fork count (placed inside the respective plugin):

```xml
<configuration>
    <forkCount>2</forkCount>
    <reuseForks>true</reuseForks>
</configuration>
```

`reuseForks=true` permits reusing JVM forks per plugin/version behavior; it does not automatically guarantee clean test state. Combining `-T 4` with `forkCount=2` across multiple modules can raise total JVMs substantially. Check plugin versions and actual test reports.

**Do not apply Gradle's `maxParallelForks` configuration to Maven**, and do not equate Maven reactor threads with running test methods.

## 9. Avoiding Oversubscription Across Multiple Parallel Layers

Example of an easily overloaded configuration:

```text
Gradle parallel project tasks: 4
IntegrationTest forks per task: 4
JUnit parallel threads per fork: 4
Potential test execution slots: up to 64
```

If every test creates a Spring context using 4 connections, potential connections could reach 256 plus other pools. Actual counts depend on the task graph and overlap, yet the example illustrates why a single `workers=4` variable fails to describe total load.

### A Realistic Budget

Tabulate capacity per resource:

| Resource | Total capacity | Needed per test | Rough limit |
|---|---:|---:|---|
| Available CPU cores | 8 cores | 0.5 core average, higher peaks | Don't just divide arithmetically |
| Runner memory | 16 GiB | 1 GiB heap + native/container share | 16 slots is unsafe |
| PostgreSQL connections | 80 | 2 connections/test | 40 tests on same DB theoretical max |
| Provider stub | 30 concurrent requests | 1–3/test | 10–30 depending on pattern |
| Kafka partitions | 6 | 1 consumer assignment/test group | At most 6 active consumers in the same group |
| Docker memory budget | 8 GiB | 1.5 GiB per dependency stack | Around 5 stacks theoretically |

This table only illustrates budgeting; never turn `capacity / per-test` straight into final config without accounting for peaks, background threads, admin connections, test setup, and a safety margin.

### Database Pool Formula

With $F$ JVM forks, each JVM having datasource pool size $P$, approximate potential connections are:

```math
C_{db,max} \approx F \times P + C_{other}
```

$C_{other}$ covers migrations, admin, monitoring, broker workers, or other apps. If each test context creates its own datasource, count per context rather than per JVM. Never configure pool maximums exceeding PostgreSQL's `max_connections` and expect the pools to share nicely.

## 10. Spring TestContext Cache: Faster, Yet Sharing State

Spring TestContext can cache `ApplicationContext` across test classes sharing the same cache key. This cuts startup time, but it means tests may share:

- Singleton services/clients/registries.
- Connection pools and datasources.
- In-memory caches.
- Mutable configuration/state in beans.
- Kafka listener containers.
- Scheduled jobs/background executors.
- Circuit breaker registries/metrics.

A singleton bean with a non-thread-safe mutable field can cause parallel tests to corrupt each other even when database fixtures are isolated.

### How to Handle It

- Prefer stateless/immutable beans.
- Do not hold per-test mutable data in singletons.
- Inject scenario-specific IDs/contexts instead of static fields.
- If a registry/cache must be reset, do so via thread-safe APIs with proper scoping.
- Use `@DirtiesContext` when a context is genuinely mutated/corrupted, not as a default isolation mechanism.
- Align listener/background worker lifecycles with the context cache and container lifetime.
- Never mutate `System.setProperty`, default locale/timezone, or static globals in parallel tests without locks or process isolation.

**Context caching is a startup optimization, not a test isolation mechanism.**

## 11. Database Isolation: Same Schema Does Not Mean Safe Shared Data

Two tests can share a PostgreSQL container and schema and still run safely in parallel if data scopes are properly separated. Conversely, two separate containers will not save tests that share a file, port, or external provider.

### Database Strategies

| Strategy | Isolation | Cost | When appropriate |
|---|---|---|---|
| Unique IDs/tenant per test | Logical row namespace | Low | Stable schema, all queries filter properly |
| Schema per test/worker | SQL namespace | Medium | Tests need same DB instance, repeatable schema setup |
| Database per worker | Database isolation | Higher | Migration/DDL tests or heavy cleanup |
| Container per test class | Process + DB isolation | High | Independent test groups needing distinct versions/extensions |
| Suite-shared container | Shared process, logical isolation | Low startup | Schema is unmutated and fixtures are thread-safe |

### Unique Identifiers Are the Minimum

Use `UUID.randomUUID()` for:

- `tenantId`, `requestId`, `operationId`, `orderId`.
- `idempotencyKey`, `eventId`, `testRunId`.
- Topic/group suffixes, object storage keys, temp directories.

Unique IDs alone are insufficient if code runs "get latest row" queries, truncates shared tables, or asserts a global count. Queries and cleanup must filter by identity.

### Transaction Rollback Does Not Solve All Parallel State

`@Transactional` on JUnit rolls back operations in the same transaction/thread; `RANDOM_PORT` HTTP servers, `@Async`, Kafka listeners, and workers use separate transactions. Parallel tests must clean up by ID after async work reaches a terminal state, or use disposable databases/schemas.

## 12. Database Locks and Contention Can Erase Worker Gains

Two tests touching the same fixture row:

```sql
UPDATE inventory
SET available = available - 1
WHERE product_id = 'P-100';
```

If both update simultaneously, PostgreSQL locks the row; one test must wait. If a test keeps the transaction open while calling an HTTP provider, lock duration stretches further.

### Signals to Watch

- `pg_stat_activity` showing active or `idle in transaction` sessions.
- `wait_event_type`/`wait_event` indicating locks or I/O.
- Deadlock reports and lock timeouts.
- Transaction duration and Hikari pending/acquisition time.
- Count of connections `idle in transaction`.

### How to Reduce Contention

- Per-test fixtures; avoid all tests updating a single global product.
- Commit seed data before invoking server threads.
- Keep transactions short; avoid calling remote services while holding row locks.
- Use pessimistic locks only when business semantics require them.
- Avoid `TRUNCATE` on shared tables between tests.
- Run migration/schema tests sequentially if they alter shared structures.
- Cap concurrent tests within the connection budget.

Never disable constraints/locks solely to speed up tests; they are semantics that need verification.

## 13. Testcontainers: Adding Workers Can Multiply Entire Service Stacks

If every test class declares a `static @Container`, each JVM fork may create containers for the classes running inside that fork. If 8 forks simultaneously boot PostgreSQL, Kafka, Redis, and WireMock, the runner must supply CPU/memory/network for multiple stacks at once.

### Container Lifecycle Options

| Model | Pros | Risks/Limits |
|---|---|---|
| Container per test method | High isolation | Extremely costly startup, Docker overload |
| Container per test class | Clear lifecycle | Many parallel classes spawn many containers |
| Shared singleton per JVM | Cuts startup | Needs logical isolation; context cache must match lifecycle |
| Shared container across forks | Can save resources | Complex ownership/ports/network; not safe automatically |
| Reusable container in local dev | Saves startup on reruns | Don't assume CI shares the same state; stale-data risk |

### Singleton Container Pattern

A static container shared within one JVM works well if the suite isolates data by test ID and avoids schema-breaking migrations. However, static singletons are not shared across forked JVMs; each fork maintains its own static state.

Never set a fixed host port across forks. Use dynamic mapped ports and `@DynamicPropertySource`/service connection matching your Testcontainers/Spring Boot version. Ensure cached Spring contexts do not retain properties pointing at stopped containers.

### Startup Readiness Differs from `isRunning()`

Container `isRunning()` does not prove the service is ready, migrations have finished, or consumers are assigned. Wait strategies/health probes must fit. When many workers start simultaneously, readiness timeouts may rise due to resource contention; diagnose the cause rather than blindly inflating timeouts.

## 14. Docker Network, CPU, and Memory Are Shared Resources

Separate containers still share the Docker daemon, disk, bridge network, CPU, and memory on the runner. Excessive parallelism can cause:

- Slow startup due to image extraction/disk I/O.
- OOMKill/restarts.
- Port allocation/network exhaustion.
- Rapid container log growth.
- Health check timeouts from CPU starvation.
- Testcontainers Ryuk/resource reaper issues if runner privileges are restricted.

### What to Monitor

- Docker stats: CPU, memory, block I/O, network.
- Container exit codes/restart counts.
- Image pull time vs. container startup time.
- PostgreSQL/Kafka readiness time.
- Disk usage and log sizes.
- CI runner CPU/memory quotas (distinct from host core counts).

If a CI runner is quota-limited to 2 cores on a 16-core host, `Runtime.getRuntime().availableProcessors()` may or may not reflect container/JVM constraints depending on runtime; inspect actual JVM values and CI limits. Never choose worker counts based on developer laptops.

## 15. Kafka Partitions Cap Consumer Group Concurrency

A Kafka consumer group can assign each partition to only one consumer in that group at a time. If a topic has 4 partitions and the group has 10 consumers, at most 4 consumers receive assignments; the other 6 sit idle.

```text
Topic: orders, partitions = 4
Consumer group: fulfillment
Consumers: C1 C2 C3 C4 C5 C6

Possible assignment:
  partition 0 -> C1
  partition 1 -> C2
  partition 2 -> C3
  partition 3 -> C4
  C5, C6 -> idle
```

### Adding Consumers Does Not Automatically Raise Throughput

- With fixed partition counts, adding consumers beyond partition count does not increase active partition processing.
- With skewed partition keys, one hot partition remains the bottleneck.
- If consumers write to the same DB row/table, DB locks/connection pools can limit throughput.
- If events must be processed sequentially per aggregate, raising consumer concurrency must not violate ordering contracts.

### Kafka Test Isolation

- Dedicated topic per suite/worker or clear event ID namespace.
- Dedicated consumer group ID per test/worker when independent observation is needed.
- Never share one group across parallel tests if they compete for records.
- Never reset offsets/seek a shared group between tests.
- Await partition assignment before publishing/awaiting processing.
- Clean up topics/groups after evidence is collected.
- Use `eventId` to assert business effects; avoid relying on absolute offsets.

When testing concurrency within a single consumer group, ensure partition count suffices to prove multiple consumers work concurrently. When testing isolation, per-test groups cause every test to create a new consumer group and add broker load; balance overhead against evidence needs.

## 16. HTTP Providers, WireMock, and Rate Limits

Parallel tests sharing a single WireMock server can:

- Have `resetAll()` wipe another test's stubs/request journal.
- Match broad stubs like `/payments` across two tests.
- Share fake provider scenario state.
- Fail a zero-calls verification because another test sent a request.
- Have the server process concurrent requests out of submission order.

### How to Isolate

1. Dedicated server per test/class when resources allow.
2. Dynamic port, never hard-coding 8080 across workers.
3. Dedicated idempotency/correlation key per scenario.
4. Match stubs by specific body/header/URL, not just a generic path.
5. Filter the journal by correlation ID/operation ID.
6. Never reset a shared server while other tests are running.
7. If a fake provider has a ledger, key the ledger by operation ID and clean up by namespace.

### Rate Limiting and Parallel Load

A provider sandbox may allow only 10 requests/s or 5 concurrent requests. Raising workers triggers 429s/timeouts even when code is correct. For resilience tests, 429 may be the behavior under test; for happy-path integration, use an isolated fake provider or dedicated test quota. Do not mask rate limits with infinite retries.

## 17. Isolation Must Cover More Than the Database

| Resource | Common cross-contamination | How to isolate |
|---|---|---|
| Database rows | Fixed IDs, global counts, truncate | UUID/test namespace, schema/DB per worker |
| Transactions | JUnit rollback on wrong thread | Explicit commits/cleanup by ID |
| Static state | Mutable singletons/static maps | Stateless design, scoped registries |
| System properties | Tests mutating defaults concurrently | Resource lock or forked JVM |
| Timezone/locale | `TimeZone.setDefault`, `Locale.setDefault` | Explicit `ZoneId`/`Locale` |
| Filesystem | Same filename/temp folder | `@TempDir`, unique paths |
| TCP ports | Hard-coded ports | Dynamic ports/mapped ports |
| WireMock | Shared journal/stub resets | Server scope/correlation filtering |
| Kafka | Shared topics/groups/offsets | Unique topics/groups/event IDs |
| Redis | Shared keys/flushdb | Key prefix per test/worker |
| Cache | Shared singleton entries | Namespace/version and eviction scope |
| Scheduler | Jobs running post-test | Inject clock, disable/close scheduler |
| Environment | Global env/config mutation | Process isolation |
| External sandbox | Shared accounts/rate limits | Test tenant/provider sandbox partition |
| Testcontainers | Shared container lifecycle | Explicit owner and per-test data scope |

A test is "parallel-safe" only when every involved shared mutable resource is managed. Unique database IDs will not save a static `AtomicReference` being overwritten or a global WireMock reset.

## 18. JUnit: Run Concurrently While Protecting Shared Resources

JUnit Jupiter provides coordination primitives:

- `@Execution(ExecutionMode.CONCURRENT)` for selected nodes/classes/methods.
- `@Execution(ExecutionMode.SAME_THREAD)` when sequential execution is needed within a class/hierarchy.
- `@ResourceLock("resource-name")` to declare shared resource locks across tests using the same name.
- `@Isolated` to run a test class isolated from other tests within the same engine execution (verify against your JUnit version).
- `@TestInstance(PER_CLASS)` affects instance lifecycle; it does not make state thread-safe.

### Illustrative Resource Lock

```java
@ResourceLock(
    value = "shared-schema-migration",
    mode = ResourceAccessMode.READ_WRITE
)
class MigrationIntegrationIT {
    // Tests mutate schema shared by this class.
}
```

Any other test touching the same resource must declare the exact same lock name. JUnit locks only coordinate tests managed within that JUnit engine/execution; they do not lock another Gradle fork, another Maven process, or production apps. If multiple JVMs alter schemas, use DB/schema/CI-level orchestration.

### Do Not Lock All Tests Because of One Shared Resource

Apply `@ResourceLock` precisely to genuine global state. If the whole suite uses `READ_WRITE` on the same lock, you have disabled parallelism regardless of high worker configuration. It is better to isolate resources than serialize every test.

## 19. Example Proving Two Tests Actually Overlap

Do not call `Thread.sleep(100)` and assume two tests ran in parallel. A small test can use a barrier/latch to prove two tasks entered a critical region simultaneously.

```java
@Test
void twoTasksCanOverlapOnTheConfiguredExecutor()
        throws Exception {

    int participants = 2;
    ExecutorService executor =
        Executors.newFixedThreadPool(participants);

    CountDownLatch ready =
        new CountDownLatch(participants);
    CountDownLatch release =
        new CountDownLatch(1);
    AtomicInteger active = new AtomicInteger();
    AtomicInteger maximum = new AtomicInteger();

    try {
        List<Future<?>> futures = new ArrayList<>();

        for (int i = 0; i < participants; i++) {
            futures.add(executor.submit(() -> {
                int now = active.incrementAndGet();
                maximum.accumulateAndGet(now, Math::max);
                ready.countDown();

                try {
                    if (!release.await(5, TimeUnit.SECONDS)) {
                        throw new AssertionError("barrier timeout");
                    }
                } finally {
                    active.decrementAndGet();
                }
                return null;
            }));
        }

        assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
        assertThat(maximum.get()).isEqualTo(2);
        release.countDown();

        for (Future<?> future : futures) {
            future.get(5, TimeUnit.SECONDS);
        }
    } finally {
        release.countDown();
        executor.shutdownNow();
        assertThat(executor.awaitTermination(
            5, TimeUnit.SECONDS
        )).isTrue();
    }
}
```

This test proves two tasks overlapped inside the executor. It **does not prove** the JUnit engine runs two test methods simultaneously, nor that two CPU instructions ran simultaneously on two cores. It verifies concurrency of that specific executor; to measure a test suite, instrument test start/end and scheduler/runner metrics.

### Avoiding Deadlocks When the Pool Is Smaller Than the Barrier

With 4 participants on a 2-thread executor, the first two tasks block at the barrier while the remaining two never get scheduled: deadlock/timeout. Thread count must accommodate waiting participants, or the barrier/latch must be sized appropriately. Always release latches in `finally`.

## 20. Measuring Effective Suite Concurrency

You can instrument each test via an extension/listener or base fixture to record:

- `testStartedAt`, `testFinishedAt` (wall-clock for timeline).
- `System.nanoTime()` duration within the same process.
- Number of active tests at start/end.
- Fork/process ID and thread name.
- Resource wait durations (DB acquisition, readiness, HTTP).
- Test status/retry attempt.

### Illustrative Active Test Counter

```java
final class TestConcurrencyMeter {
    private final AtomicInteger active = new AtomicInteger();
    private final AtomicInteger peak = new AtomicInteger();

    void started() {
        int current = active.incrementAndGet();
        peak.accumulateAndGet(current, Math::max);
    }

    void finished() {
        active.decrementAndGet();
    }

    int peakConcurrency() {
        return peak.get();
    }
}
```

Within a single JVM, a singleton meter can track active engine tests if callbacks fire at the proper lifecycle hooks. Across multiple forks, each JVM has its own meter; obtaining a combined count requires aggregating logs/metrics tagged with run ID and process ID. Never use a static counter assuming it is shared across JVMs.

### Measuring Throughput

```text
throughput = completed_test_cases / wall_clock_seconds
speedup    = baseline_duration / candidate_duration
efficiency = speedup / worker_count
```

Compare a candidate against a baseline only under the same commit, runner class/CPU quota, Docker resources, dependency versions, test set, and warm/cold cache state. A single run is insufficient; use multiple repetitions and report median/p95 or confidence ranges.

## 21. Long-Tail Tests Leave Other Workers Idle

Suppose 20 tests take 1 second and one test takes 90 seconds waiting on a timeout. With 4 workers, three workers sit idle long after most tests finish; total time is dictated by the longest test/critical path.

### How to Handle It

- Inspect p95/p99 test durations, not just the average.
- Split tests with long external timeouts into a separate suite if sensible.
- Shorten timeouts via deterministic fault injection instead of waiting for long production network timeouts.
- Move heavy setup/teardown out of individual methods if lifecycle permits safe sharing.
- Split oversized classes into independent scenarios so the scheduler balances load better.
- Do not split a single transactional workflow into separate tests if doing so breaks the invariant under test.
- Use test reports to balance groups instead of brittle hard-coded splits that decay as the suite evolves.

A 90-second test might be a bug (deadlock/retry storm), not merely a "long tail needing more workers."

## 22. Fixture Setup and Cleanup Can Become the Bottleneck

In integration tests, time is not spent solely in test bodies:

```text
Total duration
  = container/context startup
  + fixture/migration setup
  + test execution
  + async wait
  + evidence capture
  + cleanup
```

If 80% of the time is spent starting a Kafka container, raising JUnit method threads will not shrink that portion. If every test method runs Flyway migrations on the same DB, lock/DDL contention can make the suite slower.

### Optimizing the Right Boundary

- Share containers per class/suite when data isolation is solid.
- Reuse Spring context caching when properties/lifecycles match.
- Seed fixtures with appropriate batch/SQL statements to avoid N+1 setup.
- Run schema migrations once per database/worker when contracts allow.
- Clean up by operation IDs; avoid truncating shared tables.
- Await specific conditions rather than repeatedly polling entire tables.
- Stop background workers cleanly with lifecycle hooks instead of waiting for long shutdown timeouts.

**Never skip necessary setup just to make benchmarks look good.** If production behavior requires real PostgreSQL migrations, swapping in an in-memory map speeds up tests while destroying the evidence.

## 23. Worker Count and Connection Pools: Budget Example

Suppose CI runs 2 Gradle forks, each creating one Spring context with a Hikari pool size of 12. Total connection cap:

```math
2 \times 12 = 24
```

If each test request opens 1 connection and a consumer listener holds 2 connections per fork, peak usage can exceed expectations. Adding migration/admin connections can push PostgreSQL toward `max_connections`.

### Measure Instead of Guessing

- `HikariPoolMXBean.getActiveConnections()`
- `getIdleConnections()`
- `getThreadsAwaitingConnection()`
- Connection acquisition time/timeouts.
- PostgreSQL `pg_stat_activity` and lock waits.
- Pool size per `ApplicationContext`/fork.

If Hikari pending is high while PostgreSQL active is low, connections may be held by long transactions or pool/context misconfiguration. If PostgreSQL active is high and lock waits are rising, enlarging the Hikari pool can worsen contention.

### Growing Pools Conditionally

Only increase pool size when:
- PostgreSQL has connection headroom;
- active work can genuinely run independently;
- no lock hotspots or transaction leaks exist;
- DB CPU/memory are sufficient;
- measured throughput actually improves.

If each test holds a connection across HTTP/network waits, shorten the transaction first.

## 24. Per-Worker Isolation: Consistent Namespacing Across Boundaries

A convenient pattern constructs `workerId` and `testId`:

```text
runId   = ci-5271
worker  = fork-2
testId  = OrderIT_duplicateKey
scope   = ci-5271-fork-2-OrderIT_duplicateKey
```

From this scope, derive:

- DB schema/tenant prefixes or UUIDs.
- Kafka topic/group suffixes if needed.
- Redis key prefixes.
- WireMock operation keys/correlation IDs.
- Temp directories/object storage prefixes.
- Metric tags (avoid unbounded cardinality in production metrics).
- Cleanup selectors.

Never use a long topic name that exceeds broker limits; hash the scope if necessary while keeping the mapping in test metadata. Ensure truncation never causes collisions.

### Worker ID Is Not a Business Identity

Never feed `worker-2` into domain logic to alter outcomes. It is strictly a test namespace/diagnostic label. Rerunning the same test on a different worker must exhibit identical business behavior.

## 25. Test Isolation for Data and Schemas

### Option A: Separate Database/Schema per Worker

Pros: DDL/truncate/migration tests rarely collide. Cons: repeated database/schema creation increases memory, disk, and setup time.

### Option B: Shared Schema + Unique Test IDs

Pros: lightweight, scales easily on one PostgreSQL container. Cons: every query, constraint, and cleanup must be scoped properly; global unique constraints can collide on fixed keys.

### Option C: Tenant Namespace

Suited for multi-tenant systems, though tenant isolation must still be tested along the real authorization path. Do not just attach a `tenantId` column and bypass security.

### Option D: Container per Worker

Each fork/worker gets its own DB. Strong isolation, higher startup/resource cost. Suited for destructive schema tests or distinct extensions/configs.

No single option fits every suite. Choose by test category: repository behavior, API business flows, migrations, concurrency races, schema compatibility, and failure recovery have distinct isolation needs.

## 26. Parallel Test Safety: Anti-Pattern Checklist

| Anti-pattern | Why it fails in parallel | How to fix |
|---|---|---|
| Static mutable test data | Tests overwrite each other | Instance fixtures or immutable data |
| Fixed order ID/key | Unique collisions and mistaken replays | Random IDs per scenario |
| Shared `TRUNCATE` | Wipes another test's data | Namespace-scoped cleanup |
| Query latest row | Picks up another test's row | Filter by operation ID |
| Shared WireMock `resetAll` | Wipes active stubs/journals | Scope server/correlation |
| Same Kafka group | Tests compete for records | Separate groups/topics or orchestrated scenario |
| Fixed host port | Bind conflicts | Dynamic ports |
| Shared Redis `FLUSHDB` | Wipes other tests' keys | Per-test prefixes |
| Global `System.setProperty` | Data races across JVM threads | Forked JVM/`ResourceLock` |
| `TimeZone.setDefault` | Global mutable state | Explicit zone or fork |
| Mutable singleton bean | Test state leaks | Stateless/scoped beans |
| Shared scheduler | Background jobs run post-test | Inject clock, disable/close scheduler |
| `@DirtiesContext` everywhere | Startup cost and lifecycle races | Context caching + scoped state resets |
| Sleeps for readiness | Timing races | Awaitility/readiness barriers |
| Reusing DB transactions across threads | Broken transaction semantics | Commit fixtures, independent transactions |
| Catch-all exception and continue | False greens | Fail fast, preserve cause |

## 27. Parallel Execution and Deterministic Concurrency Tests Have Different Goals

There are two distinct kinds of tests:

1. **Parallel suite execution:** running many independent tests simultaneously to cut suite runtime and expose shared-state leaks.
2. **Concurrency behavior test:** sending multiple requests for the same logical operation or contending on the same resource to verify races/locking/idempotency.

A suite can run in parallel while each test inside sends a single sequential request. That does **not** prove application concurrency correctness. Conversely, a barrier-based concurrency test inside a single JVM can verify race logic even when the suite runs sequentially.

### Idempotency Race Example

- Test creates shared key `K` and payload `P`.
- A barrier starts multiple HTTP requests simultaneously.
- A PostgreSQL unique constraint acts as the arbitration point.
- Assert one business row and the same order ID across retries per contract.
- Inspect provider ledger/outbox to confirm a single logical effect.
- Enforce timeouts and release latches in `finally`.

Never use `Thread.sleep(20)` to manufacture a race; it only makes timing unpredictable.

### Sufficient Resources Are Required to Trigger a Race

If an HTTP server has only one worker thread, requests queue up before reaching the service; the test never forces overlap in the critical section. Size client concurrency, server threads, DB pools, and barriers deliberately, and instrument claim points if deterministic reproduction is required.

## 28. Separating Serial-Only Tests from Parallel-Safe Tests

Some tests require exclusivity:

- Migrations altering shared schemas.
- Tests mutating global JVM properties/timezone.
- Tests mutating singleton registries or system clocks.
- Tests using fixed shared accounts/provider states.
- Tests checking database-wide constraints via truncate/drop.
- Tests exercising an application-wide scheduler.
- Tests altering global Kafka consumer offsets.

### How to Organize

- Tag serial tests or move exclusive-resource tests into a separate suite.
- Use `@ResourceLock`/`@Isolated` within the appropriate JUnit engine scope.
- Split `integrationTest` and `serialIntegrationTest` tasks when the build supports it.
- Use dedicated DBs/schemas/containers to graduate tests from serial to parallel-safe.
- Run the parallel-safe suite first, followed by the serial suite if needed.
- Report the serial portion separately in the pipeline and measure its time independently.

Never slap a global lock on an entire module just because one migration test is unsafe; that throws away available parallelism.

## 29. CI Runners: Optimal Workers on a Laptop May Not Be Optimal in the Pipeline

A CI runner may have:
- Lower CPU quota than physical host cores.
- Memory cgroup limits.
- Remote Docker daemon or nested virtualization.
- Low disk IOPS.
- Network egress/rate limits.
- Cold image caches.
- Job-level concurrency quotas.
- Multiple jobs sharing a single host.

### Fair Benchmarking

Run baseline and candidate under:
- Identical runner type/size and quota.
- Identical commit and test selection.
- Identical dependency/container image versions.
- Identical cache state (warm vs. cold).
- Identical retry policy.
- Similar background load windows where possible.
- Multiple repetitions, recording run IDs.
- Never changing worker count, DB pool, test fixtures, and Docker limits simultaneously.

If multiple variables change at once, you cannot tell which change caused an improvement or regression.

### Example Experiment Matrix

| Candidate | Gradle forks | JUnit parallelism | DB pool | Observations |
|---|---:|---:|---:|---|
| Baseline | 1 | 1 | 10 | Duration, p95, flakes |
| A | 1 | 2 | 10 | Impact of JUnit threads |
| B | 1 | 4 | 10 | DB saturation point? |
| C | 2 | 2 | 10 | Impact of adding a JVM |
| D | 2 | 4 | 10 | Oversubscription? |
| E | 2 | 4 | 16 | Increase pool only after evidence |

This is an example matrix, not a configuration recommendation. Each candidate should run enough repetitions comparing both throughput and quality.

## 30. Flaky Rate Is Part of Performance

A configuration that speeds up a test suite by 20% while raising the flaky rate from 0.1% to 3% can increase total developer/CI time because of reruns and debugging.

Measure:

```text
flaky_rate =
  tests that fail then pass on retry
  / tests executed

effective_pipeline_time =
  first_attempt_time
  + rerun_time
  + diagnosis/queue overhead
```

Define flakiness carefully: a failure might be a nondeterministic test, or it might be an intermittent production bug caught by the test. Never automatically label every test that passes on retry as infrastructure flakiness; preserve first-attempt failure evidence.

### Common Sources of Flakiness

- Shared mutable state/fixtures.
- Sleeps instead of readiness checks.
- Pool/queue contention.
- Fixed ports/clocks/default locales.
- Async completion lacking a terminal condition.
- Test cleanup running while background workers remain active.
- Retry policies masking intermittent product bugs.
- CI resource throttling.

Adding workers can make these races surface more often; that is a **useful signal** for finding isolation defects, not merely a scheduler quirk.

## 31. Before-and-After Measurement: Sample Report

Minimal benchmark report:

```text
Commit: abc123
Runner: 8 vCPU quota / 16 GiB memory
Test set: 320 integration tests
Dependencies: PostgreSQL 16, Kafka image pinned
Attempts: 5 per configuration

Config A:
  forks=1, junitParallelism=1
  median=14m20s, p95 test=18s
  DB pending peak=0, CPU peak=72%
  flaky=0/1600

Config B:
  forks=2, junitParallelism=2
  median=8m50s, p95 test=29s
  DB pending peak=12, CPU peak=95%
  flaky=3/1600

Decision:
  Throughput improved, but contention/flakiness increased.
  Investigate DB transaction duration and fixture overlap before scaling further.
```

The numbers are illustrative. The point is that a benchmark must never report "B is faster" without reporting quality and resource costs.

## 32. JUnit Parallel Configuration Needs Guardrails

A safe rollout strategy:

1. Enable parallel execution in a small scope first (class or package).
2. Start with a low fixed parallelism.
3. Add resource locks for global resources that cannot yet be isolated.
4. Run tests repeatedly and in shuffled order if needed to catch order dependencies.
5. Step up one increment and measure resource metrics.
6. Audit `@BeforeEach`/`@AfterEach` and shared `@TestInstance(PER_CLASS)` fields.
7. Once tests are parallel-safe, drop narrow locks and re-measure.
8. Increase Gradle forks only after JUnit thread behavior per JVM is understood.

### `PER_CLASS` Is Not Thread-Safe

Given:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@Execution(ExecutionMode.CONCURRENT)
class SharedFixtureIT {
    private String currentOrderId;

    @Test
    void createOrder() {
        currentOrderId = "A";
    }

    @Test
    void cancelOrder() {
        currentOrderId = "B";
    }
}
```

Both methods can write `currentOrderId` concurrently; outcomes depend on interleaving. Use immutable per-test locals, `PER_METHOD` where appropriate, or synchronization/resource locks if shared state is intentional. `PER_METHOD` does not protect static fields or external resources.

## 33. Spring Application Pools and Thread Counts Also Need a Budget

A test JVM can spawn an embedded web server with Tomcat/Jetty threads, a Hikari pool, Kafka listener threads, schedulers, async executors, and HTTP client pools. If each fork builds its own context, those pools multiply.

### Total Calculation Example

```text
2 Gradle forks
  × 1 Spring context per fork
    × 20 Tomcat max threads
    × 10 Hikari max pool
    × 3 Kafka listener concurrency
    × 4 async executor threads
```

Do not multiply all those numbers to claim 1,480 active threads/connections; they are pool capacities across distinct subsystems. Nevertheless, total potential threads and connections on a runner can climb rapidly. Measure actual active/queued counts and thread dumps when tests slow down.

### Avoid Creating Unnecessary `ApplicationContext` Instances

Differing by a single dynamic property/port/profile creates a distinct cache key and forces Spring to boot another context. Consolidate test configurations when resource lifecycles align; if a context genuinely needs a dedicated endpoint per class, manage context/container lifecycles properly instead of forcing broken reuse.

## 34. Lab Exercise: Measuring Worker Count vs. Actual Parallelism

**Context:** a module has a REST API, PostgreSQL, Kafka, and a Payment HTTP stub. The suite has 120 classes with 1–8 methods each. The goal is to shorten CI without introducing cross-test contamination.

### Part A — Baseline

Run the suite with one fork and sequential JUnit execution. Record wall time, CPU, memory, DB pools, container startup, flaky rate, and p95 test time. Do not change test code.

### Part B — Increase Only JUnit Parallelism

Keep one JVM fork and step JUnit fixed parallelism from 1 to 2, then 4. Check:
- Does peak active test count rise?
- How do pending DB connections and lock waits change?
- Which tests fail under parallelism?
- Are there shared WireMock/Kafka/static fixtures?

### Part C — Increase Only Gradle Forks

Keep JUnit parallelism at 1 and raise `maxParallelForks` from 1 to 2. Measure:
- Are Spring context/container startups doubled?
- Do total Hikari connections exceed budget?
- Are static singleton containers re-initialized inside each JVM?
- Do test reports/artifacts preserve per-fork failures accurately?

### Part D — Prove Overlap

Use barriers/latches in a test harness to prove at least two test actions overlap. Distinguish:
- Two JUnit methods active simultaneously.
- Two HTTP requests active inside the app simultaneously.
- Two DB transactions running simultaneously.
- Two Kafka partitions processed concurrently by consumers.

These are four separate assertions.

### Part E — Isolate and Run in Parallel

Allocate `testRunId`/`testId`, unique tenant/order/event IDs, appropriate topic/group namespaces, dynamic ports, and scoped cleanup. Run the suite repeatedly and shuffle test order to uncover hidden dependencies.

### Part F — Find the Saturation Point

Step up in small increments until throughput stops rising or p95/flaky rate/DB waits spike. Pick the configuration with the lowest total cost, not the highest worker count.

### Part G — CI Rollout

Enable parallelism for parallel-safe packages first. Keep serial groups isolated. Upload test reports/metrics for each run; compare against the baseline on the same runner type before rolling out module-wide.

### Results Worksheet

| Metric | Baseline | Candidate | Meaning |
|---|---:|---:|---|
| Total wall time | Record | Record | Completion time |
| Throughput | Tests/min | Tests/min | Completion rate |
| Median/p95 test duration | Record | Record | Tail latency |
| Peak active tests | Record | Record | Real concurrency |
| CPU/memory peak | Record | Record | Runner saturation |
| Hikari pending/lock wait | Record | Record | DB bottleneck |
| Container startup/restarts | Record | Record | Docker bottleneck |
| Kafka active consumers/lag | Record | Record | Broker/partition limit |
| Flaky/retry rate | Record | Record | Stability |
| Cleanup/leak failures | Record | Record | Isolation/lifecycle |

**Pass criteria:** demonstrate that the new configuration increases effective concurrency/throughput on the same environment without raising cross-test contamination, flaky rate, or resource leaks beyond acceptable thresholds. If worker count increases while active tests/throughput do not, identify the bottleneck before proposing more workers.

## 35. Common Mistakes and Fixes

### Mistake 1 — Treating Worker Count as Running Tests

**Fix:** measure active test nodes, process/thread IDs, and completion throughput.

### Mistake 2 — Enabling JUnit Parallelism While Forgetting Gradle Forks

You might have only one JVM and one pool—or conversely, forks may multiply resources. **Fix:** configure across all layers intentionally.

### Mistake 3 — Enabling Gradle `--parallel` Expecting Methods to Run Concurrently

That orchestrates Gradle tasks/projects, not the JUnit engine. **Fix:** configure `maxParallelForks` and JUnit separately.

### Mistake 4 — Multiplying Forks × JUnit Threads Without a Resource Budget

Can open too many DB connections/containers. **Fix:** calculate total pools and measure actual usage.

### Mistake 5 — Growing the Hikari Pool to Cure Every Slow Test

If the bottleneck is row locks or long transactions, a bigger pool just queues more sessions waiting. **Fix:** measure active/pending connections and lock durations.

### Mistake 6 — Assuming More Kafka Consumers Raise Throughput Despite Few Partitions

Excess consumers sit idle with no partitions. **Fix:** compare consumer group assignments against partition count and key skew.

### Mistake 7 — Calling Shared WireMock `resetAll` in Parallel Tests

One test wipes another test's stubs/journal. **Fix:** use per-test server scopes or correlation filtering.

### Mistake 8 — Assuming Unique IDs Alone Guarantee Isolation

Global truncates, static state, and shared topics still cross-contaminate. **Fix:** inventory every shared mutable resource.

### Mistake 9 — Putting `@DirtiesContext` on Every Class

Context startups repeat, inflating runtime. **Fix:** keep contexts stateless and reset state by scope; dirty only when the context itself is mutated.

### Mistake 10 — Using Sleeps to Force Overlap or Await Readiness

Timing depends on CI load. **Fix:** use barriers, latches, readiness probes, and Awaitility with deadlines.

### Mistake 11 — Treating One Concurrency Test as Proof the Suite Is Parallel-Safe

One test sending concurrent requests does not prove test classes are independent. **Fix:** verify both suite-level parallel execution and application concurrency.

### Mistake 12 — Benchmarking Runtime with a Single Run

Cold caches/runner noise skew results. **Fix:** repeat runs on the same runner/commit and report median/p95 and flaky rate.

### Mistake 13 — Ignoring Setup/Cleanup

Test bodies are short while containers and Spring contexts start/stop continuously. **Fix:** profile each phase and optimize lifecycle safely.

### Mistake 14 — Rerunning Parallel Failures Until Green

Reruns mask shared-state/race bugs. **Fix:** preserve first-attempt artifacts and classify flakes vs. product defects.

### Mistake 15 — Truncating a Shared Schema Mid-Suite

Other tests lose data. **Fix:** namespace/schema per worker or serialize schema-mutating tests.

## 36. Pre-Merge Review Checklist

- [ ] Is "worker" clearly defined in context as Gradle worker, fork, JUnit thread, or app worker?
- [ ] Are concurrency, parallelism, and throughput clearly distinguished?
- [ ] Were active tests measured in practice rather than inferred from config?
- [ ] Did baseline and candidate run on the same runner, commit, dependency versions, and cache state?
- [ ] Were wall time, throughput, p95, CPU, memory, GC, and flaky rate measured?
- [ ] Were total test forks × JUnit parallelism calculated across all tasks?
- [ ] Are `--max-workers`, `org.gradle.parallel`, `maxParallelForks`, and JUnit settings distinguished?
- [ ] For Maven, are reactor `-T`, Surefire/Failsafe forks, and Jupiter parallelism distinguished?
- [ ] Does total DB pool size stay within PostgreSQL's `max_connections` budget?
- [ ] Were Hikari active/idle/pending and DB lock waits measured?
- [ ] Are transactions short, with fixtures committed before HTTP server/worker reads?
- [ ] Are long transactions free of unnecessary remote provider calls?
- [ ] Does test data have distinct run/test/tenant/operation IDs?
- [ ] Are global count/latest-row queries and shared table truncates eliminated?
- [ ] Are static state, singleton beans, system properties, and locale/timezone protected?
- [ ] Does the Spring context cache align with container/property lifecycles?
- [ ] Is `@DirtiesContext` used only when needed, not as a substitute for isolation?
- [ ] Do Testcontainers use dynamic ports and clear owner lifecycles?
- [ ] Is the Docker CPU/memory/disk budget sufficient for concurrent containers?
- [ ] Are Kafka partitions sufficient for the consumer parallelism under test?
- [ ] Are topics/groups/offsets isolated or explicitly coordinated across tests?
- [ ] Are WireMock journals/stubs protected from resets by other tests?
- [ ] Are Redis/caches/files/temp directories namespaced per test?
- [ ] Do JUnit `@ResourceLock`/`@Isolated` lock only genuine global resources?
- [ ] Are HTTP/Kafka worker transactions free from reliance on `@Transactional` test rollbacks?
- [ ] Are barriers/latches released in `finally` and executors shut down with bounded waits?
- [ ] Is suite parallelism distinguished from application concurrency scenarios?
- [ ] Do async tests await terminal conditions instead of fixed sleeps?
- [ ] Are flaky rates and first-attempt results preserved rather than hidden by retries?
- [ ] Are serial-only tests separated rather than locking the whole suite?
- [ ] Did CI repeat the benchmark enough times and upload metrics/reports?

## 37. Self-Check Questions

**1. Does raising the worker count guarantee more tests run concurrently?** No. Runnable tests, the scheduler, locks, and resource limits determine actual concurrency.

**2. How do concurrency and parallelism differ?** Concurrency is multiple tasks making progress/overlapping; parallelism is truly simultaneous execution across multiple execution units.

**3. Does Gradle `--max-workers` replace JUnit parallelism?** No. It controls Gradle task worker capacity; JUnit Jupiter uses its own scheduler.

**4. What do `maxParallelForks=2` and JUnit parallelism=4 mean?** Up to roughly 8 potential test slots in that task, before accounting for scheduler/resource constraints.

**5. Why can adding forks slow tests down?** Each JVM can spawn additional Spring contexts, containers, heaps, DB pools, and startup/cleanup work.

**6. Why is growing the Hikari pool not always helpful?** DB connections can contend on locks/CPU; a larger pool does not fix long transactions or hotspots.

**7. Does having more consumers than partitions raise active Kafka processing?** Not within the same consumer group; excess consumers sit idle.

**8. Is `@DirtiesContext` a default isolation mechanism?** No. It evicts the context from cache and incurs startup cost; data and external resources still need isolation.

**9. Is a unique UUID per test enough for parallel safety?** Not if tests still share static state, shared topics, WireMock resets, or shared truncates.

**10. Why does JUnit `@Transactional` fail to roll back requests over `RANDOM_PORT`?** The server handles requests on a different thread/transaction from the test-managed transaction.

**11. Does `@ResourceLock` lock resources across two Gradle fork JVMs?** No. JUnit locks coordinate only within their own engine execution; cross-process runs need different isolation/coordination.

**12. What does a barrier test prove?** It can prove tasks overlap at the instrumented point; it does not automatically prove CPU parallelism or suite-wide parallel execution.

**13. Why is `Thread.sleep()` poor for forcing races?** Scheduler/CI timing is unguaranteed; use barriers/latches at specific boundaries.

**14. What does Amdahl's law say about worker scaling?** The sequential fraction caps maximum speedup, even as worker count approaches infinity.

**15. When CPU is low but Hikari pending is high, what should you do?** Inspect connection acquisition, transaction durations, DB locks, and pool/context topology before adding workers.

**16. Is a Testcontainers static container shared across JVM forks?** No; static state is per-process, so each fork can spin up its own container.

**17. Why are dynamic ports important?** They prevent bind conflicts when multiple tests/containers start simultaneously.

**18. How should throughput be measured properly?** Count completed test cases over a wall-clock interval, repeat in the same environment, and compare against p95/flaky/resource metrics.

**19. When should tests stay sequential?** When tests mutate global state/schemas/shared accounts that cannot be safely isolated, or when contracts require order; keep the sequential scope narrow.

**20. What is the single most important question before adding workers?** **Which layer is capping effective concurrency, which resources will multiply, and is there evidence that tests remain independent when running concurrently?**

**Conclusion:** Worker count is configured capacity, not proof of actual parallelism. Concurrency depends on runnable test nodes, the scheduler, and waiting points; parallelism further depends on CPU/execution resources; throughput rises only while bottlenecks permit and tests stay safely isolated. Across JUnit, Gradle/Maven, Spring TestContext, Testcontainers, PostgreSQL, Kafka, and HTTP stubs, inspect all process/thread/pool/partition layers, measure active work and resource contention, and scale incrementally using repeatable benchmarks. When worker count rises without increasing throughput, find the bottleneck or shared-state defect before adding more workers.
