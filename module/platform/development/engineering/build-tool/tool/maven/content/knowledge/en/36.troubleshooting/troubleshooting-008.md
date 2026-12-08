# Build Succeeds Yet Zero Tests Are Executed in Maven

A Java/Maven build reporting `BUILD SUCCESS` **does not mean Surefire or Failsafe ran any tests**. Java sources can compile, the JAR can still be created, and Maven can return exit code 0 while test sources sit in the wrong directory, test names miss conventions, plugins are unbound, JUnit Platform lacks an engine, all tests are filtered/skipped, or CI accidentally passes a test-skipping flag.

This lesson belongs to **Troubleshooting**, showing how to pinpoint the exact cause of *“Build succeeds yet zero tests are executed”* and turn that silent gap into a controllable CI failure. The goal is not merely spotting one log line, but distinguishing:

- **Test source:** `.java` files in the test source root.
- **Test compilation:** `.class` files in `target/test-classes`.
- **Discovery:** whether Surefire/Failsafe/JUnit Platform detects the test classes/cases.
- **Execution:** how many test invocations actually run.
- **Skip:** how many tests are skipped via `@Disabled`, conditions, or skip flags.
- **Result:** failures/errors, XML reports, Maven exit code, and module coverage.

The hands-on exercise uses **Java 17, Maven 3.9.x, JUnit Jupiter 5.11.0, Maven Surefire Plugin 3.6.1, and Maven Failsafe Plugin 3.6.1**. Plugin versions are pinned so examples stay reproducible; do not assume they are always the latest. A complete POM provides **5 unit tests + 1 integration test**, a runnable Java app, and a Python 3 CI gate reading XML reports to catch zero executed tests. In short illustrative sections, XML/Java fragments are explicitly labeled when not standalone runnable files.

> **Rule:** Never treat `BUILD SUCCESS` as proof of testing. Require *test reports from the current build* for the right module and test type, with a minimum threshold of `executed = tests - skipped` and zero failures/errors.

## 1. Why Can Maven Succeed with Zero Tests?

Default Maven lifecycle for `packaging=jar`:

```text
validate
   ↓
compile           compiles src/main/java
   ↓
test-compile      compiles src/test/java
   ↓
test              Surefire runs unit tests
   ↓
package           packages main JAR
   ↓
integration-test  Failsafe if matching execution exists
   ↓
verify            Failsafe verify and quality gates if bound
   ↓
install           local Maven repository
   ↓
deploy            remote Maven repository
```

A common confusion is seeing Maven run `test-compile` and produce `target/test-classes` and assuming assertions were executed. **Compiling test sources is not running tests.** You need the `test` phase invoking Surefire, or `integration-test` + `verify` invoking Failsafe.

Per Surefire 3.6.1 documentation, **`failIfNoTests` defaults to `false`**. Thus, if no tests are found, Maven can log something like:

```text
[INFO] No tests to run.
[INFO] BUILD SUCCESS
```

These two lines illustrate the meaning, **not a literal log captured from a specific Maven invocation**. Exact wording of `No tests to run` varies by plugin version/verbosity. The default `failIfNoTests=false` also applies to Failsafe. That is why CI must verify test counts rather than relying solely on exit status.

### 1.1. Symptom matrix

| Observation | Possible interpretation | Next check |
| --- | --- | --- |
| `BUILD SUCCESS` with no Surefire log | Never reached `test` phase, different packaging, or plugin skipped | Command, packaging, Maven lifecycle |
| `No sources to compile` at `testCompile` | Test sources not recognized by Maven | `src/test/java`, testSourceDirectory, profiles |
| `.class` exists yet `No tests to run` | Class name mismatch, engine/filter error | Surefire patterns, annotations, provider |
| `Tests run: 0` | Zero test invocations recorded | Class names, includes/excludes, skips |
| `Tests run: 5, Skipped: 5` | Tests discovered yet **zero executed** | `@Disabled`, environment conditions, tags |
| `Tests run: 5, Failures: 0, Errors: 0, Skipped: 0` | 5 test invocations passed | Compare against expected count |
| Unit tests pass yet `*IT` did not run | Failsafe unbound or did not reach `verify` | Failsafe plugin/goals/naming |
| Multi-module root green yet missing report for module X | Built only parent/subset or tests skipped | Reactor Summary, `-pl/-N`, per-module reports |

**Count executed invocations, not source files.** One test class can contain 20 methods; a `@ParameterizedTest` can generate many invocations; an empty `@TestFactory` can run zero assertions.

## 2. First Confirm the Command Reached the Test Phase

Try from the root containing `pom.xml`:

```bash
java -version
mvn --version
mvn -B clean test
```

`test` runs preceding phases, compiles production/test code, and then invokes Surefire to run unit tests for projects with matching lifecycle bindings.

Compare with:

```bash
mvn -B clean compile
mvn -B clean test-compile
mvn -B clean package
mvn -B clean verify
```

- `compile` compiles production code only.
- `test-compile` compiles test classes yet **does not execute methods**.
- `package` passes through `test` in the default `jar` lifecycle, though test execution may be skipped by config.
- `verify` passes through `test`/`integration-test`; integration tests run only when **Failsafe goals are bound**.
- `mvn surefire:test` calls an isolated goal and **does not automatically run a clean `test-compile` lifecycle**; on a clean checkout, test classes may be missing.

