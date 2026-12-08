# Configuring JUnit Platform and Test Engines in Gradle

## 1. Lesson Objectives

When migrating a Java project from JUnit 4 to JUnit Jupiter, errors often lie not in the `@Test` method itself, but in **how Gradle selects the test framework and which engines are present on the test runtime classpath**. A project may compile every class in `src/test/java` successfully yet the `test` task runs zero tests because an engine is missing, `useJUnit()` was used instead of `useJUnitPlatform()`, or filters excluded all tests.

JUnit Platform is not synonymous with JUnit Jupiter. In the JUnit 5 ecosystem:

- **JUnit Platform** is the foundation for discovering and launching test engines.
- **JUnit Jupiter** provides the programming model, annotations, assertions, extensions, and `junit-jupiter-engine` to run tests written with the Jupiter API.
- **JUnit Vintage** is the compatibility engine for running most JUnit 3/4 tests on the same JUnit Platform during migration.
- Other engines can also integrate with the Platform; not every test running on the Platform uses `org.junit.jupiter.api.Test`.

After this lesson, you will know how to:

1. Distinguish Platform, Launcher, engine API, Jupiter API, and the Vintage engine.
2. Configure `useJUnitPlatform()` in a Gradle `Test` task and place dependencies in the right scopes.
3. Align JUnit artifact versions with the JUnit BOM; avoid arbitrarily mixing incompatible Jupiter 5.x and Platform 1.x versions.
4. Write and run a **Java 17 + Gradle Kotlin DSL + JUnit Jupiter** example with standalone tests and parameterized tests.
5. Add JUnit 4 legacy tests and run them via Vintage **in the same Gradle `test` task**.
6. Filter by engine, tag, class, or method; understand when tests get excluded.
7. Diagnose `Cannot create Launcher without at least one TestEngine`, `No tests found`, `No tests discovered`, and a test runtime classpath missing an engine.
8. Organize multiple test suites, CI reports, and a safe migration workflow.

**Principle:** `useJUnitPlatform()` only **enables the Platform mechanism** for the `Test` task; one or more **TestEngine implementations must be present on the runtime classpath**, and test APIs must be present when compiling test sources.

## 2. Architecture: Gradle Test Task, Platform, Engines, and Test APIs

```text
Gradle Java plugin
    |
    +-- src/test/java -> compileTestJava
    |       |
    |       +-- testCompileClasspath
    |              junit-jupiter-api
    |              junit-jupiter-params
    |              (junit:junit for legacy JUnit 4)
    |
    +-- task test  [useJUnitPlatform()]
            |
            +-- testRuntimeClasspath
            |       junit-platform-launcher
            |       junit-platform-engine APIs
            |       junit-jupiter-engine       [TestEngine ID: junit-jupiter]
            |       junit-vintage-engine       [TestEngine ID: junit-vintage, optional]
            |       test classes + main classes + dependencies
            |
            +-- forked Test JVM
                    |
                    +-- JUnit Platform Launcher
                    |      discover / select / execute
                    |
                    +-- TestEngines via ServiceLoader
                           |
                           +-- Jupiter -> @Test, @ParameterizedTest, ...
                           |
                           +-- Vintage -> org.junit.Test JUnit 4/3
                           |
                           +-- Third-party engine if declared
```

**Reading the diagram accurately:** Gradle's `Test` task selects the `useJUnitPlatform()` framework adapter, and JUnit Platform discovers `TestEngine` implementations from the runtime classpath. Gradle does not automatically turn a JAR containing `@Test` annotations into a test engine. The compiler and the test process use **two classpaths with distinct roles**.

### 2.1. Artifacts to Distinguish

| Artifact / API | Where used? | Function |
| --- | --- | --- |
| `org.junit.jupiter:junit-jupiter-api` | `testImplementation` | `@Test`, `@BeforeEach`, `Assertions`, extension API |
| `org.junit.jupiter:junit-jupiter-params` | `testImplementation` | `@ParameterizedTest`, `@CsvSource`, parameterized test sources |
| `org.junit.jupiter:junit-jupiter-engine` | `testRuntimeOnly` | `TestEngine` implementation running Jupiter tests |
| `org.junit.jupiter:junit-jupiter` | `testImplementation` | Aggregator pulling in Jupiter API/params/engine for concise configuration |
| `org.junit.platform:junit-platform-launcher` | `testRuntimeOnly` | Launcher API/implementation used to discover and execute tests |
| `org.junit.platform:junit-platform-engine` | Usually transitive | `TestEngine` SPI and discovery model; **not a sufficient execution engine on its own** |
| `org.junit.vintage:junit-vintage-engine` | `testRuntimeOnly` | Engine running JUnit 3/4 test classes |
| `junit:junit:4.13.2` | `testImplementation` or `testCompileOnly` depending on migration | JUnit 4 annotations/assertions/runner APIs |
| `org.junit:junit-bom` | `platform(...)` | Synchronizes versions of Jupiter, Platform, and Vintage artifacts |

**Do not miswrite:** `org.junit.platform:junit-platform-engine` provides the **interface** for writing engines. Having the interface without `junit-jupiter-engine`/`junit-vintage-engine` or another engine still leaves the Platform with no implementation to execute tests.

### 2.2. An Engine ID Is Not Dependency Coordinates

- Jupiter engine ID: `junit-jupiter`.
- Vintage engine ID: `junit-vintage`.
- Jupiter engine Maven dependency: `org.junit.jupiter:junit-jupiter-engine`.
- Vintage engine Maven dependency: `org.junit.vintage:junit-vintage-engine`.

In `includeEngines("junit-jupiter")`, you must use the **engine ID**, not `"junit-jupiter-engine"` and not `"org.junit.jupiter:junit-jupiter-engine"`.

### 2.3. Not Everything With “JUnit” in Its Name Shares the Same Version

Using **JUnit 5.14.1** as a published example: Jupiter/Vintage artifacts use version **5.14.1**, while the corresponding JUnit Platform artifacts are constrained by the BOM at version **1.14.1**. Do not force all group IDs to the literal `5.14.1` — Platform has its own version line. Use `org.junit:junit-bom:5.14.1` so Gradle picks the right version correlation instead of guessing manually.

The version in this lesson is **a verified existing baseline**, not a claim that it is the latest release at all times. When upgrading versions, pick compatible BOM/plugin/Gradle Wrapper releases and verify on CI.

## 3. Minimal JUnit Jupiter Configuration with Gradle

### 3.1. Kotlin DSL `build.gradle.kts`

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
    testImplementation("org.junit.jupiter:junit-jupiter:5.14.1")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}
```

This concise form uses the **`junit-jupiter` aggregator**: that module transitively brings in the Jupiter API, parameterized support, and engine. Both Gradle docs and JUnit docs recommend adding the launcher explicitly on the test runtime classpath so you do not rely on whatever launcher version the IDE or build tool supplies implicitly.

When writing Java tests, only `src/test/java` needs the test APIs. Do not declare JUnit as `implementation` or `api` of the application if production code does not use it.

### 3.2. Groovy DSL `build.gradle`

```groovy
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

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.14.1'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

**Choose one DSL** matching your existing build; do not place `build.gradle` and `build.gradle.kts` side by side in the same project with duplicate configurations.

### 3.3. Meaning of `useJUnitPlatform()`

