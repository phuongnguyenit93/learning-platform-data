# Maven Surefire Plugin and Its Relationship to the test Phase

In a Maven project, `mvn test` is a request to run the **`test` phase of the default lifecycle**. For standard `jar` packaging, Maven executes the preceding steps — compiling main code, processing test resources, compiling test sources — and then invokes the **`surefire:test` goal of the Maven Surefire Plugin** to discover, run, and report unit test results.

**Key point:** `test` is a **phase**; `surefire:test` is a **plugin goal**. The two are directly related, but **they are not synonymous**. Calling `mvn surefire:test` directly does not automatically execute the entire `test-compile` phase before it; if a test file was just modified, it might not have been recompiled yet.

```text
mvn clean test
    |
    +--> clean lifecycle: clean:clean
    |
    +--> default lifecycle (packaging jar)
           |
           +--> process-resources       resources:resources
           +--> compile                 compiler:compile
           +--> process-test-resources  resources:testResources
           +--> test-compile            compiler:testCompile
           +--> test                    surefire:test
                                             |
                                             +-- receives test classpath
                                             +-- scans test classes
                                             +-- selects provider/TestEngine
                                             +-- runs test methods
                                             +-- writes XML/text reports
                                             +-- reports results to Maven
```

This is a conceptual diagram: Maven also has many phases not shown, and a POM can bind additional goals depending on the project. This lesson uses **Java 17+, Maven 3.x, Maven Surefire Plugin 3.6.1, and JUnit Jupiter 5.11.4** as an explicitly versioned example set. For other plugin/framework versions, check the corresponding documentation before generalizing behavior.

Goals after this lesson: understand the lifecycle, create runnable tests with JUnit 5, verify that Surefire actually ran tests, read reports, filter/rerun/skip tests appropriately, distinguish Surefire from Failsafe, and troubleshoot common CI errors.

## 1. How do phase, goal, plugin, and framework differ?

| Component | Example | Responsibility |
| --- | --- | --- |
| Phase | `test` | A milestone in Maven's default lifecycle. |
| Plugin | `maven-surefire-plugin` | A Maven artifact that provides goals for executing tests. |
| Goal | `surefire:test` | The actual action provided by a plugin. |
| Test framework | JUnit Jupiter | `@Test` API, assertions, and the engine that discovers/executes test methods. |
| Provider | Surefire/JUnit Platform provider | The bridge between Surefire and the framework engine. |
| Test dependency | `junit-jupiter` with `scope=test` | Library needed for test sources and test runtime. |
| Report | `target/surefire-reports/TEST-*.xml` | Result data written by test execution for CI or reporting tools. |

Surefire is **not a compiler**. It does not turn a `.java` file into `.class` by itself; that is handled by the Compiler Plugin in the `test-compile` phase. Surefire is also **not JUnit**: JUnit provides `@Test` and assertions, while Surefire connects to JUnit's engine to run tests within the Maven workflow.

### 1.1. Two commands that look similar but do different things

Phase command:

```bash
mvn test
```

Maven runs the phases leading up to `test` in the default lifecycle, so `compiler:testCompile` typically runs before `surefire:test`.

Direct goal command:

```bash
mvn org.apache.maven.plugins:maven-surefire-plugin:3.6.1:test
```

This only requests a specific goal; it **does not guarantee** that newly edited main/test sources were compiled. The shorthand form:

```bash
mvn surefire:test
```

is also a direct goal invocation, with the plugin prefix and version resolved according to Maven configuration. This is a common source of confusion when tests do not reflect recently edited sources.

**Rule:** if you want a proper lifecycle build, use `mvn test` or `mvn clean test`; only invoke `surefire:test` directly when you intentionally want to run against already-prepared outputs/classes.

## 2. Where is Surefire invoked in the default lifecycle?

For a `<packaging>jar</packaging>` project with standard bindings, the phases near unit testing are:

| Phase | Common goal | Result |
| --- | --- | --- |
| `validate` | Validation goal if configured in POM | Checks input conditions. |
| `process-resources` | `resources:resources` | Processes main resources. |
| `compile` | `compiler:compile` | Compiles `src/main/java` into `target/classes`. |
| `process-test-resources` | `resources:testResources` | Processes `src/test/resources`. |
| `test-compile` | `compiler:testCompile` | Compiles `src/test/java` into `target/test-classes`. |
| **`test`** | **`surefire:test`** | Discovers and runs unit tests. |
| `package` | `jar:jar` for jar packaging | Packages the artifact after tests pass. |
| `verify` | Bound goals, if any | Performs additional checks after packaging. |

