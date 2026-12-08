# Integrating Static Analysis and Distinguishing Reports from Build-Blocking Gates in Maven

## 1. Learning Objective: A Report Is Not a Quality Gate

In **Quality Gates**, the key question is not merely "does the project use Checkstyle/PMD?" but **"does the analysis actually block a non-compliant build, or does it only produce a report?"**

Two distinct flows:

```text
Java source/bytecode
       |
       v
Static analysis engine
       |
       +--> REPORT MODE
       |       -> generates XML / HTML / findings
       |       -> for developers to read and fix
       |       -> can still BUILD SUCCESS even with findings
       |
       +--> QUALITY GATE MODE
               -> reads/launches analysis
               -> evaluates violation count, severity, or threshold
               -> exceeds policy -> Maven BUILD FAILURE
               -> CI receives nonzero exit code and blocks next step
```

A report is an **observation output**, while a gate is a **policy enforcement decision**. A `target/checkstyle-result.xml` file containing 10 findings alongside a passing `mvn site` does not mean 10 findings are permitted in a release build. Likewise, a CI job named "Static Analysis" that only publishes an HTML report may not enforce any FAIL condition at all.

In this lesson, you will:

1. Understand how static analysis differs from the compiler, unit tests, and coverage.
2. Distinguish report goals from check goals in **Maven Checkstyle Plugin**, **Maven PMD Plugin**, and **SpotBugs Maven Plugin**.
3. Configure `checkstyle:check` to block the build in the `verify` phase.
4. Create a **runnable** Java 17 project with POM, ruleset, Java sources, and JUnit Jupiter tests.
5. Deliberately introduce a violation where Java still compiles and 3 tests still PASS, yet the Checkstyle quality gate FAILs.
6. Read logs, reports, thresholds, CI setups, profiles, and "false green build" scenarios.
7. Understand how to apply quality gates to multi-module Maven reactors and codebases carrying technical debt.

Plugin versions in this lesson are pinned as reproducible examples, **not claimed to be the latest**.

## 2. What Problems Does Static Analysis Find?

**Static analysis** examines code without executing business flows as unit/integration tests do. Tools can inspect Java source/AST or bytecode.

| Issue Category | Example | Appropriate Tool |
| --- | --- | --- |
| Coding style | Misnamed constants, imports, naming, missing documentation structure | Checkstyle |
| Bug patterns | Code patterns prone to bugs/runtime errors | PMD, SpotBugs |
| Maintainability | Complexity, code smells, hard-to-maintain design | PMD |
| Code duplication | Copy/pasted code blocks | PMD CPD |
| Coverage threshold | Percentage of code exercised by tests | JaCoCo — **not pure static analysis** |
| Test correctness | Actual output vs. expected output | Surefire/Failsafe — **dynamic tests** |

Static analysis **does not prove a program behaves correctly**. A well-styled method can compute the wrong answer; a correct algorithm can violate style rules. You cannot replace the compiler, tests, or security review with a style checker.

Static analysis also **differs from dependency vulnerability checks**. A project with zero Checkstyle warnings can still depend on a library with known CVEs. Managing that requires dedicated tools, advisory feeds, and security policies.

## 3. Which Goals Are Reports and Which Are Gates?

| Maven Plugin | Report-Oriented Goal | Quality Gate / Check Goal | Characteristics |
| --- | --- | --- | --- |
| Apache Maven Checkstyle Plugin | `checkstyle:checkstyle` | `checkstyle:check` | Java style/source rules |
| Apache Maven PMD Plugin | `pmd:pmd` | `pmd:check` | Source rules, bug smells, and priority |
| Maven PMD Plugin CPD | `pmd:cpd` | `pmd:cpd-check` | Code duplication |
| SpotBugs Maven Plugin | `spotbugs:spotbugs` | `spotbugs:check` | Bytecode analysis |
| JaCoCo Maven Plugin | `jacoco:report` | `jacoco:check` | Coverage, different tool category |
| Maven test plugins | XML/HTML test reports | Test failures fail build per config | Test execution, not source static analysis |

**Do not assume all plugins share identical parameters.** For example, Checkstyle has `failOnViolation` and `maxAllowedViolations`; PMD also has `failurePriority`; SpotBugs uses its own parameters such as `failOnError` and `maxAllowedViolations`.

### 3.1. The Core Point of Checkstyle

Official Checkstyle Plugin 3.6.0 documentation states:

- `checkstyle:checkstyle` is a **reporting goal**, running analysis and producing an HTML report.
- `checkstyle:check` is an **ordinary goal** capable of printing violations or **failing the Maven build** when results violate configuration.
- To make the gate run automatically, bind `check` inside `<build><plugins><executions>` to an appropriate phase.
- Declaring a report solely under `<reporting>` **does not trigger the gate on `mvn verify`**.

This is the central distinction to verify empirically; we will demonstrate both a positive case and a negative case.

## 4. The Lifecycle Phase Determines Whether a Gate Runs

Part of the Maven default lifecycle:

```text
validate -> compile -> test -> package -> verify -> install -> deploy
```

Maven also includes intermediate phases. In a project with a Checkstyle gate bound to `verify`:

| Command | Compiles? | Unit Tests? | Packages JAR? | Checkstyle Gate? |
| --- | --- | --- | --- | --- |
| `mvn clean test` | Yes | Yes | No | **No** |
| `mvn clean package` | Yes | Yes | Yes | **No** |
| `mvn clean verify` | Yes | Yes | Yes | **Yes** |
| `mvn clean install` | Yes | Yes | Yes | **Yes, before install** |
| `mvn clean deploy` | Yes | Yes | Yes | **Yes, before deploy** |

**Choosing a phase:**

- `validate`: very early check, suited for some source-only checks. When source has syntax errors, a static parser may fail before the compiler, yielding less helpful diagnostics.
- `verify`: common choice because Java has already compiled, tested, and packaged, making it convenient before `install`/`deploy`; also suits analyzers requiring bytecode.
- `test`: runs earlier than `verify`, though execution order relative to compiler/test goals needs care.
- `install` or `deploy`: do not wait until these phases to block quality if you can check earlier; these phases mutate repositories.

**If CI only runs `mvn test` while Checkstyle is bound to `verify`, the gate never executes.** Never describe that PASS as "quality gate passed."

## 5. Complete Maven Java 17 Project

The lab contains:

```text
quality-gate-lab/
├── pom.xml
├── checkstyle.xml
└── src/
    ├── main/java/dev/course/
    │   ├── Calculator.java
    │   └── App.java
    └── test/java/dev/course/
        └── CalculatorTest.java
```

Requires JDK 17+, compatible Maven 3.9.x, and repository connectivity (or local cache) for plugins/JUnit. All Java files are UTF-8 encoded.

### 5.1. Complete POM with Both Build Gate and Reporting

Create `quality-gate-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.course</groupId>
    <artifactId>quality-gate-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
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
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-checkstyle-plugin</artifactId>
                <version>3.6.0</version>
                <configuration>
                    <configLocation>checkstyle.xml</configLocation>
                    <encoding>UTF-8</encoding>
                    <includeTestSourceDirectory>false</includeTestSourceDirectory>
                    <failOnViolation>true</failOnViolation>
                    <maxAllowedViolations>0</maxAllowedViolations>
                    <logViolationsToConsole>true</logViolationsToConsole>
                </configuration>
                <executions>
                    <execution>
                        <id>static-quality-gate</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>check</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>

    <reporting>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-checkstyle-plugin</artifactId>
                <version>3.6.0</version>
                <configuration>
                    <configLocation>checkstyle.xml</configLocation>
                    <encoding>UTF-8</encoding>
                    <includeTestSourceDirectory>false</includeTestSourceDirectory>
                </configuration>
                <reportSets>
                    <reportSet>
                        <reports>
                            <report>checkstyle</report>
                        </reports>
                    </reportSet>
                </reportSets>
            </plugin>
        </plugins>
    </reporting>
</project>
```

**Reading the POM along two branches:**

1. `<build><plugins>` declares the Checkstyle Plugin and a `check` execution at `verify`. This is the **gate**, failing the build when `maxAllowedViolations=0` and `failOnViolation=true`.
2. `<reporting><plugins>` registers the Checkstyle report for Maven Site Plugin. This is the **report**, and does not turn `mvn verify` into a gate.

Checkstyle Plugin version and `configLocation` appear in both branches because Maven documentation explicitly notes **configuration inside `<reporting>` does not affect executions inside `<build>`**. Thus you must keep rulesets and encoding synchronized when using both.

Compiler targets Java release 17; Surefire runs JUnit Jupiter. The JAR plugin creates a regular binary JAR, **not an executable JAR**. The example uses `java -cp target/classes` to launch the application.

### 5.2. `checkstyle.xml` Rules File

