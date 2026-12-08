# Creating Integration Tests and Intentionally Attaching Them to the Lifecycle in Gradle

## 1. The Problem: Integration Testing Is Not Simply “More Unit Tests”

In a Java project, Gradle usually provides a `test` task to run tests under `src/test/java`. However, when software has multiple interacting layers or parts — for example, service → repository → filesystem/database, API → HTTP client → server, or application → message broker — you need additional **integration tests** to verify real collaboration.

Integration tests typically:

- Take longer than unit tests.
- Require separate configuration for dependencies, environment variables, ports, resources, or test fixtures.
- Must isolate data and clean up resources after the test.
- Should not be mixed into fast unit-test loops.
- Should only be wired into the `check`/`build` lifecycle after the team defines an explicit local and CI execution policy.

The topic of this lesson is **creating a dedicated integration test suite in Gradle and attaching it to the lifecycle intentionally**. It covers two valid implementations:

1. **JVM Test Suite plugin**: the modern `testing { suites { ... } }` DSL for managing sources, dependencies, testing framework, and tasks. Gradle still marks this API *incubating*, so verify against your Gradle Wrapper version.
2. **Manual `SourceSet` + `Test` task**: declaring `sourceSets.create("integrationTest")`, configurations, classpaths, and `tasks.register<Test>("integrationTest")`. Suitable when fine-grained control is needed or when avoiding an incubating DSL.

These two approaches are **alternatives**; do not apply both simultaneously in one project, as doing so creates duplicate `integrationTest` source sets and tasks.

### Target Outcomes

After this lesson, you will know how to distinguish integration tests from unit, functional, and E2E tests; create `src/integrationTest/java`; use JUnit Jupiter; manage integration-only dependencies; understand the relationships among `check`/`build`/`test`/`integrationTest` and the differences between `dependsOn`, `shouldRunAfter`, and `mustRunAfter`; intentionally enable or disable them in a pipeline; inspect logs and reports; and resolve classpath or test discovery errors.

## 2. Distinguishing Testing Levels

| Type | Focus | Example | Typical Execution Time |
| --- | --- | --- | --- |
| **Unit test** | A single processing unit, isolating I/O with fakes/mocks. | Service normalizing text using an in-memory repository. | On every commit, during active development. |
| **Integration test** | Real components interacting across boundaries. | Service saving and reading back data via a file repository; DB repository + database. | Appropriate CI stage; runnable locally when needed. |
| **Functional test** | A user behavior or system-level feature. | Calling the application over HTTP and checking business results. | Functional verification pipeline. |
| **End-to-end (E2E)** | Complete flow across multiple services and environment components. | Browser → gateway → service → DB. | Pipeline with a controlled environment. |
| **Gradle plugin functional test** | Trial builds using Gradle TestKit. | Creating a test project and invoking `GradleRunner`. | When developing a Gradle plugin; differs from Java app integration tests. |

Names may vary by team; a test using the real filesystem without Docker can still be an integration test if it verifies **the interaction between a component and a real storage adapter**.

**Do not use runtime duration as the sole criterion:** an integration test running in 50 ms is still an integration test in scope. The goal of separation is clean management of dependencies, isolation, reporting, and lifecycle.

## 3. Four Objects to Separate in Gradle

1. **Source set** `integrationTest`: defines locations for Java/resource files, compilation outputs, and classpath configurations.
2. **Dependencies**: JUnit libraries, project production outputs, DB drivers, HTTP testing libraries, or test fixtures needed by integration tests.
3. **Task `integrationTest`** (of type `Test`): selects test classes, runtime classpath, and testing framework to execute.
4. **Lifecycle task `check`**: does not automatically know about an `integrationTest` you created; you must decide whether to `dependsOn` that suite/task.

Directory tree example:

```text
src/
├── main/
│   ├── java/           # Production code
│   └── resources/
├── test/
│   ├── java/           # Unit tests, task test
│   └── resources/
└── integrationTest/
    ├── java/           # Integration tests, task integrationTest
    └── resources/      # Dedicated data, if any
```

**Sharing the name “integrationTest” across different objects does not mean they appear together automatically.** JVM Test Suite creates both the source set and the task under the suite model; if you create a `SourceSet` manually, you must register a `Test` task yourself to run tests.

## 4. Java Plugin Lifecycle: check, build, test, and integrationTest

With the Java/Application plugin, key lifecycle tasks are typically:

- `compileJava`: compiles production Java code.
- `test`: runs unit tests in the built-in `test` source set.
- `check`: runs verification tasks wired into it. The Java plugin wires `test` into `check`.
- `assemble`: builds package/artifact outputs; does not imply running all tests.
- `build`: aggregation lifecycle, typically depending on both `assemble` and `check`.
- `integrationTest`: custom task, not run with `check` by default unless explicitly wired.

Once `check.dependsOn(integrationTest)` is explicitly defined, the simplified model is:

```text
                ./gradlew build
                       |
              +--------+--------+
              |                 |
           assemble            check
                                |
                         +------+------+
                         |             |
                        test     integrationTest
                           \         /
                      shouldRunAfter(test)
                         (soft order)
```

This diagram illustrates only dependencies and lifecycle; Gradle adds tasks such as `classes`, `jar`, `compileTestJava`, `compileIntegrationTestJava`, and resource tasks. The `shouldRunAfter(test)` relation belongs on `integrationTest`, not as a reverse `dependsOn` edge.

### 4.1. Three Task Graph Concepts to Keep Separate

| Syntax | Meaning | Causes the other task to run automatically? |
| --- | --- | --- |
| `dependsOn(taskB)` on `taskA` | `TaskA` requires `TaskB` to finish before running. | **Yes**, `TaskB` enters the graph when `TaskA` is selected. |
| `shouldRunAfter(taskB)` on `taskA` | If both are in the graph, prefer running A after B when feasible. | **No**. |
| `mustRunAfter(taskB)` on `taskA` | If both are in the graph, require running A after B. | **No**. |
| `finalizedBy(cleanupTask)` | Schedules a finalizer after the main task for appropriate cleanup. | Yes, for finalization, though it is **not** a substitute for check/test dependencies. |

**Common mistake:**

```kotlin
tasks.named("integrationTest") {
    shouldRunAfter(tasks.named("test"))
}
```

This snippet only requests ordering **if both are selected**. It does not make `./gradlew test` run `integrationTest`, nor does it make `./gradlew check` run integration tests if you have not added `dependsOn` to `check`.

Gradle docs recommend `shouldRunAfter` over `mustRunAfter` when integration tests should follow unit tests because it gives Gradle greater flexibility for parallel execution. Neither creates **dependency edges**.

