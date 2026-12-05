# Container Startup Costs in CI

## 1. Optimize Startup Costs—Never Optimize by Skipping Verification

In the **Testcontainers** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, the goal is to verify Spring Modulith boundaries with `ApplicationModules` and dependency rules, while testing module behavior via `@ApplicationModuleTest`, events, databases, and integrations before allowing changes through the **CI quality gate**.

In CI, every PostgreSQL/Kafka/RabbitMQ Testcontainer started incurs cost: checking the Docker runtime, pulling missing images, creating containers, starting processes, waiting for readiness, configuring Spring beans, running migrations, and creating fixtures. When the same container type is recreated across many tests, this overhead can exceed the assertion runtime itself.

**This lesson's question:** how do you measure and reduce the **time until the test actually starts verifying business behavior**, while still running real DBs/brokers, keeping state isolated, and never hiding defects?

### Defining Optimization Scope

| Check | Needs Docker? | Why |
| --- | --- | --- |
| `ApplicationModules.of(Application.class).verify()` | No | Verifies the dependency graph, API packages, and module boundaries. |
| Pure Java business unit tests | No | Does not test SQL dialects or broker delivery. |
| `@ApplicationModuleTest` with fake collaborators | Not necessarily | Tests module behavior, Spring events, or service orchestration. |
| `@ApplicationModuleTest` with real PostgreSQL JDBC | Yes | Catches migration, SQL, constraint, and transaction bugs. |
| Kafka/RabbitMQ externalization and real consumers | Yes | Verifies broker endpoints, serialization, and delivery. |

**Never reduce CI time by replacing real PostgreSQL with H2 if the bugs you need to catch depend on PostgreSQL.** The right optimization is eliminating **redundant** startups, reusing via safe lifecycles, managing image caches, and provisioning infrastructure only for checks that genuinely require it.

## 2. Cost Model: Cold Start, Warm Start, and Critical Path

To investigate slowness, separate these milestones:

```mermaid
flowchart LR
    A["Runner / Docker ready"] --> B["Dependency resolve / compile"]
    B --> C["Image local?"]
    C -->|"No"| D["Pull image layers"]
    C -->|"Yes"| E["Create container"]
    D --> E
    E --> F["Start + wait strategy"]
    F --> G["Spring context bootstrap"]
    G --> H["Datasource / migration / topic"]
    H --> I["Given + test stimulus"]
    I --> J["Wait event / DB state"]
    J --> K["Assertions + cleanup"]
    K --> L["Reports / teardown"]
```

A useful breakdown:

\[
T_{\mathrm{container\_ready}}
\approx T_{\mathrm{image\_pull\;if\;missing}}
+T_{\mathrm{create}}
+T_{\mathrm{start/wait}}
\]

\[
T_{\mathrm{first\_assertion}}
\approx T_{\mathrm{container\_ready}}
+T_{\mathrm{Spring\_bootstrap}}
+T_{\mathrm{migration}}
+T_{\mathrm{fixture}}
\]

This is a **diagnostic decomposition**, not an exact additive formula when operations overlap or containers start in parallel. **CI wall-clock duration** is governed by the *critical path* across dependent steps, not merely the sum of CPU time across all containers.

| Runner State | Characteristic Cost | How to Recognize |
| --- | --- | --- |
| **Cold image cache** | Pulls image/layers before starting | Logs show image download/extract; fresh runner lacking image |
| **Warm image cache** | No re-pull for the same image | `start()` still creates and boots the process |
| **Warm Spring context** | Can skip context/container bootstrap altogether | Context cache hit, container bean still alive |
| **Warm DB process** | Migrations already ran; data/connections remain | **Risk of shared state** across tests |
| **Fresh test process/fork** | Static Spring TestContext cache starts empty | Cache is not shared across JVMs |

### Hypothetical Cost Illustration (Not a Benchmark)

Suppose **24 tests** have an average logic time of **0.3 seconds/test** and PostgreSQL startup takes **8 seconds/start** on a given runner, running **sequentially**:

| Organization | PostgreSQL Starts | Estimated Startup + Logic |
| --- | ---: | ---: |
| New PostgreSQL per test | 24 | `24 × 8 + 24 × 0.3 = 199.2 s` |
| Two Spring contexts with dedicated containers | 2 | `2 × 8 + 24 × 0.3 = 23.2 s` |

