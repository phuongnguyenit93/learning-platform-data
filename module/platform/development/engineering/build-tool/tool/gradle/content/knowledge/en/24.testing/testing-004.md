# Distinguishing a Separate Test Source Set from JVM Test Suite in Gradle

## Lesson Objectives

A Java project may contain fast **unit tests** in **src/test/java**, while also needing **integration tests** that interact with multiple components, databases, HTTP, or the filesystem. These two groups need to run separately and may use different libraries, resources, JVMs, environment configurations, and CI policies.

In Gradle, there are two approaches for organizing additional testing:

1. **Creating a separate SourceSet and registering a Test task manually**: explicitly configuring source directories, compile/runtime classpaths, dependencies/framework, the `Test` task, reports, and lifecycle.
2. **Using the JVM Test Suite plugin**: declaring a **JvmTestSuite** inside **testing.suites**; Gradle manages the `SourceSet`, dependency configurations, framework, and one or more test targets, each with a `Test` task.

**JVM Test Suite is not a new testing framework** and does not replace `SourceSet`. It is a higher-level abstraction **built on top of `SourceSet` and `Test` tasks**. Both approaches can run JUnit Jupiter or TestNG when declared properly.

After studying this lesson, you will be able to:
- Distinguish **SourceSet**, **Test**, **JvmTestSuite**, **Target**, and the **testing extension**.
- Predict which tasks and configurations are generated automatically and which must be declared manually.
- Understand why a manual source set needs **sourceSets.main.output** and dependencies, while an additional suite needs **implementation project()** to access production code.
- Run the same **Java 17** example using two alternative `build.gradle` files, with a unit test and an integration test that writes/reads a real file.
- Distinguish **Test.useJUnitPlatform()** from **JvmTestSuite.useJUnitJupiter()**.
- Connect **integrationTest** to **check**, and use **shouldRunAfter** appropriately.
- Create multiple suite targets for different Java runtimes without duplicating test sources.
- Diagnose **NO-SOURCE**, **no tests found**, missing test engine/launcher, classpath issues, and duplicate task names.
- Safely migrate from a manual `SourceSet` to JVM Test Suite and choose the right model.

The primary examples use **Groovy DSL**, with **Kotlin DSL** equivalents. The Gradle Wrapper must support Java 17 and JVM Test Suite (this API was introduced in Gradle 7.3 and is still marked **incubating** in current Gradle docs). The JUnit parts require access to Maven Central/a mirror or an existing cache. The snippets in sections A and B are **two alternative configurations** — never paste both into one `build.gradle`.

## 1. Mastering the Three Layers: SourceSet, Test, and JvmTestSuite

### 1.1. SourceSet: Sources, Compilation, and Classpaths

An **org.gradle.api.tasks.SourceSet** belonging to the Java plugin describes:
- **java** and **resources** source directories.
- **output** containing compiled classes and processed resources.
- **compileClasspath** for the compiler.
- **runtimeClasspath** for the JVM executing compiled code.
- Name-derived configurations such as **integrationTestImplementation**, **integrationTestRuntimeOnly**, **integrationTestCompileClasspath**, and **integrationTestRuntimeClasspath**.

Example:

~~~groovy
sourceSets {
    integrationTest {
        java.srcDirs = ['src/integrationTest/java']
        resources.srcDirs = ['src/integrationTest/resources']
    }
}
~~~

These directory names follow the convention for a source set named **integrationTest**; you can omit the two `srcDirs` lines when using the standard convention. A new `SourceSet` creates tasks such as:

~~~text
compileIntegrationTestJava
processIntegrationTestResources
integrationTestClasses
~~~

**No Test task to run those classes is automatically generated** merely by creating a `SourceSet`.

### 1.2. Test Task: Executing Tests

**org.gradle.api.tasks.testing.Test** is the task that:
- Selects directories containing test classes via **testClassesDirs**.
- Defines the runtime classpath via **classpath**.
- Selects the test framework: **useJUnitPlatform()**, **useJUnit()**, or **useTestNG()** as needed.
- Launches the JVM to run tests, configuring heap, launcher, `systemProperties`, and `environment`.
- Filters tests and writes JUnit XML and HTML reports.

Example of a standalone `Test` task (fragment, assuming the `SourceSet` already exists):

~~~groovy
tasks.register('integrationTest', Test) {
    testClassesDirs = sourceSets.integrationTest.output.classesDirs
    classpath = sourceSets.integrationTest.runtimeClasspath
    useJUnitPlatform()
}
~~~

**Registering a Test task alone also does not create a complete SourceSet**. Especially from Gradle 9 onward, a custom `Test` task is no longer attached to the built-in `test` source set by default as in older conventions: always declare `testClassesDirs` and `classpath` explicitly.

### 1.3. JvmTestSuite: High-Level Test Group Model

The **jvm-test-suite** plugin adds:

~~~groovy
testing {
    suites {
        test {
            useJUnitJupiter('5.11.4')
        }
        integrationTest(JvmTestSuite) {
            useJUnitJupiter('5.11.4')
            dependencies {
                implementation project()
            }
        }
    }
}
~~~

Each `JvmTestSuite` manages:
- **One SourceSet**.
- Dependencies and compile/runtime configurations.
- The framework used in the suite.
- **Targets**: each target has a `Test` task, and the default target is usually named after the suite.
- Outgoing **test result variants** for test report aggregation.

The modern Java plugin **automatically applies jvm-test-suite**; you do not need to apply both plugins if `id 'java'` is already present. The plugin requires JVM language support and is not a replacement for the Java plugin. Because the API is **incubating**, it may change when updating the Gradle Wrapper.

### 1.4. Comparison Diagram

~~~text
MANUAL
SourceSet integrationTest
  + compile/runtime configurations
  + compileIntegrationTestJava
  + integrationTestClasses
                |
                v
Custom Test task integrationTest   [you register]
  + testClassesDirs
  + runtime classpath
  + framework
  + check.dependsOn

JVM TEST SUITE
testing.suites.integrationTest
  + SourceSet integrationTest    [managed by Gradle]
  + configurations               [managed by Gradle]
  + testing framework            [useJUnitJupiter]
  + targets
       + default Test task integrationTest
       + optional additional Test tasks
  + check.dependsOn              [still must be declared if desired]
~~~

### 1.5. Similar Names, Different Nature

