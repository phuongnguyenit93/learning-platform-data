# Maven: Distinguishing `skipTests` from `maven.test.skip`

> **Build Tool Maven · Unit Testing**  
> Scope: Maven 3.x, Java 17, Maven Compiler Plugin 3.14.1, Maven Surefire Plugin 3.6.1, and JUnit Jupiter 5.11.4. For integration tests, this lesson also explains an important change in Maven Failsafe starting in version 3.6.0.

## 1. Two similar-looking flags with very different scopes

Compare:

```bash
mvn clean package -DskipTests=true
mvn clean package -Dmaven.test.skip=true
```

**`-DskipTests=true`** instructs **Maven Surefire Plugin not to execute unit tests**, while **Maven Compiler Plugin still compiles test code**. If `src/test/java` contains a syntax error, type mismatch, or missing library import on the test compile classpath, the build still fails before reaching the `package` phase.

**`-Dmaven.test.skip=true`** instructs **Maven Compiler Plugin to skip test compilation** and **Surefire not to run tests**. This is the broader option: the build can succeed **even if Java code in test sources cannot compile**, because the compiler never reads those sources during that invocation.

A quick way to remember:

```text
skipTests=true
    -> compile main: YES
    -> compile tests: YES
    -> execute unit tests (Surefire): NO

maven.test.skip=true
    -> compile main: YES
    -> compile tests (Compiler Plugin): NO
    -> execute unit tests (Surefire): NO
```

**Neither flag removes Maven lifecycle phases.** They cause supporting plugins to alter their behavior. Other plugins bound to the same phases can still run; skipping tests does not skip `generate-test-sources`, `process-test-resources`, `package`, `verify`, or static analysis steps.

### 1.1. Side-by-side comparison table

| Aspect | No skip | `-DskipTests=true` | `-Dmaven.test.skip=true` |
| --- | --- | --- | --- |
| Compiles `src/main/java` | Yes | Yes | Yes |
| Compiles `src/test/java` | Yes | **Yes** | **No** |
| Runs JUnit unit tests via Surefire | Yes if tests are discovered | **No** | **No** |
| Catches Java syntax errors in tests | Yes | **Yes** | **No** if compiler actually skips |
| Catches failing test assertions | Yes when tests run | No | No |
| Builds main JAR at `package` | Yes if earlier steps PASS | Yes if earlier steps PASS | Yes if earlier steps PASS |
| Generates Surefire reports from current run | Yes | No fresh test reports | No fresh test reports |
| Can you say "unit tests PASSED"? | Only if tests actually ran and PASSED | **No** | **No** |
| Skips all test-related lifecycle phases | No | No | No |
| Default impact on Failsafe 3.6.1 | ITs run if bound | **Does not auto-skip ITs** | Failsafe supports broad skip |

**Conditions:** this table applies to standard Maven Compiler/Surefire/Failsafe behavior without `<configuration>`, profiles, or custom plugins overriding parameters. In multi-module projects with per-module configuration, verify each module rather than extrapolating from one command line.

### 1.2. Exact CLI syntax

Both forms below express Boolean `true` for the user property in standard Maven:

```bash
mvn package -DskipTests
mvn package -DskipTests=true
```

For the other property:

```bash
mvn package -Dmaven.test.skip=true
```

Do not mistype `maven.test.skipTests`, `skipTest`, or `skip.tests`, and do not assume `skipTests` and `maven.test.skip` are aliases. They are **two separate properties**:

```text
skipTests
maven.test.skip
```

`-DskipTests=false` can re-enable Surefire test execution when the POM references that user property and **no** other configuration enables `maven.test.skip=true`.

## 2. Why does behavior differ? Reading the lifecycle

For a Java project with `<packaging>jar</packaging>`, a simplified `default` lifecycle chain looks like:

```text
validate
    |
generate-sources
    |
compile                     -> compiler:compile
    |
generate-test-sources
    |
test-compile                -> compiler:testCompile
    |
test                        -> surefire:test
    |
package                     -> jar:jar
    |
verify
    |
install
    |
deploy
```

This diagram **omits** several phases such as `process-resources`, `process-test-resources`, `prepare-package`, and `integration-test` to keep focus on compiling vs. executing. Maven still runs all relevant lifecycle phases in actual order.

- **`compile`**: compiler turns main sources into `.class` files in `target/classes`.
- **`test-compile`**: compiler turns Java test sources into `.class` files in `target/test-classes`.
- **`test`**: Surefire locates test classes matching its framework/provider and **executes** tests.
- **`package`**: JAR plugin packages main classes into the artifact. Unit test classes normally **do not** go into the main JAR.

When running:

```bash
mvn clean package
```