These numbers only illustrate **sensitivity to startup count**—they exclude compile, image pulls, migrations, and cleanup, and do not predict actual CI speed. If tests run in parallel, sequential addition **does not** give wall-clock time. Measure after configuration changes.

**Signals to collect:** pull count, container start count, Spring contexts actually created, JVM fork count, migration duration, test logic duration, and p95 slow tail.

## 3. JUnit 5 Measuring Real Container Start and JDBC Readiness Cost

Never measure startup with an ordinary `@Test` after `@Container static` by timing the method: the JUnit extension starts the container **before the method begins**, missing the largest chunk.

To measure `start()` directly, let the test **manage the lifecycle itself**:

```java
package com.acme.testing;

import static org.assertj.core.api.Assertions.assertThat;

import java.sql.DriverManager;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.testcontainers.postgresql.PostgreSQLContainer;

@Tag("integration")
class PostgresStartupCostTests {

    @Test
    void measuresContainerReadyAndFirstJdbcQuery()
            throws Exception {

        long beforeStart = System.nanoTime();
        long afterReady;
        long afterQuery;

        try (PostgreSQLContainer postgres =
                     new PostgreSQLContainer("postgres:17-alpine")
                             .withDatabaseName("startup_cost_test")
                             .withUsername("test")
                             .withPassword("test")) {

            postgres.start();
            afterReady = System.nanoTime();

            try (var connection = DriverManager.getConnection(
                    postgres.getJdbcUrl(),
                    postgres.getUsername(),
                    postgres.getPassword());
                 var statement = connection.createStatement();
                 var result = statement.executeQuery("SELECT 1")) {

                assertThat(result.next()).isTrue();
                assertThat(result.getInt(1)).isEqualTo(1);
            }

            afterQuery = System.nanoTime();

            assertThat(postgres.isRunning()).isTrue();
        }

        long afterClose = System.nanoTime();

        System.out.printf(
                "TC_METRIC container_ready_ms=%d jdbc_query_ms=%d "
                        + "close_ms=%d%n",
                millis(afterReady - beforeStart),
                millis(afterQuery - afterReady),
                millis(afterClose - afterQuery));
    }

    private static long millis(long nanos) {
        return TimeUnit.NANOSECONDS.toMillis(nanos);
    }
}
```

**Required dependencies:** JUnit 5, AssertJ, PostgreSQL JDBC driver, and Testcontainers Java 2.x `org.testcontainers:testcontainers-postgresql` (import `org.testcontainers.postgresql.PostgreSQLContainer`). This test **does not need `@Testcontainers`/`@Container`**: `try-with-resources` owns `close()` even when assertions fail.

### Interpreting the Three Measurements

- `container_ready_ms`: includes Docker image availability/pull (if any), container creation, start, and `PostgreSQLContainer`'s wait strategy. You **cannot** deduce exact image pull duration from this single number alone.
- `jdbc_query_ms`: from when container start returns until after JDBC handshake and `SELECT 1`; includes creating the connection/statement.
- `close_ms`: Java-side container shutdown, not representative of all asynchronous Docker runner cleanup.

The test confirms PostgreSQL **genuinely answers JDBC**; it does not run schema migrations or `@ApplicationModuleTest`. Those downstream steps must be measured separately in the Spring suite.

**How to validate:** run the test on both a clean runner and a cached-image runner, collecting `TC_METRIC` lines alongside image pull logs; compare repeated runs under identical CPU/RAM/runner conditions. Never call the first run on a developer workstation "cold" if `postgres:17-alpine` is already cached locally.

## 4. Designing CI Benchmarks Without False Conclusions

Single measurements are easily skewed by network variance, image caches, CPU throttling, JVM JIT, disk I/O, or parallel jobs. Define **scenarios** before comparing numbers.

| Measurement Group | Held Constant | Primary Metric |
| --- | --- | --- |
| **Cold CI runner** | Fresh runner, image absent, pinned image version | Pull time, `container_ready_ms`, end-to-end job |
| **Warm image cache** | Same image and runner already holding image, still creating new container | `container_ready_ms` without significant pull overhead |
| **Warm context** | Same JVM, matching context cache key, no dirtying of context | Context loads, cache hits/misses, container starts |
| **Multiple containers** | Same DB/broker set and runner resources | Sequential vs. parallel startup wall-clock |
| **Full module suite** | Same test set, fixtures, forks, and CI resources | Job duration, p50/p95, failure rate, rerun count |