- **SourceSet named integrationTest** is a set of sources and classpaths.
- **Test task named integrationTest** is a unit of work that runs tests.
- **Suite named integrationTest** is a declarative object encompassing a `SourceSet` and `Test` targets.
- **integrationTestImplementation** is a configuration for declaring dependencies.
- **integrationTestRuntimeClasspath** is a configuration resolved by Gradle into files.

In the manual approach, those blocks may share the same prefix, but you wire them together yourself. In the suite approach, Gradle connects them by convention.

## 2. Comparing the Two Approaches by Responsibility

| Question | Manual SourceSet + Test | JVM Test Suite |
| --- | --- | --- |
| Who declares the sources? | **sourceSets { integrationTest { ... } }** | **integrationTest(JvmTestSuite)** creates the `SourceSet` |
| Who creates compilation tasks? | Java plugin from the `SourceSet` | Java plugin from the suite's `SourceSet` |
| Who creates the `Test` task? | You via **tasks.register** | The suite target |
| Who sets `testClassesDirs`/`classpath`? | You | The suite target wires them automatically |
| Who selects the framework? | **Test.useJUnitPlatform()** | **JvmTestSuite.useJUnitJupiter()** |
| Who adds JUnit dependencies? | You must declare them properly | The suite framework method can do this automatically |
| Who provides main classes? | **main.output** in classpaths, plus dependencies | Suite dependencies **implementation project()** |
| Who adds test-specific dependencies? | **integrationTestImplementation**, etc. | **suite.dependencies.implementation**, etc. |
| Default directory | `src/integrationTest/java` | `src/integrationTest/java` |
| Multiple JVMs running the same tests | Create multiple `Test` tasks sharing the `SourceSet` | Create multiple targets in the same suite |
| Adding to `check` | Wire manually | Still wire manually |
| Ordering after `test` | **shouldRunAfter test** | **targets.testTask.shouldRunAfter test** |
| HTML/XML test reports | Yes | Yes |
| Outgoing test result variant | Not modeled identically to suites by default | Built-in model for aggregation |
| API stability | `SourceSet`/`Test` are long-standing | JVM Test Suite is still incubating |
| Boilerplate | More | Less |
| When to choose | Complex custom/legacy builds | Multiple test groups with uniform conventions |

**Common misconception:** JVM Test Suite *does* have a `SourceSet`; it is not a “no-SourceSet” approach. And a manual `SourceSet` *does not* run tests automatically without a `Test` task.

## 3. How Do Unit Tests and Integration Tests Differ?

**Unit tests** typically test a single function or class, run fast with minimal I/O, and run continuously. **Integration tests** test interactions between multiple components or infrastructure, and may require state and environment setup.

| Aspect | Unit Test | Integration Test |
| --- | --- | --- |
| Sample project default folder | `src/test/java` | `src/integrationTest/java` |
| Target task | `test` | `integrationTest` |
| Dependencies | `testImplementation`/`testRuntimeOnly` | `integrationTestImplementation`/`integrationTestRuntimeOnly` |
| Speed | Should be fast and independent | May be slower due to I/O or services |
| Environment | Often mocks/in-memory | Filesystem, DB, HTTP, or services |
| CI | Fast PR checks | PR or nightly/release depending on policy |

Directory location alone does not determine a test's nature: an integration test placed in the unit test folder is still an integration test in behavior. Separating `SourceSet`/suites allows independent management of **compilation, classpaths, resources, JVMs, and lifecycles**.

If you only need grouping within the same test source set and dependencies, JUnit Jupiter **@Tag("integration")** and `Test` filters may suffice. When you genuinely need separate dependency graphs or CI jobs, a dedicated `SourceSet`/suite provides clearer value.

## 4. Shared Java 17 Example for Both Approaches

Goal: **GreetingService** creates a greeting, and **GreetingFileStore** writes the greeting to a real file. Unit tests verify the string; integration tests coordinate both classes and the filesystem.

### 4.1. Project Tree

~~~text
gradle-testing-lab/
├── settings.gradle
├── build.gradle                  # Use approach A or B
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/
    ├── main/java/demo/
    │   ├── GreetingService.java
    │   └── GreetingFileStore.java
    ├── test/java/demo/
    │   └── GreetingServiceTest.java
    └── integrationTest/java/demo/
        └── GreetingFileStoreIT.java
~~~

Obtain the **Gradle Wrapper** from a Gradle-generated project or a trusted source. Install JDK 17+, ensure the Wrapper is compatible, and make sure Maven Central/mirror is available for downloading JUnit the first time.

### 4.2. `settings.gradle`

~~~groovy
rootProject.name = 'gradle-testing-lab'
~~~

### 4.3. `src/main/java/demo/GreetingService.java`

~~~java
package demo;

public final class GreetingService {
    public String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name is blank");
        }
        return "Xin chào, " + name + "!";
    }
}
~~~

Valid Java 17 syntax. **String.isBlank()** has been available since Java 11. The code is standalone and requires no external libraries.

### 4.4. `src/main/java/demo/GreetingFileStore.java`

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class GreetingFileStore {
    private final GreetingService service = new GreetingService();

    public Path save(Path directory, String name) throws IOException {
        Files.createDirectories(directory);
        Path target = directory.resolve("greeting.txt");
        Files.writeString(
                target,
                service.greet(name),
                StandardCharsets.UTF_8
        );
        return target;
    }
}
~~~

This is a real component accessing the filesystem. **Files.writeString** and **Files.readString** used in the test have both been available since Java 11; Java 17 requires no extra dependencies.

### 4.5. `src/test/java/demo/GreetingServiceTest.java`

~~~java
package demo;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

public final class GreetingServiceTest {
    @Test
    void createsGreeting() {
        assertEquals(
                "Xin chào, Lan!",
                new GreetingService().greet("Lan")
        );
        System.out.println("Unit OK: Xin chào, Lan!");
    }

    @Test
    void rejectsBlankInput() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new GreetingService().greet("  ")
        );
    }
}
~~~

JUnit Jupiter runs two tests; the line **Unit OK: Xin chào, Lan!** is printed by one test and is only visible on the console when `testLogging.showStandardStreams` is enabled.

### 4.6. `src/integrationTest/java/demo/GreetingFileStoreIT.java`

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