## 5. Approach A — JVM Test Suite Plugin (Recommended When Gradle Version Fits)

The JVM Test Suite plugin has ID `jvm-test-suite` and is applied automatically with the Java plugin in supported Gradle versions. With `java` or `application`, you can use the `testing` extension to declare suites.

**Status:** Gradle still marks the `JvmTestSuite` API as *incubating*. When supporting multiple Gradle releases, consult documentation for your **actual Gradle Wrapper**, rather than copying DSL from a newer version into an older Wrapper and concluding the logic is broken.

### 5.1. Why Use a Suite Instead of Registering a Bare `Test` Task?

Declaring:

```kotlin
testing {
    suites {
        register<JvmTestSuite>("integrationTest") {
            useJUnitJupiter("5.11.4")
            dependencies {
                implementation(project())
            }
        }
    }
}
```

creates a suite with an `integrationTest` source set, matching configurations, a default target, and a `Test` task also named `integrationTest`. `useJUnitJupiter("5.11.4")` configures test execution and the required JUnit dependencies.

Key differences:

- The built-in `test` suite is wired to production code and dependencies by Java plugin convention.
- **An additional `integrationTest` suite does not automatically inherit production outputs or dependencies**. You must declare `dependencies { implementation(project()) }` if these tests call the project's own code directly.
- Custom suites **are not automatically wired into `check`**. To run them during `check`, declare an explicit dependency.
- Each suite gets configurations such as `integrationTestImplementation`, `integrationTestRuntimeOnly`, `integrationTestCompileClasspath`, and `integrationTestRuntimeClasspath`, without manual creation.

### 5.2. Pinning the JUnit Version

You can call `useJUnitJupiter()` to let Gradle choose its default version, or `useJUnitJupiter("5.11.4")` so the lab uses a specific version. This is an **illustrative pinned version**, not a claim that it is the newest JUnit release.

Framework configuration at the `JvmTestSuite` level differs from `Test.useJUnitPlatform()`: `useJUnitJupiter(...)` **both adds the appropriate framework dependencies and configures the task to run them**. With manually created `Test` tasks, you must declare dependencies and call `useJUnitPlatform()` separately.

## 6. Complete Hands-On Lab — Java 17 App with Unit Tests and Integration Tests

This lab creates a service that normalizes text and persists it to a repository. Unit tests use an in-memory fake repository; integration tests use the **real filesystem inside a dedicated temporary directory** and verify that data can still be read back through a fresh repository instance.

Docker or PostgreSQL is not needed to see the essence of integration testing. The lab requires JDK 17/toolchain, a compatible Gradle Wrapper, and Maven Central/cached artifacts for JUnit 5 on the first run.

### 6.1. File Tree

```text
gradle-integration-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    ├── main/java/demo/
    │   ├── TaskRepository.java
    │   ├── FileTaskRepository.java
    │   ├── TaskService.java
    │   └── Main.java
    ├── test/java/demo/
    │   └── TaskServiceTest.java
    └── integrationTest/java/demo/
        └── TaskServiceIntegrationTest.java
```

**Choose only one build script**: Kotlin in Section 6.3 or the Groovy equivalent in Section 7. The Java source files are shared by both.

### 6.2. `settings.gradle.kts`

```kotlin
rootProject.name = "gradle-integration-lab"
```

### 6.3. `build.gradle.kts` — Complete Using the JVM Test Suite DSL

```kotlin
plugins {
    id("application")
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

testing {
    suites {
        // Built-in unit test suite: select the framework explicitly.
        named<JvmTestSuite>("test") {
            useJUnitJupiter("5.11.4")
            targets {
                all {
                    testTask.configure {
                        testLogging {
                            events("passed", "failed", "skipped")
                            showStandardStreams = true
                        }
                    }
                }
            }
        }

        // Custom integration suite: does not see production outputs automatically.
        register<JvmTestSuite>("integrationTest") {
            useJUnitJupiter("5.11.4")

            dependencies {
                // Connect the test suite to the project's production component.
                implementation(project())
            }

            targets {
                all {
                    testTask.configure {
                        group = "verification"
                        description = "Runs filesystem integration tests"
                        shouldRunAfter(tasks.named("test"))

                        testLogging {
                            events("passed", "failed", "skipped")
                            showStandardStreams = true
                        }
                    }
                }
            }
        }
    }
}

// Intentional decision: check INCLUDES integrationTest.
tasks.named("check") {
    dependsOn(testing.suites.named("integrationTest"))
}
```

**Block-by-block explanation:**

1. `application` applies Java support and creates `run`; the JVM Test Suite DSL is already available through the Java plugin.
2. `mavenCentral()` provides JUnit dependencies and does not affect the Java standard library used by production code.
3. `java.toolchain` requests Java 17 for compiling and testing via plugin integration.
4. `named<JvmTestSuite>("test")` configures the **existing built-in suite**; it does not create a duplicate test task with the same name.
5. `register<JvmTestSuite>("integrationTest")` creates a separate suite with `src/integrationTest/java` and task `integrationTest`.
6. `implementation(project())` inside **suite dependencies** lets integration tests use the project's own classes and dependencies. This is **not** `implementation(project())` placed in top-level production dependencies.
7. `shouldRunAfter(tasks.named("test"))` prefers running integration tests after unit tests **if both are in the graph**.
8. `tasks.named("check").dependsOn(testing.suites.named("integrationTest"))` is the **actual link** that brings the suite into the verification lifecycle.

When running `./gradlew integrationTest` alone, Gradle **is not obligated** to run `test` beforehand because `shouldRunAfter` does not add `test` to the graph. When running `./gradlew check`, the Java plugin already wires unit `test` and the snippet above wires the integration suite, so both are scheduled.

### 6.4. `TaskRepository.java` — Storage Contract

**`src/main/java/demo/TaskRepository.java`:**

```java
package demo;

import java.io.IOException;

public interface TaskRepository {
    void save(String id, String content) throws IOException;

    String load(String id) throws IOException;
}
```

An interface decouples the service from the storage implementation. Unit tests can provide a fake implementation, while integration tests use a real filesystem adapter.

### 6.5. `FileTaskRepository.java` — Real Filesystem Adapter

**`src/main/java/demo/FileTaskRepository.java`:**

```java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

public final class FileTaskRepository implements TaskRepository {
    private final Path directory;

    public FileTaskRepository(Path directory) {
        this.directory = Objects.requireNonNull(directory);
    }

    private Path pathFor(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid task id");
        }
        return directory.resolve(id + ".txt");
    }

    @Override
    public void save(String id, String content) throws IOException {
        Path file = pathFor(id);
        Files.createDirectories(directory);
        Files.writeString(file, content, StandardCharsets.UTF_8);
    }

    @Override
    public String load(String id) throws IOException {
        return Files.readString(pathFor(id), StandardCharsets.UTF_8);
    }
}
```