`tasks.named<Test>("test") { useJUnitPlatform() }` tells Gradle to use the JUnit Platform adapter instead of `useJUnit()` (for JUnit 3/4) or `useTestNG()`. It:

- Affects only the **specific `test` task** being configured.
- Enables discovery of Jupiter/Vintage/third-party engines available on the **test runtime classpath**.
- Enables filtering by tags and engine IDs.
- **Does not automatically add dependencies** and does not automatically download the Jupiter/Vintage engine.
- **Does not create test classes**, does not change source set paths, and does not guarantee any tests will be discovered.

If you have another `integrationTest` task, configure Platform separately for that task or use `tasks.withType<Test>().configureEach { useJUnitPlatform() }` when you want **all `Test` tasks** in the build to use Platform. Be careful with other plugins that have their own test frameworks.

## 4. Commonly Confused Gradle Scopes

| Configuration | Typical Contents | Role |
| --- | --- | --- |
| `testImplementation` | JUnit Jupiter API/aggregator, assertion libs, JUnit 4 API | Used to compile test sources; included in the runtime graph per Java plugin |
| `testRuntimeOnly` | Jupiter Engine, Vintage Engine, Platform Launcher | Needed only when running tests |
| `testCompileOnly` | An API needed only at compile time (e.g. JUnit 4 test API in a legacy setup where runtime is provided otherwise) | Does not guarantee the API exists at runtime |
| `testRuntimeClasspath` | `testImplementation` + `testRuntimeOnly` + test/main outputs... | Actual **resolvable classpath** of the Gradle Test worker |
| `testCompileClasspath` | Inputs for `compileTestJava` compilation | Having the API does not imply having the engine |
| `implementation` | Main program dependencies | Do not add test-only libs into the main app |

**Important:** `testImplementation` with the JUnit Jupiter aggregator brings the engine into runtime transitively, whereas with a split API setup `testImplementation("org.junit.jupiter:junit-jupiter-api")`, you must explicitly declare `testRuntimeOnly("org.junit.jupiter:junit-jupiter-engine")`. This is a very common cause of “tests compile but do not run”.

Adding `junit-platform-launcher` **without** adding any engine implementation is also insufficient. Conversely, adding `junit-jupiter-engine` while forgetting `useJUnitPlatform()` causes Gradle not to run Jupiter via that engine as expected.

## 5. Using the JUnit BOM to Avoid Mixing Versions

An explicit configuration per artifact:

```kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:5.14.1"))
    testImplementation("org.junit.jupiter:junit-jupiter-api")
    testImplementation("org.junit.jupiter:junit-jupiter-params")
    testRuntimeOnly("org.junit.jupiter:junit-jupiter-engine")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
```

Benefits:

- The Gradle BOM provides version constraints for `org.junit.jupiter`, `org.junit.platform`, and `org.junit.vintage`.
- No need to manually write `junit-platform-launcher:1.14.1` and risk mismatch when upgrading Jupiter.
- Clearly shows the engine is a **runtime dependency**, while `api` and `params` are **compile dependencies**.
- When adding Vintage, it can be declared without a version if the BOM includes a constraint for it.
- Reduces `NoSuchMethodError`/`NoClassDefFoundError` caused by JUnit modules having mismatched major/minor versions.

The JUnit Jupiter aggregator can also pull the BOM transitively via publisher metadata. In hands-on practice, using an **explicit BOM** helps learners clearly see version alignment, especially when managing both Jupiter and Vintage.

**Do not confuse JUnit BOM with Gradle version catalog:** a version catalog manages aliases and requested versions; a BOM participates in the dependency graph to align artifact versions. Both can coexist.

### 5.1. If Using a Version Catalog

In `gradle/libs.versions.toml`, for example:

```toml
[versions]
junit = "5.14.1"

[libraries]
junit-bom = { module = "org.junit:junit-bom", version.ref = "junit" }
junit-jupiter-api = { module = "org.junit.jupiter:junit-jupiter-api" }
junit-jupiter-params = { module = "org.junit.jupiter:junit-jupiter-params" }
junit-jupiter-engine = { module = "org.junit.jupiter:junit-jupiter-engine" }
junit-platform-launcher = { module = "org.junit.platform:junit-platform-launcher" }
```

Then in `build.gradle.kts`:

```kotlin
dependencies {
    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter.api)
    testImplementation(libs.junit.jupiter.params)
    testRuntimeOnly(libs.junit.jupiter.engine)
    testRuntimeOnly(libs.junit.platform.launcher)
}
```

This pattern is an **alternative** to the previous dependencies block; do not paste both. Note that TOML aliases become subgroup accessors; if the project already has conflicting aliases, choose clearer names. A catalog does not automatically apply an engine or `useJUnitPlatform()`; that still belongs in the test task.

## 6. Standalone Lab: Java 17, JUnit Jupiter, and Engines

This is a demo that **runs when you have Gradle Wrapper, JDK 17, and Maven Central**. No real application code, database, or external service is needed. Files must be placed at the exact paths.

### 6.1. Project Structure

```text
junit-engines-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    ├── main/java/example/math/Calculator.java
    └── test/java/example/math/CalculatorTest.java
```

If a new project does not yet have a Wrapper, generate it using a temporarily installed Gradle to run `gradle wrapper`, then commit all four Wrapper files. From then on, always use `./gradlew` on Unix or `.\gradlew.bat` on Windows. Maven Central is used to download JUnit on the first run or when artifacts are not yet cached.

`settings.gradle.kts`:

```kotlin
rootProject.name = "junit-engines-lab"
```

### 6.2. Complete `build.gradle.kts` of the Demo

```kotlin
import org.gradle.api.tasks.testing.Test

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
    // BOM aligns Jupiter (5.14.1) and Platform (1.14.1).
    testImplementation(platform("org.junit:junit-bom:5.14.1"))

    // API used when compiling tests.
    testImplementation("org.junit.jupiter:junit-jupiter-api")
    testImplementation("org.junit.jupiter:junit-jupiter-params")

    // Actual engine and launcher used at test runtime.
    testRuntimeOnly("org.junit.jupiter:junit-jupiter-engine")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.named<Test>("test") {
    useJUnitPlatform()

    testLogging {
        events("passed", "failed", "skipped")
        showStandardStreams = true
    }
}
```

**Explanation:**

- `java` is a Gradle core plugin creating source sets, `testImplementation`/`testRuntimeOnly` configurations, and the `test` task.
- `java.toolchain=17` selects the JDK compiler/default test launcher via the Java plugin. It does not force the Gradle Daemon itself to run on JDK 17.
- `testImplementation(platform(...))` adds the JUnit BOM; versions for the JUnit artifacts can be omitted in dependency declarations.
- `junit-jupiter-api` contains `org.junit.jupiter.api.Test`; `junit-jupiter-params` contains `ParameterizedTest`/`CsvSource`.
- `junit-jupiter-engine` is the actual **runtime engine**. `junit-platform-launcher` brings the matching Launcher version into the runtime graph.
- `useJUnitPlatform()` tells the `test` task to run discovery and execution through Platform.
- `testLogging` shows `PASSED`/`FAILED`/`SKIPPED` and test standard output; exact output formatting depends on the Gradle console version.

### 6.3. Production Source: `Calculator.java`

File `src/main/java/example/math/Calculator.java`:

```java
package example.math;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }
}
```

