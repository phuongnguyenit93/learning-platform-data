# Setting Verification Thresholds and Understanding Coverage Percentage Limits in Maven

## 1. A Quality Gate Is a Verification Condition, Not a "Certificate of Correct Code"

In a Maven build, a **quality gate** is a set of conditions a project must satisfy before being accepted into the main branch or released. Examples include clean compilation, zero test failures, required integration tests running in full, no critical security violations, and **code coverage** exceeding an approved threshold.

Code coverage answers **"How much of the code executed during measured runs?"**; it does not directly answer **"How much of the code is correct?"** A test can traverse many lines while asserting nothing. Conversely, a short test at an exact boundary can uncover a bug missed by dozens of happy-path tests.

This lesson focuses on two skills:

1. Configuring **Maven Surefire + JaCoCo Maven Plugin** to measure `LINE` and `BRANCH` coverage and using `jacoco:check` to block `mvn verify` when thresholds are missed.
2. Reading metrics by **denominator, counter, scope, executed suite, and limitations**, never confusing 80% coverage with 80% correctness.

The hands-on example uses **Java 17+, Maven 3.9+, JUnit Jupiter 5.11.4, Surefire 3.5.2, and JaCoCo Maven Plugin 0.8.16**. JaCoCo 0.8.16 is a stable release from October 2026; when consulting online `trunk` documentation, never copy `-SNAPSHOT` versions from doc pages into a release POM.

## 2. Coverage, Test Results, and Test Execution Are Not the Same

| Information | Common Tool | What It Tells You | What It Does Not Tell You |
| --- | --- | --- | --- |
| Test results | Surefire, Failsafe, JUnit XML | Whether assertions passed | Whether untested code is correct |
| Actual tests executed | Test reports | How many tests ran, failed, skipped | Whether tests are high quality |
| LINE coverage | JaCoCo | Lines with executable bytecode executed | Whether line semantics are completely right |
| BRANCH coverage | JaCoCo | Bytecode `if`/`switch` outcomes traversed | Every combination or every path |
| Security quality | Scanners, reviews, security tests | A known class of vulnerabilities/risks checked | Absence of unknown vulnerabilities |
| Mutation score | PIT or similar tools | Whether tests catch a set of code mutations | Whether every real bug is caught |

A pipeline **without tests** can still print `BUILD SUCCESS`. A pipeline **with tests** can still skip JaCoCo. And a glowing JaCoCo report can come from **a test suite with no meaningful assertions**. Therefore verify all three layers: tests ran, tests passed, and the coverage gate actually evaluated.

## 3. How JaCoCo Measures Coverage

JaCoCo instruments and analyzes **Java bytecode**, typically via a Java agent attached to the test JVM. Counters are computed from class files and execution data, not by counting lines of Java text in an editor.

| Counter | JaCoCo Enum | Meaning |
| --- | --- | --- |
| Instructions | `INSTRUCTION` | Bytecode instructions executed / missed |
| Lines | `LINE` | Source lines mapped to bytecode, requiring debug line info |
| Branches | `BRANCH` | `if`/`switch` branches at bytecode level |
| Methods | `METHOD` | Method/constructor with at least one executed instruction |
| Classes | `CLASS` | Class with at least one executed method |
| Complexity | `COMPLEXITY` | Cyclomatic complexity derived from control-flow model |

**Line coverage** requires line-number debug information in class files. If compiled without debug line numbers, JaCoCo can still measure instructions/branches, though line reports and source highlighting are limited.

**Branch coverage** in JaCoCo counts `if` and `switch`; it **does not count `catch` exception handlers as branches** under this counter definition. Achieving 100% branch coverage does not prove every exception path was tested.

### 3.1. Covered Ratio and Counted Values

JaCoCo `check` supports these value types:

- `COVEREDRATIO`: covered ratio, ranging from **0.0 to 1.0**.
- `MISSEDRATIO`: missed ratio.
- `COVEREDCOUNT`: covered item count.
- `MISSEDCOUNT`: missed item count.
- `TOTALCOUNT`: total item count.

For a hypothetical 90 covered lines out of 100 total counted lines: **LINE COVEREDRATIO = 0.90 = 90%**. If 3 of 4 branch outcomes were traversed: **BRANCH COVEREDRATIO = 0.75 = 75%**.

You cannot derive branch coverage from line counts alone. A single Java line can emit multiple instructions and branches. Conversely, a method can be marked covered even if tests skipped some branches.

### 3.2. A Single Line Can Be Highlighted Yellow

A source line containing multiple instructions where only some executed may be rendered as **partially covered** (yellow) by JaCoCo. Under JaCoCo's accounting, a line can count as covered in the line counter once at least one instruction mapped to that line executes, even if remaining branches/instructions on that line did not run.

**100% line coverage does not imply 100% branch coverage.** With short-circuit conditions or `switch`, tests can hit the line without taking every control path.

### 3.3. Compiler and Bytecode Affect Reports Too

Default constructors, bridge methods, synthetic code, Java records, lambdas, and annotation-generated code can cause counters to diverge from naive source reading. Switching JDK/compiler or JaCoCo versions can shift percentages slightly even when business logic is virtually unchanged.

Do not treat a minor percentage change across compilers as proof of a stronger test suite without checking file/class scopes and actual counters.

## 4. "80%" Must Always Specify the Measured Scope

A rule like:

~~~xml
<rule>
    <element>BUNDLE</element>
    <limits>
        <limit>
            <counter>LINE</counter>
            <value>COVEREDRATIO</value>
            <minimum>0.80</minimum>
        </limit>
    </limits>
</rule>
~~~

means: **the bundle's line covered ratio must be at least 80%**.

