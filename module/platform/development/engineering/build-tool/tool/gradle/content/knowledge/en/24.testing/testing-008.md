# Process Forking, `maxParallelForks`, and Shared Resources When Running Tests in Gradle

When a Java project grows from dozens to thousands of tests, test execution time often dominates `./gradlew build`. Gradle can speed this up by distributing **test classes** across multiple **JVM test worker processes** running concurrently. However, running faster is only worthwhile when tests **do not step on each other's resources**: the same TCP port, the same file, the same database, the same test account, or the same external object.

This lesson belongs to the **Testing** section of *Gradle Build Tool*, focusing on three frequently confused parameters and behaviors:

- **Fork**: Gradle executes tests in a child JVM, separate from the Gradle Daemon's JVM.
- **`maxParallelForks`**: limits how many JVM test workers can run **concurrently for a single `Test` task**.
- **`forkEvery`**: limits how many test classes run in **one JVM worker before replacing it with a fresh JVM**.

The content covers the process model, Gradle Kotlin DSL configuration, a runnable **Java 17 + JUnit Jupiter 5** example, CPU/RAM management, `org.gradle.test.worker`, preventing port/file/DB collisions, distinguishing Gradle parallelism from JUnit parallelism, splitting unit and integration tests, and debugging flaky CI.

## 1. What Is Forking in Gradle Test?

With the Java plugin, Gradle registers a task of type `org.gradle.api.tasks.testing.Test` named `test` by default. This task coordinates discovering, scheduling, and collecting test results from a JVM different from the one running Gradle.

```text
Gradle Daemon (process configuring and orchestrating the build)
    |
    +-- :compileJava
    +-- :compileTestJava
    |
    +-- :test  (a task of type Test)
            |
            +-- Gradle Test Executor / worker JVM #1
            |       +-- ClassATest
            |       +-- ClassBTest
            |
            +-- Gradle Test Executor / worker JVM #2
                    +-- ClassCTest
                    +-- ClassDTest
```

This is an **example diagram** when `maxParallelForks=2`; Gradle does not guarantee Class A/B always land in worker #1 or Class C/D in worker #2. The actual number of JVMs also depends on class count, scheduling, and build resources.

Benefits of isolating from the Gradle Daemon:

1. Test code does not directly pollute the Gradle Daemon's classpath or Java application state.
2. You can separately configure **JVM heap, system properties, environment variables, JVM arguments, and Java launcher** for tests.
3. If a test corrupts static state or consumes heavy memory, the blast radius is isolated from the Gradle Daemon.
4. Gradle can spawn **multiple workers** to distribute test classes and shorten total runtime when the workload permits.

However, **forking is not a security sandbox**. The test JVM normally runs with the privileges of the user running Gradle: it can read/write the filesystem, access the network, DBs, and cloud sandboxes with available credentials. Process separation also **does not automatically isolate** TCP ports, files on disk, or external servers.

## 2. Distinguishing Processes, Threads, Test Classes, and Test Methods

| Level | Example | How Controlled | Shared State / Resources |
| --- | --- | --- | --- |
| **Gradle build process** | Gradle Daemon | Gradle runtime, `org.gradle.jvmargs` | Build configuration, caches, task scheduling |
| **Gradle Test task** | `:app:test`, `:app:integrationTest` | `tasks.test { ... }` or `tasks.withType<Test>()` | A set of test classes, reports, and execution settings |
| **Forked test JVM** | Gradle Test Executor 1/2 | `maxParallelForks`, `forkEvery` | Static fields, system properties, JVM heap inside the fork |
| **JUnit test thread** | Thread running a test method | JUnit Jupiter parallel configuration | Threads inside the **same test JVM** share static state |
| **Test class** | `FileATest` | Gradle/JUnit test discovery | Multiple methods and lifecycle within a class |
| **Test method** | `@Test void saves()` | JUnit engine execution mode | Can run sequentially or concurrently per JUnit settings |

**`maxParallelForks=4` does not mean one `@Test` method spawns four threads.** It only lets Gradle use up to four **JVM worker processes** for one `Test` task. Running multiple methods concurrently inside the **same worker** is a separate decision of JUnit Jupiter; JUnit 5 runs sequentially by default unless parallel execution is opted into.

Conversely, **`forkEvery=1` does not mean higher parallelism**: it primarily replaces the JVM after each test class, incurring significant startup overhead.

## 3. `maxParallelForks`: Number of Concurrent Test JVMs

In Kotlin DSL:

```kotlin
tasks.test {
    useJUnitPlatform()
    maxParallelForks = 2
}
```

Meaning:

- Default: **`maxParallelForks = 1`**.
- Value `2`: Gradle may maintain **up to two JVM workers for the same `test` task** at a time.
- Value `4`: up to four JVM workers, provided enough test classes and worker capacity exist.
- Value must be a positive integer; `0` is **not how to disable parallelism**. To use one worker, set `1`.
- This is an **upper bound**, not a guarantee that exact worker count is always created.

### Relationship with `--max-workers`

Gradle also enforces a **global worker capacity** across the entire build. Example:

```bash
./gradlew test --max-workers=2
```

This cap constrains concurrent tasks and worker operations, including test worker JVMs. Per Gradle documentation, `maxParallelForks` **must not exceed** the build's `max-workers`, and Gradle also bounds total test processes across `Test` tasks.

Therefore, to demonstrate `maxParallelForks=2` clearly, run:

```bash
./gradlew test --max-workers=2
```

When CI runs in a container with only 1 CPU or small worker limits, reduce the fork setting to `1` instead of forcing a high fork count.

### Is `--parallel` the Same as `maxParallelForks`?

**No.**

- `--parallel`: allows Gradle to schedule independent **project tasks** concurrently when the dependency graph permits, primarily relevant in multi-project builds.
- `--max-workers=N`: limits worker capacity **across the entire build**.
- `maxParallelForks=N`: limits forked JVMs **for a single `Test`-type task**.

You can enable `maxParallelForks=2` **without** `--parallel`: a single `:app:test` task is still allowed to distribute test classes across up to two JVMs. Conversely, enabling `--parallel` while leaving `maxParallelForks=1` only lets Gradle run **different `Test` tasks** concurrently if workers allow, without splitting one test task into multiple forks.

## 4. `forkEvery`: Number of Test Classes per JVM Before Restart

In `build.gradle.kts`:

```kotlin
tasks.test {
    forkEvery = 50L
}
```

Meaning:

- Default: **`forkEvery = 0`**, meaning no limit on test classes per worker JVM; the process can be reused.
- `forkEvery = 1`: each test JVM process executes at most **one test class** and is then replaced by a fresh JVM.
- `forkEvery = 50`: a worker is replaced after running roughly **50 test classes**.
- Counted by **test class**, not per `@Test` method. For non-class-based frameworks, Gradle applies equivalent rules to test definitions.

