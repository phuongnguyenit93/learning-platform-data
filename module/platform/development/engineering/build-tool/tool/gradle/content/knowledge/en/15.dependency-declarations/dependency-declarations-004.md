# testImplementation, testRuntimeOnly, and Test Suite Dependencies in Gradle

## 1. Context: Tests Need Dependencies Separate from Production Code

Java projects typically contain **application code** in `src/main/java` and **test code** in `src/test/java`. The main code is compiled and executed in the production environment; test code requires additional testing frameworks, assertion libraries, mocking tools, and test-only utilities. These do not belong on the production runtime classpath.

Misplacing scopes can cause several issues:

- Declaring JUnit/Mockito/AssertJ in `implementation` unnecessarily puts test-only libraries onto the production classpath.
- Placing the JUnit API in `testRuntimeOnly` prevents `compileTestJava` from recognizing `org.junit.jupiter.api.Test`.
- Adding only the JUnit annotation API without a **test engine** or **launcher** causes failures when executing tests.
- Using `testImplementation` for a runtime driver or plugin not needed at compile time enlarges the test compile classpath unnecessarily.
- Inspecting `implementation` instead of `testRuntimeClasspath` leads to wrong conclusions about which libraries the test JVM actually uses.
- Calling `useJUnitPlatform()` and assuming Gradle automatically downloads all JUnit runtime components.

**Learning objectives:** distinguish `testImplementation`, `testRuntimeOnly`, and `testCompileOnly`; understand test compile and runtime classpaths; configure a **working JUnit Jupiter/Java 17+ project**; separate test APIs from runtime engines/launchers; and use `dependencies`/`dependencyInsight` to troubleshoot errors.

Examples use **Gradle Groovy DSL** in `build.gradle`, not Kotlin DSL (`build.gradle.kts`). Use the project Wrapper; when running Gradle 9.x, the JVM executing Gradle must be Java 17+.

## 2. What Does Java Need When Compiling and Running Tests?

For Gradle to execute a Java test, there are two phases:

```text
src/main/java           src/test/java
     |                        |
 compileJava           compileTestJava
     |                        |
 main classes           test classes
     |                        |
     +-----------+------------+
                 |
         Gradle Test task
          (separate test JVM)
                 |
       XML and HTML test reports
```

**Compiling tests** uses `testCompileClasspath`. The compiler must see:

1. Project classes under test, such as `Calculator` in `src/main/java`.
2. `@Test` annotations, `Assertions.assertEquals`, the Mockito API, or classes **directly imported** by test sources.
3. Other test compile dependencies.

**Running tests** uses `testRuntimeClasspath` along with compiled main and test classes. The test JVM needs test discovery and execution components such as JUnit Jupiter Engine, JUnit Platform Launcher, the application's runtime dependencies, and dynamically loaded drivers or plugins.

Therefore, the two classpaths **overlap** but are not identical. The fact that the compiler compiled `CalculatorTest` **does not** guarantee Gradle has all libraries required to execute the tests.

## 3. Configurations Provided by the Java Plugin

Applying `plugins { id 'java' }` or `java-library` makes Gradle create configurations for the `main` and `test` source sets.

| Configuration | Role | Which Classpaths Does It Usually Join? |
| --- | --- | --- |
| `implementation` | Dependencies used by production code to compile and run. | `compileClasspath`, `runtimeClasspath`, and test classpaths inheriting main dependencies. |
| `runtimeOnly` | Production dependencies needed only at runtime. | `runtimeClasspath`, and also inherited by test runtime. |
| **`testImplementation`** | Dependencies to **compile and run tests**. | **`testCompileClasspath`**, **`testRuntimeClasspath`**. |
| **`testRuntimeOnly`** | Dependencies needed only **when running tests**, not for compiling them. | **`testRuntimeClasspath`**, not automatically added to test compile classpath. |
| `testCompileOnly` | APIs needed only to compile tests, not automatically added to runtime. | `testCompileClasspath`. |
| `testAnnotationProcessor` | Annotation processors for test sources. | Processor path of `compileTestJava`. |

