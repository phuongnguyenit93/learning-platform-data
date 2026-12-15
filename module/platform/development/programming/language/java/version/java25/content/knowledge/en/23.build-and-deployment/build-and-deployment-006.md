# Running Functional, Concurrency, Integration, and Third-Party Library Tests

> **Chapter:** Build and Deployment  
> **Module scope:** `JAVA_VERSION_JAVA25` — building, testing, and deploying modern Java applications using JDK 25, build tools, test frameworks, and integration libraries.  
> **Goal:** Design a test suite covering business behavior, concurrency, real infrastructure integration, and third-party library compatibility; organize tests into the build pipeline; verify artifacts/runtimes before and after deployment.  
> **Update milestone:** Examples use JUnit 6.1.3 (GA, requires Java 17 or newer), Maven Surefire/Failsafe 3.6.1, Maven Compiler Plugin 3.16.0, and Testcontainers 2.0.5. Configurations focus on stable APIs on JDK 25; do not use JUnit 4 or legacy runners/providers. With Testcontainers 2.x, artifact modules have been renamed and the JUnit Jupiter extension is only project-verified for sequential execution.

A successful build does not prove an application works properly when run for real. Unit tests can validate calculations and business rules, yet fail to catch transaction, SQL, serialization, timeout, race condition, TLS configuration errors, or differences between build and production environments.

A good test suite must answer four questions:

1. **Is functionality correct?** Given specific input data and state, does the system return the right result according to the business contract?
2. **Is concurrency safe?** Can multiple requests updating data simultaneously, canceling tasks, or contending for resources cause race conditions, deadlocks, or data loss?
3. **Is integration correct?** Does the application communicate properly with the real database, broker, HTTP services, filesystem, and runtime?
4. **Are third-party libraries compatible?** Do library versions, transitive dependencies, providers, drivers, and the JDK runtime work together properly?

These four questions should be verified at different layers, then assembled into the build and deployment pipeline. Not every test needs to run on every commit; choose test depth based on cost and risk.

## 1. Test layering and goals of each layer

| Test layer | Scope | Relative speed | Best at detecting |
|---|---|---:|---|
| Unit / functional test | A single class or business rule, with dependencies replaced by fakes/mocks where appropriate | Very fast | Logic bugs, data boundaries, state, and exceptions |
| Component test | A module/service along with its main adapters | Fast to medium | Wiring, mapping, validation, and transaction boundary errors |
| Concurrent test | Multiple threads/tasks operating on a component concurrently | Medium | Race conditions, visibility, ordering, cancellation, and deadlocks |
| Integration test | Multiple real components such as application + PostgreSQL + broker | Medium to slow | SQL, transactions, protocols, serialization, migrations, and configuration |
| Contract / compatibility test | Interactions with external APIs or libraries per contract | Medium | Schema, API, version, and provider behavior changes |
| System / end-to-end test | Packaged application running like the deployment environment | Slow | Configuration, startup, routing, authentication, and cross-system business flows |
| Load / stress test | Production-like workload at large scale | Slow, resource-intensive | Throughput, latency, saturation, limits, and degradation under load |

Do not use one test layer to replace all others. Unit tests should make up the majority because they run quickly and localize failures easily. Integration tests are fewer, yet must verify boundaries that mocks cannot reliably simulate. End-to-end tests should focus on the most critical flows.

```mermaid
flowchart TD
    A["Source + dependency lock"] --> B["Compile with JDK 25 / --release 25"]
    B --> C["Unit & functional tests"]
    C --> D["Concurrent tests"]
    D --> E["Component & contract tests"]
    E --> F["Integration tests with real services"]
    F --> G["Package JAR / runtime image / container"]
    G --> H["Smoke test packaged artifact"]
    H --> I["Deploy staging / canary"]
    I --> J["Readiness, metrics, logs, and rollback gate"]
```

Each layer should produce traceable evidence: test reports, logs, artifact checksums, dependency reports, and smoke test results. When a step fails, the pipeline must retain enough information to pinpoint whether the error lies in source code, dependencies, build configuration, or runtime.

## 2. Setting up JDK and test frameworks for Java 25

The JDK used to run Maven/Gradle, the JDK used to compile, and the JDK used to run tests may differ. Declare them explicitly so developer machines, CI, and release environments do not accidentally use different configurations.

For projects setting Java 25 as the baseline:

- Use JDK 25 as the compile and test toolchain.
- Use `--release 25` to restrict source language, bytecode target, and Java SE APIs available in release 25.
- Pin Maven/Gradle Wrapper and build plugin versions.
- Only enable preview flags if source genuinely uses JDK 25 preview APIs; do not enable preview globally just because the project runs JDK 25.
- If production runs on another JDK, add that runtime to the test matrix.

### 2.1. JUnit 6 is the current choice

JUnit 6.1.3 is the GA release at the update milestone and requires Java 17 or newer to run. Thus it can run test suites on JDK 25. JUnit Jupiter remains JUnit 6's programming/extension model; familiar packages like `org.junit.jupiter.api` continue to be used.

