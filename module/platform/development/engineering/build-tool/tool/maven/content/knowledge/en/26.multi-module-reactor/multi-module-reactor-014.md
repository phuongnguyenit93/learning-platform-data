# Aggregating Test and Quality Reports Across Multiple Modules in Maven

A large Maven repository is often divided into multiple modules: `core` for business logic, `api` exposing interfaces, `app` assembling the application, `integration-tests` running cross-module tests, and `coverage-report` or `quality-report` aggregating metrics. Looking solely at the final `BUILD SUCCESS` line tells you nothing about how many tests each module has, which module lacks tests, whether unit and integration tests actually ran, what code coverage stands at, or whether overall reactor quality meets release thresholds.

To govern quality, distinguish **three separate tasks**:

1. **Running tests per module**: Maven Surefire runs unit tests; Maven Failsafe runs integration tests when configured. Outputs default to **each module's own `target` directory**.
2. **Aggregating reports**: CI systems, Maven Surefire Report Plugin, or JaCoCo `report-aggregate` read generated data to build a reactor-wide view. Numbers from separate sources **do not automatically merge into one file** just because the root POM declares `<modules>`.
3. **Enforcing quality as a release gate**: test assertions, Failsafe `verify`, JaCoCo `check`, Checkstyle/PMD/SpotBugs, SonarQube quality gates, or CI policies **actually fail the build/pipeline** when thresholds are missed. Pretty HTML/XML reports **do not equal an enabled gate**.

This lesson sits in the **Multi-Module Reactor** topic. It explains build flow and the relationship between aggregation/inheritance, Surefire/Failsafe output layouts, JaCoCo unit + integration coverage, aggregated reports, CI XML collection, metric verification/preventing missed modules, and a complete **Maven 3.9.x + Java 17+** example with three modules: `core`, `app`, and `coverage-report`. Specific plugin versions are used: Surefire/Failsafe **3.5.2**, JaCoCo **0.8.14**, Compiler **3.13.0**, JUnit Jupiter **5.11.0**. These are real illustrative versions to reproduce the lesson, **not claimed to always be the latest**.

## 1. A Multi-Module Reactor Is Not a Single Test Run

A root POM typically declares:

```xml
<packaging>pom</packaging>
<modules>
    <module>core</module>
    <module>app</module>
    <module>coverage-report</module>
</modules>
```

The Maven reactor collects modules, sorts them by actual dependency relationships, and executes lifecycle phases for each selected project. For our example:

```text
reactor-quality/
├── pom.xml                      # root aggregator + parent
├── core/
│   ├── pom.xml
│   └── src/main/java + src/test/java
├── app/
│   ├── pom.xml                  # depends on core
│   └── src/main/java + src/test/java
└── coverage-report/
    └── pom.xml                  # depends on core and app
```

Expected reactor flow:

```text
root (packaging pom)
       |
       v
core             # compile, unit tests, coverage data/report, JAR
       |
       v
app              # compile with core, unit tests + IT, coverage data/report, JAR
       |
       v
coverage-report  # JaCoCo report-aggregate from core + app
```

This is an **order driven by real dependencies**, not "Maven always builds modules in `<modules>` declaration order." When `app` depends on `core`, the reactor builds `core` first. When `coverage-report` declares dependencies on both `core` and `app`, it runs after the two modules producing test/coverage data.

Per Apache Maven documentation, reactor sorting honors instantiated dependencies, plugin dependencies, build extensions, and parent references; `dependencyManagement` or `pluginManagement` **only manage versions/config** and do not automatically create dependency edges for build sorting.

### 1.1. Aggregation Differs from Inheritance

| Concept | Declaration | Effect |
| --- | --- | --- |
| **Aggregation** | Root `<modules>` | Includes modules in the same reactor invocation |
| **Inheritance** | Child `<parent>` | Inherits properties, `dependencyManagement`, `pluginManagement`, build configuration per Maven model |
| **Project dependency** | `<dependencies>` | Creates dependency graph and reactor ordering edges between modules |
| **Reporting aggregation** | Plugin/CI configured to read multi-module data | Generates aggregated reports after data exists |

A module appearing solely in `<modules>` does not automatically inherit root's JaCoCo/Compiler/Surefire configuration. It inherits only if `<parent>` points to root (or an appropriate parent chain), and plugin config is inherited per Maven rules.

### 1.2. Each Module Has an Independent `target`

Suppose `core` and `app` have unit tests; Maven writes by default:

```text
core/target/surefire-reports/TEST-*.xml
app/target/surefire-reports/TEST-*.xml
```

If `app` has Failsafe integration tests, add:

```text
app/target/failsafe-reports/TEST-*.xml
app/target/failsafe-reports/failsafe-summary.xml
```

JaCoCo data/reports:

```text
core/target/jacoco.exec
core/target/site/jacoco/index.html
core/target/site/jacoco/jacoco.xml

app/target/jacoco.exec
app/target/site/jacoco/index.html
app/target/site/jacoco/jacoco.xml
```

**Do not expect** a `target/surefire-reports` in root holding all XMLs from child modules. A `packaging=pom` root normally has no test classes, while modules run Surefire inside their own build directories.

## 2. Distinguishing Test Results, Coverage, and Code-Quality Reports

| Data | What It Actually Measures | Tool/Source | Common Format |
| --- | --- | --- | --- |
| Unit test results | Test cases executed, passed/failed/skipped, duration | Maven Surefire | `target/surefire-reports/TEST-*.xml`, `*.txt` |
| Integration test results | Integration tests passed/failed/skipped and summary for `verify` verdict | Maven Failsafe | `target/failsafe-reports/TEST-*.xml`, `failsafe-summary.xml` |
| Coverage execution data | Which classes/instructions/branches the JVM executed | JaCoCo agent | `target/jacoco.exec` (binary) |
| Per-module coverage report | Instruction/line/branch/method/class coverage ratios | `jacoco:report` | `target/site/jacoco/index.html`, `jacoco.xml`, `jacoco.csv` |
| Aggregated coverage report | Coverage across multiple selected modules | `jacoco:report-aggregate` | `target/site/jacoco-aggregate/index.html` and `jacoco.xml` |
| Static analysis | Code smells, rules, duplication, etc. per tool | Checkstyle, PMD, SpotBugs | XML/HTML/SARIF depending on tool |
| Quality gate | Mandatory policy to accept a build | JaCoCo `check`, PMD `check`, Enforcer, SonarQube/CI gate | Build exit code, CI status, server verdict |

**Test count is not coverage.** For instance, 100 passing tests might still cover only 20% of instructions; conversely, high coverage does not guarantee assertions verify the right logic. Nor should you take an unweighted arithmetic mean of per-module coverage percentages: a 5-line module and a 5,000-line module must be weighted differently.

**Unit test reports differ from JaCoCo reports.** `TEST-*.xml` describes test cases, whereas `jacoco.xml` describes code coverage. SonarQube/Jenkins/GitHub CI must be configured with the right format when ingesting data.

