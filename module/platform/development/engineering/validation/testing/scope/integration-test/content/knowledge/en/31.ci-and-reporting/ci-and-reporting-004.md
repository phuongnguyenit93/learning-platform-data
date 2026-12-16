# Sharding by Resource and Actual Duration

## 1. Why doesn't adding more shards always make CI faster?

A learning platform has an integration test suite spanning an HTTP API, services, PostgreSQL, Redis, Kafka/RabbitMQ, WireMock, and the filesystem. The suite uses JUnit, Spring TestContext, Testcontainers, and committed fixtures to verify real interactions. Once the suite grew to several hundred test classes, the team split a single CI job into four jobs (shards), expecting wait times to drop by three-quarters.

In practice, results are rarely linear:

- Shard A holds many Kafka tests waiting on broker readiness, consumer rebalances, and retries, taking 18 minutes; the other three shards finish in 5–8 minutes. The pipeline still waits on A.
- Each shard restarts Java, the Spring application context, and multiple containers; total startup time multiplies.
- Four jobs connecting simultaneously to a single PostgreSQL test server exhaust the connection pool and increase lock waits.
- A small Kafka broker, Docker daemon, filesystem, or Redis suffers CPU, memory, and I/O contention; a test normally finishing in 12 seconds stretches to 90 seconds.
- Multiple tests share schemas, topics, or output paths, letting one job delete another job's fixtures; failures get blamed on the application.
- Duration "estimates" taken from developer laptops fail to reflect real runners, or count only JUnit testcases while ignoring migrations and container bootstrap.

**Sharding** partitions a test set for concurrent execution and aggregated reporting. For integration tests, partitioning units must balance by **actual duration** while respecting **resource limits and isolation boundaries**. Simply splitting evenly by test class count is rarely enough.

This lesson belongs to the **CI and Reporting** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module teaches how to design integration tests verifying APIs, services, databases, messaging, and external dependencies, practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and isolation for stable CI.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish CI-level sharding from JUnit parallel execution, Gradle worker forks, and concurrent requests inside a single test.
2. Collect actual durations from JUnit XML and CI job timelines without double-counting startup time.
3. Model CPU/RAM/DB connection, broker, cache, filesystem, and Testcontainers demands per test class/bundle.
4. Apply LPT or resource-aware planning to shrink the slowest shard without increasing flakiness.
5. Group tests sharing a Spring context/container sensibly while isolating migrations, fault injection, and destructive resources.
6. Implement manifests and selection in Gradle/CI matrices, proving zero missing and zero duplicate tests.
7. Aggregate reporting with duration, critical path, retry rate, resource pressure, and reproducible artifacts.
8. Choose shard counts based on p50/p95 metrics, runner cost, and stability.

## 2. Distinguishing four levels of parallelism

| Level | Who schedules? | Execution unit | What can be shared |
| --- | --- | --- | --- |
| Concurrent operations inside a test | Executor, HTTP client, app | Two requests/events in the **same test** | Business keys intentionally testing races |
| JUnit Jupiter parallelism | JUnit engine | Test methods/classes | JVM, static state, Spring context |
| Gradle parallel test forks | Gradle `Test` task | Multiple test JVM processes | Runner host, Docker daemon, external DB/broker |
| CI shards | CI orchestrator | Jobs/agents or processes | Possibly the same runner/node/shared infrastructure |

With four CI shards, each configured with `maxParallelForks=3` and concurrent JUnit methods, actual load can far exceed "four." Document the full topology before evaluating speed.

Two HTTP requests enrolling one learner into the same course **within one test** are intentional contention. Two test methods across two shards accidentally reusing `studentId=42` is a fixture collision. Sharding must not break business invariants or hide races merely by moving tests around.

## 3. Setting measurable stage goals

When `S` shards run concurrently, the stage typically finishes when the **slowest shard** finishes:

\[
T_{\text{stage}} \approx T_{\text{queue}} + \max_{s \in 1..S} T_s + T_{\text{aggregation}}
\]

Within a shard executing tests sequentially:

\[
T_s \approx T_{\text{bootstrap},s} + \sum_{i \in s} T_i + T_{\text{teardown},s}
\]

This is an **approximation model**. When JUnit methods run concurrently, resources face contention, or startup occurs inside the first test, durations cannot simply be summed.

The team should define simultaneous objectives:

- **Feedback latency:** reduce stage p50/p95 wall time.
- **Cost:** avoid excessive increases in total runner-minutes, CPU/RAM, and container usage.
- **Stability:** avoid increasing flaky rates, timeouts, auto-reruns, or missing events.
- **Coverage:** zero tests dropped by the planner or filters.
- **Reproducibility:** know precisely which tests ran in which shard at which commit.
- **Isolation:** tests never delete rows, queues, cache keys, or files belonging to other shards.

A plan that runs 2 minutes faster while causing Kafka integration tests to fail intermittently is not a good plan.

## 4. How test duration differs from job duration

A CI job has multiple phases:

```mermaid
flowchart LR
    Q["Runner queue"] --> B["Checkout / build"]
    B --> C["JVM + containers"]
    C --> S["Spring context / migrations"]
    S --> T["JUnit tests"]
    T --> R["Reports + teardown"]
```

JUnit XML typically records `time` per testcase/suite. The CI timeline measures runner provisioning, downloads, checkout, Gradle, image pulls, migrations, container startup, and report uploads. If the planner sees only testcase durations, it misses overhead repeated on every shard.

| Metric | Source | Used for |
| --- | --- | --- |
| Testcase duration | JUnit XML | Estimating method/class length |
| Test class/bundle duration | XML aggregation or test listener | Distributing work at class granularity |
| Spring context startup | App/TestContext logs, metrics | Deciding grouping/affinity |
| Container startup + readiness | Testcontainers logs | Accounting for DB, broker, Redis setup |
| Gradle test task elapsed | Gradle/CI task span | Spotting fork/compile overhead |
| Job elapsed wall time | CI platform | Critical path and SLAs |
| Queue time | CI scheduler | Separating runner shortage from slow tests |
| Peak RSS/CPU/disk/DB connections | Runner and dependency metrics | Capping concurrent jobs |
| Retry/failure count | Test report/CI | Measuring flakiness and rerun cost |