Functional test example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class PriceCalculatorTest {

    private final PriceCalculator calculator = new PriceCalculator();

    @ParameterizedTest
    @CsvSource({
        "100, 0, 100",
        "100, 10, 90",
        "250, 20, 200"
    })
    void appliesDiscount(
            int originalPrice,
            int discountPercent,
            int expectedPrice) {

        assertEquals(
                expectedPrice,
                calculator.applyDiscount(originalPrice, discountPercent));
    }

    @Test
    void rejectsDiscountOutsideSupportedRange() {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.applyDiscount(100, 120));
    }
}
```

Tests express the business contract, not implementation details like how many times a private method was called. When internal algorithms are refactored while the contract output remains unchanged, tests should continue to pass.

### 2.2. Maven: configuring compiler and Surefire/Failsafe

Maven Surefire runs unit tests in the `test` phase. Maven Failsafe runs integration tests in the `integration-test` and `verify` phases. Failsafe also includes `post-integration-test` to clean up the environment after test failures before verifying the build in `verify`. Therefore, the full command typically used in CI is `mvn verify`, not just `mvn test`.

Example key configuration in `pom.xml`:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>6.1.3</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <release>25</release>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.6.1</version>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>3.6.1</version>
            <executions>
                <execution>
                    <goals>
                        <goal>integration-test</goal>
                        <goal>verify</goal>
                    </goals>
                </execution>
            </executions>
            <configuration>
                <includes>
                    <include>**/*IT.java</include>
                </includes>
            </configuration>
        </plugin>
    </plugins>
</build>
```

With this configuration, classes like `OrderServiceTest` are discovered by Surefire under standard test conventions; classes with the `IT` suffix are picked up by Failsafe for integration tests. If the project uses another naming convention, configure includes/excludes explicitly.

Common commands:

```bash
# Run unit/functional tests only
mvn test

# Run unit tests and package; does not run Failsafe integration tests yet
mvn package

# Run unit + integration tests and check final lifecycle results
mvn verify

# Run a single test class
mvn -Dtest=PriceCalculatorTest test

# Run a single integration test class via Failsafe
mvn -Dit.test=OrderRepositoryIT verify
```

Do not use `-DskipTests` or `-Dmaven.test.skip=true` as the default CI configuration. If creating a temporary artifact without tests is needed, there must be a full test job before release.

### 2.3. Gradle: toolchain and JUnit Platform

Gradle toolchains specify the JDK used to compile and run tests, independent of the JDK launching the Gradle daemon:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:6.1.3")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
    testLogging {
        events("passed", "skipped", "failed")
    }
}
```

Gradle runs tests in a separate JVM process and generates HTML/XML reports. When separating integration tests, use the JVM Test Suite plugin or create a dedicated source set and `Test` task; wire that task into the `check` lifecycle so CI does not omit it.

Example commands:

```bash
# Unit and functional tests
./gradlew test

# All verification tasks wired into check
./gradlew check