### 2.1. Parent POM does not represent child module tests

In a reactor:

```text
root/pom.xml             packaging=pom
module-a/pom.xml         packaging=jar
module-b/pom.xml         packaging=jar
```

A `packaging=pom` parent typically has no Java test classes. `mvn -N verify` builds only the root **non-recursively**, so it can print `BUILD SUCCESS` while tests in module-a/module-b never run. Run from root without `-N` and inspect the Reactor Summary plus per-module reports.

Do not automatically assume a “Tests run: 0” at parent means every child ran zero. Nor assume a green root build guarantees every module actually contains tests.

## 3. Which Test Class Names Does Surefire Discover?

Apache Maven Surefire includes by default:

```text
**/Test*.java
**/*Test.java
**/*Tests.java
**/*TestCase.java
```

Patterns are matched against compiled test class names, corresponding to Java filenames. Examples:

| Class name | Default Surefire? | Reason |
| --- | --- | --- |
| `TestPrice` | Yes | `Test*.java` |
| `PriceTest` | Yes | `*Test.java` |
| `PriceTests` | Yes | `*Tests.java` |
| `PriceTestCase` | Yes | `*TestCase.java` |
| `PriceSpec` | No | Does not match default patterns |
| `PriceIT` | No | Typically used by Failsafe |
| `ITPrice` | No | Typically used by Failsafe |
| `PriceIntegrationTest` | Yes | Ends with `Test` |
| `PriceTestHelper` | No | Matches none of the four patterns |
| `PriceTest$Nested` | Can be excluded | Surefire's default excludes omit inner class files `**/*$*` |

If your IDE runs `PriceSpec` when clicking Run next to `@Test` while `mvn test` ignores it, that is usually a **discovery difference between the IDE runner and Surefire**, not a broken Java compiler.

### 3.1. Preferred fix: rename the test

Wrong convention:

```text
src/test/java/vn/example/tests/PriceSpec.java
```

Rename to:

```text
src/test/java/vn/example/tests/PriceTest.java
```

and rename the Java class inside to match. Then:

```bash
mvn -B clean test
```

Use `clean` to remove stale `.class` files in `target/test-classes`; test counts from an earlier build should not fool you into thinking new tests were discovered.

### 3.2. Or declare includes if the team uses another suffix

A Surefire fragment if a team uses `*Spec`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.6.1</version>
    <configuration>
        <includes>
            <include>**/Test*.java</include>
            <include>**/*Test.java</include>
            <include>**/*Tests.java</include>
            <include>**/*TestCase.java</include>
            <include>**/*Spec.java</include>
        </includes>
    </configuration>
</plugin>
```

This is a **plugin fragment**, not a complete runnable POM. When overriding `includes`, do not accidentally drop default patterns you need to keep. `excludes`, `excludesFile`, and `-Dtest=...` can override/alter selection; inspect the effective POM instead of guessing from source filenames.

### 3.3. File placed in the wrong source root

Default Maven Java test source root:

```text
src/test/java
```

If code resides in `tests/java`, `test`, or `src/main/tests` without POM source-root configuration, Maven reports `No sources to compile`. An IDE might mark those custom folders as test sources separately, diverging from CI.

**Fix:** follow the standard directory layout or declare generated/test source roots via appropriate plugin/POM config. Do not “fix” it simply by clicking “Mark Directory as Test Sources Root” in an IDE that CI Maven knows nothing about.

## 4. Test-Skipping Flags That Easily Stay Hidden

| Flag/config | Main behavior |
| --- | --- |
| `-DskipTests` | Surefire skips **running** unit tests; test compile usually still runs |
| `-Dmaven.test.skip=true` | Skips both test compilation and test execution across Compiler/Surefire/Failsafe |
| `-DskipITs=true` | Failsafe skips integration tests; Surefire unit tests are not disabled by default |
| Surefire `<skipTests>true</skipTests>` | Skips test execution in the plugin |
| Plugin `<skip>true</skip>` | Skips the corresponding goal |
| `-Dtest=SomeTest` | Selects only specific tests, not the full suite |
| `-Dit.test=SomeIT` | Selects only specific integration tests in Failsafe |
| `-Dmaven.test.failure.ignore=true` | Allows build to proceed despite test failures; does not prove passing tests |
| JUnit `@Disabled` | Test is discovered yet skipped |

**Version nuance:** per Surefire/Failsafe **3.6.1**, `-DskipTests` is a Surefire property; Failsafe no longer binds its own `skipTests` parameter to the `skipTests` property as older releases did. Use `-DskipITs` to control ITs; `-Dmaven.test.skip` can turn off compile/unit/IT altogether. When diagnosing a repo using older Failsafe, consult the docs for that exact plugin version.

### 4.1. Where to search for flags

1. CI job templates, build scripts, and the actual Maven command executed.
2. `.mvn/maven.config` in the repository.
3. Parent POM and `<properties>`.
4. `<build><plugins>`, inherited `pluginManagement`.
5. Maven profiles selected by `-P`, `settings.xml`, or activation.
6. Environment/JVM/system properties and runner options.
7. IDE Maven Run Configurations or wrapper scripts.

Example CI invocation:

```bash
mvn -B -Dmaven.test.skip=true clean verify
```

Java code compiles and the JAR is produced even though **zero tests executed**. Do not fix this by adding a dummy assertion; remove the skip configuration at its source and verify the reports.

### 4.2. When `skipTests=false` has no effect

If the effective POM contains:

```xml
<configuration>
    <skipTests>true</skipTests>