Maven steps through main/test compilation, test execution, and packaging. Adding `-DskipTests` **still invokes `compiler:testCompile`**. Adding `-Dmaven.test.skip` triggers the Compiler Plugin's skip flag on `testCompile`, so test sources are not compiled.

### 2.1. A test class has two independent states

Suppose you have:

```text
src/test/java/org/example/CalculatorTest.java
```

When compiled successfully, you normally get:

```text
target/test-classes/org/example/CalculatorTest.class
```

Yet the existence of `.class` **does not mean the test ran**. Surefire might skip execution due to `skipTests=true`, fail to discover the framework, or drop it via filters/excludes. Conversely, the absence of `.class` after `mvn clean package -Dmaven.test.skip=true` does not prove test source is invalid; it simply **was never compiled**.

Verify all four items:

1. What did `compiler:testCompile` actually do?
2. Did `surefire:test` execute any tests?
3. Does `target/test-classes/...` contain classes from the current build?
4. Does `target/surefire-reports/...` contain fresh reports for that build?

### 2.2. `mvn compile` is not a valid way to test `skipTests`

If you run only:

```bash
mvn compile -DskipTests=true
```

the lifecycle stops before `test-compile` and `test`, so Surefire **never gets a chance to run**. You cannot verify whether `-DskipTests` worked just because no skip message appeared in this command.

To compare behaviors, run up to `test`, `package`, or `verify`, ideally with `clean`:

```bash
mvn clean test -DskipTests=true
mvn clean test -Dmaven.test.skip=true
```

`clean` removes old compiled classes and reports so you do not mistake output from an earlier invocation.

## 3. Which plugin reads which property?

### 3.1. Maven Surefire Plugin

In version **3.6.1**, the `surefire:test` goal provides key parameters:

| Parameter | User property | Function |
| --- | --- | --- |
| `skipTests` | `skipTests` | Skips running tests; **test sources still compile** |
| `skip` | `maven.test.skip` | Skips running Surefire tests |
| `test` | `test` | Selects tests by pattern, e.g., `CalculatorTest` |
| `failIfNoTests` | `failIfNoTests` | Can fail if no matching tests are found |
| `testFailureIgnore` | `maven.test.failure.ignore` | Ignores test failures for build outcome; **not a skip** |

Surefire itself is not a compiler. Maven Compiler Plugin or another suitable test compiler generates test `.class` files before Surefire reads them.

**Note on `skip` vs. `skipTests` in Surefire:** both prevent test execution at the runner level, yet they bind to different user properties. `maven.test.skip` also affects the Compiler Plugin, which is the core difference.

### 3.2. Maven Compiler Plugin

The goal:

```text
org.apache.maven.plugins:maven-compiler-plugin:3.14.1:testCompile
```

has a `<skip>` parameter with:

```text
User Property: maven.test.skip
```

Setting `-Dmaven.test.skip=true` makes the Compiler Plugin skip compiling test sources. The Compiler Plugin **does not** treat `skipTests` as an equivalent flag for `testCompile`. That is why `-DskipTests` never hides Java compiler errors in `src/test/java`.

Maven Compiler Plugin runs through the default lifecycle of a JAR project. If a project uses Kotlin/Scala/Groovy test compilers or other code-generation plugins, each plugin has its own skip parameter; do not assume `maven.test.skip` is honored by every third-party tool.

### 3.3. Maven Failsafe Plugin (integration tests)

Failsafe is the standard plugin for running integration tests in the `integration-test` and `verify` phases when properly bound. Starting with **Failsafe 3.6.0 and above**:

- CLI `-DskipTests=true` **no longer automatically skips Failsafe integration tests**. It is a Surefire user property.
- To skip integration tests, use `-DskipITs=true`.
- `-Dmaven.test.skip=true` is still supported by Failsafe for broad skipping while also telling the compiler to skip test compilation.
- Failsafe still supports `<skipTests>` when configured **explicitly** in XML, though it is **deprecated** and no longer binds to the `skipTests` user property as before.

Older articles for Failsafe 2.x state that `-DskipTests` skips both unit and integration tests. That is no longer accurate for projects on Failsafe 3.6.1. In legacy projects, check the **exact version** in the effective POM and its matching documentation.

## 4. Complete Java 17 + JUnit 5 hands-on project

Let's build a `maven-test-skip-demo` project with an addition method and one JUnit Jupiter test. This is a **self-contained runnable project** needing no database, HTTP server, or cloud environment.

### 4.1. Directory structure

```text
maven-test-skip-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── org/
    │           └── example/
    │               ├── Calculator.java
    │               └── Main.java
    └── test/
        └── java/
            └── org/
                └── example/
                    └── CalculatorTest.java
```

Ensure JDK 17+, Maven 3.x, and repository access to download Compiler Plugin, Surefire Plugin, and JUnit.

