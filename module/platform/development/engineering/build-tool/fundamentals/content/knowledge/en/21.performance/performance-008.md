# Distributing Test Work and Controlling Resource Contention

When a Java project has many unit tests and integration tests, running everything sequentially can stretch out the pipeline. Build tools and test frameworks allow distributing work across multiple processes, threads, or CI agents to utilize CPU capacity and shorten execution time. However, raising parallelism also causes multiple tests to access databases, network ports, files, services, or shared state concurrently.

Without controlling those resources, tests can contend, overwrite data, bind the same port, exhaust connection pools, or fail intermittently. A sound parallel setup must solve two problems simultaneously:

1. **Sensible work distribution:** splitting tests into concurrently runnable units and balancing durations across workers.
2. **Resource isolation:** giving each test its own data and resources, or synchronizing when sharing is unavoidable.

Simply increasing threads or forks does not automatically speed up builds. The goal is maximizing throughput within CPU, memory, I/O, and external service limits while keeping tests independent and results stable.

## 1. Levels of Parallelism in the Testing Workflow

A Java build can execute concurrently at several levels. Distinguish them because each level has a different state-sharing scope and configuration mechanism.

| Level | Concurrent Unit | Common Mechanisms | Shared State |
|---|---|---|---|
| Multi-project build | Modules/subprojects | Gradle parallel project execution, Maven reactor threads | May share daemon, filesystem, and external services |
| Task-level | Independent build tasks | Gradle task graph / worker leases | May share outputs or external resources if misconfigured |
| Test process/fork | Test groups in separate JVMs | Gradle `maxParallelForks`, Maven Surefire `forkCount` | Does not share static memory, yet still shares DB/ports/files/services |
| Test engine/thread | Test classes or methods in the same JVM | JUnit Jupiter parallel execution, TestNG/JUnit 4 | Shares static state, singletons, and JVM heap |
| CI sharding | Test groups across multiple runners/agents | Test matrix, test splitting, shard assignment | May share external databases, accounts, queues, or endpoints |

These levels can stack. For example, CI runs two shards, each shard builds multiple modules in parallel, each module spawns two test JVMs, and each JVM runs JUnit classes concurrently. Without calculating total concurrency, active workers can far exceed expectations.

### 1.1. Build Parallelism Is Not Test Parallelism

Gradle can execute independent tasks or subprojects concurrently, yet that does not automatically enable parallel execution inside JUnit. Conversely, JUnit can run test methods in parallel inside a single JVM even when the build has only one test task.

Maven can build multiple reactor modules via `-T`, while Surefire/Failsafe can fork JVMs to run tests. These mechanisms are distinct and multiply overall concurrency.

### 1.2. Process Isolation vs. Thread Concurrency

Multiple test JVMs provide stronger isolation for static state, system properties, and classloaders. Each JVM has its own heap. Still, processes share databases, filesystems, network ports, and external service quotas.

Multiple threads within one JVM save process creation overhead, provided tests are thread-safe. They can access the same singletons, static fields, in-memory caches, system properties, and mutable objects.

## 2. Choosing the Unit of Work Distribution

Not all tests suit the same level of parallelism.

| Test Type | Characteristics | Typically Suitable Distribution |
|---|---|---|
| Pure unit tests without shared state | Fast, low I/O, independent | Run many classes/methods in parallel |
| Unit tests using static/global state | Can affect other tests | Isolate JVMs or run sequentially/under selective locks |
| Database-backed tests | Consume connections and external state | Dedicated schema/database or namespaced data; limit workers |
| Tests starting servers | Consume RAM, ports, and startup time | Capped forks, dynamic ports, isolated environments |
| Tests calling external APIs | Subject to quotas, rate limits, and network latency | Mocks/sandboxes, concurrency limits |
| CPU-heavy tests | Can leverage multiple cores | Size workers to CPU and memory |
| I/O-heavy tests | Can bottleneck on disk/network | Measure throughput; avoid excessive workers |

A suite of lightweight, independent unit tests can run highly concurrently. A suite sharing a production-like database or a low-quota service needs strict bounds and isolation.

## 3. Gradle: Distributing Tests Across Multiple JVMs

With the Java Plugin, the `test` task has type `Test`. Gradle typically executes tests in a separate worker JVM. By default `maxParallelForks` is `1`, so test classes in the task are distributed through one worker process.

### 3.1. Configuring `maxParallelForks`

In `build.gradle.kts`:

~~~kotlin
tasks.test {
    maxParallelForks = 2
}
~~~

A value of `2` allows the `test` task to use up to two concurrent worker JVMs. Gradle distributes test classes across these workers. Each worker has its own heap and static state.

You can reference the machine's processor count as a guide:

~~~kotlin
tasks.test {
    maxParallelForks = Runtime.getRuntime()
        .availableProcessors()
        .coerceAtLeast(1)
}
~~~

This is only a starting point. Visible processor count does not reflect memory, container quotas, database connection limits, or per-test consumption. Do not match worker count to all cores if each test JVM needs heavy RAM or hits a tightly limited service.

### 3.2. Resource Limits on Test JVMs

You can cap heap per worker:

~~~kotlin
tasks.test {
    maxParallelForks = 2
    maxHeapSize = "1g"
    minHeapSize = "256m"
}
~~~

If each worker is allowed up to 1 GB heap and two workers run, test JVMs alone can require around 2 GB heap before accounting for the Gradle daemon, metaspace, thread stacks, native memory, and the OS.

Setting heap too low triggers `OutOfMemoryError` or constant GC. Setting it too high while increasing workers can exhaust runner RAM or get processes killed by the OS/container.

### 3.3. `forkEvery`: Recycling Workers After N Classes

Gradle provides `forkEvery`, specifying how many test classes execute in one test process before that process is replaced. The default `0` disables automatic re-forking by class count during the task.

~~~kotlin
tasks.test {
    maxParallelForks = 2
    forkEvery = 100
}
~~~

This example asks Gradle to recycle each worker after roughly 100 test classes. This limits the impact of memory leaks or accumulated state across test processes, at the cost of JVM startup overhead and reduced process reuse.

Do not set `forkEvery` to `1` as a blanket fix for unisolated tests. It only masks certain in-process state issues; shared databases, ports, and files can still collide.

### 3.4. Build-Wide Worker Limits

Gradle can cap concurrent worker leases:

~~~bash
./gradlew test --max-workers=4
~~~

Or configure in `gradle.properties`:

~~~properties
org.gradle.workers.max=4
~~~

This limit applies build-wide and governs task/worker scheduling. It prevents a single build from monopolizing machine resources. Test tasks also have `maxParallelForks`; consider both settings rather than looking at one in isolation.

### 3.5. Parallelizing Across Subprojects

In multi-project builds, Gradle can execute independent projects/tasks concurrently:

~~~properties
org.gradle.parallel=true
org.gradle.workers.max=4
~~~

Or via flags:

~~~bash
./gradlew build --parallel --max-workers=4
~~~

`--parallel` lets Gradle run tasks from independent projects concurrently. It does not automatically enable JUnit parallel execution. When multiple subprojects run test tasks and each opens multiple forks, total load climbs rapidly; cap build-wide workers and measure resources.

## 4. Gradle: Parallelizing Tests Inside One JVM

`maxParallelForks` creates multiple JVMs. To make JUnit Jupiter run classes or methods in parallel inside each JVM, enable JUnit Platform parallel execution.

A clean way is creating `src/test/resources/junit-platform.properties`:

~~~properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = same_thread
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 4
~~~

With this configuration:

- JUnit enables parallel execution;
- methods inside one class default to the same thread;
- test classes can run concurrently;
- desired parallelism is fixed at `4` for the engine.

This is a conservative starting point: independent classes execute in parallel while methods within a class stay sequential on the usual execution thread. Switch methods to `concurrent` only when their fixtures and state are concurrency-safe.

This can also be configured through Gradle:

~~~kotlin
tasks.test {
    useJUnitPlatform()
    systemProperty(
        "junit.jupiter.execution.parallel.enabled",
        "true"
    )
    systemProperty(
        "junit.jupiter.execution.parallel.mode.default",
        "same_thread"
    )
    systemProperty(
        "junit.jupiter.execution.parallel.mode.classes.default",
        "concurrent"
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

Pick one place to manage configuration so the same property is not set differently across `junit-platform.properties`, Gradle tasks, and CI.

### 4.1. Choosing a Parallelism Strategy

JUnit Jupiter supports configuration strategies such as:

| Strategy | Meaning |
|---|---|
| `dynamic` | Computes parallelism from processor count and a dynamic factor |
| `fixed` | Uses a specified fixed parallelism number |
| `custom` | Uses a custom configuration implementation |

In CI environments with explicit CPU/RAM quotas, `fixed` parallelism is usually more predictable. The `dynamic` strategy is convenient across varying machines, provided you understand how JUnit detects processors visible to the JVM.

### 4.2. Allowing Methods to Run in Parallel

If methods within the same class are truly independent, you can set:

~~~properties
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
~~~

Both classes and methods can then run concurrently under JUnit's model. Before enabling, verify:

- each test gets its own fixture;
- tests do not mutate static fields or system properties;
- methods do not share mutable instances/resources;
- database data is isolated;
- tests do not depend on ordering or state left by an earlier method.

If unsure, start with class-level parallelism, then enable method-level concurrency selectively on groups designed for independence.

### 4.3. Using `@Execution` to Select Scope

You can annotate classes or methods with `@Execution`:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

@Execution(ExecutionMode.CONCURRENT)
class IndependentCalculationTest {
    @Test
    void calculatesFirstCase() {
        // Test uses no shared mutable state.
    }

    @Test
    void calculatesSecondCase() {
        // Test is independent of other tests.
    }
}
~~~

This annotation is helpful when only certain test groups are permitted to run concurrently. However, the annotation does not make code thread-safe. Tests must still be designed without data contention.

## 5. Maven: Distributing Tests with Surefire and Failsafe

Maven typically uses:

- **Maven Surefire Plugin** for unit tests during the `test` phase;
- **Maven Failsafe Plugin** for integration tests across the `integration-test` and `verify` phases.

Both plugins have their own fork/process settings. When using JUnit Jupiter, engine-level concurrency should be managed via JUnit Platform properties; do not confuse `forkCount` with JUnit thread count.

### 5.1. Using `forkCount`

Maven Surefire example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <forkCount>2</forkCount>
        <reuseForks>true</reuseForks>
        <argLine>-Xms256m -Xmx1g</argLine>
    </configuration>
</plugin>
~~~

`forkCount` sets how many test JVMs can run concurrently for the module. `reuseForks=true` reuses forked JVMs across multiple test classes, cutting startup overhead. `argLine` passes JVM options to test processes.

If `forkCount` is set to `1C`, Surefire computes forks from the CPU cores visible to the JVM. This does not account for RAM, database connections, or service quotas; benchmark in CI before adopting it.

### 5.2. `reuseForks` and Isolation

With `reuseForks=true`, multiple test classes share one forked JVM. Static state or system properties left behind by one test can affect later classes if not reset.

With `reuseForks=false`, Surefire creates fresh processes per test class execution, increasing process isolation at higher startup and memory cost. This setting does not resolve database or port conflicts since processes still share external systems.

Do not set `reuseForks=false` to hide order-dependent tests. Fix tests to initialize and clean up state properly; choose process isolation only when it provides a clearly defined benefit.

### 5.3. JUnit Jupiter Parallel Execution in Maven

Place `src/test/resources/junit-platform.properties`:

~~~properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = same_thread
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 4
~~~

Surefire requires a version supporting JUnit Platform and matching test dependencies. The properties file is placed on the test runtime classpath, so JUnit Jupiter reads it when starting the engine.

If Surefire spawns two forked JVMs and each has JUnit parallelism of four, total test execution threads can exceed four. Account for both forks and engine concurrency.

### 5.4. Parallel Modes for JUnit 4 or TestNG

Surefire provides `parallel`, `threadCount`, and related options for providers/frameworks supporting that model. Conceptual example:

~~~xml
<configuration>
    <parallel>classes</parallel>
    <threadCount>4</threadCount>
</configuration>
~~~

Exact semantics depend on the test provider and framework. Do not apply these options expecting them to control JUnit Jupiter the way JUnit Platform properties do. For JUnit 5, configure parallel execution in the JUnit Jupiter engine.

### 5.5. Parallel Integration Tests with Failsafe

Failsafe shares similar fork configuration with Surefire:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <forkCount>2</forkCount>
        <reuseForks>true</reuseForks>
    </configuration>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Integration tests usually consume more external resources than unit tests. Before raising forks, verify how many database instances/schemas, ports, containers, and external services can be supported.

## 6. Maven: Parallelizing Multiple Modules

The Maven reactor can build independent modules concurrently with `-T`:

~~~bash
./mvnw -T 4 verify
~~~

Or relative to core count:

~~~bash
./mvnw -T 1C verify
~~~

Maven still obeys inter-module dependency relationships. Modules depending on another module wait until the dependency finishes per the reactor graph.

### 6.1. Combining Reactor Parallelism and Surefire Forks

Suppose Maven runs four modules concurrently and each module has `forkCount` set to `2`. In theory, up to around eight test JVMs can run simultaneously, before counting thread parallelism inside each JVM.

If each JVM also uses JUnit parallelism of four, potential test threads multiply even further. That is why every level should not be set independently to the CPU core count.

### 6.2. Setting Pipeline-Wide Limits

To keep total load bounded, you can:

- lower `-T` so fewer modules build simultaneously;
- lower `forkCount` for heavy integration tests;
- cap JUnit parallelism;
- separate fast unit tests from service-dependent integration tests;
- split CI jobs by test group rather than maxing out every concurrency layer.

One module can compile concurrently with another while still running tests sequentially if tests share an environment.

## 7. Distributing Tests Across Multiple CI Agents (Sharding)

When a test suite grows too large for a single runner, CI can split the test list into shards. Each shard runs on an independent agent or job.

Example:

~~~text
All tests
├── Shard 1: unit tests A-F
├── Shard 2: unit tests G-M
├── Shard 3: unit tests N-S
└── Shard 4: unit tests T-Z
~~~

Sharding cuts wall-clock time because multiple machines work simultaneously. However, shards must use deterministic partitioning without silently dropping or unintentionally duplicating tests.

### 7.1. Splitting by Package or Class

A simple approach splits classes by package, name, or test group. This is easy to configure, yet can become imbalanced if one package holds a few very slow integration tests.

Gradle can select tests via filters:

~~~bash
./gradlew test --tests "com.example.unit.*"
~~~

Maven Surefire can select specific classes:

~~~bash
./mvnw test -Dtest=PriceCalculatorTest,OrderMapperTest
~~~

In CI, each shard receives a distinct filter set. Verify that framework/plugin filters match the chosen patterns accurately.

### 7.2. Splitting by Historical Duration

If CI records per-test-class durations, groups can be balanced so total shard durations are roughly equal. This usually balances far better than equal class counts because test durations vary widely.

A simple algorithm:

1. sort test classes in descending order of duration;
2. assign the next class to whichever shard currently has the lowest total duration;
3. record each shard's test list as an artifact/configuration;
4. execute each shard and merge reports.

Historical durations must be refreshed periodically as tests evolve.

### 7.3. Never Shard by Non-Deterministic Test Discovery Order

Do not split tests based on unstable filesystem discovery order or randomness. Generate a deterministic test list and log shard assignments so failures remain reproducible.

### 7.4. Reporting and Test Failures

Each shard should write reports separately to avoid overwriting the same output directory. CI can collect and merge JUnit XML reports once all shards finish.

When a shard fails, logs should state:

- shard ID and total shard count;
- list of test classes executed;
- commit and build parameters;
- per-test durations;
- environment/worker identity;
- failed, skipped, or retried tests.

## 8. What Is Resource Contention?

Resource contention occurs when multiple tests or workers concurrently use a bounded or mutable resource.

Common categories:

| Resource | Contention Symptoms | Consequences |
|---|---|---|
| CPU | Many CPU-heavy tests running simultaneously | Context switching, rising runtimes |
| RAM/heap | Multiple large JVMs or containers running together | Heavy GC, OOMs, killed processes |
| Database connections | Many tests opening connections concurrently | Pool exhaustion, timeouts, overloaded server |
| Database data | Tests modifying the same rows/tables/schemas | Order-dependent results, overwritten data |
| Network ports | Tests binding the same fixed port | `BindException`, intermittent test failures |
| Filesystem | Tests writing the same files/directories | Overwritten files or reading partial writes |
| Queues/topics | Tests consuming from the same message stream | Stolen messages or wrong-test deliveries |
| External APIs | Many concurrent requests | Rate limits, quota exhaustion, or higher costs |
| Shared accounts | Tests mutating the same account's password/state | Tests interfere with each other |
| Locks | Workers waiting on the same lock | Bottlenecks, deadlocks, or timeouts |

Excessive concurrency can make resource wait time exceed useful execution time. Thus, performance must be measured system-wide, not merely by worker count.

## 9. Isolate Resources Before Reaching for Locks

The best strategy is usually giving each test or worker its own dedicated resources. Reach for locks to serialize access only when isolation is impossible.

### 9.1. Databases: Dedicated Schemas or Namespaces

If every test uses the `orders` table and deletes rows before running, two parallel tests can wipe out each other's data.

Isolation techniques:

- create a dedicated database per CI shard;
- create a dedicated schema per test class or worker;
- use a unique tenant/test ID per test;
- add a namespace key to test data;
- use transaction rollback when all operations stay within one transaction without out-of-band side effects;
- reset databases using controlled fixtures.

Namespace example:

~~~java
String testNamespace = "test-" + UUID.randomUUID();
~~~

Each test reads/writes only data under its own namespace and cleans up that namespace. Here a random UUID isolates test data; if written into build artifacts, randomness would instead introduce non-determinism.

### 9.2. Connection Pools

If each test opens a connection and 20 tests run simultaneously, the database must handle at least that many connections plus connections for the application and other tools. If the pool allows only 10 connections, tests will queue or time out.

Sum total connections from:

- number of test JVMs;
- test threads per JVM;
- max connections each test can hold;
- app/server fixture connections;
- migration or setup task connections.

Every test thread does not necessarily need a dedicated connection if tests share a bounded pool, provided tests do not hold connections open while waiting on networks or assertions.

### 9.3. Dynamic Network Ports

Never hardcode a port like `8080` across test servers. Two concurrent tests can bind the same port and one will fail.

Prefer binding port `0` so the OS allocates an available port, then read the assigned port from the started server. If the test framework provides a random-port mechanism, use it.

Avoid checking for a free port by opening a temporary socket, closing it, and starting the server on that port; another process can claim the port in the gap between those two steps.

### 9.4. Dedicated Temporary Directories

Each test should use its own temporary directory. With JUnit Jupiter:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Path;

class FileExportTest {
    @Test
    void writesExportIntoItsOwnDirectory(@TempDir Path tempDir) {
        Path output = tempDir.resolve("export.csv");
        // Test writes only inside its dedicated tempDir.
    }
}
~~~

Never write to a fixed path like `build/test-output/result.csv` across concurrent tests. If a shared directory is unavoidable, use unique filenames and controlled cleanup.

### 9.5. Queues, Topics, and External APIs

Create dedicated queues/topics or tag test messages with correlation IDs/namespaces. Tests consume only messages matching their run.

For external APIs, prefer mocks or sandboxes. When calling real endpoints, cap concurrency within quotas, use isolated accounts/test data, and implement controlled retries. Never let multiple tests mutate the state of a shared account simultaneously.

## 10. Sharing State Within the Same JVM

Tests running on multiple threads in one process share:

- static fields;
- singletons;
- in-memory caches;
- system properties;
- default locale/timezone;
- default security context;
- shared mocks or fixtures;
- mutable objects created in `BeforeAll`.

Unsafe example:

~~~java
class CounterTest {
    private static int counter = 0;

    @Test
    void incrementsCounter() {
        counter++;
        // Assertion depends on whether another test ran earlier.
    }
}
~~~

Results depend on thread scheduling. A cleaner approach creates per-test state or uses thread-safe objects when sharing is genuinely required.

### 10.1. Do Not Depend on Test Execution Order

Every test must prepare its own data without relying on an earlier test. Execution order can shift when parallel execution, test filtering, or CI sharding is enabled.

If test B passes only after test A, the two tests share a hidden dependency. Move shared setup into an explicit fixture or merge them into one deliberate scenario.

### 10.2. Resetting Global State

If a test modifies system properties, default locale, timezone, or singleton state, restore original values in `finally`/teardown even if assertions fail.

Example:

~~~java
String previous = System.getProperty("app.mode");
try {
    System.setProperty("app.mode", "test");
    // Exercise behavior under test.
} finally {
    if (previous == null) {
        System.clearProperty("app.mode");
    } else {
        System.setProperty("app.mode", previous);
    }
}
~~~

If multiple tests mutate system properties concurrently, individual save/restore still races. Use a resource lock or avoid mutating global properties in parallel tests.

## 11. JUnit Jupiter: Locking Shared Resources

JUnit Jupiter provides `@ResourceLock` to declare that a test uses a named resource. Other tests declaring the same resource lock are coordinated according to access mode.

Example locking system properties:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;
import org.junit.jupiter.api.parallel.Resources;

@ResourceLock(
    value = Resources.SYSTEM_PROPERTIES,
    mode = ResourceAccessMode.READ_WRITE
)
class SystemPropertyTest {
    @Test
    void changesOneSystemProperty() {
        // Modify property and restore after test.
    }
}
~~~

Tests sharing the same resource lock are scheduled by JUnit to prevent conflicting concurrent execution. Custom resource names can also be used for application resources.

### 11.1. Locks Are Scoped to the Test Engine

`@ResourceLock` coordinates only tests managed by the same JUnit engine within that execution scope. It is not a distributed lock and does not synchronize across:

- two separate Surefire/Gradle JVM forks;
- two separate Gradle test tasks;
- two Maven modules building in parallel;
- two CI agents;
- a test and an external application.

For databases or ports shared across processes, isolate with dedicated namespaces/ports or use an external lock with the appropriate scope.

### 11.2. `@Isolated`

If a class must run separately from other JUnit Jupiter tests in the same execution, use `@Isolated`:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Isolated;

@Isolated
class ChangesGlobalRuntimeStateTest {
    @Test
    void changesGlobalState() {
        // Test must run isolated from other Jupiter tests.
    }
}
~~~

This is meant for classes with hard-to-isolate global runtime state. Avoid marking many classes `@Isolated` when fixing fixtures or resource sharing allows safe parallel execution.

### 11.3. `@Execution(SAME_THREAD)`

You can keep a class or method sequential:

~~~java
@Execution(ExecutionMode.SAME_THREAD)
class UsesSharedFixtureTest {
    // Tests in this group run on the same thread.
}
~~~

Same-thread execution inside one class does not protect resources against tests in other JVMs or CI agents. Combine with proper isolation or locking.

## 12. Locks, Semaphores, and Application-Level Resource Caps

Sometimes tests need a resource with finite capacity, such as only two test licenses or an endpoint allowing at most three concurrent requests. You can use a semaphore or fixture-level concurrency limiter.

Java example:

~~~java
private static final Semaphore LICENSE_SLOTS = new Semaphore(2);

void runLicensedScenario() throws InterruptedException {
    LICENSE_SLOTS.acquire();
    try {
        // Use bounded resource.
    } finally {
        LICENSE_SLOTS.release();
    }
}
~~~

This semaphore synchronizes only threads inside the same JVM. It cannot bound multiple forks or CI agents. When limits exist in an external service, you need a system-wide slot/lease allocator or CI job limits.

### 12.1. Broader Locks Mean Lower Throughput

Locking the entire test suite to guard one configuration file forces all tests to run sequentially even if only a small group touches that file. Lock only the specific resource and only for the duration required.

### 12.2. Avoiding Deadlocks

When tests require multiple locks, acquire them in a consistent global order. Holding locks while waiting on network I/O, sleeps, or other tasks can stall workers. Keep lock hold times short and guarantee release on every path.

## 13. Calculating Parallelism from a Resource Budget

Worker count should be bounded by the scarcest resource, not CPU core count alone.

An estimation model:

~~~text
workers_cpu = usable CPU count
workers_memory = RAM remaining for tests / average RAM per test worker
workers_database = test connection budget / max connections per worker

workers_target <= min(
    workers_cpu,
    workers_memory,
    workers_database,
    external service limit
)
~~~

This is an estimation model, not a guaranteed formula. Reserve memory for the OS, Gradle/Maven processes, metaspace, thread stacks, native memory, and co-located runner services.

### 13.1. Memory Calculation Example

Suppose a CI runner has 12 GB usable RAM. The Gradle daemon and services need roughly 2 GB; reserve another 2 GB headroom. Each test JVM uses up to roughly 1.5 GB.

Remaining budget for test JVMs:

~~~text
12 GB - 2 GB - 2 GB = 8 GB
8 GB / 1.5 GB ≈ 5 workers
~~~

If the machine has 8 CPUs, the RAM-based estimate is 5 workers, so start testing at 4 or 5 rather than 8. Then measure actual heap, GC, CPU, and test duration to tune.

### 13.2. Database and External Quotas

Suppose a test database has a 30-connection max pool, with 5 connections reserved for the app and migrations. If each worker can open up to 4 connections, the theoretical limit is:

~~~text
(30 - 5) / 4 = 6 workers
~~~

In practice, leave headroom for unexpected connections and concurrent jobs sharing the database.

### 13.3. Oversubscription

When total threads/processes exceed what machine hardware can serve, the system thrashes on context switching, GC spikes, I/O queues grow, and tests stall waiting on each other. Raising workers beyond that point lengthens total completion time.

## 14. Measuring Effectiveness Before and After Enabling Parallel Execution

Do not judge effectiveness solely by higher worker counts. Measure:

- total wall-clock time;
- CPU time and CPU utilization;
- peak memory and GC pauses;
- database connection counts and pool wait times;
- network latency and rate limits;
- fixture setup/teardown time;
- flaky test or retry counts;
- longest shard duration;
- duration balance across workers.

Example measurement table:

| Configuration | Wall Time | Peak RAM | Avg CPU | Flaky Tests |
|---|---:|---:|---:|---:|
| 1 worker | 18 min | 3 GB | 35% | 0 |
| 2 workers | 11 min | 5 GB | 60% | 0 |
| 4 workers | 8 min | 9 GB | 85% | 2 |
| 8 workers | 12 min | OOM | 95% | 7 |

These numbers are illustrative only. They demonstrate that the fastest reliable configuration often sits between sequential and maximum parallelism. Rising flaky tests signal the need to fix isolation before scaling higher.

### 14.1. Grouping Tests by Characteristics

You can split pipelines into:

- fast, pure in-memory unit tests;
- unit tests touching the filesystem or global state;
- integration tests needing a database;
- tests starting containers/services;
- end-to-end tests spanning multiple systems.

Each group supports different concurrency. Pure unit tests can run with many workers, whereas end-to-end tests may use fewer workers because each test launches multiple services.

## 15. Flaky Tests Under Parallel Execution

A flaky test passes sometimes and fails other times under supposedly identical conditions. Parallel execution exposes race conditions previously masked by sequential runs.

Common causes:

- two tests mutating the same data;
- tests binding a fixed port;
- concurrent writes to a shared file;
- unreset static state;
- test order dependencies;
- sleep- or timing-based assertions;
- external API rate limits;
- cleanup running too late or skipped on failure;
- uncontrolled real clocks or random data.

### 15.1. Do Not Fix Flaky Tests with Endless Retries

Retries help distinguish transient infrastructure glitches from deterministic bugs, yet they do not cure race conditions. When enabling retries, record initial failures and retry counts, track flakiness rates, and plan root-cause fixes.

A test passing on retry may still be contending over resources and hiding real defects.

### 15.2. Reproducing by Varying Concurrency

To diagnose:

1. run the test class alone;
2. run related test groups together;
3. run with a single worker;
4. scale up to two, then four workers;
5. record seeds, shards, and worker IDs when randomization is used;
6. inspect shared resources and cleanup timing.

If failures appear only under concurrency, hunt for shared state or external resources. Do not assume the test runner itself is broken.

## 16. Designing Concurrency-Safe Tests

A well-structured test has clear setup, action, assertion, and cleanup. To run safely in parallel:

1. Create an isolated fixture per test.
2. Avoid mutable static state.
3. Use `@TempDir` or namespaced directories.
4. Use dynamic ports instead of fixed ports.
5. Create isolated databases/schemas/tenants or test-keyed data.
6. Never rely on test execution order.
7. Restore system properties, locale, timezone, and global state.
8. Clean up in teardown/`finally` even when assertions fail.
9. Mock external services or enforce quota-aware rate limits.
10. Lock only resources that cannot be isolated.
11. Log worker/shard/test IDs for traceability.
12. Verify suites under realistic CI concurrency, not just locally.

## 17. Diagnosing Resource Contention Incidents

| Symptom | Possible Cause | Resolution Direction |
|---|---|---|
| `BindException: Address already in use` | Multiple tests use the same port | Switch to dynamic ports and separate server lifecycles |
| Database pool timeout | Too many tests holding connections | Reduce workers, shorten connection hold times, raise pool carefully |
| Intermittent unique constraint violation | Shared test data or fixed IDs | Generate isolated data/namespaces |
| Overwritten or truncated files | Concurrent writes to the same path | Use temp directories or unique filenames |
| Test passes alone, fails in suite | Shared state, order dependency, or race | Check static/global state, fixtures, and locks |
| OOM when increasing forks | Total heap/native memory exceeds RAM | Reduce forks/heap, split jobs, or scale runner capacity |
| CPU near 100% yet build slows down | Oversubscription or contention | Lower concurrency, measure test groups |
| HTTP 429 or quota exceeded | Too many external requests | Mock/sandbox, rate-limit, or lower workers |
| Queue test receives wrong message | Consumers share topic/queue | Isolate topics/groups or correlation IDs |
| Failure occurs only across CI shards | Shared resources across shards | Namespace per shard, isolate DBs/accounts/ports |
| Tests hang or time out in parallel | Deadlock, coarse locks, or resource starvation | Collect thread dumps, check lock order, cap workers |

### 17.1. Collecting Thread Dumps When Tests Hang

If a test JVM hangs, thread dumps reveal threads waiting on locks, connections, or I/O. Collection methods depend on how the build tool launches JVMs and the CI environment. You can use JDK tools like `jcmd` or `jstack` against the test process PID when accessible.

Do not conclude a deadlock solely because a test runs long. Inspect thread states, stack traces, and awaited resources.

### 17.2. Auditing Connections and Ports

Fixture logs should record:

- test ID;
- worker/process ID;
- database/schema/tenant;
- allocated port;
- setup and teardown timestamps;
- open/closed connection counts.

This data helps detect whether two tests unexpectedly share the same resource.

## 18. Incremental Rollout Strategy

Do not turn on full concurrency everywhere at once. A safe rollout path:

**Step 1 — Establish a baseline.** Run the suite sequentially; record wall time, flaky rate, memory, and slow test groups.

**Step 2 — Isolate tests.** Fix shared data, ports, files, static state, and cleanup before raising workers.

**Step 3 — Parallelize independent classes.** Start with two Gradle forks or two Surefire forks; with JUnit Jupiter, enable concurrent classes while keeping methods in the same class sequential.

**Step 4 — Measure resources.** Monitor RAM, CPU, DB connections, external quotas, and test flakiness.

**Step 5 — Scale in controlled steps.** Increase incrementally and compare wall times; stop when throughput plateaus or contention rises.

**Step 6 — Shard test suites if needed.** Split test groups across CI agents using deterministic, duration-balanced partitioning.

**Step 7 — Monitor continuously.** Track flaky tests, durations, and resources after major changes.

## 19. Comprehensive Configuration Examples

### 19.1. Gradle: Capping Workers and Running Classes in Parallel

`build.gradle.kts`:

~~~kotlin
plugins {
    java
}

tasks.test {
    useJUnitPlatform()

    // Up to two test JVMs for this task.
    maxParallelForks = 2

    // Cap heap per test JVM.
    maxHeapSize = "1g"
}
~~~

`gradle.properties`:

~~~properties
org.gradle.parallel=true
org.gradle.workers.max=4
~~~

`src/test/resources/junit-platform.properties`:

~~~properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = same_thread
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 2
~~~

This configuration illustrates three distinct layers: project/task scheduling, test JVM forks, and JUnit class concurrency. Actual load also depends on how many modules/test tasks run simultaneously and how Gradle schedules worker leases. Measure in CI before increasing these values.

### 19.2. Maven: Reactor and Surefire

Build command:

~~~bash
./mvnw -T 2 verify
~~~

Surefire:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <forkCount>2</forkCount>
        <reuseForks>true</reuseForks>
        <argLine>-Xms256m -Xmx1g</argLine>
    </configuration>
</plugin>
~~~

JUnit Platform properties in `src/test/resources/junit-platform.properties`:

~~~properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = same_thread
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 2
~~~

If two modules run concurrently, each may spawn two forks, and each fork has JUnit parallelism of two. Potential test execution threads can be much higher than two. Tune one layer at a time and consider lowering forks or disabling JUnit-level concurrency for integration tests.

## 20. Practice Exercises

### Exercise 1 — Measuring Gradle Test Workers

Create a Java Gradle project with a set of unit tests. Run with defaults and record wall time. Set `maxParallelForks` to `2`, re-run, and compare time, CPU, and RAM. Continue to four workers if runner resources allow.

### Exercise 2 — Enabling JUnit Class Concurrency

Add `junit-platform.properties` with parallel enabled, default `same_thread`, and classes default `concurrent`. Create two independent test classes long enough to observe overlap. Record total completion time.

### Exercise 3 — Detecting Shared Static State

Create two test methods mutating a shared static counter. Run sequentially, then concurrently. Observe unstable results. Fix using isolated fixtures or proper thread-safe design.

### Exercise 4 — Port Conflicts

Create two integration tests starting servers on a fixed port. Run concurrently and observe `BindException`. Switch to server-assigned dynamic ports and re-run.

### Exercise 5 — Database Isolation

Create two tests modifying the same table and deleting data. Run in parallel to observe failures. Then assign dedicated schemas or namespaces per test/worker and compare.

### Exercise 6 — Maven Forks and Reactor Parallelism

Create a Maven multi-module project. Compare `mvn verify`, `mvn -T 2 verify`, and Surefire `forkCount` greater than one. Record test JVM counts and total concurrency.

### Exercise 7 — CI Sharding

Split a list of test classes into three shards. Ensure every test belongs to exactly one shard, output reports do not overwrite each other, and each shard uses its own data namespace. Merge reports after all shards complete.

### Exercise 8 — Finding the Optimal Point

Run the suite with 1, 2, 4, and 8 workers (within runner limits). Record wall time, peak RAM, CPU, DB connections, and flaky rate. Choose the configuration with strong throughput and stable results.

## 21. Self-Check Questions

1. How does build parallelism differ from test parallelism?
2. Which unit of work does Gradle `maxParallelForks` control?
3. What does `forkEvery` do and what is its cost?
4. Where is JUnit Jupiter parallel execution configured?
5. Why start with class concurrency before enabling method concurrency?
6. How does Maven `-T` differ from Surefire `forkCount`?
7. How do `reuseForks=true` and `false` affect isolation and process startup?
8. Why can fork counts and JUnit thread counts multiply total concurrency?
9. What must CI sharding guarantee to avoid skipping or duplicating tests?
10. Which external-to-JVM resources face contention most often?
11. Why are dynamic ports safer than fixed ports?
12. What scope does `@ResourceLock` protect and what does it not protect?
13. When should `@Isolated` or `@Execution(SAME_THREAD)` be used?
14. How do you estimate worker count from CPU, RAM, and database connections?
15. Why can raising workers make a build slower?
16. What symptoms point to flaky tests caused by race conditions?
17. Why do retries not replace resource isolation?
18. What data must be recorded to diagnose a failure occurring on only one CI shard?

Effective test distribution pairs appropriate parallelism with strong resource isolation. Start from independent tests, cap processes/threads within CPU and RAM budgets, isolate data and external services per test or shard, and measure before scaling concurrency further. Pipelines can then finish faster while keeping test results reliable and reproducible.