Not all packaging types (`pom`, `war`, `maven-plugin`, etc.) bind the same goals as `jar`. POM `<executions>`, plugins in parent POMs, and profiles can add or adjust bindings. Even when the `test` phase runs, **you cannot conclude that tests actually ran** if discovery was filtered or tests were skipped.

### 2.1. Comparing key commands

| Command | Compiles main | Compiles tests | Runs Surefire |
| --- | --- | --- | --- |
| `mvn compile` | Yes | Not yet | Not yet |
| `mvn test-compile` | Yes | Yes | Not yet |
| `mvn test` | Yes | Yes | Yes |
| `mvn package` | Yes | Yes | Yes, before packaging the JAR |
| `mvn verify` | Yes | Yes | Yes, along with goals bound to later phases |
| `mvn surefire:test` | Does not automatically run prior phases | Does not automatically recompile tests | Can run existing test classes |
| `mvn clean test` | Deletes old build output then compiles | Yes | Yes |

This table assumes a typical Java jar project with no skips and no special configuration. **`mvn package` is not a "skip tests to package" command**; the default lifecycle goes through the `test` phase first. If Surefire reports a test failure, `package` typically stops before creating a new artifact.

### 2.2. Why does `mvn test-compile` not run tests yet?

`compiler:testCompile` only compiles test code. A `PriceCalculatorTest.class` file can appear in `target/test-classes` without any test method having run. To execute `@Test` methods, you must invoke the `test` phase or the Surefire goal against valid test output.

### 2.3. Do you need to manually bind `surefire:test`?

In a `jar` Maven project, you **do not need** to add a custom execution binding `surefire:test` to the `test` phase if you only want default behavior. Some configurations accidentally make tests run **twice** — for example, once from the packaging binding and once from a custom execution on the same phase.

If you want to change the version, timeout, include/exclude patterns, fork options, etc., configure the plugin in the POM, but let the lifecycle decide when to invoke it.

## 3. Default source/test layout in Maven

```text
project-root/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
└── target/
    ├── classes/
    ├── test-classes/
    └── surefire-reports/
```

- `src/main/java`: application code.
- `src/test/java`: test code using a framework such as JUnit or TestNG.
- `src/test/resources`: fixtures and data needed by tests, placed on the test resources path according to configuration.
- `target/classes`: main classes generated by the Compiler Plugin.
- `target/test-classes`: test classes generated by the Compiler Plugin.
- `target/surefire-reports`: reports generated by Surefire.

`target` is not source code; let Maven regenerate it via `mvn clean ...`. Do not commit artifacts under `target` or use the existence of an old report as proof that the current invocation ran tests.

### 3.1. What does `scope=test` mean?

JUnit Jupiter is a **test library**, so it is usually declared as:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
```

This is a **snippet under `<dependencies>`**, not a complete POM. The `test` scope provides the JUnit API/engine and related parts for test compilation and test runtime without placing them into the main runtime dependency graph.

Surefire, on the other hand, is a **build plugin**:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.6.1</version>
</plugin>
```

This is a snippet under `<build><plugins>`. The two artifacts serve **different roles**: JUnit defines tests; Surefire executes tests within Maven. Adding only JUnit with an outdated/unsuitable Surefire version can result in `Tests run: 0`; adding only Surefire without a framework/engine will not create test methods either.

## 4. Which tests does the Maven Surefire Plugin find?

Surefire's default includes use test class name patterns:

```text
**/Test*.java
**/*Test.java
**/*Tests.java
**/*TestCase.java
```

Examples:

| File name | Considered by Surefire by default? |
| --- | --- |
| `TestCalculator.java` | Yes. |
| `CalculatorTest.java` | Yes. |
| `CalculatorTests.java` | Yes. |
| `CalculatorTestCase.java` | Yes. |
| `CalculatorSpec.java` | No, under the patterns above. |
| `CalculatorIT.java` | No, under the patterns above; commonly used with Failsafe. |

Surefire **does not run `.java` source files directly**; the plugin scans compiled test output classes, matches them against naming patterns, and delegates to the provider/engine to find valid test methods. A class with a matching name but no `@Test` methods might also run zero test methods.

### 4.1. Customizing includes and excludes

Configuration snippet inside the Surefire plugin:

```xml
<configuration>
    <includes>
        <include>**/*Test.java</include>
        <include>**/*Spec.java</include>
    </includes>
    <excludes>
        <exclude>**/ExperimentalTest.java</exclude>
    </excludes>
</configuration>
```