### 4.2. Complete `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>maven-test-skip-demo</artifactId>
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
            <version>5.11.4</version>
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
            </plugin>
        </plugins>
    </build>
</project>
```

Explanation:

- Compiler Plugin and Surefire versions are pinned to avoid Maven environment drift.
- JUnit Jupiter `5.11.4` in `test` scope keeps the JUnit API out of the main application runtime classpath.
- `maven.compiler.release=17` sets the Java compilation target.
- No default skips are configured in the POM so CLI experiments **explicitly** enable each flag.
- Surefire 3.6.1 supports JUnit Jupiter/JUnit Platform and discovers tests via default includes; `CalculatorTest` follows convention.

### 4.3. `src/main/java/org/example/Calculator.java`

```java
package org.example;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int a, int b) {
        return a + b;
    }
}
```

The application class does not depend on JUnit.

### 4.4. `src/main/java/org/example/Main.java`

```java
package org.example;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("2 + 3 = " + Calculator.add(2, 3));
    }
}
```

Since main code uses only classes in `target/classes`, you can run it via Java CLI with no external libraries:

```bash
java -cp target/classes org.example.Main
```

**Exact stdout** after compilation:

```text
2 + 3 = 5
```

### 4.5. `src/test/java/org/example/CalculatorTest.java`

```java
package org.example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CalculatorTest {

    @Test
    void addReturnsSum() {
        assertEquals(5, Calculator.add(2, 3));
    }
}
```

JUnit Jupiter allows package-private test classes and methods as shown. This test does not print `"2 + 3 = 5"`; it only verifies the assertion. When Surefire executes the test successfully, you see the test summary in Maven logs and reports under `target/surefire-reports`.

## 5. Experiment A — no skipping

From `maven-test-skip-demo/`:

```bash
java -version
javac -version
mvn -version
mvn clean package
```

Expected behavior:

1. Compiler Plugin compiles `Calculator.java` and `Main.java`.
2. Compiler Plugin compiles `CalculatorTest.java`.
3. Surefire executes `addReturnsSum()`.
4. Assertion `5 == 5` succeeds.
5. Maven JAR Plugin packages main classes.

Surefire typically prints a summary line:

```text
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
```

This is the **key expected line**, not the full log across all versions. Key generated files:

```text
target/classes/org/example/Calculator.class
target/classes/org/example/Main.class
target/test-classes/org/example/CalculatorTest.class
target/surefire-reports/TEST-org.example.CalculatorTest.xml
target/maven-test-skip-demo-1.0.0.jar
```

`org.example.CalculatorTest.txt` may also appear in the reports directory. The main JAR name matches POM coordinates; the sample JAR lacks a `Main-Class` manifest entry, so do not assume `java -jar` works. `java -cp target/classes org.example.Main` is simple and reliable.

### 5.1. Signs that tests actually ran

**Do not look only at `BUILD SUCCESS`**. To confirm unit tests ran, check `surefire:test` logs, test counts, and reports from the **current** build. In multi-module projects, check reports **per module**, as one module might have 0 tests or its own skip configuration.

If a run lacks reports because tests were not discovered, `BUILD SUCCESS` does not prove a passing test suite.

## 6. Experiment B — `skipTests` only

Run:

```bash
mvn clean package -DskipTests=true
```

Expectations:

```text
compiler:compile       -> RUNS
compiler:testCompile   -> RUNS
surefire:test          -> SKIPS execution
jar:jar                -> RUNS if everything else is valid
```

Files observable after `clean package`:

```text
target/classes/org/example/Calculator.class
target/classes/org/example/Main.class
target/test-classes/org/example/CalculatorTest.class
target/maven-test-skip-demo-1.0.0.jar
```

**`CalculatorTest.class` is still created.** That is the primary proof of `-DskipTests`: running tests is skipped, yet test Java **must still compile**.

Verify with the JDK tool:

```bash
javap -classpath target/test-classes org.example.CalculatorTest
```

If the class compiled, `javap` finds it and displays its class signature. It does not execute JUnit tests. You may see a Surefire log message such as:

```text
[INFO] Tests are skipped.
```

Do not rely on exact punctuation in that log line; check the plugin execution and `.class` file. After `clean`, Surefire **produces no fresh test execution report** for `CalculatorTest`.

### 6.1. Benefits of this mode

- Saves time spent **running** the test suite.
- Still catches compilation errors in `src/test/java`.
- Can be useful for creating a temporary artifact to inspect classpath, packaging, or non-behavioral configuration.

### 6.2. Serious limitations

- Executes no assertions and catches no regressions from tests.
- Produces no fresh coverage data from unit test execution.
- Runs no test fixtures or system initialization checks.
- Test compilation can still take substantial time in projects with thousands of test classes or annotation processors.
- Maven still resolves JUnit/Mockito/test compile dependencies because the test compiler requires them.

**Never mark "tests passed"** just because a command with `skipTests` returned exit code 0.

## 7. Experiment C — `maven.test.skip`

Run from a clean state:

```bash
mvn clean package -Dmaven.test.skip=true
```

Expectations:

```text
compiler:compile       -> RUNS
compiler:testCompile   -> SKIPS compiling test sources
surefire:test          -> SKIPS
jar:jar                -> RUNS if the rest of the build is valid
```

Expected files:

```text
target/classes/org/example/Calculator.class
target/classes/org/example/Main.class
target/maven-test-skip-demo-1.0.0.jar
```

There is **no** newly compiled test `.class`:

```text
target/test-classes/org/example/CalculatorTest.class
```

This is the decisive distinction. In real projects, another plugin might still create `target/test-classes` or copy files into it; do not judge solely by **whether the directory exists**. Check for the specific compiled test class and the `compiler:testCompile` log.

Maven may still execute other goals bound to test-related phases (such as source generators or test resources) **if those goals do not honor the skip flag**. `maven.test.skip` is not a "skip everything containing the word test" switch.

### 7.1. When is it appropriate?

Only for intentional needs such as packaging a temporary artifact when verifying test Java sources is unnecessary, provided another **mandatory** job compiles and runs tests before merge or release. It is faster yet **gives up more quality signals than `skipTests`**.

Never store `maven.test.skip=true` in a parent POM or `.mvn/maven.config` across all builds when team policy requires CI to verify tests.

## 8. Experiment intentionally breaking test compilation

This experiment demonstrates the difference **even without running a single test assertion**.

**Only in the demo project or an isolated branch**, temporarily create:

`src/test/java/org/example/BrokenTest.java`

```java
package org.example;

