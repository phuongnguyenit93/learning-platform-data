# JaCoCo: Collecting Coverage Data and Generating Reports in Maven

**JaCoCo (Java Code Coverage)** is a tool that tracks how much Java code is executed during a set of test runs, typically unit tests and integration tests. JaCoCo instruments bytecode via a **Java agent**, records execution data into `*.exec` files, and then uses the corresponding class files and source code to generate **HTML, XML, and CSV** reports. In Maven, the three core goals are `jacoco:prepare-agent`, `jacoco:report`, and `jacoco:check`.

**Three activities to distinguish clearly:**

1. **Data collection:** when the test JVM runs with the JaCoCo agent, probes are recorded and saved as execution data.
2. **Report generation:** JaCoCo analyzes execution data alongside class and source files to produce coverage reports per class, package, and source file.
3. **Quality gate enforcement:** a coverage rule (for example `LINE >= 70%`) is enforced by `jacoco:check` or a CI/quality server. Generating a clean HTML report alone **does not fail the build** when coverage is low.

A project can return `BUILD SUCCESS` with zero coverage if tests were skipped, the Java agent did not attach, no execution data exists, or report/check goals were never bound. Conversely, 100% line coverage still does not prove assertions are strong or all business scenarios are correct.

This lesson belongs to the **Quality Gates** group, focusing on the Maven flow: collection -> reporting -> verification. It includes a **Maven 3.9.x + Java 17 + JUnit Jupiter + Surefire + Failsafe + JaCoCo 0.8.16** example: separating unit and integration data, merging them into `jacoco-merged.exec`, generating three reports, and enforcing a LINE coverage threshold in `verify`. JaCoCo 0.8.16 is an official release from October 24, 2026; a fixed version is used for reproducibility, without implying every project must use that exact version.

## 1. What Does JaCoCo Measure?

Coverage answers the question: **which parts of the bytecode actually executed during the test workload?** It does not directly measure whether tests assert the right business requirements, does not guarantee zero bugs, and does not replace security, concurrency, performance, migration, or contract testing.

| Metric | Meaning | Notes |
| --- | --- | --- |
| `INSTRUCTION` (C0) | Number of bytecode instructions executed or missed | Independent of source formatting; a foundational JaCoCo metric |
| `BRANCH` (C1) | Branches inside `if` and `switch` statements traversed | JaCoCo does not count exception handling as branches |
| `LINE` | Java lines whose instructions were executed or missed | Requires debug line-number information in class files |
| `METHOD` | Whether a method had at least one instruction executed | Includes constructors/static initializers as applicable |
| `CLASS` | Whether a class had at least one method executed | Does not mean all methods in the class were tested |
| `COMPLEXITY` | Cyclomatic complexity and the covered portion | Not the count of test methods |

### 1.1. Line Coverage and Branch Coverage Are Not Identical

Example:

```java
public String label(int quantity) {
    return quantity >= 10 ? "bulk" : "single";
}
```

A test calling only `label(12)` executes the `return` line, yet never exercises the `quantity < 10` branch. The `LINE` report can look better than `BRANCH`, and JaCoCo shows a partial-branch diamond when source line information is present.

Similarly, a test with zero assertions still increases coverage if it invokes code. **Executed code != verified correct code.**

### 1.2. Color Meanings in the HTML Report

Source highlighting in reports typically uses:

- **Red:** no instructions executed on that line.
- **Yellow:** only a subset of instructions or branches were covered.
- **Green:** instructions on the line were covered per JaCoCo display rules.

JaCoCo operates on bytecode; the Java compiler can emit synthetic instructions, lambda/switch bytecode, or constructors that affect counters. Never infer from a green line that all business execution paths were verified.

### 1.3. Coverage Ratio Formula

JaCoCo XML contains `counter` elements with `missed` and `covered`, for example:

```xml
<counter type="LINE" missed="20" covered="80"/>
```

Then:

```text
LINE coverage = covered / (missed + covered)
              = 80 / (20 + 80)
              = 80%
```

These are **illustrative numbers**, not measured output from the lab project. If `missed + covered = 0`, the report may contain no measured code; never default to treating that as 100%.

## 2. Components in the JaCoCo Maven Flow

Diagram:

```text
Java 17 Source -> Maven compiler -> target/classes
                                  |
                  jacoco:prepare-agent at initialize
                                  |
                  Surefire JVM runs unit tests
                                  |
                           target/jacoco.exec
                                  |
           jacoco:prepare-agent-integration at pre-IT
                                  |
                  Failsafe JVM runs integration tests
                                  |
                          target/jacoco-it.exec
                                  |
                jacoco:merge at post-integration-test
                                  |
                         target/jacoco-merged.exec
                                  |
       verify: failsafe:verify + JaCoCo reports + check
                                  |
                         BUILD SUCCESS / FAILURE
```

The goals in this diagram **must be declared and bound to the right phases**. Maven does not perform all of this automatically simply by adding a JaCoCo dependency or declaring JaCoCo in `pluginManagement`.

### 2.1. Explanation of Each Goal