If you explicitly specify `includes`, you should **list all naming patterns you still want supported**, rather than assuming Surefire always appends all default patterns afterward. For tests removed via excludes or framework tags, missing actual coverage is a risk that should be reported transparently.

### 4.2. JUnit Jupiter requires annotations and an engine

With Jupiter, a test method typically uses:

```java
@Test
void calculatesPrice() {
    assertEquals(375, calculator.total(125, 3));
}
```

This is an **illustrative method inside a test class**, not a standalone Java program. Imports must match `org.junit.jupiter.api.Test` and `org.junit.jupiter.api.Assertions`; a TestEngine must be present on the runtime test classpath. Different Surefire versions have different provider selection rules; the Surefire **3.6.x line uses JUnit Platform as a common mechanism** for supported frameworks.

### 4.3. Nested test classes

JUnit Jupiter supports `@Nested`, while Surefire's class scanner has a default exclusion mechanism for certain nested classes, such as patterns involving `$`. If nested tests do not appear, check the Surefire version, engine, and excludes rather than looking only at the Java annotation.

## 5. Runnable lab: Java 17, JUnit Jupiter, and Surefire

The lab consists of a single Maven project with price calculation logic, a Java program with `main`, and four JUnit Jupiter tests. It uses:
- JDK 17+.
- Maven 3.x compatible with Maven Compiler Plugin 3.14.1 and Surefire 3.6.1.
- JUnit Jupiter 5.11.4 via Maven Central or a suitable mirror.
- No database, server, or credentials required.

### 5.1. Directory tree

```text
surefire-unit-lab/
├── pom.xml
└── src/
    ├── main/java/dev/training/tests/
    │   ├── PriceCalculator.java
    │   └── App.java
    └── test/java/dev/training/tests/
        └── PriceCalculatorTest.java
```

Linux/macOS:

```bash
mkdir -p surefire-unit-lab/src/main/java/dev/training/tests
mkdir -p surefire-unit-lab/src/test/java/dev/training/tests
cd surefire-unit-lab
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "surefire-unit-lab/src/main/java/dev/training/tests" | Out-Null
New-Item -ItemType Directory -Force -Path "surefire-unit-lab/src/test/java/dev/training/tests" | Out-Null
Set-Location surefire-unit-lab
```

Create the exact files shown in the following sections. All subsequent Maven/Java commands assume you are inside `surefire-unit-lab`. Each Java code block represents a **complete source file** unless explicitly marked as a snippet.

### 5.2. Complete POM: `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.training.tests</groupId>
    <artifactId>surefire-unit-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
                <configuration>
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
```

Maven Compiler Plugin uses `maven.compiler.release=17`; JUnit Jupiter only participates in the test classpath; Surefire 3.6.1 is version-pinned. `failIfNoTests=true` is an **intentional lab policy** to fail the build when no tests are found. In a multi-module project with a `pom` parent or modules that have no tests by design, you should not unconditionally enforce this flag across all modules.

Do not add a custom `surefire:test` execution here because `jar` packaging already binds Surefire to the `test` phase.

### 5.3. Main Java file: `PriceCalculator.java`

```java
package dev.training.tests;

public final class PriceCalculator {

    public int total(int unitPrice, int quantity) {
        if (unitPrice < 0 || quantity < 0) {
            throw new IllegalArgumentException("price and quantity must be non-negative");
        }
        return Math.multiplyExact(unitPrice, quantity);
    }
}
```

`Math.multiplyExact` is a Java standard API that throws `ArithmeticException` when multiplication overflows the `int` range. Negative number checks cause inputs such as quantity `-1` to throw `IllegalArgumentException`.

### 5.4. `App.java` file for running standalone Java

```java
package dev.training.tests;

public final class App {

    private App() {
    }