`testImplementation` and `testRuntimeOnly` are **declarable configurations** (places to declare). To see **actual resolved** versions/JARs, inspect `testCompileClasspath` and `testRuntimeClasspath` (resolvable configurations). Do not treat a report on `testImplementation` alone as proof of the entire runtime classpath.

### 3.1. Dependency Flow

```text
implementation ───────────┐
                           ├── testImplementation ───> testCompileClasspath
testCompileOnly ──────────┘

testImplementation ────────┐
testRuntimeOnly ───────────┼── testRuntimeClasspath
runtimeOnly ───────────────┘

main + test compiled classes + testRuntimeClasspath
                      |
                    Test task
```

This diagram illustrates inheritance semantics, not every internal Gradle layer. `testImplementation` typically extends `implementation`; `testRuntimeOnly` typically extends `runtimeOnly`. This lets tests invoke application code and its required dependencies.

**Inheritance does not flow backward:** JUnit declared in `testImplementation` **does not appear** on main `compileClasspath` or `runtimeClasspath`, and is not automatically published to consumers of a library. Test scopes keep the production dependency graph clean.

### 3.2. Choosing Scope by How Code Uses It

Ask: **Does the Java test code directly import any API from the dependency?**

- Yes: prefer **`testImplementation`** (or `testCompileOnly` in special cases where runtime is supplied elsewhere).
- No, the dependency is loaded only by a framework or JVM at runtime: usually **`testRuntimeOnly`**.
- Production code genuinely needs the dependency: use `implementation` or `runtimeOnly` according to production compile/runtime needs.
- Library used only by a test annotation processor: `testAnnotationProcessor`.
- Only know the dependency name without understanding its mechanism: check the framework documentation before choosing.

**Comparative example:**

```groovy
dependencies {
    // Correct when tests import the JUnit API:
    testImplementation 'org.junit.jupiter:junit-jupiter-api:5.11.4'
}
```

Counterexample when **only test sources** use JUnit:

```groovy
dependencies {
    // Do not place a testing framework in production by default:
    implementation 'org.junit.jupiter:junit-jupiter-api:5.11.4'
}
```

These two snippets are **alternatives**; do not paste both into a single script.

## 4. JUnit Jupiter Needs API, Engine, and Launcher

JUnit 5 consists of the **JUnit Platform**, **JUnit Jupiter**, and an extensible engine ecosystem. Calling `useJUnitPlatform()` does not cause Gradle itself to automatically provide every JUnit library.

| Component | Typical Module | Appropriate Scope |
| --- | --- | --- |
| **Jupiter API** | `org.junit.jupiter:junit-jupiter-api` | `testImplementation`: tests import `@Test`, `Assertions`. |
| **Jupiter Engine** | `org.junit.jupiter:junit-jupiter-engine` | `testRuntimeOnly`: used by JUnit Platform to discover/run Jupiter tests. |
| **Platform Launcher** | `org.junit.platform:junit-platform-launcher` | `testRuntimeOnly`: used by Gradle to interact with JUnit Platform. |
| **Jupiter aggregate** | `org.junit.jupiter:junit-jupiter` | `testImplementation` when a convenience dependency combining API and engine is desired. |
| **Vintage Engine** | `org.junit.vintage:junit-vintage-engine` | `testRuntimeOnly` if you want JUnit Platform to run JUnit 3/4 tests. |
| **JUnit BOM** | `org.junit:junit-bom` | Version constraints for JUnit modules, not a standalone engine. |

**JUnit Platform Launcher and Jupiter Engine are distinct:** the launcher coordinates test execution; the engine knows how to discover and execute Jupiter tests. Having only Jupiter API allows test sources to compile, yet does not guarantee the JVM has an engine.

Particularly with **Gradle 9.x**, do not rely on internal libraries that older Gradle versions happened to place on the test runtime classpath. Gradle documentation recommends declaring **`junit-platform-launcher` explicitly**.

### 4.1. Configuration A: Separating API / Engine / Launcher