Rule elements:

- `<element>`: granularity level, such as `BUNDLE`, `PACKAGE`, `CLASS`, `SOURCEFILE`, `METHOD`.
- `<counter>`: metric type, e.g., `LINE`, `BRANCH`, `INSTRUCTION`.
- `<value>`: value representation, e.g., `COVEREDRATIO`, `MISSEDCOUNT`.
- `<minimum>`/`<maximum>`: minimum/maximum acceptable threshold.

JaCoCo accepts ratios like `0.80` or `80%`. This example uses `0.80` so a Maven property can pass a clean decimal value.

| Element | Interpretation | Common Pitfall |
| --- | --- | --- |
| `BUNDLE` | Aggregate bundle of the analyzed project | Does not guarantee every individual class clears the threshold |
| `PACKAGE` | Evaluates each package matched by the rule | Not an average across all packages |
| `CLASS` | Evaluates each class matched by the rule | Can be overly strict for generated or utility classes |
| `SOURCEFILE` | Evaluates each source file | Files with multiple classes require understanding line mapping |
| `METHOD` | Evaluates each method | 100% on every method is rarely a sensible policy |

A bundle with 85% LINE coverage can still hide a security package at **0% coverage**. Pair coverage metrics with risk-based testing and dedicated policies for critical code.

## 5. Maven Lifecycle: JaCoCo Prepares Agent, Surefire Runs Tests, JaCoCo Enforces Thresholds

The command:

~~~bash
mvn -B clean verify
~~~

executes the relevant phases in order:

~~~text
clean
  -> initialize
       jacoco:prepare-agent
       sets Maven property argLine with Java agent option
  -> compile
  -> test-compile
  -> test
       surefire:test in forked JVM
       JUnit 5 tests exercise application code
       JaCoCo writes target/jacoco.exec on JVM exit
  -> package
  -> verify
       jacoco:report -> HTML/XML/CSV
       jacoco:check  -> evaluates coverage rules
~~~

**`prepare-agent` does not run tests.** It creates Java agent options for the test JVM. **`report` does not enforce thresholds**; it turns execution data into reports. **`check` evaluates rules and can make Maven exit nonzero.**

When `report` and `check` bind to `verify`, running only `mvn test` or `mvn package` **never executes the gate**. Run `mvn verify`, typically paired with `clean` in CI to avoid stale data from earlier builds.

## 6. Complete Demo: Maven, Java 17, JUnit 5, and JaCoCo Check

The demo measures a `ShippingPolicy` class with four business branches: negative subtotal, free-shipping threshold, member rate, and free-status formatting. The goal is real assertions backed by a real coverage gate.

### 6.1. Directory Structure

~~~text
coverage-gate-demo/
├── pom.xml
└── src/
    ├── main/java/com/example/quality/
    │   └── ShippingPolicy.java
    └── test/java/com/example/quality/
        └── ShippingPolicyTest.java
~~~

The project uses neither a database nor network; building requires Maven 3.9+, JDK 17+, and a repository providing the declared plugins and dependencies.

### 6.2. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>coverage-gate-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <coverage.line.minimum>0.80</coverage.line.minimum>
        <coverage.branch.minimum>0.75</coverage.branch.minimum>
        <argLine></argLine>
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
                <version>3.5.2</version>
                <configuration>
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>
                    <argLine>@{argLine}</argLine>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>

            <plugin>
                <groupId>org.jacoco</groupId>
                <artifactId>jacoco-maven-plugin</artifactId>
                <version>0.8.16</version>
                <executions>
                    <execution>
                        <id>attach-coverage-agent</id>
                        <goals>
                            <goal>prepare-agent</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>report-and-check</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>report</goal>
                            <goal>check</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <rule>
                                    <element>BUNDLE</element>
                                    <limits>
                                        <limit>
                                            <counter>LINE</counter>
                                            <value>COVEREDRATIO</value>
                                            <minimum>${coverage.line.minimum}</minimum>
                                        </limit>
                                        <limit>
                                            <counter>BRANCH</counter>
                                            <value>COVEREDRATIO</value>
                                            <minimum>${coverage.branch.minimum}</minimum>
                                        </limit>
                                    </limits>
                                </rule>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Reading the POM by role:**

1. `maven.compiler.release=17` sets the Java language/API/bytecode target for the compiler.
2. JUnit Jupiter stays in `test` scope and is excluded from the application runtime JAR.
3. Surefire 3.5.2 runs JUnit 5 tests in `test`.
4. `<forkCount>1</forkCount>` spawns a dedicated test JVM; this is essential for passing the agent via `argLine`.
5. `<argLine>@{argLine}</argLine>` uses Surefire **late property evaluation**. It picks up the Java agent option set by JaCoCo during `initialize`.
6. `<argLine></argLine>` provides an empty fallback if JaCoCo does not set the property.
7. `jacoco:prepare-agent` defaults to `initialize`, so the first execution needs no explicit `<phase>`.
8. `jacoco:report` and `jacoco:check` execute at `verify` in their declared goal order.
9. Rules require bundle-wide `LINE >= 0.80` **and** `BRANCH >= 0.75`. If either limit fails, `check` fails.
10. `coverage.line.minimum`/`coverage.branch.minimum` are user-defined Maven properties allowing CLI overrides via `-D`.
11. JaCoCo `haltOnFailure` defaults to `true`, so the POM does not ignore failures.

**Do not merely declare `<properties><coverage.line.minimum>0.80</...>` assuming Maven enforces it automatically.** You must reference the property inside `<minimum>` of a JaCoCo `check` rule.

### 6.3. `ShippingPolicy.java` — Production Code