    public static void main(String[] args) {
        System.out.println(new PriceCalculator().total(125, 3));
    }
}
```

`App.main` helps distinguish **running the Java application** from **Surefire running tests**. JUnit is not needed on `App`'s runtime classpath.

### 5.5. Test file: `PriceCalculatorTest.java`

```java
package dev.training.tests;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {

    private final PriceCalculator calculator = new PriceCalculator();

    @Test
    void multipliesPriceAndQuantity() {
        assertEquals(375, calculator.total(125, 3));
    }

    @Test
    void zeroQuantityProducesZero() {
        assertEquals(0, calculator.total(125, 0));
    }

    @Test
    void rejectsNegativeQuantity() {
        assertThrows(IllegalArgumentException.class,
            () -> calculator.total(125, -1));
    }

    @Test
    void refusesIntegerOverflow() {
        assertThrows(ArithmeticException.class,
            () -> calculator.total(Integer.MAX_VALUE, 2));
    }
}
```

These are **four JUnit Jupiter test methods**. The class name `PriceCalculatorTest` matches the default `**/*Test.java`. The methods do not need `public` because Jupiter supports package-private test methods. There is no `main` in the test class; the Jupiter engine executes them via the Surefire provider.

The tested scenarios are normal multiplication, zero quantity, negative quantity, and integer overflow. Outputs/exceptions are verified with assertions; tests do not need to print to the console to count as passing.

### 5.6. Compile and run tests

```bash
mvn -version
mvn -B -ntp clean test
```

When the environment meets requirements, Maven proceeds through `compile`, `test-compile`, and `test`. Surefire locates `PriceCalculatorTest` and the Jupiter engine runs the four methods, all passing.

A summary line representing the **expected statistical content** looks like:

```text
Tests run: 4, Failures: 0, Errors: 0, Skipped: 0
```

This is **not the exact full stdout**, as Maven may add `[INFO]`, class names, timing info, plugin goal headings, and other lines.

Points to verify in the log:
- Goal `compiler:testCompile` was executed.
- Goal `surefire:test` executed after `testCompile`.
- Four tests were counted in the statistics.
- There are no failures/errors.
- The Maven command succeeded.

If you get `BUILD SUCCESS` with a test count of 0, do not conclude that the exercise tested properly; inspect test discovery and skip flags.

### 5.7. Run Java `main` standalone

Linux/macOS:

```bash
java -cp target/classes dev.training.tests.App
```

Windows PowerShell:

```powershell
java -cp target\classes dev.training.tests.App
```

**Exact stdout of the Java application:**

```text
375
```

This command does not invoke JUnit test methods. It runs `App.main()`; it only needs `target/classes` produced by the Maven Compiler Plugin. When running from another directory, adjust the relative classpath.

### 5.8. Where are test reports stored?

After a Surefire run, the default directory is:

```text
target/surefire-reports/
    dev.training.tests.PriceCalculatorTest.txt
    TEST-dev.training.tests.PriceCalculatorTest.xml
```

File names follow common conventions; optional configurations such as `reportNameSuffix` and `reportsDirectory` can change them. The XML file contains test suite/test case data for CI aggregation; the text file helps humans read results quickly.

Linux/macOS:

```bash
ls target/surefire-reports
```

PowerShell:

```powershell
Get-ChildItem -Path target/surefire-reports
```

A leftover report from an earlier run **does not prove that the current run executed tests**. Use `mvn clean test` when fresh verification is needed and cross-check timestamps, test counts, and actual goal logs.

## 6. Running a single test class or method with -Dtest

To select one class:

```bash
mvn -B -ntp test -Dtest=PriceCalculatorTest
```

To select one method (in shells that support the syntax):

```bash
mvn -B -ntp test "-Dtest=PriceCalculatorTest#multipliesPriceAndQuantity"
```

When selecting only this method in the lab, the expected result is one executed test method. It does not mean the other three methods were verified. `-Dtest` is a Surefire test selector, not a Java compiler flag.

To filter with a pattern:

```bash
mvn -B -ntp test "-Dtest=*CalculatorTest"
```

Quotes help prevent shell globbing. The exact result also depends on class names, includes/excludes, and the provider.

### 6.1. Case where -Dtest does not match

Example:

```bash
mvn test -Dtest=NonExistingTest
```

Surefire can report an error that **no requested tests were found** according to the `failIfNoSpecifiedTests` policy. Do not add `-DfailIfNoSpecifiedTests=false` just to make CI green: if the selector is wrong, you may have just skipped important testing.

### 6.2. Filtering with JUnit Jupiter tags

You can tag a method:

```java
@Test
@org.junit.jupiter.api.Tag("fast")
void multipliesPriceAndQuantity() {
    assertEquals(375, calculator.total(125, 3));
}
```

This is a **method replacement snippet in `PriceCalculatorTest.java`**, not a standalone Java class. After actually adding the tag, Surefire/JUnit Platform supports filters such as:

```bash
mvn test -Dgroups=fast
```

Do not conclude that all tests ran when actively filtering by tag. Check group/tag parameters against the Surefire/JUnit Platform version and POM configuration.

## 7. Failing tests: how does Surefire affect the build?

In `PriceCalculatorTest.java`, temporarily change:

```java
assertEquals(375, calculator.total(125, 3));
```

to:

```java
assertEquals(376, calculator.total(125, 3));
```

then run:

```bash
mvn clean test
```

The actual value is 375, so the assertion expecting 376 fails. Surefire records a **test failure** in the report; Maven typically displays **BUILD FAILURE** and returns a non-zero exit code. The summary line may show one failure out of four tests, while stack traces, log prefixes, and timing vary by version.

**Restore `assertEquals(375, ...)` after practicing** and re-run `mvn clean test`. The lesson does not require keeping an intentionally failing test.

### 7.1. Compilation failure and test failure are not the same

| Stage | Error example | Responsible tool |
| --- | --- | --- |
| `compile` | Syntax error in main source | Maven Compiler Plugin. |
| `test-compile` | Missing JUnit import / API not found | Maven Compiler Plugin with test classpath. |
| `test` | Assertion mismatch | JUnit engine via Surefire. |
| `test` | Provider/engine failed to load | Surefire/JUnit Platform/test runtime. |
| `package` | JAR packaging error after tests pass | Maven JAR Plugin or another packaging plugin. |

When a build fails, look at the **goal name appearing right before the error**, rather than assuming every `BUILD FAILURE` comes from unit tests.

### 7.2. testFailureIgnore is a risk

Configuration:

```xml
<configuration>
    <testFailureIgnore>true</testFailureIgnore>
</configuration>
```

can make Maven continue even when Surefire detects failing tests. This is a **dangerous configuration if used as a release gate** without other controls. The normal default is to fail the build when tests fail; keep that policy for release CI.

## 8. -DskipTests and -Dmaven.test.skip=true

These two options are not equivalent:

```bash
mvn clean package -DskipTests
```

```bash
mvn clean package -Dmaven.test.skip=true
```

| Option | Compiles test sources | Surefire executes tests |
| --- | --- | --- |
| No flag passed | Yes | Yes. |
| `-DskipTests` | **Still compiles** test sources in standard Maven flow. | **Skips** test execution. |
| `-Dmaven.test.skip=true` | **Skips compiling tests** according to Maven Compiler Plugin. | Skips Surefire/Failsafe tests accordingly. |

Surefire, Failsafe, and the Compiler Plugin support the `maven.test.skip` property. In projects with custom plugins, do not assume one flag disables all quality checks; they may have separate configurations.

**Risk:** `mvn package -DskipTests` can package a JAR without verifying business logic with unit tests. Only use it when the pipeline genuinely has a separate passing test run and an appropriate gate.

### 8.1. Verify via logs instead of trusting BUILD SUCCESS

With `-DskipTests`, Maven may still run `compiler:testCompile` while Surefire skips test execution. With `maven.test.skip=true`, test source compilation is typically skipped by the Compiler Plugin. Inspect the goal logs to see what actually ran; do not treat a `target/test-classes` file left over from a previous run as evidence.

When finished practicing:

```bash
mvn -B -ntp clean verify
```

to return to the normal testing workflow.

## 9. How does Surefire differ from Failsafe?

**Surefire**: runs unit tests in the `test` phase, where a test failure typically stops the build early.

**Failsafe**: used for integration tests in post-package phases; usually runs in `integration-test` and checks results in `verify`. This model allows cleanup in `post-integration-test` a chance to run before Maven marks the build failed due to integration tests.

```text
test                   surefire:test  (unit tests)
  |
package                packages the application
  |
pre-integration-test   sets up environment if bound
  |
integration-test       failsafe:integration-test if bound
  |
post-integration-test  cleans up environment if bound
  |
verify                 failsafe:verify if bound
```

If a project uses Failsafe, you should usually run `mvn verify` instead of only `mvn integration-test`, because stopping before `post-integration-test`/`verify` can skip cleanup and fail to check test results completely.

### 9.1. Naming conventions for integration tests

Failsafe typically selects classes matching patterns:

```text
**/IT*.java
**/*IT.java
**/*ITCase.java
```

Surefire by default selects files such as `*Test.java`, `Test*.java`, `*Tests.java`, or `*TestCase.java`. Simply renaming a file to `DatabaseIT.java` **does not automatically run Failsafe**: you must also declare the plugin and bind the appropriate goals.

Example Failsafe configuration snippet **if the project has integration tests**:

```xml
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
</plugin>
```

This is a snippet for `<build><plugins>`, **not required in the unit test lab**. For real systems, you must also design database/server startup/shutdown and isolate tests appropriately.

## 10. Forked JVM, argLine, and parallel tests

Surefire can run tests in a forked JVM separate from Maven, depending on `forkCount`, `reuseForks`, and `argLine` settings.

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.6.1</version>
    <configuration>
        <forkCount>1</forkCount>
        <reuseForks>true</reuseForks>
        <argLine>-Dfile.encoding=UTF-8</argLine>
    </configuration>
</plugin>
```