**Do not sum `testsuite.time` and `testcase.time` together if they reflect the same interval.** A testcase may include lazy initialization in `@BeforeAll` or the Spring context; do not add that same setup time a second time.

## 5. Collecting actual durations from JUnit XML

A typical XML report:

```xml
<testsuite name="com.example.it.EnrollmentIT"
           tests="2" failures="0" skipped="0" time="15.700">
  <testcase classname="com.example.it.EnrollmentIT"
            name="enrollsLearner" time="9.400"/>
  <testcase classname="com.example.it.EnrollmentIT"
            name="rejectsClosedCourse" time="6.300"/>
</testsuite>
```

To feed the planner:

1. Gather **all** shard reports from the exact run; do not drop reports from failed jobs.
2. Tag records with `commit SHA`, runner profile, JDK/Gradle version, test class, shard, and attempt.
3. Distinguish passed, failed, skipped, aborted, retried, timed-out, and cancelled runs.
4. Use fully-qualified class IDs as the default bundle; parameterized/dynamic test invocations need stable identities if splitting down to methods.
5. Remember XML contains only executed testcases; if a class was not discovered, reports will not record the omission.
6. When suites run JUnit concurrent tests, the sum of testcase durations is not task wall time.
7. Exclude runs cut short by runner kills/timeouts from clean-pass statistics, while **keeping them in failure reports**.
8. Never assign zero duration to skipped/new tests; apply a prediction fallback.
9. Retain raw artifacts and aggregation rules for auditing anomalies.

### A sensible historical record

```text
run_id=ci-298
commit=abcd1234
runner_profile=linux-4cpu-8gb
shard=2
test_class=com.example.it.EnrollmentIT
duration_seconds=92.4
status=PASSED
attempt=1
cold_start=true
resources=POSTGRES,KAFKA
```

Note that "92.4" is meaningful only within its runner profile and cold/warm classification; do not compare it directly against data from a machine with a different CPU or broker topology.

## 6. Predicting when durations vary

A test may run in 20 seconds when steady, yet take 80 seconds when Docker pulls images, databases migrate, or brokers rebalance. Using a simple mean easily skews distribution.

Useful statistics:

| Statistic | Question it answers |
| --- | --- |
| Median/p50 | What is the typical duration? |
| p90/p95 | How long can slow runs stretch? |
| IQR/variance | Does the test fluctuate heavily? |
| EWMA | How should recent runs weigh more heavily? |
| Cold-start setup | What overhead repeats when opening a new shard? |
| Retry frequency | Does the test inflate rerun costs? |

Example EWMA predictor:

\[
d_{\text{new}} = \alpha d_{\text{latest}} + (1-\alpha)d_{\text{previous}}
\]

Choose `0 < α <= 1`, segmented by runner profile. For new tests lacking history, fall back by resource category (DB/Kafka-heavy differs from HTTP-only) and mark confidence low.

**Do not treat p95 from a handful of samples as a stable quantile.** Require sufficient history or combine with fallbacks. Never let a single outage outlier permanently skew future schedules; keep outliers for diagnosis and sanitize planner inputs.

### Separating cold startup from test execution

If JUnit reports already count container startup inside the first testcase, do not add startup again. Two consistent models exist:

- Keep measured duration including startup inside the class/bundle, and add no separate setup cost for that resource.
- Measure startup separately, subtract it from class execution, and add setup once per shard/resource used.

The second model helps when co-locating classes that share a Spring context/container, though it requires solid instrumentation.

## 7. A test's resource signature is vital metadata

A resource-aware planner must know what a test **consumes** and **whether it is destructive**:

```text
EnrollmentApiIT:
  p50: 45s
  p90: 66s
  resources: [POSTGRES, HTTP]
  isolation: tenant_and_operation_ids
  exclusive: false

KafkaConsumerIT:
  p50: 125s
  p90: 175s
  resources: [POSTGRES, KAFKA]
  isolation: dedicated_topic_and_group
  exclusive: false

MigrationCompatibilityIT:
  p50: 110s
  p90: 145s
  resources: [POSTGRES]
  mutation: schema_ddl
  isolation: own_schema_or_container
  exclusive_if_shared: true

BrokerRecoveryIT:
  p50: 150s
  p90: 225s
  resources: [KAFKA, NETWORK_PROXY]
  mutation: broker_availability
  isolation: dedicated_broker_container
```

Saying "needs PostgreSQL" is not enough to conclude two tests cannot run concurrently. Two CRUD tests with distinct business IDs or schemas can share a DB; a test running `DROP SCHEMA` on a shared schema cannot.

### Resource categories

| Group | Primary cost | Parallel execution risk |
| --- | --- | --- |
| HTTP-only | JVM/CPU, stub server | Global stub reset, port conflicts |
| PostgreSQL CRUD | Connections, locks, I/O | Fixture collisions, pool saturation |
| Migration/DDL | Database locks, schema changes | Altering structure while another test queries |
| Kafka/RabbitMQ | Broker CPU, partitions, connections | Topic/group/queue collisions, lag |
| Redis/cache | Memory, TTL, requests | `FLUSHDB`, key collisions |
| File/object storage | Disk/network I/O | Path/prefix collisions, cross-cleanup |
| Heavy end-to-end | Multiple simultaneous resources | Saturation, slow async completion |
| Network fault | Proxy/container lifetime | Toxics breaking another test's connections |

Dedicated namespaces are foundational, yet you must still cap CPU, RAM, connections, and throughput on shared servers.

## 8. Affinity: which tests to group together to cut startup?

**Resource affinity** means preferring to co-locate classes that can share setup within a shard. Examples:

- Classes sharing the same `@SpringBootTest` context/profile and `PostgreSQLContainer` with compatible lifetimes.
- Two Kafka consumer tests using the same cluster/topic namespace pattern and shared listener setup.
- Redis cache tests reusing a container and `Spring CacheManager` while isolating key prefixes and fixture IDs.

