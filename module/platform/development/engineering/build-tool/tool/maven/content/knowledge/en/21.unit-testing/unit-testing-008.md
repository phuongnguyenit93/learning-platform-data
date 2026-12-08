# Parallel Execution and Shared Resource Control in Maven Unit Testing

## 1. Why do tests pass sequentially yet fail when run in parallel?

A unit test suite typically runs many independent test cases. As total duration grows, teams want to utilize CPU cores by running multiple tests concurrently. **Parallelism can shorten build times**, yet it can also expose hidden dependencies on shared state that sequential ordering previously masked.

Common symptoms include:

- Test A sets a **system property** while Test B reads or modifies the same property; when interleaved, results deviate from expectations.
- Multiple tests write to **a temporary file with a fixed name**, overwriting data or reading stale content.
- Tests share **static mutable state**, singletons, caches, mocks, or non-thread-safe collections.
- Two tests bind the **same TCP port**, update the same database table, or share a schema or test account.
- Tests alter **default Locale, TimeZone, `System.out`/`System.err`**, simulated environment variables, or external state.
- Concurrent setup and cleanup cause one test to delete data another test still needs.
- CPU, RAM, heap, DB connection counts, or container limits are exhausted when running many tests simultaneously.

Common root cause: tests were written assuming **"I am the only test running."** That assumption breaks once JUnit, Surefire, the Maven reactor, or CI spawns multiple threads or processes.

**Lesson objectives:** distinguish the layers of parallelism, enable the proper mode for **JUnit Jupiter**, protect shared resources with `@ResourceLock`, isolate files via `@TempDir`, understand `forkCount`/`reuseForks`/`-T`, and build a strategy that is both fast and reliable.

## 2. Three distinct layers of parallelism in Maven

Saying "make Maven run tests in parallel" can refer to three independent mechanisms:

| Layer | Controlled by | Unit of execution | Example |
| --- | --- | --- | --- |
| **Tests within the same JVM** | **JUnit Jupiter parallel execution** via `junit-platform.properties` or configuration parameters | Test classes and test methods | Two test methods run on separate worker threads inside one fork. |
| **Multiple forked JVMs** | **Maven Surefire Plugin** `forkCount`, `reuseForks` | Separate JVM processes | Surefire runs test classes across multiple JVMs; static state is not shared across processes. |
| **Multiple Maven modules** | **Maven Core** `-T` | Modules in the reactor | `mvn -T 2 verify` processes independent modules concurrently. |

A fourth layer is **multiple CI jobs or independent runner machines**. They may still touch a shared database or artifact server while running in separate JVMs, processes, and usually separate local filesystems.

A realistic architecture:

~~~text
CI pipeline (may run multiple jobs concurrently)
  |
  +-- Maven reactor: -T 2
        |
        +-- module-a / Surefire forkCount=1
        |     |
        |     +-- JUnit Jupiter worker threads (parallelism=4)
        |           +-- Test A
        |           +-- Test B
        |           +-- Test C (ResourceLock)
        |
        +-- module-b / Surefire forkCount=1
              |
              +-- JUnit Jupiter worker threads (parallelism=4)
                    +-- Test D
                    +-- Test E
~~~

**Total concurrency can exceed the number configured at any single layer** because multiple modules, forks, and jobs run simultaneously. Do not look at `parallelism=4` and conclude the entire CI environment runs at most four tests at once. Actual thread counts are also affected by how JUnit uses `ForkJoinPool`.

### At what scope are resources shared?

- **Static fields, system properties, default Locale, and TimeZone:** shared within **one JVM**, not directly across separate JVMs.
- **Filesystem, network ports, databases, containers, and remote services:** can be shared across **multiple JVMs, multiple modules, and even multiple CI jobs**.
- **JUnit Jupiter `@ResourceLock`:** coordinates among tests managed by the **same JUnit Jupiter execution engine** using the **same lock key**. It **is not an inter-process or distributed lock**.
- **`@Execution(SAME_THREAD)`** does not grant exclusive access across the entire suite; it only sets the execution mode for that node in JUnit's test tree.

That is why a test annotated with `@ResourceLock` can still collide with another Surefire fork process or another CI pipeline hitting the same database.

## 3. Where does Surefire execute unit tests in the lifecycle?

For standard `jar` packaging, running:

~~~bash
mvn test
~~~

steps Maven through the phases up to **`test`**: processing main resources, compiling main code, processing test resources, compiling tests, and running the **`surefire:test`** goal via standard lifecycle bindings.

Common paths:

~~~text
src/main/java/              main sources
src/test/java/              test code
src/test/resources/         test configuration, e.g., junit-platform.properties
target/classes/             compiled main classes
target/test-classes/        compiled test classes and resources
target/surefire-reports/    test reports
~~~

**Surefire** selects tests and invokes the test framework through its matching provider. With **JUnit Jupiter**, the JUnit Platform engine manages parallel execution at the test method/class level. Therefore, **do not simply set `<parallel>methods</parallel>` in Surefire expecting JUnit 5 to run multithreaded**.

Surefire's `parallel`/`threadCount` options are documented specifically for the **JUnit 4 and TestNG providers**; for **JUnit Platform/Jupiter**, control in-JVM test concurrency via **`junit.jupiter.execution.parallel.*` properties**.

Note: newer Maven Surefire documentation reflects changes in default providers across versions; the principle of separating **JUnit Platform controls** from **Surefire fork controls** remains vital. Always check docs for the **exact Surefire version** your project uses.

### Surefire and Failsafe

- **Surefire** typically runs **unit tests** in the `test` phase.
- **Failsafe** typically runs **integration tests** in `integration-test` and checks results in `verify`, depending on plugin configuration and test naming.
- A shared DB or test server can suffer collisions between unit and integration tests if builds/profiles are misconfigured. Do not copy unit-test parallel settings wholesale onto integration tests touching out-of-process resources without verification.