```groovy
dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter-api'

    testRuntimeOnly 'org.junit.jupiter:junit-jupiter-engine'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

JUnit BOM `5.11.4` aligns Jupiter `5.11.4` and JUnit Platform `1.11.4`. Because the BOM participates in the test dependency graph, subsequent modules can **omit versions**; if you remove the BOM, you must declare compatible versions by another means. The hands-on lab uses approach A.

### 4.2. Configuration B: A Single Jupiter Aggregate Dependency

```groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

The `junit-jupiter` aggregate pulls in transitive dependencies for Jupiter API and engine. Approach B is shorter, though less explicit when learning the distinction between compile API and runtime engine. Choose **either** A or B. The versions shown here are released versions used for the lab and **should not be assumed to be the latest** JUnit release.

## 5. Complete Hands-On Lab with Java 17+ and Gradle Groovy DSL

### 5.1. Structure

In a new directory, use an appropriate Gradle Wrapper. Prepare:

```text
test-dependency-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/
    ├── main/java/example/Calculator.java
    └── test/java/example/CalculatorTest.java
```

`gradlew` and `gradle/wrapper` are created via `gradle wrapper` when Gradle is installed or copied from an initialized project; the lesson does not assume the Wrapper appears on its own. Maven Central access is needed on the first run if the cache lacks dependencies.

### 5.2. settings.gradle

```groovy
rootProject.name = 'test-dependency-lab'
```

### 5.3. build.gradle

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    // Test compile: JUnit annotations, assertions, and BOM constraints.
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter-api'

    // Test runtime: engine and launcher.
    testRuntimeOnly 'org.junit.jupiter:junit-jupiter-engine'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()

    testLogging {
        events 'passed', 'skipped', 'failed'
    }
}
```

**Explanation:** the `java` plugin creates `main`/`test` source sets along with `compileJava`, `compileTestJava`, `test`, and `check`. `testImplementation` puts the JUnit API on the test compiler path; `testRuntimeOnly` supplies the engine and launcher for Gradle to run tests. `useJUnitPlatform` selects the runner; `testLogging` simply enables console result output.

### 5.4. src/main/java/example/Calculator.java

```java
package example;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int left, int right) {
        return left + right;
    }

    public static int divide(int numerator, int denominator) {
        if (denominator == 0) {
            throw new IllegalArgumentException(
                    "denominator must not be zero");
        }
        return numerator / denominator;
    }
}
```

Production source uses only standard Java APIs and **does not import JUnit**. Adding JUnit in test scopes does not affect the correctness of `compileJava`.

### 5.5. src/test/java/example/CalculatorTest.java

```java
package example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CalculatorTest {

    @Test
    void addsTwoNumbers() {
        assertEquals(5, Calculator.add(2, 3));
    }

    @Test
    void rejectsDivisionByZero() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> Calculator.divide(4, 0));
        assertEquals("denominator must not be zero", error.getMessage());
    }
}
```

The two `@Test` methods may be package-private in JUnit Jupiter. `Assertions` and `Test` belong to the Jupiter API; because they are imported in test source, they must be supplied on the **test compile classpath**.

### 5.6. Running for Real

Linux/macOS:

```bash
./gradlew clean test --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat clean test --console=plain
```

With the right files and dependencies, the project reports **2 tests PASS**. Since `testLogging` includes `passed` events, you will see output along these lines (exact header order/format may vary by Gradle version):

```text
CalculatorTest > addsTwoNumbers() PASSED
CalculatorTest > rejectsDivisionByZero() PASSED