### Measurement Collection Checklist

1. Record commit/build config, Docker/Testcontainers/Spring Boot versions, image tags, and runner CPU/RAM.
2. Record runner type: **ephemeral** or **persistent**; whether image cache is pre-populated.
3. Record JVM fork count, concurrency at job/test class/method level, and simultaneous containers.
4. Collect logs for `container.start()`/readiness, Spring context load, Flyway/Liquibase, test methods, and teardown.
5. Run multiple comparable iterations; report **median/p50, p95**, timeout/failure counts, and variance—never just "fastest run."
6. Keep assertions and test data unchanged; optimization must never silently weaken verification.
7. Re-run on a **clean runner** to ensure the setup doesn't rely on stale state.

### Spring Context Cache as a Dedicated Metric Source

Spring Framework stores `ApplicationContext` instances in a **per-JVM static cache**, keyed by configuration, imports, active profiles, property sources, bean overrides, and other customizers. Per the documentation, the default cache holds **32 contexts** using LRU eviction.

Enable cache logging in a test profile or test config:

```properties
logging.level.org.springframework.test.context.cache=DEBUG
```

Inspect **hits/misses** and how many contexts are loaded. `@DirtiesContext` triggers an extra bootstrap later; giving each class a different `@MockitoBean` or test property changes cache keys and increases startups.

**Do not immediately crank up `spring.test.context.cache.maxSize`**: that is only a tuning knob. Confirm cache eviction is truly the bottleneck first; retaining too many contexts increases RAM usage and live container count.

## 5. Reducing Starts with Spring-Managed Containers and Module Contexts

For `@ApplicationModuleTest` tests that genuinely require PostgreSQL, a safe way to cut overhead is **starting the container once per Spring `ApplicationContext`** using Spring Boot `@Bean @ServiceConnection`.

### 5.1. Configuring One PostgreSQL Container for the Shipping Module

`src/test/java/com/acme/shipping/ShippingPostgresITConfig.java`:

```java
package com.acme.shipping;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.postgresql.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class ShippingPostgresITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer postgres() {
        return new PostgreSQLContainer("postgres:17-alpine")
                .withDatabaseName("shipping_test")
                .withUsername("test")
                .withPassword("test");
    }
}
```

To compile, the project must manage a compatible **Spring Boot / Spring Modulith / Testcontainers** version set with `spring-boot-testcontainers`, `testcontainers-postgresql`, `spring-modulith-starter-test`, PostgreSQL JDBC driver, `spring-boot-starter-test`, and the corresponding JDBC/JPA starter.

**Lifecycle traits:**

- `@ServiceConnection` supplies connection details for Spring Boot `DataSource`.
- The container is a **Spring bean**, started before dependent beans and stopped after those beans are destroyed.
- When Spring TestContext reuses the context, the container bean is reused across methods/classes.
- **Do not** add `@Testcontainers`/`@Container` or call `start()/stop()` manually on this bean.
- Reusing the **process** does not wipe DB rows automatically; test data must be independent.

### 5.2. Two Checks in the Same Module Without Creating a Container per Method

`src/test/java/com/acme/shipping/ShippingPostgresModuleTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import javax.sql.DataSource;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(ShippingPostgresITConfig.class)
class ShippingPostgresModuleTests {

    @Autowired DataSource dataSource;
    @Autowired JdbcTemplate jdbc;

    @Test
    void connectsToActualPostgreSql() throws Exception {
        try (var connection = dataSource.getConnection()) {
            assertThat(connection.getMetaData()
                    .getDatabaseProductName())
                    .isEqualTo("PostgreSQL");
        }
    }

    @Test
    void executesSqlOnContainerDatabase() {
        Integer value = jdbc.queryForObject(
                "SELECT 1", Integer.class);
        assertThat(value).isEqualTo(1);
    }
}
```

The two test methods **do not spin up a new PostgreSQL** between them. Spring manages the container per context; confirm actual behavior via DEBUG cache logs and Testcontainers container-start logs.

**Do not assume every `@ApplicationModuleTest` class automatically shares one context.** Differing imports, properties, mock beans, profiles, test bootstrap modes, or JVM forks alter cache keys or prevent context sharing.

### 5.3. Why Can JUnit-Style Containers Slow Down CI?