## 4. JUnit Jupiter is not parallel by default

In JUnit 5/Jupiter, **parallel execution is opt-in**. To enable it, first set:

~~~properties
junit.jupiter.execution.parallel.enabled=true
~~~

Yet **that single line is not enough to make all tests run concurrently**. JUnit also defines execution modes:

- **`SAME_THREAD`**: runs the test on the thread associated with its parent node, typically yielding sequential execution.
- **`CONCURRENT`**: allows concurrent execution unless lifecycle constraints or resource locks prevent it.

Common mode selection:

~~~properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
~~~

Place this in **`src/test/resources/junit-platform.properties`** so JUnit Platform loads it during test execution. Parameters can also be passed via Surefire `configurationParameters`, though **you should avoid declaring conflicting values in multiple places** where precedence becomes unclear.

### Enabling parallelism for only part of a suite

If you are not ready to run the whole suite concurrently, keep the default `same_thread` and opt in safe test classes with:

~~~java
import org.junit.jupiter.api.parallel.Execution;
import static org.junit.jupiter.api.parallel.ExecutionMode.CONCURRENT;

@Execution(CONCURRENT)
class IndependentTest {
    // Tests here must genuinely be independent and thread-safe.
}
~~~

This is an **illustrative Java snippet**, not a standalone test file. `@Execution(CONCURRENT)` does not remove the need for `junit.jupiter.execution.parallel.enabled=true`.

For classes using `@TestInstance(PER_CLASS)` or method ordering such as `@TestMethodOrder`, JUnit Jupiter enforces conservative concurrency rules. If you force concurrent mode anyway, you **must ensure instance fields and lifecycle methods are thread-safe** first; never use annotations to force concurrency over shared mutable state.

## 5. Limiting parallelism: fixed, dynamic, and real-world resources

JUnit Jupiter supports configuring a **parallel execution strategy**, commonly:

- **`fixed`**: sets the desired parallelism directly.
- **`dynamic`**: computes parallelism from the CPU count reported to the JVM multiplied by a factor.
- **`custom`**: supplies a custom strategy for specialized organizational requirements.

Conservative example for an experimental module:

~~~properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=2
~~~

**`parallelism=2` is the desired parallelism, not a hard cap guaranteeing only two threads exist in the entire JVM.** JUnit Jupiter uses `ForkJoinPool`; when threads block or synchronize, actual thread counts can exceed the parallelism target. Supported JUnit 5 versions also offer `junit.jupiter.execution.parallel.config.fixed.max-pool-size` if you need to cap pool threads; use it carefully with blocking tests to avoid starvation or deadlock.

In CI, increasing parallelism **is not always faster**:

- CPU-bound tests contend for cores.
- I/O-heavy tests bottleneck on DB, disk, or network.
- More threads increase stack/memory footprint, scheduling overhead, and GC pressure.
- More concurrent Surefire forks multiply JVM heaps and classloaders.
- Setup/cleanup overhead can exceed actual test runtime.

**Measure first, tune second.** Start with a low parallelism level, measure total test duration, p95/variance, flakiness, CPU/RAM, and DB/mock service load; scale up only if the suite genuinely benefits.

## 6. Complete Java 17 / JUnit Jupiter sample project

This practice project uses **JDK 17+, a Maven 3.x compatible with the pinned plugin versions**, and JUnit Jupiter `5.10.2`. It includes three test groups:

1. **Independent** unit tests that can run concurrently.
2. Tests touching a **shared system property**, protected by `@ResourceLock`.
3. Tests creating **private files** via `@TempDir` rather than fixed names in a shared directory.

Project structure:

~~~text
parallel-unit-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/vn/example/parallel/Calculator.java
    └── test/
        ├── java/vn/example/parallel/CalculatorTest.java
        ├── java/vn/example/parallel/PropertyAlphaTest.java
        ├── java/vn/example/parallel/PropertyBetaTest.java
        ├── java/vn/example/parallel/IsolatedFileTest.java
        └── resources/junit-platform.properties
~~~

### 6.1. pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>parallel-unit-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
                <configuration>
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**POM explanation:**

- JUnit Jupiter uses `test` scope; application code does not depend on the test library.
- Compiler Plugin compiles sources targeting Java 17.
- Surefire `3.2.5` runs JUnit Jupiter via the matching JUnit Platform provider.
- **`forkCount=1`** creates one forked JVM for the module's tests in standard setups, allowing JUnit Jupiter tests in that fork to coordinate via `@ResourceLock`.
- **`reuseForks=true`** lets Surefire reuse that JVM across test classes, reducing startup overhead while allowing static fields/system properties to persist across classes.
- **`failIfNoTests=true`** causes CI to fail if naming or filter configs leave zero tests executed.
- The POM does not use Surefire `<parallel>methods</parallel>`: JUnit Jupiter concurrency is enabled in the **JUnit configuration file** below rather than via a Surefire parameter meant for other providers.

These plugin/JUnit versions are **fixed illustrative versions**, not claims of the latest releases. Real projects should select versions compatible with their Maven/JDK setup and verified in CI.

### 6.2. src/test/resources/junit-platform.properties

~~~properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=2
~~~

These settings take effect only when Surefire/JUnit Jupiter finds this file on the **test runtime classpath**. Maven copies `src/test/resources` into `target/test-classes` by default unless the build alters resources/`testResources`.

Desired parallelism is set to 2 so the exercise stays easy to observe without spawning excessive threads. **Actual thread counts may vary across engines, pools, CI, and test blocking**, so never assert specific thread names/IDs or fixed execution times.

### 6.3. src/main/java/vn/example/parallel/Calculator.java

~~~java
package vn.example.parallel;

public final class Calculator {
    private Calculator() {
    }

    public static int sum(int a, int b) {
        return a + b;
    }

