# Reading `failsafe-reports` and Comparing Results Against Unit Tests in Maven

## 1. The problem: which test layer caused `BUILD FAILURE`?

In a Maven project, two test groups are typically organized separately:

- **Unit tests**: verify the behavior of small components, usually running in the `test` phase via **Maven Surefire Plugin**.
- **Integration tests (IT)**: verify collaboration across multiple components, the filesystem, databases, HTTP services, or deployment environments, usually running in the `integration-test` phase via **Maven Failsafe Plugin** and verified in the `verify` phase.

Suppose the terminal prints:

~~~text
[INFO] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
...
[ERROR] There are test failures.
[INFO] BUILD FAILURE
~~~

A single `Tests run` line is not enough to answer: which tests just ran, whether unit or integration failed, whether the failure is an assertion or an exception, and whether Failsafe was verified in `verify`.

Maven separates reports into two directories by default:

~~~text
target/surefire-reports/   # Unit tests: Maven Surefire Plugin
target/failsafe-reports/   # Integration tests: Maven Failsafe Plugin
~~~

This Knowledge lesson belongs to the **Integration Testing** topic and focuses on **reading, interpreting, and comparing reports**—not just memorizing the two plugin names.

After this lesson, you can:

1. Tell which reports come from Surefire and which come from Failsafe.
2. Read `*.txt`, `TEST-*.xml`, and `failsafe-summary.xml` for their intended purpose.
3. Explain `tests`, `failures`, `errors`, `skipped`, `time`, stack traces, and testcase identity.
4. Distinguish a unit test failure that stops the build early from an integration test failure recorded by Failsafe and checked at `verify`.
5. Explain why `mvn integration-test` is not a complete integration-test lifecycle command.
6. Run a Java 17/JUnit 5 project containing **both unit tests and real integration tests**, and compare both sets of reports.
7. Intentionally trigger an IT failure to observe logs, XML, summary, and Maven exit status.
8. Aggregate results in multi-module/CI builds without double-counting stale reports, reruns, or overlapping suites.
9. Handle "missing report", skipped tests, undiscovered suites, and flaky tests.

**Scope boundaries:** Maven 3.x, Java 17, and Surefire/Failsafe Plugin version `3.5.4` in the examples. Filenames, XML formats, metrics, and reporting behavior may change if a project uses other plugins/report extensions. Logs/PIDs/timings shown here are **illustrative** unless explicitly marked "exact" stdout.

## 2. Where do Surefire and Failsafe differ?

| Criterion | Maven Surefire Plugin | Maven Failsafe Plugin |
| --- | --- | --- |
| Primary test group | Unit test | Integration test |
| Main goal(s) | `surefire:test` | `failsafe:integration-test` and `failsafe:verify` |
| Typical phase(s) | `test` | `integration-test` and `verify` |
| Default report directory | `target/surefire-reports` | `target/failsafe-reports` |
| Per-test-class reports | `TEST-*.xml` and `*.txt` | `TEST-*.xml` and `*.txt` |
| Additional summary file | No mandatory `failsafe-summary.xml` equivalent | `failsafe-summary.xml` |
| Failure handling | Normally stops build at `test` unless ignored | Records results at `integration-test`, inspects and may fail build at `verify` |
| Default naming convention | `Test*.java`, `*Test.java`, `*Tests.java`, `*TestCase.java` | `IT*.java`, `*IT.java`, `*ITCase.java` |

These are **common defaults**. A project can customize includes/excludes, report directories, test providers, and executions; do not treat filenames as absolute proof of test type if the real POM changed the policy.

### Why does Failsafe need the `verify` goal?

An integration test may require a service started in `pre-integration-test` and stopped in `post-integration-test`. If a test fails and halts the build right in `integration-test`, the service might not be cleaned up.

Failsafe is designed to record IT results in `failsafe:integration-test` yet **not turn an assertion failure into an immediate build error in this phase**. The lifecycle then gets a chance to run `post-integration-test`, after which `failsafe:verify` inspects the results and returns a build failure if needed.

~~~text
validate → compile → test (Surefire)
                │
                ▼
             package
                │
                ▼
        pre-integration-test
                │
                ▼
        integration-test (Failsafe runs ITs, writes reports)
                │
                ▼
        post-integration-test (cleanup if bound)
                │
                ▼
        verify (Failsafe reads summary to decide PASS/FAIL)
~~~

**Command to run when executing full integration tests:**

~~~bash
mvn clean verify
~~~

Do not treat `mvn integration-test` as concluding "ITs were fully verified" in a workflow with setup/cleanup, because that command skips the subsequent `post-integration-test` and `verify` phases. `verify` passes through both.

**Important exception:** if a unit test fails before `integration-test`, the build can stop at Surefire with **no Failsafe reports** in the current run. That does not mean integration tests passed.

## 3. Reading the report directory structure accurately

For a module that ran completely and has two unit test classes and two IT classes, the output tree can look like:

~~~text
target/
├── surefire-reports/
│   ├── demo.PriceCalculatorTest.txt
│   ├── demo.ReceiptIdsTest.txt
│   ├── TEST-demo.PriceCalculatorTest.xml
│   └── TEST-demo.ReceiptIdsTest.xml
└── failsafe-reports/
    ├── demo.ReceiptFlowIT.txt
    ├── demo.ReceiptGateIT.txt
    ├── TEST-demo.ReceiptFlowIT.xml
    ├── TEST-demo.ReceiptGateIT.xml
    └── failsafe-summary.xml
~~~

This is the **expected layout for the practice project**; plugins may also produce additional output/debug files, especially if a forked JVM behaves abnormally.

### Which files should you read first?

1. **`*.txt`**: quickly read test counts and error messages per **test class**, convenient for humans.
2. **`TEST-*.xml`**: structured results for CI parsing, including suite counts and individual testcases.
3. **`failsafe-summary.xml`**: Failsafe's aggregate IT summary used by `failsafe:verify`.
4. **Console log + exit code**: confirm which phase Maven reached and whether the build PASSED/FAILED.
5. **`*.dump`/`*.dumpstream` if present**: help diagnose fork/crash/communication issues; not standard test reports.

Read in this order to avoid a classic mistake: seeing one `TEST-*.xml` file with three passing tests and concluding the whole build passed, while another suite failed or `verify` never ran.

### Directories can be customized

If a plugin sets `<reportsDirectory>` or the Maven build directory differs from default, reports are not guaranteed to sit in `target/failsafe-reports` or `target/surefire-reports`. Check the actual configuration with:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

In multi-module Maven, **each module typically has its own `target/`**. Do not inspect only `target` at the aggregator root and conclude no modules produced reports.

## 4. How to read `*.txt` files

A text report can contain:

~~~text
-------------------------------------------------------------------------------
Test set: demo.ReceiptFlowIT
-------------------------------------------------------------------------------
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 0.037 s -- in demo.ReceiptFlowIT
~~~