`pathFor` restricts IDs to valid letters, digits, underscores, and hyphens, preventing input from becoming an arbitrary path. `Files.writeString` and `Files.readString` have been available since Java 11, so they run on Java 17. On save, the adapter creates the directory if missing; on load of a nonexistent file, an `IOException` propagates to the caller.

### 6.6. `TaskService.java` — Business Logic

**`src/main/java/demo/TaskService.java`:**

```java
package demo;

import java.io.IOException;
import java.util.Locale;
import java.util.Objects;

public final class TaskService {
    private final TaskRepository repository;

    public TaskService(TaskRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public String save(String id, String message) throws IOException {
        String normalized = Objects.requireNonNull(message)
            .trim()
            .toUpperCase(Locale.ROOT);
        repository.save(id, normalized);
        return normalized;
    }

    public String load(String id) throws IOException {
        return repository.load(id);
    }
}
```

The service handles text normalization, while the repository handles I/O. The collaboration between these two components is what the integration test observes.

### 6.7. `Main.java` — Direct Java 17 Program

**`src/main/java/demo/Main.java`:**

```java
package demo;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("task-lab-");
        try {
            TaskService service =
                new TaskService(new FileTaskRepository(root));

            service.save("demo1", " hello ");
            System.out.println("APP_OK:" + service.load("demo1"));
        } finally {
            Files.deleteIfExists(root.resolve("demo1.txt"));
            Files.deleteIfExists(root);
        }
    }
}
```

Running `./gradlew -q run` (when the toolchain works) prints exactly:

```text
APP_OK:HELLO
```

The program creates a temporary directory, saves and reads back the file, and cleans up the two known files/directories. This is a minimal learning example; production systems need cleanup policies covering multiple files, open-file errors, or concurrent writes.

### 6.8. `TaskServiceTest.java` — Unit Test with Fake

**`src/test/java/demo/TaskServiceTest.java`:**

```java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;

public class TaskServiceTest {
    @Test
    void normalizesWithoutTouchingDisk() throws IOException {
        Map<String, String> values = new HashMap<>();

        TaskRepository fake = new TaskRepository() {
            @Override
            public void save(String id, String content) {
                values.put(id, content);
            }

            @Override
            public String load(String id) {
                return values.get(id);
            }
        };

        TaskService service = new TaskService(fake);

        assertEquals("HELLO", service.save("unit1", " hello "));
        assertEquals("HELLO", service.load("unit1"));

        System.out.println("UNIT_OK");
    }
}
```

This test does not touch the filesystem because the fake repository stores data only in a `Map`. It verifies normalization logic and collaboration at the interface level, without checking whether the real adapter writes and reads files accurately.

### 6.9. `TaskServiceIntegrationTest.java` — Real Integration Test

**`src/integrationTest/java/demo/TaskServiceIntegrationTest.java`:**

```java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

public class TaskServiceIntegrationTest {
    @TempDir
    Path tempDirectory;

    @Test
    void persistsAcrossRepositoryInstances() throws IOException {
        TaskService first =
            new TaskService(new FileTaskRepository(tempDirectory));

        assertEquals("HELLO", first.save("it1", " hello "));

        Path persistedFile = tempDirectory.resolve("it1.txt");
        assertTrue(Files.exists(persistedFile));
        assertEquals(
            "HELLO",
            Files.readString(persistedFile, StandardCharsets.UTF_8)
        );

        // Create a new instance to verify the data was actually persisted.
        TaskService restarted =
            new TaskService(new FileTaskRepository(tempDirectory));

        assertEquals("HELLO", restarted.load("it1"));

        System.out.println("INTEGRATION_OK");
    }
}
```

JUnit Jupiter's `@TempDir` creates a temporary directory for the test. The test goes through the service, invokes the real `FileTaskRepository`, verifies file existence and content, and then constructs a new repository instance to read it back. This is a **component-to-filesystem integration test**, not a unit test using fakes.

Never hardcode a shared path like `/tmp/integration-test` for all tests: `@TempDir` reduces collisions between test cases and parallel executions. If tests rely on external resources (databases/containers), add lifecycle and cleanup mechanisms as needed.

## 7. Groovy DSL Version for the Lab in Section 6

The Java files **do not change**. Replace `settings.gradle.kts` with `settings.gradle`:

```groovy
rootProject.name = 'gradle-integration-lab'
```

Replace the entire `build.gradle.kts` with **`build.gradle`**:

```groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.Main'
}

testing {
    suites {
        test {
            useJUnitJupiter('5.11.4')

            targets {
                all {
                    testTask.configure {
                        testLogging {
                            events 'passed', 'failed', 'skipped'
                            showStandardStreams = true
                        }
                    }
                }
            }
        }

        integrationTest(JvmTestSuite) {
            useJUnitJupiter('5.11.4')

            dependencies {
                implementation project()
            }

            targets {
                all {
                    testTask.configure {
                        group = 'verification'
                        description = 'Runs filesystem integration tests'
                        shouldRunAfter tasks.named('test')

                        testLogging {
                            events 'passed', 'failed', 'skipped'
                            showStandardStreams = true
                        }
                    }
                }
            }
        }
    }
}

tasks.named('check') {
    dependsOn testing.suites.integrationTest
}
```

Syntactic differences:

- Kotlin uses `register<JvmTestSuite>("integrationTest")`; Groovy uses `integrationTest(JvmTestSuite)`.
- Kotlin uses `implementation(project())` inside the suite; Groovy uses `implementation project()`.
- Kotlin calls `languageVersion.set(...)`; Groovy typically assigns `languageVersion = ...`.
- Both apply the same JVM Test Suite concepts; unit/integration test results are identical when run in an environment with JUnit and JDK 17.

Do not keep two competing build scripts with the same role and guess which file Gradle will pick; use one clear DSL for the exercise.

## 8. Running the Lab and Understanding the Output

From the root containing the Gradle Wrapper:

```bash
./gradlew --version
./gradlew tasks --group verification
./gradlew -q run
./gradlew test
./gradlew integrationTest
./gradlew check
./gradlew build
```

On Windows, use `gradlew.bat` (PowerShell: `.\gradlew.bat`). If a new repository does not have a Wrapper yet but Gradle is installed locally, generate one with `gradle wrapper` before running the commands above.

### 8.1. Reliable Outputs