Create `src/main/java/com/example/quality/ShippingPolicy.java`:

~~~java
package com.example.quality;

public final class ShippingPolicy {

    private ShippingPolicy() {
        // Utility class should not be instantiated.
    }

    public static int feeCents(int subtotalCents, boolean member) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException(
                    "subtotalCents must be non-negative");
        }

        if (subtotalCents >= 10_000) {
            return 0;
        }

        if (member) {
            return 200;
        }

        return 500;
    }

    public static String label(int feeCents) {
        if (feeCents == 0) {
            return "FREE";
        }
        return "PAID " + feeCents;
    }

    public static String summary() {
        return "Member: " + label(feeCents(5_000, true))
                + "\nGuest: " + label(feeCents(5_000, false))
                + "\nLarge order: "
                + label(feeCents(10_000, false));
    }

    public static void main(String[] args) {
        System.out.println(summary());
    }
}
~~~

Monetary values use integer **cents** to avoid floating-point rounding bugs in a simple example. `feeCents` has three key conditions: negative values, the free-shipping threshold, and the member flag. `label` adds another condition.

JaCoCo measures branches from bytecode. Testing only `member=true` without `member=false` leaves branch coverage incomplete, even though the method was called and several lines are covered.

### 6.4. `ShippingPolicyTest.java` — 6 Test Methods with Assertions

Create `src/test/java/com/example/quality/ShippingPolicyTest.java`:

~~~java
package com.example.quality;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ShippingPolicyTest {

    @Test
    void rejectsNegativeSubtotal() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> ShippingPolicy.feeCents(-1, false));
        assertEquals("subtotalCents must be non-negative",
                error.getMessage());
    }

    @Test
    void makesLargeOrdersFree() {
        assertEquals(0, ShippingPolicy.feeCents(10_000, false));
    }

    @Test
    void chargesMembersLess() {
        assertEquals(200, ShippingPolicy.feeCents(5_000, true));
    }

    @Test
    void chargesGuestsStandardRate() {
        assertEquals(500, ShippingPolicy.feeCents(5_000, false));
    }

    @Test
    void labelsFreeAndPaidRates() {
        assertEquals("FREE", ShippingPolicy.label(0));
        assertEquals("PAID 500", ShippingPolicy.label(500));
    }

    @Test
    void mainPrintsExpectedSummary() {
        PrintStream previous = System.out;
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();

        try (PrintStream capture = new PrintStream(
                buffer, true, StandardCharsets.UTF_8)) {
            System.setOut(capture);
            ShippingPolicy.main(new String[0]);
        } finally {
            System.setOut(previous);
        }

        String normalized = buffer.toString(StandardCharsets.UTF_8)
                .replace("\r\n", "\n");
        assertEquals(
                "Member: PAID 200\n"
                        + "Guest: PAID 500\n"
                        + "Large order: FREE\n",
                normalized);
    }
}
~~~

**Six `@Test` methods:** testing the exception, free shipping, member rate, guest rate, label formatting, and `main` stdout.

Each test **asserts expected results** rather than merely calling methods to pad line coverage. Across the business methods, all `if` outcomes are traversed. The private constructor is never invoked, leaving a portion of code uncovered.

In the last test, `System.out` is temporarily redirected and restored inside `finally`. The example runs a small suite with JUnit parallel execution disabled by default. In real parallel suites, avoid mutating global `System.out` and inject an output stream instead so tests do not race.

### 6.5. Running the Build and Reading Reports

In the directory containing `pom.xml`:

~~~bash
mvn -version
java -version
mvn -B clean verify
~~~

Expected behavior when Java, Maven, and repositories are valid:

- Compiler compiles Java 17 classes.
- Surefire runs 6 JUnit 5 tests with zero failures.
- JaCoCo agent writes `target/jacoco.exec`.
- `jacoco:report` generates HTML/XML/CSV.
- `jacoco:check` checks bundle-level `LINE >= 0.80` and `BRANCH >= 0.75`.
- The gate is expected to pass with the included test cases.
- Maven ends with `BUILD SUCCESS` if no other errors occur.

Typical report paths:

~~~text
target/
├── jacoco.exec
├── site/jacoco/
│   ├── index.html
│   ├── jacoco.xml
│   └── jacoco.csv
└── surefire-reports/
    ├── com.example.quality.ShippingPolicyTest.txt
    └── TEST-com.example.quality.ShippingPolicyTest.xml
~~~

**Do not guess exact percentages by counting source lines manually**; inspect the JaCoCo report generated from compiled class files. In the sample code, constructors and line mappings affect ratios, so this lesson states only the **thresholds** and expected pass rather than claiming an unmeasured exact percentage.

### 6.6. Running `main` and Exact Stdout

After compile/verify, from the project root:

~~~bash
java -cp target/classes com.example.quality.ShippingPolicy
~~~

**Exact stdout from the application:**

~~~text
Member: PAID 200
Guest: PAID 500
Large order: FREE
~~~

This `java -cp` invocation does not attach the JaCoCo Java agent automatically. It does not update `target/jacoco.exec` under the current plugin setup. Demo coverage comes from the **JVMs running Surefire tests**.

## 7. Proving the Gate Fails When the Threshold Exceeds Measured Coverage

In the demo POM, you can override the threshold via Maven CLI without editing the POM:

~~~bash
mvn -B -Dcoverage.line.minimum=1.00 clean verify
~~~

This demands **100% BUNDLE LINE coverage**. `ShippingPolicy` has a private constructor uncalled by tests, so JaCoCo typically records at least some uncovered executable bytecode. Hence this command is expected to make `jacoco:check` fail at `verify` with a message like **"Coverage checks have not been met"**.