Create `quality-gate-lab/checkstyle.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <property name="charset" value="UTF-8"/>
    <module name="TreeWalker">
        <module name="ConstantName">
            <property name="format"
                      value="^[A-Z][A-Z0-9]*(_[A-Z0-9]+)*$"/>
        </module>
    </module>
</module>
```

This is an **intentionally small ruleset**, checking only constant names against a regex. Valid: `BASE_VALUE`, `MAX_RETRY_2`. Invalid: `badName`, `retryLimit` when declared as constants within check scope.

**Checkstyle rules differ from the compiler:** Java allows a constant named `badName` syntactically, while the project's style policy forbids it. This creates a clean negative test without breaking unit tests.

### 5.3. `Calculator.java`

Create `src/main/java/dev/course/Calculator.java`:

```java
package dev.course;

public final class Calculator {
    public static final int BASE_VALUE = 10;

    private Calculator() {
    }

    public static int add(int left, int right) {
        return left + right;
    }
}
```

Constant `BASE_VALUE` matches the regex. Method `add` is pure Java with no external runtime dependencies.

### 5.4. `App.java`

Create `src/main/java/dev/course/App.java`:

```java
package dev.course;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("RESULT=" + Calculator.add(6, 8));
    }
}
```

**Exact stdout produced by the application:**

```text
RESULT=14
```

### 5.5. `CalculatorTest.java`

Create `src/test/java/dev/course/CalculatorTest.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CalculatorTest {
    @Test
    void sumsPositiveNumbers() {
        assertEquals(14, Calculator.add(6, 8));
    }

    @Test
    void sumsNegativeNumbers() {
        assertEquals(-5, Calculator.add(-2, -3));
    }

    @Test
    void sumsWithZero() {
        assertEquals(7, Calculator.add(7, 0));
    }
}
```

These are **three unit tests**, all valid under JUnit Jupiter 5. Test sources reside under `src/test/java`; Checkstyle's `includeTestSourceDirectory=false` only means **Checkstyle does not scan test sources per that choice**, without causing Surefire to skip tests.

## 6. Positive Case: Quality Gate PASSes

Inside the directory containing the POM:

```bash
mvn -version
mvn clean verify
```

Expected behavior when plugins and dependencies resolve cleanly:

- Java 17 compiles the classes.
- JUnit Jupiter runs **3 tests**, with no failures or errors.
- Maven JAR Plugin creates the JAR at `target/quality-gate-lab-1.0.0-SNAPSHOT.jar`.
- Execution `maven-checkstyle-plugin:3.6.0:check (static-quality-gate)` runs at `verify`.
- Checkstyle finds zero `ConstantName` violations in main source code.
- Maven finishes with **BUILD SUCCESS**, process exit code **0**.

Abbreviated log cues to recognize:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
... maven-checkstyle-plugin:3.6.0:check (static-quality-gate) ...
BUILD SUCCESS
```

These are representative lines, **not verbatim full logs**.

Run the application:

```bash
java -cp target/classes dev.course.App
```

Stdout:

```text
RESULT=14
```

Running `java -jar target/quality-gate-lab-1.0.0-SNAPSHOT.jar` is not guaranteed to run because the POM does not configure a `Main-Class` entry. This keeps executable packaging separate from quality gates.

## 7. Negative Case: Valid Java Code Violating Checkstyle

**Keep `Calculator.java` intact**, and add one field right after `BASE_VALUE`:

```java
public static final int badName = 99;
```

This is only **a code snippet added inside the class**, not a standalone Java source file. The `badName` field is valid to the Java compiler and does not affect `Calculator.add`, yet it violates Checkstyle `ConstantName` because the regex requires `UPPER_SNAKE_CASE`.

### 7.1. Running Up to `test`: Tests PASS, Gate Has Not Run

```bash
mvn clean test
```

Expected:

```text
Compile: PASS
Unit tests: 3 PASS
Checkstyle gate: NOT EXECUTED
Maven build: SUCCESS
```

This is a logical summary; real Maven logs have their own format. **Why is the build green?** Checkstyle `check` is bound to `verify`, while the command stopped at `test`. Never interpret this as passing the quality gate.

### 7.2. Running the Report Goal Directly

```bash
mvn org.apache.maven.plugins:maven-checkstyle-plugin:3.6.0:checkstyle
```

`checkstyle:checkstyle` generates a report. If `checkstyle.xml` loaded properly, the report should record `badName` as a `ConstantName` violation. The XML result can normally be checked at:

```text
target/checkstyle-result.xml
```

HTML location depends on whether run directly or via Maven Site Plugin and `outputDirectory` configuration. **Do not merely guess file paths; inspect logs and actual outputs.**

The reporting goal can finish with **BUILD SUCCESS** even when findings exist because it is not the `checkstyle:check` gate. If the tool hits a parser, plugin-download, or filesystem error, it can still FAIL — distinguish tooling errors from policy failures.

### 7.3. Generating the Site Report

Because the POM includes `<reporting>`, run:

```bash
mvn site
```

Maven Site Plugin can generate Checkstyle HTML in the site directory, usually:

```text
target/site/checkstyle.html
```

This report is for human reading, not proof a gate ran. If Site Plugin fails due to configuration/version, Doxia, skin, or repository issues, fix the tooling error; **never claim "Checkstyle found 0 issues" when the report was never generated**.

### 7.4. Running Through `verify`: Checkstyle Gate FAILs

```bash
mvn clean verify
```

The POM sets:

```xml
<failOnViolation>true</failOnViolation>
<maxAllowedViolations>0</maxAllowedViolations>
```

With the `badName` constant present:

- Java compiler still PASSes.
- Surefire still runs **3 tests PASS**.
- Maven still packages the binary JAR in `package`.
- Goal `checkstyle:check` runs at `verify`.
- The `ConstantName` violation exceeds the 0 threshold.
- Maven returns **BUILD FAILURE**, nonzero exit code.

Illustration:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
Checkstyle: ConstantName violation for badName
BUILD FAILURE
```