</configuration>
```

then `-DskipTests=false` may fail to override the **literal plugin configuration**. Fix the POM, for example by binding plugin config to an overridable property or removing the default skip. Do not assume a CLI property always beats hardcoded XML configuration.

## 5. JUnit Jupiter: API Compiles Yet Runtime Engine Is Missing

For JUnit Jupiter, distinguish:

- `junit-jupiter-api` provides `org.junit.jupiter.api.Test` and Assertions to **compile**.
- `junit-jupiter-engine` is the engine that **executes** Jupiter test invocations.
- Surefire JUnit Platform provider bridges Maven ↔ JUnit Platform.
- `junit-vintage-engine` is needed to run JUnit 4 tests under matching JUnit Platform setups.
- JUnit 4's `@Test` (`org.junit.Test`) is **different** from Jupiter's `@Test` (`org.junit.jupiter.api.Test`).

A single dependency providing compatible API and Engine for the example is:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.0</version>
    <scope>test</scope>
</dependency>
```

The `junit-jupiter` aggregator pulls in compatible Jupiter components. Having only the API without an engine can prevent Maven from running tests as intended even though source compilation succeeds. Run `mvn dependency:tree -Dscope=test` to see exact resolved engines/versions.

Per Apache documentation, **Surefire since 3.6.0** uses JUnit Platform as a common mechanism across test frameworks; provider/engine selection depends on dependencies. Do not mechanically apply advice written for 2.x when running Surefire 3.6.x.

### 5.1. Jupiter test classes do not have to be public

JUnit Jupiter accepts **package-private** test classes/methods. Valid example:

```java
package vn.example.tests;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceTest {
    @Test
    void calculates() {
        assertEquals(4, 2 + 2);
    }
}
```

Do not make every test class public just for old convention. However, still check:

- `@Test` is imported from the right framework.
- It is not a helper method missing `@Test`.
- Test methods are not `private`/invalid signatures.
- Test class has no class-level `@Disabled`, conditions, or engine filters.
- Dynamic/parameterized tests actually produce invocations.
- Unit tests live in `src/test/java` and the compiler creates `target/test-classes`.

### 5.2. Mixing JUnit 4 and JUnit 5

A class using:

```java
import org.junit.Test;
```

does not become a Jupiter test simply because the project added Jupiter API. With JUnit Platform, verify JUnit 4 dependencies and a matching Vintage Engine, or migrate the annotation to Jupiter. Surefire 3.6.x has its own engine/provider selection logic; check docs/versions and actual dependencies instead of judging from the bare `@Test` name.

### 5.3. All skipped can still produce BUILD SUCCESS

If all tests carry `@Disabled` or conditional skips:

```text
tests=5
skipped=5
failures=0
errors=0
executed=0
```

then zero assertions ran. Even with `failIfNoTests=true`, the plugin **discovered** five tests, so it does not treat this as “no tests”. Therefore, **a report-reading gate** must check `executed = tests - skipped`.

## 6. How Does Surefire Differ from Maven Failsafe?

**Surefire** runs unit tests in the `test` phase. **Failsafe** runs integration tests using two goals:

- `failsafe:integration-test` in the `integration-test` phase.
- `failsafe:verify` in the `verify` phase.

Failsafe separates test execution from result verification so cleanup tasks in `post-integration-test` still get a chance to run. Apache documentation recommends **`mvn verify`**, rather than stopping at `mvn integration-test` before verify.

Default Failsafe names:

```text
**/IT*.java
**/*IT.java
**/*ITCase.java
```

Examples:

| Class | Default plugin |
| --- | --- |
| `CalculatorTest` | Surefire |
| `AppIT` | Failsafe if goals are bound |
| `ITApp` | Failsafe if goals are bound |
| `AppITCase` | Failsafe if goals are bound |
| `AppIntegrationTest` | Surefire because name ends in `Test` |
| `AppSpec` | Neither plugin under default patterns |

`mvn verify` **does not automatically activate** Failsafe in every JAR project. You must declare plugin goals in `build/plugins` or inherit matching executions. If the plugin only has a version in `pluginManagement` with no active execution, `*IT` tests still will not run.

## 7. Runnable Java 17 Project: 5 Unit Tests + 1 Integration Test

This lab project is designed so `clean verify` runs 6 tests and CI verifies them. Filenames and Java classes match precisely.

### 7.1. Directory tree

```text
test-discovery-lab/
├── pom.xml
└── src/
    ├── main/java/vn/example/tests/
    │   ├── Calculator.java
    │   └── App.java
    └── test/java/vn/example/tests/
        ├── CalculatorTest.java
        └── AppIT.java
```

