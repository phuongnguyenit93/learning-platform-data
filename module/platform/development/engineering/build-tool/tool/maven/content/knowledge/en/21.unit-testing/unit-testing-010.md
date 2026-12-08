# Failing Tests, Flaky Tests, and Failure Policies in Maven

## 1. Goal: red tests must be meaningful signals

In a Maven-based Java project, `mvn test` can end with `BUILD FAILURE` because a unit test caught a wrong result, threw an unexpected exception, suffered a JVM fork crash, or could not run the test tool. Conversely, `BUILD SUCCESS` **does not guarantee** all tests ran: tests may be skipped, undiscovered, or a test that failed on its first attempt may have passed after Surefire retried it.

Three issues must be distinguished:

1. **Failing/error tests**: a check fails reproducibly, or code under test throws an unexpected exception.
2. **Flaky tests**: the same test on the same code version and supposedly equivalent conditions sometimes passes and sometimes fails — usually due to timing, ordering, threading, shared data, networking, environment, or missing isolation.
3. **Failure policy**: when Maven/CI must stop with an error status, when retries are allowed, how temporary flakes are tracked, and how to prevent retries from masking real regressions.

The goal is not making every pipeline green at any cost. The goal is turning **test results into trustworthy signals**: real bugs fail the build, flakes are recorded and fixed, and skipped tests are never mistaken for passing tests.

This lesson focuses on **unit tests in Maven Surefire Plugin** using JUnit Jupiter (JUnit 5) on **Java 17**. Integration tests via Maven Failsafe Plugin differ in lifecycle and parameters; those differences are covered later.

## 2. Unit test flow in the default lifecycle

For a standard `jar` project:

~~~text
validate
   |
process-resources
   |
compile
   |
process-test-resources
   |
test-compile
   |
test
   └── maven-surefire-plugin:surefire:test
           ├── find test classes
           ├── JUnit Platform/Jupiter runs tests
           ├── write reports (*.txt, TEST-*.xml)
           └── return PASS/FAIL status to Maven
   |
package
   |
verify
   |
install
   |
deploy
~~~

The command:

~~~bash
mvn -B -ntp clean test
~~~

invokes the clean lifecycle, then the default lifecycle through `test`. If Surefire reports test failures/errors and failure ignoring is disabled, Maven stops with `BUILD FAILURE` and a non-zero exit code. Subsequent phases like `package` do not run along the normal path.

In `mvn clean verify`, Surefire still runs at `test`; other goals may be bound to later phases. Maven **does not automatically retry** flaky tests unless retry configuration is explicitly enabled.

## 3. Distinguishing failure, error, skip, and flake

| Status | Practical meaning | Example |
| --- | --- | --- |
| **PASS** | Test finishes and all assertions/conditions succeed | `assertEquals(4, add(2, 2))` |
| **Failure** | An assertion or expected condition is violated | `assertEquals(5, add(2, 2))` |
| **Error** | Test/setup/runtime encounters an unexpected exception or execution fault | `IllegalStateException` from test code |
| **Skipped/disabled** | Test is skipped via annotation, filter, or condition | `@Disabled` or unmatched `@EnabledIfSystemProperty` |
| **Flake** | Test fails on the first attempt yet passes on a rerun in the same batch | First attempt lacks marker; second attempt finds marker |
| **Not discovered** | Test runner discovers no matching tests | Class name does not match Surefire patterns |
| **Infrastructure failure** | Tool/plugin, JVM fork, dependency, or environment prevents running tests normally | Fork JVM crash, unresolved plugin, out of memory |

**Technical note:** JUnit Jupiter generally treats both assertion failures and unexpected exceptions as test failures. In Surefire/JUnit provider reports, `AssertionError` typically maps to **Failures**, while unexpected runtime exceptions map to **Errors**. Exact classification depends on provider and report version, so read the XML report and stack trace rather than lumping every exception together.

Specifically, `assertThrows(IllegalArgumentException.class, ...)` **PASSES** when the code throws the expected exception type. Testing an application's error path is not a **failing test**; it is a **passing** test confirming error behavior obeys the contract.

## 4. An expected exception does not make a test fail

Suppose division must reject a zero denominator:

~~~java
public static int divide(int left, int right) {
    if (right == 0) {
        throw new IllegalArgumentException("division by zero");
    }
    return left / right;
}
~~~

A proper test asserts the exception:

~~~java
IllegalArgumentException error =
        assertThrows(IllegalArgumentException.class,
                () -> Calculator.divide(10, 0));
assertEquals("division by zero", error.getMessage());
~~~

Here the test **PASSES**, because the code is designed to throw when given invalid input.

Conversely:

~~~java
Calculator.divide(10, 0);
~~~

if invoked in a test without catching or asserting the expected exception, the test fails. The same application behavior produces opposite test outcomes depending on the **test contract**.

`assertThrows` accepts exceptions of the specified class **or its subclasses**. `assertThrowsExactly` requires the **exact** exception class. Pick checks matching the public contract rather than over-coupling to implementation details.

## 5. Surefire and default failure policies

Maven Surefire Plugin is typically bound to the `test` phase for matching Java packaging. Notable parameters in Surefire 3.6.1:

| Parameter | Default value | Meaning |
| --- | --- | --- |
| `testFailureIgnore` | `false` | Failures/errors make the goal fail; build normally FAILS |
| `rerunFailingTestsCount` | `0` | Do not retry failing tests |
| `failOnFlakeCount` | `0` | No flake threshold enforced; flakes are only recorded if retries are enabled |
| `failIfNoTests` | `false` | By default, does not fail solely because zero tests were discovered |
| `failIfNoSpecifiedTests` | `true` | When `-Dtest=...` selects specific tests and none match, fails by default |
| `skipTests` | `false` | Do not skip test execution |
| `skipAfterFailureCount` | `0` | Do not stop early after N failures/errors |