Do not treat these three lines as standard raw output; exact messages and line numbers vary by version. What to verify is that **the Checkstyle goal caused FAILURE**, not a failing test case.

**Why is there a JAR even though the build failed?** Checkstyle runs at `verify`, after `package`. An artifact may already be packaged while **failing the gate**, so CI must block installing, deploying, or publishing that artifact.

### 7.5. Fixing It to Pass

Remove the `badName` field, or rename it to:

```java
public static final int BAD_NAME = 99;
```

Then run:

```bash
mvn clean verify
```

Expect **3 tests PASS, Checkstyle PASS, BUILD SUCCESS**. This PASS/FAIL test is far more valuable than merely reading the POM because it proves the gate actually executes.

## 8. Checkstyle: Commonly Used Policy Parameters

According to Maven Checkstyle Plugin 3.6.0:

| Parameter | Default / Meaning | Notes |
| --- | --- | --- |
| `failOnViolation` | Default `true` | Whether to fail when violations exceed threshold |
| `maxAllowedViolations` | Default `0` | Maximum allowed violations before `check` fails |
| `failsOnError` | Default `false` | Can fail early on plugin errors/violations, **distinct from `failOnViolation`** |
| `logViolationsToConsole` | Default `true` | Prints violation details during `check` |
| `includeTestSourceDirectory` | Default `false` | Whether to scan Java test sources |
| `configLocation` | Rules from file/resource | Keep report and gate configurations aligned |
| `outputFile` | Usually `target/checkstyle-result.xml` | Output path varies by goal and config |

Example allowing up to two violations:

```xml
<configuration>
    <configLocation>checkstyle.xml</configLocation>
    <failOnViolation>true</failOnViolation>
    <maxAllowedViolations>2</maxAllowedViolations>
</configuration>
```

| Counted Findings | Gate with Threshold 2 |
| ---: | --- |
| 0 | PASS |
| 1 | PASS |
| 2 | PASS |
| 3 | FAIL |

Allowable thresholds can help burn down legacy debt along a roadmap, but **do not prove 2 findings are safe**. A serious bug should never be legitimized simply by raising the total violation cap.

**`failsOnError` is not the same as `failOnViolation`**: it can fail before the goal counts findings or logs to the console; do not enable it casually expecting `maxAllowedViolations` to behave identically.

## 9. Report-Only vs. Gate-Only: Two Snippets to Compare

### 9.1. Report-Only Configuration

Placed in `<project>`:

```xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-checkstyle-plugin</artifactId>
            <version>3.6.0</version>
            <configuration>
                <configLocation>checkstyle.xml</configLocation>
            </configuration>
            <reportSets>
                <reportSet>
                    <reports>
                        <report>checkstyle</report>
                    </reports>
                </reportSet>
            </reportSets>
        </plugin>
    </plugins>
</reporting>
```