final class BrokenTest {
    void broken() {
        int number = "wrong type";
        System.out.println(number);
    }
}
```

This is **intentionally invalid Java**: a `String` cannot be assigned to an `int` variable. It is not production content and must not remain after the experiment.

### 8.1. Running with skipTests

```bash
mvn clean package -DskipTests=true
```

**Expected outcome: build FAILS at `compiler:testCompile`.** The Java compiler inspects `BrokenTest.java` and reports an error similar to:

```text
incompatible types: java.lang.String cannot be converted to int
```

This is an **example error message**, not fixed verbatim full logging. Because test compilation failed before `package`, Maven does not finish packaging for that run.

**Conclusion:** `skipTests` does not hide compilation errors in test code.

### 8.2. Running with maven.test.skip

```bash
mvn clean package -Dmaven.test.skip=true
```

**Expected outcome: main code compiles and the JAR gets packaged**, assuming no other errors, because test compilation was skipped. Yet `BrokenTest.java` is still broken; you **did not fix the error**, you only bypassed the step that catches it.

**Conclusion:** `maven.test.skip` masks both test compilation errors and test assertion/runtime failures.

### 8.3. Restoring

Delete **only the `BrokenTest.java` file created for the experiment**, then run:

```bash
mvn clean verify
```

Expected outcome: the original project compiles test sources again and Surefire runs `CalculatorTest` successfully. Never end the exercise with broken sources or persistent skip settings saved in the POM.

## 9. Crucial detail with Failsafe 3.6.1: unit tests and integration tests no longer share CLI skipTests

This version-specific change is especially important in modern builds.

**Surefire** normally runs unit tests in the `test` phase.

**Failsafe** typically runs integration tests during `integration-test` and `verify` when plugin executions are declared. Default test names look like `*IT.java`, `IT*.java`, or `*ITCase.java`, with an appropriate test framework/engine.

### 9.1. Behavior by version

Starting in **Failsafe 3.6.0**, the plugin no longer binds Failsafe's `<skipTests>` to the `skipTests` Maven user property. Therefore:

```bash
mvn verify -DskipTests=true
```

**skips unit tests run by Surefire**, yet **Failsafe 3.6.1 integration tests can still run** if bound and no other skip parameter applies.

To skip ITs:

```bash
mvn verify -DskipITs=true
```

To skip both unit and integration test executions while **still compiling test sources**:

```bash
mvn verify -DskipTests=true -DskipITs=true
```

To broad-skip both test compilation and test execution across supporting plugins:

```bash
mvn verify -Dmaven.test.skip=true
```

**Failsafe versions prior to 3.6.0 behaved differently:** previously the `skipTests` CLI property applied to both Failsafe and Surefire. For legacy projects, do not apply 3.6.1 rules blindly; read the documentation/plugin descriptor for that exact version.

### 9.2. Decision table when both plugins run

Assuming Surefire **3.6.1**, Failsafe **3.6.1**, valid test sources, and Failsafe bound:

| Maven command through `verify` | Surefire UT | Failsafe IT | Test source compilation |
| --- | --- | --- | --- |
| No skip | Runs | Runs | Yes |
| `-DskipTests=true` | Skipped | Runs | Yes |
| `-DskipITs=true` | Runs | Skipped | Yes |
| `-DskipTests=true -DskipITs=true` | Skipped | Skipped | Yes |
| `-Dmaven.test.skip=true` | Skipped | Skipped | **No** |

This table covers **skip semantics**, not proof that a project actually has ITs: Failsafe must be configured/bound. Putting Failsafe's version inside `<pluginManagement>` alone does not run any tests.

### 9.3. Illustrative Failsafe plugin configuration

This is an **additional POM fragment**, **unnecessary for the unit test demo in Section 4**:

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

Add this fragment under `<build><plugins>` when the project genuinely has integration tests and proper environment setup/teardown. Failsafe's `integration-test` and `verify` goals bind to matching default phases. Do not run `mvn test` to test Failsafe in post-package phases, because `mvn test` stops before reaching them.

A class named `CalculatorIT` using JUnit Jupiter can be discovered by Failsafe when an engine is present, yet it counts as a real *integration test* only when testing integration across components like a database, server, or filesystem per project design.

## 10. Distinguishing skips from other related flags

| Config / command | Meaning | Do not confuse with |
| --- | --- | --- |
| `-DskipTests=true` | Surefire skips unit tests; test code still compiles | `maven.test.skip` |
| `-Dmaven.test.skip=true` | Compiler skips `testCompile`; Surefire/Failsafe skip tests | "Skips all test-related Maven phases" |
| `-DskipITs=true` | Failsafe skips integration test execution | Skipping Surefire unit tests |
| `-Dtest=CalculatorTest` | Selects one test class for Surefire | Skipping all tests |
| `-Dtest=CalculatorTest#addReturnsSum` | Selects one test method | Skipping compilation of test sources |
| `-Dmaven.test.failure.ignore=true` | Tests still run, yet failures do not fail the build | Skipping test execution |
| `-DfailIfNoTests=true` | Fails if Surefire finds no tests matching configuration | Re-enabling skipped tests |
| `mvn test-compile` | Compiles test sources; **does not** run the `test` phase | `mvn test` |
| `mvn compile` | Compiles main only (and earlier phases) | Running tests |
| `mvn verify` | Runs through `verify`; behavior depends on plugin bindings | "Guaranteed integration tests ran" |