| Goal | Default / Appropriate Phase | Output / Responsibility |
| --- | --- | --- |
| `jacoco:prepare-agent` | `initialize` | Prepares the `argLine` property containing `-javaagent` for the test JVM |
| `jacoco:report` | `verify` | Analyzes `jacoco.exec`, outputs HTML/XML/CSV to `target/site/jacoco` |
| `jacoco:check` | `verify` | Evaluates coverage rules and fails the build on violations |
| `jacoco:prepare-agent-integration` | `pre-integration-test` | Prepares agent for ITs, writing `jacoco-it.exec` by default |
| `jacoco:report-integration` | `verify` | Analyzes IT data, outputs `target/site/jacoco-it` |
| `jacoco:merge` | Bound to `post-integration-test` here | Merges multiple `*.exec` files into one file |
| `jacoco:report-aggregate` | In a reactor reporting module | Reports across multiple projects based on reporting module dependencies |
| `jacoco:dump` | Interacts with TCP/JMX-configured agent | Collects execution data from a still-running JVM |

JaCoCo also offers offline instrumentation goals, which are unnecessary for standard Surefire/Failsafe examples; prefer the on-the-fly Java agent as it is simpler to operate.

### 2.2. Why `*.exec` Files Are Not Reports

`jacoco.exec` is **binary data** written by the Java agent as the JVM runs/exits; it is not human-readable text and does not contain HTML/XML percentages. To build a report, JaCoCo requires:

1. Execution data.
2. The exact `.class` files corresponding to the executed code.
3. Source files and debug line-number information for line-by-line mapping and highlighting.

Class files changing between test execution and report generation cause a **class ID mismatch**, resulting in 0% reported coverage despite existing execution data. Never mix an `.exec` file from an older commit with freshly recompiled classes.

### 2.3. Why End Maven at `verify`

In Maven 3, `mvn test` runs Surefire without reaching Failsafe's `integration-test`, `post-integration-test`, and `verify` phases. When the workflow includes unit + IT + merge + check, run:

```bash
mvn -B clean verify
```

`clean` clears stale data before building. `verify` progresses through packaging, integration tests, and post-processing before running quality gates. `mvn integration-test` is not an appropriate stopping point for cleanup, merge, report, and check goals in subsequent phases.

## 3. Complete Java 17 Example with JaCoCo and Quality Gate

**File structure:**

```text
jacoco-quality-lab/
├── pom.xml
└── src/
    ├── main/java/vn/example/coverage/
    │   ├── PriceCalculator.java
    │   ├── ReceiptService.java
    │   └── App.java
    └── test/java/vn/example/coverage/
        ├── PriceCalculatorTest.java
        └── ReceiptServiceIT.java
```

Prerequisites: Java 17+, Maven 3.9.x, and a repository able to resolve plugins/JUnit on the first run. No DB, Docker, or external services needed. Expected results:

- **5 unit test methods** in `PriceCalculatorTest`.
- **1 integration test method** in `ReceiptServiceIT`.
- Raw coverage files: `jacoco.exec`, `jacoco-it.exec`, `jacoco-merged.exec`.
- Three report directories: `jacoco`, `jacoco-it`, `jacoco-combined`.
- Combined LINE coverage quality gate >= 30% (for illustration only).
- Java `main` prints one exact line: `total=36;net=33`.

### 3.1. Complete POM

File `jacoco-quality-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>jacoco-quality-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.jupiter.version>5.11.0</junit.jupiter.version>
        <coverage.minimum>0.30</coverage.minimum>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <argLine>@{argLine}</argLine>
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <argLine>@{argLine}</argLine>
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>
                    <failIfNoTests>true</failIfNoTests>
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

            <plugin>
                <groupId>org.jacoco</groupId>
                <artifactId>jacoco-maven-plugin</artifactId>
                <version>0.8.16</version>
                <executions>
                    <execution>
                        <id>attach-unit-agent</id>
                        <goals>
                            <goal>prepare-agent</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>attach-integration-agent</id>
                        <goals>
                            <goal>prepare-agent-integration</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>merge-coverage-data</id>
                        <phase>post-integration-test</phase>
                        <goals>
                            <goal>merge</goal>
                        </goals>
                        <configuration>
                            <fileSets>
                                <fileSet>
                                    <directory>${project.build.directory}</directory>
                                    <includes>
                                        <include>jacoco.exec</include>
                                        <include>jacoco-it.exec</include>
                                    </includes>
                                </fileSet>
                            </fileSets>
                            <destFile>${project.build.directory}/jacoco-merged.exec</destFile>
                        </configuration>
                    </execution>
                    <execution>
                        <id>unit-coverage-report</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>report</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>integration-coverage-report</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>report-integration</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>combined-coverage-report</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>report</goal>
                        </goals>
                        <configuration>
                            <dataFile>${project.build.directory}/jacoco-merged.exec</dataFile>
                            <outputDirectory>${project.build.directory}/site/jacoco-combined</outputDirectory>
                        </configuration>
                    </execution>
                    <execution>
                        <id>coverage-quality-gate</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>check</goal>
                        </goals>
                        <configuration>
                            <dataFile>${project.build.directory}/jacoco-merged.exec</dataFile>
                            <haltOnFailure>true</haltOnFailure>
                            <rules>
                                <rule>
                                    <element>BUNDLE</element>
                                    <limits>
                                        <limit>
                                            <counter>LINE</counter>
                                            <value>COVEREDRATIO</value>
                                            <minimum>${coverage.minimum}</minimum>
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
```

**This POM clearly illustrates three independent tasks:**