- `./gradlew -q run`: the Java program prints **`APP_OK:HELLO`**.
- `./gradlew test`: runs tests in `src/test/java`; with the test logging configuration above, captured test stdout contains **`UNIT_OK`**.
- `./gradlew integrationTest`: runs tests in `src/integrationTest/java`; captured test stdout contains **`INTEGRATION_OK`**.
- `./gradlew check`: runs `check`'s verification dependencies, including unit tests and integration tests because we declared `dependsOn`.
- `./gradlew build`: runs `assemble` and `check` (and their subtasks), thus including integration tests in this configuration.

**Do not claim the entire terminal stdout is fixed:** Gradle may add task paths, `UP-TO-DATE` statuses, download logs, test class/method labels, or report links depending on version, cache, and log level. The strings `APP_OK:HELLO`, `UNIT_OK`, and `INTEGRATION_OK` are lines printed by Java code when tests actually execute, not the entire Gradle log.

### 8.2. Inspecting the Task Graph Without Running Tests

```bash
./gradlew check --dry-run
./gradlew integrationTest --dry-run
```

`--dry-run` lists the tasks planned to run without executing them. In the output of `check --dry-run`, both `test` and `integrationTest` should appear if wired properly. However, **dry-run does not prove assertions pass**, that environments are sufficiently provisioned, or that DBs/services are reachable; you must still run real integration tests.

### 8.3. Running a Single Test Class or Method

```bash
./gradlew integrationTest --tests "demo.TaskServiceIntegrationTest"
./gradlew integrationTest --tests "demo.TaskServiceIntegrationTest.persistsAcrossRepositoryInstances"
```

`--tests` filters a specific `Test` task. `./gradlew test --tests ...` will not find integration tests located in a different source set unless someone altered the task/test class structure away from this lab.

### 8.4. Separate Reports

Typically, HTML/XML reports for the two tasks reside at:

```text
build/reports/tests/test/index.html
build/reports/tests/integrationTest/index.html

build/test-results/test/
build/test-results/integrationTest/
```

Paths can be overridden via report configurations or vary by Gradle version. Do not assume `integrationTest` reports are automatically merged into the `test` report; if you need coverage or report aggregation, configure it separately.

## 9. Approach B — Manually Creating a SourceSet + Test Task (Without JVM Test Suite DSL)

If an organization prefers not to use the still-incubating `JvmTestSuite` API, you can use Java source sets and a custom `Test` task. This is a **full replacement for the build file in Sections 6/7**, not snippets to paste alongside it in the same build.

Keep the same Java files and the same `src/main/java`, `src/test/java`, and `src/integrationTest/java` layout from the lab. Only replace the Gradle build script.

### 9.1. Complete Kotlin DSL Version

**`build.gradle.kts`:**

```kotlin
plugins {
    id("application")
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

// Step 1: create a separate source set (and corresponding configurations).
val integrationTestSourceSet = sourceSets.create("integrationTest") {
    compileClasspath += sourceSets["main"].output
    runtimeClasspath += sourceSets["main"].output
}

// Step 2: inherit production dependencies when actually needed.
configurations[integrationTestSourceSet.implementationConfigurationName]
    .extendsFrom(configurations["implementation"])

configurations[integrationTestSourceSet.runtimeOnlyConfigurationName]
    .extendsFrom(configurations["runtimeOnly"])

// Step 3: declare JUnit Jupiter and Platform Launcher.
// Do not rely on dependencies that Gradle test workers used to leak.
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")

    add(
        integrationTestSourceSet.implementationConfigurationName,
        "org.junit.jupiter:junit-jupiter:5.11.4"
    )
    add(
        integrationTestSourceSet.runtimeOnlyConfigurationName,
        "org.junit.platform:junit-platform-launcher:1.11.4"
    )
}

// Step 4: select JUnit Platform for the unit test task.
tasks.named<Test>("test") {
    useJUnitPlatform()
    testLogging {
        events("passed", "failed", "skipped")
        showStandardStreams = true
    }
}

// Step 5: create the actual Test task for the integration source set.
val integrationTestTask = tasks.register<Test>("integrationTest") {
    group = "verification"
    description = "Runs integration tests"

    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath
    useJUnitPlatform()

    shouldRunAfter(tasks.named("test"))

    testLogging {
        events("passed", "failed", "skipped")
        showStandardStreams = true
    }
}

// Step 6: wire into the lifecycle intentionally.
tasks.named("check") {
    dependsOn(integrationTestTask)
}
```

**Differences from JVM Test Suite:**

- `sourceSets.create("integrationTest")` creates the source set, related configurations, and compile tasks, **without automatically creating a test-execution task**. Step 5 is mandatory.
- `compileClasspath += sourceSets["main"].output` and `runtimeClasspath += sourceSets["main"].output` allow tests to call production classes and resources.
- `extendsFrom(configurations["implementation"])` and `extendsFrom(configurations["runtimeOnly"])` propagate production dependency declarations onto the test classpath according to the chosen policy.
- `testImplementation` and `integrationTestImplementation` are **different buckets**; here each receives JUnit separately rather than inheriting all unit test dependencies by default.
- `testRuntimeOnly` and `integrationTestRuntimeOnly` add `junit-platform-launcher` so Gradle 9+ does not depend on legacy classpath injection.
- `useJUnitPlatform()` selects execution framework for each `Test` task; it **does not automatically fetch JUnit libraries**, which is why Step 3 is required.
- `testClassesDirs` is the directory of compiled test classes, distinct from `classpath` which is the full runtime classpath for the test worker.
- `dependsOn(integrationTestTask)` ensures `check` runs the custom task when policy requires it.

### 9.2. Equivalent Groovy DSL Version

**`build.gradle` — replaces the Kotlin script in Section 9.1:**

```groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.Main'
}

def integrationTestSourceSet = sourceSets.create('integrationTest') {
    compileClasspath += sourceSets.main.output
    runtimeClasspath += sourceSets.main.output
}

configurations[integrationTestSourceSet.implementationConfigurationName]
    .extendsFrom(configurations.implementation)

configurations[integrationTestSourceSet.runtimeOnlyConfigurationName]
    .extendsFrom(configurations.runtimeOnly)

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'

    add(
        integrationTestSourceSet.implementationConfigurationName,
        'org.junit.jupiter:junit-jupiter:5.11.4'
    )
    add(
        integrationTestSourceSet.runtimeOnlyConfigurationName,
        'org.junit.platform:junit-platform-launcher:1.11.4'
    )
}

tasks.named('test', Test) {
    useJUnitPlatform()
    testLogging {
        events 'passed', 'failed', 'skipped'
        showStandardStreams = true
    }
}

def integrationTestTask = tasks.register('integrationTest', Test) {
    group = 'verification'
    description = 'Runs integration tests'

    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath
    useJUnitPlatform()

    shouldRunAfter tasks.named('test')

    testLogging {
        events 'passed', 'failed', 'skipped'
        showStandardStreams = true
    }
}

tasks.named('check') {
    dependsOn integrationTestTask
}
```