**Never use `maven.test.failure.ignore` as a synonym for `skipTests`.** It still runs tests, logs assertion failures and reports, and then avoids failing the Maven build. In quality gates, that introduces a different risk where `BUILD SUCCESS` hides an unhealthy test suite.

### 10.1. When `-DskipTests=false` still does not run tests

Check whether you ran:

```bash
mvn test -DskipTests=false -Dmaven.test.skip=true
```

Here the Compiler Plugin still skips test compilation due to `maven.test.skip=true`. `skipTests=false` **does not** disable a **differently named** property. Similarly, the POM might hardcode `<skipTests>true</skipTests>`, or a profile might supply another skip setting.

Verify the **effective parameters** on the actual plugins rather than judging from CLI flags alone.

## 11. Setting skip defaults in the POM: what is a good default?

In most projects, **keep tests enabled by default** and skip only for an explicit, documented invocation. If you genuinely need property-driven skip configuration, use these two fragments:

### 11.1. Project-level property

```xml
<properties>
    <skipTests>false</skipTests>
</properties>
```

### 11.2. Plugin configuration

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.6.1</version>
    <configuration>
        <skipTests>${skipTests}</skipTests>
    </configuration>
</plugin>
```

These two blocks are **fragments in two different parts** of the POM. They wire the `skipTests` property to Surefire's parameter. Without other overrides:

```bash
mvn clean test -DskipTests=true
mvn clean test -DskipTests=false
```

behave consistently.

**Avoid** hardcoding:

```xml
<configuration>
    <skipTests>true</skipTests>
</configuration>
```

and forgetting that Surefire tests are disabled on every build. With a parent POM, inheritance propagates that effect across child modules. Inspect each module's effective POM to find skip sources.

### 11.3. Beware of parent properties

A parent POM setting:

```xml
<properties>
    <maven.test.skip>true</maven.test.skip>