**Recommended CI policy:** fail on real test errors, fail when a module expected to have tests finds none, and never silently skip tests. If an organization permits flaky retries, preserve reports and enforce strict limits.

`failOnFlakeCount` has a special convention: `0` means **no threshold**, **not "zero flakes allowed."** To fail the build on the first recorded flake in a supporting plugin, set `failOnFlakeCount=1`.

## 6. Runnable Java 17 project: passing, failing, and flaky tests

We will create a Maven project that **runs green by default**, yet lets us enable two groups of **intentionally faulty** tests via JVM system properties. This lets learners practice failure policies without keeping default `mvn clean verify` runs permanently red.

Structure:

~~~text
test-policy-lab/
├── pom.xml
└── src/
    ├── main/java/demo/testing/Calculator.java
    └── test/java/demo/testing/
        ├── CalculatorTest.java
        ├── FailureGalleryTest.java
        └── FlakyDemoTest.java
~~~

Requires Java 17+, a Maven compatible with pinned plugins, and access to download Maven dependencies from a valid repository. The flake demo intentionally writes a **marker under `target`** and must never be added to production CI.

### 6.1. Complete `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo.testing</groupId>
    <artifactId>test-policy-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <demo.failure>false</demo.failure>
        <demo.flake>false</demo.flake>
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
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <demo.failure>${demo.failure}</demo.failure>
                        <demo.flake>${demo.flake}</demo.flake>
                    </systemPropertyVariables>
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

Explanation:

- `junit-jupiter` supplies JUnit Jupiter annotations and assertions in `test` scope only.
- Surefire 3.6.1 is used to illustrate rerun/flaky features in this lesson; **the version is pinned for the example**, not a promise that it stays the latest forever.
- `failIfNoTests=true` prevents "green build with zero discovered tests" on modules designed to have unit tests.
- `demo.failure` and `demo.flake` default to `false` and pass into the **forked test JVM** via `systemPropertyVariables`. CLI flags can override them with `-Ddemo.failure=true` or `-Ddemo.flake=true`.
- `rerunFailingTestsCount`, `failOnFlakeCount`, and `testFailureIgnore` are intentionally omitted from the POM so CLI user properties can demonstrate each policy without being overridden by fixed XML config.
- The demo uses no Spring or database, separating logic/test issues from infrastructure issues.

### 6.2. `src/main/java/demo/testing/Calculator.java`

~~~java
package demo.testing;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }

    public static int divide(int numerator, int denominator) {
        if (denominator == 0) {
            throw new IllegalArgumentException("division by zero");
        }
        return numerator / denominator;
    }

    public static void main(String[] args) {
        System.out.println("2 + 2 = " + add(2, 2));
    }
}
~~~

Runs standalone on Java 17 after Maven compiles it. Uses `Math.addExact` to catch integer overflow rather than wrapping silently. No runtime dependencies outside the JDK.

### 6.3. `src/test/java/demo/testing/CalculatorTest.java`

~~~java
package demo.testing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(4, Calculator.add(2, 2));
    }

    @Test
    void dividesNormally() {
        assertEquals(2, Calculator.divide(8, 4));
    }

    @Test
    void rejectsZeroDenominator() {
        IllegalArgumentException error =
                assertThrows(IllegalArgumentException.class,
                        () -> Calculator.divide(8, 0));
        assertEquals("division by zero", error.getMessage());
    }
}
~~~

These are **three valid tests**:

- `addsTwoNumbers` and `dividesNormally` check normal paths.
- `rejectsZeroDenominator` checks the **application's error path**, yet the test **PASSES** because the expected exception is asserted.

Do not confuse "testing an error condition" with "a failing test run."

### 6.4. `src/test/java/demo/testing/FailureGalleryTest.java`

~~~java
package demo.testing;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;

@EnabledIfSystemProperty(named = "demo.failure", matches = "true")
class FailureGalleryTest {
    @Test
    void intentionallyFailsAssertion() {
        assertEquals(5, Calculator.add(2, 2));
    }

    @Test
    void intentionallyThrowsUnexpectedException() {
        throw new IllegalStateException("demo unexpected exception");
    }
}
~~~

Both tests are enabled **only when JVM property `demo.failure=true`**. By default, JUnit Jupiter **discovers yet disables** the class because the property is `false`. Never put intentionally broken tests in production sources; they exist here to demonstrate how Surefire reports failures and errors.

When enabled, the first test fails with `expected: <5> but was: <4>` (exact format varies by JUnit). The second throws an unexpected `IllegalStateException`. Surefire normally records them under Failures and Errors in reports alongside stack traces, failing the build unless ignored.

### 6.5. `src/test/java/demo/testing/FlakyDemoTest.java`

~~~java
package demo.testing;

import static org.junit.jupiter.api.Assertions.fail;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;

@EnabledIfSystemProperty(named = "demo.flake", matches = "true")
class FlakyDemoTest {
    @Test
    void failsOnceThenPasses() throws IOException {
        Path marker = Path.of("target", "flaky-demo.marker");
        Files.createDirectories(marker.getParent());

        if (Files.notExists(marker)) {
            Files.writeString(marker, "first-attempt-was-here");
            fail("intentional first-attempt failure");
        }
    }
}
~~~

This is an **intentional demonstration of a state-dependent test**:

1. `clean` deletes `target`, including any existing marker.
2. On its first run, `failsOnceThenPasses` sees no marker, writes it, and calls `fail(...)`.
3. When Surefire **reruns the same test without cleaning in between**, the marker exists and the test PASSES.
4. Surefire can record a **flake** instead of a final failure, depending on rerun and reporting settings.

**Never use marker tricks to "fix" real flaky tests.** This anti-pattern is crafted strictly to observe retries. Good tests are independent of previous runs; a leftover marker from running `mvn test` without `clean` makes this demo pass immediately on the first attempt. When evaluating behavior, **start with `clean`** and never run multiple commands concurrently touching `target`.