BUILD SUCCESSFUL
```

This is an **illustrative excerpt**, not the full stdout. Daemon startup lines, task statuses, timings, and test order are not fixed; the Java code itself does not print messages. Basis for determining the result:

- `Calculator.add(2, 3)` returns `5`.
- `Calculator.divide(4, 0)` throws `IllegalArgumentException` with the exact message `denominator must not be zero`.
- JUnit Jupiter executes both methods annotated with `@Test`.

Standard test reports are typically located in `build/reports/tests/test/index.html` (HTML) and `build/test-results/test/` (XML). In CI, upload these artifacts to your build system when investigating failures.

### 5.7. Running a Single Test

```bash
./gradlew test --tests example.CalculatorTest.addsTwoNumbers --console=plain
```

PowerShell:

```powershell
.\gradlew.bat test --tests example.CalculatorTest.addsTwoNumbers --console=plain
```

The `--tests` flag only filters test cases; it **does not** add or remove dependencies. If Gradle reports the task `UP-TO-DATE`, edit the test source or use `--rerun-tasks` during a diagnostic run; avoid adding that flag permanently in routine CI.

## 6. Verifying the Test Dependency Graph

The lines in `dependencies { ... }` are initial requests. To see which modules and versions are actually selected, use reports.

### 6.1. Test Compile Classpath

```bash
./gradlew -q dependencies --configuration testCompileClasspath
```

Look for `org.junit.jupiter:junit-jupiter-api` and `org.junit:junit-bom` (with constraints participating in version selection). Test code needs to see the API. In the lab, Jupiter Engine and Platform Launcher are declared in `testRuntimeOnly`, so there is no reason for them to appear on the compile classpath **solely from those declarations**; if an actual report shows them via transitive dependencies, trace the exact path.

### 6.2. Test Runtime Classpath

```bash
./gradlew -q dependencies --configuration testRuntimeClasspath
```

Verify that `junit-jupiter-api`, `junit-jupiter-engine`, and `junit-platform-launcher` are all present. The API remains at runtime because test code needs it during execution; engine and launcher are added from runtime-only. With BOM `5.11.4`, the selected launcher version belongs to the JUnit Platform `1.11.4` line.

Trace versions or paths bringing modules into the graph:

```bash
./gradlew -q dependencyInsight \
  --configuration testRuntimeClasspath \
  --dependency junit-jupiter-engine

./gradlew -q dependencyInsight \
  --configuration testRuntimeClasspath \
  --dependency junit-platform-launcher
```

`dependencyInsight` is helpful when multiple modules request different versions, when BOMs/constraints are present, or when investigating runtime mismatches. Read both requested and selected versions; the `(c)` marker in a dependency tree denotes a **constraint**, not a standalone JAR downloaded by that line alone.

### 6.3. Comparing Against Production Runtime

```bash
./gradlew -q dependencies --configuration runtimeClasspath
```

In a **lab without production dependencies**, main `runtimeClasspath` contains none of the JUnit libraries declared in test scopes. If a large project's production report still includes JUnit, another production library may be pulling it in; run `dependencyInsight` before assuming scope leakage.

**Remember:** `testImplementation` and `testRuntimeOnly` are where you **declare**, whereas `testCompileClasspath` and `testRuntimeClasspath` are what you **resolve to diagnose**. When a failure occurs in project `:app`, run `:app:dependencies` rather than reading the root report by mistake.

## 7. Why Are Engine and Launcher Usually testRuntimeOnly?

Ask **who calls those classes?**

- Your test source imports `org.junit.jupiter.api.Test`, `Assertions` → compiler needs Jupiter API → `testImplementation`.
- JUnit Platform discovers the engine when the test JVM runs → the engine does not need to be an API imported by test sources → `testRuntimeOnly`.
- Gradle invokes Platform Launcher to drive execution → the launcher is not needed to compile test sources → `testRuntimeOnly`.

A variant without BOM, using explicit versions:

```groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter-api:5.11.4'
    testRuntimeOnly 'org.junit.jupiter:junit-jupiter-engine:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}