Groovy's `settings.gradle` contains:

```groovy
rootProject.name = 'gradle-integration-lab'
```

Both versions in Section 9 create an `integrationTest` task running the same Java tests, with explicit framework/runtime classpaths and `check` explicitly wired. **Pick one approach** (suite DSL or manual `sourceSet`); do not create both with the same name in one project.

### 9.3. Why Shouldn't You Inherit the Entire Unit Test Configuration?

You may encounter:

```kotlin
// Only when integration tests genuinely share the exact same dependency set:
configurations["integrationTestImplementation"]
    .extendsFrom(configurations["testImplementation"])
```

This is convenient, yet it pulls in every library meant solely for unit tests, such as Mockito, JUnit 4 Vintage, or unnecessary mocking tools. Large projects should keep `integrationTestImplementation` independent and share dependency groups only with clear justification.

Conversely, failing to inherit production outputs/dependencies when tests call production code directly causes `cannot find symbol` or `ClassNotFoundException`. Choose the classpath based on how tests actually interact with the application: calling classes directly differs from sending HTTP requests to a separate process.

## 10. What Does “Intentionally Attaching to the Lifecycle” Mean?

One team may want to **always run integration tests on `check`/`build`**. Another team may want to **run them only in a separate CI stage**, because integration tests need Docker/databases or take 10 minutes.

This is a **task graph decision**, not a rigid Gradle rule.

### 10.1. Policy A — `check` Always Runs Integration Tests

The policy already used in the lab:

**Kotlin:**

```kotlin
tasks.named("check") {
    dependsOn(testing.suites.named("integrationTest"))
}
```

**Groovy:**

```groovy
tasks.named('check') {
    dependsOn testing.suites.integrationTest
}
```

Commands:

```bash
./gradlew check
./gradlew build
```

will include `integrationTest` in the graph. In the Java plugin, `build` typically depends on `check`; if the build skips tests via `-x`, `--continue`, or an up-to-date task, interpret results according to the actual command run.

**Do not add the reverse `test.dependsOn(integrationTest)`** if you want fast unit tests to stay independent: it causes `./gradlew test` to inadvertently run integration tests and defeats the purpose of tiering.

### 10.2. Policy B — Run Only When Requested by CI

With JVM Test Suite, **remove** the `tasks.named("check") { dependsOn(...) }` block at the end of the lab and replace it with a conditional block:

**Kotlin:**

```kotlin
val withIntegrationTests = providers.gradleProperty("withIntegrationTests")
    .map { it.toBoolean() }
    .getOrElse(false)

tasks.named("check") {
    if (withIntegrationTests) {
        dependsOn(testing.suites.named("integrationTest"))
    }
}
```

**Groovy:**

```groovy
def withIntegrationTests = providers.gradleProperty('withIntegrationTests')
    .map { it.toBoolean() }
    .getOrElse(false)

tasks.named('check') {
    if (withIntegrationTests) {
        dependsOn testing.suites.integrationTest
    }
}
```

Two usage patterns:

```bash
# Only the verification tasks attached to check by default:
./gradlew check

# Intentionally include integration tests:
./gradlew check -PwithIntegrationTests=true

# Always runnable directly, even without the property enabled:
./gradlew integrationTest
```

**This is a replacement for the lifecycle block**; do not copy both. If an unconditional `dependsOn` remains elsewhere, the property will be unable to disable integration tests.

With the manual `SourceSet` approach, simply replace `dependsOn(testing.suites.named("integrationTest"))` with `dependsOn(integrationTestTask)`; the property logic is identical.

**Warning:** do not use `onlyIf { providers.gradleProperty("...")... }` to silently skip integration tests when `check` is supposed to be a mandatory gate. CI may report green without actually running tests. It is better to express policy explicitly through the task graph or CI stages and verify that test reports exist.

### 10.3. Policy C — CI Separates Two Explicit Jobs

Example of an intentional schedule:

```text
Job 1 — unit + compile (fast):
    ./gradlew clean test

Job 2 — integration (after Job 1, with environment):
    ./gradlew integrationTest

Job 3 — package/release:
    ./gradlew assemble
    runs only when all mandatory gates PASS
```

This is a **CI flow illustration**, not YAML for a specific CI system. Gradle does not force Job 2 to run after Job 1: the **CI pipeline** must define dependencies between jobs/stages. If integration tests are a release requirement, configure stage/job failures to **block publish/deploy**, even if `integrationTest` is not wired into `check`.

## 11. Interpreting `dependsOn`, `shouldRunAfter`, and `mustRunAfter` Accurately

### 11.1. `dependsOn` — Prerequisite Relation

```kotlin
tasks.named("check") {
    dependsOn(tasks.named("integrationTest"))
}
```

`check` requires `integrationTest` to run before `check` completes (unless skipped/disabled/excluded or affected by other command policies). However, this line **does not prescribe** whether `integrationTest` runs before or after `test`; both are dependencies of `check`.

In the suite DSL, you can depend directly on `testing.suites.named("integrationTest")` as shown in official docs: Gradle brings all matching targets of the suite into the task graph.

### 11.2. `shouldRunAfter` — Soft Ordering

```kotlin
tasks.named("integrationTest") {
    shouldRunAfter(tasks.named("test"))
}
```

This helps when the integration suite is expensive and you want unit tests to fail fast. However:

- It does not add `test` to the graph when running `integrationTest` alone.
- It does not replace `check.dependsOn(integrationTest)`.
- Gradle may still apply other task ordering constraints; do not use it as a synchronization mechanism for correctness over databases or shared mutable state.
- With multi-module projects or parallel execution, evaluate real isolation and dependencies between task outputs/environments.

### 11.3. `mustRunAfter` — Hard Ordering When Both Are Selected

```kotlin
tasks.named("integrationTest") {
    mustRunAfter(tasks.named("test"))
}
```

This is a stronger ordering requirement; it **still does not pull `test` into the graph**. Use it only when there is a technical necessity to guarantee order between two tasks whenever both are selected. If two test groups share state so tightly that serial execution is mandatory, also review test independence, because ordering alone does not fully resolve data contention across test processes.

### 11.4. `finalizedBy` — For Cleanup, Not for Verification Dependencies