## 7. Running the baseline: green when intentional faults are off

From `test-policy-lab`:

~~~bash
mvn -version
mvn -B -ntp clean test
~~~

Expected result:

- All three tests in `CalculatorTest` run and PASS.
- Both tests in `FailureGalleryTest` are disabled by JUnit since `demo.failure=false`.
- The test in `FlakyDemoTest` is disabled since `demo.flake=false`.
- Maven reports `BUILD SUCCESS`.

Summary statistics may show `Skipped` for conditionally disabled tests. How disabled containers/tests are counted depends on JUnit Platform and the Surefire provider; check the actual report rather than assuming a fixed number.

Then run Java `main`:

~~~bash
java -cp target/classes demo.testing.Calculator
~~~

**Exact stdout:**

~~~text
2 + 2 = 4
~~~

This Java command is separate; `mvn test` does not invoke `Calculator.main()`. Test reports are written under `target/surefire-reports`, typically including `TEST-*.xml` and `*.txt` files.

## 8. Enabling assertion failures and unexpected exceptions

Enable only the intentionally faulty tests:

~~~bash
mvn -B -ntp clean test -Ddemo.failure=true
~~~

Expectations:

1. `CalculatorTest` still PASSES.
2. `FailureGalleryTest.intentionallyFailsAssertion` reports a failed assertion.
3. `FailureGalleryTest.intentionallyThrowsUnexpectedException` reports an unexpected exception.
4. The flake test stays disabled since `demo.flake=false`.
5. Surefire returns an error; Maven finishes with `BUILD FAILURE` and a non-zero exit code.

Messages usually include class/method names:

~~~text
FailureGalleryTest.intentionallyFailsAssertion
expected: <5> but was: <4>

FailureGalleryTest.intentionallyThrowsUnexpectedException
java.lang.IllegalStateException: demo unexpected exception

BUILD FAILURE
~~~

This is an **illustrative excerpt**, not a real transcript. Line counts, ordering, and exact formatting depend on JUnit/Surefire. Do not assume failures and errors always print in source order.

To run only this class (once POM and sources are in place):

~~~bash
mvn -B -ntp test -Dtest=FailureGalleryTest -Ddemo.failure=true
~~~

To reproduce from a clean state, add `clean`:

~~~bash
mvn -B -ntp clean test -Dtest=FailureGalleryTest -Ddemo.failure=true
~~~

**Note:** `-Dtest=FailureGalleryTest` is a Surefire test class/method selector, not a Maven profile. It will not re-enable a test disabled by `@EnabledIfSystemProperty`; `demo.failure=true` is still needed.

## 9. Real reports: where to find the root cause?

Under Surefire defaults:

~~~text
target/surefire-reports/
├── TEST-demo.testing.CalculatorTest.xml
├── demo.testing.CalculatorTest.txt
├── TEST-demo.testing.FailureGalleryTest.xml
└── demo.testing.FailureGalleryTest.txt
~~~

This list illustrates common files; when tests are disabled or provider/plugin configs differ, file counts and names may vary.

In JUnit XML reports, test details typically appear under tags such as:

~~~xml
<testsuite name="..." tests="..." errors="..." skipped="..." failures="...">
    <testcase name="intentionallyFailsAssertion" classname="...">
        <failure message="..." type="...">...</failure>
    </testcase>
    <testcase name="intentionallyThrowsUnexpectedException" classname="...">
        <error message="..." type="...">...</error>
    </testcase>
</testsuite>
~~~

This is a **structural XML illustration with ellipsis placeholders for explanation**, not output to copy as a runnable file. Reports may also carry `system-out`, `system-err`, timings, and properties.

When handling an incident:

- Read the **first meaningful error**, not just `BUILD FAILURE` at the end.
- Record class/method, stack trace, exception type, and expected vs. actual assertion values.
- Check which tests were **skipped** and which actually executed.
- Verify JDK, Surefire, JUnit versions, module, active Maven profiles, and flags.
- If retries ran, keep **both initial failure details and rerun PASS details**, never only the final outcome.

Do not post full raw Surefire reports publicly if they contain test payloads, endpoints, tokens, or sensitive data.

## 10. Flaky tests: symptoms, causes, and identification

A test is **flaky** when its outcome varies under supposedly equivalent conditions — e.g., same commit, dependency versions, and test inputs, yet failing initially and passing on retry. It is a symptom of a real bug to investigate, not a "low-priority" test type.

Common causes:

| Category | Example cause | Mitigation |
| --- | --- | --- |
| **Time** | Comparing against `System.currentTimeMillis()`, waiting with `Thread.sleep(100)` | Inject `Clock`, fake schedulers, or wait with bounded condition polling |
| **Randomness** | Unseeded randomness generating different inputs each run | Log and fix reproducible seeds; save failing cases in property-based tests |
| **Concurrency** | Race conditions, deadlocks, failing to await Futures/tasks | Synchronize properly, manage executors, avoid assertions on unmonitored background threads |
| **Shared state** | Test A mutates a static cache or test DB used by Test B | Per-test isolation, setup/teardown, remove order dependence |
| **External services** | HTTP/DB/network rate limits, DNS, slow service startup | Use mocks/fakes in unit tests; isolate integration tests |
| **Environment** | Differing timezone, locale, OS, file separator, JDK version | Explicitly configure/restore environment; write portable code |
| **Filesystem** | Leftover files in `target`, colliding temp filenames | Use `@TempDir`, clean up, avoid shared paths |
| **Resource limits** | Overloaded CI CPU, low RAM, overly tight timeouts | Tune workload and timeouts empirically; collect metrics |
| **Order-sensitive tests** | Test depends on an earlier test running first | Set up own state; run randomized/repeated checks per policy |
| **Uncaught background exceptions** | Async task fails after the test finishes | Await completion and propagate errors back to the test thread |

A **consistently failing** test is not flaky. If it always fails on the same input, it is a deterministic regression or wrong assertion; fix it directly instead of retrying.