- `prepare-agent` defaults to `initialize` and sets `argLine` for the unit-test JVM. Surefire runs during `test`, producing `jacoco.exec`.
- `prepare-agent-integration` defaults to `pre-integration-test` and updates `argLine` so the IT JVM produces `jacoco-it.exec`. Failsafe runs `integration-test` and checks results via `failsafe:verify`.
- `merge` at `post-integration-test` picks up only the two named files and writes `jacoco-merged.exec` after tests and before reporting.
- Two `report` executions use different data files and output paths: unit default and combined explicit.
- `report-integration` uses `jacoco-it.exec` by default and writes to `target/site/jacoco-it`.
- `check` reads the **merged data** and checks `LINE`/`COVEREDRATIO` at `BUNDLE` against the threshold controlled by `coverage.minimum`.
- `<haltOnFailure>true</...>` fails Maven on violations. The `0.30` threshold is solely for learning the mechanism; real projects must set meaningful policies.

**Important detail:** `<argLine>@{argLine}</argLine>` uses Surefire/Failsafe **late property evaluation**, allowing the test JVM to receive the argument set by JaCoCo in an earlier phase. Do not overwrite it with an arbitrary `argLine` that drops the Java agent.


### 3.2. Production Class `PriceCalculator`

File `src/main/java/vn/example/coverage/PriceCalculator.java`:

```java
package vn.example.coverage;

public final class PriceCalculator {

    public int total(int unitPrice, int quantity) {
        if (unitPrice < 0 || quantity < 0) {
            throw new IllegalArgumentException(
                "price and quantity must be nonnegative"
            );
        }
        return Math.multiplyExact(unitPrice, quantity);
    }

    public int net(int gross, boolean member) {
        if (gross < 0) {
            throw new IllegalArgumentException("gross must be nonnegative");
        }
        return member ? gross - gross / 10 : gross;
    }

    public String band(int total) {
        return total >= 100 ? "large" : "small";
    }
}
```

Includes invalid-input branches, member/non-member pricing, and `band` classification. The `band` method is intentionally **not called by tests** so learners observe non-100% coverage. `Math.multiplyExact` throws `ArithmeticException` on integer overflow.

### 3.3. Production Class `ReceiptService`

File `src/main/java/vn/example/coverage/ReceiptService.java`:

```java
package vn.example.coverage;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ReceiptService {
    private final PriceCalculator calculator = new PriceCalculator();

    public String render(int unitPrice, int quantity, boolean member) {
        int gross = calculator.total(unitPrice, quantity);
        int net = calculator.net(gross, member);
        return "total=" + gross + ";net=" + net;
    }

    public void writeReceipt(
            Path file, int unitPrice, int quantity, boolean member
    ) throws IOException {
        Files.writeString(
            file,
            render(unitPrice, quantity, member),
            StandardCharsets.UTF_8
        );
    }
}
```

`ReceiptService` has two paths: I/O-free rendering and writing a text file with the JDK `Files` API. This provides enough filesystem interaction for an IT example without needing Docker or a database.

### 3.4. `App` Main and Stdout

File `src/main/java/vn/example/coverage/App.java`:

```java
package vn.example.coverage;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        ReceiptService service = new ReceiptService();
        System.out.println(service.render(12, 3, true));
    }
}
```

After Maven packages the JAR, run:

```bash
java -cp target/jacoco-quality-lab-1.0.0.jar vn.example.coverage.App
```

**Exact stdout of the Java program:**

```text
total=36;net=33
```

This is a **plain JAR**; the POM does not add `Main-Class` to the manifest. Therefore the command uses `-cp` and the FQCN rather than assuming `java -jar` works. Production code relies only on JDK APIs; JUnit is in `test` scope and is not needed on the runtime classpath.

### 3.5. Unit Test: Five Methods

File `src/test/java/vn/example/coverage/PriceCalculatorTest.java`:

```java
package vn.example.coverage;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {
    private final PriceCalculator calculator = new PriceCalculator();

    @Test
    void calculatesTotal() {
        assertEquals(36, calculator.total(12, 3));
    }

    @Test
    void rejectsNegativeQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.total(12, -1)
        );
    }

    @Test
    void catchesMultiplicationOverflow() {
        assertThrows(
            ArithmeticException.class,
            () -> calculator.total(1_500_000_000, 3)
        );
    }

    @Test
    void appliesMemberDiscount() {
        assertEquals(33, calculator.net(36, true));
    }

    @Test
    void keepsNonmemberPrice() {
        assertEquals(36, calculator.net(36, false));
    }
}
```

Surefire runs these five methods during `test` via the `*Test` convention. They exercise branches of `total` and `net`, but not `band`. Do not confuse the count of 5 tests with coverage percentage or branch count.

### 3.6. Integration Test: One Method

File `src/test/java/vn/example/coverage/ReceiptServiceIT.java`:

```java
package vn.example.coverage;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReceiptServiceIT {

    @TempDir
    Path temporaryDirectory;

    @Test
    void writesAndReadsReceipt() throws Exception {
        Path file = temporaryDirectory.resolve("receipt.txt");
        ReceiptService service = new ReceiptService();

        service.writeReceipt(file, 12, 3, true);

        assertEquals(
            "total=36;net=33",
            Files.readString(file, StandardCharsets.UTF_8)
        );
    }
}
```