Line-count details depend on compiler and debug information. If a different toolchain yields unexpected results, **inspect the measured ratio in XML/HTML and choose a threshold strictly higher than that value**; do not treat 100% in this text as a universal number.

Command to return to defaults:

~~~bash
mvn -B clean verify
~~~

`-Dcoverage.line.minimum=1.00` is a **per-invocation override** and does not alter `<coverage.line.minimum>0.80</coverage.line.minimum>` in the POM.

### Maven Exit Status Is Not the Coverage Percentage

When JaCoCo `check` fails, the **Maven command** exits nonzero so CI can block publishing. Never expect the Maven exit code to equal a coverage count or percentage. Read logs and reports to see which rule failed.

Never use:

~~~bash
mvn -Djacoco.haltOnFailure=false clean verify
~~~

as a way to "fix" a red build. That disables build-blocking on check failures; if running an **audit-only** report, accurately label it a *non-blocking report*, never an *enforced gate*.

## 8. When Is `mvn test` Not Enough?

| Command | Surefire Tests | JaCoCo Report/Check at `verify` | Meaning |
| --- | --- | --- | --- |
| `mvn test` | Runs | No | Does not evaluate gate per demo config |
| `mvn package` | Runs | No | Stops before `verify` |
| `mvn verify` | Runs | Runs | Evaluates thresholds if instrumentation/data valid |
| `mvn clean verify` | Runs, clears old output | Runs | Appropriate for baseline/CI |
| `mvn -DskipTests verify` | May skip | May skip due to missing data | Does not prove coverage |
| `mvn -Djacoco.skip=true verify` | May still run | Neither measures nor checks | Does not prove coverage |

With gates bound to `verify`, **never conclude "passed coverage gate" from `mvn package`**. A release pipeline must invoke the right lifecycle phase, profiles, and options.

## 9. Trap: Missing `jacoco.exec` Can Cause `check` to Skip

According to JaCoCo documentation, when no execution data file exists, `report`/`check` can log:

~~~text
Skipping JaCoCo execution due to missing execution data file
~~~

and **skip the analysis step**. Maven can still exit with `BUILD SUCCESS` even though the gate measured nothing.

Common causes:

1. No tests exist.
2. Surefire fails to discover test class names.
3. `-DskipTests` or `-Dmaven.test.skip=true`.
4. `-Djacoco.skip=true`.
5. `forkCount=0` / test JVM spawned without the agent.
6. Surefire `<argLine>` was overwritten, dropping `-javaagent`.
7. Test JVM crashed before flushing data.
8. Agent `destFile` and report/check `dataFile` do not match.
9. Reporting runs in a **different module** from the one that wrote `jacoco.exec`.

**Never treat a skip due to missing data as a meaningful gate pass.** CI should check actual executed test counts, fresh JaCoCo files, and check logs/reports.

### Basic Guard in POSIX CI

After the Maven step:

~~~bash
mvn -B clean verify
test -s target/jacoco.exec
test -s target/site/jacoco/jacoco.xml
~~~

`test -s` verifies the file exists and is non-empty. This is **only a basic guard**; it does not confirm test counts or commit metadata, and applies only to POSIX shells.

### Basic Guard in PowerShell

~~~powershell
if (-not (Test-Path "target/jacoco.exec")) {
    throw "JaCoCo execution data missing"
}
if (-not (Test-Path "target/site/jacoco/jacoco.xml")) {
    throw "JaCoCo XML coverage report missing"
}
~~~

In production release pipelines, add a step parsing JUnit XML to verify required suites ran `> 0` tests with skipped counts within policy. A stale report from a prior build must never serve as evidence for the current commit.

## 10. JaCoCo Agent and Surefire Late `argLine`

`jacoco:prepare-agent` creates an `argLine` property containing the `-javaagent` flag needed by the forked JVM. When Surefire has:

~~~xml
<argLine>@{argLine}</argLine>
~~~

Surefire uses **late property evaluation** to pick up the value JaCoCo just populated. To append heap options:

~~~xml
<argLine>@{argLine} -Xmx512m</argLine>
~~~

Conversely, if you hardcode:

~~~xml
<argLine>-Xmx512m</argLine>
~~~

you accidentally drop the agent option; tests still run normally yet produce zero coverage data.

### `forkCount=0` Is a Major Culprit

When Surefire/Failsafe run without forking, the Java agent option prepared by JaCoCo **cannot be applied as a fresh JVM startup flag** to the already-running Maven JVM. JaCoCo documentation warns against `forkCount=0` or `forkMode=never` when recording data via the Maven plugin agent.

Keep `<forkCount>1</forkCount>` and inspect plugin logs. **Do not assume `mvn -version` reflects the test JVM/toolchain** if the project configures a separate forked test JDK.

## 11. Set Thresholds by Risk, Not by a "Magic Number"

Projects differ significantly:

- Core business libraries have dense branching logic.
- Thin web controllers have key behavior tested in integration/HTTP tests.
- Generated DTO/client code holds minimal handwritten logic.
- Legacy systems have low overall coverage while new code needs strict checks.
- Authorization/payment logic carries high risk even in a few dozen lines.

A pragmatic policy:

1. Measure a **baseline** using a clean CI build.
2. Inspect missed lines/branches per package and class.
3. Classify handwritten logic, generated code, framework glue, and platform internals.
4. Set an initial threshold that does not needlessly break pipelines; e.g., `LINE >= 0.75` and `BRANCH >= 0.60` are purely illustrative numbers, **not a universal standard**.
5. Prioritize adding assertions for high-risk business flows.
6. Raise thresholds through code review as the test suite matures.
7. Pair with policies for **new/changed code** when VCS diff tooling is available.
8. Document every exclusion and its rationale.
9. Never use `haltOnFailure=false` or skip flags to hide coverage drops.
10. Track flaky tests and reproducibility as well.