    public static int product(int a, int b) {
        return a * b;
    }

    public static void main(String[] args) {
        System.out.println("Parallel unit demo: " + sum(2, 3));
    }
}
~~~

The class holds no mutable shared state. Pure functions depending solely on parameters without writing global variables are ideal candidates for parallel testing.

### 6.4. src/test/java/vn/example/parallel/CalculatorTest.java

~~~java
package vn.example.parallel;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.parallel.ExecutionMode.CONCURRENT;

@Execution(CONCURRENT)
class CalculatorTest {
    @Test
    void addsNumbers() {
        assertEquals(5, Calculator.sum(2, 3));
    }

    @Test
    void multipliesNumbers() {
        assertEquals(12, Calculator.product(3, 4));
    }

    @Test
    void handlesNegativeNumbers() {
        assertEquals(-2, Calculator.sum(-5, 3));
    }
}
~~~

These tests have no ordering dependencies, write no shared files, and use no mutable static state. JUnit can dispatch them onto different worker threads when parallel execution is enabled.

**Do not add checks like `assertNotEquals(Thread.currentThread(), ...)` or minimum-duration assertions** to "prove" concurrency: scheduling is controlled by the engine, OS, and CI, and a single run never guarantees overlap or thread identity.

### 6.5. src/test/java/vn/example/parallel/PropertyAlphaTest.java

~~~java
package vn.example.parallel;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;
import org.junit.jupiter.api.parallel.Resources;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.parallel.ExecutionMode.CONCURRENT;

@Execution(CONCURRENT)
@ResourceLock(value = Resources.SYSTEM_PROPERTIES,
              mode = ResourceAccessMode.READ_WRITE)
class PropertyAlphaTest {
    @Test
    void usesAlphaMode() {
        String key = "demo.parallel.mode";
        String before = System.getProperty(key);

        try {
            System.setProperty(key, "alpha");
            assertEquals("alpha", System.getProperty(key));
        } finally {
            if (before == null) {
                System.clearProperty(key);
            } else {
                System.setProperty(key, before);
            }
        }
    }
}
~~~

**System properties are a JVM-wide shared resource.** With `@ResourceLock(Resources.SYSTEM_PROPERTIES, READ_WRITE)`, Jupiter prevents another test holding a conflicting lock on the same resource from interleaving inside the protected region. `try/finally` restores the prior value even if an assertion fails.

**Locking without cleanup is not enough:** leftover state from an earlier test makes later tests order-dependent. **Cleanup without locking is not enough either:** two tests can overwrite the property concurrently before either restores it.

### 6.6. src/test/java/vn/example/parallel/PropertyBetaTest.java

~~~java
package vn.example.parallel;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;
import org.junit.jupiter.api.parallel.Resources;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.parallel.ExecutionMode.CONCURRENT;

@Execution(CONCURRENT)
@ResourceLock(value = Resources.SYSTEM_PROPERTIES,
              mode = ResourceAccessMode.READ_WRITE)
class PropertyBetaTest {
    @Test
    void usesBetaMode() {
        String key = "demo.parallel.mode";
        String before = System.getProperty(key);

        try {
            System.setProperty(key, "beta");
            assertEquals("beta", System.getProperty(key));
        } finally {
            if (before == null) {
                System.clearProperty(key);
            } else {
                System.setProperty(key, before);
            }
        }
    }
}
~~~

Both classes share the **same resource key** and `READ_WRITE` mode, so JUnit Jupiter can still run other independent tests concurrently while preventing these two tests from accessing system properties in conflict within the same JUnit execution engine.

**Limitation:** if another test mutates `System.setProperty` **without declaring the matching lock**, JUnit cannot detect or prevent the race. `@ResourceLock` is a **cooperative, declarative mechanism**; every test touching the resource must follow the convention. It also **does not lock system properties in other JVMs/processes**.

### 6.7. src/test/java/vn/example/parallel/IsolatedFileTest.java

~~~java
package vn.example.parallel;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;

class IsolatedFileTest {
    @Test
    void firstFileIsPrivate(@TempDir Path tempDir) throws IOException {
        Path output = tempDir.resolve("result.txt");
        Files.writeString(output, "alpha", StandardCharsets.UTF_8);
        assertEquals("alpha",
                Files.readString(output, StandardCharsets.UTF_8));
    }

    @Test
    void secondFileIsPrivate(@TempDir Path tempDir) throws IOException {
        Path output = tempDir.resolve("result.txt");
        Files.writeString(output, "beta", StandardCharsets.UTF_8);
        assertEquals("beta",
                Files.readString(output, StandardCharsets.UTF_8));
    }
}
~~~

Both tests use the filename **`result.txt`**, yet each `@TempDir` injected by JUnit into a test method points to a **private temporary directory scoped to that annotation**, so actual paths never collide. JUnit manages lifecycle and cleanup of the temp directory per its configuration.

**Note:** if you replace `@TempDir` with a static path like `Path.of("target/result.txt")`, the two tests can overwrite each other when run concurrently. When tests write to an external directory shared across modules or CI jobs, use unique namespaces per test/module/process rather than relying on an in-JVM lock alone.

## 7. Running the example and reading results properly

From the project directory:

~~~bash
mvn --version
mvn -B -ntp clean verify
java -cp target/classes vn.example.parallel.Calculator
~~~

When Maven, JDK, and dependencies are ready, Surefire executes the tests and writes reports into `target/surefire-reports`. Specifically in the example project:

- `CalculatorTest`: **3** test methods.
- `PropertyAlphaTest`: **1** test method.
- `PropertyBetaTest`: **1** test method.
- `IsolatedFileTest`: **2** test methods.

Total: **7 test methods**, assuming no extra filters/profiles or edits to the sample code. The test framework may reorder and run them concurrently across runs. **Do not expect a fixed console display order.**

**Exact stdout of the final `java` command alone:**