`Math.addExact` is a Java API available since Java 8; here it simply performs addition with integer overflow checking, with no JUnit or external framework dependencies.

### 6.4. Jupiter Source: `CalculatorTest.java`

File `src/test/java/example/math/CalculatorTest.java`:

```java
package example.math;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CalculatorTest {

    @Test
    @Tag("fast")
    void addsTwoNumbers() {
        assertEquals(5, Calculator.add(2, 3));
        System.out.println("JUPITER_ENGINE_OK");
    }

    @ParameterizedTest
    @Tag("fast")
    @CsvSource({
        "1, 2, 3",
        "4, 5, 9"
    })
    void addsParameterized(int a, int b, int expected) {
        assertEquals(expected, Calculator.add(a, b));
    }

    @Test
    @Tag("slow")
    void stillRunsByDefault() {
        assertEquals(0, Calculator.add(-1, 1));
        System.out.println("SLOW_TEST_OK");
    }
}
```

**Why have both `@Test` and `@ParameterizedTest`?** The Jupiter engine supports both test styles. A `ParameterizedTest` with two `CsvSource` rows produces **two executions** in reports. `@Tag("fast")`/`@Tag("slow")` illustrate filtering and **do not cause Gradle to skip tests automatically** unless include/exclude tags are configured.

The test class has package-private visibility and the methods do not need `public` — which Jupiter allows. This **differs from traditional JUnit 4**, which usually required `public` test classes and methods with the default runner.

### 6.5. Run Commands and Output

Linux/macOS:

```bash
./gradlew --version
./gradlew clean test
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat clean test
```

When the build and JUnit resolution succeed, the `test` task executes **four test invocations** (1 `addsTwoNumbers` + 2 runs of `addsParameterized` + 1 `stillRunsByDefault`), with no test failures.

Because `showStandardStreams = true` is enabled, test output includes the two lines printed by the program, typically under Gradle's `STANDARD_OUT` labels:

```text
JUPITER_ENGINE_OK
SLOW_TEST_OK
```

**Do not claim these are the only two lines in the entire console:** Gradle prints tasks, reports, and build status; the order of the two test lines may depend on test runner scheduling. If tests pass, the overall result is `BUILD SUCCESSFUL`; JUnit engines are resolved from the task's runtime classpath.

### 6.6. Inspecting Reports

```text
build/
├── reports/tests/test/index.html
└── test-results/test/
    ├── TEST-example.math.CalculatorTest.xml
    └── binary/...
```

Names and XML splitting may vary slightly across Gradle versions; `build/reports/tests/test/index.html` and `build/test-results/test` are **common default paths** for the Java `test` task. Open the HTML report to see each method/parameterized invocation, timing, failures, and stdout if present.

XML reports are useful for CI and test visualization. **An existing HTML report does not prove fresh tests ran in the most recent build**; check timestamps and task outcomes, and use `clean test` or `--rerun-tasks test` when diagnosing.

## 7. Distinguishing the Jupiter Engine and Vintage Engine During Migration

When a codebase still has JUnit 4 tests, replacing `useJUnit()` with `useJUnitPlatform()` **without adding the Vintage engine** causes most JUnit 4 tests not to be discovered by the Jupiter engine. Because:

- `org.junit.Test` (JUnit 4) and `org.junit.jupiter.api.Test` (Jupiter) are **two different annotations**.
- The Jupiter engine handles Jupiter tests and does not recognize JUnit 4 test methods automatically.
- Vintage is a separate engine that recognizes JUnit 3/4 test conventions when the corresponding APIs are on the classpath.

### 7.1. Adding Vintage to the Demo

Keep `build.gradle.kts` from Section 6 and only add **two dependencies** to the `dependencies` block:

```kotlin
// For JUnit 4 test sources.
testImplementation("junit:junit:4.13.2")

// Engine for the Platform to discover/run JUnit 4 tests.
testRuntimeOnly("org.junit.vintage:junit-vintage-engine")
```

The `org.junit:junit-bom:5.14.1` already in the demo provides the version for `junit-vintage-engine`. Version `4.13.2` of `junit:junit` is **not** part of those JUnit 5 artifact constraints, so it must be specified explicitly.

**In a Gradle project that only needs to compile the JUnit 4 API**, people sometimes use `testCompileOnly("junit:junit:4.13.2")` and rely on the Vintage engine pulling in JUnit 4 at runtime. However, for learners and straightforward migrations, using `testImplementation` is clearer so both compile and runtime have a stable API.

### 7.2. Adding `LegacyCalculatorTest.java`

Create `src/test/java/example/math/LegacyCalculatorTest.java`:

```java
package example.math;

import org.junit.Test;

import static org.junit.Assert.assertEquals;

public class LegacyCalculatorTest {

    @Test
    public void legacyAddition() {
        assertEquals(7, Calculator.add(3, 4));
        System.out.println("VINTAGE_ENGINE_OK");
    }
}
```

This is a **genuine JUnit 4 test**: importing `org.junit.Test` and `org.junit.Assert`, with a `public` class and method following JUnit 4 runner conventions. `org.junit.jupiter.api.Test` is not used in this file.

Run:

```bash
./gradlew clean test
```

When both Jupiter and Vintage engines are on `testRuntimeClasspath`, Gradle Platform can run **5 test invocations**: 4 from `CalculatorTest` and 1 from `LegacyCalculatorTest`. With standard streams enabled, you will also see:

```text
VINTAGE_ENGINE_OK
```

Do not rely on print order relative to Jupiter tests. Both engines run **within the same Gradle `Test` task**, though this does not mean Gradle automatically migrates JUnit 4 annotations to Jupiter.

### 7.3. Knowing Vintage's Limitations

Vintage exists for **migration** and running legacy tests, not as a guarantee that every JUnit 4 extension/runner is perfectly compatible across all ecosystem versions. In particular, custom runners, `@RunWith`, Rules, Categories, Spring/Mockito extensions, and JUnit 4.12+ API behaviors may require separate verification.

If a project wants to retire JUnit 4:

1. Count remaining JUnit 4 classes.
2. Migrate `org.junit.Test` to `org.junit.jupiter.api.Test`, updating lifecycle annotations and assertions.
3. Replace JUnit 4 Rules/Runners with Jupiter extensions where appropriate.
4. Remove unused Java/JUnit 4 dependencies.
5. Remove the Vintage engine from `testRuntimeOnly`.
6. Run the entire suite and verify test counts did not drop unexpectedly.

Do not remove Vintage just because `BUILD SUCCESSFUL` appears: if the test task stops discovering JUnit 4 classes, the build may still report success while coverage drops.

## 8. Filtering by Test Engine

When **both engines exist**, you can choose Jupiter-only in a task:

```kotlin
tasks.named<Test>("test") {
    useJUnitPlatform {
        includeEngines("junit-jupiter")
    }
}
```

Or Vintage-only:

```kotlin
tasks.named<Test>("test") {
    useJUnitPlatform {
        includeEngines("junit-vintage")
    }
}
```

These are **alternative options**; do not paste both `includeEngines` calls if you only want one engine. If you omit `includeEngines` and `excludeEngines`, JUnit Platform defaults to using **all engines on the test runtime classpath** matching the discovery selectors and filters.