`CalculatorTest` has 5 unit test methods. `AppIT` is an *in-process* integration test checking the App ↔ Calculator flow; there is no database or network. The `*IT` name demonstrates **Failsafe lifecycle discovery**, without pretending to test HTTP/DB integration boundaries that do not exist here.

### 7.2. Complete POM

File `test-discovery-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>test-discovery-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.jupiter.version>5.11.0</junit.jupiter.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.jupiter.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>${maven.compiler.release}</release>
                </configuration>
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
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.6.1</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
                <executions>
                    <execution>
                        <id>run-integration-tests</id>
                        <phase>integration-test</phase>
                        <goals>
                            <goal>integration-test</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>verify-integration-tests</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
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

**Important:**

1. `jar` packaging binds Surefire `test` via the default lifecycle.
2. `junit-jupiter` in test scope supplies compatible Jupiter API/Engine.
3. `failIfNoTests=true` makes Surefire fail if unit tests are not found; Failsafe likewise requires ITs in this module.
4. Failsafe explicitly binds `integration-test` and `verify`, rather than merely declaring the plugin name.
5. No `skipTests`/`skipITs` in the POM. If skip flags are passed on CLI, plugins intentionally skip execution, which is why the XML report gate is needed.
6. This strict configuration suits modules **having both unit and IT tests**; do not copy it blindly into POM-only modules or modules without ITs.

### 7.3. `Calculator.java`

File `src/main/java/vn/example/tests/Calculator.java`:

```java
package vn.example.tests;

/**
 * Calculates an integer amount after a percentage discount.
 */
public final class Calculator {
    private Calculator() {
    }

    /**
     * @param price nonnegative amount in cents
     * @param discountPercent 0 through 100
     * @return discounted cents, rounded down
     * @throws IllegalArgumentException if input is invalid
     */
    public static int net(int price, int discountPercent) {
        if (price < 0 || discountPercent < 0 || discountPercent > 100) {
            throw new IllegalArgumentException("invalid price or discount");
        }
        return (int) ((long) price * (100 - discountPercent) / 100);
    }
}
```

Multiplication promotes to `long` to avoid `int` overflow. The final value always lies in `[0, price]` (for valid inputs), so casting back to `int` is safe.

### 7.4. `App.java` and stdout

File `src/main/java/vn/example/tests/App.java`:

```java
package vn.example.tests;

public final class App {
    private App() {
    }

