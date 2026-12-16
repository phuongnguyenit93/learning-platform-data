# Evaluating Parallelism Across Speed, Resources, and Stability

## 1. Why Running Many Integration Tests Concurrently May Not Speed Up CI

A Spring Boot project has 600 tests. Running sequentially, CI takes 12 minutes. The team enables JUnit 5 `parallelism = 8` and Gradle spawns multiple test workers. Individual runs occasionally drop to 5 minutes, yet other runs stretch to 15 minutes, PostgreSQL reports connection exhaustion, Kafka consumers pick up the wrong fixtures, and several tests flake randomly. Looking only at the best run, the team might conclude "parallelism is 2.4x faster." Looking at the full pipeline, retry rates climb and time to a trustworthy result actually gets worse.

**Parallel integration testing must be evaluated across three axes simultaneously: speed, resource consumption, and stability.** Optimizing one axis while ignoring the other two typically produces a counterproductive CI configuration.

This lesson belongs to the **Isolation and Parallel Execution** chapter in the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module focuses on designing integration tests for real interactions across APIs, services, databases, messaging, and external services using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to maintain stable CI suites.

### Learning Objectives

After this lesson, you will be able to:

1. Define proper parallelism metrics: wall-clock, speedup, efficiency, throughput, CPU/memory, I/O, connection usage, and flake rate.
2. Distinguish **JUnit threads**, **test JVM forks**, **CI jobs/shards**, and **shared dependency containers**.
3. Establish a sequential baseline and run controlled parallelism experiments.
4. Read bottleneck signals from HikariCP, PostgreSQL, Kafka, Docker, and CI machines.
5. Separate fixture/shared-state races from resource-starvation or readiness failures.
6. Pick optimal concurrency based on **time to a trusted test result**, not highest thread count.
7. Design repeatable, diagnosable, and reversible parallel integration test load experiments.
8. Author JUnit tests, resource locks, and fixture isolation that hold identically when run alone or across the full suite.

## 2. At Which Layers Does "Parallel Execution" Happen?

Before measuring performance, distinguish four concurrency layers:

~~~mermaid
flowchart TD
    CI["CI pipeline"] --> SH1["Shard / CI job A"]
    CI --> SH2["Shard / CI job B"]
    SH1 --> JVM1["Test JVM fork 1"]
    SH1 --> JVM2["Test JVM fork 2"]
    SH2 --> JVM3["Test JVM fork 3"]
    JVM1 --> T1["JUnit worker thread"]
    JVM1 --> T2["JUnit worker thread"]
    JVM2 --> T3["JUnit worker thread"]
    JVM3 --> T4["JUnit worker thread"]
    T1 --> PG[("PostgreSQL")]
    T2 --> PG
    T3 --> K[("Kafka")]
    T4 --> K
~~~

- **JUnit-level concurrency:** multiple test methods/classes within one JVM run on worker threads. They share static fields, the Spring context cache, and in-process resources.
- **Build-tool fork concurrency:** Gradle/Maven spawn multiple JVMs. Each JVM has its own static state and Spring context cache, yet JVMs may compete for the Docker daemon, CPU, RAM, or external databases.
- **CI sharding:** splits tests across multiple agents/jobs. This increases throughput via extra machines yet multiplies container startup overhead, artifact transfers, and report uploads.
- **Application/infrastructure concurrency:** inside a single test, server threads, Kafka listeners, DB pools, and background jobs run concurrently even when JUnit runs one method.

Effective concurrency can exceed expectations. For example, two CI shards × two test JVM forks per shard × four JUnit threads per fork = up to **16 test methods** active simultaneously. If each creates a Spring context with a 10-connection HikariCP pool, the client-side upper bound hits **160 DB connections**, excluding backend apps and monitoring. That figure is a *potential upper bound*, depending on how many contexts are actually created and whether pools open connections up to their limits.

### Warning on "Multiplicative Parallelism"

Increasing JUnit threads and Gradle forks simultaneously does not produce linear speedups. It multiplies Spring contexts, Docker containers, DB connection pools, and Kafka consumers. **Change one layer at a time** and measure the whole system's response.

## 3. Three Decision Axes: Speed, Resources, and Stability

| Axis | What to measure | Decision question |
| --- | --- | --- |
| **Speed** | Wall-clock p50/p95, critical path, speedup, throughput | Does it genuinely shorten CI feedback time? |
| **Resources** | CPU, peak RAM, disk I/O, Docker, network, DB connections, Kafka lag | Does it exceed machine/cluster limits or starve other systems? |
| **Stability** | Flake rate, timeouts, retries, deadlocks, contamination, pass consistency | Are outcomes repeatable and trustworthy? |

Add a composite metric: **time to trusted green**—elapsed time from commit pipeline start to a trustworthy pass, including flake-driven reruns, environment startup, and CI queuing when significant.

Example comparing two configurations:

| Metric | Config A: 2 workers | Config B: 8 workers |
| --- | ---: | ---: |
| Median suite duration | 7 minutes | 4 minutes |
| p95 suite duration | 8 minutes | 13 minutes |
| Failed runs from infra/flakes | 0.5% | 12% |
| Peak RAM | 3.5 GB | 8.2 GB |
| CPU saturation | Low–moderate | Near ceiling |
| DB connection waits | Rare | Frequent |

Numbers are illustrative only. B has a better median yet worse stability and p95. On an 8 GB CI machine, B even risks OOM kills; this cannot be declared a successful optimization.

## 4. Measuring Speed Properly

### 4.1. Wall-Clock Is Not the Sum of Test Durations

Suppose four test methods take 20, 20, 10, and 10 seconds when run alone. Total work is 60 seconds. With ideal load balancing across two workers, wall-clock approaches 30 seconds; if all wait on the same PostgreSQL lock, wall-clock stays near 60 seconds or longer.

In CI, measure clear milestones:

~~~text
Pipeline start
  → Checkout/dependency resolution
  → Build/compile
  → Test environment startup (Docker/Testcontainers)
  → Test execution
  → Report collection + artifact upload
  → Pipeline terminal status
~~~

Track **test execution wall-clock** and **end-to-end pipeline wall-clock** separately. Saving 2 minutes in execution while adding 3 minutes to startup worsens total pipeline time.

### 4.2. Speedup and Parallel Efficiency

For the same workload and measurement rules:

\[
\text{Speedup}(N)=\frac{T_1}{T_N}
\]

where $T_1$ is sequential duration and $T_N$ is duration with $N$ workers.

**Parallel efficiency**:

\[
\text{Efficiency}(N)=\frac{\text{Speedup}(N)}{N}
\]

For a 300-second sequential suite finishing in 150 seconds with four workers:

- Speedup = $300 / 150 = 2$.
- Efficiency = $2 / 4 = 50\%$.
- Four workers do not yield 4x speedup due to non-parallelizable sections, startup, contention, and scheduling overhead.

If eight workers cut the suite from 150 to 140 seconds, marginal gain is tiny; weigh that against extra RAM/CPU and flakiness.

### 4.3. Amdahl's Law Explains the Ceiling

If the mandatory sequential fraction is $s$ and the rest is parallelizable:

\[
S(N)\leq \frac{1}{s+\frac{1-s}{N}}
\]