public final class GreetingFileStoreIT {
    @Test
    void persistsActualFile(@TempDir Path directory) throws IOException {
        Path result = new GreetingFileStore().save(directory, "Lan");

        assertTrue(Files.exists(result));
        assertEquals(
                "Xin chào, Lan!",
                Files.readString(result, StandardCharsets.UTF_8)
        );

        System.out.println("Integration OK: " + result.getFileName());
    }
}
~~~

JUnit **@TempDir** provides a dedicated temporary directory for the test. Expected stdout when test streams are shown:

~~~text
Integration OK: greeting.txt
~~~

The temporary directory path varies, but **getFileName()** always prints the filename created by the production class.

### 4.7. Test-Compiling Main Java Sources Without JUnit

If you want to verify the two production classes with JDK 17, Linux/macOS:

~~~bash
mkdir -p out
javac -encoding UTF-8 -d out src/main/java/demo/GreetingService.java src/main/java/demo/GreetingFileStore.java
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac -encoding UTF-8 -d out .\src\main\java\demo\GreetingService.java .\src\main\java\demo\GreetingFileStore.java
~~~

**javac** succeeds with no stdout; output classes:

~~~text
out/demo/GreetingService.class
out/demo/GreetingFileStore.class
~~~

The two JUnit test classes still require JUnit JARs to compile. Gradle supplies them through test-specific dependencies in each approach.

## 5. Approach A: Custom SourceSet + Test Task

This approach is **explicit, stable, and highly flexible**. Use the following **complete `build.gradle` (Groovy DSL)**, without combining it with Approach B.

### 5.1. Approach A `build.gradle`

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

sourceSets {
    integrationTest {
        // Main classes + resources for integration tests.
        compileClasspath += sourceSets.main.output
        runtimeClasspath += sourceSets.main.output
    }
}

configurations {
    // Pass through required production libraries.
    integrationTestImplementation.extendsFrom implementation
    integrationTestRuntimeOnly.extendsFrom runtimeOnly
}