## 3. Surefire and Failsafe in the Reactor

### 3.1. Surefire Runs Unit Tests Per Module

In a typical JAR module, the `test` lifecycle phase runs `maven-surefire-plugin:test`. Test sources in `src/test/java` are compiled first, and Surefire discovers test classes using default naming conventions such as:

- `**/Test*.java`
- `**/*Test.java`
- `**/*Tests.java`
- `**/*TestCase.java`

Reports are written to `${project.build.directory}/surefire-reports`, i.e., that module's own `target`.

When a unit test fails, Surefire normally **fails the module build**, and the reactor stops or continues per fail policy. The final root `BUILD FAILURE` does not tell you which test failed unless you inspect XML reports/logs.

### 3.2. Failsafe Runs Integration Tests and Concludes at `verify`

Failsafe is commonly bound with two goals:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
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
```

This is a **plugin snippet** to place inside `build/plugins` of the module actually running ITs.

- Goal `integration-test` runs tests and saves results, normally deferring test assertion failures.
- Phase `post-integration-test` gives an opportunity to clean up fixtures/servers.
- Goal `verify` reads the summary and decides whether to fail the build if ITs did not pass.
- Default output sits in `target/failsafe-reports` **of the module running Failsafe**.

In Maven 3, end the lifecycle invocation with `mvn verify`; stopping at `mvn integration-test` skips `post-integration-test` and `failsafe:verify`.

**Important:** Failsafe is not activated across every module just because root has `<modules>`. Each module needs the corresponding execution via parent inheritance or explicit declaration. A library with only unit tests does not need Failsafe forced onto it.

### 3.3. Distinguishing `*Test` and `*IT`

- Surefire by default picks `*Test.java`, `Test*.java`, `*Tests.java`, and `*TestCase.java`.
- Failsafe by default targets `*IT.java`, `IT*.java`, and `*ITCase.java`.

An `OrderIntegrationTest.java` will be run by Surefire during `test` because of the `Test` suffix, even if a developer intended it as an integration test. Using `*IT` for integration tests prevents running them before setup. Test framework `@Tag("integration")` alone does not move a test to the `integration-test` lifecycle phase.

## 4. JaCoCo: Why Per-Module Data Alone Is Not Enough

JaCoCo normally has two basic steps:

1. `jacoco:prepare-agent` sets `-javaagent` for the test JVM and records execution data.
2. `jacoco:report` reads classes, sources, and execution data of **one project** to generate a report.

For example, module `core` has 80% line coverage and `app` has 50%; the project wants to know "what is the coverage of the whole codebase?" Never average (80+50)/2 to report 65%: that ignores module sizes and distinct counters.

`jacoco:report-aggregate` generates a report from **projects that the module executing the goal depends on**, optionally including the current project when `includeCurrentProject=true` is configured. Per JaCoCo docs, dependency scope determines contribution:

| Dependency Scope in Reporting Module | Content Contributed to Aggregate |
| --- | --- |
| `compile` / `runtime` / `provided` | **Classes, sources, and execution data** of the dependency module |
| `test` | **Execution data only** of the dependency, fitting a separate IT module without counting test classes as application coverage |

For instance, an `integration-tests` module containing tests invoking `core` and `app` can be declared in `test` scope inside the reporting module to contribute execution data, while `core`/`app` are declared in `compile` scope to put classes under measurement into the denominator.

**Merely listing modules in root `<modules>` is not enough for JaCoCo `report-aggregate` to collect the right classes.** Create a reporting module with explicit dependencies; those dependency edges also ensure the Maven reactor builds code/test modules before the reporting module.

### 4.1. JaCoCo Agent Must Run in the Test-Executing JVM

These commands are not equivalent:

```text
mvn test
mvn jacoco:report
```

If the JaCoCo agent was not attached to the test JVM, `jacoco:report` will lack `jacoco.exec` to analyze. Generating an HTML report does not retroactively instrument code after the fact.

Per JaCoCo Maven docs, **do not use `forkCount=0` or `forkMode=never`** with Surefire/Failsafe when relying on the standard JaCoCo javaagent; a non-forked JVM can result in missing coverage data.

In our lesson example, Surefire/Failsafe use default fork behavior and the JaCoCo agent config is inherited from parent. If a project overrides Surefire/Failsafe `argLine`, ensure it does not wipe out JaCoCo's Java agent. When custom VM args are needed, use late interpolation `@{argLine}` per the Surefire guide, assuming the property was initialized before tests.

### 4.2. `report-aggregate` and `check` Are Not the Same

JaCoCo `report-aggregate` generates an **HTML/XML/CSV report**; it does not fail the build by default if coverage is too low. JaCoCo `check` evaluates **coverage rules** on its project according to the classes/exec data it reads. To enforce a **project-wide threshold on aggregate XML**, design an actual quality gate reading/evaluating the aggregate report (such as an analysis server quality gate or a script parsing JaCoCo XML), rather than assuming `jacoco:check` on the root POM checks the whole reactor automatically.

Another option is applying JaCoCo `check` in **each module containing production code**, preventing a weak module from being masked by a strong module in a weighted average. Both policies—per-module minimum and total-project minimum—can be combined.

## 5. Complete Example: 3-Module Reactor + Unit/IT + Aggregate Coverage

The lab has:

```text
reactor-quality/
├── pom.xml                          # parent + aggregator
├── core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/vn/example/reactor/core/PriceCalculator.java
│       └── test/java/vn/example/reactor/core/PriceCalculatorTest.java
├── app/
│   ├── pom.xml
│   └── src/
│       ├── main/java/vn/example/reactor/app/ReceiptApp.java
│       └── test/java/vn/example/reactor/app/
│           ├── ReceiptAppTest.java
│           └── ReceiptAppIT.java
└── coverage-report/
    └── pom.xml
```

These are **all the files to create**. Build from root with `mvn -B clean verify` using JDK 17+, Maven 3.9.x, and a repository allowing dependencies/plugins to download. Observations targeted:

- `core`: **4 unit test methods** executed by Surefire.
- `app`: **1 unit test method** executed by Surefire and **1 integration test method** executed by Failsafe.
- `coverage-report`: no source/tests of its own; aggregates JaCoCo HTML/XML/CSV from `core` and `app`.
- Total test methods in the sample: **5 unit + 1 integration = 6**, without skips/filters/parent overrides.
- Java application prints **exactly** one line when run with the right classpath: `receipt-total=12;band=small`.

Note: the counts above are **expected when actually running the project**, not logs from an execution inside this document.

### 5.1. Root `pom.xml` — Aggregator and Parent

File `reactor-quality/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>reactor-quality</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>core</module>
        <module>app</module>
        <module>coverage-report</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.0</junit.version>
        <jacoco.version>0.8.14</jacoco.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.version}</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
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
                    <version>3.5.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-failsafe-plugin</artifactId>
                    <version>3.5.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>

        <plugins>
            <plugin>
                <groupId>org.jacoco</groupId>
                <artifactId>jacoco-maven-plugin</artifactId>
                <version>${jacoco.version}</version>
                <executions>
                    <execution>
                        <id>attach-agent</id>
                        <goals>
                            <goal>prepare-agent</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>module-coverage-report</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>report</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