</properties>
```

can cause all children to inherit a broad skip across Compiler/Surefire/Failsafe. A large reactor can package successfully with test code completely unverified. This must never be the default for release or merge quality gates.

If a fast-packaging profile exists, ensure another CI job **mandates** compiling and running tests, and never enable the skip profile accidentally in a release pipeline.

## 12. CI/CD: when is skipping acceptable?

### 12.1. Build verifying changes

Merge gate example:

```bash
mvn -B clean verify
```

Inspect per-module and test-runner results: test counts, failures, errors, skipped tests (per JUnit), exit code, integration tests if present, and coverage. `BUILD SUCCESS` at the end is insufficient if Surefire/Failsafe were skipped in config.

### 12.2. Temporary build to inspect artifacts

When you only need a JAR to inspect its manifest or package layout and tests run in a separate job:

```bash
mvn -B clean package -DskipTests=true
```

This usually **loses fewer checks** than `maven.test.skip` because test Java sources still compile. Yet it still does not prove assertions PASS.

### 12.3. Strong option only when genuinely justified

```bash
mvn -B clean package -Dmaven.test.skip=true
```

This skips test compilation as well. Label the pipeline/report status explicitly:

```text
Main compilation: PASS
Test compilation: SKIPPED
Unit test execution: SKIPPED
Integration tests: depends on plugin policy; broad skip typically applies
Artifact packaging: PASS
Quality gate based on tests: NOT RUN
```

**Never** summarize this outcome as "All tests passed." If release rules require test/coverage gates, this command does not satisfy them.

### 12.4. Why might `skipTests` save less time than expected?

In projects with thousands of test classes:

- Test compilation still runs.
- Maven still resolves JUnit/Mockito/test-scoped dependencies.
- Annotation processors and generated test sources still consume time.
- Test resources and other plugin goals may still run.
- Multi-module builds still traverse every module.

`skipTests` primarily cuts **test execution time**. If test compilation is the bottleneck, it will not be as fast as a broad skip. Even then, **turning off test compilation for speed** is an intentional quality tradeoff requiring an independent verification job.

### 12.5. Test reports can go stale without `clean`

Running `mvn package -DskipTests=true` **without `clean`** can leave old XML files in `target/surefire-reports`. A dashboard reading leftover files might display green tests even though the current commit ran zero tests.

When diagnosing skips and running CI, enforce strict workspace/cache hygiene and never mix test results across invocations. In the demo, always run `mvn clean ...` for reliable comparisons.

## 13. Multi-module builds, code generation, and other plugins

Skip properties are normally passed by Maven across reactor projects in the **same invocation**, yet effects vary by module:

- Module A with JUnit tests and Surefire `3.6.1`: `skipTests` skips UTs while compiler compiles tests.
- Module B with no test sources: build succeeds with nothing for `testCompile` to compile; do not infer a skip solely from `No sources to compile`.
- Module C with Failsafe `3.6.1` bound: `-DskipTests` **does not skip ITs**; `-DskipITs` is needed.
- Module D using another compiler/plugin that ignores `maven.test.skip`: may still compile tests under its own rules.

In projects with generated test sources:

```text
generate-test-sources
    -> code generator emits .java
test-compile
    -> compiler:testCompile
test
    -> surefire:test