```

This is an **alternative** to the `dependencies` block in the lab; do not duplicate both. If you place the engine or launcher into `testImplementation`, tests can still run because `testImplementation` contributes to runtime, but the test compile classpath ends up holding unnecessary runtime infrastructure. Separating scopes accurately expresses dependency roles rather than just making the build pass at any cost.

### 7.1. A Driver Loaded Dynamically Only During Test Execution

The H2 driver library can be used via Java's `DriverManager`:

```groovy
dependencies {
    // Extended example, not needed for CalculatorTest.
    testRuntimeOnly 'com.h2database:h2:2.3.232'
}
```

Tests can import only `java.sql.DriverManager` and open a `jdbc:h2:mem:demo` connection. The JDBC driver implementation is registered via SPI on the runtime classpath; the compiler does not need to know the concrete H2 class.

**If test source directly imports `org.h2.Driver`**, the situation changes: the compiler needs that dependency → use `testImplementation`. Do not pick a scope solely based on a "driver" label; pick it based on how code actually references it.

### 7.2. Mockito, AssertJ, and Test Helpers

If tests write:

```java
import static org.mockito.Mockito.mock;
import static org.assertj.core.api.Assertions.assertThat;
```

Mockito and AssertJ expose APIs seen by the compiler in **test source**, so they normally belong in `testImplementation`. This snippet only illustrates scope selection; running it requires adding the right Mockito/AssertJ modules and real test bodies, so do not paste these two imports into the lab's `CalculatorTest` without declaring the dependencies.

For frameworks with separate runtime plugins or engines, consult the framework's documentation to separate compile APIs from runtime implementations.

## 8. Other Test Suites: JUnit 4, Vintage, and TestNG

The following patterns are **alternatives** and must not be blindly combined with the JUnit Jupiter lab.

### 8.1. Plain JUnit 4

```groovy
dependencies {
    testImplementation 'junit:junit:4.13.2'
}

tasks.named('test', Test) {
    useJUnit()
}
```

JUnit 4 uses `org.junit.Test`, not `org.junit.jupiter.api.Test`. When running JUnit 4 through its traditional runner, neither Jupiter engine nor Platform launcher is needed simply because tests use JUnit 4 annotations.

### 8.2. Running JUnit 4 Tests on JUnit Platform/Vintage

```groovy
dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter-api'
    testImplementation 'junit:junit:4.13.2'
    testRuntimeOnly 'org.junit.jupiter:junit-jupiter-engine'
    testRuntimeOnly 'org.junit.vintage:junit-vintage-engine'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

`junit-vintage-engine` is needed only at runtime; it discovers JUnit 3/4 tests. Legacy test sources still need `junit:junit` to compile JUnit 4 imports.

### 8.3. TestNG

```groovy
dependencies {
    testImplementation 'org.testng:testng:7.10.2'
}

tasks.named('test', Test) {
    useTestNG()
}
```

With TestNG, use `useTestNG()` instead of defaulting to `useJUnitPlatform()`. Depending on the framework, additional adapters may be needed at test runtime. Distinguish Gradle's **test runner** from the framework's **dependency modules**.

## 9. Multiple Source Sets and Integration Test Suites

### 9.1. Do Not Assume a New Test Suite Uses the Old Test Classpath

The Java plugin creates the standard `test` source set. Another source set such as `integrationTest` can produce configurations like `integrationTestImplementation` and `integrationTestRuntimeOnly` when defined. The JVM Test Suite plugin also allows defining separate suites.

For a custom `Test` task, you must supply the suite's proper **testClassesDirs** and **classpath**. Gradle 9 removed a legacy convention that caused `tasks.register('otherTest', Test)` to default to the `test` source set's classes and classpath; when upgrading Gradle, creating a new task without configuring these can result in tests not running as expected.

An integration test suite may need real drivers, container libraries, or endpoints, whereas unit tests use mocks. Separate dependencies per suite so integration tools are not dragged into the unit test runtime.

### 9.2. Sharing Test Fixtures Across Multiple Modules

If a team maintains shared test helpers, the `java-test-fixtures` plugin creates a fixtures source set and test-fixture dependency scopes:

```groovy
plugins {
    id 'java-library'
    id 'java-test-fixtures'
}
```

In another project, if `:shared` applies that plugin, consumers can use its fixtures:

```groovy
dependencies {
    testImplementation testFixtures(project(':shared'))
}
```

This is a **multi-project example**, not a standalone build script for the Calculator lab. Do not put fixture dependencies into production `implementation` merely because tests need helpers.

## 10. BOMs, Version Catalogs, and Reproducibility

A BOM aligns versions across modules within the same ecosystem. For example:

```groovy
dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter-api'
    testRuntimeOnly 'org.junit.jupiter:junit-jupiter-engine'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}
```

JUnit Jupiter `5.11.4` corresponds to JUnit Platform `1.11.4`, not two libraries sharing the `5.11.4` number. A BOM does not put the engine/launcher onto the runtime on its own; it only provides constraints **for modules that have already been requested**.