# Clean build and check
./gradlew clean check
```

Pin Gradle Wrapper and commit distribution checksum files if required by organizational policy. Do not rely on Gradle pre-installed on a developer machine to decide which version runs the build.

## 3. Writing functional tests against business contracts

Functional tests verify inputs, outputs, state, and side effects observable by users or other modules. A good test describes behavior in its test name and keeps arrange/act/assert concise.

Example of an ordering rule:

```java
@Test
void rejectsOrderWhenAvailableStockIsInsufficient() {
    var inventory = new InMemoryInventory();
    inventory.setAvailable("SKU-25", 2);

    var service = new OrderService(inventory);

    var exception = assertThrows(
            InsufficientStockException.class,
            () -> service.placeOrder("SKU-25", 3));

    assertEquals("SKU-25", exception.getSku());
    assertEquals(2, inventory.getAvailable("SKU-25"));
}
```

The test verifies both the exception and the invariant: when stock is insufficient, inventory quantity is not decremented. Asserting only the exception can miss bugs where the service mutates data before throwing.

### 3.1. Covering boundary cases

For each use case, test at least:

- Typical valid data.
- Empty, null, or missing required fields.
- Minimum/maximum values and out-of-bounds values.
- Business states where transitions are disallowed.
- Unauthorized users.
- Dependencies returning empty results, errors, or malformed data.
- Whether retries create duplicate side effects.
- Time, timezone, locale, and rounding if used by the business logic.

Do not mechanically write tests for every input combination. Choose equivalence partitions and boundaries meaningful to the business rules.

### 3.2. Using fakes/mocks in the right places

Mocks are useful when testing that an adapter invokes a dependency according to contract, but you should not mock everything in a single test. Mocking the repository, transaction manager, mapper, and domain service simultaneously may only verify that mocks were called according to a scripted scenario.

Practical rules:

| Component | Recommended approach |
|---|---|
| Pure calculation rules | Real objects, direct data |
| Clock or random | Injected Clock/Random for deterministic tests |
| HTTP client adapter | Mock in unit tests; HTTP stub or real service in integration tests |
| Database repository | Real database in critical integration tests |
| Message broker | Real broker in a container for serialization, ack, retry, and ordering |
| External payment system | Sandbox/contract tests; mocks for unit tests |
| Filesystem | Dedicated temporary directory per test |

Avoid mocking static/global APIs when collaborators can be explicitly injected. Dependencies replaceable via interfaces or functions generally make code easier to test and maintain.

## 4. Testing concurrent code deterministically

Concurrency tests must control when threads start, wait for each other, and finish. Using `Thread.sleep` to hope a race condition occurs makes tests dependent on CPU speed, the scheduler, and CI machine load.

Useful synchronization utilities in the JDK:

- `CountDownLatch`: wait for one or more threads to reach a synchronization point.
- `CyclicBarrier`: force a group of threads to arrive at a barrier together before proceeding.
- `Phaser`: coordinate multiple phases with dynamic participant counts.
- `Semaphore`: limit the number of concurrent tasks.
- `Future.get(timeout, unit)`: wait for a result with a time bound.
- `ExecutorService`: manage task group lifecycle; usable in try-with-resources since Java 19.

### 4.1. Example testing multiple concurrent updates

Suppose `Counter` must increment accurately when multiple workers call `increment()` concurrently. The test uses two latches: one confirms all workers are ready, and the other opens the starting gate:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class CounterConcurrencyTest {

    @Test
    @Timeout(value = 10, unit = TimeUnit.SECONDS)
    void doesNotLoseConcurrentUpdates() throws Exception {
        int workers = 4;
        int incrementsPerWorker = 10_000;

        var counter = new ThreadSafeCounter();
        var ready = new CountDownLatch(workers);
        var start = new CountDownLatch(1);
        var futures = new ArrayList<Future<?>>();

        try (var executor = Executors.newFixedThreadPool(workers)) {
            for (int i = 0; i < workers; i++) {
                futures.add(executor.submit(() -> {
                    ready.countDown();

                    if (!start.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                                "Start signal was not received");
                    }

                    for (int j = 0; j < incrementsPerWorker; j++) {
                        counter.increment();
                    }
                    return null;
                }));
            }

            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();

            for (Future<?> future : futures) {
                future.get(5, TimeUnit.SECONDS);
            }
        }

        assertEquals(
                workers * incrementsPerWorker,
                counter.value());
    }
}
```

The test sets deadlines at both the JUnit level and per Future. If a task deadlocks or stops responding, the test fails rather than hanging indefinitely. `ThreadSafeCounter` here is the class under test; if replaced with an unsynchronized `int`, the test can catch lost updates when repeated often enough.

Do not treat a single pass as absolute proof that no race exists. Repeat tests multiple times in a dedicated stress job, and use code inspection and tooling suited to the component's criticality.

### 4.2. Testing ordering and visibility

Some bugs lie not in addition, but in observation ordering:

- Thread B reads flag `ready = true` while related data is not yet visible.
- Two requests both check stock and then both deduct inventory.
- A canceled task keeps writing to the database.
- A listener receives a message before the transaction writing data commits.
- A cache returns an object currently being mutated by another thread.

Use barriers/latches to force threads into the exact contention region. Assert final invariants as well as side effects. When verifying happens-before, inspect usage of `volatile`, locks, atomics, and concurrent collections under the Java Memory Model.

### 4.3. Testing timeout, interrupt, and cancellation

A cancellation test needs to confirm that the task receives the interrupt, stops work, and releases resources. Do not merely assert that `cancel(true)` returns `true`.

```java
@Test
@Timeout(value = 5, unit = TimeUnit.SECONDS)
void cancelledTaskStopsCooperatively() throws Exception {
    var started = new CountDownLatch(1);
    var interrupted = new CountDownLatch(1);

    try (var executor = Executors.newSingleThreadExecutor()) {
        Future<?> future = executor.submit(() -> {
            started.countDown();
            try {
                new CountDownLatch(1).await();
            } catch (InterruptedException e) {
                interrupted.countDown();
                Thread.currentThread().interrupt();
            }
        });

        assertTrue(started.await(1, TimeUnit.SECONDS));
        future.cancel(true);

        assertTrue(interrupted.await(1, TimeUnit.SECONDS));
    }
}
```

The example verifies that the task responds to interrupts. In a real application, add assertions that transactions, sockets, files, or resources are closed/rolled back according to contract.

### 4.4. Do not use timeout as a synchronization mechanism

`@Timeout` is a guardrail to detect hung or overly slow tests. It does not guarantee a thread has reached the point being checked. Use latches/barriers to synchronize, then use timeouts to bound wait times.

Do not rely on:

- `Thread.sleep(100)` hoping a worker has run.
- Thread execution order matching submission order.
- The developer machine's CPU core count.
- A single passing manual test run.
- Assuming thread interruption equates to external operation rollback.

### 4.5. Parallel JUnit tests and testing concurrent code are two different things