### Why Would You Want to Restart the JVM?

Some tests or frameworks leave behind **static caches, classloaders, global registries, or thread-local state** that are difficult to reset or leak memory across many classes. Recycling the JVM can sometimes keep a suite more stable.

Be cautious, however: **restarting a JVM is expensive**. With 1,000 classes and `forkEvery=1`, Gradle may spin up a huge number of JVMs over the task's lifetime, paying JVM startup time, JIT warm-up, framework initialization, and CPU spikes.

| Configuration | Max concurrent JVMs for one task | Is the JVM reused across classes? |
| --- | --- | --- |
| `maxParallelForks=1, forkEvery=0` | 1 | Yes; no class limit |
| `maxParallelForks=2, forkEvery=0` | 2 | Yes; each worker receives multiple classes per scheduler |
| `maxParallelForks=2, forkEvery=1` | 2 | No; each JVM runs at most one class |
| `maxParallelForks=4, forkEvery=100` | 4 | Yes, though each worker is replaced after at most 100 classes |

**`forkEvery` does not solve every shared resource problem**. If Class A writes to a shared database, Class B's JVM will still see that data after A finishes, whether A and B run in the same JVM or two different JVMs. Out-of-process resources do not reset automatically when a fork exits.

## 5. A Practical Configuration for Java 17 and JUnit 5

In a Java project:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()

    maxParallelForks = 2
    forkEvery = 0L

    maxHeapSize = "256m"

    testLogging {
        events("passed", "skipped", "failed")
        showStandardStreams = true
    }
}
```

This is a **Gradle Kotlin DSL** configuration; the project needs `settings.gradle.kts`, Java test sources, and a compatible Gradle Wrapper/JDK to run. `platform("org.junit:junit-bom:5.11.4")` aligns JUnit versions; `junit-jupiter` provides the API/engine, and `junit-platform-launcher` serves the Gradle test launcher.

**Memory cost:** `maxHeapSize="256m"` is the **heap ceiling per test JVM**, not total RAM for the entire build. Two test processes can consume **2 × 256 MiB of heap** simultaneously, plus metaspace, code cache, thread stacks, native memory, the Gradle Daemon, and compiler/other processes. Treat it as a heap ceiling estimate, not guaranteed total RAM usage.

**First optimization recommendation:** start at `maxParallelForks=1`, measure the baseline, increase to 2, compare test duration, CPU, RAM, and flake rate before considering 4 or higher. Never copy fork counts from a 32-core developer workstation into a 2-core CI container without measuring.

## 6. Complete Example: Four Test Classes Without File or Port Collisions

The project below **runs on Java 17, JUnit 5, and Gradle Kotlin DSL**, downloading only JUnit from Maven Central. It demonstrates:

- Gradle can distribute **multiple test classes** across worker JVMs when `maxParallelForks=2`.
- `@TempDir` provides an isolated temporary directory per test, preventing two classes from writing to the same hardcoded filename.
- `new ServerSocket(0)` lets the operating system pick a free port at bind time.
- `org.gradle.test.worker` reports the test worker ID assigned by Gradle; do not assume **the ID numbers or print order** stay identical.

### 6.1. Directory Structure

```text
gradle-test-fork-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/test/java/demo/
    ├── FileIsolationATest.java
    ├── FileIsolationBTest.java
    ├── PortIsolationTest.java
    └── ForkIdentityTest.java
```

`src/main/java` is not required to run this test suite. The Gradle Wrapper must be properly generated per official documentation rather than creating an empty `gradle-wrapper.jar`. A Java 17 toolchain must be available or provisioned per project policy; network/cache access is required to resolve JUnit.

### 6.2. `settings.gradle.kts`

```kotlin
rootProject.name = "gradle-test-fork-demo"
```

### 6.3. Complete `build.gradle.kts`

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()

    maxParallelForks = 2
    forkEvery = 0L

    maxHeapSize = "256m"

    testLogging {
        events("passed", "skipped", "failed")
        showStandardStreams = true
    }
}
```

JUnit parallel methods are not enabled in this demo. **Gradle orchestrates parallelism at the class level across forks**; inside each JVM, Jupiter runs methods sequentially by default. This makes the example easier to analyze without mixing two concurrency layers at once.

### 6.4. `src/test/java/demo/FileIsolationATest.java`

```java
package demo;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class FileIsolationATest {
    @Test
    void writesIndependentFile(@TempDir Path tempDir) throws Exception {
        Path file = tempDir.resolve("result.txt");
        Files.writeString(file, "A", StandardCharsets.UTF_8);
        assertEquals("A", Files.readString(file, StandardCharsets.UTF_8));
    }
}
```

JUnit injects a dedicated temporary directory for the test. Even if `FileIsolationBTest` also creates a file named `result.txt`, they do not share a path because `tempDir` differs. The code uses only Java NIO and JUnit Jupiter.

### 6.5. `src/test/java/demo/FileIsolationBTest.java`

```java
package demo;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class FileIsolationBTest {
    @Test
    void writesDifferentIndependentFile(@TempDir Path tempDir)
            throws Exception {
        Path file = tempDir.resolve("result.txt");
        Files.writeString(file, "B", StandardCharsets.UTF_8);
        assertEquals("B", Files.readString(file, StandardCharsets.UTF_8));
    }
}
```

Key point: the same filename **`result.txt`**, yet **different temporary directories**. This is completely different from both tests writing to `Path.of("build/result.txt")` or `/tmp/result.txt`.

### 6.6. `src/test/java/demo/PortIsolationTest.java`

```java
package demo;

import java.net.ServerSocket;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

final class PortIsolationTest {
    @Test
    void letsOperatingSystemChoosePort() throws Exception {
        try (ServerSocket server = new ServerSocket(0)) {
            int assignedPort = server.getLocalPort();
            assertTrue(assignedPort > 0);
        }
    }
}
```

`new ServerSocket(0)` asks the OS to **pick an available port and bind immediately**. The actual port varies across environments and runs; **there is no fixed output port number**. Closing the socket with try-with-resources frees the port when the test ends.

Do not call a “find free port” helper, close the socket, and start a server later on that port: that introduces a **TOCTOU race** because another process can bind the port before your server actually binds. When a framework supports port 0 or dynamic port binding, let **the server itself** bind and read its assigned port.

### 6.7. `src/test/java/demo/ForkIdentityTest.java`