Large projects can use `gradle/libs.versions.toml` (version catalogs) to centralize coordinates; that does not replace checking selected versions in resolved graphs. Avoid `+` selectors like `5.+` when builds require reproducibility. If dependency locking is enabled, inspect the appropriate lockfiles before and after changes and avoid running `--write-locks` when you only want to view reports, as that flag modifies files.

In CI, pin the Gradle Wrapper, use an appropriate JDK, and verify test frameworks after upgrades. A newer engine paired with an outdated launcher can raise runtime errors even though the compiler accepts the API without issue.

## 11. Common Errors: Pick the Right Classpath Before Fixing

| Symptom | Common Cause | How to Diagnose / Fix |
| --- | --- | --- |
| `package org.junit.jupiter.api does not exist` when compiling tests | JUnit API is not on the test compile classpath. | Add Jupiter API to `testImplementation`, check BOM/version and `testCompileClasspath`. |
| Test compile passes but test runtime fails | API is present, but engine/launcher/driver is missing. | Check `testRuntimeClasspath`, error messages, and selected versions. |
| No suitable `TestEngine` found | Jupiter Engine missing from test runtime. | Add the engine or Jupiter aggregate to `testRuntimeOnly` / `testImplementation`. |
| Gradle reports a launcher/Platform error when running tests | Missing or incompatible Launcher. | Declare `junit-platform-launcher` in `testRuntimeOnly`, use aligned BOM/versions. |
| Tests use Jupiter annotations but are not discovered | Missing `useJUnitPlatform()`, wrong source path, or filter. | Check the Test task, source set, annotations, and `--tests`. |
| Tests need JUnit 4 while runner is Platform | Missing Vintage Engine. | Use `useJUnit()` for pure JUnit 4 or add Vintage Engine. |
| Tests import Mockito yet declared `testRuntimeOnly` | Compiler lacks Mockito API. | Change to `testImplementation`. |
| Main runtime contains unnecessary JUnit | JUnit placed in `implementation` or pulled transitively. | Inspect `runtimeClasspath`, trace the source, and adjust scopes as needed. |
| Tests pass in IDE but fail via Wrapper | IDE uses a different classpath or stale cache. | Use `./gradlew clean test` as the source of truth and inspect resolved classpaths. |
| Unit tests pass while integration tests lack libraries | Different suites have separate dependencies. | Configure `integrationTestImplementation`/`integrationTestRuntimeOnly` accordingly. |
| Running tests at root in multi-project while failure is in subproject | Checking the wrong project's report. | Run `:module:test` and `:module:dependencies`. |
| Tests do not re-run | Task is `UP-TO-DATE` or filter matches nothing. | Inspect task outcome; use `--rerun-tasks` only while investigating. |

### 11.1. Concrete Troubleshooting Workflow

1. Determine whether the error happens in `compileTestJava` or `test`; note the module/project path.
2. For compile errors, inspect imports and `testCompileClasspath`.
3. For runtime errors, inspect `testRuntimeClasspath`, engines/launchers, and drivers.
4. Run `dependencyInsight` on the suspect dependency to see the selected version and constraints.
5. Change **one** justified declaration, scope, or version, then re-run `./gradlew clean test`.
6. Check production `runtimeClasspath` if you moved a test dependency out of `implementation`, confirming the test library no longer leaks into main runtime unintentionally.

## 12. Exercises and Self-Check Answers

**Exercise 1 — Classification:** choose `testImplementation` or `testRuntimeOnly` for (a) Jupiter `@Test`, (b) Jupiter Engine, (c) Platform Launcher, (d) AssertJ `assertThat`, (e) H2 JDBC driver used via `DriverManager` without importing H2. Corresponding answers: (a) testImplementation, (b) testRuntimeOnly, (c) testRuntimeOnly, (d) testImplementation, (e) testRuntimeOnly.

**Exercise 2 — Missing API:** in a copy of the lab, remove `testImplementation 'org.junit.jupiter:junit-jupiter-api'` and run `./gradlew compileTestJava`. Why does the compiler report a missing Jupiter package? Restore the file before continuing.