When starting a service/container for integration tests, a cleanup task may be needed after tests finish. `finalizedBy(...)` binds a finalizer, though it does not mean Gradle automatically knows how to wait for service readiness or clean up every external environment.

Illustrative example:

```kotlin
val cleanupSandbox = tasks.register("cleanupSandbox") {
    doLast {
        println("Sandbox cleanup completed")
    }
}

tasks.named("integrationTest") {
    finalizedBy(cleanupSandbox)
}
```

This snippet only illustrates a finalizer and a log message; it **does not actually clean up a database or container**. In real environments, cleanup must be programmed idempotently, run even when tests fail, and never delete resources not owned by the test.

## 12. Organizing Dependencies and Test Fixtures

### 12.1. Test Suite Dependencies Are a Separate Scope

In the JVM Test Suite DSL:

```kotlin
testing {
    suites {
        register<JvmTestSuite>("integrationTest") {
            useJUnitJupiter("5.11.4")
            dependencies {
                implementation(project())
                implementation("org.assertj:assertj-core:3.27.3")
                runtimeOnly("org.slf4j:slf4j-simple:2.0.17")
            }
        }
    }
}
```

This is an extended example independent of the main lab (the artifacts must exist and be served by a repository). `implementation(project())` brings the production component into the suite; AssertJ is scoped only to integration test assertions; the SLF4J binding is needed at runtime only when the project or framework actually uses SLF4J.

**Do not confuse `dependencies { implementation(...) }` inside a suite with top-level `dependencies`**: the suite DSL maps to `integrationTestImplementation`, `integrationTestRuntimeOnly`, etc., whereas top-level `implementation` belongs to production code.

### 12.2. Java Test Fixtures Plugin to Share Helpers Properly

When unit and integration tests need shared test data builders or fake dependencies, consider the `java-test-fixtures` plugin and the `src/testFixtures/java` source set. With an integration suite:

```kotlin
plugins {
    id("java-test-fixtures")
}

testing {
    suites {
        register<JvmTestSuite>("integrationTest") {
            useJUnitJupiter("5.11.4")
            dependencies {
                implementation(project())
                implementation(testFixtures(project()))
            }
        }
    }
}
```

This is a **separate illustrative pattern**; it must be used in a project with the Java plugin and test fixture sources. Not every unit-test helper should become a dependency of integration tests; prefer stable fixtures separated from unsafe shared state/data.

If a consumer pulls fixtures from another project, the syntax can be `testFixtures(project(":shared-test-support"))` when the producer exposes a matching fixtures variant.

### 12.3. Do Not Blindly Pull `testImplementation` into `integrationTest`

An older source-set build might configure:

```kotlin
configurations["integrationTestImplementation"]
    .extendsFrom(configurations["testImplementation"])
```

This shares dependencies, yet also pulls in MockK/Mockito, the Vintage engine, and unit-test-only libraries. Inherit only if that is an intentional strategy. With JVM Test Suite, declaring frameworks and dependencies per suite is usually easier to maintain.

## 13. Configuring the Test Task: Timeouts, Heap, Forks, Logging, and Filters

Integration tests may consume more RAM, require extra flags, or need to avoid parallel runs. With the JVM Test Suite DSL:

```kotlin
testing {
    suites {
        named<JvmTestSuite>("integrationTest") {
            targets {
                all {
                    testTask.configure {
                        maxHeapSize = "512m"
                        maxParallelForks = 1

                        testLogging {
                            events("failed", "skipped", "passed")
                            showStandardStreams = true
                            exceptionFormat =
                                org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL
                        }

                        // Use only if the integration test needs this property:
                        systemProperty("app.test.profile", "integration")
                    }
                }
            }
        }
    }
}
```

This is an **additional configuration snippet** for the suite already defined in the lab, not an instruction to register the suite a second time. When copying, place the `targets` section into the existing suite or configure it with `named<JvmTestSuite>` rather than creating a duplicate registration.

- `maxParallelForks = 1` caps the number of JVM test workers **within one `Test` task**; it does not automatically serialize tasks across subprojects.
- `maxHeapSize` sets the JVM heap for test workers, not the Gradle Daemon.
- `systemProperty` passes configuration into the test process; avoid leaking secrets into logs.
- JUnit Platform tags can be filtered via `useJUnitPlatform { includeTags("integration") }` on the task if the team uses `@Tag`, though **do not use tags as a replacement for a source set** when separate dependencies or environments are needed.
- `--tests` filters test classes/methods on that exact task, handy for debugging.