This is an optional configuration snippet, **not needed in the lab POM**. `argLine` affects the forked JVM, not the Maven JVM itself. If using JaCoCo or Java agents, combine `argLine` per plugin documentation because overwriting the parameter can drop agent arguments.

**`mvn -T 4`** primarily asks Maven to run **reactor modules** in parallel; it does not automatically run four JUnit methods of a single class in parallel. JUnit Jupiter has its own parallel configuration; verify thread safety of fixtures and shared state before enabling it.

Considerations:
- Test methods should not depend on execution order.
- Do not hold mutable static state or an unlocked shared file.
- Use temporary resources and proper teardown.
- Do not rely on timezone, OS locale, or non-deterministic networking.
- Forking helps isolate certain side effects but increases JVM startup overhead.

## 11. System properties, test resources, and secrets

Surefire supports configuring system properties for the test JVM:

```xml
<configuration>
    <systemPropertyVariables>
        <app.testMode>true</app.testMode>
        <app.region>local</app.region>
    </systemPropertyVariables>
</configuration>
```

This is part of the Surefire plugin configuration. Java tests can read:

```java
String region = System.getProperty("app.region", "unknown");
```

This is an illustrative Java line, not a standalone Java file.

**Do not put real credentials into the POM or command line `-Dpassword=...` and then share logs.** Logs, Surefire reports (especially `system-out`), stack traces, and `mvn -X` output may contain paths, tokens, system names, or sensitive data. For internal projects, use approved secret managers/CI mechanisms, apply least privilege, and review logs before sharing.