~~~text
Parallel unit demo: 5
~~~

`mvn verify` **does not run `Calculator.main`**; that line only prints when you invoke the Java launcher directly. The example class resides in `target/classes`; main code uses no third-party libraries, so JUnit is not needed on the classpath to run it.

### Checking Surefire reports

~~~bash
ls target/surefire-reports
~~~

On Windows PowerShell:

~~~powershell
Get-ChildItem target\surefire-reports
~~~

Look for files named like `TEST-vn.example.parallel.CalculatorTest.xml` and the other classes. Reports verify test counts, errors, skips, and actual durations; **do not infer whether tests ran in parallel solely from total duration of a single run**.

To verify `junit-platform.properties` was copied:

~~~bash
ls target/test-classes/junit-platform.properties
~~~

PowerShell:

~~~powershell
Get-Item target\test-classes\junit-platform.properties
~~~

If missing, check `src/test/resources`, effective POM, and `testResources` settings. After config changes, rebuild/retest in the proper environment.

## 8. Why is `@ResourceLock` better than relying on test order?

Suppose two tests modify a system property:

~~~text
Test Alpha: set mode = alpha --> assert alpha --> restore
Test Beta : set mode = beta  --> assert beta  --> restore
~~~

Without protection:

~~~text
Thread A: set alpha
Thread B: set beta
Thread A: assert alpha        (actually sees beta -> fails)
Thread B: assert beta
~~~

This is an **illustrative possible interleaving**, not an ordering guaranteed on every run. Adding `Thread.sleep` to reproduce it may increase collision odds without fixing the root cause; **never use sleep for synchronization**.

With Jupiter `@ResourceLock` on the **same key**:

~~~text
Resource: SYSTEM_PROPERTIES
  |
  +-- Alpha acquires READ_WRITE lock, runs test, releases
  |
  +-- Beta acquires READ_WRITE lock, runs test, releases
~~~

The two tests never hold conflicting WRITE locks simultaneously inside the same execution engine. Independent tests like `CalculatorTest` can continue executing on other worker threads since they do not need that resource.

### READ and READ_WRITE

`@ResourceLock` supports two modes:

| Mode | Meaning | Can run concurrently with |
| --- | --- | --- |
| **`READ`** | Test only reads a stable shared resource. | Other tests using **`READ`** on the same key. |
| **`READ_WRITE`** | Test mutates the resource or requires exclusive access. | Neither `READ` nor `READ_WRITE` on the same key. |

Illustrative annotation snippet (**not a standalone class**):

~~~java
@ResourceLock(value = "shared-catalog",
              mode = ResourceAccessMode.READ)
~~~

Two tests reading an immutable snapshot can run concurrently. A test updating the catalog must use `READ_WRITE` on the **same key**. If the value changes outside JUnit (external service, separate process), an in-JUnit lock **does not guarantee** external stability.

### Locking at class level vs. method level

- **Class-level**: simple when every test in the class uses the same resource; may reduce parallelism more than necessary.
- **Method-level**: targets only the tests touching the resource, letting independent methods run concurrently.
- **`@Isolated`**: isolates an entire test class to run exclusively within the Jupiter execution engine; broad scope for tests touching too many global states to list as resource keys, though it **does not isolate across other JVMs, modules, or CI jobs** and reduces overall parallelism.

Lock based on **actual shared resources**, rather than applying locks indiscriminately to hide a flaky test and kill parallelism.

## 9. The most dangerous shared resources

| Resource | Why does it conflict? | Preferred handling |
| --- | --- | --- |
| **Static mutable fields/singletons** | Two tests update the same object, cache, or counter. | Instantiate per test; avoid global state; use thread-safe structures if truly needed. |
| **System properties** | JVM-wide state; mutations affect other tests. | `@ResourceLock(Resources.SYSTEM_PROPERTIES)` + `try/finally` restore; better yet, inject config per instance. |
| **Default Locale/TimeZone** | Changing defaults alters formatting/date logic for other tests. | Pass `Locale`/`ZoneId` explicitly; if global change is unavoidable, lock and restore. |
| **`System.out`/`System.err`** | Concurrent tests capture/swap streams or interleave output. | Avoid asserting stdout concurrently; use thread-safe loggers/test harnesses or lock. |
| **Shared directories/files** | Overwrites, deletions, reading half-written files. | Private `@TempDir`, unique namespaces; OS/inter-process locks if sharing a file is unavoidable. |
| **Fixed TCP ports** | Only one server can bind a port per network namespace. | Use OS-assigned ephemeral ports (`port=0`), proper allocation and cleanup; avoid check-then-bind races. |
| **Database/schema/tables** | Tests mutate the same rows or truncate tables. | Transaction rollback where applicable, unique schemas/tables/tenants/IDs, dedicated DB/containers, or controlled scheduling. |
| **Mock servers/HTTP endpoints** | Shared stub responses/scenarios interfere across tests. | Dedicated instance/namespace per test, teardown, dynamic ports. |
| **Queues/topics/buckets** | Messages from one test leak into another. | Dedicated namespaces, correlation IDs, ownership-based cleanup, TTL. |
| **CPU/RAM/file handles** | Exhaustion causes timeouts, GC thrashing, OOM, connection exhaustion. | Cap concurrency/forks, classify tests, and measure resource usage. |

**Avoid test order dependencies** such as "test A creates data before test B deletes it." Proper unit tests set up and clean up their own data independently. If a business workflow genuinely requires sequential steps, consider **one scenario test** instead of implicitly coupled tests.

## 10. Improving test design before adding more threads

Ordered from easiest to maintain to more complex:

1. **Eliminate shared state**: give each test its own objects, data, and mocks. Best option.
2. **Use immutable data**: constants and immutable DTOs can be shared without update locks.
3. **Namespace resources per test**: `@TempDir`, unique DB schemas, random test identifiers, OS-assigned ports.
4. **Restore global state**: `try/finally`, `@AfterEach`, post-test cleanup — ensuring cleanup happens inside the lock if running in parallel.
5. **Use `@ResourceLock`** for global state that cannot be separated within the **same JUnit engine/JVM**.
6. **Use isolation/serial execution** only for tests that cannot be made concurrency-safe, rather than blocking all tests.
7. **Cap Surefire forks / Maven `-T` / CI matrix** for resources shared across JVMs/processes.
8. **Use distributed locks or a dedicated fixture service** only when cross-process/cross-machine coordination is unavoidable, with timeouts, ownership, and recovery.

### An anti-pattern example: static counter

Suppose multiple tests do:

~~~java
static int counter = 0;

// Inside several different tests:
counter++;
~~~

This is an **illustrative Java snippet, not a standalone runnable class**. `counter++` is not atomic; two threads can read the same value and overwrite each other's updates. Switching `int` to `volatile int` **does not make `++` atomic**.

If `counter` belongs to production code requiring thread safety, consider `AtomicInteger.incrementAndGet()` or proper synchronization, and write dedicated concurrency tests for the **production code**. If `counter` only tracks test invocations, **avoid shared counters** or rely on framework tools.

**Do not use `@ResourceLock` to paper over a real race condition in production code.** Locking in tests only reduces collisions between tests; it does not prove production code is safe under concurrent requests.

## 11. forkCount: how many JVMs does Surefire spawn?

In Surefire:

~~~xml
<configuration>
    <forkCount>2</forkCount>
    <reuseForks>true</reuseForks>
</configuration>
~~~

This XML lives **inside the `maven-surefire-plugin` plugin**, not as a standalone POM. `forkCount=2` permits Surefire to run **up to two concurrent forked JVMs** for that execution.

Options:

| Configuration | Primary behavior | Notes |
| --- | --- | --- |
| **`forkCount=1`, `reuseForks=true`** | One test JVM reused across multiple test classes in the module. | Saves startup time; static state can persist across classes. |
| **`forkCount=1`, `reuseForks=false`** | Fresh JVM per test class, executed sequentially in this setup. | Isolates static state across classes; high startup overhead. |
| **`forkCount=2`, `reuseForks=true`** | Up to two JVMs running classes, reused across classes. | `@ResourceLock` does not coordinate across two JVMs; isolate out-of-process resources. |
| **`forkCount=1C`** | Scales with CPU cores visible to Maven/Surefire. | On many-core CI nodes, may spawn too many JVMs; measure memory. |
| **`forkCount=0`** | No JVM forking; runs tests inside the Maven process. | Shares Maven's system properties/heap; higher risk with `-T` reactor builds. |

The `C` suffix multiplies CPU count (e.g., `1C` differs from fixed `1`). When container/host core counts differ from real quotas, overload can occur. Never enable it blindly on shared CI runners.

### reuseForks is not "reusing test instances"

`reuseForks=true` reuses the **JVM process** across test classes. It **does not mean** JUnit reuses the same test object instance for every test method.

JUnit Jupiter creates a new test instance per method (`PER_METHOD` lifecycle) by default unless `@TestInstance(PER_CLASS)` or another default is configured. Even so, **static state, system properties, and singletons remain alive inside the JVM** despite fresh test instances.

### When forkCount increases, does ResourceLock still protect?

Inside **one fork**, Jupiter knows all tests in its execution plan and coordinates resource keys. Two forks are **two separate JVMs**, each with an independent engine and lock table. If tests in two forks open `target/shared.tmp` or hit DB schema `test`, identical `@ResourceLock` annotations **do not enforce mutual exclusion across them**.

A better solution is giving **each fork its own resource namespace**, such as a directory or DB schema keyed by fork identifier, or keeping `forkCount` low for suites sharing external resources.

## 12. ${surefire.forkNumber}: distinguishing resources per fork

Surefire supports **`${surefire.forkNumber}`** in parameters such as system properties, `argLine`, and `workingDirectory`. Surefire substitutes it with the fork number in that execution context, accounting for Maven reactor parallelism where applicable.

Illustrative configuration **inside Surefire Plugin**:

~~~xml
<configuration>
    <forkCount>2</forkCount>
    <reuseForks>true</reuseForks>
    <systemPropertyVariables>
        <test.fork.id>${surefire.forkNumber}</test.fork.id>
    </systemPropertyVariables>
</configuration>
~~~

At test runtime, code can read:

~~~java
String forkId = System.getProperty("test.fork.id", "unknown");
~~~

This is an **illustrative Java line**, not a standalone class. Use `forkId` to build per-process namespaces, yet **never rely on `forkId` alone if multiple CI jobs or hosts share one database or file share** — both will use `1`.

A well-isolated resource name usually combines **build/job identifier, module identifier, fork identifier, and test identifier** from controlled CI metadata. Never embed credentials into logged names or URLs.

**Caution** when running multiple threads inside **one fork**: every test in that fork sees the **same fork number**. To isolate resources per test, use a unique test ID or `@TempDir` instead of `forkId` alone.

## 13. Maven -T: concurrency across modules

Maven Reactor supports building multiple modules per the dependency graph:

~~~bash
mvn -T 2 -B -ntp clean verify
~~~

This can raise throughput when modules are independent, though **it does not mean any two modules always run simultaneously**; dependencies and lifecycles determine eligibility.

With `-T 2` and `forkCount=2` per module, several test JVM processes can run concurrently, each hosting JUnit Jupiter worker threads. **Do not assume resource cost equals a single fork or thread pool.**

Reactor-specific risks:

- Two modules may share the **same database schema**, external directory, or TCP port.
- Non-thread-safe plugin goals can misbehave or trigger Maven warnings in parallel builds.
- With `forkCount=0`, tests share Maven's process and system properties across build threads.
- Modules with different packaging/plugins may activate different test profiles; inspect each module's effective POM.
- Integration tests depending on another module's artifact must respect reactor/build-graph order rather than skipping dependencies via scripts.