```java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;

final class ForkIdentityTest {
    @Test
    void printsGradleWorkerIdentifier() {
        String workerId = System.getProperty("org.gradle.test.worker");

        assertNotNull(workerId);
        assertFalse(workerId.isBlank());

        System.out.println("Gradle test worker = " + workerId);
    }
}
```

Gradle sets the **`org.gradle.test.worker`** system property in every test process. Its value is useful for naming worker-isolated resources, though it **must not be predicted**, used for long-lived business IDs, or used as a deterministic indicator of which test class ran first.

Running `ForkIdentityTest` directly from a JUnit IDE runner **without the Gradle `Test` task** may leave this property unset; the assertion in this demo **intentionally requires the Gradle runner**.

### 6.8. Run Commands

Linux/macOS:

```bash
./gradlew clean test --max-workers=2 --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat clean test --max-workers=2 --console=plain
```

To force re-execution even when Gradle considers the task up-to-date:

```bash
./gradlew test --rerun-tasks --max-workers=2 --console=plain
```

With the test sources exactly as above, expect **4 passing test methods**:

| Test class | Test method | What Is Verified |
| --- | --- | --- |
| `FileIsolationATest` | `writesIndependentFile` | A's temp file contains `A` |
| `FileIsolationBTest` | `writesDifferentIndependentFile` | B's temp file contains `B` |
| `PortIsolationTest` | `letsOperatingSystemChoosePort` | TCP socket binds to a valid port |
| `ForkIdentityTest` | `printsGradleWorkerIdentifier` | Gradle supplies a non-blank worker ID |

The **stdout line from `ForkIdentityTest`** looks like:

```text
Gradle test worker = <id assigned by Gradle>
```

`<id assigned by Gradle>` is a placeholder **describing a dynamic value**, not a literal string printed by the test. Actual output might be `Gradle test worker = 1` or another worker ID. **There is no fixed class execution order**, and Gradle does not promise to always spawn both forks if scheduling does not require it.

After running, open the HTML report:

```text
build/reports/tests/test/index.html
```

JUnit XML lives under `build/test-results/test/`. Reports show which classes/test methods passed or failed, durations, and captured stdout/stderr. **Never assert on the order of log lines printed across worker JVMs.**

### 6.9. Comparing One Fork vs. Two Forks

Edit `build.gradle.kts`:

```kotlin
tasks.test {
    useJUnitPlatform()
    maxParallelForks = 1
}
```

Then run `./gradlew test --rerun-tasks --max-workers=2`. All four tests still pass; Gradle uses **at most one test JVM at a time for the task**.

Switch back to `maxParallelForks = 2` and run with the same `--max-workers=2`. Tests still pass. With a small workload, actual runtime **might not drop** and may even increase due to starting two JVMs. With hundreds of independent test classes, runtime can improve noticeably.

**Do not assume two forks are always twice as fast**. Speedup depends on test duration, CPU scheduling, having enough classes to distribute, I/O, DB/remote services, and startup overhead.

## 7. Shared Resources: Why Can Two JVMs Still Race?

Suppose two classes use the same file:

```java
// Intentionally UNSAFE illustration; do not put into the clean demo:
Path file = Path.of("build", "shared-result.txt");
Files.writeString(file, "expected");
assertEquals("expected", Files.readString(file));
```

If Test A writes `expected-A` and Test B writes `expected-B`, an interleaving could be:

```text
Worker JVM #1: writes expected-A to build/shared-result.txt
Worker JVM #2: writes expected-B to build/shared-result.txt
Worker JVM #1: reads file, sees expected-B -> FAIL
```

A `synchronized` block or static lock inside JVM #1 **cannot lock** static state in JVM #2. Two JVMs have **separate heaps and monitor locks**.

The same principle applies to:

- Two embedded HTTP servers both calling `bind(8080)`.
- Two tests running `DROP TABLE users` or wiping data in a shared test database/schema.
- Two JVMs writing to the same output filename or cache directory.
- Two tests mutating the same JSON config file, cloud bucket, or message queue subscription.
- Tests running concurrently against a server **shared outside the JVM** while expecting clean state.
- Tests using the same username, email, or transaction ID in a staging environment.

**Forking isolates memory, not out-of-process resources.** This is the primary source of flaky tests when increasing `maxParallelForks`.

## 8. Strategy 1: Never Share Temp Files

Prefer **JUnit Jupiter's `@TempDir`** in unit tests:

```java
@Test
void saves(@TempDir Path dir) throws Exception {
    Path file = dir.resolve("data.json");
    Files.writeString(file, "{\"ok\":true}");
    assertEquals("{\"ok\":true}", Files.readString(file));
}
```

This is a **method snippet** that belongs inside a class importing `org.junit.jupiter.api.Test`, `org.junit.jupiter.api.io.TempDir`, Java `Files`, `Path`, and `assertEquals`. The demo in Section 6 has full imports and compiles.

Benefits:

- Each test gets its own directory managed by the Jupiter lifecycle.
- Multiple tests can use the same filename `data.json` because their parent directories differ.
- JUnit handles cleanup according to its lifecycle and cleanup policy.
- Avoids manually generating random paths and forgetting cleanup.

If a test launches an external process unaware of `@TempDir`, pass the unique directory via that process's constructor, env var, or CLI argument. Never write mutable test data into the project root or `src/test/resources`.

### `java.io.tmpdir` Is Not Automatically Unique per Fork

`System.getProperty("java.io.tmpdir")` usually points to a **shared OS temporary directory**. Two test JVMs see the same base path. Switching to `java.io.tmpdir` while still writing a fixed filename like `report.txt` **does not solve the race**.

Proper options:

- `Files.createTempFile(...)` or `Files.createTempDirectory(...)` (the JDK generates unique names).
- JUnit `@TempDir` for unit tests.
- Namespacing by worker ID + test ID + build/job ID when a shared work root is unavoidable.
- Intentional cleanup that never deletes a root directory still used by another process.

## 9. Strategy 2: Using `org.gradle.test.worker` to Name Resources

Gradle docs note that each test process receives the property:

```java
String worker = System.getProperty("org.gradle.test.worker");
```

A test can use:

```java
// Method/test snippet; requires Path, Files, Test imports:
String worker = System.getProperty("org.gradle.test.worker");
Path root = Path.of(System.getProperty("java.io.tmpdir"),
                    "app-tests", "worker-" + worker);
Files.createDirectories(root);
```

This helps when a framework or test fixture needs **one directory per worker JVM** rather than per test method. Keep its limits in mind:

1. **Multiple classes run sequentially on the same worker**, so using only the worker ID does not isolate classes within the same worker from each other. Reset/clean data or include a test/class identifier.
2. **Different Gradle builds** on the same machine or CI runner can reuse the same worker ID format. Do not assume this ID is globally unique across all builds and times.
3. If using the same persistent directory across build runs, leftover data from prior builds may remain. Use a **run/session ID** or create random temp directories and clean up.
4. The property is provided by Gradle **inside the test worker**; do not read it during buildscript configuration as a Daemon JVM system property expecting a worker ID.
5. A test launched by an IDE runner bypassing Gradle may lack this property; if the same code must work in an IDE, provide a sensible fallback instead of concatenating `null` into a resource path.

Java helper example with IDE fallback:

```java
String gradleWorker =
        System.getProperty("org.gradle.test.worker", "local");
```

This snippet is only a **labeling technique**, not a global lock. Combine separate directories, isolated data, and locking whenever tests still touch external resources.

### Passing a Work Root from Gradle to the Worker

On a `Test` task:

```kotlin
tasks.test {
    val root = layout.buildDirectory.dir("test-work").get().asFile
    systemProperty("demo.test.workRoot", root.absolutePath)
}
```

This is a **configuration snippet** in a project with the Java plugin. It passes **the same base root path** to all worker JVMs; your Java test code must still subdivide it by worker/test/build. Never let all tests write directly to `root/result.json`.

For strict Configuration Cache compatibility, avoid reading Project/Gradle models inside test task actions. If the root path becomes a cached task input/output, model inputs, outputs, and worker-specific files carefully rather than making one shared mutable directory the output of multiple `Test` tasks.

## 10. Strategy 3: Allocate Ports Dynamically, Never Hardcode `8080`

Unsafe example when two test workers start servers concurrently:

```java
// Error illustration only; do not run concurrently on a shared host.
try (ServerSocket server = new ServerSocket(8080)) {
    // ...
}
```

If JVM #1 holds port `8080`, JVM #2 gets `java.net.BindException: Address already in use`. Adding `Thread.sleep(1000)` before binding does not fix the root cause; it only makes the failure harder to reproduce.

Proper approach when the framework supports it:

```java
try (ServerSocket server = new ServerSocket(0)) {
    int port = server.getLocalPort();

    // Start the test client against the actual port.
    // Keep the bound server/socket open while the client connects.
}
```

**Do not split “find a free port” and “bind later”**:

```text
1. Open ServerSocket(0) -> obtain port P
2. Close socket
3. Start a new server on P
```

Between step 2 and step 3, another process can bind `P`. Let the server/framework under test itself bind port 0, then read the port from the running server. Spring Boot provides `RANDOM_PORT` for this; for custom HTTP servers, pass port 0 to the constructor or builder when supported.

If an external service **must use a fixed port**, pick one of two paths:

- Run the affected integration tests **sequentially** and ensure no other build uses that service concurrently.
- Provision a **separate service instance/namespace/container/host** per fork or per CI job with clear lifecycle management.

## 11. Strategy 4: Isolating Databases and External Services

Databases are the shared resource most prone to subtle bugs. Tests can contend on:

- Shared schemas, tables, and hardcoded record IDs.
- Concurrent `TRUNCATE`, `DROP TABLE`, or migrations.
- Shared accounts or auth sessions.
- Named advisory locks or global sequences.
- Shared Redis keys, cache namespaces, or message queue topics/subscriptions.
- Exhausted connection pool capacity, causing timeouts when fork count increases.

### Levels of Database Isolation

| Approach | Benefit | Limitation |
| --- | --- | --- |
| Transaction rollback after each test | Data never persists if all work runs in one transaction | Async workers/commits on separate connections still persist data |
| Separate schema/database per test worker | Avoids table/record collisions between workers | Must create, migrate, and clean up each schema |
| Separate database/container per test class or worker | Strong isolation, simple fixture modeling | Higher RAM/CPU/startup cost |
| Dedicated key/tenant namespace | Fits Redis, message queues, multi-tenant stores | Application/test code must honor the namespace |
| Sequential execution of a single integration `Test` task | Simple when only one service instance exists | Slower; still collides with other builds or CI jobs |
| Independent CI environment per job | Prevents cross-job collisions | Increases provisioning and operational cost |

**Testcontainers** helps provision containerized DBs/services per test lifecycle and exposes dynamically assigned ports. However, do not claim “using Testcontainers always guarantees isolation”: if tests share a **singleton container** and the same schema, fixtures can still collide within or across workers.

Safer design:

1. Identify the scope needing isolation: test method, class, worker, `Test` task, or CI job.
2. Create the resource at that exact scope.
3. Pass the specific endpoint, schema, and credentials to the test.
4. Ensure cleanup on both PASS and FAIL.
5. Size connection pools so total connections stay within DB quotas.
6. Never share destructive test data or migrations with real production or staging environments.

### About Transactions and Rollback

Rollback only isolates changes belonging to **that exact transaction**. A background job, separate HTTP server, or message consumer uses a different connection/transaction and commits data independently. When tests exercise multi-service workflows, rolling back a JUnit-thread transaction will not undo all side effects. Use unique IDs, per-job namespaces, disposable resources, and independent fixtures.

## 12. Two Parallelism Layers: Gradle Forks and JUnit Jupiter Threads

JUnit Jupiter supports its own parallel execution, configured via `src/test/resources/junit-platform.properties`:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=2
```

**Do not add this file to the clean demo in Section 6** if you want concurrency only at the Gradle fork level. This is an **advanced experiment** to observe the second layer.

If:

```text
Gradle Test task: maxParallelForks = 3
Each JVM worker: JUnit parallelism ~ 2
```

then under suitable conditions, **multiple test methods/threads can execute concurrently inside each fork**. Actual concurrency depends on JUnit execution modes, class lifecycles, scheduler behavior, resource locks, and worker capacity. Do not treat `3 × 2 = 6` as a guarantee that six tests always run simultaneously.

**JUnit Jupiter is sequential by default**, even when Gradle `maxParallelForks` is greater than 1. For methods to run concurrently, you must opt into JUnit parallel mode/annotations explicitly.

### Comparison

| Aspect | Gradle `maxParallelForks` | JUnit Jupiter Parallel |
| --- | --- | --- |
| Primary concurrent unit | Test classes across **different JVMs** | Classes/methods across **threads in the same JVM** |
| Isolates static fields between units? | Yes, when in different JVMs | No, threads share the JVM's static state |
| Isolates OS ports/files/DBs? | No | No |
| Scope of `synchronized`/Java monitors? | Only within a single JVM | Coordinates threads in the same JVM when sharing a lock |
| Coordinated by JUnit `@ResourceLock`? | Does not synchronize separate JVMs | Effective within the corresponding JUnit engine/execution |
| Best suited for | Many independent test classes utilizing CPU cores | Thread-safe methods/classes inside one JVM |

When debugging a flaky test, **enable only one layer of parallelism at a time**. Start with `maxParallelForks=1` and JUnit parallel disabled. Then increase Gradle forks and verify; finally enable JUnit threads only if the suite is genuinely thread-safe and you have measured a benefit.

## 13. JUnit 5 `@ResourceLock`: Useful, Yet Cannot Lock Across JVMs

JUnit Jupiter supports resource locks when multiple test methods/classes run concurrently **inside the same engine/test process**.

Example:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ResourceLockedTest {
    @Test
    @ResourceLock(value = "shared-config", mode = ResourceAccessMode.READ_WRITE)
    void editsSharedConfig() {
        assertTrue(true);
    }
}
```