    public static String message() {
        return "netCents=" + Calculator.net(1000, 10);
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

After building:

```bash
java -cp target/test-discovery-lab-1.0.0.jar vn.example.tests.App
```

**Exact stdout:**

```text
netCents=900
```

This is a plain library JAR; the POM creates no `Main-Class` manifest entry. Hence `java -cp ... fully.qualified.Main` is the right command; do not expect `java -jar` to run.

### 7.5. `CalculatorTest.java` — 5 unit tests

File `src/test/java/vn/example/tests/CalculatorTest.java`:

```java
package vn.example.tests;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CalculatorTest {

    @Test
    void tenPercentDiscount() {
        assertEquals(900, Calculator.net(1000, 10));
    }

    @Test
    void noDiscount() {
        assertEquals(1000, Calculator.net(1000, 0));
    }

    @Test
    void fullDiscount() {
        assertEquals(0, Calculator.net(1000, 100));
    }

    @Test
    void roundsDown() {
        assertEquals(133, Calculator.net(199, 33));
    }

    @Test
    void rejectsInvalidDiscount() {
        assertThrows(
            IllegalArgumentException.class,
            () -> Calculator.net(500, 101)
        );
    }
}
```

There are **five `@Test` methods**, validly package-private for JUnit Jupiter. `CalculatorTest` matches Surefire's default `*Test.java`.

### 7.6. `AppIT.java` — 1 integration test

File `src/test/java/vn/example/tests/AppIT.java`:

```java
package vn.example.tests;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppIT {
    @Test
    void composesReceiptMessage() {
        assertEquals("netCents=900", App.message());
    }
}
```

`AppIT` matches Failsafe `*IT.java` and is excluded from Surefire defaults. The test checks two Java classes working together, with no external services. Do not assume every class named IT automatically constitutes a full end-to-end test.

## 8. Run Commands and Expected Results

At the project root:

```bash
java -version
mvn --version
mvn -B clean test
```

Maven requires JDK 17+ and repository access to download dependencies/plugins on first run. Surefire is expected to log a summary:

```text
Tests run: 5, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

These lines **summarize expected content**, not a full fixed log.

Run Failsafe too:

```bash
mvn -B clean verify
```

Expected:

```text
Surefire: Tests run: 5, Failures: 0, Errors: 0, Skipped: 0
Failsafe: Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

In real logs, the labels “Surefire:” and “Failsafe:” above are explanatory tags, not necessarily printed right before the tests-run line. The XML reports are the machine-verifiable evidence.

### 8.1. Where are the reports?

```text
target/
├── classes/vn/example/tests/
│   ├── Calculator.class
│   └── App.class
├── test-classes/vn/example/tests/
│   ├── CalculatorTest.class
│   └── AppIT.class
├── surefire-reports/
│   └── TEST-vn.example.tests.CalculatorTest.xml
├── failsafe-reports/
│   ├── TEST-vn.example.tests.AppIT.xml
│   └── failsafe-summary.xml
└── test-discovery-lab-1.0.0.jar
```

`*.txt` and other runtime/log files may also appear. Report paths change if a plugin configures a custom `reportsDirectory`. With the default configuration in this example, the script in section 11 reads the exact `TEST-*.xml` files.

### 8.2. Run a specific unit test

```bash
mvn -B -Dtest=CalculatorTest test
mvn -B -Dtest=CalculatorTest#tenPercentDiscount test
```

With test selector `-Dtest=MissingTest`, Surefire defaults `failIfNoSpecifiedTests=true`, so requesting a non-existent test fails Maven. **`failIfNoSpecifiedTests` differs from `failIfNoTests`**: the former applies only when the user passes a selector, while the latter applies to an empty suite by configuration.

### 8.3. Select a specific integration test

```bash
mvn -B -Dit.test=AppIT verify
```

`-Dit.test` targets Failsafe, not Surefire. Surefire still runs unit tests during `test` (unless skipped by config). Running only `mvn test` never reaches Failsafe's `integration-test`/`verify` phases.

## 9. Create Intentional Faults to Verify the Solution

Perform these on an **isolated copy or experimental branch**, then revert.

### 9.1. Rename `CalculatorTest` to `CalculatorSpec`

Rename file:

```text
CalculatorTest.java -> CalculatorSpec.java
```

Rename the class inside to `CalculatorSpec`. Leave `AppIT` unchanged. When running:

```bash
mvn -B clean test
```

Surefire finds no matching unit tests; because the sample POM enables `failIfNoTests=true`, **the build fails**. If you remove `failIfNoTests=true` to revert to default false, Maven prints `BUILD SUCCESS` while executing zero unit tests — the exact silent bug to prevent.

**Restore:** rename class and file back to `CalculatorTest`, then run `mvn -B clean verify`. Never commit the misnamed test.

### 9.2. Invoke Maven with a skip flag

```bash
mvn -B -Dmaven.test.skip=true clean verify
```

This flag skips test compilation/execution in supporting plugins. Because the goals are intentionally skipped, `failIfNoTests=true` cannot replace a CI gate checking executed tests. The build still succeeds.

**Restore:** run `mvn -B clean verify` without skip flags. To avoid reading stale reports, always run `clean` or use a clean workspace before counting.

### 9.3. Keep `AppIT` without configuring Failsafe

If a project has only `AppIT.java` and Failsafe executions are omitted, `mvn verify` does not run it automatically. Surefire does not match `*IT` either. With default `failIfNoTests=false`, the build succeeds with zero tests run. **Fix Failsafe POM + phase + reports**, rather than forcing every IT to be named `*Test` so Surefire runs them in the wrong lifecycle phase.

## 10. `failIfNoTests` and Its Limitations

Strict Surefire for modules **required** to have unit tests:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.6.1</version>
    <configuration>
        <failIfNoTests>true</failIfNoTests>
    </configuration>
</plugin>
```

Strict Failsafe for modules **required** to have ITs:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.6.1</version>
    <configuration>
        <failIfNoTests>true</failIfNoTests>
    </configuration>
    <!-- Requires integration-test and verify executions as in sample POM -->
</plugin>
```

Both are fragments; the runnable POM is in section 7. You can pass:

```bash
mvn -B -DfailIfNoTests=true clean test
```

However, the `failIfNoTests` user property can apply to both Surefire and Failsafe when their goals run. In a reactor containing POM-only modules or modules without ITs, **do not apply this blanket rule** without specifying which modules require which tests.

### 10.1. All-skipped tests are not always caught by `failIfNoTests`

```java
package vn.example.tests;

import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;

class DisabledExampleTest {
    @Disabled("excluded during migration")
    @Test
    void neverRuns() {
        throw new AssertionError("should never be executed");
    }
}
```

This example matches naming and has a JUnit test case, yet is marked skipped. It can report `tests=1, skipped=1, executed=0`. `failIfNoTests` does not guarantee “at least one assertion executed”. Hence you need an XML gate checking `tests-skipped > 0` and thresholds.

### 10.2. Filters can also cause zero executed

- `<includes>` matches zero compiled classes.
- `<excludes>` strips all tests.
- `-Dtest=...` or `-Dit.test=...` selects the wrong target.
- JUnit `@Tag`, `groups`/`excludedGroups`, or engine filters select a non-existent group.
- `@DisabledOnOs`/`@EnabledIfEnvironmentVariable` disable all invocations on CI.
- `@TestFactory` returns an empty stream or a parameterized test has no valid inputs (exact behavior varies by framework/version).
- `@Nested` test setup/engine discovery mismatches provider/test class filters.

Check Maven logs, selected provider, and XML report counts instead of guessing from filenames.

## 11. CI Gate Checking Executed Unit/IT Counts from XML

A **runnable Python 3** CI script reading `target/surefire-reports` and `target/failsafe-reports` after `mvn -B clean verify`. Save as `check_test_reports.py` at the project root:

```python
#!/usr/bin/env python3
from pathlib import Path
from xml.etree import ElementTree as ET

groups = {
    "surefire": (
        Path("target/surefire-reports"),
        5,
    ),
    "failsafe": (
        Path("target/failsafe-reports"),
        1,
    ),
}

for name, (folder, min_executed) in groups.items():
    files = sorted(folder.glob("TEST-*.xml"))
    if not files:
        raise SystemExit(f"ERROR: no {name} test XML reports")

    tests = skipped = failures = errors = 0
    for file in files:
        suite = ET.parse(file).getroot()
        if suite.tag != "testsuite":
            raise SystemExit(f"ERROR: unexpected XML root in {file}")
        tests += int(suite.attrib.get("tests", "0"))
        skipped += int(suite.attrib.get("skipped", "0"))
        failures += int(suite.attrib.get("failures", "0"))
        errors += int(suite.attrib.get("errors", "0"))

    executed = tests - skipped
    print(
        f"{name}: tests={tests} skipped={skipped} "
        f"executed={executed} failures={failures} errors={errors}"
    )
    if failures or errors:
        raise SystemExit(f"ERROR: {name} had test failures/errors")
    if executed < min_executed:
        raise SystemExit(
            f"ERROR: {name} executed={executed}; "
            f"minimum required={min_executed}"
        )

print("Test execution gate: PASS")
```

When the lab builds cleanly, expected stdout of the script alone:

```text
surefire: tests=5 skipped=0 executed=5 failures=0 errors=0
failsafe: tests=1 skipped=0 executed=1 failures=0 errors=0
Test execution gate: PASS
```

**Prerequisites:** CI has Python 3, standard Surefire/Failsafe XML reports with root `testsuite`, and default report directories. If the project sets a custom `reportsDirectory`, adjust paths. The script checks *both* total tests and executed counts, and fails if reports are missing.

### 11.1. Why run `clean` before parsing?

```bash
mvn -B clean verify
python3 check_test_reports.py
```

Without `clean`, XML files from a previous build may linger in `target`. If the current run skips tests, the script could read stale reports and pass falsely. Use a clean checkout or `clean` phase and collect reports in the **same CI job**. Both the Maven command and the script must pass; never use `mvn -fn` to hide Maven failures.

CI shell driver:

```bash
#!/usr/bin/env sh
set -eu

java -version
mvn --version
mvn -B --no-transfer-progress clean verify
python3 check_test_reports.py
```

This script does not install JDK/Maven/Python 3; the CI runner must provide the toolchain and checkout. `set -eu` stops the job if Maven or the report gate fails.

### 11.2. Multi-module gates must check each module individually

With a reactor:

```text
parent/pom.xml
service-a/target/surefire-reports/TEST-*.xml
service-b/target/surefire-reports/TEST-*.xml
app/target/failsafe-reports/TEST-*.xml
```

The single-module script must be **extended** to inspect the right paths for every module. Never check only total tests across the repo > 0; module A with 200 tests can mask module B with zero tests.

Example test policy (this is **descriptive** YAML, not configuration read natively by Maven):

```yaml
modules:
  service-a:
    minimumUnitExecuted: 5
    minimumIntegrationExecuted: 0
  service-b:
    minimumUnitExecuted: 3
    minimumIntegrationExecuted: 0
  app:
    minimumUnitExecuted: 4
    minimumIntegrationExecuted: 2
  parent:
    minimumUnitExecuted: 0
    minimumIntegrationExecuted: 0
```

The CI parser must respect the **actual Reactor scope** (`-pl/-am/-N`) and validate only modules expected in that job. A `packaging=pom` root does not need tests like a JAR module with business logic. Applying `failIfNoTests=true` indiscriminately from the parent to every child can cause false policy failures.

## 12. Diagnosing via Effective POM and Dependency Tree

### 12.1. Effective POM

```bash
mvn -B help:effective-pom -Doutput=target/effective-pom.xml
mvn -B help:active-profiles
```

Use to check:

- Actual Surefire/Failsafe plugin versions and executions after inheritance.
- `skip`, `skipTests`, `failIfNoTests`, `includes`, `excludes`, `testSourceDirectory`, `testClassesDirectory`.
- Whether a parent/profile accidentally changed the execution phase.
- `pluginManagement` only manages plugins; confirm Failsafe executions are active in the module's `build/plugins`.
- JUnit Jupiter dependencies/versions/properties after profiles/BOMs.
- `packaging` and child module coordinates.
- Whether active profiles in Maven settings altered sources/dependencies/repositories.

**Do not edit the generated effective POM**: edit the real POM/parent/profile, then run `clean verify`. When sharing this output, review for settings/repositories/internal URLs and secrets.

### 12.2. Dependency tree

```bash
mvn -B dependency:tree -Dscope=test
```

Inspect Jupiter API/Engine, JUnit Platform versions, JUnit Vintage Engine if JUnit 4 tests exist, and TestNG dependencies when using TestNG. Having the API present while the Engine is excluded or conflicted is why Maven fails to run tests as the IDE runner expects.

### 12.3. Maven debug logs

```bash
mvn -B -X clean test
```

`-X` logs plugin configuration, provider/test classpath, includes/excludes, and active properties. Use only when standard logs + reports are insufficient, and never share raw debug output containing internal paths/credentials. Do not wipe `~/.m2/repository` as step one; clearing cache does not fix naming, flags, or engines.

## 13. Differences Between IDE and Maven CLI

IntelliJ IDEA, Eclipse, and VS Code Java extensions can run tests directly using IDE/JUnit runners. An IDE can:

- Run `CalculatorSpec` when clicking Run next to `@Test` even though Surefire defaults omit `*Spec`.
- Add manual libraries to dependencies/module paths not declared in the POM.
- Activate different Maven profiles than CI.
- Select a different JDK version or test engine.
- Recognize user-marked test folders that Maven's `src/test/java` knows nothing about.
- Run a single selected method instead of the full Maven suite.

**Standard check:** run `mvn -B clean verify` in a terminal with the same Maven/JDK/settings as CI, read the XML reports, fix naming/POM/plugin config, and reimport/sync the Maven project in the IDE. Never add a test library in IDE Project Structure as a substitute for a Maven dependency.

## 14. Multi-module: A Green Parent Does Not Mean Child Tests Ran

Typical pitfalls:

- Root has `packaging=pom` and zero unit tests; that is normal.
- Child module `library` has tests, yet someone ran `mvn -N verify` from root; the child was never built.
- CI ran `mvn -pl :api verify` and skipped other modules; the result does not represent the full reactor.
- `-Dtest=CalculatorTest` from root fails on child modules lacking that class; scope the module properly instead of disabling global fail gates.
- `<pluginManagement>` declares a Failsafe version with no active execution in the child, so ITs never run.
- An upstream failure in the Maven Reactor marks downstream modules `SKIPPED`; missing reports stem from skipped modules, not JUnit `@Disabled`.
- Running `mvn -T 2` on the reactor does not parallelize individual JUnit methods and does not trigger Failsafe if unbound.

A solid policy defines which modules must have unit/IT tests, when zero is valid, and checks XML per module. Do not cite “100 tests across the repo” to ignore a modified module whose tests disappeared due to a profile/naming issue.

## 15. Quick Error Table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `BUILD SUCCESS`, 0 tests | Default `failIfNoTests=false` | Enable strict mode per module and check XML |
| `No sources to compile` | Wrong `src/test/java` or custom source root | Fix source root/POM |
| `.class` exists, zero tests run | Wrong naming, filters, or engine | Check patterns/provider/classpath |
| `CalculatorSpec` runs in IDE, not Maven | Surefire default omits `*Spec` | Rename or configure `includes` |
| `AppIT` doesn't run in `mvn test` | Failsafe belongs to integration-test/verify | Bind goals and run `verify` |
| `mvn verify` produces no failsafe reports | Failsafe not active in plugin executions | Configure `integration-test` + `verify` |
| `-DskipTests` still green | Unit test execution skipped | Remove flag in CI and check reports |
| `-Dmaven.test.skip=true` | Skips both compile and execution | Remove flag, `clean verify` |
| JUnit API compiles, 0 tests | Missing/filtered engine/provider | Declare Jupiter aggregator/engine |
| JUnit 4 `@Test` in Jupiter-only project | Annotation/provider mismatch | Add compatible Vintage or migrate |
| `Tests run: 5, Skipped: 5` | `@Disabled`/conditions | Check `executed`, not just `tests` |
| Reports exist from yesterday's run | Missing `clean` before check | Clean workspace/target |
| Plugin hardcodes `<skipTests>true` | CLI override has no effect | Fix POM/parent config |
| `-Dtest=Unknown` fails | Default `failIfNoSpecifiedTests=true` | Fix selector, do not mask error |
| Root Maven passes, child lacks reports | Wrong `-N`/`-pl` selection | Check Reactor Summary/scope |
| Parent has no tests | Valid `packaging=pom` | Do not apply blanket strict gate |
| CI checks only total tests > 0 | Other modules mask this module's zero | Per-module thresholds |
| TestNG/JUnit engine filter drops all | Wrong groups/tags/includeEngines | Check effective POM and provider |
| `mvn -fn` exits 0 despite failures | Fail-never masks errors | Never use in CI gates |
| `-X` log exposes credentials | Unredacted debug log shared | Review/redact before sharing |

## 16. Ordered Investigation Workflow

1. Record the exact CI/Maven command, JDK, branch, and selected reactor modules.
2. Run `java -version` and `mvn --version`.
3. Run `mvn -B clean test` and confirm Surefire is invoked.
4. Check `src/test/java` and `target/test-classes`.
5. Check default naming patterns or `includes`/`excludes`.
6. Check `@Test` imports, Jupiter Engine/JUnit Platform provider.
7. Check `skipTests`, `maven.test.skip`, `skipITs`, profiles, and POM inheritance.
8. Run `mvn -B clean verify` and confirm Failsafe `integration-test` + `verify`.
9. Read fresh XML reports and compute `executed = tests - skipped`.
10. Compare against minimum test counts for the right module and test type.
11. If still unclear, inspect effective POM/dependency tree and redacted debug logs.
12. Rerun `clean verify` and the CI gate after fixing, rejecting success if `executed=0`.

## 17. Bad Fixes to Avoid

**Do not turn off tests to guarantee a green build:**

```bash
mvn -DskipTests package
mvn -Dmaven.test.skip=true install
```

These commands can be useful when intentionally packaging to debug, but **never replace pre-release test verification**.

**Do not write dummy tests:**

```java
@Test
void alwaysPasses() {
    assertTrue(true);
}
```

This snippet merely illustrates an anti-pattern; a test asserting no business behavior inflates test counts without value. Write tests covering happy paths, boundaries, invalid inputs, and integration contracts.

**Do not start by wiping `~/.m2/repository`.** Start with names/phases/config/providers; deleting cache will not fix test naming or remove skip flags.

**Do not treat “runs in IDE” as proof CI runs it.** IDE runners and Maven Surefire differ in discovery, profiles, and classpath; verify with Maven CLI + reports.

## 18. Review Questions with Answers

**Q1.** Does `BUILD SUCCESS` prove unit tests ran?

**Answer:** No; Surefire defaults `failIfNoTests=false`. Check reports and actual executed count.

**Q2.** Will `PriceSpec.java` be executed by Surefire by default?

**Answer:** No; rename to `PriceTest` or declare `includes` with `*Spec`.

**Q3.** Does `mvn test-compile` execute `@Test` methods?

**Answer:** No; that phase compiles test sources only, unlike `mvn test`.

**Q4.** How does `-DskipTests` differ from `-Dmaven.test.skip`?

**Answer:** `skipTests` typically skips test execution while compiling test sources; `maven.test.skip` skips both test compilation and execution.

**Q5.** Why doesn't `AppIT` run during `mvn test`?

**Answer:** By convention, `*IT` is handled by Failsafe in `integration-test`/`verify` once goals are bound.

**Q6.** Why is `failsafe:verify` needed?

**Answer:** It evaluates IT results after the run/cleanup phases; `mvn verify` is the proper endpoint.

**Q7.** Is JUnit Jupiter API alone enough for Surefire to execute tests?

**Answer:** Not necessarily; a compatible Jupiter Engine/JUnit Platform runtime provider is required.

**Q8.** Is a package-private JUnit 5 test class valid?

**Answer:** Yes; `public` is not required, though annotations and signatures must be valid.

**Q9.** Does `failIfNoTests=true` catch all `@Disabled` tests?

**Answer:** No; they can be discovered and marked skipped. Check `executed=tests-skipped`.

**Q10.** Why run `clean verify` before parsing XML?

**Answer:** To avoid reading stale reports from an earlier build when the current run skipped test execution.

**Q11.** Why does `-Dtest=MissingTest` usually fail even when default zero-tests sometimes passes?

**Answer:** `failIfNoSpecifiedTests` defaults to true, unlike `failIfNoTests` which defaults to false.

**Q12.** Does a reactor with 100 total tests prove every module ran tests?

**Answer:** No. Per-module thresholds are needed so one module does not mask another.

**Q13.** Why shouldn't you add JUnit JARs manually in the IDE to fix CLI?

**Answer:** CLI/CI resolve dependencies from the POM; IDE-only classpaths are not reproducible.

**Q14.** Does `-DskipITs` always disable Surefire unit tests?

**Answer:** No; it targets Failsafe ITs. Check plugin version and POM configuration.

**Q15.** `tests=5` with `skipped=5` and `failures=0`—is that a pass?

**Answer:** Zero tests executed; a CI gate should require minimum `executed > 0` per policy.

## 19. Checklist Before Accepting BUILD SUCCESS

- [ ] Maven command reaches the right `test`/`integration-test`/`verify` phases.
- [ ] `src/test/java` compiled and test classes exist in `target/test-classes`.
- [ ] Unit test class names match Surefire defaults or explicit `includes`.
- [ ] IT class names match Failsafe, and `integration-test`/`verify` goals are bound.
- [ ] JUnit Jupiter/engines/providers are present in test runtime dependencies.
- [ ] Surefire/Failsafe versions are pinned; not using old releases lacking framework support.
- [ ] No unexpected `skipTests`/`maven.test.skip`/`skipITs`.
- [ ] Parents/profiles/CI scripts do not accidentally disable tests.
- [ ] `failIfNoTests=true` applied to modules requiring tests, without forcing POM-only modules.
- [ ] `failIfNoSpecifiedTests` not disabled to mask wrong test selectors.
- [ ] Reports in `target/surefire-reports` and `target/failsafe-reports` belong to the current clean build.
- [ ] CI computes `executed=tests-skipped`, enforces per-module thresholds, and checks failures/errors.
- [ ] Both Maven exit code and the XML gate PASS.
- [ ] No dummy tests inflating report counts without testing behavior.
- [ ] Java 17 demo has 5 unit methods, 1 IT, and stdout `netCents=900`.

## 20. Official Documentation

- [Apache Maven Surefire — test goal parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Apache Maven Surefire — test inclusions/exclusions](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html)
- [Apache Maven Surefire — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Apache Maven Surefire — skipping tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/skipping-tests.html)
- [Apache Maven Failsafe — overview and goals](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Apache Maven Failsafe — inclusions/exclusions](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html)
- [Apache Maven Failsafe — integration-test goal](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html)
- [Apache Maven Failsafe — verify goal](https://maven.apache.org/surefire/maven-failsafe-plugin/verify-mojo.html)
- [Apache Maven — build lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — working with multiple modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [JUnit User Guide](https://docs.junit.org/current/user-guide/)