**Note:** writing `includeEngines("junit-vintage")` does not automatically download Vintage. If `junit-vintage-engine` is not declared, the filter will not conjure up an engine. If the engine is declared but there are no JUnit 4 tests, the task may discover 0 tests.

### 8.1. Filtering by Engine vs. Filtering by Test Class

- `includeEngines("junit-jupiter")`: restricts the **type of `TestEngine`** used.
- `--tests example.math.CalculatorTest`: Gradle filters **test classes/methods** via test filter.
- `includeTags("fast")`: JUnit Platform/Jupiter filters **test descriptors carrying the matching tag**.
- `test.include("**/*Test.class")`: Gradle filters **class files**, potentially excluding classes by pattern.
- `excludeEngines("junit-vintage")`: excludes the Vintage engine from discovery/execution without removing the dependency from the classpath.

Do not replace `includeEngines` with `--tests junit-jupiter`. An engine is not a test class name.

### 8.2. Running Both Jupiter and Vintage During Migration

In the default `test` task:

```kotlin
tasks.named<Test>("test") {
    useJUnitPlatform()
}
```

Do not add an engine filter; both engines are selected when present and applicable. Use the test count from the report as a baseline and verify that legacy JUnit 4 tests are still executed.

## 9. Filtering by Tag: `@Tag` and Gradle `includeTags`/`excludeTags`

JUnit Jupiter provides `@Tag`:

```java
@Test
@Tag("fast")
void quicklyChecksSum() {
    assertEquals(3, Calculator.add(1, 2));
}
```

This is an **illustrative snippet inside a Jupiter test class** that already imports `Test`, `Tag`, and `Assertions`; it is not a standalone Java file.

To run only fast tests, replace `useJUnitPlatform()` in the demo with:

```kotlin
tasks.named<Test>("test") {
    useJUnitPlatform {
        includeTags("fast")
    }
}
```

In the Section 6 demo, this is expected to run `addsTwoNumbers` and both invocations of `addsParameterized`, **without running** `stillRunsByDefault` because it carries the `slow` tag. If Vintage is added later, normal JUnit 4 tests do not automatically have `@Tag("fast")`, so they are not selected by this filter either.

To exclude `slow` while running untagged tests:

```kotlin
tasks.named<Test>("test") {
    useJUnitPlatform {
        excludeTags("slow")
    }
}
```

Differences:

- `includeTags("fast")` selects only tests having the `fast` tag according to tag inheritance/filtering rules.
- `excludeTags("slow")` keeps tests not carrying `slow`, including untagged tests (unless excluded by another filter).
- Without filters, both `fast` and `slow` run.
- Class-level `@Tag` can be inherited in the Jupiter model; a tag is not a Gradle task group.
- JUnit Platform also supports **tag expressions**, such as `"fast & !integration"`, when using the appropriate API/version.
- Other engines may have different tag mechanisms; do not assume Jupiter's `@Tag` annotation applies to every engine.

### 9.1. Filtering Multiple Tags

Example of a task allowing only `smoke` or `fast` while excluding `flaky`:

```kotlin
tasks.named<Test>("test") {
    useJUnitPlatform {
        includeTags("fast | smoke")
        excludeTags("flaky")
    }
}
```

`fast | smoke` is a tag expression, **not the name of a single tag**. JUnit Platform interprets operators `|`, `&`, and `!` according to the tag expressions specification.

To run “all tests except integration”, set `excludeTags("integration")` or design a separate integration suite task. Do not rely solely on package/directory renaming for grouping when the project can use tags more clearly.

### 9.2. Test Class/Method Filtering via Command Line

Linux/macOS:

```bash
./gradlew test --tests example.math.CalculatorTest
./gradlew test --tests example.math.CalculatorTest.addsTwoNumbers
./gradlew test --tests '*CalculatorTest'
```

PowerShell:

```powershell
.\gradlew.bat test --tests example.math.CalculatorTest
.\gradlew.bat test --tests example.math.CalculatorTest.addsTwoNumbers
.\gradlew.bat test --tests "*CalculatorTest"
```

`--tests` is a filter of the **Gradle `Test` task** and requires no source file edits. For parameterized or dynamic tests, Gradle/JUnit Platform may use display names or descriptors, making filtering a specific method more complex than a normal test method. In those cases, filtering by class or `@Tag` is usually more reliable.

**Important:** the `--tests` filter combines with filters already configured in the build. If the build already has `includeTags("fast")` and you select a method tagged only `slow`, the result may be **no matching tests**, not that `--tests` was ignored.

## 10. Configuring JUnit Platform via `junit-platform.properties`

Some JUnit Platform/Jupiter behaviors do not have a corresponding DSL inside `useJUnitPlatform()`. JUnit supports a configuration file:

```text
src/test/resources/junit-platform.properties
```

Example:

```properties
junit.jupiter.testinstance.lifecycle.default = per_method
junit.jupiter.execution.parallel.enabled = false
junit.jupiter.displayname.generator.default = org.junit.jupiter.api.DisplayNameGenerator$Standard
```

The file is placed onto `testRuntimeClasspath` by the Java plugin via test resources; the Platform finds it automatically. In the Java 17 demo, creating this file is not required to run the default tests; it illustrates where to keep **framework configuration parameters**.

You can pass corresponding parameters via `Test.systemProperty(...)`:

```kotlin
tasks.named<Test>("test") {
    useJUnitPlatform()
    systemProperty(
        "junit.jupiter.execution.parallel.enabled", "false"
    )
}
```

**Prefer one authoritative source for each parameter**. If the same key is set in multiple places (Gradle system property, `junit-platform.properties`, Launcher configuration), JUnit has its own precedence rules; when debugging, inspect the actual override path rather than checking only one file.

### 10.1. Test Lifecycle

`per_method` (the default) creates a new test class instance for each test invocation in Jupiter. `per_class` reuses one instance across multiple methods in a class, enabling non-static `@BeforeAll`, but also introducing the risk of shared mutable state or races when running in parallel.

If enabling parallel execution:

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
```

you must ensure tests are thread-safe and do not share databases, files, or system properties without synchronization. **`junit.jupiter.execution.parallel.enabled` is not synonymous with `Test.maxParallelForks`**: one controls **threads inside the JUnit engine**, while the other controls **the number of Gradle JVM worker processes**.

### 10.2. Do Not Duplicate Multiple Copies of `junit-platform.properties`

If multiple modules or libraries on the runtime classpath contain `junit-platform.properties`, JUnit Platform may warn or pick one resource according to classloader order, causing unpredictable configuration. Maintain a clear policy in each suite's test resources, or use test system properties governed by a convention plugin.

## 11. Other Test Engines: Platform Is Not Just Jupiter and Vintage

JUnit Platform defines the `TestEngine` SPI. External engine implementations can discover and execute other frameworks or test descriptors as long as they are compatible with the Platform API.

Examples:

- **Spock 2.x** uses a JUnit Platform engine for Spock specifications.
- A custom or internal test engine can implement the `TestEngine` SPI to be discovered by Gradle's `Test` task.
- The JUnit Platform Suite Engine can run suite selectors and declarations when the necessary artifacts and engines are present.

**General rule:** the engine must be on `testRuntimeClasspath`, be compatible with the Platform/Launcher APIs, have its descriptor properly registered, and the framework must have complete compile/runtime dependencies. Never assume “JUnit Platform” only means Jupiter.

With JUnit Platform Suite, you can declare `@Suite` and selectors via `junit-platform-suite` modules; this is a suite organization model **different from** `@Tag` filters written directly on a Gradle task. When adding the suite engine, check that tests are not executed twice—once by the suite and once by direct engine discovery—if the configuration permits both.

### 11.1. ID Conflicts or API Version Mismatches

If two engine implementations share the same `getId()` or an engine was compiled against an incompatible Platform API, the Launcher may fail during initialization or discovery. The fix is to remove the duplicate engine, align BOM/framework dependencies, inspect `testRuntimeClasspath`, and check release notes; do not disable fail-on-no-tests to hide the error.

### 11.2. Verifying an Engine Was Loaded

When diagnosing:

```bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency junit-jupiter-engine --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency junit-platform-launcher --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency junit-vintage-engine --configuration testRuntimeClasspath
```

In the initial demo without Vintage, the `dependencyInsight` report for Vintage may return no results — **that is correct** for a Jupiter-only setup. If an engine was added yet tests still do not run, check filters, source classes, plugins, and the `Test` task classpath.

**Dependency reports reflect the module graph**; they do not directly prove the test engine discovered any tests. You must run the tests and inspect reports/XML/logs to conclude.

## 12. Test Discovery, Execution, and Reporting Are Three Distinct Phases

```text
src/test/java sources
      |
      v