This is a **standalone Java test class if the JUnit Jupiter dependency is present**. `@ResourceLock` tells JUnit that tests contending on the logical resource `shared-config` must not run concurrently in violation of the declared access mode **within the same JUnit execution scope**.

However, with `maxParallelForks=2`, two classes carrying `@ResourceLock("shared-config")` **can run in two separate worker JVMs**. Each process has its own JUnit engine and lock state; this annotation is **not a distributed lock**, so it does not prevent cross-process races on the same file, port, or database.

When a resource truly has only one instance:

- Put all sensitive tests into a **`Test` task with `maxParallelForks=1`** and JUnit method parallelism disabled.
- Use an **OS-level file lock**, database advisory lock, or distributed lock if cross-process/cross-machine coordination is unavoidable, with timeouts and error handling.
- Provision a **separate resource instance/namespace** per JVM/CI job to eliminate lock contention.
- Audit **multiple `Test` tasks, subprojects, and CI jobs**, since serializing one task does not stop another task or build from touching the same DB.

**`@ResourceLock` is valuable for JUnit thread-level concurrency, but must never be promoted as a fix for collisions between Gradle forks.**

## 14. Separating Unit Tests and Integration Tests by Resource Characteristics

A practical setup: **unit tests** have no shared external resources and can use multiple forks; **integration tests** sharing a single DB or external service start sequentially.

Example when both valid `Test` tasks exist:

```kotlin
tasks.named<Test>("test") {
    useJUnitPlatform()
    maxParallelForks = 4
}

tasks.named<Test>("integrationTest") {
    useJUnitPlatform()
    maxParallelForks = 1
    forkEvery = 0L
}
```

**This is a configuration snippet**, not a complete runnable build: `integrationTest` is not created by default by the Java plugin. You must register an `integrationTest` JVM Test Suite or manually create the source set, configurations, and `Test` task, plus configure CI/`check` dependencies.

### JVM Test Suite Plugin (Recommended Model)

Modern Gradle versions provide the `jvm-test-suite` plugin to declare test suites beyond `test`. When applying distinct configurations to unit vs. integration tasks, identify the generated test task name (typically `integrationTest`) and suite dependencies.

Important: a `Test` task with `maxParallelForks=1` only prevents **multiple JVMs inside that single task**. It does not stop another task or subproject from running integration tests concurrently against the **same database** if Gradle task scheduling or CI permits.

### Do Not Use `shouldRunAfter` as a Mutex

`shouldRunAfter` is an ordering preference, not a lock preventing tasks from sharing a resource—especially across separate builds. `mustRunAfter` enforces ordering when both tasks are in the graph, yet still does not protect external resources from concurrent processes.

To coordinate multiple Gradle `Test` tasks **within the same build**, use a **shared Build Service** with `maxParallelUsages=1` and declare `usesService` on competing tasks. This coordinates at the **task level** inside Gradle; it **does not lock test classes inside a single `Test` task with `maxParallelForks>1`**, nor does it lock other CI jobs or Gradle builds.

To synchronize across multiple CI runners, use a resource/locking solution outside Gradle or provision dedicated resources per job.

## 15. Configuring JVM Heap, Garbage Collector, and CI Machine Limits

A `Test` task can configure memory and JVM options:

```kotlin
tasks.withType<Test>().configureEach {
    maxHeapSize = "512m"
    minHeapSize = "128m"

    // Example used only when diagnosing a specific issue:
    jvmArgs("-Dfile.encoding=UTF-8")
}
```

This is a **configuration snippet**. On Java 17, `-Dfile.encoding=UTF-8` simply passes a system property to the Java fork; it does not replace specifying charsets explicitly during file I/O (`Files.writeString`, `StandardCharsets.UTF_8`) or configuring toolchains.

### Budgeting RAM

Assume a CI container has a 3 GiB RAM limit and two test forks with `maxHeapSize="512m"`:

```text
Test heaps potential max:  2 × 512 MiB = 1024 MiB
Gradle Daemon heap:        configured separately, e.g. -Xmx768m
Metaspace/thread/native:  added for both daemon and test JVMs
Compiler/other tasks:     added depending on timing
OS/container overhead:    added
```

This is **not** an exact RSS prediction. JVM heap limits cap only part of memory; metaspace, direct buffers, thread stacks, JIT/code cache, native libraries, and external services consume additional RAM.

Reducing fork count can stabilize CI when:

- CI jobs suffer **`OOMKilled`** or exit code 137.
- Actual allocated CPU is lower than the core count visible to Gradle/JDK.
- Each test JVM boots a heavy Spring context or ORM/DI graph.
- Database/container/resource pools cannot sustain many concurrent connections.
- Increasing forks yields no speedup due to lock contention or I/O bottlenecks.

**Increasing `-Xmx` on the Gradle Daemon does not increase the heap of forked `Test` JVMs.** Gradle Daemon JVM arguments (`org.gradle.jvmargs`) and `Test` task `maxHeapSize` are two separate configurations.

## 16. Selecting Fork Count by Environment Instead of Unconditional Hardcoding

A clean solution for CI is configuring forks via a Gradle project property:

```kotlin
// Snippet replacing fixed maxParallelForks in tasks.test.
val requestedTestForks = providers.gradleProperty("testForks")
    .map(String::toInt)
    .orElse(1)

tasks.withType<Test>().configureEach {
    maxParallelForks = requestedTestForks.get().coerceAtLeast(1)
}
```

Default run:

```bash
./gradlew test --max-workers=2
```

With the code above, `testForks` defaults to **1**, even when `--max-workers=2`. When testing two forks:

```bash
./gradlew test -PtestForks=2 --max-workers=2
```

**Coordinate these two values**: requested forks should not exceed global worker capacity. If a CI runner is allowed only one worker, pass `-PtestForks=1 --max-workers=1`.

Gradle can also read the property from `gradle.properties`, for example:

```properties
testForks=2
```

However, do not commit `testForks=8` as an organization-wide default if CI runners lack sufficient resources. Across machines with varying core counts, computing forks from `Runtime.getRuntime().availableProcessors()` is an option to experiment with (the Gradle performance guide illustrates using half the cores), while still ensuring **it never exceeds `max-workers`** and respects container quotas.

### Do Not Assume Reported CPU Count Equals Real Quota

In Docker/Kubernetes, modern JVMs and Gradle recognize container quotas better, though environments remain heterogeneous. Run `./gradlew --version` and inspect runner/container CPU and RAM metrics when choosing fork counts; there is no single formula right for every suite.

## 17. Multi-Project Builds: Multiple `Test` Tasks Competing for Worker Capacity

Example repository:

```text
root/
├── api/
│   └── src/test/java/...
├── database/
│   └── src/test/java/...
└── app/
    └── src/test/java/...
```

Each project has `:api:test`, `:database:test`, and `:app:test`. When running:

```bash
./gradlew test --parallel --max-workers=4
```

Gradle can execute test tasks from different projects concurrently when the dependency graph allows. Even if each task sets `maxParallelForks=4`, **do not assume 3 × 4 = 12 test JVMs will run simultaneously**; Gradle enforces the global worker limit and allocates scheduling accordingly.

Still, actual load can become heavy due to other tasks, services, and external processes. Watch **CPU, resident memory, disk I/O, DB connections, and container count**, not merely the product of settings.

### Cross-Project Resource Collisions

Suppose `:api:test` and `:database:test` both use one PostgreSQL server in CI. Even if each task sets `maxParallelForks=1`, **both tasks can run concurrently** when `--parallel` is enabled and worker capacity allows.

Solutions:

- Isolate databases, schemas, or ports per project/job.
- Move tests sharing external dependencies into a centrally managed suite.
- Use a shared Gradle Build Service to cap task concurrency **within one build** when needed, with proper `usesService` wiring.
- If a DB is shared across independent CI jobs, use a CI/environment-level resource coordinator rather than relying solely on task ordering inside one Gradle invocation.

**Test fork limits and task parallelism are two separate problems.**

## 18. `forkEvery=1` Does Not Fix Flaky Tests Sharing a Port or DB

Consider this sequence:

```text
JVM #1 / ClassATest: binds port 9090
JVM #2 / ClassBTest: binds port 9090 -> BindException
```

Setting `forkEvery=1` gives each class a fresh JVM, yet `maxParallelForks=2` still runs both classes **concurrently** and collides on the port. It does not solve the error at all.

Conversely, setting `maxParallelForks=1` prevents two classes inside **one `Test` task** from running concurrently; however, if one class leaves an external server/process running without cleanup or another project also binds that port, the error still occurs.

Therefore, fix issues in this order:

1. **Isolate the resource** or manage its lifecycle properly.
2. If only one resource instance exists, **reduce concurrency** at the right scope.
3. Consider `forkEvery` only for **JVM-internal state or leaks**, never as a mutex for external resources.

### An Example State Leak That May Actually Trigger Under Reuse

Test A:

```java
System.setProperty("demo.mode", "legacy");
```

Test B in the **same JVM** reads `System.getProperty("demo.mode")` expecting it to be unset, because Test A forgot to clean up. `forkEvery=1` hides the symptom when classes no longer share a JVM, yet the real long-term fix is having Test A **restore the system property in `@AfterEach`/try-finally** or avoiding shared global state.

If Gradle happens to schedule two classes onto **two different worker JVMs**, their system properties appear isolated; do not assume the suite is clean. Tests must pass reliably both sequentially in a single fork and independently.

## 19. Debugging Tests When Multiple Forks Are Enabled

When investigating logic bugs or attaching a debugger, lower forks to `1` so multiple JVMs do not fight over the debug port:

```kotlin
tasks.test {
    maxParallelForks = 1
}
```

Then run:

```bash
./gradlew test --debug-jvm --max-workers=1
```

Gradle's `Test` task supports JVM debugging via CLI/plugin mechanisms. When debug is enabled for a fork, the Java process **waits for a debugger to attach** before running tests. Attach to the exact host/port announced by Gradle; never hardcode one debug port across multiple forks.

To run only one test class:

```bash
./gradlew test --tests demo.FileIsolationATest --max-workers=1
```

To run one test method:

```bash
./gradlew test --tests demo.FileIsolationATest.writesIndependentFile --max-workers=1
```

This helps distinguish:

- Passes alone, fails in full suite → suspect shared state or order dependency.
- `maxParallelForks=1` passes, `2` fails → suspect resource collision or concurrent external state.
- Clean run passes, incremental run fails → suspect stale generated/resource inputs or fixture lifecycle bugs.
- Passes on dev laptop, fails in CI → compare JDK, `max-workers`, heap, OS, timezone, ports, DB permissions, test data, and container resources.

**Never use `--continue` or `ignoreFailures=true` to claim flaky tests are fixed.** They change how Gradle handles build failures without removing the race.

## 20. Reports, Stdout, and Non-Deterministic Scheduling

Gradle collects:

```text
build/reports/tests/test/index.html
build/test-results/test/TEST-demo.FileIsolationATest.xml
build/test-results/test/TEST-demo.FileIsolationBTest.xml
...
```

Exact XML paths depend on the test suite, Gradle version, and reporting configuration; the above illustrates class-level report files.

When multiple JVMs run tests:

- Class completion order is **not fixed**.
- Console `println` line order across workers **must not be used for business assertions**.
- Test output is captured per test descriptor/report by Gradle.
- A test that passes only when run before another test is **order-dependent** and must be fixed rather than “pinned” via class naming.
- `--tests` filters only selection and does not guarantee a repeatable schedule matching the full production suite.

When benchmarking performance, inspect durations in test reports or CI across multiple runs. A faster single run may just reflect warm filesystem or Gradle dependency caches.

## 21. Benchmarking Method Before Increasing Forks

A controlled measurement process:

1. Lock **commit, JDK/toolchain, Gradle Wrapper, test dataset, and CPU/RAM quota**.
2. Run a `maxParallelForks=1` baseline with an appropriate worker count.
3. Run a `2`-fork configuration; keep JUnit method parallelism off to measure a single variable.
4. Run several iterations and record **median test task duration**, peak RSS/memory, CPU utilization, and flaky failures.
5. If real speedup appears with zero races, test `3` or `4` forks within machine/CI capacity.
6. If duration is dominated by DB/HTTP servers, address resource bottlenecks rather than adding more forks.
7. Maintain a separate CI job profile from developer workstations when resources differ.

Illustrative example measurement table:

| `maxParallelForks` | `test` Task Duration | Peak RAM | Conclusion |
| --- | --- | --- | --- |
| 1 | 120 s | 900 MiB | Stable baseline |
| 2 | 74 s | 1.35 GiB | Clear improvement; keep monitoring flakes |
| 4 | 72 s | 2.1 GiB | Marginal gain, sharp RAM increase |

**These are illustrative figures to guide evaluation**, not a benchmark measured on a real project. Do not choose 4 forks just because 72 s beats 74 s if the CI memory budget is tight and the DB is already saturated.

### Task Duration Differs from Wall-Clock Build Duration

Cutting one `Test` task from 120 s to 74 s does not mean `./gradlew build` drops by 46 s. Other tasks may be cached/`UP-TO-DATE`, the dependency graph may have other bottlenecks, or report generation and integration tests may dominate. Measure both **`:test` duration** and **total pipeline time**.

## 22. Common Failures When Increasing `maxParallelForks`

| Symptom | Typical Root Cause | Resolution |
| --- | --- | --- |
| `Address already in use` | Multiple JVMs bind the same port | Use port 0 / dynamic binding or dedicated resources |
| Unit test file assertions flake | Two tests write to the same filename | Use `@TempDir`/`Files.createTempFile` or worker-specific paths |
| DB tests occasionally lose records | Tests mutate the same schema/table | Per-worker schema, unique IDs, transaction isolation, serial integration suite |
| CI gets `OOMKilled` | Too many test JVM heaps + native memory / Daemon | Reduce forks, tune heap appropriately, adjust RAM quota |
| `maxParallelForks` exceeds `max-workers` | Task config exceeds global build capacity | Lower `maxParallelForks` or raise `max-workers` if resources allow |
| `--parallel` enabled yet `Test` task uses 1 fork | `--parallel` is task/project parallelism | Configure `maxParallelForks` on the `Test` task |
| Setting `forkEvery=1` does not speed up tests | High JVM startup, classloading, and JIT overhead | Return to `0` unless isolating leaks |
| `@ResourceLock` fails to stop DB collisions | Test classes are in separate JVMs | Use out-of-process resource locks or isolate the database |
| JUnit methods still run sequentially | Jupiter parallel mode not enabled | Check `junit-platform.properties`, enable only if thread-safe |
| Log ordering changes every run | Fork scheduler and test ordering are non-deterministic | Do not assert on stdout order |
| Test passes only when run alone | Depends on shared state or order | Isolate fixtures, clean up properly, run randomized stress tests |
| `System.getProperty("org.gradle.test.worker")` is null in IDE | IDE is not using Gradle's Test fork | Delegate tests to Gradle or add an IDE fallback |
| `forkEvery=1` does not fix DB state persistence | DB lives outside the JVM | Clean DB/schema per test or isolate |
| Suite with one huge class ignores 4 forks | Gradle distributes by test class, not splitting methods | Split large classes logically or consider JUnit parallel methods |
| All tasks contend on one external service | Project tasks or CI jobs compete | Coordinate tasks or provision dedicated services per build/job |
| `maxHeapSize` set yet Gradle daemon hits OOM | Daemon has separate memory settings | Check `org.gradle.jvmargs` vs. test JVM heap and native usage |
| Testcontainers spawns too many containers | Every worker/class creates costly resources | Manage container lifetime, fork count, resource quotas, and cleanup |
| Some classes are not executed | Discovery/filter or source set configuration | Check reports, `--tests` filters, and tasks—not just fork counts |
| Tests writing to project root break caching | Shared mutable outputs outside task tracking | Use temp fixtures and model inputs/outputs properly |

**Fix test correctness before optimizing speed.** A fast but flaky suite erodes CI trust faster than a slightly slower reliable suite.

## 23. Step-by-Step Flaky Test Debugging Workflow

**Step 1 — Reproduce in the simplest setup**

```bash
./gradlew clean test --max-workers=1 --rerun-tasks
```

Set `maxParallelForks=1`, `forkEvery=0`, and JUnit parallelism disabled for a sequential baseline within one `Test` task.

**Step 2 — Increase only the task's fork count**

```bash
./gradlew test --max-workers=2 --rerun-tasks
```

Set `maxParallelForks=2`, keep JUnit parallelism disabled, and compare logs/tests. If it fails only with two forks, check shared files, ports, schemas, caches, or external services.

**Step 3 — Print worker IDs, without asserting order**

Use:

```java
System.out.println(
        "test-worker=" + System.getProperty("org.gradle.test.worker"));
```

This is a **Java snippet** placed inside a test method. Combine with test logging or JUnit reports to see which fork ran each test. Worker IDs help group runs, **not prove a JVM has complete resource isolation**.

**Step 4 — Audit shared resources**

Scan for `Path.of("build/...")`, `/tmp`, fixed ports, DB migrations, global caches, `System.setProperty`, static singletons, message queues, and hardcoded test user emails. Every resource needs dedicated scoping or proper cleanup.

**Step 5 — Verify by changing the resource strategy**

Replace fixed ports with `0`, shared files with `@TempDir`, and shared databases with per-worker schemas. Re-run with the original fork count. If the failure disappears while test logic stays intact, you have verified the root cause.

**Step 6 — Only then re-tune parallelism**

Raise forks to fit the workload while staying within memory/CPU budgets. If JUnit threads are needed, enable them separately and test `@ResourceLock` for intra-JVM static state without confusing it with cross-process locking.

## 24. Configuration Pattern for Teams with Different CI Runners

A tunable configuration that stays safe by default:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