A coverage threshold is a **guardrail**. It helps engineers spot untested regions, yet cannot replace security, architectural, or domain-correctness reviews.

## 12. A High `BUNDLE` Ratio Can Still Hide Risky Classes

Consider illustrative metrics:

| Component | Covered Lines | Total Lines | Ratio |
| --- | ---: | ---: | ---: |
| Helpers and formatters | 900 | 1,000 | 90% |
| Authorization rules | 0 | 50 | 0% |
| Total | 900 | 1,050 | Approx. 85.71% |

A **BUNDLE LINE >= 80%** gate still passes, even though the entire Authorization rules component is untested.

Actions far better than merely raising the bundle threshold to 90%:

- Write unit tests for allow/deny, roles, resource ownership, and invalid identities.
- Write integration tests exercising real auth middleware/APIs.
- Add a rule targeting critical packages/classes if measurement fits.
- Perform threat modeling and security reviews.
- Test negative cases, boundary values, and data isolation.
- Track coverage on new or modified code to prevent adding new debt.

**The quality of a critical path cannot be "compensated" by a thousand well-tested utility lines.**

## 13. `CLASS`-Level Rules and Exclusions

You can add per-class rules:

~~~xml
<rules>
    <rule>
        <element>BUNDLE</element>
        <limits>
            <limit>
                <counter>LINE</counter>
                <value>COVEREDRATIO</value>
                <minimum>0.80</minimum>
            </limit>
        </limits>
    </rule>
    <rule>
        <element>CLASS</element>
        <excludes>
            <exclude>*Generated*</exclude>
        </excludes>
        <limits>
            <limit>
                <counter>LINE</counter>
                <value>COVEREDRATIO</value>
                <minimum>0.50</minimum>
            </limit>
        </limits>
    </rule>
</rules>
~~~

This is a **fragment replacing `<rules>`**, not a complete POM. `*Generated*` merely illustrates a pattern; a real project must inspect matched classes and review the policy.

Key points:

- A `CLASS` rule checks **each individual class**.
- A `BUNDLE` rule checks the aggregate total and **does not automatically enforce the same ratio per class**.
- `<excludes>` inside a **`check` rule** affects only that rule's scope and does not necessarily remove the class from the full JaCoCo report.
- Agent instrumentation excludes, report excludes, and check rule excludes are **distinct configuration layers**.
- Never exclude every "hard-to-test" class just to artificially inflate coverage.

Generated code can be excluded if handwritten unit tests add little value, though generator/contract/integration tests are still needed. Never exclude code containing business logic merely because a tool generated part of the file.

## 14. "100% Line Coverage" Can Still Have Bugs

Illustrative function:

~~~java
public static int price(boolean vip) {
    if (vip) {
        return 100;
    }
    return 200;
}
~~~

If a test calls `price(true)` and asserts only that the result is **greater than 0**, it raises coverage yet **fails to catch** a bug returning 200 instead of 100.

Even if tests call both `price(true)` and `price(false)`, asserting only positivity yields 100% branch coverage on this function while assertions remain weak.

Therefore you must:

- Assert **exact business values**.
- Test both valid and invalid inputs.
- Test values just below, at, and just above boundaries.
- Test side effects and state transitions when present.
- Test error messages/types when part of the contract.
- Use integration tests with real dependencies for cross-component behavior.

**100% line/branch coverage is not equivalent to full path coverage.** Three `if` statements yield multiple outcome combinations; exercising each `if` both ways does not prove every combination was tested. JaCoCo branch coverage is also neither MC/DC nor an exhaustive check of concurrency interleavings.

## 15. Boundary Tests Catch Bugs Coverage Cannot Explain

In the demo:

~~~java
if (subtotalCents >= 10_000) {
    return 0;
}
~~~

A simple bug:

~~~java
if (subtotalCents > 10_000) {
    return 0;
}
~~~

If tests only pass `subtotalCents=12_000`, both versions return 0. Testing at exact **10,000** is what distinguishes `>=` from `>`.

Table of valuable additional test cases:

| Input | Expected | Reason |
| --- | --- | --- |
| `-1`, guest | Exception | Invalid input |
| `0`, guest | `500` | Valid lower boundary |
| `5,000`, member | `200` | Member path |
| `5,000`, guest | `500` | Non-member path |
| `9,999`, guest | `500` | Just below threshold |
| `10,000`, guest | `0` | Exact threshold |
| `10,001`, member | `0` | Just above threshold |
| `label(0)` | `FREE` | Free label format |
| `label(500)` | `PAID 500` | Paid label format |

**This table lists extended cases not all present in the 6 sample tests.** It serves as guidance for strengthening assertions and edge-case coverage, not a report of executed tests.

## 16. Mutation Testing Measures Whether Tests Actually Catch Bugs

**Mutation testing** generates code variants such as changing `>=` to `>`, flipping booleans, swapping return constants, or removing conditions, then runs the tests:

- A mutant is **killed** if tests fail on the change.
- A mutant **survived** if tests still pass despite the altered code.
- Some mutants are **equivalent** or meaningless in practice and require triage.

In the free-shipping threshold example, testing at 10,000 *kills* the mutant that changed `>=` to `>`.

Mutation testing complements code coverage. Code with 100% LINE coverage yet weak assertions typically leaves surviving mutants. Still, mutation score is not absolute either: mutation operator limits, equivalent mutants, runtime cost, and flaky tests apply.