Failsafe runs this test during `integration-test` via the `*IT` convention; `@TempDir` manages the temporary directory. The test exercises collaboration between production classes and the filesystem. When an application runs as a service inside a **separate JVM/container**, attach the JaCoCo agent **to the JVM executing application code**, not just the test JVM sending HTTP calls.

## 4. Running Maven and Reading Results

From `jacoco-quality-lab`:

```bash
java -version
mvn --version
mvn -B clean verify
```

In an environment with JDK 17+, Maven 3.9.x, and resolved plugins/dependencies, the expected steps are:

1. `initialize`: JaCoCo unit agent assigns the Java argument.
2. `test`: Surefire runs 5 unit tests; JVM dumps `jacoco.exec`.
3. `package`: Maven JAR Plugin builds `jacoco-quality-lab-1.0.0.jar`.
4. `pre-integration-test`: JaCoCo switches agent destination to `jacoco-it.exec`.
5. `integration-test`: Failsafe runs 1 IT, writing raw exec data and test XML.
6. `post-integration-test`: JaCoCo merges unit and IT files.
7. `verify`: Failsafe verifies IT results; JaCoCo generates three reports and checks the combined coverage rule.

**This lesson does not claim to have executed Maven on the learner's machine.** The test counts and stdout above are expected outcomes from the sample sources and should be verified against your actual build logs and reports.

### 4.1. Key Output Tree

```text
target/
├── jacoco-quality-lab-1.0.0.jar
├── jacoco.exec
├── jacoco-it.exec
├── jacoco-merged.exec
├── surefire-reports/
│   └── TEST-vn.example.coverage.PriceCalculatorTest.xml
├── failsafe-reports/
│   ├── TEST-vn.example.coverage.ReceiptServiceIT.xml
│   └── failsafe-summary.xml
└── site/
    ├── jacoco/
    │   ├── index.html
    │   ├── jacoco.xml
    │   └── jacoco.csv
    ├── jacoco-it/
    │   ├── index.html
    │   ├── jacoco.xml
    │   └── jacoco.csv
    └── jacoco-combined/
        ├── index.html
        ├── jacoco.xml
        └── jacoco.csv
```

These are **representative files**, not every Maven output. Comparison table:

| File | Data Format | Meaning |
| --- | --- | --- |
| `jacoco.exec` | JaCoCo binary | Unit-test execution probes |
| `jacoco-it.exec` | JaCoCo binary | Integration-test probes |
| `jacoco-merged.exec` | JaCoCo binary | Union of unit + IT execution data |
| `surefire-reports/TEST-*.xml` | JUnit-style XML | Surefire test cases, failures, errors, skips |
| `failsafe-reports/TEST-*.xml` | JUnit-style XML | Integration test results |
| `failsafe-summary.xml` | Failsafe XML | Summary evaluated by `failsafe:verify` |
| `site/jacoco/jacoco.xml` | JaCoCo XML | Unit-only coverage counters |
| `site/jacoco-it/jacoco.xml` | JaCoCo XML | IT-only coverage counters |
| `site/jacoco-combined/jacoco.xml` | JaCoCo XML | Combined coverage counters |

**Do not feed JaCoCo XML into a JUnit importer**; they are different XML schemas for different purposes. Conversely, SonarScanner generally requires JaCoCo XML rather than reading binary `*.exec` directly as a coverage report.

### 4.2. Verifying Files Exist and Are Non-Empty

Linux/macOS:

```bash
test -s target/jacoco.exec
test -s target/jacoco-it.exec
test -s target/jacoco-merged.exec
test -s target/site/jacoco/jacoco.xml
test -s target/site/jacoco-it/jacoco.xml
test -s target/site/jacoco-combined/jacoco.xml
```

`test -s` returns only an exit code, printing no stdout on success. Presence and non-zero size are necessary conditions, **not yet proof that coverage contains the right classes or counters**.

Windows PowerShell:

```powershell
$files = @(
    "target\jacoco.exec",
    "target\jacoco-it.exec",
    "target\jacoco-merged.exec",
    "target\site\jacoco\jacoco.xml",
    "target\site\jacoco-it\jacoco.xml",
    "target\site\jacoco-combined\jacoco.xml"
)
foreach ($file in $files) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "Missing coverage file: $file"
    }
    if ((Get-Item -LiteralPath $file).Length -eq 0) {
        throw "Empty coverage file: $file"
    }
}
```

### 4.3. HTML Reports for Developers, XML for Machines

HTML entrypoints:

```text
target/site/jacoco/index.html
target/site/jacoco-it/index.html
target/site/jacoco-combined/index.html
```

Open the combined HTML report and observe `PriceCalculator.band` is uncovered. Adding tests for both `band(99)` and `band(100)` updates several `LINE`/`BRANCH` counters. Also inspect `ReceiptService.writeReceipt`, which is covered by the IT.

JaCoCo XML includes `counter` elements at class, package, and report levels. When aggregating manually, use the **top-level counters** at the XML root instead of summing package + class counters and double-counting.

### 4.4. Running Java `main` Does Not Increase Coverage

After Maven `verify`, run:

```bash
java -cp target/jacoco-quality-lab-1.0.0.jar vn.example.coverage.App
```

Stdout:

```text
total=36;net=33
```