### 13.1. Using JUnit `@Tag` When Tiering Within the Same Source Set

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class TaggedIntegrationTest {
    @Test
    void example() {
        // Real project test logic goes here.
    }
}
```

This is a **non-standalone Java snippet** (missing package and project JUnit setup) used to explain tags. When using JUnit `@Tag("integration")`, the task must be configured with a matching filter if you want to run only that tag. Simply adding `@Tag` does not make Gradle create an `integrationTest` task, nor does it configure classpaths or environments.

## 14. Integration Tests with Databases, HTTP Services, or Containers

The filesystem lab is an integration test with a simple environment. When moving to real components such as PostgreSQL, Redis, Kafka, or HTTP services, determine:

1. **Who prepares the resource?** CI service container, Testcontainers, a setup task, or a pre-provisioned environment?
2. **When is the resource considered ready?** Use health checks/readiness conditions, not fixed sleeps.
3. **Who owns the data?** Each test uses its own schema/database/namespace, or explicit rollback/reset.
4. **Who cleans up on failure?** JUnit extension, `try/finally`, Testcontainers lifecycle, or CI teardown.
5. **How are secrets supplied?** Environment/CI secret store; never commit credentials.
6. **Can tests run in parallel?** Avoid hardcoded ports and shared mutable state.
7. **Is a failure a product bug or an environment failure?** Reports/logs should distinguish connection refused or service unhealthy from assertion failures.

Example of passing a JDBC URL via a system property to the test process:

```kotlin
tasks.named<Test>("integrationTest") {
    systemProperty(
        "it.jdbc.url",
        providers.gradleProperty("integrationJdbcUrl").orNull ?: ""
    )
}
```

This is a **configuration-control snippet**, not a standalone runnable JDBC test; you need a driver, DB, and concrete code/credentials. Do not treat an empty string as a valid database URL; test setup should fail with a clear message if configuration is missing, or CI should only run the suite when the environment is provisioned.

**Prefer tests owning their dependency lifecycle** when feasible; if using a shared CI environment, enforce data boundaries and data-protection policies. Never run destructive integration tests against a production database.

## 15. Gradle Build Cache, Up-to-Date, `--rerun-tasks`, and Test Reports

`Test` tasks have inputs and outputs tracked by Gradle. Depending on configuration, if inputs are unchanged and results remain valid, Gradle can mark the task `UP-TO-DATE` or reuse the build cache instead of re-running tests.

Keep this in mind when integration tests depend on state **outside Gradle** such as a running database: task inputs do not necessarily reflect the full external service state.

- When debugging an integration test that must re-run, use `./gradlew integrationTest --rerun-tasks` if appropriate. It can cause dependency tasks to re-run as well; weigh the cost.
- When test environments change without Gradle noticing in inputs, declare task inputs or manage cacheability/up-to-date behavior appropriately.
- Do not disable caching for every test task because of one special integration suite; scope it to the suite that needs it.
- Reports for `test` and `integrationTest` are separate; CI can collect both XML sets under `build/test-results/...`.
- If code coverage is required, JaCoCo must be configured for custom test tasks/suites. `jacocoTestReport` does not automatically cover `integrationTest`.
- When tests fail, inspect XML/HTML reports, stack traces, and captured stdout. Console logs hold only partial information.

## 16. Selecting the Java Runtime and Testing Across Multiple JDKs

With the Java plugin configured for toolchain 17, the built-in `test` and supported custom/suite test tasks normally use the Java 17 launcher. To run integration tests on Java 21, override the launcher on the suite target alone:

```kotlin
testing {
    suites {
        named<JvmTestSuite>("integrationTest") {
            targets {
                all {
                    testTask.configure {
                        javaLauncher.set(
                            javaToolchains.launcherFor {
                                languageVersion.set(JavaLanguageVersion.of(21))
                            }
                        )
                    }
                }
            }
        }
    }
}
```

This only changes the **JVM running the tests**, not the compiled bytecode. Ensure JDK 21 exists or a toolchain resolver is configured. If code is compiled to Java 21 bytecode, you cannot downgrade the test launcher to Java 17 and expect it to run.

A custom test suite can have multiple targets running on different JVM versions when a compatibility matrix is the goal. However, each target has its own environment/resources and the Gradle plugin version must support that API.

## 17. Integrating into Multi-Project Builds

With `:api`, `:service`, and `:app`, not every module necessarily needs integration tests. For example:

- `:api` contains only DTOs: unit tests may suffice.
- `:service` contains repository adapters: needs integration tests with DB/filesystem.
- `:app` exposes HTTP endpoints: may need server integration tests.

When running:

```bash
./gradlew :service:integrationTest
./gradlew :service:check
./gradlew check
```

- `:service:integrationTest` runs the exact task of `service` (if defined by that module).
- `:service:check` runs only the verification dependencies of the `service` module.
- `./gradlew check` at the root can select matching task names across multiple projects; behavior depends on build structure and task selection. Do not treat it as an ambiguous CI contract when you need to target an exact subset of modules.

If multiple modules share the same policies, use a **convention plugin** to register the test suite and wire the lifecycle instead of copy-pasting complex `subprojects { ... }` blocks. However, the convention should apply only to projects with a JVM plugin and appropriate test environment; do not force Android or native modules to receive `JvmTestSuite` unconditionally.

### 17.1. Separating Gradle Plugin Integration Testing

If a project develops a **Gradle plugin**, functional integration tests for the plugin usually use **Gradle TestKit** and `GradleRunner`. When creating a separate functional source set/suite, add `gradleTestKit()` and configure the plugin classpath via `java-gradle-plugin`/`gradlePlugin.testSourceSets(...)` as appropriate.

Do not copy a TestKit configuration verbatim into a Java web service: TestKit tests build/plugin behavior, not HTTP/database business logic.

## 18. Troubleshooting: Green Build Yet Integration Tests Did Not Run

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `./gradlew check` runs only unit tests | `integrationTest` is not wired into `check`. | Add `check.dependsOn(...)` or have CI invoke the suite directly. |
| `./gradlew test` does not run integration tests | Intentional suite separation; `test` runs only the `test` source set. | Use `integrationTest` or `check` per policy; not an error. |
| `shouldRunAfter(test)` set, yet `integrationTest` missing from graph | Ordering does not add dependencies. | Use `dependsOn` on the lifecycle or invoke the task directly. |
| `mustRunAfter` set, yet the other test task does not run | `mustRunAfter` applies only when both tasks are selected. | Use `dependsOn` if the task must enter the graph. |
| `Task 'integrationTest' not found` | Suite/task not registered, different name, or wrong project. | Check `tasks --all`, plugins, and `src/integrationTest`/task registration. |
| `Cannot add a task with name 'integrationTest'` | Used JVM Test Suite and also manually registered a task with the same name. | Choose one model; never define both. |
| `cannot find symbol TaskService` when compiling integration tests | Suite missing `implementation(project())` or manual source set lacks main output. | Add project dependency or wire `compileClasspath` properly. |
| `NoClassDefFoundError` at test runtime | Missing runtime dependency/project output. | Inspect `integrationTestRuntimeClasspath`, `runtimeOnly`, and `Test` task classpath. |
| JUnit `@Test` not discovered | Framework not selected or missing JUnit Platform/engine/launcher. | Suite: `useJUnitJupiter`; manual task: dependencies + `useJUnitPlatform`. |
| `No tests found for given includes` | Wrong `--tests` package/class/method filter or wrong task selected. | Verify fully qualified class name and target task. |
| Tests pass locally, fail in CI | CI lacks filesystem permissions, DB, Docker, JDK, or network. | Standardize environment and check readiness/permissions. |
| Tests hang or run slowly | External resource not ready, overly long connection timeout, shared locks. | Add reasonable timeouts/readiness, isolation, logs, and limit parallelism if needed. |
| Parallel integration tests corrupt data | Tests share hardcoded DB/schema/port/file. | Give each test its own resource/namespace or use managed resource locks. |
| `INTEGRATION_OK` missing in terminal | `testLogging` does not show stdout, task is `UP-TO-DATE`, or didn't run. | Enable `showStandardStreams`, check reports, use rerun if needed. |
| `build` takes unexpectedly long | `check` is wired to resource-heavy integration tests. | Choose opt-in policy or separate CI stage, and document it. |
| `No matching toolchains found` | JDK 17 not found or provisioned. | Check `javaToolchains` and toolchain resolver/CI image. |
| Suite has a different JUnit version than unit tests | Different framework versions or dependency/constraint conflict. | Pin versions intentionally and use `dependencyInsight`. |
| `jacocoTestReport` lacks integration test coverage | Report task is wired only to unit `test`. | Configure custom/aggregated reports per JaCoCo Gradle docs. |
| Tests pass due to silent skipping | `onlyIf`/`enabled=false`, `-x integrationTest`, or env flag. | Verify task graph, reports, and CI gate, not just exit code. |

### 18.1. Systematic Investigation Commands

```bash
# Inspect plugins/tasks and lifecycle graph:
./gradlew tasks --all
./gradlew check --dry-run