With $s=0.25$ and $N=4$, theoretical maximum speedup is roughly **2.29x** even with zero overhead in the parallel portion. In integration suites, hard-to-parallelize work includes shared schema migrations, Docker startup, test discovery, serialized resource locks, or logically ordered setup tests.

Amdahl's law is a guiding model; it does not predict exact times when adding workers shifts contention and resource capacity.

### 4.4. Throughput and Tail Latency

**Throughput** counts tests/scenarios completed per unit time, though do not treat every test as equal weight when durations vary widely. Measure scenarios per minute on a fixed workload, or well-defined weighted workload units.

**Tail latency** must be tracked: p95/p99 suite duration, tests hitting timeouts, DB connection wait times, Kafka consumer assignment, or HTTP stub waits. A setup with fast p50 yet terrible p95 hurts continuous CI flow.

### 4.5. Measure Multiple Runs, Never Cherry-Pick the "Best Run"

Sound benchmarks execute enough runs on equivalent infrastructure, including at least one warm-up when studying steady state. Separate:

- Cold runs: uncached Docker images, uncached Gradle dependencies, cold container starts.
- Warm runs: artifacts/images/caches primed.
- Real CI: mixed cold/warm distribution, queuing, and shared hosts.

Report median, p95, min/max, run count, and benchmark conditions. Claiming "40% faster" from a single run is unreliable, especially on shared CI runners with fluctuating load.

## 5. Resources Are the Real Limit on Concurrency

Integration suites using external dependencies contend on far more than CPU:

| Resource | Bottleneck symptom | Consequence in tests |
|---|---|---|
| CPU cores | CPU near 100%, long runnable queue | JUnit/app threads slow down, tests time out |
| RAM | High peak, GC pressure, OOM kills | JVMs/containers killed, slow startups |
| Disk I/O | Heavy Docker volume fsync/read/write | Slow PostgreSQL commits, slow Kafka logs |
| Network | Packet delay/port exhaustion | HTTP/Kafka timeouts, connection refused |
| HikariCP connections | Threads waiting for connections, active == max | Tests hang despite low DB CPU |
| PostgreSQL `max_connections` | Too many clients already | Context/app startup fails |
| PostgreSQL locks | Lock waits/deadlocks | Rising tail latency, transaction rollbacks |
| Kafka partitions | Consumer concurrency exceeds partition count | Idle threads, zero throughput gain |
| Docker daemon | Many containers pulling/starting together | Slow startups, resource limits hit |
| Local HTTP stubs | One stub sharing mappings/counters | Assertions polluted by peer test data |
| Filesystem/temp | Colliding filenames or global cleanups | Mixed data or premature deletion |

### 5.1. Do Not Look Only at CPU

A suite at 30% CPU can still crawl because threads sit waiting on DB row locks, Hikari pools, network I/O, or Docker startup. Conversely, 95% CPU is not necessarily bad if latency stays stable, timeouts are zero, and the machine is dedicated to the test workload.

Measure **wait times** and **timeout counts** alongside resource utilization. For PostgreSQL, inspect active/waiting sessions, lock waits, and query latency. For HikariCP, inspect active/idle/pending counts and acquisition time. For Kafka, inspect consumer lag, rebalances, and partition assignments rather than broker CPU alone.

### 5.2. Calculate the DB Connection Upper Bound Ahead of Time

Suppose:

- 3 test JVM forks.
- Each JVM starts 2 distinct Spring contexts.
- Each context has a Hikari pool with `maximumPoolSize=8`.
- Potential test-application connections reach up to $3 \times 2 \times 8 = 48$.

Add service container, CLI, and monitoring connections, then compare against PostgreSQL `max_connections`, reserved connections, and practical limits. Pool size is a cap, not always-open connections, yet calculating the upper bound exposes configs poised for saturation.

### 5.3. Shared Containers Do Not Mean Isolated Data

Sharing one PostgreSQL Testcontainer saves startup and RAM; yet all tests on that container still share the database engine, tables, locks, and connection limits. Isolation may still require separate schemas, separate databases, proper transactions/cleanup, or per-test namespaces.

Spinning up a separate container per test boosts isolation at the expense of startup, disk, and memory. No single answer fits all suites; benchmark against your workload and correctness goals.

## 6. Stability: Flakiness Is the Cost of Parallelism

A flaky test produces inconsistent pass/fail results when code and expected inputs have not changed. Parallelism can uncover pre-existing races or create new contention leading to timeouts.

### 6.1. Typical Causes

- Two tests updating a fixed fixture row like `order_id='IT-1'`.
- An `@AfterEach` running `TRUNCATE` while another test holds active rows.
- Two tests sharing a Kafka consumer group and competing for partition assignments.
- A shared WireMock stub reset mid-call by another test.
- Concurrent writes to a static mutable cache/counter.
- Tests sharing a port, file path, or Redis key.
- Test awaiting only broker ACK and immediately asserting the consumer's DB.
- Global Spring context marked dirty while another test uses it.
- Starved DB connections/CPU causing Awaitility deadlines to expire.
- Random fixtures using unlogged seeds, making failures hard to reproduce.

### 6.2. Suite-Wide Flake Probability Scales Rapidly

Assuming each test has an independent flake probability $p$ across $n$ tests, the probability of at least one flake is:

\[
P(\text{suite flake})=1-(1-p)^n
\]

At $p=0.005$ (0.5%) and $n=200$, that probability is roughly **63.3%**. The formula assumes independent events and uniform probabilities, which rarely holds strictly; it illustrates why small per-test flake rates erode confidence across the whole CI pipeline.

### 6.3. Retries Can Mask Regressions

Enabling automatic retries lowers red-build frequency, yet you must track separately:

- First-attempt failure rate.
- Pass-after-retry rate.
- True deterministic regression rate.
- Infra failure rate.
- Rerun cost and time-to-trusted-green.

Never claim "99.9% suite stability" from final passes after three retries. A test failing 10% on first attempt and passing on retry still wastes time and can hide real race logic.

### 6.4. Random Ordering and Repeat Runs

Suites should be tested under varied execution orders, varied parallelism levels, and across multiple CI agents when sensible. Failures appearing only when Test B follows Test A usually signal state contamination. Failures appearing only at high concurrency usually involve races, shared-resource contention, or tight timeout assumptions. Preserve seeds, suite order, and worker IDs on failure to reproduce.

## 7. A Credible Parallelism Benchmarking Process

Do not flip on 16 workers and take one timing. Run a **controlled experiment** with goals, independent variables, resource signals, and acceptance criteria.

### 7.1. Fix a Representative Workload

A measurement workload might cover:

- Web integration: `@SpringBootTest` + `MockMvc`/`WebTestClient`.
- Persistence: Spring Data JPA/JDBC + PostgreSQL Testcontainers.
- Kafka: real producers/consumers and event-processing assertions.
- External HTTP services: real HTTP clients + local HTTP stubs.
- Workflows: API → DB → messaging → projection.

Never benchmark only on the easiest subset and extrapolate to the full suite. Persistence and messaging wait on resources differently from pure controllers. Record commit SHA, JDK version, Gradle/Maven version, Testcontainers version, Docker daemon, CPU/memory quotas, and test counts.

### 7.2. Vary One Parameter at a Time