| Declaration | Start Frequency in Simple Cases | Risk |
| --- | --- | --- |
| Instance `@Container` | Per test method | Highest startup cost with many methods |
| Static `@Container` | Per test class | Fewer starts, yet does not span multiple classes |
| Spring `@Bean @ServiceConnection` | Per created Spring context | Aligns with context caching; still needs DB isolation |
| Manual static singleton | Once per JVM if managed properly | Harder ownership and cross-class state management |
| Experimental `withReuse(true)` | Potentially across JVMs/runs | **Unsuitable for CI**; non-reproducible state |

Spring Boot warns about JUnit `static @Container` **stopping** after Class A while the cached Spring context stays alive and gets reused by Class B. Optimizing startup via a "static container" with mismatched lifecycles can make **CI flaky**, burning more rerun time than it saves.

## 6. Optimizing Image Pulls and Runners: Cold Cache vs. Container Reuse

In every job, container startup also depends on where **Docker image layers** reside:

- **Ephemeral runners:** may pull images on every job unless base images or runner caches include those layers.
- **Persistent runners:** reuse already-pulled image layers, yet require disk quota management and preventing unintended leftover test data.
- **Image registries:** latency, bandwidth, authentication, and rate limits can dominate **cold startup**.
- **Image tags:** pin explicit versions (e.g., `postgres:17-alpine`), never `latest`, to preserve reproducibility.
- **Image pull policy:** Testcontainers defaults to using local Docker cache when present; pull policies govern image fetching, not Spring container reuse.

### Safe Workflow

1. Document the exact **image tags** actually required by tests.
2. On organization-owned/authorized CI runners, configure image caching or managed pre-pull per runner policy.
3. Compare **cold runners** and **warm runners** separately—never merge both into one average.
4. Monitor disk pressure and image tag proliferation; too many slightly different tags defeat caching.
5. Never share **database data volumes** just to reuse a Docker image cache. **Image layer caching** and **reusing running containers/data volumes** are two entirely different mechanisms.

Example pre-pull command **only on runners authorized to use Docker**:

```bash
docker pull postgres:17-alpine
```

This command fetches the image; it **does not** start PostgreSQL or create a test database. To verify its value, measure pre-pull time and **total job duration** separately; shifting the pull into an earlier step of the same job does not by itself shrink total wall-clock time.

### Why Avoid Experimental Reusable Containers in CI?

`withReuse(true)` requires opt-in and deliberately leaves containers running after the program exits. Testcontainers explicitly states it is **experimental and unsuitable for CI**, because stale state, cleanup, and networking cause issues. Reusing **Spring container beans within a single run** is usually the sweet spot: cutting startups while preserving clear lifecycle ownership and shutdown.

**Security:** Docker daemon/socket access in CI is a sensitive privilege. Never pass a production host's Docker socket into jobs running untrusted code, and never run `docker system prune -a --volumes` on a shared daemon to "clean up after benchmarking."

## 7. Parallel Startup: When Does It Cut the Critical Path, and When Does It Backfire?

If a suite needs **independent PostgreSQL and Kafka instances**, sequential startup creates a long critical path:

```text
Sequential (illustrative)
PostgreSQL startup ──────────┐
                             Kafka startup ──────────┐
                                                      Spring bootstrap
```

If they **do not depend on each other**, some Spring Boot versions let **container beans** start in parallel:

```properties
spring.testcontainers.beans.startup=parallel
```

Spring Boot documentation specifies `sequential` as the default and `parallel` as an option for container beans. Set this property intentionally in **test configuration** and re-measure. Do not confuse it with "running JUnit test methods in parallel."

```mermaid
flowchart TB
    A["Spring test context"] --> B["PostgreSQL container startup"]
    A --> C["Kafka container startup"]
    B --> D["JDBC DataSource / migration"]
    C --> E["Kafka client / topics"]
    D --> F["Module test ready"]
    E --> F
```

### Conditions for Enabling Parallel Startup

- Dependencies are genuinely independent; neither service must be **ready** before the other starts.
- Runners have ample CPU, RAM, network bandwidth, and Docker capacity.
- Avoid launching too many simultaneous brokers/DBs that **contend for resources** and time out.
- Configuration does not accidentally spawn extra Spring contexts by varying properties across classes.
- Both p50/p95 metrics and failure rates improve over sequential runs.

**Do not blindly enable** parallel container startup for every suite without testing. On low-CPU/RAM runners, booting 4 PostgreSQL + 4 Kafka containers simultaneously can run **slower** due to contention and increase flakiness.