```

`-Dmaven.test.skip` can skip `compiler:testCompile`, **while the code generator still runs** unless it has its own skip flag. Never define broad skip as "no test-related tasks run," especially when JaCoCo, Checkstyle, Enforcer, source generators, or code-analysis plugins are bound separately.

### 13.1. A POM may configure pluginManagement without running tests

`<pluginManagement>` manages versions and defaults when a plugin is used; it does not bind plugin goals into the lifecycle. Surefire normally gets a default binding in the Java JAR lifecycle, whereas Failsafe usually needs explicit executions for `integration-test`/`verify`. When auditing reports, inspect effective `<build><plugins>` and `<executions>` in each module.

### 13.2. Properties can come from many places

Sources to check:

1. CLI `-D...`.
2. `pom.xml` properties/configuration.
3. Parent POM inheritance.
4. Active profiles.
5. `.mvn/maven.config`.
6. Maven runner settings, IDE, or CI arguments.
7. Plugin-specific skip parameters and version compatibility.

**Never guess override precedence** if a POM hardcodes `<skipTests>true</skipTests>` while the CLI passes `-DskipTests=false`. Inspect the effective POM and plugin logs for the actual invocation.

## 14. Verification and diagnostic commands

At the project root:

```bash
mvn -version
mvn help:effective-pom -Doutput=effective-pom.xml
mvn clean test
mvn clean package -DskipTests=true
mvn clean package -Dmaven.test.skip=true
mvn -X clean test -DskipTests=true
```

In the logs, look for:

```text
maven-compiler-plugin:...:compile
maven-compiler-plugin:...:testCompile
maven-surefire-plugin:...:test
Tests are skipped
Tests run: ...
```

These lines are **patterns to search for**, not a promise every Maven version prints verbatim identical phrasing. `-X` produces verbose debug logs that may expose internal URLs or sensitive data; never post full debug logs publicly without redacting.

In the demo, inspect the test class itself:

```bash
javap -classpath target/test-classes org.example.CalculatorTest
```

After `-DskipTests`, this command should find the compiled class. After `maven.test.skip` and `clean`, it should report the class missing (matching skipped test compilation).

### 14.1. Distinguishing `Tests run: 0` from skipped tests

A zero test count can occur because:

- No test classes exist.
- Test class names do not match Surefire include patterns.
- Compatible JUnit engine/provider is missing.
- Tests are `@Disabled`, tag/filter-excluded, or excluded by config.
- Sources sit outside `src/test/java` without a registered test source root.
- `-Dtest=...` filtered out every test.
- Tests were skipped.
- Maven stopped before the `test` phase.

Therefore **never** jump straight from `Tests run: 0` to `maven.test.skip`. Check reports, plugin versions, compiled test `.class` files, execution logs, and CLI flags together.

### 14.2. `No tests were executed` in CI

Surefire provides `failIfNoTests`; strict configuration catches modules **expected to have tests** that discovered none. However, reactors also contain modules that legitimately lack test suites, so apply the policy to appropriate modules. When a build intentionally skips tests, never treat `failIfNoTests` as proof tests ran.

### 14.3. Java main output does not prove JUnit results

Running:

```bash
java -cp target/classes org.example.Main
```

prints:

```text
2 + 3 = 5
```

Whether Surefire ran or was skipped, the main program can still print that exact line. It verifies main execution logic, **not JUnit test reports**. This practically demonstrates that "the application runs" and "the unit test suite PASSED" are two separate claims.

## 15. Common errors table

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `-DskipTests` still shows Java errors in test sources | Test compilation is not skipped | Expected behavior; fix the test code |
| `-Dmaven.test.skip` builds green despite broken test code | Compiler skipped `testCompile` | Do not claim tests PASSED; re-run full verification |
| `BUILD SUCCESS` with no fresh Surefire XML | Skipped, zero tests discovered, or `test` phase not reached | Check logs, test classes, and report timestamps |
| `-DskipTests=true` still runs ITs | Failsafe **3.6.0+** decoupled from that user property | Use `-DskipITs=true` |
| `mvn test -DskipTests=false` still skips compiling tests | `maven.test.skip=true` remains active | Disable broad skip and inspect effective config |
| `-DskipITs` has no effect | Project does not use/bind Failsafe, or uses a different version | Check executions and plugin version |
| `-DskipTests` barely speeds up the build | Test compilation and dependency resolution still run | Profile the bottleneck; avoid skipping tests blindly |
| `target/test-classes` remains after broad skip | Stale output or created by another goal | Run `clean` and check for specific `.class` files |
| Old report shows green while skipping | Missing `clean` or pipeline mixing artifacts | Isolate reports/workspaces and check timestamps |
| Test methods have `@Test` yet do not run | Surefire provider/naming/filter/version mismatch | Check JUnit Jupiter engine and test discovery |
| `mvn compile` never prints `Tests are skipped` | Surefire was never invoked | Run through the `test` phase |
| Build still fails due to Enforcer/Checkstyle | Skip properties do not govern every plugin | Fix the failing plugin's check |
| `maven.test.failure.ignore` turns failing build green | Tests ran yet failure status was ignored | Check Surefire reports; avoid on release gates |
| Parent accidentally enables skipping | Inherited property or configuration | Inspect effective POM per module |
| Test `.class` exists yet JAR lacks test classes | Expected default JAR packaging | Test classes go to `target/test-classes`, not main JAR |
| Need to skip UT while running IT | Requires Surefire 3.6+ and Failsafe 3.6+ semantics | `-DskipTests=true` with `mvn verify` |
| Need to skip IT while running UT | Failsafe honors `skipITs` | `-DskipITs=true` with `mvn verify` |
| Main compile error despite `maven.test.skip=true` | Main compilation is not skipped | Fix main source or dependencies |
| Skipping tests still downloads plugins | Maven still resolves bound plugins | Fix network/repository issues; skipping does not bypass downloads |

## 16. Self-check questions

**1.** How does `skipTests` differ from `maven.test.skip`?  
**Answer:** `skipTests` skips running Surefire unit tests while still compiling test sources; `maven.test.skip` skips both test compilation (Compiler Plugin) and test execution across supporting plugins.

**2.** Why does `int x = "hi";` inside `src/test/java` still break `mvn package -DskipTests`?  
**Answer:** Because the Compiler Plugin still runs `testCompile` and catches the type mismatch.

**3.** With the same bug, why can `mvn package -Dmaven.test.skip` produce a JAR?  
**Answer:** Because test compilation was skipped, not because the code was fixed.

**4.** Does `-DskipTests=true` mean Surefire tests PASSED?  
**Answer:** No. Surefire did not execute them in that invocation.

**5.** Does `-Dmaven.test.skip` skip `compiler:compile` of main Java sources?  
**Answer:** No. It targets test compilation and test execution.

**6.** Does Failsafe 3.6.1 skip ITs when only `-DskipTests=true` is passed?  
**Answer:** Not automatically; use `-DskipITs=true` for Failsafe.

**7.** Is Failsafe 2.x guaranteed to behave like 3.6.1?  
**Answer:** No. Versions prior to 3.6.0 shared the `skipTests` user property; check docs for your exact version.

**8.** Can `mvn compile -DskipTests` prove Surefire skipped tests?  
**Answer:** No, because the `test` phase never ran.

**9.** Which file proves test compilation occurred in the demo?  
**Answer:** `target/test-classes/org/example/CalculatorTest.class`.

**10.** Does an old file in `target/surefire-reports` from yesterday prove tests ran today?  
**Answer:** No; verify fresh reports and logs, ideally after `clean`.

**11.** Is `-Dmaven.test.failure.ignore` the same as `skipTests`?  
**Answer:** No. Tests still execute, yet failure impacts on the build are ignored.

**12.** Will `mvn test -DskipTests=false -Dmaven.test.skip=true` compile tests?  
**Answer:** The Compiler Plugin still skips test compilation because `maven.test.skip` remains `true`.

**13.** Which command skips ITs while keeping UTs?  
**Answer:** `mvn verify -DskipITs=true` when Failsafe is bound.

**14.** Does a test-source generator plugin automatically skip when `maven.test.skip` is set?  
**Answer:** Not by default; it depends on the plugin. That flag does not disable all plugins.

**15.** When is `maven.test.skip` relatively safe to use?  
**Answer:** Only when a task genuinely needs no test code verification, has a clear rationale, and another mandatory job compiles and runs tests before merge/release.

## 17. Application checklist

- [ ] Clarify the goal: skip running tests, or skip compiling tests as well.
- [ ] Use `-DskipTests=true` when only skipping unit test **execution**.
- [ ] Understand that test compile errors still block the build under `skipTests`.
- [ ] Use `-Dmaven.test.skip=true` only when skipping test compilation too is acceptable.
- [ ] Never treat a build with skips as proof that tests PASSED.
- [ ] Pin Maven Compiler/Surefire/Failsafe versions and verify version-specific semantics.
- [ ] Remember Failsafe 3.6.0+ separates `-DskipTests` from IT skipping; use `-DskipITs`.
- [ ] In projects using both Surefire and Failsafe, know which test suites still run through `verify`.
- [ ] Use `mvn clean ...` to avoid mistaking stale test `.class` files or XML reports.
- [ ] Verify compiled test classes exist after `skipTests` and are absent after broad skip.
- [ ] Do not confuse test selection `-Dtest=...` with test skipping.
- [ ] Do not confuse `maven.test.failure.ignore` with `skipTests`.
- [ ] Never hardcode `skip=true` in a parent POM where child modules inherit it unexpectedly.
- [ ] With codegen or extra test roots, verify whether each plugin honors skip flags.
- [ ] Configure CI to enforce unit/integration tests and appropriate coverage before merge/release.
- [ ] Finish experiments with an unskipped `mvn clean verify` and inspect fresh reports.

## 18. Official documentation

1. [Apache Maven Surefire Plugin — Skipping Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/skipping-tests.html)
2. [Apache Maven Surefire Plugin — surefire:test (skipTests, skip)](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
3. [Apache Maven Compiler Plugin — compiler:testCompile (maven.test.skip)](https://maven.apache.org/plugins/maven-compiler-plugin/testCompile-mojo.html)
4. [Apache Maven Failsafe Plugin — Skipping Tests](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/skipping-tests.html)
5. [Apache Maven Failsafe Plugin — failsafe:integration-test](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html)
6. [Apache Maven Failsafe Plugin — failsafe:verify](https://maven.apache.org/surefire/maven-failsafe-plugin/verify-mojo.html)
7. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
8. [Maven Central — JUnit Jupiter 5.11.4](https://central.sonatype.com/artifact/org.junit.jupiter/junit-jupiter/5.11.4)
9. [Apache Maven Surefire — Using JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)

**Conclusion:** **`skipTests` = still compiles tests, skips Surefire unit tests. `maven.test.skip` = neither compiles tests nor runs tests across supporting plugins.** When integration tests are present, verify the Failsafe version: in **3.6.0+**, `-DskipTests` does not automatically skip ITs; `-DskipITs` is the flag for skipping integration test execution. Any build that skipped testing steps must be labeled explicitly and never substituted for a full `mvn clean verify`.
