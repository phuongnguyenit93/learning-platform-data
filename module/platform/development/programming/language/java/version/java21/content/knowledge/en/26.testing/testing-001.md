# Setting Up a Java 21–Compatible Test Runner and Dependencies

To test a Java 21 project, three matching components must be configured: **the JDK used to compile and run tests**, **the test framework/engine providing the API and executing tests**, and **the build tool invoking the test runner**. A common configuration today is JUnit 6 with JUnit Platform, paired with Maven Surefire or Gradle Test.

JUnit 6 requires Java 17 or later at runtime, so it is compatible with Java 21. At the time of writing, the examples use JUnit 6.1.3, Maven Surefire/Failsafe 3.6.0, and Maven Compiler Plugin 3.16.0. Check the latest stable versions when starting a new project; if the project uses Spring Boot or a dependency management BOM, prefer the versions managed by that platform instead of forcing separate versions.

## 1. Role of the Test Runner and JUnit Components

JUnit is divided into components with distinct responsibilities:

| Component | Role |
|---|---|
| JUnit Jupiter API | Annotations and assertions used to write tests, such as `@Test`, `@BeforeEach`, and `assertEquals` |
| JUnit Jupiter Engine | Discovers and executes tests written using the Jupiter model |
| JUnit Platform | Shared foundation for discovering, scheduling, and running test engines |
| JUnit Platform Launcher | API for launching the test platform; used by build tools and IDEs when needed |
| Maven Surefire / Gradle Test | Integrates the test runner into the build lifecycle, selects test classes, forks test processes, and reports results |

To run Jupiter tests, the test runtime must include a corresponding `TestEngine`. Adding only the API to compile tests without the engine may cause the build tool to find no tests to run.

JUnit 6 unifies versions across Platform, Jupiter, and Vintage. Use the JUnit BOM to align JUnit artifacts to the same version and avoid mixing incompatible Platform and Jupiter versions.

## 2. Common Test Directory Structure

Both the Maven and Gradle Java plugins use the standard source set structure:

```text
project/
├── pom.xml                 # or build.gradle.kts
└── src/
    ├── main/
    │   └── java/
    │       └── com/example/Calculator.java
    └── test/
        └── java/
            └── com/example/CalculatorTest.java
```

Test code resides in `src/test/java` and is included only on the test classpath. Dependencies declared with test scope/configuration are not packaged as runtime dependencies of the production application.

## 3. Configuring Maven with JUnit 6 and Java 21

With Maven, set `maven.compiler.release` to 21, import the JUnit BOM, and declare `junit-jupiter` in the `test` scope. Surefire runs unit tests in the `test` phase; Failsafe is suited for integration tests running through `integration-test` and `verify`.