### 10.1. Investigation technique

A systematic workflow:

1. Record commit hash, JDK, Surefire/JUnit versions, OS, container image, and exact command line.
2. Run that **specific test** multiple times under controlled conditions (not an infinite loop).
3. Compare running **in isolation** vs. **inside the full suite**.
4. Compare local vs. CI, and sequential vs. parallel if applicable.
5. Capture seeds, timezone, locale, fake server state, test order, and thread dumps on hangs.
6. Check whether an earlier test's teardown leaked static state, files, ports, or DB rows.
7. Write a **deterministic regression test** reproducing the root cause rather than keeping random dependencies.
8. After fixing, re-run repeatedly under target conditions and track flake rates over time.

If measuring flake rate, define the denominator clearly: **flaky test cases divided by total executed test cases**, or **runs with at least one flake** — never mix the two metrics.

## 11. Rerunning failing tests in Surefire

Surefire supports retrying failed tests via:

~~~bash
mvn -B -ntp test -Dsurefire.rerunFailingTestsCount=2
~~~

With `2`, each failing test is retried **up to two additional times** after the initial run, i.e., up to three attempts total. If a test passes immediately, it is not rerun.

In current Surefire versions, this feature supports JUnit 4, JUnit Platform/JUnit Jupiter, and TestNG across providers/versions documented by Apache. **Do not cite Surefire 2.22.x docs to claim JUnit 5 lacks rerun support in Surefire 3.6.x**: support evolves across versions.

### When a retry succeeds

Suppose a test fails on attempt 1 and passes on attempt 2:

~~~text
Run 1: FAIL
Run 2: PASS
Flakes: 1
~~~

This illustrates the meaning, not literal Surefire log lines. With `rerunFailingTestsCount > 0` and default `failOnFlakeCount=0`, a recovered test lets the build **SUCCEED**, while Surefire records it as a **flake**.

### When all retries still fail

~~~text
Run 1: FAIL
Run 2: FAIL
Run 3: FAIL
BUILD FAILURE
~~~

With `rerunFailingTestsCount=2`, that is at most three attempts. This remains a **failing test**, even though retried; never report "flaky passed" if the final attempt failed.

### How Surefire reports XML on reruns

When a test fails then passes, XML may emit `<flakyFailure>` or `<flakyError>` elements capturing the failed attempts alongside the passing result. When every attempt fails, reports record `<failure>`/`<error>` for the primary failure and `<rerunFailure>`/`<rerunError>` for retry attempts.

CI that reads only `failures="0"` while ignoring `flakyFailure` **misses flakiness risk**. If retries are enabled, use parsers/reporters that understand Surefire's rerun XML format.

## 12. Controlled flake experiment

To test `FlakyDemoTest` alone, run the command below **from a clean state**:

~~~bash
mvn -B -ntp clean test -Dtest=FlakyDemoTest -Ddemo.flake=true -Dsurefire.rerunFailingTestsCount=1
~~~

In this run:

1. `clean` removes the marker.
2. First attempt FAILS and writes `target/flaky-demo.marker`.
3. Surefire reruns the test; the marker exists, so it PASSES.
4. The test is recorded as **flaky**.
5. Because `failOnFlakeCount` defaults to `0`, the build **can SUCCEED**, while the report retains evidence of the initial failure.

Inspect the class report:

~~~text
target/surefire-reports/TEST-demo.testing.FlakyDemoTest.xml
~~~

Relevant XML looks similar to:

~~~xml
<testcase name="failsOnceThenPasses" classname="demo.testing.FlakyDemoTest">
    <flakyFailure message="intentional first-attempt failure" type="...">
        ...
    </flakyFailure>
</testcase>
~~~

This is a **structural illustration**, not verbatim exact XML output. Elements, stack traces, and properties are generated by Surefire based on provider/version.

**Important:** This is an *intentionally constructed flake* using a marker file; re-running without `clean` makes it pass on the first try. That itself proves external test state causes flakiness. Never keep such code in a production unit test suite.

## 13. Strict policy: fail if any flake is detected

Surefire 3.6.1 supports `failOnFlakeCount` to fail the build when recorded flakes reach a configured positive threshold.

Try with the demo test:

~~~bash
mvn -B -ntp clean test -Dtest=FlakyDemoTest -Ddemo.flake=true -Dsurefire.rerunFailingTestsCount=1 -Dsurefire.failOnFlakeCount=1
~~~

Expectations:

- First attempt FAILS.
- Rerun PASSES.
- Surefire detects **1 flake**.
- Because the threshold is `1`, the build finishes **FAILURE** per the anti-flake policy, even though the last attempt passed.

Comparison of outcomes:

| Rerun | Flake threshold | Test after retries | Build policy |
| --- | --- | --- | --- |
| Disabled (0) | Any | Fails on first attempt | FAILS due to test failure |
| 1 rerun | `0` | Passes on retry, 1 flake | Can SUCCEED; flake is recorded |
| 1 rerun | `1` | Passes on retry, 1 flake | FAILS because flake threshold reached/met |
| 1 rerun | `1` | Fails both attempts | FAILS due to test failure |

`failOnFlakeCount=0` **is not** a zero-tolerance policy; it disables the flake threshold. For zero tolerance when retries are enabled, configure the lowest positive threshold `1`. Documentation across versions phrases this as "reaches threshold" or "more than" in different pages; in this lab, `1` is used to fail on the first flake per current goal parameters.

**Do not set high or unlimited retries** to "keep the pipeline green." Every rerun costs time, slows feedback, and masks race conditions. Keep retries low (e.g., 1–2) and track flake rates whenever enabled.

## 14. Policy ignoring failures: testFailureIgnore

A dangerous flag when misused:

~~~bash
mvn -B -ntp clean test -Ddemo.failure=true -Dmaven.test.failure.ignore=true
~~~