**Explaining the root POM:**

- `packaging=pom` indicates root is not an application JAR.
- `<modules>` brings child projects into the reactor.
- Child projects must declare `<parent>` pointing to root to **inherit** plugin management and JaCoCo executions.
- `pluginManagement` pins Compiler/Surefire/Failsafe/JAR versions; it does not activate Failsafe in modules that omit declaring the plugin.
- JaCoCo sits in `build/plugins` (not only `pluginManagement`), so `prepare-agent` and `report` are **inherited** by child modules under default Maven config.
- `prepare-agent` uses default phase `initialize` per goal metadata, so the agent is present before `test`.
- `report` binds to `verify` so modules with classes/tests generate HTML/XML reports.
- `report-aggregate` is not placed in root; we place it in **module `coverage-report` with actual dependencies**, avoiding empty reports lacking classes.

If JaCoCo runs on `pom`-packaged root or `coverage-report` with no classes of its own, `report` skips due to lacking data/sources; that is normal. What to verify is that `core`/`app` and the aggregate module have the expected data/reports.

### 5.2. Module `core/pom.xml`

File `core/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>reactor-quality</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

`junit-jupiter` version comes from root `dependencyManagement`; this is an **actual dependency** because it sits in the module's `dependencies`. No need to add Surefire version here because parent `pluginManagement` is inherited and default JAR lifecycle invokes Surefire.

### 5.3. Module `app/pom.xml`

File `app/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>reactor-quality</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>core</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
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

In the XML above, `xsi:schemaLocation` should follow full standard POM syntax; the illustrative value is corrected in the standardized snippet below:

```xml
xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                    https://maven.apache.org/xsd/maven-4.0.0.xsd"
```

**Note when copying the POM:** use the standard `xsi:schemaLocation` in the correction directly above, replacing the single-URL `schemaLocation` attribute in `app/pom.xml`. Everything else is valid usable config; `schemaLocation` is mainly a validator/IDE hint rather than carrying core build logic.

**Why Failsafe only in `app`?** Only module `app` has `*IT.java`. Root `pluginManagement` manages the version, while declaring Failsafe in `app/build/plugins` activates the goals. Module `core` has only unit tests. The JaCoCo agent from parent is still inherited into `app`, so both unit and integration tests in `app` contribute execution data.

### 5.4. Module `coverage-report/pom.xml`

File `coverage-report/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>reactor-quality</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>coverage-report</artifactId>
    <packaging>pom</packaging>

    <dependencies>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>core</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>app</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.jacoco</groupId>
                <artifactId>jacoco-maven-plugin</artifactId>
                <executions>
                    <execution>
                        <id>aggregate-reactor-coverage</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>report-aggregate</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

This is a **reporting module**, not a module containing application classes. Having both `core` and `app` dependencies in default `compile` scope tells JaCoCo aggregate to collect classes/sources and execution data from both. Those dependency edges also cause the reactor to order `coverage-report` after `core`/`app`.

Do not confuse a reporting module's scope with production app scope. `coverage-report` can depend on `app` to **build reports**, which does not mean production `core` should depend back on `app`.

JaCoCo version is inherited from parent. `report-aggregate` defaults to output `${project.reporting.outputDirectory}/jacoco-aggregate`, typically:

```text
coverage-report/target/site/jacoco-aggregate/index.html
coverage-report/target/site/jacoco-aggregate/jacoco.xml
coverage-report/target/site/jacoco-aggregate/jacoco.csv
```

**Do not expect the report to appear in root `target/site`.** Whichever module runs the goal owns that goal's output directory, unless configured otherwise.

### 5.5. Complete Java Code for `core`

File `core/src/main/java/vn/example/reactor/core/PriceCalculator.java`:

```java
package vn.example.reactor.core;

public final class PriceCalculator {

    public int total(int unitPrice, int quantity) {
        if (unitPrice < 0 || quantity < 0) {
            throw new IllegalArgumentException("negative price or quantity");
        }
        return Math.multiplyExact(unitPrice, quantity);
    }

    public String band(int total) {
        return total >= 100 ? "large" : "small";
    }
}
```

Method `total` multiplies two integers with overflow detection via `Math.multiplyExact`; `band` classifies the total value. There are normal, invalid-input, overflow, and threshold branches so coverage can be observed across multiple test paths.

### 5.6. Four Unit Tests for `core`

File `core/src/test/java/vn/example/reactor/core/PriceCalculatorTest.java`:

```java
package vn.example.reactor.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {
    private final PriceCalculator calculator = new PriceCalculator();

    @Test
    void computesTotal() {
        assertEquals(12, calculator.total(4, 3));
    }

    @Test
    void rejectsNegativePrice() {
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.total(-1, 3)
        );
    }

    @Test
    void rejectsOverflow() {
        assertThrows(
            ArithmeticException.class,
            () -> calculator.total(1_500_000_000, 3)
        );
    }

    @Test
    void classifiesBothBands() {
        assertEquals("small", calculator.band(12));
        assertEquals("large", calculator.band(100));
    }
}
```

There are **4 `@Test` methods**. Surefire runs them inside `core`; the JaCoCo agent records execution data to `core/target/jacoco.exec`. Assertions intentionally exercise multiple branches; never guess an exact coverage percentage without running it.

### 5.7. `app` Application Calling `core`

File `app/src/main/java/vn/example/reactor/app/ReceiptApp.java`:

```java
package vn.example.reactor.app;

import vn.example.reactor.core.PriceCalculator;

public final class ReceiptApp {
    private ReceiptApp() {
    }

    public static String render(int unitPrice, int quantity) {
        PriceCalculator calculator = new PriceCalculator();
        int total = calculator.total(unitPrice, quantity);
        return "receipt-total=" + total + ";band=" + calculator.band(total);
    }