Minimal `pom.xml` example:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>java21-testing</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>21</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>6.1.3</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit</groupId>
                <artifactId>junit-bom</artifactId>
                <version>${junit.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.6.0</version>
                <executions>
                    <execution>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

`junit-jupiter` bundles the API and engine needed for Jupiter tests. The BOM manages the versions of JUnit-group artifacts; there is no need to repeat the version on each dependency.

JUnit 6 requires Maven Surefire/Failsafe 3.0.0 or later. The example configuration uses 3.6.0 to take advantage of the unified JUnit Platform provider in the 3.6.x line. If you only run unit tests, you can omit the Failsafe configuration and keep only Surefire.

### Running Tests with Maven

```bash
# Run unit tests
mvn test

# Run unit tests and integration tests
mvn verify

# Run a single test class
mvn -Dtest=CalculatorTest test

# Skip test execution in a single build (do not use for CI verification)
mvn -DskipTests package
```

Surefire runs unit tests in the `test` phase. Failsafe runs integration tests in `integration-test` and checks the results in `verify`; therefore, invoke `mvn verify` when you need to run the entire integration test pipeline.

## 4. Configuring Gradle Kotlin DSL with JUnit 6

With Gradle, use a Java toolchain to select JDK 21 for compiling and testing. Configure `useJUnitPlatform()` so the Gradle Test task discovers tests via JUnit Platform.

Example `build.gradle.kts`:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:6.1.3"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
    testLogging {
        events("passed", "skipped", "failed")
    }
}
```

The BOM keeps JUnit dependencies compatible with one another. `junit-platform-launcher` is declared at runtime to ensure the launcher is present on the test runtime classpath, including for some IDE/build integrations that require the launcher explicitly.

Example Groovy DSL `build.gradle`:

```groovy
plugins {
    id "java"
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

dependencies {
    testImplementation platform("org.junit:junit-bom:6.1.3")
    testImplementation "org.junit.jupiter:junit-jupiter"
    testRuntimeOnly "org.junit.platform:junit-platform-launcher"
}

test {
    useJUnitPlatform()
    testLogging {
        events "passed", "skipped", "failed"
    }
}
```

To run the Gradle daemon with JDK 21, use Gradle 8.5 or later. Java toolchains separate the JDK used for compiling/testing from the JVM running Gradle; as a result, the build can explicitly select Java 21 instead of depending on the default JDK installed on a developer's machine.

### Running Tests with Gradle

```bash
./gradlew test

# Run a single class
./gradlew test --tests "com.example.CalculatorTest"

# Run tests matching a configured filter
./gradlew test --tests "com.example.*"

# Run the full verification lifecycle
./gradlew check
```

On Windows, you can use `gradlew.bat` instead of `./gradlew`. Use the repository's Gradle Wrapper so every developer and CI job runs the same Gradle version.

## 5. Writing Your First Jupiter Test

A simple test class uses `@Test` to mark test methods and assertions to verify results:

```java
package com.example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        Calculator calculator = new Calculator();

        int result = calculator.add(10, 5);

        assertEquals(15, result);
    }

    @Test
    void rejectsDivisionByZero() {
        Calculator calculator = new Calculator();

        assertThrows(
                ArithmeticException.class,
                () -> calculator.divide(10, 0));
    }
}
```

Test classes and test methods in Jupiter do not have to be `public`. Using package-private visibility typically keeps tests cleaner. Test classes do not need to extend any base class.

## 6. Testing Multiple Cases with ParameterizedTest

JUnit Jupiter provides parameterized tests to run the same behavior against multiple data sets. The `junit-jupiter-params` dependency is required; the `junit-jupiter` artifact in the configuration above already includes this component.

```java
package com.example;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class CalculatorParameterizedTest {
    @ParameterizedTest
    @CsvSource({
            "2, 3, 5",
            "10, 5, 15",
            "-2, 2, 0"
    })
    void addsValues(int left, int right, int expected) {
        Calculator calculator = new Calculator();

        assertEquals(expected, calculator.add(left, right));
    }
}
```

Parameterized tests reduce duplicate code and clearly express input/output data. Each invocation is still reported individually by JUnit.

## 7. Lifecycle and Sharing Fixtures

Jupiter provides common lifecycle annotations:

| Annotation | When it runs |
|---|---|
| `@BeforeEach` | Before each test method/invocation |
| `@AfterEach` | After each test method/invocation |
| `@BeforeAll` | Once before all tests in the class |
| `@AfterAll` | Once after all tests in the class |
| `@Nested` | Nested test groups to describe context |
| `@DisplayName` | Sets a readable display name for a test |

By default, Jupiter creates one test class instance per test method (`PER_METHOD`). If you switch to `PER_CLASS` to share state or use non-static `@BeforeAll`, be careful that tests do not affect one another; avoid depending on execution order.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CalculatorLifecycleTest {
    private Calculator calculator;

    @BeforeEach
    void setUp() {
        calculator = new Calculator();
    }

    @Test
    void addsValues() {
        // Uses a freshly created calculator for this test.
    }
}
```

## 8. Distinguishing Unit Tests and Integration Tests

Unit tests verify a small unit with controlled dependencies. Integration tests verify interactions across multiple components such as a database, HTTP server, message broker, or filesystem.

| Test type | Goal | Typical location/execution |
|---|---|---|
| Unit test | Verify small, fast logic with minimal environment dependencies | `src/test/java`, Maven Surefire, Gradle `test` |
| Integration test | Verify integration with real components or a test environment | Separate source set/directory, Maven Failsafe, or a separate Gradle task |
| End-to-end test | Verify business flows across multiple system layers | Separate pipeline, production-like environment |

Avoid placing all integration tests in the same group as unit tests if they require external services or take significant time. Separating tasks lets CI run fast unit tests first and then run integration tests in an appropriate stage.

### Integration Test Naming Conventions with Maven Failsafe

Names like `OrderServiceIT` or `DatabaseITCase` typically match Failsafe's default discovery patterns. Surefire mainly runs unit test classes; Failsafe identifies integration tests by naming convention and runs them in a separate phase.

## 9. Using JUnit Vintage Only During Migration

JUnit Vintage Engine allows running tests written with JUnit 3/4 via JUnit Platform. It is a temporary bridge for projects migrating to Jupiter; JUnit 6 marks Vintage as deprecated, so do not add Vintage to new dependencies unless legacy tests still need to be maintained.

When you need to keep JUnit 4 tests during migration, add `junit:junit` and `org.junit.vintage:junit-vintage-engine` with versions managed by the JUnit BOM. Plan to migrate tests to Jupiter and remove Vintage once no legacy tests remain.

Do not mix JUnit 4 and Jupiter annotations in the same class expecting the engine to infer the intent. Each test should follow one clear model; if maintaining both engines, ensure dependencies and discovery are configured intentionally.

## 10. Dependency Scope and Version Alignment

| Build tool | Dependency configuration | Meaning |
|---|---|---|
| Maven | `<scope>test</scope>` | Present only on the compile/test runtime classpath, not a regular production dependency |
| Gradle | `testImplementation` | Dependencies needed to compile tests and available on the test runtime |
| Gradle | `testRuntimeOnly` | Dependencies needed only when executing tests, such as Platform Launcher |
| Maven/Gradle | JUnit BOM | Aligns versions across Jupiter, Platform, and Vintage |