If each test class runs for 15 seconds while the Spring context takes 40 seconds to boot, scattering them across shards multiplies overhead dramatically. However, co-locating in the same shard **does not guarantee** context/cache reuse: Spring context caching depends on configuration and lifecycles, and static-per-class Testcontainers containers may be stopped by the JUnit extension after each class.

### Anti-affinity: what must stay separate

- Tests restarting a DB/broker must not take down resources shared by other tests.
- Destructive migration tests need dedicated schemas/containers or properly scoped serialization.
- Tests resetting a shared `WireMockServer` must not run concurrently with tests calling the stub.
- Tests modifying system timezone or global JVM properties can corrupt every class in the same JVM.
- Multiple Kafka-heavy shards hitting a small shared broker require quotas or concurrency caps.

**Separate shards do not mean separate resources.** If all shards hit one shared Kafka cluster, a test stopping the broker can fail the entire pipeline.

## 9. LPT: load balancing largest durations first

**Longest Processing Time first (LPT)** is a simple heuristic:

1. Sort classes/bundles in descending order of predicted duration.
2. Assign each next bundle to the shard currently having the lowest predicted load.
3. Evaluate resource constraints and setup overhead afterward.

Example with eight bundles:

| Bundle | Contents | Duration | Primary resource |
| --- | --- | ---: | --- |
| A | Enrollment DB | 120 s | PostgreSQL |
| B | Kafka consumer | 100 s | Kafka |
| C | Progress DB | 80 s | PostgreSQL |
| D | Cache projection | 65 s | Redis |
| E | HTTP gateway | 55 s | HTTP |
| F | Transaction rollback | 45 s | PostgreSQL |
| G | File export | 35 s | Filesystem |
| H | Validation | 25 s | HTTP |

Total 525 seconds. With three shards, ideal **test execution** is `525 / 3 = 175` seconds per shard.

LPT yields:

| Shard | Bundles | Test execution |
| --- | --- | ---: |
| 1 | A(120) + F(45) | **165 s** |
| 2 | B(100) + E(55) + H(25) | **180 s** |
| 3 | C(80) + D(65) + G(35) | **180 s** |

Compared to a random split of `220/180/125`, the critical shard drops from 220 to 180 seconds (~18%) on test execution alone. However, this is **not yet** CI wall time because of startup, Gradle, Docker, and contention.

### Adding setup costs

Assume 15 seconds of common setup per shard, plus 45 seconds for PostgreSQL, 60 seconds for Kafka, and 15 seconds for Redis. These numbers are **illustrative**, not standard benchmarks.

| Shard | Tests | Common setup | Dependency setup | Approx. total |
| --- | ---: | ---: | ---: | ---: |
| 1 (DB) | 165 | 15 | 45 | **225 s** |
| 2 (Kafka) | 180 | 15 | 60 | **255 s** |
| 3 (DB+Redis) | 180 | 15 | 45+15 | **255 s** |

LPT balanced execution, yet shards 2 and 3 still dictate stage time. If one shared PostgreSQL instance runs across shards instead of per-shard startup, the formula changes and cross-shard contention may rise. Measure your real topology.

## 10. Comparing sharding algorithms

| Strategy | Pros | Cons |
| --- | --- | --- |
| Equal class count | Simple to implement | Classes have widely varying durations |
| Hash class name modulo N | Stable for fixed N | Can skew load; changing N reshuffles many classes |
| Round robin after duration sort | Better than equal class count | Does not always pick the lightest shard |
| LPT greedy | Often produces well-balanced predicted loads | Ignores setup and resources |
| Context/resource bundling | Cuts bootstrap/context churn | A single bundle can grow too large |
| Resource-aware greedy | Accounts for duration + startup + quotas | Requires metadata and validation |
| Constraint scheduler | Enforces capacities/exclusivity/resource policies | Higher operational complexity |

Match algorithm complexity to need; do not build a distributed scheduler just for a few dozen tests. Still, even a simple heuristic must include **coverage validation** and **fail closed** on invalid manifests.

## 11. Java 17 example: greedy planner accounting for setup cost

The code below illustrates grouping tests by estimated duration and resource setup. It only **builds a plan**, without invoking JUnit or starting containers:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class ResourceShardPlanner {

    enum Resource { POSTGRES, KAFKA, REDIS, RABBIT, FILES }

    record Bundle(String testClass,
                  double seconds,
                  Set<Resource> resources) {}

    record Plan(List<List<Bundle>> shards,
                List<Double> predictedLoads) {}

    static Plan distribute(List<Bundle> tests,
                           int shardCount,
                           Map<Resource, Double> startupCost) {
        if (shardCount < 1) {
            throw new IllegalArgumentException("shardCount");
        }

        var shards = new ArrayList<List<Bundle>>();
        var used = new ArrayList<EnumSet<Resource>>();
        var loads = new double[shardCount];

        for (int i = 0; i < shardCount; i++) {
            shards.add(new ArrayList<>());
            used.add(EnumSet.noneOf(Resource.class));
        }

        var ordered = tests.stream()
            .sorted(Comparator.comparingDouble(
                Bundle::seconds).reversed())
            .toList();

        for (Bundle test : ordered) {
            if (!Double.isFinite(test.seconds())
                    || test.seconds() < 0) {
                throw new IllegalArgumentException("duration");
            }

            int chosen = -1;
            double chosenLoad = Double.POSITIVE_INFINITY;

            for (int s = 0; s < shardCount; s++) {
                double extra = 0.0;
                for (Resource r : test.resources()) {
                    if (!used.get(s).contains(r)) {
                        extra += startupCost.getOrDefault(r, 0.0);
                    }
                }

                double next = loads[s] + test.seconds() + extra;
                if (next < chosenLoad) {
                    chosen = s;
                    chosenLoad = next;
                }
            }

            shards.get(chosen).add(test);
            used.get(chosen).addAll(test.resources());
            loads[chosen] = chosenLoad;
        }

        var results = new ArrayList<Double>();
        for (double load : loads) results.add(load);
        return new Plan(shards, results);
    }
}
```

**Limitations of this example:**

- Assumes tests sharing a resource inside one shard share the setup cost exactly once.
- Does not check exclusive tests, DB/broker capacities, Spring context cache keys, JUnit intra-shard concurrency, or cross-job distribution limits.
- Does not validate unique test IDs, non-negative startup costs, null inputs, or new classes lacking duration history.
- Does not guarantee global optimality. A real planner must check post-distribution constraints and optionally perform swaps or dedicated grouping.
- Do not use this algorithm to infer that tests sharing a resource are automatically safe to run concurrently.

## 12. Capacity budget: prevent shards from fighting over the same bottleneck

A rough upper bound on concurrent shards:

\[
S_{\max} \leq \min\left(
\left\lfloor \frac{CPU_{\mathrm{available}}}{CPU_{\mathrm{per\ shard}}}\right\rfloor,\;
\left\lfloor \frac{RAM_{\mathrm{available}}}{RAM_{\mathrm{per\ shard}}}\right\rfloor,\;
\left\lfloor \frac{DB_{\mathrm{connections}}}{DB_{\mathrm{connections\ per\ shard}}}\right\rfloor
\right)
\]

This is only a **capacity estimate**; it does not fully capture CPU bursts, broker lag, disk I/O, or varying load phases.

Hypothetical test infrastructure example:

```text
CI runner pool: 4 runners x 4 vCPU / 8 GiB
PostgreSQL shared:
  70 connections allocated to tests
  DB-heavy shard uses max ~20
  -> at most 3 DB-heavy shards concurrently