Define experimental profiles:

| Run profile | JUnit threads per fork | Test JVM forks | CI shards | Goal |
| --- | ---: | ---: | ---: | --- |
| P0 | 1 | 1 | 1 | Sequential baseline |
| P1 | 2 | 1 | 1 | Evaluate same-JVM concurrency |
| P2 | 4 | 1 | 1 | Evaluate thread contention |
| P3 | 4 | 2 | 1 | Evaluate added JVM startup and DB pools |
| P4 | 4 | 2 | 2 | Evaluate load split across agents/jobs |

This table is illustrative. You can test parallelism 8 or 16 on larger infra, provided you measure. Keep workload, code, images, database schemas, and test selection constant. With multiple shards, measure total pipeline time and CI machine cost too; one shard's critical path does not capture total cost.

### 7.3. Collect the Same Metrics per Profile

Record per run:

~~~yaml
profile: P2
commitSha: 1234567
junitThreads: 4
forks: 1
shards: 1
testCount: 600
durationSeconds: 310
pipelineSeconds: 385
failedTests: 0
retriedTests: 0
peakMemoryMiB: 3584
cpuLimitCores: 4
dbMaxConnections: 80
dbConnectionWaitCount: 0
kafkaRebalanceCount: 1
infrastructureErrors: 0
~~~

This is an illustrative metric payload, not default output from JUnit or Gradle. Integrate reporters, metric exporters, or CI observability for real numbers. Never store secrets, raw customer data, or access tokens.

### 7.4. Analyze Distributions Rather Than Single Runs

For each profile, run multiple iterations preserving per-run records. Compute:

- Median and p95 wall-clock.
- Median speedup vs. baseline.
- Parallel efficiency and marginal gain per added worker.
- Peak and median resource utilization.
- Counts of aborted runs, timeouts, OOMs, container startup errors.
- First-attempt pass rate and pass-after-retry rate.
- Time-to-trusted-green, including retries where applicable.

Individual runs may hit cold caches, Docker image pulls, or noisy agents. Label warm/cold runs and exclude outliers strictly under a pre-stated policy—never drop slow runs merely because they look bad.

### 7.5. Define Acceptance Criteria Up Front

For example: raise concurrency only if median wall-clock drops by at least 15%, p95 rises by no more than 10%, peak RAM stays below 75% of agent limits, zero OOMs occur, and first-attempt pass rate does not drop meaningfully. These are **example thresholds**, not universal mandates. High-reliability pipelines may set tighter rules; nightly stress runs prioritize exposing breaking points over minimizing pipeline latency.

## 8. Deliberately Configuring JUnit Jupiter Parallel Execution

JUnit Jupiter configures parallel execution via `junit-platform.properties` in test resources or matching system properties.

### 8.1. Fixed Four-Worker Example

~~~properties
# src/test/resources/junit-platform.properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
~~~

Meaning:

- `parallel.enabled` allows JUnit Jupiter to use parallel execution.
- `mode.default` sets the default mode for eligible test methods/nodes.
- `mode.classes.default` allows top-level test classes to run concurrently.
- `strategy=fixed` and `fixed.parallelism=4` set target parallelism.

This is not a guarantee that **exactly four threads are active at every instant** or that at most four tasks produce side effects simultaneously. JUnit scheduling, nested tests, blocking tasks, dynamic/parameterized tests, and engine versions affect behavior. Measure actual concurrency via logs/metrics when drawing conclusions.

### 8.2. Locking Unsafe Resources

For a test that must mutate an unisolatable shared resource:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class LegacyGlobalConfigIT {

    @Test
    @ResourceLock(
        value = "legacy-global-config",
        mode = ResourceAccessMode.READ_WRITE
    )
    void modifiesGlobalConfiguration() {
        // Mutate global state, then restore.
    }
}
~~~

`@ResourceLock` synchronizes tests inside the JUnit execution engine **in the same JVM** sharing that resource key. It is **not a distributed lock** and does not protect tests in another JVM fork, CI shard, or pipeline. If the shared resource is an external database, isolate data or coordinate at the infrastructure layer rather than relying on the annotation.

### 8.3. Disabling Concurrency for Specific Tests

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

@Execution(ExecutionMode.SAME_THREAD)
class LegacySequentialIntegrationIT {

    @Test
    void modifiesSingletonWithoutParallelSafeContract() {
        // Keep sequential within the appropriate scope.
    }
}
~~~

Do not turn all tests into `SAME_THREAD` merely to make the suite green—that is a temporary band-aid. The long-term goal is isolating fixtures and side effects so most tests run safely in parallel. For a class that must never run concurrently with any other JUnit class in the same JVM, consider `@Isolated` (per JUnit version support), noting it likewise does not coordinate across JVMs/shards.

### 8.4. Test Instance Lifecycle and Static State

With `@TestInstance(PER_CLASS)`, methods share fields on the same instance; if run concurrently, all mutable fields must be thread-safe or state-separated. `@BeforeEach` also does not isolate a static map per method. Static singleton fixtures, global mocks, and in-memory caches are frequent sources of flakiness.

**Rule:** test methods in the same JVM must never assume exclusive ownership of static mutable fields, system properties, JVM timezone, temporary directories, or shared in-memory mock state.

## 9. Gradle/Maven Forks and JUnit Threads: Controlling the Concurrency Product

In Gradle, test forks are configured on the `Test` task. Groovy DSL example:

~~~groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
    maxParallelForks = 2

    systemProperty(
        "junit.jupiter.execution.parallel.enabled",
        "true"
    )
    systemProperty(
        "junit.jupiter.execution.parallel.config.strategy",
        "fixed"
    )
    systemProperty(
        "junit.jupiter.execution.parallel.config.fixed.parallelism",
        "4"
    )
}
~~~

Two forks × four JUnit threads gives **up to roughly eight test worker slots** before other constraints. Gradle may spawn fewer forks depending on test distribution, worker limits, or class counts. Each fork maintains its own JVM heap, GC, Spring contexts, and pools.

In Maven Surefire/Failsafe, `forkCount` and `reuseForks` govern JVM forks. JUnit Jupiter parallel properties pass via JUnit platform/system properties. Never conflate legacy Maven provider parallel scheduling with JUnit Jupiter configuration without verifying your plugin version.

### 9.1. Why Do Forks Drive RAM Up So Quickly?

An integration-test JVM loads:

- Spring application context and bean graph.
- JPA/Hibernate metadata and caches.
- Kafka clients and HTTP client pools.
- HikariCP pools.
- Test frameworks, fixtures, and generated classes.

Multiplying forks multiplies much of this memory footprint. JVM heap limits are not total process memory: add metaspace, thread stacks, native memory, and Docker containers. Measure real RSS/container memory to avoid OOMs on CI agents.

### 9.2. When to Increase Forks vs. Threads

Forks help isolate static/JVM state or bypass single-JVM CPU bottlenecks, yet they do not isolate shared DB/Kafka/Redis instances. Threads save JVM startup cost and allow Spring TestContext reuse, yet expose thread-safety and contamination issues sooner when static state exists.

Choose based on root bottlenecks and isolation needs; never treat forks as a "cure-all for every flake."

## 10. Spring TestContext Cache and Context Startup Cost

