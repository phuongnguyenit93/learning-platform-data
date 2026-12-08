# Retaining Surefire, Failsafe, Quality Reports, and Diagnostic Logs in Maven IDE/CI

## 1. Goal: A Red Build Must Still Preserve Evidence to Fix the Failure

In the **IDE and CI** group, a reliable Maven pipeline must accomplish two things simultaneously:

1. **Evaluate results accurately**: if a unit test, integration test, or quality gate fails, CI must report failure rather than turning green because an upload or reporting command succeeded.
2. **Retain diagnostic evidence**: XML/TXT reports, coverage, static analysis, stack traces, and sufficiently informative logs must remain accessible **even when `mvn verify` fails**.

Reports answer "which test failed, why, and on which commit?", while **Maven's exit code** decides whether merging or deploying may proceed. The two signals do not substitute for one another.

```text
Source + POM + Java 17
        |
        v
    mvn clean verify
        |
        +-- Surefire at test
        |      target/surefire-reports/
        |      TEST-*.xml, *.txt
        |
        +-- Failsafe at integration-test
        |      target/failsafe-reports/
        |      TEST-*.xml, *.txt, failsafe-summary.xml
        |
        +-- Quality plugins
        |      Checkstyle XML, JaCoCo XML/HTML
        |      PMD/SpotBugs reports if enabled
        |
        +-- Maven console / diagnostics
        |      CI job log or controlled log file
        |
        +-- Failsafe verify / quality gates
               SUCCESS or FAILURE
                    |
                    v
          CI saves reports (always)
          Does not mask Maven exit code
          Does not publish secrets
```

**Seeing `target/surefire-reports` does not mean integration tests ran.** Surefire and Failsafe are two distinct plugins with separate default goals and report paths. They also differ from JaCoCo (coverage) and Checkstyle/PMD/SpotBugs (static analysis).

This lesson focuses on Maven **3.9.x**, Java **17**, Maven Surefire/Failsafe **3.5.2**, JUnit Jupiter **5.11.4**, JaCoCo **0.8.13**, and Checkstyle Plugin **3.6.0**. Versions are pinned for illustration, not claimed to be the latest at all times.

## 2. Surefire, Failsafe, Coverage, and Static Analysis Are Distinct

| Component | Purpose | Related goals | Output type |
| --- | --- | --- | --- |
| Maven Surefire Plugin | Runs **unit tests** | `surefire:test`, usually at phase `test` | JUnit-style XML/TXT, test failures |
| Maven Failsafe Plugin | Runs **integration tests**, then checks them | `failsafe:integration-test` and `failsafe:verify` | XML/TXT and summary XML |
| JaCoCo Maven Plugin | Collects test coverage and reports | `jacoco:prepare-agent`, `jacoco:report`, optional `jacoco:check` | XML/HTML/CSV coverage, exec data |
| Maven Checkstyle Plugin | Checks coding style | `checkstyle:checkstyle` report; `checkstyle:check` gate | XML/site report and violations |
| Maven PMD Plugin | Source/AST checks, code duplication | `pmd:pmd`/`pmd:check`, CPD goals | XML/HTML/text depending on goal |
| SpotBugs Maven Plugin | Finds bug patterns in compiled bytecode | `spotbugs:spotbugs`/`spotbugs:check` | XML/HTML depending on config |
| Maven Surefire Report Plugin | Renders HTML from test XML | `surefire-report:report-only`, `failsafe-report-only` | Human-readable HTML |

**Having a report ≠ enabling a gate.** A Checkstyle/PMD report containing violations can still be generated cleanly. To block builds, you need the proper check goal and policy. Likewise, JaCoCo `report` only produces coverage output; blocking low coverage requires `jacoco:check` with rules/thresholds.

### 2.1. Which Phase Should Maven Run Up To?

Abbreviated default lifecycle:

```text
validate -> compile -> test -> package
         -> integration-test -> post-integration-test -> verify
         -> install -> deploy
```

Additional phases exist between these milestones. With the plugins configured in this lesson:

- `mvn test`: runs Surefire; **does not run Failsafe integration tests**.
- `mvn package`: runs unit tests and builds the JAR; **does not run Failsafe integration tests**.
- `mvn integration-test`: Failsafe may execute tests, yet **does not run Failsafe `verify`** or the recommended full `post-integration-test`/verify cycle.
- **`mvn verify`**: runs unit tests, integration tests, and Failsafe's summary verification; this is the recommended command.
- `mvn install` or `mvn deploy`: passes through `verify` before storing/publishing artifacts; ensure required gates actually execute.

**Do not use `mvn integration-test` as the final CI gate.** Per Apache Failsafe docs, the plugin intentionally defers failing the build on integration test failures until `failsafe:verify` so `post-integration-test` cleanup can execute.

## 3. Default Report Files You Must Know

Paths below are relative to the **module directory being built**, assuming `reportsDirectory` or `outputDirectory` has not been customized.

| Tool | Typical path | What to watch |
| --- | --- | --- |
| Surefire | `target/surefire-reports/TEST-*.xml` | Test suites/cases, failures/errors, timings |
| Surefire | `target/surefire-reports/*.txt` | Failure summaries, stack traces |
| Failsafe | `target/failsafe-reports/TEST-*.xml` | Integration test results |
| Failsafe | `target/failsafe-reports/*.txt` | Integration test logs/summaries |
| Failsafe | `target/failsafe-reports/failsafe-summary.xml` | Summary read by `failsafe:verify` |
| Checkstyle | `target/checkstyle-result.xml` | Violations, files/lines/rules when goal/config outputs XML |
| PMD | `target/pmd.xml` | Violations if PMD reporting goal runs with XML output |
| SpotBugs | `target/spotbugsXml.xml` | Bug patterns when XML output is enabled |
| JaCoCo | `target/jacoco.exec` | Binary coverage execution data, **not XML** |
| JaCoCo | `target/site/jacoco/jacoco.xml` | Machine-readable coverage |
| JaCoCo | `target/site/jacoco/index.html` | Human-readable coverage |
| Maven Site | `target/site/` | HTML site/reports, may contain many supporting files |
| CI diagnostic log | e.g., `.ci-diagnostics/maven-verify.log` | Controlled console output capture, not a Maven default |