The Maven ecosystem offers **PIT Mutation Testing**, though the POM in Section 6 intentionally omits PIT to focus on **the JaCoCo quality gate** before adding further tooling.

## 17. Unit Test Coverage Does Not Automatically Include Integration Tests

The demo configures only:

- Surefire at `test`.
- JaCoCo `prepare-agent` for the forked Surefire JVM.
- Report/check reading `target/jacoco.exec`.

**There are no Failsafe integration tests**, backend services, or databases. Hence the demo ratio reflects **production code executed by unit tests**.

When an application adds Failsafe, design for:

1. `jacoco:prepare-agent-integration` for integration tests.
2. `jacoco:report-integration` for a separate IT report.
3. `jacoco-it.exec` or a project-configured file.
4. `jacoco:merge` when merging execution data is desired.
5. `jacoco:report-aggregate` across multi-module builds when needed.
6. `check`/gate rules targeting the exact right file and scope.

**Do not just add `maven-failsafe-plugin` and claim JaCoCo `BUNDLE` already counts integration tests.** If tests call an HTTP server running in another process, that server's JVM also needs instrumentation/data collection to measure server code executed by requests.

### 17.1. Why Failsafe `verify` Matters

Failsafe runs `integration-test` and then evaluates results at `failsafe:verify`. `mvn verify` passes through `post-integration-test` cleanup before failing on IT errors. In pipelines measuring integration coverage, schedule coverage checks after all measured test stages complete.

If a test fails in an earlier phase before `verify`, Maven can stop early without creating the JaCoCo HTML report; CI should preserve available logs/execution data and investigate test failures first.

## 18. Multi-Module: `BUNDLE` Is Typically Per-Module, Not Reactor-Wide

A Maven reactor:

~~~text
root/pom.xml            (packaging=pom)
├── domain-core
├── persistence
├── web-api
└── coverage-report
~~~

If JaCoCo `check` is bound in each child, `BUNDLE` normally covers **the classes of the single project** currently running the goal. A `packaging=pom` root aggregator has no Java class files of all modules to measure on its own.

Consequently:

- `domain-core` may pass its threshold.
- `web-api` may fail.
- A dedicated reporting module can produce an **aggregate report**.
- Never cite that aggregate number as proof that every module passed **per-module gates**.

`report-aggregate` is a reporting tool and **does not turn every aggregate statistic into a `jacoco:check` enforcement** the way `BUNDLE` checks a single child project.

When an overall gate is needed:
- Define which modules/classes belong in the aggregate.
- Specify which test suites run and which data files are collected.
- Use a quality platform or appropriate XML/aggregate inspection tool.
- Consider per-package/per-module thresholds so one large module cannot mask untested high-risk code elsewhere.

## 19. Coverage of New and Changed Code

A legacy system may have hundreds of thousands of lines at 50% total coverage. Adding 20 untested lines of critical code barely nudges the overall percentage.

Organizations often combine:

- **Overall coverage**: prevents long-term erosion.
- **New/changed code coverage**: checks modified lines against Git diff / PR baselines.
- **Critical package rules**: enforces testing on security/payment/domain packages.
- **Mutation scores** or assertion reviews for key behaviors.

JaCoCo `BUNDLE` `check` **does not analyze Git diffs** to identify new lines. A changed-lines gate requires VCS-aware tooling; never set `minimum=0.80` and describe it as "80% coverage on all new lines."

## 20. Exclusions and Artificially Inflated Metrics

Suppose a report counts 100 lines and tests cover 70 lines -> 70%. Excluding 20 uncovered lines shrinks the denominator to 80, shifting coverage to 70/80 -> 87.5%.

**That is a change in measurement scope**, not a better test suite.

Potentially valid exclusion reasons:

- Classes wholly generated from schemas, backed by generator/contract tests.
- Framework plumbing containing no business logic and unsuitable for unit tests.
- OS/native-specific code tested in another matrix outside the main coverage gate.

Unacceptable reasons:

- "This class is at 0%, so exclude it to turn green."
- "Permission checks are hard to test, so exclude them."
- "We just need higher numbers on the dashboard."

Every exclusion should be reviewed, tightly scoped, and checked against actual excluded classes. **Coverage is conditional on its denominator**; whenever the denominator changes, disclose the measurement scope.

## 21. CI Gates Must Prevent Bypasses

Suggested pipeline:

~~~text
Checkout exact commit
    |
    v
Pin Maven/JDK/JaCoCo/Surefire versions
    |
    v
mvn -B clean verify
    |
    +-- Compiles?
    +-- Required test suites executed and passed?
    +-- No unauthorized skip flags?
    +-- JaCoCo agent recorded execution data?
    +-- Report exists and uses correct bytecode/scope?
    +-- jacoco:check ran and passed thresholds?
    |
    v
Upload JUnit/coverage reports (also on failure)
    |
    v
Additional security/static/mutation checks
    |
    v
Publish artifacts only if gates pass
~~~

The report-presence, test-count, and security checks in this diagram must be implemented in **CI**; they do not appear automatically just because the POM declares JaCoCo Plugin.

Flags that can nullify a gate's meaning:

~~~text
-DskipTests
-Dmaven.test.skip=true
-Djacoco.skip=true
-Djacoco.haltOnFailure=false
~~~

If a contributor can edit the pipeline or invoke Maven with:

~~~bash
mvn -B -Dcoverage.line.minimum=0.01 clean verify
~~~

they have **lowered the policy** to pass easily. Under branch protection, thresholds must be locked inside reviewed/trusted CI configuration or guarded against unauthorized overrides.