This Java invocation **does not attach the JaCoCo agent**, so it does not append to `jacoco.exec`. That illustrates the difference between normal execution and instrumented execution.

## 5. Enforcing a Quality Gate with `jacoco:check`

The POM execution includes:

```xml
<rules>
    <rule>
        <element>BUNDLE</element>
        <limits>
            <limit>
                <counter>LINE</counter>
                <value>COVEREDRATIO</value>
                <minimum>${coverage.minimum}</minimum>
            </limit>
        </limits>
    </rule>
</rules>
```

Meaning:

- `BUNDLE`: module/bundle scope being checked.
- `LINE`: measures source line coverage.
- `COVEREDRATIO`: ratio of covered lines over total lines computed by JaCoCo.
- `coverage.minimum`: property defaulting to `0.30`.
- `haltOnFailure=true`: `check` fails the build when the threshold is missed.

30% is an **easy-to-observe demo threshold**. Never adopt it as a universal corporate standard. You can add `BRANCH`/`INSTRUCTION`, enforce rules at `CLASS`/`PACKAGE` level, and set thresholds based on module risk.

### 5.1. Negative Test: Proving the Gate Works

```bash
mvn -B -Dcoverage.minimum=1.00 clean verify
```

Because the sample sources contain unexercised code (such as `PriceCalculator.band` and `App.main`), combined LINE coverage is expected to fall below 100%. JaCoCo `check` at `verify` reports a **coverage rule violation**, causing Maven to return a nonzero exit code.

Re-run:

```bash
mvn -B clean verify
```

to revert to `coverage.minimum=0.30` from the POM. When tests, agent, and goals run properly, the lower threshold passes. What matters is **the negative test proving the threshold is enforced**, not merely having an XML report.

### 5.2. Multi-Counter Gate

Example **standalone policy**, not part of the default runnable configuration:

```xml
<rules>
    <rule>
        <element>BUNDLE</element>
        <limits>
            <limit>
                <counter>LINE</counter>
                <value>COVEREDRATIO</value>
                <minimum>0.80</minimum>
            </limit>
            <limit>
                <counter>BRANCH</counter>
                <value>COVEREDRATIO</value>
                <minimum>0.70</minimum>
            </limit>
        </limits>
    </rule>
</rules>
```

If business modules must not drop below 60% coverage in any individual class, you can add a rule with `element=CLASS`. However, `pom`/generated-only modules or pure configuration classes require tailored policies to avoid nonsensical failures.

### 5.3. When Execution Data Is Missing

Warning: **JaCoCo `check`/`report` can skip if the required execution data file does not exist.** A build passing `-DskipTests`/`-DskipITs`, disabling forks, or losing report data can skip threshold evaluation silently.

Therefore a release gate must verify:

- No unauthorized skip flags were passed.
- Surefire/Failsafe test XML exists with expected test counts.
- Raw `.exec` files and XML reports match the target modules/classes.
- `jacoco:check` actually executed and returned a verdict rather than skipping.
- CI treats **missing required data/reports** as an error, never as "0 failures" or "100% coverage."

Do not place `failIfNoTests=true` in every POM module if a module only holds configuration or needs no ITs; scope the policy where tests are genuinely required.


## 6. Why Separate Unit Coverage and IT Coverage When Needed?

When a module has both unit tests and integration tests, two valid designs exist:

- **One shared exec file:** both Surefire and Failsafe attach agents writing to a single `jacoco.exec` with appropriate append settings. Minimal config, producing only an overall report.
- **Two separate files merged afterward:** `prepare-agent` writes `jacoco.exec`; `prepare-agent-integration` writes `jacoco-it.exec`; after ITs, `merge` creates `jacoco-merged.exec`, as in the demo POM.

The second approach lets you inspect **unit-only**, **IT-only**, and **combined** reports. Combined coverage is computed from the **union of covered probes**, not by summing percentages. Code exercised by both unit and integration tests is never counted twice.

### 6.1. `merge` Must Run After Tests

`jacoco:merge` has its own default lifecycle binding in plugin metadata, yet this lesson **explicitly binds it to `post-integration-test`**. If `merge` runs before unit/IT tests, the exec files do not exist yet and merged output will miss data.

In Maven 3, stopping at `mvn integration-test` skips `post-integration-test`/`verify`, so learners will not see the merged report. Use `mvn verify` when running the complete chain.

### 6.2. One Exec File Can Be Missing While `merge` Still Finishes

Merge filesets process whichever files actually exist. If ITs are skipped and `jacoco-it.exec` is missing, the merged file may contain only unit data. Hence **an existing merged file does not prove ITs ran**. Check Failsafe XML, test counts, and IT exec data per quality policy.

### 6.3. How Test Failures Affect Reports

Failsafe defers integration assertion failures until `failsafe:verify`, giving `post-integration-test` a chance to tear down resources and merge data. However, once `failsafe:verify` reports failure, subsequent JaCoCo report/check goals in `verify` **may not run** because Maven stops.

To keep diagnostics available in CI on red builds, configure artifact uploads in an **always/finally** step to collect raw Surefire/Failsafe XML and JaCoCo exec files. If HTML reports are required even when tests fail, use a dedicated conditional reporting step without turning build failure into success.

## 7. JVM Fork and `argLine` Pitfalls