val testForks = providers.gradleProperty("testForks")
    .map(String::toInt)
    .orElse(1)

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    maxParallelForks = testForks.get().coerceAtLeast(1)
    forkEvery = 0L
    maxHeapSize = "512m"
}
```

Running on a small CI runner with few workers:

```bash
./gradlew test -PtestForks=1 --max-workers=1 --console=plain
```

Running on a verified runner with sufficient CPU/RAM and isolated fixtures:

```bash
./gradlew test -PtestForks=2 --max-workers=2 --console=plain
```

This is an **operational choice**, not a Gradle requirement to always use 1 or 2. For real suites, tune differently per test task. Never apply the same high fork count to CPU-bound unit tests and integration tests sharing one database.

### Name Settings Meaningfully

If a team has suites with different constraints, express them clearly in build logic:

- **`unitTestForks`**: can be higher when tests are isolated.
- **`integrationTestForks`**: usually lower or `1` when sharing an external service.
- **`max-workers`**: global worker capacity dictated by the CI environment.
- **JVM heap**: sized per `Test` task memory profile, not naively by core count.

Avoid blindly writing `allprojects { tasks.withType<Test>().configureEach { maxParallelForks=8 } }`: that applies 8 forks to shared-resource suites too and makes multi-project builds hard to control.

## 25. Self-Check Questions

**Q1.** Does `maxParallelForks=4` mean four threads run the same `@Test` method?

**Answer:** No. It caps at four the number of **forked JVM test processes** running concurrently inside a single Gradle `Test` task.

**Q2.** Does `forkEvery=0` mean no JVM is forked?

**Answer:** No. Gradle still runs tests in a child JVM; `forkEvery=0` simply means **no limit on the number of classes per fork before restart**.

**Q3.** Does `forkEvery=1` make tests run faster?

**Answer:** Usually no; it spawns a fresh JVM after every test class with substantial startup overhead. Mainly used when isolating hard-to-clean JVM state or leaks.

**Q4.** Two Gradle test workers both run `new ServerSocket(8080)`; what error can occur?

**Answer:** `BindException: Address already in use`. The usual fix is dynamic port binding (`new ServerSocket(0)`) or separate service instances.

**Q5.** What is `org.gradle.test.worker` used for?

**Answer:** Identifies the worker JVM assigned by Gradle inside the test process; useful for partitioning filenames or resource namespaces. Do not treat it as globally unique across CI jobs or build runs.

**Q6.** Does JUnit Jupiter's `@ResourceLock("shared-db")` lock across two Gradle JVM forks?

**Answer:** No. It coordinates JUnit tests within the scope of the corresponding engine/process; it is not a distributed lock between JVMs.

**Q7.** Does `maxParallelForks=1` guarantee subprojects `:app:test` and `:db:test` never run simultaneously?

**Answer:** No. Each `Test` task has its own limit; `--parallel` and global workers can run both `Test` tasks concurrently. Shared resources must be coordinated at the right scope.

**Q8.** How do `--parallel` and `maxParallelForks` differ?

**Answer:** `--parallel` allows independent project tasks to be scheduled concurrently; `maxParallelForks` controls parallel test worker JVMs **within a single `Test` task**.

**Q9.** A CI container has 2 GiB RAM; are two forks with `maxHeapSize=1g` safe?

**Answer:** Very risky. Two heaps alone can approach 2 GiB before counting the daemon, metaspace, native memory, and OS; budget total RAM and lower forks or heap.

**Q10.** Do two tests creating `tempDir.resolve("data.json")` with separate `@TempDir` instances collide?

**Answer:** Under normal Jupiter configuration, each test receives an isolated directory so the file paths differ. Only if tests intentionally share or pass the same directory around would concurrency remain an issue.

**Q11.** Why does a test pass alone yet fail in the full suite at two forks?

**Answer:** Possible resource collision or order-dependent shared state, such as ports, files, databases, caches, or test users. Reproduce and verify rather than guessing without investigation.

**Q12.** Is enabling JUnit Jupiter parallelism required for Gradle to use `maxParallelForks=2`?

**Answer:** No. Gradle can run **test classes** in two JVMs even while Jupiter runs methods sequentially inside each JVM.

**Q13.** When passing `--max-workers=1`, should `maxParallelForks=8` be set?

**Answer:** No. A `Test` task's fork limit should not exceed global `max-workers`. Lower forks or raise global worker capacity only if the machine actually has the resources.

**Q14.** Does Testcontainers guarantee two tests never share DB state?

**Answer:** Not if they share a singleton container/schema or the same external namespace. Design container lifetimes, database/schema/tenant uniqueness, and cleanup.

**Q15.** Can `System.setProperty` act as a semaphore between two forked JVMs?

**Answer:** No. Each JVM has its own system properties map. Use external/process-safe coordination or dedicated resources.

## 26. Checklist When Reviewing a PR That Increases Parallel Test Execution

- [ ] Documented the `maxParallelForks=1` baseline and suite runtime.
- [ ] Identified which `Test` tasks/source sets should parallelize: unit vs. integration.
- [ ] Does not exceed `--max-workers` or CI runner CPU/RAM quotas.
- [ ] Sized `maxHeapSize` **per test JVM** within the overall memory budget.
- [ ] Does not rely on `forkEvery` to mitigate file/port/DB collisions.
- [ ] Avoids fixed ports; servers bind port `0` or use dedicated resources.
- [ ] Uses `@TempDir` or unique temporary directories for file artifacts.
- [ ] Shared DB/Redis/queue resources have per-worker/per-job namespaces or run serially.
- [ ] Team understands JUnit method parallelism vs. `@ResourceLock` scope.
- [ ] Tests do not rely on class/logging order or worker ID values.
- [ ] CI runs full suites at the target fork count, not just a single class.
- [ ] Audited both multi-project `Test` tasks and independent CI jobs.
- [ ] Cleans up fixtures, containers, and service connections on test failure.
- [ ] Measured wall-clock time, task duration, RAM/CPU, and flake rate over multiple runs.
- [ ] Tests do not touch shared production/staging data or unnecessary secrets.
- [ ] Test reports and JUnit XML are archived properly to triage failures.

## 27. Official References

- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): Gradle `Test` forked JVMs, `maxParallelForks`, `forkEvery`, `org.gradle.test.worker`, reports, and test filtering.
- [Gradle — Test task DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html): `maxParallelForks`, `forkEvery`, `maxHeapSize`, `jvmArgs`, `javaLauncher`, `testLogging`.
- [Gradle — Test task API/Javadoc](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/testing/Test.html): semantics, `max-workers` limits, Java fork options.
- [Gradle — Improving Gradle Build Performance](https://docs.gradle.org/current/userguide/performance.html): optimizing test execution, choosing fork counts, JVM restart overhead, and measuring performance.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): `org.gradle.workers.max`, `org.gradle.parallel`, `org.gradle.jvmargs`.
- [Gradle — JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): declaring unit/integration test suites instead of bare tasks without source sets.
- [Gradle — Shared Build Services](https://docs.gradle.org/current/userguide/build_services.html): limiting concurrent task usages within a single Gradle build, not a cross-JVM test-method lock.
- [JUnit 5 User Guide — Parallel Execution](https://docs.junit.org/5.12.1/user-guide/index.html#writing-tests-parallel-execution): opt-in Jupiter parallel execution, `@ResourceLock`, `@Isolated`.
- [JUnit 5 User Guide — `@TempDir`](https://docs.junit.org/5.12.1/user-guide/index.html#writing-tests-built-in-extensions-TempDirectory): temp directories, lifecycle/cleanup, and parameter injection.
- [Java SE 17 — ServerSocket](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/ServerSocket.html): port `0` and `getLocalPort()`.