It tells Surefire **not to fail the build solely due to test failures/errors** (within plugin/goal support). In the demo, tests still run and write failure/error reports, yet Maven can finish with `BUILD SUCCESS` despite red tests.

Surefire documentation warns that this option **is not recommended** for regular use.

Distinguish two actions:

- **Ignoring test failures**: tests run and record errors, yet Maven does not block the build.
- **Skipping test execution**: tests never run, producing no fresh result evidence.

Never enable `maven.test.failure.ignore=true` on a release pipeline merely to ship faster without another reviewed quality gate. When a build is green due to ignoring failures, explicitly report **tests FAILED**; otherwise readers mistake the artifact's quality.

### Conditionally valid use case

In a diagnostic or data-collection pipeline, you might collect reports despite test failures, while **the artifact publishing step** still depends on a mandatory gate evaluating test results. Depending on the CI system, a cleaner design is letting the test step fail while configuring **report/artifact upload to run even on failure**. Never turn "report uploaded" into "build succeeded."

## 15. Zero tests: failIfNoTests and test discovery

A module has Java code, yet tests were renamed or moved. Maven Surefire can still report `BUILD SUCCESS` with zero tests discovered because `failIfNoTests` defaults to `false`.

In the demo project we set:

~~~xml
<failIfNoTests>true</failIfNoTests>
~~~

so a project **obligated to have unit tests** fails if zero tests are found by provider logic.

Common naming conventions discovered by Surefire:

~~~text
Test*.java
*Test.java
*Tests.java
*TestCase.java
~~~

These are Surefire's common default patterns; providers and `includes`/`excludes` can customize them.

For instance, `CalculatorCheck.java` is not automatically discovered without changing `includes`. Never assume `@Test` in source means Surefire runs that class under every setup.

### Distinguishing two parameters

- `failIfNoTests`: policy when **no tests run/are discovered** by the plugin.
- `failIfNoSpecifiedTests`: policy when specific tests were requested with `-Dtest=...` and none matched; defaults to `true`.

Example mistyped selector:

~~~bash
mvn -B -ntp test -Dtest=MissingCalculatorTest
~~~

causes Surefire to fail because no tests match the specified pattern.

**Special case:** Discovering tests that JUnit skips due to `@Disabled` or conditional annotations is **different** from finding zero tests. `failIfNoTests` alone will not catch a suite where every test is disabled; CI should inspect **executed** vs. `skipped` counts and enforce sensible minimums.

A multi-module parent with `packaging=pom` and no tests should not inherit the exact same policy as a `jar` unit-test module without scoping configuration appropriately.

## 16. skipTests, maven.test.skip, and skipped by annotation

Different ways tests get skipped:

| Mechanism | What typically happens? | Risk |
| --- | --- | --- |
| `-DskipTests` | Surefire skips **test execution**, while test sources may still compile | No fresh test results |
| `-Dmaven.test.skip=true` | Compiler Plugin and Surefire may skip both **test compilation** and execution | Hides compile errors in test code |
| `@Disabled` / unmatched `@EnabledIfSystemProperty` | JUnit discovers yet skips specific tests | Coverage drops while build stays green |
| `-Dtest=SomeTest` | Selects only one test/class pattern, not a full skip | Remaining tests do not run |

Example commands:

~~~bash
mvn -B -ntp clean package -DskipTests
mvn -B -ntp clean package -Dmaven.test.skip=true
~~~

These two commands **are not substitutes for `mvn clean verify`**. Without a documented exception, never use them as primary CI quality gates.

**Version note:** starting in Failsafe 3.6.x, the `skipTests` user property binding was separated so it does not accidentally skip integration tests too. To skip integration tests, use `-DskipITs` where supported; to broad-skip with `maven.test.skip`, understand its full scope. Never copy a flag from old plugin docs assuming identical behavior across versions.

## 17. Stopping after N errors: skipAfterFailureCount

When a large suite fails repeatedly from the same issue, Surefire provides:

~~~bash
mvn -B -ntp test -Dsurefire.skipAfterFailureCount=1
~~~

With `1`, the plugin requests skipping remaining tests after the first failure/error, within limits of the provider and fork/parallel execution model.

**Do not treat this as a guarantee that "at most one test runs after the first failure."** Under parallel/forked execution, already-scheduled tests can still finish due to concurrency and provider boundaries. Thus, it **reduces feedback latency**, rather than enforcing strict sequential stop semantics under all concurrency modes.

Do not use skip-after-failure in pipelines meant to **collect all suite failures** for triage, because later failures remain unexecuted.

Contrast with reruns:

- `skipAfterFailureCount` cuts short **other tests** after a failure.
- `rerunFailingTestsCount` increases attempts **of the failing test** to check recovery.

Both can be combined in supporting Surefire versions/providers, though interactions and reporting must be verified on your exact version.

## 18. Testing timeouts: timeouts should not create new flaky tests

JUnit Jupiter provides assertions such as:

~~~java
import static org.junit.jupiter.api.Assertions.assertTimeout;
import java.time.Duration;

assertTimeout(Duration.ofSeconds(2), () -> {
    int result = Calculator.divide(8, 4);
    assertEquals(2, result);
});
~~~

This is an **illustrative code snippet placed inside a test method**, not a standalone Java file. It assumes `assertEquals` is imported and `Calculator` is in scope.

Points to watch:

- `assertTimeout` measures elapsed time and fails if exceeded; it is **non-preemptive**, meaning it does not forcibly abort slow code right at the deadline.
- `assertTimeoutPreemptively` executes differently and may run the code on a separate thread, affecting thread-local state, transactions, or security contexts.
- Never pick tight timeouts solely because a local laptop is fast. Variable load on CI runners makes tight timeouts flaky.
- For pure logic unit tests, prefer mock clocks and deterministic tests over real-time waits.
- For async application code, await completion properly and propagate async exceptions back to the test thread instead of calling `Thread.sleep` and guessing.