Kafka shared:
  empirically stable with 2 consumer-heavy shards
  -> at most 2 Kafka-heavy shards concurrently
Migration test:
  dedicated container or exclusive lock on shared DB
```

If shards run on separate runners yet connect to the same remote PostgreSQL/Kafka server, that bottleneck **is still shared**. Changing shard counts requires simultaneously reviewing `maxParallelForks`, JUnit concurrent methods, Hikari pool size, and Kafka listener thread counts.

## 13. Exclusive tests: identify them before sharding

Some tests must run isolated:

- DDL/migrations altering shared schemas, resetting sequences, or dropping databases.
- Stopping/restarting shared PostgreSQL, Kafka, RabbitMQ, or shared containers.
- Network faults using shared proxies, firewalls, or global routes.
- Mutating JVM default timezone, global system properties, or singleton mutable state.
- Legacy tests with fixed fixture IDs, `deleteAll`/`FLUSHDB`, or server-wide queue purges.
- Multi-step end-to-end scenarios sharing state that cannot be split arbitrarily.

Solutions:

1. Provision dedicated resources/containers per test owner.
2. If separation is impossible, run serially with a lock spanning every job capable of touching the resource.
3. Keep coupled steps in one test class/bundle.
4. Refactor fixtures/namespaces to shrink the number of tests requiring exclusivity.

JUnit's `@ResourceLock` coordinates only within its JUnit engine/launcher; it is **not** a lock across Gradle JVM forks or CI jobs. An "exclusive shard" is insufficient if it restarts a shared broker used by another shard.

## 14. How Spring TestContext affects sharding strategy

`@SpringBootTest` context creation can be expensive, especially when enabling HTTP servers, migrations, Kafka listeners, or Redis `CacheManager`. The Spring TestContext cache lets compatible test classes reuse contexts within one JVM.

Implications:

- Scattering compatible classes across CI jobs forces each job to build its own context.
- `@DirtiesContext` invalidates the cache, inflating startup if overused.
- `@DynamicPropertySource` varying endpoints/schemas per class can clash with context caching/lifecycles unless designed cleanly.
- Per-class containers stopped by JUnit extensions while contexts remain cached leave stale connections.
- Grouping classes with singleton mutable test fixtures can cause interference.

The right strategy is **context cohorts**: grouping classes with compatible configuration/lifecycles to enable reuse while keeping each test's fixtures isolated via business IDs or namespaces.

Measure actual Spring context startups and cache-hit rates; never assume identical `@SpringBootTest` annotations guarantee reuse.

## 15. Testcontainers: cold start, reuse, and shard impact

A Testcontainers-backed test spends time across:

```text
Docker image pull
  -> container creation/network
  -> health/readiness
  -> migrations/seed data
  -> Spring client connection/listeners
  -> test execution
  -> teardown
```

**Each shard has its own startup cost when running in separate jobs.** Increasing shard counts increases container startups; adding shards can slow things down if the Docker host saturates.

Strategies:

- Per-shard containers with dedicated namespaces and stable lifecycles: easy isolation, repeated bootstrap cost.
- Container-per-suite/context: reuse across compatible classes within a shard.
- Shared external test DB/broker: fewer startups, demands strict isolation and capacity caps.
- Dedicated containers for destructive scenarios: protects the rest of the suite.
- Avoid enabling container reuse across CI runs by default when tests expect empty data; stale rows, topics, or keys can corrupt fresh runs.

### Spring/container lifecycles

Static `@Container` fields managed by JUnit extensions typically have class-level lifetimes. If a cached Spring context points to a stopped container, the next class fails with `Connection refused`. Synchronize context/container lifetimes or use `@DirtiesContext` appropriately.

When a job fails, capture relevant container logs tagged with run/shard IDs. Since logs can hold credentials or sensitive data, filter them before saving artifacts.

## 16. Gradle forks, JUnit parallelism, and class ownership

Kotlin DSL example assuming the project **already defines** an `integrationTest` task:

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("integrationTest") {
    useJUnitPlatform()

    // One worker JVM per CI shard to control load.
    // Does not disable JUnit parallel execution within the JVM.
    maxParallelForks = 1

    // Do not force a fresh JVM fork every N test classes.
    forkEvery = 0
}
```

Evaluate **total concurrency** across all layers rather than looking at `maxParallelForks` alone. Four CI shards running one JVM each can still hit a broker concurrently if JUnit runs classes/methods in parallel.

`forkEvery=1` boosts per-class JVM isolation at the expense of losing context caches and restarting Testcontainers/clients repeatedly. Use it only for concrete reasons (global state, memory leaks), preferring to fix shared fixtures instead.

## 17. Gradle class filtering via manifest

Each shard must receive the class selectors produced by the planner. Gradle Kotlin DSL example for an existing `integrationTest` task:

```kotlin
import org.gradle.api.GradleException
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("integrationTest") {
    useJUnitPlatform()

    val raw = providers.gradleProperty("shardClasses").orNull
    val required = providers.gradleProperty("requireShardManifest")
        .orNull == "true"

    if (required && raw.isNullOrBlank()) {
        throw GradleException("CI shard manifest missing")
    }

    if (!raw.isNullOrBlank()) {
        val selectors = raw.split(",")
            .map { it.trim() }
            .filter { it.isNotBlank() }

        require(selectors.isNotEmpty()) {
            "No test classes in shard manifest"
        }

        filter {
            isFailOnNoMatchingTests = true
            selectors.forEach { includeTestsMatching(it) }
        }
    }
}
```

Use fully-qualified class selectors such as `com.example.it.EnrollmentIT`. Verify actual filtering behavior with nested and dynamic tests. This snippet **neither discovers all test classes nor generates the manifest**; the pipeline's planner step must produce it.

For large suites with hundreds of classes, avoid stuffing all selectors onto the CLI command line if it risks exceeding OS length limits; use a Gradle plugin/task reading a manifest file or an evaluated test distribution tool.

**Fail closed:** if CI requires a manifest and none is provided, fail rather than running the whole suite in every shard or running 0 tests and reporting green.

## 18. CI matrix: each job executes its own manifest

The GitHub Actions example below illustrates passing class selectors to Gradle. It is a **structural template**, not an executed workflow; the `integrationTest` task, class names, runner, and Docker provisioning for Testcontainers must match the project.

```yaml
name: Integration tests

on:
  pull_request:

jobs:
  integration:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        include:
          - shard: 0
            classes: "com.example.it.EnrollmentIT,com.example.it.ProgressIT"
          - shard: 1
            classes: "com.example.it.KafkaConsumerIT,com.example.it.OutboxIT"
          - shard: 2
            classes: "com.example.it.CacheIT,com.example.it.HttpGatewayIT"

    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run selected tests
        env:
          SHARD_INDEX: ${{ matrix.shard }}
          SHARD_CLASSES: ${{ matrix.classes }}
        run: >
          ./gradlew integrationTest
          -PrequireShardManifest=true
          "-PshardClasses=$SHARD_CLASSES"
          --no-daemon

      - name: Collect JUnit XML
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-shard-${{ matrix.shard }}
          path: build/test-results/integrationTest/*.xml
```

In a real pipeline, class lists should be generated by a planner in an initial job and passed as an **immutable manifest** to workers rather than hardcoded in YAML. Bind each manifest to the commit SHA and plan version so all shards use the exact same distribution. In multi-module Gradle projects, report paths and task paths must include module names, e.g., `:backend:integrationTest`.

`fail-fast: false` lets remaining shards finish to gather full evidence when one shard fails; it **never** turns a failure into success. The pipeline aggregator must still fail if any required shard fails, is cancelled, or lacks reports.

### Risks of static manifests

- Adding a new test class without updating the list: test is silently dropped.
- Renaming/moving a class: selector stops matching, shard runs 0 tests.
- Two jobs reading manifests from different commits: inconsistent results.
- Retrying a shard with a newly rebalanced list after the planner changed: fails to reproduce the original failure.

The fix is discovery → planning → validation → execution → reporting locked to a fixed plan version.

## 19. Verifying every test runs exactly once

Suppose:

- `D` is the set of classes/bundles found by test discovery at the commit.
- `A_s` is the set of classes/bundles assigned by the planner to shard `s`.

Two mandatory invariants when duplication is unintended:

\[
\bigcup_{s=1}^{S} A_s = D
\]

\[
A_i \cap A_j = \varnothing,\quad i \ne j
\]

If a smoke test is **intentionally** run across multiple environments, explicitly record the exception and report the duplication rather than weakening the default rule.

```text
Discovered: EnrollmentIT, OutboxIT, CacheIT, ExportIT

Shard 0: EnrollmentIT, CacheIT
Shard 1: OutboxIT, ExportIT

PASS:
  discovered == union(shards)
  no test class occurs in multiple shards

FAIL example:
  Shard 0: EnrollmentIT, CacheIT
  Shard 1: OutboxIT, CacheIT
  missing: ExportIT
  duplicate: CacheIT
```

The validator should fail **before tests run** on missing or duplicate selectors. Post-run, also verify planned vs. executed tests: skipped/aborted tests, dynamic tests, or JUnit conditions can cause an assigned class to run zero testcases.

### Cases that must fail closed

- A new class lacks duration history and the planner fails to assign it.
- The planner unintentionally produces an empty shard.
- A filter references a non-existent pattern yet Gradle exits 0.
- A shard crashes before uploading XML.
- A CI job is cancelled and the aggregator looks only at remaining jobs' reports.
- A test is disabled/skipped contrary to policy while the aggregate report checks only failures.
- The planner ran against a different commit than execution.

**A green CI status is invalid if the required test suite did not execute completely.** This is a pipeline assertion as important as assertions inside test code.

## 20. Two-level scheduling: class-to-shard and shard-to-resource

Balancing test classes across shards is insufficient if multiple shards contend over external resources.

**Level 1 — work distribution:** assign bundles to shards by duration, setup affinity, and exclusive groups.

**Level 2 — execution resource allocation:** limit concurrent shards or classes touching PostgreSQL/Kafka/Docker, or allocate dedicated containers/clusters for heavy mutations.

Illustrative policy example:

```text
Runner pool:
  4 runners (4 vCPU, 8 GiB per runner)

Shared PostgreSQL:
  60 connections allocated for tests
  peak 20 connections / DB-heavy shard
  -> <= 3 DB-heavy shards concurrently

Shared Kafka broker:
  empirically stable at max 2 consumer-heavy shards
  -> <= 2 Kafka-heavy shards concurrently

BrokerRecoveryIT:
  restarts Kafka
  -> dedicated KafkaContainer, never touches shared broker

MigrationIT:
  destructive DDL
  -> dedicated schema/container, or cross-job serial constraint
```

Numbers are illustrative; measure real metrics. If shards run on separate runners yet hit the same remote broker, **the broker remains a shared bottleneck**. If each shard runs its own broker container on the same Docker host, they still share host CPU, RAM, and disk.