compileTestJava   [compilation]
      |
      v
Test worker JVM started   [runtime]
      |
      v
Platform Launcher finds engines
      |
      v
Engines discover test descriptors
      |
      +-- 0 tests -> no discovered tests / filtering / NO-SOURCE
      |
      v
Engines execute selected test invocations
      |
      +-- PASSED / FAILED / ABORTED / SKIPPED
      |
      v
Gradle test results XML + HTML, CI reporting
```

Different failure scenarios:

- `compileTestJava FAILED` because `import org.junit.jupiter.api.Test` does not exist: **test compile classpath is missing the API**.
- `test` fails to launch due to missing Launcher or engine: **test runtime classpath/framework configuration**.
- Gradle reports `NO-SOURCE`: corresponding source/test classes may be absent; **does not prove the engine ran properly**.
- `test` runs but 0 discovered: problem with filters, annotations, engine, or class layout.
- Tests discovered and executed, then fail assertion: **code/test behavior**, not a missing engine.
- Task `UP-TO-DATE`: Gradle may skip running the test JVM in this invocation because inputs/outputs are unchanged; use `--rerun-tasks` to observe execution.
- Tests pass yet CI reports do not appear: may be XML/reporting paths, CI configuration, or the test task was not invoked.

## 13. `No tests found` and `No tests discovered`: Proper Diagnosis

When encountering “No tests found for given includes”:

1. Confirm the Gradle `Test` task belongs to the right project/source set: `./gradlew projects`, `./gradlew :app:tasks --all`.
2. Verify sources are in `src/test/java` and `compileTestJava` runs.
3. Check the annotation import: Jupiter `org.junit.jupiter.api.Test` or JUnit 4 `org.junit.Test`?
4. Check `useJUnitPlatform()` or the suite DSL.
5. Check whether `testRuntimeClasspath` contains `junit-jupiter-engine`/`junit-vintage-engine` as needed.
6. Check whether `--tests`, `includeTags`/`excludeTags`, or `includeEngines`/`excludeEngines` inadvertently excluded the tests.
7. Run tests with the minimal meaningful filter and inspect HTML/XML reports.
8. If the project uses a custom `Test` task, check `testClassesDirs`, `classpath`, and the associated source set.

**Distinguish two failure modes:**

- `Test.filter.failOnNoMatchingTests` controls failing when **test filtering** requests tests that cannot be found.
- `Test.failOnNoDiscoveredTests` (`Property<Boolean>` in current Gradle, defaulting to `true` when test sources exist) controls the case where **test sources exist but the Platform discovers zero tests**.

Configuration example:

```kotlin
tasks.named<Test>("test") {
    useJUnitPlatform()
    failOnNoDiscoveredTests.set(true)
    filter {
        isFailOnNoMatchingTests = true
    }
}
```

This is a **configuration snippet for Gradle versions supporting `failOnNoDiscoveredTests`**; check your Wrapper if using an older build. Do not turn on both flags hoping they will **create tests** — they only ensure silent failures are prevented.

**Do not** fix `No tests found` by setting both to `false` in CI. Doing so can allow an empty test suite to report success.

### 13.1. `scanForTestClasses` Does Not Fix Platform Issues

According to Gradle documentation, when using **JUnit Platform**, only `includes`/`excludes` patterns are used for test classes; `scanForTestClasses` does not operate the same way as with JUnit 3/4 detection. Do not repeatedly toggle `scanForTestClasses` to locate Jupiter tests. Instead, verify the engine, annotations, and actual selectors/filters.

### 13.2. Class Names Do Not Have to End with `Test`

JUnit Jupiter can discover test methods in a package-private class like `CalculatorTest`; by default, do not rely solely on a `Test` suffix when analyzing engine discovery. However, a build with **custom Gradle include patterns**, filters, or tools might only run class names matching a convention. Read the actual source sets and `test` configuration.

## 14. Diagnosing Runtime Classpath and Engine Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Cannot create Launcher without at least one TestEngine` | Launcher present but no compatible engine implementation | Add `junit-jupiter-engine`/`junit-vintage-engine` or the right aggregator |
| `TestEngine with ID 'junit-jupiter' failed to discover tests` | API/engine/launcher mismatch, classpath, initialization error | Align BOM and inspect `--stacktrace`/root cause |
| `NoClassDefFoundError: ...junit/platform/...` | Missing or mismatched JUnit Platform module at runtime | Inspect `testRuntimeClasspath`/`dependencyInsight`, BOM |
| Jupiter `@Test` compiles but is ignored | Forgot `useJUnitPlatform()` or missing Jupiter engine | Enable Platform and add runtime engine |
| JUnit 4 tests stop running after switching to Platform | Missing Vintage engine, JUnit 4 API removed | Add `junit-vintage-engine` and JUnit 4 API during migration |
| `No tests found for given includes` | Wrong `--tests` pattern or combined with tag/engine filters | Remove temporary filters, run at class level, check names/packages |
| Tests report `NO-SOURCE` | No compiled test classes in source set | Check `src/test/java`, `compileTestJava`, task |
| Test class has Jupiter annotation but Gradle still expects JUnit 4 | Task has not selected the Platform adapter | Check `useJUnitPlatform()` on the right `Test` task |
| `junit-platform-engine` present yet no tests run | Only the SPI is present, no implementation | Add `junit-jupiter-engine` or another engine |
| A module pulls a different JUnit Platform 1.x version | Version alignment broken in dependency graph | Enable BOM properly, use `dependencyInsight` and constraints |
| Tests run in IDE but not via Gradle CLI | IDE runner/classpath differs from Gradle `Test` task | Select Gradle runner, compare `testRuntimeClasspath` |
| `failOnNoDiscoveredTests` detects 0 tests | Engine/filters/configuration leave suite empty | Verify tests actually exist and inspect filters |
| Vintage runs but a custom JUnit 4 runner fails | Incompatible Runner/Rules or framework integration | Keep separate JUnit 4 runner during migration or update extension |
| JUnit Jupiter `@Tag` filter does not behave as expected | `@Tag` only applies to Jupiter tests; other engines have different semantics | Check actual engine/tag descriptors |
| `Test worker exited unexpectedly` | JVM args/heap/agent/native crash or framework crash | `--info`/`--stacktrace`, test logs, worker JVM settings |
| Using `includeEngines("junit-vintage")` with only Jupiter tests | No tests for the selected engine | Remove filter or ensure Vintage tests and engine runtime exist |
| CI runs 0 tests after migration yet stays green | Fail-on-no-tests disabled or custom tasks not run | Enable fail flags, verify test counts, gate HTML/XML reports |