## 12. Surefire does not measure coverage on its own

Passing tests only prove that the assertions inside those tests succeeded; they do not mean 100% code coverage.

| Tool | Responsibility |
| --- | --- |
| Maven Compiler Plugin | Compiles main/test sources. |
| JUnit Jupiter | Provides annotations, assertions, and engine. |
| Maven Surefire Plugin | Discovers/runs unit tests and writes reports. |
| JaCoCo Maven Plugin | Coverage instrumentation and reporting when configured. |
| Maven Failsafe Plugin | Integration test execution/verification. |
| Maven Surefire Report Plugin | Presents report data in dedicated formats. |

For example, the four tests in the lab may pass without covering every business condition as the software grows. Coverage does not prove the absence of bugs either; meaningful assertions, integration tests, and other checks are needed depending on the product.

## 13. Surefire with Java 9+ JPMS

For projects with `module-info.java` and JDK 9+, Surefire supports module-path-related execution via `useModulePath` and compatibility mechanisms with JUnit/test runtime.

```xml
<configuration>
    <useModulePath>true</useModulePath>
</configuration>
```

This is a Surefire snippet and should not be added unconditionally if you do not know whether the project uses JPMS. You may encounter:
- Test code unable to read a named module.
- Framework reflection throwing `InaccessibleObjectException`.
- Test package not properly `opens`/`exports`ed.
- Provider/JUnit engine not observable on the module path.

Do not default to disabling JPMS with `useModulePath=false` to "fix" errors without understanding how switching between classpath and module-path changes semantics. Consult **Surefire – Java Modularity (JPMS) in Tests**, module descriptors, and the JDK version.

The main lab omits `module-info.java` to keep focus on the **relationship between the `test` phase and Surefire**.

## 14. Using a multi-module Maven reactor

With an aggregator:

```text
project/
├── pom.xml             (packaging=pom)
├── core/
│   ├── pom.xml         (packaging=jar)
│   └── src/test/java/...
└── api/
    ├── pom.xml         (packaging=jar)
    └── src/test/java/...
```

Running `mvn test` at the root causes the reactor to process the relevant modules and Surefire to run in projects with appropriate bindings/tests. Each module typically has its own report directory:

```text
core/target/surefire-reports/
api/target/surefire-reports/
```

CI can collect:

```text
**/target/surefire-reports/TEST-*.xml
```

This is a **glob pattern**, not a shell command. If CI only reads reports at the root, it may miss results from child modules.

To run a subset of Maven modules:

```bash
mvn -pl :api -am test
```