JUnit 6 runs Jupiter tests sequentially by default. Parallel execution can be enabled via `junit-platform.properties`:

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 4
```

Enabling this mode runs multiple test cases at the same time. It **does not automatically test application thread safety**; each test must still keep its own data and resources isolated.

Use `@ResourceLock` when multiple tests access shared JVM resources such as system properties, locale, timezone, or shared files. Use `@Isolated` for classes that must run alone, never concurrently with other tests. For test databases, prefer per-test schemas/databases instead of locking the entire suite.

Only enable parallel execution after the test suite runs stably sequentially. Then increase concurrency gradually and address tests sharing resources.

### 4.6. Testing memory-model behavior and benchmarks

JUnit is well suited to checking application behavior and invariants. For low-level concurrent algorithms, memory visibility, or hard-to-reproduce interleaving variants, use [OpenJDK jcstress](https://openjdk.org/projects/code-tools/jcstress/) as a specialized stress-testing tool. For throughput/latency measurements, use a benchmark harness like JMH; never use unit test durations to draw performance conclusions.

## 5. Integration testing with databases, brokers, and HTTP services

Mocks can confirm the application invokes a repository, but do not prove SQL executes properly against a real database. Integration tests should use service versions compatible with production, independent data, and clear lifecycles.

Cases that warrant integration tests:

- SQL queries, indexes, constraints, and transaction rollbacks.
- Migrations from the current schema to the new schema.
- Message serialization/deserialization.
- Broker ack, retry, dead-letter, and ordering behavior.
- HTTP timeouts, TLS, authentication, and error mapping.
- Cache eviction, TTL, and serialization.
- File permissions, paths, and atomic moves if the application handles files.

### 5.1. Testcontainers 2.x for PostgreSQL

Testcontainers provides ephemeral containers for databases, brokers, and services runnable in containers. In Testcontainers 2.x, modules were renamed with the `testcontainers-` prefix; for example, `testcontainers-junit-jupiter` and `testcontainers-postgresql`.

Example Maven dependencies with BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-bom</artifactId>
            <version>2.0.5</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-postgresql</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Example repository test:

In Testcontainers 2.x, `PostgreSQLContainer` moved to package `org.testcontainers.postgresql` and is no longer a generic class. Use the `PostgreSQLContainer` type directly; `PostgreSQLContainer<?>` syntax and `org.testcontainers.containers.PostgreSQLContainer` imports belong to the legacy 1.x API.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;

import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.postgresql.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class CustomerRepositoryIT {

    @Container
    static final PostgreSQLContainer postgres =
            new PostgreSQLContainer(
                    DockerImageName.parse("postgres:17-alpine"));

    @Test
    void persistsAndReadsCustomer() throws Exception {
        try (var connection = DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
             Statement statement = connection.createStatement()) {

            statement.execute("""
                    create table customer (
                        id bigint primary key,
                        email varchar(200) not null unique
                    )
                    """);

            statement.executeUpdate("""
                    insert into customer(id, email)
                    values (25, 'test@example.invalid')
                    """);

            try (ResultSet result = statement.executeQuery(
                    "select email from customer where id = 25")) {
                result.next();
                assertEquals("test@example.invalid", result.getString(1));
            }
        }
    }
}
```

The example focuses on a real database and JDBC protocol. In a real project, invoke the application's repository/DAO to verify mapping, transactions, and migrations; do not only execute raw SQL directly from tests.

The image tag in the example is illustrative. For CI/release, pin an approved image version, or better yet pin its digest; update images in a controlled manner and re-run the integration suite.

### 5.2. Important note on Testcontainers and parallel tests

The Testcontainers JUnit Jupiter extension manages the lifecycle of fields annotated with `@Container`: static fields are shared across test methods in the class; instance fields are started/stopped for each test method. However, Testcontainers documentation states explicitly that this extension is only tested with sequential test execution; parallel execution is unsupported and may cause side effects.

Therefore:

- Do not place test classes using this extension in `CONCURRENT` execution mode.
- Do not enable global JUnit parallel execution assuming the extension automatically isolates containers.
- If testing concurrent requests against the same database, keep the container lifecycle sequential at the test class level and create concurrency inside **a single test method** with isolated data.
- If running multiple integration tests in parallel, manage container lifecycles or independent environments yourself; create distinct databases/schemas/queues/topics and resource names per test worker.
- Do not use reusable containers as the CI default; that feature remains experimental and project documentation advises against it for CI.

### 5.3. Isolating data and cleaning up

An integration test must clarify who owns data and when data is deleted:

- Create a separate database/schema or use a unique tenant ID.
- Use transaction rollback when the entire test runs inside a single transaction and the application does not commit on another connection.
- For message brokers, use separate topics/queues or purge messages after tests.
- For object storage, use separate buckets/prefixes.
- For filesystems, use temporary directories and clean up in `@AfterEach`/`@TempDir`.
- Never share production accounts or production data.
- Never rely on test execution order to prepare data for subsequent tests.

Running a test repeatedly must yield the same result. If a test only passes when run after another test, test data is coupled.

## 6. Testing HTTP integration and API contracts

When an application calls third-party HTTP APIs, verify:

- Request path, method, headers, and content type.
- Authentication tokens sent in the right place and absent from logs.
- Request/response JSON mapping and schema evolution.
- Timeouts, retries, backoff, and idempotency.
- HTTP 4xx/5xx statuses mapped accurately to business errors.
- TLS certificate validation and hostname verification.
- Behavior on empty, malformed, or oversized responses.

### 6.1. Separating adapter tests and contract tests

Adapter unit tests can use stubs/mocks to verify request construction and error mapping. Contract tests confirm the schema/API the service relies on. Integration tests use a sandbox or service container if real behavior can be reproduced.

Do not let unit tests call the public internet. An external endpoint can change data, rate-limit, slow down, or go offline; tests then become non-deterministic.

### 6.2. Testing retries properly

Retries can turn a transient failure into success, yet can also duplicate side effects. Test these scenarios:

1. First attempt returns 503, subsequent attempt succeeds.
2. Exhausting the retry budget returns an observable error.
3. Timeout after the server processed the request but before the client received the response.
4. Retrying a write operation with an idempotency key.
5. Not retrying authentication errors or unrecoverable data errors.
6. Backoff not exceeding the parent request deadline.

Retry tests should control responses via a fake clock or stub server; do not actually sleep for many seconds just to test backoff.

## 7. Testing third-party libraries

Third-party libraries can change APIs, default behavior, transitive dependencies, providers, or runtime requirements. When upgrading versions, do not merely check whether source compiles.

### 7.1. Testing at adapter boundaries

Build internal adapters around high-impact libraries, such as:

- Vendor HTTP SDKs.
- JDBC drivers.
- JSON/XML serializers.
- Cryptographic providers.
- Cloud storage clients.
- Messaging clients.
- ORM or migration frameworks.

Unit tests confirm the adapter transforms data and exceptions accurately. Integration/contract tests confirm the adapter interacts properly with compatible services or providers.

Do not write tests depending on private classes, internal packages, or internal object structures of a library. Test the public APIs the application actually uses.

### 7.2. Compatibility matrix

| Test axis | Must confirm |
|---|---|
| JDK | Compiles and runs on JDK 25; test production-supported runtime JDKs |
| Direct libraries | APIs, default behaviors, and exceptions do not change unexpectedly |
| Transitive dependencies | No version conflicts or unexpected dependency substitutions |
| Providers/drivers | Provider versions are compatible with algorithms, databases, or protocols |
| JPMS/classpath | Module names, reflective access, and service loading work |
| OS/architecture | Native libraries have binaries for target OS/CPU |
| TLS/security | Ciphers, trust store, certificates, and security policies are compatible |
| Serialization | Old and new data can be read per compatibility contract |
| License | Dependency licenses comply with distribution policy |
| Vulnerability | CVEs and advisories are evaluated prior to release |

If a library supports multiple server/protocol versions, run compatibility tests against the versions the organization actually commits to supporting. You do not need to test every possible version in existence; test the minimum supported version, current version, and planned upgrade version.

### 7.3. Inspecting the dependency graph

Maven:

```bash
mvn dependency:tree
mvn dependency:analyze
```

Gradle:

```bash
./gradlew dependencies
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
```

Look for these situations:

- Two different versions of the same library.
- Dependencies excluded that are still needed at runtime.
- Compile-time dependencies missing at runtime.
- Providers loaded in an unexpected classpath order.
- `ServiceLoader` failing to locate an implementation.
- Libraries pulling in old APIs removed from the JDK.
- Reflection accessing JDK internals requiring `--add-opens` or `--add-exports` that are no longer supported.

Do not blindly add `--add-opens` just to make tests pass. Identify which library depends on internal APIs, then update or replace it.

### 7.4. Pinning versions and managing changes

- Use Maven BOMs or Gradle version catalogs/platforms to align versions uniformly.
- Enable dependency locking if the project needs deterministic resolution results.
- Enable Gradle dependency verification to verify artifact checksums/signatures per policy.
- With Maven, use appropriate Enforcer rules to detect version conflicts, minimum JDK, and banned dependencies.
- Review release notes and security advisories before upgrading dependencies.
- Do not automatically upgrade all dependencies in production without a test matrix.

The goal is knowing exactly which artifacts the build uses, which repositories they came from, and which policies verified them.

## 8. Checking vulnerabilities, licenses, and SBOMs

Third-party library testing also encompasses supply-chain risk. An application with passing tests may still include dependencies with critical CVEs or incompatible licenses.

Required activities:

1. Scan direct and transitive dependencies for CVEs/advisories.
2. Assess exploitability and whether the application actually exercises affected code.
3. Verify licenses and distribution obligations.
4. Generate an SBOM to know the exact components contained in the artifact.
5. Store scan results tied to the artifact/version.
6. Establish clear policies for CVSS, exploitability, exceptions, and remediation SLAs.

CycloneDX provides plugins for Maven and Gradle to generate a Software Bill of Materials. This can be paired with OWASP Dependency-Check or OWASP dep-scan for vulnerability analysis. Scanners do not replace human review; findings must be triaged and false positives handled through a documented process.

### Example generating an SBOM with CycloneDX Maven Plugin