**Exercise 3 — Missing engine:** in pattern A, remove Jupiter Engine, run tests, and observe the error. If another project receives the engine transitively via the Jupiter aggregate, run `dependencyInsight` to verify rather than guessing from one script line. Restore before proceeding.

**Exercise 4 — Launcher:** remove the runtime launcher in a copy of the lab, run with Gradle 9, and inspect `testRuntimeClasspath`. Why does `useJUnitPlatform()` not automatically replace the launcher dependency?

**Exercise 5 — Two classpaths:** compare `testCompileClasspath` and `testRuntimeClasspath`, locating the API, Engine, and Launcher. Why should `testImplementation` not be used as the sole resolved report?

**Exercise 6 — BOM:** given JUnit BOM `5.11.4`, explain why Platform Launcher resolves to version `1.11.4` instead of `5.11.4`, and what determines the final version.

**Exercise 7 — Scope boundaries:** move the JUnit API to `implementation` in a copy, and compare main `runtimeClasspath` before and after. Why is this configuration inappropriate when only `src/test/java` needs the API?

**Exercise 8 — Single test:** run `./gradlew test --tests example.CalculatorTest.rejectsDivisionByZero`. Which test is selected? Does the `--tests` option alter dependencies?

**Exercise 9 — Multi-project:** suppose a failure occurs in `:service:test`. Should you run `:service:dependencies --configuration testRuntimeClasspath` instead of the root report? Why?

### Short Questions

1. **Does `testImplementation` participate in test runtime?** Yes, not just compile.
2. **Does `testRuntimeOnly` help compile `@Test` annotations?** No.
3. **Can JUnit Platform run Jupiter tests without any engine?** No.
4. **Does `useJUnitPlatform()` automatically add JUnit libraries?** No.
5. **If test sources import the Mockito API, what is the appropriate scope?** `testImplementation`.
6. **Are JUnit dependencies in test scopes automatically published to a library's consumers?** No, under default test configuration.
7. **Where do you inspect all test runtime dependencies?** `testRuntimeClasspath`.
8. **Where are HTML and XML test reports located?** `build/reports/tests/test/` and `build/test-results/test/`.
9. **Do you need to put JUnit into `implementation` to run tests?** No.
10. **If you have a separate integrationTest suite, might it need separate runtime dependencies?** Yes; configure them per suite.

## 13. References

- **Gradle — Testing in Java & JVM Projects:** Test task, JUnit Platform, Jupiter, Vintage, launcher, and classpaths: https://docs.gradle.org/current/userguide/java_testing.html
- **Gradle — The Java Library Plugin:** `testImplementation`, `testRuntimeOnly` configurations and resolved classpaths: https://docs.gradle.org/current/userguide/java_library_plugin.html
- **Gradle — Creating Dependency Configurations:** declarable/resolvable/consumable, source sets: https://docs.gradle.org/current/userguide/declaring_configurations.html
- **Gradle — Building Java & JVM Projects:** Java dependency scopes: https://docs.gradle.org/current/userguide/building_java_projects.html
- **Gradle — Platforms (BOM):** constrained and aligned versions: https://docs.gradle.org/current/userguide/platforms.html
- **Gradle — Viewing Dependencies:** `dependencies`, `dependencyInsight`: https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html
- **Gradle — Upgrading to Gradle 9:** test classpath and Test task changes: https://docs.gradle.org/current/userguide/upgrading_major_version_9.html
- **JUnit 5 User Guide:** https://docs.junit.org/5.11.4/user-guide/
- **JUnit BOM 5.11.4 on Maven Central:** https://central.sonatype.com/artifact/org.junit/junit-bom/5.11.4

**Conclusion:** `testImplementation` is where you declare APIs that test code needs at compile time and runtime; `testRuntimeOnly` is where you declare engines, launchers, drivers, and plugins used only when the JVM executes tests. Choose scopes according to how each library is used, apply consistent JUnit BOM/versions, verify `testCompileClasspath` and `testRuntimeClasspath`, and run `./gradlew test` to validate.