`-pl` selects the module; `-am` requests upstream reactor projects. Note whether the current phase provides sufficient artifacts for downstream dependency resolution; sometimes you must build/install at another phase or configure modules/projects accordingly.

**Warning about `failIfNoTests=true`:** a `pom` module or a configuration-only module may have no tests by design. Place this flag on modules that need the policy rather than inheriting it to fail the entire reactor.

## 15. Diagnosing "Tests run: 0"

When `mvn test` reports success without running tests, check in order:

1. **Is the test file in the right place?** `src/test/java` rather than `src/main/java`?
2. **Does the class name match Surefire includes?** `PriceCalculatorTest`, `TestPriceCalculator`, etc.?
3. **Was the test class compiled?** Check `compiler:testCompile` logs and `target/test-classes`.
4. **Are framework imports correct?** `org.junit.jupiter.api.Test` or a wrong annotation import?
5. **Is the appropriate JUnit TestEngine present?** Check `junit-jupiter` in test scope.
6. **Is the Surefire version compatible?** Older lines may not run Jupiter properly by default.
7. **Are there skips/filters?** `skipTests`, `maven.test.skip`, `-Dtest`, `groups`, `excludes`, or `@Disabled`?
8. **Is it the right module/POM?** In multi-module builds, a root `packaging=pom` may have no tests.
9. **Are JPMS/fork/engine configs valid?** If using `module-info` or custom classpaths.
10. **Do reports belong to the latest build?** Use `clean test` to eliminate stale data.

Do not fix by adding random dependencies or frameworks. Record the real test count and find the exact cause before letting CI continue.

## 16. Other errors and how to handle them

| Error/symptom | Possible cause | Resolution |
| --- | --- | --- |
| `package org.junit.jupiter.api does not exist` | Test compilation cannot see JUnit API. | Check test dependency scope/GAV and repository. |
| `No tests matching pattern` | Wrong name in `-Dtest`. | Inspect class/method, package, compiled tests. |
| `BUILD FAILURE` in `test-compile` | Test source fails to compile. | Fix Java code/test dependencies, not just assertions. |
| Surefire report shows failures | Assertion mismatch. | Read class/method report and root cause. |
| Forked JVM exited unexpectedly | JVM crash, `System.exit`, OOM, native library, agent, etc. | Read dumps, fork logs, JVM args; do not assume it is solely the plugin. |
| Tests pass locally, fail in CI | Different JDK/locale/filesystem/timezone/network. | Pin environment and remove unnecessary external dependencies. |
| Tests run twice | Custom execution duplicating the default binding. | Check POM/effective executions. |
| `OrderIT` class does not run on `mvn test` | Does not match Surefire includes. | Use Failsafe for ITs and bind appropriately. |
| Missing report when tests did not run | `skipTests`, filters, report config, or failed fork. | Check goal logs, actual output, and `reportsDirectory`. |
| Plugin resolution failure | Surefire artifact/dependencies could not be downloaded. | Check plugin repositories/mirrors, credentials, and Maven/JDK compatibility. |
| `mvn surefire:test` does not reflect new tests | New test source not compiled yet. | Run `mvn test` or `mvn clean test`. |

### 16.1. Why is a compilation error not a Surefire error?

JUnit API imports are checked by the compiler during `test-compile`. If the JUnit dependency is missing, Maven can stop before `surefire:test`. Fix `<dependencies>` or version/scope instead of setting `testFailureIgnore=true`.

### 16.2. Why are Surefire XML reports important?

Console output may be truncated in CI; XML reports show each test case, failure/skip, duration, and relevant attributes. If reports contain sensitive content from stdout/stack traces, protect report access permissions rather than only masking console output.

### 16.3. Why is `mvn -DskipTests package` not "QA PASS"?

Because you instructed Maven to skip test execution. The build can succeed without verification from JUnit assertions. Actual QA requires checking whether the pipeline has a separate passing test run valid for the commit/artifact being released.

## 17. CI checklist for unit tests with Surefire

- [ ] Pin Maven/JDK versions or use Maven Wrapper/Toolchains.
- [ ] Pin Maven Compiler Plugin and Surefire Plugin versions.
- [ ] Test framework/engine is present in `scope=test`.
- [ ] Test code has the proper source root, package, class name, and `@Test`.
- [ ] Use `mvn -B -ntp clean test` or `clean verify` in the appropriate job.
- [ ] Verify the Surefire goal executed and test counts meet expectations.
- [ ] Do not enable skip/ignore-failure on a release gate without compensating verification.
- [ ] Collect XML reports from every Maven module.
- [ ] Keep logs/reports free of leaked credentials.
- [ ] Tests use deterministic data and clean up properly.
- [ ] Separate integration tests and setup/teardown into Failsafe.
- [ ] Track flaky failures between developer environments and CI instead of only rerunning until green.
- [ ] Check coverage separately if a coverage policy is required.
- [ ] Do not use leftover test reports from another build to prove the current job succeeded.