### 14.1. Short Command Workflow When Tests Go Missing

```bash
./gradlew --version
./gradlew clean compileTestJava
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency junit-jupiter-engine --configuration testRuntimeClasspath
./gradlew test --rerun-tasks --info
./gradlew test --tests example.math.CalculatorTest --stacktrace
```

On Windows, replace `./gradlew` with `.\gradlew.bat`. A multi-project build requires scoped paths like `:module:test` and `:module:dependencies`. Do not use the root test report to conclude all subprojects ran if only one subproject task was invoked.

When discovery errors occur, read the **root cause** in the stack trace before increasing memory or renaming tests. Many errors stem from dependency or Platform API conflicts rather than test assertions.

## 15. JVM Test Suite Plugin vs. `tasks.named<Test>("test")`

Modern Gradle provides the **JVM Test Suite** model for declaring test suites clearly:

```kotlin
plugins {
    java
}

testing {
    suites {
        named<JvmTestSuite>("test") {
            useJUnitJupiter("5.14.1")
        }
    }
}
```

This is an **alternative configuration approach** to the manual demo; do not stack both if it causes duplicate version or framework settings. The `java` plugin provides the related DSL types in modern builds. `useJUnitJupiter("5.14.1")` configures the Jupiter framework for the suite using Gradle's mechanism, reducing manual dependency and framework boilerplate.

Distinguish clearly:

- Gradle **`JvmTestSuite`** manages the **source set, task, and dependencies of a suite** (e.g., unit vs. integration).
- JUnit Platform **`TestEngine`** executes test descriptors inside the task provided by Gradle.
- JUnit Platform **Suite Engine** executes `@Suite` annotations and selectors under JUnit Platform.

These three uses of “suite”/“engine” operate at three different layers; do not use `@Suite` expecting it to create a Gradle `integrationTest` task.

### 15.1. Separating Unit and Integration Tests

A system may use `src/test/java` for unit tests and `src/integrationTest/java` for integration tests. Instead of relying solely on tags:

- Create an `integrationTest` JVM test suite via `testing.suites.register<JvmTestSuite>("integrationTest")` per Gradle docs.
- Choose `useJUnitJupiter(...)` for that suite or configure `Test.useJUnitPlatform()` on target tasks.
- Declare integration dependencies and runtime classpath separately.
- Make `check` depend on the integration test task when policy requires it.
- Do not assume custom suites **run automatically** when invoking `./gradlew test`.
- Keep output reports separate so CI knows which suites passed or failed.

An architectural pattern that **must be placed inside a project with Java/JVM Test Suite support**:

```kotlin
testing {
    suites {
        register<JvmTestSuite>("integrationTest") {
            useJUnitJupiter("5.14.1")
            dependencies {
                implementation(project())
            }
            targets {
                all {
                    testTask.configure {
                        shouldRunAfter(tasks.named("test"))
                    }
                }
            }
        }
    }
}

tasks.named("check") {
    dependsOn(testing.suites.named("integrationTest"))
}
```

This is an **architectural pattern to integrate into a real project**, not a complete runnable build script. When configuring JVM Test Suite, verify the API of your Gradle Wrapper, the `src/integrationTest/java` source set, tasks, and dependency graph. Custom suites have their own dependency inheritance behavior and do not inherit all of unit tests' `testImplementation` by default.

### 15.2. When Is One `test` Task Enough?

For a small library where all tests use Jupiter and have no isolation requirements, the manual configuration in Section 6 is sufficient:

```kotlin
tasks.named<Test>("test") {
    useJUnitPlatform()
}
```

When integration, migration, or compatibility matrices are needed, create additional suites or separate `Test` tasks for explicit purposes; avoid simply applying `includeTags` multiple times on one task and treating them as independent suites.

## 16. Test Lifecycle, Extensions, Parameterized, and Dynamic Tests

### 16.1. Jupiter Lifecycle Annotations

Jupiter uses:

```java
@BeforeEach
void prepare() {
    // Prepare fixture for each invocation.
}

@AfterEach
void cleanup() {
    // Clean up fixture after each invocation.
}
```

This is a **method pattern inside a Jupiter test class**, requiring imports `org.junit.jupiter.api.BeforeEach` and `AfterEach`. They are distinct from JUnit 4's `org.junit.Before`/`After`. `@BeforeAll`/`@AfterAll` have static/non-static rules depending on `PER_METHOD` or `PER_CLASS` lifecycle and should not be substituted blindly when cleaning a database once without considering concurrency.

### 16.2. Jupiter Extensions Are Not Engines

An extension implements Jupiter's `Extension` SPI, such as `BeforeEachCallback` or `ParameterResolver`, and **runs inside the Jupiter engine**. It is not a standalone JUnit Platform `TestEngine`. Register it with `@ExtendWith` or configured auto-detection.

For instance, `@ExtendWith(SomeExtension.class)` is only valid if the extension class is on the test classpath. Attaching an extension cannot fix a missing `junit-jupiter-engine`.

### 16.3. Parameterized Tests

`@ParameterizedTest` + `@CsvSource`, `@MethodSource`, or `@ValueSource` requires `junit-jupiter-params`. The demo already includes `params` in `testImplementation`.

If compilation fails to find `org.junit.jupiter.params.ParameterizedTest`, add `junit-jupiter-params` to the compile classpath (or use the Jupiter aggregator). When a method produces multiple invocations, CI report counts can exceed the number of `@Test` methods. Do not mistake this for running a duplicate engine.

### 16.4. Dynamic Tests and Factories

Jupiter `@TestFactory` can return `DynamicTest` instances or streams. They are discovered and executed under Jupiter's model; display names and reporting may differ from static methods. When filtering via Gradle `--tests` at the method level, check your Gradle/JUnit versions because dynamic descriptor matching differs from regular test methods.

Do not use a Jupiter test method to “create new Gradle tasks”: test discovery and execution happen **inside the Test worker**, after Gradle's configuration phase.

## 17. Parallel Execution, Isolation, and Performance

There are **two independent levels of parallelism**:

| Level | Controlled By | Execution |
| --- | --- | --- |
| Gradle Test task forks | `maxParallelForks`, `forkEvery` | Multiple JVM worker processes, each with its own classloader/test runtime |
| JUnit Jupiter parallel execution | `junit.jupiter.execution.parallel.enabled` and mode settings | Multiple test executions/threads **inside** the JUnit Platform engine |

A Gradle `Test` task configuration:

```kotlin
tasks.named<Test>("test") {
    useJUnitPlatform()
    maxParallelForks = 2
    maxHeapSize = "768m"
    systemProperty("app.env", "test")
}
```