    public static void main(String[] args) {
        System.out.println(render(4, 3));
    }
}
```

`app` compiles because its POM declares dependency `vn.example:core:1.0.0`; inside the reactor, Maven uses the matching reactor project. When running via Java CLI **outside Maven**, pass both `app.jar` and `core.jar` on the classpath; the example does not build a shaded/executable JAR.

### 5.8. One Unit Test for `app`

File `app/src/test/java/vn/example/reactor/app/ReceiptAppTest.java`:

```java
package vn.example.reactor.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReceiptAppTest {
    @Test
    void rendersReceipt() {
        assertEquals(
            "receipt-total=12;band=small",
            ReceiptApp.render(4, 3)
        );
    }
}
```

Surefire will run **1 unit test method** in module `app`. The Java method invokes `core` code via dependency, so `app`'s coverage data saved in `app/target/jacoco.exec` may also contain execution info for `core`'s classes. JaCoCo `report-aggregate` combines execution data with dependency class files to show cross-module coverage.

### 5.9. One Integration Test for `app`

File `app/src/test/java/vn/example/reactor/app/ReceiptAppIT.java`:

```java
package vn.example.reactor.app;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReceiptAppIT {

    @TempDir
    Path temporaryDirectory;

    @Test
    void writesAndReadsReceipt() throws Exception {
        Path file = temporaryDirectory.resolve("receipt.txt");
        Files.writeString(
            file,
            ReceiptApp.render(4, 3),
            StandardCharsets.UTF_8
        );
        assertEquals(
            "receipt-total=12;band=small",
            Files.readString(file, StandardCharsets.UTF_8)
        );
    }
}
```

This is **1 integration test method** illustrating interaction between two modules plus file I/O in a temporary directory; no Docker/database required. `@TempDir` is managed by JUnit Jupiter. The `*IT.java` name matches Failsafe. If a real app needs deployment or DB connections, add setup/teardown in `pre-integration-test`/`post-integration-test` and still finish with `verify`.

### 5.10. Running the Reactor from Root

At `reactor-quality/`:

```bash
java -version
mvn --version
mvn -B clean verify
```

If all files/POMs match the sample, Maven 3.9.x runs with Java 17+ and resolved dependencies/plugins:

1. Builds root POM.
2. Builds `core`, compiles `PriceCalculator`, runs **4 unit tests**, creates `core.jar` and per-module JaCoCo report.
3. Builds `app`, compiles against `core`, runs **1 unit test + 1 Failsafe IT**, creates `app.jar` and per-module coverage report.
4. Builds `coverage-report` afterward because it depends on `core` and `app`, runs `report-aggregate`, generating aggregated HTML/XML/CSV.
5. Finishes with `BUILD SUCCESS` if no build/test/goal failure occurred.

That is the expected order per dependency edges. Java test output log formatting may vary, and JaCoCo may report skips when data is missing/skipped. Do not treat illustrative summaries as actual executed logs.

### 5.11. Running the Java CLI Independent of an IDE

Because the example's app JAR is a **thin JAR without a `Main-Class` manifest**, do not run `java -jar app/target/app-1.0.0.jar`. Instead, from the reactor root:

```bash
# Linux/macOS - classpath separator is :
java -cp "app/target/app-1.0.0.jar:core/target/core-1.0.0.jar" \
    vn.example.reactor.app.ReceiptApp
```

On Windows PowerShell:

```powershell
java.exe -cp "app\target\app-1.0.0.jar;core\target\core-1.0.0.jar" vn.example.reactor.app.ReceiptApp
```

**Exact stdout printed by the Java application**:

```text
receipt-total=12;band=small
```

Running Java here demonstrates a complete `app + core` classpath; it does not automatically read the Maven local repository. If you want a single-file executable JAR, add Maven Shade Plugin/Spring Boot packaging per separate requirements rather than mixing report aggregation with unconfigured packaging.

## 6. Expected Report Outputs After `mvn verify`

When the build runs without skip flags, inspect:

```text
reactor-quality/
├── core/target/
│   ├── surefire-reports/
│   │   ├── TEST-vn.example.reactor.core.PriceCalculatorTest.xml
│   │   └── vn.example.reactor.core.PriceCalculatorTest.txt
│   ├── jacoco.exec
│   └── site/jacoco/
│       ├── index.html
│       └── jacoco.xml
├── app/target/
│   ├── surefire-reports/
│   │   ├── TEST-vn.example.reactor.app.ReceiptAppTest.xml
│   │   └── vn.example.reactor.app.ReceiptAppTest.txt
│   ├── failsafe-reports/
│   │   ├── TEST-vn.example.reactor.app.ReceiptAppIT.xml
│   │   └── failsafe-summary.xml
│   ├── jacoco.exec
│   └── site/jacoco/
│       ├── index.html
│       └── jacoco.xml
└── coverage-report/target/site/jacoco-aggregate/
    ├── index.html
    ├── jacoco.xml
    └── jacoco.csv