This is an **illustrative line**; timings and separator formatting depend on the plugin/reporter.

Key fields:

| Field | Meaning |
| --- | --- |
| `Test set` | The test suite/class this report represents. |
| `Tests run` | Number of testcases recorded by the reporter in the test set. |
| `Failures` | Usually failed assertions, such as an `assertEquals` mismatch. |
| `Errors` | Exceptions or test execution errors outside assertion failures as classified by the reporter. |
| `Skipped` | Tests marked not to run/not executed per framework conditions or skip mechanisms. |
| `Time elapsed` | Execution duration per reporter; not necessarily total build duration. |

In many reports, a skipped test is still counted in `tests`; hence you can approximate (absent special cases like retries/flakes):

~~~text
passed = tests - failures - errors - skipped
~~~

However, **do not treat this formula as an absolute standard** across all providers and rerun modes: reports can record multiple attempts, `flakyFailure`/`flakyError`, or special testsuite aggregation. When exact numbers matter, inspect the XML and rerun configuration.

### `Failures` and `Errors` differ

Assertion mismatch example:

~~~java
assertEquals(42, actual);
~~~

If `actual=41`, JUnit throws `org.opentest4j.AssertionFailedError`; the test reporter usually records this under `failures`.

Unexpected exception example:

~~~java
int amount = Integer.parseInt("invalid");
~~~

If uncaught or unexpected by the test, the reporter usually records it under `errors`. Classification depends on the framework/plugin and specific exception; do not determine it solely by whether an exception was thrown. `assertThrows` turns an **expected** exception into a PASSing test.

### Stack traces help pinpoint the root cause

On failure, `*.txt` contains the test method name, message, and stack trace. Steps:

1. Find the **specific test method**.
2. Read the first meaningful assertion/exception line.
3. Determine whether the error comes from application code, test fixtures, mocks, the filesystem, or an external service.
4. Read `Caused by` if present to locate the root cause.
5. Cross-check against the XML of **that exact test class**, avoiding confusing a unit report for an IT report.

## 5. How to read `TEST-*.xml`

Structured XML works well with Jenkins, GitLab, GitHub Actions, and CI tools consuming JUnit-style reports.

Simplified example of a **passing suite**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="demo.ReceiptFlowIT"
           tests="2"
           errors="0"
           failures="0"
           skipped="0"
           time="0.037">
    <testcase name="checkoutCreatesReadableReceipt"
              classname="demo.ReceiptFlowIT"
              time="0.023"/>
    <testcase name="invalidReceiptIdIsRejected"
              classname="demo.ReceiptFlowIT"
              time="0.014"/>
</testsuite>
~~~

This is **minimal valid illustrative XML**, not a verbatim copy of what the plugin emits. Real reports can include `timestamp`, `hostname`, `properties`, `system-out`, and other fields.

### Meaning of elements/attributes

- `<testsuite>`: typically represents one class/test set; `tests` is the number of testcases counted by the reporter.
- `name`: suite/test set name.
- `time`: duration, typically in **seconds** and possibly decimal.
- `<testcase>`: one reported test case/method with `name`, `classname`, `time`.
- `<failure>`: assertion failure, possibly containing message, type, and stack trace.
- `<error>`: exception or error other than an assertion failure.
- `<skipped>`: reason the test was skipped, if present.
- `<system-out>` / `<system-err>`: standard output from the test when captured by the reporter.
- `<properties>`: environment/JVM property info if captured; **may contain sensitive data**.

A failing testcase typically looks like:

~~~xml
<testcase name="gateRejectsRequestedFailure"
          classname="demo.ReceiptGateIT"
          time="0.008">
    <failure message="Deliberate IT failure requested"
             type="org.opentest4j.AssertionFailedError">
        AssertionFailedError: Deliberate IT failure requested
    </failure>
</testcase>
~~~

This is only an **illustrative snippet** to explain `<failure>`. Real stack traces and messages can span multiple lines, source locations, and syntax variations.

### Avoid double-counting testcases in XML

When aggregating results:

- Count **each XML report belonging to the exact module and suite** once.
- Avoid summing both `tests` on `<testsuite>` **and** counting `<testcase>` nodes of the same suite—doing so doubles the total.
- If CI already generates an aggregate report, do not add the aggregate and module reports together.
- If rerun/flaky reporting is enabled, understand `flakyFailure`/`flakyError`, `rerunFailure`, and CI policy.
- Do not treat `0 failures` in one XML file as success when other XML files in the same module have errors/failures.

## 6. `failsafe-summary.xml`: the report for the `verify` step

Failsafe normally writes:

~~~text
target/failsafe-reports/failsafe-summary.xml
~~~

This file **differs** from `TEST-*.xml`. `TEST` XMLs record testcase details for human/CI analysis; `failsafe-summary.xml` is **Failsafe's executive summary**, consumed by `failsafe:verify`.

Illustrative structure:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<failsafe-summary result="0" timeout="false">
    <completed>3</completed>
    <errors>0</errors>
    <failures>0</failures>
    <skipped>0</skipped>
    <flakes>0</flakes>
</failsafe-summary>
~~~

This is an **example of the fields**, not a requirement that real files match the exact ordering, attributes, or have only five tags. Some versions include additional metadata/schema declarations and `failureMessage` when needed.

### Fields to understand

| Field | Role |
| --- | --- |
| `completed` | Number of completed testcase executions summarized per the plugin's model, not class names. |
| `errors` | Aggregated count of test errors. |
| `failures` | Aggregated count of assertion failures. |
| `skipped` | Count of skipped tests. |
| `flakes` (if present) | Flaky test information per reporter/version. |
| `result`, `timeout` | Failsafe's internal execution state; must be interpreted per the exact schema/version. |

**Do not use an arbitrary `result` value as a "DIY PASS/FAIL" without checking version documentation.** `failsafe:verify` is the component that interprets the summary file and decides build failure.

If the summary does not exist, possible causes include:

- The IT goal has not run because only `mvn test` was called.
- The build stopped early at unit tests/compilation.
- Failsafe executions were not bound to the lifecycle.
- The plugin was skipped by configuration.
- The report path was customized.
- The plugin/fork suffered a fatal error before writing the summary.
- You are looking at the wrong module or a stale artifact.

**Never conclude "no summary = integration tests PASS".** In CI, failing to find a report when tests were expected to run must be treated as an anomaly to investigate.

## 7. Comparing the two directories: same units, different targets

A comparison table after `mvn clean verify`:

| Group | Directory | Classes | Tests | Failures | Errors | Skipped | Example verdict |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Unit | `surefire-reports` | 2 | 3 | 0 | 0 | 0 | PASS |
| Integration | `failsafe-reports` | 2 | 3 | 0 | 0 | 0 | PASS, after `failsafe:verify` |

These are **target figures for the practice project**, not fixed values for other projects.

### Interpreting the comparison accurately