For CI-level timeouts protecting an **entire forked JVM** or catching deadlocks, Surefire has separate fork/timeout parameters distinct from JUnit assertion timeouts.

## 19. Quarantining flaky tests: isolate temporarily, never forget

When a flaky test severely disrupts CI and cannot be fixed immediately, **quarantine** is a managed temporary step. Never silently delete tests or leave `@Disabled` indefinitely.

An organizational process may require:

1. Open an issue with an owner, start date, and remediation deadline.
2. Record flake type, frequency, environment, and links to failing CI reports/runs.
3. Isolate **only the specific test or narrow group** from the main gate — never disable an entire module.
4. Run quarantined tests in an **independent job** to keep collecting failure signals.
5. Enforce a time limit; review on schedule and remove from quarantine once fixed.
6. Never allow quarantined tests to mask critical security or safety bugs without explicit sign-off.

With JUnit tags:

~~~java
@Tag("quarantine")
@Test
void knownIntermittentScenario() {
    // check problematic scenario
}
~~~

This is an **illustrative code snippet**, not a complete test. JUnit Platform or Surefire can be configured to include/exclude that tag in separate goals. Never assume `@Tag` **automatically** skips a test; an explicit filter config must match it, and reports must track quarantined tests clearly.

**Distinction:** `@Disabled` prevents execution; `@Tag("quarantine")` only labels the test for filtering and still executes unless filtered out.

## 20. Recommended CI policy by stage

An organization can define clear policies across three stages:

| Stage | Testing policy | Rationale |
| --- | --- | --- |
| PR/merge gate | Unit tests must run and PASS; no failure ignoring; optionally fail on first flake | Prevent regressions from entering main |
| Nightly/soak | Run repeatedly with varying seeds/conditions; record flake rates/reports | Surface flakiness and races before scaling |
| Release gate | Must have valid test results for the exact artifact; no masked failures | Block releases when quality signals are untrustworthy |

A simple policy baseline might look like:

~~~text
requiredUnitTestsExecuted > 0
unrecoveredFailures = 0
unrecoveredErrors = 0
allowedFlakes = 0
ignoredTestFailures = false
requiredTestReportPresent = true
~~~

This is a **conceptual policy specification**, not a Maven config file or CI expression syntax. Thresholds vary by organization; special modules without unit tests need documented exceptions.

If an organization permits temporary retries to curb noise, specify:

- How many retries?
- Which tests are eligible for retries?
- Does a flake fail a PR?
- After how many days or occurrences must a flake be fixed?
- Where are XML/report artifacts stored and who monitors them?
- Are any tests strictly ineligible for quarantine (security, financial data, safety-critical)?

Never treat "retry until PASS" as a complete testing policy.

## 21. Maven and CI exit codes

Maven returns a **process exit status** that CI uses to decide step success or failure. In default mode:

~~~bash
mvn -B -ntp clean verify
~~~

if unit tests fail, Maven typically returns a non-zero exit code, and CI should mark the pipeline/gate failed.

Conversely, with:

~~~bash
mvn -B -ntp clean verify -Dmaven.test.failure.ignore=true
~~~

Surefire may allow the build to succeed despite red tests. A job relying on **exit code alone** misjudges safety without reading reports. Strict policies therefore forbid ignoring failures or add an independent report-checking step that fails properly.

In shells:

- Linux/macOS checks Maven's exit status via `$?`.
- PowerShell checks `$LASTEXITCODE` for native processes.
- CI platforms evaluate step exit status according to their own rules.

Never write in scripts:

~~~bash
mvn clean verify || true
~~~

and treat it as a valid gate. That forces the shell to swallow errors; if a pipeline must upload reports after failure, keep **the test step marked failed** and trigger only the report-publishing step on failure.

## 22. Multi-module setups: where should failure policies live?

In a multi-module Reactor:

~~~text
company-system/
├── pom.xml               (packaging pom)
├── api/pom.xml           (has unit tests)
├── service/pom.xml       (has unit tests)
└── bom/pom.xml           (packaging pom, no tests)
~~~

If `<failIfNoTests>true</failIfNoTests>` is forced unconditionally on **every module**, a POM-only module without tests can trigger unwanted failures if Surefire executes there. Better practice:

1. Manage **plugin versions** and shared defaults in the parent `<pluginManagement>`.
2. Enable mandatory test checks on modules expected to contain unit tests.
3. Distinguish library, application, BOM, aggregator, and test-only modules.
4. Track test counts **per module** in CI, not just the Reactor total.
5. When Maven `-pl` builds only a subset of modules, never treat it as full-repo verification.
6. If CI needs upstream dependencies built, use appropriate Reactor options like `-am` when needed.

A failing module can halt the Reactor or skip downstream modules depending on fail mode. `-fae` (fail at end) continues independent modules per Maven rules and aggregates failures **without turning failing tests into PASS**. `-ff` (fail fast) stops sooner, whereas `-fn` (fail never) lets the overall build report success despite failures, making it unsuitable for release gates.

## 23. Test class naming and running a specific test

Useful commands:

~~~bash
mvn -B -ntp test -Dtest=CalculatorTest
mvn -B -ntp test -Dtest=CalculatorTest#rejectsZeroDenominator
mvn -B -ntp clean test -Dtest=FailureGalleryTest -Ddemo.failure=true
~~~

On shells that treat `#` specially (e.g., as a comment or fragment), quote the entire argument:

~~~bash
mvn -B -ntp test "-Dtest=CalculatorTest#rejectsZeroDenominator"
~~~

Key plugin options:

- `includes`/`excludes` restrict test classes by pattern.
- `-Dtest=...` overrides class/method selection during diagnostics.
- `failIfNoSpecifiedTests` catches non-matching test selectors.
- JUnit `@Tag` + provider/filters select groups of tests by tag.
- Maven profiles can define dedicated runs for smoke/slow tests; report clearly what actually executed.