```

**These are representative files**, not the entire `target` tree; plugin versions may produce extra metadata, TXT reports, HTML assets, and ZIPs.

### 6.1. Opening Per-Module and Aggregated Coverage Reports

HTML entry points:

```text
core/target/site/jacoco/index.html
app/target/site/jacoco/index.html
coverage-report/target/site/jacoco-aggregate/index.html
```

Corresponding XMLs for machine consumption:

```text
core/target/site/jacoco/jacoco.xml
app/target/site/jacoco/jacoco.xml
coverage-report/target/site/jacoco-aggregate/jacoco.xml
```

`report-aggregate` can incorporate coverage of module `core` from both test JVMs in `core` and `app`, provided the JaCoCo agent recorded execution data properly and JaCoCo has matching sources/classes.

**Do not verify aggregation merely by checking that the HTML file exists.** Open the report and inspect the list of modules/packages/classes and actual counters. If only `app` or `core` appears, inspect dependencies in `coverage-report`, reactor execution order, and JaCoCo data files.

### 6.2. Having 6 Tests Does Not Mean 100% Aggregate Coverage

In the sample, 4 unit tests in `core`, 1 unit test and 1 IT in `app` = 6. However, JaCoCo counts instructions/branches in **production classes**, not test counts; having tests execute a codepath does not mean every branch is covered.

Counters can also vary when changing compiler versions, bytecode generation, agent versions, or test cases. Therefore this lesson does not invent a fixed numeric coverage percentage. Read real numbers from JaCoCo reports and set thresholds based on product requirements.

### 6.3. Test XML Is the Source of Truth on Execution

`target/surefire-reports/TEST-*.xml` and `target/failsafe-reports/TEST-*.xml` contain `<testsuite>` and `<testcase>` entries written by the plugins. When CI aggregates them:

- Identify the originating module of each report to avoid test class name collisions across modules.
- Separate unit/integration suites when distinct policies apply.
- Inspect tests, failures, errors, skipped, and duration.
- Archive raw XML as build artifacts for later investigation.
- Do not mix `failsafe-summary.xml` with `TEST-*.xml` treating it as a test suite: the summary serves Failsafe's verdict and has a different format.

## 7. Aggregating Test XML Reports from All Modules in CI

Many CI products natively understand JUnit-style XML. Rather than forcing the root POM to copy XMLs into one folder, it is usually simplest to **use a glob across modules**.

Example relative globs from the reactor root:

```text
**/target/surefire-reports/TEST-*.xml
**/target/failsafe-reports/TEST-*.xml
```

Jenkins JUnit publisher, GitLab CI/JUnit reports, Azure Pipelines test publishing, and many other systems provide equivalent glob settings. Exact YAML/job config syntax **depends on the platform**; never blindly copy one platform's snippet expecting it to work unchanged on another.

**CI should preserve unit and integration groups separately if needed**, or at least retain module path in metadata. A single dashboard view should let you trace a test failure back to the exact module/class/method.

### 7.1. CI Must Publish Reports Even When the Build Fails

If a unit test in `core` fails, Maven's default **fail-fast** reactor will not continue building `app` and `coverage-report`. Thus the aggregate coverage file may not exist on a failed run, yet raw Surefire XML from `core` remains highly valuable.

Use post/finally/**always upload artifacts** hooks in CI to save `TEST-*.xml`, Surefire/Failsafe TXT files, and logs regardless of build exit code. Never design a pipeline that uploads reports only on the `success` branch: you would lose diagnostic data right when you need it most.

### 7.2. Never Treat Missing Reports as "0 Failures"

An empty/missing module report can happen due to:

- No valid tests.
- Plugin not bound or test sources not compiled.
- `-DskipTests`, `-DskipITs`, or `-Dmaven.test.skip=true`.
- Include/exclude patterns filtering out all classes.
- Unit test failed in an earlier module, so the reactor never ran later modules.
- Process killed, timeout, or missing dependency/plugin.
- Wrong CI glob working directory.

Thus a quality dashboard needs both a **module inventory and an expected test/report inventory**. "No reports found" should be a signal requiring explanation, never automatically read as "all tests passed."

### 7.3. A Helpful Status Matrix

| Module | Unit Suites | Integration Suites | Coverage XML | Quality Gate |
| --- | --- | --- | --- | --- |
| `core` | Has `PriceCalculatorTest` | Not required in example | `core/.../jacoco.xml` | Tests pass + module policy |
| `app` | Has `ReceiptAppTest` | Has `ReceiptAppIT` | `app/.../jacoco.xml` | Unit + IT pass |
| `coverage-report` | No test sources | None | `.../jacoco-aggregate/jacoco.xml` | Aggregate completeness |
| Root POM | No test sources | None | Does not auto-collect | Overall reactor verdict |

The table is not meant to force every `pom`-packaged module to produce unit reports. Quality policies must distinguish **modules with code** from **configuration/reporting modules**.

## 8. Maven Surefire Report Plugin: Aggregated HTML

Maven Surefire Report Plugin is a **different** tool from the Maven Surefire Plugin that executes tests. It reads generated `TEST-*.xml` files and produces HTML, typically integrated with Maven Site/Doxia.

Common goals:

- `surefire-report:report`: generates HTML, and may invoke the `test` phase before building the report depending on goal metadata.
- `surefire-report:report-only`: **builds the report solely from existing results**, without re-running tests.
- `surefire-report:failsafe-report-only`: builds HTML for Failsafe results without re-running ITs.

The plugin accepts an `aggregate` parameter to produce an aggregated report at root rather than only per-module reports. To avoid re-running tests and overwriting reports, prefer running `report-only` **after** raw XMLs exist from `mvn verify`.

Illustrative commands with pinned plugin version:

```bash
mvn -B clean verify
mvn org.apache.maven.plugins:maven-surefire-report-plugin:3.5.2:report-only -Daggregate=true
mvn org.apache.maven.plugins:maven-surefire-report-plugin:3.5.2:failsafe-report-only -Daggregate=true
```

**Important limitation:** exact aggregation behavior, HTML output directories, Maven Site integration, and behavior when invoked from root depend on the exact plugin version, reactor selection, and reporting configuration. Inspect build logs and actual HTML files rather than assuming every version writes strictly to `target/site/surefire-report.html`. `report-only` goals use only existing XMLs; if a module did not run, HTML cannot fill in skipped tests.

Because report plugin goals are not marked thread-safe in some versions, avoid `mvn -T` when generating HTML aggregates unless plugin compatibility is verified. For basic CI, raw JUnit XML globs are usually simpler and more reliable.

### 8.1. Aggregate Unit Report vs. Aggregate Coverage Report

| Aggregate Type | Source | Purpose |
| --- | --- | --- |
| Surefire Report Plugin aggregate | `TEST-*.xml` from Surefire | Test method counts, pass/fail/skipped/time |
| Failsafe Report HTML | `TEST-*.xml` from Failsafe | Integration test outcomes |
| JaCoCo `report-aggregate` | `*.exec` and classes/sources of reactor dependencies | Instruction/line/branch coverage |
| SonarQube or CI dashboard | Tool/plugin outputs after scan/import | Quality policy view, trends, and gates |

A single HTML report displaying multiple test suites **does not become a coverage measurement**. Conversely, `jacoco.xml` is not JUnit XML to feed into a JUnit report importer.

## 9. Creating a Coverage Quality Gate Instead of Only Exporting HTML

### 9.1. Per-Module JaCoCo `check`

You can bind `jacoco:check` to the `verify` phase in modules with production code and configure rules. Example **additional plugin execution snippet**, not included by default in the lab POMs:

```xml
<execution>
    <id>enforce-line-coverage</id>
    <phase>verify</phase>
    <goals>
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
                        <minimum>0.70</minimum>
                    </limit>
                </limits>
            </rule>
        </rules>
    </configuration>
</execution>
```

`${project.build.directory}/jacoco.exec` and compiled classes must hold data for `check` to evaluate. The `0.70` number is a **policy example**, not a universal requirement. If you copy this execution into a parent so every module inherits it, handle `pom` modules lacking code or intentionally excluded modules. While learning on a project, generate reports first and verify data completeness before enabling thresholds and running a negative test.

**Do not run `jacoco:check` on the parent POM and treat it as "70% coverage across the whole reactor"** without another aggregate-specific gate mechanism. JaCoCo `check` operates on classes/execution data belonging to that specific project/configuration.

### 9.2. Project-Wide Threshold on Aggregate XML

JaCoCo aggregate XML contains counters covering all selected classes. A CI quality script can read `coverage-report/target/site/jacoco-aggregate/jacoco.xml`, inspect `missed` and `covered` counts in the matching counter, and compute:

```text
coveredRatio = covered / (missed + covered)
```

Do not divide if `missed + covered == 0`; an empty report represents **missing coverage data**, not 100%. When writing scripts, select the right `counter type` (LINE/BRANCH/INSTRUCTION) and scope; aggregate XML also nests counters at multiple levels, so read only the **top-level counter** instead of summing classes/packages and double-counting.

Below is a Python 3 example reading the **top-level LINE counter** in JaCoCo XML, suitable for CI after `mvn verify`. Requires no Python packages outside stdlib:

```python
#!/usr/bin/env python3
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

report = Path(
    "coverage-report/target/site/jacoco-aggregate/jacoco.xml"
)
if not report.is_file():
    raise SystemExit(f"Coverage report missing: {report}")

root = ET.parse(report).getroot()
if root.tag != "report":
    raise SystemExit(f"Unexpected JaCoCo XML root: {root.tag}")