A sound quality gate **never lets the author of a change silently lower the threshold** while still reporting "protected checks passed."

## 22. Common Failure Scenarios

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Green build with no coverage XML | JaCoCo report skipped or build stopped before `verify` | JaCoCo goal logs, data files, lifecycle |
| Missing `target/jacoco.exec` | Tests did not run or agent did not attach | Surefire test count, `argLine`, `forkCount` |
| Tests pass yet `LINE=0%` | Agent/data file mismatch, mismatched class files | Agent logs, `dataFile`, compiled classes |
| `mvn test` passes yet gate wasn't checked | Gate runs at `verify` | Run `mvn verify` |
| Red CI despite HTML showing ~80% | Different counter/rule, rounding, threshold override | Compare `check` logs, XML metrics, effective POM |
| High LINE, low BRANCH | Missing invalid/negative/boundary cases | Read branch report, add meaningful assertions |
| Overall BUNDLE passes while critical class is 0% | Aggregate masks high-risk region | Per-class/package policies and risk tests |
| Coverage drops after JDK upgrade | Bytecode/line mapping or synthetic methods changed | Compare toolchain and class files |
| Coverage jumps after adding excludes | Denominator shrank | Audit exclusions and review measured scope |
| Report stays green with zero tests | Stale `jacoco.exec`/reports, `check` skipped | Clean build, inspect fresh reports/test counts |
| No JaCoCo agent in forked JVM | Surefire `<argLine>` overwritten | Use `@{argLine}` properly |
| Tests run inside Maven JVM | `forkCount=0` | Enable forking so the agent attaches |
| Low app coverage despite passing ITs | IT calls external uninstrumented process/server | Instrument server or merge data properly |
| Multi-module report missing classes | Wrong aggregate setup or module selection | Check project list, artifacts, data files |
| `jacoco:check` fails right after adding a class | New class raises missed total | Add tests or review rule/baseline |
| 100% branch coverage misses `>` vs `>=` bug | Tests lack boundary assertions | Test threshold boundaries, mutation testing |
| Maven tests failed so no report exists | Lifecycle stopped before `verify` | Fix Surefire failures first, retain logs |
| "0 skipped" yet key suite is absent | Wrong test naming, provider, or excludes | Check suite inventory and JUnit XML |
| Dev runs `-Djacoco.skip=true` and claims gate passed | Configuration bypassed | CI policy, inspect `jacoco:check` evidence |
| Private constructor blocks 100% LINE | Uncalled constructor emits bytecode | Review source/metric, do not add fake tests for vanity numbers |
| JUnit XML reports leak secrets | Tests log config/tokens | Redact, avoid printing secrets, restrict report access |

## 23. Short Debugging Workflow

**Step 1 — Check Maven/JDK:**

~~~bash
mvn -version
java -version
~~~

**Step 2 — Inspect the effective POM:**

~~~bash
mvn help:effective-pom
~~~

Locate JaCoCo version, `prepare-agent`/`report`/`check` executions, `<rules>`, threshold properties, Surefire `forkCount`, and `<argLine>`.

**Step 3 — Build cleanly:**

~~~bash
mvn -B clean verify
~~~

Follow the log sequence: test -> report -> check. If tests fail, fix the first failure rather than running `jacoco:check` manually to force green.

**Step 4 — Inspect test reports and counts:**

~~~text
target/surefire-reports/
target/surefire-reports/TEST-com.example.quality.ShippingPolicyTest.xml
~~~

Expect 6 tests in the demo suite. Read exact `tests`, `failures`, `errors`, and `skipped` counts.

**Step 5 — Inspect execution and report files:**

~~~text
target/jacoco.exec
target/site/jacoco/index.html
target/site/jacoco/jacoco.xml
~~~

`.exec` is binary, not JSON/XML. XML holds counters for tools; HTML lets developers inspect uncovered lines and branches.

**Step 6 — Deliberately test raising or lowering the threshold in a sandbox:**

~~~bash
mvn -B -Dcoverage.line.minimum=1.00 clean verify
~~~

Observe the failure at JaCoCo `check` and logged measured ratios. Then re-run defaults:

~~~bash
mvn -B clean verify
~~~

**Step 7 — Investigate anomalies:**

- Are any skip flags or different profiles active?
- Does `argLine` include the agent?
- Is there a `destFile`/`dataFile` mismatch?
- Which modules is the build processing?
- Is the report showing stale data?
- Did exclusions change?
- Do tests assert business behavior?
- For ITs, is the backend process instrumented?
- Did CI override the threshold?
- Was an artifact published despite Maven exiting nonzero?

## 24. Self-Check Exercises

**Q1.** Does `LINE COVEREDRATIO=0.80` mean 80% of the code is bug-free?

**A:** No. It measures only the fraction of executable lines JaCoCo observed as covered within the analyzed scope.

**Q2.** Does BUNDLE LINE 80% force every CLASS to reach LINE 80%?

**A:** No; the rule applies to the bundle total, and individual classes can be much lower.

**Q3.** Does JaCoCo `BRANCH` count `catch` as a branch?

**A:** Not under this counter's definition. Exception paths still must be tested where relevant.

**Q4.** Does `prepare-agent` run JUnit tests directly?

**A:** No. It prepares Java agent options; Surefire/Failsafe execute the tests.

**Q5.** Does `mvn test` run a JaCoCo `check` bound to `verify`?

**A:** No, because the lifecycle stops before `verify`.

**Q6.** If `jacoco.exec` is missing, can Maven still succeed?

**A:** Yes. JaCoCo `check`/`report` can skip when no data exists, so CI must verify real measurement occurred.

**Q7.** Is `forkCount=0` suitable for attaching the JaCoCo agent to the Surefire JVM?