### Three Types of Parallelism to Distinguish

| Layer | Example | What Must Be Controlled |
| --- | --- | --- |
| **Parallel container beans** | `spring.testcontainers.beans.startup=parallel` | Startup independence and Docker resources |
| **Parallel JUnit methods/classes** | JUnit Jupiter parallel execution | Shared data, Spring contexts, listeners, and test order |
| **Parallel CI jobs/JVM forks** | Multiple runner jobs / build workers | Image caches, RAM, volumes/networks, unshared Spring caches across JVMs |

Testcontainers' JUnit Jupiter extension is documented as tested only with **sequential test execution**; parallel execution via the extension is not officially supported. Never treat "tests passed once in parallel" as proof of thread-safety for that setup.

**Measuring the gain:** compare wall-clock duration from before the first container starts until **both dependencies are ready**, rather than adding overlapping log durations and calling it CI wall-clock time.

## 8. Optimizing Migrations and Fixtures Without Weakening Module Tests

A ready container does not mean the Spring context has finished bootstrapping:

- JDBC drivers/connection pools still must connect.
- Flyway/Liquibase may execute multiple migrations.
- Bean wiring and listeners must initialize.
- Kafka topics/consumer groups must be prepared.
- Given fixtures for tests must be inserted/committed in proper transactions.
- Async event processing needs its own deadline to observe final state.

### What to Do Before Optimizing

| Operation | Sensible Optimization | Avoid |
| --- | --- | --- |
| **Migrations** | Run the real production migration chain; clean-DB test group uses its own DB/schema | Skipping migrations/constraints just to shave seconds |
| **Fixtures** | Insert only needed test records; key setup by unique ID | Seeding an entire production dump per method |
| **DB cleanup** | `DELETE ... WHERE business_key = ?` when tests share a DB | `TRUNCATE` on a whole table used by other tests |
| **Async assertions** | `Scenario.andWaitForStateChange` on committed state | `Thread.sleep(...)` or waiting only on input events |
| **Wait strategies** | Readiness appropriate to the DB/broker | Replacing health/protocol checks with port-only to be "faster" |
| **Test scope** | Minimum sufficient `@ApplicationModuleTest` module scope | Expanding to `ALL_DEPENDENCIES` without reason |
| **Brokers** | Boot Kafka/RabbitMQ only for external delivery tests | Kafka containers in unit/architecture tests |

### Example of a Business Check Waiting for the Right State

Suppose the `shipping` module defines `ShipmentRequested(UUID id)` (public event contract), an `@ApplicationModuleListener` writes to `shipment_requests(id, state)`, and `ShipmentRepository.statusOf(UUID)` queries committed state. These are **application-provided classes**, not Testcontainers classes.

```java
@Test
void eventEventuallyProducesCommittedState(Scenario scenario) {
    UUID id = UUID.randomUUID();

    scenario.publish(new ShipmentRequested(id))
            .andCleanup(() ->
                    transactions.executeWithoutResult(tx ->
                            shipments.deleteById(id)))
            .andWaitAtMost(Duration.ofSeconds(8))
            .forStateChange(
                    () -> shipments.statusOf(id),
                    status -> status.filter("READY"::equals)
                            .isPresent())
            .andVerify(status ->
                    assertThat(status).contains("READY"));
}
```

This snippet lives inside an `@ApplicationModuleTest` injecting `TransactionTemplate transactions` and `ShipmentRepository shipments`, importing `java.util.UUID`, `java.time.Duration`, `org.springframework.modulith.test.Scenario`, and AssertJ. This is **business verification**, not container startup measurement.

**Why does this directly impact CI cost?**

- Replacing condition waits with `Thread.sleep(3000)` across 100 tests wastes fixed sleep time even when listeners finish early.
- If predicates don't filter by `id`, another test's row in a reused container can trigger a false pass.
- If JUnit `@Transactional` rolls back the test-managed transaction while the listener committed in its own transaction, skipping cleanup slows down or destabilizes subsequent runs.
- Setting timeouts too short merely to "optimize" triggers expensive CI reruns; base timeouts on real latency distributions.

### Never Conflate Deadlines

**Container startup timeout** governs when infrastructure is considered ready. **Scenario business timeout** governs the window after a stimulus within which state/events must appear. Neither deadline replaces the other, and both should be measured and logged separately.