counters = [
    node for node in root.findall("counter")
    if node.get("type") == "LINE"
]
if len(counters) != 1:
    raise SystemExit("Expected one top-level LINE counter")

missed = int(counters[0].attrib["missed"])
covered = int(counters[0].attrib["covered"])
total = missed + covered
if total == 0:
    raise SystemExit("Coverage report has zero lines")

ratio = covered / total
print(f"Aggregate LINE coverage: {ratio:.2%}")
if ratio < 0.70:
    raise SystemExit("Coverage quality gate failed")
```

**This is standalone runnable code** when saved as `check_aggregate_coverage.py` with the XML present at the path above. Output percentage depends on actual build coverage; this lesson **does not fabricate an expected percentage**. Exit code is non-zero if the file is missing, XML structure is invalid, the line counter is missing, or the ratio falls below 70%.

If policy requires multiple modules, the script should also verify the aggregate XML contains all expected bundles/classes (e.g., `core` and `app`), rather than letting a report containing only one small passing module slip through.

### 9.3. Why Not Take the Arithmetic Mean of Module Coverages?

Suppose module A has 10 lines with 9 covered (90%); B has 990 lines with 495 covered (50%). The mean of the two ratios is 70%, yet the full codebase has:

```text
covered = 9 + 495 = 504
total   = 10 + 990 = 1000
aggregate LINE coverage = 50.4%
```

**This is an illustrative arithmetic example, not the result of Section 5's source code.** Total coverage must be calculated from weighted counters and class scope, never by averaging module percentages. Even the right formula yields a wrong project total if the aggregate report is empty or missing a module.

## 10. Integrating SonarQube / Quality Dashboards for Multi-Module Builds

SonarScanner for Maven can analyze a multi-module Maven project using the Maven project model itself. Inputs the scanner consumes include source/test/binary info, while **coverage reports must be generated beforehand** and pointed to via the exact JaCoCo XML path; the scanner does not invent code coverage from `pom.xml` alone.

In projects with JaCoCo aggregate XML, many pipelines set `sonar.coverage.jacoco.xmlReportPaths` pointing to:

```text
coverage-report/target/site/jacoco-aggregate/jacoco.xml
```

**Watch out for paths in multi-module builds:** this property may be evaluated relative to each scanner module's `basedir`. When set in a child module, adjust it to a relative path from the child (e.g. `../coverage-report/target/...`) or use a verified absolute path. Never assume a path relative to the reactor root automatically works for every module.

An overview pipeline:

```text
mvn -B clean verify
  ├─ core/app Surefire/Failsafe outputs
  ├─ JaCoCo per-module reports
  └─ coverage-report JaCoCo aggregate XML
        |
        v
SonarScanner for Maven (configured token/server/project)
        |
        v
SonarQube dashboard + quality gate
```

Example scanner invocation per docs, after the project is built, in an environment with configured token/host (never hardcode secrets in source):

```bash
mvn org.sonarsource.scanner.maven:sonar-maven-plugin:sonar
```

**This is a functional illustration command**, not runnable without a SonarQube server, token, and project configuration. When running the scanner as a separate invocation on a multi-module project, SonarSource notes an earlier `mvn install` step may be needed so reactor dependency artifacts are available to the scanner. Check the documentation for your scanner version, especially starting with 5.x which introduces JRE auto-provisioning and distinct Java runtime requirements.

Never place tokens in documentation or CI console logs. Use a secret manager and CI-provided environment variables. Server quality gates also require CI to **wait for / evaluate the result** if blocking merge/deploy; merely uploading reports via the scanner does not mean the pipeline waited for the server's verdict.

### 10.1. Static Analysis and Coverage Are Two Separate Streams

Plugins such as Maven Checkstyle, PMD, SpotBugs, or Enforcer serve different roles from JaCoCo:

- **Checkstyle**: conventions/style and source-level rules.
- **PMD**: static code analysis; PMD Plugin also offers aggregate goals such as `aggregate-pmd`/`aggregate-cpd` and matching checks in supported versions.
- **SpotBugs**: bytecode static analysis; must be bound/checked in modules with compiled classes.
- **Enforcer**: Maven/JDK/dependency/version/build policy constraints.
- **JaCoCo**: coverage from code executed inside test JVMs.
- **SonarQube**: analysis/visualization/trends and quality gates per scanner+server config.

Only plugins with dedicated aggregate goals can run aggregated analysis themselves. `pmd:aggregate-pmd` is not synonymous with `pmd:aggregate-pmd-check`: the former generates a report, whereas the latter fails the build on violations. Similarly, `jacoco:report-aggregate` does not replace `jacoco:check`.

## 11. Reactor Reporting Policies When Tests Fail

### 11.1. Fail-Fast, Fail-At-End, Fail-Never

The Maven reactor supports:

| Switch | Purpose | Impact on Reports |
| --- | --- | --- |
| `-ff` / `--fail-fast` | Stops early on module failure (default) | Later modules lack reports |
| `-fae` / `--fail-at-end` | Continues buildable modules, reports failures at the end | Collects more reports from independent modules |
| `-fn` / `--fail-never` | Attempts to continue and returns exit code `0` despite failures | **Dangerous if CI checks only exit code** |

With `-fae`, **dependent modules are still skipped** if a module they need failed: e.g., `app` depends on `core`, and `coverage-report` depends on both `core` and `app`; if `core` fails, no aggregate report is guaranteed.

**Never use `-fn` as a release verification command**, since CI can turn green even when Maven reported module failures. `-fae` helps feedback-gathering jobs, yet final gates must catch failures and missing modules.

### 11.2. `-pl`, `-am`, and Report Scope

Examples from root:

```bash
# Run core and needed dependencies
mvn -pl :core -am verify

# Build app along with core dependency
mvn -pl :app -am verify