## 21. Accounting for variance and contention risk

Two shards can share a 6-minute median test time yet behave very differently:

- Shard A: stable HTTP-only tests, p90 around 6.5 minutes.
- Shard B: Kafka retries, broker rebalances, network latency; p90 stretches to 11 minutes.

Balancing only by median lets B routinely become the bottleneck shard. A planning heuristic can add a tail margin:

\[
d_{\text{plan}} =
d_{\text{median}} + \lambda
(d_{\text{p90}} - d_{\text{median}})
\]

`λ` is tuned from internal history and SLA targets, not a universal constant. With sparse samples, fall back by resource category instead of trusting p90 blindly.

### Slow is not the same as flaky

A test that runs slowly yet passes consistently differs from a test failing intermittently. Flaky tests require **root-cause** investigation (shared fixtures, missing consumer readiness, pool exhaustion, real races, broker faults), not shifting the test to a quieter shard just to "turn it green."

If the team quarantines a test, enforce an owner, expiration date, quarantined-test count reporting, and a policy forbidding skipping critical integration checks.

## 22. Deciding shard counts: more is not always faster

Assume 900 seconds of total execution time, 60 seconds of fixed setup per shard, evenly divisible tests, and zero resource contention:

| Shards | Ideal test time per shard | Setup per shard | Estimated stage |
| ---: | ---: | ---: | ---: |
| 1 | 900 s | 60 s | 960 s |
| 2 | 450 s | 60 s | 510 s |
| 3 | 300 s | 60 s | 360 s |
| 4 | 225 s | 60 s | 285 s |
| 6 | 150 s | 60 s | 210 s |

These are **idealized estimates**, not real-world outcomes. As shard counts rise:

- Total runner-minutes and repeated setup overhead grow.
- There may be too few classes to divide evenly.
- One long indivisible class sets a hard lower bound.
- Shared DB/broker capacity saturates, inflating `T_i`.
- Docker image pulls and container startups slow down under parallel load.
- The CI platform may run out of runners, queuing jobs.
- Aggregation, reporting, and network artifact uploads also add overhead.

Compare candidate shard counts on equivalent runs, measuring **stage p50/p95, total runner-minutes, retry rate, and peak resource usage**. Decide based on budgets and quality goals rather than picking the highest number.

## 23. Comparability conditions across runs

JUnit test durations depend on the environment:

- CPU architecture, cores, RAM, and Docker storage/networking.
- Cached images vs. cold pulls.
- Gradle build cache, JIT warmup, and JVM/GC behavior.
- PostgreSQL schema/data volume and migration status.
- Kafka/RabbitMQ readiness, partitions, and broker placement.
- CI hosted vs. self-hosted runners and concurrent neighbor jobs.
- JUnit method parallelism and Gradle `maxParallelForks`.
- Network timeouts, retry counts, and backoffs.

Therefore, history records should capture `runnerProfile`, `coldStart`, `springContextCacheHit`, and resource topology. **Never mix raw measurements from completely different environments** to predict universal durations.

### Tracking prediction error

Each shard should report:

```text
run=ci-298
commit=abcd1234
shard=2
planVersion=planner-5
predictedExecutionSeconds=310
observedExecutionSeconds=340
predictedSetupSeconds=70
observedSetupSeconds=120
observedJobWallSeconds=505
runner=linux-4cpu-8gb
resourceProfile=POSTGRES+KAFKA
retries=1
```

A 50-second setup discrepancy can matter more than moving a 15-second class. Optimization efforts should target the largest source of error.

## 24. How retries, reruns, and timeouts affect reporting

A test that normally passes in 20 seconds, fails after a 90-second timeout, and passes on retry produces at least three data points:

- Clean-pass duration: 20 seconds.
- Failure/timeout attempt: 90 seconds.
- Retry attempt: 20 seconds.

Averaging these to 65 seconds regardless of status distorts normal duration predictions and hides **flakiness**.

Record:

| Attribute | Purpose |
| --- | --- |
| Status of each attempt | Distinguish pass/fail/timeout/skipped |
| Clean-pass duration | Predict stable execution |
| Failed attempt duration | Analyze upper tail and timeouts |
| Number of retries | Measure reliability cost |
| Failure category | App bug, fixture, infrastructure, resource contention |
| Final outcome | Reflect CI policy |
| Correlation ID / shard resource profile | Reproduce failures |

Never treat "pass on rerun" identically to first-attempt pass. Rerunning an entire shard re-executes healthy tests needlessly; when tooling supports it, retry only failed tests/affected classes while keeping fixture contracts intact.

## 25. Measuring imbalance to verify improvements

A simple metric:

\[
\mathrm{imbalanceRatio} =
\frac{\max_s T_s}{\operatorname{mean}_s T_s}
\]

With three shards taking 12, 7, and 6 minutes of wall time:

- Mean = `(12 + 7 + 6) / 3 ≈ 8.33` minutes.
- Max = 12 minutes.
- Imbalance ratio ≈ 1.44.

A large gap may stem from class assignment, **or** from setup, cold pulls, and runner queues. Before reshuffling classes, break down the slow shard:

```text
Shard A = 12 minutes
  Runner queue/checkout: 1 minute
  Gradle compile:        2 minutes
  Container startup:     3 minutes
  Test execution:        5 minutes
  Report/teardown:       1 minute

Shard B = 7 minutes
  ...
```

If startup overhead dominates, context/container affinity or reducing shard count can outperform rebalancing test-only times.

### Dashboard metrics

- Stage wall-time p50/p95 by branch/runner profile.
- Critical shard ID, predicted vs. actual.
- Total runner-minutes and cost.
- Shard imbalance ratio over time.
- Container/Spring context startups.
- DB connection pool waits, Kafka lag, peak CPU/RAM/disk.
- Test failures, flaky retry rate, skipped/missing counts.
- Time-to-first-failure.

## 26. Reports and artifacts must survive shard failures

An integration test stage can fail due to application bugs or test infrastructure, so preserve complete evidence:

- JUnit XML from every shard that ran.
- Test-to-shard manifest pinned to commit and plan version.
- Gradle task logs, Spring TestContext startup, and Testcontainers lifecycle logs.
- Relevant PostgreSQL/Kafka/Redis/RabbitMQ container logs.
- Job phase timelines, runner CPU/RAM, and DB connection pressure.
- Stack traces and thread dumps on timeout/deadlock where available.
- Test retry attempts, final statuses, and skip reasons.
- Namespace IDs, business operation IDs, event IDs, and trace IDs for correlation.

**Never store** DB passwords, access tokens, JWTs, signed storage URLs, or payloads containing learner data in artifacts. Mask logs and enforce appropriate access controls.

### What the aggregator must check

1. Total shards scheduled, started, and completed.
2. Which shards failed, were cancelled, timed out, or lacked reports.
3. Union/disjointness of manifests against the discovered test inventory.
4. Executed, skipped, aborted, failed, and retried tests.
5. Total duration and critical path without double-counting `testsuite.time`/`testcase.time`.
6. Suspected infrastructure/resource contention failures.
7. CI stage exit status reflects **all** required shards.

If a shard is cancelled before reporting and the aggregator passes because it saw XMLs from the other shards, that is a **pipeline quality-assurance bug**.

## 27. Triage when shards run slowly or fail intermittently

| Symptom | Common hypothesis | First evidence |
| --- | --- | --- |
| Kafka-heavy shard slow | Broker readiness/rebalance, many consumers | Kafka logs, lag, startup timeline |
| PostgreSQL connection timeout | Pool/DB `max_connections` exhausted | Hikari metrics, DB connections |
| Testcontainers startup failure | Docker memory/disk/CPU, image pull | Container logs, runner resources |
| Passes alone, fails in multi-shard | Namespace/fixture collision | Tenant/schema/topic IDs, cleanup logs |
| Heavy shard load skew | Bad duration estimate or setup difference | JUnit XML and CI phase timeline |
| More shards, no speedup | Runner queues/external bottleneck | Job queue, broker metrics |
| `@DirtiesContext` slowdown | Repeated context startups | Context cache-hit logs |
| HTTP test gets WireMock 404 | Shared server reset, stale URL | Request journal, mappings |
| Kafka event missed by consumer | Shared group, wrong offset, listener unready | Assignment, group ID, partition |
| Schema migration breaks other tests | DDL on shared DB/schema | SQL logs and resource ownership |
| Report files overwritten | Shared output path | Absolute path + run/shard |
| Gradle exits 0 with no XML | Shard filter matched nothing or skipped | Manifest, discovered/executed counts |

Procedure:

1. Confirm shard, commit, manifest, runner type, and timeline.
2. Break total time into queue, build, startup, execution, teardown/report.
3. Check shared dependency capacities during overlapping job runs.
4. Audit test namespaces, fixture owners, and cleanup logs.
5. Rerun the exact manifest under equivalent resource setups.
6. Temporarily reduce concurrency **to diagnose**, never treating it as a product fix.
7. For real races, add tests enforcing business invariants/barriers rather than moving classes to another shard.
8. Tune planner/resource limits or fixtures, then compare equivalent runs.

## 28. A/B testing a sharding strategy before broad rollout

To confirm a new planner genuinely improves performance, compare on the same inventory under comparable conditions:

| Condition | Baseline | Candidate |
| --- | --- | --- |
| Test inventory | Same commit | Same commit |
| CI runner profile | 4 vCPU / 8 GiB | 4 vCPU / 8 GiB |
| Shard count | 3 | 4 |
| Gradle forks/shard | 1 | 1 |
| JUnit parallel settings | Unchanged | Unchanged |
| Container topology | Unchanged | Unchanged |
| Distribution | Hash by class | LPT + resource-aware |
| Metrics | p50/p95 stage, cost, fail rate | Same metrics |

Do not draw conclusions from one faster candidate run where baseline may have hit a cold cache, broker restart, or different host. Gather multiple samples and compare median, tail, total runner-minutes, and flakiness.

Example **team-defined** acceptance criteria:

- Zero missing or duplicate test classes.
- Significant reduction in p50 stage wall time.
- p95 neither increases nor breaches SLAs.
- DB/broker remains within capacity budget.
- Zero increase in flaky/retry rates.
- Compute cost stays within budget.
- Ability to rerun a single shard using its saved manifest.

## 29. Hands-on exercise: sharding 12 test bundles by duration and resource

### Data

Assume a Spring Boot/JUnit/Testcontainers project with 12 test bundles; the durations below are hypothetical figures for a single runner profile, **excluding bootstrap**:

| Bundle | p50 | p90 | Resources | Notes |
| --- | ---: | ---: | --- | --- |
| EnrollmentApiIT | 140 s | 165 s | PostgreSQL, HTTP | Isolated fixture IDs |
| KafkaConsumerIT | 125 s | 180 s | Kafka, PostgreSQL | Isolated topic/group |
| MigrationIT | 115 s | 130 s | PostgreSQL/DDL | Dedicated container/schema |
| OutboxIT | 100 s | 140 s | PostgreSQL, Kafka | Isolated event IDs |
| CacheProjectionIT | 85 s | 100 s | Redis | Isolated key prefix |
| CertificateExportIT | 75 s | 95 s | PostgreSQL, files | Dedicated temp root |
| BrokerRecoveryIT | 70 s | 130 s | Kafka, proxy | Dedicated broker |
| TransactionIT | 65 s | 72 s | PostgreSQL | Row fixtures |
| HttpGatewayIT | 55 s | 70 s | WireMock | Dedicated server |
| NotificationIT | 45 s | 75 s | RabbitMQ | Isolated queue/binding |
| ValidationIT | 35 s | 40 s | HTTP | Lightweight |
| AuthorizationIT | 30 s | 38 s | HTTP, PostgreSQL | Tenant fixture |

### Tasks