Do not declare different versions for `junit-jupiter-api`, `junit-jupiter-engine`, and `junit-platform-*`. If using Spring Boot dependency management, check the JUnit version selected by the Spring Boot BOM before overriding it.

## 11. Selecting Java 21–Compatible Build Tool Versions

- **JUnit:** JUnit 6 requires Java 17 or later at runtime, so it can run on Java 21.
- **Maven Compiler Plugin:** Use a current version that supports `maven.compiler.release`; the example above uses 3.16.0 with `release` set to 21.
- **Maven Surefire/Failsafe:** JUnit 6 requires at least 3.0.0; the example uses 3.6.0 with the unified JUnit Platform provider.
- **Gradle:** Gradle 8.5 or later supports running Gradle on JDK 21; use the wrapper to pin the build version.
- **IDE:** Select JDK 21 for the project SDK and synchronize the test runner with the project's Maven/Gradle configuration. Tests run from the IDE and from the command line should use the same JUnit engine/dependencies to avoid differing results.

The versions in the examples are concrete baselines so the configuration works out of the box. Before upgrading, read the release notes for JUnit, Maven plugins, and Gradle, and check whether your underlying framework locks versions or imposes specific requirements.

## 12. Checking Test Discovery When the Build Reports "No tests found"

When tests are not discovered, check in order:

1. Test files are under `src/test/java` or the declared test source set.
2. Classes and methods have `org.junit.jupiter.api.Test` or an appropriate Jupiter test annotation.
3. JUnit Jupiter Engine is present on the test runtime classpath, not just the API.
4. Maven Surefire or Gradle Test is properly configured to use JUnit Platform.
5. Class names match the build tool's discovery/filter rules.
6. The IDE and command line are using the right JDK, module path/classpath, and dependency graph.
7. Packages, tags, engines, or test tasks are not accidentally excluded in the build configuration.

With Maven, use `mvn -X test` to inspect discovery details when needed. With Gradle, use `./gradlew test --info` or `--debug` when investigating; avoid enabling debug logging permanently in CI unless necessary.

## 13. CI: Running Tests with the Right JDK and Build Wrapper

CI should explicitly use JDK 21, restore the dependency cache according to the project's lock/configuration, and invoke the build wrapper rather than an uncontrolled global Maven/Gradle installation.

Example pipeline commands:

```bash
# Verify the actual JDK
java -version

# Maven
./mvnw -B clean verify

# Or Gradle
./gradlew --no-daemon clean check
```

Do not run both Maven and Gradle if the project uses only one build tool. Archive test reports and fail the build on test failures; do not use `-DskipTests` or `-x test` in a quality verification step.

## 14. Common Configuration Mistakes

- **Adding only the JUnit API:** Tests compile, but no engine is present to execute them.
- **Missing `useJUnitPlatform()` in Gradle:** The Gradle Test task does not run Jupiter as intended.
- **Mixing JUnit versions:** Platform, Jupiter, and engines become incompatible; use the BOM to align them.
- **Using JUnit Vintage for new tests:** Creates unnecessary legacy coupling; write new tests with Jupiter.
- **Confusing `release` with the runtime JDK:** Maven compiler `release` 21 does not automatically select JVM 21 to run Maven or tests.
- **Using too old a Gradle version with JDK 21:** The Gradle daemon may fail to run on JDK 21; use Gradle 8.5+.
- **Running only unit tests while assuming integration tests ran:** Failsafe requires the `verify` phase to complete the integration test lifecycle.
- **Verifying only that the build compiles:** You must run the test task and inspect the report to confirm tests were actually discovered and executed.

## 15. Setup Checklist

- [ ] JDK 21 is explicitly selected for compilation and test runtime.
- [ ] JUnit 6/Jupiter API and Engine are present in test dependencies.
- [ ] JUnit BOM aligns versions across artifacts.
- [ ] Maven Surefire or Gradle Test is configured to use JUnit Platform.
- [ ] Tests reside in the proper source set and class names are discovered by the build tool.
- [ ] Unit tests and integration tests are separated by runtime/dependencies.
- [ ] Vintage is added only when JUnit 3/4 tests still need migration.
- [ ] CI uses the Maven/Gradle Wrapper and JDK 21.
- [ ] Test reports are archived and the build fails when tests fail.

## 16. References

- [JUnit 6.1.3 User Guide](https://docs.junit.org/6.1.3/user-guide/)
- [JUnit 6.1.3 Release Notes](https://docs.junit.org/6.1.3/release-notes/)
- [JUnit Build Support](https://docs.junit.org/6.1.3/running-tests/build-support.html)
- [Apache Maven Surefire 3.6.0](https://maven.apache.org/surefire/)
- [Apache Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Gradle — Testing in Java Projects](https://docs.gradle.org/current/userguide/java_testing.html)
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html)
- [Gradle — Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html)