With this snippet, `mvn site` generates a report if site tooling works. **There is no `check` execution to block `mvn verify`.**

### 9.2. Gate-Only Configuration

Placed in `<build><plugins>`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-checkstyle-plugin</artifactId>
    <version>3.6.0</version>
    <configuration>
        <configLocation>checkstyle.xml</configLocation>
        <failOnViolation>true</failOnViolation>
        <maxAllowedViolations>0</maxAllowedViolations>
    </configuration>
    <executions>
        <execution>
            <id>quality-gate</id>
            <phase>verify</phase>
            <goals>
                <goal>check</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

With this snippet, `mvn verify` enforces the gate policy without needing Maven HTML site generation. The snippets above are **for comparison**, not instructions to add duplicate plugins/executions into the runnable POM that already includes both branches.

## 10. PMD: Report `pmd:pmd` and Gate `pmd:check`

Maven PMD Plugin 3.28.0 likewise separates two goals:

- `pmd:pmd`: reporting goal, generates a PMD report from source/rulesets.
- `pmd:check`: check goal defaulting to `verify` when configured with an execution; invokes `pmd` analysis before enforcing policy.
- `pmd:cpd`: code duplication report.
- `pmd:cpd-check`: gate for duplication per CPD rules.

**Optional** snippet, applied only after agreeing on rulesets:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-pmd-plugin</artifactId>
    <version>3.28.0</version>
    <configuration>
        <failOnViolation>true</failOnViolation>
        <failurePriority>5</failurePriority>
        <maxAllowedViolations>0</maxAllowedViolations>
    </configuration>
    <executions>
        <execution>
            <id>pmd-quality-gate</id>
            <phase>verify</phase>
            <goals>
                <goal>check</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

PMD priorities range from **1 (most severe) to 5 (least severe)**:

- `failurePriority=5`: priorities 1–5 are counted as failing violations.
- `failurePriority=3`: only priorities 1–3 can fail the gate; 4–5 may appear as warnings.
- `maxAllowedViolations=0`: permits zero violations **within the set counted as failures**.
- `failOnViolation=true`: enables failing the build based on those conditions.

**Do not infer `pmd:pmd` is a gate** just because it appears in Maven logs; you need `pmd:check` or another policy check that actually drives exit status.

PMD reporting snippet:

```xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-pmd-plugin</artifactId>
            <version>3.28.0</version>
        </plugin>
    </plugins>
</reporting>
```

If Checkstyle reporting is already present, combine report plugins inside **a single `<reporting>` element** rather than duplicating `<reporting>` blocks at project level.

## 11. SpotBugs: Bytecode Analysis, Not Just Java Source

SpotBugs Maven Plugin analyzes **compiled bytecode**. It differs from Checkstyle naming rules:

- `spotbugs:spotbugs`: runs analysis/generates results detecting bug patterns.
- `spotbugs:check`: evaluates findings against configuration and can fail the build.
- Because it needs bytecode, do not bind the scan before compilation without checking requirements.

An illustrative gate snippet using plugin 4.10.4.1:

```xml
<plugin>
    <groupId>com.github.spotbugs</groupId>
    <artifactId>spotbugs-maven-plugin</artifactId>
    <version>4.10.4.1</version>
    <configuration>
        <failOnError>true</failOnError>
        <maxAllowedViolations>0</maxAllowedViolations>
    </configuration>
    <executions>
        <execution>
            <id>spotbugs-quality-gate</id>
            <phase>verify</phase>
            <goals>
                <goal>check</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This is an **advanced snippet**, not part of the main runnable POM, and does not guarantee the `Calculator` Java code triggers any SpotBugs finding. Test `spotbugs:check` once compiled output exists, inspect the actual XML/report file, and then decide thresholds per bug pattern.

## 12. Static Analysis Differs from Test and Coverage Gates

```text
mvn clean verify
   |
   +-- Maven compiler       -> blocks Java compile errors
   +-- Surefire             -> blocks failed unit tests
   +-- Failsafe (if present)-> blocks failed integration tests
   +-- JaCoCo:check (if any)-> blocks coverage below threshold
   +-- Checkstyle:check     -> blocks style violations
   +-- PMD:check (if any)   -> blocks selected PMD violations
   +-- SpotBugs:check       -> blocks selected bug patterns