A `src/test/resources/junit-platform.properties` file can enable Jupiter parallel execution separately:

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
```

If both are enabled, **multiple worker JVMs, each running multiple test threads**, can be active, increasing CPU/RAM load and race risk. Do not turn both on merely because tests run faster on a laptop; verify test isolation, CI resources, database ports/files, and locks.

### 17.1. The Test Worker JVM Is Not the Gradle Daemon JVM

The `Test` task runs tests in a separate forked JVM. `maxHeapSize`/`jvmArgs` on `Test` govern the test worker, not `org.gradle.jvmargs` of the Gradle Daemon. The Java toolchain selects `javaLauncher` for the worker; JUnit engines are simply libraries inside that process. Changing the Gradle Daemon's JDK will not fix an engine version mismatch on `testRuntimeClasspath`.

### 17.2. Do Not Use `forkEvery=1` as a Cure-All

`forkEvery` can help isolate leaks or static global state at the cost of startup time; it does not fix a classpath missing an engine, does not fix a Jupiter/Vintage version mismatch, and does not make a test framework thread-safe. Prefer fixing test fixtures and state management.

## 18. CI, Reporting, and Verifying No Tests Are Lost

For the Jupiter-only demo, a basic pipeline:

```bash
./gradlew --version
./gradlew --dependency-verification strict clean test
./gradlew test --rerun-tasks --info
```

`--dependency-verification strict` is **only suitable when the build already has verification metadata fully set up**; a brand-new demo without `gradle/verification-metadata.xml` does not need it immediately. In a learning environment, the core command is:

```bash
./gradlew clean test
```

In real-project CI:

1. Pin the **Gradle Wrapper** and JDK/toolchains; avoid runners with an implicit differing Java environment.
2. Resolve and verify JUnit dependencies with a BOM; never manually mix platform/engine versions.
3. Generate XML/HTML test reports for CI ingestion; publish test results as artifacts.
4. Enable failure when **test sources exist but zero tests are discovered** to prevent false-green builds.
5. During Vintage → Jupiter migration, compare **test invocation counts** and coverage before and after.
6. Separate integration test suites when dedicated infrastructure is involved, avoiding running database/network tests inside the unit suite.
7. Cap parallel forks/threads according to CI quotas to prevent flaky tests.
8. Never put secrets in test system properties, logs, or standard output.
9. Upgrade Gradle/JUnit/IDE versions via reviewed PRs; re-verify discovery, engine behavior, and classpaths.
10. If the project has `junit-platform.properties`, commit and review it as part of test behavior.

### 18.1. Do Not Rely on a Single Signal

- `BUILD SUCCESSFUL` does not prove all tests ran properly if filters/suites are misconfigured.
- `compileTestJava UP-TO-DATE` does not mean `test` ran.
- `test SKIPPED/NO-SOURCE` is not “all passed”.
- A class inside `src/test/java` is not guaranteed to be discovered by the Jupiter/Vintage engine.
- Running one class successfully with `--tests` does not prove the remaining classes ran.
- Having an engine on `testRuntimeClasspath` does not mean tests were discovered; inspect reports.
- Passing tests in an IDE does not guarantee Gradle CLI/CI uses the same launcher and engines.

## 19. End-to-End Debugging Workflow

**Step 1 — Check Gradle and JDK:**

```bash
./gradlew --version
./gradlew javaToolchains
```

If the JVM fails to start, resolve Gradle/Java compatibility first before looking at JUnit discovery.

**Step 2 — Identify the Right Project and Task:**

```bash
./gradlew tasks --all
./gradlew test --dry-run
```

For multi-project builds, use `./gradlew :module:tasks --all` and `./gradlew :module:test`. `--dry-run` only shows the task graph and **does not execute JUnit**.

**Step 3 — Check Test Sources:**

```bash
./gradlew clean compileTestJava
```

If Java compilation fails, check annotations/imports, `testImplementation`, and source sets. Compiler success only proves the compile API is sufficient.

**Step 4 — Check the Runtime Graph:**

```bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency junit-jupiter-engine --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency junit-platform-launcher --configuration testRuntimeClasspath
```

Verify the right engine artifacts, BOM constraints, versions, and runtime-only dependencies. Do not routinely replace `testRuntimeOnly` with `implementation`.

**Step 5 — Check `useJUnitPlatform()` and Filters.** Is any plugin or convention logic overriding `useJUnit()` or adding `includeTags`/`includeEngines`? Is `--tests` present in the CI command? An overly narrow filter easily excludes the entire suite.

**Step 6 — Run for Real to Observe Discovery:**

```bash
./gradlew test --rerun-tasks --info --stacktrace
```

Read the root cause, test worker logs, and HTML/XML results. If the launcher/engine fails, do not edit individual assertions.

**Step 7 — Test Each Engine.** If both Jupiter and Vintage are present, temporarily select `includeEngines("junit-jupiter")` or `includeEngines("junit-vintage")` on a test branch to isolate the issue. Restore running both engines afterward if migration still requires it.

**Step 8 — Confirm the CI Gate.** Run a clean job and check counts/coverage, fail-on-no-tests, report artifacts, and JDK. Clean up workarounds once the cause is verified instead of leaving `lenient`/`ignoreFailures` in place long-term.

## 20. Table of Errors and Anti-Patterns

| Configuration / Behavior | Why Wrong or Dangerous? | Right Approach |
| --- | --- | --- |
| Using only `testImplementation("junit-jupiter-api")` | Has compile API but **no runtime engine** | Add `junit-jupiter-engine` or the aggregator |
| Using only `junit-platform-launcher` | Launcher is not an engine | Add at least one `TestEngine` |
| Having Jupiter engine while using `useJUnit()` | Gradle uses the legacy adapter for JUnit 3/4 | Use `useJUnitPlatform()` |
| Passing `includeEngines("junit-jupiter-engine")` | Wrong ID; that is the artifact name | Use `"junit-jupiter"` |
| Placing JUnit dependencies in `implementation` | Leaks test-only libraries into main runtime classpath | Use `testImplementation`/`testRuntimeOnly` |
| Mixing Jupiter 5.14.x and Platform 1.8.x | Risk of API linkage errors / `NoSuchMethodError` | Use proper BOM/version alignment |
| Migrating JUnit 4 tests while removing Vintage too early | Legacy tests are not discovered | Keep Vintage until migration is complete |
| Seeing `BUILD SUCCESSFUL` and assuming all tests ran | Filters/suites might run 0 tests | Inspect report counts and fail-on-no-tests |
| `includeTags("fast")` when all tests are untagged | Filter excludes every test | Tag tests or use `excludeTags("slow")` appropriately |
| Enabling Jupiter parallel and Gradle forks unchecked | Races / shared global state / CI overload | Design isolation and bound concurrency |
| Including `junit-platform.properties` in multiple JARs | May cause conflicting configuration | Keep one clear, reviewed config source |
| Configuring Gradle `test` with Maven Surefire settings | Two build systems have independent configs | Configure Gradle `Test.useJUnitPlatform`/classpath properly |
| Running `--tests` with the wrong package name | Does not match class/method | Check actual class names and source sets |
| Using `scanForTestClasses` to fix Platform discovery | Flag does not act like a JUnit 4 detector under Platform | Check class includes/excludes, engine, and annotations |
| Disabling fail-on-no-tests for green CI | Masks empty suites | Fix discovery and enable fail flags |
| Using a test report from an earlier run | Stale artifacts do not prove the current invocation | `clean test` or `--rerun-tasks test` |
| Changing `Test.maxHeapSize` when an engine is missing | Heap size does not conjure an engine | Inspect runtime classpath |
| Forgetting JUnit 4 API when adding Vintage | Legacy sources fail to compile or runtime lacks API | Add `junit:junit:4.13.2` and Vintage |
| Expecting custom suites to run on `./gradlew test` | Suites have separate tasks and are not part of `test` | Wire task dependencies / `check` lifecycle per policy |
| IDE test runner using a different launcher | IDE and CLI results diverge | Align IDE Gradle runner, BOM, and classpath |
| Treating `@ExtendWith` as an engine | A Jupiter extension is not a Platform engine | Ensure Jupiter engine/runtime, then register extension |

## 21. Self-Check Exercises

1. **`useJUnitPlatform()` is enabled, but only `junit-jupiter-api` is present: will tests run?** Not enough; tests compile, but the Jupiter runtime engine is missing. Add `junit-jupiter-engine` or use the Jupiter aggregator.
2. **Is `junit-platform-engine` the Jupiter engine?** No. It is the Platform SPI/API; the Jupiter implementation is `junit-jupiter-engine`.
3. **What is needed to keep JUnit 4 tests running when switching to Platform?** `junit:junit:4.13.2` for the API and `junit-vintage-engine` on the runtime classpath, together with `useJUnitPlatform()`.
4. **What is the Jupiter `TestEngine` ID?** `junit-jupiter`, not the engine's Maven coordinates.
5. **To run fast tests, choose a tag filter or an engine filter?** Use `includeTags("fast")` when “fast” is a property of the tests; engine filters restrict the framework (Jupiter/Vintage).
6. **Does `includeTags("fast")` run untagged tests?** Normally no; verify tag expressions, inheritance, and other filters.
7. **Does `excludeTags("slow")` keep untagged tests?** Yes, unless excluded by other filters.
8. **Does running `--tests example.math.CalculatorTest` restrict the engine?** Not directly; it filters class/method names, while engines on the runtime classpath and Platform filters decide engine selection.
9. **Why is a BOM needed when using Jupiter + Vintage + Platform Launcher?** To synchronize artifact versions across the three JUnit groups and reduce binary API mismatches.
10. **With JUnit Jupiter 5.14.1, must the Platform artifact also be 5.14.1?** No. JUnit BOM 5.14.1 aligns Platform artifacts to 1.14.1.
11. **Does `maxParallelForks=2` mean Jupiter runs two threads inside one JVM?** No. Those are Gradle `Test` worker process forks; Jupiter parallel threads have separate settings.
12. **Does a `Test` task outcome of `UP-TO-DATE` run the JUnit engine in the current invocation?** Usually no, the task is skipped by Gradle; use `--rerun-tasks` when you need to observe execution.
13. **How do `failOnNoDiscoveredTests` and `failOnNoMatchingTests` differ?** One checks for 0 discovered tests when test sources exist, the other checks when a filter matches nothing; neither creates tests.
14. **Does using JUnit's `@Suite` automatically create an `integrationTest` Gradle task?** No; JUnit Suite Engine differs from Gradle's JVM Test Suite DSL.
15. **When can Vintage be removed from the build?** Once all JUnit 3/4 tests that need to run have been migrated or removed and CI verifies counts/coverage have not dropped unexpectedly.

## 22. Pre-Merge Checklist

- [ ] Valid Gradle Wrapper/JDK selected for the project's Java 17+ target.
- [ ] Java / Java Library plugin properly creates the `src/test/java` source set and `Test` tasks.
- [ ] `useJUnitPlatform()` is present on the corresponding `Test` task or test suite.
- [ ] `junit-jupiter-api`/`junit-jupiter-params` available at test compile time; engine available at runtime.
- [ ] `junit-platform-launcher` explicitly declared at test runtime for clean alignment with IDE/Gradle.
- [ ] BOM aligns Jupiter/Vintage 5.x and Platform 1.x versions accurately.
- [ ] If legacy JUnit 4 tests exist, Vintage runtime and JUnit 4 API are added; test counts verified.
- [ ] Engine IDs are not confused with Maven artifact IDs.
- [ ] Tag/engine/class filters match intent and do not leave the suite empty.
- [ ] XML/HTML reports are generated, ingested by CI, and fail on test failures.
- [ ] Detection mechanism exists for 0 tests when test sources are present.
- [ ] Parallel test workers/threads are bounded and fixtures are thread-safe.
- [ ] No abuse of `ignoreFailures` or disabling engine verification for a false-green CI.
- [ ] If using an integration suite, its task and dependencies are configured and verified separately.
- [ ] Gradle CLI run outside the IDE to confirm real discovery.
- [ ] After migration, test invocation counts and coverage compared before and after on CI.
- [ ] JUnit version bumps accompanied by runtime classpath and test report checks.

## 23. Key Takeaways

- **JUnit Platform is the infrastructure**; **Jupiter and Vintage are test engines**.
- **`useJUnitPlatform()` is Gradle's `Test` framework selection**, not a runtime dependency and does not add engines automatically.
- **Jupiter API is for compilation**, **Jupiter Engine + Platform Launcher are for runtime**; use the `junit-jupiter` aggregator for concise declarations.
- **JUnit Vintage** lets JUnit 3/4 tests continue running during migration.
- **JUnit BOM** aligns Jupiter/Vintage/Platform artifacts, avoiding manual guesses for Platform versions.
- **Engine IDs `junit-jupiter`/`junit-vintage` differ from artifact names**.
- **`--tests` filters class/method names**, **`includeTags`/`excludeTags` filter tags**, and **`includeEngines` filters frameworks**.
- **Gradle `Test` forks separate JVMs**; test reports can record more invocations than test methods when using parameterized tests.
- **`No tests found` never implies tests passed**. Check source sets, test engine runtime, Platform configuration, filters, reports, and fail-on-no-tests.
- **Gradle JVM Test Suite** and **JUnit Platform Suite Engine** operate at two different layers and do not replace each other.

## Official Documentation

- [Gradle — Testing in Java and JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): `useJUnitPlatform()`, Jupiter/Vintage, engine/tag filters, `Test` reports, and discovery behavior.
- [Gradle — Test Task DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html): `failOnNoDiscoveredTests`, `Test` runtime, logging, filters, and fork settings.
- [Gradle — JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): `JvmTestSuite`, `useJUnitJupiter`, and custom suites.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): runtime classpath/`dependencyInsight`.
- [JUnit 5.14.1 — Build Support](https://docs.junit.org/5.14.1/running-tests/build-support.html): BOM, Jupiter aggregator, Vintage, Platform launcher, and Gradle setup.
- [JUnit 5.14.1 — User Guide](https://docs.junit.org/5.14.1/_exports/junit-user-guide-5.14.1.html): architecture, annotations, extensions, parameters, engines, discovery.
- [JUnit 5.14.1 — IDE Support](https://docs.junit.org/5.14.1/running-tests/ide-support.html): Launcher/Engine dependencies and IDE compatibility.
- [Maven Central — JUnit BOM 5.14.1](https://central.sonatype.com/artifact/org.junit/junit-bom/5.14.1): artifact/version constraints of Jupiter, Platform, and Vintage.