1. **Do not conflate contents:** the same `tests/failures/errors/skipped` fields exist, yet unit tests and ITs test different levels.
2. **Do not substitute one group for the other:** three passing unit tests do not prove an end-to-end flow can write a file, read a file, or reach a service.
3. **Do not just sum `tests`:** fewer tests than expected can indicate discovery failure, skips, changed patterns, or a build stopping before ITs.
4. **Read testcase identity:** a failure in `ReceiptGateIT` maps to integration logic/fixtures, rather than automatically blaming `PriceCalculatorTest`.
5. **Check Maven status:** Failsafe IT results not yet processed by `verify` are not the final status of the integration-test lifecycle.
6. **Check scope/module:** which module, POM, plugin version, and run produced these reports?

### Distinguishing class count from test method count

A single `TEST-demo.ReceiptFlowIT.xml` file can contain **two testcases**. Therefore:

~~~text
2 XML report files ≠ 2 test methods
~~~

In the demo, Surefire generates two XML reports totaling **three methods**; Failsafe also generates two XML reports totaling **three methods**. Sum `tests` across suites rather than counting files as test counts.

## 8. Java 17 + JUnit 5 practice project

We will build a single-module project needing no DB server. Integration tests still exercise **collaboration across multiple components and a real filesystem** inside a JUnit-managed temporary directory.

### 8.1. Directory tree

~~~text
failsafe-reports-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── demo/
    │           ├── PriceCalculator.java
    │           ├── ReceiptIds.java
    │           ├── ReceiptRepository.java
    │           └── CheckoutService.java
    └── test/
        └── java/
            └── demo/
                ├── PriceCalculatorTest.java
                ├── ReceiptIdsTest.java
                ├── ReceiptFlowIT.java
                └── ReceiptGateIT.java
~~~

Two `*Test` classes are unit tests; two `*IT` classes are integration tests per default naming conventions. Both groups can reside in `src/test/java` and are compiled during `test-compile`; **the difference is which plugin selects and runs them in which phase**, without requiring a separate `src/integration-test/java` source directory.

### 8.2. Complete POM

Create `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>failsafe-reports-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <demo.failIT>false</demo.failIT>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.4</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <demo.failIT>${demo.failIT}</demo.failIT>
                    </systemPropertyVariables>
                </configuration>
                <executions>
                    <execution>
                        <id>run-integration-tests</id>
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
~~~

**Why does the POM use this configuration?**

- `maven.compiler.release=17` requests Java 17-compatible bytecode.
- `junit-jupiter` brings JUnit Jupiter API/engine into test scope.
- Surefire 3.5.4 handles `*Test` test classes in the `test` phase.
- Failsafe 3.5.4 has two goals `integration-test` and `verify`; they bind to their respective default phases via `<execution>`.
- `failIfNoTests=true` **catches missing-test errors** instead of silently reporting pass when a plugin finds zero tests.
- `demo.failIT=false` is a demo-project toggle, not a built-in Failsafe parameter.
- `systemPropertyVariables` passes that property into the **IT-executing JVM**, where `Boolean.getBoolean("demo.failIT")` reads it.
- Compiler/JAR Plugin versions are pinned so the demo relies less on Maven defaults.
- No conditions depend on the clock, network, or real database; tests reproduce on any machine with JDK 17, compatible Maven, and permission to fetch dependencies.

**Note on goal names:** write `<goal>integration-test</goal>` and `<goal>verify</goal>` inside the Failsafe execution; run `mvn clean verify` so both goals run in the right phases. Merely declaring the plugin without binding goals to the lifecycle does not guarantee ITs will run.

### 8.3. Main class: calculating order total

Create `src/main/java/demo/PriceCalculator.java`:

~~~java
package demo;

public final class PriceCalculator {
    private PriceCalculator() {
    }

    public static int total(int quantity, int unitPrice) {
        if (quantity < 0 || unitPrice < 0) {
            throw new IllegalArgumentException(
                    "Quantity and unit price must be non-negative");
        }
        return Math.multiplyExact(quantity, unitPrice);
    }
}
~~~

This pure function is easy to test standalone: for `quantity=3` and `unitPrice=14`, the result is `42`. Negative values are rejected; integer overflow is handled via `Math.multiplyExact`.

### 8.4. Main class: validating receipt IDs

Create `src/main/java/demo/ReceiptIds.java`:

~~~java
package demo;

public final class ReceiptIds {
    private ReceiptIds() {
    }

    public static String requireValid(String receiptId) {
        if (receiptId == null
                || !receiptId.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid receipt ID");
        }
        return receiptId;
    }
}
~~~

The simple rule accepts only Latin letters, digits, underscores, and hyphens; it blocks `../` to avoid traversal when used as a filename. This is ID validation **for the demo**, not a replacement for the full threat model of an application accepting user paths.

### 8.5. Main class: repository reading/writing real files

Create `src/main/java/demo/ReceiptRepository.java`:

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

public final class ReceiptRepository {
    private final Path directory;

    public ReceiptRepository(Path directory) {
        this.directory = Objects.requireNonNull(directory);
    }

    public Path save(String receiptId, int amount) throws IOException {
        String id = ReceiptIds.requireValid(receiptId);
        Files.createDirectories(directory);
        Path receiptFile = directory.resolve(id + ".txt");
        Files.writeString(
                receiptFile,
                Integer.toString(amount),
                StandardCharsets.UTF_8);
        return receiptFile;
    }

    public int load(String receiptId) throws IOException {
        String id = ReceiptIds.requireValid(receiptId);
        Path receiptFile = directory.resolve(id + ".txt");
        return Integer.parseInt(
                Files.readString(
                        receiptFile, StandardCharsets.UTF_8).trim());
    }
}
~~~

The class uses the Java 17 standard library and performs real file I/O. ITs will use `@TempDir` to isolate files across test cases, avoiding writing into production folders or fixed paths.

### 8.6. Main class: checkout combining pricing and storing receipts

Create `src/main/java/demo/CheckoutService.java`:

~~~java
package demo;

import java.io.IOException;
import java.util.Objects;

public final class CheckoutService {
    private final ReceiptRepository repository;

    public CheckoutService(ReceiptRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public int checkout(
            String receiptId, int quantity, int unitPrice)
            throws IOException {
        int amount = PriceCalculator.total(quantity, unitPrice);
        repository.save(receiptId, amount);
        return amount;
    }
}
~~~

The integration test verifies the chain **CheckoutService → PriceCalculator → ReceiptRepository → filesystem**, differing from unit-testing a single calculation function.

## 9. Unit tests: `*Test.java` run by Surefire

### 9.1. `PriceCalculatorTest.java` — two methods

Create `src/test/java/demo/PriceCalculatorTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {
    @Test
    void calculatesTotal() {
        assertEquals(42, PriceCalculator.total(3, 14));
    }

    @Test
    void rejectsNegativeQuantity() {
        assertThrows(
                IllegalArgumentException.class,
                () -> PriceCalculator.total(-1, 14));
    }
}
~~~