```

This diagram **only illustrates gate categories**; the sample POM does not enable Failsafe, JaCoCo, PMD, or SpotBugs.

- Unit tests execute code to verify output/behavior; source can PASS tests while FAILing style.
- JaCoCo measures code coverage during tests; high coverage does not prove behavior is right.
- Static analyzers find source/bytecode patterns that tests might miss.
- Dependency security scanning requires advisory data feeds; static analysis alone is insufficient.
- Manual review remains essential for business logic and security context.

A team should select a **complementary policy set**, avoiding duplicate rules that bombard developers with the same finding from multiple tools.

## 13. Multi-Module Reactor: Gates for Which Modules?

In a Maven reactor:

```text
parent/ (packaging=pom)
├── core/ (packaging=jar)
└── app/  (packaging=jar; depends on core)
```

A Checkstyle gate configured in the parent can be **inherited** by children per the Maven model, though you must inspect each module's effective POM:

```bash
mvn help:effective-pom
mvn -pl :app -am clean verify
```

- `-pl :app` selects the `app` module.
- `-am` pulls in `core` and upstream modules used by `app` in the reactor.
- If both `core` and `app` activate the Checkstyle gate via inheritance/effective POM, both are analyzed.
- If using `-pl :app` without `-am`, `core` may **not be built**, so `core`'s source gate does not run in this invocation.
- A `packaging=pom` root does not necessarily have Java sources, so define scan scope clearly.
- `pluginManagement` only manages versions/config when a plugin is used; it does not ensure every child executes the `check` goal.

Checkstyle also has a reporting goal `checkstyle:checkstyle-aggregate` for a combined multi-module report. **An aggregate report does not replace per-module `checkstyle:check` gates.**

A multi-module build may fail fast at the first failing module, preventing dependent modules from running. If you need reports from all modules in one invocation, consider appropriate reactor failure modes or CI jobs; never treat "missing report" as "0 errors."

## 14. Quality Gate Policy: Ruleset, Severity, and Thresholds

A useful policy explicitly defines:

1. **Ruleset:** which rules and which Checkstyle/PMD/SpotBugs versions the organization uses.
2. **Scope:** scanning main source, test source, generated source, and which modules.
3. **Blocking violations:** all findings, which severities, or which priorities.
4. **Threshold:** zero or a transitional baseline during onboarding.
5. **Phase:** whether the gate runs in `validate`/`test`/`verify`, and whether CI reaches that phase.
6. **Exceptions:** how rationale and expiration dates are recorded without overly broad disabling.
7. **Artifacts:** whether XML/HTML reports are archived so developers can fix failing gates.
8. **Ownership:** who maintains configuration and triages false positives.

### 14.1. Roadmap from Reports to Mandatory Gates

For legacy projects with many warnings:

- **Phase A — report only:** survey findings without immediately blocking developers.
- **Phase B — calibration:** remove overlapping rules, resolve false positives, finalize documented exceptions.
- **Phase C — protect new code:** turn high-severity rules into gates or ratchet thresholds down gradually.
- **Phase D — tighten policy:** move toward zero on stable rules and strictly monitor bypass flags.
- **Phase E — maintenance:** upgrade plugin versions, check compatibility, measure real impact, and re-verify negative tests.

Do not treat raising `maxAllowedViolations` just to "keep the build green" as fixing problems. Thresholds are temporary or risk-based policies, never a substitute for code review.

### 14.2. Skip Flags and Profiles

Flags like `-Dcheckstyle.skip=true` (plugin-dependent) can disable analysis. Never use skip flags to silently make a required CI gate PASS.

**Maven profiles** can toggle plugin executions; CI must run the right profile. A `SUCCESS` build after a gate was skipped **is not equivalent** to PASSing because the analyzer ran and found zero violations.

Distinguish tooling errors carefully:

- **Plugin config error:** missing ruleset file or malformed XML.
- **Dependency/repository error:** failed to download plugin/artifact.
- **Analysis findings:** tool ran cleanly and detected violations.
- **Quality gate failure:** findings exceeded threshold/policy, causing nonzero exit.

Different error categories must be logged and handled differently.

## 15. CI Integration

A CI job may only need to invoke the right Maven lifecycle:

```yaml
name: Java quality gate
on:
  push:
  pull_request:
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Compile, test and run quality gate
        run: mvn -B -ntp clean verify