## 9. Cost- and Risk-Aligned Quality Gates: Don't Drop Critical Defect Classes

An illustrative pipeline structure:

```mermaid
flowchart TD
    A["Commit / Pull request"] --> B["Compile + unit tests"]
    B --> C["ApplicationModules.verify()"]
    C --> D["Containerless @ApplicationModuleTest"]
    D --> E["PostgreSQL container tests"]
    E --> F["Kafka/RabbitMQ tests when contracted"]
    F --> G["Quality gate PASS"]
```

Separate architecture test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

Replace `Application.class` with your real Spring Boot application class. This test needs no Docker; never force it to wait on PostgreSQL merely because everything lives in one integration suite.

### Designing Layers Around Time Budgets

| Layer | Suggested Cadence | Largest Cost | Gate to Preserve |
| --- | --- | --- | --- |
| Unit + architecture | Every PR/commit | JVM/compile | Must stay fast, Docker-free |
| Containerless module tests | Every PR/commit | Spring bootstrap | Module dependencies and event behavior |
| PostgreSQL container | Every PR or risk-mandated CI stage | Pull, DB startup, migrations | SQL dialects, constraints, transactions |
| Broker integration | Every PR or risk-mandated integration stage | Broker startup, consumer readiness | Delivery, topics/routing, payloads |
| Recovery/migration-from-empty | Release/merge gate per criticality | Clean DB/broker and specialized setup | Upgrades, duplicate retries, recovery |

This is an **organizational guideline**, not an excuse to automatically drop high-risk tests from PRs. If a change touches migrations or event broker contracts, that change's CI must run the matching checks before merge/release.

### Example Execution Commands (Depending on Project Build Config)

```bash
# Maven: run tests per the project's declared lifecycle.
./mvnw -B test

# Gradle: run tests per the project's configured tasks.
./gradlew test
```

If the project separates integration tests via Maven Failsafe or a Gradle `integrationTest` task, the gate must **invoke that exact stage/task**. Never assume `mvn test` or `gradle test` runs every `*IT`.

**Never silently skip container tests** when Docker is missing in a mandatory stage: the gate silently degrades from "verified" to "never executed." Fix the runner or separate stages explicitly, recording unexecuted status clearly.

## 10. Cost Diagnostics Runbook, Checklist, and Practice Exercises

### Anomaly Diagnostic Table

| CI Symptom | First Suspect | Check |
| --- | --- | --- |
| First run very slow, subsequent runs fast | Image pull/cache | Image pull logs, fresh/warm runner, image tag |
| Every method pays PostgreSQL startup time | Instance `@Container` | Count container starts; widen scope if contract permits |
| Many classes spawn new contexts | Different cache keys, forks, `@DirtiesContext` | Spring cache DEBUG hits/misses; imports/profiles/bean overrides |
| Switching to static container made suite flaky | JUnit stopped container before cached context | Switch to Spring-managed bean/lifecycle |
| Parallel startup slower than sequential | CPU/RAM/network contention | Compare critical path, resource metrics, p95 timeouts |
| DB container starts fast yet tests are slow | Migrations/fixtures | Flyway logs, SQL setup, connection pools |
| Kafka ready yet tests wait long | Consumer assignment/offsets | Topic/group/partition/listener logs |
| `Scenario` takes a long time | Weak/wrong predicate or listener error | Correlation ID, state query, transaction logs |
| Total pipeline didn't shrink after pre-pull | Cost merely moved to pre-pull step | Compare **job wall-clock**, not just `container.start()` |
| Passes alone yet fails in suite | DB data/registry/async retry leakage | UUIDs, cleanup, context reuse, retry logs |
| Image pull timeouts or registry throttling | Registry/network/permissions | Registry status, tags, auth, bounded retries |
| CI needs frequent reruns | Flaky tests inflating total cost | Track failure rate and root causes, not only passing duration |

### Verification-Backed Optimization Checklist