Plugin versions must be pinned and updated according to tested releases. Example invoking the goal:

```bash
mvn org.cyclonedx:cyclonedx-maven-plugin:2.9.3:makeAggregateBom
```

The output is typically a JSON/XML BOM file in the build directory. Keep the SBOM attached to the released artifact so you can answer: which dependencies and versions does production currently run, and do any new advisories affect it?

### Do not treat scanners as the sole gate

A secure pipeline combines:

- Dependency graph and locking/verification.
- Vulnerability scanning.
- License policy.
- SBOM.
- Release notes review.
- Integration tests on the real runtime.
- Image/container checks after packaging.

## 9. Running tests in parallel without flakiness

Running tests in parallel can shorten pipelines, but only works safely when tests are independent. Shared resources often cause hard-to-reproduce failures:

- One test modifies a system property while another reads it concurrently.
- Two tests write to the same file.
- Two tests use the same database row.
- Two tests purge the same queue/topic.
- One test changes the default timezone/locale.
- Tests share a static mutable singleton.
- Testcontainers extension manages containers in a lifecycle that does not support parallelism.

Before enabling parallel execution:

1. Run each test independently.
2. Run the entire suite sequentially multiple times.
3. Enable parallelism for pure unit tests first.
4. Isolate files, ports, database schemas, topics, and resource names.
5. Use `@ResourceLock`/`@Isolated` when JVM resources genuinely must be shared.
6. Increase parallelism gradually and monitor failure rates.
7. When a test fails, preserve the seed, logs, and thread dumps if available.

Do not use flaky test reruns to hide race conditions. Reruns can be helpful for collecting evidence, yet flaky tests must be analyzed and fixed.

## 10. Verifying build configuration and execution on JDK 25

A project may compile on a new JDK yet run on a runtime lacking modules, providers, or native libraries. Verify both the build JDK and runtime image.

### 10.1. Verifying the release target

```bash
java --version
javac --version
mvn --version
./gradlew --version
```

With Maven Compiler Plugin, `<release>25</release>` instructs the compiler to restrict APIs to Java SE 25. Unlike setting source/target alone, `--release` also controls the set of platform APIs that can be referenced.

### 10.2. Testing preview features intentionally

If the project uses JDK 25 preview APIs:

- Compile with `--enable-preview --release 25`.
- The test JVM must also include `--enable-preview`.
- The production runtime must be JDK 25 matching that feature set and enable preview when running.
- Do not distribute classes using preview APIs as portable artifacts for other JDKs.
- Separate preview profiles from stable builds if preview is only used experimentally.

If source does not use preview APIs, do not add preview flags to all tests and launch scripts.

### 10.3. Testing on supported runtimes

A minimum matrix should include:

| Job | JDK | Purpose |
|---|---|---|
| Build baseline | JDK 25 | Compile with `--release 25`, run primary tests |
| Production runtime | Exact production JDK | Verify behavior, startup, and providers |
| Compatibility | Other JDKs if organization commits to supporting them | Detect runtime differences |
| Container image | Runtime image to be released | Verify modules, native libs, permissions, and config |

Do not run tests only inside the IDE. CI must use Wrappers/toolchains and declared runtimes to reproduce results.

## 11. Testing the artifact after packaging

After source tests pass, build the artifact and test the artifact itself. Tests on the development classpath do not guarantee the packaged JAR/container has the right dependencies or resources.

Useful checks:

- Manifest, main class, and version metadata.
- Resource files, migration scripts, and service descriptors present in the JAR.
- Dependencies packaged or resolved properly.
- No test-only dependencies or secrets included.
- Native libraries match the target architecture.
- Logging/configuration overridable via environment.
- TLS trust store and timezone data present if needed by the application.
- Startup and shutdown work inside the container.

### 11.1. Testing an executable JAR

```bash
mvn clean verify
java -jar target/application.jar --help
```

`--help` is only an illustrative smoke test if the application supports that option. For web services, run the artifact in a test environment and verify the readiness endpoint, a critical request flow, and graceful shutdown.

### 11.2. jlink and jpackage

If packaging a custom runtime image:

- Use `jdeps` to analyze module dependencies.
- Build the runtime with `jlink` containing the modules the application truly needs.
- Run integration/smoke tests on the newly created runtime image.
- Use `jpackage` if OS-native installers/packages are needed.
- Test installation, upgrade, uninstall, file permissions, and service startup on a clean environment.

Do not conclude a runtime image is valid just because `jlink` succeeded. Modules loaded via reflection or `ServiceLoader` may not be fully detected by static analysis; add modules intentionally and test real execution paths.

## 12. Post-deployment smoke tests and verification

Smoke tests confirm the newly deployed application can start and perform essential behaviors. They do not replace the integration suite, yet catch configuration and packaging defects missed by pre-deploy tests.

Post-deployment checklist:

1. Process/container starts successfully.
2. Readiness endpoint returns healthy only after mandatory dependencies are ready.
3. Liveness endpoint reflects process health without depending on all external services.
4. Database connections and migrations are in the expected state.
5. Broker consumers/producers connect and operate.
6. Authentication/TLS/certificates are valid.
7. A test read request and test write request succeed in a safe test namespace.
8. Logs, metrics, and tracing are emitted.
9. Graceful shutdown does not drop in-flight transactions/messages.
10. Canary/rollout does not push error rates or latency over thresholds.

Do not run smoke tests that write real data into production tenants unless cleanup and idempotency mechanisms exist. Use synthetic identities, test resources, or health endpoints designed for that purpose.

### Rollback and migrations

If a release includes database migrations, rolling back the application does not automatically roll back the schema. Design migrations to be backward-compatible whenever possible: add nullable columns, deploy compatible read/write code, backfill, and only remove legacy structures in a subsequent release. Test upgrading from the current schema and verify data after migration.

## 13. Organizing the CI pipeline by cost and risk

Not every test needs to run after every documentation edit or every commit. A pipeline can be tiered:

| Stage | Step | Goal |
|---|---|---|
| Pull request | Compile, unit/functional tests, static analysis | Fast feedback |
| Pull request | Critical concurrent tests, component tests | Catch races and module defects |
| Pull request or merge gate | Integration tests with Testcontainers | Verify database/protocol |
| Nightly | Stress, compatibility matrix, full integration | Catch rare bugs and regressions |
| Release candidate | Dependency/license scan, SBOM, package smoke tests | Verify artifact |
| Staging | Deploy smoke, migration, canary validation | Verify runtime |
| Production | Health/metrics/error-rate monitoring | Confirm safe rollout |

Retain test reports, logs, thread dumps, container logs, and artifact checksums as CI artifacts. When an integration test fails, you need to know the container image, JDK, plugin versions, test seed, and dependency lock used.

### Release gates

A release may require:

- Zero failing critical functional tests.
- Zero confirmed concurrent regressions.
- Mandatory integration tests passing.
- Zero unapproved CVE/license blockers.
- SBOM generated and attached to the artifact.
- Artifact smoke tests passing.
- Staging readiness/latency/error-rate within thresholds.
- Rollback plan and responsible owner identified.

Exceptions must record justification, scope, approver, and expiration; do not turn test skipping into an anonymous toggle in the pipeline.

## 14. Common issues and troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| Tests pass locally, fail in CI | Different JDK/toolchain or timezone | Pin toolchain, locale, timezone, and runtime |
| Integration tests do not run | Wrong naming pattern or Failsafe execution | Check `*IT` and run `mvn verify` |
| Maven reports no JUnit tests found | Missing engine/launcher or outdated plugin | Use JUnit Platform and compatible Surefire |
| Gradle does not discover tests | Wrong source set/test task classpath | Check source sets, `testClassesDirs`, and `classpath` |
| Concurrent tests fail randomly | Shared mutable state or sleep-based synchronization | Use latches/barriers and isolate resources |
| Testcontainers hits races in parallel runs | JUnit extension does not support parallelism | Run sequentially or manage containers/resources manually |
| Integration test sees data from prior test | Shared database/schema/queue | Create isolated resources and clean up |
| Test timeout | Deadlock, I/O without timeout, or worker ignores interrupts | Capture thread dumps, bound I/O, and handle cancellation |
| Mock tests pass yet production fails | Mocks do not simulate real protocols/SQL/providers | Add integration/contract tests |
| Upgrading dependency causes `NoSuchMethodError` | Out-of-sync transitive dependencies | Check dependency tree, BOM, and lockfiles |
| `ServiceLoader` cannot find provider | Missing descriptor/module declaration | Test on runtime image and module path |
| New JDK reports access errors | Library uses JDK internals | Update/replace library rather than relying long-term on `--add-opens` |
| Container runs locally yet fails in CI | Different Docker daemon, ports, or images | Check Docker runtime and pin images |
| SBOM misses dependencies | Scanner did not read the right artifact/lock/configuration | Run against the exact module and build configuration |
| Artifact passes tests yet fails startup | Resources, modules, or config not packaged | Smoke test the real packaged artifact/container |

## 15. Hands-on exercises

### Exercise A — Functional tests for an order service

1. Write tests for valid order creation.
2. Test missing SKU, negative quantity, and zero quantity.
3. Test insufficient stock and confirm inventory is not decremented.
4. Test discounts at boundaries.
5. Test retries without creating duplicate orders.
6. Use parameterized tests for input partitions.

### Exercise B — Concurrent tests for inventory

1. Create a `ThreadSafeInventory` with finite stock.
2. Use multiple workers placing orders simultaneously.
3. Use `CountDownLatch` to start workers concurrently.
4. Assert total units sold do not exceed initial stock.
5. Assert zero negative or duplicate orders.
6. Repeat the test in a stress job and collect logs on failure.

### Exercise C — Integration tests with PostgreSQL

1. Use Testcontainers 2.x to run PostgreSQL.
2. Run schema migrations from an empty state.
3. Persist and read an order via the real repository.
4. Test unique constraints and transaction rollbacks.
5. Run two competing transactions updating inventory.
6. Verify test independence and proper cleanup.

### Exercise D — Third-party HTTP client