**Do not try to fix cross-module races with JUnit `@ResourceLock`.** It is not a Maven reactor lock. Assign separate DB/port/file namespaces per module or serialize conflicting workflows cleanly.

### Increasing parallelism step by step

Start with a single module in one JVM:

~~~bash
mvn -B -ntp clean test
~~~

After verifying stability, try the reactor:

~~~bash
mvn -T 2 -B -ntp clean test
~~~

If a flaky test appears, re-run repeatedly and inspect the failing module, shared resources, and CPU/RAM/DB quotas; **do not conclude "`-T` caused a bug" while ignoring a pre-existing race**.

## 14. How do `@Isolated`, SAME_THREAD, and SERIAL differ?

**`@Execution(SAME_THREAD)`** requests that the test node execute on its parent's thread per Jupiter semantics. It prevents a test method from running concurrently with siblings in the same execution scope, yet **does not force every other test in the engine to wait**.

**`@ResourceLock("resource-name")`** tells JUnit **which specific resource** needs synchronization. Tests without conflicting keys continue running in parallel.

**`@Isolated`** isolates a class requiring **exclusive access within the Jupiter execution engine**, running it sequentially without other Jupiter tests executing at the same time in that engine. Use it when tests mutate widespread global state impractical to enumerate via resource keys, noting it reduces concurrency.

Illustrative annotation snippet:

~~~java
import org.junit.jupiter.api.parallel.Isolated;

@Isolated
class LegacyGlobalFixtureTest {
    // Tests here must not overlap with global state
    // of other tests inside the same Jupiter engine.
}
~~~

Without test bodies, this snippet **is not a complete runnable unit test**. Neither `@Isolated` nor `@ResourceLock` **locks other JVMs**; if a database is shared with another CI job, isolate it at the infrastructure or resource level.

Once tests are independent, **do not mark everything `@Isolated`**. That makes the suite nearly sequential without fixing the underlying shared-state design.

## 15. Race conditions in setup and teardown

A test class may use:

- `@BeforeEach`: prepares state before each method.
- `@AfterEach`: cleans up state after each method.
- `@BeforeAll`: prepares shared state before the class.
- `@AfterAll`: releases shared state after the class.

If setup/teardown touches a **shared resource**, it can race with other tests too. JUnit Jupiter `@ResourceLock` applies synchronization across the lifecycle scope of the annotated test/class, covering relevant lifecycle methods in the execution plan.

Example of two tests swapping the default `TimeZone` and restoring it:

~~~text
BeforeEach: set default TimeZone
Test: assert format
AfterEach: restore TimeZone
~~~

Without proper locking, two tests can interleave between each other's setup and teardown. **A `synchronized` block wrapping only the assertion without setup/teardown may not suffice.**

In the system-property example in Section 6, `try/finally` sits inside a test method whose class holds the lock, so both mutation and restoration happen inside the protected region.

### With PER_CLASS test instances

`@TestInstance(PER_CLASS)` lets multiple test methods in a class share the **same test object**. With `@Execution(CONCURRENT)`, mutable instance fields can be mutated concurrently by multiple methods. JUnit applies default safeguards against certain hazardous combinations, yet when overriding concurrency you **must guarantee thread safety yourself**.

A cleaner pattern is **`PER_METHOD` instances + isolated per-test data**; if `PER_CLASS` is required, keep setup data immutable, avoid shared mutable scratch fields, or keep the class in `SAME_THREAD` mode.

## 16. Timeouts, reruns, and flaky tests

A **flaky test** yields inconsistent results across runs without code changes. Not all flakiness comes from concurrency: networking, wall-clock time, random seeds, resource leaks, timezones, and test ordering are frequent culprits too.

Surefire offers parameters such as `rerunFailingTestsCount` to **retry failed tests** and record flakiness. That is a **diagnostic/noise-mitigation tool**, not a fix for race conditions. Whenever a test fails and then passes on rerun, investigate the root cause.

Do not "fix" flaky tests by:

- Increasing `Thread.sleep(...)` arbitrarily.
- Retrying failing tests until they pass and ignoring the initial failure.
- Permanently disabling all parallel tests without documenting the root cause and risk.
- Reordering tests to temporarily dodge shared-state collisions.
- Setting huge timeouts that stall CI while resource leaks persist.

Instead, use explicit conditional assertions, deadline-bounded polling for async work, private resources, reliable cleanup, and properly scoped locks. Pure synchronous unit tests like the `Calculator` example **need neither sleep nor polling**.

### Repeating checks in CI

For suites suspected of races, running repeatedly in a test environment helps expose failures:

~~~bash
mvn -B -ntp clean test
mvn -B -ntp test
mvn -B -ntp test
~~~

Three runs are only an example and **never prove absolute correctness** even if all pass. A race may be rare or surface only under heavy CPU/DB load. Controlled randomized ordering and stress tests help, provided CI remains reproducible.

## 17. How to diagnose intermittent failures when Surefire runs tests

Proceed from narrowest to widest scope:

1. **Confirm versions**: `mvn --version`, the JDK running Maven, and Surefire/JUnit versions from effective POM/logs.
2. **Locate the actual failing test**: inspect `target/surefire-reports` rather than just the final `BUILD FAILURE` line.
3. **Run the test/class standalone**: use `-Dtest=CalculatorTest` or the fully qualified name to isolate environment effects.
4. **Disable Jupiter parallel for comparison**: toggle `junit.jupiter.execution.parallel.enabled=false` in test config on an experimental branch and re-run.
5. **Keep `forkCount=1`** to reduce variables; check whether failures occur in a single JVM or only with multiple forks.
6. **Reset Maven `-T` to default**: if failures appear only when modules run concurrently, look for cross-module shared resources.
7. **Audit shared mutable state**: static fields, caches, system properties, default `Locale`/`TimeZone`, file paths, DB rows, ports.
8. **Inspect setup/teardown design**: one test might delete fixtures another test actively uses.
9. **Classify locks**: can the resource be privatized? If not, is `@ResourceLock` scoped broadly enough, or is an inter-process lock required?
10. **Check host resources**: memory, CPU, open files, DB connection pools, ephemeral ports, container limits.
11. **Re-run with the same seed/config** if the framework supports randomized ordering or custom seeds, saving sufficient diagnostic logs.
12. **After fixing**: verify tests pass repeatedly under the exact parallel/fork/reactor/CI settings intended for production, and close the issue with the root cause documented.

A temporary way to revert the suite to sequential execution at the Jupiter layer is:

~~~properties
junit.jupiter.execution.parallel.enabled=false
~~~

Note that **disabling Jupiter parallelism does not disable** multiple Surefire JVM forks, Maven `-T`, or concurrent CI jobs. Control all layers to isolate root causes.

## 18. Controlling memory and CPU resources in CI

### JVM heap

When Surefire forks multiple JVMs, each fork gets its **own heap, metaspace, threads, and classloader**. Total memory consists of heap plus off-heap overhead. Running many forks simultaneously can spike RAM usage dramatically.

Surefire's `argLine` can supply JVM options:

~~~xml
<configuration>
    <forkCount>1</forkCount>
    <reuseForks>true</reuseForks>
    <argLine>-Xmx512m</argLine>
</configuration>
~~~

This is an **illustrative configuration snippet**, not a universal heap recommendation. `512m` only fits workloads measured to fit that budget; large applications, in-memory DBs, or heavy frameworks may need more.

Setting `-Xmx` too high per fork pushes total RAM past container limits. Setting it too low triggers OOMs or excessive GC. **Choose values from metrics**, not core counts.

### Estimating concurrent load

Use this mental model:

~~~text
Concurrent CI jobs
  x concurrent modules built
  x Surefire forked JVMs per module
  x JUnit Jupiter parallelism per fork
~~~

This is a **conceptual amplification formula**, not an exact prediction of active tests or OS threads. Reactor dependency graphs, JVM pools, blocking, CI policies, and test scheduling all affect actual concurrency.

If every test opens a DB connection, raising parallelism can exhaust the pool. If tests start containers concurrently, disk and the Docker daemon can become bottlenecks. Enforce **separate quotas for out-of-JVM resources** rather than scaling concurrency solely because CPU has headroom.

### Signs you need to reduce concurrency

- `OutOfMemoryError`, OS process kills, or container exit code 137.
- Connection pool timeouts, DB `too many connections`.
- `BindException: Address already in use`.
- File lock conflicts or tests reading another test's output.
- Average test duration rising as forks increase.
- CPU oversubscription: high load without higher throughput.

Several items above are genuine resource contention, not test assertion bugs. Fixing them requires tuning both **executor configuration** and **resource design**.

## 19. DB, filesystem, network: in-JVM locks are not enough

### Database

If two tests share the `test` schema and both run `DELETE FROM users`, they can destroy each other's data. `@ResourceLock("db-test")` only works if every test accessing that schema runs inside the **same Jupiter engine** and declares the **exact same key**. Another fork or another CI job can still write concurrently.

Better options:

- Give each test/worker its **own schema or database**.
- Create rows with **unique IDs** and clean up by ownership instead of truncating whole tables.
- Use transaction rollback when operations execute inside a single managed transaction suitable for the environment.
- Spin up isolated **test containers/DB instances** where budget allows.
- Schedule tests needing a shared DB under controlled serialization if isolation is not yet feasible.

### Files

**Never** share a path like `target/result.json` across multiple tests and modules. Use `@TempDir`, unique per-test prefixes, and cleanup inside directories owned by the test. If sharing a file across JVMs is unavoidable, use OS-level file locking and verify cross-process semantics; Java `synchronized` does not lock other processes.

### Ports

Hardcoding port `8080` across tests routinely fails when multiple test servers run concurrently. Let the OS assign an ephemeral port when supported, then read the **actual bound port**. "Probe a socket to see if a port is free, close it, then start the server on that port" has a race condition because another process can claim the port in between.

### System.out and logging

If tests intercept/capture `System.out` by replacing the global stream, lock **`Resources.SYSTEM_OUT`** within the same Jupiter engine. Output across separate processes must still be separated by job/module to read logs cleanly. Proper loggers and test harnesses are usually safer than capturing global stdout.

## 20. Why doesn't `@Execution(SAME_THREAD)` replace a shared lock?

Suppose test class X has a test mutating a system property, and test class Y also has a test mutating that property. Putting `@Execution(SAME_THREAD)` on both methods **does not force X and Y onto the same thread or prevent both classes from running concurrently**, because the two methods have different parent nodes.

To coordinate **a shared resource** across two classes, use the same resource key:

~~~java
@ResourceLock(value = Resources.SYSTEM_PROPERTIES,
              mode = ResourceAccessMode.READ_WRITE)
~~~

Using JUnit's built-in constants like `Resources.SYSTEM_PROPERTIES` ensures other tests use the exact same resource name. Using `"system-property"` in one class and `"sysprops"` in another **will not coordinate**, because the lock keys differ despite touching the same underlying system properties.

To protect **only one specific property** without blocking tests using unrelated properties, use a dedicated key like `"demo.parallel.mode"`, **provided every relevant test honors that same key**. Using the built-in system-wide key is simpler though slightly less concurrent. Choose based on resource scope and suite control.

## 21. Test scheduling, deterministic testing, and reproducibility

Never let a test's outcome rely on assumptions like:

- "Test A always runs before Test B."
- "Test C always runs on the main thread."
- "CI machines always have four cores."
- "Nobody else uses port 8080."
- "Directory `/tmp/demo` is always empty."
- "A particular fork process always receives a particular test class."
- "`Thread.sleep(200)` always waits long enough for the async event."
- "The test always passes if the network replies within 100 ms."

Correctness must rely on **test contracts and input data**, not scheduler coincidences. `@Order` can serve intentional scenario workflows with an appropriate lifecycle, yet **never use ordering to hide bad coupling between independent unit tests**.

A sound test pattern follows **Arrange → Act → Assert**, with local resources, reliable teardown, and scoped locking if global state is unavoidable. When parallelism speeds up builds, flaky test counts must not rise.

## 22. Practical checklist when enabling parallel execution

1. **Measure a sequential baseline**: record duration and failure rate before raising concurrency.
2. **Pin Maven Compiler/Surefire/JUnit versions** capable of supporting the needed features.
3. **Enable JUnit Jupiter parallelism** in `src/test/resources/junit-platform.properties` or one clear config source.
4. **Pick execution modes** wisely; keeping `SAME_THREAD` default and opting in safe classes is a prudent rollout path.
5. **Start with a low desired parallelism**, without treating it as a hard upper thread limit.
6. **Refactor tests to be independent**: eliminate mutable static state, global properties, and fixed filenames.
7. **Use private `@TempDir`** for test files; namespace schemas, ports, and queues for out-of-JVM resources.
8. **Use `@ResourceLock` `READ`/`READ_WRITE`** for unavoidable shared state inside the same Jupiter engine.
9. **Align `@BeforeEach`/`@AfterEach` with lock scopes** and always restore global state.
10. **Start with Surefire `forkCount=1`**, scaling forks only once external resources are isolated.
11. **Control Maven `-T` separately**; do not stack concurrency layers blindly past memory/DB budgets.
12. **Run `mvn clean verify` and inspect `surefire-reports`**; never assume execution order.
13. **Repeat runs / test across CI matrix** to surface flakiness, without treating repeated passes as absolute proof.
14. **Monitor CPU, RAM, ports, DB connections, and file handles** as tests scale.
15. **Document why serial/isolated tests are marked so**, instead of disabling suite-wide concurrency needlessly.
16. **When flakes appear**, classify shared-state races, environment, timeouts, versions, and resource contention; fix the root cause.
17. **Assign dedicated external resources per CI job** when using shared services or file shares.
18. **Re-verify after upgrading Surefire/JUnit versions**, as default/provider/configuration behavior can change.

## 23. Consolidation exercises

**Exercise 1 — assemble a runnable project.** Create the POM, `Calculator.java`, the four test classes, and `junit-platform.properties` from Section 6. Run `mvn -B -ntp clean verify`; explain why there are **7 test methods** in total and why no fixed run order is required.

**Exercise 2 — stdout.** After building, run `java -cp target/classes vn.example.parallel.Calculator`; verify exact output **Parallel unit demo: 5**. Distinguish main stdout from Maven logs and Surefire reports.

**Exercise 3 — controlled concurrency.** Switch `parallelism` between 1 and 2 in a test environment and observe duration/threads as needed. Never write assertions depending on execution order or thread names.

**Exercise 4 — resource locking.** Explain why `PropertyAlphaTest` and `PropertyBetaTest` both need `Resources.SYSTEM_PROPERTIES` `READ_WRITE`, while `CalculatorTest` needs no lock.

**Exercise 5 — private files.** Remove `@TempDir` in an experimental copy and make both tests write to the same path under `target/`. Predict and identify the race risk; fix it with distinct paths rather than adding `Thread.sleep`.

**Exercise 6 — multiple JVMs.** Change `forkCount` from 1 to 2 once resources are isolated, and analyze why `@ResourceLock` does not protect a shared file across JVMs. Never use an in-JVM lock to protect a real database shared with other CI jobs.

**Exercise 7 — reactor.** In a multi-module project, test `mvn -T 2 clean test` after confirming module independence. Sketch the concurrency layers and list resources that could collide across modules.

**Exercise 8 — fixing flakiness.** Given one test changing `TimeZone.setDefault` and another formatting dates, analyze three options: passing `ZoneId` explicitly, locking `Resources.TIME_ZONE` and restoring, or running global-state tests in an isolated group. Prefer eliminating global state if code permits.

### Summary

**Parallel execution is more than flipping one flag.** With Maven and JUnit Jupiter, distinguish **JUnit thread-level parallelism**, **Surefire JVM forks**, **Maven `-T` module concurrency**, and **CI jobs**. Faster execution is valuable only when test results remain accurate and reproducible.

Prioritize **independent tests, immutable data, and private resources**; when shared state inside one JUnit engine is unavoidable, declare `@ResourceLock` with matching keys and `READ`/`READ_WRITE` access covering setup and cleanup. For files, use `@TempDir`; for DBs, ports, and external services, isolate by process, module, and job. Tune concurrency from measurements and verify **`target/surefire-reports`**, rather than trusting how fast a single build felt.

### Official documentation

- [JUnit 5.10.2 — User Guide, Parallel Execution](https://docs.junit.org/5.10.2/user-guide/index.html#writing-tests-parallel-execution)
- [JUnit 5.10.2 — ResourceLock API](https://docs.junit.org/5.10.2/api/org.junit.jupiter.api/org/junit/jupiter/api/parallel/ResourceLock.html)
- [JUnit 5 — Jupiter @TempDir](https://docs.junit.org/5.10.2/user-guide/index.html#writing-tests-built-in-extensions-TempDirectory)
- [Apache Maven Surefire Plugin — Fork Options and Parallel Test Execution](https://maven.apache.org/surefire/maven-surefire-plugin/examples/fork-options-and-parallel-execution.html)
- [Apache Maven Surefire Plugin — Using JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Apache Maven Surefire Plugin — surefire:test parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