# Build reporting module and modules the report depends on
mvn -pl :coverage-report -am verify
```

The third command can produce a valid aggregate coverage report **if** the modules/test executions actually run in this invocation. If you run `-pl :coverage-report` without `-am` in a workspace where dependencies were neither installed nor built, Maven may fail to resolve artifacts or JaCoCo may lack exec data.

In multi-module projects, `mvn -pl :app test` without `-am` can fail if dependency `core` is not installed in the local repository. When using `-pl`/`-am` to optimize CI, understand which reports are scoped down by module selection; **never mistake a partial coverage report for the full reactor**.

### 11.3. Parallel Reactors and Shared Reporting Files

Maven offers `-T` to run modules in parallel, yet several reporting goals (especially Surefire Report Plugin HTML goals) are not marked thread-safe. If multiple modules write to a shared output path not designed for concurrency, reports can overwrite one another or become inconsistent.

Safe design:

- Keep per-module data inside each module's own `${project.build.directory}`.
- Reporting module has dependency edges so it is scheduled after code/test modules.
- Enable `-T` only after confirming plugin/goal versions support parallel builds.
- Never share a single `coverage.exec` in root across concurrent JVMs without proper locking and data handling.

## 12. Missing Coverage Due to `fork` or `argLine` Configuration

JaCoCo Maven Plugin prepares its Java agent via the `argLine` property for Surefire/Failsafe. Common mistakes:

- Surefire `forkCount=0` prevents the JaCoCo agent from attaching to a forked JVM as required.
- `<argLine>-Xmx512m</argLine>` completely overwrites the property set by JaCoCo, dropping the agent.
- Tests execute inside a custom JVM/process lacking the JaCoCo agent.
- Failsafe runs with `-DskipITs`, leaving `app` with no IT coverage.
- `mvn -DskipTests verify` builds the reporting module with no `jacoco.exec`.
- Omitting `clean` accidentally reuses an old `jacoco.exec`, making ratios fail to reflect the current commit.
- Execution data file path is customized, yet `report-aggregate` lacks `dataFileIncludes` or fails to collect the file.
- Code runs inside a forked server/container started by ITs without the JaCoCo agent attached; test JVM coverage does not reflect code running inside the server process.

### 12.1. Configuring JVM Args Properly

An illustrative Surefire configuration when extra VM options are needed:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <argLine>@{argLine} -Xmx512m</argLine>
    </configuration>
</plugin>
```

Late substitution `@{argLine}` lets Surefire expand the property set earlier in the lifecycle by the JaCoCo plugin, instead of hardcoding a string and dropping `-javaagent`. If a profile disables JaCoCo while keeping `@{argLine}`, define an empty default `argLine` property as needed to avoid an unresolved placeholder; in our main example JaCoCo always runs during `initialize`.

Do not drop this snippet into the root POM assuming every test JVM/custom runner picks it up: plugin-specific config, fork handling, and module inheritance must still be verified from logs.

### 12.2. Unit and Integration Coverage in the Same `jacoco.exec`

In our example, `prepare-agent` is inherited and applied to forked test JVMs. JaCoCo agent runs normally **append** data to the module's execution data file, so unit and integration coverage in `app` both contribute to `app/target/jacoco.exec`.

If a project wants to **strictly separate unit and integration coverage**, JaCoCo provides `prepare-agent-integration` and `report-integration`, with a default data file such as `jacoco-it.exec`. Then configure `report-aggregate`'s `dataFileIncludes` to collect both exec files if needed. Never assume total coverage includes ITs without knowing agent paths and executions.

## 13. Auditing the Completeness of a Quality Dashboard

A KPI table should contain at minimum:

| Metric | Where Computed/Read From | Misinterpretation Risk |
| --- | --- | --- |
| Module count in reactor | Modules selected from POM/build log | `-pl` may run only a subset |
| Modules with production classes | Actual artifacts/classes | `pom` reporting modules need no tests |
| Unit tests run | Surefire `TEST-*.xml` | Zero tests does not mean pass |
| Integration tests run | Failsafe `TEST-*.xml` | `-DskipITs`/goal unbound |
| Test failures/errors | JUnit XML + build status | Fail-at-end/skipped modules leave totals incomplete |
| Tests skipped | JUnit XML | High skip counts can create a false-green dashboard |
| Per-module LINE/BRANCH coverage | JaCoCo per-module XML | Never average percentages across modules |
| Aggregate LINE/BRANCH coverage | JaCoCo aggregate XML | May miss code modules if dependencies are wrong |
| Static analysis violations | PMD/Checkstyle/SpotBugs XML | Generated report does not mean gate is enabled |
| Quality gate pass/fail | Maven exit code + rules/CI/server status | `-fn` returns `0`, skipped gates |
| Reporting artifacts present | CI upload inventory | Missing report is not 0 failures |

### 13.1. Mathematical Example of Test Counts

In the lab:

```text
core/Surefire: 4 tests
app/Surefire:  1 test
app/Failsafe:  1 test
--------------------
Total:         6 test methods
```

In JUnit XML, use appropriate attributes/testsuites to confirm real numbers. JUnit dynamic/parameterized tests, reruns, and flaky-test retries can make executed test-case counts differ from source method counts, so CI policy must define "test count" as **executed test cases reported by the runner**, not blindly the number of `@Test` methods in source.

### 13.2. Avoid Double-Counting Across Reports

If a CI job collects `**/TEST-*.xml` too broadly, it may sweep up Surefire, Failsafe, TestNG, generated/cached reports, or reports from prior builds. Target specific `target/surefire-reports` and `target/failsafe-reports` directories and run `mvn clean` when stale data must be avoided.

If the same class runs under both Surefire and Failsafe due to misconfigured naming/includes, total test count inflates without adding real coverage. Keep `*Test`/`*IT` separated and inspect report classnames/paths.

## 14. Troubleshooting Missing or Wrong Multi-Module Reports

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Root `target/surefire-reports` is empty | Reports sit inside child modules | Collect globs under `**/target/surefire-reports` |
| `coverage-report` has no JaCoCo aggregate | `report-aggregate` unbound, partial reactor run, plugin skipped | Check plugin execution, build logs, `-pl/-am` |
| Aggregate HTML exists yet omits `core` | Reporting module does not depend on `core` | Add `core` dependency with matching scope |
| Aggregate shows only one module | Missing source/classes/exec data or dependency | Check scope, JaCoCo files, and module order |
| Unit reports exist yet `jacoco.exec` is missing | Agent didn't run/`argLine` overwritten/`forkCount=0` | Check `prepare-agent` logs and JVM flags |
| `app` has IT tests yet no report exists | Failsafe unbound or class naming mismatch | Declare both goals, run `verify` |
| `mvn test` passes yet integration coverage is missing | Failsafe runs in phases after `package` | Run `mvn verify` |
| Root fails before reporting module runs | Fail-fast reactor halted on unit/IT/compile error | Have CI always upload raw XML; fix error and rebuild |
| Quality HTML is green while JUnit XML shows failures | Stale report, pipeline used `-fn`, wrong cache | Run `clean`, check exit code and timestamps |
| SonarQube ignores coverage | Wrong XML path or scanner ran before JaCoCo | Generate XML first, set `reportPaths` per module basedir |
| CI test count is `0` | Wrong globs or tests skipped | Check build logs, path/filenames, skip flags |
| Unexpected 100% coverage | Report contains only a tiny module or 0 classes | Audit module completeness and counters |
| Quality gate does not fail on low coverage | Only generated report; `check` or server gate unbound | Add rule/check and negative test |
| Maven `-T` reports strange report errors | Reporting goal not thread-safe, shared output | Run sequential reporting or inspect plugin |
| Static analysis report covers only root | Plugin ran on `pom` root, not inherited by children | Check `build/plugins` vs. `pluginManagement`/inheritance |
| POM has dependencies yet reactor build order is wrong | Used `dependencyManagement` only, missing actual dependency | Declare `<dependencies>` where edges are needed |
| Test coverage differs after `-pl :app` | Partial module set and data | Document scope; avoid comparing with full-reactor report |