# Inspect classpaths of both test scopes:
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencies --configuration integrationTestRuntimeClasspath

# Run the exact test suite and diagnose in detail:
./gradlew integrationTest --tests "demo.TaskServiceIntegrationTest"
./gradlew integrationTest --info
./gradlew integrationTest --stacktrace

# Inspect JVMs and versions:
./gradlew --version
./gradlew -q javaToolchains
```

When a wrong test dependency version is resolved, `dependencies`/`dependencyInsight` reports reveal which module was chosen. Remember that `--dry-run` only verifies task selection and never replaces real execution.

### 18.2. Strategy When Unit PASSES but Integration FAILS

Classify the root cause:

1. **Classpath/compilation**: tests cannot see production classes or JUnit.
2. **Test discovery**: incorrect classes/methods/packages/filters.
3. **Environment**: incorrect database/port/credentials/permissions.
4. **Functional behavior**: assertion failure, wrong persisted/read data, API contract drift.
5. **Isolation**: tests interfere with one another or depend on pre-existing data.
6. **Lifecycle graph**: the task did not actually run or ran in the wrong module.

Once classified, fix the right layer; do not add `--ignore-failures` or `ignoreFailures = true` just to turn CI green when integration tests are a mandatory quality gate.

## 19. Extension Exercises

1. **Keep tests independent:** run `./gradlew test` and verify `integrationTest` is not in the task graph. Explain why `shouldRunAfter` does not make it run.
2. **Enable lifecycle:** run `./gradlew check --dry-run`, verify both unit and integration tasks appear, then run `check` for real.
3. **Break a dependency intentionally:** remove `implementation(project())` from the custom suite and compile integration tests. Predict the missing `TaskService` compile error; restore the dependency after observing it.
4. **Test isolation:** add another integration test with its own `@TempDir`; run `integrationTest` multiple times to verify it does not depend on state from prior runs.
5. **Try CI policy:** switch from unconditional `check.dependsOn` to `-PwithIntegrationTests=true` opt-in and compare task graphs in both modes.
6. **Switch Gradle DSL:** replace Kotlin with the provided Groovy build script without modifying Java sources, and compare executed test counts.
7. **Use Java 21 for tests:** configure the suite's `javaLauncher` and verify Java 17 class files still run on JVM 21; if JDK 21 is not installed, resolve the toolchain rather than skipping validation.
8. **Add a DB adapter:** write a test using Testcontainers and a real database; ensure resource readiness, cleanup, and CI policy before wiring into `check`.
9. **Add coverage reporting:** configure JaCoCo to collect both unit and integration test data, comparing separate coverage before deciding to merge.
10. **Verify build reproducibility:** use the Gradle Wrapper, pin dependency versions, run integration tests in clean CI, and compare results against local runs.

## 20. Quick Reference Table

| Question | Answer |
| --- | --- |
| Which folder for integration tests? | `src/integrationTest/java` and `src/integrationTest/resources` by source set/suite. |
| Modern API? | `testing.suites.register<JvmTestSuite>("integrationTest")` (Kotlin), `integrationTest(JvmTestSuite)` (Groovy). |
| Is JVM Test Suite completely stable? | Gradle still marks it **incubating**; check your Wrapper and compatibility. |
| Does a suite see production code automatically? | Not for custom suites; add `dependencies { implementation(project()) }`. |
| Does a suite pick JUnit Jupiter automatically? | Custom suites usually default to Jupiter; explicit `useJUnitJupiter("version")` keeps versions consistent. Built-in `test` should select a framework explicitly. |
| Does a suite run with `check` automatically? | **No**; add `tasks.named("check") { dependsOn(...) }` if desired. |
| Want to run only integration tests? | `./gradlew integrationTest`. |
| Want to run both unit and integration via lifecycle? | `./gradlew check` or `build` once wired. |
| Want unit tests to run before integration tests when both are selected? | `integrationTest.shouldRunAfter(test)`. |
| Does `shouldRunAfter` force unit tests to run? | No; it is only a soft ordering rule. |
| Want an opt-in CI policy? | Do not wire unconditionally; use a property or a separate CI stage with a clear gate. |
| Don't want the JVM Test Suite DSL? | Create a `SourceSet` + configurations + `Test` task manually. |
| Selecting JUnit in a custom `Test` task? | `useJUnitPlatform()` + test dependencies + launcher/engine. |
| Selecting a single test? | `integrationTest --tests "package.Class.method"`. |
| Check whether the lifecycle includes `integrationTest`? | `./gradlew check --dry-run`. |
| Inspect results? | `build/reports/tests/integrationTest/` and `build/test-results/integrationTest/`. |
| What if CI lacks Docker/DB? | Use a filesystem test for labs, or provision the service explicitly; never skip silently. |

**Conclusion:** Creating a separate source set or test suite **is not enough** to integrate integration tests into a quality assurance workflow. You need **correct dependencies, a real `Test` task, controlled environments, and explicit task graph decisions**. For modern Java projects, JVM Test Suite provides a convenient DSL that configures frameworks and targets automatically; for builds requiring more stable APIs or manual control, use `SourceSet + Test`. `dependsOn` decides which tasks run; `shouldRunAfter` only helps with ordering; and CI determines at which stage integration tests act as a mandatory gate.

### Official Documentation for Cross-Reference

- [Gradle — JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): suites, dependencies, targets, `implementation(project())`, and `check.dependsOn` examples.
- [Gradle — Testing in Java and JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): manual `SourceSet + Test`, JUnit Platform, reports, integration tests.
- [Gradle — Best Practices for Testing](https://docs.gradle.org/current/userguide/best_practices_testing.html): separating test types, TestKit, and configuring test suites.
- [Gradle — Test Task DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html): `testClassesDirs`, `classpath`, logging, filters, heap/forks.
- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html): `dependsOn`, `mustRunAfter`, `shouldRunAfter`, `finalizedBy`, `onlyIf`, and the task graph.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): source sets, configurations, `test`/`check`/`build` lifecycle.
- [Gradle — JaCoCo Plugin](https://docs.gradle.org/current/userguide/jacoco_plugin.html): coverage across different `Test` tasks.
- [Gradle — Java Test Fixtures Plugin](https://docs.gradle.org/current/userguide/java_testing.html#sec:java_test_fixtures): reusing test fixtures across suites/projects.