**A:** Not via the standard documented mechanism; the test JVM cannot receive a fresh `-javaagent` startup flag without forking.

**Q8.** Does 100% branch coverage mean every combination of inputs was tested?

**A:** No. Branch coverage is neither full-path nor exhaustive condition coverage.

**Q9.** Does setting `minimum=0.80` automatically check coverage of new lines in a Git diff?

**A:** No. JaCoCo `BUNDLE` does not inspect new lines; dedicated changed-code tooling/policies are needed.

**Q10.** Why can changing `>= 10_000` to `> 10_000` slip past tests that only test 12,000?

**A:** Both expressions evaluate to true at 12,000. Only a test at the exact boundary 10,000 distinguishes them.

**Q11.** If excluding 20 untested lines raises the percentage, does that prove assertions improved?

**A:** No. The denominator shrank, shifting the ratio without any new tests.

**Q12.** Is `jacoco.haltOnFailure=false` appropriate in a protected release gate?

**A:** No. It prevents blocking the build when rules fail.

**Q13.** Can `report-aggregate` replace all per-module checks in a Maven Reactor?

**A:** Not by default. You must intentionally design aggregate vs. per-module goals and enforcement tooling.

**Q14.** Does Surefire unit test coverage automatically include code executed inside an external HTTP server process?

**A:** No. The server process must be instrumented and its data collected/merged properly.

**Q15.** Can a test that calls a method without asserting anything increase coverage?

**A:** Yes, even though it verifies virtually nothing about correctness.

**Q16.** What does mutation testing help evaluate?

**A:** Whether the test suite detects small behavior-breaking changes; it complements execution coverage.

**Q17.** Why should `target/site/jacoco/jacoco.xml` be archived even when the gate fails?

**A:** So developers can inspect measured counters and missed code rather than uploading reports only on green builds.

**Q18.** Why verify the actual number of JUnit tests executed?

**A:** A build can turn green even when suites were skipped, undiscovered, or empty.

**Q19.** Should an identical threshold apply blindly to every library, generated DTO, and security package?

**A:** Not necessarily. Policies should reflect ownership, testing strategy, and risk.

**Q20.** When LINE is 95% yet an authorization class is at 0%, what else should the gate enforce?

**A:** Business/negative security tests for that class, risk-based package/class gates, and changed-code policies rather than relying only on overall ratios.

## 25. Checklist for Integrating a Quality Gate into Maven/CI

1. Identify exact modules/classes subject to measurement.
2. Pin JaCoCo, Surefire, Failsafe, Maven, and JDK versions.
3. Attach `prepare-agent` before the test JVM runs.
4. Keep `forkCount > 0` for test JVMs requiring JaCoCo.
5. Preserve `-javaagent` via `@{argLine}`.
6. Order `report` before `check` in the `verify` execution.
7. Choose `BUNDLE` or `PACKAGE`/`CLASS` rules appropriately.
8. Include both `LINE` and `BRANCH` rather than relying on one metric out of habit.
9. Remember `0.80 = 80%`, not 80 lines.
10. Keep `haltOnFailure=true` in mandatory gates.
11. Run `mvn -B clean verify` in baseline CI.
12. Check test counts `> 0` and skipped counts within policy.
13. Verify execution data and XML report files exist and are not stale.
14. Verify logs confirm `jacoco:check` ran instead of skipping.
15. Prevent PRs from silently lowering thresholds via CLI flags.
16. Disallow `skipTests`, `jacoco.skip`, or `fail-never` on release gates.
17. Write boundary, invalid-input, and negative tests with exact assertions.
18. Never let a high bundle total mask 0% coverage in critical business code.
19. Maintain transparent policies for generated code and exclusions.
20. Use code reviews or mutation testing to judge test strength.
21. Consider changed-code coverage alongside overall coverage.
22. For integration tests, instrument the right JVMs and collect/merge data properly.
23. In multi-module reactors, define per-module vs. aggregate gates clearly.
24. Archive JUnit/JaCoCo reports even when `check` fails.
25. Compare trends using clean builds on the same commit/versions.
26. Never interpret coverage percentages as the probability that code is bug-free.
27. Pair with security, static analysis, integration, load, and mutation checks per risk.
28. Block publishing whenever Maven `verify` exits nonzero.
29. Record release versions, thresholds, test counts, and exclusions.
30. Review thresholds periodically as codebases and test suites evolve.

## Official References

- [JaCoCo — Maven Plugin](https://www.jacoco.org/jacoco/trunk/doc/maven.html)
- [JaCoCo — Coverage Counters](https://www.jacoco.org/jacoco/trunk/doc/counters.html)
- [JaCoCo — prepare-agent goal](https://www.jacoco.org/jacoco/trunk/doc/prepare-agent-mojo.html)
- [JaCoCo — report goal](https://www.jacoco.org/jacoco/trunk/doc/report-mojo.html)
- [JaCoCo — check goal, rules and limits](https://www.jacoco.org/jacoco/trunk/doc/check-mojo.html)
- [JaCoCo — Official Stable Releases](https://www.jacoco.org/jacoco/index.html)
- [JaCoCo — prepare-agent-integration goal](https://www.jacoco.org/jacoco/trunk/doc/prepare-agent-integration-mojo.html)
- [Apache Maven Surefire — FAQ on argLine and JaCoCo](https://maven.apache.org/surefire/maven-surefire-plugin/faq.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Failsafe — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html)
- [JUnit 5 — User Guide](https://docs.junit.org/5.11.4/user-guide/)
- [PIT Mutation Testing — Maven Quickstart](https://pitest.org/quickstart/maven/)