```

This is a GitHub Actions example, not a mandate that every company use GitHub. In production CI, pin action versions/commits per supply-chain policy.

**Why is `clean verify` critical?** The sample POM binds Checkstyle to `verify`. Replacing it with `mvn test` skips the quality gate. If Checkstyle FAILs, Maven exits nonzero and the CI step normally FAILs.

A release pipeline:

```text
checkout
  |
  v
mvn clean verify
  |
  +-- FAIL -> archive reports (diagnostic), do not deploy
  |
  +-- PASS -> sign/package/publish per release policy
```

After a gate FAIL, the JAR file may still exist under `target/` because `package` runs before `verify`. **Never publish a JAR just because the file exists**; wait for required gates to PASS.

When a gate FAILs, CI can still upload XML/HTML reports in a step configured to run even after prior failures; uploading reports **must never flip a required job's status to green**.

### 15.1. Server-Side Quality Gates Differ from Maven-Local Gates

A system such as SonarQube may receive analysis from a scanner, process results server-side, and evaluate a quality gate afterward. **A successful scanner upload does not guarantee the server evaluated the gate as PASS.**

To block CI on a server-side gate, the pipeline must actively fetch/wait for the gate status or use the current integration/status check. Never equate scanner exit code with quality gate status, and never commit credentials in POMs.

The example's Checkstyle gate is **Maven-local**: the `checkstyle:check` goal directly inside `verify` determines Maven `BUILD FAILURE`. Both mechanisms can be combined, though they differ in timing and rules.

## 16. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| HTML report shows violations while `mvn test` PASSes | Gate bound to `verify`, `test` stops short | Run `mvn verify` |
| `mvn site` has report yet `mvn verify` does not block | Reporting only, missing `check` execution | Bind `checkstyle:check` |
| `mvn verify` still PASSes despite findings | Permissive threshold, different scope, or gate skipped | Inspect effective POM and config |
| Unit tests PASS while `verify` FAILs | Static analysis gate failed, not Surefire | Check the final goal reporting ERROR |
| `ConstantName` rule has no effect | Wrong `configLocation` or different ruleset | Verify `checkstyle.xml` and logs |
| Plugin reports parser error | Source syntax / Checkstyle-Java compatibility | Fix source or use compatible plugin |
| Report and gate report different counts | Reporting and build configs diverge | Synchronize ruleset, source scope, encoding |
| Test sources missing from Checkstyle report | `includeTestSourceDirectory=false` | Enable when test sources should be checked |
| Gate does not run in selected module | `pluginManagement` unactivated or reactor selection | Check effective POM and `-pl/-am` |
| PMD check FAILs | Violations exceed threshold/priority | Check report and `failurePriority` |
| SpotBugs check reports missing classes | Bytecode not compiled yet | Run after compile and inspect output |
| No HTML generated after `verify` | `check` goal is not the site report | Run reporting goal or `mvn site` |
| Build FAILs with HTTP 429/timeout | Failed to resolve plugin/repository | Fix network/quota, do not call it a style issue |
| Checkstyle skipped in CI | CLI/profile/environment disabled gate | Remove bypass, verify execution |
| JAR created despite red build | `package` precedes `verify` | Do not publish artifacts that failed the gate |
| Dashboard shows FAILED while scanner is green | CI did not wait/poll server-side gate status | Add status check/wait step |
| Legacy codebase has too many warnings | Ruleset too broad or legacy debt | Establish baseline and reduction plan |
| Generated code causes high noise | Unclear source scope | Configure reviewed exclusions |
| Checkstyle/PMD report duplicate issues | Overlapping rulesets | Assign one tool owner per rule |

Diagnostic commands:

```bash
mvn -version
mvn help:effective-pom
mvn help:active-profiles
mvn clean verify
mvn org.apache.maven.plugins:maven-checkstyle-plugin:3.6.0:checkstyle
```

When verbose logs are needed:

```bash
mvn -X clean verify
```

Debug logs can include paths, environment data, or repository URLs; review them before sharing.

## 17. Minimal Test Suite for the Quality Gate Itself

A real gate should have both a **positive case** and a **negative case**:

| Case | Source | Expected Compiler/Tests | Expected Gate |
| --- | --- | --- | --- |
| A | Valid `BASE_VALUE` | Compile PASS, 3 tests PASS | Verify PASS |
| B | Add `badName` | Compile PASS, 3 tests PASS | Verify **FAIL** |
| C | Rename `badName` to `BAD_NAME` | Compile PASS, 3 tests PASS | Verify PASS |
| D | Run only `mvn test` with `badName` | Compile PASS, 3 tests PASS | **Gate not executed** |

Add a report verification step:

```bash
mvn org.apache.maven.plugins:maven-checkstyle-plugin:3.6.0:checkstyle
```

It can produce a report showing the `badName` finding without failing the build, whereas:

```bash
mvn clean verify
```

must fail when `failOnViolation=true`, `maxAllowedViolations=0`, and the rule applies. This is how to catch pipelines that generate reports without **an actual build-blocking step**.

## 18. Practice Exercises

1. Explain the difference between an analyzer report and a policy gate.
2. Distinguish `checkstyle:checkstyle` from `checkstyle:check`.
3. Point out the `<build>` and `<reporting>` sections in the sample POM, and explain why both reference `checkstyle.xml`.
4. Create all required files: POM, `checkstyle.xml`, `Calculator.java`, `App.java`, and `CalculatorTest.java`.
5. Run `mvn clean verify` and verify three tests PASS and the Checkstyle gate PASSes.
6. Run `java -cp target/classes dev.course.App` and record the exact stdout.
7. Add field `badName` to `Calculator` and run `mvn clean test`. Why can Maven still return SUCCESS?
8. Run the reporting goal and locate the violation inside the XML/HTML report.
9. Run `mvn clean verify` and identify which goal caused `BUILD FAILURE` and why.
10. When the gate FAILs yet a JAR already exists under `target/`, is the pipeline allowed to deploy immediately?
11. Set `maxAllowedViolations=2`; predict behavior with 0, 1, 2, and 3 violations.
12. How does PMD `failurePriority=3` differ from `5`?
13. Why does SpotBugs typically require compiled bytecode?
14. Is a JaCoCo coverage gate static source analysis?
15. Does a CI running only `mvn package` trigger a Checkstyle gate bound to `verify`?
16. How do you determine the effective Checkstyle execution in a child module?
17. Why does `checkstyle:checkstyle-aggregate` not replace per-module gates?
18. If a server-side quality dashboard shows FAILED while the scanner returned 0, what step is CI missing?
19. Distinguish a plugin configuration error from a policy violation.
20. Why should you run a negative test against a quality gate in CI?

## 19. Summary

**Static analysis** finds issues in source code or bytecode. A **report** only presents findings; a **quality gate** turns a set of findings into a PASS/FAIL decision capable of blocking a Maven build.

In Maven:

- Checkstyle: `checkstyle:checkstyle` generates reports; `checkstyle:check` enforces the gate.
- PMD: `pmd:pmd` generates reports; `pmd:check` enforces the gate.
- SpotBugs: `spotbugs:spotbugs` analyzes bytecode; `spotbugs:check` can block the build.
- To block builds automatically, bind the `check` goal to the lifecycle (typically `verify`) inside `build/plugins/executions`. Declaring `<reporting>` alone is not enough.
- Passing tests do not imply the static gate passed; an existing JAR does not imply the artifact is cleared to publish.

The Java 17 example proves **3 tests PASS** while the Checkstyle gate **FAILs** due to the `badName` constant. Consequently, a trustworthy pipeline verifies **that the goal actually runs**, **rules and thresholds are right**, and **negative tests truly block the build**.

## 20. Official Documentation

- [Maven Checkstyle Plugin — Usage: reports and checking for violations](https://maven.apache.org/plugins/maven-checkstyle-plugin/usage.html)
- [Maven Checkstyle Plugin — checkstyle:check](https://maven.apache.org/plugins/maven-checkstyle-plugin/check-mojo.html)
- [Maven Checkstyle Plugin — checkstyle:checkstyle](https://maven.apache.org/plugins/maven-checkstyle-plugin/checkstyle-mojo.html)
- [Maven Checkstyle Plugin — FAQ](https://maven.apache.org/plugins/maven-checkstyle-plugin/faq.html)
- [Maven PMD Plugin — pmd:check](https://maven.apache.org/plugins/maven-pmd-plugin/check-mojo.html)
- [Maven PMD Plugin — pmd:pmd](https://maven.apache.org/plugins/maven-pmd-plugin/pmd-mojo.html)
- [Maven PMD Plugin — Usage](https://maven.apache.org/plugins/maven-pmd-plugin/usage.html)
- [SpotBugs Maven Plugin — spotbugs:check](https://spotbugs.github.io/spotbugs-maven-plugin/check-mojo.html)
- [Maven Site Plugin](https://maven.apache.org/plugins/maven-site-plugin/)
- [Maven Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