### 9.2. `ReceiptIdsTest.java` — one method

Create `src/test/java/demo/ReceiptIdsTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class ReceiptIdsTest {
    @Test
    void rejectsPathTraversal() {
        assertThrows(
                IllegalArgumentException.class,
                () -> ReceiptIds.requireValid("../unsafe"));
    }
}
~~~

**Unit test totals:** `PriceCalculatorTest` has two methods, `ReceiptIdsTest` has one → **3 test methods**, with no filesystem/network dependencies. Per Surefire default includes, these two `*Test` classes belong to the unit test set.

Run:

~~~bash
mvn clean test
~~~

On success, you should expect to find:

~~~text
target/surefire-reports/TEST-demo.PriceCalculatorTest.xml
target/surefire-reports/TEST-demo.ReceiptIdsTest.xml
~~~

Because `clean test` stops at the `test` phase, the Failsafe goal in `integration-test` **has not run yet**. After a clean build, the absence of `target/failsafe-reports` is **normal** for this command.

## 10. Integration tests: `*IT.java` run by Failsafe

### 10.1. `ReceiptFlowIT.java` — two methods

Create `src/test/java/demo/ReceiptFlowIT.java`:

~~~java
package demo;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ReceiptFlowIT {
    @TempDir
    Path tempDirectory;

    @Test
    void checkoutCreatesReadableReceipt() throws IOException {
        ReceiptRepository repository =
                new ReceiptRepository(tempDirectory);
        CheckoutService service = new CheckoutService(repository);

        int amount = service.checkout("order-1", 3, 14);

        assertEquals(42, amount);
        assertEquals(42, repository.load("order-1"));
        assertTrue(Files.exists(tempDirectory.resolve("order-1.txt")));
    }

    @Test
    void invalidReceiptIdIsRejected() {
        ReceiptRepository repository =
                new ReceiptRepository(tempDirectory);
        CheckoutService service = new CheckoutService(repository);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout("../unsafe", 1, 7));
        assertFalse(Files.exists(tempDirectory.resolve("unsafe.txt")));
    }
}
~~~

This is a small-scale integration test: it coordinates application classes and a **real filesystem**; `@TempDir` keeps test data isolated. Neither Docker nor an HTTP server is required simply to understand reports. In real systems, ITs may exercise REST APIs, databases, message queues, or an application process.

### 10.2. `ReceiptGateIT.java` — one method with a failure toggle

Create `src/test/java/demo/ReceiptGateIT.java`:

~~~java
package demo;

import java.io.IOException;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class ReceiptGateIT {
    @TempDir
    Path tempDirectory;

    @Test
    void gateRejectsRequestedFailure() throws IOException {
        ReceiptRepository repository =
                new ReceiptRepository(tempDirectory);
        CheckoutService service = new CheckoutService(repository);

        assertEquals(12, service.checkout("gate", 2, 6));
        assertEquals(12, repository.load("gate"));

        assertFalse(
                Boolean.getBoolean("demo.failIT"),
                "Deliberate IT failure requested");
    }
}
~~~

When Maven property `demo.failIT=false` (POM default), the test PASSES. When running Maven with `-Ddemo.failIT=true`, the property is passed by Failsafe into the test JVM via `systemPropertyVariables`, so the final assertion **intentionally fails**. Unit tests **do not read this switch**, so they still PASS. The lesson uses the switch to illustrate failure reporting without embedding "force test failure via property" behavior in production systems.

### 10.3. Why are ITs absent from Surefire reports?

With default naming conventions:

~~~text
PriceCalculatorTest.java -> Surefire
ReceiptIdsTest.java      -> Surefire
ReceiptFlowIT.java       -> Failsafe
ReceiptGateIT.java       -> Failsafe
~~~

These are **Java classes living together in `src/test/java`**, compiled by Maven `test-compile`, yet the plugins select different classes by pattern.

If a project customizes `<includes>`/`<excludes>`, or uses a name like `MyIntegrationTest.java` without configuring Failsafe accordingly, that can change. **Do not treat the `IT` suffix as a JUnit "required annotation"**; it is simply a naming convention Failsafe can use to discover classes.

## 11. Practice A — run only unit tests

In the project root, verify your environment:

~~~bash
mvn --version
java -version
~~~

Then:

~~~bash
mvn clean test
~~~

With the POM and code above, expected results:

- Surefire finds `PriceCalculatorTest` and `ReceiptIdsTest`.
- Total **3 unit test methods PASS**, `0 failures, 0 errors, 0 skipped`.
- Maven finishes with `BUILD SUCCESS` if there are no environment issues.
- `target/surefire-reports` contains two XML reports and two text files.
- `target/failsafe-reports` **was not generated by the `clean test` run**, because Failsafe IT/verify goals have not reached their phases.

Example console summary:

~~~text
[INFO] Running demo.PriceCalculatorTest
[INFO] Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
[INFO] Running demo.ReceiptIdsTest
[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
[INFO] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
[INFO] BUILD SUCCESS
~~~

This is an **illustrative log**; plugins may print additional goal headers, timings, test class order, and environment info. `Tests run: 3` is the demo's unit test total, not unit + IT.

### Reading per-class reports

Open:

~~~text
target/surefire-reports/demo.PriceCalculatorTest.txt
target/surefire-reports/demo.ReceiptIdsTest.txt
~~~

If each file shows `Failures=0, Errors=0`, you know **those two unit test classes reported PASS**. However, if another file in the same directory has an error, the module as a whole has not passed.

## 12. Practice B — run full unit tests and integration tests

Run:

~~~bash
mvn clean verify
~~~

Expected:

- Surefire in `test`: **3 unit methods PASS**.
- Failsafe in `integration-test`: **3 integration methods PASS**.
- Failsafe `verify` confirms the report summary is valid with zero failures/errors.
- Maven finishes with `BUILD SUCCESS`.

Condensed report tree:

~~~text
target/
├── surefire-reports/
│   ├── TEST-demo.PriceCalculatorTest.xml       # 2 tests
│   ├── TEST-demo.ReceiptIdsTest.xml             # 1 test
│   ├── demo.PriceCalculatorTest.txt
│   └── demo.ReceiptIdsTest.txt
└── failsafe-reports/
    ├── TEST-demo.ReceiptFlowIT.xml              # 2 tests
    ├── TEST-demo.ReceiptGateIT.xml              # 1 test
    ├── demo.ReceiptFlowIT.txt
    ├── demo.ReceiptGateIT.txt
    └── failsafe-summary.xml
~~~

Comparison table:

| Source | Classes | Tests | Failures | Errors | Skipped | PASS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Surefire | 2 | 3 | 0 | 0 | 0 | 3 |
| Failsafe | 2 | 3 | 0 | 0 | 0 | 3 |
| Demo combined total | 4 | 6 | 0 | 0 | 0 | 6 |

**Do not use a "combined total" row as a substitute for per-group reporting in CI.** A project with unit=PASS yet IT=FAIL must show clearly which group failed; adding them into one grand total hides the failure boundary.

### Inspecting `failsafe-summary.xml`

After a successful `mvn clean verify`, inside the summary file you will see values equivalent in meaning to:

~~~text
completed = 3
failures  = 0
errors    = 0
skipped   = 0
~~~

These numbers are **expectations for the demo with three IT methods**, not a claim that every implementation prints those exact plain-text lines. The real report is XML; attributes, `flakes`, and other fields may be present depending on version.

Read this alongside `TEST-demo.ReceiptFlowIT.xml` and `TEST-demo.ReceiptGateIT.xml`. The summary is Failsafe's aggregate input; test XMLs tell you **what** ran and, on failure, **why**.

## 13. Practice C — intentionally failing an integration test

Perform a clean run with the toggle:

~~~bash
mvn -Ddemo.failIT=true clean verify
~~~

With the demo POM:

- Surefire still runs **3 unit methods PASS**.
- `ReceiptFlowIT` still has **2 methods PASS**.
- `ReceiptGateIT` has **1 assertion failure** because `Boolean.getBoolean("demo.failIT")` is true.
- Failsafe writes reports in `integration-test`.
- When the lifecycle reaches `verify`, Failsafe evaluates the summary and Maven reports **BUILD FAILURE** (non-zero exit status).

This is an **intentional failure**, not a Java bug or misconfiguration in the demo.

Report table after this run:

| Source | Tests | Failures | Errors | Skipped | Assessment |
| --- | ---: | ---: | ---: | ---: | --- |
| Surefire | 3 | 0 | 0 | 0 | Unit PASS |
| Failsafe | 3 | 1 | 0 | 0 | IT FAIL |
| Final Maven outcome | — | — | — | — | Build FAIL at `failsafe:verify` |

### Which files contain the error?

Relevant files:

~~~text
target/failsafe-reports/demo.ReceiptGateIT.txt
target/failsafe-reports/TEST-demo.ReceiptGateIT.xml
target/failsafe-reports/failsafe-summary.xml
~~~

Inside `ReceiptGateIT`'s XML file, find testcase `gateRejectsRequestedFailure` and the `<failure>` element. The reporter normally records the message:

~~~text
Deliberate IT failure requested
~~~

At the same time, `ReceiptFlowIT`'s XML has `failures=0`, and unit reports still PASS.

**Diagnostic clue:** the failure is not inside `target/surefire-reports`. If you look only at unit reports, you will miss the cause of the build failure. Record the status of both report types.

### Why didn't `failsafe:integration-test` stop immediately?

Failsafe does not immediately fail the build when an IT assertion fails, so cleanup in `post-integration-test` can run. Only the `failsafe:verify` goal reads the summary and decides failure. The demo project starts no server requiring cleanup, yet the lifecycle boundary illustrates the principle.

**Do not overgeneralize this to "every runtime error in integration-test lets the build continue".** If a plugin fails to load, the JVM crashes, the POM has errors, or another build error occurs, the lifecycle can halt early. Failsafe defers **test failure results per its mechanism**, rather than promising every error is swallowed until `verify`.

### Returning to the PASS state

Run:

~~~bash
mvn clean verify
~~~

Because the POM defaults `demo.failIT=false`, the intentional error disappears. Inspect the fresh reports; **do not include reports from the prior failing run in totals** after a clean build.

## 14. Visualizing testcase-level reports across two runs

For the demo's three IT methods:

| Testcase | Default | With `-Ddemo.failIT=true` |
| --- | --- | --- |
| `ReceiptFlowIT.checkoutCreatesReadableReceipt` | PASS | PASS |
| `ReceiptFlowIT.invalidReceiptIdIsRejected` | PASS | PASS |
| `ReceiptGateIT.gateRejectsRequestedFailure` | PASS | FAIL (assertion) |

When comparing XMLs, verify at least:

1. `classname` and `name` of the testcase, not just counts.
2. `<failure>`, `<error>`, or `<skipped>` elements.
3. Whether the test class resides in Surefire or Failsafe reports.
4. Timestamp/build run to avoid stale XMLs.
5. Whether Maven executed `failsafe:verify`.

`time` values vary on every build; PID, test ordering, JVM startup, and I/O speed are non-deterministic. Never write an assertion like "suite time must equal 0.025" just because an example XML showed a specific time value.

## 15. How to inspect reports on Linux, macOS, and Windows

You do not need special software to view XML/text files. From the project root:

**Linux/macOS (Bash):**

~~~bash
find target/surefire-reports -type f -name 'TEST-*.xml' -print
find target/failsafe-reports -type f -name 'TEST-*.xml' -print
cat target/failsafe-reports/failsafe-summary.xml
~~~

These `find` commands work only after the directories have been created. If the directory is missing after `mvn clean test`, that is normal because ITs have not run.

**Windows PowerShell:**

~~~powershell
Get-ChildItem "target\surefire-reports" -Filter "TEST-*.xml"
Get-ChildItem "target\failsafe-reports" -Filter "TEST-*.xml"
Get-Content "target\failsafe-reports\failsafe-summary.xml"
~~~

PowerShell throws an error if a path does not exist; verify `mvn clean verify` succeeded or an IT failure generated reports.

**Quick check of a text report:**

~~~bash
cat target/failsafe-reports/demo.ReceiptGateIT.txt
~~~

or:

~~~powershell
Get-Content "target\failsafe-reports\demo.ReceiptGateIT.txt"
~~~

### Do not rely solely on `grep` to aggregate counts from XML

An XML report can wrap across lines, include namespaces, or vary in formatting; simple text regexes easily miss entries. For CI metrics, use a proper XML parser or CI's built-in test-report feature rather than parsing XML as line-by-line logs.

## 16. Python 3 script example to compare XML reports

Because the task is **reading and comparing**, a small utility using the Python 3 standard library can verify `tests/failures/errors/skipped` totals per group after a build. Without Python installed, you can still inspect `*.txt` and XML files manually in an IDE; the Java 17 project above **does not depend on this script** to run.

Create `compare_reports.py` in the project root:

~~~python
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


def suite_counts(directory: Path):
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    reports = sorted(directory.glob("TEST-*.xml"))

    if not reports:
        raise RuntimeError(f"No TEST-*.xml files in {directory}")

    for report in reports:
        root = ET.parse(report).getroot()
        root_name = root.tag.rsplit("}", 1)[-1]

        if root_name != "testsuite":
            raise RuntimeError(
                f"Unexpected XML root in {report}: {root_name}")

        for key in totals:
            totals[key] += int(root.attrib.get(key, "0"))

    totals["passed"] = (
        totals["tests"] - totals["failures"]
        - totals["errors"] - totals["skipped"]
    )
    return len(reports), totals


def main():
    for label, directory in (
        ("Unit", Path("target/surefire-reports")),
        ("Integration", Path("target/failsafe-reports")),
    ):
        count, summary = suite_counts(directory)
        print(
            f"{label}: report_files={count}, "
            f"tests={summary['tests']}, "
            f"passed={summary['passed']}, "
            f"failures={summary['failures']}, "
            f"errors={summary['errors']}, "
            f"skipped={summary['skipped']}"
        )


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ET.ParseError, RuntimeError) as error:
        print(f"Report analysis failed: {error}", file=sys.stderr)
        sys.exit(2)
~~~

After running:

~~~bash
mvn clean verify
python3 compare_reports.py
~~~

**Exact stdout of the script for the sample project when PASS** (assuming one `TEST-*.xml` file per class per default configuration):

~~~text
Unit: report_files=2, tests=3, passed=3, failures=0, errors=0, skipped=0
Integration: report_files=2, tests=3, passed=3, failures=0, errors=0, skipped=0
~~~

On Windows if Python is installed under the launcher:

~~~powershell
py -3 compare_reports.py
~~~

Note that this script is a **learning tool for standard XML reports with a `testsuite` root**. It **intentionally fails** if reports are missing or the XML root is unexpected; never treat an empty directory as PASS. In general CI environments, you may encounter XML namespaces, nested suites, flaky reruns, test-report extensions, or aggregate reports; extend the parser and counting policy per your actual schema/plugin version.

### The script does not replace `failsafe:verify`

Even when the script prints `failures=0, errors=0`, it does not prove Failsafe's `verify` goal ran, does not prove the integration environment was cleaned up, and does not handle every internal state of `failsafe-summary.xml`. CI should rely on **Maven's exit status plus original reports**; the script is only an analysis aid.

### When the integration test is intentionally failed

After:

~~~bash
mvn -Ddemo.failIT=true clean verify
python3 compare_reports.py
~~~

Maven fails at `verify`, yet reports are still generated. The script can print:

~~~text
Unit: report_files=2, tests=3, passed=3, failures=0, errors=0, skipped=0
Integration: report_files=2, tests=3, passed=2, failures=1, errors=0, skipped=0
~~~

This is an illustrative report-count expectation for the sample project, not a claim about unexecuted files across arbitrary environments. Distinguish **the report-reading script** from **the preceding Maven command that failed as designed**.

## 17. When can reports be misread?

### 17.1. Old reports remain in `target`

If running `mvn verify` without `clean` multiple times, report files from renamed/deleted test classes or a previous run may remain, depending on plugin/report cleanup behavior. When accurately comparing test counts after changing naming/configuration, run:

~~~bash
mvn clean verify
~~~

In CI, archive report artifacts for the **exact build ID/commit/module**, never mixing reports from different runs.

### 17.2. Unit test fails before Failsafe runs

If Surefire detects a failure in the `test` phase, Maven usually stops the build early. You may see only `surefire-reports` and **no `failsafe-reports`** in a fresh build. This means "IT NOT RUN", **not "IT PASS"**.

### 17.3. XML report missing even though console has logs

Possible causes: XML reporting was disabled/customized, the report path changed, the plugin crashed before writing, or the project uses another report extension. Check:

- Effective POM and plugin versions.
- `reportsDirectory`/reporter configuration.
- Logs of phases and goals that actually ran.
- Presence of `failsafe-summary.xml`.
- Forked VM or test provider errors.

Do not create a fake XML file just so CI sees "a report exists".

### 17.4. Test classes do not match naming conventions

For instance, `CheckoutIntegrationTest.java` is not treated as `*IT.java` by Failsafe by default unless the POM adds matching `includes`. If Surefire still picks it up due to `*Test.java`, the test can run in a different phase than intended.

You can declare explicit `includes`/`excludes` in plugin configuration, such as:

~~~xml
<configuration>
    <includes>
        <include>**/*IT.java</include>
    </includes>
</configuration>
~~~

This is a **Failsafe configuration snippet**, not a complete POM to paste into the demo. If you have differently named test classes, adjust patterns accordingly; do not copy defaults mechanically.

### 17.5. Tests skipped or zero tests found

- Test frameworks can use `@Disabled` to skip a method.
- Surefire/Failsafe have dedicated skip parameters, such as `skipITs` for integration tests.
- `-Dmaven.test.skip=true` also affects test source compilation per Maven/plugin rules.
- Default `failIfNoTests` may not fail the build when zero tests are discovered; the demo sets `true` on both plugins to catch zero-test runs.

A build printing `BUILD SUCCESS` after **all ITs were skipped** is not evidence that integration behavior was verified. CI must check executed test counts and the project's test policy.

### 17.6. Flaky reruns

Surefire/Failsafe can be configured to rerun failing tests. When an attempt fails yet a later attempt PASSES, the report can contain `flakyFailure`/`flakyError` elements and different statistics. A suite that passes overall yet has flakes still requires investigation.

**Do not count raw `<failure>` or `<testcase>` tags without knowing the schema and retry policy.** Many CI systems show the final pass while preserving failed attempt history.

### 17.7. Failsafe summary is not the sum of unit + IT

`failsafe-summary.xml` describes the **Failsafe integration-test execution result**, not the total of all tests run in the Maven build. Do not use Failsafe's `completed` count as "total unit + integration tests".

## 18. Multi-module Maven: each module has its own reports

A Maven reactor may look like:

~~~text
parent/
├── pom.xml
├── common/
│   ├── pom.xml
│   └── target/surefire-reports/
└── service/
    ├── pom.xml
    └── target/
        ├── surefire-reports/
        └── failsafe-reports/
~~~

`common` may have only unit tests, while `service` has both unit tests and ITs. When running `mvn clean verify` from the parent, reports live inside each module's `project.build.directory`.

### Proper aggregation rules

1. Record the **module artifactId/path** for each report.
2. Take results only from the current build/commit.
3. Separate Surefire/Failsafe **plugin types**.
4. Avoid summing an aggregate report together with raw module reports.
5. Read failure messages and testcase identities per module.
6. If one module fails, the Maven reactor may skip dependent or unexecuted modules; "no report" for such a module must be recorded as **NOT RUN/UNKNOWN**, never PASS.

A useful CI table:

| Module | Unit tests | Unit result | IT tests | IT result | Notes |
| --- | ---: | --- | ---: | --- | --- |
| `common` | 12 | PASS | 0 | NOT CONFIGURED | Library module without ITs. |
| `service` | 8 | PASS | 4 | FAIL | `ReceiptGateIT` failed. |
| `web` | — | NOT RUN | — | NOT RUN | Skipped due to earlier reactor stop. |

Numbers in the table above are **an illustrative scenario**, not from the practice project. Do not infer "0 tests" means success unless that module is designed without that test suite.

### Using `-pl` and `-am` intentionally

You can run selected modules:

~~~bash
mvn -pl service -am verify
~~~

This illustrative command tells the reactor to build `service` and its required upstream modules (if present in the project). In that case, reports of modules built in this run can differ from a full-reactor run. State the scope clearly when comparing test counts between two CI jobs.

## 19. CI: combining exit status and JUnit XML reports

A reliable CI workflow should record:

- **Exit status** of `mvn clean verify`: determines the final build gate.
- **Surefire reports**: executed unit tests, pass/fail/error/skip.
- **Failsafe reports**: executed ITs, pass/fail/error/skip.
- **Failsafe summary**: proof Failsafe recorded a summary for `verify`.
- **Build ID, commit SHA, module, plugin versions, JDK version**: context for reproducibility.
- **Artifact logs** when a forked JVM crashes or infrastructure fails.
- **Missing reports**: a distinct status needing analysis, never defaulted to 0 failures.

### Uploading reports even when Maven fails

In a CI system, test reports should be **archived as artifacts even when the job fails**, provided no sensitive data leaks. For example, a GitHub Actions workflow can use `if: always()` on the upload-artifact step:

~~~yaml
- name: Build and verify
  run: mvn --batch-mode clean verify

- name: Upload test reports
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: maven-test-reports
    path: |
      **/target/surefire-reports/
      **/target/failsafe-reports/
    if-no-files-found: warn
~~~

This is an **illustrative YAML workflow snippet**; it must sit inside a properly structured job (checkout, JDK/Maven setup, permissions). `if-no-files-found: warn` helps surface missing reports, though if a project mandates ITs, CI should have an explicit gate confirming the IT suite actually executed.

### Security when archiving reports

JUnit XMLs can contain:

- JVM system properties and environment-related fields.
- `system-out`, `system-err` with request/response bodies.
- Stack traces containing internal hostnames/URLs or personal paths.
- Test data and mock account details that may still be sensitive.

Do not print passwords, tokens, or real user data to test stdout. Control access to CI artifacts and set report retention limits.

## 20. When an IT fails, in what order should you investigate?

A systematic workflow:

1. **Confirm which Maven goal ran.** If it stopped in Surefire's `test` phase, do not look for the failure in Failsafe.
2. **Open the exact module and `target/failsafe-reports` directory.**
3. **Read `failsafe-summary.xml`** to see how Failsafe aggregated the error.
4. **List `TEST-*.xml`** and find suites with `failures > 0` or `errors > 0`.
5. **Identify the testcase** via `classname`/`name` and open the matching `*.txt`.
6. **Read the stack trace**: assertion mismatch, `IOException`, connection refused, timeout, DB constraint, server error, or JVM crash?
7. **Inspect setup/cleanup logs**, especially `pre-integration-test` and `post-integration-test`.
8. **Check environment dependencies**: is the DB/container/service up, are ports colliding, was test data reset, do timezone/locale/JDK differ from CI?
9. **Re-run targetedly**: one IT class with matching configuration, then the full `mvn clean verify` to rule out ordering dependencies.
10. **Report conclusions in two groups**: Unit PASS/FAIL and IT PASS/FAIL/NOT RUN, along with build status.

### Running a single integration test intentionally

With Failsafe 3.5.4, you can select a single IT via:

~~~bash
mvn -Dit.test=ReceiptFlowIT verify
~~~

This command is a **selective practice exercise**, suitable after building or having the test class and plugin configuration; Maven still executes other lifecycle phases up to `verify` per the POM. User property `it.test` is used to select Failsafe tests, distinct from Surefire's `-Dtest`. When needing to avoid mistakes or across multiple modules, check version/plugin docs and inspect freshly generated reports.

To run a single unit test:

~~~bash
mvn -Dtest=PriceCalculatorTest test
~~~

This command runs the `test` phase with Surefire and does not verify ITs. **Never treat a single test's result as a substitute for full suites.**

## 21. Common pitfalls when reading and comparing reports

| Symptom | Possible explanation | Resolution |
| --- | --- | --- |
| `mvn test` succeeds, no `failsafe-reports`. | Did not reach `integration-test` phase. | Run `mvn clean verify` to check ITs. |
| `BUILD FAILURE` yet all Surefire reports PASS. | IT failed in Failsafe, or another plugin/packaging/phase failed. | Inspect Failsafe reports, summary, and last Maven goal. |
| `failsafe-summary.xml` has a failure yet the XML report being viewed PASSES. | The failure is in a different IT class. | List **all** `TEST-*.xml` files in that module. |
| No Failsafe report after `verify`. | Failsafe unbound, IT not discovered, skipped, build stopped early, or path changed. | Inspect effective POM, `failIfNoTests`, phase logs. |
| Unit test failure causes missing IT report. | Maven stopped at Surefire before ITs. | Fix unit failure, re-run full lifecycle. |
| Fewer report files than test methods. | Each report file normally represents one test class/suite. | Sum `tests` in XML, do not count files as methods. |
| A test appears in both groups. | Overlapping `includes`/`excludes` configuration. | Check naming and patterns of both plugins. |
| XML counts differ from text counts. | Retry/flaky policy, plugin provider, stale report files, or XML transforms. | Check schema, version, run ID, and rerun config. |
| IT failed yet CI job marks PASS. | Ran only `integration-test`, skipped `verify`, or ignored failures. | Use `mvn verify`, check exit code and policy. |
| CI reports 0 ITs yet succeeds. | No tests or skipped, `failIfNoTests` not enabled. | Guard expected IT suites, verify report counts. |
| Test error due to `ConnectException`. | Service/container not ready or wrong port. | Investigate setup, readiness, and cleanup; do not hastily edit assertions. |
| Test flaky only when running in parallel. | Shared files/ports/DB or state across forks/threads. | Isolate resources, configure fork/parallelism properly. |
| Uploaded report contains secrets. | Test logs/properties printed sensitive data. | Mask data, reduce logs, restrict artifact access. |
| `mvn integration-test` ran yet server remains up. | `post-integration-test`/`verify` did not run. | Use `mvn verify` and check cleanup goal. |
| Tests skipped yet dashboard stays green. | Build success does not automatically mean sufficient coverage. | Check `tests`/`skipped` and mandatory policies. |

## 22. Checklist before reporting test results

- [ ] Inspecting the exact **module/POM**, build ID/commit, and current run.
- [ ] Aware whether the final command was `mvn test`, `mvn integration-test`, or `mvn verify`.
- [ ] Surefire and Failsafe have consistent configured/pinned versions when both run.
- [ ] Unit tests are discovered per naming conventions or `includes`.
- [ ] IT classes are discovered per naming conventions or `includes`.
- [ ] Expected executed test counts exist, not just checking `0 failures`.
- [ ] Read all XML reports of each group, not just a single passing file.
- [ ] `failures` and `errors` are distinguished; skipped tests are not reported as passed.
- [ ] Reruns/flaky behavior considered if enabled on the plugin/provider.
- [ ] Failsafe `verify` actually executed when an integration-test gate is required.
- [ ] `failsafe-summary.xml` exists and matches IT status for the plugin version used.
- [ ] If reports are missing, record `NOT RUN/UNKNOWN` or the verified cause—never assume PASS.
- [ ] In multi-module builds, do not double-count aggregate reports and module reports.
- [ ] Console logs and report artifacts scrubbed of sensitive information.
- [ ] CI preserves reports even on build FAIL for diagnostic evidence.

**Short, context-complete summary template:**

~~~text
Module: failsafe-reports-demo
Command: mvn clean verify
Unit/Surefire: 3 tests, 0 failures, 0 errors, 0 skipped -> PASS
Integration/Failsafe: 3 tests, 0 failures, 0 errors, 0 skipped -> PASS
Failsafe verify: executed -> PASS
Maven build: BUILD SUCCESS
~~~

This is the **expected summary for the demo**, not a report read from an unexecuted environment.

## 23. Hands-on exercises

### Exercise A — Reading and classifying

Given two directories:

~~~text
surefire-reports/
  TEST-demo.PriceCalculatorTest.xml  (tests=2, failures=0, errors=0, skipped=0)
  TEST-demo.ReceiptIdsTest.xml        (tests=1, failures=0, errors=0, skipped=0)

failsafe-reports/
  TEST-demo.ReceiptFlowIT.xml        (tests=2, failures=0, errors=0, skipped=0)
  TEST-demo.ReceiptGateIT.xml        (tests=1, failures=1, errors=0, skipped=0)
  failsafe-summary.xml
~~~

Questions:

1. How many unit test methods are there? How many IT methods?
2. Which group PASSED, and which group FAILED?
3. Can you conclude the final Maven build PASSED if `failsafe:verify` has not run?
4. Which files should you open to see the failing IT testcase and stack trace?
5. If IT XML report files are deleted while keeping the summary, is enough diagnostic detail left?
6. If a suite has `skipped=2`, why should both not be reported as passed?

**Answer:** Unit has 3 methods PASS; IT has 3 methods with one assertion failure. You cannot declare the integration-test gate complete without confirming `failsafe:verify`; open `TEST-demo.ReceiptGateIT.xml` and `demo.ReceiptGateIT.txt`. The summary serves `verify`, yet cannot replace testcase-level stack traces.

### Exercise B — Running Java 17 yourself

1. Create the full POM and eight Java files from sections 8–10.
2. Run `mvn clean test`. Note why no Failsafe reports exist yet after the clean build.
3. Run `mvn clean verify`. Inspect both report directories and sum unit=3 and IT=3 separately.
4. Open `TEST-demo.ReceiptFlowIT.xml` and point out the two `testcase` elements.
5. Open `failsafe-summary.xml` and reconcile the IT count against the test XMLs.
6. Run `compare_reports.py` if Python 3 is installed; compare script output with manual counts.
7. Run `mvn -Ddemo.failIT=true clean verify`; verify unit reports still PASS while IT has a failure.
8. Identify which Maven goal failed and explain why Failsafe did not stop immediately in `integration-test`.
9. Re-run `mvn clean verify` to bring reports back to PASS.
10. Build a short CI table with Unit/IT/Build status without mixing data from the three runs.

### Exercise C — Explaining a production scenario

CI ran `mvn integration-test`; a web service started in `pre-integration-test` and shuts down in `post-integration-test`. An IT failed, yet the pipeline recorded an unexpected exit status and the service process remained running.

Answer:

1. Why is stopping at the `integration-test` phase insufficient?
2. Which file does Failsafe `verify` use to evaluate results?
3. What should the CI command be changed to?
4. Which reports should be archived when the build fails?
5. If an IT suite was not discovered after renaming `CheckoutIT` to `CheckoutIntegrationTest`, what must you check?
6. Why is "0 failures" insufficient if "0 tests"?

### Self-assessment questions

- Which test groups do `surefire-reports` and `failsafe-reports` serve by default?
- Why does Failsafe have two goals, `integration-test` and `verify`?
- Can `failsafe-summary.xml` replace individual `TEST-*.xml` files?
- Does one `TEST-*.xml` file equal one test method?
- How do assertion failures and unexpected errors differ in reports?
- Can `skipped=1` be added into passed?
- When a unit test fails before the IT phase, what does the absence of Failsafe reports mean?
- In a multi-module project, why should you not check only `parent/target`?
- Under what policy should XML containing `<flakyFailure>` be read?
- Why are clean builds and build IDs important when comparing reports?
- Should a CI job keep test reports when Maven exits non-zero?
- Which command should you use to guarantee both cleanup and Failsafe `verify` run?

## 24. Wrap-up

**Reading Maven reports accurately must answer three questions at once: which group ran, which testcases passed/failed, and whether goals/lifecycle finished validly.**

- Surefire normally runs **unit tests** in `test` and writes `target/surefire-reports`.
- Failsafe runs **integration tests** in `integration-test`, writing `target/failsafe-reports` and `failsafe-summary.xml`.
- The `failsafe:verify` goal evaluates the IT summary to decide build failure, letting cleanup in `post-integration-test` run before reporting test errors.
- `*.txt` files suit quick reading, `TEST-*.xml` suits testcase-level/CI parsing, and `failsafe-summary.xml` serves Failsafe's summary.
- Total test counts must distinguish `failures`, `errors`, `skipped`, flaky reruns, missing reports, and unexecuted modules.
- A cleanly identified `mvn clean verify` run lets you compare fresh reports accurately; never replace it with `mvn integration-test` when the full lifecycle is needed.
- **Unit PASS does not prove IT PASS**, and **missing IT reports do not mean IT PASS**.

When designing pipelines, archive both Surefire and Failsafe reports, pin plugin versions, verify actual executed test counts, preserve Maven's exit status, and classify root causes per test class and phase. This turns a `BUILD FAILURE` line into structured evidence and clear remediation decisions.

## Official documentation

- Apache Maven — Maven Failsafe Plugin: https://maven.apache.org/surefire/maven-failsafe-plugin/
- Apache Maven — Maven Surefire Plugin: https://maven.apache.org/surefire/maven-surefire-plugin/
- Maven Failsafe Plugin — Usage: https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html
- Maven Failsafe Plugin — `failsafe:integration-test`: https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html
- Maven Failsafe Plugin — `failsafe:verify`: https://maven.apache.org/surefire/maven-failsafe-plugin/verify-mojo.html
- Maven Failsafe Plugin — Inclusions and Exclusions: https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html
- Maven Surefire Plugin — Inclusions and Exclusions: https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html
- Apache Maven — Introduction to the Build Lifecycle: https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html
- JUnit 5 User Guide: https://junit.org/junit5/docs/current/user-guide/