### 7.1. Do Not Set `forkCount=0`

JaCoCo Maven docs warn against using `forkCount=0` or legacy `forkMode=never` in Surefire/Failsafe when the test JVM needs the Java agent. With `forkCount=0`, tests may run without properly receiving the coverage agent.

The demo POM uses:

```xml
<forkCount>1</forkCount>
<reuseForks>true</reuseForks>
```

Not every project must use exactly 1 fork; this simply keeps the lab reproducible. With parallel forks, exec file writes must be safely coordinated so sessions are not lost or corrupted.

### 7.2. `argLine` Being Overwritten

The following configuration accidentally wipes out the `-javaagent` prepared by JaCoCo:

```xml
<!-- INTENTIONALLY WRONG when overwriting all JaCoCo args -->
<configuration>
    <argLine>-Xmx512m</argLine>
</configuration>
```

A better configuration:

```xml
<configuration>
    <argLine>@{argLine} -Xmx512m</argLine>
</configuration>
```

`@{argLine}` is Surefire late property evaluation; it reads the property populated earlier by JaCoCo and appends custom VM arguments. Use the same pattern for Failsafe. If a profile runs Surefire without running JaCoCo `prepare-agent`, an undefined property can cause the JVM to fail with `Could not find or load main class @{argLine}`; inspect the profile and supply an empty default property.

### 7.3. Code Running in Another JVM

An IT may run in the Failsafe test JVM while calling an HTTP service hosted in a container. JaCoCo in the **test JVM** only measures bytecode executed inside the test JVM. To measure production code inside the service process, attach the JaCoCo agent to the service's JVM and collect the file/dump from that process.

For TCP/JMX dumps, restrict interfaces, ports, credentials, and test networks. Never expose an agent TCP server to the public Internet or attach sensitive debug agents to production merely for coverage.

### 7.4. Killed JVMs or Missing Write Permissions

In `file` output mode, the agent typically flushes data when the JVM exits cleanly. If the process is killed abruptly, a container is terminated immediately, the filesystem is read-only, or the session never dumps, the `.exec` file may be absent or incomplete. Inspect test process lifecycles, `target` directory permissions, timeouts, logs, and use controlled dumps where needed.

## 8. Class ID Mismatch and False 0% Coverage

JaCoCo links execution data using **bytecode class identity**. If runtime executes one version of a class while report generation reads class files with different bytes, probes fail to map and the class can show 0% even though tests called its methods.

Symptom: open **Sessions** in the HTML report and notice the class appears with execution data, yet fails to link to the report entry. Fixes:

1. Run `mvn -B clean verify` from the exact same commit.
2. Never mix `.exec` files across branches or separate builds.
3. Verify instrumented services/containers run identical artifact class bytes.
4. Do not recompile or transform classes between testing and reporting.
5. Inspect offline instrumentation, custom classloaders, or bytecode transforms.
6. Check JaCoCo release compatibility with the compiler target.

Source highlighting can also be blank if compiled classes lack debug line info or source paths do not match. Bytecode instruction coverage can still be measured even when line mapping is limited.

## 9. Excludes and Untrustworthy Numbers

JaCoCo has several places to configure excludes:

- `prepare-agent/excludes`: restricts agent instrumentation; use only when truly needed, not by default.
- `report/excludes`: omits classes from report output.
- `check/excludes`: exempts classes from quality rules.
- `report-aggregate`: provides includes/excludes in the aggregate reporting context.
- `sonar.coverage.exclusions`: SonarQube scope; does not alter Maven JaCoCo reports directly.

**Illustrative report configuration snippet** (do not blindly paste into the lab POM):

```xml
<configuration>
    <excludes>
        <exclude>**/generated/**</exclude>
        <exclude>**/*Config.class</exclude>
    </excludes>
</configuration>
```

If a class is excluded from `report` while `check` still counts it, HTML and gate scopes diverge. Keep policies aligned with intent and document rationale. Never exclude critical domain classes just to inflate percentages.

JaCoCo also applies bytecode filters for certain compiler-generated constructs; do not assume a given annotation or method is always filtered across every JaCoCo release. Check actual outputs and release notes.

## 10. Multi-Module: JaCoCo `report-aggregate`

In a Maven reactor containing `core`, `app`, and `coverage-report`, root `<modules>` does not automatically produce a combined HTML/XML report. JaCoCo `report-aggregate` pulls data from **dependencies of the reporting module**.

Scopes in the reporting POM:

| Scope | How JaCoCo `report-aggregate` Uses It |
| --- | --- |
| `compile` / `runtime` / `provided` | Classes, sources, and execution data of the dependency module |
| `test` | Execution data only; useful if an integration-tests module contains only tests |

Example **plugin snippet** placed inside `coverage-report/pom.xml` (meaningful only within a full Maven reactor):

```xml
<plugin>
    <groupId>org.jacoco</groupId>
    <artifactId>jacoco-maven-plugin</artifactId>
    <version>0.8.16</version>
    <executions>
        <execution>
            <id>reactor-aggregate</id>
            <phase>verify</phase>
            <goals>
                <goal>report-aggregate</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

The reporting module needs real dependencies on the code modules to include:

```xml
<dependencies>
    <dependency>
        <groupId>vn.example</groupId>
        <artifactId>core</artifactId>
        <version>1.0.0</version>
    </dependency>
    <dependency>
        <groupId>vn.example</groupId>
        <artifactId>app</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