Never leave a narrow test selector on a release gate when policy requires **all unit tests**.

## 24. When Surefire cannot run: not an assertion failure

Distinguish infrastructure errors from test logic errors:

| Message / symptom | Possible cause | What to check |
| --- | --- | --- |
| `PluginResolutionException` | Cannot download Surefire or plugin dependencies | Plugin repositories, mirrors, server credentials |
| `Could not find artifact junit-jupiter` | Maven missing test dependency | Repositories, dependency coordinates, release policy |
| Fork JVM terminated unexpectedly | Process crash, OOM, bad JVM options | Surefire dumps/logs, `argLine`, JDK, system resources |
| `No tests were executed` | Wrong naming/filter, no tests, provider mismatch | Includes/excludes, test annotations, `failIfNoTests` |
| `NoClassDefFoundError` in test | Missing or mismatched runtime test classpath dependency | `dependency:tree`, classpath, reports |
| Tests PASS locally yet FAIL in CI | Differing locale/timezone/filesystem/CPU/network | Pin environment, remove hidden global state |
| Tests fail only in full-suite runs | Order/shared state/race conditions | Isolation, cleanup, randomized/repeated runs |
| `BUILD SUCCESS` despite failing tests | `testFailureIgnore`, Maven `-fn`, or ignored exit status | Check invocation, config, and reports |

Do not fix every error by raising timeouts or adding reruns. If Surefire cannot launch the test JVM, `rerunFailingTestsCount` will not solve the root cause; it targets **test-case failures**, not arbitrary infrastructure breakdowns.

## 25. Avoid confusing Surefire with Failsafe

In Maven, commonly:

- **Surefire Plugin** runs unit tests in the `test` phase.
- **Failsafe Plugin** runs integration tests in `integration-test` and `verify` phases when configured.

Surefire typically discovers names like `*Test.java`; Failsafe typically uses patterns like `*IT.java` and `*ITCase.java`. Naming is a convention, not the only difference.

When using Failsafe, do not end CI at `mvn integration-test` in Maven 3 workflows needing cleanup and result evaluation in `verify`. Run `mvn verify` to cover all bound steps.

Check Failsafe's ignore/skip/retry parameters against the **exact goal and version**. Never assume Surefire properties like `skipTests` or `rerunFailingTestsCount` map identically in your current Failsafe version.

This lesson focuses on **unit test reliability and failure policies**; integration tests often require additional policies for external services, environments, long-running setup, and cleanup.

## 26. Strategies for fixing flaky tests, not just retrying

Suppose a test checks the current date:

~~~java
assertEquals("2026-11-10", service.currentDate());
~~~

Failures can occur when the test depends on the host clock or timezone. The proper fix is **injecting `Clock`** and fixing the instant/zone in tests.

Java 17 snippet example:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
        Instant.parse("2026-11-10T00:00:00Z"),
        ZoneOffset.UTC
);
~~~

Code needing the date then calls `LocalDate.now(fixed)` instead of `LocalDate.now()`. This is an **illustrative design snippet**, not an addition to the Calculator project.

Other strategies:

- Replace real services with fakes/mocks in **unit tests**.
- Use `@TempDir` instead of shared file paths.
- Isolate database transactions and fixtures per test.
- Eliminate static mutable state shared across test methods.
- Use `CompletableFuture.join/get` or proper synchronization to await async work instead of guessing sleep durations.
- For randomness, log seeds and generate reproducible test data.
- Enable parallel execution only after code and test state are isolated or synchronized.
- If a flaky test exposes a genuine concurrency bug, do not hide it as serial-only without an issue; fix the production bug or write targeted concurrency tests.

**Goal of fixing:** make tests independent of run order and unintended state, not merely raising `rerunFailingTestsCount`.

## 27. Decision scenarios

### Scenario A: new assertion failure after a commit

**Action:** fail the PR gate; reproduce via `-Dtest=...`, compare expected vs. actual, and fix the code or review and update the test expectation. Never retry to hide a deterministic failure.

### Scenario B: test fails once, passes on rerun

**Action:** log the flake, preserve XML/stack traces, open an issue; under strict policy, set `failOnFlakeCount=1` to block the PR. Never claim "bug gone" just because the final attempt passed.

### Scenario C: tests do not run yet the pipeline is green

**Action:** inspect class names, includes/excludes, `skipTests`/`maven.test.skip`, annotations, and report counts. For modules requiring tests, enable `failIfNoTests=true` and monitor executed test counts.

### Scenario D: test relies on an external API that intermittently errors

**Action:** move real API calls into integration tests; use stubs/fakes in unit tests. When external contracts must be tested, run Failsafe in a controlled environment.

### Scenario E: test is slow yet deterministic

**Action:** profile, separate fast unit tests from integration tests, optimize fixtures. Never skip all unit tests or enable `testFailureIgnore=true` just for faster pipelines.

### Scenario F: need to gather all suite failures

**Action:** do not enable fail-fast skipping prematurely, or run a dedicated CI/nightly job to collect everything. In a Maven Reactor, `-fae` aggregates module failures while keeping the build failed.

### Scenario G: pipeline has many historical flakes

**Action:** triage by owner and root cause, set an error budget/flaky threshold and remediation deadline; quarantine intentionally only when truly necessary while keeping a mandatory job monitoring quarantined tests.

## 28. Self-check exercises with answers

1. **Code intentionally throws `IllegalArgumentException` and the test checks it with `assertThrows`: PASS or FAIL?**  
   **Answer:** PASS; that is a successful error-path test.

2. **What does `assertEquals(5, Calculator.add(2, 2))` produce?**  
   **Answer:** An assertion failure, because the result is `4`.

3. **A test throws an unexpected `IllegalStateException`?**  
   **Answer:** Test error; Surefire normally records an Error in reports depending on the provider.

4. **Is a flaky test a test that always FAILS?**  
   **Answer:** No. It passes and fails inconsistently under equivalent conditions.