## 18. Review questions and answers

**Question 1.** In `mvn test`, what is `test`?

**Answer:** It is a **default lifecycle phase**. With standard jar packaging, the `surefire:test` goal is bound to it.

**Question 2.** How do the Maven Compiler Plugin and Surefire differ?

**Answer:** The Compiler Plugin compiles main/test sources. Surefire runs compiled test classes through the framework engine.

**Question 3.** Does `mvn test-compile` execute JUnit tests automatically?

**Answer:** No. It only compiles test sources and has not reached the `test` phase.

**Question 4.** Why can `mvn surefire:test` run old tests?

**Answer:** It is a direct goal invocation; it does not automatically run `compiler:testCompile` on new sources.

**Question 5.** How many JUnit Jupiter test methods does the lab project have?

**Answer:** **4**, testing normal multiplication, quantity 0, negative quantity, and overflow.

**Question 6.** What is the stdout of `java -cp target/classes dev.training.tests.App`?

**Answer:** `375`. This is application stdout, **not Surefire statistics**.

**Question 7.** Is class `PriceCalculatorSpec` selected by Surefire by default?

**Answer:** Not under the default patterns described in the lesson; you need to configure `includes` or rename it.

**Question 8.** Does `mvn package` run tests?

**Answer:** Yes, for a jar project with default bindings and no skip flags, because `package` goes through `test` first.

**Question 9.** Distinguish `-DskipTests` from `-Dmaven.test.skip=true`.

**Answer:** `skipTests` skips running tests while still compiling test sources; `maven.test.skip=true` tells both Compiler and Surefire to skip test compilation and execution.

**Question 10.** Which command runs only one method in the lab?

**Answer:** `mvn test "-Dtest=PriceCalculatorTest#multipliesPriceAndQuantity"`.

**Question 11.** Why is a Surefire report not a coverage report?

**Answer:** Surefire records test results; coverage instrumentation and reporting require another tool such as JaCoCo.

**Question 12.** Why shouldn't a pipeline stop at `mvn integration-test` when using Failsafe?

**Answer:** It can skip necessary teardown/verify phases; typically `mvn verify` should be used.

**Question 13.** Does `mvn -T 4` mean four unit tests run in parallel?

**Answer:** No. `-T` controls Maven reactor parallelism; JUnit test parallelism has its own mechanism.

**Question 14.** A test class has the right name, yet `Tests run: 0`. What should you check?

**Answer:** Test compile output, `@Test`, JUnit engine, Surefire includes, skip/filter flags, and which Maven module is running.

**Question 15.** What happens if an assertion is changed to `assertEquals(376, 375)`?

**Answer:** Jupiter reports an assertion failure; Surefire records the failure and Maven typically ends the build with a non-zero exit code.

**Question 16.** Should `failIfNoTests=true` be enabled on every `pom` module?

**Answer:** No. Configuration-only aggregators may have no tests by design; apply the policy to appropriate modules.

## 19. Official references

- [Apache Maven – Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): relationship between the `test` phase and `surefire:test` goal by packaging.
- [Apache Maven Surefire Plugin – Introduction](https://maven.apache.org/surefire/maven-surefire-plugin/): overview of test execution and reports.
- [Apache Maven Surefire Plugin – `surefire:test` goal](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html): parameters `test`, `skipTests`, `failIfNoTests`, `forkCount`, and `argLine`.
- [Apache Maven Surefire Plugin – JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html): JUnit Jupiter/TestEngine/provider in Surefire 3.6.x.
- [Apache Maven Surefire Plugin – Inclusion/Exclusion](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html): default class naming patterns.
- [Apache Maven Surefire Plugin – Skipping Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/skipping-tests.html): the two skip mechanisms.
- [Apache Maven Surefire Plugin – Single Test](https://maven.apache.org/surefire/maven-surefire-plugin/examples/single-test.html): `-Dtest` for selecting test classes/methods.
- [Apache Maven Failsafe Plugin – Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/): integration tests and verify/cleanup phases.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): Jupiter API, TestEngine, assertions, and Maven integration.
- [Apache Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/): main/test compilation and `--release`.