**Key reminder:** the paths for PMD, SpotBugs, Checkstyle, and JaCoCo are **common paths only when the corresponding plugin/goal runs with matching output configuration**. Never assume a POM with only Surefire/Failsafe automatically generates every quality report.

HTML test reports are also **not generated by Surefire/Failsafe by default just from running tests**. Surefire/Failsafe primarily output XML/TXT; for HTML reports, use the Surefire Report Plugin or a CI report renderer.

### 3.1. Report Filenames Are Not Arbitrary

Example classes:

```java
package dev.course;
class CalculatorTest { /* unit tests */ }
class CalculatorIT { /* integration tests */ }
```

Default report names typically follow:

```text
target/surefire-reports/TEST-dev.course.CalculatorTest.xml
target/surefire-reports/dev.course.CalculatorTest.txt

target/failsafe-reports/TEST-dev.course.CalculatorIT.xml
target/failsafe-reports/dev.course.CalculatorIT.txt
target/failsafe-reports/failsafe-summary.xml
```

Changing `reportNameSuffix`, suite names, or `reportsDirectory` alters paths and names. A test class's report **will not exist** if tests were skipped, failed before test engine startup, crashed the JVM, or the plugin never executed.

### 3.2. In a Multi-Module Reactor

With a root parent and two modules:

```text
project/
├── pom.xml
├── core/target/surefire-reports/
├── core/target/failsafe-reports/
├── app/target/surefire-reports/
└── app/target/failsafe-reports/
```

Do not assume all reports land under a single `root/target`. CI must collect paths from **each module** or use explicit globs like `**/target/surefire-reports/`.

When aggregating reports across modules, preserve **module names/directories** to prevent two files sharing a class name from overwriting each other.

## 4. What Makes a Report Complete and Investigable?

A report is useful when a reader can answer:

- Which **commit/tag, branch, and build ID** produced the Maven build?
- Which exact Maven, JDK, and plugin versions ran?
- Which modules and test classes executed?
- What were the total tests, failures, errors, and skipped counts?
- Was the error an assertion failure, exception, timeout, JVM crash, or plugin/config/repository failure?
- Did integration tests reach **`failsafe:verify`**?
- Are both Surefire/Failsafe XML and text files available to inspect?
- Did quality reports appear because plugins ran, or are they absent because the build halted earlier?
- Do the report files belong to the **current CI run**, or are they leftovers from a prior build?
- Are there any secrets, PII, or private URLs inside stdout, reports, or logs?

When a build goes red due to a test, **having evidence does not turn policy into PASS**. CI must keep the **FAIL** status alongside the reports for debugging—never "turn green" just because an archive uploaded.

## 5. Practice Lab: Java 17, Surefire, Failsafe, JaCoCo, and Checkstyle

The example below is a **standalone Maven project** with 2 unit tests and 2 integration tests. We include two safe test flags to intentionally break either a unit test or an integration test without editing source files:

- `-Dlab.failUT=true`: one unit test intentionally FAILS, causing Surefire to halt the build at `test`.
- `-Dlab.failIT=true`: unit tests PASS, the integration test records a failure; Failsafe `verify` returns `BUILD FAILURE` while retaining XML/TXT/summary files.

Both flags default to `false`. No network calls, real databases, private tokens, or external services are used.

### 5.1. Directory Tree

```text
maven-ci-reports-lab/
├── pom.xml
├── checkstyle.xml
├── .gitignore
└── src/
    ├── main/
    │   └── java/dev/course/
    │       ├── Calculator.java
    │       └── App.java
    └── test/
        └── java/dev/course/
            ├── CalculatorTest.java
            └── CalculatorIT.java
```

Prerequisites: Java 17+, compatible Maven 3.9.x, and access to download plugins/JUnit if not yet cached. All files use UTF-8.

### 5.2. Complete `pom.xml`

Create `maven-ci-reports-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.course</groupId>
    <artifactId>maven-ci-reports-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <lab.failUT>false</lab.failUT>
        <lab.failIT>false</lab.failIT>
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
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <lab.failUT>${lab.failUT}</lab.failUT>
                    </systemPropertyVariables>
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
                <version>0.8.13</version>
                <executions>
                    <execution>
                        <id>coverage-prepare</id>
                        <goals>
                            <goal>prepare-agent</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>coverage-report</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>report</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-checkstyle-plugin</artifactId>
                <version>3.6.0</version>
                <configuration>
                    <configLocation>checkstyle.xml</configLocation>
                    <failOnViolation>true</failOnViolation>
                    <maxAllowedViolations>0</maxAllowedViolations>
                    <logViolationsToConsole>true</logViolationsToConsole>
                </configuration>
                <executions>
                    <execution>
                        <id>code-style-gate</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>check</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <lab.failIT>${lab.failIT}</lab.failIT>
                    </systemPropertyVariables>
                </configuration>
                <executions>
                    <execution>
                        <id>integration-tests</id>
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

**Explanation of key technical choices:**

1. Surefire binds by default to `test` for `packaging=jar`. Test classes matching `*Test.java` are discovered by convention.
2. Failsafe needs **both goals** `integration-test` and `verify`. Failsafe discovers `*IT.java` classes by convention.
3. `lab.failUT` and `lab.failIT` are **non-sensitive simulation flags**, not secrets. The POM passes them into forked JVMs so tests can read them accurately.
4. `failIfNoTests=true` catches misconfigurations where zero tests run instead of falsely reporting green.
5. JaCoCo `prepare-agent` runs early to collect coverage; `report` runs in `verify` after tests.
6. Checkstyle uses a minimal ruleset to demonstrate quality reporting/gating without imposing complex conventions on lab code.
7. In the POM, JaCoCo and Checkstyle appear **before** Failsafe. When goals share the `verify` phase and an integration test FAILS, they can generate reports before `failsafe:verify` fails the build. Always confirm exact execution ordering in the Maven log/effective build plan for your Maven version.
8. Each plugin writes reports under `target/` at its default path rather than exotic locations, making CI collection straightforward.
9. Versions are pinned so newer plugin releases do not unexpectedly alter output/report semantics.

**Limitation:** the lab POM enables only JaCoCo + Checkstyle and does not generate PMD/SpotBugs reports automatically. A dedicated section below explains retaining those reports when real projects configure those plugins.

### 5.3. Minimal `checkstyle.xml`

Create `maven-ci-reports-lab/checkstyle.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <module name="FileTabCharacter"/>
</module>
```

The `FileTabCharacter` rule detects tabs in Java sources; the lab's Java files use spaces, so `checkstyle:check` is expected to PASS. This is an **illustrative ruleset**, not a complete production quality policy.

### 5.4. `Calculator.java`

Create `src/main/java/dev/course/Calculator.java`:

```java
package dev.course;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int left, int right) {
        return left + right;
    }

    public static String format(int number) {
        return "Giá trị: " + number;
    }
}
```

### 5.5. `App.java`

Create `src/main/java/dev/course/App.java`:

```java
package dev.course;