1. Write an adapter for a provider API.
2. Test request mapping and authentication using a stub.
3. Test 4xx, 5xx, timeouts, and malformed responses.
4. Test retries with idempotency keys.
5. Run contract tests against supported API schemas.
6. Upgrade SDK version and re-run the compatibility suite.

### Exercise E — Build and deployment

1. Configure JDK 25 toolchain and `--release 25`.
2. Run `mvn verify` or `./gradlew check`.
3. Generate an SBOM and scan dependencies/licenses.
4. Package an executable JAR or container.
5. Run smoke tests on the packaged artifact.
6. Deploy to staging, verify readiness and migrations.
7. Test graceful shutdown and rollback per the runbook.

**Completion criteria:** learners build a layered test suite; verify race conditions using synchronization primitives; use real databases/containers for integration tests; assess library compatibility and dependency risk; produce artifacts with SBOMs; and verify artifacts in the deployment environment.

## 16. Pre-release review checklist

- [ ] JDK toolchain, compiler release, and runtime target explicitly declared.
- [ ] Unit/functional tests cover business rules and boundary cases.
- [ ] Concurrent tests use latches/barriers or appropriate primitives, not `Thread.sleep`.
- [ ] Test timeouts bound wait duration without replacing synchronization.
- [ ] Cancellation/interrupts and cleanup are verified.
- [ ] Integration tests use production-compatible databases/brokers/protocols.
- [ ] Test data and external resources are isolated.
- [ ] Testcontainers JUnit extension does not run in parallel outside supported scope.
- [ ] Third-party adapters have contract/compatibility tests.
- [ ] Dependency graph, locks, and version alignment reviewed.
- [ ] License and vulnerability scans have results.
- [ ] SBOM generated for the exact artifact.
- [ ] JAR/runtime image/container smoke-tested.
- [ ] Readiness, migrations, logs, metrics, and graceful shutdown verified.
- [ ] Rollout/rollback plan and release evidence exist.

## 17. Official references

1. [JUnit 6.1.3 User Guide](https://docs.junit.org/6.1.3/overview.html): current JUnit version, Java 17+ requirement, and Jupiter/Platform model.
2. [JUnit 6.1.3 — Parallel Execution](https://docs.junit.org/6.1.3/writing-tests/parallel-execution.html): execution modes, parallel configuration, `@ResourceLock`, and `@Isolated`.
3. [JUnit 6.1.3 — Timeouts](https://docs.junit.org/6.1.3/writing-tests/timeouts.html): time limits for tests and lifecycle methods.
4. [JUnit 6.1.3 — Build Support](https://docs.junit.org/6.1.3/running-tests/build-support.html): configuring JUnit Platform in Maven and Gradle.
5. [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/): unit test lifecycle and reporting.
6. [Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/): integration-test, post-integration-test, and verify lifecycle.
7. [Maven Compiler Plugin — `--release`](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html): compiling against specific API and language releases.
8. [Gradle Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): selecting compile/test JDKs independently from the JVM running Gradle.
9. [Gradle Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): Test task, reports, test suites, forks, and parallel execution.
10. [Testcontainers — JUnit Jupiter Integration](https://java.testcontainers.org/test_framework_integration/junit_5/): container lifecycle and the extension's sequential execution limit.
11. [Testcontainers — Release Notes](https://github.com/testcontainers/testcontainers-java/releases): artifact/module naming and package changes in the 2.x branch.
12. [Testcontainers 2.0.5 — PostgreSQLContainer API](https://javadoc.io/static/org.testcontainers/testcontainers-postgresql/2.0.5/org/testcontainers/postgresql/PostgreSQLContainer.html): package, constructors, and class type of PostgreSQL container in 2.x.
13. [Testcontainers 2.x — JUnit Jupiter Artifact](https://central.sonatype.com/artifact/org.testcontainers/testcontainers-junit-jupiter/2.0.5): extension artifact coordinates.
14. [Testcontainers 2.x — PostgreSQL Artifact](https://central.sonatype.com/artifact/org.testcontainers/testcontainers-postgresql/2.0.5): PostgreSQL module.
15. [OpenJDK jcstress](https://openjdk.org/projects/code-tools/jcstress/): stress-testing tool for concurrency behavior and the Java Memory Model.
16. [CycloneDX Tool Center](https://cyclonedx.org/tool-center/): SBOM generation tools for Maven and Gradle.
17. [OWASP Dependency-Check](https://owasp.org/www-project-dependency-check/): analyzing dependencies with known vulnerabilities.
18. [OWASP dep-scan](https://owasp.github.io/www-project-dep-scan/): dependency/container scanning and SBOM/VDR generation.

**Key takeaway:** Functional tests verify business contracts; concurrent tests control interleaving with synchronization primitives; integration tests use real dependencies at critical boundaries; compatibility tests verify libraries and dependency graphs; smoke tests verify artifacts after packaging. On Java 25, pin toolchains and plugins, use current JUnit 6, manage Testcontainers 2.x artifacts/lifecycles properly, generate SBOMs, and keep test evidence tied to the release.