5. **What is the maximum total attempts with `rerunFailingTestsCount=2`?**  
   **Answer:** Three attempts: the initial run plus two retries.

6. **Should a test that fails then passes on rerun be recorded?**  
   **Answer:** Yes. It is a flake, not a clean PASS.

7. **Is `failOnFlakeCount=0` zero tolerance?**  
   **Answer:** No. Zero disables the flake-count failure threshold.

8. **How do you make Maven fail immediately when one flake is recorded in supporting Surefire?**  
   **Answer:** Set `rerunFailingTestsCount>0` together with `failOnFlakeCount=1` and inspect the report.

9. **What does `mvn clean test -Ddemo.failure=true` do in the lab?**  
   **Answer:** Runs two intentionally failing tests and fails the build by default.

10. **Does `-Dmaven.test.failure.ignore=true` stop tests from running?**  
    **Answer:** Not by nature; it ignores test failures for the Maven build status rather than skipping execution.

11. **Are `-DskipTests` and `-Dmaven.test.skip=true` identical?**  
    **Answer:** No. The second can also skip test compilation across supporting Compiler/Surefire plugins.

12. **Does `failIfNoTests=true` catch a suite where every test is `@Disabled`?**  
    **Answer:** No. You must inspect executed and skipped counts in reports.

13. **Why does the flake demo need `clean`?**  
    **Answer:** To delete the marker under `target`; if the marker remains, the first attempt passes.

14. **A test failing only when the full suite runs usually hints at what?**  
    **Answer:** Order dependence, global state, shared fixtures, race conditions, or missing cleanup.

15. **Should you use `Thread.sleep(100)` to "fix" async tests?**  
    **Answer:** No. Properly await event/operation completion with controlled timeouts.

16. **If CI checks only Maven's exit code while Surefire enables failure ignoring, what can be misread?**  
    **Answer:** The build looks green despite failing tests; check flags and reports.

17. **How do you run only `CalculatorTest`?**  
    **Answer:** `mvn test -Dtest=CalculatorTest`.

18. **Where are Surefire reports usually stored by default?**  
    **Answer:** `target/surefire-reports`, containing XML and text files.

19. **Distinguish `-fae` and `-fn` in a Maven Reactor.**  
    **Answer:** `-fae` continues eligible modules and still reports errors at the end; `-fn` is unsuitable as a quality gate because it suppresses failure status.

20. **What is the long-term fix for a flaky test?**  
    **Answer:** Find the root cause and make the test deterministic and isolated, rather than retrying until green.

## 29. Project failure policy checklist

- [ ] Lock and verify compatibility of JDK, Maven, Surefire, and JUnit versions.
- [ ] Keep unit tests in `src/test/java` with class names matching test discovery.
- [ ] Write assertions verifying clear contracts; validate expected exceptions with `assertThrows`.
- [ ] Keep every test independent of run order and leftover state from previous runs.
- [ ] Avoid relying on real clocks, unseeded randomness, or live networks in unit tests.
- [ ] Run `mvn clean test` or `clean verify` in CI per policy.
- [ ] Ensure test failures/errors fail the build; do not enable failure ignoring by default.
- [ ] Enable `failIfNoTests` on modules genuinely requiring unit tests.
- [ ] Monitor executed test counts, failures, errors, skipped counts, and flakes in CI.
- [ ] If retries are enabled, cap retry counts and retain all attempt records in reports.
- [ ] Set `failOnFlakeCount` explicitly; remember `0` means unlimited.
- [ ] Track every flake with an owner, issue, root-cause investigation, and due date.
- [ ] If quarantined, maintain a dedicated monitoring job and removal policy.
- [ ] Never use `skipTests` or `maven.test.skip` to silently bypass gates.
- [ ] Upload test reports even when the test step fails, without masking the failed step status.
- [ ] Enable parallel execution only after verifying isolation and absence of races.
- [ ] Separate Surefire unit tests from Failsafe integration tests.
- [ ] Verify the right Reactor modules and never use `-fn` on a release gate.
- [ ] Redact secrets, internal URLs, and customer data from logs and reports.
- [ ] Never declare a build safe merely because a flaky test's final retry passed.

## Official documentation

- [Apache Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/): `surefire:test` goal, `test` lifecycle phase, and reports.
- [Surefire Goal Parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html): `testFailureIgnore`, `failIfNoTests`, `failOnFlakeCount`, `rerunFailingTestsCount`, `skipAfterFailureCount`, and defaults.
- [Surefire — Rerun Failing Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/rerun-failing-tests.html): reruns, flaky tests, XML reports, and flake thresholds.
- [Surefire — Skipping Tests After Failure](https://maven.apache.org/surefire/maven-surefire-plugin/examples/skip-after-failure.html): early stopping and limits under parallel/forked runs.
- [Surefire — Skipping Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/skipping-tests.html): distinguishing `skipTests` and `maven.test.skip`.
- [Surefire — Inclusion/Exclusion](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html): test class names and filter patterns.
- [Apache Maven — Introduction to Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `test`, `package`, `verify` phases, and Maven reactor behavior.
- [JUnit 5 User Guide — Assertions](https://docs.junit.org/5.11.4/user-guide/): `assertThrows`, `assertEquals`, lifecycle, conditional test execution, and test design.
- [JUnit User Guide — Conditional Test Execution](https://docs.junit.org/5.14.2/writing-tests/conditional-test-execution.html): `@EnabledIfSystemProperty`, `@Disabled`, and runtime conditions.
- [Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/): distinguishing integration test goals from Surefire.

**Conclusion:** A failing unit test must be a **trustworthy red signal**, a flaky test must be **recorded and fixed**, and a skipped test must be **visible in reports**. Maven Surefire supports failure policies, reruns, and flake limits, yet it cannot supply quality policy on behalf of your organization. Keep tests deterministic, cap retries, protect CI exit status, and inspect reports before declaring a build passing.