### 14.1. Practical Investigation Process

1. Run from the **reactor root** and print environment info: `mvn --version`.
2. Inspect Reactor Build Order in Maven logs: which modules were actually selected/run.
3. Inspect parent/child effective POMs: `mvn help:effective-pom -Doutput=target/effective-pom.xml` (note the goal can execute per module depending on invocation).
4. Run `mvn -B clean verify` with no skip flags.
5. Check `core/target/surefire-reports`, `app/target/surefire-reports`, and `app/target/failsafe-reports`.
6. Check `core/target/jacoco.exec` and `app/target/jacoco.exec`.
7. Open `coverage-report/target/site/jacoco-aggregate/index.html` to verify bundles/classes/modules.
8. Cross-check test counts and JaCoCo XML counters against policy.
9. Run an intentional negative case (on a branch/test environment): fail 1 unit/IT test, drop coverage by removing an assertion/case, and verify the pipeline turns red.
10. Ensure CI keeps raw test XML on module failure and never presents stale reports as fresh.

**Security:** `mvn -X` logs can expose repository URLs, local paths, VM args, build environments, and infrastructure details. Redact secrets before sharing.

## 15. Checklist for Designing Reliable Quality Reporting

- Root aggregator declares `<modules>` clearly and child `<parent>` is right when configuration inheritance is needed.
- Reactor dependencies reflect actual code dependencies, and the reporting module has actual dependencies on measured modules.
- Maven/plugin/JDK versions are pinned; each module has an appropriate lifecycle.
- Surefire unit tests and Failsafe integration tests **actually execute**, not merely appear as plugins in POMs.
- Verify report file paths are produced in each module's `target`, rather than assuming everything sits in root.
- JaCoCo agent attaches to the test JVM before tests run, never overwritten by `argLine` or `forkCount`.
- `jacoco:report-aggregate` runs after data-producing modules; verify class listings and module coverage.
- Aggregate coverage only using weighted counters, never unweighted module averages.
- JaCoCo `report` differs from `check`; HTML differs from a quality gate; configure explicit release-blocking policies.
- CI archives raw Surefire/Failsafe XML, JaCoCo XML/HTML, and analysis artifacts; always upload even on job failure.
- Quality dashboards publish which modules ran/skipped, test counts, and missing reports.
- `-pl`, `-am`, `-fae`, `-T` are used deliberately, avoiding comparing partial data against full-reactor baselines.
- For external CI scanners, reports must be generated prior to scanning and paths aligned to module `basedir`.
- At least one negative test proves missing tests/coverage or a module failure actually turns the gate red.
- Every report/CI metric is tied to one commit/build ID; never mix reports across different code revisions.

## 16. Self-Practice Questions and Answers

**Q1.** Root POM has `<modules>core,app</modules>`. Why doesn't `root/target/surefire-reports` automatically hold unit test results of `core`/`app`?

**Answer:** Each child project runs Surefire and writes into its own build directory. Reactor aggregation does not automatically merge reports.

**Q2.** If module `coverage-report` is merely in `<modules>` without `<dependencies>` on `core` and `app`, does JaCoCo `report-aggregate` automatically include them in coverage?

**Answer:** No under the goal's standard mechanism. It uses the reporting project's dependencies to locate classes/sources/exec data, so actual dependencies (with matching scopes) must be declared.

**Q3.** Module `integration-tests` has no production classes yet runs tests against `core` and `app`. When declaring a dependency from the reporting module to `integration-tests` with scope `test`, what does JaCoCo aggregate use?

**Answer:** Per JaCoCo docs, a `test`-scope dependency contributes only execution data, without adding the test module's classes/sources to the coverage denominator.

**Q4.** `mvn verify` succeeds and `jacoco.xml` exists, yet why might 70% coverage still not be enforced?

**Answer:** `report`/`report-aggregate` generates reports; a `jacoco:check` rule or CI/server quality gate reading the numbers and failing when low is required.

**Q5.** Why shouldn't you average 80% and 50% of two modules to report overall project coverage as 65%?

**Answer:** Module ratios depend on instruction/line/branch counts; aggregate coverage must be computed from total covered/missed counters, not an unweighted mean.

**Q6.** `app` has `ReceiptAppIT`, yet `mvn test` does not run it. Which command runs Failsafe and finalizes the verdict?

**Answer:** `mvn verify` with Failsafe bound to both `integration-test` and `verify`.

**Q7.** To collect JUnit XML across modules, which glob patterns should CI select?

**Answer:** `**/target/surefire-reports/TEST-*.xml` and `**/target/failsafe-reports/TEST-*.xml`, accounting for working directory and CI-specific glob syntax.

**Q8.** What does `mvn -pl :coverage-report -am verify` help with?

**Answer:** Selects the reporting module and reactor dependencies required to build it, reducing the risk of missing classes/exec data compared to targeting the report module alone. Still verify plugin/test executions and module scope.

**Q9.** When Surefire fails in `core`, why might the aggregate JaCoCo file not be generated?

**Answer:** The default reactor is fail-fast; `app`/`coverage-report` depending on `core` are skipped. CI should publish raw test reports even when the build fails.

**Q10.** How many unit/IT test methods does the sample code have if all modules run completely?

**Answer:** `core` 4 unit, `app` 1 unit and 1 integration = 6 methods, though actual `TEST-*.xml` files must be read to verify executed test cases.

## 17. Official Documentation

- [Apache Maven — Guide to Working with Multiple Modules (Maven 3)](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — POM Reference (Aggregation / Inheritance)](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-lifecycle.html)
- [Maven Surefire Plugin — Introduction and Reports](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Maven Failsafe Plugin — Introduction and Lifecycle](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Maven Surefire Report Plugin — Introduction](https://maven.apache.org/surefire/maven-surefire-report-plugin/)
- [Maven Surefire Report Plugin — report-only goal](https://maven.apache.org/surefire/maven-surefire-report-plugin/report-only-mojo.html)
- [Maven Surefire Report Plugin — failsafe-report-only goal](https://maven.apache.org/surefire/maven-surefire-report-plugin/failsafe-report-only-mojo.html)
- [JaCoCo Maven Plugin — Overview and Goals](https://www.jacoco.org/jacoco/trunk/doc/maven.html)
- [JaCoCo — report-aggregate goal](https://www.jacoco.org/jacoco/trunk/doc/report-aggregate-mojo.html)
- [JaCoCo — check goal](https://www.jacoco.org/jacoco/trunk/doc/check-mojo.html)
- [Maven PMD Plugin — Aggregator Goals](https://maven.apache.org/plugins/maven-pmd-plugin/plugin-info.html)
- [SonarScanner for Maven — Maven multi-module and coverage](https://docs.sonarsource.com/sonarqube-server/analyzing-source-code/scanners/sonarscanner-for-maven)