public final class App {
    private App() {
    }

    public static String message() {
        return "APP: " + Calculator.format(Calculator.add(3, 4));
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

**Exact stdout line** of the program:

```text
APP: Giá trị: 7
```

### 5.6. `CalculatorTest.java` — Unit Tests

Create `src/test/java/dev/course/CalculatorTest.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class CalculatorTest {
    @Test
    void addsNumbers() {
        assertEquals(7, Calculator.add(3, 4));
    }

    @Test
    void exposesIntentionalUnitFailureOnlyWhenRequested() {
        boolean fail = Boolean.getBoolean("lab.failUT");
        assertFalse(fail, "Unit-test failure requested for CI lab");
    }
}
```

Surefire runs two tests; by default `lab.failUT=false`, so both PASS.

### 5.7. `CalculatorIT.java` — Integration Tests

Create `src/test/java/dev/course/CalculatorIT.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class CalculatorIT {
    @Test
    void integratesApplicationComponents() {
        assertEquals("APP: Giá trị: 7", App.message());
    }

    @Test
    void exposesIntentionalIntegrationFailureOnlyWhenRequested() {
        boolean fail = Boolean.getBoolean("lab.failIT");
        assertFalse(fail,
                "Integration-test failure requested for CI lab");
    }
}
```

Failsafe detects classes ending in `IT`. Here the test integrates internal classes **without accessing a network or database**; a real project might manage Docker/database lifecycles in `pre/post-integration-test`, which aren't required to learn report retention.

### 5.8. `.gitignore`

Create `.gitignore`:

```gitignore
target/
.ci-diagnostics/
*.log
```

Reports can be stored in **CI artifact storage with retention**, while `target/` must never be committed to Git. `*.log` is a lab suggestion; real projects should review patterns to avoid ignoring tracked log fixtures.

## 6. Running the Happy Path and Verifying Each Report Type

Inside `maven-ci-reports-lab`:

```bash
mvn -version
mvn -B -ntp clean verify
java -cp target/classes dev.course.App
```

When Maven/JDK/dependencies are valid, signs to verify include:

```text
maven-surefire-plugin:3.5.2:test
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0

maven-failsafe-plugin:3.5.2:integration-test
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0

maven-failsafe-plugin:3.5.2:verify
BUILD SUCCESS
```

**These are representative lines for comparison**, not an exact full log (prefixes, execution IDs, and log ordering vary). The lab's test count is **2 unit + 2 integration = 4**.

The application prints exactly:

```text
APP: Giá trị: 7
```

Inside `target/`, once the goals complete, you should see:

```text
target/
├── surefire-reports/
│   ├── TEST-dev.course.CalculatorTest.xml
│   └── dev.course.CalculatorTest.txt
├── failsafe-reports/
│   ├── TEST-dev.course.CalculatorIT.xml
│   ├── dev.course.CalculatorIT.txt
│   └── failsafe-summary.xml
├── checkstyle-result.xml
├── jacoco.exec
├── site/
│   └── jacoco/
│       ├── index.html
│       └── jacoco.xml
└── maven-ci-reports-lab-1.0.0-SNAPSHOT.jar
```

This listing is **abbreviated**, as plugins produce additional files. Exact paths depend on plugin configs/versions; verify with actual filesystem listings.

On Bash/zsh:

```bash
find target/surefire-reports target/failsafe-reports -type f
find target/site/jacoco -type f
```

On Windows PowerShell:

```powershell
Get-ChildItem target\surefire-reports -File
Get-ChildItem target\failsafe-reports -File
Get-ChildItem target\site\jacoco -Recurse -File
```

Do not run `java -jar target/maven-ci-reports-lab-1.0.0-SNAPSHOT.jar` unless a `Main-Class` manifest entry is configured. The lab POM produces a plain JAR; run `java -cp target/classes dev.course.App` as shown.

## 7. What Happens When a Unit Test Fails?

Run **only in the lab project**:

```bash
mvn -B -ntp -Dlab.failUT=true clean verify
```

This flag intentionally makes `exposesIntentionalUnitFailureOnlyWhenRequested` FAIL. Expected behavior:

1. Java main and test sources compile cleanly.
2. Surefire runs 2 unit tests: one PASSES, one FAILS.
3. XML/TXT files under `target/surefire-reports/` are generated.
4. Maven returns **`BUILD FAILURE`** at `test` (Surefire) before reaching `integration-test`/`verify`.
5. Consequently, **Failsafe/JaCoCo reports at `verify` do not exist** for this run.

Abbreviated signs:

```text
Tests run: 2, Failures: 1, Errors: 0, Skipped: 0
maven-surefire-plugin:3.5.2:test
BUILD FAILURE
```

**Never report "integration tests PASSED" when Failsafe didn't run.** That state is `NOT RUN`, not zero errors. Nor should you cite a leftover Failsafe XML from an earlier build; `clean` wiped `target/` before running.

Inspect:

```bash
cat target/surefire-reports/dev.course.CalculatorTest.txt
```

Or in PowerShell:

```powershell
Get-Content target\surefire-reports\dev.course.CalculatorTest.txt
```

Inspect in a private environment if reports contain internal data. Never copy raw production reports without reviewing for secrets.

## 8. What Happens When an Integration Test Fails?

Run:

```bash
mvn -B -ntp -Dlab.failIT=true clean verify
```

Expected behavior:

1. Surefire runs 2 unit tests and PASSES.
2. Maven packages the JAR during `package`.
3. Failsafe `integration-test` runs 2 integration tests, one FAILS; the plugin writes `TEST-*.xml`/`*.txt` and `failsafe-summary.xml`.
4. Maven proceeds through subsequent phases to `verify`; depending on configuration and plugin order, JaCoCo `report` and Checkstyle `check` have a chance to run at `verify`.
5. Failsafe `verify` reads the summary and returns **`BUILD FAILURE`** due to the IT failure.

Abbreviated signs:

```text
Surefire: Tests run: 2, Failures: 0
Failsafe: Tests run: 2, Failures: 1
maven-failsafe-plugin:3.5.2:verify
BUILD FAILURE
```

Pay close attention to:

```text
target/failsafe-reports/TEST-dev.course.CalculatorIT.xml
target/failsafe-reports/dev.course.CalculatorIT.txt
target/failsafe-reports/failsafe-summary.xml
```

**Unlike Surefire:** Failsafe is designed not to fail the build immediately during `integration-test` so `post-integration-test`/cleanup can run. The failure is evaluated at `failsafe:verify`. If CI runs `mvn integration-test` and stops there, the pipeline can go falsely green despite a FAILING integration test.

### 8.1. Do Not Suppress Failures with `maven.test.failure.ignore`

Flags like `-Dmaven.test.failure.ignore=true` keep the build from failing on test failures, yet **do not fix tests**. A CI gate requiring tests to PASS must never enable this flag just to force later reports to generate.

To retain reports on build failure, use **CI conditional upload**, not Maven failure-ignoring flags. Distinguish:
- `-DskipTests`: skips running tests; may leave reports uncreated.
- `-Dmaven.test.skip=true`: may skip both test compilation and execution depending on plugin behavior.
- `-DskipITs=true`: skips Failsafe integration tests.
- `maven.test.failure.ignore`: not a retention mechanism; alters the build outcome's meaning.

### 8.2. Restoring the Happy Path

After running negative tests, re-run:

```bash
mvn -B -ntp clean verify
```

The default POM properties `lab.failUT=false` and `lab.failIT=false` let all 4 tests PASS again. No source edits or commits are needed.

## 9. What Information Does an XML Report Contain?

JUnit-style XML follows this conceptual structure (**illustrative**, not verbatim Surefire output):

```xml
<testsuite name="dev.course.CalculatorTest"
           tests="2" errors="0" failures="1" skipped="0">
    <testcase classname="dev.course.CalculatorTest"
              name="exposesIntentionalUnitFailureOnlyWhenRequested">
        <failure message="Unit-test failure requested for CI lab">
            ... stack trace recorded by tool ...
        </failure>
    </testcase>
</testsuite>
```

Real XML files also include attributes, durations, properties, `system-out`/`system-err`, and other fields depending on plugin/provider version. **Do not treat this illustrative XML as a full schema.**

Key fields for CI parsers:

- `tests`: total tests counted.
- `failures`: assertion failures.
- `errors`: unhandled exceptions or test harness errors per provider.
- `skipped`: tests not executed.
- `testcase`: test method/class name and duration.
- `failure`/`error`: message and stack trace for diagnosis.
- `system-out`/`system-err`: captured output, potentially sensitive.

**Do not merely count XML files.** One suite can hold multiple test cases, and a single class can run parameterized tests. Parsers must read testsuite/testcase structures rather than assuming 1 XML = 1 test.

### 9.1. `failsafe-summary.xml` Has Its Own Role

`failsafe-summary.xml` stores the aggregated status read by `failsafe:verify`. It neither replaces detailed `TEST-*.xml` files nor follows the standard JUnit XML schema expected by most CI test-report adapters.

To display test cases in CI, feed `TEST-*.xml`; keep `failsafe-summary.xml` for diagnostics and verifying Failsafe execution.

## 10. Saving Maven Logs While Preserving Failure Exit Codes

A very common Bash/CI bug:

```bash
# Unsafe: shell pipeline may return tee's exit code
mvn clean verify 2>&1 | tee maven.log
```

Without proper pipeline status handling, `tee` succeeding can make the shell/CI report success even when Maven exited non-zero.

### 10.1. Bash/zsh on Linux/macOS

In the lab project, save logs **outside `target/`** because `mvn clean` wipes `target/`:

```bash
mkdir -p .ci-diagnostics
set -o pipefail
mvn -B -ntp clean verify 2>&1 | tee .ci-diagnostics/maven-verify.log
```

`set -o pipefail` makes the pipeline return Maven's failing status rather than `tee`'s zero status. Strict CI scripts may add `set -e`; verify how the shell handles control flow so the report-upload step still runs via an independent CI condition.

**Never write logs to `target/maven.log` before calling `mvn clean`**: the Maven Clean Plugin can delete that directory/file mid-run, losing the log.

To save logs locally without terminal output:

```bash
mvn -B -ntp clean verify > .ci-diagnostics/maven-verify.log 2>&1
```

This redirects output strictly to the file. Create `.ci-diagnostics` beforehand. In CI, `tee` with `pipefail` is easier to follow since you get both live console output and the retained file.

### 10.2. Windows PowerShell

In PowerShell, a direct approach is:

```powershell
New-Item -ItemType Directory -Force .ci-diagnostics |
    Out-Null

mvn -B -ntp clean verify *> .ci-diagnostics\maven-verify.log
$mavenExitCode = $LASTEXITCODE

Write-Host "Maven exit code: $mavenExitCode"
if ($mavenExitCode -ne 0) {
    exit $mavenExitCode
}
```

This uses PowerShell redirection to capture output while **preserving Maven's exit code**. Native process stream and redirection behavior can vary between Windows PowerShell 5.1 and PowerShell 7; verify in your target CI environment.

**Security note:** generated logs can contain internal URLs, system properties, stack traces, or sensitive details. Never automatically publish raw logs to public artifacts, especially when Maven ran with credentials.

## 11. CI: Uploading Reports Even When Maven FAILS

**GitHub Actions** example using the secret-free, private-repo-free lab project. Artifact action majors are pinned for readability; in production, pin actions to commit SHAs per supply-chain policy.

Create `.github/workflows/maven-reports.yml`:

```yaml
name: Maven test and quality reports

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven

      - name: Build, test and retain local diagnostic log
        shell: bash
        run: |
          mkdir -p .ci-diagnostics
          set -o pipefail
          mvn -B -ntp clean verify 2>&1 | tee .ci-diagnostics/maven-verify.log

      - name: Upload Maven test and quality reports
        if: ${{ always() }}
        uses: actions/upload-artifact@v7
        with:
          name: maven-reports-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            target/surefire-reports/
            target/failsafe-reports/
            target/checkstyle-result.xml
            target/site/jacoco/
          if-no-files-found: warn
          retention-days: 7

      # Only use raw log artifact in a lab WITHOUT secrets.
      - name: Upload lab-only diagnostic log
        if: ${{ always() }}
        uses: actions/upload-artifact@v7
        with:
          name: maven-lab-log-${{ github.run_id }}-${{ github.run_attempt }}
          path: .ci-diagnostics/maven-verify.log
          if-no-files-found: warn
          retention-days: 3
```

**Four key details:**

1. **`if: ${{ always() }}`**: the upload step is evaluated even when the Maven step fails; if the workflow failed before generating reports, `if-no-files-found: warn` warns gracefully.
2. **`set -o pipefail`**: Maven failure still fails the job, even though `tee` and upload steps succeed.
3. **`path` lists only needed report directories/files**, never uploading all of `target/` (which may contain binaries, dumps, or secrets) or the whole workspace.
4. **`retention-days`** bounds how long artifacts are kept; actual values must comply with GitHub organization/repository limits and policies.

This is a **learning template** with no release secrets. In **production**, **remove the `Upload lab-only diagnostic log` step** or replace it with a policy-approved redaction and access-controlled archival flow. Never upload raw `-X` logs or private credentials into artifacts.

### 11.1. Why Shouldn't `if-no-files-found` Mask the Root Failure?

When compilation fails before Surefire, **zero test XMLs may exist**. `if-no-files-found: warn` signals the missing reports, while the original Maven error stays visible in the CI build step with a non-zero exit code.

If organizational policy requires reports once test goals run, enforce presence **at the right stage** via a separate verification step. Never require Failsafe reports on every run when a build already aborted at `compile`.

### 11.2. Never Make Maven "Falsely Green" Just to Save Artifacts

Wrong snippet:

```bash
# ANTI-PATTERN: masking test/quality failures
mvn clean verify || true
```

Also potentially wrong:

```bash
# ANTI-PATTERN without pipefail in Bash
mvn clean verify | tee maven.log
```

Both can hide Maven failures from CI.

**Goal:** the build step stays FAILED while the evidence-collection step still executes. Those two states are completely compatible.

### 11.3. Uploading an Artifact Is Not Rendering JUnit Results in CI

`actions/upload-artifact` saves files into a downloadable archive for authorized users. It **does not automatically parse JUnit XML into test-case annotations in the Checks UI**.

For a test-result dashboard, use a CI-native test publisher or an appropriate JUnit XML adapter/action. When adding an adapter:

- Feed only compatible `TEST-*.xml` files—never pass `failsafe-summary.xml` as a JUnit testcase report.
- Preserve the build/test exit status.
- Control access to published reports.
- In multi-module builds, preserve module-differentiated paths to avoid collisions.

## 12. Multi-Module CI: Choosing Globs Without Overwriting Files

Maven reactor example:

```text
parent/
├── pom.xml
├── data/
│   └── target/surefire-reports/
├── api/
│   └── target/surefire-reports/
└── application/
    └── target/failsafe-reports/
```

In the root CI job, you can use:

```yaml
- name: Upload reports from all modules
  if: ${{ always() }}
  uses: actions/upload-artifact@v7
  with:
    name: reactor-reports-${{ github.run_id }}
    path: |
      **/target/surefire-reports/
      **/target/failsafe-reports/
      **/target/checkstyle-result.xml
      **/target/site/jacoco/
    if-no-files-found: warn
    retention-days: 7
```

**Caution:** globs, relative paths, and archive folder structures depend on the action version; verify the produced archive. If an aggregator/CI framework flattens filenames, two modules both having `TEST-dev.course.CommonTest.xml` can collide. Preserve per-module directories or assign distinct artifact names per module.

With `mvn -pl :app -am verify`, only selected modules join the reactor. Reports for unselected modules will not exist. If policy requires the whole project, run the full reactor or jobs covering the full scope.

### 12.1. Distinguishing Test Failures from Skipped Modules

A reactor may halt on module A due to a test failure, leaving module B `SKIPPED` with no report directories generated. When summarizing CI status:

- Module A: FAIL, has Surefire XML.
- Module B: NOT RUN, no reports.
- Never grade B as PASS merely because it has no failure report.

If you want unaffected modules to continue and collect more failures, consider reactor options like `-fae` (fail at end), while understanding the dependency graph and preserving a non-zero final exit status. Never switch casually away from fail-fast when side-effecting deployment goals exist.

## 13. Checkstyle and PMD Reports: Findings vs. Gate Results

Static analysis reports answer "which issue is in which file/line?", while gates decide whether to block the build.

### 13.1. Checkstyle

With the lab POM, `checkstyle:check` runs in `verify` and typically creates:

```text
target/checkstyle-result.xml
```

If coding style fails, the gate FAILS and the XML helps diagnose violations. Upload the report when helpful, without treating the report's presence as a passing gate.

To generate a standalone HTML report, run the reporting goal:

```bash
mvn org.apache.maven.plugins:maven-checkstyle-plugin:3.6.0:checkstyle
```

The plugin can produce HTML/site output per configuration; **do not guess the exact HTML path from the goal name** without checking `outputDirectory`/site settings. Production projects typically use Maven Site Plugin for report pages.

### 13.2. PMD

The PMD Plugin provides `pmd:pmd` for reporting and `pmd:check` for policy gating. Example reporting goal:

```bash
mvn org.apache.maven.plugins:maven-pmd-plugin:3.28.0:pmd
```

With common XML configuration, the file:

```text
target/pmd.xml
```

may be produced. However, **the lab POM does not configure PMD**, so this file only exists if you explicitly invoke the goal or add the plugin; never treat PMD's path as created automatically on every `mvn verify`.

CI upload paths can be extended:

```yaml
path: |
  target/surefire-reports/
  target/failsafe-reports/
  target/checkstyle-result.xml
  target/pmd.xml
```

Only add `target/pmd.xml` if the job actually runs PMD, and verify the plugin output version/config.

### 13.3. Keep Secrets Out of XML Reports

Static reports can contain source paths, code snippets, internal repository names, or configuration data depending on plugins and rulesets. Never automatically publish all reports publicly "for transparency." Apply the same protection policy as for logs and test XMLs.

## 14. SpotBugs: Requires Compiled Classes and Matching Output Config

SpotBugs analyzes Java bytecode and runs after compilation. Common goals:

- `spotbugs:spotbugs`: analyzes and emits output, usually XML when configured.
- `spotbugs:check`: evaluates bug instances and can fail builds per policy.

Common report path:

```text
target/spotbugsXml.xml
```

However, verify **plugin version, `xmlOutput`, `xmlOutputFilename`, and `outputDirectory`**. Never assume SpotBugs always produces that file if you only ran `mvn test` or the plugin isn't configured.

**Reference-only** SpotBugs snippet running after compile (do not add to the lab POM without checking codebase compatibility):

```xml
<plugin>
    <groupId>com.github.spotbugs</groupId>
    <artifactId>spotbugs-maven-plugin</artifactId>
    <version>4.10.4.1</version>
    <configuration>
        <xmlOutput>true</xmlOutput>
    </configuration>
    <executions>
        <execution>
            <id>spotbugs-report</id>
            <phase>verify</phase>
            <goals>
                <goal>spotbugs</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

The `spotbugs` goal analyzes and reports; **it does not enforce a gate**. To fail builds, add `spotbugs:check` and an appropriate policy in a separate configuration review.

## 15. JaCoCo: Coverage Reports vs. Execution Data vs. Coverage Gates

JaCoCo outputs that are easy to confuse:

| File/goal | Role |
| --- | --- |
| `target/jacoco.exec` | **Binary data** recording coverage during test JVM execution; not XML or HTML |
| `jacoco:report` | Generates HTML/XML/CSV from exec data + classes/sources |
| `target/site/jacoco/index.html` | Human-readable HTML page |
| `target/site/jacoco/jacoco.xml` | XML for CI/coverage adapters |
| `jacoco:check` | Threshold gate failing builds, not merely generating a report |

In the lab POM, JaCoCo `prepare-agent` configures the Java agent before tests; Surefire and Failsafe inherit the agent configuration unless overridden. JaCoCo `report` runs in `verify` after tests finish.

**Never call `jacoco:report` a "coverage gate"**: it succeeds even with very low coverage. If policy requires ≥80%, configure `jacoco:check` with real rules/limits and test a negative case.

### 15.1. When Coverage Files Are Missing

Common causes:

- Tests were skipped, yielding no agent data.
- Surefire/Failsafe `argLine` was overridden, dropping JaCoCo's `-javaagent`.
- Fork/debug settings prevented the agent from attaching as expected.
- Maven stopped at `test` due to a Surefire failure before reaching JaCoCo `report` in `verify`.
- The plugin execution wasn't bound to the right lifecycle phase.
- A multi-module project built only a subset of modules.

**Never fill gaps by guessing 0% or 100% coverage.** Report `NOT GENERATED` along with the reason and phase.

## 16. Retaining Reports While Maintaining Security Controls

**Reports and logs can expose secrets**, even when intended purely for debugging:

- Surefire/Failsafe can capture `system-out`/`system-err`, assertion expected/actual values, and exception stack traces.
- HTTP integration tests can print authorization headers, query tokens, cookies, or private URLs.
- Maven `-X` can reveal plugin configs, system properties, and infrastructure details.
- Static analyzers and SBOMs can expose internal artifact coordinates and source paths.
- Screenshots, Java heap dumps, and test attachments can contain personal data.
- An archived `.ci-diagnostics/maven-verify.log` can persist for days and be downloadable by many users.

**Apply minimum safeguards:**

1. Keep tests and plugins from **printing credentials at the source**.
2. Never pass tokens via `-Dpassword=...`, POMs, or plaintext.
3. Have Maven servers read credentials from user/CI settings and trusted secret stores; never supply them to untrusted PRs.
4. Use minimal retention periods and strict access controls on CI artifact storage.
5. Never upload entire workspaces, `~/.m2/settings.xml`, `.env`, `target/`, or raw `-X` logs.
6. Before sharing reports, review for tokens, private URLs, stack traces, test payloads, and viewer permissions.
7. CI log masking is not guaranteed to hide Base64-encoded, URL-encoded, or split tokens.
8. If a secret leaks, **revoke/rotate it first**, then audit logs/artifacts/CI downloads and delete or restrict access per incident policy.

**Test reports from a FAILED build must still be retained, without becoming public by default.**

## 17. When Do You Need an HTML Test Report?

Surefire and Failsafe emit machine-readable XML/TXT; sometimes people want HTML to browse locally.

Maven Surefire Report Plugin provides:
- `surefire-report:report-only`: generates HTML from Surefire XML **without re-running tests**.
- `surefire-report:failsafe-report-only`: generates HTML from Failsafe XML where supported.
- `surefire-report:report`: generates reports with its own lifecycle/reporting behavior.

After tests have run, to render solely from existing XMLs:

```bash
mvn org.apache.maven.plugins:maven-surefire-report-plugin:3.5.2:report-only
mvn org.apache.maven.plugins:maven-surefire-report-plugin:3.5.2:failsafe-report-only
```

These commands may require Maven Site/Doxia dependencies and compatible plugin environments. **Do not run `mvn clean` before rendering** unless reports under `target/` were archived elsewhere, as it deletes the input XMLs.

The HTML site output path also depends on reporting/site settings. When CI needs PR test annotations, a direct **JUnit XML adapter** is usually better than HTML.

## 18. A Retention Strategy Tiered by Value and Sensitivity

| Artifact type | When to keep | Suggested retention / access |
| --- | --- | --- |
| Surefire XML | Every build running unit tests, especially FAILED | Short-to-medium; team/CI access |
| Failsafe XML + summary | Every build running integration tests, especially FAILED | Short-to-medium; restrict test payloads |
| JaCoCo XML/HTML | Builds with coverage analysis | Per quality and dashboard policy |
| Checkstyle/PMD/SpotBugs XML | Builds with static analysis | Per quality/security policy |
| Raw Maven console log | When debugging, reviewed for sensitive data | Short retention, restricted access |
| Maven `-X` debug log | Only when truly needed in private environments | **Very short, never public** |
| Test screenshots/videos | UI/e2e failures, sufficient evidence | Restricted access and size limits |
| Heap/core dumps | Only for approved special incidents | High sensitivity; never in default artifacts |
| Maven settings/credentials | **Never upload as reports** | Always in secret store, never in CI artifacts |

No single retention day count fits every organization. The example workflow uses `7` days for reports and `3` days for lab logs; adjust these per policy, sensitivity, compliance, and platform limits.

**Never purge reports too early when pipelines need failure diagnostics, nor retain raw logs with private data indefinitely.**

## 19. Troubleshooting Common Scenarios

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `mvn test` PASSES yet no Failsafe reports | Never reached `integration-test`/`verify` | Run `mvn verify` |
| Failsafe XML shows test FAIL yet command green | Ran `integration-test`, skipped `verify` | Run full `verify` |
| Surefire XML has failure, CI lacks logs | Upload step ran only on success | Use `if: always()` |
| CI reports PASS despite Maven test FAIL | Used `|| true` or `tee` without `pipefail` | Preserve Maven exit code |
| No XML when compilation FAILS | Never reached test phase | Never mark tests as PASS |
| JUnit XML lacks test cases when skipped | `skipTests` or naming config | Check skips and plugin logs |
| Reports exist in local IDE, missing on CI | IDE runner differs from Maven CLI | Run Maven goals in IDE and CI |
| Surefire also runs integration tests | Naming/includes misconfigured | Separate `*Test` and `*IT`, inspect includes |
| Failsafe ignores `CalculatorIT` | Missing plugin execution or bad discovery | Bind `integration-test` + `verify` |
| Failsafe `verify` misses failure | Summary missing or `verify` skipped | Check `failsafe-summary.xml` and logs |
| XML exists yet no HTML | HTML needs reporting plugin/CI renderer | Use Surefire Report Plugin |
| Coverage XML empty or missing | JaCoCo agent/report never ran | Check execution, `argLine`, skips |
| Checkstyle report missing | Plugin goal didn't run or output path changed | Inspect effective POM and logs |
| PMD/SpotBugs report path mismatch | Different plugin version/output config | Check `outputFile`/`outputDirectory` |
| Reports overwritten in reactor | Flattened paths or duplicate class names | Preserve module/directory names |
| CI archive empty | Wrong glob, different CWD, early abort | Inspect paths and `if-no-files-found` |
| Only totals remain, no stack traces | Saved summary only, omitted XML/TXT | Keep all necessary report files |
| Artifact upload succeeds yet job is red | **Correct behavior** when Maven FAILS | Fix root failure, never force green |
| Test failure report contains token | Test/HTTP logging printed secret | Revoke/rotate, restrict report access |
| `mvn clean` wiped log/reports | Wrote log inside `target` or cleaned after test | Keep logs outside `target`, archive early |
| `mvn -pl` produced only partial module reports | Unselected modules were not built | Check reactor selection |
| XML parsing fails in CI dashboard | Incompatible summary vs. report or corrupt file | Feed `TEST-*.xml` only, validate schema |
| HTML artifact too large | Uploaded all of `target/site` or binaries | Select only needed folders, short retention |
| Cannot tell which build run produced XML | Artifact name lacks run ID/attempt | Attach build ID/commit metadata |

When debugging, inspect **which goal actually ran**, then **when the failure occurred**, then **the file path**, and only then **the CI upload condition**. Never start by wiping caches or escalating permissions for the entire pipeline.

## 20. IDE and Maven: Where Are Reports Created?

IntelliJ IDEA, Eclipse/Buildship, and other IDEs can execute JUnit via their **own IDE test runner**. The IDE shows test results in its UI, yet **Surefire/Failsafe XMLs may not exist** because Maven plugins were never invoked.

To align local runs with CI:

1. Select the same JDK as CI (Java 17 in the lab).
2. Run the Maven `clean verify` goal from the Maven tool window or terminal.
3. Verify Maven profiles and system properties match CI.
4. Inspect `target/surefire-reports`, `target/failsafe-reports`, and quality report paths.
5. When using the IDE test runner, treat its results strictly as **IDE runner results**, not proof that Failsafe `verify` passed.
6. Avoid accidentally leaving `-DskipTests` enabled in a local/CI profile.

**Maven Wrapper** (`./mvnw` or `mvnw.cmd` when configured) standardizes the Maven distribution version. While it doesn't automatically pin JDK/compiler/plugin outputs, it is a key pillar of reproducible CI.

## 21. Checklist for CI Administrators

- [ ] Maven, JDK, and plugin versions are verified.
- [ ] Surefire runs unit tests and writes XML/TXT to `target/surefire-reports`.
- [ ] Failsafe binds both `integration-test` and `verify`.
- [ ] Integration tests use proper naming/selection and aren't skipped.
- [ ] Surefire/Failsafe fail rather than going green if zero tests are found (where tests are required).
- [ ] Checkstyle/PMD/SpotBugs reports are only expected when those plugins actually execute.
- [ ] JaCoCo agent/report and optional coverage gates are properly configured.
- [ ] Maven CI runs through `verify`, never stopping at `integration-test`.
- [ ] Negative tests for Surefire and Failsafe genuinely produce non-zero Maven exit codes.
- [ ] Logs piped through `tee` preserve failures via `pipefail`.
- [ ] Diagnostic logs are kept outside `target` before `clean`.
- [ ] Report uploads handle failures gracefully without forcing Maven's exit code to 0.
- [ ] Paths/globs preserve module hierarchy rather than overwriting or flattening.
- [ ] Artifact names include run ID/attempt where helpful.
- [ ] Artifact retention, compression, and download permissions are reviewed.
- [ ] Test-report adapters consume Surefire/Failsafe `TEST-*.xml`, never confusing summary XMLs.
- [ ] HTML reports are rendered only when needed, without deleting input XMLs beforehand.
- [ ] Entire workspaces, sources, or `target/` are never uploaded blindly out of convenience.
- [ ] Secret scanning/review covers test stdout/stderr, reports, and diagnostic logs.
- [ ] Raw `-X` logs from credentialed builds are never automatically uploaded.
- [ ] `install`/`deploy` never run after `verify` FAILS.
- [ ] Verified that a FAILED pipeline's reports remain accessible after the job ends.

## 22. Comprehension Exercises

1. Compare the responsibilities of Surefire and Failsafe, naming their default report directories.
2. Explain why `mvn integration-test` is unsuitable as a final required CI gate.
3. How does Surefire discover a class named `CalculatorTest`?
4. How does Failsafe discover a class named `CalculatorIT`?
5. Write the XML and TXT report paths for `CalculatorIT` in the lab.
6. Which step uses `failsafe-summary.xml`, and why doesn't it replace `TEST-*.xml`?
7. Build the complete Java 17 project from the POM and source files and run `mvn clean verify`.
8. Confirm 2 unit tests + 2 integration tests PASS and stdout is `APP: Giá trị: 7`.
9. Run `-Dlab.failUT=true`; explain why Failsafe reports may not exist yet.
10. Run `-Dlab.failIT=true`; distinguish the test result at `integration-test` from the failure at `verify`.
11. Why is `maven.test.failure.ignore` not a proper solution for retaining reports?
12. In Bash, what risk does `mvn ... | tee file.log` pose without `pipefail`?
13. Why shouldn't diagnostic logs be written to `target/` before `mvn clean`?
14. Fix a CI workflow to upload reports even when `mvn verify` fails.
15. Why doesn't `actions/upload-artifact` automatically create a JUnit test annotations dashboard?
16. Distinguish Checkstyle `checkstyle:check` from `checkstyle:checkstyle`.
17. Why isn't JaCoCo `jacoco.exec` a coverage XML file?
18. When `jacoco:report` reports 20% coverage, does the build fail automatically on low coverage?
19. How must a multi-module reporter preserve module identity?
20. Why can't a module marked `SKIPPED` in a reactor be recorded as PASS?
21. If Surefire XML contains an `Authorization` header, what must you do before sharing?
22. Why should report retention align with sensitivity and policy rather than infinite storage?
23. When running tests via the IDE runner, are Surefire reports guaranteed to be created?
24. If SpotBugs outputs JSON/HTML instead of XML, must CI upload paths change?
25. Design a pipeline that both retains full failure evidence and keeps failing jobs red.
26. When a job fails before `test` on dependency resolution, how should test status be reported?
27. Can a report-only goal find violations yet still finish with `BUILD SUCCESS`?
28. Distinguish artifact upload success from artifact compilation/test success.
29. List the key fields to parse from JUnit XML.
30. Why should `mvn -X` never be enabled by default to archive raw logs containing real tokens?

## 23. Summary

**Surefire**, **Failsafe**, **quality plugins**, and **Maven diagnostics** produce distinct pieces of evidence within a single build:

- `target/surefire-reports/` records **unit tests**.
- `target/failsafe-reports/` records **integration tests** and `failsafe-summary.xml` for **`verify`**.
- Checkstyle/PMD/SpotBugs record source/bytecode findings when enabled; JaCoCo records coverage when the agent runs during tests.
- Maven logs pinpoint compile/plugin/dependency/repository errors before test XMLs exist.
- CI must **preserve Maven's exact exit code**, retain reports even when builds FAIL, and manage retention and security.

The Java 17 lab project runs **4 tests (2 Surefire + 2 Failsafe)** and prints:

```text
APP: Giá trị: 7
```

The same POM demonstrates Surefire failure (`-Dlab.failUT=true`) and Failsafe verification failure (`-Dlab.failIT=true`). This tests that **reports genuinely exist and CI does not mask failures**, rather than merely reading plugin names in a POM.

**A good pipeline can be FAILED on quality while SUCCEEDING at preserving diagnostic evidence. Never turn a failed build into a success simply because the report upload step succeeded.**

## 24. Official References

- [Apache Maven Surefire Plugin — Introduction](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven Surefire Plugin — surefire:test](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Apache Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Apache Maven Failsafe Plugin — failsafe:integration-test](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html)
- [Apache Maven Failsafe Plugin — failsafe:verify](https://maven.apache.org/surefire/maven-failsafe-plugin/verify-mojo.html)
- [Apache Maven Surefire Report Plugin](https://maven.apache.org/surefire/maven-surefire-report-plugin/)
- [Apache Maven Checkstyle Plugin — checkstyle:check](https://maven.apache.org/plugins/maven-checkstyle-plugin/check-mojo.html)
- [Apache Maven Checkstyle Plugin — checkstyle:checkstyle](https://maven.apache.org/plugins/maven-checkstyle-plugin/checkstyle-mojo.html)
- [Apache Maven PMD Plugin — pmd:pmd](https://maven.apache.org/plugins/maven-pmd-plugin/pmd-mojo.html)
- [SpotBugs Maven Plugin](https://spotbugs.github.io/spotbugs-maven-plugin/)
- [JaCoCo Maven Plugin — jacoco:report](https://www.jacoco.org/jacoco/trunk/doc/report-mojo.html)
- [JaCoCo Maven Plugin — jacoco:check](https://www.jacoco.org/jacoco/trunk/doc/check-mojo.html)
- [GitHub Actions — upload-artifact usage and retention](https://github.com/actions/upload-artifact)
- [GitHub Docs — Store and Share Data with Workflow Artifacts](https://docs.github.com/en/actions/how-tos/writing-workflows/choosing-what-your-workflow-does/storing-and-sharing-data-from-a-workflow)