dependencies {
    // Dependencies specific to unit tests.
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'

    // Dependencies specific to integration tests.
    integrationTestImplementation platform('org.junit:junit-bom:5.11.4')
    integrationTestImplementation 'org.junit.jupiter:junit-jupiter'
    integrationTestRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

def integrationTestTask = tasks.register('integrationTest', Test) {
    group = 'verification'
    description = 'Runs integration tests'

    testClassesDirs = sourceSets.integrationTest.output.classesDirs
    classpath = sourceSets.integrationTest.runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter 'test'
}

tasks.withType(Test).configureEach {
    testLogging {
        events 'passed', 'failed', 'skipped'
        showStandardStreams = true
    }
}

tasks.named('check') {
    dependsOn integrationTestTask
}
~~~

### 5.2. Analyzing Each Configuration

**sourceSets.integrationTest** creates compile tasks and conventional configurations, reading sources from **src/integrationTest/java** and resources from **src/integrationTest/resources**.

**compileClasspath += sourceSets.main.output** lets the integration test compiler see **demo.GreetingFileStore** and **demo.GreetingService**. Without it, the compiler may report **cannot find symbol**.

**runtimeClasspath += sourceSets.main.output** allows Java to load production classes/resources at test runtime. Not every integration test needs `main.output`: a test that only calls an external HTTP server might not import production classes.

**integrationTestImplementation.extendsFrom implementation** brings external libraries required by main code onto the test classpath; **integrationTestRuntimeOnly.extendsFrom runtimeOnly** does the same for runtime-only dependencies. `extendsFrom` **does not automatically include compiled main classes**, which is why `main.output` is still needed.

**testImplementation** is not automatically inherited by **integrationTestImplementation**. We declare JUnit separately for each source set. You could make integration tests inherit `testImplementation` if they truly need all unit test libraries, but that easily pulls in unnecessary dependencies such as Mockito or fixtures intended only for unit tests.

**tasks.register('integrationTest', Test)** is what actually creates the runner. Having a `SourceSet` alone is not enough for Gradle to run tests.

**testClassesDirs** points to the integration test output classes; **classpath** points to the integration test `runtimeClasspath`, containing JUnit, main classes, test classes, and runtime dependencies.

**useJUnitPlatform()** only selects the framework for the `Test` task; it does not automatically fetch JUnit Jupiter or the JUnit Platform Launcher, so the dependency declarations are required.

**shouldRunAfter('test')** only recommends ordering when both tasks are present in the graph; it **does not automatically run `test`** when `integrationTest` is invoked on its own.

**check.dependsOn(integrationTestTask)** connects integration tests to the verification lifecycle. Without this line, the Java plugin's **`./gradlew check`** does not run the custom `integrationTest` task.

### 5.3. Expected Tasks and Configurations

~~~text
compileJava
processResources
classes
compileTestJava
processTestResources
testClasses
test
compileIntegrationTestJava
processIntegrationTestResources
integrationTestClasses
integrationTest
check
~~~

Configurations:

~~~text
implementation
runtimeOnly
testImplementation
testRuntimeOnly
integrationTestImplementation
integrationTestRuntimeOnly
integrationTestCompileClasspath
integrationTestRuntimeClasspath
~~~

Distinguish the task **integrationTest** from the SourceSet **integrationTest**: the names match, yet one belongs to the compilation model and the other is the execution task.

### 5.4. Running the Approach A Lab

Linux/macOS:

~~~bash
./gradlew clean test
./gradlew integrationTest
./gradlew check
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean test
.\gradlew.bat integrationTest
.\gradlew.bat check
~~~

When `testLogging` enables streams, the lines expected from test code are:

~~~text
Unit OK: Xin chào, Lan!
Integration OK: greeting.txt
~~~

Task logs and summaries may vary across Gradle versions, OSes, and parallel scheduling. Do not treat the entire transcript as a single fixed expected output.

### 5.5. A SourceSet Does Not Have to Share the Test Task's Name

For example, Gradle documentation uses a source set named **intTest**, while the `Test` task can be named **integrationTest**:

~~~groovy
sourceSets {
    intTest {
        compileClasspath += sourceSets.main.output
        runtimeClasspath += sourceSets.main.output
    }
}

tasks.register('integrationTest', Test) {
    testClassesDirs = sourceSets.intTest.output.classesDirs
    classpath = sourceSets.intTest.runtimeClasspath
    useJUnitPlatform()
}
~~~

This is only a **fragment**; it still needs dependencies, configurations, JUnit runner dependencies, and repositories. It illustrates that the source set determines names like **compileIntTestJava/intTestImplementation**, while the testing task may carry a different name.

## 6. Approach B: JVM Test Suite DSL

**Replace the entire `build.gradle` of Approach A** with the content below. Keep the Java sources from Section 4 unchanged.

### 6.1. Approach B `build.gradle`

~~~groovy
plugins {
    id 'java'
    // The java plugin already applies jvm-test-suite in modern Gradle.
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

testing {
    suites {
        // Built-in suite: declare the desired framework.
        test {
            useJUnitJupiter('5.11.4')
        }

        // New suite managed by Gradle.
        integrationTest(JvmTestSuite) {
            useJUnitJupiter('5.11.4')

            dependencies {
                // Required if test code accesses production classes.
                implementation project()
            }

            targets {
                all {
                    testTask.configure {
                        shouldRunAfter 'test'
                    }
                }
            }
        }
    }
}

tasks.withType(Test).configureEach {
    testLogging {
        events 'passed', 'failed', 'skipped'
        showStandardStreams = true
    }
}

tasks.named('check') {
    dependsOn testing.suites.integrationTest
}
~~~

### 6.2. What Does JVM Test Suite Do Automatically?

When declaring **integrationTest(JvmTestSuite)**, the plugin:

- Creates the `SourceSet` and conventions **src/integrationTest/java** and **resources**.
- Creates compile/resources/classes tasks.
- Creates dependency configurations such as **integrationTestImplementation** and **integrationTestRuntimeOnly**.
- Creates a default target with the `Test` task **integrationTest**.
- Wires test classes, runtime classpath, and framework into the `Test` task.
- Creates the suite-scoped `dependencies` DSL and outgoing test result variant.

You **do not need** to write manually:

~~~groovy
sourceSets {
    integrationTest {}
}
tasks.register('integrationTest', Test) {
    ...
}
~~~

Adding them into file B can cause name collisions, because the suite already creates the corresponding structures.

### 6.3. Why Must `implementation project()` Be Added?

According to Gradle documentation, **only the built-in `test` suite** automatically sees production dependencies and outputs by convention. **Additional suites do not depend on the project's production code by default**.

In B:

~~~groovy
dependencies {
    implementation project()
}
~~~

sits inside **integrationTest(JvmTestSuite)**. This adds a **project dependency** on the current module itself, providing compile/runtime access to production code and dependencies exposed via appropriate variants.

If omitted, **GreetingFileStoreIT.java** may fail to compile because **GreetingFileStore** cannot be found. Do not assume a suite knows “integrationTest” should test the current project based solely on its name.

### 6.4. `useJUnitJupiter()` Is Not Like `Test.useJUnitPlatform()`

**Test.useJUnitPlatform()** selects the test framework runner for a `Test` task; you still have to supply compile/runtime dependencies.

**JvmTestSuite.useJUnitJupiter('5.11.4')** configures the framework while simultaneously adding JUnit-related dependencies for the suite and configuring the corresponding execution targets. `JvmTestSuite` also supports other framework methods according to the Gradle API.

On the built-in **test** suite, if you want JUnit Jupiter, call **test { useJUnitJupiter(...) }** explicitly. The built-in `test` suite retains backward compatibility with JUnit 4 conventions, whereas additional suites usually default to JUnit Jupiter; declaring the version explicitly reduces surprises when upgrading Gradle.

### 6.5. `check` Still Needs to Depend on the Suite

~~~groovy
tasks.named('check') {
    dependsOn testing.suites.integrationTest
}
~~~

Without this line, **check** does not automatically include the additional `integrationTest` suite. **shouldRunAfter('test')** is only soft ordering and does not add the task to the graph.

Run:

~~~bash
./gradlew clean test
./gradlew integrationTest
./gradlew check
~~~

Both test classes from Section 4 will run with JUnit Jupiter, printing the unit/integration lines noted earlier when `testLogging` is enabled. There is no need to set `testClassesDirs`/`classpath` manually because the suite target already wires them.

### 6.6. A Suite Does Not Prepare a Database or External Service Automatically

The name `integrationTest` does not make Gradle automatically start Docker, launch a server, create a database, or clean up resources. If a suite actually depends on a service, you must declare setup/cleanup tasks, Build Services, or provisioning and use **dependsOn/finalizedBy** in the right places. A suite only helps manage sources, frameworks, dependencies, and tasks.

## 7. Deeper Comparison of Classpaths and Dependencies

### 7.1. Main Output vs. Implementation Configuration

In A:

~~~groovy
sourceSets {
    integrationTest {
        compileClasspath += sourceSets.main.output
        runtimeClasspath += sourceSets.main.output
    }
}
configurations {
    integrationTestImplementation.extendsFrom implementation
    integrationTestRuntimeOnly.extendsFrom runtimeOnly
}
~~~

**sourceSets.main.output** contains the project's classes and resources. **implementation** contains external library dependencies declared for production code. These are **two different kinds of data**. `extendsFrom implementation` does not automatically add compiled main classes to the classpath; adding only `main.output` also does not guarantee external dependencies are present.

In B:

~~~groovy
integrationTest(JvmTestSuite) {
    dependencies {
        implementation project()
    }
}
~~~

**project()** is a project dependency with variant-aware resolution. Depending on publications/variants, it provides production outputs along with appropriately exposed compile/runtime dependencies.

### 7.2. `testImplementation` Is Not Automatically Added to `integrationTest`

Even though both live in the same project, **testImplementation** and **integrationTestImplementation** are two distinct configurations. If JUnit/Mockito/AssertJ are declared only in `testImplementation` in manual A, `integrationTest` does not automatically see them.

With B:

~~~groovy
testing {
    suites {
        integrationTest(JvmTestSuite) {
            dependencies {
                implementation 'org.assertj:assertj-core:3.27.6'
            }
        }
    }
}
~~~

This is a fragment, not a standalone file. The dependency is added to **integrationTestImplementation** by the suite DSL, not to production's global **implementation**. The version is illustrative; use a version approved by your organization in a real project.

### 7.3. Which Framework Dependencies Must Be Declared Manually?

| Need | SourceSet + Test | JvmTestSuite |
| --- | --- | --- |
| JUnit Jupiter compile/runtime | **integrationTestImplementation** | **useJUnitJupiter(version)** |
| JUnit Platform Launcher | **integrationTestRuntimeOnly** | Framework method sets up the corresponding runtime |
| Test-only helper libraries | `integrationTestImplementation` | `suite.dependencies.implementation` |
| Runtime-only dependencies | `integrationTestRuntimeOnly` | `suite.dependencies.runtimeOnly` |
| Project code | `main.output` + main deps | `suite.dependencies.implementation project()` |
| Test fixtures | `integrationTestImplementation testFixtures(project())` | `suite.dependencies.implementation testFixtures(project())` |

Always inspect the resolved graph when debugging, rather than looking only at configuration names.

### 7.4. Gradle 9 Changes to Watch Out For

Gradle documentation notes that prior to Gradle 9, certain internal dependencies accidentally leaked onto the test runtime classpath, masking missing JUnit launcher/engine declarations. Starting with Gradle 9, when using a **manual `Test` task**, declare runtime dependencies explicitly; do not expect Gradle to “accidentally” supply them.

Similarly, custom `Test` tasks should not rely on the implicit convention that all `Test` tasks attach to the built-in **test** `SourceSet`. Explicitly configuring **testClassesDirs/classpath**, as in Approach A, is correct and more resilient.

### 7.5. Isolation and Versions

One reason to separate test suites is that test groups have different dependencies: integration tests need JDBC clients, Testcontainers, or HTTP test clients, whereas unit tests do not. Putting all integration dependencies into `testImplementation` bloats the unit test classpath and can increase version conflicts and resolution times. Using proper configurations keeps graphs easier to understand.

## 8. Multi-Target in JVM Test Suite

**A single suite can have multiple targets**. Each target owns its own `Test` task while **sharing the `SourceSet`, framework, and suite dependencies**. This is a key strength when running the same integration tests on both Java 17 and Java 21.

In B, **extend the existing `integrationTest` block**; do not register a second suite with the same name:

~~~groovy
integrationTest(JvmTestSuite) {
    useJUnitJupiter('5.11.4')
    dependencies {
        implementation project()
    }

    targets {
        register('integrationTestOn21') {
            testTask.configure {
                javaLauncher = javaToolchains.launcherFor {
                    languageVersion = JavaLanguageVersion.of(21)
                }
            }
        }
    }
}
~~~

This fragment assumes the project already applies the Java plugin, JDK 21 is detected or provisioned, and test classfiles are compatible. After adding it, the default target still has the `Test` task **integrationTest**, and the additional target gets its own `Test` task to run the same test sources.

**Do not create an extra `SourceSet`** for the second target. If you want **different tests or different dependencies**, declare a **new suite** instead of only adding a target.

### 8.1. Manual Equivalent Using a Second Task

~~~groovy
tasks.register('integrationTestOn21', Test) {
    group = 'verification'
    testClassesDirs = sourceSets.integrationTest.output.classesDirs
    classpath = sourceSets.integrationTest.runtimeClasspath
    useJUnitPlatform()
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

Fragment for A; assumes `SourceSet`/dependencies are already declared. Manual setup can achieve the same thing, though it repeats `testClassesDirs`/`classpath`/`useJUnitPlatform`.

### 8.2. Runtime JVM Differs from Compilation Target

If test classes are compiled to **Java 21 major version 65**, a target running Java 17 will fail with **UnsupportedClassVersionError**. To run on both Java 17 and 21, compile sources with an appropriate JDK using **options.release = 17** and ensure dependencies support Java 17. Changing **javaLauncher** does not automatically recompile test sources.

### 8.3. Multiple Suites When Different Sources Are Needed

~~~groovy
testing {
    suites {
        integrationTest(JvmTestSuite) {
            dependencies { implementation project() }
        }
        functionalTest(JvmTestSuite) {
            dependencies { implementation project() }
        }
    }
}
~~~

This is an illustrative fragment for a project that has not yet registered those two suites; framework, sources, and `check` lifecycle still need to be configured as required. The suites get separate source directories **src/integrationTest/java** and **src/functionalTest/java**.

**Rule of thumb:** same sources/framework/dependencies running across multiple environments → **multiple targets in one suite**; different sources or dependencies/frameworks → **multiple suites**.

## 9. Lifecycle: check, shouldRunAfter, dependsOn, finalizedBy

### 9.1. Does `check` Include Integration Tests?

The built-in **test** task is part of the Java plugin's **check** by default, whereas a custom `Test` task or additional suite is **not automatically added** to `check`.

Manual:

~~~groovy
tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
~~~

Suite:

~~~groovy
tasks.named('check') {
    dependsOn testing.suites.integrationTest
}
~~~

If CI only invokes **./gradlew check** without this wiring, integration tests may **not run** even though the build returns `SUCCESSFUL`. Inspect the task graph.

### 9.2. Distinguishing Task Relationships

| API | Practical Meaning |
| --- | --- |
| **dependsOn(test)** | Adds the `test` task into the task graph when running the dependent task |
| **shouldRunAfter(test)** | Suggests ordering if both tasks are already in the graph |
| **mustRunAfter(test)** | Enforces ordering if both are already in the graph |
| **finalizedBy(cleanup)** | Attaches a finalizer/cleanup per Gradle semantics after the task executes |

Adding `shouldRunAfter` **does not create a dependency** on `test`. Most integration tests are slower and should be ordered after unit tests; docs prefer **shouldRunAfter** when strict ordering is not required so Gradle retains freedom for parallel scheduling.

### 9.3. CI Policy

You can choose:

~~~text
PR pipeline:       ./gradlew test
Merge pipeline:    ./gradlew check
Nightly pipeline:  ./gradlew integrationTest
~~~

If `integrationTest` is wired into `check`, merging runs integration tests as well. If not wired, invoke it explicitly. There is no single default policy right for every project; what matters is that **CI knows exactly which tasks run**.

### 9.4. External Service Setup and Cleanup

When integration tests require a database or service:

~~~text
startDatabase -> integrationTest -> stopDatabase
~~~

Manage resources and credentials safely—for example via setup tasks, Build Services, or Testcontainers—using **dependsOn** for initialization and **finalizedBy** for cleanup. Never assume merely naming a suite `integrationTest` makes Gradle manage a database.

## 10. Kotlin DSL: Two Equivalent Configurations

Below are two **alternative `build.gradle.kts` files**; do not paste them together.

### 10.1. Approach A Kotlin

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

val integrationTest by sourceSets.creating {
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += sourceSets.main.get().output
}

configurations[integrationTest.implementationConfigurationName]
    .extendsFrom(configurations["implementation"])
configurations[integrationTest.runtimeOnlyConfigurationName]
    .extendsFrom(configurations["runtimeOnly"])

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")

    add(
        integrationTest.implementationConfigurationName,
        platform("org.junit:junit-bom:5.11.4")
    )
    add(
        integrationTest.implementationConfigurationName,
        "org.junit.jupiter:junit-jupiter"
    )
    add(
        integrationTest.runtimeOnlyConfigurationName,
        "org.junit.platform:junit-platform-launcher"
    )
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}

val integrationTestTask = tasks.register<Test>("integrationTest") {
    group = "verification"
    description = "Runs integration tests"
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath
    useJUnitPlatform()
    shouldRunAfter("test")
}

tasks.withType<Test>().configureEach {
    testLogging {
        events("passed", "failed", "skipped")
        showStandardStreams = true
    }
}

tasks.named("check") {
    dependsOn(integrationTestTask)
}
~~~

Use the variable **integrationTest** for the `SourceSet` and **integrationTestTask** for the `TaskProvider` so the two types are not confused. **add(configName, dependency)** declares dependencies on the exact configuration generated from the `SourceSet`.

### 10.2. Approach B Kotlin

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

testing {
    suites {
        named<JvmTestSuite>("test") {
            useJUnitJupiter("5.11.4")
        }

        register<JvmTestSuite>("integrationTest") {
            useJUnitJupiter("5.11.4")
            dependencies {
                implementation(project())
            }
            targets {
                all {
                    testTask.configure {
                        shouldRunAfter("test")
                    }
                }
            }
        }
    }
}

tasks.withType<Test>().configureEach {
    testLogging {
        events("passed", "failed", "skipped")
        showStandardStreams = true
    }
}

tasks.named("check") {
    dependsOn(testing.suites.named("integrationTest"))
}
~~~

Kotlin uses **named<JvmTestSuite>** for the built-in suite and **register<JvmTestSuite>** for a new suite. Test task wiring lives inside the suite.

### 10.3. Changing the Suite Source Directory

If you want code under **src/it/java** instead of **src/integrationTest/java**:

Groovy (fragment inside an existing suite):

~~~groovy
integrationTest {
    sources {
        java {
            srcDirs = ['src/it/java']
        }
    }
}
~~~

Kotlin (fragment):

~~~kotlin
named<JvmTestSuite>("integrationTest") {
    sources {
        java {
            setSrcDirs(listOf("src/it/java"))
        }
    }
}
~~~

**Changing `srcDirs` only changes where Gradle looks for source files; it does not move files automatically.** If code stays at the old path, compilation may report **NO-SOURCE** and `integrationTest` will run zero cases.

## 11. Safe Migration: Do Not Declare Both Ways at the Same Time

A project currently has:

~~~groovy
sourceSets {
    integrationTest {
        // ...
    }
}
tasks.register('integrationTest', Test) {
    // ...
}
~~~

If you add:

~~~groovy
testing {
    suites {
        integrationTest(JvmTestSuite) {
            // ...
        }
    }
}
~~~

into the same build, both mechanisms attempt to create a `SourceSet` and task named **integrationTest**, which can cause **task already exists**, duplicate source sets, or overlapping configurations.

**Migration must replace the configuration, not add onto it.**

### 11.1. Migration Procedure

1. Record the old `SourceSet` name, `sourceDirs`, `resourceDirs`, and custom `Test` task name.
2. Run the tests and record test counts, durations, and reports before editing.
3. Note classpath configuration, JUnit/framework version, `runtimeOnly`, test fixtures, JVM args, heap, and filters.
4. Define a suite for the same purpose using **testing.suites**.
5. Move dependency declarations from manual configurations into **suite.dependencies**.
6. Add **implementation project()** if tests import production code.
7. Convert **useJUnitPlatform()** to the suite's **useJUnitJupiter()** when using Jupiter.
8. Move `Test`-specific options to **targets { all { testTask.configure { ... } } }** or the suite-created `Test` task configuration.
9. Remove the manual `SourceSet` and `Test` registration with the same name.
10. Reconnect **check.dependsOn** or the dedicated CI job.
11. Run **./gradlew tasks --all**, **integrationTest**, and **check**, comparing test counts and reports before and after.
12. Inspect **integrationTestRuntimeClasspath** and transitive artifacts to catch dependency leakage or missing versions.

### 11.2. Do Not Change Source Paths Implicitly

A manual `SourceSet` might be named **intTest** with sources in **src/intTest/java**, and a `Test` task named **integrationTest**. Switching to an **integrationTest** suite changes the convention to **src/integrationTest/java**. Either **move the files** or configure **sources.java.srcDirs** appropriately. Otherwise, the task may report `NO-SOURCE` while the build stays green.

### 11.3. Comparing the Dependency Graph

Before and after migration:

~~~bash
./gradlew dependencies --configuration integrationTestCompileClasspath
./gradlew dependencies --configuration integrationTestRuntimeClasspath
./gradlew dependencyInsight --dependency org.junit.jupiter --configuration integrationTestRuntimeClasspath
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat dependencies --configuration integrationTestRuntimeClasspath
.\gradlew.bat dependencyInsight --dependency org.junit.jupiter --configuration integrationTestRuntimeClasspath
~~~

Having the same configuration name does not guarantee identical **resolved dependencies**: manual setup uses `main.output` + `extendsFrom`, while suites use variant-aware **project()**; this may expose a previously hidden classpath discrepancy.

## 12. JUnit, Test Fixtures, and Report Aggregation

### 12.1. JUnit Dependencies Must Be in the Right Scope

In the manual approach:
- **testImplementation** is for unit tests.
- **integrationTestImplementation** is for integration tests.
- **integrationTestRuntimeOnly** may need the JUnit Platform launcher.

In JVM Test Suite:
- **test.useJUnitJupiter()** and **integrationTest.useJUnitJupiter()** configure the framework for each suite.
- **suite.dependencies.implementation** adds dependencies only for the suite under configuration.
- Do not confuse the **dependencies** block inside a suite with the top-level **dependencies** block of the `main` source set.

### 12.2. Test Fixtures

Gradle's **java-test-fixtures** plugin provides **src/testFixtures/java** and dedicated variants. When a JVM Test Suite needs fixtures:

~~~groovy
plugins {
    id 'java-library'
    id 'java-test-fixtures'
}

testing {
    suites {
        integrationTest(JvmTestSuite) {
            dependencies {
                implementation project()
                implementation testFixtures(project())
            }
        }
    }
}
~~~

This is an architectural fragment; it assumes the suite is not yet registered and the project applies the plugin to publish a fixtures variant. Manual equivalent:

~~~groovy
dependencies {
    integrationTestImplementation testFixtures(project())
}
~~~

Do not use **testFixtures(project())** when the producer does not provide a fixture variant. In multi-project builds, **testFixtures(project(':support'))** consumes fixtures published by `:support`, distinct from **project(':support')** which brings production code.

### 12.3. Reporting

Both approaches execute via a `Test` task and therefore produce HTML/JUnit XML reports and test logs:

~~~groovy
tasks.withType(Test).configureEach {
    reports {
        junitXml.required = true
        html.required = true
    }
}
~~~

However, JVM Test Suite also creates **outgoing test results variants** under the test suites model, which can be consumed by the **Test Report Aggregation plugin**. A manual `Test` task does not automatically expose the same outgoing variant model. This is useful when aggregating multiple suites across many modules.

**Do not conclude that a manual `Test` task fails to generate reports.** The difference lies in how results are modeled for consumption by other plugins.

### 12.4. Performance and Caching

Integration tests often involve external services, the filesystem, or the network. Whether organized with a `SourceSet` or a suite, you must manage test isolation, resource cleanup, and environmental conditions affecting outcomes. Build cache and up-to-date checks cannot guarantee correctness if external state changes invisibly to Gradle.

## 13. Core Debugging Commands

~~~bash
./gradlew tasks --all
./gradlew help --task integrationTest
./gradlew dependencies --configuration integrationTestCompileClasspath
./gradlew dependencies --configuration integrationTestRuntimeClasspath
./gradlew integrationTest --info
./gradlew check --dry-run
~~~

These help you:

1. See whether the **integrationTest** task actually exists.
2. Check whether **compileIntegrationTestJava** and **integrationTestClasses** are in the task graph.
3. Verify JUnit/test runner dependencies resolve.
4. Check whether the source set runtime classpath includes production code.
5. Check whether **check** invokes `integrationTest` according to policy.
6. Check for `NO-SOURCE` or zero tests discovered.

**--dry-run** only previews scheduling and does not run tests; `BUILD SUCCESSFUL` from a dry-run **does not prove tests pass**.

After compilation:

~~~bash
./gradlew compileIntegrationTestJava
~~~

With standard Gradle layout, the class file is at:

~~~text
build/classes/java/integrationTest/demo/GreetingFileStoreIT.class
~~~

If missing, check `srcDirs`, class/package names, compilation errors, and plugins that modify output paths.

## 14. Scenario-Based Troubleshooting

| Symptom | Typical Cause | Resolution |
| --- | --- | --- |
| `compileIntegrationTestJava` exists, no `integrationTest` | Manual setup only created the `SourceSet` | Register the `Test` task |
| `integrationTest` is **NO-SOURCE** | Wrong `srcDirs` or no Java test files yet | Check conventions and files |
| **cannot find symbol GreetingFileStore** | Compile classpath missing main code | Manual: add `main.output`; suite: `implementation project()` |
| **NoClassDefFoundError** | Runtime classpath missing project/dependency | Check `main.output`, `extendsFrom`, suite dependencies |
| TestEngine/Launcher not found | Missing JUnit runtime artifacts | Manual: declare jupiter/launcher; suite: proper `useJUnitJupiter` |
| Gradle 9 does not run custom `Test` task | Missing explicit `testClassesDirs`/`classpath` conventions | Assign explicitly |
| **No tests found** | Wrong source roots, filters, or framework | Inspect compile outputs and `Test` task config |
| **check** skips integration tests | Missing `dependsOn` | Wire `check` per policy |
| `shouldRunAfter` set yet unit tests don't run | `shouldRunAfter` is not `dependsOn` | Add dependency when required |
| Duplicate `integrationTest` task name | Both manual and suite registered | Pick one model and migrate properly |
| Unit tests have Mockito, integration tests don't | Separate configurations | Add the library to `integrationTest` scope |
| Suite does not see production outputs | Missing `implementation project()` | Add project dependency |
| JUnit tests run in IDE, not in Gradle | IDE runner/classpath differs | Run Gradle tasks and inspect reports |
| Gradle 9 build fails on JUnit runtime | Old internal classpath leakage removed | Declare dependencies completely |
| Test JDK cannot execute bytecode | Target JVM/classfile mismatch | Use appropriate `options.release`/toolchain |
| Multi-target Java 17 fails, Java 21 passes | Bytecode/dep requires Java 21 | Compile targeting 17 or adjust compatibility policy |
| Test fixtures variant not found | Producer has not applied `java-test-fixtures` | Add plugin or fix dependency |
| Integration test fails on DB port | Improper service setup/cleanup | Manage resources/ports/credentials |
| Maven Central unreachable | Repository/proxy/network error | Use an approved mirror/cache |
| `check` reports missing `integrationTest` | Task did not run or aggregation config issue | Inspect task graph and test result variants |

### 14.1. Quick Troubleshooting Workflow

1. **./gradlew tasks --all**: does the test task exist?
2. **./gradlew compileIntegrationTestJava**: do the sources compile?
3. Inspect **build/classes/java/integrationTest** and `srcDirs`.
4. **./gradlew dependencies --configuration integrationTestRuntimeClasspath**: are framework/project dependencies complete?
5. **./gradlew integrationTest --info**: does the runner discover tests?
6. **./gradlew check --dry-run**: is the test task included in `check`?
7. If framework errors occur, distinguish **Test.useJUnitPlatform** from **suite.useJUnitJupiter**.
8. If migrating, check for manual `SourceSet`/`Test` registrations colliding with the suite name.

## 15. Self-Check Exercises with Answers

### Exercise 1 — Creating Only a SourceSet

~~~groovy
sourceSets {
    integrationTest {}
}
~~~

**Question:** will integration tests run automatically? **Answer:** not yet. Compilation tasks are created, but a `Test` task is needed to execute them.

### Exercise 2 — What Must a Test Task Declare?

**Answer:** `testClassesDirs`, `classpath`, framework, and runtime dependencies. Do not rely on implicit `test` `SourceSet` conventions from older Gradle versions.

### Exercise 3 — Additional Suite Cannot Find GreetingFileStore

**Answer:** add **dependencies { implementation project() }** inside the `integrationTest` suite. Additional suites do not automatically depend on production code.

### Exercise 4 — Are `useJUnitPlatform` and `useJUnitJupiter` the Same?

**Answer:** no. `Test.useJUnitPlatform` only selects the framework runner. `Suite.useJUnitJupiter` also configures framework dependencies and targets.

### Exercise 5 — Running `check` Does Not Run Integration Tests

**Answer:** `check.dependsOn` needs the manual task or suite, or invoke `integrationTest` directly in CI. Additional suites do not attach to `check` automatically.

### Exercise 6 — Does `shouldRunAfter` Run Tests?

**Answer:** no. It only coordinates ordering if both tasks are already in the graph.

### Exercise 7 — Using Manual `integrationTest` and Suite `integrationTest` Together?

**Answer:** you should not, as `SourceSet` and task names collide. Pick one model and migrate by removing the old configuration.

### Exercise 8 — Why Must a Manual SourceSet Add `main.output`?

**Answer:** that provides compiled production classes and resources; `extendsFrom implementation` only brings external dependency declarations, not main class files.

### Exercise 9 — Want Two Test JVMs for the Same Sources?

**Answer:** multiple targets in the same suite, or two manual `Test` tasks sharing `testClassesDirs`/`classpath`. Ensure classfiles and dependencies support the lowest target JVM.

### Exercise 10 — Want Different Source Code?

**Answer:** create another suite/`SourceSet`, not just a new target, because targets of the same suite share sources.

### Exercise 11 — Is the JUnit Engine Automatic in a Manual Test Task?

**Answer:** cannot be assumed. `useJUnitPlatform()` needs JUnit runtime dependencies; declare Jupiter and launcher in the proper configurations.

### Exercise 12 — Does JVM Test Suite Have a Default Framework?

**Answer:** the built-in `test` suite preserves JUnit 4 conventions for backward compatibility; additional suites default to JUnit Jupiter. Declare `useJUnitJupiter(version)` explicitly for control.

### Exercise 13 — Why Does `src/intTest/java` Report `NO-SOURCE` After Migration?

**Answer:** an `integrationTest` suite looks in `src/integrationTest/java` by convention. Move the sources or configure `sources.java.srcDirs`.

### Exercise 14 — Do Manual Tests Produce Reports?

**Answer:** yes, HTML/JUnit XML reports from the `Test` task. Suites additionally model outgoing test result variants for aggregation.

### Exercise 15 — Which API Is Still Incubating?

**Answer:** the JVM Test Suite plugin/API is currently still marked incubating in Gradle documentation. The `SourceSet`/`Test` APIs are long-standing foundational APIs.

### Exercise 16 — When to Choose Manual?

**Answer:** when an existing build is stable, or you want maximum fine-grained control, stable APIs, or highly specialized classpath wiring.

### Exercise 17 — When to Choose Suite?

**Answer:** when managing multiple test groups with consistent framework/dependency configs, multi-target JVMs, and aggregation, and incubating APIs are acceptable.

### Exercise 18 — Are DB Integration Tests Automatically Set Up by a Suite?

**Answer:** no. You must design setup/cleanup, Build Services, Testcontainers, or related tasks and protect credentials.

## 16. Pre-Merge / Deployment Checklist

- [ ] Choose **only one** approach to create the `integrationTest` `SourceSet`/task.
- [ ] Understand that `SourceSet` handles compilation while the `Test` task handles execution.
- [ ] Source set/suite name and **src/integrationTest/java** match.
- [ ] The `JavaCompile` task **compileIntegrationTestJava** has real sources.
- [ ] Manual `Test` task sets `testClassesDirs` and `classpath` completely.
- [ ] Manual JUnit declares compile/runtime JUnit dependencies and launcher.
- [ ] JVM suite invokes `useJUnitJupiter` with the right version.
- [ ] Additional suite includes **implementation project()** when importing production code.
- [ ] `integrationTestImplementation` is not confused with `testImplementation`.
- [ ] `check.dependsOn integrationTest` matches CI policy.
- [ ] `shouldRunAfter` is not treated as a task dependency.
- [ ] Test tasks/targets write reports and log failures clearly.
- [ ] If multi-target, bytecode and dependencies are compatible with the lowest JVM.
- [ ] Unit tests and integration tests actually execute with the expected test case counts.
- [ ] Do not rely on `BUILD SUCCESSFUL` when a task is `NO-SOURCE`.
- [ ] If fixtures are needed, the producer provides `java-test-fixtures` variants.
- [ ] External services have setup, cleanup, isolation, and secret policies.
- [ ] Gradle Wrapper and Java version are supported by CI.
- [ ] If using suites, maintain a process to track incubating API changes during Gradle upgrades.

## Official References

- [Gradle JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): suites, targets, frameworks, dependencies, production `project()`, lifecycle, outgoing results, incubating status.
- [Gradle Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): manual source sets, `Test` task, framework/runtime dependencies, Gradle 9 behavior, and troubleshooting.
- [Gradle Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): `SourceSet` conventions and tasks.
- [Gradle JvmTestSuite Javadoc](https://docs.gradle.org/current/javadoc/org/gradle/api/plugins/jvm/JvmTestSuite.html): `SourceSet`, framework, targets, Since 7.3.
- [Gradle Test Task](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html): `testClassesDirs`, `classpath`, runner, reports.
- [Gradle SourceSet API](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.SourceSet.html): compile/runtime classpaths and outputs.
- [Gradle Java Test Fixtures](https://docs.gradle.org/current/userguide/java_testing.html#sec:java_test_fixtures): fixtures scope, variant-aware dependency.
- [Gradle Test Report Aggregation Plugin](https://docs.gradle.org/current/userguide/test_report_aggregation_plugin.html): aggregation of test results.
- [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Gradle/Java versions.

**Conclusion:** A `SourceSet` is the **source and compilation model**; a `Test` task is the **test execution unit**; and a `JvmTestSuite` is the **high-level configuration combining a `SourceSet` + dependencies + framework + test targets**. The manual approach provides control and long-standing stable APIs, requiring manual classpath/lifecycle wiring. JVM Test Suite reduces boilerplate and streamlines multiple groups/targets and reporting, though its API remains incubating. Regardless of which approach you choose, verify that **production code is on the classpath, JUnit runtime is complete, `check` actually executes integration tests, and test reports reflect the expected executed cases**.