```

These are **illustrative module coordinates**, not publicly downloadable artifacts. The reporting module builds after the code modules due to the dependency graph. Default outputs are typically:

```text
coverage-report/target/site/jacoco-aggregate/index.html
coverage-report/target/site/jacoco-aggregate/jacoco.xml
```

Never average 80% coverage in module A and 50% in module B to claim 65% if the modules differ in code size. Aggregate ratios must rely on **summed covered/missed counters** across the selected scope.

JaCoCo `report-aggregate` **generates a report** and does not enforce a reactor-wide quality threshold on its own. To enforce an aggregate gate, CI or a quality server must parse the XML report and verify module completeness + thresholds, or pair it with per-module `check` goals.

## 11. CI/CD and SonarQube

A typical workflow:

```text
Checkout -> JDK 17 + Maven 3.9
   |
   +-- mvn -B clean verify
   |     ├─ unit + IT test results
   |     ├─ jacoco.exec + jacoco-it.exec
   |     ├─ merged execution data
   |     ├─ HTML/XML/CSV reports
   |     └─ JaCoCo check quality gate
   |
   +-- publish reports (ALWAYS, even on build failure)
   |
   +-- SonarScanner / quality server (if used)
   |
   +-- merge/deploy only when all required gates PASS
```

### 11.1. Report Paths to Archive

```text
target/surefire-reports/TEST-*.xml
target/failsafe-reports/TEST-*.xml
target/jacoco.exec
target/jacoco-it.exec
target/jacoco-merged.exec
target/site/jacoco/jacoco.xml
target/site/jacoco-it/jacoco.xml
target/site/jacoco-combined/jacoco.xml
target/site/jacoco-combined/index.html
```

In multi-module builds, use `**/target/...` when CI supports globs. If a test fails, Maven may stop before generating every report; raw Surefire/Failsafe XML and `.exec` files should still be uploaded in CI `always`.

### 11.2. SonarQube and XML

SonarScanner typically imports JaCoCo XML via the property:

```properties
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco-combined/jacoco.xml
```

This is a **SonarQube configuration example**, not a Spring application properties file. Scanner must run after XML generation, and paths must match the scanner's working/module base directory. Multi-module repos may need an aggregate XML and adjusted relative paths.

**Uploading coverage does not mean the SonarQube quality gate passed.** The pipeline must configure a server-side quality gate and poll/await the verdict before allowing merge or deployment.

### 11.3. Protecting CI Integrity

- Do not cache `target/jacoco.exec` across commits or branches as shared state.
- Run `clean` in full CI builds to prevent stale `.exec`/XML data.
- Check test suite counts and report presence rather than relying solely on exit code.
- Never use `mvn -fn` as a release gate because it can exit `0` despite errors.
- If using `-pl` to build a subset of modules, label coverage as **partial** and do not compare it against a full-reactor threshold.
- When running Maven `-T` or multiple JVM forks, avoid having multiple processes overwrite a shared `.exec` file unsafely.
- Track exact JaCoCo and JDK/compiler versions; changing toolchains can alter filters and bytecode counters.
- Protect secrets in Maven/Sonar logs; never place tokens or passwords in POMs.

## 12. Diagnostic Table When JaCoCo Misbehaves

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Missing `jacoco.exec` | Agent didn't run, tests skipped, JVM didn't fork, wrong destination | `prepare-agent` logs, Surefire fork, test XML |
| Surefire tests PASS yet coverage is 0% | `argLine` overwrote agent, class ID mismatch | Forked JVM args, Sessions in HTML |
| Report goal skipped | Missing execution data or matching classes | `target` paths, plugin executions |
| Unit coverage exists, IT coverage missing | Failsafe/IT agent unbound or ITs skipped | `failsafe-reports`, `jacoco-it.exec` |
| Combined report lacks IT data | Merge ran too early / IT exec missing | Phase order, filesets, data file size |
| Java test runs against another container | Agent attached only to test JVM | Attach JaCoCo to service JVM |
| HTML lacks source highlighting | Missing debug info or mismatched source paths | Compiler line numbers, report source root |
| Suspiciously high 100% coverage | Report missing classes or overly broad excludes | Class/package inventory, counters |
| `check` doesn't fail on threshold breach | `check` unbound, data missing/skipped, wrong `dataFile` | Logs, report XML, negative CLI test |
| JVM prints `@{argLine}` as main class | Missing late property interpolation | JaCoCo execution, default `argLine` |
| Coverage drops after recompile | Bytecode filters/class IDs changed | Clean build, class version, JaCoCo docs |
| CI lacks reports on failing builds | Artifact upload runs only on success | Upload unconditionally in `finally`/`always` |
| Running `App.main` doesn't grow `.exec` | JVM ran without instrumentation | Run `main` with JaCoCo agent if measurement needed |
| Maven root lacks `jacoco.xml` | Reports sit in each module's `target` | Check child modules or aggregate module |
| Low branch ratio despite high line ratio | True/false paths untested | Inspect branch diamonds and add edge tests |

### 12.1. Ordered Debugging Workflow

1. Run `java -version` and `mvn --version` to verify Java/Maven.
2. Run `mvn -B clean verify` with no skip flags.
3. Inspect `prepare-agent`/`prepare-agent-integration` logs and the actual `argLine` property.
4. Check Surefire/Failsafe `TEST-*.xml` to confirm the expected test methods ran.
5. Verify `jacoco.exec`/`jacoco-it.exec` and `jacoco-merged.exec`.
6. Confirm `target/site/jacoco*/jacoco.xml` exists with expected classes and counters.
7. Open HTML/Sessions to spot any class ID mismatch.
8. Verify `jacoco:check` execution logs actually ran.
9. Run `-Dcoverage.minimum=1.00` as a negative test on the demo project.
10. For code in another JVM, inspect the agent on the actual **runtime process**.
11. Restore coverage policy after testing and archive reports in CI.

## 13. Self-Practice Questions and Answers

**Q1.** Does merely adding a JaCoCo dependency generate a coverage report automatically?

**A:** No. You need the Maven plugin/executions, the agent on the test JVM, and the report goal; a regular dependency does not activate instrumentation.

**Q2.** Is `target/jacoco.exec` the XML file imported by SonarQube?

**A:** No. It is binary execution data. The XML report is typically `target/site/jacoco/jacoco.xml` or the combined path.

**Q3.** Does 100% LINE coverage mean all branches and business logic are correct?

**A:** No. Branch coverage is a separate counter, and correctness requires assertions, edge cases, and requirement-based tests.

**Q4.** An IT calls an API on another server JVM. Does the agent on the Failsafe JVM measure the server's code?

**A:** No. Attach the agent to the JVM running the application code and collect data accordingly.

**Q5.** Why can `forkCount=0` prevent JaCoCo from recording data?

**A:** Surefire/Failsafe do not launch a test JVM with the Java agent command-line flags JaCoCo requires; JaCoCo documentation explicitly warns against this.

**Q6.** How do `jacoco:report` and `jacoco:check` differ?

**A:** `report` generates HTML/XML/CSV reports; `check` evaluates thresholds/rules and can fail the Maven build.

**Q7.** Why bind `merge` to `post-integration-test` in the sample project?

**A:** By then both unit and IT exec files have been written, while `verify` reports and checks have not run yet. Binding `merge` earlier lacks inputs.

**Q8.** If the merged exec exists while ITs were skipped, can you claim full unit+IT coverage?

**A:** No. `merge` may have received only the unit file; check IT reports, test counts, and `jacoco-it.exec`.

**Q9.** Which command verifies the negative coverage gate on the sample project?

**A:** `mvn -B -Dcoverage.minimum=1.00 clean verify`. Since some methods are uncovered by tests, `check` is expected to fail.

**Q10.** If a multi-module root has `<modules>`, does `report-aggregate` automatically discover which modules to include?

**A:** No. JaCoCo `report-aggregate` uses the dependencies and scopes of the reporting module to collect classes, sources, and exec data.

## 14. Lab Completion Checklist

- [ ] Created the full POM and 5 Java source files in the right packages.
- [ ] Ran Maven 3.9.x on Java 17+; `mvn -B clean verify` succeeded.
- [ ] Surefire ran 5 unit tests and Failsafe ran 1 integration test.
- [ ] `jacoco.exec`, `jacoco-it.exec`, and `jacoco-merged.exec` exist and are non-empty.
- [ ] HTML/XML/CSV outputs exist under `target/site/jacoco`, `jacoco-it`, and `jacoco-combined`.
- [ ] Combined HTML shows production classes and `PriceCalculator.band` intentionally uncovered.
- [ ] JaCoCo check rule `BUNDLE/LINE/COVEREDRATIO` executed at `verify`.
- [ ] Negative test `-Dcoverage.minimum=1.00` actually failed the Maven build.
- [ ] Java CLI prints exact stdout `total=36;net=33`.
- [ ] CI guards test counts, XML paths, and report presence, rejecting skipped gates.
- [ ] Avoided mixing execution data from different commits or uninstrumented JVMs.
- [ ] When moving to a reactor, explicitly declared dependencies on the reporting module.

## Official References

- [JaCoCo — Maven Plug-in](https://www.jacoco.org/jacoco/trunk/doc/maven.html)
- [JaCoCo — Coverage Counters](https://www.jacoco.org/jacoco/trunk/doc/counters.html)
- [JaCoCo — prepare-agent](https://www.jacoco.org/jacoco/trunk/doc/prepare-agent-mojo.html)
- [JaCoCo — prepare-agent-integration](https://www.jacoco.org/jacoco/trunk/doc/prepare-agent-integration-mojo.html)
- [JaCoCo — report](https://www.jacoco.org/jacoco/trunk/doc/report-mojo.html)
- [JaCoCo — report-integration](https://www.jacoco.org/jacoco/trunk/doc/report-integration-mojo.html)
- [JaCoCo — merge](https://www.jacoco.org/jacoco/trunk/doc/merge-mojo.html)
- [JaCoCo — check](https://www.jacoco.org/jacoco/trunk/doc/check-mojo.html)
- [JaCoCo — report-aggregate](https://www.jacoco.org/jacoco/trunk/doc/report-aggregate-mojo.html)
- [JaCoCo — Class IDs and matching](https://www.jacoco.org/jacoco/trunk/doc/classids.html)
- [JaCoCo — Official Releases](https://www.jacoco.org/jacoco/index.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/)