1. Name namespaces/ownership for each bundle and identify destructive tests.
2. Assume setup costs of PostgreSQL 45 s, Kafka 60 s, Redis 15 s, Rabbit 20 s; note explicitly that these are exercise values.
3. Compute LPT across 3 shards using p50 and check each shard's total duration.
4. Group by Spring context/Testcontainers affinity, adding setup cost once per resource per lifetime.
5. Ensure `MigrationIT` and `BrokerRecoveryIT` never interfere with shared databases/brokers; assign dedicated containers or scoped serialization.
6. Enforce a constraint of at most 2 Kafka-heavy shards accessing shared Kafka concurrently.
7. Emit a manifest for three shards; validate union and disjointness.
8. Test four shards and compare predicted stage wall time, container startups, and runner-minutes.
9. Configure consistent Gradle filtering, JUnit parallel settings, and CI matrix.
10. Execute on real runners; collect JUnit XML, startup logs, and resource metrics.
11. Reconcile predicted vs. observed times per shard and bundle; flag outliers.
12. Verify a failed/cancelled shard is reported accurately without false green passes.
13. Store manifest/commit/run metadata to allow rerunning failed shards.
14. Recommend a final shard count based on p50/p95, cost, and flaky rate.

### Given–When–Then

| Given | When | Then |
| --- | --- | --- |
| Complete class list | Planner partitions shards | Zero missing or duplicate classes |
| Skewed durations | Applying LPT | Predicted critical path drops vs. equal class counts |
| Expensive Kafka startup | Grouping compatible setups | Measure real reuse and startup |
| Shared Kafka tolerates 2 jobs | CI scheduler places jobs | Broker never overloads |
| Destructive migration | Running in integration suite | Dedicated DB/schema owner |
| Dedicated Kafka topic/group | Two shards publish messages | No cross-consumption of events |
| A shard fails | CI collects artifacts | JUnit XML and logs preserved |
| A shard is cancelled | Aggregator runs | Pipeline fails or marks incomplete |
| New class lacks history | Planner runs | Clear fallback prediction and assignment |
| Scaling 3 to 4 shards | Running A/B comparison | Report both wall-time **and** runner-minutes |
| Resource starvation | Lowering concurrency carefully | Gather pool/CPU/broker evidence |
| Need failure rerun | Reading saved manifest | Executes exact test subset and profile |

### Self-assessment questions

1. Why does splitting class counts evenly not guarantee even durations?
2. Which shard determines stage wall time when shards run concurrently?
3. Which CI job phases does JUnit XML `testcase.time` fail to measure?
4. Why can p50 and p90 produce different shard assignments?
5. When should classes sharing a Spring context be grouped together?
6. Does `@ResourceLock` prevent two CI jobs from restarting a shared broker?
7. Why can separate shards still interfere with each other when sharing a DB?
8. Why should Testcontainers startup cost be accounted for per resource lifetime?
9. How does increasing shard count affect total runner-minutes?
10. How should a brand-new test class be estimated?
11. What two set invariants must manifest validation enforce?
12. If Gradle runs 0 tests and exits 0, should the pipeline pass?
13. Does an isolated Kafka consumer group guarantee isolated topic data?
14. When tests retry, why separate clean-pass from failed-attempt durations?
15. Can you conclude one algorithm is better from a single faster CI run?
16. When Postgres pools saturate, should you tune shard/fork limits or raise timeouts indefinitely?
17. Why is CI matrix `fail-fast: false` helpful for triage while still requiring stage failure when one shard fails?
18. A shard reports wall time double its predicted test time: which phase should you inspect first?
19. What is the risk if CI jobs pull manifests from two different commits?
20. How do you reproduce a failure accurately after the planner has rebalanced shards in later runs?

## 30. Pre-deployment CI checklist

- [ ] Test inventory comes from the exact commit with stable IDs.
- [ ] Every test class/bundle is assigned to exactly one shard, except intentional duplications.
- [ ] Class-to-shard manifest and plan version are stored per CI run.
- [ ] No-tests, missing selectors, and missing artifacts never pass.
- [ ] Duration history comes from JUnit XML, tracking p50/p90 and runner profiles.
- [ ] Startup and execution are never double-counted.
- [ ] New tests have duration fallbacks and low-confidence flags.
- [ ] Retries, failures, and skips are reported separately without masking flakiness.
- [ ] Resource signatures cover DB, Kafka/RabbitMQ, Redis, filesystem, HTTP, and network.
- [ ] Destructive tests have dedicated resources or scoped serialization.
- [ ] Spring context affinity and Testcontainers lifetimes are accounted for.
- [ ] Anti-affinity separates tests contending over shared brokers/DBs.
- [ ] Total concurrency across CI shards, Gradle forks, and JUnit methods is bounded.
- [ ] DB connections, broker consumers, Docker CPU/RAM/disk stay within budget.
- [ ] Fixtures use isolated namespaces; cleanup never deletes other shards' resources.
- [ ] JUnit `@ResourceLock` is never used as a distributed lock across JVMs.
- [ ] Broker/listener readiness and async terminal states are awaited properly.
- [ ] Gradle task filters execute the exact class selectors.
- [ ] JUnit XML, logs, and resource metrics are collected even when shards fail.
- [ ] Aggregator detects missing/cancelled shards and fails properly.
- [ ] Stage wall-time p50/p95, critical path, runner-minutes, and flaky rate are measured.
- [ ] Planner/shard count changes undergo A/B comparisons under equivalent conditions.
- [ ] Individual shards can be rerun accurately using saved manifests and commits.
- [ ] Reports exclude DB passwords, tokens, JWTs, and learner data.
- [ ] Examples of Gradle, JUnit, CI runners, and Testcontainers are checked against actual project versions prior to rollout.

## 31. Summary

**Sharding by actual duration and resources is a constrained load-balancing problem, not dividing class counts evenly.** JUnit XML and CI timelines must be read together to separate test execution from Spring contexts, Testcontainers, Gradle startup, runner queues, and reporting. LPT reduces load skew, while resource-aware scheduling must consider affinity, setup costs, exclusive tests, connection capacities, and contention risks.

For integration tests spanning APIs, services, PostgreSQL, Redis, messaging, and external dependencies, a sound plan relies on isolated fixture namespaces, aligned container/context lifetimes, complete reporting, and immutable, rerunnable manifests. Measure stage p50/p95, total runner-minutes, and flaky rates before raising shard counts. When the pipeline verifies zero missing/duplicate tests and preserves artifacts for every shard, the team accelerates CI while retaining reliable evidence of genuine integration bugs.