A `@SpringBootTest` can spend significant time loading contexts, initializing DataSources, running Flyway migrations, starting Kafka listeners, HTTP clients, and background schedulers. The Spring TestContext cache cuts this cost by reusing contexts with equivalent configs **within the same JVM**.

### 10.1. When Caching Pays Off

When many tests share application configuration and consistent dependency lifecycles, context reuse cuts startup time sharply. As distinct context configurations proliferate, cache reuse drops, memory climbs, and suite startup lengthens.

Factors splitting contexts include:

- Inconsistent `@ActiveProfiles`.
- Differing `@TestPropertySource` or dynamic properties.
- Differing mocks/spies and context customizers.
- Differing nested test configurations.
- Differing HTTP/Kafka client wiring.

Avoid giving every method its own `@SpringBootTest(properties=...)` out of convenience. If every test boots a fresh context, adding parallelism turns into a race to start Spring contexts.

### 10.2. Lifecycle Risks with Testcontainers

Failure scenario:

1. Test class A starts a `static @Container` PostgreSQL, and the Spring context is cached.
2. After class A, the JUnit Testcontainers extension stops the container.
3. Class B has an equivalent Spring context cache key and reuses the context.
4. The Hikari pool in that context still points at the stopped port.
5. Class B's tests fail with `connection refused` despite valid business code.

Fixes depend on design: align container lifetime with context caching (managed suite/singleton lifecycle), mark `@DirtiesContext` to prevent reusing a context whose dependency vanished, or separate context configurations per container lifecycle. Never overuse `@DirtiesContext`, as cache eviction slows suites noticeably.

### 10.3. Never Start/Stop Contexts Under Other Active Tests

With concurrent classes in one JVM, one class triggering `@DirtiesContext` can collide with another class actively using that cached context. Depending on lifecycle/version, beans, pools, or listeners may shut down mid-test. Group tests with special context lifecycles or run them serially/in separate isolation scopes.

### 10.4. Standardized Profiles for Integration Tests

Maintain a small set of well-defined profiles such as:

- `integration-db`: real PostgreSQL, skips unneeded messaging components.
- `integration-messaging`: Kafka + DB, real listeners.
- `integration-web`: HTTP boundary + targeted database.
- `integration-full`: end-to-end workflows across dependencies.

Each profile enables only the boundary under test; avoid booting the full topology for every repository test. Yet never mock away real beans to the point of losing the behavior you meant to verify.

## 11. Testcontainers: Choosing Sharing Scope and Measuring Cost

### 11.1. Per-Method, Per-Class, or Per-Suite Containers?

| Scope | Pros | Trade-offs |
|---|---|---|
| Per method | High isolation, easy reasoning | Huge startup cost across hundreds of tests |
| Per class | Balances isolation and cost | Context cache and container lifecycles must align |
| Per suite/JVM | Strong reuse, minimal startup | Requires namespacing/cleanup and contention control |
| Shared external test infra | Low startup, scales independently | Drift, noisy neighbors, hard ownership and cleanup |
| CI shard-local containers | Cross-shard isolation | More Docker resources and duplicated startups |

Testcontainers reuse behavior can differ between local dev and CI; never assume container reuse fits CI by default. Static `@Container` fields typically follow a per-class lifecycle in the JUnit extension; check your exact version/annotations and Spring context cache interaction.

### 11.2. Example: Single PostgreSQL Testcontainer Serving Multiple Tests in a Class

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrdersPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Test
    void createsOrderUsingRealPostgres() {
        // Call real repository/service and inspect DB.
    }
}
~~~

This skeleton requires matching application beans/migrations. It does not by itself prove tests are parallel-safe: methods in the class still need separate data and proper cleanup. If another class reuses the context after the container stops, align lifecycles/caching as in Section 10.

### 11.3. Docker Startup and Image Pulls Are Part of the Benchmark

Measure separately:

- Containers created/started.
- Time from start to ready.
- Peak CPU/RAM/volume disk usage.
- Docker image pulls (cold starts).
- Startup failures/port conflicts.
- Cleanup duration and resource leaks.
- Percentage of tests impacted by slow broker/DB bootstraps.

A suite with fast test execution yet 30 PostgreSQL startups wastes resources and inflates p95 CI latency. Optimize the entire critical path.

## 12. Designing Isolation to Run in Parallel Without State Contamination

### 12.1. Database Fixture Isolation

Use a unique business key per test:

~~~java
String orderId = "it-" + UUID.randomUUID();

jdbc.update(
    "INSERT INTO orders(order_id, state) VALUES (?, ?)",
    orderId, "CREATED"
);

// Assert only data belonging to this orderId.
var state = jdbc.queryForObject(
    "SELECT state FROM orders WHERE order_id = ?",
    String.class, orderId
);

// Clean up exact owner.
jdbc.update(
    "DELETE FROM orders WHERE order_id = ?",
    orderId
);
~~~

Ensure cleanup runs in `finally` or `@AfterEach` respecting foreign keys. If background consumers process related events, await completion/quiescence or use disposable DBs so consumers do not write back after cleanup.

Avoid `TRUNCATE orders`, unfiltered `DELETE FROM orders`, or global sequence resets while other tests run.

### 12.2. Kafka Fixture Isolation

- Test broker/consumer groups use unique topics/group IDs per scope.
- Events carry distinct event IDs and aggregate IDs.
- When testing an application listener with a fixed group, namespace the topic/context or isolate the Kafka container per suite; giving a test probe a fresh group ID does not isolate the application listener.
- Never assert "topic has exactly one record" on a shared topic where multiple tests publish.
- Await consumer assignment when tests rely on readiness; never sleep to guess startup.
- For retries/DLTs, await business completion markers rather than just broker ACKs.

### 12.3. Redis/Caches and HTTP Stubs

Use per-run/test Redis key prefixes or dedicated databases where supported. Never call `FLUSHALL` on shared Redis. For WireMock/mock HTTP servers, use dedicated instances/ports/mappings for concurrent tests or match requests by correlation IDs, avoiding global resets while peers make calls.

### 12.4. Files, Ports, System Properties, and Clocks

Use `@TempDir` or dedicated temp directories, dynamically bound ports, and clock abstractions so each test has independent data and timing. Avoid `System.setProperty`, `TimeZone.setDefault`, and static mutable globals across concurrent methods, or apply proper isolation/locking. Resource locks protect only within one JUnit JVM, not across CI shards.

### 12.5. Cleanup Does Not Replace Isolation

Even when every test cleans up, two tests sharing a fixed order ID collide **before** cleanup runs. Establish distinct ownership first, then clean up by owner. In async workflows, ownership persists until all side effects finish or resources are safely torn down.

## 13. A JUnit Test Verifying Fixture Isolation Under Concurrent Methods

To evaluate parallel execution, maintain tests **explicitly engineered to be safe concurrently**. The example below uses real PostgreSQL via Spring Boot/Testcontainers, repeating a simple test where each invocation creates its own `orderId` and deletes only its own row.

### 13.1. Dedicated Schema Table for the Probe

Include this table in module test migrations, run **once before tests start**—never create/drop schemas mid-parallelism:

~~~sql
CREATE TABLE order_test_probe (
    order_id VARCHAR(120) PRIMARY KEY,
    state VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

### 13.2. Isolated-Data Stress Test

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.RepeatedTest;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@Tag("integration")
@SpringBootTest
@Execution(ExecutionMode.CONCURRENT)
class ParallelFixtureIsolationIT {

    @Autowired JdbcTemplate jdbc;

    @RepeatedTest(40)
    void eachExecutionOwnsOnlyItsRows() {
        String id = "it-order-" + UUID.randomUUID();

        try {
            assertThat(jdbc.update(
                """
                INSERT INTO order_test_probe(order_id, state)
                VALUES (?, 'CREATED')
                """,
                id
            )).isEqualTo(1);

            String state = jdbc.queryForObject(
                """
                SELECT state FROM order_test_probe
                WHERE order_id = ?
                """,
                String.class, id
            );
            assertThat(state).isEqualTo("CREATED");

            assertThat(jdbc.update(
                """
                UPDATE order_test_probe SET state = 'PAID'
                WHERE order_id = ?
                """,
                id
            )).isEqualTo(1);

            String updated = jdbc.queryForObject(
                """
                SELECT state FROM order_test_probe
                WHERE order_id = ?
                """,
                String.class, id
            );
            assertThat(updated).isEqualTo("PAID");
        } finally {
            jdbc.update(
                "DELETE FROM order_test_probe WHERE order_id = ?",
                id
            );
        }
    }
}
~~~

This assumes the Spring context is wired to PostgreSQL Testcontainers or a configured test DB with migrations applied. `@RepeatedTest` is not a formal throughput benchmark (very short operations are dominated by framework overhead), yet it quickly exposes contamination when many invocations hit the table concurrently.

**Limitation:** this verifies only `orderId`-scoped ownership; it does not verify APIs, Kafka consumers, or DB isolation anomalies. To verify business workflows, invoke real controllers/services and assert matching side effects.

### 13.3. Test Both Isolated and Full-Suite Execution

Passing 40 repetitions inside its own class does not prove another class will not `TRUNCATE` the table. Run alongside all classes sharing the `DataSource`, across multiple orders and concurrency levels. If flakes appear only alongside another class, look for shared cleanup, static mutable state, or background jobs.

Never insert `Thread.sleep` to raise collision odds and call that deterministic. Use barriers/latches in dedicated stress scenarios to force specific races, while relying on resource ownership for everyday isolation.

## 14. Measuring Actual Concurrency Within a JVM

Setting `parallelism=8` does not mean eight tests run concurrently at all times. JUnit may wait on locks, classes may run serially, or workers may stall on startup/brokers. Instrument active test counts.

### 14.1. Illustrative JUnit Jupiter Extension

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.extension.AfterEachCallback;
import org.junit.jupiter.api.extension.BeforeEachCallback;
import org.junit.jupiter.api.extension.ExtensionContext;

public final class ParallelTestProbe
        implements BeforeEachCallback, AfterEachCallback {

    private static final AtomicInteger ACTIVE =
        new AtomicInteger();

    private static final AtomicInteger PEAK =
        new AtomicInteger();

    private static final ConcurrentHashMap<String, Long> START =
        new ConcurrentHashMap<>();

    @Override
    public void beforeEach(ExtensionContext context) {
        START.put(context.getUniqueId(), System.nanoTime());

        int now = ACTIVE.incrementAndGet();
        PEAK.accumulateAndGet(now, Math::max);
    }

    @Override
    public void afterEach(ExtensionContext context) {
        Long started = START.remove(context.getUniqueId());
        int remaining = ACTIVE.decrementAndGet();

        if (started != null) {
            long elapsedMs =
                (System.nanoTime() - started) / 1_000_000;

            System.out.printf(
                "TEST_PROBE id=%s durationMs=%d " +
                "activeAfter=%d peakActive=%d%n",
                context.getUniqueId(),
                elapsedMs,
                remaining,
                PEAK.get()
            );
        }
    }
}
~~~

Applying to a test class:

~~~java
@ExtendWith(ParallelTestProbe.class)
class ParallelDatabaseIT {
    // Test methods...
}
~~~

This is a **minimal probe**:

- Counts activity within **one JVM**; separate forks and CI shards do not share static counters.
- Measures from JUnit `BeforeEachCallback` to `AfterEachCallback`, excluding discovery, Docker startup, or full pipeline overhead.
- If exceptions or extension ordering skip callbacks, use a robust listener/reporter to avoid skewed counts.
- Heavy concurrent logging can perturb performance; enable only during benchmarks and emit structured summaries for large suites.
- Never log sensitive test data or credentials.

For accurate metrics across JVMs/forks, use a JUnit Platform `TestExecutionListener`/CI reporter paired with PID/process metrics and sufficiently synchronized timestamps.

### 14.2. Correlating Resource Metrics with Test Timestamps

Capture:

- JVM CPU time, thread count, heap/GC, process RSS, and JVM thread dumps on stalls.
- Docker container CPU, peak memory, and block I/O.
- HikariCP active/pending counts and acquisition latency.
- PostgreSQL sessions/locks/query durations.
- Kafka consumer lag/rebalances/assignments.
- CI agent CPU quotas, RAM limits, and disk pressure.

On benchmark timelines, align spikes in p95 with connection pool exhaustion or container startup storms. A job-wide average CPU graph easily masks peaks and deadlocks.

## 15. Verifying Stability with Repeat Runs and Negative Assertions

A single pass does not prove a parallel configuration safe. Measure **first-attempt pass rate** across multiple runs and specific failure modes.

### 15.1. Verification Matrix

| Scenario | How to exercise | Assertion |
| --- | --- | --- |
| Method isolation | Multiple invocations in same class | Zero colliding fixture IDs; every row matches owner |
| Class isolation | Multiple `@SpringBootTest` classes in one JVM | No premature data or context deletion |
| Fork isolation | Multiple JVM forks | Zero colliding paths/ports/topics or global DB usage |
| CI shard isolation | Multiple parallel jobs | One shard never resets another's resources |
| Order dependence | Shuffle/randomize execution order | Every test stays independent of prior tests |
| Kafka consumer readiness | Slow listener startup | Test awaits assignment/processed marker |
| External HTTP stub | Concurrent requests with distinct mappings | Never receives another test's response |
| DB pool saturation | More requests than pool size | Controlled timeouts, no infinite hangs |
| Restart/rebalance | Consumer transfers partition ownership | Business effect stays idempotent |
| Slow container startup | Increase readiness delay | Test waits on proper readiness signal |
| Failure cleanup | One test fails mid-transaction | Other tests keep their fixtures |
| Cancellation | CI cancels mid-test | Teardown/containers leave no long-lived orphans |

### 15.2. "Zero Errors" Must Be Explicitly Measured

Important assertions go beyond HTTP 200 or expected rows. Also verify:

- No duplicate rows in business tables when events replay.
- No Kafka records accidentally consumed by another test.
- No background consumer writing data after fixture cleanup.
- No stale static state lingering from earlier tests.
- No Hikari connection leaks accumulating active connections across iterations.
- No orphaned Testcontainers resources after the job.
- No prolonged retry loops hiding behind a green test.

Negative assertions need proper completion barriers. Sending an async message and immediately querying "zero duplicates" can pass before the duplicate arrives. Wait for all events or a consumer checkpoint/barrier before asserting **non-occurrence**.

### 15.3. Separating Functional Failures from Resource Failures

| Symptom | Likely root category | Investigation direction |
| --- | --- | --- |
| Wrong business row count | Fixture contamination or missing idempotency | IDs, cleanup scopes, event IDs |
| HTTP 404 only in parallel | Data deleted by another test | Trace lifecycle/cleanup |
| Hikari connection timeout | Pool/DB connection saturation | Active/pending, query/lock waits |
| Kafka `RebalanceInProgress` | Group conflicts or unstable consumers | Group/topic/partition ownership |
| Port already in use | Fixed ports or stale processes | Use random ports, inspect processes |
| OOM kill or exit 137 | Memory quota exceeded | JVM + Docker RSS peaks |
| Unusual assertion timeout | Slow dependency or missing async barrier | Provider health/lag, await predicates |
| Deadlock detected | Transaction lock ordering/race | PostgreSQL lock graph, SQL ordering |
| Mockito verification mismatch | Shared mock instance/counter | Test scope, Spring context |
| Fails in suite, passes alone | Cross-test state/shared resources | Pairwise isolation checks, fixtures |

Never "fix" a functional race by raising all timeouts. Raising timeouts is justified only when business assertions are right, latency budgets fall short, and evidence backs it up.

## 16. Optimizing the Critical Path Instead of Merely Adding Threads

When tests vary widely in duration, total wall-clock is capped by **the slowest tests and sequential portions**.

Suppose 12 tests exist: two take 90 seconds, ten take 8 seconds. Four workers cannot finish under 90 seconds unless those two slow tests are split or optimized, no matter how many workers you add. Short tests pack into other workers while two long-running tests dictate the critical path.

### 16.1. Optimization Moves by Bottleneck

| Bottleneck | Better adjustment |
|---|---|
| Excessive container startups | Scope-appropriate lifecycle reuse + context cache |
| A few ultra-slow tests | Split scenarios or replace heavy setups; profile |
| DB lock contention | Isolate fixture keys, shrink global transactions |
| Kafka partition bottleneck | Choose test partition topology; don't assume consumer threads help |
| Connection pool exhaustion | Lower concurrency or tune pool/DB with evidence |
| JVM memory pressure | Reduce forks, tune heap/GC, spread shards across agents |
| Slow external stubs | Per-test stub instances or optimize matchers |
| Too many `@DirtiesContext` | Reduce unique contexts, manage lifecycles |
| Test order coupling | Eliminate shared state instead of adding retries |
| Long CI queues | Optimize job/agent scheduling, not just execution time |

### 16.2. Parallelization Does Not Accelerate Every Stage

If total pipeline = 2 min build + 1 min startup + 4 min tests + 1 min reporting, cutting tests down to 2 minutes only drops total time from 8 minutes to 6 minutes—pipeline speedup $8/6 \approx 1.33$, not 2. Distinguish "test execution speedup" from "developer feedback speedup."

### 16.3. Change Test Architecture Before Adding Hardware

If tests boot a full `@SpringBootTest` solely to test a repository query, move them to a focused test slice still using a real DB. If tests need Kafka, keep the real broker—never mock Kafka when verifying delivery/rebalance. Narrowing scope is an architectural choice, never lowering fidelity at the boundary under verification.

## 17. CI Sharding and Scheduling: Faster Can Cost More

Sharding splits a suite into independent groups running across separate agents/jobs. It shrinks the critical path while multiplying environment startups.

### 17.1. Balancing by Test Count Alone Is Insufficient

Example:

- Shard A gets 100 web tests at 0.1 s each.
- Shard B gets 10 Kafka tests at 25 s each.
- Despite fewer tests, Shard B dominates the critical path.

Balance shards using **historical duration** and setup dependencies, not raw test counts. Note that durations shift with infrastructure, context caching, and ordering; splitting by test classes often outperforms splitting individual methods because it preserves context reuse.

### 17.2. Resources Scale by Agent Count

If four CI agents each boot dedicated PostgreSQL and Kafka containers, total containers and storage I/O climb compared to one agent. Measure:

- Critical path and developer feedback time.
- Agent-minutes, CPU-minutes, Docker startup cost.
- Total artifact/cache bandwidth.
- Probability one shard flakes and turns the pipeline red.
- Time to rerun failed shards.
- Impact of noisy neighbors on shared hosts.

Never conclude "sharding halved runtime so cost halved too"—the opposite is often true.

### 17.3. Ownership Boundaries Between Shards

Each shard needs its own namespace when sharing infrastructure. Derive tenant, schema, topic, consumer group, Redis prefix, and temp paths from run/shard IDs. Merge test reports/coverage without overwriting. Never let one cleanup job wipe a shared test cluster while sibling shards remain active.

## 18. Tuning HikariCP, PostgreSQL, and Kafka from Real Data

### 18.1. Do Not Size Pools Solely by JUnit Thread Count

Four JUnit threads do not mean `maximumPoolSize=4` suffices: application web threads, Kafka listeners, async tasks, and migrations also draw connections. Conversely, raising the pool to 50 when PostgreSQL caps at 60 connections across multiple contexts invites saturation.

Monitor:

- Hikari `active`, `idle`, `pending`, `acquisition latency`.
- PostgreSQL active sessions, `max_connections`, lock waits, deadlocks.
- Transaction duration and query p95.
- Actual contexts/forks sharing each pool.
- Connection headroom reserved for migrations/monitoring.

### 18.2. Kafka Concurrency Cannot Exceed Partitions Usefully

A listener container group with `concurrency=8` on a two-partition topic leaves at most two consumers actively processing partitions in that group; the rest do no real work. Raising concurrency to 16 will not multiply broker throughput on that topic. If creating a multi-partition test topic, verify key/ordering contracts; never alter production topology solely for benchmarking.

### 18.3. Watch Contention Between Background Consumers and Tests

With real Kafka, raising JUnit parallelism makes multiple listeners read/write the DB concurrently while spinning up extra thread pools. Measuring CPU/memory on the test JVM alone is incomplete when services run as separate containers; sum Docker dependencies and service processes.

### 18.4. Keep Tuning Reversible

Save pre-change config profiles, baseline metrics, and explicit rollback thresholds. If growing pools/parallelism increases deadlocks, connection waits, or CI failures, revert to the prior profile rather than compensating with bigger timeouts. Keep reliability tests runnable under a sequential profile for debugging.

## 19. Evaluation Matrix: A Configuration Passes Only When All Three Axes Are Acceptable

When approving parallel integration tests, use a matrix with **hard gates**, rather than picking the fastest raw duration.

| Group | Metric | Data source | Suggested criterion |
| --- | --- | --- | --- |
| Speed | Suite execution median | Test task timestamps | Meaningful reduction vs. baseline |
| Speed | Suite execution p95 | Multi-run distribution | No excessive tail-latency jump |
| Speed | End-to-end pipeline time | CI workflow start → finish | Net improvement on critical path |
| Speed | Speedup/efficiency | Baseline vs. parallel times | Marginal return stays worthwhile |
| Resources | Peak process + container RAM | JVM/host/Docker metrics | Safe headroom below hard limit |
| Resources | CPU saturation | Host/quota metrics | No sustained starvation |
| Resources | DB active/pending connections | HikariCP + PostgreSQL | No chronic pool exhaustion |
| Resources | DB lock waits/deadlocks | PostgreSQL metrics | No spike from shared fixtures |
| Resources | Kafka consumer lag/rebalances | Broker/client metrics | No abnormal rebalance churn |
| Resources | Container startup count/time | Testcontainers/Docker logs | Startups do not multiply excessively |
| Stability | First-attempt pass rate | Raw test results | No drop vs. baseline |
| Stability | Flake incidents per N runs | Rerun classification | Zero newly introduced shared-state races |
| Stability | Infra errors/timeouts | Logs, exit codes | Within operational budget |
| Stability | Reproducibility | Rerun same seed/commit | Evidenced and reproducible |
| Stability | Test independence | Isolated, shuffled, full suite | Zero order dependence |

Thresholds should derive from CI SLAs, capacity, and project risk. Claims like "p95 rises <= 10%" are meaningful only with sufficient baseline samples and defined statistical procedures.

### 19.1. Do Not Rely Solely on Means for Long-Tailed Distributions

Suite durations suffer from cold Docker starts, GC, Kafka rebalances, and noisy neighbors. A single outage skews the mean dramatically. Medians capture typical runs, while p95 captures slow runs and reliability. Report both alongside min/max, sample size, and categorized incidents.

### 19.2. Separate Infrastructure Failures from Business Failures

A red run from an unavailable DB differs from a red run caused by a broken order projection. Both hurt CI utility, yet require different fixes:

- Infra: Docker host, resource quotas, database readiness, networking.
- Fixtures: shared rows, static mocks, cleanup races, topic/group collisions.
- Application: transactional bugs, data races, idempotency failures.
- Test design: premature assertions, timeouts lacking completion signals.

Preserve raw outcomes and classify root causes; never silently strip failures out of benchmark samples.

## 20. Case Study: Choosing Four Workers over Eight Despite Eight Having a Faster Median

Suppose a team runs 500 integration tests on identical CI agents (4 vCPU, 8 GiB RAM limit), repeating iterations with pinned Docker images and logging all failures. Numbers below are **purely illustrative**, not a general JUnit/Testcontainers benchmark.

| JUnit workers | Median suite | p95 suite | Peak RAM | Flake/infra failed runs |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 720 s | 760 s | 2.1 GiB | 0.2% |
| 2 | 430 s | 470 s | 3.0 GiB | 0.3% |
| 4 | 285 s | 320 s | 4.5 GiB | 0.5% |
| 8 | 240 s | 610 s | 7.9 GiB | 5.0% |
| 12 | 270 s | 850 s | Over 8 GiB | 11.0% |

### 20.1. Computing Speedup and Efficiency

Using the 720-second sequential baseline:

| Workers | Median speedup | Efficiency |
| ---: | ---: | ---: |
| 1 | 1.00 | 100% |
| 2 | 1.67 | 83.7% |
| 4 | 2.53 | 63.2% |
| 8 | 3.00 | 37.5% |
| 12 | 2.67 | 22.2% |

With eight workers, the 240s median beats four workers by ~45 seconds. Yet peak RAM hugs the hard limit, p95 degrades sharply, and flake/infra failures jump roughly tenfold. Thus **four workers is the sounder choice here**, prioritizing stability and tail latency.

Never conclude "four workers is always optimal for Spring Boot." On a 16 vCPU/32 GiB agent, a different topology, or an independent suite, the sweet spot can shift dramatically.

### 20.2. Root-Cause Analysis Before Buying More Hardware

Hypothetical observations:

- At eight workers, Hikari pending connections spike at peaks.
- PostgreSQL shows multiple queries queued on the same fixture row.
- Kafka listener tests contend on one topic/group inside the same context.
- Docker container startup p95 rises from CPU/RAM pressure.

Ordered steps to try:

1. Isolate fixture rows, topics/groups, and remove global cleanup.
2. Eliminate duplicate Spring contexts and align container lifecycles.
3. Re-measure at four workers on the same workload.
4. Once tests stabilize, try raising DB pools/agent capacity if capacity remains the bottleneck.
5. Re-measure median, p95, and failures; never judge from a single run.

Raising `maximumPoolSize` while tests all update the same order ID just sends more queries into DB locks—never fixing contamination.

### 20.3. Estimating Time to a Trustworthy Green Run

If each independent pipeline run fails from flakes with probability $q$ and must be rerun whole until passing, expected runs in a simple model are:

\[
E[\text{runs}]=\frac{1}{1-q}
\]

At $q=0.05$, mean runs $\approx 1.053$; at $q=0.005$, $\approx 1.005$. That accounts only for rerun execution—ignoring queuing, triage, and lost CI trust. The formula assumes identical failure odds across reruns and ignores correlated failures; do not use it to predict persistent infra outages.

More importantly, a flaky failure can mask a real regression, leading engineers to hit rerun until green without finding the root cause. Quality metrics cannot be replaced by an expected-runs formula.

## 21. Diagnosing Slow or Flaky Parallel Suites with a Fixed Workflow

When a new parallel configuration misbehaves, investigate sequentially to separate **capacity bottlenecks** from **test isolation bugs**.

~~~mermaid
flowchart TD
    START["Parallel run slow/flaky"] --> Q1{"Resource saturation?"}
    Q1 -->|"Yes"| CAP["Measure CPU/RAM/DB connections/locks"]
    CAP --> ACT1["Lower concurrency or fix bottleneck"]
    Q1 -->|"Unclear"| Q2{"Disappears when serial?"}
    Q2 -->|"Yes"| ISO["Audit shared fixtures, static state, topics, mocks"]
    ISO --> ACT2["Isolate ownership or lock resource"]
    Q2 -->|"No"| Q3{"Async readiness issue?"}
    Q3 -->|"Yes"| WAIT["Use assignment/completion barriers"]
    Q3 -->|"No"| TRACE["Trace app invariants and DB state"]
    ACT1 --> RERUN["Rerun same workload and re-measure"]
    ACT2 --> RERUN
    WAIT --> RERUN
    TRACE --> RERUN
~~~

### 21.1. Step 1: Preserve Evidence

Save:

- Commit SHA, test class/method, and test order/seed.
- JUnit workers, JVM forks, CI shards, and agent quotas.
- Docker/Testcontainers image versions and startup times.
- Full exception/root cause, Hikari pending counts, PostgreSQL locks.
- Kafka topic/partition/group/offsets if using messaging.
- Non-sensitive fixture and correlation IDs.
- Suite duration p50/p95 and failed-attempt counts.

Never delete logs of a failed run and tell an engineer "just rerun it"; the race may not surface next time.

### 21.2. Step 2: Pick Discriminating Tests

| Hypothesis | Discriminating experiment |
| --- | --- |
| Shared fixture row | Generate unique IDs + owner cleanup; rerun in parallel |
| Global mock reset | Separate HTTP stub instances/mappings; rerun |
| DB pool exhaustion | Lower workers on same workload; watch pending connections |
| DB lock contention | Query lock waits, use per-test rows; rerun |
| Kafka group collision | Namespace groups/topics per suite, await assignment |
| Stale Spring context | Align container lifetimes with context cache |
| Premature test assertions | Await processed markers/watermarks instead of sleep |
| Memory pressure | Reduce forks, measure RSS/GC/container memory |
| Docker startup storm | Pin images, coordinate startup/controlled reuse |
| Real application race | Use latches and transactions to force deliberate interleaving |

### 21.3. Step 3: Re-Measure on Both Old and New Profiles

Change one condition and repeat multiple times. Report both good and bad runs plus flake rates. If unreliably reproducible, monitor in a reliability/nightly suite before raising parallelism further. A change that "cuts timeouts" fails if it worsens resource pressure simultaneously.

## 22. Practice Lab: Planning Parallel Integration Tests for an Order System

You own an integration module with:

- 120 API tests using `@SpringBootTest` and `WebTestClient`.
- 80 repository/service tests using PostgreSQL Testcontainers.
- 40 Kafka consumer tests using Kafka + PostgreSQL.
- 20 external HTTP tests using WireMock.
- 10 end-to-end workflow tests traversing API → DB → Kafka → projection.

CI machines have 4 vCPU and 8 GiB RAM. Sequential runtime is 14 minutes. PostgreSQL `max_connections=100`. Some tests share order ID `IT-ORDER-1`, some `@AfterEach` methods wipe whole tables, and several Kafka tests share one consumer group.

### 22.1. Tasks

1. Diagram the concurrency layers: JUnit threads, JVM forks, CI shards, app workers, and DB/Kafka resources.
2. Propose a sequential baseline with complete metrics and log metadata.
3. Name three reasons enabling parallelism immediately is unsafe.
4. Design unique fixture IDs and owner-scoped cleanup.
5. Separate Kafka topic/group namespaces for test probes vs. application listeners.
6. Choose a Testcontainers lifecycle strategy and explain trade-offs with Spring context caching.
7. Set up JUnit profiles for 1, 2, 4, and 8 workers holding all else fixed.
8. Estimate the DB connection upper bound from forks × contexts × Hikari pool size.
9. Design a benchmark capturing median, p95, CPU/RAM, pending DB connections, and first-attempt fail rate.
10. Write a JUnit test verifying 40 concurrent insert/update/delete cycles with distinct IDs.
11. Add a negative assertion for consumer duplicates after awaiting a completion marker.
12. Build a decision table for when 8 workers beat median yet worsen p95/flakes.
13. Propose rollback criteria when resource peaks exceed budget.
14. Separate PR-gating suites from nightly soak/repeat suites.

### 22.2. Solution Hints

| Issue | Suitable approach |
| --- | --- |
| Fixed order ID | Replace with `UUID`/run-scoped IDs |
| Global `TRUNCATE` | Owner-scoped cleanup; disposable DB when needed |
| Colliding Kafka groups | Group/topic per test scope, or dedicated cluster |
| Speedup | Compare median $T_1/T_N$ and efficiency $S/N$ |
| RAM peak | Sum JVMs + containers + service processes |
| DB connections | Bound from contexts/pools/forks; measure actual pending |
| Flaky async | Await listener assignment and processed state |
| Long-lived Spring contexts | Align container lifetime or invalidate context properly |
| Slow Kafka workflows | Measure broker/DB bottlenecks rather than adding threads |
| Resource locks | Temporary mitigation for shared JVM state; not cross-fork |
| Sharding | Balance by duration and dependency startup |
| Conclusion | Pick the profile with acceptable stability and tail latency |

### 22.3. Reasoning Questions

**A.** Enabling eight JUnit threads barely speeds up the suite; CPU sits at 40%. Should we raise it to 16?

Not yet. Low CPU suggests tests wait on DB connections, locks, network, or Kafka partitions. Measure wait times and topology first. Raising to 16 likely increases contention.

**B.** A class fails in parallel, passes serially. Adding `@ResourceLock` turns the suite green. Is the bug fixed?

Not necessarily. Resource locks serialize execution within one JVM. Shared fixtures, global cleanups, or application races still exist; locks do not protect across JVM forks or CI shards. Identify the root cause before declaring it fixed.

**C.** Eight workers drop median from 7 to 4 minutes yet raise first-attempt fail rate from 0.5% to 10%. Is this a successful optimization?

No. Factor in p95, reruns, triage cost, and result trustworthiness. Fewer workers or fixing isolation/resource bottlenecks first is likely warranted.

## 23. Review Checklist Before Increasing CI Concurrency

- [ ] Fixed workload and sequential baseline established.
- [ ] JUnit workers, JVM forks, CI shards, and app background concurrency distinguished.
- [ ] Both suite execution time and end-to-end pipeline time measured.
- [ ] Median, p95, run counts, and cold/warm conditions reported.
- [ ] Speedup and parallel efficiency computed on identical workloads.
- [ ] Never judged from the fastest single run alone.
- [ ] Peak JVM/container RSS and CPU quotas monitored.
- [ ] Docker startup, disk I/O, and network contention tracked.
- [ ] DB connection upper bound estimated from forks × contexts × pool sizes.
- [ ] Hikari pending/acquisition times and PostgreSQL locks/deadlocks tracked.
- [ ] Kafka partitions/concurrency and group ownership verified.
- [ ] Every test uses distinct run/test/tenant/operation IDs.
- [ ] Zero global `COUNT`/latest-row queries or shared table `TRUNCATE`s.
- [ ] Static state, singleton beans, system properties, and locale/timezone protected.
- [ ] Spring context cache aligned with container/property lifecycles.
- [ ] `@DirtiesContext` used intentionally, never shutting down still-needed dependencies.
- [ ] `@ResourceLock` never mistaken for a distributed lock.
- [ ] Async assertions use completion/watermark signals and deadlines rather than fixed sleeps.
- [ ] First-attempt pass rate reported separately from pass-after-retry.
- [ ] Repeat runs, random ordering, and failure classification active.
- [ ] Tests verified both alone and across the full suite.
- [ ] One CI shard never cleans up another shard's data.
- [ ] CI budgets account for agent-minutes, p95 latency, and rerun costs.
- [ ] Concurrency chosen by marginal benefit and headroom, not core count alone.
- [ ] Sequential profile available for debugging and rollback plan ready if parallelism breaks.
- [ ] Test reports/metrics carry reproducibility metadata without logging secrets.

## 24. Conclusion: Pick Concurrency for "Fast, Resource-Bounded, and Trustworthy"

Parallel integration tests pay off when they shorten **time to a trustworthy result**, not merely total CPU time on paper. Measure speed via wall-clock, p95, speedup, and critical path. Measure resources via CPU/RAM, container startups, database connections/locks, Kafka partitions, and network I/O. Measure stability via first-attempt pass rate, flake rate, timeouts, isolation defects, and rerun cost.

The practical strategy is **isolate data first, establish a baseline, step up concurrency gradually, watch all three axes, and roll back whenever budgets breach**. JUnit, Spring TestContext, and Testcontainers provide parallel primitives, yet they never eliminate shared-state races automatically or turn a shared DB/Kafka broker into infinite capacity. A solid integration test suite **passes alone, passes across the full suite, reproduces failures cleanly, and remains stable under resource-constrained CI**.