- [ ] Baseline measured on the **same code/test set/runner class**, distinguishing cold and warm caches.
- [ ] Measured `container.start()` and first query directly; not using JUnit method timing to infer static container startup.
- [ ] Counted Spring TestContext cache hits/misses, container starts, and JVM forks.
- [ ] Chose appropriate scopes: containerless module tests, PostgreSQL, or real brokers only when needed.
- [ ] Containers in Spring tests tie lifecycles to the context; never stopped by JUnit before context closes.
- [ ] Pinned stable image tags, adopted safe caching/pre-pull policies, and measured **total job time**.
- [ ] Experimental `withReuse(true)` disabled in CI.
- [ ] Parallel container startup enabled only when services are independent and runners have sufficient capacity.
- [ ] Never weakened wait strategies, skipped migrations, or replaced assertions with sleeps.
- [ ] Fixtures and cleanup use unique business keys; state observed **after commit**.
- [ ] Measured p50, p95, timeout rate, and rerun rate before/after; optimizing at the expense of higher flakiness fails the goal.
- [ ] Architecture verification runs independently of Docker while DB/broker gates remain intact.
- [ ] Never deleting another job's Docker resources or using production credentials/runtimes.
- [ ] Migration-from-empty tests use fresh databases/containers rather than relying on reused state.

### Practice Exercises

1. **Decomposition:** Given a slow 8-minute job, list the milestones to log to separate image pull, startup, Spring bootstrap, migrations, fixtures, and Scenario.
2. **Accurate measurement:** Why does timing inside `@Test` with `static @Container` miss container startup? Write a benchmark wrapping `postgres.start()`.
3. **Cold/warm:** Two runs of the same image report 70 s and 9 s. What details are missing before concluding the entire gap was network image pull?
4. **Repeated cost:** With 24 tests and 8 seconds per container start, calculate startup time when starting per method vs. across 2 contexts; state sequential assumptions.
5. **Context cache:** Two classes both use `@ApplicationModuleTest` yet differ in `@MockitoBean`. Why can two contexts/container starts occur?
6. **Lifecycle:** JUnit `static @Container` stops before another class uses the cached Spring context. Describe the error and fix.
7. **Image policy:** Why is pinning `postgres:17-alpine` better than `latest` when comparing benchmarks across two commits?
8. **Parallelism:** Independent PostgreSQL and Kafka start in parallel, yet CI p95 worsens. List CPU/RAM/network metrics to collect and how to decide.
9. **Migrations:** DB startup takes 3 seconds while Spring context takes 35 seconds. How do you separate migration cost from bean init cost without skipping migrations?
10. **Quality gate:** A change breaks `ON CONFLICT` SQL on PostgreSQL while H2 tests stay green. Should you drop Testcontainers because it's slow? Pick a better optimization.
11. **Flakiness:** After enabling reuse, rerun counts jump significantly above baseline. Which shared states and transactions must be inspected?
12. **ROI:** Design a before/after table including median/p95 job time, container starts, context cache misses, and failure rate. What confirms an optimization truly succeeded?

**Hints:** (1) measure distinct milestones; (2) startup happens before the method; (3) runner/cache/CPU/network may differ; (4) 192 s startup vs. 16 s startup under sequential assumptions; (5) different cache keys; (6) Spring-managed containers; (7) pinned versions; (8) resource contention; (9) migration logs and bean startup logs; (10) keep real PostgreSQL, reduce startup frequency; (11) IDs/DB/registry/offsets/listeners; (12) faster CI **and** no increase in failures/flakiness.

## References

- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): lifecycle of Spring-managed container beans, `@ServiceConnection`, and JUnit container/context cache caveats.
- [Spring Boot — Development-time Services](https://docs.spring.io/spring-boot/reference/features/dev-services.html): `spring.testcontainers.beans.startup=parallel` and sequential/parallel options.
- [Spring Framework — TestContext Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): cache keys, static cache/JVM forks, LRU, DEBUG metrics, and `@DirtiesContext`.
- [Testcontainers for Java — Postgres Module](https://java.testcontainers.org/modules/databases/postgres/): PostgreSQL container, artifacts, and JDBC driver.
- [Testcontainers for Java — JUnit Jupiter](https://java.testcontainers.org/test_framework_integration/junit_5/): instance/static `@Container`, lifecycles, and parallel execution caveats.
- [Testcontainers for Java — Startup and Wait Strategies](https://java.testcontainers.org/features/startup_and_waits/): startup/readiness timeouts and wait strategies.
- [Testcontainers for Java — Image Pull Policy](https://java.testcontainers.org/features/advanced_options/): local image cache and pull policy options.
- [Testcontainers for Java — Reusable Containers (Experimental)](https://java.testcontainers.org/features/reuse/): warning against cross-run reuse in CI.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and event/state waiting.
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html): boundary verification with `ApplicationModules.verify()`.
